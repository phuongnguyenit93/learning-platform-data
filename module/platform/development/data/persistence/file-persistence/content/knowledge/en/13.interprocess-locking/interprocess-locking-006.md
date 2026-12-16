# Handling Overlapping Lock Regions Within the Same JVM

Java NIO provides `FileChannel.lock()` and `tryLock()` to coordinate file access across processes. However, `FileLock` is not a per-thread lock within a single JVM. File locks are managed on behalf of the entire JVM. If one thread already holds a lock region and another thread in the same JVM requests an overlapping region, the call may throw `OverlappingFileLockException` rather than waiting like an ordinary thread lock.

This often surprises developers when each repository opens its own `FileChannel` or each update creates a new `FileLock` object. Even if two threads use two separate channels, the JVM still detects that they are requesting overlapping locks on the same file. The proper handling is to coordinate threads within the JVM first, and only then acquire the OS lock to coordinate with other processes.

This lesson explains lock-region semantics, causes of `OverlappingFileLockException`, how to combine `ReentrantLock` with `FileLock`, managing whole-file or byte-range locks, and common pitfalls with `tryLock`, shared locks, nested locks, and atomic replacement. The goal is for every data region to be protected by a unified locking protocol both within the JVM and across processes.

## 1. `FileLock` Is Managed at the JVM Scope

`FileLock` represents a lock on a byte region of a file. The operating system or filesystem implements the underlying locking mechanism, while Java tracks the locks held by the JVM process.

A key rule in the Java NIO contract:

- File locks are held on behalf of the entire JVM, not just the thread that called `lock()`.
- `FileLock` is not suitable for coordinating multiple threads within the same JVM.
- If the requested region overlaps a lock already held by the JVM, Java may throw `OverlappingFileLockException`.
- If another thread in the same JVM is already waiting to acquire a lock on an overlapping region, another request may also throw `OverlappingFileLockException`.
- For conflicts caused by another process holding the lock, `lock()` typically waits until the lock is released; `tryLock()` may return `null`.

Therefore, never use `FileChannel.lock()` by itself as if it were `synchronized` or `ReentrantLock`. Use an in-JVM lock to coordinate threads, then use `FileLock` to coordinate with other processes.

## 2. Example Producing `OverlappingFileLockException`

Suppose two threads open the same lock file and both request a whole-file lock:

```java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void acquire(Path lockPath) throws Exception {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        performCriticalWork();
    }
}
```

If thread A holds the lock, thread B calls `acquire()` on the same lock file. Even though B creates a different `FileChannel`, the lock request overlaps the lock held by the JVM. Instead of waiting on A like `ReentrantLock`, B may receive `OverlappingFileLockException`.

Do not fix this by catching the exception and immediately retrying `lock()` in a tight loop. The lock in the JVM has not been released; continuous retries burn CPU and mask a design flaw. Place a thread-level lock before the FileLock call so thread B waits properly.

## 3. A Lock Region Is a Byte Interval

Positional methods on `FileChannel` take a starting position and a lock region size:

```java
FileLock lock = channel.lock(position, size, shared);
FileLock lock = channel.tryLock(position, size, shared);
```

A lock region is modeled as a byte interval starting at `position` with `size` bytes. Using half-open interval notation, we write `[start, end)` with `end = start + size`.

In the `FileChannel.lock(position, size, ...)` and `tryLock(...)` APIs, `size == 0` means the lock region extends from `position` to the end of the file, even if the file grows or shrinks later. `channel.lock()` is equivalent to requesting a lock over the entire file region. When building a range registry, represent a zero-size region as an interval open to EOF rather than treating it as an empty region.

Two regions `[aStart, aEnd)` and `[bStart, bEnd)` overlap when:

\[
aStart < bEnd \quad \text{and} \quad bStart < aEnd
\]

Examples:

| Region A | Region B | Result |
|---|---|---|
| `[0, 100)` | `[50, 150)` | Overlaps from byte 50 to 99 |
| `[0, 100)` | `[100, 200)` | Non-overlapping; adjacent at byte 100 |
| `[20, 40)` | `[25, 30)` | B lies completely inside A |
| `[100, 200)` | `[0, 100)` | Non-overlapping |
| `[0, 100)` | `[0, 100)` | Identical region |

When computing `end`, check for integer overflow. Do not compute `start + size` without validation if values can come from external input. Use `Math.addExact(start, size)` to detect overflow.

## 4. `lock()` and `tryLock()` Handle Conflicts Differently

| Scenario | `FileChannel.lock(...)` | `FileChannel.tryLock(...)` |
|---|---|---|
| Region locked by another process | Waits until lock can be acquired or interrupted/channel closed | Returns `null` if lock cannot be acquired immediately |
| Region overlaps a lock in the same JVM | Throws `OverlappingFileLockException` | May also throw `OverlappingFileLockException` |
| No conflict | Returns `FileLock` | Returns `FileLock` |
| I/O error or invalid channel | Throws appropriate exception | Throws appropriate exception |

`tryLock()` is not a way to dodge `OverlappingFileLockException`. It only avoids blocking on OS-level lock contention; lock-region conflicts managed by the JVM still require in-process coordination.

If `tryLock()` returns `null`, the application can wait using a bounded retry policy, apply backoff, or return busy to the caller. If `OverlappingFileLockException` is thrown, first inspect the in-JVM lock registry, region scopes, and whether any thread is already waiting on the same region.

## 5. Fundamental Solution: In-JVM Lock First, FileLock Second

With one lock file per logical file, a simple and safe approach is a shared `ReentrantLock` within the JVM. Each thread must acquire the local lock before opening the channel and calling `FileChannel.lock()`.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class FileLockCoordinator {
    @FunctionalInterface
    interface IOAction<T> {
        T run() throws IOException;
    }

    private final ConcurrentMap<Path, ReentrantLock> localLocks =
            new ConcurrentHashMap<>();

    <T> T withExclusiveLock(Path stableLockFile, IOAction<T> action)
            throws IOException {
        Path key = stableLockFile.toAbsolutePath().normalize();
        ReentrantLock local = localLocks.computeIfAbsent(
                key, ignored -> new ReentrantLock());

        if (local.isHeldByCurrentThread()) {
            throw new IllegalStateException(
                    "Nested acquisition for the same file is not supported");
        }

        try {
            local.lockInterruptibly();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while waiting for local lock",
                    interrupted);
        }

        try {
            Path parent = key.getParent();
            if (parent != null) {
                Files.createDirectories(parent);
            }

            try (FileChannel channel = FileChannel.open(
                    key,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock ignored = channel.lock()) {
                return action.run();
            }
        } finally {
            local.unlock();
        }
    }
}
```

In this example:

1. `localLocks` maps a lock-file key to a `ReentrantLock`.
2. Threads sharing the same key wait on each other inside the JVM.
3. Only the thread holding the local lock opens the channel and requests `FileLock`.
4. `FileChannel.lock()` coordinates with other processes using the same lock file.
5. When the action finishes, `FileLock` is released and the channel closes; then the local lock is released.

`FileLockCoordinator` must be a JVM-wide shared object, such as a singleton injected into repositories. If each repository creates its own coordinator, each instance has its own map and overlapping errors can still occur.

The map in this example retains one `ReentrantLock` per key and does not automatically evict entries. This suits a bounded set of lock files. If the application creates locks for many dynamic filenames, use a reference-counted registry or lock striping. Do not remove an entry right after `unlock()` without accounting for waiters, because a waiting thread may still hold a reference to the old lock.

In the example, the key only undergoes `toAbsolutePath().normalize()`. That is syntactic normalization and does not resolve symbolic links or all filesystem aliases. Applications must supply a stable lock path canonicalized according to the storage root's policy. The lock file must remain stable and not be deleted/recreated while processes are coordinating.

## 6. Why Lock a Stable Lock File?

If data is updated by writing a temporary file and atomically replacing the target, do not hold `FileLock` on the data file being replaced. The open channel may continue referencing the old file object while the pathname now points to a new file object. Another process opening the target name may lock the new object and fail to conflict with the lock on the old object.

Instead, use a separate lock file with a stable name:

```text
data/
├── state.bin
├── state.bin.tmp-...
└── .locks/
    └── state.bin.lock
```

`state.bin` can be replaced; `state.bin.lock` represents the logical slot and is not renamed during updates. All processes must use the same mapping rule from data file to lock file.

Do not delete the lock file right after releasing the lock. If one process still holds a handle to the old file object while another deletes and recreates the same name, two processes may lock two different file objects. Lock files should persist long-term; cleaning them up requires a maintenance procedure when no processes are certainly using them.

## 7. Should Local Lock Scope Be Whole-File or Per-Region?

There are two common options:

| Strategy | How It Works | Trade-off |
|---|---|---|
| One local lock for the entire file | All operations on the same file serialize within the JVM | Simple, easy to verify; unrelated byte regions also wait |
| Local range-lock manager | Tracks active regions and blocks only overlapping regions | Increases concurrency; requires managing intervals, waiters, shared/exclusive, and complex lifecycles |

If operation counts are low or files are small, whole-file locking is usually the right choice. If many threads update independent records in a large file, a range-lock manager can allow non-overlapping regions to run in parallel.

Crucially, the local coordinator must prevent two `FileChannel.lock` calls in the same JVM from requesting overlapping regions simultaneously. You cannot expect the OS to turn those calls into threads waiting politely for one another.

## 8. Coordinating Lock Regions with Intervals

A range-lock manager must track at least:

- File identity or canonical lock key.
- `position` and `size` of each request.
- Lock mode: shared or exclusive.
- Threads currently holding regions and waiting threads.
- Cancellation or interruption status of waiters.
- The corresponding OS-level `FileLock`.

With exclusive locks, two overlapping regions cannot be held simultaneously. With shared locks, multiple processes at the filesystem level can read a region concurrently if supported by the provider; however, within the same JVM, each reader should not invoke its own overlapping `FileChannel.lock(..., true)`. The JVM may throw `OverlappingFileLockException` even when both requests are shared.

If high read concurrency within the same JVM is needed, an advanced design can hold **one** shared `FileLock` for the region and use an in-JVM reader counter so multiple threads share read access under a local `ReadWriteLock`. Only the first reader acquires the OS lock; the last reader leaving the region releases `FileLock`. This approach is more complex and must carefully handle waiting writers, lock upgrades/downgrades, and cancellation.

For applications that do not need high read concurrency, serializing all overlapping lock requests with one `ReentrantLock` per file is much easier to verify.

## 9. Safely Checking Whether Two Regions Overlap

An interval overlap check can be written as:

```java
static boolean overlaps(long aPosition, long aSize,
                        long bPosition, long bSize) {
    if (aPosition < 0 || bPosition < 0 || aSize < 0 || bSize < 0) {
        throw new IllegalArgumentException("Invalid lock region");
    }

    // Per FileChannel, size == 0 means locking from position to EOF.
    long aEnd = aSize == 0 ? Long.MAX_VALUE : Math.addExact(aPosition, aSize);
    long bEnd = bSize == 0 ? Long.MAX_VALUE : Math.addExact(bPosition, bSize);
    return aPosition < bEnd && bPosition < aEnd;
}
```

The function uses `Math.addExact` to avoid silently wrapping when addition overflows `long`. For `size == 0`, it uses `Long.MAX_VALUE` as an open-ended approximation in the registry's interval model. If an application has its own file size or byte-region conventions, preserve the API's EOF semantics when converting requests into lock keys.

Examples:

```java
overlaps(0, 100, 50, 20);   // true: [0,100) and [50,70)
overlaps(0, 100, 100, 50);  // false: adjacent regions only
overlaps(10, 10, 12, 2);    // true: second region lies inside first
```

This function only determines the relationship between two regions; it does not resolve contention by itself. The registry must perform the check and registration inside a single critical section so two threads do not both observe "no conflicting region" and register simultaneously.

## 10. Avoiding Nested FileLock on the Same Region

`ReentrantLock` lets the same thread re-acquire a lock it already holds. That does not make `FileLock` reentrant. If a method holding a FileLock calls another method that opens a channel and requests a FileLock on an overlapping region, the JVM may throw `OverlappingFileLockException`.

Erroneous scenario example:

```java
withFileLock(lockPath, () -> {
    updateHeader();
    updateRecord(); // This method calls withFileLock(lockPath, ...) again
});
```

Design two API layers instead:

- Public methods that acquire the lock and open the transaction, such as `withFileLock(...)`.
- Private methods that execute work when the caller already holds the lock, such as `updateRecordWhileLocked(...)`.

Do not open another channel and re-acquire the same FileLock inside an already-locked region. If operations must nest, pass a context/guard representing current lock ownership or invoke `...WhileLocked` helpers.

## 11. Using `tryLock()` with Local Coordination

To avoid blocking forever when another process holds the lock, acquire the local lock first and then call `tryLock()`:

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {
    FileLock fileLock = channel.tryLock();
    if (fileLock == null) {
        return LockResult.BUSY;
    }

    try (FileLock acquired = fileLock) {
        performCriticalWork();
        return LockResult.ACQUIRED;
    }
}
```

This snippet assumes the caller already holds the corresponding `ReentrantLock`. Without the local lock, two threads in the same JVM can still hit `OverlappingFileLockException` instead of one thread receiving `BUSY`.

When `tryLock()` returns `null`, it signals the lock could not be acquired immediately, usually because another process holds the region. When `OverlappingFileLockException` is thrown, treat it as an internal JVM conflict: there is an uncoordinated overlapping lock or waiter. These two outcomes require different handling.

If retrying, use bounded backoff and a deadline. Do not loop infinitely or spin tightly because doing so causes starvation and high CPU usage.

## 12. Shared Locks Do Not Eliminate In-JVM Conflicts

`FileChannel.lock(position, size, true)` requests a shared lock. If supported by the filesystem, multiple processes can hold shared locks concurrently and writers needing exclusive locks must wait. If shared locks are unsupported, the provider may convert the request to exclusive; use `FileLock.isShared()` to inspect the actual lock type.

Within the same JVM, do not assume multiple threads can freely create separate overlapping shared `FileLock`s. Locks are managed at the JVM scope, so another overlapping request can still throw `OverlappingFileLockException`. If multiple concurrent readers are needed, use local read/write coordination sharing a single OS-level shared lock across the reader group, or accept serialization within the JVM.

Do not use `ReentrantReadWriteLock` in a way where every reader calls its own `channel.lock(..., true)` on the same region. That merely lets multiple threads pass the local read lock only to issue multiple overlapping OS lock requests within the JVM.

## 13. Non-Overlapping Region Locks Can Run in Parallel

If an application manages a range-lock manager properly, two non-overlapping regions can be locked independently:

```text
File data.bin

byte 0                100               200
    |------------------|------------------|
        Region A             Region B
        [0,100)              [100,200)
```

For example, thread A updates a record at bytes `[0, 100)`, while thread B updates a record at bytes `[100, 200)`. The two regions are merely adjacent and do not overlap. The filesystem may allow two separate `FileLock`s on these regions, though the application must still verify that record structures, checksums, headers, and indexes create no shared dependencies.

If every update replaces the entire snapshot via atomic move, locking a byte range of a temporary file does not protect the logical destination name. In that case, use whole-file locking or a lock file per logical destination.

## 14. Lifecycle of `FileLock` and Channel

`FileLock` must be released when no longer needed. You can call `release()` explicitly or use try-with-resources because `FileLock` implements `AutoCloseable`.

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    doWork();
}
```

Resources are closed in reverse order: `FileLock` closes first, then the channel. Closing the channel also releases locks attached to the channel, though explicitly managing `FileLock` clearly shows the critical section boundaries.

Several guidelines:

- Do not return `FileLock` outside the channel's ownership scope unless the caller explicitly manages its lifecycle.
- Do not close the channel before protected work finishes.
- Check `lock.isValid()` when verifying the lock is still valid.
- If the channel closes or the thread is interrupted while waiting, handle the exception and restore interrupt status appropriately.
- Do not delete the lock file while another process might hold a lock on that file object.

When a process terminates, the OS normally releases the process's file locks. Nevertheless, applications must not rely on crashes to release locks during normal operation; use try-with-resources and `finally`.

## 15. Do Not Confuse `OverlappingFileLockException` with Contention from Another Process

Classifying errors enables accurate diagnosis:

| Outcome | Typical Meaning | Handling |
|---|---|---|
| `OverlappingFileLockException` | JVM already holds or has a thread waiting on an overlapping region of the same file | Check local registry, key, range, and nested locks |
| `tryLock()` returns `null` | Lock unavailable immediately, usually due to another process | Return BUSY or retry with backoff/deadline |
| `FileLockInterruptionException` | Thread interrupted while waiting for lock | Restore interrupt flag and abort operation |
| `AsynchronousCloseException` | Channel closed while lock operation was waiting | Check channel lifecycle and cancellation |
| `IOException` | File open/lock error or provider failure | Log cause and handle per storage policy |

Never catch `OverlappingFileLockException` and treat it as "file is busy by another process." Doing so hides missing thread coordination within the JVM and can result in retries that never succeed.

## 16. Lock Keys Must Be Unified Across All Aliases

A local lock registry works only when callers for the same resource resolve to the same key. The following paths may represent the same lock file:

- Relative paths and absolute paths.
- Paths containing `.` or `..`.
- Symbolic links to the same lock file.
- Case differences on case-insensitive filesystems.

`toAbsolutePath().normalize()` handles only syntactic aliases partially. For existing files, `toRealPath()` can be used per link-following policy. For non-existent files, canonicalize the existing parent directory and append the final filename. Do not blindly lowercase paths because Linux distinguishes `A.lock` and `a.lock`.

If two aliases produce two distinct local lock keys that point to the same lock file, two threads can still request overlapping FileLocks and receive `OverlappingFileLockException`. Thus, canonicalization is part of the locking mechanism, not an optional utility.

## 17. Logical-File Locking vs. Byte-Range Locking

Choose lock scope according to the update type:

| Workload | Local Lock Scope | FileLock Scope |
|---|---|---|
| Snapshot write via temp + rename | Whole logical file | Whole stable lock file |
| Journal append with single writer | Whole journal or single writer queue | Whole file/append region per protocol |
| Independent fixed-record updates | Per-record/range lock if range manager exists | Corresponding byte region |
| Unmodified snapshot read | Local read policy or snapshot handle | Shared lock if supported by provider and managed properly |
| Shared header and record update | Lock covering header plus record or transaction | Region large enough to cover dependent data |

Do not make lock granularity too fine if records still share a header, overall checksum, index, or sequence. Two threads writing non-overlapping byte ranges can still corrupt logical structure if one modifies shared metadata.

## 18. Multiple Files and Lock Acquisition Ordering

A transaction may need multiple lock files, such as locking a snapshot and an index. If thread A acquires lock X then Y while thread B acquires Y then X, both can deadlock on local locks or block on file locks.

Define a global order:

1. Build canonical keys for all needed lock files.
2. Deduplicate keys.
3. Sort in a stable application-defined order.
4. Acquire local locks in that order.
5. Acquire FileLocks in the same order.
6. Execute the transaction and release resources in reverse order.

If a FileLock acquisition step fails, release previously acquired locks. Never hold a partial set of locks indefinitely while waiting for another lock.

## 19. Testing `OverlappingFileLockException`

Tests must reproduce same-JVM conflicts, not just two-process scenarios:

1. Create a temporary lock file.
2. Open channel A and acquire a lock on `[0, 100)`.
3. Open channel B in the same JVM and request a lock on `[50, 150)`.
4. Verify the second request throws `OverlappingFileLockException`.
5. Release lock A and verify channel B can acquire the lock afterward.

Additional test cases:

| Test Case | Outcome to Verify |
|---|---|
| Two overlapping regions, two channels in same JVM | Second request is detected as overlapping |
| Two non-overlapping regions | Can be acquired concurrently if provider supports independent region locks |
| Two threads using shared coordinator | Second thread waits on local lock; no overlapping exception thrown |
| Two separate coordinators in same JVM | Reproduces failure caused by unshared registry |
| Nested acquisition with same key | Rejected or reuses existing context without acquiring FileLock twice |
| `tryLock()` held by another process | Returns `null` or handles per provider |
| Thread interrupted while waiting on local lock | No leaked references or held locks; interrupt flag restored |
| Channel closed | FileLock becomes invalid and is released per contract |
| Two processes using the same lock file | Second process blocks or receives BUSY per API |

Use `CountDownLatch` or `CyclicBarrier` to synchronize threads in tests. Never rely on `Thread.sleep()` to guess which thread holds the lock. Ensure every channel and FileLock is closed in `finally` or try-with-resources.

## 20. Checklist for Handling Overlapping Lock Regions

Before implementing, verify:

- Do you understand that `FileLock` is managed at the JVM scope?
- Does every thread acquire a local lock before calling `FileChannel.lock/tryLock`?
- Is the lock registry shared across all repositories in the JVM?
- Are lock keys canonicalized so aliases do not create separate local locks?
- Is the lock file stable and separated from data files replaced via atomic move?
- Are byte regions well-defined and checked for overflow?
- Does the local coordinator block all overlapping requests, including shared locks?
- Can nested acquisition cause the same thread to request FileLock twice?
- Is `OverlappingFileLockException` distinguished from `tryLock() == null`?
- Are interruption, timeouts, releases, and channel closes handled properly?
- Do multiple locks follow a uniform acquisition order to avoid deadlock?
- Are both two threads in the same JVM and two separate processes tested?

`OverlappingFileLockException` usually indicates that multiple threads in the same JVM are requesting overlapping FileLock regions without a local coordinator. The basic solution is a shared `ReentrantLock` registry keyed by canonical lock key, acquiring the local lock first before opening the channel and acquiring `FileLock`. For large files requiring range-level concurrency, build a range-lock manager to register and serialize overlapping intervals. `FileLock` continues to handle interprocess coordination; the local lock handles thread coordination. Keeping these two layers distinct prevents exceptions, avoids futile retries, and properly protects data regions in Java persistence operations.