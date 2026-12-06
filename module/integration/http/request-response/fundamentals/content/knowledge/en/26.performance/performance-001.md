# Latency, Throughput, and Concurrent Requests

An HTTP system can return **each request very fast** when there is only one user, yet become slow and error-prone when 5,000 users access it simultaneously. Conversely, an API that takes 600 ms to return a report can still serve thousands of requests per second if it processes them concurrently and efficiently. To understand real capacity, you must distinguish three quantities that are frequently conflated: **latency**, **throughput**, and **concurrency**.

This lesson belongs to the **Performance** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Following the URL → DNS/TCP/TLS → HTTP request → proxy → server → HTTP response (status, headers, body) → client journey, we learn how to measure each quantity, explain their relationship using **Little's Law**, read p50/p95/p99, analyze queues and bottlenecks, and run safe load tests with Java 17, JavaScript Fetch, and `curl`. The load numbers, deadlines, and thresholds here are **illustrative examples**, not universal presets for every system.

## 1. Three Quantities Answer Three Different Questions

| Quantity | Question | Symbol | Common Units |
|---|---|---|---|
| **Latency** | How long does one request take from milestone A to milestone B? | `W` or `T` | ms, s |
| **Throughput** | How many requests or bytes are completed per unit of time? | `λ` or `X` | requests/s (RPS), bytes/s, MB/s |
| **Concurrency** | At a given instant, how many requests are in progress / incomplete within a boundary? | `L`, `N` | requests in flight |

An example:

- On average, each HTTP request has a **latency of 200 ms**.
- The system completes an average of **500 requests/s**.
- The number of requests inside the system at a typical instant can be around **100**, assuming the steady-state conditions of Little's Law hold: `500 req/s × 0.2 s = 100 requests`.

**Never directly equate "500 RPS = 500 concurrent users"**. A single user can issue multiple requests, a browser can fetch multiple assets in parallel, and the in-flight count depends on latency.

### "Fast" Must Describe All Three Dimensions

- **Good latency, poor throughput:** the system responds very quickly for one user but cannot accommodate many users due to small pools.
- **High throughput, high latency:** the system completes many requests/s, yet each request queues for a long time; users still experience slowness.
- **High concurrency, stagnant throughput:** many requests are stuck waiting on DB/locks/network, which does not prove high processing capacity.
- **Low latency and low error rate at target load:** a good sign, though you still must inspect p95/p99, resource usage, and specific SLAs.

## 2. Defining Start and End Points of a Latency Measurement

There is no single "HTTP latency" figure without specifying **from where to where it is measured**.

A typical request–response journey:

```mermaid
flowchart LR
    A["Caller starts operation"] --> B["Wait for connection pool"]
    B --> C["DNS / TCP or QUIC / TLS"]
    C --> D["Send HTTP headers/body"]
    D --> E["Gateway / CDN / cache"]
    E --> F["App queue / logic / DB"]
    F --> G["Response status + headers"]
    G --> H["Read full response body"]
    H --> I["Decompress / parse / validate"]
    I --> J["Caller can use data"]
```

Segments that can be measured:

| Measurement Name | Start | End | Key Notes |
|---|---|---|---|
| **Client total elapsed** | Client starts a call/operation | Required data received and processed | May include DNS, queueing, redirects, body, and parsing |
| **HTTP exchange duration** | HTTP client starts sending or acquiring a connection | Library considers the response complete | Depends on `BodyHandler` and API |
| **Time to first byte (TTFB)** | Request dispatch milestone defined by the tool | First byte of response reaches the client | Does not mean the body has finished downloading |
| **Server handler duration** | Server handler starts | Handler finishes | May **exclude** pre-handler queues and upload/download through proxies |
| **DB query duration** | Query command begins | Results received per driver | Only one span inside the request |
| **Network transfer duration** | Response body transmission begins | Body complete | Depends on bytes, bandwidth, backpressure |
| **End-user interaction latency** | User clicks a button | UI displays useful results | May include rendering/UI work and multiple HTTP calls |

**Only compare numbers sharing the same scope.** A 20 ms server handler metric does not contradict a 400 ms client total if 380 ms is spent in DNS/TLS, proxy queues, body download, parsing, or thread scheduling.

### Time to First Byte Is Not Time to Last Byte

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 2000000

... 2 MB of JSON data ...
```

The server may send the status and headers after 50 ms (**low TTFB**), yet the client only receives all 2 MB after 2 seconds (**large total**). With `200 OK` followed by a mid-body reset, the client saw the status yet **lacks complete data**. Therefore never judge user experience by TTFB alone.

## 3. Units, Rates, and Measurement Samples Must Be Stated Clearly

In documentation and API dashboards, attach **units** and **scope**:

- `latency_ms`: milliseconds, not seconds.
- `completed_requests_per_second`: HTTP exchanges completed within the measurement window.
- `accepted_requests_per_second`: HTTP requests admitted within the measurement window.
- `successful_requests_per_second`: requests meeting the contract's success criteria.
- `in_flight_requests`: point-in-time gauge, not a cumulative counter.
- `response_bytes_per_second`: bytes sent/received under an explicit definition.
- `active_users`: count of users/sessions, not in-flight requests.

### Example RPS Calculation

Suppose over 20 seconds the system completes 8,000 HTTP requests (including both 2xx and 5xx):

\[
X_{\text{completed}}=\frac{8000}{20}=400\ \text{requests/s}
\]

If only 7,600 requests count as successful under the contract:

\[
X_{\text{successful}}=\frac{7600}{20}=380\ \text{successful requests/s}
\]

A dashboard showing only **400 RPS** can mislead viewers into thinking every request succeeded. **Throughput and error rate must be read together.**

### Measurement Windows Change the Result

Measuring 400 requests in the final 1 second shows 400 instantaneous RPS; if a 20-second window fluctuated between 50 and 1,000 RPS, the 400 RPS average can hide spikes. Document:

- Measurement interval (1 s, 10 s, 1 minute);
- Scope (edge, service, endpoint, pod, tenant);
- Which requests are counted (2xx/3xx/4xx/5xx, cancelled, timed out);
- Whether cache hits, retries, health checks, or WebSocket/SSE traffic are included;
- Completion milestone: headers sent, full body sent, or caller finished parsing.

## 4. Latency Is a Distribution, Not a Single Average

Across 10,000 measured requests, most may be fast while a subset is slow due to queueing, GC, DB locks, cache misses, cold connections, or downstream timeouts. The **mean** is insufficient to capture user frustration.

Common metrics:

| Metric | How to Read It |
|---|---|
| **Mean** | Arithmetic average of measured request times |
| **Median / p50** | Roughly 50% of samples do not exceed this value |
| **p90** | Roughly 90% of samples do not exceed this value |
| **p95** | Roughly 95% of samples do not exceed this value |
| **p99** | Roughly 99% of samples do not exceed this value |
| **Max** | Largest value in the sample/window |

Example for 1,000 successful requests:

```text
p50 =  80 ms
p90 = 170 ms
p95 = 300 ms
p99 = 900 ms
max = 3.2 s
```

This is **illustrative data**, not a benchmark. Interpreting p99 = 900 ms: within the measured window and population, roughly **1% of tail samples** have latency at or above this level (depending on percentile method and tie handling).

### Long Tails Matter for Aggregated Requests

An API that responds after waiting on **5 parallel downstream calls** is typically dominated by the slowest branch. Even if each call has good average latency, the chance that at least one call is slow grows with high fan-out.

Assume independent branches where each finishes below threshold `t` with probability 0.99:

\[
P(\text{all 5 fast})=0.99^5\approx0.951
\]

That means the probability that **at least one branch exceeds the threshold** is roughly 4.9%. **Independence** is an illustrative assumption; in reality branches can slow down together due to shared DBs, networks, or deployments.

### Never Average Percentiles

The `p95` of two different pods **cannot be added and divided by 2** to obtain the true cluster-wide p95. Percentiles depend on **the entire distribution and sample counts**, not a linear average. Combine histograms/distributions or underlying samples first, then compute the quantile at the right scope.

**Never silently drop timed-out/failed requests from all latency charts.** If only successful requests are measured, p99 can appear to "improve" simply because slow requests timed out and vanished from the sample. View latency **together with timeout rate, error rate, and SLOs**.

## 5. Request Throughput Differs from Byte Throughput

A server might handle 10,000 requests/s when each response is only 200 bytes, yet far fewer when each response is a 10 MB file.

| Metric | Example | Unit |
|---|---|---|
| HTTP request throughput | `1500 req/s` | requests/s |
| Response data throughput | `80 MB/s` | MB/s or MiB/s, state explicitly |
| Upload throughput | `25 MB/s` | bytes received/s |
| Application operation throughput | `400 orders/s` | business operations/s |
| Queue/worker throughput | `50 jobs/s` | jobs/s |

**GET status endpoint RPS does not equal worker jobs/s.** One job may be polled 20 times; 20 GET status requests are not 20 processed jobs.

### Calculating Bytes/s

Suppose a client downloads a full 100 MiB over HTTP in 5 seconds:

\[
\text{average transfer rate}=\frac{100\ \text{MiB}}{5\ \text{s}}
=20\ \text{MiB/s}
\]

This is the rate **measured at the client over the body scope**; it does not directly reflect total server bandwidth or useful JSON parsing speed.

### Compressed Responses and Measured Size

`Content-Encoding: gzip` can shrink **wire bytes**, yet the client still must decompress and may spend CPU. When reporting transfer rates, distinguish:

- Bytes **transmitted on the wire** (potentially compressed);
- Bytes **after decoding content encoding**;
- Bytes actually consumed by the application;
- TCP/TLS/QUIC/HTTP framing overhead, which is not necessarily included in tool measurements.

Do not mix or add these byte categories into one number when optimizing bandwidth, CPU, and latency.

## 6. Where Is "Concurrent" Being Counted?

Concurrency is **the number of unfinished requests/tasks at a point in time** within a boundary. Boundaries, however, can differ:

- **Client in-flight HTTP calls:** dispatched and not yet complete (may include waiting on connection pools).
- **Gateway in-flight requests:** received by the gateway, complete response not yet sent.
- **Application active handlers:** handlers currently executing; does not necessarily count requests queued before the handler.
- **Downstream in-flight calls:** HTTP calls currently open to a specific DB/service.
- **Database active queries:** queries executing or waiting on locks.
- **Worker active jobs:** jobs currently running, distinct from HTTP requests.

Hence a dashboard showing **`active_handlers=100`** does not prove only 100 HTTP requests are in the system if 2,000 more are queued in front of handlers.

### Concurrency, Users, Connections, and Threads Are Distinct

| Count | Must Not Be Equated With |
|---|---|
| 1,000 logged-in users | 1,000 running requests |
| 100 TCP connections | 100 executing requests |
| 500 active HTTP/2 streams | 500 OS threads |
| 20 Java worker threads | Max 20 client HTTP requests waiting across the whole cluster |
| 300 queued requests | 300 requests consuming CPU |

In Java, a request might **not hold a dedicated thread** if the server uses async/nonblocking I/O. Conversely, a blocking handler ties up a thread while waiting downstream. You must know the implementation before inferring capacity from thread counts.

## 7. How HTTP/1.1, HTTP/2, and HTTP/3 Affect Concurrency

### HTTP/1.1

HTTP/1.1 enables **connection reuse** (persistent connections) to avoid repeated TCP/TLS setup costs. However, in many common clients and servers, one HTTP/1.1 connection carries only one request awaiting a response at a time; HTTP/1.1 pipelining exists in the spec, yet real-world deployment is limited and suffers from response-ordering head-of-line issues.

If a client needs many concurrent requests, it can open **multiple TCP connections** to the same origin, subject to connection pool limits and connection overhead.

### HTTP/2

HTTP/2 enables **multiple concurrent streams over a single TCP/TLS connection** via multiplexing. However, there are:

- `SETTINGS_MAX_CONCURRENT_STREAMS`;
- Stream- and connection-level flow control;
- Server/proxy resource caps;
- A shared TCP connection that can suffer packet-loss/transport head-of-line effects.

**One HTTP/2 TCP connection does not mean concurrency = 1.** Conversely, opening 10,000 streams does not mean the server can execute 10,000 CPU-heavy requests simultaneously.

### HTTP/3

HTTP/3 uses QUIC/UDP with streams, reducing certain forms of inter-stream transport head-of-line blocking compared to HTTP/2 over TCP; however, stream limits, flow control, CPU, congestion control, and origin capacity still apply. Switching from HTTP/2 to HTTP/3 **does not automatically make the database faster**.

### Client Connection Pools and Queues

Even when the server is not overloaded, an HTTP client can wait for a **connection/stream slot**. If you only measure server handler latency, this wait is invisible. When tuning pools, measure:

- Pool acquisition wait;
- Active/idle connections and streams;
- Connection reuse rate;
- DNS/connect/TLS time;
- Server in-flight, DB wait, and 5xx/timeouts.

**Increasing pool size** can shift the bottleneck from the client to the server/DB, worsening tail latency and error rates.

## 8. Little's Law: Linking Throughput, Latency, and In-Flight Count

In a stable system with a consistent measurement boundary, **Little's Law** states:

\[
L=\lambda W
\]

Where:

- `L`: **average number of tasks/requests present in the system** (including queued and executing, within the chosen boundary);
- `λ`: long-term **completion rate** (or arrival rate in steady state with no lost requests);
- `W`: average time a task/request spends inside **that exact system**.

Example:

\[
\lambda=500\ \text{req/s},\quad
W=0.2\ \text{s}
\Rightarrow L=100\ \text{requests}.
\]

If throughput remains 500 requests/s while average latency climbs to 0.8 s:

\[
L=500\times0.8=400\ \text{requests}.
\]

That means **average in-flight requests quadruple** under steady state and the same measurement scope.

### Conditions for Applying the Formula Correctly

- The system must be observed over a long enough window in **steady state** (not unbounded queue growth).
- Arrival/throughput, in-flight count, and latency must share **the same boundary**: never divide CDN RPS by server-handler latency and claim it equals client in-flight count.
- `W` in Little's Law is the **mean**, **not p95/p99**.
- For timed-out, cancelled, or rejected requests, clearly define "leaving the system" and the sample set so all three quantities stay consistent.
- During rapid queue growth, instantaneous `arrival rate > completion rate`; applying steady-state equations as instantaneous identities will be wrong.
- The formula is an **observed relationship**, not a rule that "raising concurrency 10x automatically raises throughput 10x".

### An Estimation Table Using Little's Law

| Steady Throughput | Mean Latency | Approx. Mean In-Flight |
|---:|---:|---:|
| 100 req/s | 50 ms | 5 |
| 100 req/s | 500 ms | 50 |
| 500 req/s | 200 ms | 100 |
| 800 req/s | 250 ms | 200 |
| 1,000 req/s | 800 ms | 800 |

The table does not claim 800 concurrent requests is a **good** configuration. It merely describes an observable state if the system actually sustains the stated throughput and latency.

## 9. Queueing: Why Approaching Capacity Makes Latency Spike

Imagine a service counter with an average capacity of **100 requests/s**. At 30 requests/s, queues stay small; at 99/s, even a minor burst or service-time variance can make the queue swell. Sustaining over 100/s without admission control makes backlog grow continuously.

A simple **M/M/1** model (Poisson arrivals, exponential service times, single server, unbounded queue, steady state, `λ<μ`) gives:

\[
\rho=\frac{\lambda}{\mu},\qquad
W=\frac{1}{\mu-\lambda}.
\]

If serving capacity `μ=100 req/s`:

| Arrival Rate `λ` | Utilization `ρ` | Mean Response Time `W` in M/M/1 |
|---:|---:|---:|
| 20/s | 20% | 12.5 ms |
| 60/s | 60% | 25 ms |
| 80/s | 80% | 50 ms |
| 90/s | 90% | 100 ms |
| 95/s | 95% | 200 ms |
| 99/s | 99% | 1,000 ms |

**This is purely a mathematical model with specific assumptions**, not an exact predictor for a Java HTTP server or PostgreSQL. Real workloads involve multiple servers, non-exponential service distributions, locks, caches, retries, non-Poisson traffic, load shedding, and hard limits.

The qualitative lesson still holds: **near capacity, variance and queue wait can drive tail latency up sharply before throughput rises noticeably**.

### Service Time Differs from Response Time

`Service time` is the time a resource spends actively serving a job in the model; `response time` can consist of **queue wait + service time**. A handler taking 20 ms of CPU after queueing 500 ms yields client latency ≥520 ms (excluding network).

Do not "optimize JSON serialization from 5 ms down to 3 ms" and declare the API fast when most requests wait 700 ms for a DB connection.

## 10. Reading Throughput and Latency Curves Together

Three load regimes commonly appear as offered load increases:

| Regime | Offered Load | Completed Throughput | Latency / Errors |
|---|---|---|---|
| **Under capacity** | Rises from low to moderate | Rises proportionally | Generally stable |
| **Near saturation** | Continues rising | Slows down, nears plateau | Queueing, p95/p99 climb |
| **Overload** | Exceeds capacity | Plateaus or drops | 429/503/504, timeouts, resets, backlog |

**Offered load** is the work **the load source tries to send**; **completed throughput** is what the service actually finishes. Under overload, those two numbers diverge sharply.

Example **hypothetical data** (not benchmark output):

| Offered RPS | Completed RPS | p95 Latency | Error Rate |
|---:|---:|---:|---:|
| 100 | 100 | 45 ms | 0% |
| 300 | 299 | 60 ms | 0.3% |
| 500 | 497 | 110 ms | 0.6% |
| 650 | 590 | 680 ms | 9.2% |
| 800 | 575 | 1,800 ms | 28.1% |

Never conclude a system "handles 800 RPS" simply because a tool **sent** 800 RPS. When setting SLOs, usable capacity must meet **latency, error rate, and resource headroom** under representative load shapes.

## 11. Caching, Compression, Content Negotiation, and Redirects Alter Both Latency and Throughput

HTTP provides multiple ways to cut origin calls or shrink transferred data. Each mechanism optimizes a different cost.

### Cache Hits Reduce Origin Work

```text
Client ──GET──> CDN/cache ──?──> Origin
                  │
             fresh hit
                  │
Client <──200──────┘
```

When a response is validly reusable per `Cache-Control`, `Vary`, and cache key, a CDN/browser can serve from cache without hitting the origin. Then:

- **Client latency** can drop;
- **Origin RPS** can drop sharply;
- **Edge RPS** stays high, or even rises thanks to caching;
- Overall throughput at the edge **does not equal** origin capacity;
- Cache misses and revalidations have a different latency distribution from cache hits.

Therefore, when comparing before/after enabling a CDN, separate **cache hit rate, origin request rate, and client-perceived latency**. Do not cite low origin RPS as proof of few users.

### Conditional GET and `304 Not Modified`

```http
GET /products/SKU-42 HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v17"
Accept: application/json
```

If the representation has not changed, the server may return `304 Not Modified` with no new body. It cuts **response bytes**, yet the request still travels to whatever validates the ETag (or a suitable cache). Do not treat `304` as an error because it lacks a JSON body.

A `304` can save bandwidth while still generating origin work if the server runs expensive queries to compute the ETag; measure the actual implementation.

### Content Negotiation and Compression

- `Accept: application/json` vs. `Accept: text/csv` can produce representations of very different sizes and costs.
- `Accept-Encoding: gzip, br` can shrink transmitted bytes at the expense of compression and decompression CPU.
- `Content-Type` dictates body parsing; XML/JSON/binary have different processing costs.
- `Transfer-Encoding: chunked` in HTTP/1.1 is framing, **not compression**.
- HTTP/2 and HTTP/3 use their own framing, so do not assume `Transfer-Encoding: chunked` is required across all versions.

If a 10 MB JSON response compresses down to 1 MB, **lower wire throughput** does not mean the service runs faster if serialization, compression, or client parsing becomes the bottleneck.

### Redirect Chains

```text
GET /products      → 301 /v2/products
GET /v2/products   → 307 /region/products
GET /region/products → 200 JSON
```

One user action can trigger **3 HTTP requests**. Distinguish:

- **HTTP RPS** counts each redirect exchange;
- **User operation throughput** counts one logical operation;
- **Total client latency** spans redirects, network, and final body;
- **Per-attempt request timeout** is not automatically an end-to-end deadline across the chain.

Measure `num_redirects` and final URL with HTTP tools. When a redirect crosses origins, never forward credentials/tokens unless permitted.

## 12. Timeouts, Cancellations, and Retries Distort Performance Observations

Under rising load, callers can time out due to queues and tail latency. Never classify these failures as **an HTTP response status** if the client never received a status from the server.

| Signal | Category | Accurate Meaning |
|---|---|---|
| Java `HttpTimeoutException` | Client/local exception | Client did not receive complete result within request timeout |
| Fetch `AbortError`/`TimeoutError` | Caller abort or signal timeout | Caller stopped waiting; server may still be running |
| `curl exit 28` | Tool timeout | Not automatically HTTP 408/504 |
| HTTP `408 Request Timeout` | Server/proxy response | Server did not receive the complete request message in time |
| HTTP `429 Too Many Requests` | HTTP response | Rate-limit/admission policy, possibly with Retry-After |
| HTTP `503 Service Unavailable` | HTTP response | Temporarily unavailable/overloaded/maintenance per semantics |
| HTTP `504 Gateway Timeout` | HTTP response | Gateway/proxy did not receive a required upstream response in time |
| `200 OK` then truncated/reset body | Status arrived, incomplete response | Never count the transfer as successful just because headers arrived |

### Retries Amplify Offered Load

A user sends one GET. If the client retries twice and the gateway retries upstream twice, the backend can see several times more requests than the original operation. In bad scenarios, retries **amplify traffic** at the exact component already overloaded.

Use:

- A shared **overall deadline** for the operation;
- Maximum attempt count and a **retry budget**;
- Exponential backoff + jitter;
- Circuit breakers / admission control to prevent storms;
- No blind retries on `POST` with side effects without an idempotency contract.

### Cancellation Does Not Automatically Free the Server Immediately

A Java client calling `future.cancel(true)` or browser calling `controller.abort()` stops waiting, yet a server running a DB query might not detect cancellation immediately or stop work cleanly. Thus **client in-flight** drops immediately while **server active work** stays high. Measure **both sides** and manage resource cleanup.

### Timeouts Can Make p99 Look Misleadingly "Better"

Suppose before tightening timeouts there were 1,000 requests including several 4-second responses. After lowering the timeout to 1 second, those slow requests drop out of a histogram tracking **only successful requests**. Successful p99 may drop, while timeout rates surge and many operations fail.

Never claim optimization success from **survivor** p99 alone. Report simultaneously:

- p50/p95/p99 of observed samples;
- Success, timeout, and 429/503/504 counts;
- Offered rate and completed rate;
- In-flight / queue depth;
- Explicitly state whether **timed-out/cancelled requests are included in latency samples**.

## 13. Backpressure, Admission Control, and Concurrency Limits

When a system saturates, accepting unbounded additional requests can slow everything down further. **Backpressure and admission control** bound open work.

One design:

```text
Incoming request
    |
    v
Check route/tenant quota & concurrency permit
    |
    +-- Insufficient permit --> 429 or 503 per policy
    |
    +-- Permit acquired --> execute with deadline
                         |
                    release permit
                         |
                    HTTP response
```

### Semaphores and Bounded Queues

Capping **8 working handlers** can be implemented with `Semaphore(8)`; when slots are full, return `429` or `503` per contract instead of queueing indefinitely.

Keep in mind:

- Limiting active handlers **does not automatically bound** requests queued in the web server executor or connection pool upstream of it.
- A semaphore only bounds the section it wraps; DB pools, CPU, and network have their own caps.
- Releasing a permit only on the success branch while forgetting `finally` will steadily leak capacity.
- A `ThreadPoolExecutor` with an unbounded queue can accept infinite tasks before ever hitting a handler semaphore.
- HTTP/2 stream limits and application concurrency limits operate at different layers.
- Balance fairness across tenants, priorities, and request costs.

### When to Return 429 vs. 503?

- **`429 Too Many Requests`:** appropriate when exceeding a caller/tenant/resource **quota or rate limit**.
- **`503 Service Unavailable`:** appropriate when the service temporarily lacks capacity, is overloaded, or is under maintenance.
- `Retry-After` may be included when the contract and situation fit; it is not a cure-all for infinite retries.
- Gateway timeout `504` **differs** from the origin rejecting admission before calling downstream.

Never return a fake `200 OK` when a request was not actually processed; that corrupts success metrics and triggers application bugs.

## 14. SLOs: "Fast" Must Specify Thresholds and Population

An illustrative SLO for `GET /catalog/items`:

> Over a 28-day window, at least 99% of valid HTTP requests complete successfully with edge latency of at most 300 ms, under an explicit measurement definition.

This requires specifying:

- **Measurement unit:** requests, not "users";
- **Population:** endpoints, tenants, regions, included statuses;
- **Boundary:** edge receives request → full body sent, or client received/parsed;
- **Success criteria:** HTTP 2xx/3xx? `304`? business state?;
- **Deadline:** which clock measures the 300 ms;
- **Error budget:** how non-compliant requests are accounted for;
- **Measurement period:** daily, weekly, 28 days;
- **Synthetic vs. real traffic:** whether lab benchmarks represent production.

### "99% Fast" Differs from "p99 Over One Sample Set"

If an SLO defines valid requests as **successful and ≤300 ms**, a request timing out at 301 ms usually misses the SLO. Measuring only p99 latency among **successful responses** omits failed requests. Therefore a **good events / total eligible events** metric generally reflects SLO compliance more clearly than a standalone percentile.

### Interpreting p95/p99 with Small Sample Counts

Among 100 requests, nearest-rank p99 is around the 99th sorted value. A single outlier can swing p99 wildly. Comparing p99 across windows of only dozens of samples is unstable. Inspect **sample count, histogram bucket resolution, and confidence** before acting.

## 15. Instrumentation: Measuring at Exact Client, Gateway, and Server Boundaries

An illustrative trace:

```text
Client total                     340 ms
├─ connection acquisition         30 ms
├─ DNS/TCP/TLS                     45 ms
├─ request upload                  5 ms
├─ gateway wait + upstream       200 ms
│  ├─ gateway queue               20 ms
│  ├─ application handler        160 ms
│  │  ├─ DB                        95 ms
│  │  ├─ downstream HTTP           40 ms
│  │  └─ local compute             25 ms
│  └─ other overhead              20 ms
├─ response body read             35 ms
└─ parse/validate                 25 ms
```

This is a **hypothetical non-overlapping breakdown for illustration**; real traces contain nested and concurrent spans, so **never blindly add every span duration**. The 95 ms DB span is already **inside** the 160 ms handler, not added on top of the 340 ms total.

### Metrics Worth Collecting

| Category | Metric | Why It Is Needed |
|---|---|---|
| Traffic | `http_requests_started_total` | Inbound demand |
| Traffic | `http_requests_completed_total` | Completed flow |
| Errors | `http_responses_by_status` | Separate 2xx/3xx/4xx/5xx |
| Errors | `caller_timeouts_total` | Requests receiving no timely response |
| Errors | `body_incomplete_total` | Status arrived without complete body |
| Latency | `http_request_duration_seconds` (histogram) | p50/p95/p99 and distribution |
| Latency | `gateway_queue_duration_seconds` | Queueing load before handler |
| Latency | `db_pool_wait_seconds` | Waiting for DB connections |
| Concurrency | `http_in_flight_requests` | Active requests inside boundary |
| Concurrency | `executor_queue_depth` | Backlog awaiting a handler |
| Capacity | `cpu_utilization`, `gc_pause` | CPU/GC saturation |
| Capacity | `db_pool_active`, `db_pool_waiters` | Is the DB the bottleneck? |
| Network | `response_body_bytes`, `network_errors` | Bandwidth, incomplete transfers |
| Retries | `attempts_per_operation` | Retry amplification |
| Cache | `cache_hits_total`/`cache_misses_total` | Edge vs. origin workload |

### Disciplined Labeling

Appropriate time-series labels include **route template** (`/items/{id}`), method, status class, service, and cluster. **Never put user IDs, request IDs, or full URLs with query strings** into histogram labels because unbounded cardinality will overload the metrics backend.

Use dedicated correlation IDs in traces and logs. Never log raw `Authorization`, cookies, tokens, card numbers, or sensitive payloads in the name of observability.

### Example Distinguishing Edge and Origin

```text
Edge:
  requests/s = 5000
  cache_hit_rate = 80%

Origin:
  requests/s ≈ 1000 (if cache hits eliminate origin calls)
```

This is only an estimate assuming each cache miss hits the origin once with no revalidation, retries, prefetching, or coalescing. Always measure **actual request counts at both layers**, rather than deriving origin load from hit rate alone.

## 16. Closed-Loop vs. Open-Loop Load Testing

Two load-generation approaches can yield very different conclusions.

### Closed-Loop: Client Waits for Completion Before Sending Again

```text
Client A: SEND → WAIT RESPONSE → THINK/DELAY → SEND next
Client B: SEND → WAIT RESPONSE → THINK/DELAY → SEND next
...
```

With `N` concurrent client workers where each starts a new request only **after the previous one completes**, a slowing system causes **the arrival rate to drop automatically** because workers are stuck waiting.

Under simple steady-state conditions with `N` workers, think time `Z`, and average response time `R`:

\[
X \approx \frac{N}{R+Z}
\]

This is an interactive steady-state relationship within the same boundary; if `Z=0` and `N=20`, when latency climbs from 0.1 s to 1 s, generator throughput can fall from ~200 to ~20 requests/s.

This can **mask overload**: the slower the server gets, the less traffic the tool sends.

### Open-Loop: Target Arrival Rate Independent of Completion

```text
Scheduler: 100 requests/s
t=0ms SEND
t=10ms SEND
t=20ms SEND
...
Even if previous requests have not finished
```

Open-loop testing helps simulate external arrival rates that **do not slow down when the service slows down**. However, the generator must enforce **bounded in-flight/queues** and a clear policy when it falls behind schedule; otherwise the load generator itself saturates and invalidates results.

### Coordinated Omission

**Coordinated omission** occurs when a load generator **stops or slows sending samples precisely during service stalls**, causing those stall periods to be underrepresented in the latency distribution relative to the intended arrival schedule.

For example, a closed-loop worker intends to "send one request every 100 ms", yet waits 3 seconds for a response before sending the next. During that 3-second stall, many scheduled arrivals were **never launched**, so the histogram records only one 3-second sample instead of the delay experienced by users arriving on schedule.

Do not say all closed-loop tests are wrong: they accurately model **interactive clients that wait before acting again**. If an SLO models independent arrivals, use an appropriate workload model and report **scheduled rate, achieved rate, dropped launches, in-flight count, and latency**.

## 17. Reproducible and Safe Benchmarking Process

Never load-test public APIs or production systems without explicit authorization. Use **localhost or authorized staging**, capping rate, duration, data scope, and concurrency. You do not need to DDoS or crash a service to observe queueing.

A controlled process:

1. **Define the target:** e.g., measure `GET /work` returning 1 KiB with no side effects.
2. **Define the boundary:** client total elapsed including full body, server active handlers, and 503s.
3. **Bounded warm-up:** let JIT, caches, and connection pools stabilize without mixing warm-up samples into the main run.
4. **Keep the environment consistent:** same host/network/CPU caps, Java version, HTTP version, and response size.
5. **Choose small load steps:** e.g., 1, 2, 4, 8, 12 client workers, each batch capped to dozens of requests.
6. **Measure completed throughput, p50/p95/p99, error rate, and active/queue counts**, not just total script runtime.
7. **Repeat runs**, recording timestamps and sample sizes; avoid trusting a single run skewed by background OS updates.
8. **Stop immediately** upon signs of service/host impact, rate limits, resource exhaustion, or exceeding authorized scope.
9. **Vary HTTP version, response size, or cache hits** only when the environment allows fair comparison.
10. **Document model limits:** loopback/localhost does not represent Internet latency, TLS, CDNs, or millions of users.

### Optimize One Bottleneck at a Time

If DB pool wait is high while CPU is idle, adding CPU will not necessarily help. If the client connection pool waits long while the server is healthy, review HTTP transport settings. If bandwidth saturates on huge JSON bodies, evaluate pagination, compression, or caching. Form a **measurable hypothesis**, change one factor, and re-measure.

## 18. `curl`: Measuring DNS, Connect, TLS, TTFB, and Total Time

`curl` prints **cumulative timestamps from the start of curl's transfer** via `--write-out`:

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 5 \
  --output /dev/null \
  --write-out 'http=%{http_code} exit=%{exitcode}\nlookup=%{time_namelookup}s\nconnect=%{time_connect}s\ntls=%{time_appconnect}s\npretransfer=%{time_pretransfer}s\nttfb=%{time_starttransfer}s\ntotal=%{time_total}s\nbytes=%{size_download} speed=%{speed_download}B/s redirects=%{num_redirects}\n' \
  'http://127.0.0.1:8097/work?delayMs=200&bytes=1024'
```

On **Windows PowerShell**, use `curl.exe` instead of the `curl` alias which may point to `Invoke-WebRequest`; discard output with `--output NUL`. In Bash, `/dev/null` discards output. Supported `--write-out` variables depend on the curl version; consult your curl manpage if a variable is missing.

### Reading the Variables Correctly

| curl Variable | How to Read It |
|---|---|
| `time_namelookup` | Time until name resolution completed |
| `time_connect` | Time until connection to remote completed |
| `time_appconnect` | Time until TLS/SSL handshake completed, if applicable |
| `time_pretransfer` | Time until transfer was ready to begin |
| `time_starttransfer` | Time until first byte of response arrived; often used close to TTFB in curl measurements |
| `time_total` | Total transfer duration as measured by curl |
| `size_download` | Downloaded body bytes reported by curl |
| `speed_download` | Average download speed reported by curl |
| `http_code` | Final HTTP status if a response arrived |
| `exitcode` | curl's exit code, **not the HTTP status** |
| `num_redirects` | Number of redirects curl actually followed |

These `time_...` values are **cumulative milestones**, not separate phases to add together. For example, to estimate `TTFB → total`, subtract `time_total - time_starttransfer`, never add `time_starttransfer + time_total`.

### High TTFB Can Have Many Causes

If `time_starttransfer=0.800s`, the request may be slow due to:

- DNS/connect/TLS;
- Proxy queue/connection acquisition;
- Backend CPU/DB/locks;
- Cache miss;
- Network RTT across hops;
- Server not flushing headers yet;
- Redirect chains (depending on how curl variables report them).

**Never jump to "DB took 800 ms" from curl alone.** Combine client timings with gateway access logs, server handler spans, and DB metrics.

### One `curl` Request Is Not a Load Test

Repeating a curl command a few times yields only a **single-client latency sample**. It does not simulate thousands of arrival streams or real concurrency. `curl --parallel` can run multiple transfers in one invocation, but `--parallel-max` and target scope must be kept within authorized bounds; the next section uses a worker-bounded Java client for clarity.

## 19. Java 17 HttpServer: Measuring Active Requests and Limiting Concurrency

To observe real numbers locally, build a small HTTP server bound strictly to `127.0.0.1:8097`. The server provides:

- `GET /work?delayMs=200&bytes=1024`: simulates 200 ms of work and returns a 1 KiB body.
- `GET /metrics`: counts started, succeeded, rejected, failed, active, and peak active requests.
- Caps **8 active work handlers** using a `Semaphore`; when no slot is free, returns `503` per the **test policy** instead of waiting indefinitely.
- `GET /`: a tiny HTML page allowing same-origin JavaScript Fetch runs in DevTools.

The demo has no business side effects and needs no Internet access. Save as `HttpPerformanceDemo.java` (JDK 17+):

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class HttpPerformanceDemo {
    private static final Semaphore WORK_SLOTS = new Semaphore(8);
    private static final AtomicInteger ACTIVE = new AtomicInteger();
    private static final AtomicInteger PEAK_ACTIVE = new AtomicInteger();

    private static final LongAdder STARTED = new LongAdder();
    private static final LongAdder SUCCEEDED = new LongAdder();
    private static final LongAdder REJECTED = new LongAdder();
    private static final LongAdder FAILED = new LongAdder();
    private static final LongAdder SUCCESS_NANOS = new LongAdder();

    private static long parameter(
            URI uri, String name, long fallback) {
        String query = uri.getRawQuery();
        if (query == null) return fallback;

        for (String pair : query.split("&")) {
            String[] parts = pair.split("=", 2);
            if (parts.length == 2 && name.equals(parts[0])) {
                return Long.parseLong(parts[1]);
            }
        }
        return fallback;
    }

    private static void write(
            HttpExchange exchange,
            int status,
            String contentType,
            byte[] body) throws IOException {
        exchange.getResponseHeaders().set(
            "Content-Type", contentType
        );
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );
        exchange.sendResponseHeaders(status, body.length);

        try (var stream = exchange.getResponseBody()) {
            stream.write(body);
        }
    }

    private static void sendText(
            HttpExchange x, int status, String text)
            throws IOException {
        write(x, status, "text/plain; charset=utf-8",
            text.getBytes(StandardCharsets.UTF_8));
    }

    private static void work(HttpExchange x) {
        STARTED.increment();
        long startedAt = System.nanoTime();
        boolean acquired = false;

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                sendText(x, 405, "GET required");
                return;
            }

            final long delayMs;
            final long bytes;

            try {
                delayMs = parameter(
                    x.getRequestURI(), "delayMs", 200
                );
                bytes = parameter(
                    x.getRequestURI(), "bytes", 1024
                );
            } catch (NumberFormatException badValue) {
                sendText(x, 400, "Invalid query integer");
                return;
            }

            if (delayMs < 0 || delayMs > 2000
                    || bytes < 1 || bytes > 8192) {
                sendText(x, 400, "Out of range");
                return;
            }

            acquired = WORK_SLOTS.tryAcquire();
            if (!acquired) {
                REJECTED.increment();
                x.getResponseHeaders().set(
                    "Retry-After", "1"
                );
                sendText(x, 503, "No active work slot");
                return;
            }

            int current = ACTIVE.incrementAndGet();
            PEAK_ACTIVE.accumulateAndGet(current, Math::max);

            // Simulated "work": sleeping uses minimal CPU,
            // unlike a CPU-bound workload.
            Thread.sleep(delayMs);

            byte[] body = new byte[(int) bytes];
            Arrays.fill(body, (byte) 'x');
            write(x, 200, "application/octet-stream", body);

            // Completing the transport write does not guarantee the
            // final client read/validated it, though server write succeeded.
            SUCCESS_NANOS.add(
                System.nanoTime() - startedAt
            );
            SUCCEEDED.increment();

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            FAILED.increment();
            try {
                sendText(x, 503, "Work interrupted");
            } catch (IOException ignored) {
                // Client may have disconnected.
            }
        } catch (IOException e) {
            FAILED.increment();
            System.err.println(
                "HTTP write failed: "
                + e.getClass().getSimpleName()
            );
        } finally {
            if (acquired) {
                ACTIVE.decrementAndGet();
                WORK_SLOTS.release();
            }
            x.close();
        }
    }

    private static void metrics(HttpExchange x)
            throws IOException {
        if (!"GET".equals(x.getRequestMethod())) {
            sendText(x, 405, "GET required");
            return;
        }

        long success = SUCCEEDED.sum();
        double avgMs = success == 0
            ? 0.0
            : (SUCCESS_NANOS.sum() / 1_000_000.0) / success;

        String body = "{"
            + "\"started\":" + STARTED.sum() + ","
            + "\"succeeded\":" + success + ","
            + "\"rejected\":" + REJECTED.sum() + ","
            + "\"failed\":" + FAILED.sum() + ","
            + "\"active\":" + ACTIVE.get() + ","
            + "\"peakActive\":" + PEAK_ACTIVE.get() + ","
            + "\"avgServerHandlerMs\":"
            + String.format(Locale.ROOT, "%.3f", avgMs)
            + "}";

        write(x, 200, "application/json",
            body.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args)
            throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8097), 0
        );

        server.createContext("/work", HttpPerformanceDemo::work);

        server.createContext("/metrics", exchange -> {
            try {
                metrics(exchange);
            } finally {
                exchange.close();
            }
        });

        server.createContext("/", exchange -> {
            try {
                if (!"/".equals(
                        exchange.getRequestURI().getPath())) {
                    sendText(exchange, 404, "Not found");
                    return;
                }

                String html = "<!doctype html>"
                    + "<meta charset='utf-8'>"
                    + "<title>HTTP performance demo</title>"
                    + "<h1>HTTP Performance Demo</h1>"
                    + "<p>Open DevTools Console to run "
                    + "the Fetch example.</p>";

                write(exchange, 200,
                    "text/html; charset=utf-8",
                    html.getBytes(StandardCharsets.UTF_8));
            } finally {
                exchange.close();
            }
        });

        // For demo purposes; fixed thread pool has an executor
        // queue unbounded by workload policy.
        server.setExecutor(Executors.newFixedThreadPool(16));
        server.start();
        System.out.println(
            "Demo on http://127.0.0.1:8097/"
        );
        // Stop with Ctrl+C.
    }
}
```

### Running the Server

In terminal A:

```bash
java --add-modules jdk.httpserver HttpPerformanceDemo.java
```

In terminal B:

```bash
curl --silent --show-error \
  'http://127.0.0.1:8097/work?delayMs=200&bytes=1024' \
  --output /dev/null \
  --write-out 'status=%{http_code} total=%{time_total}s bytes=%{size_download}\n'

curl --silent --show-error \
  'http://127.0.0.1:8097/metrics'
```

**Expectation:** one GET `/work` includes about 200 ms of server sleep plus network/queue/transfer overhead. `/metrics` reports counters and peakActive. Client total is not guaranteed to be exactly 200 ms; thread scheduling and host load also vary it.

### Two Important Limitations of the Demo

1. `ACTIVE` counts only requests that **acquired `WORK_SLOTS` and entered the work section**. It **excludes** requests waiting in the web server executor, socket accept backlog, client connection pool, or network. Thus `peakActive≤8` does not prove total system-wide in-flight requests ≤8.
2. `Executors.newFixedThreadPool(16)` has an unbounded executor queue for waiting tasks; under high load, requests can queue **before reaching the semaphore** and still be delayed. Production needs bounded queues and admission at the right layers.

Also:

- The server uses the JDK HTTP server for illustration; there is no TLS, CDN, or DB.
- `Thread.sleep` simulates a **waiting workload**, not 200 ms of CPU work. Results do not predict capacity for JSON serialization, crypto, or real queries.
- `avgServerHandlerMs` averages only `/work` calls whose server write succeeded without throwing, **has no p95/p99**, and omits client pool wait; never use it as a client SLO.
- `started` can differ from `succeeded + rejected + failed` while requests remain active, or when validation/405 errors occur (which do not increment the other three counters). Define counters unambiguously.
- The server has no auth or rate limiting and must not be exposed beyond loopback. Do not put this code into production.
- `Retry-After: 1` on `503` is a demo policy; clients must never retry indefinitely.

## 20. Java 17 HttpClient: Testing 40 Requests with 1–8 Workers

This is a **small, bounded, side-effect-free load test**. The client uses one `HttpClient` and a thread pool with a chosen worker count; each worker handles one HTTP request at a time. `/work` runs on loopback as above.

Save `BoundedHttpLoadDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class BoundedHttpLoadDemo {
    private record Result(
        int status, long elapsedNanos,
        int bodyBytes, String error
    ) {
        boolean successful() {
            return error == null
                && status == 200
                && bodyBytes == 1024;
        }
    }

    static double percentileMs(
            List<Long> sortedSamples, double q) {
        if (sortedSamples.isEmpty()) return Double.NaN;

        int index = Math.max(0,
            (int) Math.ceil(q * sortedSamples.size()) - 1
        );
        return sortedSamples.get(index) / 1_000_000.0;
    }

    public static void main(String[] args)
            throws Exception {
        int workers = args.length == 0
            ? 4
            : Integer.parseInt(args[0]);

        if (workers < 1 || workers > 8) {
            throw new IllegalArgumentException(
                "Worker count must be 1..8"
            );
        }

        final int totalRequests = 40;
        final URI endpoint = URI.create(
            "http://127.0.0.1:8097/work?delayMs=200&bytes=1024"
        );

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        ExecutorService pool =
            Executors.newFixedThreadPool(workers);
        CountDownLatch startGate = new CountDownLatch(1);
        List<Future<Result>> tasks = new ArrayList<>();

        for (int i = 0; i < totalRequests; i++) {
            Callable<Result> task = () -> {
                startGate.await();
                long started = System.nanoTime();

                HttpRequest request = HttpRequest.newBuilder()
                    .uri(endpoint)
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();

                try {
                    HttpResponse<byte[]> response =
                        client.send(
                            request,
                            HttpResponse.BodyHandlers.ofByteArray()
                        );

                    return new Result(
                        response.statusCode(),
                        System.nanoTime() - started,
                        response.body().length,
                        null
                    );
                } catch (IOException e) {
                    return new Result(
                        0,
                        System.nanoTime() - started,
                        0,
                        e.getClass().getSimpleName()
                    );
                }
            };

            tasks.add(pool.submit(task));
        }

        long runStarted = System.nanoTime();
        startGate.countDown();

        List<Result> results = new ArrayList<>();
        for (Future<Result> task : tasks) {
            results.add(task.get());
        }

        double elapsedSeconds =
            (System.nanoTime() - runStarted) / 1_000_000_000.0;
        pool.shutdown();

        int successCount = 0;
        int httpResponses = 0;
        int rejected503 = 0;
        int localErrors = 0;
        List<Long> successfulLatencies = new ArrayList<>();

        for (Result result : results) {
            if (result.status() > 0) httpResponses++;
            if (result.status() == 503) rejected503++;
            if (result.error() != null) localErrors++;

            if (result.successful()) {
                successCount++;
                successfulLatencies.add(
                    result.elapsedNanos()
                );
            }
        }

        Collections.sort(successfulLatencies);

        System.out.printf(Locale.ROOT,
            "workers=%d requests=%d elapsed=%.3fs%n",
            workers, totalRequests, elapsedSeconds
        );
        System.out.printf(Locale.ROOT,
            "HTTP-responses/s=%.1f success/s=%.1f%n",
            httpResponses / elapsedSeconds,
            successCount / elapsedSeconds
        );
        System.out.printf(Locale.ROOT,
            "success=%d rejected503=%d localErrors=%d%n",
            successCount, rejected503, localErrors
        );
        System.out.printf(Locale.ROOT,
            "p50=%.1fms p95=%.1fms p99=%.1fms "
                + "(successful only, n=%d)%n",
            percentileMs(successfulLatencies, 0.50),
            percentileMs(successfulLatencies, 0.95),
            percentileMs(successfulLatencies, 0.99),
            successfulLatencies.size()
        );
    }
}
```

### Running with Small Concurrency Levels

Keep the server from Section 19 running. In terminal B:

```bash
java BoundedHttpLoadDemo.java 1
java BoundedHttpLoadDemo.java 2
java BoundedHttpLoadDemo.java 4
java BoundedHttpLoadDemo.java 8
```

Inspect server metrics after each run:

```bash
curl --silent --show-error \
  'http://127.0.0.1:8097/metrics'
```

**Expected observations, not pre-run output:**

- `workers=1`: typically one HTTP request at a time; 40 sleeps of ~200 ms means total runtime exceeds 8 seconds.
- `workers=2`: can reduce total runtime compared to 1 if the server has capacity.
- `workers=4` and `workers=8`: can reach higher completed RPS for this mostly-waiting workload until hitting limits.
- Server `peakActive` cannot exceed 8 due to the semaphore, yet **need not equal `workers`** because of scheduling, connection setup, and timing.
- If the server saturates/runs out of permits, `503` may appear; that is an **admission failure**, not a fast success.

### Crucial Measurement Caveats

**This is a closed-loop test**: at most `workers` Java worker threads execute HTTP calls concurrently. Other tasks wait in the **client ExecutorService queue** for an idle thread.

Thus each `Result`'s `elapsedNanos` measures from when the task **started executing on a worker thread**, **excluding time spent waiting in the client queue**. Meanwhile, overall `elapsedSeconds` covers all 40 tasks. Never label those per-request latencies as "end-user operation latency including client queue".

- `p50/p95/p99` in the code only measure **successful requests with a full 1024-byte body**. Check `503` and local errors separately; do not call this p99 the percentile across all offered requests.
- `HttpClient` can reuse connections; warm-up and connection reuse cause runs to differ.
- Loopback Java HttpServer does not simulate Internet latency, TLS, CDNs, HTTP/2, or HTTP/3.
- A 40-request batch is far too small to establish production p99; real testing requires larger samples and sound statistical methods.
- `CountDownLatch` reduces worker startup skew, but **does not launch all 40 requests simultaneously** when only 1–8 workers exist.
- Never run overlapping client instances unintentionally, and never point the endpoint at a live service without load-test authorization.

## 21. JavaScript Fetch: Measuring Full-Body Latency with Bounded Concurrency

Open `http://127.0.0.1:8097/` in a browser while the Java server from Section 19 is running. That minimal HTML page shares the same origin as `/work`, so the Fetch snippet can run in DevTools Console **without cross-origin CORS issues**.

The code uses **4 JavaScript workers** and at most **24 GET requests** to the localhost endpoint. Each worker sends its next request only **after reading the full body** of the previous one. Never use `setInterval` to pile up hundreds of overlapping requests.

```javascript
async function probeHttpPerformance({
  concurrency = 4,
  totalRequests = 24,
  delayMs = 200
} = {}) {
  if (!Number.isInteger(concurrency) ||
      concurrency < 1 || concurrency > 8 ||
      !Number.isInteger(totalRequests) ||
      totalRequests < 1 || totalRequests > 40 ||
      !Number.isInteger(delayMs) ||
      delayMs < 0 || delayMs > 2000) {
    throw new Error("Probe values outside safe demo limits");
  }

  const url = "/work?delayMs=" + delayMs + "&bytes=1024";
  const measurements = [];
  let next = 0;
  const allStarted = performance.now();

  async function worker() {
    while (true) {
      const index = next++;
      if (index >= totalRequests) return;

      const started = performance.now();
      try {
        const response = await fetch(url, {
          method: "GET",
          cache: "no-store",
          signal: AbortSignal.timeout(3000)
        });

        // Must read full body to count the HTTP exchange as complete.
        const bytes = (await response.arrayBuffer()).byteLength;
        const elapsedMs = performance.now() - started;

        measurements.push({
          index,
          status: response.status,
          bytes,
          latencyMs: elapsedMs,
          success: response.status === 200 && bytes === 1024
        });
      } catch (error) {
        measurements.push({
          index,
          status: null,
          bytes: 0,
          latencyMs: performance.now() - started,
          success: false,
          error: String(error?.name ?? error)
        });
      }
    }
  }

  const workers = Array.from(
    { length: concurrency },
    () => worker()
  );
  await Promise.all(workers);

  const wallSeconds =
    (performance.now() - allStarted) / 1000;

  const success = measurements.filter(r => r.success);
  const responses = measurements.filter(
    r => r.status !== null
  );
  const failures = measurements.length - success.length;

  const latencies = success
    .map(r => r.latencyMs)
    .sort((a, b) => a - b);

  function percentile(q) {
    if (latencies.length === 0) return null;
    const index = Math.max(
      0, Math.ceil(q * latencies.length) - 1
    );
    return Number(latencies[index].toFixed(2));
  }

  const summary = {
    requested: totalRequests,
    concurrency,
    wallSeconds: Number(wallSeconds.toFixed(3)),
    httpResponses: responses.length,
    successes: success.length,
    failures,
    responseRps: Number(
      (responses.length / wallSeconds).toFixed(2)
    ),
    successRps: Number(
      (success.length / wallSeconds).toFixed(2)
    ),
    successfulP50Ms: percentile(0.50),
    successfulP95Ms: percentile(0.95),
    successfulP99Ms: percentile(0.99)
  };

  console.table(summary);
  return { summary, measurements };
}

// Run only on http://127.0.0.1:8097/
await probeHttpPerformance({
  concurrency: 4,
  totalRequests: 24,
  delayMs: 200
});
```

### What the Example Measures

- `latencyMs` spans from before `fetch` until `arrayBuffer()` finishes (or throws); in a browser it can include connection acquisition, network wait, and body read.
- `responseRps` counts attempts receiving an HTTP status and full body upon promise resolution, even if status is `503`; `successRps` counts only `200 + 1024 bytes`.
- `successfulP50Ms`, `successfulP95Ms`, and `successfulP99Ms` apply **only to successful requests**; failure counts are reported separately.
- `performance.now()` measures elapsed time in the browser context and should not be compared directly against server `System.nanoTime()` timestamps.
- `AbortSignal.timeout(3000)` is a caller-side per-request timeout; the server may continue running after the browser times out.

**This is not a production benchmark**: browser DevTools, tab rendering, connection scheduling, and loopback networking differ from real clients. If a tab is backgrounded or JavaScript pauses, timings shift. Never call `probeHttpPerformance` against another endpoint without authorization.

### A Note on p99 from 24 Samples

With only 24 successful samples, nearest-rank p99 picks the last or nearly last value. It is **too unstable** to represent production p99. Use the demo to understand measurement mechanics, not to publish a reliable SLO figure.

## 22. Interpreting Demo Results Question by Question

After running the Java client with 1, 2, 4, and 8 workers and checking `/metrics`, answer each question in turn.

### Question A: Does Increasing Workers Increase Throughput?

With `/work?delayMs=200`, each request mainly **sleeps**. If the server allows up to 8 active tasks with zero overhead, an ideal capacity estimate is:

\[
X_{\mathrm{ideal}}\approx\frac{8}{0.2\ \mathrm{s}}
=40\ \mathrm{requests/s}.
\]

This is **not a guaranteed throughput**: networking, scheduling, metrics, executor queues, and connection pools shift actual results. With 1 worker, the client-limited upper bound is around 5 requests/s (each request ≥0.2 s).

**Do not apply this formula to a CPU-bound service based solely on `Thread.sleep` tests.** If each request burns 200 ms of CPU on 2 cores, capacity and saturation points differ dramatically.

### Question B: What Does `peakActive` Tell Us?

If `peakActive=7`, it proves that at some instant since process start the server had at most 7 **work handlers inside the semaphore**. It does **not** prove there were 7 users, 7 TCP connections, or a mean in-flight count of 7.

To apply Little's Law properly, you need **mean in-flight** within the same boundary as mean latency and throughput; peak alone is not enough.

### Question C: Can `avgServerHandlerMs` Be Smaller Than Client p50?

Yes. The server handler timer starts inside the work method, excluding executor queueing and client/network overhead. Even on localhost, the Java runtime incurs scheduling and connection setup. Client p50 exceeding the server average is normal.

Conversely, the server average could exceed client p50 if the two populations differ (one counting all completed requests, the other only successful requests of one batch), so align population and intervals before concluding.

### Question D: When `503` Appears, Is Higher Throughput Good?

If `503` responses are returned very fast, **HTTP responses/s** can climb by rejecting requests. Yet **successful requests/s** may stagnate while user experience degrades. Always read **success RPS, rejected RPS, errors, and latency** together.

### Question E: What Changes If `bytes=1024` Increases to `bytes=8192`?

The response body grows 8x. Over localhost the difference may look tiny compared to `delayMs=200`, whereas over low-bandwidth networks or high concurrency, total transfer duration and bytes/s can shift significantly. **TTFB does not necessarily scale linearly with body size**.

Try increasing body size in a controlled test and document URL, client, connection reuse, and trial count.

## 23. Synchronous APIs, Long-Running Jobs, and Streaming Have Different Performance Profiles

Not every endpoint should optimize the same latency metric.

| Pattern | What Users Care About | Metrics to Separate |
|---|---|---|
| **Synchronous GET JSON** | Receiving valid data before deadline | Client total, p95/p99, status, bytes |
| **POST resource creation** | Clear confirmation without duplicates | Response latency, idempotency, commit outcome |
| **`202 Accepted` + worker** | Fast acceptance, eventual job completion | Submit latency, queue wait, job completion latency |
| **Polling GET status** | Timely progress at reasonable polling rate | Status RPS, poll latency, freshness, 429s |
| **Long polling** | Timely notification when event arrives | Pending waiters, time-to-notification, max wait |
| **SSE/WebSocket** | Continuous event delivery | Event lag, dropped messages, connection/stream resources |
| **File download** | Complete bytes and file integrity | TTFB, bytes/s, total transfer, integrity |
| **Upload** | Server receives full payload per contract | Upload bytes/s, body time, partial cleanup |

### `202 Accepted` Is Not Job Completion Latency

An API might return `202` after 100 ms while a worker takes 2 minutes to build a report. For that task:

- **Submit HTTP latency:** ~100 ms.
- **Job completion latency:** ~2 minutes per business state.
- **Download latency:** depends on file/network, a separate measurement.

Never collapse these into "request took 2 minutes" or "the whole task finished in 100 ms". Each metric maps to its own SLO.

### Long Polling Has Long Request Latency by Design

A `GET /events?waitMs=15000` returning `204 No Content` after 15 seconds is **not a performance bug** if the API contract intentionally holds the request waiting for events. However, it consumes **pending request slots/connections/streams**, so concurrency and deadlines still need caps. Never compare a long-poll endpoint's p99 dashboard directly against an immediate JSON GET's p99.

## 24. Investigating a "Slow" API from Outside In

A practical workflow when p95 climbs and the cause is unknown:

**Step 1 — Verify the user-visible symptom.** Measure end-to-end with the complete response body, checking timeouts, redirects, and cache status—not server logs alone.

**Step 2 — Define scope.** Which endpoint, status class, region/tenant, response size, HTTP version, and time window? Never lump `GET /small` with `GET /export`.

**Step 3 — Compare offered load vs. completed throughput.** If inbound load rose 40% while completed RPS stayed flat and queue depth rose, suspect saturation.

**Step 4 — Inspect concurrency and queues.** Active handlers, executor queues, DB pool wait, HTTP client pool wait, gateway pending upstream calls, and retry counts.

**Step 5 — Inspect waterfalls/traces.** Is time spent in DNS/connect/TLS, gateway, DB, remote APIs, serialization, compression, or body download?

**Step 6 — Inspect failures.** `429` from quota, `503` from overload, `504` from upstream timeout, `408` from incomplete request, or local client aborts? Separate real statuses from local exceptions.

**Step 7 — Check caching and content negotiation.** Did cache hit rate drop? Did response body size grow? Did `Accept-Encoding` change? Did a new redirect chain appear?

**Step 8 — Form a testable hypothesis.** E.g., "DB pool wait reaches 200 ms when active connections hit 20" is much better than "server is slow because of Java".

**Step 9 — Make controlled changes.** Optimize queries, cut serialization work, bound concurrency, improve caching, or tune pools **one factor at a time**; re-measure latency, throughput, and errors.

**Step 10 — Check side effects.** If raising concurrency worsens latency without improving success RPS, revert or locate the real bottleneck. Only increase pool size when evidence proves it improves system-level SLOs.

### Example Bottleneck

```text
Client p95:          1100 ms
Gateway queue p95:    50 ms
App handler p95:     980 ms
DB pool wait p95:    760 ms
DB query p95:         70 ms
Serialization p95:    25 ms
```

**Hypothesis:** most delay is waiting on DB connections, not SQL execution or JSON. These p95s come from **separate distributions** and cannot be summed to equal the client p95; yet they narrow the search for individual request traces.

Remedies might include reducing DB concurrency, fixing N+1 queries, shortening connection hold times, adding suitable caching, or tuning pool sizing after load testing. **Do not immediately multiply the DB pool by 10**, as the database server also has connection and CPU limits.

## 25. Common Mistakes When Discussing Latency, Throughput, and Concurrency

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| "500 RPS means 500 concurrent users" | Users, request rate, and in-flight count differ | Measure active users, request rate, and concurrency separately |
| "p95 is 100 ms so the average is also 100 ms" | Percentiles differ from mean | Report mean and percentiles properly |
| Averaging p95 of two pods | Percentiles do not combine linearly | Merge distributions/histograms across the population |
| Running `curl` once and claiming 10k RPS capacity | One request measures one latency sample | Load-test with a workload model and bounds |
| Counting GET polling as completed jobs | Status polls are not business jobs | Track job throughput separately |
| Treating server handler latency as browser total | Omits DNS/TLS, queues, body, parsing | Define boundaries and measure both |
| Measuring only TTFB, ignoring body | Body can be huge or truncated | Measure total, bytes, and integrity |
| Dropping timeouts from statistics | Survivorship bias makes p99 look falsely good | Report errors/timeouts alongside latency |
| Low CPU = not overloaded | Could be waiting on DB/locks/network/pools | Measure waits, queues, and external dependencies |
| More threads = more successful requests | Threads can all block waiting | Check throughput + latency + errors |
| Many HTTP/2 streams = many OS threads | Multiplexing is not a 1:1 thread mapping | Measure active tasks and stream caps |
| Raising concurrency always raises RPS | Capacity limits and contention exist | Find the saturation point |
| Increasing connection pool always cuts latency | Can push overload onto the DB | Check system-level SLOs |
| Fast `503` responses improved latency | Fast failures are not successes | Separate success RPS and rejection rate |
| CDN cache hit = faster origin | Origin may not have processed the request | Measure edge and origin separately |
| Compressing small bodies is always faster | Compression/decompression CPU can dominate | Measure bytes + CPU + total latency |
| `408` means server took long to build response | `408` concerns incomplete request reception | Distinguish local timeouts and 504 |
| Client abort = server stops | Backend may still run and commit | Implement cancellation, tracing, idempotency |
| Immediately retry all 5xx | Amplifies offered load into retry storms | Use backoff, jitter, budget, idempotency |
| Comparing JSON GET p99 with long-poll p99 | Long polling intentionally waits for events | Separate SLOs by endpoint semantics |
| Omitting queues from Little's Law boundary | `L` and `W` span different scopes | Use a consistent boundary |
| Substituting p99 for mean `W` in `L=λW` | Little's Law requires the mean | Use mean response time |
| Equating server bytes written with client bytes received | Socket writes may not reach client intact | Measure client transfer completion |
| Load-testing unauthorized systems | Risk of outage | Test only on authorized localhost/staging |

## 26. Self-Check Exercises

**Question 1.** In 10 seconds, a client receives 5,000 complete HTTP responses. What is the average completed throughput?

**Answer:** `5000/10 = 500 responses/s` at the client boundary.

**Question 2.** There are 500 successful requests/s steadily with a **mean response time of 200 ms**. Roughly what mean in-flight count does Little's Law predict?

**Answer:** `L = 500 × 0.2 = 100 requests`, assuming all three quantities share the same scope and steady state.

**Question 3.** Mean in-flight is 40 requests and steady-state throughput is 80 req/s. Roughly what is mean time in the system?

**Answer:** `W = L/λ = 40/80 = 0.5 s`.

**Question 4.** Does `p99 = 900 ms` mean **every request** finishes under 900 ms?

**Answer:** No. Roughly 99% of samples in the measured population/window do not exceed that threshold under the chosen quantile method; the tail can still be slower.

**Question 5.** Why shouldn't you add the DB span p95 to the HTTP handler p95 to estimate client p95?

**Answer:** Percentiles of separate distributions do not add linearly, and the DB span may already sit inside the handler span. Use actual end-to-end traces and latency distributions.

**Question 6.** An API handles 1,000 HTTP requests/s from polling while workers finish only 20 jobs/s. Which number expresses job completion capacity?

**Answer:** **20 jobs/s** is the business job throughput, not the 1,000 status requests/s.

**Question 7.** HTTP/2 multiplexes 100 streams over one connection. Are 100 Java threads guaranteed to be running?

**Answer:** No. Streams, connections, handlers, and threads are distinct; it depends on async vs. blocking implementation.

**Question 8.** A response has 50 ms TTFB and finishes the body after 2 s. If the UI must parse the full JSON, which latency matters?

**Answer:** End-to-end / full-body + parse latency; 50 ms TTFB does not deliver complete data.

**Question 9.** Over 60 seconds, 120 MiB are downloaded. What is the average body throughput?

**Answer:** `120/60 = 2 MiB/s` in the stated units and boundary.

**Question 10.** Out of 10,000 requests, 98% succeed. How many requests failed?

**Answer:** `10,000 × 2% = 200 requests`.

**Question 11.** A server returns 503 very quickly, lowering the p50 across all HTTP responses. Should this be called a successful optimization?

**Answer:** No. Check success RPS, failure counts, and latency of successful requests. Fast rejections can lower overall response latency while hurting user experience.

**Question 12.** Is `HttpTimeoutException` an HTTP 504 response?

**Answer:** No. The exception is a local timeout. 504 exists only if a gateway/proxy actually returns HTTP 504.

**Question 13.** `GET /items` sees a 90% CDN cache hit rate. Can you conclude the origin receives exactly 10% of edge RPS?

**Answer:** Only if every miss hits the origin once with no revalidation, coalescing, retries, or other origin traffic. Measure actual origin traffic.

**Question 14.** Does `Cache-Control: no-cache` strictly forbid storing the response in any cache?

**Answer:** No. `no-cache` requires revalidation before reuse; `no-store` is the directive forbidding storage under HTTP caching semantics.

**Question 15.** Why might a JSON response compressed down to 1 MB not parse faster than the original 10 MB JSON?

**Answer:** Wire transfer shrinks, yet compression/decompression CPU and JSON parsing of the decompressed payload can remain high.

**Question 16.** A backend has 100 req/s capacity, receives 120 req/s continuously, and has an unbounded queue. What can happen?

**Answer:** Backlog grows, response/tail latency climbs, and timeouts or resource exhaustion can follow. Admission control, backpressure, and bounded queues are needed.

**Question 17.** Why can a closed-loop load generator drop achieved RPS when the service slows down?

**Answer:** Workers wait for previous requests to finish before sending new ones, so slower responses automatically reduce the arrival rate.

**Question 18.** What is coordinated omission in latency measurement?

**Answer:** The generator fails to send or record samples while the system stalls, underreporting the latency impact relative to the intended arrival schedule.

**Question 19.** A server semaphore limits active handlers to 8. Does that mean at most 8 requests exist anywhere on the server?

**Answer:** No. Requests may be queued in the executor, socket backlog, proxy, or client pool; the semaphore only bounds the guarded section.

**Question 20.** `peakActive=8` and mean handler latency is 200 ms. Can you compute exact real throughput with Little's Law?

**Answer:** Not from **peak** alone. Little's Law requires **mean in-flight**, mean latency, and completed throughput in the same scope and steady state.

**Question 21.** A redirect chain returns 301, 307, and then 200. How many HTTP exchanges and how many user operations are counted for one visit?

**Answer:** Three HTTP exchanges and one user operation, when tracking that single user action.

**Question 22.** An API returns `202 Accepted` in 100 ms while a worker takes 2 minutes. Can you claim the report export finished in 100 ms?

**Answer:** No. 100 ms is submission latency; job completion latency is ~2 minutes, excluding file download.

**Question 23.** A long-polling `GET status` waits 15 s and returns 204 no-change. Is this automatically a performance bug?

**Answer:** No. That can be normal contract behavior; measure max wait, pending resources, and notification latency.

**Question 24.** When testing the Java client with 40 requests and 4 worker threads, does per-request latency include waiting in the client executor queue?

**Answer:** Not in the demo: the stopwatch starts **after** a worker picks up the task and passes the start gate. Total wall time covers processing all 40 tasks.

**Question 25.** An endpoint has server handler p95 = 50 ms but client p95 = 700 ms. What should you inspect before blaming Java code?

**Answer:** Connection acquisition, DNS/TCP/TLS, proxy queues, cache misses, upstream waits, body download, parsing, retries, and population/metric scope.

**Question 26.** Why is p99 from only 24 requests unsuitable for publishing a production SLO?

**Answer:** The sample size is too small, tail percentiles swing wildly, and it rarely represents real traffic, regions, or modes.

**Question 27.** Increasing workers from 4 to 8 leaves success RPS flat while p95 rises and 503s appear. What hypothesis makes sense?

**Answer:** You are near or past capacity or hitting a shared bottleneck; inspect active slots, queues, DB, CPU, connection pools, and admission policy instead of raising concurrency further.

## 27. Short Checklist for Evaluating HTTP Performance

Before concluding a change is "faster" or "handles more load", verify:

- [ ] Stated the **HTTP endpoint/method, HTTP version, payload size, and cache state**.
- [ ] Clearly defined **client/server latency boundaries** and whether the full body was read.
- [ ] Recorded **mean, p50, p95, p99**, sample count, and appropriate time window.
- [ ] Reported **offered load, completed RPS, and successful RPS**, not just send rate.
- [ ] Reported **errors, timeouts, 429/503/504**, and classified transport failures.
- [ ] Measured **active in-flight, queue depth, DB pool wait, and resource utilization**.
- [ ] Distinguished **connections vs. streams vs. threads vs. users**.
- [ ] Applied Little's Law using **mean and consistent scope**, not p99 or peak.
- [ ] Checked **cache hit/miss, redirects, compression, and content negotiation**.
- [ ] Distinguished **closed-loop vs. open-loop**, avoiding coordinated omission where inappropriate.
- [ ] Bounded retries, backoff, budgets, and idempotency for side-effecting requests.
- [ ] Ran benchmarks in an **authorized environment** with concurrency/rate/duration guardrails.
- [ ] Compared **business outcomes** against HTTP statuses; `202`/polling is not job completion.
- [ ] Checked for **incomplete response bodies** and data parsing time.
- [ ] Documented configuration and hypotheses so others can reproduce the results.

## Key Takeaways

- **Latency:** how long a defined HTTP request/operation takes. Always state start/end boundaries, and include full body if the UI needs complete data.
- **Throughput:** requests, operations, or bytes completed per second; separate offered, completed, and successful rates.
- **Concurrency:** unfinished requests within a boundary; **not** equal to users, connections, or threads.
- Under steady state and consistent scope, **Little's Law `L=λW`** links mean concurrency, completion rate, and mean duration; never substitute p99 or peak for the mean.
- Near **capacity saturation**, queue waits and p95/p99 can surge even when throughput barely moves. Admission control and bounded queues often outperform accepting infinite requests.
- HTTP/1.1 reuses connections and HTTP/2/3 multiplex streams, yet **transport multiplexing does not make databases or CPUs infinite**.
- **TTFB is not full-response latency**. Early `200` status with truncated bodies or parse errors is still incomplete.
- **Caching, redirects, compression, retries, timeouts, and cancellations** all shape measurements. Count accurately across client, edge, origin, and business operations.
- **Read latency together with errors and successful throughput**; omitting timeouts/503s from histograms creates falsely optimistic charts.
- **Load-test safely with a clear workload model**; never treat one curl command, one 40-request run, or localhost timings as production capacity.
- Keep **tracing and metrics aligned to the same scope**, avoiding summing nested spans or averaging per-pod percentiles.

### References

- [RFC 9110 — HTTP Semantics: methods, status, content negotiation, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Cache-Control, ETag, 304](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: persistent connections, message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: multiplexing and concurrent streams](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: QUIC streams](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 6585 — Additional HTTP Status Codes: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [MDN — HTTP Overview](https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview)
- [MDN — HTTP Caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching)
- [MDN — HTTP/2](https://developer.mozilla.org/en-US/docs/Glossary/HTTP_2)
- [MDN — Performance API](https://developer.mozilla.org/en-US/docs/Web/API/Performance_API)
- [MDN — Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime())
- [curl — manpage: --write-out, --max-time, --connect-timeout](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Distributed Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/)
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/)
- [Gil Tene — How NOT to Measure Latency (coordinated omission)](https://www.youtube.com/watch?v=lJ8ydIuPFeU)
