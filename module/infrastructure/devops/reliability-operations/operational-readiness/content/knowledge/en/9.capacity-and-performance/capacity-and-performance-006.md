# Evaluating Connection Pools, Thread Counts, and Resource Contention

A service can pass functional tests and still degrade severely under production load. The cause often lies not in a single isolated component, but in how the service consumes finite resources: database connections, HTTP connections to dependencies, request-handling threads, workers, CPU, memory, I/O, and shared locks. When a pool exhausts, requests queue up; when queues are unbounded, latency and memory climb until the system becomes unresponsive.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, evaluating connection pools, thread counts, and resource contention is part of proving a service is operationally ready for production. The module examines ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore, teams must identify resource limits, measure behavior under load, recognize bottlenecks, and prepare load-throttling controls. The Operational Readiness Review (ORR) requires evidence that pool and concurrency settings align with dependency capacity, infrastructure bounds, and quality targets.

The goal is not maximizing connections or threads. Larger pools can overload databases; more threads can worsen context switching, memory usage, and lock contention; longer queues can mask overload until requests miss deadlines. Right-sizing lets the service hit required throughput with predictable latency, keep resources within bounds, and recover when a dependency slows down or fails.

## 1. Understanding Finite Resources

A single request can consume multiple resources sequentially: accepting a socket, claiming a worker slot, acquiring a connection from a pool, reading/writing the database, calling an HTTP dependency, waiting on locks, and serializing the response. Each resource has distinct limits and hold durations.

| Resource | Consumed By | Exhaustion or Contention Signs |
|---|---|---|
| Database connections | Requests, transactions, workers, batches | Rising pool wait, acquisition timeouts, DB connection limit hit |
| HTTP/client connections | Calling providers or internal services | Rising pending acquires, connect timeouts, socket exhaustion |
| Threads/platform threads | Request handlers, executors, schedulers | Active thread pool at max, growing queues, thread starvation |
| Worker/concurrency slots | Consumers, jobs, async tasks | Growing backlog, processing lag, long task waits |
| CPU | Parsing, compute, compression, encryption, GC | CPU saturation, run queue, throttling, rising latency |
| Heap/native memory | Objects, buffers, thread stacks, runtime | GC pauses, allocation pressure, OOM, memory growth |
| Disk/network I/O | Databases, logs, storage, message brokers | I/O wait, queue depth, throughput or bandwidth ceilings |
| Locks/semaphores | State synchronization or resource guards | Lock waits, contention, deadlocks, prolonged critical sections |
| File descriptors/sockets | Network clients, files, connections | Too many open files, abnormal socket state growth |

Evaluation must cover the entire path. A database pool might look unsaturated while requests stall because threads are held waiting on an HTTP provider. A thread pool might have idle slots while every worker waits on a lock. A pod with low average CPU can suffer brief CPU limit throttling intervals that drive up p99 latency.

## 2. Defining Workloads and Measurement Boundaries

Before sizing pools, understand the types of load the service receives and what resources each work class uses.

### 2.1. Classifying Workloads

| Workload Type | Characteristics | Typically Sensitive Resources |
|---|---|---|
| Online requests | Many short requests with latency SLOs | Threads/request slots, DB/HTTP pools, CPU |
| Long requests | Hold resources for extended durations | Threads, connections, memory, and deadlines |
| Consumers/events | Bursty arrivals, background processing | Worker concurrency, brokers, DB pools, queues |
| Batches/periodic jobs | Potentially large read/write volumes | DB connections, I/O, CPU, memory, and locks |
| Streaming | Long-lived connections, continuous data | Sockets, buffers, event loops, memory |
| Scheduled maintenance | Infrequent but potentially heavy | I/O, DB locks, CPU, and contention with online traffic |

Avoid sharing a single pool or executor across all workload types if one class can starve another. For example, a reconciliation job spawning hundreds of concurrent tasks can drain a DB pool shared with an order-creation API. Separate pools, concurrency limits, quotas, or execution schedules may be necessary.

### 2.2. Defining Load Units

Record the required quantities:

- Inbound requests per second (arrival rate), peak rate, and burst duration.
- Concurrent requests and processing-time distributions.
- Database/dependency calls per request.
- Connection hold duration—not just query execution time.
- Tasks spawned per request and how tasks complete.
- Read/write ratios, transaction durations, and data sizes.
- Background load, batch schedules, consumer replays, and operational tasks.
- Projected load growth, seasonality, and scaling speed.

Distinguish throughput from concurrency. Throughput is completed work per unit time; concurrency is active work at the same instant. Two systems with identical throughput can require vastly different concurrency if resource hold times differ.

### 2.3. Measuring Wait Time and Usage Time Separately

In a pool, waiting to acquire a resource differs from holding it after acquisition. For instance, a request might wait 150 ms for a DB connection, hold it 20 ms to run a query, and then wait 500 ms on an HTTP provider. Measuring only total request duration obscures which pool is queuing.

For every pool, measure:

- Acquire/wait time.
- Hold/lease duration.
- Active work execution time while holding the resource.
- Active, idle, pending, and total allocated counts.
- Acquire timeouts, validation failures, and connection resets.

Separating these metrics reveals whether a pool is too small, a dependency is too slow, connections are held too long, or the application spawns too much concurrent work.

## 3. Using Little's Law to Estimate Concurrency

Little's Law describes the relationship between average work in a system, arrival rate, and average residence time:

\[
L = \lambda W
\]

Where:

- `L` is the average number of work items in the system.
- \(\lambda\) is average throughput/arrival rate, in work items per second.
- `W` is average time a work item stays in the system, in seconds.

For example, a service receives an average of 250 requests/second and each request holds a database connection for an average of 40 ms. Estimated average connection occupancy is:

\[
L_{db}=250\times0.040=10
\]

The result of 10 connections represents average occupancy under those assumptions—not a recommendation to set pool size to 10. Design must also factor in peak traffic, bursts, hold-time distributions, queries per request, transactions, background work, wait times, headroom, and database limits.

If only 60% of requests touch the database, or each request acquires connections across multiple phases, calculate using actual acquisition counts and per-phase hold durations. Never plug total request duration into `W` for a DB connection if the request waits on networks or runs CPU work after returning the connection.

### 3.1. From Occupancy to Pool Sizing

A pool must be large enough to absorb required concurrency without excessive queuing, while total connections across all replicas stay within the database budget. Check:

- Average occupancy and peak occupancy.
- p95/p99 connection hold time.
- Arrival bursts and burst durations.
- Maximum replicas during autoscaling.
- Connections for migrations, admin tools, monitoring, backups, and other services.
- Real database connection limits and failover reserves.

Pools cannot be sized solely from a formula based on CPU cores or request rates. Use calculations to form an initial hypothesis, then test under load and validate with database telemetry.

### 3.2. Defining a System-Wide Connection Budget

Calculate maximum possible open connections when all replicas and workloads run simultaneously:

\[
C_{total}=\sum_{i=1}^{n}(R_i\times P_i)+C_{other}
\]

Where `R_i` is maximum replicas of workload `i`, `P_i` is max pool size per replica, and `C_other` covers connections outside those pools.

For example, if a service can scale up to 6 replicas with a max DB pool of 20 connections each, that service alone can open 120 connections. If the database limit is 180 connections, room must remain for other services, jobs, migrations, monitoring, and operators. Setting pool size to 20 based purely on per-pod config ignores total system load.

Illustrative budget breakdown:

| Consumer Group | Expected Max Connections |
|---|---:|
| Order API: 6 replicas × 20 | 120 |
| Reconciliation worker | 15 |
| Reporting job | 10 |
| Monitoring/admin/migrations | 10 |
| Headroom/failover reserve | 25 |
| **Total** | **180** |

This is an illustrative allocation, not a prescription for any specific database. Confirm server limits, memory per connection, workload profiles, and database load tolerance. If total budget exceeds limits, reduce concurrency, isolate workloads, add appropriate pooling proxies, or scale database capacity after assessment.

## 4. Evaluating Database Connection Pools

Database pools reuse open connections to avoid per-query connection setup costs. Pools also throttle concurrent operations from the application to the database. Too small a pool queues requests in the app; too large a pool can overwhelm the database.

### 4.1. Key Parameters

| Parameter | Meaning | Operational Question |
|---|---|---|
| `maximumPoolSize` | Maximum connections in the pool | Does total across all replicas stay within the DB budget? |
| `minimumIdle` | Target/minimum idle connections per implementation | Are too many unused connections held open? |
| `connectionTimeout` | Maximum wait time to acquire a connection | Does it fit inside the request deadline? |
| `idleTimeout` | Idle duration before a connection can be evicted | Does it align with DB/proxy idle policies? |
| `maxLifetime` | Maximum age of a connection in the pool | Does it prevent the server/proxy from closing connections first? |
| `validationTimeout` | Time allowed to validate a connection | Will it slow down acquires during DB degradation? |
| Leak detection | Flags connections held too long | Does the threshold catch leaks without false-alarm noise? |
| Initialization/fail-fast | Behavior during pool startup or when DB is unready | How do retry/backoff and readiness behave? |

Parameter names and semantics vary by pool implementation. HikariCP, Apache DBCP, and driver pools handle idle connections, lifetimes, and validation differently. Consult documentation for the exact version deployed.

### 4.2. Connection Acquisition Timeouts

Once a pool hits max size, incoming requests wait for a connection to return. Waiting too long triggers an acquire timeout. An overly long timeout pins requests and threads, propagating queues across layers. An overly short timeout rejects requests during brief bursts the system could otherwise absorb.

Choose acquisition timeouts within the request deadline budget. If total request deadline is 2 seconds, a request cannot wait 2 seconds on the pool before starting its query. Leave margin for execution, other dependencies, and response serialization. Asynchronous workers may have different deadlines from online requests, yet still require bounded work age.

### 4.3. Connection Leaks and Holding Connections Too Long

Connection leaks occur when code acquires a connection and fails to return it properly. Use `try-with-resources` or framework transaction management to ensure connections close/return across both success and error paths.

Cases that are not strict leaks yet produce similar symptoms:

- Keeping a database transaction open while calling an HTTP provider.
- Slowly streaming a cursor/ResultSet while holding a connection.
- Queries blocked by locks or I/O.
- Threads pausing long durations while holding connections.
- Exception handlers skipping cleanup.
- Batches holding a single connection across excessive records.

Monitor connection hold duration, leak detection alerts, transaction durations, and stack traces of long-held connections. Avoid overly aggressive leak-detection thresholds in production if they generate log noise and overhead.

### 4.4. Pools Cannot Expand Database Capacity Indefinitely

When a database is saturated on CPU, I/O, or locks, enlarging the pool runs more concurrent queries and intensifies contention. Throughput may plateau or drop while latency and timeouts surge. Find the saturation point via load testing, then size pools/concurrency in the stable throughput zone with headroom.

When workloads mix radically different queries, separate pools or workload classes so long reporting queries cannot exhaust connections needed by transactional APIs. Govern the overall database budget rather than letting each pool tune its max independently.

## 5. Evaluating HTTP and Other Connection Pools

Applications typically rely on multiple pools beyond databases: HTTP clients, gRPC channels, Redis, broker producers/consumers, LDAP, or storage clients. Each has distinct lifecycles and semantics.

### 5.1. HTTP Client Pools

For HTTP clients, inspect:

- Maximum total connections and maximum per route/host.
- Pending acquire counts and acquire timeouts.
- Connect, TLS handshake, and response/read timeouts.
- Keep-alive and idle connection eviction.
- Connection reuse ratio and connection churn.
- Retries, redirects, proxies, and circuit breakers.

If all traffic hits a single provider, the per-host cap can bottleneck even when total pool slots remain. Conversely, an oversized total pool can flood the provider with sockets and concurrent requests, breaching their quotas.

### 5.2. gRPC and Connection Reuse

gRPC typically multiplexes HTTP/2 streams over one or a few channels. One TCP connection can carry many streams; channel count does not equal concurrent requests. Check concurrent-stream limits, flow control, channel lifecycle, and load balancing. Opening a channel per request causes connection churn and TLS overhead.

### 5.3. Redis, Broker, and Storage Clients

For Redis, evaluate max clients, pool wait, command latency, pipeline/batch sizes, and connection hold durations. For brokers, separate producer connections, consumer connections, consumer concurrency, and partition assignments. For object storage, inspect connection reuse, multipart concurrency, retries, and bandwidth.

Never copy a single pool number across different client types. Understand library semantics, protocols, and server caps; measure load from the application to real or equivalent dependencies.

## 6. Evaluating Thread Pools and Execution Models

Thread pools cap concurrent tasks on an executor. Size pools based on work type, CPU time, I/O wait, resource caps, and deadlines.

### 6.1. CPU-Bound vs. I/O-Bound

**CPU-bound** work primarily consumes CPU—encryption, compression, image processing, heavy computation, or large serialization. Raising threads past available CPU increases context switching and CPU contention without proportional throughput gains.

**I/O-bound** work spends most time waiting on databases, HTTP, files, or brokers. Concurrent tasks may exceed CPU core counts because threads spend time blocked on I/O. However, more threads do not speed up slow dependencies; they increase connection counts, memory, and downstream pressure.

Do not apply "threads equal core count" to every executor. For CPU-bound work, starting near available cores makes sense for measurement. For I/O-bound work, estimate from wait-to-CPU ratios, then test under load. Always cap concurrency by dependency budgets and memory.

### 6.2. Platform Threads vs. Virtual Threads

Platform threads map to OS resources and carry significant memory and scheduling overhead. Java virtual threads allow lightweight threads for blocking I/O tasks, but they do not create extra CPU, database connections, file descriptors, or downstream capacity.

When using virtual threads:

- Still cap concurrency toward databases and providers using pools, semaphores, or bulkheads.
- Check blocking calls and native/synchronized code that may pin carrier threads depending on runtime version.
- Do not spawn millions of concurrent tasks holding large payloads or buffers.
- Monitor heap, native memory, pinned threads, schedulers, and resource wait times.
- Test on the exact JDK and framework versions targeted for production.

Virtual threads reduce thread overhead for blocking I/O, but they never replace backpressure or resource bounds.

### 6.3. Event Loops and Reactive Runtimes

Event loops handle many events on a small thread pool. Running blocking calls or long CPU tasks on an event-loop thread stalls all other requests sharing that loop. In reactive stacks, offload blocking work to dedicated schedulers and cap concurrency at boundaries.

Evaluate:

- Event-loop thread counts and utilization.
- Pending task queues and scheduling delays.
- Blocking-call detection.
- Bounded elastic/worker scheduler sizes and queue limits.
- Connection pools and downstream concurrency.
- Whether backpressure propagates end-to-end or breaks at adapters.

Never add event-loop threads merely to absorb a blocking dependency. Locate the blocking path and move it to an appropriate executor.

## 7. Queues, Executors, and Backpressure

Thread pools typically pair with queues holding waiting tasks. Unbounded queues let systems accept more work than they can finish, inflating memory and stretching latency.

### 7.1. Choosing Bounded Queues

For each executor, document:

- Core/max thread counts.
- Queue type and capacity.
- Rejection policy when the queue fills.
- Task timeouts/deadlines and cancellation of expired tasks.
- Shutdown behavior and task draining.
- Task priority/fairness if applicable.
- Metrics for active threads, queue size, wait time, and rejected counts.

Size queue capacity around maximum business-tolerable wait time. When a queue fills, reject early, throttle, return retryable errors, or move work to a durable queue per contract. Avoid silently buffering tasks indefinitely.

### 7.2. Rejection Policies

Common policies include immediate rejection, running on the caller thread, dropping oldest tasks, or dropping newest tasks. Each carries side effects. Caller-runs provides backpressure yet pulls request threads into background work; dropping oldest tasks can discard critical jobs; immediate rejection requires clear error semantics.

For business work that must not be lost, never rely solely on in-memory queues if process restarts drop tasks. Use durable queues or database-backed job stores with clear retry and DLQ rules.

### 7.3. End-to-End Backpressure

Backpressure works only when limits reach the load source. If an API accepts unlimited requests and pushes them into a bounded executor, the executor fills while heap still buffers millions of requests or payloads. Enforce bounds across ingress/API, semaphores, queues, broker producers, and consumers.

Define overload responses:

- HTTP 429/503 with appropriate retry guidance.
- Rejecting message publishes or applying producer flow control.
- Throttling consumer concurrency to protect downstream systems.
- Capping batch sizes or replay rates.
- Pausing non-essential features under overload.

Never retry immediately upon receiving an overload response; apply backoff and jitter to avoid triggering fresh bursts.

## 8. Analyzing Resource Contention

Contention happens when multiple tasks compete for a finite resource or shared state. It can appear even at low average CPU.

### 8.1. CPU Contention

Symptoms include sustained high CPU utilization, growing run queues, throttling, heavy context switching, and rising latency. In containers, CPU limits trigger quota throttling even if nodes have spare CPU in other intervals. Monitor usage, limits, throttled time, and node-level contention.

Mitigations include reducing CPU-bound concurrency, optimizing algorithms, adjusting CPU requests/limits per capacity models, isolating workloads, or tuning batches. Scaling replicas without checking total downstream connections can shift the bottleneck from CPU to the database.

### 8.2. Memory Contention and Garbage Collection

Threads, queues, request bodies, response buffers, caches, and connection pools all consume memory. Large queues retain tasks and payloads; high thread counts inflate stack/native memory; large pools hold buffers and state. Heap pressure triggers frequent GC or long pauses; native memory pressure can trigger OOMs even when heap looks free.

Monitor heap occupancy, allocation rate, GC pauses/frequency, native memory, thread counts, direct buffers, queue sizes, and container memory. Check peak memory during bursts and rollouts, not just steady state.

### 8.3. Lock Contention and Deadlocks

Lock contention occurs when threads compete for monitors, mutexes, row locks, or advisory locks. Deadlocks arise from circular resource waits.

Signs include thread dumps showing many `BLOCKED`/`WAITING` threads on the same lock, rising DB lock waits/deadlocks, long transactions, and falling throughput despite moderate CPU.

Reduce contention by shortening critical sections, avoiding network calls while holding locks or transactions, narrowing lock scope, using optimistic concurrency where appropriate, standardizing lock acquisition order, and partitioning data. Never replace locks with infinite retries; transaction retries need caps and idempotency.

### 8.4. I/O and Network Contention

Disk throughput, IOPS, `fsync` latency, network bandwidth, packet loss, and connection tracking can cap capacity. Databases can stall on storage latency even when query plans are unchanged. Heavy telemetry exporters or log bursts can contend with primary traffic for network or disk.

Separate application metrics from infrastructure metrics: query latency, storage latency, I/O wait, network retransmits, packet drops, bandwidth, file descriptors, and socket states. Isolate heavy jobs or trim redundant logs/telemetry if they interfere with primary traffic while retaining essential operational visibility.

## 9. Isolating Workloads and Protecting Dependencies

One work class must not monopolize shared service resources if doing so disrupts higher-priority journeys.

Common controls:

- **Bulkheads:** separate executors/pools or concurrency budgets for distinct dependencies or workloads.
- **Semaphores:** cap concurrent operations accessing a resource.
- **Rate limits:** cap request or work rates per caller/tenant.
- **Circuit breakers:** temporarily stop calling a persistently failing dependency.
- **Queue partitions/priorities:** segregate work by type or criticality.
- **Resource quotas:** cap CPU, memory, connections, and storage per workload.
- **Admission control:** accept new work only when capacity exists to finish within deadlines.

For example, a transactional API and reporting batch share a database. Cap batches at 5 connections during off-peak windows while keeping the API's dedicated pool within budget. Ensure combined pools plus other workloads stay under the DB ceiling. Dedicated pools do not create extra database capacity; they stop one workload from starving another's allocation.

## 10. Configuring Pools and Threads Within an Overall Budget

A service often runs multiple pools and executors. Build a summary table instead of configuring each in isolation.

| Component | Max per Replica | Max Replicas | Total Potential Concurrency | External Limit |
|---|---:|---:|---:|---|
| JDBC pool | 20 | 6 | 120 DB connections | DB connection budget |
| HTTP provider A | 30 | 6 | 180 connections/requests per client semantics | Provider quota/concurrency |
| Worker executor | 40 | 6 | 240 tasks | CPU, memory, DB pool, and queue |
| Reconciliation executor | 5 | 2 | 10 tasks | DB locks and provider quota |
| Telemetry exporter | Per SDK config | 6 | Per batch/queue | Collector capacity and network |

Numbers are illustrative, not prescriptions. Distinguish connections from concurrent requests: HTTP/2 multiplexes many streams on one connection; brokers can share one connection across channels; worker tasks can wait without holding a connection. Use each library's exact units.

### 10.1. Autoscaling Multiplies Total Pool Size

As replicas scale up, total connections and threads scale up too. If each pod allows 30 max connections and autoscaling grows from 3 to 12 pods, potential open connections jump from 90 to 360. The database can overload precisely when autoscaling tries to handle rising traffic.

Evaluate using max replicas plus rollout surge replicas, not normal replica counts alone. If rollouts run old and new ReplicaSets simultaneously, include connections from both versions. Consider connection proxies, smaller per-pod pools, autoscaling caps, admission control, or dynamic pool budgets based on replica counts.

### 10.2. Startup Storms and Connection Churn

When many pods start simultaneously, pools can open connections all at once, overwhelming databases or identity providers. High `minimumIdle` amplifies startup bursts. When pods scale down, abruptly closed connections can disrupt in-flight transactions.

Use staggered startups, capped connection initialization, retries with backoff/jitter, and readiness probes that succeed only once essential dependencies are ready. Never let liveness probes restart fleets of pods because a dependency is briefly slow; distinguish readiness from liveness.

## 11. Instrumentation and Dashboards

Dashboards should show pool utilization, how long requests wait, and whether dependencies have capacity for extra load.

### 11.1. Connection Pool Metrics

- Active, idle, total, and pending/waiting connections.
- Acquire latency percentiles.
- Connection usage/hold duration.
- Acquire timeouts, validation failures, and connection creation errors.
- Connection leak warnings.
- Database active sessions, max connections, query latency, lock waits, and transaction durations.

### 11.2. Thread/Executor Metrics

- Active threads, current/max pool size, and thread creation rate.
- Queue depth, queue wait time, and task age.
- Rejected, cancelled, and timed-out tasks.
- Task execution duration by work type.
- Thread states, blocked time, deadlocks, and context switches where available.
- Event-loop scheduling delay and blocking call counts on reactive runtimes.

### 11.3. Resource Metrics

- CPU usage, throttling, run queue, and node pressure.
- Heap, native memory, allocation rate, and GC pauses.
- Disk IOPS/latency, I/O wait, and filesystem capacity.
- Network throughput, retransmits, packet drops, and sockets/file descriptors.
- Container restarts, OOM kills, and readiness failures.

### 11.4. Connecting to SLIs/SLOs

Pool wait, thread queue time, and CPU are diagnostic indicators. Primary SLIs should still reflect user behavior—success rate, latency, completion deadlines, or processing lag. For instance, rising pool wait alerts should be evaluated alongside API p95/p99 latency and error rates to judge actual user impact.

Segment dashboards by service, operation, dependency, replica/region, and workload class. Avoid high-cardinality labels like request ID or user ID. State units, aggregations, and metric limits clearly so on-call responders interpret them accurately.

## 12. Setting Alerts and Action Thresholds

No universal pool or thread percentage fits every system. Thresholds must reflect normal load, headroom, SLOs, response time, and impact upon exhaustion.

Signals worth alerting on:

- Prolonged or steadily rising pending connection acquires.
- Connection acquisition timeouts exceeding thresholds.
- Active connections pinned near max while latency climbs.
- Executor queue age exceeding deadlines.
- Rising rejected or timed-out tasks.
- Sustained CPU throttling or memory pressure.
- Rising DB lock waits/deadlocks, connection usage, or query latency.
- Rising consumer lag and oldest message age.
- One workload degrading SLIs of a higher-priority workload.

Alerts need owners, severities, dashboards, and runbooks. Brief pool spikes over a few seconds may be harmless bursts; sustained pending acquires paired with rising request latency carry real signal. Combine durations, rates of change, and multi-metric conditions to cut false positives.

## 13. Capacity and Contention Testing Workflow

Configuration tuning must rest on representative load and repeatable experiments.

### 13.1. Preparing Tests

- Build a workload mix reflecting production traffic: online requests, consumers, and batches.
- Define target throughput, latency percentiles, error rates, and run duration.
- Use datasets with realistic sizes and distributions.
- Simulate max replica counts or calculate total concurrency accurately.
- Configure dependencies as close to production as feasible.
- Collect metrics across application, pools, database, runtime, and infrastructure.
- Set abort thresholds to protect shared environments.

### 13.2. Test Types

| Test | Objective | What to Observe |
|---|---|---|
| Load test | Evaluate expected load | Throughput, latency, pool occupancy, CPU/memory |
| Stress test | Find saturation points and failure modes | Queue growth, timeouts, rejections, recovery |
| Spike test | Verify sudden bursts | Startup/connection storms, autoscaling lag, backpressure |
| Soak test | Catch leaks and long-term decay | Pool/thread/memory trends, connection churn, GC |
| Dependency degradation | Simulate slow or failing DB/provider | Pool hold times, retry amplification, bulkheads |
| Contention test | Induce controlled lock/CPU/I/O contention | Lock waits, throttling, throughput collapse |
| Recovery test | Recover after load drops or dependency heals | Queue drain, pool recovery, SLIs returning to normal |

### 13.3. Varying One Factor Under Control

When tuning pool sizes or thread counts, vary one factor at a time or use a controlled test matrix. Record config revisions, replica counts, data sizes, and dependency states. Changing pools, threads, CPU, and replicas simultaneously hides what drove improvements or regressions.

Do not judge solely by peak throughput. Inspect the stable operating plateau before saturation, burst tolerance, recovery speed, and slow-dependency impact. A config hitting target throughput with spiking p99 latency and zero headroom may be unsafe for production.

## 14. Bottleneck Analysis Example

Suppose an API runs 6 replicas, each with max JDBC pool 20, max HTTP client pool 30, and max 50 executor threads. Under rising traffic, API p99 jumps from 300 ms to 4 seconds; active DB connections hover near 120; pending acquires climb; database CPU runs high and lock waits rise.

Do not jump to concluding the JDBC pool of 20 is too small. Telemetry shows all 120 connections are busy while the database already faces CPU/lock pressure. Raising pool size to 40 per replica pushes total connections to 240 and worsens contention. Investigate query plans, transaction durations, locks, batch workloads, and connection hold times. If connections sit open during provider HTTP calls, shortening transactions can improve performance markedly without enlarging the pool.

Investigation steps:

1. Compare request rate, DB acquires per request, and connection hold duration.
2. Check whether pending acquires rose before or after DB query latency spiked.
3. Inspect active sessions, lock waits, slow queries, and DB CPU/I/O.
4. Capture thread dumps to see whether threads wait on DB, HTTP provider, or internal locks.
5. Check whether batches or consumers share the pool and generate bursts.
6. Test lowering batch concurrency, shortening transactions, or tuning queries in a test environment.
7. Re-measure throughput, p95/p99, pool wait, and DB headroom.

If the DB is already saturated, lowering concurrency can actually raise completed throughput by easing contention and waits. If the DB still has headroom while a tiny pool causes pending acquires despite low DB active sessions, raising the pool under control can make sense. Let evidence distinguish the two cases.

## 15. Illustrative Configuration Examples

The example below illustrates setting pool and timeout parameters in a Java service using HikariCP. Replace all values using capacity test results and the real system's database budget.

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 1000
      validation-timeout: 500
      idle-timeout: 600000
      max-lifetime: 1800000
      pool-name: order-api-db
```

Never copy sample figures without factoring in replica counts and the DB budget. `connection-timeout` must fit the request deadline; `max-lifetime` must sit below any DB/proxy lifetime limit; `minimum-idle` shapes startup connection bursts and idle connection overhead. Confirm exact parameters and units for your HikariCP version.

A bounded executor can follow similar principles:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    16,
    60,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
```

This example illustrates only bounded queuing and a rejection policy. Core/max threads, queue capacity, and rejection behavior must match actual workloads, deadlines, and resources. When full, callers must handle `RejectedExecutionException` per contract; never swallow exceptions or return false successes.

## 16. Runbook for Pool Exhaustion or Thread Starvation

Runbooks must guide responders to pinpoint which pool exhausted, which work holds resources, and which dependency bottlenecks.

Reference investigation sequence:

1. Identify affected SLIs, operations, regions, and start time.
2. Check request rate, throughput, p95/p99, and error/timeout rates.
3. Determine which pool shows pending acquires or active counts pinned at max.
4. Check hold durations, query latency, dependency latency, and timeouts.
5. Capture thread dumps or executor metrics to classify `RUNNABLE`, `BLOCKED`, and `WAITING` states.
6. Check CPU throttling, heap/native memory, GC, I/O, and network.
7. Inspect DB sessions, lock waits, deadlocks, slow queries, and connection caps.
8. Identify any batches, consumers, or retry storms consuming resources.
9. Apply safe load-shedding actions: throttle, lower worker concurrency, pause batches, shed noncritical load, or apply verified scaling.
10. Verify SLIs recover, queues drain, and pools regain headroom.
11. Log config/scale changes, expiration windows, and rollback plans.

Never bump pools or threads blindly during timeouts. If a dependency is saturated, raising concurrency intensifies the outage. Every emergency change must respect operational permissions, carry audit trails, and undergo post-incident review.

### 16.1. Symptom and Mitigation Reference Table

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| High DB pool pending, low DB active | Pool too small, connection leak, app holding connections | Hold duration, leak detection, acquire paths |
| High DB pool pending, high DB CPU/locks | Database saturated or slow queries | Slow queries, locks, I/O, concurrency, and batches |
| High HTTP pool pending | Slow provider, low per-host cap, unclosed response bodies | Provider latency, per-route pool, connection reuse |
| Executor queue growing, active=max | Slow tasks or insufficient concurrency | Task duration, blocking dependencies, rejections |
| High thread count, low CPU | Threads waiting on I/O/locks or unbounded pool | Thread dumps, blocked/waiting counts, queue age |
| High CPU, flat throughput | CPU saturation, context switching, or lock contention | Run queue, profiling, throttling, critical sections |
| Memory growing over time | Retained queues/payloads, leaks, thread/native buffers | Heap dumps/profiles, queue sizes, GC, native memory |
| Latency jumps after autoscale | Total pool exceeds dependency budget, startup storm | Replica count, total connections, startup metrics |
| Batches slow down API | Shared resources/pools, locks, or I/O contention | Workload isolation, DB budget, scheduling |

## 17. Incorporating Pool and Contention Assessment into the ORR

Reviewers need proof that settings reflect real loads and limits, preserve headroom, enforce throttling, and expose overload visibility.

| ORR Question | Evidence to Inspect |
|---|---|
| Are workloads and peaks/bursts described? | Traffic profiles, workload mix, forecasts, and capacity model |
| Are pool sizes summed across total replicas? | Connection budget, autoscaling max, rollout surges, and dependency limits |
| Are connection acquire/hold times measured? | Pool metrics, DB session metrics, traces, and load tests |
| Are threads/executors bounded? | Runtime config, bounded queues, rejection behavior, and thread metrics |
| Are CPU-bound and I/O-bound workloads separated? | Profiling, thread dumps, load tests, and runtime models |
| Can batches/consumers disrupt critical APIs? | Bulkheads/quotas, concurrency limits, and mixed-workload tests |
| Is backpressure enforced under overload? | Rate limits, admission control, queue caps, and overload tests |
| Has resource contention been tested? | Stress/soak/spike/lock tests and recovery evidence |
| Do SLIs/SLOs reflect impact? | Dashboards, latency/error/completion SLIs, and alerts |
| Do runbooks cover pool exhaustion? | Runbooks, on-call ownership, operator permissions, and drills |
| Do configs have owners and change control? | Config inventory, change records, rollbacks, and config revisions |

Release-blocking conditions include: aggregate pools exceeding dependency limits, unbounded queues, thread starvation under expected load, missing backpressure, lack of pool-exhaustion visibility, or batches capable of disrupting critical business traffic. Exceptions require authorized risk acceptance with defined scope, mitigations, and deadlines.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sizing pools for a single replica | Total connections breach DB budget when scaling | Calculate across max replicas and all workloads |
| Enlarging pools when DB is saturated | Worsens contention and latency | Check DB headroom, locks, and queries before enlarging |
| Setting threads equal to cores for all tasks | Starves I/O workloads or oversubscribes CPU workloads | Classify workloads and measure CPU/wait times |
| Unbounded queues | Memory grows and latency stretches | Bounded queues, deadlines, and rejection/backpressure |
| Sharing pools across APIs and batches | Batches starve critical traffic | Bulkheads, separate pools/concurrency budgets |
| Holding connections during network calls | Increases hold time and drains pools | Commit/return connections before dependency calls where semantics allow |
| Not measuring acquire wait and hold duration | Cannot tell a small pool from a slow dependency | Instrument each phase separately |
| Relying on average CPU | Misses throttling, locks, and tail latency | Track run queues, throttling, locks, and percentiles |
| Assuming virtual threads remove all limits | DB, sockets, and CPU can still exhaust | Cap downstream concurrency and memory |
| Autoscaling without summing total pools | Scale-out overloads databases/providers | Factor in max replicas, surges, and connection budgets |
| Skipping soak/recovery tests | Misses leaks and long-term backlogs | Run soak, spike, and recovery tests |

## 19. Assessment Completion Criteria

The assessment can enter ORR when these conditions hold:

1. Workload mix, peak rates, bursts, concurrency, and dependency calls are documented.
2. Connection pools are sized around hold times, max replicas, and dependency budgets.
3. Acquire timeout, idle, lifetime, validation, and leak-detection settings are justified.
4. Threads/executors are capped with bounded queues, deadlines, and clear rejection behavior.
5. CPU-bound, I/O-bound, event-loop, and blocking work are properly classified.
6. Pools/concurrency are isolated wherever workloads can interfere.
7. CPU, memory, GC, I/O, network, and lock contention have suitable telemetry.
8. Backpressure, admission control, or load shedding activates at limits.
9. Load, stress, spike, soak, dependency degradation, and recovery tests match risk.
10. Dashboards/alerts link pool saturation to SLIs/SLOs with supporting runbooks.
11. Aggregate concurrency during autoscaling/rollouts stays within approved caps.
12. Owners, config revisions, test evidence, and rollback procedures are documented.

When pools, threads, and resources are managed as a unified budget, teams spot bottlenecks before production, keep critical workloads running under rising load, and avoid amplifying outages through uncontrolled concurrency. Measurement and test evidence let the ORR make deployment decisions grounded in real service and dependency capacity.
