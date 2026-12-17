# File Locks and File Access Hold Duration

When multiple threads or multiple processes read and update the same file concurrently, a coordination protocol is needed to avoid overwriting data, reading half-written state, or processing the same work multiple times. File locks provide a mechanism to lock a file or a byte region of a file. However, file locking has operating-system-specific scope and semantics; it does not automatically replace in-JVM locks, transactions, or mechanisms guaranteeing that data has been written durably.

Lock hold duration is also part of the resource budget. Holding a lock too long forces other processes to wait, increases latency, increases the number of open file descriptors, and can cause task queues to back up. In the **RUNTIME_RESOURCE_MANAGEMENT** module, you must design lock acquisition/release, wait times, hold times, and behavior on timeouts, errors, or abnormal process termination.

## 1. What Problem Do File Locks Solve?

A file lock is a coordination mechanism so participants obey the same file access rules. For example:

- One process updates a configuration file while another process reads it.
- Multiple instances write to a shared state or checkpoint file.
- Multiple workers compete to claim an input file for processing.
- A program needs to protect a data region updated across multiple steps.
- A process needs to prevent two concurrent runs from writing to the same output file simultaneously.

Locks determine which party has permission to perform an operation during a given window. They do not guarantee file content validity, automatically roll back on process crash, or ensure data has been flushed to the storage device.

To use file locks effectively, all participating components must follow the same protocol: the same lock file or byte region, the same read/write rules, and the same handling when a lock cannot be acquired.

## 2. FileLock in Java NIO

Java NIO provides `FileChannel` and `FileLock` in the `java.nio.channels` package. `FileChannel` offers the main methods:

- `lock()`: waits to acquire an exclusive lock on the entire file.
- `lock(position, size, shared)`: waits to acquire a lock on a byte region, requesting either shared or exclusive mode.
- `tryLock()`: attempts to acquire an exclusive lock without waiting.
- `tryLock(position, size, shared)`: attempts to acquire a lock on a byte region without waiting.

Basic example:

~~~java
Path path = Path.of("/var/app/data/state.lock");

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    updateProtectedFile();
}
~~~

The `FileChannel` is opened for writing because the example acquires an exclusive lock. When the try-with-resources block exits, `FileLock` is released and then the channel is closed. If a lock is needed purely for coordination, the lock file can be a separate file containing no business data.

Ensure the parent directory is created before opening the file. The application user's permissions must allow creating/opening the lock file.

## 3. Exclusive Locks and Shared Locks

`FileLock` has two modes:

- **Exclusive lock:** only one party is granted a compatible lock to update the protected region.
- **Shared lock:** multiple parties can simultaneously hold shared locks on that region; an exclusive lock conflicts with a shared lock.

Example requesting a shared lock for the beginning of a file:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ);
     FileLock lock = channel.lock(0, 4096, true)) {

    readProtectedHeader(channel);
}
~~~

Example requesting an exclusive lock for the same region:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock(0, 4096, false)) {

    updateProtectedHeader(channel);
}
~~~

A shared lock requires a channel opened for reading; an exclusive lock requires a channel opened for writing. The operating system or filesystem may not support shared locks exactly as requested. Some platforms may grant an exclusive lock instead of a shared lock; check the actual mode via `FileLock.isShared()` if the granted mode matters to the application.

Do not assume shared locks always allow parallel reads on all filesystems. Test on the exact operating system, filesystem, and mount options used in deployment.

## 4. Whole-File Locks and Byte-Range Locks

`FileChannel.lock()` with no arguments requests an exclusive lock for the entire file. The overload taking `position` and `size` locks a byte range:

~~~java
FileLock lock = channel.lock(position, size, shared);
~~~

The locked region starts at `position` with length `size`. Overlapping locks can conflict according to OS and JVM semantics.

Range locks are useful when a file contains many independent records and the application has an explicit partitioning protocol. However, they complicate the design:

- All parties must compute identical offsets and lengths.
- Records can change size, invalidating lock regions.
- Shared metadata at the start/end of the file may still require a separate lock.
- Acquisition ordering across multiple regions must be consistent to avoid application-level deadlocks.

Do not use byte-range locks as an automatic way to turn a file into a database. If record updates require indexing, checksums, journaling, and crash recovery, design a complete file format and write protocol.

## 5. File Locks Do Not Replace Locks Between Threads in the Same JVM

A critical point in Java: file locks are held on behalf of the entire JVM, not an individual thread. `FileLock` is not a suitable tool for coordinating threads within the same JVM.

If one thread in the JVM already holds a lock on a file region, another thread in the same JVM requesting an overlapping region can receive `OverlappingFileLockException` rather than waiting for the first thread to release the lock.

Therefore, when coordination is needed both across multiple processes and across multiple threads within one process, you typically must combine:

1. `ReentrantLock` or `synchronized` to serialize threads within the same JVM.
2. `FileLock` to coordinate with other processes.

All code paths in the same JVM must share the same local lock mechanism for the same file or data region. If one component bypasses the local lock and calls `FileChannel.lock()` directly, it can trigger `OverlappingFileLockException`.

Do not catch `OverlappingFileLockException` and treat it like an ordinary I/O error. It signals that an overlapping lock is already held within the JVM; determine whether that is expected contention or a protocol bug.

## 6. Advisory Locks and Process Cooperation Requirements

On many operating systems, file locks are advisory locks: the OS tracks the lock, yet another program can still read or write the file if it does not check and obey the lock. Some systems have mandatory locking or specific semantics.

Consequently, a file lock is not a security boundary. It does not stop an arbitrary program from opening the file and modifying data if that program does not participate in the locking protocol.

When multiple applications manipulate a file, specify:

- Whether every reader/writer must acquire the lock.
- Whether readers use shared or exclusive locks.
- Whether writers must acquire an exclusive lock.
- Which lock file or byte region represents the resource.
- Whether to wait, retry, return an error, or skip work when the lock cannot be acquired.
- How to handle process crashes or partially written data.

If only a subset of programs uses the lock, the rest can still corrupt the data.

## 7. Blocking Lock vs. tryLock

`lock()` is a blocking operation: the thread waits until the lock can be granted or an error/interrupt occurs. If the holder fails to release, the caller can wait indefinitely.

`tryLock()` attempts to acquire the lock immediately and returns:

- `FileLock` if acquired.
- `null` if a compatible lock is not currently available.
- `OverlappingFileLockException` if the current JVM already holds an overlapping lock.
- `IOException` or a related exception if the filesystem/channel encounters an error.

`tryLock()` does not implement a timeout itself; it merely avoids blocking in a single call. To enforce a timeout, the application must manage a deadline, retry with bounded waits, and handle interruption.

Do not use a tight retry loop because it causes busy-spinning and consumes CPU. Use short backoff or bounded park/sleep, checking the deadline and interrupt status on each iteration.

## 8. Example: Acquiring a Lock with a Timeout and Local Lock

The following example illustrates a protocol combining an in-JVM `ReentrantLock` with an inter-process `FileLock`. All code in the JVM must use the same `localGate` for that `lockPath`.

~~~java
@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}

static boolean runWithFileLock(
        Path lockPath,
        ReentrantLock localGate,
        Duration timeout,
        IOAction action) throws IOException, InterruptedException {

    long budgetNanos = timeout.toNanos();
    if (budgetNanos <= 0) {
        throw new IllegalArgumentException("timeout must be positive");
    }

    long started = System.nanoTime();

    boolean localAcquired;
    try {
        localAcquired = localGate.tryLock(
                budgetNanos,
                TimeUnit.NANOSECONDS
        );
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw interrupted;
    }

    if (!localAcquired) {
        return false;
    }

    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        FileLock acquired = null;

        while (acquired == null) {
            long elapsed = System.nanoTime() - started;
            long remaining = budgetNanos - elapsed;
            if (remaining <= 0) {
                return false;
            }

            try {
                acquired = channel.tryLock();
            } catch (OverlappingFileLockException localConflict) {
                // Another component in the JVM may hold this lock region.
                // All normal callers must go through the shared localGate.
            }

            if (acquired == null) {
                long pause = Math.min(
                        remaining,
                        TimeUnit.MILLISECONDS.toNanos(10)
                );
                LockSupport.parkNanos(pause);

                if (Thread.interrupted()) {
                    Thread.currentThread().interrupt();
                    throw new InterruptedException("Interrupted waiting for file lock");
                }
            }
        }

        try (FileLock held = acquired) {
            action.run();
            return true;
        }
    } finally {
        localGate.unlock();
    }
}
~~~

The example omits imports. Types used include `FileChannel`, `FileLock`, `OverlappingFileLockException`, `ReentrantLock`, `Duration`, `TimeUnit`, `LockSupport`, and `StandardOpenOption`. The parent directory of `lockPath` must exist.

The method returns `true` if `action` ran while holding both the local lock and the file lock; it returns `false` if the timeout expired. If `action` throws `IOException`, the error propagates to the caller. If the thread is interrupted while waiting, the method restores the interrupt flag and throws `InterruptedException`.

The example uses a pause of up to 10 ms between attempts to avoid busy-spinning. This value is illustrative; adjust it according to target latency and filesystem characteristics. The timeout is measured from before acquiring `localGate`, so it covers both in-JVM thread wait time and file lock wait time.

This is an illustrative pattern for a simple protocol. The application must manage `localGate` lifecycles per `lockPath` rather than creating a new `ReentrantLock` on every call. A local lock registry must not grow unboundedly with dynamic paths; bound the set of lockable files or manage entry eviction safely.

Do not call `runWithFileLock` nested for the same `lockPath` from inside `action`. `ReentrantLock` allows the same thread to re-acquire `localGate`, but `FileLock` is not reentrant; the second file lock acquisition can encounter `OverlappingFileLockException` and wait until timeout while the same thread still holds the first lock.

## 9. Lock Wait Time and Lock Hold Time Are Different Metrics

Separate these two durations:

- **Lock wait time:** from requesting the lock until the lock is granted.
- **Lock hold time:** from when the lock is granted until the lock is released.

High wait time indicates contention or holders keeping locks for long periods. High hold time indicates long critical sections, slow I/O, or code failing to release on time.

For example, an operation with a 2-second wait time and 5 ms hold time reflects queuing before execution. An operation with a 1 ms wait time and 4-second hold time shows the holder is keeping the lock too long.

Do not merge both metrics into a single duration. They lead to different investigation paths.

## 10. Measuring Duration with a Monotonic Clock

In Java, use `System.nanoTime()` to measure duration. Do not use `System.currentTimeMillis()` because the wall clock can be adjusted by time synchronization or system administration.

Example:

~~~java
long waitStarted = System.nanoTime();
FileLock lock = channel.lock();
long acquiredAt = System.nanoTime();

try {
    updateFile();
} finally {
    try {
        lock.release();
    } finally {
        long releasedAt = System.nanoTime();

        waitTimer.record(
                acquiredAt - waitStarted,
                TimeUnit.NANOSECONDS
        );
        holdTimer.record(
                releasedAt - acquiredAt,
                TimeUnit.NANOSECONDS
        );
    }
}
~~~

The example uses `lock()`, so it could wait indefinitely without a timeout. Nested `finally` blocks ensure metrics are still recorded even if `release()` throws `IOException`.

Record histograms for wait time and hold time to inspect p50/p95/p99 rather than relying solely on averages. A few very long lock holds can spike tail latency even when the mean remains low.

## 11. Keeping the Critical Section Short

Once the lock is acquired, perform only the work that needs protection. Avoid holding a lock while:

- Waiting for user input or confirmation.
- Calling HTTP/databases unrelated to the file protocol.
- Waiting on another `Future` or callback.
- Performing heavy computation that does not need to read/write the protected region.
- Retrying a dependency indefinitely.
- Compressing or decompressing large files if protecting the entire process is unnecessary.

However, do not shorten the critical section by moving reads/writes that require protection outside the lock. Identify the invariant: if an entire read-modify-write sequence must not be interleaved, the lock must cover that sequence.

A useful pattern is preparing data outside the lock, acquiring the lock to check a version and commit a brief change, and then releasing. This is safe only if there is a version/checksum or mechanism to detect whether data changed during preparation.

## 12. Separate Lock File vs. Locking the Data File Directly

Two common approaches:

**Locking the data file directly:** the process opens the data file and locks the corresponding region. This ties the lock to the open file, which can become complicated if the application replaces the file via rename or atomic move.

**Using a separate lock file:** the process locks a stable file such as `state.lock` and then reads/writes another data file. This is useful when the data file is written to a temporary file and replaced via atomic move.

With the separate lock file pattern, every process must use the exact same lock file. Do not delete and recreate the lock file while another process might hold the lock. On systems using inode/file identity, replacing the lock file via rename or delete/recreate can cause two processes to lock two different file objects despite having the same pathname.

A lock file may continue to exist after all processes have released the lock. The file's existence does not mean the lock is held; lock state is managed by the OS. Do not delete a lock file merely because you assume it is "stale" based on modification time.

On local filesystems, when a process exits or the OS closes the process's handles, locks held by the process are normally released by the OS; the lock file on disk may remain. With network filesystems, test lock recovery after client/server restarts and network partitions under your actual configuration.

## 13. File Locks and Atomic File Replacement

A safe file update flow often combines a lock, temporary file, flush, and atomic move:

1. Acquire the stable lock for the resource.
2. Read the current state.
3. Build the new content in a temporary file on the same filesystem.
4. Write all data and check for errors.
5. Call `FileChannel.force(true)` if durability is required and supported by the API/filesystem.
6. Replace the target file via move with `ATOMIC_MOVE` if supported by the filesystem.
7. Release the lock.

Atomic move prevents readers from observing a half-written target file under supported filesystem conditions. It does not replace locking if multiple writers can compute and commit based on the same stale version.

If `ATOMIC_MOVE` is unsupported, the application must define a fallback and accept the corresponding semantics. Also consider directory metadata synchronization and power-loss durability according to storage system requirements.

## 14. File Locks Do Not Guarantee Durability

Locks only coordinate access rights. They do not guarantee written bytes have reached the storage device or will survive power loss.

Operations to distinguish:

- `FileChannel.write()`: writes data through the channel.
- `FileChannel.force(metadata)`: requests flushing file updates to the storage device per the API contract.
- `FileLock.release()`: releases lock ownership.
- `FileChannel.close()`: closes the channel and releases locks held by that channel.
- Atomic move: replaces the filename per filesystem semantics.

Step ordering depends on the protocol. For example, do not release the lock before commit completes if another process could read the new state immediately after lock release. If durability is needed, define precisely when data is forced and when readers are permitted to observe the new version.

## 15. Lock Lifetime Tied to FileLock and FileChannel

`FileLock` can be released explicitly via `release()` or automatically when the channel closes. Using try-with-resources reduces the risk of forgetting to release:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    performCriticalFileUpdate();
}
~~~

When the block exits, resources close in reverse order: `FileLock` first, then `FileChannel`. If the channel is closed, locks held by that channel are also released.

Do not store `FileLock` in a global field and let the channel close. Do not share `FileLock` across multiple components without an explicit release convention. A `FileLock` should not outlive the channel that owns it.

If the channel is closed asynchronously or the thread waiting on the lock is interrupted, exceptions such as `AsynchronousCloseException` or `ClosedByInterruptException` can occur depending on the scenario. Treat them as error exits and never assume the lock was granted.

## 16. Interruption and Cancellation While Waiting for a Lock

A thread can be interrupted while waiting in `FileChannel.lock()`. With a blocking lock, interruption can close the channel and throw `ClosedByInterruptException`. Closing the channel can also cause another thread waiting on a channel operation to receive `AsynchronousCloseException`.

For `tryLock` polling, the application checks interrupts between attempts and stops waiting. Restore the interrupt flag if `Thread.interrupted()` was used to read and clear the flag.

Do not swallow interrupts and keep retrying indefinitely. Cancellation must make the task stop waiting for the lock, release the local lock if acquired, and avoid leaving file descriptors or permits held.

## 17. Deadlocks When Acquiring Multiple Locks

If a task needs to lock multiple files, two processes can acquire them in different orders:

- Process A locks file X and waits for file Y.
- Process B locks file Y and waits for file X.

Both wait and neither can make progress.

A common rule is ordering locks by a stable order, such as canonical path or resource ID, so every process acquires them in the same order. If the next lock cannot be acquired within a deadline, release already-held locks in reverse order and retry with backoff.

Do not hold the first lock indefinitely while waiting for the second lock. Record wait times per lock to identify wait chains.

## 18. Locks on Network Filesystems and Containers

File lock semantics can vary by filesystem, mount options, protocol, and server configuration. With NFS, SMB, or network-mounted storage, check:

- Whether locks are propagated across clients/hosts.
- How server restarts or network partitions affect locks.
- Whether caching and attribute consistency can cause readers to see stale data.
- What semantics atomic move and `force` have on that filesystem.
- Whether multiple containers truly mount the same file object or separate copies.
- Whether UID/GID and write permissions are consistent across containers.

Do not assume local-disk file lock behavior matches a shared volume. Run integration tests on the exact storage type production will use. If distributed coordination with leases, fencing tokens, and failure detection is required, consider a dedicated coordination system; file locks on network filesystems do not provide all of those semantics automatically.

## 19. File Descriptors and Lock Hold Costs

To hold a `FileLock`, the application typically must keep a `FileChannel` open. A channel is bound to an OS file descriptor or handle. Opening channels for many locks and forgetting to close them causes descriptor counts to grow and eventually fail with errors like `"Too many open files"`.

Monitor:

- Open file descriptors/handles of the process.
- Active lock count.
- Successful acquisitions and timeouts.
- Lock wait/hold duration.
- Open channels per component.
- Open, lock, release, and close errors.
- Tasks waiting on locks.

Do not keep a dedicated channel per request without a reason. You can use a stable lock file while opening the channel within the operation's scope and closing it after release. If reusing a channel, manage thread safety and lifecycle explicitly.

## 20. Observing Contention and Setting Alerts

A file-lock dashboard might include:

| Metric | Type | Meaning |
|---|---|---|
| `file_lock_acquire_total` | Counter | Successful lock acquisitions |
| `file_lock_timeout_total` | Counter | Deadline expirations while waiting |
| `file_lock_wait_seconds` | Histogram | Lock wait duration |
| `file_lock_hold_seconds` | Histogram | Lock hold duration |
| `file_lock_active` | Gauge | Locks currently tracked by the application |
| `file_lock_failure_total` | Counter | Acquire/release errors |
| `open_file_descriptors` | Gauge | Currently open descriptors |

Metric names are suggestions; follow the naming convention of your existing monitoring system. Labels should have low cardinality such as `service`, `lock_name`, or `operation`. Do not put dynamic full file paths, user IDs, or request IDs into labels if they create unbounded time series.

Consider alerting when:

- p95/p99 lock wait exceeds the latency budget.
- Hold time increases continuously compared to baseline.
- Timeouts or acquisition failures occur abnormally.
- Active locks do not drop after the workload finishes.
- File descriptors climb steadily and fail to return to baseline.
- Task queue waiting on locks grows alongside request latency.

A single long lock hold may be valid for a large file; thresholds should reflect operation type and SLOs. Log lock name, process/instance, operation, wait time, hold time, and outcome for investigation.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `FileLock` to synchronize threads in the same JVM | `OverlappingFileLockException` or races if code skips shared protocol | Use `ReentrantLock`/`synchronized` with `FileLock` when cross-process coordination is needed |
| Using `lock()` without a timeout | Thread can wait indefinitely | Use `tryLock` with deadline and cancellation |
| Retrying `tryLock` continuously | Busy-spin, high CPU | Bounded backoff/park |
| Holding locks while calling slow dependencies | Hold time and tail latency spike | Narrow critical section if invariants allow |
| Not releasing on exceptions | Lock/channel held too long | try-with-resources and `finally` |
| Only one writer obeys the lock | Other processes can still write the file | Put all readers/writers on the same protocol |
| Deleting the lock file while another process is running | Processes may lock different file objects | Keep the lock file stable |
| Confusing file locks with durability | Data may not be forced before lock release | Design flush/force/atomic move separately |
| Using local filesystem tests to draw conclusions about NFS/SMB | Production has different semantics | Test on actual storage |
| Opening a channel per task without closing | File descriptors grow steadily | Scope channel lifecycle and measure open handles |

## 22. File Lock Implementation Workflow

1. **Identify the invariant:** what data or file region needs protection?
2. **Choose lock identity:** the data file or a separate stable lock file?
3. **Choose scope:** whole file or byte range; shared or exclusive?
4. **Coordinate inside the JVM:** use a shared local lock for all threads accessing the same lock identity.
5. **Coordinate across processes:** use `FileLock` and verify filesystem semantics.
6. **Set timeouts:** use a deadline based on `System.nanoTime()`, handle interrupts, and retry with backoff.
7. **Keep critical sections short:** protect only operations needed for the invariant.
8. **Commit data:** define write, force, and atomic move per durability requirements.
9. **Release and close:** ensure `FileLock` and `FileChannel` are released on every path.
10. **Instrument:** measure wait time, hold time, active locks, timeouts, and file descriptors.
11. **Test:** multi-thread, multi-process, crashes, cancellation, timeouts, and network storage.
12. **Rehearse recovery:** verify another process can acquire the lock after the holder releases or exits.

## 23. Review Checklist

- [ ] Documented the invariant protected by the file lock.
- [ ] Specified shared vs. exclusive lock and byte range.
- [ ] Distinguished in-JVM locking from inter-process locking.
- [ ] All threads in the JVM share a local lock for the same resource.
- [ ] All participating processes obey the same lock protocol.
- [ ] Timeouts or deadlines exist for waiting on locks.
- [ ] Retries use backoff, check interrupts, and do not busy-spin.
- [ ] Critical sections contain no unprotected/unrelated work.
- [ ] `FileLock` is released and `FileChannel` is closed on every path.
- [ ] Lock file is stable and not deleted/recreated while contenders exist.
- [ ] Write/force/atomic-move workflow is in place if durability is required.
- [ ] Verified production filesystem semantics, including network mounts if any.
- [ ] Separate metrics exist for wait time, hold time, timeouts, and file descriptors.
- [ ] Tested concurrent access, rejection, cancellation, crashes, and recovery.

File locks help multiple processes coordinate access to shared data, but are effective only when all parties follow the same protocol. Combine local locks for in-JVM threads with `FileLock` for other processes, enforce timeouts, and keep critical sections short. Measure lock wait time and hold time separately, and manage `FileChannel` as a file descriptor with a finite lifecycle. This reduces contention, prevents unintended lock retention, and keeps file I/O stable under concurrent load.
