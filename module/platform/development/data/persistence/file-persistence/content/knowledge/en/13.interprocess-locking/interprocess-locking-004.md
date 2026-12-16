# Whole-File Locking and Byte-Range Locking

When multiple processes access a file-based data store concurrently, the application needs a protocol to coordinate read and write operations. Java NIO provides `FileLock` to lock an entire file or a byte region specified by an offset and length. Whole-file locking is suitable when all updates must be serialized. Byte-range locking allows processes to operate concurrently on non-overlapping regions of the same file.

The lock scope must match the data's unit of consistency. If a fixed record occupies a dedicated byte region, locking that region can allow multiple writers to work in parallel. If an operation modifies a header, an index, and multiple records, locking individual regions alone may not suffice; the application needs a broader lock or a dedicated commit protocol.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable file storage using Java `Path`, `Files`, record formats, atomic writes, interprocess locking, integrity checks, and crash recovery. The examples use Java 11 or later. `FileLock` coordinates across processes according to the capabilities of the provider and operating system; it does not replace in-JVM thread locks or data verification protocols.

## Objectives

After this lesson, you can:

- Explain the difference between whole-file locking and byte-range locking.
- Use `FileChannel.lock()` and `tryLock()` to acquire exclusive locks.
- Use shared locks for read operations when supported by the provider.
- Define lock regions using offsets, lengths, and byte boundaries.
- Use positional I/O to read/write the locked region.
- Coordinate byte-range locking with fixed record formats and indexes.
- Avoid `OverlappingFileLockException`, deadlocks, and unsafe lock file deletion.
- Distinguish advisory/mandatory locks, in-JVM locks, and interprocess locks.
- Combine locking with force, checksums, commit markers, and recovery.

## 1. What Is FileLock?

`FileLock` represents a lock on a region of a file held through a `FileChannel`. The lock can cover the entire file or just a byte segment. Processes coordinate by opening the same file and requesting locks on the corresponding regions.

A `FileLock` has key properties:

- `position()`: starting offset of the lock region, counting from byte 0.
- `size()`: number of bytes in the lock region.
- `isShared()`: indicates whether the current lock is shared or exclusive.
- `isValid()`: indicates whether the lock is still valid.
- `release()`: releases the lock.

`FileLock` is held on behalf of the entire JVM. Therefore, it is not an appropriate mechanism for coordinating multiple threads within the same JVM. Use `synchronized`, `ReentrantLock`, or read/write locks within the JVM to coordinate threads; use `FileLock` to coordinate with other processes.

## 2. Whole-File Locking

Whole-file locking requires a process to have exclusive access over the entire shared data space. This is a simple choice when:

- The file is updated as a single unit.
- An operation may modify multiple records or metadata.
- The number of writers is low and serialization is acceptable.
- The format does not yet have clearly defined independent data region boundaries.

### Acquiring an Exclusive Lock with `lock()`

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateStore(Path lockFile) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockFile,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        if (!lock.isValid()) {
            throw new IOException("File lock is no longer valid");
        }

        performProtectedUpdate();
    }
}
```

`channel.lock()` requests an exclusive lock on the entire file and blocks if another process holds a conflicting lock region. `FileLock` is closed before `FileChannel` because resources are released in the reverse order of declaration. Closing the channel also releases any locks held through that channel.

`performProtectedUpdate()` is illustrative business logic. In practice, every process accessing the data store must open the same lock file and follow the same protocol. A process that does not acquire the lock can still read/write data if the filesystem uses advisory locking.

### Attempting Acquisition with `tryLock()`

If the application does not want to wait indefinitely, use `tryLock()`:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

boolean tryUpdateStore(Path lockFile) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockFile,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        FileLock lock = channel.tryLock();
        if (lock == null) {
            return false; // Another process holds a conflicting lock.
        }

        try (lock) {
            performProtectedUpdate();
            return true;
        }
    }
}
```

`tryLock()` returns `null` if the lock cannot be acquired immediately due to a conflict with another process's lock. It can throw `OverlappingFileLockException` if the requested region overlaps with a lock already held by the same JVM. Callers must distinguish between these two cases.

### Shared Lock for Whole-File Reads

If multiple processes only read data, a shared lock can be requested:

```java
try (FileChannel channel = FileChannel.open(
        dataFile, StandardOpenOption.READ);
     FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {
    readConsistentSnapshot(channel);
}
```

A shared lock allows multiple readers to hold the lock simultaneously on that region if supported by the provider and operating system. Writers need an exclusive lock on overlapping regions and must wait for shared locks to be released.

Do not assume shared locks are always supported. Some systems convert shared requests into exclusive locks; check `lock.isShared()` if the application needs to know the actual lock mode. A channel used for a shared lock must be opened for reading. On platforms that do not support shared locks, lock acquisition may behave differently from concurrency expectations.

## 3. Byte-Range Locking

Byte-range locking protects only a section of a file. The primary methods are:

```java
FileLock lock(long position, long size, boolean shared)
FileLock tryLock(long position, long size, boolean shared)
```

The lock region starts at `position` and has length `size`. Offsets are measured in bytes from the beginning of the file, not in record counts or character counts. Two non-overlapping regions can be locked independently by different processes.

Example:

```text
Byte offset
0                 64                128               192
|-----------------|-----------------|-----------------|
| Header          | Record 0        | Record 1        |
|-----------------|-----------------|-----------------|
                  ^                 ^
                  |                 |
             lock [64,128)     lock [128,192)
```

The notation `[64,128)` means the region starts at byte 64 and spans 64 bytes; byte 128 lies outside the lock region. The two regions `[64,128)` and `[128,192)` do not overlap.

### Input Conditions

- `position` must be non-negative.
- `size` must be greater than 0.
- Offsets and lengths should be computed as `long` to avoid `int` limits.
- Use `Math.addExact` and `Math.multiplyExact` when computing offsets to detect overflow.
- A lock region can extend beyond the current file size; locking a region does not automatically extend the file.

A byte-range lock does not necessarily align with a complete record. The application must design a record layout and a mapping rule from records to lock regions consistently across all processes.

## 4. Locking Fixed-Size Records by Offset

With a format having a fixed header and fixed-size records, the offset of record `i` can be calculated as:

\[
\text{recordOffset}(i) = \text{headerSize} + i \times \text{recordSize}
\]

For example, a 64-byte header and 128-byte records:

| Record index | Starting offset | Region size |
|---:|---:|---:|
| 0 | 64 | 128 |
| 1 | 192 | 128 |
| 2 | 320 | 128 |
| 3 | 448 | 128 |

Each writer can lock its own record region, read the current record, compute the new content, and write using positional I/O. Writers updating different records can proceed concurrently if lock regions do not overlap and the filesystem supports independent region locks.

### Example: Locking and Updating a Record

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateRecord(Path dataFile, long recordIndex,
                  int headerSize, int recordSize) throws IOException {
    if (recordIndex < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record coordinates");
    }

    long offset;
    try {
        offset = Math.addExact(headerSize,
                Math.multiplyExact(recordIndex, (long) recordSize));
    } catch (ArithmeticException overflow) {
        throw new IOException("Record offset overflow", overflow);
    }

    try (FileChannel channel = FileChannel.open(
            dataFile, StandardOpenOption.READ, StandardOpenOption.WRITE);
         FileLock lock = channel.lock(offset, recordSize, false)) {

        ByteBuffer record = ByteBuffer.allocate(recordSize);
        readFullyAt(channel, record, offset);
        record.flip();

        byte[] updated = transformRecord(record);
        if (updated.length != recordSize) {
            throw new IOException("Updated record has an unexpected size");
        }

        ByteBuffer output = ByteBuffer.wrap(updated);
        writeFullyAt(channel, output, offset);
        channel.force(false);
    }
}

void readFullyAt(FileChannel channel, ByteBuffer target, long offset)
        throws IOException {
    long position = offset;
    while (target.hasRemaining()) {
        int count = channel.read(target, position);
        if (count < 0) {
            throw new EOFException("Record is truncated");
        }
        if (count == 0) {
            throw new IOException("Read made no progress");
        }
        position += count;
    }
}

void writeFullyAt(FileChannel channel, ByteBuffer source, long offset)
        throws IOException {
    long position = offset;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Write made no progress");
        }
        position += count;
    }
}
```

`transformRecord` is business logic returning the exact number of bytes for the new record. The example illustrates the read-modify-write workflow inside a lock region. `force(false)` requests syncing file contents after the update; it does not make the sequence an atomic transaction and does not replace checksums or recovery.

### What Happens If Records Have Variable Sizes?

If records have variable lengths, an update can shift the offsets of subsequent records. In that case, locking only the current record's byte region is insufficient to protect the index and the shifted records. You may need:

- Whole-file locking during compaction or reorganization.
- Locking a shared metadata/index region to allocate and update offsets.
- Using an append-only log with new index generations.
- Using copy-on-write or snapshots to publish a new layout.

Do not use byte-range locking if you cannot determine in advance the byte range affected by an operation.

## 5. Shared and Exclusive Byte-Range Locks

`FileChannel.lock(position, size, shared)` can request two lock types:

| Type | Purpose | Coordination Rule |
|---|---|---|
| Shared (`true`) | Multiple processes reading the same region | Multiple shared locks can coexist; conflicting exclusive locks must wait. |
| Exclusive (`false`) | One process modifying the region | No other conflicting shared or exclusive locks may hold the region simultaneously. |

Example of a range-based shared lock:

```java
try (FileChannel channel = FileChannel.open(dataFile, StandardOpenOption.READ);
     FileLock lock = channel.lock(recordOffset, recordSize, true)) {
    if (!lock.isShared()) {
        // Provider converted the request to an exclusive lock.
        recordFallbackMetric();
    }
    readRecordAt(channel, recordOffset, recordSize);
}
```

Example of a range-based exclusive lock:

```java
try (FileChannel channel = FileChannel.open(
        dataFile, StandardOpenOption.READ, StandardOpenOption.WRITE);
     FileLock lock = channel.lock(recordOffset, recordSize, false)) {
    updateRecordAt(channel, recordOffset);
}
```

A shared lock is only useful if all writers also follow the protocol and acquire an exclusive lock for the same region. A writer that bypasses locking can still modify data while a reader holds a shared lock on an advisory system.

## 6. `lock()` and `tryLock()` for Byte Ranges

The two methods have different waiting behaviors:

- `lock(position, size, shared)` blocks until the lock is acquired or the operation fails.
- `tryLock(position, size, shared)` attempts immediate acquisition; if another process holds a conflicting lock, it returns `null`.
- Both can throw `OverlappingFileLockException` when the requested region overlaps a lock already held by the same JVM.

`tryLock` has no built-in timeout. If a timeout is needed, you can retry with backoff and a deadline:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

FileLock tryLockUntil(FileChannel channel, long position, long size,
                      long timeoutMillis) throws IOException, InterruptedException {
    long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

    while (System.nanoTime() < deadline) {
        FileLock lock = channel.tryLock(position, size, false);
        if (lock != null) {
            return lock;
        }
        TimeUnit.MILLISECONDS.sleep(10);
    }
    return null;
}
```

The function above is a simple polling example, not a fairness mechanism. In real applications, bound the timeout, add backoff/jitter if multiple processes retry concurrently, check for interruption, and treat `OverlappingFileLockException` as an in-JVM coordination error. Do not catch that exception and loop indefinitely, as it typically indicates an incorrect in-JVM locking architecture.

## 7. OverlappingFileLockException and Same-JVM Limitations

A key property of Java `FileLock`: locks are held on behalf of the entire JVM. If one thread already holds a lock on a region and another thread in the same JVM requests an overlapping region, the call may throw `OverlappingFileLockException` instead of waiting like `ReentrantLock`.

This applies even if the two threads use two separate `FileChannel` instances opened on the same file. Never use `FileLock` as a thread-synchronization primitive.

The standard architecture uses two layers:

1. A JVM lock (`ReentrantLock`, keyed by path or by object in a registry) to serialize threads needing overlapping regions.
2. `FileLock` to coordinate with other JVMs/processes.

With byte-range locking, a simple per-record JVM lock might fail to detect two overlapping record ranges if the record layout varies. In such cases, use a whole-file JVM lock to guard all FileLock acquisitions, or build an interval-lock manager that checks intersections. Striped locks are simpler, though they may serialize unrelated regions.

### Example: Coordinating JVM Lock and FileLock

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class SharedStore {
    private final ReentrantLock jvmLock = new ReentrantLock();
    private final Path lockFile;

    SharedStore(Path lockFile) {
        this.lockFile = lockFile;
    }

    void update() throws IOException {
        jvmLock.lock();
        try (FileChannel channel = FileChannel.open(
                lockFile,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock processLock = channel.lock()) {
            updateSharedData();
        } finally {
            jvmLock.unlock();
        }
    }
}
```

`updateSharedData()` is application logic. `jvmLock` makes threads within the JVM wait for each other before requesting `FileLock`; `processLock` coordinates with other processes. Every code path must acquire the two lock layers in the same order to prevent deadlock.

## 8. Lock a Stable Lock File or Lock the Data File Directly?

There are two common models:

### Locking the Data File Directly

Processes open the data file and lock either the whole file or a byte range. This works when all processes access the same file object and do not replace it via rename while locked.

### Using a Separate Lock File

Processes lock a stable file, such as `locks/store.lock`, and then read/write other data files. This is usually better suited to safe replacement workflows using atomic move, because the target data file can be replaced by a new file object while the lock file stays unchanged.

Do not delete the lock file after releasing the lock. Another process may still hold an open handle/lock on the old file object; if another process deletes and recreates a new file with the same name, two processes may lock two different objects. Keep the lock file stable throughout the data store's lifecycle.

### One Channel per Locked File

On some operating systems, closing any channel open on the same file can release all locks held by the JVM on that file, including locks acquired through another channel. Therefore, Java documentation recommends using a single channel to acquire all locks on the same file within a program. With a separate lock file, keep one clear lock-owning channel and avoid arbitrarily opening/closing other channels pointing to that lock file while a lock is held.

## 9. Byte-Range Locking with an Append-Only Log

An append-only log can be organized as sequential records. If multiple processes append concurrently, offset allocation and record writing must be protected.

One design has a header containing `committedEndOffset` or the next sequence:

```text
Store file
+----------------------+---------------------------------------+
| Header / allocator   | Append-only records                   |
| nextOffset, sequence | record 0 | record 1 | record 2 | ...  |
+----------------------+---------------------------------------+
```

A writer can:

1. Acquire an exclusive lock on the header/allocator region.
2. Read the current `nextOffset` and sequence.
3. Allocate a byte region for the new record.
4. Update allocator metadata according to the commit protocol.
5. Write the record at the allocated offset.
6. Synchronize data and commit marker as required.
7. Release the lock.

However, if allocator metadata is updated before the payload is durable, a crash can leave a gap or an offset pointing to an incomplete record. If the payload is written first and then the allocator is updated, a crash can leave an unpublished orphan record. A journal or reservation/commit state is required so recovery can distinguish these cases.

For simpler workloads, locking the whole file for the entire append is easier to verify. Switch to byte-range locking only after defining allocator, record, and commit boundaries and measuring concurrency benefits.

## 10. Byte-Range Locking Does Not Make Writes Atomic

A writer holding an exclusive lock on `[offset, offset + length)` may still write data across multiple `write()` calls. The process can crash mid-way. The lock prevents other protocol-compliant processes from writing concurrently to that region; it does not roll back written bytes and does not create a transaction.

To protect integrity, the format should include:

- Magic/version or record type.
- Bounded length validated before allocation.
- Sequence number or generation.
- Checksum/hash of the payload.
- Commit marker or metadata published only after the payload is complete.
- Recovery scan to identify uncommitted records.

After writing, call `force(false)` or `force(true)` according to the durability contract. Locking and forcing solve different problems: locking coordinates concurrent access; forcing requests data synchronization.

## 11. Advisory Locks and Mandatory Locks

File lock behavior depends on the operating system and filesystem:

- **Advisory lock**: the filesystem allows other processes to read/write if they ignore the locking protocol. Only cooperating programs are coordinated.
- **Mandatory lock**: the system may block certain conflicting I/O operations even when a process does not request a lock. Exact behavior and activation conditions are platform-dependent.

To write portable applications, assume locks are advisory and require every process accessing the store to adhere to the same protocol. Do not rely on the OS automatically blocking uncooperative writers.

`FileLock` is also not a general-purpose distributed mechanism. With NFS, SMB, or custom storage providers, inspect server, client, reconnect, and failover semantics. A lock can become invalid when a channel closes or a connection fails; the application must handle `isValid()` and I/O exceptions.

## 12. Shared Locks Can Be Converted to Exclusive

An application may request a shared lock, but the provider may not support shared locking. In that case, the provider may grant an exclusive lock instead. Always check `FileLock.isShared()` if allowing multiple concurrent readers is a performance requirement.

Example:

```java
try (FileChannel channel = FileChannel.open(dataFile, StandardOpenOption.READ);
     FileLock lock = channel.lock(offset, length, true)) {
    if (lock.isShared()) {
        readWithSharedAccess(channel, offset, length);
    } else {
        recordExclusiveFallback();
        readWithExclusiveAccess(channel, offset, length);
    }
}
```

If the provider returns an exclusive lock, data is still protected from protocol-compliant writers, though read concurrency may be lower. Do not assume that passing `true` guarantees the actual lock is shared.

## 13. Handling Timeouts, Interruption, and Errors

`lock()` is a blocking operation. It takes no timeout and is not an interruptible overload in the style of `ReentrantLock.lockInterruptibly()`. If cancellation or timeout is needed, use `tryLock()` against a deadline and check for interruption in the retry loop.

Errors to handle:

- `OverlappingFileLockException`: the lock region overlaps an active lock in the same JVM; add a JVM lock and inspect the range design.
- `NonReadableChannelException`: requested a shared lock on a channel not opened for reading.
- `NonWritableChannelException`: requested an exclusive lock on a channel not opened for writing.
- `ClosedChannelException`: the channel is already closed.
- `AsynchronousCloseException` or `FileLockInterruptionException`: the channel was closed or the thread was interrupted while waiting for the lock per API behavior.
- `IOException`: I/O or provider error while acquiring/releasing the lock.

On error, do not assume the lock is still held. Check `isValid()` if a reference remains, halt data operations if protection is lost, and transition to appropriate recovery.

## 14. Lock Ordering Rules and Avoiding Deadlock

If an operation needs to lock multiple regions or multiple files, all processes must use the same order. For example, if updating both a header and records:

1. Acquire the header/allocator lock.
2. Acquire record locks in ascending offset order.
3. Perform updates and commit.
4. Release record locks in reverse order.
5. Release the header lock.

Do not allow one code path to acquire a record before the header while another acquires the header before the record. Across multiple files, sort by a stable ID/path key before locking.

Byte-range locks can deadlock if two processes each hold one region and wait for the other. Timeouts/retries can limit wait duration but do not replace a global ordering rule.

## 15. Common Pitfalls

### Using Byte-Range Locks as In-JVM Thread Locks

Overlapping locks held by the same JVM can throw `OverlappingFileLockException`. Use a JVM lock to coordinate threads before acquiring FileLock.

### Calculating Offsets by Record Number While Forgetting the Header

Offsets must be calculated in bytes from the beginning of the file. Include the header, alignment, and metadata regions in the formula.

### Using `int` for Large Offsets

Large files can exceed `int` limits. Use `long` and exact arithmetic operations to detect overflow.

### Locking a Single Record While Updating a Global Index

Locking a record does not protect a shared index. Add a lock for the index or design a commit generation mechanism.

### Locking a Region of Unknown Size

Variable-length records can shift subsequent regions. Use whole-file locking or an explicit partitioning/allocator protocol.

### Deleting the Lock File After Releasing the Lock

This can create two different file objects with the same name and break coordination. Keep the lock file stable.

### Assuming Locks Protect Against Uncooperative Processes

Advisory locks do not stop programs that bypass locking. All readers/writers must adhere to the protocol.

### Assuming Locking Equals a Durable Commit

Locks do not force bytes, add checksums, or recover partial records. Combine with durability and recovery protocols.

## 16. Testing Whole-File and Byte-Range Locks

Tests should run across multiple separate JVMs/processes because multiple threads in one JVM do not adequately simulate interprocess behavior.

Important test cases:

1. Process A holds a whole-file exclusive lock; process B calls `tryLock()` and receives `null`.
2. Process A holds a shared lock; process B also acquires a shared lock if supported by the provider.
3. Process A holds a shared lock; process B requests an exclusive lock and must block or fail with `tryLock()`.
4. Two processes lock two non-overlapping byte regions; verify they can proceed concurrently.
5. Two processes request overlapping regions; verify the second process blocks or receives `null`.
6. Two threads in the same JVM request overlapping regions; verify `OverlappingFileLockException` is handled via a JVM lock.
7. Channel is closed while holding a lock; verify the lock is released and another process can acquire it.
8. Process terminates abnormally; verify the OS releases the lock and recovery inspects data before continuing.
9. Shared lock is converted to exclusive by the provider; record `isShared()` and concurrency impact.
10. Network filesystem disconnects; verify the application handles invalid locks and ambiguous commit state.
11. Crash while writing a locked record; verify checksum/commit marker detects the partial record.

Do not use `Thread.sleep()` as a test synchronization mechanism. Use marker files, pipes, sockets, or latches in each process to determine precisely when locks are acquired and released.

## 17. Selection Process

1. Identify the unit of consistency: the whole store, a file, a record, or an allocator/index region.
2. If every update affects the whole file or the format lacks independent ranges, use a whole-file lock.
3. If records have stable offsets/lengths, consider byte-range locking.
4. Choose shared locks for readers and exclusive locks for writers; check `isShared()`.
5. Add a JVM lock to coordinate threads and avoid overlapping locks within the same JVM.
6. Use a stable lock file if the data file is replaced by atomic move.
7. Define multi-lock acquisition order, timeouts, and retry behavior.
8. Combine locking with positional I/O, checksums, commit markers, and force as required.
9. Test using multiple processes on the actual deployment filesystem.

## Hands-On Exercise

Create a binary file with a 64-byte header and 100 fixed records, each 128 bytes. Write two separate Java programs: one program updates records by index using an exclusive byte-range lock and positional writes; the other reads records using a shared lock. Run multiple processes to update different records concurrently and verify each record's checksum.

Next, modify two processes to update the same record. Verify that the exclusive lock serializes operations and prevents lost updates. Try requesting overlapping lock regions in the same JVM to observe `OverlappingFileLockException`, then add a `ReentrantLock` at the JVM layer.

Finally, add an allocator header to append variable-length records. Design rules for locking the allocator, allocating offsets, writing payloads, calling force, and writing commit markers. Simulate a process crash between steps and write recovery logic to distinguish uncommitted reservations from valid records. Compare complexity and throughput against the whole-file locking approach.