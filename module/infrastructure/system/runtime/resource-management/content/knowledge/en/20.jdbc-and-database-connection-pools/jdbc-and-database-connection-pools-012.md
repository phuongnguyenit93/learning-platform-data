# Detecting Connection Leaks and Pool Starvation

When requests wait long on `DataSource.getConnection()`, people often say the application has "run out of connections." Yet that symptom can arise from several causes: code borrowing a connection and forgetting to return it, transactions holding connections too long, a slow database, a pool too small for the load, or tasks waiting on one another. Raising `maximumPoolSize` may mask the symptom briefly while pushing the database into deeper overload.

To troubleshoot accurately, distinguish:

- **Connection leak:** a borrower acquires a connection and fails to return it on time or never returns it.
- **Pool starvation:** no idle connections remain for new borrowers; callers must wait or time out.
- **Database saturation:** the database cannot process more connections/queries effectively because CPU, I/O, locks, session limits, or other resources are saturated.

All three can happen simultaneously. A leak causes pool starvation; a slow database stretches borrow duration and also causes pool starvation; an undersized pool can starve even with zero leaks and spare database capacity.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, enforce load limits, monitor JVM/container metrics, and resolve bottlenecks or leaks. The focus is observing connection lifecycles, identifying why a pool runs dry, and recovering without overloading the database.

## 1. Distinguishing leak, starvation, and database saturation

| Condition | What is happening | Common signs |
|---|---|---|
| Connection leak | Connections are borrowed without a close path or held past needed scope | Active rises, idle drops, long borrow duration; may not drop after requests finish |
| Pool starvation | No idle connections left to grant immediately | Active near maximum, pending borrowers rising, rising acquisition latency and timeouts |
| Database saturation | Database responds slowly or rejects new work | Rising query/transaction duration, lock waits, high DB CPU/I/O or session counts |
| Pool undersized | Pool capacity is below needed concurrency despite prompt returns | Active regularly hits max during peak hours, normal borrow duration, DB still has headroom |
| Connection churn | Pool constantly creates/destroys physical connections | High creation/validation/eviction rates, elevated latency when opening connections |

Pool starvation is a pool state, not a root cause. A leak is one possible cause of starvation; database saturation and pool sizing can produce the same symptom.

### 1.1. A simple example

Suppose a pool has 10 connections:

- 10 requests borrow connections concurrently.
- 4 requests run normal queries.
- 3 requests hold connections while making HTTP calls.
- 2 requests wait on database locks.
- 1 request forgets to close after an exception.

The 11th request must wait even though only a fraction of connections are running queries. Enlarging the pool to 20 gives new requests more connections, yet if requests keep holding connections long, the database can receive more concurrent sessions and queries than it can sustain.

## 2. A connection pool is a finite budget

A pool manages a bounded number of physical connections. When a borrower calls `getConnection()`, the pool grants a logical handle. When the borrower calls `close()`, the logical handle ends and the physical connection normally returns to the idle pool if healthy.

Commonly tracked states:

- **Active/in-use:** connections currently held by borrowers.
- **Idle/available:** connections ready to be granted.
- **Total:** total physical connections managed by the pool.
- **Pending/waiting:** borrowers waiting for a connection.
- **Creating/validating:** connections being created or checked, depending on pool metrics.

In steady state, the basic relationship is:

\[
\text{total} \approx \text{active} + \text{idle}
\]

Some pools track intermediate states such as creating, evicting, or reserved, so metrics may not sum identically at every instant.

### 2.1. Pool starvation viewed from the borrow flow

~~~text
Request / worker
      |
      | getConnection()
      v
Connection pool
      |
      +---- Idle connection available? ---- Yes ----> Grant logical handle
      |
      +---- No ------------------------------------> Enqueue borrower in wait queue
                                                        |
                                                        +--> close() returns connection
                                                        |       |
                                                        |       v
                                                        +---- Wake up borrower
                                                        |
                                                        +--> acquisition timeout
~~~

When every connection is active, the pool cannot grant more until a connection returns, a new physical connection opens, or acquisition timeout triggers. Pools may bound pending waiters or behave differently by implementation.

## 3. Signs of a connection leak

A connection leak can be permanent or a "temporal leak": the connection is eventually returned, but held far longer than needed.

Notable signs:

- Active connections creep upward and do not return to baseline after load subsides.
- Idle connections remain pinned at 0 while pending borrowers grow.
- Borrow duration has a long tail; some connections stay held longer than reasonable business duration.
- Leak detection logs point to stack traces where connections were borrowed.
- Pool acquisition timeouts appear even when normal queries are fast.
- Thread dumps show threads holding connections while waiting on HTTP, queues, locks, or futures.
- Active count exceeds queries actively running on the database.

Do not conclude there is a leak merely because active connections are high. During a legitimate burst, many requests can hold connections concurrently and return them promptly afterward. Observe trends, borrow duration, and post-load recovery.

### 3.1. Code paths that commonly cause leaks

1. Calling `getConnection()` and returning early before `close()`.
2. An exception thrown before reaching cleanup.
3. Returning `ResultSet`/`Statement` out of a repository, keeping the connection alive long.
4. Storing a `Connection` in a field or static collection.
5. An async callback using a connection after request scope ends.
6. A cancelled task where cleanup fails to execute.
7. An open transaction waiting on network calls or a message broker.
8. Unwrapping the physical connection and causing the pool to lose lifecycle tracking.
9. Cleanup in `finally` throwing an exception or skipped due to faulty control flow.
10. A retry or fallback code path forgetting to close.

## 4. Use try-with-resources to prevent leaks

Every borrow needs one clear owner and a guaranteed close point:

~~~java
public Optional<Customer> findById(long id) throws SQLException {
    String sql = "select id, name from customer where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                return Optional.empty();
            }
            return Optional.of(new Customer(
                    resultSet.getLong("id"),
                    resultSet.getString("name")));
        }
    }
}
~~~

`Connection`, `Statement`, and `ResultSet` close on early returns and exceptions alike. The caller receives a DTO independent of JDBC resources.

Never return a `ResultSet`, `Statement`, or lazy stream tied to the connection outside this scope. If streaming is required, the API must express ownership and require the caller to close the resource; the connection returns to the pool only after the consumer finishes.

### 4.1. Do not swallow cleanup exceptions

try-with-resources preserves the primary exception and attaches close errors as suppressed exceptions. When logging failures, inspect `getSuppressed()` as well so cleanup errors do not go unnoticed.

If using manual `finally`, ensure a close error does not accidentally mask the original exception. Never catch `SQLException` and ignore it just to make a request appear successful.

## 5. Measuring borrow duration and acquisition latency

These two intervals separate slow pool issuance from long-held connections:

- **Acquisition latency:** from calling `getConnection()` to receiving a handle or timing out.
- **Borrow duration:** from receiving a handle to closing the logical connection.

Query duration is only part of borrow duration. If borrow duration far exceeds total query time, connections are likely held while the application does other work.

Example timeline:

~~~text
getConnection()      query       HTTP wait        close()
      |----------------|-------------|---------------|
      <----------- borrow duration ----------------->
      < acquisition >
~~~

In this example, the query finishes fast yet the connection stays held through the HTTP wait. The pool loses capacity for the entire borrow duration.

### 5.1. Metrics to collect

| Metric | Question answered |
|---|---|
| Active connections | How many connections are currently borrowed? |
| Idle connections | How many connections can be granted immediately? |
| Total/max connections | How much of the pool cap is in use? |
| Pending borrowers | How many threads/tasks are waiting? |
| Acquisition latency p50/p95/p99 | How long must borrowers wait? |
| Acquisition timeout count | How often did acquiring a connection time out? |
| Borrow duration p50/p95/p99 | How long are connections held? |
| Long-held connection count | How many borrows exceeded the warning threshold? |
| Creation/validation/eviction rate | Is the pool churning or discarding connections? |
| Query/transaction duration | Is database work slowing down? |

Monitor by pool name and workload class. Avoid placing high-cardinality connection IDs, user IDs, or SQL parameters in metric labels; use sampled logs/traces for per-request investigation.

## 6. Leak detection: a warning, not auto-reclaim

Many pools support a leak detection threshold. If a connection is held longer than the threshold, the pool logs a warning with the stack trace where it was borrowed.

Conceptual example:

~~~text
Possible connection leak detected
Connection borrowed at:
  OrderRepository.createOrder(...)
  OrderService.checkout(...)
  RequestHandler.handle(...)
~~~

The stack trace identifies the borrow site, but does not prove code leaked. A valid transaction can run long; large queries, batches, or lock contention can also exceed the threshold.

Leak detection generally does not close a connection currently in use by the application. Force-reclaiming it could leave a running task using a connection already handed to another borrower, corrupting transactions and data. Treat the warning as an investigative signal, not a cleanup mechanism.

### 6.1. Choosing a leak threshold

The threshold must exceed valid connection hold times under normal workloads, yet stay low enough to catch anomalies before pool exhaustion. Too low increases log noise; too high delays detection.

Compare the threshold against borrow duration p95/p99 and transaction SLAs. Configuring a threshold does not replace acquisition timeouts, query timeouts, or transaction bounds.

## 7. Analyzing thread dumps during pool starvation

When the pool exhausts, capture thread dumps while the incident is active. Look for threads:

- Waiting at `DataSource.getConnection()` or the pool's borrow method.
- Executing queries/driver network reads.
- Waiting on database locks or application locks.
- Making HTTP calls, publishing messages, or waiting on queues while holding a connection.
- Waiting on `Future.get()`, `join()`, or child tasks.
- Blocked closing/resetting connections or validating.

Pair thread dumps with pool metrics and database activity. Looking solely at `WAITING` threads cannot prove a leak; threads waiting on the pool are often victims of other borrowers holding connections.

### 7.1. A triage pattern

| Thread state/stack | Direction to investigate |
|---|---|
| Waiting on pool condition/borrow queue | Pool out of idle connections; find active borrowers |
| Driver socket read | Slow database/network or blocked query |
| Waiting on application lock | Critical section holds connection or creates a lock cycle |
| Waiting on HTTP client/future | Connection held across non-DB work |
| Waiting on child task on same executor | Possible executor starvation or nested task wait |
| Pool validation/connection creation | Database/network failing to issue or validate connections promptly |

Take multiple thread dumps spaced shortly apart. If a thread's stack remains unchanged across samples, that hints where it is blocked; still correlate with queries, locks, and pool metrics.

## 8. Database saturation can masquerade as a leak

If database CPU is high, I/O is slow, lock contention occurs, or session limits are near saturation, queries and transactions stretch out. Connections stay active longer on the application side even when borrowers close properly.

Check:

- Database CPU, memory, I/O latency, and storage queues.
- Session/connection counts on the database and configured limits.
- Query durations, slow queries, and execution plans.
- Lock waits, deadlocks, and transaction ages.
- Replication lag or workload resource contention.
- Network latency between application and database.

If query duration climbs alongside borrow duration, the cause may lie in the database. If query duration is normal while borrow duration is high, look for time spent outside SQL.

Never raise pool size merely because pending borrowers are high. If the database is already saturated, adding connections increases context switching, lock contention, and database-side queues, lowering throughput.

## 9. Undersized pools and sizing within the database budget

A pool can starve without any leak. If all connections return promptly yet concurrent demand regularly exceeds pool capacity, borrowers still wait.

Before increasing pool size:

1. Verify there are no leaks or overly long-held transactions.
2. Measure borrow duration and acquisition latency at peak hours.
3. Verify the database still has CPU/I/O/lock/session headroom.
4. Sum connections across all replicas and services.
5. Increase incrementally while measuring throughput, latency, and DB saturation.

Total connection limits must be calculated system-wide:

\[
\text{potential DB connections}
=
\sum_{\text{replica}}\text{pool max size}
+
\text{other services/jobs/admin reserve}
\]

For example, 6 replicas with a max pool of 20 each can open up to 120 connections from this service alone. If the database allocates only 150 connections to application workloads, the remainder must cover migrations, monitoring, background jobs, and other services.

### 9.1. Using Little's Law to understand concurrency

In steady state:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of held connections.
- `λ`: rate of transactions/requests needing a connection per second.
- `W`: average connection hold time in seconds.

For instance, 80 transactions/sec holding connections for 0.1 seconds on average gives ~8 active connections under this simple model. Peak load, tail latency distributions, and bursts require extra headroom. This formula estimates demand; it is not an automatic formula for pool max size because the database has its own concurrency limits.

### 9.2. Pool size is not thread count

Do not set pool size equal to thread count or CPU core count. Many threads can wait for a connection; that does not mean the database processes efficiently with more connections. Choose pool size from measured database throughput, hold time, transaction mix, and total DB budget.

## 10. Nested acquisition can cause deadlock-style starvation

A subtle failure occurs when a task holds one connection and calls another component that tries to borrow a second connection from the same pool.

Example with a 10-connection pool:

1. 10 requests each borrow one connection.
2. Each request calls a sub-service that needs to borrow a second connection.
3. All 10 requests wait for the second connection.
4. None can release its first connection because it is waiting on the sub-service.

The pool has zero idle connections left to issue. This is pool-level resource deadlock/starvation.

~~~text
Request A holds C1 ---- waits for C2
Request B holds C2 ---- waits for C3
...
Request J holds C10 --- waits for another connection
Pool idle = 0
~~~

Avoid nested borrows by:

- Passing the existing connection through synchronous calls in the same transaction instead of borrowing another.
- Splitting work into short, sequential transactions.
- Never calling another repository/service that silently borrows a second connection while holding the first.
- If multiple connections are genuinely required, designing explicit capacity, acquisition ordering, timeouts, and load tests.

Raising pool size is not a durable fix when nested borrows are unbounded.

## 11. Holding connections across async boundaries

Connections should not be passed to callbacks or other tasks and closed where lifetimes are no longer controlled.

Risky pattern:

~~~java
Connection connection = dataSource.getConnection();
return remoteCallAsync()
        .thenApply(result -> queryWith(connection, result))
        .whenComplete((result, failure) -> closeQuietly(connection));
~~~

The connection stays held for the entire remote call. If the future never completes or the callback is cancelled, the connection can remain held long. Additionally, the connection may be used on another thread with unsynchronized transaction state.

Prefer:

~~~java
RemoteInput input = fetchRemoteInput();

try (Connection connection = dataSource.getConnection()) {
    return queryWith(connection, input);
}
~~~

If an async DB operation is needed, let the DB task borrow and close its connection within its own scope. Never pass logical connections across callbacks unless an owner/scope guarantees the task finishes before close and the driver/pool permits that usage.

## 12. Timeouts must bound the right phase

Different timeouts govern different intervals:

| Timeout | Effect |
|---|---|
| Connection acquisition timeout | Bounds waiting for the pool to grant a connection |
| Query/statement timeout | Asks database/driver to bound statement execution time |
| Network/socket timeout | Bounds certain network wait operations per driver |
| Transaction timeout | Bounds transaction lifetime per framework/database |
| Request deadline | Bounds end-to-end business duration |
| Leak detection threshold | Warns when a connection is held too long |

Acquisition timeout does not stop an already-running query. Query timeout does not return the connection if the application retains the handle after the query ends. Request timeout also does not automatically roll back/close unless cancellation reaches the task holding the connection.

On timeout:

1. Stop starting new work requiring connections.
2. Ask the running task to cancel at a safe point.
3. Cancel the statement/query via supported APIs if needed.
4. Roll back the transaction if still valid.
5. Close the logical connection inside the owner scope.
6. Verify pool active count drops and waiting borrowers wake up.

Never use a timeout as a way to reclaim a connection from a task still actively using it.

## 13. Inspecting pool metrics as time series

A single snapshot is usually insufficient. Collect aligned metrics with timestamps:

~~~text
time       active  idle  pending  acquire_p95  borrow_p95  query_p95
10:00      12      8     0        2 ms         45 ms       30 ms
10:05      19      1     4        85 ms        130 ms      35 ms
10:10      20      0     18       900 ms       420 ms      40 ms
10:15      20      0     45       timeout      1.2 s       42 ms
~~~

In this example, `query_p95` stays nearly flat while `borrow_p95` climbs sharply. That suggests connections are held outside SQL execution or a group of borrowers is failing to finish. If `query_p95` also jumps, investigate database/network concurrently.

Metrics to inspect together:

- Active/idle/total/max.
- Pending borrower count and acquisition timeouts.
- Acquire latency and borrow duration.
- Query/transaction duration.
- DB session counts, CPU, I/O, lock waits.
- Request rate, thread counts, executor queues.
- Connection create/evict/validation failures.

## 14. Incident runbook for pool starvation

1. Confirm which pool is exhausted and when it started.
2. Gather active, idle, total, pending, and acquisition latency.
3. Inspect borrow duration p50/p95/p99 and leak detection logs.
4. Capture multiple thread dumps while the incident is active.
5. Identify the longest-holding borrowers and their borrow stack traces.
6. Check whether threads are running queries, waiting on DB locks, calling HTTP, waiting on queues, or waiting on futures.
7. Cross-reference query/transaction durations with DB CPU/I/O/session/lock metrics.
8. Check for nested acquisitions or tasks waiting on each other in the same pool.
9. Compare pool max size against total database connection budget across all replicas.
10. Shed load/throttle concurrency if the DB or pool is overloaded.
11. Fix ownership/transaction scope or adjust pool size incrementally.
12. Verify active count returns to baseline, pending drops, and acquisition latency recovers.

Do not simply restart the application to clear symptoms. Restarting closes leaked connections, yet if the code defect or database latency persists, the pool will exhaust again.

## 15. Prevention via admission control and bulkheads

A pool acts as a finite resource semaphore. If requests arrive faster than connections return, wait queues grow. Bounded concurrency at the application layer prevents too many requests from piling up on the pool and retains less heap/threads.

You can:

- Cap concurrent requests needing the database.
- Use bounded executors for background database jobs.
- Reject early with 429/503 when capacity is exceeded.
- Use bounded, deadline-aware queues instead of unbounded queues.
- Separate pools for workloads needing isolation, while budgeting total connections on the database.
- Prefer short transactions and fewer round trips.

Never create a new pool per request or small tenant if all hit the same database. Many independent pools can exceed database connection limits even when each pool looks small.

## 16. Common mistakes

1. **Equating starvation with leaks:** an exhausted pool does not prove connections are leaking.
2. **Immediately raising max pool size:** can saturate the database further.
3. **Looking only at active count:** ignoring pending, borrow duration, and DB latency.
4. **Treating leak detection as auto-close:** warnings do not equal reclamation.
5. **Setting leak threshold too low:** floods logs with false positives on valid transactions.
6. **Measuring only query duration:** ignoring connection hold time outside queries.
7. **Holding connections across HTTP/queues/futures:** shrinks pool capacity.
8. **Nested borrows from the same pool:** causes pool-level deadlock/starvation.
9. **Sharing connections across tasks/threads:** transaction and session state race.
10. **Relying on request timeout to close:** tasks/drivers may keep running.
11. **Sizing pools by CPU/thread counts:** ignores database load limits.
12. **Configuring per-replica pool max independently:** exceeds fleet session budget.
13. **Skipping thread dumps:** misses which borrowers are holding connections.
14. **Restarting to fix leaks:** only temporarily frees slots without fixing ownership.
15. **Unbounded DB request queues:** threads, heap, and latency climb together.

## 17. Checklist for detecting and resolving leaks/starvation

- Active, idle, total, max, and pending borrowers are measured.
- Acquisition latency and borrow duration are tracked by percentile.
- Leak detection is enabled at an appropriate threshold and understood as a warning only.
- `Connection`, `Statement`, and `ResultSet` are closed via try-with-resources.
- Transactions explicitly commit/roll back before close.
- Connections are not held across networks, queues, or long callbacks.
- No nested borrows from the same pool without explicit capacity/ownership protocols.
- Thread dumps are correlated with pool and database metrics.
- Database CPU, I/O, lock waits, and session limits are checked.
- Total pool max size across all replicas fits within the database connection budget.
- Admission control and queues are bounded.
- Acquisition/query/request timeouts are configured separately per phase.
- Load tests cover exceptions, cancellations, slow queries, lock waits, and burst concurrency.
- Post-incident, active/pending/acquisition latency return to baseline without recurring leaks.

Both connection leaks and pool starvation make requests wait for connections, yet the fix depends on the root cause. Measuring both acquisition latency and borrow duration, combining thread dumps with database metrics, keeping transactions short, closing connections by ownership, and sizing pools within the fleet-wide database budget allow applications to pinpoint true bottlenecks without shifting pressure from the pool onto the database.
