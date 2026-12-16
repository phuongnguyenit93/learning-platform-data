# Managing Locks by Path or by Object Key

When multiple threads within the same JVM access file data concurrently, the application needs a coordination rule to prevent conflicting operations. One common approach is locking by **file path**: all read/write operations on the same path share one lock. Another approach is locking by **business object**: operations on the same customer, order, or record ID share one lock, even if the object's data spans one or multiple files.

These two locking styles protect different boundaries. Path locking protects a specific file resource. Object locking protects logical state and multi-step operations for a business entity. Choosing the wrong lock scope can lead to lost updates, inconsistent data, deadlocks, or reduced parallelism.

This lesson belongs to module `DATA_PERSISTENCE_FILE_PERSISTENCE`, where Java applications use `Path`, `Files`, record formats, and directory layouts for persistent storage. Examples use Java 11 or later. The focus is on thread coordination within a single process; in-JVM locks do not automatically coordinate with another JVM or process.

## Objectives

After this lesson, you can:

- Distinguish path-based locks, object-ID-based locks, and object-instance monitors.
- Choose locks broad enough to protect the entire read-modify-write operation.
- Use `synchronized`, `ReentrantLock`, and `ReentrantReadWriteLock` appropriately.
- Build a safe lock registry with `ConcurrentHashMap` or use striped locks.
- Canonicalize path keys and recognize aliases caused by relative paths, symbolic links, or filesystem differences.
- Avoid memory leaks in lock registries, race conditions during lock eviction, and deadlocks.
- Test correctness when multiple threads concurrently access a file or an object.
- Distinguish in-JVM locks from `FileLock` used for inter-process coordination.

## 1. Why Are In-Process Locks Needed?

Suppose an application has two threads concurrently updating the balance in `accounts/A-1001.dat`. Both read `100`, the first thread adds `20`, and the second thread subtracts `10`. Without coordination, the two threads can sequentially write `120` and `90`; the final result loses one update.

This is a read-modify-write bug. Individual calls to `Files.readString`, `Files.writeString`, or `FileChannel.write` may complete normally, but the business sequence is not executed as a coordinated unit.

A lock creates a critical section: at any given time only the thread holding the lock may execute the protected operation. Other threads must wait or handle timeouts/cancellation per policy.

```text
Thread A                  Thread B
   |                         |
   | acquire lock            | acquire lock -> wait
   v                         |
 read current value          |
 calculate new value         |
 write / publish             |
   |                         |
 release lock                |
                             v
                       acquire lock
                       read latest value
                       calculate new value
                       write / publish
                       release lock
```

A lock only works if all potentially conflicting code paths follow the same convention. A single thread bypassing the lock can still break every other thread's assumptions.

## 2. Choosing Lock Scope: Path or Object?

| Lock style | What the lock represents | When to use | Risk if chosen poorly |
|---|---|---|---|
| By path | A specific file location | Multiple operations touch the same file regardless of which service calls them | Two different paths pointing to the same file may use two different locks. |
| By object ID | A stable business entity | An object spans multiple files or multi-step updates needing consistency | Object copies with the same ID using separate monitors will not coordinate. |
| By object instance | A specific Java object | Multiple threads share a single aggregate instance | Two instances representing the same record do not share a monitor. |
| By bucket/stripe | A group of keys mapped into a fixed lock array | Need to bound lock registry memory | Unrelated objects may share a lock, reducing concurrency. |

### Example of Choosing by Path

If each customer is stored in its own file and updates affect exactly one file, locking by path can be a natural fit:

```text
data/customers/C-1001.json  -> lock for C-1001.json
data/customers/C-1002.json  -> lock for C-1002.json
```

Two threads updating two different customers can run in parallel; two threads updating the same customer are serialized.

### Example of Choosing by Business Object

If an order is stored across `orders/<id>.json`, `orders/<id>.index`, and an attachment metadata file, updating an order may alter multiple paths. Locking by order ID protects the entire logical state of the order inside one critical section.

If you lock only each individual file, a reader could observe the new JSON alongside the old index. Object locking coordinates related update sequences, provided every reader and writer follows the convention and publication state is properly designed.

## 3. `synchronized`: Locking on an Object Monitor

In Java, every object has a monitor. A `synchronized (object)` block allows only one thread at a time to enter a synchronized block on that object monitor. Monitors are reentrant: a thread already holding a monitor can re-enter another synchronized block on that same object.

```java
final class CustomerCache {
    private final Object monitor = new Object();
    private CustomerState state;

    CustomerState read() {
        synchronized (monitor) {
            return state;
        }
    }

    void update(CustomerState next) {
        synchronized (monitor) {
            state = next;
        }
    }
}
```

Here, `monitor` is a private object that is never replaced during `CustomerCache`'s lifetime. Both methods use the same monitor to coordinate.

### Why Should You Not `synchronized(path)`?

`Path` implements `equals()` to compare two path values, yet Java monitors are based on **object identity**, not `equals()`. Two threads can create two distinct `Path` instances representing the same path:

```java
Path first = Path.of("data", "records", "A-1.dat");
Path second = Path.of("data/records/A-1.dat");

System.out.println(first.equals(second)); // May be true with the same provider
System.out.println(first == second);      // false: two distinct objects
```

`synchronized(first)` and `synchronized(second)` lock two different monitors even though the paths are equal under `equals()`. Likewise, never use `synchronized(new Object())` inside each call because every thread creates its own monitor.

### When to Use `synchronized`?

- State is owned by a single object instance.
- Critical sections are short and do not require timeouts or interruptible waiting.
- You want concise syntax that automatically releases the monitor on block exit.

Avoid holding a monitor during slow I/O whenever possible. I/O can block on the device or filesystem for a long time, stalling other threads. However, if protecting a full read-modify-write, never release the lock mid-way and then write based on stale data; redesign transaction boundaries or use an appropriate commit/versioning mechanism.

## 4. `ReentrantLock`: Explicit Locking

`ReentrantLock` provides explicit lock and unlock operations. Compared with `synchronized`, it supports:

- `lockInterruptibly()` to wait while remaining responsive to interrupts.
- `tryLock()` to attempt immediate acquisition or wait with a timeout.
- Optional fairness at construction time.
- Multiple `Condition` objects for threads waiting on different conditions.

Example:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class RecordUpdater {
    private final Lock lock = new ReentrantLock();

    void update() {
        lock.lock();
        try {
            readModifyAndWrite();
        } finally {
            lock.unlock();
        }
    }
}
```

`unlock()` must be in `finally`; if code throws an exception before unlocking, other threads may wait forever. Only the thread that acquired the lock may call `unlock()`.

### Interruptible Waiting

```java
void updateInterruptibly() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        readModifyAndWrite();
    } finally {
        lock.unlock();
    }
}
```

If the thread is interrupted while waiting, `lockInterruptibly()` throws `InterruptedException` and the thread does not own the lock. Never call `unlock()` for an acquisition that did not succeed.

### Timeout When Waiting for a Lock

```java
boolean updateWithTimeout() throws InterruptedException {
    if (!lock.tryLock(500, java.util.concurrent.TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        readModifyAndWrite();
        return true;
    } finally {
        lock.unlock();
    }
}
```

Timeouts prevent the application from waiting forever under high contention. When returning `false`, the caller needs a clear policy: retry with backoff, return a busy error, or enqueue the request. Never proceed with the operation outside the lock after a timeout.

### Fairness

`new ReentrantLock(true)` requests fair mode, favoring threads that have waited longer according to the lock's queue. Fairness reduces starvation risk but usually lowers throughput. The default non-fair mode can perform better under low contention. Measure under your workload; fairness is not an absolute guarantee of business completion order.

## 5. Read/Write Locks with `ReentrantReadWriteLock`

When data is read frequently and updated less often, `ReentrantReadWriteLock` lets multiple readers hold the read lock concurrently, while writers require the exclusive write lock.

```java
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class CustomerRecord {
    private final ReadWriteLock lock = new ReentrantReadWriteLock();
    private CustomerState state;

    CustomerState read() {
        lock.readLock().lock();
        try {
            return state.copy();
        } finally {
            lock.readLock().unlock();
        }
    }

    void update(CustomerState next) {
        lock.writeLock().lock();
        try {
            state = next;
        } finally {
            lock.writeLock().unlock();
        }
    }
}
```

Multiple readers can run concurrently when no writer holds the write lock. Writers must wait for active readers to release the read lock and block new readers while holding the write lock.

The example returns `state.copy()` so callers do not hold a mutable reference and modify state after the read lock is released. If `CustomerState` is immutable, you can return the immutable instance directly.

### Lock Upgrade Rule

Never hold the read lock and try to acquire the write lock on the same `ReentrantReadWriteLock` to upgrade. A thread holding the read lock waits for the write lock, while the write lock waits for all read locks to be released; deadlock results.

If you need to update after reading:

1. Acquire the read lock and read the needed data.
2. Release the read lock.
3. Acquire the write lock.
4. Re-read or verify the current version.
5. Update and release the write lock.

Re-verifying is critical because state may have changed between releasing the read lock and acquiring the write lock.

### When Is a Read-Write Lock Not Beneficial?

If read durations are short, contention is low, or writes are frequent, read/write lock management overhead can outweigh its benefit. If reads spend a long time opening/parsing files, concurrent readers may still be bottlenecked by the filesystem and device. Benchmark before replacing `ReentrantLock` with a read-write lock.

## 6. Path-Based Lock Registry

A service can be invoked across multiple object instances. In that case, a `private final Lock lock` field inside each service instance fails to protect the same file because each service owns its own lock. A central registry mapping a path key to a lock can be used instead.

```java
import java.nio.file.Path;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class PathLockRegistry {
    private final ConcurrentMap<Path, ReentrantReadWriteLock> locks =
            new ConcurrentHashMap<>();

    Lock readLock(Path path) {
        return lockFor(path).readLock();
    }

    Lock writeLock(Path path) {
        return lockFor(path).writeLock();
    }

    private ReentrantReadWriteLock lockFor(Path path) {
        Path key = path.toAbsolutePath().normalize();
        return locks.computeIfAbsent(key,
                ignored -> new ReentrantReadWriteLock());
    }
}
```

`ConcurrentHashMap.computeIfAbsent` ensures mapping creation for the same key is safely coordinated. Every caller using the same registry and key receives the same `ReentrantReadWriteLock`.

Example using the lock when replacing a file:

```java
void replace(Path target, byte[] content) throws IOException {
    Lock lock = pathLocks.writeLock(target);
    lock.lock();
    try {
        // The entire read-modify-write and publication stay in the critical section.
        byte[] current = readCurrentIfPresent(target);
        byte[] next = applyBusinessUpdate(current, content);
        writeTempAndPublish(target, next);
    } finally {
        lock.unlock();
    }
}
```

`readCurrentIfPresent`, `applyBusinessUpdate`, and `writeTempAndPublish` represent application logic. The example shows the lock spanning reading old state, computing new state, and publishing. Locking only around `Files.move` would still allow two writers to read the same old version, compute two independent results, and overwrite each other.

### Limitations of a Non-Evicting Lock Registry

The registry example above retains a lock for every path ever accessed. If the set of paths is finite and bounded, this is simple. If the application continuously processes millions of new IDs/paths, the map can grow unboundedly and retain unused locks.

Do not solve this by calling `locks.remove(key)` right after `unlock()`. Another thread may already hold a reference to the old lock and be waiting; once the entry is removed, a new thread creates a different lock for the same key. Two threads can then enter the critical section under two different locks.

Safer options:

- Keep a long-lived registry when the key set is bounded and sized upfront.
- Use striped locks with a fixed count to bound memory.
- Use a properly synchronized reference-counted registry that evicts only when there are zero holders and zero waiters; this is more complex and requires thorough testing.
- Use cached objects/aggregates with a clear lifecycle, provided two independent locks are never created for the same logical key.

## 7. Striped Locks to Bound Memory

Striped locks preallocate a fixed number of locks. Each key maps to a stripe by hash. Two different keys can land on the same stripe and wait on each other, yet the same key always maps to the same stripe in the same registry.

```java
import java.nio.file.Path;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class StripedPathLocks {
    private final ReentrantReadWriteLock[] stripes;

    StripedPathLocks(int stripeCount) {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount must be positive");
        }
        stripes = new ReentrantReadWriteLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantReadWriteLock();
        }
    }

    Lock readLock(Path path) {
        return stripeFor(path).readLock();
    }

    Lock writeLock(Path path) {
        return stripeFor(path).writeLock();
    }

    private ReentrantReadWriteLock stripeFor(Path path) {
        Path key = path.toAbsolutePath().normalize();
        int index = Math.floorMod(key.hashCode(), stripes.length);
        return stripes[index];
    }
}
```

With more stripes, the probability of two independent paths sharing a lock decreases, though collisions can still happen. Collisions only reduce concurrency; they do not corrupt data as long as all callers compute keys consistently.

Choose stripe count based on concurrent threads and key distribution. Too few stripes force unrelated operations to wait; too many increase memory, though still bounded. Benchmark on a realistic workload.

## 8. Canonicalizing Paths Before Locking

A registry only works if the same resource always produces the same key. The following strings can syntactically represent the same location:

```text
data/records/A-1.dat
./data/records/A-1.dat
/app/data/records/A-1.dat
```

If the working directory is `/app`, `toAbsolutePath().normalize()` collapses those relative forms into the same absolute form. However, lexical normalization does not resolve every physical alias.

### `normalize()` Does Not Resolve Symbolic Links

Two paths can differ yet traverse a symbolic link to the same file:

```text
/app/data/records/A-1.dat
/app/data-alias/records/A-1.dat  -> symlink to /app/data
```

`normalize()` does not resolve symbolic links, so two keys may differ. If the application allows aliases, two threads can acquire two different locks while modifying the same object concurrently.

### Conditional `toRealPath()`

For an existing file or directory, `toRealPath()` resolves the real path and symbolic links by default. However, it requires the path to be resolvable at call time, can fail on non-existent files, and does not eliminate race conditions if the directory tree changes afterward.

For a new file, one strategy is calling `toRealPath()` on the existing parent directory and appending the validated filename. Even then, protect the parent directory against symbolic link swaps and ensure all callers obey the same convention.

### Prefer Logical Keys When Possible

If the application knows a stable record ID, locking by ID is usually more reliable than inferring identity from physical paths:

```text
customer-id = 6f... -> lock key "customer:6f..."
```

Paths can change when moving directories, switching partitions, or changing storage roots; logical IDs remain unchanged. A single layout layer responsible for mapping IDs to paths avoids multiple representations of the same data.

### Filesystem Differences

`Path.equals()` and `hashCode()` follow the provider. Some filesystems are case-insensitive while others are case-sensitive; Unicode rules and separators can also differ. Do not automatically lowercase all paths because that can alter meaning on case-sensitive filesystems. Use a single root, a single provider, and one consistent naming convention across the entire registry.

Besides symbolic links, hard links can also make two different names reference the same file data. `toRealPath()` handles symbolic links but does not necessarily unify hard-link names into one key. If the application permits hard links or multiple physical aliases, locking by logical record ID is usually easier to control than locking by path.

## 9. Locking by Business ID or Object

If a logical object has multiple files or multi-step operations needing consistency, the registry can key on ID instead of `Path`:

```java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class CustomerLockRegistry {
    private final ConcurrentMap<UUID, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    ReentrantLock lockFor(UUID customerId) {
        return locks.computeIfAbsent(customerId,
                ignored -> new ReentrantLock());
    }
}
```

The caller acquires the lock by customer ID and can then update the record, index, and related metadata inside the same critical section:

```java
void updateCustomer(UUID customerId, CustomerChange change)
        throws IOException {
    ReentrantLock lock = customerLocks.lockFor(customerId);
    lock.lock();
    try {
        Customer current = loadCustomer(customerId);
        Customer updated = apply(current, change);
        persistCustomer(updated);
        updateCustomerIndex(updated);
    } finally {
        lock.unlock();
    }
}
```

The example holds one logical lock across both payload and index updates. However, if two operations updating two different customers both modify a global index, per-customer-ID locks alone do not protect that global index. You need an additional index lock, a dataset-level lock, or a dedicated index update mechanism.

### Locking on the Object Instance Itself

If the application guarantees only a single aggregate instance exists per record in a central cache, the lock can live inside the object:

```java
final class CustomerAggregate {
    private final UUID id;
    private final ReentrantLock lock = new ReentrantLock();
    private CustomerState state;

    CustomerAggregate(UUID id, CustomerState initial) {
        this.id = id;
        this.state = initial;
    }

    CustomerState snapshot() {
        lock.lock();
        try {
            return state.copy();
        } finally {
            lock.unlock();
        }
    }

    void change(CustomerChange change) {
        lock.lock();
        try {
            state = state.apply(change);
        } finally {
            lock.unlock();
        }
    }
}
```

`CustomerState.copy()` and `apply()` represent immutable application logic. This is simple when all callers share the exact same instance. If two repositories load two separate `CustomerAggregate` instances for the same UUID, each object has its own lock and they do not coordinate. In that case, use a per-ID registry or ensure the identity map guarantees a single instance.

## 10. Path Locks and Object Locks May Need Coordination

Two locking layers can protect different scopes:

- An object lock protects a business operation on a customer/order.
- A path lock protects a physical file shared by multiple services.

For instance, two different operations might update `global-index.dat`, even though each holds a different customer ID lock. A path lock for the index prevents conflicting writes. Conversely, locking only the index does not protect consistency between the index and each customer's payload.

If an operation needs multiple locks, define a consistent acquisition order. For example:

1. Acquire the object lock by ID.
2. Acquire the index lock by fixed name.
3. Execute read-modify-write and publication.
4. Release locks in reverse order.

Every code path must use the same order. If thread A acquires the object lock then waits for the index lock, while thread B acquires the index lock then waits for the object lock, the two can deadlock.

For multiple object IDs, sort IDs in a stable order before acquiring locks. For multiple paths, canonicalize keys and sort with the same comparator. Do not rely on `HashMap` iteration order or request input order.

## 11. Keeping the Critical Section Broad Enough Without Over-Locking

The lock must span the full sequence of operations whose correctness depends on one another. For read-modify-write, the scope usually includes:

1. Reading the current version.
2. Checking the version or business preconditions.
3. Computing new content.
4. Writing the temporary file and verifying it.
5. Publishing the new version.

Locking only the final step lets two writers compute from the same stale snapshot and overwrite each other. Yet holding the lock while parsing huge payloads or waiting on slow I/O can increase contention. You can optimize with optimistic concurrency:

- Read data and version without holding a lock for long.
- Compute the new result outside the critical section.
- Acquire the write lock.
- Re-read the current version.
- If the version changed, discard the result and recompute; if unchanged, commit.

Optimistic concurrency reduces lock hold duration but adds complexity and requires versioning/compare-and-set logic. Do not use it if the operation produces side effects that cannot be safely repeated.

## 12. Do Not Confuse JVM Locks with `FileLock`

`synchronized`, `ReentrantLock`, `ReadWriteLock`, and lock registries only coordinate threads within the same process when those threads share the exact same lock objects. Another Java process has its own registry and knows nothing about the current JVM's locks.

`FileChannel`'s `FileLock` is a file-level locking mechanism for coordinating across processes per provider and OS capabilities. It has its own rules and limitations:

- Locks may be advisory; all processes must follow the protocol.
- Behavior on network filesystems depends on the provider and server.
- Overlapping locked regions within the same JVM can throw `OverlappingFileLockException` rather than waiting like a `ReentrantLock`.
- File locks do not automatically protect heap object state.
- File locks do not replace checksums, commit markers, or recovery.

If an application runs multiple threads in one JVM and multiple JVMs open the same store, both layers are usually needed: in-JVM locks to coordinate threads, and `FileLock` or an inter-process mechanism to protect the shared store. Design a consistent acquisition order between the two lock types to prevent deadlocks.

## 13. Common Design Mistakes

### Creating a New Lock per Call

Threads creating their own `new ReentrantLock()` do not coordinate with other threads. Locks must be shared via an object, registry, or stripe.

### Locking on `Path` Objects Instead of Equivalent Keys

`synchronized` monitors rely on object identity. With `ReentrantLock`, use a registry keyed on canonicalized paths with consistent `equals`/`hashCode`.

### Locking Only Around the Move Call

Two writers can still read the same stale state and produce two results; serialized moves merely decide who overwrites last. The lock must cover read-modify-write or use version checking.

### Unsafe Lock Map Eviction

Deleting an entry right after unlock can create two locks for the same key while another thread is waiting on the old lock. Use stripes or properly designed reference counting.

### Locking Object Instances When Multiple Instances Share an ID

Two objects representing the same record have separate monitors. Use an identity map or a per-logical-ID registry.

### Holding Locks Too Long

Network calls, user callbacks, or unbounded I/O can hold locks and stall other threads. Hold locks only for the invariants they protect, configure timeouts/backpressure, and move work outside the critical section when possible.

### Acquiring Multiple Locks Out of Order

Two threads can acquire locks in opposite orders and deadlock. Enforce a global order across every code path.

### Assuming In-JVM Locks Protect Multiple Processes

Each JVM has its own memory and registry. Use `FileLock` or an appropriate distributed/inter-process mechanism if multiple processes access the same store.

## 14. Testing Locks and Correctness

Concurrency tests should use `CountDownLatch`, `CyclicBarrier`, or `ExecutorService` to create controlled contention. Never rely on `Thread.sleep()` hoping two threads interleave at the right moment.

Scenarios to test:

1. Multiple threads increment the same counter or update the same record; the final result must match the exact update count.
2. Two threads lock the same path via two equivalent `Path` representations; verify they map to the same key per application convention.
3. Two different paths updated concurrently; verify they are not unintentionally serialized when using a per-path map.
4. Two object instances with the same logical ID; verify the per-ID registry coordinates them.
5. A thread throws an exception inside the critical section; verify the lock is still released.
6. A thread is interrupted while waiting in `lockInterruptibly`; verify it does not call `unlock()` without owning the lock.
7. `tryLock` times out; verify the operation does not execute outside the lock.
8. Two threads acquire multiple locks; verify consistent ordering prevents deadlocks.
9. Multiple distinct keys hash to the same stripe; verify data stays accurate despite higher contention.
10. Test lock registry growth as path count rises and verify memory-bounding policies.

Example test skeleton using latches:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

void verifyConcurrentUpdates() throws InterruptedException {
    int workers = 8;
    int updatesPerWorker = 10_000;
    AtomicInteger value = new AtomicInteger();
    CountDownLatch ready = new CountDownLatch(workers);
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(workers);

    for (int i = 0; i < workers; i++) {
        pool.submit(() -> {
            ready.countDown();
            try {
                start.await();
                for (int n = 0; n < updatesPerWorker; n++) {
                    value.incrementAndGet();
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        });
    }

    ready.await();
    start.countDown();
    pool.shutdown();
    if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
        pool.shutdownNow();
        throw new IllegalStateException("Workers did not finish");
    }

    int expected = workers * updatesPerWorker;
    if (value.get() != expected) {
        throw new AssertionError("Expected " + expected + " but got " + value.get());
    }
}
```

The example uses `AtomicInteger` to illustrate thread-coordination testing; it does not directly test `PathLockRegistry`. When testing a registry, replace the counter with a read-modify-write operation on a temporary file and verify the final record/version/checksum. In real tests, collect exceptions from `Future` instances rather than swallowing failures inside tasks.

## 15. Process for Choosing and Implementing Locks

1. Identify the invariant to protect: a single file, a single object, multiple related files, or a shared index.
2. Choose a stable key: canonical path, UUID/record ID, or a unique object instance.
3. Choose the primitive: `synchronized` for a simple monitor; `ReentrantLock` for timeouts/interrupts; `ReadWriteLock` when read concurrency helps.
4. Establish a single shared lock source: an aggregate field, central registry, or striped locks.
5. Canonicalize keys and specify handling for aliases, symlinks, filesystem providers, and case sensitivity.
6. Cover the entire read-modify-write or use optimistic version checks.
7. Define multi-lock acquisition order and timeouts/backpressure.
8. Define lock registry lifecycle and avoid evicting entries while waiters exist.
9. Add `FileLock`/inter-process mechanisms if multiple JVMs or processes exist.
10. Test contention, exceptions, interruption, deadlocks, and registry memory usage.

## Hands-On Exercise

Build a `PathLockRegistry` for a customer store using `ConcurrentHashMap<Path, ReentrantReadWriteLock>`. Canonicalize every key using a configured absolute root and `normalize()`. Write a service updating customers with a write lock spanning read, modify, temporary file write, and atomic move. Spawn multiple threads updating the same customer and verify zero lost updates.

Next, create a `StripedPathLocks` version with a fixed stripe count. Run the same workload and compare throughput, latency, and how often two independent paths are serialized due to collisions. Document how you selected the stripe count.

Finally, replace path locking with customer UUID locking to update both the record and the index. Instantiate two object instances with the same UUID and verify the per-ID registry still coordinates them. Add a test acquiring two locks in opposite orders to reproduce a deadlock, then fix it with global lock ordering. Conclude by explaining the limitations of JVM locks when a second Java process accesses the same data directory.
