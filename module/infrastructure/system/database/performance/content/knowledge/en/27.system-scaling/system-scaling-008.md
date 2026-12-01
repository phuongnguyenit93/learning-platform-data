# Queue Management, Concurrency Limits, and Backpressure Under Overload

When requests arriving at a database exceed its processing capacity, wait times climb rapidly. Connection pools fill up, workers hold connections longer, queries queue behind one another, transactions contend for locks, and memory dedicated to waiting requests keeps growing. If the application keeps accepting more work or retries immediately on failure, overload can cascade from the database across the entire service.

Within **DATABASE_PERFORMANCE**, system scaling must rely on load measurement, execution plans, statistics, and data access mechanisms. Queue management, concurrency limits, and backpressure form the coordination layer that keeps active work within what the database can serve. Queues absorb short bursts; concurrency limits protect resources; backpressure signals upstream callers to slow down or reject work; and load shedding drops or defers expendable load.

This lesson explains how queues form, how to estimate service capacity, design bounded queues, throttle workers and connections, propagate backpressure across tiers, handle retries and circuit breakers, prioritize workloads, and verify behavior under overload.

## 1. When Do Queues Appear?

A database request typically passes through multiple layers:

~~~text
Client
  |
  v
API gateway / HTTP server
  |
  v
Application request queue
  |
  v
Worker / scheduler
  |
  v
Connection pool
  |
  v
Database admission / lock / execution
  |
  v
Storage and log
~~~

Each layer may maintain its own queue. A request can wait at the HTTP server, thread pool, semaphore, connection pool, database lock, or storage queue. Observing only one queue risks missing where wait time is actually accumulating.

For example, an API has 300 concurrent requests. The thread pool runs 100 requests while 200 wait. Among the 100 running requests, only 20 have acquired a connection; the remaining 80 are waiting on the connection pool. Meanwhile, the database may be executing only 15 queries concurrently with 5 waiting on locks. Total response time is the sum of multiple distinct waits.

### Queues Do Not Increase Capacity on Their Own

A queue holds work until a worker can process it. It smooths short bursts and decouples intake rate from execution rate. However, a queue does not add CPU, IOPS, log write bandwidth, or lock throughput to the database.

If the arrival rate continuously exceeds the service rate, an unbounded queue grows forever. An unbounded queue merely delays failure and usually converts overload into extreme latency, memory pressure, or widespread timeouts.

## 2. Fundamental Queueing Quantities

To control queues, distinguish:

- **Arrival rate (λ):** rate at which work arrives, usually requests/sec or jobs/sec.
- **Service rate (μ):** rate at which a worker or system completes work.
- **Concurrency (c):** number of items processed simultaneously.
- **Queue depth:** number of items waiting.
- **Queue wait time:** time an item sits in the queue before execution starts.
- **Service time:** time a worker spends actively processing the item.
- **End-to-end latency:** total time from request receipt to completion.
- **Utilization:** fraction of service capacity currently consumed.

With one worker having average service rate `μ`, stability requires the average arrival rate to stay below service capacity. With `c` identical workers, theoretical capacity approaches `c × μ`, though databases experience CPU, I/O, buffer, lock, and log contention, so capacity rarely scales linearly with workers.

### Little's Law

In a stable system:

~~~text
L = λ × W
~~~

Where:

- `L` is the average number of items in the system.
- `λ` is the average completion throughput.
- `W` is the average time an item spends in the system.

For the queue alone:

~~~text
Lq = λ × Wq
~~~

Where `Lq` is the average number of queued items and `Wq` is the average queue wait time.

For example, if a system completes 200 requests/sec and each request spends 0.25 seconds in the system on average, roughly 50 requests are active or waiting on average. This relationship describes steady-state behavior; it does not directly predict p99 or wait times during overload transients.

### Example: Queue Growth Under Overload

Suppose the database and application together sustain 800 jobs/sec, while upstream sends 1,000 jobs/sec. The excess 200 jobs/sec accumulates in the queue. If the queue has 2,000 free slots and no rejection policy, the queue fills in roughly 10 seconds:

~~~text
Arrival rate      = 1,000 jobs/sec
Completion rate   =   800 jobs/sec
Queue growth rate =   200 jobs/sec
Free capacity     = 2,000 jobs

Approx. time to fill = 2,000 / 200 = 10 seconds
~~~

Once the queue is full, the system must decide whether to reject, throttle upstream, persist to a durable queue, or shed load. Continuing to accept work merely pushes the problem to another tier.

## 3. Why Does Latency Spike Near Saturation?

When a system operates close to full capacity, minor fluctuations in processing time cause queues to grow. One slow query holds a connection longer; subsequent requests wait; timeouts and retries generate extra work; and active concurrency keeps climbing.

In many queueing systems, latency rises nonlinearly as utilization nears 100%. Running a database continuously at CPU or connection saturation leaves zero headroom for bursts, checkpoints, vacuuming, backups, cache misses, or anomalous queries.

### Averages Hide Tail Latency

Some requests finish quickly while others wait long periods on locks or I/O. The average may look acceptable even when p95/p99 violates the SLO.

Track:

- p50: typical experience.
- p95/p99: slow tail requests.
- Queue wait separately from service time.
- Connection acquisition time.
- Lock wait and I/O wait times.
- Timeout and rejection rates.

If service time stays flat while queue wait climbs, the bottleneck likely sits in admission or concurrency limits. If queue wait is low while service time climbs, investigate database execution, locks, CPU, I/O, or storage.

## 4. Bounded vs. Unbounded Queues

A queue must enforce explicit bounds on item count, total bytes, or estimated work cost.

### Unbounded Queues

Unbounded queues are easy to set up, yet they can:

- Hold excessive requests and objects on the heap.
- Worsen GC pauses and memory pressure.
- Stretch wait times until requests exceed their deadlines before even starting.
- Retain stale work that is no longer valuable.
- Mask the fact that arrival rate exceeds service rate.
- Prevent the system from recovering after overload.

### Bounded Queues

A bounded queue stops accepting work once it reaches capacity. When full, the system must enforce a policy:

- Reject immediately with a retryable error.
- Block the producer briefly if upstream can absorb backpressure.
- Persist to a durable queue if work is accepted for deferred processing.
- Shed or deprioritize non-essential work.
- Fall back to bounded synchronous handling if architecture allows.

No single policy fits every request type. Payment writes, emails, reports, and dashboard queries have very different data-loss tolerances, deadlines, and priorities.

### Bound Both Count and Size

100 tiny jobs and 100 jobs carrying 20 MB payloads consume vastly different memory. With large payloads, bound by bytes, batch size, row count, or estimated cost.

In database workloads, one job may read a single row while another scans millions. Queues should classify by job type and resource budget instead of treating all requests as equal cost.

## 5. Sizing Queue Capacity by Deadline and Service Capacity

Queue capacity should not be chosen simply to hold as many requests as possible. Tie queue limits to the maximum wait time the business tolerates.

An initial estimate:

~~~text
Target queue capacity
  ≈ processing throughput × max wait time
~~~

For example, if a system sustainably completes 500 jobs/sec and jobs can wait at most around 2 seconds, a queue size of 1,000 jobs is a reasonable starting point for testing. Tune the actual size based on bursts, service-time variance, worker count, and remaining request deadlines.

### Estimating Wait Time from Queue Depth

If 600 jobs sit ahead of a new job and the system completes 200 jobs/sec, rough wait time is about 3 seconds assuming no new arrivals, uniform service time, and homogeneous jobs. In reality, job costs vary and arrivals continue, so measure queue age and wait-time percentiles directly.

### Dropping Deadline-Expired Work

If a request has a 2-second deadline and has already waited 2 seconds in the queue, executing its query wastes database capacity. Pass the deadline or remaining time budget to workers; before starting execution, verify the request is still valid.

For durably accepted work such as payments or event delivery, never silently drop work simply because the client timed out. Maintain job status, idempotency, and outcome lookup mechanisms.

## 6. Concurrency Limits to Protect the Database

Concurrency is the number of operations allowed to execute simultaneously. Raising concurrency increases throughput up to a point; beyond that point, lock contention, context switching, memory consumption, connection pressure, and I/O queues climb.

### Why More Connections Do Not Mean More Throughput

Each connection consumes session state, memory, transaction context, and active work. If the database is already CPU- or storage-saturated, adding connections mostly increases the number of requests fighting for the same resources.

For workloads with hot keys, raising concurrency makes transactions wait on each other longer. Running 100 concurrent queries is not necessarily faster than running 30 selective queries with stable service times.

### Finding the Concurrency Limit via Benchmarks

Step concurrency across levels such as 4, 8, 16, 24, and 32 workers. At each step, record:

- Completed throughput.
- p50/p95/p99 service time.
- Queue wait and connection acquisition time.
- CPU, memory, IOPS, and storage latency.
- Lock waits, deadlocks, and transaction duration.
- Commit latency and log throughput.
- Timeout and error rates.

If adding workers barely raises throughput while latency and lock waits climb, you have passed the beneficial concurrency region.

### Limiting by Resource Type

A single request can consume connections, CPU, I/O, memory, and locks at once. Multiple limits may be needed:

- Total in-flight API requests.
- Active queries against the database.
- Concurrent write transactions.
- Heavy reports/scans.
- Bulk load or maintenance jobs.
- Per-tenant request limits.

A single global semaphore cannot protect every resource when workloads vary wildly in cost.

## 7. Connection Pools as Both Queues and Concurrency Limits

A connection pool reuses physical connections to avoid opening a new one per request. It defines a maximum size and typically queues or blocks callers when all connections are busy.

When the pool exhausts:

- Requests wait to borrow a connection.
- Connection acquisition time spikes.
- Request threads remain occupied without running SQL yet.
- Thread pools can fill up.
- Deadlines expire before queries even begin.

### Do Not Fix Pool Saturation by Immediately Enlarging the Pool

Before raising maximum pool size, check:

- How long are connections held?
- Are transactions opened too early or closed too late?
- Are slow queries or prolonged lock waits holding connections?
- Are there connection leaks or unclosed `ResultSet` objects?
- Are database CPU/I/O already saturated?
- Does throughput actually increase with a larger pool?

If the database only handles 40 concurrent queries efficiently, raising the pool from 40 to 200 can create 160 waiting sessions and worsen latency.

### Pool Configuration

Common parameters to configure:

- Maximum pool size.
- Minimum idle or maintained baseline connections.
- Connection acquisition timeout.
- Idle timeout and max lifetime.
- Leak detection or connection hold-time tracking.
- Validation/keepalive aligned with the environment.

Exact property names vary by pooling library. For instance, HikariCP exposes corresponding properties, though actual values must be tuned from database and application measurements.

### Keep Transactions Short

Acquire a connection right before database work, open transactions only when atomicity is needed, and commit/roll back and return the connection promptly. Never hold a connection while making HTTP calls, waiting on message brokers, or doing heavy CPU work unrelated to the database transaction.

## 8. Pre-Query Admission Control

Admission control decides whether work is allowed to start consuming resources. It ensures the database receives only as much work as fits its capacity and SLOs.

### Multi-Layer Control

Limits can be enforced at:

1. API gateway: rate limits per client or tenant.
2. Application: bounded executors and semaphores.
3. Workload scheduler: job limits by class.
4. Connection pool: concurrent connection cap.
5. Database: session limits, statement timeouts, resource groups, or workload management if supported by the engine.

Layers must coordinate. If the API admits 10,000 requests and lets all of them pile up at the connection pool, admission control was applied too late.

### Semaphore for Database Queries

A semaphore can cap how many queries enter the database access path concurrently:

~~~java
Semaphore databaseSlots = new Semaphore(24);

public Result loadOrder(long orderId) throws InterruptedException {
    if (!databaseSlots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceBusyException("Database capacity is busy");
    }

    try {
        return repository.loadOrder(orderId);
    } finally {
        databaseSlots.release();
    }
}
~~~

This example caps concurrency at 24 operations and waits at most 100 ms for a slot. These numbers are illustrative and must come from benchmarks. Always release the semaphore in `finally` so exceptions do not leak slots.

If a repository runs multiple queries in parallel for one request, account for total effective concurrency. One request fanning out into 10 queries consumes 10 slots, not one.

### Align Timeouts with Deadlines

Admission wait, connection acquisition wait, and SQL execution time must fit inside the overall request deadline. Example:

~~~text
Total request deadline:       2,000 ms
Max admission wait:             100 ms
Max connection wait:            200 ms
Max SQL execution:            1,300 ms
Serialize/response buffer:      400 ms
~~~

This is an illustrative budget split. Never configure independent layer timeouts that exceed the overall deadline. Once remaining time runs out, do not launch a new query.

## 9. What Is Backpressure?

Backpressure is a mechanism signaling that a component is processing slowly or out of capacity so the upstream component slows down, stops sending, or sends only on demand.

~~~text
Producer
   |
   | submit work
   v
Bounded queue
   |
   v
Worker pool
   |
   v
Database capacity
   |
   +----> Queue full / service slow
              |
              v
       Backpressure signal
              |
              v
     Producer slows down or stops
~~~

Backpressure works well when producers and consumers cooperate. For example, if an ETL pipeline reads from a source and writes to a database that sustains only 5,000 rows/sec, ETL should throttle reads or shrink in-flight batches instead of buffering endlessly in memory.

### Synchronous vs. Asynchronous Backpressure

- **Synchronous blocking:** the producer blocks until space opens in the queue. Suitable only when producer threads can block without exhausting upstream resources.
- **Non-blocking rejection:** the producer receives a queue-full signal and chooses controlled retry or error return.
- **Reactive demand:** the consumer requests a specific item count; the producer emits only according to demand.
- **Broker flow control:** a message broker caps in-flight messages or consumers pull via credits/prefetch limits.

Not every API thread can block. Blocking an event-loop thread or HTTP acceptor can freeze the entire service. In reactive architectures, use backpressure-aware operators and schedulers rather than arbitrary blocking.

### Backpressure Must Propagate Across Layers

If the database slows down while the application accepts unlimited requests, pressure merely shifts into connection waits or thread waits. Propagate signals backward from database capacity to workers, from workers to queues, and onward to producers or clients.

A limit at the final tier alone fails if upstream tiers still accumulate massive payloads or blocked threads.

## 10. Policies When a Queue Is Full

When a queue reaches its limit, the system needs deterministic behavior rather than letting each component improvise.

| Policy | Behavior | Suitable When |
|---|---|---|
| Reject fast | Reject immediately | Synchronous requests that callers can retry later |
| Timed wait | Wait up to a bounded interval | Producers tolerate brief waits |
| Durable enqueue | Persist to a durable broker | Work is accepted for deferred processing |
| Shed low priority | Drop or defer less critical work | Service degradation is acceptable |
| Coalesce | Merge equivalent pending items | Only the latest state matters |
| Replace stale work | Replace older job with newer job | Cache refreshes or snapshot rebuilds |

### Reject Fast

For synchronous APIs, return `429` when a client exceeds its quota or `503` when the service lacks temporary capacity. Include `Retry-After` if a sensible wait estimate exists. Never return a tiny fixed retry interval that makes all clients stampede back together.

### Durable Enqueue

If the system responds that a job was accepted, the message must be persisted durably per its advertised guarantee. An in-process RAM queue does not survive process restarts.

With durable queues, define message acknowledgements, retries, visibility timeouts, dead-letter queues, retention, and idempotency. Even durable queues can still exhaust storage or accumulate backlogs beyond business deadlines.

### Coalescing and Replacing Stale Work

A dashboard needing only the latest cached summary per tenant can coalesce multiple refresh requests into one job. If 100 refresh requests for tenant A are queued, running only the newest job suffices instead of running all 100.

Never coalesce writes with distinct business effects, such as payments, unless business logic explicitly defines merging rules.

## 11. Load Shedding and Graceful Degradation

Load shedding intentionally reduces or drops part of the workload when the system cannot serve all requests within SLOs.

Examples:

- Deferring large reports.
- Rejecting non-urgent export queries.
- Serving slightly stale cached data for dashboards.
- Lowering summary refresh frequency.
- Disabling optional recommendations or secondary statistics.
- Capping ad hoc queries.
- Prioritizing core writes and transaction-critical queries.

### Classify Work Before Overload Hits

Define upfront:

- Work that must complete.
- Work that can be deferred.
- Work that can serve cached/stale results.
- Work that can be coalesced or dropped.
- Work to reject so clients retry later.

Do not wait until the database is saturated to decide what can be dropped. Policies must be agreed upon with business stakeholders and made observable.

### Never Silently Drop Confirmed Writes

If an API returned success or acknowledged durable message receipt, the system must uphold those semantics. Never discard critical write transactions from a queue without error states, reconciliation, or clear notifications.

## 12. Fairness and Workload Isolation

One tenant sending a flood of queries can occupy the entire queue and connection pool. One heavy report can slow down order-lookup queries.

### Per-Tenant Limits

Enforce quotas per tenant, API key, or customer tier—for instance, capping each tenant at 10 active queries and 100 queued jobs while the overall system cap is higher.

Per-tenant quotas stop one tenant from monopolizing resources, though vastly different tenant sizes must be considered. Weighted quotas by tier or contracted capacity can help.

### Workload Classes

Classify workloads:

- Interactive OLTP: short queries needing low latency.
- Transactional writes: writes requiring durability.
- Background jobs: can tolerate waiting.
- Analytics/reporting: long, read-heavy queries.
- Maintenance: vacuum, analyze, index rebuilds, backups.
- Administrative: operational actions needing separate controls.

Separate pools or queues can serve these classes. Remember that all pools still share the database's CPU, memory, I/O, and locks; combined concurrency must stay within overall capacity.

### Fair Scheduling

Simple FIFO allows a long job to block many short jobs behind it. Strict priority can starve low-priority jobs indefinitely. Options include:

- FIFO within each class.
- Weighted fair queueing.
- Round-robin across tenants.
- Aging: gradually raising priority as wait time grows.
- Deadline scheduling for time-bounded work.
- Concurrency caps on heavy jobs.

Pick policies matching latency and fairness goals, and track queue age per class.

## 13. Bulkheads: Stopping One Workload from Sinking Everything

Bulkheads partition resources into semi-independent compartments. If large reports slow down, they are prevented from exhausting workers or connections reserved for interactive transactions.

Example:

~~~text
Application
   |
   +-- Interactive queue --> 20 slots ----+
   |                                      |
   +-- Write queue -------> 12 slots -----+--> Shared database
   |                                      |
   +-- Report queue ------>  2 slots -----+
   |
   +-- Maintenance queue ->  1 slot ------+
~~~

Numbers are illustrative. Total slots must be benchmarked and may sit below the raw connection pool limit. The goal is capping each class and protecting capacity for critical workloads.

### Bulkheads Do Not Create New Resources

Separate pools still contend for the same database's CPU, I/O, buffers, locks, and logs. Bulkheads enforce quotas and fairness; they do not increase physical throughput.

### Watch Out for Too Many Separate Pools

Each pool can hold idle connections or push total connections past database limits. Sum maximum connections across all service instances, job workers, and admin tools.

With 10 application instances each configured with a 30-connection pool, that application alone can open up to 300 database connections. Calculate across the whole topology, not just one process config.

## 14. Retry Storms and Controlling Retries

When the database overloads or times out, clients may retry. If all clients retry immediately, retry traffic piles onto existing traffic and creates a retry storm.

For example, 1,000 simultaneous failures each retrying 3 times immediately can unleash 3,000 extra calls in a tiny window.

### Exponential Backoff and Jitter

Wait intervals grow with attempt count:

~~~text
delay = min(max_delay, base_delay × 2^attempt) + jitter
~~~

Jitter spreads retries across time so clients do not resend in lockstep. Cap total retry duration and attempt counts.

### Retry Budgets

A service can cap the ratio of retry requests relative to fresh requests. Once the retry budget is spent, fail fast instead of amplifying load.

### Retry Only Appropriate Errors

Consider retrying classified transient errors such as deadlock victims or verified connection resets, while checking whether the transaction rolled back or committed. Never blindly retry:

- Syntax or constraint errors.
- Invalid input errors.
- Deadline-expired requests.
- Databases signaling sustained overload.
- Ambiguous commit outcomes without idempotency.

### Idempotency and Duplicate Prevention

For writes, clients can supply an idempotency key. The database persists the key alongside the outcome inside the transaction; on duplicate submission, the application returns the recorded outcome instead of re-applying side effects.

For asynchronous jobs, use message IDs or business keys to deduplicate. At-least-once delivery can deliver a message more than once; consumers must be idempotent.

## 15. Circuit Breakers and Timeouts

A circuit breaker stops the application from repeatedly calling a consistently failing dependency. It typically has these states:

~~~text
CLOSED
  |
  | errors exceed threshold
  v
OPEN
  |
  | cooldown expires
  v
HALF-OPEN
  |
  +-- probe succeeds --> CLOSED
  |
  +-- probe fails -----> OPEN
~~~

While `OPEN`, requests fail fast or route to fallback. `HALF-OPEN` permits only a small number of probes to test whether the dependency has recovered.

### Circuit Breakers Do Not Replace Admission Control

Circuit breakers react to dependency errors or high latency. Admission control bounds load *before* the dependency saturates. Both are needed when systems face bursts and failures.

### Ordered Timeouts

The overall request deadline should exceed component timeouts while still leaving room for response serialization and cleanup. Example:

- Short admission wait timeout.
- Connection acquisition timeout shorter than remaining time.
- Statement/query timeout bound to remaining deadline.
- Network timeouts aligned with driver and infrastructure.
- Budget reserved for transaction rollback/cleanup.

When a client times out, the server may still keep running the query unless cancellation is propagated and handled promptly. Verify that queries actually cancel, transactions roll back, and connections return cleanly.

## 16. Batching and Write-Rate Throttling

Batching reduces round trips and per-operation overhead for many small writes. However, overly large batches lengthen transactions, hold locks longer, and create log bursts.

A write pipeline should bound:

- In-flight batch count.
- Rows or bytes per batch.
- Maximum transaction duration.
- Concurrent writer workers.
- Enqueue rate and commit rate.
- Retry counts.

If queues keep growing even with all workers busy, do not blindly keep increasing batch size. Determine whether the database is constrained by logs, locks, CPU, I/O, or execution plans.

### Adaptive Batching

Batch size can adjust based on signals:

- When commit latency, lock waits, and queues stay low and stable, raise batch size in small steps.
- When transaction duration, log backlog, or p99 climbs, shrink batch size.
- When the database saturates, reduce worker count before ever adding concurrency.
- When queues near full, stop admitting non-urgent jobs.

Maintain clear min/max bounds and avoid rapid adjustments that cause oscillation.

## 17. Durable Queues for Asynchronous Database Work

A durable queue fits work that tolerates deferred execution, such as notifications, report generation, file imports, or data synchronization.

Typical flow:

~~~text
Request
  |
  v
Write job to durable queue
  |
  v
Return accepted + job id
  |
  v
Worker picks up job
  |
  v
Execute database transaction
  |
  v
Commit result
  |
  v
Ack message
~~~

### Ack After Commit

If a worker acknowledges a message before the database transaction commits, the process can crash after acking and lose the job even though nothing was saved.

A common safe pattern is committing database changes first and then acknowledging the message. If the worker crashes after commit and before ack, the message may be redelivered; therefore, consumers must be idempotent so re-execution does not duplicate effects.

### Transactional Outbox

When a transaction must both update the database and emit a message, write business changes and an outbox record inside the same database transaction. A publisher reads the outbox and sends messages post-commit. This avoids committing to the database without ever emitting the message if a crash occurs in between.

Outboxes still require handling duplicate sends, checkpoints, and cleanup of sent records. Consumers still require idempotency.

### Queue Backlog and Retention

Durable queues need capacity limits, message age bounds, and dead-letter policies. If backlog exceeds business SLAs, alert, halt new intake, or scale downstream capacity safely.

## 18. Observing Queues and the Database Together

Queue depth alone cannot diagnose system health. A queue of 100 jobs at a service rate of 1,000 jobs/sec may be fine; a queue of 20 jobs each waiting 10 minutes is an incident.

### Queue Metrics

- Current queue depth.
- Enqueue rate and dequeue/completion rate.
- Oldest message age.
- Queue wait p50/p95/p99.
- Active running jobs.
- Rejected, timed-out, and expired jobs.
- Retry counts and dead-letter counts.
- Payload bytes or estimated work units.
- Backlog per tenant and workload class.

### Worker and Pool Metrics

- Active/idle workers.
- Executor queue depth and rejected tasks.
- Active semaphore slots.
- Connection pool active/idle/pending counts.
- Connection acquisition latency.
- Connection hold duration.
- Transaction duration.
- Batch size and commit latency.

### Database Metrics

- Active sessions and running statements.
- CPU, memory, and buffer/cache pressure.
- IOPS, throughput, and storage latency.
- Lock waits, deadlocks, and wait events.
- Query p95/p99, rows examined, and logical reads.
- WAL/redo/log generation and flush latency.
- Temp spills and sort/hash spills.
- Replication lag.
- Checkpoint/vacuum/maintenance activity.

### Correlating Traces Across Tiers

Every request/job should carry a correlation ID or trace ID. Record timestamps at enqueue, dequeue, connection acquired, query started, query finished, commit, and response. You can then decompose:

~~~text
End-to-end latency
  = ingress wait
  + application queue wait
  + connection pool wait
  + database lock/execution wait
  + result transfer
  + application processing
~~~

Phases can overlap in parallel pipelines, so this breakdown describes a typical sequential flow. Real tracing must use consistent spans and clocks/timestamps.

## 19. Engine-Specific Observability Tools

### PostgreSQL

Start with:

- `pg_stat_activity` for sessions, queries, and wait events.
- `pg_locks` for locks and wait graphs.
- `pg_stat_statements` for per-fingerprint query stats if enabled.
- Version-appropriate I/O and WAL views.
- `EXPLAIN (ANALYZE, BUFFERS)` to inspect data access.

Example query to find active or waiting sessions:

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY query_start;
~~~

Do not use query text to collect sensitive data outside logging policy. The view shows sessions waiting on locks, I/O, or other events depending on state and version.

### MySQL InnoDB

Use:

- Performance Schema for statements, waits, file I/O, and locks.
- `sys` schema for summary views.
- `SHOW ENGINE INNODB STATUS` for transactions, deadlocks, and InnoDB state.
- Connection/thread metrics and replication status.
- Slow query log or statement digests to locate expensive queries.

Cross-check connection pool waits against live server sessions. Many requests stuck waiting on an application pool will not appear as running queries inside the database.

### SQL Server

Use:

- DMVs such as `sys.dm_exec_requests` and `sys.dm_os_waiting_tasks`.
- Wait statistics to identify contended resource categories.
- Query Store to track plans and runtime stats.
- Extended Events for deadlocks, timeouts, and key events.
- Connection/session metrics and Resource Governor if configured.

DMV counters are often cumulative; sample deltas over intervals and correlate with load spikes.

## 20. Example: Designing an Import Pipeline

A service accepts import files containing 500,000 rows. Processing everything synchronously inside the API request holds connections too long and times out clients. An asynchronous design uses queues and workers:

1. API validates format and access permissions.
2. Stores the file in object storage.
3. Writes job metadata into a durable queue.
4. Returns a job ID for client status polling.
5. Worker fetches the job and splits it into chunks.
6. Worker uses concurrency limits to write to the database.
7. Each chunk commits in its own transaction if business rules permit.
8. Checkpoints are written inside the same transaction as each chunk's data.
9. On transient errors, retry with backoff and idempotency.
10. When queue backlog grows, throttle producers or reject new jobs.
11. Upon completion, record final status and emit a completion event.

### Worker Limits

If the database sustains 12 concurrent write batches within target latency, set worker limits at or below that after counting all instances. With 4 instances, each instance cannot independently run 12 workers without creating 48 concurrent batches.

### Do Not Hold One Transaction Across the Entire Import

Keep each chunk's transaction short with an explicit checkpoint. If business rules require all-or-nothing visibility, use staging/publish tables or another mechanism rather than holding one giant transaction. Never alter business semantics solely to shorten a queue.

### Handling Duplicate Jobs

Use `(job_id, chunk_key)` to check whether a chunk already completed. If a worker crashes after commit and before ack, redelivery checks the checkpoint and avoids re-applying cumulative effects.

## 21. Overload Scenarios and Appropriate Responses

| Symptom | Likely Cause | Initial Response |
|---|---|---|
| Both queue depth and oldest age climbing | Arrival rate exceeds service rate | Throttle intake, reject fast, or add verified capacity |
| Pool pending rising while DB active is low | Connection leaks, tiny pool, or connections held outside queries | Measure hold time, check leaks and transaction scope |
| DB active high, CPU near saturation | Query/CPU capacity limit | Cap concurrency, tune plans, shed secondary workloads |
| Lock waits and deadlocks rising | Data contention or long transactions | Reduce writer concurrency, shorten transactions, standardize lock order |
| Log flush latency rising | Log storage or commit pressure | Cap batch/write rates, inspect storage and durability path |
| Temp spills rising | Sorts/hashes exceeding memory grants | Shrink inputs, fix stats/plans, cap report concurrency |
| Retry rate spiking | Timeouts or transient failures | Enforce retry budgets, backoff/jitter, circuit breakers |
| Queue full while DB sits idle | Worker/pool bottleneck or misconfiguration | Check worker health, pool settings, and app-tier limits |
| Queue low while latency is high | High service time or downstream waits | Inspect traces, wait events, and execution plans |

Never apply the same reflex to every symptom. For example, adding workers during high lock waits worsens contention; shrinking batch sizes when commit latency stems from network RTT increases commit frequency.

## 22. Adaptive Concurrency Control

A controller can dynamically adjust worker counts based on throughput, latency, and saturation. A common approach increases concurrency gradually while headroom exists and cuts sharply when overload signals appear.

### Signals to Raise Concurrency

- Queue age creeps up while DB CPU/I/O still has headroom.
- Throughput rises as workers are added.
- p95/p99 remains within SLO.
- Lock waits and commit latency stay stable.
- Connection pool still has capacity.

### Signals to Lower Concurrency

- p95/p99 stays above SLO.
- Lock waits, deadlocks, or timeouts climb.
- Database CPU or I/O hits limits.
- Commit latency or replication lag increases.
- Queue wait rises without throughput improving.

### Avoiding Oscillation

- Use sufficiently long observation windows.
- Increase in small steps.
- Decrease faster than increasing under overload.
- Enforce min/max bounds and cooldowns.
- Apply hysteresis to avoid flapping around a threshold.
- Never let an autoscaler look solely at queue depth while ignoring database saturation.

Adding workers may shrink a queue for a few seconds while overloading the DB and crashing the service rate. Controllers must optimize completed throughput within target latency, not worker count.

## 23. Benchmarking and Overload Testing

Systems must be tested under steady load, bursts, and sustained overload.

### Test Scenarios

1. **Steady load:** constant arrival rate below capacity.
2. **Burst:** sudden short-term spike in requests.
3. **Sustained overload:** arrival rate above service rate for a controlled interval.
4. **Slow database:** artificially elevate query latency or constrain downstream capacity in staging.
5. **Lock contention:** many workers updating the same key set.
6. **Connection pool exhaustion:** intentionally hold connections in test environments.
7. **Recovery:** drop load after overload and measure queue drain time.
8. **Worker failure:** kill workers mid-job to verify redelivery and idempotency.

### Success Metrics

- Completed throughput and error rate.
- End-to-end p50/p95/p99 latency.
- Queue wait and oldest item age.
- Peak queue depth and drain duration.
- Connection acquisition time.
- Database CPU, I/O, lock waits, and commit latency.
- Retries and duplicates prevented.
- Rejected/shed work broken down by class.
- Zero loss of durably acknowledged jobs.
- Database returns to baseline after bursts end.

### Verifying Recovery After Load Drops

A queue can remain large even after arrival rate falls. Measure the net drain rate:

~~~text
Queue drain rate = completion rate - arrival rate
~~~

If completion is 800 jobs/sec and arrival drops to 500 jobs/sec, backlog shrinks at roughly 300 jobs/sec under steady conditions. If the database stays sluggish from cold caches, vacuum backlogs, or log pressure, drain time can take longer than expected.

## 24. Common Mistakes

- **Using unbounded queues:** converts backlogs into memory exhaustion and uncontrolled latency.
- **Assuming queues make the database faster:** queues only schedule when work runs.
- **Limiting only connections:** requests still pile up in HTTP threads or worker queues.
- **Growing pool size when the DB is already saturated:** increases active sessions and contention.
- **Adding workers just to shrink a backlog:** can drive down the database's effective service rate.
- **Blocking event loops or HTTP acceptors:** freezes the entire service's ability to accept requests.
- **Lacking a queue-full policy:** overload behavior becomes unpredictable.
- **Retrying immediately on timeout:** triggers retry storms.
- **Unbounded retries:** keeps load elevated and prolongs outages.
- **Omitting idempotency:** retries or redeliveries cause duplicate writes.
- **Acking messages before commit:** loses jobs if workers crash mid-flight.
- **Measuring only queue depth:** misses queue age, wait time, and service rate.
- **Measuring only CPU:** misses locks, log flushes, storage, and pool waits.
- **Letting reports share OLTP connection pools:** long queries degrade short transactions.
- **Autoscaling workers purely on backlog without a DB cap:** scaling the app tier can take down the database.
- **Using independent timeouts at every layer:** queries keep running after clients have already given up.
- **Dropping confirmed work:** violates business semantics and causes data loss.
- **Skipping recovery tests:** queues run fine normally yet fail to drain after an incident.

## 25. Queue and Backpressure Design Checklist

Before taking a database workload to production, verify:

- Arrival rate, service rate, and concurrency capacity have been benchmarked.
- Queues are bounded by item count and/or bytes.
- Queue capacity aligns with deadlines and maximum tolerable wait times.
- Metrics track queue depth, oldest age, enqueue/dequeue rates, and wait times.
- Admission control runs before acquiring connections.
- Connection pools enforce explicit max sizes and acquisition timeouts.
- Total connections across all instances fit within the database's budget.
- Interactive, write, report, and maintenance workloads have appropriate caps.
- Per-tenant fairness or quotas exist where needed.
- Backpressure propagates upstream to producers/callers.
- Queue-full handling explicitly defines reject, timed wait, durable enqueue, or shedding.
- Deadline-expired work is handled per business semantics.
- Retries enforce caps, backoff, jitter, and retry budgets.
- Writes use idempotency keys or deduplication mechanisms.
- Messages are acknowledged only after database changes commit per design.
- Timeouts are budgeted inside the overall request deadline.
- Circuit breakers and fallbacks have clear behavior.
- Load shedding protects critical traffic by dropping/deferring low-priority work.
- Worker autoscaling respects the database concurrency cap.
- Dashboards combine queues, pools, DB waits, CPU, I/O, and latency.
- Bursts, sustained overload, slow dependencies, and recovery have been tested.

## Conclusion

Queue management, concurrency limits, and backpressure keep database systems predictable under rising load. Bounded queues absorb brief bursts; admission control keeps active work within capacity; backpressure signals upstream callers to slow down; load shedding protects critical transactions; and retries, circuit breakers, and idempotency support controlled recovery.

Measure arrival rate, service rate, queue wait, oldest age, connection acquisition, transaction duration, and database wait events together. Pick concurrency via benchmarks, size queues by deadlines, segregate workloads by priority, and test both overload and backlog draining. A well-scaled system maintains steady completion throughput, keeps tail latency within SLO, and prevents overload at one tier from cascading into a service-wide outage.
