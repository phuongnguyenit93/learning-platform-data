# Partial, Full, and Confluent Persistence: Merging Version Branches

A persistent data structure preserves old versions after updates. However, not every structure allows updating all versions or combining two history branches. Three important levels are **partial persistence**, **full persistence**, and **confluent persistence**. They differ in version update permissions and how versions relate to one another.

- **Partial persistence:** every created version can be read, but only the latest version is allowed to be updated.
- **Full persistence:** any version can be read and updated; updating an old version creates a new branch.
- **Confluent persistence:** in addition to branching, the structure supports combining two versions into a new version.

These levels are useful for configuration history, undo/redo, experimental branches, consistent snapshots, and systems that need to compare or merge states. Proper implementation requires managing version roots, structural sharing, conflict rules, and data structure invariants after each update or merge.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training you to read invariants and evaluate time and memory complexity to select suitable structures. Persistence levels apply those principles to manage multiple states and update histories.

## 1. Version Model

A version is a complete state of a data structure at a logical point in time. For a persistent tree, a version is typically represented by a root pointer. For a linked list, it is a head pointer. For a persistent array, it is the root of a trie or branching tree.

An update operation takes an input version and returns a new version. If structural sharing is used, unchanged nodes are shared; affected nodes are newly created. Shared nodes must not be modified in place, otherwise other versions would be altered as well.

For example, starting from a key set V0:

~~~text
V0 = {10, 20, 30}
~~~

We can create two different states:

~~~text
V1 = insert(V0, 40)   // {10, 20, 30, 40}
V2 = delete(V0, 20)   // {10, 30}
~~~

V1 and V2 both originate from V0. Neither operation alters V0. If the structure supports full persistence, we can continue updating V1 or V2 at any time.

### 1.1. Version Graph

If every update creates a single child version from a single parent version, the history has a tree shape:

~~~text
             V0
            /  \
          V1    V2
          |      \
          V3      V4
~~~

Each node is a version; an edge from parent to child represents an update operation. In this model, a version has only one parent. When merging two versions is allowed, history can become a directed acyclic graph (DAG), because a new version can have two parent versions.

### 1.2. Persistent Is Not Synonymous with Durable Storage

Persistent in data structures refers to retaining multiple queryable logical states during the lifetime of a program or data store. It does not automatically guarantee data survives process termination or power loss. For disk durability, a system still needs snapshots, logs, transactions, or appropriate storage mechanisms.

## 2. Partial Persistence

In **partial persistence**, every created version can be read, but only the latest version is updated. Updates form a linear chain:

~~~text
V0 -> V1 -> V2 -> V3 -> V4
~~~

Suppose V0 is the initial configuration. We create V1 by changing a request limit, V2 by adjusting a timeout, then V3 by enabling a feature flag. The system can re-read V0, V1, or V2 to compare history, but the next write operation can only be performed on V3.

### 2.1. Characteristics

- All old versions can be queried.
- Every update starts from the latest version.
- History has a single main update line, making it easy to follow.
- No need to resolve cases where two independent branches modify the same key.

Partial persistence fits when an application needs history for inspection or auditing, without needing to revert to an old version to start a new update branch.

### 2.2. Simple Implementation

One implementation approach is to store a list of version roots:

~~~text
versions = [root0]

update_latest(operation):
    old_root = versions[last]
    new_root = persistent_update(old_root, operation)
    append versions, new_root
    return new_root

read(version_id, query):
    root = versions[version_id]
    return persistent_query(root, query)
~~~

The update function always grabs the last root in the list. The read function can take any retained root. If the underlying structure does not share data, this approach still works but can cost O(n) memory per snapshot. A persistent tree or persistent list ensures only affected nodes are created.

### 2.3. Configuration History Example

| Version | Change | Readable? | Updatable? |
|---|---|---|---|
| V0 | Initial configuration | Yes | No |
| V1 | Increase load limit | Yes | No |
| V2 | Adjust timeout | Yes | No |
| V3 | Enable new feature | Yes | Yes |

Old versions remain valuable for comparison or restoring a state by creating a new copy from their contents. In pure partial persistence, you do not modify V1 directly to create a separate branch.

## 3. Full Persistence

In **full persistence**, every version can be read and used as input for an update. When updating an old version, the system creates a new child version without altering the source version or other branches.

~~~text
             V0
            /  \
          V1    V2
          |     / \
          V3   V4 V5
~~~

V1 and V2 are created from V0. V3 continues from V1; V4 and V5 are two different branches created from V2. All versions remain readable as long as their roots are retained.

### 3.1. Two Update Branches Example

Suppose an initial set is:

~~~text
V0 = {red, green, blue}
~~~

Team A creates a branch to add yellow:

~~~text
VA = insert(V0, yellow)
   = {red, green, blue, yellow}
~~~

Team B creates another branch from V0 to delete green:

~~~text
VB = delete(V0, green)
   = {red, blue}
~~~

VA and VB coexist without affecting each other. We can still query V0 to see the initial state, VA to inspect Team A's experiment, and VB to inspect Team B's experiment.

### 3.2. Implementing with Path Copying

With a persistent tree, updating a key typically copies nodes along the search path and shares unchanged subtrees. Because each version has its own root, an update can start from any root:

~~~text
update(version_root, operation):
    new_root = persistent_apply(version_root, operation)
    version_id = allocate_version_id()
    versions[version_id] = new_root
    return version_id
~~~

The decisive point is that `persistent_apply` does not mutate nodes referenced by `version_root`. For balanced trees, an update typically creates O(log n) new nodes plus nodes needed for rebalancing. For linked lists, prepending creates one new node in O(1); updating at index i requires copying an O(i) prefix.

### 3.3. Benefits and Costs

Full persistence supports experimental branches, multi-directional undo/redo, and computations based on old snapshots. In return, the system must manage more roots, track parent-child relationships, and reclaim nodes when no version uses them anymore.

If there are b branches and each branch makes u updates, total new nodes depend on total updates across all branches and the number of nodes copied per update. Do not estimate memory solely by version count; a version may create very few new nodes, whereas many deep updates or large changes can create substantial data.

## 4. Confluent Persistence

**Confluent persistence** extends full persistence by allowing two versions to be combined to create a new version. Instead of having only one parent version, a merged version can have two sources:

~~~text
             V0
            /  \
          V1    V2
            \  /
             V3
~~~

V1 and V2 are two branches developed independently from V0. V3 is the merged result. The history is now a DAG: V3 depends on both V1 and V2.

Confluent persistence does not mean every data structure has a natural merge operation. The system must clearly define how to combine contents, handle keys modified on both branches, handle delete-update conflicts, and preserve invariants after merging.

### 4.1. Example: Merging Two Maps

Suppose the initial map is:

~~~text
V0 = {
    host: "api-a",
    timeout: 10,
    retries: 2
}
~~~

Branch A changes `host`:

~~~text
VA = {
    host: "api-b",
    timeout: 10,
    retries: 2
}
~~~

Branch B changes `timeout`:

~~~text
VB = {
    host: "api-a",
    timeout: 20,
    retries: 2
}
~~~

Because the two branches modified different keys, they can be merged into:

~~~text
V3 = {
    host: "api-b",
    timeout: 20,
    retries: 2
}
~~~

Both `host` and `timeout` values are kept from the respective branch that changed them. The `retries` value is unchanged and can be shared or taken from either version.

### 4.2. Conflict Detection Using a Common Base Version

When two branches share a common base version V0, a three-way merge can be used:

- If both branches have the same value, keep that value.
- If only the left branch changed relative to the base, take the left branch's value.
- If only the right branch changed relative to the base, take the right branch's value.
- If both changed in different ways, detect a conflict and invoke the resolution rule.

Pseudocode per key:

~~~text
merge_value(base, left, right):
    if left == right:
        return left

    if left == base:
        return right

    if right == base:
        return left

    return CONFLICT
~~~

In a real implementation, a sentinel `ABSENT` value is needed to distinguish a missing key from a key with value `null`. That way, deletion is also treated as a change. For example, if the left branch deletes key K while the right branch updates K, this is a delete-update conflict requiring a business rule decision.

### 4.3. Conflict Resolution Policies

| Policy | Handling | When suitable |
|---|---|---|
| Prefer left branch | Takes the value from the version chosen as priority | Clear priority order exists |
| Prefer right branch | Takes the value from the other version | One branch has higher authority |
| Last-write-wins | Picks the change with the newer timestamp | Data has reliable timestamps and overwriting updates is acceptable |
| Reject merge | Returns conflict list for user resolution | Critical configurations or data |
| Domain merge function | Combines according to domain-specific rules | Values can be summed, aggregated, or meaningfully merged |

Do not assume last-write-wins is always safe. Clocks between machines can skew, and a later change in time does not necessarily have higher semantic priority. For critical data, rejecting the merge on conflict is usually safer than silently overwriting.

## 5. Merging Different Structures

Merge rules depend on the semantics of the data structure.

### 5.1. Persistent Set

For sets, union, intersection, and difference operations can produce a new result:

~~~text
union(A, B)
intersection(A, B)
difference(A, B)
~~~

If the application simply needs to combine all elements of both sets, `union` is a clear rule. But if each branch represents additions and deletions since a base version, a conflict must be defined when one branch adds an element while the other deletes that same element.

### 5.2. Persistent Map

For maps, merge key by key and compare values of `base`, `left`, and `right`. If two branches changed different keys, they can be combined independently. If both changed the same key, resolve the conflict according to policy.

Persistent hash tries or balanced trees can share unchanged branches. During merge, if two sub-roots point to the exact same node, that region can be skipped because the contents are identical. If the two branches have differing regions, only traverse and combine the modified parts. This is an advantage of structural sharing when nodes have stable identities.

### 5.3. Persistent Search Tree

For search trees, the merged result must preserve the ordering invariant: every key in the left subtree is smaller than the node's key, and every key in the right subtree is larger. If using AVL or red-black trees, balance and metadata such as height or node color must also be maintained.

A simple approach is to traverse the keys of both trees and rebuild the resulting tree; this can take O(n + m) time and memory for the result. Specialized merge algorithms can exploit shared subtrees and key ordering to reduce work when two versions differ only in a few regions.

### 5.4. Immutable Linked List

Two lists can share a tail, yet that does not automatically create an ordered merge operation. To concatenate A before B, nodes of A must be recreated so the new last node points to B. If two branches prepend different elements from the same base list, the application must decide the order of new elements in the result; the list structure cannot infer that intent on its own.

## 6. Invariants and Post-Merge Version Safety

Merging is only correct when the result satisfies the structure's invariants:

- **List:** links must form a finite chain without accidentally introducing cycles; shared nodes are not modified.
- **Search tree:** key ordering between parent nodes and subtrees must be preserved.
- **Balanced tree:** height, color, balance factor, or metadata must be updated properly.
- **Heap:** parent-child ordering relationships must remain valid.
- **Map:** each key has at most one value per chosen conflict policy; deletion must be distinguished from a null value.
- **Composite structures:** counts, segment sums, or derived metadata must be recomputed for new nodes.

Never mutate a node referenced by parent versions or other branches. The merged result must use new nodes for changed parts and only share parts guaranteed unchanged.

## 7. Complexity and Management Overhead

There is no single complexity bound for all merge algorithms. Cost depends on the structure, sizes of both versions, number of differing regions, and how shared regions are detected.

| Activity | Typical cost | Influencing factors |
|---|---|---|
| Reading one version | Per underlying structure | E.g., balanced tree O(log n) for search |
| Updating balanced persistent tree | Commonly O(log n) new nodes | Search path and rebalancing |
| Prepending to persistent list | O(1) | Creating one node |
| Full snapshot copy | O(n) | Structure size |
| General merge of two maps | O(n + m) in simple case | Number of keys in both maps and conflict policy |
| Merge with structural sharing | Can be near proportional to difference | Ability to recognize identical nodes or branches |

Let n and m be the number of elements in the two versions. A general merge may need to inspect O(n + m) keys. If two versions share most of their structure and nodes have stable identities, the algorithm can skip identical regions. However, that efficiency depends on representation and is not an automatic guarantee of every persistent structure.

Beyond computation cost, account for storing version metadata, parent-child relationships, operation logs, conflict lists, and new nodes created during merging.

## 8. Managing Version Identifiers and History

A multi-branch system needs to manage versions as distinct entities:

- Unique version ID.
- One or two parent version IDs.
- Operation or message describing the change.
- Corresponding data structure root.
- Creation timestamp and merge status if needed by the application.

Example metadata:

~~~text
version_id: V3
parents: [V1, V2]
operation: merge
root: root_pointer_3
~~~

Do not use the memory address of the root as a version ID. Addresses can be reused after memory is reclaimed, and two versions can point to the same root if an operation made no actual change. Version IDs must be stable independently of node addresses.

### 8.1. Retaining and Reclaiming Versions

A node can only be reclaimed when no version root or parent node still references it. Garbage collection, reference counting, or lifecycle arenas can be used. When deleting a version from history, check whether child versions or other branches still depend on its nodes.

### 8.2. Recording Provenance

When creating V3 by merging V1 and V2, both parent versions should be recorded. Provenance information helps explain results, inspect conflicts, and trace changes. Storing only root V3 while discarding parent relationships can make the system lose auditability into why a value was chosen.

## 9. Practical Applications

### 9.1. Configuration History

Partial persistence fits when configuration history needs review over time and there is one main update stream. Full persistence helps when testing multiple options from a single configuration. Confluent persistence helps when combining independent changes from multiple teams.

### 9.2. Undo and Redo

A typical sequence of operations creates new versions. Undo moves the current pointer back to the parent version; redo moves forward to a selected child version. If a user edits after reverting to an old version, full persistence creates a new branch. When two branches need combining, the application needs a merge and conflict-resolution mechanism.

### 9.3. Collaborative Editors

Two users can make changes from the same snapshot. The system receives two branches and merges them when both submit changes. For text, merging must understand insert/delete positions, operation ordering, and conflicts; persistent data structures help preserve snapshots but do not automatically resolve collaborative semantics. CRDTs or text synchronization algorithms may be needed when multiple users edit concurrently.

### 9.4. Versioned Data Analytics

A system can store the root of each data version and compare query results before and after updates. Persistent segment trees support historical queries over ranges; persistent maps support inspecting key values at each version. Structural sharing avoids copying entire datasets for small changes.

## 10. Comparing the Three Persistence Levels

| Criterion | Partial persistence | Full persistence | Confluent persistence |
|---|---|---|---|
| Read old versions | Yes | Yes | Yes |
| Update old versions | No, only updates latest version | Yes | Yes |
| Branching | No | Yes | Yes |
| Merge two versions | Not a core capability | Not a core capability | Yes |
| History graph | Chain | Version tree | DAG allowing multiple parents |
| Branch conflict handling | Not needed | Not needed if no merge | Must have policy |
| Design complexity | Usually simplest | Must manage branches | Most complex due to merge |

Confluent persistence encompasses working with multiple branches and adds the merge operation. However, from an application perspective, a fully persistent structure does not automatically become confluently persistent: a well-defined, invariant-preserving merge algorithm is required.

## 11. Process for Designing a Multi-Version System

1. **Identify history needs:** only re-reading or also branching from old versions?
2. **Identify merge needs:** can branches be combined, and does data have natural merge rules?
3. **Choose backing structure:** list, balanced tree, persistent map, segment tree, or structure matching primary operations.
4. **Choose sharing method:** path copying, nodes with change logs, or block-level snapshots.
5. **Define versions:** identifier, parent relationships, root, and update metadata.
6. **Define conflicts:** branch priority, reject merge, domain resolver, or other sync mechanism.
7. **Protect invariants:** never mutate shared nodes and verify ordering, balance, aggregates, or metadata post-merge.
8. **Manage lifecycle:** define version retention duration, node reclamation, and memory limits.
9. **Measure costs:** monitor new node counts, history size, update, query, and merge times.

## 12. Common Mistakes

### Confusing Full Persistence with Confluent Persistence

Full persistence allows creating multiple branches from old versions. It does not automatically define how to combine two branches. If the application needs merging, an additional merge algorithm and conflict policy must be designed.

### Merging Without a Base Version

Three-way comparison requires knowing the base state. Looking only at `left` and `right`, the system can barely distinguish an unchanged value from a value modified back to the old value. Change logs or other metadata can be used, provided an equivalent source of truth exists.

### Using Last-Write-Wins for All Data

Timestamps do not always reflect business ordering. Overwriting can lose valid changes. Choose a resolver based on data meaning and tolerance for lost updates.

### Mutating Shared Nodes During Merge

A merge operation that directly mutates a shared node can alter both input branches. Create new nodes for the resulting parts and share unchanged regions.

### Ignoring Invariants After Merging

Two search trees merged by key list are not automatically a valid balanced tree. Two heaps joined arbitrarily can violate parent-child relationships. Always verify or rebuild the structure to satisfy invariants.

### Failing to Control Version Count

Keeping all roots forever can keep many unneeded nodes alive. A history retention policy, version pruning, and reference control are required.

## 13. Key Takeaways

Partial persistence allows reading all versions but only updating the latest version. Full persistence allows updating any version and creating multiple branches. Confluent persistence allows merging two versions to create a new version, making the history a DAG and requiring conflict-handling rules.

All levels of persistence rely on retaining version roots and never mutating shared data. Choose the level matching your historical reading, branching, and merging needs; clearly define merge semantics; protect invariants of lists, trees, heaps, or maps; and manage memory and version provenance. Persistent structures preserve old states, while combining states requires dedicated logic suited to the application's data.
