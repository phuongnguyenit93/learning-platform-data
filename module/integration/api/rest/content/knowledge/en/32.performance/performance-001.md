# Setting a Latency Budget and Identifying the Critical Path

## 1. The Problem: An API That Is Fast on Average, Yet Users Still Wait

The Orders API returns **GET /api/orders/{id}** in **85 ms** on average, but occasionally takes **1.5 seconds** when the inventory service is slow. The dashboard only displays the average, so it reports "healthy"; meanwhile, sales staff complain that the order details page intermittently hangs. The development team increases the thread count in Spring Boot without identifying whether requests are waiting on the **database, a downstream service, or a connection queue**. As a result, CPU usage rises while *tail latency* remains poor.

To improve performance with evidence, we need to answer:

1. **Where to where are we measuring?** Latency at the client, gateway, or server?
2. **How fast is fast enough?** What are the budget and SLO for each operation?
3. **Which processing path determines total duration?** Which parts run sequentially, and which can run in parallel?
4. **When a dependency is slow or overloaded, who stops first?** How do deadlines, timeouts, retries, queues, and fallbacks coordinate?
5. **Which data confirms the result?** Percentile metrics, tracing, and load tests under reproducible conditions.

This lesson belongs to the **Performance** chapter of the **INTEGRATION_API_REST** module: REST design based on resources, URIs, HTTP methods/status codes, and data contracts; along with pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing using Java/Spring or equivalent technologies. The focus is on **establishing a latency budget and identifying the critical path**, not micro-optimizing every line of Java or rewriting lessons on caching and pagination.

**Learning outcomes:** define SLIs/SLOs with clear measurement scopes, decompose a request into sequential steps and parallel branches, set timeouts based on remaining deadline, use metrics/tracing to locate bottlenecks, design graceful degradation without breaking permissions or business rules, and run load tests as well as fault injection.

## 2. Defining Latency Before Allocating a Budget

**Latency** is the time to complete an operation according to a defined observation point. A request passes through multiple checkpoints:

~~~text
Client                  Gateway                  Spring API            DB/Downstream
  |-- DNS/TLS/RTT -------->|-- routing ------------>|-- auth, handler ---->|-- query/call --|
  |                       |                        |<------ response ------|                |
  |<------- response -----|<------------------------|                                        |
~~~

| Measurement | Start / End | Suitable for |
| --- | --- | --- |
| **Client-perceived latency** | Before the client sends until the full response is received. | Real user-experience SLOs, including network and buffering. |
| **Edge/gateway latency** | Gateway receives the request until it finishes sending the response. | Server-side SLOs across the proxy/API layer. |
| **Application handler latency** | Spring starts processing until completion at the instrumentation point. | Evaluating the application, excluding most network overhead. |
| **Dependency latency** | Starting the DB/HTTP call until receiving the result. | Finding slow dependencies, including connection wait if measured. |
| **Queue wait** | Request/task is queued until service begins. | Detecting pool saturation, backlog, and connection acquisition delays. |

If the SLO is measured at the gateway while the dashboard uses a controller timer, **they must not be treated as the same metric**. Explicitly specify the API route, method, client type, region, payload size, status, load conditions, time window, and clock placement.

### 2.1. SLI, SLO, and Error Budget Differ from Latency Budget

- **SLI (Service Level Indicator):** a concrete measurement, for example the latency distribution of GET on a single order at the gateway or the ratio of requests below a threshold.
- **SLO (Service Level Objective):** a target, for example over 28 days, at least **95%** of valid GET requests complete under **300 ms** at the gateway. You can add **p99 < 700 ms**; this is an **illustrative target**, not a mandatory REST standard.
- **Latency budget:** the total time allocated across processing steps and reserve slack, such as **300 ms** for GET.
- **Error budget:** the proportion of requests allowed to miss the SLO within the window, **not the remaining milliseconds of a single request**.

Do not take p95 from 5 requests and conclude that the monthly SLO is met: sufficient traffic, an observation window, and an adequate sample size are required. At low traffic volumes, report the level of uncertainty.

### 2.2. Mean, p50, p95, and p99 Differ

Suppose 100 GET requests run: **95 requests take 60 ms**, while **5 requests take 1,000 ms**. The mean is **107 ms**, yet users in the slow group still wait one full second. The p95/p99 percentiles reveal the tail (exact values depend on the quantile definition/interpolation):

- **p50** describes the typical experience; **p95/p99** reflect the slow tail caused by queuing, GC, contention, downstream services, or retries.
- **Mean** is useful for certain workload analyses but easily hides a small fraction of very slow requests.
- **Do not sum the p95 of individual steps to derive the end-to-end p95**: quantiles are not linearly additive. Likewise, **max(p95 of A, p95 of B)** is not accurately the p95 of max(A, B) when running in parallel.

Step budgets are **planning targets with a buffer**; they must be validated against the actual measured end-to-end distribution.

## 3. Identifying the Critical Path

A request can be represented as a dependency graph (DAG). The **critical path** is the path with the longest total duration among the branches that must complete **before** the API returns a response. Work running after the response (valid async auditing, asynchronous indexing) does not lie on the direct critical path, though it still has SLOs and side effects to monitor.

For example, **GET /api/orders/{id}** requires:

~~~mermaid
flowchart LR
    A["Ingress + authentication 20 ms"] --> B["DB read order 65 ms"]
    B --> C["Pricing service 80 ms"]
    B --> D["Inventory service 110 ms"]
    C --> E["Assemble DTO + serialize 20 ms"]
    D --> E
    E --> F["Response/edge 15 ms"]
~~~

Assume these numbers are **illustrative durations of a single request**, not independent p95s. If Pricing and Inventory run **sequentially**, the critical path equals **20 + 65 + 80 + 110 + 20 + 15 = 310 ms**. If the two calls are **independent and actually run concurrently**, the longest path goes through Inventory: **20 + 65 + max(80, 110) + 20 + 15 = 230 ms**. The Pricing branch finishes earlier, yet still consumes connections/CPU/quota and carries its own failure risk.

**Parallelism is not free:** if two independent dependencies each have a 95% probability of completing within their respective thresholds, the probability that both are fast is only about **0.95 × 0.95 = 90.25%**. Large fan-out can worsen **tail latency and failure rates** even while average duration drops. Do not spawn unbounded requests/threads just to "go parallel".

### 3.1. How to Identify the Critical Path from Traces

1. Select **complete traces** with the same route/status/traffic shape; locate the root server span and child spans.
2. Compare **start/end times**: DB queries, connection acquisition, outbound HTTP, JSON encoding, security filters, and queue/task scheduling.
3. Sum **sequential segments and the last branch to finish**. Simply adding all child span durations easily **double-counts concurrent segments**.
4. Distinguish **self-time** from waiting on downstream calls/locks/pools. A method with a 200 ms span does not necessarily spend 200 ms of CPU time.
5. Repeat across multiple traces at **p95/p99 and under high load**; the critical path can shift depending on request type.

Stream-wide metrics show the distribution; tracing explains why. Tail-based sampling can retain slow/errored traces, but cost and sensitive data must be controlled.

### 3.2. Special Processing Paths

| Operation | Typical critical path | Should not be forced onto the synchronous path |
| --- | --- | --- |
| **GET /orders/{id}** | Auth → DB/cache → required enrichment → serialize. | Search reindex, email notification. |
| **GET /orders?status=...** | Auth/tenant filter → DB/search query → pagination/serialize. | Unbounded N+1 fetches. |
| **POST /orders** | Validate/auth → transaction/constraint/idempotency → commit → response. | Partner email/analytics inside the transaction. |
| **POST /exports** | Validate/authorize → persist durable job → 202 monitor. | Generating a large file before returning ACK. |

Do not optimize by skipping validation, tenant authorization, idempotency, or DB constraints. If moving a step to async, update the **HTTP contract and state model** accordingly—do not return 201 when the resource has not been created yet.

## 4. Allocating a Budget with Slack, Not Summing p95s

Suppose the target is **gateway-to-response p95 ≤ 300 ms** for GET of a single order in one region, with a maximum payload of 25 KiB, at expected load. The table below represents **step targets for planning**, not a sum of statistical p95s:

| Step on the critical path | Design target |
| --- | ---: |
| Gateway/edge overhead | 20 ms |
| Authentication + authorization | 20 ms |
| DB read order (including connection wait) | 65 ms |
| Longest branch in parallel Pricing/Inventory | 110 ms |
| Mapping/serialization/response completion | 25 ms |
| **Slack** for scheduling, GC, and other variance | **60 ms** |
| **Planned total** | **300 ms** |

Slack is **not time allowed to be wasted**: it absorbs variance that a step-target table cannot fully account for. Thresholds must be calibrated from real traces and **re-verified with end-to-end SLIs**.

### 4.1. Deadline Differs from Timeout

- **Deadline:** the absolute cutoff after which the entire operation no longer has value; each step computes **remaining time**.
- **Connect timeout:** limit for waiting to establish a connection.
- **Read/response timeout:** limit for waiting on the server to send/read the response.
- **Queue/acquisition timeout:** limit for waiting on a thread, HTTP connection pool, or DB connection.
- **Retry budget:** allowed time and attempts within the remaining deadline.

**Do not set every downstream timeout to 300 ms and expect a 300 ms API.** If the DB already spent 80 ms, and serialization plus slack remain, inventory is allowed less than 300 ms. Total time must be bounded by the remaining deadline.

### 4.2. Using a Monotonic Clock for Elapsed Time

In Java, **System.nanoTime()** is suitable for measuring elapsed intervals within the same process; do not use **Instant.now()** for elapsed duration because the wall clock can be adjusted. Across different services/processes, propagate timeouts or deadlines defined according to the protocol/library; clocks across machines can drift. Never trust a caller-supplied deadline header to expand quota indefinitely.

## 5. Java/Spring: Bounding Each Step by Remaining Time

### 5.1. Deadline Helper for a Synchronous Request

In a Java service, a deadline can be computed once when the operation starts and passed to the calls that need bounding. Java 17+ example:

~~~java
import java.time.Duration;

final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(Duration totalBudget) {
        if (totalBudget.isZero() || totalBudget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        return new Deadline(System.nanoTime() + totalBudget.toNanos());
    }

    Duration remainingCapped(Duration localCap) {
        long remaining = endNanos - System.nanoTime();
        if (remaining <= 0) {
            throw new DeadlineExceededException();
        }
        long capped = Math.min(remaining, localCap.toNanos());
        if (capped <= 0) {
            throw new DeadlineExceededException();
        }
        return Duration.ofNanos(capped);
    }
}

class DeadlineExceededException extends RuntimeException {}
~~~

**Limitation:** this deadline is **in-process**, not a timestamp sent to another system; only use realistic bounded budgets to avoid unnecessary overflow. When an API gateway enforces its own deadline, the application must subtract already elapsed time and reserve time to finish the response. Once time runs out, **stop starting new work**, rather than merely returning an error at the end while everything keeps running.

### 5.2. Downstream HTTP with Both Connect and Request Timeouts

Example using JDK HttpClient in a Spring service to call inventory; the target URI is fixed, item ID is a UUID, and no user-supplied URL is accepted:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

final class InventoryHttpClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(50))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    String readInventory(
            UUID itemId, String serviceAccessToken, Deadline deadline)
            throws IOException, InterruptedException {
        Duration timeout = deadline.remainingCapped(
                Duration.ofMillis(120));

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.internal.example/api/items/"
                        + itemId))
                .timeout(timeout)
                .header("Accept", "application/json")
                .header("Authorization",
                        "Bearer " + serviceAccessToken)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Inventory response status " + response.statusCode());
        }
        return response.body(); // Example: deserialize a bounded JSON DTO.
    }
}
~~~

**This sample is not a production client yet:** the caller must handle timeouts, InterruptedException (restoring the interrupt flag if caught for handling), distinct 401/403/404/429/5xx statuses, response size limits, a token provider, circuit breakers, and controlled retries. **HttpRequest.timeout** does not replace the overall gateway request deadline: queuing and serialization inside the application still consume budget; **connectTimeout** does not replace read/request timeout. An HTTP call may finish later than when the client stops waiting if the lower transport does not support cancellation; never assume a timeout rolls back downstream side effects.

### 5.3. Spring RestClient: Factory-Level Timeouts, Not Just Controller-Level

With **Spring Framework 6.1+**, an example creating a client with an explicit transport and timeout:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class DownstreamClientConfig {
    @Bean
    RestClient pricingClient(RestClient.Builder builder) {
        HttpClient jdk = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(50))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        JdkClientHttpRequestFactory transport =
                new JdkClientHttpRequestFactory(jdk);
        transport.setReadTimeout(Duration.ofMillis(110));

        return builder
                .baseUrl("https://pricing.internal.example")
                .requestFactory(transport)
                .build();
    }
}
~~~

**The request factory's read timeout and connect timeout do not automatically bound the end-to-end total** (queuing, retries, pre/post-call processing); the API must manage the overall deadline in the service/orchestrator. Depending on the HTTP engine and Spring version, specific timeout properties and connection pool behavior vary, so **test the actual transport** rather than only seeing a configured property. Do not create a new HttpClient per request; reuse the client/pool.

### 5.4. Mapping Timeouts to Semantically Correct HTTP Statuses

**An outbound timeout does not mean HTTP 504 in every situation.** A gateway/proxy may return **504 Gateway Timeout** when it does not receive an upstream response in time; an application backend calling a dependency that times out may return **503 Service Unavailable**, 502/504 depending on proxy architecture, or a contract-defined Problem Details response. Classify by failure location, retriability, and fallback capability; do not turn every exception into **408 Request Timeout** (408 is about the server waiting to receive the request from the client).

Do not retry a **POST with side effects** solely due to a timeout: the downstream service may already have committed. If the API uses an idempotency key, retries must use the **same key / same logical command** per the contract; for safe GETs, still bound attempts and remaining deadline.

## 6. Finding the Real Cost: CPU, Database, Pools, Serialization, and Queues

The critical path does not only consist of spans named HTTP calls. A request can be slow because it **waits for resources** before doing any work:

| Symptom | Possible cause | Data to distinguish |
| --- | --- | --- |
| p99 rises with QPS while CPU remains low | DB/HTTP pool waiting, locks, downstream saturation. | Connection acquisition wait, active/idle/pending counts, DB lock wait. |
| High CPU, many runnable threads | Heavy JSON serialization, regex, crypto, GC pressure, excessive concurrent requests. | CPU profile, allocation/GC, thread dump, JFR. |
| One GET generates hundreds of SQL calls | **N+1 queries** as ORM iterates over collections. | Query count per request, SQL spans, batch/fetch plan. |
| Large responses increase the tail | Payload/serialization, compression, client/network throughput. | Response bytes, serialization time, outbound bytes/TTFB. |
| Low p95 but periodic p99 spikes | GC pauses, cache expiry, batch jobs, connection churn. | GC pause timeline, cache misses, scheduler activity. |
| Normal CPU but queue depth keeps growing | Arrival rate > service capacity or shared bottleneck. | Incoming RPS, throughput, queue latency, rejection metrics. |

### 6.1. N+1 on Collection Endpoints

For example, **GET /api/orders?limit=50** returns 50 orders, and each order queries the DB for customer and inventory: round trips can reach **1 + 50 + 50**, even if each SQL query takes only a few ms. Fix with DTO projections, bounded batch/IN lookups, controlled join/fetch plans, or an appropriate denormalized read model. Do not blindly join every collection in JPA to avoid N+1: that can cause row multiplication and break pagination.

**Choose query plans based on real data:** proper indexes for filters/sorts, a unique tie-breaker for pagination, parameterized queries, and tenant scope enforcement. Optimizing by dropping the tenant predicate or sharing cached private data is a security flaw.

### 6.2. Queuing Can Break Latency Before CPU Hits 100%

**Little's Law** in steady state: the number of requests in the system **L ≈ λ × W**, where λ is throughput (requests/second) and W is average residence time (seconds). At 150 req/s and W = 0.2 s, there are roughly **30 requests** in the system on average; when W rises to 1 s, that number becomes roughly **150** even though incoming traffic has not changed. This is an **average relationship in steady state**, not a formula to predict exact p99 or queue length at any arbitrary instant.

As load approaches maximum capacity, queue time typically rises sharply. Increasing thread counts without increasing DB pool or downstream capacity can cause **more requests to wait together**, increasing memory usage, timeouts, and retry storms. Measure **arrival rate, service rate, concurrency, queue depth, drops/rejections**, and bound intake.

### 6.3. Limiting Fan-Out and Choosing What Must Be Synchronous

- Call only the dependencies **truly required for the current representation**; secondary fields can be lazy-loaded on demand or served from an eventually consistent projection.
- When parallelizing, bound **connections, tasks, and in-flight downstream calls**; use bulkheads/circuit breakers where appropriate.
- If inventory data determines **whether an item can be sold**, never serve stale values unconditionally just to lower latency. If pricing is unavailable, return an explicit error or a product/business-approved fallback.
- Do not make external HTTP calls inside a long-running DB transaction; locks can be held across network timeouts and degrade all other requests.

## 7. Parallelizing Properly: WebFlux and Pipeline-Wide Deadlines

In Spring WebFlux, **Mono.zip** waits for multiple independent publishers and returns once all results arrive. The example below illustrates the pipeline only, assuming the database driver/repository and HTTP client are **reactive/non-blocking**:

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

record OrderRecord(UUID id, UUID itemId, String status) {}
record Price(long amountMinorUnit) {}
record Availability(boolean inStock) {}
record OrderDetails(UUID id, String status,
                    long amountMinorUnit, boolean inStock) {}

interface ReactiveOrderRepository {
    Mono<OrderRecord> findAuthorized(String actor, UUID id);
}
interface PricingGateway {
    Mono<Price> getPrice(UUID itemId);
}
interface InventoryGateway {
    Mono<Availability> getAvailability(UUID itemId);
}

@Service
class OrderDetailsService {
    private final ReactiveOrderRepository orders;
    private final PricingGateway pricing;
    private final InventoryGateway inventory;

    OrderDetailsService(ReactiveOrderRepository orders,
                        PricingGateway pricing,
                        InventoryGateway inventory) {
        this.orders = orders;
        this.pricing = pricing;
        this.inventory = inventory;
    }

    Mono<OrderDetails> getAuthorized(UUID id, String actor) {
        return orders.findAuthorized(actor, id)
                .switchIfEmpty(Mono.error(new OrderNotFoundException()))
                .flatMap(order -> Mono.zip(
                        pricing.getPrice(order.itemId()),
                        inventory.getAvailability(order.itemId()))
                    .map(tuple -> new OrderDetails(
                            order.id(), order.status(),
                            tuple.getT1().amountMinorUnit(),
                            tuple.getT2().inStock())))
                .timeout(Duration.ofMillis(240));
    }
}

class OrderNotFoundException extends RuntimeException {}
~~~

**Note:** Mono.zip starts both branches upon subscription without blocking the WebFlux handler. The **240 ms timeout covers this pipeline**, excluding part of ingress/serialization/gateway overhead; a 300 ms gateway target must reserve the remainder. A Reactor timeout sends a cancel signal upstream, **not proof that the downstream service stopped computing or rolled back side effects**. Configure timeouts, connection pools, concurrency limits, and circuit breakers **per WebClient/gateway**, not just a single outer Mono timeout.

If DB access is **blocking JPA/JDBC**, do not call it directly on the event loop and treat it as non-blocking. Use the Spring MVC model or offload blocking work to an appropriately bounded scheduler, accounting for queue wait and resource limits. Do not switch to reactive merely assuming it is "faster by default".

### 7.1. Waiting for Both Is Not Always Necessary

**Mono.zip** fails if either branch errors (unless explicitly handled), so any optional dependency needs its own business contract. For an inventory field required to accept an order, you must **fail safely** when uncertain. For auxiliary recommendations on an order details page, enrichment can be omitted when slow to return a minimal **schema-compliant** representation; track the rate of degraded responses, and never return fake data as official values.

## 8. Observing Performance with Micrometer/Tracing

**Metrics** answer "how many requests are slow and where by percentile"; **tracing** answers "which sequence of steps consumed time for a specific request"; **profiling** helps pinpoint CPU/allocations. Combine all three rather than judging from a single representative trace.

### 8.1. Metrics at the HTTP Boundary

Spring Boot Actuator/Micrometer can collect request metrics/observations, with names and labels depending on version/registry:

- **Route template** such as **/api/orders/{id}**, not each order ID as a label.
- **Method, status, outcome**, and client/downstream groups with controlled cardinality.
- **Histogram buckets** if computing p95/p99 from Prometheus; counters for RPS/errors and gauges/timers for pools/queues.
- **Payload size, DB count, GC, and external HTTP duration** to isolate bottlenecks.

An **illustrative PromQL query** when the registry has corresponding histograms enabled (verify label names against your actual environment):

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      uri="/api/orders/{id}", method="GET"
    }[5m])
  )
)
~~~

Histogram buckets compute **approximate** quantiles and can be affected by bucket boundaries or low sample counts. **Do not average p95s across instances**: aggregate bucket counts first, then compute the quantile. Separate GET from POST and successful from error flows if SLOs define them that way; do not let fast 5xx errors make the overall dashboard look "faster" without separate reporting.

### 8.2. Instrumenting a Named Service Section with Low-Cardinality Tags

~~~java
import java.util.UUID;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

interface AuthorizedOrderRepository {
    OrderRecord findAuthorized(String actor, UUID id);
}

@Service
class ObservedOrderLookup {
    private final AuthorizedOrderRepository repository;
    private final ObservationRegistry registry;

    ObservedOrderLookup(AuthorizedOrderRepository repository,
                        ObservationRegistry registry) {
        this.repository = repository;
        this.registry = registry;
    }

    OrderRecord load(UUID id, String actor) {
        return Observation.createNotStarted("orders.lookup", registry)
                .lowCardinalityKeyValue("operation", "get-one")
                .observe(() -> repository.findAuthorized(actor, id));
    }
}
~~~

**Do not put orderId, email, token, or userId into low-cardinality metric tags**, as doing so causes time-series explosion, high cost, and potential data leaks. In tracing, IDs may appear in context with controlled retention/access, though secrets/PII must still be avoided. Instrument each dependency at the right boundary and avoid **double-counting timing** from overlapping auto/manual layers.

### 8.3. End-to-End Tracing and Overhead

With Micrometer Tracing/OpenTelemetry, propagate context across HTTP clients, DB calls, async tasks, and messaging as supported by the framework. Each span should have a stable name like **orders.get**, **orders.db.read**, **inventory.get**, **pricing.get** and error status; use route templates instead of URIs containing concrete IDs. Enable budgeted sampling; **never attach Authorization headers, sensitive request bodies, SQL bind params, or cookies** to span attributes. Instrumentation adds overhead, so test before increasing sampling rates.

With Spring MVC, measure **actual response completion** if streaming/async: a timer that stops when the controller returns may miss the time spent writing the body to the socket. Correlate server, proxy, and client metrics using the same request ID/trace.

## 9. Load Testing to Validate Budgets, Not Just Running One Fast Request

**A single 50 ms curl does not prove a 300 ms p95 under 150 concurrent requests.** Load testing requires specifying arrival rate, request mix, dataset, cache and downstream conditions, warm-up duration, and pass criteria before running. Never run sudden load tests against production without authorization and load-control plans.

### 9.1. Test Types

| Test | Purpose | Signals to look for |
| --- | --- | --- |
| **Baseline** (low traffic) | Know the no-load cost. | Base DB, serialization, and network overhead. |
| **Steady load** at forecast level | Verify SLOs and stability. | p50/p95/p99, RPS, errors, pool wait. |
| **Step/ramp load** | Find the saturation point. | Throughput plateaus while p99/queues grow. |
| **Spike** | Test autoscaling, load shedding, and timeouts. | 429/503, backlog, post-spike recovery. |
| **Soak** over sufficient duration | Detect memory/GC/connection leaks. | GC trend, pool exhaustion, accumulating lag. |
| **Fault injection** | One dependency slow, timing out, returning 429, or dropping connections. | Proper deadline/abort/retry/circuit breaker behavior, no cascading failure. |

**Keep data representative:** order counts in the DB, customer/tenant skew, cache hit/miss ratios, JSON payloads, GET/POST ratios, and paginated page numbers. A benchmark repeatedly calling GET on a single hot-cached order cannot represent filtered collection queries.

### 9.2. k6 Example: Constant Arrival Rate and Thresholds

Example run in an **authorized staging environment**, a single script measuring only order GETs to analyze this route:

~~~javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    readOrders: {
      executor: "constant-arrival-rate",
      rate: 50,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 100,
      maxVUs: 200
    }
  },
  thresholds: {
    http_req_duration: ["p(95)<300", "p(99)<700"],
    http_req_failed: ["rate<0.005"]
  }
};

export default function () {
  const base = __ENV.BASE_URL;
  const id = __ENV.ORDER_ID;
  const token = __ENV.ACCESS_TOKEN;
  if (!base || !id || !token) {
    throw new Error("Missing test-only configuration");
  }
  const result = http.get(
    base + "/api/orders/" + encodeURIComponent(id),
    {
      headers: {
        Accept: "application/json",
        Authorization: "Bearer " + token
      },
      timeout: "1s",
      tags: { route: "GET /api/orders/{id}" }
    }
  );
  check(result, { "returns 200": r => r.status === 200 });
}
~~~

**Measurement note:** k6 **http_req_duration** measures the HTTP exchange as defined by the tool (typically sending/waiting/receiving, excluding some DNS/connect/blocked phases), so it **differs from the gateway SLI**. Use the script for performance regression from the load generator side, then cross-check gateway/client metrics to conclude on the real SLO. The thresholds in the example apply to all traffic in the script; when testing multiple routes, group tags and thresholds by route/status rather than aggregating all requests.

**Arrival-rate scenarios** attempt to initiate 50 iterations/s; if VUs are insufficient, k6 records **dropped_iterations**, which must be reported alongside results. Do not assume the system handled 50 req/s merely because the test was configured for 50. Always monitor **achieved RPS, 4xx/5xx, duration, queue wait, database pool, and downstream services**, not just the p95 threshold.

Tokens must be test-environment only, scoped to read only fixture data, and never printed in reports or CI logs. Vary IDs and inputs to avoid a 100% cache hit rate if real workloads include cache misses. Never let load tests create real orders or trigger external webhooks/emails.

### 9.3. Critical Path Test Matrix

| ID | Injected condition | What to verify |
| --- | --- | --- |
| P01 | DB responds 80 ms slower | Trace shows DB on the critical path; end-to-end increase follows an explainable relationship. |
| P02 | Inventory takes 200 ms | Deadline/downstream timeout stops prolonged requests; error/fallback matches contract. |
| P03 | Pricing and Inventory run concurrently | Both branch spans overlap in the trace, while concurrency remains bounded. |
| P04 | DB pool runs out of connections | Acquisition wait is visible; app rejects/times out cleanly instead of queuing unboundedly. |
| P05 | Non-essential broker/email/auxiliary downstream fails | Core business command still commits properly if designed with outbox/async; secondary errors are tracked. |
| P06 | Client cancels or times out | Subsequent work is not started unnecessarily; pools/threads are released where possible. |
| P07 | Retryable 503 and Retry-After | Retries do not exceed deadline; attempts/circuit breaker/retry budget are bounded. |
| P08 | POST with side effects commits then loses ACK | No duplicate order is created when retried with the same idempotency key. |
| P09 | N+1 queries when limit increases from 10 to 100 | Query count/latency growth is detected; improved via batching/DTO projection. |
| P10 | Endpoint is slow but fails fast for 50% of requests | Dashboard does not report "faster" just because errors return quickly; track successes/errors separately. |
| P11 | Large-data tenant or large payload | Filter, paging, response size limits, and authorization are not bypassed to meet targets. |

**Test against a real DB/downstream or controlled fake**, not just mocks returning instantaneously. A unit test using Thread.sleep to simulate latency helps verify deadline logic, but does not model connection acquisition, TLS, pooled connections, or GC. Use network/test-server fault injection and test under forecast load to observe the real critical path.

## 10. Overload, Retries, and HTTP Statuses: Fast Must Still Be Correct

### 10.1. Deadlines Combined with Load Shedding

If incoming requests exceed processing capacity, unbounded queues only delay failure and can exhaust memory. Designs need bounds:

1. **Ingress concurrency/rate limits:** per tenant/API key/route or identity with fair policies.
2. **DB/HTTP connection pools:** set max in-flight limits, acquisition timeouts, and observe pending queues.
3. **Bulkheads:** prevent one slow downstream from consuming all workers/connections for other endpoints.
4. **Deadline-aware fail fast:** reject requests early when insufficient time remains to complete validly.
5. **Circuit breakers/health-based routing:** curb incident amplification, with probes and controlled recovery.

Overload errors may return **429 Too Many Requests** when caller quota/rate limit is exceeded or **503 Service Unavailable** when the service is temporarily overloaded. **Retry-After** can instruct clients to wait, but only include it when there is a sound basis for an appropriate delay:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429
}
~~~

**Retry-After: 2** is in seconds, not milliseconds; the header can also contain an HTTP-date. Clients need **exponential backoff + jitter**, maximum attempt limits, a **total deadline**, and respect for idempotency. Never retry 400/401/403/validation errors as transient failures; 409/412 require business conflict resolution rather than blind resending.

### 10.2. Tail Latency Amplified by Retries

A request already 200 ms late that starts retrying a dependency at the last second can blow past its deadline and add load onto an already overloaded service. **Retries are not free:** they consume capacity, connections, and threads, and can trigger a **retry storm**. Consider retrying only GETs or server-supported idempotent writes, on likely transient errors, when sufficient remaining budget exists. Hedged requests can reduce tail latency in some read workloads, but they **increase traffic** and require idempotency/resource limits; never use them indiscriminately for side-effecting operations.

### 10.3. Fallbacks, Caching, and Correctness

If a response requires real-time inventory status to accept payment, returning a **stale cached value as the latest truth** can violate business rules. If an enrichment service is non-critical, core data can be returned with optional fields marked unavailable per the **agreed OpenAPI/schema**. Never add a fallback that leaks another tenant's data, skips validation, or reuses a caller's credentials to access a downstream with the wrong audience. Hitting an SLO while returning wrong information is not success.

**HTTP caching/Redis** can reduce DB read paths, yet must respect **ETag, Cache-Control, Vary, authorization scope, invalidation, and freshness contracts**. Comparing cache-hit p95 against no-cache p95 without accounting for miss rates and TTL variance yields misleading conclusions.

### 10.4. Do Not Turn Every Slow Operation into 202 Accepted

**202 Accepted** makes sense when the API genuinely accepts an **asynchronous operation** and publishes how to track it:

~~~http
POST /api/exports HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{"status":"PAID"}

HTTP/1.1 202 Accepted
Location: /api/operations/op-42
Retry-After: 3
Content-Type: application/json

{"operationId":"op-42","status":"PENDING"}
~~~

The example shows two consecutive HTTP messages for illustration. **Durably enqueuing the job** is a prerequisite before returning 202; provide a monitor API, FAILED/SUCCEEDED states, retries, and separate access control. Do not return 202 for an already committed update just because search indexing is slow; do not push a job to an in-memory queue and return 202 as though it were durable.

## 11. Investigation Workflow When p99 Spikes

Do not optimize a "slow endpoint" by guesswork. A short, repeatable workflow:

1. **Narrow down the problem:** GET or POST? region/tenant, payload, cache hit/miss, status? How are p95/p99 latencies of **successes and failures** changing?
2. **Check load and queues:** arrival/achieved RPS, concurrency, max threads, DB/HTTP connection pool pending counts, rejected tasks, GC pauses.
3. **Inspect complete slow traces:** identify time before the root service span (gateway), queue time, and the **actual critical path** rather than summing child durations.
4. **Check downstream services:** latency at target services, timeouts/retry attempts, connection reuse, saturation; correlate trace IDs with redacted logs.
5. **Form a falsifiable hypothesis:** e.g., "DB connection acquisition rose from 5 to 120 ms," or "50 orders triggered 101 SQL calls."
6. **Change one controlled variable:** add an index, reduce query count, cap fan-out, enlarge a pool if downstream has capacity, fix timeouts, or move secondary steps to async.
7. **Re-run the same workload and verify correctness:** p95/p99, error rate, achieved throughput, CPU/memory, tenant isolation, response data, side effects.
8. **Document findings and a rollback plan:** changing pools/threads/caches can shift the bottleneck elsewhere; always re-measure under realistic traffic mix.

### 11.1. Analysis Table for Three Slow Requests

| Trace | Evidenced bottleneck | Priority action |
| --- | --- | --- |
| A | DB query 15 ms, but waiting for DB connection 180 ms. | Check pool saturation or long transactions; do not rush to add indexes. |
| B | DB 25 ms; Pricing 80 ms, Inventory 240 ms in parallel. | Inventory is on the critical path; review timeouts, downstream capacity, valid fallbacks. |
| C | GET list executes 1 + 100 queries, serialization 35 ms. | Eliminate N+1, batch/DTO projection, check pagination. |

**The "longest span" is not always the "best optimization target":** if it lies on a non-critical branch or affects only 1% of requests, its payoff differs from fixing a shared queue affecting 90% of requests. Prioritize by **frequency × user impact × safety × implementation cost**, not absolute duration alone.

## 12. Case Study: Locking Down a Budget for the Orders API

**Scenario.** The **GET /api/orders/{id}** API has targets of gateway p95 ≤ **300 ms** and p99 ≤ **700 ms** at forecast load. An illustrative trace shows:

| Step | Sample trace duration |
| --- | ---: |
| Gateway + authentication | 20 ms |
| DB fetch order | 85 ms |
| Pricing HTTP call | 95 ms |
| Inventory HTTP call | 150 ms |
| DTO + serialization + response | 40 ms |

Currently Pricing is called first and then Inventory. The dev team wants to use 2 threads to run them in parallel and bump the pool from 20 to 200; the product team wants to drop Inventory from the response so GET becomes faster. However, if stock is missing and the system shows a fake "in stock", users may place invalid orders.

**Tasks:**

1. Compute the trace's critical path when the two downstreams run **sequentially** and when they run **truly in parallel**, assuming individual branch timings stay constant.
2. State how much slack remains in the 300 ms budget under both options, and why this arithmetic **does not prove p95**.
3. If DB time is optimized from 85 down to 55 ms, what is the parallel path duration? What happens if Inventory occasionally takes 200 ms?
4. Choose which data to collect before increasing threads/pools and design retries/deadlines for Inventory.
5. Decide whether to late-load Inventory or return a fallback **without breaking business rules**, and list at least six tests to add.

### 12.1. Verifiable Solution Approach

- **Sequential:** 20 + 85 + 95 + 150 + 40 = **390 ms**, exceeding the budget by 90 ms.
- **Parallel:** 20 + 85 + max(95, 150) + 40 = **295 ms**, leaving **5 ms slack**. Although the sample trace passes, slack is razor-thin and tail dependencies can be slow simultaneously; **p95 cannot be inferred from this sum**.
- **DB reduced to 55 ms:** 20 + 55 + 150 + 40 = **265 ms**, leaving **35 ms slack**. If Inventory in another trace takes 200 ms, the total becomes **315 ms**, before accounting for queue/fan-out overhead.
- **Before enlarging the pool:** measure queue wait, thread utilization, DB connection acquisition, downstream capacity, in-flight requests, memory, and retry counts. Raising concurrency when Inventory is already saturated can worsen **p99 and error rates**.
- **Timeouts:** keep Inventory's limit inside the remaining deadline, reserve time for serialization/response, cap retries, and apply bulkheads. Return **503 / contractual degradation** if Inventory is mandatory and unverifiable; only late-load if the UI/REST schema distinguishes **"unknown"** from **"in stock"** and final order placement still verifies inventory accurately.
- **Tests:** sequential vs. parallel trace overlap; Inventory delay/timeout; DB pool wait; k6 steady/spike; cache hit/miss; client cancellation; fallback without fabricated data; tenant authorization; and 429/503 without retry storms.

**Extension exercise:** if p95 spikes sharply on Friday evenings while p50 stays flat, examine time-series queues, downstream saturation, GC, items per response, and N+1 queries before concluding CPU must be scaled up. Design an A/B experiment on staging with the same request mix to isolate the root cause.

## 13. Checklist for a REST Endpoint

- [ ] Define **SLI/SLO by method + route template + measurement point + window + load + payload**; include p95 and p99 where appropriate.
- [ ] Draw the **critical-path DAG** with sequential/parallel branches, identifying what lies outside request completion.
- [ ] Allocate budgets for gateway/auth, DB/pool, downstream calls, serialization, and **slack**; do not sum p95s as single-request timings.
- [ ] Compute **remaining deadline** and apply consistent connect/read/request/acquisition timeouts and retry budgets.
- [ ] Bound **in-flight concurrency**, connection pools, queue depths, and load shedding; never allow unbounded fan-out.
- [ ] Use histogram metrics and tracing, distinguishing **self-time, waiting/queue time, and overlapping child spans**.
- [ ] When collections are slow, check **N+1, filters/indexes, limits, cursor pagination, and response size**.
- [ ] Never optimize by dropping **authentication, authorization, tenant checks, input validation, or idempotency**.
- [ ] When using fallbacks/caches, verify **freshness, data permissions, schema, and business rules**; return proper 202/429/503 when needed.
- [ ] Run baseline, steady, spike/soak, and fault-injection tests; report achieved RPS, errors, p95/p99, and dropped iterations.
- [ ] Test timeouts/cancellations/retries over a real HTTP transport; do not infer fail-safe behavior from unit tests using instant mocks.
- [ ] After changing pools/DB/queries/async behavior, verify **data correctness, side effects, availability, and rollback plans**, not just latency.

**Conclusion:** a latency budget turns the wish for a "fast API" into a **measurable commitment with clear boundaries**. The critical path identifies **which chain of work governs response time**; timeouts/deadlines and concurrency bounds prevent one slow dependency from taking down the entire system. Optimization is only successful when **end-to-end latency distribution, reliability, and REST contract correctness** are all verified together through metrics, traces, and load testing.
