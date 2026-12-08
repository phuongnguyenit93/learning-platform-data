# Managing Version Lifecycles and the Cost of Retaining Shared Nodes

Persistent data structures allow multiple versions to coexist by keeping old nodes and sharing unchanged parts of the structure. This approach reduces how many nodes must be created on updates, yet it does not mean memory is freed immediately after every operation. A node can only be reclaimed when **no version, live node, or running task still references it**.

Therefore, persistent tree design must answer two parallel questions: how many extra nodes does an update create, and how many roots does the system retain over time? If every snapshot is kept, nodes on the update paths of each version may remain referenced. If only the current root is kept, many nodes on old paths become unreachable and can be reclaimed by the garbage collector. The version retention policy determines the actual memory footprint.

This lesson belongs to the **Immutability and Versions** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/memory complexity to choose the right structure. This lesson focuses on **managing version lifecycles and the cost of retaining shared nodes**, including root registries, reachability, memory reclamation, retention policies, structural sharing costs, and usage measurement.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why shared nodes are reclaimed only when no live references remain.
2. Distinguish allocated nodes, reachable nodes, and memory held by the process.
3. Model multiple versions using roots referencing a shared node DAG.
4. Analyze memory cost in terms of retained version count and tree height.
5. Design a registry managing roots by version ID.
6. Choose a version retention policy: current-only, sliding window, checkpoint, or pinning.
7. Distinguish reference counting from tracing garbage collection.
8. Explain the impact of readers holding old snapshots on reclamation timing.
9. Understand why manual reclamation needs epochs, hazard pointers, or RCU.
10. Measure distinct nodes and shared nodes across roots.
11. Identify overhead from metadata, pointers, allocators, and serialization.
12. Design compaction/rebuild without breaking active snapshots.

## 2. Each Version Is Held by a Root

In a persistent tree, a root is the handle representing a complete state. Updates create new roots; old roots remain usable as long as the program keeps a reference to them.

For example, after inserting a key:

```text
       root V0                         root V1
          |                               |
        node A                          node A'
        /    \                          /     \
    subtree B  subtree C           subtree B' subtree C
                                      (new)       ^
                                                 |
                                      subtree C is shared

Two different roots; branch B is recreated, branch C is unchanged.
```

A version is not a separate copy of every node. It is a root plus all nodes reachable from that root. Multiple roots can reach the same node, so the union of versions forms a DAG.

If `root V0` is no longer kept, V0 ceases to be a queryable version through the registry. However, nodes that belonged to V0 are reclaimed only if no other reference paths to them remain.

## 3. Three Memory Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| Allocated | Allocator has created the memory/node | A new node was just allocated |
| Reachable/live | Traversable from a root or live reference | Node belongs to a retained snapshot |
| Resident/committed | Memory the runtime or OS still holds/allocates for the process | The heap may not return pages to the OS even after objects are freed |

When dropping a root, some nodes may become unreachable. The garbage collector or reference counting may free the corresponding objects, yet the allocator may not immediately return all memory pages to the operating system. Thus, process RSS can drop slowly or stay unchanged even when live object counts drop.

Counting reachable nodes helps understand the data structure; measuring live heap/runtime memory and RSS helps understand process cost. The two metrics cannot substitute for each other.

## 4. Reachability Determines Which Nodes Stay Alive

A node remains alive if there exists at least one reference path from:

- A retained version root.
- Another live node.
- A local variable, stack frame, closure, or active object.
- A reader/task holding a snapshot.
- Another cache or registry holding roots or nodes.

Deleting a version ID from a registry does not guarantee that version's nodes are reclaimed immediately. A local variable might still hold the old root or a reader might not have finished yet.

Conversely, when a parent node was referenced solely by an old root and that root is dropped, the parent node can become unreachable. If that parent node was the only path leading to a chain of unshared nodes, that entire chain can be reclaimed as well.

## 5. Why Cannot Shared Nodes Be Deleted per Version?

Suppose V0 and V1 both reference node C:

```text
root V0 ----\
             +----> node C ----> subtree D
root V1 ----/
```

If V0 is deleted, node C is still reachable from V1. If the system freed C merely because V0 was dropped, V1 would point into freed memory and the structure would be corrupted.

Therefore, node lifetime depends on **all references combined**, not on which version created the node. A node created while building V0 can outlive V0 because newer versions continue sharing it.

## 6. Reference Counting

Reference counting tracks how many strong references hold an object. When the reference count reaches 0, the object can be freed immediately.

For a persistent tree:

1. A root holds a reference to the root node.
2. Each node holds references to its children.
3. A new root can point to an old subtree, incrementing the reference count on that subtree.
4. When a root is dropped, the root reference is decremented.
5. If the old root node is no longer held by anyone, it is freed; freeing it decrements references to its children.
6. The process continues until reaching nodes still referenced by other roots or live nodes.

In languages with shared ownership, this mechanism can be implemented via per-node reference counts. In Python, deleting a name from a dict only removes one reference; the object may still be held by another variable or parent node.

Reference counting enables prompt reclamation when strong references disappear, yet updating counts has overhead and requires handling reference cycles. A persistent tree with only parent-to-child edges forms an acyclic DAG, though inner payload values can still form cycles of their own.

## 7. Tracing Garbage Collection

A tracing garbage collector does not necessarily store exact reference counts per node. It starts from the set of roots the runtime considers live, marks reachable objects, and reclaims unmarked objects.

For a persistent tree:

- Each retained version root is a starting point.
- Children reachable from a root are kept.
- A node shared by multiple versions only needs to be marked once.
- Nodes unreachable from any live root can be reclaimed.

Tracing GC handles reference cycles better than pure reference counting. In return, reclamation timing can be non-deterministic and freed memory may remain inside the runtime's heap for reuse.

Do not write application logic assuming a node will be freed immediately right after the statement that drops a root. Rely on the language/runtime's memory management contract.

## 8. Reference Counting vs. Tracing GC

| Criterion | Reference counting | Tracing GC |
|---|---|---|
| Reclamation timing | Usually when count drops to 0 | When collector runs and finds object unreachable |
| Reference cycles | Needs extra mechanism | Can reclaim unreachable cycles |
| Update cost | Increment/decrement count on reference change | Periodic mark/sweep cost |
| Freeing latency | Usually more predictable | Can be delayed |
| Persistent DAG | Fits well if ownership managed cleanly | Natural via reachability from roots |
| RSS | Allocator may retain freed regions | Runtime/allocator may retain heap for reuse |

Some runtimes combine techniques, such as reference counting alongside a cycle collector. How the application manages roots remains crucial regardless of the runtime's mechanism.

## 9. New Node Cost per Update

Let:

- n: number of nodes in the current tree.
- h: tree height.
- v: number of retained versions.
- c: average memory cost of one node, including payload, pointers, and metadata.

A path-copying update typically creates O(h) new nodes. If each new node has an average size of c bytes, allocation cost per update is:

\[
M_{\mathrm{update}}=O(c h).
\]

With a balanced tree, `h=O(log n)`, so new node cost per update is `O(c log n)`. With a skewed BST, h can be O(n).

This cost is the number of newly created nodes, not the total memory of all live versions.

## 10. Memory When Retaining Every Version

Suppose we start with `n_0` nodes and perform v updates. Let `h_i` be the height of the i-th update path. If each update creates at most a number of new nodes proportional to `h_i`, total allocated nodes are bounded by:

\[
N_{\mathrm{allocated}}
=O\left(n_0+\sum_{i=1}^{v}h_i\right).
\]

If all roots are kept and no nodes are reclaimed:

\[
N_{\mathrm{retained}}
=O\left(n_0+\sum_{i=1}^{v}h_i\right).
\]

For a balanced tree growing in size:

\[
N_{\mathrm{retained}}
=O(n_0+v\log(n_0+v)).
\]

This is an upper bound on newly created nodes; structural sharing counts unchanged nodes only once in the union of versions. If an update is a no-op, such as inserting an already-existing key, it may create 0 nodes.

Estimation example: an initial tree has about 1,000 nodes, 100 new versions are retained, and each update creates about 12 nodes on the path. Retained new nodes are around 1,200 nodes; the union of versions is around 2,200 nodes, rather than copying roughly 1,000 nodes per snapshot. This is an illustrative calculation by node count, excluding metadata bytes and runtime overhead.

## 11. Memory When Retaining Only the Current Root

If only the latest root is retained and no reader or cache holds old roots:

- Nodes on old paths that were replaced can become unreachable.
- Unchanged subtrees remain reachable from the new root.
- Total reachable nodes usually stay on the same order as current tree size, O(n).

This does not mean the runtime immediately returns all memory to the OS. Unreachable nodes may wait for the collector; the allocator may retain pages for reuse.

The key point is that path copying does not inherently cause memory to grow forever with the number of updates. Live memory depends on retained roots and references.

## 12. Sliding Window: Retaining Only the K Most Recent Versions

A common policy is to retain the current version and the `K-1` preceding versions:

```text
History: V0 -> V1 -> V2 -> V3 -> V4 -> V5

Keep K = 3:
                  [V3] [V4] [V5]

Drop roots V0, V1, V2 from the registry.
Nodes still shared by V3, V4, V5 remain alive.
```

If each update creates O(h) nodes and only the K most recent snapshots are kept, extra historical nodes from recent update paths are usually bounded by O(Kh), plus the current structure. Exact bounds depend on operations, branching, and removed/replaced node counts.

Sliding windows suit short-range undo or debugging recent states, yet cannot satisfy long-term historical query requirements.

## 13. Checkpoints and Change Logs

When long history must be kept without holding every root in RAM, you can combine:

1. Save periodic checkpoints.
2. Log operations or events between two checkpoints.
3. Drop intermediate roots from memory when no longer needed.
4. When needing to restore an old point in time, load the nearest checkpoint and replay the log.

A checkpoint can be a full serialization of the tree or a durably saved persistent snapshot. Logs require ordering, IDs, versions/schemas, and deterministic replay rules.

Do not confuse **persistent data structures** with **durable persistence**. Persistent data structures mean old versions remain in memory after updates. Durable persistence means data survives restarts/crashes, usually requiring serialization, transactions, or durable storage.

## 14. Pinning: Retaining a Snapshot Longer Than the Default Policy

Some versions may need to be retained longer because:

- A report is reading an old snapshot.
- A background task needs consistent data.
- A user has an edit branch open.
- A transaction needs a snapshot as of its start time.
- A checkpoint is marked important.

These references can be treated as **pins**. A version is dropped from the default registry only when it is no longer pinned or policy allows reclamation.

Pinning must have a clear lifecycle: who creates the pin, when is it released, is there a timeout, and how are leaked pins detected? A reader forgetting to release a snapshot can keep a large chunk of history alive longer than intended.

## 15. Root Registry and Version IDs

Applications typically need a registry mapping version IDs to roots:

```text
version_id -> root

"v100" -> root A
"v101" -> root B
"v102" -> root C

current_version = "v102"
```

The registry owns strong references to retained versions. Removing an ID from the registry drops one reference path, yet does not guarantee nodes are reclaimed if another place holds the root.

A version record can store:

- Unique version ID.
- Root handle.
- Parent version or list of source versions that created it.
- Creation timestamp and business metadata.
- Pin/retention status.
- Checkpoint/log offset if any.

Do not store historical metadata by mutating tree nodes; keep version metadata in the registry or a separate wrapper object.

## 16. Python Illustration: Persistent BST and Counting Reachable Nodes

The example below uses immutable nodes, path-copying insert, and a multi-root registry. The statistics function counts nodes in each version and distinct nodes in the union of roots. It measures reference structure, not exact bytes held by the Python allocator.

```python
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True, eq=False)
class Node:
    key: int
    left: Optional["Node"] = None
    right: Optional["Node"] = None


def insert(root: Optional[Node], key: int) -> Node:
    if root is None:
        return Node(key)
    if key == root.key:
        return root
    if key < root.key:
        new_left = insert(root.left, key)
        if new_left is root.left:
            return root
        return Node(root.key, new_left, root.right)

    new_right = insert(root.right, key)
    if new_right is root.right:
        return root
    return Node(root.key, root.left, new_right)


def reachable_nodes(root: Optional[Node]) -> set[Node]:
    seen = set()
    stack = [] if root is None else [root]

    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        if node.left is not None:
            stack.append(node.left)
        if node.right is not None:
            stack.append(node.right)
    return seen


def sharing_report(roots: dict[str, Optional[Node]]) -> dict:
    owner_count = {}
    per_version = {}

    for version_id, root in roots.items():
        nodes = reachable_nodes(root)
        per_version[version_id] = len(nodes)
        for node in nodes:
            owner_count[node] = owner_count.get(node, 0) + 1

    unique_nodes = len(owner_count)
    shared_nodes = sum(
        1 for owners in owner_count.values() if owners > 1
    )
    total_per_root = sum(per_version.values())

    return {
        "per_version_nodes": per_version,
        "unique_reachable_nodes": unique_nodes,
        "shared_nodes": shared_nodes,
        "extra_root_references": total_per_root - unique_nodes,
    }


roots = {"v0": None}
for key in [8, 3, 12, 1, 6, 10, 14]:
    roots["v0"] = insert(roots["v0"], key)

roots["v1"] = insert(roots["v0"], 4)
roots["v2"] = insert(roots["v1"], 5)

print(sharing_report(roots))
```

`eq=False` keeps default object identity comparison on nodes, so the set counts each physical node once. If a dataclass used value-based equality, two distinct nodes with equal values might be collapsed incorrectly in statistics.

## 17. Reading Statistics Properly

Fields in the report mean:

- `per_version_nodes`: number of nodes reachable from each individual root.
- `unique_reachable_nodes`: number of distinct nodes reachable from at least one root in the registry.
- `shared_nodes`: number of nodes referenced by at least two roots.
- `extra_root_references`: total node appearances across per-root reachable sets minus distinct node count.

`extra_root_references` is not bytes saved. It counts overlap in reachability across roots. A node may be shared by many roots, yet its byte cost still depends on object size, pointers, allocator, and payload.

`reachable_nodes` traverses each root. Total complexity is roughly `O(R + E_R)`, where R is total node visits across roots and `E_R` is edges examined. Auxiliary memory is `O(U_R)` for the set of distinct nodes. Do not run full measurements on every request in large systems; use sampling, periodic metrics, or test-environment instrumentation.

## 18. Dropping a Version from the Registry

Dropping a version can be simple:

```python
def drop_version(roots, version_id, current_version):
    if version_id == current_version:
        raise ValueError("cannot drop the current version")
    if version_id not in roots:
        return False
    del roots[version_id]
    return True


current_version = "v2"
drop_version(roots, "v0", current_version)
print(sharing_report(roots))
```

After dropping `v0`, nodes referenced solely by root `v0` can become unreachable. Nodes shared by `v1` or `v2` remain alive. This function only removes the reference from the registry; it does not call a specific node-freeing API.

In real applications, check pins, active transactions, readers holding snapshots, and retention policies before dropping a version.

## 19. Counting Shared Nodes Does Not Mean Measuring Saved Bytes

Two shared nodes can have very different sizes:

- A node with only two pointers and an integer key.
- A node containing a large string payload.
- A node containing metadata, caches, or auxiliary arrays.
- A wrapper node pointing to an out-of-heap data block.

To estimate bytes, measure the shallow size of each node and its owned payload regions while avoiding counting the same object multiple times. A single `getsizeof` call usually measures only the shallow object, not the whole reference graph.

In Python, `sys.getsizeof` can be useful for shallow objects; in other runtimes, use appropriate profilers/heap snapshots. Reachable node count remains a good metric for comparing before/after versions, yet does not replace a memory profiler.

## 20. Costs Beyond Nodes: Metadata, Roots, and Allocators

Total memory of a persistent system can consist of:

\[
M_{\mathrm{total}}=
M_{\mathrm{nodes}}+
M_{\mathrm{roots}}+
M_{\mathrm{metadata}}+
M_{\mathrm{allocator}}+
M_{\mathrm{indexes}}.
\]

Where:

- Nodes hold keys/values, child pointers, height, size, or hash.
- The root registry holds version IDs, handles, and metadata.
- Metadata stores timestamps, parent versions, pin counts, checkpoint offsets.
- The allocator has headers, alignment, free lists, and fragmentation.
- Secondary indexes may map version IDs, ranges, or pin states.

If nodes are small yet each node is a separate heap object, object and pointer overhead can exceed the payload. Arenas or packed node arrays can reduce overhead, but require careful lifetime management because multiple versions share nodes.

## 21. Common Retention Policies

| Policy | How kept | Best suited when | Risk |
|---|---|---|---|
| Current-only | Only current root | No undo/snapshot needed | Cannot revert to old states |
| Sliding window | Keep K most recent versions | Short-term undo, debugging | Snapshots older than K are dropped |
| Time-based | Keep for a time duration | Short-term audit, time-windowed tasks | High traffic causes fluctuating root counts |
| Checkpoint | Keep periodic checkpoints and logs | Long history, limited RAM | Must replay logs on restore |
| Pinned versions | Keep explicitly referenced snapshots | Transactions, reports, open branches | Leaked pins keep nodes alive long |
| Quota-based | Keep until hitting memory budget | RAM-constrained systems | Needs clear eviction and priority policies |

Policies can be combined. For example, keep the 20 most recent versions, checkpoint every 100 updates, and pin snapshots currently opened by users.

## 22. Choosing a Policy Based on Workload

Start from historical query requirements:

- If only reading the latest state, current-only usually suffices.
- If needing a few steps of undo, a sliding window has a clear bound K.
- If needing history over time, time-based retention or checkpoints/logs fit better.
- If users create multiple parallel branches, manage roots by branch ID and pin by branch lifetime.
- If snapshots are used long-term by readers, measure pin duration and nodes kept alive solely by those readers.

Do not set retention solely by version count if version sizes vary wildly. A small update may create few nodes; a batch update or rebalance may create many nodes. Quotas by node/byte count or heap pressure may fit better.

## 23. Compaction and Rebuild

After a long time, a tree may contain metadata or layouts that are no longer optimal. A new tree can be rebuilt from current data to:

- Produce a better-balanced shape.
- Compact or change node layouts.
- Drop obsolete metadata.
- Migrate to a new format version.

Rebuilding creates a new set of nodes. While old roots remain retained, both the old tree and new tree coexist, so memory can spike. Only after all old snapshots are dropped and no readers hold them can old nodes be reclaimed.

A safe strategy:

1. Identify the source root to rebuild.
2. Build the new root separately.
3. Verify ordering, metadata, and element count.
4. Publish the new root as a new version.
5. Keep the old root during the allowed rollback/pin window.
6. Reclaim the old root per retention policy.

Never mutate old nodes in place during compaction; doing so breaks snapshots and can cause reader errors.

## 24. Serialization and Cost of Storing Multiple Versions on Disk

Structural sharing in RAM does not automatically translate to sharing when serialized. If each version is written as an independent tree, the same subtree may be written repeatedly.

There are two directions:

- **Independent snapshots:** serialize each root in full. Simple to load individually yet uses more space.
- **ID-based object graph:** write each node once, store child node IDs, and store each version's root ID. This preserves sharing on disk yet needs a format, reference management, and garbage collection for the object store.

Another option is periodic checkpoints and update logs. When designing a durable format, mind schema versions, checksums, crash consistency, and procedures to reclaim nodes no longer referenced by any snapshot.

## 25. Long-Lived Readers and Safe Reclamation

In concurrent environments, a writer may drop an old root from the registry while a reader is still traversing that tree. If the runtime uses garbage collection or proper reference counting, the reader's reference keeps nodes alive. With manual memory management, the writer cannot free nodes immediately merely because the registry dropped the root.

Common techniques:

- **Reference counting:** the reader holds a strong reference to the root; releases the root when finished.
- **Epoch-based reclamation:** readers announce the epoch they are reading; nodes are reclaimed only after no readers remain in older epochs.
- **Hazard pointers:** readers publish the nodes/roots they are using; writers defer freeing protected nodes.
- **RCU (Read-Copy-Update):** writers create a new version, publish the root, and wait for a grace period before reclaiming old versions.

These techniques are not needed in every application. They are particularly critical when using C/C++ or arenas/manual allocators where readers might access nodes after a writer swaps the root.

## 26. Memory Monitoring and Alerting

Useful metrics:

| Metric | What it tells you |
|---|---|
| Current tree node count | Current structure size |
| Retained root count | Number of snapshots held by registry |
| Unique reachable nodes | Distinct nodes across all roots |
| Shared node count | Nodes used by multiple roots |
| Nodes allocated per update | Allocation cost per operation |
| Oldest pinned snapshot age | Oldest snapshot still retained |
| Root retention duration | Average/high lifetime of a root |
| Heap live bytes | Live object memory per runtime |
| RSS | Physical memory occupied by the process |
| Reclamation backlog | Nodes waiting past grace periods or awaiting collector |

Alert when old roots persist unusually long, reachable nodes grow faster than current data size, or heap/RSS approaches budgets. Do not alert solely on root count: ten small roots can be cheaper than one large root with heavy payloads.

## 27. Cost Reduction Strategies

Ways to reduce memory while preserving semantics:

1. Retain only versions actually needed for querying.
2. Drop old roots once transactions, readers, or tasks finish.
3. Use sliding windows or checkpoints to cap in-RAM history.
4. Choose balanced structures so height h stays small, reducing new nodes per update.
5. Use compact node layouts or arenas when runtime and workload fit.
6. Avoid storing large mutable payloads directly inside nodes if referencing an immutable value store with a clear lifecycle is possible.
7. Batch multiple updates together when the structure supports it to avoid creating unnecessary intermediate roots.
8. Measure shared nodes and actual heap usage before optimizing.

Batch updates must be designed carefully: if users need every intermediate version for undo, those roots cannot be skipped merely to save memory.

## 28. Common Mistakes

| Mistake | Consequence | Proper approach |
|---|---|---|
| Thinking dropping a version ID frees nodes immediately | Misses references from readers/caches/other variables | Base reclamation on global reachability |
| Freeing nodes based on which version created them | Breaks nodes still shared by other roots | Reclaim only when no live references remain |
| Counting nodes per root and summing | Double-counts shared nodes | Use an identity set to count union of nodes |
| Equating reachable nodes with RSS | Mispredicts process memory | Measure both live heap/runtime and RSS |
| Keeping all snapshots indefinitely | History grows memory without bound | Set clear retention/pinning rules |
| Dropping a root while readers still use it | Use-after-free in manual memory | Use pins, reference counts, epochs, or RCU |
| Assuming path copying is always O(log n) | Skewed BST creates O(n) new nodes | Use balanced trees or state h explicitly |
| Rebuilding and freeing old tree immediately | Active readers/snapshots break | Wait for pins and grace periods |
| Treating persistent as durable | History lost on process crash | Add checkpoints/logs or durable storage |
| Estimating bytes by node count times an arbitrary constant | Ignores payloads/allocators/metadata | Use profilers and actual layouts |
| Holding pins without timeouts | Old snapshots keep many nodes alive | Add timeouts, owners, and metrics for pins |
| Batching updates and dropping needed intermediate roots | Loses step-by-step undo capability | Define history semantics before batching |

## 29. Practice Exercises

**Exercise 1 — Reachability.** Two roots point to the same subtree. When the first root is dropped, can the subtree be reclaimed immediately?

**Hint:** No, the second root still holds a reference path.

**Exercise 2 — Root registry.** Does deleting a version ID from a registry guarantee no reader is using that snapshot?

**Hint:** No; a reader may hold its own reference.

**Exercise 3 — Reference counting.** When a node's count hits 0, what can happen to its children?

**Hint:** The reference from the parent node is dropped; children only decrement counts and are reclaimed if no other references remain.

**Exercise 4 — Tracing GC.** Where does the collector begin marking?

**Hint:** From roots the runtime considers live, then following references.

**Exercise 5 — Cost.** A balanced tree has height O(log n). How many new nodes in big-O does a path-copying insert create?

**Hint:** O(log n).

**Exercise 6 — Retaining all versions.** After v updates, each creating O(h) nodes, what is the bound on total new nodes?

**Hint:** O(sum h_i), plus initial nodes.

**Exercise 7 — Sliding window.** If retaining only the K most recent roots, extra historical nodes can be bounded by what order?

**Hint:** O(Kh) in the model where each update creates O(h) nodes, plus the current tree.

**Exercise 8 — Pinning.** Why can a reader holding an old snapshot increase memory?

**Hint:** The old root keeps nodes referenced solely by that version alive.

**Exercise 9 — RSS.** Why can live node count drop while RSS does not drop immediately?

**Hint:** The runtime allocator may keep freed memory regions for reuse.

**Exercise 10 — Compaction.** Why can rebuilding cause a memory spike?

**Hint:** The new tree is built while the old tree is still held by snapshots/readers.

**Exercise 11 — Concurrency.** When using manual memory, which technique defers reclamation until readers leave an epoch?

**Hint:** Epoch-based reclamation or RCU grace periods.

**Exercise 12 — Measuring sharing.** Why is an identity set needed when counting nodes across multiple roots?

**Hint:** The same node reachable from multiple roots must be counted only once in the union.

## 30. Version Lifecycle Management Checklist

Before deploying a persistent tree in a system, verify:

1. **Root ownership:** where are strong references to each root held?
2. **Version ID:** are IDs unique and traceable?
3. **Retention:** is it current-only, sliding window, time-based, or checkpoint?
4. **Pinning:** who can pin a snapshot and when are pins released?
5. **Reader lifetime:** how long can a reader hold an old root?
6. **Reachability:** do caches or variables outside the registry retain roots?
7. **Node immutability:** are shared nodes truly never mutated?
8. **Memory model:** does the runtime use refcounting, tracing GC, or manual ownership?
9. **Reclamation:** does manual memory have epochs/hazards/RCU if needed?
10. **Cost model:** do new nodes per update follow O(h)?
11. **Height:** is the tree balanced so `h=O(log n)`?
12. **Sharing metrics:** are unique nodes and shared nodes measured?
13. **Heap metrics:** is live heap distinguished from RSS?
14. **Checkpoint:** are logs/replay needed for long history?
15. **Compaction:** is the old tree kept until all readers complete?
16. **Serialization:** independent snapshots or ID-based object graph?
17. **Quota:** is there a node/byte budget and eviction policy?
18. **Failure handling:** if building a new root fails, does the current root stay intact?

## 31. Summary

**The memory cost of a persistent data structure depends on the set of live roots and all nodes reachable from those roots.** Path copying creates only O(h) nodes per update, yet keeping every version can grow total new nodes by O(sum h_i). Retaining only the current root lets unreferenced old-path nodes be reclaimed; still-shared subtrees remain alive.

Reference counting and tracing garbage collection are two common ways to determine when a node is no longer in use. In manual memory and concurrent query environments, pins, epochs, hazard pointers, or RCU are needed to avoid freeing nodes while readers are accessing them. Root registries, retention policies, checkpoints, and compaction help control snapshot lifetimes.

Measure reachable node count, shared node count, live heap, and RSS separately. Many small roots do not necessarily cost much memory, whereas one reader holding a very old snapshot can extend the lifetime of many nodes. **Structural sharing reduces version-creation costs; managing roots and reference lifetimes determines how long memory is retained.**
