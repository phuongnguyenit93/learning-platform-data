# Benchmarking with Representative Load, Warmup, and Data Size Distributions

> **Module:** `INTEGRATION_API_REST` — **Performance** chapter. This lesson walks through designing reliable, repeatable REST API benchmarks: choosing a **representative workload**, warming up the JVM and dependent layers, controlling **data size distributions**, measuring latency/throughput/errors under load, and verifying with HTTP, Java/Spring, security, and automated tests. The running example is an Orders API using resource URIs, ETags, pagination, OAuth2/JWT, idempotency, and Spring Boot.

## 1. A Fast Benchmark Is Not Necessarily a Valid Benchmark

An operations team reports:

> "`GET /v1/orders/1` responds in 12 ms at 1,000 requests/second; therefore production can handle 1,000 requests/second."

That conclusion may be wrong because the test hit **one tiny cached order**, skipped real token validation, avoided deep pagination, performed zero writes, failed to model peak hours, and ignored errors under load. An API that looks fast on a single request can slow down when:

- 20% of GETs return 100-item lists instead of a 1 KB object;
- 5% of requests fetch thousand-line details, spiking serialization, heap, and GC;
- 10% of POST/PATCH calls require DB transactions, locks, and validation;
- token/JWKS caches or DB connection pools are still cold;
- clients send requests faster than the server drains them, building queues until timeouts hit.

A **benchmark** is an experiment with explicit conditions and hypotheses—not running one stress command and grabbing the highest RPS number. At minimum, a report must state **what was exercised, at what offered rate, how large the payloads were, which warmup phase was excluded, and how many requests failed**.

### Learning Objectives

After this lesson, you will be able to:

1. Construct workloads specifying route/method ratios, arrival rates, concurrency, caller types, and request/response sizes.
2. Distinguish **open-loop / arrival-rate** from **closed-loop / concurrency-limited** tests, avoiding *coordinated omission* that masks latency.
3. Separate cold start, warmup, and steady state across the JVM, DB, TLS, caches, pools, and client.
4. Measure p50/p95/p99, *achieved* throughput, error rates, and CPU/GC/DB saturation over the same time window.
5. Write load scripts, integrate Spring Boot Actuator/Micrometer, and verify HTTP contracts and security during load runs.
6. Produce repeatable benchmarks, compare builds fairly, and decide SLO pass/fail objectively.

## 2. Define Questions and Success Criteria Before Running

Example targets for an Orders API:

| Component | Example assumption | Meaning |
|---|---|---|
| Target load | 400 HTTP requests/s for 15 minutes | Request rate **offered** to the system |
| Short peak load | 600 requests/s for 2 minutes | Verifies burst headroom and recovery |
| API latency | p95 < 250 ms, p99 < 800 ms at target load | Measured on **successful requests** across critical groups |
| Server errors | 5xx < 0.5%; report network/timeouts separately | Never "filter out slow requests because they failed" |
| Resource headroom | CPU/heap/pools avoid sustained saturation | Avoid passing SLO once with zero safety margin |
| Business correctness | Zero duplicate POSTs, zero lost updates | Speed never trades away correctness |

These numbers are **purely illustrative targets**, not universal recommendations. In real projects, derive targets from SLOs, anonymized production traffic, and growth forecasts.

**Units must be explicit:** does RPS count completed requests or initiated requests? Is latency client-side (including network/TLS) or server-side? How do error rates treat 5xx, 4xx, timeouts, and failed checks? If one team reports "400 RPS" at the generator while another measures "350 RPS" at the server, account for the missing 50 req/s sitting in queues, rejected, or timed out.

### 2.1. Per-Journey SLOs Instead of One Global Average

Do not use a single threshold for all routes:

~~~text
GET  /v1/orders/{id}                 p95 <= 180 ms
GET  /v1/orders?limit=20             p95 <= 250 ms
GET  /v1/orders/{id}/items?limit=100 p95 <= 450 ms
POST /v1/orders                      p95 <= 650 ms
PATCH /v1/orders/{id}                p95 <= 350 ms
~~~

A dataset with 90% tiny GETs can make **overall system p95** look great while 100% of large uploads time out. Report **by route template and size bucket**, alongside the traffic mix, instead of one blended number.

## 3. Representative Workloads: Route Frequency, Callers, and Flows

A workload covers at least **request mix**, **arrival rate**, **data distribution**, **cache state**, **authenticated principals**, and **inter-request dependencies**.

### 3.1. Example Evidence-Based Traffic Mix

| Route / operation | Sample share | Size, side effects |
|---|---:|---|
| `GET /v1/orders/{id}` | 55% | Small/medium detail JSON, with ETag |
| `GET /v1/orders?limit=20&cursor=...` | 20% | Paginated list; query cost depends on data |
| `GET /v1/orders/{id}/items` | 10% | Right-skewed item count, occasionally huge |
| `POST /v1/orders` | 10% | DB transaction, `201 Location`, idempotency |
| `PATCH /v1/orders/{id}` | 5% | `If-Match`, optimistic concurrency, authorization |

This mix is **illustrative**; never copy these exact weights blindly to another app. Derive ratios from anonymized route-template metrics and analytics across normal hours, peaks, and business cycles. Never copy raw production logs containing tokens or PII into benchmark environments.

Route percentages alone do not capture real workflows. Users typically **GET list → GET detail → PATCH with the retrieved ETag → GET again**. Issuing random PATCHes against one fixed order causes an unrepresentative flood of `412 Precondition Failed` responses. Conversely, inserting a new order on every call without cleanup grows the DB mid-run and skews subsequent runs.

### 3.2. Hot Keys and Long Tails

ID selection should reflect:

- **Hot resources:** a small set of orders/products read repeatedly.
- **Cold resources:** most IDs accessed rarely, driving cache misses and DB I/O.
- **Orders with many items:** right-skewed distributions, not solely single-line orders.
- **Tenant/permission diversity:** callers may hit 403/404, at realistic authorization-check ratios.
- **Pagination depth:** first pages dominate, yet deep cursors and complex filters/sorts still appear.

`Uniform random` across all IDs often misrepresents production skew. Conversely, hitting one `orderId` yields unrealistic 100% cache hits. Combine hot/cold pools, Zipf-like distributions, or sanitized production traces; document the generator seed and data setup.

## 4. Data Size Distributions: Do Not Benchmark with Averages

An API returning 3 KB JSON "on average" can still see 1% of responses hit 2 MB. Tail latency, serialization cost, network bandwidth, and heap pressure are driven by the **distribution tail**, not the mean.

Hypothetical response-size distribution:

| Bucket | Share | Decoded body | Characteristics |
|---|---:|---:|---|
| S — small | 65% | 0.5–4 KiB | Orders with few items |
| M — medium | 25% | 4–64 KiB | Lists of 20–100 items |
| L — large | 9% | 64–512 KiB | Many items, nested data |
| XL — tail | 1% | 512 KiB–3 MiB | Special exports/aggregates |

These weights only illustrate modeling; **do not confuse "intended target size" with actual received body size**. Measure actual `Content-Length` if present, wire-encoded bytes, and post-decompression bytes where relevant. `gzip/br` changes wire size relative to JSON processing size; a highly compressible body still incurs high decompression and allocation work.

### 4.1. Measure Request and Response Sizes Separately

1. **Request size:** JSON bodies for POST/PATCH, batch item counts, multipart uploads, header counts, JWT sizes.
2. **Response size:** item counts, nested DTO depth, field expansion, pagination, content encoding, binary payloads.

For GETs, **response** size usually dominates; for bulk POSTs or uploads, **request** size and upload bandwidth become bottlenecks. Never mix large file transfers with small JSON benchmarks and report one combined latency.

### 4.2. Fixtures Must Reflect Real Scale and Correlations

Seed the DB with production-scale row counts, indexes, tenant/order/item distributions, timestamps, hot keys, and deeply linked records. Every size bucket needs **multiple IDs**. Measure actual response sizes rather than assuming `limit=100` always returns 100 rows.

For paginated endpoints, compare page 1 vs. deep pages and selective vs. broad filters. Deep offset pagination costs far more DB work than keyset/cursor pagination; measure both on identical datasets and sort orders. With too few seeded rows, everything sits in DB buffer cache, hiding N+1 queries, bad index scans, and allocation spikes.

## 5. *Offered* Load Differs from Server-Processed Load: Open vs. Closed Loop

**Closed-loop** tests run N virtual users (VUs), each waiting for a response before sending the next request. When the server slows down, VUs automatically slow down—shrinking incoming load right when the server overloads. **Open-loop / arrival-rate** tests schedule requests independently of response latency, suited to verifying SLOs at a target offered load.

~~~mermaid
flowchart LR
    A["Target: 400 requests/s"] --> B["Arrival-rate generator"]
    B --> C["API / LB"]
    C --> D["App pool + DB + cache"]
    D --> E["Responses + latency + errors"]
    B --> F["Offered, dropped, scheduled requests"]
    E --> G["Achieved throughput, p95/p99, 5xx"]
    F --> H["Compare offered vs achieved"]
    G --> H
~~~

### 5.1. Coordinated Omission

If a generator stalls 5 seconds waiting for request A before issuing request B, it fails to measure the waiting time of all requests that **should have arrived** during those 5 seconds. This bias is *coordinated omission*: tail latency looks artificially clean because the load source paused itself during server slowdowns.

To minimize distortion:

- Use arrival-rate/open workloads when evaluating capacity at a fixed **arrival rate**.
- Report **scheduled/offered**, **dropped iterations**, **completed**, and **timed-out** requests—not latency from completed requests alone.
- Watch **load generator** CPU, network, and VUs; if it cannot sustain the schedule, the test is invalid rather than the server being fast.
- Realistic closed-loop user journeys still have value for measuring UX and think time; **label them clearly as closed-loop**, and never claim they prove independent offered RPS.

In steady state, Little's Law suggests `concurrency ≈ arrival_rate × mean_response_time` (with matching boundaries and stable queues). At 400 req/s and 0.15s mean latency, ~60 requests are in flight; if latency climbs to 0.5s under constant offered load, concurrency climbs toward ~200. Treat this as an **estimate**, not a substitute for watching real pools and queues.

### 5.2. Distinct Test Types

| Type | Purpose | How to read results |
|---|---|---|
| Baseline / low load | Verify correctness and base overhead | Does not represent peak load |
| Load test at target RPS | Check p95/p99 SLOs, errors, headroom | Compare against agreed targets |
| Ramp test | Locate breaking point, growing queues/timeouts | Metrics at each load step |
| Stress test | Find hard ceilings and failure modes | Expected to breach SLO intentionally |
| Soak test (extended duration) | Catch memory/pool leaks, GC drift, DB bloat | Inspect trends over time |
| Cold-start test | New instances / scale-out, cold caches | Report separately from warm steady state |

One benchmark run can include multiple phases, provided **metrics are kept strictly separate**. Never include ramp-up or warmup samples in "steady-state p95".

## 6. Warmup: What Must Warm Up Before Measuring?

A Spring/Java API does not start in steady state. Early requests trigger class loading, singleton init, serializer metadata caching, DB connections, schema/cache loads, DNS resolution, and TLS handshakes. HotSpot JVM also needs execution volume to **JIT-compile**, optimize, and occasionally deoptimize hot paths.

| Layer | Cold behavior | Signals / checks |
|---|---|---|
| JVM | Class loading, tiered JIT compilation, settling GC | JFR/GC logs, CPU, code cache, latency over time |
| Spring & Jackson | Handler, validator, and serializer initialization | First-request latency, allocation profiles |
| HikariCP / DB | Opening connections, preparing statements, warming buffer cache | Pool active/pending, query latency, DB cache hits |
| TLS / HTTP | DNS lookups, TLS handshakes, keep-alive/HTTP2 pools | Connect/TLS timings, connection reuse |
| Redis / app cache | Cold misses, prefill/TTL, evictions | Cache hit/miss and latency per route |
| JWT / JWKS | Initial key fetch and signature-cache fill | Auth latency, JWKS fetch/refresh errors |
| Load generator | Allocating VUs, JS modules, pools, sockets | Dropped iterations, CPU, generator errors |

Warmup is **not "wait 30 seconds and discard data"** universally. Duration and completion depend on observed signals: p95, throughput, GC, connection pools, cache hits, and DB latency **stabilizing over consecutive windows**. Warmup may span tens of seconds to several minutes or more; record the actual duration.

### 6.1. Warmup Must Match the Workload Being Measured

If warmup only hits GET on one tiny ID, it never warms POST, PATCH, huge JSON paths, deep pagination, JWT validation, or complex SQL. Once measurement begins, those paths remain "cold". Therefore:

1. Warm up with the **exact same route mix** and S/M/L/XL size buckets at appropriate load.
2. Exercise valid tenants/roles, scope checks, serialization, and `If-Match`/`If-None-Match` branches.
3. Avoid artificially **priming every cache with a tiny unrealistic ID set**.
4. When write tests mutate the DB, manage fixture lifecycles so warmup does not deplete inventory or lock records into terminal states.
5. Report **steady-state** only after stabilization; publish cold-start numbers separately.

### 6.2. Never Use Warmup to Hide Real Problems

If production frequently autoscales during traffic spikes or uses short cache TTLs, cold starts and cold caches are real behavior **worth measuring**. Run both:

- **Steady-state throughput:** warm up until stable before recording.
- **Cold-start or post-restart:** start from production-like cold instances/caches, capturing readiness time, first-request p99, and scale-out errors.

A report showing 10 ms steady-state while real users hit 3-second cold-start spikes omits crucial scope. Never wipe caches mid-test if modeling warm production, and never keep caches 100% hot if production sees hot/cold misses.

### 6.3. Separating Phases and Measurement Windows

~~~text
00:00–02:00   startup / fixture validation (excluded from SLO)
02:00–05:00   warmup with full request mix; watch JIT/cache/pools
05:00–20:00   measurement at target offered RPS (15 minutes)
20:00–22:00   dedicated peak/ramp (excluded from regular SLO)
22:00–25:00   recovery: queues, memory, GC, connection usage
~~~

If throughput or p95 still drifts after minute five, **do not claim warmup finished**; extend warmup or diagnose why. For A/B build comparisons, enforce identical warmup rules, datasets, and starting resource states. Tag phases with fixed `phase=warmup|measure|peak` windows, never embedding unique timestamps or run IDs inside HTTP server metric labels.

## 7. Environments, Data, and Reproducible Experiment Design

A credible benchmark must be repeatable without luck. Document at minimum:

- **Code:** commit/build, JDK distribution/version and JVM flags, Spring Boot/Micrometer versions, thread/connection pool configs.
- **Infrastructure:** CPU/memory limits, replicas, load balancers, TLS/proxies, DB engine/version/size/indexes, storage, Redis, network RTT.
- **Data fixtures:** order/item counts, tenant counts, S/M/L/XL buckets, hot key sets, seeds, initial cache state.
- **Load:** route mix, offered RPS, arrival model, per-request timeouts, connection reuse, max VUs, warmup/measurement durations.
- **Instrumentation:** metrics/traces/GC profiling levels, sampling rates, histogram bucket configs.
- **Timing:** timezone, clock sync, script version, test window; avoid overlapping batch maintenance or backups.

Run the load generator on a **separate host/instance** or isolated CPU/memory so it never competes with the API. Confirm sufficient generator bandwidth, ephemeral ports, TLS session caches, VU capacity, and I/O. If the generator hits 100% CPU or logs `dropped_iterations`, low RPS proves generator limits, not server limits.

### 7.1. Data Reproducibility

A 15-minute run at 400 RPS with 10% POSTs creates tens of thousands of orders, altering index sizes and query plans for the next run. Keep fixtures consistent via:

1. **DB snapshot/restore** before each run in an isolated test environment.
2. **Dedicated test namespaces/tenants** cleaned up strictly outside measurement windows.
3. **Large pre-seeded datasets** with periodic resets of mutable state.

Never run DB cleanup **during** measurement unless production does too, as it adds artificial background load. Never benchmark writes against real production or real PII. For payment/email integrations, use sandboxes or test doubles with realistic latency profiles—**never** submit real charges or send real customer emails.

### 7.2. Separating Noise and Repeating Runs

Run baselines multiple times (e.g., 3–5 independent runs) under identical settings, especially for small optimizations. Report medians and intervals of **run-level results**, not just pooled samples from one run. Alternate A/B or run A-B-A sequences where possible to cancel cache, noisy-neighbor, and environmental drift. Where variables cannot be controlled, **state the limitation** rather than attributing every delta to code.

If optimizing a query trims p95 by 10 ms while raising errors or breaking data accuracy, reject it. Pair performance gates with **correctness gates**.

## 8. k6 Example: Arrival Rate, Warmup, and Size Buckets

Below is a benchmark script for our **hypothetical Orders API** matching the routes in section 3. Seeded test data and test credentials are required before running; `GET /v1/orders/{id}/items`, `POST /v1/orders`, and `PATCH /v1/orders/{id}` must follow the exercise contract. Never run against production with customer data.

### 8.1. Preparing Fixtures and Parameters

Each list below is a comma-separated string of seeded order IDs:

~~~text
BASE_URL=https://api-bench.example.test
RUN_ID=run_2026_11_18_a
ORDER_IDS_SMALL=ord_s1,ord_s2,ord_s3,...
ORDER_IDS_MEDIUM=ord_m1,ord_m2,ord_m3,...
ORDER_IDS_LARGE=ord_l1,ord_l2,ord_l3,...
ORDER_IDS_XL=ord_x1,ord_x2,...
MUTABLE_ORDER_IDS=ord_edit_1,ord_edit_2,...
BENCH_ACCESS_TOKEN=<dedicated test token, never logged>
PRODUCT_ID=p_bench_17
~~~

Each pool **must contain many order IDs**, with `mutable` dedicated to updates to reduce benchmark-induced `412` conflicts. Tokens must carry valid audience, scopes, and tenant claims for the full run; if production uses token refresh, simulate refresh/expiry realistically rather than using immortal tokens.

### 8.2. Illustrative k6 Script

~~~javascript
import http from "k6/http";
import exec from "k6/execution";
import {check} from "k6";

const BASE = __ENV.BASE_URL; // Test environment only, never arbitrary URLs.
const TOKEN = __ENV.BENCH_ACCESS_TOKEN;
const RUN_ID = __ENV.RUN_ID;

function csv(name) {
  return (__ENV[name] || "").split(",").map(s => s.trim())
    .filter(Boolean);
}
const pools = {
  S: csv("ORDER_IDS_SMALL"),
  M: csv("ORDER_IDS_MEDIUM"),
  L: csv("ORDER_IDS_LARGE"),
  XL: csv("ORDER_IDS_XL")
};
const mutable = csv("MUTABLE_ORDER_IDS");

if (!BASE || !TOKEN || !RUN_ID ||
    Object.values(pools).some(p => p.length === 0) ||
    mutable.length === 0 || !__ENV.PRODUCT_ID) {
  throw new Error("Missing benchmark config or seeded ID pools");
}

export const options = {
  scenarios: {
    warmup: {
      executor: "constant-arrival-rate",
      exec: "exercise",
      rate: 200,
      timeUnit: "1s",
      duration: "3m",
      preAllocatedVUs: 200,
      maxVUs: 600,
      gracefulStop: "30s"
    },
    measure: {
      executor: "constant-arrival-rate",
      exec: "exercise",
      startTime: "3m30s",
      rate: 400,
      timeUnit: "1s",
      duration: "15m",
      preAllocatedVUs: 400,
      maxVUs: 1000,
      gracefulStop: "30s"
    }
  },
  thresholds: {
    "http_req_duration{scenario:measure}": [
      "p(95)<250", "p(99)<800"
    ],
    "http_req_failed{scenario:measure}": ["rate<0.005"],
    "checks{scenario:measure}": ["rate>0.999"],
    "dropped_iterations{scenario:measure}": ["count==0"]
  }
};

function pick(pool) {
  return pool[Math.floor(Math.random() * pool.length)];
}

function sizeBucket() {
  const r = Math.random();
  if (r < 0.65) return "S";
  if (r < 0.90) return "M";
  if (r < 0.99) return "L";
  return "XL";
}

function headers(extra = {}) {
  return {
    Authorization: "Bearer " + TOKEN,
    Accept: "application/json",
    ...extra
  };
}

export function exercise() {
  const r = Math.random();
  const bucket = sizeBucket();
  const id = pick(pools[bucket]);
  const baseTags = {size_bucket: bucket};
  const timeout = "8s";

  if (r < 0.55) {
    const res = http.get(
      BASE + "/v1/orders/" + encodeURIComponent(id),
      {headers: headers(), timeout,
       tags: {...baseTags, name: "GET /v1/orders/{id}"}});
    check(res, {"detail HTTP 200": x => x.status === 200});
    return;
  }
  if (r < 0.75) {
    const res = http.get(BASE + "/v1/orders?limit=20",
      {headers: headers(), timeout,
       tags: {name: "GET /v1/orders"}});
    check(res, {"list HTTP 200": x => x.status === 200});
    return;
  }
  if (r < 0.85) {
    const res = http.get(
      BASE + "/v1/orders/" + encodeURIComponent(id) + "/items",
      {headers: headers(), timeout,
       tags: {...baseTags, name: "GET /v1/orders/{id}/items"}});
    check(res, {"items HTTP 200": x => x.status === 200});
    return;
  }
  if (r < 0.95) {
    // One unique key per ONE create intent. Retrying the same intent
    // must keep the same key and body rather than generating a new key.
    const key = RUN_ID + "-" + exec.scenario.name
      + "-" + exec.scenario.iterationInTest;
    const res = http.post(BASE + "/v1/orders",
      JSON.stringify({
        productId: __ENV.PRODUCT_ID, quantity: 1
      }),
      {headers: headers({
          "Content-Type": "application/json",
          "Idempotency-Key": key
        }), timeout,
        tags: {name: "POST /v1/orders"}});
    check(res, {"created HTTP 201": x => x.status === 201});
    return;
  }

  // PATCH workflow: GET current ETag before writing.
  // Each VU should target its own order; fewer IDs than VUs creates races.
  const editId = mutable[(exec.vu.idInTest - 1) % mutable.length];
  const target = BASE + "/v1/orders/" + encodeURIComponent(editId);
  const first = http.get(target,
    {headers: headers(), timeout,
     tags: {name: "GET before PATCH /v1/orders/{id}"}});
  const etagEntry = Object.entries(first.headers)
    .find(([name]) => name.toLowerCase() === "etag");
  const etag = etagEntry && etagEntry[1];
  if (first.status !== 200 || !etag) {
    check(first, {"etag precondition available": () => false});
    return;
  }
  const res = http.patch(target,
    JSON.stringify({
      deliveryNote: "benchmark-" + exec.scenario.iterationInTest
    }),
    {headers: headers({
        "Content-Type": "application/merge-patch+json",
        "If-Match": etag
      }), timeout, tags: {name: "PATCH /v1/orders/{id}"}});
  check(res, {"patch HTTP 200": x => x.status === 200});
}
~~~

**Understand the limitations of this example clearly:**

1. The **55/20/10/10/5 split governs business iterations**, not exact HTTP request counts: PATCH also issues an extra GET for the ETag. Adjust scenario rates or record actual HTTP proportions if exact request ratios are needed.
2. `rate: 400` means **400 scheduled iterations/s**, not necessarily 400 completed HTTP requests/s. Because PATCH runs two requests, total HTTP RPS can exceed 400; if VUs run out and iterations drop, achieved RPS falls lower.
3. `preAllocatedVUs/maxVUs` are **illustrative**; monitor generator CPU/RAM and VU utilization. Never raise VUs blindly to mask server queuing.
4. The list call always fetches page 1 and detail GETs pick from size pools; if production traverses deep cursors or sends cache validators, add those distributions. This script **does not explicitly exercise 304/429 yet**.
5. Tokens can expire, POSTs grow the DB, and PATCHes can hit `412` conflicts if `mutable` is too small. Those are defects to **measure or fix in fixtures**—never strip `412`/`401` from reports to make numbers prettier.
6. `sizeBucket()` applies directly only to detail/items GETs; list/POST/PATCH have their own size shapes. Never claim **65/25/9/1 across all HTTP responses** solely from this random selector; verify measured byte counts per route.
7. k6's `http_req_failed` flags unexpected statuses, yet treats `202` as 2xx "success" even when the contract expects `201`. That is why `checks` thresholds exist. If a benchmark intentionally tests `304/409/412/429`, configure expected statuses **per scenario** and report counts separately rather than marking all 4xx as successful.
8. Separate warmup and measure scenarios may allocate **different VUs and client connections**. Warmup warms the server/DB without guaranteeing every measurement VU already holds warm connections. To isolate client cold-start from steady state, tag/slice a stable window within one load model or calibrate transition windows and report filtering explicitly—never drop unfavorable spikes unexplained.

Provide environment variables securely via a secret store or safe CI/CLI mechanism; **never embed tokens in scripts, shell history, or build logs**. Re-run if excessive `dropped_iterations` occur, marking the run as an **invalid offered-load measurement** rather than reporting p95 over the few requests that got through.

## 9. Instrumenting Java/Spring: Measuring Server, DB, and Payload Size

With Spring Boot 3, add Actuator and the Prometheus registry (when using Prometheus):

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Basic configuration, tuned to your Spring Boot/Micrometer version and cardinality budget:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health, metrics, prometheus
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

**Never expose `/actuator/prometheus` to the public Internet**: restrict via management networks/ports, reverse proxies, or environment-appropriate auth. Metrics endpoints disclose routes, load, and operational details. Instrumentation adds overhead, so keep identical instrumentation across benchmarked versions.

In Spring MVC/WebFlux, HTTP server observations typically publish `http.server.requests` with bounded tags `method`, `status`, `uri` (matched **route template**), and `outcome`; exported to Prometheus, these often appear as `http_server_requests_seconds_count`, `_sum`, and `_bucket`. Exact names and tags **vary by registry and version**, so verify actual scrape output.

### 9.1. What Else to Monitor Alongside HTTP Latency?

| Metric / observation | Symptoms revealed |
|---|---|
| Request rate, p50/p95/p99, 5xx, timeouts | SLO compliance, tail latency, overload |
| Process/container CPU, throttling | CPU limits, JIT/serialization CPU burn |
| JVM heap/allocations, GC pauses/time | Large payloads, object churn, stop-the-world pauses |
| Active/pending DB connections | Hikari pool exhaustion, connection waits |
| DB query count/latency, slow SQL, locks | N+1 queries, missing indexes, deep `OFFSET`, lock contention |
| Cache hits/misses/evictions | Cache dependency or cold-key misses |
| HTTP client pools and downstream RTT | Dependency timeouts, connect bottlenecks |
| Network bytes/s, response size percentiles | Compression efficiency, bandwidth saturation, payload tails |
| Load generator CPU, dropped iterations, retries | Generator failing to sustain offered load |

**Synchronize time windows** across generator, server, DB, and gateway. If p99 climbs from 200 ms to 3 seconds alongside rising DB pending connections, you have a strong lead to investigate the pool—though correlation alone never proves causation. Confirm with traces, profiles, query plans, and single-variable experiments.

### 9.2. Never Attach IDs as Labels When Measuring Large Payloads

You can emit an application metric for response sizes using **bounded buckets**, provided `actualBytes` reflects real measured bytes without re-buffering the whole body:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.DistributionSummary;
import org.springframework.stereotype.Component;

@Component
public class PayloadMetrics {
    private final MeterRegistry registry;

    public PayloadMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordOrderPayload(long actualBytes) {
        if (actualBytes < 0) return;
        DistributionSummary.builder("orders.response.bytes")
            .baseUnit("bytes")
            .tag("route", "/v1/orders/{id}")
            .tag("bucket", bucket(actualBytes))
            .register(registry)
            .record(actualBytes);
    }

    private static String bucket(long bytes) {
        if (bytes < 4L * 1024) return "S";
        if (bytes < 64L * 1024) return "M";
        if (bytes < 512L * 1024) return "L";
        return "XL";
    }
}
~~~

Never pass `body.toString().length()` pretending it is UTF-8 JSON byte length, and never serialize a DTO **a second time solely to measure size**. Measure at the encoder/transport or appropriate instrumentation boundary, noting pre- vs. post-compression. Enable custom measurements in benchmarks only after assessing their overhead. `bucket` has strictly four values; never tag with `orderId`, raw URIs, `tenantId`, or request bodies.

### 9.3. JMH Does Not Replace HTTP Benchmarks

JMH excels at **JVM microbenchmarks** such as serialization/deserialization cost or normalization helpers because it structures warmup iterations, measurement iterations, forks, and JIT handling. Still, JMH **never measures** API latency through TLS, networks, filters, auth, DBs, caches, and concurrent load.

If JMH shows a new serializer is 20% faster, HTTP p95 may barely budge if SQL dominates runtime. Use **JMH to isolate functions**, then **end-to-end load tests to confirm user-visible gains**. In JMH, guard against dead-code elimination and constant folding using proper `State`/`Blackhole` usage, representative inputs, and report JVM, GC, and fork settings.

## 10. Reading Results Properly: Percentiles, Throughput, Errors, and Saturation

A good result table separates offered vs. achieved load and latency distributions:

| Observation | Hypothetical example | Interpretation |
|---|---:|---|
| Offered load | 400 iterations/s | Script attempted 400 iterations/s |
| Achieved HTTP throughput | 410 requests/s | Some workflows issue >1 request; reconcile against mix |
| Dropped iterations | 0 | Generator sustained schedule during measurement |
| p50 / p95 / p99 | 85 / 230 / 720 ms | Read **over the full measurement window and per route** |
| 5xx / network failures | 0.2% / 0.05% | Errors must remain visible in reports |
| DB pool pending | Occasional spikes | Clue to investigate tail latency |
| Response XL p99 | 2,400 ms | Size tail not masked by overall average |

These figures **illustrate table interpretation**, not real measurements. Generator `http_req_duration` covers sending, waiting, and receiving per tool definition—not necessarily DNS/TLS/connect—whereas server HTTP timers measure server handling without full client round-trips. **Never compare those two clocks as identical latencies.**

### 10.1. Percentiles Cannot Be Added or Averaged Directly

If each route reports its own p95, **never** average route p95s to invent an "overall API p95". Merge compatible histogram distributions or raw event samples before computing a new percentile. Likewise, never estimate p99 as `p50 × constant`. At low volume, p99 fluctuates widely with sample size; always report request count alongside the window.

Read p95/p99 alongside:

- **Mean/max** for trend context, never replacing percentiles.
- **Timeouts/errors:** slow failing requests dropped from "successful request latency" make p95 look artificially fast. Report failures/timeouts and SLO failure rates side by side.
- **Payload buckets:** XL can run tens of times slower than S; bucketing exposes why.
- **Status codes:** `304` is nearly bodyless; `401` short-circuits in filters; `202` reflects async acceptance, not job completion.

### 10.2. Illustrative PromQL

When Prometheus exports classic histogram `http_server_requests_seconds_bucket` with a `uri` label, compute per-route p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri, method) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api"
    }[5m])
  )
)
~~~

Request rate by route:

~~~promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{
    application="orders-api"
  }[5m])
)
~~~

5xx ratio by route (meaningful only with adequate sample volume):

~~~promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{
    application="orders-api",status=~"5.."
  }[5m])
)
/
sum by (uri, method) (
  rate(http_server_requests_seconds_count{
    application="orders-api"
  }[5m])
)
~~~

These queries assume the example metric and tag names. Stacks using OpenTelemetry HTTP metrics (`http.server.request.duration`/`http.route`) and native histograms require matching metric names and query syntax rather than blind copy-paste. Never attach raw `/orders/ord_42` as a metric label to get per-order charts; use trace IDs when investigating individual requests.

## 11. Preserving HTTP Contracts and Business Correctness Under Benchmark

REST benchmarks are not just `GET 200`. Under load, the system must preserve HTTP semantics and data authorization:

| Case | What must hold | Dedicated measurement |
|---|---|---|
| `GET` with `If-None-Match` | Bodyless `304` on match, `200` on mismatch | Cache hit/revalidation ratio, `200` vs. `304` |
| `PATCH` with `If-Match` | `200` when fresh, `412` when stale without DB write | `412` rate, optimistic-lock failures |
| `POST` with `Idempotency-Key` | Retries with same key/body create zero duplicates | Logical creations vs. HTTP attempts |
| Paginated `GET` | Zero skipped/duplicated items per sort/cursor contract | Page depth, latency by page/size |
| `202 Accepted` | Job still in progress; requires operation monitor | Job queue latency and completion time |
| `429 Retry-After` | Clients avoid retry storms, honor quotas | Rejection rate and backoff adherence |
| JWT / tenant authorization | `401/403/404` leak zero unauthorized objects or metadata | Auth latency, negative-auth tests |
| Large payloads | Size caps, streaming/bounded bodies | Bytes, serialization/GC, `413`/`5xx` |

### 11.1. Retries Can Distort Offered Load

When hitting `503`, if a load generator auto-retries three times immediately, actual HTTP load **exceeds the target schedule**, creating a retry storm and masking root causes. To measure **raw API capacity**, disable automatic retries so first-attempt failures are visible. To simulate **production SDK behavior**, enable realistic retries—safe/idempotent operations only, exponential backoff + jitter, `Retry-After`, total deadlines—and report **retry counts separately**.

For POSTs, preserve the same `Idempotency-Key` across retries and verify server deduplication rather than minting a new key per retry of the same intent. For `PATCH` with `If-Match`, resolve `412` conflicts by re-reading and reconciling per business rules rather than stripping preconditions just to force `200`s.

### 11.2. Security While Generating Load

Benchmark only in **authorized environments** with test tokens scoped to test audiences/tenants and TLS verification enabled; never disable certificate/hostname checks to "save overhead" unless running an explicitly isolated, disclosed experiment. Never write tokens, emails, passwords, signed download URLs, or PII payloads into logs or metric labels.

To reflect production accurately, keep authentication enabled: never bypass JWT checks or object ACLs just to make numbers faster. To quantify auth overhead specifically, run a **separate controlled comparison** rather than publishing auth-disabled results as a production benchmark.

### 11.3. OpenAPI Contracts Support Representative Tests Without Guaranteeing SLOs

OpenAPI 3.1 publishes **input/pagination bounds, response content, and status codes** so load scripts avoid generating off-contract requests:

~~~yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
paths:
  /v1/orders:
    get:
      security: [{bearerAuth: []}]
      parameters:
        - name: limit
          in: query
          schema: {type: integer, minimum: 1, maximum: 100, default: 20}
        - name: cursor
          in: query
          schema: {type: string}
      responses:
        '200':
          description: Caller's page of orders
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    maxItems: 100
                    items: {type: object}
        '429':
          description: Rate limit
          headers:
            Retry-After:
              schema: {type: string}
  /v1/orders/{id}:
    get:
      security: [{bearerAuth: []}]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Order details
          headers:
            ETag: {schema: {type: string}}
        '304': {description: Not Modified, no body}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
~~~

`maxItems` constrains array length in schemas, **without guaranteeing small payloads or fast responses**: each item can still carry huge nested fields. Validate OpenAPI conformance with contract tests, then verify p95/p99 and payload sizes **with real measurements**. Operational targets like `400 RPS` or `p95 250 ms` belong to SLOs, never inferred from OpenAPI schemas.

## 12. Validating the Benchmark Before Trusting the Numbers

A **broken load script** can still produce a pretty dashboard. Before launching full load runs, run small sanity checks verifying:

1. **HTTP contract:** GET/POST/PATCH/HEAD return expected statuses, JSON schemas, `ETag`/`If-Match`, `Location`, and `400/401/403/404/412/429` errors.
2. **Fixtures:** every ID bucket exists, multiple tenants are present, size ratios match expectations, and endpoints are not returning empty/404 responses.
3. **Client script:** valid `Authorization`, JSON, URLs, and content types are sent; status checks fail immediately on regressions.
4. **Distribution:** route and size-bucket frequencies match targets over a large enough sample; verify **actual traffic** at gateway/server.
5. **Generator health:** the same config yields few or zero dropped iterations without CPU/network saturation.
6. **Server telemetry:** route templates appear across expected statuses without spawning per-order-ID labels.
7. **Repeatability:** warmup and measure windows are separated, external jobs do not interfere, and state does not drift across runs.

### 12.1. Unit Testing Metric Size Buckets in Java

For `PayloadMetrics` from section 9, use `SimpleMeterRegistry` to ensure metrics emit only four bounded buckets:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PayloadMetricsTest {
    @Test
    void assignsFixedBucketsWithoutUsingResourceIds() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new PayloadMetrics(registry);
            metrics.recordOrderPayload(1024);        // S
            metrics.recordOrderPayload(12 * 1024);  // M
            metrics.recordOrderPayload(200 * 1024); // L
            metrics.recordOrderPayload(900 * 1024); // XL

            assertEquals(1L, registry.get("orders.response.bytes")
                .tag("bucket", "XL").summary().count());
            assertEquals(4, registry.getMeters().stream()
                .filter(m -> m.getId().getName()
                    .equals("orders.response.bytes"))
                .count());
            assertTrue(registry.getMeters().stream()
                .noneMatch(m -> m.getId().getTags().stream()
                    .anyMatch(t -> t.getKey().equals("orderId")
                        || t.getKey().equals("tenantId"))));
        }
    }
}
~~~

This verifies **custom metric** cardinality bounds, **not** accurate HTTP wire-byte measurement. Verify `actualBytes` accuracy at the serializer/network boundary with multi-byte UTF-8, compression, and streaming rather than equating `String.length()` with byte count.

### 12.2. Minimal HTTP Contract Integration Test Before Load

Example `MockMvc` check for order creation asserting `201`/`Location` and required fields; auth/fixtures use Spring Security Test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderBenchmarkContractTest {
    @Autowired MockMvc mvc;

    @Test
    void createOrderReturnsValidContractBeforeLoad() throws Exception {
        mvc.perform(post("/v1/orders")
                .with(jwt().jwt(j -> j
                    .subject("benchmark-user")
                    .claim("tenant_id", "benchmark_tenant"))
                    .authorities(() -> "SCOPE_orders.write"))
                .header("Idempotency-Key", "test-create-001")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"productId":"p_bench_17","quantity":1}
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().exists("Location"))
            .andExpect(jsonPath("$.id").isNotEmpty());
    }
}
~~~

This snippet assumes endpoint support for `Idempotency-Key`, tenant/user fixtures, and product `p_bench_17`; **isolate and clean up test data**. One passing `MockMvc` test never proves 400 RPS throughput. Conversely, load tests never replace DB-level tests for deduplication/idempotency, optimistic locking, and object-level authorization.

### 12.3. Verify Real Data Sizes Instead of Trusting "S/M/L/XL" Labels

Sample responses per bucket and record:

~~~text
size_bucket | response_count | min_bytes | p50_bytes | p95_bytes | max_bytes
S           | ...            | ...       | ...       | ...       | ...
M           | ...            | ...       | ...       | ...       | ...
L           | ...            | ...       | ...       | ...       | ...
XL          | ...            | ...       | ...       | ...       | ...
~~~

If the "XL" pool actually returns `404` or 500-byte JSON due to permissions or serialization bugs, the benchmark is unrepresentative. When `Content-Encoding: gzip` is active, state clearly whether the table reports **decoded bytes**, **wire bytes**, or **DB row sizes**—never mix them.

### 12.4. Valid Experiments Need Explicit Validation Gates

Mark a run **INVALID** when seeded data is missing, tokens fail, dropped iterations exceed threshold, the generator saturates, metrics are missing, deployments/DB backups overlap the run, or the observed workload mix drifts far from target. When the app genuinely returns 5xx/timeouts under target load, that is a **system FAIL**, never a run to discard for prettier numbers. Separate **measurement errors** from **product failures**.

## 13. Reporting and Comparing Performance Changes

Use a report template like:

~~~text
Benchmark: Orders API / load test / benchmark_tenant (synthetic only)
Build: <commit/version>        JDK: <vendor+version>
SUT: 3 replicas, 2 vCPU/4GiB each; DB fixture 1 million orders
Tool: k6 <version>; script hash <...>; generator: dedicated host
Warmup: 3m + 30s transition (reported separately)
Measurement: 15m, target=400 iterations/s
Traffic: 55% GET detail, 20% list, 10% items, 10% POST, 5% PATCH
Data size: S=65%, M=25%, L=9%, XL=1% across fixture pools
Observed: offered iterations/s=?, achieved HTTP RPS=?, dropped=?
HTTP: status histogram=?, 5xx=?, timeout=?, 401/412/429=?
Latency: p50=?, p95=?, p99=? by route and size bucket
Resources: CPU=?, throttling=?, heap=?, GC=?, DB pool/locks=?
Correctness: duplicate creates=0; lost updates=0; tenant leaks=0
Decision: PASS/FAIL/INVALID; evidence & dashboard links (sanitized)
~~~

Never publish tokens, real tenants, real order IDs, raw query strings, PII, or response bodies. You can reference a **run ID in artifacts/reports** to link dashboards and builds, while keeping unique run IDs out of **HTTP metric tags** to prevent time-series accumulation.

### 13.1. Responsible A/B Comparisons

Suppose Build B lowers GET p95 from 180 → 150 ms while inflating XL p99 from 800 → 1,400 ms. Claiming "p95 is 17% faster" hides a regression on large payloads. Comparison tables should include:

| Metric | Build A | Build B | Decision |
|---|---:|---:|---|
| GET detail p95 | 180 ms | 150 ms | Improved |
| GET XL p99 | 800 ms | 1,400 ms | Regression to investigate |
| POST p95 | 420 ms | 440 ms | Check variance / repeat runs |
| 5xx | 0.1% | 0.1% | Equivalent |
| Dropped iterations | 0 | 0 | Valid test |
| Duplicate logical creates | 0 | 0 | Correctness preserved |

These are **hypothetical values**. Never treat small deltas as meaningful without repeated runs, spread intervals, and matching environments. When caches are involved, keep identical warm/cold cache policies across builds.

### 13.2. Questions Every Result Must Answer

1. Was the offered arrival rate sustained accurately? Were there dropped iterations or generator queues?
2. Did every **critical** route meet its own latency/error SLO rather than only a global average?
3. How did S/M/L/XL sizes drive tail latency, and did actual response sizes match expectations?
4. Which resource—CPU, heap/GC, DB pools, locks, caches, or downstreams—approached saturation before errors appeared?
5. Did the benchmark preserve HTTP semantics, idempotency, authorization, and business state?
6. Are results reproducible across runs and nodes, and what assumptions/limits remain untested?

A claim like "500 RPS at 100 ms p95" is **incomplete** without error rates, test duration, data scale, concurrency, cache state, environment specs, and percentile methodology.

## 14. Practice Lab: Benchmarking Orders API with Representative Load

**Scenario:** a Spring Boot application exposes `GET /v1/orders/{id}`, `GET /v1/orders?limit&cursor`, `GET /v1/orders/{id}/items`, `POST /v1/orders`, and `PATCH /v1/orders/{id}`. The stack includes a JWT Resource Server, Spring Data JPA, Redis cache, PostgreSQL, an outbox worker, and Prometheus metrics. Users report slow deep-page list GETs and slow POSTs at peak hours even though internal benchmarks report 20 ms.

**Tasks:**

1. Build a route/method/status table and workload mix from anonymized telemetry; propose normal and peak offered rates.
2. Seed at least four size buckets (S/M/L/XL) with multiple IDs, long-tail items, hot/cold skew, and deep cursor pages.
3. Write an open arrival-rate k6 script separating warmup/measurement with test tokens, timeouts, max VUs, and thresholds; explain why **iterations/s ≠ HTTP RPS**.
4. Build a closed-loop variant modeling user journeys and think time; explain why throughput drops automatically when latency rises.
5. Run at least two benchmarks—warm steady-state and cold-start/cold-cache—reporting each separately.
6. Enable Actuator/Micrometer with route-template labels, p95 histograms, DB pools, and GC, excluding order IDs/tenants/tokens from labels.
7. Measure HTTP `200/201/202/304/401/409/412/429/503`, actual response sizes, and failed-check rates; distinguish fixture bugs from server errors.
8. Verify POST retries keep `Idempotency-Key` and PATCH uses `If-Match`; verify in the DB that zero duplicate creates or lost updates occurred.
9. Execute multiple independent runs with identical fixtures/config, summarizing offered/achieved load, p95/p99 per route/size, errors, and CPU/DB saturation.
10. Propose one improvement (pagination index, connection pool, query batching, or serialization), re-run, and prove **zero regression on XL/p99**.

**Pass criteria:** the benchmark sustains offered load, includes genuinely distinct S/M/L/XL payloads, separates warm vs. cold runs, never omits failing requests, proves DB/auth correctness, and delivers a reproducible A/B comparison.

## 15. End-of-Lesson Checklist

| Check question | Pass when |
|---|---|
| Are targets quantified? | Offered load, window, latency/error SLOs, and counting rules are explicit |
| Is load representative? | Route/method/status/tenant mix, read/write flows, hot/cold skew |
| Is size distribution modeled? | S/M/L/XL verified with actual byte and item counts |
| Is warmup separated? | Clear stability criteria; cold starts never blended into steady state |
| Is severe coordinated omission avoided? | Suitable arrival model; dropped and achieved counts tracked |
| Does the generator have headroom? | Generator CPU, network, and VUs never saturate |
| Is observability complete? | HTTP, GC, DB, caches, queues, downstreams; bounded route labels |
| Are HTTP semantics intact? | `201/202/304/409/412/429`, auth, idempotency, preconditions |
| Are private assets safe? | Test tokens, zero PII, zero real-money charges |
| Are results reproducible? | Commit, JDK, fixtures, configs, repeated runs, and variance recorded |
| Are errors kept visible? | Timeouts, 5xx, business conflicts, and invalid runs reported clearly |

## 16. Key Takeaways

**A trustworthy benchmark is an experiment with representative workloads, controlled warmup, and verified data distributions.** Repeating one tiny cached ID millions of times does not represent APIs handling pagination, long-tail payloads, auth, DB writes, and concurrent updates. RPS alone is never enough; report offered vs. achieved rate, per-route/per-size p95/p99, errors, GC, DB, caches, and whether the generator sustained its schedule.

Separate **Java microbenchmarks**, **end-to-end HTTP load tests**, **cold starts**, and **steady state** according to purpose. Optimization only counts when REST contracts, security, and consistency remain intact under load and results can be **reproduced, audited, and explained**.
