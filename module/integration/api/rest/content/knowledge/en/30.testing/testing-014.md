# Load Testing, Fault Injection, and Recovery Testing

## 1. Why Must REST APIs Be Tested Beyond the Happy Path?

In the **INTEGRATION_API_REST** module, REST contracts are not judged solely by a single request returning 200. When many users concurrently call **GET, POST, and PATCH**, the API must preserve **HTTP semantics, authentication, authorization, consistency, idempotency, resource limits, and response times** even when an upstream slows down, a node crashes, or a DB connection drops.

Running scenario: **Order API** built with Spring Boot exposing:

- **GET /api/v1/products?limit=...&cursor=...**: paginated, cached catalog query.
- **POST /api/v1/orders**: creates orders using Idempotency-Key, checking prices/stock and committing transactions.
- **GET /api/v1/orders/{id}**: reads an order under **tenant/owner ACLs**, supporting ETags.
- **PATCH /api/v1/orders/{id}**: updates allowed order fields using If-Match.
- **GET /api/v1/export-jobs/{id}**: checks async export jobs and downloads results when authorized.

The system depends on **PostgreSQL**, Inventory API, Payment API, Redis cache/rate limiter, and a gateway. Experiments must guarantee **one POST never creates two orders**, tenant A's data never appears to tenant B, and 429/503/504 responses are surfaced accurately rather than disguised as fake 200s.

**Learning outcomes:** design workloads and SLOs, use k6 or equivalent tools to generate load, inject network/dependency faults safely, combine Java/Spring and Testcontainers/MockWebServer with recovery scenarios, and verify correctness, security, observability, recovery times, and release-decision reporting.

### 1.1. Three Distinct Categories of Experiments

| Category | Question | Evidence |
| --- | --- | --- |
| **Load / performance test** | Under representative arrival rates and data, how do latency, throughput, and SLOs hold up? | RPS, p95/p99, failure ratio, saturation, queue wait |
| **Fault injection / resilience test** | When network, DB, cache, or upstreams fail, does the system fail fast, avoid cascades, and preserve invariants? | Error classification, circuit/bulkhead state, fallbacks, DB state |
| **Recovery test** | Once faults clear or components restart, how fast does stability return and was any data lost? | Recovery time, backlog drain, RPO, orphan operations, cache correctness |

**Never treat “the app still returned HTTP 200” as success**: an API can return wrong prices, duplicate orders, leak cross-tenant data, or silently drop errors under load.

## 2. Set SLOs and Pass Criteria Before Running

Illustrative **sample test plan** for Order API; these figures are example targets, not universal thresholds for every product:

| API or Metric | Target Under Expected Load | Accompanying Conditions |
| --- | --- | --- |
| **GET /products** | p95 < 250 ms; p99 < 600 ms | Limit ≤ 100, tenant/filter accurate, warm/cold cache separated |
| **GET /orders/{id}** | p95 < 300 ms | Zero tenant leaks, ETag/304 accurate |
| **POST /orders** | p95 < 800 ms | Zero duplicate orders, price/inventory verification never skipped |
| **Unexpected server/transport errors** | < 0.5% | Expected 429s and intentional negative-input 4xx separated |
| **Recovery after 60 s Inventory outage** | Stabilizes within 30 s after upstream recovers | No retry storms, backlog drained, accurate order states |
| **Controlled DB restart** | Zero committed records lost | RPO=0 within storage/test model guarantees |

Pass criteria must combine **latency + accuracy rate + resource bounds + security + recovery time**. If a workload intentionally sends bad tokens on 40% of requests, 401 is expected behavior—do not lump those into **unexpected error rate**. Conversely, never filter metrics to hide 500/503 overload failures.

### 2.1. Key Measurement Concepts

- **Arrival rate:** new requests arriving per second, not requests completing per second.
- **Throughput:** operations/requests completed over time.
- **Latency:** client-observed duration from sending request to receiving the measured response portion; separate **time-to-first-byte** from body download when streaming.
- **p95/p99:** latency percentiles within an explicit window, endpoint/operation, and outcome group.
- **Saturation:** CPU, memory, GC, active threads, DB connections, pending pool waits, queue depth, retries, file descriptors, network.
- **Error rate:** unexpected failures over relevant attempts/operations; separate HTTP 4xx, 5xx, timeouts/connection resets, and business failures.
- **Availability:** meeting a **minimum correct contract**, not merely returning any HTTP response.
- **RTO/RPO:** Recovery Time Objective / Recovery Point Objective: target recovery time and acceptable data loss, with measurement scope and assumptions defined.

**Percentiles require sufficient sample size.** A 20-request run says nothing reliable about p99. Consider confidence intervals, per-operation counts, test windows, warm-ups, and CI runner variance before judging pass/fail.

## 3. Designing Workloads Matching Real Usage

Never just hammer **GET /** or one static ID. Realistic workloads mix **methods, identities, data, payload sizes, and cache modes**:

| Workload Component | Illustrative Share | Controls |
| --- | ---: | --- |
| GET /products (limit/cursor/filter) | 45% | Warm/cold caches, page 1/page N, valid filters |
| GET /orders/{id} | 30% | Multi-tenant IDs, small/large sizes, conditional ETag |
| POST /orders | 15% | Per-operation Idempotency-Key, synthetic orders only |
| PATCH /orders/{id} | 5% | Real If-Match, concurrent edit contention |
| GET /export-jobs/{id} | 5% | Authorized jobs, bounded polling |

Shares should derive from **real traffic/reliability requirements** when available; the table above is illustrative. Never inject production data with PII or real tokens into tests. Generate **many valid IDs**, tenants/roles, and data distributions; hitting one product ID on every GET lets caches hide DB bottlenecks.

### 3.1. Load Profile Types

| Profile | Load Pattern | Purpose |
| --- | --- | --- |
| **Baseline** | Light, steady load | Establish reference latency/error/saturation metrics |
| **Steady expected load** | Reach expected arrival rate and hold | Verify SLOs under normal conditions |
| **Stress / capacity** | Ramp up in controlled steps to breaking point | Identify knee point, throttling, and limits |
| **Spike** | Sudden short burst then drop | Test queues, autoscaling, rate limits, and recovery |
| **Soak / endurance** | Steady load for hours | Catch memory/socket leaks, TTL issues, connection churn |
| **Concurrent contention** | Many writes targeting same object | Verify CAS, idempotency, locking/transactions |
| **Fault-under-load** | Steady load with bounded dependency faults | Measure degradation/recovery under real pressure |

**Apply load boundedly and only with explicit authorization.** Stress/spike tests run solely on authorized targets with request caps, data caps, and abort plans—never direct disruptive traffic at out-of-scope systems.

### 3.2. Open Model vs Closed Model

- **Closed workload:** maintains N virtual users; each waits for a response before sending the next. When the server slows down, send rate drops automatically. Suits think-time workflows, yet can **hide overload**.
- **Open workload:** dispatches requests at a target **arrival rate** independent of response time, modeling continuous incoming traffic. If virtual users or generator capacity run short, inspect **dropped iterations / achieved rate** rather than assuming target load was delivered.

~~~mermaid
flowchart LR
    A[Fixed arrival rate] --> B[Gateway]
    B --> C[Order API]
    C --> D[Connection / thread pool]
    D --> E[(Database)]
    C --> F[Inventory / Payment]
    F --> C
    C --> G[HTTP outcome + latency]
~~~

**Coordinated omission:** if a generator pauses waiting on a stalled server before scheduling the next request, requests that should have arrived during the stall go unmeasured. Use open-arrival models and monitor generator capacity when evaluating latency under independent traffic. Never average percentiles across windows or endpoints and call it an operation's p99.

### 3.3. Separating Caches and Measurement Layers

Specify **cold vs warm cache**, ETag/304, CDN/gateway caching, HTTP/2 vs HTTP/1.1, response compression, and DNS/TLS reuse. Across multiple regions, separate network RTT from server processing. Always state the measurement boundary: client → gateway vs gateway → Spring.

Under HTTP/2 multiplexing, **connection count does not equal concurrency**. For DB pools, separate **HTTP connection acquisition** from **DB connection wait**.

## 4. k6: Writing Bounded HTTP Load Tests with Assertions

Example **k6 JavaScript** using **constant-arrival-rate** in an authorized test environment. Never hardcode passwords, tokens, or live APIs in scripts; supply pre-issued test tokens and non-sensitive data:

~~~javascript
import http from "k6/http";
import { check } from "k6";
import { Rate } from "k6/metrics";

const unexpected = new Rate("unexpected_http_error");

export const options = {
  scenarios: {
    catalog_read: {
      executor: "constant-arrival-rate",
      rate: 25,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 20,
      maxVUs: 80
    }
  },
  thresholds: {
    "http_req_duration{scenario:catalog_read}": ["p(95)<250", "p(99)<600"],
    "http_req_failed{scenario:catalog_read}": ["rate<0.01"],
    "unexpected_http_error": ["rate<0.005"],
    "dropped_iterations": ["count==0"]
  }
};

const base = __ENV.API_BASE_URL;
const token = __ENV.TEST_ACCESS_TOKEN;
const ids = (__ENV.PRODUCT_IDS || "").split(",").filter(Boolean);

export function setup() {
  if (!base || !token || ids.length === 0) {
    throw new Error("Missing test URL/token/product fixtures");
  }
}

export default function () {
  const id = ids[Math.floor(Math.random() * ids.length)];
  const url = base + "/api/v1/products/" + encodeURIComponent(id);
  const res = http.get(url, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    tags: { operation: "get_product" },
    timeout: "2s"
  });

  const ok = check(res, {
    "status 200": r => r.status === 200,
    "JSON content type": r =>
      (r.headers["Content-Type"] || "").includes("application/json"),
    "matched id": r =>
      r.status === 200 && r.json("id") === id
  });

  unexpected.add(!ok);
}
~~~

**Note:** URL/token must be operator-supplied for a test environment; **PRODUCT_IDS** are synthetic fixtures and the base URL is strictly controlled so traffic never hits production accidentally. k6's **http_req_failed** follows its default/configured response callback; intentional 4xx negative cases can register as failed unless classified per scenario. This demo expects HTTP 200 only, treating other statuses as errors.

**What to inspect in reports:**

- Achieved RPS vs **25 req/s** target, `dropped_iterations`, and allocated VUs.
- Post-warmup p95/p99 rather than mean latency alone.
- Network/client timeouts and categorized 4xx/5xx counts; `unexpected` tracks contract checks.
- Load generator CPU/load: an overloaded generator makes server metrics look artificially rosy.
- Server CPU/GC, DB pool, queued threads/connections, retries, and downstream metrics in the same time window.

**Never dump full bodies or tokens on errors**; redaction and bounded tag cardinality are mandatory.

## 5. Defining Correctness Invariants Under Load

Meeting latency SLOs while returning wrong data is still a **failure**. Plans need both a **correctness oracle** and non-destructive measurement:

| Behavior | Invariant After Load / Fault |
| --- | --- |
| POST orders with same Idempotency-Key | **One** business order per tenant/operation/fingerprint; zero duplicate charges |
| POST orders with distinct keys | Valid requests create distinct operations; zero cross-tenant key collisions |
| PATCH with stale If-Match | **412** without overwriting newer revisions |
| GET If-None-Match | **304** only when validator matches selected representation and caller stays authorized |
| Paginated GET | Zero tenant leaks; size ≤ limit; cursor/sort obey contract |
| 401/403/404 | Zero unauthorized data disclosed or mutations committed |
| Timeout after sending POST | Outcome may be unknown; reconcile by operation ID/idempotency |
| 429 | Published quota/limits respected; Retry-After included if contracted |
| Cache / recovery | Never serves another tenant's data or overly stale entries |
| Jobs and events/outbox | Zero committed work lost; at-least-once deliveries deduplicated downstream |

For writes, verify **DB / order ledger / payment ledger**, not HTTP 201 counts alone. Use **unique test business IDs**, inspect pre/post state, and clean up safely. For concurrency, use **barriers** to race two updates on the same revision and verify only one commits under CAS.

## 6. Fault Injection: Formulate a Hypothesis Before Injecting Faults

**Fault injection** is a controlled experiment under adverse conditions, not randomly killing infrastructure and reading logs. Every scenario must document:

1. **Steady-state baseline:** pre-fault SLOs and resource metrics per endpoint.
2. **Hypothesis:** e.g., Inventory timeout → checkout fails fast while catalog GET retains p95.
3. **Fault boundary:** exact container, network link, dependency, pool, or node targeted.
4. **Blast radius:** tenant/namespace/environment, max requests, and max duration.
5. **Safety / abort:** immediate stop triggers on error-budget breach, auth leaks, double charges, or collateral impact.
6. **During-fault metrics:** actual statuses, latency, retries, circuit state, backlog, and invariants.
7. **Recovery:** clear fault, wait for drain, measure recovery time, verify data.
8. **Cleanup and report:** disable proxies/flags, reset fixtures, archive metrics/traces, tag with experiment ID.

**Inject faults only in authorized environments with clear owners and rollback capability.** Prefer staging/test namespaces, synthetic data, and bounded experiments; never impact real payments or unauthorized shared infrastructure.

### 6.1. Fault Classes to Cover

| Injected Fault | Example Target / Mechanism | Right Expectation |
| --- | --- | --- |
| HTTP latency | Delayed Inventory responses | Timeouts/circuits/bulkheads stop threads from blocking forever |
| Connection reset | Network path to Inventory | Classified transport error; conditional retry only |
| 429/503 | Upstream actively rejecting | Honors Retry-After/budget; no retry storm |
| DB connection pool exhaustion | Saturated test pool | Pool acquire timeout, 503/fail-fast, zero deadlocks |
| DB restart/failover | Authorized staging DB node | Zero lost commits per DB guarantee; reconnect/health recovers |
| Redis cache outage | Optional cache | Bounded DB fallback or policy error, no cache avalanche |
| Rate-limiter store outage | Quota Redis store | **Never fail-open** on sensitive endpoints |
| Message broker outage | Async queue | Never return 202 unless intake durability is guaranteed per contract |
| Pod/node restart | Single instance in group | Readiness/load balancing/retries leak no data |
| Packet loss / bandwidth cap | Fault proxy | Deadlines and cancellations take effect |
| Certificate / token failure | TLS/JWT test config | 401/403/TLS fail-closed; security never bypassed |
| Stale cache / permission revocation | Tenant/ACL fixture | Revoked data never served |

**Never equate HTTP 408 with HTTP client timeouts.** When a Java client receives no response, it throws an exception; **504** usually comes from gateways timing out on upstreams; **503** indicates service unavailability per contract; **429** indicates rate limits. Tests must know which layer produces each status.

## 7. Resilience Architecture: Timeouts, Retries, Bulkheads, Circuits, and Idempotency

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Gateway
    participant O as Order API
    participant B as Bulkhead / Circuit
    participant I as Inventory API
    participant D as DB / Outbox
    C->>G: POST /orders + Idempotency-Key
    G->>O: Authenticated request
    O->>B: Acquire bounded slot, apply deadline
    B->>I: Reserve stock (bounded attempts)
    alt Dependency unavailable
        I--xB: Timeout / 503
        B-->>O: Classified failure
        O-->>C: Controlled error/unknown outcome
    else Reservation accepted
        I-->>B: Reservation outcome
        O->>D: Commit order + outbox atomically
        O-->>C: 201 + Location
    end
~~~

- **Timeouts:** bound connect, pool acquisition, response, and overall operation; total deadlines must cover retries/backoff. Client timeouts **do not** prove the upstream cancelled side effects.
- **Retries:** retry only transient errors when safe and within deadline, using backoff/jitter and attempt caps. Multi-layer retries multiply load.
- **Circuit breakers:** stop hammering failing dependencies, with half-open probes to recover; never replace authorization or validation.
- **Bulkheads:** cap concurrent calls/queues per dependency so slow Inventory never starves the whole Order API.
- **Fallbacks / degradation:** apply solely to truly optional data/features; **never fake stock, prices, or payments** to emit 201.
- **Idempotency / outbox:** prevent duplicate business effects on lost responses and preserve committed work; still test downstream dedup for at-least-once delivery.
- **Admission control / rate limiting:** return 429/503 per contract instead of queuing requests indefinitely.

Fault injection does not aim to turn every failure into HTTP 200: **failing fast, failing cleanly, and recovering gracefully** beats returning 200 with wrong data or duplicate side effects.

## 8. Reading Latency and Saturation as a Causal Chain

When p99 spikes, do not immediately raise timeouts. An HTTP request's latency spans:

~~~text
Client total latency
  = DNS/TLS (when applicable) + gateway queuing/routing
  + HTTP connection acquisition/connect
  + Spring servlet thread/admission
  + application logic + DB pool wait/query
  + Inventory/Payment calls + retries/backoff
  + serialization + response download
~~~

This is an **investigative breakdown**, not an exact additive formula when steps run concurrently. For HTTP/2 and WebFlux, monitor stream counts and event-loop utilization as well.

| Symptom Under Load | Data to Compare | Hypothesis |
| --- | --- | --- |
| Stable p95, spiking p99 | GC pauses, DB locks, network retransmits | Tail latency from contention or pauses |
| RPS below open-model target | `dropped_iterations`, generator CPU/VUs | Load generator capacity exhausted |
| p95 rises with DB pending | Hikari active/idle/pending, query timings | Undersized pool or overly long queries/TXs |
| HTTP pool pending rises | Leased/available, upstream latency | Connection leaks, max-per-route cap, or slow upstream |
| Errors surge after retries | Attempts per logical op, 429/503 | Retry storm or multi-layer retries |
| Low CPU yet high latency | Thread dumps, blocked I/O, DB locks | Waiting on resources rather than CPU-bound |
| DB/Redis recovered yet 5xx stays high | Circuit half-open, stale sockets, queue age | Slow recovery or unreset state |
| Fast GETs yet failing POSTs | Lock contention, idempotency store, payment | Operation-specific bottleneck, not API-wide |

By **Little's Law**, average in-flight operations approximate **throughput × latency** in steady state. At 100 req/s and 0.2 s average latency, ~20 requests are in flight; if latency rises to 1 s at the same arrival rate, concurrency climbs to ~100. That is why **slow upstreams exhaust pools and threads long before CPU saturates**.

**Do not confuse metrics:**

- **Server processing time** excludes client-side gateway/network waits.
- **k6's `http_req_duration`** measures a specific span in the tool; DNS/TLS/blocked/connect have separate metrics. Check your version's docs rather than assuming one metric covers all phases.
- **p95/p99 histograms** require SLO-aligned buckets; never average p95s across pods, as an average of percentiles is not the cluster percentile.
- **429s from deliberate quota tests** must be reported separately; they remain unserved requests requiring proper capacity/quota planning.

## 9. Java/Spring: Timeouts, Pools, and Fault Boundaries

Using Spring Boot 3 with Apache HttpClient 5 for synchronous **RestClient**. The example shows how to bound **pool wait, connect, and response**; tune values via real load tests.

~~~java
@Configuration
public class InventoryHttpConfiguration {
    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        ConnectionConfig connection = ConnectionConfig.custom()
            .setConnectTimeout(Timeout.ofMilliseconds(250))
            .setSocketTimeout(Timeout.ofMilliseconds(500))
            .setTimeToLive(TimeValue.ofMinutes(5))
            .build();

        PoolingHttpClientConnectionManager pool =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(15)
                .setDefaultConnectionConfig(connection)
                .build();

        RequestConfig request = RequestConfig.custom()
            .setConnectionRequestTimeout(Timeout.ofMilliseconds(100))
            .setResponseTimeout(Timeout.ofMilliseconds(500))
            .build();

        return HttpClients.custom()
            .setConnectionManager(pool)
            .setDefaultRequestConfig(request)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(30))
            .build();
    }

    @Bean
    RestClient inventoryRestClient(CloseableHttpClient inventoryApacheClient) {
        var factory = new HttpComponentsClientHttpRequestFactory(
            inventoryApacheClient);
        return RestClient.builder()
            .baseUrl("http://inventory.test.internal")
            .requestFactory(factory)
            .build();
    }
}
~~~

**Required imports** belong to **org.apache.hc.client5.http.\***, **org.apache.hc.core5.\***, **org.springframework.web.client.RestClient**, and **org.springframework.http.client.HttpComponentsClientHttpRequestFactory**. Apache 5 APIs evolve across minor versions; compile against a consistent dependency set. The host is a **hypothetical test address**, not a live external endpoint.

**Limits do not substitute for one another:**

- **Connect timeout** bounds only new transport connections; reused pooled connections skip it.
- **Connection request/acquisition timeout** prevents waiting endlessly on the pool; exhaustion may stem from leaked responses or slow upstreams rather than network outage.
- **Response/read timeout** follows library semantics and may not cap an entire slowly trickling streamed body.
- **Overall operation deadline** belongs at the orchestration layer, encompassing queuing, connect, body transfer, retries, and backoff.
- **Bean lifetime:** keep the client as an application singleton, close responses on all code paths, and close the client only on shutdown.

Never configure **unconditional automatic retries** on order-creating POSTs. Check whether libraries or proxies enable default retries, and ensure **Idempotency-Key** is persisted/deduplicated in the right scope when safe replay is needed.

### 9.1. Spring Services Preserving Business Logic and Security Under Faults

Illustrative domain logic:

~~~java
@Service
public class OrderService {
    private final AuthorizationPolicy authorization;
    private final PricingService pricing;
    private final InventoryClient inventory;
    private final OrderRepository orders;

    public OrderService(AuthorizationPolicy authorization,
                        PricingService pricing,
                        InventoryClient inventory,
                        OrderRepository orders) {
        this.authorization = authorization;
        this.pricing = pricing;
        this.inventory = inventory;
        this.orders = orders;
    }

    public OrderReceipt create(
            Caller caller, CreateOrderRequest request, String key) {
        authorization.requireCreateOrder(caller, request);

        // Price must come from an authoritative source, never trust request body.
        Money price = pricing.requireCurrentPrice(request.sku());

        // If Inventory does not confirm: NEVER fabricate a 201 order.
        ReservationOutcome reservation = inventory.reserve(
            caller.tenantId(), request.sku(), request.quantity(), key);

        return orders.createOnce(
            caller.tenantId(), caller.userId(),
            request, price, reservation, key);
    }
}
~~~

**Note:** this is an architectural skeleton—it **does not make Inventory and DB changes atomic together**. Multi-service workflows require orchestration/compensation, outboxes, and per-boundary idempotency. If Inventory commits and the response is lost, the outcome is **unknown**; never assume ReservationOutcome failed and mint a new reservation key.

**When testing under load:**

- Caller missing JWT or invalid tenant → 401/403/404; **never** skip authorization because AuthZ is slow.
- Inventory fails → never complete an order with guessed stock; return contracted error (e.g., 503 if critical dependency unavailable).
- Payment callbacks arrive multiple times → deduplicate events/orders; never charge twice.
- Optional recommendations/ratings may degrade with metadata; pricing, stock, and payment **must never** degrade to fake prices or fake successes.

## 10. Fault Injection with MockWebServer, WireMock, and Toxiproxy

Use a **spectrum of test depths** instead of always mutating live infrastructure:

| Tool / Technique | Faults Simulated Well | Limitations |
| --- | --- | --- |
| **MockWebServer** | HTTP statuses, slow headers, disconnects/body delays per library version | Does not replace DNS, LBs, or DB failover |
| **WireMock** | Request-matched HTTP stubs, delays, stateful scenarios, fault responses | Does not verify client behavior under every network fault |
| **Toxiproxy** | Latency, bandwidth caps, connection cuts via TCP proxy | Requires routing dependencies through proxy and checking version behavior |
| **Testcontainers** | Real DB/Redis/brokers in ephemeral containers | Container restarts differ from multi-node production failover |
| **Kubernetes staging** | Pod restarts, routes, liveness/readiness, cluster traffic | Requires permissions, guardrails, blast-radius limits |
| **Service mesh chaos** | Delays/drops/faults on authorized service routes | Mesh-config dependent; requires targeting audits |

### 10.1. JUnit Example: Header Timeout Followed by Recovery

This JUnit snippet exercises a **JDK HttpClient** against a local MockWebServer without disrupting shared environments. Combine it with Spring HTTP integration tests to verify full order policies.

~~~java
@Test
void slowHeadersTimeoutThenHealthyRequestSucceeds() throws Exception {
    MockWebServer upstream = new MockWebServer();
    upstream.enqueue(new MockResponse()
        .setHeadersDelay(2, TimeUnit.SECONDS)
        .setBody("{\"available\":true}"));
    upstream.enqueue(new MockResponse()
        .setBody("{\"available\":true}"));
    upstream.start();

    try {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(300))
            .build();

        URI endpoint = URI.create(
            upstream.url("/api/v1/availability").toString());

        HttpRequest slow = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofMillis(200))
            .GET()
            .build();

        assertThrows(HttpTimeoutException.class,
            () -> client.send(
                slow, HttpResponse.BodyHandlers.ofString()));

        HttpRequest recovered = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            recovered, HttpResponse.BodyHandlers.ofString());
        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("available"));
    } finally {
        upstream.shutdown();
    }
}
~~~

**Imports:** JUnit Jupiter, MockWebServer/MockResponse, Java **java.net.http.\***, java.time.Duration, java.net.URI, TimeUnit. Stubbing and cancellation behavior vary across MockWebServer versions; add **latches/fault controls** if needed to avoid CI flakiness. A local server returning slow headers proves **request timeout**, **not TCP connect timeout**; connect faults need proxy/network injection.

### 10.2. Contract-Aware Fault Injection: Never Retry Wrongly

If a mock upstream returns 503 then 200, a **GET read** test may permit one bounded retry. For **POST reserve**, prove it never retries on unknown outcomes unless **upstream has an idempotency contract**, and every retry preserves the **exact operation ID/key**.

~~~text
GET Inventory: 503 -> bounded retry (deadline remaining?) -> 200
POST Reserve: bytes sent -> response lost -> UNKNOWN OUTCOME
              -> reconcile by business ID / same idempotency key
              -> never mint a new key blindly
~~~

An upstream **503** is an explicit HTTP response; a **connection reset or socket timeout** can happen before status arrives. Assert error mappers and audits distinguish both, since clients receive different information for retry decisions.

### 10.3. Injecting Gateway Faults While Preserving Security

Along the public **client → gateway → Spring** path:

- Gateway-generated **502/503/504**: assert responses leak no stack traces/internal IPs and carry correlation IDs plus proper CORS headers for allowed origins.
- If the gateway cannot reach the AuthZ/JWT provider and lacks an approved offline policy, **never fail open**.
- Preflight CORS OPTIONS without bearer tokens may still be served per allowlist, while actual requests always traverse authentication/authorization.
- Gateway 429 rate limits must not cause immediate synchronized client retries; check **Retry-After** when contracted.
- When a pod is killed, readiness probes must stop routing traffic to terminated pods; measure error windows during endpoint transitions.

## 11. Recovery: When Does the Clock Start and What Counts as Recovered?

**Recovery time** is not just process restart duration. Health may report UP while DB pools remain unrecovered, circuit breakers stay open, or thousands of messages sit queued.

Measurement timeline:

~~~text
T0: steady baseline
T1: inject fault (Inventory timeout, DB restart, etc.)
T2: remove fault / dependency healthy
T3: service accepts requests and satisfies minimum contract
T4: latency/errors/queues/backlog return within steady-state thresholds
T5: reconciliation / data integrity verification complete
~~~

Report **time to minimum service = T3−T2**, **time to steady-state recovery = T4−T2**, and **time to data reconciliation = T5−T2**. Never collapse all three into an undefined “recovered in 5s”.

### 11.1. Defining Concrete Recovery Gates

Example recovery gate for Order API:

1. Pre-fault: over **60 seconds** steady state, GET orders p95 < 300 ms, unexpected 5xx < 0.5%.
2. Inject controlled Inventory 503 for **30 seconds** in the test namespace without touching real Payment.
3. During fault: valid POST orders fail fast per contract without faking completed orders; unrelated GET orders stay within SLO.
4. Clear fault at T2; start recovery clock.
5. Declare **T4** only after **two consecutive 15-second windows** show errors/latency back within bounds, pending queues drained, and circuits CLOSED where appropriate.
6. At T5: inspect DB/order ledger for zero duplicates/gaps, zero cross-tenant idempotency leaks, and clean state.

**30 s / 15 s** are illustrative windows; tailor to your SLOs and observability granularity. Breakers recover via half-open probes—never force breakers CLOSED manually if doing so invalidates the test.

### 11.2. RPO and Correctness

**RPO=0** applies only to verified datasets and durability guarantees. A DB ACK followed by failover losing committed rows is a critical bug; outbox rows committed before failure must deliver post-recovery and deduplicate downstream. In-flight requests during faults may end in UNKNOWN outcomes requiring **operation ID / idempotency store** reconciliation.

For **eventual consistency**, define convergence bounds and authoritative truth. Never call an API healthy based on 200 while jobs/exports/events remain stuck in QUEUED or indexes stay unupdated.

## 12. Security and Data Audits During Fault Injection

**System failures must never open authorization bypasses.** Mandatory negative cases:

- Tenant A requests GET/PATCH on tenant B's order while Redis/AuthZ fails → **never returns or mutates tenant B's data**.
- Expired or bad-signature tokens → still rejected even when upstream identity providers are unreachable and the app enters degraded mode.
- Feature flags disabling recommendations must never disable **permission checks, validation, fraud rules, or mandatory auditing**.
- Cache fallbacks serve only **tenant/permission-scoped** data with TTLs and revocation invalidation.
- Retries on POST timeout never double-charge; idempotency stores never use globally shared keys.
- 429/503 responses never leak SQL, private hostnames, tokens, or signed URLs.
- Faults, retries, and caches must never extend signed download URL TTLs or leak URLs across users.
- Test logs/metrics never use **Authorization, Cookie, or raw payloads/PII** as labels; load generators never dump secrets to console.

There is zero valid excuse to **disable JWT, TLS verification, or CSRF protection** just to inflate throughput benchmarks in environments requiring those controls. Tests must measure the real cost of the security chain.

## 13. Observability During a Fault Experiment

Synchronize **experiment ID, timestamps, and trace/correlation IDs** across load generators, gateways, Spring, DBs, and dependencies.

| Layer | Signals to Capture | Why |
| --- | --- | --- |
| Client / k6 | Arrival rate, achieved RPS, p95/p99, 4xx/5xx, timeouts, dropped iterations | Measures user experience and actual delivered load |
| Gateway | Upstream latency/status, retries, 429/502/504, active connections | Isolates edge failures |
| Spring HTTP | Route/method/status, busy threads, queues, request duration | Separates admission from business logic |
| HTTP client pool | Active/idle/pending/connection timeouts | Detects pool exhaustion or leaks |
| JVM | CPU, heap, GC pauses, thread counts | Detects saturation and memory/GC leaks |
| PostgreSQL | Active/idle connections, slow queries, locks, replication lag | Pinpoints DB bottlenecks/consistency issues |
| Redis / queue | Errors, latency, pending jobs, consumer lag | Tracks cache/rate-limit health and backlogs |
| Resilience layer | Circuit state, retries, bulkhead rejections, timeouts | Proves guardrails engaged |
| Domain | Orders created, duplicates, payments charged, pending outbox | Verifies business correctness |
| Security | Denials, cross-tenant attempts, auth errors | Proves fail-closed under faults |

Aggregate metrics by **route template, dependency, status class, environment, and experiment ID**—never use user IDs or raw URLs as high-cardinality labels. Keep bearer tokens and PII out of traces. Compare **baseline → fault window → recovery window** with exact T1/T2/T3/T4 markers.

**Red flags:** success rate climbs because the API started returning fake 200 fallbacks on required operations; circuit opens yet retry counts keep climbing; queues keep growing after fault removal; DB recovers yet idempotency ledger records duplicates; canary pod marks ready while tail latency remains elevated.

## 14. Data-Driven Experiment Reports, Not Just “PASS”

Minimum report fields:

| Field | Contents |
| --- | --- |
| **Experiment ID / date / owner** | Run identifier, responsible engineer, target environment |
| **Git commit & config** | App version, schema, gateway rules, client timeouts/pools |
| **Traffic profile** | Arrival rate, duration, operation mix, tenants, payload distributions |
| **Baseline** | p95/p99, RPS, unexpected errors, saturation |
| **Fault** | Target dependency/link, fault type, start/end times, blast radius |
| **Guardrails** | Abort thresholds, rate/tenant caps, rollback path |
| **During fault** | Status/circuit/timeout/fallback behavior, HTTP + domain invariants |
| **Recovery** | T2/T3/T4/T5, steady-state criteria, backlog drain |
| **Correctness** | Order counts, idempotency duplicates, auth breaches, data loss |
| **Decision** | PASS/FAIL/INCONCLUSIVE, dashboard links, and follow-ups |

**Inconclusive** is the honest verdict when generators miss target traffic, metrics are missing, faults failed to trigger, or the environment suffered external noise. Never report PASS if the fault never engaged or if HTTP 2xx looked clean while domain checks failed.

Sample summary statement: **"At 25 req/s over two minutes, catalog GET p95 met SLO; during a 30-second simulated Inventory 503, order POSTs failed fast with zero duplicate records; after clearing the fault, steady state returned within two 15-second windows; zero data loss observed via ID reconciliation."** This is a **report-structure template**, not live measurements.

## 15. Load, Fault, and Recovery Test Matrix

A strong suite includes **pre-fault baselines, during-fault evidence, and post-fault recovery checks**. All cases below use synthetic test tenants, test credentials, and authorized environments only.

| ID | Experiment | Required HTTP & Behavioral Outcome |
| --- | --- | --- |
| L01 | GET product 25 req/s for 2 minutes | Meets target RPS, p95/p99, 0 dropped iterations per plan |
| L02 | Ramped arrival rate | Identifies saturation knee without exhausting out-of-scope resources |
| L03 | Spike then drop | Queues drain; latency/errors return to baseline |
| L04 | Long soak with connection reuse | Zero socket/thread/heap leaks; steady idle pools |
| L05 | 50% cold vs 50% warm cache | Separate latency/hit ratios; no artificial cache hits |
| L06 | Paginated GET across multiple tenants | Zero foreign-tenant records; accurate page sizes |
| L07 | GET If-None-Match cache hit | 304 only when ETag matches and caller stays authorized |
| L08 | Two PATCHes with same If-Match | Single commit per policy; stale request gets 412 |
| F01 | Slow Inventory headers | Bounded timeout; servlet threads not pinned indefinitely |
| F02 | Inventory returns 503/429 | Retry budget / Retry-After respected; no cascade |
| F03 | Network reset after POST reserve | Zero duplicates; UNKNOWN outcome reconciled |
| F04 | DB connection pool exhausted | Fail-fast, zero deadlocks, recovers as connections free |
| F05 | PostgreSQL restart/failover test | Connections recover; zero lost committed orders |
| F06 | Redis cache failure | Policy-compliant fallback/503; zero cross-tenant leaks |
| F07 | Redis rate-limiter failure | Quota never silently bypassed on sensitive endpoints |
| F08 | Temporary message broker outage | Zero lost committed outbox/jobs; consumer deduplicates |
| F09 | Single pod restart | Readiness/load balancing clean; no prolonged outage |
| F10 | Gateway emits 502/504 | Safe Problem Details, CORS, and correlation headers |
| F11 | JWT/ACL dependency unavailable | Fail-closed; never turns 403 into 200 |
| F12 | Oversized body / slow stream | Size caps, timeouts, and memory stay bounded |
| R01 | Clear Inventory fault | Steady-state recovery within target window |
| R02 | Circuit half-open/close | No retry bursts when upstream recovers |
| R03 | Post-fault queue backlog | Drains within target; zero duplicate deliveries |
| R04 | Cache after data/ACL updates | No stale or forbidden data served |
| R05 | Kill app during POST with key | Replay/reconciliation yields single order/charge |
| R06 | Re-run baseline post-recovery | SLOs and correctness show zero silent degradation |

**Every case needs expected HTTP statuses and authoritative data checks**, not just asserting the load tool did not crash. If the fault never actually engaged, mark **INCONCLUSIVE**, not PASS.

### 15.1. Java + REST Assured Checking Correctness Under Faults

Illustrative integration test using WireMockServer for Inventory and REST Assured over Spring Boot `RANDOM_PORT`. Fixtures must point `InventoryClient` to the stub, supply valid signed tokens, and isolate DB state.

~~~java
@Test
void inventory503NeverCreatesCompletedOrder() {
    inventoryStub.stubFor(
        post(urlEqualTo("/api/v1/reservations"))
            .willReturn(aResponse().withStatus(503)));

    String key = UUID.randomUUID().toString();
    long before = orderRepository.countByTenantId(tenantA);

    given()
        .spec(apiSpec(port))
        .auth().oauth2(tenantAToken)
        .contentType(ContentType.JSON)
        .header("Idempotency-Key", key)
        .body("""
            {"sku":"SYN-KB-001","quantity":1}
            """)
    .when()
        .post("/orders")
    .then()
        .statusCode(503)
        .contentType("application/problem+json")
        .body("code", equalTo("INVENTORY_UNAVAILABLE"));

    assertEquals(before,
        orderRepository.countByTenantId(tenantA));
}
~~~

**Requires imports/fixtures** for REST Assured, JUnit, WireMock, Spring repositories, and API routes; 503/code represent **illustrative contract choices** that must match your app. For stronger side-effect checks, query the ledger by **test order ID / idempotency key** rather than count alone (a count can stay flat while an existing row is mutated improperly). If workflows legitimately persist **PENDING** orders when Inventory is down, assert **no COMPLETED order, no charge, and eventual reconciliation** rather than asserting zero rows.

**Transaction note:** `RANDOM_PORT` HTTP tests execute on separate server threads/transactions; **`@Transactional` on the JUnit method does not roll back endpoint commits**. Seed and clean up with dedicated fixtures/scopes or ephemeral DB containers.

### 15.2. Verifying Recovery After Fault Removal

After the Inventory 503 scenario:

1. Remove the error stub and return 200 with a valid reservation outcome.
2. Send GET health/readiness **and** a POST creating a test order with a fresh key.
3. Observe **multiple stable windows** rather than treating one 200 as full recovery.
4. Reconcile orders processed during the fault without minting **new keys** for UNKNOWN transaction outcomes.
5. Compare p95/p99, queue depth, circuit state, retries, and domain ledgers against baseline.
6. Clean up synthetic orders and expired idempotency rows per fixture policy; shut down proxies/faults.

**Never retry unboundedly** in assertions: poll with explicit deadlines and failure conditions; on timeout, FAIL and archive redacted diagnostics.

## 16. OpenAPI, HTTP Contracts, and Resilience Tests

OpenAPI 3.1 does not describe thread pools, timeouts, or recovery gates, yet it must document the **statuses and headers** clients observe when overloaded or when dependencies fail.

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /api/v1/orders:
    post:
      operationId: createOrder
      security: [{ bearerAuth: [] }]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string, minLength: 1, maxLength: 128 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [sku, quantity]
              properties:
                sku: { type: string }
                quantity: { type: integer, minimum: 1 }
      responses:
        '201':
          description: Order created successfully
          headers:
            Location:
              schema: { type: string }
        '400': { description: Invalid input data }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '409': { description: Business conflict or idempotency conflict }
        '429':
          description: Rate quota exceeded
          headers:
            Retry-After:
              schema: { type: string }
        '503':
          description: Unavailable due to failing dependency
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
  /api/v1/orders/{id}:
    get:
      operationId: getOrder
      security: [{ bearerAuth: [] }]
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
        - in: header
          name: If-None-Match
          schema: { type: string }
      responses:
        '200': { description: Representation per current permissions }
        '304': { description: ETag matched, no body }
        '404': { description: No visible order found }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string }
        title: { type: string }
        status: { type: integer }
        code: { type: string }
~~~

**This is a condensed contract snippet**; production specs require security scopes, 412/428 on PATCH, 502/504 if emitted by the public gateway, complete error schemas, and real response bodies. The contract **does not promise identical 201 replays across all retries** unless explicitly designed for replay semantics. Rate-limit 429 tests assert Retry-After only when promised by contract or emitted by the gateway.

## 17. CI and Reliability of Load Test Results

Do not hammer thousands of RPS on a shared CI runner and compare results against a different staging box from yesterday. Layer tests purposefully:

| Pipeline | Cadence | Contents |
| --- | --- | --- |
| **PR smoke** | Every pull request | Fast contract/security/HTTP + lightweight faults; non-disruptive |
| **Integration nightly** | Scheduled | Real DB/containers, timeouts, retries, pool exhaustion, idempotency races |
| **Capacity / stress** | Scheduled or pre-major release | Isolated stable environment, capped ramp-up arrival rates |
| **Fault-under-load** | Before major resilience changes | Dependency outages, breakers, retries, recovery, reconciliation |
| **Soak** | Planned | Long-duration leak, GC, and connection-churn checks |
| **Gateway staging** | Pre-rollout | TLS, CORS, 429/502/504, auth, ingress/readiness |
| **Canary / monitoring** | During authorized rollout | Compare SLIs against baseline with rollback gates |

**Test reproducibility:** record **git SHA, image digests, config, schema version, VUs/generator capacity, DB size, synthetic data distribution, region, run ID, start/end timestamps**, and dashboard snapshots. Never compare cold-cache p99 against warm-cache p99 unlabeled.

**Simultaneous gates:** achieved target arrival rate, p95/p99, unexpected errors, CPU/DB pool/queue budgets, correctness, and recovery. If **`dropped_iterations > 0`** or the generator CPU saturated, mark server capacity conclusions **insufficient evidence**.

### 17.1. Guardrails Before Running in Staging

- Environment and endpoint allowlist, owner approval, and maintenance windows if needed.
- Caps on RPS, concurrency, and duration; auto-abort on error or saturation budget breach.
- Synthetic identities, test-only tenants/payment sandboxes, and automated cleanup.
- Precise fault targeting, small blast radius, ready rollback/kill switches.
- Tracing/metrics covering **both server and load generator**.
- Zero real side effects: mock or sandbox external emails, SMS, and payments.
- Dedicated operator actively monitoring the run with kill authority.

Never run tests against production **just because you have commit access to source code**; operational runs require explicit authorization and adherence to user commitments.

## 18. Common Anti-Patterns

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Looking only at average latency | Hides p99 tail and stalled requests | Percentiles + saturation + error breakdown |
| Load testing with 1 static ID | Caches mask DB/ACL costs | Diverse IDs/tenants, cold vs warm |
| Closed VUs claiming arrival targets met | Send rate throttles when server slows | Open model + achieved-rate checks |
| Treating 200 as unconditional success | May mask duplicate orders or wrong ACLs | Domain/DB invariants |
| Retrying every POST timeout | Duplicate reservations/charges | Idempotency + outcome reconciliation |
| Raising pools infinitely when upstreams lag | Amplifies load and crashes upstreams | Bulkheads, queue caps, bounded timeouts |
| Injecting faults with no abort plan | Uncontrolled blast radius | Scope, stop criteria, rollback |
| Clearing fault and checking one 200 | Circuits/queues/backlogs still unhealthy | Stable windows + data reconciliation |
| Testing 503 without latency bounds | Can stall for minutes before failing | Fail-fast SLOs + timeout metrics |
| Disabling filters/JWT for higher RPS | Measures unrealistic config and adds risk | Test real security chain |
| Injecting faults before baseline | Cannot tell fault impact from env noise | Baseline → fault → recovery |
| Mixing expected 4xx with system errors | Error rate misrepresents SLOs | Per-operation outcome classification |
| Fixed sleeps in async tests | Flaky under CI load | Deadline polling, state assertions |
| Using real PII/tokens in scripts/logs | Data leaks and messy cleanup | Synthetic data and redaction |
| Ignoring generator capacity | Saturated generator makes server look healthy | Check dropped iterations / generator CPU |

## 19. Lab Exercise: Testing Order API Under Inventory Failure

**Context:** Spring Boot 3 API backed by PostgreSQL, Redis cache/rate limit, and mock Inventory. Test SLOs: at **25 req/s** for **2 minutes**, GET products p95 < **250 ms**, POST orders p95 < **800 ms**. When Inventory fails, POST orders never fakes completed orders; catalog GET keeps running; post-fault recovery stabilizes within agreed bounds.

**Tasks (100 points):**

1. **Load design – 25:** create a k6 open-arrival scenario distributing IDs/tenants, setting p95/p99/error/achieved-rate thresholds while avoiding coordinated omission.
2. **Resilience – 25:** configure Spring client connect/acquire/response/overall timeouts and bounded retries/bulkheads/circuits. Explain consequences of POST timeouts after commit.
3. **Faults & recovery – 30:** use MockWebServer/WireMock for delays/503s and Toxiproxy (if appropriate) for resets/latency; measure baseline, 30 s fault, T2→T4 recovery across at least two windows, and reconcile DB/outbox.
4. **Security & CI – 20:** two tenants, real test JWTs, 401/403/BOLA, Idempotency-Key, zero leaked logs; write a PASS/FAIL/INCONCLUSIVE report with metric links.

**Guidance:** every logical operation needs finite deadlines, pools, and queues; generators use synthetic data targeting only authorized staging. Under faults, verify Inventory-independent GETs stay within minimum targets, POST fails with contracted statuses and zero duplicate transactions. Post-fault, measure steady-state latency, circuit state, queue drain, and order/outbox row counts. Mark **INCONCLUSIVE** if iterations dropped or faults failed to trigger.

## 20. Checklist and References

- [ ] **SLOs/SLIs, workload profile, target arrival rate, duration, and warm-up** defined before running.
- [ ] Baseline/stress/spike/soak and open/closed models properly distinguished.
- [ ] Achieved RPS, p95/p99, error breakdown, saturation, and generator capacity verified.
- [ ] Correctness verified: JWT/tenant, cursors, ETag/If-Match, POST idempotency, and DB side effects.
- [ ] Faults specify steady-state hypotheses, targets, blast radius, time limits, abort rules, and rollback.
- [ ] Timeouts/acquisition/retries/circuits/bulkheads prevent cascading failures.
- [ ] Never fake 200/201 when prices, stock, permissions, or required data are unknown.
- [ ] 429/503/504, transport errors, and UNKNOWN outcomes covered.
- [ ] Recovery measured from **fault removal**, across multiple steady windows, checking backlog drain.
- [ ] RPO, duplicate orders, outbox/jobs, and cache/ACL consistency reconciled post-recovery.
- [ ] Metrics/traces/logs carry experiment IDs and omit bearer tokens/PII.
- [ ] CI confirms execution, reproducible env/versions, and complete reports.
- [ ] Zero stress/chaos runs executed against unauthorized targets.

**Remember:** load tests prove **stability under defined load**; fault injection tests **behavior when a component breaks**; recovery tests prove **clean return to valid, steady state**. No single RPS chart or 200 response can substitute for all three.

### References

- **RFC 9110 – HTTP Semantics**, **RFC 9111 – HTTP Caching**, **RFC 9457 – Problem Details**, and **OpenAPI Specification 3.1**.
- **k6 documentation**: open-model executors, thresholds, scenario tags, dropped iterations, and HTTP metrics.
- **Spring Boot Actuator / Micrometer / Spring Security**, **Apache HttpComponents Client 5**, **Resilience4j**: observability and client resilience.
- **JUnit Jupiter, REST Assured, MockWebServer, WireMock, Testcontainers, Toxiproxy**: fault and test fixtures.
- **Google SRE Workbook**: SLOs, error budgets, overload, disaster recovery; **OWASP API Security Top 10** for BOLA and resource consumption.
