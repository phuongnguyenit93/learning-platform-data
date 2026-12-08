# Persistent Structures: Preserving Old Versions After Updates

In a typical data structure, an update operation usually modifies the current state directly. After replacing a value in an array or inserting a node into a tree, the previous state is no longer accessible unless we manually copy it. A **persistent data structure** allows preserving old versions after updates. Each change creates a new version, while previous versions can still be read and used.

To achieve this without copying the entire structure on every update, many persistent structures use **structural sharing**: creating new nodes or data segments only for the affected parts, while unchanged parts are shared between versions. This approach combines node immutability with managing multiple version roots.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training you to read invariants and evaluate time and memory complexity to select suitable structures. Persistent structures are an important application of trees, lists, and immutability thinking: they help manage state history while keeping copying costs under control.

## 1. What Does Persistent Mean?

A data structure is called persistent when an update operation returns a new version and previous versions remain valid for querying. The word "persistent" here refers to **the continued existence of multiple versions in memory or in the data model**, not to data being durably written to disk across power loss.

For example, consider a linked list containing:

~~~text
V0: 10 -> 20 -> 30 -> null
~~~

Prepending element 5 creates a new version:

~~~text
V1: 5 -> 10 -> 20 -> 30 -> null
~~~

Version V0 still starts with 10. V1 uses a new node containing 5, while the tail `10 -> 20 -> 30` is shared with V0. Both versions can be traversed independently.

With a standard mutable structure, if we change the list head pointer or modify links directly, V0 would also be altered. With a persistent structure, shared nodes are never modified in place.

### 1.1. Immutability and Versions

Two foundational principles:

- **Node immutability:** after a node is created and included in a version, its fields are not modified directly.
- **Version root:** each version has its own root reference. The root determines all state reachable within that version.

A new version can point to new nodes and shared old nodes. Simply keeping the root of an old version preserves all data reachable from that root.

## 2. Structural Sharing Instead of Full Copying

Suppose an initial binary search tree has root 8, left child 3, and right child 10. We insert key 4. The search path goes from 8 left to 3, right to 6, then to the left child position of 6. The algorithm creates copies of the nodes on the path, updates links in the copies, and keeps unaffected subtrees intact.

Example with the initial tree:

~~~text
Version V0
        8
       / \
      3   10
     / \
    1   6
~~~

After inserting 4:

~~~text
Version V1
        8'
       /  \
      3'   10
     / \
    1   6'
       /
      4
~~~

Nodes 8, 3, and 6 on the update path have new versions created (marked with primes). Nodes 10 and 1 are unchanged and can be shared with V0. Tree V0 retains its original structure.

### 2.1. Path Copying

The technique of creating copies for nodes along the update path is called **path copying**:

1. Find the path from the root to the update location.
2. Create a new node for the end of the path.
3. Walk back up the path, creating a copy of each parent node with one link pointing to the new child.
4. Keep links to unchanged subtrees intact.
5. Return the new root as the representative for the new version.

Old nodes are not modified. The new root and old root can share most subtrees.

### 2.2. Pseudocode for Inserting into a Persistent Search Tree

~~~text
insert(node, key):
    if node == null:
        return Node(key, null, null)

    if key == node.key:
        return node

    if key < node.key:
        new_left = insert(node.left, key)
        return Node(node.key, new_left, node.right)
    else:
        new_right = insert(node.right, key)
        return Node(node.key, node.left, new_right)
~~~

The function does not mutate the input node. As recursion unwinds, it creates a new parent node with one new child and preserves the other child. If the key already exists, the example above returns the old node itself; a persistent map could replace the value by creating a new node while still sharing both subtrees.

This is pseudocode for a non-self-balancing search tree. If the tree has height h, searching and updating take O(h). With a balanced tree and an appropriate persistent rebalancing mechanism, the update path has O(log n) nodes; tree rotations must also create new versions for affected nodes rather than mutating shared nodes.

## 3. Persistent Linked List

A singly linked list is a natural structure to illustrate persistence. A node holds a value and a pointer to the next node. When prepending to the front of the list, we only need to create a new node pointing to the old head:

~~~text
push_front(version, value):
    return Node(value, version.head)
~~~

If the old list has n elements, this operation creates exactly one new node, taking O(1) time and O(1) extra memory. The tail of the list is shared completely.

Example:

~~~text
V0: A -> B -> C
V1: X -> A -> B -> C
V2: Y -> A -> B -> C
~~~

V1 and V2 are two different update branches from V0. All three versions share the tail `A -> B -> C`.

The limitation is that operations at the end of the list or updating a middle node may require traversing and copying a prefix. For instance, replacing the value at index i typically requires recreating i nodes from the head to that position, then sharing the tail after the update position. Therefore, a persistent linked list is well-suited for prepending, immutable stacks, and stack-like state history.

## 4. Persistent Array and Vector

A standard array stores elements contiguously. To keep the old version after updating an element, the simple way is to copy the entire array:

~~~text
new_array = copy(old_array)
new_array[i] = value
~~~

With n elements, an update takes O(n) time and O(n) new memory. This approach is easy to understand but expensive when the array is large and updates are frequent.

### 4.1. Branching Tree for Storing a Persistent Array

A more efficient way is to represent the array using a trie or fixed-branching tree. Leaves hold elements, while internal nodes point to groups of elements. To update position i:

1. Use bit groups of index i to walk from the root down to a leaf.
2. Create copies of the nodes along the path.
3. Replace the value in the new leaf.
4. Leave branches not on the path unchanged.

If the tree has branching factor B and depth around log_B(n), each update creates only O(log_B n) nodes. With a fixed B, the number of new nodes grows with tree height rather than total array size.

Element access also follows the index path and takes O(log_B n) steps in the simple model. A practical persistent vector may use a large branching factor, tail optimization, and concatenation optimizations to reduce constants.

## 5. Persistent Segment Tree

A persistent segment tree is an important example when multiple versions of an array and range queries are needed. A segment tree partitions an index domain into intervals; each node stores aggregate information for its corresponding interval, such as sum, min, or max.

Suppose an array has n elements and each node stores the segment sum:

- Leaves store the value at a single index.
- Internal nodes store the sum of their two child nodes.
- The root stores the sum of the entire array.

When updating an element at index i, only nodes on the path from the root to leaf i need to change. We create new nodes along that path and share the remaining subtrees.

With a balanced segment tree:

- Creating a new version after a point update requires O(log n) new nodes.
- Querying a range sum requires visiting O(log n) nodes in the standard query model.
- Each version root represents the entire array at a point in time.

### 5.1. Example Update History

Suppose the initial array is:

~~~text
A0 = [2, 4, 6, 8]
~~~

Create version A1 by changing the element at index 1 to 10:

~~~text
A1 = [2, 10, 6, 8]
~~~

Then create A2 from A0 by changing the element at index 3 to 1:

~~~text
A2 = [2, 4, 6, 1]
~~~

A1 and A2 are both created from A0 without affecting each other. The persistent segment tree stores separate roots and shares unchanged branches. We can query the sum of range `[0, 3]` across all three versions:

| Version | Array | Sum |
|---|---|---:|
| A0 | [2, 4, 6, 8] | 20 |
| A1 | [2, 10, 6, 8] | 26 |
| A2 | [2, 4, 6, 1] | 13 |

This is a useful way to answer historical queries without copying the entire array on every change.

## 6. Levels of Persistence

Not every persistent structure allows updating all versions. There are three common levels and one extended level:

| Level | Read old versions | Update old versions | Behavior |
|---|---|---|---|
| Ephemeral | No | No | Only current state is kept |
| Partial persistence | Yes | Only update the latest version | History is readable, but updates follow a single current branch |
| Full persistence | Yes | Yes | Any version can be chosen to create a new child version |
| Confluent persistence | Yes | Depends on design | Two versions can be combined into a new version |

### 6.1. Partial Persistence

In partial persistence, previous versions can still be queried, but only the latest version is updated. The history forms a linear chain:

~~~text
V0 -> V1 -> V2 -> V3
~~~

This model fits configuration history or data that needs to be inspected without needing to branch off an old version.

### 6.2. Full Persistence

In full persistence, any version can be updated. The history becomes a branching version graph:

~~~text
        V1 -> V3
       /
V0 ---+
       \
        V2 -> V4
~~~

V1 and V2 are created from V0. V3 continues from V1, while V4 continues from V2. Keeping version roots allows each branch to be read independently.

### 6.3. Confluent Persistence

Confluent persistence allows creating a new version by combining two previous versions. For example, two configuration branches can be merged into a new state. However, the merge operation requires clear rules to resolve conflicts and depends on the type of structure. One cannot assume every tree, array, or list has a natural merge operation.

## 7. Complexity and Memory Cost

The cost of a persistent structure depends on how many nodes must be copied per update and how much data is shared.

Let n be the initial number of elements, u be the number of updates, and h be the structure's height:

| Structure / operation | Update time | New memory per update | Notes |
|---|---:|---:|---|
| Persistent linked list: push front | O(1) | O(1) nodes | Shares entire tail |
| Linked list: update index i | O(i) | O(i) nodes | Copies prefix up to that index |
| Persistent search tree of height h | O(h) | O(h) nodes | Copies search path |
| Persistent balanced tree | O(log n) | O(log n) nodes | Must copy rebalancing nodes |
| Full-copy array | O(n) | O(n) elements | Simple to implement but memory-heavy |
| Trie-based persistent vector | O(log_B n) | O(log_B n) nodes | B is fixed branching factor |
| Persistent segment tree: point update | O(log n) | O(log n) nodes | Shares unchanged segments |

With a balanced tree having n initial nodes and u updates, if each update only copies O(log n) nodes, the total memory is roughly:

~~~text
O(n + u log n)
~~~

This is an estimate for a linear update history assuming old nodes are retained. If there are multiple version branches, total new nodes depend on total updates across all branches. If old versions are dereferenced and the memory collector reclaims unused nodes, actual memory can be lower.

Structural sharing reduces cost compared to full copying, but does not make memory cost zero. Keeping every version forever can cause memory to grow with update history.

## 8. Application Benefits

### 8.1. Undo, Redo, and State History

Editors, design tools, or configuration apps can retain the root of each state. When the user updates, the system creates a new version. Undo simply switches back to the old root; redo switches forward to the new root if that version is still kept.

With mutable structures, undo often requires recording inverse operations or snapshots. Persistent structures preserve previous states directly, so reverting to a version can be as simple as changing the root reference.

### 8.2. Consistent Snapshots for Multiple Readers

A reader can hold the version root at the time it begins. Meanwhile, a writer creates a new version and publishes the new root. The reader continues to see a consistent old state, while new tasks can use the new state.

Because shared nodes are immutable, multiple tasks can read concurrently without per-node locks. However, publishing new roots, managing the version table, and reclaiming memory still require proper synchronization.

### 8.3. Experimental Branches and Configurations

A system can create two configuration branches from the same base version to test two alternatives. Each branch updates independently, compares results, and then either one branch is chosen or they are merged according to business rules. Full persistence avoids copying the entire configuration for each branch.

### 8.4. Historical Queries

A persistent segment tree or persistent map can answer queries about data at an earlier point in time. For example, an analytics system can ask for the total score, count, or state at version k without rebuilding the entire dataset from scratch.

## 9. Implementation and Lifecycle Management

### 9.1. Separating Immutable Data from Version Roots

A common design consists of:

- Immutable nodes, which are only created new.
- A root representing each version.
- A table or list managing version IDs and corresponding roots.
- Rules for creating, deleting, and querying versions.

On update, the function takes the old root and the changed data, and returns a new root. Never modify the old root or shared nodes.

### 9.2. Memory Management

Multiple versions can reference the same node. A node is only freed when no version or parent node references it anymore. Common management strategies include:

- **Garbage collection:** the collector traces live roots and reclaims unreachable nodes.
- **Reference counting:** each node counts how many references hold it; when the count drops to 0, the node can be freed and decrements references to its children.
- **Generational arenas or regions:** allocate by version group or processing batch, then free the entire region when no versions in the region are used anymore.

Reference counting requires thread-safe counter updates when multiple threads share nodes. Garbage collection can increase latency or peak memory. Arenas are simple but only work when version lifetimes can be managed in groups.

### 9.3. Publishing a New Version

In a multi-threaded environment, a common pattern is to build the entire new tree first, then publish the new root via an atomic operation or under a short lock. Readers grab a stable root and traverse immutable nodes. Care must be taken to ensure the old root is not reclaimed while readers are still using it.

### 9.4. Version Identifiers

Do not rely solely on the memory address of a root as a business identifier. Use a separate version ID, timestamp, or transaction ID. Two versions might share the same root if no actual change occurred; conversely, a memory address can be reused after a version is reclaimed.

## 10. Comparison with Snapshots, Copy-on-Write, and Operation Logs

| Approach | How old state is kept | Typical cost | Best suited when |
|---|---|---|---|
| Full snapshot copy | Creates a full copy each time | O(n) per snapshot | Small structures, few snapshots |
| Persistent with path copying | Copies only changed path or region | O(h) nodes per update | Many versions needed and structure is shareable |
| Copy-on-write | Shares pages or blocks until a write, then copies written block | Depends on copied block size | Working at memory page, file, or storage system level |
| Event log / undo log | Stores operations or deltas to replay or invert | Proportional to event count and size | Auditing, replay, and business history needed |

A persistent data structure is a data organization in which versions are directly queryable objects. Snapshots and event logs are history-saving strategies at a different level; they can be combined with persistent structures but are not synonymous with them.

Copy-on-write also shares data until a write, but usually operates at the page or block level. Path copying in a persistent tree shares at the node and data-structure path level.

## 11. Common Design Mistakes

### Modifying a Shared Node

If you directly update the left pointer of a node referenced by both V0 and V1, both versions can change. This is a serious violation of immutability. Create a node copy and connect the copy only to the new root.

### Copying More Than Necessary

Copying the entire tree on every update is still correct with respect to versioning, but loses the benefit of structural sharing. Copy only nodes on the update path or regions that actually changed.

### Retaining Too Many Version Roots

If every root remains referenced, nodes used only by old versions cannot be reclaimed. A history retention policy, version count limit, or version expiration rules matching product requirements are needed.

### Rebalancing by Mutating Old Nodes

AVL, red-black trees, or treaps may need rotations and link changes. In a persistent implementation, new nodes must be created for the rotated portion and attached to the new root. Modifying pointers on old nodes corrupts previous versions.

### Confusing Persistence with Disk Durability

An algorithmic persistent structure may exist only in RAM. If recovery after process termination or power loss is required, logging, snapshots, or durable storage must be added. These two requirements must be designed separately.

### Not Defining Merge Rules

Full persistence allows branching, but does not automatically provide a way to merge two branches. If the application needs merging, conflicts, update ordering, and data combination rules must be defined. This is the core of confluent persistence.

## 12. When Should You Use Persistent Structures?

Consider persistent structures when:

- You need to query or revert to old states after many updates.
- Multiple versions share most of their data, so structural sharing saves memory.
- Multiple tasks need to read stable snapshots while another task creates new versions.
- You need to create experimental branches from the same base state.
- The structure has small update paths relative to total data, such as balanced trees or segment trees.

Do not choose persistence merely because it feels "safer" without measuring costs. If only a single current state is needed and history is unnecessary, a mutable structure is usually simpler and more economical. If nearly all data changes on almost every update, path copying may not save much compared to full copying.

## 13. Key Takeaways

A persistent structure creates a new version upon update and keeps old versions intact for querying. A common implementation is path copying combined with structural sharing: copying nodes on the changed path while sharing unchanged parts. Linked lists fit O(1) prepends; balanced trees and persistent segment trees typically need O(log n) new nodes per update; persistent arrays can use a branching trie to avoid full copying.

Distinguish partial persistence, full persistence, and confluent persistence by version update permissions. Also manage version roots, node lifetimes, memory, and synchronization when publishing new states. Structure selection must be based on the number of versions to keep, the number of elements changing per update, and the application's historical query needs.
