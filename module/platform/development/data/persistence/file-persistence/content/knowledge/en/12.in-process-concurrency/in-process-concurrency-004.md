# Using Read-Write Locks by Data Scope

In a file-backed Java application, multiple threads may concurrently read a record or update that record. If all operations execute without coordination rules, a reader can read at the exact moment a writer is replacing the file, or two writers can read the same stale version and overwrite each other's changes.

A read-write lock allows multiple readers to access the same data scope concurrently, while a writer requires exclusive access. By choosing an appropriate lock scope, the application can preserve per-record consistency while still allowing independent records to be processed in parallel.

This lesson belongs to **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing persistent file storage in Java via **Path**, **Files**, record formats, and directory organization. A read-write lock is a synchronization mechanism within a single JVM process; it coordinates threads accessing shared data, but does not by itself replace inter-process locks, atomic writes, integrity checks, or flushing data down to the storage device.

Examples use APIs available from Java 11 onward, such as **Files.readString** and **Files.writeString**.

## 1. Problems When Multiple Threads Access a File Concurrently

Suppose the file account-1001.dat stores an account's balance and revision. Two threads want to update it concurrently:

~~~text
Thread A                        Thread B
--------                        --------
Read balance = 100
                                Read balance = 100
Add 20
                                Subtract 10
Write balance = 120
                                Write balance = 90
~~~

The final result is 90 or 120 depending on write order. The correct value honoring both requests must be 110. This is a **lost update**: one update is lost because both writers relied on the same stale state.

Another scenario happens when a reader opens the file while a writer writes directly:

~~~text
Writer                          Reader
------                          ------
Open file with TRUNCATE_EXISTING
                                Read empty file
Write new header
                                Read header but incomplete payload
Write payload
Close file
~~~

The reader can observe an intermediate state or encounter parse errors. Using a temporary file and atomic replacement reduces this window; a read-write lock ensures threads within the same process adhere to a consistent access protocol.

Operations such as Files.readString, Files.writeString, or FileChannel.write do not automatically coordinate with other calls. If multiple threads invoke them concurrently, the application must design synchronization at the repository or storage service layer.

## 2. What Is ReadWriteLock?

Java provides the **ReadWriteLock** interface in java.util.concurrent.locks. It manages two kinds of locks:

- **Read lock:** allows multiple threads to hold the read lock simultaneously, as long as no writer holds the write lock.
- **Write lock:** only one thread may hold the write lock; while a writer holds the lock, other readers and writers must wait.

The commonly used implementation is **ReentrantReadWriteLock**.

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReadWriteLock lock = new ReentrantReadWriteLock();

Lock readLock = lock.readLock();
Lock writeLock = lock.writeLock();
~~~

Basic coordination rules:

| Lock state | New reader | New writer |
|---|---|---|
| Nobody holds the lock | Can enter | Can enter |
| One or more readers hold the read lock | Can enter alongside other readers | Must wait |
| A writer holds the write lock | Must wait | Must wait |
| A writer is waiting | Depends on fairness policy and current state | Must wait for the lock-holding writer |

The read lock lets multiple threads read concurrently because they do not mutate the protected data. The write lock is exclusive so an update sequence is not interleaved with other readers or writers in the same scope.

Locks only apply to code paths using **that exact same lock instance**. If each request creates a new ReentrantReadWriteLock, requests do not coordinate with each other even when accessing the same file.

## 3. Choosing Lock Scope by Data

Lock scope determines which operations must wait on each other. For file storage, you can choose:

- **One store-wide lock:** all read/write operations share a single lock. Easy to reason about, but a writer updating one record blocks readers of all other records.
- **One lock per file or record:** operations on the same record coordinate; different records can run in parallel.
- **One lock per group or shard:** records in the same group share a lock. Fewer locks, though contention can occur between independent records.
- **Byte-range locking:** useful for positional file formats, though determining overlapping ranges and lock ordering is more complex.

For example, if each account is a separate file, locking by account ID is usually a sensible scope:

~~~text
Store
 |
 +-- account-1001.dat  <--> Lock 1001
 |
 +-- account-1002.dat  <--> Lock 1002
 |
 +-- account-1003.dat  <--> Lock 1003
~~~

Here, two readers of account-1001.dat can run concurrently. A writer of account-1001.dat must wait for active readers and prevents new readers from entering until the update finishes. A reader of account-1002.dat can still proceed because it uses a different lock.

Lock scope must match the **business consistency unit**. If a transaction updates two records simultaneously, locking each record individually over disjoint intervals may not suffice. In that case, lock both records in a stable order or use a transaction lock spanning the entire operation.

## 4. Read Lock for Read Operations

A read operation should hold the read lock for the entire duration it needs to observe consistent data:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Optional;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;

final class RecordReader {
    private final ReadWriteLock lock;
    private final Path file;

    RecordReader(ReadWriteLock lock, Path file) {
        this.lock = lock;
        this.file = file;
    }

    Optional<String> read() throws IOException {
        Lock read = lock.readLock();
        read.lock();
        try {
            try {
                return Optional.of(
                    Files.readString(file, StandardCharsets.UTF_8)
                );
            } catch (NoSuchFileException ex) {
                return Optional.empty();
            }
        } finally {
            read.unlock();
        }
    }
}
~~~

finally is mandatory to guarantee the lock is released whether the read succeeds or throws an exception. Do not call unlock outside finally, because an error branch could leave the lock held permanently and cause other threads to wait forever.

The example treats a missing file as a non-existent record. In a real application, the store's root directory must be created and checked separately; if the entire storage directory disappears, that may indicate a store structural error rather than a normal absent record.

If reading and parsing data in the same operation, hold the read lock until a consistent snapshot has been constructed. Do not release the lock immediately after opening the file if reading continues outside the lock and a writer can publish a new version.

### 4.1. Returning a Snapshot Instead of Mutable State

If a read method returns a mutable object, releasing the read lock does not stop the caller from mutating that object. The lock protects the shared data scope in the store, not objects already returned outside.

Prefer:

- Returning immutable types such as String, immutable records, or read-only DTOs.
- Making a deep copy if the object contains mutable collections or nested mutable objects.
- Never returning internal shared byte arrays or collections directly.
- If returning a byte array, making a copy before releasing the lock or returning it to the caller.

Example with a byte array:

~~~java
byte[] snapshot;

Lock read = lock.readLock();
read.lock();
try {
    snapshot = Files.readAllBytes(file);
} finally {
    read.unlock();
}

return snapshot;
~~~

The array is freshly allocated by readAllBytes, so callers can modify the copy without altering internal repository data. If the repository holds a shared cached array, call clone before returning it.

## 5. Write Lock for Update Operations

A writer needs the write lock across the entire read-modify-write sequence if the new result depends on current data.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;

final class RecordWriter {
    private final ReadWriteLock lock;
    private final Path file;

    RecordWriter(ReadWriteLock lock, Path file) {
        this.lock = lock;
        this.file = file;
    }

    void replace(String content) throws IOException {
        Lock write = lock.writeLock();
        write.lock();
        try {
            Files.writeString(file, content, StandardCharsets.UTF_8);
        } finally {
            write.unlock();
        }
    }
}
~~~

This example illustrates lock scope, though Files.writeString by default truncates the old file before writing new content. For important records, replace direct writes with a temporary-file write, verification, and safe publication workflow.

Crucially, the write lock must cover all steps that need consistency. If only the Files.writeString call is locked while reading prior data occurs outside the lock, two writers can still read the same old revision and sequentially overwrite results based on that revision.

## 6. The Lock Must Span the Read-Modify-Write Sequence

An update such as adding to a balance must hold the write lock from reading the current value until publishing the new value:

~~~java
Lock write = lock.writeLock();
write.lock();
try {
    Account current = readAccount(file);
    Account updated = current.deposit(amount);
    validate(updated);
    writeAtomically(file, updated);
} finally {
    write.unlock();
}
~~~

During this span:

1. The writer acquires exclusive access.
2. Reads the current version.
3. Computes the new state from the version just read.
4. Validates invariants and business rules.
5. Writes the temporary file and verifies it.
6. Publishes the new version.
7. Releases the write lock.

A reader obeying the same lock can only read before the writer begins or after the writer finishes. It cannot read in the middle of the update sequence.

Do not release the write lock after reading and then compute and write, if the result depends on the state just read. To shorten lock hold time, you can use optimistic concurrency: read the generation, compute outside the lock, acquire the write lock, re-read the generation, and commit only if the generation is unchanged. If the generation changed, recompute or report a conflict.

## 7. Example Repository Using Striped Locks

A practical option is a fixed-size array of locks, called **lock striping**. Each record ID maps to a stripe via its hash. This avoids creating an unbounded number of lock objects for every ID.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.function.UnaryOperator;

public final class FileRecordStore {
    private final Path root;
    private final ReentrantReadWriteLock[] stripes;

    public FileRecordStore(Path root, int stripeCount) throws IOException {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount must be greater than 0");
        }

        this.root = root.toAbsolutePath().normalize();
        Files.createDirectories(this.root);

        this.stripes = new ReentrantReadWriteLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantReadWriteLock();
        }
    }

    private static void validateId(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid record ID");
        }
    }

    private ReentrantReadWriteLock lockFor(String id) {
        validateId(id);
        int index = Math.floorMod(id.hashCode(), stripes.length);
        return stripes[index];
    }

    private Path fileFor(String id) {
        validateId(id);
        return root.resolve("record-" + id + ".dat");
    }

    public Optional<String> read(String id) throws IOException {
        Lock read = lockFor(id).readLock();
        read.lock();
        try {
            try {
                return Optional.of(
                    Files.readString(fileFor(id), StandardCharsets.UTF_8)
                );
            } catch (NoSuchFileException ex) {
                return Optional.empty();
            }
        } finally {
            read.unlock();
        }
    }

    public void update(
            String id,
            UnaryOperator<Optional<String>> change) throws IOException {
        Objects.requireNonNull(change, "change");

        Lock write = lockFor(id).writeLock();
        write.lock();
        try {
            Path target = fileFor(id);
            Optional<String> current;

            try {
                current = Optional.of(
                    Files.readString(target, StandardCharsets.UTF_8)
                );
            } catch (NoSuchFileException ex) {
                current = Optional.empty();
            }

            Optional<String> next =
                Objects.requireNonNull(change.apply(current), "next");

            if (next.isPresent()) {
                publish(target, next.get());
            } else {
                Files.deleteIfExists(target);
            }
        } finally {
            write.unlock();
        }
    }

    private void publish(Path target, String content) throws IOException {
        Path temp = Files.createTempFile(root, ".record-", ".tmp");
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            try {
                Files.move(
                    temp,
                    target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING
                );
            } catch (AtomicMoveNotSupportedException ex) {
                throw new IOException(
                    "Filesystem does not support atomic move", ex
                );
            }
        } catch (IOException | RuntimeException ex) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                ex.addSuppressed(cleanupFailure);
            }
            throw ex;
        }
    }
}
~~~

This example illustrates a repository for text records:

- read uses the read lock of the corresponding stripe.
- update uses the write lock for the entire read, transform, and publish sequence.
- publish writes a temporary file in the same directory, calls force(true), and requests an atomic move.
- Record IDs restrict allowed characters so arbitrary path segments cannot be injected.

All threads operating on the same store must share a single FileRecordStore instance or a shared lock registry. Creating two repository instances with two separate stripe arrays for the same directory means their locks do not coordinate.

If two different IDs map to the same stripe, they share a lock and may wait on each other even though their data is independent. This is **false contention**, which affects performance but does not compromise correctness. Increasing the stripe count reduces contention at the cost of more lock objects.

This code is not a complete portable crash-durability guarantee. The behavior when replacing an existing target file with ATOMIC_MOVE depends on the provider; REPLACE_EXISTING does not guarantee identical semantics across all filesystems. Test against the actual deployment provider. Calling force(true) on a file also does not automatically sync directory metadata after a rename on all platforms.

## 8. Choosing Stripe Count vs. Per-Key Locks

Lock striping is suitable when record counts are large or unknown upfront. Stripe count is a configuration parameter:

- Too few stripes: many independent records share locks, reducing parallelism.
- Too many stripes: consumes extra memory and management overhead without further gains.
- Stripe count should be chosen based on concurrent threads, hot record count, and workload characteristics.

If the set of data keys is small, bounded, and managed, a per-ID lock map can be used:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReentrantReadWriteLock;

private final ConcurrentHashMap<String, ReentrantReadWriteLock> locks =
    new ConcurrentHashMap<>();

private ReentrantReadWriteLock lockFor(String id) {
    return locks.computeIfAbsent(
        id,
        ignored -> new ReentrantReadWriteLock()
    );
}
~~~

computeIfAbsent safely creates and publishes a lock per key when multiple threads request it concurrently. However, the map can grow unboundedly as the system processes many distinct IDs.

The change function in the repository example runs while the write lock is held. Therefore, it should be a fast, deterministic transformation that does not make network calls or wait on external services. If the callback holds the lock too long, all readers and writers on the same stripe must wait.

Do not arbitrarily delete locks from the map. Another thread may already hold a reference to the old lock while another thread creates a new lock for the same ID; two threads then believe they locked the same record while actually using different lock instances. If per-ID lock eviction is needed, reference counting and safe lock lifecycle management are required. For many systems, fixed striping is simpler and less error-prone.

## 9. Canonicalizing Keys by Exact Data Identity

Every path reaching the same record must select the same lock. If one place uses ID User-01 and another uses user-01, or one uses a relative path while another uses an absolute path, they can acquire two different locks for the same logical data.

Standardize:

- Business ID normalization rules.
- Case-sensitivity rules.
- Mapping from ID to filename.
- Handling of aliases or equivalent paths.
- Name encoding rules when IDs contain Unicode or special characters.

Do not automatically lowercase IDs if business semantics treat case as significant. Nor should unnormalized Path strings be used directly as keys if the same file can be referenced in multiple ways.

In the example above, IDs allow only A-Z, a-z, digits, underscores, and hyphens; the same string selects both the stripe and the filename. If the application has different identity rules, write a single canonicalize function and use its output in both places.

## 10. Fairness and Writer Starvation Risk

ReentrantReadWriteLock uses a non-fair policy by default. When readers arrive continuously, a writer can wait for a long time depending on scheduling and lock state.

A fair lock can be created:

~~~java
ReadWriteLock fairLock = new ReentrantReadWriteLock(true);
~~~

Fair mode favors longer-waiting threads according to the lock's queueing policy, reducing the risk of one operation type starving. In return, throughput can be lower because fewer opportunities exist for newly arriving readers to barge in together.

Fairness is not an absolute completion-time guarantee. OS scheduling, I/O duration, callbacks, and other locks can still delay threads. Moreover, zero-argument tryLock calls can acquire the lock immediately if available without respecting fairness ordering; avoid them if you rely on fair wait ordering.

Choose fair mode when writer or reader wait latency matters more than peak throughput. Choose non-fair mode for read-heavy loads when benchmarks show throughput is the priority, while still monitoring lock wait times.

## 11. Reentrancy and Lock Upgrade Rules

ReentrantReadWriteLock is reentrant: a thread holding the write lock can reacquire the write lock; a thread holding the read lock can acquire additional read locks. A write owner can also acquire the read lock.

However, **you cannot safely upgrade from a read lock to a write lock** by holding the read lock and waiting for the write lock. If two threads both hold read locks and both wait for the write lock, they wait on each other forever because each thread still holds a read lock blocking writers.

Do not write:

~~~java
Lock read = lock.readLock();
Lock write = lock.writeLock();

read.lock();
try {
    if (needsUpdate()) {
        write.lock(); // Can deadlock when upgrading from read to write.
        try {
            update();
        } finally {
            write.unlock();
        }
    }
} finally {
    read.unlock();
}
~~~

A straightforward approach is to release the read lock, acquire the write lock, and recheck the condition because data may have changed between the two lock acquisitions:

~~~java
Lock read = lock.readLock();
Lock write = lock.writeLock();

boolean updateNeeded;
read.lock();
try {
    updateNeeded = needsUpdate();
} finally {
    read.unlock();
}

if (updateNeeded) {
    write.lock();
    try {
        if (needsUpdate()) {
            update();
        }
    } finally {
        write.unlock();
    }
}
~~~

The second check must run inside the write lock. Otherwise, another thread may have updated the data after the first check.

### 11.1. Downgrading from Write Lock to Read Lock

The reverse direction works: a writer acquires the read lock while still holding the write lock, then releases the write lock. The remaining read lock protects the snapshot until the thread finishes reading.

~~~java
Lock read = lock.readLock();
Lock write = lock.writeLock();

write.lock();
try {
    updateData();

    read.lock(); // Acquire read lock while still holding write lock.
} finally {
    write.unlock();
}

try {
    inspectUpdatedSnapshot();
} finally {
    read.unlock();
}
~~~

This technique is called **lock downgrading**. It is useful when a thread just finished updating and needs to continue reading the new state without letting another writer intervene between the two phases. Not every application needs this; if you only need to return an immutable snapshot, create the snapshot under the write lock and release it.

## 12. Do Not Hold Locks While Waiting on External Services

A lock should protect shared data, not lock an entire long workflow. Holding the write lock during HTTP calls, queue waits, or long CPU computations blocks other readers and writers in the same scope.

Guidelines:

- Perform necessary I/O within the lock scope when it is part of a consistent operation.
- Avoid calling network services or uncontrolled callbacks while holding locks.
- Prepare independent data before acquiring the lock.
- If computation depends on previously read state, use versions/generations and revalidate under the write lock before committing.
- Do not call custom code that might acquire additional locks without a defined lock order.

For file updates, write and force durations can be long. If consistency requires readers not to observe a record being replaced, holding the write lock through publication is appropriate. If data is stored as immutable generations and readers read committed snapshots, shorter lock holds can be designed.

## 13. Locking Multiple Records and Acquisition Ordering

A transfer operation may update two accounts. If thread A locks account 1001 then waits for 1002, while thread B locks 1002 then waits for 1001, the two threads deadlock.

~~~text
Thread A                         Thread B
--------                         --------
Holds lock 1001                  Holds lock 1002
Waits for lock 1002              Waits for lock 1001
        \                        /
         \------ DEADLOCK -------/
~~~

The standard solution is acquiring locks in a global order, such as sorting canonicalized IDs before locking:

1. Canonicalize all IDs.
2. Deduplicate IDs.
3. Sort in a deterministic order.
4. Acquire each lock in that order.
5. Execute the transaction.
6. Release locks in reverse order inside finally.

When using lock striping, sort by **distinct stripe index** and deduplicate stripes before acquiring locks. If two IDs map to the same stripe and a thread acquires the same lock multiple times, reentrancy works but requires balancing exact unlock counts. Deduplicating stripes makes the flow cleaner.

Lock ordering must be obeyed by every code path in the application. If one module locks in ascending ID order while another locks in reverse order, deadlocks can still occur.

## 14. Using `lockInterruptibly` and Timeouts for Controlled Stopping

lock waits until the lock is acquired and does not respond to interrupts by throwing InterruptedException. In services requiring controlled thread shutdown, you can use:

~~~java
import java.util.concurrent.locks.Lock;

static void updateInterruptibly(Lock write) throws InterruptedException {
    write.lockInterruptibly();
    try {
        updateRecord();
    } finally {
        write.unlock();
    }
}
~~~

lockInterruptibly can throw InterruptedException before or while waiting for the lock. If the calling layer cannot propagate the exception, restore the interrupt flag:

~~~java
try {
    write.lockInterruptibly();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

tryLock(timeout, unit) can bound wait time:

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;

static void updateWithTimeout(Lock write)
        throws IOException, InterruptedException {
    if (!write.tryLock(500, TimeUnit.MILLISECONDS)) {
        throw new IOException("Record is currently being updated by another operation");
    }
    try {
        updateRecord();
    } finally {
        write.unlock();
    }
}
~~~

If tryLock returns false, the thread does not own the lock and must not call unlock. If acquisition succeeded, always release in finally.

Timeout is a business decision: the application can return a transient error, retry with backoff, or enqueue the request. Do not retry immediately in a tight loop, as that increases contention and extends wait times for all threads.

## 15. Read-Write Locks Do Not Replace `FileLock`

ReentrantReadWriteLock only coordinates threads sharing the same lock instance within a single JVM. If two independent Java processes open the same data directory, each process can have its own ReentrantReadWriteLock and neither sees the other's locks.

| Mechanism | Primary scope | Purpose |
|---|---|---|
| ReentrantReadWriteLock | Threads in the same JVM and same instance | In-process read/write coordination |
| synchronized | Threads locking the same monitor in the JVM | Synchronizing code blocks or state |
| FileLock | File-region locking per OS/provider support | Coordinating between protocol-compliant processes |
| Distributed lock | Multiple machines or nodes | Coordinating via a shared service or storage system |

When both thread safety and cross-JVM coordination are needed, the application can combine an in-process lock with FileLock. Establish a consistent lock order and hold FileLock throughout the operation requiring coordination.

FileLock is typically cooperative; a process that skips locking can still write if the OS allows it. Locking behavior on network filesystems also depends on protocol and configuration. Moreover, overlapping locked regions within the same JVM can cause OverlappingFileLockException; FileLock is not a drop-in replacement for read/write locks among threads.

Never use an in-JVM read-write lock to claim data is safe from writers in another process.

## 16. Visibility and Memory Consistency

Locks not only coordinate access but also establish memory synchronization relationships. Under the Lock contract, an unlock operation on a lock synchronizes-with subsequent successful lock operations on that same lock.

This ensures reading threads observe memory modifications performed by a writer before releasing the lock, provided both obey the exact same lock instance.

However, locks do not protect:

- State accessed via a code path that bypasses the lock.
- A mutable object returned outside and modified after releasing the lock.
- Files modified by another process.
- Data written to the OS page cache that has not yet been synced to the device.
- A multi-file transaction lacking a commit protocol.

In-JVM memory synchronization and on-device data durability are separate layers. After a write lock is released, other threads can see the new state in memory or through the filesystem, but that does not prove the data is durable across power loss.

## 17. Fairness, Starvation, and Performance

Read-write locks can boost throughput under heavy read loads where readers do not block each other. However, they carry overhead:

- Tracking reader and writer counts.
- Managing waiting threads.
- Transitioning state between read and write modes.
- Writer waiting under continuous readers.
- Contention when multiple data items hash to the same stripe.

If read operations are very short or thread counts are small, synchronized or a simple ReentrantLock can be easier to understand and just as fast or faster. ReadWriteLock pays off when reads are frequent enough, long enough, and multiple readers can execute in parallel.

Benchmark with a representative workload:

- Read/write ratio.
- Number of hot records.
- Concurrent thread count.
- Record size.
- I/O and force duration.
- Number of stripes or locks.
- Fair vs. non-fair mode.
- p95/p99 latency and throughput.

Do not use getReadLockCount, hasQueuedThreads, or queued thread counts to make transaction correctness decisions. Those observed values can change right after reading and are suitable only for monitoring or diagnostics.

## 18. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Creating a new lock per request | Requests do not coordinate | Use a shared registry or stripes |
| Locking the whole store for every operation | Unnecessary loss of parallelism | Scope locks per record or shard |
| Locking only writes while read-modify runs outside | Lost updates | Hold write lock across the full read-modify-write |
| Holding read lock while waiting for write lock | Deadlock or indefinite wait | Release read, acquire write, and recheck |
| Releasing lock before finishing reading | Reader may observe changing state | Build a snapshot inside the lock scope |
| Returning shared mutable objects | Callers mutate data outside lock scope | Return copies or immutable objects |
| Arbitrarily removing locks from map | Two lock instances protect the same ID | Use stripes or safe reference-counted lifecycle |
| Holding lock during network calls | Other readers/writers blocked too long | Separate preparation and version verification |
| Acquiring multiple locks without order | Deadlocks | Sort locks by a global order |
| Using JVM locks across multiple processes | Does not stop external writers | Add FileLock or inter-process coordination |
| Confusing unlock with data durability | Data loss on crash | Use force/sync and a separate commit protocol |

## 19. Testing Read-Write Locks

Tests must verify both correctness and concurrency, not merely that a method returns the expected value on one thread.

| Scenario | How to test | Result to verify |
|---|---|---|
| Multiple readers on same record | Use CountDownLatch so multiple threads read concurrently | Readers can enter the read section together |
| Writer waits for readers | Hold read lock, then request write lock from another thread | Writer enters only after readers unlock |
| Readers wait for writer | Hold write lock, then request read lock | Readers enter only after writer unlocks |
| Two writers on same ID | Run many concurrent updates | No lost updates; final revision is accurate |
| Two different IDs | Update two records on different stripes | Both operations can progress in parallel |
| Hash collision | Pick IDs mapping to the same stripe | Only increases contention, never corrupts data |
| I/O exception | Force read/write to throw IOException | Lock is always released in finally |
| Interrupt while waiting | Use lockInterruptibly then interrupt thread | Thread stops per policy without holding lock |
| Lock upgrade | Test read-to-write paths | Does not hold read lock while waiting for write lock |
| Multiple locks | Have threads update multiple IDs | Consistent lock order, no deadlocks |
| Access outside repository | A code path bypasses the lock | Tests expose protocol violation |
| Multiple JVMs | Run two processes accessing concurrently | Confirm read/write locks do not coordinate across processes |
| Crash during publish | Stop process around move step | Reader recovers a valid committed version |

Use CountDownLatch, CyclicBarrier, or Phaser to coordinate ordering in tests rather than relying on Thread.sleep. Sleep only creates probabilistic contention and does not guarantee threads enter the exact target region.

For lost-update tests, initialize a value and have multiple writers increment it a fixed number of times. After all finish, check that the final value and revision match expectations. Run tests repeatedly at varying concurrency levels to expose synchronization bugs.

## 20. Process for Choosing Scope and Using Locks

Before implementing, answer:

1. Which data unit must be read as a consistent snapshot?
2. Can two records be updated independently?
3. Does one business operation update multiple records simultaneously?
4. Do all threads go through the same repository or lock registry?
5. Do other JVM processes or external tools modify the directory?
6. Do readers receive mutable objects or shared buffers?
7. Does lock hold time include slow I/O or network calls?
8. What level of fairness or lock-wait timeout is required?
9. Are generations/versions needed to detect concurrent updates?
10. How are temporary file writing, force, move, and recovery coordinated?

A common design for a single-JVM file store is:

- Use lock striping by record ID to bound lock count.
- Use read locks for snapshot creation.
- Use write locks across the entire read-modify-write and commit sequence.
- Return immutable objects or copies.
- Use temporary files and validation before publishing.
- Track versions to detect stale or conflicting updates.
- Add FileLock if multiple JVMs must coordinate on the same filesystem.
- Use force/sync and backups according to separate durability requirements.

## 21. Principles to Preserve in Source Code

- Choose lock scope based on the data's consistency unit.
- Use the exact same lock instance for all threads operating on the same scope.
- Allow multiple readers simultaneously via read locks.
- Use exclusive write locks for updates.
- Hold the write lock throughout read-modify-write when the result depends on current state.
- Use finally to release every acquired lock.
- Never upgrade directly from a read lock to a write lock.
- Canonicalize IDs before mapping to locks and filenames.
- Use fixed stripes or safe per-ID lock lifecycle management.
- Return immutable snapshots or copies so callers cannot mutate data outside the lock.
- Acquire multiple locks in a global order to avoid deadlocks.
- Keep lock durations short without breaking transaction consistency.
- Never confuse in-JVM locks with FileLock or distributed locks.
- Never confuse unlock with flush, force, or durable commit.
- Test contention with deterministic synchronization primitives and multi-threaded workloads.

Read-write locks let an application allow multiple threads to read the same data scope while protecting updates exclusively. Their value depends on choosing the right scope, sharing the exact same lock instance, and covering the full operation sequence requiring consistency. Combined with safe file writing, versioning, inter-process locking, and recovery procedures, they form part of reliable storage design in Java.
