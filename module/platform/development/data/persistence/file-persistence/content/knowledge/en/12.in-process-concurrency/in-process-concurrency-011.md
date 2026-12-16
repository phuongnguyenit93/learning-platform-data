# Testing Concurrent Updates Without Losing Written Changes

An application can serialize data in the right format, write temporary files, and replace target files safely, yet still lose updates when multiple threads modify data concurrently. The bug typically appears in **read-modify-write** operations: two threads read the same old version, compute two separate results, and write them back sequentially. The later write can erase the change the earlier thread just saved.

For example, a counter holds `10`. Thread A reads `10` and computes `11`. Thread B also reads `10` and computes `11`. A writes `11`, then B writes `11`. Two increment requests ran, yet the final value is only `11` instead of `12`. Both file writes can complete successfully; the bug lies in failing to coordinate the entire read, modify, and write sequence.

In module `DATA_PERSISTENCE_FILE_PERSISTENCE`, protecting updates requires combining in-JVM synchronization, lock scoping matched to data, versions or generations to detect stale data, and a durable write protocol. This lesson covers how to detect lost updates, how to use `synchronized` and `ReentrantLock`, how to update a new snapshot under a lock, and how to test to prove written changes are never lost under thread contention.

## 1. How Do Lost Updates Happen?

A lost update happens when a write based on stale state overwrites a newer saved change. It does not necessarily trigger an I/O error; the system can return success to every writer while business data ends up wrong.

~~~text
Initial value: 10

Thread A                 Thread B
--------                 --------
Read 10
                         Read 10
Compute 11
                         Compute 11
Write 11
                         Write 11

Final value: 11
Expected result: 12
~~~

A common variant occurs when two threads read the same JSON or configuration file, each edits a different field, and both rewrite the whole file. If A updates the address and B updates the phone number from the same stale snapshot, the later write can revert A's field back to the old value.

Atomic rename does not automatically solve lost updates. Rename can make each published version complete on its own, yet if both writers build their new version from the same old version, the version published second can still discard the first writer's change.

## 2. Distinguishing Single-Write Integrity from Update-Sequence Correctness

Storage mechanisms solve different problems:

| Mechanism | What does it protect? | What it does not solve on its own |
|---|---|---|
| Buffer and write loop | Writing all requested bytes | Two writers editing the same state |
| Checksum | Detecting certain forms of byte corruption | Lost updates between valid records |
| Atomic move | Publishing one file version atomically if provider supports it | Conflicts from writers using a stale snapshot |
| `FileChannel.force` | Requesting sync of file content/metadata per API contract | Business ordering across writers |
| `synchronized`/`ReentrantLock` | Serializing critical sections within the same JVM | Writers in another JVM or external program |
| `FileLock` | Coordinating processes obeying the same locking protocol | Writers ignoring locks or all filesystem differences |
| Version check | Detecting a stale snapshot | Automatically merging changes |

A correct update must keep the entire sequence of reading current state, validating preconditions, computing new state, and publishing new state inside the same synchronization protocol.

## 3. Why Must the Lock Cover the Entire Read-Modify-Write?

Locking only around the write operation is too late. Two threads can still read the same stale value before either acquires the write lock:

~~~java
long current = readCounter(file);
long next = current + 1;

lock.lock();
try {
    writeCounter(file, next);
} finally {
    lock.unlock();
}
~~~

This snippet still has a lost update because the read and computation sit outside the lock. The critical section must begin before reading state:

~~~java
lock.lock();
try {
    long current = readCounter(file);
    long next = Math.addExact(current, 1);
    writeCounter(file, next);
} finally {
    lock.unlock();
}
~~~

While the lock is held, threads using the same lock must wait. The next thread reads only after the previous thread finishes updating or throws an error. If the write fails, the next thread must read the actual persisted state rather than reusing a previously computed in-memory copy.

## 4. Using `synchronized` for a Single Resource in the JVM

For a small store, a single monitor can serialize all updates:

~~~java
final class CounterStore {
    private final Path file;
    private final Object monitor = new Object();

    CounterStore(Path file) {
        this.file = file;
    }

    long increment() throws IOException {
        synchronized (monitor) {
            long current = readCounter(file);
            long next = Math.addExact(current, 1);
            writeCounterAtomically(file, next);
            return next;
        }
    }
}
~~~

`synchronized` offers concise syntax and automatic monitor release on block exit, even on exceptions. A monitor lock is bound to an object; all threads updating the same resource must use the exact same object.

Exiting a `synchronized` block happens-before subsequent entry into a `synchronized` block on the same monitor under the Java Memory Model. Thus, in-memory state changes are published to later threads acquiring the same lock. This does not automatically make bytes written to the file durable; durability still depends on the I/O protocol.

If multiple `CounterStore` instances are created for the same path, each instance has its own monitor and they do not protect against one another. Share a single store instance, use a shared lock registry, or select another locking mechanism with matching scope.

Never synchronize on a `String` that might be interned, a newly constructed `Path` per call, or a temporary object. Such objects are not guaranteed to be the same monitor across all callers.

## 5. Using `ReentrantLock` When Explicit Control Is Needed

`ReentrantLock` is useful when you need `tryLock`, timed waits, fairness, or structured error-handling branches:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounterStore {
    private final Path file;
    private final ReentrantLock lock = new ReentrantLock();

    LockedCounterStore(Path file) {
        this.file = file;
    }

    long increment() throws IOException {
        lock.lock();
        try {
            long current = readCounter(file);
            long next = Math.addExact(current, 1);
            writeCounterAtomically(file, next);
            return next;
        } finally {
            lock.unlock();
        }
    }
}
~~~

`unlock()` must be called inside `finally`. Forgetting `unlock()` when an exception occurs can block other threads forever.

To avoid waiting indefinitely, use `tryLock` or `tryLock` with a timeout:

~~~java
import java.util.concurrent.TimeUnit;

boolean acquired = false;
try {
    acquired = lock.tryLock(500, TimeUnit.MILLISECONDS);
    if (!acquired) {
        throw new IOException("Resource is currently being updated");
    }
    // Read, modify, and write inside the same critical section.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IOException("Interrupted while waiting for lock", e);
} finally {
    if (acquired) {
        lock.unlock();
    }
}
~~~

A timeout is strictly a wait policy; it does not prove another writer crashed or data did not change.

## 6. Locking Per Resource Instead of Locking the Entire Application

A global lock is simple to implement yet forces updates on two independent files to wait on each other. Instead, use one lock per logical resource:

~~~text
customer-1001  ---> lock A
customer-1002  ---> lock B
settings       ---> lock C

Two updates to customer-1001 must serialize.
customer-1001 and customer-1002 can run concurrently.
~~~

Locking by a stable business key is usually better than locking on freshly created `Path` objects. For instance, all operations on a customer record share `customerId`; all operations replacing a snapshot share `storageKey`.

A simple approach is lock striping: a fixed array of locks mapping each resource key to a stripe:

~~~java
import java.util.Objects;
import java.util.concurrent.locks.ReentrantLock;

final class LockStripes {
    private final ReentrantLock[] stripes;

    LockStripes(int count) {
        if (count <= 0) {
            throw new IllegalArgumentException("Stripe count must be positive");
        }
        stripes = new ReentrantLock[count];
        for (int i = 0; i < count; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    ReentrantLock forKey(String resourceKey) {
        Objects.requireNonNull(resourceKey, "resourceKey");
        int index = Math.floorMod(resourceKey.hashCode(), stripes.length);
        return stripes[index];
    }
}
~~~

Two distinct keys can land on the same stripe and wait on each other. That is false contention, which does not corrupt data. Stripe count is a performance choice, not a correctness determinant.

If using `ConcurrentHashMap` to store one `ReentrantLock` per key, a registry cleanup policy is required. An unbounded map can grow forever with the number of distinct resources ever seen. Removing a lock from the map right as a thread unlocks can also spawn two distinct locks for the same key if another thread already grabbed the old reference. Lock striping avoids this lifecycle complexity.

## 7. Identifying the Right Key Representing the Data

Locks only work when all update paths to the same data map to the same lock. Before picking a key, identify the unit of consistency:

- A single file is an update unit.
- A record inside a file is an update unit.
- A group of files must change together.
- A manifest or index governs multiple data files.

If a transaction modifies both a data file and an index file, per-file locks alone may not suffice. Two operations can interleave and leave the index pointing to unpublished data. In that case, you need a higher-level lock covering the transaction alongside a recoverable journal or commit protocol.

Normalized absolute paths do not necessarily unify symbolic links, hard links, or aliases to the same object. For application-managed data stores, prefer logical resource IDs from a catalog and do not let callers pass arbitrary paths.

## 8. Writing a New Snapshot Under a Lock

A file update pattern typically follows these steps:

1. Acquire the lock for the resource.
2. Read the current version from disk.
3. Verify the version and business preconditions.
4. Build the new snapshot in memory.
5. Write the snapshot to a temporary file in the same directory.
6. Force the temporary file per policy.
7. Publish the temporary file via atomic move if supported by the provider.
8. Return success only after publication completes per protocol.
9. Release the lock.

Diagram:

~~~text
Thread A                    Shared file
--------                    -----------
Acquire lock
Read generation 12
Apply update
Write temp generation 13
Force temp
Atomic replace  ----------> generation 13
Release lock

Thread B waits
Acquire lock
Read generation 13
Apply update
Write temp generation 14
Force temp
Atomic replace  ----------> generation 14
Release lock
~~~

Thread B reads generation 13 after A has published it. A's change thus feeds into the input of the next computation.

Atomic move and force still carry provider and durability limits. In-JVM locks resolve contention among cooperating threads in the same process; they do not replace filesystem verification or cross-JVM coordination protocols.

## 9. Example: Writing a Temporary File and Publishing

The following snippet demonstrates writing all bytes to a temporary file in the same directory, forcing the file, and requesting an atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileWriter {
    static void replaceAtomically(Path target, byte[] content)
        throws IOException {
        Path absolute = target.toAbsolutePath().normalize();
        Path parent = absolute.getParent();
        if (parent == null) {
            throw new IOException("Target file has no parent directory");
        }
        Files.createDirectories(parent);

        Path temp = Files.createTempFile(
                parent, ".pending-", ".tmp");
        boolean moveAttempted = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(content);
                while (buffer.hasRemaining()) {
                    int written = channel.write(buffer);
                    if (written <= 0) {
                        throw new IOException("Temporary file write made no progress");
                    }
                }
                channel.force(true);
            }

            moveAttempted = true;
            Files.move(
                    temp,
                    absolute,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException failure) {
            if (!moveAttempted) {
                try {
                    Files.deleteIfExists(temp);
                } catch (IOException cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
            }
            throw failure;
        }
    }
}
~~~

This method must be invoked inside the read-modify-write locked region. It illustrates temporary-file writing; behavior when replacing an existing target with `ATOMIC_MOVE` is provider-dependent under the Java NIO contract, because other options can be ignored when atomic move is requested. Test on the deployment `FileStore`. If the move was attempted and threw an error, the helper retains the temporary file for recovery; never fall back to copy/delete and claim atomicity.

This pattern only forces the temporary file's content and metadata via `FileChannel`. Java NIO offers no portable way to force directory metadata after rename across all platforms. If strict durability is required, separately verify the OS, filesystem, device, and recovery protocol.

## 10. Example: Thread-Safe Counter Within One JVM

The following example uses lock stripes to guard the entire read, increment, and write operation:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.concurrent.locks.ReentrantLock;

final class FileCounter {
    private final Path file;
    private final String resourceKey;
    private final LockStripes locks;

    FileCounter(Path file, String resourceKey, LockStripes locks) {
        this.file = file.toAbsolutePath().normalize();
        this.resourceKey = resourceKey;
        this.locks = locks;
    }

    long increment() throws IOException {
        ReentrantLock lock = locks.forKey(resourceKey);
        lock.lock();
        try {
            long current;
            try {
                current = Long.parseLong(
                        Files.readString(file, StandardCharsets.UTF_8).trim());
            } catch (NoSuchFileException e) {
                current = 0L;
            }
            long next = Math.addExact(current, 1L);
            AtomicFileWriter.replaceAtomically(
                    file,
                    (Long.toString(next) + "\n")
                            .getBytes(StandardCharsets.UTF_8));
            return next;
        } finally {
            lock.unlock();
        }
    }
}
~~~

This is an example for one file counter and threads within the same JVM. Every instance accessing the same file must share `LockStripes` and the same `resourceKey`. It uses `Files.readString`, requiring Java 11 or later; `NoSuchFileException` is treated strictly as an uninitialized counter, while permission or other I/O errors must propagate. Validate contents and handle indeterminate move outcomes under a recovery protocol.

If the application runs across multiple JVMs or another program writes to the same file, lock stripes in a single JVM are insufficient. Add an inter-process protocol such as `FileLock` on a stable lock file, or move to a storage engine supporting transactions.

## 11. Version Checks to Reject Updates Based on Stale Snapshots

Locks serialize updates within a JVM. Version checks add the ability to detect callers submitting changes derived from stale data.

For instance, a client reads generation 20 and spends several seconds computing a change. Meanwhile, another operation publishes generation 21. When the client submits its request, the store checks:

~~~text
Client sends expectedGeneration = 20
Store currently holds generation = 21

20 != 21
=> Reject stale update
=> Client re-reads generation 21 and recomputes
~~~

An update interface can accept `expectedVersion`:

~~~java
static Snapshot update(
        String resourceKey,
        long expectedVersion,
        UnaryOperator<Snapshot> change) throws IOException {
    ReentrantLock lock = locks.forKey(resourceKey);
    lock.lock();
    try {
        Snapshot current = readSnapshot(resourceKey);
        if (current.version() != expectedVersion) {
            throw new StaleVersionException(
                    expectedVersion, current.version());
        }

        Snapshot changed = change.apply(current);
        Snapshot next = new Snapshot(
                Math.addExact(current.version(), 1),
                changed.payload());
        persistSnapshot(resourceKey, next);
        return next;
    } finally {
        lock.unlock();
    }
}
~~~

In this example, `Snapshot`, `locks`, `readSnapshot`, `persistSnapshot`, and `StaleVersionException` are application types or helpers. Ensure `change` only computes the new state without executing external side effects before commit. If side effects such as sending emails or emitting events exist, use an outbox/journal or idempotency key to prevent duplicates when callers retry.

Version checks detect stale data, yet do not automatically merge two changes. If two changes can be applied independently, the application can read the new version and recompute; if they conflict semantically, return a conflict for the caller to resolve.

## 12. Separating Reads and Writes with `ReadWriteLock`

When there are many readers and few writers, `ReentrantReadWriteLock` lets multiple threads read concurrently while writers hold exclusive access:

~~~java
private final ReentrantReadWriteLock rwLock =
        new ReentrantReadWriteLock();

Snapshot read() throws IOException {
    rwLock.readLock().lock();
    try {
        return readSnapshotFromDisk();
    } finally {
        rwLock.readLock().unlock();
    }
}

void update(UnaryOperator<Snapshot> change) throws IOException {
    rwLock.writeLock().lock();
    try {
        Snapshot current = readSnapshotFromDisk();
        Snapshot next = change.apply(current);
        persistSnapshot(next);
    } finally {
        rwLock.writeLock().unlock();
    }
}
~~~

The read lock must cover reading the snapshot if readers need to avoid observing a state built across multiple separate writes. For a single atomically replaced file, a reader opening a channel or stream and reading one opened version can usually continue seeing that version; a later open sees the newer version. However, if a reader reads headers, metadata, and payload across multiple separate opens, a lock or version check is required to ensure all pieces belong to the same generation.

Do not choose `ReadWriteLock` automatically just because readers outnumber writers. It carries management overhead and fairness policies can impact throughput. Measure realistic load and define exact snapshot consistency requirements.

## 13. `AtomicReference` and `AtomicLong` Do Not Replace File Write Locks

`AtomicLong` can safely increment an in-memory counter:

~~~java
long next = counter.incrementAndGet();
~~~

Yet if two threads read a file, compute a new state, and write the file, `AtomicLong` does not protect the file's read-modify-write. Likewise, `AtomicReference.compareAndSet` only coordinates a reference on the JVM heap. It does not turn multiple filesystem operations into an atomic transaction.

An atomic variable can manage an in-memory sequence, provided that sequence is durably persisted and accurately recovered on restart. Never issue a new version and return success before the corresponding content is published under the storage protocol.

## 14. Do Not Hold Locks While Doing Unrelated Work

Locks must span the exact region needing consistency, while lock hold duration must also stay short and predictable. Avoid:

- Calling HTTP or external services while holding a lock.
- Waiting for user input inside critical sections.
- CPU-heavy computations independent of the snapshot after acquiring the lock.
- Waiting on another thread that needs that very same lock.
- Invoking arbitrary callbacks that might re-enter or acquire other locks in a different order.

One improvement is precomputing parts independent of current data, then acquiring the lock, reading the latest generation, checking preconditions, applying the quick change, and writing the snapshot. If the computation depends on current state, recompute inside the lock or use a version check to detect stale snapshots.

## 15. Avoiding Deadlocks When Updating Multiple Resources

If an operation needs to lock two resources, threads must acquire locks in the same global order. If A locks X then waits for Y, while B locks Y then waits for X, both can wait forever.

~~~text
Thread A: lock X -----> wait for lock Y
Thread B: lock Y -----> wait for lock X
                    DEADLOCK
~~~

The common rule is sorting resource keys in a stable order and acquiring locks in that order. On error, release locks in reverse order using `finally`. With lock striping, deduplicate stripes before acquiring and sort by stripe index.

If updating multiple files must commit as a unit, locks only prevent threads in the JVM from interleaving. They do not provide crash rollback. You need a journal, manifest generations, or a recoverable transaction protocol to handle cases where only some files were published.

## 16. Testing Lost Updates with Multiple Threads

A practical test should run multiple threads incrementing a counter and assert that the final result equals the number of successful operations:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

int threadCount = 8;
int incrementsPerThread = 500;
ExecutorService pool = Executors.newFixedThreadPool(threadCount);
CountDownLatch ready = new CountDownLatch(threadCount);
CountDownLatch start = new CountDownLatch(1);
List<Future<?>> futures = new ArrayList<>();

for (int i = 0; i < threadCount; i++) {
    futures.add(pool.submit(() -> {
        ready.countDown();
        start.await();
        for (int n = 0; n < incrementsPerThread; n++) {
            store.increment();
        }
        return null;
    }));
}

ready.await();
start.countDown();
pool.shutdown();
try {
    for (Future<?> future : futures) {
        future.get(30, TimeUnit.SECONDS);
    }
} finally {
    pool.shutdownNow();
}

long expected = (long) threadCount * incrementsPerThread;
assertEquals(expected, readCounter(file));
~~~

This is an illustrative test body assuming `store` and `file` are initialized, and `assertEquals` comes from the test framework. `Future.get` propagates worker exceptions back to the test thread; if a task fails, the test must fail rather than checking only the final count.

Run the same test suite against two variants:

- An unlocked variant to reproduce the lost update.
- A locked variant covering the full read-modify-write to verify the final count equals total successful operations.

Never rely on a single passing test run to conclude there is no race condition. Use barriers/latches to maximize the chance of threads reading state before writing, repeat across iterations, and assert invariants.

## 17. Testing Version Conflicts and Error Recovery

Beyond counters, test:

- Two callers with the same `expectedVersion`: only one commits; the other gets a stale-version conflict.
- Writer hits `IOException` before publication: old version remains readable and caller does not report success.
- Move returns an error or indeterminate state: next run probes target/temp and recovers before retrying.
- Concurrent readers run: every snapshot decodes completely with a valid checksum.
- A thread is interrupted while waiting for a lock: the resource is not held forever.
- Two distinct resource keys: can execute in parallel unless they share a stripe.
- Two identical resource keys: updates are serialized.
- Multiple operations editing a group of files: journal/manifest never exposes half-committed state after restart.

Measure both throughput and lock wait duration. If locks are too broad, correctness holds yet concurrency suffers. Narrow scope only after tests prove invariants are never weakened.

## 18. Boundaries of In-JVM Locks

`synchronized`, `ReentrantLock`, `ReadWriteLock`, and lock stripes only coordinate threads within the same JVM when sharing the exact same lock objects. Another JVM has its own lock registry copy and cannot see monitors or `ReentrantLock` instances of the current process.

If multiple processes can update concurrently:

- Use `FileLock` or a shared lock service with a protocol obeyed by all writers.
- Use versions/generations to detect stale updates.
- Maintain an operation journal and recovery mechanism to handle crashes.
- Consider a single writer process per data store.
- When complex multi-record or multi-file transactions are required, consider a storage engine with built-in concurrency control and transaction logs.

`FileLock` does not turn a read-modify-write into a transaction if it locks only the write step. Inter-process locks must also span the entire read, validation, computation, and write sequence.

## 19. Recommended Safe Update Workflow

An update operation within the same JVM can follow this sequence:

1. Determine a stable resource key and acquire the corresponding lock.
2. Read the current snapshot from file, validating header/checksum and generation.
3. Compare `expectedVersion` if the caller submitted a previously read version.
4. Compute the new state from the current snapshot; validate business rules.
5. Increment the generation using overflow-checked arithmetic.
6. Serialize the entire new snapshot with version and checksum.
7. Write a temporary file in the same directory, write completely, and force per policy.
8. Publish via an atomic move verified on the target provider.
9. Verify commit state when necessary; never return success if the outcome is unclear.
10. Record the outcome and release the lock.

Even for an operation updating a single field, still read the latest version inside the lock before modifying. Never use a long-held cached snapshot object as the write source without verifying the current generation.

## Conclusion

To avoid losing written updates, locks must cover the entire read, modify, and write sequence for the same resource. `synchronized` suits simple in-JVM scopes; `ReentrantLock` and lock striping support finer control and scaling by resource key. Version checks catch callers acting on stale snapshots, while writing temporary files, forcing, and atomic replacement protect publishing each version. These mechanisms address separate layers: atomic rename does not prevent lost updates, and JVM locks do not coordinate across processes. Contention testing, stale-version testing, write-error injection, and concurrent reader tests provide the evidence needed to verify written changes are never lost.
