# Distinguishing Shared Locks and Exclusive Locks

When multiple Java processes access a file-based data store concurrently, a coordination rule is needed so readers do not read while a writer is updating and two writers do not overwrite each other's changes. `FileLock` in Java NIO supports two primary modes: shared locks and exclusive locks.

A shared lock is typically used by processes that only read the same file region. Multiple shared locks can coexist on overlapping regions if the filesystem supports this mode. An exclusive lock is used for update operations; it conflicts with any other shared or exclusive lock on overlapping regions. For this model to hold, all processes must follow the same protocol and lock the same file/region.

In file persistence, distinguishing between the two lock modes increases concurrent reading capacity while still serializing writers. However, support for shared locks depends on the provider and filesystem. If the system does not support them, a shared request may be converted into an exclusive lock; the application must check the actual mode via `FileLock.isShared()`.

## 1. Two Lock Modes Address Two Different Needs

| Mode | Who can hold it simultaneously on an overlapping region? | Purpose |
|---|---|---|
| Shared lock | Multiple readers can hold shared locks concurrently. Prevents writers from acquiring an exclusive lock on that region. | Reading stable data when writers also adhere to the locking protocol. |
| Exclusive lock | Only one holder can keep the lock on that region; other shared and exclusive locks are blocked. | Writing, replacing, truncating, or updating metadata that could affect other readers. |

For example, a read-only snapshot can be opened concurrently by multiple processes using a shared lock. When a process wants to replace the snapshot, it must acquire an exclusive lock on the same lock region. The writer waits for readers to release their shared locks; new readers must also wait for the writer to release the exclusive lock.

```text
Shared reader A  ----[ shared ]------------------- release
Shared reader B       ----[ shared ]---------- release
Exclusive writer                                  ----[ exclusive ]----
```

The diagram shows that the writer starts only after overlapping shared locks have been released. Exact wait ordering, fairness, and starvation prevention depend on the operating system/provider; never assume writers always take priority.

### 1.1. Shared Does Not Mean a Soft Lock

A shared lock is still a real lock for processes participating in the same protocol. It prevents conflicting exclusive locks on the same region. "Shared" describes the ability of multiple readers to hold the lock together, not an absence of locking or a mere hint.

### 1.2. Exclusive Does Not Mean Locking the Entire Application

An exclusive lock applies only to the requested byte region. Two processes can lock non-overlapping regions and proceed in parallel if the provider properly supports region-locking semantics. For shared metadata, headers, indexes, or manifests, select a lock region that covers all data that could conflict.

## 2. FileLock Locks a Byte Region of a File

`FileChannel` provides two primary overloads:

```java
FileLock lock();
FileLock lock(long position, long size, boolean shared);
```

- `lock()` requests an exclusive lock over the entire file.
- `lock(position, size, shared)` requests a region lock starting at `position`, with length `size`, in shared or exclusive mode.
- `position` and `size` must be non-negative; the lock region is defined by byte offsets, not by business records or field names.
- `FileLock.position()` and `FileLock.size()` report the lock region represented by the lock object.

For a simple data store, whole-file locking is usually easier to coordinate than region locking. If locking by region, all processes must use the same offset and size calculation rules; a writer locking a different region than a reader may result in the two failing to conflict even though they operate on the same logical data.

### 2.1. Whole-File Locking Example

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    // Region protected by an exclusive lock.
}
```

`lock()` defaults to requesting a whole-file exclusive lock. To request a whole-file shared lock, use the parameterized overload:

```java
FileLock lock = channel.lock(0L, Long.MAX_VALUE, true);
```

For a shared lock, the channel must be opened in a readable mode. For an exclusive lock, the channel must have write permission. Opening the lock file with both `READ` and `WRITE` covers both cases and creates the file if it does not yet exist.

### 2.2. Region Locking Example

Suppose a file has a 64-byte header and fixed 128-byte records. Record `i` begins at:

\[
offset(i) = 64 + i \times 128
\]

The application can lock the exact record region if all processes agree on the layout and that region contains no shared metadata. However, updating a record might affect a global checksum, index, or sequence number in the header. In that case, locking only the record is insufficient; you must also lock the metadata or use an object-level lock covering the entire transaction.

Byte-range locking also does not turn a multi-byte write into an atomic write. It only prevents protocol-compliant parties from acquiring a conflicting lock on that region.

## 3. Channel Requirements When Requesting Shared or Exclusive Locks

The channel open mode must be compatible with the lock type:

| Request | Channel Requirements |
|---|---|
| Shared lock | Read permission (`READ`). |
| Exclusive lock | Write permission (`WRITE`). |
| Lock file shared by both readers and writers | Can be opened with `CREATE`, `READ`, `WRITE` to share a single stable path. |

Example of opening a shared lock file:

```java
FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
```

Opening a channel with only `READ` and requesting an exclusive lock may fail with `NonWritableChannelException`. Conversely, requesting a shared lock on a channel without read permission may fail with `NonReadableChannelException`.

Separate the lock file from the data file when data can be replaced via rename. The lock file must remain stable and not be replaced throughout the lifecycle of processes using the store.

## 4. Requesting a Shared Lock for Readers

Example of a reader acquiring a shared lock on a stable lock file and reading a snapshot:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readSnapshot(Path lockPath, Path dataPath)
        throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock(0L, Long.MAX_VALUE, true)) {

        if (!lock.isValid()) {
            throw new IOException("Shared lock is no longer valid");
        }

        if (!lock.isShared()) {
            // Provider converted the shared request to exclusive.
            // Still safe for exclusion, though readers may be serialized.
        }

        return Files.readAllBytes(dataPath);
    }
}
```

The example uses `Files.readAllBytes` for a small snapshot. For large files, read via a stream/channel with size limits. Crucially, the reader holds the lock for the entire read duration; releasing the lock right after opening the data file allows a writer to update it while the reader is still fetching bytes.

All writers must acquire an exclusive lock on the same `lockPath` and the same byte region. If a writer does not comply, a shared lock cannot prevent that process from modifying data.

### 4.1. Readers Must Not Modify Data While Holding a Shared Lock

Shared locks are designed for read operations. Do not use a shared lock and write to the data file assuming other readers will not be affected. If an operation can modify contents, metadata, or indexes, request an exclusive lock.

If a reader discovers that data needs repair, it should exit the shared region, go through the exclusive lock acquisition workflow, re-read the latest state, and then perform the modification. Do not hold a shared lock while attempting to acquire an additional exclusive lock on the same region.

## 5. Requesting an Exclusive Lock for Writers

A writer must request an exclusive lock before reading the state to be modified. This protects the entire read-modify-write cycle and prevents lost updates across processes:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateSnapshot(Path lockPath, SnapshotCommand command)
        throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {

        // Read the current version after acquiring the exclusive lock.
        // Check invariants, compute the new state, and write per the commit protocol.
        applyCommandAndPersist(command);
    }
}
```

`SnapshotCommand` and `applyCommandAndPersist` belong to the application's business logic. The writer holds the exclusive lock from before reading until after committing. If it locks only during the write, two processes can still read the old snapshot and write two results based on the same version.

### 5.1. An Exclusive Lock Blocks Both Readers and Writers

When a writer holds an exclusive lock on the target region:

- Readers requesting a shared lock on an overlapping region must wait or receive a failed acquisition result via `tryLock`.
- Other writers requesting an exclusive lock must also wait.
- Readers/writers operating on non-overlapping regions can proceed if supported by the provider and the data is genuinely independent.

Once the writer finishes, closes, or releases the lock, waiting processes may proceed. Do not rely on wakeup order if the business logic requires FIFO; `FileLock` does not provide a portable fair queue.

## 6. Shared Locks Can Be Converted to Exclusive

Not every operating system or filesystem supports shared locks. Under Java's contract, if the system does not support shared locks, a shared request may be automatically converted into an exclusive lock.

Therefore, after requesting the lock, check:

```java
if (lock.isShared()) {
    // Actually holding a shared lock.
} else {
    // The shared request was converted to exclusive,
    // or the caller requested exclusive from the start.
}
```

In the reader example, if shared is converted to exclusive, correctness is still preserved: the reader excludes writers and other readers while holding the lock. In return, readers may be serialized, reducing throughput.

If the application strictly requires multiple concurrent readers for performance, it can refuse to start when `isShared()` returns `false`, or choose another mechanism such as immutable snapshot generations. If only correctness is required, it can accept the converted exclusive lock and monitor performance impact.

Do not infer shared lock support solely from the operating system name. The outcome depends on the filesystem, mount options, provider, and actual deployment environment.

## 7. FileLock Is an Interprocess Lock, Not an In-JVM Mutex

`FileLock` is managed at the JVM and operating system scope, but it is not an appropriate mechanism for coordinating threads within the same JVM. Threads in the same process should use `synchronized` or `ReentrantLock` before requesting `FileLock`.

Another overlapping lock request within the same JVM may throw `OverlappingFileLockException` rather than waiting for the holding thread to release it. This can occur when two separate channels in the same JVM request locks on the same file and overlapping regions.

Common coordination pattern:

1. Acquire the in-JVM lock keyed by resource ID or lock path.
2. Open the stable lock file and request a shared/exclusive `FileLock`.
3. Read or update data according to the protocol.
4. Release `FileLock` and close the channel.
5. Release the in-JVM lock.

All code paths in the same JVM must share the same lock registry/stripe for the same resource. Do not create a separate `ReentrantLock` in each repository instance and expect `FileLock` to resolve all thread races by itself.

### 7.1. Consistent Lock Ordering

If an operation needs to lock multiple resources, all processes and threads must acquire them in the same order. For example, sort storage IDs lexicographically before acquiring the JVM lock and FileLock. Avoid having one thread acquire JVM lock A then file lock B while another thread acquires file lock B then JVM lock A.

## 8. Using tryLock When Unbounded Waiting Is Undesirable

`FileChannel.tryLock` attempts to acquire the lock and returns `null` if another program holds a conflicting lock. Example:

```java
FileLock acquired = lockChannel.tryLock(
        0L,
        Long.MAX_VALUE,
        true);

if (acquired == null) {
    return ReadResult.busy();
}

try (FileLock lock = acquired) {
    return readProtectedData();
}
```

The snippet assumes `lockChannel` remains open for the entire duration `FileLock` is held. Afterward, close the channel in an outer try-with-resources block.

### 8.1. Distinguishing null from OverlappingFileLockException

- `null`: a conflicting lock is held by another program; the caller can return busy or retry.
- `OverlappingFileLockException`: an overlapping lock region is already held or being requested by another thread in the same JVM. This is typically a sign of missing in-process lock coordination.
- `IOException`: an I/O or provider error; do not interpret it simply as the resource being busy.

Do not catch all exceptions and return `busy`, as doing so hides permission, filesystem, channel, or configuration errors.

### 8.2. FileLock Has No Direct Timeout API

`lock()` blocks until the lock is acquired or an error occurs. `tryLock()` does not wait. If a timeout is required, the application can loop `tryLock()` with a deadline and bounded backoff while handling interruption. Do not use a tight busy-wait loop because it consumes CPU and increases contention.

When using `lock()` in blocking mode, note that a lock operation on a channel can be interrupted; in that case, the channel may be closed and the operation throws `ClosedByInterruptException`. Clearly define request cancellation behavior and channel lifecycle.

## 9. Do Not Upgrade a Shared Lock to Exclusive Directly

`FileLock` does not provide an atomic conversion from shared to exclusive. A pattern like "read under shared, notice an edit is needed, then request an additional exclusive lock on the same region" may throw `OverlappingFileLockException` within the same JVM or fail to acquire exclusive due to the held shared lock itself.

To upgrade, an application usually has to:

1. Record the version/sequence of the read data.
2. Release the shared lock.
3. Request an exclusive lock.
4. Re-read the current state and version.
5. If the version has changed, recompute or reject the operation.
6. Write only if business conditions still hold.

Between step 2 and step 3, another process may update the data. Therefore, re-reading and verifying after acquiring the exclusive lock is mandatory. Do not use a stale snapshot just because you read it earlier under a shared lock.

### 9.1. Avoiding Deadlock When Multiple Readers Upgrade

If two readers both hold shared locks and simultaneously wait for an exclusive lock, both hold a resource the other needs to progress. A release-and-reacquire design avoids holding a shared lock while waiting for an exclusive lock. After acquiring exclusive, both must re-verify the version so only a valid update is applied.

### 9.2. Downgrading Also Has a Gap

If you need to transition from exclusive to shared, Java provides no atomic downgrade operation for `FileLock`. Releasing exclusive and requesting shared creates a window during which another process can acquire an exclusive lock. If data must remain stable until reading completes, perform the necessary reads before releasing the exclusive lock, or use immutable generations so readers can continue reading the published version.

## 10. Choosing Lock Scope: Whole File or Region?

| Model | Advantages | Risks / Costs |
|---|---|---|
| Whole-file lock | Easy to understand; protects header, records, and shared metadata together. | Unrelated readers/writers still block each other. |
| Per-record lock | Increases concurrency when records are independent. | Offsets must be calculated precisely; index/header updates may require another lock. |
| Partition lock | Balances simplicity and concurrency. | Cross-partition transactions require multiple locks and a fixed order. |
| One lock file per object | Easy to coordinate all operations on an object. | Number of lock files may be large; requires stable naming and cleanup. |

When choosing region locks, consider these cases:

- A header containing a sequence or overall checksum may be updated by multiple records.
- A shared index needs to be locked concurrently or updated via a separate generation.
- Two logical records may fall into the same lock region due to alignment or layout.
- All processes must use the same offset, size, and byte order/layout rules.
- The filesystem may enforce locking at its own granularity; do not assume locking two small byte ranges will always operate independently on every platform.

Without a specific throughput requirement, locking the entirety of a stable lock file is generally the easiest option to verify.

## 11. Using a Stable Lock File When the Data File Is Replaced

An important detail: a lock is bound to the file object/region opened by the channel, not merely to a path string. If process A locks `snapshot.dat` directly and then replaces this file via atomic rename, process B may open the new `snapshot.dat` path and work on the new file object. The lock A holds on the old object does not necessarily protect the new file.

For snapshots replaced by generation or atomic move, use a separate lock file with a stable name:

```text
store/
  account-42.snapshot
  account-42.lock
```

Both readers and writers lock `account-42.lock`; writers can replace `account-42.snapshot` while holding the exclusive lock. Do not delete or recreate the lock file while the application is running, because two processes may end up locking two different file objects under the same name over time.

The `.lock` file may still exist after a process terminates. That is normal: lock state is released upon `FileLock.release()`, channel close, or JVM termination; the existence of the pathname does not mean a lock is held.

## 12. Shared/Exclusive Locks Do Not Replace Atomicity and Durability

Locking prevents protocol-compliant processes from accessing conflicting data regions concurrently. It does not make writes atomic or guarantee bytes survive power loss.

| Mechanism | What Does It Protect? | What Does It Not Protect? |
|---|---|---|
| Shared/exclusive FileLock | Coordinates access among processes adhering to the same lock protocol. | Non-compliant writers, corruption, partial writes, durability. |
| `FileChannel.force(true)` | Requests synchronization of file contents and metadata per provider contract. | Multi-file transactions, locks, checksums, atomic renames. |
| `ATOMIC_MOVE` | Atomicity of the move operation per provider. | Data/metadata durability across power loss, multi-file transactions. |
| Checksum and version | Detects corrupted bytes or incompatible formats. | Preventing two writers from overwriting each other. |

A typical writer workflow acquires an exclusive lock, reads the current state, writes a generation/temp file, calls force, publishes according to the protocol, and releases the lock only after the commit state is determined. Readers acquire a shared lock and read the published generation.

If a failure occurs after data is published but before durability is confirmed, the store must be marked as having an unknown outcome and undergo recovery before accepting the next writer. Do not treat holding an exclusive lock as proof that a commit is durable.

## 13. Platform-Dependent Limitations

File locking has several limitations that must be verified on the deployment environment:

- Shared locks may not be supported and may be converted to exclusive.
- File locking is often advisory on many systems; processes not participating in the protocol can still write data.
- Network filesystems, container volumes, SMB/NFS, and custom providers may have semantics differing from local filesystems.
- Some systems manage locks per process rather than per thread/channel as developers often expect.
- Deleting, replacing, or accessing a lock file via an alias/symlink can cause processes to stop locking the same file object.
- File permissions, channel modes, and mount status can cause lock acquisition to fail.

Do not infer correctness solely from a test run on a development machine. Test on the exact operating system, filesystem, mount options, container/runtime, and JDK that will be used in production.

## 14. Testing Shared and Exclusive Locks

Tests must verify both lock modes and the application protocol:

| Scenario | Outcome to Verify |
|---|---|
| Process A holds shared lock, process B requests shared lock on same region | Both can hold concurrently if provider supports shared. |
| Process A holds shared lock, process B requests exclusive lock | B cannot acquire until A releases. |
| Process A holds exclusive lock, process B requests shared lock | B cannot acquire until A releases. |
| Process A holds exclusive lock, process B requests exclusive lock | B blocks or `tryLock` returns `null`. |
| Shared request on an unsupported provider | `isShared()` indicates the lock was converted to exclusive. |
| Two threads in same JVM request overlapping regions via separate channels | Application coordinates via JVM lock; verify handling of `OverlappingFileLockException`. |
| Two non-overlapping regions | Treated as parallel only if provider actually supports it and data is independent. |
| Process killed while holding lock | OS releases the lock; lock file may remain. |
| Data file atomically replaced while using a separate lock file | Readers/writers continue coordinating on the stable lock path. |
| A writer bypasses the lock protocol | Test demonstrates FileLock cannot protect against a non-compliant writer. |

Use two independent processes to test interprocess locking; two threads in the same JVM are insufficient to prove cross-process locking works. Use barriers/latches or signal files to control when locks are acquired and released, avoiding reliance on `Thread.sleep` to manufacture races.

## 15. Common Pitfalls

| Mistake | Consequence | Remedy |
|---|---|---|
| Thinking a shared lock lets writers write | Shared lock only allows multiple shared owners; exclusive writers must wait. | Writers request an exclusive lock on the same region. |
| Reader does not hold lock for the entire read | Writer may update mid-read. | Hold the shared lock until reading finishes. |
| Requesting shared on a WRITE-only channel | May throw `NonReadableChannelException`. | Open the channel with READ. |
| Assuming all providers support shared | Request may become exclusive. | Check `isShared()` and measure performance impact. |
| Treating `FileLock` as a thread mutex | May encounter `OverlappingFileLockException`. | Combine with `synchronized`/`ReentrantLock` inside the JVM. |
| Upgrading shared by requesting an extra exclusive lock | Conflicts with the held lock or deadlocks. | Release, acquire exclusive, re-read, and check version. |
| Locking data file directly then atomically replacing pathname | Lock may stay bound to old file object. | Lock a separate stable lock file. |
| Deleting the lock file after release | Another process may lock a new file object. | Keep the lock file stable; do not delete during operation. |
| Using inconsistent lock ranges | Processes may fail to conflict on the same logical data. | Standardize lock region position and size. |
| Treating locks as durability | Data can still be partially written or lost after crash. | Combine with force, commit protocol, checksums, and recovery. |

## 16. Checklist for Choosing Shared vs. Exclusive

- [ ] Readers only read and hold shared locks for the entire data access duration.
- [ ] Writers acquire exclusive locks before read-modify-write.
- [ ] Readers and writers use the same lock path and same byte region.
- [ ] Shared requests are verified with `FileLock.isShared()`.
- [ ] Channel has `READ` when requesting shared and `WRITE` when requesting exclusive.
- [ ] `FileLock` is released or the channel is closed via try-with-resources.
- [ ] `OverlappingFileLockException` is distinguished from busy status from another process.
- [ ] Threads within the JVM are coordinated via `synchronized` or `ReentrantLock`.
- [ ] Shared locks are not upgraded to exclusive while still holding the shared lock.
- [ ] After reacquiring exclusive, data and version are re-read.
- [ ] A separate stable lock file is used if the data file can be atomically replaced.
- [ ] Lock files are not deleted/recreated while processes may be active.
- [ ] Tested on the actual production provider and filesystem.
- [ ] Locks are combined with atomic publish, force, checksums, and recovery as required.

## Conclusion

Shared locks allow multiple readers to protect a data region concurrently and force writers requesting exclusive locks to wait. Exclusive locks serialize all conflicting accesses on that region, making them suitable for read-modify-write and metadata updates. Java allows requesting both modes through `FileChannel`, though providers may convert shared requests into exclusive; check `FileLock.isShared()` and test on real filesystems.

In durable storage applications, all processes must use the same lock path, the same lock region, and the same protocol ordering. Threads within a single JVM still need their own mutex; the lock file must be stable, especially when data files are replaced via rename. Finally, FileLock only coordinates access and does not replace atomic writes, `force`, checksums, or recovery. When these mechanisms are used within their proper scopes, multiple readers can operate concurrently while writers update data through a controlled workflow.