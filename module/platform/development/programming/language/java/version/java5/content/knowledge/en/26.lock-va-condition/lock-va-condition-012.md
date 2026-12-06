# Lock Ordering Strategies to Prevent Deadlock

## 1. Why does lock acquisition order determine progress?

A business operation may need to protect multiple resources simultaneously. For example, a money transfer needs to lock both the source account and the destination account; updating an order may need to lock both the order and inventory; a service may hold a cache lock and then call a metadata management component that also needs another lock.

If threads acquire the same set of locks in different orders, they can hold a lock the other thread needs and wait on each other indefinitely. This is **deadlock**.

A foundational prevention technique is establishing a **global lock order**:

1. Assign a stable ordering to each lock or protected resource.
2. Every code path needing multiple locks acquires them in that ascending order.
3. Only after acquiring all required locks perform modifications on shared state.
4. Release in reverse order so the ownership structure is easy to inspect.

If every thread follows the same strict order, a lock-waiting cycle cannot form. This technique applies to both `synchronized` monitors and `Lock` implementations such as `ReentrantLock`.

This lesson belongs to the **Lock and Condition** chapter of the `JAVA_VERSION_JAVA5` module. These principles remain foundational in modern Java.

After this lesson, you can:

- Recognize deadlocks caused by acquiring locks in reverse order.
- Explain wait-for graphs and circular wait.
- Design a lock hierarchy using stable identifier keys.
- Acquire multiple locks in a consistent order and release safely.
- Apply the rules to monitors, `Lock`, and nested method calls.
- Recognize non-lock waiting points such as I/O, Future, Condition, and callbacks.
- Use timeouts/`tryLock` as a supplementary option when a global order cannot be applied.
- Diagnose deadlocks using thread dumps and `ThreadMXBean`.

## 2. Deadlock forms when threads wait for locks in a cycle

Consider two resources with two locks: `lockA` and `lockB`.

One thread acquires A first then waits for B:

```java
// Thread 1
synchronized (lockA) {
    synchronized (lockB) {
        updateAAndB();
    }
}
```

Another thread acquires B first then waits for A:

```java
// Thread 2
synchronized (lockB) {
    synchronized (lockA) {
        updateBAndA();
    }
}
```

A possible execution schedule:

1. Thread 1 acquires `lockA`.
2. Thread 2 acquires `lockB`.
3. Thread 1 needs `lockB`, which Thread 2 holds.
4. Thread 2 needs `lockA`, which Thread 1 holds.
5. Neither thread can proceed to release its lock.

```mermaid
flowchart TD
    A["Thread 1 giữ lockA"] --> B["Thread 1 chờ lockB"]
    C["Thread 2 giữ lockB"] --> D["Thread 2 chờ lockA"]
    B --> E["lockB do Thread 2 giữ"]
    D --> F["lockA do Thread 1 giữ"]
    E --> C
    F --> A
```

This is a cycle in the wait-for graph: Thread 1 waits for a resource held by Thread 2, while Thread 2 waits for a resource held by Thread 1.

### 2.1. Four conditions typically present in deadlock

A classic deadlock can form when four conditions hold simultaneously:

| Condition | Meaning |
| --- | --- |
| Mutual exclusion | A resource can only be owned by one thread at a time |
| Hold and wait | A thread holds at least one resource and waits for additional resources |
| No preemption | Locks cannot be arbitrarily taken away from the owning thread |
| Circular wait | There is a closed chain of threads waiting on each other's resources |

The lock ordering rule focuses on breaking the **circular wait** condition. If each thread only acquires locks with a higher rank than any lock it currently holds, it cannot create a descending cycle returning to an initial resource.

### 2.2. Deadlocks do not necessarily involve only two threads

With three locks A, B, C, the cycle can be longer:

```text
Thread 1 giữ A, chờ B
Thread 2 giữ B, chờ C
Thread 3 giữ C, chờ A
```

Therefore, reviewing just two locks or two methods is not enough; you must inspect the entire dependency graph across resources.

## 3. Lock hierarchy: establishing a global order

A **lock hierarchy** assigns a rank to each lock. For example:

```text
RANK 10: lock cấu hình
RANK 20: lock tài khoản
RANK 30: lock ledger
RANK 40: lock audit
```

Rules:

- If holding a rank-10 lock, you may acquire rank 20, 30, or 40.
- If holding a rank-30 lock, you must not acquire rank 10 or 20.
- No code path acquires a lower-rank lock while still holding a higher-rank lock.
- When multiple locks of the same rank are needed, there must be a stable, unique tie-break rule.

With order A < B < C, threads may only acquire in order A then B then C. Since all threads follow this order, it is impossible for one thread to hold C waiting for A while another holds A waiting for C.

### 3.1. Ranks must be stable and unique

Lock ordering should be based on a property that is:

- Immutable throughout the resource's lifecycle.
- Unique within the scope of resources that can be locked together.
- Consistently comparable everywhere.
- Independent of mutable state protected by that lock itself.

Good examples are unique account IDs, immutable resource IDs, or lock ranks assigned at object creation.

Do not order by account balance, order status, or timestamps that can change. If the order changes between two calls, two threads can acquire the same pair of locks in opposite orders.

### 3.2. Do not use identityHashCode as the sole order without collision handling

`System.identityHashCode(object)` can be useful to distinguish objects in some situations, but is not guaranteed to be unique. Two different objects can have the same identity hash code.

If used to order locks without tie-breaking on collisions, two threads can pick inconsistent orders. Prefer unique application-assigned IDs. If hash codes must be used for ordering, a shared, properly synchronized tie-break mechanism is required.

### 3.3. The lock hierarchy must cover every code path

The rule only works when all code paths sharing resources adhere to it. One method acquiring A then B is insufficient if another method, callback, or listener acquires B then A.

Document the lock order in the module's design and review nested method calls as well. A lock hierarchy is a system-wide convention, not a per-method choice.

## 4. Incorrect example: money transfer locking by input parameter order

If a thread locks the source account first and then the destination account, two transfers in opposite directions can deadlock.

```java
final class Account {
    final long id;
    final ReentrantLock lock = new ReentrantLock();
    long balance;

    Account(long id, long balance) {
        this.id = id;
        this.balance = balance;
    }
}

void transfer(Account from, Account to, long amount) {
    from.lock.lock();
    try {
        to.lock.lock();
        try {
            from.balance -= amount;
            to.balance += amount;
        } finally {
            to.lock.unlock();
        }
    } finally {
        from.lock.unlock();
    }
}
```

If Thread 1 transfers from A to B and Thread 2 transfers from B to A:

- Thread 1 acquires lock A.
- Thread 2 acquires lock B.
- Thread 1 waits for lock B.
- Thread 2 waits for lock A.

`try-finally` ensures locks are released when the stack unwinds, but **does not prevent deadlock**. `finally` handles releasing after control can reach it; it does not help a thread escape an infinitely waiting acquisition.

## 5. Correct example: acquiring by account ID

If each account has a unique, immutable ID, every transaction can acquire locks in ascending ID order, independent of transfer direction.

```java
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    final long id;
    final ReentrantLock lock = new ReentrantLock();
    long balance;

    Account(long id, long balance) {
        this.id = id;
        this.balance = balance;
    }
}

final class TransferService {

    boolean transfer(Account from, Account to, long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (from == to) {
            return true;
        }

        Account first = from.id < to.id ? from : to;
        Account second = from.id < to.id ? to : from;

        first.lock.lock();
        try {
            second.lock.lock();
            try {
                if (from.balance < amount) {
                    return false;
                }

                from.balance -= amount;
                to.balance += amount;
                return true;
            } finally {
                second.lock.unlock();
            }
        } finally {
            first.lock.unlock();
        }
    }
}
```

Suppose A has ID 10 and B has ID 20:

- Transfer A → B acquires A then B.
- Transfer B → A also acquires A then B.
- Both adhere to the same order, so it cannot happen that one thread holds A waiting for B while the other holds B waiting for A.

The transfer direction only decides which account is debited and which is credited; it does not decide acquisition order.

### 5.1. Why release in reverse order?

After acquiring `first` then `second`, release `second` first and then `first`. With thread-owned locks like `ReentrantLock`, reverse release order keeps the nested critical section structure clear and easy to review.

The essential thing to avoid deadlock is that all acquisition paths obey the global order. Reverse release is a good convention to reduce ownership management errors and keep code symmetric with acquisition.

### 5.2. Ensuring unique IDs

The example above assumes `id` is unique. If two different Account objects share the same ID, the comparison expression fails to create a total order. In a real domain, use a unique primary key or an immutable lock rank.

If IDs could collide due to bad data, detect and reject rather than falling back to ordering by balance or mutable state.

## 6. Assigning lock ranks to objects within the same JVM

When there is no domain ID, a unique rank can be assigned upon resource creation. For example, using `AtomicLong`:

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;

final class LockResource {
    private static final AtomicLong NEXT_RANK = new AtomicLong();

    final long rank = NEXT_RANK.getAndIncrement();
    final ReentrantLock lock = new ReentrantLock();
}
```

Each object receives an ascending rank within the JVM. When multiple locks must be acquired, sort by rank and acquire in that order.

Notes:

- Rank must be assigned once and remain unchanged.
- Do not reset the counter while resources still exist.
- If resources must coordinate across multiple processes, a single-JVM counter does not establish a global order across processes.
- In distributed systems, in-JVM locks do not replace storage-layer locking/transactions or distributed coordination.

### 6.1. The same lock appearing multiple times

A resource list might contain the same object twice due to aliasing. Before acquiring multiple locks from a list, deduplicate by identity or handle the case where two references point to the same resource separately.

`ReentrantLock` allows the same thread to reacquire the lock, but unnecessary repeated acquisitions increment the hold count and require matching unlocks. With monitors, nested `synchronized` on the same object is reentrant yet still makes code harder to understand.

API design should accept normalized resource sets rather than letting callers accidentally pass duplicates.

## 7. Applying lock ordering to synchronized

Lock ordering rules are not exclusive to `ReentrantLock`. `synchronized` monitors can also deadlock when acquired in opposite orders.

Example:

```java
final class Resource {
    final long id;
}

void update(Resource first, Resource second) {
    Resource low = first.id < second.id ? first : second;
    Resource high = first.id < second.id ? second : first;

    synchronized (low) {
        synchronized (high) {
            updateBoth(first, second);
        }
    }
}
```

Every method needing both monitors must use the same ordering approach. If another method still acquires `second` then `first`, the global rule is broken.

### 7.1. Do not arbitrarily mix monitor and explicit lock orders

An application may use both `synchronized` and `ReentrantLock`. If one code path holds monitor A then acquires explicit lock B, while another path holds B then enters monitor A, deadlock can still happen.

Put all lock types participating in the same dependency relationship into a single unified hierarchy. Clearly document boundaries and avoid calling external code while holding locks.

## 8. Nested method calls can break lock ordering

Deadlocks often do not sit in a single block of code with two obvious acquire lines. They can emerge across a chain of methods:

```java
void updateOrder() {
    orderLock.lock();
    try {
        inventoryService.reserve(); // Có thể lấy inventoryLock.
    } finally {
        orderLock.unlock();
    }
}

void updateInventory() {
    inventoryLock.lock();
    try {
        orderService.recalculate(); // Có thể lấy orderLock.
    } finally {
        inventoryLock.unlock();
    }
}
```

One thread follows `orderLock → inventoryLock`; another thread follows `inventoryLock → orderLock`. Even though each method individually has `try-finally`, the waiting cycle still exists.

How to handle:

- Identify which locks are permitted to be acquired at each layer.
- Include lock ordering in internal service contracts.
- Avoid calling callbacks/listeners or uncontrolled methods while holding a lock.
- If calling another method is necessary, know clearly which locks that method can acquire.
- Consider acquiring all required locks at the orchestration layer and then calling internal functions that acquire no additional locks.

A helpful rule is **do not call arbitrary code while holding a lock**. Callbacks, plugins, listeners, and overridden methods may acquire other locks unknown to the caller.

## 9. Keep critical sections short and avoid waiting on external resources

Lock ordering prevents cycles among ordered locks, but does not make every kind of wait safe. A thread can hold a lock while waiting for a non-lock resource:

- `Future.get()` or `CompletableFuture.join()`.
- Network/database I/O.
- `BlockingQueue.take()`.
- Semaphore permits.
- `Condition.await()`.
- Callbacks or responses from another service.

If the task needed to release that resource also needs the lock currently held, the system can stop making progress.

Example to avoid:

```java
lock.lock();
try {
    Future<Result> future = executor.submit(this::loadResult);
    Result result = future.get(); // Có thể chặn trong khi vẫn giữ lock.
    apply(result);
} finally {
    lock.unlock();
}
```

A better direction is performing the I/O or computation outside the critical section, then acquiring the lock briefly to check state and update:

```java
Result result = loadResultFromRemoteService();

lock.lock();
try {
    applyIfStillCurrent(result);
} finally {
    lock.unlock();
}
```

This separation is only valid if data can be read outside the lock and there is a revalidation step before committing. If a consistent snapshot is needed, take a snapshot under the lock and process outside; when updating back, check version or race conditions.

## 10. Condition and lock ordering

`Condition` is bound to a `Lock`. When a thread calls `await()`, the associated lock is released while waiting and reacquired before the method returns normally or throws `InterruptedException`.

Example:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }
    consume();
} finally {
    lock.unlock();
}
```

Keep in mind:

- `await()` only releases the lock to which the Condition is bound.
- If the thread holds other locks, those other locks remain held while waiting.
- The woken thread must reacquire the associated lock before proceeding.
- Always check the condition in a `while` loop, do not use a bare `if`.

Therefore, do not hold a higher-rank lock and call `await()` on a condition belonging to a lower-rank lock if another thread needs the higher lock to make the condition true. Identify which locks need to be released so the condition's producer/consumer can make progress.

`Condition.await()` is not an automatic cure for all deadlocks; it only releases its bound lock per the API contract.

## 11. When a global order cannot be applied

There are cases where the lock set is determined dynamically or domain ordering cannot be standardized. In those cases, timed `tryLock()` can be used as a supplementary option:

1. Try acquiring the first lock within the remaining deadline.
2. Try acquiring the next lock within the remaining time budget.
3. If a step fails, release all already-acquired locks.
4. Wait with bounded backoff then retry or return an error.
5. Only perform side effects after acquiring all locks.

Example:

```java
boolean updateBoth(
        ReentrantLock first,
        ReentrantLock second,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    long deadline = System.nanoTime() + unit.toNanos(timeout);
    boolean firstLocked = false;
    boolean secondLocked = false;

    try {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0
                || !first.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        firstLocked = true;

        remaining = deadline - System.nanoTime();
        if (remaining <= 0
                || !second.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        secondLocked = true;

        updateState();
        return true;
    } finally {
        if (secondLocked) {
            second.unlock();
        }
        if (firstLocked) {
            first.unlock();
        }
    }
}
```

This example illustrates a total deadline and releasing an acquired lock if the next step fails. It does not automatically prevent livelock: two threads can repeatedly acquire the first lock, fail on the second, release, and retry in lockstep.

If using retries, add backoff/jitter and bound the number of attempts. Whenever possible, lock ordering remains easier to prove and operate.

### 11.1. Do not perform side effects before acquiring all locks

If you have already partially updated state and then try the next lock, a failure in the subsequent step will leave an incomplete state when releasing locks. Acquire the full lock set before starting to mutate shared invariants, or have explicit transactions/rollback.

### 11.2. Timeout is not a data recovery mechanism

`tryLock(timeout, unit)` only limits how long to wait for acquisition. It does not roll back changes, does not automatically retry business logic, and does not guarantee the thread holding the lock will finish. Recovery is the application's responsibility.

## 12. Lock ordering in multi-resource structures

A system may need to lock multiple kinds of resources. Build a hierarchy with business meaning:

```text
10 - Tenant metadata
20 - Customer
30 - Account
40 - Ledger entry
50 - Audit state
```

If a transaction needs Account and Ledger entry, it acquires Account before Ledger. If another transaction needs Customer and Account, it acquires Customer before Account.

No code path may hold Ledger and then call a service acquiring Customer. If going from a lower layer to a higher layer is needed, release the current lock first or redesign business boundaries.

### 12.1. Hierarchy by resource type and by individual object

There can be two levels:

- **Resource-type level:** Customer before Account, Account before Ledger.
- **Same-type object level:** within the Account group, lock in ascending account ID order.

When an operation needs multiple objects of the same type, sort by immutable ID. When multiple types are needed, sort by type rank first and then by object ID.

This creates a total order that can be applied consistently.

### 12.2. Beware of hidden locks inside libraries

A library or framework may use internal locks. When calling its API inside a critical section, the application can accidentally create a lock ordering between its own lock and the library's lock.

Internal locks are not always visible; therefore, avoid calling external code or callbacks while holding locks. Read API thread-safety contracts and use clear synchronization boundaries.

## 13. Diagnosing deadlocks in Java

### 13.1. Thread dumps

Thread dumps show which threads are holding or waiting on monitors/ownable synchronizers. When suspecting a deadlock:

- Capture a thread dump while the application is making no progress.
- Look for the section where the JVM reports Java-level deadlock, if present.
- Inspect the stack trace of each stuck thread.
- Identify lock identities, owner threads, and waiting chains.
- Cross-reference against the lock hierarchy and method call paths.

A thread in the `BLOCKED` or `WAITING` state does not prove deadlock on its own. A worker may be waiting normally; look for a cycle or confirm no progress path remains.

### 13.2. ThreadMXBean

Deadlocks can be checked via the JVM management API:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;

ThreadMXBean threadMXBean =
        ManagementFactory.getThreadMXBean();

long[] deadlockedIds = threadMXBean.findDeadlockedThreads();

if (deadlockedIds != null) {
    System.err.println(
            "Deadlocked thread IDs: "
            + Arrays.toString(deadlockedIds));
}
```

`findDeadlockedThreads()` can detect cycles involving monitors and ownable synchronizers. This is a diagnostic tool; it does not fix deadlocks automatically or guarantee that all kinds of external non-JVM resource waits are detected.

### 13.3. Logging and metrics

Things to record:

- Lock acquire wait time.
- Lock hold duration.
- Number of failed timed acquisitions.
- Thread name and operation/correlation ID.
- Lock rank or resource ID when needed for investigation.
- Number of requests waiting on a resource group.

Do not log sensitive data in lock/resource identifiers. Avoid logging too heavily inside retry loops since logging itself can increase contention.

## 14. Testing lock ordering rules

A concurrency test cannot prove absolutely that every schedule is safe, but it can help uncover violations.

Testing directions:

1. Create two threads executing operations on the same two resources in opposite directions.
2. Repeat many times with barriers/latches to increase the chance the two threads contend simultaneously.
3. Set a test timeout to detect operations that fail to complete.
4. On timeout, capture a thread dump or call `ThreadMXBean` to determine state.
5. Verify all methods sharing resources call the acquire helper in the same order.
6. Verify exceptions in the middle of critical sections still release all locks.
7. Verify interrupts and timeouts when acquiring multiple locks.

An ideal test should call `transfer(A, B)` and `transfer(B, A)` concurrently. Both must use the same ID-based sorting rule; the result is no lock-wait cycle caused by that account pair.

Do not rely on `Thread.sleep()` to synchronize tests. Use `CountDownLatch`, `CyclicBarrier`, or `Phaser` to control when threads start contending.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Each method chooses its own lock order | Different methods can acquire in opposite directions | Define a global lock hierarchy |
| Locking in input parameter order | Opposite-direction transactions can deadlock | Sort by immutable ID/rank |
| Using a mutable field as rank | Order can change between calls | Use an immutable unique key |
| Using only `identityHashCode` without handling collisions | Does not guarantee a unique order | Assign unique ranks or safe tie-breaking |
| Using `try-finally` and thinking deadlock is handled | finally does not run while thread is stuck in acquire | Prevent circular wait via lock ordering |
| Calling external callbacks/services while holding a lock | External code can acquire other locks in reverse order | Narrow critical sections and avoid callbacks under locks |
| Holding a lock while waiting on I/O or Future | Resource stays held while waiting, forming dependency cycles | Perform waits outside locks when semantics allow |
| Using Condition while still holding other locks | Thread signaling condition may need a lock currently held | Hold only necessary locks and review acquisition order |
| Timing out then retrying synchronously forever | Can cause livelock and high CPU load | Backoff/jitter, limit retries, or return error |
| Performing side effects before acquiring all locks | Incomplete state if a subsequent step fails | Acquire all locks before mutating invariants |
| Testing only one transaction direction | Misses reverse-order acquire paths | Test both directions concurrently and review all callers |
| Thinking lock ordering solves distributed locking | In-JVM locks do not coordinate across processes | Use transactions/coordination at the appropriate layer |

## 16. Self-assessment exercises

### Exercise 1. Two locks, two orders

Thread A acquires lock X then Y. Thread B acquires Y then X. Which condition creates deadlock and what is the direct prevention method?

**Answer:** If each thread acquires its first lock and waits for the other lock, circular wait forms. Assign a global order, such as X before Y, and require both threads to acquire in that same order.

### Exercise 2. Releasing in finally

Code has acquired lock A and is waiting indefinitely for lock B. Does `finally` help release A?

**Answer:** Not while the thread remains stuck in the acquire call for B. finally only runs when the stack unwinds or the method exits. Deadlock must be prevented via lock ordering or bounded waiting strategies.

### Exercise 3. Opposite-direction transactions

Two transactions transfer A → B and B → A. Why does locking by account ID resolve circular wait?

**Answer:** Both transactions acquire the account with the smaller ID first, then the account with the larger ID. No thread holds a larger lock while waiting for a smaller lock, so a descending cycle cannot form.

### Exercise 4. Duplicate IDs

Two different objects have the same lock rank. Can we conclude the acquisition order is well-defined?

**Answer:** Not without a unique tie-break. Ranks must be unique within the scope of locks that can be acquired together, or there must be a stable tie-break used identically by all threads.

### Exercise 5. Locks and callbacks

A method holds lock A and calls a listener. The listener can acquire lock B; another path holds B and calls a listener needing A. What is the risk?

**Answer:** A cycle A → B and B → A can form. Avoid calling arbitrary callbacks inside critical sections or define a lock-ordering contract for callbacks.

### Exercise 6. Condition.await()

A thread holds lock A and lock B, then calls `condition.await()` on a Condition bound to A. Which lock is released?

**Answer:** Only lock A is released while waiting. Lock B remains held. If the thread needed to emit the wakeup condition holds B, a deadlock can still occur.

### Exercise 7. tryLock without backoff

Two threads repeatedly try to acquire A then B; if B cannot be acquired, they release A and retry immediately. Has deadlock been eliminated?

**Answer:** Infinite blocking on a single attempt may be avoided, yet the two threads can contend endlessly without progressing (livelock). Backoff/jitter, retry limits, or a unified lock ordering is required.

### Exercise 8. Deadlock across multiple resource types

A service holds an account lock and waits for a database connection; another thread holds a connection and calls the service needing the account lock. Why might a lock hierarchy alone be insufficient?

**Answer:** The cycle includes resources outside JVM locks. Resource dependencies must be included in the analysis, holding locks while waiting on connections/I/O must be avoided, and a unified resource ordering or limit must be established.

## 17. Production checklist

1. List all locks and resources that can be held simultaneously.
2. Assign ranks or immutable unique keys to locks that can be combined.
3. Define a global ordering across resource types and among objects of the same type.
4. Ensure all nested methods, callbacks, and services obey the same order.
5. Acquire in ascending order and release in reverse order.
6. Do not rely on input parameter order or mutable state to decide lock order.
7. Handle duplicate references before acquiring a dynamic set of locks.
8. Narrow critical sections and avoid calling external code while holding locks.
9. Do not hold locks while waiting on I/O, Futures, queues, or downstream resources if separable.
10. With Condition, remember await only releases its bound lock, not every lock the thread holds.
11. If using timed tryLock, compute a shared deadline and release all acquired locks on failure.
12. Retries must have backoff/jitter and limits to avoid livelock.
13. Acquire all locks before modifying shared invariants.
14. Monitor lock wait/hold times and use thread dumps/ThreadMXBean when signs of stalling appear.
15. Test opposite-direction call paths, exceptions, timeouts, and interruptions.

## 18. Reference materials

- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): Lock acquire/release contract and memory synchronization.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): thread-owned lock, reentrancy, fairness, and timed acquisition.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, interruption, and lock reacquisition.
- [Java SE 25 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): detecting deadlocks involving monitors and ownable synchronizers.
- [Java SE 25 API — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): assigning ascending ranks within one JVM.
- [Java Language Specification `17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): monitor, wait, and memory synchronization semantics.

**Remember:** Deadlocks involving multiple locks usually appear when threads acquire the same resources in opposite orders. Define a lock hierarchy based on immutable IDs/ranks, require every code path to obey ascending order, and release in reverse order. Also avoid calling external code or waiting on I/O/Futures while holding locks; lock ordering only works when it covers the entire dependency graph of the system.
