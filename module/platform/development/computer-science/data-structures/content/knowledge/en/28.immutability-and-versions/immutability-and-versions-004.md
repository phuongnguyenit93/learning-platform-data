# Full Copying and Structural Sharing Across Versions

## 1. Why Does a Data Structure Need Multiple Versions?

An application often needs to retain an old state while continuing to update a new state:

- Editors need Undo/Redo.
- Configuration systems need to review a previous configuration before changing it.
- One transaction needs to read a consistent snapshot while another transaction writes data.
- Analysis tools need to try multiple alternatives starting from the same state.
- Search engines or compilers need to keep multiple intermediate states for comparison.

If on every update we mutate the current structure directly, the previous state can be lost. One simple approach is to copy the entire structure before each modification. Another approach is to create an **immutable new version (persistent version)** and share unchanged parts with the old version.

The two approaches have very different costs:

- **Full copy:** create an independent copy of the entire structure, then update the copy.
- **Structural sharing:** keep old nodes unchanged and create new nodes only for the affected path; unchanged branches are referenced jointly by multiple versions.

Structural sharing can reduce the memory allocated per update from O(n) to O(h), where h is the tree height. If the tree is balanced, h = O(log n).

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build a foundation through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/memory complexity to choose the right structure. This lesson in the **Immutability and Versions** chapter explains full copying and structural sharing to store multiple data states.

After this lesson, you will be able to:

1. Distinguish mutable structures, immutable values, and persistent data structures.
2. Analyze the cost of creating versions via full copy.
3. Explain path copying and structural sharing.
4. Use root pointers to represent multiple versions and history branches.
5. Implement a persistent binary search tree with immutable insert/delete.
6. Verify whether two versions properly share unchanged subtrees.
7. Identify aliasing, mutable payloads, and the cost of retaining multiple versions.
8. Distinguish structural sharing from copy-on-write and storage system snapshots.

## 2. Immutability, Versions, and Persistence

These three concepts are related but not synonymous.

### 2.1. Mutable Structure

A mutable structure allows modifying its contents directly:

~~~python
items = [2, 4, 6]
items[1] = 9
~~~

After the assignment, the same list has changed from `[2, 4, 6]` to `[2, 9, 6]`. If another part of the program holds a reference to that list, it sees the new value too.

### 2.2. Immutable Value

An immutable object does not allow changing its state after creation. To obtain a different value, we create a new object:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: int
    y: int


origin = Point(0, 0)
shifted = Point(origin.x + 3, origin.y + 4)
~~~

`origin` is still `(0, 0)`; `shifted` is a new value.

### 2.3. Persistent Data Structure

A persistent data structure preserves previous versions after creating a new version. An update operation returns a new version and the old version remains readable:

~~~text
v0 --insert(5)--> v1 --delete(2)--> v2
 |                 |
 +--insert(9)--> vA
~~~

The history can be a linear chain or a branching graph. Persistence refers to the ability to re-access old states; it does not necessarily mean data has been durably written to disk.

### 2.4. Why Does Immutability Make Sharing Safe?

If a node has been published as immutable, all versions can reference that node together. No version may mutate a shared node. When an update needs to change a node, it creates a replacement and links the new node into the new version.

This eliminates a common source of bugs: one version accidentally mutating data that another version is using.

## 3. Full Copying of a Structure

Suppose a structure has n elements. To create a new version:

1. Traverse and copy the entire structure.
2. Apply changes to the copy.
3. Keep the old copy so it is possible to revert.

If every version is copied in full, the cost per update is typically:

\[
T_{copy}=O(n),\qquad S_{new}=O(n).
\]

With k updates and keeping all versions, the amount of data can reach O(kn), not counting object and allocator overhead.

### 3.1. Example with a List

~~~python
version_0 = [10, 20, 30, 40]
version_1 = version_0.copy()
version_1[1] = 99

assert version_0 == [10, 20, 30, 40]
assert version_1 == [10, 99, 30, 40]
~~~

The new list has its own array of references. Replacing a slot in `version_1` does not alter `version_0`.

### 3.2. Shallow Copy and Deep Copy

`list.copy()` is a shallow copy: it copies the array holding references, but the inner objects are still shared.

~~~python
original = [{"tags": ["red"]}, {"tags": ["blue"]}]
shallow = original.copy()

shallow[0]["tags"].append("large")

assert original[0]["tags"] == ["red", "large"]
~~~

Modifying a nested object affects both lists because they both point to the same inner dictionary and list.

`copy.deepcopy()` attempts to copy the entire object graph:

~~~python
import copy

original = [{"tags": ["red"]}, {"tags": ["blue"]}]
independent = copy.deepcopy(original)
independent[0]["tags"].append("large")

assert original[0]["tags"] == ["red"]
assert independent[0]["tags"] == ["red", "large"]
~~~

Deep copy can cost O(size of reachable object graph), must handle reference cycles, custom copy hooks, and uncopyable objects. It can also copy a lot of data that does not actually need to change.

### 3.3. When Full Copy Is a Reasonable Choice

Full copy is not always bad:

- The structure is small, n is low.
- Versions are created only occasionally.
- An independent copy is needed to pass to another component.
- A mutable structure is hard to convert to persistent.
- Copying costs are simpler than version-management overhead.

Measure the actual workload before adding design complexity.

## 4. Structural Sharing

Structural sharing is a technique where multiple versions jointly reference unchanged immutable nodes.

Instead of copying everything, we only create new nodes in the region needing an update. The remaining branches are shared.

~~~text
Version v0:                    Version v1 after changing left branch:

          A                                  A'
         / \                                /  \
        B   C                              B'   C
       / \   \                            / \   \
      D   E   F                          D   E'  F

Nodes A', B', E' are new nodes.
Nodes C, D, F are shared between v0 and v1.
~~~

The path from the root to the changed region is copied; subtrees not on that path retain their identity and are reused.

### 4.1. Path Copying

In a binary search tree, finding a key traverses a path from the root to the target node. On update:

1. Leave nodes not on the path unchanged.
2. Create a new node for the target node or insertion spot.
3. As recursion unwinds, create a new parent node pointing to the new child and the unchanged old child.
4. The new root becomes the entry point of the new version.

If the path has h nodes, one update creates O(h) new nodes. Subtrees off the path are shared.

### 4.2. The Root Is the Version

A single root pointer identifies an entire version:

~~~text
roots:
  v0 -> root_0
  v1 -> root_1
  v2 -> root_2

root_0, root_1, root_2 can point to shared nodes.
~~~

Keeping an old root preserves the old snapshot. No full tree copy is needed to create a snapshot.

## 5. Visual Example: Updating One Branch

Suppose a search tree has the keys:

~~~text
             8
           /   \
          3     12
         / \    / \
        1   6  10  14
~~~

Insert key 4. The search path is `8 → 3 → 6 → empty left branch`. A persistent update creates:

~~~text
v0:                          v1:

             8                 8'
           /   \             /    \
          3     12          3'     12
         / \    / \        / \     / \
        1   6  10  14     1   6'  10 14
                              /
                             4
~~~

Root 8, node 3, and node 6 on the update path are replaced by new instances. The right branch starting at 12 and nodes 10, 14 are shared intact.

If `v0` is retained, searching in `v0` cannot see key 4. `v1` contains key 4 without altering `v0`.

## 6. Complexity of Full Copy and Structural Sharing

Let:

- n: number of elements in the structure.
- h: tree height.
- k: number of retained updated versions.

| Versioning approach | Time per update | New nodes/data per update | Retaining k versions |
| --- | --- | --- | --- |
| Full copy | O(n) | O(n) | O(kn) |
| Path copying on BST | O(h) | O(h) | O(n + kh) |
| Path copying on balanced tree | O(log n) | O(log n) | O(n + k log n) |

The formulas represent bounds on created nodes/data in the respective models, excluding payload or auxiliary metadata overhead.

### 6.1. Why Does h Matter?

Path copying only copies the path. If a BST degenerates into a linked list:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        5
~~~

`h = O(n)`, so an update can still create O(n) new nodes. To guarantee O(log n), a balanced tree or height-bounded structure is required.

### 6.2. Total Memory Is Not Always O(n + k log n)

If each version is created from the previous one and each update creates O(h) nodes, total created nodes grow at most with total new nodes. However, when old roots are dropped, some nodes can become unreferenced and be reclaimed.

In a runtime with garbage collection or reference counting, actual memory depends on the number of live versions and the graph of nodes they keep alive. Not every node ever created must stay around forever.

## 7. Persistent Binary Search Tree

We use a binary search tree (BST) to illustrate path copying. Each node is immutable:

- `key` does not change after creation.
- `left` and `right` always point to immutable nodes or `None`.
- There are no operations that mutate a node's children directly.

BST invariant:

\[
keys(left)<key<keys(right).
\]

An insert or delete returns a new root. The old root and the entire old tree remain valid.

### 7.1. Immutable Node

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Node:
    key: int
    left: Node | None = None
    right: Node | None = None
~~~

`frozen=True` blocks reassigning `Node` fields. `slots=True` reduces some object overhead and prevents creating arbitrary attributes.

### 7.2. Search and Minimum

~~~python
def contains(node: Node | None, key: int) -> bool:
    current = node
    while current is not None:
        if key == current.key:
            return True
        if key < current.key:
            current = current.left
        else:
            current = current.right
    return False


def minimum_node(node: Node) -> Node:
    current = node
    while current.left is not None:
        current = current.left
    return current
~~~

Searching creates no nodes and does not alter the tree.

### 7.3. Insert via Path Copying

~~~python
def insert_node(node: Node | None, key: int) -> Node:
    if node is None:
        return Node(key)

    if key == node.key:
        return node

    if key < node.key:
        new_left = insert_node(node.left, key)
        if new_left is node.left:
            return node
        return Node(node.key, new_left, node.right)

    new_right = insert_node(node.right, key)
    if new_right is node.right:
        return node
    return Node(node.key, node.left, new_right)
~~~

At each step, a new parent node is created only if the child actually changed. The other child receives the exact old reference.

If the key already exists, the function returns the exact old node. There is no reason to create a new tree version when the content has not changed.

### 7.4. Delete via Path Copying

~~~python
def delete_node(node: Node | None, key: int) -> Node | None:
    if node is None:
        return None

    if key < node.key:
        new_left = delete_node(node.left, key)
        if new_left is node.left:
            return node
        return Node(node.key, new_left, node.right)

    if key > node.key:
        new_right = delete_node(node.right, key)
        if new_right is node.right:
            return node
        return Node(node.key, node.left, new_right)

    # Found the node to delete.
    if node.left is None:
        return node.right
    if node.right is None:
        return node.left

    # Two children: replace key with the successor in the right subtree.
    successor = minimum_node(node.right)
    new_right = delete_node(node.right, successor.key)
    return Node(successor.key, node.left, new_right)
~~~

When a node has one or zero children, the function can return the remaining subtree directly. That subtree is shared intact without creating new nodes.

When a node has two children, we find the successor, which is the smallest node in the right subtree. The new root uses the successor's key, keeps the left subtree intact, and creates a new version of the right subtree after deleting the successor.

### 7.5. Versions with Separate Roots

~~~python
@dataclass(frozen=True, slots=True)
class Version:
    root: Node | None = None

    @classmethod
    def from_values(cls, values):
        version = cls()
        for value in values:
            version = version.insert(value)
        return version

    def contains(self, key):
        return contains(self.root, key)

    def insert(self, key):
        return Version(insert_node(self.root, key))

    def delete(self, key):
        return Version(delete_node(self.root, key))

    def inorder(self):
        result = []

        def visit(node):
            if node is None:
                return
            visit(node.left)
            result.append(node.key)
            visit(node.right)

        visit(self.root)
        return tuple(result)
~~~

`Version` is an immutable handle to a root. Two `Version` objects can hold the same root or different roots sharing many nodes.

These snippets use union type syntax with `|` and dataclass `slots`, so Python 3.10 or higher is required. The BST in the example is intentionally not self-balancing to highlight path copying; it has worst-case height O(n). For large datasets or unfavorable insertion orders, use a persistent AVL/Red-black tree or a persistent structure with height guarantees. Recursive functions can also hit Python's recursion limit if the tree becomes too deep.

## 8. Creating Two Versions from the Same Root

~~~python
v0 = Version.from_values([8, 3, 12, 1, 6, 10, 14])
v1 = v0.insert(4)
v2 = v0.insert(13)

assert v0.inorder() == (1, 3, 6, 8, 10, 12, 14)
assert v1.inorder() == (1, 3, 4, 6, 8, 10, 12, 14)
assert v2.inorder() == (1, 3, 6, 8, 10, 12, 13, 14)
~~~

`v1` and `v2` both start from `v0` yet create two distinct history branches. `v1` has key 4; `v2` has key 13. Neither alters `v0`.

### 8.1. Checking Structural Sharing via Identity

~~~python
# Inserting 4 only alters the left path.
assert v1.root.right is v0.root.right

# Inserting 13 only alters the right path.
assert v2.root.left is v0.root.left

# A subtree not on the update path remains shared.
assert v1.root.right.left is v0.root.right.left
~~~

The `is` operator checks whether two variables point to the same object. This is direct evidence that unchanged subtrees are shared, rather than merely having equal values.

### 8.2. Delete Still Preserves Old Versions

~~~python
v3 = v1.delete(3)

assert v1.contains(3) is True
assert v3.contains(3) is False
assert v0.contains(4) is False
assert v1.contains(4) is True
~~~

Delete creates a new root. Versions `v0`, `v1`, and `v2` remain readable as before.

### 8.3. Operations That Do Not Change Data

~~~python
same_after_duplicate = v0.insert(8)
same_after_missing_delete = v0.delete(999)

assert same_after_duplicate.root is v0.root
assert same_after_missing_delete.root is v0.root
~~~

When inserting an existing key or deleting a missing key, the function keeps the original root. This is an important optimization that avoids creating useless nodes.

## 9. Root History Is a Version Graph

A history with only one branch can be represented as a linked list of roots:

~~~text
v0 -> v1 -> v2 -> v3
~~~

But when a user performs Undo and then tries another direction, history branches:

~~~text
             v1 -- v2
            /
v0 --------+
            \
             vA -- vB
~~~

Each edge can represent a version-creating operation. Each history node holds its corresponding root.

### 9.1. Undo and Redo

- Undo: move the `current` pointer to the previous version's root.
- Redo: move `current` to a recorded child version.
- Branch: create a new version from any old root.
- Checkout: move `current` to a selected root.

If roots are immutable, Undo does not need to run inverse operations to restore data; it simply switches the active root.

### 9.2. Storing Operation History or Storing Roots?

The two approaches have different goals:

- **Command/event history:** stores operations and replays them to reconstruct state.
- **Persistent roots:** stores snapshot roots; accesses versions directly.

A system can combine both: an operation log for auditing and snapshots for fast restoration.

## 10. Structural Sharing in Other Structures

Path copying is not limited to BSTs. The key is that the structure must have independent subparts that can be re-referenced without being mutated.

### 10.1. Persistent Linked List

An immutable singly linked list can share its tail:

~~~text
v0:  3 -> 5 -> 8 -> None

v1:  1 -> 3 -> 5 -> 8 -> None
          ^^^^^^^^^^^^^^^
          shared tail
~~~

Prepending to the list creates only one new node:

\[
prepend(x,L)=Node(x,L).
\]

The cost is O(1) time and O(1) new nodes. However, updating an element at index i typically requires recreating the first i nodes of the list.

### 10.2. Persistent Vector

A standard array stores elements in a contiguous region. Replacing one element usually requires copying O(n) elements or references to preserve the old version.

A persistent vector typically uses a multi-way trie:

- Each internal node points to a group of child nodes.
- Only nodes on the path from the root to the position to replace are copied.
- Remaining branches are shared.

With a fixed branching factor B, the height is roughly \(\log_B n\). An element-replacement update can create O(log_B n) new nodes instead of copying the entire vector.

### 10.3. Persistent Map and Set

Persistent maps/sets can use:

- Hash Array Mapped Trie (HAMT), splitting hashed keys into bit chunks.
- Immutable balanced search trees.
- Immutable B-trees or tries.

These structures usually copy the path and share unchanged branches. HAMT suits hash-based map/set lookups; ordered trees suit predecessor/successor and range queries.

### 10.4. Rope and String Trees

A large string can be split into segments at the leaves of a rope tree. When concatenating or replacing a segment, only new nodes along the path need to be created, sharing unchanged segments.

Ropes suit large-string editing operations, where copying the whole string after every character would be too expensive.

## 11. Persistent Linked List Example

~~~python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Cons:
    value: int
    tail: Cons | None = None


def prepend(value, head):
    return Cons(value, head)


def to_tuple(head):
    values = []
    current = head
    while current is not None:
        values.append(current.value)
        current = current.tail
    return tuple(values)


v0 = Cons(3, Cons(5, Cons(8)))
v1 = prepend(1, v0)
v2 = prepend(0, v0)

assert to_tuple(v0) == (3, 5, 8)
assert to_tuple(v1) == (1, 3, 5, 8)
assert to_tuple(v2) == (0, 3, 5, 8)

assert v1.tail is v0
assert v2.tail is v0
~~~

`v1` and `v2` create two different list heads while both pointing to tail `v0`. This is structural sharing in its simplest form.

## 12. How Does Copy-on-Write Differ from Structural Sharing?

Both techniques defer copying data, but their mechanisms differ.

| Characteristic | Structural sharing | Copy-on-write (COW) |
| --- | --- | --- |
| Typical model | Immutable nodes and persistent versions | Modifiable copies, shared until first write |
| On read | Multiple versions read the same nodes | Copies read the same data region |
| On write | Creates new nodes along the update path | Copies the written page/buffer/object then mutates private copy |
| Unit of sharing | Node, subtree, trie branch | Page, block, buffer, or object |
| Immutability | Published data is never modified | Copies preserve mutable semantics; copying occurs on write |

### 12.1. OS-Level COW

When creating a process via `fork` on some operating systems, memory pages may initially be shared. When a process writes to a shared page, the OS creates a copy of that page and allows writing to the private copy.

This is page-level copy-on-write. The application still perceives its own private process address space.

### 12.2. COW in Libraries

A library may provide objects with a mutable interface while deferring buffer copying until a copy is modified. Users need to understand when copying occurs and the resulting cost.

### 12.3. When to Choose Which Technique?

- Choose structural sharing when an immutable structure can be designed and many snapshots/versions are needed.
- Choose COW when a mutable interface is needed or large buffers should be shared until written.
- Choose full copy when data is small or simple complete isolation is required.

## 13. Snapshots and MVCC in Databases

Multi-Version Concurrency Control (MVCC) allows multiple transactions to read different versions of data:

- Running readers can continue seeing the snapshot as of their start time.
- Writers create new versions or write new records according to the database's mechanism.
- Upon commit, the new transaction becomes visible according to isolation rules.
- Old versions are reclaimed only when no transaction still needs to read them.

Some systems use page versions, copy-on-write trees, or persistent structures to support snapshots. Implementation details vary by database; not all MVCC engines use the same structural sharing technique.

### 13.1. Snapshot Example

~~~text
Time ---->

Reader R1:  begin ---- reads snapshot S0 ---------------- commit
Writer W:          begin -- creates version S1 -- commit
Reader R2:                                begin -- reads S1 -- commit

R1 continues seeing S0.
R2 starts after commit and thus sees S1.
~~~

Persistent structures make holding a snapshot root simple: the reader holds the root of the version it selected. The writer creates a new root and publishes it using a suitable synchronization mechanism.

### 13.2. Reclaiming Old Versions

Old nodes cannot be deleted as soon as a new root exists, because readers or other history branches may still reference them. A lifecycle management mechanism is needed, such as:

- Reference counting.
- Garbage collection.
- Epoch-based reclamation.
- Hazard pointers or other reclamation mechanisms in concurrent systems.

Reclaim a node only when it is certain no valid reader/version still uses it.

## 14. Benefits of Structural Sharing

### 14.1. Cheaper Snapshot Retention

Creating a new version only needs to allocate nodes along the update path. Old roots stay intact.

### 14.2. Natural Undo/Redo

Undo just switches back to the previous root. Redo or branching can retain a subsequent root without re-running all operations.

### 14.3. Safer Concurrent Reads

If nodes are truly immutable, multiple readers can read the same nodes without locks protecting against node mutation. Publishing new roots and managing lifecycles still require proper synchronization.

### 14.4. Version Comparison

Two versions can share most nodes. When diffing, subtrees with identical identity or content hashes can be skipped, diving only into differing regions.

Equal identity is strong evidence that it is the same node. Different identity does not prove different content, because two separate nodes can hold equal values.

### 14.5. Branching and Experimentation

Multiple branches can be created from one snapshot:

- Testing multiple configurations.
- Exploring multiple states in an algorithm.
- Creating edit branches in an editor.
- Comparing options without cloning all data.

## 15. Costs and Limitations

Structural sharing reduces the amount of data copied, but does not make costs zero.

### 15.1. Node Allocation

Every update still creates new nodes on the path. If updates are very frequent, allocation volume and garbage collector pressure can be high.

### 15.2. Indirection and Cache Locality

Node-based structures use many pointers. Traversal can cause cache misses and worse locality than contiguous arrays. A structure using less memory can still be slower due to pointer chasing.

### 15.3. Retaining Many Roots

Keeping the root of every version keeps all nodes reachable from those roots alive. If the application retains snapshots too long, memory can grow substantially.

### 15.4. Wide Updates

An operation that changes most of the structure may have to recreate most nodes. Structural sharing pays off most when each update modifies a small region relative to the total data.

### 15.5. Large Payloads

Path copying usually shares payloads in unchanged nodes. However, if payloads are mutable or must be copied alongside nodes, costs can spike sharply. Clearly separate keys/values, nodes, and referenced objects.

## 16. Shallow Immutability and Deep Immutability

A frozen node does not automatically make every object it references immutable.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Record:
    tags: list[str]


record = Record(["red"])
record.tags.append("large")  # Still able to mutate the inner list.
~~~

The `tags` field cannot be reassigned to another list, but the existing list remains mutable. This is **shallow immutability**.

For structural sharing to be safe, shared data must be recursively immutable or protected by an ownership protocol:

- Use `tuple` instead of `list`.
- Use `frozenset` instead of `set`.
- Use immutable maps/sets.
- Convert mutable payloads to immutable snapshots before attaching them to nodes.
- Do not return internal mutable references to callers.

If two versions share a node and a caller mutates a shared payload object, both versions can be affected even though the outer node is frozen.

## 17. Aliasing and Ownership

Aliasing occurs when multiple variables or versions reference the same object.

Aliasing itself is not a bug. Structural sharing intentionally creates aliases across versions. Bugs arise when one alias can mutate an object that another alias relies on.

### 17.1. Example of Dangerous Aliasing

~~~python
shared_tags = ["stable"]
record_a = Record(shared_tags)
record_b = Record(shared_tags)

shared_tags.append("changed")
assert record_a.tags == ["stable", "changed"]
assert record_b.tags == ["stable", "changed"]
~~~

Both records observe the change because they both reference the same list.

### 17.2. Ownership Rules

To share safely, one of these rules can be used:

- The shared object is immutable.
- Only one owner is allowed to mutate; other owners only have read permission.
- Before mutating, the caller must clone the object via copy-on-write.
- The API only returns copies or views that forbid internal mutation.

In a persistent tree, the simplest approach is to use immutable nodes and payloads.

### 17.3. Do Not Confuse Equality with Identity

- `a == b`: two objects have equal values according to equality rules.
- `a is b`: two names reference the exact same object.

Structural sharing is about identity. Two nodes can be `==` without being `is`; in that case, they are not physically shared.

## 18. Version Lifecycle Management

Every retained root keeps every node reachable from that root alive. When a version is no longer needed, drop the reference to the root so the runtime has an opportunity to reclaim nodes used exclusively by that version.

~~~text
v0 root ----\
             \---- shared subtree
v1 root -----/

v2 root -------- unique branch
~~~

If `v2 root` is dropped and no other root points to `unique branch`, that branch can be reclaimed. `shared subtree` stays alive because `v0` and `v1` still reference it.

### 18.1. Reference Counting

In reference counting, an object is reclaimed when its reference count drops to 0. This works well for acyclic graphs; reference cycles require separate collector support.

### 18.2. Garbage Collection

A garbage collector marks objects reachable from live roots and reclaims the rest. A persistent graph can have multiple reference paths to the same node; the collector handles reachability rather than counting nodes per version.

### 18.3. History Retention Policies

Applications often need to limit how many versions are kept:

- Keep a fixed number of recent snapshots.
- Keep snapshots by time window.
- Keep versions that are tagged or actively used by readers.
- Compact old history into snapshots or compressed logs.

Do not retain every root indefinitely if data continuously grows.

## 19. Serialization and Durable Storage

A persistent data structure in RAM does not automatically become durable data when the process exits.

If each version is serialized independently as a full JSON tree, structural sharing can be lost: the same subtree is written repeatedly.

Ways to preserve sharing when storing:

- Serialize a graph with node IDs and shared node references.
- Store nodes by content hash (content-addressed storage).
- Use an append-only log and a root manifest.
- Create periodic snapshots and store deltas between versions.

When reading back, restore shared references and verify immutable nodes. If only a single final version is needed, serializing to a flat structure may be simpler and more appropriate.

### 19.1. Content-Addressed Nodes

A node can be identified by the hash of its content and the hashes/IDs of its children:

\[
id(node)=H(key,id(left),id(right)).
\]

Two nodes with the same content and same child IDs can share an ID. This is the foundation of several immutable storage systems and Merkle DAGs.

Hash IDs require canonical encoding, domain separation, and collision handling according to reliability requirements. Hashes do not replace content verification when strict guarantees are required.

## 20. Testing Persistent Structures

A persistent structure needs tests for two groups of properties:

1. Each version's value is correct after operations.
2. Old versions are not altered and unchanged nodes are shared.

### 20.1. Testing Old Versions

~~~python
base = Version.from_values([2, 4, 6, 8])
snapshot = base.inorder()

updated = base.insert(5)
updated = updated.delete(2)

assert base.inorder() == snapshot
assert updated.inorder() == (4, 5, 6, 8)
~~~

### 20.2. Testing Structural Sharing

~~~python
base = Version.from_values([8, 3, 12, 1, 6, 10, 14])
changed = base.insert(4)

assert changed.root is not base.root
assert changed.root.right is base.root.right
assert changed.root.left is not base.root.left
~~~

### 20.3. Cross-Checking Against a Reference Mutable Model

~~~python
versions = [Version()]
references = [set()]

operations = [
    ("insert", 5),
    ("insert", 2),
    ("insert", 9),
    ("delete", 5),
    ("insert", 7),
]

for operation, key in operations:
    old_version = versions[-1]
    old_reference = references[-1]

    if operation == "insert":
        new_version = old_version.insert(key)
        new_reference = old_reference | {key}
    else:
        new_version = old_version.delete(key)
        new_reference = old_reference - {key}

    versions.append(new_version)
    references.append(new_reference)

for version, reference in zip(versions, references):
    assert set(version.inorder()) == reference
~~~

Each snapshot is checked against the corresponding reference set. Crucially, tests must not only check the final version; they must verify that all old versions remain valid.

### 20.4. Property-Based Testing

With randomly generated tests, generate many insert/delete sequences, save the root after each step, and compare with a reference set. Include edge cases:

- Inserting an existing key.
- Deleting a missing key.
- Deleting a root with two children.
- Deleting a node with one child or zero children.
- Inserting in ascending/descending order to skew the BST.
- Creating multiple branches from the same version.
- Dropping some roots while keeping remaining roots.

## 21. Choosing Full Copy or Structural Sharing?

Choose based on data structure and workload:

| Condition | Full copy | Structural sharing |
| --- | --- | --- |
| Small data | Usually simple and fast enough | May be unnecessary complexity |
| Updates change almost all data | Can be reasonable | Few nodes shared |
| Updates change only a small branch | Copies lots of redundant data | Very suitable |
| Many snapshots/branches needed | Memory grows quickly | Can save substantially |
| Contiguous array structure | Easy to implement, O(n) copy | Needs persistent vector/trie |
| Immutable tree/trie | Cannot leverage shared branches | Path copying is natural |
| Mutable API compatibility needed | Easier | Needs wrappers or redesign |

### 21.1. Questions Before Deciding

1. How many elements does each version have?
2. How much of the data does an update typically change?
3. How many versions need to be kept simultaneously?
4. Can the structure be represented with immutable nodes?
5. Is tree height controlled?
6. Are payloads mutable or do they hold external resources?
7. How does the runtime reclaim objects?
8. Does pointer chasing affect latency?
9. Do versions need to be serialized or shared across processes/networks?

If updates change a small portion, there are many readers, and old snapshots are needed, structural sharing is usually worth considering. If the structure is small or updates replace nearly everything, full copying can be easier to understand and more effective.

## 22. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Mutating a shared node | Changes multiple versions simultaneously | Use immutable nodes |
| Using only frozen dataclass while payload is list/dict | Shallow immutability; aliasing still occurs | Use immutable payloads or ownership-based copies |
| Confusing shallow copy with deep copy | Nested objects remain shared | Clarify the required level of independence |
| Copying the whole tree for a small update | Wastes O(n) time and memory | Path copying along the update path |
| Creating new nodes at every step even when unchanged | Unnecessary allocation | Return the old node if children did not change |
| Assuming all path copying is O(log n) | Skewed BST still has O(n) height | Use a balanced persistent tree if bounds are needed |
| Forgetting to retain old version roots | Cannot revert to snapshot | Store roots in version history |
| Keeping all roots indefinitely | Old nodes are never reclaimed | Set a retention policy |
| Confusing identity with equality | Misjudges sharing level | Use identity when checking sharing |
| Serializing each version as a full copy | Loses sharing benefits on storage | Serialize graph or content-addressed nodes |
| Treating persistence as durability | Data lost when process exits | Combine with durable storage/logs |
| Treating structural sharing as identical to COW | Mispredicts copy timing | Distinguish immutable path copying from mutable COW |
| Ignoring pointer chasing cost | High latency despite low allocation | Benchmark cache locality and workload |

## 23. Mini Project: Configuration Version History

**Context:** A service stores configuration in a key/value tree. Operators can create new versions, test multiple changes from the same snapshot, compare versions, and revert to old configurations.

### 23.1. Requirements

- Each version has its own root.
- Immutable node structure.
- Updating a key creates a new version via path copying.
- Old versions remain queryable.
- Two branches can be created from the same root.
- Unchanged subtrees must be shared.
- A policy exists to retain and drop historical roots.

### 23.2. Invariants

- Never mutate published nodes.
- Each root defines a consistent snapshot.
- New nodes are only created along the update path.
- Unchanged subtrees retain identity.
- Shared payloads must be immutable or ownership-managed.
- Dropping a root only frees nodes no longer reachable from any other root.

### 23.3. Test Scenario

~~~python
initial = Version.from_values([8, 3, 12, 1, 6, 10, 14])

# Branch A tries adding key 4.
branch_a = initial.insert(4)

# Branch B tries adding key 13 from the same initial snapshot.
branch_b = initial.insert(13)

assert initial.inorder() == (1, 3, 6, 8, 10, 12, 14)
assert branch_a.contains(4)
assert not branch_a.contains(13)
assert branch_b.contains(13)
assert not branch_b.contains(4)

# Both branches share unchanged subtrees.
assert branch_a.root.right is initial.root.right
assert branch_b.root.left is initial.root.left
~~~

### 23.4. Completion Criteria

The project meets requirements when all versions return correct results, updates do not modify old roots, identity evidence proves shared subtrees, and a report analyzes new node counts by tree height.

## 24. Practice Exercises and Hints

### Exercise 1 — Immutable

A list is passed to two variables. One variable modifies an element. Does the other variable see the change?

**Hint:** Yes, because both names point to the same mutable list.

### Exercise 2 — Persistence

What must a persistent data structure guarantee after creating a new version?

**Hint:** Old versions remain accessible and preserve their previous values.

### Exercise 3 — Full Copy

How much time does copying an n-element array to create a new version take?

**Hint:** O(n).

### Exercise 4 — Shallow Copy

Why is a shallow copy of a list containing dictionaries not completely independent?

**Hint:** Both lists still reference the same inner dictionaries.

### Exercise 5 — Deep Copy

Is deep copy always cheaper than structural sharing?

**Hint:** No; it may copy the entire object graph.

### Exercise 6 — Path Copying

When updating a node in a BST, which part needs to be copied?

**Hint:** Nodes on the path from the root to the changed region.

### Exercise 7 — Subtree Sharing

How can a subtree not on the update path be handled?

**Hint:** Share the exact node across both roots.

### Exercise 8 — Cost in Terms of h

Path copying on a tree of height h creates at most how many new nodes in big-O?

**Hint:** O(h).

### Exercise 9 — Balanced Tree

If a tree is balanced, what is h typically?

**Hint:** O(log n).

### Exercise 10 — Skewed BST

If a BST degenerates into a list, how much can a path-copying update cost?

**Hint:** O(n).

### Exercise 11 — Root Version

Why is a single root pointer enough to identify a version of an immutable tree?

**Hint:** The root leads to all nodes forming the snapshot.

### Exercise 12 — Branching

Can two different versions be created from the same old root?

**Hint:** Yes; each update returns a new root without mutating the source root.

### Exercise 13 — Identity

Which operator checks whether two variables reference the same node in Python?

**Hint:** `is`.

### Exercise 14 — Frozen Dataclass

Does `frozen=True` make a list in a field immutable?

**Hint:** No; it only blocks field reassignment.

### Exercise 15 — Linked List

How many new nodes does prepending to a persistent linked list create?

**Hint:** One node, O(1).

### Exercise 16 — Persistent Vector

Why do persistent vectors typically use a multi-way trie instead of a contiguous array?

**Hint:** Only the path to the element being replaced needs to be copied.

### Exercise 17 — COW

When does copy-on-write typically copy data?

**Hint:** When one copy is about to write to a shared region.

### Exercise 18 — MVCC

Why can an old reader still see the old snapshot after a writer commits?

**Hint:** The reader holds the version/root with which it started reading.

### Exercise 19 — Reclamation

When can a shared subtree be reclaimed?

**Hint:** When no live root references it anymore.

### Exercise 20 — Choosing an Approach

A small structure has 20 elements and creates only one snapshot. Would full copy or structural sharing be simpler?

**Hint:** Full copy may be simple and efficient enough; measure the workload.

## 25. Checklist and Summary

Before choosing or implementing multiple versions, check:

1. **Semantics:** does old data need to remain intact after updates?
2. **Immutability:** are shared nodes and payloads truly immutable?
3. **Copy level:** is shallow copy or deep copy needed?
4. **Update shape:** how much of the structure does one update change?
5. **Path:** how many nodes long is the update path?
6. **Balance:** is tree height controlled?
7. **Root:** does each version have its own root/handle?
8. **Sharing:** do unchanged subtrees retain identity?
9. **No-op:** do non-mutating operations preserve the old root?
10. **Aliasing:** are any mutable objects unintentionally shared?
11. **History:** is there a policy for retaining Undo/Redo and branches?
12. **Reclamation:** how are unreachable nodes reclaimed?
13. **Concurrency:** are root publication and reader management safe?
14. **Serialization:** is graph sharing preserved on save if needed?
15. **Performance:** have allocation, memory, cache locality, and latency been measured?

### Key Points to Remember

- Full copy creates an entire duplicate, typically costing O(n) per version created.
- Structural sharing shares unchanged immutable nodes across multiple versions.
- Path copying creates new nodes along the path from root to update region, costing O(h).
- Balanced trees have h = O(log n); unbalanced BSTs have worst-case h = O(n).
- A root pointer represents a version; multiple roots can create a branching history.
- Persistent linked lists can share tails; persistent vectors/maps use tries or trees.
- Copy-on-write defers copying until write, unlike path copying on immutable nodes.
- Frozen objects do not guarantee that nested payloads are immutable.
- Keeping old roots keeps nodes reachable; a version reclamation policy is needed.
- Persistence in RAM does not mean durability on disk.

**Conclusion:** Full copying is an easy-to-understand way to create independent snapshots, but typically costs O(n) time and memory per version. Structural sharing leverages immutability: only creating new nodes along the update path and sharing unchanged subtrees. For a tree of height h, a path-copying update creates O(h) new nodes; if the tree is balanced, the cost is O(log n). Root pointers allow retaining multiple snapshots and creating history branches without modifying old data. For this benefit to be safe, all shared nodes and payloads must be immutable or follow clear ownership rules, and the system must manage the lifecycle of live roots.
