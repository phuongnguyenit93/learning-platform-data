# Evaluating Queues, Concurrency, and Overload Signals

A **NoSQL Database** query taking 800 ms does not necessarily mean the database needed 800 ms to read data. The request may have **waited 500 ms in a Java queue**, waited another 250 ms to acquire a connection, and then executed the query in 50 ms. If you only look at "database latency" on an HTTP chart without separating the stages, the operations team might add indexes, scale replicas, or increase timeouts without fixing the actual bottleneck.

Example of a Product read path:

~~~text
20,000 HTTP requests/s arrive at API
   -> Executor queue grows longer
   -> Java driver connection pool checkout wait
   -> NoSQL coordinator/server saturating CPU/IO
   -> Some requests time out and are retried
   -> Retries generate more requests, queue grows even longer
~~~

This is an **overload amplification loop**. When incoming traffic exceeds sustainable processing rate, queues accumulate, tail latency rises, and retry mechanisms can cause the system to collapse even when each individual query is inherently fast.

This lesson belongs to the **Observability and Diagnosis** chapter of **NoSQL Database**, focusing on how to identify where queues reside, measure arrival/completion rates, concurrency, and resource utilization; distinguish queue wait from service time; detect overload before error rates explode; and use backpressure, bounded queues, admission control, and retry limits to protect both availability and correctness.

> **Principle:** Do not evaluate a database solely by "QPS" or "80% CPU." Observe **arrival rate, completion rate, queued request count, oldest request age, per-layer wait times, p95/p99, error counts, and resource health** over the same time window.

## 1. Core Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Arrival rate** | Number of work items arriving at a layer per second | 5,000 GET/s into API |
| **Service rate** | Rate at which a worker/server completes work when supplied | 200 queries/s/worker under assumptions |
| **Throughput** | Actual rate of completed work items | 4,800 successful reads/s |
| **Concurrency** | Number of work items simultaneously present or being processed in the measurement scope | 150 in-flight operations |
| **Queue depth** | Number of waiting items not yet picked up for processing in that queue | 1,200 queued tasks |
| **Queue wait** | Time from entering the queue until service begins | 300 ms |
| **Service time** | Time a processing unit spends executing the work within the measurement boundary | 25 ms |
| **Response time** | Total waiting and processing time within scope | 325 ms |
| **Utilization** | Fraction of resource capacity busy according to the measurement model | CPU or active worker ratio |
| **Backlog age** | Age of unfinished work, often more important than queue size alone | Oldest event 8 minutes old |
| **Saturation** | Processing capacity/queue/resource hitting a threshold that causes waiting/rejection | Pool exhausted, disk queue growing |

These terms are not completely synonymous. **Concurrency** counts work currently present; **parallelism** counts work genuinely executing simultaneously on resources. A server with 1,000 in-flight requests might have only 16 database connections actively executing.

## 2. Diagram of Queues Along the Request Path

~~~mermaid
flowchart TD
  Client["Client / upstream API"] --> Edge["Gateway rate limit / pending"]
  Edge --> Http["Java HTTP worker / event loop"]
  Http --> Local["Java executor / semaphore queue"]
  Local --> Pool["NoSQL driver pool wait"]
  Pool --> Net["Network and server selection"]
  Net --> Server["NoSQL request admission / scheduler"]
  Server --> Disk["CPU, index, cache, disk IO"]
  Server --> Repl["Replication / consistency wait"]
  Disk --> Result["Database response"]
  Repl --> Result
  Result --> Http
  Http --> Client
~~~

A single request can wait at multiple points. Two requests hitting the same endpoint—where one is a cache hit and the other is a cross-shard transaction—take completely different branches.

Layers to observe separately:

1. Gateway/API queue.
2. Java executor, virtual-thread, or event-loop scheduling.
3. Application concurrency limiter.
4. Driver connection checkout/pending acquire.
5. Socket/network/server selection.
6. Database accept/admission, coordinator, and scheduler.
7. CPU/IO/index query execution.
8. Replication/quorum/transaction coordination.
9. Post-commit asynchronous channels: events, outbox, CDC, search indexing.

Do not sum all queue depths into a single "total queue" metric and treat it as unique requests: the same request can pass sequentially through multiple queues.

## 3. Queue Wait Differs from Execution Time

A simple decomposition:

\[
T_{\text{response}} =
T_{\text{app wait}} +
T_{\text{pool wait}} +
T_{\text{network}} +
T_{\text{database}} +
T_{\text{serialization}} +
T_{\text{other}}
\]

This is a **logical serialization** model to pinpoint bottlenecks; async/pipelining can overlap stages, so simple addition is only exact when boundaries and spans are defined to be non-overlapping.

Example:

~~~text
HTTP total              620 ms
  Auth/business code      10 ms
  Worker queue           180 ms
  Connection checkout    250 ms
  Driver + DB RTT        170 ms
  Serialize response      10 ms
~~~

If the database server alone shows 35 ms of query execution, you still must account for the remaining wait across the driver, network, and application.

## 4. Queues and Arrival/Departure Rates

Notation:

- \(\lambda\): arrival rate, jobs/s.
- \(\mu\): service capacity of a single server/worker under the appropriate model.
- \(c\): number of servers/workers genuinely able to execute in parallel.
- \(Q(t)\): number of waiting jobs at time \(t\).

Intuitive approximation:

\[
\frac{dQ}{dt}\approx\lambda-\text{departure rate}
\]

When \(\lambda\) persistently exceeds sustainable processing rate, the queue grows. When \(\lambda\) is lower, the queue has a chance to drain. However, deadlines, cancellations, retries, and load shedding can remove work from the queue **without succeeding**, so every outcome must be measured.

## 5. Backlog Accumulation Example

Assume:

~~~text
Incoming jobs:    1,500/s
Completed jobs:   1,200/s
Difference:         300/s
Duration:          60 s
~~~

Without rejections/cancellations and assuming capacity permits:

\[
\Delta Q\approx(1500-1200)\times60=18{,}000
\]

The queue grows by roughly 18,000 jobs in one minute. This is not a steady state.

A dashboard that only plots `throughput = 1,200/s` might look fine; charts of **queue depth slope** and **oldest wait** reveal that the system is accumulating growing work debt.

## 6. Little's Law

In a relatively stable system with consistent boundaries and sampling:

\[
L=\lambda W
\]

Where:

- \(L\): average number of work items present in the system.
- \(\lambda\): effective throughput/arrival rate of the steady-state system.
- \(W\): average time spent in the system.

For example, 2,000 completed requests/s with a mean response time of 50 ms:

\[
L=2000\times0.050=100
\]

On average, roughly 100 requests are in scope.

**Do not apply Little's Law carelessly during prolonged overload where queues are accumulating** without accounting for completions, cancellations, or dropped jobs. Nor does it directly yield p99 from the mean.

## 7. Little's Law for the Queue Alone

If measuring only **waiting** work, you can use:

\[
L_q = \lambda W_q
\]

with the same steady-state requirement and an appropriate definition of jobs/queue.

Example:

~~~text
Effective arrival/completion = 1,000/s
Mean queue wait = 80 ms
Estimated mean queue length = 80 jobs
~~~

Because:

\[
L_q\approx1000\times0.08=80
\]

If the dashboard measures ~800 actual queued jobs over the same scope/window, check for **measurement mismatch, non-steady state, hidden requests, or queue time estimation issues** rather than assuming the formula is broken.

## 8. Utilization Is Not Percentage of Peak QPS

For a resource with modeled capacity:

\[
\rho=\frac{\lambda}{c\mu}
\]

For example, 8 workers each serving 100 jobs/s sustainably, arrival 720/s:

\[
\rho=720/(8\times100)=0.90
\]

However, "90% utilization" in the model is not the same as **90% CPU**: a DB can bottleneck on disk IO at 40% CPU, bottleneck on network at 20% CPU, or suffer transaction lock contention even while worker threads sit idle.

Do not look for a universal threshold like "CPU is below 100% so the database is not overloaded."

## 9. M/M/1: Intuition Near Saturation

In an idealized M/M/1 model with Poisson arrivals, exponential service times, one server, an infinite queue, and \(\lambda<\mu\):

\[
E[W]=\frac{1}{\mu-\lambda}
\]

This is the **mean time in the system** (queue + service).

Suppose service capacity \(\mu=100\) jobs/s:

| Arrival \(\lambda\) | Utilization | Modeled Mean System Time |
|---|---:|---:|
| 50/s | 50% | 20 ms |
| 80/s | 80% | 50 ms |
| 90/s | 90% | 100 ms |
| 95/s | 95% | 200 ms |
| 99/s | 99% | 1,000 ms |

Even though service time when idle is only 10 ms, total time rises sharply near capacity.

**Do not use M/M/1 as an exact predictor for MongoDB/Cassandra/DynamoDB**: real systems have multiple servers, caches, batching, non-Poisson arrivals, bounded queues, timeouts, heterogeneous queries, and load balancing.

## 10. Why Does p99 Rise Before Throughput Drops?

When a system approaches its limit:

- A slow request holds a connection longer.
- Subsequent requests must wait in line.
- Only some requests hit deep queues.
- Mean latency may barely move yet.
- p95/p99 climb rapidly.
- Past a threshold, timeouts/rejections spike.
- Successful throughput can plateau or drop.

Diagram:

~~~text
Load increases →
Latency:
  p50       ___----__
  p95       ____------________
  p99       _________/^^^^^^^^
Throughput:
  grows -> flatten -> possibly degrades
Queue:
  low   -> rising  -> unbounded without controls
~~~

These curves illustrate trends only; empirical shapes depend on workload and engine.

## 11. Finding the System's "Knee"

A useful way to determine capacity:

1. Keep offered rate low and measure steady-state.
2. Increase in small steps.
3. At each step, wait for stabilization or explicitly record instability.
4. Measure p99, successful RPS, errors, queue depth, resource saturation, and lag.
5. Find the point where **p99 breaches SLO, queues/backlogs stop draining, or errors rise**.
6. Pick an operating point with headroom below the knee.
7. Re-validate under bursts, key skew, and node failures.

Maximum QPS right at 100% CPU with uncontrolled p99 **is not sustainable production capacity**.

## 12. Three USE Signals: Utilization, Saturation, Errors

For each resource, ask three questions:

- **Utilization:** how busy is the resource?
- **Saturation:** is work waiting or being refused admission?
- **Errors:** how is the resource failing?

Examples:

| Resource | Utilization | Saturation | Errors |
|---|---|---|---|
| Java worker pool | Active threads / max | Queue depth, queue age | RejectedExecution |
| NoSQL connection pool | Checked-out / max | Pending checkout, wait time | Pool checkout timeout |
| DB CPU | CPU busy | Run queue / scheduler wait | Operation timeouts |
| Storage | IO utilization | Device queue, fsync wait | IO errors |
| Kafka consumer | Busy processing fraction | Consumer lag, oldest age | Failed retries, DLQ |
| DynamoDB table | Consumed capacity/throttle signals | Request throttling/backoff | Throttling exceptions |
| Redis | Ops/sec, CPU, network | Pending commands, client buffers | TIMEOUT/OOM/connection errors |

No single API exists for every row; some metrics may be unavailable on managed services. When direct metrics are absent, use latency, throughput, and queue age as correlated indicators without **claiming unverified root causes**.

## 13. Golden Signals at the API

Alongside USE, observe:

- **Latency** p50/p95/p99 and deadline violations.
- **Traffic** incoming/eligible RPS and sizes.
- **Errors** 4xx business rejections, 5xx, timeouts, retries.
- **Saturation** in-flight count, queue depth, pool wait, DB resource pressure.

Because a timeout can occur at the gateway before the database ever sees the request, collect both **client-observed latency** and **server metrics** on the same timeline.

## 14. Which Queues Should Not Be Combined?

| Queue | Unit | Owner | Action When Too Long |
|---|---|---|---|
| HTTP pending | HTTP requests | Gateway/server | Admission/rate limit |
| Java executor | Tasks | Application | Bounded queue/concurrency |
| Driver pool checkout | Callers waiting for connection | Driver | Find slow queries, pool sizing |
| DB server scheduler | Accepted operations | Database | Query plan/capacity/locks |
| Disk device | IO operations/bytes | Storage | Index/IO/instance |
| Replication apply | Log positions/bytes/time lag | Database replicas | Catch-up/capacity |
| Kafka/CDC | Records/partitions/oldest age | Stream consumer | Consumer scale/backpressure |
| Search indexing | Documents/tasks | Search engine | Bulk/reindex tuning |
| Retry queue | Attempts/backoff jobs | Client/worker | Retry budget/error triage |

A Kafka backlog of 1 million records does not mean 1 million HTTP requests are waiting, and a 30-second replication lag is not a 30-second driver pool wait.

## 15. Queue Depth Must Be Paired with Throughput and Age

A queue with 100 jobs while workers process 10,000 jobs/s drains rapidly. A queue with 20 jobs processing 1 job/minute can hold very old tasks.

Collect simultaneously:

- Current queue depth.
- Arrival rate.
- Completed rate.
- Oldest queued job age.
- Waiting time histogram.
- Retry count.
- Dead-letter/rejected count.
- Processing time distribution.
- Number of active workers.

**Backlog age** usually relates more directly to SLOs than raw record count alone, especially when job sizes/costs vary.

## 16. Queue Age Is Not Just Computed via `queueLength / throughput`

The estimate:

\[
T_{\text{drain}}\approx Q/\mu_{\text{net drain}}
\]

is only meaningful when processing rate and arrival patterns are well-defined. If arrivals continue, or \(\mu_{\text{net drain}}\le0\), the queue will not drain under the simple model. If jobs vary greatly in service time, dividing `count / opsPerSec` also misses work-size heterogeneity.

Use **measured oldest age and waiting distributions** to determine whether SLOs are breached.

## 17. What Does In-Flight Mean?

A request is **in-flight** from when it is admitted into a scope until its outcome completes, is cancelled, or times out, depending on instrumentation.

You might see:

~~~text
HTTP in-flight = 800
NoSQL driver in-flight = 300
Pool checked out = 64
DB actively executing = 24
~~~

This is not self-contradictory:

- Some HTTP requests are running business logic.
- Some are waiting on the driver pool.
- Multiple operations may share pooled/multiplexed connections.
- The DB has its own scheduler and service time distinct from network RTT.

Do not mechanically treat `activeConnections` as the number of concurrent queries if the driver supports pipelining/multiplexing.

## 18. Concurrency Cap and Connection Pool Size Differ

Suppose the application permits 500 concurrent operations to the database, while the pool has only 50 connections. Increasing the pool to 500 might:

- Temporarily reduce checkout wait.
- Push 500 concurrent operations down to the server.
- Saturate server IO/CPU/locks.
- Increase tail latency and errors.
- Starve other services of resources.

Pool size is a **connection limit**, not guaranteed DB capacity. Choose concurrency/admission limits based on sustainable server capacity and operation mix.

## 19. Java Synchronous vs. Async

With synchronous Java:

~~~text
Request thread calls database
Thread blocks while waiting for result
~~~

If the thread pool is small, blocking calls hold threads longer and create queuing.

With async/reactive:

~~~text
Request sends non-blocking operation
Completion callback receives result later
~~~

This can reduce the number of threads needed, **but it does not give the database extra throughput**. Async can also let 100,000 in-flight requests pile up too quickly without a limiter, causing queuing inside the driver or server.

Reactive backpressure must propagate up to request producers; switching return types to `Mono`/`CompletionStage` does not protect the backend on its own.

## 20. Virtual Threads Do Not Eliminate Backend Limits

Java virtual threads handle many blocking tasks with lower thread overhead in many cases, but:

- Connection pools remain finite.
- DB CPU/IO remain finite.
- Hot partitions still exist.
- Transaction conflicts still occur.
- Network/replication still incur RTT.
- Data consistency still must be upheld.

A million virtual threads waiting on the pool do not make the database faster. **Per-target-resource concurrency limits** are still required.

## 21. Driver Latency Has Multiple Components

A MongoDB operation may include:

~~~text
Server selection wait
Connection checkout wait
Socket/TLS I/O
Server queue + execution
Replication/write concern wait
Response decode
Retry/backoff
~~~

A DynamoDB SDK request may include HTTP pool acquisition, signing, network, managed service processing, and retries. Do not lump everything into one `db_query_time` metric and use it to diagnose query plans.

## 22. Connection Checkout Wait

When a driver pool has no available connections left, callers must wait.

Signals:

- Checked-out connections near max.
- Checkout wait p95/p99 rising.
- Wait queue depth rising.
- Pool acquisition timeouts.
- Requests held longer due to slow queries.
- In-flight requests rising while DB CPU may be low or high depending on root cause.

How to investigate:

1. Check query/transaction duration.
2. Check for session/connection leaks.
3. Check data skew/hot queries.
4. Compare pool max against DB server capacity.
5. Check timeouts/retries and cancellation.
6. Increase the pool only when the server has headroom and evidence confirms the pool itself is the bottleneck.

## 23. Distinguishing Pool Exhausted vs. Server Saturated

| Symptom | Pool Exhausted | Server Saturated |
|---|---|---|
| Checkout wait | Usually increases | May increase secondarily |
| DB CPU/IO | May still be low | Usually a resource hits its limit |
| Operation RTT | May be normal after checkout | Usually increases |
| Connection count | Hits pool limit | May be high or not |
| Increasing pool | May help if DB has capacity | Likely makes things worse |
| Good action | Optimize lifetimes/limits | Reduce work, add capacity, or fix queries |

Time-series correlation is essential. A slow server query can cause the pool to exhaust **afterward**; fixing the root cause beats treating only the downstream symptom.

## 24. Server Selection Wait Differs from Pool Wait

With a replica set cluster, the driver may wait while finding an eligible primary/secondary.

~~~text
Primary election in progress
Driver cannot select write server
Requests wait in server selection
~~~

Increasing max pool size does not help if no suitable server exists. Check:

- Topology state and elections.
- DNS/advertised addresses.
- Network/TLS.
- Read preference.
- Server selection timeout.
- Driver monitor heartbeats.
- Retry/failover behavior.

**Queue wait due to topology** differs from queue wait due to **connection checkout**, even though HTTP p99 spikes in both.

## 25. Overload Can Live on a Single Partition

A 10-node cluster may have 35% average CPU while one hot shard/token range sits at 100%:

~~~text
Node A: 100% CPU, hot tenant
Nodes B-J: 28% CPU on average
Cluster average: 35%
~~~

Aggregate dashboards hide the bottleneck. Break down by:

- Shard/partition/rack/zone.
- Coordinator/leader.
- Query/collection/table.
- Tenant cohort.
- Key distribution.
- Per-node connections/requests.
- Read/write mix.

Do not reflexively add cluster nodes if the partition key still funnels traffic onto a single owner.

## 26. Hot-Key Contention Differs from Normal High QPS

Two workloads both at 5,000 writes/s:

~~~text
Uniform:
  requests spread over 100,000 keys

Skewed:
  90% writes target 10 keys
~~~

Workload skew can cause:

- CAS version conflicts.
- Lock/latch contention.
- Transaction aborts.
- Retry storms.
- Hot coordinator/partition.
- Replica apply bottlenecks.

Measure conflicts/retries per aggregate class or via sampled hot keys, not just average QPS.

## 27. Unindexed Queries Cause Deep Queues

If MongoDB has to scan many documents per request, CPU/IO per query rises.

~~~text
Before:
  1000 queries/s * 2 ms service = manageable

After collection grows:
  1000 queries/s * 100 ms service = huge work demand
~~~

As execution time rises, connections are held longer and checkout queues grow—even if the request arrival rate never changed.

To diagnose:

- MongoDB query plans/index usage.
- Keys/docs examined vs. returned.
- Disk reads, sort/memory usage.
- Query result sizes.
- Per-op duration histograms.

**Queue depth is the symptom; query work may be the cause.**

## 28. Large Result Sets and Streaming

A query returning 100,000 documents can:

- Hold cursors/connections for a long time.
- Spend heavy decode and network time.
- Create heap pressure.
- Block pool checkouts for small requests.
- Raise p99 on an unrelated endpoint.

Directions:

- Bounded pagination.
- Field projection.
- Cursor lifecycle and cancellation.
- Separate pools/workload classes where justified.
- Streaming/backpressure for consumers.
- Limiting export concurrency.
- Query/index design tailored to access patterns.

Increasing the pool indefinitely just to accommodate long exports is rarely a sustainable fix.

## 29. Timeouts Make Queues Hard to Read

A job can leave a queue because it:

- Completed successfully.
- Was business-rejected.
- Hit the request deadline.
- Had the client disconnect/cancel.
- Hit a connection acquire timeout.
- Was retried onto another queue.
- Had its worker restart.

If a dashboard only plots `queueDepth`, it can drop sharply after mass **request timeouts**, giving the false impression that throughput recovered.

Always track **departures by outcome** and successful throughput alongside queue size.

## 30. Retries Inflate the Effective Arrival Rate

For example, 1,000 business requests/s, each making an average of 1.5 DB attempts:

\[
R_{\text{db attempts}}=1000\times1.5=1500/s
\]

When the DB slows down, retries can rise from 0.1 to 2 per request, inflating arrival rate at the DB even though external traffic stays flat.

A system with three retry layers:

~~~text
Gateway: up to 3 attempts
Application: up to 3 attempts
Driver: up to 3 attempts
~~~

In nested retry loops, theoretically up to 27 low-level attempts can result from one intent. Real impact depends on error classification and SDK semantics, but **retry amplification** is a risk that must be measured and bounded.

## 31. Retry Storms Create a Feedback Loop

~~~mermaid
flowchart TD
    A["Database gets slower"] --> B["Requests timeout"]
    B --> C["More retries"]
    C --> D["Higher effective arrival rate"]
    D --> E["Longer queue and pool waits"]
    E --> A
~~~

Ways to break the loop:

- Retry only transient errors with appropriate signals.
- Exponential backoff + jitter.
- Global/per-request retry budgets.
- Deadline propagation.
- Idempotency for writes.
- Concurrency limiters.
- Load shedding when headroom is gone.
- Circuit breakers when upstream/backend is unresponsive.

Do not slash timeouts very low without reviewing retries, because earlier timeouts can trigger even more attempts.

## 32. Bounded Queues and Admission Control

An **unbounded** queue avoids immediate rejections briefly, but can hold requests until deadlines expire, consume RAM, and burn wasted latency.

A bounded queue defines explicit caps:

~~~text
maxConcurrentDbOperations = 100
maxPendingDbOperations = 300
maxPendingWait = 50 ms

When full:
  reject/defer according to API contract
~~~

The numbers above are **examples** that must be measured and tuned. Rejecting a fraction of requests early can protect p99 and success rate for admitted traffic and prevent full collapse.

## 33. Load Shedding Must Not Break Business Logic

For product `GET`s, returning 503/429 with an appropriate `Retry-After` and safe cache fallback per policy may work. For `POST Checkout`, retries without idempotency can create duplicate orders.

When rejecting/throttling:

- Return semantically accurate status codes.
- Do not report "order placed successfully" if the write did not commit.
- Keep a stable operation ID across retries.
- Do not remove a message from a durable queue before processing completes.
- Do not discard payment facts just because a queue is full.
- Provide dead-letter/durable spool/priority policies where needed.

**Backpressure handles overload while still preserving correctness and durability contracts.**

## 34. Rate Limits and Concurrency Limits Differ

A **rate limit** caps incoming requests per interval, such as 1,000 requests/s.

A **concurrency limit** caps requests simultaneously inside a processing layer, such as 100 in-flight.

When request durations vary with workload, the two protect different things:

- Rate limits curb bursts or sustained ingress volume.
- Concurrency limits cap connections/operations occupying backend resources.
- Queue bounds cap waiting work not yet admitted to execution.
- Deadlines cap total waiting and execution time.
- Retry budgets cap multiplied work.

Use them together; do not treat a token bucket alone as a cure-all for tail latency.

## 35. Multi-Tenant Fairness

One tenant generating 95% of traffic can fill the queue so that small tenants with light traffic still time out.

Options:

- Per-tenant quotas.
- Weighted fair queuing.
- Priority classes by business impact.
- Isolating background jobs from interactive traffic.
- Separate concurrency pools for hot/cold operations where justified.
- Preventing one tenant from holding all active slots.
- Tracking wait time by tenant cohort.

Do not put raw tenant IDs on every metric label if cardinality is too high. Use cohorts, sampled traces, and access-controlled per-tenant diagnostics.

## 36. Head-of-Line Blocking

A FIFO queue holds:

~~~text
1. Heavy analytics job: 2 seconds
2. Simple point GET: 2 ms
3. Simple point GET: 2 ms
~~~

If there is only one worker or a shared serial bottleneck, both GETs wait behind the heavy job. This is **head-of-line blocking**.

Ways to reduce it:

- Separate work classes.
- Bounded concurrent execution if the server has headroom.
- Batching/limits.
- Separate queues by latency class.
- Cursor pagination.
- Proper query optimization/indexing.

Do not "solve" it by bumping every request timeout to 10 seconds.

## 37. Priority Queues Can Cause Starvation

If interactive requests are always prioritized, background reconciliation may never run, leaving data drifted for long periods.

You need:

- Quotas/minimum capacity reserved for background jobs.
- Maximum queue age and starvation metrics.
- Deadline/priority aging.
- Incident priority for security/deletion events.
- Capacity headroom for repair work.
- Runbooks for when batch jobs must be paused.

A priority queue does not guarantee fairness without an anti-starvation policy.

## 38. Batching Reduces Overhead but Adds Waiting

Batching multiple writes can reduce network round trips, but items must wait for the batch to fill or timer to fire:

~~~text
Batch size 100:
  fewer requests to DB
  higher per-batch throughput possible
  extra wait for low-traffic keys
~~~

Trade-offs:

- Batch size.
- Max batch wait.
- Maximum bytes.
- Retry granularity.
- Partial failure semantics.
- Per-item idempotency.
- Hot partition grouping.
- Transaction limits.

Do not assume the largest batch size is always best: p99 for requests arriving early in a batch can degrade.

## 39. Cache Hit Ratio and Queue Pressure

A good Redis/Caffeine cache relieves source load. However, when many keys expire together or Redis suffers an outage, the NoSQL origin can receive many times more misses.

Example:

~~~text
Eligible reads: 10,000/s
Cache hit ratio: 98%
Origin reads: approximately 200/s

Hit ratio drops to 80%
Origin reads: approximately 2,000/s
~~~

Under a model where one miss triggers one origin read, origin traffic jumps **10x**. If a single miss queries multiple collections, load surges even higher.

Benchmark **cache failure/cold start**, not only steady-state hit ratio.

## 40. Cache Stampedes Create Sudden Queues

When a very hot key hits TTL, thousands of Java requests load the origin concurrently:

~~~text
Cache key expires
Thousands of GETs miss
All query same NoSQL key
Hot partition overloads
Driver pool checkout queue rises
More requests timeout and retry
~~~

Appropriate mitigations:

- Single-flight/request coalescing per key.
- TTL jitter within freshness SLOs.
- Rate-bounded refresh-ahead.
- Negative caching where valid.
- Origin backpressure.
- Short cache timeouts/circuit breakers.
- Cache version guards to avoid stale overwrites.

Do not treat a cache stampede as proof that you immediately need more database replicas.

## 41. Replication Queues and HTTP Queues Differ

A primary may ACK writes quickly while secondary apply lag grows:

~~~text
Primary: accepts 5,000 writes/s
Secondary: applies 3,000 writes/s
Lag backlog: +2,000 mutations/s
~~~

HTTP write latency may stay low under the chosen acknowledgment policy, yet reads from secondaries grow staler and log retention headroom shrinks.

Monitor:

- Replica apply/commit positions.
- Time lag and bytes/entries behind.
- Secondary CPU/IO.
- Catch-up time after load spikes.
- Oplog/stream retention.
- Read consistency contracts.

A throughput benchmark is not truly sustainable if **background queues keep growing continuously**.

## 42. CDC / Event Consumer Lag

A stream consumer can fall behind:

~~~text
Source event production: 30,000 records/s
Consumer applied:        25,000 records/s
Lag grows:                5,000 records/s
~~~

App read models can go stale even while the source DB remains completely healthy.

Distinguish:

- Broker backlog count.
- Lag age / oldest unprocessed event.
- Per-partition skew.
- Consumer processing time.
- Sink write latency/throughput.
- Retry/DLQ counts.
- Stream retention margin.
- Projection applied watermark.

Do not treat a single total lag count across an entire Kafka topic as a time-lag SLA without knowing event rate and per-partition behavior.

## 43. Queue Age Matters More for CDC Than Offset Count Alone

If a stream produces 100,000 events/s, a 10,000-record lag may represent very little time when records flow evenly. If a stream gets one event/hour, a single stuck record can sit for hours.

Measure:

- Max age of unprocessed messages.
- Per-partition lag.
- Output/source version difference.
- Time to drain after an outage.
- Backpressure on the sink.
- Consumer failure/rebalance metrics.

A consumer reporting `lag = 0` right after resetting offsets without rebuilding skipped events gives false coverage.

## 44. Queue Length Does Not Replace Durability Verification

When queue depth drops because workers `ACK` messages before committing to the sink, work can be **lost** even while the lag dashboard looks clean. A correct consumer requires:

- ACK/checkpoint only after durable effect or durable disposition.
- Idempotency, since redelivery can occur.
- Replay/retention tracking.
- Gap detection.
- Reconciliation between source and read models.

Load and correctness must always be observed together.

## 45. End-to-End Pipeline Backpressure

Consider a pipeline:

~~~text
Source CDC -> Broker -> Worker -> Search Index
~~~

If Search only absorbs 2,000 docs/s while CDC produces 10,000/s, you cannot simply throw unbounded RAM at workers. You need:

- Rate-limited writes to Search.
- Durable broker backlog / consumer pause per supported API.
- Bounded batches.
- DLQ for poison records.
- Scaling the sink / tuning indexing.
- SLOs for lag and retention margin.
- Early alerts before log expiration.

**Adding more workers** sometimes just increases concurrent writes and slows Search down further.

## 46. "Low DB CPU" Does Not Rule Out Overload

A system at 20% CPU can still time out due to:

- Disk I/O saturation.
- Lock/transaction contention.
- Connection pool exhaustion.
- Network packet loss.
- Cross-region RTT.
- Leader election.
- Slow storage fsync.
- Max in-flight requests hit.
- Managed service quota/throttling.
- A hot partition on one node in a large cluster.
- External dependencies holding requests open.

Thus CPU is only one signal among many, never the sole metric.

## 47. "High DB CPU" Alone Does Not Name the Fix

95% CPU can stem from:

- Missing indexes causing many docs examined.
- Heavy serialization.
- Complex aggregations.
- Write/index maintenance.
- Compaction/repair.
- Encryption/compression.
- Retry storms.
- Data skew.

Depending on the cause, the fix might be index/query rewrites, batch limits, more capacity, fixing retries, or better partitioning. Do not increase driver pool/concurrency when CPU is already pinned.

## 48. Why Can Average Latency Mislead?

Consider 1,000 requests:

~~~text
990 requests complete in 10 ms
10 requests complete in 1,000 ms
~~~

Average:

\[
E[T]=(990\times10+10\times1000)/1000=19.9\text{ ms}
\]

That sounds great, yet 1% of requests suffer roughly a full second. Depending on the quantile estimator, p99 can fall on the boundary between 10 ms and 1,000 ms; p99.9 definitely exposes the tail group in this example.

Do not report only mean or p50. Track p95/p99, **fraction exceeding deadline**, and error rate.

## 49. Do Not Average Pod p99s

Three API pods have:

~~~text
Pod A: p99  30 ms, 10,000 requests
Pod B: p99 300 ms,    100 requests
Pod C: p99  50 ms,  5,000 requests
~~~

Averaging those three p99s does not give the overall p99 across 15,100 requests. Aggregate **request-level samples or histograms with matching bucket definitions**, then compute quantiles properly.

At the same time, retain per-pod/per-shard p99 to catch localized hot spots hidden by averages.

## 50. Queue Wait p99 and End-to-End p99

A common mistake:

~~~text
p99(poolWait)=200ms
p99(DBExecution)=100ms
therefore p99(total)=300ms
~~~

Quantiles of a sum **do not generally equal the sum of quantiles** due to correlation between spans. To know end-to-end p99, measure the end-to-end histogram directly; spans help pinpoint where time went.

## 51. Do Not Drop Timeouts from Histograms

A benchmark reports:

~~~text
Offered 10,000 requests
Succeeded 8,000
Timed out 2,000
p99 of successes = 40ms
~~~

You cannot claim "99% of requests completed within 40 ms." Twenty percent of requests failed.

Report:

- Offered attempts.
- Unique business requests.
- Successful throughput.
- Business rejection rate.
- Timed-out/rejected rate.
- User-facing latency/deadline violations.
- In-flight and queue trajectories.

Timeouts can make measured success p99 look **artificially better** by excluding the slowest requests.

## 52. Open-Loop vs. Closed-Loop Load Tests

**Closed-loop:** each client sends its next request only after the previous one completes. When the system slows down, clients automatically throttle their offered rate.

**Open-loop:** requests fire on a preset arrival schedule independent of response speed, exposing queuing and saturation clearly.

Both have distinct value; understand whether a test simulates real user behavior or probes capacity at a target arrival rate.

**Coordinated omission** occurs when a load tool fails to record requests that should have arrived during server pauses, understating tail latency. Choose appropriate generators and recording policies.

## 53. "Steady State" Requires Bounded Queues

A five-minute test at 10,000 RPS showing 50 ms HTTP p99 while the CDC backlog grows by 1 million records is not steady state for that pipeline.

Observable steady-state criteria can include:

- Input/output rates roughly balanced within scope.
- No unbounded queue growth.
- Replication lag bounded and recovering.
- Driver pool not accumulating unbounded waiters.
- Errors/timeouts not creeping upward over time.
- CPU/IO/memory stable over a sufficiently long window.
- Time-to-drain after bursts within SLO.

Queues do not have to be zero at all times; the goal is **stability within bounds**.

## 54. The "Throughput Plateau" Symptom

When increasing offered RPS from 5,000 to 20,000:

~~~text
Offered:   5k   8k  10k  12k  15k  20k
Completed: 5k   8k   9k   9k   8k   7k
p99:      20ms 40ms 100ms 500ms timeout...
~~~

This is a classic capacity knee/saturation signature. Once arrival rate exceeds completion rate, queues and timeouts grow unless admission control sheds load early.

A load generator with retries can push **effective DB attempts** up faster than offered unique business requests.

## 55. Sequence for Pinpointing a Bottleneck

Start from user-facing SLOs, not an arbitrary CPU graph:

1. **Identify the symptom:** which endpoint, and since when have p99/error/timeout rates spiked?
2. **Correlate inputs:** did RPS, mix, payload sizes, or tenant cohorts change?
3. **Compare offered vs. completed:** is a backlog accumulating?
4. **Inspect queue age/wait by layer:** HTTP, executor, pool, DB, CDC.
5. **Check saturated resources:** CPU, IO, network, connections/locks.
6. **Separate operation types:** point reads, scans, writes, transactions.
7. **Inspect query plans/slow queries/hot partitions.**
8. **Check retries, failovers, cache misses, background work.**
9. **Verify business correctness and source freshness.**
10. **Propose small controlled changes and re-compare on the same workload.**

Do not jump straight to "increase max pool," "add replicas," or "extend cache TTL" before confirming where the queue is actually building.

## 56. Quick Diagnostic Table

| Symptom | Likely Cause | Further Evidence Needed |
|---|---|---|
| High HTTP p99, low DB RTT | App/driver queue | Executor wait, checkout histogram |
| Pool checked out=max, low DB CPU | Undersized pool, session leak, slow external hold | Connection lifecycle, in-flight |
| High pool wait, high DB CPU/IO | Server bottleneck holding connections longer | Query plan, disk queue, server exec |
| Low DB CPU, high disk latency | I/O-bound | IOPS, fsync, page faults, compaction |
| One shard lagging, others healthy | Hot partition/key | Per-shard throughput, key distribution |
| Cassandra coordinator timeout | Replica unavailable/slow, CL unmet | Per-replica latency, consistency errors |
| DynamoDB throttling without visible CPU | Managed service quota/hot key | Throttle reasons, capacity, key mix |
| High Redis GET p99 | Event-loop/slow scripts, network, client queue | SLOWLOG, latency, pending commands |
| Growing Kafka lag age | Slow consumer/sink or poison record | Per-partition lag, retry/DLQ |
| Growing replication lag despite ACKed writes | Follower apply lag | Secondary IO/CPU, log positions |
| Queue drops as timeouts spike | Work dropped/expired | Success vs. rejected/timeout |
| p99 rises after deploy | Pool/GC, new query path, cold cache | Config diffs, traces, load cohorts |

This is a **hypothesis map**, not an automatic diagnosis.

## 57. Practical Runbook

~~~text
ALERT: Product GET p99 > 250ms for 10 minutes

Check:
  1. Is error/timeout rate elevated?
  2. Is incoming RPS or key skew changed?
  3. Are Java executor and driver pool queues growing?
  4. Are MongoDB selected nodes healthy?
  5. Is DB operation time or pool wait dominant?
  6. Any index-plan regression, lock or IO pressure?
  7. Is cache hit ratio down or stampede occurring?
  8. Are retries amplifying load?
  9. Is there a single tenant/shard affected?
 10. Are requests being dropped or timing out?

Mitigate:
  - rate-limit excessive/batch traffic
  - stop noncritical heavy scans if safe
  - bound retries and concurrency
  - route/bypass cache only if correctness allows
  - add capacity when bottleneck confirmed
  - roll back regressed query/deployment

Verify:
  - queue age falls
  - p99 and success rate recover
  - DB/replica/CDC backlogs catch up
  - no data/correctness regression
~~~

Do not apply a runbook to a live system while ignoring operational permissions, SLOs, and data consistency policies.

## 58. MongoDB: Looking at the Right Wait Layer

With the MongoDB Java driver, a request can wait on:

- Server selection while waiting for an eligible primary/secondary.
- Connection checkout within the selected server's pool.
- Network I/O and response decoding.
- Database execution, locks/CPU/disk/query planner.
- Write concern and replication acknowledgment.
- Retries after topology changes/step-downs.
- Transaction commits and conflict handling.

A driver can maintain separate pools across multiple servers; **`maxPoolSize`** is not necessarily a single application-wide cap across the entire cluster. Check the exact semantics of your driver version and topology.

## 59. MongoDB: Client Pool and Server-Side Signals

On the client side, record:

- Connections checked out / currently available.
- Checkout started / succeeded / failed counts.
- Checkout wait histogram.
- Connections created / closed.
- Command started / succeeded / failed duration.
- Server selection timeouts and topology changes.
- Retry attempts.

On the server side, inspect:

- Operation throughput and latency.
- CPU, filesystem IO, cache hit/miss.
- Connections and queued operations where supported by metrics.
- Active/queued reads/writes depending on version/engine.
- Query plans, keys/docs examined.
- Lock contention, open transactions.
- Primary/secondary lag.
- Per-shard data skew.

**Client pool metrics do not replace server metrics**, because waiting inside the JVM happens before the server ever sees the request.

## 60. MongoDB Java: Listening to Pool Events

The driver lets you register listeners when building settings. API skeleton example:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.event.ConnectionPoolListener;
import com.mongodb.event.ConnectionCheckOutStartedEvent;
import com.mongodb.event.ConnectionCheckedOutEvent;
import com.mongodb.event.ConnectionCheckOutFailedEvent;

public final class MongoObservedClient {
    public static MongoClient create(String uri) {
        ConnectionPoolListener listener = new ConnectionPoolListener() {
            @Override
            public void connectionCheckOutStarted(
                    ConnectionCheckOutStartedEvent event) {
                // Counter: checkout requests started.
            }

            @Override
            public void connectionCheckedOut(
                    ConnectionCheckedOutEvent event) {
                // Counter: connections acquired.
            }

            @Override
            public void connectionCheckOutFailed(
                    ConnectionCheckOutFailedEvent event) {
                // Counter by bounded failure reason.
            }
        };

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .applyToConnectionPoolSettings(b ->
                b.addConnectionPoolListener(listener))
            .build();

        return MongoClients.create(settings);
    }
}
~~~

This illustrates the Java MongoDB Sync Driver; exact event types, imports, and builder APIs must match your driver version. To measure checkout wait reliably, **correlate start with success/failure for the corresponding request** using IDs/context exposed by the API or built-in telemetry—do not attach a naive `ThreadLocal` in async code and trust the numbers.

Register listeners when creating the shared `MongoClient`, never by creating a new `MongoClient` per HTTP request.

## 61. MongoDB: Diagnosing a Slow Query

Suppose the GET Order endpoint p99 spikes. Investigation path:

1. Capture slow query samples by collection/query shape.
2. Inspect the explain plan for scans/sorts.
3. Separate `docs examined`, `keys examined`, and `nReturned`.
4. Check document size and serialization time.
5. Compare pool wait vs. server execution time.
6. Check topology elections/primary selection.
7. Check whether one shard is hot or scatter-gather is occurring.
8. Check background index builds, checkpoints, backups, compaction/IO.
9. Check retries and write concern if it is a write operation.

A `COLLSCAN` is not automatically the culprit in every case (very small collections can scan quickly), but on large collections it is a primary hypothesis to verify.

## 62. MongoDB: Long-Running Transactions Hold Resources

A transaction that does:

~~~text
Read 10 documents
Wait 500ms for external API
Update 3 documents
Commit
~~~

Can cause:

- Snapshot/resource retention.
- Increased conflicts/aborts.
- Longer connection/session occupancy.
- Waiting across other requests.
- Higher commit p95/p99.
- Retries amplifying origin load.

Typical fixes are shortening transactions, moving external calls outside transaction callbacks, using outbox/saga/idempotency patterns, and using CAS for single-document invariants.

## 63. Cassandra: Coordinator, Replicas, and Consistency Wait

In Cassandra, a **coordinator** node receives a request and coordinates with replicas per the consistency level. Latency can include:

~~~text
Java driver picks coordinator
Coordinator receives request
Coordinator contacts relevant replicas
Replicas read/write and respond
Coordinator satisfies consistency rule or times out
Java driver receives result
~~~

Sources of waiting:

- Driver request throttling/queuing.
- Connection capacity or per-node in-flight caps.
- Coordinator admission/scheduler.
- Replica CPU/disk/compaction.
- Cross-node / cross-DC network RTT.
- Consistency-level quorum waits.
- LWT Paxos rounds.
- Repair/hints/background maintenance.

Do not conclude "coordinator CPU is low so replicas are healthy." A single slow replica can push `LOCAL_QUORUM` tail latency high under certain conditions.

## 64. Cassandra: Hot Partitions and Large Partitions

An unbalanced table by partition key can cause:

- One token range absorbing heavy reads/writes.
- Large partition scans.
- Tombstone scanning.
- Coordinator/replica timeouts.
- Pending compactions.
- High GC/heap pressure depending on implementation.
- Overload/retry messages.

Analyze query shape, partition size, tombstones, compaction, per-node read/write latency, and load-balancing policy.

**Adding contact points** does not fix a partition key funneling load onto one key; contact points are only for discovery/bootstrap.

## 65. Cassandra: Consistency Timeout vs. Unavailable

An operation can fail because:

- Not enough eligible replicas exist to satisfy the consistency level: unavailable.
- Requests were sent to replicas, but enough responses did not arrive before deadline: timeout.
- Coordinator/server overloaded: overload.
- Client-side connection/pool throttling before dispatch.

Each error has distinct semantics, so measure and diagnose them separately. Do not retry all errors identically; retries can worsen pressure on already overloaded replicas. For LWTs, account for unknown outcomes and idempotency.

## 66. Cassandra Speculative Execution

A driver can run speculative execution for permitted statements, sending a backup attempt when the first attempt lags.

This can cut tail latency for **idempotent/safe** reads, but it increases cluster load and can worsen an overload.

Requirements:

- Enable only when operation semantics permit.
- Verify idempotency/side effects.
- Measure speculative attempts per logical request.
- Weigh p99 improvement against increased QPS/CPU/IO.
- Disable or cap during backend saturation if policy warrants.

Do not turn on speculative execution unconditionally for increments, payments, or non-idempotent writes.

## 67. DynamoDB: Limits Not Exposed as Host CPU

DynamoDB is a managed service. A Java client generally cannot see physical partition CPU, but can observe:

- Request latency/client RTT.
- Throttled requests/throttling reasons.
- Consumed read/write capacity units.
- Provisioned/on-demand limits.
- `ConditionalCheckFailed` (business conflict, not automatically overload).
- HTTP connection pool wait and retries.
- Per-operation attempts.
- Hot partition-key access skew where instrumented by the app.
- Item size and Query page count.
- Error/retry budgets.

Seeing 80% CPU on a Java VM **does not directly indicate** whether DynamoDB is saturated; inspect capacity/quotas/throttling and request-level metrics.

## 68. DynamoDB: Hot Keys Can Still Throttle

A table may have overall capacity headroom left while a single hot partition-key pattern triggers throttling under the service's partition and adaptive capacity behavior.

Example:

~~~text
Tenant A key: 20,000 requests/s
Many small tenants: 100 requests/s each
~~~

A design may need to:

- Distribute hot writes across buckets if the domain permits.
- Design keys aligned with query access patterns.
- Bound batching/pagination properly.
- Cache read results where staleness is allowed.
- Rate limit an excessively hot tenant.
- Reduce conditional conflicts on hot keys.
- Inspect throttle reasons/capacity to distinguish table quotas from partition hot spots.

Do not claim to know physical partition IDs if the service does not expose them via its API.

## 69. DynamoDB SDK v2: Timeouts and Retries

A Java application using AWS SDK v2 may configure:

- API call timeout for the overall operation.
- API attempt timeout for each individual attempt.
- HTTP client connection acquisition timeout.
- Retry policy/backoff.
- Connection pooling/keep-alive.
- Region endpoint and IAM signing.

Ensure the **request deadline is greater than or compatible with** the attempt budget. Do not configure 30-second SDK retries inside an HTTP request with a 1-second deadline without cancellation/outcome management.

A `ProvisionedThroughputExceeded` or throttling signal should not trigger unbounded retries; a `ConditionalCheckFailedException` usually reflects an unmet business condition rather than server overload.

## 70. DynamoDB: Query Page Amplification

One HTTP request may issue many paginated DynamoDB Query/Scan operations:

~~~text
HTTP GET /reports
  Query page 1
  Query page 2
  Query page 3
  ...
  Query page 100
~~~

One HTTP request = 100 API calls; total call volume spikes even without higher incoming RPS. Measure:

- Pages per business request.
- RCUs/read units per request.
- Item sizes.
- Total server-side scans/filters.
- Pagination cursor lifecycle.
- Client concurrency.
- Whether `Scan` is appropriate for interactive traffic.

Reducing page count via better indexes/query shapes relieves queue pressure better than enlarging the HTTP connection pool.

## 71. Redis: Single-Command Latency and Client Backlog

Redis typically executes main command logic on an event loop per its deployment architecture. Even when versions support I/O threads or additional mechanisms, **long-running commands/scripts** can cause head-of-line blocking on that execution path.

Signals:

- Rising Redis command latency.
- `SLOWLOG` showing costly commands.
- High CPU or event-loop latency spikes.
- Growing client buffers and pending commands.
- Connection churn / network issues.
- Evictions, fragmentation/OOM.
- Large keys and massive result payloads.

Do not conclude Redis is healthy simply because `PING` is fast or hit ratio is high; real workloads may execute heavy Lua scripts, `SCAN`, or sort operations.

## 72. Redis Client Queues vs. Redis Server Work

A Lettuce/Redis Java client can accumulate many commands awaiting replies; the server also maintains network/event processing queues.

If Java measures:

~~~text
Redis command RTT p99 = 400ms
SLOWLOG shows few slow operations
~~~

Possible explanations:

- Network latency/packet loss.
- Client event-loop blocked.
- Massive response serialization.
- Connection/pending command congestion.
- Redis server pauses due to persistence/fork/other internal mechanisms.
- Commands queued before execution, which is excluded from `SLOWLOG` execution duration.

Compare client spans with server latency telemetry and runtime event-loop/pool metrics; `SLOWLOG` does not capture every source of delay.

## 73. Redis Pub/Sub, Streams, and Durability

Do not conflate:

- Redis command queues.
- Redis Streams Pending Entries List.
- Pub/Sub subscribers.
- Cache refresh workers.
- NoSQL origin replication lag.

A Redis Streams consumer group can hold pending messages that were delivered but not yet ACKed. Growing pending counts can stem from slow consumers, crashes, or unclaimed entries. Track consumer pending age, retry/reclaim rates, stream retention, and idempotent sink effects.

A queue showing `lag = 0` because entries were trimmed prematurely **does not prove zero data loss**.

## 74. Search Indexing Has Queues Too

In a NoSQL system feeding Search, outbox/CDC → Search can experience:

- Bulk indexing queues.
- Refresh/merge backlogs.
- Shard hot spots.
- Thread pool rejections.
- Visibility lag.
- Disk IO saturation.
- Mapping/index maintenance overhead.

An index API succeeding while search queries still miss the data due to refresh semantics is not the same metric as "DB write latency." Measure **commit-to-visible time** and Search projection age, not only queue length.

## 75. Multi-Hop Sync: Measure Where Data Debt Lives

A Product update flow:

~~~text
Source commit
  -> Outbox pending
  -> Kafka partition backlog
  -> Consumer in-flight
  -> Search indexing
  -> Search refresh
  -> API reads visible
~~~

Delays can arise at any hop. A useful dashboard tracks:

- Source commit version/time.
- Outbox pending count / oldest age.
- Broker lag per partition.
- Consumer processing time/retries.
- Search index ACK latency.
- Search refresh visibility lag.
- Source vs. projection version gap.

Do not measure event publication latency alone and label it end-to-end "data freshness."

## 76. Java: Limiting Concurrency with a Semaphore

A protective layer in front of a Repository:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class GuardedProductReader {
    private final Semaphore permits = new Semaphore(64);
    private final ProductRepository repository;

    public GuardedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    public Product read(String key) throws InterruptedException {
        boolean acquired = permits.tryAcquire(
            30, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new CapacityRejectedException(
                "NoSQL read concurrency limit reached");
        }

        try {
            return repository.findByKey(key);
        } finally {
            permits.release();
        }
    }
}
~~~

`ProductRepository`, `Product`, and `CapacityRejectedException` are illustrative domain types; this is a skeleton and will not compile without defining them. `64` and `30 ms` are hypothetical parameters.

Points to enforce:

- Cap concurrency before calling the DB.
- Release a permit only if it was acquired.
- Bounded waiting and cancellation.
- Distinguish capacity rejections from business not-found.
- Do not retry rejected requests infinitely.
- Emit metrics for available permits, acquire wait, and rejected count.

Per-JVM semaphores **are not automatically a global quota** when a service runs across multiple pods; account for pod count multiplied by per-pod limit vs. DB capacity.

## 77. Java: Bounded Executor

Example `ThreadPoolExecutor` with a bounded queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    8,
    16,
    60,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

When both the pool and queue are full, tasks can be rejected with `RejectedExecutionException` per the policy, instead of letting RAM grow without bound. The application must map rejections to appropriate outcomes and guarantee critical uncommitted tasks were durably enqueued before ACKing upstream.

Do not share a single executor between long analytics jobs and latency-critical reads without addressing head-of-line blocking.

## 78. `CallerRunsPolicy` Is Not a Cure-All for Queues

An executor using `CallerRunsPolicy` executes the task directly on the calling thread when saturated. This creates backpressure in some pipelines, but in an HTTP server/event-loop it can:

- Block the event loop.
- Reduce connection handling capacity.
- Trigger cascading request timeouts.
- Cause deadlocks if the task depends on that same executor.

Choose rejection/backpressure policies to fit your threading model. Do not enable `CallerRunsPolicy` just to suppress exceptions.

## 79. Java: Measuring Repository Call Breakdown

A histogram collection skeleton:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class ObservedRepository {
    private final ProductRepository delegate;
    private final MeterRegistry meters;

    public ObservedRepository(
            ProductRepository delegate, MeterRegistry meters) {
        this.delegate = delegate;
        this.meters = meters;
    }

    public Product find(String key) {
        long started = System.nanoTime();
        String outcome = "success";

        try {
            return delegate.findByKey(key);
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            Timer.builder("nosql.repository.duration")
                .tag("operation", "product_find")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(meters)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
        }
    }
}
~~~

`ProductRepository` and `Product` are hypothetical; meter registry setup and tag cardinality must be tuned for your application. If you also want to isolate pool wait, you need driver-level instrumentation; this wrapper measures **total Repository call duration**, without separating pool wait from server execution.

Use `System.nanoTime()` for elapsed durations, never as a wall-clock timestamp to compare across nodes.

## 80. Micrometer Gauges for Executors

Exportable indicators:

~~~text
java_executor_active_threads
java_executor_queue_depth
java_executor_task_completed_total
java_executor_task_rejected_total
java_executor_queue_wait_seconds
~~~

These are **illustrative metric names**, not necessarily default Micrometer binder names. Several fields can be read from `ThreadPoolExecutor.getActiveCount()`, `getQueue().size()`, and `getCompletedTaskCount()`, whereas a queue wait histogram requires recording enqueue/dequeue timestamps or using an appropriate binder/hook.

Do not equate `completedTaskCount` with business successes if tasks can fail internally.

## 81. Micrometer and OpenTelemetry Spans

A trace might look like:

~~~text
HTTP GET /orders/{id}          320ms
  auth                           5ms
  app semaphore wait            90ms
  MongoDB pool checkout        160ms
  MongoDB command RTT           60ms
  serialize response             5ms
~~~

Each span/metric should capture:

- Start/end timestamps.
- Backend/operation name.
- Outcome/retry attempt.
- Pool/server/region identity where permitted.
- Trace ID for correlation.
- Bounded tag cardinality.

Avoid putting raw `orderId`, emails, tokens, or full SQL/NoSQL payloads onto metric labels.

## 82. A Unified Metric Contract

Example:

~~~text
http_requests_total{route,result}
http_request_duration_seconds_bucket{route,le}

app_queue_depth{queue}
app_queue_wait_seconds_bucket{queue,le}
app_rejected_total{queue,reason}
app_inflight_requests{route}

nosql_operation_total{engine,operation,result}
nosql_operation_duration_seconds_bucket{engine,operation,le}
nosql_pool_checkout_wait_seconds_bucket{engine,pool,le}
nosql_pool_in_use{engine,pool}
nosql_retry_attempts_total{engine,operation}
nosql_timeouts_total{engine,stage}

cdc_unprocessed_records{pipeline,partition_group}
cdc_oldest_unprocessed_age_seconds{pipeline}
replication_apply_lag_seconds{cluster,replica_group}
~~~

Names/structures are suggestions. Some engines only expose equivalents; do not force inaccurate measurements or assume every API provides all of them.

Do not use raw keys or high-cardinality tenant IDs as Prometheus labels. Use cohorts, fixed classifications, and access-controlled traces for granular debugging.

## 83. PromQL: Request Arrival Rate

Given a counter:

~~~promql
sum by (route) (
  rate(http_requests_total{result=~"success|business_reject|error"}[5m])
)
~~~

These are **instrumented** arrival/completion events matching counter semantics. If the metric only increments when the response finishes, `rate` reflects completion rate, not true arrival rate. To measure arrivals, increment a counter **when requests enter**; track completed requests with a separate counter.

A metric's name alone does not prove when it is incremented.

## 84. PromQL: End-to-End p99

With a classic histogram:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

This requires SLO-aligned buckets, consistent units, and proper aggregation. Never average instance-level p99s into a global p99.

If your tooling uses native histograms or another client library, exact syntax may differ.

## 85. PromQL: Checkout Wait p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, engine, pool) (
    rate(nosql_pool_checkout_wait_seconds_bucket[5m])
  )
)
~~~

Without a dedicated histogram, you cannot infer checkout wait p95 from `connections_in_use` alone. Add instrumentation before declaring pool saturation.

## 86. PromQL: Successful vs. Attempted Rates

~~~promql
sum(rate(nosql_operation_total{
  engine="mongodb", result="success"
}[5m]))
~~~

Compared with:

~~~promql
sum(rate(nosql_operation_total{
  engine="mongodb"
}[5m]))
~~~

The denominator includes all outcomes instrumented in that metric. If every retry attempt increments the same counter, this yields **attempt-level success ratio**, not unique business-request success ratio. Keep an additional counter incremented once per business intent.

## 87. PromQL: Retry Amplification

If metric semantics align consistently:

~~~promql
sum(rate(nosql_attempts_total[5m]))
/
sum(rate(business_intents_started_total[5m]))
~~~

A ratio above 1 can come from retries **or from a single business intent naturally issuing multiple DB operations**. To isolate retry amplification, group by operation type or compare **total attempts against first attempts for the same logical DB operation**.

Do not state "a ratio of 3 means triple retries" if one checkout naturally performs three distinct queries.

## 88. PromQL: Queue Depth and Queue Age

Queue depth is typically a gauge:

~~~promql
sum by (queue) (app_queue_depth)
~~~

Caution: sum gauges only across **independent partitions/workers**; do not sum consecutive queue stages traversed by the same request and treat the sum as unique tasks.

Oldest age gauge can be queried via:

~~~promql
max by (pipeline) (
  cdc_oldest_unprocessed_age_seconds
)
~~~

`max` surfaces the worst lagging partition instead of hiding it inside an average. Alert before oldest age approaches event log retention or freshness SLOs.

## 89. Queue Slope and Saturation Trends

An early warning signature:

~~~text
arrival rate         8,000/s
completion rate      7,500/s
queue depth          growing steadily
queue wait p95       increasing
error rate           still low
~~~

When a queue rises steadily even while errors remain low, that is a **pre-overload symptom**. Shed/throttle input, apply backpressure, or add valid capacity before in-flight requests hit deadlines en masse.

Do not alert solely on queue depth crossing a static integer: a 100 jobs/s system and a 100,000 jobs/s system have vastly different backlog ages at the same count.

## 90. Conditional Alerts to Avoid False Alarms

Example operational rules (not universal defaults):

~~~text
Warning:
  queue age > 2x normal baseline
  AND arrival > completion
  sustained for 5 minutes

Critical:
  p99 exceeds SLO
  AND timeout rate > threshold
  OR CDC oldest age approaches log retention margin
~~~

Thresholds must reflect baselines, traffic profiles, SLOs, and failure modes. A steep 10-second burst spike can be more severe than a gentle 5-minute drift.

Alerts should combine **symptoms (SLO impact)** and **cause indicators (queues/resources)** to cut paging noise.

## 91. Topology Failover Can Trigger Spikes

When a leader/primary changes roles:

~~~text
Old leader steps down
Driver server selection waits
Retry attempts accumulate
New leader elected
Queued work flushes to new leader
~~~

Even after failover completes, the **retry burst** can overwhelm the newly elected leader.

Mitigations:

- Bounded retries with jitter.
- Per-client concurrency limits.
- Admission controls.
- Topology-aware driver configuration.
- Idempotent business commands.
- Observability of unknown commit results.
- Not opening an unbounded flood of new connections immediately post-failover.

## 92. Multi-Region Queue Amplification

When application region A cannot reach DB writer region B, requests may time out and retry across to an alternate region.

Risks:

- Higher WAN RTT.
- Duplicate write intents.
- Cross-region replication lag.
- Differing consistency/conflict policies.
- Queue buildup in the fallback region.
- Throttling/quota hits and data residency violations.

Rerouting endpoints to another region does not automatically preserve consensus/quorum or transactional guarantees. Have a tested runbook and routing policy.

## 93. How to Choose Max Concurrency

A structured approach:

1. Measure server capacity across offered load levels.
2. Find the level keeping p99, error rate, and freshness within SLO.
3. Measure the in-flight concurrency needed to sustain that throughput.
4. Set per-instance caps with headroom, accounting for total pod count.
5. Allow bounded waiting for brief bursts.
6. Account for the mix of reads, writes, transactions, and cold queries.
7. Re-evaluate after changing shard/instance sizes or driver versions.

A Little's Law approximation:

\[
L \approx \text{throughput}\times\text{mean latency}
\]

For example, 4,000 ops/s × 25 ms ≈ 100 in-flight. This is an **operating-point estimate**, not a rigid formula setting max concurrency to 100 for every workload. Bursts, p99, service variability, and queue scope must be validated empirically.

## 94. Bounded Waiting Must Be Shorter Than the Deadline

A request has a 250 ms total deadline:

~~~text
App queue wait cap:       20 ms
Pool checkout wait cap:   30 ms
DB operation timeout:    150 ms
Response/serialization:  20 ms
Reserve for jitter:       30 ms
~~~

This is only an illustrative budget split; stages may overlap or retry. Still, one rule holds: never let a request wait 500 ms in a queue when the client cancels at 250 ms.

If async cancellation does not propagate into the driver, wasted work keeps consuming DB capacity.

## 95. Early Rejection Sometimes Beats Late Timeouts

Two behaviors under overload:

**Unbounded queue**

~~~text
100% requests accepted
70% timeout after 10 seconds
Origin and heap saturated
~~~

**Bounded queue + admission**

~~~text
70% requests accepted and handled within SLO
30% rejected quickly with retry advice
Origin remains healthy
~~~

Do not claim the second option is universally "better" for every business flow; weigh UX, retries, SLAs, and durable commands. However, failing fast can prevent **cascading failure** and protect critical traffic.

## 96. What Does a Circuit Breaker Do?

When a database continuously fails or times out, a circuit breaker can trip open so further requests do not keep hammering the backend. It typically pairs with:

- Error threshold/window.
- Half-open probes.
- Maximum wait/recovery policy.
- Business-consistency-safe fallbacks.
- Metrics for open/rejected/probe states.
- Backoff/jitter to prevent synchronized half-open rushes.

Never fall back to stale cache data for authorization checks or fund transfers if policy requires current state. A circuit breaker **does not replace authoritative write validation**.

## 97. Queues in Source vs. Sink: A Complete Example

Suppose an Order API:

~~~text
Client sends 1,000 checkout/s
API admission cap: 200 in flight
MongoDB orders/index write p99 rises
Outbox publisher produces 1,000 events/s
Kafka consumer handles 800 events/s
Search index handles 600 updates/s
~~~

There can be two bottlenecks here:

1. Checkout write path in MongoDB.
2. Search projection indexing backlog.

Scaling up the MongoDB instance may fix (1), yet speeding up the producer can worsen (2). You need an **end-to-end capacity plan** and dedicated queue SLOs at every hop.

## 98. Difference Between Queuing and Transaction Conflicts

A transaction aborted by a `version` mismatch may not indicate server overload: it can be legitimate **optimistic concurrency control**.

However, a hot aggregate generating thousands of aborts/s creates **retry load** and server saturation.

Therefore separate:

- Business conditional rejections.
- Optimistic write conflicts.
- Transient transport timeouts.
- Overload/throttling.
- Unknown commit outcomes.
- Durable queue DLQ dispositions.

Lumping all of these into `db_errors_total` obscures the fix: retrying makes sense for transient transport faults, not for sold-out inventory or duplicates.

## 99. Idempotency Makes Retries Safe, Not Free

An idempotency key prevents duplicate business effects, yet every retry can still:

- Hit the API.
- Acquire a DB connection.
- Read the idempotency record.
- Execute condition checks.
- Consume network bandwidth.

Backoff, admission control, payload/request validation, and caching of idempotency outcomes (where safe) are still necessary.

Do not treat "we have an idempotency key" as a license for unlimited retries.

## 100. Investigation Dashboards Should Align Side by Side

Suggested time-aligned layout:

| Chart Row | Metrics to Inspect |
|---|---|
| 1. User impact | HTTP p95/p99, error rate, SLO violations |
| 2. Traffic | Incoming RPS, successful RPS, payload sizes, retries |
| 3. App queue | Depth, oldest age, wait p95/p99, rejections |
| 4. Driver | Pool in-use, acquisition wait, selection errors |
| 5. DB execution | RTT, query durations, slow operations |
| 6. Resources | CPU, IO queues, network, memory, locks |
| 7. Distribution | Per-shard/tenant/operation mix |
| 8. Async | Outbox/Kafka/CDC lag, replica apply lag |
| 9. Correctness | Unknown commits, duplicate effects, stale projections |
| 10. Change events | Deploys, scaling, index builds, failures |

**Sharing one timeline** shows whether an index build started before a p99 spike, or whether a timeout spike triggered retries that then saturated the DB.

## 101. Trace Sampling Can Hide Rare Failures

Randomly sampling just 1% of traces can miss rare tail failures. Combine:

- Complete metrics via counters/histograms.
- Tail-based sampling for slow or errored traces within system capacity.
- Exemplars from latency histograms.
- Logs carrying correlation IDs.
- Targeted diagnostic sampling by route/region.
- Zero logging of PII/secrets.

Do not replace proper telemetry with logging every single key and request; excessive log volume itself slows applications down.

## 102. Investigating Incidents via Temporal Causality

An example timeline:

~~~text
09:00 Deploy changed cache TTL
09:02 Cache hit ratio drops
09:03 MongoDB reads increase 8x
09:04 Driver checkout wait rises
09:05 HTTP p99 exceeds SLO
09:06 Retry volume doubles
09:07 DB CPU/disk saturates
~~~

A plausible hypothesis is cache-miss amplification driving origin load, followed by retry amplification. Still, confirm with:

- Same traffic cohort.
- Actual origin query count.
- Cache error/TTL metrics.
- Query mix.
- Absence of an independent index build or failover event.

**Temporal correlation is not always causation**, though a unified timeline directs investigation far better than isolated graphs.

## 103. Fault Injection for Queues

Experiments in permitted test environments:

- Increase DB latency from 50→500 ms.
- Temporarily constrain the connection pool.
- Inject a 3x traffic burst.
- Slow down a replica.
- Trigger an index build/background scan.
- Force a Kafka consumer rebalance.
- Simulate a hot key.
- Time out Redis to force cache fallback.
- Drop an ACK after commit.
- Exercise client cancellations.

Measure queue trajectories, p99, load shedding, retry budgets, and **invariant correctness**. Always keep a kill switch to abort tests cleanly without corrupting the environment.

## 104. Exercise A — Queue Growth

Incoming 1,500 jobs/s, completed 1,200 jobs/s for 60 seconds, with no rejections/cancellations.

**Question:** roughly how much does the backlog grow?

**Solution:** \((1500-1200)\times60=18{,}000\) jobs.

## 105. Exercise B — Little's Law

Steady system at 2,000 completed requests/s, mean response time 50 ms.

**Question:** average in-flight count?

**Solution:** \(L=\lambda W=2000\times0.05=100\) requests.

## 106. Exercise C — Waiting in the Pool

HTTP GET takes 300 ms; pool checkout wait is 220 ms, DB command RTT is 20 ms.

**Question:** should we add an index first?

**Solution:** insufficient evidence. Pool wait dominates; inspect pool utilization, long-running operations, leaks, and backend headroom first.

## 107. Exercise D — Low CPU but High p99

Cluster average CPU is 30%, while one shard shows 100% disk IO and heavy lag.

**Question:** is there overload?

**Solution:** yes, likely localized saturation on disk/the hot shard. Cluster-average CPU does not rule it out.

## 108. Exercise E — Growing the Pool

Driver pool of 50 connections is full; DB CPU is at 99% and disk IO queue is rising.

**Question:** will raising the pool to 500 definitely help?

**Solution:** no; it will likely increase request concurrency and overload the server further. Reduce query work, limit concurrency, and verify capacity.

## 109. Exercise F — Retry Amplification

1,000 business requests/s produce an average of 2.5 DB attempts.

**Question:** attempts/s?

**Solution:** 2,500/s, provided the denominator and per-attempt definitions are consistent.

## 110. Exercise G — Pool vs. Selection

During a MongoDB election, the driver fails to select an eligible primary.

**Question:** is this caused by `maxPoolSize` being too small?

**Solution:** no. Server selection/topology lacks an eligible primary; enlarging the pool does not resolve it.

## 111. Exercise H — Queue Shrinks During Overload

Queue depth drops from 10,000 to 100 while timeout rate rises from 0% to 80%.

**Question:** can we declare recovery?

**Solution:** no. Requests may simply be expiring or getting cancelled rather than completing successfully. Check successful throughput and SLOs.

## 112. Exercise I — L1 Cache Outage

10,000 eligible reads/s; cache hit ratio drops from 98% to 80%, with each miss causing one origin read.

**Question:** how does origin RPS change?

**Solution:** from roughly 200/s to 2,000/s—a 10x increase in this simplified model.

## 113. Exercise J — CDC Lag

Event production 30,000/s; consumer applies 25,000/s for 2 minutes.

**Question:** how much does the backlog grow?

**Solution:** \(5{,}000\times120=600{,}000\) records, assuming no drops, retention expiration, or replay changes.

## 114. Exercise K — p99 vs. Mean

990 requests finish in 10 ms, 10 requests in 1,000 ms.

**Question:** roughly what is the mean? Does the mean represent the slowest users?

**Solution:** 19.9 ms; no, you need tail quantiles and deadline violation rates.

## 115. Exercise L — M/M/1

Assume \(\mu=100\) jobs/s, \(\lambda=95\) jobs/s in M/M/1.

**Question:** modeled mean system time?

**Solution:** \(1/(100-95)=0.2\) s = 200 ms, even though empty-queue service time is 10 ms.

## 116. Exercise M — MongoDB Query Plan

After data growth, a GET starts scanning 1 million documents. Pool wait rises right behind it.

**Question:** what should you optimize first?

**Solution:** diagnose the elevated service time/query work by checking indexes and query shape. Pool wait may simply be a consequence of connections being held longer.

## 117. Exercise N — Cassandra `LOCAL_QUORUM`

The coordinator receives requests normally, yet a slow replica causes `LOCAL_QUORUM` timeouts.

**Question:** does this necessarily mean missing contact points?

**Solution:** no. Inspect per-replica health, consistency level, network/IO, and coordinator load.

## 118. Exercise O — DynamoDB Throttling

The SDK hits throttling while Java VM CPU remains low.

**Question:** could this be a managed-service bottleneck?

**Solution:** yes. Inspect consumed capacity, throttling reasons, hot partition-key patterns, and retry policies.

## 119. Exercise P — Empty Redis `SLOWLOG`

Redis RTT p99 is 500 ms, yet `SLOWLOG` is nearly empty.

**Question:** is the server definitely healthy?

**Solution:** no. Client/network/event-loop queuing or delays outside command execution time can still be substantial.

## 120. Exercise Q — Kafka Oldest Age

Kafka partition P0 has 100 records of lag with an oldest event 3 hours old; P1 has 100,000 records of lag with an oldest event 5 seconds old.

**Question:** should you triage purely by total lag count?

**Solution:** no. Check age/SLO, stream retention, processing cost, and partition semantics. P0 can be far more critical despite its tiny backlog count.

## 121. Exercise R — `ThreadPoolExecutor` Bounded Queue

An executor has 8–16 workers and a max queue of 200. Under overload, `AbortPolicy` throws `RejectedExecutionException`.

**Question:** how should the API handle this?

**Solution:** return a semantically accurate capacity rejection (e.g., 503/429 per policy), emit metrics, and ensure durable tasks are never lost or ACKed before commit.

## 122. Exercise S — `CallerRuns` on an Event Loop

The executor fills up; `CallerRunsPolicy` executes a blocking query directly on the HTTP event-loop thread.

**Question:** what is the risk?

**Solution:** blocking the event loop, collapsing throughput, and triggering cascading queues/timeouts. Backpressure must match the threading model.

## 123. Exercise T — Measuring p99 Across Multiple Pods

Three pods each report their own p99; the team averages them.

**Question:** is that the global p99?

**Solution:** no. Merge raw observations or aligned histograms properly.

## 124. Exercise U — Batching

Raising batch size from 20 to 500 improves ops/s, yet p99 for low-traffic keys rises.

**Question:** why?

**Solution:** requests arriving early in a batch must wait for the batch or timer to fire; measure queue wait and `maxBatchWait`.

## 125. Exercise V — Higher Throughput with Rising Replication Lag

Primary ACKs 20,000 writes/s; secondaries only apply 13,000/s, with backlog climbing continuously.

**Question:** is that throughput sustainable?

**Solution:** not if followers must converge; evaluate catch-up capacity, log retention, and freshness SLOs.

## 126. Exercise W — Payment Retries

The API times out and retries `CreatePayment` without an idempotency key.

**Question:** is overload protection enough to preserve business correctness?

**Solution:** no. You need a stable business operation ID, unknown-outcome reconciliation, and a safe retry policy.

## 127. Exercise X — Finding the Operating Point

Benchmarks show 80 ms p99 at 8,000 RPS, while 10,000 RPS hits 500 ms p99 with growing queues and heavy timeouts.

**Question:** should production capacity be reported as 10,000 RPS?

**Solution:** never rely solely on peak throughput; pick capacity below the knee with headroom and verify failure scenarios.

## 128. Exercise Y — Fairness

Tenant A occupies 99% of the queue; low-volume Tenant B waits 10 seconds.

**Question:** will adding more FIFO workers solve this thoroughly?

**Solution:** not necessarily. You need per-tenant admission/fair queuing/reserved capacity and hot-key controls.

## 129. Exercise Z — Source and Search

MongoDB write p99 looks steady, yet the Search projection lags by 30 minutes.

**Question:** can we call the "NoSQL pipeline healthy"?

**Solution:** no. Track outbox/CDC/consumer/index refresh age and verify end-to-end freshness.

## 130. Queue and Overload Diagnostic Checklist

**Definitions**

1. Are `request`, `attempt`, `job`, and `message` clearly distinguished?
2. What is the measurement scope of arrival/completion rates?
3. Which layer's waiting items does each queue depth gauge count?
4. Are oldest queue age and wait histograms available?
5. From what start point to end point is in-flight measured?
6. Are queue wait and service execution separated?
7. Are timeouts/cancellations tracked as distinct departure outcomes?

**Java/Driver**

8. Is HTTP executor/event-loop scheduling delay measured?
9. Are bounded queues and explicit rejection policies in place?
10. Are concurrent DB operations capped taking total pod count into account?
11. Are driver pool checked-out/available/wait metrics instrumented?
12. Are server selection timeouts separated from pool checkout timeouts?
13. Are retry budgets, jitter, and deadline propagation configured?
14. Are async/virtual threads mistaken for extra DB capacity?
15. Are cursors/sessions/transactions cancelled and closed cleanly along their lifecycle?
16. Are per-operation durations and outcome categories recorded?

**Database**

17. Are resource bottlenecks inspected per node/shard/partition?
18. Are CPU, disk queue, network, and memory headroom measured?
19. Are query plans, keys/docs examined, and scans showing anomalies?
20. Are hot keys, large partitions, or transaction conflicts occurring?
21. Does replication lag grow persistently under load?
22. Are MongoDB topology and primary elections checked?
23. Are Cassandra consistency, coordinator, and replica errors separated?
24. Are DynamoDB throttling reasons and consumed capacity tracked?
25. Are Redis latency, `SLOWLOG`, and client pending commands sufficient?
26. Are index builds, repairs, and background workloads isolated in analysis?

**Events/CDC and User Experience**

27. Are outbox/CDC/Kafka per-partition lag and oldest age measured?
28. Do checkpoints/ACKs occur only after durable effects?
29. Is there an SLO for source commit-to-visible projection lag?
30. Are end-to-end p95/p99 and deadline violation rates reported?
31. Are business rejections distinguished from server overload?
32. Are retry-amplified DB attempts per business intent tracked?
33. Are histograms aggregated properly rather than averaging per-instance p99s?
34. Are cache misses/stampedes and multi-stage fan-out tested?
35. Are fairness and latency inspected by tenant cohort and operation type?

**Testing and Operations**

36. Do benchmarks distinguish offered load from achieved throughput?
37. Are open-loop/closed-loop tests run and coordinated omission checked?
38. Are steady-state, burst, cold-cache, and failover tests executed?
39. Is capacity verified with one node/AZ down?
40. Do queues drain back to normal after bursts?
41. Can the system fail fast without losing durable business work?
42. Are circuit breakers, backpressure, and load shedding aligned with policy?
43. Can traces link HTTP down through driver/DB and queue stages?
44. Does a dashboard align traffic, latency, queues, and CPU/IO on one timeline?
45. Is there a runbook to roll back concurrency/pool/retry changes?
46. Are invariant/correctness tests run under heightened concurrency?

## 131. Sample Observability Contract

~~~yaml
service: JavaProductApi
database:
  engine: MongoDB
  sourceOfTruth: CatalogCollection
  operationClasses:
    - ProductPointRead
    - ProductSearch
    - ProductConditionalUpdate
concurrency:
  appLimitPerInstance: measured
  maxPendingWaitMs: bounded
  poolSize: tunedWithBackendCapacity
  totalInstanceCount: tracked
queues:
  - httpPending
  - javaWorkerPending
  - appConcurrencyWait
  - driverPoolCheckout
  - dbExecution
  - cdcConsumerLag
measurement:
  traffic:
    - incomingRequestsPerSecond
    - completedOperationsPerSecond
    - attemptsPerBusinessIntent
  latency:
    - httpP50
    - httpP95
    - httpP99
    - appQueueWaitP95
    - poolCheckoutWaitP95
    - databaseRoundTripP99
  saturation:
    - queueDepthByStage
    - oldestWaitAge
    - activeAndAvailableConnections
    - cpuAndIoPerShard
    - networkAndCompaction
  outcome:
    - successful
    - businessRejected
    - overloadRejected
    - timedOut
    - cancelled
    - unknownWriteOutcome
  replicationAndAsync:
    - replicaApplyLag
    - cdcOldestUnprocessedAge
    - searchVisibilityLag
resilience:
  boundedRetries: true
  backoffAndJitter: true
  admissionControl: true
  idempotencyForWrites: required
  gracefulCancellation: required
alerts:
  - userFacingSloViolation
  - increasingQueueAge
  - sustainedInputOutputImbalance
  - persistentReplicaLag
  - retentionMarginAtRisk
  - highRetryAmplification
experiments:
  - stableRateSweep
  - openLoopBurst
  - hotKeySkew
  - nodeFailover
  - cacheMissStorm
  - cdcSinkSlowdown
  - transactionContention
~~~

This is a **descriptive YAML schema for an observability contract**, not a drop-in configuration for Spring, Micrometer, MongoDB, or Prometheus. Map fields to the actual metrics APIs of your engine and driver versions.

## 132. Conclusion

In distributed NoSQL systems, "slow database" is usually a **chain of queues** rather than one slow command. Requests can wait on workers, driver pools, server selection, DB CPU/IO, consistency acknowledgments, or downstream CDC pipelines. Whenever arrival rate outpaces processing rate, queue age climbs, p99 degrades, and retries can amplify load.

A reliable approach must:

- **Measure each stage:** arrival, queue wait, execution, completion, retries, and asynchronous post-processing.
- **Distinguish concurrency from capacity:** more threads or connections do not automatically make the database stronger.
- **Find saturation points:** p99, rejections, queue growth, and resource headroom matter more than peak QPS.
- **Inspect distributions:** hot keys, tenant cohorts, shards, regions, and long-running queries.
- **Bound work:** bounded queues, concurrency caps, admission control, deadlines, and backoff.
- **Protect correctness:** idempotency, durable ACKs/checkpoints, conditional writes, and classification of unknown outcomes.
- **Test degradation modes:** cache outages, leader failovers, replica lag, bursts, slow CDC sinks, and hot-key contention.

> **Do not raise pool sizes or timeouts just to hide queues. Measure where queues form, identify why processing cannot keep up with arrivals, and pick interventions that stabilize the system without losing or duplicating business data.**

With clear observability, operations teams know when to add capacity, when to fix queries/indexes, when to tighten concurrency, and when to shed excess load temporarily to protect SLOs for remaining traffic—rather than reacting blindly to a single CPU or QPS number.
