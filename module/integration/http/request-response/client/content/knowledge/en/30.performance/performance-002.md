# Comparing Clients with the Same Timeout, Pool, TLS, and Retry Policy

## 1. Context: Why Is an HTTP Client Benchmark So Easy to Get Wrong?

This lesson belongs to the **Performance** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. The module focuses on designing reliable HTTP clients for service integration: from URIs, headers, HTTP methods, responses, and authentication to timeouts, retries, connection pooling, error handling, observability, and testing abnormal network conditions.

A team is evaluating choices among:

- `java.net.http.HttpClient` from JDK 17;
- Apache HttpClient 5 used directly or underneath Spring `RestClient`;
- Spring `RestClient` with the JDK request factory;
- Spring `WebClient` with Reactor Netty.

An initial report states:

```text
JDK HttpClient:      22 ms/request
Spring RestClient:   35 ms/request
Spring WebClient:    14 ms/request
```

At first glance, readers might easily conclude WebClient is the fastest. Yet critical information is missing:

- Did JDK use HTTP/1.1 while WebClient used HTTP/2, or both HTTP/1.1?
- Was real TLS enabled? Were connections and TLS sessions reused?
- Were request/response sizes, body decoding, and JSON mappers identical?
- Where were connect/read/request timeouts configured? Do those timeouts actually have the same meaning?
- Did Apache have a pool limit of 20 connections, Reactor Netty 100, and JDK no equivalent cap on total concurrent connections?
- Did one side disable retries while another retried three times on HTTP 503?
- Was reported duration measured up to response headers or until the full body was read?
- Were concurrency levels, warm-up duration, JVM flags, and benchmark hosts identical?
- Were p95/p99, errors, physical request counts, and server load measured, or only the average of successes?

If conditions are not equivalent, **this is not a fair client comparison**. The mission of this lesson is to design reproducible benchmarks, clearly define equivalence boundaries, and interpret results from data rather than picking the "fastest library" from a single number.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the **API facade** (`RestClient`, `WebClient`) from the **HTTP transport implementation** (JDK, Apache 5, Reactor Netty).
2. Define identical request workloads, protocols, TLS, timeouts/deadlines, connection/retry budgets, and concurrency levels.
3. Explain why **pool size is not an equivalent quantity** between HTTP/1.1 and HTTP/2, or among JDK/Apache/Reactor Netty.
4. Measure p50/p95/p99 latency, throughput, error ratio, retry amplification, CPU, memory, GC, and connection behavior with clear sampling.
5. Build a **retry-off** baseline, then apply the same retry policy to eligible operations.
6. Verify handshakes, keep-alive, warm vs cold connections, concurrency, and saturation.
7. Distinguish client timeouts without an HTTP status from actual HTTP 408/429/502/503/504 responses.
8. Write controlled tests with a local test server; understand when out-of-JVM benchmarks, independent load generators, and fault injection are needed.
9. Spot coordinated omission, wrong latency measurement scopes, pool starvation, and logging/tracing overhead.
10. Present a scoped conclusion: which client meets the **SLO and operational capacity of a specific workload**, without claiming "fastest in all circumstances."

**Technical scope:** Java 17+, Spring Framework 6.x / Spring Boot 3.x, Apache HttpClient 5, JDK HttpClient, and Reactor Netty. Exact transport configurations vary by version, especially for TLS, connection pools, and timeouts. Code snippets are illustrative examples for building benchmarks; numerical figures in this lesson are **simulated**, not actual product benchmark results.

## 2. Picking the Right Target to Compare: Facade vs Transport

`RestClient` and `WebClient` are Spring APIs for constructing HTTP requests, deserializing responses, and integrating with applications. Network timing and connection behavior are largely determined by the **underlying transport**.

| Configuration | Application-Level API | Typical Transport | Execution Model |
|---|---|---|---|
| JDK HttpClient | `HttpClient.send` / `sendAsync` | JDK HTTP implementation | Blocking or future-based async |
| Apache HttpClient 5 | `CloseableHttpClient.execute` | Apache HttpComponents 5 classic | Blocking HTTP request |
| RestClient + Apache 5 | Spring `RestClient` | `HttpComponentsClientHttpRequestFactory` | Synchronous |
| RestClient + JDK | Spring `RestClient` | `JdkClientHttpRequestFactory` | Synchronous |
| WebClient + Reactor Netty | Spring `WebClient` | `ReactorClientHttpConnector` | Reactive/nonblocking |
| WebClient + other connector | Spring `WebClient` | Depends on `ClientHttpConnector` | Connector-dependent |

**Comparing `RestClient` and `WebClient` generically lacks context.** A `RestClient` backed by Apache differs from a `RestClient` backed by JDK. A `WebClient` built with the default builder may differ from one using an application-configured connector; Spring Boot versions can change auto-configuration.

Label benchmarks with the **actual transport**:

```text
jdk17-httpclient-h1
restclient-apache5-h1
restclient-jdk-h1
webclient-reactornetty-h1
```

Run HTTP/2 as a **separate benchmark group**. Never conclude RestClient is "slow" simply because its underlying transport was given a smaller pool.

### 2.1. Two-Layer Comparison: Transport vs Developer Experience

A solid plan has **two layers**:

**Layer A — transport-oriented:** requests carry identical bodies, receive identical byte counts, and skip complex JSON mapping; isolates network I/O, pool, TLS, and protocol overhead.

**Layer B — application-oriented:** uses clients exactly as in production (interceptors, auth, Jackson, compression, metrics, retries) and measures through DTO/domain validation completion.

If Layer A is equivalent while Layer B diverges, the cause may lie in converters, operator chains, body buffering, thread scheduling, or instrumentation. Measuring only B obscures the root cause; measuring only A misses real application costs.

### 2.2. Blocking vs Nonblocking Does Not Mean Absolutely Faster/Slower

Nonblocking WebClient can serve many in-flight I/O operations without tying up a thread per request, yet it cannot by itself reduce network RTT or server processing time.

Blocking RestClient can be highly effective at moderate concurrency with small responses. At high concurrency, thread count, memory, and scheduler contention become significant factors. Measure simultaneously:

- Operation latency, including queue time waiting for permission to issue the request.
- Active threads, memory, CPU, and GC.
- Open connections, pending acquires, and utilization.
- Backpressure or backlog as load grows.
- Error rate and on-time completion before deadlines.

**Never run `WebClient.block()` on Netty's own event loop.** If a synchronous comparison needs to block in the load generator thread, use separate bounded worker threads and explicitly label the mode as "synchronously awaited WebClient," not pure reactive performance.

## 3. Defining the Benchmark Question and Success Criteria

A benchmark should answer a concrete question:

> With HTTPS, HTTP/1.1, a 2 KiB JSON response, concurrency 64, no retries, a 2-second overall deadline, and the same workload, which client achieves at least 1,000 successful requests/s with p99 operation latency under 250 ms, error ratio under 0.1%, and within CPU/memory budgets?

This is an example SLO defined by a team, **not a standard threshold** for every integration.

### 3.1. Fixing Independent Variables

| Variable | How to Lock in the Benchmark |
|---|---|
| Target URL | Same test server / same endpoint |
| Method/path/query | Same request-target and canonical query semantics |
| Request headers | Same Accept/Content-Type/mock Auth; no extra cookies/tracing headers |
| Request body | Same bytes or same JSON semantics depending on test layer |
| Response body | Same size, content type, compression policy |
| Protocol | HTTP/1.1 first, HTTP/2 as a separate scenario |
| TLS | Same CA, peer identity, verified TLS version/cipher policy, and session mode |
| Redirects | Same policy, usually disabled for baseline |
| Proxy | Same proxy/no-proxy, same DNS and routing |
| Connection reuse | Same keep-alive, max idle/TTL policy where possible |
| Pool/concurrency | Same external *max in-flight* and closest transport bounds; document differences |
| Timeout/deadline | Same app-layer objective + closest equivalent per-phase limits |
| Retry | Disabled for baseline; identical policy and attempts in retry scenario |
| Authentication | Mock token; avoid OAuth refresh in baseline |
| JSON | Same parser/DTO and validation semantics |
| Instrumentation | Identical logging/tracing/metrics or disabled in baseline |
| JVM/runtime | Same JDK patch, heap, GC, CPU affinity/quota, and OS settings |
| Warm-up | Same JIT/class loading/connection warm-up procedure |
| Load generator | Same arrival schedule or concurrency; unchanged across candidates |

Some variables **cannot be locked identically** because transports manage internals differently. Explicitly note "not equivalent" rather than declaring "same pool size = 64" when that is untrue.

### 3.2. Choosing Representative Workloads

No single benchmark characterizes all endpoints. Four groups can be established:

1. **Small GET:** 200 B request headers, 1–2 KiB JSON response, heavy connection reuse.
2. **POST with JSON body:** 5 KiB request, 2 KiB response, no retries unless idempotency is proven.
3. **Large response:** 2–20 MiB JSON/file, measuring full-body consumption and memory.
4. **Abnormal network:** delayed headers, slow body, 429/503, resets, TLS failures, and pool saturation.

For each group, measure *cold start* (first request) and *steady state* (warm connections) separately. Do not lump cold handshakes with warm p50 and claim the figure represents both.

## 4. Standardizing Request and Response Before Measuring

Sample contract:

```http
GET /api/v1/items?category=BOOK&limit=25 HTTP/1.1
Host: bench.example.test
Accept: application/json
Authorization: Bearer fixture-benchmark-token
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"items":[{"id":"item-1","available":true}],"nextCursor":null}
```

The test server must return identical bytes/status to all candidates. If testing compression, specify `Accept-Encoding` and compare both the *decompressed* representation and bytes on the wire. If one client enables gzip automatically while another does not, throughput may differ due to bandwidth and codec CPU rather than the HTTP client itself.

### 4.1. Mandatory Assertions Before Benchmarking

Before capturing numbers, use a local test server to assert:

- Correct method, path, query, and headers.
- No forwarding of cookies/Authorization from another upstream.
- Correct `Content-Type` and body length/JSON semantics.
- Responses are fully consumed or closed with proper ownership.
- Redirects do not change host/protocol outside policy.
- Actual protocol used is HTTP/1.1 in the h1 group and HTTP/2 in the h2 group.
- TLS properly verifies hostname/trust (verification is not disabled).
- Candidates do not auto-retry outside policy or cache results differently.
- Physical outbound attempts and logical operations are recorded separately.

**If a client fails to send the same request or read the same response, stop the benchmark and fix the configuration first.** Measurements generated with different inputs are untrustworthy.

### 4.2. Ensuring Every Candidate Does the Same Work

Example of an unfair test:

```java
// Candidate A: reads and parses the entire JSON body.
MyDto a = restClient.get()
        .uri("/api/v1/items")
        .retrieve()
        .body(MyDto.class);

// Candidate B: only receives response headers and returns.
Mono<ClientResponse> b = webClient.get()
        .uri("/api/v1/items")
        .exchangeToMono(Mono::just);
```

These two codepaths do not perform the same work. In WebClient, when using `exchangeToMono`, ensure the body is consumed/released within lifecycle bounds; never return `ClientResponse` outside the scope where the response gets released. The equivalent measurement is `bodyToMono(MyDto.class)`, validating the DTO, and recording end time when the publisher completes.

In the JDK client, `BodyHandlers.ofInputStream()` may return the stream before all bytes are read; for full-body comparison, read, verify byte count, and close the stream before recording completion.

## 5. Timeouts: Same Number Does Not Mean Same Scope

### 5.1. Four Timeouts to Distinguish

| Timeout | Purpose | Failure If Ignored |
|---|---|---|
| **Pool acquire / pending acquire** | Bounds waiting for a connection lease | Requests stall in pool before touching the network |
| **Connect** | Bounds TCP connection establishment, dependent on stack and TLS phase | Excessive wait during connect |
| **Response/read** | Waits for headers or intervals between data reads per transport | Hanging upstream, infinite stream read |
| **End-to-end operation deadline** | Bounds total time from admission through body/decode/validation, including retry/backoff | Client exceeds budget even though individual attempts don't time out |

Do not confuse HTTP `408 Request Timeout`/`504 Gateway Timeout` as the same mechanism as a client-side timeout. Those are **HTTP response statuses** actually received, whereas a client timeout may have no status at all.

### 5.2. Shared Budget Example

Set:

```text
overall operation deadline  = 2.0 seconds
pool acquire limit          = 0.25 seconds
connect limit               = 0.50 seconds
per-attempt response budget = 1.20 seconds
reserve for decode/return   = 0.10 seconds
max in-flight operations    = 64
max retry attempts          = 1 (baseline)
```

This is a **benchmark/application-layer objective**, not a claim that every HTTP library has an identical "response budget = 1.2 s" API. For each implementation, map timeouts to the transport and **re-measure** using a fake server.

When retries are enabled, the overall deadline is the final backstop:

```text
remaining = overall_deadline - monotonic_now
attempt_budget = min(configured_attempt_budget, remaining - response_reserve)
```

If `remaining` is insufficient, **do not start a new attempt**. A request timeout may only cancel waiting on the client; upstream side effects might still occur.

### 5.3. Never Assume Identical Semantics

- **JDK HttpClient:** `HttpClient.Builder.connectTimeout` sets connect timeout; `HttpRequest.Builder.timeout` specifies request timeout per JDK API. There is no public "pool acquire timeout" equivalent to Apache 5.
- **Apache HttpClient 5:** connection request timeout (waiting on pool), connect timeout (on connection configuration/transport), and response/socket timeout are distinct concepts; exact placement depends on version and request config.
- **Reactor Netty:** `ConnectionProvider.pendingAcquireTimeout`, Netty connect timeout option, and Reactor Netty `responseTimeout` have their own start/end points; `Mono.timeout` at the WebClient layer may cover decoding/downstream too, but does not replace per-phase timeouts.
- **Spring RestClient:** `RestClient` is a facade. Actual timeouts are managed by `ClientHttpRequestFactory`; never compare `RestClient` with JDK while ignoring the request factory.

A fair benchmark requires **fault injection to verify** which candidate times out at which phase, rather than merely reading numbers off a builder.

### 5.4. Matching Overall Deadline Matters More Than Matching Setter Names

If library A has `readTimeout=1s` between reads while library B has a total `responseTimeout=1s`, a server trickling 1 byte every 500 ms can keep A waiting far longer while B aborts early—**even though both configure 1s**.

How to handle:

1. Define an overall deadline at the application layer.
2. Set per-phase timeouts as closely equivalent as possible.
3. Use a fake server to inject delayed headers, trickle bodies, pool starvation, and connection failures.
4. Record the **actual elapsed time until cancellation** and the reason.
5. Document API/transport differences and limitations in the report.

Do not write "same timeout" merely because two setters take `Duration.ofSeconds(1)`.

## 6. Pools and Concurrency Limits: Understand Protocol Behavior

### 6.1. HTTP/1.1: Connection Reuse and Pool Capacity

An HTTP/1.1 connection typically serves one active request sequentially at a time in standard implementations; multiple concurrent requests generally require multiple connections. Connection keep-alive reduces TCP/TLS handshakes, yet too many idle connections hold resources on both client and server.

Metrics typically needing observation:

- Leased/active connections.
- Idle connections and TTL/idle eviction.
- Pending acquire queue and acquire wait p95/p99.
- Max total / max per-route.
- New connections/s and reuse ratio.
- Server-side connection limit/backlog.
- TLS handshakes/s and session reuse.

### 6.2. HTTP/2: One Connection Can Carry Many Streams

HTTP/2 supports multiplexing, so `maxConnections=64` does not mean "64 max requests" if a single connection carries multiple concurrent streams. Stream count is bounded by config/protocol (e.g., server `SETTINGS_MAX_CONCURRENT_STREAMS`) and flow control; performance is also affected by stream scheduling and TCP head-of-line blocking.

**Compare the same HTTP version first**, then measure HTTP/2 as a distinct protocol option. Do not use "number of connections" as the sole unit to conclude clients A and B have identical parallelism capacity.

### 6.3. JDK HttpClient Lacks Pool Knobs Equivalent to Apache

JDK `HttpClient` maintains internal connection pooling/reuse but does not expose a convenient public API to set **max total active connections** and **max per-route leased connections** like Apache 5. Certain system properties relate to idle pool sizing, yet they are **not** equivalent to `PoolingHttpClientConnectionManager.setMaxConnTotal`.

Therefore, with JDK:

- Reuse **one shared HttpClient instance**; do not create a new one per request.
- Bound **logical in-flight requests** externally via a semaphore/bounded executor.
- State clearly that this is an **application concurrency gate**, not a guarantee that socket count equals N.
- Measure actual TCP connections via transport/server/netstat/OS telemetry rather than asserting pool size from the semaphore.

With Apache 5/Reactor Netty, you can set pool bounds while also using an external concurrency gate. Report **both limits** in conclusions.

### 6.4. Shared Bounded Concurrency Across Candidates

A design may issue at most 64 permits before calling any candidate:

```java
Semaphore inFlight = new Semaphore(64, true);

void runOne(Callable<Void> call) throws Exception {
    boolean acquired = inFlight.tryAcquire(
            250, TimeUnit.MILLISECONDS);

    if (!acquired) {
        throw new RejectedExecutionException(
                "Benchmark in-flight gate saturated");
    }

    try {
        call.call();
    } finally {
        inFlight.release();
    }
}
```

This is **illustrative gating**: the permit must be held until body/decode completes. In a reactive pipeline, the permit must be released on **complete, error, and cancel**, not immediately on `subscribe()` or when headers alone arrive. If a concurrent runner uses 64 threads and each task holds a permit, also log queue wait before the permit for end-to-end measurement.

A fair semaphore reduces some waiting bias, though semaphore fairness and queueing carry overhead. When measuring peak throughput, an unfair gate may be chosen if the policy is documented. Regardless of type, every candidate must share the exact same gate logic.

## 7. TLS: Differences Too Easily Blamed on the Client

### 7.1. Cold Connections Differ from Warm Connections

An HTTPS request can involve:

```text
DNS -> TCP handshake -> TLS handshake -> HTTP request -> headers/body
```

When a connection is kept alive, subsequent requests skip the TCP/TLS handshake. TLS 1.3, certificate chains, SNI, hostname verification, session resumption, ALPN, TLS provider (JSSE vs Netty/native OpenSSL), and cipher suites all impact CPU/latency.

Measure separately:

- **Cold:** connection not yet established; measures DNS/TCP/TLS establishment.
- **Warm:** connection already established and stably reused; measures HTTP exchange.
- **Reconnect/churn:** server closes idle connections, proxy rotates, TLS session resumption, or cold spikes.

Do not merge all three into a single number without stating their proportions.

### 7.2. TLS Policy Must Be Equivalent **and Secure**

Minimal shared policy:

1. Same HTTPS endpoint, certificate chain, and controlled trust anchors.
2. Hostname verification always enabled.
3. Same allowed TLS protocol versions/ciphers where supported by the stack; if not, document differences.
4. Same proxy/SNI/ALPN expectations.
5. Separate HTTP/1.1, HTTP/2, and session resumption groups.
6. Never disable certificate validation or use trust-all `X509TrustManager` or `NoopHostnameVerifier` just to "reduce overhead."
7. Record the TLS provider and any offload/native crypto options.

**Correctly working TLS is a mandatory requirement, not something to sacrifice for a pretty p99.** If JDK uses JSSE while Reactor Netty uses native OpenSSL, the benchmark is comparing **TLS providers too**, not just Java API facades. To isolate TLS cost, run an additional unencrypted internal HTTP baseline in a separate test environment; never infer from it that production can drop TLS.

### 7.3. Verify Using the Request Receiver

The test server/gateway can log:

- Negotiated protocol (HTTP/1.1 or h2).
- TLS version and cipher.
- SNI/server name and certificate identity.
- New vs reused TCP connections.
- Remote endpoint/connection IDs.
- Handshake failures and resumption when telemetry exists.

This is test metadata; never log private keys, tokens, or real payloads. For test TLS truststores, use team-controlled test CAs/certificates and trust them **properly**, without disabling verification.

## 8. Retry: One Small Difference Can Invert Every Conclusion

### 8.1. Start with Retries Disabled

Some transports or wrappers automatically retry requests deemed idempotent, while others do not; Spring layers/Resilience4j may also retry. To measure a pure single attempt:

- Disable automatic retries at every configurable layer.
- Ensure gateways, proxies, and servers do not generate or hide extra attempts.
- Verify physical request counts at the test server.
- Report `attempts_per_operation`; baseline should be ≈ 1, barring documented exceptions.
- Disable redirects for the baseline to avoid hidden second requests.

**"One method call" does not necessarily equal "one HTTP attempt"** if retries happen in the transport or gateway.

### 8.2. After Baseline, Apply the Same Retry Policy at Orchestration Layer

Example policy exclusively for GET or verified idempotent operations:

```text
retryable status: 429, 502, 503, 504 (per API contract)
retryable transport: select transient connection failures
maxAttempts: 3 (initial + up to 2 retries)
backoff: exponential + full jitter
Retry-After: honored when contract permits
overallDeadline: 2 seconds
perAttemptTimeout: min(remaining, configured cap)
idempotencyKey: preserved for the same business operation
```

Do not retry all POSTs, PATCHes, or decoding errors by default. If a POST was processed but the response was lost, a retry can cause duplicate side effects; a provider idempotency key + status lookup/reconciliation is required.

### 8.3. Use the Same Retry Controller

To compare transports, place retry logic in **a single calling layer** wrapped around the adapters, rather than client A using Resilience4j, B using Netty's default retry operator, and C using Apache automatic retries.

Adapters should perform **only one attempt** without adding their own backoff. The orchestrator decides whether to retry on status/error, enforces the deadline, and applies the identical policy across all adapters.

### 8.4. Measure Retry Amplification and True Success

```text
logical_operations = 1,000
physical_attempts = 1,350
retry_amplification = 1350 / 1000 = 1.35
```

Important throughput metrics include:

- **Successful logical operations/s** — value delivered to users.
- **Physical HTTP attempts/s** — load imposed on upstream.
- **Attempt success/error** and **final operation success/error**.
- **Operation latency** including all attempt times + backoff + pool wait.
- **Deadline misses** and operations ending with unknown outcome.

If a candidate reports 2,000 req/s by counting attempts while only 1,000 operations completed, you cannot conclude it is twice as fast.

### 8.5. Uniform Retries Do Not Guarantee Identical Behavior

Even with shared orchestration, each transport has different error categories, cancellation semantics, and automatic connection reuse. Standardize outcome classification (`connect_timeout`, `response_timeout`, `http_5xx`, `decode_error`, `cancelled`), and verify each real fault against a fake server.

One strict rule: **when the overall deadline is nearly exhausted, never start a retry lacking enough budget to complete**.

## 9. Designing a Reproducible Benchmark Environment

### 9.1. Test Diagram

```mermaid
flowchart LR
    L[Load driver / scheduler] --> C[HTTP client adapter]
    C --> P[Connection pool / transport]
    P --> N[Network / loopback]
    N --> S[HTTP benchmark server]
    S --> N
    C --> O[Latency + outcome recorder]
    S --> M[Server-side connections, status, latency]
    L --> R[Report p50 p95 p99 throughput errors CPU GC]
    O --> R
    M --> R
```

You can run a **local loopback benchmark** to measure relative overhead and a **remote/LAN benchmark** to measure operational scenarios. Both serve different goals:

- Loopback reduces network variance, making scheduling, allocation, and codec costs clearer. A co-located server **contends for CPU/GC/network stack** with the client; separate processes and measure both.
- LAN/remote closer to production reflects real DNS, TLS, routing, RTT, proxies, and egress. However, noise from other machines, autoscaling, and network jitter makes root-cause attribution harder.
- Never benchmark directly against Partner production without explicit sandbox/quota/permission. Side-effecting POSTs require fakes/sandboxes and proper idempotency.

**The test server needs sufficient capacity** so it does not create client-dependent bottlenecks. If the server hits 100% CPU or max connections, you are measuring **server saturation too**, not just the client. Server saturation is still useful in capacity testing, provided it is labeled accurately.

### 9.2. Configuration Must Be Recorded Alongside Reports

Illustrative test manifest:

```yaml
experiment: outbound-http-client-comparison-h1
runtime:
  java: "17.x (record exact patch version)"
  spring: "6.x (record exact patch version)"
  httpcomponents: "5.x (record exact patch version)"
  reactor_netty: "1.x (record exact patch version)"
  os: "Linux x86_64, kernel version"
  cpu_limit: "4 logical CPUs"
  heap: "2 GiB"
  gc: "G1"
transport:
  protocol: "HTTP/1.1"
  tls: "TLS 1.3, certificate verification enabled"
  keep_alive: true
  redirects: false
  compression: false
budget:
  operation_deadline_ms: 2000
  connect_timeout_ms: 500
  pool_acquire_budget_ms: 250
  response_budget_ms: 1200
  max_in_flight: 64
  retry_max_attempts: 1
workload:
  request: "GET /api/v1/items?category=BOOK&limit=25"
  response_size_bytes: 2048
  warmup: "60s"
  measurement: "180s"
  repetitions: 5
```

This is a **descriptive manifest**, not a file generated in the module. Versions must be filled from the project's actual dependencies; never report "Java 17.x" without the patch version when sharing formal benchmarks.

### 9.3. Load Scenarios

Run at minimum:

| Scenario | Objective | Illustrative Load |
|---|---|---|
| Low load | Non-saturated overhead | 1 in-flight |
| Moderate load | Reuse/pool and scheduling | 16–32 in-flight |
| Near saturation | Throughput and p99 tail | 64–128 in-flight |
| Beyond capacity | Backpressure, queue wait, rejection | Increase arrival rate past capacity |
| Cold TLS | Handshake and startup latency | Fresh client/connection per design |
| Idle reconnect | TTL/keep-alive/remote close | Long pause then resume sending |
| HTTP errors | Unmissed status mapping | Probabilistic 429/503 |
| Network faults | Deadline/cancellation correctness | Delays, stalls, resets, aborted bodies |

**Never test just one concurrency level** and declare client X best. A client with low p50 at concurrency 1 may have poor p99 at 200 in-flight and fail production SLOs.

### 9.4. Interleave Runs to Reduce Bias

Running candidate A all morning and B in the afternoon introduces differences in CPU thermals, background load, caches, or network conditions. Instead:

1. Warm up candidate A, measure one block.
2. Warm up B, measure one block.
3. Repeat in alternating or randomized block order.
4. Perform at least several independent repetitions.
5. Report median/confidence intervals or ranges across runs, not a single run.
6. Check versions/configs/CPU throttling/GC between runs.
7. Do not reuse the same JVM process if the previous candidate leaves background threads/connection pools skewing subsequent tests.

## 10. JDK HttpClient: An Adapter with Clear Pool Limits

Illustrative configuration for Java 17, HTTP/1.1 protocol, default HTTPS verification (production/test truststore must be properly configured):

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient jdkClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofMillis(500))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://bench.example.test/api/v1/items"
              + "?category=BOOK&limit=25"))
        .timeout(Duration.ofMillis(1200))
        .header("Accept", "application/json")
        .header("Authorization", "Bearer fixture-benchmark-token")
        .GET()
        .build();

CompletableFuture<HttpResponse<byte[]>> future =
        jdkClient.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofByteArray());
```

**Key points to understand:**

- `HttpClient` is reused across requests; never instantiate a new one per benchmark iteration.
- `BodyHandlers.ofByteArray()` reads the entire response body (bounded workload), so future completion includes body receipt. For very large responses, use streaming to avoid skewed allocations.
- `HttpRequest.timeout` is not a one-to-one equivalent of Apache `responseTimeout` or Netty `responseTimeout`; to be fair, measure behavior under fault injection and apply an outer deadline.
- `connectTimeout` applies only when a new connection is needed and does not linearly slow down reused requests.
- JDK HttpClient lacks public max-total/max-per-route pool controls equivalent to Apache 5; benchmarks use bounded application concurrency and measure actual connection reuse.
- `HttpClient.Builder.version` expresses a protocol version preference; the server must also support/negotiate it. Record the protocol observed at the server rather than trusting the builder blindly.
- For TLS, never replace the hostname verifier with a no-op. If benchmarking with a private CA, configure a truststore/SSLContext with controlled test trust anchors.

### 10.1. Timing Around sendAsync

Measure as follows:

```java
long startNanos = System.nanoTime();

CompletableFuture<HttpResponse<byte[]>> future =
        jdkClient.sendAsync(
                request, HttpResponse.BodyHandlers.ofByteArray());

future.whenComplete((response, failure) -> {
    long elapsedNanos = System.nanoTime() - startNanos;
    Integer status = response == null
            ? null : response.statusCode();

    // Record into a bounded recorder/histogram.
    recorder.recordAttempt(
            elapsedNanos, status, failure == null);
});
```

`recorder` is a benchmark component implemented by the team. When `failure` is non-null, classify by exception types; do not log messages/raw URIs. `whenComplete` executes per future completion semantics; check callback overhead in microbenchmarks. For overall deadlines, if a user cancels the future or an outer timeout fires, record cancellation/timeout and never treat an attempt as successful merely because headers arrived before the body finished.

### 10.2. Benchmarking JDK Synchronous send Also Makes Sense

`send` and `sendAsync` are distinct modes:

```java
HttpResponse<byte[]> response = jdkClient.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
```

Run blocking mode separately with a bounded executor if the real application uses blocking code. Never compare throughput of blocking `send` on 8 threads against nonblocking WebClient at 128 in-flight and blame the difference on the "HTTP client."

## 11. Spring RestClient + Apache HttpClient 5: Explicitly Bounded Pool

Illustrative configuration with Apache HttpComponents 5 classic:

```java
import java.time.Duration;

import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(64)
                .setMaxConnPerRoute(64)
                .setDefaultConnectionConfig(
                        ConnectionConfig.custom()
                                .setConnectTimeout(
                                        Timeout.ofMilliseconds(500))
                                .setSocketTimeout(
                                        Timeout.ofMilliseconds(1200))
                                .build())
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(
                Timeout.ofMilliseconds(250))
        .setResponseTimeout(
                Timeout.ofMilliseconds(1200))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://bench.example.test")
        .requestFactory(factory)
        .build();
```

**Compatibility note:** `ConnectionConfig`, socket timeout, TLS strategy, and request factory APIs may change across Apache HttpClient 5/Spring Framework minor versions. The example demonstrates the concepts and key knobs; when running in practice, pin dependencies, compile against the project BOM, and test fault behavior.

Meanings:

- `maxConnTotal=64`: overall Apache connection manager pool limit.
- `maxConnPerRoute=64`: per-route limit.
- `connectionRequestTimeout=250ms`: wait time to lease a connection from the pool.
- `connectTimeout=500ms`: connection establishment timeout.
- `responseTimeout/socketTimeout`: timing bounds per Apache semantics; **do not claim** they sum to a 1.2-second deadline for the entire operation.
- `disableAutomaticRetries()`: keeps baseline free of silent Apache retries outside orchestration.
- `disableRedirectHandling()`: keeps baseline from issuing second requests on redirects.

**An important distinction:** While the Apache pool has exact bounds and JDK only has an external in-flight gate, do not label both as "pool of 64 connections." In result tables, state **Apache max total 64** and **JDK app in-flight gate 64 (internal pool unbounded/not configured equivalently)**.

### 11.1. Using Identical Response Handling

In the transport baseline, handle status and body inside the `exchange` callback so `retrieve` does not throw default exceptions on 4xx/5xx:

```java
record AttemptResult(int httpStatus, int bodyBytes) {}

AttemptResult invokeOnce(RestClient client) {
    return client.get()
            .uri("/api/v1/items?category=BOOK&limit=25")
            .header("Accept", "application/json")
            .header("Authorization", "Bearer fixture-benchmark-token")
            .exchange((request, response) -> {
                try (var stream = response.getBody()) {
                    byte[] bytes = stream.readAllBytes();
                    return new AttemptResult(
                            response.getStatusCode().value(),
                            bytes.length);
                }
            });
}
```

`response.getBody()` here is an InputStream scoped to the callback lifecycle; **do not return the stream outside**. For large responses, use a bounded streaming counter instead of `readAllBytes`. For JSON decode variants, deserialize with the same DTO/ObjectMapper and validate identically across all candidates.

`exchange` intentionally avoids `retrieve()`'s automatic status exceptions because the baseline benchmark measures **HTTP responses received** rather than differing exception-mapping classes. When measuring full application usage, use the real production API and document status-handling differences.

### 11.2. Lifecycle Management

`CloseableHttpClient` and the connection manager handle closing/evicting idle connections. Benchmarks must:

1. Create the client/manager **once** before warm-up.
2. Wait for warm-up/measurement to end and all in-flight operations to finish.
3. Close the client/manager per ownership; do not reopen per iteration.
4. Never close the pool before response bodies are consumed.
5. Observe leased/available/pending connections during measurement.

If warm-up pre-opens 64 connections, report **warm steady state**; if the first request creates the pool, that is a cold test.

## 12. Spring RestClient + JDK Request Factory: Isolating Facade Cost

To isolate overhead added by Spring RestClient rather than the transport, also run `RestClient` backed by the **same JDK HttpClient configuration**:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient sharedJdkClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofMillis(500))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(sharedJdkClient);

factory.setReadTimeout(Duration.ofMillis(1200));

RestClient restClientOverJdk = RestClient.builder()
        .baseUrl("https://bench.example.test")
        .requestFactory(factory)
        .build();
```

This creates a **useful comparison pair**:

- Direct JDK HttpClient, receiving byte[] then parsing.
- RestClient via JdkClientHttpRequestFactory, reading equivalent byte[]/DTOs.

Even so, the two codepaths differ in message converters, interceptors, or request factory decisions. Verify whether the transport applies the corresponding `HttpRequest.timeout` and measure actual timeouts, rather than treating `setReadTimeout` as one-to-one with JDK's direct request timeout.

Never create `new RestClient.Builder` inside a per-request loop. Apply the same construction/lifecycle policy across candidates.

## 13. WebClient + Reactor Netty: Pool, Event Loop, and Body Consumption

Example Reactor Netty HTTP/1.1 + Spring WebClient:

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.HttpProtocol;
import reactor.netty.resources.ConnectionProvider;
import reactor.netty.http.client.HttpClient;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider = ConnectionProvider.builder("bench-h1")
        .maxConnections(64)
        .pendingAcquireTimeout(Duration.ofMillis(250))
        .pendingAcquireMaxCount(512)
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient reactorClient = HttpClient.create(provider)
        .protocol(HttpProtocol.HTTP11)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
        .responseTimeout(Duration.ofMillis(1200))
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://bench.example.test")
        .clientConnector(
                new ReactorClientHttpConnector(reactorClient))
        .build();
```

Notes:

- HTTPS is activated for requests to `https://` endpoints; however, truststore, hostname, TLS version, and native provider policies must be verified separately. When using a test CA, configure proper trust anchors on Reactor Netty and all other transports.
- `protocol(HTTP11)` targets the HTTP/1.1 group; server logs must confirm the negotiated protocol.
- `maxConnections(64)` bounds Reactor Netty's pool; `pendingAcquireMaxCount(512)` is the number of requests allowed to **wait for a connection**, not 512 new connections.
- `pendingAcquireTimeout(250ms)` applies only to pending pool acquisition, not the full operation deadline.
- `responseTimeout(1200ms)` is not by default identical to JDK's `HttpRequest.timeout(1200ms)`; verify using slow-headers/slow-body scenarios.
- Event loops and connection pools may be shared with other HTTP clients when using global Reactor Netty resources. Benchmarks must isolate processes/resources or document that sharing.
- Upon completion, dispose the connection provider and loop resources **according to ownership**; never dispose a global resource still serving another candidate.

### 13.1. Reading the Full Body with WebClient for Baseline

To return a normalized `AttemptResult` without automatically throwing exceptions on 4xx/5xx:

```java
record AttemptResult(int httpStatus, int bodyBytes) {}

Mono<AttemptResult> invokeOnce(WebClient client) {
    return client.get()
            .uri("/api/v1/items?category=BOOK&limit=25")
            .header("Accept", "application/json")
            .header("Authorization", "Bearer fixture-benchmark-token")
            .exchangeToMono(response -> {
                int status = response.statusCode().value();
                return response.bodyToMono(byte[].class)
                        .defaultIfEmpty(new byte[0])
                        .map(bytes ->
                                new AttemptResult(status, bytes.length));
            });
}
```

The `Mono` completes after the body is aggregated. For responses exceeding codec limits, `DataBufferLimitException` may occur; this benchmark uses small bodies, so configure sufficient `maxInMemorySize` **with identical declared resource limits**. When comparing streaming, do not aggregate byte[] for multi-MB/GB files.

**Do not do:**

```java
// Measures only up to receiving ClientResponse, skipping body and cleanup.
return webClient.get()
        .uri("/api/v1/items")
        .exchangeToMono(Mono::just);
```

Instead, consume/release the body within a valid scope. `exchangeToMono` manages the response lifecycle once its Mono completes; returning `ClientResponse` outside to read the body later violates lifecycle rules.

### 13.2. Do Not Block the Event Loop Just to Synchronize the Benchmark Interface

Use:

```java
Mono<AttemptResult> resultMono = invokeOnce(webClient);
CompletableFuture<AttemptResult> future = resultMono.toFuture();
```

A synchronous driver may call `future.get()` from a separate thread, **not the Netty event loop**. However, to measure nonblocking scalability, use an **asynchronous load driver** rather than dedicating a blocking thread per future; otherwise, you lose memory/thread efficiency advantages under heavy load.

Besides throughput, record:

- JVM thread count, event-loop CPU utilization.
- Netty connection pool active/idle/pending.
- Pending acquire timeout count.
- Buffer allocations and DataBufferLimit exceptions.
- Response cancellation and body release.
- Backpressure and subscribe/retry behavior of the reactive pipeline.

## 14. Standardizing Adapters to Measure the Same Unit of Work

A readable comparison uses a benchmark-layer interface:

```java
import java.util.concurrent.CompletionStage;

record AttemptResult(int httpStatus, int bodyBytes) {}

interface BenchmarkClient {
    CompletionStage<AttemptResult> executeOnce();
}
```

Implementations:

- **JDK async:** `sendAsync(...ofByteArray()).thenApply(...)`.
- **RestClient + Apache/JDK:** call blocking `exchange(...)` from a **bounded executor**, wrapped with `CompletableFuture.supplyAsync(...)`. Include executor wait time if SLO covers queueing.
- **WebClient:** `invokeOnce(...).toFuture()`, without calling `block()` on the event loop.

All three must:

1. Send the same logical HTTP request.
2. Read the entire identical response representation.
3. Return actual status codes (do not turn all 4xx/5xx into exceptions in the baseline).
4. Emit an error on genuine transport/decode failures.
5. Enforce cleanup/cancellation and a shared in-flight quota.
6. Perform no automatic retries during baseline runs.

### 14.1. Example Blocking RestClient Adapter via a Separate Executor

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

final class RestClientBenchmarkAdapter implements BenchmarkClient {

    private final RestClient client;
    private final ExecutorService blockingWorkers;

    RestClientBenchmarkAdapter(
            RestClient client, ExecutorService blockingWorkers) {
        this.client = client;
        this.blockingWorkers = blockingWorkers;
    }

    @Override
    public CompletableFuture<AttemptResult> executeOnce() {
        return CompletableFuture.supplyAsync(
                () -> client.get()
                        .uri("/api/v1/items?category=BOOK&limit=25")
                        .header("Accept", "application/json")
                        .header("Authorization",
                                "Bearer fixture-benchmark-token")
                        .exchange((request, response) -> {
                            try (var in = response.getBody()) {
                                byte[] bytes = in.readAllBytes();
                                return new AttemptResult(
                                        response.getStatusCode().value(),
                                        bytes.length);
                            }
                        }),
                blockingWorkers);
    }
}
```

`AttemptResult`/`BenchmarkClient` are defined above; the code requires `RestClient` imports. Size `blockingWorkers` adequately and bounded per scenario, e.g., 64 threads with a bounded queue. `Executors.newFixedThreadPool` has an unbounded queue, so when testing overload, use `ThreadPoolExecutor` with a bounded queue/rejection policy.

**Never benchmark one candidate with an 8-thread executor and another with 64 threads** and attribute the difference solely to transport. If the question is "how many resources does a synchronous vs reactive app consume?", compare at **the same target throughput/success SLO**, documenting thread overhead as part of the solution.

### 14.2. Test Adapters Before Applying Load

Before benchmarking, the fake server should return 200/429/503 and valid/invalid bodies to confirm:

- The adapter returns exact status, size, and error.
- It does not drop the body or read headers only.
- `executeOnce` triggers no extra attempts.
- No connection/stream leaks occur on exceptions.
- Request headers do not vary across candidates.
- `CompletionStage` terminates on cancellation/deadline as designed.
- Logical request counts and physical attempt counts make sense.

Never make product decisions using time-series output from an adapter that has not passed contract tests.

## 15. Load Driver Design: Closed-Loop vs Open-Loop Differ

### 15.1. Closed-Loop: Fixed Concurrency

In closed-loop, N virtual users/worker slots each issue the next request only after the current request finishes:

```text
worker 1: request -> response -> request -> response
worker 2: request -> response -> request -> response
...
worker N: request -> response -> request -> response
```

Pros: easy to create/control bounded concurrency, good for measuring pool saturation. Cons: when the service slows down, **the request emission rate slows down too**, making observed tail latency look "less bad" than under real load.

### 15.2. Open-Loop: Fixed Arrival Rate

In open-loop, the load generator strives to emit requests on a schedule independent of response times:

```text
t=0 ms    request #1
t=5 ms    request #2
t=10 ms   request #3
t=15 ms   request #4
... even while earlier requests are slow
```

Pros: reflects external traffic rates and exposes backlogs/tails at saturation. Cons: requires an accurate scheduler and bounded queues/rejection to avoid building infinite load inside the generator.

**Never switch between closed-loop and open-loop across two candidates without recording the traffic model.** Both models answer different questions.

### 15.3. Coordinated Omission: A Dangerous Benchmark Flaw

Suppose the server stalls for 500 ms. A closed-loop load driver stops sending new requests while waiting, then reports a handful of slow requests. In reality, user requests kept arriving during those 500 ms and queued up, meaning many requests should have experienced severe waiting. Failing to generate samples for those "skipped" arrivals is called **coordinated omission**.

How to reduce bias:

- Measure open-loop with scheduled arrivals and report queue delay.
- If using a histogram library like HdrHistogram, understand its coordinated-omission correction feature and its modeling assumptions.
- Record **scheduled start**, **actual admission**, **attempt start**, and **completion**; do not record duration starting only after the pool wait ends.
- When the load generator overloads, record missed/rejected arrivals instead of deleting them from the sample set.
- Never use "p99 of successful requests" as the sole metric while timed-out or rejected requests vanish from the dataset.

### 15.4. Concurrency Is Not Request Rate

```text
Achievable throughput ≈ concurrent in-flight operations / average latency
```

This is a Little's Law approximation when the system is relatively stable. For example, 64 in-flight at 80 ms average yields ideally around 800 operations/s, **excluding errors, queueing, and CPU bottlenecks**.

If the target needs 2,000 ops/s yet the pool has only 16 HTTP/1.1 connections and the server takes 50 ms per request, the simple ceiling is around 320 ops/s sequentially. At saturation, increasing load only increases queue wait and timeouts.

### 15.5. Do Not Ignore Admission Latency

If an operation waits 200 ms for a slot and the HTTP exchange takes 80 ms, reporting 80 ms latency is wrong because the user waited **280 ms**. Measure separately:

```text
request_arrival_to_completion_ms
gate_queue_ms
pool_acquire_ms
network_and_body_ms
decode_ms
retry_and_backoff_ms
```

Some transports do not expose every sub-metric, yet the benchmark must declare its scope and never call time-to-headers "full request latency."

## 16. Measuring and Reporting: Throughput, Latency, Errors, and Resources

### 16.1. Define Metrics Before Collecting

| Metric | Definition to Declare | Pitfall to Avoid |
|---|---|---|
| **Logical operation throughput** | Successfully completed operations / measurement seconds | Counting retry attempts as new operations |
| **Attempt throughput** | Outbound HTTP attempts / measurement seconds | Confusing with successful business throughput |
| **p50 latency** | Median elapsed time from defined start to end | Measuring to headers and calling it "full" |
| **p95/p99 latency** | 95th/99th percentile of **the same population** of requests | Dropping timeouts/rejections from the report |
| **Error ratio** | Failed logical ops / total accepted logical ops | Counting an expected HTTP 404 business outcome as a network error |
| **Deadline miss ratio** | Operations exceeding budget / total admitted | Using transport timeout alone instead of overall SLO |
| **Retry amplification** | Physical attempts / logical ops | Forgetting hidden transport auto-retries |
| **CPU cores used** | Process/container CPU utilization | Comparing a 4-core quota against an unlimited host |
| **Allocations/op** | Bytes allocated / operation at the measured layer | Letting one client decode JSON while the other reads raw bytes |
| **Heap/GC** | Live heap, GC frequency/pause, and allocation pressure | Comparing peak RSS alone without accounting for TLS/native memory |
| **Thread count** | Peak/live threads, blocking workers, event loops | Comparing async without matching target load |
| **Connection count** | Active/idle/new sockets and handshake rate | Confusing pending acquires with active connections |
| **Pool queue wait** | Duration waiting for connection/permit | Excluding queue wait from user latency |
| **Completed body bytes** | Received + consumed payload size | Stopping the timer when headers arrive |
| **Cancellation/timeout** | Count + phase + response status if any | Lumping all outcomes into HTTP 500 |
| **Fairness** | Throughput/latency per tenant/route if applicable | Letting one job type starve the entire pool |

For an HTTP 503 status, `status=503` is a real response. For a DNS failure or connect timeout before receiving an HTTP response, use `status=null` and `error_category=dns/connect_timeout`. If HTTP 200 arrived but body read/decoding failed, the operation still failed; do not mark success simply because status was 200.

### 16.2. p99 Requires Adequate Sample Size

p99 is **the value below which roughly 99% of samples fall** (per chosen convention), not "99% of the best requests" after filtering out errors. With 100 samples, p99 has very coarse resolution; tail analysis requires many samples and repetitions.

Best practices:

- Use a histogram with appropriate range/precision (e.g., HdrHistogram or a configured metrics histogram).
- Record both **success latency distribution** and **all admitted operation outcomes**; report timeouts/rejections separately.
- If timed-out requests stop measuring at the deadline, record them explicitly as censored/timeout samples rather than pretending true latency equaled the deadline.
- Report sample counts per run and repetition count.
- Never aggregate p99 by taking the simple arithmetic mean of each run's p99; inspect the full distribution or range across runs.
- Distinguish per-attempt p99 from per-logical-operation p99.
- Never take p99 after discarding 5% errors, as a candidate can appear faster "on successful requests" while failing far more often.

### 16.3. Timing Should Use nanoTime

```java
long started = System.nanoTime();

CompletionStage<AttemptResult> future =
        candidate.executeOnce();

future.whenComplete((value, error) -> {
    long elapsed = System.nanoTime() - started;

    // Push data into a bounded histogram/metrics sink.
    // Do not log every sample to console or an unbounded list.
    latencyRecorder.recordNanos(elapsed);

    if (error == null) {
        resultRecorder.acceptStatus(value.httpStatus());
    } else {
        resultRecorder.acceptErrorClass(
                classifyWithoutExceptionMessage(error));
    }
});
```

`candidate`, `latencyRecorder`, and `resultRecorder` are benchmark abstractions that must be thread-safe. In the baseline benchmark, if `executeOnce` blocks while creating the future, start the timer **before the call**, not after it returns. If the future completes early before the callback is scheduled, callback scheduling may slightly affect the sample; measure and document that overhead in stricter benchmarks if needed.

**Do not print/log every request** during high-throughput tests: console/file I/O can become the bottleneck and alter rankings. Aggregate into histograms/counters and export at run end. To measure actual instrumentation overhead, run a separate group with production logging/tracing and identical sampling policies.

### 16.4. Resources and GC

Two clients can achieve identical throughput and p99 while one uses:

- Hundreds more blocking worker threads.
- More native/direct buffers or direct-memory pressure.
- More heap allocations for strings/JSON representations.
- More TLS handshakes/s due to missed reuse.
- More CPU for codecs or retries.
- More sockets causing connection churn.

Therefore performance conclusions must consider **CPU/memory headroom**, not latency alone. In a JVM/container, observe heap vs RSS/native memory, GC pauses, allocation rate, and thread count. Nonblocking event loops can still create pressure on Netty `ByteBuf`/direct memory; never infer "low heap = low total memory."

### 16.5. Separating Client Benchmark from Server Limits

Suppose both client A and B reach about 1,000 ops/s, p99 starts climbing right at 1,000 ops/s, and server CPU stays at 100%. The server is likely the bottleneck; **there is no proof** that A/B's ceiling is 1,000 ops/s. Run a stronger server or simpler endpoint to isolate client overhead, then return to realistic service testing.

Conversely, if server CPU is low while client pending acquires/threads/GC spike, the client/driver/pool may be the bottleneck. Both client-side and server-side telemetry are required.

## 17. A Simple Closed-Loop Runner to Understand the Mechanics

The following is a **test harness** for Java 17. It creates a fixed number of workers, each issuing one operation and waiting for its result before issuing the next. This illustrates bounded concurrency and sample recording.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;

record AttemptResult(int httpStatus, int bodyBytes) {}

interface BenchmarkClient {
    CompletionStage<AttemptResult> executeOnce();
}

interface LatencyRecorder {
    // Thread-safe histogram with configured range and precision.
    void recordNanos(long elapsedNanos);
}

record RunResult(
        long operations,
        long httpSuccesses,
        long httpErrors,
        long exceptions,
        long deadlineMisses
) {}

public final class ClosedLoopDriver {

    public static RunResult run(
            BenchmarkClient candidate,
            LatencyRecorder latencyRecorder,
            int concurrency,
            Duration measurement,
            Duration waitLimit) throws Exception {

        if (concurrency < 1
                || measurement.isZero() || measurement.isNegative()
                || waitLimit.isZero() || waitLimit.isNegative()) {
            throw new IllegalArgumentException("Invalid workload");
        }

        ExecutorService drivers =
                Executors.newFixedThreadPool(concurrency);

        CountDownLatch ready = new CountDownLatch(concurrency);
        CountDownLatch start = new CountDownLatch(1);

        LongAdder operations = new LongAdder();
        LongAdder successes = new LongAdder();
        LongAdder httpErrors = new LongAdder();
        LongAdder exceptions = new LongAdder();
        LongAdder deadlineMisses = new LongAdder();

        try {
            List<Future<?>> workers = new ArrayList<>();

            for (int index = 0; index < concurrency; index++) {
                workers.add(drivers.submit(() -> {
                    ready.countDown();
                    start.await();

                    long endAt = System.nanoTime()
                            + measurement.toNanos();

                    while (System.nanoTime() < endAt
                            && !Thread.currentThread().isInterrupted()) {

                        long started = System.nanoTime();

                        CompletableFuture<AttemptResult> future =
                                candidate.executeOnce()
                                        .toCompletableFuture();

                        operations.increment();

                        try {
                            AttemptResult result = future.get(
                                    waitLimit.toNanos(),
                                    TimeUnit.NANOSECONDS);

                            if (result.httpStatus() >= 200
                                    && result.httpStatus() < 400) {
                                successes.increment();
                            } else {
                                httpErrors.increment();
                            }

                        } catch (TimeoutException e) {
                            deadlineMisses.increment();
                            // Cancel future; remote side effect may still run.
                            future.cancel(true);

                        } catch (ExecutionException e) {
                            exceptions.increment();

                        } finally {
                            latencyRecorder.recordNanos(
                                    System.nanoTime() - started);
                        }
                    }
                    return null;
                }));
            }

            if (!ready.await(10, TimeUnit.SECONDS)) {
                throw new TimeoutException("Load driver startup timeout");
            }
            start.countDown();

            for (Future<?> worker : workers) {
                worker.get();
            }

            return new RunResult(
                    operations.sum(),
                    successes.sum(),
                    httpErrors.sum(),
                    exceptions.sum(),
                    deadlineMisses.sum());
        } finally {
            start.countDown();
            drivers.shutdownNow();
        }
    }
}
```

**Intentional limitations of this harness:**

1. This is **closed-loop**, with one worker thread calling `future.get()` per slot. It does not measure WebClient's *fully nonblocking* capacity at concurrency exceeding thread count.
2. `future.cancel(true)` does not guarantee the server stops processing; verify actual cancellation/cleanup in each adapter. Production applications must avoid retrying side-effectful calls with unclear outcomes.
3. `candidate.executeOnce()` could throw synchronously before entering the `try`; a production harness must catch synchronous exceptions, count them accurately, and still record the sample.
4. Handle `InterruptedException` properly and restore the interrupt flag or exit cleanly on graceful shutdown; the example is simplified to highlight mechanics.
5. Create worker threads once per benchmark run, not per request.
6. `latencyRecorder` must be thread-safe/bounded and **never log individual samples**.
7. The measurement window stops **starting new requests** after the deadline, yet in-flight requests may complete afterwards; report drain time.
8. Do not automatically discard timeouts from samples. To report response p99 faithfully under an arrival process, use open-loop measurements and timed-out/rejected counts.
9. `waitLimit` is the load driver's timeout; it does not magically become an identical per-phase HTTP timeout across transports.
10. This lesson does not require running actual benchmarks or creating Java files; the code helps learners understand how measurements are structured.

### 17.1. Adapting the Runner for Formal Benchmarks

A rigorous benchmark suite requires:

- Wrapping `executeOnce()` in try/catch and recording synchronous errors.
- Handling interrupts/cancellation and bounded draining of outstanding requests.
- Dedicated warm-up before measurement without mixing samples.
- A scheduled-arrival driver for open-loop tests.
- Capturing latency at scheduled arrival, admission, pool acquire, headers, body completion, and logical completion.
- Classifying 2xx/3xx/4xx/5xx outcomes per endpoint contract; never treat 3xx as success when redirects are disabled.
- Observing actual physical attempts at the server.
- Ensuring the load driver is not CPU-bound; if driver CPU saturates, run the client driver/process separately from the server.
- Ensuring the coordinator does not share the candidate's event loop or blocking pool.
- Not generating new credentials/tokens or logging raw bodies per iteration.
- Assigning safe fixed run IDs and reporting full configurations.

### 17.2. Using JMH for the Right Purpose

JMH is useful for measuring Java microbenchmarks such as:

- Cost of building `HttpRequest`, encoding URIs and headers.
- Jackson serialization/deserialization of the same DTO.
- Cost of status classification, mapping exceptions, hashing.
- Allocation/CPU of an operator chain without network I/O.

However, JMH **cannot eliminate noise from the network, TLS, server queues, and remote scheduling**. Never run a JMH loop calling real HTTP and treat ns/op as accurate production network performance, especially when request I/O and async completion are improperly measured. Use controlled HTTP load testing for end-to-end tests, and JMH for CPU/allocation micro-costs once a bottleneck is localized.

## 18. Fault Injection to Verify Equivalent Timeouts and Retries

A benchmark can "look fair" on 200 OKs yet behave completely differently when the network fails. Create fault scenarios with a fake HTTP server/proxy:

| Scenario | Test Setup | What to Assert |
|---|---|---|
| Delay before headers | Server holds request 1.5 s then returns 200 | Timeout at right scope; do not record 200 if never received |
| Slow body/trickle | Send a few bytes every 500 ms | How read/inactivity timeout differs from total deadline |
| HTTP 503 | Server returns 503 quickly | Real 503 status; baseline performs no retry |
| HTTP 429 + Retry-After | Valid retry after delay | Identical policy and total deadline when retries enabled |
| Connection refused | Target port not listening | Connect error; status=null |
| DNS failure | Unresolvable host in controlled test env | Classify as DNS, no HTTP status |
| Invalid TLS cert | Untrusted test CA | Handshake must fail; do not disable trust |
| Valid TLS cert | Trusted test CA, matching hostname | TLS handshake succeeds |
| Hostname mismatch | Certificate SAN mismatch | Must fail validation |
| Server closes idle keep-alive | Warm connection closed before next request | Reconnect/recovery; no duplicate side effects |
| Connection reset before headers | Socket cut early | Transport error outcome, status=null |
| Reset after POST body | Side effect may have committed | UNKNOWN/reconcile, no blind retry |
| Reset during response body | Status 200 may have arrived | Full-body failure, connection released |
| Pool exhausted | All pool slots busy, send more requests | Acquire wait/timeout/rejection measured properly |
| Retry storm | Continuous 503s with maxAttempts=3 | Bounded attempts and jitter/backoff |
| Cross-host redirect | 302/307 to another host | Baseline does not follow; never forward auth |
| HTTP/2 stream limit | Server lowers max concurrent streams | Do not treat connection count as request cap |
| Invalid JSON after 200 | HTTP success, decode fails | Operation failure, never report success from headers alone |
| Large body | Response exceeds codec limit | Bounded memory or streaming, proper cleanup |
| Cancellation | Caller cancels mid-body | Permit/pool released, logged cancelled, remote may continue |
| Half-open/slow socket | Slow server never closes | Overall deadline cuts waiting, no infinite hang |

### 18.1. Baseline Timeout Test with Proper Units

Suppose the objective is "operation finishes within 2 seconds." Test:

1. Initialize the client with published timeout settings.
2. Server delays headers for 5 seconds.
3. Caller sets an overall 2-second deadline at the application layer.
4. Measure from when the operation is accepted by the driver.
5. Assert error/timeout occurs near budget within reasonable system tolerance.
6. Verify physical attempts equal exactly 1 when retries are disabled.
7. Verify cancellation/response cleanup does not leave the pool stuck.
8. Do not assume the upstream request was cancelled when the client expired.

Run similar checks for slow bodies, pool waits, and delayed connections. A client may hold a connection due to an unclosed response body; the benchmark reports "slow pool" when the real issue is a **resource leak**.

### 18.2. Testing Retries with Identical Semantics

Scenario:

```text
Attempt 1: GET -> 503
Retry delay: 150 ms (per policy with jitter)
Attempt 2: GET -> 200
Final operation: success
```

Assert:

- Max attempts never exceed configuration.
- Retries occur only for allowlisted statuses/errors.
- Request method/path/query/auth do not mutate improperly.
- Total deadline includes backoff.
- `Retry-After` is honored when policy/format are valid.
- Final error is recorded accurately if all attempts fail.
- Physical attempt count at the fake server matches measurements.
- Never retry a non-idempotent POST just to make success rates look nicer.

### 18.3. Verifying Connection Reuse

The fake server can record TCP connection IDs or new accept counts. In a warm benchmark:

- If the client opens a new connection per request, pool/keep-alive config may be wrong.
- If the server closes idle sockets and the client hits connection reset, classify retry/close behavior properly.
- With HTTP/2, one connection can serve many streams; identical socket count does not imply identical capacity.
- If connection TTL/idle policies differ across candidates and cannot be aligned, publish the difference instead of ignoring it.

## 19. Analyzing a **Simulated** Report, Not Real Measurements

Suppose the targets are:

```text
Target load:   1,000 logical operations/s
p99 SLO:       < 250 ms (end-to-end, body included)
Error SLO:     < 0.5% failed operations
CPU budget:    < 3 cores of a 4-core quota
Protocol:      HTTPS / HTTP/1.1
Concurrency:   fixed external gate 64
Retry:         disabled
```

A table of **hypothetical figures for practicing result interpretation**:

| Candidate | Successful ops/s | p50 | p95 | p99 | Error % | CPU cores | Verdict vs Hypothetical SLO |
|---|---:|---:|---:|---:|---:|---:|---|
| JDK direct async | 1,080 | 52 ms | 155 ms | 225 ms | 0.2% | 2.0 | Pass |
| RestClient + JDK | 1,030 | 56 ms | 160 ms | 240 ms | 0.2% | 2.2 | Pass, slim p99 headroom |
| RestClient + Apache 5 | 1,100 | 58 ms | 175 ms | 255 ms | 0.1% | 2.1 | Fails p99 |
| WebClient + Reactor Netty | 1,230 | 50 ms | 190 ms | 390 ms | 0.8% | 2.4 | Fails p99 and error |

**This table is completely fabricated by the author** and proves nothing about which client is faster. Its purpose is to demonstrate: highest throughput **is not enough** when p99 and error ratio fail the SLO. A candidate with a great p50 yet a 390 ms tail may be unsuitable for checkout despite high throughput.

### 19.1. The Table Alone Cannot Conclude Which Library Is Better

Before recommending a winner, ask:

- Did all candidates share the same HTTP protocol and TLS provider?
- Was `successful ops/s` measured at the same arrival rate, or was each candidate pushed to its own saturation?
- Were the driver and server CPU budgets saturated?
- Were timeouts/errors properly included in samples/outcomes?
- Did they have identical connection reuse and request/response bytes?
- Was `RestClient + Apache` inadvertently constrained by a tighter pool?
- Did p99 include admission/pool wait and body completion?
- Did identical in-flight slot counts across differing threads/event loops introduce bias?
- How many repetitions were run and what was the inter-run variability?
- Under a 10% load increase, which candidate degrades more gracefully?
- Was production observability/auth/TLS overhead included?

A responsible report preserves raw run configurations, charts/metrics, and described limitations, never merely stating "WebClient is fastest."

### 19.2. Representing Saturation with Curves

Instead of a single point, plot:

- X: offered load (ops/s) or external concurrency.
- Y1: **successful logical ops/s**.
- Y2: p95/p99 **operation latency**.
- Y3: error/deadline miss ratio.
- Y4: CPU, pool pending, and active connections.

Typical phases observed:

1. **Low load:** throughput scales nearly linearly, p99 stays flat.
2. **Near knee:** pool pending/CPU start climbing, p99 rises rapidly.
3. **Saturation:** throughput plateaus, queue wait and timeouts climb.
4. **Overload:** successful throughput may drop, error rate surges.

A sound conclusion typically selects the **maximum load before the knee that still satisfies the SLO**, not the peak req/s during overload.

## 20. Confounding Factors That Distort Results

### 20.1. JVM/JIT/GC Warm-Up

- Class loading and JIT compilation produce cold latency spikes.
- Allocation/GC from JSON decoders and data buffers impact p99.
- Warm-up must suffice to stabilize JIT, connection reuse, and lazy initialization.
- You can run a separate cold-start scenario, yet **never omit it from the report** if production frequently scales-to-zero or cold-starts.

### 20.2. Logging, Tracing, and Profilers

- Wiretaps, DEBUG logging of full requests/responses, and stack traces on every error can distort throughput.
- Differing trace sampling rates create CPU/network/storage discrepancies.
- Low-rate sampling profiling typically adds less overhead than instrumenting every method, yet profiling setup must still be documented.
- Compare both `observability off` (to isolate transport) and `observability production-like` (for architectural decisions).

Never disable TLS or auth validation to "reduce noise" in a production-like scenario. Reducing telemetry does not mean reducing security.

### 20.3. DNS, OS, and Network

- DNS cache TTL and negative caching can alter cold starts.
- Port exhaustion/TIME_WAIT from creating too many connections causes client failures.
- TCP backlog, ephemeral ports, kernel TCP buffers, and proxy limits create bottlenecks.
- CPU frequency scaling, thermal throttling, and container CPU quotas introduce variance.
- Bandwidth and network latency can mask client differences on large payloads.
- Differing server keep-alive settings or max concurrent streams across runs introduce bias.

Inspect OS/client/server telemetry to separate these effects.

### 20.4. Body Parsing and Byte Limits

- Reading a String involves charset conversion differing from reading byte[].
- Jackson record mapping with validation differs from discarding the body.
- `WebClient.bodyToMono(byte[].class)` aggregates payload into memory; `RestClient.exchange` with `readAllBytes` behaves similarly for small payloads, yet allocators differ.
- 20 MiB responses should use a dedicated streaming test with byte limits and identical checksums.
- Automatic transport compression must be controlled and reported.

A 1 KiB JSON test does not accurately predict 1 GiB file download throughput.

### 20.5. Retries and Side Effects Creating "Artificially Pretty" Metrics

When retries are enabled, a candidate can achieve a higher final success rate while:

- Physical attempts double, adding upstream load.
- Operation latency p99 increases due to backoff.
- Retrying non-idempotent POSTs risks creating duplicates.
- 429/503 under overload can trigger a retry storm.

Report **success rate, attempt count, amplified load, and deadline misses together**. Do not "optimize" by hiding failed attempts from statistics.

## 21. Security and Operational Principles During Benchmarking

A test must never harm real data or production systems:

1. Use a **local fake/sandbox server**; never fire load accidentally at Partner production.
2. Use mock tokens or least-privilege sandbox tokens; never hardcode live credentials.
3. Verify the TLS chain and hostname; **never disable certificate verification** for speed.
4. Never include real PII/payment data in request fixtures or logs.
5. Control redirects, target hosts, DNS, and proxies; do not turn benchmarks into SSRF scanners.
6. Bound offered load, concurrency, memory, attempt counts, and run duration.
7. When using POST, ensure sandbox idempotency, side-effect cleanup, and data retention rules.
8. Never record full URIs/queries/bodies/tokens in metric labels, tracing spans, or artifact logs.
9. Avoid opening millions of connections/timers that exhaust ephemeral ports on shared machines.
10. Use a test-target allowlist and confirm the real server behind the URL before driving load.

**High performance can never justify dropping security.** A client gaining a few percent throughput by skipping TLS verification or running unbounded retries defeats the design goal.

## 22. Fair Comparison Verification Matrix Before Publishing

| Aspect | How to Verify Fairness |
|---|---|
| Same HTTP request | Fake server asserts method/path/query/headers/body |
| Same response | Serve identical body bytes/status and verify full consumption |
| Same HTTP version | Server logs negotiated HTTP/1.1 or h2 |
| Same TLS peer | Truststore, hostname, certificate, and cipher/version verified |
| Cold vs warm | Separate runs and record TLS handshakes/new sockets |
| Keep-alive | Count reused connections and idle closes |
| Pool bound | Report max total/per-route or note JDK lacks equivalent knob |
| External gate | Identical max in-flight and admission timing |
| Pool acquire | Apache/Netty timed pending; document JDK external gate separately |
| Connect timeout | Local fault test, actual duration until error |
| Slow headers | Identical deadline objective, not merely matching setter numbers |
| Slow/trickle body | Total body/deadline behavior and cleanup |
| HTTP 503 baseline | Exactly 1 physical attempt, no auto-retry |
| HTTP 429 with Retry-After | Identical retry policy/budget/attempt count |
| POST outcome unclear | No auto-retry without idempotency/reconciliation |
| Redirect | Disabled in baseline, no cross-host auth forwarding |
| Response 200, invalid JSON | Application-layer decode failure |
| Stream cancelled after 200 | Do not record false success, release connection |
| Response 10 MiB | Identical streaming/aggregate scope and memory limits |
| Queue/pool overload | Bounded pending wait, rejection metrics |
| Closed loop | Identical N slots, accurate queue/latency measurement |
| Open loop | Identical offered rate/scheduled arrivals |
| Coordinated omission | Never drop missed arrivals/timed-out operations from report |
| CPU budget | Identical container/quota/host affinity and GC flags |
| Warm-up | Identical duration and JIT/pool stabilization |
| Logging | Uniformly off or uniformly production-like |
| Sampling | Accurate p50/p95/p99 counts/intervals |
| No body leak | Test secret redaction in logs/metrics |
| Resource shutdown | Leave no stray threads/pools between runs |
| Driver saturation | Sufficient driver capacity so it never bottlenecks |
| CI reproducibility | Record versions/configs/runs and error margins |

## 23. Practical Lab: Selecting an HTTP Client for Order Service

**Context:** Order Service integrates with the Inventory API over HTTPS. The team is choosing among JDK HttpClient, RestClient with Apache 5, RestClient with JDK, and WebClient with Reactor Netty. Operation SLO: p99 no greater than 250 ms at 1,000 successful operations/s, error rate under 0.5%, and CPU cost fitting within a 4-core container.

The Inventory API supports GET for stock reads, POST for inventory reservations with idempotency keys, and HTTP/1.1/HTTP/2. It occasionally returns 429/503 or slows response bodies.

### Lab Requirements

1. Define **one standard request contract** for GET and POST: method, path, query, headers, body schema, response bytes.
2. Build a fake HTTPS server with a test CA certificate and server-side logging for HTTP version, connections, status, and request count.
3. Implement four adapters with shared lifetimes and identical `AttemptResult` output (status, consumed body bytes, outcome).
4. Bound all to 64 logical in-flight operations; document explicitly that JDK has no max-total pool knob equivalent to Apache/Reactor.
5. Set `connect timeout=500ms`, response/read near `1.2s`, pool wait ≤ `250ms` where supported by transport, and **outer deadline=2s**. Use fault tests to verify actual semantics.
6. Run an HTTPS HTTP/1.1 baseline with retries and redirects disabled; assert physical attempts equal logical operations.
7. Warm up 60s; measure 180s; repeat at least 5 interleaved runs per candidate, recording JDK/OS/GC/heap/quota.
8. Run closed-loop at concurrency 1, 16, 64, 128 and open-loop at arrival rates around the target.
9. Record p50/p95/p99 through **full-body completion**, successful ops/s, errors/deadline misses, CPU, GC, threads, active connections, and pending wait.
10. Compare cold TLS/handshakes vs warm keep-alive; confirm hostname verification remains enabled.
11. Run HTTP/2 as a separate scenario; never treat 64 connections as a proxy for 64 streams.
12. Add a `GET 503→200` retry policy with max 3 attempts, jitter, Retry-After, and overall deadline; report retry amplification.
13. For POST, enable retries only when the fake Partner supports idempotency keys and status lookup; test that a reset after side effect causes no duplicates.
14. Fault-test slow headers, slow body, DNS/TLS errors, server idle close, pool acquire saturation, and cancellation.
15. Verify WebClient never blocks the event loop, RestClient uses a bounded executor, and JDK reuses HttpClient.
16. Avoid logging every request during measurement; if comparing observability overhead, apply identical sampling/redaction.
17. Plot throughput-vs-load, p99-vs-load, and error-vs-load; pick the client meeting the SLO with **headroom**, not merely the peak throughput point.
18. Write a report covering limitations: differing protocol/TLS providers, imperfect pool equivalence, inter-run variance, and operational cost/team familiarity.

**Acceptance criteria:** Every candidate sends the same request and consumes the same response, timeouts/retries/deadlines are verified with faults, results include percentiles and resource metrics, HTTP/1.1 is never mixed with HTTP/2 or cold with warm, and the decision rests on the workload's SLO rather than a single-number benchmark.

## 24. Common Mistakes

- **"Both set a 1-second timeout so timeouts are identical."** Connect, socket/read, pending acquire, and request deadlines have different semantics.
- **"Both have pool size 64 so JDK and Apache have 64 active connections."** JDK exposes no equivalent knob, and HTTP/2 multiplexing invalidates the comparison further.
- **"WebClient is faster than RestClient because it is nonblocking."** Nonblocking saves worker threads at high load; it does not magically reduce network RTT.
- **"RestClient is an independent transport."** RestClient is a facade; you must specify the JDK/Apache request factory.
- **"Comparing HTTP/2 and HTTP/1.1 in the same table is fine."** Protocol changes multiplexing and the connection model.
- **"Turning off TLS makes a fairer benchmark."** Useful only in an isolated baseline; production-like tests must keep TLS verification.
- **"Self-signed certificate means disable hostname verification."** Wrong; use a test CA/certificate matching the host.
- **"Pool 64 and pendingAcquire 512 means 576 connections."** Pending is a wait queue, not sockets.
- **"Creating a new HttpClient per request makes runs independent."** It measures cold handshakes/object construction instead of steady-state reuse.
- **"Measuring up to headers is enough for streaming responses."** Body/download can take seconds or fail mid-stream.
- **"Status 200 means the operation succeeded."** Decoding, checksums, body consumption, and domain validation can still fail.
- **"Identical p50 means equivalent performance."** Tail p95/p99 and deadline misses matter critically.
- **"Measure latency only for successful requests."** Masks timeouts, errors, and overload.
- **"Measuring p99 from a few dozen samples is reliable."** Tail statistical error is huge; large sample counts and repetitions are needed.
- **"Peak throughput during overload is the number to pick."** Choose the knee before p99/errors breach the SLO.
- **"Good closed-loop p99 means production open-loop will be good too."** Coordinated omission can hide backlogs.
- **"1,000 req/s means 1,000 successful transactions/s."** Attempts may include retries and failures.
- **"Retries improve success rate so turn on three attempts everywhere."** Amplifies load, raises latency, and risks duplicate side effects.
- **"If the client times out, the Partner definitely didn't process the POST."** Side effects may already have committed; idempotency/reconciliation is required.
- **"Leave logger/wiretap on during every measurement."** Logging can become the bottleneck; isolate it into a separate comparison group.
- **"JMH calling HTTP is a reliable network benchmark."** JMH is primarily for micro-costs; I/O requires a dedicated workload/load driver.
- **"A semaphore of 64 guarantees 64 TCP connections."** A semaphore caps logical operations, not socket counts.
- **"Using the same test server is sufficient."** Requests, protocol, TLS, decoder, load schedule, and status policy must also match.
- **"Server CPU is 100% and client cannot pass 2,000 ops/s, so the client is slow."** The server may be the bottleneck.
- **"Run once and pick the winner."** Noise/JIT/GC/thermals/CPU throttling skew single runs; repetitions are essential.
- **"Nonblocking consumes no memory."** Direct buffers, event loops, queues, and decoders still consume resources.
- **"No need to clean up pools after each candidate."** Lingering threads/connections contaminate subsequent runs.

## 25. Summary and Self-Check Questions

**Key takeaway:** Comparing HTTP client performance must begin with **identical work and identical business boundaries**, not library names. Distinguish facade from transport, HTTP/1.1 from HTTP/2, per-phase timeouts from overall deadlines, external concurrency gates from real connection pools, cold TLS from warm reuse, retry attempts from logical operations, and header arrival from full-body completion.

A trustworthy conclusion requires request contract tests, fault injection for timeouts/retries, an explicit load schedule, warm-up, multiple repetitions, p50/p95/p99, error/deadline-miss rates, successful throughput, CPU/GC/memory, pool telemetry, and documented non-equivalence caveats across implementations. **Select the client that meets the real workload's SLO with stability, security, and operability**, not merely the one with the fastest microbenchmark.

### Self-Check Questions

1. Why must `RestClient` with Apache 5 and `RestClient` with JDK be treated as two distinct configurations?
2. Why does WebClient being nonblocking not guarantee faster network round-trips?
3. Does passing `Duration.ofSeconds(1)` to two setters prove "same timeout"? What must be tested?
4. Why cannot JDK HttpClient be assumed to have at most 64 active connections just by placing a semaphore in front of it?
5. How does HTTP/2 multiplexing change comparisons based on "connection count"?
6. Why must cold TLS and warm keep-alive be separated? May hostname verification be disabled to reduce noise?
7. When Apache has a connection request timeout while JDK lacks an equivalent public knob, how should the report state this?
8. Why can timing `sendAsync` only up to header arrival be wrong when downloading files?
9. Why measure both physical HTTP attempts and logical operations when retries are enabled?
10. How does HTTP 503 differ from a connect timeout in the `http_status` field?
11. What is coordinated omission, and how does it make closed-loop p99 overly optimistic?
12. Is a candidate with higher throughput but p99 and error ratio exceeding the SLO actually better?
13. When server CPU reaches 100%, can you conclude the client is the bottleneck?
14. Why should you avoid creating `new HttpClient` per request in a steady-state benchmark?
15. When should you use JMH, and when should you use an HTTP load test with a separate server?
16. If WebClient and RestClient use different JSON codecs, which layer must be controlled for a fair comparison?
17. On a POST reset after the server already created a shipment, may you retry automatically?
18. What environment details must be recorded so others can reproduce a benchmark?
19. Why is p99 computed solely over successful requests insufficient when timeouts/rejections are high?
20. How do you isolate the effects of connection pooling, TLS, serialization, retries, and scheduling when performance changes?
