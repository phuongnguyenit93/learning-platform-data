# Measuring Key-Value Latency, Query Latency, Errors, and Pending Operations

## 1. Why Does an Application with Health Checks Still Need Latency, Error, and Queue Metrics?

A Spring Boot service reports `UP` on `/actuator/health`, the Couchbase SDK connects, and `findById` succeeds. Yet users report that the order history screen takes several seconds; during peak hours some requests time out even though application CPU is not very high. Looking only at health status is not enough to know **where the bottleneck sits**.

To properly operate the **SPRING_DATA_COUCHBASE** data access layer, distinguish four signals:

1. **Latency:** how long does a Key–Value (KV) operation, SQL++ query, or HTTP request take?
2. **Error rate:** how many operations fail, and for what reason?
3. **In-flight operations:** how many requests have started but not yet finished?
4. **Queued/pending operations:** how many requests are waiting for a pool/semaphore slot, waiting for SDK dispatch, or waiting for the Query/Index Service to process them?

This lesson belongs to the **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module: the Spring Data access layer with document mapping, Repositories, `CouchbaseTemplate`, and SQL++; with links to buckets/scopes/collections, indexes, TTL, CAS, transactions, reactive API choices, consistency, and performance.

**Expected outcomes:** You will learn how to design measurements that do not alter business semantics, instrument Java/Spring code with Micrometer, use counters–gauges–histograms appropriately, apply queueing and Little's Law within valid bounds, build dashboards/SLOs, analyze p95/p99, and run controlled benchmarks.

> Principle: A figure like “Couchbase latency = 100 ms” is only meaningful when you specify the **operation**, **time boundaries**, **measurement source**, **timestamp**, and **workload**.

## 2. Running Example: Orders API

The Spring Data Couchbase application uses:

~~~text
Bucket       : shop
Scope        : sales
Collection   : orders
Document ID  : order::o-1001
~~~

Illustrative body:

~~~json
{
  "customerId": "c-1001",
  "status": "PAID",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 365000
}
~~~

Read/write paths:

| Endpoint | Data-Layer Path | Key Characteristics |
| --- | --- | --- |
| `GET /orders/{id}` | Repository `findById` → KV get | Document ID known, usually no GSI needed |
| `POST /orders` | `save` / SDK KV mutation | Needs ACK, durability, and ambiguous-error handling |
| `GET /customers/{id}/orders` | Derived query/Template → SQL++ | Depends on Query Service and usually GSI |
| `GET /orders/search` | Search if used by app | Separate API/index and latency |
| `GET /orders/{id}` with cache | May cache-hit without calling Couchbase | Must measure hit/miss separately |
| Multi-document Order/Inventory transaction | Multiple KV/query/transaction steps | Not equal to a single operation's duration |

One metric for all these paths can mask that KV is very fast while SQL++ p99 is far too slow. At minimum, tag **service=kv/query** and **operation=get/insert/query** with low-cardinality values.

## 3. Measurement Map: From Browser to Data, Query, and Index Services

~~~mermaid
flowchart TD
    C["Client / browser"] --> H["HTTP Controller"]
    H --> G["App queue / concurrency gate"]
    G --> S["Service + Repository / Template"]
    S --> CACHE{"Cache hit?"}
    CACHE -->|Yes| RESP["Response from cache"]
    CACHE -->|No| SDK["Java SDK: dispatch, retry, transport"]
    SDK --> KV[("Data Service: KV")]
    SDK --> Q[("Query Service: SQL++")]
    Q --> IDX[("Index Service: GSI")]
    Q --> KV
    KV --> SDK
    IDX --> Q
    Q --> SDK
    SDK --> RESP
    RESP --> H
    H --> C
~~~

**Layers that can be measured separately:**

- HTTP end-to-end: from when the server receives the request until it returns the response per instrumentation.
- Service method: authorization, mapping, caching, SDK calls, result processing.
- SDK/client operation: duration observed by the SDK, possibly including queueing, retries/network depending on meter/version.
- KV server-side: time spent serving the KV operation per Couchbase metrics.
- SQL++: admission/queue, planning, index scan, fetch, sort/aggregate, response.
- Index Service: update/scan rate, backlog, CPU/memory, and related waits.
- Cache/transport: cache hit/miss, pool/network/TLS, and response times.

**Do not blindly add measurements together**: they may overlap. If an HTTP timer already wraps the SDK timer, adding the two double-counts part of the duration.

## 4. Latency Measurement Boundaries: Define Start and End Points

Consider a request reading Order history:

~~~text
t0  HTTP request arrives at server
t1  Service starts processing
t2  Starts waiting for application concurrency permit
t3  Permit acquired, calls Repository/SDK
t4  SDK sends operation onto the network
t5  Server receives/processes and returns data
t6  SDK receives/parses result at API level
t7  Application finishes mapping and response preparation
t8  HTTP response write completes per server metric
~~~

Several durations:

\[
L_{\text{http}} = t_8-t_0
\]

\[
W_{\text{app-queue}} = t_3-t_2
\]

\[
L_{\text{app-db-call}}=t_6-t_3
\]

\[
L_{\text{app-postprocess}}=t_7-t_6
\]

**Important:** Network send/receive and server execution timestamps are usually not fully observable with a `System.nanoTime()` wrapping a Repository. Landmarks `t4` and `t5` require corresponding SDK tracing/server metrics. A SQL++ operation may stream or defer parsing depending on API/version; verify whether the timer includes **materialization/mapping**.

### 4.1. Use a Monotonic Clock for Durations

In Java, `System.nanoTime()` measures elapsed time within one process; do not subtract `LocalDateTime.now()` because wall-clock time can jump.

~~~java
long startNs = System.nanoTime();
try {
    return repository.findById(documentId).orElseThrow();
} finally {
    long elapsedNs = System.nanoTime() - startNs;
    // Record elapsedNs into a Timer/histogram, do not log body.
}
~~~

To correlate events across pods, use UTC timestamps and trace IDs; compute local durations with a monotonic clock.

### 4.2. Do Not Mix Cold “First Calls” with Warmed Results

The first request may include bootstrap, TLS, JVM JIT, connection warm-up, or prepared query plans. Record and analyze **cold-start latency** separately from **steady-state latency**, rather than mixing all samples and misdiagnosing the cause.

## 5. KV Latency Differs from SQL++ Latency

| Property | KV Get by ID | SQL++ Query by Field |
| --- | --- | --- |
| Primary input | Document key | Query text + parameters |
| Services involved | Data/KV | Query; usually GSI Index and sometimes Data fetch |
| Result size | One document | Zero to many rows |
| Sources of variance | Key partition, network, payload, contention | Plan/index, selectivity, scan/fetch, sort, consistency, row count |
| SLO risks | KV timeouts or retries | Queues, slow scans, Index lag, large results |
| Verification | SDK KV operation metrics | SDK Query + Query/Index metrics + `EXPLAIN` |

A SQL++ `SELECT RAW 1` query can be fast even when queries by `customerId` are slow. It tests the basic Query Engine, **not** the business Index Service path.

### 5.1. Keyspace and Query Plan Are Part of the Benchmark

When measuring SQL++, record bucket/scope/collection, index, query shape, and `EXPLAIN`. If the plan falls back to a primary index or large scan, p99 changes may come from the query plan rather than just waiting clients.

### 5.2. Result Size Changes Latency

A query returning 10 rows and a query returning 100,000 rows must not be lumped into one histogram and blamed on “an erratic Query Service”. Use pagination, projections, query-shape tags, and workload separation.

## 6. Error Rates: Not Just Timeouts

Useful outcome groups:

| Group | Example | Meaning |
| --- | --- | --- |
| **Success** | KV get returns document, SQL++ completes | Operation executed successfully |
| **Not found / empty** | Key absent in KV; SQL++ 0 rows | May be a valid business outcome |
| **Validation/query error** | Bad query syntax/parameters | Code/schema bug, not necessarily an outage |
| **Authentication/authorization** | Wrong credentials or missing RBAC | Requires config/permission fix |
| **Timeout** | KV/SQL++ did not finish within deadline | Inspect service, queues, retries, capacity |
| **Ambiguous mutation** | Write timed out, unclear if applied | Protect idempotency, verify at source |
| **CAS conflict** | Two concurrent updates collided | Expected conflict or error per domain |
| **Durability failure** | Did not reach durable acknowledgment | Do not lump into latency/Index |
| **Service/network failure** | Endpoint unavailable/TLS | Analyze network path and retries |
| **Cancellation** | Client canceled request/stream | Do not automatically treat as success or server error |

### 6.1. Error Rates Need a Clear Denominator

If `N_total` completed operations (as defined) occur in a window and `N_failed` fail:

\[
\text{errorRate}=\frac{N_{\mathrm{failed}}}{N_{\mathrm{total}}}
\]

You must agree on how to count `not_found`, CAS conflicts, cancellations, and ambiguous writes. With `findById`, a missing key may legitimately become HTTP 404; for an API expecting a key that must exist, it may be a business error. Do not classify every 404 as a “Couchbase outage”.

### 6.2. Break Down by Operation and Outcome

A KV get path might achieve 99.99% success while a SQL++ query sits at 93%. One global average error rate hides hotspots. Dashboards should slice by **route template, operation, service, and outcome** with controlled cardinality.

## 7. Timer, Counter, Gauge, and Histogram: Pick the Right Tool

| Micrometer Meter | Represents | Do Not Use To |
| --- | --- | --- |
| **Timer** | Count and duration distribution | Count currently waiting tasks |
| **Counter** | Monotonically increasing event count | Represent instant queue depth |
| **Gauge** | Snapshot of a value that can rise/fall | Replace latency histograms |
| **Distribution summary** | Distribution of non-duration values, e.g., bytes | Measure in-flight requests directly |
| **Long task timer** | Duration/count of still-running long tasks per API | Automatically replace all SDK metrics |
| **Server/SDK metrics** | Service path, retries, queues, backlog per version | Claim metrics that are not exposed |

### 7.1. A Counter Is Cumulative, Not a Rate

Counter `app.couchbase.operations.total` increases continuously. To compute operations/sec on a dashboard, take its **rate** over a time window. Counters reset on pod restarts, so never subtract raw totals across resets without rate/reset handling.

### 7.2. Histograms Differ from Pre-Computed Percentiles

Histogram buckets can be aggregated across instances within design limits. Pre-computed percentiles from a single JVM/series **cannot be averaged** to obtain system-wide p95/p99. In Prometheus, you typically need histogram buckets with `histogram_quantile` rather than averaging per-pod p95s.

### 7.3. An In-Flight Gauge Is a Snapshot

A gauge `inflight=42` says that at scrape time 42 operations were inside that instrumented scope. It does not tell you how many operations are *waiting for a permit*, *waiting for SDK dispatch*, or *running on the server* unless explicitly defined that way.

## 8. What Micrometer/Actuator Can Provide

A Spring Boot app typically uses Actuator and Micrometer:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-registry-prometheus'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Example configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: orders-api
~~~

Valid dependency names and properties depend on your Spring Boot/Micrometer version; add the registry matching your observability stack. **Never expose `/actuator/prometheus` to the public Internet**; restrict access to the monitoring network and RBAC/security policies.

### 8.1. Are Full Couchbase Metrics Available Automatically?

Do not assume so. Spring Boot, the Couchbase Java SDK, and Micrometer have integration points/auto-configuration that depend on versions. Before building dashboards:

1. Check which meters/traces are actually emitted by the SDK.
2. Verify meter names, tags, units, and versions.
3. Check how to wire SDK request metrics/tracing using the current API if needed.
4. Add **application-level metrics** for business operations without colliding with SDK metric names/concepts.
5. Measure histogram/tracing/sampling overhead.

Never invent SDK/Server metric names and build alerts on them.

## 9. Metric Naming Structure and Safe Labels

Examples of **application-owned metrics**, not SDK defaults:

~~~text
app.couchbase.operation.duration
app.couchbase.operation.result
app.couchbase.operations.inflight
app.couchbase.admission.waiting
app.couchbase.admission.rejected
~~~

Suggested bounded-cardinality labels:

~~~text
service   = kv | query
operation = get | insert | replace | query
outcome   = success | error | cancelled
query     = orders_by_customer | order_summary
~~~

**Never put the following into metric labels:**

- `documentId`, `customerId`, specific UUIDs/order keys.
- Raw SQL++ statements or query parameters.
- Real URLs containing emails/user IDs.
- Full high-cardinality error messages.
- Continuously churned ephemeral hosts unless needed and controlled.

The `query` label should be a **fixed template name**, not the query string. Since series count multiplies across label combinations, unbounded cardinality can overload Prometheus/storage.

## 10. Example Instrumenting Sync Repository and SDK with Micrometer

Create a reusable wrapper for KV and Query. The following uses common Micrometer APIs; verify imports and registry setup for your framework version.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public final class CouchbaseOperationMetrics {
    private final MeterRegistry registry;
    private final AtomicInteger inFlight = new AtomicInteger();

    public CouchbaseOperationMetrics(MeterRegistry registry) {
        this.registry = registry;

        Gauge.builder(
                "app.couchbase.operations.inflight",
                inFlight,
                AtomicInteger::get)
            .description("Operations currently inside this wrapper")
            .register(registry);
    }

    public <T> T record(
            String service,
            String operation,
            Supplier<T> work) {

        // service/operation are chosen by code from a fixed label set.
        String outcome = "success";
        Timer.Sample sample = Timer.start(registry);
        inFlight.incrementAndGet();

        try {
            return work.get();
        } catch (RuntimeException failure) {
            outcome = "error";
            throw failure;
        } finally {
            inFlight.decrementAndGet();

            Timer duration = Timer.builder(
                    "app.couchbase.operation.duration")
                .description("Application wrapper DB operation latency")
                .tags("service", service,
                      "operation", operation,
                      "outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);

            sample.stop(duration);

            Counter.builder("app.couchbase.operation.result")
                .tags("service", service,
                      "operation", operation,
                      "outcome", outcome)
                .register(registry)
                .increment();
        }
    }
}
~~~

**Technical notes:**

- `finally` records duration and decrements in-flight even when the operation throws, preventing gauge leaks.
- Meters use fixed tags only; never pass IDs or user input into `service`/`operation`.
- The wrapper **measures how long the synchronous caller waits on `work.get()`**; it does not replace server-side latency.
- This gauge counts **operations currently inside the wrapper**, which may include client-side waiting, not “SDK request queue depth”.
- Histograms incur bucket memory overhead; configure histogram/SLO buckets according to series count and monitoring backend.
- The example only catches `RuntimeException`; production needs a consistent policy for `Error`/fatal exceptions and event loops. Never treat `Error` as a business error.
- Having both Timer and Counter tagged with `outcome` duplicates count tracking; keep both if dashboards/alerts require them, or omit the separate Counter since `Timer` already tracks count.

### 10.1. Using the Wrapper for Repository KV

~~~java
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {
    private final OrderRepository repository;
    private final CouchbaseOperationMetrics metrics;

    public OrderReadService(
            OrderRepository repository,
            CouchbaseOperationMetrics metrics) {
        this.repository = repository;
        this.metrics = metrics;
    }

    public OrderDocument detail(String documentId) {
        return metrics.record("kv", "get", () ->
                repository.findById(documentId)
                        .orElseThrow(NoSuchElementException::new));
    }
}
~~~

`NoSuchElementException` in this wrapper is counted as `error` in the example. If the business API treats 404 as a valid outcome, expand the classification rather than lumping 404s together with connection failures.

### 10.2. Using the Wrapper for SQL++ Queries

~~~java
public List<OrderDocument> customerHistory(String customerId) {
    return metrics.record("query", "orders_by_customer", () ->
            repository.findByCustomerId(customerId));
}
~~~

If the Repository method returns a materialized `List`, this wrapper covers execution within the method call. If the API uses streaming/reactive calls, attach the timer to terminal signals rather than Publisher creation.

## 11. Avoid Arbitrary Error Labeling on Timeouts and CAS Conflicts

In the sample code, every `RuntimeException` gets `outcome=error`. That is a **starting point**, insufficient for root-cause analysis.

A practical classification policy might look like:

~~~text
outcome:
  success
  not_found
  conflict
  timeout
  permission
  unavailable
  cancelled
  other_error
~~~

How to classify:

1. Inspect the **actual** exception type/cause from the SDK/Spring Data and HTTP mapping.
2. Never turn raw exception messages into tags.
3. Write a mapper to a **finite enum/label set** and unit-test it.
4. Separate ambiguous write timeouts from read timeouts.
5. Keep exception contexts/redacted traces separately for investigation; never put them in metric labels.
6. Keep semantics consistent: the service contract decides whether 404 counts as an error in API SLOs.

### 11.1. A Timeout Does Not Mean Data Was Lost

A KV write may have been processed by the server even though the client missed the ACK. Do not automatically retry with a new ID just because the `timeout` counter rises. You need idempotency keys, CAS/conditional writes, and mutation verification when outcomes are unclear.

## 12. In-Flight and Pending: Two Different Quantities

One of the most common dashboard mistakes is labeling every unfinished operation `pending_requests`.

**Define states clearly:**

| State | Included in App-Wrapper In-Flight? | Is It a Waiting Queue? |
| --- | --- | --- |
| HTTP request arrived, not yet at DB call | No, if wrapper wraps only DB call | May be in an app admission queue |
| Thread waiting on semaphore permit | Possibly, depending on wrapper placement | **Yes**, if gauge instruments that gate |
| DB call accepted into SDK, unfinished | Yes | Not necessarily queued |
| SDK sent request and waiting on server | Yes | Not a client admission queue |
| SQL++ query waiting on index per `REQUEST_PLUS` | Included in E2E duration | Server/index wait, not app queue |
| Response back, app serializing | No, if wrapper stops at DB result | Not a DB queue |

Name metrics accordingly:

- `app.couchbase.operations.inflight`: operations currently inside the wrapper.
- `app.couchbase.admission.waiting`: threads/tasks waiting for a permit in an **application-managed gate**.
- `sdk.*.pending`: use only if your SDK version actually exposes a well-defined metric.
- `query.server.queue`: Query Service-side metric if provided.
- `index.mutation.backlog`: unprocessed GSI updates, **not** queued queries.

Never convert one metric into another merely because they both sound like “waiting”.

## 13. Measuring Your Application Queue with a Bounded Semaphore

Simple synchronous admission gate example to bound concurrency. This is an **application-built mechanism**, not a built-in SDK queue.

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class BoundedDbAdmission {
    private final Semaphore slots = new Semaphore(32);
    private final AtomicInteger waiting = new AtomicInteger();
    private final MeterRegistry registry;

    public BoundedDbAdmission(MeterRegistry registry) {
        this.registry = registry;

        Gauge.builder("app.couchbase.admission.waiting",
                waiting, AtomicInteger::get)
            .description("Callers awaiting an application permit")
            .register(registry);
    }

    public <T> T execute(Supplier<T> work)
            throws InterruptedException {

        boolean acquired = slots.tryAcquire();
        if (!acquired) {
            waiting.incrementAndGet();
            Timer.Sample sample = Timer.start(registry);
            try {
                acquired = slots.tryAcquire(
                        150, TimeUnit.MILLISECONDS);
            } finally {
                sample.stop(Timer.builder(
                        "app.couchbase.admission.wait.duration")
                    .register(registry));
                waiting.decrementAndGet();
            }
        }

        if (!acquired) {
            throw new IllegalStateException(
                    "DB admission budget exceeded");
        }

        try {
            return work.get();
        } finally {
            slots.release();
        }
    }
}
~~~

**Limitations you must understand:**

- `waiting` only counts callers **after failing to get a permit immediately**, not all active operations.
- `32` permits and `150ms` are illustrative only; size them from workload measurements and SLOs.
- This sample is synchronous code; never use a blocking semaphore like this on a WebFlux event loop.
- `tryAcquire` can be interrupted; `finally` still decrements the gauge and records the wait sample.
- Do not “hide” an admission timeout as a query returning an empty list. Map it to an appropriate overload/degraded error.
- Any new gate must be applied consistently across the code paths you want bounded; if direct calls bypass it, the gauge undercounts total DB load.

### 13.1. Separate Accepted, Rejected, and Waiting

For a complete dashboard, add `accepted`/`rejected` counters and an in-flight gauge after permit acquisition. When all permits are busy, **waiting can be 0** if the design uses non-blocking `tryAcquire` and rejects immediately; that does not mean the system is unsaturated.

## 14. Little's Law: Relating Throughput, Duration, and Average Concurrency

In a relatively stable system, over the same observation boundary:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items **inside the system**.
- \(\lambda\): average completed throughput (operations/second).
- \(W\): average time one work item spends inside the system (seconds).

**Theoretical example**, not a measured Couchbase result:

- Suppose steady throughput is 200 operations/s.
- Average duration inside the measured boundary is 0.05 s.
- Under stable conditions and matching definitions, average in-system operations is approximately \(200 \times 0.05=10\).

### 14.1. Mistakes When Applying the Formula

- Do not plug `p99 latency` in place of mean \(W\).
- Do not mix whole-HTTP throughput with KV-only duration to infer SDK queue depth.
- Do not apply it directly during traffic spikes, mass timeouts, or unstable transients without noting the violation of steady-state assumptions.
- Do not infer pending counts from in-flight counts without data on queue/service stages.
- Do not treat \(L\) as the entire Index mutation backlog; that backlog is a different unit of work.

Little's Law is useful for **sanity-checking metrics**, but does not replace queue gauges/tracing and does not pinpoint bottlenecks by itself.

## 15. SQL++ Latency: Costs of Plan, Scan, Consistency, and Results

A history query:

~~~sql
SELECT META(o).id AS documentId,
       o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Illustrative index:

~~~sql
CREATE INDEX ix_orders_customer_date
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

Collect:

1. Actual **generated SQL++** from Repository/`CouchbaseTemplate`, which may include a type discriminator.
2. `EXPLAIN`/query plan showing index, covering vs. non-covering, scan/fetch/sort.
3. Row count and payload size.
4. Query consistency mode: `NOT_BOUNDED`, `REQUEST_PLUS`, or mutation-based if used.
5. Query latency at SDK, Query Service, and HTTP E2E if available.
6. Query error/timeout/cancellation/retry rates.
7. Index Service update backlog and scan pressure at the same timestamp.

### 15.1. Slow `REQUEST_PLUS` Queries Do Not Necessarily Mean Query Engine DOWN

`REQUEST_PLUS` may require the GSI to catch up with mutations before scanning. As Index backlog grows, query latency rises even while the Data Service serves KV fine. `NOT_BOUNDED` may be faster while allowing stale indexes; do not switch modes just to “save p99” if the business requires read-after-write.

### 15.2. Do Not Use a Query Engine Ping as an Index Benchmark

`SELECT RAW 1` exercises a trivial SQL++ statement and skips Orders' named GSI. Real benchmarks must use representative query shapes and record plan/index explicitly.

### 15.3. Index Lag and Query Queue Are Not the Same Metric

GSI mutation backlog is unapplied index updates; Query Service queued requests are queries waiting to execute; SDK pending is client-side operations waiting per SDK definition. These three quantities need three distinct metric sources/labels.

## 16. Build a Four-Layer Dashboard Before Analyzing

A minimal dashboard can be organized as:

| Layer | Charts / Questions |
| --- | --- |
| **User/HTTP** | Request rate, 5xx, p95/p99 by route; reflects user impact |
| **Application** | Cache hit/miss, DB wrapper latency, admission waiting, in-flight, rejected |
| **SDK** | KV/query operation latency, retries, timeouts, endpoints if exposed by SDK metrics |
| **Couchbase Server** | KV latency/throughput, Query latency/errors, Index update backlog/scan, CPU/memory/I/O |

Never build a dashboard showing only `/health UP` and a CPU chart. **Latency, errors, traffic, and saturation** are complementary dimensions, and an incident may show up only in p99 or queues.

### 16.1. A Dashboard May Show Two Diverging Latency Curves

For instance, SDK client-measured time exceeds server query execution time due to network, result waiting, retries, or parsing. Analyze that gap with tracing and endpoint metrics—**do not** blindly blame “the network” for all of it.

### 16.2. Dashboards Must State Units

Micrometer Timers export durations in units dictated by the exporter backend; one system may export seconds to Prometheus while displaying milliseconds in application tables. Mixing up units can turn a 0.25 s p99 into 0.25 ms or 250 s.

## 17. Prometheus: Example Queries for Histograms, Error Rate, and In-Flight

Suppose the **application-registered metrics** from section 10 are exported via the Micrometer Prometheus registry. Actual names and suffixes can vary by version/naming conventions; inspect `/actuator/prometheus` in an authorized environment before copying queries.

**Conditional** example if the exporter emits:

~~~text
app_couchbase_operation_duration_seconds_bucket
app_couchbase_operation_duration_seconds_count
app_couchbase_operation_result_total
app_couchbase_operations_inflight
app_couchbase_admission_waiting
~~~

### 17.1. Counting Throughput from Timer Count

~~~promql
sum by (service, operation) (
  rate(app_couchbase_operation_duration_seconds_count[5m])
)
~~~

The result is in **operations/second** across recorded samples. At low request volume, rates and percentiles fluctuate widely.

### 17.2. p95 from Histogram Buckets

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, operation) (
    rate(app_couchbase_operation_duration_seconds_bucket[5m])
  )
)
~~~

When the histogram carries an `outcome` label, this query aggregates across all outcomes. If your SLO targets only successful requests, filter intentionally **while also** monitoring error rate separately so timeouts do not make latency look artificially good.

### 17.3. p99 for One Query Template

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(app_couchbase_operation_duration_seconds_bucket{
      service="query",
      operation="orders_by_customer"
    }[5m])
  )
)
~~~

This is an **estimated p99 across buckets** within the wrapper's instrumentation scope, not server-side Query Service p99.

### 17.4. Error Rate by Outcome

~~~promql
sum(rate(app_couchbase_operation_result_total{
  outcome="error"
}[5m]))
/
clamp_min(
  sum(rate(app_couchbase_operation_result_total[5m])),
  0.000001
)
~~~

This tracks **the sample code's `outcome=error` label**, without yet separating not-found, conflict, timeout, and cancellation. When business SLOs require finer breakdown, update classification before configuring alerts.

### 17.5. Current Gauges

~~~promql
sum(app_couchbase_operations_inflight)
sum(app_couchbase_admission_waiting)
~~~

Gauges are point-in-time snapshots at scrape time. **Do not call those two queries “SDK queue size”** because they measure the application's `AtomicInteger` variables. Use `max_over_time` when checking for short spikes:

~~~promql
max_over_time(app_couchbase_admission_waiting[5m])
~~~

If the scraper polls too infrequently, very brief spikes may be missed. That is an observation limitation, not proof that zero waiting occurred.

## 18. Percentiles and Load Statistics: Responsible Interpretation

Suppose an experiment records 10,000 requests with an adequately fine-grained histogram. p95 represents the threshold below which roughly 95% of **observed samples** fall; p99 similarly corresponds to about 99%.

**Cautions:**

- p99 is **not** max latency.
- p99 over 10 requests is highly unstable; ensure sufficient sample counts in the window.
- p99 is a property of a distribution at a given time/workload, not a permanent fixed property of Couchbase.
- Overly coarse histogram buckets degrade p99 estimation accuracy.
- Dropping timeouts/errors from latency samples can mask incidents.
- Averaging per-pod p99 values does not produce fleet-wide p99.
- A client-side error firing after a deadline may be absent from server-side latency histograms.
- Compare p99 across **the exact same workload/query shape** when evaluating before vs. after optimization.

### 18.1. Do Not Fabricate Couchbase Benchmark Numbers

Design docs and dashboards may use illustrative thresholds for explanation; **never publish sample numbers as real measurements**. Latency conclusions must come from experiments with actual topology, resources, payloads, consistency modes, and query plans.

### 18.2. Always Pair Distributions with Error Rates

Dashboards should display p50, p95, p99, sample count, error rate, and queue depth together. If timeouts climb while successful-request latency histograms stay flat, the system still has an incident. Never “filter out failed requests” and declare SLOs green.

## 19. SDK Request Metrics and Tracing: Distinguish from App Wrappers

The Couchbase Java SDK supports request metrics/tracing collection and configuration via `ClusterEnvironment`/SDK APIs depending on version. Spring Boot/Micrometer may auto-configure partial instrumentation when dependencies and versions align.

**Before enabling more:**

1. Check the exact names and meanings of metrics the SDK actually emits.
2. Check whether SDK timing starts at operation scheduling, network dispatch, or ends at result completion.
3. Determine whether retries, dispatch, and server execution have separate spans/metrics.
4. Verify context propagation from HTTP → Spring Data → SDK.
5. Choose sampling to reduce tracing overhead and high cardinality.
6. Do not assume SDK metrics automatically measure your custom **application admission queue**.
7. Ensure you do not double-count when one request crosses multiple wrappers, retries, or nested calls.

### 19.1. Layering a Meaningful Trace

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP span
    participant SVC as Service span
    participant GATE as App concurrency gate
    participant SDK as SDK operation
    participant CB as Couchbase Server

    HTTP->>SVC: GET customer history
    SVC->>GATE: wait for permit
    GATE-->>SVC: permit granted
    SVC->>SDK: SQL++ query
    SDK->>CB: request / possible retries
    CB-->>SDK: response
    SDK-->>SVC: rows or error
    SVC-->>HTTP: response
~~~

Attach query template name/operation, not raw `customerId`/document bodies, to spans. Do not claim all spans above appear automatically: **verify instrumentation on your running version**.

### 19.2. SDK Metrics and Server Metrics Can Differ

The client sees total duration from the SDK's viewpoint, whereas Query Service has server-side execution metrics and Index Service measures GSI scans/updates. If client latency is high while server execution is short, analyze queues/network/retries/response size. Never subtract two numbers with different clocks/boundaries and call the difference exact network time.

## 20. Reactive: Measure from Subscribe to Terminal Signal

With Spring WebFlux or the reactive SDK, **Publisher creation time differs from execution time**. Measuring a method returning a `Mono` without subscribing can record near-zero latency before any request ever reaches Couchbase.

Illustrative wrapper for `ReactiveCollection.get`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.java.kv.GetResult;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;

public class ReactiveOrderKvMetrics {
    private final ReactiveCollection orders;
    private final MeterRegistry registry;
    private final AtomicInteger inFlight = new AtomicInteger();

    public ReactiveOrderKvMetrics(
            ReactiveCollection orders,
            MeterRegistry registry) {
        this.orders = orders;
        this.registry = registry;
    }

    public Mono<GetResult> get(String documentId) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            AtomicReference<String> outcome =
                    new AtomicReference<>("success");

            inFlight.incrementAndGet();

            return orders.get(documentId)
                    .doOnError(error ->
                            outcome.set("error"))
                    .doOnCancel(() ->
                            outcome.set("cancelled"))
                    .doFinally(signal -> {
                        inFlight.decrementAndGet();

                        sample.stop(Timer.builder(
                                "app.couchbase.reactive.get.duration")
                                .tags("service", "kv",
                                      "operation", "get",
                                      "outcome", outcome.get())
                                .register(registry));
                    });
        });
    }
}
~~~

**How to read this example:**

- `Mono.defer` initializes sample/inFlight **per subscription**, not when the service method is called.
- `doFinally` runs on complete, error, or cancel and decrements the gauge to avoid leaks.
- `doOnError` marks `error` before terminal cleanup; `doOnCancel` marks `cancelled`.
- No Gauge is registered for `inFlight` in the snippet yet; register one as in section 10 if needed.
- `ReactiveCollection` can be obtained from a reactive SDK collection per version API; configure beans/contexts properly.
- Reactor `timeout` and `retry` operators change instrumentation placement/semantics; place the wrapper **at the exact boundary** you want to measure.
- If a cache serves the result before calling the SDK, this metric does not increment — which is expected behavior when measuring the SDK path.

### 20.1. Never Block the Event Loop to Measure Latency

Wrong:

~~~java
// Do not use on a WebFlux request event loop.
GetResult result = reactiveOrders.get(id).block();
~~~

Use non-blocking Publishers, `StepVerifier` in tests, and proper timeouts/backpressure. Manually calling `subscribe()` inside a service “to start timing” breaks ordering, drops propagation, and hides errors.

### 20.2. Flux Streaming Needs Completion Definitions

When a SQL++/reactive API returns `Flux<Row>`, you can measure:

- **Time to first row**: from subscribe to first `onNext`.
- **Total stream duration**: until `onComplete` or `onError`.
- **Rows consumed**: may be fewer than server rows if the client cancels.
- **Cancellation rate**: streams canceled mid-flight.

These metrics differ. A `Flux` can have a fast time-to-first-row yet long total duration due to a slow consumer.

## 21. Queues Across Layers: Finding Where Saturation Starts

Consider a moment when traffic jumps from 100 to 1,000 requests/s (a **hypothetical scenario**, not a Couchbase benchmark).

~~~text
HTTP inbound
  |
  +-- Web server connection/request queue
  |
  +-- Application concurrency gate
  |      waiting / accepted / rejected
  |
  +-- Java SDK operations
  |      request state, possible retries, network
  |
  +-- Query Service admission and execution
  |      running requests / queued requests
  |
  +-- Index Service updates and scans
         mutation backlog / scan load
~~~

Metrics to distinguish:

| Rising Signal | Possible Explanation | Next Check |
| --- | --- | --- |
| App `admission.waiting` | Cannot acquire permits fast enough | Inbound rate, permit capacity, DB response time |
| App `operations.inflight` | Many DB calls still running | p95/p99 and concurrency limits |
| SDK pending (if exposed) | Client-side operations unfinished/queued per definition | SDK queues/timeouts/retries/network |
| Server Query queued | Query Service cannot keep up with requests | Query concurrency/capacity/plans |
| GSI mutation backlog | Index updates lag behind writes | Index resources, mutation rate |
| HTTP 5xx + no pending rise | Possibly fail-fast, RBAC, or mapping error | Error categories and traces |
| Query latency up while KV healthy | Bottleneck on Query/Index path | `EXPLAIN`, Query/Index metrics |

**Do not equate** mutation backlog with Query request queue; they are different work types. Nor should you infer “queue=0” means no saturation if the system has switched to immediate rejection.

## 22. Designing Alerts Around SLOs, Not Arbitrary Thresholds

An SLO must define **users, endpoints, time windows, and calculation**. *Sample* contract:

~~~text
GET /orders/{id}
  - KV read path
  - Latency objective: p95 under team-agreed threshold
  - Availability objective: success rate per HTTP/API policy
  - Time window: rolling 5m and 1h to avoid noisy alerts

GET /customers/{id}/orders
  - SQL++ + GSI, bounded by LIMIT/page
  - Separate Query latency and timeout SLO
  - Specify consistency mode if read-after-write is mandatory
~~~

Do not apply a single p99 target to every operation when query shapes and result sizes differ.

### 22.1. Alert Conditions Should Combine Multiple Signals

For example:

- HTTP 5xx or DB timeouts rise **and** KV/query p99 rises.
- App admission waiting stays elevated **and** throughput stops growing.
- Query queued requests stay high **and** Index/Query CPU or backlog increases.
- Index mutation backlog grows across multiple windows **and** `REQUEST_PLUS` latency climbs.
- Admission rejection rate increases because the concurrency limit is reached.

These combinations suggest root causes, though they do not replace direct verification.

### 22.2. Avoid Alerting on a Single Outlier Sample

At low traffic, one-minute percentiles fluctuate heavily. Require minimum sample counts, appropriate windows, multi-window violations, or error-budget burn-rate policies matching severity. Alerts must link to a runbook and clear impact—not just “p99 > 100ms”.

### 22.3. Protect Private Data in Alerts

Do not include full SQL++ queries with parameters, document keys, or token-bearing error messages in alert notifications. Use query template names, services, operations, and access-controlled traces/stack traces.

## 23. Controlled Benchmarking Scenario

Never run ad-hoc benchmarks in production. On a lab/test cluster matching target version and topology closely:

1. Verify bucket/scope/collection and online secondary indexes.
2. Record versions: Spring Boot, Spring Data Couchbase, Java SDK, Couchbase Server, Micrometer.
3. Prepare representative document counts, sizes, and realistic `customerId` distributions.
4. Fix query templates and index plans.
5. Warm up separately; decide explicitly whether cold-start is measured.
6. Ramp concurrency/rate in **bounded** steps, with no infinite retries.
7. Separate KV reads, KV writes, SQL++ reads, and mixed workloads.
8. Measure p50/p95/p99, error rate, in-flight, queue wait, rejections, and SDK/Server metrics.
9. Test `NOT_BOUNDED` and `REQUEST_PLUS` in targeted scenarios without accidentally trading away freshness.
10. Ramp load down and observe backlog drain and latency recovery.
11. Repeat enough runs to avoid drawing conclusions from a noisy burst.

### 23.1. Sample Test Matrix

| Phase | Workload | What to Verify |
| --- | --- | --- |
| KV baseline | KV get by ID at low load | Latency floor, warmed SDK startup |
| KV mixed | Get + upsert/replace | Write latency, CAS conflicts, durability cost |
| Query baseline | SQL++ by `customerId`, right GSI | Query plan, result size, p95/p99 |
| Index pressure | Controlled mutation-rate increase | Index backlog, consistency wait |
| Burst | Short request-rate spike | Queue wait, in-flight, rejections |
| Recovery | Return rate to baseline | Queue/backlog drain and p99 recovery |
| Failure test | Only in authorized lab clusters | Timeout/retry/circuit breaker and health behavior |

### 23.2. Failed Samples Are Also Results

If queries time out or get rejected under high load, do not drop them from reports and claim high throughput/low latency. Report total attempts, completions, failures, cancellations, pending-at-end, and shutdown conditions.

### 23.3. Coordinated Omission

A load generator that **only sends the next request after the previous response finishes** slows down its sending rate precisely when the server slows down, preventing histograms from capturing user experience under an intended arrival rate. For serious performance studies, distinguish **open-loop vs. closed-loop** generators, intended arrival schedules, coordinated omission, and sampling bias. Never turn a smoke test into a capacity claim.

## 24. Testing Wrapper Metrics Without a Real Cluster

Use `SimpleMeterRegistry` to verify application counters/gauges. This is an **instrumentation unit test**, not proof of real-world Couchbase latency.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CouchbaseOperationMetricsTest {

    @Test
    void recordsSuccessAndReturnsInflightToZero() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new CouchbaseOperationMetrics(registry);

            String answer = metrics.record(
                    "kv", "get", () -> "OK");

            assertEquals("OK", answer);
            assertEquals(1.0,
                    registry.find("app.couchbase.operation.result")
                            .tags("service", "kv",
                                  "operation", "get",
                                  "outcome", "success")
                            .counter().count());

            assertEquals(0.0,
                    registry.find("app.couchbase.operations.inflight")
                            .gauge().value());
        }
    }

    @Test
    void recordsExceptionAndReturnsInflightToZero() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new CouchbaseOperationMetrics(registry);

            assertThrows(IllegalStateException.class, () ->
                    metrics.record("query", "orders_by_customer",
                            () -> {
                                throw new IllegalStateException("test");
                            }));

            assertEquals(1.0,
                    registry.find("app.couchbase.operation.result")
                            .tags("service", "query",
                                  "operation", "orders_by_customer",
                                  "outcome", "error")
                            .counter().count());
            assertEquals(0.0,
                    registry.find("app.couchbase.operations.inflight")
                            .gauge().value());
        }
    }
}
~~~

In real tests, add assertions for Timer count and avoid creating metric tags from user data. Ensure registry lifecycle matches Spring configuration; if a meter is missing, check whether the code path was actually invoked.

## 25. Integration Test: Comparing KV and Query Latency on Dedicated Fixtures

Unit tests in section 24 do not run Couchbase. For real diagnostics/measurements, use a **test cluster** and explicit SDK operations:

~~~java
import java.time.Duration;
import java.util.UUID;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

public final class ControlledCouchbaseSample {
    private final Cluster cluster;

    public ControlledCouchbaseSample(Cluster cluster) {
        this.cluster = cluster;
    }

    public void runOnce() {
        Collection orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");

        String id = "order::metric-it-" + UUID.randomUUID();
        String customerId = "customer-it-" + UUID.randomUUID();
        boolean inserted = false;

        try {
            orders.insert(id, JsonObject.create()
                    .put("customerId", customerId)
                    .put("status", "CREATED"));
            inserted = true;

            long kvStart = System.nanoTime();
            orders.get(id);
            long kvElapsedNs = System.nanoTime() - kvStart;

            String sql = """
                SELECT RAW META(o).id
                FROM `shop`.`sales`.`orders` AS o
                WHERE o.customerId = $customerId
                """;

            long queryStart = System.nanoTime();
            var rows = cluster.query(
                    sql,
                    QueryOptions.queryOptions()
                            .parameters(JsonObject.create()
                                    .put("customerId", customerId))
                            .scanConsistency(
                                    QueryScanConsistency.REQUEST_PLUS)
                            .timeout(Duration.ofSeconds(5)))
                    .rowsAsString();
            long queryElapsedNs =
                    System.nanoTime() - queryStart;

            // Emit via metrics/fixture reporter; do not treat
            // a single sample as a meaningful benchmark.
        } finally {
            if (inserted) {
                orders.remove(id);
            }
        }
    }
}
~~~

**Notes on the snippet:**

- Run only in a lab environment with the bucket/scope/collection and online GSI.
- SQL++ uses `REQUEST_PLUS` to verify the query path sees the ACKed insert; it may spend extra time waiting on the index.
- Query timing includes `rowsAsString()`, so it is not strictly identical to an SDK query call without result materialization.
- Feed `kvElapsedNs`/`queryElapsedNs` into a reporter/Timer in real fixtures; the snippet illustrates boundaries rather than outputting benchmark claims itself.
- If the insert was processed by the server yet the ACK was lost, `inserted` may remain `false`; a complete suite cleans up ambiguous writes by ID/prefix.
- Cleanup in `finally` can also fail; the test runner should surface that error rather than ignoring it. Never run on production or generate unbounded fixtures.

### 25.1. Do Not Assert That `NOT_BOUNDED` Must Return Stale Data

`NOT_BOUNDED` merely avoids forcing GSI to wait for recent mutations; it does not guarantee queries are stale. Read-after-write correctness tests should use `REQUEST_PLUS` or `MutationState/consistentWith` with valid query/index conditions.

## 26. Testing Reactive In-Flight, Errors, and Cancellation

For the `Mono.defer(...)` wrapper in section 20, test these cases with `StepVerifier` and fake publishers:

| Scenario | What to Assert |
| --- | --- |
| `Mono` created but not subscribed | In-flight does not increase |
| Subscribe and succeed | Timer has sample, in-flight returns to 0 |
| Subscribe and error | Outcome is error, in-flight returns to 0 |
| Subscription canceled | Outcome is cancelled, in-flight returns to 0 |
| Timeout operator outside wrapper | Define which scope captures timeout/cancel |
| Retry operator re-subscribes | Multiple samples may occur; clarify metric name as attempts vs. logical operations |
| `Flux` canceled after a few rows | Measure stream duration until cancel; do not count all rows as processed |

**Warning:** Placing instrumentation **inside `retryWhen`** counts each retry subscription as an attempt; placing it **outside** captures the whole retry chain in one timer. Both designs are useful with different meanings—name `attempt_duration` and `logical_operation_duration` separately when needed.

In WebFlux, never use a blocking semaphore on the event loop to measure queues. Use non-blocking backpressure/concurrency operators and instrument queues/gates at the proper boundary.

## 27. Analyzing an Incident: KV Healthy, Query Slow, and Pending Rising

A **hypothetical scenario to practice reasoning**:

~~~text
10:00  HTTP rate rises on Orders history endpoint
10:01  app.couchbase.operations.inflight rises
10:02  Query p99 rises, KV p99 stays near baseline
10:03  Query request timeouts increase
10:04  app.couchbase.admission.waiting rises
10:05  Index mutation backlog also rises
~~~

This evidence points toward a bottleneck on the **Query/Index path**, though it does not yet isolate a single root cause.

**Investigation sequence:**

1. Check which route/operation/query template gained traffic.
2. Inspect `EXPLAIN` for the real query on the real collection/index.
3. Separate query execution time (scan/fetch/sort) from consistency wait (`REQUEST_PLUS`).
4. Check Index backlog, Query Service CPU/memory, and Query queues.
5. Correlate when app waiting rose against DB latency and permit limits.
6. Check whether cache hit ratio or result size changed.
7. Analyze timeouts/retries to see if retries are amplifying load.
8. Bound/constrain concurrency or optimize query/index based on evidence.
9. Measure recovery and verify business freshness SLOs are still met.

Do not switch all queries to `NOT_BOUNDED` solely to lower latency if the endpoint requires read-after-write. Do not keep raising concurrency permits just because waiting is high: if the server is saturated, that can worsen failures.

## 28. Runbook: Read in Order Traffic → Errors → Latency → Saturation

~~~mermaid
flowchart TD
    A["Couchbase API slow or timing out"] --> B["Measure traffic/rate across KV and Query"]
    B --> C{"Error rate rising?"}
    C -->|Yes| D["Classify timeouts, RBAC, CAS, network, query errors"]
    C -->|No| E["Check p95/p99 and counts"]
    D --> E
    E --> F{"App admission waiting/inflight rising?"}
    F -->|Yes| G["Inspect gate, SDK latency, and retries"]
    F -->|No| H["Inspect Query/Index/SDK/server timeline"]
    G --> I["Separate server queued requests and Index backlog"]
    H --> I
    I --> J["Check EXPLAIN, cache, consistency, payload"]
    J --> K["Fix root cause and measure recovery"]
~~~

**Practical runbook:**

1. Scope the incident: one route, one pod, one operation, or the whole cluster?
2. Align the time window across HTTP latency, app Timers, SDK/client, and server metrics.
3. Compare request rate and error rate; never look only at p99.
4. For errors, classify not-found, timeout, CAS conflict, RBAC, unavailable, cancellation.
5. For KV latency, check Data/transport/SDK retries and payload size.
6. For SQL++, check query shape, plan, GSI, result size, consistency, and server queues.
7. Read in-flight and **waiting** strictly according to the boundaries your app instrumented.
8. Read SDK pending and Query queued only if your version/metrics truly provide them; never extrapolate them from app gauges.
9. Separate Index mutation backlog from Query request backlog.
10. Check retry storms, client cancellations, and app-level queueing.
11. Evaluate circuit breakers, load shedding, concurrency limits, and pagination.
12. After changes, re-measure throughput, p95/p99, error rate, queue depth, and freshness SLOs.
13. Document query plans/topology/versions and conclusion boundaries.
14. Disable DEBUG/TRACE logging if enabled during investigation.

## 29. Interaction with CAS, Durability, TTL, and Transactions

These factors alter how metrics should be interpreted, even though they are **not the same measurement**.

### 29.1. CAS Conflicts Can Raise Latency and App Retries

`@Version` in Spring Data Couchbase uses CAS optimistic locking. When multiple writers contend, `save` can hit conflicts. Application retries (when appropriate) generate more KV attempts than logical business requests. Measure **attempt count** and **logical request latency** separately so traffic is not misread.

### 29.2. Durability Changes Write Acknowledgment

KV mutations with different durability levels exhibit different latency profiles. Benchmark comparisons are only meaningful when durability options are stated; an ambiguous write timeout cannot automatically be treated as “mutation did not run”.

### 29.3. TTL/Expiry Affects Data Availability

Expired documents return not-found even when the cluster is healthy. Classify missing keys by domain; do not turn thousands of legitimate expirations into an availability outage.

### 29.4. Transactions Span Multiple Coordinated Operations

A transaction may involve reads/writes/retries, commit, and cleanup. Transaction latency differs from single-KV operation latency, and transaction retries can multiply SDK calls. Track spans/counters at the logical transaction level, not only per-KV Timers.

### 29.5. Secondary Index Freshness Does Not Equal Health

An online GSI can still have a backlog, causing `NOT_BOUNDED` queries to return stale lists. `REQUEST_PLUS` may wait on the index and affect p99; that is a freshness-vs-latency trade-off that must be measured explicitly.

## 30. Common Metric Design Mistakes

1. Measuring every operation with one generic Couchbase histogram, hiding KV vs. SQL++ differences.
2. Naming HTTP, SDK, and server durations all `latency` without stating boundaries.
3. Using `System.currentTimeMillis()` for short durations, suffering from clock shifts.
4. Enabling percentiles without sufficient sample counts or histogram bucket resolution.
5. Averaging p99 across multiple pods.
6. Dropping timeouts from latency reports while omitting error rates.
7. Treating empty SQL++ row sets as DB errors.
8. Treating TTL-induced KV not-found as Data Service DOWN.
9. Mixing valid CAS conflicts with transport errors.
10. Assuming every write timeout means the server did not write.
11. Putting `documentId`/`customerId`/raw SQL++ into tags.
12. Calling wrapper in-flight “SDK pending”, even though it counts active operations.
13. Treating Index mutation backlog as queued Query requests.
14. Failing to measure app admission waiting/rejected despite having concurrency limits.
15. Applying `rate()` to a Gauge like a Counter, or reading raw Counters as QPS.
16. Putting `REQUEST_PLUS` on every health query and complaining about high Query p99.
17. Comparing a `LIMIT 20` query against a query returning 50,000 rows.
18. Skipping SDK warm-up and treating cold-start latency as steady-state.
19. Spawning thousands of probes and overloading Query/Index Service.
20. Overlooking nested instrumentation that double-counts operations.
21. Assuming SDK metric names exist without checking the exact version.
22. Creating manual metrics without testing error/cancellation cleanup.
23. Calling blocking code on the Reactor event loop “to keep measurement simple”.
24. Omitting index plans, dataset details, topology, concurrency, and timeout budgets.
25. Enabling deep tracing/logging without sampling, skewing benchmark overhead.
26. Alerting on p99 computed from a tiny handful of requests.
27. Not measuring recovery after load drops.
28. Returning 200 / empty list after timeouts, distorting error metrics.

## 31. Case Exercises

### A. In-Flight Rises While Waiting Stays at 0

Can the system still be saturated?

**Hint:** Yes. There may be no queue, the gate may have admitted everything into the SDK, or it may be failing fast. Check concurrency, rejected counters, SDK latency, and server load.

### B. SQL++ p99 Rises While KV p99 Stays Flat

Can you conclude the whole Couchbase cluster is down?

**Hint:** No. Check Query Service, GSI, query plans, result sizes, and consistency waits. Data Service KV may still be working fine.

### C. Success Histogram Looks Good Yet Timeout Rate Climbs

Can the SLO be considered met?

**Hint:** No. Latency reported on successful samples does not excuse widespread errors. Always report timeout/error rates and sample scope.

### D. GSI Mutation Backlog Is High

Does that mean the Query request queue is long?

**Hint:** No. Index backlog is pending mutation updates; Query queue is waiting query requests. Measure separately.

### E. Using `@Version` Shows Many Conflicts

Are conflicts always Data Service unavailability?

**Hint:** No. They can stem from concurrent write contention and be expected control flow. Classify them to analyze contention/business policies.

### F. Reactive `Mono` Created 500 ms Before Subscription

Does measuring from `Mono` creation give accurate SDK operation duration?

**Hint:** No. Start the sample at subscription/`defer`; define first-row/terminal time and cancellation.

### G. Two Instances Have Different p99s

Can you average the two p99 values to get fleet p99?

**Hint:** No. Aggregate compatible histogram buckets if available (matching labels/windows/buckets); never average quantiles.

### H. Metric Labels Include Every Order UUID

What happens?

**Hint:** High cardinality explodes metric series, raises costs, and risks data exposure. Use finite service/operation/query-shape labels.

### I. Every History Request Uses `REQUEST_PLUS`

Why can latency jump when write rates rise?

**Hint:** Queries may wait for the GSI to catch up with mutations. Measure backlog, consistency wait, and business freshness SLOs before changing policy.

### J. Load Test Ramps Up, Generator Sends Next Request Only After Response

Can this evaluate latency at a fixed arrival rate?

**Hint:** There is a risk of coordinated omission; understand open-loop vs. closed-loop models and record actual throughput, pending work, errors, and latency per workload.

## 32. Production Deployment Checklist

- [ ] Clearly defined measurement boundaries for HTTP, app service, SDK, and Couchbase Server?
- [ ] Separate operation-tagged meters for KV get/insert/replace and SQL++ queries?
- [ ] Query shapes and index plans documented in benchmarks?
- [ ] Timers use monotonic duration with sensible counts and histograms?
- [ ] p95/p99 include clear sample counts, windows, and bucket resolution?
- [ ] Avoided averaging per-pod percentiles?
- [ ] Error rates have clear denominators and not-found/conflict/cancel policies?
- [ ] Ambiguous write timeouts logged with idempotency handling?
- [ ] Counters evaluated with rates, and Gauges treated as snapshots?
- [ ] In-flight and waiting named strictly for the instrumented boundary?
- [ ] Avoided confusing app queues, SDK pending, Query queues, and Index backlogs?
- [ ] Admission gates expose waiting, accepted/rejected metrics, and bounded timeouts?
- [ ] Excluded document IDs, customer IDs, and raw queries from metric tags?
- [ ] Verified which Micrometer/SDK meters actually exist in your version?
- [ ] Prometheus endpoints secured by network policies and RBAC?
- [ ] Query consistency modes and result sizes tracked per workload group?
- [ ] Time windows and clocks aligned across HTTP/SDK/server metrics?
- [ ] Trace/correlation spans Controller → Repository/Template → SDK?
- [ ] Reactive instrumentation starts on subscription and ends on terminal signals?
- [ ] Reactive cancellations/retries have defined scopes and outcomes?
- [ ] Avoided blocking the Reactor event loop or overloading via load generators?
- [ ] Dashboards include traffic, errors, latency, saturation, and freshness?
- [ ] Alerts require sufficient samples/sustained violations rather than single spikes?
- [ ] Separate alerts for Query Index backlog vs. Query queues?
- [ ] Benchmarks cover warm-up, workload matrix, recovery, and limits?
- [ ] Unit tests cover success/error/in-flight cleanup?
- [ ] Integration tests use a lab cluster, isolated fixtures, and planned cleanup?
- [ ] CAS, durability, TTL, and transactions accounted for when interpreting metrics?
- [ ] Runbooks clearly specify on-call responsibilities and recovery procedures?

## 33. Conclusion

**Measuring Key-Value latency, query latency, errors, and pending operations starts with defining boundaries before picking tools.** A Timer around a Repository, an SDK histogram, a Query Service counter, and an application queue gauge may all describe the same HTTP request while measuring different boundaries. Without clear separation, optimization easily goes wrong: raising permits when the server is saturated, dropping `REQUEST_PLUS` solely to lower p99 at the expense of freshness contracts, or restarting pods because a GSI has backlog.

In **Spring Data Couchbase**, measure **KV and SQL++ separately**, attach bounded **operation/query-shape/outcome** labels, use **Timers/histograms for latency, Counters for events, and Gauges for in-flight/waiting**, and combine SDK/server metrics with tracing to see where time goes. Distinguish **application admission queues, SDK pending requests, Query Service queued requests, and Index mutation backlogs**; track p95/p99 alongside timeouts, retries, cancellations, CAS conflicts, and recovery.

A great dashboard does more than show the system is “slow”—it tells you **which path is slow, how many operations are affected, which layer they are waiting in, why, and which action improves SLOs while preserving correctness**.
