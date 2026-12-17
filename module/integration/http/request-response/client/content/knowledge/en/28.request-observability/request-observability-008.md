# Monitoring Connection Pools, Thread Pools, Event Loops, and Queues

> **Chapter:** Request Observability  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Hands-on with JDK `HttpClient`, Spring `RestClient`/`WebClient`, error handling, observability, and testing abnormal network scenarios.  
> **Scope:** Designing observability for **outbound HTTP clients** in Java/Spring applications, focusing on **connection pools**, **thread pools**, **Reactor Netty/Netty event loops**, **connection-acquire or execution queues**, and their interplay with timeouts, retries, HTTP/2, and backpressure. Examples target Java 17+, Spring Framework 6.1+, Apache HttpClient 5, OkHttp 4.x, Reactor Netty, and Micrometer; verify exact meter names, APIs, and defaults against your deployed framework versions.

## 1. Why a Slow HTTP Request Does Not Mean a Slow Upstream

An Order API service calls the Inventory API. Callers see the HTTP client call take 9 seconds, even though Inventory API server telemetry shows 100 ms processing time. One possible breakdown is:

```text
T0: request wants to call Inventory API
T0–T7.5s: waiting for a connection/pool permit inside the application
T7.5–T7.6s: connection acquired, request sent and response received
T7.6–T9s: decode, validate, write DB, or wait on downstream executor
```

With only a single `http.client.duration=9s` meter, operations teams quickly conclude “Inventory API is slow”. In reality, most of the time was spent **before the request ever hit the network** and **after the response arrived**.

A reliable HTTP client must observe at least four layers:

1. **Connection pool:** how many physical connections are in use, idle, max-capped, and how many requests are waiting to acquire a connection?
2. **Thread pool/executor:** how many worker threads are busy, how many tasks are queued or rejected?
3. **Event loop:** are I/O loops blocked/CPU-starved or building up task backlogs?
4. **Queues:** at which layer are requests/jobs waiting, for how long, and are they timing out or getting rejected before sending HTTP?

These layers interact yet **do not substitute for one another**. A full HTTP pool does not imply a full thread pool; event-loop lag can spike even while upstream responses stay fast; a full queue may signal an overly permissive admission policy rather than a network outage.

### 1.1. Learning Objectives

After this lesson, you can:

- Map the timeline of an outbound call from logical operation, rate-limit admission, bulkhead, connection acquisition, DNS/TCP/TLS, write, response body, and parsing down to downstream persistence.
- Distinguish **active/idle/leased/pending connections**, **in-flight requests**, **HTTP/2 streams**, **active/pending executor tasks**, **event-loop pending/lag**, and **application queues**.
- Explain the measurement limitations of JDK `HttpClient`, Apache HC5, OkHttp, Spring `RestClient`, and `WebClient`/Reactor Netty; avoid assuming all transports expose the same default metrics.
- Design metrics/traces/logs with right-sized granularity and **low-cardinality labels**, without leaking URI queries, credentials, or tenant data.
- Apply Little's Law, throughput, utilization, queue wait, and percentiles to estimate capacity and pinpoint bottlenecks.
- Instrument connection pools/executors/gateways and separate **local timeouts/rejections** from upstream HTTP 429/503.
- Diagnose unclosed response bodies, blocking code on event loops, unbounded queues, retry storms, and HTTP/2 multiplexing.
- Design repeatable dashboards/alerts, SLOs, load tests, and fault injection alongside safe mitigations.

## 2. Resource Map Along a Request's Path

```mermaid
flowchart LR
    A["Incoming call / scheduled job"] --> B["Application pending queue"]
    B --> C["Rate limiter / bulkhead"]
    C --> D["Client executor / event loop"]
    D --> E["Connection pool acquire"]
    E --> F["DNS + TCP + TLS + proxy"]
    F --> G["Write HTTP request"]
    G --> H["Origin processing"]
    H --> I["Receive headers + body"]
    I --> J["Decode / validate / downstream"]
    J --> K["Commit result / release resources"]
    E -. "pending acquire" .-> Q["Connection pending queue"]
    D -. "busy tasks" .-> R["Executor queue / event-loop backlog"]
```

**One logical request** can spawn multiple **HTTP attempts** on retries, or zero attempts if rejected by a local rate limiter or bulkhead. It may traverse proxies, service meshes, HTTP/2 connection multiplexing, DNS caches, and multiple event loops. Therefore, never treat “HTTP latency” as one uniform number.

### 2.1. Breaking Down Total Time into Measurable Stages

```text
logical_operation_total
 ├─ application_queue_wait
 ├─ quota_or_bulkhead_admission_wait
 ├─ connection_pending_acquire
 ├─ dns_lookup
 ├─ tcp_connect + optional proxy tunnel + tls_handshake
 ├─ request_write
 ├─ wait_response_headers / time_to_first_byte
 ├─ response_body_transfer
 ├─ decode_and_validate
 └─ downstream persistence / business operation
```

Not every transport exposes all these timestamps, and stages can overlap (I/O multiplexing, streaming, async callbacks). These segments form an **analytical model**, not an assumption that every meter adds up cleanly to total latency.

### 2.2. Queue Inventory

| Queue | Why does it form? | Observable signals |
| --- | --- | --- |
| Application job queue | More business jobs arrive than processing capacity | Queue depth, oldest job age |
| Rate limiter queue | Insufficient quota/tokens | Permit wait, deferred/rejected |
| Bulkhead queue | Outbound concurrency cap reached | In-flight max, waiting/rejected |
| HTTP connection pending-acquire | No connection/HTTP capacity free | Leased/active max, pending, acquire duration |
| Executor task queue | Workers all busy | Active threads, queued tasks, rejections |
| Event-loop task queue | I/O loop falling behind callbacks/tasks | Pending tasks, lag, blocked thread traces |
| OS accept/backlog/network | Network/kernel/proxy cannot keep up | SYN retries, connect time, socket errors |
| Provider-side queue | Origin queueing incoming work | High TTFB, server-side traces/queue metrics |
| Downstream DB queue | Post-HTTP persistence bottleneck | Hikari pending, DB locks, ingest lag |

Queues can exist even when `Thread.sleep` or `BlockingQueue` never appears in business code: connection providers, event loops, drivers, and proxies all maintain their own queues.

### 2.3. What to Measure on Requests vs. Resources

| Measurement level | Examples | Avoid confusing |
| --- | --- | --- |
| Logical operation | `order.sync.duration`, `order.sync.result` | 1 operation can trigger 3 HTTP attempts |
| HTTP attempt | `http.client.requests`, status, outcome | 1 request can reuse a connection |
| Connection | active/idle/pending/total | 1 HTTP/2 connection serves many streams |
| Executor | active threads/queued tasks | Does not equal HTTP request count |
| Event loop | pending tasks/lag/blocking | Not upstream processing time |
| Queue | depth/oldest age/wait duration | Depth=0 does not prove zero queueing occurred |
| Network | DNS/connect/TLS, bytes | Excludes business-layer delays |

## 3. Defining Connection Pool Metrics Accurately

### 3.1. Active, Idle, Total, and Pending

For a traditional HTTP/1.1 pool:

| Metric | Common meaning |
| --- | --- |
| `max` / `maxConnections` | Configured pool connection ceiling |
| `leased` / `active` | Connections currently checked out by requests |
| `available` / `idle` | Reusable idle connections sitting in the pool |
| `total` | Total connections held/managed by the pool (implementation-dependent) |
| `pending` | Requests waiting for a connection/capacity slot from the pool |
| `acquire.duration` | Wait time to obtain a connection or lease |
| `acquire.timeout` | Failed to acquire capacity before deadline |
| `connect.duration` | Time spent opening a new network connection |
| `close/eviction` | Connections closed due to idle TTL, server close, or error |

**Never assume** `active + idle = total` holds universally across every library: in-flight handshakes, closing sockets, HTTP/2 multiplexing, and unsynchronized snapshots can cause discrepancies.

### 3.2. Pool Wait Differs from Network Connect Wait

```text
connection acquire wait:  2.0s
TCP connect time:         0.020s
TLS handshake time:       0.040s
origin response time:     0.100s
```

Read timeouts accurately:

- **Connection request / pool acquire timeout:** waited too long for a connection/capacity lease from the pool.
- **Connect timeout:** waited too long to establish a TCP connection to the remote endpoint.
- **TLS handshake timeout:** TLS took too long; managed separately or by the transport.
- **Response/read timeout:** waited too long for response headers or data, with library-specific semantics.
- **Overall deadline:** total logical call budget covering admission, acquire, retries, body, and processing.

A log saying “connection timeout” is ambiguous between **pool acquire** and **TCP connect**; inspect exception class, phase, and config.

### 3.3. A New Connection Is Not a New Request

A persistent keep-alive connection serves many requests sequentially over time. While an HTTP/1.1 connection is busy, libraries do not send a second concurrent request over it; with HTTP/2, multiple streams share one connection concurrently.

Therefore:

```text
HTTP attempts per minute = 2000
TCP connections created  = 30
Current active sockets   = 8
```

All three numbers can be true simultaneously. Never infer “8 active connections → only 8 requests running”, especially under HTTP/2.

### 3.4. HTTP/2 Multiplexing Changes Pool Interpretation

```text
HTTP/1.1:
  Connection 1 -> Request A
  Connection 2 -> Request B
  Connection 3 -> Request C

HTTP/2:
  Connection 1
      |- Stream A
      |- Stream B
      |- Stream C
      |- Stream D
```

One HTTP/2 connection carrying 80 active streams can show **1 socket connection**. The bottleneck may be `SETTINGS_MAX_CONCURRENT_STREAMS`, stream-level flow control, buffered bytes, or event-loop CPU rather than TCP socket count. Pool implementations may open more connections or queue streams depending on client/server/settings; **never assume one uniform policy across all HTTP/2 clients**.

### 3.5. HTTP/3 and Proxies Also Shift Counts

Under HTTP/3/QUIC, TCP socket counts no longer reflect connections like HTTP/1.1; protocol/version specifics dictate metrics. Forward proxies maintain their own upstream connection pools, so your app's HTTP client pool measures **app→proxy** connections, not directly **proxy→origin**.

### 3.6. Reading a Pool Snapshot Example

```text
maxConnections=32
activeConnections=32
idleConnections=0
pendingAcquires=160
pendingAcquireP95=1.8s
HTTP response P95 from origin (server side)=120ms
```

This signals client-side pool saturation worth investigating. Possible root causes:

- Too many concurrent requests.
- Response bodies not consumed/closed, preventing connections from returning.
- Slow upstream holding active connections longer.
- Long-lived streaming holding connections/streams.
- Pool sized too small for workload—though enlarging it may overload upstream.

**First action:** find **why** active connections are not draining rather than blindly bumping `maxConnections`.

## 4. Thread Pools: Capacity for CPU, Blocking I/O, and Callbacks

### 4.1. Executor Metrics

A `ThreadPoolExecutor` exposes:

- `poolSize`: current threads in the pool.
- `activeCount`: approximate count of threads executing tasks.
- `corePoolSize`/`maxPoolSize`: configured capacity bounds.
- `queue.size`: queued tasks awaiting execution.
- `completedTaskCount`: tasks completed since pool creation.
- `rejectedExecutionCount`: must be instrumented in `RejectedExecutionHandler`, not always a built-in public counter.
- Task queue wait and execution duration: must be measured explicitly to separate “waiting” from “running”.

`ThreadPoolExecutor` getters return **instantaneous estimates**, not atomic snapshots of a concurrent system. Rely on trends/percentiles alongside throughput rather than firing alerts on one isolated tick.

### 4.2. An Executor Is Not an HTTP Connection Pool

```text
Thread pool: 16 active workers
HTTP pool:  8 active connections, 20 pending
```

Perhaps 8 workers are blocked on HTTP while 8 decode or wait on DB. Expanding the thread pool from 16 to 64 may push pending acquires higher with zero throughput gain—the bottleneck is connection capacity, protocol, or upstream, not worker threads.

Conversely, an HTTP pool with 40 idle connections while the executor queue grows and `active=max` means workers are likely tied up in CPU-heavy JSON mapping, regexes, blocking JPA, or synchronous logging. Enlarging the HTTP pool here accomplishes almost nothing.

### 4.3. Beware of Unbounded Queues

```java
// Misleading: fixed thread count, yet default queue can grow
// huge if producers outpace consumers.
java.util.concurrent.ExecutorService service =
        java.util.concurrent.Executors.newFixedThreadPool(16);
```

`newFixedThreadPool` typically uses an unbounded queue, risking memory growth and soaring queue age under load. `newCachedThreadPool` can spawn huge thread counts under blocking tasks, making resource pressure unpredictable. For HTTP integration, **bounded queues + explicit admission/rejection** are far easier to reason about.

### 4.4. Local Rejection Is Not Origin HTTP 429

```text
LOCAL_EXECUTOR_REJECTED:
  Task never entered executor; no HTTP attempt likely occurred.

LOCAL_BULKHEAD_REJECTED:
  Concurrency permit denied; no HTTP request sent.

PROVIDER_HTTP_429:
  An actual HTTP attempt received 429 from origin/proxy.
```

All three must have distinct metrics and trace attributes. Folding them into `http.status=429` misleads dashboards into blaming provider rate limits and can cause retry layers to hammer harder.

## 5. Event Loops: I/O Progress Depends on a Handful of Threads

Reactor Netty, Netty, and many async HTTP transports use event loops to drive sockets and schedule callbacks. Each event loop usually handles **many connections**, without dedicating a thread per HTTP request.

```mermaid
flowchart LR
    A["Event loop thread #1"] --> B["Socket A read/write"]
    A --> C["Socket B read/write"]
    A --> D["TLS + protocol frames"]
    A --> E["Scheduled tasks / callbacks"]
    E --> F["Short nonblocking handler"]
    E -. "If blocking CPU/I/O" .-> G["Event-loop lag + queue buildup"]
```

### 5.1. An “Active” Event-Loop Thread Is Not Necessarily “Healthy”

An event loop staying active handling I/O is normal. Watch:

- Pending callback/event-loop tasks.
- Event-loop scheduling delay/lag.
- Thread CPU usage and blocked/waiting stack traces.
- HTTP response/connection acquire p99 under load.
- Blocking calls like `Thread.sleep`, JDBC/JPA, `Future.get`, synchronous file I/O, and heavy JSON validation.
- GC pauses or container CPU throttling stalling all loops.

Do not declare an event loop blocked merely from high CPU; it might be doing legitimate high-throughput I/O. Combine lag, pending tasks, CPU, flame graphs, and latency to distinguish.

### 5.2. Anti-Pattern: Blocking on the Reactor Netty Event Loop

```java
public reactor.core.publisher.Mono<String> unsafe(
        org.springframework.web.reactive.function.client.WebClient client) {
    return client.get()
            .uri("/v1/items/42")
            .retrieve()
            .bodyToMono(String.class)
            .map(body -> {
                try {
                    Thread.sleep(500); // Blocks the signal-emitting thread.
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
                return body;
            });
}
```

If `map` executes on the I/O event loop, every response stalls that loop for ~500 ms, delaying hundreds of multiplexed connections. **Async APIs do not automatically make callbacks nonblocking**: nonblocking behavior depends on application code.

### 5.3. Bounded Offloading of Blocking Work

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<TrustedItem> result = client.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .flatMap(dto -> Mono.fromCallable(
                        () -> blockingJpaLookupAndValidate(dto))
                .subscribeOn(Schedulers.boundedElastic()));
```

`boundedElastic` helps isolate **a controlled amount of blocking work** off the event loop, though it is not infinite capacity; it enforces its own thread/queue limits and can saturate. For CPU-intensive work, use a dedicated bounded pool/scheduler; better yet, adopt R2DBC, nonblocking APIs, or reduce blocking work.

### 5.4. `publishOn` and `subscribeOn` Do Not Cure Bottlenecks by Themselves

- `subscribeOn` governs upstream subscribe/execution placement per Reactor semantics.
- `publishOn` switches downstream signal processing to another scheduler.
- Operator placement decides which code stays on the event loop.
- Creating a fresh `Scheduler`/executor **per request** is a resource/lifecycle leak.
- Careless use of `parallel()` or high `flatMap(concurrency)` unleashes concurrent HTTP attempts and drives up pool pending waits.

Bound queues and concurrency at every boundary rather than just moving blocking from an event loop onto an unbounded thread pool.

## 6. Queue Wait, Service Time, and Little's Law

### 6.1. Three Quantities

```text
λ (arrival/throughput): operations per second
W (time in system):    average time in queue + service
L (number in system):  average concurrent operations
```

In a steady-state system with consistent measurement definitions:

\[
L \approx \lambda W
\]

At 200 HTTP attempts/second averaging 100 ms each (across the measured in-flight span):

\[
L \approx 200 \times 0.1 = 20
\]

Steady state averages ~20 in-flight requests before bursts or tail effects. If response latency rises from 100 ms to 1 second at the same 200/s arrival rate, concurrency demand jumps to ~200. With a pool/bulkhead capped at 32, queues build immediately.

**Note:** Little's Law relates averages in steady state; never plug p99 into the formula and claim it gives exact capacity. For bursty, heavy-tailed workloads with retries, HTTP/2, or overlapping workloads, load-test and inspect distributions.

### 6.2. Utilization vs. Queue Wait Is Nonlinear

With fixed pool/executor capacity, pushing utilization close to 100% causes wait times to shoot up due to bursts and service-time variance. Never target “100% busy pool” when latency SLOs matter. **Reserve headroom** for p99 spikes, retries, GC pauses, and provider jitter.

### 6.3. Queue Depth Differs from Queue Age

```text
Queue A: depth=100, oldestAge=20ms, drains quickly
Queue B: depth=10,  oldestAge=30s, stalled tasks
```

Queue B can violate SLOs far worse despite lower depth. Measure:

1. Depth gauge and max.
2. Oldest pending age (when measurable).
3. Time-in-queue histogram/timer.
4. Enqueue/dequeue rates.
5. Rejections/timeouts/cancellations.
6. Stalled work items (stuck leases/attempts).

Sampling depth once every 60 seconds misses 2-second queue spikes completely; queue wait timers and rejection counters catch short spikes even when instantaneous depth returns to 0.

### 6.4. Multi-Layer Queueing Adds Up

```text
Application queue wait      500ms
Rate limiter wait           400ms
Bulkhead wait               300ms
Pool pending acquire        900ms
Origin processing           100ms
Body decode                 100ms
--------------------------------
Total                       2.3s
```

Some stages can overlap, so raw addition isn't always exact. Yet this decomposition clearly reveals **2.2 out of 2.3 seconds occurred outside the origin**. Under an overall deadline, every queue must honor the **remaining budget** instead of resetting timeouts fresh.

## 7. Four Diagnostic Questions Before Enlarging Any Pool

1. **Where are requests waiting?** Application queue, executor, connection pending acquire, DNS/connect, origin TTFB, or post-response DB?
2. **Which resource is actually full?** Active HTTP connections, HTTP/2 streams, executor threads, event-loop lag, Hikari DB connections, or provider concurrency?
3. **Is something leaking, stuck, or cancelled?** Unclosed response bodies, long streams, hung futures, unreleased leases, or unowned queue tasks?
4. **If capacity increases, where does load shift?** Raising HTTP `maxConnections` can push 429/503 onto the provider; adding threads can spike DB/HTTP pending; enlarging queues increases timeouts and heap pressure.

**Preliminary rule:** before tweaking config, measure **at the right layer**, establish root cause, and check traffic/business envelopes. Enlarging a pool is a **hypothesis to test**, not a default fix for latency.

## 8. Designing an Outbound HTTP Metric Contract

### 8.1. Suggested Meter Table

| Layer | Suggested meter | Type | Usage |
| --- | --- | --- | --- |
| Logical call | `integration.operation.duration` | Timer | Business operation SLO across all attempts |
| HTTP attempts | `integration.http.attempts` | Counter | Attempts, distinct from logical requests |
| HTTP client | `http.client.requests` | Timer | Client call/attempt duration per framework integration |
| HTTP pool | `integration.pool.active` | Gauge | Active/leased connections or leases |
| HTTP pool | `integration.pool.idle` | Gauge | Idle/available connections |
| HTTP pool | `integration.pool.max` | Gauge | Max configured connections |
| HTTP pool | `integration.pool.pending` | Gauge | Pending connection acquires |
| Acquire | `integration.pool.acquire.time` | Timer | Wait time for pool capacity |
| Acquire | `integration.pool.acquire.timeout` | Counter | Failed to acquire connection in time |
| Connect/TLS | `integration.http.connect.time` | Timer | Cost of opening new network connections |
| Connection | `integration.http.connection.created` | Counter | Churn rate when reuse drops |
| Executor | `integration.executor.active` | Gauge | Workers running tasks |
| Executor | `integration.executor.queued` | Gauge | Queued tasks |
| Executor | `integration.executor.rejected` | Counter | Rejected tasks |
| Executor | `integration.executor.queue.time` | Timer | Task wait before execution |
| Event loop | `integration.eventloop.pending.tasks` | Gauge | Pending callbacks/tasks if instrumentable |
| Event loop | `integration.eventloop.lag` | Timer/Distribution | Scheduling delay of callbacks |
| App queue | `integration.queue.depth` | Gauge | Pending business jobs |
| App queue | `integration.queue.oldest.age` | Gauge | Oldest queued item age |
| App queue | `integration.queue.wait` | Timer | Delay from enqueue to dequeue/start |
| Bulkhead | `integration.bulkhead.inflight` | Gauge | HTTP attempts holding a permit |
| Bulkhead | `integration.bulkhead.rejected` | Counter | Local rejections/deferrals |
| Retry | `integration.http.retry.attempts` | Counter | Retry amplification |
| Cancellation | `integration.http.cancelled` | Counter | Caller/job cancellations |
| Parsing | `integration.http.response.bytes` | DistributionSummary | Size of received/processed responses |

**Names in this table are design illustrations**, not built-in defaults of Micrometer, Spring, Netty, or OkHttp. Where the framework already emits an equivalent meter, **reuse it** and fill only genuine gaps rather than creating conflicting timers (e.g., naming a whole-operation timer so it looks per-attempt).

### 8.2. Counter, Gauge, Timer, and DistributionSummary

- **Counter:** cumulative event count (retries, timeouts, rejections); derive rates from growth speed.
- **Gauge:** instantaneous snapshot at scrape time (active connections, pending tasks, queue depth); can miss short peaks.
- **Timer/histogram:** durations; inspect p50/p95/p99 distributions, not averages alone.
- **Distribution summary:** response bytes/records; check p95/p99 and sum to catch anomalous payloads.
- **Long-task timer:** useful for long-running jobs/chains; does not replace per-attempt tracing.

In Prometheus, server-side percentiles aggregated across instances via histogram buckets outperform unaggregatable client-side percentiles; align buckets with SLOs while bounding cardinality and cost. Never average pod p99s to compute cluster p99.

### 8.3. High Cardinality Is Both an Operational and Security Bug

Anti-pattern tags:

```text
uri="/v1/orders/ord-104?token=abc..."
orderId="ord-104"
tenantId="tenant-A"
idempotencyKey="a8...x"
requestBody="{...}"
exceptionMessage="request to https://...signed..."
```

Better:

```text
provider="inventory-partner"
client="inventory-write"
operation="reservation.create"
uri="/v1/reservations"
method="POST"
outcome="timeout"
error_class="response_timeout"
protocol="h2"
pool="inventory-http"
```

Route templates and fixed aliases are far safer than full URLs. Never attach raw user hosts, access tokens, signed URLs, query cursors, customer IDs, or unbounded exception class names as metric labels. **Never use trace ID as a metric label**; trace IDs belong in traces and data-minimized logs.

### 8.4. Classify Outcomes, Not Just Statuses

```text
HTTP_200                   : received response status 200
HTTP_429                   : provider/proxy replied 429
HTTP_503                   : provider/proxy replied 503
POOL_ACQUIRE_TIMEOUT       : no request sent because no pool capacity
TCP_CONNECT_TIMEOUT        : network connection did not establish in time
TLS_HANDSHAKE_FAILURE      : TLS peer/handshake failed
RESPONSE_TIMEOUT           : no complete response in configured phase
CALLER_CANCELLED           : local operation cancelled
LOCAL_RATE_LIMITED         : no HTTP attempt admitted
LOCAL_EXECUTOR_REJECTED    : no task accepted
DECODING_FAILURE           : bytes received, parse/validation failed
```

Remember that network timeouts **never prove the origin did not receive the request**; for side-effecting POSTs, recovery requires idempotency or status lookup. An `IOException` may be wrapped across libraries; instrumentation should unwrap causes **without logging credentials**.

### 8.5. Dimensions and Meter Ownership

Slice metrics by provider alias, pool name, app instance, logical operation, and outcome—avoid putting every tag on every meter:

- Connection pool gauges: `pool`, `client`, `instance` usually suffice.
- HTTP duration: `method`, `templated URI`, `status class`, `provider`.
- Executor metrics: `executor name`, `instance`; no endpoint IDs needed.
- Event-loop metrics: `loop group`/`instance`; no raw request URLs needed.
- Queue metrics: `queue type`/`priority class`; no queue item IDs needed.

Clarify meter ownership: does the metric come from the connector/library or an app wrapper, can retries double-count it, are cancellations recorded, and is its unit **logical operations** or **HTTP attempts**?

## 9. Spring Boot, Micrometer, and Observation

In Spring Boot with Actuator/Micrometer, `RestClient` or `WebClient` built through Boot-managed builders receives Observation/metrics/tracing wiring. **Do not assume clients created manually with `new`/`create` outside Spring receive the same instrumentation.**

### 9.1. Three Typical Layers

```text
Spring logical operation / @Observed service
  -> Spring HTTP client observations (RestClient/WebClient)
  -> Transport-specific meters (Apache HC5 / Reactor Netty / custom)
  -> JVM/executor/Hikari/DB/network telemetry
```

Spring Observations provide context for timers and traces; Reactor Netty exposes its own connection-provider/transport metrics when enabled. Two layers can record **durations with different start/end boundaries**. Never add all timers together into a single “request time”.

### 9.2. Instrumented `RestClient` from Boot-Managed Builder

Spring Boot configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class PartnerRestClientConfig {
    @Bean
    RestClient inventoryRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .build();
    }
}
```

In Boot, injecting the framework-managed `RestClient.Builder` (unlike calling `RestClient.builder()` directly) applies customizers and observations. Still verify versions, starters, meter registries, tracing bridges, observation conventions, and request factories before expecting meters to emit. Tag per-bean/per-operation clients with **fixed aliases** rather than creating separate pool names per HTTP request.

### 9.3. HTTP Client Observation Excludes Upstream Queue Wait

If you enqueue a request in a `BlockingQueue` for 5 seconds before a worker calls `RestClient`, HTTP client observation measures only **after the worker starts**. For end-to-end SLOs, start an operation timer **at ingress/submission**; to isolate bottlenecks, add a separate queue-wait timer.

### 9.4. Tracing and Metrics Complement Each Other

- **Metrics**: reveal saturation, percentiles, and trends across all requests.
- **Tracing**: explains path and phase timings for sampled individual requests.
- **Structured logs**: provide correlation, classified errors, and retry/throttle decisions.
- **Profiling/JFR/thread dumps**: expose event-loop blocking, allocations, CPU/GC, and hot stacks during bottlenecks.

Never rely on 1% trace sampling to catch every queue spike, and never dump raw response bodies into spans. During incidents, rely on targeted controlled instrumentation and redaction.

## 10. Classic Apache HttpClient 5: Clear Pool Statistics API

With `org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager`, you can inspect total and per-route pool stats. This is common when Spring `RestClient`/`RestTemplate` uses an Apache HC5 request factory.

### 10.1. `PoolStats` and Meaning

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.pool.PoolStats;

public final class ApachePoolSnapshot {
    private final PoolingHttpClientConnectionManager manager;

    public ApachePoolSnapshot(
            PoolingHttpClientConnectionManager manager) {
        this.manager = manager;
    }

    public PoolStats current() {
        return manager.getTotalStats();
    }

    public String safeSummary() {
        PoolStats stats = current();
        return "leased=" + stats.getLeased()
                + ", available=" + stats.getAvailable()
                + ", pending=" + stats.getPending()
                + ", max=" + stats.getMax();
    }
}
```

`leased` is currently checked-out connections; `available` is idle reusable connections; `pending` is requests waiting for a lease; `max` is total capacity. `getStats(HttpRoute)` provides per-route stats when needed, though never create a `route=raw untrusted URL` tag; use allowlisted route aliases.

### 10.2. Binding Micrometer Gauges to a Shared Manager

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;

public final class ApachePoolMetrics {
    public static void register(
            MeterRegistry registry,
            String clientAlias,
            PoolingHttpClientConnectionManager manager) {
        Gauge.builder("integration.http.pool.leased",
                manager, cm -> cm.getTotalStats().getLeased())
                .tag("client", clientAlias)
                .register(registry);
        Gauge.builder("integration.http.pool.available",
                manager, cm -> cm.getTotalStats().getAvailable())
                .tag("client", clientAlias)
                .register(registry);
        Gauge.builder("integration.http.pool.pending",
                manager, cm -> cm.getTotalStats().getPending())
                .tag("client", clientAlias)
                .register(registry);
        Gauge.builder("integration.http.pool.max",
                manager, cm -> cm.getTotalStats().getMax())
                .tag("client", clientAlias)
                .register(registry);
    }
}
```

**Required assumption:** `manager` is a singleton/shared bean actually used by the `CloseableHttpClient` inside the Spring request factory, with Spring-managed lifecycle. Creating a fresh manager per request renders gauges meaningless, destroys connection reuse, and leaks resources. Micrometer gauges typically hold weak references to the observed object; manage object references/lifecycles properly rather than creating temporary objects just to register gauges.

### 10.3. Two Timeouts Never to Confuse

In Apache HC5, common timeouts are:

- `connectionRequestTimeout` on request config: waiting for a lease from the pool.
- `connectTimeout`: establishing TCP/proxy connection (exact configuration depends on HC5 version/manager).
- `responseTimeout`: waiting for response per request semantics.
- Socket/read timeout, TLS, and overall deadline: verify per version/transport.

When pool `pending` rises and requests throw `ConnectionRequestTimeoutException` (or its framework-wrapped equivalent), never report “Inventory TCP connect timeout”. Inspect the cause chain and **failure point** in the client.

### 10.4. Response Bodies Must Be Consumed/Closed

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.io.entity.EntityUtils;

try (var response = httpClient.execute(
        new HttpGet("https://inventory.partner.example/v1/items"))) {
    if (response.getEntity() != null) {
        byte[] bytes = EntityUtils.toByteArray(
                response.getEntity());
        // Parse with explicit response-size limit in production.
    }
}
```

This example only shows resource lifecycle and is **unsafe for unbounded bodies**: `EntityUtils.toByteArray` buffers the response in memory; in production, use bounded input processing/consumer APIs and close responses even when decoding fails. Unreleased response streams hold `leased` connections at `max`, driving up `pending` and crashing throughput.

### 10.5. Tracing Pool Wait Time

`PoolStats` only gives a pending count snapshot, not p99 lease wait. Add instrumentation around request execution or connection manager hooks (or proxy/test boundaries) to measure:

```text
start: attempted pool acquire
end:   connection lease granted OR acquire failed/timed out/cancelled
metric: pool_acquire_duration{client="inventory",result="granted|timeout|cancelled"}
```

Avoid poking private internals if HC5 lacks a simple public hook; approximate at wrapper boundaries and verify with integration tests. Prefer built-in HC5 metrics or framework bridges if your version provides them.

## 11. OkHttp: Dispatcher Queue Differs from Connection Pool

In OkHttp, `Dispatcher` manages **asynchronous call scheduling** via `maxRequests` and `maxRequestsPerHost`, while `ConnectionPool` holds reusable sockets.

### 11.1. Reading `Dispatcher` and `ConnectionPool`

```java
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

public final class OkHttpSnapshot {
    public static String describe(OkHttpClient client) {
        Dispatcher dispatcher = client.dispatcher();
        ConnectionPool pool = client.connectionPool();

        return "runningCalls=" + dispatcher.runningCallsCount()
                + ", queuedAsyncCalls="
                + dispatcher.queuedCallsCount()
                + ", connections=" + pool.connectionCount()
                + ", idleConnections=" + pool.idleConnectionCount();
    }
}
```

Notes:

- `queuedCallsCount()` mainly tracks **async calls** queued by `Dispatcher`, not every synchronous `execute()` waiting elsewhere.
- `runningCallsCount()` covers synchronous and asynchronous calls tracked by `Dispatcher`; **do not** equate it with socket count.
- `ConnectionPool.connectionCount()` and `idleConnectionCount()` are socket/reuse snapshots, not an Apache-HC5-style pending-acquire gauge.
- `Dispatcher.maxRequests`/`maxRequestsPerHost` govern async `enqueue`; synchronous `execute` is not gated identically by dispatcher queues. Add an application bulkhead for a global in-flight cap covering both sync and async.
- HTTP/2 multiplexing and connection coalescing can make per-host connection counts differ from call counts.

### 11.2. Micrometer Gauges for OkHttp

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import okhttp3.OkHttpClient;

public final class OkHttpMetrics {
    public static void bind(
            MeterRegistry registry,
            OkHttpClient client,
            String alias) {
        Gauge.builder("integration.okhttp.calls.running",
                client, c -> c.dispatcher().runningCallsCount())
                .tag("client", alias).register(registry);
        Gauge.builder("integration.okhttp.calls.queued",
                client, c -> c.dispatcher().queuedCallsCount())
                .tag("client", alias).register(registry);
        Gauge.builder("integration.okhttp.connections.total",
                client, c -> c.connectionPool().connectionCount())
                .tag("client", alias).register(registry);
        Gauge.builder("integration.okhttp.connections.idle",
                client, c -> c.connectionPool().idleConnectionCount())
                .tag("client", alias).register(registry);
    }
}
```

Reuse the client instance; each instance owns its own dispatcher and pool. Calling `new OkHttpClient()` per HTTP call fragments stats, kills keep-alive reuse, and inflates TLS/socket overhead.

### 11.3. `EventListener` for Network Phases

`OkHttp EventListener` provides callbacks such as:

```text
callStart
dnsStart / dnsEnd
connectStart / secureConnectStart / secureConnectEnd / connectEnd
connectionAcquired / connectionReleased
requestHeadersStart / requestHeadersEnd
requestBodyStart / requestBodyEnd
responseHeadersStart / responseHeadersEnd
responseBodyStart / responseBodyEnd
callEnd / callFailed
```

You can store `System.nanoTime()` timestamps **per call** inside the listener and record durations with safe tags. Callback ordering and frequency vary with DNS candidates, redirects, retries, connection reuse, and HTTP/2; never assume DNS/connect fire on **every** request. Handle `callFailed`/cancellation so measurements aren't dropped and state never leaks.

### 11.4. Unclosed Response Bodies

```java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://inventory.partner.example/v1/items")
        .build();
try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
                "Upstream status " + response.code());
    }
    // Consume body with size bounds and decoder validation.
}
```

`try-with-resources` releases response resources. Returning `Response` to another layer without a clear ownership/`close` contract leaks connections; seeing many idle sockets in a pool still does not prove response bodies are consumed cleanly.

### 11.5. Pending Call Limits Do Not Replace Provider Quotas

Even with `Dispatcher.maxRequests=64`, fast calls can still fire thousands of calls per minute. That is a **concurrency cap**, not a rate limiter. Moreover, a queue of 1,000 pending calls can breach deadlines; for strict admission control, use bounded application queues and retry policies scoped to logical operations.

## 12. JDK `HttpClient`: Instrumenting What the Public API Actually Exposes

JDK `java.net.http.HttpClient` performs connection reuse, version negotiation, async I/O, and internal executor management, yet has no public general-purpose **per-instance pool stats API** analogous to `PoolingHttpClientConnectionManager.getTotalStats()` or OkHttp `connectionPool()`.

### 12.1. Do Not Invent a `getConnectionPool()`

Anti-pattern:

```java
// No standard public JDK HttpClient API like this exists:
// httpClient.getConnectionPool().getLeasedCount();
```

If deep pool metrics are needed, consider:

- Metrics at application admission, HTTP attempts, completion, and cancellation.
- Instrumenting custom executors that you supply explicitly.
- Java Flight Recorder (JFR), thread dumps, socket/proxy telemetry, and JDK HTTP client diagnostics per JDK version.
- Reverse proxies / egress gateways exposing counters and connection stats.
- Choosing a transport with public pool metrics if pool observability is mandatory.

Never reflect on internal JDK classes in production and rely on them as supported APIs; internals can change in any JDK update.

### 12.2. An HTTP Attempt Timer for `sendAsync`

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

public final class JdkTimedClient {
    private final HttpClient client;
    private final MeterRegistry meterRegistry;

    public JdkTimedClient(
            HttpClient client, MeterRegistry meterRegistry) {
        this.client = client;
        this.meterRegistry = meterRegistry;
    }

    public CompletableFuture<HttpResponse<String>> send(
            HttpRequest request, String operationAlias) {
        Timer.Sample sample = Timer.start(meterRegistry);
        final CompletableFuture<HttpResponse<String>> result;
        try {
            result = client.sendAsync(
                    request, HttpResponse.BodyHandlers.ofString());
        } catch (RuntimeException ex) {
            sample.stop(Timer.builder("integration.jdk.attempt.time")
                    .tag("operation", operationAlias)
                    .tag("outcome", "submission_error")
                    .register(meterRegistry));
            throw ex;
        }

        return result.whenComplete((response, error) -> {
            String outcome = error != null
                    ? "failed"
                    : (response.statusCode() >= 500
                            ? "http_5xx"
                            : "response");
            sample.stop(Timer.builder("integration.jdk.attempt.time")
                    .tag("operation", operationAlias)
                    .tag("outcome", outcome)
                    .register(meterRegistry));
        });
    }
}
```

**Key limitation:** the timer in `whenComplete` measures from submission until the `sendAsync` future completes per its `BodyHandler`; with `ofString()`, the body is aggregated before completion, whereas `ofInputStream()` can complete early once headers/stream are ready, **excluding** full body consumption. Streaming requires timing across `InputStream`/`BodySubscriber` lifetime through close/cancel. This example does not break down connect vs. acquire vs. DNS/TLS; never label the total duration as “upstream server latency”.

### 12.3. Custom Executors and Async Callbacks

```java
import java.net.http.HttpClient;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 12, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy());

HttpClient http = HttpClient.newBuilder()
        .executor(executor)
        .build();
```

`HttpClient.Builder.executor` provides an executor for JDK client tasks per its implementation contract; it **does not** grant control over selectors, network I/O threads, or guarantee every callback runs on your preferred executor. An undersized executor or rejected tasks can cause puzzling latency or failures. Manage its lifecycle, load-test it, and monitor queue/active/rejections on the **real executor**.

With `CompletableFuture.thenApply`, callbacks can execute on whichever thread completed the future. For CPU-heavy mapping/validation, use `thenApplyAsync(..., boundedApplicationExecutor)` to isolate CPU work and instrument that executor. Never accidentally run blocking DB calls on JDK HTTP internal workers.

### 12.4. JDK HTTP/2 Makes Deducing Pool Usage from Socket Counts Harder

`HttpClient.Version.HTTP_2` is only a preference/negotiation; response `version()` shows the negotiated protocol per exchange. When HTTP/2 multiplexes streams across one connection, monitor **attempt concurrency, stream delays, and application pressure** instead of estimating capacity from OS `ESTABLISHED` sockets.

### 12.5. Do Not Pick a `BodyHandler` Just to “Get a Metric”

`BodyHandlers.ofString()` buffers large bodies and drives memory pressure; response timing is no excuse to turn streaming downloads into unbounded aggregates. For large bodies, wrap bounded streaming/size checks with close lifecycles and instrument body consumption directly instead of forcing full materialization.

## 13. Reactor Netty: `ConnectionProvider` and Pool Queueing

`WebClient` typically uses Reactor Netty as its HTTP connector. `ConnectionProvider` manages the connection pool while Netty event loops drive I/O. **Micrometer-based connection provider metrics** help distinguish pool saturation, outbound network issues, and application processing.

### 13.1. Configuring a Named `ConnectionProvider`

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class InventoryReactiveClientConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnectionProvider() {
        return ConnectionProvider.builder("inventory-http")
                .maxConnections(32)
                .pendingAcquireMaxCount(128)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .metrics(true)
                .build();
    }

    @Bean
    WebClient inventoryWebClient(
            ConnectionProvider inventoryConnectionProvider) {
        HttpClient netty = HttpClient
                .create(inventoryConnectionProvider)
                .responseTimeout(Duration.ofSeconds(5));

        return WebClient.builder()
                .baseUrl("https://inventory.partner.example")
                .clientConnector(
                        new ReactorClientHttpConnector(netty))
                .build();
    }
}
```

**Reading this configuration accurately:**

- `maxConnections(32)` caps pool connections per implementation/config; it does **not** mean “max 32 concurrent HTTP requests” across all protocols (HTTP/2 multiplexes).
- `pendingAcquireMaxCount(128)` caps requests waiting for a pool permit/connection; exceeding it fails locally.
- `pendingAcquireTimeout(2s)` caps waiting for acquisition, not TCP connect or origin response.
- `metrics(true)` enables connection provider metrics when Micrometer/a metrics recorder exists at runtime.
- `responseTimeout(5s)` is a transport-layer response timeout; **it does not enforce an end-to-end deadline** across queues, retries, body decoding, and DB.
- `destroyMethod="dispose"` ensures clear ownership/lifecycle for custom providers; never dispose after a single HTTP request finishes.

**HTTP/2 note:** `ConnectionProvider` behavior, pool mechanics, and metrics for HTTP/2 can vary across Reactor Netty releases—notably operating at the connection level rather than stream level. Do not interpret `maxConnections=32` as a hard cap of 32 streams.

### 13.2. Commonly Observed Meter Names

When Reactor Netty + Micrometer metrics are enabled, common meter families in several versions include:

```text
reactor.netty.connection.provider.total.connections
reactor.netty.connection.provider.active.connections
reactor.netty.connection.provider.idle.connections
reactor.netty.connection.provider.pending.connections
reactor.netty.connection.provider.max.connections
reactor.netty.connection.provider.max.pending.connections
reactor.netty.connection.provider.pending.connections.time

reactor.netty.http.client.response.time
reactor.netty.http.client.connect.time
reactor.netty.http.client.tls.handshake.time
reactor.netty.eventloop.pending.tasks
```

**This is a reference list, not a promise that every version emits all of these meters.** Some meters appear only after the corresponding event occurs (like a TLS handshake or pending acquire), and names/tags can differ under custom metrics recorders, global registries, Spring Boot Observation, or different Reactor Netty versions. Verify against `/actuator/metrics`, your exporter, or the actual registry of **your running app**.

### 13.3. Scoping `pending.connections` Accurately

When `pending.connections` spikes:

1. Check pool name and tags (an app often has multiple pools).
2. Check active and max connections at the same timestamp.
3. Check the request protocol: HTTP/1.1 vs. HTTP/2.
4. Check connection reuse, response body consumption, and client cancellation.
5. Check origin latency; slow downstreams hold connections longer.
6. Check whether retries or parallel subscriptions inflated request admission.

`pending.connections` is the queue inside the **connection provider**; it does not count application jobs waiting on a rate limiter or pending tasks on an event loop.

### 13.4. Isolate `ConnectionProvider`s by Destination / Traffic Class

```text
inventory-http:
  write reservations; latency-sensitive, idempotency policy

catalog-http:
  bulk reads; high throughput, large response bodies

payments-http:
  critical operations; small concurrency budget, strict auditing
```

Separate pools reduce **resource interference**. However, if all pools share one provider key/quota, add a shared rate limiter above the pools; splitting pools does not give you extra provider quota. Use stable pool names—never generate a provider name per tenant, order, or request, which causes memory and cardinality explosions.

### 13.5. Avoid Unbounded Pool Configurations

An unbounded pending queue accumulates work whose deadlines have already expired. An oversized max pool blasts sudden bursts at the provider, driving 429/503s and TLS/connection memory usage. Balance **concurrency caps, bounded pending-acquire queues, timeouts, and application backpressure**. Never treat the connection provider's pending queue as a durable queue for critical jobs.

## 14. Reactor Netty: Event-Loop Metrics and Detecting Blocking

### 14.1. Separating Loop Task Backlogs from Connection Queues

```text
Event-loop pending tasks ↑
Connection provider pending ↑
Origin p95 latency normal
App CPU high
```

Here event loops may be falling behind on callbacks and connection releases, causing secondary pool pressure. Conversely:

```text
Event-loop pending tasks ~ low
Connection provider pending ↑
Origin response p99 ↑
App CPU normal
```

Here slow upstreams are holding connections open, causing pool pending. Both show rising connection queues, yet have different root causes.

### 14.2. Event-Loop Lag Is a Distinct Signal

One way to measure lag:

```text
expected callback execution time = t_expected
actual callback execution time   = t_actual
lag = max(0, t_actual - t_expected)
```

Measure with a monotonic clock by scheduling a periodic **lightweight task** on the observed scheduler/event loop. Never schedule probes on **every request**, never busy-spin, and never assume `lag=0` proves the loop is healthy. Prefer built-in Reactor Netty event-loop meters and JFR/BlockHound in tests; load-test any custom lag probe because probes themselves consume loop time.

### 14.3. BlockHound in Tests, Not Forced in Production

BlockHound (when compatible with your Reactor/JDK versions) can catch certain blocking calls on nonblocking threads during **tests**:

```java
// Test-only concept: verify library/JDK compatibility first.
// reactor.blockhound.BlockHound.install();
// A scheduled Reactor event-loop Thread.sleep(...) should be detected.
```

This is not a universal runtime contract across all projects; BlockHound/agents have JDK/module requirements and do not detect every blocking API. Combine thread dumps, JFR, flame graphs, and counters as complementary evidence; never treat a test framework as production auto-remediation.

### 14.4. Reactor Netty Event Loops vs. `ThreadPoolExecutor`

A Netty event loop **is not** a `ThreadPoolExecutor` you inspect via `getActiveCount()` or scale with `maxPoolSize`. It runs I/O callbacks and task queues using Netty primitives. `reactor.netty.eventloop.pending.tasks` (when emitted in your version) counts tasks queued on the event loop, not pending HTTP requests.

### 14.5. When Do You Need More Event-Loop Threads?

Event-loop thread count depends on CPU, workload, sharing, and Reactor Netty configuration. Adding threads can help when loops are CPU-saturated by **legitimate nonblocking I/O**, yet it will never fix:

- Blocking JPA or `Thread.sleep` on the event loop.
- An undersized HTTP connection pool.
- A 10-second origin service response.
- Unbounded application queues.
- Leaked response bodies.
- An external API rate limit of 100 calls/min.

First eliminate blocking, cut fan-out, bound concurrency, and inspect GC/CPU throttling before tuning loop resources. Global Reactor Netty `LoopResources` may be shared between clients and servers; benchmark and evaluate blast radius before modifying.

### 14.6. Event-Loop Health in Kubernetes / Containers

A pod with overly tight CPU requests/limits gets CPU throttled, spiking loop scheduling lag even when upstreams are healthy. Monitor:

- Process CPU and container CPU throttling.
- GC pauses and heap/off-heap/direct buffer memory.
- Netty event-loop pending/lag.
- HTTP client response time, pool pending, and app p99.
- Node network errors/packet loss where available.

Do not blame a “Netty bug” simply because loop pending climbs inside a severely CPU-throttled pod.

## 15. Spring `WebClient`: Subscriptions and HTTP Attempt Counts

A cold `Mono`/`Flux` sends no HTTP request when declared. When a subscriber **subscribes**, the request runs; multiple subscriptions or retries generate multiple HTTP attempts.

### 15.1. Example of a Publisher Subscribed Twice

```java
Mono<ItemDto> item = client.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class);

item.subscribe(a -> processA(a));
item.subscribe(b -> processB(b));
// With WebClient's cold publisher, this usually creates 2 subscriptions
// and thus 2 HTTP requests unless shared or cached.
```

Never call detached `subscribe()` inside production service handlers like this; it merely illustrates multiple subscriptions. Let the framework manage subscription lifecycles and errors. If metrics show **1 logical operation yet 2 HTTP attempts**, check for duplicate subscriptions, retries, redirects, and fan-out.

### 15.2. `flatMap` and Concurrency

```java
Flux.fromIterable(itemIds)
        .flatMap(id -> client.get()
                        .uri("/v1/items/{id}", id)
                        .retrieve()
                        .bodyToMono(ItemDto.class),
                32);
```

`concurrency=32` only bounds **active inner publishers within this pipeline**; it does not limit concurrent HTTP calls from other jobs, retries inside each inner publisher, or process-wide HTTP/2 streams. Add a global bulkhead/rate admission layer when multiple sources share one provider. With a small connection pool, raising `flatMap` from 32 to 1,000 mostly just deepens pending queues.

### 15.3. `Flux.interval` Does Not Enforce Quotas

```java
Flux.interval(Duration.ofMillis(100))
        .flatMap(tick -> callProvider(), 100);
```

If `callProvider()` slows down, attempts overlap, queues swell, and cancellation gets messy. For provider quotas, use a shared rate limiter/dispatcher and bounded concurrency rather than per-replica periodic timers.

### 15.4. Request Body / Response Streaming

`Flux<DataBuffer>` can hold a connection/HTTP stream open for as long as the subscriber consumes data. If the subscriber is slow, the response lifecycle stretches even though the origin started sending early. Monitor:

- Time to response headers.
- Time to consume full body.
- Bytes read per second.
- Bounded buffers/backpressure.
- Cancellation and release/cleanup.

Do not read `response.time` and assume it always measures until **the final byte is business-processed**, as timer boundaries vary between HTTP client metrics and application streaming. Test directly with a slow consumer.

## 16. Enforcing Timeouts and Cancellation Across Every Queue

### 16.1. Timeout Table

| Layer | Example timeout | Common mistake |
| --- | --- | --- |
| Application queue | Max wait for worker | No deadline; jobs hang for hours |
| Rate limiter | Max permit wait | Waiting longer than SLA permits |
| Bulkhead | Max wait for in-flight slot | Holding a thread while waiting |
| HTTP connection pool | Pending acquire timeout | Confusing with TCP connect timeout |
| DNS/TCP/TLS | Phase-specific timeouts | Configuring only `responseTimeout` |
| Response headers | Response timeout | Confusing with full body download |
| Body read | Read-idle / body deadline | Trickle responses hanging indefinitely |
| Retry/backoff | Retry budget, `Retry-After` | Resetting deadline per attempt |
| Business operation | Overall deadline | Timing out after commit → unknown outcome |

### 16.2. End-to-End Deadline Across All Attempts

```text
logical deadline: 5s
application queue: 1.1s
pool acquire:     1.4s
attempt #1:       1.8s
backoff:           0.5s
remaining:         0.2s
```

Never grant attempt #2 a fresh 5-second response timeout as though the full budget remained. When remaining time is too short for a retry, abort/defer and transition the operation appropriately. For POST side effects with unknown outcomes, cancellation does not prove the provider never processed the request.

### 16.3. Observing Pool Acquire Timeouts

On a local pool acquire timeout:

- No HTTP attempt may ever have reached the network.
- Do not classify it as origin HTTP 503/429.
- Return a **local capacity error** or defer the job per SLA.
- Record `pool`, `pending wait`, `inflight`, and task ownership.
- Zero-delay immediate retries pack the pending queue worse, so admission policies must coordinate.

### 16.4. Circuit Breakers and Pool Metrics

When a circuit breaker opens, new outbound admissions drop and HTTP pool pending can fall rapidly. That **does not prove** the provider recovered. In half-open state, probe with bounded calls; never dump a flood of queued requests at once into the pool and provider.

### 16.5. Body Cleanup on Cancellation

For JDK `BodyHandlers.ofInputStream`, Apache response entities, OkHttp `Response`, or WebClient `DataBuffer` streams:

- Enforce explicit ownership of who consumes/closes the body.
- On cancel, dispose/close per library API.
- Never retain references longer than necessary.
- Ensure in-flight semaphore permits release only when the **full HTTP attempt/body lifecycle** ends, not merely when headers arrive.
- Test against servers streaming infinite or slow-drip bodies with caller cancellation.

Unclosed responses cause **pool leaks** even when every exception is caught.

## 17. Measuring Executors with `ThreadPoolExecutor` + Micrometer

### 17.1. Build a Bounded Executor for Accurate Measurement

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor ioWorkers =
        new ThreadPoolExecutor(
                8, 16, 30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(100),
                new ThreadPoolExecutor.AbortPolicy());
```

In this configuration:

- `core=8`, `max=16`.
- Queue capacity=100.
- Once core threads are busy, `ThreadPoolExecutor` enqueues additional tasks **before scaling threads up toward max**. Only when the queue fills does it spin up threads toward max; once full, it rejects. Never assume `max=16` means 16 threads run immediately once >8 tasks arrive.
- `AbortPolicy` throws `RejectedExecutionException` on the caller; it **does not** become HTTP 429.
- Using `CallerRunsPolicy` executes rejected tasks on the caller thread—dangerous when the caller is an event loop or inbound HTTP handler thread, spreading latency backpressure.

### 17.2. Binding Executor Metrics

Micrometer provides `ExecutorServiceMetrics` for supported executor types:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;
import java.util.List;
import java.util.concurrent.ExecutorService;

ExecutorService instrumented =
        ExecutorServiceMetrics.monitor(
                registry, ioWorkers,
                "partner-io-workers",
                List.of());
```

Overloads and meter names of `ExecutorServiceMetrics.monitor` vary across Micrometer versions, and the instrumented wrapper may be a distinct object from the original executor. Submit tasks through `instrumented` or verify counters match—never create the wrapper and then keep submitting directly to the unwrapped executor expecting task durations and rejections to appear.

### 17.3. Binding Custom Snapshot Gauges When Needed

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.ThreadPoolExecutor;

public final class ExecutorGauges {
    public static void bind(
            MeterRegistry registry,
            ThreadPoolExecutor executor,
            String name) {
        Gauge.builder("integration.executor.active",
                executor, e -> e.getActiveCount())
                .tag("executor", name).register(registry);
        Gauge.builder("integration.executor.pool.size",
                executor, e -> e.getPoolSize())
                .tag("executor", name).register(registry);
        Gauge.builder("integration.executor.queue.size",
                executor, e -> e.getQueue().size())
                .tag("executor", name).register(registry);
        Gauge.builder("integration.executor.queue.remaining",
                executor, e -> e.getQueue().remainingCapacity())
                .tag("executor", name).register(registry);
    }
}
```

**Note:** these metrics are unsynchronized snapshots; `queue.remaining` does not act as a hard admission bound across multiple submitters/queues. `ThreadPoolExecutor` must be long-lived with explicit shutdown lifecycle; metric names/tags stay stable rather than re-registering per request.

### 17.4. Measuring Queue Wait via Task Wrapper

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Executor;

public final class TimedSubmission {
    private final Executor executor;
    private final MeterRegistry registry;
    private final Timer waitTimer;

    public TimedSubmission(
            Executor executor, MeterRegistry registry) {
        this.executor = executor;
        this.registry = registry;
        this.waitTimer = Timer.builder(
                        "integration.executor.task.queue.wait")
                .tag("executor", "partner-io-workers")
                .register(registry);
    }

    public void submit(Runnable action) {
        long queuedAt = System.nanoTime();
        executor.execute(() -> {
            long elapsed = System.nanoTime() - queuedAt;
            waitTimer.record(
                    Math.max(0, elapsed),
                    java.util.concurrent.TimeUnit.NANOSECONDS);
            action.run();
        });
    }
}
```

This measures from `execute` until **task execution starts**, excluding task duration; when `execute` rejects immediately, the wrapper never runs so `waitTimer` records nothing—track rejections with a dedicated counter/handler. `System.nanoTime()` works for elapsed timing inside the same JVM. Never instantiate a new `Timer` per task; reuse the pre-registered meter with safe tags.

### 17.5. Measuring Rejections at the Boundary

```java
try {
    timedSubmission.submit(work);
} catch (java.util.concurrent.RejectedExecutionException ex) {
    registry.counter(
            "integration.executor.rejected",
            "executor", "partner-io-workers")
            .increment();
    // Defer/reject locally, do not pretend provider returned 429.
    throw ex;
}
```

A custom `RejectedExecutionHandler` can also count rejections, though avoid incrementing in both the handler and the caller catch block. **Rejected tasks never execute an HTTP attempt**, so never include them in network status counters.

## 18. Measuring Business Queues and Bulkheads

### 18.1. Queues Before the Outbound Client

Suppose a service consumes jobs from Kafka/database and then calls HTTP:

```text
Broker backlog / DB outbox
  -> local bounded queue
  -> worker pool
  -> rate limiter
  -> HTTP bulkhead
  -> connection provider
  -> network
```

Each queue has a distinct owner and semantics. A Kafka consumer might ACK a message before the HTTP call executes; if an in-memory local queue is lost during a process crash, the job vanishes. **Observability does not provide durability**: choose transaction/outbox/offset-commit policies per business guarantees.

### 18.2. Measuring Enqueue → Start

A job carrying metadata:

```java
public record PendingHttpJob(
        String operationAlias,
        String operationId,
        long enqueuedAtNanos,
        Runnable action) {}
```

When the worker begins, compute `System.nanoTime() - enqueuedAtNanos` to record `queue.wait` and throughput. Use `operationId` in redacted traces/audits, **never** as a metric label.

### 18.3. Queue Oldest Age Across Multiple Partitions

For durable queues, age can be derived from persisted UTC timestamps, bearing in mind **clocks can drift across nodes**. Use server-assigned timestamps, account for clock skew and timestamp semantics, and never mix `System.nanoTime()` across JVMs. Oldest-age gauges can appear negative under clock skew—clamp or flag the anomaly rather than quietly treating the job as brand new.

### 18.4. Bounded Admission

```text
Max pending jobs            = 500
Max outbound HTTP attempts  = 32
Max rate                    = provider quota
Queue wait deadline         = 2s for interactive
Durable async job SLA       = 1h
```

Numbers are illustrative. For interactive callers, if expected queue wait exceeds SLA, return a local overloaded/deferred error rather than accepting doomed work. For durable jobs, keep backlog persisted in durable storage instead of pulling everything into RAM.

### 18.5. Priority and Fairness Across Queues

If a full-sync crawler dumps 10,000 GETs into the same queue as payment status lookups, critical operations starve. Partition traffic classes, reserve capacity, and allocate rate budgets within provider quotas. **Low total queue depth** can hide starvation in a specific priority class; track metrics per bounded class.

### 18.6. Bulkhead Metrics Differ from Pool Metrics

`bulkhead.inflight=20` with `http.pool.active=4` can be completely valid when callers share multiplexed HTTP/2 streams or permits are acquired **before** pool acquisition; it can also reveal **permits held while waiting on connections**. Measure permit wait vs. hold time and check acquire ordering. Never hold a bulkhead permit across a multi-minute `Retry-After` sleep; release after the attempt and reschedule the retry as fresh work.

## 19. Diagnostic Matrix: Reading Multiple Metrics Together

A single signal rarely proves root cause. Align the same time range, provider/pool/client, and compare traffic/attempt rates.

| Signal combination | Top hypothesis | How to verify |
| --- | --- | --- |
| HTTP pool active=max, idle=0, pending↑, origin p99↑ | Slow upstream holding connections | Compare server traces/TTFB, timeouts, HTTP stream lifetimes |
| HTTP pool active=max, pending↑, origin p99 normal | Connection leak or app holding response bodies | Count opened/closed responses; streaming consumers; stacks/JFR |
| HTTP pool total low, pending↑, connect errors↑ | Cannot open connections; DNS/proxy/TLS failing | Connect/SSL errors, network trace, proxy metrics |
| Pool pending↑ while app queue=0 | Congestion inside HTTP transport | Inspect leased/pending/acquire timeouts |
| Executor active=max, queued↑, HTTP pool mostly idle | Executor CPU/blocking saturation | Thread dumps, task queue wait, CPU/flame graphs |
| Executor queue low, HTTP pool active low, latency high | Server/network/decode/downstream | Split TTFB/body/DB timings |
| Event-loop pending↑, lag↑, CPU high | Blocking/heavy callbacks or CPU throttling | Thread dumps/JFR, GC, container CPU throttling |
| Event-loop pending↑, latency↑, CPU low | Loop blocked in I/O/park or paused | Thread dumps, block detection, scheduler metrics |
| Hikari pending↑, HTTP active low | DB bottleneck alongside/after HTTP | DB locks/connection hold, transaction spans |
| HTTP/2 1 connection, many active requests | Normal multiplexing | Stream concurrency, negotiated protocol |
| OkHttp Dispatcher queued↑, many idle connections | Async `maxRequests`/`perHost` cap | Dispatcher counters/config; host partitioning |
| Local rejects↑, provider 429=0 | Tight admission policy or traffic exceeds local budget | Bulkhead/queue/executor counters |
| Provider 429↑ after retry config change | Retry amplification / quota breach | Attempts/logical operation, quota meters |
| Pool connections churn↑, TLS time↑ | Keep-alive not reused or server/proxy closing | Connection create/close reasons, DNS/TLS |
| Active connections stay elevated after caller cancel | Body/stream unclosed or cancel not propagated | Resource lifecycle tests and `connectionReleased` events |
| Queue oldest age↑ while depth moderate | Stuck/starved work items | Task ownership/priority, durable leases |
| p99 spikes during GC pauses, pools normal | JVM GC/memory pressure | GC logs/JFR, heap/direct memory |
| CPU low, HTTP pending & pool max saturated | I/O wait/rate/admission, not CPU scarcity | Compare pool wait, TTFB, network |
| Requests/s doubles, operations/s flat | Retries/duplicate subscriptions/redirects | Attempt vs. logical operation counters |

### 19.1. Read Timelines Rather Than Isolated Snapshots

15-minute example:

```text
10:00 traffic stable, HTTP pool active=10/32, pending=0
10:03 provider p99 jumps 80ms -> 4s
10:04 active reaches 32, pending=100
10:05 pending acquire timeouts begin
10:06 application retries raise attempts/operation 1.0 -> 2.3
10:07 JVM queue grows, caller p99 > 10s
```

This sequence shows provider latency spiked **first**, causing pool saturation, retry amplification, and app queue buildup downstream. Looking only at 10:07 might tempt a team to add threads and make things worse.

### 19.2. Reverse Causality: Pool Pending Can Be Either Cause or Effect

- Low pool max: requests queue for acquire while origin is healthy.
- Slow origin: active leases stay held longer, pushing pool pending up.
- Blocked event loop: response callbacks/closes stall, preventing leases from returning and pushing pool pending up.
- Caller overload: sudden surge of calls pushes pending up even with a healthy upstream.

Never write an automated rule “pending>0 → raise `maxConnections`” without checking at least these four possibilities.

### 19.3. When Detailed Metrics Are Unavailable

If the transport does not expose exact pending-acquire timing:

1. Measure app submit → HTTP attempt start at the boundary.
2. Enable controlled transport diagnostics/tracing.
3. Measure server-side latency/TTFB on a local mock origin.
4. Use OS/JFR/HTTP client events to spot connection waits.
5. Label conclusions as “suspected pool wait” when exact timestamps are absent.

**Never build a fake gauge from waiting futures and label it leased connections.** Metric names and units must reflect what is actually measurable.

## 20. What Questions Should a Multi-Layer Dashboard Answer?

### 20.1. “HTTP Outbound Health” Dashboard

```text
ROW A: End-to-end
  operations/s, operation p50/p95/p99, success/error/cancel

ROW B: HTTP attempts
  attempts/s, attempts/operation, 2xx/4xx/429/5xx,
  DNS/connect/TLS/response timeout, bytes/attempt

ROW C: Connection pools (per named client/provider)
  active/max, idle, total, pending, acquire p95/p99,
  acquire timeout/rejected, created/closed, HTTP protocol

ROW D: Compute / event loop
  executor active/max, task queue depth, task wait p99,
  rejections, CPU throttling, event-loop pending/lag

ROW E: Application queues
  depth, oldest age, queue wait p95/p99, deferred,
  bulkhead inflight, local rate rejects

ROW F: External dependencies
  provider observed TTFB/latency (if available),
  upstream 429/503, provider quota remaining/reset,
  DB Hikari pending/DB transaction duration
```

### 20.2. Keep Resource Names Stable

Panels sliced by `client=inventory-read`, `pool=inventory-http`, and `service=orders-api` are vastly more usable than panels flooded with thousands of URLs or tenant IDs. Define `client alias` in config and reuse it across meters and logs. Across multiple replicas, let infrastructure exporters attach instance/pod labels—never embed dynamic pod IDs into the client alias.

### 20.3. Baselines and SLOs

No universal rule like “HTTP pool active>80% is always dangerous” fits every workload. Example:

```text
SLO: 99% order inventory checks complete <= 800ms
Pool max per replica: 32
Alert symptom:
  pool acquire p95 > 100ms sustained
  AND pending>0 sustained
  AND order p99 > 800ms
```

This is purely an **illustrative alert design assumption**. For a provider whose normal p99 is 5 seconds, thresholds and deadlines differ. Focus on **user impact + resource saturation** instead of paging whenever `pending=1` in one scrape.

### 20.4. Multi-Signal Alerts with Clear Actions

| Suggested alert | What to investigate |
| --- | --- |
| Pool pending + acquire p99↑ + SLO breach | Pool/stream saturation, leaks, upstream slowness |
| Executor queue oldest age↑ + active=max | Long tasks, blocking, undersized worker pool |
| Event-loop lag p99↑ + CPU throttle↑ | Blocking callbacks or container CPU limits |
| Rejection rate↑ + queue at cap | Admission overflow, missing backpressure |
| Attempts/operation↑ + provider 429↑ | Retry storm / quota breach |
| Connections created/s↑ + idle≈0 + TLS p99↑ | Low reuse, server closes/proxy config |
| Hikari pending↑ alongside outbound p99↑ | DB transaction held across network wait |
| Cancelled↑ + active connections unreleased | Lifecycle leak / stream cleanup |

Every alert needs a **runbook**, dashboard link, pool/client owner, and safe mitigation steps; avoid overpaging on gauge jitter.

## 21. HTTP/2 Data and Stream-Level Telemetry

### 21.1. Distinguishing Sockets, Connection Leases, Requests, and Streams

```text
HTTP/2 TCP connection C1
  |- Stream 1: GET /catalog    active 2s
  |- Stream 3: GET /inventory  active 0.1s
  |- Stream 5: POST /reserve   active 0.2s

Observed socket connections  = 1
Observed active HTTP attempts = 3
```

A dashboard showing `active connections = 1` can falsely look “nearly idle”. Meanwhile, server-advertised stream concurrency, flow-control windows, or connection throughput may be near saturation. Client libraries may or may not expose per-stream metrics; inspect actual instrumentation.

### 21.2. Early `HEADERS`, Slow `BODY`

An HTTP/2 response can return headers in 50 ms while streaming the body for 30 seconds. With streaming:

- Time-to-headers latency is low.
- Full-body completion latency is high.
- The stream holds concurrency resources long.
- Downstream backpressure can pause reading from the socket.
- Unconsumed bodies can block releasing permits/leases.

Never inspect only `response header time` and declare the endpoint fast; observe **stream completion** and business consumer progress.

### 21.3. HTTP/2 Stream Resets and Cancellations

An `RST_STREAM` or cancellation frees one stream while keeping the underlying HTTP/2 connection open for other streams. Seeing socket counts stay constant after a cancel is **normal** when the keep-alive connection stays reusable; verify in-flight stream/body ownership drops rather than demanding socket counts drop to zero after every call.

### 21.4. HTTP/2 Max Streams vs. Max Connections

Servers advertise max concurrent streams. If a client sets `maxConnections=2` while each connection multiplexes many streams, total concurrent HTTP requests can far exceed 2; conversely, flow control and server stream caps can throttle throughput before sockets fill. Application-side bulkheads **counted per HTTP attempt** are usually the clearest way to enforce provider concurrency quotas rather than TCP socket counts.

## 22. Connection Churn, DNS, and TLS: When Pools Fail to Reuse

### 22.1. Symptoms

```text
HTTP attempts/minute       = 1800
New TCP connects/minute    = 1600
TLS handshakes/minute      = 1500
Pool idle                  = near 0
Origin p95                 = normal
Client p95                 = elevated
```

Causes include creating a new client instance per request, disabled keep-alive, overly short connection TTL, server/proxy closes, mismatched routes/proxies, DNS/cert mismatches, or connection errors. Do not just “raise pool max” — if every request constructs a new client, reuse never gets a chance.

### 22.2. Reused Connections Do Not Always Emit Connect Events

In OkHttp `EventListener` or Netty transport timers, requests on reused connections skip DNS/connect/TLS events. Thus `connect.time` measures **only the subset of requests opening new connections**, not all HTTP attempts; never assume “missing connect metrics means broken instrumentation”.

### 22.3. DNS Caching and Proxies

An HTTP client talking through a proxy may measure TCP connect to the proxy while origin DNS happens inside the proxy. In Kubernetes, DNS failures can stem from the app resolver, CoreDNS, or the egress gateway. Separate hostname/proxy/cert failures using **safe aliases** and network telemetry without logging sensitive raw target URLs.

### 22.4. Opening Too Many Connections Is Also Dangerous

When configured pool `max` is too high:

- OS file descriptors/sockets climb.
- TLS memory, CPU, and handshakes spike.
- Providers see excessive concurrent connections.
- NAT/SNAT/ephemeral port exhaustion can hit egress.
- Proxy connection limits or load balancers may reject connections.

Monitor `connections.created/sec`, OS `ESTABLISHED`/`TIME_WAIT` counts with privacy-safe mappings, container FD usage, and provider concurrency. Pair pool increases with load testing and alignment against network/provider limits.

## 23. Response Body Leaks, Streaming, and Pool Starvation

### 23.1. Typical Leak Pattern

```java
// OkHttp anti-pattern: response is never closed.
Response response = client.newCall(request).execute();
if (response.code() != 200) {
    return null; // Response body/resource leaked.
}
return response.body().string();
```

On some code paths, `ResponseBody.string()` may consume/close the source, yet never treat one path's side effect as a cleanup guarantee across **errors, early returns, streaming branches, and cancelled requests**. Always use `try (Response response = ...)`.

### 23.2. JDK `BodyHandlers.ofInputStream`

```java
HttpResponse<java.io.InputStream> response =
        client.send(request,
                HttpResponse.BodyHandlers.ofInputStream());
try (var input = response.body()) {
    // Process in bounded chunks; close even on parse failure.
}
```

When the handler returns `InputStream`, receiving `HttpResponse` **does not prove the body was read**. Forgetting to close `InputStream` can tie up connection/resource lifecycles and hurt reuse.

### 23.3. Apache HttpClient 5 Response Ownership

With classic APIs, close `CloseableHttpResponse` / consume entities per contract; with response handlers, ensure the handler enforces byte caps and does not leak before cleanup. If a streaming entity leaves the service boundary, define `close()` ownership clearly and monitor lifetime.

### 23.4. `WebClient` `DataBuffer`s

When handling raw `DataBuffer`s, follow Spring codecs and Netty pooled buffer release rules strictly. Never hold references into async consumers lacking cleanup lifecycles. Normal `bodyToMono(MyDto.class)` delegates decoding/release to framework codecs; custom `exchange`/raw buffering requires explicit release and cancel handling.

### 23.5. Diagnosing Leaks with a 1-Connection Test

Fixture:

```text
HTTP pool max = 1 connection (HTTP/1.1)
Request A -> gets connection, response stream left unclosed
Request B -> waits pending acquire
After A body closed -> B proceeds
```

If `B` hits acquire timeout despite the server returning headers fast, audit `A`'s lifecycle. Do not apply this test verbatim to HTTP/2 multiplexing; one socket carries multiple streams, so pin the protocol/pool semantics in the test.

### 23.6. Signals That Do Not Prove a Leak

`active=max, pending>0` is only a **symptom**; it can reflect a slow origin or legitimate streaming. To prove a leak:

- Capture call stacks / redacted internal outstanding request IDs.
- Compare `connectionAcquired` vs. `connectionReleased` or stream completion events.
- Count responses that finished while permits/stream ownership remained held.
- Test close/cancel fixes and compare throughput before/after.

Never force-close/evict connections carrying unread data solely to bring the active gauge down, if doing so breaks business logic or corrupts stream data.

## 24. Backpressure and Controlling Memory as Queues Grow

### 24.1. Unbounded Queues Carry Real Cost

A `RequestTask` holding body bytes, JSON DTOs, headers, and tracing context can consume kilobytes to megabytes. 20,000 queued tasks raise heap pressure and GC pauses, stalling event loops in a vicious feedback cycle:

```text
Traffic spike -> queue expands -> heap↑ / GC↑
  -> workers/loops slower -> service time↑
  -> queue expands further -> OOM / timeout storm
```

### 24.2. Backpressure Requires End-to-End Cooperation

A bounded queue only works if producers **actually respect** reject/defer signals. Catching `RejectedExecutionException` and retrying in a tight loop burns CPU and keeps overloading the queue. In Reactor, `onBackpressureBuffer` with no bound is unbounded; set explicit capacity/overflow policies and never let drops turn into silent data loss.

### 24.3. Reading Pagination

```text
HTTP page fetch -> decode -> validate -> persist
      |                    |
      v                    v
  Provider quota       DB sink capacity
```

If persistence lags, throttle concurrent page fetches or wait for commit/checkpoint before advancing the cursor. Never fire unlimited requests simply because the HTTP transport holds 32 connections. If a page arrives yet fails to persist, preserve checkpoint state accurately; rejections/drops must never mark “sync completed”.

### 24.4. Bounded Retries

A timed-out HTTP attempt may be requeued. If every failure spawns 3 retries and retries jump to the head of the queue, new business requests suffer massive queue age. Track:

```text
attempts / logical operation
retries queued / initial requests queued
retry wait duration and jitter
backoff window
provider 429/503
queue oldest age by priority class
```

Enforce retry budgets and fairness so one provider outage does not starve all worker capacity.

### 24.5. Drop Policies Must Follow Business Semantics

- Noncritical telemetry: sampled records may drop per policy.
- Paginated financial data: never silently drop pages.
- Order/payment reservations: must defer durably or fail explicitly, never fire-and-forget.
- Interactive GETs: may fail fast with retry guidance when SLO cannot be met.

Never pick `onBackpressureDrop()`/`onBackpressureLatest()` just to keep metrics tidy when business rules require every item to be processed.

## 25. Testing `ThreadPoolExecutor` Saturation Without a Network

### 25.1. JUnit: When the Queue Is Full, the Next Task Is Rejected

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ExecutorSaturationTest {
    @Test
    void rejectsThirdTaskWithOneWorkerAndOneQueueSlot()
            throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(1),
                new ThreadPoolExecutor.AbortPolicy());
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });
            assertTrue(started.await(1, TimeUnit.SECONDS));

            executor.execute(() -> {
                // This task cannot start while first worker is blocked.
            });

            assertEquals(1, executor.getActiveCount());
            assertEquals(1, executor.getQueue().size());
            assertThrows(RejectedExecutionException.class,
                    () -> executor.execute(() -> {}));
        } finally {
            release.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(
                    3, TimeUnit.SECONDS));
        }
    }
}
```

This test avoids arbitrary `sleep` calls, using latches to hold the first worker and a 1-slot queue. It proves local executor rejection while generating **zero HTTP requests or provider 429s**. Snapshot `getActiveCount` can reflect scheduling races if the first worker is unexpectedly interrupted/completed; latches and `finally` minimize flakiness, yet CI should still allow sensible timeouts.

### 25.2. Meter Assertions to Add

When the executor is bound to Micrometer:

```text
executor.active ~= 1
executor.queue.size = 1
executor.rejected_total increments by 1
provider_http_429_total unchanged
http_attempts_total unchanged for rejected third task
```

Do not assert only `queue.size` and forget rejected tasks; gauges at scrape time miss transient spikes, whereas counters catch brief saturation.

### 25.3. Testing Queue Wait via Fake Clock or Latches

When measuring `enqueue → taskStart`:

1. Submit task A and hold it on a latch.
2. Submit task B, recording a monotonic timestamp.
3. Verify B does not start before A is released.
4. Release A; B starts and the timer records queue wait > 0.
5. Submit task C to trigger rejection; rejection counter increments without recording a fake successful queue wait sample.

For nanosecond-exact timing assertions, inject a clock/ticker if supported rather than asserting rigid millisecond thresholds on CI.

## 26. Testing HTTP Connection Pool Starvation with a Slow Server

### 26.1. Testing HTTP/1.1 with Max Pool = 1

Fixture:

```text
HTTP client: Apache HC5 classic OR Reactor Netty
Protocol:    HTTP/1.1, no multiplexing in this test
Pool max:    1
Pending cap: 1 (if transport supports)
Server:      loopback mock HTTP server

Request A:
  server receives headers, deliberately delays response 1s
  client holds the only connection

Request B:
  starts while A still pending
  cannot acquire a new connection

Expected metrics while blocked:
  leased/active ~= 1
  pending ~= 1
  pending wait duration grows
  if acquire timeout < server delay: B fails locally
  origin receives only A until permit becomes available
```

**Verify actual config:** in Apache HC5, cap both total and per-route limits. In Reactor Netty, set `maxConnections`/`pendingAcquireTimeout`. With HTTP/2 enabled, one connection still multiplexes multiple streams; force HTTP/1.1 or disable multiplexing on the test server so the test validates pool contention as intended.

### 26.2. Repeat with a Very Fast Server

If A takes 10 ms, a `max=1` pool can still serve bounded throughput with negligible pending waits; claiming “pool=1 is always slow” is false. Capacity depends on arrival rate, RTT latency, connection reuse, HTTP protocol, and workload. Test across multiple latency distributions: 10 ms, 100 ms, 2 seconds, and heavy-tailed responses.

### 26.3. Testing Phase Timeouts

Run three isolated fixtures:

| Fixture | Expected failure | Reason |
| --- | --- | --- |
| Pool full, origin not yet reached | Acquire timeout | Local capacity |
| Pool available, TCP SYN never completes | Connect timeout | Network/connect |
| TCP/TLS succeed, server sends no response | Response timeout | Origin/proxy/read phase |

**Never** use a regular mock HTTP server to simulate TCP SYN timeout, because an accepting HTTP server that sleeps before headers tests **response delay**, not network connect timeout. For connect timeouts, use an appropriate network fixture or test proxy/firewall in an isolated environment.

### 26.4. Measuring Full Response Body Lifecycle

Mock server sends headers early, then drips a 1 MiB body slowly chunk by chunk; client uses a streaming handler:

```text
time_to_headers       = 50ms
body_transfer_time    = 5s
HTTP stream lifetime  = ~5s
consumer slow reading = extra delay
```

Inspect connection/stream availability while the consumer has not finished. If instrumentation stops at headers, never treat that timer as full-body latency. On mid-stream cancellation, test that release/disposal completes before the next request runs.

### 26.5. Testing Response Leaks with Negative and Positive Variants

- **Negative:** intentionally skip closing the body stream (strictly inside an isolated test) and verify pending waits and acquire timeouts accumulate over repeated calls.
- **Positive:** wrap with `try-with-resources`/cancellation cleanup and verify pending returns to 0 and subsequent calls succeed.
- For HTTP/2, measure in-flight stream and resource lifetimes rather than TCP sockets alone.

Never let negative tests leak connections into later tests: shut down clients, providers, and servers in `finally`, isolating fixtures per test.

## 27. Reactor Netty Fault Injection and Event-Loop Test Strategy

### 27.1. Do Not Use `VirtualTime` to Fake Whole Network Latency

`StepVerifier.withVirtualTime` works great for Reactor `delay`, backoff, and scheduler-driven timers, yet does not virtualize TCP, DNS, or HTTP server delays. Combine:

- **VirtualTime tests** for schedulers, backoffs, and queue states built with testable time.
- **MockWebServer/WireMock/embedded Reactor Netty servers** for wire latency, body streaming, 429/503, and resets/cancellations.
- **Live JVM profiling/JFR** to separate event-loop blocking from CPU throttling.
- **Integration DB tests** when HTTP response processing touches JDBC/Hikari pools.

### 27.2. Controlled Event-Loop Blocking Experiment

In an isolated test:

```text
Input: 100 concurrent WebClient GETs to mock fast server
Variant 1: each response map only small pure function
Variant 2: each response map Thread.sleep(100ms)
Observe:
  event-loop pending/lag
  per-request latency p95/p99
  throughput
  thread stacks and BlockHound (if supported)
```

**Never inject blocking in production**; it stalls all connections sharing that loop. With event-loop blocking, one 100 ms callback impacts many multiplexed requests. Add Variant 3 offloading to a bounded scheduler and compare: event-loop lag drops while executor queue grows if worker capacity is insufficient.

### 27.3. Testing with Reactor `ConnectionProvider` Metrics

Suggested test harness:

```text
ConnectionProvider.builder("test-provider")
    .maxConnections(1)
    .pendingAcquireMaxCount(1)
    .pendingAcquireTimeout(150ms)
    .metrics(true)

HttpClient:
    protocol HTTP/1.1
    connect to local delayed server

Request 1:
    subscribe; server blocks response
Request 2:
    subscribe while request 1 holds connection

Assertions:
    pending sample > 0 at least once
    second request fails acquire before response deadline
    no HTTP response/status for second request
    after release/cancel, pending -> 0 eventually
```

The test should use proper synchronization/latches to confirm request 1 reached the server and holds the connection. A gauge can be momentary; sample/poll until an eventual condition within a bounded timeout. Micrometer global registries can leak across test cases if attached indiscriminately; register and remove test registries during fixture teardown and dispose `ConnectionProvider`/`HttpClient`/servers cleanly.

### 27.4. Testing Resource Cleanup After `takeUntil`/Cancel

When a `WebClient` response returns a long `Flux<DataBuffer>`:

1. Subscribe and read a few chunks.
2. Cancel/dispose the subscription.
3. Wait for connection/stream release per transport semantics.
4. Confirm subsequent requests succeed.
5. Verify zero in-flight permits, app queue tasks, or `DataBuffer` references remain held.

If the connection stays in the pool as an **idle keep-alive**, that is healthy; never assert every socket closes on cancel.

### 27.5. Testing Event-Loop CPU Throttling

Inside a container test under low CPU quota with identical traffic:

- Measure event-loop lag, JVM process CPU, and container throttling.
- Measure response p99 latency and pending queues.
- Compare against the same workload with sufficient CPU budget.

Never run razor-thin timing assertions on noisy shared CI hosts to judge regressions; use ranges, load profiles, and dedicated benchmark environments when needed.

## 28. Testing HTTP Attempts and Retry Amplification

### 28.1. Mock Provider Returning 503 Then 200

```text
Logical operation: inventory.read(item=42)

Attempt 1: HTTP 503
Backoff:   200ms + jitter
Attempt 2: HTTP 200

Expected:
  logical_operations_total = 1
  http_attempts_total = 2
  http_retry_attempts_total = 1
  provider_503_total = 1
  logical_success_total = 1
```

A `Timer` wrapping the whole logical operation records one sample; a timer wrapping connector attempts records two samples. Never compare both timers as the same sample population. Check retries across application, HTTP library, and proxies; mock-server request counts expose hidden attempts.

### 28.2. Mock Provider Returning 429 `Retry-After`

```text
Attempt 1: HTTP 429, Retry-After: 30
Caller deadline remaining: 3s

Expected:
  - mark/defer operation according to policy
  - no retry within 3s
  - release HTTP connection/bulkhead
  - do not keep 30s timer in DB transaction
  - local queue wait/THROTTLED outcome tracked separately
```

This test validates both resource ownership and retry semantics. Never treat `Retry-After` as a pool acquire timeout, and never fire thousands of pending jobs simultaneously the instant cooldown expires.

### 28.3. Local Rejections Emitting Zero HTTP Attempts

With bulkhead `max=1`, `queue=0`:

1. Request A enters the gate and holds the permit.
2. Request B is rejected locally.
3. Mock server sees only request A.
4. `local_bulkhead_rejected_total` increments by 1; `provider_http_429_total` stays 0.
5. B does not auto-retry endlessly; caller/job receives the capacity signal.

### 28.4. Correlating HTTP/2 Streams

With a multiplexing HTTP/2 test server:

```text
client TCP connections observed = 1
in-flight request spans         = 20
server concurrent streams        = 20 (if supported by settings)
```

Never write tests asserting `activeConnections == httpAttemptsInFlight`. If the transport does not expose stream counts, track an in-flight attempt gauge at the app/bulkhead alongside negotiated response protocol version—remembering socket counts do not equal attempt concurrency.

## 29. Event-Loop Callbacks Must Not Be Blocked by Logging and Metrics

### 29.1. Structured Logging Can Still Block

```java
// Never perform heavy debug serialization / synchronized I/O inside an I/O callback.
logger.info("HTTP response {}", veryLargeResponseBody);
```

Serializing large response bodies, hashing giant payloads, or using synchronous log appenders can stall event-loop threads, add latency, and leak data. Logging pipelines are themselves queues with memory/overflow behavior; monitor dropped logs where possible instead of assuming logging is free.

### 29.2. Metric Recording Must Stay Cheap

Simple getters/gauges are cheap; custom collectors scanning millions of pending tasks, querying DBs, or capturing thread dumps per scrape can cause slowdowns themselves. Never put network/blocking I/O inside a `MeterRegistry` gauge callback. For expensive measurements (like oldest durable queue age), run a cadence-limited background sampler and publish a cached snapshot.

### 29.3. Trace Propagation Across Executors

When handing off HTTP callbacks to custom executors, tracing/span contexts may not propagate automatically. Use framework observation/context propagation and verify links across inbound operation, HTTP attempt, and async processing. Never mistake a missing child span for a skipped task; it is often a context-propagation gap.

### 29.4. Sampling and Tail-Based Tracing

Requests slowed by queues can be missed under low head sampling; tail sampling helps capture slow/error traces if infrastructure supports it. Still, metric histograms remain the primary source for full-population SLOs. Never stuff raw queries/bodies into span attributes for “convenient debugging”.

### 29.5. Monitor Instrumentation's Own Overhead

When enabling network phase metrics or high-resolution histograms:

- Compare CPU/heap and throughput before and after.
- Measure Prometheus cardinality/series count.
- Inspect exporter queue/backpressure and retries.
- Never leave full-traffic debug wire logs on long-term in production.
- Disable or cap high-cardinality attributes via conventions or filters.

Good observability must **never break the system it observes**.

## 30. Twenty-Five Anti-Patterns in HTTP Client Observability

### 30.1. Watching Only HTTP 200/500 Without Pool Wait

**Wrong:** HTTP status looks good so the client is healthy.  
**Fix:** monitor pending acquire, acquire timeouts, queue wait, and connection/stream lifetimes. A request can wait seconds before sending any HTTP bytes.

### 30.2. Raising `maxConnections` Immediately When `pending` Appears

**Wrong:** `pending > 0` means the pool is too small.  
**Fix:** inspect origin latency, leaked responses, HTTP/2 streams, executor lag, and request concurrency; enlarging the pool can push overload onto the provider.

### 30.3. Equating Active Connections with In-Flight HTTP Requests

**Wrong:** “Only 2 connections, so only 2 requests are running.”  
**Fix:** HTTP/2 multiplexes streams; measure request-level in-flight counts and protocol version separately.

### 30.4. Creating a New Pool Per Request

```java
// Anti-pattern: creating client/pool each call.
return HttpClient.newBuilder().build().send(request, handler);
```

**Fix:** use shared, named, lifecycle-managed clients/pools; watch connection reuse and TLS churn. Recreating JDK clients per call defeats reuse; never guess exact internal socket behavior per implementation.

### 30.5. Watching Only Executor Threads Without Task Queue

**Wrong:** `active=16/max=16` gives the whole picture.  
**Fix:** track queued count, oldest age/task wait, throughput, and rejections; saturated threads can grow multi-minute queues.

### 30.6. Treating `newFixedThreadPool` as a Bounded Queue

**Wrong:** 16 threads means at most 16 tasks in the system.  
**Fix:** fixed pools often hold huge unbounded queues. Use a bounded `ThreadPoolExecutor` with explicit admission/rejection/deferral policies.

### 30.7. Offloading Blocking Work to `boundedElastic` and Calling It Done

**Wrong:** “It doesn't block the event loop, so no bottleneck remains.”  
**Fix:** `boundedElastic` enforces thread/queue caps; monitor its queue wait, DB pools, and CPU. Prefer reducing blocking and bounding concurrency.

### 30.8. Calling JPA/JDBC Inside `WebClient` `map`

**Wrong:** reactive HTTP clients guarantee all callbacks are nonblocking.  
**Fix:** never block the event loop; offload intentionally or adopt reactive DB drivers, and never stretch DB transactions across HTTP waits.

### 30.9. Calling `Thread.sleep` on the Event Loop

**Wrong:** a 200 ms sleep affects only one request.  
**Fix:** event loops multiplex many sockets; use nonblocking delays or worker scheduling, and monitor lag and pending tasks.

### 30.10. Measuring Event-Loop Pending via `executor.queue.size`

**Wrong:** Netty event loops are ordinary `ThreadPoolExecutor`s.  
**Fix:** use Reactor Netty/Netty metrics or safe event-loop lag probes; keep queue types separate.

### 30.11. Calling `metrics(true)` and Assuming Every Meter Exists

**Wrong:** every Reactor Netty version emits every meter name along every path.  
**Fix:** verify against the live registry/exporter in your exact version; some meters appear only after specific events, dependencies, or recorder configurations.

### 30.12. Using Raw URLs as Metric Tags

**Wrong:** `uri="/orders/123?apiKey=..."`.  
**Fix:** route templates and provider aliases; prevent series explosion and PII/secret leaks.

### 30.13. Counting Local Executor Rejections as Provider HTTP 429

**Wrong:** pre-send rejections logged as origin `status=429`.  
**Fix:** separate `LOCAL_EXECUTOR_REJECTED`/`LOCAL_BULKHEAD_REJECTED` from `PROVIDER_HTTP_429` under distinct metrics.

### 30.14. Timing Task Wait Starting Only at the HTTP Exchange

**Wrong:** judging end-to-end latency solely from `http.client.requests` even when jobs queued for 10 seconds.  
**Fix:** measure from ingress/enqueue separately from transport attempts; never blame queue wait on upstream response time.

### 30.15. Not Closing Response Bodies

**Wrong:** checking status and returning early, leaving response streams unowned.  
**Fix:** `try-with-resources`, reactive release/dispose/cancel, and pool-starvation tests.

### 30.16. Releasing Bulkhead Permits as Soon as Headers Arrive

**Wrong:** on streaming responses, releasing permits while the body is still reading.  
**Fix:** bind permit lifetime to **the entire attempt/body ownership**. Test slow bodies and cancellations.

### 30.17. Treating OkHttp `maxRequestsPerHost` as a Sync-Call Limit

**Wrong:** Dispatcher async caps automatically throttle all `execute()` calls.  
**Fix:** check Dispatcher semantics per version; enforce an application bulkhead for global sync+async limits.

### 30.18. Sleeping Through `Retry-After` While Holding Connections

**Wrong:** keeping responses, bulkheads, or JDBC transactions open during `Thread.sleep(30000)`.  
**Fix:** close/release resources, schedule retries durably after cooldown, and re-enter admission gates.

### 30.19. Mistaking Pool Acquire Timeouts for Network Connect Timeouts

**Wrong:** failing to get a pool lease yet alerting “cannot establish TCP to host”.  
**Fix:** separate acquire phase and connect phase via underlying exceptions and metrics.

### 30.20. Assuming HTTP Response Timers Always Measure Full Bodies

**Wrong:** `time_to_headers=50ms` proves a 5 GiB download finished in 50 ms.  
**Fix:** measure full-body consumption, streaming lifecycles, and byte throughput.

### 30.21. Counting Every Retry as a Brand-New Logical Request

**Wrong:** syncing one item retried 3 times shows 3 business requests on dashboards.  
**Fix:** logical operations and HTTP attempts are separate populations; track attempts/operation.

### 30.22. Raising Queue Caps to Eliminate Rejections

**Wrong:** infinite queues make `rejections=0`, looking “healthy”.  
**Fix:** measure oldest age and deadline breaches; oversized queues turn rejections into latency spikes and OOMs.

### 30.23. Reading One Gauge Tick and Claiming Zero Spikes

**Wrong:** `pending=0` at scrape time proves zero waits in the past minute.  
**Fix:** add acquisition wait histograms, timeout/rejection counters, and high-frequency sampling windows where appropriate.

### 30.24. Enabling Full-Payload Wire Logging in Production

**Wrong:** dumping `Authorization`, query tokens, cookies, and bodies to “debug the pool”.  
**Fix:** structured metrics/spans/traces with safe tags; reserve targeted debug for redacted, TTL-capped, access-controlled sessions.

### 30.25. Ignoring Instrumentation's Own Footprint

**Wrong:** unbounded histograms/tags overload exporters and spike GC/CPU while assuming observability is free.  
**Fix:** monitor series count, registry/exporter memory, dropped telemetry, and sampling/bucketing overhead.

## 31. Case-Based Exercises and Guided Answers

### A — Pool `max=20`, `active=20`, `pending=100`, Fast Provider

Provider reports 60 ms processing p99, yet client p99 is 4 seconds.

**Answer:** Suspect pool acquire wait, response lifecycle leaks, or client-side backlogs. Inspect acquire p99, body closing, and event-loop lag rather than blaming the provider directly.

### B — `WebClient` Uses HTTP/2, `active connections=2`, `concurrent requests=100`

The team thinks the meter is broken because `active` should be 100.

**Answer:** HTTP/2 multiplexes streams. Connections reflect transport sockets/leases, whereas requests reflect streams/attempts; measure protocol and in-flight attempts separately without expecting equality.

### C — Executor `active=8/8`, `queued=500`, HTTP Pool `idle=30`

Origin is healthy yet the service delays 10 seconds.

**Answer:** Bottleneck sits in the executor/CPU/blocking tasks before reaching the HTTP pool. Inspect task queue wait, thread dumps/CPU, and rejections; do not enlarge the HTTP connection pool.

### D — Event-Loop Pending and p99 Rise Together

Traces show `map` calling a JPA repository.

**Answer:** Blocking DB work on the event loop. Offload JPA onto a bounded worker scheduler or redesign data access, cap concurrency, and monitor the DB pool; test with BlockHound/JFR if compatible.

### E — OkHttp `queuedCallsCount` = 0 Yet Requests Are Slow

The application mainly uses synchronous `execute()`.

**Answer:** OkHttp Dispatcher's queued count focuses on async calls, missing synchronous waits elsewhere. Monitor executor/app queues and `EventListener`/network events rather than assuming zero queueing.

### F — JDK `HttpClient` Lacks `getPoolStats()`

A team wants to reflect into private classes to read leased counts.

**Answer:** JDK `HttpClient` exposes no HC5-equivalent public pool stats API. Use supported instrumentation, executor/attempt metrics, JFR/network/proxy telemetry, or switch transports if pool metrics are mandatory; avoid brittle private reflection.

### G — Raising `maxConnections` from 32 to 256 Spikes 429s

Client pool pending dropped, yet provider quota errors surged.

**Answer:** Pools are not rate limiters; higher outbound concurrency pushed load past quota. Apply shared rate admission, bulkheads, and retry budgets, and revert to provider-safe sizing.

### H — Abandoned Response Stream

A service fetches large files with `BodyHandlers.ofInputStream()`, parses headers, and neither reads nor closes the stream.

**Answer:** The stream holds the resource; close streams per lifecycle, measure body completion/cancellation, and test with `pool max=1`. Never treat headers-received as request completion.

### I — Client p95=1s While Origin p95=50ms

Pool acquire p95 measures 800 ms.

**Answer:** Most delay comes from client pool queueing. Investigate active hold durations, concurrency/retries, and response closing rather than scaling origin CPU.

### J — `connect.time` Has Fewer Samples Than Attempts

The team suspects event callbacks are dropping data.

**Answer:** Keep-alive reuse skips DNS/TCP/TLS connection creation across most requests. Connect timing records only when opening new connections; verify your version/metrics recorder.

### K — Low Queue Depth Yet Oldest Age = 45s

Only 7 tasks are pending.

**Answer:** Tasks may be starved or stuck; inspect queue age, ownership/leases, priority scheduling, and worker progress. Never assume small depth means healthy.

### L — Executor Uses `CallerRunsPolicy` and WebFlux Stalls

When the worker queue fills, rejections force HTTP handler threads to run blocking tasks.

**Answer:** `CallerRuns` blocks event-loop/request threads and propagates stalls. Use explicit local overload rejection/deferral with bounded workers, and test callback thread ownership.

### M — 429s After Multiple Retries

Logical jobs/s stay flat while attempts/s climb from 100 to 320.

**Answer:** Retry amplification or duplicate subscriptions; inspect attempt/logical ratios, proxy retries, failure causes, and provider quotas; enforce bounded retries and jitter.

### N — Loop Pending Rises Inside a CPU-Throttled Pod

No blocking JPA or `Thread.sleep` exists.

**Answer:** Container CPU quotas/throttling or GC can cause lag. Correlate CPU throttled time, GC pauses, event-loop backlogs, and load rather than blaming Netty from one metric.

### O — HTTP 200 and Fast Network Yet DB Commit Takes 10s

Users see 10-second total transaction responses.

**Answer:** Separate HTTP attempt latency from downstream DB queue/Hikari/lock time; the HTTP client is not the bottleneck. Check whether a DB transaction stays open across the HTTP wait.

### P — `Retry-After` 30s While Response Remains Open

Code receives 429 and sleeps inside the same `try` block before closing the body.

**Answer:** Close/release the response before waiting out quota; schedule retries outside bulkheads, connections, and DB transactions. Watch for active unreleased leases during cooldown.

### Q — Socket Count Does Not Drop on `WebClient` Cancel

One HTTP/2 stream cancels while the keep-alive socket stays in the pool.

**Answer:** Likely normal: the HTTP/2 connection remains reusable. Confirm in-flight stream/body/permit release rather than forcing sockets to close on every cancel.

### R — Timer Has 1 Sample While HTTP Server Receives 3 Requests

The app uses `retryWhen` yet instrumented only the outer `Mono`.

**Answer:** Timers outside retry scope measure one logical operation; add per-attempt instrumentation at the connector/network boundary and distinguish retries.

### S — Queue Size Stays Under 100 Yet Users Time Out

Bounded executor queue of 100 holds tasks for 9 seconds against a 2-second caller SLA.

**Answer:** Bounded does not guarantee SLA compliance; enforce queue-wait deadlines, oldest-age alerts, and admission/deferral policies.

### T — 2 GiB File Download Reports HTTP Time = 40ms

The body stream runs for 5 minutes.

**Answer:** The meter likely stopped at response headers; measure body bytes, full consumption, and stream lifetime rather than treating that timer as end-to-end download duration.

### U — HC5 `pending=0`, `leased=max`, Zero Errors

Workload matches pool capacity with no queueing.

**Answer:** Saturation does not immediately throw errors when arrival rates are smooth and services fast. Watch headroom, p99, and queue waits under bursts; do not page solely because `leased=max` on one tick.

### V — Event-Loop Lag Probe Causes a CPU Spike

A team schedules a timer probe per outbound request.

**Answer:** Instrumentation overhead created lag itself. Use built-in metrics or lightweight cadence-limited periodic probes per event-loop group, measuring overhead.

### W — Prometheus Stores Millions of Time Series by URL

HTTP metric tags include `orderId` and signed queries.

**Answer:** Switch to URI templates, provider/operation aliases, and bounded status/error labels; prohibit raw IDs/secrets in telemetry and review retention/access controls.

### X — Hikari Pending High Alongside High HTTP p99

Service wraps a `RestClient` call inside `@Transactional`.

**Answer:** Audit DB transaction/connection holding across network waits; keep DB transactions short, move HTTP calls outside, and use sagas/outboxes for critical side effects rather than just raising Hikari max.

### Y — Pool Timeouts Trigger Rapid Retries

Pool cap=4, pending timeout=100ms; the app immediately retries 10 times, keeping pending permanently high.

**Answer:** Local acquire timeouts are not provider errors; retry storms overload the pool. Use bounded admission/queues with backoff/deadlines, cut concurrency, and fix the underlying origin/stream hold.

## 32. Practical Runbook: Sudden Spike in Outbound HTTP p99

### Step 1 — Confirm Real Impact

Gather:

```text
affected service / provider alias / operation
customer-visible SLO impact
start time and deployment/change history
logical operations per second
attempts per operation and status distribution
timeouts, local rejections and cancellations
```

Do not look solely at HTTP 5xx; pool and queue bottlenecks cause caller timeouts **before any status arrives from the provider**.

### Step 2 — Pinpoint Where Time Is Spent

Compare:

1. Application queue wait p95/p99.
2. Rate/bulkhead admission wait.
3. Connection pending-acquire p95/p99.
4. DNS/TCP/TLS creation times if available.
5. Origin TTFB/response latency.
6. Body transfer/stream completion.
7. JSON decode/validation.
8. DB/other downstream processing.

Where phase metrics are absent, test hypotheses with known clocks/traces and network fixtures, recording **uncertainty** explicitly. Never invent “server processing time” by subtracting estimates from client total time.

### Step 3 — Inspect All Four Resource Groups

| Group | What to check |
| --- | --- |
| Connection pool | active, idle, pending, max, lease wait/timeout |
| Thread/executor pool | active/max, queue depth/age, task duration, rejected |
| Event loop | pending tasks, lag, CPU/GC/throttling, blocked stacks |
| Business/backpressure queues | oldest age, class fairness, backlog growth, dropped/deferred |

Align timestamps and instances so you do not compare pool metrics from instance A against HTTP latency on instance B.

### Step 4 — Isolate Root Cause

- **Origin p99 rose first?** Likely dependency slowdown.
- **Pool active at max, body completions stalled?** Check streams/leaks.
- **Executor task wait rose before pool pending?** Likely executor bottleneck.
- **Event-loop lag rose with blocking traces?** Move heavy/blocking work off the loop.
- **Retry ratio jumped before queueing?** Cut retries, rate-limit, check half-open circuits.
- **Connection churn and TLS p99 rose?** Check client lifecycle, keep-alive, and proxies.
- **JDBC pool pending climbed?** Check transactions held across HTTP waits.

### Step 5 — Shed Load Safely Before Tuning

Mitigations per business rules:

- Lower concurrent outbound attempts/bulkhead limits.
- Pause deferrable background/full-sync jobs.
- Reduce retry attempts, increase backoff/jitter, and honor `Retry-After`.
- Maintain bounded admission and fail fast/defer past-deadline jobs.
- Trim unnecessary response buffering and fan-out.
- Open circuit breakers per policy for transient dependency outages.
- Verify stream/cancellation cleanup.

**Never** kill DB transactions indiscriminately, drop critical outbox jobs, or replay payment POSTs with new keys just to drain queues. Every `unknown` outcome requires reconciliation.

### Step 6 — Verify After Mitigation

```text
acquire p95/p99 decreases
pending queue shrinks and oldest age falls
executor rejection/lag decreases
attempts per logical operation returns toward baseline
provider 429/503 rate decreases
logical operation SLO recovers
critical jobs remain durable and complete/reconcile
```

Never declare recovery just because `pool pending=0` if request rates also plummeted to zero or jobs are being dropped silently.

### Step 7 — Fix Root Cause and Add Regression Tests

Document root cause, owning layer, config/threshold changes, fault-injection reproducer, and SLA scope. Add dashboard panels and tests targeting connection leaks, executor queues, event-loop blocking, or retry storms rather than blindly bumping a single timeout.

## 33. Production Observability Checklist for HTTP Clients

### Identity, Ownership, and Taxonomy

- [ ] Every outbound client/connection provider has a **stable name**.
- [ ] Operations are clearly separated into logical calls vs. HTTP attempts, with explicit retry counting.
- [ ] Low-cardinality route templates, provider aliases, and outcome/reason codes are enforced.
- [ ] Zero raw URI queries, signed URLs, `Authorization`, `Cookie`, tokens, or PII in metrics/traces.
- [ ] Meters emit once from a single owner—never double-counted across SDK, proxy, and wrappers.
- [ ] Metrics have explicit units (seconds, bytes, counts) and documented timer start/end boundaries.

### Connection Pool

- [ ] Active/leased, idle/available, max, total, and pending are measured **where supported by transport**.
- [ ] Clear separation between pool acquire, network connect, TLS, and response timeouts.
- [ ] Acquire wait histogram and acquire timeout/rejection counts exist where instrumentable.
- [ ] Pool capacity and per-route limits align with traffic and provider concurrency.
- [ ] HTTP/1.1, HTTP/2 (and HTTP/3 if used) are separated in analysis.
- [ ] Socket/connection counts are never confused with in-flight HTTP/2 streams.
- [ ] Connection creation/close/churn, TLS handshake cost, and keep-alive reuse are monitored.
- [ ] Traces/tests prove response bodies are consumed/closed/cancelled properly across lifecycles.
- [ ] HTTP clients/providers are reused with clean shutdown/dispose lifecycles.

### Thread Pools and Executors

- [ ] Blocking HTTP/client callback executors have explicit names and owners.
- [ ] Track active/max/core, task queue depth, queue wait, task duration, and rejections.
- [ ] Bounded queues/executors protect memory on busy producers.
- [ ] Understood that max threads do not spin up before queues fill.
- [ ] Rejected tasks follow local overload/defer policies and are never labeled provider 429.
- [ ] `CallerRunsPolicy` cannot inadvertently block event loops.
- [ ] Executors are never recreated per request and shut down cleanly with app lifecycle.
- [ ] Executor metrics read from the **object actually running tasks**, not an unused wrapper.

### Event Loops and Reactive Clients

- [ ] When using Reactor Netty/`WebClient`, version-appropriate event-loop backlog/lag diagnostics exist.
- [ ] Zero blocking JPA, `Thread.sleep`, `Future.get`, or sync file/log I/O on event loops.
- [ ] No high-frequency custom metric probes adding loop overhead.
- [ ] Container CPU throttling, JVM GC, and direct memory are watched when loop latency spikes.
- [ ] When offloading blocking work, measure the target scheduler/executor queue and capacity.
- [ ] HTTP retries and duplicate subscriptions emit accurate attempt metrics.
- [ ] Reactive cancellation and `DataBuffer` disposal are tested.
- [ ] `Flux.flatMap(concurrency)` is never confused with a global provider concurrency cap.

### Queues, Deadlines, and Backpressure

- [ ] Every pending queue has explicit capacity, owner, and overflow policy.
- [ ] Measure depth and **oldest age / queue wait distribution**, not snapshots alone.
- [ ] Application queues, rate-limit queues, bulkhead waits, and connection pending are kept separate.
- [ ] Local rejections/timeouts are distinguished from upstream HTTP statuses.
- [ ] An overall deadline propagates across queues, retries, and body processing.
- [ ] `Retry-After`/backoff never holds DB transactions, HTTP connections, or bulkhead permits needlessly.
- [ ] Critical jobs/pages never drop silently; deferred work has durable ownership when required.
- [ ] Fairness/reserved capacity separates interactive and background jobs.
- [ ] Queueing metrics are paired with throughput, completed jobs, and SLOs.

### Spring / JDK / Apache / OkHttp

- [ ] Spring `RestClient`/`WebClient` builders actually receive Observation/Micrometer customizers.
- [ ] Apache HC5 manager is shared and `PoolStats` maps to the right client/route.
- [ ] OkHttp Dispatcher queued metric is understood as async queue, not all sync calls.
- [ ] OkHttp pool `connectionCount` is not treated as in-flight request count.
- [ ] JDK `HttpClient` is not assumed to expose a public per-instance `getPoolStats`.
- [ ] JDK `sendAsync` timers reflect appropriate body-handler/full-stream boundaries.
- [ ] Reactor Netty metric names and availability are verified on the runtime version.
- [ ] Private reflection / undocumented internals are never used as production SLO sources.

### Dashboards, Alerts, and Tests

- [ ] Dashboards combine operation latency, attempts, pools, executors, event loops, and app queues.
- [ ] Compound alerts correlate user SLOs with queue/pool saturation.
- [ ] Histogram buckets match SLOs while balancing cost/cardinality.
- [ ] Exporter overhead, dropped observations, and series counts are monitored.
- [ ] Executor queue saturation/rejection tests use latches rather than arbitrary sleeps.
- [ ] `pool max=1` + delayed HTTP/1.1 response tests verify pending and acquire timeouts.
- [ ] Slow-body and cancel-release tests separate header time from full completion.
- [ ] HTTP/2 tests verify streams exceed sockets without asserting `active sockets == in-flight requests`.
- [ ] Tests cover 503→200 attempts/operation, 429 `Retry-After`, and local rejections emitting zero HTTP attempts.
- [ ] Isolated event-loop blocking/offload tests include CPU/GC/throttling telemetry.
- [ ] Runbooks exist for pool saturation, leaks, slow origins, executor backlogs, event-loop stalls, and retry storms.

## 34. Decision Flowchart When High Latency Is Detected

```mermaid
flowchart TD
    A["Outbound operation p95/p99 spikes"] --> B{"Application/executor queue wait up?"}
    B -- "Yes" --> C["Check worker active/max, tasks, rejections, CPU/DB"]
    B -- "No" --> D{"HTTP pool pending acquire up?"}
    D -- "Yes" --> E{"Active/leased near max?"}
    E -- "Yes" --> F{"Origin TTFB/body slow or unclosed streams?"}
    F -- "Yes" --> G["Inspect origin latency, body ownership, cancel, retries"]
    F -- "No" --> H["Inspect HTTP/2 stream limits, pool sizing, client config"]
    E -- "No" --> I["Inspect connect/TLS failures, provider metrics, pool lifecycle"]
    D -- "No" --> J{"Event-loop lag/pending up?"}
    J -- "Yes" --> K["Thread dumps/JFR: blocking callbacks, CPU throttling, GC"]
    J -- "No" --> L{"Network/origin TTFB or response body slow?"}
    L -- "Yes" --> M["Timeouts, rate limiter, provider errors + network telemetry"]
    L -- "No" --> N["Inspect decode/DB/sink, unobserved queues, missing spans"]
    C --> O["Mitigate within bounds + re-measure operation SLO"]
    G --> O
    H --> O
    I --> O
    K --> O
    M --> O
    N --> O
```

This flowchart is a **diagnostic aid**, not a replacement for analyzing simultaneous bottlenecks. For instance, an event-loop stall can **cause** connection pending to rise; both branches apply simultaneously. Always verify chronological order and compare across instances rather than relying on one gauge.

### 34.1. Five Code Review Questions

1. **What does this metric actually measure?** Connections, streams, in-flight attempts, threads, tasks, or queued jobs?
2. **Which stages are inside this timer?** Enqueue, acquire, headers, full body, or business commit?
3. **If a request is rejected, cancelled, or times out before sending, which metric records it?**
4. **In the presence of HTTP/2, retries, streaming, or proxies, do our assumptions still hold?**
5. **When signals degrade, how does our runbook distinguish pool leaks, slow origins, event-loop blocking, and executor backlogs?**

## 35. Conclusion

**Monitoring connection pools, thread pools, event loops, and queues** reveals **which resource requests are actually waiting on**, rather than blaming every delay on the network or origin. In Java/Spring HTTP clients, these layers are not uniform: Apache HC5 exposes pool lease/pending snapshots, OkHttp separates `Dispatcher` from `ConnectionPool`, JDK `HttpClient` lacks an equivalent public per-instance pool stats API, and Reactor Netty provides `ConnectionProvider` and event-loop metrics when properly configured at runtime.

A practical observability model:

```text
Business operation created
   -> application queue wait
   -> rate / bulkhead admission
   -> HTTP pool acquire wait
   -> DNS / TCP / TLS / proxy
   -> outbound HTTP attempt / protocol streams
   -> response headers and complete body
   -> decode / validate / persist
   -> operation completes, fails, cancels or defers
```

At every stage, understand the **resource type, duration, and queue**, plus ownership, timeouts, cancellation, and metric scope. HTTP/2 multiplexes streams per connection, so socket counts never measure request concurrency directly. With `WebClient`, nonblocking I/O works only when callbacks avoid blocking the event loop and downstream schedulers/queues stay bounded. With streaming, receiving headers does not mean the body was consumed and released. With retries, one logical operation spawns multiple HTTP attempts, amplifying quota and pool pressure.

**Final operational rule:** before raising pool sizes or thread counts, measure at the right layer and correlate queue wait, active/max, event-loop lag, true origin latency, and operation SLOs; verify root causes with delayed-network tests, executor saturation tests, and resource-cleanup tests. Use low-cardinality metrics, redacted traces, and actionable runbooks. A truly reliable system does not just succeed on happy HTTP calls—it **knows where requests wait, when to reject or defer safely, and whether resources release on time**.
