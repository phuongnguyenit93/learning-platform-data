# Distinguishing Versioning from Durable Persistence to Storage

In data structures, **versioning** usually means that after an update, we can still access both the old state and the new state. A persistent data structure achieves this by creating a new version, typically using immutability and structural sharing to reuse unchanged parts. **Durable persistence to storage** is the guarantee that data has been written through buffering layers and can be recovered after a process stops, an OS crashes, or power fails, according to the storage system's guarantees. The two concepts are related yet do not substitute for each other: retaining multiple versions in RAM does not mean those versions have been durably written to SSD or disk.

This lesson belongs to the **Immutability and Versions** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while analyzing invariants, operations, and time/memory complexity. This lesson clarifies the two meanings often grouped under "persistence": the ability to keep logical versions of a data structure and the durability of data on storage devices. We will move from immutable values, structural sharing, and MVCC to buffers, flush, fsync, atomic replace, write-ahead logs, and crash recovery, accompanied by Python examples showing the boundary between the two layers.

## 1. Two Different Questions: Do Old Versions Remain, and Does Data Survive a Crash?

Consider a document editing application. A user changes content from version V1 to V2.

There are two questions:

1. **Versioning:** After creating V2, can the application reopen V1? Can a new branch be created from V1?
2. **Durability:** If the application reports V2 is saved and the machine loses power immediately afterward, does V2 still exist after reboot?

The first question belongs to data design and version management. The second question belongs to storage systems, write ordering, buffering, and recovery mechanisms.

An application may keep V1 and V2 in RAM cleanly yet lose both when the process terminates. Conversely, an application may durably overwrite a single file on disk without retaining history to revert to V1.

| Capability | Versioning | Durable persistence to storage |
| --- | --- | --- |
| Keep old state after update | Yes | Not provided automatically |
| Read latest state | Yes | Yes if written and recovered properly |
| Branch from old version | Possible | Not provided automatically |
| Survive process crash | Only if version was stored somewhere still intact | Primary goal |
| Survive power loss | Not guaranteed by RAM alone | Depends on protocol and storage stack |
| Primary cost | Memory for version nodes/metadata | I/O, flush, logging, sync, and recovery |

## 2. "Persistent" Has Two Technical Meanings

In data structure theory, a **persistent data structure** is a structure whose previous versions remain accessible after updates. The word "persistent" here refers to the lifetime of logical versions.

In storage systems, **durability** is the property that acknowledged written data survives failures within the guaranteed scope. The word "durable" refers to data having passed through volatile buffer layers and being recorded according to an appropriate protocol.

Do not infer durability from the name "persistent data structure." An immutable tree can keep ten versions in RAM; without serializing and durably writing them, all ten versions can vanish when the process exits.

Likewise, do not infer versioning from durability. A file successfully fsynced may be durable, yet if the next save overwrites the old file, prior history is no longer accessible.

## 3. Immutability Is a Convenient Foundation for Versioning

An immutable object cannot be modified after creation. To update, we create a new object representing the post-update state.

Example with a stack:

- V0 is an empty stack.
- Pushing A creates V1.
- Pushing B onto V1 creates V2.
- Popping from V2 creates V3.

V0, V1, and V2 can still be read because operations never mutate old nodes. A reference variable may be switched to the new root, while prior version roots persist as long as references remain.

Immutability helps:
- Read a version without worrying about another thread mutating data underneath.
- Share nodes across multiple versions.
- Create consistent snapshots.
- Compare or revert to previous states.
- Reduce locking needs when nodes are truly read-only.

Immutability does not automatically make data durable. It only governs how logical state changes in memory.

## 4. Ephemeral vs. Persistent Data Structures

An **ephemeral** structure retains only the current state. Updates modify the structure in place or replace the old state, so previous versions are no longer directly accessible.

A **persistent** structure retains previous versions after updates. Instead of mutating nodes used by old versions, operations create new nodes and return a new root.

Example:

~~~text
Ephemeral:
V0 --update--> V1
V0 is overwritten, only V1 remains

Persistent:
V0 --update--> V1
 |              |
 +-- still read +-- new state
~~~

Persistent does not necessarily mean every version is stored forever. A version exists only while the system keeps its root or a reference path to its nodes. Garbage collectors or reference counting can reclaim nodes no longer used by any version.

## 5. Partial, Full, and Confluent Persistence

There are multiple levels of versioning capability:

- **Partial persistence:** every old version can be read, yet only the latest version can be updated.
- **Full persistence:** updates can start from any version, creating multiple history branches.
- **Confluent persistence:** in addition to branching, the structure supports combining two versions into a new version per defined rules.

Full persistence example:

~~~text
             V0
            /  \
         V1      V2
          |       |
         V3      V4
~~~

V3 is created from V1, while V4 is created from V2. Both branches share ancestor V0 yet hold separate changes.

Confluent persistence is harder because it must precisely define how to merge two states. Not every data structure has a natural merge operation; for a map, for instance, rules must specify conflicts when both branches modify the same key.

These terms describe how versions are accessed and updated, not whether data is written to a storage device.

## 6. Structural Sharing: Sharing Unchanged Parts

If every update copied the entire structure, a new version could cost O(n) time and memory. **Structural sharing** creates new nodes only along the affected path and reuses unchanged nodes.

Persistent linked list example:

~~~text
V1: A -> B -> C -> nil
V2: X -> A -> B -> C -> nil

V1 and V2 share nodes A, B, C.
V2 only needs to create new node X.
~~~

With a persistent binary search tree, when changing a key, we recreate nodes along the path from the root to the key's location. Subtrees on untraversed branches remain shared.

If a balanced tree has height O(log n), an update can create O(log n) new nodes instead of copying O(n) nodes. Exact costs depend on the structure, balancing algorithm, and number of nodes that must be rebuilt.

Structural sharing lowers versioning cost, yet it does not write new nodes to storage. To recover after a crash, changes along with root/version metadata must be serialized or logged under a durable protocol.

## 7. Python Example: Persistent Stack

Stack nodes are declared frozen. Pushing creates a new node pointing to the old head; popping returns the value and new stack without mutating the old stack.

~~~python
from dataclasses import dataclass
from typing import Generic, Optional, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Node(Generic[T]):
    value: T
    next: Optional["Node[T]"] = None


@dataclass(frozen=True)
class PersistentStack(Generic[T]):
    head: Optional[Node[T]] = None

    def push(self, value: T) -> "PersistentStack[T]":
        return PersistentStack(Node(value, self.head))

    def pop(self):
        if self.head is None:
            raise IndexError("pop from empty stack")
        return self.head.value, PersistentStack(self.head.next)

    def is_empty(self) -> bool:
        return self.head is None


v0 = PersistentStack[int]()
v1 = v0.push(10)
v2 = v1.push(20)
value, v3 = v2.pop()

assert value == 20
assert v0.is_empty()
assert v1.head.value == 10
assert v2.head.value == 20
assert v3.head.value == 10
~~~

V1 and V2 share the tail containing node 10. Popping creates a new root pointing to node 10; V2 still keeps node 20 at the head. This is in-memory versioning; no operation writes V0–V3 to a file yet.

## 8. Persistent Trees and Path-Based Updates

In an immutable search tree, inserting a key only needs to recreate nodes along the search path. Unchanged subtrees are shared.

~~~text
Before inserting 7:

          10
         /  \
        5    15
       / \
      2   8

After inserting 7:

          10                 10'
         /  \               /   \
        5    15             5'    15
       / \                 / \
      2   8               2   8'
                         /
                        7

Nodes on the search path are newly created.
Branch 15 is unchanged and thus shared.
~~~

In a balanced tree, height is typically O(log n), so path copying creates O(log n) nodes per update. If a tree is unbalanced and has height O(n), an update can create O(n) nodes.

Persistent tree structures commonly use roots as version identifiers. Keeping an old root preserves the ability to access the old state.

## 9. Version Roots, Snapshots, and Version Lifecycles

A version is usually represented by a root pointer or an ID pointing to a root:

~~~text
versions:
  v100 -> root_A
  v101 -> root_B
  v102 -> root_C

root_B and root_C can share many nodes.
~~~

Version metadata can include:
- Version ID or sequence number.
- Parent version.
- Root pointer or root object.
- Creation timestamp.
- Creator or transaction that created the version.
- Change description.
- Whether committed or merely a temporary version.

When deleting a version's metadata, nodes are reclaimed only if no other root references them. Reference counting or tracing garbage collection can handle this in memory.

A snapshot in RAM is a logical point in time. For a snapshot to survive crashes, its contents and metadata must be written to storage in an order guaranteeing consistency.

## 10. MVCC: Multiple Versions in Databases

**Multi-Version Concurrency Control (MVCC)** lets multiple transactions read data versions matching their snapshots while other transactions update data.

A record can have multiple versions:

~~~text
key = account:7

v1: balance = 100, visible from timestamp 10
v2: balance = 130, visible from timestamp 25
v3: balance = 90,  visible from timestamp 40
~~~

A transaction with snapshot timestamp 30 can read v2, whereas a transaction starting after timestamp 40 reads v3. Updates create new versions or new metadata, while old versions are retained for unfinished readers.

MVCC solves isolation and snapshot reads; it does not by itself guarantee that new versions have been durably written. Databases still need write-ahead logs, commit protocols, and durability configurations to recover acknowledged transactions.

A database may hold many logical versions in its buffer pool or page cache. If power fails before log/commit records are durably written, the transaction is not guaranteed durable even if readers previously observed the data in memory.

## 11. RAM, Page Cache, and Storage Devices

Calling a file write function does not necessarily send data straight down to the storage device. The path typically has multiple layers:

~~~text
Application
   |
   v
Library/runtime buffer
   |
   v
System call / kernel
   |
   v
OS page cache
   |
   v
Driver / controller / device
   |
   v
SSD or HDD
~~~

Each layer can buffer data temporarily. A successful `write` call usually only confirms that data was accepted by some layer, not necessarily that it rests on stable media.

On a process crash, process-private buffers can be lost. On a kernel crash or power loss, data residing only in the page cache can be lost. To achieve durability, an application or database must use synchronization protocols suited to the OS, filesystem, controller, and device.

## 12. `write`, `flush`, `fsync`, and `close` Do Not Mean the Same Thing

Common operations:

- **write:** asks the OS to accept data; data may remain in caches.
- **library flush:** pushes runtime buffers down to the kernel; does not mean durably written to device.
- **fsync:** asks the OS to synchronize file data and necessary metadata to storage per the platform's contract.
- **fdatasync:** on supported systems, prioritizes synchronizing file data and metadata required to read it back.
- **close:** closes the file descriptor; should not be treated merely as a durability guarantee.

Even when `fsync` returns success, the final guarantee still depends on the filesystem, mount options, device, controller, and whether hardware properly obeys flush commands. Some devices have write caches requiring backup power or flush-compliant firmware to protect data.

Therefore, consult platform and storage stack documentation if the application requires strict power-loss guarantees. Never use "called `write`" or "closed the file" as proof that data is durable.

## 13. Atomicity Differs from Durability

These two concepts are often conflated:

- **Atomicity:** an operation is observed as occurring wholly or not at all; avoids half-written states.
- **Durability:** after an operation is acknowledged as committed, the result survives failures within guaranteed bounds.

A file can be atomically replaced yet the rename was not synced to the directory, so the new filename is not guaranteed to survive power loss on every filesystem. Conversely, durably writing parts piecemeal does not make a multi-file update atomic.

In databases:
- ACID Atomicity ensures transactions leave no half-applied effects.
- ACID Durability ensures committed transactions recover after crashes per the configured commitment.

A protocol needs both for consistent, durable updates.

## 14. Safe File Writing via Temporary Files and Atomic Replace

A common pattern for replacing a configuration or snapshot file is:

1. Create a temporary file on the same filesystem as the target file.
2. Write the full content to the temporary file.
3. Flush Python's buffer.
4. Call `fsync` on the temporary file.
5. Close the file.
6. Use atomic replace/rename to swap the temporary file into the target file.
7. On POSIX, `fsync` the parent directory to synchronize the directory entry change if rename survival after crash is needed.

~~~python
import os
import tempfile
from pathlib import Path


def durable_replace(path: str, content: bytes) -> None:
    target = Path(path)
    parent = target.parent
    temp_name = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=parent,
            prefix=target.name + ".",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_name = temp_file.name
            temp_file.write(content)
            temp_file.flush()
            os.fsync(temp_file.fileno())

        # Same filesystem allows replace/rename to be atomic per platform.
        os.replace(temp_name, target)
        temp_name = None

        # POSIX: sync directory entry after rename.
        # On Windows, opening/fsyncing a directory differs and is not portable.
        if os.name == "posix":
            directory_fd = os.open(parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)

    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass
~~~

This is an illustrative pattern, not a portable API guaranteeing identical behavior across all OSes and filesystems. Atomic replace typically requires the temporary file to be on the same filesystem; permissions, metadata, symlinks, antivirus software, and rename semantics can vary across platforms. Applications must clarify crash-consistency targets and verify behavior in their deployment environment.

## 15. Write-Ahead Log: Logging Before Acknowledging a Transaction

Databases commonly use **Write-Ahead Logging (WAL)** to decouple commit time from the time final data pages are written.

A general sequence:

~~~text
1. Create log record describing change
2. Append log record to WAL
3. Write commit record
4. Flush and fsync WAL per durability policy
5. Acknowledge commit to client
6. Write data pages to official locations later
7. Checkpoint to shorten recovery
~~~

The write-ahead rule requires that the log describing a change be durably written before the corresponding data page is written to its official location. If a crash occurs after the commit log is durable while data pages are not yet written, the database can replay the log to reconstruct state.

If a database acknowledges commit before the commit record is durable, power loss can cause an acknowledged transaction to vanish. Some databases allow asynchronous commits to lower latency; in that case, durability guarantees are weaker and the configuration must be understood clearly.

Group commit allows batching multiple transactions into a single `fsync`, reducing sync operations while still ensuring each transaction's commit record is durable before acknowledgment under synchronous commit policies.

## 16. Snapshots, Checkpoints, and Crash Recovery

A database or versioning system can combine snapshots with logs:

- Snapshots record state at a point in time.
- WAL stores changes after the snapshot point.
- Checkpoints confirm data pages have been written up to a given log position.
- Recovery loads durable snapshots/pages and replays necessary log records.

~~~text
Snapshot S100
    |
    +-- WAL: T101 -- T102 -- T103 -- T104
                         |
                         +-- crash
                              |
                              v
                  Load S100, replay durable log
                  up to committed transactions
~~~

For correct recovery, the snapshot must match the log position it claims. If snapshot metadata claims it already includes T103 while the actual snapshot lacks that data, or log T103 was deleted prematurely, recovery can lose data.

Systems usually write the snapshot to a temp file, sync the file, atomically replace, sync the directory, and only afterward update checkpoint metadata and prune old logs under a safe protocol.

## 17. Combining Persistent Data Structures with Durable Storage

An application can use a persistent tree in RAM to create versions quickly, then persist versions to storage:

~~~text
Persistent tree in RAM
    |
    +-- root V10
    +-- root V11 (shares nodes with V10)
    +-- root V12 (shares nodes with V11)
             |
             v
Serialize snapshot or append version log
             |
             v
Flush / fsync / commit protocol
             |
             v
Durable storage
~~~

We must decide when a version is considered:

- **Created:** the new root has been built in memory.
- **Published:** readers in the process can observe the new root.
- **Committed:** the transaction protocol has accepted the version.
- **Durable:** data needed to recover the version has been durably written per commitment.

These milestones may coincide in a simple design, yet should never be assumed identical by default. For example, an application might publish a new root to readers before `fsync`; if it crashes before `fsync`, readers saw the version yet it is not guaranteed recoverable.

Designs requiring strict durability typically write durable logs or snapshots before returning "saved successfully" to the caller.

## 18. Guarantee Distinction Table

| Mechanism | Keeps old logical versions | Shares nodes | Survives process crash | Survives power loss |
| --- | --- | --- | --- | --- |
| Mutable object | Not automatically | Not applicable | No if only in RAM | No |
| Immutable object | Value unchanged, yet references must be kept | Possible | No if only in RAM | No |
| Persistent data structure | Yes while root kept | Usually yes | Not automatically | Not automatically |
| In-RAM snapshot | Yes within process | Possible | Not automatically | No |
| File write without fsync | Not necessarily versioned | Not applicable | Usually across process crash if kernel alive, depending on buffers | Not guaranteed |
| Properly synced file snapshot | Only saved snapshots | Not applicable | Yes per storage semantics | Yes within storage guarantee scope |
| Synchronous database transaction commit | Depends on whether database keeps version history | Not required | Yes | Yes per durability contract |
| WAL + checkpoint | Can recover committed state | Not required | Yes | Yes per protocol and storage contract |

No single row replaces all others. Persistent data structures solve in-memory version management; WAL, fsync, and snapshots solve recoverability.

## 19. Common Mistakes and How to Test

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Thinking persistent data structure means durable data | All versions lost when process/machine stops | Serialize and use storage durability protocols |
| Thinking immutable objects stay stored forever | Nodes without roots can be GC'd | Manage root/version retention |
| Calling `write` then reporting durably saved | Data may still sit in page cache | Flush and fsync per platform contract |
| Treating Python's `flush` as `fsync` | Confuses runtime buffer with storage | Flush file object then fsync file descriptor |
| Treating `close` as durability | Data may not have reached device | Use proper sync primitives |
| Treating atomic rename as durable | Directory entry may not be durable after crash | Sync files and directories per platform |
| Writing data pages before durable WAL | Recovery lacks information to rebuild | Obey write-ahead rule |
| Acknowledging commit before durable log | Transaction can vanish after crash | Sync commit record before ACK when synchronous durability needed |
| Deleting WAL before durable snapshot/checkpoint | Cannot replay to recover | Reclaim logs only after safe checkpoints |
| Confusing atomicity with durability | Update may be atomic yet lost on power loss | Design both transaction atomicity and durable commit |
| Not testing crashes at every write boundary | Bugs appear only in rare scenarios | Fault-injection and recovery tests |

Tests should simulate process termination, kernel/power loss where the environment permits, crashes between write steps, truncated files, incomplete log records, and unfinished snapshots. Testing only that "reading back right after write works" is insufficient to prove durability.

## 20. Selection Process and Self-Check Questions

When designing a system needing versioning and durable persistence, follow these steps:

1. **Identify versioning needs:** do you need to read old versions, branch, or merge two branches?
2. **Choose update model:** mutable, immutable, partial persistence, or full persistence?
3. **Choose structure:** persistent list/tree/map suited to desired operations and complexity.
4. **Leverage structural sharing:** create new nodes only in changed parts; keep roots for each accessible version.
5. **Set retention policy:** decide when old roots are kept, deleted, or nodes reclaimed.
6. **Define durability contract:** must data survive process crash, OS crash, or power loss?
7. **Design write protocol:** snapshot files, atomic replace, WAL, or database transactions.
8. **Define ACK timing:** report durable only after necessary sync steps finish.
9. **Design recovery:** snapshots, log replay, checksums, commit markers, and checkpoints.
10. **Fault testing:** terminate the process at every write boundary and verify recovered state.

### Self-Check Questions

1. What does "persistent data structure" mean in data structure theory?
2. How does durability differ from versioning?
3. Why is an immutable object not guaranteed to keep existing if no root references it?
4. How does structural sharing reduce version-creation costs?
5. How does partial persistence differ from full persistence?
6. What additional problem must confluent persistence solve?
7. Why does a persistent stack in RAM not automatically survive power loss?
8. What purpose does MVCC serve by keeping multiple versions?
9. How do `write`, `flush`, `fsync`, and `close` differ?
10. How does atomicity differ from durability?
11. Why is atomic rename not guaranteed to ensure the new file survives power loss?
12. What write ordering does a write-ahead log require?
13. Why must a commit record be durable before a database acknowledges a synchronous commit?
14. How do snapshots and WAL coordinate during recovery?
15. How do you combine a persistent tree with durable storage without conflating created, published, committed, and durable times?

**Key Takeaways:** Versioning is retaining old logical states so they can be read or branched; persistent data structures typically use immutability and structural sharing to do this efficiently. Durable persistence is guaranteeing acknowledged data can recover after failures per a storage contract; it requires protocols like flush/fsync, atomic replace, WAL, and checkpoints. A version in RAM is not automatically durable, while a durable file does not automatically retain version history. Design and test these two guarantees separately, and clearly define when a version is created, published, committed, and made durable.
