# Analyzing Wait Chains Across Requests, Executors, and Connection Pools

## 1. Why Analyze the Entire Wait Chain?

A request often passes through multiple queues before returning a response. It may wait for a server worker, wait for an executor to accept a task, wait for an idle worker, wait for a connection from a pool, and then wait for a database or downstream service to finish. Each individual component can look healthy on its own, yet accumulated wait times cause requests to hold threads, contexts, sockets, and buffers longer than expected.

A typical chain:

    Client
      |
      v
    Server admission / request queue
      |
      v
    Request handler
      |
      | submit task
      v
    Executor queue
      |
      | worker starts
      v
    Application task
      |
      | acquire connection
      v
    Connection pool waiters
      |
      | connection granted
      v
    Database execution
      |
      | release connection
      v
    Task completion -> response

Investigations looking only at database latency can miss executor queues; looking only at executor active counts can miss workers stalled waiting for connections; looking only at connection pool active counts can miss requests that waited a long time before reaching the pool.

In the RUNTIME_RESOURCE_MANAGEMENT module, the goal is to locate exact resource-holding boundaries, determine what requests are waiting on and why, and restore throughput without further exhausting threads, heap, sockets, or connection pools.

## 2. Distinguishing Types of Time

A request can include the following intervals:

- Admission wait: waiting to be admitted by the system.
- Server queue wait: waiting for a request worker or event loop to process it.
- Executor queue wait: from task submission until a worker starts executing it.
- Connection acquisition wait: from requesting a connection until the pool grants it.
- Database service time: time spent actually executing the query/transaction.
- Connection hold time: from when the connection is granted until it is returned to the pool.
- Application processing time: task execution time, including CPU and other dependencies.
- Response/write time: time to build and send the response.
- End-to-end latency: from when the request begins until the caller receives the result.

For sequential steps, end-to-end latency approximately equals the sum of intervals plus overhead. For parallel branches, total latency depends on the critical path; do not sum all parallel spans as though they ran sequentially.

Do not lump all of the above together as "request time". Without clear boundaries in metrics, dashboards struggle to show whether requests are waiting on executors, connection pools, or databases.

## 3. Recording Timestamps at Every Boundary

To analyze a wait chain, record meaningful timestamps at state transitions. Example:

| Marker | Event | Used to Compute |
|---|---|---|
| t0 | Request received by server | Starting point |
| t1 | Handler starts | Server queue wait = t1 - t0 |
| t2 | Task submitted to executor | Executor enqueue |
| t3 | Worker starts task | Executor queue wait = t3 - t2 |
| t4 | Connection request starts | Pool acquire start |
| t5 | Connection granted | Pool acquisition wait = t5 - t4 |
| t6 | Query starts/ends | Database service time |
| t7 | Connection returned to pool | Connection hold time = t7 - t5 |
| t8 | Task finishes | Executor task duration = t8 - t3 |
| t9 | Response finishes | End-to-end latency = t9 - t0 |

Markers must be recorded exactly where the event occurs. Do not use submission time as worker start time; do not use connection request time as query start time.

Within the same process, use a monotonic clock such as System.nanoTime() to compute durations. For cross-service traces, use synchronized UTC timestamps while accounting for small clock skew; local durations should still be measured with a monotonic clock.

## 4. Traces Must Connect Requests, Tasks, and Connection Acquisition

A useful distributed trace should include spans or events for:
- HTTP/server request.
- Executor submit and worker start.
- Connection pool acquire.
- Database query/transaction.
- Downstream HTTP call.
- Response completion.

Propagate trace context when submitting tasks. If a worker creates a new span without preserving parent context, the trace breaks at the executor and cannot link queue wait time back to the original request.

Record attributes with controlled cardinality:
- Executor name.
- Pool name.
- Database/route.
- Operation class.
- Tenant tier or workload class if needed.

Do not use request IDs, full SQL, raw parameterized URLs, or user IDs as metric labels. Individual identifiers belong in traces/logs with access control and sampling.

### 4.1. Record Both Queue Wait and Execution Spans

A single task span from submit to finish shows total duration but does not separate queue wait from processing. Record enqueue timestamp and start event separately; when the task begins, emit an event carrying wait duration.

Similarly, the connection acquire span must be separate from the query span. If pool acquire takes 800 ms while the query only runs for 20 ms, the problem lies in pool capacity or connection hold time, not database execution time.

## 5. Wait-For Chains and Resource Ownership

A wait-for chain describes which resource a thread/task is waiting for and who currently holds that resource.

Example:
- Request thread R1 is waiting on a Future handled by executor E.
- Worker E1 is waiting on a connection from pool P.
- Connection P1 is held by transaction T1.
- T1 is waiting on a lock or query in the database.

Request R1 is not directly waiting on the database, yet its latency depends on the entire chain E1 -> P -> T1 -> DB.

During investigation, map the relationships:
1. Who is waiting?
2. Which resource/permit/queue are they waiting on?
3. Who is holding that resource?
4. Why hasn't the owner released it yet?
5. Is there a wait cycle or simply a one-way bottleneck?

Do not merely ask "where is the thread WAITING". Link stack traces to task IDs/trace IDs, executors, and connection leases if the system can be instrumented.

## 6. Executor Queues and Worker Saturation

Executors have two key states:
- Queued: task has been accepted but has no worker running it yet.
- Active/running: a worker is executing the task.

Baseline metrics:
- Queue depth/capacity/utilization.
- Oldest task age.
- Queue wait p50/p95/p99.
- Active threads and maximum pool size.
- Started/completed/failed/cancelled/rejected rates.
- Task processing duration.
- Executor lifecycle state.

If queues grow and active count hits max, the executor may be saturated. However, verify whether workers are using CPU, waiting on locks, waiting on connections, or waiting on remote I/O.

### 6.1. High Active Threads Do Not Mean High CPU

Workers can be counted as active while blocked in getConnection(), socket reads, or locks. Low CPU usage alongside high active count often suggests workers are waiting on I/O/resources, which must be verified via thread dumps and traces.

If CPU is high and processing duration increases, the bottleneck may be computation, serialization, GC, or contention. If CPU is low, pool wait is high, and threads are WAITING/TIMED_WAITING, focus on dependency/resource waits.

### 6.2. Low Queue Depth Does Not Rule Out Congestion

If all workers have picked up tasks and are waiting for connections, queue depth may be low or 0 while request latency is very high. Active workers and pool pending acquisitions will reveal that waiting shifted from the executor queue to the connection pool.

## 7. Connection Pools: Active, Idle, and Pending

A connection pool typically exposes:
- Active connections: connections currently held by borrowers.
- Idle connections: connections available for borrowers.
- Pending/waiting borrowers: tasks waiting for a connection.
- Maximum pool size: upper limit on concurrent connections.
- Acquisition timeout: maximum wait time to obtain a connection.
- Connection usage/hold duration: how long borrowers keep connections.
- Connection creation/validation/close rates.

When active hits max and pending rises, requests are queuing at the pool. If active is low yet pending still climbs, inspect connection creation, pool suspension, validation, leaks, or mismatched metric scopes.

Do not conclude the database is overloaded solely because pool active equals max. The application might be holding connections too long, opening overly broad transactions, or failing to return connections according to lifecycle rules.

## 8. Connection Hold Time Differs from Query Duration

Connection hold time is the duration from when the pool grants a connection until the application returns it. It can include:
- Starting a transaction.
- Multiple sequential queries.
- Waiting on locks.
- Calling other services while the transaction stays open.
- Application-side data processing.
- Commit/rollback.
- Network waits or open cursors/result sets.

Query duration only measures how long the database takes to execute one query. A transaction holding a connection for 3 seconds where each query takes only 20 ms can still exhaust the pool if concurrency is high enough.

Measure acquisition wait, hold duration, and query duration separately. If hold time is much larger than total query time, inspect whether the application holds connections while doing non-DB work.

### 8.1. Overly Broad Transactions

An anti-pattern is opening a transaction, reading data, making a 2-second HTTP service call, performing CPU work, and only then committing. Throughout that entire span, the connection can remain held.

Keep transactions scoped strictly to required DB atomicity. Do not invoke remote services or wait on user interaction inside a transaction without clear justification. If a workflow spans multiple systems, consider outbox/saga patterns instead of holding a connection across the entire workflow.

## 9. Common Wait Chain: Executor Workers Waiting on Connections

Suppose:
- An executor has 40 workers.
- The connection pool has at most 12 connections.
- 40 tasks start simultaneously and all need the database.
- 12 tasks acquire connections; the remaining 28 block during acquisition.

Here, executor active count may read 40, yet only 12 tasks can use connections. 28 workers are tied up merely waiting on the pool. New requests enter the executor queue; latency climbs and thread budget is consumed.

Increasing the executor to 100 workers does not increase DB capacity. It may simply cause 88 workers to wait on connections and increase stack/context memory.

One option is bounding DB task concurrency close to the connection budget, or separating executors/bulkheads for DB workloads vs. non-DB workloads. Capacity must be calculated across all replicas, not just a single process.

## 10. Common Wait Chain: Request Threads Waiting on Futures

Another pitfall:

    void handle(Request request) {
        Future<Result> future = executor.submit(
            () -> repository.load(request.id())
        );
        Result result = future.get();
        writeResponse(result);
    }

If the request handler and executor share the same pool, or the request worker pool is tied up in calls waiting on Futures, the system can fall into thread starvation.

For example, 20 request threads all submit child tasks and block on get(). If child tasks also require those same 20 threads to run, no idle workers remain to execute the child tasks. Request threads wait on Futures; Futures wait on workers; no workers are available.

Use asynchronous composition, callbacks, or separate pools with bounded concurrency. Never block an event loop or request worker waiting on a task that requires another worker from the same system to execute.

## 11. Common Wait Chain: Connections Held by Useless Tasks

A request may time out at the caller while the worker continues running the query or holding the transaction. The caller already returned an error, yet the connection stays active. New retries arrive, claim more connections, and generate additional load.

A timeout on Future.get() only caps how long the caller waits for the Future; it does not necessarily stop the task. You need timeouts at the JDBC/driver/query layer, proper cancellation semantics, and cleanup when the operation actually finishes.

Do not return a connection to the pool while a query or transaction is still using it. If cancellation cannot halt the operation, track in-flight state and let it finish safely or invalidate the connection per the driver contract.

## 12. Recognizing Deadlock, Starvation, and Saturation

Distinguish three phenomena:

- **Saturation:** a resource reaches its limit and all slots are busy. Can recover when workload drops or valid capacity increases.
- **Starvation:** a task/class fails to obtain slots because other tasks continuously monopolize resources or scheduling policies are unfair.
- **Deadlock:** a wait cycle where each party holds a resource needed by another; neither can make progress on its own.

Resource deadlock example:
- Task A holds a connection and waits on Future B.
- Task B needs a connection from the same pool, which is exhausted.
- Task A will not release its connection until Future B finishes.

This is a cycle: A holds connection -> waits on B -> B waits on connection. Raising timeouts only prolongs the incident; you must change acquire/release ordering or break the dependency cycle.

### 12.1. Using a Wait-For Graph

Represent threads/tasks and resources as nodes; an edge A -> R means A waits for resource R, and an edge R -> B means B holds resource R. If the graph contains a cycle (a resource cycle), investigate deadlock. If there is no cycle but many nodes point to one resource, it is likely a bottleneck/saturation.

## 13. Thread Dumps and Pool Diagnostics

During an active incident, capture thread dumps before restarting if feasible. Look for:
- Threads in WAITING/TIMED_WAITING at connection pool acquisition.
- Threads inside socket reads or the JDBC driver.
- Threads waiting on locks (BLOCKED) and their lock owners.
- Workers running for long periods in the same method.
- Request threads waiting on Future.get()/join().
- Many threads with identical stack traces.

Take multiple dumps spaced a few seconds apart. A single snapshot does not show whether threads are progressing or stalled. If identical stacks persist across dumps while task age rises, stuck/blocking behavior is much more likely.

Correlate thread names with executors, trace IDs, or task contexts. Do not rely solely on thread state because idle pool threads may legitimately show WAITING.

## 14. Analyzing Metric Combinations

| Observation | Likely Interpretation | Check Next |
|---|---|---|
| Executor queue rises, active=max, pool pending=0 | Executor/CPU workload is the bottleneck | Task duration, CPU, locks, queue wait |
| Executor active=max, pool pending rises, DB active=max | Workers are waiting on connections | Hold time, query time, DB capacity |
| Pool active=max, pending rises, query time low | Connections held outside queries or broad transactions | Hold duration, transaction scope |
| Pool active=max, query time high | Slow database or query/lock contention | DB wait events, query plans, locks |
| Executor queue low, pool pending high | Congestion occurs after worker start | Acquire wait and active worker stacks |
| High request latency, low executor/pool wait | Bottleneck in server admission, CPU, or another downstream | Trace critical path, event-loop lag |
| Request timeouts without active connections dropping | Operations continue after caller timeout or leak | Cancellation, query timeouts, lease tracking |
| Rejections rise with full queue | Admission boundary hit capacity | Producer rate, worker throughput |
| DB pool pending high while DB CPU low | Connections held, misconfigured pool, or external locks/waits | Hold time, thread dumps, transactions |
| Multiple replicas saturating pools together | Fleet demand exceeds DB connection budget | Total pool max, replica count |

Do not diagnose from a single metric. Require matching time windows, matching executor/pool identities, and matching request traces.

## 15. Timeouts and Deadlines Must Span the Whole Chain

A request has an end-to-end deadline. Sub-layers must budget within the remaining time:
- Server admission/queue wait.
- Executor queue wait.
- Connection acquisition.
- Database statement/query.
- Remote HTTP call.
- Serialization and response write.

For instance, if a request has 1.5 seconds remaining when a worker starts, it should not wait 2 seconds for a connection before querying. Pool acquisition timeout must be shorter than the remaining deadline; query timeout must leave room for commit/cleanup and response writing.

Timeouts do not automatically free resources. Verify Future cancellation, JDBC statement timeouts, socket timeouts, and actual pool returns.

### 15.1. Layered Timeouts

Configure distinct timeouts for diagnosis:
- Executor queue deadline: drop or return expired if a task exceeds its budget before starting.
- Connection acquisition timeout: never wait on a pool indefinitely.
- Query timeout: bound database operations.
- Transaction timeout: bound entire transactions.
- Socket/read timeout: bound remote I/O.
- End-to-end deadline: bound the overall request.

Timeouts must be consistent. A child timeout longer than the parent deadline creates useless work that still holds resources.

### 15.2. Do Not Retry Expired Tasks

If a request has already exceeded its deadline, retrying queries or re-submitting tasks grows the backlog without delivering value to the caller. Continue only if the operation is converted into a durable background workflow with its own contract and proper idempotency.

## 16. Little's Law and Capacity of Each Queue

Little's Law for a stable boundary:

    L = lambda × W

Where:
- L is the average number of items inside the boundary.
- lambda is the throughput across the boundary.
- W is the average time an item spends inside the boundary.

Apply per boundary:
- Average executor queue depth = worker start throughput × average queue wait.
- Average pool pending borrowers = connection grant throughput × average acquisition wait.
- Average active DB operations = completion throughput × average DB service time, if boundaries are defined accordingly.

Do not divide pool active count by request arrival rate if the two metrics belong to different boundaries.

### 16.1. Connection Pool Example

If a pool grants 80 connections/second and average acquisition wait is 0.1 seconds, average pending borrowers is roughly 8 under a steady-state model. If wait climbs to 1 second at unchanged throughput, average pending climbs near 80.

This applies to steady-state averages, not max waiters or p95. When backlogs are actively growing, use windowed rates and waits cautiously.

### 16.2. Utilization Near 100% Drives Rapid Wait Growth

When workers or connection pools run near full capacity, small bursts or service-time variance can make wait times shoot up rapidly. Do not design pools to run at 100% utilization at all times.

Leave headroom for bursts, slow queries, GC pauses, deployments, and connection churn. Overly large pools can also overload the database; headroom does not mean unbounded growth.

## 17. Sizing Executors and Connection Pools Together

Do not size each pool independently. Consider:
- Replica count.
- Max workers per executor.
- Fraction of tasks needing the database.
- Connection hold time.
- DB max connections allocated to the application.
- Connections reserved for migrations, admin, monitoring, and other services.
- Database CPU/IO capacity.
- Queue capacity and deadlines.
- Peak arrival rate and retries.

For example, suppose the database allocates 300 connections to the application. With 10 replicas each setting pool max to 50, the theoretical total is 500, exceeding the 300 budget before counting any other clients. Pool max per replica must be allocated out of the fleet budget.

If a DB executor has 100 workers per replica while the pool has only 20 connections, most workers may simply wait on the pool. Bound DB task concurrency in alignment with the pool and DB throughput.

### 17.1. Larger Connection Pools Are Not Always Better

Adding connections can increase concurrent queries and database contention. Once DB CPU, locks, or I/O saturate, more connections usually worsen latency.

Choose pool size via load testing while measuring DB throughput/latency. Locate the point where throughput stops rising while wait/CPU/locks increase; that signals the capacity boundary.

## 18. Reading Connection Hold Time and Finding Leaks

Signs of connection leaks or excessive holds:
- Active connections fail to drop after traffic subsides.
- Hold duration far exceeds query duration.
- Leak detection logs flag connections borrowed too long.
- Thread dumps show borrowers waiting on remote calls or locks.
- Pool pending climbs despite low DB query throughput.

Verify:
- Are connections/statements/result sets closed with try-with-resources?
- Do transactions finish on every exception path?
- Are connections returned in `finally` blocks or by the transaction manager?
- Are streams/cursors left open for long periods?
- Are connections held during HTTP calls or CPU processing?
- Do async tasks use connections after the initial scope ends?

A leak detection threshold is only a warning for long-held connections, not definitive proof of a leak. A valid but slow transaction can also exceed the threshold.

## 19. Backpressure at the Right Boundary

When one queue fills up, do not push unbounded work onto the next queue. For instance, an executor queue fills and producers spawn more threads to wait; or workers run out of connections and retain more requests in memory.

Backpressure can be applied at:
- Server admission: limit concurrent requests.
- Executor submission: bounded queues/rejection.
- Connection pool: pending acquire limits and timeouts.
- Database: query concurrency/statement timeouts.
- Producers: rate limits, pause/resume, or durable queues.
- Tenants: quotas/fairness.

Each boundary must define capacity and an explicit policy: accept, wait within budget, reject, cancel, coalesce, or persist. Never block an event loop with unbounded queue puts or acquires.

## 20. Capacity Budgets and Resource Ownership

A waiting request can hold:
- A server/request thread.
- An executor worker or queued Runnable.
- A connection pool waiter slot.
- An HTTP socket and response buffer.
- A request body, trace context, and application object graph.
- A database connection once granted.
- A transaction lock or cursor.

Budget both counts and hold durations:
- Max in-flight requests.
- Max executor active/queued.
- Max connection pool active/pending.
- Max queue retained bytes.
- Max connection hold time.
- Max request deadline.
- Max retry attempts.

When handing tasks across executors, connection pools, and callbacks, clearly define ownership and release timing. Never allow a request timeout to leave a worker holding a connection indefinitely.

## 21. Investigation Workflow When Request Latency Rises

During an incident, follow this sequence:

1. Pick a slow request trace and record end-to-end latency.
2. Decompose time across server queue, executor queue, pool acquire, DB query, and response.
3. Identify the boundary with the largest wait on the critical path.
4. Compare queue depth, oldest age, active workers, and rejections.
5. Compare pool active/idle/pending, acquire wait, and hold duration.
6. Read thread dumps to see which resource workers are waiting on.
7. Inspect database query latency, lock waits, CPU, and connection limits.
8. Verify whether timeouts/cancellations actually stop operations and release resources.
9. Check whether retries are amplifying load.
10. Reconcile replica count against total executor/connection budgets.
11. Apply backpressure or reduce concurrency at the saturated boundary.
12. Monitor wait time and throughput after the change; do not watch queue depth alone.

Collect evidence before restarting or scaling if feasible. Restarts may temporarily clear connections/threads but erase stack states and mask the cause.

## 22. Common Scenarios and Mitigations

| Scenario | Signs | Mitigation Direction |
|---|---|---|
| Slow DB query | Pool active=max, high query time | Query plan, locks/indexes, controlled concurrency reduction |
| Transaction holds connection long | High hold time, low query time | Shrink transactions, avoid remote calls while holding connections |
| Executor larger than DB pool | High active workers, high pool pending | Cap DB workers/bulkhead to pool capacity |
| Request threads block waiting on Future | Request pool exhausted, child tasks queued | Async composition or proper pool separation |
| Connection leak | Active fails to drop after load, high lease age | Check close paths, result sets, transactions, and async ownership |
| Executor queue full | Rising oldest age/rejections | Bounded admission, throttle producers, check worker bottlenecks |
| Caller times out while task runs | Connections remain active after response timeout | Query/socket timeouts, cancellation, and reconciliation |
| Multiple replicas exceed DB budget | Sum of pool max exceeds DB allocation | Allocate pool budgets per fleet and rollout size |
| Lock convoy | Many threads wait on the same lock | Shrink critical sections, adjust transaction/ordering and contention |
| Retry storm | Attempt rate grows while dependency fails | Retry budgets, backoff, jitter, idempotency, and breakers |

## 23. Testing the Wait Chain

Tests should cover:
- Slowing down executor workers and verifying queue wait/oldest age increases.
- Slowing down connection acquisition and verifying pool pending wait is measured.
- Holding connections long with short queries to separate hold time from query time.
- Slowing DB queries to observe active connections, executor active count, and request latency.
- Setting executor worker count larger than pool size to observe workers waiting on the pool.
- Saturating the executor queue and verifying rejection/backpressure behavior.
- Saturating the connection pool and verifying acquisition timeouts.
- Timing out callers while letting workers continue; verifying cancellation/resource release semantics.
- Creating a Future.get() starvation scenario in tests to detect pool dependency cycles.
- Scaling replicas and verifying total connections never exceed the DB budget.
- Running bursts, steady-state, and recovery to verify wait/depth return to baseline.
- Verifying trace context propagation across executors and bounded cardinality of metric labels.

Use latches, fake clocks, test databases, and controllable connection pools for deterministic states. Do not use arbitrary sleeps as test synchronization mechanisms.

Fault injection should exhaust connection pools, prolong queries/transactions, stall workers after task pickup, and time out callers while workers remain active. Verify traces pinpoint the waited-on boundary, acquisition timeouts expire on schedule, connections return once operations stop, and retries do not form new wait cycles.

## 24. Operational Checklist

Before concluding requests are bottlenecked at executors or connection pools, confirm:
- Timestamps exist at request start, handler start, task enqueue/start, pool acquire/grant, query start/end, connection release, and response end.
- Trace context propagates across executors.
- Queue wait is separated from task processing time.
- Pool acquisition wait is separated from connection hold time and query duration.
- Executor queue, capacity, active, completed, and rejections are measured separately.
- Connection pool active, idle, pending, max, and acquisition timeouts are measured.
- Thread dumps correlate with executors/tasks/pools.
- Request deadlines propagate across layers.
- Timeouts actually stop operations or reconcile uncertain outcomes.
- Connections/transactions release under the right owner on every exception path.
- Total connection budget accounts for replicas and other clients.
- Executor concurrency aligns with downstream capacity.
- Backpressure is enforced at the saturating boundary.
- Tests exist for worker starvation, pool exhaustion, connection holds, retries, and cancellation.

The wait chain across requests, executors, and connection pools must be measured at each boundary. Executor queues show tasks lacking workers; pool pending shows workers or requests waiting for connections; connection hold time shows how long connections are held; query duration shows how long the database takes to execute. Combining measurements with traces and thread dumps pinpoints where resources are held, prevents blindly raising threads or connections, and guides targeted timeouts, concurrency limits, and backpressure.
