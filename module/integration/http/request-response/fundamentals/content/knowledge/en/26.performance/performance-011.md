# Measure Before Optimizing and Separate Network vs. Processing Bottlenecks

An application calls an API and complains: "The request takes nearly 2 seconds; we need to optimize the backend." The team plans to add caching, increase thread counts, or even switch from HTTP/1.1 to HTTP/2. Yet upon measuring again, they see:

~~~text
Request A: GET https://api.example.com/reports

DNS lookup             25 ms
TCP connection         95 ms (measured after DNS)
TLS handshake         125 ms (after TCP)
From sending request
to first response byte 115 ms
Reading 8 MB body    1,520 ms
--------------------------------
Total                ~1,880 ms
~~~

In this illustrative example, **most of the time lies in transferring the body**, not computing before responding. Shaving SQL from 80 ms down to 40 ms would barely be noticed by users. Conversely, another request has a body of only a few kilobytes yet **TTFB is 2 seconds** because the server is queued waiting for a database connection. **With the exact same slow total time, the root cause and fix can be completely different.**

The lesson **"Measure Before Optimizing and Separate Network vs. Processing Bottlenecks"** belongs to the **Performance** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Across the URL → connection → HTTP method/headers/body → status/cache/redirect/content negotiation → response journey, the goal is knowing **where to measure, how to read the numbers, and how to form testable hypotheses** rather than optimizing by guesswork.

**After this lesson, you will be able to:**

- Decompose latency into **DNS, TCP/QUIC connection, TLS, request send, response wait, response transfer, and client processing**.
- Explain **TTFB, total response time, throughput, p50/p95/p99, error rate, request rate, and concurrency** accurately.
- Spot **likely indicators** suggesting bottlenecks in the network, server CPU, database, queues, caching, payloads, or client.
- Measure using **`curl --write-out`**, Browser DevTools, Java HttpClient, **`Server-Timing`**, tracing, and application metrics.
- Design experiments with **baselines, warm-ups, control variables, repeated measurements, and quantitative comparisons**.
- Avoid wrong conclusions from a single number, localhost benchmarks, mixed cache states, or tests exceeding system capacity.
- Choose optimizations backed by evidence, then **re-measure** impacts on latency, throughput, errors, and resources.

## 1. Core Principle: Measure First, Hypothesize, Test, Re-Measure

HTTP performance is not a single property of the server alone. Users experience **end-to-end latency**, where every layer can add time:

~~~text
Client application
     |
     | [DNS, TCP/QUIC, TLS, proxy, network RTT]
     v
CDN / load balancer / API gateway
     |
     | [routing, TLS termination, auth, cache lookup]
     v
Application server
     |
     | [request queue, thread pool, CPU, GC, locks]
     |
     +--> Database / Redis / external API
     |       [network, pool wait, query/remote processing]
     |
     v
Serialization + compression
     |
     | [response headers, body transfer, client parsing/render]
     v
User sees the result
~~~

### 1.1. "Slow" Must Be Turned Into a Measurement

Instead of:

> This API is slow.

ask a testable question:

> During peak hours, `POST /checkout` from a specific user region has **p95 end-to-end latency** above the target threshold, while the body is small and p95 DB connection wait spikes. We will measure each layer, locate the bottleneck, and verify after changing it.

Key details to capture:

| Question | Example Data Needed |
|---|---|
| Which endpoint and method? | `GET /products` or `POST /orders` |
| Who is affected? | One country, one ISP, all regions, or mobile only |
| When is it slow? | Normal hours, post-deploy, during traffic spikes |
| Where is it measured? | Browser, calling server, gateway, application |
| Is the body large? | 2 KB JSON or 50 MB file |
| How many concurrent requests? | 10, 100, 1,000 |
| Any cache or redirects? | 200 from origin, 304, multi-hop 302, CDN HIT |
| How widespread? | 1 request, 1-hour p95, failing for an entire tenant |
| What is the target KPI? | p95 under threshold, error rate, sustainable RPS |

### 1.2. Evidence-Based Optimization Loop

~~~text
1. Define concrete SLI/SLO or symptom
                  |
                  v
2. Measure baseline on the same request flow
                  |
                  v
3. Break down latency and form a hypothesis
                  |
                  v
4. Change one variable or controlled set
                  |
                  v
5. Re-measure under comparable workload and environment
                  |
                  v
6. Quantify gains, check errors/resources/regressions
                  |
            +-----+------+
            |            |
          Met          Not met
            |            |
     Record result   Update hypothesis
~~~

### 1.3. Never Optimize Based on a Single Isolated Request

One sample can reflect:

- **Cold-start** DNS lookups and TLS handshakes.
- Opening a fresh TCP/QUIC connection instead of connection reuse.
- JVM JIT warm-up or class loading.
- A cache MISS.
- A random GC pause.
- A noisy server neighbor.
- Transient network congestion or retransmission.
- Browser scheduling, extensions, or background tabs.

Some of these affect real users too, yet **a single measurement never describes the overall distribution**. Collect multiple samples and separate **cold/warm, cache HIT/MISS, regional networks, and traffic levels**.

## 2. Breaking Down the Request–Response Lifecycle Over Time

An HTTP measurement needs **explicit start and end milestones**.

~~~text
Client                         Network                         Server
  |                               |                               |
  |-- DNS lookup -----------------|                               |
  |-- TCP/QUIC connect ---------->|                               |
  |-- TLS handshake =============>|                               |
  |-- send request headers/body ------------------------------->  |
  |                               |                       Queue / auth
  |                               |                       Handler / DB
  |                               |                       Serialize
  |<---------- response headers / first byte -----------------    |
  |<------------------------ response body -------------------    |
  |-- parse JSON / render UI -->|                                 |
  |                               |                               |
 client total HTTP transfer?       user-visible completion?
~~~

### 2.1. Quantities That Must Be Separated

| Quantity | What It Measures | What Cannot Be Concluded From It Alone |
|---|---|---|
| **DNS time** | Time client spent resolving hostname per client tool | Only "DNS server" is slow; caching/multi-step resolution may apply |
| **Connect time** | Time to establish connection per tool/protocol | Total server processing time |
| **TLS handshake** | Security negotiation duration on a new connection | That every request pays this cost when connections reuse |
| **TTFB (time to first byte)** | Time to first response byte from client's perspective | Equal to application CPU time |
| **Response body transfer** | Time receiving the body after response starts | Only network bandwidth; server may stream slowly |
| **Total transfer time** | Total time across the HTTP client's measurement boundary | Always equal to UI time-to-interactive or business completion |
| **Server processing time** | Time inside an instrumented span/handler | Full network + proxy + client overhead |
| **CPU time** | Time actively consuming CPU within the measured scope | Wall time waiting on I/O, locks, or DB pools |
| **Queue wait** | Time a request waits before being served | Client DNS/RTT |

### 2.2. A Useful Approximation Model

For a **non-redirecting request** with no client-side cache HIT and a new connection, you can model:

\[
T_{\mathrm{client,total}}
\approx T_{\mathrm{DNS}}
+ T_{\mathrm{connect}}
+ T_{\mathrm{TLS}}
+ T_{\mathrm{send}}
+ T_{\mathrm{network,request}}
+ T_{\mathrm{gateway+queue+app}}
+ T_{\mathrm{network,response}}
+ T_{\mathrm{receive}}
\]

This is a **mental model**, not a rule to blindly sum every timing field reported by tools. Many tool fields are **cumulative milestones from start**, or phases **overlap via pipelining or connection reuse**. HTTP/2/3 and browser scheduling change timelines even further.

### 2.3. Pre-TTFB Time Is Not Just the Backend

Suppose a client observes **TTFB = 900 ms**. That can include:

- Waiting in the client's connection pool.
- DNS/TCP/TLS setup.
- Uploading request headers and body (if the endpoint reads the full body before answering).
- Network RTT to gateway/origin.
- Proxy queue, WAF, and authentication.
- Backend request queue.
- DB queries, downstream service calls, CPU, and GC.
- Response headers traveling back to the client.

Therefore **high TTFB does not automatically prove slow CPU**. Measure **server-side spans/metrics** and isolate connection/setup overhead.

### 2.4. Small Response Yet Long Duration

~~~text
GET /config
Body: 1 KB
TTFB: 1,800 ms
Body download: 2 ms
~~~

Clearly you should not prioritize compressing a 1 KB body. Inspect **DNS/connect/TLS, proxy/server queues, DB/external I/O, locks, GC, and retries**.

### 2.5. Large Response with Low TTFB

~~~text
GET /export.csv
Body: 80 MB
TTFB: 120 ms
Total: 12 s
~~~

The server may send headers immediately and then stream rows from DB/disk or hit an outbound bandwidth cap. Distinguish **network throughput**, **server streaming generation**, **client receive speed**, and **backpressure**. Never conclude "the network is slow" purely from the gap between TTFB and total.

### 2.6. Redirects and Caching Shift Measurement Boundaries

~~~text
GET /old     -> 308 /new
GET /new     -> 200 JSON
~~~

A client with auto-follow enabled includes **both requests** in "total request time". An application server measurement on **/new** covers only the **final hop**, missing DNS/TLS/cache and the initial redirect.

With **`304 Not Modified`**, the body is absent yet the client still runs a cache validation request; with a **CDN HIT**, the backend may never see the request at all.

## 3. Network Bottlenecks vs. Processing Bottlenecks: Indicators, Not Prejudices

A **bottleneck** is the resource or component limiting observed performance at the current workload. A request can be slowed by the network, the backend, both, or a third layer such as the client or proxy.

### 3.1. Patterns Pointing Toward Network or Connectivity

| Observation | Reasonable Hypothesis | How to Verify |
|---|---|---|
| Slow mainly in distant geographic regions | Different RTT / peering / routing | Test same endpoint from multiple regions, check CDN routing |
| DNS timing spikes unusually | Resolver, cache misses, DNS config | Measure DNS separately across cached vs. cold and authorized resolvers |
| TCP/TLS setup high, keep-alive fast | New-connection cost, RTT/loss/TLS | Compare cold vs. reused connections |
| Large body downloads slowly, low TTFB | Bandwidth, congestion, server stream throttling | Measure bytes/sec, interface stats, server stream spans |
| RTT and retransmissions increase | Packet loss / congestion | Check network telemetry / tcpinfo in authorized environment |
| Slow only on mobile or a specific ISP | Radio/network quality, routing | Segment RUM by network type/region, run controlled comparisons |
| HTTP/1.1 resources queue sequentially | Client connection limits / head-of-line | Inspect waterfall, compare HTTP/2/3 under identical conditions |

**Note:** A slow response body can also happen because the server generates chunks slowly, not due to bandwidth. Fast DNS alone does not prove the rest of the network is healthy.

### 3.2. Patterns Pointing Toward Backend or Processing

| Observation | Reasonable Hypothesis | How to Verify |
|---|---|---|
| Long app span, CPU near saturation | CPU computation / serialization | CPU profiling, per-core utilization, run queues |
| Long app span, low CPU | Waiting on DB/network, locks, thread pools | Traces, thread dumps, DB pool wait |
| p95 climbs sharply as RPS grows | Queue / capacity saturation | Controlled load tests, queue depth, concurrency |
| Slow DB queries, high connection pool wait | DB/pool bottleneck | DB metrics, query plans, pool stats |
| Occasional long spikes | GC pauses, lock contention, noisy neighbor | JVM GC logs/metrics, profiler, system metrics |
| Cache MISS slow, HIT fast | Backend data/compute behind cache | Separate metrics by cache status; never mix both groups |
| JSON encoding dominates duration | Serialization CPU or oversized payload | Profiler, body byte counts, encode/decode timings |
| Many sequential downstream calls | Waiting on external services | Distributed tracing, dependency timings |

**Low CPU utilization does not mean the server has no bottleneck.** Threads may be blocked on DB connections/locks, or a single CPU core may be pinned while other cores sit idle.

### 3.3. A Key Diagnostic Matrix

| End-to-End Slow | Server Handler Slow | What Can Be Inferred |
|---|---|---|
| Yes | Yes | Part of the cost sits in the backend; break down further |
| Yes | No | Check network, proxy, pre-handler queues, cache/redirects, body transfer, client |
| No | Yes | Client may have hit a cache, measured a different request, hit clock/trace skew, or sampled differently |
| No | No | No current symptom; still watch tail latency and peak load |

Always **correlate the exact same request** when comparing client and server numbers. Comparing a client CDN HIT against a server span from a different MISS request is meaningless.

### 3.4. "Network" Includes More Than the Internet Between User and Server

The backend may wait on internal networks:

~~~text
Client -> API gateway -> Order service -> DB
                               |
                               +--> Payment service
                               |
                               +--> Inventory service
~~~

High TTFB caused by the payment service taking 1.5 seconds is not the **end user's network**. Separate:

- **Client-to-edge network**.
- **Edge-to-origin network**.
- **Service-to-service network**.
- **Database/third-party I/O latency**.
- **Application computation/queueing**.

Distributed tracing places waits on the right hop, though infrastructure metrics are still needed to tell whether **the internal network was slow or the downstream service itself ran slowly**.

### 3.5. Bottlenecks Shift with Workload

At **10 RPS**, the system may be limited by cross-region RTT. At **300 RPS**, JSON serialization CPU may saturate; at **600 RPS**, the DB connection pool may become the cap. A "main bottleneck" at one load level is never permanent truth.

### 3.6. Initial Diagnostic Questions

When someone reports "the API is slow", ask in order:

1. Is it slow for **all requests** or only p95/p99?
2. **Cold connections** or **reused connections**?
3. Slow before **TTFB** or after **TTFB**?
4. Are **server spans** for that same request long?
5. Is it **CPU-bound, I/O-bound, queue-bound**, or lacking evidence yet?
6. Did **redirects, cache HIT/MISS, 304s, or compression** alter the workload?
7. Are **TLS/DNS/packet loss** unusual for a specific region or client?
8. When you change one controlled variable, do metrics move as predicted?

## 4. Measuring the Right Quantities: Latency, Throughput, Errors, and Concurrency

An application has more than one "response time". Metrics must tie to user experience and serving capacity.

### 4.1. Latency

**Latency** is the duration to finish an operation across an explicit boundary. Examples:

- **HTTP response latency**: from client call start until response body arrives per measurement definition.
- **TTFB**: until the first response byte arrives.
- **Handler latency**: from entering the server handler until the instrumented block finishes.
- **User-perceived latency**: from user action until the UI renders useful results.

Never use these terms interchangeably without stating the exact scope.

### 4.2. Percentiles: p50, p95, p99

Suppose 100 requests finish with varying latencies:

~~~text
50 requests: ~100 ms
45 requests: ~200 ms
 4 requests: ~1,000 ms
 1 request : ~5,000 ms
~~~

The mean may look acceptable while **the slowest requests and tail latency** ruin user experience.

- **p50**: ~50% of requests have latency no greater than this threshold.
- **p95**: ~95% of requests have latency no greater than p95.
- **p99**: ~99% of requests have latency no greater than p99.

Percentile calculation rules (nearest-rank, interpolation, histogram approximation) vary by tool. When comparing results, keep **calculation method and sample population consistent**.

### 4.3. RPS / Throughput

**Request rate (RPS)** is requests handled per second. **Throughput** can refer to:

- Requests/s.
- Completed responses/s.
- Bytes/s transferred over the network.
- Completed business transactions/s.

Never equate 100 RPS with 100 successful business transactions/s, because **4xx/5xx errors, retries, redirects, cache hits, and async jobs** may be mixed in.

### 4.4. Error Rate Is a Guardrail for Every Benchmark

A test showing **p95 = 80 ms** alongside **30% 503s** cannot be called a "successful optimization" when failed requests abort quickly. Always report:

~~~text
Request rate
Success rate
4xx/5xx rate
Timeouts / connection errors
Latency of successful requests
Latency of failed requests
Resource utilization
~~~

### 4.5. Concurrency and Little's Law

In a stable system under appropriate assumptions, **Little's Law** states:

\[
L = \lambda W
\]

where:

- \(L\): average tasks inside the system.
- \(\lambda\): average arrival/completion rate (in steady state).
- \(W\): average time a task spends inside the system.

For example, at **100 requests/s** with an average stay of **0.2 s**, average concurrent requests inside that scope are roughly:

\[
L = 100 \times 0.2 = 20
\]

**Warning:** This is a statistical relationship for a stable system with a consistent boundary; it is not a formula to predict p99 or capacity when queues grow without bound.

### 4.6. Saturation and Queueing

Suppose a worker pool sustainably finishes up to ~**120 requests/s** on the current workload. At **110 RPS**, queues stay manageable; at a sustained **150 RPS**, arrivals outpace completions, queues grow, and timeouts and tail latency climb.

~~~text
Arrival rate (RPS)
     |
     v
 [ waiting queue ] ---> [ worker pool ] ---> responses
           ^                   |
           |                   |
       queue grows        service capacity
       if arrival >       is finite
       completion
~~~

Never "fix p99" by raising timeouts indefinitely. Adjust capacity, concurrency, backpressure, queueing, or per-request work guided by metrics.

### 4.7. SLOs and Error Budgets

An illustrative target:

~~~text
99% of GET /products succeed in < 300 ms
over a defined measurement window,
excluding requests intentionally cancelled by caller per contract.
~~~

To prevent misleading SLOs, specify:

- Latency start and end milestones.
- Included endpoints, methods, regions, and tenants.
- How failures and timeouts are counted.
- Whether redirects and connection setup are included.
- Metric source: RUM/client, gateway, or server.

**Never set a vague "lowest p95 possible" goal** ignoring error rates, cost, and workload mix.

## 5. `curl --write-out`: Measuring DNS, Connect, TLS, TTFB, and Total

**`curl`** is a great starting tool because it separates HTTP responses from client-side timing milestones.

Target only URLs you **own or have permission to test**. Hostnames like **`example.com`** here are illustrative, with no guarantee of live endpoints.

### 5.1. Basic Command

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}\nconnect=%{time_connect}\ntls=%{time_appconnect}\npretransfer=%{time_pretransfer}\nttfb=%{time_starttransfer}\ntotal=%{time_total}\nbytes=%{size_download}\nspeed=%{speed_download}\ncode=%{response_code}\nurl=%{url_effective}\n' \
  'https://api.example.com/reports'
~~~

curl timing values are normally reported in **seconds** (fractional); speed is reported in **bytes/s** as measured by curl.

In Bash, **`-o /dev/null`** suppresses printing the body while still **downloading/receiving the response** to time the transfer. On Windows, use **`curl.exe`** and **`-o NUL`** as appropriate.

### 5.2. curl Timing Variables Are Cumulative Milestones

| curl Variable | Core Concept | How to Read It |
|---|---|---|
| **time_namelookup** | Until name resolution finished | Not solely DNS server processing time |
| **time_connect** | Until TCP connection completed | Cumulative from transfer start, if a new connection opened |
| **time_appconnect** | Until TLS/SSL handshake finished | Cumulative for HTTPS; not always applicable in every case |
| **time_pretransfer** | Until ready to start transfer | Cumulative, including relevant protocol setup |
| **time_starttransfer** | Until first response byte | **TTFB** from curl's viewpoint |
| **time_total** | Until end of transfer | Total across curl's boundary |
| **size_download** | Downloaded bytes per curl | Not final DOM/rendered size |
| **speed_download** | Average download rate per curl | Can reflect slow server streaming, not just network |
| **response_code** | Final HTTP status received | Insufficient to prove success if curl exit code is nonzero |
| **url_effective** | Effective URI at completion | May differ from initial URL when following redirects |

**Important:** Never directly sum **`time_namelookup + time_connect + time_appconnect + time_starttransfer`**. These variables are primarily **cumulative timestamps**, so adding them double-counts earlier phases.

### 5.3. Example Reading Cumulative Milestones

Suppose a cold-connection request outputs these illustrative figures:

~~~text
time_namelookup    = 0.030 s
time_connect       = 0.120 s
time_appconnect    = 0.250 s
time_pretransfer   = 0.260 s
time_starttransfer = 0.420 s
time_total         = 1.920 s
~~~

In this simple sequential case, approximate deltas are:

| Phase | Illustrative Calculation | Result |
|---|---|---|
| DNS | 0.030 | 30 ms |
| TCP after DNS | 0.120 − 0.030 | 90 ms |
| TLS after TCP | 0.250 − 0.120 | 130 ms |
| Setup after TLS | 0.260 − 0.250 | 10 ms |
| Pretransfer to first byte | 0.420 − 0.260 | 160 ms |
| First byte to transfer end | 1.920 − 0.420 | 1,500 ms |

**Deltas are not pure CPU time or pure server processing time.** The 160 ms interval includes sending the request, network RTT, proxy/queueing, and backend work. The 1,500 ms interval can include server streaming plus network/client reading. With connection reuse, proxies, redirects, HTTP/2/3, or overlapping phases, this simple table must be reinterpreted carefully.

### 5.4. Separating Connect Time from TTFB

**`time_connect`** and **`time_starttransfer`** measure different things:

- Slow connect points to network establishment or proxy connection issues.
- Slow TTFB can be connection setup or **waiting on the server**.
- High total relative to TTFB points toward **body transfer**.

If TTFB ≈ total, post-first-byte transfer is small. Even so, that **does not prove high CPU**, because a tiny body over a slow connection looks the same.

### 5.5. Measuring One URL Multiple Times

~~~bash
for i in 1 2 3 4 5; do
  curl -sS -o /dev/null \
    -w 'total=%{time_total} ttfb=%{time_starttransfer} bytes=%{size_download} status=%{response_code}\n' \
    'https://api.example.com/reports'
done
~~~

Each new **`curl` process** typically performs a **separate connection flow**, unrepresentative of keep-alive reuse inside a long-lived client. Label this explicitly as a **cold-ish connection experiment**, noting OS DNS/TLS session caches may still persist.

To test reuse, run multiple sequential requests inside **the same client/process** and inspect **`num_connects`** or connection traces rather than looping shell invocations.

### 5.6. Inspecting a Redirect Chain

~~~bash
curl -L -v \
  --max-redirs 5 \
  --max-time 15 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} total=%{time_total} last_url=%{url_effective}\n' \
  'https://api.example.com/old'
~~~

**`-L`** enables following redirects per curl's rules. **`time_total`** then covers the whole chain, not just the final request. To inspect each hop, check verbose traces or **omit `-L`** and time each URL separately in a controlled test.

### 5.7. Keeping Statuses and Errors in Reports

~~~bash
curl -sS -o /dev/null \
  -w 'code=%{response_code} total=%{time_total}\n' \
  'https://api.example.com/reports'
~~~

By default curl exits 0 on many HTTP 4xx/5xx responses because the protocol transfer succeeded. To treat HTTP error statuses as command failures, use **`--fail`** or **`--fail-with-body`** depending on need and curl version.

**Never omit failed requests from statistics without documenting the filter.** Timeout, retry, and error rates are key signals of saturation or network instability.

### 5.8. Compression and Response Size

~~~bash
curl --compressed -sS -o /dev/null \
  -w 'status=%{response_code} bytes=%{size_download} total=%{time_total}\n' \
  'https://api.example.com/large-json'
~~~

**`--compressed`** requests codings curl supports and decompresses eligible responses; remember **`size_download`** reflects curl's reported transfer bytes, distinct from decoded size and parsed JSON objects in memory.

When comparing runs, hold **`Accept-Encoding`**, response body, and cache state constant. Never compare a compressed response against an uncompressed one and credit server code speed.

### 5.9. What curl Alone Does Not Tell You

A curl command from a laptop never directly reveals:

- Handler CPU time.
- Database connection wait time.
- SQL query execution plans.
- Queued worker threads.
- Gateway cache HIT rates when unexposed in headers.
- Browser UI rendering time.
- Latency across all real users and ISPs.

Therefore `curl` is **one end-to-end observation tool**, not a backend profiler.

## 6. Browser DevTools: Multi-Request Waterfalls

Web pages load **HTML, CSS, JavaScript, fonts, images, and API calls**, plus run client rendering. The DevTools Waterfall visualizes **timing and dependencies across resources**, which a single curl GET cannot replicate.

### 6.1. Common Phases

~~~text
Resource A: |Queue|DNS|Connect|TLS|Request| Waiting TTFB |Download|
Resource B:           |Queue| Request |Waiting|Download|
Resource C:                          |Queue| Request |Waiting|DL|
Timeline:  ------------------------------------------------------->
~~~

Exact labels vary by browser and HTTP version:

- **Queueing/Stalled/Blocked**: scheduling or waiting for resources/connections.
- **DNS Lookup**.
- **Initial connection / TCP**.
- **SSL/TLS**.
- **Request sent**.
- **Waiting (TTFB)**.
- **Content Download**.

Not every request shows every phase: connections may **reuse**, DNS may be cached, HTTP/2 multiplexing shares connections, and service workers or CDN caches alter paths.

### 6.2. A Waterfall Is Not Automatically a Backend Chain

Resources can load in **parallel**, while JavaScript can fire API calls only after HTML/CSS finish. An API call starting late in the waterfall is not necessarily slow on the network; it may be delayed by **client scheduling, rendering, or dependency chains**.

Example:

~~~text
DOMContentLoaded at 700 ms
JavaScript computes 600 ms
Then fetch /recommendations starts at 1.3 s
API transfer only 80 ms
~~~

Here, shaving the API from 80 ms to 60 ms does nothing for the 600 ms of JavaScript blocking.

### 6.3. Performance API and Resource Timing

Browsers expose timing APIs such as:

~~~javascript
const entries = performance.getEntriesByType("resource");
for (const entry of entries) {
  if (entry.name.includes("/api/")) {
    console.log({
      name: entry.name,
      durationMs: entry.duration,
      dnsMs: entry.domainLookupEnd - entry.domainLookupStart,
      connectMs: entry.connectEnd - entry.connectStart,
      responseMs: entry.responseEnd - entry.responseStart,
      transferSize: entry.transferSize,
      encodedBodySize: entry.encodedBodySize,
      decodedBodySize: entry.decodedBodySize
    });
  }
}
~~~

**Not every timing field always holds useful values**, especially for cross-origin responses, cached assets, or special transports. Timestamps are relative to the performance timeline origin.

### 6.4. `Timing-Allow-Origin` for Cross-Origin Measurements

For cross-origin resources, browsers restrict detailed Resource Timing unless permitted via **`Timing-Allow-Origin`**.

Example on a server authorized for timing inspection:

~~~http
Timing-Allow-Origin: https://app.example.com
~~~

This is **not** a substitute for **`Access-Control-Allow-Origin`**. `Timing-Allow-Origin` governs exposing detailed timing metrics; CORS governs whether JavaScript can read the response itself.

Never open `Timing-Allow-Origin` or `Server-Timing` to all origins without reviewing internal timing leakage risks.

### 6.5. Cache and Service Workers

A resource served from **memory cache** can report zero network timing or behave unlike a network fetch. Service workers can also intercept and serve cached responses or re-fetch.

When diagnosing, separate cohorts:

~~~text
Network transfer
Browser memory/disk cache
Service Worker response
CDN HIT
Origin MISS
~~~

Never lump all of them into one distribution to estimate average backend processing time.

### 6.6. Frontend Bottlenecks Outside HTTP Transfer

After receiving JSON, the browser still may:

- Parse JSON and transform structures.
- Run React/Vue rendering, layout, and paint.
- Execute main-thread JavaScript tasks.
- Decode images.
- Wait on user interaction callbacks.

If **Network duration is 120 ms** while UI updates take **1.2 s**, inspect the **Performance panel / client metrics** alongside the Network panel.

### 6.7. RUM vs. Synthetic Testing

**Real User Monitoring (RUM)** captures real user networks and devices, whereas **synthetic testing** executes scripted flows in controlled environments.

| Approach | Strength | Caveat |
|---|---|---|
| **RUM** | Shows real distributions across regions/devices/networks | Sampling, privacy rules, active-session bias |
| **Synthetic** | Repeatable steps, clean before/after comparison | Does not represent every ISP, device, or cache state |
| **Local lab** | Isolates server logic easily | Near-zero latency; does not predict WAN behavior |
| **Load test** | Reveals saturation, queues, and p95 vs. throughput | Can disrupt systems; needs authorized environments |

When available, correlate **RUM → synthetic → server metrics/traces** instead of picking whichever single source is easiest.

## 7. Measuring Server-Side: `Server-Timing`, Metrics, and Distributed Tracing

At the client, TTFB mixes network, proxies, and backend. To see **what the server actually did**, instrument inside the service and upstream layers.

### 7.1. `Server-Timing`: Supplementary Insight, Not an Absolute Clock

A response may carry:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Server-Timing: app;dur=84.2, db;dur=57.9, cache;desc="MISS"
Content-Length: 1024
~~~

**`Server-Timing`** is an HTTP response header used by servers to expose timing/metrics to supporting client tools per the Server Timing specification.

In the example:

- **`app;dur=84.2`**: application-reported duration of 84.2 ms.
- **`db;dur=57.9`**: another duration the app chose to report.
- **`cache;desc="MISS"`**: descriptive cache outcome.

**Never add `84.2 + 57.9 = 142.1 ms`** if DB time sits **inside** app time. Nor should you assume app duration equals CPU time.

### 7.2. Define Scope for Every Metric

Servers should document:

~~~text
app.duration:
  start = handler entry
  end   = body object constructed

db.duration:
  start = before query API call
  end   = after query returns

gateway.duration:
  start = gateway receives client request
  end   = gateway writes response headers
~~~

Logging a generic **`serverTime`** without documented start/end points makes comparisons with client TTFB inaccurate.

### 7.3. Spring MVC Example Measuring Body Construction

Using **Spring Boot 3 / Spring MVC**, with a narrow scope: timing only inside the handler up to building the String response.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Locale;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TimingDemoController {

    @GetMapping("/demo/report")
    public ResponseEntity<String> report() throws InterruptedException {
        long start = System.nanoTime();

        // Simulates waiting on a dependency; NOT CPU computation.
        Thread.sleep(80);
        String body = "{\"status\":\"ok\",\"items\":[1,2,3]}";

        double handlerMs =
            (System.nanoTime() - start) / 1_000_000.0;

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .header(
                "Server-Timing",
                String.format(Locale.ROOT, "app;dur=%.1f", handlerMs)
            )
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

**Crucial technical point:** **`app;dur=...`** above measures only **`Thread.sleep` + String construction + handler code between those two lines**. It **excludes** waiting in the servlet container before entering the handler, HTTP response serialization/socket writes, TLS, networking, and browser rendering.

Likewise, **`Thread.sleep(80)`** *waits* ~80 ms without burning 80 ms of CPU time.

### 7.4. Why Not Add `Server-Timing` After Sending the Response?

Some developers write a filter:

~~~text
start = now
filterChain.doFilter(request, response)
response.addHeader("Server-Timing", elapsed)
~~~

Once the **response is already committed** inside `doFilter`, adding headers afterward may **never reach the client**. Compute timing before headers commit, or use HTTP trailers only when supported by the stack and understood by clients (never assume by default).

To record full server duration through the end of response streaming, emit **metrics, logs, or traces** separately rather than trying to cram post-body timings into pre-body `Server-Timing` headers.

### 7.5. What Additional Backend Metrics Are Needed?

| Group | Helpful Metrics |
|---|---|
| HTTP server | Request rate, active requests, duration histogram, status counts |
| Thread pool | Active, queued, rejected, wait time |
| CPU | CPU usage, CPU time, run queues, CPU throttling |
| JVM | GC pauses, heap usage, allocation rate, safepoints |
| Database pool | Active/idle, pending, acquire wait, timeouts |
| Database | Query latency, slow queries, locks, connection counts |
| Cache | Hit ratio, miss latency, evictions, refresh cost |
| Dependencies | Outbound call duration, error rate, retries |
| Network | Retransmissions, RTT, socket errors, throughput |
| Proxy/gateway | Upstream connect time, response time, queues, cache status |

Use only metrics actually exposed by your stack; exact names (e.g., Micrometer, HikariCP, NGINX variables) vary by version and configuration.

### 7.6. Server HTTP Request Duration Differs from Client Duration

An application metric may start when the **server framework dispatches the handler** and stop when it returns. If the request queued for 400 ms in the gateway, the app metric might report only 50 ms.

~~~text
Client total: 500 ms
Gateway queue: 400 ms
App handler: 50 ms
Network and other: ~50 ms
~~~

These numbers are hypothetical; never derive network latency blindly by subtracting wall-clock timestamps from two unsynchronized machines.

### 7.7. Distributed Tracing and Context Propagation

Across a multi-service request:

~~~text
traceId=abc

Client request
   |
   +--- Gateway span: 900 ms
            |
            +--- App span: 700 ms
                     |
                     +--- DB span: 500 ms
                     |
                     +--- Cache span: 30 ms
~~~

Traces show **which span took time**, parent-child relationships, and ordering. HTTP typically propagates context via standard headers like **`traceparent`** (W3C Trace Context), subject to trust and security policies when generating or accepting IDs.

**Never add parent and child spans together** for a total: the DB span sits **inside** the App span, which sits inside the Gateway span.

### 7.8. Spans Do Not Always Explain *Why* Something Was Slow

A **`db.query 500 ms`** span might stem from:

- DB lock waits.
- A full-table scan over large data.
- DB connection pool wait folded into the span.
- Network latency between app and DB.
- Query execution hitting disk I/O bottlenecks.

Once tracing points to a dependency, combine **database metrics, query plans, lock stats, pool metrics, and network telemetry** to find the root cause.

### 7.9. Correlation IDs and Trace IDs

Correlate across layers:

~~~text
Client:
  request_id=abc
  total_ms=820

Gateway:
  request_id=abc
  upstream_ms=660

Application:
  request_id=abc
  handler_ms=610

Dependency:
  trace_id=...
  db_ms=550
~~~

**IDs link logs for the same request**, though never blindly trust client-supplied header values or log raw sensitive tokens. Generate or sanitize request IDs per policy.

### 7.10. Wall-Clock vs. Monotonic Time

To measure duration **within one Java process**:

~~~java
long start = System.nanoTime();
// do work
long durationNs = System.nanoTime() - start;
double durationMs = durationNs / 1_000_000.0;
~~~

Use **monotonic elapsed time** rather than subtracting **`System.currentTimeMillis()`** for durations, since wall clocks can jump backward or forward.

Comparing timestamps **across separate hosts** requires clock synchronization and accounting for skew. Distributed tracing tools adjust or anchor spans, yet you should never subtract two arbitrary host timestamps and call it exact one-way network RTT.

### 7.11. Timing Information-Leakage Risks

`Server-Timing` or exposed logs can inadvertently leak cache state, database names, internal topology, tenant identifiers, or timing of sensitive checks.

Never expose raw SQL, tokens, customer IDs, or internal topology in client-visible headers. Control **`CORS`/`Timing-Allow-Origin`, access policies, sampling**, and metric cardinality.

## 8. Diagnosing Network Issues: RTT, Bandwidth, Loss, and Connection Reuse

An HTTP request can be slow due to **connection setup**, **propagation delay**, or **byte transfer throughput**. Each requires different measurements.

### 8.1. RTT: Round-Trip Time

**RTT (round-trip time)** is the time for a signal to travel from A to B and a reply to return under an appropriate measurement method. Geographic distance, routing, congestion, radio scheduling, and network-gear processing all contribute.

Hypothetical example:

~~~text
Client in same region as server: RTT ~10 ms
Client on another continent:      RTT ~180 ms
~~~

Numbers are **illustrative only**, not universal infrastructure numbers. Whenever multiple round trips are required, latency grows even if backend code is unchanged.

### 8.2. Cold Connections vs. Reused Connections

~~~text
Cold HTTPS connection:
  DNS (if not cached)
  TCP or QUIC establishment
  TLS authentication/negotiation
  HTTP request

Reused HTTPS connection:
  HTTP request on existing connection
  skips full DNS/TCP/TLS setup
~~~

If the first request is far slower than the second, **do not immediately blame JIT or server caches**; it may be connection establishment. Measure within **the same client process** and track connection reuse.

### 8.3. TLS Handshakes and Certificate Validation

TLS secures the channel and authenticates the peer. Handshake time depends on:

- RTT and transport.
- TLS version and negotiation.
- Session resumption.
- Certificate chains and trust checks.
- Proxies/middleboxes and packet loss.

Never "optimize TLS" by **disabling certificate verification**. That destroys security and is not a valid performance optimization.

### 8.4. Bandwidth and Data Transfer Limits

A **10 MiB** response over a link achieving **5 MiB/s** effective throughput takes at least ~**2 seconds for bytes alone**, before setup, server generation, congestion, and framing overhead:

\[
T_{\mathrm{data,ideal}}\approx\frac{\mathrm{payload\ size}}{\mathrm{effective\ throughput}}
\]

This sanity check shows whether body transfer aligns with link limits. Remember **effective throughput** of an HTTP transfer rarely equals nominal Wi-Fi/4G or NIC link speed.

### 8.5. Packet Loss and Retransmissions

Packet loss, congestion, retransmissions, or cellular handoffs inflate latency, especially on long transfers or recovering connections. Verify using appropriate network telemetry such as TCP retransmission counters, connection RTT stats, or authorized tracing tools.

**Low `ping` RTT does not prove HTTP will be fast**, because ICMP `ping` can take different paths/policies, involves no TLS, skips gateways/backends, and transfers tiny payloads.

### 8.6. Bandwidth-Delay Product (BDP)

A helpful network concept:

\[
BDP=\mathrm{bandwidth}\times RTT
\]

For a link with ideal **100 Mbit/s** bandwidth and **0.1 s** RTT:

\[
BDP=100\,\mathrm{Mbit/s}\times0.1\,\mathrm{s}
=10\,\mathrm{Mbit}\approx1.25\,\mathrm{MB}
\]

That is roughly how much data must be "in flight" to saturate the link under ideal conditions. TCP congestion/window limits, application write patterns, and receiver limits can yield lower throughput.

**BDP is not a magic number to hardcode into one single buffer size** without considering transport, client, and server mechanics.

### 8.7. Even Tiny Responses Can Be Dominated by RTT

Even with a **200-byte** body, a request can take hundreds of milliseconds if:

- DNS is uncached.
- TCP and TLS handshakes must run.
- Client and server are geographically far apart.
- Multiple redirect hops occur.
- Auth requires extra round trips.

Compressing 200 bytes helps virtually nothing here. Focus on **connection reuse, cutting redirect/auth round trips, CDNs/edges, and protocol choice** as supported by measurements.

### 8.8. Does Shrinking Payload Fix Everything?

If the response is limited by **server CPU building JSON**, trimming fields cuts both CPU time and wire bytes. If the network is the bottleneck, compression, pagination, or caching can help.

Still, compression spends CPU too:

~~~text
Before compression:
  8 MB body; 0 ms compression CPU; slow transfer

After compression:
  1 MB body; 40 ms compression CPU; faster transfer
~~~

Measure **net total benefit**, not just bytes saved. For tiny responses, compression overhead can increase total latency.

### 8.9. HTTP/1.1, HTTP/2, and HTTP/3

| Version | Performance-Relevant Traits | Caveat |
|---|---|---|
| **HTTP/1.1** | Keep-alive, multiple connections, typically sequential per connection | Browser concurrency / connection pools can throttle |
| **HTTP/2** | Multiplexes streams on one connection, header compression | TCP packet loss can stall multiple streams |
| **HTTP/3** | HTTP semantics over QUIC, stream-level transport differs from TCP | Not guaranteed faster on every network/workload |

Moving from HTTP/1.1 to HTTP/2/3 helps when waterfalls show resources fighting for connections or RTT rounds; if **DB query p99 is 2 seconds**, switching protocols will not fix the primary cause.

### 8.10. Proxies and Service Meshes Are Network Hops Too

A service mesh sidecar or API gateway can add:

- Extra connection hops.
- Queueing or circuit breaking.
- TLS/mTLS handshakes.
- Retry logic.
- Compression or payload transformation.
- Logging and authentication checks.

Measuring only inside the app handler misses all of that. Collect metrics at both proxies and clients.

## 9. Diagnosing Processing Bottlenecks: CPU, I/O, Pool Wait, Locks, and GC

Once **server-side** time dominates, determine whether the server is **burning CPU, waiting on I/O/resources, or queueing**.

### 9.1. CPU-Bound

CPU-bound examples:

- Complex data transformations.
- Encoding/decoding huge JSON payloads.
- Encryption, compression, and decompression.
- Computing hashes/checksums.
- Rendering reports or processing images.

Indicators: CPU profiler shows hot samples in application code, CPU utilization / run queues climb with RPS, and handler duration rises under CPU contention.

**Never look at Task Manager showing "20% total CPU" and dismiss CPU-bound bottlenecks**: one core may be pegged at 100% on a multi-core machine, or a container may be hitting CPU quota throttling.

### 9.2. I/O-Bound

Examples:

~~~text
Handler total: 800 ms
  DB query:    650 ms
  Remote API:  100 ms
  App code:     50 ms
~~~

Adding CPU cores barely helps if DB/remote wait times stay fixed. Inspect **query plans, indexes, dependency latency, connection pools, and internal networks**.

Note: Spans may **overlap**, such as calling DB and remote APIs in parallel; never blindly add non-sequential span durations.

### 9.3. Queue-Bound

A request can wait before the handler even starts:

~~~text
Gateway receives request
       |
       v
Load balancer upstream queue 300 ms
       |
       v
App worker available
       |
       v
Handler 70 ms
~~~

Server handler metrics report **70 ms**, while the client/gateway sees **>370 ms**. Profiling only the handler completely misses that 300 ms queue.

Queue sources:

- API gateway / ingress worker and connection pools.
- Servlet container request queues.
- Executor / thread pools.
- DB pool acquire queues.
- External worker / message queues.

### 9.4. Thread Pools: More Is Not Always Better

Adding worker threads can shrink queues for I/O-bound work when downstream headroom exists. Too many threads, however, can:

- Increase context switching.
- Inflate memory/stack overhead.
- Flood a saturated DB with concurrent queries.
- Worsen tail latency and timeouts.

Monitor **active/queued/rejected** counts alongside downstream capacity. Use backpressure, bulkheads, or bounded concurrency rather than unbounded thread pools.

### 9.5. Database Connection Pools

Suppose:

~~~text
App HTTP request: 700 ms
  - Wait to acquire DB connection: 500 ms
  - SQL query execution:           40 ms
  - Other app logic:              160 ms
~~~

Checking only the SQL query plan shows 40 ms and misses the **500 ms pool wait**. Track acquire duration, pending requests, and how long code holds connections.

### 9.6. Lock Contention

Multiple requests contend for one lock:

~~~java
// Illustrates a critical section that can serialize requests.
synchronized (sharedLock) {
    updateSharedState();
}
~~~

If the critical section is slow, requests stall even while total machine CPU is low. Thread dumps and profilers reveal blocked threads and lock owners.

**Never remove `synchronized` recklessly** when consistency depends on it; optimizations must preserve correctness.

### 9.7. Garbage Collection and Allocation

A JVM can suffer p99 spikes from GC pauses or allocation pressure. Verify by correlating:

- GC pause events over time.
- Allocation rates.
- Heap occupancy and GC frequency.
- p95/p99 request latency.
- CPU/memory pressure and container limits.

Never blame GC solely because the JVM process uses a lot of RAM.

### 9.8. Cache HIT/MISS Splitting Workloads

~~~text
GET /products/42 cache HIT  -> handler 10 ms
GET /products/42 cache MISS -> handler 220 ms
~~~

With 90% HIT and 10% MISS, p50 stays low while p95 spikes. To judge whether caching solves the bottleneck, measure:

- Hit/miss ratios.
- Miss backend latency.
- Eviction and thrashing rates.
- Key cardinality.
- Freshness and invalidation correctness.
- Cold vs. warm cache behavior.

**Speeding up via caching must never break data correctness or security**, especially on responses carrying user-specific credentials.

### 9.9. N+1 Queries and Downstream Fan-Out

An endpoint:

~~~text
GET /orders/42
  -> SELECT order        1 query
  -> SELECT item for each of 100 items
  -> total 101 queries
~~~

can be slow from excessive DB round trips rather than any single heavy query. Traces and query counters expose this pattern quickly.

Likewise, a request making **20 sequential microservice calls** builds high total latency even if each service responds quickly.

### 9.10. Serialization and Body Generation

If the server spends **500 ms** building JSON before writing the first byte, TTFB climbs despite a fast network. If the server streams JSON incrementally, TTFB stays low while body transfer stretches out.

Therefore separate:

- Time to prepare the representation.
- Time to first write/flush.
- Time to finish writing.
- Bytes produced.
- Compression/encoding CPU cost.

TTFB alone never tells you whether the server finished generating the body or only sent headers.

## 10. Controlled Experiments: Change One Variable to Test a Hypothesis

After measuring the baseline, the crucial step is **testing one deliberate change**. Modifying code and observing faster requests proves little if external conditions shifted simultaneously.

### 10.1. Designing Paired Experiments

A solid experiment records:

~~~text
Question:
  Does connection setup dominate latency?

Control:
  Same client, same server, same endpoint, same body.

Variable:
  Cold new connection vs reused connection.

Measurements:
  p50/p95 total, connect/TLS times, status, body size.

Prediction:
  Reusing connections cuts the setup portion without changing app processing.

Result:
  Evaluate across multiple samples and stability metrics.
~~~

### 10.2. Testing Small vs. Large Bodies

Hold network region and server constant:

~~~text
/tiny  -> 1 KB
/large -> 4 MB
~~~

If:

~~~text
TTFB tiny  = 90 ms
TTFB large = 95 ms
Total tiny = 100 ms
Total large= 1,100 ms
~~~

then **a major cost after TTFB correlates with body size**. Hypotheses include bandwidth, server streaming speed, or client receive overhead.

To distinguish them, check **server write duration, bytes/sec, network telemetry, and downloading the same file from nearby vs. distant locations**. Two numbers alone **do not prove bandwidth**.

### 10.3. Same Body Across Client Regions

~~~text
Region A near origin: RTT 15 ms, total 120 ms
Region B far origin:  RTT 200 ms, total 520 ms
~~~

If server handler metrics for the same request type match, the gap likely sits in networking, TLS, or routing. Verify CDN mapping, cache hits, and backend instance parity before concluding.

### 10.4. Testing Cache HIT vs. MISS

~~~text
Case 1: CDN HIT, app receives no request, total 25 ms
Case 2: CDN MISS, app + DB query, total 240 ms
~~~

This **proves the cache path strongly impacts the test workload**, not that all future traffic will HIT or that caching is valid for private user data.

### 10.5. Testing CPU Pressure

When suspecting CPU:

- Run the same workload at low concurrency and step upward in an authorized environment.
- Record **per-core CPU usage, CPU throttling, p95/p99, RPS, and queue depth**.
- Profile stacks/hotspots during slow intervals.
- When optimizing serialization or algorithms, test on **identical input data** and verify output equivalence.

If latency climbs alongside CPU run queues and handler profiles cluster on one hotspot function, the CPU-bound hypothesis gains strong evidence.

### 10.6. Testing DB Pool Wait

When suspecting DB connection wait:

~~~text
Pool size = 10
Concurrent DB operations = 50
Acquisition queue grows
~~~

Do not blindly jump the pool to 100; the DB may collapse under 100 concurrent queries. Try shortening connection hold times, tuning queries/transactions, or capping concurrency first; measure **acquire wait, DB CPU/IO/lock waits, and errors**.

### 10.7. Controlled Warm-Up

A Java app shifts performance during its first minute due to:

- Class loading.
- JIT compilation.
- Cache warming.
- DB connection establishment.
- TLS session/cache state.

Report **cold-start results** separately when relevant to user experience, and measure **steady-state** after reproducible warm-up. Never silently omit cold starts if real users hit them often.

### 10.8. Paired Runs and Noise

Comparing pre/post-deploy metrics a week apart can be skewed by traffic, CDNs, regions, database growth, payloads, or network weather. Prefer:

- Concurrent A/B or canary tests where valid.
- Fixed workloads.
- Adequate test duration.
- Identical metric definitions.
- Clear baselines and rollback criteria.

**Never run high-load tests in production outside approved scopes.**

## 11. Measurement Traps That Lead to Wrong Diagnoses

### 11.1. Mixing Cold and Warm Connections

A fresh `curl` process pays full connection setup. A long-lived Java client with connection pooling skips it on warm calls.

Running `curl` in a terminal loop and claiming it predicts backend-to-backend Java p95 yields misleading conclusions.

### 11.2. Inconsistent Cache States

~~~text
Request 1: CDN MISS -> 300 ms
Request 2: CDN HIT  -> 20 ms
~~~

The drop does not prove a code speedup. Record **cache status**, queries/bodies, and headers; never assume adding a cache-busting parameter is harmless if it alters routing or backend work.

### 11.3. Different Response Payloads

Two URLs on the same route:

~~~text
User A: 10 records, 2 KB JSON
User B: 10,000 records, 8 MB JSON
~~~

Never compare latencies while ignoring **payload size, record count, auth paths, and query complexity**.

### 11.4. Compression and Content Negotiation

A client sending:

~~~http
Accept-Encoding: gzip, br
Accept: application/json
~~~

receives a different representation from a client without compression. Hold **`Content-Encoding`**, **`Vary`**, **`Content-Type`**, byte counts, and codec CPU constant or group them separately.

### 11.5. Browser Extensions and Client-Side CPU

DevTools running on a slow laptop, browser extensions, background tabs, or busy main threads skew timelines. Never attribute the entire click-to-render duration to HTTP.

### 11.6. Load Generator Is the Bottleneck

The load-test driver can saturate CPU or network before the server does:

~~~text
Load generator CPU: 100%
Target CPU:         20%
Reported RPS:       low
~~~

Here you cannot conclude the server caps at that low RPS. Monitor generator CPU/network, client timeouts, and actual sent RPS.

### 11.7. Closed-Loop Tests Can Hide Tail Latency

In a **closed-loop load test**, each virtual user waits for the prior request to finish before sending the next. When the server slows, the send rate drops automatically.

In an **open-loop / arrival-rate test**, requests arrive on an independent schedule, exposing queue buildup clearly under saturation.

**Coordinated omission** happens when benchmarks fail to record wait times users would experience because the driver paused launches while the system stalled. Choose tools and test designs that do not mask tail latency.

### 11.8. Measuring Only Successful Requests

If 40% of requests time out while dashboards plot only the 60% that succeeded, charts can look "faster" as the service fails harder. Report:

~~~text
Total attempted
Successful
4xx / 5xx
Timeout / connection failures
Latency distribution including timeout semantics
Sustained throughput
~~~

### 11.9. Mismatched Measurement Boundaries

One team measures **from client `send()` to full body**, while another measures **from controller entry to object return**. Those durations measure different scopes.

Name metrics explicitly:

~~~text
client.fullResponseMs
client.headersReadyMs
gateway.upstreamDurationMs
app.handlerMs
db.connectionAcquireMs
db.queryMs
~~~

### 11.10. Instrumentation Overhead

Excessive logging, 100% trace sampling, or misconfigured profilers can slow the system itself. When profiling production, watch overhead, cap sampling/rates, and never log bodies or credentials.

### 11.11. Clock Skew Across Servers

Never subtract wall-clock timestamps from two unsynchronized servers to infer exact **one-way latency**. NTP/PTP and tracing tools help, yet residual skew remains.

Inside one process, use a **monotonic clock** to measure durations.

### 11.12. Improving Average While Hurting p99

Caching or batching can shrink p50 while spiking p99 due to cache stampedes or lock contention. Report the full distribution plus error and resource impacts.

### 11.13. Micro-Optimizing While the Bottleneck Lies Elsewhere

If JSON serialization takes **5 ms**, cutting it to 2 ms will not fix a **2-second** response caused by a third-party API. By Amdahl's Law, the unoptimized portion bounds total speedup.

Example out of 1,000 ms total with 50 ms CPU:

~~~text
Before: 50 ms CPU + 950 ms other = 1,000 ms
After:   5 ms CPU + 950 ms other =   955 ms
~~~

Even making CPU code **10× faster** improves end-to-end latency by only ~**4.5%** in this sequential model.

## 12. Java Lab: An HTTP Server with Four Workload Types

To separate **waiting** from **computing**, build a Java server using **JDK `HttpServer`**, listening strictly on **`127.0.0.1:8080`**. Its goal is illustration, not building a production server.

| Endpoint | Behavior | Hypothesis to Observe |
|---|---|---|
| **`/demo/fast`** | Returns tiny body immediately | Near-baseline local latency |
| **`/demo/wait`** | Sleeps ~250 ms | High wall time, low CPU work |
| **`/demo/cpu`** | Computes SHA-256 many times | Measurable CPU work |
| **`/demo/bytes`** | Returns ~4 MiB | Heavy body transfer byte volume |

### 12.1. Complete Code

Save as **`PerfProbeServer.java`** in your own separate test project. This code lives **inside the lesson** and requires no edits to module files:

~~~java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.Executors;

public class PerfProbeServer {

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0
        );
        server.setExecutor(Executors.newFixedThreadPool(8));

        server.createContext("/demo/fast", exchange -> {
            long start = System.nanoTime();
            send(
                exchange, "ok\n".getBytes(StandardCharsets.UTF_8),
                "text/plain; charset=utf-8", start
            );
        });

        server.createContext("/demo/wait", exchange -> {
            long start = System.nanoTime();
            try {
                Thread.sleep(250);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IOException("interrupted during demo", e);
            }
            send(
                exchange, "waited\n".getBytes(StandardCharsets.UTF_8),
                "text/plain; charset=utf-8", start
            );
        });

        server.createContext("/demo/cpu", exchange -> {
            long start = System.nanoTime();
            byte[] current = new byte[1024];

            try {
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                for (int i = 0; i < 100_000; i++) {
                    current = digest.digest(current);
                }
            } catch (NoSuchAlgorithmException e) {
                throw new IOException("SHA-256 unavailable", e);
            }

            String checksum = java.util.HexFormat
                .of().formatHex(current);
            send(
                exchange,
                ("digest=" + checksum + "\n")
                    .getBytes(StandardCharsets.UTF_8),
                "text/plain; charset=utf-8", start
            );
        });

        server.createContext("/demo/bytes", exchange -> {
            long start = System.nanoTime();
            byte[] data = new byte[4 * 1024 * 1024];
            Arrays.fill(data, (byte) 'A');
            send(
                exchange, data, "application/octet-stream", start
            );
        });

        server.start();
        System.out.println("Demo server on http://127.0.0.1:8080");
        System.out.println("Stop with Ctrl+C");
    }

    private static void send(
        HttpExchange exchange,
        byte[] body,
        String contentType,
        long startNanos
    ) throws IOException {
        double preparationMs =
            (System.nanoTime() - startNanos) / 1_000_000.0;

        Headers headers = exchange.getResponseHeaders();
        headers.set("Content-Type", contentType);
        headers.set("Cache-Control", "no-store");
        headers.set(
            "Server-Timing",
            String.format(
                Locale.ROOT, "prep;dur=%.2f", preparationMs
            )
        );

        exchange.sendResponseHeaders(200, body.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(body);
        }
    }
}
~~~

### 12.2. Running on JDK 17+

~~~bash
javac --add-modules jdk.httpserver PerfProbeServer.java
java --add-modules jdk.httpserver PerfProbeServer
~~~

If port **8080** is already in use, adjust both the Java server and the commands below. JDK **`jdk.httpserver`** is a simple server for examples; it does not provide built-in TLS, auth, production rate limiting, or full observability.

### 12.3. Measuring All Four Endpoints

~~~bash
for path in fast wait cpu bytes; do
  echo "TEST $path"
  curl -sS -o /dev/null \
    -w 'status=%{response_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
    "http://127.0.0.1:8080/demo/$path"
done
~~~

**Hypotheses to verify:**

| Endpoint | Expected Observation | Cannot Conclude |
|---|---|---|
| **fast** | Small body, low server prep | Production WAN latency |
| **wait** | prep ~250 ms, higher TTFB | That CPU ran for 250 ms |
| **cpu** | prep and CPU activity grow with loop count | That real production algorithms behave identically |
| **bytes** | `size_download` ~4 MiB, heavier transfer | Internet bandwidth bottlenecks from localhost alone |

Actual times vary with CPU, JIT, OS, host load, Java version, and curl invocation. **Do not assume identical fixed numbers across all machines.**

### 12.4. Comparing `Server-Timing` Header with curl

~~~bash
curl -i -sS -o /dev/null \
  -w 'TTFB=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:8080/demo/wait'
~~~

**Note:** With **`-o /dev/null`**, headers may not display as expected depending on output configuration; to print headers alongside timing, use:

~~~bash
curl -sS -D - -o /dev/null \
  -w 'TTFB=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:8080/demo/wait'
~~~

Look for:

~~~http
HTTP/1.1 200 OK
Server-Timing: prep;dur=250.XX
Cache-Control: no-store
~~~

The **`250.XX`** value is illustrative. **`prep`** measures *before sending response headers*, so it **excludes the actual socket write of the body**. It also excludes queue wait before entering the handler.

### 12.5. Distinguishing CPU vs. Waiting Under Concurrency

In an authorized local test environment, send a small concurrent batch to **`/demo/wait`** and **`/demo/cpu`** with a bounded load generator and observe:

- Per-core CPU utilization.
- RPS and p95.
- Thread pool active/queued counts.
- Prep duration.

On **`/demo/wait`**, sleeping threads can fill the pool even while CPU stays low. On **`/demo/cpu`**, CPU contention rises and pushes p95 higher once concurrency exceeds available cores.

Never run massive load tests or expose the server to the Internet. The demo server intentionally binds to loopback only.

### 12.6. Limits of Testing Large Payloads on Localhost

**`/demo/bytes`** sends 4 MiB over loopback, much faster than the public Internet. Use it to see **body size and body read duration**, not to estimate download speeds for users over 4G/ISPs in other countries.

To study WAN behavior, measure from real clients or authorized synthetic probes across regions—never expose an unauthenticated demo server to the Internet.

### 12.7. Measuring Only `prep` on the Server Misses Queueing

In the code:

~~~text
HttpServer executor queue wait
        |
        v
handler begins (startNanos)
        |
        v
prep;dur calculated
        |
        v
headers/body written
~~~

If the executor has only 8 threads and 100 requests arrive at once, requests **queue before entering the handler**. `Server-Timing` `prep` **never sees that queue wait**, whereas curl total/TTFB still climbs.

To measure queue wait, instrument accept/dispatch/worker-pool boundaries or use framework/server metrics.

## 13. Java HttpClient: Measuring Headers Ready vs. Body Read

A backend client using **`java.net.http.HttpClient`** can time a request via **`System.nanoTime()`**. Always separate **when headers become available** from **when the full body finishes reading**.

### 13.1. Reading Headers First, Body Second

The snippet below uses **`HttpResponse.BodyHandlers.ofInputStream()`** against the local Java demo server:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public class ClientTimingProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        URI uri = URI.create(
            "http://127.0.0.1:8080/demo/bytes"
        );

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        long start = System.nanoTime();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream()
        );

        long headersReady = System.nanoTime();
        byte[] body;
        try (InputStream input = response.body()) {
            body = input.readAllBytes();
        }
        long bodyDone = System.nanoTime();

        double toHeadersMs =
            (headersReady - start) / 1_000_000.0;
        double bodyReadMs =
            (bodyDone - headersReady) / 1_000_000.0;
        double totalMs =
            (bodyDone - start) / 1_000_000.0;

        System.out.printf(
            Locale.ROOT,
            "status=%d headersReady=%.2f ms "
            + "bodyRead=%.2f ms total=%.2f ms bytes=%d%n",
            response.statusCode(),
            toHeadersMs, bodyReadMs, totalMs, body.length
        );
    }
}
~~~

### 13.2. `headersReady` Is Not an Exact Wire TTFB Measurement

With **`BodyHandlers.ofInputStream()`**, Java `HttpClient` returns `HttpResponse` once headers are processed and the body stream is ready. **`headersReadyMs`** is roughly *headers available to the application*, not necessarily identical to *first-byte-on-the-wire* from curl or Browser Resource Timing.

It can include:

- Client queue/send time.
- Connection establishment.
- Request transit.
- Server/proxy work prior to responding.
- Response headers returning to the client.
- Java library scheduling and overhead.

**`bodyReadMs`** spans from receiving the response object until reading the `InputStream` completes. It includes client memory copying and can reflect server streaming or network flow control.

### 13.3. Why Not Use `BodyHandlers.ofString()` to Separate Those Two Phases?

~~~java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
~~~

With **`ofString()`**, the HTTP client finishes consuming and decoding the entire body before returning. Taking one timestamp after `send()` gives only **total time until the body is decoded**, without separating headers-ready from body transfer.

### 13.4. Never Call `readAllBytes()` Blindly on Arbitrary Internet Responses

In the demo, the body is a fixed **4 MiB**, so buffering everything is fine. Against multi-gigabyte files or user-supplied URLs, **`readAllBytes()` can exhaust memory**.

In production code, stream the body with byte caps, cancellation/timeouts, and backpressure. Measurements should also separate client decompression and JSON parsing from transport.

### 13.5. Reusing `HttpClient`

To observe connection reuse, keep the same instance:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

for (int i = 0; i < 20; i++) {
    // Call the same endpoint through the same HttpClient instance.
    // Record timings for every request; do not keep only the final one.
}
~~~

**Never create a new `HttpClient` per request in production** when you want library pooling. Still, never assume reuse is guaranteed: servers may close connections, idle timeouts fire, or DNS/proxy/HTTP versions shift.

### 13.6. Setting Timeouts

In Java `HttpClient`:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest req = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(8))
    .GET()
    .build();
~~~

Connect timeout and request timeout are distinct; deadlines spanning **multi-request workflows, retries, and redirects** must be managed explicitly per contract whenever one operation issues multiple requests.

### 13.7. A Java Client Cannot Directly See Server CPU

The client measures end-to-end request time, yet cannot tell whether the server is **sleeping, computing, waiting on a DB connection, or blocked on a lock**. Combine:

~~~text
client total + headersReady
           +
server Server-Timing
           +
thread/CPU/pool/database metrics
           +
distributed tracing
~~~

### 13.8. Never Compare Nanoseconds Across Two Separate JVMs

**`System.nanoTime()`** measures elapsed time inside one JVM/process, not a global wall-clock timestamp shared between client and server machines. Never compute **`client nanoTime − server nanoTime`**.

### 13.9. Measure Body Decoding Separately If Needed

A JSON response might finish network transfer in 150 ms while Jackson spends another 200 ms building a complex object graph. To separate them:

~~~text
network/body read complete
          |
          v
parse JSON start
          |
          v
parse JSON end
          |
          v
business processing
~~~

Capture timestamps at each boundary instead of folding JSON parsing into network RTT.

## 14. Case-by-Case Analysis of Simulated Numbers

The tables below hold **illustrative figures** for reasoning practice. They are **not live measurements** and are insufficient for final conclusions without corroborating metrics.

### 14.1. Case A — Cold Connection Cost

| Metric | Cold Request | Reused Connection |
|---|---:|---:|
| DNS | 30 ms | Near 0 ms in sample |
| TCP/TLS setup | 220 ms | Near 0 ms in sample |
| App handler | 35 ms | 35 ms |
| Client total | 315 ms | 65 ms |
| Body size | 2 KB | 2 KB |

**Hypothesis:** Setup accounts for the big gap, not the handler. **Verify next:** actual connection reuse vs. cache differences, region/RTT, TLS version, client pool, keep-alive.

**Optimization if confirmed:** Reuse connections, eliminate unnecessary redirects/host hops, tune TLS/session/edge setup per policy.

### 14.2. Case B — Body Transfer Dominates

| Metric | Value |
|---|---:|
| TTFB | 100 ms |
| Total | 5,100 ms |
| Body | 25 MiB |
| App prep | 45 ms |
| Client receive | Substantial portion after TTFB |

**Hypothesis:** Byte transfer, server streaming speed, or throughput limit. **Verify:** server write duration, bytes/sec, regional networks, compression, content negotiation, and fetching the same body from origin vs. edge.

**Do not assume:** Backend CPU is definitely healthy, because the server may continue computing or waiting on I/O while streaming.

### 14.3. Case C — Server Handler Slow Because of DB

| Metric | Value |
|---|---:|
| Client total | 1,250 ms |
| App handler | 1,110 ms |
| DB span | 980 ms |
| Network setup | 30 ms |
| Body | 3 KB |

**Hypothesis:** DB dependency accounts for most of the time. **Verify:** query plans, locks, pool acquisition, DB CPU/IO, DB network, and cache behavior.

**Do not prioritize:** Tuning gzip on a 3 KB JSON response first.

### 14.4. Case D — Queue Ahead of the Handler

| Metric | Value |
|---|---:|
| Client TTFB | 1,020 ms |
| Gateway queue | 800 ms |
| Handler | 80 ms |
| App CPU | Average 25% |
| Requests rejected | Beginning to climb |

**Hypothesis:** Gateway/worker capacity or downstream concurrency limit. **Verify:** ingress queues, active workers, rate limits, connection pools, and error rates.

**Do not conclude:** App needs more CPU cores solely because client TTFB is high.

### 14.5. Case E — CPU Saturation

| Load | CPU Utilization | p50 | p99 | Errors |
|---|---:|---:|---:|---:|
| 20 RPS | 25% | 60 ms | 120 ms | 0% |
| 100 RPS | 90% | 95 ms | 600 ms | 0% |
| 150 RPS | ~100% | 450 ms | 2,500 ms | 4% |

**Hypothesis:** CPU saturation under higher workload. **Verify:** CPU throttling/cores, profiler hotspots, request mix, queue depth; cut per-request work or scale capacity carefully.

**Do not conclude:** 100% CPU proves a single function is to blame; profile first.

### 14.6. Case F — Only One Region Is Slow

| Client Region | App Handler | Client Total | Observed Loss / RTT |
|---|---:|---:|---|
| Nearby region | 70 ms | 120 ms | Low |
| Distant region | 72 ms | 700 ms | Higher RTT / loss |

**Hypothesis:** Different network path or edge placement; inspect CDN routing, TLS setup, geographic RTT, and packet loss.

**Do not conclude:** Rewriting a DB query will never help anywhere; rather, it does not explain the **regional gap** in this case.

### 14.7. Case G — Final Response Is 200, Yet Experience Feels Slow

~~~text
GET /api/data    120 ms
JSON parsing     180 ms
Main-thread work 500 ms
UI render        300 ms
-----------------------
Total click→UI ~1,100 ms
~~~

**Hypothesis:** Frontend processing/rendering dominates, not just API transfer. **Verify:** browser Performance panel, JS profiling, React/Vue render metrics.

### 14.8. Case H — Caching Masks Backend Slowness

~~~text
90% CDN HIT: 15 ms
10% CDN MISS: 900 ms
~~~

If dashboards report only **p50 = 15 ms**, users hitting MISSes still wait nearly 1 second. Monitor **p95/p99 broken down by cache status**, cache warming, and correctness.

### 14.9. Case I — Redirects Inflate Latency

~~~text
GET http://example.com/old
  -> 301 https://www.example.com/old
  -> 302 https://example.com/new
  -> 200
~~~

**Hypothesis:** Extra RTTs, hostname/connection setups, and cache lookups before reaching the final resource. **Verify:** each hop via `curl -L -v`, `Server-Timing`, canonical URLs, and HSTS state.

**Remedy:** Emit the final HTTPS URL directly from frontend/API to eliminate redundant redirects while preserving valid canonicalization contracts.

### 14.10. Case J — POST Slow Due to Retries

~~~text
POST /orders #1 -> timeout
retry POST #2  -> 201 Created
~~~

The client sees >2 seconds total, while backend logs record **two separate requests**. Inspecting only the second request hides the timeout, circuit breaker, or connection issue on the first attempt.

**Measure:** retry counts, per-attempt latency, overall workflow duration, idempotency, and transaction outcomes.

## 15. Choosing Optimizations Based on Measured Bottlenecks

No single "HTTP speedup trick" fits every endpoint. Once you classify the dominant cost, pick the highest-impact change **without breaking correctness, security, or reliability**.

### 15.1. When DNS / Connect / TLS Dominates

**Consider:**

- Reusing connections and using a pooled HTTP client properly.
- Avoiding creating a new client/process per request.
- Cutting redirects across multiple hostnames.
- Using the canonical final public HTTPS URL upfront.
- Checking DNS TTLs/resolvers and endpoint placement.
- Tuning TLS setup, session resumption, and edge routing per infrastructure.

**Avoid:** Disabling TLS certificate verification, dropping HTTPS, or hardcoding IPs ignoring certs/DNS policies just to shave milliseconds.

### 15.2. When RTT Dominates

**Consider:**

- Serving cacheable content from edge/CDN closer to users.
- Reducing sequential request chains.
- Sensibly batching chatty requests.
- Eliminating unnecessary redirect or auth round trips.
- Flattening dependency depth on the critical path.
- Testing HTTP/2/3 on suitable networks.

**Warning:** Batching can bloat payloads and worsen tail latency when bundling requests that need independent completion. Measure throughput, p95/p99, and errors.

### 15.3. When Body Transfer Dominates

**Consider:**

- Pagination, filtering, and selecting only required fields.
- Compression aligned with **`Accept-Encoding`, `Content-Encoding`, `Vary`**.
- CDN caching for cache-eligible content.
- Streaming and resumable transfers.
- Right-sized, modern media formats.
- Streaming parsers on the client where contracts allow.

**Avoid:** Dropping mandatory contract fields, caching private user data in shared caches, or compressing already-compressed payloads and wasting CPU.

### 15.4. When CPU-Bound

**Consider:**

- Profiling CPU to locate real hot paths.
- Eliminating redundant computation.
- Improving algorithm/complexity.
- Caching computed results when correctness and freshness allow.
- Tuning batching/vectorization backed by evidence.
- Cutting object allocations and serialization work.
- Scaling CPU capacity when justified by workload.

**Avoid:** Optimizing guessed "hotspots" or swapping algorithms without verifying exact output equivalence.

### 15.5. When DB / Downstream I/O Dominates

**Consider:**

- Optimizing SQL query plans and indexes.
- Eliminating N+1 queries.
- Improving connection pool usage and shortening transactions.
- Cutting sequential downstream calls.
- Parallelizing/batching independent calls where downstream capacity allows.
- Layering appropriate caching.
- Enforcing timeouts and circuit breakers to prevent unbounded waiting.

**Avoid:** Firing 100 DB queries in parallel and worsening p99 when the DB is already saturated.

### 15.6. When Queueing / Saturation Dominates

**Consider:**

- Backpressure and admission control.
- Bounding concurrency to downstream dependencies.
- Capping queue sizes and wait times.
- Scaling workers/instances aligned with downstream capacity.
- Trimming critical-path per-request work.
- Rate limiting and workload shaping with explicit contracts.

**Avoid:** Raising request timeouts or worker pools blindly until DB/CPU collapse harder.

### 15.7. When Frontend Processing Dominates

**Consider:**

- Shrinking JSON size and structural complexity.
- Avoiding duplicate client parsing/transformations.
- Reducing main-thread blocking work.
- Virtualizing large lists.
- Breaking up rendering tasks where UX allows.
- Measuring interaction-to-UI completion separately from HTTP duration.

**Avoid:** Pushing every computation onto the server without weighing network and payload trade-offs.

### 15.8. When Cache HIT vs. MISS Diverges Sharply

**Consider:**

- Controlled cache prewarming.
- Tuning eviction and freshness policies.
- Preventing cache stampedes.
- Optimizing queries on the MISS path.
- Segmenting metrics by HIT/MISS and data shape.

**Avoid:** Extending TTLs until data turns stale or leaking per-user/Authorization representations.

### 15.9. When Redirects / Retries Are Costly

**Consider:**

- Updating clients to call the canonical final URI directly.
- Removing redundant canonical host/scheme/path hops.
- Bounding redirects and retries with operation deadlines.
- Never retrying non-idempotent requests unless protected by contract.
- Using idempotency keys where supported by the API without inventing semantics.

**Avoid:** Skipping TLS/Authorization checks, blindly replaying POST bodies to external hosts, or permitting infinite hops.

### 15.10. After Optimizing: Re-Measure Under the Same Workload

A change might:

~~~text
Lower p50:  100 -> 70 ms
Raise p99: 1000 -> 1500 ms
Raise 5xx: 0.1% -> 1.0%
~~~

Never declare victory from a prettier p50 alone. Judge against **SLOs, cost, error budgets, user segments, and correctness**.

## 16. Designing a Controlled HTTP Load Test

**Load testing** reveals throughput and latency under pressure, yet can also disrupt live systems. Run only in **authorized test environments**, with RPS/duration caps and stop plans.

### 16.1. Before Testing: Specify the Workload

Illustrative test contract:

~~~yaml
environment: staging
target: https://staging-api.example.com
workload:
  GET /products/{id}: 80%
  POST /search: 20%
payload:
  search_terms: test-fixtures
  product_ids: seeded-dataset
arrival_rates:
  - 20 requests_per_second
  - 50 requests_per_second
  - 100 requests_per_second
duration_each: 3 minutes
report:
  - success_rate
  - p50_p95_p99_total_latency
  - throughput
  - CPU_memory
  - DB_pool_wait
  - queue_depth
  - retries_and_timeouts
~~~

This is an **illustrative spec**, not direct config for a specific load generator. Use synthetic test data with no PII, and never trigger live payments, emails, or unintended side effects.

### 16.2. Ramp-Up and Steady State

~~~text
RPS
100 |                         +-----------+
 80 |                   +-----+
 50 |             +-----+
 20 |       +-----+
  0 |-------+
    +------------------------------------> time
         ramp-up     steady intervals
~~~

Never jump straight to high load without safeguards. At each step, watch errors and resource usage; abort if safety criteria trip.

### 16.3. Separate Warm-Up from Main Measurements

Define phase boundaries clearly:

~~~text
Preparation: preload test data
Warm-up: JVM JIT / connections / caches
Measurement window: steady-state metrics
Cooldown: drain load
~~~

If cold start itself needs optimization, run **a dedicated cold-start test** instead of erasing it from analysis.

### 16.4. Open-Loop vs. Closed-Loop Scenarios

**Closed-loop:** `N` virtual users start a new request only after the previous finishes; throughput falls automatically if the server slows.

**Open-loop:** Dispatches requests at a configured arrival schedule independent of response completion; exposes queue buildup clearly under saturation.

Both have valid uses depending on whether you model interactive user sessions or fixed arrival rates. When reporting p99, check for **coordinated omission** and missed launches.

### 16.5. Measure Actual Load Reaching the Server

If a load generator targets 200 RPS yet emits only 80 RPS because it saturated itself, 80 RPS is all you tested.

Measure concurrently:

- Attempted requests/s.
- Actually sent requests/s.
- Completed responses/s.
- Timeouts/cancellations.
- Queue depth inside the load generator.
- CPU/network usage on the load-generator hosts.

### 16.6. Never Test Only `200` Happy-Path Endpoints

Realistic workloads should cover:

- Auth paths and 401/403 where relevant.
- Error paths and slow dependencies.
- Cache HIT/MISS mixes.
- Representative payload sizes.
- Pagination/filtering cases.
- Redirects and 304 validation if real clients use them.
- Connection churn and keep-alive.

Testing only **`GET /health`** with a 2-byte body does not predict **`POST /checkout`** performance.

### 16.7. Define Stop Conditions and Rollback Triggers

Example:

~~~text
Stop test if:
  error rate > agreed threshold
  p99 exceeds safe limit for sustained interval
  DB connection utilization high with timeouts
  application CPU throttling causes cascading failures
  production-like dependencies show unsafe pressure
~~~

Exact numerical thresholds must be set by operations for the specific environment—there is **no universal threshold**. Ensure authorized approval and quick abort controls exist.

### 16.8. Post-Test Report

A useful report records:

~~~text
Build/version:
Environment:
Region:
HTTP version:
Cache state:
Connection reuse:
Request mix:
Payload distribution:
Target and achieved RPS:
Duration/warm-up:
Success/4xx/5xx/timeout counts:
p50/p95/p99:
CPU/memory/GC:
Queue/DB pool/dependency spans:
Findings and confidence:
Suggested next controlled experiment:
~~~

### 16.9. Never Treat Peak RPS as a Marketing Number

A service hitting 1,000 RPS with 20% errors and 30-second p99 is not usable capacity for tight SLOs. **Sustainable throughput** must align with acceptable latency, error rates, steady load, and resource headroom.

## 17. Investigation Runbook When "The API Is Slow"

This runbook is an **investigation order**, not a checklist forcing every step on every incident.

### 17.1. Step 1 — Quantify Measurable Symptoms

Record:

~~~text
API: GET /reports
Window: 10:00–10:30 UTC
Affected segment: mobile users in region X
Latency: p95 2.4 s, baseline 0.4 s
Errors: 503 rose from 0.1% to 3%
Body: ~5 KB
Trace IDs: several examples
~~~

These are hypothetical values. Never mix completely different request types into one aggregate.

### 17.2. Step 2 — Check Client and Network Telemetry

Inspect curl, DevTools, and RUM:

- TTFB and total.
- DNS/TCP/TLS setup.
- Body receive duration.
- HTTP status, redirect count, final URL.
- Response size, `Content-Encoding`, cache status.
- Region/device/network type where permitted and sufficient.

If requests stall **before reaching the backend**, investigate DNS, edge, gateway, and connections before tuning SQL.

### 17.3. Step 3 — Correlate Request Through Gateway and App

Match the same `requestId`/`traceId`:

~~~text
Client total:       2400 ms
Gateway duration:   2200 ms
App handler:         120 ms
~~~

This signals checking **gateway queues, upstream connections, proxy retries, response streaming**, and metric scope alignment. Never compute `2200 − 1200` as network time if scopes differ; here app handler was 120 ms, leaving the remaining gap **to decompose further**.

### 17.4. Step 4 — If App Span Is Long, Decompose Dependencies

Example:

~~~text
App handler: 1850 ms
DB acquire wait: 1200 ms
DB query:         90 ms
Remote service:  200 ms
Other:           ...
~~~

Prioritize checking the DB connection pool and concurrent operations. Never inflate pool size blindly without checking DB capacity.

### 17.5. Step 5 — Check Saturation and Tail Behavior

A chart showing p95 climbing alongside queue depth, CPU throttling, or pool wait is stronger evidence than a single CPU snapshot.

Inspect:

- Arrival vs. completion rates.
- In-flight requests.
- Queue length and wait times.
- Rejections and timeouts.
- Per-core CPU and container throttling.
- Active/pending DB pool stats.
- GC pauses and lock waits.

### 17.6. Step 6 — Rule Out Confounders

Before editing code, ask:

| What Changed? | Why It Matters |
|---|---|
| CDN cache HIT/MISS | Can swing p50 dramatically |
| Payload / query parameters | Changes body size and compute |
| HTTP version | Alters connections and multiplexing |
| TLS / hostname / certificate | Changes setup and connection paths |
| Redirect chain | Adds network hops |
| Client retries | One user action executes multiple attempts |
| Upstream deployment | Dependency slowed down |
| Region / ISP routing | Network path shifted |
| Browser Service Worker | Responses may skip origin |
| Auth / content negotiation | Different representation returned |

### 17.7. Step 7 — State a Falsifiable Hypothesis with Clear Predictions

Never write merely:

> The database is slow.

Write:

> When concurrent DB operations exceed 20, pool wait climbs past 500 ms while SQL execution stays ~40 ms. Shortening connection hold time or enforcing a bounded concurrency cap will cut pool wait and client p95 at the same workload without increasing error rate.

A hypothesis must be **falsifiable**. If predicted metrics do not move after the change, revisit the analysis.

### 17.8. Step 8 — Re-Measure and Evaluate Trade-Offs

Compare baseline vs. change:

~~~text
Before:
  p50=130 ms, p95=900 ms, p99=2300 ms
  error=1.0%, CPU=80%

After:
  p50=120 ms, p95=350 ms, p99=600 ms
  error=0.2%, CPU=70%
~~~

When workload, traffic, and sampling are comparable, this is a clear improvement. Still verify correctness, cost, caching/consistency effects, and reproducibility.

### 17.9. Step 9 — Document Findings with Appropriate Certainty

A good summary states:

> In staging tests with identical payloads at 100 RPS, p95 DB pool wait dropped from 700 ms to 100 ms after fixing the connection leak; client p95 also fell substantially with no rise in 5xxs. Further canary and regional monitoring is needed.

Avoid absolute claims like **"Proved all slow requests come from the database."**

## 18. Quick Pre- and Post-Optimization Checklist

### 18.1. Before Measuring

- Define **endpoint, method, payload, headers, auth, cache, and redirects**.
- Document **region, client type, HTTP version, TLS, and proxies**.
- Note **cold vs. warm** connections and application state.
- Pick an end-to-end metric with explicit start/end boundaries.
- Track **p50/p95/p99**, error rate, and throughput.
- Confirm test authorization and load caps.
- Keep secrets and user PII out of test logs.

### 18.2. While Measuring

- Capture **DNS, connect, TLS, TTFB, total, and bytes** where applicable.
- Capture **server handler, queues, CPU, DB, dependencies, and GC**.
- Correlate layers using **`requestId`/`traceId`**.
- Record **response code, `Content-Type`, `Content-Encoding`, `Cache-Control`, and `Location`** when relevant.
- Inspect failed/timed-out requests, not just successes.
- Separate **cache HIT/MISS**, redirects, and retries.
- Verify the actual load emitted by the load generator.

### 18.3. When Analyzing

- Never sum **curl cumulative timestamps**.
- Never equate TTFB with server CPU time.
- Never assume body download time is purely network speed.
- Never assume low CPU means the server is idle.
- Never compare **handler duration** directly against **full client latency**.
- Never compare a cold request against a warm request and claim a code optimization.
- Never silently omit errors and timeouts from reports.
- Never compare percentiles computed over different scopes or methods.

### 18.4. When Optimizing

- Target the **largest addressable time/load contributor**.
- State hypothesis, changed variable, and expected metric shift upfront.
- Fix the **root cause** rather than blindly raising timeouts or thread pools.
- Never sacrifice TLS, auth, cache correctness, or idempotency for speed.
- Preserve request/response contracts.
- Roll out with canary and rollback plans suited to risk.

### 18.5. After Optimizing

- Re-measure under the **same workload** and payload distribution.
- Compare **p50/p95/p99, RPS, errors, memory, CPU, and DB**.
- Verify affected regions and user cohorts.
- Check cold starts, cache MISSes, and tail percentiles.
- Document findings and conclusion bounds.
- Add alerts/dashboards for the resolved symptom.

### 18.6. Quick Symptom-to-Action Lookup Table

| Symptom | Measure First | Do Not Jump To |
|---|---|---|
| High TTFB, small body | curl phases + server/gateway spans | Compression |
| High total, low TTFB, large body | Bytes/s, server writes, client receive | Adding SQL indexes without evidence |
| Only the first request is slow | DNS/TCP/TLS, JIT, cold cache | Raising thread pool |
| Only a distant region is slow | RTT/ISP/edge placement | Rewriting Java algorithms |
| Slows as RPS climbs | CPU, queues, DB pool, errors | Raising timeouts alone |
| Low CPU, slow handler | DB/remote I/O, locks, pool wait | Adding CPU immediately |
| Random p99 spikes | GC, locks, packet loss, noisy neighbor | Concluding from one sample |
| Slow browser click, fast API | JS profiling, rendering, client scheduling | Adding server instances |
| 200 HTML instead of JSON | Redirects/login/content negotiation | Debugging JSON parser first |
| Cached fast, MISS slow | Hit ratio and origin MISS spans | Raising TTL unconditionally |
| Many 301/302 hops | Redirect chain / final URL | Stripping HTTPS/auth checks |
| POST timeout/retry | Attempts, idempotency, body replay | Unlimited retries |

## 19. Practice Exercises with Answers

Questions below use **hypothetical data**. The objective is picking the **next measurement and testable hypothesis**, rather than declaring a single certain cause from one number.

### Exercise 1 — Is High TTFB Always CPU?

A client sees **TTFB of 1.5 seconds** on a 2 KB response body. Can you conclude server CPU is the bottleneck?

**Answer:** **No.** TTFB can include DNS/connect/TLS, proxies, request upload, queues, DB/remote I/O, CPU, and network RTT. Measure **server/gateway spans, CPU, pool wait, and curl timing phases**.

### Exercise 2 — Post-TTFB Transfer Time

~~~text
TTFB = 0.2 s
Total = 4.2 s
Body = 20 MiB
~~~

How long was the post-first-byte interval, and what should be measured next?

**Answer:** **4.0 seconds**. Check bytes/s, server streaming/write duration, network throughput/loss, and client receive speed. Do not blame the network alone since the server may stream slowly.

### Exercise 3 — Can curl Values Be Summed?

~~~text
time_namelookup = 0.02
time_connect = 0.11
time_appconnect = 0.23
time_starttransfer = 0.35
time_total = 0.90
~~~

Is total time `0.02 + 0.11 + 0.23 + 0.35 + 0.90` seconds?

**Answer:** **No.** These values are primarily cumulative milestones from transfer start. Under a simple sequential model, TCP after DNS is ~**0.09 s**, TLS after TCP is **0.12 s**, and post-first-byte is **0.55 s**.

### Exercise 4 — All 200s Yet Bad p95

An API has p50 = 60 ms and p95 = 1,000 ms. Can we tell stakeholders "everyone gets 60 ms responses"?

**Answer:** **No.** p50 is only the median; roughly 5% of requests can exceed p95 depending on distribution and quantile definition. Inspect p95/p99 by endpoint, region, payload, and errors.

### Exercise 5 — First Request Slow

The first request takes 500 ms; the next 20 requests to the same endpoint take 60 ms. Name three plausible hypotheses.

**Answer:** **Cold DNS/TCP/TLS**, JVM JIT/class loading, cache or DB connection warm-up, or CDN MISS followed by HIT. Check connection reuse, cache status, and server spans before concluding.

### Exercise 6 — Server Handler 40 ms, Client 800 ms

For the same `requestId`, handler took 40 ms while client total was 800 ms. Is the remaining 760 ms guaranteed to be network RTT?

**Answer:** **No.** Gateway queues, TLS, upload, response transfer, serialization outside the handler, proxy retries, client processing, and scope differences may all contribute. Break it down further instead of calling the subtraction RTT.

### Exercise 7 — Low CPU Yet High p99

Average app CPU is 20% while client p99 is 2 seconds. Name four ways the backend can still be the bottleneck.

**Answer:** DB connection wait, slow queries/remote I/O, lock contention, thread-pool queues, GC pauses, or single-core / container CPU throttling. Low machine-average CPU does not rule out any of these.

### Exercise 8 — Database Pool Wait

Total app duration is 800 ms, of which **pool acquire is 600 ms** and query is 30 ms. Cutting the query from 30→15 ms yields at most what speedup in a sequential model with everything else constant?

**Answer:** About **15 ms**, from 800→785 ms (**1.875%**). Prioritize investigating connection acquire wait and concurrency/resource leaks rather than query micro-optimization alone.

### Exercise 9 — Little's Law

A steady service receives/completes an average of **200 requests/s**, averaging **0.25 s** inside the measured scope. Roughly how many requests are in flight on average?

**Answer:** \(L=\lambda W=200\times0.25=\mathbf{50}\). Holds only for matching scope and steady state; never use it to predict p99 directly.

### Exercise 10 — Queue Growth Under Load

A server sustains **100 RPS** on the current workload, while arrival rate remains **140 RPS**. What is likely to happen?

**Answer:** Without admission control or extra capacity, queues grow and tail latency, timeouts, and rejections rise. Measure actual arrivals/completions, queue depth, and capacity rather than raising timeouts.

### Exercise 11 — Slow Browser UI

The GET API finishes in 90 ms, yet click-to-UI update takes 1.2 seconds. Should you immediately scale up server CPU?

**Answer:** **No.** Use the Browser Performance panel to measure JS parsing, rendering, scheduling, and the network waterfall. The bottleneck may sit in the client.

### Exercise 12 — Cache HIT vs. MISS

90% of requests are 20 ms CDN HITs and 10% are 900 ms MISSes. Why is low p50 insufficient?

**Answer:** Tail requests on the MISS path remain very slow; segment metrics by cache status and monitor p95/p99, hit ratio, origin cost, and cache correctness.

### Exercise 13 — `Cache-Control: no-store`

An endpoint returns **`Cache-Control: no-store`**. Can you run standard CDN HIT/MISS tests on it?

**Answer:** You should not expect shared-cache HITs. Verify whether caching layers respect the policy and benchmark caching only on cache-eligible resources; `no-store` intentionally prevents storing representations.

### Exercise 14 — `Server-Timing` app and db

A response carries:

~~~http
Server-Timing: app;dur=200, db;dur=150
~~~

Should you add them to get 350 ms server total?

**Answer:** **Not by default.** The DB span usually runs inside the app span, so summing double-counts. Know exact scopes and nested vs. parallel execution.

### Exercise 15 — `Thread.sleep` and CPU

A Java handler calls **`Thread.sleep(250)`**, and the client observes ~250 ms higher TTFB. Did Java burn 250 ms of CPU for that request?

**Answer:** **No.** `Thread.sleep` models wall-clock waiting, not CPU-intensive computation. Use CPU profiling and process metrics to measure real CPU consumption.

### Exercise 16 — Monotonic Time

In Java, why is **`System.nanoTime()`** generally better for measuring durations than subtracting **`System.currentTimeMillis()`**?

**Answer:** `nanoTime` measures monotonic elapsed time within the process and avoids wall-clock adjustments. Never use `nanoTime` as a shared timestamp across two machines.

### Exercise 17 — Client Headers vs. Body

Java `HttpClient` uses **`BodyHandlers.ofInputStream()`** and times before and after reading the body. Is the time until **`send()`** returns guaranteed to match exact wire TTFB?

**Answer:** **No.** It measures until headers/response objects are ready for the Java app, including library and scheduling overhead. It approximates header reception, not curl's exact TTFB.

### Exercise 18 — `BodyHandlers.ofString()`

When Java **`client.send(..., BodyHandlers.ofString())`** returns, can that timestamp serve as header-arrival time excluding the body?

**Answer:** **No.** `ofString()` finishes receiving and decoding the entire body before returning, so the elapsed time includes body transfer and decoding.

### Exercise 19 — Large Bytes and Throughput

A 16 MiB response over 4 MiB/s effective throughput: ignoring setup/overhead, what is the ideal lower bound on body transfer time?

**Answer:** Roughly **4 seconds**. Real transfers can take longer due to server streaming, packet loss, flow control, and client read speed.

### Exercise 20 — Bandwidth-Delay Product

A link has ideal **80 Mbit/s** bandwidth and **0.05 s** RTT. Roughly what is the BDP?

**Answer:** \(80\times0.05=4\,\mathrm{Mbit}\), roughly **0.5 MB** (decimal). This is an ideal in-flight data concept, not a directive to set one fixed buffer size.

### Exercise 21 — Can HTTP/2 Fix a Slow DB Query?

A 5 KB GET API has a DB query p95 of 2 s and minimal network setup. Will switching HTTP/1.1 to HTTP/2 definitely drop p95 to 100 ms?

**Answer:** **No.** HTTP/2 improves multiplexing and connection efficiency for suitable workloads, not slow DB queries. Optimize DB/dependencies once metrics confirm them.

### Exercise 22 — Is HTTP/3 Always Fastest?

Is it true that "HTTP/3 is always faster than HTTP/2 on every network and every request"?

**Answer:** **No.** Results depend on packet loss/RTT, implementation, QUIC/TCP reuse, workload shape, and infrastructure support. Benchmark under identical conditions.

### Exercise 23 — Redirects Inflating Latency

A browser follows **HTTP → HTTPS → canonical host → resource**. How can you cut latency without dropping HTTPS?

**Answer:** Emit the final canonical HTTPS URL directly in HTML/API/clients, streamline redirect rules to cut hops, and use HSTS where appropriate. Check cache, credential, and URL semantics before changing.

### Exercise 24 — Compression Trade-Offs

Compressing an 8 MB response to 1 MB costs 60 ms CPU. How do you know whether it helps?

**Answer:** Measure total response time, body bytes, CPU cost, and throughput across realistic network profiles. If transfer savings exceed overhead without saturating CPU, it helps. Never look at byte savings alone.

### Exercise 25 — Saturated Load Generator

A load tool targets 500 RPS, hits 100% CPU on the generator host, and the server sees only 150 RPS. Can you conclude the server maxes out at 150 RPS?

**Answer:** **No.** The load generator itself may be the bottleneck. Measure actual sent RPS and scale up or tune the generator in an authorized test environment before concluding server capacity.

### Exercise 26 — Coordinated Omission

Why can a closed-loop test report a lower p99 than real users experience when the server stalls?

**Answer:** The client stops issuing new requests while waiting for the stalled one, dropping the observed arrival rate and omitting waits an arrival-rate workload would suffer. Account for coordinated omission and pick a matching load model.

### Exercise 27 — Measuring Only Successful Latencies

Before a fix: p95 = 800 ms, timeouts = 0%. After a fix: p95 = 300 ms, timeouts = 20%, and the dashboard omits timeouts. Can you declare success?

**Answer:** **No.** Metrics look artificially better because slow failed requests were excluded. Report error/timeout rates, attempted requests, and latency definitions together against SLOs.

### Exercise 28 — Slow Backend, Fast Client via Cache

The origin DB handler takes 900 ms; a user client sees 30 ms from a CDN HIT. Is there a contradiction?

**Answer:** **No.** The user's request never hit the origin. Separate cache HIT vs. MISS and correlate exact requests rather than comparing mismatched sample sets.

### Exercise 29 — Testing CPU Improvement via Amdahl's Law

A 1,000 ms request spends 100 ms in CPU and 900 ms in I/O. Speeding up CPU 2× with everything else unchanged yields roughly what new total?

**Answer:** \(50+900=950\) ms, a **50 ms = 5%** improvement. Never assume 2× faster CPU code makes the whole HTTP request 2× faster.

### Exercise 30 — Proposing an Investigation Plan

You receive:

~~~text
GET /orders p95 client = 2.2 s
Body size = 3 KB
DNS+TCP+TLS (client) ~90 ms
Gateway upstream duration ~1.9 s
App handler p95 ~1.8 s
CPU utilization ~25%
DB pool acquire p95 ~1.4 s
SQL execution p95 ~60 ms
Error rate rises under high load
~~~

State a hypothesis, at least three metrics to verify, and one safe experiment.

**Answer:** The strongest hypothesis is **DB connection pool wait** dominating the handler; low CPU and short SQL execution align with this, though they do not prove root cause alone. Measure **active/pending/acquire-wait DB pool metrics**, app concurrency and request queues, DB connections/locks/CPU, and errors/timeouts under the same traffic. Controlled experiment: shorten DB connection hold times or tune concurrency/transactions in staging while holding request mix and arrival rate constant, and re-measure **end-to-end p95/p99, pool wait, errors, and DB load**. Do not blindly inflate pool size or optimize compression on 3 KB before confirming.

## 20. Summary

~~~text
                    "HTTP API is slow"
                           |
                           v
                 Define SLI and scope
                           |
                           v
                   Measure many samples
                   p50 / p95 / p99
               status / RPS / errors
                           |
                           v
                 Decompose timing:
       DNS + connect + TLS + TTFB + body + client
                           |
                           v
              Correlate request/traceId
                           |
          +----------------+----------------+
          |                                 |
     Slow client,                      Long server span
     short server span                      |
          |                                 v
          v                      CPU / queue / DB / locks
   Network / proxy / body         GC / cache / dependencies
   client / cache / redirects               |
          |                                 |
          +----------------+----------------+
                           |
                           v
               Form testable hypothesis
                           |
                           v
                 Controlled experiment
                           |
                           v
              Compare latency + throughput
                 + errors + resources
                           |
                           v
                 Keep / rollback / iterate
~~~

**Eight core principles:**

1. **Measure before optimizing.** Turn "slow" into an SLI with an explicit scope, unit, and workload.
2. **TTFB does not equal server CPU time.** It mixes client, network, proxy, and server phases.
3. **Never sum cumulative curl timestamps.** Subtract properly and account for connection reuse, redirects, and HTTP versions.
4. **Separate network from processing using multi-layer measurements.** Cross-check curl/DevTools against gateway, server spans, and CPU/DB/queue/network telemetry.
5. **Read distributions and errors, not averages alone.** p95/p99, RPS, saturation, and timeouts determine real serving ability.
6. **Caching, compression, redirects, retries, content negotiation, and payload sizes** can make similar-looking requests cost vastly different amounts.
7. **Test one hypothesis under controlled conditions**, holding workload and environment comparable, and re-measure alongside correctness, security, and cost.
8. **Fix today's actual bottleneck**, then measure again because the bottleneck often shifts elsewhere.

The ultimate goal is not prettier benchmark numbers. It is making **users and systems complete HTTP operations faster, more reliably, and with accurate semantics**, backed by hard evidence on latency, errors, and resources.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): request/response, representations, content negotiation, 3xx, 304.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation, 304, Cache-Control, and Vary.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing and connection-related behavior.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing and HTTP/2 stream semantics.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC.
- [curl — Everything curl: time measurements](https://everything.curl.dev/usingcurl/verbose/writeout.html): write-out and timing variables.
- [curl manual](https://curl.se/docs/manpage.html): time_namelookup/time_connect/time_appconnect/time_starttransfer/time_total, size_download, speed_download, redirect count.
- [W3C Server Timing](https://www.w3.org/TR/server-timing/): Server-Timing response header and metric durations.
- [W3C Resource Timing](https://www.w3.org/TR/resource-timing-2/): Resource Timing API and privacy restrictions.
- [W3C Navigation Timing](https://www.w3.org/TR/navigation-timing-2/): navigation performance timestamps.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent and distributed trace propagation.
- [OpenTelemetry Concepts](https://opentelemetry.io/docs/concepts/): traces, metrics, spans, and observability.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client APIs and request execution.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ofInputStream, ofString, body handling.
- [Java SE 21 — System.nanoTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic elapsed-time measurement.
- [Java SE 21 — jdk.httpserver](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.httpserver/module-summary.html): lightweight built-in HTTP server for experiments.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): response headers and statuses.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): application metrics/tracing concepts.
- [MDN — Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/Performance_API/Resource_timing): browser resource timing.
- [MDN — Server-Timing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Server-Timing): server-provided timing metadata.
