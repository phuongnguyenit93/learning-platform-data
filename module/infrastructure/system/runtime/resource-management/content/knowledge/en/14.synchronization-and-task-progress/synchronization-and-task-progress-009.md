# Avoiding Circular Waits Between Locks, Queues, and Connection Pools

A multithreaded application can deadlock even when every individual component works properly. One thread holds a lock and waits for a database connection; another thread holds a connection and waits for that lock. A consumer holds a lock while waiting on an empty queue, while the producer needs that exact lock to enqueue. A group of workers occupies an entire executor and waits on child tasks submitted to the same executor. These scenarios share one trait: a thread holds a resource needed by another thread while waiting for a resource held by that other thread.

Resolving this requires looking at the entire dependency chain between threads and resources, rather than inspecting a single lock or connection pool in isolation. A wait-for graph expresses who holds what and who is waiting on what. From there, you can eliminate holding resources while waiting, standardize acquisition ordering, enforce timeouts/deadlines, bound queues and concurrency, and collect thread dumps alongside per-pool metrics.

This lesson belongs to **RUNTIME_RESOURCE_MANAGEMENT**: managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; controlling allocation/reclamation lifecycles, setting timeouts, bounding load, monitoring JVM/container metrics, and handling bottlenecks or leaks. The focus is avoiding wait cycles across locks, queues, executors, and database connections so tasks either make progress or fail cleanly.

## 1. What Is a Circular Wait?

A circular wait occurs when a group of threads forms a dependency cycle. Each thread is waiting for a resource or condition that can only be released or produced by another thread in the same cycle.

Simple two-lock example:

- Thread A holds lock X and waits for lock Y.
- Thread B holds lock Y and waits for lock X.
- A cannot continue to release X; B cannot continue to release Y.

This is a classic deadlock. In real applications, resources in a cycle are not limited to locks. They can be:

- Worker slots in an executor.
- Items or free slots in a bounded queue.
- Database connections from a pool.
- Semaphore permits.
- Sockets/response bodies or file handles.
- Database transaction locks.
- Conditions or callbacks requiring another thread to signal.

A cycle can cross multiple layers: a thread holds an application lock and waits on a connection pool; a connection is held by another transaction; that transaction calls code needing the application lock. Without seeing the full cycle, it is easy to fix the wrong place.

## 2. Wait-For Graph: Representing Threads and Resources

A wait-for graph models hold and wait relationships:

- Thread nodes represent executing tasks.
- Resource nodes represent locks, permits, connections, queue slots, or worker capacity.
- Edges from thread to resource mean the thread is waiting for the resource.
- Edges from resource to thread mean the resource is currently held or occupied by that thread.

When the graph contains a wait cycle that cannot be broken by independent progress, the system risks deadlock.

Example: two threads both need a lock and a database connection.

~~~text
Thread A --holds--> AppLock
Thread A --waits--> DB connection
DB connection --held by--> Thread B
Thread B --waits--> AppLock
~~~

The cycle is:

~~~text
Thread A -> DB connection -> Thread B -> AppLock -> Thread A
~~~

Increasing worker counts or queue capacities does not necessarily break the cycle. You must remove a wait edge, change acquisition order, or stop holding one resource while waiting for another.

### 2.1. Four conditions commonly leading to deadlock

Classic deadlocks occur when these hold simultaneously:

1. **Mutual exclusion:** a resource has only one owner at a time.
2. **Hold and wait:** a thread holds one resource while waiting for another.
3. **No preemption:** resources cannot be safely revoked forcibly from their owner.
4. **Circular wait:** a cycle of threads waiting on one another exists.

Designs can prevent deadlock by breaking at least one condition. For example, not holding a lock while waiting for a connection breaks hold-and-wait between those two resource types. Enforcing consistent lock ordering breaks circular-wait within that lock group.

Not every slow system is deadlocked. Distinguish deadlock from starvation, livelock, pool exhaustion, and overload.

## 3. Distinguishing Deadlock, Starvation, Livelock, and Pool Exhaustion

| Phenomenon | Symptoms | Common causes |
|---|---|---|
| Deadlock | Group of threads waits indefinitely for each other; dependency cycle present | Reversed lock order, holding a resource while waiting on another |
| Starvation | A thread/task never gets a resource or worker | Low fairness, long tasks monopolizing capacity, unsuitable priorities |
| Livelock | Threads stay active but repeatedly yield/roll back without completing | Synchronized retries or backoff, repeated contention |
| Pool exhaustion | All connections/workers/permits occupied; new tasks wait or are rejected | Capacity smaller than demand, resources held too long or leaked |
| Overload | Arrival rate exceeds processing capacity; queues and latency grow | No admission control, retries amplifying load |

Pool exhaustion can escalate into deadlock if connection owners wait on a condition that can only be cleared by tasks waiting for a connection. However, a full pool by itself does not prove deadlock; it may simply reflect load exceeding capacity or slow queries.

Starvation also does not require a cycle. For example, a low-priority task can be repeatedly preempted by high-priority tasks. Livelock differs from deadlock in that threads remain active without making useful progress.

## 4. Wait Cycles Between Application Locks and Database Connections

A common design mistake is holding an application lock while acquiring a connection or running a query.

### 4.1. Example creating a wait cycle

Suppose there are two threads:

- Thread A acquires `stateLock`, then calls a repository and waits for a connection.
- Thread B already acquired a connection inside a transaction, then calls a service needing `stateLock`.

Graph:

~~~text
Thread A: holds stateLock -> waits for DB connection
Thread B: holds DB connection -> waits for stateLock
~~~

If the pool has no other connections and B cannot release its connection before acquiring the lock, A and B can wait for each other indefinitely.

### 4.2. Do not hold locks while accessing the database

Avoid this pattern:

~~~java
synchronized (stateLock) {
    updateLocalState();
    repository.save(entity); // May wait on connection or query.
}
~~~

The database call can block due to pool exhaustion, network latency, lock waits, or slow queries. Meanwhile, every thread needing `stateLock` is blocked.

Prefer separating in-lock state reads/updates from I/O:

~~~java
Entity snapshot;
synchronized (stateLock) {
    updateLocalState();
    snapshot = createSnapshot();
}

repository.save(snapshot);
~~~

The example assumes `snapshot` is an immutable copy or no longer concurrently modified after leaving the critical section. If in-memory state and the database must change atomically, use transactions/outbox or an explicit synchronization protocol; never stretch an application lock across a network call to simulate atomicity.

### 4.3. Do not hold connections while waiting on application locks or remote services

Similarly, avoid acquiring a connection and then calling HTTP or waiting on an unrelated lock before committing/rolling back. Connections held during waits drain pool capacity.

A transaction should:

1. Acquire a connection for a short scope.
2. Execute necessary queries/updates.
3. Commit or roll back.
4. Close the connection to return it to the pool.
5. Perform non-transactional work afterward.

If a message must be sent after transaction commit, consider a transactional outbox: write the event into an outbox table in the same transaction, then let a separate worker publish messages. This avoids holding connections and transactions while waiting on brokers/network.

## 5. Wait Cycles Between Queues and Locks

`BlockingQueue` can wait when empty (`take`) or full (`put`). These operations can block for long durations. Calling them while holding a lock that producers/consumers also need can deadlock the application.

### 5.1. Consumer holding a lock while waiting on an empty queue

Dangerous pattern:

~~~java
synchronized (stateLock) {
    Item item = queue.take();
    process(item);
}
~~~

If the queue is empty, the consumer holds `stateLock` while waiting for an item. The producer needs the same lock to update state and enqueue an item; the producer cannot put an item into the queue to wake the consumer.

### 5.2. Producer holding a lock while waiting on a full queue

Another variant:

~~~java
synchronized (stateLock) {
    updateState();
    queue.put(item);
}
~~~

If the queue is full and the consumer needs `stateLock` before taking an item, the producer holds the lock waiting for free space while the consumer waits on the lock to free space. This is a wait cycle between a lock and queue capacity.

### 5.3. Perform queue operations outside critical sections

With thread-safe queues, `put`, `take`, `offer`, or `poll` usually do not need to be wrapped in the same application lock. Build the data to send inside a short critical section, then enqueue outside:

~~~java
Event event;
synchronized (stateLock) {
    event = createImmutableEventFromCurrentState();
}

if (!queue.offer(event, 100, TimeUnit.MILLISECONDS)) {
    handleQueueFull(event);
}
~~~

On the consumer side, dequeue the item first before entering the lock if processing must update shared state:

~~~java
Item item = queue.poll(100, TimeUnit.MILLISECONDS);
if (item != null) {
    synchronized (stateLock) {
        applyToState(item);
    }
}
~~~

If the queue is full and enqueueing fails, enforce a clear policy: reject, bounded retry, write to a durable store, or apply backpressure. Never mark an event as published in shared state before ensuring it can be delivered, unless appropriate rollback/outbox handling exists.

## 6. Wait Cycles Between Executor Workers and Child Tasks

Executors have a finite number of workers. If all workers are running parent tasks, and each parent submits a child task to the same executor and blocks waiting on `Future.get()`, child tasks have no worker to run on.

Example with a two-worker pool:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

Callable<Integer> parent = () -> {
    Future<Integer> child = pool.submit(() -> 42);
    return child.get();
};

Future<Integer> first = pool.submit(parent);
Future<Integer> second = pool.submit(parent);
~~~

Both workers run parent tasks and wait on child tasks. Both child tasks sit in the queue with no free workers left. This is capacity-induced thread-pool starvation/deadlock, even with no monitor locks held.

### 6.1. Use composition instead of blocking `get`

With `CompletableFuture`, compose stages instead of blocking a worker waiting on child tasks:

~~~java
CompletableFuture<Integer> child =
        CompletableFuture.supplyAsync(() -> 42, pool);

CompletableFuture<String> result =
        child.thenApply(value -> "result=" + value);
~~~

In real applications, wire futures according to data dependencies and pass explicit executors for async stages. Do not call `get()` or `join()` inside workers just to await tasks submitted to the same pool.

Stages without the `Async` suffix can run on the thread completing the preceding stage. If a callback performs blocking or long CPU work, specify an appropriate executor using async stage overloads with an executor argument.

### 6.2. Splitting pools is not always enough

Moving parent and child tasks to separate executors breaks starvation on worker slots, yet queues, timeouts, and dependencies still need bounds. If parent tasks hold connections or locks while waiting on child tasks, a cycle can still form across the other pool.

Draw the entire wait-for graph after splitting pools. The goal is removing hold-while-wait relationships across resources, not merely shifting the wait point to another executor.

## 7. Consistent Lock Acquisition Ordering

If an operation genuinely requires multiple locks simultaneously, all code paths must acquire them in the same global order.

For example, transferring money between two accounts. If one thread locks account A then B while another locks B then A, the two operations can deadlock.

~~~java
void transfer(Account from, Account to, long amount) {
    if (from == to) {
        return;
    }

    Account first = from.id() < to.id() ? from : to;
    Account second = from.id() < to.id() ? to : from;

    first.lock().lock();
    try {
        second.lock().lock();
        try {
            from.debit(amount);
            to.credit(amount);
        } finally {
            second.lock().unlock();
        }
    } finally {
        first.lock().unlock();
    }
}
~~~

The example assumes IDs are unique and stable. Every code path locking two accounts must follow the same ordering rule. Use `try/finally` to ensure lock release even when logic throws exceptions.

Across multiple lock types, define the ordering explicitly in design docs and code reviews. Do not insert new locks arbitrarily into an established order. Whenever possible, reduce simultaneously held locks using immutable snapshots, atomic updates, actors/message passing, or split critical sections.

## 8. Using `tryLock` and Deadline-Bound Timeouts

`synchronized` provides no timeout API for trying to acquire a monitor. When timeouts or wait cancellation are needed, `ReentrantLock` provides `tryLock` and `lockInterruptibly`.

~~~java
if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    throw new TimeoutException("Could not acquire lock within deadline");
}
try {
    updateState();
} finally {
    lock.unlock();
}
~~~

Timeouts do not fix designs that contain wait cycles. They turn an indefinite wait into a controlled failure provided every layer handles timeouts and frees resources cleanly.

### 8.1. Using one shared deadline

Do not allocate a fresh full timeout to every step because total duration can exceed the SLA. Create a deadline with `System.nanoTime()` and compute remaining time before each wait:

~~~java
long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(500);

long remaining = deadline - System.nanoTime();
if (remaining <= 0 ||
        !lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("Deadline exceeded waiting for lock");
}
try {
    remaining = deadline - System.nanoTime();
    if (remaining <= 0 ||
            !dbPermits.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
        throw new TimeoutException("Deadline exceeded waiting for DB permit");
    }
    try {
        executeDatabaseWork();
    } finally {
        dbPermits.release();
    }
} finally {
    lock.unlock();
}
~~~

This snippet illustrates propagating one deadline across steps, though it still holds the lock while waiting for a DB permit. In production designs, eliminate nesting these two resources whenever possible; this example merely demonstrates overall timeout accounting. Better yet, take a snapshot under lock, release the lock, and then acquire the permit and access the database.

`System.nanoTime()` is suited for elapsed intervals because it is independent of wall-clock time. Do not use `currentTimeMillis()` for relative timeouts if system clocks can be adjusted.

### 8.2. Timeouts at every layer

Configure appropriate timeouts for:

- `tryLock` when acquiring locks.
- `Semaphore.tryAcquire` when acquiring permits.
- `BlockingQueue.offer`/`poll` when enqueueing/dequeueing.
- Connection acquisition in database pools.
- Query/statement timeouts in the database.
- Connect/read/response timeouts in HTTP/socket clients.
- `Future.get(timeout, unit)` if callers must wait on results.
- Executor shutdown and waiting for workers to terminate.

An outer-layer timeout does not automatically cancel inner-layer operations. When a deadline expires, cancel futures/tasks as appropriate, close resources, release permits, and ensure transaction rollback/connection release.

## 9. Never Hold a Resource While Waiting for Another Resource

This is the most effective design principle for breaking cycles:

- Do not hold an application lock while acquiring a database connection.
- Do not hold a database connection while calling remote HTTP or waiting on a queue.
- Do not hold a semaphore permit while waiting on an unrelated lock.
- Do not hold an executor worker by blocking on child tasks in the same pool.
- Do not hold a queue lock while waiting for items or queue capacity.
- Do not hold files/sockets/resources after a task completes.

An operation may require multiple resources, so split it into phases:

1. Read or snapshot state inside a short critical section.
2. Release lock.
3. Acquire external resource with timeout.
4. Perform I/O or computation.
5. Free resource in `finally`/`try-with-resources`.
6. If state must be updated, re-enter a short critical section and verify version/state remains valid.

If state changed while I/O was running, handle it via version checks, compare-and-set, or optimistic concurrency. Never hold a lock across I/O simply to avoid validating state afterward.

## 10. Semaphores, Connection Pools, and Allocation Order

Semaphores are often used to limit concurrent operations. Connection pools also have finite capacity. When combining them, prevent requests from holding permits while waiting long on connections or holding connections while waiting on other permits.

A simple approach is sizing the DB semaphore no larger than connection capacity reserved for that workload, and acquiring the permit before borrowing a connection. Once the connection returns to the pool, release the permit in `finally`.

~~~java
if (!dbPermits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
    throw new RejectedExecutionException("DB concurrency limit reached");
}
try (Connection connection = dataSource.getConnection()) {
    runQuery(connection);
} finally {
    dbPermits.release();
}
~~~

If the connection pool serves other consumers bypassing the semaphore, permits cannot guarantee immediate connection availability. Acquisition timeouts and pending-borrower metrics are still needed.

Do not create a separate semaphore per repository if the goal is capping total database concurrency. Repositories must share a common quota or pool-level admission control. If there are multiple databases or workload classes, allocate quotas aligned with actual resources.

## 11. Bounded Queues, Backpressure, and Rejection Policies

Unbounded queues can cause uncontrolled heap growth. Bounded queues prevent backlog from exceeding capacity, yet when full, producers need an explicit policy:

- Block with timeout to apply backpressure.
- Reject tasks and return overload errors.
- Drop tasks if business semantics permit.
- Persist to a durable queue/store for later processing.
- Throttle producers using rate limits.

Do not block producers while holding locks or connections. If a producer cannot wait, use timed `offer` or non-blocking `offer` and handle failure.

### 11.1. Queue capacity must account for wait duration

A larger queue does not make a system process faster. It only allows more tasks to exist and wait longer, retaining objects/payloads on the heap and increasing tail latency.

Use Little's Law to estimate steady-state tasks in the queue/system:

\[
L = \lambda \times W
\]

If a queue receives 200 tasks/second and average wait time is 2 seconds, average queued tasks can be around 400. When service time rises, queue depth and retained heap can grow even if arrival rate stays constant.

Size capacity based on wait SLAs, memory per task, and processing capacity when dependencies slow down. Measure p95/p99 queue wait, not just averages.

### 11.2. Rejection policies must fit the calling thread

`CallerRunsPolicy` can apply backpressure by running tasks on the submitting thread. However, if the submitting thread is an event loop, request acceptor, or a thread holding a lock/connection, that policy can stall that thread itself.

`AbortPolicy` rejects with an exception; callers must translate this into 429/503 responses or bounded retries. `DiscardPolicy` and `DiscardOldestPolicy` drop work; use only when semantics allow and track dropped-task metrics.

## 12. Proper Use of `Condition` and `wait`/`notify`

With monitor `wait()`, a thread must own the monitor when calling, though `wait()` releases the monitor while waiting and reacquires it before continuing. Check the condition in a loop because spurious wakeups can occur or state can change before the thread reacquires the lock.

~~~java
synchronized (monitor) {
    while (!conditionIsReady()) {
        monitor.wait();
    }
    consumeReadyState();
}
~~~

Producers update state under the same monitor and call `notifyAll()` or `notify()` per protocol:

~~~java
synchronized (monitor) {
    updateCondition();
    monitor.notifyAll();
}
~~~

Do not use `if` instead of `while` around `wait()`. Do not wait on conditions outside a monitor without a matching wakeup mechanism. In new code, `Condition` paired with `ReentrantLock`, `BlockingQueue`, `Semaphore`, or `CompletableFuture` usually makes protocols clearer.

## 13. Transactions, Locks, and Message Publishing

A deadlock can happen inside the database instead of the JVM. Two transactions updating rows in opposite orders can cause a database deadlock. Databases normally detect this and roll back one transaction, yet applications still need bounded retries and idempotency.

Example:

- Transaction A locks row 1 then waits for row 2.
- Transaction B locks row 2 then waits for row 1.

Solutions:

- Update rows in a consistent order.
- Keep transactions short.
- Avoid calling remote services while a transaction is open.
- Retry deadlock/serialization errors only when operations are idempotent or protected by deduplication keys.
- Use backoff with jitter and cap retry attempts.

If events must be published after DB writes, a transactional outbox writes business changes and event records in the same transaction. Workers publish events afterward and mark status. Design idempotent consumers because publishing may be retried.

## 14. Diagnosing with Thread Dumps and JVM Tools

Thread dumps are the starting point to see which locks threads hold and where they are waiting:

~~~bash
jcmd <pid> Thread.print -l
~~~

Or:

~~~bash
jstack -l <pid>
~~~

Inspect dumps by group:

- `BLOCKED`: threads waiting for monitor locks.
- `WAITING`/`TIMED_WAITING`: threads waiting on conditions, queues, futures, parks, or timeouts.
- Stack traces containing `DataSource.getConnection`, pool borrow, or driver calls: likely waiting for connections.
- Stack traces containing `BlockingQueue.put`/`take`: waiting on queue capacity or items.
- Stack traces containing `Future.get`/`join`: waiting on another task.
- Stack traces containing socket read or HTTP client: waiting on I/O.
- Stack traces containing `ReentrantLock`/`Condition`: check owners, waiters, and acquisition order.

Capture multiple thread dumps over an interval to see whether threads make progress or stay stuck with unchanging stacks/states. A single snapshot may just catch normal transient waiting.

### 14.1. `ThreadMXBean` and detection limits

`ThreadMXBean.findDeadlockedThreads()` can detect deadlocks involving monitors and JVM-managed ownable synchronizers. `findMonitorDeadlockedThreads()` focuses only on monitors.

These APIs do not detect every logical wait cycle across database connection pools, queue capacities, executor worker slots, or remote services. Reporting no deadlocks does not prove the system has no application-level circular waits.

For deadlocks spanning heterogeneous resources, combine thread dumps, pool metrics, queue metrics, transaction logs, and traces. Construct a wait-for graph from evidence: which thread holds a resource, which thread waits on it, and who can release it.

### 14.2. Metrics to correlate

| Component | Metrics to inspect |
|---|---|
| Lock | Contention count, wait duration, owner/waiter if instrumented |
| Executor | Pool size, active workers, queue depth, rejected tasks, task duration |
| Queue | Size, remaining capacity, enqueue/dequeue rate, oldest item age |
| Database pool | Active/idle/pending connections, acquire latency, timeouts |
| Database | Active sessions, lock waits, deadlock count, transaction duration |
| Semaphore | Permits available/used, wait duration, timeouts/rejections |
| Request | In-flight count, latency p95/p99, deadline exceeded, cancellations |
| JVM/OS | Thread count, CPU, heap, RSS, file descriptors, and socket counts |

Synchronize timestamps across thread dumps, JFR, application logs, pool metrics, and database monitoring. Collecting metrics at misaligned timestamps produces a dependency graph that does not reflect a single consistent state.

## 15. Production Incident Workflow for a Wait Cycle

1. **Throttle ingress:** apply admission control or rate limiting so queues and in-flight requests stop growing.
2. **Capture evidence:** multiple thread dumps, executor/queue/connection pool metrics, DB session/lock waits, and request traces.
3. **Identify resource owners:** find threads/transactions holding locks, connections, permits, or worker slots.
4. **Identify wait edges:** find what resources or conditions owners are waiting on.
5. **Draw the wait-for graph:** link threads and resources until you locate a cycle or identify a non-cyclic bottleneck.
6. **Classify:** deadlock, starvation, livelock, pool exhaustion, or overload.
7. **Break the cycle:** eliminate holding resources while waiting, standardize acquisition order, or decouple task dependencies.
8. **Add deadlines and cleanup:** timeouts, cancellation, rollback, close, and permit release on all error paths.
9. **Audit retries:** cap attempts, apply backoff/jitter, and enforce idempotency so retries do not amplify load.
10. **Reproduce under control:** use similar concurrency and dependency latency to verify the cycle is gone.
11. **Monitor post-fix:** queue age, pending connections, lock waits, task completions, and p95/p99 must return to stable ranges.

Never blindly raise thread counts, connection pools, or queue capacities. Raising capacity can mask symptoms briefly while allowing more resources to be held and making incidents worse.

## 16. Preventive Design

Apply these principles in code reviews and designs:

- Short critical sections; no I/O or waiting on resources inside locks.
- Consistent acquisition order when multiple locks must be held.
- Immutable snapshots/version checks to shorten lock hold times.
- Clear owners/lifecycles for every executor, connection pool, and client.
- Bounded queues and admission control at task ingress.
- Timeouts/deadlines propagated across all layers, not just the HTTP server.
- Semaphores and connection pools sized with clear capacity alignment.
- Never block workers waiting on child tasks in the same pool when composition is possible.
- Use thread-safe queues directly; never wrap blocking `put`/`take` inside application locks.
- Release locks/permits/connections in `finally` or `try-with-resources`.
- Bounded retries with backoff and idempotency.
- Metrics for queue age, pending connections, lock waits, and task latency.

## 17. Composite Example: Queue, Executor, and Database Bottlenecked Together

A service has a bounded queue, an 8-worker executor, and an 8-connection database pool. Each worker takes a task from the queue, acquires a connection, and holds that connection while waiting on an application lock. Another thread holds the application lock and blocks trying to enqueue into the full queue. Consumers need the application lock before taking a new item.

Wait edges can look like:

~~~text
Worker A..H --holds--> DB connections
Worker A..H --waits--> AppLock
Producer --holds--> AppLock
Producer --waits--> Queue capacity
Consumer --waits--> AppLock before dequeue
~~~

The queue is full so a consumer must dequeue to free a slot; yet the consumer cannot acquire the lock. The producer holds the lock waiting for a queue slot. Workers hold connections waiting for the lock. The connection pool exhausts, preventing other tasks from running queries.

Ordered fixes:

1. Consumers dequeue without holding the application lock.
2. Producers create events/snapshots under the lock and enqueue outside the lock with a timeout.
3. Workers never hold DB connections while waiting on application locks; snapshot state beforehand or update state post-transaction with a version check.
4. Keep transactions short and make no remote service calls inside transactions.
5. Give queues, executors, and DB pools explicit capacities/timeouts/rejection policies.
6. Monitor queue age, DB pending borrowers, lock waits, and task durations.

Simply increasing queue size or pool size will not break this cycle. The hold/wait edges forming the ring must be removed.

## 18. Common Mistakes

1. **Looking for deadlocks only between two locks:** missing connections, queues, and worker slots.
2. **Holding locks while calling DB/HTTP:** extends critical sections and creates hold-and-wait.
3. **Holding connections while waiting on queues or locks:** exhausts connection pools.
4. **Calling `BlockingQueue.put`/`take` inside `synchronized` blocks:** can create wait cycles with producers/consumers.
5. **Parent tasks blocking on child tasks in the same executor:** causes worker starvation.
6. **Increasing threads/connections/queues to mask bottlenecks:** further grows memory and backlogs.
7. **Setting timeouts only at the outer request layer:** inner operations can keep holding resources.
8. **Swallowing `InterruptedException`:** prevents cancellation and shutdown from progressing.
9. **Retrying immediately:** amplifies load and triggers livelock.
10. **Relying on `ThreadMXBean` as a detector for all deadlocks:** misses cycles spanning pools/queues/DB.
11. **Missing resource ownership:** unclear who must close, roll back, or release.
12. **Misaligned timestamps:** makes constructing accurate wait-for graphs difficult.

## 19. Circular Wait Prevention Checklist

- Identified involved locks, queues, executors, semaphores, connection pools, and transactions.
- Mapped a wait-for graph for waiting threads/resources.
- No application locks held while waiting on DB connections, sockets, queues, or futures.
- No DB connections held while calling remote services or waiting on application locks.
- Multi-lock operations follow a uniform acquisition order.
- Queue `put`/`take` do not execute inside critical sections that could block producers/consumers.
- Tasks do not block waiting on child tasks in the same bounded executor when composition is possible.
- Executors, queues, and connection pools have bounds, timeouts, and rejection policies.
- Timeouts/deadlines propagate across steps; cancellation frees resources properly.
- `InterruptedException` is handled and interrupt status restored when needed.
- Short transactions; bounded retries with backoff and idempotency.
- Thread dumps, pool metrics, and database lock metrics correlated at matching timestamps.
- Load tests cover slow dependencies, full queues, and exhausted connection pools.

Avoiding circular waits requires treating locks, queues, executors, and connection pools as an interconnected resource system. By never holding one resource while waiting for another, maintaining consistent acquisition ordering, bounding queues and pools, and enforcing end-to-end timeouts/deadlines, applications lower deadlock risk and can reject or cancel tasks before bottlenecks spread.
