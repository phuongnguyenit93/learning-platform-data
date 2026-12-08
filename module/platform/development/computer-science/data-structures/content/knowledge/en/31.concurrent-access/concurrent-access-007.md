# Immutable Snapshots and Copy-on-Write

When multiple threads or processes read a data structure concurrently, keeping a stable state throughout the read duration reduces contention and avoids half-old, half-new results. An **immutable snapshot** is a version of state kept unchanged after publication. Readers can continue using that snapshot while writers prepare a new version.

**Copy-on-write (COW)** is a technique that defers copying until a write operation occurs. Multiple versions initially reference shared data. When one party wants to modify a shared region, it makes a copy of that region and edits the copy; all other parties continue seeing the old data.

The two ideas are often combined: a snapshot holds an immutable root or set of pages, while COW copies only the parts actually changed. As a result, readers can query consistently without holding long locks over the entire structure, while writers pay the cost only for the data written. However, COW does not by itself guarantee atomic transactions, eliminate memory overhead, or resolve all conflicts among multiple writers.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to reason about invariants and evaluate time and space complexity to select suitable structures. Snapshots and COW apply those principles to concurrent access environments, where version publication timing and data lifecycles matter as much as the read/write operations themselves.

## 1. What Is an Immutable Snapshot?

A snapshot is the state of a data structure at a logical point in time. If the snapshot is kept immutable, every query started on that version continues to see the exact same contents, even if another thread creates a new version.

For example, an initial configuration map is:

~~~text
S0 = {
    host: "api-a",
    timeout: 10,
    retries: 2
}
~~~

Reader A grabs snapshot S0. While A is reading, a writer creates S1:

~~~text
S1 = {
    host: "api-b",
    timeout: 20,
    retries: 2
}
~~~

A continues seeing `host = "api-a"` and `timeout = 10`. Reader B, starting after S1 is published, sees `host = "api-b"` and `timeout = 20`. No reader ever sees an intermediate state where `host` changed without `timeout` changing.

### 1.1. Snapshot Invariants

A correct snapshot must satisfy these conditions:

1. After publication, data referenced by the snapshot is not modified in place.
2. The root or version identifier completely determines the readable state.
3. Every shared node, page, or block remains alive for as long as the snapshot is in use.
4. A new version is published only after its data and related metadata are ready.
5. Readers must not mix references from two versions if the application requires a consistent snapshot.

Holding a single root pointer is sufficient when all data reachable from the root is immutable and those references have safely managed lifecycles. If an immutable node points to a mutable object modified elsewhere, the snapshot can change indirectly.

### 1.2. A Snapshot Is Not Necessarily a Full Copy

A snapshot can be a full byte-for-byte copy, though this is often unnecessary. If S0 and S1 differ in only a small part, the two versions can share the unchanged regions. A new version root pointing to the new nodes and the shared old nodes is enough to represent the new state.

Therefore, distinguish between:

- **Logical snapshot:** the state observed by readers at a given point in time.
- **Physical copy:** the bytes or blocks actually duplicated to create the snapshot.

A new logical snapshot may only need to allocate a new root and a few nodes; it does not have to copy all data.

## 2. How Does Copy-on-Write Work?

Suppose two versions share references to a data region A:

~~~text
Snapshot S0 ----+
               |
               v
             [A]
               ^
               |
Snapshot S1 ----+
~~~

When S1 wants to modify A, the system creates A' and updates S1's reference:

~~~text
Snapshot S0 ------> [A]

Snapshot S1 ------> [A']
~~~

S0 continues using the old A. S1 uses the new A'. Copying happens only when writing to a shared region.

### 2.1. COW Rules

A COW write operation typically involves these steps:

1. Identify the region about to be modified.
2. Check whether that region is currently shared.
3. If the region has multiple owners, copy the region to a new location.
4. Update the writing version's reference to point to the copy.
5. Perform the modification on the copy.
6. Publish the new state after invariants are restored.

If the region has a single owner and no readers hold references to it, an implementation may modify it in place. Yet concluding that a region is no longer shared must be synchronized with snapshot acquisition and reference management; merely reading a reference count without a synchronization protocol is not enough.

### 2.2. Pseudocode Example with a Shared Buffer

~~~text
set(vector, index, value):
    if vector.buffer.reference_count > 1:
        new_buffer = copy(vector.buffer)
        release(vector.buffer)
        vector.buffer = new_buffer

    vector.buffer[index] = value
~~~

This is a conceptual example for a potentially shared buffer. If the buffer has `n` elements, the first write while shared may copy `O(n)` elements. Subsequent writes on the private copy may need no further copying.

To support immutable snapshots, once a new version is published, the buffer used by old readers must never be modified. A safer design usually treats published data as immutable; writers always allocate a new region or necessary copy before modifying.

## 3. COW Can Copy at Multiple Granularities

COW cost depends on the **copy unit**. Larger units simplify metadata, yet a small write can produce many new bytes.

| Copy level | Common unit | Example | Consequence |
|---|---|---|---|
| Field or object | One object or node | Persistent map, path-copying tree | Copies only the modified logical unit if the structure supports it |
| Structural branch | Path from root to node | Persistent tree, vector trie | Creates `O(height)` new nodes |
| Memory page | One OS page | `fork()` and private mappings | Writing one byte can copy an entire page |
| Storage block | One block or extent | Filesystem or volume snapshot | Writing a small region can allocate a new block |
| Entire buffer | Whole array or buffer | Shared refcounted array | First write can copy `O(n)` |

There is no universal page or block size across all platforms. Memory page sizes are dictated by the operating system and architecture; storage blocks depend on the filesystem, device, and format.

### 3.1. Node-Level COW in Data Structures

In a search tree, updating a key affects only the path from the root to the target node. A persistent structure can copy nodes along that path and share the remaining subtrees. If a balanced tree has `n` nodes, the number of new nodes is typically `O(log n)` per update, excluding rebalancing nodes.

This is structural sharing. It differs from copying an entire large object on every single change.

### 3.2. Page-Level COW in Memory

When a process spawns a child process via mechanisms like `fork()` on POSIX systems, the operating system can initially let both processes share physical pages. Writable pages are marked so that writes trigger a page fault. When either process writes to a shared page, the OS allocates a private page, copies the contents, and lets that process write to the copy.

Key point: a process may modify just one byte, yet the OS usually must copy the entire page. COW cuts upfront copying cost at process creation time, though the first write to each page incurs a fault and copy.

### 3.3. COW in File Mappings

With private file mappings on POSIX-style APIs, writes typically create a private copy of the page for the process and do not write changes back to the underlying file. Shared mappings have different semantics: changes are shared across appropriate mappings and may be flushed back to the file per system policy.

Private mappings and shared mappings must not be treated as equivalent write modes. Choose the right mode for the goal: private copies for temporary edits or updating shared file data.

## 4. Creating and Publishing Consistent Snapshots

A common pattern keeps a `current_root` reference pointing to the current version. Readers grab the root once at the start of a task; writers build a new root and publish it using an atomic operation or under a short lock.

~~~text
reader():
    snapshot = acquire_current_root()
    result = query(snapshot)
    release_snapshot(snapshot)
    return result

writer(operation):
    old_root = acquire_current_root()
    new_root = build_new_version(old_root, operation)
    publish_new_root(new_root)
    release_snapshot(old_root)
~~~

This pseudocode describes the logical sequence. `acquire`/`release` and `publish` must be implemented using synchronization and lifecycle management suited to the language, runtime, and number of writers.

### 4.1. Why Must Publication Happen Last?

Suppose a writer updates three related fields. Updating state currently being read in place lets a reader see the first field updated while the other two remain stale. If the writer builds a separate new version, updates all three fields, verifies invariants, and only then publishes the new root, readers see either the complete old version or the complete new version.

Necessary conditions:

- The new version's data is completely constructed before the new root becomes visible.
- Root publication uses appropriate memory synchronization so readers see prior writes.
- Readers retain snapshots long enough; old data is not reclaimed while still accessed.

In memory models with acquire/release semantics, a writer can publish the root pointer with store-release and readers acquire it with load-acquire. This is a common description, though actual APIs may be atomic shared pointers, read/write locks, or language-specific primitives.

### 4.2. Consistent Snapshots and Multi-Field Data

If a reader calls `acquire_current_root()` separately for each field, it could read `host` from S0 and `timeout` from S1. Acquire the root exactly once and execute all queries against that same root.

A structurally consistent snapshot also requires related components to be updated in the same version. If the structure references an external mutable table, that table can change while the snapshot is being read. When deep consistency is needed, bring auxiliary data into the same version or manage it with its own version and synchronization rules.

## 5. Multiple Readers and Single Writer

The single-writer, multiple-reader model generally fits immutable snapshots well:

- Readers acquire the current root and traverse without locking individual nodes.
- The writer allocates new nodes or pages in a private area.
- Upon completion, the writer publishes the new root.
- Readers using the old root finish normally; new readers use the new root.

For example, a configuration service handling thousands of read queries per second changes configuration only a few times per minute. Keeping immutable snapshots keeps the read path simple and avoids locking on every lookup.

### 5.1. Synchronization Costs Still Exist

Not locking individual nodes does not mean the system needs zero synchronization. It still needs:

- Synchronization when publishing a new root.
- Snapshot ownership and lifecycle management.
- Reference counter protection if reference counting is used.
- Handling multiple concurrent writers.
- Safe reclamation of unused nodes.

For read-heavy workloads, short synchronization overhead at publication is usually smaller than locking the whole structure per query. Still, measure on the actual workload.

## 6. Multiple Writers: Lost Updates and How to Handle Them

If two writers both start from S0:

~~~text
Writer A: S0 -> add key A -> SA
Writer B: S0 -> add key B -> SB
~~~

If B publishes SB after A by overwriting the current pointer, A's change can vanish. This is a **lost update**: both versions were validly built from the same old state, yet publication failed to combine them.

### 6.1. Serializing Writers with a Mutex

The simplest approach is locking the update-and-publish path:

~~~text
writer(operation):
    lock(writer_mutex)
    old_root = current_root
    new_root = persistent_apply(old_root, operation)
    current_root = new_root
    unlock(writer_mutex)
~~~

Readers can still use immutable snapshots; only writers queue up. This approach is easy to reason about and suits low write rates.

### 6.2. Compare-and-Swap and Retry

Another design builds a version from the observed root and uses compare-and-swap (CAS) to swap the root if it is still the old root:

~~~text
repeat:
    old_root = atomic_load(current_root)
    new_root = persistent_apply(old_root, operation)
until compare_exchange(current_root, old_root, new_root)
~~~

If CAS fails, someone else published a new version. The writer must rebuild the change on the new root or switch to a merge mechanism. This avoids long locks, though it can repeat work under high contention.

Do not place non-idempotent side effects inside `persistent_apply`, because CAS failure may re-run the function. Separate pure data construction from sending messages, external logging, or payment operations.

### 6.3. CAS Does Not Resolve Semantic Conflicts Automatically

CAS only guarantees the root pointer is replaced if the old value still holds. It does not decide how to combine two changes. If two writers edit the same key, the application must reject one update, serialize, check versions, or perform a merge according to business rules.

## 7. Snapshots and MVCC

**Multi-Version Concurrency Control (MVCC)** retains multiple data versions so read transactions can use a consistent snapshot while other transactions create new versions.

A simple conceptual model:

- Each read transaction has a start timestamp or version.
- Each record carries a creation version and possibly an expiration version.
- Queries pick the record version matching the transaction's snapshot.
- Write transactions create new versions and publish them upon commit.

Immutable snapshots provide a helpful foundation for MVCC, though MVCC often versions individual records or pages rather than copying an entire tree. COW is one technique used to avoid copying unmodified data.

### 7.1. Snapshot Isolation

Under snapshot isolation, a read transaction typically sees data as of its start time. This prevents a query from seeing partial committed changes alongside uncommitted ones.

However, snapshot isolation is not synonymous with serializability. Two transactions can read the same snapshot and write to different records, violating a global invariant (write skew). For example, two doctors both read that two doctors are on call, and each removes themselves from the on-call schedule; two writes on different records can both commit and leave nobody on call.

To protect cross-record invariants, use locks, broader conflict detection, storage-layer constraints, or a stronger isolation level. Holding a snapshot solves only read-view consistency, not all business dependencies.

### 7.2. Reclaiming Old Versions in MVCC

An old version can be reclaimed only when no active transaction needs to read it. Systems usually track active transactions or the oldest live snapshot. Long-running read transactions can keep many old versions alive, increasing storage usage and vacuum/cleanup overhead.

## 8. Memory and Write Costs

COW saves resources when only a small fraction of data changes. It can be expensive if most data is written or the copy unit is too large.

Let:

- `N` be the total data size.
- `G` be the COW unit size.
- `k` be the number of distinct units written since the snapshot.

In a simple model, newly copied data from COW is approximately:

~~~text
copied_bytes ≈ min(N, k × G)
~~~

This estimate ignores metadata, alignment, duplicate copies across multiple versions, and units copied repeatedly over a lifecycle. It shows that even a small write can incur a large cost if `G` is large.

### 8.1. Comparison with Full Copying

| Strategy | Snapshot creation cost | Write cost | Memory when few changes occur |
|---|---:|---:|---:|
| Full copy | `O(N)` | Modify private copy | High upfront |
| Block/page COW | Typically low initially | Copy written block/page | Typically low |
| Path copying on trees | Allocate small root and metadata | Copy modified path | Proportional to nodes on path |
| Locked mutable updates | Low | Modify in place and sync | Low, though readers may wait |

If nearly every page is written after a snapshot, COW may end up copying nearly all data while also paying fault, metadata, or allocation overhead. In that case, making a full copy upfront can be more predictable.

### 8.2. Write Amplification

Write amplification occurs when the amount of data actually copied or written exceeds the bytes requested by the application. For example, modifying 8 bytes with 4 KiB page-level COW copies at least a 4 KiB page. If a COW filesystem uses larger blocks, physical writes increase further.

Other sources of amplification:

- A tree update creates copies for every node along the path from the root.
- Reference metadata and indices must be updated.
- Rewriting a compressed block may require decompressing and recompressing the whole block.
- Multiple coexisting snapshots cause the same region to be copied separately for different branches.

### 8.3. First-Write Latency

The first write to a shared region can be slow due to allocation, copying, page faults, or metadata updates. Subsequent writes to a private region can be faster. Benchmarks measuring only averages can hide tail latency; measure p50, p95, and p99, and separate first-write from steady-state behavior.

## 9. Page-Level COW: Example with fork

Suppose a parent process has three pages:

~~~text
Parent:
P0  P1  P2
~~~

After `fork`, the operating system can let parent and child reference the same physical pages, marking writable pages for COW:

~~~text
Parent ----+----> P0
           +----> P1
           +----> P2

Child -----+----> P0
           +----> P1
           +----> P2
~~~

If the child writes to P1, the OS creates P1':

~~~text
Parent ---------> P0, P1, P2

Child ----------> P0, P1', P2
~~~

P0 and P2 remain shared. The parent still sees the old P1; the child sees P1'. If the parent later writes to P2, P2 can likewise split into two pages.

### 9.1. COW Is Not a Full Application Transactional Snapshot

`fork` creates a memory view according to OS rules at the time of the fork, but does not automatically ensure every business structure is in a transactionally consistent state. If other threads are updating multiple related fields during `fork`, the memory snapshot can reflect an application-level intermediate state.

If a consistent snapshot is needed, the application must pause or synchronize writers, use appropriate locks, or create the snapshot from a published immutable version root. OS-level COW handles page sharing and copy-on-write; it does not replace application synchronization protocols.

## 10. COW in Data Structures: Example with a Persistent Tree

Suppose a balanced tree has root R and needs to replace key 42. The search path passes through R, A, C, and reaches the target node. A new version can create R', A', C', and the modified node; subtrees not on the path remain shared.

~~~text
S0: R
    |
    A
    |
    C
    |
  target

S1: R'       // new node
    |
    A'       // new node
    |
    C'       // new node
    |
  target'    // new node

Unchanged subtrees are shared by S0 and S1.
~~~

If tree height is `h`, a path-copying update creates `O(h)` new nodes. In a balanced tree, `h = O(log n)`. The new snapshot only stores root R'; the old snapshot keeps R.

The difference from page-level COW is that the copy unit is chosen by logical structure. A tree may copy several small nodes even if they sit on the same physical page; page COW may copy an entire page even if only one small node changed.

## 11. Nested Mutable Values and Aliasing

A common bug is making only the outer layer immutable. For example:

~~~text
S0 = ImmutableMap({
    "user": mutable_user_object
})

S1 = S0
~~~

S0 and S1 both point to the same mutable `user` object. If code elsewhere mutates `user.name`, both snapshots observe the new name. The outer map did not change, yet the contents readers see have changed.

Remedies:

- Use deeply immutable values for nested objects.
- Copy nested objects when creating a new version.
- Manage nested objects with their own versions and reference the right version.
- Allow modifications only through APIs that produce a new version, without exposing mutable references.

Deep copying the entire object graph is not always needed. If a nested object is truly immutable, it can be shared safely. If it is mutable yet outside the logical snapshot, separate it from snapshot state and define its own consistency rules.

## 12. Snapshot Lifecycle and Memory Reclamation

Old snapshots may still be in use by readers after a new version is published. Therefore, old nodes cannot be freed immediately upon publication.

Common management techniques:

- **Reference counting:** each version or node tracks reference count; when the count hits 0, data can be reclaimed. Concurrent increments/decrements across multiple threads must be handled safely.
- **Garbage collection:** a collector traces live roots and reclaims unreachable nodes.
- **Epoch-based reclamation:** readers register an epoch; nodes are reclaimed only after all readers that could hold them have exited the old epoch.
- **Hazard pointers:** readers publish pointers currently in use so writers know which nodes cannot yet be reclaimed.
- **RCU (Read-Copy-Update):** writers create copies and publish new pointers; reclamation of old data waits for a grace period ensuring old readers have finished.

### 12.1. Risk of Incrementing a Reference Count After Reading a Pointer

An unsafe pattern:

1. A reader loads a pointer to snapshot S0.
2. A writer publishes S1 and decrements S0's reference count to 0, freeing S0.
3. The new reader increments the reference count on the already-freed old pointer.

Merely using an atomic reference count does not eliminate this race. Acquiring the reference must be protected by a lock, safe atomic shared-ownership rules, hazard pointers, epochs, or an equivalent mechanism.

### 12.2. Long-Lived Snapshots Retain Large Amounts of Data

A long-running read query can pin an old snapshot while the system keeps writing many new versions. Nodes or pages used only by the old version cannot be reclaimed. With many long-lived snapshots, memory grows even though the application is only reading.

Systems must monitor snapshot age, live version counts, retained data volume, and policies limiting overly long read transactions.

## 13. Snapshot, COW, and Locks: Comparison

| Criterion | Immutable snapshot + COW | Read/write lock | Full copy |
|---|---|---|---|
| Read path | Can be lock-free per node once snapshot is acquired | Must acquire read lock | Reads private copy |
| Write path | Copy modified region then publish | Modify in place under write lock | Modify private copy |
| Read latency | Usually stable once snapshot is acquired | May wait for writers | Stable |
| Memory | Grows with copied regions and live snapshots | Usually low | High, proportional to each copy's size |
| Write contention | Needs serialization, CAS, or merge | Writers queue on lock | Can build private copy then resolve at commit |
| Implementation complexity | Higher due to ownership and reclamation | Usually easier to understand | Simple but memory-heavy |
| Best suited for | Read-heavy, write-rare, or localized updates | Write-heavy, mutable structures, short critical sections | Small data or few snapshots |

No option is optimal for every workload. Read/write locks can outperform when structures are small and updates are frequent. Snapshot + COW shines when reads dominate, readers need a stable state, and changed regions are small. Full copying can fit small, simple data with few snapshots.

## 14. Common Mistakes

### Modifying Data Referenced by a Snapshot

If a writer modifies a shared node or page before splitting off a copy, readers can see data change mid-read. Check ownership and detach regions before writing.

### Publishing the Root Before Updates Complete

Readers can observe incomplete structures or mismatched metadata. Build the new version privately, verify invariants, and only then publish.

### Assuming COW Is Free at Snapshot Creation

Snapshots can be cheap initially, but the cost shifts to the first write on each shared region. If many pages are written, copy and page-fault costs can be substantial.

### Choosing Too Large a COW Unit

Editing one small field while copying an entire large array or block causes write amplification. Pick granularity matching update and query patterns.

### Using Reference Counts Without Synchronizing Acquisition

Readers can increment counters after a node has already been reclaimed. Protect reference acquisition and reclamation with a complete protocol.

### Assuming CAS Resolves All Conflicts

CAS controls only swapping the root. It does not merge two updates based on the same old version and does not protect multi-record business invariants.

### Confusing Snapshot Isolation with Serializability

A transaction can read a consistent snapshot and still participate in write skew. If invariants span multiple records, stronger constraints or conflict controls are required.

### Forgetting Nested Mutable Data

An immutable node or container can still point to mutable objects. Define snapshot depth and manage aliasing.

### Reclaiming Old Data Too Early or Too Late

Early reclamation causes use-after-free; late reclamation causes unnecessary memory retention. Choose reference counting, GC, epochs, hazard pointers, or RCU based on the access model.

## 15. Snapshot and COW Design Process

1. **Identify state to snapshot:** which fields, nodes, pages, or blocks belong to the same logical version?
2. **Choose granularity:** object, node, page, block, or whole buffer; balance metadata against write amplification.
3. **Define invariants:** which data is immutable after publication, and which nested data is permitted to be mutable?
4. **Choose versioning method:** full copy, path copying, refcount COW, or OS-level COW.
5. **Design snapshot acquisition:** readers grab the root once and retain ownership throughout the query.
6. **Design publication:** finish building the new version and publish using a suitable lock or atomic operation.
7. **Handle multiple writers:** mutex, CAS/retry, version checks, or semantic merges.
8. **Manage lifecycles:** protect active snapshots and reclaim nodes/pages once no readers remain.
9. **Measure costs:** bytes copied, page faults, first-write time, live snapshot count, read and write latencies.
10. **Verify consistency:** confirm readers see only complete versions and all invariants hold after publication.

## 16. Takeaways

Immutable snapshots hold a stable state so readers can continue querying while writers construct new versions. Copy-on-write defers copying until the first write to a shared region. COW can operate at the object, node, tree branch, memory page, storage block, or whole-buffer level; granularity dictates cost and write amplification.

To implement safely, finish constructing the new version before publishing, ensure readers acquire one consistent root, handle multiple writers with locks or retryable CAS, and reclaim old data only when no readers remain. Snapshot isolation does not automatically guarantee serializability; neither does COW automatically resolve business conflicts. The right choice depends on the read/write ratio, modified region size, concurrent snapshot count, and acceptable memory budget.
