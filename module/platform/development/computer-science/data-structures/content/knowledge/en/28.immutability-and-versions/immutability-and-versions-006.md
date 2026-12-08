# Path Copying in Trees When Updating a Key

A search tree can be updated in the traditional way: walking from the root to the key to be changed and mutating pointers along the path. That approach is fast and frugal with allocations, yet every variable holding the same root will see the new state. If we need to preserve an old snapshot for undo, historical queries, or allowing multiple tasks to read different versions, we need a different way to update.

**Path copying** is a technique for creating a new version of a tree by recreating only the nodes along the path from the root to the update position. Subtrees not on the path are shared intact with the old version. Because shared nodes must be immutable, having a new version reference an old subtree does not alter history.

For a tree of height h, an update operation typically creates O(h) new nodes. If the tree is balanced, `h=O(log n)`, so an update only needs to create O(log n) nodes instead of copying all O(n) nodes. For an unbalanced BST, h can be O(n); path copying remains correct, though it does not automatically balance the tree.

This lesson belongs to the **Immutability and Versions** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/memory complexity to select suitable structures. This lesson focuses on **path copying in trees when updating a key**, covering insert, delete, successor, structural sharing, version root management, and cost trade-offs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why updating a tree in place loses the state of old versions.
2. Describe path copying and determine which nodes need to be recreated.
3. Distinguish new nodes on the update path from shared subtrees.
4. Maintain the BST invariant when creating a new root.
5. Implement immutable insert, including the case where the key already exists.
6. Implement immutable delete for nodes with zero, one, or two children.
7. Use successor and delete-min to remove a node with two children.
8. Track metadata such as subtree size in new nodes.
9. Analyze the number of allocated nodes in terms of height h.
10. Explain why balanced trees give path copying an O(log n) cost.
11. Recognize path copying in AVL/red-black trees and the role of rotations.
12. Manage multiple roots, snapshots, history branches, and version lifetimes.

## 2. The Problem: Updating While Preserving the Old Version

Suppose an initial search tree contains keys 1, 3, 6, 8, 10, 12, 14:

```text
             8
           /   \
          3     12
         / \   /  \
        1   6 10  14
```

If the program modifies the tree directly to add key 4, the old root also leads to the state containing 4. A pre-update snapshot no longer exists.

Path copying creates a new root. Nodes on the path to key 4's position are recreated; unaffected subtrees are shared:

```text
Version V0:                  Version V1:
             8                            8'
           /   \                        /    \
          3     12                     3'     12
         / \   /  \                   / \    /  \
        1   6 10  14                 1   6' 10  14
                                          /
                                         4

Nodes 8 and 3 are newly created.
Node 6 is newly created to point to node 4.
Node 1 and the entire subtree rooted at 12 are shared.
V0 remains the original tree.
```

The primes in the diagram denote new node instances, not different keys. Unprimed nodes are the old nodes shared between both versions.

## 3. The Root Is the Identifier of a Version

With a persistent structure, tree state is determined by the root. One variable holds the root of version V0; after an update, the function returns root V1:

```python
v0 = root
v1 = insert(v0, 4)

# v0 still points to the pre-update tree.
# v1 points to the new tree.
```

There is no need to copy or mutate the old root. The new root is a different node, while its children can be new nodes or shared old nodes. If an update does not change the key set, the function can return the original root itself.

## 4. How Does Path Copying Work?

For a search operation traversing the path:

\[
root\rightarrow v_1\rightarrow v_2\rightarrow\cdots\rightarrow v_h,
\]

we perform:

1. Read old nodes according to search rules.
2. At the change location, create a new node representing the result.
3. While unwinding, create a new parent node with one pointer to the new branch.
4. Attach the other child using the old subtree because that branch did not change.
5. Return the new root; never modify any old node.

```text
              old root
                 |
              node A
                 |
              node B
                 |
          update location

Unwinding:
new node B' -> new node A' -> new root

Unchanged branches at each level still point to old subtrees.
```

This technique is also called **copy-on-path**. It is a way to implement persistent updates using structural sharing.

## 5. Prerequisite: Nodes Must Be Immutable

Suppose two versions both reference a subtree T. If nodes in T can be mutated, updating version V1 can also alter V0. Sharing is then no longer safe.

An immutable node typically has:

- A key or value fixed at creation.
- Left and right children fixed after creation.
- Metadata such as height or subtree size computed at creation.
- No public API allowing fields to be mutated afterward.

A new node is created with all fields upfront. If a child or metadata needs to change, we create a new parent node instead of reassigning fields on the old node.

## 6. The BST Invariant Must Be Preserved

For distinct keys and standard ascending order:

- Every key in the left subtree of node x is smaller than x.
- Every key in the right subtree of node x is larger than x.
- Both subtrees must also satisfy the BST invariant.

Path copying does not alter ordering rules. It only changes how the new state is built. After each insert or delete, the new root must represent a valid BST; the old root still represents the previous BST.

If an application allows duplicate keys, a convention must be established upfront: ignore duplicates, count multiplicity at the node, or place duplicates consistently on one side. The examples in this lesson use **set semantics**: each key appears at most once.

## 7. Immutable Insert: Creating Nodes While Unwinding

To insert key x:

1. If encountering an empty tree, create a new leaf node.
2. If x equals the current node's key, there is no change; return the old node.
3. If x is smaller, recursively insert into the left subtree.
4. If the left subtree did not change, return the old node.
5. If the left subtree changed, create a new node with the new left child and old right child.
6. Handle the case where x is larger symmetrically on the right subtree.

Pseudocode:

```text
INSERT(node, x):
    if node is NIL:
        return NEW_NODE(x)

    if x == node.key:
        return node

    if x < node.key:
        new_left = INSERT(node.left, x)
        if new_left is node.left:
            return node
        return NEW_NODE(node.key, new_left, node.right)

    new_right = INSERT(node.right, x)
    if new_right is node.right:
        return node
    return NEW_NODE(node.key, node.left, new_right)
```

Each time we unwind through a node on the search path, we create a replacement node. The unvisited branch retains the old reference.

## 8. Version-by-Version Insert Example

Start with V0:

```text
V0:
       8
      / \
     3  12
```

Inserting 5 creates V1:

```text
V1:
       8'
      /  \
     3'  12
       \
        5

V0 is still:
       8
      / \
     3  12
```

Node 12 is shared. Root 8 and node 3 must be recreated because their left-side linkage in the new version leads to the new path.

If key 5 is inserted again into V1, the key set does not change. A set implementation can return the same root V1 without creating any additional nodes.

## 9. Immutable Delete: Three Cases

Deleting key x still locates the node by BST search. Upon reaching the node to delete, there are three cases:

**Zero children:** replace the node with an empty tree.

**Exactly one child:** replace the node with that child subtree directly. There is no need to copy the child subtree because it does not change.

**Two children:** choose the successor (the smallest key in the right subtree) or predecessor (the largest key in the left subtree). The example uses successor:

1. Get the successor key.
2. Delete the successor from the right subtree.
3. Create a new node containing the successor key, the old left child, and the new right subtree.

Nodes on the path from the root to the deleted node are recreated during unwinding. The path from the deleted node to the successor may also need to be recreated.

## 10. Why Does the Successor Work?

The successor is the smallest key larger than the current key. For a node x with two children:

- Every key in the left subtree is smaller than x.
- Every key in the right subtree is larger than x.
- The successor is the smallest key in the right subtree.

Replacing x with the successor does not violate BST ordering: every key on the left remains smaller than the successor, and every remaining key in the right subtree is larger than the successor.

The successor has no left child. It may have zero right children or one right child; therefore, deleting the successor reduces simply to replacing it with its own right subtree.

## 11. Deleting the Successor with `delete-min`

The `delete-min` function finds the leftmost node in a tree:

- If the current node has no left child, return its right subtree.
- If it has a left child, recursively delete the min in the left subtree and create a new node along the unwinding path.

Pseudocode:

```text
DELETE_MIN(node):
    if node.left is NIL:
        return node.right

    new_left = DELETE_MIN(node.left)
    return NEW_NODE(node.key, new_left, node.right)
```

This is also path copying. Nodes on the path to the min are recreated; right subtrees along the path are shared.

## 12. Updating a Value at a Key

For a map storing key-value pairs, replacing the value of key x follows the same pattern:

1. Locate x by BST search.
2. Create a new node at x's position with the new value while keeping both old subtrees.
3. Recreate each parent node on the unwinding path.
4. Share all subtrees off the path.

If the key does not exist, the API may return an error, return the old root, or perform an insert depending on the contract. Do not silently mix update and insert semantics if the application needs to distinguish them.

For a set storing only keys, updating a key is usually expressed as deleting the old key and inserting the new key. This creates up to two update paths and can create more nodes than a dedicated operation.

## 13. Metadata Must Be Recomputed Together with the Node

Tree nodes often store extra metadata:

- `size`: number of nodes in the subtree.
- `height`: subtree height.
- `sum`: sum of subtree values.
- `min` or `max`: extrema in the subtree.
- `hash`: content hash of the subtree.

When creating a new node, metadata must be computed from the node's value and the metadata of its two new children:

\[
size(v)=1+size(v.left)+size(v.right).
\]

When reusing an old node for an unchanged subtree, that subtree's metadata remains valid and is shared along with the node. Never mutate metadata on an old node after creating a new version.

For example, if a new parent node points to a new left child and an old right child, `size` must be computed from both of these children, not copied blindly from the old parent node's metadata.

## 14. Python Implementation: Persistent BST

The following example implements a persistent BST with set semantics. Nodes use a frozen dataclass; the `size` field is computed at creation. Insert and delete operations return a new root and share unchanged subtrees.

```python
from dataclasses import dataclass
from typing import Iterator, Optional


@dataclass(frozen=True)
class Node:
    key: int
    left: Optional["Node"] = None
    right: Optional["Node"] = None
    size: int = 1


def size(node: Optional[Node]) -> int:
    return 0 if node is None else node.size


def make_node(
    key: int,
    left: Optional[Node] = None,
    right: Optional[Node] = None,
) -> Node:
    return Node(
        key=key,
        left=left,
        right=right,
        size=1 + size(left) + size(right),
    )


def contains(root: Optional[Node], key: int) -> bool:
    node = root
    while node is not None:
        if key == node.key:
            return True
        node = node.left if key < node.key else node.right
    return False


def insert(root: Optional[Node], key: int) -> Node:
    if root is None:
        return make_node(key)

    if key == root.key:
        return root

    if key < root.key:
        new_left = insert(root.left, key)
        if new_left is root.left:
            return root
        return make_node(root.key, new_left, root.right)

    new_right = insert(root.right, key)
    if new_right is root.right:
        return root
    return make_node(root.key, root.left, new_right)


def minimum(root: Node) -> Node:
    node = root
    while node.left is not None:
        node = node.left
    return node


def delete_min(root: Node) -> Optional[Node]:
    if root.left is None:
        return root.right

    new_left = delete_min(root.left)
    return make_node(root.key, new_left, root.right)


def delete(root: Optional[Node], key: int) -> Optional[Node]:
    if root is None:
        return None

    if key < root.key:
        new_left = delete(root.left, key)
        if new_left is root.left:
            return root
        return make_node(root.key, new_left, root.right)

    if key > root.key:
        new_right = delete(root.right, key)
        if new_right is root.right:
            return root
        return make_node(root.key, root.left, new_right)

    # Found the node to remove.
    if root.left is None:
        return root.right
    if root.right is None:
        return root.left

    successor = minimum(root.right)
    new_right = delete_min(root.right)
    return make_node(successor.key, root.left, new_right)


def inorder(root: Optional[Node]) -> Iterator[int]:
    if root is None:
        return
    yield from inorder(root.left)
    yield root.key
    yield from inorder(root.right)


def rank(root: Optional[Node], key: int) -> int:
    """Count keys strictly smaller than key."""
    result = 0
    node = root
    while node is not None:
        if key <= node.key:
            node = node.left
        else:
            result += 1 + size(node.left)
            node = node.right
    return result


def select(root: Optional[Node], index: int) -> int:
    """Return the zero-based index-th smallest key."""
    if index < 0 or index >= size(root):
        raise IndexError("index out of range")

    node = root
    while node is not None:
        left_size = size(node.left)
        if index < left_size:
            node = node.left
        elif index == left_size:
            return node.key
        else:
            index -= left_size + 1
            node = node.right
    raise AssertionError("invalid subtree sizes")


def validate(root: Optional[Node], low=None, high=None) -> int:
    """Check BST ordering and stored subtree sizes; return actual size."""
    if root is None:
        return 0
    if low is not None and root.key <= low:
        raise AssertionError("BST lower-bound invariant violated")
    if high is not None and root.key >= high:
        raise AssertionError("BST upper-bound invariant violated")

    left_size = validate(root.left, low, root.key)
    right_size = validate(root.right, root.key, high)
    actual = 1 + left_size + right_size
    if root.size != actual:
        raise AssertionError("subtree size metadata is incorrect")
    return actual
```

The `validate` function checks BST ordering and `size` metadata. It is an illustrative utility to check invariants during development; this lesson does not run a test suite or specialized Content QA under STEP 4 scope.

## 15. Creating and Retaining Multiple Versions

Each root is an independent snapshot:

```python
v0 = None
for key in [8, 3, 12, 1, 6, 10, 14]:
    v0 = insert(v0, key)

v1 = insert(v0, 4)
v2 = delete(v0, 3)
v3 = insert(v1, 5)

print(list(inorder(v0)))
# [1, 3, 6, 8, 10, 12, 14]

print(list(inorder(v1)))
# [1, 3, 4, 6, 8, 10, 12, 14]

print(list(inorder(v2)))
# [1, 6, 8, 10, 12, 14]

print(list(inorder(v3)))
# [1, 3, 4, 5, 6, 8, 10, 12, 14]
```

V1 and V2 are both created from V0, so they are two independent history branches. V3 continues evolving from V1. No operation mutates roots or nodes belonging to previous versions.

## 16. Observing Structural Sharing via Identity

In the example of inserting key 4 into the initial tree, the right subtree rooted at 12 does not change. We can verify that both roots point to that node:

```python
assert v1.right is v0.right
assert v1.left is not v0.left
```

Identity is visual proof in this example, not an API that business code should depend on. The important contract is that shared nodes are never mutated and both roots continue to represent the right contents.

## 17. Deleting a Node with Two Children: Tracing the Copied Path

Consider deleting key 3 from the initial tree:

```text
Before:
             8
           /   \
          3     12
         / \   /  \
        1   6 10  14

The successor of 3 is 6.

After:
             8'
           /    \
          6'    12
         /      / \
        1      10 14

Node 8 and the node replacing 3 with 6 are newly created.
Node 1 and the subtree rooted at 12 are shared.
Old node 6 is removed from the new path.
```

In the general case, if the successor lies deeper than one level in the right subtree, `delete_min` recreates nodes along the path to the successor. Unrelated branches along that path continue to be shared.

## 18. New Node Cost

Let h be the number of nodes on the search path from the root to the operation site.

| Case | Approximate new nodes | Notes |
|---|---:|---|
| Insert into empty tree | 1 | Creates a new root |
| Insert new key | O(h) | New leaf node and parent nodes on unwinding path |
| Insert existing key | 0 | Returns the old root |
| Delete non-existent key | 0 | Can return old root if unchanged is detected |
| Delete leaf node | O(h) | Drops leaf, recreates ancestor nodes |
| Delete node with one child | O(h) | Replaces with child, recreates ancestors |
| Delete node with two children | O(h) | Recreates path to node and path to successor |

The bounds count nodes allocated for one update; they do not count auxiliary objects such as recursion stacks or iterators. If the structure has metadata and balancing, the number of new nodes is still typically proportional to the number of nodes on the update path, plus a fixed number of nodes per rotation.

## 19. Cost in Terms of Tree Height

For any BST:

\[
T_{search}=O(h),\qquad
T_{update}=O(h),\qquad
N_{new}=O(h).
\]

In the worst case, a BST inserting keys in ascending order can become a linked list:

\[
h=O(n).
\]

In that case, path copying still has to create O(n) new nodes for an update at the bottom of the tree. Path copying is not a balancing algorithm.

With an AVL or red-black tree, height is kept at O(log n), so search and update are typically O(log n), and the number of new nodes created by path copying is also O(log n).

## 20. Balanced Trees: Path Copying Alongside Rotations

In an AVL tree, after insert or delete, a node may become unbalanced. Rotations change a few local links. With immutable nodes, rotations must also create new nodes:

```text
Before rotate-right:
          y                 x
         / \               / \
        x   C     --->     A   y
       / \                   / \
      A   B                 B   C

After rotation:
  new node y' uses B and C
  new node x' uses A and y'
  subtrees A, B, C are shared if unchanged.
```

Pseudocode creating new nodes:

```python
def rotate_right(y):
    x = y.left
    if x is None:
        raise ValueError("right rotation requires a left child")

    new_y = make_node(y.key, x.right, y.right)
    return make_node(x.key, x.left, new_y)


def rotate_left(x):
    y = x.right
    if y is None:
        raise ValueError("left rotation requires a right child")

    new_x = make_node(x.key, x.left, y.left)
    return make_node(y.key, new_x, y.right)
```

The code assumes `make_node` computes appropriate metadata. In an actual AVL tree, nodes also store `height` and `make_node` must recompute `height`; the balancing algorithm then checks balance factors and may perform double rotations. Never rotate by assigning children on old nodes, as that mutates old nodes and corrupts previous versions.

## 21. Path Copying in Red-Black Trees

Red-black trees maintain balance using node colors, recoloring, and rotations. A persistent version needs to create new nodes when:

- Changing a node's color on the update path.
- Changing links due to rotations.
- Replacing the root after rebalancing.

Unchanged subtrees can still be shared. Some persistent red-black tree algorithms organize operations differently from standard BSTs to reduce the number of created nodes; details depend on the variant.

The core invariant does not change: every node observable from the old root must remain intact; every change must be represented in the new nodes of the new root.

## 22. Path Copying vs. Full Tree Copying

| Criterion | Full tree copy | Path copying |
|---|---|---|
| New nodes for one update | O(n) | O(h) |
| Unchanged nodes | Copied again | Shared |
| Old version | Preserved | Preserved |
| Implementation complexity | Simpler | Must carefully construct nodes while unwinding |
| Multi-version memory | Grows quickly with snapshot count | Leverages shared structure |

Full tree copying may fit small trees, few snapshots, or when isolating the entire object graph is needed. Path copying fits local updates and multiple coexisting versions.

## 23. Path Copying vs. In-Place Updates

| Criterion | Mutable BST | Persistent BST |
|---|---|---|
| Update | Modifies current nodes and links | Returns a new root |
| Old snapshot | Lost unless copied beforehand | Still accessible |
| Allocation | Typically fewer new nodes | O(h) nodes for a mutating update |
| Shared reads | Needs synchronization if concurrent writes occur | Immutable nodes convenient for shared reading |
| Undo/branching | Needs logs or separate copies | Retains old root as a version |

Mutable trees typically fit when only the current state is needed and allocation optimization is critical. Persistent trees are useful when history and snapshots are primary requirements.

## 24. Version Lifecycle Management

Structural sharing saves memory, yet old versions are not free. If the program keeps every root, every node still reachable from any root must remain alive.

Some strategies:

- Retain only the current root and a few recent snapshots.
- Retain periodic checkpoints and drop intermediate roots no longer needed.
- Attach expiration or retention policies to history.
- Use a garbage collector or reference counting to reclaim nodes no longer referenced by any root.

When a version's root is dropped, nodes used exclusively by that version can be reclaimed. Nodes shared by multiple versions are only reclaimed when no live root or node references them anymore.

## 25. Multiple Versions Form a DAG

An individual version has a tree shape. However, when combining nodes of multiple persistent versions into one graph, shared nodes have multiple reference paths from different roots. Their union is a **DAG** (directed acyclic graph), no longer a single standalone tree.

```text
       root V0          root V1
          |                |
        node A'          node A''
          |                |
          +------ shared subtree T
                         / \
                        B   C
```

The graph remains acyclic if each node only points to previously created subtrees and has no backward links. Sharing creates multiple parents referencing the same node, without altering ordering relationships within each version.

## 26. Snapshots and Concurrent Queries

A major benefit of path copying is that readers can hold old roots while writers build new roots. Readers never see half-updated states because old nodes are not modified.

A version publication model:

1. The writer reads the current root.
2. The writer builds a completely new root from immutable nodes.
3. Once built, the writer publishes the new root through an appropriate synchronization mechanism.
4. Readers holding an old root continue reading the old snapshot.
5. New readers receiving the new root read the new snapshot.

Immutability removes the need for locks solely to prevent mutating shared nodes, yet does not automatically solve all concurrency issues. Root publication, updating reference variables, and memory reclamation must follow the language/runtime memory model.

## 27. Limitations of Path Copying

- If the tree is unbalanced, the update path is O(n) long.
- An update can allocate O(h) nodes and put pressure on the allocator/garbage collector.
- Retaining many roots keeps shared subtrees alive for a long time.
- Metadata must be recomputed accurately on every new node.
- Operations changing many distant regions can create many new paths and increase costs.
- Structures with mutable inner objects (e.g., a value that is a list) can still cause old versions to change unexpectedly.
- Trees with parent pointers or backward links require redesign because a new parent node cannot mutate the parent pointer of an old shared subtree.

Path copying works most naturally with structures oriented from root down to child nodes without mutable back-links.

## 28. Common Mistakes

| Mistake | Consequence | Proper approach |
|---|---|---|
| Mutating child of an old node | Previous version changes | Create a new parent node |
| Copying the entire tree every time | Costs O(n) nodes even for one key change | Copy only the root-to-update path |
| Copying the path while using mutable child nodes | New version can corrupt old version | Shared nodes must be immutable |
| Forgetting to recreate an ancestor | New root does not point to deep changes | Unwind and rebuild the entire path |
| Failing to update subtree size/height | Rank, select, or balancing gives wrong results | Compute metadata from new children |
| Deleting a two-child node by arbitrary re-linking | Violates BST ordering | Use successor/predecessor and delete replacement node |
| Copying an unchanged subtree | Loses structural sharing benefits | Reuse the old subtree root |
| Creating nodes on duplicate insert | Wastes memory and creates redundant versions | Return old node if set semantics unchanged |
| Treating a plain BST as balanced | Underestimates O(n) worst-case | Use AVL/red-black or state assumptions explicitly |
| Rotations mutating old links | Corrupts snapshots | Rotations create new nodes |
| Keeping all roots forever | Memory grows with history | Manage retention and snapshot lifecycles |
| Assuming persistent is automatically thread-safe | Root publication or reclamation can still race | Use proper runtime synchronization |

## 29. Practice Exercises

**Exercise 1 — Identifying the copy path.** When inserting key 4 into a tree with root 8, left child 3, and 3's right child 6, which nodes must be recreated?

**Hint:** The new leaf node 4 and nodes 6, 3, 8 on the search path; subtrees off the path are shared.

**Exercise 2 — Structural sharing.** Why can the right subtree rooted at 12 be shared between V0 and V1 after inserting 4?

**Hint:** The operation only traverses the left branch and does not change the right subtree's contents.

**Exercise 3 — Duplicate.** If inserting an already-existing key into a set persistent BST, what should the result be?

**Hint:** Return the old root without allocating new nodes.

**Exercise 4 — Delete leaf.** When deleting a leaf, which node is dropped and which nodes need to be recreated?

**Hint:** The leaf is omitted from the new root; all ancestors on the search path are recreated.

**Exercise 5 — Delete one child.** Why can a deleted node be replaced directly by its child subtree?

**Hint:** The child subtree is already a valid BST and needs no content changes.

**Exercise 6 — Delete two children.** How is the successor of node x determined?

**Hint:** The smallest key in the right subtree of x.

**Exercise 7 — Metadata.** What is the formula to update the subtree size of a new node?

**Hint:** `1 + size(left) + size(right)`.

**Exercise 8 — Complexity.** A BST of height h needs how many new nodes in big-O for an insert that changes the key set?

**Hint:** O(h), consisting of the new leaf and nodes on the unwinding path.

**Exercise 9 — Balance.** Why does path copying not automatically guarantee O(log n)?

**Hint:** It does not alter the tree's shape without a balancing algorithm.

**Exercise 10 — Rotation.** Why must an AVL rotation in a persistent tree create new nodes?

**Hint:** Links on nodes belonging to old versions must not be mutated.

**Exercise 11 — Version lifetime.** When dropping a root, can a node shared with another root be reclaimed immediately?

**Hint:** No; nodes still reachable from another root must remain alive.

**Exercise 12 — Parent pointer.** Why do mutable parent pointers make structural sharing difficult?

**Hint:** A shared subtree cannot have a single parent across multiple versions; updating a parent pointer would mutate the old node.

## 30. Path Copying Implementation Checklist

Before putting a persistent tree into use, verify:

1. **Node immutability:** are `key`, child, and metadata fields fixed after creation?
2. **Tree invariant:** is BST ordering valid under every root?
3. **Update path:** are all affected ancestors recreated?
4. **Untouched subtree:** are unchanged branches shared?
5. **Duplicate policy:** are duplicate keys ignored or stored with multiplicity?
6. **Delete cases:** are leaf, one-child, and two-child cases handled?
7. **Successor:** does `delete-min` recreate the path to the successor?
8. **Metadata:** are `size`, `height`, `sum`, or `hash` recomputed?
9. **No-op:** do no-change operations return the old root?
10. **Balancing:** is the tree guaranteed `h=O(log n)` or not?
11. **Rotations:** do rotations create new nodes instead of mutating old nodes?
12. **Sharing:** do shared subtrees contain mutable objects?
13. **Version roots:** which roots are retained as snapshots?
14. **Memory lifecycle:** when are unreachable nodes reclaimed?
15. **Concurrency:** is publishing a new root safe?
16. **Testing invariant:** is there a way to verify ordering and metadata for each root?

## 31. Summary

**Path copying creates a new tree version by copying exactly the path from the root to the update position and sharing unchanged subtrees.** For insert, a new node is created at an empty spot and ancestor nodes are rebuilt while unwinding. For delete, a leaf is dropped, a one-child node is replaced by its child, and a two-child node can use its successor and `delete-min` to preserve BST ordering.

If the tree has height h, a state-changing update typically creates O(h) new nodes. For a balanced BST, `h=O(log n)`; for a skewed BST, h can be O(n). Path copying does not replace balancing algorithms. AVL and red-black trees can also use path copying, provided rotations and recoloring are expressed with new nodes.

Versions are identified by roots. Old roots and new roots coexist, sharing immutable nodes; the union of multiple versions forms a DAG. This approach supports snapshots, undo/redo, history branches, and concurrent reads, in exchange for managing allocations, metadata, root lifetimes, and shared memory. **For path copying to be safe, every shared node must remain unchanged throughout the lifetime of all versions referencing it.**
