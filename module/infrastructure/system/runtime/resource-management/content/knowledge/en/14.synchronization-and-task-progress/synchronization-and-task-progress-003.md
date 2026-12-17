# Multi-Lock Acquisition Ordering and Deadlock Prevention

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to handle bottlenecks or leaks. When multiple threads access shared resources concurrently, locks help protect state and maintain consistency. However, if threads acquire multiple locks in different orders, they can wait for one another indefinitely. That phenomenon is called **deadlock**.

A key prevention rule is to **establish a global ordering when acquiring multiple locks**. Every code path must follow the same order, regardless of which business operation a thread is executing. When all threads acquire locks strictly in a consistent order, a wait cycle cannot form among the locks following that rule. This lesson explains how to design lock ordering, handle dynamic lock sets, bound wait times, and investigate deadlocks in Java applications as well as at the database layer.

## 1. Locks and Critical Sections

A **lock** is a synchronization mechanism that restricts concurrent access to a region of shared state or a shared resource. A thread must own the lock before entering the critical section; upon completion, the thread must release the lock so other threads can proceed.

Java provides several common mechanisms:

- `synchronized`: uses intrinsic monitors attached to objects or classes.
- `ReentrantLock`: explicit lock with APIs such as `tryLock`, interruptible acquisition, and `Condition`.
- `ReentrantReadWriteLock`: separates read locks and write locks.
- `StampedLock`: supports read/write locks and optimistic reads with distinct semantics.
- Database-layer locks: row locks, table locks, advisory locks, or locks managed by transactions/database engines.

A lock protects an invariant, such as preventing two accounts from being debited simultaneously in a way that loses balance updates, or preventing a cache map from being observed mid-update. The scope of a critical section should be short and contain only operations that need protection.

### Reentrant locks

Some locks in Java are reentrant: a thread holding a lock can reacquire the same lock without blocking itself. Both `synchronized` and `ReentrantLock` are reentrant. Reentrancy avoids certain deadlocks caused by nested calls on the same lock, but it does not prevent deadlocks between two or more different locks.

For example, thread A holds lock X and waits for Y; thread B holds Y and waits for X. The fact that X and Y are both reentrant does not help because each thread is waiting for a lock held by the other thread.

## 2. What Is a Deadlock?

**Deadlock** occurs when a group of threads is stuck in a circular wait state: each thread holds at least one resource and waits for a resource held by another thread in the group. No thread can make progress to release the resources it holds.

Two-lock example:

```text
Thread A                         Thread B
--------                         --------
holds Lock X                     holds Lock Y
waits for Lock Y                 waits for Lock X
       \\                         //
         neither thread proceeds
```

Thread A cannot acquire Y until B releases Y. Thread B cannot acquire X until A releases X. Since each thread only releases its lock after finishing the blocked work, both can wait forever.

### Code example causing deadlock

```java
final class SharedState {
    private final Object lockA = new Object();
    private final Object lockB = new Object();

    void updateAThenB() {
        synchronized (lockA) {
            pauseBriefly();
            synchronized (lockB) {
                update();
            }
        }
    }

    void updateBThenA() {
        synchronized (lockB) {
            pauseBriefly();
            synchronized (lockA) {
                update();
            }
        }
    }
}
```

If both methods run concurrently, one thread can hold `lockA` while the other holds `lockB`. When each thread tries to enter the second lock, they form a wait cycle. `pauseBriefly()` only helps illustrate the probability of occurrence; deadlocks do not require sleep and can happen under natural scheduling.

In the snippet above, `pauseBriefly()` and `update()` are placeholder business functions whose implementations are omitted to focus on monitor acquisition order.

### Distinguishing deadlock, contention, starvation, and livelock

- **Contention:** multiple threads need the same lock; some must wait, but the thread holding the lock finishes and the system continues progressing.
- **Starvation:** a thread is repeatedly denied CPU or locks while other threads progress; may result from fairness, priorities, or unbalanced load.
- **Livelock:** threads remain active and continuously yield/change state or retry, but complete no useful work.
- **Deadlock:** threads form a resource wait cycle and no thread in the cycle can progress to release resources.

A long lock wait alone is not enough to conclude deadlock. You must determine whether there is an ownership/wait cycle or simply contention, starvation, or a task blocked on a dependency.

## 3. The Four Coffman Conditions

A classic deadlock can occur when four conditions hold simultaneously:

1. **Mutual exclusion:** a resource can be owned by only one thread at a time.
2. **Hold and wait:** a thread holds one resource while waiting for another resource.
3. **No preemption:** the system does not safely forcibly revoke a lock from the owning thread.
4. **Circular wait:** there exists a cycle of threads each waiting for a resource held by the next thread.

Deadlock prevention means breaking at least one condition. In applications, mutual exclusion is usually required to protect invariants; forcibly taking locks from another thread is generally unsafe. Therefore, two practical design approaches are avoiding hold-and-wait by acquiring all required locks by rule, or avoiding circular wait via a global lock ordering.

### Wait-for graph

Deadlocks can be modeled with a wait-for graph:

- Nodes are threads or transactions.
- An edge `A → B` indicates A is waiting for a resource held by B.
- A directed cycle in the graph indicates deadlock when the corresponding edges are waits that cannot self-resolve.

In the example above, there is a cycle `Thread A → Thread B → Thread A`. Deadlock detection systems typically search for cycles in a wait-for graph or lock ownership graph.

## 4. Global Lock Ordering

**Global lock ordering** is the rule of assigning a consistent order to all locks that may be acquired in a nested fashion. A thread may only acquire a lock with a higher rank than the locks it currently holds; when multiple locks are needed, always acquire in ascending order and release in reverse order.

Example convention:

```text
Lock rank 10: application configuration
Lock rank 20: cache
Lock rank 30: accounts
Lock rank 40: audit state

Acquire order: 10 -> 20 -> 30 -> 40
Release order: 40 -> 30 -> 20 -> 10
```

If every code path follows this order, no thread holding a higher rank will wait for a lower rank. A wait cycle would require ranks to strictly increase and then return to the initial rank, which is impossible. This is why global ordering eliminates circular wait among locks within the same ordering system.

### Ordering must be stable and unique

Do not base ordering on:

- Values that can mutate while threads run.
- Element order in a `HashMap` or unordered collection.
- Arrival order of requests at the server.
- Display names that may duplicate or change.
- Identity hash codes without handling collisions.

Use an immutable, unique rank within the lock domain, such as a unique account ID or a fixed resource-type order. If multiple lock types have their own IDs, use a composite order key like `(lockTypeRank, resourceId)`.

### Lock ordering is an architectural contract

The rule must apply across every code path, not just the method currently being edited. If one method acquires `cacheLock` then `accountLock`, while another acquires `accountLock` and invokes a callback that may acquire `cacheLock`, the rule is broken even though each method looks reasonable in isolation.

Document lock ranks clearly in docs/code, encapsulate multi-lock operations in a shared API, and review every call path with nested locking. When adding a new lock type, define its rank before code begins using it.

## 5. Example: Transferring Money Between Two Accounts

Suppose each account has a lock protecting its balance. A transfer needs to lock both source and destination accounts so no other transaction observes a partial update.

If transaction A transfers from account 1 to 2 while transaction B transfers from 2 to 1, locking in parameter order can cause deadlock:

```text
Transfer A: lock(account 1) -> lock(account 2)
Transfer B: lock(account 2) -> lock(account 1)
```

The solution is to always lock the account with the smaller ID first, regardless of which account is source or destination.

```java
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    final long lockOrderId; // Unique, immutable ID
    final ReentrantLock lock = new ReentrantLock();
    long balance;

    Account(long lockOrderId, long openingBalance) {
        this.lockOrderId = lockOrderId;
        this.balance = openingBalance;
    }
}

final class TransferService {
    void transfer(Account source, Account destination, long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (source == destination) {
            return;
        }

        Account first = source.lockOrderId < destination.lockOrderId
            ? source : destination;
        Account second = first == source ? destination : source;

        first.lock.lock();
        second.lock.lock();
        try {
            if (source.balance < amount) {
                throw new IllegalStateException("insufficient balance");
            }
            source.balance -= amount;
            destination.balance += amount;
        } finally {
            second.lock.unlock();
            first.lock.unlock();
        }
    }
}
```

The example assumes `lockOrderId` is unique and immutable across all accounts that may be locked together; all reads/writes to `balance` follow the same lock. If IDs can collide, another unique rank or composite order key is needed. Do not use a user-editable ID for ordering if it can change after the account is created.

Because both transfers acquire accounts in ascending ID order, transfers from 1 to 2 and from 2 to 1 both acquire lock 1 before lock 2. One transaction may wait, but no two-lock hold/wait cycle can form.

## 6. Acquiring Multiple Locks from a Dynamic Resource Set

In practice, a task may need to lock multiple resources selected at runtime, such as updating a group of accounts or multiple cache shards. Do not lock in the order of the input collection because two requests can contain the same resources in different orders.

Safe procedure:

1. Deduplicate resources by stable identity/ID.
2. Build a list of locks paired with immutable ranks.
3. Sort ascending by rank.
4. Acquire sequentially according to the sorted list.
5. If acquisition fails or is interrupted, release all already-acquired locks in reverse order.
6. Run the critical section once all locks are acquired.
7. Release all locks in reverse order inside `finally`.

Reverse-order release is not the sole condition for avoiding deadlock, but it gives code a stack-like structure that is easier to review and aligns with standard nesting rules.

### Avoid locking the same lock twice

If the input list contains the same resource twice, code may acquire the same lock twice. With reentrant locks, this increments the hold count and requires unlocking the exact number of times; with non-reentrant locks, it can self-deadlock. Deduplicate before acquiring and define resource identity clearly.

## 7. Multiple Lock Types: Establishing a Hierarchy

Applications often have locks across different layers: configuration locks, cache locks, entity locks, session locks, and resource-management locks. A hierarchy can be established by type:

| Rank | Lock group | Rule |
|---:|---|---|
| 10 | Lifecycle/configuration | Can be acquired before business locks |
| 20 | Registry/cache metadata | Only acquired after rank 10 |
| 30 | Entity/resource state | Only acquired after ranks 10–20 |
| 40 | Local statistics/audit state | Only acquired after lower business locks |

This is only an example. Actual ordering must be based on dependencies between components. Do not lock audit/logging last if audit code can call back into a business component holding a lock. A lower-ranked lock must never be acquired from a callback executing inside a higher-ranked lock.

### Avoiding hidden lock ordering in callbacks

A method holds a lock and invokes a callback, listener, or overridable method. The callback may acquire additional locks unknown to the caller. During review, examine the call graph that can execute inside the critical section, including framework or plugin code.

Better options:

- Take a state snapshot under the lock and release the lock before invoking callbacks.
- Push events to a queue and process them after the critical section.
- Clearly define a lock contract for callbacks and prohibit callbacks from acquiring locks out of order.
- Use immutable state or message passing to reduce nested locking needs.

## 8. Releasing Locks Properly

With `ReentrantLock`, every successful acquisition must have a matching unlock. Place `unlock()` in `finally` to guarantee cleanup when the method returns or throws an exception.

```java
lock.lock();
try {
    updateSharedState();
    validateInvariant();
} finally {
    lock.unlock();
}
```

Do not call `unlock()` if the current thread has not acquired the lock; doing so throws `IllegalMonitorStateException`. If acquiring multiple locks, accurately track which locks were successfully acquired before releasing.

With `synchronized`, the JVM automatically releases the monitor when exiting the block/method, even if an exception occurs. Nevertheless, nested synchronized blocks can still deadlock if ordering differs across code paths.

### Do not hold locks across unbounded durations

A critical section should not include:

- HTTP/database calls with variable latency.
- Waiting on `Future.get()`, `join()`, or another task that may need the same lock.
- Sleep, waiting for users, or waiting for external input.
- Large file/network writes or long buffer flushes.
- Uncontrolled callback/plugin code.
- Waiting on a semaphore/connection pool if another code path may hold that resource and then need the current lock.

If I/O must be performed, copy needed data under the lock, release the lock, perform I/O, and then reacquire and verify state/version before committing results if needed.

## 9. Using `tryLock` and Timeouts

`ReentrantLock.tryLock()` allows attempting to acquire a lock without waiting indefinitely. `tryLock(timeout, unit)` waits up to a bounded time and can throw `InterruptedException`.

Timeouts are useful when:

- You want requests to return an overload/conflict error instead of waiting forever.
- You need to bound how long threads stay in `BLOCKED`/`WAITING` states.
- There is a rollback/retry strategy when not all locks can be acquired.
- You want to distinguish prolonged contention from true deadlock.

A timeout alone does not prove deadlock and does not replace lock ordering. A thread can time out due to normal contention; conversely, a timeout that is too long can still stall system progress for a significant period.

### Ordered acquisition and rollback on timeout

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

boolean updateBoth(ReentrantLock first,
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

        updateSharedState();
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
```

`updateSharedState()` is illustrative processing. In real applications, the two locks must be distinct or already normalized/deduplicated, and passed in the same global order.

Both passed locks must be sorted in the same global order before calling the method. This example uses separate timeouts per acquisition, so total wait time can be nearly double the timeout; if a total deadline is required, calculate remaining time from a monotonic deadline (`System.nanoTime()`) before each `tryLock`.

If the method is interrupted while waiting for the second lock, `finally` still releases the first lock. Do not swallow `InterruptedException`; let the caller decide whether to cancel/retry or restore the interrupt status when catching at a higher layer.

## 10. Total Deadline for Multiple Locks

When acquiring multiple locks, per-lock timeouts can cause total time to exceed the request budget. Using a total deadline bounds the wait time for the entire acquisition sequence:

```java
long deadline = System.nanoTime() + timeoutNanos;
for (ReentrantLock lock : orderedLocks) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0 || !lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
        // Release already-acquired locks in reverse order.
        return false;
    }
    acquired.add(lock);
}
```

This is pseudocode illustrating the algorithm; real code must declare `acquired`, handle `InterruptedException`, and release in `finally` even if `tryLock` throws an exception. Deadlines should use `System.nanoTime()` because it is a monotonic clock suitable for measuring durations, not `currentTimeMillis()` which can shift with system clock adjustments.

## 11. Read-Write Locks and the Lock Upgrade Problem

`ReentrantReadWriteLock` allows multiple readers to hold the read lock simultaneously, while the write lock requires exclusive ownership. This can improve throughput for read-heavy, write-light workloads.

However, **do not upgrade directly from a read lock to a write lock** by holding the read lock and calling `writeLock().lock()`. If two threads both hold the read lock and both wait for the write lock, each waits for the other reader to release the read lock; they deadlock.

Common safe pattern:

1. Acquire read lock and read state/version.
2. If writing is needed, release read lock.
3. Acquire write lock.
4. Re-check state/version because data may have changed.
5. Perform update and release write lock.

`ReentrantReadWriteLock` supports downgrading from write to read by acquiring the read lock before releasing the write lock. `StampedLock` has stamp conversion APIs like `tryConvertToWriteLock`, but it is not reentrant and requires handling conversion failure; do not blindly apply rules from one lock type to another.

## 12. Deadlocks Do Not Come Only from Two Synchronized Blocks

A wait cycle can span multiple resource types:

- Java monitors and `ReentrantLock`s.
- Database row locks or transaction locks.
- Connection pools, semaphores, or bounded queues.
- Executor workers and tasks waiting on `Future`s.
- File locks, sockets, or native mutexes.
- Synchronous callbacks between two components.

Example: thread A holds an application lock and waits for a database connection; thread B holds a connection/transaction and invokes a callback requiring the application lock. This is a resource cycle even though one edge is not a Java monitor.

A broader deadlock may not be detected by `ThreadMXBean.findDeadlockedThreads()` if the cycle passes through non-JVM resources or application-level wait logic. Combine thread dumps, pool metrics, database lock diagnostics, and traces.

### Thread pool starvation is not necessarily a lock deadlock

A fixed pool has 4 workers. All 4 workers run parent tasks, and each parent submits a child task to the same pool and calls `Future.get()`. Child tasks sit in the queue because no workers are free; parent tasks hold all workers while waiting for child tasks. This is thread starvation/dependency deadlock, even though no two mutexes form a cycle.

Avoid synchronously waiting on child tasks in the same bounded executor when workers can all be occupied. Use asynchronous composition, separate executors with appropriate capacity, or structured concurrency designs to manage parent-child relationships.

## 13. Lock Ordering at the Database Layer

Deadlocks also happen between transactions when they lock multiple rows or tables in different orders.

Example:

```text
Transaction A                 Transaction B
-------------                 -------------
lock row account 10            lock row account 20
wait row account 20            wait row account 10
```

The prevention rule is for every transaction to lock rows in a consistent order, such as ascending primary key. For operations updating multiple accounts, sort IDs before executing lock/update statements.

### Check execution plans and database semantics

Simply adding `ORDER BY` to a query does not guarantee the database will acquire all row locks in the desired order across every execution plan. Engine execution, indexes, joins, and isolation levels can affect lock acquisition order. If lock order is critical, use explicit locking appropriate to the database, inspect execution plans, and verify with concurrency tests.

### Retrying when the database detects deadlock

Many databases automatically detect deadlocks and pick one transaction as a victim to roll back. Applications can retry failed transactions if the error is retryable, but must:

- Retry the entire transaction from the beginning, never resume from a partial state.
- Bound retry count and use backoff/jitter.
- Ensure operations are idempotent or use an idempotency key.
- Do not send emails/call APIs/write external side effects before transaction commit without an outbox or compensation mechanism.
- Record deadlock rates and related queries/transactions.

Retry is a recovery mechanism when deadlocks can still occur, not a replacement for fixing lock order and shortening transaction duration.

## 14. Ways to Reduce the Need for Nested Locking

Global lock ordering is very helpful, yet sometimes a better design avoids needing to hold multiple locks at the same time.

- **Immutable state:** create a new snapshot and publish via reference/atomic update instead of mutating multiple shared objects.
- **Copy-then-validate:** copy data under lock, process outside lock, reacquire to check version and commit.
- **Single-writer/actor:** a single owner sequentially processes messages for a resource, reducing thread lock contention.
- **Lock striping:** partition resources into striped locks with stable ordering; rules are still needed when an operation spans multiple stripes.
- **Concurrent collections:** use suitable concurrent data structures to reduce external locking.
- **Partitioning:** partition data so a transaction/task normally needs only one lock domain.
- **Short critical sections:** reduce lock hold duration and perform no I/O inside locks.

Do not mechanically replace locks with atomics. Atomics fit small invariants, while updating multiple fields requiring overall atomicity may still need locks or specialized data structures.

## 15. Diagnosing Deadlocks on the JVM

### Thread dumps

Capture a thread dump using `jcmd`:

```bash
jcmd <PID> Thread.print
```

Thread dumps show whether threads are `BLOCKED`, `WAITING`, or `TIMED_WAITING`, which lock object is awaited, and which thread owns the monitor/ownable synchronizer. The JVM sometimes prints a `Found one Java-level deadlock` section when it detects a monitor/ownable synchronizer cycle.

Capturing multiple thread dumps a few seconds apart helps distinguish threads merely waiting long from threads making no progress. If the same threads hold/wait on the same locks across snapshots, suspect deadlock or starvation.

### ThreadMXBean

`ThreadMXBean` can query deadlocks among monitors and ownable synchronizers supported by the JVM:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] ids = bean.findDeadlockedThreads();

if (ids != null) {
    ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
    for (ThreadInfo info : infos) {
        System.out.println(info);
    }
}
```

`findDeadlockedThreads()` can detect deadlocks involving object monitors and JVM-managed ownable synchronizers. `findMonitorDeadlockedThreads()` checks only monitors. These APIs do not fully detect deadlocks in databases, connection pools, queues, or custom wait protocols outside JVM tracking.

### JFR and metrics

Java Flight Recorder can record events such as monitor enter/wait, thread park, and contention depending on configuration/JDK. Combine with:

- Lock acquisition wait time and hold duration.
- Lock acquisition timeout/retry counts.
- Thread counts and worker states.
- Queue depth and executor active counts.
- Connection pool active/idle/pending waiters.
- Database deadlock counts and lock wait duration.
- Request latency p95/p99 and timeout rates.

A lock with high wait time is not necessarily deadlocked; it may simply have contention. Deadlock typically manifests as zero progress and a persistent wait cycle. Check progress, throughput, and thread ownership together.

## 16. Prevention and Review Workflow

When designing or modifying multi-lock code:

1. **List locking resources:** monitors, explicit locks, row locks, semaphores, connections, and wait dependencies.
2. **Identify invariants:** which lock protects which state and how long the critical section needs to be.
3. **Define global ranks:** use an immutable, unique order or composite key.
4. **Standardize APIs:** encapsulate multi-lock acquisition so callers cannot pick arbitrary orders.
5. **Structured acquire and release:** acquire ascending; release descending; always use `finally`.
6. **Handle failures:** timeouts, interrupts, exceptions, and cancellation must release all acquired locks.
7. **Inspect call graphs:** callbacks, logging, plugins, I/O, and transactions may acquire hidden locks.
8. **Shorten critical sections:** do not wait on network/database/other tasks while holding locks if avoidable.
9. **Contention load testing:** run operations with reversed argument orders, concurrently, and across multiple resources.
10. **Production observability:** lock wait/hold times, thread dumps, deadlock detection, pool metrics, and database diagnostics.

## 17. Key Takeaways

- Deadlock is a resource wait cycle; threads in the cycle hold locks needed by other threads and cannot make progress on their own.
- The four Coffman conditions are mutual exclusion, hold-and-wait, no preemption, and circular wait.
- Global lock ordering breaks circular wait: every thread acquires locks in the same immutable order and releases in reverse order.
- Ordering must hold across all code paths, callbacks, and components; do not rely on collection ordering or mutable values.
- When locking a dynamic resource set, deduplicate, sort by rank, then acquire; if acquisition fails, release already-acquired locks.
- `tryLock`/timeouts limit wait duration and support fail-fast, but do not replace lock ordering.
- Do not upgrade directly from a read lock to a write lock while holding the read lock in `ReentrantReadWriteLock`; release and re-check state.
- Keep critical sections short; avoid network, database, callbacks, or waiting on other tasks while holding locks.
- Database transactions also need consistent row lock ordering; deadlock retries must be bounded, backed off, and idempotent.
- Thread dumps, `ThreadMXBean`, JFR, and metrics help detect deadlocks/contention; JVM tools cannot see every cycle outside the JVM layer.

Consistent multi-lock acquisition ordering is a contract that must be designed and maintained system-wide. Combining stable lock ranks, cleanup in `finally`, controlled timeouts, and lock wait observability enables applications to protect shared state while maintaining progress as concurrency grows.
