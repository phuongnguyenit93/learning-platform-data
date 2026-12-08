# Choosing Among Immutability, Copy-on-Write, and Direct Mutation

## 1. The Problem of Choosing How to Update Data

A data structure can be updated in several ways. For example, a service storing configuration can mutate the existing dictionary, create a new configuration without changing the old one, or share a configuration until the first party writes data.

Three common strategies are:

- **Direct mutation:** modify an existing object.
- **Immutability:** never modify a created object; update operations return a new value or version.
- **Copy-on-write (COW):** multiple copies share data initially; when one copy needs to write, it detaches the modified data region into its own copy.

No strategy is always best. The decision depends on read/write counts, data size, how many snapshots must be retained, degree of sharing, concurrency needs, and tolerance for allocation costs.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build a foundation through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/memory complexity to choose the right structure. This lesson in the **Immutability and Versions** chapter focuses on choosing among immutability, copy-on-write, and direct mutation.

After this lesson, you will be able to:

1. Distinguish the semantics and costs of all three update strategies.
2. Choose an update approach based on read/write ratios and retained version counts.
3. Explain copy granularity and write amplification.
4. Identify aliasing and mutable payloads in shared structures.
5. Implement examples of direct mutation, immutable updates, and COW.
6. Analyze impacts on concurrency, garbage collection, and latency.
7. Design tests verifying old snapshots are not altered.

## 2. Direct Mutation: Updating the Same Object

With direct mutation, multiple parts of a program can hold references to the same object. When one part mutates the object, everywhere viewing that object sees the new state.

~~~python
settings = {"theme": "light", "font_size": 14}
reader = settings

settings["theme"] = "dark"

assert reader["theme"] == "dark"
assert reader is settings
~~~

This is expected behavior if `settings` is shared state and every caller needs to see the current value. Yet it causes issues if `reader` was expected to hold an old snapshot.

### 2.1. Advantages

- Typically allocates fewer new objects.
- Single-slot updates can be O(1).
- Leverages contiguous memory and good cache locality.
- Fits large structures updated frequently when only one current state is needed.
- Naturally expresses algorithms designed in place.

### 2.2. Costs and Risks

- Other callers can observe unexpected changes.
- Hard to preserve consistent snapshots if multiple readers are accessing concurrently.
- Requires synchronization when multiple threads read and write concurrently.
- Aliasing bugs can cause one component to mutate another component's data.
- Difficult to implement Undo/Redo without prior logs or copies.

Direct mutation is a reasonable choice when ownership is clear, old states need not be kept, and synchronization costs are under control.

## 3. Immutability: Creating a New State

An immutable object does not change after creation. Update operations return a new object:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    theme: str
    font_size: int


version_0 = Settings("light", 14)
version_1 = Settings("dark", version_0.font_size)

assert version_0.theme == "light"
assert version_1.theme == "dark"
~~~

The old version remains intact. If an object comprises multiple immutable nodes, the new version can share unchanged nodes via structural sharing.

### 3.1. Advantages

- Old snapshots stay valid after updates.
- Multiple readers can read the same immutable data without locks protecting against node mutation.
- Easy Undo/Redo and creating experimental branches.
- Equality and caching can be simpler when values never change.
- Reduces aliasing bugs on the immutable objects themselves.

### 3.2. Costs and Risks

- Creating new objects can incur allocation overhead.
- Without structural sharing, updates may copy O(n) data.
- Persistent structures require designing suitable path copying, tries, or trees.
- Retaining many versions keeps old nodes alive.
- Outer immutability does not guarantee nested payloads are also immutable.

Immutability fits when snapshots, version history, multi-reader sharing, or clear state reasoning are needed.

## 4. Copy-on-Write: Sharing Until First Write

Copy-on-write defers copying. Two copies can initially reference the same buffer. When one copy prepares to write, it creates a private copy for the region needing modification and then performs the write.

~~~text
Before write:

  Copy A ----\
              +---- Shared buffer
  Copy B ----/

After B writes:

  Copy A -------- Original buffer

  Copy B -------- Copied and modified buffer
~~~

Semantics from the caller's perspective usually resemble a mutable object: the caller invokes write operations on its own copy. COW ensures other copies are not unexpectedly altered.

### 4.1. Steps of a Write

1. Check whether the data region is currently shared.
2. If unshared, write directly to the private region.
3. If shared, copy the data unit being written.
4. Switch the current handle to the new region.
5. Perform the write on the private region.

If a copy is never written to, copying costs are avoided completely.

### 4.2. COW Is Not Synonymous with Persistent Data Structures

COW typically keeps a mutable interface and copies on write. Persistent structures typically keep immutable nodes and return a new root per update. Both can share data, yet copy timing, copy units, and API semantics differ.

### 4.3. COW Is Not Automatically Cheap

If a single write forces copying an entire buffer of size n, the first write still costs O(n). COW benefits most when many copies are made yet few actually write, or when the copy unit is smaller than the entire structure.

## 5. Copy Granularity

COW efficiency depends on how much data must be copied on a write:

| Copy unit | Example | Consequence |
| --- | --- | --- |
| Entire object | Copying a list or byte buffer | Easy to understand yet first write can cost O(n) |
| Chunk/page | Copying one page in a memory-mapped file or storage engine | Copies only the written region |
| Node/path | Creating new nodes on a tree path | Close to path copying and persistent structures |
| Block in trie | Copying one branch of a persistent vector | Cost scales with trie height |

Small copy granularity reduces copied data volume, yet increases metadata, indirection, and ownership-management complexity.

### 5.1. Write Amplification

Write amplification is when the amount of data actually written/copied is larger than the logical data the application changed.

Example: modifying 1 byte in a 1 MB buffer yet COW must copy the entire 1 MB. The application changed 1 byte, while the system moved 1 MB of data before writing.

### 5.2. Read Amplification

A multi-layered shared structure may require traversing multiple pointers or indirection layers on reads. COW/persistent structures save copies yet can slow down access due to cache misses or memory fragmentation.

## 6. Comparison Table of the Three Strategies

| Criterion | Direct mutation | Immutable/persistent | Copy-on-write |
| --- | --- | --- | --- |
| How update works | Mutates current object | Returns new version | Copies shared region on write |
| Old version | Altered if same object | Preserved | Preserved after fork |
| Read cost | Usually low | Usually low, may add indirection | Usually low before/after split |
| Write cost | Usually low | Creates new nodes or copies path | May copy buffer/page before write |
| Memory when read-only | One data copy | Shares unchanged nodes | Copies share buffer |
| Multiple snapshots | Needs manual copy/log | Supported naturally | Supported via detach mechanism |
| Concurrency | Needs read/write sync | Readers share immutable nodes easily | Needs sync on detach and write |
| Best suited for | Single current state, write-heavy | Many snapshots, many readers | Many forks, few writers |

### 6.1. Short Example

~~~python
# Direct mutation: the same list is changed.
current = [1, 2, 3]
alias = current
current[0] = 9
assert alias == [9, 2, 3]

# Copy-on-update immutability: creates a new value.
old_value = (1, 2, 3)
new_value = (9,) + old_value[1:]
assert old_value == (1, 2, 3)
assert new_value == (9, 2, 3)

# COW: fork creates a separate handle; write detaches buffer when needed.
base = CowArray([1, 2, 3])
branch = base.fork()
branch.set(0, 9)
assert base.to_tuple() == (1, 2, 3)
assert branch.to_tuple() == (9, 2, 3)
~~~

## 7. Choosing Based on Workload

Do not start by asking "which approach is more modern?". Characterize the workload:

- How many reads per write?
- How many snapshots live simultaneously?
- How many copies actually get modified after forking?
- Does each write change a small portion or nearly everything?
- Are Undo/Redo or consistent snapshot reads needed?
- Can payloads be immutable?
- Do multiple threads/processes access concurrently?

### 7.1. Choose Direct Mutation

Prefer direct mutation when:

- Only one current state is needed.
- Writes are frequent and low latency is required.
- Ownership is clear, with no callers needing old snapshots.
- Write regions can be protected by locks or a single-writer design.
- The structure has good locality and in-place updates are simple.

Examples: counters in a single-threaded worker, reused buffers in a processing loop, or scratch arrays in an algorithm.

### 7.2. Choose Immutability

Prefer immutable/persistent when:

- Multiple versions or history branches must be kept.
- Multiple readers need stable snapshots.
- Updates usually change a single path or small portion of the structure.
- Safe data sharing across components is desired.
- Persistent trees, tries, vectors, or maps can be used.

Examples: UI state, edit history, versioned configurations, ASTs, or compiler state.

### 7.3. Choose Copy-on-Write

Prefer COW when:

- Creating many copies that are mostly read-only.
- Only a few copies end up being written.
- There is a clear mechanism to identify and split written regions.
- Copy granularity is small enough relative to total data.
- A mutable interface or compatibility with existing APIs is needed.

Examples: memory page snapshots, large buffers forked for multiple workers, or page trees in storage engines.

### 7.4. When Unsure

Start with the simplest approach meeting exact semantics, measure read/write ratios and memory, then optimize hot paths. Do not use COW if almost every copy is written immediately; do not use persistent structures if keeping versions is unnecessary; do not mutate directly if readers must see consistent snapshots.

## 8. Python Buffer COW Example

The example below illustrates COW at the whole-buffer level. Forked copies initially reference the same immutable tuple. On its first write, a copy converts the tuple into a private list. Subsequent writes on that copy mutate its private list without copying again.

~~~python
class CowArray:
    def __init__(self, values=()):
        self._buffer = tuple(values)

    @classmethod
    def _from_buffer(cls, buffer):
        instance = cls.__new__(cls)
        instance._buffer = buffer
        return instance

    def fork(self):
        # If buffer is currently mutable, freeze before sharing.
        if isinstance(self._buffer, list):
            self._buffer = tuple(self._buffer)
        return CowArray._from_buffer(self._buffer)

    def __len__(self):
        return len(self._buffer)

    def __getitem__(self, index):
        return self._buffer[index]

    def set(self, index, value):
        if isinstance(self._buffer, tuple):
            self._buffer = list(self._buffer)
        self._buffer[index] = value

    def to_tuple(self):
        return tuple(self._buffer)
~~~

### 8.1. Checking Sharing Before Writing

~~~python
original = CowArray([10, 20, 30])
copy_a = original.fork()
copy_b = original.fork()

assert original._buffer is copy_a._buffer
assert original._buffer is copy_b._buffer
~~~

All three wrappers reference the same immutable tuple. No buffer has needed copying yet.

### 8.2. Writing Detaches One Copy

~~~python
copy_a.set(1, 99)

assert copy_a.to_tuple() == (10, 99, 30)
assert original.to_tuple() == (10, 20, 30)
assert copy_b.to_tuple() == (10, 20, 30)
assert copy_a._buffer is not original._buffer
~~~

Only `copy_a` switches to a private list. `original` and `copy_b` continue using the original tuple.

### 8.3. Forking After a Copy Has Written

~~~python
copy_a.set(0, 7)
copy_c = copy_a.fork()

assert copy_a._buffer is copy_c._buffer

copy_c.set(2, 88)
assert copy_a.to_tuple() == (7, 99, 30)
assert copy_c.to_tuple() == (7, 99, 88)
~~~

When forking `copy_a`, the class freezes the current list into a tuple and shares that tuple. The next write on `copy_c` creates a private list.

### 8.4. Limitations of the Example

- This is whole-buffer COW, so the first write costs O(n).
- The example uses a tuple to ensure shared buffers are never modified.
- Tuples are only shallowly immutable: if inner elements are lists or dictionaries, payloads can still be mutated via aliases.
- This is a single-threaded illustration; there are no locks or atomic reference management for multiple threads.
- The API does not track owner counts. Python's garbage collector manages tuple lifetimes; each wrapper simply swaps its own reference upon detaching.
- `fork()` creates a new wrapper. Simply assigning `alias = original` still points both names to the same wrapper and sees the same changes; that is normal Python aliasing.

In real systems, COW usually requires reference count/ownership management, page/chunk granularity, and synchronized detach operations.

## 9. Immutable Updates and Persistent Path Copying

For a tree structure, immutability does not have to copy all data. Path copying creates new nodes along the path from the root to the modified location and leaves other branches intact.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TreeNode:
    key: int
    left: TreeNode | None = None
    right: TreeNode | None = None


def insert(node, key):
    if node is None:
        return TreeNode(key)
    if key == node.key:
        return node
    if key < node.key:
        new_left = insert(node.left, key)
        if new_left is node.left:
            return node
        return TreeNode(node.key, new_left, node.right)

    new_right = insert(node.right, key)
    if new_right is node.right:
        return node
    return TreeNode(node.key, node.left, new_right)
~~~

### 9.1. Complexity

For a tree of height h:

- Finding the insertion point: O(h).
- New nodes: O(h).
- Subtrees off the update path: O(1) reused references.
- If tree is balanced: `h = O(log n)`.
- If tree is skewed: `h = O(n)`.

This is structural sharing with immutable semantics. The COW buffer in the previous section copies the whole buffer on first write; path copying recreates only the path.

The examples using union types with `|` and dataclass `slots` require Python 3.10 or higher.

## 10. Aliasing and Deep Immutability

An immutable wrapper or tuple buffer does not automatically make nested payloads immutable.

~~~python
base = CowArray([{"tags": ["red"]}])
branch = base.fork()

branch[0]["tags"].append("large")

assert base[0]["tags"] == ["red", "large"]
assert branch[0]["tags"] == ["red", "large"]
~~~

Two distinct tuple buffers can still contain references to the same dictionary. Modifying the dictionary affects both versions.

### 10.1. How to Avoid This

- Store immutable payloads like `int`, `str`, `tuple`, and `frozenset` when appropriate.
- Convert mutable objects to immutable snapshots before placing them in shared structures.
- Use deep copy if independent object-graph copies are needed and costs permit.
- Define ownership: only one component may write payloads, others only read.
- Do not return internal mutable references if callers are not allowed to mutate them.

### 10.2. Choosing Copy Depth

Shallow copy only copies the outer container layer. Deep copy follows references and attempts to copy the object graph. Structural sharing is safe only if all shared objects are immutable or adhere to clear ownership rules.

Do not deep copy blindly: file handles, sockets, locks, generators, and external resources may be uncopyable or should not be copied.

## 11. Concurrency and Consistency

Update strategies affect how multiple threads/processes coordinate:

### 11.1. Direct Mutation

If multiple readers and writers access a mutable object concurrently, invariants must be protected by locks, actors/single-writer designs, or equivalent synchronization. Locking individual assignments separately may not suffice; multi-step operations must look atomic if readers must not see intermediate states.

### 11.2. Immutable/Persistent

Readers can read an immutable version concurrently without locks protecting against node mutation. Writers build a new root and publish it using an appropriate synchronization mechanism. Root publication, memory ordering, and reclaiming old nodes still require proper handling in native/concurrent environments.

### 11.3. Copy-on-Write

COW does not automatically make writes thread-safe. Two threads could both see a shared buffer and detach simultaneously, or concurrently write to a mutable copy. Refcounts, detaching, and publication must be protected with runtime-appropriate locks or atomic protocols.

### 11.4. Snapshots Are Not Transactions

An immutable snapshot ensures a reader sees a stable state. It does not automatically make multiple writes commit atomically, resolve writer conflicts, or replace transaction isolation.

## 12. Memory, Latency, and Version Count

Let n be data size, k be the number of live copies/snapshots, and h be update path height:

| Strategy | Typical write cost | Memory when keeping many copies |
| --- | --- | --- |
| Direct mutation | O(1) for single-slot update | O(n) for current state |
| Full immutable copy | O(n) for full container/structure | O(kn) |
| Persistent path copying | O(h) new nodes | O(n + kh) with k updates and shared initial tree |
| Whole-buffer COW | O(n) on first write of each fork | Near O(n) when read-only; grows with detached copies |
| Page/chunk COW | O(page size/chunk size) on first write to region | Depends on number of detached pages/chunks |

These formulas are simplified models. Payloads, metadata, allocators, alignment, fragmentation, and live version counts change actual memory footprints.

### 12.1. Read-Heavy Workload

If creating many snapshots that are mostly read, COW can save copies. Persistent immutable structures also fit because readers share nodes. Direct mutation only fits if all readers accept seeing the same changing state or maintain separate snapshots.

### 12.2. Write-Heavy Workload

If every forked copy is written immediately, COW ends up paying copy costs on almost every copy plus metadata. Direct mutation can be faster if snapshots are unnecessary. Persistent structures remain useful when history must be kept, though allocation and GC should be measured.

### 12.3. Small Updates on Large Structures

If each update changes only one branch, path copying or page/chunk COW can avoid full copying. Match the access structure: trees suit path copying; memory regions or files suit page/chunk COW.

### 12.4. Tail Latency

COW can cause sudden latency spikes on first writes due to buffer/page copying. Full copies can cause similar spikes on every snapshot. Persistent structures distribute allocations along paths yet can still create GC pressure. Measure p95/p99 latency, not just average throughput.

## 13. COW in Operating Systems and Storage

COW frequently appears in systems managing large data regions:

### 13.1. Process Fork

Some operating systems allow a child process to initially share memory pages with its parent process. Pages are marked to track writes. When one side writes, the kernel allocates a private page for that side and continues the operation.

The benefit is that forking a process does not require copying all of RAM immediately. If the child process only reads or exits quickly, many pages may never be copied at all.

### 13.2. Filesystem or Volume Snapshots

A storage engine can create snapshots by preserving old blocks. When a block is modified, the system writes the new block to a different location and updates metadata so old snapshots still reference old blocks.

This is block/page-level COW. Metadata and transaction logs must guarantee crash consistency; sharing blocks alone is insufficient for safe durable snapshots.

### 13.3. Persistent Trees in Storage Engines

A B-tree can use path copying: updating a key creates new nodes along the path from root to leaf. The old root preserves the prior snapshot; the new root points to new nodes and unchanged subtrees. This is node-level structural sharing.

Systems can combine page COW, persistent trees, and logs to balance performance, snapshots, and recoverability.

## 14. Immutability in UI and State Management

UIs often have multiple components reading one state. If one component directly mutates a shared object, other components may receive changes without notification or control mechanisms.

An immutable model:

~~~python
state_0 = {
    "user": {"name": "An", "role": "viewer"},
    "filters": ("active", "recent"),
}

state_1 = {
    **state_0,
    "user": {**state_0["user"], "role": "editor"},
}

assert state_0["user"]["role"] == "viewer"
assert state_1["user"]["role"] == "editor"
assert state_1["filters"] is state_0["filters"]
~~~

The example creates new dictionaries at the root and `user` branch while sharing the immutable `filters` tuple. This is manual two-level structural sharing.

In UI frameworks, object identity is often used to detect which branch changed. If an object is mutated in place while keeping its identity, reference comparison mechanisms may fail to notice the update.

## 15. Caching and Memoization

Immutable values fit caching well because keys/values never change once placed in the cache:

- Key hashes are stable.
- Computed results can be reused.
- Multiple readers do not need locks to guard immutable payloads.

With mutable objects, caches can become stale if objects are modified without the cache knowing. Version numbers, invalidation, or copies are needed to isolate data.

COW can help when many consumers read the same large payload yet only some consumers need to modify it. However, if consumers modify frequently, detach costs may exceed creating explicit copies upfront.

## 16. Testing the Semantics of Each Strategy

Tests must verify more than just final values. They must verify who is allowed to observe changes and which snapshots must stay intact.

### 16.1. Direct Mutation

~~~python
data = [1, 2]
alias = data
data.append(3)

assert alias == [1, 2, 3]
assert alias is data
~~~

This test confirms aliases see changes per mutable semantics.

### 16.2. Immutable Update

~~~python
old_state = (1, 2, 3)
new_state = (1, 9, 3)

assert old_state == (1, 2, 3)
assert new_state == (1, 9, 3)
assert old_state is not new_state
~~~

In real persistent structures, check both snapshot values and the identity of shared subtrees.

### 16.3. COW

~~~python
source = CowArray([4, 5, 6])
forked = source.fork()

assert source._buffer is forked._buffer

forked.set(1, 50)

assert source.to_tuple() == (4, 5, 6)
assert forked.to_tuple() == (4, 50, 6)
assert source._buffer is not forked._buffer
~~~

This test confirms data is shared before write and split after write.

### 16.4. Testing Nested Payloads

Put mutable payloads in buffers and verify that an outer tuple does not protect child objects. If semantics require deep snapshots, convert payloads to immutable or deep-copy before sharing.

### 16.5. Load Testing

Measure separately:

- Fork/clone time.
- First-write time.
- Subsequent write times.
- Bytes copied.
- Peak memory when retaining k snapshots.
- Snapshot reclamation time.
- p95/p99 latency with multiple concurrent readers.

## 17. Common Design Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Using direct mutation while callers assume snapshots | Callers see unintended data changes | Define ownership or create snapshots |
| Choosing immutable and copying everything on every update | Unnecessary O(n) allocations | Use structural sharing/path copying |
| Choosing COW when every copy writes immediately | Copies occur on nearly every fork | Consider direct mutation or explicit copy |
| Failing to specify copy granularity | Small writes copy huge buffers | Choose suitable pages/chunks/nodes |
| Assuming COW is automatically thread-safe | Races on detach/refcount/write | Use locks or atomic protocols |
| Outer buffer immutable while payload is mutable | Snapshots altered via aliases | Use deep immutability/ownership |
| Keeping all snapshots indefinitely | Memory grows continuously | Retention policies and reclamation |
| Measuring throughput while ignoring tail latency | Misses spikes on detach | Measure p95/p99 and first-write latency |
| Testing only the final value | Misses corrupted old snapshots | Retain and verify all versions |
| Treating persistence as durability | Data lost on process crash | Serialize/log to durable storage |
| Using COW for objects with external resources | Handles shared with wrong semantics | Design dedicated resource ownership |
| Comparing two objects solely by identity | Misses equal values across distinct objects | Choose equality or identity based on goal |

## 18. Decision Process

You can use the following sequence of questions:

~~~text
Need to keep old states?
       |
   +---+---+
   |       |
  No      Yes
   |       |
Direct mutation
           |
     Can structure be immutable?
           |
       +---+---+
       |       |
      Yes     No / need mutable API
       |       |
Persistent    Are most forks read-only?
sharing             |
                +---+---+
                |       |
               Yes     No
                |       |
               COW   Full copy or
                     redesign ownership
~~~

This is an initial filter, not a substitute for benchmarking. A system can combine strategies: immutable metadata, worker-private mutable buffers, page COW in storage, and persistent roots for snapshots.

## 19. Mini Project: Choosing a Strategy for a Multi-Version Configuration Store

**Context:** A service has a large configuration set. Hundreds of workers read configurations; on each release, only a few workers need to test small changes before rolling them out officially.

### 19.1. Requirements

- Running workers must keep reading stable snapshots.
- Experimental branches can be created from the same configuration.
- Small changes should avoid copying the whole configuration if safe sharing is possible.
- Read-only workers incur no large data copies.
- Shared payloads must have clear semantics.
- Old snapshots can be reclaimed once no workers use them.

### 19.2. Approach

Design an immutable metadata/config tree using path copying. Workers hold the snapshot root of their active version. For large byte-buffer payloads needing a mutable API, chunk-level COW can be used. Per-worker runtime counters can be mutated directly since they are not shared.

### 19.3. Invariants

- Published roots are never mutated.
- Each worker reads the snapshot of the root it holds.
- Configuration updates return a new root.
- COW chunks detach only before writing.
- Runtime counters belong privately to workers and are never confused with shared config data.
- Snapshots are reclaimed only when no workers hold references.

### 19.4. Completion Criteria

The project meets requirements when it explains the rationale for each strategy, defines granularity, tests old snapshots, measures first-write latency, and states the version reclamation policy.

## 20. Practice Exercises and Hints

### Exercise 1 — Direct Mutation

Two variables point to the same list. One variable appends an element. Does the other variable see the change?

**Hint:** Yes.

### Exercise 2 — Immutability

To keep an old tuple intact after an update, what should you do?

**Hint:** Create a new tuple instead of mutating the old tuple.

### Exercise 3 — Persistence

What does a persistent structure allow after an update?

**Hint:** Re-accessing old versions.

### Exercise 4 — COW

When does COW perform a copy?

**Hint:** When a shared copy prepares to write.

### Exercise 5 — Copy Granularity

A 1 MB buffer has one byte modified, yet the entire buffer is copied. What is this an example of?

**Hint:** Write amplification.

### Exercise 6 — Full Copy

Creating an independent snapshot of an n-element array typically costs how much?

**Hint:** O(n).

### Exercise 7 — Path Copying

Updating one key in a tree of height h creates how many new nodes?

**Hint:** O(h).

### Exercise 8 — COW and Persistent

What is a common semantic difference between COW and persistent structures?

**Hint:** COW usually retains a mutable API and detaches on write; persistent updates return a new version.

### Exercise 9 — Read-Heavy

Many snapshots are created yet few snapshots are written. Which strategy is worth considering?

**Hint:** COW or immutable sharing.

### Exercise 10 — Write-Heavy

Every forked copy is written immediately. What disadvantage can whole-buffer COW have?

**Hint:** Almost every copy ends up paying the copy cost.

### Exercise 11 — Shallow Copy

Why does a tuple containing a dictionary not create a deep snapshot?

**Hint:** The inner dictionary remains mutable and shared.

### Exercise 12 — Concurrency

Is COW automatically thread-safe?

**Hint:** No; detaching, refcounting, and writing require synchronization.

### Exercise 13 — Latency

Why should first-write latency be measured separately?

**Hint:** The first write can trigger a large copy.

### Exercise 14 — Ownership

When is direct mutation safe?

**Hint:** When ownership is clear and no reader/snapshot needs the old state.

### Exercise 15 — Snapshots

A reader needs to see stable data throughout an operation. Which strategy fits?

**Hint:** Immutable snapshots or COW snapshots with proper publication.

### Exercise 16 — GC

When can an old version's nodes be reclaimed?

**Hint:** When no root or reader references them anymore.

### Exercise 17 — Page-Level COW

Why can page-level COW be cheaper than whole-buffer COW when modifying only a small region?

**Hint:** Only the written page is copied.

### Exercise 18 — Direct Mutation and Undo

To support Undo when using direct mutation, what must be added?

**Hint:** Command logs, inverse operations, or prior snapshots.

### Exercise 19 — Testing

Beyond checking new values, what should be tested for persistent versions?

**Hint:** Old versions remain intact and unchanged subtrees are shared.

### Exercise 20 — Choosing a Strategy

A worker privately owns a scratch buffer, writes continuously, and needs no snapshots. Which approach should be chosen?

**Hint:** Direct mutation usually fits.

## 21. Checklist and Summary

Before choosing an update strategy, check:

1. **Semantics:** do old versions need to be retained?
2. **Ownership:** who is allowed to modify data?
3. **Read/write ratio:** is the workload read-heavy or write-heavy?
4. **Snapshots:** how many copies stay alive simultaneously?
5. **Copy granularity:** copy object, page, chunk, or path?
6. **Payload:** is nested data immutable?
7. **Aliasing:** are there unintended shared mutable references?
8. **Concurrency:** are detaching, publication, and writing synchronized?
9. **Allocation:** how many new nodes/buffers per update?
10. **Write amplification:** how much copying occurs relative to logical data changed?
11. **Read amplification:** does indirection hurt cache locality?
12. **Latency:** have first-write and p95/p99 been measured?
13. **History:** is there Undo/Redo or a retention policy?
14. **Reclamation:** when are old snapshots reclaimed?
15. **Durability:** is durable serialization/logging needed?
16. **Testing:** have old snapshots and alias semantics been verified?

### Key Points to Remember

- Direct mutation modifies the current object, usually cheaply, yet all aliases see changes.
- Immutability preserves old objects and creates new values; persistent structures can share unchanged nodes.
- Copy-on-write shares data until write, then detaches the written region.
- Whole-buffer COW can still copy O(n); copy granularity determines write amplification.
- Path copying on a tree of height h typically creates O(h) new nodes.
- COW is not automatically thread-safe and does not automatically ensure nested payloads are immutable.
- Many snapshots provide stable reads yet keep old nodes/pages alive longer.
- Full copy, persistent sharing, and COW can be combined within the same system.
- Choose based on semantics, workload, memory, latency, and ownership; measure before optimizing.

**Conclusion:** Direct mutation fits when there is only one current state and clear ownership. Immutability fits when retaining snapshots, creating history branches, or sharing data safely is needed; structural sharing avoids copying unchanged parts. Copy-on-write fits when many copies are primarily read and only some copies actually write, though first-write cost depends on the copy unit. A good choice relies on read/write ratios, version counts, copy granularity, payload immutability, concurrency, and measured latency.
