# Lock Scope and Shared Resource Hold Time

A lock is a coordination mechanism that allows multiple threads to access shared state without leaving data in an inconsistent state. However, a lock is only useful when the scope of protected code is accurate enough and the lock hold duration is short enough. A lock wrapping too many operations forces unrelated threads to wait for each other; a lock that is too narrow or protects the wrong data can let race conditions slip through.

In runtime applications, locks commonly protect data structures, session state, caches, registries, counters, pools, or resource metadata. When holding a lock while calling a database, network, or file system, waiting on a connection pool, or processing a long CPU task, other threads can be blocked even though they only need to update a small part of the state. Lock hold time can therefore turn into request latency, queue backlog, wasted CPU, and resource bottlenecks.

This lesson focuses on choosing the right lock scope, reducing lock hold time, distinguishing lock wait time from lock hold time, protecting shared data invariants, and diagnosing contention in the JVM.

## Learning Objectives

After this lesson, learners can:

- Explain critical section, lock scope, lock wait time, and lock hold time.
- Identify which data/invariants actually need to be protected together.
- Distinguish instance locks, class-level locks, and locks on arbitrary objects.
- Understand how **synchronized**, **wait**, **sleep**, **Lock**, and **Condition** affect lock retention.
- Narrow critical sections using snapshots, immutable values, and separating I/O from locked regions.
- Choose appropriate coarse-grained locks, fine-grained locks, read/write locks, or atomic/concurrent structures.
- Avoid deadlocks through lock ordering and avoid holding locks while waiting on external resources.
- Measure lock wait/hold time and identify contention using thread dumps, JFR, and metrics.
- Design timeout, cancellation, and cleanup handling without breaking invariants.

## 1. Lock Scope and Critical Section

**Lock scope** is the span during which a thread owns a lock. With **synchronized**, this scope is defined by a method or block. With **ReentrantLock**, the scope starts at a successful **lock()**/**tryLock()** and ends at **unlock()**.

A **critical section** is the code segment that accesses or mutates shared state and needs to execute under a synchronization rule. Other threads must follow the same rule if they read or write the same state.

Example:

~~~java
private final Object stateLock = new Object();
private int activeRequests;

void requestStarted() {
    synchronized (stateLock) {
        activeRequests++;
    }
}
~~~

Here, the critical section consists only of a counter increment. Other threads using the same `stateLock` when reading/writing `activeRequests` will not observe one update interleaved with another.

Lock scope does not need to encompass the entire method. If a method also performs logging, I/O, calls to other services, or independent calculations, those parts generally do not need to be inside the critical section.

### Lock scope must protect invariants, not just a single line of code

Suppose a cache holds both a map and a total weight variable:

~~~java
private final Object cacheLock = new Object();
private final Map<String, Entry> entries = new HashMap<>();
private long totalWeight;
~~~

The invariant is that `totalWeight` must equal the sum of the weights of entries in the map. When adding or removing an entry, both structures must be updated as a single logical operation. Locking only `entries.put()` without locking the `totalWeight` update will break the invariant.

Therefore, the lock scope should cover the entire change that needs to be business-atomic:

~~~java
void put(String key, Entry entry) {
    synchronized (cacheLock) {
        Entry previous = entries.put(key, entry);
        if (previous != null) {
            totalWeight -= previous.weight();
        }
        totalWeight += entry.weight();
    }
}
~~~

The key point is identifying the consistency unit of data. If multiple fields together form an invariant, they usually must be read/written under the same synchronization mechanism.

## 2. Lock Wait Time and Lock Hold Time

These two quantities reflect two different issues:

- **Lock wait time:** the time a thread must wait before acquiring the lock.
- **Lock hold time:** the time a thread owns the lock before releasing it.

For example, Thread A acquires the lock and holds it for 200 ms. Thread B arrives later, waits 180 ms, and then acquires the lock. B's wait time is nearly 180 ms; A's lock hold time is 200 ms. If A's critical section contains I/O taking 200 ms, B is blocked for that entire duration.

A simple view:

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant L as Shared lock
    participant B as Thread B
    A->>L: acquire
    Note over A,L: A holds lock 200 ms
    B->>L: acquire request
    Note over B,L: B waits 180 ms
    A->>L: release
    B->>L: acquire succeeds
    B->>L: release
~~~

Increasing lock wait is usually a sign that many threads are competing or an owner is holding the lock too long. Increasing lock hold time usually indicates that the critical section is doing too much work, calling external code, or processing large amounts of data.

A lock with a short hold time but high contention can still cause waiting if many threads arrive simultaneously. Conversely, a lock with a long hold time used by only one thread might not create contention yet, but remains a risk if load increases.

### Lock hold time does not equal method execution time

A method can run for 500 ms but hold the lock for only 2 ms if I/O and computation happen outside the locked region. Conversely, a method running for 20 ms that holds the lock the entire time can cause severe contention when many threads call it concurrently.

Measure time within the actual acquire/release scope, rather than inferring it from total method latency.

## 3. Choosing the Right Lock Object

With **synchronized**, the locked object determines the scope of contention.

### Instance synchronized method

~~~java
public synchronized void update() {
    state = calculateNextState(state);
}
~~~

An instance synchronized method acquires the monitor of **this**. Other synchronized instance methods on the same object share this monitor. Two different instances have different monitors and can run concurrently.

### Static synchronized method

~~~java
public static synchronized void refreshGlobalConfig() {
    // ...
}
~~~

A static synchronized method acquires the monitor of the corresponding **Class** object. It creates a class-level lock, which can cause other static synchronized operations on the same class to wait on each other.

### Synchronized block with a private lock

~~~java
private final Object stateLock = new Object();

void update() {
    synchronized (stateLock) {
        state = calculateNextState(state);
    }
}
~~~

A private lock object clarifies ownership and prevents external code from accidentally acquiring the same monitor. Do not synchronize on String literals, boxed primitives, public objects, **this** when the object is widely shared, or **Class** objects unless intentional. Other code might lock on the same object and cause unexpected contention.

### One lock for everything or multiple locks?

A single shared lock is simple and makes invariants easy to reason about, but it can cause independent operations to block one another. Multiple locks reduce contention between independent data regions, but increase complexity and deadlock risk. Choose based on invariant relationships and shared data, not solely on the desire for more parallelism.

## 4. Method Scope Is Often Too Broad

A synchronized method can hold a lock longer than the author intends, because the monitor is held for the entire method, including when it calls other methods.

Example:

~~~java
public synchronized Report generateReport() {
    List<Row> rows = repository.loadRows();
    return renderer.render(rows);
}
~~~

The method holds the monitor of **this** while accessing the repository and rendering the report. If the database or renderer is slow, every thread needing this monitor must wait. If the repository invokes a callback back into this object that also needs the lock, complex lock ordering can arise.

You can narrow the critical section by taking a snapshot of the needed state and working outside the lock:

~~~java
public Report generateReport() {
    List<Row> snapshot;

    synchronized (stateLock) {
        snapshot = List.copyOf(rows);
    }

    List<Row> loaded = repository.enrich(snapshot);
    return renderer.render(loaded);
}
~~~

The example assumes `rows` is protected by `stateLock` and `Row` is immutable. **List.copyOf** creates a new immutable list, but it is a shallow copy; if `Row` elements are mutable, the snapshot still references the same objects. When an independent snapshot is needed, use immutable values or deep-copy the necessary fields.

General rule: lock to read or update minimal state; perform computation, I/O, and independent processing after releasing the lock.

## 5. Do Not Hold Locks While Calling I/O or Waiting on External Resources

The following operations typically have variable duration and should not be inside a critical section without a mandatory synchronization reason:

- Calling a database or waiting to acquire a connection.
- Sending an HTTP request, reading a socket, or waiting for a response.
- Reading/writing files.
- Waiting on a semaphore, queue, latch, or future.
- Calling another service or externally provided callback.
- Performing logging that may block.
- Running long CPU tasks or processing large payloads.
- Waiting for user input or device operations.

Risky example:

~~~java
synchronized (stateLock) {
    state = State.PROCESSING;
    Connection connection = dataSource.getConnection();
    callRemoteService(connection);
    state = State.DONE;
}
~~~

While waiting for the connection or remote service, every thread needing `stateLock` is blocked. If the remote service calls back into this component and needs this lock, a deadlock can occur.

A better organization is to separate state updates from external operations:

~~~java
long operationId;

synchronized (stateLock) {
    operationId = beginOperation();
}

Result result;
try (Connection connection = dataSource.getConnection()) {
    result = callRemoteService(connection);
}

synchronized (stateLock) {
    completeOperation(operationId, result);
}
~~~

This is an outline; real systems must handle errors, cancellation, and cases where state changed between the two lock acquisitions. An operation ID or version can be used to verify the result still applies to the right operation.

### When is it necessary to hold a lock across an external operation?

Only when an invariant requires the external operation to happen within an indivisible exclusive region, and the API contract guarantees no wait cycle can form. This case must be justified by design, have timeouts/bounds, and have its hold time measured. Do not hold a lock across I/O simply for coding convenience.

## 6. How Synchronized Releases Monitors

With **synchronized**, the JVM automatically releases the monitor when a thread exits the block or method, even when exiting due to an exception. This is a lifecycle safety advantage.

~~~java
synchronized (stateLock) {
    updateState();
    validateState(); // If an exception is thrown, the monitor is still released.
}
~~~

Monitors are reentrant: a thread that already owns a monitor can re-enter synchronized blocks/methods using the same monitor without deadlocking itself. However, reentrancy does not mean you should deeply chain synchronized methods; call chains can extend hold time and create confusing lock ordering.

### wait() releases the monitor; sleep() does not release the monitor

This is a critical distinction:

- **Object.wait()** requires the calling thread to own the monitor; the thread releases the monitor while waiting and must reacquire the monitor before `wait()` returns.
- **Thread.sleep()** does not release any monitor that the thread holds.

Example:

~~~java
synchronized (stateLock) {
    while (!ready) {
        stateLock.wait();
    }
    consumeReadyValue();
}
~~~

During `wait`, the monitor is released so another thread can update `ready` and call `notify`/`notifyAll`. Upon wakeup, the thread must reacquire the monitor before proceeding.

`wait()` only releases the monitor of the object it is called on. If the thread holds other locks, those locks remain held while waiting; therefore, do not call `wait()` while holding additional locks that the notifying thread needs to acquire.

Do not use:

~~~java
synchronized (stateLock) {
    while (!ready) {
        Thread.sleep(100);
    }
}
~~~

The thread sleeps while still holding the monitor, so another thread may be unable to enter the locked region to set `ready = true`. This is a design bug that can make the system wait until timeout or fail to make progress.

### Always check the condition in a loop

`wait()` can wake up spuriously (spurious wakeup), or another thread can change the condition before the waiting thread reacquires the monitor. Therefore, use **while**, not **if**.

`notify()` wakes only one arbitrary waiter; `notifyAll()` wakes all waiters on the monitor so they contend for the lock and recheck their conditions. Choose the API based on the number of wait condition types and synchronization structure.

The thread calling `notify`/`notifyAll` still holds the monitor until it exits the synchronized block/method. The awakened thread only proceeds after it has reacquired the monitor.

## 7. Lock and Condition

**ReentrantLock** provides a more explicit API than monitors, including **tryLock**, **lockInterruptibly**, optional fairness, and multiple **Condition**s.

~~~java
private final ReentrantLock lock = new ReentrantLock();
private final Condition hasItems = lock.newCondition();
private final Queue<Task> queue = new ArrayDeque<>();

Task take() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (queue.isEmpty()) {
            hasItems.await();
        }
        return queue.remove();
    } finally {
        lock.unlock();
    }
}

void submit(Task task) {
    lock.lock();
    try {
        queue.add(task);
        hasItems.signal();
    } finally {
        lock.unlock();
    }
}
~~~

**Condition.await()** releases the lock while waiting and reacquires it before returning. Like `wait()`, the condition must be checked in a loop. `unlock()` must be placed in `finally` to ensure the lock is released when an exception occurs.

Unlike `synchronized`, `ReentrantLock` does not automatically release when scope ends. Forgetting `unlock` can leave other threads waiting indefinitely.

### tryLock and lock acquisition timeout

~~~java
void updateWithTimeout() throws InterruptedException {
    if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
        throw new BusyException("State is busy");
    }
    try {
        updateState();
    } finally {
        lock.unlock();
    }
}
~~~

The timeout here bounds the time spent waiting to acquire the lock. It does not automatically limit how long the thread holds the lock after a successful acquisition. If `updateState()` runs for 10 seconds, the thread still holds the lock for 10 seconds unless the code designs cancellation points or restructures the critical section.

This is an important distinction when designing SLAs: lock acquisition timeout controls wait time; reducing hold time requires designing the scope of work.

## 8. Narrowing Locks with Snapshots and Immutable State

A useful technique is keeping shared state as an immutable object. Writers create a new state and swap the reference in a short critical section; readers take a snapshot and process it outside the lock.

~~~java
record ConfigSnapshot(String endpoint, int maxBatch, Duration timeout) {}

private final Object configLock = new Object();
private ConfigSnapshot config;

ConfigSnapshot currentConfig() {
    synchronized (configLock) {
        return config;
    }
}

void updateConfig(ConfigSnapshot next) {
    synchronized (configLock) {
        config = next;
    }
}
~~~

Because `ConfigSnapshot` is immutable, readers can use the object after releasing the lock without worrying about internal fields being mutated. If the snapshot contains collections, use immutable collections or copy the necessary data.

The example uses `record`, supported since Java 16. `List.copyOf` and `Map.copyOf` are available since Java 10; on older JDKs, use custom immutable classes and create appropriate copies.

With a reference safely published via `synchronized`, acquire/release creates a happens-before relationship: writes before releasing the monitor are visible to a thread that subsequently acquires the same monitor. You can use `volatile` or an atomic reference for some alternative structures, provided all related fields are safely published and invariants remain consistent.

Do not simply copy a list while retaining mutable elements and treat the snapshot as independent. A shallow copy protects the collection structure, not the internal state of its elements.

## 9. Lock Granularity: Coarse-Grained and Fine-Grained

A **coarse-grained lock** uses one lock to protect multiple pieces of data or multiple operations. Its advantage is simplicity and ease of maintaining invariants; its disadvantage is that independent operations must wait for one another.

**Fine-grained locking** partitions data into multiple regions with separate locks. Its advantage is increased parallelism; its disadvantage is having to manage multiple locks and lock acquisition order.

For example, a global cache can use one lock for the whole map. If keys are independent, it can be split into shards or use `ConcurrentHashMap`. However, if there is a total cache capacity invariant, splitting the lock must account for how the total is updated.

### Partitioning locks by resource

Locks can be chosen by:

- A business object/aggregate.
- A data partition or shard.
- A connection/session.
- A group of keys.
- A data structure with its own invariant.

Do not create one lock per request if data does not need request-level isolation; also do not use one global lock for all requests if states are completely independent.

### Lock striping

Lock striping maps many keys onto a fixed number of locks. It reduces the number of lock objects and allows different keys to operate in parallel when they map to different stripes. Two keys in the same stripe still wait on each other; collisions are a trade-off to accept and measure.

## 10. When to Use Concurrent Collections or Atomics?

If the need is only independent operations on a single element, concurrent data structures can reduce the need for manual locking:

- **ConcurrentHashMap** for concurrently accessed maps.
- **AtomicInteger** or **LongAdder** for certain counters.
- **BlockingQueue** for producer-consumer patterns.
- **CopyOnWriteArrayList** for read-heavy, write-rare lists.
- **ConcurrentLinkedQueue** for non-blocking queues in certain cases.

However, concurrent collections do not automatically make every sequence of operations atomic.

Example:

~~~java
if (!map.containsKey(key)) {
    map.put(key, value);
}
~~~

Two threads can both see the key is absent and both enter the branch. Use the appropriate atomic API:

~~~java
map.putIfAbsent(key, value);
~~~

For invariants spanning multiple fields or multiple collections, transaction logic or a shared lock is still needed. Do not combine multiple thread-safe operations and assume the entire sequence is atomic.

`ConcurrentHashMap.computeIfAbsent` can be useful, but the mapping function should be short and should not perform long I/O or recursively update the same map. If the function blocks for long, related updates can be affected depending on the implementation and key/bin contention.

## 11. ReadWriteLock and StampedLock

If the workload is read-heavy and write-light, **ReadWriteLock** can allow multiple readers to hold the read lock concurrently while a writer requires the exclusive write lock.

~~~java
private final ReentrantReadWriteLock rw =
    new ReentrantReadWriteLock();

Value read(String key) {
    rw.readLock().lock();
    try {
        return values.get(key);
    } finally {
        rw.readLock().unlock();
    }
}

void write(String key, Value value) {
    rw.writeLock().lock();
    try {
        values.put(key, value);
    } finally {
        rw.writeLock().unlock();
    }
}
~~~

`ReadWriteLock` has coordination overhead and is not always faster than `synchronized`/`ReentrantLock`. Many readers can starve writers if fairness is not suitable. Benchmark based on read/write ratio, critical section duration, and contention level.

If `Value` is mutable, do not return the reference directly and let the caller mutate it after the read lock is released. Return an immutable value or a copy so state is not modified outside synchronization.

**StampedLock** supports optimistic reads, allowing a reader to read without acquiring a read lock and then validate the stamp. If a writer intervenes, the reader must re-read under a read lock:

~~~java
long stamp = stampedLock.tryOptimisticRead();
long current = value;

if (!stampedLock.validate(stamp)) {
    stamp = stampedLock.readLock();
    try {
        current = value;
    } finally {
        stampedLock.unlockRead(stamp);
    }
}
~~~

Optimistic read is not permission to read an arbitrary mutable object graph without synchronization. The data read must be safely checkable and re-readable; do not dereference structures that a writer could mutate in a way that causes errors before validation. `StampedLock` is not reentrant, does not have full `ReentrantLock` semantics, and requires careful stamp management. Use it only when the data model and benchmarks prove a benefit.

## 12. Avoid Holding Locks While Waiting on Pools, Semaphores, or Queues

A common bottleneck is holding an application lock while waiting for another resource:

~~~java
synchronized (stateLock) {
    Connection connection = dataSource.getConnection();
    // ...
}
~~~

If the pool is out of connections, the thread holds `stateLock` for the entire wait time. Another thread needing `stateLock` to return state or release a condition may be blocked, making the situation worse.

Similarly, do not hold a lock while calling **Semaphore.acquire()**, **BlockingQueue.take()**, **Future.get()**, or waiting on the network without a very specific synchronization requirement.

A generally better organization:

1. Check and record intent inside a short locked region.
2. Release the lock.
3. Wait/acquire the external resource with a timeout.
4. Perform the work.
5. Reacquire the lock to update the result if state/version is still valid.
6. Clean up resources according to ownership.

When splitting like this, handle races: the component may have transitioned to CLOSING while the thread waited for the resource. Use a state machine, operation token, or version to confirm the operation is still permitted to complete.

## 13. Lock Ordering and Deadlock

Deadlock can occur when threads acquire locks in opposite orders.

Example:

- Thread A acquires lock X then waits for lock Y.
- Thread B acquires lock Y then waits for lock X.

Neither can make progress.

~~~mermaid
flowchart TD
    A[Thread A holds Lock X] --> B[Waits for Lock Y]
    C[Thread B holds Lock Y] --> D[Waits for Lock X]
    B --> E[Deadlock]
    D --> E
~~~

A common rule is to define a global lock order and always acquire in that order. If multiple accounts need locking, sort by a stable ID before acquiring locks. For multiple resource types, establish an ordering across types.

Ways to reduce risk:

- Do not invoke external callbacks while holding a lock.
- Avoid nested locks when possible.
- Keep critical sections short.
- Use `tryLock(timeout)` when appropriate to escape indefinite waits.
- Use thread dumps to find wait cycles.
- Design APIs so lock owners are not called back into by dependencies.

Lock acquisition timeouts can help detect or avoid indefinite waits, but they do not automatically resolve invariants if an operation is rejected midway. Appropriate rollback or error state handling is required.

## 14. Lock Fairness and Throughput

Some locks allow configuring fairness. A fair lock attempts to grant the lock in order of waiters that have waited longer; a non-fair lock can allow a newly arriving thread to acquire the lock ahead of older waiters.

Fairness can reduce starvation in some workloads, but usually increases overhead and reduces throughput. Non-fair locks can achieve higher throughput, though waiter tail latency may be worse.

Do not choose fair simply because it sounds fair. Measure:

- Throughput.
- p95/p99 lock wait.
- Max wait.
- Waiter count.
- Timeout/rejection rate.
- CPU and context switches.

Fairness also does not guarantee a maximum wait time; the scheduler, critical section duration, and other locks still have an impact.

## 15. Measuring Lock Wait Time and Hold Time

A system needs visibility into both lock wait time and lock hold time. This can be instrumented at the application layer:

~~~java
long waitStart = System.nanoTime();
lock.lock();
long acquiredAt = System.nanoTime();

try {
    updateSharedState();
} finally {
    long holdNanos = System.nanoTime() - acquiredAt;
    lock.unlock();
    recordLockWaitNanos(acquiredAt - waitStart);
    recordLockHoldNanos(holdNanos);
}
~~~

The example measures with **System.nanoTime()** because it is a monotonic clock suitable for measuring elapsed durations. Metrics should be aggregated by lock name/component; do not create a separate time series per request or thread.

With `synchronized`, there is no direct hook in Java code to measure acquire/release timestamps. You can instrument at the method/block level with a profiler, JFR, or switch the design to an explicit lock API if precise measurements are truly needed.

Do not call metrics backends or logging that may block while holding a lock. Record timestamps inside the critical section and publish metrics after releasing the lock, or use a lightweight, thread-safe, non-blocking recorder.

### Useful metrics

- Lock acquisition count.
- Lock wait time: average, p95, p99, max.
- Lock hold time: average, p95, p99, max.
- Count of `tryLock` timeouts or rejected acquisitions.
- Waiter/queue length if provided by the API; this is usually an estimate.
- Count of `BLOCKED` threads and associated stack traces.
- JFR monitor contention events.
- Impacted request latency and throughput.

## 16. Diagnosing with Thread Dumps and JFR

Thread dump:

~~~bash
jcmd <PID> Thread.print -l
~~~

For intrinsic monitors, thread dumps can show `BLOCKED` threads along with the lock owner. For `ReentrantLock`/AQS, waiters typically appear in `WAITING` or `TIMED_WAITING` at a `park` stack trace. Do not just count `BLOCKED`; inspect stack traces and lock owners.

Take multiple thread dumps a few seconds apart to see whether the same group of threads continues waiting on the same lock. If the owner changes and the system progresses, it may be transient contention. If the same owner holds the lock across multiple snapshots, inspect what the owner is doing.

JFR can record monitor contention-related events such as **jdk.JavaMonitorEnter** and **jdk.JavaMonitorWait**, depending on configuration and thresholds. Open the recording in Java Mission Control to inspect wait durations, stack traces, and involved threads. Locks using `ReentrantLock` are not necessarily represented as intrinsic monitor events; combine application instrumentation and thread dumps.

`ThreadMXBean` can provide `ThreadInfo`, lock owners, and some contention statistics when supported by the JVM and contention monitoring is enabled. Enabling monitoring can incur overhead; weigh this for long-term use.

## 17. Example: Reducing Lock Hold Time in Resource Management

Suppose a registry tracks worker state and performs a health check. The version holding the lock while pinging workers:

~~~java
synchronized (registryLock) {
    for (Worker worker : workers) {
        worker.ping(); // May wait on network.
        worker.updateHealth();
    }
}
~~~

If ping is slow, the entire registry is locked. Threads wanting to register a new worker, remove an old worker, or read state must wait.

You can take a snapshot of the worker list under the lock and ping outside:

~~~java
Map<WorkerId, Worker> snapshot;

synchronized (registryLock) {
    snapshot = Map.copyOf(workersById);
}

for (Map.Entry<WorkerId, Worker> entry : snapshot.entrySet()) {
    WorkerId workerId = entry.getKey();
    Worker worker = entry.getValue();
    HealthResult result = worker.pingWithTimeout();
    synchronized (registryLock) {
        if (workersById.get(workerId) == worker) {
            healthById.put(workerId, result);
        }
    }
}
~~~

This reduces the time `registryLock` is held, though you still need to check:

- Could a worker be closed after the snapshot is created?
- Can `pingWithTimeout()` be cancelled when a worker closes?
- Are `workersById` and `healthById` always accessed under the same `registryLock`?
- If a worker is removed and re-added with the same identity, a version/token is needed to avoid updating the wrong generation.

This can be improved with an ID map, generation numbers, or lifecycle state. The example above updates a simple health snapshot under the lock; if the update also calls external code or performs I/O, separate that part out. The goal is protecting brief invariants while external tasks execute independently.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Synchronizing the entire method | Holds lock across I/O or long processing | Switch to small synchronized blocks |
| Locking `this` or a public object | External code can contend on the same monitor | Use a `private final` lock |
| Holding lock while acquiring connection | Other threads blocked when pool is slow | Acquire outside lock, update state with token |
| Calling callbacks while holding lock | Callback can acquire other locks or call back in | Copy callback list and invoke outside lock |
| Using `sleep` inside `synchronized` | Sleeps while still holding monitor | Use `wait`/`Condition` or a scheduler |
| Using `if` around `wait` | Spurious wakeups or races break the condition | Use `while` |
| `ReentrantLock` missing `finally` | Lock not released on exception | Unlock inside `finally` |
| Treating `tryLock` timeout as hold-time timeout | Critical section can still hold lock for long | Measure and narrow hold time separately |
| Unordered fine-grained locks | Deadlock due to lock inversion | Enforce lock ordering |
| Treating concurrent collection as a transaction | Multi-step sequences are not atomic | Use atomic APIs or a lock protecting the invariant |
| Metrics/logging while holding lock | Extends critical section duration | Record lightweight metrics, publish after unlock |
| Shallow copy snapshot of mutable objects | Readers still observe mutated data | Use immutable values or appropriate deep copies |

## 19. Lock Scope Review Checklist

- [ ] Identified which invariants need protection.
- [ ] All relevant readers/writers follow the same synchronization mechanism.
- [ ] Lock object has clear ownership and is not unintentionally shared.
- [ ] Critical section contains only operations necessary to protect invariants.
- [ ] No database, HTTP, file, socket, or callback calls while holding locks if separable.
- [ ] No waiting on connection pools, semaphores, queues, or Futures inside critical sections.
- [ ] Snapshots use immutable data or deep copies when needed.
- [ ] Distinguished lock wait time from lock hold time.
- [ ] `wait()`/`Condition.await()` uses a loop to check conditions.
- [ ] Did not confuse `sleep()` with releasing a lock.
- [ ] `ReentrantLock` always unlocks in `finally`.
- [ ] Lock ordering defined when multiple locks are needed.
- [ ] Coarse/fine-grained locking chosen based on invariants and benchmarks.
- [ ] Concurrent collections not mistaken as atomic for multi-step sequences.
- [ ] Metrics exist for wait/hold times and timeouts/rejections.
- [ ] Thread dumps/JFR available when contention rises.
- [ ] Lock shutdown and resource cleanup follow ownership rules.

## Conclusion

Locks must protect the right invariants with the smallest possible scope. Lock hold time should include only reading or updating shared state that requires consistency. Database calls, network calls, file I/O, pool waits, callbacks, and long CPU processing should generally happen after releasing the lock, using state/version or tokens to verify results remain valid.

Distinguish lock wait time from lock hold time: wait time shows how long threads must wait; hold time shows how long an owner retains the synchronization resource. Use immutable snapshots, appropriate lock granularity, concurrent/atomic APIs, and consistent lock ordering to reduce contention while protecting data.

Thread dumps, JFR, and wait/hold metrics help pinpoint which locks are slowing the system down. Measuring against realistic workloads, fixing long critical sections, and re-verifying throughput alongside tail latency keeps tasks progressing without creating bottlenecks on shared resources.
