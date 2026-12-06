# Observing Thread Pools, Connection Pools, and Queues

A REST API may still return `200 OK` for most requests while latency climbs steadily, then abruptly erupt with `503 Service Unavailable` and timeouts. CPU need not be high, nor the database down. The culprit may be **exhausted request worker threads**, **threads queued waiting for database connections**, or **job queues growing faster than workers drain them**. Observing only request rates and HTTP error codes makes it very hard to locate the bottleneck.

In the **INTEGRATION_API_REST** module, resources, URIs, methods, and HTTP status codes define the API contract. The **Observability** chapter extends that contract to behavior under load: for latency, pagination, caching, idempotency, authorization, and error handling to remain reliable, operators must observe **resource utilization, wait times, saturation, and overload rejection behavior**. This lesson focuses on Java/Spring Boot, Micrometer, Actuator, Prometheus, and synchronous or asynchronous REST workloads.

## 1. Objectives and Real-World Scenario

After this lesson, learners can:

1. Distinguish **thread pools**, **connection pools**, **in-memory queues**, and **durable queues** (databases, brokers).
2. Read and interpret *active*, *idle*, *pending*, *queue depth*, *oldest age*, *wait duration*, *rejections*, *throughput*, and *latency*.
3. Configure executor, HikariCP, and HTTP server observability in Spring Boot; write core PromQL queries and correlate metrics with logs and traces.
4. Spot saturation, thread starvation, connection leaks, head-of-line blocking, and unbounded backlog growth without jumping to conclusions from a single gauge.
5. Design bounded queues, timeouts, backpressure, HTTP `429`/`503`/`202`, bounded retries, and SLO-aligned alerts.
6. Test saturation in a controlled manner, build runbooks, and safeguard sensitive data inside observability systems.

Suppose `POST /api/v1/orders` must check inventory, persist the order, and dispatch a notification job. Typical architecture:

~~~mermaid
flowchart LR
    C["Client / Gateway"] -->|"HTTP request"| T["Request thread pool"]
    T -->|"SQL"| P["HikariCP connection pool"]
    P --> D[("Database")]
    T -->|"Write job/outbox"| Q[("Durable queue")]
    Q --> W["Worker / Executor"]
    W --> S["Email / Partner API"]
    M["Metrics + Logs + Traces"] -.-> T
    M -.-> P
    M -.-> Q
    M -.-> W
~~~

When the API slows down, the first question is not "how high should we raise `maxThreads`?" but **where requests are spending time**. Raising thread or connection limits in the wrong layer can overload the database even worse.

## 2. Four Resource Types and What "Waiting" Means

| Component | Resource Unit | What Queues or Waits? | Key Metrics |
| --- | --- | --- | --- |
| HTTP server (Tomcat/Jetty/Undertow) | Worker threads and connection capacity | Requests/connections awaiting service per server/connector | Busy/current/max threads, active requests, request latency, 5xx, wait time if instrumented |
| Application executor (`ThreadPoolTaskExecutor`) | Worker threads and task queue | Accepted tasks not yet started | Active, pool size, max size, queued, queue remaining, rejected, task wait/run time |
| Database pool (`HikariCP`) | Bounded DB connections | Threads waiting to borrow a connection before SQL | Active, idle, total/max, pending, acquire time, timeout count, connection usage |
| Durable queue (DB jobs, RabbitMQ, Kafka...) | Jobs/messages/partitions/consumers | Pending or unacknowledged work | Ready/backlog, in-flight, oldest age, enqueue/dequeue rate, consumer lag, retries, DLQ |

**Do not conflate queue types:** an in-JVM executor queue vanishes if the process is killed, whereas durable queues survive restarts. Hikari `pending` counts **threads waiting to borrow a connection**, not locked SQL queries inside the DB. Kafka consumer lag measures offset delta per consumer group/partition, which does not always map one-to-one to pending business tasks.

### 2.1. HTTP Server Thread Pool

In **Spring MVC** on a Servlet container, synchronous requests typically hold one worker thread during execution. Calling an external API synchronously keeps that thread occupied even while CPU stays low. As busy threads approach the cap, incoming requests queue at the connector/OS/proxy or fail with rejections/timeouts depending on container, connector, and queue configuration.

**Spring WebFlux** runs on an event loop with different dynamics: blocking an event-loop thread via JDBC, `Thread.sleep`, or blocking HTTP calls stalls many concurrent requests despite few threads. In WebFlux, monitor event-loop blocking, schedulers, pending tasks, HTTP client connection pools, and event-loop delay rather than applying "raise Tomcat worker threads" rules to Netty.

### 2.2. Background Task Executors

`ThreadPoolTaskExecutor` commonly backs `@Async`, independent I/O, or off-request processing. Key states:

- **Active threads:** threads currently executing tasks at sample time, not total created threads.
- **Pool size:** current live worker threads; may sit below `maxPoolSize`.
- **Queue size/depth:** accepted tasks waiting to start; excludes currently running tasks.
- **Remaining capacity:** remaining slots in a bounded queue; unbounded queues make this unhelpful for overload decisions.
- **Rejected tasks:** tasks refused when the executor is shut down or saturated; track with a dedicated counter and failure handler.
- **Task wait time:** duration from enqueue to execution start; often a better backlog indicator than raw `queue size`.

In standard `ThreadPoolExecutor`, once core threads are busy, tasks fill the queue before the pool scales toward `maxPoolSize`. Thus `active ≈ corePoolSize` with a growing queue **does not automatically mean** `maxPoolSize` was reached. Setting `queueCapacity` too large can prevent scaling past core threads at all, trading away latency for huge queue waits.

### 2.3. Connection Pools Are Not Thread Pools

HikariCP shares a fixed set of JDBC connections across requests. Threads can block waiting for connections; adding more HTTP threads only adds **more waiters** without increasing database query throughput.

Example: max pool is 20, all 20 connections are checked out, and 12 threads wait (`active=20`, `idle=0`, `pending=12`). This shows pool contention, yet the root cause might be slow SQL, long lock-holding transactions, connection leaks, long-running queries, or an undersized pool relative to throughput. Cross-check DB slow queries, transaction durations, and lock/wait metrics to tell them apart.

## 3. From Metrics to Operational Questions

Analyze pools and queues through three signal groups:

| Group | Examples | Question Answered |
| --- | --- | --- |
| **Demand** | Request rate, enqueue rate, in-flight requests, tasks submitted | How much work is arriving? Are there bursts/spikes? |
| **Service capacity** | Completed tasks/s, dequeue/ack rate, query duration, worker throughput | How much work is the system completing? |
| **Saturation** | Active/max, pending acquires, queue size/age, rejections, timeouts | How close to limits, how long do callers wait, and are tasks rejected? |

Rising queue depth during a demand spike does not prove sustained overload by itself: a brief burst may drain quickly. The red flag is **arrival rate persistently exceeding completion rate**, aging queued jobs, and climbing user latency.

### 3.1. Little's Law and Its Limits

In a steady-state system:

\[
L = \lambda W
\]

where `L` is average work items inside the system, `λ` is average throughput (items/second), and `W` is average time spent from entry to exit. At 100 req/s and 0.2 s average duration, average concurrency is roughly 20.

This is **not a formula for picking optimal thread counts**: it assumes steady state over the window and relies on averages, ignoring p99 latency, bursts, priority queues, DB blocking, and retry storms. Whenever arrival outpaces throughput and backlogs grow, steady state fails and long-term averages mislead.

### 3.2. Queues Must Track Both Depth and Age

A queue with 10,000 jobs drains quickly if consumers process 100,000/s. Conversely, a queue with just 5 jobs where the oldest has waited for hours signals **stuck partitions, repeated retry loops, or missing worker types**. Track:

- `queue_depth` or lag at sample time;
- `oldest_job_age_seconds`, `enqueue_to_start_seconds`, and `end_to_end_processing_seconds`;
- enqueue, start, completion, retry, failure, and dead-letter rates;
- active consumer/worker counts and stalled partitions;
- retry counts and queue sizes grouped by **bounded job type**, never per job ID.

Compute age from execution timestamps or enqueue timestamps persisted in the payload/database, mindful of clock sync, timezones, and scheduled retries. When a queue is empty and `oldest_job_age` has no items, monitoring must distinguish **"no sample"** from "zero age" rather than assuming workers are healthy blindly.

## 4. Spring Boot Instrumentation: Where to Start

In Spring Boot 3, use **Spring Boot Actuator + Micrometer** with the Prometheus registry. Add dependencies matching your project's versions:

~~~text
org.springframework.boot:spring-boot-starter-actuator
io.micrometer:micrometer-registry-prometheus
~~~

Example configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        http.server.requests: true

spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      connection-timeout: 2000
~~~

This is **illustrative configuration**, not universal sizing advice. Hikari's `connection-timeout` caps how long a thread waits to **borrow a connection**—it is neither SQL query timeout nor total request deadline. Enabling HTTP histograms supports Prometheus quantile queries at higher cardinality/storage cost, so enable histograms selectively on high-value metrics and tags.

Restrict `/actuator/prometheus` via **network policies, authentication, and authorization**—never expose it publicly to the Internet. Expose only strictly necessary management endpoints; lock down `env`, `heapdump`, `configprops`, and sensitive endpoints tightly. If running management on a dedicated port, secure that port at both reverse proxy and network layers.

### 4.1. Verify Actual Emitted Meters Instead of Trusting Memory

Metric names and availability vary with:

- Spring Boot, Micrometer, and container versions;
- Servlet container (Tomcat/Jetty/Undertow) vs. WebFlux/Netty;
- active binders, HikariCP, registries, and Actuator setup;
- bean initialization timing, plus Prometheus omitting series until at least one sample exists.

In operations, cross-check `/actuator/metrics` in a secured environment with `/actuator/prometheus` or your registry. Micrometer dots become underscores in Prometheus, and timers/counters add suffixes such as `_seconds_count`, `_seconds_sum`, and `_total` per exporter conventions.

Common meter groups:

| Source | Common Metric / Meter | Meaning |
| --- | --- | --- |
| Spring MVC | `http.server.requests` | Request counts, latency, status, and URI template |
| JVM | `jvm.threads.live`, `jvm.threads.states`, `jvm.threads.peak` | JVM thread counts and states—**not directly** one pool's saturation |
| HikariCP | `hikaricp.connections.active`, `idle`, `pending`, `max` | Borrowed/idle connections and waiting callers |
| HikariCP | `hikaricp.connections.acquire`, `usage`, `timeout` | Borrow wait, hold duration, and acquire timeouts by version |
| Tomcat (with matching binder/registry) | `tomcat.threads.busy`, `tomcat.threads.current` | Busy and live servlet container threads |
| Executor (when instrumented) | `executor.active`, `executor.queued`, `executor.pool.size` | Pool and queue metrics tagged per binder |
| HTTP client / broker | Library- and binder-specific meters | Leased/pending connections, latency, lag, retries, errors |

**Never build dashboards around nonexistent metrics.** Verify series presence, units (seconds vs. milliseconds), tags, values, and update behavior before writing alerts.

## 5. Observing `ThreadPoolTaskExecutor` in Spring

Suppose order notifications run on a dedicated bounded pool and queue:

~~~java
@Configuration
@EnableAsync
public class OrderExecutorConfig {
    @Bean("orderIoExecutor")
    public ThreadPoolTaskExecutor orderIoExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(64);
        executor.setThreadNamePrefix("order-io-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
~~~

Core imports come from `org.springframework.scheduling.*`, `org.springframework.context.annotation.*`, and `java.util.concurrent.ThreadPoolExecutor`. Spring manages bean lifecycle and calls initialization; avoid calling `initialize()` manually if managed by Spring. Sizing numbers are illustrative and require load testing against real resources.

With `corePoolSize=8` and `queueCapacity=64`, once 8 core threads are busy, new tasks enqueue first. The pool scales up to 16 only once the queue fills, after which submissions are rejected. `AbortPolicy` emits a clear signal instead of silently discarding tasks. `CallerRunsPolicy` runs tasks on the submitting thread—inflating HTTP latency on request threads and posing severe hazards on event-loop threads. Evaluate overload semantics carefully before picking a handler.

### 5.1. Attaching Gauges to a Specific Pool

If Spring Boot/Micrometer already auto-binds this executor with adequate detail, prefer the built-in meters. When stable app-specific metric names are needed, add a `MeterBinder` observing the `ThreadPoolExecutor`:

~~~java
@Configuration
class OrderExecutorMetrics {
    @Bean
    MeterBinder orderExecutorMeters(
            @Qualifier("orderIoExecutor") ThreadPoolTaskExecutor executor) {
        return registry -> {
            ThreadPoolExecutor pool = executor.getThreadPoolExecutor();
            Tags tags = Tags.of("pool", "order-io");

            Gauge.builder("app.executor.active", pool,
                    ThreadPoolExecutor::getActiveCount)
                .tags(tags).register(registry);
            Gauge.builder("app.executor.pool.size", pool,
                    ThreadPoolExecutor::getPoolSize)
                .tags(tags).register(registry);
            Gauge.builder("app.executor.queue.depth", pool,
                    p -> p.getQueue().size())
                .tags(tags).register(registry);
            Gauge.builder("app.executor.queue.remaining", pool,
                    p -> p.getQueue().remainingCapacity())
                .tags(tags).register(registry);
        };
    }
}
~~~

`MeterBinder`, `Gauge`, and `Tags` come from Micrometer. Ensure the executor bean is initialized before `getThreadPoolExecutor()` runs. `pool="order-io"` is a **bounded value** safe for labels; never label by request ID, customer ID, or job ID. With the Prometheus exporter, these typically appear as `app_executor_active`, `app_executor_pool_size`, `app_executor_queue_depth`, and `app_executor_queue_remaining`.

Gauges only capture snapshots at scrape time: a queue filling and draining within milliseconds can slip between multi-second scrapes. Pair gauges with a **rejection counter**, a **task wait timer**, and a **task run timer**, especially when brief bursts trigger failures while `queue_depth` reads 0.

### 5.2. Measuring Queue Wait Time and Execution Time

Wrap submissions at the **submit boundary** to time enqueue-to-start and start-to-finish:

~~~java
@Component
public class ObservedTaskSubmitter {
    private final ThreadPoolTaskExecutor executor;
    private final MeterRegistry metrics;

    public ObservedTaskSubmitter(
            @Qualifier("orderIoExecutor") ThreadPoolTaskExecutor executor,
            MeterRegistry metrics) {
        this.executor = executor;
        this.metrics = metrics;
    }

    public void submit(Runnable task) {
        long submittedAt = System.nanoTime();
        try {
            executor.execute(() -> {
                metrics.timer("app.executor.task.wait",
                        "pool", "order-io").record(
                    System.nanoTime() - submittedAt,
                    TimeUnit.NANOSECONDS);
                Timer.Sample runTime = Timer.start(metrics);
                try {
                    task.run();
                } finally {
                    runTime.stop(metrics.timer(
                        "app.executor.task.run", "pool", "order-io"));
                }
            });
        } catch (TaskRejectedException rejected) {
            metrics.counter("app.executor.rejected",
                    "pool", "order-io").increment();
            throw rejected;
        }
    }
}
~~~

This measures tasks **submitted through `ObservedTaskSubmitter`**; direct calls to the executor bypass it unless standardized via a submit wrapper or task decorator. `System.nanoTime()` measures **elapsed time**, never cross-machine timestamps. `Timer.Sample` records runtime even when the task throws; add a failure counter tagged by bounded job type if needed.

With `@Async` `void` methods, exceptions do not automatically propagate to callers; configure an `AsyncUncaughtExceptionHandler`, retries/dead-letter handling, and persistent status storage. If an accepted task resides only in an in-JVM executor queue and the process dies, it is lost. Business work that must complete requires a persisted job or transactional outbox rather than `@Async` alone.

## 6. Observing HikariCP and HTTP Client Connection Pools

### 6.1. HikariCP: Read `active`, `idle`, and `pending` Together

Common HikariCP metrics:

- **active**: checked-out connections; does not necessarily mean all are executing SQL right now.
- **idle**: connections available to borrow.
- **total/max**: current total connections vs. configured cap; the pool may still be opening connections so `total` can sit below `max`.
- **pending**: threads waiting for a connection; sustained elevation signals pool pressure.
- **acquire time**: wait time to borrow a connection; rising before request timeouts gives early warning.
- **usage time**: duration a connection stays checked out from borrow to return—not always identical to SQL execution duration.
- **timeout count**: borrow attempts failing within `connection-timeout` (not SQL query timeout).

Diagnostic patterns:

| Observation | Likely Issue to Investigate | Next Check |
| --- | --- | --- |
| `active ≈ max`, `pending > 0`, `idle = 0` | Saturated pool | Slow SQL/transactions, DB locks, connection leaks, pool sizing |
| `active ≈ max` yet low throughput | Connections held too long | Long transactions, query plans, DB network, external calls inside `@Transactional` |
| Low `active` yet slow API | DB pool is likely not the bottleneck | HTTP thread pool, HTTP client pool, CPU/GC, app locks |
| Rising `pending` and `hikaricp...timeout` | Requests failing to borrow connections in time | Exceptions, 5xx, and acquire wait times |
| `total` oscillating constantly | Connection churn | Max lifetime, idle timeout, DB/network resets, Hikari config |

Do not blindly raise `maximumPoolSize` on seeing pending waiters. If each replica allows 30 connections and you scale to 10 replicas, potential DB connections hit 300 before counting other services and admin sessions. Databases cap `max_connections` and spend RAM, CPU, and I/O per connection—too many concurrent connections frequently **degrade** throughput.

### 6.2. Correlating with Database Telemetry

HikariCP shows **callers waiting for connections**; finding why requires database telemetry:

1. Normalized query durations, execution plans, and call frequencies.
2. Long-running transactions, `idle in transaction` sessions, and lock waits.
3. Per-application session counts, CPU/I/O, disk latency, and replication lag where relevant.
4. DB failovers, network timeouts, DNS glitches, or reconnect storms.
5. Traces/spans separating **connection wait**, **SQL execution**, **DTO mapping**, and **response serialization**.

HikariCP's `leakDetectionThreshold` helps catch long-held connections, though tune it carefully and use selectively to prevent log noise—a warning can stem from a legitimately slow query rather than a true leak. Never dump stack traces carrying sensitive data to broadly readable logs.

### 6.3. HTTP Client Connection Pools

REST APIs also pool outbound connections when calling downstream services. For Apache HttpClient, Reactor Netty, or other pooled clients, observe:

- leased/active connections, available/idle, pending acquires;
- connection acquisition latency and timeouts;
- connect/read/response timeouts and TLS handshake failures;
- request latency, retry counts, circuit breaker states, and upstream `429`/`5xx`.

Metric names vary by library and configuration. An exhausted HTTP client pool stalls request threads while making HikariCP **look completely healthy**. Never merge HTTP client pool counts and HikariCP counts into one untagged `active_connections` gauge.

## 7. Queues: In-Memory, Database Jobs, and Message Brokers

### 7.1. In-JVM Executor Queues

`queueCapacity=64` bounds tasks held in RAM. If the process restarts, unpersisted tasks vanish. Returning `202 Accepted` from `POST /api/v1/orders` after merely calling `executor.execute(...)` risks confirming acceptance for work that disappears on crash.

For critical jobs, write a job record or outbox row **inside the database transaction**, commit, and only then return `202`. Workers poll the durable queue and update state. Clients poll `GET /api/v1/jobs/{id}` to observe `QUEUED`, `RUNNING`, `SUCCEEDED`, or `FAILED`; workers must be idempotent because messages can be delivered more than once.

### 7.2. Database-Backed Job Queues

Measure each state separately:

| State | Meaning | What to Observe |
| --- | --- | --- |
| `READY/QUEUED` | Eligible to be picked up | Queue depth and oldest ready age |
| `CLAIMED/RUNNING` | Leased by a worker and executing | In-flight count, processing duration, lease expirations |
| `RETRY_SCHEDULED` | Scheduled for future retry | Retry rate, attempt count, wait time |
| `SUCCEEDED` | Completed (optionally retained) | Completion rate, p95/p99 end-to-end latency |
| `DEAD/FAILED` | Exhausted retries or needs intervention | Dead-letter count, alerts, and runbook |

Minimal schema example:

~~~sql
CREATE TABLE background_job (
    id UUID PRIMARY KEY,
    type VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    available_at TIMESTAMP WITH TIME ZONE NOT NULL,
    started_at TIMESTAMP WITH TIME ZONE,
    finished_at TIMESTAMP WITH TIME ZONE,
    attempts INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_background_job_pick
    ON background_job (status, available_at);
~~~

This is an illustrative schema; claim/lease mechanics, locking, retries, and dead-worker recovery must be designed alongside it. When measuring queue age, measure only jobs currently eligible (`READY` and `available_at <= now()`) and track `RETRY_SCHEDULED` separately—including jobs deferred for next week skews oldest-ready age wildly.

Example PostgreSQL query for ready jobs:

~~~sql
SELECT count(*) AS ready_jobs
FROM background_job
WHERE status = 'READY'
  AND available_at <= now();
~~~

Run metric queries at sensible intervals with proper indexes rather than hammering large production tables with full-table scans every few seconds. You can also maintain bounded counters on enqueue/dequeue paired with controlled periodic reconciliation snapshots.

### 7.3. RabbitMQ and Kafka Have Different Backlog Semantics

- **RabbitMQ:** distinguish `ready` messages, `unacked` messages, consumer count, publish/deliver/ack rates, redeliveries, and dead-letter queues. High `ready` suggests too few consumers; high `unacked` suggests slow workers or excessive prefetch.
- **Kafka:** monitor consumer lag by group/topic/partition, consumption rate, rebalances, poll intervals, stalled partitions, and post-fetch processing duration. Rising offset lag reflects producers outpacing consumers or stalled consumers; because messages vary in processing cost, offset lag count does not directly equal time delay.
- **Outbox:** monitor `NEW` event count, age of oldest unpublished event, publish attempts, retries, and consumer deduplication hits. A committed DB transaction whose outbox publisher stops leaves the API reporting "order created" while downstream systems receive nothing.

Do not use queues to absorb load indefinitely. Large queues mask short bursts at the expense of **business completion latency**. If an API promises "processed within 30 seconds," a 5-minute queue wait breaks the contract even with zero HTTP `500`s.

## 8. Connecting Pools and Queues to API Latency, Status, and Traces

Incident investigation requires a coherent causal story:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant H as HTTP thread
    participant P as Hikari pool
    participant D as Database
    participant Q as Job queue
    C->>H: POST /api/v1/orders
    H->>P: acquire connection
    Note over H,P: Connection acquisition wait
    P->>D: SQL transaction
    D-->>P: Commit
    P-->>H: Connection returned
    H->>Q: Persist job / outbox
    H-->>C: 201/202 per contract
    Note over Q: Queue age can climb after HTTP response
~~~

At the HTTP layer, track:

- **Rate:** requests/sec by `method`, `uri template`, and `status class`—never raw ID-bearing URIs.
- **Errors:** 4xx/5xx separated by cause, especially `429` quota limits vs. `503` overload/unavailable dependencies.
- **Duration:** p50/p95/p99 HTTP latency and distributions over statistically meaningful sample counts.
- **Saturation:** HTTP active/busy threads, executor queues/rejections, DB pending/acquire waits, and message backlog/oldest age.

Traces stitch spans such as `http.server` → `order.service` → `jdbc` or `http.client shipping`. Auto-instrumentation does not automatically emit spans for **time sitting in a queue before execution starts**; add enqueue-to-start timers or dedicated submit/consumer spans/links. Propagate trace context across `@Async` and brokers via supported carriers—never assume a shared trace ID means a database transaction spans across threads.

Structured logs should include `traceId`, `spanId`, `requestId`, bounded operation names, duration, and error codes—never access tokens, session cookies, passwords, PII bodies, or raw SQL parameters. **Request IDs and job IDs belong in logs and traces**, rarely as **metric labels** due to unbounded cardinality.

### 8.1. Symptom and Diagnosis Reference Table

| Symptom | Typical Accompanying Metrics | Initial Hypothesis | What Else to Rule Out |
| --- | --- | --- | --- |
| Rising HTTP p95, Tomcat busy near max | Rising request rate and busy threads | Request thread saturation | Threads blocked on DB/HTTP client, GC, CPU |
| Rising HTTP latency, low CPU, high Hikari pending | Hikari `active=max`, rising acquire time | Connection pool wait | Slow SQL/transactions, leaks, DB locks |
| Rising executor queue depth/age | Completed/s < submitted/s | Workers cannot keep up | Blocked tasks, poison messages, slow dependencies |
| Low queue depth yet high oldest age | One partition/job stalled | Head-of-line blocking or stuck consumer | Scheduled retries, buggy age query |
| Rising rejections, occasional low queue depth | Bursts between slow scrapes | Brief full-queue spikes or shutdown | Missing submit-path instrumentation |
| Normal HTTP 202 yet slow job completion | Growing backlog, retries, DLQ | Async processing slowdown | Misinterpreting `202` as completed |
| Normal DB pool yet high upstream p99 | High HTTP client pending/timeouts | Outbound pool or downstream bottleneck | DNS, TLS, circuit breaker, retry storm |
| Rising latency right after autoscaling | Rising total DB connections, DB CPU/locks | More replicas overloaded the DB | Per-replica pool sizing and query plans |

A dashboard showing only a "queue depth" line is insufficient. Place **arrival rate, service rate, active/max, queue wait, p95 latency, errors/rejections, and deployment markers** on the same timeline to see cause and effect.

## 9. PromQL and Dashboards for Checking Saturation

Queries below illustrate Prometheus exporter output. **Verify exact names, tags, and metric presence** on your running service: some Hikari meters tag `pool`, while executors tag `name` or `pool` depending on binder. Never copy queries blindly without inspecting real tags.

### 9.1. HTTP Request Rate and Latency

~~~promql
# Requests/s for a normalized route template, never a raw path.
sum(rate(http_server_requests_seconds_count{
  uri="/api/v1/orders"
}[5m]))
~~~

With histograms enabled:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      uri="/api/v1/orders"
    }[5m])
  )
)
~~~

This computes the percentile over the **combined latency distribution across the window** (in seconds), not an average of per-instance p95s. Classic histograms must retain `le` in the sum; Prometheus native histograms use different syntax. Always use **route templates** for `uri`, avoiding per-order-ID labels.

### 9.2. Hikari Pool Pressure

~~~promql
# Checked-out connection ratio per instance/pool.
hikaricp_connections_active
/
clamp_min(hikaricp_connections_max, 1)
~~~

~~~promql
# Peak pending waiters over the last 5 minutes.
max_over_time(hikaricp_connections_pending[5m])
~~~

High utilization alone is harmless if the workload uses the pool efficiently; high utilization **paired with pending waiters, rising acquire time, and timeouts** warrants investigation. Never sum `active` across the cluster and divide by one instance's `max`—vector labels on numerator and denominator must match scrape granularity.

### 9.3. Executor Queue and Rejections

~~~promql
# Custom gauge from Section 5; kept split by pool.
max_over_time(app_executor_queue_depth{
  pool="order-io"
}[5m])
~~~

~~~promql
# Counter incremented when ObservedTaskSubmitter rejects a task.
sum(rate(app_executor_rejected_total{
  pool="order-io"
}[5m]))
~~~

When `app.executor.rejected` is registered as a Micrometer Counter, Prometheus typically appends `_total`. Counters reveal rejections occurring between scrapes far better than polling queue size alone. Combine them with queue wait and task runtime metrics to separate transient bursts from sustained backlogs.

### 9.4. Queue Processing Age and Throughput

Assuming **custom** instrumented metrics:

~~~promql
app_jobs_oldest_ready_age_seconds{queue="order-notification"}
~~~

~~~promql
sum(rate(app_jobs_completed_total{
  queue="order-notification"
}[5m]))
~~~

`app_jobs_oldest_ready_age_seconds` and `app_jobs_completed_total` are not Spring Boot defaults; your team must instrument them from your queue/worker. Compare completed/s against enqueued/s per job type alongside oldest age to verify backlogs are draining. Define explicitly whether an empty `READY` queue emits 0 or omits the series.

## 10. Alerting by SLO, Not a Single Universal Threshold

"Pool > 80%" may fit one service and be completely meaningless for another. Base alerts on **actionable conditions**, persistence, baselines, SLOs, and user impact:

| Severity | Example Signal | Meaning / Action |
| --- | --- | --- |
| **Warning** | Rising Hikari pending alongside acquire wait | Inspect queries/transactions, pool sizing, recent deploys |
| **Warning** | Rising executor queue wait p95, oldest age nearing SLA | Inspect worker throughput/downstreams, prepare load shedding |
| **Critical** | Sustained rejections / acquire timeouts alongside rising 5xx | Handle incident: shed load, restore dependency, or roll back |
| **Critical** | Oldest job past business deadline, growing DLQ | Work incomplete despite HTTP 202; trigger compensation/recovery runbook |
| **Capacity** | Sustained arrival rate exceeding service rate | Evaluate sizing, batching, consumer scaling, and DB tuning |

Illustrative alert rule for persistent pending DB connections (insufficient to page on its own):

~~~yaml
groups:
  - name: api-pool-observation
    rules:
      - alert: DbPoolWaitersPersistent
        expr: max_over_time(hikaricp_connections_pending[5m]) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Requests are waiting for DB connections"
~~~

Do not page production on this rule alone if occasional tiny pending counts are normal; combine with acquire latency, timeout counters, and user-facing SLOs. `for: 5m` requires the expression to evaluate true continuously per Prometheus rules; during scrape outages, missing series can prevent expected firing. Add target-down/exporter alerts and recording rules where needed.

### 10.1. Error Budgets and Completion Deadlines

For synchronous APIs, latency SLOs measure the share of successful requests finishing under a threshold. For APIs returning `202 Accepted`, enforce a **job completion SLO** (e.g., target share completing within committed time) in addition to the acceptance SLO. Never equate `202` with business completion.

Queue wait often dominates end-to-end latency when workers fall behind. Dashboards should distinguish:

~~~text
HTTP request latency
    = time to receive and process the synchronous HTTP request

Async job end-to-end latency
    = enqueue → consumer wait → execution → completion / state persistence
~~~

These two do not simply add and subtract trivially: jobs can span transaction commits, retries, multi-stage consumers, and post-response execution. Standardize timestamps and "completed" definitions per business contract.

## 11. Backpressure, Bounded Queues, and HTTP Status Codes

Observability pays off only when the system **responds gracefully when capacity runs out**. Key defenses:

1. **Bounded queues:** cap tasks buffered in RAM; when full, fail cleanly or persist durably by design.
2. **Timeouts and deadlines:** bound connection waits, outbound HTTP calls, DB queries, and total budgets so stalled requests don't pin threads forever.
3. **Bulkheads:** isolate thread/connection pools for critical dependencies so one slow partner cannot freeze the entire API.
4. **Rate limits:** throttle per client/tenant so one caller cannot monopolize threads and queues.
5. **Backoff and retry budgets:** clients and workers retry only when safe and worthwhile, stopping past deadlines or when risking duplicate side effects.
6. **Targeted scaling and tuning:** scale workers/consumers only when downstream dependencies have headroom; never scale blindly into an overloaded database.

### 11.1. What `429`, `503`, and `202` Communicate to Clients

| HTTP Status | Use When | Never Use To |
| --- | --- | --- |
| `429 Too Many Requests` | Client, tenant, or traffic policy rate limit exceeded | Disguise a SQL bug or connection leak |
| `503 Service Unavailable` | Service cannot accept load due to overload, maintenance, or down dependency | Return fake success when work wasn't persisted |
| `202 Accepted` | Request **durably accepted** for async processing, with a status resource/lookup | Promise completion already happened or enqueue only to volatile RAM |
| `504 Gateway Timeout` | Gateway did not receive a timely response from upstream | Guarantee the upstream did not commit |

Overload rejection example:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/overloaded",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The system is busy; please try again later."
}
~~~

`Retry-After` is a **hint** to callers, not a guarantee. For write operations like `POST /orders`, retrying is safe only with **`Idempotency-Key`** or equivalent deduplication, since the server may have committed before timing out. Returning 503 does not roll back a transaction if an error happens after commit.

### 11.2. Mapping Task Rejections to Controlled Errors

When a controller submits optional non-synchronous work, catch `TaskRejectedException` at an appropriate boundary, count it, and map to `503`. Since `ObservedTaskSubmitter` already increments `app.executor.rejected` and rethrows, at the HTTP layer:

~~~java
@RestControllerAdvice
public class OverloadErrors {
    @ExceptionHandler(TaskRejectedException.class)
    ResponseEntity<ProblemDetail> overloaded(TaskRejectedException ex) {
        ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.SERVICE_UNAVAILABLE);
        problem.setTitle("Service temporarily unavailable");
        problem.setDetail("Unable to accept additional work right now.");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .header(HttpHeaders.RETRY_AFTER, "5")
            .body(problem);
    }
}
~~~

This maps **rejections occurring before creating side effects**. Never use it to mask errors after a transaction committed or when work must be durably persisted. In `@Async`, exceptions inside workers propagate differently from submission-time exceptions; handle each path intentionally. When execution must be guaranteed, use a persisted job/outbox and a clear `202` contract.

## 12. Testing and Rehearsing Saturation Scenarios

You do not need to crush production to test metrics. Start with small, deterministic unit/integration tests, then run controlled load tests against realistic staging data.

### 12.1. Testing a Bounded Executor and Rejection

JUnit 5 test configuring an executor with 1 thread and 1 queue slot, using latches to keep task 1 running, task 2 queued, and task 3 rejected:

~~~java
@Test
void rejectsWhenSingleWorkerAndQueueAreFull() throws Exception {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(1);
    executor.setMaxPoolSize(1);
    executor.setQueueCapacity(1);
    executor.setRejectedExecutionHandler(
        new ThreadPoolExecutor.AbortPolicy());
    executor.initialize();

    CountDownLatch started = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);
    try {
        executor.execute(() -> {
            started.countDown();
            try {
                release.await(3, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });
        assertThat(started.await(2, TimeUnit.SECONDS)).isTrue();
        executor.execute(() -> {}); // Second task sits in the queue.
        assertThat(executor.getThreadPoolExecutor()
            .getQueue().size()).isEqualTo(1);

        assertThatThrownBy(() -> executor.execute(() -> {}))
            .isInstanceOf(TaskRejectedException.class);
    } finally {
        release.countDown();
        executor.shutdown();
    }
}
~~~

This uses Spring's `ThreadPoolTaskExecutor`, JUnit, and AssertJ (imports omitted). Latches make state deterministic instead of flaky `Thread.sleep` calls. This tests **queue/rejection policy**, not production throughput. To test `app.executor.rejected`, submit through `ObservedTaskSubmitter` and assert the counter increments with tag `pool="order-io"`.

### 12.2. Micrometer Metric Integration Test

With `MeterRegistry` and the real executor bean wired, assert meter registration:

~~~java
@SpringBootTest
class ExecutorMetricsIT {
    @Autowired MeterRegistry registry;

    @Test
    void exposesBoundedExecutorMetrics() {
        Gauge queued = registry.find("app.executor.queue.depth")
            .tag("pool", "order-io")
            .gauge();
        assertThat(queued).isNotNull();
        assertThat(queued.value()).isGreaterThanOrEqualTo(0);
    }
}
~~~

With `SimpleMeterRegistry`, tests check instrumentation rather than the Prometheus exporter/scrape path. Add smoke checks in deployed environments verifying series names, tags, and endpoint security. To prove the gauge rises while tasks queue, hold work deterministically with a latch, assert the gauge value, then release the latch—don't merely assert the meter exists.

### 12.3. Safely Testing Hikari Saturation and Queue Backlogs

- For Hikari, use a dedicated **test datasource** with a small `maximumPoolSize`. Hold connections via a latch/transaction with a test timeout, assert pending/acquire waits, and release in `finally`. Never starve production pools or induce intentional deadlocks outside isolated environments.
- For persisted job queues, seed controlled `READY` jobs with consumers paused in tests, assert depth/oldest age increase, then resume consumers and verify drain rates and zero duplicate side effects.
- For HTTP client pools, stub slow downstreams to verify pending acquires, timeouts, and circuit breakers, shutting down mock servers and closing connections cleanly afterward.
- During load tests, ramp load in steps, recording knee points for latency, error rate, pool waits, DB metrics, and queue age, stopping at defined safety bounds. Never celebrate peak RPS if p95/p99 or error budgets have already breached.

### 12.4. HTTP Outcomes by Pool State

| Scenario | Observable Signals | Expected HTTP / Business Outcome |
| --- | --- | --- |
| Normal load | Thread/connection headroom, low queue wait | Contract 2xx/4xx, latency within SLO |
| Temporary Hikari exhaustion | Rising pending/acquire time, potential timeouts | Clean errors without leaking JDBC stacks; proper transaction rollbacks |
| Executor full on new work | Rising rejection counter | `503` or durable `202` per contract; never fake success |
| Worker stops draining queue | Rising oldest age and backlog | `202` may still be valid if persisted, yet completion SLO breaches and must alert |
| Dependency retry storm | Surging outbound rate, saturated CPU/pools/queues | Retry budgets, rate limits, and circuit breakers protect stability |
| Shutdown / redeploy | Pools draining, in-flight jobs | Bounded drain or persisted-job retry with zero lost business state |

## 13. Runbook: Handling a Slow-API Incident

A concise, drillable procedure:

1. **Quantify impact:** affected routes, p95/p99, error budget, `429`/`503`/`504` counts, affected tenants/regions (without putting raw tenant IDs into metric labels).
2. **Inspect pools at failure time:** HTTP busy/max, executor active/queue/rejected, Hikari active/idle/pending/acquire, HTTP client pool pending.
3. **Compare arrival vs. service rate:** did ingress rise? Did job completion/s drop? Is oldest queue age climbing?
4. **Locate underlying cause:** slow SQL, locks, long transactions, external API latency, DB CPU, GC pauses, thread dumps, retry storms, consumer rebalances.
5. **Check recent changes:** deployments, feature flags, replica scaling, pool-size tweaks, schema changes, traffic shifts, or partner maintenance.
6. **Mitigate first:** curb aggressive retries, shed/limit inbound concurrency, trip circuit breakers, scale consumers only if downstreams have headroom, or roll back justified changes.
7. **Confirm recovery:** error rates and latency fall, pending and queue age drop, completion catches up with arrival—check backlogged and dead-letter jobs rather than stopping at HTTP 200.
8. **Follow up:** fill missing metrics, refine alerts, add reproduction tests, and update the runbook.

Never publish thread dumps, heap dumps, or SQL logs containing sensitive data in public channels: they can expose URLs, tokens, stacks, parameters, or customer data—store them only in access-controlled locations with bounded retention.

## 14. Common Observability Pitfalls to Avoid

1. **Assuming low CPU means an idle server:** threads may be blocked waiting on DB or HTTP clients.
2. **Adding HTTP threads to fix Hikari pending:** adds more waiters to the queue and can worsen latency and memory pressure.
3. **Watching only active threads:** queue depth, wait time, rejections, and throughput are needed to spot saturation.
4. **Watching only queue depth:** a small queue with a high oldest age still violates business deadlines.
5. **Confusing HTTP `202` with job completion:** track end-to-end completion time, retries, and DLQs.
6. **Using unbounded queues to "avoid errors":** builds unbounded work debt and risks OOM crashes.
7. **Tagging metrics by request ID, user ID, or job ID:** explodes cardinality, RAM, and storage cost.
8. **Computing cluster utilization with the wrong denominator:** match per-pool/per-instance ratios first, then aggregate intentionally.
9. **Relying on average latency:** hides p95/p99 tails as well as timed-out/rejected requests.
10. **Assuming default instrumentation exports every meter:** Tomcat/Netty/executor/queue meters depend on binders and configuration.
11. **Scaling replicas blindly:** multiplies total DB connections and can overwhelm downstreams.
12. **Exposing Actuator publicly:** metrics and management endpoints leak architecture, load, and system state.

## 15. Practice Exercises

**Exercise 1 — Diagnosing bottlenecks.** A REST API's p95 climbs from 200 ms to 2 s while CPU sits at 30%, Hikari `active=max`, `pending=15`, and acquisition time rises. Propose three testable hypotheses, extra signals to collect, and why you should not raise Tomcat threads immediately. Contrast with a case where Hikari pending is 0 while HTTP client pool pending is high.

**Exercise 2 — Instrumenting an executor.** Configure `ThreadPoolTaskExecutor` with core 2, max 4, and queue capacity 8. Add Micrometer gauges for active, pool size, and queue depth/remaining, a counter for rejections, and a timer for queue wait. Write a latch-based test saturating the pool and asserting meter changes and rejections. Explain why max threads may stay at 2 while the queue isn't full yet.

**Exercise 3 — Durable queues.** Design `POST /api/v1/reports` returning `202 Accepted`, persisting jobs to a database before async execution. Define metrics for depth, oldest age, enqueue/process/fail rates, retries, and DLQ, plus test criteria proving jobs survive worker restarts. Show how clients query `GET /api/v1/jobs/{id}`.

**Exercise 4 — Dashboards and alerts.** Write PromQL for request rate and p95 latency of `POST /api/v1/orders`, Hikari `active/max`, pending connections, executor rejection rate, and oldest ready job age. Align them on one timeline and propose SLO-based warning/critical alerts instead of a single fixed threshold across all services.

**Exercise 5 — Recovery drill.** Simulate a downstream provider timing out while clients retry repeatedly. Track HTTP busy threads, outbound pending connections, executor queue depth, rejected requests, and completion rate. Design timeouts, circuit breakers, retry budgets, and HTTP statuses to prevent retry storms, verifying `Idempotency-Key` protection on order creation.

**Exercise 6 — Post-autoscale investigation.** Each replica allows up to 25 Hikari connections; deployment scales from 4 to 12 replicas. Compute max potential DB connections before and after, compare against DB limits, and explain why throughput might drop. Propose measuring DB CPU/locks/SQL latency before raising pools or replicas.

### Completion Criteria

A solid solution (1) separates thread, connection, and job queues accurately; (2) instruments at least one executor and HikariCP including wait and rejection signals; (3) connects saturation to HTTP latency/status and business invariants; (4) proves behavior via controlled saturation tests; (5) proposes SLO/job-age alerts instead of blanket thresholds; and (6) safeguards Actuator, tag cardinality, and sensitive data in logs and traces.

## 16. Pre-Operations REST API Checklist

- [ ] Know whether HTTP runs on servlet workers or an event loop, with every pool and queue explicitly named.
- [ ] Request rate, error rate, p95/p99 latency, and saturation are tracked per service and route.
- [ ] Thread pools expose active/pool size/max, queue depth/wait time, rejection counters, and overflow policy.
- [ ] HikariCP exposes active/idle/max/pending, acquire/usage times, and timeouts, paired with DB slow-query/lock/transaction telemetry.
- [ ] HTTP client pools, timeouts, and retries are measured separately from JDBC pools.
- [ ] Job queues track depth, oldest ready age, enqueue/complete rates, retries, DLQs, and completion SLOs.
- [ ] Metric labels stay bounded; request IDs and job IDs live in logs/traces rather than metric tags.
- [ ] HTTP `429`, `503`, `202`, and `Retry-After` truthfully reflect overload, quotas, and job durability.
- [ ] Alerts and dashboards include baselines, correlated signals, and runbooks—never blindly enlarging pools before locating bottlenecks.
- [ ] Actuator/exporter access is restricted; credentials, headers, PII, and dumps remain private.
- [ ] Load/integration tests verify saturation, timeouts, task rejections, worker backlogs, and recovery.

**Conclusion:** Pools and queues reveal REST API stress early. Useful telemetry goes beyond "how many threads or connections remain" to show **how much work arrives, how much finishes, how long work waits, and what happens when capacity runs dry**. Combining metrics, traces, logs, bounded queues, timeouts, and runbooks helps operations teams catch bottlenecks before cascading outages occur and preserves the API's business consistency.
