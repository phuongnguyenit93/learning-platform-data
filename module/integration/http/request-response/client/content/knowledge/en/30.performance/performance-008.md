# Detecting Bottlenecks in CPU, Heap, GC, Pools, or Target Systems

> **Chapter:** Performance  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integrations, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Hands-on with JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and abnormal network testing.  
> **Scope:** End-to-end performance diagnosis of outbound HTTP clients in Java/Spring applications. This lesson analyzes CPU, heap, allocations, garbage collection, direct/native memory, threads/executors/event loops, JDBC/HTTP connection pools, queues, DNS/TCP/TLS, networks, and target system capacity. Examples use Java 17+, Spring, Micrometer, JFR (JDK Flight Recorder), JDK HttpClient, Apache HttpClient 5, OkHttp, and Reactor Netty; exact APIs/meters must be verified against deployed versions.

## 1. Scenario: HTTP Client Is Slow Yet the Cause Is Not HTTP

An integration app calls Inventory API. Dashboards show p99 for inventory checks jumping from 250 ms to 8 seconds. Operations sees timeouts and immediately suspects the provider. However, at the exact same timestamp:

- Pod CPU is near its quota ceiling, experiencing CPU throttling.
- Heap occupancy climbs steadily, GC runs frequently with long pauses.
- The HTTP connection pool nears capacity with rising pending acquires.
- Several requests spend seconds before even hitting the network.
- Partner-side Inventory API server p95 remains normal.

An HTTP request traverses many resources and systems. Looking solely at total latency or HTTP statuses fails to reveal whether it is **computing**, **waiting on memory**, **waiting for a thread**, **waiting for a connection**, **waiting on the network**, or **waiting on upstream**.

```mermaid
flowchart LR
    A["Business operation"] --> B["Application queue"]
    B --> C["CPU / worker / event loop"]
    C --> D["Heap / allocation / GC"]
    C --> E["HTTP connection pool"]
    E --> F["DNS / TCP / TLS / proxy"]
    F --> G["Target service"]
    G --> H["Response headers / body"]
    H --> I["Decode / validation"]
    I --> J["Database / downstream"]
    J --> K["Operation result"]
```

A **bottleneck** is the resource or stage constraining system throughput/latency for the workload under examination. An application can suffer multiple concurrent bottlenecks; the primary bottleneck creates a backlog, which in turn ties up other resources downstream or upstream.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Decompose a logical operation's latency into queue wait, admission, pool acquire, connect/TLS, response, body decode, and downstream persistence.
2. Distinguish high CPU utilization from CPU saturation, wall-clock wait, and thread blocking.
3. Detect allocation pressure, heap retention, GC overhead, direct/native memory growth, and buffer leaks.
4. Read thread dumps/JFR to separate CPU hot paths, lock contention, thread starvation, and event-loop blocking.
5. Analyze Hikari/JDBC pools, HTTP connection pools, HTTP/2 streams, bulkheads, and application queues.
6. Recognize DNS, TCP, TLS, proxies, network bandwidth, packet loss, and target services as latency sources.
7. Apply Little's Law, throughput, concurrency, utilization, and latency percentiles for capacity estimation.
8. Design load tests, stress tests, soak tests, and fault injection to reproduce bottlenecks.
9. Select verified mitigations rather than blindly inflating pools/threads/heap.
10. Build dashboards, alerts, and runbooks grounded in both symptoms and root-cause evidence.

## 2. Diagnostic Principle: Measure the Path Before Changing Config

### 2.1. One Logical Operation Can Span Multiple HTTP Attempts

For example, business operation `reserveInventory` might execute:

```text
logical operation: reserve order-104
  attempt 1: POST /reservations -> 503
  backoff: 200ms
  attempt 2: POST /reservations -> 201
  database commit: 40ms
```

Metrics to separate:

| Quantity | Measurement Unit | Example |
| --- | --- | --- |
| Logical operations | Business actions | 1 reservation |
| HTTP attempts | Actual outbound requests | 2 attempts |
| Redirect hops | Requests following `Location` | 0 or more |
| Pool acquires | Capacity lease attempts | 2 leases |
| Connections created | New network sockets | Perhaps only 1 or 2 |
| Target operations | Work executed by provider | Perhaps 1 via idempotency dedupe |

A timer wrapping the whole operation measures logical latency. A timer wrapping the connector measures HTTP attempts at the connector boundary. Never treat both timers as the same population.

### 2.2. Decompose Latency

```text
T_total =
    T_app_queue
  + T_admission
  + T_executor_wait
  + T_pool_acquire
  + T_dns
  + T_tcp_connect
  + T_tls_handshake
  + T_request_write
  + T_server_wait_and_processing
  + T_response_transfer
  + T_decode_validate
  + T_downstream_persist
```

This is a mental model. With async I/O, streaming, multiplexing, or differing instrumentation, stages overlap and cannot simply be summed from independent timers. Confirm start/end timestamps of each span/meter before analyzing.

### 2.3. Pragmatic Diagnostic Order

1. Identify which user/business SLO is violated and since when.
2. Check throughput, attempts per operation, and error/timeout/retry rates.
3. Decompose latency by phase and pinpoint **which stage rose first**.
4. Compare CPU, memory, GC, threads, pools, queues, and target metrics across the exact same time window.
5. Use JFR/thread dumps/profilers/network traces to test hypotheses.
6. Change one variable under control, replay an equivalent workload, and measure results.

Never start by bumping `maxConnections`, `maxThreads`, heap size, or timeouts. One hasty change can mask a symptom and push overload onto the next layer.

### 2.4. Initial Symptom Table

| Symptom | Bottleneck to Inspect First |
| --- | --- |
| High CPU, rising latency, flat throughput | CPU saturation, allocation/GC, serialization, crypto |
| Low CPU, long request waits | Network, pool acquire, locks, queues, upstream |
| Rising heap, frequent GC | Allocation rate, retained objects, unbounded buffering |
| Stable heap yet rising RSS | Direct buffers, native memory, thread stacks, mmap |
| Hikari active=max, rising pending | JDBC connection holds, slow DB/locks |
| HTTP pool leased=max, rising pending | Slow upstream, body leaks, excessive concurrency |
| Rising event-loop lag | Blocking callbacks, CPU throttling, GC pauses |
| Rising DNS/connect/TLS | Resolver, network, proxy, handshake churn |
| High client TTFB, low target server processing | Queue/proxy/network ahead of or behind target |
| Rising 429/503s with high retry ratio | Quota saturation, retry amplification |
| Stable p50, surging p99 | Heavy tail, queueing, locks, GC pauses, noisy neighbors |

## 3. Latency, Throughput, Concurrency, and Saturation

### 3.1. Little's Law

In a stable system with consistent boundary definitions:

\[
L = \lambda W
\]

Where:

- `L` is the average number of operations in the system (in-flight).
- `λ` is the average throughput/arrival rate (operations per second).
- `W` is the average residence time in the system (seconds).

Example: an HTTP client completes 100 attempts/second with 200 ms mean latency:

\[
L = 100 \times 0.2 = 20
\]

Roughly 20 attempts are in-flight on average. If latency jumps to 2 seconds while throughput stays 100/s, concurrency needs roughly 200. If the pool/bulkhead allows only 32 attempts, queues grow or requests fail.

**Limitation:** Little's Law describes steady-state averages. Never substitute p99 into the formula to assert exact capacity; burst traffic, heavy-tail latency, retries, HTTP/2 streams, and cancellations require dedicated load tests.

### 3.2. Queueing Causes Non-Linear Latency Growth

As resource utilization nears 100%, small bursts or a few slow tasks create huge queues. A pool with 32 permits does not mean 32 permits always suffice; actual throughput depends on service time, distributions, fairness, and hold duration.

```text
arrival rate < service capacity:
  queue may remain bounded

arrival rate ~= service capacity:
  small variance/burst can grow queue

arrival rate > service capacity:
  queue grows until rejection, timeout or memory exhaustion
```

Never use unbounded queues to conceal that the system accepts more work than it can process. Bounded queues + admission control + explicit rejection/deferral policies make overload observable and controllable.

### 3.3. p50, p95, p99, and Max

- p50 represents typical requests, yet hides a slow minority.
- p95/p99 reveal tail latency and typically govern user-facing SLOs.
- Max is highly sensitive to outliers, scrape windows, and sample sizes.
- Averages can look normal even when a substantial fraction of requests time out.

Compare percentiles over identical populations, identical time windows, and identical timer boundaries. Never average per-pod p99s into an overall p99; use aggregatable histogram buckets per your metrics system.

### 3.4. Throughput and Goodput

HTTP attempt throughput can climb while successful logical operations stay flat due to retries/redirects. Track:

```text
attempts_per_second
logical_operations_per_second
successful_operations_per_second
attempts_per_logical_operation
bytes_received_per_second
business_records_completed_per_second
```

**Goodput** is useful completed work, not raw outbound request volume. Performance tuning aims to maximize goodput while respecting SLOs and correctness, not merely inflating HTTP calls/second.

## 4. CPU Bottleneck: Compute, Contention, or Throttling?

### 4.1. CPU Utilization Alone Is Insufficient

High CPU usage can stem from:

- JSON serialization/deserialization, validation, compression.
- TLS encryption/decryption and certificate verification.
- Hashing, signatures, token generation, or cryptographic operations.
- Logging, regexes, mapping, and object transformations.
- Garbage collection.
- Busy loops, retry loops, or polling.

Low CPU alongside high latency indicates threads blocking on networks, pools, locks, or schedulers. Inside containers, low process CPU relative to the host can mask **CPU quota throttling**.

### 4.2. Signs of CPU Saturation

- CPU remains near quota/capacity continuously.
- Throughput stops climbing as request concurrency rises.
- Run queues or CPU pressure rise.
- Thread dumps show many `RUNNABLE` threads inside the same hot methods.
- JFR/CPU profilers show a few methods dominating CPU samples.
- p99 climbs alongside CPU throttling or GC CPU.

Seeing CPU near 100% needs context: on multi-core hosts, process CPU may be reported per core or normalized; know your dashboard's normalization. Compare CPU usage against container limits, process CPU, and host pressure.

### 4.3. Using JFR to Find Hot Paths

JDK Flight Recorder records JVM events with overhead typically suitable for production observability when configured prudently. Capture a short recording during reproduction:

```bash
jcmd <pid> JFR.start name=http-perf settings=profile duration=120s filename=/tmp/http-perf.jfr
```

Or launch with startup JFR flags appropriate to deployment. Then inspect with Java Mission Control or the `jfr` CLI:

```bash
jfr summary /tmp/http-perf.jfr
jfr print --events jdk.ExecutionSample,jdk.CPULoad /tmp/http-perf.jfr
```

Commands assume JDK distributions providing `jcmd` and `jfr` on `PATH`; check flags for your JDK version. Never expose PIDs or paths containing sensitive data in shared logs.

JFR reveals:

- CPU execution samples/hot methods.
- Thread scheduling/park/block events when enabled.
- Allocation samples and object statistics per event settings.
- GC pauses, heap summaries, and safepoints.
- Socket read/write events if configured appropriately.
- Class loading, monitor contention, and exceptions.

**Sampling is not exact per-request CPU accounting.** Combine safe trace/operation labels, profilers, and controlled load tests to tie hot paths to workloads.

### 4.4. CPU Profiling with async-profiler

A CPU flame graph reveals which stack traces consume CPU samples:

```bash
asprof -e cpu -d 60 -f /tmp/cpu.html <pid>
```

Applies only when async-profiler is installed, compatible with JDK/OS/container, and attach permissions allow it. Flame graphs spotlight:

- Jackson/JSON mapping.
- TLS/crypto/compression.
- Regex/validation.
- Logging/formatting.
- Application loops or framework interceptors.

Never leave heavy profilers running indefinitely; measure overhead and capture just long enough to reproduce. Where production attach is forbidden, use JFR startup recordings or staging reproductions.

### 4.5. CPU Profiling Differs from Wall-Clock Profiling

A request taking 5 seconds yet burning only 20 ms of CPU is waiting on network/pools. CPU flame graphs underrepresent wait time. Conversely, wall-clock profilers or traces reveal where threads block/park. Pick the tool matching the question:

| Question | Right Tool |
| --- | --- |
| Which methods burn CPU? | CPU sampling profiler, JFR execution samples |
| What are threads waiting on? | Thread dumps, JFR park/block/monitor events |
| Which phase delayed the request? | Distributed tracing and phase timers |
| Is there lock contention? | JFR monitor/park events, thread dumps |
| Is CPU quota throttling? | Container/cgroup metrics |

### 4.6. CPU Throttling in Containers

Kubernetes CPU limits/cgroup quotas can throttle threads even when the host has idle CPU. Monitor:

- CPU usage vs CPU limit/request.
- Throttled periods/time and throttled ratio from cgroup/container metrics.
- JVM safepoints/GC and thread scheduling.
- Event-loop lag, executor queue age, and HTTP latency.

If CPU throttling climbs alongside event-loop lag, adding event-loop threads will not help; the container remains CPU-capped. Adjust resource requests/limits based on capacity, workload, and cluster policy.

## 5. Heap, Allocations, and Garbage Collection

### 5.1. Heap Occupancy Does Not Equal a Memory Leak

Java heap holds GC-managed objects. Rising heap usage can reflect:

- Higher allocation rates from request volume or JSON/body copies.
- Growing live sets from caches/queues/retained responses.
- Objects held by unneeded references.
- GC not having reached its reclaim cycle yet.
- Heap sizing/collector heuristics letting occupancy fluctuate.

A genuine memory leak typically manifests as **post-GC live set creeping upward over multiple cycles** under equivalent load. Heap climbing before GC and dropping cleanly afterward is normal allocation pressure—though overly frequent GC still degrades performance.

### 5.2. Allocation Rate Is a Key Metric

An API handling 500 requests/s, each allocating 200 KB of objects/buffers:

\[
500 \times 200\,KB \approx 100\,MB/s
\]

Applications can allocate hundreds of MB per second even when live object counts remain tiny. GC must continually reclaim them, raising CPU and tail latency. Measure allocation rate and bytes/request, not just max heap.

### 5.3. Common Allocation Sources in HTTP Clients

- Buffering entire responses into `String`/`byte[]`.
- Parsing JSON into large object graphs and mapping again to another DTO.
- Copying request bodies multiple times across interceptors/retries.
- Gzip decompression creating large buffers.
- Buffering multipart/file uploads.
- Collecting `Flux` into a `List` for large payloads.
- Logging request/response bodies and re-serializing them.
- Instantiating new clients, TLS contexts, or executors per request.
- Generating exception stack traces for high-frequency errors.

### 5.4. Streaming and Body Bounds

For large responses, avoid unbounded buffering:

```java
// Example capping bytes when reading a response stream.
static byte[] readAtMost(
        java.io.InputStream input, int maxBytes)
        throws java.io.IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes");
    }
    java.io.ByteArrayOutputStream out =
            new java.io.ByteArrayOutputStream();
    byte[] buffer = new byte[8192];
    int total = 0;
    int read;
    while ((read = input.read(buffer)) != -1) {
        if (read > maxBytes - total) {
            throw new java.io.IOException(
                    "Response exceeds configured size limit");
        }
        total += read;
        out.write(buffer, 0, read);
    }
    return out.toByteArray();
}
```

This bounds bytes **while reading**, rather than performing zero-copy streaming; the output buffer still holds up to `maxBytes` on the heap. Production requires closing streams via try-with-resources, configuring per-endpoint limits, handling compressed vs decompressed sizes, and avoiding logging bodies. If responses can exceed safe heap caps, stream to bounded sinks/files with quotas and cleanup.

### 5.5. GC Pauses and GC Overhead

Track:

- Pause duration p50/p95/max and frequency.
- Total GC time relative to application runtime.
- Allocation rate and promotion/old-generation pressure.
- Concurrent GC CPU consumption.
- Humongous allocations/large objects where applicable to the collector.
- Full GC counts and triggers.
- Safepoint durations, not just GC pauses.

G1, ZGC, Shenandoah, and other collectors carry distinct trade-offs; never pick a collector from one heap chart alone. GC logs/JFR expose pauses and allocations, while heap dumps expose retention.

### 5.6. Enabling GC Logs on JDK 17+

```bash
java -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags ...
```

Illustrative HotSpot unified logging flag; verify file rotation/retention and write permissions. GC logs may reveal environment/runtime details; protect them per operational policy.

### 5.7. Heap Dumps When Tracing Retained Objects

```bash
jcmd <pid> GC.heap_dump /tmp/heap.hprof
```

Heap dumps can contain payloads, customer data, tokens, cookies, request/response bodies, and in-memory secrets. Capture only when necessary, store in access-controlled/encrypted locations, never copy into CI artifacts or shared tickets, and delete per retention policy. Large dumps can pause the JVM or spike disk I/O, so assess impact first.

Analyze dominator trees/retained sizes for:

- Unbounded collections/queues.
- Caches lacking eviction.
- Retained response body buffers.
- Retained Reactor/Netty `DataBuffer`s.
- `ThreadLocal`/security context references.
- Completed futures/tasks holding closures/payloads.

### 5.8. Heap Dumps Differ from Histograms

A class histogram shows instance counts and total shallow bytes per class, without object graphs or reference paths. Use histograms for triage; use heap dumps to find **who retains the objects**. Never mistake shallow size for retained size.

## 6. Direct Memory, Native Memory, and RSS

### 6.1. Heap Is Not Total Process Memory

A Java service comprises:

```text
Process RSS
  ├─ Java heap
  ├─ Metaspace / class metadata
  ├─ Code cache
  ├─ Thread stacks
  ├─ Direct ByteBuffers / Netty pooled buffers
  ├─ JNI / native libraries / TLS buffers
  ├─ Memory-mapped files
  └─ JVM / allocator overhead
```

If heap looks steady yet the container gets `OOMKilled`, do not jump straight to a JVM heap leak conclusion. Direct buffers, native memory, thread counts, mapped files, and container memory limits may be the culprit.

### 6.2. Direct ByteBuffers and Netty Buffers

NIO clients/Netty may use off-heap direct buffers for efficient I/O, invisible in standard heap charts. Observe:

- Direct buffer pool count/capacity/used via MXBeans where available.
- Netty allocator metrics when enabled and supported by version.
- Native Memory Tracking (NMT) if enabled.
- Process RSS/container memory working set.
- Allocation/release/lifecycle of response `DataBuffer`s.

Never raise `-XX:MaxDirectMemorySize` just to silence exceptions before verifying buffers are actually released; that simply escalates into native memory exhaustion.

### 6.3. Native Memory Tracking

NMT must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary ...
jcmd <pid> VM.native_memory summary
```

NMT carries overhead and tracks only native allocations known to the JVM; it does not cover every third-party native allocation cleanly. To inspect deltas, use baseline/summary commands per JDK docs. Full NMT cannot be turned on dynamically after startup if omitted initially.

### 6.4. Thread Stacks and Thread Explosion

Every platform thread consumes stack/native memory and scheduling overhead. Creating a new executor/thread pool per request spikes threads and memory. Monitor:

- Live and peak thread counts.
- Thread creation rate.
- Stack sizes/configurations.
- Executor active/queued/rejected counts.
- Thread states (`RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`).

Never shrink thread stack sizes arbitrarily without checking `StackOverflowError` risks and workload call depths.

## 7. Thread Pools, Event Loops, and Lock Contention

### 7.1. Reading Thread Dumps by Pattern

A thread dump can reveal:

| Stack/State | Likely Cause |
| --- | --- |
| Many threads `RUNNABLE` in Jackson/crypto/regex | CPU hot path |
| `WAITING` at `Future.get`/`join` | Waiting on async task; possible starvation |
| `BLOCKED` on `synchronized` monitor | Lock contention |
| `WAITING` in Hikari pool `getConnection` | DB connection pool exhausted |
| Socket read/connect frames | Blocking network I/O |
| Reactor Netty event-loop thread in JDBC/`Thread.sleep` | Event-loop blocking |
| Many workers waiting on a semaphore | Bulkhead saturation |
| `ScheduledExecutor` delayed tasks | Timer/executor backlog |

A thread dump is a single snapshot; take 2–3 dumps spaced briefly apart under control to see whether threads make progress. Never spam thread dumps continuously in production.

### 7.2. `RUNNABLE` Does Not Always Mean Burning CPU

In the JVM, `RUNNABLE` includes threads executing or waiting in certain native OS calls; inspect stack traces alongside OS per-thread CPU to tell them apart. Conversely, `WAITING` is normal for idle pool workers. Never alert simply because `WAITING` thread counts are high.

### 7.3. Executor Queues and Rejections

A bounded `ThreadPoolExecutor`:

```java
var executor = new java.util.concurrent.ThreadPoolExecutor(
        8, 16, 30, java.util.concurrent.TimeUnit.SECONDS,
        new java.util.concurrent.ArrayBlockingQueue<>(100),
        new java.util.concurrent.ThreadPoolExecutor.AbortPolicy());
```

When core threads are busy, tasks queue first; only when the queue fills does the pool grow toward max. Thereafter, tasks are rejected. Measure active, pool size, queue depth, queue wait, completed, and rejected counts. Never mislabel a local executor rejection as a provider HTTP 429.

### 7.4. Event-Loop Blocking

Reactor Netty/Netty event loops multiplex many connections. If a callback runs JDBC, blocking file I/O, `Thread.sleep`, `Future.get`, or heavy CPU work, all other requests sharing that loop slow down.

Anti-pattern:

```java
webClient.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .map(dto -> {
            return blockingJpaRepository.findAndMerge(dto);
        });
```

Running blocking JPA on the event loop degrades throughput/latency. Controlled offloading:

```java
webClient.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .flatMap(dto -> reactor.core.publisher.Mono
                .fromCallable(() ->
                        blockingJpaRepository.findAndMerge(dto))
                .subscribeOn(reactor.core.scheduler.Schedulers
                        .boundedElastic()));
```

`boundedElastic` has thread/queue bounds depending on version/config, not infinite capacity. If the scheduler saturates, queue waits rise; long-term fixes include R2DBC or minimizing blocking work.

### 7.5. Thread Starvation via Nested Waits

Suppose an executor has 8 threads. Eight parent tasks run on the pool, each submitting child tasks to the same pool and calling `join()`. With no free worker left for child tasks, the whole pool starves/deadlocks. Never treat async futures as "free"; design clean executor boundaries and avoid blocking waits on the same constrained pool.

### 7.6. Virtual Threads Do Not Erase All Bottlenecks

Java virtual threads cut the cost of many blocking tasks in suitable workloads, yet they do not:

- Enlarge database pools.
- Raise provider quotas.
- Increase HTTP connection/stream capacity.
- Make CPU compute cheaper.
- Make heap/native buffers unlimited.
- Eliminate lock contention or remote side effects.

Virtual threads make spawning concurrent blocking calls effortless, which **pushes pressure straight onto HTTP pools, DB pools, and providers**. Admission control, timeouts, and concurrency caps remain mandatory; check pinning/monitor behavior per JDK version.

## 8. JDBC Connection Pools and Database Bottlenecks

### 8.1. HikariCP: Active, Idle, Pending

With HikariCP, track:

- Active connections: currently leased by the application.
- Idle connections: ready for lease.
- Total connections: total managed by the pool.
- Pending threads: threads waiting for a connection.
- Acquire wait: connection wait duration if instrumented.
- Usage/hold duration: how long the app holds connections, if instrumented.
- Timeout count: waits exceeding `connectionTimeout`.

A snapshot of `active=max, idle=0, pending>0` only tells you the pool is saturated. Root causes include slow queries, transactions held across HTTP calls, lock waits, connection leaks, or concurrency bursts.

### 8.2. Hikari Metrics via Micrometer/Actuator

In Spring Boot, Hikari metrics typically bind automatically when Actuator/Micrometer and datasource instrumentation are configured. Exact meter names vary by registry/version; verify against your live runtime instead of copying names blindly from tutorials.

Common meter families:

```text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.max
hikaricp.connections.min
hikaricp.connections.pending
hikaricp.connections.acquire
hikaricp.connections.usage
hikaricp.connections.timeout
```

This is a typical catalog, not a guarantee every version/registry emits every meter. With custom binders, guard against double-counting and keep pool names stable.

### 8.3. Connection Acquire Timeout Is Not Query Timeout

Hikari's `connectionTimeout` bounds waiting for a pool lease. It is **not**:

- SQL statement timeout.
- DB lock wait timeout.
- Transaction lifetime timeout.
- HTTP connect/response timeout.

If the pool runs dry, the query was **never even sent**. Record `POOL_ACQUIRE_TIMEOUT` distinctly from `SQL_TIMEOUT` and `DB_LOCK_TIMEOUT`.

### 8.4. Transactions Held Too Long

Example:

```java
@Transactional
public OrderResult checkout(String orderId) {
    Order order = repository.lockAndLoad(orderId);
    InventoryReceipt receipt =
            inventoryClient.reserve(order); // Network wait.
    order.markReserved(receipt.id());
    return toResult(order);
}
```

Acquiring a JDBC connection/row lock before calling HTTP holds that connection/lock throughout the provider wait. An upstream slowdown spikes Hikari active and pending counts even when individual SQL queries remain fast.

**Fix at the boundary:** commit intent in a short transaction; call HTTP outside any transaction; finalize the result in a second short transaction; use operation IDs, idempotency, optimistic versioning/CAS, and reconciliation for failure windows. Refer to the lesson on holding data transactions/locks across HTTP waits for detailed workflow design.

### 8.5. DB Query/Lock Bottlenecks

Monitor:

- Query latency by fingerprint/operation (never tag SQL containing literal PII).
- Slow queries, execution plans, and index usage.
- Lock wait durations, deadlocks, and serialization failures.
- Active/idle transactions and transaction age.
- DB CPU, I/O latency, storage throughput, and connection caps.
- Replication lag/connection limits when using read replicas.

In PostgreSQL, inspect `pg_stat_activity`, `pg_locks`, and `pg_stat_statements` (if enabled). In MySQL, inspect `performance_schema`/InnoDB diagnostics. Avoid assuming one query/view works across all database engines.

### 8.6. Never Increase Hikari Max Pool Arbitrarily

Raising pool size allows more concurrent queries yet also:

- Increases DB concurrency, lock contention, and memory usage.
- Pushes extra load onto an already saturated DB.
- Eats into DB `max_connections`.
- Worsens tail latency by moving queueing inside the database.

Benchmark pool sizing against DB capacity, workload, query times, replica count, and transaction patterns. A smaller pool with short transactions often achieves higher throughput than a huge pool held across slow steps.

## 9. HTTP Connection Pools and Client-Side Saturation

### 9.1. States to Observe

| Metric | Meaning |
| --- | --- |
| Active/leased | Connections currently in use |
| Idle/available | Connections ready for reuse |
| Max | Configured capacity |
| Pending acquire | Requests waiting for pool capacity |
| Acquire duration | Time waiting for a lease |
| Acquire timeouts | Local failure to obtain capacity |
| Created/closed | Connection churn |
| In-flight requests | Active logical HTTP attempts |
| Active HTTP/2 streams | Multiplexed requests if exposed by transport |

Not every client exposes every metric. Apache HC5 has `PoolStats`; OkHttp has `Dispatcher` and `ConnectionPool` counters; Reactor Netty has `ConnectionProvider` metrics when enabled; JDK HttpClient has no public per-instance pool stats API comparable to HC5.

### 9.2. Pool Max and HTTP/2

An HTTP/1.1 connection typically handles one active exchange at a time per standard pool management; HTTP/2 multiplexes multiple streams over one connection. Thus:

```text
HTTP/1.1:
  20 active requests may require many leased connections

HTTP/2:
  20 active streams may share 1 or a few connections
```

Actual capacity also depends on server concurrent-stream settings, flow-control windows, client implementation, and stream lifetimes. Never treat `maxConnections` as max concurrent HTTP requests.

### 9.3. Response Body Leaks Cause Pool Starvation

An unconsumed/unclosed response stream can pin a connection/stream. Symptoms:

- Active leases stay elevated after callers think requests ended.
- Pending acquires climb even though origin latency is normal.
- Connection release events fall behind acquire events.
- Subsequent requests time out during pool acquisition.

Use try-with-resources in blocking APIs, consume/close response entities cleanly, and clean up/cancel `DataBuffer`s/streams in reactive code. Test slow bodies, early returns, and cancellations.

### 9.4. Creating an HTTP Client Per Request

Creating a new `HttpClient`/`OkHttpClient`/`ConnectionProvider` on every call breaks connection reuse and spikes DNS/TCP/TLS handshakes, socket churn, file descriptors, and memory. Reuse clients/pools per service/traffic class with clean shutdown/dispose lifecycles on app stop.

### 9.5. Separate Pools by Provider and Traffic Class

You can separate:

```text
inventory-read-pool
inventory-write-pool
payments-critical-pool
catalog-bulk-pool
```

Separating pools keeps bulk traffic from starving critical calls. Yet if all pools share one provider quota, you still need a **shared rate limiter/bulkhead**; splitting pools does not increase partner quotas.

### 9.6. Bulkheads Differ from Connection Pools

A bulkhead caps concurrent in-flight operations; a connection pool manages transport connections. Place a bulkhead ahead of pool acquisition to prevent excessive requests from piling up in transport queues. Measure:

- Permit waits and permit rejections.
- Permit hold duration (spanning full attempt/body lifecycle).
- Pool acquire wait/pending.
- HTTP attempt duration.

Never hold permits across long `Retry-After` waits; schedule retries as fresh work. Never hold JDBC transactions while waiting for permits.

### 9.7. Retry Amplification

If each logical operation retries 3 times, an outage multiplies traffic. Track:

\[
\text{amplification} = \frac{\text{HTTP attempts}}{\text{logical operations}}
\]

As this ratio climbs, the provider receives extra requests precisely while struggling, pool leases are held longer, queues swell, and timeouts multiply. Enforce bounded retries, exponential backoff with jitter, `Retry-After`, retry budgets, idempotency, and circuit breakers; never blindly retry POSTs with unknown outcomes.

## 10. DNS, TCP, TLS, Proxies, and Network Bottlenecks

### 10.1. DNS Resolution

Slow or failing DNS appears before TCP connect. Track:

- DNS lookup latency/failures.
- Resolver/CoreDNS health and cache hit/miss where available.
- `NXDOMAIN`, `SERVFAIL`, timeouts, and search-domain behavior.
- Hostname resolution discrepancies across pods/zones.
- DNS retries and TTL/refresh behavior.

A reused connection avoids per-request DNS lookups, so DNS timers fire only when resolving, not on every HTTP attempt. When DNS caches expire, simultaneous connect/latency spikes can occur.

### 10.2. TCP Connect and Socket Exhaustion

Signs:

- Rising connect timeouts/refusals/resets.
- SYN retries or elevated connection establishment times.
- Rising file descriptor usage.
- Ephemeral port/NAT/SNAT exhaustion.
- Abnormal `TIME_WAIT`/`ESTABLISHED` socket counts.
- Connection churn from clients failing to reuse sockets.

Check OS/container/proxy/LB/network telemetry; never blame the Java pool solely from an exception message.

### 10.3. TLS Handshakes and Certificates

Rising TLS latency can stem from:

- Excessive new connections from poor pool reuse.
- CPU quotas or TLS crypto overhead.
- Certificate chain validation/OCSP/CRL depending on environment.
- mTLS client certificate selection/keystore access.
- Proxy TLS termination/CONNECT behavior.

Measure connect/TLS phases where supported by transport. Never disable hostname verification or trust validation to "boost performance"; optimize connection reuse, proper TLS setup, and CPU capacity instead.

### 10.4. Proxies / Service Meshes

Outbound calls may traverse egress proxies, service mesh sidecars, gateways, or load balancers. Client-side connection timing often measures app→proxy, missing proxy→origin. Collect:

- Proxy upstream connect/queue/retry metrics.
- Sidecar CPU/memory/connection pools.
- Proxy retry/redirect policies.
- TLS termination/re-encryption.
- Egress policies/DNS routing.

If the application logs 1 attempt while the proxy fires 3 upstream attempts, include proxy retries in capacity analysis. Hidden retries distort capacity models.

### 10.5. Network Bandwidth, Packet Loss, and Payloads

An endpoint returning 10 MB JSON can be slow due to network transfer or parsing rather than server CPU. Measure:

- Request/response bytes.
- Throughput bytes/s.
- Packet retransmissions/loss where telemetry exists.
- Compression ratios and compress/decompress CPU.
- TTFB vs full-body duration.
- Slow consumers/backpressure.

Compression shrinks bytes at the cost of CPU; smaller payloads do not always yield lower latency. Benchmark with real payload distributions.

### 10.6. HTTP/2 Flow Control and Stream Contention

An HTTP/2 connection carries multiple streams, yet flow-control windows or server concurrency caps can throttle throughput. Monitor active streams/stream waits if exposed, response body rates, `RST_STREAM`, `GOAWAY`, and protocol errors. Never equate TCP socket count with request concurrency.

## 11. Target Systems: Separating Client-Side Wait from Server-Side Processing

### 11.1. Client Latency vs Server Latency

An HTTP client timer typically starts before the network call and ends per response handler/body semantics. A server processing timer usually measures from when the server receives the request until processing finishes. Both timers cover different boundaries.

```text
Client total attempt:       2.4s
Client pool acquire:        0.8s
DNS/TCP/TLS:                0.1s
Proxy/network overhead:     0.2s
Server queue + processing:  0.9s
Response body transfer:     0.3s
Decode:                     0.1s
```

Illustrative numbers; trace context or provider-side telemetry is needed to measure each phase. Without target metrics/traces, never subtract server duration from client duration and claim exact network latency.

### 11.2. Target-Side Signals

When provider telemetry is accessible:

- Request arrival rate/concurrency.
- Server queue wait and worker saturation.
- CPU, heap/GC, DB pools, and internal dependencies.
- Rate limits/quotas and 429/503s.
- Server processing p50/p95/p99.
- Response body size/streaming duration.
- Errors, circuit breaker, and retry behavior.

If server p99 rises before client pool pending, target slowdown is likely the root cause. If client acquire wait climbs before requests even reach the provider, the bottleneck is local.

### 11.3. 429, 503, and 504

| Status | Possible Source | Diagnosis |
| --- | --- | --- |
| 429 | API quota/rate limiter at origin or gateway | Quotas, bursts, per-key limits, `Retry-After` |
| 503 | Origin/gateway unavailable, overload, maintenance | Target saturation, deploys, circuit breakers |
| 504 | Gateway/proxy timeout waiting on upstream | Upstream latency or proxy timeout budget |

Statuses can originate from proxies rather than the origin. Inspect response headers, gateway trace IDs, and server-side logs if available. Never classify purely by status code while ignoring hops.

### 11.4. Provider Quotas Do Not Equal Connection Counts

Quotas may track requests/second, concurrent requests, tokens/minute, bytes/day, or business operations. One HTTP/2 connection can generate many requests; multiple pools can share one API key. Enforce shared limiters per provider/account/tenant policy rather than inferring quotas from connection counts.

### 11.5. Idempotency and Retries Under Target Saturation

When the target slows down, client retries raise load and risk duplicate side effects. For POSTs:

- Maintain a stable idempotency key per logical operation.
- Separate definite rejections from unknown outcomes.
- Never retry side-effecting calls unless the contract supports deduplication/status lookup.
- Respect `Retry-After`, deadlines, jitter, and retry budgets.
- Monitor attempts/logical operation and provider dedupe metrics if available.

Performance must be optimized alongside correctness; raising throughput by generating duplicate payments/reservations is a failure.

## 12. Metric Contracts and Performance Dashboards

### 12.1. Metrics by Layer

| Layer | Recommended Metrics | Answers |
| --- | --- | --- |
| Business operation | throughput, success/error, p50/p95/p99 | How are users impacted? |
| HTTP attempts | attempts/s, attempts/operation, status, timeouts, retries | Is retry amplification happening? |
| CPU | process CPU, container usage/throttling, run queue | Is compute or scheduling limiting? |
| Heap/GC | used/committed/max, allocation rate, GC pauses/CPU | Is memory pressure adding latency? |
| Native/direct | RSS, direct buffers, NMT, FD count | Why is process memory growing while heap is flat? |
| Threads | live/peak, executor active/queued/rejected | Worker starvation or thread explosion? |
| Event loop | pending tasks/lag, blocked stacks | Is the I/O loop blocked? |
| JDBC pool | active/idle/pending/acquire/usage/timeouts | Are DB resources held too long? |
| HTTP pool | active/idle/pending/acquire/connect/churn | Is client transport saturated/leaked? |
| Queue/bulkhead | depth, oldest age, wait, inflight, rejected | Which layer holds waiting work? |
| Network | DNS/connect/TLS, bytes, resets/retransmits | Are connections or data transfer slow? |
| Target | server p95/p99, queues, quotas, 429/503s | Is upstream the bottleneck? |

### 12.2. Logical Timers and HTTP Timers

Place a business-operation timer at the service boundary:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

public final class OperationTimer {
    private final MeterRegistry registry;

    public OperationTimer(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return action.get();
        } catch (RuntimeException | Error ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(Timer.builder(
                            "integration.operation.duration")
                    .tag("operation", operation)
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
```

This example measures **synchronous method duration**, including blocking waits inside the method; if a method returns `CompletableFuture`/`Mono` immediately, the timer stops before async work completes. For async/reactive code, bind timers to completion/error/cancel signals and distinguish caller wait from background workflow lifetimes. Never put raw exception messages into tags.

### 12.3. HTTP Attempt Timer

HTTP connectors/observations should measure individual attempts with low-cardinality tags:

```text
client="inventory"
operation="reservation.create"
method="POST"
uri="/v1/reservations"
status="2xx|4xx|5xx|IO_ERROR"
outcome="success|timeout|connect_error|cancelled"
protocol="http1.1|h2|unknown"
```

Never put full URLs, order IDs, tenant IDs, tokens, idempotency keys, or request bodies into metric labels. Store necessary correlation details inside redacted, access-controlled traces/logs.

### 12.4. Pool Metrics Must Match the Actual Implementation

| Client | Public/Typical Data | Limitations |
| --- | --- | --- |
| Apache HC5 classic | `PoolStats`: leased, available, pending, max | Snapshot; acquire duration requires extra instrumentation |
| OkHttp | Dispatcher running/queued calls; ConnectionPool total/idle | Async queue differs from sync execution; socket count differs from HTTP/2 streams |
| Reactor Netty | `ConnectionProvider` active/idle/pending/max and timers if metrics enabled | Names/availability vary by version; HTTP/2 stream count separate |
| JDK HttpClient | Per-attempt timers, custom executors, JFR/JVM/network telemetry | No public per-instance general pool stats API |
| HikariCP | active, idle, pending, max, acquire/usage/timeouts | DB pool, not HTTP pool |

Never create a fake `http.pool.pending` meter from futures waiting in an application queue. If exact pool stats aren't exposed, name it `application.queue.pending` and state its scope.

### 12.5. Cardinality and Histograms

Pick buckets aligned with SLOs, e.g., 10 ms, 25 ms, 50 ms, 100 ms, 250 ms, 500 ms, 1 s, 2.5 s, 5 s, 10 s; tailor to real operations. Enable histograms for timers needing p95/p99 while controlling series counts. Never generate separate percentiles per dynamic URL or tenant.

In Prometheus, histogram buckets can be aggregated across instances before computing quantiles. Client-side percentile gauges cannot be validly aggregated like histogram buckets. Monitor time-series counts and exporter memory; observability itself can become a bottleneck.

### 12.6. Suggested Dashboard

```text
ROW 1 — User/business:
  operations/s, goodput/s, p50/p95/p99, success/error

ROW 2 — Attempts/dependencies:
  attempts/s, attempts/operation, 429/503, retry, timeout
  target p95/p99 and quota if available

ROW 3 — CPU:
  process CPU, container CPU, throttled time, run queue

ROW 4 — Memory/GC:
  heap used/committed/max, allocation rate, GC pause/CPU,
  RSS, direct buffer usage, OOM/GC overhead

ROW 5 — Pools:
  Hikari active/pending, HTTP active/pending/max,
  acquire wait and timeout

ROW 6 — Threads/queues:
  live threads, executor active/queue/reject,
  event-loop lag, app queue oldest age

ROW 7 — Network:
  DNS/TCP/TLS, connection churn, bytes/s, resets
```

Every panel needs labels/units, scope, timer boundaries, and a runbook link. Correlate metrics across identical time ranges.

## 13. Practical JVM and Runtime Observability

### 13.1. Micrometer/Actuator

Spring Boot Actuator exposes JVM/process/datasource/HTTP metrics when dependencies and registries are configured. Common meter names:

```text
jvm.memory.used
jvm.memory.committed
jvm.gc.pause
jvm.threads.live
jvm.threads.peak
process.cpu.usage
system.cpu.usage
http.client.requests
hikaricp.connections.active
hikaricp.connections.pending
```

Exact names and tags depend on Spring Boot/Micrometer versions, binders, and registries. Inspect live `/actuator/metrics` (when secured), Prometheus scrapes, and the actual meter registry; never expose Actuator endpoints publicly without authentication and network controls.

### 13.2. JFR: Targeted Profile Recording

```bash
jcmd <pid> JFR.start name=outbound-perf settings=profile duration=90s filename=/tmp/outbound-perf.jfr
jfr summary /tmp/outbound-perf.jfr
```

Focus analysis on:

- CPU samples: hot methods and call stacks.
- Allocation samples: where objects are created.
- GC events: pauses, pre/post heap, collector activity.
- Thread park/monitor contention: locks, semaphores, pool waits.
- Socket events: read/write/connect when enabled and supported.
- Safepoint events: JVM stop-the-world pauses across threads.

JFR `profile` settings record more events than `default` and produce larger files; secure files and enforce duration and retention limits. Do not assume all socket events are enabled or detailed enough across every JDK.

### 13.3. Thread Dumps

```bash
jcmd <pid> Thread.print -l
```

Or `jstack -l <pid>` depending on JDK. Compare multiple dumps to check progress. Avoid pasting raw dumps publicly: stack traces can expose hostnames, URLs, usernames, query values, or business identifiers.

### 13.4. Heap Histograms and Heap Dumps

```bash
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /secure/tmp/app.hprof
```

Histograms serve for screening; heap dumps contain sensitive data. Avoid running heap dumps during peak traffic without evaluating disk/pause/heap impact. Use a heap analyzer to trace retained paths rather than sorting solely by shallow class size.

### 13.5. Native Memory

```bash
jcmd <pid> VM.native_memory summary
```

Fully useful only if NMT was enabled at startup. Compare committed/reserved by category; cross-check RSS using OS/container metrics. NMT does not capture every third-party native allocation.

### 13.6. GC Logs

```bash
java -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags ...
```

Configure rotation/retention so GC logs never fill disks. Match clock/time markers when correlating with traces, noting that wall-clock timestamps differ from JVM uptime.

### 13.7. CPU Flame Graphs and JFR Do Not Replace Distributed Tracing

Profilers answer "where is the JVM burning CPU?"; traces answer "which service/phase is the request spending time in?"; metrics answer "how many requests suffer this and what is the trend?". No single tool answers all three.

## 14. Load Testing: Reproducing Bottlenecks Repeatably

### 14.1. Pick a Workload Model

| Model | Characteristics | Best Suited For |
| --- | --- | --- |
| Closed workload | Fixed virtual users; each waits for response before sending next | Testing concurrency and response behavior |
| Open workload | Target arrival rate independent of response latency | Evaluating queueing, overload, and SLOs under arrival bursts |
| Spike test | Rapid traffic surge over a short window | Pool warm-up, autoscaling, admission |
| Stress test | Ramp load to saturation/breaking point | Finding capacity limits and failure modes |
| Soak test | Sustained moderate/high load | Memory leaks, connection churn, pool degradation |
| Endurance test | Representative workload over long durations | GC behavior, cache growth, periodic tasks |

Closed workloads carry coordinated omission risk: when the system slows, virtual users send fewer requests, underestimating latencies of requests that would have arrived during stalls. Open workloads maintain independent arrival rates; choose the model matching your question.

### 14.2. Define Realistic Scenarios

An HTTP client benchmark must specify:

- GET/POST/PUT ratios and request body sizes.
- Response body sizes, compression, and JSON complexity.
- HTTP/1.1 vs HTTP/2; keep-alive/pool reuse.
- DNS/TLS/proxy paths and connection warm-up.
- Provider latency distributions (p50/p95/p99) and quotas.
- Retry/redirect/error mixes.
- Pod/instance counts, CPU/memory limits, and DB pools.
- Cache hit/miss ratios, token refreshes, and logging/tracing overhead.

A loopback benchmark sending 100-byte GETs does not represent a production workflow with TLS, auth, 2 MB JSON, DB writes, and provider quotas.

### 14.3. Warm-Up and JIT

The JVM executes JIT compilation, class loading, connection establishment, and caching. Firing load tests immediately after startup measures cold startup/warm-up rather than steady state. Separate:

1. Cold-start/warm-up measurements.
2. Steady-state throughput/latency.
3. Sustained load/soak.
4. Recovery after overload/GC/connection resets.

Do not ignore cold starts if production uses scale-to-zero/autoscaling or frequent pod restarts; measure them separately.

### 14.4. Step Up Load Gradually

```text
50 req/s  -> 5 min
100 req/s -> 5 min
150 req/s -> 5 min
200 req/s -> 5 min
250 req/s -> stop when SLO/resource guardrail fails
```

Illustrative only. Each step must run long enough for pools/queues/GC to reach observable states. Record latency percentiles, goodput, resource saturation, and errors. Stop ramping if real providers risk impact; use mocks/staging or approved quotas.

### 14.5. Locating the Saturation Point

Capacity is not the peak requests/s right before the process crashes. Choose the operating point where:

- Goodput scales nearly linearly with offered load.
- p95/p99 stays within SLO.
- Queue/pool waits do not grow uncontrollably.
- Error/retry rates remain within budget.
- CPU/GC/memory/DB/target retain needed headroom.

When throughput flattens while latency/queues climb, the system has hit saturation. Measure per provider/operation class so bulk traffic doesn't mask critical paths.

### 14.6. Client Benchmarks vs Target Benchmarks

Use mock servers with deterministic latency distributions to isolate client-side resources. Then test against sandbox targets to measure network/proxy/target effects. Both benchmarks answer different questions; never substitute loopback numbers for provider performance.

### 14.7. Keep Load Tests Safe

- Use isolated test tenants/data and dedicated idempotency keys.
- Enforce caps on request rate, concurrency, and duration.
- Never run POSTs creating real payments/reservations without sandbox authorization.
- Enforce egress allowlists so tests never accidentally hit production.
- Abort when quota/error/latency guardrails trip.
- Never let the load generator become the bottleneck; monitor generator CPU/network.

## 15. Microbenchmarks, Macrobenchmarks, and Profiling

### 15.1. JMH for CPU-Bound Code

JMH fits small isolated snippets like JSON mapping, checksums, header normalization, or object transformations. It does **not** automatically simulate network latency, DNS, TLS, connection pools, provider quotas, or end-to-end request load.

Skeleton benchmark example:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class MappingBenchmark {
    private final String json =
            "{\"id\":\"item-42\",\"available\":true}";

    @Benchmark
    public ItemDto decode() throws Exception {
        return configuredObjectMapper.readValue(
                json, ItemDto.class);
    }
}
```

This skeleton assumes `configuredObjectMapper` and `ItemDto` are declared appropriately in benchmark state; never create a new `ObjectMapper` per invocation when measuring the app's configured shared mapper. JMH requires proper warm-up, measurement iterations, forks, and GC profilers. Never compare two microbench runs on noisy hosts as production capacity figures.

### 15.2. Never Microbenchmark Uncontrolled Side Effects

JMH can optimize away code whose output is unused; setup/teardown, input state, and `Blackhole` usage must be sound. Never use JMH to fire thousands of payment POSTs at real partners. Microbenchmarks reveal only CPU/memory behavior of isolated code.

### 15.3. End-to-End Macrobenchmarks

Use load generators like Gatling, k6, wrk/vegeta, or custom harnesses to drive traffic through the full HTTP client stack inside the app/test service. Monitor both client and target. A 1-thread, 1-connection benchmark cannot expose queue contention or tail latency.

### 15.4. Multi-Axis Before/After Comparisons

```text
Change: switch response buffering -> streaming
Compare:
  p50/p95/p99 logical latency
  goodput / success rate
  allocation bytes per operation
  heap live set / GC CPU
  direct buffer usage
  HTTP connection hold duration
  CPU and target request rate
```

A change reducing heap allocations may lengthen connection hold times or raise CPU. Never judge an optimization by a single metric.

### 15.5. Statistical Discipline

- Keep workload/profile/environment identical.
- Collect adequate samples for p99; p99 from 100 samples is unstable.
- Run multiple iterations and inspect distributions/variance.
- Record commit/config/JDK/container/provider versions.
- Measure baseline and treatment under identical conditions or controlled A/B ordering.
- Never drop outliers without understanding their origin.
- Use confidence intervals/statistical tools when comparing small differences.

## 16. Fault Injection: Reproducing the Exact Symptom to Test Hypotheses

### 16.1. Fault Injection Matrix

| Fault | Safe Simulation | Metrics to Observe |
| --- | --- | --- |
| CPU saturation | Bounded CPU-bound test workers | CPU, throttling, executor queue, p99 |
| High allocation | Bounded large DTOs/buffers | Allocation rate, GC, heap |
| Retained objects | Held references in test fixture | Post-GC live set, heap histogram |
| Long GC pauses | Controlled heap pressure/test JVM | GC pauses, safepoints, event-loop lag |
| Thread starvation | Bounded executor with latch | Active, queue age, rejects |
| HTTP pool exhaustion | Max connections=1 + delayed response | Active, pending, acquire timeouts |
| Slow origin | Mock server delay/slow body | TTFB/body, connection lifetime |
| DNS failure | Controlled resolver/test hostname | DNS errors/duration |
| TCP connect failure | Isolated firewall/proxy fixture | Connect timeouts/refusals |
| TLS handshake failure | Test CA/hostname mismatch | TLS errors, handshake duration |
| Packet loss | Network namespace/proxy tool in test | Retransmits, connect/read latency |
| Provider 429/503 | Mock responses with `Retry-After` | Attempts, retries, quotas, queues |
| Slow DB query/lock | Test DB with controlled lock | Hikari pending, DB lock wait |
| Response leak | Omit close in negative test only | Leased connections, pending |
| Cancellation | Cancel future/subscription mid-body | In-flight, releases, orphan work |

Fault injection must be confined to authorized local/test/staging environments. Never induce CPU exhaustion, packet loss, or traffic floods on production providers.

### 16.2. Bounded CPU Load Tests

A test can run a CPU-bound workload with finite workers, measuring CPU/queue/latency and stopping on timeout. Avoid infinite loops or unconstrained load generators. The goal is verifying how goodput degrades and queues grow under tight CPU budgets without destabilizing CI hosts.

### 16.3. Heap/Allocation Pressure

In tests, step up request/response payload sizes and bounded concurrency. Monitor bytes allocated/operation, GC pauses, peak heap, and RSS. Stop well before OOM; never use OOM crashes as test pass criteria.

### 16.4. Slow Response Bodies

Mock server sends headers immediately but streams body chunks slowly. Inspect:

- Header latency vs full-body duration.
- HTTP stream/connection hold time.
- Buffer/direct memory growth.
- Consumer backpressure.
- Cancellation cleanup and connection reuse.

### 16.5. Provider Saturation

Mock target returns 429/503 at fixed ratios or ramps p99 delay. Inspect circuit breakers, retry budgets, `Retry-After`, bulkheads, and goodput. The desired outcome is **controlled deferral/fail-fast**, without traffic amplification.

## 17. Evidence-Based HTTP Client Optimization

### 17.1. Reuse Clients and Connection Pools

Reuse JDK `HttpClient`, Apache `CloseableHttpClient`, `OkHttpClient`, Reactor Netty `ConnectionProvider`, and Spring `RestClient`/`WebClient` per service/traffic class. Instantiating per request breaks keep-alive/TLS reuse and increases resource churn. Manage shutdown/dispose lifecycles in the application context.

### 17.2. Tune Pools Based on Service Time and Quotas

Set concurrency caps based on:

- Target service quotas/concurrency limits.
- Measured p95/p99 latency.
- Application CPU/thread capacity.
- Response body sizes/streaming durations.
- Replica counts and per-replica pools.
- HTTP/2 stream behavior.

If each pod configures max pool 64 across 20 pods, the provider may receive up to 1,280 concurrent connections/streams (excluding retries and other clients). Size across the **entire fleet**, not just one pod.

### 17.3. Reduce Payloads and Allocations

- Select only needed response fields (projection/field selection) where APIs support it.
- Use pagination instead of giant payloads.
- Stream files/binaries instead of full buffering.
- Cap decompressed sizes against compression bombs.
- Avoid serializing/deserializing the same payload repeatedly.
- Limit raw body logging.
- Choose suitable DTOs and efficient mappers, measuring before swapping.

### 17.4. Batching and Fan-Out

If an operation calls 20 endpoints sequentially, total latency roughly sums all waits. Parallel fan-out cuts wall time yet raises concurrency, pool pending, and provider quota consumption. Batch endpoints reduce round trips where contracts allow, though payloads grow and partial-failure semantics change.

```text
Sequential:
  20 calls x 100ms ~= 2s (excluding overhead)

Parallel:
  20 calls concurrently ~= 100ms in ideal case
  but consumes 20 slots and may overload target

Batch:
  1 call with 20 items
  lower round-trip count, different payload/partial-failure semantics
```

Evaluate concurrency/batching against quotas, failure handling, idempotency, and body sizes; never assume parallel is always superior.

### 17.5. Caching Where Semantics Permit

Caching cuts target traffic and latency, provided you:

- Respect TTL/ETag/Cache-Control contracts.
- Partition by tenant/auth scope for private data.
- Invalidate when mutations occur.
- Never cache 401/403s or sensitive responses outside policy.
- Measure hit/miss/staleness rates and memory footprint.

Never use caches to hide outages by serving stale data without business consent.

### 17.6. Compression vs CPU Trade-Off

Gzip/Brotli reduces network bytes while increasing CPU and memory. Benchmark with real payloads, CPU quotas, and target behavior. Measure wire bytes, decoded bytes, CPU/operation, and body completion; cap decompressed sizes to prevent resource exhaustion.

### 17.7. Timeouts and Deadlines

Configure distinct timeouts for:

- Application queueing/admission.
- Connection pool acquisition.
- DNS/TCP/TLS.
- Response headers/body idle reads.
- Overall logical operations.

Retry/backoff logic must consume remaining overall deadline, never resetting timeouts per attempt. Short timeouts do not automatically halt upstream processing; side effects may have committed, requiring idempotency/status lookups.

### 17.8. Never Use Timeouts as Capacity Knobs

Raising response timeout from 2 to 30 seconds lowers immediate errors yet holds threads/connections/streams far longer, inflating in-flight concurrency and memory. Choose timeouts per SLA/target contract; when downstream lags, failing fast or deferring beats holding every resource hostage.

## 18. Common Performance Anti-Patterns

### 18.1. Raising `maxConnections` When Origin Is Slow

**Issue:** spawns more concurrent requests, risking provider 429/503s and holding extra sockets.  
**Fix:** measure origin latency/quotas/body lifecycles; size bulkheads and pools for fleet-wide capacity.

### 18.2. Raising Hikari Max Because Pending Is High

**Issue:** the DB is already saturated or transactions hold connections across HTTP calls.  
**Fix:** measure query/lock/transaction ages and shorten transactions before sizing the pool.

### 18.3. Enlarging Heap to Cure an Allocation Storm

**Issue:** larger heaps lengthen collections or merely delay OOM when queues/buffers remain unbounded.  
**Fix:** measure allocations/live set/retained paths; bound payloads and queues.

### 18.4. Watching Average Latency Only

**Issue:** p99 and timed-out cohorts are concealed.  
**Fix:** histograms, percentiles, sample counts, and same-boundary comparisons.

### 18.5. Assuming 100% CPU Means Target Is Fast/Fine

**Issue:** CPU may be quota-throttled or burned in GC/serialization.  
**Fix:** JFR/CPU profiles, process/container metrics, and goodput.

### 18.6. Assuming Low CPU Means the App Is Healthy

**Issue:** threads may be stalled on pools, network, locks, or DB.  
**Fix:** wall-clock traces, thread dumps, and queue/pool pending metrics.

### 18.7. Creating a New HTTP Client Per Request

**Issue:** loses connection reuse, causes TLS churn, and inflates threads/pools.  
**Fix:** lifecycle-managed shared clients and named pools.

### 18.8. Using Unbounded Queues

**Issue:** memory climbs, deadlines miss, GC spikes, OOM looms.  
**Fix:** bounded queues, admission control, oldest-age metrics, and durable deferral.

### 18.9. Immediate Retries Without Backoff

**Issue:** retry storms inflate attempts/operation and crush struggling targets.  
**Fix:** exponential backoff + jitter, budgets, `Retry-After`, and idempotency.

### 18.10. Calling JPA on the Event Loop

**Issue:** blocking callbacks stall many concurrent connections.  
**Fix:** bounded scheduler offloading or reactive DB; monitor event-loop lag.

### 18.11. Buffering Entire Files/Responses

**Issue:** heap/direct memory scales with `body size × concurrency`.  
**Fix:** bounded streaming, size caps, backpressure, and cleanup.

### 18.12. Failing to Close Response Bodies

**Issue:** connections/streams remain pinned; pool pending climbs.  
**Fix:** explicit resource ownership, try-with-resources, and cancellation tests.

### 18.13. Treating HTTP/2 Connection Count as Request Concurrency

**Issue:** multiple streams multiplex over one socket.  
**Fix:** measure in-flight attempts/streams and stream lifetimes.

### 18.14. Treating Connect Time as Full HTTP Latency

**Issue:** reused connections skip connect events; server/body/decode still consume time.  
**Fix:** phase decomposition and exact timer boundaries.

### 18.15. Disabling TLS Verification to Cut Handshake Overhead

**Issue:** breaks peer authentication; invalid optimization.  
**Fix:** connection reuse, proper trust chains, transport TLS session reuse; keep hostname verification enabled.

### 18.16. Measuring Metrics with Dynamic Labels

**Issue:** explodes cardinality, heap, and exporter overhead.  
**Fix:** provider aliases, URI templates, and fixed outcome labels.

### 18.17. Load Testing Only on Loopback

**Issue:** skips DNS/TLS/proxy/network/provider quotas.  
**Fix:** use loopback to isolate clients; use staging/sandboxes for full-path evaluation.

### 18.18. Running Benchmarks Without Warm-Up

**Issue:** measures JIT/class loading/connection setup instead of steady state.  
**Fix:** separate cold-start, warm-up, and steady-state runs.

### 18.19. Changing Multiple Configs Simultaneously

**Issue:** impossible to tell which knob improved or regressed behavior.  
**Fix:** one variable at a time, controlled experiments, saved baselines.

### 18.20. Relying on Single Gauge Snapshots

**Issue:** misses bursts and queue spikes between scrapes.  
**Fix:** queue-wait timers/histograms, timeout/reject counters, and appropriate scrape intervals.

### 18.21. Raising Thread Count to Fix Event-Loop Blocking

**Issue:** still blocks event loops; extra threads don't fix callback placement.  
**Fix:** remove blocking or use controlled offloading; verify thread names/stacks.

### 18.22. Using Virtual Threads as Unlimited Concurrency

**Issue:** DB/HTTP pools and providers remain finite.  
**Fix:** admission/bulkheads, deadlines, rate limiters, and capacity tests.

### 18.23. Not Monitoring the Load Generator

**Issue:** saturated generator CPU/network silently under-drives offered load.  
**Fix:** distributed load generation; monitor generator CPU/network and dropped iterations.

### 18.24. Counting Any 200 Response as Goodput

**Issue:** HTTP 200 can be stale/partial/wrong-tenant, fail body decoding, or fail downstream commits.  
**Fix:** measure business completions and correctness outcomes.

### 18.25. Optimizing One Pod While Ignoring Fleet Totals

**Issue:** 64 connections/pod × 30 pods = 1,920 outbound connections.  
**Fix:** capacity planning across replicas/autoscaling/provider quotas and shared rate budgets.

## 19. Case-Study Exercises and Guided Answers

### A — CPU 95%, HTTP p99 Rising, Provider p99 Stable

Container CPU is near quota; JFR shows Jackson deserialization and validation dominating samples.

**Answer:** Suspect an in-app CPU bottleneck. Measure allocated bytes/request, response sizes, and CPU/operation; optimize DTO/mapping/validation or cap concurrency. Do not expand the HTTP pool since the provider is healthy and local compute is the constraint.

### B — CPU 15%, Rising Pool Pending

HTTP pool `leased=max`, pending acquire p99=2 seconds, target server p95=80 ms.

**Answer:** Suspect connection holds/leaks, pool sizing, app admission, or protocol capacity. Inspect response body closing, HTTP/2 stream limits, in-flight attempts, and acquire waits. Do not add CPU threads before identifying why the pool is full.

### C — Heap Hits 70% Then 95% After Each Traffic Wave

GC runs constantly; post-GC live set climbs steadily over hours.

**Answer:** Likely retained objects/caches/queue leaks. Capture a safe histogram and heap dump, inspect dominator/retained paths, and check response buffers/futures/`ThreadLocal`s. Raising heap only postpones failure.

### D — Heap Stable Yet Container Gets OOMKilled

RSS climbs while heap used looks normal; no dashboard tracks direct buffers/native memory.

**Answer:** Inspect direct buffers/Netty allocators, thread stacks, native libraries, mmap, and cgroup memory. Use NMT if enabled plus OS metrics; do not assume a heap leak.

### E — 1.2-Second GC Pauses Every Minute

HTTP p99 spikes in lockstep with pauses.

**Answer:** Correlate GC logs/JFR/safepoints with request traces; check allocation rate, live set, and large objects. Reduce allocations or tune collector/heap for the workload after benchmarking—not by merely raising timeouts.

### F — Rising Event-Loop Lag Despite Low Process CPU

Thread dumps show Netty event-loop threads waiting on synchronous JDBC calls.

**Answer:** Blocking I/O on the event loop. Offload JPA onto a bounded scheduler or move to reactive DB; measure scheduler queues and Hikari pending. Adding event-loop threads does not fix the root cause.

### G — Executor `active=max`, Queue Age 10 Seconds

HTTP pool shows plenty of idle connections.

**Answer:** Bottleneck sits ahead of transport inside the executor. Inspect task durations, thread stacks, and CPU; look for blocking DB, CPU work, or nested future waits. Do not expand the HTTP pool.

### H — Hikari Pending Climbs Alongside HTTP Latency

Code opens `@Transactional` before calling RestClient, holding an order lock while the provider takes 5 seconds.

**Answer:** Transaction holds JDBC resources/row locks across a network wait. Split into short intent transaction, HTTP call outside transactions, and short finalize transaction; use CAS/idempotency/reconciliation.

### I — New TCP Connections Roughly Equal HTTP Attempts

TLS handshake time climbs; the client factory is constructed inside each method call.

**Answer:** Client/pool is not reused. Share a lifecycle-managed client, measure connection reuse/TLS churn, and compare p95/CPU/FDs.

### J — 429s Surge After Scaling Replicas

Each pod caps at 50 requests; autoscaling jumped from 4 to 20 replicas.

**Answer:** Fleet concurrency budget jumped from ~200 to 1,000 (excluding retries), breaching provider quota. Enforce shared rate limiters/provider-wide concurrency budgets and autoscaling-aware capacity planning.

### K — 504 from Gateway, Zero Requests in Target Server Logs

Client p99 is high; the proxy reports upstream connect timeouts.

**Answer:** Bottleneck between gateway and target (DNS/TCP/network/egress) or gateway routing; do not blame origin app processing. Collect proxy connect metrics and network telemetry.

### L — Fast 200 Responses, Slow Business Operations

HTTP timer=100 ms, subsequent DB commit takes 4 seconds.

**Answer:** The HTTP client is not the bottleneck. Measure downstream DB transactions/locks/queries, not just `http.client.requests`. Goodput/business timers must cover persistence.

### M — Average Latency Drops, p99 Climbs

Normal requests speed up while 1% hit pool timeouts.

**Answer:** Skewed tail distribution; inspect p95/p99/histograms, pool pending, timeout cohorts, and operation labels. Averages hide tails.

### N — Retries Triple Attempts/s

Provider 503s climb; the client retries 3 times immediately with no jitter.

**Answer:** Retry amplification. Enforce bounded retry budgets, exponential backoff+jitter, `Retry-After`, circuit breakers, and idempotency. Track goodput, not just attempts.

### O — 20 MB JSON Responses

Client uses `bodyToMono(String.class)`, parses into an object graph, then maps again.

**Answer:** Buffer/copy/allocation pressure. Switch to streaming or pagination/projection, cap body/decompressed sizes, eliminate duplicate mapping/logging, and benchmark allocated bytes/op.

### P — Thread Count Jumps Into the Thousands

A `newCachedThreadPool` is created per tenant integration.

**Answer:** Executor lifecycle/thread explosion. Reuse bounded executors per traffic class, cap per-tenant concurrency, instrument threads/queues/rejections, and shut down cleanly.

### Q — Virtual Threads Raise Concurrency Yet Hikari Times Out

Post-migration, incoming requests effortlessly open concurrent blocking DB/HTTP calls.

**Answer:** Virtual threads cut thread cost without growing DB pools or provider quotas. Add admission control, DB/HTTP bulkheads, and deadlines; capacity-test the full stack.

### R — Pool `active=max` Yet Throughput Remains Steady

Pool `pending=0`, p99 meets SLO, offered load is stable.

**Answer:** Pool runs near capacity without necessarily bottlenecking. Watch headroom and burst behavior; do not page solely because `active=max` momentarily.

### S — p99 Climbs with CPU Throttling

Pod process CPU looks like 60%, yet throttled time is high.

**Answer:** Compare process CPU against container quotas/throttled periods; spare host CPU cannot push a pod past its cgroup limit. Tune CPU requests/limits per capacity and cluster policies.

### T — Target p99 Normal, Client Connect p99 Climbs

DNS lookup durations rose after a CoreDNS change.

**Answer:** DNS/network resolution bottleneck ahead of HTTP requests. Check DNS failures/caches/TTLs, resolver metrics, and per-pod discrepancies; do not tune the target server.

### U — Hikari Healthy, HTTP Pool Healthy, High Queue Age

Executor queue depth is shallow yet oldest job age hits 45 seconds.

**Answer:** Jobs may be stuck/starved in durable queues, partitions/priorities, or worker leases. Measure queue oldest age, per-class progress, worker ownership, and retries.

### V — Load Test Reports 1,000 req/s Yet Server Sees Only 400

Load generator hits 100% CPU with saturated network.

**Answer:** Generator is the bottleneck; offered load fell short of target. Scale/distribute generators, monitor dropped iterations and network, and never claim app capacity=1,000.

### W — Loopback Benchmark Runs 10x Faster Than Sandbox

Loopback lacks TLS, proxies, DNS, and provider quotas.

**Answer:** The two tests measure different scopes. Loopback isolates client CPU/pooling; sandbox measures end-to-end network/target paths. Never extrapolate loopback throughput straight to production.

### X — Request Cancelled Yet Active Lease Does Not Drop

WebClient stream cancelled mid-body; cleanup is broken.

**Answer:** Inspect `DataBuffer`/response lifecycles and connection/stream releases. Verify cleanup per transport semantics; distinguish idle keep-alive sockets from leaked in-flight streams.

### Y — Heap Dump Shows Millions of Completed `CompletableFuture`s

Callbacks capture large response DTOs; a cache holds futures without eviction.

**Answer:** Trace retention paths/dominators, drop stale references, and bound future caches by TTL/size—don't merely swap GC collectors.

### Z — Raising Response Timeout Cuts Errors Yet Spikes Memory

Slow requests hold connections/threads longer.

**Answer:** Higher timeouts lengthen in-flight lifetimes, raising queues/heap/connection holds. Pick deadlines aligned with SLOs, apply bulkheads/deferral/fail-fast, and fix target latency.

## 20. Runbook: Sudden HTTP Client p99 Spike

### Step 1 — Confirm Impact and Scope

Gather:

```text
service / pod / provider alias / operation
start time / deploy or config change
logical operations/s and goodput/s
HTTP attempts/s and attempts per operation
p50/p95/p99 and timeout/error rate
affected traffic classes
```

Never start from one rigid assumption like "provider is down." Scope whether the issue hits one endpoint, pod, zone, client pool, or the entire fleet.

### Step 2 — Decompose Latency

Compare:

- Application queue/admission wait.
- Executor wait.
- HTTP pool acquire.
- DNS/TCP/TLS/proxy.
- Time to response headers.
- Full-body transfer/stream consumption.
- Decode/validation.
- DB transaction/commit.
- Target server queue/processing.

If a transport omits a phase, mark it unknown; use traces, server telemetry, or controlled tests to confirm. Never infer server processing by subtracting client latency blindly.

### Step 3 — Inspect Resource Metrics in the Same Time Window

| Resource | Questions |
| --- | --- |
| CPU | Process/container usage? Throttled? Hot methods? |
| Heap/GC | Allocation rate? Live set after GC? Pauses? |
| Native | RSS/direct buffers/threads/FDs? |
| Thread pool | Active/max? Queue age? Rejections? |
| Event loop | Lag/pending? Blocking stacks? |
| Hikari | Active/pending/acquire/transaction age? |
| HTTP pool | Leased/idle/pending/acquire/connection churn? |
| Application queue | Depth/oldest age/fairness/deferred? |
| Target | p95/p99, queues, quotas, 429/503s? |

### Step 4 — Identify the First Rising Signal

```text
target p99 rises first -> active HTTP leases rise -> pool pending
  => likely upstream slowdown

CPU throttling rises first -> event-loop lag -> pool pending
  => likely local CPU scheduling bottleneck

heap/allocation rises first -> GC pauses -> event-loop and worker delay
  => likely memory/GC pressure

executor queue rises first while HTTP pool idle
  => likely worker/executor bottleneck

Hikari pending rises while HTTP wait occurs inside transaction
  => likely DB resources held during network wait
```

These are suggestive patterns; verify with trace/thread/JFR evidence before declaring root cause.

### Step 5 — Mitigate the Bottlenecked Resource

| Confirmed Root Cause | Controlled Mitigation |
| --- | --- |
| CPU hot path | Cut work/serialization, scale CPU per capacity, cap concurrency |
| CPU throttling | Tune requests/limits or scheduling after benchmarking |
| Allocation/heap pressure | Bound payloads/buffers/queues, stream, cut copies |
| GC pauses/retained objects | Fix allocation/live-set retention before tuning GC flags |
| Executor saturated | Bounded queues/admission, fix blocking tasks, scale workers carefully |
| Event loop blocked | Remove blocking or offload boundedly; check CPU/GC |
| JDBC pool saturated | Shorten transactions, tune queries/locks, size pool after measuring |
| HTTP pool saturated | Fix slow upstream/leaks, cap concurrency, tune pool with benchmarks |
| DNS/TCP/TLS | Fix resolver/network/proxy/connection reuse |
| Target quota/overload | Rate limit, `Retry-After`, backoff, circuit breaker, defer |

Never enlarge every pool at once. When a provider is overloaded, lowering concurrency often restores goodput and latency better than raising client capacity.

### Step 6 — Protect Correctness During Overload

- Never drop critical outbox/payment/reservation jobs.
- Never retry unknown-outcome POSTs with a new idempotency key.
- Never mass-kill transactions without assessing remote side effects.
- Never strip TLS verification or widen egress to cut connect errors.
- Never disable critical metrics/traces for CPU savings without measuring overhead first.
- Return explicit overloaded/deferred outcomes when deadlines cannot be met.

### Step 7 — Verify Recovery

```text
business goodput recovers
logical p95/p99 return within SLO
queue oldest age falls
pool pending/acquire timeout decreases
CPU throttling / GC overhead / event-loop lag stabilizes
attempts per operation returns toward baseline
provider 429/503 returns to expected range
critical operations reconcile and complete
```

Never declare recovery merely because queue depth hit zero if traffic is being dropped or workers halted.

### Step 8 — Regression Prevention and Post-Incident

Document:

- Root cause and evidence (traces/JFR/metrics/target logs).
- First signal and causal sequence.
- Mitigation and side effects.
- Fleet-wide capacity assumptions/limits.
- Reproducer tests, fault injection, and expected metrics.
- Dashboard/alert/runbook updates.

## 21. Production Performance Checklist

### Workload and SLOs

- [ ] Separate logical operation SLOs and HTTP attempt metrics.
- [ ] Track p50/p95/p99, goodput, errors/timeouts, and attempts per operation.
- [ ] Workload profile covers method/body/response size/protocol/auth/retries.
- [ ] Capacity model accounts for replicas, per-pod pools, and provider-wide quotas.
- [ ] Cold-start and steady-state behaviors are characterized.

### CPU and JVM

- [ ] Compare process CPU against container CPU quotas/throttling.
- [ ] Safe JFR/CPU profiling runbook and authorized personnel exist.
- [ ] Thread dumps/JFR distinguish CPU hot paths, blocking, locks, and pool waits.
- [ ] Heavy logging/serialization/crypto never block event loops.
- [ ] Track live threads and executor active/queued/rejected counts.

### Heap/GC/Native

- [ ] Track used/committed/max heap and post-GC live set.
- [ ] Measure allocation rate/bytes per operation where needed.
- [ ] Track GC pauses, frequency, CPU, and safepoint durations.
- [ ] Response bodies/queues/caches have size limits and lifecycles.
- [ ] Observe RSS/direct buffers/native memory/thread stacks/FDs.
- [ ] Protect heap dumps/native diagnostics as they may contain secrets/PII.

### Pools/Queues/Network

- [ ] Hikari active/idle/pending/acquire/usage/timeouts tracked.
- [ ] HTTP pool active/idle/pending/max/acquire/connect/churn tracked where supported.
- [ ] HTTP/2 streams are not confused with socket connections.
- [ ] Response streams are consumed/closed/cancelled cleanly.
- [ ] Executor/app queues are bounded with oldest-age/wait/rejection metrics.
- [ ] Bulkheads/rate limits enforce shared budgets and traffic-class fairness.
- [ ] DNS/TCP/TLS/proxy/network/bytes analyzed when needed.
- [ ] Target p95/p99/quotas/429/503 have telemetry sources or are marked unknown.

### Timeouts/Retries/Correctness

- [ ] Overall deadline spans admission, pool, network, body, and retries.
- [ ] Acquire/connect/response/body/DB timeouts are distinguished.
- [ ] Retry budgets/backoff/jitter/`Retry-After` are bounded.
- [ ] POST idempotency/unknown-outcome recovery exists.
- [ ] Overload policies never drop critical jobs.

### Testing and Operations

- [ ] Appropriate open/closed workload tests exist.
- [ ] Spike/stress/soak tests match business traffic mixes.
- [ ] Load generators never become bottlenecks.
- [ ] Fault injection covers CPU, allocations, GC, pools, DNS/TLS, and slow targets.
- [ ] Benchmarks record JDK/framework/transport/container/provider versions.
- [ ] Config changes are tested one variable at a time against baselines.
- [ ] Dashboards align latency decomposition and resource metrics in time.
- [ ] Alerts combine user SLOs with resource saturation.
- [ ] Runbooks, owners, and rollback plans exist for tuning changes.

## 22. Investigation Decision Flowchart

```mermaid
flowchart TD
    A["Business p95/p99 violates SLO"] --> B{"CPU near quota or throttled?"}
    B -- "Yes" --> C{"CPU profile shows hot path?"}
    C -- "Yes" --> D["Optimize compute / reduce work / scale CPU"]
    C -- "No" --> E["Check GC, safepoints, scheduler and OS pressure"]
    B -- "No" --> F{"Heap/GC/native memory pressure?"}
    F -- "Yes" --> G["Inspect allocation, live set, buffers, RSS and dumps"]
    F -- "No" --> H{"Executor/event loop queue or lag high?"}
    H -- "Yes" --> I["Thread dumps; remove blocking; bound/offload work"]
    H -- "No" --> J{"JDBC or HTTP pool pending high?"}
    J -- "Yes" --> K{"Which pool and what holds resource?"}
    K --> L["DB locks/transactions or HTTP streams/origin wait"]
    J -- "No" --> M{"DNS/TCP/TLS/proxy slow?"}
    M -- "Yes" --> N["Resolver/network/proxy/connection reuse"]
    M -- "No" --> O{"Target queue/processing/quota slow?"}
    O -- "Yes" --> P["Rate limit, backoff, circuit breaker, provider capacity"]
    O -- "No" --> Q["Inspect decode, downstream sink and missing spans"]
    D --> R["Run controlled experiment and verify goodput/SLO"]
    E --> R
    G --> R
    I --> R
    L --> R
    N --> R
    P --> R
    Q --> R
```

This flowchart is a guide; multiple bottlenecks can coexist, and one bottleneck triggers downstream symptoms. Follow chronological order and never stop at the first elevated metric.

### 22.1. Code Review Questions

1. **Does the timer measure logical operations, HTTP attempts, headers, or full bodies?**
2. **Which resource is held while waiting, and is there an explicit queue/timeout at that boundary?**
3. **Do CPU/heap/GC/native metrics distinguish compute, allocation, and retained memory?**
4. **Is pool capacity sized for the full fleet and provider quotas?**
5. **If upstream slows down, can retry/admission policies amplify load?**
6. **Do load tests match production workloads, arrival models, warm-up, and generator capacity?**
7. **Does a mitigation improve goodput/SLOs, or merely lower a gauge by dropping work?**

## 23. Conclusion

**Detecting bottlenecks across CPU, heap, GC, pools, or target systems** requires viewing an HTTP client as a chain of finite resources. CPU can be burned by JSON, TLS, logging, or GC; heap pressure can stem from response buffering and queues; RSS can climb from direct/native buffers or thread stacks; executors/event loops can block; JDBC/HTTP pools can be held too long; DNS/TCP/TLS/proxies or the target itself can stall requests before business completion.

A trustworthy process starts from business SLOs and **latency decomposition**, then cross-references throughput/goodput, attempts, queue age, CPU/throttling, heap/allocation/GC, thread states, pool metrics, network phases, and target telemetry. JFR, CPU profilers, thread dumps, heap analysis, and network traces are chosen to answer concrete questions. Load tests must mirror real traffic mixes, payloads, retries, protocols, and arrival models; loopback tests isolate clients while sandbox tests validate full paths.

**Final principle:** never inflate pools, threads, heap, or timeouts simply because one gauge looks high. Find the first stage that slowed down, identify which resource is held, reproduce with a controlled experiment, change one factor, and re-measure **goodput, tail latency, correctness, and headroom**. A fast system is one that completes valid work within SLOs using bounded resources and controlled overload handling.
