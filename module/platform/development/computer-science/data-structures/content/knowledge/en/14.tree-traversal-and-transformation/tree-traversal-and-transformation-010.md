# Deep Tree Copying, Freeing, and Traversal

> **Chapter:** Tree Traversal and Transformation  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Directory trees, syntax trees, and hierarchical data structures can grow very deep. A balanced tree with millions of nodes may only be a few dozen levels tall, yet a tree degenerated into a **chain** has height nearly equal to its node count. If you use recursion to traverse, copy, or free such a tree, the program can exceed the call-stack limit even though the total number of nodes fits comfortably in memory.

When working with large trees, you need to understand three closely connected groups of operations:

- **Traversal:** visiting nodes in an order such as preorder, postorder, or level-order.
- **Copying (copy/clone):** creating a new tree with equivalent structure and an explicit data-copying policy.
- **Freeing (release/destruction):** relinquishing ownership or detaching links so memory is reclaimed properly.

This lesson focuses on turning recursive operations into **loops with explicit stacks or queues**, preserving parent–child relationships when cloning, and releasing deep trees without triggering an overly deep recursive destruction chain. The material connects to the scope of `COMPUTER_SCIENCE_DATA_STRUCTURES`: understanding invariants, operations, time, and memory across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs to pick the right structure.

## 1. How Do Deep Trees Pressure the Call Stack?

For a rooted tree, let:

- `n` be the number of nodes.
- `h` be the height measured in edges from the root to the deepest leaf.
- `w` be the maximum width of any level.
- `degree(v)` be the number of direct children of node `v`.

A recursive DFS typically takes `O(n)` time because each node and edge is handled a constant number of times. However, **call-stack memory** depends on height `h`, not solely on total node count:

\[
T(n)=O(n),\qquad S_{\mathrm{call}}(n)=O(h).
\]

### 1.1. Balanced Trees vs. Chain Trees

A near-balanced tree has height around `O(log n)`. A chain-like tree has height `n-1`:

```text
Near-balanced tree:          Chain-like tree:

          A                         A
        /   \                       |
       B     C                      B
      / \   / \                     |
     D   E F   G                    C
                                    |
                                    D
                                    |
                                    ...
```

On the chain tree, `visit(child)` calls nest nearly `n` levels deep. If each call needs a frame, the call stack grows as `O(n)`. A modest language/runtime depth limit can be reached well before running out of heap memory.

### 1.2. Recursion vs. Explicit Stack

Recursion lets the runtime manage call frames. Iterative versions use program-managed data structures:

- **Stack** for DFS and operations needing to return to parent state.
- **Queue** for BFS/level-order.
- **Frame** storing the current node alongside the next child position when closely simulating a recursive call.

Switching to an explicit stack **does not reduce the number of nodes visited** and does not eliminate the need to store pending work. It avoids runtime call-stack limits and enables explicit order control, cancellation, or saving traversal state.

## 2. Traversal Order Determines the Work Structure to Store

For ordered multi-way trees, three common traversal orders are:

| Order | When node is processed | Typical auxiliary structure |
|---|---|---|
| **Preorder** | Before descending into children | Stack or DFS frames |
| **Postorder** | After all subtrees finish | Stack with state/phase |
| **Level-order** | Level by level from root outward | Queue |

### 2.1. Preorder: Node First, Children After

For the tree:

```text
          A
        / | \
       B  C  D
      / \ |
     E   F G
```

Left-to-right preorder is:

```text
A, B, E, F, C, G, D
```

Natural recursive implementation:

```python
def preorder_recursive(node):
    if node is None:
        return
    visit(node)
    for child in node.children:
        preorder_recursive(child)
```

We can replace this with a stack. Because a stack is LIFO, to visit the left child first you must push children **in reverse order**:

```python
def preorder_stack(root):
    if root is None:
        return []

    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)
        stack.extend(reversed(node.children))

    return result
```

This produces the right order, yet holds all waiting children of the popped node at once. On a star tree with one root and `n-1` leaves, the stack can hold `O(n)` nodes simultaneously.

### 2.2. DFS Frames: Keeping an Iterator to Store Only the Current Path

If you want to mirror recursive progress and keep only one frame per node along the active path, store a **next-child iterator**:

```python
def preorder_frames(root):
    if root is None:
        return []

    result = [root.value]
    stack = [(root, iter(root.children))]

    while stack:
        node, children = stack[-1]
        try:
            child = next(children)
        except StopIteration:
            stack.pop()
        else:
            result.append(child.value)
            stack.append((child, iter(child.children)))

    return result
```

Stack invariant: each frame represents a node already entered whose children have not all been processed; the frame's iterator indicates the **next child to consider**. Once a subtree finishes, its frame is popped and the parent resumes from its saved iterator.

- Time: `O(n)` if each node/edge is examined once.
- Auxiliary stack: `O(h)` frames.
- The result list in the example adds `O(n)` memory; if streaming via a callback, retaining the whole output is unnecessary.

Never modify the child list while its iterator is active unless the traversal API explicitly defines rules for it.

### 2.3. Postorder: Remembering When to Process the Node

Postorder of the tree above is:

```text
E, F, B, G, C, D, A
```

A frame must know all children finished before processing the parent. Simulating with an `expanded` state:

```python
def postorder_events(root):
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
            for child in reversed(node.children):
                stack.append((child, False))

    return result
```

This is simple, yet on a high-degree node it pushes all children onto the stack, making stack size potentially `O(n)`. To stay at `O(h)` frames, use an iterator like in preorder and append the value only when the node's iterator is exhausted:

```python
def postorder_frames(root):
    if root is None:
        return []

    result = []
    stack = [(root, iter(root.children))]

    while stack:
        node, children = stack[-1]
        try:
            child = next(children)
        except StopIteration:
            result.append(node.value)
            stack.pop()
        else:
            stack.append((child, iter(child.children)))

    return result
```

### 2.4. Level-Order: Queue Level by Level

BFS uses a queue to visit the root first, then children, then grandchildren:

```python
from collections import deque


def level_order(root):
    if root is None:
        return []

    result = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        result.append(node.value)
        queue.extend(node.children)

    return result
```

Time `O(n)`. The auxiliary queue can grow up to `O(w)`, where `w` is the largest number of nodes on any level; in the worst case `w=O(n)`.

### 2.5. Choosing Stack vs. Queue

- Need to go deep down one branch and backtrack: DFS/stack.
- Need to process by edge distance from root: BFS/queue.
- Need children processed before parent for subtree sizes, freeing, or value aggregation: postorder.
- Need to avoid the call stack on very deep trees: use an explicit loop, and account for auxiliary stack/queue space.

## 3. Shallow Copy vs. Deep Copy

Both operations are called "copy," yet mean very different things.

A **shallow copy** creates a new root object while its child links still point to the original objects. Two trees may look identical initially, yet **share state**.

A **deep copy (clone)** allocates a new node for every node in the tree, preserving structure and child order; parent–child links in the new tree must point to the **new nodes**.

### 3.1. Visualizing a Shallow Copy

```text
Original tree:           Shallow copy:

    A                         A'
   / \                       / \
  B   C                     B   C
   \                         \
    D                         D

A' is a new object,
but A'.children still points to the old B and C.
```

If you mutate `B.value` through either reference, the other sees the change. If you modify the shared `children` list, both structures are affected.

In Python:

```python
import copy

shallow = copy.copy(root)
assert shallow is not root
assert shallow.children is root.children
```

This is not an independent clone of the tree.

### 3.2. Deep Copy Must Preserve Structure

For a valid rooted tree, a deep clone must guarantee:

1. Each source node has a unique corresponding target node.
2. Values/contents are copied under the chosen policy.
3. Child order is preserved.
4. `clone_root.parent` is `None` when cloning into a standalone tree.
5. If `child` is a child of `parent` in the source, `clone_child.parent` must be `clone_parent`.
6. No source nodes are linked into the new tree, and no `children` lists are shared.

For an independently cloned subtree, the clone's root usually **does not keep the external parent** of the source root. If you want to clone the surrounding parent context too, define a different operation.

### 3.3. Simple Recursive Clone and Depth Limits

Recursive code is easy to read:

```python
def clone_recursive(node):
    if node is None:
        return None

    cloned = TreeNode(copy.deepcopy(node.value))
    for child in node.children:
        child_copy = clone_recursive(child)
        child_copy.parent = cloned
        cloned.children.append(child_copy)

    return cloned
```

Time is `O(n)` and call stack is `O(h)`, excluding the cost of copying each value. On deep chain trees, it can hit the recursion limit. The iterative version below keeps frames on the heap instead of the call stack.

## 4. Deep-Cloning Deep Trees Using an Explicit Stack

Suppose Python nodes have the form:

```python
from __future__ import annotations

import copy
from dataclasses import dataclass, field


@dataclass(eq=False, slots=True)
class TreeNode:
    value: object
    parent: TreeNode | None = None
    children: list[TreeNode] = field(default_factory=list)
```

Using `eq=False` compares node identity rather than value equality. The clone function below stores an iterator per frame, keeping auxiliary stack space bounded by height. A `seen` set detects cycles or nodes shared by multiple parents—both invalid for standard trees.

```python
def clone_tree_iterative(root: TreeNode | None) -> TreeNode | None:
    if root is None:
        return None

    cloned_root = TreeNode(copy.deepcopy(root.value))
    seen = {id(root)}

    # Each frame: (source node, target node, iterator over source children).
    stack = [(root, cloned_root, iter(root.children))]

    while stack:
        source, target, children = stack[-1]

        try:
            child = next(children)
        except StopIteration:
            stack.pop()
            continue

        if child.parent is not source:
            raise ValueError("inconsistent parent-child link")

        identity = id(child)
        if identity in seen:
            raise ValueError("cycle or shared child: input is not a tree")
        seen.add(identity)

        child_copy = TreeNode(
            value=copy.deepcopy(child.value),
            parent=target,
        )
        target.children.append(child_copy)

        stack.append((child, child_copy, iter(child.children)))

    return cloned_root
```

### 4.1. Why Must Parent Links in the Clone Point to New Nodes?

While processing a frame `(source, target, iterator)`, `target` is the copy of `source`. Upon encountering `child`:

- Create a new `child_copy`.
- Set `child_copy.parent = target`.
- Append `child_copy` to `target.children`.
- Push a frame for `(child, child_copy)` to continue cloning descendants.

Never write `child_copy.parent = source`, because then the new tree links back into the source tree. That is a **cross-linked object graph bug**.

### 4.2. Testing Clone Invariants

```python
root = TreeNode("A")
b = TreeNode("B", parent=root)
c = TreeNode("C", parent=root)
root.children.extend([b, c])

d = TreeNode(["payload"], parent=b)
b.children.append(d)

cloned = clone_tree_iterative(root)

assert cloned is not None
assert cloned is not root
assert [child.value for child in cloned.children] == ["B", "C"]
assert cloned.children[0] is not b
assert cloned.children[0].parent is cloned
assert cloned.children[0].children[0].parent is cloned.children[0]

# Mutable values were also deep-copied in this example.
cloned.children[0].children[0].value.append("new")
assert d.value == ["payload"]
assert cloned.children[0].children[0].value == ["payload", "new"]
```

### 4.3. Value-Copying Policy

The example applies `copy.deepcopy` to each `node.value`. That works when values are self-contained copyable data. Real applications may instead need:

- Copying immutable values like numbers/strings without creating fresh objects.
- Using a `clone_value(value)` callback to define cloning for a custom type.
- Keeping a reference to a shared resource (such as a service object) instead of deep-copying it.
- Sharing a single `memo` across values if multiple nodes intentionally share an object whose aliasing must be preserved in the copy.

If a value contains a file handle, socket, lock, or external resource, `deepcopy` may fail or have undesirable semantics. **Cloning tree structure** and **cloning node payload semantics** are two separate policies to specify explicitly.

### 4.4. Complexity

With `n` nodes and height `h`:

| Component | Cost |
|---|---|
| Creating one target node per source node | `O(n)` time |
| Inspecting every parent–child edge | `O(n)` |
| Iterator stack frames | `O(h)` auxiliary |
| `seen` set checking identity | `O(n)` auxiliary |
| Entire target tree | `O(n)` memory |
| Value copying | Plus total cost of cloning node values |

If the input is trusted and already verified as a tree, you can omit `seen` to lower auxiliary space to `O(h)`. Without cycle/shared-node checks, however, bad input can loop infinitely or clone wrongly. For external input, the validation overhead is worth accounting for explicitly.

## 5. Deep Tree Traversal: Picking Frame Representation by Goal

An iterative DFS pushing all children onto a node stack is concise, yet its auxiliary stack can hit `O(n)` on a high-degree node. To stay bounded by height, store a **next-child iterator** in each frame as shown in Section 2.

### 5.1. Comparing the Two Preorder Versions

| Aspect | Stack of waiting nodes | Stack of iterator frames |
|---|---|---|
| Code style | Short, easy to follow | Slightly more involved |
| Child order | Push reversed desired order | Iterator follows list order |
| Worst-case stack space | `O(n)` | `O(h)` frames |
| Simulating parent return | Does not explicitly store iterator | Saves exact resumption position |
| Best fit | Low branching factor, concise code | Deep or wide trees, bounded stack |

### 5.2. BFS and Maximum Width

BFS retains the frontier—nodes discovered but not yet dequeued. Auxiliary memory scales as `O(w)`, not height. A very deep single-child chain has a tiny queue; a star tree puts nearly `n` leaves in the queue.

Do not pick BFS merely because it is "non-recursive": on very wide trees, the queue can become a memory bottleneck. If level-order is required under tight memory, you may process level by level via streaming or externalize the frontier, accounting for I/O and ordering costs.

### 5.3. Do Not Mutate the Tree During Traversal Without Rules

Suppose an iterator points into a node's `children`. If a callback deletes or inserts children on that same list, behavior depends on language and container: the iterator may become invalid, skip entries, or visit newly added entries unexpectedly.

Three common design options exist:

1. **Disallow structural mutations inside traversal callbacks.**
2. **Traverse over a snapshot** of the child list; costs extra memory and does not reflect live edits.
3. **Define safe mutation operations** via explicit index/iterator updates, backed by stated invariants and visit orders.

For cloning, the source tree should remain immutable throughout the copy. If another thread can mutate the tree concurrently, use locking, snapshots, or versioning; using an explicit stack alone does not make cloning atomic.

## 6. Freeing Trees in Garbage-Collected Languages

In Python, Java, C#, and many other runtimes, programs do not manually **call `free` per node**. Once an object is no longer reachable under runtime rules, the garbage collector can reclaim it.

When a parent keeps a list of children and each child keeps a back-reference to `parent`, the object graph has **reference cycles**. A reference cycle is not a cycle in the tree's `parent → child` links; it is simply two objects holding references to each other.

### 6.1. Python and Reference Cycles

Python combines reference counting with a cyclic garbage collector. Thus when the owner drops its reference to the root, if no external references to nodes remain, parent–child cycles are detected and reclaimed.

```python
# Suppose owner.root is the tree root.
owner.root = None

# If no external references to any node remain,
# the runtime can reclaim the tree when GC runs.
```

**Do not conclude** that assigning `None` returns every byte to the operating system immediately. The runtime may retain heap arenas for reuse. If other code still holds a child node, that node and everything reachable from it stay alive.

### 6.2. When Is Explicit Unlinking Needed?

An application may need to:

- Remove a tree from a registry/cache so it is no longer reachable.
- Close references to external resources in a deterministic order.
- Avoid keeping a large tree alive through temporary variables or callbacks.
- Run domain cleanup before objects are garbage-collected.

In those cases, design a `close()`/`detach()` operation with a clear contract. Never rely on when GC runs to close files, release connections, or free critical system resources; use context managers or deterministic cleanup methods.

### 6.3. Why Avoid Recursive Deletion on Deep Trees?

A function like:

```python
def clear_recursive(node):
    for child in node.children:
        clear_recursive(child)
    node.children.clear()
```

uses `O(h)` call stack. On a very deep chain tree, cleanup itself can overflow the recursion limit. In Python, GC handles cycles automatically, so dropping the owning reference and ensuring no node is retained elsewhere is often enough. If you need **per-node cleanup traversal**, use an explicit stack or queue.

## 7. Freeing Trees in C++: Ownership and Recursive Destruction

In C++, if each node owns its children via `std::unique_ptr`, destroying a node destroys its child vector; each `unique_ptr` destroys its child node, recursing all the way down.

```cpp
#include <memory>
#include <string>
#include <utility>
#include <vector>

struct Node {
    std::string value;
    Node* parent = nullptr;  // non-owning
    std::vector<std::unique_ptr<Node>> children;

    explicit Node(std::string v) : value(std::move(v)) {}
};
```

Ownership model:

- The root is held by a `std::unique_ptr<Node>`.
- Each parent owns its children via `children`.
- `parent` is a **non-owning** back-pointer.
- Never use strong `shared_ptr` links in both directions, avoiding ownership cycles that leak nodes.

### 7.1. Why Can the Default Destructor Be Too Deep?

If the tree is a chain:

```text
root
 └─ child
     └─ child
         └─ child
             └─ ...
```

Destroying `root` destroys the vector's `unique_ptr` to the next node; that node destroys its child, and so on. Destructor calls nest `O(h)` deep. For very tall trees, destruction can trigger a stack overflow even when earlier traversals were iterative.

### 7.2. Iterative Destruction Using an Ownership Worklist Stack

You can move ownership of each node into a work vector, **moving all children out before destroying the parent**. When the node's destructor runs, its `children` vector contains only empty `unique_ptr` objects, preventing recursive child destruction.

```cpp
#include <cstddef>
#include <memory>
#include <utility>
#include <vector>

// node_count must be a large enough upper bound on nodes in the tree.
// Function takes ownership of root and consumes the entire tree.
void destroy_tree_iterative(
    std::unique_ptr<Node> root,
    std::size_t node_count
) {
    if (!root) {
        return;
    }

    std::vector<std::unique_ptr<Node>> pending;
    pending.reserve(node_count);  // reserve before moving ownership

    root->parent = nullptr;
    pending.push_back(std::move(root));

    while (!pending.empty()) {
        auto current = std::move(pending.back());
        pending.pop_back();

        for (auto& child : current->children) {
            if (child) {
                child->parent = nullptr;
                pending.push_back(std::move(child));
            }
        }

        // All child unique_ptrs have been moved into pending.
        // clear() only destroys empty unique_ptrs.
        current->children.clear();

        // current now owns no children; destructor does not recurse down the tree.
        current.reset();
    }
}
```

### 7.3. Preconditions for Iterative Destruction

- The tree must follow proper exclusive ownership: each child belongs to one `unique_ptr`, with no cyclic ownership pointers.
- `node_count` must be large enough for `pending.reserve(node_count)` to pre-allocate space for all nodes; knowing the exact node count is ideal.
- The function consumes root ownership; after the call, the caller must not use pointers to destroyed nodes.
- Raw `parent` pointers are reset to `nullptr` before destroying parents; never dereference them during teardown.
- The example assumes `Node`'s destructor and member fields do not invoke deep recursive cleanup themselves.

Allocating the work vector can fail. `reserve` is called **before moving `root`**, yet if allocation fails, parameter `root` still has to be destroyed upon leaving the function, falling back to the default recursive destructor. Systems needing hard out-of-memory safety must use an appropriate fallback (such as an arena/pool with custom teardown), rather than treating this sample as immune to allocation failures.

### 7.4. Iterative Freeing Cost

Each node is moved into `pending` once and destroyed once:

- Time: `O(n)`, excluding custom value destructor costs.
- Auxiliary memory: up to `O(n)` `unique_ptr` entries in the work vector.
- Call-stack depth of teardown control: `O(1)`, provided individual node destructors do not recurse deeply.

This is an explicit tradeoff: **exchanging deep call stack for heap memory in `pending`**. If node count is known, pre-reserving avoids reallocations while transferring ownership.

## 8. Non-Recursive Tree Copying in C++

`std::unique_ptr` cannot be copied by default because it represents exclusive ownership. Cloning requires allocating new nodes and rebuilding child vectors. With string payloads, we can use a frame storing source node, target node, and next child index.

```cpp
#include <memory>
#include <string>
#include <utility>
#include <vector>

std::unique_ptr<Node> clone_tree_iterative(const Node* source) {
    if (source == nullptr) {
        return nullptr;
    }

    auto cloned_root = std::make_unique<Node>(source->value);

    struct Frame {
        const Node* source;
        Node* target;
        std::size_t next_child;
    };

    std::vector<Frame> stack;
    stack.push_back({source, cloned_root.get(), 0});

    while (!stack.empty()) {
        Frame& frame = stack.back();

        if (frame.next_child == frame.source->children.size()) {
            stack.pop_back();
            continue;
        }

        const Node* child =
            frame.source->children[frame.next_child++].get();

        auto child_copy = std::make_unique<Node>(child->value);
        child_copy->parent = frame.target;

        Node* child_copy_raw = child_copy.get();
        frame.target->children.push_back(std::move(child_copy));

        stack.push_back({child, child_copy_raw, 0});
    }

    return cloned_root;
}
```

**Frame invariant:** each frame holds a source node and its matching copy; children with index below `next_child` have been cloned, and the rest await processing. When a child is cloned, its `parent` pointer is wired to the target copy.

This code assumes `source` is a valid `unique_ptr`-owned tree and is not mutated concurrently. `Node` stores `std::string`, copied by string semantics. Complex payloads require custom cloning. If copying a value can throw an exception, destroying the partially built target tree must also be considered; `unique_ptr`'s default destructor would recurse through the already-built portion. Systems handling extreme depth and exceptions need matching rollback/cleanup strategies.

### 8.1. Verifying a C++ Clone

After cloning, confirm:

- Target root address differs from source root address.
- Every target node is a newly allocated object.
- Child counts and order match.
- `child_copy->parent == parent_copy`.
- No target node points into the source tree.
- Mutating data in the target tree does not alter the source tree if deep-copy semantics are required.

Copying `unique_ptr` lists fails to compile, and copying raw pointers creates aliases or ownership bugs; cloning must **allocate fresh nodes** rather than sharing exclusive ownership.

## 9. Invalid Trees and General Graphs

The algorithms above assume the input is a **tree**. If real data can be a graph with cycles or multiple paths to the same object, decide between two contracts:

1. **Reject non-tree input:** use an identity `seen` set to detect cycles/shared nodes.
2. **Clone a graph:** use a `source_node → cloned_node` map (*memo*) so each source node is cloned once, then reconstruct all edges. The result may remain a graph rather than a single-parent tree.

### 9.1. Why Cannot a Simple `seen` Set Clone Arbitrary Graphs?

Given a graph:

```text
A → C
B → C
C → A
```

If you clone `C` into a fresh node each time it is encountered, sharing is broken and node counts inflate. Without tracking cycles, traversal runs infinitely. General graph cloning requires a **memo**:

```text
If source is not in memo:
    create clone and store source → clone in memo
    schedule source's edges in worklist

When encountering source already in memo:
    reuse the already-created clone
```

This preserves aliasing and cycles in the target graph if desired. However, a single `parent` field from trees can no longer represent multiple incoming edges; a general edge representation is needed.

### 9.2. Subtrees and External Roots

When cloning a subtree starting at node `x`, the new tree typically sets `clone_x.parent = None`, even if `x.parent` was non-null in the source tree. Descendants still point their `parent` links to their corresponding copies. This produces an independent tree from a region of a larger tree.

When freeing a subtree in C++, **remove its `unique_ptr` from the parent's child vector first** before passing ownership to the destructor function. In Python, dropping the reference from the parent's child list and clearing any other owning references is part of detaching the subtree; GC handles reclaiming remaining unreferenced objects.

## 10. Comparing Time and Memory Across Operations

Let `n` be node count, `h` height, and `w` maximum width. Bounds below count link operations and omit value-copying costs.

| Operation | Time | Auxiliary memory | Notes |
|---|---|---|---|
| Recursive preorder | `O(n)` | `O(h)` call stack | Risk of stack overflow on very deep trees |
| Preorder stack pushing all children | `O(n)` | `O(n)` worst case | Simple, though pending siblings can grow large |
| Preorder iterator frames | `O(n)` | `O(h)` | Tracks exact next-child position |
| Postorder iterator frames | `O(n)` | `O(h)` | Processes parent after all children |
| BFS/level-order | `O(n)` | `O(w)` | Queue retains level frontier |
| Iterative clone with `seen` | `O(n)` | `O(n)` `seen` + `O(h)` stack + target tree | Protects against cycles/shared nodes |
| Iterative clone on trusted tree | `O(n)` | `O(h)` stack + target tree | Does not detect malformed input itself |
| Detaching a subtree root | `O(degree(parent))` with list | `O(1)` | Does not immediately free nodes |
| Iterative C++ tree destruction | `O(n)` | `O(n)` ownership worklist | Avoids deeply nested destructors |
| Per-node traversal/cleanup | `O(n)` | Depends on stack/queue | Must clean node resources per contract |

### 10.1. Result Memory Is Not Algorithm Auxiliary Memory

A function returning a list of all preorder/postorder values requires `O(n)` memory for the result. When we say frames take `O(h)`, we mean **auxiliary control memory**, excluding the output.

If an application only computes a sum, counts nodes, or passes values to a callback, streaming avoids building a result list. Yet if the callback itself accumulates every value, total memory still grows with output size.

### 10.2. High Height Under Tight Memory Constraints

When `h≈n`, iterator frames can use `O(n)` frames—still large, though allocated on the heap and free from call-stack limits. If even `O(n)` auxiliary memory is unacceptable, reconsider the operational model: traversing via parent links and per-node temporary markers, using Morris traversal on certain binary trees (temporarily mutating links and restoring them strictly), or storing state externally. Those approaches carry strict constraints and do not apply universally to all multi-way trees.

## 11. Edge Cases to Test

- **Empty tree:** clone returns `None`/`nullptr`; traversal returns empty; destroy is a no-op.
- **Single node:** root with no children; preorder, postorder, and BFS all visit that one node.
- **Very deep chain:** test iterative versions with large node counts; avoid recursive versions.
- **One root with very many children:** compare push-all stack `O(n)` with iterator frames `O(h)`; BFS also builds a large frontier.
- **Mutable payloads:** deep clone must follow the payload copy policy; mutating the copy must not affect the source when independence is required.
- **Two-parent node or cycle:** reject if tree contract requires it, or use a memo if cloning a graph.
- **Root is a subtree:** standalone clone should have null `parent`; source stays unchanged.
- **External references retained:** releasing ownership does not guarantee objects vanish if the caller still holds node references.
- **Concurrent operations:** clone/traversal/free need snapshots or locks if another thread may modify the tree.
- **Allocation/copy exceptions:** keep the source tree intact; cleanup of a partially built target must avoid deep recursive destruction if depth limits apply.

## 12. Workflow for Choosing a Solution

### Step 1 — Verify the Input Is Truly a Tree

Check root, parent–child links, acyclicity, no shared nodes, and reachability. If the input is a graph, switch algorithm and contract.

### Step 2 — Estimate Height and Width

Deep trees must avoid the call stack; wide trees can inflate BFS queues or pending-sibling stacks. Do not judge solely by node count `n`.

### Step 3 — Pick Traversal Order by Required Result

- Preorder for parent-before-child processing and hierarchical output.
- Postorder for computations/cleanup needing children handled before the parent.
- BFS for level-by-level processing.
- Iterator frames when an `O(h)` control stack is desired on general trees.

### Step 4 — Define Copy Semantics

Shallow or deep? Clone payload values? Does cloning a subtree clear its external `parent`? If input has aliases/cycles, reject or clone as a graph with a memo?

### Step 5 — Define Ownership and Cleanup

GC languages usually drop owning references and manage external resources explicitly. C++ requires specifying who owns nodes, who only holds raw references, and whether destructors can recurse too deeply.

### Step 6 — Measure Both Time and Auxiliary Memory

Benchmark on balanced trees, deep chains, star trees, real workloads, and error cases. Record elapsed time, peak memory, stack/queue sizes, and payload copy costs; never rely solely on Big-O or a single favorable input.

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "An `O(n)` traversal uses only `O(1)` memory." | Recursion uses `O(h)` call stack; BFS uses `O(w)` queue; push-all stacks can use `O(n)`. |
| "Switching to a loop makes the algorithm faster." | It mainly changes state management; nodes and edges visited remain `O(n)`. |
| "Every iterative DFS needs only `O(h)`." | Only true for frame/iterator or carefully bounded variants; pushing all children can take `O(n)`. |
| "BFS always uses less memory than DFS." | BFS can hold an entire wide level `O(w)`; it depends on tree shape. |
| "A shallow copy is an independent tree." | It can share child lists and source nodes. |
| "Deep copy only needs to copy the root." | Every node must be cloned and all parent–child links rebuilt. |
| "Cloning a child and keeping source `parent` is fine." | The new tree becomes cross-linked into the source tree; `parent` must point to the copy. |
| "`deepcopy` is always safe for any value." | Resources, handles, or special objects may not be copyable or shouldn't be copied. |
| "Dropping `root` in Python frees every byte immediately." | GC runs on its own schedule; external references and allocators govern reclamation. |
| "`unique_ptr` safely frees deep trees automatically." | Destructors nest by tree depth; very deep chains can overflow the call stack. |
| "Clearing `children` after destroying parent suffices." | Ownership of children must be moved out first before destroying the parent to avoid recursive destruction. |
| "A simple `seen` set clones any graph." | Graphs need a `source→clone` memo to preserve aliases/cycles; trees can reject invalid structures. |
| "Detaching a subtree immediately destroys its nodes." | If callers or other structures still hold references, objects remain alive; ownership dictates lifetime. |
| "Clone and traversal can run while another thread edits the tree without rules." | Causes data races, iterator invalidation, and inconsistent snapshots; use synchronization or versioning. |

## 14. Practice Exercises and Hints

**Exercise 1 — Height and call stack.** A chain tree has `n=50,000` nodes. If traversed with recursive preorder, what is the maximum frame depth order? Why can an iterative version help?

*Hint:* `h=n-1=49,999` edges; call stack grows linearly. A loop with heap-allocated frames avoids runtime call-stack limits, though it still uses memory for state.

**Exercise 2 — Preorder sequence.** For tree `A` with children `[B,C]`, `B` with `[D,E]`, and `C` with `[F]`, write left-to-right preorder. With a push-all stack, why push `C` before `B`?

*Hint:* `A,B,D,E,C,F`. LIFO requires pushing in reverse desired order.

**Exercise 3 — Stack frame.** In preorder iterator frames, what does each frame store? What happens when a node's iterator runs out?

*Hint:* The current node and its next-child iterator. Pop the frame to return to the parent and advance the parent's iterator.

**Exercise 4 — Postorder.** Why keep an `expanded` state or iterator in frames when processing a node after its children?

*Hint:* You must know all subtrees have completed before appending/processing the parent node.

**Exercise 5 — BFS width.** A tree has 100,000 nodes where each node has at most one child. Roughly how large is the max BFS queue? What if the root has 99,999 children?

*Hint:* Chain: queue size around 1; star: queue can hold nearly 99,999 nodes after popping the root.

**Exercise 6 — Shallow vs. deep.** A shallow copy of `root` keeps the same `children` object. If a child is added through the copy, what happens to the source tree?

*Hint:* Because the child list is shared, the source tree also sees the new element; the two structures are not independent.

**Exercise 7 — Parent of a clone.** When cloning `child` from `source` to `target`, why set `child_copy.parent = target` instead of `source`?

*Hint:* Every link inside the target tree must point to target nodes; assigning `source` creates a cross-edge between the two trees.

**Exercise 8 — Cloning a subtree.** Node `X` has a parent in the source tree and three subtrees. When cloning starting at `X` as a standalone tree, what should `clone_X.parent` be? What about the parent links of its three children?

*Hint:* `None`; the three children must point their `parent` links to `clone_X`.

**Exercise 9 — Aliasing.** Two different child lists both hold references to the same node object `Q`. Is this a standard tree? What does `seen` detect?

*Hint:* No, `Q` has two logical parents. `seen` detects that a node identity was already encountered.

**Exercise 10 — Python GC.** A tree has bidirectional `parent` and `children` references. Why can it still be reclaimed after dropping the root reference, and why is immediate reclamation not guaranteed?

*Hint:* Cyclic GC detects objects no longer reachable from external roots; collection timing and heap return depend on the runtime.

**Exercise 11 — C++ destructor.** With deeply nested `unique_ptr` children, why can destroying `root` create a deep call stack? What does iterative teardown do before calling each node's destructor?

*Hint:* The parent's destructor destroys its `unique_ptr` vector, each destroying its child. Iterative teardown moves ownership of children out to a worklist, empties `children`, and then destroys the parent.

**Exercise 12 — Iterative destruction memory.** A C++ teardown function uses a `pending` vector of `unique_ptr`. For an `n`-node tree, what is worst-case auxiliary memory? What is the tradeoff with the call stack?

*Hint:* `O(n)` ownership handles; trades an `O(h)` deep call stack for a heap-allocated worklist vector.

**Exercise 13 — C++ cloning and exceptions.** Why must an iterative clone still consider target-tree cleanup if copying a value or resizing a vector throws an exception?

*Hint:* The target tree may be incomplete; `unique_ptr` cleans up automatically, yet its default destructor can still recurse deeply. Systems need cleanup respecting depth limits.

**Exercise 14 — Choosing a traversal.** An application computes each subtree's size and processes each parent after all children finish. Should it pick preorder, postorder, or level-order?

*Hint:* Postorder; subtree results are ready when processing the parent.

**Exercise 15 — Computing a sum.** Sketch an iterative traversal to sum integer values of all nodes without building an output list. What is the auxiliary memory of iterator frames?

*Hint:* Preorder or postorder frames summing values during visits; `O(h)` frames, excluding tree storage and one accumulator variable.

**Exercise 16 — Graphs.** A structure has a cycle and two paths reaching the same node. Why is standard tree cloning insufficient? What auxiliary structure is needed to clone a graph faithfully?

*Hint:* A memo mapping source nodes to cloned nodes, creating each clone once and rebuilding edges while preserving aliases and cycles.

---

**Key points to remember:** Deep trees push recursive call stacks to `O(h)`, risking runtime limits when `h≈n`. Use **iterator-frame stacks** for DFS to track next-child positions, or a **queue** for level-by-level BFS; analyze space by height `h` or width `w`, distinct from push-all stacks that can reach `O(n)`. **Deep cloning** must allocate new nodes and rewire `parent`/`children` to the new copies; **shallow copies** share state. In GC languages, drop owning references and manage external resources explicitly; in C++ with `unique_ptr`, watch out for recursive destructors and use an iterative worklist for very deep trees. Always validate tree invariants and specify payload-copy policies, ownership, and failure behavior.
