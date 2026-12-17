# Pool Acquire Timeout, Thread Exhaustion, and Blocked Event Loop

## 1. Incident Scenario: HTTP Client Times Out Even Though Downstream Responds Fast

An `OrderIntegration` service uses Spring WebClient to call a payment API. After a traffic spike, the dashboard shows three simultaneous signals:

```text
reactor.netty.internal.shaded.reactor.pool.PoolAcquireTimeoutException:
  Pool#acquire(Duration) has been pending for more than the configured timeout

reactor.netty.connection.provider.pending.connections: 0 → 120
reactor.netty.eventloop.pending.tasks: 0 → 650
```

In thread dumps, several `reactor-http-nio-*` threads are stuck inside file/DB reads or `Thread.sleep()`. Meanwhile, user-facing requests start timing out even though the partner reports low p95 latency.

Three plausible-sounding explanations cannot be treated as one:

- **Pool acquisition timeout:** the request failed to lease a connection/HTTP stream from the pool within the allowed time. It *may not have sent the HTTP request yet*.
- **Thread exhaustion or executor starvation:** tasks need threads to make progress, yet all workers are busy, waiting, or blocked. The HTTP client might never be called or callbacks might not run in time.
- **Blocked event loop:** a Netty event-loop thread fails to return to handling network events because it performs blocking work or long computations. Existing connections can all slow down together; pending acquires are sometimes a **consequence** of I/O not being read/released promptly.

If on-call simply raises `maxConnections` from 20 to 200, concurrent load surges onto the partner, file descriptors and CPU can spike, while the event loop stays blocked. Raising `responseTimeout` only makes queues wait longer without adding processing capacity. You must find the **root bottleneck**, not tweak an arbitrary number.

This lesson belongs to the **Operations and Incidents** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients covering URIs, methods, headers, responses, authentication, timeouts, retries, pooling, and observability; practicing Java 17 JDK HttpClient, Spring RestClient/WebClient, and testing abnormal network conditions. The direct topic is **Pool acquire timeout, thread exhaustion, and blocked event loop**.

### Learning Objectives

Learners will be able to:

1. Distinguish pool lease/acquire, TCP connect, TLS handshake, response timeout, upstream error, and application deadline.
2. Explain the relationship between active/idle/pending connections, queue bounds, connection hold time, and throughput.
3. Use Reactor Netty's `ConnectionProvider` to configure `maxConnections`, `pendingAcquireTimeout`, `pendingAcquireMaxCount`, and measure metrics accurately.
4. Contrast thread-per-request in blocking apps with the event-loop/nonblocking model, understanding what happens when calling `block()`, JDBC/blocking I/O, or `Thread.sleep()` on a Netty event loop.
5. Use `boundedElastic` and reactive gateway designs to offload blocking work from the event loop *with bounds*, rather than merely shifting congestion to another queue.
6. Diagnose Apache HttpClient 5 connection-lease timeouts, OkHttp Dispatcher saturation, and JDK HttpClient executor starvation without conflating APIs.
7. Identify unread/unclosed response bodies, long-running streams, uncleaned cancellations, nested calls, retry storms, CPU throttling, and HTTP/2 streams.
8. Build a layered runbook: **business operation → executor → pool → network → downstream → body disposal**.
9. Write integration tests reproducing controlled pending acquires and event-loop blocking, asserting signals via metrics and bounded timeouts.
10. Apply safe load-shedding mitigations, observe before/after figures, and avoid “fixes” using unlimited queues or connection storms.

**Illustrative scope:** Java 17, Spring Framework 6.x, Spring Boot 3.x, Reactor Core 3.x, Reactor Netty 1.2/1.3 per actual dependencies, Apache HttpClient 5 classic, OkHttp 4/5, and JUnit 5. Configs/APIs are illustrative and must match the exact minor version and connection provider running in production. Domains `example.invalid` are for documentation only.

## 2. A Request Traverses Multiple Queues Before Receiving an HTTP Response

```mermaid
flowchart TD
    A["Business operation arrives"] --> B["App executor / servlet worker / reactive subscriber"]
    B --> C["Bulkhead or RateLimiter permits"]
    C --> D["HTTP client connection pool acquire"]
    D --> E{"Reusable connection or capacity?"}
    E -->|Idle connection| G["Use pooled connection"]
    E -->|Capacity available| F["DNS + TCP + TLS"]
    F --> G
    E -->|No capacity| Q["Pending acquire queue"]
    Q -->|Released in time| G
    Q -->|Timeout/queue full| X["Acquire failure; HTTP may not be sent"]
    G --> H["Request headers/body write"]
    H --> I["Upstream processing"]
    I --> J["Response headers/body read"]
    J --> K["Decode / validate / release connection"]
    K --> L["Business result and final metrics"]
```

For a specific request, **the order of DNS/connect/pool waiting may vary** by client/backend, proxy, HTTP/2 multiplexing, and connection reuse; the diagram is a mental model, not a rigid trace. A request served from an app cache may never touch the network; an HTTP/2 connection can carry many streams.

Three queues frequently conflated:

| Queue/resource | Waiting for what? | Example signal |
|---|---|---|
| **Application executor queue** | Thread/capacity to run code | `activeThreads=max`, `queueSize↑`, `RejectedExecutionException` |
| **HTTP connection pool pending queue** | Connection/stream permit from HTTP client | `pending.connections↑`, pool acquire timeout |
| **Downstream/proxy queue** | Capacity at partner, gateway, or remote DB | HTTP 429/503/504, server latency |
| **Reactor scheduler queue** | Worker on `boundedElastic`/custom Scheduler | Task queue↑, scheduler saturation |
| **Event-loop task queue** | Netty event loop returning to process events | `reactor.netty.eventloop.pending.tasks↑` |
| **OS network backlog / SYN queue** | TCP connect/listener | Connect timeout/refused, SYN retransmits |

Do **not** expand one queue simply because another queue is full. First identify **which step the task is waiting to perform**.

## 3. Connection Pool Is a Capacity Boundary, Not Just a Socket Cache

A pool tracks:
- **Active connections**: acquired and currently in use.
- **Idle connections**: sockets available for reuse.
- **Total connections**: active + idle per metric/client definition.
- **Max connections**: upper limit of the provider/pool (may be per remote address).
- **Pending acquires**: callers waiting for an unallocated connection/stream.
- **Max pending**: queue capacity.
- **Acquire timeout**: maximum wait before failing.
- **Connection idle/lifetime**: reuse age limits, not HTTP request duration.

Counters/gauges can exhibit sampling races. With HTTP/2, one physical connection carries multiple **logical streams**, so active connections do not equal concurrent HTTP requests. Pool semantics also differ across Reactor Netty, Apache Classic, JDK, and OkHttp; read metrics with exact units.

### 3.1. When Does Pool Acquire Fail?

Suppose a provider has:

```text
maxConnections          = 10
pendingAcquireMaxCount  = 20
pendingAcquireTimeout   = 300 ms
```

If 10 connections are busy, the 11th caller waits; up to 20 acquisitions can sit in the pending queue. The next call can be **rejected early because the pending queue is full**. A caller waiting longer than 300ms **times out even though the partner never received that HTTP request**. These failure paths differ from connect timeouts since no new socket was necessarily opened.

### 3.2. Connections Can Stay Held Even After Response Headers Arrive

Examples:
- Streaming body not fully read or improperly canceled/disposed.
- Custom `exchange()`/low-level response handling forgets to consume/release the body.
- Blocking code sits between body chunks, applying backpressure upstream.
- Server sends a chunked body very slowly; the pool connection stays pinned to one long request.
- WebSocket/SSE/long polling intentionally holds long-lived connections.
- Client forgets to close `InputStream` or `CloseableHttpResponse`.
- Response body buffers because a downstream consumer is too slow.

**Acquire timeout is only a symptom:** connections are not returning to the pool fast enough; find why **hold time** increased.

## 4. Three Primary Signals: Differences Dictate Remediation

| Symptom | Commonly observed data | Initial diagnosis | What not to do immediately |
|---|---|---|---|
| Pool acquire timeout | active≈max, idle≈0, pending↑, pending time↑ | Many callers waiting for lease | Increase max connections 10× |
| Pending queue full | pending≈maxPending; new callers fail fast | Admission concurrency exceeds queue | Set pending=-1 |
| Connect timeout | active may be low, new dials fail | TCP/TLS/network/backlog | Increase lease timeout |
| Response/read timeout | connections acquired, headers/body slow | Upstream/slow read/IO stall | Blame DNS |
| Event loop blocked | Netty threads in blocking stacks; pending tasks↑; many channels slow | Nonblocking IO loop occupied | Increase socket pool |
| Servlet thread pool exhausted | request workers busy waiting on HTTP/JDBC, accept backlog↑ | Blocking concurrency limit | Only increase Netty event loops |
| Executor rejected/saturated | Active=max, queue=max, rejected↑ | Out of worker capacity | Set unbounded task queue |
| FD/port exhaustion | `Too many open files`, connect failures | OS resource capacity | Increase connections |
| HTTP/2 stream contention | Few TCP sockets yet pending streams↑ | Max concurrent streams / multiplexing | Assume 1 socket = 1 request |
| Upstream rate limiting | HTTP 429/503 up, attempt count↑ | Downstream quota/capacity | Retry infinitely |

### 4.1. Local Resource Rejection Is Not Automatically HTTP 503

If a request is rejected before the network due to pool/executor exhaustion, **there is no HTTP response from the partner**. Metrics can record `error_type=pool_acquire_timeout` and `http.status=none`, with operation outcome `failed_dependency`/`local_capacity_rejected` per contract. Only record HTTP 503 if a server/gateway actually returned HTTP 503.

### 4.2. Pool Acquire Time Is Not TCP Connect Time

**Acquire:** waiting for a slot/connection from the pool. **Connect:** opening a new TCP socket to the remote IP/port, potentially involving DNS/TLS. A `pendingAcquireTimeout(250ms)` does not replace `connectTimeout(2s)`; the two budgets apply to different phases.

## 5. Identifying Exceptions Without Relying on Literal Messages

Depending on Reactor Netty and reactor-pool versions:
- `PoolAcquireTimeoutException` or `TimeoutException` indicates pending acquire exceeded time limit.
- `PoolAcquirePendingLimitException` or a pool rejection exception indicates the pending queue exceeded capacity.
- `PrematureCloseException` with connect timeout root cause when opening too many connections.
- `RejectedExecutionException` when an executor/scheduler rejects a task.
- `IllegalStateException` like `block()/blockFirst()/blockLast() are blocking, which is not supported in thread ...` on a NonBlocking scheduler thread.
- `BlockHound BlockingOperationError` if blocking-operation detection is enabled.
- Spring's `WebClientRequestException` typically **wraps** transport/pool/connect failures.
- RestClient's `ResourceAccessException` can wrap Apache lease/connect/response failures.
- `OutOfMemoryError`, `Too many open files`, `unable to create native thread` indicate resource limits; investigate separately.

**Do not assert verbatim exception messages** because internal shaded packages/wording change across releases. Instead verify the **typed cause chain**, failure position in the stack, stub HTTP request counts, and concurrent pool metrics.

### 5.1. HTTP Status Error vs Lease Failure

`WebClientResponseException.ServiceUnavailable` is HTTP 503 **with a response**; pool acquire exceptions typically sit inside `WebClientRequestException` **without an HTTP response**. If a dashboard merges both into “503,” operators may turn on retries and congest the pool further.

### 5.2. An Exception in a Callback Does Not Prove It Ran on the Event Loop

A stack trace originating from WebClient does not automatically mean the current method executes on `reactor-http-nio-*`. Reactor operators can switch Schedulers via `publishOn`/`subscribeOn`; verify the **thread name and stack at the moment of blocking**, not just the library name.

## 6. Cascade Mechanism: From Slow Upstream to Full Client Saturation

```mermaid
flowchart TD
    A["Partner p99 latency rises"] --> B["Each response holds connection longer"]
    B --> C["Active connections hit max"]
    C --> D["Pool pending acquires grow"]
    D --> E["Acquire timeouts/rejections"]
    E --> F["Client retries immediately"]
    F --> G["More attempts + more pending pressure"]
    G --> C
    C --> H["Business operation latency p99 rises"]
    H --> I["Caller cancels or timeout"]
    I --> J{"Response/connection cleanup correct?"}
    J -->|Yes| K["Capacity may recover after drain"]
    J -->|No| L["Connections held longer; leakage"]
    L --> C
```

Event-loop blocking creates a similar loop: callbacks fail to read/write bodies promptly → connection hold rises → pending grows → retries rise → more callbacks/objects wait. Therefore, **pool acquire timeout can be a downstream consequence of upstream latency, slow consumers, event-loop blocking, leaks, or quotas**, not just an undersized `maxConnections`.

## 7. Little's Law: Quantify Before Growing the Pool

In relatively steady state:

\[
L = \lambda W,
\]

where `L` is average concurrent operations/requests, `λ` is throughput (requests/s), and `W` is residence time (s). **Use matching scopes**:
- `λ_http × W_http_acquired` approximates in-use HTTP exchanges/streams.
- `λ_business × W_business` approximates in-flight business operations.
- `λ_attempt × W_attempt` applies to attempts; do not multiply business operation latency by attempt throughput and call it network concurrency.

### 7.1. Example of an Undersized HTTP/1.1 Pool

Suppose:
- 10 connections, each handling **1 HTTP/1.1 response holding the connection at a time**.
- Average connection hold time is 200ms (0.2s), no HTTP/2.
- Incoming demand is 80 requests/s to the same pool.

Approximate ideal maximum steady-state throughput:

\[
\mu_{\text{pool}} \approx \frac{10}{0.2} = 50 \text{ requests/s}.
\]

With demand 80 > 50 requests/s, queues tend to grow without admission control. A queue capped at 20 pending requests can fill rapidly as backlog grows by ~30 requests/s **in a simple ideal model**; real time depends on bursts, service-time distribution, retries, cancellations, and scheduler fairness.

If hold time drops to 100ms with the same 10 connections, ideal capacity becomes 100 requests/s; the bottleneck can vanish **without adding sockets**. Conversely, raising the pool to 20 could fire 80 concurrent requests at a weak upstream and push `W` higher.

### 7.2. Connection Denominator Depends on Protocol

HTTP/2 allows multiple streams per connection, yet the server advertises `SETTINGS_MAX_CONCURRENT_STREAMS` and client/provider enforce stream limits. Thus `connections / holdTime` applies only to the non-multiplexed HTTP/1.x model described and **must not be copied verbatim for HTTP/2**.

### 7.3. Tail Latency and Bursts Matter More Than Averages

Using only p50 100ms to size a pool ignores a 10s p99 caused by slow requests; when a traffic burst hits, connections stay pinned longer and the pending queue surges. Load-test with throughput/bursts and the **actual hold-time distribution**, not just average round-trip times.

## 8. Distinguish Five Critical Timeouts Before Tuning

| Timeout | Where does it start? | Where does it end? | What it does not guarantee |
|---|---|---|---|
| **Pool acquire/connection lease** | Requesting connection/stream | Leased or expired | Does not bound TCP connect/body time |
| **Connect** | Starting TCP connection | TCP established / connect fail | Does not bound pool queue |
| **TLS handshake** | Starting TLS negotiation | Handshake succeeds/fails | Does not protect HTTP body forever |
| **Response/read** | Waiting for response per transport semantics | Response data/chunks/timeout | Does not bound full business operation |
| **Overall operation deadline** | Business command starts | Success/final error/cancel | Does not automatically confirm uncommitted remote side effects |

Phases interact and have different timeout implementations. For example, setting a 5s per-attempt response timeout and retrying 3 times with backoff allows the operation to exceed 15s without an **overall deadline**. A 250ms pool acquire timeout when the operation deadline is 200ms is also pointless if the client does not cancel pending acquires when caller budget expires.

### 8.1. Timeouts Are Failure Modes, Not Capacity Solutions

Increasing `pendingAcquireTimeout` may temporarily cut “acquire timeout” counts while making users **wait longer**, increasing in-flight memory, and ultimately hitting caller deadlines. Good timeouts expose queueing quickly while remaining shorter than the remaining business deadline.

### 8.2. Time in Queue Is Not Upstream Latency

If a request waits 800ms in the pool and the server responds in 100ms, the operation spent ~900ms before decode/backoff. Reporting `upstream_response_time=900ms` misleads your investigation toward the partner. Instrument **pool pending wait** separately from **transport response** and **end-to-end business duration**.

## 9. Why “active=max” Does Not Prove the Pool Is Too Small

`active=max` only indicates that at the sample instant all connections were acquired. Possible reasons:
1. Legitimate load exceeds designed capacity.
2. Slow upstream responses increase hold time.
3. Application reads bodies very slowly due to backpressure/CPU.
4. Responses are not closed/disposed.
5. A few streaming requests occupy too many slots.
6. Simultaneous retries create peak amplification.
7. Reactor event loop is blocked, slowing both I/O and releases.
8. Proxy/network/TLS stalls prolong hold time.
9. HTTP/2 stream limits alter admission behavior.
10. Pool is fragmented because too many separate client/provider instances were created.

To differentiate, inspect **active, idle, pending, pending duration, response/body duration, error/timeout distributions, executor/event-loop health, and outbound request rate** in the same window.

### 9.1. Metric Units and Scopes

Gauges are point-in-time snapshots; they fluctuate and need not match counter totals over a window. Pool metrics often carry `id`, `name`, `remote.address` labels depending on version; allowing arbitrary remote addresses from untrusted input can cause cardinality explosion. **Never** use raw URL queries/tenant IDs as metric labels.

## 10. Reactor Netty ConnectionProvider: Deliberate Bounded Pool Configuration

Reactor Netty provides `ConnectionProvider.builder(name)` for pool policies. Example **Spring WebClient on Reactor Netty** with explicit settings:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider =
    ConnectionProvider.builder("billing-outbound")
        .maxConnections(20)
        .pendingAcquireMaxCount(40)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .maxIdleTime(Duration.ofSeconds(20))
        .maxLifeTime(Duration.ofMinutes(2))
        .metrics(true)
        .build();

HttpClient transport = HttpClient.create(provider)
    .responseTimeout(Duration.ofSeconds(3));

WebClient billing = WebClient.builder()
    .baseUrl("https://billing.partner.example.invalid")
    .clientConnector(
        new ReactorClientHttpConnector(transport))
    .build();
```

Numbers are **educational illustrations**; real choices depend on latency/concurrency, partner quotas, TLS/HTTP protocols, CPU/FD capacity, SLOs, and load testing. `maxConnections` manages connections of the pool/provider per key/remote endpoint; it does not mean the entire service is capped at 20 sockets across all destinations. Apply policies to the right client/connection provider.

### 10.1. Parameters to Understand Accurately

- `maxConnections(20)`: upper bound on TCP connections per pool policy; not absolute HTTP request concurrency under HTTP/2.
- `pendingAcquireMaxCount(40)`: max waiting acquisitions; setting `-1` for unlimited can cause unbounded backlogs/memory and should not be an incident fix.
- `pendingAcquireTimeout(500ms)`: wait timeout for leasing a connection/stream, not a replacement for connect timeout.
- `maxIdleTime`: idle duration before a connection is eligible for closure.
- `maxLifeTime`: max connection age, aiding rotation/draining without immediately severing in-flight requests.
- `metrics(true)`: enables metrics integration; exporting to Prometheus requires matching Micrometer registry/handlers at runtime.
- `responseTimeout`: transport response timeout per client semantics, excluding business deadlines and pool pending wait.

Per Reactor Netty docs, defaults can depend on processor count/version; never hardcode an assumed default across environments. Verify **effective provider and config** on real deployments, including Spring Boot/Netty resource auto-configuration.

### 10.2. Do Not Share One Pool Across Different Trust Policies

If two partners have different credentials, proxy/TLS/egress, or concurrency budgets, use separate client/provider configs, metrics, and owners. However, **never create a new WebClient + ConnectionProvider per request**: doing so destroys pooling, spikes sockets/TLS handshakes, causes leaks, and makes total resources hard to cap.

### 10.3. Lifecycle Cleanup

`provider.disposeLater()` returns a `Mono`; calling it without subscribing/blocking in the lifecycle owner may leave cleanup unfinished, whereas `dispose()` triggers disposal. In Spring, manage providers through proper bean lifecycles/shared resources; **never dispose global Reactor Netty HttpResources while other WebClients still use them**.

References: [Reactor Netty connection pool](https://projectreactor.io/docs/netty/release/reference/tcp-client.html#_connection_pool), [HTTP client](https://projectreactor.io/docs/netty/release/reference/http-client.html).

## 11. Reactor Netty: Measuring Active, Idle, Pending, and Event-Loop Task Backlog

Per Reactor Netty observability reference, common metrics include:

| Micrometer metric name | Type | Question answered |
|---|---|---|
| `reactor.netty.connection.provider.total.connections` | Gauge | How many total connections are in the pool? |
| `reactor.netty.connection.provider.active.connections` | Gauge | How many connections are currently acquired? |
| `reactor.netty.connection.provider.idle.connections` | Gauge | How many connections are idle? |
| `reactor.netty.connection.provider.max.connections` | Gauge | What is the pool's maximum limit? |
| `reactor.netty.connection.provider.pending.connections` | Gauge | How many acquisitions are waiting? |
| `reactor.netty.connection.provider.max.pending.connections` | Gauge | What is the current pending limit? |
| `reactor.netty.connection.provider.pending.connections.time` | Timer | What acquire wait times have been observed? |
| `reactor.netty.connection.provider.connections.lifetime` | Timer | How long do connections live? |
| `reactor.netty.eventloop.pending.tasks` | Gauge | How many tasks are waiting on the Netty event loop? |
| `reactor.netty.connection.provider.pending.streams.time` | Timer | HTTP/2 pending stream time if protocol/instrumentation supports it? |

Available metric names/labels depend on **version, provider, enabled instrumentation, and exporter**. `metrics(true)` on a connection provider emits pool signals, yet does not guarantee all event-loop/HTTP2 metrics are automatically exported in every Spring Boot deployment. Labels like `remote.address` can cause high cardinality if arbitrary hosts are permitted; restrict partner destinations and tag deliberately.

### 11.1. Four Observation Patterns and Interpretations

| Active | Idle | Pending | Event loop pending tasks | Strong hypothesis |
|---|---|---|---|---|
| Near max | ~0 | High | Low | Pool capacity shortage, response hold, or slow upstream |
| Near max | ~0 | High | High | Event-loop starvation may be preventing connection release |
| Low | High | High | High/none | Check pool fragmentation, stream limits, queue/sampling races, connector config |
| Low | High | Low | High | Event-loop CPU/blocking or server-side task load, not necessarily pool |
| Low | Low | Low | Low | Inspect DNS/connect/TLS/upstream/other application layers |

**Do not deduce root cause from a single gauge.** Inspect request concurrency, response body completion, pending wait distribution, CPU, executor stacks, and error types together.

### 11.2. Enable Metrics on the Actual Provider in Use

If the app creates provider `billing-outbound` while the active WebClient actually uses global `HttpClient.create()` in another bean, `billing-outbound` dashboards will stay empty even while the app times out. Verify `ReactorClientHttpConnector` receives the **transport instance** built from that provider; check bean lifecycle and auto-configuration. Avoid enabling `metrics(true)` on an unused provider and concluding the pool is healthy.

### 11.3. Metric Clock/Scrape Windows

Gauges scraped every 15–30s can miss a 2s burst. Add timers/histograms for pending-acquire latency, error/rejection counters, and correlation to load-test event timelines. A snapshot showing `pending=0` after a wave of timeouts **does not** prove the queue never filled.

## 12. HTTP/2: Stream Count Is the Critical Capacity Unit

HTTP/1.1 normally holds one connection per in-flight request (excluding rarely used pipelining). HTTP/2 multiplexes many streams onto a single TCP/TLS connection, subject to server-advertised `SETTINGS_MAX_CONCURRENT_STREAMS` and client limits.

```text
HTTP/1.1:
  pool = 10 sockets
  ~10 in-flight responses at a time

HTTP/2:
  pool = 2 sockets
  possibly many in-flight streams per socket
  subject to peer/client stream quotas and flow control
```

Do not see 2 active HTTP/2 connections and conclude only 2 requests are concurrent. If pending stream wait climbs while TCP connections remain low, the bottleneck may be **stream concurrency**, not an HTTP/1.1 socket shortage.

### 12.1. HTTP/2 Flow Control and Slow Readers

A consumer failing to read response bodies promptly can exhaust the stream flow-control window, extending stream lifetime. On a multiplexed connection, resource usage and backpressure can impact other streams. Inspect Netty HTTP2 metrics/frames/channel handlers in an authorized environment rather than only pool socket counters.

### 12.2. Protocol Negotiation Does Not Default to HTTP/2

An HTTPS client can end up on HTTP/1.1 or HTTP/2 depending on ALPN/TLS/connector config, proxies, and servers. Check the **actual negotiated protocol** (client response version or wire observation) rather than applying HTTP/2 math to an HTTP/1.1 deployment just because “WebClient supports HTTP/2.”

## 13. How Does an Event Loop Work?

Reactor Netty uses event loops to accept and process I/O events instead of spawning a thread per HTTP request. Event-loop thread count is limited, typically tied to runtime CPU/configuration. One event loop services events for **many channels**; therefore, 300ms of blocking work on one event loop can stall many connections assigned to that loop simultaneously.

### 13.1. Blocking Code Is Dangerous Inside an Event Loop

Incorrect example:

```java
WebClient client = WebClient.builder().build();

Mono<String> wrong = client.get()
    .uri("https://partner.example.invalid/v1/items")
    .retrieve()
    .bodyToMono(String.class)
    .map(body -> {
        try {
            Thread.sleep(200); // Intentionally blocks event loop: wrong.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Interrupted while blocking event loop", e);
        }
        return expensiveParse(body);
    });
```

This is an **anti-pattern demonstrating InterruptedException handling**, not production code; `expensiveParse` is a hypothetical app method. `map` after WebClient can run on the Netty event-loop thread if no scheduler boundary exists, so sleep/JDBC/file/sync network calls here tie up the loop. A heavy CPU-bound `expensiveParse` can likewise starve loop responsiveness even without a blocking syscall.

### 13.2. Common Blocking Culprits

- `Mono.block()`/`Flux.blockFirst()` inside a reactive handler.
- Blocking JDBC/JPA repositories called from `map`/`flatMap` callbacks running on a Netty loop.
- `Thread.sleep()`, synchronized lock contention, `Future.get()`, or `CountDownLatch.await()`.
- Reading files via blocking `InputStream`/`Files.readAllBytes` on the loop.
- Heavy password hashing/compression or JSON parsers handling huge payloads on the event loop.
- Blocking OAuth token retrieval or synchronous secrets/config fetching inside filters.
- Synchronous logger appenders/remote logging network calls/blocking disk writes.
- Major GC pauses/CPU throttling starving the loop of scheduling time (not necessarily a single blocking call).
- A custom WebClient `ExchangeFilterFunction` invoking a blocking service even though the outer pipeline looks reactive.

### 13.3. Signals Requiring Evidence Confirmation

- Thread names `reactor-http-nio-*` / Netty event-loop group with stacks inside `Thread.sleep`/JDBC/lock waits.
- `reactor.netty.eventloop.pending.tasks` rising.
- Event-loop task execution latency rising (if instrumented).
- Response read/write stalls across multiple independent channels.
- Secondary rise in pool active/pending because bodies do not complete.
- BlockHound tests catching blocking methods when appropriately configured.
- CPU saturation/throttling or long GC pauses as competing hypotheses; do not conclude “blocking call” if thread dumps show CPU-bound loops.

## 14. Reactor Actively Rejects block() on NonBlocking Threads

Project Reactor marks certain scheduler threads as `NonBlocking`. Calling a blocking terminal operator such as `Mono.block()` on such a thread can cause the framework to throw an `IllegalStateException` like:

```text
block()/blockFirst()/blockLast() are blocking,
which is not supported in thread reactor-http-nio-...
```

This is a **protective guardrail**, not an HTTP status error or pool limit. Do not catch and retry HTTP. Redesign to return `Mono`/`Flux` and compose asynchronous operations. Never “fix” this by renaming threads or disabling detection.

### 14.1. Inspecting Current Thread for Diagnostics, Not Business Policy

```java
boolean nonBlocking =
    reactor.core.scheduler.Schedulers
        .isInNonBlockingThread();

String threadName =
    Thread.currentThread().getName();
```

Use in tests/internal diagnostics; never log raw business URLs/credentials. Do not rely on fixed thread-name prefixes since `LoopResources` and custom schedulers can change naming. `isInNonBlockingThread()` reflects Reactor's marker; it does not prove **every** blocking operation on any thread is automatically intercepted.

### 14.2. Not Every Blocking Call Throws Immediately

`Thread.sleep`, blocking JDBC drivers, lock waits, or filesystem I/O can block the event loop without going through `Mono.block()`, and thus throw no Reactor `IllegalStateException`. For broader detection, use BlockHound in **test environments**, thread dumps/JFR, and metrics. BlockHound does not guarantee catching all CPU-bound work or vendor native blocking.

## 15. WebFlux Handler: Compose Nonblocking End-to-End

**Wrong:**

```java
@GetMapping("/price/{id}")
public PriceDto getPrice(@PathVariable String id) {
    return webClient.get()
        .uri("/v1/prices/{id}", id)
        .retrieve()
        .bodyToMono(PriceDto.class)
        .block(); // Blocks reactor-http-nio thread in WebFlux.
}
```

**Better:**

```java
@GetMapping("/price/{id}")
public Mono<PriceDto> getPrice(@PathVariable String id) {
    return webClient.get()
        .uri("/v1/prices/{id}", id)
        .retrieve()
        .bodyToMono(PriceDto.class);
}
```

`webClient` is a bean configured with proper base URL, timeouts, TLS, auth, and retry policies; `PriceDto` is an app DTO. Spring WebFlux manages subscription and reactive response writing per lifecycle without user code calling `block()`. Do **not** mechanically convert an MVC controller API to `Mono` if the whole stack/app contract is blocking; choose one consistent execution model.

### 15.1. Avoid Manual subscribe() in Request Handlers

Anti-pattern:

```java
webClient.get().uri("/v1/prices/42")
    .retrieve().bodyToMono(String.class)
    .subscribe(value -> saveToDatabase(value));

return Mono.just("accepted");
```

The handler returns accepted while a background subscription keeps running, losing error propagation/cancellation, risking leaks, and recording misleading outcomes. True fire-and-forget requires a **durable queue/outbox** with lifecycle, supervision, retry/idempotency, and dedicated metrics. If the result belongs to the request, compose it into the returned publisher.

## 16. When Calling Blocking Libraries Is Unavoidable: Offload on boundedElastic

A legacy sync JDBC/SDK library may lack a nonblocking API. In WebFlux, wrap blocking work with `Mono.fromCallable(...)` and `subscribeOn(Schedulers.boundedElastic())`:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customerFromBlockingDb(String id) {
    return Mono.fromCallable(
            () -> jdbcCustomerRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

`jdbcCustomerRepository` is an app-defined blocking repository. `fromCallable` defers execution until subscription; `subscribeOn` shifts subscription/source execution to boundedElastic, avoiding blocking the Netty event loop.

### 16.1. Combining WebClient and JDBC Without Blocking the Event Loop

```java
Mono<OrderResult> createOrder(String id) {
    return webClient.get()
        .uri("/v1/prices/{id}", id)
        .retrieve()
        .bodyToMono(PriceDto.class)
        .flatMap(price ->
            Mono.fromCallable(() ->
                    blockingOrderRepository
                        .saveFromPrice(id, price))
                .subscribeOn(Schedulers.boundedElastic())
        );
}
```

`blockingOrderRepository` requires proper transactions/timeouts/idempotency; `PriceDto`/`OrderResult` are app types. Offload **only the blocking segment** and return the `Mono` so cancellation/errors propagate. If the downstream DB save has side effects, client cancellation does not guarantee DB rollback or prevent remote POST commits; durable workflow policies are needed.

### 16.2. boundedElastic Is Not Infinite

`Schedulers.boundedElastic()` has **limits on worker threads and queued tasks**. It protects the event loop by **moving blocking work to a bounded pool**, yet if JDBC slows down or threads stay busy, the boundedElastic queue grows and operation latency/p99 still degrades. Do not wrap every CPU-bound stage or sync network client in boundedElastic thinking it fixes the root problem; apply concurrency limits and monitoring.

### 16.3. subscribeOn vs publishOn

- `subscribeOn(scheduler)` governs where source subscription/execution occurs, suitable for offloading a `Mono.fromCallable` blocking source.
- `publishOn(scheduler)` switches execution for **downstream operators from that point onward**, suitable for isolating a controlled CPU/blocking stage.
- In chains with multiple `publishOn`/`subscribeOn`, exact placement determines the thread; test actual thread context rather than assuming “every callback after WebClient is always a Netty loop.”

Example:

```java
return webClient.get()
    .uri("/v1/items")
    .retrieve()
    .bodyToFlux(ItemDto.class)
    .publishOn(Schedulers.boundedElastic())
    .map(item -> blockingTransform(item));
```

This pattern can offload `blockingTransform`, though on a large `Flux`, prefetch/queues and concurrent operations can consume significant memory. Usually it is better to keep blocking calls short + concurrency-bounded, or adopt an async driver. `blockingTransform` is an app method, not a library function.

## 17. Never Create a New Scheduler/Executor Per Request

Wrong:

```java
// Anti-pattern: invoked on every HTTP request.
Scheduler scheduler =
    Schedulers.newBoundedElastic(20, 100, "temp");

return Mono.fromCallable(this::blockingCall)
    .subscribeOn(scheduler);
```

Without disposal, every request creates workers/threads and leaks resources; even with disposal, per-request lifecycles incur high overhead. **Create a shared bounded Scheduler/Executor per application service/adapter** (a bean), track ownership, and dispose on shutdown. If using a Reactor singleton scheduler, never dispose a global scheduler still used by other components.

### 17.1. Configuring a Dedicated Scheduler for a Legacy Adapter

```java
@Bean(destroyMethod = "dispose")
Scheduler legacyIoScheduler() {
    return Schedulers.newBoundedElastic(
        16,      // max number of backing threads
        200,     // max queued tasks per backing thread
        "legacy-io");
}
```

Note `maxTaskQueuedPerThread` is **per backing thread** per Reactor API, not a total queue of 200. Total backlog can be a multiple of that number; add an application-level Bulkhead/RateLimiter if partner quotas are low. Numbers 16/200 are illustrative; measure actual duration, operation load, DB pool size, and timeout budgets. If the method uses JPA/JDBC with a connection pool, having 16 threads does not give the DB pool 16 extra connections.

### 17.2. CPU-Bound Tasks Require a Different Strategy

Heavy parsing/crypto/compression is not necessarily **blocking I/O**, yet it still monopolizes the event loop. Consider `Schedulers.parallel()` or a dedicated bounded CPU executor aligned to CPU quota, measuring CPU usage/throttling and payload sizes. Never run JDBC/blocking I/O on `parallel()` so CPU workers are not starved.

## 18. An Unconsumed Response Body Can Pin the Connection

Mechanics vary by HTTP client and API, yet the core principle holds: **response body lifecycle is tied to connection reuse or release**.

### 18.1. WebClient retrieve + bodyToMono Normally Manages Lifecycle

```java
Mono<PriceDto> price = webClient.get()
    .uri("/v1/prices/42")
    .retrieve()
    .bodyToMono(PriceDto.class);
```

WebClient decodes the body and releases resources upon subscriber completion/cancellation per contract. This **does not mean** applications can skip cleanup when using low-level APIs.

### 18.2. exchangeToMono Helps Manage Body Branches

```java
Mono<PriceDto> result = webClient.get()
    .uri("/v1/prices/42")
    .exchangeToMono(response -> {
        if (response.statusCode().is2xxSuccessful()) {
            return response.bodyToMono(PriceDto.class);
        }

        return response.createException()
            .flatMap(Mono::error);
    });
```

Spring WebClient `exchangeToMono` handles releasing unconsumed bodies once the returned publisher finishes. Never save `ClientResponse` to read the body on another subscriber after the callback ends. In `exchangeToFlux`, handle streaming/cancellation carefully and test against real transport.

### 18.3. Low-Level DataBuffers Must Be Managed

When using `DataBuffer` directly, Netty pooled buffers may require `DataBufferUtils.release(...)` if application-owned buffers are dropped/unconsumed. Never release a buffer still owned by another codec or read after release; follow Spring `DataBuffer` ownership rules. For streaming cancellation, apply `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` when operators can discard buffers whose lifecycle you own. Test leak detection and pool active returning to baseline, not just response status.

### 18.4. SSE/Long-Lived Streams Should Not Share Budgets with Short Calls

If an SSE/WebSocket/long-polling stream holds resources for a long time, isolate its connection provider/pool or concurrency budget from short-lived REST calls when architecture requires. A 20-connection pool filled by 20 minutes-long streams causes short GETs to pend even though the partner is healthy and the event loop is unblocked.

## 19. Response Timeout, Timeout Operator, and Cancel Are Not Equivalent

In Reactor:
- `HttpClient.responseTimeout(...)` is a transport timeout per Netty semantics.
- `Mono.timeout(Duration)` is an **operator-level timeout** from subscription to expected signal at that operator's position.
- `pendingAcquireTimeout` is pool wait time.
- Overall business deadline must span the entire transaction if required by policy.

```java
Mono<PriceDto> operation = webClient.get()
    .uri("/v1/prices/{id}", id)
    .retrieve()
    .bodyToMono(PriceDto.class)
    .timeout(Duration.ofSeconds(2));
```

With a complete GET like this, the timeout operator cancels the subscription after 2s without an item/completion, which can trigger **while waiting on pool acquire** before hitting the network. Separate operator timeouts from pool timeouts by source/cause/metrics. On multi-item `Flux`, `timeout` governs inter-event gaps depending on overload; do not call it a universal “2s download deadline” when total stream duration needs bounding.

### 19.1. When a Caller Cancels During Pending Acquire

Proper cancellation removes the pending acquisition or prevents it from consuming network resources once the caller leaves. However, cancellation can race with pool allocation/HTTP send. Test:
- Pending queue drops after cancel.
- Zero leaked active connections.
- HTTP request is not logged “sent” if the stub saw no request.
- If the request was sent, never assume remote side effects did not happen.
- Final operation outcome is `cancelled`/`timed_out` per contract.

### 19.2. RetryWhen Can Amplify Pool Incidents

`retryWhen(Retry.backoff(2,...))` permits up to **two extra retries**, not two total attempts. If the source fails due to pool pending timeout, retrying immediately feeds the same request right back into the overloaded queue. Retry only transient network/upstream errors while deadline remains, with jitter/budget, without exceeding capacity.

## 20. Combining Concurrency Control and Pool Sizing

Before adjusting `maxConnections`, answer:
- What concurrent request and QPS limits does upstream enforce?
- Is the client primarily HTTP/1.1 or HTTP/2?
- What is the hold-time p50/p95/p99 per endpoint?
- Does the service fan out or have stacked retries?
- What is inbound concurrency and max outstanding operations?
- Which downstreams/tenants share this pool?
- Do RateLimiter/Bulkhead apply at operation level or attempt level?
- Do CPU, threads, file descriptors, and ephemeral ports have headroom?
- Do streaming/SSE calls share the same pool?
- Is there a pending queue on the app executor before the HTTP client?

### 20.1. A Bounded Admission Policy

```text
Caller concurrency limit / Bulkhead
          ↓
HTTP client pending queue, bounded
          ↓
Pool connections or HTTP/2 streams
          ↓
Upstream quota/latency
```

Coordinate limits across layers, avoiding three independent queues of 10,000 tasks each causing cascading timeouts. Actively fail fast or return 429/503 from **your application server** when upstream capacity is insufficient per contract; distinguish that from “received HTTP 503 from partner.”

### 20.2. Longer Queues Make p99 Worse

Raising `pendingAcquireMaxCount` from 40 to 4,000 adds zero sockets/streams or CPU; it merely keeps 3,960 more callers in memory likely to miss their deadlines. **Bounded queues + backpressure/rate limiting + early rejection** are usually safer than “unbounded pending=-1.”

## 21. Apache HttpClient 5 Classic: Connection Lease Timeout Differs from Connect Timeout

When Spring RestClient/RestTemplate uses `HttpComponentsClientHttpRequestFactory`, underlying Apache HttpClient 5 Classic uses `PoolingHttpClientConnectionManager`. This is a **blocking HTTP transport** whose pool manages total and per-route connections; when all slots are busy, callers wait for a lease.

### 21.1. Illustrative Apache HC5 Configuration

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .setDefaultConnectionConfig(
            ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .build())
        .build();

RequestConfig requests = RequestConfig.custom()
    .setConnectionRequestTimeout(
        Timeout.ofMilliseconds(400))
    .setResponseTimeout(Timeout.ofSeconds(3))
    .build();

CloseableHttpClient apache =
    HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requests)
        .build();
```

With Spring Framework 6.x:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient partner = RestClient.builder()
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(apache))
    .baseUrl("https://partner.example.invalid")
    .build();
```

**Notes:**
- `setMaxConnTotal(100)` caps total connections across all routes.
- `setMaxConnPerRoute(20)` caps each route; **100 total does not mean one partner gets 100 slots**.
- `setConnectionRequestTimeout(400ms)` is the **time to lease a connection from the manager**; exceeding it throws a connection-request/lease timeout.
- `ConnectionConfig#setConnectTimeout` limits establishing a new socket; `RequestConfig#setResponseTimeout` governs waiting for responses per HC5 transport semantics.
- If the manager uses shared/default route config, proxy routes can make route keys differ from host strings; verify actual `HttpRoute`.
- Do not enable `HttpClientBuilder.setConnectionManagerShared(true)` unless lifecycle ownership is explicitly defined.
- `CloseableHttpClient` and the manager must close on bean/application shutdown; never create and abandon them per request.

Per Apache HttpClient 5.6 docs, `RequestConfig.Builder.setConnectTimeout` is deprecated; configure connect timeout on `ConnectionConfig.Builder` in applicable versions. See [Apache HttpClient 5 connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html) and [RequestConfig.Builder](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html).

### 21.2. Measuring the Pool Manager in Apache Classic

`PoolingHttpClientConnectionManager` provides `getTotalStats()` and `getStats(HttpRoute)`, returning `PoolStats` with leased, available, pending, and max. Metric publishers can attach bounded gauges by **approved route/partner alias**, avoiding raw arbitrary hostnames/urls.

Example monitoring logic:

```java
PoolStats total = manager.getTotalStats();

int leased = total.getLeased();
int available = total.getAvailable();
int pending = total.getPending();
int max = total.getMax();
```

`PoolStats` comes from `org.apache.hc.core5.pool.PoolStats`. Snapshots are not guaranteed atomic across all stats and do not reveal who holds connections long. Combine with thread dumps, response-close patterns, total request rate, and request duration.

### 21.3. Waiting for a Connection Can Exhaust Servlet Threads

With blocking Apache HC5, a Spring MVC/worker thread waiting for a connection lease **occupies the calling thread**. If 200 servlet threads wait on leases from a 20-slot route pool, the system can suffer both lease timeouts and server request thread exhaustion. Do not blindly increase Tomcat `maxThreads`; measure caller concurrency and upstream response hold.

## 22. Unread/Unclosed Apache Response Bodies Keep Leases Pinned

In low-level Apache Classic APIs, holding `CloseableHttpResponse` without consuming/closing the body prevents the connection from returning to the pool. A safer approach is a **response handler** closing lifecycle per library contract:

```java
ClassicHttpRequest req =
    new HttpGet(
        "https://partner.example.invalid/v1/health");

String body = apache.execute(req, response -> {
    int status = response.getCode();

    if (status != 200) {
        throw new IllegalStateException(
            "Partner response not successful");
    }

    HttpEntity entity = response.getEntity();
    return entity == null
        ? ""
        : EntityUtils.toString(entity);
});
```

`ClassicHttpRequest`, `HttpGet`, `HttpEntity`, and `EntityUtils` require Apache HttpComponents 5 imports; `apache.execute(request, responseHandler)` manages response lifecycle per HC5 Classic API. This example is for **bounded small bodies**; for large files do not use `EntityUtils.toString` to load everything into heap — stream with try-with-resources/bounded consumption inside the callback.

### 22.1. Spring RestClient Can Auto-Release Bodies, Yet Custom Code Can Still Leak

`retrieve().body(MyDto.class)` normally decodes/closes via the Spring request factory, whereas custom `exchange((req,response) -> ...)`, `InputStream` callbacks, or wrappers holding raw responses require explicit consumption/closing. Never assume “Spring always frees every stream for me” once dropping to low-level APIs.

### 22.2. Mishandling Error Bodies Also Pins Connections

An error handler ignoring `4xx/5xx` while keeping references to responses/streams unreleased can fill the pool during a spike of upstream errors. During incidents, check error rates and holders in thread dumps; test 1,000 error responses and assert leased connections return to baseline.

### 22.3. Connection Manager Can Be Closed While the App Uses It

If a shared manager is disposed when a bean reloads/recreates, requests can fail differently than lease timeouts (pool shut down/connection closed). Check lifecycle ownership and bean graphs; never assume every `ResourceAccessException` warrants raising max connections.

## 23. Spring MVC/Servlet: Exhausting Request Worker Threads Before Reaching the HTTP Client

A Spring MVC application on Tomcat/Jetty uses blocking request handling: a servlet worker thread is typically held from controller entry until response return (excluding async dispatch). A controller calling synchronous `RestClient` holds its thread throughout pool lease, connect, read, and decode.

```text
Inbound 200 concurrent HTTP requests
   → ~200 servlet worker threads
      → RestClient execute()
         → Apache pool max per route 20
            → 20 network requests
            → 180 threads may wait for lease
```

Raising Tomcat `maxThreads` to 1,000 while Apache per-route stays at 20 turns 180 waiting threads into 980 waiting threads, increasing heap/stack/GC/context switches without improving downstream throughput.

### 23.1. Signals of Thread Pool Exhaustion

- Tomcat Micrometer metrics `tomcat.threads.busy`, `tomcat.threads.config.max`, request backlog.
- Corresponding Jetty/Undertow executor metrics if using those servlet containers.
- Thread dumps showing many `http-nio-*` threads stuck in `RestClient`/Apache pool lease/JDBC/lock waits.
- Request queue/accept latency climbing before application traces start.
- CPU may look low despite sky-high request latency if threads are mostly WAITING/TIMED_WAITING.
- Partner sees only a few dozen requests/s while clients queue hundreds.

### 23.2. Bounded Concurrency Beats Infinite Threads

Bound concurrent dependency calls with per-partner semaphores/bulkheads, fail fast, or use bounded async queues per contract. Align pool size, servlet max threads, JDBC pool, and per-partner budgets with downstream quotas. If a request makes multiple sequential partner calls, the **whole operation deadline** must include lease wait time.

### 23.3. Java 17 Does Not Have GA Virtual Threads

This lesson targets Java 17. **Virtual threads became GA in Java 21**, so do not base Java 17 guides on `Executors.newVirtualThreadPerTaskExecutor()`. Even after upgrading to Java 21+/compatible Spring Boot support, virtual threads lower blocking thread cost yet **do not add capacity to pools/DBs/upstreams**; bounded admission and timeouts remain mandatory.

## 24. Java 17 HttpClient: Executor Starvation Differs from Apache Pool Lease

`java.net.http.HttpClient` provides `Builder.executor(Executor)` for asynchronous/dependent tasks. If unset, the JDK creates a default executor per client. Java 17's API **does not** expose Apache Classic's `PoolingHttpClientConnectionManager#getTotalStats()` or `RequestConfig#setConnectionRequestTimeout`.

### 24.1. Using sendAsync Without Blocking Immediately

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient jdk = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest req = HttpRequest.newBuilder(
        URI.create(
            "https://partner.example.invalid/v1/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

CompletableFuture<HttpResponse<String>> future =
    jdk.sendAsync(
        req, HttpResponse.BodyHandlers.ofString());
```

`sendAsync` returns a future so the caller need not block a servlet thread on network I/O like sync `send`. Still:
- Task completions/callbacks still require executor/CPU time.
- In-flight operations are not auto-bounded; add bulkheads/rate limiters as needed.
- `HttpRequest.timeout` does not replace external queue/retry/deadline budgets.
- An incomplete `CompletableFuture` may be stuck on the network or in a saturated scheduler/callback, not necessarily a connection pool.
- `BodyHandlers.ofInputStream` differs from `ofString` in response consumption/lifetime: the input stream must be closed after reading.

### 24.2. A Dedicated Executor Can Become the Bottleneck

```java
ExecutorService callbacks = Executors.newFixedThreadPool(4);

HttpClient limited = HttpClient.newBuilder()
    .executor(callbacks)
    .connectTimeout(Duration.ofSeconds(2))
    .build();
```

If callback tasks run long blocking DB/file operations on four threads, future completions and dependent tasks can stall. This configuration illustrates **recognizing starvation**, not a recommendation to give every HttpClient a fixed pool of 4. Do not mix blocking/CPU tasks onto one small executor without sizing capacity. The lifecycle owner must call `callbacks.shutdown()` when the app stops; Java 17 HttpClient has no general `close()` API.

### 24.3. CompletionStage Callbacks Have Execution Policies Too

`thenApply` may run on the thread that completed the stage; `thenApplyAsync` uses `commonPool` unless an executor is supplied. Blocking work inside callbacks can starve the client/task executor or `commonPool`. Use a dedicated bounded executor for blocking callbacks and verify cancellation/error propagation. Never call `.join()` right after `sendAsync` on a WebFlux event loop thinking it is nonblocking.

### 24.4. Java 17 HttpClient send() and InterruptedException

Blocking `send` can be interrupted; the JDK attempts to cancel the HTTP exchange yet does not guarantee the remote side did not receive the request. Never retry a POST after interruption/read timeout without idempotency/reconciliation. `CompletableFuture.orTimeout` or `completeOnTimeout` must not be misread as guaranteed network connection closure; test cancellation and transport lifecycles per JDK provider behavior.

References: [Java 17 HttpClient.Builder.executor](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html), [HttpClient.send/sendAsync](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html).

### 24.5. Spring RestClient on JDK Transport Does Not Use Apache Lease APIs

In a Spring RestClient app, the request factory can be **JDK HttpClient** instead of Apache. Example:

```java
java.net.http.HttpClient transport =
    java.net.http.HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

RestClient rest = RestClient.builder()
    .requestFactory(
        new JdkClientHttpRequestFactory(transport))
    .baseUrl("https://partner.example.invalid")
    .build();
```

`RestClient`/`JdkClientHttpRequestFactory` are from Spring Framework 6.x; `Duration` is from `java.time`. With this request factory, there is no `PoolingHttpClientConnectionManager` to tune `setMaxConnPerRoute` or `setConnectionRequestTimeout` like Apache HC5. When on-call sees `ResourceAccessException`, inspect causes/transport diagnostics and caller executors; **do not attach Apache pool metrics to a bean backed by JDK**. Spring Boot SSL bundle/request factory auto-configuration can change the backend; verify the actual bean in an integration test.

## 25. OkHttp: Dispatcher Queue Differs from ConnectionPool Idle Cache

OkHttp distinguishes:
- `Dispatcher.maxRequests`: concurrency limit for **asynchronous enqueued calls**.
- `Dispatcher.maxRequestsPerHost`: async call limit per hostname.
- `Dispatcher.queuedCallsCount()/runningCallsCount()`: queue and running snapshots.
- `ConnectionPool`: caches **idle** connections for reuse; `maxIdleConnections` is **not** a concurrent requests cap.
- `Call.execute()`: **synchronous** blocking API, not throttled through the async queue like `Call.enqueue()`.

### 25.1. Illustrative Configuration

```java
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;
import java.util.concurrent.TimeUnit;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(64);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
    .dispatcher(dispatcher)
    .callTimeout(5, TimeUnit.SECONDS)
    .connectTimeout(2, TimeUnit.SECONDS)
    .readTimeout(3, TimeUnit.SECONDS)
    .build();
```

Values are illustrative. If 100 async `enqueue()` calls target one host with per-host max 8, most wait in the Dispatcher even if the pool has idle sockets or upstream has spare capacity. Inspect `dispatcher.queuedCallsCount()` and `runningCallsCount()`, not Reactor Netty pool metrics for an OkHttp backend.

### 25.2. Synchronous execute() Can Still Exhaust Caller Threads

`Call.execute()` runs on the caller thread, so 100 servlet threads can block in calls without increasing `Dispatcher.queuedCallsCount()` like async `enqueue()`. Concurrency math must reflect the **actual API invoked**; do not treat async Dispatcher limits as a universal outbound concurrency cap.

### 25.3. Response.close Is Mandatory When Handling Directly

```java
Request req = new Request.Builder()
    .url("https://partner.example.invalid/v1/health")
    .get()
    .build();

try (Response response =
        client.newCall(req).execute()) {

    if (!response.isSuccessful()) {
        throw new IOException(
            "Unexpected HTTP status " + response.code());
    }

    String body = response.body().string();
}
```

In OkHttp, always close `Response`/`ResponseBody` when done, including error/cancel paths, to prevent connection leaks. `body().string()` loads the whole body into memory: use only for small bounded responses; file streaming requires a bounded `InputStream` inside try-with-resources. For `enqueue()`, the `onResponse` callback is responsible for closing the response.

### 25.4. Call Timeout Is Not a Dispatcher Wait Metric

OkHttp `callTimeout` caps the full call lifecycle per implementation, potentially spanning DNS/connect/write/server/read/redirects; **do not assume it equals pool acquire timeout** since OkHttp lacks Reactor's `pendingAcquireTimeout` API. Measure `EventListener` (DNS/connect/connectionAcquired/request/response phases) and Dispatcher queue separately; check exact version/transport semantics.

References: [OkHttp Dispatcher API](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-dispatcher/), [OkHttp connection pooling](https://square.github.io/okhttp/features/connections/), [OkHttp EventListener](https://square.github.io/okhttp/features/events/).

## 26. Quick Comparison of HTTP Clients Under “Thread / Connection Exhaustion”

| Client/layer | Queue or limit | Proper metrics/diagnostics | Common misunderstanding |
|---|---|---|---|
| Reactor Netty WebClient | ConnectionProvider pending acquires, HTTP/2 streams | Pool gauges/timers, event-loop pending tasks | Nonblocking does not mean zero queues |
| Apache HC5 Classic RestClient | Total/per-route pool lease; calling thread waits | PoolStats leased/available/pending/max, thread dumps | Lease timeout ≠ TCP connect timeout |
| JDK HttpClient.send (Java 17) | Caller thread + internal transport capacity | Thread dumps, executor, latency, server-side evidence | No public HC5-style pool stats API |
| JDK HttpClient.sendAsync | Executor/dependent task scheduling + transport | CompletableFuture, executor metrics, transport diagnostics | Blocking async callbacks still starve |
| OkHttp.enqueue | Dispatcher global/per-host async queue | queued/running calls, EventListener | Dispatcher cap differs from idle ConnectionPool |
| OkHttp.execute | Calling thread blocks | Caller thread pool, per-call timing | Async Dispatcher queue misses synchronous waits |
| Spring MVC inbound | Servlet workers | Tomcat/Jetty worker busy/queue, request traces | Adding servlet threads doesn't add upstream connections |
| WebFlux inbound | Event loops + reactive schedulers | Netty event-loop tasks, blocking stacks, scheduler queues | `Mono.block`/JDBC on loop stalls many channels |
| Resilience4j Bulkhead | Concurrent calls/permitted queue | Bulkhead permitted/rejected/pending metrics | Pre-HTTP bulkhead reject is not remote HTTP 503 |
| HTTP/2 peer | Max concurrent streams/flow control | Pending streams, stream/connection metrics | Few sockets does not mean few requests |
| Service mesh/proxy | Connection/stream/upstream circuit limits | Proxy pending/active/retry/overflow metrics | Full app pool may reflect slow downstream proxy |

### 26.1. Spring Cloud OpenFeign/RestTemplate Has No Single Shared Timeout

A Feign client can use JDK, Apache, OkHttp, or load-balanced transport depending on dependencies/config; Spring RestTemplate/RestClient likewise depend on the request factory. When on-call sees `RetryableException`/`ResourceAccessException`, identify the **actual backend** to inspect the right pool/executor metrics. Do not tune `reactor.netty` settings when the service actually runs Apache HC5.

## 27. Thread Starvation from Nested Calls, Circular Waits, and Synchronization

Thread exhaustion can stem from **deadlock/starvation**, not just high load.

### 27.1. Classic Bounded Executor Deadlock

```text
Executor size = 4
Task 1..4 each:
    submit nested task to same executor
    call nestedFuture.get()
All 4 workers now WAITING.
Nested tasks are QUEUED but no worker is free.
```

An executor queue can fill while CPU stays low and upstream receives zero requests. Use thread dumps to spot all workers blocked on `Future.get`/`CountDownLatch.await`/`CompletableFuture.join` in the same executor; increasing the HTTP connection pool will not fix this deadlock.

### 27.2. Lesson for Reactive and Blocking Bridges

Anti-pattern:

```java
Mono<String> dangerous = Mono.fromCallable(() ->
    webClient.get().uri("/health")
        .retrieve().bodyToMono(String.class)
        .block()
).subscribeOn(tinySharedScheduler);
```

Even though `block()` runs off the event loop, many tasks waiting on WebClient network completions can **exhaust the shared worker pool**. If callbacks, filters, or downstream tasks also depend on that pool, starvation occurs. End-to-end nonblocking composition is best; offload only **libraries lacking async APIs**, using bounded admission.

### 27.3. Synchronized Locks Can Stretch Event-Loop Latency

`synchronized(cacheLock)` or `ReentrantLock.lock()` inside `map`/filters can block the event loop when another thread holds the lock during disk/DB calls. Thread dumps expose lock owners and contested monitors; do not blame every WAITING state on a Netty bug.

## 28. Retry Amplification: Every Retry Requests a New Pool Slot

When a partner returns 503/read timeout or pool acquire fails, retry policies generate additional HTTP attempts. Each attempt competes for connections/threads/CPU like regular traffic.

Suppose:
- 100 business operations/s.
- 50% of operations retry once.
- Expect **150 HTTP attempt invocations/s** toward that partner.
- HTTP/1.1 pool has 20 connections, each acquired request holding 200ms on average.

Ideal pool capacity is ~`20/0.2 = 100 attempts/s`. Unless upstream speeds up, backlog grows even though the **original business workload is only 100 operations/s**. Adding retries creates a feedback loop:

```mermaid
flowchart LR
  A["Upstream slow / pool busy"] --> B["Acquire timeout / 503"]
  B --> C["Retry scheduled"]
  C --> D["More attempt QPS"]
  D --> E["Connection pool + executor pressure"]
  E --> B
```

### 28.1. Safe Retries During Incidents

- Separate `retry_scheduled` from `retry_executed`; caller cancellation during backoff can prevent the extra attempt.
- Retry only classified transient/eligible errors; never blindly retry `pool_acquire_timeout` when local queues are saturated.
- Exponential backoff + jitter and partner-aware retry budgets; honor 429 `Retry-After`.
- Check **overall deadline** before each retry so attempts are never sent after the caller timed out.
- Place RateLimiter/Bulkhead at the right layer (attempts if quotas are per HTTP request).
- Audit nested HTTP client/proxy/mesh retries; check beyond `@Retry` in service code.
- Side-effecting POSTs need idempotency keys/replayable bodies/reconciliation, not “retry on timeout.”
- CircuitBreaker does not replace sizing pools/executors; classify local saturation separately from upstream unavailability.

### 28.2. 503 from Your Service Differs from 503 from a Partner

A service can return **HTTP 503 to inbound callers** due to its own Bulkhead/overload without making any outbound HTTP request; that is application load shedding. Telemetry should mark `local_admission_rejected` separately from `upstream_503`. Otherwise on-call will falsely escalate an incident to the partner.

## 29. Choose Concurrency Limits by Dependency and Workload Type

An integration system may require distinct policies:

| Dependency | Characteristics | Preferred bounds |
|---|---|---|
| Catalog GET | Read-only, fast, HTTP/2 | Concurrent streams + request QPS, caching |
| Billing POST | Side effects, tight partner quota | Strict per-operation Bulkhead + idempotency |
| File export | Long streaming, large responses | Separate pool/concurrency, read idle timeout |
| Legacy JDBC/JPA | Blocking, fixed DB pool | Dedicated boundedElastic/executor + DB capacity |
| OAuth token endpoint | Shared auth dependency | Dedicated HTTP client/token cache, prevent recursive starvation |

Never set a global permit=1000 across all partners assuming every downstream handles it. Limits must stay below each service's **real capacity and quota**, reserving headroom for health checks/circuit recovery and backup dependencies.

### 29.1. Reactor flatMap Concurrency Is Useful but Not a Global Bulkhead

```java
Flux<PriceDto> results =
    Flux.fromIterable(productIds)
        .flatMap(
            id -> priceWebClient.get()
                .uri("/v1/prices/{id}", id)
                .retrieve()
                .bodyToMono(PriceDto.class),
            8 // at most 8 inner subscriptions for THIS outer flux
        );
```

`flatMap(...,8)` caps **inner concurrency for one subscription/chain**. If 100 inbound callers each launch such a Flux, total concurrent inner calls can reach 800. To protect the **entire client/partner**, apply a shared Bulkhead/RateLimiter/connection policy at the service layer. Keep `productIds` bounded and avoid unbounded prefetch/buffering.

### 29.2. Backpressure Is Not Request Admission at Every Boundary

Reactive backpressure throttles demand across publisher operators, yet a remote HTTP server that received a request can keep sending data or committing side effects. Never mistake backpressure for a network quota; enforce bounded concurrency and proper cancellation/timeouts, especially on POSTs.

## 30. Size Pools and Timeouts from SLOs, Not Naive “CPU × N”

A sizing workflow:
1. Determine **expected per-dependency QPS** including retry amplification/fan-out.
2. Measure connection/stream hold-time distribution under representative load.
3. Determine server/provider max connections/streams, rate limits, and TCP/TLS overhead.
4. Use Little's Law to estimate average concurrency, then load-test bursts/p95/p99.
5. Configure bounded pending queues and timeouts **shorter than remaining operation deadlines**.
6. Configure HTTP response/handshake/connect timeouts separately.
7. Cap caller concurrency via shared Bulkheads where needed.
8. Monitor pool active/idle/pending/rejections, downstream throughput, queue wait, CPU/memory/FDs.
9. Run fault-injection tests: 429/503/slow body/cancel and upstream pauses.
10. Verify before/after operation SLOs; never trade a timeout error for soaring p99.

### 30.1. Quantifying Ideal Queue Wait

A pool of 10 HTTP/1.1 connections where each request holds 200ms: in a sudden burst of 30 simultaneous requests with uniform ideal service, the first 10 enter immediately, the next 10 wait ~200ms, and the last 10 wait ~400ms. With `pendingAcquireTimeout=250ms`, part of the final batch times out **before being sent**. This simplified model builds intuition; server processing variance, retries, and FIFO/LIFO leasing affect real ordering.

### 30.2. Short Timeouts Do Not Create Capacity

Setting `pendingAcquireTimeout=10ms` cuts wait memory/latency yet fails legitimate bursts. Setting 10s improves last-request completion chance yet violates a 2s client deadline. **Policies must align with end-to-end SLOs and queueing behavior.**

## 31. Kubernetes and OS: CPU, Memory, Threads, File Descriptors, and Ephemeral Ports

An application can look “thread-starved” due to resource limits/throttling:

| Resource | Symptom | Evidence |
|---|---|---|
| Container CPU throttling | Event loops/callbacks rarely scheduled | Container CPU throttled periods, cgroup stats, CPU pressure |
| Heap/GC pauses | Many channels slow simultaneously, throughput drops | JFR/GC pause metrics |
| Native thread limit | `unable to create native thread`, executor fails to spawn | JVM thread count, `pids.max`/OS limits |
| File descriptor limit | `Too many open files`, connect/accept failures | `/proc/<pid>/fd`, `ulimit -n` |
| Ephemeral port exhaustion | Outbound connect failures/`EADDRNOTAVAIL` | Socket states/TIME_WAIT/port range |
| Direct buffer memory | Netty memory pressure/OOM/cancellations | ByteBuf allocator metrics, JVM native memory |
| Node network limits | High SYN retries or packet loss | OS TCP stats, network policies, proxy telemetry |
| DNS delays | Requests stall before connect | DNS resolver metrics/traces |
| Upstream saturation | Response hold rises; pool active=max | HTTP server/proxy p95/p99 and 429/503 |

Do not conclude “CPU is only 20%” means the event loop is healthy: average CPU across cores can be low while one loop thread spins CPU-bound or the container hits CFS quota throttling. Conversely, high `pending.tasks` can reflect CPU throttling, GC, or blocking calls; correlate multiple signals.

### 31.1. Do Not Multiply Event-Loop Threads from Misread CPU Visibility

Container runtimes may report processor counts affected by cgroups and JDK/Netty versions. Reactor Netty `LoopResources`/`ioWorkerCount` affects every transport sharing those resources; never crank event-loop threads to hundreds just because queues grow. Inspect container CPU limits, allocation, and policies before tuning. **Event loops dislike blocking**; adding more loops only temporarily hides the root cause.

### 31.2. Do Not Forget Leaks Outside the Pool

Creating an HTTP client or Netty provider **per request** spawns endless pools/threads/FDs. Each tiny pool's metrics may never hit `active=max`, while total OS connections exceed limits. Audit singleton/shared client lifecycles and connection provider instance counts, not just one pool name.

## 32. Thread Dumps, JFR, and BlockHound: Pinpointing the Real Bottleneck

### 32.1. JDK Thread Dump

In an authorized environment, Java 17 `jcmd` captures thread dumps:

```bash
# PID 1234 is an example only; never run blindly on unfamiliar hosts.
jcmd 1234 Thread.print -l
```

Look for:
- `reactor-http-nio-*` or custom Netty event-loop threads inside `Thread.sleep`/JDBC/`Future.get`/locks.
- `http-nio-*-exec-*` servlet workers WAITING at Apache pool lease.
- `boundedElastic-*` threads busy on I/O with queued work rising.
- `ForkJoinPool.commonPool-*` threads blocked inside callbacks.
- Cyclic nested dependencies/executor deadlocks.
- Thread counts growing over time due to per-request client/scheduler creation.

One thread dump is a single snapshot; capture 2–3 dumps shortly apart to see whether stacks progress. Under high production load, prefer existing observability tools and control permissions/overhead of taking dumps.

### 32.2. JFR for Scheduling, Parks, Sockets, and CPU

Java Flight Recorder captures `ThreadPark`, `JavaMonitorEnter`, socket events, allocations, GC, and CPU samples per profile. **Illustrative** command only for authorized operators:

```bash
jcmd 1234 JFR.start name=outbound-incident settings=profile duration=60s filename=/tmp/outbound-incident.jfr
```

JFR recordings can contain method/class names, network hosts, and sensitive operational data; `.jfr` files need access controls and retention/cleanup. Sampling carries overhead depending on workload/JDK; never replace continuous request/pool metrics with JFR. For CPU throttling incidents, correlate JFR with container CPU metrics.

### 32.3. BlockHound in Tests, Not Blindly in Production

BlockHound instruments blocking operations and throws `BlockingOperationError` on threads marked `NonBlocking`. It is valuable for testing WebFlux paths, yet:
- Requires compatible dependencies/setup for JDK/Reactor/ByteBuddy, sometimes JVM instrumentation flags.
- Does not guarantee catching every blocking API, native/network call, or CPU-bound computation.
- May require controlled allowlists for framework libraries, but never allowlist app JDBC/`block()` calls.
- Global instrumentation can affect the test suite; prefer isolated forks when setup requires.
- Never deploy BlockHound in production solely because of a test without evaluating overhead/support.

### 32.4. When Shell/JFR Access Is Unavailable

Use Micrometer Reactor Netty pool metrics, authorized Actuator endpoints, traces/exception causes, HTTP stub counts, and sanitized logs. Never ask operators to weaken security controls to grab dumps. Never upload raw thread dumps/JFR files containing secrets to public tickets.

## 33. Observability: Instrument Every Layer of a Request

```text
Business operation started
  → executor / scheduler queue wait
  → bulkhead permit wait
  → HTTP client pool pending acquire
  → (DNS / connect / TLS if new)
  → HTTP request sent
  → HTTP response headers
  → body read/decode/validate
  → connection returned
Business operation final outcome
```

When an operation fails pre-send due to pool pending, **no outbound HTTP status exists**. Record `operation.outcome=local_capacity_rejected` and `error_type=pool_acquire_timeout` per policy; never fabricate `http.response.status_code=503`.

### 33.1. Bounded Metric Tags

| Metric | Low-cardinality tags | Avoid |
|---|---|---|
| `integration.operation.duration` | partner, operation, outcome | orderId, customerId |
| `integration.operation.total` | partner, outcome enum | arbitrary URL/query |
| `reactor.netty.connection.provider.*` | approved pool name, known destination | attacker-controlled host |
| `integration.pool.acquire.errors` | partner, error_type enum | exception.getMessage() |
| `integration.scheduler.rejected` | scheduler alias, work_type | raw user ID |
| `integration.retry.executed` | partner, retry policy | traceId in label |
| `http.client.requests` | URI template, method, status/outcome | raw full URL, bearer token |
| `tomcat.threads.busy` | connector alias | per-request identifiers |
| `reactor.netty.eventloop.pending.tasks` | loop group name | per-task ID |

Traces/spans can hold correlation IDs as sensitive metadata with access controls and sampling, yet **never** use sampled trace span counts as a business SLO denominator. With HTTP/2, include stream metrics if supported by runtime.

### 33.2. Dashboards Should Have Three Correlated Rows

**Row 1 — user impact:** operation throughput, final success/failure, p50/p95/p99, cancels/timeouts.

**Row 2 — HTTP client resources:** active/idle/max/pending connections, pending acquire p95/p99, rejections, HTTP attempt error classes, HTTP/2 stream pending.

**Row 3 — compute/downstream:** event-loop pending tasks, scheduler queue/active/rejected threads, busy servlet workers, CPU throttling, GC, FDs, upstream 429/503, and response duration.

Looking only at `http.client.requests` or a `maxConnections` snapshot is insufficient to find root causes.

## 34. Sample PromQL: Observing Pools and Event Loops Without Turning Gauges Into Rates

Assuming Spring Boot/Micrometer Prometheus exporter exposes **verified names** similar to these (Micrometer dots typically become underscores; exact names/labels vary by version):

```text
reactor_netty_connection_provider_active_connections
reactor_netty_connection_provider_max_connections
reactor_netty_connection_provider_pending_connections
reactor_netty_connection_provider_pending_connections_time_seconds_bucket
reactor_netty_eventloop_pending_tasks
http_client_requests_seconds_count
```

### 34.1. Pool Utilization Ratio

```promql
sum by (name) (
  reactor_netty_connection_provider_active_connections
)
/
sum by (name) (
  reactor_netty_connection_provider_max_connections
)
```

Valid only when grouping by `name` does not merge pools with distinct scopes/remotes; in multi-instance deployments, preserve `instance/pod` or aggregate logically. A ratio > 1 caused by missing aggregation labels does not prove real oversubscription.

### 34.2. Pending Queue per Pool

```promql
sum by (name, instance) (
  reactor_netty_connection_provider_pending_connections
)
```

This is a **current gauge**; never apply `rate(pending_connections[5m])` as if it were a counter. Under short bursts, scraped gauges miss spikes; pair with rejection counters and pending latency histograms.

### 34.3. p95 Pool Acquire Wait

If the exporter configures histograms/buckets for the pending timer:

```promql
histogram_quantile(
  0.95,
  sum by (le, name) (
    rate(
      reactor_netty_connection_provider_pending_connections_time_seconds_bucket[5m]
    )
  )
)
```

Histogram names depend on metric/exporter; **never assume** `_bucket` exists unless percentile histograms/SLO buckets are enabled. Also account for timed-out attempts not entering completed latency measurements depending on instrumentation; track rejects/timeouts separately.

### 34.4. Event-Loop Backlog

```promql
max by (instance, name) (
  reactor_netty_eventloop_pending_tasks
)
```

This is also a **gauge** and does not prove thread blocking without thread dumps/JFR. Distinguish a “stuck” event loop from high CPU/GC/OS throttling using complementary signals.

### 34.5. A Warning Alone Is Not an Incident

Examples:
- `pending > 0` during a 100ms burst: can be normal.
- `pending > 0` sustained for 5 minutes with acquire p99 > deadline: severe.
- `active≈max` while `pending=0` and p99 is steady: pool is efficiently utilized.
- `eventloop.pending.tasks` climbs alongside CPU throttling: inspect container resources before growing pools.
- `tomcat.threads.busy≈max` alongside rising Apache pending: dependency waits are likely holding servlet workers.

Alert thresholds need minimum traffic gates, sustained windows, and business impact; never fire global warnings on an arbitrary single count.

## 35. Triage Workflow: Identify “What Is Missing” Before Changing Config

```mermaid
flowchart TD
  A["Alert: outbound timeout / high p99"] --> B["Record business impact + exception class"]
  B --> C{"HTTP response from partner?"}
  C -->|No| D{"Pool acquire failure?"}
  C -->|Yes| E["Upstream status, response/body latency"]
  D -->|Yes| F["Pool active/idle/pending, pending time"]
  D -->|No| G["Executor, connect/TLS, event loop, cancellation"]
  F --> H{"Event-loop backlog/stuck threads?"}
  H -->|Yes| I["Block()/JDBC/locks, CPU throttling, GC"]
  H -->|No| J["Upstream response hold, body cleanup, capacity limits"]
  E --> J
  G --> I
  I --> K["Safely remove blocking or offload with bounds"]
  J --> L["Bound concurrency, body lifecycle, timeout/retry budget"]
  K --> M["Validate with controlled load/fault injection"]
  L --> M
  M --> N["Confirm SLO + pending + resource metrics recover"]
```

### 35.1. Minimum Data to Collect Before Mitigation

- UTC timestamp, app version/config rollout, JVM/Netty/Apache versions, affected pods.
- Business operation final outcomes/latency, inbound QPS, outbound attempt QPS.
- Pool provider name, route/remote scope, active/idle/max/pending/pending latency.
- Event-loop pending tasks, thread names/dumps (within authorized bounds).
- Servlet/Executor/BoundedElastic active/queue/rejections.
- Upstream 429/503/response p95/p99, HTTP version, streaming patterns.
- Connection pool owner/lifecycle, response body close codepaths.
- Retry config max attempts/budget/backoff/deadline.
- CPU throttling, GC, memory, native thread/file descriptor/port counts.
- Security-sensitive redaction: never log auth/cookies/raw PII URLs.

**Do not rush to enlarge pools or restart Pods before capturing a baseline to compare after changes.**

## 36. Incident Case A: Streaming Body Held, Pool Looks Too Small

**Symptoms:**
- WebClient HTTP/1.1 pool has 20 connections.
- Partner returns `200 OK` headers quickly, yet all 20 connections remain continuously active.
- `pending.connections` climbs, followed by acquire timeouts.
- 20 users download large files; a few cancel, yet active count drops slowly.

**Hypothesis:** the app uses `exchangeToFlux`/raw `DataBuffer` for file streaming without properly consuming/releasing buffers/responses, or streaming genuinely runs slowly at downstream consumer speed. The pool keeps connections held until streams complete/cancel/clean up.

### 36.1. Evidence to Collect

1. Partner p99 response **headers** vs p99 **body completion**; never measure TTFB alone.
2. Pool active/idle/pending and count of live streaming subscriptions.
3. `DataBuffer`/Netty `ByteBuf` allocations, direct memory/heap, leak detection.
4. On caller disconnect, does the subscriber cancel and close/release the connection?
5. Do error/`4xx/5xx` branches in response handlers skip releasing the body?
6. Do long streams share the same provider as short GETs?
7. Are `maxInMemorySize`/max payload policies and file download size/throughput limits in place?

### 36.2. Safe Load Reduction and Proper Fix

- Fix pipelines to consume, discard, and release bodies per Spring contract.
- Return `Flux<DataBuffer>` or stream with proper lifecycle instead of buffering whole files into `byte[]`.
- Ensure cancellations/timeouts terminate subscriptions and release connections.
- Isolate concurrency/pool policies for long-lived streaming where needed.
- Enforce bounded per-client streaming concurrency, deadlines, and idle timeouts.
- Test 1,000 downloads/errors/cancellations and verify active/pending/direct memory return to baseline.
- **Never** just raise `maxConnections` from 20 to 500, which hides leaks and increases memory/FD pressure.

### 36.3. What Must Look Right After the Fix

- Connection hold duration distribution drops to expected streaming duration.
- Pending acquire p99 and timeout counts fall.
- Short-call API p95/p99 recovers.
- Direct memory/FD usage stays steady across repeated test rounds.
- Cancellations leave zero active requests lingering past policy bounds.

## 37. Incident Case B: Blocking the Event Loop with JDBC Inside WebClient map

**Symptom:** after a refactor, CPU is unremarkably normal yet `reactor.netty.eventloop.pending.tasks` climbs, many outbound responses complete late, and pool pending begins climbing too. Thread dumps show `reactor-http-nio-2` inside a JDBC driver or `Thread.sleep`.

**Buggy code pattern:**

```java
return webClient.get()
    .uri("/v1/prices")
    .retrieve()
    .bodyToMono(PriceDto.class)
    .map(price -> blockingRepository.save(price));
```

Without `publishOn` or offloading around `blockingRepository.save`, the callback can execute directly on the Netty event loop.

### 37.1. Fixing Within the Same Operation Lifecycle

```java
return webClient.get()
    .uri("/v1/prices")
    .retrieve()
    .bodyToMono(PriceDto.class)
    .flatMap(price ->
        Mono.fromCallable(() ->
                blockingRepository.save(price))
            .subscribeOn(Schedulers.boundedElastic()));
```

Result:
- Netty event loop no longer waits for JDBC `save`.
- JDBC still consumes a blocking thread and DB connection; **if the DB pool has 10 connections and boundedElastic holds 100 tasks**, queuing/timeouts still happen.
- Enforce DB timeouts, bounded concurrency, transaction isolation, idempotency, and completion/error propagation.
- Long-term optimization may adopt async/reactive DB access if compatible with business/transaction contracts.

### 37.2. Regression Prevention Tests

- Check `Schedulers.isInNonBlockingThread()` inside the blocking adapter if asserting it does **not** run on a NonBlocking thread.
- Run BlockHound integration tests in processes supporting instrumentation.
- Fire concurrent HTTP requests at a local server and measure event-loop responsiveness while simulating JDBC latency.
- Assert business operation p95 and pool pending stay below thresholds after the fix.
- Never pass tests by disabling BlockHound or moving everything onto an unbounded-queue executor.

## 38. Incident Case C: Apache Route Pool of 10 Leaves 200 Servlet Threads Waiting

**Configuration:**

```text
Spring MVC Tomcat maxThreads = 200
Apache HttpClient 5 maxConnTotal = 100
Apache maxConnPerRoute = 10
Connection lease timeout = 3 seconds
Partner p95 response duration = 1.5 seconds
Inbound burst = 180 requests at once
```

If each inbound request calls the same partner once:
- At most 10 HTTP/1.1 connections/requests run concurrently on that route.
- Many remaining servlet threads wait on Apache leases.
- Pool `getStats(route).getPending()` climbs.
- Tomcat `threads.busy` nears max.
- Some callers lease-time out **before sending HTTP**, while the partner never sees 180 concurrent requests.

### 38.1. Diagnose Before Adding Threads

Verify proxy routes/`HttpRoute`, connection reuse, response body release, and actual latency. The bottleneck may indeed be `maxConnPerRoute=10`, yet raising it to 100 is justified only if the partner has capacity and user deadlines/FDs/concurrency hold.

### 38.2. Mitigation Ordered by Risk

1. Add admission control/bulkheads so 200 threads do not pile up waiting at once.
2. Check throughput/response hold and verify body cleanup.
3. Optimize partner response latency/timeouts if applicable.
4. Increase per-route cap **slightly, via canary** if partner quotas allow.
5. Run a load test with 180 simultaneous requests, tracking pending/leased/Servlet busy.
6. Adopt async MVC/composition if workloads fit, without shifting failures from servlet queues onto a shared unbounded executor.

**Never** raise Tomcat threads, Apache connections, and retry attempts simultaneously and claim a single root cause was fixed.

## 39. Incident Case D: Retries Exhaust the Pool Even When Downstream Only Slowed Slightly

**Model:**

```text
100 operations/s
↓
50% first-attempt timeout
↓
retry once immediately without jitter
↓
150 HTTP attempt invocations/s
↓
pool capacity ~100/s
↓
pending grows, local acquire failures
↓
more retries, request spikes, errors
```

### 39.1. Telemetry Clues

- Operation QPS stays nearly flat while HTTP attempt QPS surges.
- `retry.scheduled/executed` climbs in lockstep with `pending.connections`.
- Upstream 429/503/latency climbs, or only local pool acquire timeouts occur while upstream remains fast.
- Final business success initially dips slightly while p99 breaches deadlines.
- Pool active/max stays pinned high while cancellations/timeouts rise.
- Stacked Feign/Apache/mesh retries multiply network sends.

### 39.2. Remediation

Reduce/disable unsafe retries per change plan, enable bounded retry budgets, exponential backoff+jitter, honor 429 Retry-After, and apply rate limiters to **actual attempt traffic**. On HTTP 503 due to upstream overload, reducing load usually restores health faster than adding connections. POST side effects require idempotency; pre-HTTP pool acquire failures differ from read timeouts after a POST that may have committed.

## 40. Real Integration Test: One Pool Connection Held, Second Request Hits Acquire Timeout

This sample uses a **local Reactor Netty HttpServer** that never returns a body for `/hold`, keeping one client connection acquired. The test exercises real TCP loopback + `ConnectionProvider` rather than mocking `WebClient.exchangeFunction`.

```java
@Test
void secondRequestTimesOutWaitingForPoolLease() {
    CountDownLatch firstReceived =
        new CountDownLatch(1);
    AtomicInteger serverRequests =
        new AtomicInteger();

    DisposableServer server = HttpServer.create()
        .host("127.0.0.1")
        .port(0)
        .handle((req, res) -> {
            serverRequests.incrementAndGet();
            firstReceived.countDown();

            // Server keeps response open without emitting data.
            return res.sendString(
                Mono.<String>never()).then();
        })
        .bindNow();

    ConnectionProvider provider =
        ConnectionProvider.builder("pool-test")
            .maxConnections(1)
            .pendingAcquireMaxCount(1)
            .pendingAcquireTimeout(
                Duration.ofMillis(200))
            .build();

    HttpClient netty =
        HttpClient.create(provider)
            .responseTimeout(
                Duration.ofSeconds(10));

    WebClient web = WebClient.builder()
        .baseUrl(
            "http://127.0.0.1:" + server.port())
        .clientConnector(
            new ReactorClientHttpConnector(netty))
        .build();

    Disposable held = null;

    try {
        held = web.get()
            .uri("/hold")
            .retrieve()
            .bodyToMono(String.class)
            .subscribe(
                ignored -> {},
                error -> {});

        assertTrue(
            firstReceived.await(
                3, TimeUnit.SECONDS));

        Mono<String> second = web.get()
            .uri("/hold")
            .retrieve()
            .bodyToMono(String.class);

        StepVerifier.create(second)
            .expectErrorMatches(
                error -> isPoolAcquireFailure(error))
            .verify(Duration.ofSeconds(3));

        assertEquals(
            1, serverRequests.get());

    } finally {
        if (held != null) {
            held.dispose();
        }

        provider.disposeLater()
            .block(Duration.ofSeconds(3));
        server.disposeNow();
    }
}
```

Imports include `reactor.netty.http.server.HttpServer`, `reactor.netty.DisposableServer`, `reactor.netty.resources.ConnectionProvider`, `reactor.netty.http.client.HttpClient`, Spring `ReactorClientHttpConnector`/`WebClient`, `StepVerifier`, Reactor `Disposable`/`Mono`, and Java `CountDownLatch`/`AtomicInteger`/`Duration`/`TimeUnit`. `isPoolAcquireFailure(Throwable)` is a **test-implemented helper**: unwrap `WebClientRequestException` and its causes, matching typed timeout/acquire exceptions per exact Netty/pool version without matching literal message text.

**Crucial test invariants:**
- `firstReceived.await` confirms the server received the first request **before** issuing the second, guaranteeing the pool slot is held.
- `maxConnections=1`, `pendingAcquireTimeout=200ms`; the second request must fail **before reaching the server**.
- `serverRequests==1` proves no second outbound HTTP call was sent.
- Tests have deadlines; never use `Thread.sleep` on a Netty event loop.
- `held.dispose()` and provider/server cleanup live inside `finally`.
- `.block(...)` cleanup runs only on the **JUnit test thread**, never in production reactive handlers.
- Under CI contention, raise latch/test timeouts with bounds or verify exact server state; never assert exact milliseconds.

### 40.1. Pool Cause-Chain Helper Instead of Arbitrary Text Matching

```java
static boolean isPoolAcquireFailure(Throwable error) {
    Throwable current = error;

    for (int depth = 0;
         current != null && depth < 24;
         depth++, current = current.getCause()) {

        String name =
            current.getClass().getSimpleName();

        if (name.contains("PoolAcquire")
                || name.contains("PendingAcquire")) {
            return true;
        }
    }
    return false;
}
```

This is an illustrative **test compatibility helper**, not a production classifier since class simple names differ across versions. In production, prefer exact known exception types and normalized error categories; log sanitized cause classes, never raw messages. If backend/version changes exception wrappers, update the predicate for that dependency rather than loosening the test to `expectError()` on any failure.

### 40.2. Control Case: Raising Lease Timeout Does Not Make the Server Reply Faster

If the first response stays open forever, giving the second a 5s pending timeout merely makes it wait longer before failing unless the first client cancels/disposes sooner. Another test can release the first response via `Sinks.One<String>` and assert the second completes before its deadline — **distinguishing healthy pooling mechanics** from network failures.

### 40.3. Testing Queue Full Separately from Acquire Timeout

With `maxConnections=1`, `pendingAcquireMaxCount=1`:
- First request holds the connection.
- Second request is queued.
- Third can be rejected **immediately** because the pending queue is full.

Do not assert identical exception/timing patterns for the second and third requests. Count server requests; until the first is released, the server still sees only one request. This test differs from connect-timeout tests because the HTTP server is reachable.

## 41. Testing Blocked Event Loops and boundedElastic Offloading

A simple Reactor core test catches blocking terminal operators on a nonblocking scheduler:

```java
@Test
void blockOnParallelSchedulerIsRejected() {
    Mono<Long> incorrect =
        Mono.fromCallable(() ->
            Mono.delay(Duration.ofSeconds(1))
                .block()
        ).subscribeOn(Schedulers.parallel());

    StepVerifier.create(incorrect)
        .expectError(IllegalStateException.class)
        .verify(Duration.ofSeconds(3));
}
```

`Schedulers.parallel()` is marked NonBlocking by Reactor. This test proves terminal `block()` is rejected on marked schedulers; it **does not replace** Netty event-loop integration tests or BlockHound tests for JDBC/`Thread.sleep`.

### 41.1. Test Proving the Blocking Adapter Is Offloaded

```java
@Test
void blockingCallableRunsOutsideNonBlockingScheduler() {
    Mono<Boolean> offloaded =
        Mono.fromCallable(() ->
                Schedulers.isInNonBlockingThread())
            .subscribeOn(Schedulers.boundedElastic());

    StepVerifier.create(offloaded)
        .expectNext(false)
        .verifyComplete();
}
```

This test verifies only the thread marker; it does not prove DB pool/CPU/throughput are tuned. To verify release/timeouts, use a fake blocking API with latches and bounded deadlines, and test 100 concurrent subscribers against the dedicated scheduler/Bulkhead.

### 41.2. Environment-Appropriate BlockHound Testing

An extra integration test can install BlockHound before scheduler initialization and intentionally run `Thread.sleep` on a Reactor NonBlocking thread, expecting `BlockingOperationError`. Across Java 17/21 + Reactor/ByteBuddy, instrumentation compatibility/flags vary; use an isolated test JVM so global suite instrumentation is unaffected. **Never** enable a process-wide agent across all production Pods without evaluation.

### 41.3. Verify WebClient Cancellation Drops Active/Pending

Test an HTTP stub streaming a slow body, cancel via `StepVerifier.thenCancel`, and monitor pool metrics for eventual consistency. Assert the connection/provider does not hold the request forever and stops retrying after cancel. Do not assert `active=0` **in the exact microsecond** after cancellation because network cleanup is asynchronous; use a bounded polling deadline instead of sleeping on the event loop.

### 41.4. Using MockWebServer to Test Apache HC5/RestClient and OkHttp

Beyond local Reactor Netty `HttpServer` in section 40, **OkHttp MockWebServer** with a `Dispatcher` test fixture can hold an HTTP/1.1 response until signaled by the test thread. This verifies real Apache HC5 connection leases or OkHttp call queues without hitting production partners.

```java
CountDownLatch requestArrived = new CountDownLatch(1);
CountDownLatch allowResponse = new CountDownLatch(1);

MockWebServer server = new MockWebServer();

server.setDispatcher(
    new okhttp3.mockwebserver.Dispatcher() {
        @Override
        public MockResponse dispatch(
                RecordedRequest request)
                throws InterruptedException {

            requestArrived.countDown();

            // Blocks ONLY THE MOCK TEST SERVER THREAD,
            // never the app's Netty event loop.
            allowResponse.await(
                5, TimeUnit.SECONDS);

            return new MockResponse()
                .setResponseCode(200)
                .setBody("ok");
        }
    });

server.start();

// In the test body:
// 1. Initialize RestClient with Apache maxConnPerRoute=1.
// 2. Send request #1 on another test executor.
// 3. assertTrue(requestArrived.await(...)).
// 4. Send request #2, assert lease timeout.
// 5. Assert server.getRequestCount()==1 before release.
// 6. finally allowResponse.countDown(),
//    close Apache/MockWebServer/executors.
```

`MockWebServer`, `MockResponse`, and `RecordedRequest` here correspond to **MockWebServer 4.x**; OkHttp 5 changes packaging/test APIs. Write real `try/finally` cleanup in test fixtures — the commented steps above are an **integration test skeleton**, not a standalone compilable method. Never confuse `okhttp3.mockwebserver.Dispatcher` (the **test server**) with `okhttp3.Dispatcher` (the **OkHttp client**); they govern completely opposite ends.

To directly test OkHttp's async queue, use `OkHttpClient.Builder.dispatcher(...)`, `Call.enqueue(...)`, and inspect `queuedCallsCount`/`runningCallsCount` while the test server intentionally holds responses. For synchronous `execute()`, observe the caller thread pool instead of drawing conclusions from the async queue. Always close `Response` in callbacks and clean up clients/HTTP stubs per version.


## 42. Test Matrix for Pool and Thread Failure Modes

| ID | Test scenario | Expected evidence | Wrong conclusions to avoid |
|---|---|---|---|
| POOL-01 | One active connection, second waits then times out | Pending metric climbs; stub sees only first request | Not upstream HTTP 503 |
| POOL-02 | Pending queue max=1, third arrives | Third rejected early; no third stub request | Queue full differs from pending timeout |
| POOL-03 | First response completes, second pending | Second acquires lease after release | Not TCP routing |
| POOL-04 | Slow upstream response | Active hold time/pending↑, response p99↑ | Growing pool does not fix upstream |
| POOL-05 | 100 HTTP 500 error bodies unconsumed in custom handler | Leased connections may not return | Needs response release |
| POOL-06 | 1000 small 200 responses consumed | Active/pending return to baseline | No leak |
| POOL-07 | Cancel streaming response | Connection released/closed per contract | Do not assume synchronous immediate release |
| POOL-08 | SSE stream shared with short GET | GET pends while SSE occupies slots | Separate policies by traffic type |
| POOL-09 | 2 clients accidentally create 2 providers | Metrics/total FDs climb | Check client lifecycle |
| POOL-10 | Pool disposed while requests active | Defined shutdown/rejection behavior | Not a DNS issue |
| POOL-11 | HTTP/2 server max streams reached | Pending streams, few TCP sockets | Stream capacity differs from connections |
| POOL-12 | Connection pool configured yet builder overwritten | Target pool metrics = 0 | Actual connector ignores provider |
| LOOP-01 | `block()` on marked Reactor thread | `IllegalStateException` | Not an HTTP response |
| LOOP-02 | `Thread.sleep` in Netty callback | Loop stalls; BlockHound/thread dump evidence | Not solved by socket pool |
| LOOP-03 | JDBC blocking in WebClient `map` | Event-loop pending tasks↑ | Offload right stage |
| LOOP-04 | JDBC offloaded to boundedElastic | Loop responsive, blocking queue observable | Offloading doesn't expand DB capacity |
| LOOP-05 | CPU-bound body parser on event loop | High task latency/CPU, no Thread.sleep stack | Not always a blocking syscall |
| LOOP-06 | Long GC pause | Latency spikes + JFR GC evidence | Don't blame individual callbacks |
| LOOP-07 | Container CPU throttling | Event-loop pending↑ + throttled periods | Do not blindly raise event loops |
| THREAD-01 | Tomcat 200 workers, Apache route 10 | Many servlets WAITING on lease | Raising servlet threads doesn't raise route cap |
| THREAD-02 | Fixed executor 4 tasks wait nested futures | No progress; nested tasks queued | Executor deadlock/starvation |
| THREAD-03 | JDK sendAsync callback blocks executor | Futures/callbacks lag, executor queue↑ | Not Apache lease |
| THREAD-04 | OkHttp.enqueue per-host limit 8 | Dispatcher queued↑ | Not idle connection pool shortage |
| THREAD-05 | OkHttp.execute synchronous | Caller threads blocked, async queue may be 0 | Async Dispatcher doesn't throttle sync calls similarly |
| THREAD-06 | Too many native threads | JVM OS/pids error | Not HTTP 429 |
| THREAD-07 | FD exhaustion | Too many open files; connect failures | Don't just raise maxConnections |
| RETRY-01 | Pool acquire timeout triggers immediate retry | Attempts/s and pending↑ | Local retry storm |
| RETRY-02 | Cancel during retry backoff | No next attempt executed | Scheduled differs from executed |
| RETRY-03 | HTTP 429 Retry-After | Delay within deadline | Not blind retry |
| RETRY-04 | POST read timeout after request send | Unknown remote outcome | Do not auto-retry |
| REACTIVE-01 | Cold Mono never subscribed | 0 HTTP requests | Don't measure network on Mono assembly |
| REACTIVE-02 | Same Mono subscribed twice | Often 2 HTTP calls | Subscription semantics |
| REACTIVE-03 | bodyToMono decode error after 200 | HTTP attempt succeeded, op failed | Don't rely on HTTP status alone |
| REACTIVE-04 | DataBuffer manually discarded | Must release owned pooled buffer | Avoid double release |
| HTTP2-01 | Two TCP connections serve 100 streams | Stream metrics/capacity | 2 sockets ≠ 2 HTTP requests |
| HTTP2-02 | Flow-control blocked reader | Stream hold↑, other streams may suffer | Check bytes/read demand |
| SECURITY-01 | Arbitrary URL creates many pool keys | High cardinality/FDs risk | SSRF and bounded destination policy |
| SECURITY-02 | TLS/proxy change rebuilds connector | Pool/timers differ | Validate actual factory/connector |

### 42.1. What Defines a Good Passing Test

Simply asserting `assertThrows(TimeoutException.class)` is insufficient:
- Know whether the timeout occurred at **pool acquire** or **response**.
- HTTP stub should record counts/headers/bodies if any request arrived.
- Active/pending pool metrics must be measured under genuine saturation.
- Cancellation/cleanup verified within a bounded polling deadline.
- Assertions never rely on literal message text that changes across versions.
- Tests never hit production partners to intentionally hold 100 connections.
- Tests have test-level timeouts and cleanup inside `finally`.
- If stress tests have concurrency races, assertions separate deterministic invariants from statistical distributions.

### 42.2. Scheduler Unit Tests Differ from Socket Integration Tests

`StepVerifier.withVirtualTime` works well for testing operator retry/backoff timers, yet **does not** advance TCP connection acquisition/Netty pool wall-clock timeouts by default. To test real `pendingAcquireTimeout`, run an integration test with a local HTTP listener, deterministic latches, and bounded real timeouts as in section 40. **Never** treat a socket-free virtual-time test as proof of pool health.

## 43. Critical Misconceptions and Anti-Patterns

1. **“Pool acquire timeout is connect timeout.”** Different phase and config.
2. **“Acquire timeout guarantees the request reached the partner.”** It may not have been sent.
3. **“Missing HTTP status means upstream returned 503.”** No.
4. **“Active=max proves maxConnections is too small.”** Could be hold time/leak/blocked loop.
5. **“Pending=0 in one scrape means it never pended.”** Bursts can fall between scrapes.
6. **“Increasing maxConnections always increases throughput.”** Can overload upstream/FDs/CPU.
7. **“Increasing pendingAcquireMaxCount adds capacity.”** Only adds queue depth.
8. **“pending=-1 is safe because requests get to wait.”** Risks unbounded backlog.
9. **“Increasing pendingAcquireTimeout makes end-to-end faster.”** Can worsen p99.
10. **“Response timeout caps pool wait time too.”** No.
11. **“connectTimeout equals TLS handshake timeout.”** Can differ by backend.
12. **“Operation timeout automatically covers all retries and DB work.”** Depends on placement/contract.
13. **“HTTP 200 means client operation succeeded.”** DTO/body validation can still fail.
14. **“Headers arrived means connection returned to pool.”** Body is still being read/streamed.
15. **“Spring always releases every DataBuffer custom code owns.”** Not automatically.
16. **“Forgetting to close OkHttp Response won't affect the pool.”** It can leak.
17. **“Apache CloseableHttpResponse doesn't need closing.”** Lifecycle must be managed.
18. **“HTTP/2 uses one socket per request.”** Supports multiple streams.
19. **“maxConnections=20 means max 20 WebClient operations on HTTP/2.”** No.
20. **“SSE and short GETs have the same hold-time profile.”** No.
21. **“An event loop is a thread pool for blocking work.”** It is for I/O events.
22. **“WebFlux spawns a new thread per request.”** No.
23. **“block() in a WebFlux controller is safe if timeout=1s.”** It blocks the event loop.
24. **“block() throwing IllegalStateException means the server returned 500.”** Local operator failure.
25. **“Thread.sleep on an event loop is always caught by Reactor.”** Not by default.
26. **“Avoiding block() eliminates event-loop starvation.”** JDBC/locks/CPU parsers still cause it.
27. **“BlockHound definitely catches every event-loop bug.”** Has instrumentation limits.
28. **“Low average CPU proves event loops are unblocked.”** Thread-specific/blocking waits.
29. **“High eventloop.pending.tasks proves JDBC blocking.”** Could be CPU throttling/GC.
30. **“Raising event-loop count fixes JDBC blocking.”** Blocking must be removed/offloaded.
31. **“publishOn and subscribeOn shift threads identically.”** Different scopes.
32. **“Mono.fromCallable runs when the method is called.”** Runs on subscribe.
33. **“boundedElastic has unlimited threads.”** Has thread and queue bounds.
34. **“Offloading 1000 JDBC calls lets the DB handle 1000 concurrency.”** DB pool still bounds it.
35. **“Creating a scheduler per request maximizes isolation.”** Thread/resource leak.
36. **“Schedulers.parallel() is for blocking JDBC.”** It is for CPU-oriented work.
37. **“flatMap(...,8) is a global max of 8 outbound requests.”** Per subscription/chain.
38. **“Reactive backpressure enforces upstream QPS quotas.”** No.
39. **“User cancellation rolls back remote operations.”** Not guaranteed.
40. **“Retrying acquire failures always resolves errors.”** Can amplify overload.
41. **“Retry scheduled means the request was sent.”** No, may cancel during backoff.
42. **“Resilience4j maxAttempts=3 gives three extra retries.”** Includes initial attempt.
43. **“Reactor Retry.backoff(2) gives two total attempts.”** Two extra retries.
44. **“A 10×200ms HTTP/1.1 pool serves 100 req/s.”** Ideal capacity is ~50/s.
45. **“Raising Tomcat maxThreads adds Apache route connections.”** No.
46. **“Spring RestClient always uses Reactor Netty pool.”** Depends on request factory.
47. **“Feign RetryableException means thread exhaustion.”** Can have many causes.
48. **“OkHttp maxIdleConnections is max active concurrency.”** No.
49. **“OkHttp Dispatcher maxRequests throttles enqueue and execute identically.”** No.
50. **“Async Dispatcher queued=0 proves sync calls aren't congested.”** No.
51. **“Java 17 JDK HttpClient has an Apache-style lease timeout knob.”** Different API.
52. **“Java 17 has GA virtual threads.”** Java 21.
53. **“Virtual threads raise upstream capacity infinitely.”** No.
54. **“CompletableFuture.orTimeout proves the network request was canceled.”** Not automatically.
55. **“One thread dump always suffices to spot deadlocks.”** Need multiple snapshots/lock owners.
56. **“JFR artifacts are safe to post publicly.”** Contain sensitive internal details.
57. **“Pending gauges must use rate() like counters.”** No.
58. **“Timer.find by name sums all tag series.”** No.
59. **“HTTP span/error ratios replace business SLOs.”** One operation has multiple attempts.
60. **“Just tune the pool, skip checking response body lifecycle.”** Leaks continue.
61. **“Adding connections puts no pressure on FDs/ephemeral ports.”** It does.
62. **“Restarting Pods always fixes pool acquire timeouts.”** Temporarily hides leaks and causes cold starts.
63. **“Knowing maxConnections without HTTP version still gives accurate sizing.”** No.
64. **“One WebClient builder config guarantees runtime connector settings.”** Builders can be replaced.
65. **“Client resource errors should be logged as partner HTTP 503.”** There is no HTTP response.
66. **“Removing timeouts makes debugging easier.”** Increases hanging/deadline breach risk.
67. **“Many pending requests prove the server received them.”** Not yet acquired.
68. **“Blindly disabling tracing/security/retries is mitigation.”** Changes need owners/rollbacks.
69. **“Pool active=0 while all requests are slow proves the network is healthy.”** Could be pre-pool executor starvation.
70. **“Close an incident once one GET returns 200.”** Requires sustained SLO/pool/threads/cancel/retry evidence.

## 44. Production Readiness Checklist

### 44.1. Layering and Timeouts

- [ ] Right backend/connector used: Reactor Netty, Apache HC5, OkHttp, or JDK.
- [ ] Pool acquire, connect, TLS, response, and overall operation deadlines separated.
- [ ] `error_type` enum covers local pool/rejection/event-loop/TCP/TLS/HTTP.
- [ ] Never fabricate HTTP 503 without an HTTP response.
- [ ] Total operation timeout spans pending, backoff, decoding, and business validation.
- [ ] Retry budget and max attempts match idempotency/partner contracts.
- [ ] Pool acquire timeouts are never retried infinitely.
- [ ] Bounded queues/concurrency/permits and load-shedding policies exist.
- [ ] Streaming/SSE downloads have isolated hold-time/concurrency policies if needed.
- [ ] Response bodies are consumed/canceled/closed/released on all paths.

### 44.2. Reactor/WebClient/Event Loop

- [ ] `ConnectionProvider` name, `maxConnections`, and per-destination scope documented.
- [ ] `pendingAcquireMaxCount` bounded (not -1 without rationale and guards).
- [ ] `pendingAcquireTimeout` shorter than remaining business deadline.
- [ ] Response timeout and connection idle/lifetime policies load-tested.
- [ ] Actual WebClient uses configured connector/provider, without replaced builders.
- [ ] Micrometer/Reactor Netty pool metrics export accurately for exact version.
- [ ] Active/idle/max/pending/pending duration/rejections monitored.
- [ ] Event-loop pending tasks and CPU throttle/GC context monitored.
- [ ] Zero `block()`/JDBC/`Thread.sleep`/file I/O on Netty event loops.
- [ ] Blocking adapters offloaded with `fromCallable` + `subscribeOn`.
- [ ] `boundedElastic`/dedicated schedulers bounded with lifecycle owners.
- [ ] Zero new Scheduler/ConnectionProvider/WebClient created per request.
- [ ] `publishOn`/`subscribeOn` placement tested.
- [ ] Post-timeout cancellations do not hold connections indefinitely.
- [ ] HTTP/2 stream limits/flow control measured if HTTP/2 is enabled.
- [ ] Pooled `DataBuffer` ownership/discard handling implemented properly.
- [ ] Resource isolation between long-lived streams and short requests reviewed.

### 44.3. Blocking Stacks/Threads/Resources

- [ ] Apache HC5 total/per-route limits match traffic.
- [ ] `ConnectionRequestTimeout` separated from connect/response timeouts.
- [ ] `PoolStats` leased/available/pending/max instrumented.
- [ ] Response handlers/`CloseableHttpResponse` closed.
- [ ] Tomcat/Jetty request workers and queue/backlogs monitored.
- [ ] Worker pool size/queue/rejections have metrics.
- [ ] Zero nested `future.get()`/`join()` deadlocks on small shared executors.
- [ ] JDK HttpClient custom executor reviewed for lifecycle/async callbacks.
- [ ] OkHttp Dispatcher metrics distinguish `enqueue` vs `execute`.
- [ ] OkHttp `Response`/`ResponseBody` closed on success/error/cancel.
- [ ] CPU quota/throttling, heap/GC, direct memory, FDs, native threads verified.
- [ ] Java 17 not assumed to have Java 21 virtual threads support.
- [ ] HTTP clients do not spawn unbounded pools/schedulers due to bean lifecycle bugs.

### 44.4. Tests/Operations/Security

- [ ] Integration test covers `maxConnections=1` + pending acquire timeout.
- [ ] Test covers pending queue full/fail-fast distinct from acquire timeout.
- [ ] Test covers releasing first response allowing second request to complete.
- [ ] Test covers 1,000 `4xx/5xx` responses without connection leaks.
- [ ] Test covers streaming cancellation and buffer release.
- [ ] BlockHound/NonBlocking test covers WebFlux paths where feasible.
- [ ] Test covers 100 concurrent callers verifying pool/threads/p99/error bounds.
- [ ] Test covers Apache per-route=1 and Tomcat worker saturation separately.
- [ ] Test covers JDK async executor starvation and recovery.
- [ ] Test covers OkHttp Dispatcher per-host queue vs sync execute.
- [ ] Test covers HTTP/2 max streams if production uses HTTP/2.
- [ ] Test covers retry storms/cancel/backoff/429 Retry-After.
- [ ] Test covers POST unknown outcome/idempotency.
- [ ] No test sends stalled requests to production dependencies.
- [ ] Thread dumps/JFR authorized, sanitized, retention-limited, and cleaned up.
- [ ] Metric labels never include tenantId/orderId/raw URLs/tokens.
- [ ] Pool/connector version upgrades have regression tests and metric naming checks.
- [ ] Incident runbook includes baseline, canary mitigation, rollback, and post-validation.
- [ ] Change owners and upstream capacity/quotas confirmed.
- [ ] Business success/p95/p99 and dependency signals recover after fix.

## 45. Self-Check Questions and Exercises

1. How do pool acquire timeout and TCP connect timeout differ?
2. If a request pends and times out, did the partner necessarily receive HTTP headers?
3. Why does `active=max, idle=0, pending↑` not prove `maxConnections` must be raised?
4. Can pending queue full and pending acquire timeout happen simultaneously?
5. What effect does `pendingAcquireMaxCount(-1)` have on memory and p99?
6. Does `pendingAcquireTimeout(500ms)` bound response body reading time?
7. Once 200 response headers arrive while the body is still unread, is the connection idle yet?
8. Why can long response streams starve short GETs?
9. Given 10 HTTP/1.1 connections and 200ms hold time, calculate ideal capacity (requests/s).
10. Given 80 requests/s demand and 50/s pool capacity, roughly how fast does backlog grow per second in an ideal model?
11. How does applying Little's Law differ across operations, attempts, and HTTP streams?
12. Why shouldn't you multiply business operation p99 by HTTP attempt QPS to get concurrency?
13. How does HTTP/2 change the “one connection = one request” assumption?
14. How does `SETTINGS_MAX_CONCURRENT_STREAMS` affect pending streams?
15. Which Reactor Netty metrics report active, idle, max, and pending connections?
16. Is `pending.connections.time` a timer or gauge? What PromQL computes p95 if buckets exist?
17. What does `reactor.netty.eventloop.pending.tasks` show? Does it prove a blocking call alone?
18. Why can one blocked event-loop thread affect many HTTP connections?
19. What exception can `Mono.block()` throw on a Netty-marked NonBlocking thread?
20. Why might `Thread.sleep()`/JDBC on a Netty event loop not throw Reactor `IllegalStateException` right away?
21. What issues does BlockHound detect, and what are its limitations?
22. Is `Schedulers.isInNonBlockingThread()` sufficient as a production security policy?
23. How do you fix a WebFlux controller calling `block()`?
24. How does `Mono.fromCallable(...).subscribeOn(boundedElastic)` differ from `Mono.just(blockingCall())`?
25. How do `publishOn` and `subscribeOn` differ in positional scope?
26. Why is `boundedElastic` not unlimited capacity?
27. Why is creating `newBoundedElastic` per HTTP request a resource leak risk?
28. Is `Schedulers.parallel()` suitable for blocking JDBC?
29. If DB pool=10 while `boundedElastic` has 100 workers, where does the bottleneck shift?
30. Does `flatMap(...,8)` limit concurrency for one stream or the whole service?
31. When do you need a shared Bulkhead instead of per-publisher `flatMap` concurrency?
32. What is a “long-running stream,” and why shouldn't it share short-call budgets?
33. How does Spring `exchangeToMono` help manage response body lifecycles?
34. When handling `DataBuffer` directly, under what conditions must you release?
35. Why can canceling a `Flux` not be treated as rolling back remote side effects?
36. How do Apache HC5 `maxConnTotal` and `maxConnPerRoute` differ?
37. Which wait period does `RequestConfig#setConnectionRequestTimeout` measure?
38. Which phase does `ConnectionConfig#setConnectTimeout` measure?
39. What do Apache `PoolStats#getLeased/getAvailable/getPending/getMax` help diagnose?
40. Why does `HttpComponentsClientHttpRequestFactory` differ from the Reactor Netty connector?
41. If 200 servlet threads wait on a 10-slot Apache pool, what effect does raising Tomcat `maxThreads` have?
42. How does `jcmd Thread.print` verify pool lease waits and nested executor deadlocks?
43. Does JDK HttpClient `sendAsync` eliminate all thread/executor requirements?
44. How can JDK 17 `HttpClient.Builder.executor` become a bottleneck?
45. Why does `CompletableFuture.orTimeout` not prove the network request was canceled?
46. Does OkHttp `Dispatcher.maxRequestsPerHost` throttle async or sync calls primarily?
47. Is `OkHttp.ConnectionPool.maxIdleConnections` the max concurrent requests?
48. If you forget `Response.close()` in OkHttp, what happens to connection reuse?
49. Why can `OkHttp.execute()` exhaust caller servlet threads even when `Dispatcher` queuedCalls is low?
50. How can retrying pool acquire timeouts immediately create a self-amplifying loop?
51. 100 ops/s with 50% retrying once yields how many attempt invocations/s?
52. If pool capacity is ~100 attempts/s while traffic is 150/s, how must retry/concurrency policies change?
53. Why must 429 Retry-After be bounded by the overall deadline?
54. Should a pre-network pool acquire rejection record `http.response.status_code=503`?
55. Distinguish `retry_scheduled` from `retry_executed` when a caller cancels during backoff.
56. Is a GET returning HTTP 200 whose body fails decoding a business operation success or failure?
57. Which metrics separate event-loop blocking from genuinely slow upstream responses?
58. Can container CPU cgroup throttling spike event-loop pending tasks even without JDBC calls?
59. When should JFR be captured instead of thread dumps alone, and how must JFR files be protected?
60. A Docker/Kubernetes Pod hits `Too many open files`: is raising `maxConnections` the right remediation?
61. In a `max=1` pool test, how do you prove the second request never reached the server when timing out?
62. Why is a virtual-time test insufficient to prove real Netty connection pool timeouts?
63. How do you test cleanup/cancellation with bounded polling deadlines instead of asserting `active=0` immediately?
64. Propose 3 signals distinguishing a CPU-bound parser, blocking JDBC, and a slow upstream.
65. Why can app-level admission rejection return inbound HTTP 503 despite making no outbound HTTP request?
66. Distinguish a pool-configured WebClient bean from the actual runtime connector.
67. When does HTTP/2 stream contention differ from pool socket exhaustion?
68. Why does picking a large `pendingAcquireMaxCount` not replace backpressure/concurrency budgets?
69. In production, when is raising the per-route cap justified and which partner quotas must be verified?
70. Do pool settings fix a deadlock where 4 executor tasks wait on `nestedFuture.get()`?

### 45.1. Exercise A — Compute Capacity, Queue, and Latency

Given:

```text
HTTP protocol       = HTTP/1.1
Pool maxConnections = 12
Mean hold time      = 300 ms
Incoming QPS        = 75 requests/s
Pending capacity    = 24
Acquire timeout     = 400 ms
P99 upstream time   = 900 ms
```

**Tasks:**
- Compute ideal average capacity: `12 / 0.3 = 40 requests/s`.
- Compute excess arrival intensity: `75 - 40 = 35 requests/s` ignoring feedback/variance.
- Explain why the queue can fill even before some requests hit acquire timeout.
- Analyze why 900ms upstream p99 makes burst capacity worse than the mean suggests.
- Propose data to gather before increasing the pool from 12 to 24.
- Design a per-partner admission control/timeout policy within a 2s overall deadline.
- State two risks of growing the pool when upstream quota allows only 40 requests/s.

**Criteria:** math is accurate while recognizing `connections / average hold time` is not an exact predictor across all burst/service-time distributions.

### 45.2. Exercise B — Write a Pool Acquisition Test as in Section 40

Build a local HTTP server holding one response via `Mono.never()` or a controlled latch. Use Reactor Netty `ConnectionProvider.maxConnections(1)`, `pendingAcquireMaxCount(1)`, and 200ms timeout.

Test three requests:
1. First request arrives; server count=1; response stays open.
2. Second request waits/times out; no second server request.
3. Third request while the second is pending gets rejected for queue full.

Then release/cancel the first and verify the provider returns resources. **Enforce ordering with latches/controlled timing**; tests using random sleeps to “ensure the queue is full” are flaky. Match cause chains to the exact version rather than asserting arbitrary exception messages.

### 45.3. Exercise C — Rescue the Event Loop from JDBC Blocking

Given code:

```java
public Mono<PriceDto> getPrice(String id) {
    return webClient.get().uri("/price/{id}", id)
        .retrieve().bodyToMono(PriceDto.class)
        .map(dto -> {
            jdbcAuditRepository.save(dto);
            return dto;
        });
}
```

**Tasks:**
- Identify the blocking stage.
- Rewrite using `flatMap` + `Mono.fromCallable` + `subscribeOn(boundedElastic)`.
- Add a Bulkhead or shared semaphore so concurrent JDBC operations never exceed DB capacity.
- Test that errors/cancellations do not record false operation successes.
- Benchmark p95/p99, pool pending, `eventloop.pending.tasks`, and DB pool waits before/after.
- Explain why increasing `ioWorkerCount` alone is not the root solution.

### 45.4. Exercise D — Apache HC5 and Tomcat Saturation

A Spring MVC deployment:
- Tomcat max workers 200.
- Apache HC5 maxConnTotal 120, maxConnPerRoute 12.
- Partner p99 response 2s, business deadline 1s.
- Burst of 150 callers waiting together.

Build an **evidence → hypothesis → experiment → mitigation/rollback** table for lease timeouts, body leaks, and upstream latency. Include an HTTP stub test returning slow bodies with a per-route limit. Propose required data before changing `setMaxConnPerRoute`, and explain why a 1s business deadline is misaligned if dependency p99 is 2s.

### 45.5. Exercise E — OkHttp and JDK HttpClient Are Not Reactor Netty

Create two test groups:
- **OkHttp:** one host with many `enqueue()` calls; measure `queuedCallsCount` and `runningCallsCount` with `Dispatcher.maxRequestsPerHost=2`. Then test `execute()` across multiple caller threads and record the difference.
- **JDK 17:** use `sendAsync` with a custom bounded executor and a slow completion callback; measure queue/latency. Test `send()` on servlet workers and compare behavior.

Do not change `ConnectionPool.maxIdleConnections` and claim all OkHttp concurrency is bounded. Ensure `Response.close()` and local HTTP stub cleanup.

### 45.6. Exercise F — First 15-Minute Incident Runbook

Suppose the dashboard shows:

```text
partner = catalog
business success 99.9% → 94.0%
operation p99 500 ms → 9 s
Netty active connections 20 / max 20
Netty pending connections 0 → 80
Netty eventloop pending tasks 0 → 300
CPU average only 30%
partner p95 response headers = 80 ms
```

Build a runbook covering:
- **0–3 min:** protected business operations, error classification, and blast radius.
- **3–5 min:** verify actual connection provider/HTTP protocol/pool scope.
- **5–8 min:** thread dumps/JFR, event-loop stacks, response body completion, and CPU throttling.
- **8–10 min:** check retry amplification and backoff/cancellation.
- **10–13 min:** canary mitigation (remove blocking code/bounded offload, cap concurrency); rollback if worse.
- **13–15 min:** verify end-to-end business SLO, pool pending/rejections, event-loop tasks, upstream load, and resource cleanup.

Minute marks are an incident coordination drill, not a promise every root cause resolves in 15 minutes. For payment side effects, prioritize preventing duplicate writes and reconciling over “maximizing throughput at all costs.”

## 46. Official Documentation, APIs, and References

### 46.1. Reactor Netty, Spring WebClient, and Project Reactor

- **Reactor Netty — TCP Client / Connection Pool:** `ConnectionProvider`, `maxConnections`, `pendingAcquireMaxCount`, `pendingAcquireTimeout`, idle/lifetime, and metrics. https://projectreactor.io/docs/netty/release/reference/tcp-client.html
- **Reactor Netty — HTTP Client:** `HttpClient.create(provider)`, response timeout, pooling, metrics. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Reactor Netty — Observability:** ConnectionProvider active/idle/pending, pending acquire timer, event-loop pending tasks, and HTTP/2 stream metrics. https://projectreactor.io/docs/netty/release/reference/observability.html
- **Reactor Netty — ConnectionProvider Javadoc:** builder/configuration, disposal, and ownership. https://projectreactor.io/docs/netty/release/api/reactor/netty/resources/ConnectionProvider.html
- **Project Reactor — Reference Guide:** scheduling/threading, reactive flows, blocking workaround `Mono.fromCallable(...).subscribeOn(boundedElastic())`. https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html
- **Project Reactor — Mono API:** `block`, `timeout`, `doFinally`, `retryWhen`, `fromCallable`. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **Project Reactor — Schedulers API:** `isInNonBlockingThread`, `newBoundedElastic`, `boundedElastic`. https://projectreactor.io/docs/core/release/api/reactor/core/scheduler/Schedulers.html
- **Project Reactor — Testing:** `StepVerifier`, controlled publishers, virtual time, and reactive assertions. https://projectreactor.io/docs/core/release/reference/testing.html
- **Spring Framework — WebClient:** `retrieve`, `exchangeToMono`, body consumption, and error mapping. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework — WebClient exchange:** response lifecycle and resource handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — WebFlux Controller:** Mono/Flux return types, nonblocking request handling. https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html
- **Spring Framework — Data Buffers and Codecs:** pooled DataBuffer ownership, `DataBufferUtils.release`, and discard hooks. https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html
- **Spring Boot — Metrics / Actuator:** Micrometer instrumentation, Prometheus, and HTTP observations. https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- **BlockHound project:** blocking operation detection in Reactor-marked nonblocking threads. https://github.com/reactor/BlockHound

### 46.2. Apache HttpClient 5 and Spring Blocking Clients

- **Apache HttpClient 5 — Connection management:** Classic/async pooling, per-route/total connections, and reuse. https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html
- **Apache HC5 — PoolingHttpClientConnectionManagerBuilder:** limits and connection configuration. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html
- **Apache HC5 — RequestConfig.Builder:** `setConnectionRequestTimeout` vs deprecated connect timeout. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html
- **Apache HC5 — ConnectionConfig.Builder:** `setConnectTimeout`/socket configuration. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html
- **Apache HC5 — PoolStats:** leased/available/pending/max counters. https://hc.apache.org/httpcomponents-core-5.3.x/current/httpcore5/apidocs/org/apache/hc/core5/pool/PoolStats.html
- **Spring Framework — REST Clients:** RestClient, RestTemplate, request factories, and lifecycles. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — HttpComponentsClientHttpRequestFactory:** Apache HC5 transport adapter. https://docs.spring.io/spring-framework/docs/6.2.10/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html

### 46.3. JDK 17, OkHttp, Diagnostics, and HTTP Protocol

- **Java SE 17 — HttpClient.Builder:** `executor(Executor)`, connectTimeout, redirect policy. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Java SE 17 — HttpClient:** `send`, `sendAsync`, interruption/cancellation, and BodyHandlers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE 17 — CompletableFuture:** `orTimeout` and asynchronous dependent stages. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- **Java SE 17 — jcmd:** JVM thread dumps and JFR control. https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html
- **Java Mission Control / JFR:** profiling/flight recorder and Java thread activity. https://docs.oracle.com/javacomponents/jmc/
- **OkHttp — Dispatcher API:** async maxRequests/maxRequestsPerHost/queuedCalls/runningCalls. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-dispatcher/
- **OkHttp — Connection Pool API:** idle connection reuse and maxIdleConnections. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-connection-pool/
- **OkHttp — Connections:** connection lifecycle and pooling. https://square.github.io/okhttp/features/connections/
- **OkHttp — EventListener:** DNS/connect/TLS/connectionAcquired, request and response events. https://square.github.io/okhttp/features/events/
- **RFC 9113 — HTTP/2:** stream multiplexing, flow control, and SETTINGS_MAX_CONCURRENT_STREAMS. https://www.rfc-editor.org/rfc/rfc9113
- **RFC 9110 — HTTP Semantics:** status, safe/idempotent methods, Retry-After, and errors. https://www.rfc-editor.org/rfc/rfc9110
- **Prometheus — Histograms and Summaries:** rates, histogram_quantile, and aggregation considerations. https://prometheus.io/docs/practices/histograms/

### 46.4. SLO, Concurrency, and Operations

- **Resilience4j — Retry:** `maxAttempts`, retry policy, wait/backoff, and events. https://resilience4j.readme.io/docs/retry
- **Resilience4j — Bulkhead:** concurrent request limits and waiting policy. https://resilience4j.readme.io/docs/bulkhead
- **Micrometer — Timer:** request/operation duration and histogram semantics. https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- **OpenTelemetry — HTTP spans:** HTTP client attempts, request errors, and status semantics. https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- **Kubernetes — Resource Management:** CPU/memory limits and requests. https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- **OWASP — Logging Cheat Sheet:** secrets/PII redaction in thread dumps/logs/error handling. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

## 47. Conclusion: A Timeout Must Be Placed on the Right Queue and Right Thread

When seeing **pool acquire timeout, thread exhaustion, or a blocked event loop**, answer five questions:

1. **What is the request waiting for?** A servlet/worker thread, Reactor scheduler, pool connection/HTTP2 stream, TCP connect, TLS handshake, or response body? You can only “fix” the right thing once you know the phase.
2. **Who is holding the resource and for how long?** Active/pending/idle pool, body streaming/cleanup, blocked executor stacks, JDBC/DB pool, event-loop pending tasks, and CPU/GC pressure.
3. **Is load being amplified?** Retry attempts, fan-out, nested policies, synchronous blocking, high-cardinality clients/providers, or broken pooled connection reuse?
4. **Is the intervention safe?** Bounded queues/admission, proper cancellation, total deadlines, offloaded blocking work, restored response release; never raise sockets/threads/retries while ignoring downstream quotas and FD/CPU limits.
5. **How do you prove recovery?** Business success + p95/p99, pool pending/rejections/hold time, event-loop tasks, worker pool queues, upstream load, resource cleanup, and HTTP stub tests proving which requests were actually sent.

**Remember:** A request expiring **while requesting a connection** may never have sent HTTP; a response that received headers can still **hold the connection because the body was not consumed**; a blocked Netty event loop can slow **many connections simultaneously**, triggering secondary pool acquire timeouts. **Fix the cause of resource holding and queueing first, then size pools/threads around SLOs, protocols, and upstream capacity.** That prevents a local performance hiccup from turning into a retry storm or cascading outage.
