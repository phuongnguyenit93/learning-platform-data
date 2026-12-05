# Measuring a Baseline by Latency, Throughput, and Data Transferred

## 1. Why Must You Measure Before Optimizing?

One team switches from `CouchbaseRepository.findById` to SDK `Collection.get` to reduce latency. Another team uses `lookupIn` instead of GETting the entire JSON, adds a secondary index for SQL++, or increases the concurrency of a reactive pipeline. Without a **baseline** prior to the change, it is very hard to tell whether an improvement is real or merely due to smaller data, a warm cache, lower load, or ignored errors.

A **performance baseline** is a set of measurements collected under **documented, reproducible conditions**, used as a reference point before optimization. In Spring Data Couchbase, the three minimum axes are:

1. **Latency:** the time it takes for a request or operation to complete, especially p50/p95/p99.
2. **Throughput:** the number of operations completed per second, distinguishing successes, errors, and retries.
3. **Data transfer:** bytes at the JSON, SDK, HTTP, and actual network layers, defined separately.

This lesson belongs to the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module. The module scope covers building a Couchbase data layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; and designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

After this lesson, you will be able to:

- Define the workload and SLO before measuring.
- Distinguish end-to-end, repository/SDK, and server latency.
- Compute and interpret p50/p95/p99 without being misled by averages.
- Distinguish offered load, completed throughput, goodput, and saturation.
- Measure the right byte type: logical body, HTTP response, and network wire.
- Instrument with Micrometer and correlate with Couchbase server metrics.
- Design fair KV/SQL++/reactive benchmarks with warm-up and multiple load levels.
- Produce a baseline report with enough information for someone else to reproduce.

Examples use Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, Couchbase Java SDK 3.x, and Micrometer in compatible versions. SDK/server metric names and instrumentation details vary across releases, so custom metric examples **are not equivalent to built-in SDK metrics**.

## 2. Start with a Use Case and Objective

Suppose we have an order retrieval endpoint:

~~~text
HTTP: GET /orders/{id}
Keyspace: commerce.sales.orders
Document ID: order::O-2026-001
Data path: OrderRepository.findById(...)
Body size: mostly 2 KiB, with a 50 KiB group
Workload: 100, 300, 600 requests/second
Example SLO: HTTP p99 under 200 ms at 300 req/s
Example error budget: unexpected errors under 0.5%
Baseline: latency + goodput + bytes + retry + saturation
~~~

**All thresholds and numbers are illustrative assumptions**, not real measurements. A project must derive load levels and SLOs from user and product requirements.

A benchmark record should capture:

| Category | Information to Specify |
| --- | --- |
| Business | Endpoint, request mix, valid statuses |
| Data path | Repository, template, SDK KV, or SQL++ |
| Keyspace | Bucket/scope/collection |
| Dataset | Document count, key distribution, JSON sizes |
| Load | Offered rate, concurrency, duration per phase |
| Client | Java, Spring Data, SDK, JVM heap/GC |
| Cluster | Server version, node layout, Data/Index/Query |
| Network | TLS, AZ/region, RTT, proxy |
| Semantics | CAS, durability, consistency, TTL, retries |
| Results | p50/p95/p99, goodput, errors, logical/wire bytes |

Do not mix requests with different business logic and call a single number "Couchbase latency."

## 3. Define Latency Boundaries

A request has multiple components:

~~~mermaid
flowchart LR
    A["HTTP Client"] --> B["Spring Controller + Auth"]
    B --> C["Repository/Template/SDK"]
    C --> D["SDK queue + network"]
    D --> E["Couchbase Data/Query/Index"]
    E --> F["Network response"]
    F --> G["Mapping + DTO serialization"]
    G --> H["HTTP response"]
~~~

Boundaries to distinguish:

- **End-to-end client latency:** from when the client sends the request until it receives the response, including client-side networking.
- **HTTP server latency:** time inside the web application, which may include authentication, mapping, and downstream calls.
- **Repository call latency:** calling the mapper/repository and receiving an entity or error.
- **SDK operation latency:** time the client SDK spends handling the operation, including portions of queue/network/server time.
- **Couchbase server latency:** time inside the Data/Query/Index service as reported by the corresponding server metrics.

For example, if an SDK operation becomes 3 ms faster but the service spends an extra 12 ms converting JSON and serializing HTTP, the endpoint may not be faster at all. **Measure both end-to-end and data access** to determine the impact of an optimization.

### 3.1. Measure Elapsed Time with a Monotonic Clock

To measure duration, prefer `System.nanoTime()` or a `Timer`. Do not rely on `Instant.now()` differences as the sole timing source for benchmarks because wall-clock time can be adjusted.

~~~java
long started = System.nanoTime();
try {
    return orders.get(key);
} finally {
    long nanos = System.nanoTime() - started;
    // Record into a Timer/histogram instead of logging every request.
}
~~~

Do not call `System.out.println` on every hot request during a benchmark; synchronous logging can become a bottleneck itself.

## 4. p50, p95, and p99 Matter More Than a Single Average

| Metric | Meaning |
| --- | --- |
| p50 | Roughly 50% of requests have latency at or below this value |
| p95 | Roughly 95% of requests have latency at or below this value |
| p99 | Roughly 99% of requests have latency at or below this value |
| average | Total latency divided by request count; can hide the tail |
| max | Slowest request in the sample, sensitive to outliers |

An **illustrative hypothetical** table:

| Metric | HTTP latency |
| --- | ---: |
| p50 | 24 ms |
| p95 | 95 ms |
| p99 | 180 ms |
| Average | 38 ms |
| Max | 920 ms |

An optimization might lower the average while increasing p99 due to GC, network retries, or queueing under high load. For hot endpoints, p95/p99 and error rate are usually the decisive metrics.

### 4.1. Do Not Average p99 Across Instances

Percentiles are not additive/averagable like throughput. The mean of p99 values from 5 instances is **not** the p99 of the entire fleet.

To aggregate, you need histogram buckets or mergeable latency distributions using the same time window and bucket configuration. Micrometer client-side percentiles and server-side/Prometheus aggregated histograms have different semantics.

### 4.2. Too Few Samples Make p99 Unstable

Running 20 GETs and reporting p99 lacks statistical basis for many workloads. You need enough completed requests to observe the tail, and you must record sample count and duration. There is no single universal sample threshold for every distribution; determine confidence from the data and variance.

## 5. Throughput and Offered Load Are Not the Same

- **Offered load:** number of requests the load generator attempts to send per second.
- **Completed throughput:** number of requests completed per second.
- **Goodput:** number of useful business requests completed successfully per second.
- **SDK operation throughput:** number of SDK operations sent/completed per second; can exceed HTTP throughput due to fan-out or retries.

Hypothetical example:

| Offered req/s | Completed req/s | Unexpected errors | Notes |
| ---: | ---: | ---: | --- |
| 100 | 100 | 0.0% | Headroom available |
| 300 | 299 | 0.2% | Stable |
| 600 | 505 | 3.0% | Queueing/saturation |
| 900 | 530 | 12.0% | Latency spikes, minimal output gain |

This is not a real measured benchmark. When offered rate increases while completed throughput stops growing and p99/timeouts rise, the system may be saturated.

### 5.1. Goodput Differs from Retry Count

For instance, if the application serves 1,000 successful HTTP requests while the SDK executes 1,250 KV operations due to retries, then **1,250 op/s is not 1,250 business requests/s**.

Record separately:

- HTTP/business successes/second.
- SDK operations/second.
- Retry attempts/second.
- Timeouts/ambiguous outcomes.
- Unexpected errors and cancellations.

An optimization that increases operation count while business successes stay flat may actually be increasing cluster load.

### 5.2. Classify Errors According to the Contract

A GET for a nonexistent key may be an **expected miss**, not an infrastructure error. Conversely, a timeout or RBAC failure must not be turned into a 404 by a catch-all handler.

Separate:

1. Valid successes.
2. Expected misses / business rejections.
3. Unexpected errors.
4. Timeouts / cancellations / in-flight requests at window end.

If you only compute latency on successes and exclude all the slowest timeouts, the report will be overly optimistic.

## 6. Concurrency and Little's Law

In steady state, Little's Law states:

\[L = \lambda W\]

Where:

- `L`: average number of requests in the system.
- `λ`: average throughput, in requests/second.
- `W`: average time a request spends in the system, in seconds.

For example, 2,000 req/s with an average duration of 25 ms corresponds to roughly 50 in-flight requests in steady state. This illustrates the relationship; **it does not guarantee that setting concurrency to 50 will achieve 2,000 req/s**.

As queueing builds, in-flight count can rise without a corresponding increase in throughput. Do not increase `flatMap` concurrency, HTTP threads, or pool sizes indefinitely.

### 6.1. Open-Loop vs. Closed-Loop Load

**Closed-loop:** each virtual user sends the next request only after the previous one finishes. When the system slows down, the arrival rate drops automatically.

**Open-loop / arrival-rate:** the tool attempts to maintain a fixed sending rate, which is useful for observing how the system behaves as offered rate increases.

Choose the load model according to your goal and state it clearly in the report. If a closed-loop test drops offered load when latency rises, do not conclude the cluster is stable just because the request rate stopped climbing.

### 6.2. Coordinated Omission

If the load generator pauses sending requests while the system is stalled, wait times that real users would experience are omitted. This is the **coordinated omission** pitfall. Understand how your tool schedules arrivals and calculates latency, and keep the measurement model consistent between baseline and candidate.

## 7. "Bytes Transferred" Must Specify the Measurement Layer

| Layer | What Is Measured | Suggested Measurement |
| --- | --- | --- |
| KV document body | Serialized JSON bytes decoded at client | SDK `contentAsBytes().length` where supported |
| SDK/protocol | Body + metadata + protocol framing | Appropriate telemetry/protocol metrics |
| Wire/network | Actual bytes over network, incl. TLS/compression/retries | Network counters, authorized packet captures |
| HTTP response body | Serialized DTO bytes returned to caller | HTTP instrumentation |
| SQL++ result | Rows/metadata returned | Query telemetry and logical row-size estimates |

**Do not use Java `String` length to represent network bytes.** UTF-8 can take multiple bytes per character; TLS/protocol overhead and compression also change wire bytes.

### 7.1. Logical Bytes and Wire Bytes Can Differ

If a document has 50 KiB of uncompressed JSON but compresses well, the network response body can be smaller than 50 KiB. Conversely, framing, TLS, and retries can increase total actual wire bytes.

A SQL++ response containing only three fields over HTTP can be small even if the Query service scanned or fetched many rows internally. You must distinguish **data processed** from **data returned**.

### 7.2. Units

- `KiB` = 1,024 bytes.
- `MiB` = 1,048,576 bytes.
- `MB` = 1,000,000 bytes under decimal convention.
- `Mbps` typically means megabits/s, distinct from MiB/s.
- One byte equals 8 bits.

A report stating only "10 MB traffic" without specifying the unit, direction, or measurement duration is hard to compare.

## 8. Estimating Logical Payload Throughput

Given `N` successful operations and body byte sizes `B_i`:

\[B_{logical,total}=\sum_{i=1}^{N}B_i\]

Over an interval of `T` seconds:

\[R_{logical}=B_{logical,total}/T\]

Hypothetical example at 1,000 GET/s with an average 4 KiB response body:

~~~text
1,000 GET/s * 4 KiB/GET = 4,000 KiB/s
                        ≈ 3.9 MiB/s logical body
Excluding:
  KV request/protocol metadata
  TLS framing, retransmission
  compression and retries
  HTTP response at the API layer
~~~

This is **not a NIC measurement**. Evaluating network or egress limits requires real network-layer counters.

### 8.1. Tail Payload Size

Two datasets can share a 4 KiB average yet differ in the tail:

- 99% of documents are 1 KiB, 1% are huge.
- Every document is around 4 KiB.

The first group can trigger p99 spikes, memory allocation surges, and bandwidth bursts. Track the JSON size distribution (p50/p95/p99 bytes), not just the average.

## 9. Designing a Representative Workload

A baseline must describe at least:

| Factor | Why It Matters |
| --- | --- |
| Document count | 100 thousand behaves differently from 50 million |
| JSON size distribution | GET 2 KiB differs from GET 200 KiB |
| Key popularity | Uniform differs from hot keys/Zipf-like |
| Hit/miss ratio | Missing keys and hits follow different paths |
| Read/write mix | GET differs from CAS replace/transaction |
| Query selectivity | Returning 1 row differs from returning 1,000 rows |
| Index definitions | Query plans and resource usage differ |
| Consistency/durability | Stronger guarantees can cost latency |
| TTL/maxTTL | Expiring keys can alter hit ratios |
| TLS/network placement | RTT and egress differ |
| Cache state | Warm cache differs from cold start |

Do not benchmark on 100 permanently hot documents and use the result as a guarantee for a production deployment of tens of millions of documents.

### 9.1. Split Workloads by Access Path

1. SDK KV GET by ID.
2. Repository `findById` for the same entity.
3. SQL++ query filtering by an indexed field.
4. KV GET of a large document vs. subdocument `lookupIn`.
5. UPSERT/REPLACE with CAS and TTL/expiry options.
6. Multi-key reads with bounded concurrency.
7. Realistic reactive pipeline if the app uses WebFlux.

Each path should have its own histogram, throughput, and byte metrics. A blended average hides bottlenecks.

## 10. Preparing Data and the Test Environment

Before measuring:

- Create keyspaces and indexes matching production configuration as closely as possible.
- Populate synthetic data; never use real PII, OTPs, or session tokens.
- Verify `maxTTL` values and whether documents expire during the benchmark.
- Generate a fixed key list reflecting the target hit/miss/hotness distribution.
- Keep the document size proportions realistic for the actual workload.
- Do not run unrelated index rebuilds or migrations during measurement, unless that is specifically what is being tested.
- Synchronize clocks and record client/cluster topology.

Keyspace examples:

~~~text
commerce.sales.orders
commerce.checkout.carts
commerce.auth.sessions
commerce.processing.export_jobs
~~~

The same ID in a different collection can return not-found. When comparing baseline and candidate, keep the exact bucket/scope/collection unchanged.

### 10.1. Do Not Use a Single Hot Key If Production Has Many Keys

A benchmark repeatedly reading only `order::O-1` may measure cache behavior/hot-key paths rather than real traffic. If production has a very hot subset of top keys, simulate **that exact distribution** instead of forcing uniformity.

With CAS writes, having every worker write to a single key drives up conflicts dramatically; that is only a valid workload if production actually experiences such a hot key.

## 11. Record the Environment for Reproducibility

~~~text
Run ID: baseline-performance-002
Commit/application release: <revision>
JDK/Spring Boot/Spring Data/SDK: <versions>
Couchbase Server version/edition: <version>
Node layout: <Data/Query/Index services, CPU/memory>
Keyspace: commerce.sales.orders
Dataset: <count, size distribution, key skew>
TLS/network: <same AZ/cross AZ, RTT, proxy>
Read/write mix: <percentages>
Query consistency: <NOT_BOUNDED/REQUEST_PLUS/etc>
Durability/CAS/TTL: <options>
SDK retry and timeouts: <policy>
JVM heap/GC: <config>
Warm-up: <duration/load>
Measurement: <duration/load>
Arrival rate/concurrency: <values>
Results: <histograms, successes, errors, bytes, saturation>
~~~

A report missing the SDK version, Query/Index layout, or key distribution is far harder to reproduce than one with complete metadata.

## 12. Warm-Up, Steady State, and Cold-Start Tests

~~~mermaid
flowchart LR
    A["Provision dataset + index"] --> B["Warm-up"]
    B --> C["Steady-state measurement"]
    C --> D["Export metrics + context"]
    D --> E["Save baseline"]
~~~

Warm-up filters out noise from JIT compilation, class loading, TLS handshakes, SDK routing discovery, connection pools, and cache warming.

Do not arbitrarily flush server caches in production just to run a benchmark. If cold-start behavior matters, run **a separate cold-start workload** and explicitly note that its conditions differ from steady state.

After each load step, compute statistics strictly over the defined window. Have a clear rule for in-flight requests at window end so offered load is never counted as completed.

## 13. Instrumenting KV GET with Micrometer

These are **custom app metrics**, not default Couchbase SDK metric names:

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class OrderKvProbe {

    private final Collection orders;
    private final MeterRegistry registry;
    private final DistributionSummary bodyBytes;

    public OrderKvProbe(Collection orders, MeterRegistry registry) {
        this.orders = orders;
        this.registry = registry;
        this.bodyBytes = DistributionSummary.builder(
                        "app.couchbase.kv.body.bytes")
                .baseUnit("bytes")
                .description("Logical KV response body bytes")
                .tag("collection", "orders")
                .register(registry);
    }

    public byte[] getRaw(String id) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            byte[] bytes = orders.get(id).contentAsBytes();
            bodyBytes.record(bytes.length);
            return bytes;
        } catch (DocumentNotFoundException ex) {
            outcome = "not_found";
            throw ex;
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(registry.timer(
                    "app.couchbase.kv.get.duration",
                    "collection", "orders",
                    "outcome", outcome
            ));
        }
    }
}
~~~

Notes:

- The Timer captures the SDK call plus reading body bytes; it is **not HTTP end-to-end**.
- Body bytes measure the **decoded JSON bytes**, not TLS wire bytes.
- The `outcome` tag separates success, not-found, and error.
- Never use document ID, user ID, or request ID as a metric tag: it causes extreme cardinality explosion.
- Configure Timer histograms if you plan to aggregate percentiles in a metrics backend.

### 13.1. Reading p95/p99 Properly

Micrometer can export histograms or client-side percentiles. Across multiple instances, you must use histogram data with consistent buckets to aggregate distributions—never average per-instance p99 values.

If sample counts are low, report the sample count and avoid treating p99 as a high-confidence SLA metric.

## 14. Measure Repository and HTTP Separately

Call path:

~~~text
HTTP server
  → Authorization + service
    → repository.findById(id)
      → Spring Data mapping + SDK + Couchbase
    → map Entity -> DTO
  → HTTP serialization
~~~

Place a dedicated Timer around `repository.findById` to measure the mapped data-access path. At the same time, enable appropriate HTTP server duration metrics in Spring Boot Actuator/Micrometer or OpenTelemetry to capture the overall request.

An optimization might reduce KV latency while increasing DTO conversion or response bytes. Looking only at the repository Timer can lead to the wrong conclusion.

Correlate:

- HTTP p95/p99.
- Repository/SDK p95/p99.
- Application CPU/GC.
- Server Data/Query/Index latency.
- Response payload size.

## 15. Reactive: Measure from Subscription, Not Mono Construction

With Reactor, a Publisher does not necessarily run when the service creates the `Mono` object. If you start a timer when building the pipeline, wait time before subscription can skew the measurement.

~~~java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;

Mono<byte[]> readReactive(
        String id, Timer duration, DistributionSummary bodyBytes) {

    return Mono.defer(() -> {
        long started = System.nanoTime();

        return orders.reactive()
                .get(id)
                .map(r -> {
                    byte[] bytes = r.contentAsBytes();
                    bodyBytes.record(bytes.length);
                    return bytes;
                })
                .doFinally(signal -> duration.record(
                        System.nanoTime() - started,
                        TimeUnit.NANOSECONDS
                ));
    });
}
~~~

Assuming `orders` is a `Collection` in the enclosing class and `Timer` and `DistributionSummary` are pre-registered.

- `Mono.defer` starts a fresh measurement per subscription.
- `doFinally` measures until completion/error/cancellation; classify outcomes separately when reporting.
- Concurrency, demand, backpressure, and scheduling can all affect latency.
- `Mono.timeout` is a pipeline timeout, not document TTL.
- Never call `block()` on a WebFlux event loop in a benchmark.

## 16. SQL++ Baseline: Record Both Query Plan and Consistency

Example:

~~~sql
SELECT META(o).id AS id, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
LIMIT 20;
~~~

A query benchmark must record:

1. Statement and parameters.
2. Index definitions and states.
3. `EXPLAIN` plan.
4. Number of matched documents and returned rows.
5. Projection and logical result size.
6. Scan consistency: `NOT_BOUNDED`, `REQUEST_PLUS`, or token-based where appropriate.
7. Query timeout and retry settings.
8. Query/Index/Data service metrics.

`REQUEST_PLUS` has a different index visibility goal than `NOT_BOUNDED`. A benchmark that changes consistency alongside a SQL++ optimization changes the **correctness contract**, making it an unfair performance comparison.

### 16.1. A Query Returning Few Bytes Can Still Scan Heavily

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "u-42";
~~~

A query may return 20 rows while its plan reads many index entries or fetches many documents. Logical response bytes do not equal internal processing cost; inspect index scan, fetch, sort, and Query/Index CPU.

### 16.2. Estimating Result Bytes

If you already have `QueryResult.rowsAsObject()`, you can re-serialize each row to UTF-8 to **estimate logical JSON bytes**, though this is not wire bytes:

~~~java
import java.nio.charset.StandardCharsets;
import com.couchbase.client.java.json.JsonObject;

long logicalBytes = 0L;
for (JsonObject row : queryResult.rowsAsObject()) {
    logicalBytes += row.toString()
            .getBytes(StandardCharsets.UTF_8).length;
}
~~~

This calculation adds serialization overhead; it should not necessarily be enabled on every hot production query. Because it omits metadata, protocol framing, and compression, **do not use it for network billing**.

## 17. Observing SDK and Couchbase Server Metrics

Custom app metrics are only part of the picture. Correlate with SDK and Server metrics/tracing for your versions:

| Layer | Signals |
| --- | --- |
| SDK | Operation latency, timeouts/retries, queue/in-flight if available |
| Data service | KV operation rate, CPU, memory, disk, latency |
| Query service | Query duration, requests/errors, queue |
| Index service | Scan rate, index health/lag, memory |
| JVM | CPU, heap, GC pauses, threads, allocation |
| Network | Ingress/egress, RTT, retransmits, bandwidth |
| HTTP app | Duration, status mix, response bytes |

Do not measure total Data/Query/Index server CPU and attribute all of it to one endpoint when multiple applications share the cluster.

### 17.1. Tracing vs. Histograms

Distributed tracing shows where **a single request** was slow. Histograms show the **distribution across thousands of requests**.

Do not pick a single "representative" p99 trace as a substitute for statistics. For nested spans, never sum parent and child durations because time would be double-counted.

## 18. Measuring Network Bytes Under Control

Possible sources:

- Host/container interface counters.
- Network metrics at a service mesh/proxy if present.
- Appropriate Couchbase Server network metrics.
- SDK instrumentation or connection telemetry for your running version.
- Approved packet captures in a test environment.

Be careful: node-wide network counters include background traffic, DCP/replication, Query/Index chatter, and TLS overhead. If measuring before/after on a shared cluster with other workloads, do not automatically attribute byte deltas to the optimized endpoint.

Never disable TLS, log OTP/session contents, or capture packets containing PII solely to obtain a bandwidth number. Follow security and retention policies.

## 19. Measure Multiple Load Levels, Not Just One Point

Example test plan:

~~~text
Dataset load phase: complete before measurement
Warm-up: per defined duration and workload
Step A: offered 100 req/s, measure steady state
Step B: offered 300 req/s, measure steady state
Step C: offered 600 req/s, measure steady state
Step D: offered 900 req/s, measure steady state
Cooldown: export metrics, stop load
~~~

At each step, record:

- Offered vs. completed requests/second.
- Goodput and expected misses.
- p50/p95/p99 alongside sample count.
- Timeout/retry/error rates.
- Logical JSON bytes/s, HTTP bytes/s, network egress.
- CPU, memory, GC, SDK queue, Data/Query/Index load.

Do not merge histograms from step A and step D to report a single "overall p99" without stating the load. If throughput stops growing while p99 climbs, saturation may have been reached.

## 20. Choose the Right Load Generator for the Goal

To measure HTTP endpoints, you can use k6, Gatling, JMeter, or an HTTP tool capable of controlling arrival rate, concurrency, and collecting latencies. For direct KV SDK benchmarking, use a dedicated harness controlling operation counts and outcomes—do not assume an HTTP benchmark is a pure KV benchmark.

**JMH** is better suited for Java microbenchmarks such as serialization, mapper CPU, or key-generation algorithms; it does not replace distributed throughput and end-to-end network latency testing.

The load generator itself must have sufficient CPU, socket, and network capacity. If the generator bottlenecks, the actual offered rate drops and the baseline will be invalid.

## 21. Reproducible Baseline Workflow

~~~mermaid
flowchart TD
    A["Select use case + SLO"] --> B["Lock dataset, key distribution"]
    B --> C["Freeze versions/topology/config"]
    C --> D["Provision indexes, warm-up"]
    D --> E["Run load steps"]
    E --> F["Collect latency, goodput, bytes, errors"]
    F --> G["Identify bottleneck"]
    G --> H["Save baseline + raw histograms"]
    H --> I["Change one optimization variable"]
    I --> J["Re-run identical workload"]
~~~

Sequence:

1. Define the use case, response contract, and acceptance criteria.
2. Select the data path to measure: KV, repository, template, SQL++.
3. Prepare a sufficiently large dataset with representative size and key distributions.
4. Freeze versions, timeouts/retries, durability/consistency, and TLS/network settings.
5. Warm up and verify client/server readiness.
6. Run load steps up to the target load zone and near saturation.
7. Collect histograms, throughput, bytes, and errors with timestamps.
8. Verify the client actually generated the offered load and identify any server resource bottlenecks.
9. Archive artifacts, run ID, and full configuration.
10. Apply one optimization factor at a time, verify correctness, and re-measure under identical conditions.

Only change a query plan, projection, batch size, or concurrency and draw conclusions from measurements when **other variables are held constant** or explicitly accounted for.

## 22. Sample Baseline Results Table

**All numbers in the following table are illustrative simulations, not executed benchmarks:**

| Workload | Offered/s | Goodput/s | p50 | p95 | p99 | Avg logical body | Unexpected errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| KV GET 2 KiB | 300 | 298 | 7 ms | 19 ms | 42 ms | 2 KiB | 0.2% |
| Repo findById 2 KiB | 300 | 297 | 10 ms | 25 ms | 55 ms | 2 KiB | 0.3% |
| SQL++ query 20 rows | 100 | 99 | 22 ms | 80 ms | 170 ms | 15 KiB | 0.5% |
| KV GET 50 KiB | 300 | 294 | 17 ms | 68 ms | 140 ms | 50 KiB | 0.8% |

Do not compare a SQL++ row returning 20 rows against a KV row returning a single document and claim the entire difference is Query overhead: **the work performed is different**.

### 22.1. Impact of Payload Size

A 50 KiB GET can incur higher network, serialization, and GC costs than a 2 KiB GET. If you switch between SDK and repository while JSON size also changes, isolate the effects.

### 22.2. Impact of the Mapper

Repository `findById` performs converter/entity mapping. SDK `contentAsBytes` returns raw bytes directly. For a fair endpoint-level comparison, account for the fact that the SDK path still needs to decode/map into a DTO, rather than comparing only raw byte retrieval time.

## 23. Before/After Table After Projection Optimization

**Hypothetical numbers for learning how to read reports:**

| Metric | Baseline | Candidate | Assessment |
| --- | ---: | ---: | --- |
| HTTP p50 | 35 ms | 31 ms | Improved |
| HTTP p95 | 130 ms | 100 ms | Tail reduced |
| HTTP p99 | 260 ms | 185 ms | Tail reduced at tested load |
| Goodput | 400 req/s | 440 req/s | Useful output increased |
| Avg JSON body | 48 KiB | 6 KiB | Logical payload reduced |
| Network egress | 25 MiB/s | 10 MiB/s | Must measure at same layer |
| Unexpected errors | 0.3% | 0.4% | Check against error budget |

Conclusions are valid only if dataset, offered load, key distribution, cache, indexes, timeouts, and correctness match. If errors rise past the SLO, the candidate may fail acceptance even though p99 dropped.

## 24. Diagnosis: High p99 Despite Good Average

Possible causes:

- GC pauses or CPU throttling on the JVM.
- SDK queue buildup or connection saturation.
- Hot keys, CAS conflicts, or retry storms.
- Queries waiting on scan consistency/indexes.
- A small fraction of very large documents.
- Network jitter or cross-zone latency.

How to investigate: inspect histograms segmented by document size and operation, SDK/server metrics, application CPU/GC, retries, and traces.

Do not simply increase the KV timeout; that can mask queueing and worsen p99.

## 25. Diagnosis: Throughput Stops Growing as Concurrency Increases

Possible causes:

- Data service or Query service saturated on CPU, memory, or I/O.
- Client event loop blocked or starved of threads.
- Network interface at capacity.
- Expensive query index scan or SORT/FETCH stage.
- Heavy updates on a single key causing CAS contention.
- Increased retries inflating operation rate while business goodput stays low.

If throughput plateaus and p99 rises, find the bottleneck before raising concurrency further. Reactive `flatMap(..., 128)` does not magically give the Data service extra capacity.

## 26. Diagnosis: Bytes Increase While Request Count Stays Flat

Common causes:

- API returning the entire document instead of only needed fields.
- Query returning more rows due to faulty filter or limit.
- Same key fetched via GET multiple times within one request.
- Increase in retries or verbose error responses.
- Compression settings changed.
- Proxy/TLS or network placement changed.
- Query plan reading large amounts of data before emitting projection.

Measure both logical body bytes and network egress together. If logical body stays flat while egress rises, investigate retries, protocol overhead, or background traffic instead of just changing JSON mapping.

## 27. Consistency, Durability, and TTL Must Be Held Constant

Two paths can differ in latency because they offer different **guarantees**, not because one code path is faster or slower:

- SQL++ `NOT_BOUNDED` differs from `REQUEST_PLUS`.
- Standard writes differ from writes requiring high durability levels.
- Conditional `replace` with CAS differs from unconditional `upsert`.
- Multi-document transactions differ from single-document KV mutations.
- `getAndTouch` refreshes TTL, unlike plain read-only `get`.
- A cache hit differs from a fresh SDK operation.
- An indexed query differs from a full scan.

An optimization achieved by dropping CAS or weakening consistency may look "fast" while violating business correctness. Baseline and candidate must preserve **the same contract**.

## 28. Multi-Key Reads and Fan-Out

Suppose an endpoint needs 40 document keys; sequential blocking GETs accumulate network round trips. Reactive code can perform multiple KV reads concurrently:

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<byte[]> bodies =
        Flux.fromIterable(orderIds)
                .flatMap(
                        id -> orders.reactive()
                                .get(id)
                                .map(result -> result.contentAsBytes())
                                .onErrorResume(
                                        DocumentNotFoundException.class,
                                        ignored -> Mono.empty()
                                ),
                        16
                );
~~~

The number 16 is only an example. Measure **whole-batch** latency, operation counts, body bytes, retries, and total in-flight operations across all service instances. An endpoint that improves p50 via fan-out can saturate the cluster under heavy load.

## 29. Metrics Must Not Distort the Benchmark

Do not log every key, re-serialize JSON multiple times, or attach payloads to tracing spans on every request if the goal is to measure the production baseline path.

Practices:

- Use Timers/histograms instead of synchronous logging.
- Keep tag cardinality low: operation, collection, outcome.
- Avoid tagging with document key, user ID, or request ID.
- Choose appropriate trace sampling rates.
- Measure instrumentation overhead if changing observability tools between baseline and candidate.
- Never log OTPs, session tokens, credentials, or PII.
- Measure payload sizes using already-available `byte[]` when possible.

**Instrumentation level should mirror production** if you want operationally meaningful numbers.

## 30. Caching Can Create a "False" Optimization

A cache hit never reaches Couchbase. If the baseline has no cache while the candidate enables caching, lower latency and fewer SDK operations may come from the cache rather than switching to KV or `lookupIn`.

Report:

- Cache enabled/disabled.
- Hit/miss rate.
- Warm/cold state.
- TTL/invalidation rules.
- Impact on consistency, revocation, and authorization.
- Requests/bytes hitting Couchbase on cache misses.

Never accept a candidate with great p99 if the cache serves revoked sessions or unauthorized orders.

## 31. Practice Scenario

A checkout service exposes:

~~~text
GET /orders/{id}
GET /orders/{id}/status
GET /customers/{id}/orders?status=PAID
POST /orders/{id}/ship
GET /carts/{id}
GET /reports/revenue?month=2026-11
~~~

Data:

~~~text
commerce.sales.orders
commerce.checkout.carts
commerce.auth.sessions
commerce.reporting.daily_totals
~~~

**Tasks:**

1. Define the latency boundaries to measure for `GET /orders/{id}`.
2. Explain why p99 matters more than average alone.
3. Design load steps and specify how to count offered vs. completed throughput.
4. State what byte type `contentAsBytes().length` represents.
5. Explain why HTTP bytes and network egress must be measured separately.
6. When should `lookupIn` be used, and what must be measured to prove its benefit?
7. Which plan, index, and scan consistency details must be recorded for the SQL++ query by `customerId`?
8. Why cannot `REQUEST_PLUS` and `NOT_BOUNDED` be compared as two versions sharing the same contract?
9. For 20 order keys, which concurrency levels would you choose to benchmark reactive reads?
10. When `POST /orders/{id}/ship` uses CAS, why must CAS not be removed to benchmark faster?
11. If a candidate has better p99 but higher timeouts, what should you conclude?
12. Draft a baseline table including p50/p95/p99, goodput, errors, logical bytes, wire bytes, and resource usage.

**Guidance:** measure each workload under a well-defined context; preserve correctness and consistency; use latency distributions, useful throughput, and layer-accurate bytes to drive optimization decisions.

## 32. Production Pre-Flight Checklist

- [ ] Use case, keyspace, and response contract clearly documented.
- [ ] HTTP, repository, SDK, and server latencies distinguished.
- [ ] p50/p95/p99 recorded alongside sample count and measurement window.
- [ ] Instance p99 values never averaged directly.
- [ ] Offered load, completed throughput, and goodput recorded separately.
- [ ] Expected misses, business rejections, timeouts, and infra errors classified.
- [ ] Retry, cancellation, and in-flight stats captured.
- [ ] Logical JSON bytes, HTTP bytes, and network wire bytes kept separate.
- [ ] KiB/MiB/MB/Mbps and UTF-8 bytes used accurately.
- [ ] Representative dataset size, body-size distribution, and key popularity.
- [ ] Hit/miss ratio, cache state, and TTL locked down.
- [ ] Query plan, indexes, and consistency saved when using SQL++.
- [ ] CAS, durability, and transaction semantics kept identical before and after.
- [ ] Warm-up and steady-state measurement windows established.
- [ ] JDK, Spring Data, SDK, Server version, TLS, and topology recorded.
- [ ] Load generator has sufficient capacity and a defined arrival model.
- [ ] Multiple load levels tested to expose saturation.
- [ ] Low-cardinality metric tags with no secrets exposed.
- [ ] Instrumentation does not distort results.
- [ ] Report, histograms, and configs archived with run ID.
- [ ] Candidate verified for correctness and error budget compliance.
- [ ] No improvement claimed based solely on a single average number.

## 33. Summary

Measuring a baseline in **Spring Data Couchbase** means defining and measuring the **right workload, right boundaries, and right units**, rather than just recording average milliseconds for a GET call.

Three axes must be viewed together: **p50/p95/p99 latency**, **useful throughput paired with error rates**, and **byte counts across logical payload, HTTP, and network layers**. A sound baseline also controls key distribution, document size, indexes/query plans, consistency, CAS, TTL, reactive concurrency, retries, caching, topology, and warm-up.

Once a reproducible baseline is recorded and candidates are compared under identical conditions, you have solid evidence to pick the right optimization: key-based KV, SQL++ indexing, subdocument projection, payload reduction, safe caching, or SDK tuning. A valuable optimization improves performance **without breaking consistency or business requirements**.
