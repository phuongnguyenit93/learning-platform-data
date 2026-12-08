# Load Testing with Controlled Connection and Request Counts

Load testing Apache Tomcat is not merely "firing as many HTTP requests as possible." A meaningful benchmark must specify **how many connections are opened, how many requests are sent, the request arrival rate, the number of concurrent in-flight requests, the test duration, the input data, and safety limits**. Without these conditions, a result like "Tomcat achieved 10,000 requests/second" is hard to compare and may accidentally measure only HTTP keep-alive, caching, or load-generator limits.

This lesson focuses on **HTTP/HTTPS request load testing on Tomcat Connectors and Java Servlet/Spring MVC applications**. The content is intended for authorized lab or staging environments. A load test can exhaust connection pools, bottleneck databases, or disrupt shared systems, so never direct load traffic at production services or systems you do not own.

After this lesson, you will be able to design experiments that distinguish **connection limits, concurrency limits, request counts, and request rates**; build repeatable scenarios with k6 or wrk2; measure p95/p99 latency, throughput, 5xx errors, Tomcat worker saturation, and JVM/DB metrics; and know when to stop a test, analyze bottlenecks, and report findings honestly.

## 1. Four Commonly Confused Quantities

| Quantity | Common Symbol | Unit | Meaning |
|---|---|---|---|
| Open TCP connections | `C` | connections | Network connections open between client/proxy and HTTP server at a point in time |
| In-flight requests | `L` | requests | Requests sent but not yet completed, potentially queued or executing across layers |
| Total HTTP requests | `N` | requests | How many requests the client actually sends during the measurement window |
| Request arrival rate | `λ` | requests/second | Frequency of incoming requests over time |

Other metrics:

- **Concurrency / virtual users (VUs):** Number of virtual actors in the load generator, **not always equal to TCP connections or concurrent requests**.
- **Throughput:** Number of requests **completed** per second within a window.
- **Latency:** Duration of a request observed from the client until completion, or as defined by the metric.
- **Error rate:** Fraction of requests failing according to the HTTP/business contract, not just socket errors.
- **Offered load:** Load the generator attempts to send.
- **Achieved load:** Load actually generated and processed.

For example, with HTTP/1.1 keep-alive, **one TCP connection can handle hundreds of sequential HTTP requests**. With HTTP/2, multiple streams/requests can run concurrently over a single TCP/TLS connection. Therefore, never write "100 requests = 100 connections" or "20 VUs = 20 Tomcat worker threads."

## 2. Request Path Model into Tomcat

~~~mermaid
flowchart LR
    G[Load generator] --> C[TCP/TLS connections]
    C --> P[Proxy / ingress / LB]
    P --> K[Tomcat Connector]
    K --> W[Executor / Servlet worker]
    W --> A[Filters / Servlet / Spring MVC]
    A --> D[JDBC / downstream / file I/O]
    D --> A
    A --> R[HTTP response]
    R --> G
~~~

When measuring, specify **where load is injected**:

1. **Direct-to-Tomcat:** Measures the Connector and application, bypassing the LB if permitted.
2. **Through-reverse-proxy:** Measures the production-like path, including proxy TLS, connection, and timeout limits.
3. **End-to-end:** From the actual client vantage point through DNS/TLS/ingress to databases or dependencies.

Results from one path cannot be extrapolated automatically to another. For instance, clients may hold 50 connections to ingress while ingress maintains 200 connections to Tomcat, balances across multiple instances, or reuses backend connections under its own policy.

## 3. Connections Do Not Equal Request Counts

With HTTP/1.1 when keep-alive is enabled:

~~~text
TCP connection #1
    GET /items/1   → 200
    GET /items/2   → 200
    GET /items/3   → 200
    ...
    GET /items/100 → 200
    connection closed
~~~

This can be **100 requests over the same connection**. Without connection reuse, the client pays extra TCP handshakes, and with HTTPS potentially extra TLS handshakes per request.

In HTTP/2:

~~~text
One TLS connection (HTTP/2)
    stream #1  GET /items/1
    stream #3  GET /items/2
    stream #5  GET /items/3
    streams may overlap in time
~~~

One connection can carry multiple concurrent in-flight requests; maximum concurrent streams also depend on client/server/protocol settings and proxies. Do not assume an HTTPS port uses HTTP/2 just because TLS is enabled; verify ALPN/protocol negotiation.

**Every load report must state whether HTTP/1.1 or HTTP/2 and connection reuse were used**; otherwise conclusions about `maxConnections` are easily wrong.

## 4. Client-Side and Server-Side May Count Connections Differently

In a load-balanced system:

~~~text
Client A -- TCP #1 --> Ingress
Client B -- TCP #2 --> Ingress
Client C -- TCP #3 --> Ingress

Ingress -- backend TCP #11 --> Tomcat A
Ingress -- backend TCP #12 --> Tomcat A
Ingress -- backend TCP #13 --> Tomcat B
~~~

- **Client connections:** Sockets from clients into ingress.
- **Backend connections:** Sockets from ingress into Tomcat.
- **Tomcat connections:** Sockets managed by the Connector, potentially including idle keep-alive sockets.
- **JDBC connections:** Connections from the app to the database—an entirely separate pool.

When testing Tomcat's `maxConnections`, measure connection counts on the **Tomcat/backend side**, not only at the client. Load balancers pool/reuse, queue, and multiplex traffic so the two sides have different socket totals.

When using HTTP/2 from clients and HTTP/1.1 from ingress to Tomcat, separating both sides is even more critical. An "open TCP connections" metric on the load generator alone does not describe the full path.

## 5. VU Count Differs from Connections and Concurrency

A **virtual user** in k6 or JMeter executes a loop of actions:

~~~text
VU #1: login → GET catalog → think 2s → POST cart
VU #2: GET catalog → think 1s → GET details
VU #3: GET health → finish
~~~

A single VU can:

- Open one connection and reuse it across multiple requests.
- Open additional connections when hitting multiple hosts.
- Issue requests sequentially or in parallel if scripted.
- Wait during "think time" without sending new requests.
- Use HTTP/2 multiplexing if supported by the runtime/client.
- Encounter redirects or retries, making HTTP request counts exceed business iterations.

Therefore, **20 VUs only caps the actors in a closed workload model**; it does not guarantee exactly 20 TCP sockets, 20 HTTP requests/second, or 20 in-flight requests at all times.

## 6. Total Requests Differ from Request Rate

Two tests both sending **6,000 requests** exert very different pressure:

| Test | Total Requests | Duration | Target Average Arrival Rate |
|---|---:|---:|---:|
| A | 6,000 | 60 seconds | 100 requests/second |
| B | 6,000 | 600 seconds | 10 requests/second |
| C | 6,000 | 10 seconds | 600 requests/second |

Test C may exhaust Tomcat workers, the DB pool, or socket backlog, whereas Test B is mild. **An exact total request count does not substitute for bounding RPS or concurrency.**

Conversely, capping RPS for 2 minutes produces near the expected volume only if the load generator keeps up, drops no iterations, and each iteration issues the exact number of requests you assume. Reports must state **actually sent** and **actually completed responses**, not only configured scenario targets.

## 7. Open Workloads vs. Closed Workloads

Two load-generation models:

**Closed workload (fixed VU count):**

~~~text
VU1: request -- response -- think -- request
VU2: request ------ response -- request
VU3: request -- response ---- think -- request
~~~

Each VU typically waits for a response before continuing. When the server slows down, VUs stall and the **request arrival rate drops automatically**. This model suits simulating a bounded number of concurrent users and session-based flows.

**Open workload (scheduled arrival rate):**

~~~text
time:  0.00  0.01  0.02  0.03  0.04 s
send:   R1    R2    R3    R4    R5
responses may finish later or overlap
~~~

The rate scheduler attempts to launch requests/iterations on schedule regardless of whether previous requests have finished; it requires enough VUs and generator capacity to maintain the rate. This is useful for testing SLOs at a target throughput.

**Both require safety caps.** Open arrival-rate loads can drive in-flight counts up rapidly when the backend slows down. Set `maxVUs`, test duration, thresholds, and external abort conditions in case of system distress.

## 8. Little's Law: Relating Throughput and In-Flight Requests

In a relatively stable system, Little's Law states:

\[
L \approx \lambda \times W
\]

Where:

- `L`: average number of jobs/requests inside the boundary under observation.
- `λ`: average arrival/completion rate in steady state.
- `W`: average residence time per request across the same measurement boundary.

For example, at **400 requests/s** and an average latency of **0.15 s**:

\[
L \approx 400 \times 0.15 = 60 \text{ requests}
\]

On average, roughly 60 requests must be in-flight simultaneously to sustain that rate in steady state. If latency rises to 0.5 s at the same 400 rps, average concurrency climbs to around 200 requests.

**Do not plug p99 latency directly into the mean formula** and treat the result as exact; Little's Law relates averages over the same boundary and steady-state conditions. Under server overload, timeouts, or traffic bursts, also inspect queue lengths and dropped requests.

## 9. When Connection Limits Throttle Request Rate

In a non-pipelined HTTP/1.1 test, suppose there are **50 TCP connections**, each carrying at most one in-flight HTTP request while awaiting a response. If average service time is 100 ms with zero think time:

~~~text
50 connections × (1 / 0.1 s) ≈ 500 requests/s
~~~

This is an **idealized throughput ceiling** based on wait time, not a guarantee, because network delay, client scheduling, server queues, and connection management also apply.

To reach 1,000 requests/s at the same 100 ms latency, roughly 100 concurrent in-flight requests are needed on average. With HTTP/2 multiplexing, however, far fewer **TCP connections** are needed to hold 100 in-flight requests; stream/concurrency limits and server execution constraints still apply.

Therefore, **pinning 20 concurrent connections while demanding 2,000 requests/s** may be physically impossible in an HTTP/1.1 test even if Tomcat still has ample CPU. Verify compatibility among target rate, concurrency, and latency.

## 10. Tomcat Connector Limits

An HTTP/1.1 NIO Connector typically exposes parameters that must be distinguished:

| Parameter | General Role | Common Misconception |
|---|---|---|
| `maxConnections` | Limit on connections accepted/managed by the Connector | Not completed HTTP requests per second |
| `maxThreads` | Worker thread cap when the Connector uses its internal executor | May not take effect as expected if a shared Executor is configured |
| `minSpareThreads` | Desired idle thread floor per executor behavior | Not minimum requests processed |
| `acceptCount` | TCP accept/listen backlog length, OS-dependent | Not an unbounded servlet request queue |
| `connectionTimeout` | Wait timeout on a connection per connector/protocol | Not a full controller/SQL timeout |
| `keepAliveTimeout` | Idle wait for the next request on a keep-alive connection | Not equal to request processing timeout |
| `maxKeepAliveRequests` | Limit on HTTP requests permitted per keep-alive connection | Not total requests in a load test |

Reference configuration example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="2000"
    maxThreads="200"
    minSpareThreads="20"
    acceptCount="100"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
~~~

**These numbers are lab illustrations, not recommended production tuning.** Effective behavior depends on Tomcat version, protocol handler, executor, OS limits, cgroups, and reverse proxies. For HTTP/2, inspect stream limits and worker allocation separately.

Changing `maxConnections` or `acceptCount` **does not make Tomcat process requests faster** if the real bottleneck is SQL, CPU, or lock contention.

## 11. Socket Backlog and Accept Queue Are Not Application Queues

A new connection passes through stages such as:

~~~text
TCP connection attempt
    |
    v
OS networking queues / listen backlog
    |
    v
Tomcat accepts socket
    |
    v
Connector/TLS/HTTP parsing
    |
    v
Executor worker / Servlet
    |
    v
Application response
~~~

When Tomcat or the OS saturates:

- New connections may be refused, time out, or stall.
- A reverse proxy may return 502/503/504 depending on failure mode.
- The TCP backlog may be capped or adjusted by OS settings.
- HTTP requests on existing keep-alive connections behave differently from brand-new connections.

**`acceptCount` relates to the socket backlog**, not a durable Redis-like queue storing HTTP requests for Servlets to process later. Do not compare it directly to requests/second while ignoring keep-alive and OS limits.

## 12. MaxThreads and the JDBC Pool Are Separate Limits

Suppose Tomcat has `maxThreads=200` and the JDBC pool has `maximumPoolSize=30`. If 150 requests run slow SQL concurrently, many workers wait for pool connections even though Tomcat has 200 workers. Scenario:

~~~text
Tomcat active worker threads: 150
JDBC connections active:     30 / 30
JDBC connection waiters:    120
CPU utilization:            25%
HTTP p99 latency:            high
~~~

These signals point to a database/pool bottleneck rather than missing CPU or Tomcat workers. Raising `maxThreads` to 400 simply allows more requests to queue on JDBC and worsens contention.

During tests, record auxiliary limits:

- JDBC pool maximum connections and borrow timeout.
- Database connection, CPU, and locking capacities.
- Outbound HTTP client max connections and timeouts.
- Reverse proxy rate limiters and connection caps.
- JVM heap, CPU quota, GC, and file descriptor limits.

**A Tomcat load test inherently measures bottlenecks across the entire request path**, unless the endpoint is intentionally isolated to the Connector/Servlet.

## 13. Choose Test Endpoints by Objective

Never draw all conclusions from a single endpoint.

| Endpoint | Characteristics | Analysis Purpose |
|---|---|---|
| `GET /health/fast` | Tiny response, no DB, minimal caching | HTTP stack / Connector baseline |
| `GET /api/items/{id}` | DB/cache read, JSON response | Realistic read workload |
| `POST /api/cart` | Session or DB transaction | Write path, concurrency, and consistency |
| `GET /api/report` | Heavy CPU/DB | Saturation and timeouts |
| `GET /static/app.js` | Static resource/cache | Network, caching, and response sizes |
| `GET /api/stream` | Long-held response | Active connections, streaming/backpressure |

A **200 on `/health` does not prove checkout meets its SLO**. Conversely, a slow DB endpoint does not prove the Tomcat Connector is defective.

For POST requests, use **test tenants/data**, cleanup, and idempotency to avoid creating real orders or payments. Never load test production order/payment endpoints without authorization and transaction isolation.

## 14. Load Scenarios Need a Workload Contract

Before running, write a "contract" table:

| Field | Lab Example | Why Needed |
|---|---|---|
| Environment | Isolated staging | Avoid affecting real users |
| Target | `https://shop-staging.example.test` | Identifies authorized target system |
| Protocol | HTTP/1.1 over TLS | Interprets socket reuse accurately |
| Endpoint mix | 80% GET items, 20% GET details | Approximates intended workload |
| Arrival target | 100 requests/s | Quantitative offered load |
| Concurrent connections target | Max 50 HTTP/1.1 client connections | Avoid confusing with VUs |
| Duration | 30s warm-up, 120s measure, 30s cooldown | Separates initial JIT/GC effects |
| Latency SLO | p95 under 300ms | Pass/fail criterion |
| Error budget | HTTP 5xx under 0.1% | Quality threshold |
| Abort condition | DB latency/CPU/memory exceeds guardrail | Staging safety |
| Ownership | Team responsible for test approval | Ensures monitoring and kill switch |
| Data | Read-only test data | Minimizes side effects |

Values are illustrative; replace them with your application and infrastructure SLOs/capacities. **Not all load tools control "connections" and "RPS" independently**, so choose the right tool and verify achieved behavior before claiming both were controlled.

## 15. Controlling Total Requests, In-Flight Count, and Arrival Rate

Three different goals require three different constraints:

1. **Fixed total requests:** Send exactly `N` logical requests, e.g. 10,000, with a concurrency cap; duration depends on service speed.
2. **Fixed concurrency:** Maintain `V` actors or pending requests; total requests depend on duration/latency.
3. **Fixed arrival rate:** Attempt to launch `R` iterations/s; concurrency fluctuates with latency within VU/budget caps.

If one iteration makes **two HTTP requests**, 100 iterations/s generates roughly 200 HTTP requests/s before redirects/retries. If the tool auto-follows redirects, one `GET` in the script can produce multiple wire-level HTTP requests.

To measure a single target accurately:

- Each iteration should issue **one explicit HTTP request** if you want iterations/s to approximate HTTP requests/s.
- Disable redirects or account for redirects separately if outside the contract.
- Disable silent automatic retries unless every attempt is reported.
- Record client request counters alongside server access logs/request counters.
- Track failed, dropped, and scheduled-but-unexecuted iterations.
- Do not relax test rigor merely because the client fails to keep up with the target.

## 16. Separate Client, Proxy, and Server Boundaries When Reporting Metrics

At the same time, you might observe:

~~~text
Load generator attempted:   12,000 iterations
Client HTTP requests sent:  11,900
Proxy requests received:   11,900
Tomcat access log entries: 11,700
Application 2xx responses: 11,620
Application 5xx responses:     80
Proxy timeouts before Tomcat:  200
~~~

In this illustrative example, **12,000 iterations cannot be reported as 12,000 requests successfully handled by Tomcat**. Account for discrepancies, per-layer timeouts, redirects, connection errors, and response codes.

When a CDN/cache/proxy is in path:

- A proxy can return 304/429/503 without touching Tomcat.
- A cache can return 200 without hitting the backend.
- Backend retries can **increase requests reaching Tomcat** relative to client requests.
- A request that timed out at the proxy may still keep running in the Servlet/DB if cancellation is not propagated.

Therefore, collect timestamps, status codes, and safe correlation IDs, ensuring **identical time windows and endpoint mixes** when reconciling counts.

## 17. k6: Bounding Virtual Users in a Closed Workload

k6 is a scriptable load testing tool; a simple test can hold VUs constant:

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    steady_users: {
      executor: 'constant-vus',
      vus: 20,
      duration: '2m',
      gracefulStop: '20s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<400'],
  },
};

const TARGET = __ENV.TARGET_URL || 'http://127.0.0.1:8080';

export default function () {
  const response = http.get(
    TARGET + '/health/fast',
    { redirects: 0 },
  );
  check(response, { 'HTTP 200': (r) => r.status === 200 });
  sleep(1);
}
~~~

This example caps **20 VUs**, not "exactly 20 TCP connections" or "20 requests/s":

- After each request completes, each VU sleeps 1 second.
- When responses slow down, total iterations/s drops.
- Requests may reuse connections.
- `http_req_duration` measures the HTTP request phase per k6's metric definition, not the full iteration including `sleep`.
- Redirects are disabled so one `http.get` does not trigger extra GET chains.
- Replace `TARGET_URL` only with an endpoint you are authorized to test.

To test login/session/cookie flows, build a dedicated data/flow model rather than extrapolating from a health endpoint.

## 18. k6: Setting Request Rate with `constant-arrival-rate`

When the goal is **100 HTTP requests/second** on a simple one-request-per-iteration endpoint, use an arrival-rate executor:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    fixed_rate: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 30,
      maxVUs: 100,
      gracefulStop: '20s',
    },
  },
  thresholds: {
    http_req_failed: [{ threshold: 'rate<0.005',
      abortOnFail: true, delayAbortEval: '30s' }],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0'],
  },
};

const TARGET = __ENV.TARGET_URL || 'http://127.0.0.1:8080';

export default function () {
  const res = http.get(
    TARGET + '/health/fast',
    {
      redirects: 0,
      timeout: '5s',
      tags: { endpoint: 'health-fast' },
    },
  );
  check(res, { 'status is 200': (r) => r.status === 200 });
}
~~~

**Understand each bound precisely:**

- `rate=100` and `timeUnit=1s` instructs k6 to **attempt starting 100 iterations per second**. With one request per iteration, the target is roughly 100 HTTP requests/s.
- `preAllocatedVUs=30` allocates initial VUs; `maxVUs=100` caps **the maximum VUs usable**, not TCP sockets.
- If the server slows down or VUs run out, `dropped_iterations` occurs; actual request count falls below target.
- If client CPU, file descriptors, or network saturate, the arrival scheduler cannot keep pace either.
- Checking 200 catches business/routing errors even when HTTP transport failures remain low.
- `abortOnFail` and thresholds evaluate only client-side metrics; **still monitor system guardrails** like DB health, heap, and memory.
- A GET might return 304 or a redirect depending on the app; this example strictly expects 200 per the lab endpoint contract.

This script **does not simultaneously cap open TCP connections at 50**. To control both connection count and request rate on an HTTP/1.1 endpoint, see wrk2 below or manage the client's connection pool and measure directly.

## 19. Running k6 Safely and Reading Key Metrics

Run only against staging/lab:

~~~bash
TARGET_URL=http://127.0.0.1:8080 k6 run fixed-rate.js
~~~

The filename `fixed-rate.js` refers to a separate lab file, not a file created by this lesson. On Windows PowerShell, setting environment variables before a command differs from bash; use the corresponding shell syntax.

Metrics to record:

| k6 Metric | Meaning and Interpretation |
|---|---|
| `http_reqs` | Total HTTP requests sent per k6 |
| `http_req_duration` | HTTP request duration metric; inspect avg/p95/p99 |
| `http_req_failed` | Fraction of failed requests per response callback/expected statuses |
| `iterations` | Script iterations completed |
| `dropped_iterations` | Iterations that could not start on schedule due to capacity |
| `vus`/`vus_max` | Virtual users, not socket count |
| `http_req_connecting` | Time spent establishing TCP connections when needed |
| `http_req_tls_handshaking` | Measured TLS handshake cost |
| `data_received`/`data_sent` | Bytes received/sent from the client perspective |
| `checks` | Application-logic assertion outcomes |

**Do not treat `iterations/s` as RPS if each iteration issues multiple HTTP calls.** Do not use `vus_max` as proof of how many sockets were opened. Reconcile request counts between k6 and Tomcat access logs.

In steady-rate tests, `dropped_iterations > 0` signals that **the intended rate was not fully generated**, even if completed responses look clean.

## 20. k6: How Are Connections Reused?

k6 has options affecting connection reuse, though they do not turn VUs into exact socket quotas:

- **Default:** The client can reuse HTTP keep-alive connections depending on transport and target.
- **`noConnectionReuse`:** When enabled, restricts reusing TCP connections across HTTP requests as supported by k6, increasing handshakes.
- **`noVUConnectionReuse`:** Affects reuse across iterations of a single VU per your k6 version's behavior.

Verify exact option semantics against the **exact k6 version** in your lab. Do not enable `noConnectionReuse` just to force connection churn when your goal is measuring throughput under realistic keep-alive traffic.

To verify:

1. Check negotiated protocol via client, debug, or ingress metrics.
2. Observe established TCP connections on the load generator.
3. Observe actual connection counts on the Tomcat Connector.
4. Compare `http_req_connecting` and `http_req_tls_handshaking`.
5. Check whether the proxy backend pool changes.

Conclusions must state whether the test targeted **realistic production connection reuse or worst-case new-connection churn**.

## 21. wrk2: Controlling HTTP/1.1 Connections and Target RPS Simultaneously

A tool capable of controlling **both client connections and request rate** is **wrk2**, the rate-limited variant of wrk. On a build supporting `-R`, for example:

~~~bash
wrk -t2 -c50 -d120s -R100 --latency \
  http://127.0.0.1:8080/health/fast
~~~

**Important note:** The binary is often named `wrk` even when built from **wrk2**. Upstream `wrk` **does not support `-R`**; check `wrk --help` before running to confirm you are running wrk2.

Flags:

- `-t2`: Two client load-generating threads.
- `-c50`: Targets maintaining up to 50 HTTP client connections per wrk2 behavior.
- `-d120s`: Runs for approximately 120 seconds.
- `-R100`: wrk2 target rate of 100 requests/second.
- `--latency`: Prints latency distribution statistics when supported.

**Do not claim "maintained exactly 50 established sockets for all 120 seconds" solely from `-c50`.** Connection errors, keep-alive/server closes, warm-up, and proxy pooling can change actual open sockets. Measure client and server counters directly.

wrk2 works well for relatively simple HTTP/1.1 endpoints and rate-limited tests. For logins, multi-step journeys, browser behavior, HTTP/2, or complex cookies, pick a tool supporting those protocols/workloads and measure real connection counts instead of inferring from CLI flags.

## 22. wrk2 and Coordinated Omission

A classic benchmarking flaw is **coordinated omission**: when the server stalls, closed-loop clients wait for the in-flight request to finish and fail to send requests that would have arrived during the stall. If the tool averages only requests actually sent/completed, latency appears artificially good.

Example:

~~~text
Expected load: one request every 10 ms
Server pause: 500 ms

Closed-loop generator:
  request A stalls 500 ms
  requests "due" during that window are never sent

Open-loop scheduled load:
  arrivals remain scheduled within tool limits
  backlog and bad tail latency are exposed clearly
~~~

wrk2 includes statistical latency correction tied to the target rate to reduce coordinated omission bias. Even so, results depend on **the generator's ability to keep pace**, the network, and the tool build.

When reporting:

- Distinguish directly measured latency from scheduled/corrected latency if the tool reports both.
- Present target RPS, achieved RPS, and timeouts/errors.
- Record tool, version, flags, and protocol.
- Never compare p99 numbers from two tools with different latency definitions without annotation.

## 23. Fixed Total Requests: Example with `hey`

If the primary goal is sending **N requests** at bounded concurrency, `hey` works well for simple HTTP load tests:

~~~bash
hey -n 1000 -c 20 \
  http://127.0.0.1:8080/health/fast
~~~

Flags:

- `-n 1000`: Total requests the tool **attempts to send**.
- `-c 20`: Configured worker/concurrency level.
- Actual duration and RPS depend on latency and performance, not locked to a target RPS.
- Do not treat `-c 20` as proof of exactly 20 open TCP connections at every moment.
- Inspect actual results, errors, and behavior of the installed `hey` version.

This test is useful for verifying fixed request totals; to test a **fixed target RPS** or **exact connection count**, use additional controls or another tool.

Never confuse `-n` with user sessions. One user may issue many requests, and one request may traverse multiple proxies.

## 24. ApacheBench and JMeter: Useful When Limitations Are Understood

**ApacheBench (`ab`)** typically uses `-n` total requests, `-c` concurrent requests, and `-k` keep-alive:

~~~bash
ab -n 1000 -c 20 -k \
  http://127.0.0.1:8080/health/fast
~~~

This is a basic HTTP lab tool, not ideal for all TLS, HTTP/2, or user-journey tests. `-c 20` caps outstanding requests in the tool's loop rather than enforcing a fixed RPS; enabling `-k` changes connection reuse.

**Apache JMeter** suits multi-step HTTP workflows, logins, cookies, and CSV test data. However:

- Thread/user count does not equal TCP socket count.
- Throughput timers or arrival thread groups must be configured and calibrated properly.
- Heavy assertions and GUI listeners can throttle the generator.
- Run non-GUI or distributed mode when needed per tool guidelines and infrastructure capacity.
- Never leave GUI listeners storing full response bodies across millions of requests.

Choose tools to match experimental requirements rather than assuming "a tool with many VUs" automatically simulates exact connections and request rates.

## 25. When Testing New-Connection Churn

Some failures occur only when clients **repeatedly open new connections**:

- Rising TCP/TLS handshake CPU cost.
- File descriptor or ephemeral socket exhaustion.
- Reverse proxy connection pool failing to reuse sockets.
- Growing accept queues and connection timeouts.
- NAT/firewall state table exhaustion at the network layer.

Two contrasting tests are sometimes needed:

| Test | Reuse | Goal |
|---|---|---|
| Realistic keep-alive | Reuses connections across many requests | Throughput/latency of normal traffic |
| Connection churn | Opens new connections at a controlled rate | Accept, TLS, and FD limits and failure behavior |

**Do not run high-rate connection churn on production.** Run only in isolated staging with capped request totals, connection creation rates, and duration while monitoring FDs, CPU, and TLS. If the client supports HTTP/2, verify whether it is multiplexing before interpreting results as "new connection per request."

Never write scripts opening tens of thousands of sockets indefinitely; the goal here is **measurement and safety**, not resource exhaustion.

## 26. Test Matrix to Separate Connection Limits from Rate Limits

Example staging matrix for a short GET endpoint:

| Case | Client Connections (HTTP/1.1) | Target RPS | Duration | Question |
|---|---:|---:|---:|---|
| A | 10 | 50 | 120s | Low baseline |
| B | 10 | 200 | 120s | Are 10 connections enough as latency rises? |
| C | 50 | 200 | 120s | Does increasing connections relieve the bottleneck? |
| D | 50 | 500 | 120s | At higher rate, do client and server keep up? |
| E | 100 | 500 | 120s | Compare against D to isolate the bottleneck |
| F | 100 | 800 | 120s | Locate the knee point before overload |

Use these numbers **only if staging authorizes this budget** with guardrails. For HTTP/2, replace connection semantics in the table with connection/stream concurrency semantics; never compare two protocols under a shared "50 connections" label without explanation.

Keep workload, response size, DB state, cache conditions, and server resources constant across cases. Include cooldown between runs; lingering GC or warm caches from an earlier case can skew results.

## 27. Baseline, Warm-Up, Steady-State, and Cooldown

A test run should separate phases:

~~~text
0–30 s:       Warm-up, JIT/class loading/caches
30–150 s:     Steady measurement window
150–180 s:    Cooldown / no new load
~~~

These durations are illustrative, not mandatory standards. For short 120-second tests, you can run warm-up separately before running the steady-state measurement command under identical initial conditions.

Avoid:

- Mixing cold-start JIT spikes into steady-state latency unintentionally.
- Missing GC pauses because runs are too short.
- Starting the next case before DB pools and queues recover.
- Comparing runs with different cache hit ratios.
- Letting background cron jobs overlap only one test case.
- Failing to clean test data, causing cumulative distortion.

If your goal is **cold-start under load**, document it as a distinct experiment from steady-state capacity.

## 28. Safety Guardrails Before Pressing Run

Every load test needs an authorized **load budget**:

1. Identify the staging host/namespace, target IP/hostname, and network path.
2. Obtain approval from application, database, and platform owners if infrastructure is shared.
3. Cap **target RPS, VUs/connections, duration, and retries**.
4. Have an immediate stop mechanism and an on-call owner watching.
5. Use non-PII datasets that never trigger real emails, SMS, or payments.
6. Restrict POST endpoints and prepare cleanup/idempotency.
7. Monitor CPU quota/throttling, RSS/cgroup memory, GC, DB pool wait, and 5xx rates.
8. Monitor generator CPU, FDs, and network to detect when the client becomes the bottleneck.
9. Never expose JMX, Manager, or Tomcat debug ports publicly.
10. Abort and recover immediately if errors exceed thresholds or shared dependencies degrade.

An illustrative guardrail: abort if DB pool wait rises continuously, Tomcat 5xx climbs, or staging impacts shared infrastructure. **Exact numeric thresholds must come from your organization's SLOs**, not copied blindly from this lesson into production.

## 29. Separating Client Capacity from Tomcat Capacity

Load generators have limits too:

- CPU for TLS/HTTP encoding and JS scripting.
- TCP sockets, ephemeral ports, and file descriptors.
- Network bandwidth and packet loss.
- Garbage collection inside the tool runtime itself.
- DNS resolution or proxy settings.
- OS scheduler/timer resolution.
- Overhead from writing CSV/logs or running GUI listeners.
- Container limits on the load generator.

Signs **the client cannot keep up**:

~~~text
Target rate:           500 rps
Actual offered rate:   310 rps
dropped_iterations:    increasing
Client CPU:            saturated
Tomcat busy threads:   low
DB pool:               mostly idle
~~~

In this state, do not conclude "Tomcat maxes out at 310 RPS." Scale the generator, reduce script overhead, or use distributed generators within approved limits, then **remeasure**.

Signs **Tomcat/backend is saturated** look different:

~~~text
Target offered rate:   500 rps
Generator stable:      yes
Server p99:            rising
Tomcat busy threads:   near limit
DB waits:              rising
5xx/timeouts:          increasing
~~~

Here, analyze the application, DB, and Connector rather than just scaling the load generator.

## 30. Impact of HTTPS and HTTP Protocol on Results

An HTTPS test differs from plain direct HTTP in:

- TLS handshakes and session resumption.
- Certificate validation and hostname/SNI checks.
- ALPN negotiation for HTTP/2.
- Cipher/provider/JDK choices and CPU overhead.
- Proxy routing differences.
- Keep-alive and idle timeouts.
- HTTP/2 concurrent streams and flow control.
- Header compression and payload compression.

Document explicitly:

~~~text
Client -> ingress:    HTTPS, HTTP/2
Ingress -> Tomcat:    HTTP/1.1 keep-alive
TLS termination:      ingress
Hostname / SNI:       shop-staging.example.test
Response compression: enabled
~~~

Only when comparing identical protocols and paths can you conclude that a tuning change actually worked. **Never use `curl -k` or disable certificate verification to make a benchmark "pass" if it hides a TLS configuration bug.**

## 31. Controlling Redirects, Retries, and Caching to Bound Request Counts

Common causes of request count drift:

- HTTP 301/302/307/308 redirects from HTTP to HTTPS or login.
- Reverse proxy upstream retries on status/timeout.
- HTTP clients automatically retrying connection resets/timeouts.
- Browsers loading extra CSS, JS, images, and favicon assets.
- Applications issuing extra redirects or calls per workflow.
- CDNs serving cache hits without reaching Tomcat.
- Retries inside application JS or load scripts.

Simple tests aiming for **1 iteration = 1 GET** must disable redirect following and automatic retries, or measure and report all actual requests.

For user-journey simulations, **do not strip out redirects and retries just for clean numbers**. Keep realistic behavior and report total business journeys, HTTP requests per journey, retries, and cache hit/miss rates so metrics remain explainable.

## 32. JMX: Observing Connector and Request Counters

Client-side throughput alone is insufficient. To locate bottlenecks in Tomcat, measure the exact **instance and Connector**.

| MBean / Metric Group | Common Signals | Question to Answer |
|---|---|---|
| `Catalina:type=ThreadPool,...` | `currentThreadCount`, `currentThreadsBusy`, and Executor counters per implementation | Are worker threads saturated? |
| `Catalina:type=GlobalRequestProcessor,...` | `requestCount`, `errorCount`, `processingTime`, `bytesSent` | How many requests did Tomcat actually process? |
| Connector/protocol | Supported connection counters | How are backend connection counts changing? |
| JVM Memory/GC | Heap used, GC pauses, allocation rate | Is JVM causing latency spikes? |
| JVM Threading | Thread counts, blocked/waiting threads | Is there contention or thread leaks? |
| Context/Manager | Active sessions, session expiration | Is session state impacting workload? |

Exact ObjectNames and attributes **are not identical** across Tomcat 9, 10.1, 11, protocol handlers, and shared Executors. Inspect actual MBeans on your target JVM rather than assuming a missing attribute means the server is idle.

Never expose unauthenticated remote JMX to the Internet for benchmarking. Use a metrics exporter or authenticated JMX client compliant with security policy.

## 33. Verifying Connections at the OS Level

OS socket counters help verify **open TCP connections**. Read-only commands on an authorized Linux lab machine:

~~~bash
ss -s
ss -tan state established '( sport = :8080 )'
ulimit -n
~~~

Caveats to remember:

- `ESTABLISHED` sockets may be idle in keep-alive.
- HTTP/2 multiplexes many streams onto a single TCP socket.
- Client→ingress sockets do not equal ingress→Tomcat sockets.
- One host may receive traffic from multiple sources; filter by IP/port/PID.
- Container network namespaces differ from the host view.
- Shell `ulimit -n` is not necessarily the Tomcat service's FD limit.
- `TIME_WAIT`/`CLOSE_WAIT` sockets are not active running requests.

On Windows, use `Get-NetTCPConnection` filtered by `LocalPort`/PID as permitted. Always record **layer, timestamp, protocol, and socket state** when reporting connection counts.

## 34. Access Logs Help Reconcile Request Counts

Tomcat's `AccessLogValve` can record method/path, status, response bytes, and processing time. Illustrative snippet:

~~~xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="localhost_access_log"
    suffix=".txt"
    pattern='%h %t "%r" %s %b %D' />
~~~

In common Tomcat builds, `%D` logs request processing duration in milliseconds. Confirm exact pattern semantics on your running Tomcat version.

**Never log session cookies (`JSESSIONID`), `Authorization` headers, raw tokens, or PII** just for testing. File logging and log shipping also consume CPU and disk I/O; keep logging identical across cases for fair comparison.

Access logs may miss socket failures, TLS handshake errors, or proxy 502s that fail before reaching Tomcat. Reconcile client attempted requests, proxy counters, Tomcat `requestCount`, and log entries over the exact same time window.

## 35. Monitoring JVM and Dependencies in Parallel

| Layer | Metrics | Diagnostic Clue |
|---|---|---|
| Generator | Achieved RPS, CPU/network, dropped iterations | Is the client keeping up? |
| Proxy/LB | Backend connections, retries, 502/503/504 | Is congestion before or after Tomcat? |
| Tomcat | Busy threads, connections, `requestCount`/errors | Is the Connector/Executor saturated? |
| JVM | CPU quota/throttling, GC, heap, thread states | CPU, GC, or lock contention? |
| Application | Per-route p95/p99, business errors | Which endpoint is slow? |
| JDBC pool | Active/idle/pending, borrow wait | Are workers waiting on the pool? |
| Database | Query latency, locks, CPU, connection limit | SQL or DB bottleneck? |
| Outbound client | Pool wait, retries, 429/5xx | Is a downstream service saturated? |

If Tomcat busy threads are high while CPU is low and JDBC pool waiters rise, do not blindly increase `maxThreads`. If generator CPU hits 100% and `dropped_iterations` climbs while Tomcat is idle, concluding "Tomcat hit max throughput" is equally wrong.

JFR and thread dumps help, but capture them in bounded windows and assess overhead.

## 36. Capacity Is What Meets SLOs, Not Target RPS

As offered load rises, a system hits a **knee point**: latency and error rate surge while achieved throughput barely increases.

Illustrative **synthetic figures**:

| Target RPS | Achieved RPS | p95 | p99 | Error Rate |
|---:|---:|---:|---:|---:|
| 50 | 50 | 70 ms | 110 ms | 0% |
| 100 | 100 | 110 ms | 170 ms | 0% |
| 200 | 199 | 180 ms | 280 ms | 0.1% |
| 300 | 298 | 310 ms | 700 ms | 0.3% |
| 400 | 321 | 1,800 ms | 4,000 ms | 3% |
| 500 | 314 | 5,000 ms | 8,000 ms | 12% |

If the SLO is p95 under 300 ms and errors under 0.5%, the 300 RPS case already misses the latency target. **Never report capacity as 500 RPS when achieved RPS is 314 with 12% errors.**

Results from a tiny health endpoint do not represent full checkout/API behavior. Document workload mix, response size, DB state, cache hit ratio, CPU/memory, and test timestamp.

## 37. Error Rate and Latency: Define Denominators Explicitly

Distinguish error categories:

- **Transport:** TCP connect/reset, TLS failure, request timeout with no HTTP response.
- **HTTP 4xx:** Bad test data/auth or expected business rejection.
- **HTTP 429:** Rate limiter response per policy.
- **HTTP 5xx:** Application, Tomcat, proxy, or dependency error.
- **Semantic failures:** HTTP 200 with incorrect business body/response.
- **Dropped iterations:** Scheduled requests never actually sent.

Reports should separately list attempted requests, responses received, 2xx/4xx/5xx counts, transport errors, and dropped iterations. If "5xx rate" is computed over HTTP responses, state explicitly that transport errors are excluded from that denominator.

For latency:

1. Collect p50, p95, p99, and timeout distributions.
2. Specify whether latency is client end-to-end or server processing time.
3. Verify whether the tool excludes timed-out requests from percentiles.
4. Never substitute mean for tail latency.
5. Do not infer reliable p99.9 values from too few samples.
6. Record protocol, retry/redirect rules, and the measurement window.

Base conclusions on **offered and achieved load** plus explicit metric definitions, not a single flattering p99 chart.

## 38. Load Test Types to Keep Separate

| Test Type | Purpose | Constraints to Maintain |
|---|---|---|
| Smoke | Verify tooling, scripts, endpoints | Minimal requests, no congestion |
| Baseline | Measure stable low-load behavior | Fixed rate and duration |
| Step load | Locate knee point | Stepped increases with cooldowns |
| Spike | Simulate bursts | Capped rate, connections, and duration |
| Soak | Detect GC, memory, or resource growth | Moderate rate, long window with monitoring |
| Connection churn | Observe TCP/TLS accept pressure | Capped new connections/s and requests |
| Recovery | Measure post-spike recovery | Drop back to baseline, watch queue draining |

Separate warm-up, steady-state, and cooldown. Never start a new case while DB pools, JVMs, or queues have not recovered, and never run all test types unattended in one giant run.

## 39. Lab A: Bounding Arrival Rate with k6

**Environment:** Isolated staging, harmless `GET /health/fast` endpoint, recorded Tomcat/JDK/quota settings.

1. Confirm authorized hostname/port and HTTP path through proxy.
2. Use k6 `constant-arrival-rate` from Section 18, starting at 25 iterations/s.
3. Verify each iteration executes one HTTP GET with no retries or redirects.
4. Collect `http_reqs`, `iterations`, `dropped_iterations`, 2xx/5xx, and latency.
5. If within budget, step to 50 and then 100 iterations/s in separate runs.
6. Keep app version, data, cache state, and duration constant across cases.
7. Collect Tomcat JMX, OS socket counts, CPU/GC, and DB pool metrics.
8. Abort if guardrails trip; never step higher if shared services degrade.
9. Record achieved RPS and percentiles over the same steady-state window.
10. Conclude target met only if the generator did not drop significant iterations.

**Illustrative** log template, not real measurements:

~~~text
Target:                     100 iterations/s
Requests/iteration:            1
Steady duration:             120s
Theoretical request target: ~12,000
Actual requests:           11,990
Dropped iterations:            10
2xx:                       11,950
5xx:                           40
p95/p99:                (fill from measurements)
Busy threads:           (fill from Tomcat JMX)
~~~

Never fabricate missing p95/p99 values. If the tool cannot maintain the rate, report "failed to achieve offered load" instead of claiming the server passed an SLO at an unattained rate.

## 40. Lab B: Holding Connections Constant While Varying Target RPS

Use wrk2 or a tool with an **HTTP/1.1 client connection cap and request-rate limiter** after verifying the binary/version.

~~~text
A: 10 connections,  50 RPS, 120s
B: 10 connections, 100 RPS, 120s
C: 50 connections, 100 RPS, 120s
D: 50 connections, 200 RPS, 120s
~~~

1. Verify the binary supports `-R` and target HTTP/1.1.
2. Run each case with warm-up/cooldown within approved budget.
3. Measure actual `ESTABLISHED` sockets on generator, ingress, and Tomcat.
4. Collect target/achieved rate, HTTP status codes, timeouts, p95/p99, and request totals.
5. Cross-check JMX Connector, `GlobalRequestProcessor`, and access logs.
6. If raising C helps maintain target RPS, client concurrency was limiting rate.
7. If raising C does not improve throughput, investigate CPU, DB, lock, or proxy bottlenecks.
8. If the generator saturates, fix the generator and rerun.

Never use HTTP/1.1 wrk2 results to draw direct conclusions about HTTP/2 stream multiplexing limits.

## 41. Lab C: Fixed Total Requests

Against an authorized test endpoint:

~~~bash
hey -n 1000 -c 20 \
  http://127.0.0.1:8080/health/fast
~~~

- `-n` sets intended total requests.
- `-c` sets tool worker concurrency, not a guaranteed fixed TCP socket count.
- Duration and achieved RPS depend on latency and host/generator performance.
- For very fast endpoints, 1,000 requests can create a sharp burst; test low `-c` first.

Compare client counts against Tomcat access logs over the same window, recording 2xx/5xx/connection errors and duration. Never equate "1,000 requests" with "1,000 users" or "1,000 requests/second."

## 42. Three Common Diagnostic Scenarios

**A. Connections increase, yet throughput stays flat**

Suppose 20→100 client connections yields ~200 RPS while p99 jumps from 300ms to 3s. Inspect target rate, endpoint mix, Tomcat busy threads, JDBC pool pending waiters, DB locks, CPU/GC, proxy retries, and generator errors. When root cause is DB wait or lock contention, raising `maxThreads` makes things worse.

**B. Target RPS is met, yet Tomcat sees very few connections**

Suppose 100 VUs reach 500 RPS while ingress→Tomcat holds only 20 sockets. This can be completely normal due to HTTP keep-alive, HTTP/2 multiplexing, proxy backend pooling, or LB traffic distribution. Inspect per-hop protocols, actual in-flight requests, and per-node counters rather than assuming the tool failed to generate load.

**C. Client fails to generate target rate**

Target is 500 RPS, yet k6 sends only 300, `dropped_iterations` rises, client CPU saturates, and Tomcat CPU stays low. This result **does not measure Tomcat's limit**. Upgrade generator capacity or simplify the script within approved limits and rerun.

## 43. Auditable Test Report Template

~~~text
Test ID / timestamp:       ...
Environment / owner:       ...
Tomcat / JDK / app version: ...
CPU/memory and DB pool:    ...
Endpoint and mix:          ...
Client -> ingress protocol: ...
Ingress -> Tomcat protocol: ...

Generator/tool version:    ...
Script/flags:              ...
Total request target:      ...
Connection cap:            ...
VU cap:                    ...
Arrival target RPS:        ...
Duration/warmup:           ...
Retry/redirect policy:     ...

Attempted requests:        ...
HTTP requests sent:        ...
HTTP responses:            ...
2xx/4xx/5xx:               ...
Transport errors:          ...
Dropped iterations:        ...
Achieved RPS:              ...
Latency p50/p95/p99:       ...
Timeout distribution:      ...

Tomcat busy threads:       ...
Tomcat connections:        ...
JVM CPU/GC:                ...
DB pool pending:           ...
Proxy errors/retries:      ...
Generator saturation:      ...

Decision: PASS / FAIL / INCONCLUSIVE
Evidence and caveats:      ...
Next controlled test:      ...
~~~

If socket metrics or per-node request counts were not collected, write **"not collected"** and constrain conclusions accordingly. Never invent numbers to make a report look complete.

## 44. Pre-Load-Test Checklist

- [ ] Authorized environment/hostname and active owner monitoring confirmed.
- [ ] Goal clearly stated as total requests, RPS, VUs, in-flight count, or connections.
- [ ] VUs not confused with sockets, iterations with HTTP requests, or HTTP/2 streams with TCP connections.
- [ ] Caps defined for RPS, connections/concurrency, retries, and duration.
- [ ] Abort conditions set for HTTP SLI, DB, CPU/memory, or shared infrastructure degradation.
- [ ] Synthetic test data/endpoints only; no real payments, emails, or SMS.
- [ ] Idempotency and cleanup configured for write tests.
- [ ] Client→proxy→Tomcat protocols, keep-alive, and caching documented.
- [ ] Warm-up, steady-state, cooldown, and synchronized timestamps used.
- [ ] Tool and flags verified: k6 arrival rate, wrk2 `-R`, hey total requests.
- [ ] Redirects, retries, and HTTP calls per iteration verified.
- [ ] Actual sockets monitored, not just `-c` or VU configuration.
- [ ] Both target **and** achieved RPS recorded; `dropped_iterations` not ignored.
- [ ] Status/semantic failures, transport errors, timeouts, and request counts collected separately.
- [ ] Tomcat JMX/`requestCount`/busy threads and access logs tracked per instance.
- [ ] Proxy, JVM CPU/GC, JDBC pool, DB, and generator metrics monitored.
- [ ] `maxConnections`, `maxThreads`, and `acceptCount` not confused with JDBC pool limits.
- [ ] TLS verification, authorization, and JMX security not disabled for test convenience.
- [ ] p95/p99 backed by sufficient samples, consistent definitions, and timeout distribution.
- [ ] Rollback/cleanup and retest plan after tuning prepared.
- [ ] Report documents versions, config, timestamps, workload, evidence, and caveats.

**Conclusion:** Reliable Tomcat load testing must **intentionally control TCP connection counts, total HTTP requests, request arrival rate, concurrency, and duration**, while measuring **achieved values** rather than reading CLI flags alone. HTTP/1.1 keep-alive, HTTP/2 multiplexing, proxy pooling, Tomcat Connector/Executor settings, JDBC pools, and load-generator limits all cause VUs, connections, and requests to diverge. Step load gradually within a safe budget, observe client/proxy/Tomcat/JVM/DB over matching windows, analyze p95/p99 and errors, and conclude strictly from evidence.
