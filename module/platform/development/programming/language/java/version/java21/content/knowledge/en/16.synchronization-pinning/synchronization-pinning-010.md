# Checking Deadlock, Starvation, and External Resource Contention

## 1. Distinguishing the Three Issues

When an application slows down, hangs, or stops processing new requests, the root cause does not necessarily lie in `synchronized`, `Lock`, or the JVM scheduler. A request may be waiting for a database connection, a slot in an HTTP connection pool, a distributed lock, a queue, or an external service limit. Distinguish these three problem categories before investigating.

| Phenomenon | Nature | Common Symptoms |
|---|---|---|
| **Deadlock** | Two or more actors wait on resources held by other actors, forming a cycle that cannot make progress on its own | A group of threads/tasks wait on one another; no actor in the cycle can release its resource |
| **Starvation** | An actor repeatedly fails to obtain needed resources or execution time while other actors continue making progress | Some requests wait very long, starved of permits/locks/CPU; the system still shows activity |
| **Resource contention** | Multiple actors compete for the same finite-capacity resource | Queues grow, wait times and latency rise, throughput hits a ceiling; the system can still finish work |

All three phenomena can appear simultaneously. For example, a saturated connection pool causes contention; if tasks hold an application lock while waiting for a connection and other tasks hold connections while waiting for that application lock, contention can escalate into deadlock.

Do not conclude deadlock solely because a thread is in `WAITING` or `BLOCKED` state. Waiting is normal behavior in concurrent systems. Identify what the thread is waiting for, who holds the resource, and whether a dependency cycle exists.

## 2. Deadlock Inside the JVM: Cycles Between Locks

Classic deadlocks typically occur when threads acquire multiple locks in different orders. Each thread holds one lock and waits for the other.

```java
private static final Object accountLock = new Object();
private static final Object ledgerLock = new Object();

// Thread A calls this method.
static void updateAccount() {
    synchronized (accountLock) {
        synchronized (ledgerLock) {
            updateAccountAndLedger();
        }
    }
}

// Thread B calls this method.
static void reconcileLedger() {
    synchronized (ledgerLock) {
        synchronized (accountLock) {
            reconcileLedgerAndAccount();
        }
    }
}
```

If Thread A acquires `accountLock` first and Thread B acquires `ledgerLock` first, A waits for `ledgerLock` while B waits for `accountLock`. Neither can reach the code that releases its lock.

Deadlocks can also involve `ReentrantLock`, `ReentrantReadWriteLock`, or synchronizers implementing `java.util.concurrent.locks.OwnableSynchronizer`. When investigating, do not only search for the `synchronized` keyword; inspect stack traces, awaited locks, and held locks.

### 2.1. Preventing Lock-Ordering Deadlocks

An effective rule is enforcing a **global lock acquisition order**. If every code path acquires `accountLock` before `ledgerLock`, no reverse path can form a cycle between these two locks.

Other measures:

- Avoid acquiring multiple locks at once if redesigning to need only one lock is possible.
- If using `ReentrantLock`, consider timed `tryLock` to avoid waiting indefinitely; on failure, release any acquired locks and handle retry or error reporting per policy.
- Do not call network services, databases, or uncontrolled callbacks while holding an application lock.
- Keep critical sections short and avoid calling external code while holding locks.
- With multiple resources, document acquire/release ordering clearly in designs and code reviews.

Timeouts can help a task escape infinite waiting, but do not by themselves fix a deadlock-prone design. Immediate, continuous retries can create further contention. Use backoff, retry limits, and consistent state recovery.

## 3. Detecting Deadlocks with `ThreadMXBean`

`java.lang.management.ThreadMXBean` provides an API to find deadlocks among **platform threads** in the JVM. `findDeadlockedThreads()` detects cycles involving object monitors and ownable synchronizers. If none are found, the method returns `null`.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

static void reportPlatformThreadDeadlocks() {
    ThreadMXBean bean = ManagementFactory.getThreadMXBean();
    long[] threadIds = bean.findDeadlockedThreads();

    if (threadIds == null) {
        System.out.println("No platform-thread deadlock detected");
        return;
    }

    ThreadInfo[] infos = bean.getThreadInfo(threadIds, true, true);
    for (ThreadInfo info : infos) {
        if (info != null) {
            System.err.println(info);
        }
    }
}
```

`getThreadInfo(ids, true, true)` requests information about held monitors and synchronizers. This is useful for periodically detecting or logging deadlocks in long-running services.

**Important limitation:** `ThreadMXBean` is a platform-thread management API and does not provide complete visibility into virtual threads in Java 21. Furthermore, it only detects JVM-managed lock cycles; it does not automatically detect deadlocks in databases, connection pools, remote services, distributed locks, or application queues. A `null` result does not prove the overall system is deadlock-free.

## 4. Thread Dumps and Diagnostic Tools in Java 21

Thread dumps show where threads are running, which stack frame they are waiting at, and in some formats can show involved locks. For Java 21 applications using many virtual threads, choose appropriate tools.

### 4.1. Platform Threads and Monitors/Synchronizers

Traditional thread dumps can be captured with `jcmd`:

```bash
jcmd <pid> Thread.print
```

This dump is useful for finding platform threads in `BLOCKED`, `WAITING`, or `TIMED_WAITING` states, inspecting stack traces, and viewing monitor/synchronizer relationships. Taking multiple dumps a few seconds apart helps distinguish a normal brief wait from a prolonged stall.

### 4.2. Virtual Threads

In JDK 21, `Thread.dump_to_file` is provided to generate thread dumps that can include virtual threads:

```bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

Text format can be used if suitable for your processing tools. This dump helps inspect virtual thread counts, stack traces, and waiting points such as semaphores, sockets, or locks. Do not assume virtual thread dumps contain full monitor ownership details like every traditional dump format; combine with JFR and metrics of the awaited resources.

Thread dumps can become very large when applications create tens of thousands of virtual threads. Store them with timestamps, PIDs, JDK version, and load conditions for correlation. Do not share dumps containing thread names, paths, or internal information outside the necessary scope.

### 4.3. Java Flight Recorder (JFR)

JFR observes runtime events over a time window, suitable for identifying threads frequently waiting on monitors, parks, sockets, or file I/O. You can record a time-bounded profile:

```bash
jcmd <pid> JFR.start name=concurrency settings=profile duration=2m filename=concurrency.jfr
jfr summary concurrency.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark,jdk.SocketRead,jdk.SocketWrite,jdk.FileRead,jdk.FileWrite,jdk.VirtualThreadPinned concurrency.jfr
```

Key events to inspect include:

- `jdk.JavaMonitorEnter`: duration and context of waiting to enter an intrinsic monitor.
- `jdk.ThreadPark`: parked threads, typically related to locks or synchronizers.
- `jdk.SocketRead` and `jdk.SocketWrite`: time spent performing socket I/O in instrumented APIs.
- `jdk.FileRead` and `jdk.FileWrite`: recorded file I/O activity.
- `jdk.VirtualThreadPinned`: events where a virtual thread is pinned to a carrier thread on Java 21 runtimes.

JFR shows timestamps and stacks related to recorded events; it does not inherently know the business meaning of every wait. For example, a socket event does not directly reveal which service quota a request awaits, and waiting for a connection in a JDBC pool may only appear as a stack inside the pool library. Combine with application tracing and metrics.

## 5. Deadlocks Can Exist Outside the JVM

Not every waiting cycle is created by Java locks. Applications can deadlock across many types of resources:

- **Database transactions**: transaction A holds row lock X and waits for row lock Y; transaction B holds Y and waits for X.
- **Connection pools**: a task holds an application lock and waits for a connection; another task holds a connection yet needs the application lock before finishing and returning the connection.
- **Distributed locks**: service A holds a lock in an external system and waits for service B; service B waits for a resource or lock held by A.
- **Queues and workers**: all workers wait for results of new tasks placed into the very queue they are responsible for processing.
- **Files or devices**: one process holds a file lock or device resource while waiting on another process waiting for the reverse resource.

Example cycle between an application lock and a connection pool:

1. Task A acquires `orderLock`, then waits for a connection from the pool.
2. Task B has acquired a connection, then needs `orderLock` to update state.
3. A cannot acquire a connection because B holds it; B cannot proceed and return the connection because it waits on the lock held by A.

Thread dumps may show A in a stack acquiring a connection and B in a stack waiting on a monitor. To confirm the cycle, inspect how many connections are active/idle in the pool, who holds connections, and the corresponding transactions/queries.

For database deadlocks, inspect the deadlock report or lock wait graph from the database itself. Databases typically have transaction cycle detection and pick a victim transaction; the JVM cannot replace that observability.

For distributed locks, inspect owners, lease/expiry, fencing tokens, and logs across involved services. A client timeout does not prove the lock was released on the remote system.

## 6. Starvation: A Task Is Not Served

Starvation occurs when a thread or task repeatedly fails to obtain a needed resource or sufficient runtime to complete, while other tasks keep making progress.

Common causes:

- Unfair locks or semaphores causing certain tasks to be repeatedly bypassed.
- A thread holding a lock too long or continuously dominating a critical section.
- Fixed-worker thread pools where all workers block waiting on subtasks submitted to the same pool.
- Low-priority tasks continuously starved of CPU by high-priority tasks.
- One group of requests continually exhausting connections or permits, forcing another group to wait.
- Retries without backoff causing some tasks to repeatedly collide and be pushed back.

Starvation differs from deadlock in that the system can still make progress. You may see request A waiting very long while requests B, C, and D keep completing. If all actors in a cycle are unable to make progress, suspect deadlock.

### 6.1. Starvation in Thread Pools

A common bug with fixed-worker executors is a worker running a parent task blocking to wait for a child task submitted to the same executor. If all workers do this, no free workers remain to execute the child tasks.

```java
// Illustrates a dangerous situation in a fixed-size executor.
Future<Integer> parent = executor.submit(() -> {
    Future<Integer> child = executor.submit(this::calculate);
    return child.get(); // Parent worker holds a slot while waiting for a worker to run child
});
```

If the pool has one worker and that worker waits on `child.get()`, the child task will never run. This is thread-starvation deadlock caused by how tasks and executors are structured.

Mitigation approaches:

- Avoid blocking workers to wait on subtasks submitted to the same pool.
- Use asynchronous composition such as `CompletableFuture.thenCompose` instead of nested `get()`.
- Separate executors by work type when justified and manage lifecycles properly.
- Do not blindly increase pool size; doing so may simply shift the bottleneck to the database or external services.

With virtual threads, there is no small fixed pool of virtual thread workers to reuse. Nevertheless, tasks can still starve due to semaphores, connection pools, locks, quotas, or downstream services. Virtual threads do not eliminate those limits.

### 6.2. Fairness Does Not Solve Every Starvation Case

`ReentrantLock(true)` and `Semaphore(permits, true)` can apply fairness policies for threads waiting on the respective synchronizer. Fairness helps reduce newer threads continually barging ahead of older threads, though it can reduce throughput and does not guarantee completion order.

Java lock fairness also does not govern JDBC pool connection allocation order, database processing order, remote API quotas, or OS scheduling. Each layer has its own policy; inspect the exact resource causing the wait.

## 7. External Resource Contention Beyond Threads

An application can have many running virtual threads yet still have low throughput because all of them wait on an external resource. Common resource categories include:

| Resource | Metrics to Observe | Contention Symptoms |
|---|---|---|
| Database connection pool | Active, idle, pending borrowers, acquisition latency, timeouts | Pool consistently runs out of connections; connection wait time rises |
| Database engine | Query latency, lock waits, deadlocks, active transactions, slow queries | Connections are acquired, yet queries are slow or wait on row/table locks |
| HTTP client connection pool | Leased/available/pending connections, connect/read latency | Tasks wait for connections or upstream responses |
| Remote service/API quota | Request rate, 429/503, latency, retry count, timeouts | Throttling occurs, retries rise, response time increases |
| File system/storage | I/O latency, queue depth, throughput, lock waits | Many tasks wait on read/write or file locks |
| CPU and GC | CPU utilization, run queue, allocation rate, pause time | Ready tasks lack CPU or are impacted by GC |
| Application queue | Queue depth, oldest task age, enqueue/dequeue rate | Queued work grows faster than processing rate |

Thread dumps can show where threads wait, but do not provide full visibility into capacity, queue depth, or internal causes inside external systems. Pair stack traces with metrics at the exact resource layer.

### 7.1. Saturated Database Connection Pool

When active connections hit the limit and waiting borrowers grow, new requests may spend most of their time acquiring connections. If connections are held long due to lengthy transactions, slow queries, or code making network calls while holding a connection, the pool quickly saturates.

Checks:

- Separate connection acquisition wait time from query execution time.
- Active/idle/pending connection counts and acquisition timeout counts.
- Long-open transactions, slow queries, row locks, and deadlocks in the database.
- Whether code paths hold connections while calling other APIs or waiting for user input.

Solutions usually include shortening transactions, closing connections/result sets promptly, optimizing queries/indexes, avoiding holding connections during non-database work, and sizing pools to actual database capacity.

### 7.2. Congested Remote APIs or HTTP Connection Pools

An external service may be slow, limit connections, or return `429 Too Many Requests`. If the application retries immediately, new request volume rises and worsens contention.

Separate connection wait time, DNS/connect, TLS handshake, response time, and internal processing time. Apply appropriate timeouts, retries with exponential backoff and jitter, concurrency limits via semaphores/bulkheads, and honor `Retry-After` if provided upstream.

### 7.3. Distributed Locks and Shared Resources

For distributed locks, track lock hold times, wait times, owners, lease expiry, and failed acquisitions. An expired lease does not automatically ensure a stale client stopped writing data. Systems may need fencing tokens or versions to reject late operations from an old owner.

For file locks, object storage, or device resources, observe both the operating system and the service providing the resource. JVM thread dumps typically only show the thread inside a library call; they do not replace diagnostic tools on the external system.

## 8. Role of Virtual Threads and Pinning in Investigations

Virtual threads allow handling many I/O-waiting tasks with fewer platform threads. However, they do not increase database connections, HTTP connections, API quotas, or storage throughput.

In Java 21, a virtual thread can be **pinned** to its carrier thread when performing a blocking operation in certain regions such as `synchronized` or native/foreign methods. If many virtual threads are pinned while waiting, carrier threads are held and scheduler progress can be impacted.

When suspecting pinning:

- Inspect `jdk.VirtualThreadPinned` events in JFR.
- Check stack traces to determine whether the blocking call lies inside a `synchronized` region or native/foreign call.
- Avoid holding intrinsic monitors while making blocking I/O calls; shorten `synchronized` regions and move I/O outside locks when data-safe.
- Evaluate native libraries/drivers in use and upgrade versions if fixes exist.

Do not confuse pinning with external resource contention. Pinning describes a virtual thread holding a carrier thread; contention describes multiple tasks competing for the same resource. A request can simultaneously be pinned and wait on a database, but the two issues require different evidence and remedies.

## 9. Systematic Investigation Workflow

When latency rises or requests hang, follow this workflow:

1. **Determine scope and timing**: does the issue affect the whole system or a specific endpoint, tenant, node, or request group? Record timestamps, JDK version, load, and recent deployment changes.
2. **Measure progress**: throughput, in-flight requests, queue depth, oldest task age, p50/p95/p99 latency, timeouts, and error rates.
3. **Collect multiple thread dumps**: capture several snapshots spaced closely apart; compare the same thread's stacks and counts of threads at the same wait points. For Java 21, use dumps suitable for platform and virtual threads.
4. **Search for JVM lock cycles**: use `ThreadMXBean` for platform threads; inspect monitor/synchronizer ownership in dumps and verify lock acquisition ordering.
5. **Correlate external resources**: inspect database lock graphs, pool metrics, HTTP pending connections, rate-limit responses, distributed locks, and queue metrics.
6. **Map dependency chains**: determine which task holds which resource, which resource it awaits, and who can release it. If a cycle forms, treat as deadlock; if no cycle exists yet some tasks wait excessively long, investigate starvation or contention.
7. **Measure stage-by-stage timings**: queue wait, acquire wait, resource usage duration, and post-release processing time. Distributed tracing should have spans or metrics for each major stage.
8. **Test a targeted change**: reduce lock/connection hold times, fix acquisition order, add timeouts, backpressure, or tune concurrency limits to measured capacity.
9. **Verify under load**: confirm throughput, latency, and queues improve; ensure the bottleneck was not merely shifted to another resource.

Do not look only at low CPU and conclude the JVM is hung. Low CPU alongside growing queues often suggests tasks waiting on I/O, locks, or permits. Conversely, high CPU can indicate heavy computation, retry loops, or contention spinning; combine profilers/JFR and metrics.

## 10. Typically Effective Remedies

| Root Cause | Approach |
|---|---|
| Inconsistent lock order | Standardize acquisition ordering; reduce nested locks |
| Holding locks during I/O | Move I/O outside critical sections; keep locks brief |
| Long-held transactions/connections | Narrow transactions; close resources promptly; optimize queries |
| Connection pool too small or database overloaded | Measure database capacity before enlarging the pool; bound load and optimize queries |
| Remote service throttling | Reduce concurrency, respect quotas, apply timeouts, and retry with backoff/jitter |
| Worker pool starvation | Avoid blocking on child tasks in the same pool; use composition or separate executors sensibly |
| Fairness-related starvation | Evaluate fair locks/semaphores and permit hold times; do not assume fairness solves every layer |
| Unbounded queue growth | Bounded queues, backpressure, admission control, and rejection policies |
| Virtual thread pinning in Java 21 | Look for `jdk.VirtualThreadPinned`; avoid blocking I/O inside `synchronized`/native regions when possible |

Increasing thread counts or pool sizes is not a default remedy. If the database or upstream is already at capacity, adding threads only increases queued tasks, memory usage, and retry pressure.

## 11. Diagnostic Checklist

Before concluding on a root cause, verify:

1. Is there an explicit lock cycle, or merely a group of threads waiting normally?
2. Are threads waiting on monitors, ownable synchronizers, semaphores, connection pools, queues, or remote responses?
3. Is any thread/task holding a resource for an abnormally long time?
4. Are some tasks starving while other tasks continue completing?
5. At which layer are queue depth and wait times rising?
6. Does the database have lock waits, deadlocks, long transactions, or connection pool exhaustion?
7. Do HTTP clients/upstreams show pending connections, timeouts, 429/503 responses, or retry storms?
8. Is there a dependency cycle spanning application locks, connections, queues, or distributed locks?
9. Are virtual threads getting pinned in Java 21?
10. Does the proposed change address the true bottleneck and get verified under load?

## 12. Official References

- [Java SE 21 API — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html): finding deadlocks among platform threads and retrieving monitor/synchronizer info.
- [Java SE 21 API — `ThreadInfo`](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadInfo.html): thread state info, awaited locks, and held locks.
- [Java SE 21 API — `ReentrantLock`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): lock fairness, `tryLock`, and interruptible operations.
- [Java SE 21 API — `Semaphore`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): permits, fairness, and resource waiting modes.
- [Java SE 21 `jcmd` documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): thread dump and JFR commands for running processes.
- [Java Flight Recorder runtime guide](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-runtime-guide.html): recording and analyzing runtime events.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual thread model and pinning notes in Java 21.

Deadlock, starvation, and resource contention can all slow or stall a system, but they require different diagnostic methods. Look for hold/wait cycles to confirm deadlock, track per-task progress to detect starvation, and measure queue/acquire/service times per resource to locate contention. On Java 21, combine virtual-thread-capable thread dumps, `ThreadMXBean`, JFR, and metrics from databases, connection pools, HTTP clients, and external services to pinpoint the true bottleneck.
