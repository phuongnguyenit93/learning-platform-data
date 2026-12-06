# When to Use Built-In Synchronizers vs. Writing Custom Ones

Java provides many built-in thread-coordination tools in `java.util.concurrent` and `java.util.concurrent.locks`. In most applications, you should start with these APIs: `ReentrantLock` for exclusive regions, `Semaphore` to limit concurrent operations, `CountDownLatch` to wait for a group of tasks, `BlockingQueue` to pass data between producers and consumers, or `CompletableFuture` to compose asynchronous results.

`AbstractQueuedSynchronizer` (AQS) and `LockSupport` are low-level foundations for building synchronizers. They fit when you need to create a reusable synchronization primitive with a custom contract that cannot be clearly expressed using standard APIs. They are not the default choice for all multithreaded logic.

The boundary to establish is: **does the problem need an existing coordination tool, or does it truly require defining a new synchronization primitive?** Making the right decision reduces race condition, deadlock, starvation, and lost wakeup bugs as well as maintenance costs.

## 1. Start from the semantics of the problem

Before choosing an API, express the requirement in terms of observable behavior:

- Should only one thread enter the update region at a time?
- Can multiple readers run concurrently while writers must be exclusive?
- Are at most N operations allowed at the same time?
- Must one thread wait until N events complete?
- Must multiple workers meet at the end of each phase?
- Should producers wait when the queue is full and consumers wait when the queue is empty?
- Do multiple asynchronous tasks need to combine results or handle errors?

Then choose the abstraction whose semantics match the requirement. Do not start with the question "how do I use AQS?" when the problem is simply bounding requests or waiting on a batch.

## 2. Standard API selection matrix

| Requirement | API to consider | Why it fits |
| --- | --- | --- |
| Protect an exclusive critical section, needing reentrancy | `synchronized` or `ReentrantLock` | Has well-defined ownership and memory visibility |
| Need interruptible or timed lock acquisition | `ReentrantLock` | Provides `lockInterruptibly()` and timed `tryLock()` |
| Multiple readers, one writer | `ReentrantReadWriteLock` | Shared read lock, exclusive write lock |
| Optimistic reads for suitable data, no reentrancy needed | `StampedLock` | Provides optimistic reads and stamp-based validation |
| Limit to at most N concurrent operations | `Semaphore` | Permits can be acquired/released repeatedly |
| Wait once for N events to complete | `CountDownLatch` | Counter decrements to 0 and releases waiters |
| Synchronize a group of threads across multiple rounds | `CyclicBarrier` or `Phaser` | Supports rendezvous or multiple phases |
| Producer-consumer and backpressure | `BlockingQueue` | Handles thread-safe queueing and waiting operations |
| Share a single value or counter | `AtomicBoolean`, `AtomicInteger`, `AtomicLong`, `AtomicReference` | Atomic updates on a single value/reference |
| High-contention metrics counter | `LongAdder` | Optimized for cumulative updates, not for exact quotas |
| Combine asynchronous results | `Future`, `CompletableFuture` | Represents completion, results, and exceptions |

The APIs above remain standard components in modern Java. Some APIs were added after Java 5: `Phaser` in Java 7; `StampedLock`, `CompletableFuture`, and `LongAdder` in Java 8. If you must support older JDKs, check your compilation baseline and pick APIs available in the lowest supported version.

### 2.1. Example: limiting request count

Requirement: a service allows at most 20 requests at the same time to access an expensive resource. This is a permit problem, with no need to write a custom queue and state machine:

```java
import java.util.concurrent.Semaphore;

public final class LimitedService {
    private final Semaphore permits = new Semaphore(20);

    public Result handle(Request request) throws InterruptedException {
        permits.acquire();
        try {
            return accessResource(request);
        } finally {
            permits.release();
        }
    }

    private Result accessResource(Request request) {
        // Thực hiện công việc cần giới hạn concurrency.
        return new Result();
    }
}
```

`Semaphore` already provides permits, waiting, interrupts, and timeout overloads. Building your own synchronizer just to count 20 permits would require solving again problems that the standard API already handles.

### 2.2. Example: waiting for all tasks to finish

If a coordinator thread needs to wait once for a group of tasks to finish, `CountDownLatch` expresses the intent directly:

```java
CountDownLatch done = new CountDownLatch(taskCount);

for (Task task : tasks) {
    executor.execute(() -> {
        try {
            task.run();
        } finally {
            done.countDown();
        }
    });
}

if (!done.await(30, TimeUnit.SECONDS)) {
    cancelOutstandingTasks();
}
```

The example uses a lambda, so this syntax requires Java 8+; `CountDownLatch` and `ExecutorService` have existed since Java 5. If the project baseline is JDK 5, you can write the submission with an anonymous `Runnable` while keeping the exact same coordination semantics.

In real code, you must account for tasks rejected or cancelled before running; a latch only counts signals and does not collect results automatically. Even so, you do not need to subclass AQS to get one-time count-down-to-zero semantics.

## 3. When should you use synchronized or Lock?

If the requirement is simply to protect a block of code and publish data between threads, `synchronized` is often the concise choice:

```java
private final Object lock = new Object();
private int balance;

public void deposit(int amount) {
    synchronized (lock) {
        balance += amount;
    }
}
```

Use `ReentrantLock` when you need capabilities that monitor entry does not directly provide, such as:

- Interruptible lock waiting via `lockInterruptibly()`.
- Trying to acquire a lock without waiting or with a timeout.
- Choosing fairness.
- Creating multiple separate `Condition` instances for one lock.

```java
private final ReentrantLock lock = new ReentrantLock();

public boolean tryUpdate() throws InterruptedException {
    if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
        return false;
    }
    try {
        updateState();
        return true;
    } finally {
        lock.unlock();
    }
}
```

Do not reach for AQS just because you need a lock. `ReentrantLock` is already a synchronizer built on top of AQS and provides contracts for ownership, reentrancy, interruption, timeouts, and Condition.

## 4. AQS is a framework for building synchronization primitives

`AbstractQueuedSynchronizer` is a public class in `java.util.concurrent.locks`, introduced in Java 5. AQS provides the framework:

- An `int` state accessed via `getState()`, `setState()`, and `compareAndSetState()`.
- Acquire/release paths in exclusive and shared modes.
- A queue of waiting threads when access cannot be acquired immediately.
- Support for cancellation, interruption, and timeouts in the corresponding acquire forms.
- `ConditionObject` for exclusive synchronizers implementing the contract properly.
- Park/unpark coordination via `LockSupport`.

The subclass must define the meaning of state and state transition conditions through hooks such as `tryAcquire`, `tryRelease`, `tryAcquireShared`, and `tryReleaseShared`.

### 4.1. AQS does not decide what state means

For example, states `0` and `1` can represent a free/held mutex; for a semaphore, state can be remaining permits; for a latch, state can be unreceived signals. These are conventions designed by the synchronizer.

Before writing a subclass, you must describe the invariants:

- Which values constitute valid states?
- Which threads have the right to change state?
- What is the exact acquire condition?
- Which release condition allows waiters to proceed?
- Is there reentrancy?
- How many waiters can a shared acquire grant access to?

If you cannot write these rules down as clear conditions, you should not start implementing yet.

### 4.2. Exclusive and shared

| Mode | Contract | Examples |
| --- | --- | --- |
| Exclusive | One thread holds access at a time | Mutex, write lock |
| Shared | Multiple threads can be granted access together when state allows | Semaphore with multiple permits, read lock |

A synchronizer may only need one mode. There is no need to implement shared hooks if the API has no shared semantics; nor should you try to use exclusive mode to simulate a semaphore when a standard API already exists.

## 5. Signs you actually need a custom synchronizer

Only consider subclassing AQS when all of these conditions hold:

1. The problem needs a synchronization primitive with a custom contract that can be reused in multiple places.
2. Standard APIs such as Lock, Semaphore, latch, barrier, phaser, queues, and atomics do not express those semantics accurately.
3. The state machine can be clearly described using invariants and atomic state transitions.
4. You can completely specify how waiters, cancellation, interruption, timeouts, and fairness are handled.
5. You have the capability to test contention and maintain the implementation as the JDK or application requirements evolve.

Example that might need a custom synchronizer: a primitive with a specialized state machine consisting of multiple access-right states and custom granting rules that cannot be cleanly modeled by a lock combined with a semaphore or queue. Even then, first try composing standard APIs; only move to AQS if composition makes the contract hard to understand or cannot uphold the invariants.

### 5.1. Do not use AQS for ordinary business state machines

An order with states `NEW`, `PAID`, `SHIPPED`, `CANCELLED` does not automatically need AQS. If these are business state transitions, use your domain model, transactions, or compare-and-set at the appropriate storage layer. AQS coordinates thread access within a single JVM; it does not replace database transactions, database optimistic locking, or multi-process coordination.

Similarly, do not use AQS to:

- Build a task scheduler when `ScheduledExecutorService` meets requirements.
- Build a queue when `BlockingQueue` already has the right semantics.
- Wait for a task's result when `Future` or `CompletableFuture` suffices.
- Replace a distributed rate limiter with state inside a single JVM.

## 6. Responsibilities a custom AQS must handle itself

Subclassing AQS is not just writing a single CAS. A production-worthy synchronizer must define and verify many aspects.

| Responsibility | Questions to answer |
| --- | --- |
| State invariants | Which states are valid? Can overflow occur? |
| Ownership | Who can release? Is it reentrant? |
| Acquire | When CAS fails, retry or enqueue? |
| Release | When is state completely released? |
| Shared propagation | How many waiters can one release open? |
| Fairness | Are new threads allowed to barge? |
| Interruption | How does an interrupted waiter leave the queue? |
| Timeout | When expired, how is cancellation handled? |
| Condition | Which predicates are waited on and how is the lock released/reacquired? |
| Memory visibility | How is data before release published to acquire? |
| Diagnostics | How can owner, waiters, and contention be observed? |

In particular, an unparked waiter does not mean it has been granted access. It must retry acquisition; the state transition is the authority that determines access. Do not place business side effects in hooks that can be called repeatedly.

### 6.1. Minimal exclusive state machine example

The following snippet only illustrates the boundary of a subclass's responsibilities. It is a learning mutex, not a replacement implementation for `ReentrantLock`:

```java
final class BasicMutex extends AbstractQueuedSynchronizer {
    @Override
    protected boolean tryAcquire(int ignored) {
        if (compareAndSetState(0, 1)) {
            setExclusiveOwnerThread(Thread.currentThread());
            return true;
        }
        return false;
    }

    @Override
    protected boolean tryRelease(int ignored) {
        if (getState() == 0
                || getExclusiveOwnerThread() != Thread.currentThread()) {
            throw new IllegalMonitorStateException();
        }

        setExclusiveOwnerThread(null);
        setState(0);
        return true;
    }

    @Override
    protected boolean isHeldExclusively() {
        return getState() == 1
                && getExclusiveOwnerThread() == Thread.currentThread();
    }
}
```

This example only has state `0/1`, is non-reentrant, and has no custom fairness policy. It is not yet a complete `Lock` and should not be used as a production synchronization library. If you need an exclusive lock in an application, use `ReentrantLock`.

## 7. Boundaries of LockSupport

`LockSupport` provides low-level park/unpark primitives. Each thread has at most one permit:

- `unpark(thread)` before `park()` still leaves a permit for the next park.
- `park()` can return due to a permit, interrupt, or spurious return.
- Multiple `unpark()` calls do not form a permit counter.
- `unpark()` only helps the thread resume running; it does not grant lock ownership or prove the business predicate is true.

When used directly, code must have a safely published predicate and a checking loop:

```java
while (!ready) {
    LockSupport.park(this);
    if (Thread.currentThread().isInterrupted()) {
        return;
    }
}
useResource();
```

The snippet above only shows the required structure. A real implementation must also manage waiter registration, multiple waiting threads, cancellation, timeouts, races between registration and unpark, as well as cleaning up waiter state when a thread leaves the wait.

### 7.1. When should LockSupport not be used directly?

Do not use it directly solely to:

- Replace `Thread.sleep()` for a duration.
- Build a simple mutex.
- Wake a thread without a predicate.
- Build a queue or semaphore from scratch.
- Avoid choosing `Lock`, `Condition`, `BlockingQueue`, or `CountDownLatch`.

If you need a custom synchronizer with a queue, AQS is usually a better extension point than manually managing a waiter list and park/unpark. If an application only needs thread coordination, high-level APIs are generally safer and easier to maintain than either low-level option.

## 8. JDK internal APIs are not an application foundation

AQS and LockSupport are documented public APIs. Internal JDK implementation details can change across versions. Applications should rely on public contracts, not depend on:

- Node names or internal queue structures.
- How the JDK lays out fields or bits in state for a particular implementation.
- Internal packages such as `sun.*` or `jdk.internal.*`.
- Internal mechanisms not promised by the public Java SE API.

Do not call internal `Unsafe` directly or copy a JDK class's implementation and rely on private details. If you need the behavior of `ReentrantLock`, `Semaphore`, or `CountDownLatch`, use those APIs directly.

## 9. Testing and operating custom synchronizers

If a custom synchronizer is truly needed, test concurrent scenarios rather than only testing a single-threaded happy path:

- Multiple threads simultaneously contending to acquire and release.
- Threads interrupted before acquire, while waiting, and after acquire.
- Timeout occurring right around release time.
- Threads cancelled while queued.
- Release occurring before the waiter parks.
- Shared waiters woken up according to remaining access count.
- Exceptions in the critical section not leaking ownership.
- Fairness or barging matching the chosen contract.
- No lost wakeups, deadlocks, or negative/out-of-bounds state.
- Memory visibility verified with stress tests and happens-before contracts.

Stress tests are helpful, though they do not strictly prove the absence of races. Keep the implementation small, document invariants, have it reviewed by someone who understands concurrency, and use specialized testing tools when risk is high enough.

### 9.1. Metrics and diagnostics

Measure acquire wait time, lock hold duration, timeout counts, waiter counts, CAS retry counts, and cancellation rates. Only collect diagnostics through public APIs; avoid using queue snapshots as correctness conditions because state can change immediately after reading.

If contention is high, before replacing the synchronizer, check whether you can:

- Shorten the critical section.
- Narrow the scope of shared data.
- Use immutable snapshots so readers do not need to lock for long.
- Move producer-consumer communication to `BlockingQueue`.
- Use `LongAdder` for metrics instead of a hot atomic counter.
- Partition resources or shard to reduce contention.

## 10. Decision-making process

You can use the following short checklist in design reviews:

1. **Describe invariants:** what must remain true when multiple threads run concurrently?
2. **Choose semantics:** exclusive, shared, permits, one-shot signal, barrier, queue, or async result?
3. **Map to standard APIs:** find the abstraction whose contract matches best.
4. **Measure the workload:** identify contention and latency before optimizing.
5. **Extend at a low level only when needed:** if standard APIs do not suffice, write the state machine and invariants before subclassing AQS.
6. **Use LockSupport directly as a last resort:** only when park/unpark control is needed and the full waiter protocol can be verified.
7. **Test and observe:** stress-test races, interrupts, timeouts, cancellation, and memory visibility.

## 11. Quick decision table

| If the requirement is... | Choose first |
| --- | --- |
| Protect an update block | `synchronized` or `ReentrantLock` |
| Multiple readers, one writer | `ReentrantReadWriteLock` |
| Limit concurrency | `Semaphore` |
| Wait for a group of tasks to finish | `CountDownLatch` or `Future` |
| Multiple synchronized phases | `CyclicBarrier` or `Phaser` |
| Exchange data with backpressure | `BlockingQueue` |
| Update a single value | Atomic classes |
| Compose asynchronous stages | `CompletableFuture` |
| New synchronization primitive with a custom state machine | Subclass AQS after ruling out standard APIs |
| Very specialized waiter/parking mechanism | `LockSupport` directly, only after full design and verification |

## 12. Common mistakes

| Mistake | Consequence | How to handle it |
| --- | --- | --- |
| Choosing AQS before describing invariants | Complex custom code with unclear semantics | Start from behavior and the state machine |
| Writing common semaphores or latches yourself | Re-creates bugs that standard APIs already solved | Use `Semaphore` or `CountDownLatch` |
| Using AQS for business state | Mixes thread coordination with transactions/domain state | Use proper domain models and transactions |
| Thinking AQS guarantees fairness automatically | Subclasses decide policy and may allow barging | Define fairness in the contract |
| Thinking unpark means acquired | The waiter must still check state | Recognize acquire only when state transition succeeds |
| Using park without a predicate | Spurious returns or interrupts make code run wrongly | Check the predicate in a loop |
| Using LockSupport as a signal counter | Permit is at most one | Use semaphore, latch, or queue |
| Depending on JDK internal packages | Code breaks easily across JDK upgrades | Use only public Java SE APIs |
| Ignoring cancellation and timeouts | Waiters may get stuck or leak nodes | Define waiter lifecycle |
| Testing only single-threaded | Fails to detect races and deadlocks | Stress-test multiple threads and contention points |
| Optimizing before measuring | Increases complexity without improving workload | Measure contention, latency, and critical sections |

## 13. Practice exercises

### Exercise 1 — Limiting requests

A service needs at most 12 concurrent requests. Should you subclass AQS yourself to count permits?

**Answer:** Not as the first choice. `Semaphore(12)` already provides acquire/release, interrupts, and timeouts. Only write a custom synchronizer if the semantics add access-granting rules that Semaphore cannot express.

### Exercise 2 — Waiting for a batch

One thread needs to wait once for 8 workers to finish. Which API expresses the requirement directly?

**Answer:** `CountDownLatch(8)`. Each worker reports completion once; if results or exceptions are needed, pair with `Future` or a separate result-storing structure.

### Exercise 3 — Multiple readers

A cache is read very heavily and written rarely. Should you write a shared synchronizer with AQS yourself?

**Answer:** First try `ReentrantReadWriteLock` and measure the workload. Only consider custom AQS when you need specialized shared semantics that a read-write lock does not meet.

### Exercise 4 — Unpark before park

Thread A calls `unpark(B)` before B calls `park()`. Can the signal be lost?

**Answer:** The permit is retained for thread B; the next park call can return immediately. However, there is at most one permit and it does not replace a business predicate.

### Exercise 5 — When to use LockSupport directly?

An application only needs one thread to wait on a boolean condition. Is it necessary to use park/unpark directly?

**Answer:** Usually no. Use lock/condition or a suitable standard abstraction. Direct LockSupport makes sense only when building a low-level primitive and fully managing waiters, predicates, interruption, timeouts, and cancellation.

### Exercise 6 — AQS and transactions

Two processes on two machines need to ensure only one process updates the same database record at a time. Can AQS solve this?

**Answer:** No. AQS only coordinates threads within a JVM. Use transactions, optimistic/pessimistic locking, or an appropriate distributed coordination mechanism at the storage/system layer.

### Exercise 7 — Using internal packages

An implementation reads `jdk.internal.*` to access a JDK lock's state for speed. Is this a stable foundation for an application?

**Answer:** No. Internal packages are not part of the public Java SE contract. Use standard APIs and rely only on documented semantics.

## Key takeaways

- Choose tools by semantics: lock, read-write lock, permit, latch, barrier, queue, atomic, or async result.
- Standard APIs are the first choice; AQS is for new synchronization primitives with custom state machines and contracts.
- AQS provides the acquire/release framework and queue; subclasses must still define invariants, ownership, fairness, cancellation, timeouts, and memory visibility.
- LockSupport is a low-level park/unpark primitive; unpark does not grant ownership and park can return spuriously or due to interrupts.
- Only use LockSupport directly when you can verify predicates, waiter registration, lost-wakeup handling, and lifecycles.
- AQS/LockSupport coordinate threads within a JVM; they do not replace database transactions or distributed coordination.
- Rely on public Java SE APIs, not on `sun.*`, `jdk.internal.*`, or private JDK details.
- Measure contention and latency before optimizing yourself; custom synchronizers require stress testing, review, and long-term maintenance.
