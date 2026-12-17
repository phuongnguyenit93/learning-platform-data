# Avoiding Holding Locks During Network Calls or Slow I/O

## Why Should a Lock Not Wrap an I/O Operation?

Locks are meant to protect shared state for a short duration. When a thread holds a lock and then calls an HTTP service, queries a database, reads a file, or waits on a socket, the lock hold time becomes dependent on external systems. An operation that normally takes a few milliseconds can stretch to several seconds due to network timeouts, retries, connection pool exhaustion, or downstream overload.

During that time, every thread needing the same lock must wait even though the lock owner is doing no CPU work most of the time. As a result, lock contention increases, request latency propagates, workers are occupied, queues grow longer, and other resources such as connections, buffers, or request contexts are held longer.

The practical rule is: **read and update the protected state inside a short critical section; perform I/O outside the lock; after I/O completes, reacquire the lock to check state and commit the result**. When releasing the lock midway, state can be changed by another thread, so a version, generation, state transition, or equivalent validation mechanism is needed to avoid writing stale results over newer state.

## 1. What Should a Critical Section Protect?

A critical section is the code segment that accesses or mutates shared data requiring atomicity or consistent invariants. Examples:

- Checking whether a job is in the `READY` state.
- Transitioning a job from `READY` to `IN_PROGRESS`.
- Updating a shared counter or map.
- Committing a result if it still belongs to the right processing session.
- Adding/removing an element from a non-thread-safe data structure.

The following operations generally should not be inside a critical section:

- Calling HTTP, RPC, or a message broker.
- Waiting for a database connection or running a slow query.
- Reading/writing files, sockets, or streams that may block.
- `sleep`, `Future.get()`, or waiting on another latch/future.
- Invoking callbacks/plugins provided by external code.
- Performing heavy serialization/compression if it can be done outside the lock.

A good critical section typically only checks invariants, copies required data, updates state, and returns control quickly. If long CPU processing is needed, consider immutable snapshots, data partitioning, or computing outside the lock and committing with validation.

### 1.1. How Does Lock Contention Propagate?

```mermaid
flowchart TD
    A[Thread A acquires lock] --> B[Calls HTTP / DB while still holding lock]
    B --> C[Downstream slow or times out]
    C --> D[Lock remains held]
    E[Thread B needs same lock] --> F[BLOCKED / waiting]
    G[Thread C needs same lock] --> H[BLOCKED / waiting]
    D --> I[Queue and request latency increase]
    F --> I
    H --> I
    I --> J[Workers, connections, and memory held longer]
```

A single slow request can become a bottleneck for an entire group of requests simply because those requests need the same lock. If the thread holding the lock also holds a connection or buffer, waiting also reduces the capacity of those associated pools.

### 1.2. Do Not Confuse `sleep()` with Yielding a Lock

`Thread.sleep()` does not release monitors or `Lock`s. If `sleep` is called while inside `synchronized` or holding a `ReentrantLock`, the thread keeps holding the lock while sleeping.

`Object.wait()` releases the object's monitor while waiting and reacquires it before returning. `Condition.await()` also releases the associated lock while waiting and reacquires it before continuing. These two APIs are used to wait for a synchronization condition, not as a way to wrap a network call to make I/O safe. When waiting on I/O, perform I/O outside the critical section.

## 2. Anti-Pattern: Holding `synchronized` During Network Calls

The following example protects state with `synchronized`, but holds the monitor throughout the remote service call:

```java
final class ProfileService {
    private Profile cachedProfile;

    synchronized Profile refreshProfile(String userId) throws IOException {
        Profile latest = remoteClient.fetchProfile(userId);
        cachedProfile = latest;
        return latest;
    }
}
```

If `fetchProfile()` takes 3 seconds, every thread calling `refreshProfile()` on the same instance must wait for the monitor. One timed-out request can cause other requests to queue up behind it.

The problem is not the `synchronized` keyword itself. The problem is that the monitor scope covers an operation with an uncontrolled completion time. Also note that `synchronized` is reentrant; having the same thread call another synchronized method does not reduce monitor hold time.

## 3. Safe Pattern: Take Snapshot, Perform I/O Outside Lock, Commit with Validation

A common pattern consists of three phases:

1. **Prepare under lock**: verify state, mark work in progress, create an immutable snapshot, and capture generation/version.
2. **Execute outside lock**: make network or I/O calls with timeouts; do not hold the shared state lock.
3. **Commit under lock**: reacquire the lock, verify generation/version and that state was not changed/cancelled, and only then write the result.

```mermaid
flowchart TD
    A[Receive request] --> B[Acquire lock]
    B --> C[Check state and create snapshot]
    C --> D[Mark IN_PROGRESS, increment generation]
    D --> E[Release lock]
    E --> F[Call network / perform I/O with timeout]
    F --> G[Reacquire lock]
    G --> H{Generation and state still match?}
    H -->|Yes| I[Commit result or failure]
    H -->|No| J[Discard stale result]
    I --> K[Release lock]
    J --> K
```

### 3.1. Java Example with ReentrantLock and Generation

The following example simulates a job fetching data from a remote service. `generation` identifies which execution attempt a result belongs to; if the job is cancelled or a new attempt starts, late results will not be committed.

```java
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;

final class JobCoordinator {
    enum State { READY, IN_PROGRESS, COMPLETED, FAILED, CANCELLED }

    static final class Job {
        final String input;
        State state = State.READY;
        long generation;
        String result;
        String failureCode;

        Job(String input) {
            this.input = input;
        }
    }

    static final class Snapshot {
        final String input;
        final long generation;

        Snapshot(String input, long generation) {
            this.input = input;
            this.generation = generation;
        }
    }

    interface RemoteClient {
        String fetch(String input, Duration timeout) throws Exception;
    }

    private final ReentrantLock lock = new ReentrantLock();
    private final Map<String, Job> jobs = new HashMap<>();
    private final AtomicLong generationSequence = new AtomicLong();
    private final RemoteClient remoteClient;

    JobCoordinator(RemoteClient remoteClient) {
        this.remoteClient = remoteClient;
    }

    void add(String id, String input) {
        lock.lock();
        try {
            jobs.put(id, new Job(input));
        } finally {
            lock.unlock();
        }
    }

    void refresh(String id) {
        Snapshot snapshot;

        // Phase 1: read and update state inside a short critical section.
        lock.lock();
        try {
            Job job = jobs.get(id);
            if (job == null || job.state == State.IN_PROGRESS
                    || job.state == State.CANCELLED) {
                return;
            }

            long generation = generationSequence.incrementAndGet();
            job.generation = generation;
            job.state = State.IN_PROGRESS;
            job.failureCode = null;
            snapshot = new Snapshot(job.input, generation);
        } finally {
            lock.unlock();
        }

        // Phase 2: I/O outside lock. Client must enforce real timeouts.
        String response;
        try {
            response = remoteClient.fetch(
                    snapshot.input, Duration.ofSeconds(2));
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            commitFailure(id, snapshot.generation, "INTERRUPTED");
            return;
        } catch (Exception failure) {
            commitFailure(id, snapshot.generation, "REMOTE_IO");
            return;
        }

        // Phase 3: commit only if the result still belongs to the current run.
        lock.lock();
        try {
            Job job = jobs.get(id);
            if (job == null || job.generation != snapshot.generation
                    || job.state != State.IN_PROGRESS) {
                return; // Result arrived late or job was modified/cancelled.
            }

            job.result = response;
            job.state = State.COMPLETED;
        } finally {
            lock.unlock();
        }
    }

    private void commitFailure(String id, long generation, String code) {
        lock.lock();
        try {
            Job job = jobs.get(id);
            if (job != null && job.generation == generation
                    && job.state == State.IN_PROGRESS) {
                job.failureCode = code;
                job.state = State.FAILED;
            }
        } finally {
            lock.unlock();
        }
    }

    void cancel(String id) {
        lock.lock();
        try {
            Job job = jobs.get(id);
            if (job != null && job.state == State.IN_PROGRESS) {
                job.generation = generationSequence.incrementAndGet();
                // Invalidate any results from the old run.
                job.state = State.CANCELLED;
            }
        } finally {
            lock.unlock();
        }
    }
}
```

This example focuses on state synchronization; `RemoteClient` needs proper connect/read timeouts and an I/O cancellation mechanism if supported by the API. `generation` prevents stale responses from overwriting newer state, but it does not automatically stop an in-flight request. If you need to stop the remote call, store a cancellation handle/future keyed by generation and request cancellation outside the lock.

### 3.2. Why Is Generation/Version Needed?

Once the lock is released, another thread can:

- Cancel the job.
- Change the input or configuration.
- Start a new refresh attempt.
- Remove the job from the registry.
- Transition the state to failed or completed via another path.

If the first thread returns and writes its result without checking, it can overwrite new state with stale data. Version/generation is a form of optimistic validation: commit only if the data is still at the version that the operation read.

You can use `AtomicLong`, a database revision, a resource ETag/version, or a dedicated attempt token. The key is that the version must be checked atomically together with the commit operation under the synchronization mechanism protecting the state.

## 4. Using Immutable Snapshots When Leaving a Critical Section

After releasing the lock, the thread performing I/O is no longer protected by the initial lock. Therefore, do not pass a shared mutable object out and read/write it while other threads could modify it.

Good practices:

- Copy necessary fields into an immutable snapshot.
- Use `record` or classes with only `final` fields if the JDK version supports it.
- For collections, create defensive copies or use immutable structures.
- Do not hold references to mutable entities being updated by other threads.
- When committing, check revision/state before applying results.

Example with records (available since JDK 16):

```java
record PaymentRequest(String paymentId, long amount, String currency) {}

PaymentRequest snapshot;
lock.lock();
try {
    Payment payment = payments.get(paymentId);
    snapshot = new PaymentRequest(
            payment.id(), payment.amount(), payment.currency());
} finally {
    lock.unlock();
}

// Use snapshot outside the lock.
GatewayResult result = gateway.authorize(snapshot);
```

If a snapshot contains mutable arrays or collections, `final` only fixes the reference and does not make the contents immutable. Deep-copy any data that can be concurrently mutated.

## 5. Do Not Hold Locks While Waiting on Connections or Slow Transactions

### 5.1. Connection pool acquisition is also a wait

A call to `dataSource.getConnection()` may wait for the pool to provide a connection. If called inside a critical section, the thread holds the lock for the entire wait duration. After acquiring a connection, the query can also be slow due to database locks, large scans, or network issues.

Recommended pattern:

1. Under lock, confirm state and create a query snapshot.
2. Release lock.
3. Acquire a connection with an acquisition timeout and run a short transaction.
4. Close/return the connection.
5. Reacquire lock to commit state if the version is still valid.

Do not hold an application lock while waiting on a pool. Also do not hold a connection longer than necessary while performing computation or calling another service.

### 5.2. Avoid holding database transactions across remote calls

A transaction can hold row locks or database resources until commit/rollback. If you open a transaction, update a row, and then call an HTTP service before committing, database locks may be held for the duration of the remote call. This increases database contention and can cause deadlocks across systems.

When business logic needs to coordinate a database and a remote service, consider:

- Committing a short intermediate state like `PENDING` before calling the remote service.
- Using an outbox to write events to be sent in the same transaction as the data change.
- Using saga/compensation when a multi-step workflow cannot share a single atomic transaction.
- After the remote response, opening a new transaction to validate the version and commit the final state.
- Using an idempotency key to handle retries and late responses.

You cannot create a single ACID transaction spanning a database and a typical HTTP call. Design a state machine and recovery mechanism instead of holding locks/transactions open across network time.

## 6. Lock Timeouts, Interrupts, and Wait Durations

### 6.1. Using `tryLock` for skippable critical sections

`ReentrantLock.tryLock(timeout, unit)` allows waiting for a lock up to a bounded duration and can be interrupted:

```java
if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    throw new BusyException("State is currently being updated");
}
try {
    updateSmallSharedState();
} finally {
    lock.unlock();
}
```

This snippet holds the lock only for a small update. If the lock cannot be acquired, the caller can return a busy error, retry with backoff, or reschedule. Do not acquire a lock with a timeout and still make remote service calls inside it.

Zero-argument `tryLock()` returns immediately if the lock cannot be acquired. The timed overload throws `InterruptedException`, so callers must handle or declare the exception and preserve interrupt semantics.

### 6.2. Total deadline and per-dependency timeouts

A request may go through multiple steps: acquiring a lock, acquiring a connection, querying, calling HTTP, and committing. If each step has an independent timeout that is too large, total time can exceed the request deadline.

Propagate a total deadline and compute remaining time before each wait operation. Use `System.nanoTime()` to measure relative deadlines within a process; do not use `currentTimeMillis()` for elapsed time because wall-clock time can change.

Example:

```java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}

if (!lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("Could not acquire state lock in time");
}
try {
    updateSmallSharedState();
} finally {
    lock.unlock();
}
```

In real systems, compute deadlines in a way that avoids overflow and pass the remaining time to connection acquisition, HTTP requests, and subsequent steps.

## 7. Callbacks, Futures, and Asynchronous I/O

### 7.1. Do not invoke external callbacks while holding a lock

Callbacks can call back into the current component, acquire other locks, perform I/O, or run uncontrolled code. Invoking a callback inside a critical section can create lock inversion, reentrant side effects, or extended lock hold times.

The safe pattern is to copy the listener list under the lock, release the lock, and then invoke each listener:

```java
List<Listener> snapshot;
Event event;

lock.lock();
try {
    event = createEventFromState();
    snapshot = List.copyOf(listeners);
} finally {
    lock.unlock();
}

for (Listener listener : snapshot) {
    listener.onEvent(event);
}
```

If a listener can be unregistered after the snapshot is taken, define the semantics: whether an already-snapshotted listener should still receive the in-flight event. If not, a token/registration state or an appropriate event serialization mechanism is needed. Do not hold a lock just to force callbacks to run synchronously.

### 7.2. CompletableFuture: complete futures outside locks

`CompletableFuture` continuations can run immediately on the thread completing the future if using `thenApply`/`thenAccept` without specifying an executor. Therefore, do not call `complete()` inside a critical section if a continuation might run external code or block.

Pattern:

1. Update state and retrieve the pending future/callback list under the lock.
2. Release the lock.
3. Call `complete()` or dispatch callbacks outside the lock.

```java
CompletableFuture<Result> waiter;
Result result;

lock.lock();
try {
    result = computeSmallResultFromState();
    waiter = pendingWaiter;
    pendingWaiter = null;
} finally {
    lock.unlock();
}

if (waiter != null) {
    waiter.complete(result); // Continuation may run inline; currently no lock is held.
}
```

If the continuation performs heavy CPU work or blocking I/O, use an appropriate executor to dispatch it. Do not assume `thenApplyAsync()` solves everything: the continuation's executor still needs bounded capacity, timeouts, and a rejection policy.

## 8. Avoiding Deadlocks and Lock-Order Inversion

Holding a lock during I/O not only increases wait time; it also introduces deadlock potential if a remote callback or other code needs a lock currently held by the thread.

Example:

- Thread A holds `orderLock` and calls service B.
- Service B calls back into the application and needs `customerLock`.
- Thread C holds `customerLock`, calls service A, and needs `orderLock`.
- The two threads wait on each other, forming a deadlock cycle.

Principles:

- Do not call external code while holding a lock whenever avoidable.
- If multiple locks must be acquired, define a global order and follow it everywhere.
- Keep critical sections short and non-blocking.
- Use timed/interruptible lock acquisition when semantics allow.
- Partition state into smaller aggregates or shards to reduce shared locks.
- Use immutable snapshots and versioned commits to reduce the need for long-held locks.

Timeouts are not a design fix for deadlocks; they only help some flows escape indefinite waits. Dependency cycles must be eliminated or lock scope bounded.

## 9. When Is Holding a Lock Across Multiple Steps Necessary?

Some invariants genuinely require an atomic sequence of updates. However, network/I/O calls generally cannot become an atomic part of an in-process lock. Instead, use a state machine:

| State | Meaning | Transition |
|---|---|---|
| `READY` | Ready to start | `IN_PROGRESS` when claimed |
| `IN_PROGRESS` | An attempt is executing I/O | `COMPLETED`, `FAILED`, `CANCELLED` |
| `COMPLETED` | Result committed | Terminal state or next step |
| `FAILED` | Attempt failed | `RETRY_WAIT` or terminal |
| `RETRY_WAIT` | Waiting for retry/backoff | `IN_PROGRESS` with new generation |
| `CANCELLED` | Reject results from old attempt | Terminal state |

Each transition is protected by a lock or atomic compare-and-set. I/O runs outside the lock. When the result returns, check the attempt ID/generation and deadline before committing.

For work that must survive process crashes, the state machine must be persisted in a database/message broker; JVM locks only protect threads within a single process and do not replace distributed coordination.

## 10. Observing Lock Hold Time and I/O Wait

Do not only count lock acquisitions. You need to know how long locks are held and what threads are doing during that time.

| Metric/signal | Meaning |
|---|---|
| Lock wait time | Time a thread waits to acquire a lock |
| Lock hold time | Time from lock acquisition to unlock |
| Critical section duration | Actual execution time of protected code |
| I/O duration | Duration of HTTP/DB/file/socket operation |
| Queue wait | Time task waits for a worker or dependency |
| Blocked/parked threads | Threads waiting on monitors, locks, or synchronizers |
| Timeout/retry/cancel | Count of operations not completing within deadline |
| In-progress age | Age of state waiting on remote response |

### 10.1. Thread dumps

Thread dumps can reveal `BLOCKED` threads waiting on intrinsic monitors and the monitor owner; many threads waiting on one monitor signals lock contention. With `ReentrantLock`, threads typically appear in `WAITING`/`PARKED` state while waiting on a synchronizer, so read stack traces and synchronizer owners rather than filtering only for `BLOCKED`.

Take multiple snapshots spaced over an interval to determine whether threads are stuck for a long time or waiting transiently. If an owner's stack trace is inside an HTTP client, JDBC, socket read, or file I/O while holding a lock, that is a clear sign to narrow the critical section.

### 10.2. JFR and profilers

Java Flight Recorder can emit events such as Java Monitor Enter, Thread Park, socket read/write, file read/write, execution samples, and some JDBC events depending on the JDK/instrumentation. Correlate lock wait timings with I/O events to see whether locks are held while downstream is slow.

Not every library or native I/O call is fully captured by JFR. Client tracing, JDBC pool metrics, or library-specific profilers may be needed.

### 10.3. Alerting on lock hold duration

Record lock wait/hold time histograms by lock type or operation. Avoid logging every high-frequency acquire because logging itself can create contention. Use histograms, sampling, and alert thresholds. `ReentrantLock.getQueueLength()` is only an observation estimate; do not use it as an admission or synchronization mechanism.

## 11. Testing After Removing I/O from Locks

A fix must do more than pass the happy path. Verify that state remains correct under races between remote responses and cancel/retry.

Scenarios to cover:

1. Fast and successful remote call.
2. Slow remote call near the timeout boundary.
3. Remote call times out or throws an exception.
4. Job is cancelled while I/O is in progress.
5. A new attempt starts before the old response returns.
6. Two concurrent requests both try to refresh the same job.
7. Callback/reentrant code attempts to access the same state.
8. Shutdown while tasks are waiting on I/O.
9. Connection pool exhausted or downstream returns 5xx errors.
10. Load increase to measure lock wait/hold, p95/p99, and throughput.

After fixing, lock hold time should be close to the state-update duration and no longer include network/I/O time. Also verify no stale result overwrites newer state, no permit/resource lease is released early, and cancelled tasks do not commit.

## 12. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling HTTP inside `synchronized` | All threads needing monitor wait for remote call | Snapshot/state transition, unlock, I/O, validate, and commit |
| Waiting for connection while holding lock | Lock held even before worker starts query | Acquire connection outside lock with timeout |
| Holding DB transaction across HTTP call | Long-held row locks/transactions, higher DB contention | Short transactions, outbox/saga/state machine |
| Releasing lock and committing without version check | Stale response overwrites newer state | Generation/revision and state validation |
| Passing mutable object outside lock | Data race or inconsistent snapshot | Immutable snapshot/defensive copy |
| Invoking callback inside critical section | Reentrancy, lock inversion, increased hold time | Snapshot listeners and invoke outside lock |
| `CompletableFuture.complete()` inside lock | Continuation may run inline and block | Capture future under lock, complete after unlock |
| Using `Thread.sleep()` to wait inside lock | Sleep does not release lock | Wait outside lock or use Condition properly |
| Only adding lock timeout | Requests fail faster, but design still holds lock across I/O | Narrow critical section and set dependency timeouts |
| Cancelling and immediately releasing resource | Task may still be using the resource | Release only after task/I/O ends safely |
| Using JVM locks for multi-instance work | Does not protect state across processes | DB constraints, optimistic versioning, distributed coordination with fencing |

## 13. Critical Section Review Checklist

Before merging changes containing locks, verify:

1. Which specific invariant or shared data does the lock protect?
2. Are there network, database, file, socket, or blocking calls inside?
3. Does it wait on futures, semaphores, latches, sleep, or callbacks while holding the lock?
4. Can an immutable snapshot be created and the lock released before I/O?
5. Upon returning, are version/generation/state checked before committing?
6. Are late responses after cancel/retry handled?
7. Are timeouts propagated through dependencies and bound by total deadline?
8. Are connections, buffers, permits, and locks released on every error path?
9. Is external code called or are futures completed inside the critical section?
10. Is lock ordering consistent and lock inversion avoided?
11. Were lock wait/hold time, I/O duration, and p95/p99 measured before and after?
12. Were races tested across success, timeout, cancellation, retry, and shutdown?

## Conclusion

Holding a lock while making network calls or performing slow I/O makes the critical section depend on external latency. A single slow remote call can hold a monitor/lock for a long time, block many threads, grow queues, and keep connections, buffers, and request contexts occupied longer.

Protect brief state transitions with locks, build immutable snapshots, release locks before I/O, and reacquire to verify generation/version and commit. Set timeouts/deadlines for locks and dependencies, handle cancellation/late responses, avoid invoking callbacks or completing futures inside critical sections, and measure lock hold/wait times alongside I/O durations. This approach reduces contention while preserving state correctness and resource lifecycles.
