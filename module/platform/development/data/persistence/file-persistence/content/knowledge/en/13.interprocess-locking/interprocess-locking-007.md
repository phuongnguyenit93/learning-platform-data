# Evaluating Lock Compliance Across Accessing Processes

When multiple Java processes access a file-based data store concurrently, each process may have its own memory, caches, and execution threads. An in-JVM lock coordinates only the threads belonging to that JVM; it does not prevent another JVM or another program from writing to the file concurrently. To protect data across processes, all parties must share an OS-level locking protocol or an equivalent coordination mechanism.

However, seeing a file named `store.lock` on disk does not prove that a process currently holds the lock. Actual lock state is managed by the operating system and filesystem provider. To evaluate whether processes are compliant, you must define the exact lock resource, lock scope, acquisition/release timing, contention handling, and test with independent processes.

This lesson focuses on `FileLock` in Java NIO, designing a stable locking protocol, evaluating writer/reader behavior, advisory limitations and platform differences, and testing and capturing evidence of compliance.

## 1. What Does Lock Compliance Mean?

A locking protocol is effective only when every process with data access follows the same rules. For example, a data store has two files:

```text
data/
  records.bin
  records.lock
```

`records.bin` holds data. `records.lock` is the stable resource for process coordination. Writers must acquire an exclusive lock before reading current state, modifying data, and committing. Readers can acquire a shared lock while reading if the filesystem/provider supports those semantics and all parties comply.

A process is considered compliant when it:

- Opens the exact lock file designated for the data resource.
- Uses the correct lock region and shared/exclusive mode per protocol.
- Acquires the lock before starting the protected portion of the operation.
- Holds the lock throughout the entire period during which shared state may be modified or observed inconsistently.
- Checks lock acquisition results and handles contention properly.
- Releases the lock via `release()` or closing the channel on every exit path.
- Never accesses the data through another code path that bypasses the lock.
- Follows the same protocol when running across multiple JVMs or other programs.

Calling `FileChannel.lock()` in just a few places in the code is not enough. You must prove that all relevant read/write paths stay within the protocol.

## 2. An Existing Lock File Does Not Mean a Lock Is Held

`FileLock` is lock state managed by the operating system on a file region. The file used as the lock target usually remains on disk after a process releases the lock or exits.

| Observation | Can You Conclude? | Explanation |
|---|---|---|
| `records.lock` exists | Cannot conclude a lock is held | The file is typically created once and retained long-term |
| `records.lock` does not exist | Cannot conclude no lock is held | The file may not have been created properly; the protocol might be using another resource |
| `tryLock()` returns `null` | There is a conflicting lock from another party per provider at call time | Evidence of contention, though it does not identify the holding process |
| `tryLock()` throws `OverlappingFileLockException` | The current JVM already holds an overlapping lock | An in-JVM conflict, not evidence that another JVM holds the lock |
| `FileLock.isValid()` returns `true` | The current lock object is still valid per the API | Does not prove all other processes obey the protocol |

Do not delete the lock file after releasing the lock. If process A holds a lock on the old file object, process B waits on that object, and another process deletes the name and recreates the lock file, processes may lock different file objects despite using the same path. The safe rule is to keep the lock file stable and never rename or delete it during the store's lifecycle.

PIDs, hostnames, or timestamps written inside the lock file serve only diagnostic purposes. They can be stale after a crash, PIDs can be reused, and clocks can drift. Do not use such content in place of OS lock state.

## 3. Choosing a Stable Lock File

Typically, use a separate lock file with a stable name inside the protected data directory:

```text
store/
  data.bin
  data.lock
```

Do not lock `data.bin` directly if the update workflow replaces it via atomic move. After the move, the `data.bin` path may point to a new file object while the lock remains attached to the old object. A separate lock file that is never replaced lets processes continue coordinating on the same lock resource.

Processes must agree on:

- The absolute path and how lock paths are normalized.
- The directory and file store hosting the lock file.
- Lock file naming by resource, tenant, or shard.
- The locked byte range.
- Shared/exclusive rules.
- Multi-lock acquisition order if an operation touches multiple resources.

If two processes use two different paths to reach the same data—for instance, each creates a lock file next to a different path alias—they may accidentally open two different lock files. If two paths are merely aliases pointing to the exact same lock file object, they may still coordinate; what must be avoided is creating two distinct lock objects for the same data store. Configure one canonical path and avoid uncontrolled aliases. Path string normalization does not always resolve aliases caused by symlinks or mount points; manage directory layout and permissions carefully.

## 4. Acquiring an Exclusive Lock with `FileChannel.lock()`

`FileChannel.lock()` requests an exclusive lock over the entire file. The call blocks until the lock is acquired or an error/interrupt occurs. Example:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}

static void withExclusiveProcessLock(Path lockPath, IOAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        if (!lock.isValid() || lock.isShared()) {
            throw new IOException("An exclusive lock was not acquired");
        }
        action.run();
    }
}
```

The channel is opened with `READ` and `WRITE` to support both shared and exclusive locking needs in subsequent examples. For a separate lock file, do not truncate or overwrite file contents when acquiring the lock; its contents are not the locking mechanism.

`try-with-resources` guarantees `FileLock` and the channel are closed whether the action completes normally or throws an exception. Closing the lock or channel releases the lock per the API contract. Do not retain a `FileLock` reference after the channel has closed.

The snippet above handles locking only at the process level. If multiple threads in the same JVM call it concurrently, they may receive `OverlappingFileLockException` instead of waiting for one another. Add an in-JVM lock around `FileLock` acquisition.

## 5. Coordinating In-JVM Threads and External Processes

`FileLock` is held on behalf of the entire JVM, not an individual thread. Thus, it does not replace `synchronized`, `ReentrantLock`, or `ReentrantReadWriteLock` when coordinating threads in the same process.

The example below uses a JVM lock for a resource and `FileLock` to coordinate with other JVMs:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class LockedStore {
    private final Path lockPath;
    private final ReentrantLock jvmGate = new ReentrantLock();

    LockedStore(Path lockPath) {
        this.lockPath = lockPath;
    }

    void update(IOAction operation) throws IOException {
        jvmGate.lock();
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock processLock = channel.lock()) {
            if (!processLock.isValid() || processLock.isShared()) {
                throw new IOException("Exclusive process lock is invalid");
            }
            operation.run();
        } finally {
            jvmGate.unlock();
        }
    }
}
```

The example assumes a single `LockedStore` shared by all threads in the JVM managing one lock path. If the application creates multiple instances for the same lock file, those instances must share the corresponding JVM lock; otherwise, overlapping conflicts can still arise within the same JVM.

In multi-resource applications, manage JVM locks per lock key using a registry with a controlled lifecycle. Do not create an unbounded lock map for arbitrary names without an eviction policy.

## 6. Shared Locks and Exclusive Locks

A shared lock allows multiple readers to hold the lock concurrently while no writer holds a conflicting lock. An exclusive lock excludes both other readers and other writers within the same lock region.

| Activity | Typical Lock Mode | Condition |
|---|---|---|
| Read-only snapshot without modifying data | Shared | All writers use exclusive on the same region |
| Read-modify-write | Exclusive | Hold lock from before reading state until after commit |
| Replace file or update index | Exclusive | Hold lock across publish and related metadata updates |
| Check unchanged state | Shared | Result must not be used to decide a write after releasing the lock without re-checking |

Example of acquiring a whole-file shared lock:

Assume the lock file was created during store initialization and kept stable. Readers only need to open it in read mode; writers open the same lock file in write mode to acquire an exclusive lock.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withSharedLock(Path lockPath, IOAction readAction)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.READ);
         FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {
        if (!lock.isValid() || !lock.isShared()) {
            throw new IOException("Provider did not grant a shared lock");
        }
        readAction.run();
    }
}
```

On platforms without shared lock support, a shared request may be converted into an exclusive lock. Check `lock.isShared()` to observe the actual mode granted. Therefore, never assume multiple readers run concurrently merely because the code passes `shared=true`.

If a reader loads a complete copy into memory and processes it afterward, it can release the shared lock immediately after reading all bytes and verifying the snapshot. If a reader continues reading multiple dependent files, the lock or generation lease must span the entire consistency window.

## 7. Byte-Range Locking and Region Lock Limitations

`FileChannel.lock(position, size, shared)` locks a byte region starting at `position` with size `size`. Both values must be non-negative; validate offset and end-position arithmetic to prevent overflow.

Example:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;

static void withRecordLock(
        FileChannel channel,
        long recordOffset,
        long recordSize,
        IOAction action) throws IOException {
    if (recordOffset < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid lock region");
    }
    Math.addExact(recordOffset, recordSize);

    try (FileLock lock = channel.lock(recordOffset, recordSize, false)) {
        if (!lock.isValid() || lock.isShared()) {
            throw new IOException("Exclusive record lock was not acquired");
        }
        action.run();
    }
}
```

Region locking can help when processes update independent records in the same file. However, verify that:

- All processes compute record offsets and sizes using the same format.
- Regions that can intersect are locked consistently.
- Headers, indexes, checksums, or shared metadata are protected by an appropriate separate lock.
- The filesystem genuinely supports byte-range locks as needed by the application.

Channels used for exclusive region locks must be opened for writing; channels used for shared region locks must be opened for reading. Opening with `READ` and `WRITE` meets both requirements if filesystem permissions allow. The `withRecordLock` example takes an appropriately opened channel from the caller.

On some operating systems, file locks may apply to the entire file even when the application requests a byte range. Different regions will still contend. If correctness depends on region locking, test on every target deployment file store; do not deduce concurrency from the API signature.

Region locking also does not stop a non-compliant process from writing into those bytes. On filesystems using advisory locks, a writer that does not acquire the lock can still corrupt data.

## 8. `lock()` and `tryLock()` Under Contention

The two acquisition methods behave differently:

- `lock()` blocks until the lock is granted or the operation errors/is interrupted.
- `tryLock()` returns `null` if another process holds a conflicting lock at the time of the call.
- `tryLock()` may throw `OverlappingFileLockException` if the current JVM already holds an overlapping lock region.
- Both can throw `IOException` if the provider or filesystem encounters an error.

Example using `tryLock()` to avoid unbounded waiting:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryRunExclusive(Path lockPath, IOAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        final FileLock acquired;
        try {
            acquired = channel.tryLock();
        } catch (OverlappingFileLockException sameJvmConflict) {
            return false;
        }

        if (acquired == null) {
            return false;
        }

        try (FileLock lock = acquired) {
            if (!lock.isValid() || lock.isShared()) {
                throw new IOException("Exclusive lock is not valid");
            }
            action.run();
            return true;
        }
    }
}
```

This example returns `false` for both same-JVM contention and immediate unavailability. In systems needing to distinguish the two causes for diagnostics, record them separately; do not treat `OverlappingFileLockException` as another process holding the lock.

If using retries, bound the wait duration, attempt count, and backoff. Do not retry infinitely in a hot loop, as it consumes CPU and burdens the filesystem. For deadline-sensitive tasks, returning a busy error or queuing may be more suitable.

## 9. Lock Scope Must Cover the Entire Business Operation

A common bug is locking only around the final write call:

1. Process A reads generation 10.
2. Process B reads generation 10.
3. A modifies data and writes generation 11.
4. B modifies its generation-10 copy and overwrites A.

There are no simultaneous writes at the exact same instant, yet a lost update still occurs because the two processes did not lock the full read-modify-write cycle.

A safe protocol typically is:

1. Acquire the exclusive lock.
2. Read the current state after acquiring the lock.
3. Check the version/generation or business preconditions.
4. Build the new content.
5. Write a temp file, force, and validate.
6. Atomically move or commit according to the protocol.
7. Write required commit metadata.
8. Release the lock.

To shorten lock hold time, part of the data can be prepared outside the lock, but the version must be re-read and checked for conflicts inside the lock before committing. Never treat data read before acquiring the lock as if it were guaranteed to remain the latest state.

## 10. Do Not Bypass Locks on Secondary Read or Write Paths

Compliance evaluation requires listing every access path:

| Access Path | Lock Required? | How to Evaluate |
|---|---|---|
| Primary update API | Yes, exclusive | Verify lock acquired before read-modify-write and held through commit |
| Snapshot read API | Yes, shared or alternate snapshot mechanism | Verify reading follows the same protocol as writers |
| Index rebuild task | Yes if reading/writing shared state | Check lock scope and publish ordering |
| Backup job | Needs snapshot/lock or immutable version | Verify backup does not capture mid-transaction state |
| Maintenance CLI tool | Yes | Verify CLI uses the same lock path and protocol |
| Operational scripts | Yes if reading/writing active data | Verify scripts do not access directly bypassing locks |
| GC or cleanup | Needs coordination mechanism | Verify it does not delete files still referenced or used by writers |
| Reader reading only immutable files | May not need long-held lock | Needs generation/lease ensuring file is not yet cleaned up |

A process might be compliant in its primary API yet violate the protocol through a script modifying files directly, a backup job, or a legacy code path. Inventory every actor with read/write permissions on the directory, not only classes using `FileChannel`.

## 11. Lock Files and Atomic Replacement

If primary data is replaced via safe replace, lock a separate, stable file:

```text
store/
  records.bin
  records.lock
  .records.pending-xyz
```

Writers acquire `records.lock`, write the pending file, force, validate, and move pending to `records.bin`. Only after commit completes do they release the lock. Readers needing consistent data also acquire a shared lock on `records.lock`, or use immutable generations/manifests with leases.

Avoid:

- Acquiring a lock on `records.bin` and then renaming that file.
- Deleting `records.lock` when no running process is seen.
- Creating per-PID lock files so every process uses a separate file.
- Using one lock path for writers and another for readers.
- Releasing the lock right after move while related index or manifest updates remain.

If a transaction updates multiple files, hold the lock until all files and manifests are committed per protocol. Multiple individual atomic moves do not form an atomic transaction for the entire group.

## 12. Are Locks Advisory or Mandatory?

Locking behavior depends on the operating system, filesystem, and provider. On many Unix systems, file locks are advisory: only processes that actively check and acquire the same lock coordinate. Another process can still open and write the file without acquiring a lock.

Some environments have mandatory semantics or different access controls, but do not assume that behavior is portable. Even when an OS supports mandatory locking, exact behavior depends on filesystem type, open flags, and system configuration.

Therefore, locks should be treated as a contract among cooperating components. To strengthen compliance:

- Restrict directory write permissions to the proper service account.
- Do not grant direct write permissions to tools that do not adhere to the protocol.
- Centralize lock acquisition in a single storage coordinator layer.
- Require CLI, batch, backup, and GC tools to go through the same library or protocol.
- Record generations/checksums to detect out-of-protocol modifications.
- Audit OS permissions and access when stronger evidence is needed.

A file lock is not a security boundary. A process with file write permission can bypass locks if the filesystem does not enforce mandatory locking.

## 13. Process Crash, Lock Release, and Stale Lock Files

When a process terminates, the operating system typically releases file locks held by that process. The lock file on disk remains; this is normal and does not mean the lock is stuck.

Distinguish:

- **Held lock:** the OS/provider is actively managing a conflicting lock region.
- **Existing lock file:** merely the filename used as the lock target.
- **Unfinished transaction:** data may still require recovery even though the file lock has been released.

After a crash, another process can successfully acquire the lock, yet it must still check the journal, temp files, commit markers, and checksums before proceeding. A released lock does not imply transactional data is complete.

Never delete "stale" lock files based on PID or file age. A process might still be alive but slow, PIDs can be reused, and deleting/recreating the file causes processes to lock two different objects. Keep the lock file stable; rely on OS locks to detect contention and journal/transaction metadata to recover incomplete work.

## 14. Evaluating Process Locking Behavior

There is no portable Java API to list every process currently holding a lock on a file and confirm which processes follow the protocol. `FileLock.isValid()` describes only the lock object held by the current JVM. Thus, compliance evaluation must combine code inspection, behavioral testing, and operational observability.

A useful evaluation matrix:

| Criterion | Evidence to Collect | Signs of Non-Compliance |
|---|---|---|
| Same lock identity | Lock path configuration, file store, canonical location | Each process uses a different lock name or directory |
| Acquire before access | Traces/logs showing acquire before read/write | Reads or writes occur before acquire |
| Correct mode | Shared for compatible reads, exclusive for mutations | Readers and writers use incompatible regions/modes |
| Correct lock scope | Acquire/release timing spans the transaction | Lock released before commit completes |
| Contention handling | `lock`, `tryLock`, timeout/backoff, and exception handling | Ignoring errors or continuing without holding a lock |
| Lock release | `release`/channel close on all exit paths | Leaked channels or unbounded lock holds |
| No bypass paths | Inventory of APIs, CLIs, scripts, backups, GC | An actor writes directly without acquiring a lock |
| Recovery | Journal, generation, and checksums checked after crash | Process acquires lock and treats incomplete data as valid |
| Filesystem support | Testing on the actual local/network file store | Tested only on a dev machine differing from deployment |

Log transaction ID, process ID, host, lock key, mode, wait start time, acquire time, release time, and commit outcome. Logs aid behavioral analysis, though they do not replace OS-level evidence or controlled tests.

## 15. Testing with Multiple Independent Processes

Testing with multiple threads in the same JVM is insufficient to prove interprocess locking. It may only exercise `ReentrantLock` or trigger `OverlappingFileLockException`, which is a different mechanism from two JVMs contending via the operating system.

An interprocess test should:

1. Create a temporary directory on the target file store type.
2. Launch process A, instruct it to acquire an exclusive lock and hold it for a controlled duration.
3. Launch process B, calling `tryLock()` on the exact same lock path.
4. Verify B cannot acquire the lock while A holds it.
5. Have A release the lock or terminate.
6. Verify B can acquire the lock afterward.
7. Repeat with shared/shared and shared/exclusive if applicable.
8. Simulate crashing A while holding the lock, then verify another process can acquire the lock and recover data.

Do not use `sleep` as the sole synchronization mechanism. Use pipes, local sockets, dedicated marker files, or stdout so process A signals "lock acquired" and process B begins its test after that signal. Markers coordinate only the test; they do not replace the application's lock file.

### Scenarios to Verify

| Scenario | Expected Outcome |
|---|---|
| Two processes acquire exclusive lock | Only one process holds the lock at a time |
| Process A holds exclusive, B calls `tryLock` | B receives `null` or conflict result per provider |
| Two processes acquire shared lock | Both can hold concurrently if provider supports shared locks |
| Shared lock held, another process requests exclusive | Requesting process blocks or fails immediately with `tryLock` |
| A is killed while holding lock | OS releases lock when process exits; another process can acquire |
| Lock file still exists after A exits | Normal; must not be treated as a stale lock |
| Two processes use two different lock paths | Test must detect uncoordinated protocol |
| One process writes without acquiring lock | On advisory locks it may succeed; proves locks are not a security boundary |
| Region locks on two disjoint regions | Correct per requirements only if provider supports these semantics |
| Network filesystem disconnected | Failures and recovery must be defined by backend; do not assume local disk behavior |

## 16. Checking Errors and Timeouts on Lock Acquisition

Distinguish the following errors:

- `OverlappingFileLockException`: current JVM already holds an overlapping lock.
- `FileLockInterruptionException`: thread interrupted while waiting for lock.
- `AsynchronousCloseException`: channel closed while wait operation was pending.
- `NonReadableChannelException` or `NonWritableChannelException`: channel not opened in the right mode for the lock type.
- `IOException`: provider, filesystem, or device error.

Never catch all exceptions and treat them as "lock unavailable." When a lock cannot be acquired, abort the data operation or enter a bounded retry state.

A wait policy must specify:

- Maximum acquire deadline.
- Retry count and backoff.
- Behavior when the thread is interrupted.
- Metrics and logs for wait times.
- Caller response when the resource is busy.

With blocking `lock()`, a thread may wait excessively if the holder holds the lock too long. If the application has request deadlines, `tryLock()` in a backoff retry loop provides clearer wait bounds.

## 17. Filesystem and Deployment Environment Differences

Do not generalize results from one developer machine to every environment:

- Local NTFS, ext4, XFS, APFS, and other filesystems have different lock/rename semantics.
- NFS, SMB, and network filesystems may depend on protocol version, mount options, server, and client caching.
- Containers may share volumes across multiple containers; locks must work across the shared volume, not only within a single namespace.
- Synchronized volumes or cloud-mounted filesystems may not offer local-filesystem semantics.
- Custom Java providers may implement `FileLock` with specific limitations.

Document the test environment: OS, filesystem, mount options, volume type, JDK, provider, and container configuration. If the application deploys across multiple file store types, run the test matrix on every supported type.

If locking semantics on a network filesystem are too weak for correctness requirements, consider a centralized coordination service, database transactions, or a storage backend with explicit locking/transactional semantics.

## 18. Lock Compliance Evaluation Checklist

- Do all processes use the exact same stable lock file for the same resource?
- Is the lock file retained and never renamed/deleted during operation?
- Do all readers/writers/CLIs/backups/GC go through the same protocol?
- Do writers acquire an exclusive lock before reading the state to be updated?
- Do readers use shared locks or snapshots/generations with explicit rules?
- Are lock regions and byte offsets identical across processes?
- Is there an auxiliary JVM lock to prevent `OverlappingFileLockException` across threads?
- Are `null`, exceptions, and `isValid()` checked properly?
- Is the lock held through the end of commit and released on every exit path?
- Do you avoid using PID/timestamps or lock file existence as proof of locking?
- Have you tested with two separate JVMs on the actual deployment filesystem?
- Have you tested crashes, contention, shared/exclusive, and bypass scenarios?
- Is there journal/recovery handling for incomplete transactions after a process dies?
- Are metrics/logs sufficient to investigate wait times and conflicts?

## Conclusion

Evaluating interprocess lock compliance must rely on the protocol executed by all actors, not on whether a lock file exists. Use a separate, stable lock file, lock the proper region and mode, acquire the lock before read-modify-write, hold it through commit, and release via `FileLock`/channel. Supplement with an in-JVM lock because `FileLock` does not replace thread coordination and overlapping locks within the same JVM can throw `OverlappingFileLockException`. Finally, test using multiple independent processes on the actual deployment filesystem, since advisory semantics, shared locks, and region locks vary by platform. If uncooperative actors exist or the backend lacks required semantics, restrict access permissions or move to a stronger coordination mechanism.