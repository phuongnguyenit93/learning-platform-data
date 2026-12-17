# Designing Load Tests by Request Count, Concurrency, and Data Size

An HTTP client may process 100 small JSON requests very quickly in a development environment, yet when 500 concurrent requests download 1 MiB responses, the connection pool exhausts, GC increases, and p99 exceeds the timeout. Conversely, a benchmark sending 100,000 **sequential** requests might fail to detect pool acquisition or queueing issues, even though the total request count is very large. Therefore, evaluating HTTP client performance cannot merely ask "how many requests can be sent?"—it must simultaneously answer: **how many requests**, **at what arrival rate and concurrency**, **how much data each request carries**, and **what constitutes a contract-valid successful outcome**.

This lesson belongs to the **Performance** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, which focuses on building reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pooling, observability, and abnormal network testing. The core focus of this lesson is **controlled load design**, practicing with JDK `HttpClient`, Spring `RestClient`, and `WebClient`; and distinguishing limits at the client, load generator, network, proxy, and dependent services.

> **Principle:** Every benchmark result is meaningful only when accompanied by a **workload contract**: request count, arrival rate/concurrency, request–response size and data distribution, latency measurement methodology, timeouts/retries, connection conditions, environment, and valid result ratio. Never label a single configuration as "the maximum performance of an HTTP client."

All `*.example` endpoints, RPS, byte sizes, SLO thresholds, and test results in this lesson are **illustrative figures**, not actual measurement reports. Never use an example benchmark to promise production capacity without running tests on approved infrastructure and providers.

## 1. Measurement Goals and System Boundaries

Before choosing a tool, you must define **the target under evaluation**. There are at least four layers:

| Scope | Path Measured | Suitable When You Need to Know |
| --- | --- | --- |
| Serialization microbenchmark | Object ↔ JSON in-process | DTO/Jackson cost, allocations/GC |
| HTTP client adapter | Client code → connection pool → HTTP response/body → parse | Timeouts, connection reuse, full-body latency, error mapping |
| Integration layer | Service method → auth/cache/retry/adapter → domain result | Goodput, retry amplification, failover, business SLA |
| End-to-end | Load generator → our API → DB/HTTP dependencies → caller | User-visible SLO, queueing, and total impact |

For example, a request to "evaluate whether `Spring WebClient` is faster than `RestClient`" requires benchmarking **the same URL, same request shape, same timeout/TLS/pool, and same decoding conditions**, rather than running one client over localhost HTTP/1.1 and the other over an HTTPS/HTTP/2 proxy. Any difference outside the library will make the comparison unfair.

### Acceptance Questions to Write Up Front

- At `200 req/s` with response p50 10 KiB, p95 256 KiB, and p99 1 MiB, must **the p95 of logical GETs stay under 500 ms**?
- With `100 concurrent operations`, does the client keep `connection acquire timeout <0.1%` and `completed responses >99.9%`?
- When responses grow to 4 MiB, are streams/buffers released and peak heap/direct memory kept within quota?
- When downstream returns 2% HTTP 503, do retries push total outbound traffic past the configured limit?
- When downstream slows down 10x, does the client fail fast/cancel according to the deadline without causing unbounded queues?

An SLO is **not** just a throughput number. If 1,000 RPS is achieved by skipping JSON validation or excluding timed-out requests from the report, that throughput is **not goodput**.

## 2. Three Axes of Load Design: Request Count, Concurrency, and Data Size

Model the workload using the parameter tuple:

\[
\mathcal{W}=(N,\ \lambda(t)\ \text{or}\ C(t),\ S_{\mathrm{req}},\ S_{\mathrm{resp}},\ D,\ P,\ T)
\]

Where:
- `N`: **total planned logical requests/operations** to execute, distinct from HTTP attempts when retries exist;
- `λ(t)`: **request arrival rate** (requests per second, RPS) over time, in an open-loop model;
- `C(t)`: **number of active concurrent requests/operations**, in a closed-loop model or in-flight cap;
- `S_req`, `S_resp`: request/response sizes (byte distributions), including compression and decoding variants;
- `D`: duration, comprising ramp-up, warm-up, steady-state, and ramp-down;
- `P`: operation type distribution (GET/POST, auth, cache, errors, endpoints, valid tenants/accounts);
- `T`: timeouts, retries, connections, TLS/HTTP version, and operational policies.

Simply stating "10,000 requests" omits **rate**, **concurrency**, and **data size**. 10,000 requests in 1 hour versus 10 seconds creates a load difference of roughly 360x.

### Defining Quantities to Separate

| Quantity | Unit | Correct Interpretation |
| --- | --- | --- |
| Total logical calls | count | Number of business requests; one call may make multiple HTTP attempts |
| Total HTTP attempts | count | Number of requests sent by the adapter; often increased by retries |
| Arrival rate `λ` | req/s | Rate at which new workload is issued by the generator |
| Offered load | req/s | Scheduled load; **not** synonymous with requests actually started |
| Achieved throughput | completed req/s | Requests completed within the measurement window |
| **Goodput** | valid completed operations/s | Only results satisfying the contract, on time, and with valid data |
| Concurrency / in-flight | count | Number of operations/attempts active at a given instant |
| Parallel network connections | connections | Number of TCP/TLS connections; may differ from concurrency |
| Request bytes on wire | bytes | Headers/body/coding at the measurable layer; network L2 adds overhead |
| Response bytes decoded | bytes | Actual data processed by the decoder/materializer |
| Latency | ms/s | From declared start boundary to end boundary |
| Error/timeout rate | % | Numerator and denominator must be at the same attempt or operation layer |

Do not call the number of worker threads concurrency if threads can sleep, be scheduled out, or wait on a semaphore; do not call the number of connection pool slots the number of HTTP requests if HTTP/2 multiplexes multiple streams over one TCP connection.

### Three-Axis Matrix to Cover All Angles

| Variant | N | Load/Concurrency | Response Size | Goal |
| --- | ---: | --- | --- | --- |
| Sanity | 100 | 1 in-flight | 1 KiB | Verify schema, metrics, exact request counts |
| Baseline | 10,000 | 20 in-flight | 10 KiB | Pool reuse, p50/p95 |
| Arrival target | 60,000 | 200 req/s for 5 min | 10 KiB | SLO at expected load |
| Pool stress | 30,000 | 200 in-flight | 10 KiB | Acquire wait, max connections, pending |
| Large response | 5,000 | 50 in-flight | 1 MiB | Memory/stream/body completion |
| Burst | 20,000 | 100 → 800 req/s | 64 KiB | Backpressure, queue, and overload |
| Soak | Unfixed | 100 req/s for 2 hours | Mixed 1 KiB–1 MiB | Leaks, GC, pool health, DNS changes |

Total requests `N` in a rate-based test must be calculated according to actual duration + ramp/cancellations; `200 req/s × 300 s = 60,000` is the **planned scheduled iterations** in steady-state, not a guarantee of 60,000 successful completions. Always report **planned/started/completed/dropped** separately.

## 3. Little's Law: Relating RPS, Concurrency, and Latency

In a stable system with a nearly stationary workload:

\[
L=\lambda W
\]

Here `L` is the **average number of operations in the system** (in-flight), `λ` is the **average arrival/completion throughput** in steady state, and `W` is the **average time an operation spends in the system**, including wait times **within the defined boundary**.

Example:
- 250 successful GET/s steady;
- mean latency 0.4 seconds measured from queue entry to completion;
- average logical calls in progress is approximately `250 × 0.4 = 100`.

If latency rises to 1.2 seconds while aiming to maintain 250 req/s, the average in-flight count may need to be around **300**. If the client sets a concurrency cap of 100, it **cannot sustain an arrival rate of 250 req/s** under these conditions; requests will be queued, dropped, or backpressured.

### Concrete Calculations

| λ (req/s) | W mean (s) | L ≈ λW | Meaning |
| ---: | ---: | ---: | --- |
| 50 | 0.1 | 5 | Roughly 5 concurrent operations on average |
| 200 | 0.2 | 40 | Baseline step |
| 250 | 0.4 | 100 | Needs roughly 100 in-flight on average |
| 250 | 1.2 | 300 | Rising tail/queue may overload the system |
| 100 | 3 | 300 | A slow upstream holds resources for a long time |

**Caution:**

1. `L=λW` applies to **mean values**, not a formula multiplying p99 × RPS to compute exact max concurrency. You may use p99 to conservatively assess buffer/headroom, but do not call that Little's Law.
2. The formula assumes the system is stable during the observation window; during sudden load spikes, the backlog has not converged, so reading `λW` mechanically leads to errors.
3. Measurement boundaries must be consistent: if `W` includes the local queue while `L` only counts in-flight sockets, the equation will not balance.
4. When retries exist, HTTP attempt throughput may exceed logical throughput; calculate the two models separately.
5. A closed-loop generator capping `C` can **automatically drop RPS when responses slow down**, making charts look healthy even when the system has degraded—an issue analyzed in section 4.

### Queueing When Reaching Limits

```mermaid
flowchart LR
    G["Load generator: arrivals 250/s"] --> Q["Pending queue / admission"]
    Q --> L{"Concurrency slots: 100"}
    L -->|Slot available| H["HTTP client / pool"]
    L -->|No slots| W["Wait / reject / dropped"]
    H --> P["Provider API"]
    P --> R["Response body + JSON decode"]
    R --> L
```

When service time increases while the rate stays constant, the queue will swell without bounded waiting and admission control. Increasing `maxConnections` does not necessarily solve the problem if the upstream server can only handle 150 req/s; it may push more load and worsen latency.

## 4. Open-Loop, Closed-Loop, and Coordinated Omission

The two common load generation approaches answer **different** questions.

### Closed-Loop: N Workers Repeat Upon Previous Request Completion

```text
Worker 1: GET → wait response → GET → wait response → ...
Worker 2: GET → wait response → GET → wait response → ...
...
Worker C: GET → wait response → GET → wait response → ...
```

Commonly used to measure **how many concurrent operations a client can hold** with fixed concurrency, suitable for pool-saturation, streaming, and stress tests. However, if the provider slows down 10x, each worker naturally issues fewer new requests; **offered rate drops with latency**. Thus closed-loop does not accurately simulate an independent-rate user arrival stream during an outage.

### Open-Loop: Schedule Requests by Arrival Rate

```text
t=0.000: request #1 due
t=0.005: request #2 due
t=0.010: request #3 due
...
Target: 200 req/s even if earlier responses are slow
```

Open-loop is suitable for evaluating the system at a **fixed exogenous traffic rate**, and can expose backlogs/drops when the provider slows down. However, the generator must have sufficient capacity, bound its queue/in-flight count, and record which requests **were not issued on schedule**. If the tool runs out of free workers, you may end up measuring results under much lower load than intended.

### Coordinated Omission

A benchmark that only measures the latency of requests **actually sent** and waits for a response before sending the next may ignore the period during which the system was stalled. During a 5-second unresponsive server pause, requests that should have arrived on schedule **are not recorded**. The resulting latency percentiles look overly optimistic compared to an arrival-driven workload experience.

**Ways to reduce bias:**

- Use an arrival-rate workload to simulate real demand, with a clock/schedule independent of completion.
- Record `scheduled_at`, `actual_start_at`, and `completed_at` to separate **schedule delay** from network/client service time.
- Report `dropped_iterations` / missed schedules and delays from planned arrival; do not silently drop unissued requests.
- If the benchmark tool has coordinated omission correction, understand how it synthesizes observations and state clearly when used.
- Do not directly compare p99 from closed-loop and open-loop as if they share the same measurement definition.

### Closed-Loop Remains Useful

If the question is "with at most 50 concurrent requests, how much heap and processing time does WebClient consume," closed-loop is the appropriate model. If the question is "can the system sustain **200 arrivals/s** when downstream latency rises from 200 ms to 2 s," you need open-loop or a load driver that accurately measures scheduled arrivals/bounded queues.

## 5. Measurement Lifecycle of a Request: Socket, Headers, Body, and Domain Validation

A "request duration" measurement must specify **where the clock starts and stops**.

```mermaid
flowchart LR
    A["Scheduled arrival"] --> B["Actual start / acquire slot"]
    B --> C["DNS + TCP + TLS if new connection"]
    C --> D["Write request body"]
    D --> E["Response headers / first byte"]
    E --> F["Read response body"]
    F --> G["Decode + validate"]
    G --> H["Completed logical result"]
```

| Measurement Point | Start–End | When Meaningful |
| --- | --- | --- |
| Scheduling delay | planned arrival → actual start | Evaluating generator/backpressure |
| Connection acquisition | wait for slot → slot granted | Pool saturation |
| Connect + TLS | start socket creation → usable connection | Cold start/handshake |
| Response headers latency | attempt start → status/headers | Server/edge time-to-headers |
| **Full-body latency** | attempt start → body fully read and closed | Download/streaming correctness |
| Parse/validation latency | body bytes ready → domain result | JSON mapping/CPU/memory |
| Logical operation latency | business start → validated success/failure/deadline | Retry/backoff/fallback/UX |
| Sojourn time | scheduled arrival → end | Includes scheduling/queue delay |

**Classic pitfall:** With JDK `BodyHandlers.ofInputStream()`, `HttpClient.send()` can return as soon as response headers are ready, before the application reads the body. Stopping the clock at `send()` underestimates full-body latency. With `WebClient`, a pipeline that only reads the status and discards the body is not equivalent to `bodyToMono(MyDto.class)` decoding JSON and running business checks.

### Cold vs Warm Connections

- **Cold client:** freshly created HTTP client; DNS/cache/trust/session and pool are empty. Connect/TLS cost may dominate.
- **Warm client:** connection reuse, HTTP keep-alive, populated caches, and warmed JIT.
- **Reconnection:** server/idle timeout closes the socket, DNS changes address, or TLS session expires; measure realistic ratios between cold and warm.
- **HTTP/2:** multiple concurrent streams can share one connection; max concurrency does not equal max TCP sockets, and the server has its own max concurrent streams limit.

Only compare HttpClient A "warm keepalive" against B "cold new client per request" if **that is an intentional design difference**. For most integrations, the client/pool should be reused; benchmarks creating a new client per request primarily measure an anti-pattern.

### HTTP Response vs Domain Result

Do not treat `status==200` as business completion if:
- The response JSON is malformed or missing required fields.
- The body is truncated, or checksum/Content-Length is invalid.
- The provider returns `202 Accepted`, meaning pending.
- Data belongs to the wrong tenant/account.
- Cursor pagination still has unfetched pages.
- A timeout occurs after the provider already executed a POST side effect, leaving the remote outcome unknown.

Measure **transport completion**, **contract-valid completion**, and **business completion** together according to policy; do not "prettify" a benchmark by counting every 2xx as goodput.

## 6. Data Size: Bytes, JSON Shape, Compression, and Streaming

Saying "1 MB response" is not precise enough. A response might be:
- 1 MiB **decoded** JSON;
- 1 MiB compressed **on wire** that decompresses to 6 MiB;
- 1 MiB body plus headers, TLS framing, and TCP/IP overhead;
- 1 MiB of many numbers/short strings causing the parser to allocate many objects;
- 1 MiB as a single string, simpler to decode;
- 1 MiB CSV stream requiring line-by-line processing rather than materializing everything as a DTO list.

In measurements, record **bytes at each boundary**. Choose explicit units: 1 MiB = 1,048,576 bytes; decimal 1 MB = 1,000,000 bytes. Avoid writing generic "MB" when evaluating memory/codec limits.

### Byte/s Load Scales with RPS

A simple approximation when sizes are roughly constant:

\[
B_{\text{decoded/s}} \approx \lambda_{\text{completed}} \times S_{\text{decoded}}
\]

| Average Decoded Response | Equivalent at 250 completed req/s | Primary Impact |
| --- | ---: | --- |
| 1 KiB | ≈ 0.244 MiB/s | Header/connection overhead dominates |
| 10 KiB | ≈ 2.44 MiB/s | JSON parsing, objects |
| 100 KiB | ≈ 24.4 MiB/s | CPU/allocations become significant |
| 1 MiB | **250 MiB/s** | Memory bandwidth, buffering, GC, network |
| 4 MiB | **1,000 MiB/s** | Streaming and backpressure are mandatory |

This figure considers only **decoded response payload**; it excludes requests, HTTP headers, TCP/TLS overhead, copies, object graphs, and retries. If average responses are 1 MiB and the target RPS is 250, network capacity, parsing CPU, and memory on both client and server may become limits before seeing high TCP connection counts.

For example, 50 MiB/s bytes on the wire with a 1:4 gzip ratio can decompress into roughly 200 MiB/s of application data, but decompression CPU must be accounted for. Do not compute network bandwidth from `Content-Length` alone if responses use streaming/chunked transfer or transparent decompression.

### Size Distribution Often Matters More Than the Mean

A realistic workload might look like:

```text
GET /profile     60% requests, response 2 KiB
GET /orders      30% requests, response 64 KiB
GET /history      9% requests, response 1 MiB
GET /export       1% requests, response 16 MiB
```

Although 1% exports is tiny in **request count**, they can account for the majority of bytes, pool occupancy, decode CPU, or heap pressure. If a benchmark only sends uniform 10 KiB responses, the results are not representative.

**Size must be a dimension in the test matrix**, for instance:
- `small`: 1–4 KiB, mostly headers/connection overhead;
- `medium`: 32–128 KiB, JSON mapping and metadata;
- `large`: 1–4 MiB, buffers and streaming;
- `tail`: 8–32 MiB, testing size caps, cancellation, and backpressure.

These tiers are illustrative. Choose from aggregated logs/metrics **without storing PII**, sampling payloads matching real schemas and data distributions.

### JSON Shape and Content Coding

Two 128 KiB bodies with identical byte size can have different costs:

```json
{
  "items": [
    {"id": "A-1", "priceMinor": 12500, "state": "READY"},
    {"id": "A-2", "priceMinor": 14500, "state": "READY"}
  ],
  "nextCursor": null
}
```

versus JSON containing 50,000 nested keys, numeric strings, long Unicode strings, and timestamps to parse can produce very different object/validation counts. Measure:
- count of objects, fields/levels, lists, and strings;
- UTF-8 charset (Vietnamese characters can take multiple bytes);
- string length and entropy affecting compression;
- JSON/Jackson coercion/validation and model constructors;
- gzip/brotli content coding if provided by the upstream;
- announced content length **and actual decoded body bytes**.

Do not use sensitive real data for benchmarking. Synthetic payloads must sufficiently resemble **size, schema, compressibility, and distribution** without containing customer information.

### Materialize vs Stream

| Body Reading Approach | Advantages | Measurement Risks |
| --- | --- | --- |
| JDK `BodyHandlers.ofByteArray()` | Simple for small responses | Holds entire body in heap; can OOM when large |
| JDK `BodyHandlers.ofInputStream()` | Processes chunks, can cap bytes | Must close stream and measure until read finishes |
| RestClient `body(byte[].class)` | Convenient converters/DTOs | Unsuitable for uncapped large payloads |
| RestClient `exchange(...)` + bounded InputStream | Bounded and streaming parse | Must check status, body lifecycle, parser |
| WebClient `bodyToMono(MyDto.class)` | Reactive DTO decoding | Codecs have memory buffering limits; object graph still uses RAM |
| WebClient `bodyToFlux(DataBuffer.class)` | Backpressure/streaming chunk processing | Must release pooled DataBuffers properly |
| `DataBufferUtils.join(...)` | Easy aggregation when bounded | Materializes/copies; must enforce limit before joining |
| Streaming CSV/NDJSON | Estimated O(chunk) memory | Parser, chunk boundaries, and cancellation must be right |

A load test that "succeeds" because it only downloads headers without reading the body is wrong if the production client **must** parse 4 MiB JSON. Conversely, for a download API that genuinely only streams to a file, forcing the entire response into a byte array fails to reflect production either.

### Bounded Bytes Are a Requirement for a Valid Benchmark

If a response is malformed or exceeds limits, measure it as a **contract/size rejection**. Do not let GC/OOM decide the cutoff point. For compressed bodies, check both the encoded-size cap and the **decoded-size cap**; high compression ratios can create decompression bombs. Benchmarking large payloads without body limits can turn a performance test into an unintended heap exhaustion test.

## 7. Workload Realism: Request Mix, Authentication, Cache, and Pagination

A load consisting solely of `GET /health` against a single localhost URL usually measures the most favorable conditions, not an HTTP client calling three providers.

### Build Request Mix Based on Production Intent

| Operation | Illustrative Share | Payload | Characteristics |
| --- | ---: | --- | --- |
| `catalog.lookup` | 55% | GET 2–16 KiB | Scope-cacheable, low CPU |
| `orders.list` | 25% | GET 32–512 KiB | Pagination, cursor/snapshot |
| `inventory.lookup` | 15% | GET 4–64 KiB | Fan-out, rate limit |
| `payment.authorize` | 4% | POST request 1 KiB, response 2 KiB | Side effect, strict idempotency |
| `reports.export` | 1% | GET 8–32 MiB | Streaming, long deadline |

**Do not use these shares as defaults**: this is only an example of how to describe a mix. When testing side-effecting POSTs, use only a fake provider or contracted sandbox with stable idempotency keys and cleanup; never send one million real payment requests to stress-test a system.

### Authentication Overhead Must Also Be Isolated

If a benchmark sends a valid static token while production must refresh OAuth tokens every minute, the benchmark omits an important cost. However, you must also **not fetch a new token for every request** if production caches tokens per registration/principal. You can run separately:
- normal path: cached token, no refresh;
- token rotation: timely refresh cycle;
- auth issuer slowness/outage: pending requests, stampede protection;
- per-tenant/provider credentials: do not let tenant A's token be used for B.

Authentication is no justification for logging tokens in generators/metrics. With TLS client certificates or proxies, use production-like trust/proxy configurations.

### Warm vs Cold Cache

A catalog GET with a 95% cache hit rate and an uncached GET follow entirely different execution paths. Report:
- `cacheHitRate` and cache policy;
- token/DNS cache state before the run;
- HTTP conditional GET/ETag if applicable;
- origin/server-side cache on the remote side;
- request identity and account partitioning;
- response content coding.

Do not call cache-hit results **outbound HTTP** performance if requests never actually leave the service. For cache tests, measure the cache path and the provider-calling path separately.

### Pagination Multiplies Request Count

A business workflow fetching 1,000 orders at pageSize 100 requires at least 10 GET page attempts, and `nextCursor` may pull more when data changes. Measure separately:
- latency per page;
- total latency of the full collection;
- number of pages/records;
- failure at page N and retry snapshot consistency;
- `maxPages/maxItems/bytes`;
- completeness evidence: do not count a 200 on page 1 alone as success.

If the generator simulates one HTTP request while production runs 10 sequential GETs, logical operation throughput will be much lower. Never confuse **10,000 HTTP requests** with **10,000 complete paginated business operations**.

### Request Body and Response Body Must Be Consistent

Use fixed seeds for reproducible payloads, while avoiding:
- using the same ID so the server returns a cache hit for every request even though production has diverse IDs;
- completely random incompressible strings when production contains repetitive JSON;
- changing queries/filters in ways that skew response sizes off the matrix;
- using nonexistent IDs that yield ultra-fast HTTP 404s and counting them as good throughput;
- measuring a lightly validated GET route and extrapolating to POST write capacity.

## 8. Benchmark Environment: Isolating Variables and Recording Baselines

A test that fails to isolate variables returns composite numbers without revealing whether the client, load generator, or provider dominates.

### Three Environment Tiers

1. **Local/mock provider:** HTTP server with deterministic responses by size/status/delay; suitable for testing adapters, pools, parsing, memory, and fault classification. Limitation: sharing a JVM/machine with the client can cause CPU/GC/scheduler contention.
2. **Dedicated staging endpoint:** production-like server/proxy/TLS/network with isolated resources and quotas; suitable for end-to-end latency, connection lifecycle, and concurrency. Limitation: configuration may diverge from production, and synthetic data may be less representative.
3. **Approved production canary:** bounded traffic, explicit budgets, and abort conditions; used to verify results on real infrastructure. **Never run large stress/burst tests against production or external providers** without approval, rate limits, and a stop plan.

Avoid targeting the random public internet or third-party APIs for benchmarking; doing so risks violating terms/rate limits and produces uncontrolled results.

### Variables That Must Be Recorded in the Test Manifest

```yaml
experiment: payment-read-baseline-01
client:
  runtime: Java 21
  implementation: JDK HttpClient
  maxConnections: documented transport setting or "not directly configurable"
  httpVersion: "HTTP/2 preferred, record actual negotiated version"
  followRedirects: false
  connectTimeoutMs: 1000
  requestTimeoutMs: 3000
  retries: 0
server:
  kind: dedicated-test-provider
  origin: https://api.test.example
  region: same-egress-region
  compression: identity
workload:
  model: open-loop
  scheduledArrivalRps: 200
  duration: 300s
  warmup: 120s
  requestMix: read-only
  requestBytes: 512
  responseBytesDecoded: 65536
  concurrencyCap: 400
measurement:
  timeBoundary: scheduled-arrival-to-valid-complete-body
  latencySummary: p50,p95,p99,slow-fraction
  failures: transport,http,contract,deadline,dropped
  resources: cpu,heap,gc,threads,connections,pool-queue
```

In JDK HttpClient, there is no `maxConnections` setting strictly equivalent to every HTTP/1.1/HTTP/2 pool; the manifest must record **the settings that actually exist and how concurrency is enforced** (semaphore/limit), rather than filling in a fake number as if guaranteed by the JDK. If HTTP/2 negotiation falls back to HTTP/1.1, record the actual protocol for each run.

### Warm-Up and Cold-Start

JIT compilation, class loading, TLS sessions, DNS cache, Jackson deserializers, and connection reuse make early-run results differ from steady state. Therefore:
- run a **separate cold-start test** to measure the first request;
- include warm-up before capturing steady-state metrics;
- do not include warm-up requests in the steady-state numerator/denominator;
- verify CPU, GC, throughput, and latency have stabilized before taking measurements;
- if the application serves infrequent jobs that never warm up, cold results may matter more than warm results.

### Record Both Client Configuration and Machine Resources

Capture Java/OS/runtime, CPU quota/container limits, heap `-Xmx`/GC, DNS config, TLS and proxy, pool sizes, token caches, server worker limits, bandwidth, storage, and metric collector overhead. A benchmark where client CPU is capped at 1 core while a co-hosted mock server runs 8 workers often measures **CPU contention**, not true network capacity.

## 9. Phased Test Scenarios: Baseline, Ramp, Burst, Soak, and Failure

You do not need to run every combination across all dimensions (which would cause a combinatorial explosion of test cases), but you must choose a **representative matrix** covering key boundaries and intersections of load + size + failure.

| Scenario | Load Shape | Size | Illustrative Duration | Question |
| --- | --- | --- | --- | --- |
| S0 Sanity | 1 in-flight, 100 total | 1 KiB | Tens of seconds | Correct schema/status/count, body read |
| S1 Steady baseline | 50 → 100 → 200 req/s | 10 KiB | 2m warm + 5m per step | Capacity/SLO by RPS |
| S2 Concurrency sweep | C=1, 10, 50, 100, 200 | 10 KiB | 5m per step | Pool, queue, saturation |
| S3 Response-size sweep | Hold 100 req/s | 1 KiB, 64 KiB, 1 MiB, 4 MiB | 5m per size | Network, allocations, parsing |
| S4 Combined stress | 250 req/s + 1 MiB | Mixed size distribution | 5–10m | Size × concurrency interaction |
| S5 Burst | 100 → 800 req/s → 100 | 64 KiB | 30s burst + recovery | Dropped arrivals/queue decay |
| S6 Soak | 100 req/s | Production-like mix | 60–120m | Leaks/GC/idle resets/rotation |
| S7 Fault under load | 100 req/s + 5% 503/2% delayed | 64 KiB | 10m | Retry amplification, timeouts |
| S8 Cold/reconnect | Isolated first request / forced connection close | 10 KiB | Repeated cold cohorts | DNS/TLS/connection reuse |

*Thresholds, durations, and ratios are illustrative only.* Each run should have one **primary question**. Changing RPS, size, cache, and pool simultaneously makes results hard to explain. Run single-variable sweeps first, then run a few combined stress cases to uncover interactions.

### Ramp-Up, Steady-State, and Ramp-Down

```mermaid
flowchart LR
    A["Sanity + instrumentation"] --> B["Warm-up; exclude from SLO sample"]
    B --> C["Ramp to target"]
    C --> D["Steady-state measurement"]
    D --> E["Burst/fault phase if any"]
    E --> F["Recovery and ramp-down"]
    F --> G["Verify no leaked resources"]
    G --> H["Compare baseline & report"]
```

Do not evaluate results based solely on the first 10 seconds before connections are warm, and do not skip the **recovery phase**: a system whose p95 returns to normal yet fails to return pool slots after cancellation can still crash on the next run.

### Arrival-Rate Steps and Concurrency Caps

A **200 req/s arrival target** and a **concurrency cap of 100** can become incompatible when latency rises. Report how many requests are:
- queued (waiting for admission);
- dropped/late start (scheduled but not issued on time);
- rejected (bulkhead/circuit admission);
- timed out;
- completed correctly.

Do not "compensate" for dropped requests by letting the generator run indefinitely past the test window and then claiming 200 req/s was achieved in the original timeframe.

### Soak Tests for Leaks

In long-running tests, observe:
- live heap **after GC**, allocation rate, full GC pauses, direct/off-heap buffers;
- active/idle/pending connections, sockets in TIME_WAIT, pool lease expiries;
- thread counts, coroutine/reactor subscriptions, executor queues;
- CPU load and network throughput;
- DNS rotation / certificate changes in the test environment if those are required failure modes;
- completed/failed requests in 5-minute intervals, avoiding looking only at a 2-hour average.

A heap chart rising steadily **before GC** is not enough to conclude a leak; analyze live-set after GC, allocation profile, resource ownership, and data retention in the test harness.

## 10. Collecting Results: Throughput, Goodput, Latency, and Resources

A load test must report **two layers of results**: what the load generator attempted to produce, and what the HTTP client/application actually completed according to contract.

### Mandatory Counters and Ratios

```text
planned_arrivals             60,000
started_operations           59,800
completed_operations         59,200
contract_valid_successes     58,800
http_429                        100
http_5xx                        100
network_timeouts                100
contract_invalid                 80
cancelled_or_deadline            20
dropped_before_start            200
still_inflight_at_cutoff        600
retry_http_attempts            1,000
```

These are **illustrative hypothetical numbers**: 58,800 valid + 100 HTTP 429 + 100 HTTP 5xx + 100 network timeouts + 80 contract invalid + 20 cancelled/deadline = 59,200 terminal completions; 59,200 completed + 600 in-flight = 59,800 started; 59,800 started + 200 dropped = 60,000 planned. When aggregating in practice, terminal/in-flight/dropped sets must be defined **without double-counting**, and logical operation states must be separated from retry HTTP attempts; the 1,000 retry attempts here are a **separate** statistic and must not be added to logical calls.

Example formulas:

\[
\text{arrivalAdherence} =
\frac{\text{started on schedule}}{\text{planned arrivals}}
\]

\[
\text{throughput} =
\frac{\text{operations completed during measurement window}}{\text{window seconds}}
\]

\[
\text{goodput} =
\frac{\text{contract-valid, on-time logical completions}}{\text{window seconds}}
\]

\[
\text{errorFraction} =
\frac{\text{eligible failed/deadline operations}}{\text{eligible operations}}
\]

If an operation finishes **after** the measurement window, a consistent accounting rule is required: measure by start cohort or completion interval, with a grace period/timeout and in-flight accounting. Never divide `N started` by total duration and call it achieved throughput if thousands of calls remain unfinished.

### Latency Distribution, Not Just Average

Report at least `p50`, `p90`, `p95`, `p99`, max, median, sample count, timeout fraction, and deadline-exceeded fraction. When using histograms:
- Break down by provider/operation and by workload size bucket.
- Merge pod histogram buckets before computing cluster percentiles.
- Never average per-pod p95 values; never rely on a p99 from a sample of 20 requests.
- Clarify whether **timeouts/cancellations/drops** are included in percentiles; they must never vanish from SLO reporting.

A `p95=180 ms` measurement taken only across successful requests, while 12% of requests time out at 3 seconds, can be deeply misleading. Report percentiles of valid completions **alongside** timeout/drop/error counts and deadline-violation fraction. For an SLO of "99% on time," use the fraction of all eligible operations completing before the deadline as the primary indicator.

### Business-Aware Outcome Classification

| Attempt Outcome | Possible Logical Outcome | Notes |
| --- | --- | --- |
| 200 + contract valid | Success | With paging, all pages must also complete |
| 200 but missing body/bad JSON | Contract invalid | Excluded from goodput |
| 202 Accepted | Pending | Not yet business-complete |
| Expected 404 for optional lookup | May be valid result | Determined by contract |
| 429 | Throttled | Must separate provider quota vs client load |
| 503/504 | Upstream/proxy failure | Bounded retry allowed if safe |
| DNS/TCP/TLS failure | No HTTP status | Classify by phase |
| Timeout after POST side effect | UNKNOWN | Do not assume remote operation failed |
| Circuit breaker reject / local queue drop | Not started/rejected | Do not count as provider attempt |
| Caller cancel | Cancelled | SLO eligibility policy must be declared |

### Resource Metrics

Besides request data, measure:
- client CPU utilization, process/container CPU throttling, GC pauses/allocation rate/live heap;
- direct buffers/off-heap, file descriptors, socket counts, and network bytes/s;
- connection pool active/idle/pending/acquire wait/timeouts;
- executor/scheduler queue depth, blocked threads, Reactor event-loop latency;
- server/mock provider CPU, queue time, error rate, and request bytes;
- retries per operation, token refreshes, TLS handshakes, cache-hit ratio;
- errors by cause and phase, **without** turning exception messages into high-cardinality labels.

### Memory Bounds by Concurrency × Buffer

If 200 concurrent requests each materialize a 4 MiB byte array, raw payloads alone may take ~800 MiB **before counting copies, object graphs, and Netty buffers**. Do not use that formula as an exact heap prediction; treat it as a sizing warning. If bounded streaming in 64 KiB chunks is used, the active buffer footprint can be much lower, but actual allocations, data retention, parsing, and backpressure must be measured.

## 11. JDK `HttpClient`: A Concurrency-Bounded Closed-Loop Benchmark

The Java 21 example below measures **exactly N GET fixture requests** with **C fixed worker threads** and a shared `HttpClient`. This is **closed-loop**: when one request finishes, the worker issues the next request. It primarily tests request execution + full small response materialization, not open-loop arrival-rate load.

Use only with an **approved test server** returning small, predictable responses. The example uses `ofByteArray()` to keep code concise; **do not use unbounded body materialization to test 32 MiB or untrusted content**.

### Standalone Illustrative Program

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public final class ClosedLoopHttpClientBench {
    record Sample(long latencyNanos, String result, int bytes) {}

    public static void main(String[] args) throws Exception {
        final int totalRequests = 5_000;
        final int concurrency = 32;
        final int expectedBytes = 64 * 1024;
        final URI fixture = URI.create(
                "http://127.0.0.1:8089/fixture?size=65536");

        HttpClient http = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(fixture)
                .GET()
                .header("Accept", "application/octet-stream")
                .timeout(Duration.ofSeconds(3))
                .build();

        AtomicInteger next = new AtomicInteger();
        ConcurrentLinkedQueue<Sample> samples =
                new ConcurrentLinkedQueue<>();
        CountDownLatch gate = new CountDownLatch(1);
        ExecutorService workers =
                Executors.newFixedThreadPool(concurrency);
        List<Future<?>> tasks = new ArrayList<>();

        long wallStarted = System.nanoTime();

        try {
            for (int worker = 0; worker < concurrency; worker++) {
                tasks.add(workers.submit(() -> {
                    try {
                        gate.await();
                        while (!Thread.currentThread().isInterrupted()) {
                            int sequence = next.getAndIncrement();
                            if (sequence >= totalRequests) {
                                break;
                            }
                            samples.add(one(http, request, expectedBytes));
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    }
                }));
            }

            gate.countDown();
            for (Future<?> task : tasks) {
                task.get();
            }
        } finally {
            gate.countDown();
            workers.shutdownNow();
        }

        double seconds =
                (System.nanoTime() - wallStarted) / 1_000_000_000.0;
        long ok = samples.stream()
                .filter(s -> "fixture_ok".equals(s.result())).count();
        long timeout = samples.stream()
                .filter(s -> s.result().contains("timeout")).count();
        List<Long> successLatencyNanos = samples.stream()
                .filter(s -> "fixture_ok".equals(s.result()))
                .map(Sample::latencyNanos)
                .sorted()
                .toList();

        long p95Nanos = successLatencyNanos.isEmpty()
                ? -1L
                : successLatencyNanos.get(
                    (int) Math.ceil(0.95 * successLatencyNanos.size()) - 1);

        System.out.printf(
                "planned=%d recorded=%d ok=%d timeout=%d%n",
                totalRequests, samples.size(), ok, timeout);
        System.out.printf(
                "wall=%.3fs completedRate=%.2f/s goodput=%.2f/s%n",
                seconds, samples.size() / seconds, ok / seconds);
        System.out.printf(
                "valid-response p95=%.2f ms (failures excluded)%n",
                p95Nanos < 0 ? Double.NaN : p95Nanos / 1_000_000.0);
    }

    private static Sample one(
            HttpClient http, HttpRequest request, int expectedBytes) {
        long began = System.nanoTime();
        try {
            HttpResponse<byte[]> response =
                    http.send(request, HttpResponse.BodyHandlers.ofByteArray());

            int bytes = response.body().length;
            String outcome = response.statusCode() == 200
                    && bytes == expectedBytes
                    ? "fixture_ok"
                    : "invalid_status_or_size";
            return new Sample(System.nanoTime() - began, outcome, bytes);
        } catch (HttpConnectTimeoutException e) {
            return new Sample(System.nanoTime() - began,
                    "connect_timeout", 0);
        } catch (HttpTimeoutException e) {
            return new Sample(System.nanoTime() - began,
                    "request_timeout", 0);
        } catch (IOException e) {
            return new Sample(System.nanoTime() - began,
                    "transport_error", 0);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new Sample(System.nanoTime() - began,
                    "cancelled", 0);
        }
    }
}
```

**Strengths and limitations of this harness:**

- `totalRequests` is **the number of jobs scheduled in closed-loop**; when not interrupted, each worker claims a unique sequence ID. Print `recorded` to detect missing samples.
- `samples` holds one entry per processed request, which is only appropriate for small tests. For millions of `N`, use histograms/streaming counters rather than retaining all samples in memory.
- `fixture_ok` only proves HTTP 200 and **exact byte length** in a binary fixture test. It **does not** prove valid JSON, right account, or business success. With DTOs, parsing and contract validation are mandatory.
- `ofByteArray()` waits for the body to materialize and can use substantial heap; use only when the test server guarantees response size. BodyHandlers have no automatic size cap from `expectedBytes` alone.
- `HTTP_1_1` is chosen intentionally to fix the protocol variable. When comparing HTTP/2, change the setting and **record the actual negotiated `response.version()`** rather than trusting the "preferred" option will always be accepted by the server.
- `System.nanoTime()` is the monotonic clock for measuring elapsed duration; do not use `currentTimeMillis()` for timing.
- `wallStarted` includes task/gate initialization and completion; you may move the marker past warm-up for steady-state, but document it clearly.
- `p95` in the snippet applies only to fixture-success samples; **pair it with timeout/failed counts** and never use it alone as an SLO.
- A fixed-thread-pool serves as the load generator; at very high concurrency, worker scheduling and threads themselves become a bottleneck. Java 21 virtual threads are an option for blocking I/O workloads, yet they **neither make the remote provider faster** nor bypass pool limits.

### Running Tests Without Mixing Warm-Up

Run two separate phases: a short warm-up phase excluded from steady-state calculations, then start a new cohort and measure. When reusing the same client to test warm behavior, do not reset the pool/DNS/TLS session during phase transitions. Run multiple iterations under the same configuration and alternate A/B order when comparing client implementations to reduce JIT/CPU/network bias.

## 12. Bounded Streaming and Async: Do Not Measure OOM as "Throughput"

When responses are several MiB or larger, measure **bytes read**, **time to read until EOF**, and **body closing** on timeout/cancel. With JDK streaming:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

static long fetchAndDrainBounded(
        HttpClient http, HttpRequest request, long maxBytes)
        throws IOException, InterruptedException {

    HttpResponse<InputStream> response =
            http.send(request, HttpResponse.BodyHandlers.ofInputStream());

    // With a stream handler, send() may return earlier
    // than when the body finishes being read.
    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new IOException("Unexpected fixture status");
        }
        byte[] chunk = new byte[32 * 1024];
        long bytes = 0;
        int n;
        while ((n = body.read(chunk)) != -1) {
            if (n > maxBytes - bytes) {
                throw new IOException("Fixture exceeds byte cap");
            }
            bytes += n;
            // In production, parse the stream/chunk here.
        }
        return bytes;
    }
}
```

This method must be invoked within an **absolute deadline** managed by the harness/worker and record latency **from before `send` until after drain/validation**. `HttpRequest.timeout` combined with `BodyHandlers.ofInputStream()` does not guarantee an absolute cap over the entire duration user code spends reading the `InputStream`. You must design cancellation/close and read-progress timeouts appropriate to your stack, testing slow trickle and blocked reads.

### Bounded Concurrency Does Not Mean Bounded Memory If Bodies Are Too Large

If 100 in-flight requests are allowed and each 16 MiB response is materialized, raw arrays alone can consume roughly 1.6 GiB before counting copies. Conversely, streaming a body in 32 KiB chunks reduces temporary buffers, yet a **slow consumer** still holds the connection slot longer, creating queueing; measure throughput/flow control.

### With `HttpClient.sendAsync(...)`

`sendAsync` returns a `CompletableFuture` and can leverage asynchronous transport, yet a loop firing 1,000,000 futures instantaneously is a broken **unbounded open-loop**: memory and pending requests grow uncontrolled. Use:
- a semaphore/admission limiter with a defined permit count;
- an arrival-rate schedule with deadlines and a bounded queue;
- recording of scheduled/started/completed/dropped counts;
- timeouts/cancellations while recognizing that cancelling a future **does not prove remote side effects did not occur**;
- a completion callback that releases permits **only when request/response resources have truly finished**;
- duration/size limits on body decoding.

**Trap:** `future.orTimeout(...)` completes the future exceptionally, but you should not assume all underlying socket/body work stops immediately. Releasing a semaphore permit merely because the future timed out while the network resource is still running lets actual concurrency exceed the cap. For HTTP write side effects, coordinate with an idempotency/reconciliation contract.

### Measure JSON Mapping Separately, Then Integrate End-to-End

JMH is appropriate for microbenchmarking deserialization/Jackson allocations at the method/process level, **not as a tool to prove an application's network RPS**. You can measure the parser with representative payloads (proper warmup/forks/blackhole) and then verify with an HTTP integration benchmark. End-to-end measurements must still include TLS/pool/network/body validation and business mapping.

## 13. Spring `RestClient`: Fair Comparison When Reading the Full Body

Spring Framework 6.1+ provides synchronous `RestClient`. A RestClient benchmark can reuse the **fixed-worker closed-loop** structure from section 11, replacing the request-execution function with the corresponding adapter. However, conditions must match: request method/URI, response size, body consumption, connection reuse, authentication, TLS, timeouts, redirects, and retry policy.

### Adapter Reading a Fixture with a Byte Cap

```java
import java.io.IOException;
import java.io.InputStream;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record FixtureResponse(int status, long bytes, boolean valid) {}

final class RestClientFixtureReader {
    private static final long MAX_RESPONSE = 4L * 1024 * 1024;
    private final RestClient client;

    RestClientFixtureReader(RestClient client) {
        this.client = client;
    }

    FixtureResponse read(int expectedBytes) {
        if (expectedBytes < 0 || expectedBytes > MAX_RESPONSE) {
            throw new IllegalArgumentException("Unsafe fixture size");
        }

        return client.get()
                .uri(builder -> builder.path("/fixture")
                        .queryParam("size", expectedBytes)
                        .build())
                .accept(MediaType.APPLICATION_OCTET_STREAM)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    long actual = 0;
                    byte[] buffer = new byte[8192];

                    try (InputStream body = response.getBody()) {
                        int n;
                        while ((n = body.read(buffer)) != -1) {
                            if (n > MAX_RESPONSE - actual) {
                                throw new IOException(
                                        "Fixture body exceeds limit");
                            }
                            actual += n;
                        }
                    }

                    return new FixtureResponse(status, actual,
                            status == 200 && actual == expectedBytes);
                });
    }
}
```

**This is a binary fixture test**; it does not check JSON schema. With real APIs, you must deserialize and validate business fields after body consumption; if a `200` has 64 KiB of malformed content, `FixtureResponse.valid()` is insufficient to declare domain success.

### HTTP Request Factory Configuration Must Be Recorded

```java
import org.springframework.web.client.RestClient;

// Configure transport/pool/TLS/timeout/redirect in a production-like
// ClientHttpRequestFactory, provided by Spring Boot or custom-configured.
RestClient rest = RestClient.builder()
        .baseUrl("http://127.0.0.1:8089")
        // .requestFactory(configuredFactory)
        .build();

RestClientFixtureReader reader =
        new RestClientFixtureReader(rest);
```

Fairness requires **explicitly documenting the request factory**—JDK, Apache HttpClient 5, SimpleClientHttpRequestFactory, or another type. Factories differ in connection pool, DNS, retry, and timeout behavior. Building a RestClient with a new factory for **every request** makes the benchmark measure an anti-pattern rather than framework capability.

### Common Measurement Mistakes

- Using `retrieve().toBodilessEntity()` for RestClient vs `BodyHandlers.ofByteArray()` for JDK; the two do not measure the same work.
- Setting `maxConnections=20` for Apache HttpClient while allowing 200 concurrent active attempts for JDK/Netty.
- Enabling gzip on one side and identity on the other; wire bytes and decompression CPU differ.
- Applying `@Cacheable` on a RestClient adapter and calling the result "HTTP throughput."
- Having one provider return ultra-fast HTTP 404 due to missing data while the other client receives 1 MiB 200s.
- Running blocking RestClient calls directly on a WebFlux server's Netty event loop, causing a scheduler bottleneck unrelated to the HTTP library.

The benchmark goal is not to "prove async is always faster than blocking," but to find the **performance envelope** for a given architecture and real resource budgets.

## 14. Spring `WebClient`: Bounded `flatMap`, Body Codecs, and Concurrency

With WebClient, `Flux.range(0, N).flatMap(..., concurrency)` creates a **closed-loop workload**: active publishers are capped, and the next request is subscribed only when a response completes. It is **not** automatically a model of 200 scheduled arrivals/s.

### WebClient Example with At Most 50 In-Flight Requests

```java
import java.time.Duration;
import java.util.List;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record ReactiveSample(long elapsedNanos, boolean valid,
                      int decodedBytes, String outcome) {}

final class WebClientClosedLoopBench {
    private final WebClient client;

    WebClientClosedLoopBench(WebClient client) {
        this.client = client;
    }

    List<ReactiveSample> run(int n, int concurrency,
                             int expectedBytes) {
        if (n < 1 || n > 20_000 ||
                concurrency < 1 || concurrency > 200 ||
                expectedBytes < 0 || expectedBytes > 256 * 1024) {
            throw new IllegalArgumentException("Unsafe bench parameters");
        }

        return Flux.range(0, n)
                .flatMap(i -> Mono.defer(() -> {
                    long started = System.nanoTime();
                    return client.get()
                            .uri(builder -> builder.path("/fixture")
                                    .queryParam("size", expectedBytes)
                                    .build())
                            .accept(MediaType.APPLICATION_OCTET_STREAM)
                            .exchangeToMono(response -> {
                                int status =
                                        response.statusCode().value();
                                return response.bodyToMono(byte[].class)
                                        .defaultIfEmpty(new byte[0])
                                        .map(bytes -> new ReactiveSample(
                                                System.nanoTime() - started,
                                                status == 200 &&
                                                    bytes.length == expectedBytes,
                                                bytes.length,
                                                status == 200 &&
                                                    bytes.length == expectedBytes
                                                  ? "fixture_ok"
                                                  : "invalid_status_or_size"));
                            })
                            .timeout(Duration.ofSeconds(3))
                            .onErrorResume(error -> Mono.just(
                                    new ReactiveSample(
                                            System.nanoTime() - started,
                                            false, 0,
                                            "failed_or_timeout")));
                }), concurrency)
                // Use collectList only for bounded N in this test.
                .collectList()
                // This is the TEST DRIVER main thread, not the Netty event loop.
                .block(Duration.ofMinutes(5));
    }
}
```

The code assumes a mock provider returning small binary content, and a `WebClient` configured with a codec memory cap sufficient for `expectedBytes`, timeouts/connection pool, and an approved test origin. With `bodyToMono(byte[].class)`, the body is materialized, so the example limits responses to 256 KiB. For 8 MiB responses, use `DataBuffer` streaming/NDJSON/Flux matching the production path, verifying release and backpressure.

Example codec cap configuration for a small test client (does not replace encoded/decoded byte limits at egress and upstream):

```java
WebClient fixtureClient = WebClient.builder()
        .baseUrl("http://127.0.0.1:8089")
        .codecs(config -> config.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
```

### Why Does the Code Use `Mono.defer(...)`?

In a benchmark, the clock starts **when the publisher is subscribed**, not when all publishers are first instantiated waiting for `flatMap`. Putting `long started = System.nanoTime()` outside would measure time spent sitting in an "unsubscribed" queue, distorting the latency boundary. In open-loop, by contrast, you **need** to measure planned-to-actual-start delay—the two quantities must stay separate.

### Limitations of the Snippet

- `flatMap(..., concurrency)` limits active inner publishers; it does not guarantee an exact TCP connection count. HTTP/2 multiplexing and pool rules govern connections/streams.
- `onErrorResume` in the example groups failures into one category for illustration; production must separate `429`, `503`, DNS, TLS, pool acquire, timeout, and schema errors. Do not label every error as provider down.
- With the current code, an HTTP 503 response still has its **body read**, returning `valid=false` and outcome `invalid_status_or_size`. If error bodies can be huge, cap them as well.
- `collectList()` retains all N samples in memory. Use streaming counters/histograms or bounded aggregation when N is very large.
- `block(Duration...)` runs only on the test driver thread; **never** call `block()` inside the event loop.
- When using Micrometer Observation, avoid attaching two identically named timing interceptors that cause double-counting.
- When measuring a JSON business path, add deserialization/validation and schema checks identical to production; do not extrapolate JSON speed from a binary fixture.
- A `Mono.timeout` does not roll back effects upstream. With POST side effects, idempotency/reconciliation is required; benchmarks should use GET or a fake provider.

### ConnectionProvider and Comparing Apache/JDK/Netty

To compare WebClient and RestClient on the same workload:
- set the same **total in-flight operations** and the same intended arrival rate when using an open-loop generator;
- apply comparable outbound connection/stream caps and record the actual negotiated protocol;
- enable per-operation histograms and pool pending/acquire metrics;
- measure CPU/heap/direct memory/thread count separately;
- disable retries on both when establishing the transport baseline, then enable **the same retry policy** in a dedicated resilience test.

Do not set maxConnections to "WebClient 500, RestClient 20" and conclude reactive is 25x faster.

## 15. Arrival-Rate Load Generators (k6) and Real HTTP Client Measurement Boundaries

A tool like **k6** can generate HTTP load **against the service under test**. It does not automatically measure the calls that JDK HttpClient/WebClient **inside the service** make to downstream dependencies. Hence, two layers of metrics are needed:

```mermaid
flowchart LR
  K["k6 scheduled arrivals"] --> A["API under test"]
  A --> B["JDK HttpClient / RestClient / WebClient"]
  B --> C["Approved test provider"]
  B --> M["Client attempt + pool + logical operation metrics"]
  A --> E["End-to-end API latency"]
  K --> D["k6 planned/started/dropped, HTTP req duration"]
```

If k6 simply sends GETs directly to a mock provider, you are measuring k6 → mock provider, **not** the Java adapter. To measure the Java HTTP client layer, route load through an application endpoint **that invokes the adapter** and collect metrics/spans at the client, or use a Java driver directly calling the designed adapter.

### k6 Open-Loop Example: 200 Arrivals/s for 5 Minutes

```javascript
import http from "k6/http";
import { Rate } from "k6/metrics";

const businessValid = new Rate("business_valid");

export const options = {
  scenarios: {
    outbound_read: {
      executor: "constant-arrival-rate",
      rate: 200,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 100,
      maxVUs: 300,
      gracefulStop: "30s"
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"],
    dropped_iterations: ["count==0"],
    business_valid: ["rate>0.999"]
  }
};

export default function () {
  // Test-only API exercising the outbound Java client in the service.
  const response = http.get(
    "https://test-gateway.example/bench/outbound?responseBytes=65536",
    {
      headers: { Accept: "application/json" },
      tags: { operation: "fixture_read" },
      timeout: "3s"
    }
  );

  let valid = false;
  if (response.status === 200) {
    try {
      valid = response.json("state") === "COMPLETE";
    } catch (_) {
      valid = false;
    }
  }
  businessValid.add(valid);
}
```

**Applicability conditions:**
- The `/bench/outbound` endpoint must be an **approved test-only operation**, disallowing arbitrary target URLs (preventing SSRF), exposing no credentials/payloads, and genuinely invoking the Java adapter.
- `preAllocatedVUs`/`maxVUs` define the capacity of the k6 load generator, **not** the concurrency limit of WebClient. Check `dropped_iterations` and achieved iteration rate.
- `http_req_duration` in k6 measures latency from k6 to the **application API** per k6 rules, not solely time-to-headers/bytes of the outbound Java adapter. Combine with application telemetry to separate them.
- `business_valid` illustrates JSON state checking; a real contract may require ID/account/amount/schema/snapshot validation. A 200 alone is insufficient.
- `http_req_failed` relies on k6's expected response rules; depending on app contract, valid 404s may need a custom expected-response policy.
- The `500 ms` and `99.9%` thresholds are examples only and must come from chosen SLOs.
- Do not use this placeholder host as a real target. Run only against permitted test environments and quotas.

### Treat `dropped_iterations` as a Meaningful Measurement

If 200 arrivals/s are requested but VUs are insufficient, k6 may drop iterations. When that happens:
- p95 across actually executed requests may remain low;
- the target load **was never actually achieved**;
- results must report `planned vs started vs dropped`, rather than claiming "the system sustained 200 RPS."

If generator CPU hits 100%, the generator machine's network saturates, or generator TLS setup is too expensive, distinguish **generator-limited** from **server/client-limited**. Separate the generator host, distribute load in a controlled manner, or reduce monitoring overhead before concluding the system cannot keep up.

### k6 Open-Loop and Java Closed-Loop Complement Each Other

| Question | Appropriate Test |
| --- | --- |
| At C=20, 100, 200, where does the HTTP client/pool saturate? | Java closed-loop + resource metrics |
| What happens to 200 incoming requests/s when downstream suddenly slows 5x? | k6 arrival-rate + internal HTTP client instrumentation |
| How much CPU does parsing 64KiB REST JSON take? | JMH parser microbenchmark + full integration check |
| Does a 1 MiB streamed response use O(1) buffer/chunk memory? | Java streaming test + memory/GC/netty buffer telemetry |
| Does the system maintain p99 and goodput over one hour? | Soak test with capacity + no-leak checks |

## 16. Fault Injection Under Load: Timeouts, 429/503, Slow Bodies, and Backpressure

Measuring performance only on the happy path misses the exact conditions that destabilize an HTTP client when a provider slows down. Use a test provider actively returning statuses/delays/body sizes according to a **pre-recorded fault script**.

### Fault Matrix to Combine with RPS, Concurrency, and Size

| Fault | Workload Applied | What to Verify |
| --- | --- | --- |
| 1% requests receive `429 Retry-After` | 200 scheduled req/s, 10 KiB | Retry budget, rate limiter, no overload amplification |
| 5% requests receive `503` | 100 in-flight, 64 KiB | Status taxonomy, bounded retries, goodput |
| Response header delay 2 s | 100 req/s, timeout 1 s | Timeout/deadline and queue release |
| HTTP 200 followed by slow body trickle | 50 in-flight, 4 MiB response | **Full-body** latency, read progress, stream close |
| Disconnect mid-body | 100 in-flight, 1 MiB | Do not parse incomplete payload as valid result |
| Connection reset after POST request | Idempotent fake provider only | Outcome UNKNOWN/reconciliation, no double-charge |
| DNS lookup failure | Cold/reconnection cohort | DNS error without HTTP status |
| Invalid TLS cert/hostname | Test TLS origin | Fail closed, do not disable cert verification |
| Pool max=20 while C=200 | Closed-loop small body | Pending acquire/timeout/cancellation, no unbounded queue |
| Slow provider during burst | 100 → 800 arrivals/s | Dropped arrivals, backlog/circuit/bulkhead |
| Network throughput cap | 250 req/s × 1 MiB | Bandwidth bottleneck, decoded vs on-wire bytes |
| Compression 4:1 vs identity | C=100, 1 MiB decoded | Decode CPU vs network bytes |
| Provider 202 pending | Real workflow fake endpoint | HTTP completion differs from business completion |
| Pagination fails on last page | Logical list-collection workload | Complete vs partial/failed, pages per operation |

Faults must have a **sufficiently stable rate** for comparison, e.g., via fixed seed or deterministic response script; however, do not pretend a fixed script captures real internet randomness. Run multiple repetitions with different seeds to assess variance.

### MockWebServer Producing Slow and Truncated Responses

JUnit/JDK example with OkHttp MockWebServer 4.x, localhost only:

```java
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;

try (MockWebServer server = new MockWebServer()) {
    // Headers may arrive before the body.
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/octet-stream")
            .setBody("x".repeat(128 * 1024))
            .throttleBody(4096, 100, TimeUnit.MILLISECONDS));

    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .addHeader("Retry-After", "2")
            .setBody("{\"error\":\"temporarily_unavailable\"}"));

    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("y".repeat(128 * 1024))
            .setSocketPolicy(SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));

    server.start();

    // Invoke JDK HttpClient/RestClient/WebClient under test here.
    // Measure response status, bytes-read, latency, cancellation, retry.
    // Do not assume MockWebServer validates completeness automatically.
}
```

**Limitations:** MockWebServer is a test double and does not prove real performance of a provider deployment; throttling/delay/socket policy knobs depend on library version and OS scheduling. With a 128 KiB fixture, the read body may be truncated at varying offsets; tests should assert **contract-valid vs incomplete** and cleanup rather than relying on exact byte offsets.

When running the load generator on the same host as MockWebServer, measure CPU, thread pools, and memory **of both**. If mock server CPU saturates, measured throughput may reflect only the mock server's capacity.

### Cancellation Must Actually Reclaim Resources

After a timeout/burst benchmark:
- Do outstanding requests/futures/Flux subscriptions terminate?
- Do pool pending acquires return to baseline?
- Are `InputStream` and `DataBuffer` instances closed/released?
- Do active/idle TCP connections match pooling policy?
- Do thread count and post-GC heap live set return to a stable state?
- Are job queues bounded and drained per policy?
- Do **new** requests succeed through the same HTTP client/pool?

A benchmark that stops after a timeout while leaving hundreds of requests running in the background can degrade the next run's results. This easily happens when using `CompletableFuture.orTimeout(...)` and assuming underlying I/O was completely cancelled.

### Stop Conditions and Avoiding Harm

Any test carrying high-load risk must have:
- a host/provider allowlist and test authorization;
- hard caps on RPS/concurrency/duration/bytes;
- global abort triggers if server 5xx exceeds threshold, real users are affected, CPU/memory near exhaustion, or costs/quotas exceed limits;
- bounded retries, circuit/bulkhead protection, and no unbounded queues;
- read-only/sandbox endpoints, creating no real payment/order side effects;
- a recovery/cleanup step with an assigned observer;
- no chaos network testing against production or third-party endpoints without explicit approval.

**Pushing throughput until a provider crashes** is not the goal of a responsible benchmark. The goal is finding the **safe operating envelope** and the point where the system must apply backpressure/reject rather than letting failure cascade.

## 17. Analyzing Results: Finding Saturation Points and Presenting Verifiable Conclusions

After running a workload, raw outputs typically comprise thousands of time series/requests. A useful report must show **load capacity limits, latency, error rates, governing resources, and the scope of conclusions**.

### Hypothetical Illustrative Report

Assume warm-up completed, running a closed-loop binary GET fixture against a dedicated test provider. Each configuration is repeated multiple times; the table below is **illustrative data only, not actual test results**.

| Run | C in-flight | Response Size | Completed req/s | Valid Results | p95 Success Latency | Pool Pending / State |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | 20 | 16 KiB | 180 | 99.99% | 120 ms | Near 0 |
| B | 100 | 16 KiB | 400 | 99.95% | 350 ms | Slight increase |
| C | 200 | 16 KiB | 405 | 98.0% | 1,500 ms | Large pending, timeouts start |
| D | 100 | 1 MiB | 120 | 99.8% | 1,300 ms | Network/GC needs check |
| E | 50 | 1 MiB streaming | 115 | 99.9% | 800 ms | Heap likely lower |

**Reasonable interpretation:**
- Raising concurrency from 20 to 100 increases throughput; raising from 100 to 200 barely increases throughput while p95 spikes and valid fraction drops. Point C has likely passed a bottleneck/queueing knee.
- At 1 MiB, throughput drops compared to 16 KiB; causes may include network bandwidth, decompression, parser CPU, heap/GC, or server fixtures. **Do not conclude the cause from the table alone**; inspect bytes/s, CPU, heap, pending queue, and server metrics.
- Run E shows better p95 than Run D, but the concurrency cap differs; you cannot infer "streaming is faster than materializing" from two non-equivalent configurations. You need an **A/B test with identical C, size, protocol, server, and CPU budgets**.

### Throughput Plateau and Latency Knee

A classic saturation signature: as C increases, completed RPS rises and then flattens while latency/queues/errors surge. There is no universal threshold across all dependencies. Find the "knee" by **sweeping levels before and after** the point where throughput gains flatten and tail latency/timeouts spike; pick an operating point **below overload** with headroom for bursts and retries.

### Clarifying Root Causes with Secondary Metrics

| Observed Symptom | Inspect Next |
| --- | --- |
| Throughput plateau, client CPU 100% | Parser, TLS, serialization, logging, JSON validation, CPU throttling |
| Throughput plateau, network interface near cap | Payload bytes/s and compressed/decoded ratio |
| High pool pending, active=max | Client concurrency, leaks, rising response time, HTTP/2 streams |
| Low connection count but high request queue | HTTP/2 max streams, local semaphore/executor queue |
| Rising p95 with many 429s | Quota/provider throttling, retries inflating attempt rate |
| Low 5xx but high client timeouts | Requests receiving no HTTP response, per-phase timing |
| Live heap grows after each run | Retained objects, cached responses, buffering, fixture harness |
| High GC when switching 64 KiB → 1 MiB | Byte array copies, DTO object graphs, codec buffers |
| Slow startup but good steady-state | DNS/TLS/JIT/connection cold costs |
| Large p99 variance across runs | Sample count, GC, noisy neighbor, network fluctuations |
| Load generator dropped requests | Generator capacity vs target overload—separate via metrics |

### Repeatability and Avoiding Bias

- Run multiple repetitions to measure run-to-run variability; report median/range or confidence intervals when statistically justified.
- Record commit/config/runtime/hardware, data seed, and workload manifest.
- Change one primary variable at a time; use controlled A/B ordering when comparing libraries.
- Separate warm-up from measurement; record cold results when startup latency matters.
- Inspect metrics of **both the load generator and the target**.
- Document topology: same host, same region, cross-region, proxy, NAT, LB, DNS cache.
- Do not discard bad runs as "unstable network" if abnormal network behavior is a critical production condition.

### Review-Ready Technical Report Template

```text
Experiment: partner-orders-read-64k
Scope: Order integration HTTP adapter, full response + JSON validate
Workload: 200 scheduled arrivals/s, 300 seconds, warm-up 120s
Request count: planned / started / completed / valid / dropped
Concurrency: observed in-flight p50/p95/max, upper safety cap
Data: request bytes; decoded response p50/p95/p99; compression ratio
Transport: HTTP version, TLS, DNS, pool, redirects, timeout/retry config
Results: goodput, p50/p95/p99, slow>500ms fraction,
         timeout/429/5xx/schema errors, retry amplification
Resources: client+provider CPU, heap, GC, direct memory, sockets,
           pool pending and network throughput
Limitations: e.g. mock provider on same host, no TLS, synthetic JSON
Conclusion: target SLO PASS/FAIL for this workload only
Action: recommended operating point, headroom and next experiment
```

A proper conclusion takes the form:

> For the stated workload and approved test environment, configuration B meets the 200 req/s throughput and target p95 threshold; configuration C increases queueing/timeouts without meaningful throughput gain. Further verification on staging TLS and real payload mixes is required before production rollout.

Never write "WebClient handled 400 RPS so every API using WebClient will handle 400 RPS" or "500 connections is always better than 100"—both claim far more than the measurements prove.

## 18. Practical Exercises and Self-Check Questions

### 18.1. Workload Calculation Exercises

**Exercise 1 — Request count alone does not define load.** Two teams both send 60,000 requests. Team A sends them evenly over 5 minutes; Team B sends them evenly over 1 hour. Calculate target RPS and explain why identical N cannot be compared directly on p95 if the environment/provider has queues.

**Exercise 2 — Little's Law.** With 200 req/s steady and mean latency 0.5 s across the entire operation, roughly how many operations are in-flight on average? If the mean increases to 2 s while the arrival rate stays unchanged, what happens under cap C=150?

**Exercise 3 — Bandwidth and memory.** With 250 completed req/s and fixed 1 MiB decoded responses, calculate decoded bytes/s. If 100 concurrent responses are allowed to materialize the full 1 MiB, roughly how much memory do raw payloads take before counting copies/DTOs/GC?

**Exercise 4 — Goodput.** A 300-second steady-state window has 60,000 planned arrivals, 59,500 started, and 58,000 contract-valid on-time completions. Calculate achieved valid goodput and the percentage of planned arrivals with valid results. Can you claim the system "succeeded at 200 req/s"?

**Exercise 5 — Retry amplification.** 1,000 logical GET operations produce 1,350 HTTP attempts due to retries. Calculate attempts per operation. If a report uses `350 attempt failures / 1,000 logical operations` as the operation error rate, what is the flaw in that calculation?

**Exercise 6 — Closed-loop vs open-loop.** A 100-worker benchmark runs fast at 800 req/s when the provider is healthy, but drops to 120 req/s when the provider slows down. If real users still arrive at 400 req/s, what signal did the benchmark miss?

**Exercise 7 — Mixed-size data.** A service has 99% 2 KiB responses and 1% 16 MiB responses. Why does a fixed 64 KiB response workload fail to represent network/memory pressure even if the mean size looks close?

### 18.2. Knowledge Check Questions

1. What are the three mandatory load axes of an HTTP client benchmark?
2. How do `N total`, scheduled RPS, and achieved throughput differ?
3. When are a logical operation and an HTTP attempt equal? When do they differ?
4. Which average quantities does Little's Law relate?
5. Why should you not multiply p99 × RPS and claim it is average concurrency?
6. How does a closed-loop concurrency benchmark differ from an open-loop arrival benchmark?
7. How can coordinated omission make p99 look artificially good?
8. Why must planned/start delay and dropped requests be measured?
9. How does HTTP/2 multiplexing decouple TCP connection count from in-flight requests?
10. Does `HttpClient.send()` with `BodyHandlers.ofInputStream()` necessarily measure full body reading time?
11. Why does 1 MiB on-wire differ from 1 MiB decoded?
12. At the same 128 KiB size, do deeply nested JSON and a single long string have the same CPU/GC cost?
13. Does a `200` response missing a required field count toward goodput?
14. Why does HTTP `202 Accepted` not necessarily mean business operation completion?
15. When a POST times out, can you resend it with a new key to boost throughput?
16. How can running many requests returning 404 for nonexistent IDs skew a benchmark?
17. How does warm-up differ from cold-start measurement?
18. Why must transport/protocol/pool/coding match when comparing RestClient and WebClient?
19. Does `Flux.flatMap(..., concurrency)` guarantee a fixed scheduled RPS?
20. In k6 `constant-arrival-rate`, is `preAllocatedVUs` equivalent to HTTP client pool size?
21. What does rising `dropped_iterations` indicate about actually achieved load?
22. Why does k6 calling an API gateway not directly measure internal Java HTTP client latency?
23. When TCP connect/TLS fails, is there an HTTP status to place in the failure numerator?
24. If p95 is computed only over successful requests while 10% time out, could the SLO already be broken?
25. Does hitting pool acquire timeout always mean `maxConnections` must be increased?
26. Why is flat throughput alongside rising latency when increasing concurrency from 100 to 200 a sign to stop sweeping?
27. When measuring streams, why verify bytes-to-EOF and close/release?
28. Why can a test co-locating MockWebServer in the same JVM as the client introduce bias?
29. What should a soak test monitor beyond average heap?
30. What minimum details must a benchmark report contain for reproducibility?
31. Why does the load generator also need CPU/network metrics?
32. During fault injection, may you target a production billing endpoint to test retries?

### 18.3. Answers and Brief Explanations

**Exercise 1:** A runs at `60,000 / 300 = 200 req/s`; B runs at `60,000 / 3,600 ≈ 16.7 req/s`. A's load is roughly 12x higher and can trigger very different queueing/saturation. **Exercise 2:** `L ≈ 200 × 0.5 = 100`; when mean is 2 s, equilibrium requires around 400 in-flight. Cap 150 forces queueing/drops/lower achieved rate. **Exercise 3:** `250 MiB/s` decoded; raw arrays alone take ~`100 MiB` for 100 × 1 MiB, with copies/DTOs/GC pushing higher. **Exercise 4:** `58,000 / 300 ≈ 193.3 valid ops/s`; `58,000 / 60,000 ≈ 96.67%` of planned arrivals valid. You cannot claim 200 **goodput** was achieved. **Exercise 5:** `1.35 attempts/operation`; attempt numerator and logical operation denominator come from different sets and may count multiple failures for one operation. **Exercise 6:** Closed-loop self-throttles offered rate when responses slow down, missing backlogs at a 400/s arrival rate and introducing coordinated omission. **Exercise 7:** The 1% large bodies can still dominate total bytes/memory; a fixed 64 KiB test fails to exercise tail sizes and streaming.

**Open-ended answers:** (1) N, RPS/C, payload/response size. (2) N is total count, RPS is scheduled rate, throughput is actual completions. (3) Equal without retries/fan-out; different when retries/pages exist. (4) Mean in-flight, throughput, and mean sojourn time. (5) The law uses means, not percentiles directly. (6) Completion-driven vs arrival-driven. (7) Fails to emit/record requests that should have arrived during pauses. (8) Detects generator/target failing to sustain offered load. (9) One connection carries multiple streams. (10) Not necessarily; the full stream must be read. (11) Compression/coding differs. (12) No. (13) No. (14) Pending/async. (15) No; must follow idempotency/UNKNOWN policy. (16) 404s are usually fast with small bodies, unrepresentative of 200s. (17) Cold includes DNS/TLS/JIT before warming up. (18) Avoids confounding variables. (19) No. (20) No, VUs are generator capacity. (21) Scheduled iterations that did not run; target load was not met. (22) Must instrument inside the adapter. (23) No. (24) Yes. (25) No, investigate resource/server/queue bottlenecks. (26) Saturation knee. (27) Not closing leaks resources; unread streams are incomplete. (28) CPU/GC/scheduler contention. (29) Live heap after GC, direct memory, pool, threads, retries, rate stability. (30) Workload/seed, method, environment, time boundary, statuses, stats, resource limits, versions. (31) To distinguish generator-limited from target-limited. (32) No; use approved fakes/sandboxes.

## 19. Implementation Checklist and References

### 19.1. Workload Definition Checklist

- [ ] Specify **what is measured**: serialization, HTTP adapter, integration layer, or user-facing end-to-end.
- [ ] Define success by **full body + schema/domain validation**, not HTTP 200 alone.
- [ ] Define `N planned`, scheduled arrivals/s or concurrency C, expected duration, and admission cap.
- [ ] Clarify open-loop vs closed-loop, and how scheduled/started/completed/dropped/queued are recorded.
- [ ] Separate logical operations from HTTP attempts/pages, and specify retry policy.
- [ ] Apply Little's Law using **means** and consistent boundaries; never derive max C from p99 as an exact formula.
- [ ] Record request–response decoded bytes, encoded/on-wire bytes, and compression policy.
- [ ] Choose representative size distributions/JSON shapes/array depths, not a single 10 KiB payload.
- [ ] Include a valid GET/POST/pagination mix, cache hit/miss, auth tokens, and tenant/provider partitioning.
- [ ] Run baseline, concurrency sweep, size sweep, combined stress, burst, soak, and fault slices.
- [ ] Separate warm-up, steady-state, and recovery, plus dedicated cold-start tests when relevant.
- [ ] Use deterministic seeds/fixtures and repeat runs to measure variability.

### 19.2. HTTP Client Configuration Checklist

- [ ] Reuse HttpClient/RestClient/WebClient and connection pools; do not create new transport instances per request.
- [ ] Record actual HTTP/1.1 vs HTTP/2 protocol, TLS, proxy, DNS behavior, keep-alive, and pool settings.
- [ ] Do not compare two libraries with differing limits/protocol/compression/DTO paths and attribute differences to the framework.
- [ ] Configure appropriate connect, pool acquire, response/read, and **absolute logical deadlines**.
- [ ] Bound concurrency, queues, response byte caps, and decoded-size limits.
- [ ] Use equivalent body consumption: full JSON decode/validation or bounded streaming, not status only.
- [ ] With blocking RestClient, avoid holding DB transactions or Netty event loops across network calls.
- [ ] With WebClient, `flatMap(concurrency)` bounds active publishers but does not create a fixed arrival rate.
- [ ] With JDK async, do not spawn millions of unbounded futures and do not assume future timeout stops the socket.
- [ ] When HTTP/2 multiplexes, measure actual streams/pool pending rather than inferring from TCP connections.
- [ ] Keep retries under one owner; avoid multiplying load across generator + interceptor + gateway.
- [ ] For HTTP writes, test only fakes/sandboxes with idempotency/cleanup and do not treat timeout as proof of no side effect.

### 19.3. Measurement and Acceptance Checklist

- [ ] Report planned/started/completed/on-time-valid/dropped/failed and remaining in-flight counts.
- [ ] Separate throughput from **goodput**, and attempt errors from logical operation failures.
- [ ] Measure p50/p90/p95/p99, slow fraction, timeouts, and sample counts; never mean alone.
- [ ] Define latency boundary (headers/full-body/domain/scheduled-arrival) and keep it consistent across runs.
- [ ] For histograms, choose deadline-aligned buckets and aggregate properly before computing percentiles.
- [ ] Verify generator capacity: CPU/network, VUs/threads, and dropped schedules.
- [ ] Inspect target CPU, heap/direct memory/GC, connection pool, pending, and network bytes/s.
- [ ] Enforce stop/abort conditions and approved load test scope; avoid accidental provider DoS.
- [ ] Test 429/503 responses, delayed headers/bodies, disconnects, and cancellation cleanup.
- [ ] Verify recovery: no leaked pools/buffers/threads, and new requests succeed after faults.
- [ ] Run reports must include environment/runtime/versions, test manifest, data/seed, config, and representativeness limits.
- [ ] Accept against SLO and capacity **for the declared workload only**; do not generalize as "universal API numbers."

### 19.4. References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — request methods, statuses, connection-related semantics, retries, and content.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — framing and HTTP/1.1 message exchange.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — multiplexed streams, flow control, connection behavior.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — caching and effects of cache-hit/miss.
- [Oracle Java — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP client, connection reuse, send/sendAsync.
- [Oracle Java — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — request timeout, body publishers, and methods.
- [Oracle Java — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — streaming vs materialization, body lifecycle.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, HTTP request factories, message converters.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — WebClient request/response handling and codecs.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — pooled buffers, memory limits, release.
- [Reactor Core — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html) — `flatMap` concurrency, backpressure, operators.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection provider, acquire timeout, pooling, HTTP/2.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html) — timers, counters, distributions, tags.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — histogram aggregation, percentiles, limitations.
- [Grafana k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/) — open-loop arrival-rate generator and VUs.
- [Grafana k6 — Built-in Metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/) — duration, request count, and dropped iterations.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh) — how to properly microbenchmark CPU/serialization.
- [John D. C. Little — A Proof for the Queuing Formula L = λW (1961)](https://doi.org/10.1287/opre.9.3.383) — foundation relating throughput, mean latency, and average in-flight.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) — latency, traffic, errors, and saturation.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/) — backpressure, admission control, and overload.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — controlled HTTP responses, throttling, and fault injection.
