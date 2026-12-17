# Evaluating Traffic Spikes and Post-Overload Recovery Time

An integration service runs steadily at 200 requests/second. During a flash sale, traffic surges to 1,200 requests/second for 30 seconds. The HTTP client uses a bounded connection pool, the partner slows down, and calls begin timing out. Automatic retries turn one business request into three HTTP attempts. When incoming traffic returns to 200 requests/second, latency stays elevated for minutes afterward because queues haven't drained, the pool is occupied by requests already past their deadlines, and the circuit breaker flaps open and closed. Measuring only peak throughput might falsely conclude the system "handled the load well."

**Spike tolerance** and **overload recovery** are two distinct properties. A reliable HTTP client does not have to complete every request when demand exceeds capacity; it must **bound resources, shed load controllably, honor deadlines, prevent retry amplification, and return to steady state within an acceptable time**.

This lesson belongs to the **Performance** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`: building reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pooling, observability, and abnormal network testing across JDK `HttpClient`, Spring `RestClient`/`WebClient`, and underlying transports. This lesson focuses on designing and measuring reproducible spike experiments, rather than merely listing benchmark tools or tuning a single pool knob.

> **Guiding takeaway:** "How many requests/sec completed" is insufficient. Simultaneously observe **incoming demand, user outcomes, HTTP attempts, tail latency, queue/pool saturation, rejection rates, retry amplification, and time to return within stability bounds**.

## 1. Distinguishing Throughput, Offered Load, and True Capacity

Define terminology before running tests:

| Term | Meaning in This Lesson | Easily Confused With |
| --- | --- | --- |
| **Offered load** | Rate at which the load generator **attempts to issue** logical operations | Server-completed throughput |
| **Arrival rate** | Rate at which requests/operations actually reach the measured boundary | Load generator's planned rate |
| **Achieved throughput** | Operations completed per second at the evaluation boundary | Emitted HTTP attempts |
| **Goodput** | Operations completed **correctly and before deadline** per second | Total completions including errors/late responses |
| **HTTP attempt rate** | Total requests actually sent to upstream, including retries | Logical request rate |
| **Concurrency / in-flight** | Number of currently active operations | Connection count in pool |
| **Backlog/queue depth** | Work items waiting to be processed/sent | Completed requests |
| **Latency p95/p99** | Latency percentiles over a clearly defined sample set | Mean or max |
| **Recovery time** | Time to return to **and sustain** stability criteria after overload | Timestamp when load generator stops ramping |

For example, 500 logical operations/second averaging 2.4 HTTP attempts per operation generates **1,200 outbound HTTP attempts/second**. Watching only "incoming service requests" underestimates actual pressure on pools and partners.

### 1.1. Logical Operation vs HTTP Attempt

```mermaid
flowchart LR
    A["Caller: 1 logical operation"] --> B["Client adapter"]
    B --> C["Attempt 1: HTTP 503"]
    C --> D["Retry policy + backoff"]
    D --> E["Attempt 2: timeout"]
    E --> F["Retry policy + budget check"]
    F --> G["Attempt 3: HTTP 200"]
    G --> H["1 successful operation"]
```

A logical operation succeeding on the third attempt **does not erase** the cost of the first two attempts: upstream bore three processing rounds and the client held resources/latency throughout. Capture both **attempt-level** and **operation-level** telemetry.

### 1.2. Open-Loop and Closed-Loop Load Generation

- **Open-loop / arrival-rate-based:** the load generator actively schedules arrivals at a target rate without waiting for prior requests to finish before creating new ones. Useful for sudden real-world traffic surges.
- **Closed-loop / fixed virtual users:** each user sends its next request only after completing the previous one (plus think time). When the system slows, request generation slows automatically; tests can **mask** true spike pressure.

For instance, 100 virtual users whose latency jumps from 100 ms to 2 seconds suffer a steep drop in request rate even though user count didn't change. When the question is "200 up to 1,200 requests/second for 10 seconds," an **arrival-rate model** usually matches the question better.

Neither model fits every business case: interactive users with genuine think times may fit closed workloads, while webhooks, batch jobs, and message consumers produce near-open-loop arrivals. Specify the model clearly—never just write "1,000 users."

## 2. Defining Spikes and Recovery Using Timelines

Suppose valid baseline demand is 200 ops/s, surges to 1,200 ops/s for 30 seconds, then drops back to 200 ops/s.

```text
Offered logical operations / second
1200           +-------------------------+
               |       Spike phase       |
 200 ---------+                           +--------------------
       baseline   surge starts        surge ends    recovery
                t1                   t2           t3
                                                     |
                                                     stable again
```

Structure experiments into phases:

1. **Warm-up:** initialize JVM/JIT, caches, connections, and exporters within bounds; exclude from primary latency metrics if measuring steady state.
2. **Baseline:** steady baseline load long enough to establish a stable reference.
3. **Spike:** step or ramp arrivals per predefined rate schedule.
4. **Overload hold:** sustain peak load, observing saturation, rejections, and retry amplification.
5. **Recovery:** return offered load to baseline, continuing telemetry until sustainably stable.
6. **Cool-down/cleanup:** await terminal requests, stop generators/stubs, and confirm zero lingering background tasks.

### 2.1. Verifiable Definition of Time To Recover (TTR)

Let `t₂` be the timestamp when **offered load drops back to baseline** (measured at the emitter, not when the server starts seeing fewer requests). Define the recovery condition `R(t)` as simultaneously holding:

- Goodput meets at least the defined baseline threshold with acceptable error/rejection rates.
- p95 or p99 **end-to-end operation latency** stays below its limit.
- Queue depth and pending pool acquisitions return to baseline/allowed bounds.
- In-flight operations stabilize with no upward trend.
- Retry amplification and circuit state stabilize per policy.

Pick a continuous stability window `W`, e.g., 30 seconds. Then:

\[
t_{\mathrm{recover}}
= \inf\left\{t \ge t_2 :
R(u)\ \text{holds continuously over }[t,t+W]\right\}
\]

\[
\mathrm{TTR}=t_{\mathrm{recover}}-t_2
\]

**TTR must always be reported with window W and definition R.** A single good second of p95 followed by another spike is not recovery. If the system fails to recover within the observation horizon, report **TTR not reached / censored at test end**, never 0 or "5 minutes because the test stopped."

### 2.2. Example Acceptance Criteria Adaptable per SLO

| Attribute | Example Baseline | Allowed During Spike | Recovery Requirement |
| --- | --- | --- | --- |
| Offered load | 200 ops/s | 1,200 ops/s × 30 s | Return to 200 ops/s |
| Operation p95 | ≤ 250 ms | May rise, capped by hard deadline | ≤ 300 ms continuously for 30 s |
| Operation success | ≥ 99.9% | Controlled shedding acceptable per policy | ≥ 99.5% continuously for 30 s |
| Queue depth | ≤ 100 | Never exceed bounded cap | ≤ 100 continuously for 30 s |
| Pending pool acquisition | Near 0 | May rise yet remains bounded | Return near 0 |
| Retry amplification | Near 1 | Never exceed retry budget | ≤ 1.1 over 30 s window |
| TTR | N/A | Clock starts on downshift | ≤ 90 s, if chosen as SLO |

**All figures are hypothetical fixtures**, not universal norms. Replace with real SLAs, user deadlines, partner rate limits, and cost constraints. For integrity-critical workflows, shedding during spikes can be safer than chasing 100% success with unbounded queues.

## 3. Queueing Model: Exceeding Capacity Accumulates "Processing Debt"

Define:

- `λ`: arrival rate (logical operations/s or attempts/s, consistently).
- `μ`: sustainable completion/service rate in the exact same units.
- `Q(t)`: waiting work items.

In an approximate model **with no admission control, no drops, and no deadline expiry**, when `λ > μ`:

\[
\frac{dQ}{dt}\ \approx\ \lambda-\mu
\]

For example, `λ = 1,200` ops/s and `μ = 700` ops/s for 20 seconds:

\[
\Delta Q \approx (1200-700)\times20=10\,000
\]

Post-spike, if arrivals return to 200 ops/s while capacity holds at 700 ops/s, draining a 10,000-job backlog takes roughly:

\[
T_{\mathrm{drain}} \approx
\frac{10\,000}{700-200}=20\ \text{seconds}
\]

This is merely an **idealized fluid model**. In reality:

- Requests time out/cancel, get shed, or retry.
- Capacity `μ` may degrade when pools/threads/GC/remote servers saturate.
- Bounded queues reject requests.
- Fairness, priorities, and deadlines alter drain times.
- Remote servers may keep executing requests clients already cancelled.

The objective is not holding every request in a queue; it is enforcing **bounded memory and bounded wait times** so expired work stops piling up.

### 3.1. Little's Law Applies Only in Context

In steady state under consistent system boundaries:

\[
L=\lambda W
\]

Where `L` is average work in the system, `λ` is steady throughput/arrival rate, and `W` is mean residence time. At 500 requests/s with 100 ms mean:

\[
L = 500\times0.1=50
\]

Roughly 50 concurrent requests **inside the measured system**, not necessarily 50 TCP connections. During unstabilized spikes/queue growth, never plug `L=λW` second-by-second to "forecast" backlogs.

### 3.2. Concurrency Cap and Max Pending Queue Are Different Knobs

| Mechanism | What It Bounds | What Happens When Full? |
| --- | --- | --- |
| Max active connections | Sockets/connections managed by HTTP transport | Pending acquire or fail per transport |
| HTTP/2 stream limit | Concurrent streams per connection | Waits for stream or opens extra connections per policy |
| Semaphore/bulkhead | Permitted logical operations | Immediate rejection or timed acquisition |
| Executor thread pool | Blocking workers | Task queueing or rejection |
| Pending acquisition queue | Operations waiting for a connection | Acquire timeout/rejection |
| Request/deadline | Lifetime while a request retains value | Timeout/cancellation; requires cleanup |
| Rate limiter | Permitted request/attempt rate | Delay/rejection per contract |

One HTTP/2 connection can hold many concurrent streams; **"connections" does not equal "parallel requests."** Conversely, a blocking RestClient call holds a thread throughout the wait even when reusing a socket.

## 4. Define Experimental Questions Before Picking Tools

A strong test design states:

1. **Measurement boundary:** HTTP client adapter, inbound-receiving service, or fake upstream?
2. **Workload mix:** 100% GET, or 90% GET/10% POST? Body sizes and path distribution?
3. **Auth/tenants:** single synthetic token or isolated multi-tenant? Shared caches?
4. **Load model:** open-loop arrivals or closed-loop users?
5. **SLOs:** p95/p99, error budget, max in-flight, max queue, TTR.
6. **Failure modes:** latency rise, HTTP 429/503, TCP resets, handshake failures, or capacity throttling?
7. **Client config:** connection pool, timeouts, retry/backoff, redirects, TLS/proxies.
8. **Upstream capacity:** how is it simulated and where is it observed?
9. **Safety boundary:** approved localhost/staging; never fire spikes at unapproved partner production.
10. **Noise control:** warm-up, shared CI load, CPU/RAM/GC, recorder overhead, generator saturation.

Saying "the system sustains 10,000 RPS" means nothing without method mix, body sizes, upstream response profiles, latency/error distributions, and resources. Nor can you compare runs when one uses HTTP/1.1 and the other HTTP/2 or different pool configs.

### 4.1. Illustrative Workload Profile

```yaml
experiment: outbound-orders-spike
environment: isolated-staging
generator: open-loop-arrival-rate
target: application-ingress
baseline:
  arrival_rate_per_sec: 200
  duration_seconds: 120
spike:
  arrival_rate_per_sec: 1200
  duration_seconds: 30
recovery:
  arrival_rate_per_sec: 200
  observation_seconds: 180
mix:
  GET_/orders/{id}: 0.95
  GET_/catalog/{id}: 0.05
upstream_stub:
  fixed_service_time_ms: 80
  overload_policy: bounded_concurrency_and_503
success_rule:
  recovery_window_seconds: 30
  recovery_operation_p95_ms: 300
  recovery_max_error_fraction: 0.005
  recovery_max_queue_depth: 100
  recovery_ttr_seconds: 90
```

This is an **illustrative test spec**, not a config file directly loadable into k6/Gatling. Always archive client/transport versions, CPU limits, heap, max connections, max pending, retry policy, and sampling alongside results.

## 5. Load Shapes to Test—Not Just a Single Spike

| Profile | Shape | Purpose |
| --- | --- | --- |
| Steady-state baseline | Flat at baseline load | Calibrate capacity, latency, resources |
| Ramp-up | Stepwise increase | Locate knee-point/saturation threshold |
| **Step spike** | Instant jump from baseline to N× | Verify admission control and tail latency |
| Burst train | Repeated short surges | Detect backlog accumulation between bursts |
| Spike + degraded upstream | Load surges while upstream slows/503s | Test retry amplification, pool saturation |
| Spike + cancellation | Caller deadlines shorter than queue time | Verify dead-work cleanup |
| Sudden return to baseline | Abrupt drop back down | Measure TTR, queue drain, and hysteresis |
| Post-spike soak | Hold baseline longer | Catch memory/thread/socket leaks, stale breaker state |
| Cold-start spike | No warm-up prior to surge | Evaluate first-connection/DNS/JIT/scale-up |

Never run a single 5-second spike and call it sufficient: mechanisms like pool eviction, circuit breaker windows, and GC trigger after tens of seconds, and recovery can take longer than the surge itself.

### 5.1. Realistic Request Distributions Matter

The gap between:

- 1,000 GET/s to one URI with 99% cache hits, and
- 1,000 GET/s across 1,000 resource IDs hitting the partner every time,

can dwarf differences between HTTP libraries. Document cache hit/miss rates, payload sizes, compression, idempotency, body replayability, and response status mixes. For authenticated APIs, never share tokens/tenants out of scope just to inflate cache hits.

## 6. Generating Arrival-Rate Spikes with k6

For HTTP-level tests from callers to an application gateway, a load generator like **k6** can drive arrival-rate workloads. k6's `ramping-arrival-rate` schedules iterations over time rather than holding user count fixed. Each iteration typically performs one HTTP operation; if a script makes multiple calls per iteration, never equate iterations/s with logical operations/s.

### 6.1. Illustrative JavaScript Scenario

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const accepted = new Counter('logical_accepted');
const rejected = new Counter('logical_rejected');

export const options = {
  scenarios: {
    orders_spike: {
      executor: 'ramping-arrival-rate',
      startRate: 200,
      timeUnit: '1s',
      preAllocatedVUs: 600,
      maxVUs: 2000,
      stages: [
        { duration: '2m',  target: 200 },
        { duration: '1s',  target: 1200 },
        { duration: '30s', target: 1200 },
        { duration: '1s',  target: 200 },
        { duration: '3m',  target: 200 },
      ],
      gracefulStop: '30s',
    },
  },
  thresholds: {
    dropped_iterations: ['count==0'],
  },
};

const BASE = __ENV.BASE_URL;
const approvedLoopback =
  /^http:\/\/127\.0\.0\.1:[0-9]+$/.test(BASE || '');
const approvedStaging = BASE === 'https://staging.example.test';
if (!approvedLoopback && !approvedStaging) {
  throw new Error('Use only an approved local/staging target');
}

export default function () {
  // Bounded synthetic resource set; no production IDs/credentials.
  const id = 1 + ((__VU * 131 + __ITER * 17) % 1000);
  const res = http.get(`${BASE}/v1/orders/${id}`, {
    headers: {
      Accept: 'application/json',
      Authorization: 'Bearer synthetic-load-token',
    },
    tags: { endpoint: 'orders-get' },
    timeout: '2s',
    redirects: 0,
  });

  const ok = res.status === 200 &&
             typeof res.body === 'string' && res.body.length > 0;
  const controlledRejection = [429, 503].includes(res.status);
  accepted.add(ok ? 1 : 0);
  rejected.add(controlledRejection ? 1 : 0);
  check(res, {
    'response handled by contract': () => ok || controlledRejection,
  });
}
```

This illustrates a script targeting an application receiving HTTP requests. In practice:

- `BASE_URL` must point to an approved staging or stub environment, never partner production. The example permits only `http://127.0.0.1:<port>` or exact hypothetical staging hostname; replace with a real approved allowlist. Never use `startsWith(hostname)` to validate origins since prefix-matched spoofed hostnames would pass. Code-level allowlists do not replace egress/network authorization policies.
- `429`/`503` represent controlled rejections only where the contract permits; they are **not operation successes**. The `accepted` counter tracks valid successful responses per example definition.
- `check()` and custom counters do not replace full error taxonomy and deadline analysis.
- Monitor `dropped_iterations`, CPU, memory, and active VUs on the generator: without enough VUs, planned 1,200 iterations/s may never actually fire.
- Size `preAllocatedVUs` and `maxVUs` for real latency; an undersized VU cap under-drives the target.
- `gracefulStop` lets in-flight iterations wrap up after scheduling stops. Use phase timestamps rather than process exit to compute recovery.
- `res.status=0`/network failures need a separate classification branch; the script simply outlines the harness.

### 6.2. Analyze by Phase, Not Just End-of-Test Summaries

An aggregated p95 across the entire test cannot answer "how many seconds to recover." You need time series with timestamps and phase annotations:

```text
time_since_start,phase,offered_ops_s,achieved_ops_s,
goodput_ops_s,error_fraction,p95_ms,queue_depth,retry_factor
0..120,baseline,...
120..151,spike,...
151..331,recovery,...
```

Export generator, SUT, and HTTP client metrics with aligned timestamps. Compute TTR from when **offered load drops back to baseline** to the start of continuous stability, not the first dip below threshold.

### 6.3. Load Generators Can Be the Bottleneck

Symptoms: `dropped_iterations > 0`, saturated generator CPU, active VUs hitting max, insufficient sockets/ports/bandwidth, or arrival scheduling drifting off target. Rebalance VUs, distribute generators, and check resource limits rather than blaming the HTTP client for low throughput. Never scale VUs arbitrarily in shared staging.

## 7. Simulating a Finite-Capacity Upstream

If a stub always returns `200` in 1 ms on a beefy machine, experiments merely benchmark the load generator and routing layer. To test client overload behavior, the upstream needs **explicitly bounded capacity and saturation behavior**.

### 7.1. Designing a Controlled Stub

```text
Incoming HTTP request
    |
    v
Admission gate: max 40 active upstream operations
    | acquired                      | full
    v                               v
Simulated service time             503 + Retry-After
    |
    v
200 with bounded JSON payload
    |
    v
Release active slot (always, including failure)
```

The stub should record `incoming_requests_total`, `active_requests`, `admission_rejected_total`, request service time, response status, connection counts/client disconnects, and executor queue depth. **Never let the stub itself become an unmeasured bottleneck.** If its worker pool has an unbounded task queue, overload happens ahead of the admission gate and latency climbs without emitting `503`s.

### 7.2. Simple Java HTTP Stub with a Semaphore

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class LimitedPartnerStub implements AutoCloseable {
    private final HttpServer server;
    private final java.util.concurrent.ExecutorService workers;
    private final Semaphore active = new Semaphore(40);
    private final AtomicInteger rejected = new AtomicInteger();

    public LimitedPartnerStub() throws IOException {
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);
        workers = Executors.newFixedThreadPool(96);
        server.setExecutor(workers);
        server.createContext("/v1/orders", this::handle);
    }

    public void start() { server.start(); }
    public int port() { return server.getAddress().getPort(); }
    public int rejectedCount() { return rejected.get(); }

    private void handle(HttpExchange exchange) throws IOException {
        try {
            if (!active.tryAcquire()) {
                rejected.incrementAndGet();
                exchange.getResponseHeaders().add("Retry-After", "1");
                send(exchange, 503, "{\"error\":\"overloaded\"}");
                return;
            }
            try {
                // Bounded, illustrative service latency.
                TimeUnit.MILLISECONDS.sleep(80);
                send(exchange, 200, "{\"id\":\"ord-test-42\"}");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                send(exchange, 503, "{\"error\":\"interrupted\"}");
            } finally {
                active.release();
            }
        } finally {
            exchange.close();
        }
    }

    private static void send(
            HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
            "Content-Type", "application/json");
        exchange.sendResponseHeaders(status, bytes.length);
        try (var body = exchange.getResponseBody()) {
            body.write(bytes);
        }
    }

    @Override
    public void close() {
        server.stop(1);
        workers.shutdownNow();
    }
}
```

This is a **minimal stub**, not a benchmark-grade load server. `Executors.newFixedThreadPool(96)` has an unbounded task queue, so many requests can queue ahead of `handle()` and distort saturation numbers. For formal metrics, add bounded executor admission/rejection returning explicit HTTP errors or use a dedicated load simulator. Only include results after independently calibrating stub capacity. Here, `sleep(80 ms)` simulates upstream work in the test server—**never** use sleep to "optimize" production HTTP clients.

### 7.3. Calibrate the Stub Before Measuring the Client

Sweep the stub directly from low to high rates; confirm it emits controlled errors as designed, does not queue unboundedly in secret, retains sufficient CPU/GC/network headroom, logs valid response bodies/headers, and recovers cleanly post-burst. If the stub is an intentional bottleneck, document its simulated capacity; if it bottlenecks unintentionally, discard comparisons between HTTP client configs.

## 8. HTTP Client Bottlenecks During Spikes

Overload surfaces across multiple layers:

| Layer | Saturation Sign | Consequence |
| --- | --- | --- |
| Admission/bulkhead | Rising rejected count | Fast-fail protects downstream; users see controlled rejections |
| Blocking worker threads | Active/max threads, growing task queue | Caller deadlines expire before I/O fires |
| Connection pool | Pending acquires, leased/max connections | Requests wait for slots before sending HTTP |
| HTTP/2 stream concurrency | Pending streams/max streams | Tail latency spikes despite few TCP sockets |
| Remote service | Rising response latency, `503/429`s | Retry pressure |
| DNS/TLS/proxies | Connect/handshake latency, rising churn | Costly new connection establishment |
| JVM heap/GC | Allocation rate, rising pauses | Latency jitter, OOM risk |
| Reactive event loop | Blocked threads, pending tasks | Many concurrent requests stall together |
| Retry layer | Rising attempts per operation | Load amplification |
| Observability/exporters | Blocking logging/trace exporters | Extra pressure, skewed benchmarks |

### 8.1. Pending-Acquire Differs from Upstream Response Latency

When a pool runs out of slots, requests spend most of their deadline **waiting for a connection** before sending a single byte. Upstream service time stays fast while client end-to-end latency climbs. Observe pool pending/acquire waits alongside `http.client.requests` p95/p99, remote latency, and operation-level latency rather than looking solely at HTTP statuses.

Never raise max connections blindly: extra connections can breach quotas, spike TLS handshakes, and push the remote service deeper into overload.

### 8.2. Blocking and Reactive Bottleneck Differently

Blocking `RestClient` holds a caller thread while waiting on HTTP. Reactive `WebClient` handles many in-flight calls without thread-per-request, yet remains constrained by sockets, CPU, heap, remote capacity, and deadlines. Calling `.block()` on the event loop causes starvation.

Reactive does not mean queue-free: when a `Flux` emits 100,000 items while `flatMap` caps at 32 concurrent calls, the rest must buffer, backpressure, drop, or reject per policy. Bound memory/queues both ahead of reactive operators and at transport.

## 9. Admission Control: Accept Less to Recover Faster

When incoming load exceeds sustainable processing capacity, systems typically have three options:

1. **Queue:** hold waiting requests, risking deadline expiration before processing.
2. **Shed/reject:** fail fast with controlled status/category, preserving resources for remaining work.
3. **Degrade:** serve permitted cached data, slimmed responses, or agreed fallbacks (never fabricate unsafe dummy data).

Unbounded queues are usually the worst choice during spikes. Waiting 20 seconds when callers time out after 2 seconds burns RAM/threads on work **nobody is waiting for anymore**. Pair **concurrency cap + queue bound + max wait + total deadline** consistently.

### 9.1. Setting Limits from a Budget

Suppose a caller contract requires completion within 2 seconds. Illustrative configuration:

| Component | Limit |
| --- | --- |
| Admission wait | Max 50 ms |
| Max active outbound operations | 64 |
| Pending queue | 128 or immediate rejection per policy |
| Per HTTP attempt timeout | 1 second |
| Retries | Max 1 retry within remaining budget |
| Total logical operation deadline | 2 seconds, including acquire and backoff |
| Rejection when capacity full | Fast-fail mapped to 429/503 or domain overload signal |

**Never add independent timeouts blindly and let the sum exceed the deadline.** After every backoff/acquire, recompute **remaining budget**, and issue no new attempt if insufficient time remains. If using stale responses as fallbacks, ensure business authorization/cache policies allow it.

### 9.2. Java: Capping Active Blocking Outbound Calls with a Semaphore

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedJdkPartnerClient {
    private final HttpClient http;
    private final Semaphore active;
    private final Duration maxAcquireWait;
    private final Duration attemptTimeout;

    public BoundedJdkPartnerClient(
            HttpClient http,
            int maxConcurrent,
            Duration maxAcquireWait,
            Duration attemptTimeout) {
        this.http = Objects.requireNonNull(http);
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException("maxConcurrent");
        }
        this.active = new Semaphore(maxConcurrent);
        this.maxAcquireWait = Objects.requireNonNull(maxAcquireWait);
        this.attemptTimeout = Objects.requireNonNull(attemptTimeout);
        if (maxAcquireWait.isNegative() ||
                attemptTimeout.isZero() ||
                attemptTimeout.isNegative()) {
            throw new IllegalArgumentException("Timeout policy");
        }
    }

    public HttpResponse<String> get(URI vettedUri)
            throws IOException, InterruptedException {
        // URI must be allowlisted/validated before reaching this method.
        if (!active.tryAcquire(
                maxAcquireWait.toNanos(), TimeUnit.NANOSECONDS)) {
            throw new RejectedExecutionException(
                "Outbound concurrency limit reached");
        }
        try {
            HttpRequest request = HttpRequest.newBuilder(vettedUri)
                .timeout(attemptTimeout)
                .header("Accept", "application/json")
                .GET()
                .build();
            return http.send(
                request, HttpResponse.BodyHandlers.ofString());
        } finally {
            active.release();
        }
    }
}
```

This pattern **bounds active blocking calls** rather than configuring JDK HTTP transport max connections directly. `Semaphore.tryAcquire` bounds wait time; `finally` always releases permits even on exceptions or thread interruption. If `InterruptedException` propagates, the interrupt flag was cleared per interruption semantics, leaving callers responsible for propagating/cancelling per policy; never swallow interrupts to retry indefinitely.

**Example limitations:** total `maxAcquireWait + attemptTimeout` can still exceed an operation-level deadline. The code omits full deadlines, retries, authentication, redirect allowlists, and async cancellation, illustrating just **one protective layer**. Production adapters must integrate those policies and never pass unvalidated user input directly as `vettedUri`.

### 9.3. Never Turn `RejectedExecutionException` Into Generic HTTP 500

When an in-service client hits its bulkhead, that is **local overload**, not a partner HTTP 503 response. The adapter may map it to a domain `OverloadedException` and the inbound tier may return `429`/`503` with a valid retry hint; never confuse telemetry with a remote HTTP status. Attach bounded tags like `reason=bulkhead_full`, never request IDs or tokens.

### 9.4. Protecting Reactive Pipelines

In WebClient, a simple pattern for a **finite batch**:

```java
import java.util.List;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

public Flux<String> fetchBatch(
        WebClient client, List<String> ids) {
    return Flux.fromIterable(ids)
        .flatMap(id -> client.get()
                .uri("/v1/orders/{id}", id)
                .retrieve()
                .bodyToMono(String.class),
            32); // Max 32 concurrent inner subscriptions.
}
```

`flatMap(..., 32)` bounds concurrent inner publishers within this pipeline, **not as a global bulkhead** across all callers, and enforces no admission control on an unbounded source upstream of the operator. For high-volume event streams, use request/backpressure, bounded prefetch/buffers, reject/drop policies, timeouts/cancellation, and global concurrency control (when sharing a partner quota). Never use unbounded `onBackpressureBuffer` to hoard every event during a spike.

## 10. Retry Amplification: Overload Triggers Further Overload

Retries help recover from transient glitches, yet during overload can turn a brief spike into minutes of sustained pressure.

Define:

\[
A(t)=\frac{\text{HTTP attempts in interval }t}
{\text{logical operations in interval }t}
\]

Bind attempts to logical operations using an appropriate window/cohort. When many pending/retrying requests span window boundaries, dividing attempts/s by operations/s fluctuates and **does not accurately represent retries per cohort**.

If 400 logical operations generate 1,000 total attempts:

\[
A_{\mathrm{cohort}}=\frac{1000}{400}=2.5
\]

Offered upstream load multiplies 2.5× over logical operations. With retries enabled across SDK, HTTP library, and application layers, theoretical attempts multiply further; identify **which layers actually emit extra HTTP requests**, rather than merely counting caught exceptions.

### 10.1. How to Bound Retries

- Retry only **safe/idempotent** operations or those backed by idempotency keys/reconciliation.
- Retry **conditionally** by error, status, and timeout class; never retry auth/certificate failures.
- Enforce `maxAttempts`; remember "2 retries" equals **3 total attempts**.
- Use exponential backoff with jitter to prevent synchronized retries.
- Honor `Retry-After` on `429/503` per contract and remaining budget.
- Stop when the deadline expires; cancel pending timers/futures to prevent "orphaned" attempts.
- Use a retry budget/token bucket proportional to baseline traffic to stop storms.
- Pair with circuit breakers and rate limiters when upstream stays overloaded.

### 10.2. Comparing Two Configurations Under the Same Spike

| Configuration | Before Spike | During Spike | After Load Drops |
| --- | --- | --- | --- |
| 3 retries, no jitter, unbounded queue | High success | Attempts surge, huge queue | Long TTR due to backlog/retries |
| 1 retry, jitter, bounded queue | Possibly fewer retries | Controlled fast-fail | Faster queue drain, shorter TTR |
| No retries, early-opening circuit breaker | Fast-fail if threshold trips | Protects partner | May need half-open period to recover |
| Adaptive concurrency/rate limiting | Feedback-tuned | Cuts in-flight as latency/errors rise | Recovery depends on policy and tuning |

These are qualitative expectations, **not verified measurements**. Overly aggressive policies can hurt goodput while the partner still has capacity, and overly long circuit-breaker cooldowns stretch TTR. Draw conclusions only after running A/B tests with identical workloads, upstream profiles, and resources.

## 11. Circuit Breakers and Recovery States

A circuit breaker cuts pressure when remote calls consistently fail, yet introduces its own state machine and open duration:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error/slow-call threshold reached
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe calls satisfy policy
    HALF_OPEN --> OPEN: Probe calls fail
```

Observe:

- Timestamp of `CLOSED → OPEN` transition.
- Count of **local rejections** while `OPEN`.
- Duration in `OPEN` and probe calls in `HALF_OPEN`.
- Timestamp returning to `CLOSED` and whether it holds steady.
- Whether state flapping occurs; a brief closure does not prove recovery.

### 11.1. TTR While the Breaker Remains Open

If offered load drops yet the breaker stays `OPEN` for 60 seconds, outbound HTTP attempt traffic looks peacefully low. Still, user operations are getting rejected, so the system has **not recovered**. `R(t)` must include **operation success/goodput**, not merely low upstream latency or empty pools.

### 11.2. Slow-Call Thresholds Can False-Trigger

If requests stall in a **local pool queue** while the breaker measures slowness across the whole operation, the breaker can trip open even when upstream itself responds fast. Know whether the breaker sees HTTP attempt latency or operation latency. Never mask local thread starvation behind a misplaced circuit breaker.

### 11.3. Avoid Retrying on Top of an Open Breaker

When a breaker opens, callers receive `CallNotPermittedException` (or library-specific domain equivalents). Never retry local rejections as if they were remote `503`s; thousands of callers retrying immediately simply dump overload onto another scheduler/queue. Respect retry budgets and backoff at the designated ownership layer.

## 12. Minimum Telemetry Needed to Explain TTR

To tell whether the system recovered—and why not—synchronize **three telemetry sources**:

1. **Generator:** offered logical operations, actual starts, completions, dropped iterations, errors, and caller-side latency.
2. **Application/client:** logical operations, HTTP attempts, retry counts, queues/pools/in-flight, circuit state, deadlines, and exception types.
3. **Upstream stub/partner:** actual arrivals, 2xx/4xx/5xx, service times, rejections, and active requests.

### 12.1. Metrics to Collect

| Signal | Illustrative Metric/Concept | Definition and Purpose |
| --- | --- | --- |
| Offered operations/s | `offered_ops_per_second` | Rate scheduled by generator |
| Actual started operations/s | `started_ops_per_second` | Guards against generator `dropped_iterations` |
| Goodput/s | `successful_in_deadline_total` rate | Valid results completed on time |
| Logical outcome | `partner_operation_total{outcome}` | Success, timeout, reject, remote-error, cancel |
| Operation latency | `partner_operation_duration_seconds` | Includes acquire, retry, backoff, decode per contract |
| HTTP attempts | `http.client.requests` / equivalent counter | Each real exchange through client |
| HTTP status/error | `status`, `error`, `outcome` labels | Separates 429, 503, and network errors |
| Retries | `partner_retry_attempts_total{reason}` | Amplified load |
| Bulkhead | `partner_bulkhead_active`, `partner_bulkhead_rejected_total` | Admission saturation and shedding |
| Pool | `pool_active`, `pool_pending`, `pool_acquire_duration` | Connection/stream capacity |
| Executor | `executor_active`, `executor_queued` | Blocking worker saturation |
| Circuit | `circuit_state`, `call_not_permitted_total` | No HTTP attempt yet caller fails |
| System | CPU, heap, GC pauses, open sockets, network throughput | Isolates resource exhaustion |
| Generator | `dropped_iterations`, active VUs, CPU | Confirms target was properly driven |

Names `partner_*` and `pool_*` are **illustrative conventions**, not Spring Boot defaults. In Spring Boot 3.x/Micrometer, HTTP client observation uses `http.client.requests` and exporters may rename it (e.g., Prometheus `_seconds` suffix for timers). Native metrics for Apache HC5, Reactor Netty, OkHttp, and JDK HttpClient vary by version/config; never assume merely adding Actuator exposes full pool/transport metrics.

### 12.2. Two-Layer Error Classification

| Symptom | HTTP Attempt Status? | Operation Outcome |
| --- | --- | --- |
| HTTP 200, valid JSON, before deadline | 200 | `success` |
| HTTP 503 then retry 200 before deadline | 503 and 200 | `success`, `retry_count=1` |
| Remote HTTP 429, no retry | 429 | `rate_limited` or `rejected` per contract |
| Client semaphore rejects pre-network | **No HTTP status** | `local_overload_reject` |
| TCP connect refused | **No HTTP response** | `transport_error` |
| TLS trust failure | **No HTTP response** | `security_transport_error` |
| Timeout when upstream may have committed POST | Possibly no response | `timeout_uncertain_outcome` |
| Circuit OPEN blocks call | No HTTP attempt | `circuit_rejected` |
| Caller cancels at deadline | Possibly an in-flight attempt | `cancelled`/`deadline_exceeded` |
| Body JSON parse fails after HTTP 200 | 200 | `decode_error` |

Never turn exceptions without responses into `status=500`; the origin **never sent** that status. A "rising 5xx" chart becomes completely misleading if local overloads and network exceptions are lumped into 5xx.

### 12.3. Percentiles Must State Their Sample Set

p95/p99 percentiles can be computed over:

- **All started operations**, including timeouts/errors (requires explicit rule for failed request durations).
- **Successful operations only** — typically masks slow failures when viewed alone.
- **HTTP attempts**, which may shrink when a bulkhead rejects pre-network.
- **Upstream service time**, excluding local queues.

Reports must declare cohort, status filter, timeout representation, and histogram window. An improving p95 over successful HTTP attempts while 60% of logical operations get rejected is **survivorship bias**, not user-experience recovery.

### 12.4. Avoid Metric Cardinality Explosion During Spikes

Never place `orderId`, raw URIs, tokens, tenant IDs, trace IDs, exception messages, or full queries into labels. Use route templates like `/v1/orders/{id}` and bounded partner aliases. During spikes, surging label combinations can choke exporters/backends and turn a performance test into a telemetry-overhead benchmark.

## 13. Computing TTR from Time Series: Self-Testable Logic

For each second in recovery, build a `SecondSample` with:

- `second`: seconds since test start from a consistent clock.
- `offeredOpsPerSecond`: confirms baseline return.
- `goodputPerSecond`: valid operations completed before deadline.
- `p95Millis`: operation latency p95 from the predefined sample set.
- `errorsFraction`: failure/rejection ratio among logical operations.
- `queueDepth`: pending queue depth at interval end or chosen summary.

**Per-second bins do not imply low-sample 1-second p95s are always trustworthy.** You can use a 10–30 second rolling window to stabilize stats, then require consecutive passing windows over interval W. Never average per-second p95s arithmetically; percentiles do not combine linearly.

### 13.1. Recovery Window Algorithm

Assume samples are time-ordered with each representing a complete 1-second bin; missing bins break stability rather than being zero-filled.

```java
import java.util.List;
import java.util.OptionalLong;
import java.util.function.Predicate;

public record SecondSample(
        long second,
        double offeredOpsPerSecond,
        double goodputPerSecond,
        double p95Millis,
        double errorFraction,
        int queueDepth) {}

public final class RecoveryCalculator {
    private RecoveryCalculator() {}

    public static OptionalLong firstStableStart(
            List<SecondSample> samples,
            long downshiftSecond,
            int requiredConsecutiveSeconds,
            Predicate<SecondSample> stable) {
        if (requiredConsecutiveSeconds <= 0) {
            throw new IllegalArgumentException("window");
        }

        long previous = Long.MIN_VALUE;
        int consecutive = 0;
        for (SecondSample s : samples) {
            if (s.second() < downshiftSecond) {
                continue;
            }
            boolean contiguous = previous != Long.MIN_VALUE
                && s.second() == previous + 1;
            if (!contiguous) {
                consecutive = 0;
            }
            previous = s.second();

            if (stable.test(s)) {
                consecutive++;
                if (consecutive >= requiredConsecutiveSeconds) {
                    return OptionalLong.of(
                        s.second() - requiredConsecutiveSeconds + 1);
                }
            } else {
                consecutive = 0;
            }
        }
        return OptionalLong.empty();
    }
}
```

This illustrates the algorithm over **complete 1-second bins**. `SecondSample` and `RecoveryCalculator` are two public top-level Java types; place them in separate Java files named by type in real projects. Callers must ensure timestamps are monotonically increasing without duplicates/reordering; sort and validate beforehand if out-of-order. The `stable` predicate must verify offered load returned to baseline, not just p95:

```java
var stable = (java.util.function.Predicate<SecondSample>) s ->
    s.offeredOpsPerSecond() >= 195.0
    && s.offeredOpsPerSecond() <= 205.0
    && s.goodputPerSecond() >= 199.0
    && s.p95Millis() <= 300.0
    && s.errorFraction() <= 0.005
    && s.queueDepth() <= 100;

var recovered = RecoveryCalculator.firstStableStart(
    samples, 151L, 30, stable);

if (recovered.isPresent()) {
    long ttrSeconds = recovered.getAsLong() - 151L;
    // Report: TTR + stable-window length + thresholds.
} else {
    // Not recovered within observation horizon.
}
```

`samples` is normalized metrics data. `goodputPerSecond ≥ 199` at offered 200 matches the example's 99.5% success rule, not a universal threshold. In practice, account for sample sizes, missing data, in-flight tracking, and histogram rollups when sizing windows.

### 13.1.1. JUnit: Stability Window and Missing Samples

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.OptionalLong;
import java.util.function.Predicate;
import org.junit.jupiter.api.Test;

class RecoveryCalculatorTest {
    private static SecondSample sample(
            long t, double p95, double goodput) {
        return new SecondSample(
            t, 200.0, goodput, p95, 0.0, 10);
    }

    private final Predicate<SecondSample> stable =
        s -> s.offeredOpsPerSecond() == 200.0
            && s.goodputPerSecond() >= 199.0
            && s.p95Millis() <= 300.0
            && s.queueDepth() <= 100;

    @Test
    void stableStartIsReportedOnlyAfterFullWindow() {
        List<SecondSample> samples = new ArrayList<>();
        for (long t = 151; t < 171; t++) {
            samples.add(sample(t, 600.0, 170.0));
        }
        for (long t = 171; t <= 200; t++) {
            samples.add(sample(t, 200.0, 200.0));
        }

        OptionalLong result = RecoveryCalculator.firstStableStart(
            samples, 151L, 30, stable);

        assertEquals(OptionalLong.of(171L), result);
        assertEquals(20L, result.getAsLong() - 151L);
    }

    @Test
    void missingSecondBreaksContinuousRecoveryWindow() {
        List<SecondSample> samples = List.of(
            sample(151, 200, 200),
            sample(152, 200, 200),
            // Second 153 is missing.
            sample(154, 200, 200),
            sample(155, 200, 200));

        assertTrue(RecoveryCalculator.firstStableStart(
            samples, 151L, 3, stable).isEmpty());
    }
}
```

These two tests validate **recovery analysis logic** without opening HTTP sockets or proving spike tolerance. Breaking streaks on missing bins is an intentional strict choice; in production analytics, assess data quality and separate `NOT_RECOVERED` from `INSUFFICIENT_DATA` when telemetry gaps occur.

### 13.2. From Which Timestamp Is TTR Measured?

Suppose the spike ends at second 151. `R(t)` holds continuously from second 171 through 200 (30 seconds):

- **Recovery stable-start:** 171 s.
- **TTR per section 2 definition:** `171 − 151 = 20 s`.
- **Time when confirmation completes:** end of window at second 200, later than stable-start.

These timestamps differ: reports can state `TTR=20s` alongside `confirmation after 30s window`. Do not mistake the 30-second confirmation wait for when recovery started, and never shrink the confirmation window just to make TTR look shorter.

### 13.3. Conditions Causing Wrong TTR Reporting

| Calculation Mistake | Consequence |
| --- | --- |
| Watching only successful HTTP attempts | Misses pre-HTTP local rejections |
| p95 over successful requests only | Slow errors/timeouts go unreflected |
| Single-point p95 dip below threshold | False recovery amidst fluctuating metrics |
| Omitting actual offered-load downshift | Wrong `t₂` anchor |
| Using overall summaries instead of time series | Impossible to compute TTR |
| Zero-filling missing bins for latency/errors | Fakes "stability" during telemetry drops |
| Mixing distinct route/tenant tags | Hides a congested route |
| Undrained queue despite falling success latency | Dangerous backlog persists |
| Breaker OPEN stopping client requests | Pretty p95 while every call fails fast |
| Clock skew between generator and SUT | Misaligned phases |

Compute TTR against **logical operation SLOs** paired with resource/queue checks. If recovery-phase samples are insufficient, mark **inconclusive** rather than pass.

## 14. Coordinated Omission and Underestimated Tail Latency

**Coordinated omission** occurs when measurement skips requests *that should have arrived* during server slowdowns, classically with closed-loop generators: the caller waits for request A before sending B. When A stalls 5 seconds, scheduled arrivals never get emitted, so histograms miss slow points.

Example:

```text
Expected arrival: 1 request every 100 ms
Actual closed-loop:
  request A begins at t=0
  system stalls for 5 s
  request A completes at t=5
  request B begins only at t=5

Open-loop intended arrivals would also occur at:
  t=0.1, 0.2, 0.3, ..., 4.9 seconds
```

Recording only closed-loop sent requests **throttles arrivals to match the slow system**, producing p99/throughput numbers for a completely different workload than intended.

### 14.1. Mitigating Coordination Bias

- Use **arrival-rate scheduling** when evaluating burst impacts independent of response latency.
- Measure `planned vs started vs completed` operations, not response histograms alone.
- Record generator `dropped_iterations`; if the generator missed target, flag test conditions unmet.
- Use histogram/load-tool correction **only if you understand its model and report the method**; never invent synthetic samples blindly.
- Analyze tail latency by phase and deadline; define explicit policies for timeouts so they never vanish silently from distributions.

### 14.2. Do Not Mix Workload Models and Measurement

Real users pausing to read a response before clicking next are naturally closed-loop; not every flow must become open-loop. What matters is **matching the workload model to the hypothesis**. When comparing two configs, hold model, arrival schedule, mix, payload, and response distribution constant.

## 15. Reading Recovery Charts Without Self-Deception

A sound report plots arrival rate, goodput, tail latency, errors, queues/in-flight, and retry amplification on the same timeline.

### 15.1. Illustrative Timeline Data

| Seconds Since Start | Offered ops/s | Goodput ops/s | p95 Operation | Queue Depth | Attempts / op | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 100 | 200 | 200 | 180 ms | 8 | 1.0 | Baseline |
| 121 | 1,200 | 650 | 800 ms | 450 | 1.4 | Spike starts |
| 140 | 1,200 | 480 | 1,950 ms | 950 | 2.1 | Queue/retries climb |
| 151 | 200 | 130 | 1,600 ms | 820 | 1.8 | Load dropped, not yet recovered |
| 161 | 200 | 180 | 600 ms | 320 | 1.2 | Draining backlog |
| 171 | 200 | 199 | 280 ms | 50 | 1.05 | Threshold first reached |
| 200 | 200 | 200 | 200 ms | 10 | 1.01 | 30 continuous stable seconds |

All numbers are **illustrative assumptions**. Per `R(t)` in sections 2/13: stability window starts at 171 s, offered load dropped at 151 s, so `TTR = 20 s` (confirmed after full 30 s). **Never conclude recovery at 151 s** simply because incoming RPS dropped.

### 15.2. Never Look Only at the p95 Chart

Misleading situations:

| Phenomenon | How p95 Looks | What Else to Check |
| --- | --- | --- |
| Bulkhead sheds 70% requests | Successful request p95 drops | Goodput and local rejections |
| Circuit breaker OPEN | Almost zero HTTP samples | Logical operation failures/circuit state |
| Pool pending queue stays huge | Few new HTTP attempts | Queue depth, oldest-item age, acquisition wait |
| Success after many retries | Attempt p95 may stay low | Operation latency and attempts/op |
| Timeout cuts at 1s | Truncated histogram | Timeout rate and deadline success |
| GC pause causes brief spike | p95 window may mask p99 | p99, GC pauses, raw time series |
| One route healthy, one broken | Aggregate p95 looks fine | Route-level goodput/errors/latency |
| Generator dropped 30% iterations | SUT receives less than planned | Generator `dropped_iterations` |

### 15.3. Why Overly Wide Rolling Windows Hurt

If a p95 histogram covers the past 5 minutes, a 30-second spike keeps p95 elevated long after **new requests** have recovered. Conversely, 1-second windows with sparse samples fluctuate wildly. Choose windows matched to sample volume/SLO and document the calculation. For TTR analysis, pair **phase-aligned analysis** with adequately sampled windows and raw counters/histograms; never silently shift sliding windows between runs.

### 15.4. Prometheus/OTLP and Metric Names

An illustrative PromQL template for exported histograms:

```promql
histogram_quantile(
  0.95,
  sum by (le, client_name) (
    rate(http_client_requests_seconds_bucket[30s])
  )
)
```

**Illustrative query only**, not guaranteed copy-paste ready: exact metric/bucket names and labels like `client_name` depend on Spring Boot/Micrometer versions, metrics configuration, and exporter normalization. The `http.client.requests` timer does not emit histogram buckets unless percentile histograms/SLO buckets are configured. Verify directly at your metrics endpoint. More importantly, this query measures **HTTP attempts**, not logical-operation latency or goodput, so never use it as the sole TTR criterion.

## 16. Testing Admission Control with Real HTTP Sockets, Not Thread-Order Guessing

Before firing 1,200 ops/s, test the **concurrency cap contract** deterministically with JUnit and a stub. You don't need a massive load test to verify a semaphore fails fast when permits run out.

### 16.1. JUnit 5 + MockWebServer + CountDownLatch Test

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class BoundedClientSocketTest {
    @Test
    void rejectsSecondCallWhileOnePermitIsHeld() throws Exception {
        CountDownLatch firstRequestArrived = new CountDownLatch(1);
        CountDownLatch allowResponse = new CountDownLatch(1);
        MockWebServer upstream = new MockWebServer();
        upstream.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                firstRequestArrived.countDown();
                try {
                    if (!allowResponse.await(4, TimeUnit.SECONDS)) {
                        return new MockResponse().setResponseCode(503);
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    return new MockResponse().setResponseCode(503);
                }
                return new MockResponse()
                    .setResponseCode(200).setBody("ok");
            }
        });
        upstream.start();

        ExecutorService workers = Executors.newSingleThreadExecutor();
        Future<HttpResponse<String>> first = null;
        try {
            var http = HttpClient.newHttpClient();
            var client = new BoundedJdkPartnerClient(
                http, 1, Duration.ZERO, Duration.ofSeconds(6));
            var uri = upstream.url("/v1/orders/42").uri();

            first = workers.submit(() -> client.get(uri));
            assertTrue(
                firstRequestArrived.await(2, TimeUnit.SECONDS));

            assertThrows(RejectedExecutionException.class,
                () -> client.get(uri));
            assertEquals(1, upstream.getRequestCount(),
                "Second call must fail before sending HTTP");

            allowResponse.countDown();
            assertEquals(200,
                first.get(3, TimeUnit.SECONDS).statusCode());
        } finally {
            allowResponse.countDown();
            if (first != null && !first.isDone()) {
                first.cancel(true);
            }
            workers.shutdownNow();
            workers.awaitTermination(3, TimeUnit.SECONDS);
            upstream.shutdown();
        }
    }
}
```

This test uses `CountDownLatch` to guarantee the first request **reached upstream and is holding the permit** before calling the second request. It does not rely on `Thread.sleep` or lucky thread scheduling. `getRequestCount() == 1` proves the second call was rejected locally by the bulkhead before touching the wire—that is a **local rejection**, not a remote HTTP 503.

If a test struggles to hold the first request long enough, raise fixture/dispatcher timeouts reasonably or inject the semaphore behind an abstraction for pure policy tests; never hide race conditions behind test retries. This test proves the concurrency gate works in one scenario; it **does not** prove TTR under real spikes.

### 16.2. Brittle Load Assertions to Avoid

```java
// Easily flakes on CPU-shared hosts:
assertEquals(1000, completedExactlyAtSecondOne);
assertEquals(200, latencyMillis);
```

Instead:

- Verify the arrival generator actually drove the target.
- Apply error/latency/queue thresholds statistically over adequately sampled windows.
- Compute TTR over stable windows, not an arbitrary timestamp.
- Verify zero resource leaks after bounded quiescence.
- Run enough repetitions and report variance rather than a single lucky run.

## 17. WebClient/Reactor Netty: Configuring Bounded Pools and Pending Acquisition

With Spring Boot–managed `WebClient.Builder`, client observation comes from Spring/Micrometer while connection pooling typically resides in Reactor Netty. To measure overload, control the **actual `ConnectionProvider`**:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class BoundedWebClientConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-orders")
            .maxConnections(64)
            .pendingAcquireMaxCount(128)
            .pendingAcquireTimeout(Duration.ofMillis(150))
            .metrics(true)
            .build();
    }

    @Bean("ordersWebClient")
    WebClient ordersWebClient(
            WebClient.Builder bootBuilder,
            ConnectionProvider partnerConnectionProvider,
            @Value("${partners.orders.base-url}") String baseUrl) {
        HttpClient netty = HttpClient.create(
                partnerConnectionProvider)
            .option(
                ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
            .responseTimeout(Duration.ofSeconds(1));

        return bootBuilder
            .baseUrl(baseUrl)
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();
    }
}
```

In real Spring Boot projects, manage dependency versions via the BOM; `ConnectionProvider`/Netty metric APIs vary across Reactor Netty versions. `metrics(true)` may require a compatible `MeterRegistry`/recorder to actually emit metrics. `destroyMethod="dispose"` ensures the custom provider is cleaned up when the Spring context shuts down, **not** after each HTTP call.

### 17.1. Distinguish Three Critical Limits

- `maxConnections(64)`: caps connections per provider semantics; does not guarantee max 64 in-flight HTTP requests (HTTP/2 multiplexing).
- `pendingAcquireMaxCount(128)`: caps the acquire wait queue; reaching it triggers pending-acquire errors/fast failures per transport policy.
- `pendingAcquireTimeout(150ms)`: caps acquire wait time, **not** the entire HTTP operation deadline.

`HttpClient.responseTimeout(1s)` bounds response wait per Reactor Netty semantics, **not** total operation time including queue, retries, backoff, and decoding. With a 2-second caller deadline, enforce it at operation level and skip retries when budget is spent.

### 17.2. Validate Configs with Workloads and Metrics

A "64/128/150ms" pool config is only a hypothesis. Run A/B tests measuring `pending-acquire`, rejections, p95/p99, goodput, CPU/GC, upstream 429/503s, and TTR. If raising max connections drops goodput due to remote overload, revert the change even if pool pending dropped.

### 17.3. Share Within Proper Scopes

When partners have different quotas and TLS/proxy setups, never accidentally share one common pool config without accounting for starvation/fairness. Use per-upstream providers/pools within an overall app resource budget. In multi-tenant tests, never let cookies/auth tokens leak into shared `WebClient` defaults. Pool optimization must never bypass authorization isolation.

## 18. Combining Fault Injection with Spikes and Recovery

A pure 200 → 1,200 ops/s spike does not cover all real incidents. Run targeted fault profiles changing **one primary factor at a time** to isolate effects.

| Fault Profile | Controlled Setup | What to Monitor |
| --- | --- | --- |
| Rising response latency | Stub delays headers/body | p95, pending pool, deadline failures |
| Remote throttling | HTTP 429 + `Retry-After` | Rate-limit adherence, retry factor |
| Remote unavailable | HTTP 503, then recovers 200 | Retry storm, breaker cooldown, TTR |
| Mid-response TCP reset | MockWebServer socket policy/fault proxy | Resource cleanup, transport classification |
| Connect failures | Proxy/network fault simulator | Connect timeouts/refusals, not fabricated 5xx |
| TLS certificate failure | HTTPS stub/test CA bad trust/SAN | Never retry certificate errors |
| Partial body/truncated JSON | Stub content length/abrupt close | Decoder/stream cleanup |
| Connection churn | Close/recreate transport connections | TLS/handshake overhead, pool metrics |
| Constrained pool | Lower `maxConnections`, small pending queue | Fast-fail vs long wait |
| Caller cancellation | Drop caller/timeout logical operation | Zero orphaned requests/retries |
| Retry layer disabled | Switch policy | Throughput vs amplification effect |
| Client CPU/GC pressure | Isolated CPU limit/injected load | p99, thread starvation, recovery |
| Multiple bursts | 3 spikes spaced 30 seconds apart | Do backlogs/circuit states reset cleanly? |

### 18.1. Experiment Sequence

Run in order:

1. **No-fault baseline:** verify config under healthy upstream.
2. **Spike only:** measure overload from offered load.
3. **Fault only:** slow/throttled upstream at baseline load.
4. **Spike + fault:** test interactions among protective mechanisms.
5. **Recovery/soak:** continue at baseline post-fault checking leaks/hysteresis.

Testing DNS, TLS, 503, CPU pressure, and 1,200 ops/s simultaneously on the first run makes attributing causes impossible. Control variables like a scientific experiment.

### 18.2. Verify the Fault Was Actually Injected

To simulate "remote takes 400 ms":

- Stub/server measures request handler latency ~400 ms.
- Client measures time-to-headers, total operation latency, and deadlines.
- Generator measures offered rate and response statuses.

Without evidence the stub actually delayed, never conclude HTTP client handling is slow. Sleeping inside the load generator throttles arrivals instead of slowing upstream.

### 18.3. Never Inject Faults Against Unauthorized Endpoints

Test TCP resets, mTLS failures, proxy manipulation, load spikes, or `429/503` storms solely on **approved local test stubs/staging**. Never overload external third-party production to "measure performance" without permission—that risks outages, quota bills, and terms-of-service violations.

## 19. Fair A/B Configuration Comparisons

An optimization succeeds when, on identical workloads and conditions, config B improves target metrics **without unacceptable regression on other dimensions**.

### 19.1. Factors to Hold Fixed

- Identical functional code behavior, response schemas, request mixes, and ID distributions.
- Identical JVM version, GC, heap, CPU quotas, transport protocol, and TLS/proxies.
- Identical upstream stub capacity and response delay/error schedules.
- Identical arrival-rate profiles and peak durations.
- Identical timeout/deadline/retry budgets, except the intentionally varied knob.
- Identical metrics sampling/cardinality configs.
- Identical warm-up and recovery observation durations.
- Identical load generator version and VU headroom.

Vary one parameter if possible, e.g., max concurrent 32 → 64. Changing pools, timeouts, retries, and executors together makes it impossible to tell what shifted TTR.

### 19.2. Illustrative Comparison Report

| Metric | A: Large Queue, 3 Retries | B: Bounded Queue, 1 Retry | Assessment |
| --- | ---: | ---: | --- |
| Baseline p95 | 180 ms | 185 ms | Roughly equivalent |
| Spike max goodput | 500 ops/s | 520 ops/s | B slightly better |
| Spike local rejects | 1% | 12% | B sheds earlier; review policy |
| Spike p99 of success | 5,000 ms | 1,100 ms | B lowers tail latency |
| Peak retry factor | 2.7 | 1.3 | B cuts load amplification |
| Peak queue depth | 18,000 | 128 | B keeps memory bounded |
| TTR (W=30 s) | 150 s | 25 s | B recovers faster |
| Post-spike 5-min errors | 2.0% | 0.1% | B more stable |

**All figures are hypothetical, not executed measurements.** B incurs higher rejections during the spike while preserving deadlines and recovery; adopting B depends on user contracts, business priorities, and error budgets. Never hide shed rates when showcasing lower p99.

### 19.3. Repetitions and Variance

Performance experiments carry jitter from JIT, CPU scheduling, GC, networks, and exporters. Run multiple repetitions, alternate A/B order where possible, inspect medians and spreads (IQR/min-max), and analyze phase distributions—never draw conclusions from one run. Never compare a 20-sample p99 against a 10,000-sample p99 as equally reliable.

### 19.4. Cost of Protective Mechanisms

Fast-fail increases controlled rejections during peaks while cutting wasted dead work and speeding recovery. If business contracts cannot drop orders, design a durable queue in upstream ingress/message brokers with dedicated capacity and backpressure—**never** build unbounded queues inside the HTTP client process. The right choice depends on delivery/ordering/idempotency contracts, not a single timeout parameter.

## 20. Investigation Playbook: Load Dropped Yet System Stays Slow

**Scenario:** at 14:00, load generator jumps from 200 to 1,200 ops/s; at 14:01 it drops back to 200 ops/s; by 14:04 p95 remains > 1 s even though the partner reports normal service times.

### Step 1. Confirm Actual Load and Measurement Boundaries

- Did the generator **actually drop started arrivals**, or merely its script target?
- Did `dropped_iterations` skew the phases?
- Is a consumer/cron/background job still sending requests through the same client?
- Is upstream RPS still above baseline due to **lingering retries**?
- Are other tenants sharing the same connection provider?

Never conclude "the system didn't recover" if the generator is still pushing elevated load or uncounted background workloads exist.

### Step 2. Decompose Operation Latency

Tabulate by timestamp:

| Time Segment | Metric/Signal | Meaning |
| --- | --- | --- |
| Admission wait | Bulkhead semaphore wait/reject | Queueing ahead of HTTP? |
| Executor queue | Executor queued, thread count | Blocking thread starvation? |
| Pool acquire | Pending connections, acquire timer | Waiting for socket/HTTP2 stream? |
| HTTP exchange | Client attempt duration/status | Remote/network time |
| Backoff | Retry scheduler queue/time | Lingering retry debt? |
| Decode/business | DTO processing/operation duration | CPU/serialization bottleneck? |
| Caller remaining deadline | Deadline expiry/cancel count | Dead work still running? |

If `http.client.requests` p95 is 200 ms while `partner.operation.duration` p95 is 2 seconds, the bottleneck likely sits in admission/queues/backoff rather than remote HTTP. If reversed, inspect connection pools, networks, and partner latency.

### Step 3. Inspect Backlogs and Work Age

Queue depth dropping from 10,000 to 1,000 shows progress, yet an oldest-item age of 10 seconds against a 2-second caller deadline means heavy **dead work**. Measure:

- Queue depth and oldest-item age.
- In-flight request age distribution.
- Requests past deadline still holding resources.
- Whether future/subscription cancellations actually clean up.
- Pool pending-acquire timeouts/rejections and executor queue size.

Never just "wait for the queue to drain": with unbounded queues or blind retries, backlogs can keep regenerating.

### Step 4. Inspect Circuit Breakers, Retries, and Rate Limiters

- Is the breaker stuck `OPEN`/`HALF_OPEN`?
- Are probe calls bounded or is every request retrying simultaneously?
- Was `Retry-After` misparsed as milliseconds instead of seconds/HTTP-date?
- Are excessive backoff timers scheduled, retaining memory?
- Does the retry budget apply per logical operation or reset per attempt?
- Are expired-deadline backlogs consuming rate-limiter tokens?

A closed circuit breaker alone is not recovery if queues or retry amplification remain elevated.

### Step 5. Inspect Client and Upstream Resources

- CPU, JVM GC pauses/heap, open file descriptors/sockets.
- TLS handshake/connection churn, proxy saturation.
- Reactor Netty event-loop blocked/queued tasks.
- Upstream concurrency/503/429s and latency.
- Telemetry exporters blocking or log storms burning CPU/disk.

If upstream is healthy while the client remains saturated, do not immediately raise max connections; first inspect dangling operations, missing cancellation, and queue ownership.

### Step 6. Test One Intentional Change

For example, **set `maxAcquireWait=50 ms`** and **`pendingAcquireMaxCount=128`**, rerun the identical spike, and measure local rejections, operation success/goodput, p95/p99, memory, and TTR. If business SLOs worsen, roll back or adjust. Never tweak half a dozen knobs at once during tuning and lose causality.

### Step 7. Confirm Sustained Recovery

After offered load downshifts:

1. Goodput meets SLO.
2. p95/p99 stays within thresholds over a sufficiently long window.
3. Error/reject/cancellation rates return to baseline.
4. Pending queues, pool waits, and in-flight return within bounds.
5. Retry factor nears 1 and circuit state stabilizes.
6. No resource leaks appear during post-spike soak.

Compute TTR with the window `W` locked **before the experiment**—never shift thresholds after seeing numbers just to make a report pass.

## 21. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Reporting only peak throughput | Ignores timeouts/rejections/recovery | Report goodput, tails, TTR |
| Using 1,000 fixed VUs and calling it 1,000 RPS | Closed-loop load drops as latency climbs | Use arrival-rate where appropriate |
| Ignoring `dropped_iterations` | Generator fails to deliver full target load | Verify generator headroom |
| Comparing runs with differing upstream delays | Tests do not share the same workload | Keep stub/service profile fixed |
| Merging logical operations and HTTP attempts | Hides retry amplification | Maintain two distinct metric layers |
| Watching HTTP 200 success latency only | Survivorship bias | Measure errors, rejects, caller deadlines |
| Labeling local bulkhead rejections as remote 503s | Wrong error attribution | Separate local/remote/transport |
| Treating empty pool as recovered | Breaker may be OPEN, failing calls fast | Measure operation goodput |
| Taking one good second of p95 as TTR | Brief dips cause false recovery | Continuous stable window W |
| Measuring TTR from spike start | Does not measure post-downshift recovery | Anchor `t₂` at offered-load downshift |
| Raising max connections to shrink acquire queue | Can overload partner | Tune against quotas and end-to-end SLO |
| Using unbounded queues | Accumulates dead work, OOM, long TTR | Bounded queues/admission |
| Retrying 429/503 immediately in lockstep | Triggers retry storms | Backoff+jitter/budget/`Retry-After` |
| Resetting deadlines on every retry | Operation breaches caller budget | Track remaining deadline across attempts |
| Retrying POST timeouts without idempotency | Duplicate business side effects | Idempotency keys/reconciliation |
| Treating circuit breaker OPEN as low latency | Rejects every call | Monitor breaker state and goodput |
| Treating Reactor concurrency 32 as global limit | Bounds only one pipeline | Separate global bulkhead/rate limiter |
| Treating `maxConnections` as max HTTP/2 concurrent requests | Ignores stream multiplexing | Measure stream concurrency/pending |
| Treating `responseTimeout` as total logical deadline | Excludes pool acquire/backoff | Operation-level deadline |
| Equating k6 target RPS with achieved RPS | Generator drops/queues requests | Measure actual starts/completions |
| Giving server stubs unbounded queues | Creates hidden unmeasured bottlenecks | Bounded/calibrated simulators |
| Relying on a single run | JIT/GC/CI noise | Warm-up, repetitions, variance |
| Publishing CI shared-runner numbers as official capacity | Uncontrolled CPU contention | Isolated benchmark resources |
| Merging p95 across multiple routes | Masks a broken route | Bounded route/partner breakdowns |
| Putting raw URIs/user IDs in metric labels | High cardinality and PII leaks | Route templates, bounded tags |
| Enabling full wire logging during spikes | Burns CPU/disk and leaks secrets | Sampling/redaction, controlled logging |
| Testing only the spike without waiting for recovery | Misses retry debt/leaks | Recovery and soak phases |
| Assuming timeouts mean server rolled back | Remote mutation may have committed | Outcome uncertainty/reconciliation |
| Raising timeouts indefinitely | Lengthens queues and worsens TTR | Consistent deadlines and shedding |
| Firing unapproved load spikes at partner production | Causes outages/quota hits/violations | Approved local/staging load only |

## 22. Scenario Exercises with Answers

**Scenario 1.** Baseline 200 ops/s, surge 1,200 ops/s, steady upstream 700 ops/s. No drops, no retries, 20-second surge. Roughly how much does the backlog grow?

**Answer:** `(1,200 − 700) × 20 = 10,000` operations in a fluid queue model. In practice, queues/deadlines/rejections alter the result.

**Scenario 2.** After the surge, arrivals return to 200 ops/s with 700 ops/s capacity and a 10,000 backlog. Ideal drain time?

**Answer:** `10,000 / (700 − 200) = 20 s`. This is not automatically TTR, as p95/errors/circuits/resources may still lag behind thresholds.

**Scenario 3.** k6 is configured for 1,200 arrivals/s yet `dropped_iterations` rises and actual starts hit only 800/s. Can you claim the SUT survived a 1,200/s spike?

**Answer:** No. The generator failed to deliver the load. Fix VU/resource limits or mark the test inconclusive.

**Scenario 4.** A 100-user closed-loop test sees RPS drop as latency rises. Does this represent a 1,200/s webhook burst?

**Answer:** Not directly. Webhook bursts require arrival-rate workloads; closed-loop fits interactive users with think times.

**Scenario 5.** 400 logical operations issue 1,000 outbound attempts. Cohort retry amplification?

**Answer:** `1000 / 400 = 2.5` attempts/operation. Report alongside failure distribution/counts; never count original calls alone.

**Scenario 6.** With the breaker OPEN, HTTP client p95 drops from 2 seconds to 100 ms while 90% of operations are rejected. Has the system recovered?

**Answer:** No. p95 of surviving attempts is biased; operation success/goodput fails criteria.

**Scenario 7.** Load drops at second 151; metrics stay within criteria continuously from second 171 through the end of second 200 (30 bins). TTR by stable-start definition?

**Answer:** `171 − 151 = 20 s`; confirmed only after observing the full window. State `W=30s` and thresholds clearly.

**Scenario 8.** `maxConnections=64` on WebClient over HTTP/2. Can you claim at most 64 concurrent HTTP calls?

**Answer:** No. One HTTP/2 connection multiplexes many streams. Measure stream concurrency, pool/acquire semantics, and use a global bulkhead if needed.

**Scenario 9.** `pendingAcquireTimeout=150ms`, `responseTimeout=1s`, caller budget 2s. Does that guarantee total operation stays ≤ 1.15s?

**Answer:** No. Operations also include adapter queues, retries, backoff, decoding, and other phases. Use an outer deadline tracking remaining budget.

**Scenario 10.** Caller times out after 2 seconds, yet an executor queue holds the job 20 seconds before sending the request. Why does TTR suffer?

**Answer:** The system executes dead work, burning capacity after callers abandoned it. Use bounded queues, queue-age/deadline checks, and cancel pending work.

**Scenario 11.** To "fix 503s," a team raises immediate retries from 1 to 5 without jitter. What is the risk?

**Answer:** Retry storms overload upstream further; attempt rates, queues, CPU, and connection pressure climb, lengthening TTR. Use retry budgets, backoff+jitter, and rate limiting/circuit breakers.

**Scenario 12.** A POST times out after sending its full body. Should the client auto-retry with a new idempotency key?

**Answer:** No. Remote may have committed. Keep one stable idempotency key across attempts, reconcile state, and follow a safe contract.

**Scenario 13.** A team measures p95 on `200` responses only, seeing improvement from 500 ms down to 200 ms after enabling fast-fail, yet success drops from 95% to 50%. Conclusion?

**Answer:** Cannot be called an overall improvement. Goodput and availability dropped. Compare operation-level outcomes, latency, and error budgets together.

**Scenario 14.** Stub uses `Semaphore(40)` yet its 96-thread fixed executor has an unbounded queue. `503`s barely appear during spikes—why?

**Answer:** Requests wait inside the executor queue **before** reaching the Semaphore; the test creates a hidden queue. Use bounded executors/explicit admission and track stub queues.

**Scenario 15.** Circuit breaker returned to CLOSED yet the client pool pending queue still holds 2,000 requests; operation p95 > 3s. Recovered?

**Answer:** No. TTR must include latency, queue/pool saturation, goodput, and error rates—not breaker state alone.

**Scenario 16.** k6 aggregated p95 = 420 ms across baseline, spike, and recovery combined. Can you compute TTR?

**Answer:** No. You need time series anchored to downshift and a stable window; summaries never tell when stability returned.

**Scenario 17.** App receives 2,000 req/s yet the remote partner sees only 800/s because the rest reject locally. What must the report add?

**Answer:** Separate offered/actual logical starts, local rejections, goodput, and HTTP attempts. Looking solely at remote RPS makes the app appear under low load.

**Scenario 18.** The spike ends and p95 drops immediately, yet GC/heap climbs steadily for 10 minutes. Did the system pass?

**Answer:** Not conclusively. Enforce post-spike soak/resource-leak thresholds; a memory leak may exist despite temporarily low latency.

## 23. Checklist Before, During, and After Spike Tests

### Before Running

- [ ] Clear experimental objectives: spike factor, hold duration, baseline, and TTR target.
- [ ] Agree that **offered logical operations** differ from HTTP attempts and goodput.
- [ ] Pick open-/closed-loop workload matching business reality, with proof of planned/started rates.
- [ ] Target only approved local/staging environments; never stress partner production without authorization.
- [ ] Document test data/auth/tenants, URI distributions, method mixes, payload sizes, and cache hit ratios.
- [ ] Ensure generator has VU/CPU/memory/network headroom and monitor `dropped_iterations`.
- [ ] Calibrate stub/partner capacity, response delays/status mixes, and fault profiles.
- [ ] Record actual Spring RestClient/WebClient/JDK HttpClient transports and versions.
- [ ] Save pool/max connections/pending acquire, executor/bulkhead, timeouts, and retry/circuit policies per run.
- [ ] Keep warm-up and baseline phases long enough for reliable data.
- [ ] Capture timestamped metrics for generator, logical operations, HTTP attempts, pools, breakers, GC, and upstream.
- [ ] Define p95/p99 histograms/windows, missing-data policies, and error taxonomies.
- [ ] Lock `R(t)`, recovery window `W`, and downshift anchor `t₂` before running.

### During the Spike

- [ ] Measure actual offered/started rates, not just target profiles.
- [ ] Track goodput and success/error/rejection/timeout counts per logical operation.
- [ ] Track HTTP attempt rates/statuses/errors, retry amplification, and backoff.
- [ ] Track pool pending/acquire, active connections, executor queues, and global bulkhead rejections.
- [ ] Track p95/p99 per operation and HTTP attempt with explicit populations.
- [ ] Monitor oldest queued work and deadline-expired in-flight operations where available.
- [ ] Monitor remote `429/503`s, response latency, and `Retry-After` adherence.
- [ ] Never attach IDs/tokens/raw URLs to metric labels or log full request bodies.
- [ ] Enforce safety aborts if staging/producer/partner resource limits are breached.

### During Downshift and Measuring Recovery

- [ ] Record the timestamp when actual offered load returned to baseline.
- [ ] Do not stop telemetry when the spike ends; keep recovery/soak running long enough.
- [ ] Never treat empty pools or pretty HTTP p95 while the breaker is OPEN as recovered.
- [ ] Require a continuous stable window meeting goodput, p95/p99, error, queue/in-flight, and retry criteria.
- [ ] Report TTR alongside `W`, thresholds, and observation horizon; report censored/inconclusive if unrecovered.
- [ ] Inspect retry timers, cancelled futures/streams, pending acquires, and thread/socket cleanup.
- [ ] Inspect GC/heap/CPU and leaks after the spike, not just transient latency.
- [ ] Compare against baselines and repeated runs under identical workloads.

### When Making Tuning Decisions

- [ ] Back every change with a metric-supported bottleneck hypothesis.
- [ ] Change few parameters at once; avoid mixing arbitrary pool/queue/retry/breaker tweaks.
- [ ] Avoid unbounded queues, per-attempt deadline resets, and retry storms.
- [ ] Balance goodput, local shedding, tail latency, memory/CPU, and TTR.
- [ ] Never trade away authorization or data integrity for throughput.
- [ ] Check HTTPS/proxy/HTTP2/connection-reuse gaps between benchmarks and production.
- [ ] Prepare a rollback plan and accepted error-budget criteria.

**Key takeaway:** **Spike tests** reveal how a system reacts when offered load surges abruptly; **recovery tests** reveal how long goodput, tail latency, error rates, and queues/pools take to return to steady state **after load drops**. Compute TTR using a continuous stability window, never a single lucky p95 sample. Bound queues, concurrency, and overall deadlines to avoid burning work past its expiration; curb retry amplification so overload doesn't feed itself. Every report must disclose offered-vs-achieved load, attempts-vs-operations, controlled rejections, resource saturation, recovery definitions, and cross-run variance. A system that protects its resources and recovers rapidly is far more reliable than one that accepts every request only to spend minutes digging out afterward.
