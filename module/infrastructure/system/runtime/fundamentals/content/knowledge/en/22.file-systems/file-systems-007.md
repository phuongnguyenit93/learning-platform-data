# Concurrent File Access and the Limits of File Locks

A file can be read and written concurrently by multiple threads, processes, or services. Without coordination, one party may read data mid-update, two parties may overwrite each other's changes, or a status check may become stale before the next operation executes. These issues resemble data races in memory, with added factors such as file handles, read/write offsets, file system caches, access permissions, and data durability.

A **file lock** is a coordination mechanism allowing parties to follow shared access rules. A lock may protect an entire file or a byte range; allow multiple readers or only one writer; and be managed by the operating system or a library. However, locks are effective only within the scope defined by the platform and typically coordinate only those parties that also adhere to the locking protocol.

This lesson belongs to the **File Systems** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to any single programming language. Examples apply to multiple threads in one process, multiple processes on one machine, and services accessing data via a file system; exact behavior depends on the operating system, file system, network protocol, and API.

## 1. Multiple parties accessing one file

A file can be opened by multiple execution units:

- Multiple threads in the same process sharing one file handle.
- Multiple threads opening separate handles to the same path.
- Multiple independent processes opening one file concurrently.
- One process writing while another reads.
- Multiple workers or services on different machines accessing a network file system.

Parties can read concurrently without content conflicts if data is stable. Once writes occur, problems arise:

- Two writers update the same region and overwrite changes.
- Readers see part of the old content mixed with part of the new content.
- A writer truncates the file while a reader is reading.
- Two parties alter the file offset when sharing an open handle with a read/write position.
- One party checks the file and another replaces or deletes it before the next operation.
- A process observes cached data before it has been flushed or synced as required.

## 2. File handles, file descriptors, and file objects

To understand file locks, distinguish paths, handles, and objects managed by the file system.

- **Path:** the name used to locate a file in the file system namespace, e.g., `/data/orders.bin`.
- **File handle / file descriptor:** the reference issued by the OS upon opening a file; programs use it to read, write, lock, or query state.
- **Open file description / open instance:** state attached to an open call, potentially including file offset and status flags.
- **File object / inode or equivalent:** the file system object representing the file and its metadata.

Two different paths can point to the same file object via hard links or equivalent mechanisms. Conversely, a path can be replaced with a new file object after a rename/replace operation.

### 2.1. File offsets can be shared

If multiple threads share one open handle, they can affect each other's current read/write position depending on the API. A read by one thread can advance the offset another thread relies on.

Example:

```text
File contents: ABCDEFGHIJ
Initial offset: 0

Thread A reads 3 bytes -> gets ABC, offset becomes 3
Thread B reads 3 bytes -> may get DEF, offset becomes 6
```

If each thread expects to read from its own offset, using positional I/O or independent handles with suitable semantics avoids sharing the file offset. Still, separate handles do not stop two writers from modifying the same content region.

### 2.2. Separate handles do not mean separate content

Two processes opening the same file object still access the same underlying stored content. Opening two handles does not create two independent copies. When one side writes, the other side can observe updates according to the cache/visibility rules of the file system and API.

## 3. Bugs in concurrent file access

### 3.1. Lost update

Two writers read a value, modify it independently, and write it back:

```text
Initial content: counter = 10

Writer A reads 10
Writer B reads 10
Writer A writes 11
Writer B writes 11

Result: 11
Expected if both increments applied: 12
```

This is a lost update. Each individual read/write succeeds, yet the read-modify-write sequence is not protected as a single unit.

### 3.2. Reading mid-update data

A writer may update a multi-part structure:

```text
Header: version = 8
Body:   version 8 data
Footer: checksum of version 8
```

If a reader reads while the writer is writing, it may receive the new header with the old body, or the new body with a stale checksum. That snapshot is invalid even though every I/O operation succeeded.

### 3.3. Truncate or replacement during active use

One process may have a file open while another truncates or replaces its contents. Readers may encounter premature EOF or continue reading the old file object depending on the replacement method and platform.

### 3.4. Check-then-act

A program checks whether a file exists, its permissions, or its size; before opening or writing, another party modifies the file. This is a form of TOCTOU (time-of-check to time-of-use).

## 4. What is file locking?

A file lock is a synchronization mechanism enabling multiple parties to coordinate access to a file or a region of a file. Common types:

- **Shared/read lock:** allows multiple parties to hold a read lock simultaneously; writers require exclusive access.
- **Exclusive/write lock:** only one party can hold the lock over that scope.
- **Whole-file lock:** locks the entire file object per API semantics.
- **Byte-range/record lock:** locks a specific offset and length range.

Visual model:

```text
Shared lock:
Reader A ----+Reader B -----+---- reading concurrently
Reader C ----/
Writer       ---- must wait

Exclusive lock:
Writer       ---- one party writes
Other reader ---- must wait or fail
Other writer ---- must wait or fail
```

Locks help parties adhere to an exclusion or sharing protocol. They do not turn multiple reads/writes into a transaction, nor do they guarantee data has been durably persisted to the device.

## 5. Advisory locks and mandatory locks

### 5.1. Advisory locking

An **advisory lock** is cooperative. The operating system or file system tracks lock state, yet other programs must actively request locks and respect the protocol.

If a program ignores locks and writes directly, it can still modify the file. Therefore, advisory locks protect data only when every party capable of writing participates in the same protocol.

This is common on many Unix-like systems, though API details and lock scopes vary.

### 5.2. Mandatory locking

**Mandatory locking** is a mechanism where the operating system/file system can block or reject conflicting I/O operations even if the caller does not explicitly check locks.

Mandatory locking is uncommon or unevenly supported across platforms. It may have restrictions based on file system type, mount options, permissions, or APIs. Do not assume a file lock on one system will automatically constrain other programs on another system.

### 5.3. Key points to remember

| Lock Type | Can an uncooperative writer still write? | Characteristics |
| --- | --- | --- |
| Advisory | Usually yes, if it bypasses the protocol | Cooperating parties must all check and comply |
| Mandatory | May be blocked by the system where supported | Depends on OS/file system and configuration |

When designing cross-platform applications, treat locks as a cooperative protocol and verify semantics in the actual deployment environment.

## 6. Scope and lifecycle of locks

A crucial detail is what object a lock attaches to:

- Process.
- File descriptor or handle.
- Open file description.
- File object/inode.
- A byte range within a file.
- A lock object managed by a service/daemon.

Different APIs enforce different rules. For example, some traditional record locks have process-bound semantics; other locks attach to an open file description or handle. Closing a handle can affect locks in non-intuitive ways on certain platforms.

### 6.1. Locks do not necessarily attach to path strings

Locks typically apply to the opened file object, not the path string as characters. If one process locks the current file and another replaces the path with a new file object, the second party can open and manipulate the new object without contending on the same lock.

This is why protocols using lock files keep a stable lock file path rather than arbitrarily deleting and recreating lock files while processes coordinate.

### 6.2. How long does a lock persist?

Depending on the primitive:

- Some locks remain until explicitly unlocked.
- Some locks release when the handle/file descriptor closes.
- Some locks release when the process terminates.
- Some depend on leases/timeouts and server state in network file systems.

Do not guess lock lifecycles from function names. Read API documentation and test behavior on process crashes, handle closes, and network disconnects.

## 7. Whole-file locks vs. byte-range locks

### 7.1. Whole-file locks

Whole-file locks simplify protocols: a writer acquires an exclusive lock before reading/modifying/writing the whole file; readers acquire shared locks if a stable snapshot is needed.

Advantages:

- Easy to explain and review.
- Eliminates most cases of two writers editing the same file.
- Well-suited for small configuration files or batch-updated metadata.

Trade-offs:

- Independent readers/writers must wait for each other even when accessing disjoint regions.
- One long operation can block all other parties.
- Lower throughput when many regions could be updated independently.

### 7.2. Byte-range locks

A byte-range lock locks a region specified by offset and length. It helps when multiple workers update independent records or regions within the same file.

Example:

```text
File:
+----------------+----------------+----------------+
| Record 0       | Record 1       | Record 2       |
+----------------+----------------+----------------+

Worker A locks Record 0 range
Worker B locks Record 1 range
Worker C reads Record 2 if protocol permits
```

Byte-range locks increase concurrency but complicate the protocol:

- Offsets/lengths must be computed accurately.
- Regions can overlap.
- Multi-region acquisition order must be defined.
- Readers must know which regions are currently under update.
- Resizing or shifting records can invalidate old offsets.

### 7.3. Lock granularity

Coarser locks make protecting invariants easier at the expense of concurrency. Finer locks can raise throughput yet require more metadata and invite deadlocks or missed regions.

Choose granularity based on the consistency unit the application needs to protect, not merely the smallest unit the API allows.

## 8. Safe read/write protocol with locks

For a file holding state requiring read-modify-write, a basic protocol is:

1. Open the right file object.
2. Acquire an exclusive lock on the scope being modified.
3. Read current state.
4. Validate version/invariants.
5. Produce new content.
6. Write all data, handling partial writes and errors.
7. Flush/sync if durability is required.
8. Release the lock once state reaches the protocol-defined milestone.

Pseudocode:

```text
handle = open(state_file)
lock_exclusive(handle)
try:
    current = read_and_validate(handle)
    updated = apply_change(current, request)
    write_all(handle, updated)
    flush_if_required(handle)
finally:
    unlock(handle)
    close(handle)
```

Every reader wanting a consistent snapshot must use compatible locks or an alternative snapshot protocol. If a reader ignores advisory locks, it can still read mid-update.

### 8.1. Do not hold locks longer than necessary

While holding a lock, avoid:

- Calling slow network services.
- Waiting for user input.
- Running long unrelated CPU work.
- Waiting for another lock in an inconsistent order.
- Waiting for another worker that needs that same lock.

For long computations, read a snapshot under the lock, release the lock, compute the result, then reacquire the lock and verify the version before committing. If the version changed, recompute or handle the conflict.

## 9. File locks are not transactions

File locks only coordinate access according to their scope and semantics. They do not automatically supply full transactional properties:

- They do not roll back partially written data.
- They do not ensure a group of files is updated atomically.
- They do not ensure data survives power loss.
- They do not detect uncooperative writers.
- They do not handle retries after caller disconnection.

If an application needs transactions, add journals, write-ahead logs, manifests/versions, atomic replacement, or an appropriate transaction manager.

### 9.1. Locks and durability are separate concerns

A writer can hold an exclusive lock, write data, and release the lock. That only tells cooperating parties they did not write concurrently within the locked scope. Data may still sit in page caches or write buffers.

If durability is needed, perform appropriate flush/sync operations and check errors. On some systems, safe updates also require syncing directory metadata after rename. Details depend on the file system and recovery requirements.

## 10. Atomic rename and temporary-file updates

A common technique to keep readers from seeing half-written files is creating a new file and replacing the target filename via rename/replace:

1. Create a temporary file on the same file system as the target file.
2. Write the complete new content into the temporary file.
3. Flush/sync the temporary file if durability is needed.
4. Close or finalize the write handle per contract.
5. Rename/replace the temporary file to the target file.
6. If crash durability is required, sync directory metadata per platform rules.

Model:

```mermaid
flowchart TD
    A["Target file contains old version"] --> B["Create temp file on same filesystem"]
    B --> C["Write complete new version"]
    C --> D["Flush/sync temp file if needed"]
    D --> E["Atomic rename/replace"]
    E --> F["Target filename points to new version"]
    F --> G["Clean up temp file if remaining"]
```

On file systems supporting atomic rename within the same file system, readers typically see the filename pointing to either the old version or the new version rather than partially overwritten content under the destination name. Still:

- Rename atomicity does not equal durability across power loss.
- Renaming across two file systems may not be atomic or supported.
- Readers already holding the old file open may continue reading the old object on some systems.
- Rules for replacing open files vary across platforms.
- Permissions, metadata, ownership, and temporary file cleanup must be handled.

Atomic rename is a version-publication technique; it does not eliminate locks if multiple writers generate new versions from the same old state. Multiple writers still need coordination or version checks to prevent lost updates.

## 11. Append mode and the limits of appending

Append mode typically tells the system to set the write position at the end of the file on each write per API semantics. It is useful for append-only logs or journals.

However, do not assume any arbitrary logical record is written atomically:

- A record may require multiple writes due to short writes.
- Two writers can interleave if a record is split across multiple operations.
- Network file systems may have different semantics.
- A successful write does not guarantee data is durable.
- Readers may observe incomplete records without framing/commit markers.

### 11.1. Designing append-only logs

A log record should have clear framing, such as:

```text
[length][sequence][payload][checksum]
```

Readers can verify whether the final record is complete. When a crash occurs mid-write, the last record may be truncated; recovery can discard incomplete records or use journals/commit markers per protocol.

If multiple writers append concurrently, verify whether records are written in a single operation with guaranteed atomicity or whether locks/a centralized writer queue must be used. Never rely on a blanket assumption that all writes are atomic across all sizes and file systems.

## 12. Lock files: proper usage and avoiding stale markers

Some applications create a dedicated file as a coordination point, such as `service.lock`. Distinguish:

- **OS-managed lock on a lock file:** the application opens a stable file and requests a lock via OS APIs.
- **Existence-based lock file:** the mere existence of the file is treated as holding the lock.

The two approaches have different failure modes.

### 12.1. OS-managed locks

If a process crashes, the OS typically releases locks bound to its handle/process per primitive semantics. The lock file may remain on the file system, yet no active lock remains held.

Keep the lock path stable and avoid deleting/recreating the file while multiple processes hold it open. If one process deletes the lock file and creates a new one, old and new processes can end up locking two distinct file objects despite identical paths.

### 12.2. Existence-based lock files

If relying solely on file existence, a process crash can leave a marker file behind. Other processes cannot tell whether the marker still represents a live owner.

Using markers requires an additional protocol:

- Owner ID / process ID or instance ID.
- Creation timestamp and lease/expiry if appropriate.
- Atomic creation mechanism to claim ownership.
- Procedure to verify the owner is dead before reclaiming.
- Handling clock skew if multiple machines participate.

Do not delete a lock marker just because it "looks old"; the owner might still be running or clocks might be skewed.

## 13. Deadlock and starvation in file locking

### 13.1. Deadlock

Deadlock can occur when processes acquire multiple locks in different orders:

```text
Process A: holds lock on file X -> waits for lock on file Y
Process B: holds lock on file Y -> waits for lock on file X

Neither party can proceed.
```

Mitigations:

- Define a global lock ordering.
- Avoid nested locks unless necessary.
- Use timeouts or try-lock and roll back acquisition order.
- Keep critical sections short.
- Log owner, file object, byte range, and lock hold duration.

### 13.2. Starvation

A reader or writer can wait indefinitely if the primitive does not guarantee fairness or continuous traffic favors the other side. Long-lived shared locks can starve writers; continuous writers can delay readers depending on policy.

When fairness matters, check OS/file system semantics or coordinate explicitly using a queue/lock manager.

## 14. File locking on network file systems

When files reside on NFS, SMB, or other network file systems, locking involves servers, client caches, leases, and connection failures.

Things to verify:

- Are locks managed centrally on the server or emulated client-side?
- Is lock state recovered after a server/client restart?
- Does a disconnect expire leases?
- Can a stale client continue writing after ownership passed to another client?
- Do attribute/data caches cause readers to see stale state?
- Do rename, append, flush, and locking share the same semantics as local file systems?

Do not assume locks behave identically on local disks and network file systems. Test against the exact protocol, server/client versions, and mount/share configurations.

### 14.1. Leases and fencing

Some systems use time-bounded leases. When a lease expires, the server can grant access to another owner. However, the old client might not realize its lease expired and still attempt writes.

For critical resources, monotonically increasing **fencing tokens** let storage reject operations from stale owners. Leases manage expiration; fencing protects resources against delayed operations. Both require support from the protocol or storage layer.

## 15. File locks do not prevent every modification

Common limitations include:

- Advisory locks do not stop a program that intentionally skips locking.
- An administrative tool or another process can edit the file through a path bypassing the protocol.
- A lock may apply to an old file object while the path has been replaced.
- Some file systems or mount modes lack full support for needed lock types.
- Lock semantics can differ across processes, threads, handles, and open instances.
- Some metadata or rename operations may fall outside byte-range lock scope.
- Locks do not protect data cached in application memory.
- Locks do not provide transactions, checksums, multi-file atomicity, or durability.

Thus, file locking is one component of an access protocol. Combine versioning, validation, atomic replacement, journals, or transactions when stronger consistency is needed.

## 16. Coordinating multiple writers with version checks

One way to detect updates based on a stale snapshot:

1. Reader/writer reads content along with version V.
2. Prepares a new version in a private area.
3. Before committing, acquires the lock.
4. Re-reads the current version.
5. If version is still V, publishes the new version with version V+1.
6. If version has changed, detects conflict and recomputes or merges.

Pseudocode:

```text
snapshot = read_current_state()
candidate = apply_change(snapshot.data)

lock_exclusive(lock_handle)
try:
    current = read_current_state()
    if current.version != snapshot.version:
        return CONFLICT

    write_new_version(candidate, snapshot.version + 1)
    flush_if_required()
finally:
    unlock(lock_handle)
```

Version checks detect when another writer committed first. However, checking the version and publishing the new version must occur within the same synchronized region or a guaranteed compare-and-swap/transaction operation. Releasing the lock between the two steps reintroduces a race condition.

## 17. Example: multiple processes updating a configuration file

Suppose multiple workers read and update a configuration file containing fields:

```text
Config:
    version
    endpoint
    timeout
    feature_flags
```

If writers edit the target file field-by-field directly, readers can see a half-old, half-new configuration. Two writers can also overwrite each other's changes.

A workable protocol:

1. Each writer builds its own candidate copy.
2. Writer acquires an exclusive lock on a stable lock file.
3. Writer reads the current version and checks for conflicts.
4. Writer writes the candidate to a temporary file on the same file system.
5. Writer flushes/syncs if needed.
6. Writer atomically replaces the configuration file.
7. Writer syncs directory metadata if durability is required.
8. Writer releases the lock.

Readers can:

- Use a shared lock while opening/reading a snapshot; or
- Open the file under the atomic replace protocol and read an immutable version.

If a reader holds a handle to the old file during replacement, it can continue reading the old version on some systems. That is acceptable when each snapshot is self-contained and versioned.

## 18. Measurement and diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Lock acquisition latency | Time spent waiting to acquire a lock |
| Lock hold duration | How long one party holds a lock |
| Contention count | Number of contested lock requests |
| Lock timeout count | Number of lock attempts failing within deadline |
| Reader/writer waiters | Number of waiting readers and writers |
| File operation latency | Latency of read/write/flush/rename |
| Partial read/write count | Number of I/O calls transferring fewer bytes than requested |
| Version conflict count | Number of detected concurrent writer updates |
| Stale lock marker count | Number of lock markers needing verification/reclamation |
| Recovery/rollback count | Number of recoveries after errors or crashes |
| Sync/fsync latency | Time spent waiting for durability |

### 18.1. Symptoms and possible causes

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Writer waits long for lock | Long critical section or long-held shared lock by readers | Measure hold duration, lock owner, and waiters |
| Two writers overwrite each other | Not sharing the same lock or wrong lock scope | Check file object, lock type, and protocol |
| Reader sees invalid file | Direct writes without reader locks or multi-step commits | Use snapshots, atomic replace, or read locks |
| New process fails to acquire lock even though owner died | Stale existence-based marker or misunderstood lock semantics | Distinguish OS locks from file markers |
| Lock fails to block another program | Advisory lock ignored or parties locking different file objects | Check file objects and compliance |
| Multiple machines overwrite each other | Network lock/lease or cache semantics | Check NFS/SMB server-client behavior and fencing |
| Data lost after crash despite write success | Missing flush/sync or directory sync | Check durability protocol |
| Deadlock when updating multiple files | Different lock acquisition ordering | Check lock ordering and timeouts |
| Append log has truncated record | Partial write or mid-record crash | Check framing, checksums, commit markers, and recovery |

### 18.2. Investigation workflow

1. Identify all processes/threads/services that can open and modify the file.
2. Identify the actual file object, path, hard links, handles, and open modes.
3. Determine lock type, scope, and owner/lifetime per API.
4. Check whether all writers adhere to the same protocol.
5. Record lock wait/hold durations, file offsets, and byte ranges.
6. Check partial I/O, flush/sync, rename, and versions.
7. Test process crashes, restarts, handle closes, and network disconnects.
8. Verify behavior on the actual file system/mount.

## 19. Safe design principles

- **Identify every writer:** a single writer bypassing advisory locks can break the protocol.
- **Lock the right target:** know whether locks attach to process, handle, open instance, or file object.
- **Pick a scope wide enough to protect invariants:** whole-file or byte-range aligned with the consistency unit.
- **Keep critical sections short:** avoid network I/O or slow processing while holding locks unless necessary.
- **Define lock ordering:** avoid deadlocks when locking multiple files/regions.
- **Distinguish locks from transactions:** add journals, versions, or atomic replacement when needed.
- **Distinguish atomicity from durability:** flush/sync as required and verify errors.
- **Never delete lock files arbitrarily:** new paths can point to different file objects.
- **Handle crashes and stale owners:** understand OS locks, markers, leases, and recovery.
- **Test on real file systems:** local, network, container volumes, and mount options can behave differently.
- **Use versions and validation:** detect updates based on stale snapshots or incomplete data.

## 20. Common misconceptions

**"Having a file lock means no other program can write."** False for advisory locks; programs ignoring the protocol can still modify the file.

**"Locks follow paths so renaming doesn't matter."** Not necessarily. Locks usually attach to the file object/handle per API; the path can be replaced by a different object.

**"Two separate handles mean two separate copies."** False. They can reference the same file object.

**"A file lock turns a read-modify-write sequence into a transaction."** Incomplete. It only coordinates lock-compliant parties; error handling, rollback, versioning, and durability are still needed.

**"Append always writes a complete record."** Not guaranteed if the record spans multiple writes or the file system/API lacks needed atomicity.

**"Write success means data is durably persisted on the device."** Not necessarily. Flush/sync and metadata synchronization may be needed.

**"A process crash always leaves locks stuck permanently."** False for many OS-managed locks attached to processes/handles, whereas existence-based lock markers can become stale; network leases follow their own rules.

**"Network file systems have identical semantics to local disks."** Never assume this. Locking, caching, renaming, and durability depend on protocol/server/client behavior.

## 21. Self-check

**Question 1.** Two writers both read counter 10 and write 11. What is the problem?

**Answer:** Lost update. The entire read-modify-write sequence must be protected by a lock or an appropriate version/transaction protocol.

**Question 2.** Does an advisory lock prevent a program that never calls lock APIs from writing to the file?

**Answer:** Normally no. Advisory locks require cooperating parties to follow the protocol.

**Question 3.** Why can two separate file handles still contend on content?

**Answer:** They can reference the same file object. Separate handles do not create independent data copies.

**Question 4.** What are the advantages and trade-offs of byte-range locks compared to whole-file locks?

**Answer:** They allow parties to work on independent regions with greater concurrency, yet require more complex management of offsets, overlaps, lock ordering, and invariants.

**Question 5.** Does atomic rename guarantee new data survives a power loss?

**Answer:** No, not automatically. Atomic visibility and crash durability are distinct properties; syncing the file and directory may be required per platform.

**Question 6.** Why shouldn't you delete and recreate a lock file while multiple processes are using it?

**Answer:** Older processes may still lock the old file object while new processes open a new file object at the same path; the two groups are no longer coordinating on the same lock.

**Question 7.** Does append mode guarantee a multi-part record will not interleave with another writer?

**Answer:** It cannot be assumed. If a record is split across multiple writes, data can interleave; use a single dedicated writer, locks, or an appropriate record/commit protocol.

**Question 8.** Why don't file locks replace flush/sync?

**Answer:** Locks coordinate concurrent access among parties; flush/sync handles pushing data/metadata for durability requirements. The two mechanisms protect different properties.

**Key takeaway:** Multiple threads or processes can open the same file yet share content and contend on file offsets, data, or metadata. File locks help coordinate access within API scope and semantics; advisory locks bind only compliant parties, while mandatory locks depend on platform support. Locks do not provide transactions or durability on their own. For safe updates, lock the right object/scope, handle partial I/O, validate versions, use atomic replacement or journals where suitable, and flush/sync when durability is required. These principles apply to program and software runtimes in general, independent of programming language.
