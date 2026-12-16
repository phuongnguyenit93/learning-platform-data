# Designing Lock Acquisition Order to Prevent Deadlocks

## Lesson Objectives

When multiple threads read or update data concurrently, applications typically use locks to protect shared state. A storage operation may need to lock a record, bucket, index, or store metadata. If threads acquire the same set of locks in different orders, they can wait on each other indefinitely. That state is called a deadlock.

For example, thread A holds the lock for record X and waits for the lock for record Y. At the same time, thread B holds lock Y and waits for lock X. Neither can proceed because each thread holds a resource the other needs.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, deadlocks can halt file read/write operations, causing request queues to back up, workers to stall, and the application to fail to shut down cleanly. The core prevention strategy is defining a consistent lock acquisition order enforced across every code path that can acquire multiple locks.

This lesson covers:

- Conditions that form a deadlock and how to read a lock cycle.
- Designing a global lock order using ranks or resource keys.
- Acquiring multiple locks in a stable order in Java.
- Applying the rule to `synchronized`, `ReentrantLock`, and `ReadWriteLock`.
- Avoiding deadlocks when updating multiple records or multiple files.
- Coordinating in-JVM locks with inter-process `FileLock`.
- Bounding wait times, handling interrupts, and timeouts.
- Diagnosing thread dumps and writing contention tests.

Java examples in this lesson use Java 11 or later.

## 1. What Is a Deadlock?

A deadlock occurs when a group of threads hold locks while waiting for locks held by the other threads in that group. No thread can make progress to release its own lock.

Example with two records:

~~~text
Thread A                         Thread B
--------                         --------
lock(record-X)                   lock(record-Y)
     |                                |
     v                                v
wait(record-Y)                   wait(record-X)
     |                                |
     +----------- deadlock -----------+
~~~

Thread A cannot acquire Y because B holds Y. Thread B cannot acquire X because A holds X. Without timeouts, interrupts, or external intervention, both can wait indefinitely.

A deadlock differs from a slow thread. A slow thread might be waiting on I/O or the OS scheduler and later resume. In a deadlock, a wait cycle exists in which no member of the cycle can release the needed resource on its own.

## 2. Four Conditions for Deadlock

The classic model describes four conditions that must hold simultaneously for a deadlock to occur:

| Condition | Meaning | Application example |
|---|---|---|
| Mutual exclusion | A lock can be held by only one thread at a time | Only one writer updates record X |
| Hold and wait | A thread holds at least one lock while waiting for another | Holding X while waiting for Y |
| No preemption | A lock cannot be arbitrarily taken away from its holder | The JVM does not forcibly revoke a `ReentrantLock` |
| Circular wait | Threads form a cycle waiting on one another | A waits for B, B waits for A |

To prevent deadlocks, break one of these conditions. In storage applications, the most practical and verifiable approach is usually eliminating circular wait via a consistent lock acquisition order.

For instance, if all threads always acquire X before Y, no thread will ever hold Y and wait back for X.

## 3. Deadlock Example with `ReentrantLock`

The following code illustrates the bug when two data-transfer operations lock two records in opposite orders:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class RecordLocks {
    final ReentrantLock x = new ReentrantLock();
    final ReentrantLock y = new ReentrantLock();

    void updateXY() {
        x.lock();
        try {
            y.lock();
            try {
                updateBothRecords();
            } finally {
                y.unlock();
            }
        } finally {
            x.unlock();
        }
    }

    void updateYX() {
        y.lock();
        try {
            x.lock();
            try {
                updateBothRecords();
            } finally {
                x.unlock();
            }
        } finally {
            y.unlock();
        }
    }

    private void updateBothRecords() {
        // Update state protected by both locks.
    }
}
~~~

If `updateXY()` and `updateYX()` run concurrently, one thread can hold X while the other holds Y. Each then waits for the other's lock.

The problem lies in acquisition order, not method names or data types. Adding `try/finally` is necessary to guarantee locks are released upon exiting protected regions, but it does not resolve a deadlock while a thread is waiting for the second lock.

## 4. Global Lock Ordering Rule

Assign a stable order to all locks that can be acquired nested. Every thread must acquire locks in ascending order and release them in reverse order.

Example:

~~~text
Lock rank
   10  Store metadata
   20  Tenant
   30  Bucket
   40  Object / record
   50  Journal
~~~

If an operation needs to lock tenant, bucket, and record, it must acquire ranks 20, 30, and 40 in that sequence. Never hold a rank-40 lock and call a function that acquires a rank-20 lock.

This rule must hold across the entire call graph. A method might not acquire a lock directly, yet call a helper that acquires one. If that helper acquires a lock of lower rank than one already held by the caller, global ordering is violated.

### Proof Why Ascending Order Eliminates Cycles

Treat lock order as a composite sort key `(rank, resourceId)`. Every edge in the lock-wait graph goes strictly from a lower-ordered lock to a higher-ordered lock. A cycle would have to increase along every edge and return to the starting lock. That is impossible when the comparator defines a total order and no backward edges exist. Therefore, circular wait cannot occur.

When two locks share the same type, a stable tie-breaker is needed to order them. Using only a lock type name like `RECORD` is insufficient when an operation needs two different records.

## 5. Choosing Stable Identifier Keys

For multiple objects of the same kind, construct a consistently comparable resource key.

Example:

~~~text
record:customer-0007
record:customer-0042
record:customer-0100
~~~

Guidelines:

- Keys must represent the stable logical identity of the resource.
- The same resource must always yield the exact same key.
- Canonicalization rules must be consistent across all call sites.
- Never use mutable display names as lock identifiers.
- Do not let arbitrary input inject delimiters that alter key structure.
- If locks span multiple types, prefix the type rank before the ID.
- Use a well-defined comparator forming a total order.

If IDs are case-sensitive, never automatically lowercase them. If IDs are case-insensitive, normalize using a fixed rule such as `Locale.ROOT`. For paths, `Path.normalize()` only normalizes syntax; it does not prove two paths point to the same file object across symbolic links or hard links. Whenever possible, lock by logical object ID rather than inferring identity solely from path strings.

## 6. Acquiring Two Locks in a Consistent Order

Simple example using `String.compareTo` to pick the first lock:

~~~java
import java.util.concurrent.locks.ReentrantLock;

static void updateTwo(
        String idA,
        String idB,
        ReentrantLock lockA,
        ReentrantLock lockB) {

    if (idA.equals(idB)) {
        if (lockA != lockB) {
            throw new IllegalArgumentException(
                "The same ID must map to the same lock"
            );
        }
        lockA.lock();
        try {
            updateOne(idA);
        } finally {
            lockA.unlock();
        }
        return;
    }

    if (lockA == lockB) {
        lockA.lock();
        try {
            updateBoth(idA, idB);
        } finally {
            lockA.unlock();
        }
        return;
    }

    boolean aFirst = idA.compareTo(idB) < 0;
    ReentrantLock first = aFirst ? lockA : lockB;
    ReentrantLock second = aFirst ? lockB : lockA;

    first.lock();
    try {
        second.lock();
        try {
            updateBoth(idA, idB);
        } finally {
            second.unlock();
        }
    } finally {
        first.unlock();
    }
}
~~~

All callers must pass the exact locks corresponding to the IDs and use the same comparator. If caller A compares canonicalized IDs while caller B compares display names, the rule is no longer consistent.

When the two IDs are equal, lock only once. With `ReentrantLock`, acquiring the same lock twice on the same thread is valid, but increments the hold count and requires matching unlock counts. Deduplicating keys before acquiring avoids lock-count bugs and clarifies intent.

## 7. Acquiring Multiple Locks for a Dynamic Resource List

A batch operation may update multiple records, such as transferring across multiple accounts or editing related metadata. Never lock in request input order because that order can vary across threads.

Workflow:

1. Canonicalize all resource keys.
2. Deduplicate keys.
3. Sort with a total-order comparator.
4. Acquire locks in sorted order.
5. Execute the operation.
6. Release locks in reverse order.

Example using lock striping to bound lock count:

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.SortedSet;
import java.util.TreeSet;
import java.util.concurrent.locks.ReentrantLock;

final class StripedLocks {
    private static final int STRIPE_COUNT = 256;

    private static final ReentrantLock[] STRIPES = createStripes();

    private static ReentrantLock[] createStripes() {
        ReentrantLock[] locks = new ReentrantLock[STRIPE_COUNT];
        for (int i = 0; i < locks.length; i++) {
            locks[i] = new ReentrantLock();
        }
        return locks;
    }

    private static int stripeIndex(String canonicalKey) {
        return Math.floorMod(canonicalKey.hashCode(), STRIPE_COUNT);
    }

    private static List<ReentrantLock> locksFor(
            Collection<String> resourceIds) {

        SortedSet<Integer> indexes = new TreeSet<>();
        for (String resourceId : resourceIds) {
            String key = canonicalize(resourceId);
            indexes.add(stripeIndex(key));
        }

        List<ReentrantLock> result = new ArrayList<>();
        for (int index : indexes) {
            result.add(STRIPES[index]);
        }
        return result;
    }

    static <T> T withLocks(
            Collection<String> resourceIds,
            IoSupplier<T> action) throws IOException, InterruptedException {

        List<ReentrantLock> acquired = new ArrayList<>();
        try {
            for (ReentrantLock lock : locksFor(resourceIds)) {
                lock.lockInterruptibly();
                acquired.add(lock);
            }
            return action.get();
        } finally {
            for (int i = acquired.size() - 1; i >= 0; i--) {
                acquired.get(i).unlock();
            }
        }
    }

    private static String canonicalize(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid resource ID");
        }
        // Example assumes ID is already canonical per domain rules.
        return id;
    }

    @FunctionalInterface
    interface IoSupplier<T> {
        T get() throws IOException;
    }

    private StripedLocks() {
    }
}
~~~

This example uses 256 fixed striped locks. Multiple resource IDs can hash to the same stripe; this increases contention without compromising correctness as long as all operations use the same mapping rule.

The `withLocks` helper uses `lockInterruptibly()`, so its signature declares `InterruptedException`. If the thread is interrupted after acquiring some stripes, `finally` still releases all acquired locks in reverse order.

Indexes are placed in a `TreeSet`, so locks are acquired in ascending order and each stripe is acquired at most once. Without deduplicating indexes, `ReentrantLock` would allow the same thread to reacquire the lock, requiring matching unlocks and risking bugs when refactoring.

`String.hashCode()` is specified stably across Java string contents. In a multi-language distributed system, do not use this hash for cross-machine partitioning if languages do not share the same algorithm. Lock striping here coordinates threads solely within one process.

## 8. Trade-Offs of Lock Striping vs. Lock Registries

Lock striping uses a fixed pool of locks to protect many resources. It avoids allocating unbounded lock objects as record counts grow.

Benefits:

- Bounded lock memory.
- No need to evict locks from a registry.
- Easy to sort and acquire multiple locks by index.
- Collisions reduce parallelism without sacrificing safety.

Limitations:

- Two unrelated records can share a stripe and wait on each other.
- Too few stripes increases contention.
- Too many stripes increases memory overhead.
- A batch operation may lock multiple stripes due to collisions.

A per-resource-ID registry creates a dedicated lock per entity, reducing unnecessary contention. However, the map can grow forever as new IDs appear. Never naively delete an entry right after unlock: another thread might hold a reference to the old lock while the registry creates a new lock for the same ID, leaving two locks protecting one resource. If lock eviction is needed, use a reference-counted registry or carefully synchronized lifecycle management.

## 9. Using Ranks for Multiple Lock Types

When an operation locks across multiple layers, define a rank enum:

~~~java
enum LockRank {
    STORE(10),
    TENANT(20),
    BUCKET(30),
    RECORD(40),
    JOURNAL(50);

    final int order;

    LockRank(int order) {
        this.order = order;
    }
}
~~~

Each lock can be described as a pair `(rank, resourceId)`. The comparator compares rank first, then resource ID:

~~~java
final class LockKey {
    final LockRank rank;
    final String resourceId;

    LockKey(LockRank rank, String resourceId) {
        this.rank = rank;
        this.resourceId = resourceId;
    }

    LockRank rank() {
        return rank;
    }

    String resourceId() {
        return resourceId;
    }
}

static int compareLockKeys(LockKey left, LockKey right) {
    int byRank = Integer.compare(left.rank().order, right.rank().order);
    if (byRank != 0) {
        return byRank;
    }
    return left.resourceId().compareTo(right.resourceId());
}
~~~

The key rule is that the comparator must yield the exact same result everywhere. When two locks have the same rank, `resourceId` acts as a tie-breaker. If two locks share both rank and `resourceId`, they represent the same logical lock; the registry must return the same lock object or stripe.

## 10. Applying Ordering Rules to `synchronized`

`synchronized` is also a lock and can deadlock. Global ordering must include intrinsic monitors if they are nested alongside `ReentrantLock` or other monitors.

Buggy example:

~~~java
synchronized (lockA) {
    synchronized (lockB) {
        update();
    }
}
~~~

Another call path acquiring `lockB` before `lockA` still forms a wait cycle.

The fix is ordering monitors before entering synchronized blocks:

~~~java
if (idA.equals(idB)) {
    synchronized (lockA) {
        updateOne();
    }
} else {
    Object first = idA.compareTo(idB) < 0 ? lockA : lockB;
    Object second = first == lockA ? lockB : lockA;

    synchronized (first) {
        synchronized (second) {
            updateBoth();
        }
    }
}
~~~

In real code, use private `private final Object` locks rather than locking on `this`, interned strings, or public objects. Locks on public objects can be acquired by external code in orders the class cannot control.

Do not arbitrarily mix monitors and explicit locks. If one thread acquires a monitor then a `ReentrantLock`, while another acquires the `ReentrantLock` then the monitor, deadlocks still happen. Ideally standardize on one mechanism for the same resource scope.

## 11. `ReadWriteLock` and Lock-Upgrade Deadlocks

`ReentrantReadWriteLock` has a read lock and a write lock. Multiple readers can hold the read lock simultaneously, while writers need exclusive access.

A common mistake is holding the read lock and trying to acquire the write lock to upgrade:

~~~java
readLock.lock();
try {
    if (needsUpdate()) {
        writeLock.lock(); // Can wait indefinitely.
        try {
            update();
        } finally {
            writeLock.unlock();
        }
    }
} finally {
    readLock.unlock();
}
~~~

If a thread holding the read lock waits for the write lock, no writer can acquire exclusive access because the read lock is still held. `ReentrantReadWriteLock` does not support read-to-write upgrades this way.

Options:

- Acquire the write lock upfront if the operation may update.
- Release the read lock, acquire the write lock, then recheck the condition because data may have changed.
- Use a version/CAS protocol when appropriate.
- Separate read-and-compute from a version-checked commit step.

You can downgrade a write lock to a read lock by acquiring the read lock while holding the write lock, then releasing the write lock. This direction is supported; you must still obey lock ordering with other resources.

## 12. `StampedLock` and Non-Reentrant Locks

`StampedLock` supports write locks, read locks, and optimistic reads. It is not reentrant. A thread must never acquire a write lock and call a helper that tries to acquire a write lock on the same `StampedLock`, because the helper can block waiting on the very thread already holding the lock.

With optimistic reads, a thread reads data without holding a read lock and then validates the stamp. If a writer intervened, it must re-read under a read lock.

`StampedLock` helps in certain read-heavy structures, yet does not replace ordering rules when an operation acquires multiple locks. Because it is non-reentrant, carefully define which helpers may run while holding a stamp.

## 13. Lock Ordering in File Persistence Operations

A file update operation may involve:

- Store metadata lock.
- Tenant or bucket lock.
- Record lock.
- Journal lock.
- In-JVM locks.
- `FileLock` on a lock file for multi-process coordination.

Define a shared order. For example:

~~~text
1. JVM store lock
2. JVM bucket lock
3. JVM record lock
4. OS FileLock for the corresponding lock file
5. Write journal and publish data
~~~

This is an illustrative order only. Each project must pick an order matching its protocol and enforce it across all code paths.

Never let one thread acquire `FileLock` and then call a helper taking a JVM lock while another path takes the JVM lock first and waits on `FileLock`. Two distinct locking layers can still form a single deadlock cycle.

`FileLock` locks byte ranges of a file to coordinate across processes. Whether it is advisory or mandatory depends on the OS and filesystem. It does not replace `ReentrantLock` for synchronizing threads inside the same JVM. Within one JVM, overlapping already-held file locks can throw `OverlappingFileLockException` rather than waiting; therefore, coordinate threads with an in-JVM lock before requesting a file lock.

## 14. Reducing Lock Hold Duration

The longer a lock is held, the higher the probability of contention and lock convoys. In file persistence applications, I/O can become unexpectedly slow due to devices, antivirus scanners, network filesystems, or cache misses.

Ways to reduce lock hold duration:

- Parse and validate input data before acquiring the lock if independent of locked state.
- Compute new payloads in memory before entering the commit region.
- Never make network calls, invoke plugin callbacks, or run external code while holding a lock.
- Avoid synchronous logging or long tasks inside critical sections when unnecessary.
- Hold locks only for the scope required to guard invariants.
- If writing temporary files outside the lock, verify inside the commit region that version/generation has not changed before publishing.
- Never return references to mutable state after unlocking if callers could modify it outside protection.

I/O cannot always be moved outside the lock. If a sequence must uphold invariants across read-modify-write, a commit mechanism or version check must protect it. Optimizing lock hold time must never introduce lost updates or overwrite newer data.

### Prepare Outside Lock, Verify Inside Lock

A common pattern:

1. Read the current snapshot along with its version.
2. Compute new content outside the lock.
3. Write and verify the staging file.
4. Acquire the commit lock in global order.
5. Re-read the current version.
6. If the version changed, abort or recompute the operation.
7. If the version matches, publish staging and update commit metadata.
8. Release the lock.

This pattern requires a reliable version/generation token. Checking only `mtime` can miss updates or suffer from coarse clock granularity.

## 15. Do Not Invoke External Code While Holding Locks

A callback can call back into the same store or another service. The effective lock order then depends on the callback code and becomes hard to control.

Example:

~~~java
recordLock.lock();
try {
    listener.onRecordUpdated(record);
} finally {
    recordLock.unlock();
}
~~~

If `listener` calls another service that needs a lower-ranked lock or another record's lock, a deadlock can happen.

Create an immutable event/snapshot inside the protected region, release the lock, and then notify the listener:

~~~java
RecordSnapshot snapshot;

recordLock.lock();
try {
    updateRecord();
    snapshot = createSnapshot();
} finally {
    recordLock.unlock();
}

listener.onRecordUpdated(snapshot);
~~~

If a callback must participate inside transaction logic, place it under an explicit protocol with a defined lock order. Never assume callbacks are fast, non-reentrant, or lock-free.

## 16. Timeouts, `tryLock`, and Interrupt Handling

Lock ordering eliminates circular wait wherever obeyed. Still, an application can stall due to contention, paused threads, or other design flaws. Timeouts cap wait duration and provide a controlled exit path.

Example:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

static boolean tryUpdate(
        ReentrantLock first,
        ReentrantLock second,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    boolean firstHeld = false;
    boolean secondHeld = false;

    try {
        firstHeld = first.tryLock(timeout, unit);
        if (!firstHeld) {
            return false;
        }

        secondHeld = second.tryLock(timeout, unit);
        if (!secondHeld) {
            return false;
        }

        updateBoth();
        return true;
    } finally {
        if (secondHeld) {
            second.unlock();
        }
        if (firstHeld) {
            first.unlock();
        }
    }
}
~~~

This snippet only illustrates timeout management and partial acquisition. In real code, `first` and `second` must be sorted in global order before calling. A per-lock timeout can cause total wait time to exceed the expected timeout; when a shared deadline is needed, compute an end timestamp with `System.nanoTime()` and pass remaining time to each `tryLock`.

When `tryLock` is interrupted, propagate `InterruptedException` or handle it per policy and restore the interrupt flag if needed. Never swallow interrupts and continue waiting as if no cancellation occurred.

Timeouts do not prove absence of deadlocks. They only let a thread escape the current wait. If lock order is wrong, concurrent retries can repeat the same deadlock.

## 17. Using `lockInterruptibly` for Cancellable Tasks

For background jobs or cancellable requests, `lockInterruptibly()` lets a thread respond to interrupts while waiting for a lock.

~~~java
import java.util.concurrent.locks.ReentrantLock;

static void updateInterruptibly(
        ReentrantLock lock) throws InterruptedException {

    lock.lockInterruptibly();
    try {
        updateRecord();
    } finally {
        lock.unlock();
    }
}
~~~

If an operation needs multiple locks, acquire them in sorted order and track each acquired lock. If interrupted mid-way, `finally` must release all acquired locks in reverse order.

Never catch `InterruptedException` and ignore it. If a method cannot propagate the exception, call `Thread.currentThread().interrupt()` after cleanup to preserve the cancellation signal.

## 18. Fair Locks, Starvation, and Lock Convoys

Fairness and deadlocks are distinct problems.

- Deadlock: a set of threads form a lock-wait cycle.
- Starvation: a thread repeatedly fails to obtain a resource because others keep jumping ahead.
- Lock convoy: many threads queue behind a long-held lock, degrading throughput.

`new ReentrantLock(true)` enables fair mode, favoring longer-waiting threads per the lock's queue policy. Fair locks can reduce some forms of starvation, yet usually reduce throughput and cannot fix wrong lock acquisition order.

Measure wait times, hold times, and timeout counts before changing fairness. Never enable fair mode globally just because the application once hit a deadlock.

## 19. Deadlocks Across Nested Methods

A subtle bug arises when every method looks correct in isolation:

~~~java
void updateTenant(String tenantId, String recordId) {
    ReentrantLock tenant = tenantLock(tenantId);
    tenant.lock();
    try {
        updateRecord(recordId);
    } finally {
        tenant.unlock();
    }
}

void updateRecord(String recordId) {
    ReentrantLock record = recordLock(recordId);
    record.lock();
    try {
        updateTenantMetadata();
    } finally {
        record.unlock();
    }
}
~~~

The tenant-level method locks tenant before record, whereas the record-level method can lock record first and then call back into tenant. Two threads entering through different entry points can form a cycle.

Lock ordering must be examined across the entire call graph, not per method. A helpful practice is building a table:

| Method | Locks it may acquire | Locks already held on call |
|---|---|---|
| `updateTenant` | Tenant, Record | None |
| `updateRecord` | Record, Journal | May already hold Tenant |
| `rebuildIndex` | Store, Bucket | May already hold Record |
| `cleanup` | Store, Bucket, Record | None |

If a method can be called while the caller holds a higher-ranked lock and the method acquires a lower-ranked lock, restructure the code or pass an already-acquired ordered lock context.

## 20. Designing APIs to Make Order Violations Difficult

Avoid letting every class arbitrarily pull locks from a shared registry without rules. Design a centralized API:

- `withResourceLocks(keys, action)` accepts a key set and sorts them automatically.
- A `LockManager` owns the comparator and ID canonicalization.
- Methods inside the locked region have clear names like `updateLocked`, called only when the caller already holds the right locks.
- Never expose raw lock objects outside the module.
- Optionally enable lock-order assertions in test or debug environments.

Example separation of responsibilities:

~~~text
Public API
   |
   v
LockManager.withLocks(resourceKeys)
   |
   +-- normalize keys
   +-- deduplicate
   +-- sort by global order
   +-- acquire in ascending order
   |
   v
Repository.updateLocked(...)
   |
   +-- assumes required locks are held
   +-- performs state transition
   |
   v
release in reverse order
~~~

A central API makes rules easier to verify. Still, `updateLocked` helpers must have restricted visibility or strict contracts; if callers can invoke them arbitrarily, they can bypass lock acquisition.

## 21. Diagnosing Deadlocks with Thread Dumps

When an application hangs, capture a thread dump to inspect which thread is waiting on which lock and who holds it.

Common tools:

~~~bash
jcmd <pid> Thread.print
~~~

or:

~~~bash
jstack <pid>
~~~

Inside the JVM, `ThreadMXBean` can detect certain deadlocks involving monitors and ownable synchronizers:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

static void reportDeadlockedThreads() {
    ThreadMXBean bean = ManagementFactory.getThreadMXBean();
    long[] ids = bean.findDeadlockedThreads();

    if (ids == null || ids.length == 0) {
        return;
    }

    ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
    for (ThreadInfo info : infos) {
        System.err.println(info);
    }
}
~~~

`findDeadlockedThreads()` can detect cycles involving intrinsic monitors and ownable synchronizers like `ReentrantLock`. It does not detect all application waits—for example, a thread waiting on a network response whose response handler depends on that blocked thread.

Additional useful logs:

- Thread name and operation ID.
- Resource key being waited on.
- Currently held resource keys if tracked by the system.
- Wait start timestamp.
- Lock rank or acquisition order.
- Timeout, interrupt, and retry counts.

Never log sensitive record payloads just to diagnose locks.

## 22. Testing Lock Ordering

A deadlock test must create controlled contention. Running random threads and hoping a deadlock shows up is unreliable.

Use `CountDownLatch` or `CyclicBarrier` to launch threads nearly simultaneously, and `Future.get(timeout, unit)` to ensure tests never hang forever.

Scenarios to test:

| Scenario | What to verify |
|---|---|
| Two threads update A and B in opposite request orders | Both use the same lock order |
| Batch with duplicate IDs | Each key's lock is acquired only once |
| Batch containing multiple resources | Comparator produces deterministic order |
| Interrupt mid-acquisition | Already acquired locks are released |
| Timeout on second lock | First lock is released |
| Exception inside critical section | All locks released in `finally` |
| Two IDs hash to the same stripe | Same stripe is not locked twice |
| Nested helpers | Global rank is never violated |
| Readers and writers | No deadlock across read/write protocol transitions |
| JVM locks and `FileLock` | All call sites obey the same order |

### Example Test with Timeout

~~~java
import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

@Test
void oppositeInputOrderCompletes() throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    Future<?> first = null;
    Future<?> second = null;
    try {
        first = pool.submit(() -> {
            ready.countDown();
            start.await();
            updateResources(Arrays.asList("record-A", "record-B"));
            return null;
        });
        second = pool.submit(() -> {
            ready.countDown();
            start.await();
            updateResources(Arrays.asList("record-B", "record-A"));
            return null;
        });

        if (!ready.await(2, TimeUnit.SECONDS)) {
            throw new AssertionError("Worker threads were not ready");
        }
        start.countDown();
        first.get(3, TimeUnit.SECONDS);
        second.get(3, TimeUnit.SECONDS);
    } finally {
        start.countDown();
        if (first != null) {
            first.cancel(true);
        }
        if (second != null) {
            second.cancel(true);
        }
        pool.shutdownNow();
    }
}
~~~

`updateResources` in the test must route through a key-sorting `LockManager` and propagate `InterruptedException` so `cancel(true)` can stop tasks waiting on locks. The test must run both tasks truly concurrently; running them sequentially tests no contention.

Timeouts are a safety cap for tests, not mathematical proof that no schedule can ever deadlock. Repeat stress tests with varied IDs and input orders.

## 23. Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Acquiring locks in request order | Two requests in reverse order can deadlock | Canonicalize, deduplicate, and sort keys |
| Each module defines its own comparator | Different call paths use different orders | Use one shared `LockManager` |
| Holding high-rank lock then calling method taking low-rank lock | Creates backward edge in lock graph | Redesign call graph or acquire all locks upfront |
| Forgetting unlock on exception | Lock held long-term or forever | Use `try/finally` |
| Using only timeouts without fixing order | Errors repeat under load | Fix the root circular wait |
| Deleting lock registry entry right on unlock | Two locks protect one ID | Use striping or safe lifecycle/ref-counting |
| Upgrading read lock to write lock | Thread self-blocks waiting for exclusive access | Release read, acquire write, and recheck |
| Callbacks while holding locks | Callbacks acquire other locks or re-enter | Release lock, then emit immutable event |
| `FileLock` and JVM locks lack shared order | Deadlock across two lock layers | Define unified acquisition order |
| Using fair locks to cure deadlocks | Circular wait still exists | Enforce global lock ordering |

## 24. Process for Implementing Lock Ordering

When introducing lock ordering into a storage repository, follow this sequence:

1. Inventory all locks in use: monitors, `ReentrantLock`, read/write locks, lock striping, and `FileLock`.
2. Identify the logical resource each lock protects.
3. Assign a rank to each lock category.
4. Pick stable resource keys and a total-order comparator for locks of equal rank.
5. Build a single `LockManager` to canonicalize, deduplicate, and sort locks.
6. Update multi-record operations to acquire locks in ascending order.
7. Audit nested methods and callbacks to uncover reverse lock-acquisition edges.
8. Establish the order between JVM locks and file locks.
9. Use `try/finally` or lock-management helpers to release in reverse order.
10. Add timeouts or interrupts for tasks requiring cancellation.
11. Log wait durations and resource key details.
12. Test two requests with opposite input orders, batches, exceptions, and interrupts.

## Design Checklist

Before shipping concurrency control to production, confirm:

- Have all lock types that may be acquired nested been inventoried?
- Does every lock type have an explicit rank?
- Do equal-rank locks have a stable tie-breaker?
- Do resource keys represent the exact same resource across all call sites?
- Are lock lists canonicalized, deduplicated, and sorted before acquisition?
- Are locks released in reverse order inside `finally`?
- Can any nested helper acquire a lower-ranked lock?
- Do callbacks or external I/O execute inside critical sections?
- Does `ReadWriteLock` have any read-to-write upgrade paths?
- Do JVM locks and `FileLock` share a unified order?
- Are timeouts and interrupts handled without losing cancellation signals?
- Are thread dumps and metrics available to investigate lock waits?
- Are multi-threaded tests run with reversed resource orders?
- Does the lock registry risk unbounded growth or premature eviction?

## Conclusion

Deadlocks commonly appear when threads acquire the same group of locks in different orders. Naming locks or adding `try/finally` is not enough to eliminate wait cycles. Define a global lock order, canonicalize resource keys, sort and deduplicate before acquiring multiple locks, and release them in reverse order.

In file storage applications, the rule must encompass metadata, tenant, bucket, record, journal, and cross-process `FileLock` locks. Combining a centralized `LockManager`, short critical sections, timeouts/interrupts, thread dumps, and contention tests keeps concurrent operations progressing without stalling on lock order.
