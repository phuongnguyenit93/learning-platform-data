# Maintaining Iterators and References During Rotations or Tree Reorganization

In the **Balanced Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, AVL trees, Red–Black Trees, and other balanced search structures frequently perform **rotations** or reorganize links to keep height small. These adjustments keep search, insertion, and deletion fast, yet raise an important API question: **Do an active tree iterator and a reference to a node remain valid after the tree changes structure?**

Left/right rotations can change a node's parent, left child, right child, and path from the root. Nevertheless, if a rotation only relinks existing nodes, **each node's identity stays unchanged and the inorder sequence remains intact**. Those two facts form the foundation for designing consistent iterators and handles.

This lesson distinguishes iterators that store a path stack from cursors that hold a node reference, explains how to update links and metadata on rotation, presents invalidation policies when a tree is mutated, and analyzes the differences among rotation, node deletion, and full-tree rebuilding. We will use Python examples with parent pointers, invariant-checked rotations, and API rules that tell callers when references stay usable.

In the broader data-structures picture, BSTs hold data in key order; arrays and linked lists store items by index or link; stacks and queues enforce LIFO/FIFO rules; hash tables prioritize key lookup; heaps prioritize extreme elements; graphs model general relationships. Deletion and rotation show why **structural invariants** must be preserved after every change.

## 1. Why Does Tree Rebalancing Affect Iterators?

A BST stores keys in order. An **inorder** traversal (Left → Node → Right) yields keys in ascending order. A balanced tree keeps height at O(log n), allowing search and updates to execute in logarithmic time.

To stay balanced, algorithms reshape the tree. For example, left-rotating around node `x`:

~~~text
Before:                   After left-rotating at x:

       x                         y
      / \                       / \
     A   y                     x   C
        / \                   / \
       B   C                 A   B
~~~

Before and after the rotation, the inorder sequence is:

~~~text
A → x → B → y → C
~~~

The link structure changed, yet **the sequence of nodes in inorder order did not change**.

### 1.1. Three Concepts to Separate

- **Key value:** data used to order the BST.
- **Node identity:** the specific node object holding that key/value.
- **Structural position:** parent/child relationships and the path from root to node.

A proper rotation normally preserves the key and identity of every node while changing the structural position of certain nodes. If implemented by allocating new nodes and copying data, identity can change even when the visible key sequence stays the same.

### 1.2. Why Do Users Care?

An iterator may hold:

- A stack of ancestors waiting to be revisited.
- A pointer to the current node.
- A precomputed pointer to the next node.
- The index or key of the current element.
- The tree's structure version at the time the iterator was created.

Each kind stores different state. A rotation can make **an old path stack no longer describe the current path**, while a direct reference to the node object itself remains valid.

A good API must explicitly specify how iterators and node references behave after an insertion, deletion, rotation, split/join, or rebuild. Never leave callers guessing.

## 2. Rotations Preserve Inorder Order While Changing Links

Consider a subtree with key intervals:

~~~text
             x
            / \
           A   y
              / \
             B   C

Every key in A < x < every key in B < y < every key in C.
~~~

Left-rotating at `x` produces:

~~~text
             y
            / \
           x   C
          / \
         A   B
~~~

After rotation:

- `A` still precedes `x`.
- `B` still follows `x` and precedes `y`.
- `C` still follows `y`.
- No keys were added, deleted, or modified.

Hence the inorder sequence `A, x, B, y, C` is unchanged.

Right rotation is symmetric:

~~~text
             y                       x
            / \                     / \
           x   C      ─────▶       A   y
          / \                         / \
         A   B                       B   C
~~~

The inorder sequence remains `A, x, B, y, C`.

### 2.1. What a Rotation Is Allowed to Change

| Property | After rotation |
|---|---|
| Set of nodes | Preserved. |
| Key/value inside each node object | Preserved if implemented by relinking. |
| Inorder order | Preserved. |
| Root of the rotated subtree | Changes. |
| Parent/left/right links | Change at certain nodes. |
| Node depth | Can increase or decrease. |
| Height and subtree metadata | Can change; must be updated. |
| Iterator storing paths via old links | Can become invalid. |

**Preserving inorder does not imply preserving structure.** This is the single most important distinction in this lesson.

## 3. Updating Links on Left and Right Rotation

We use nodes with four link/data fields (plus metadata): `key`, `value`, `left`, `right`, `parent`. Each node has at most one parent; root has `parent is None`.

### 3.1. Left Rotation

Left rotation around `x` requires `x.right` to exist. Let `y = x.right`, and `B = y.left`.

~~~text
        parent              parent
           \                   \
            x                   y
           / \                 / \
          A   y      →        x   C
             / \             / \
            B   C           A   B
~~~

Steps:

1. Record `x`'s old parent.
2. Move `y` into `x`'s old position (or make it root).
3. Attach `x` as `y`'s left child.
4. Move `B` to become `x`'s right child.
5. Update all corresponding parent pointers.

Never skip step 4: if `B` is not `None`, it must move from `y.left` to `x.right`, and `B.parent` must become `x`.

### 3.2. Right Rotation

Right rotation around `y` requires `y.left` to exist. Let `x = y.left`, and `B = x.right`.

~~~text
          y                  x
         / \                / \
        x   C      →       A   y
       / \                    / \
      A   B                  B   C
~~~

Symmetric steps:

1. Record `y`'s old parent.
2. Move `x` into `y`'s old position (or make it root).
3. Attach `y` as `x`'s right child.
4. Move `B` to become `y`'s left child.
5. Update parent pointers.

### 3.3. Python Code for a Tree with Parent Pointers

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    key: int
    value: object
    left: Node | None = None
    right: Node | None = None
    parent: Node | None = None
    height: int = 1
    subtree_size: int = 1


class BalancedBST:
    def __init__(self):
        self.root: Node | None = None
        self.size = 0
        self.mod_count = 0

    @staticmethod
    def _height(node: Node | None) -> int:
        return 0 if node is None else node.height

    @staticmethod
    def _subtree_size(node: Node | None) -> int:
        return 0 if node is None else node.subtree_size

    def _update(self, node: Node) -> None:
        node.height = 1 + max(
            self._height(node.left),
            self._height(node.right),
        )
        node.subtree_size = (
            1
            + self._subtree_size(node.left)
            + self._subtree_size(node.right)
        )

    def _replace_at_parent(self, old: Node, new: Node) -> None:
        parent = old.parent

        if parent is None:
            self.root = new
        elif old is parent.left:
            parent.left = new
        else:
            parent.right = new

        new.parent = parent

    def rotate_left(self, x: Node) -> Node:
        y = x.right
        if y is None:
            raise ValueError("Left rotation requires a right child")

        beta = y.left

        self._replace_at_parent(x, y)

        y.left = x
        x.parent = y

        x.right = beta
        if beta is not None:
            beta.parent = x

        # Update the lower node first, then the new upper node.
        self._update(x)
        self._update(y)

        self.mod_count += 1
        return y

    def rotate_right(self, y: Node) -> Node:
        x = y.left
        if x is None:
            raise ValueError("Right rotation requires a left child")

        beta = x.right

        self._replace_at_parent(y, x)

        x.right = y
        y.parent = x

        y.left = beta
        if beta is not None:
            beta.parent = y

        self._update(y)
        self._update(x)

        self.mod_count += 1
        return x
~~~

This core snippet illustrates rotating and updating `height`/`subtree_size` metadata. A complete self-balancing BST must also decide **when to rotate**, update balance factors or colors, and handle double rotations. Specific AVL/Red–Black rules are outside the scope of this implementation snippet.

A double rotation (left–right or right–left) is two consecutive single rotations; each step still preserves inorder order. If an API treats that entire sequence as a single operation, keep the same synchronization rule across the whole sequence and only expose iterator/version boundaries consistently. AVL must update height/balance factor; Red–Black Trees must also apply violation-fixup recoloring rules.

### 3.4. Why Update Metadata Bottom-Up?

After left rotation, `x` becomes the left child of `y`. Height and subtree size of `x` must be computed first, because `y`'s update formula depends on `x`'s new results.

Therefore:

1. `_update(x)`.
2. `_update(y)`.

Right rotation is symmetric: update the old node `y` (now lower) first, then update the new upper node `x`.

If additional metadata is maintained—such as key sums, min/max, subtree hashes, per-color node counts, or query statistics—it must likewise be updated in dependency order.

In the illustrative code, rotation updates metadata on the two directly participating nodes. When rotating a subtree not at the root, a full AVL/Red–Black class must also walk from the subtree's new root up through its ancestors and update dependent metadata above. `mod_count` must also increment on every topology operation tracked by the fail-fast contract, including insert, delete, rotation, and rebuild.

### 3.5. Changing Root and Parent Links

`_replace_at_parent` handles three possibilities:

- Old node was root: update `self.root`.
- Old node was left child: replace `parent.left`.
- Old node was right child: replace `parent.right`.

Then `new.parent` points to the old parent. When rotating at the root, `new.parent` must be `None`.

Forgetting any of these link updates may allow a small test to still print a valid inorder list while breaking upward parent walks, subsequent rotations, or node deletions.

## 4. Verifying Rotations with Invariants

A correct rotation must simultaneously preserve:

1. **BST order:** all left keys < node key < all right keys.
2. **Bidirectional links:** if `child` is a child of `parent`, then `child.parent is parent`.
3. **Root:** `root.parent is None`.
4. **Uniqueness:** no node appears under two parents.
5. **Metadata:** `height`, `subtree_size`, and aggregates reflect the current subtrees.
6. **Identity:** if only relinking, the old node objects remain the objects in the tree.

### 4.1. Structure Validation Function

~~~python
def validate_structure(tree: BalancedBST) -> bool:
    if tree.root is None:
        return tree.size == 0

    if tree.root.parent is not None:
        return False

    seen: set[Node] = set()

    def walk(node: Node | None, low=None, high=None, parent=None):
        if node is None:
            return True, 0, 0

        if node in seen:
            return False, 0, 0
        seen.add(node)

        if node.parent is not parent:
            return False, 0, 0
        if low is not None and not low < node.key:
            return False, 0, 0
        if high is not None and not node.key < high:
            return False, 0, 0

        left_ok, left_h, left_n = walk(node.left, low, node.key, node)
        right_ok, right_h, right_n = walk(node.right, node.key, high, node)

        expected_h = 1 + max(left_h, right_h)
        expected_n = 1 + left_n + right_n
        metadata_ok = (
            node.height == expected_h
            and node.subtree_size == expected_n
        )

        return left_ok and right_ok and metadata_ok, expected_h, expected_n

    ok, _, count = walk(tree.root)
    return ok and count == tree.size
~~~

The check uses `seen` by object identity to catch cycles or shared nodes. In a valid tree, every object appears exactly once.

This function checks BST ordering, parent pointers, node count, and height/size metadata. It **does not yet check the AVL balance condition** such as `abs(height(left) - height(right)) <= 1` at every node, nor Red–Black Tree color rules. Each balanced tree family needs an additional validator for its specific invariant.

### 4.2. Comparing Inorder Before and After

~~~python
def inorder_nodes(root: Node | None) -> list[Node]:
    result = []
    pending = []
    current = root

    while current is not None or pending:
        while current is not None:
            pending.append(current)
            current = current.left

        current = pending.pop()
        result.append(current)
        current = current.right

    return result


def keys_of(nodes: list[Node]) -> list[int]:
    return [node.key for node in nodes]
~~~

If a rotation is correct, the list of **node objects** in inorder sequence before and after must match by identity, not merely by key:

~~~python
a = Node(5, "A")
x = Node(10, "x")
b = Node(15, "B")
y = Node(20, "y")
c = Node(30, "C")

x.left, x.right = a, y
a.parent = x
y.parent = x
y.left, y.right = b, c
b.parent = y
c.parent = y

x.height, x.subtree_size = 3, 5
y.height, y.subtree_size = 2, 3
tree = BalancedBST()
tree.root, tree.size = x, 5

before_nodes = inorder_nodes(tree.root)
before_keys = keys_of(before_nodes)
tree.rotate_left(x)
after_nodes = inorder_nodes(tree.root)

assert tree.root is y
assert len(before_nodes) == len(after_nodes)
assert all(a is b for a, b in zip(before_nodes, after_nodes))
assert before_keys == keys_of(after_nodes)
assert validate_structure(tree)

# Right-rotate back to restore initial shape; identity stays intact.
tree.rotate_right(y)
assert tree.root is x
assert all(a is b for a, b in zip(before_nodes, inorder_nodes(tree.root)))
assert validate_structure(tree)
~~~

Checking identity is stronger than checking keys. If a program accidentally allocates new nodes and copies keys, key lists can match while external references to old objects no longer represent those nodes.

## 5. Path-Stack Inorder Iterator

A common inorder iterator uses a stack to hold pending ancestors:

1. On initialization, walk down the left spine from root, pushing each node onto the stack.
2. On `next()`, pop the top node from the stack.
3. If that node has a right child, walk down the left spine of its right subtree and push those nodes onto the stack.
4. Return the popped node.

~~~python
class InorderIterator:
    def __init__(self, root: Node | None):
        self.pending: list[Node] = []
        self._push_left(root)

    def _push_left(self, node: Node | None) -> None:
        while node is not None:
            self.pending.append(node)
            node = node.left

    def __iter__(self):
        return self

    def __next__(self) -> Node:
        if not self.pending:
            raise StopIteration

        node = self.pending.pop()
        self._push_left(node.right)
        return node
~~~

When the tree does not change during iteration, this iterator yields nodes in inorder order.

### 5.1. Stack Invariant

Before each `next()` call:

- The stack holds nodes already reached but not yet yielded.
- The top node is the unyielded node with the smallest key.
- Ancestors lower in the stack will be processed once their respective left branches finish.

This invariant relies on **left/right links observed when the stack was built**.

### 5.2. Why Can Rotation Break an Old Stack?

Consider the tree:

~~~text
        20
          \
           30
          /  \
         25  40
~~~

The iterator initializes the stack along the left path: `[20]`. Call `next()` once to receive `20`; the stack becomes empty.

Now left-rotate at `20`. The new tree has `30` as root, `20` as left child, and `40` as right child; `25` becomes the right child of `20`. Inorder before and after is `20, 25, 30, 40`. This is a classic left rotation to fix a right-leaning AVL node.

If you keep using the old stack:

1. The old stack is already empty, so the next call to `next()` stops immediately. Nodes `25`, `30`, `40` are skipped.

Therefore, even though the inorder sequence of the **whole tree** did not change, an iterator relying on the old stack can skip nodes, repeat nodes, or yield the wrong order:


**Conclusion:** a stack iterator is a partial snapshot of a structural path. If tree topology changes between `next()` calls, you cannot assume the old stack stays valid merely because whole-tree inorder is preserved.

### 5.3. When Is a Stack Iterator Safe?

- The tree is immutable for the entire lifetime of the iterator.
- The API locks the tree while the iterator is active.
- The iterator is designed to detect structural changes and raise an error.
- The iterator has a mechanism to update its stack on rotation, proven correct for every supported modification.

The last option is far more complex. For typical tree libraries, **fail-fast or forbidding mutation during iteration** is much easier to control.

## 6. Cursor Holding the Current Node and Computing Successor from Live Links

An alternative is a cursor that stores only a **reference to the current node**. When stepping forward, it computes the inorder successor from the live links.

Successor rule for a node `x`:

- If `x.right` exists, the successor is the minimum node of the right subtree: go right once, then all the way left.
- If `x.right` does not exist, walk up `parent` until you step up from a left child. The first such parent is the successor.
- If no such parent exists, `x` is the last node in inorder order.

~~~python
def successor(node: Node) -> Node | None:
    if node.right is not None:
        current = node.right
        while current.left is not None:
            current = current.left
        return current

    current = node
    parent = current.parent

    while parent is not None and current is parent.right:
        current = parent
        parent = parent.parent

    return parent


def predecessor(node: Node) -> Node | None:
    if node.left is not None:
        current = node.left
        while current.right is not None:
            current = current.right
        return current

    current = node
    parent = current.parent

    while parent is not None and current is parent.left:
        current = parent
        parent = parent.parent

    return parent
~~~

### 6.1. Cursor by Node Identity

~~~python
class NodeCursor:
    def __init__(self, current: Node | None):
        self.current = current

    def value(self):
        if self.current is None:
            raise StopIteration
        return self.current.key, self.current.value

    def next(self) -> bool:
        if self.current is None:
            return False
        self.current = successor(self.current)
        return self.current is not None

    def previous(self) -> bool:
        if self.current is None:
            return False
        self.current = predecessor(self.current)
        return self.current is not None
~~~

If rotations only relink nodes, the `current` reference still points to the exact same object. When `successor(current)` is called, the algorithm reads the latest parent/child links and can continue from the proper inorder position.

### 6.2. Why Can a Node Cursor Survive Rotation?

A rotation preserves the node set and inorder order. As long as `current` remains a live node in the tree:

- The `current` object is not replaced.
- Its parent/child relationships may change.
- `successor` reads live topology rather than relying on a stale ancestor stack.
- Because inorder does not change, the successor under the new structure is still the next element in order.

Therefore, a **cursor based on node identity + parent pointers** can be designed to survive rotations. This holds only if rotations update all links completely and never delete or replace the `current` object.

For example, variables `a`, `x`, `b`, `y`, `c`, and `tree` were created in section 4.2. The cursor starts at `a`; we left-rotate at `x` before requesting the next elements:

~~~python
cursor = NodeCursor(a)
tree.rotate_left(x)

expected = [(5, "A"), (10, "x"), (15, "B"), (20, "y"), (30, "C")]
assert cursor.value() == expected[0]
for pair in expected[1:]:
    assert cursor.next()
    assert cursor.value() == pair
assert not cursor.next()

# Restore initial shape for subsequent examples.
tree.rotate_right(y)
assert validate_structure(tree)
~~~

The cursor still yields the exact order because each step calls `successor` over live links. Using the old stack iterator over the same change could skip the new root as in section 5.2.

### 6.3. Limitations of This Approach

- Each successor lookup can take O(h) in the worst case.
- Requires accurate parent pointers.
- If the current node is deleted, the cursor becomes a reference to a node detached from the tree.
- If the tree is rebuilt by allocating new nodes, old references no longer point to nodes in the new tree.
- If rotations and cursor reads run concurrently without synchronization, the cursor can observe half-updated state.

A node-based cursor withstands rotation better than a stack iterator, yet **is not automatically safe under every mutation**.

## 7. Iterator Precomputing the Next Successor

Some loops want to delete the current node and continue to the next node. You can precompute the successor:

~~~python
current = minimum(tree.root)

while current is not None:
    next_node = successor(current)

    # Process current; may delete current per defined API.
    process(current)

    current = next_node
~~~

This is helpful when deletion can detach `current`, since the loop already saved a reference to the next node prior to removal.

However, distinguish carefully:

- **Deleting current:** `next_node` may remain alive if deletion relinks other nodes without deleting the next node.
- **Deleting next_node inside the callback:** the saved reference also becomes invalid.
- **Copying payload on two-child deletion:** the `current` node object may stay alive while its key/value change; the reference and key identity may no longer match what the caller expects.
- **Rebuild:** every node may be replaced; old references may no longer belong to the tree.

If an API supports deletion during iteration, specify clearly whether the iterator may delete **only the current element**, any element, or allow arbitrary updates.

## 8. Invalidation Policies for Iterators

No single behavior fits every library. There are three common policies; what matters is **publishing the contract explicitly**.

### 8.1. Fail-Fast: Detect Mutation and Raise an Error

The iterator stores `expected_mod_count` at creation. Each `next()` compares it against `tree.mod_count`. If the structure changed according to the tree's tracking policy, the iterator raises `RuntimeError` or an iterator-invalidated exception.

~~~python
class ConcurrentModificationError(RuntimeError):
    pass


class FailFastInorderIterator:
    def __init__(self, tree: BalancedBST):
        self.tree = tree
        self.expected_mod_count = tree.mod_count
        self.pending: list[Node] = []
        self._push_left(tree.root)

    def _push_left(self, node: Node | None) -> None:
        while node is not None:
            self.pending.append(node)
            node = node.left

    def __iter__(self):
        return self

    def __next__(self) -> Node:
        if self.expected_mod_count != self.tree.mod_count:
            raise ConcurrentModificationError(
                "Tree was modified while iterator was active"
            )

        if not self.pending:
            raise StopIteration

        node = self.pending.pop()
        self._push_left(node.right)
        return node
~~~

Whenever the tree performs a rotation, insert, delete, or rebuild, it increments `mod_count` per convention. The iterator detects the change on the next `next()` call.

**Pros:** simple, avoids silently returning a corrupted sequence.

**Cons:** the iterator invalidates even when a rotation did not alter inorder order or the key set. Fail-fast prioritizes clarity and bug detection over continuity.

`mod_count` is only a detection mechanism under properly synchronized access; it does not provide thread safety on its own and does not replace locks or atomic protocols.

### 8.2. Stable Cursor: Keep Node References Across Rotations

An API can promise:

- Rotations only relink existing nodes.
- Node identity is preserved.
- Cursors store the current node and compute successor from live parent/child links.
- Inserting or deleting other nodes has separately specified behavior.
- Deleting the node referenced by a cursor invalidates the cursor or advances it to the successor per contract.
- Rebuilding by replacing nodes invalidates old cursors unless remapping exists.

**Pros:** internal rotations do not break cursors; useful when iterators/cursors must remain stable across rebalancings.

**Cons:** requires maintaining parent pointers and tightly controlling deletion/rebuild; you cannot keep a stale path stack and still claim stability.

### 8.3. Snapshot Iterator: Traverse a Snapshot

When creating an iterator, the tree captures a snapshot of `(key, value)` pairs or stable handles. The iterator traverses the snapshot independently of subsequent tree structure changes.

~~~python
def snapshot_inorder(tree: BalancedBST):
    # Snapshot payloads in inorder order.
    return [
        (node.key, node.value)
        for node in inorder_nodes(tree.root)
    ]


snapshot = snapshot_inorder(tree)
for key, value in snapshot:
    process(key, value)
~~~

**Pros:** caller gets a stable sequence; later mutations do not affect the snapshot.

**Cons:** requires O(n) space and time to build the snapshot; if the snapshot only keeps references to mutable value objects, payloads are not deeply snapshotted. Specify clearly whether the snapshot is shallow or deep.

### 8.4. Weakly Consistent Iterator

Some systems allow iterators to keep observing a mutating tree without promising to reflect all updates as a point-in-time snapshot. For instance, the iterator may observe some new items or skip deleted items depending on timing.

This policy is useful in certain concurrent structures, yet its guarantees must be stated precisely: no duplicate node visits? May inserts be missed? Can deleted nodes be returned? Is ordering guaranteed? If you cannot state those properties clearly, do not call an iterator weakly consistent just to avoid defining invalidation.

### 8.5. Comparison Table

| Policy | Rotation | Insert/delete | Iterator space | Best suited when |
|---|---|---|---|---|
| **Fail-fast stack iterator** | Invalid immediately if rotation increments mod_count | Invalid when structure changes | O(h) | Simple contract and catching misuse matter |
| **Node-identity cursor** | Can continue if relinking preserves nodes | Needs rules when current node is deleted/replaced | O(1) reference | Cursor must survive rotations |
| **Snapshot** | Unaffected | Unaffected | O(n) | Stable sequence needed while tree keeps changing |
| **Weakly consistent** | Design-dependent | Observes changes per custom rules | Implementation-dependent | Concurrent structure with well-defined contract |

## 9. Distinguishing Structural Modification from Value Mutation

Not every change affects iterators the same way.

- **Updating the value of an existing key:** does not change topology or key order. A node-based iterator can continue, though the value read may be the new value.
- **Inserting a new key:** changes the element set and topology; iterators may miss or see the new item depending on design.
- **Deleting a key:** a node disappears from the tree; iterators holding a reference to that node need invalidation or repositioning.
- **Rotation:** key set and inorder are unchanged, yet topology changes.
- **Rebuild:** may keep key set and order yet allocate new nodes, breaking old identities.
- **Changing comparator or mutating key in place:** can break the BST invariant; must delete and reinsert or rebuild the tree.

Hence a single `mod_count` can increment on **every structural modification**, including rotation, in a fail-fast design. To let iterators survive rotations while invalidating when the key set changes, you can track `topology_version` and `content_version` separately; cursors/iterators must check whichever version their contract requires.

Never let users mutate `node.key` directly on a public BST. If a key changes order, the node may sit in the wrong branch. The API should provide a key-change operation equivalent to remove + insert.

## 10. Node References and Stable Handles

A **node reference** is a direct reference to the node object. A **handle** is an API-issued identifier that can look up a node without exposing internal layout.

The two concepts may coincide in one implementation yet differ in contract:

- Node references are usually tied directly to object lifetime.
- Handles can be validated by owner, ID, and generation before access.
- Handles can be invalidated upon node deletion even while the object's memory still exists.
- Handles can survive rotations if node identity stays unchanged.

### 10.1. Rotations Should Relink Instead of Copying Payloads

If a caller holds references to nodes `x` and `y`, left-rotating around `x` should change links so `y` becomes the parent of `x`. There is no need to create new objects or copy `x.key` into object `y`.

~~~text
Before: object x holds key=10, object y holds key=20
After:  object y still holds key=20, object x still holds key=10
        only parent/left/right relationships change
~~~

Thanks to this:

- `ref_x` still points to the node with key 10.
- `ref_y` still points to the node with key 20.
- Node handles do not change meaning merely because of rotation.
- Identity-based cursors can compute successor under the new structure.

### 10.2. Node Deletion and Detached State

When a node is deleted, the implementation should clearly define old references:

1. **Immediately invalid:** callers must not use the node after deletion.
2. **Detached handle:** the node still exists yet is no longer part of the tree; tree API operations reject it.
3. **Generational handle:** ID is valid only when generation matches; if a slot is reused, old handles never accidentally point to a new node.
4. **Node object still alive:** Python references can keep the object in memory, which does not mean the node is still a tree member.

An object still residing in RAM does not mean a **logical reference remains valid in the structure**.

### 10.3. Handles with Owner and Generation

A general design can represent a handle as `(tree_id, node_id, generation)`. On access:

- Check the handle belongs to the right tree.
- Check the node ID still exists.
- Check the generation matches.
- Only then return the node or payload.

When deleting a node, increment generation or mark the ID invalid. If the ID is reused for another node, old handles will still fail validation rather than misidentifying the new node.

This technique is useful in arena/array-backed trees or handle-managed systems, though not mandatory for a simple Python BST.

## 11. Rebuild and Reorganizing the Entire Tree

Rotation is a local change. Another algorithm can rebuild the entire tree from its sorted inorder sequence:

1. Traverse the tree and collect nodes in inorder order.
2. Pick the middle node as root.
3. Recursively build the left tree from the first half and right tree from the second half.
4. Reassign parent pointers and metadata.

If **reusing the exact old nodes**, identity can be preserved while nearly all parent/child links change. If **allocating new nodes**, old references no longer point to nodes in the new tree.

### 11.1. Rebuilding with Existing Nodes

Keep the inorder node list and rewire them into a balanced tree:

~~~python
def rebuild_balanced_from_nodes(nodes: list[Node]) -> Node | None:
    def build(lo: int, hi: int, parent: Node | None) -> Node | None:
        if lo >= hi:
            return None

        mid = (lo + hi) // 2
        root = nodes[mid]
        root.parent = parent

        root.left = build(lo, mid, root)
        root.right = build(mid + 1, hi, root)

        root.height = 1 + max(
            0 if root.left is None else root.left.height,
            0 if root.right is None else root.right.height,
        )
        root.subtree_size = (
            1
            + (0 if root.left is None else root.left.subtree_size)
            + (0 if root.right is None else root.right.subtree_size)
        )
        return root

    return build(0, len(nodes), None)
~~~

This function demonstrates **node reuse**. The caller must collect `nodes` from a single valid tree in inorder order and update `tree.root` with the result. The function does not modify `tree.size` or `mod_count`; the managing tree class must perform those updates.

### 11.2. Rebuilding with New Nodes

If a new node object is created for each key, snapshots or iterators holding references to old nodes will not automatically point to the new nodes. Key/value sequences may be identical, yet **identity changes**.

To keep stable references across a rebuild, you can:

- Reuse old nodes and only relink them.
- Issue handle IDs independent of node addresses and maintain an ID → new-node map.
- Provide key/value snapshots instead of node references.
- Document that rebuild invalidates all old node references and iterators.

Pick a clear policy before designing the API; never promise stable references if the implementation replaces all objects.

### 11.3. Rebuild Can Break a Stack Iterator Even While Nodes Stay Alive

Even when reusing nodes, an iterator holding an ancestor stack from the old structure can still break. **Preserving node identity is not enough to preserve the validity of a saved path.** A cursor holding only the current node and computing successor via live links has a chance to continue, provided nodes remain alive and inorder order is preserved.

## 12. Iterator Supporting Deletion of the Current Element

An API may provide `iterator.remove()` to delete the just-yielded element. This requires careful design:

- The iterator must know the current node.
- If using a successor cursor, compute and save the next node before deleting current.
- The deletion must update the iterator's own state or its own `expected_mod_count`.
- Other active iterators may invalidate under the fail-fast policy.
- If deleting current copies the successor's payload into current, the `current` node object may stay alive while its key changes; "delete the just-yielded item" semantics must be defined by key/entry, not solely node identity.

Conceptual skeleton:

~~~text
Iterator init:
    next_node = minimum(root)
    current = None

advance():
    current = next_node
    if current is None:
        return END
    next_node = successor(current)   # save before current might be deleted
    can_remove = true
    return current

remove_current():
    require can_remove
    tree.delete_node_by_transplant(current)
    current = None
    can_remove = false
~~~

This rule assumes deletion **detaches the actual `current` object** via transplant rather than copying a successor's payload into it. Because `next_node` was computed ahead of time, it remains the next node provided deletion does not remove that node itself. If deletion copies payload and removes the successor itself, a saved `next_node` reference can become invalid. Any other mutation that deletes `next_node` or rebuilds the tree must also invalidate the cursor per contract.

## 13. Versioning and Synchronization

A tree may be accessed from multiple code paths or threads. In a concurrent environment, a rotation involves multiple link writes. Readers must never observe a half-completed state such as:

- `parent.left` already points to `y`,
- yet `y.left` does not yet point back to `x`,
- or `beta.parent` has not yet been updated.

A simple sequential implementation can hold an **exclusive lock** during rotation and a read lock for iterators. More optimized systems can use versioning, read-copy-update, or another synchronization protocol, provided readers are proven to see only valid states.

### 13.1. Version Counter for Fail-Fast

Every structural modification increments `mod_count`. The iterator stores an expected version. The condition:

\[
expected\_version = tree.mod\_count
\]

must hold before every subsequent read.

If not, the iterator reports invalidation. In a multithreaded system, counters must be read/written with proper synchronization; a plain integer increment in illustrative code is not a complete memory-ordering protocol.

### 13.2. Topology Version and Content Version

Two counters can be used:

- `topology_version`: increments whenever parent/left/right links change, including rotation, split, join, rebuild, insert/delete.
- `content_version`: increments when keys/values or the entry set change per contract.

A stack iterator relying on topology must check `topology_version`. A key/value snapshot may only need to capture content at creation time. A node-identity cursor may permit topology changes while still checking that the node has not been deleted and still belongs to the tree.

This classification is useful when an API wants cursors to survive rotations while still catching deletions or rebuilds.

## 14. Choosing an Iterator/Cursor by Requirement

| Requirement | Suitable design | Limitations to document |
|---|---|---|
| Tree unchanged during traversal | Stack-based inorder iterator | O(h) stack; mutation invalidates. |
| Cursor must continue across rotations | Node reference + parent pointer + live successor | Node must stay alive; other mutations need explicit rules. |
| Must delete current item during traversal | Dedicated cursor integrated with deletion | Must handle saved successor and identity semantics. |
| Need stable sequence while tree mutates | Snapshot iterator | O(n) time/space; must define shallow/deep snapshot. |
| Must detect iterator use after mutation | Fail-fast with version counter | Raises error instead of continuing. |
| Need handles durable across storage relocation | ID + generation + owner map | Costs metadata and handle lookup step. |
| Must rebuild while keeping node references | Rebuild by relinking old nodes | Stack iterators may still invalidate. |

An API can offer multiple forms: a simple inorder iterator (fail-fast), a node cursor for advanced operations, and a snapshot when callers need stability. Avoid using the same name "iterator" for different guarantees without documenting them clearly.

### 14.1. Time and Space Complexity

Let `n` be the number of nodes and `h` be tree height. Bounds below assume reading/writing a link, comparing keys, and updating a metadata field cost O(1).

| Operation | Time | Auxiliary space |
|---|---:|---:|
| Single left/right rotation | O(1) | O(1) |
| Update metadata of nodes directly in rotation | O(1) | O(1) |
| Update metadata along ancestors after subtree rotation | O(h) | O(1) if iterative |
| Initialize inorder stack iterator | O(h) | O(h) |
| One `next()` of stack iterator | O(1) amortized | O(h) total stack |
| Traverse all n nodes via stack iterator | O(n) | O(h) excluding result |
| Compute one successor/predecessor via parent pointer | O(h) worst-case | O(1) |
| Traverse entire tree via successor cursor | O(n) total, O(1) amortized per step | O(1) reference |
| Create inorder snapshot | O(n) | O(n) |
| Rebuild from inorder node list | O(n) | O(n) for list; O(log n) recursion stack if new tree balanced |

A single successor may climb nearly to the root and descend into a subtree, giving an O(h) worst case. Yet when traversing the entire tree sequentially, each edge is traversed a constant number of times; the total is O(n), so the amortized average cost per step is O(1).

## 15. Common Pitfalls

1. **Thinking rotations change inorder order.** Proper rotations preserve key order despite changing topology.
2. **Thinking unchanged inorder means all iterators are safe.** Iterators storing a path stack may depend on stale links.
3. **Updating only left/right while forgetting parent.** Successor/predecessor cursors and later operations can fail.
4. **Forgetting to update root when rotating at root.** The new root must have `parent=None`.
5. **Reattaching the beta subtree without updating beta.parent.** Bidirectional links become inconsistent.
6. **Updating height/size in the wrong order.** The lower node must be updated before the new upper node.
7. **Copying payloads in rotation to simulate rotating.** This can alter identity/meaning of external references; standard rotations relink nodes.
8. **Keeping a stack iterator across rotation without invalidation or stack repair.** Can skip or duplicate nodes.
9. **Assuming a node reference stays valid after delete.** An object remaining in RAM does not mean the node is still a tree member.
10. **Rebuilding with new nodes while claiming old handles still point to the right nodes.** Requires ID remapping or explicit invalidation.
11. **Computing successor ahead of time then deleting that successor inside the callback.** The saved next reference becomes invalid.
12. **Allowing callers to mutate keys directly.** A changed key can break the BST invariant; require remove + insert or a safe key-change API.
13. **Using mod_count as a thread-safety mechanism.** Version counters only detect certain changes; they do not replace locks or atomic protocols.
14. **Treating rotation identically to insert/delete.** Rotation changes topology without changing the entry set; APIs may distinguish topology/content versions.
15. **Overlooking mutable value references.** A shallow snapshot does not freeze referenced value objects.
16. **Not defining cursor behavior when its current node is deleted.** Must invalidate, advance to successor, or specify another clear contract.

## 16. Self-Check

**Question 1.** What precondition is required for a left rotation around `x`?

**Answer:** `x.right` must exist. The right child moves up to `x`'s position, while `x` becomes that node's left child.

**Question 2.** Does left rotation change the inorder sequence?

**Answer:** No. The sequence `A, x, B, y, C` before and after remains intact; only parent/child links change.

**Question 3.** Why can a stack-based iterator break after a rotation?

**Answer:** The stack holds pending ancestors/branches recorded under the earlier topology. Rotation can alter ancestor relationships, so the old stack no longer represents the active traversal path.

**Question 4.** Why can a cursor holding only the current node continue across a rotation?

**Answer:** If the rotation relinks existing nodes and preserves identity, the cursor still points to the same object. Computing successor from live parent/child links uses the new topology while inorder remains preserved.

**Question 5.** What must be updated on a left rotation?

**Answer:** `y`'s placement in the old parent or root; `y.left=x`; `x.parent=y`; `x.right=beta`; and `beta.parent=x` if beta exists. Then update metadata.

**Question 6.** Why update the lower node's height before the upper node's height after rotation?

**Answer:** The upper node's metadata depends on the new height/size of the subtree beneath it. Updating bottom-up uses accurate data.

**Question 7.** What does a fail-fast iterator do when `mod_count` changes?

**Answer:** It detects a version mismatch with the version at iterator creation and raises an invalidation error instead of continuing with a potentially broken stack.

**Question 8.** Must rotations invalidate node handles?

**Answer:** Not necessarily. If rotations only relink and preserve object identity, node-based handles can remain valid. The API must update all links and document this clearly.

**Question 9.** How does rebuilding a tree with newly allocated nodes affect old references?

**Answer:** Old references may still point to old objects, yet those objects are no longer nodes of the new tree. Invalidation or a handle-remapping table is required.

**Question 10.** Does `mod_count` guarantee multithreaded safety?

**Answer:** No. It helps detect mutations under a fail-fast contract, yet does not prevent readers from observing partially updated links. Locks or a synchronization protocol are required.

**Question 11.** When deleting the current node inside an iterator, why might successor need to be computed beforehand?

**Answer:** After deletion, the current node may be detached so successor cannot be called on it. Saving successor beforehand allows continuing if the next node stays alive and deletion does not change identity in a contract-breaking way.

**Question 12.** What is the trade-off of a snapshot iterator?

**Answer:** The captured sequence does not change as the tree mutates, yet requires O(n) time and space; you must specify whether payloads are shallow- or deep-copied.

## Takeaways

- **Rotations preserve inorder order and can preserve node identity**, yet change local root, parent/left/right links, depths, and metadata.
- **Stack-based iterators** depend on saved paths; they require an immutable tree, fail-fast checks, or a proven stack-update mechanism.
- **Node-identity cursors** can survive rotations if the tree relinks properly and the cursor computes successor/predecessor from live links; deleted or replaced nodes need explicit rules.
- **Fail-fast, stable cursor, snapshot, and weakly consistent** are distinct contracts. Publish exact behavior on insert, delete, rotate, and rebuild.
- **Node reference is not synonymous with node membership:** an object can remain in memory after being detached from the tree. Owner/generation handles help catch stale references.
- When rotating or reorganizing a tree, preserve BST invariants, parent/child links, root, and metadata; in concurrent systems, also guarantee readers never observe half-completed updates.
