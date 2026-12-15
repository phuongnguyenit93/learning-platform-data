# Analyzing Pinning, Lock Contention, and Connection Pool Saturation

Pinning, lock contention, and connection pool saturation can all slow down requests, yet they describe three distinct bottlenecks. **Pinning** holds a carrier thread when a virtual thread cannot unmount during blocking. **Lock contention** happens when multiple threads wait for the same lock or guarded data region. **Connection pool saturation** happens when no free connections remain and requests must wait for a connection to be returned or created.

All three phenomena can appear at the same time. For instance, a request holds a database connection while waiting on a monitor; other requests wait on both the monitor and the connection pool. Fixing this properly requires combining data from JFR, thread dumps, connection pool metrics, and query durations instead of merely adding more threads or increasing pool size.

## 1. Distinguishing the Three Bottlenecks

| Phenomenon | Resource contended for or held | Primary symptom | Tools to inspect |
|---|---|---|---|
| Virtual thread pinning | Carrier platform thread | `jdk.VirtualThreadPinned` event, carrier held while virtual thread blocks | JFR, thread dumps, stack traces |
| Lock contention | Monitor or explicit lock | Many threads waiting on the same lock; lock wait time climbs | JFR `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark` |
| Connection pool saturation | Connections in the pool | Active reaches max, idle drops to 0, pending/waiters and acquisition time climb | Pool metrics/JMX, JDBC metrics, JFR, database monitoring |

A virtual thread waiting to acquire a connection from a pool can usually park and unmount from its carrier. Thus, a saturated pool does not automatically mean virtual threads are pinned. Conversely, if code holds a monitor or is inside a native call while waiting, the carrier may be held via pinning on JDK 21.

## 2. What Is Virtual Thread Pinning?

A virtual thread executes on a platform thread called a carrier. When the virtual thread enters a blocking operation where the runtime supports unmounting, it pauses and returns the carrier to the scheduler. The carrier can then execute another virtual thread.

A virtual thread is **pinned** when the runtime cannot unmount it from its carrier within certain execution regions. When a blocking operation occurs inside a pinned region, the carrier is held as well until that operation finishes. If many virtual threads remain pinned for long durations or high frequencies, available carriers shrink and throughput can drop even though the application creates many virtual threads.

### Pinning in Java 21

In JDK 21, the major causes of pinning include:

- A virtual thread performing a blocking operation while inside a `synchronized` block or `synchronized` method.
- A virtual thread executing a native method or foreign function.

Example:

```java
final class LegacyGateway {
    private final Object lock = new Object();

    Response callRemote(Request request) throws IOException {
        synchronized (lock) {
            // If this call blocks on JDK 21,
            // the virtual thread can be pinned to its carrier.
            return blockingHttpCall(request);
        }
    }
}
```

The `synchronized` block holds the monitor across the entire network wait. On Java 21, the virtual thread's carrier can be held simultaneously. If many requests enter this region, pinning can exhaust available carriers.

Not every use of `synchronized` causes trouble. Short critical sections operating strictly in memory with low contention typically cause negligible impact. Look for regions that both block and execute frequently or hold locks for long periods.

### Note When Running on Newer JDKs

Starting in JDK 24, JEP 491 changes monitor handling so virtual threads can unmount when blocked inside a `synchronized` block or method. As a result, waiting on a monitor in ordinary Java code no longer inherently causes monitor pinning as in Java 21. However, if a virtual thread still has a native method or foreign function frame on its stack, it can still be pinned; inspect stack traces and the actual JDK rather than concluding solely from the `synchronized` keyword.

This does not eliminate lock contention. A virtual thread on newer JDKs may still wait a long time for a monitor; the difference is that waiting on the monitor does not necessarily hold the carrier, aside from native/foreign frames or specific runtime constraints. When analyzing production, always record the actual runtime version. On Java 21, evaluate monitor pinning; on JDK 24+, continue evaluating contention without attributing every monitor wait to carrier pinning.

## 3. What Is Lock Contention?

Lock contention occurs when multiple threads simultaneously try to enter a region guarded by a lock, yet only one thread can proceed at a time. The remaining threads must wait.

Two common lock categories:

- **Intrinsic monitor:** used by `synchronized` blocks and methods.
- **Explicit locks:** such as `ReentrantLock`, `ReentrantReadWriteLock`, or synchronization primitives built on `LockSupport.park`.

Lock contention can degrade throughput even without pinning. If a critical section guards a slow operation or is invoked very frequently, threads queue behind the lock and wait times grow.

Example of a shared cache with an overly broad critical section:

```java
final class ReportCache {
    private final Object lock = new Object();
    private Report cached;

    Report getReport() {
        synchronized (lock) {
            if (cached == null) {
                cached = loadReportFromDatabase();
            }
            return cached;
        }
    }
}
```

`loadReportFromDatabase()` may wait on I/O while the monitor is held. Other requests cannot retrieve the report until the query finishes. On Java 21, virtual threads waiting in this region also risk carrier pinning.

You can reduce monitor hold time by guarding only state checks/updates and performing I/O outside the lock. Race conditions must be handled properly—do not simply move statements outside the lock if doing so breaks consistency.

## 4. What Is Connection Pool Saturation?

A connection pool bounds the number of physical connections to a database. When a request calls `DataSource.getConnection()`, the pool hands out an idle connection or queues the request if all connections are in use.

A pool shows signs of saturation when:

- Active connections stay pinned at the maximum limit.
- Idle connections are frequently zero.
- Threads waiting for connections rise.
- Connection acquisition times climb and acquisition timeouts begin occurring.
- Request latency rises before SQL statements even start running, because requests wait for connections.

Pool saturation can stem from several causes:

1. Slow queries or an overloaded database keeping connections busy longer.
2. Long-running transactions or holding connections across unnecessary steps.
3. Connections not closed/returned to the pool due to missing `try-with-resources` or lifecycle bugs.
4. Application holding connections while calling HTTP services, processing files, or waiting on users.
5. Pool sized too small for reasonable load or misconfigured.
6. Combined connections across multiple application instances exceeding database capacity.

Increasing `maximumPoolSize` is not a default fix. If the database is already saturated on CPU, I/O, or session limits, adding more connections can worsen the situation.

## 5. Identifying Pool Saturation with Metrics

Key metric names vary across pool libraries, though their meanings are generally similar:

| Metric | Meaning | Signs requiring investigation |
|---|---|---|
| Active connections | Connections currently borrowed by the application | High and lingering near max over time |
| Idle connections | Connections ready to be handed out | Drops to 0 under load |
| Total connections | Total connections currently in the pool | Equals maximum pool size while waiters remain |
| Pending / waiting threads | Callers waiting for a connection | Sustained growth or rising alongside latency |
| Connection acquisition time | Time from requesting to receiving a connection | Rising p95/p99; timeouts appearing |
| Connection usage time | Time the application holds a connection | Unusually high or skewed widely across requests |
| Connection timeout count | Times a connection could not be acquired within timeout | Climbing over time |

For example, HikariCP exposes values via `HikariPoolMXBean` such as `getActiveConnections()`, `getIdleConnections()`, `getTotalConnections()`, and `getThreadsAwaitingConnection()`. Metric names when integrated with Micrometer/Prometheus can vary by version and registry.

Example taking a snapshot with HikariCP's management API:

```java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

static void logPoolState(HikariDataSource dataSource) {
    HikariPoolMXBean pool = dataSource.getHikariPoolMXBean();
    if (pool == null) {
        return; // Pool not initialized or already closed.
    }

    System.out.printf(
            "active=%d idle=%d total=%d waiting=%d%n",
            pool.getActiveConnections(),
            pool.getIdleConnections(),
            pool.getTotalConnections(),
            pool.getThreadsAwaitingConnection());
}
```

This is a HikariCP-specific API, not part of JDBC. The snapshot can change immediately after being read; export metrics continuously over time rather than using a single read to automatically increase pool size.

A single snapshot is insufficient to draw conclusions. Observe time-series metrics alongside request latency, database CPU, query durations, and incoming request rates.

## 6. Using JFR to Separate Pinning and Lock Contention

Java Flight Recorder (JFR) records timestamped events, capturing stack traces and durations of wait operations. Useful events in Java 21 include:

| JFR event | Investigation data provided |
|---|---|
| `jdk.VirtualThreadPinned` | Virtual thread pinned long enough; includes stack trace and pin duration |
| `jdk.JavaMonitorEnter` | Wait time to enter an intrinsic monitor held by another thread |
| `jdk.JavaMonitorWait` | Wait time from `Object.wait()` |
| `jdk.ThreadPark` | Thread park duration; often useful for `ReentrantLock`, semaphores, queues, and pool waits |
| `jdk.SocketRead`, `jdk.SocketWrite` | Network read/write wait times |
| `jdk.ExecutionSample` | Stack samples while threads are running; useful for locating CPU hot paths |

In JDK 21, `jdk.VirtualThreadPinned` is enabled in the default JFR configuration with a 20 ms threshold. Shorter events may not be recorded. Other events can depend on recording settings and thresholds; check the active configuration before concluding there is no contention.

### Starting a Recording

You can start JFR at application launch:

```bash
java -XX:StartFlightRecording=filename=diagnostics.jfr,settings=profile,dumponexit=true -jar application.jar
```

Or instruct a running JVM to record for an interval:

```bash
jcmd <pid> JFR.start name=contention settings=profile duration=60s filename=contention.jfr
```

Inspect events of interest:

```bash
jfr print --events jdk.VirtualThreadPinned,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.SocketRead,jdk.SocketWrite contention.jfr
```

Cross-reference events with stack traces to locate application classes, libraries, or methods holding locks, performing I/O, or waiting on pools. To get an overview and filter by thread/stack/duration, open the recording in JDK Mission Control.

## 7. Reading JFR Events Properly

### VirtualThreadPinned

Look for events with long durations and high repetition. Read stack traces to see whether virtual threads are pinned due to `synchronized`, native methods, or foreign functions on the JDK in use.

A single long yet rare pinning event may not be the main bottleneck. Conversely, many short events repeating at high frequency can also hurt throughput. Inspect total duration, occurrence count, fraction of affected requests, and occupied carriers in the same time window.

### JavaMonitorEnter and JavaMonitorWait

`jdk.JavaMonitorEnter` helps identify threads waiting to enter a monitor. The stack trace typically points to the contention site, though you still need to identify the code holding the monitor and how long it is held. `jdk.JavaMonitorWait` reflects `Object.wait()`; that is condition waiting, not synonymous with waiting to acquire a monitor.

JFR events only record occurrences exceeding thresholds. If no events appear, wait durations may be below threshold, events may be disabled, or the recording may not cover the incident window.

### ThreadPark

`jdk.ThreadPark` is useful when an application uses explicit locks or concurrency primitives. However, not every park is a bug. Threads park normally while waiting on queues, semaphores, or connection pools. Read stack traces and correlate with pool metrics to determine the cause.

## 8. Using Thread Dumps to Locate Waiting Thread Groups

Thread dumps add a point-in-time view. On JDK 21, use the following command to dump both platform threads and virtual threads:

```bash
jcmd <pid> Thread.dump_to_file -format=text /var/tmp/threads.txt
```

Look for repeated stack groups:

- Many virtual threads paused at the same synchronized method or shared-state access point.
- Many threads paused at `LockSupport.park`, `AbstractQueuedSynchronizer`, or `ReentrantLock`.
- Many requests paused at `DataSource.getConnection()`, `HikariPool.getConnection()`, or connection-acquisition code.
- A few threads holding connections while executing queries or waiting on database sockets.

JDK 21 thread dumps are useful for viewing virtual threads and stack traces, yet they do not replace JFR for measuring durations. `Thread.dump_to_file` dumps also do not provide full lock ownership details like traditional dumps. Take multiple dumps spaced apart and combine them with JFR/pool metrics.

## 9. Analyzing Connection Pool Saturation by Layer

When a pool saturates, break request processing time into segments:

```text
Request arrives
    |
    v
Wait to acquire connection from pool
    |
    v
Execute SQL / wait on database
    |
    v
Commit or rollback
    |
    v
Close connection, return to pool
    |
    v
Response completes
```

If connection acquisition wait rises while query execution time stays flat, the pool may lack available connections or connections are being held elsewhere. If query time rises alongside active connections, investigate the database, indexes, database locks, or query load.

If connection usage time is high while database query time is low, the application may be holding connections too long outside SQL—such as making HTTP calls, serializing large payloads, or running calculations inside transactions. Measuring acquisition time, SQL duration, and connection hold time separately distinguishes these cases.

## 10. Example: Holding a Connection While Calling an External Service

The following code holds a connection while waiting on an HTTP service:

```java
try (Connection connection = dataSource.getConnection()) {
    Customer customer = httpClient.fetchCustomer(customerId);
    updateCustomer(connection, customer);
}
```

If the HTTP service is slow, the connection remains borrowed even though the database is idle. Many concurrent requests can exhaust the pool.

If business rules allow, make the external call before borrowing a connection:

```java
Customer customer = httpClient.fetchCustomer(customerId);

try (Connection connection = dataSource.getConnection()) {
    updateCustomer(connection, customer);
}
```

This example shortens connection hold time. If business rules require a consistent transaction spanning multiple systems, design a workflow, outbox/saga, or equivalent mechanism; do not stretch a database transaction just to wait for an HTTP call.

Always close `Connection`, `Statement`, and `ResultSet` with try-with-resources. With a pooled `DataSource`, `Connection.close()` usually returns the logical connection to the pool rather than closing the physical database socket.

## 11. Fixing Pinning in Java 21

When JFR shows substantial pinning and stack traces point to blocking inside `synchronized`, consider:

1. Narrowing critical sections so monitors are not held across I/O or long waits.
2. Moving network, file, or database operations outside the monitor-held region while preserving consistency.
3. Using `ReentrantLock` in exact places where long waiting must occur while holding lock ownership, because explicit lock parking lets virtual threads unmount in appropriate cases.
4. Inspecting native methods and foreign functions; if they block, consider asynchronous APIs, native libraries, or appropriate execution boundaries.
5. Re-measuring pinning duration, throughput, and latency after changes.

Do not replace every `synchronized` with `ReentrantLock`. Explicit locks can still suffer contention; switching lock types does not remove wait time if the critical section remains long or too many tasks compete for the same resource.

Example migrating a region that must hold a lock across a wait to `ReentrantLock` on Java 21:

```java
import java.util.concurrent.locks.ReentrantLock;

private final ReentrantLock lock = new ReentrantLock();

Response callRemote(Request request) throws IOException {
    lock.lock();
    try {
        return blockingHttpCall(request);
    } finally {
        lock.unlock();
    }
}
```

Virtual threads can unmount when `blockingHttpCall` waits while holding `ReentrantLock`, because explicit lock waiting uses parking. However, requests still must acquire the same lock sequentially; this example only avoids monitor pinning on Java 21, not lock contention or serialization of network calls. If holding the lock across I/O is unnecessary, narrowing the critical section and calling the network outside the lock is usually a better solution.

On JDK 24 and newer, JEP 491 eliminates monitor pinning caused by waiting on `synchronized` in ordinary Java code. On those versions, prioritize fixing lock contention if present; still investigate any remaining pinning such as native/foreign calls or specific runtime cases.

## 12. Fixing Lock Contention

When many threads wait on the same lock, address both access frequency and lock hold time:

- Keep critical sections short; do not perform I/O, external service calls, or wait on futures inside a lock.
- Reduce shared mutable state; consider immutable data or copy-on-write when appropriate for read-heavy workloads.
- Partition locking by key/shard if data is independent and high concurrency is required.
- Use suitable concurrency structures such as `ConcurrentHashMap`, atomic variables, or queues rather than a single global monitor.
- For read-heavy workloads, consider read/write locks after measuring and understanding writer-starvation/fairness costs.
- Check lock ordering to prevent deadlocks when multiple locks exist.
- Avoid creating excessive locks or using `tryLock` merely to hide latency without defining retry/failure policies.

A single global lock can cap throughput at one critical section. Adding virtual threads in this situation usually just lengthens the lock wait queue.

## 13. Fixing Connection Pool Saturation

Follow this order so you do not overload the database:

1. **Check for connection leaks:** ensure every connection closes in `finally` or try-with-resources; enable leak detection if the pool supports it.
2. **Measure connection hold time:** identify which requests hold connections long and why.
3. **Optimize queries:** inspect execution plans, indexes, database locks, round trips, and SQL statement counts.
4. **Shrink transactions:** do not hold connections while calling external services or doing non-database work.
5. **Bound concurrency:** use semaphores or bulkheads if concurrent requests exceed database capacity.
6. **Set timeouts:** configure appropriate connection acquisition timeouts, query timeouts, and request deadlines.
7. **Evaluate pool size:** sum connections across all instances and compare against database limits; increase pool size only if the database has spare capacity.
8. **Monitor timeouts and pending counts:** verify changes reduce acquisition latency and timeouts under representative load.

Virtual threads allow creating many waiting requests, yet they do not enable the database to execute more queries. Do not set maximum pool size equal to virtual thread count or maximum request count simply because virtual threads are lighter than platform threads.

## 14. Quick Diagnostic Table

| Symptom | Possible cause | Evidence to look for | Action direction |
|---|---|---|---|
| Many `jdk.VirtualThreadPinned` with high duration | Blocking while pinned on JDK 21 | Stack traces with `synchronized`, native, or foreign calls | Shorten monitor regions; handle native blocking; re-measure |
| Rising `jdk.JavaMonitorEnter` | Multiple threads contending on intrinsic monitor | Same stack/monitor, long wait times | Reduce critical sections, shard locks, or change data structures |
| Rising `jdk.ThreadPark` alongside pool waiters | Waiting on explicit lock, queue, semaphore, or connection pool | Park stack traces and corresponding component metrics | Identify which queue/lock/pool caps throughput |
| Active connections = max, idle = 0, pending rising | Pool saturation | Rising acquisition time and timeouts | Optimize connection hold/query times, bound concurrency |
| High active connections yet low pending | Pool heavily utilized but not necessarily saturated | Acquisition latency stays low, DB utilization within limits | Watch trends; do not enlarge pool based only on active count |
| High query duration, active near max | Database or query is the bottleneck | DB waits, execution plans, locks, CPU/I/O | Optimize SQL/database or shed load |
| High latency without notable pinning/lock/pool waits | Another bottleneck | Sockets, CPU, GC, downstream latency | Broaden investigation with JFR and tracing |

## 15. Symptom-to-Root-Cause Investigation Workflow

A repeatable workflow for staging or production:

1. Record JDK version, traffic, throughput, p50/p95/p99 latency, and error rate.
2. Collect a JFR recording covering the exact incident window.
3. Inspect `jdk.VirtualThreadPinned`, `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark`, and I/O events.
4. Capture thread dumps including virtual threads via `jcmd <pid> Thread.dump_to_file -format=text <file>`.
5. Collect pool metrics: active, idle, total, pending, acquisition time, usage time, and timeout counts.
6. Cross-check with database metrics: query latency, active sessions, lock waits, CPU, I/O, and connection limits.
7. Identify the bottleneck accounting for the largest share of request time; do not infer from a single metric.
8. Change one evidence-backed cause, rerun the same workload, and compare before/after.

Whenever possible, use identical load scripts, datasets, and recording durations before and after changes. Compare throughput, latency percentiles, pinning event counts, monitor wait times, connection acquisition times, and database utilization.

## 16. Common Misconceptions

- **Seeing many virtual threads means pinning:** virtual threads may be waiting and unmounted normally.
- **Seeing `ThreadPark` means hung:** parking can be normal behavior for locks, queues, semaphores, or pools.
- **Seeing active connections equal maximum means a leak:** it may be legitimate load; pending counts, acquisition time, and usage time are needed to confirm saturation.
- **Absence of `VirtualThreadPinned` proves zero pinning:** the event has a threshold, might be disabled, or pinning could be shorter than the threshold.
- **Increasing pool size always boosts throughput:** the database may already be at its limit and become further overloaded.
- **Replacing every `synchronized` with `ReentrantLock`:** JDK 24+ changed monitor pinning; lock contention still requires evidence-based fixes.
- **Increasing carrier count fixes everything:** it does not resolve monitor contention or database pool saturation.

## 17. Summary

Pinning, lock contention, and connection pool saturation must be diagnosed separately. Pinning holds a carrier while a virtual thread blocks; in Java 21, blocking inside `synchronized` and native/foreign calls are key cases to watch. JDK 24 and later changed monitor pinning via JEP 491, yet lock contention can still stall requests.

Lock contention is competition over a monitor or explicit lock; connection pool saturation is a shortage of idle connections causing requests to wait for connection checkout. Use JFR to measure pinning, monitor waits, and parks; use thread dumps to inspect stacks; use pool metrics and database monitoring to measure acquisition and usage times. Change critical sections, pool sizes, or concurrency limits only after confirming which resource is truly the bottleneck.

## References

- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — pinning, `jdk.VirtualThreadPinned`, JFR, and thread dumps for virtual threads on JDK 21.
- [Oracle Java 21 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshoot-performance-issues-using-jfr.html) — `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark`, I/O events, and locating bottlenecks.
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — monitor pinning changes starting in JDK 24.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — impact of JEP 491 on `synchronized` and virtual threads.
- [HikariCP — HikariConfigMXBean](https://github.com/brettwooldridge/HikariCP/blob/dev/src/main/java/com/zaxxer/hikari/HikariConfigMXBean.java) — pool size, connection timeout, and leak detection configuration.
- [HikariCP — Metrics](https://github.com/brettwooldridge/HikariCP) — active, idle, pending, acquisition/usage, and timeout metrics via metrics integration.
