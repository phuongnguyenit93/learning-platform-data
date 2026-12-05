# Measuring Latency, Errors, Queued Requests, and Connection Utilization

When an API using **Spring Data Cassandra** starts slowing down, a "database timeout" message does not tell you where the bottleneck lies. A CQL statement might be scanning too much data, the coordinator might be waiting on replicas, the Java Driver might be running short on connection streams, or requests might be queuing inside the application itself. To operate **Apache Cassandra** reliably, you need to measure **latency, errors, pending requests, and connection utilization** at the right layer.

This lesson belongs to the **Observability and Operations** chapter of the `SPRING_DATA_CASSANDRA` module. These measurements are framed within the context of accessing Cassandra via **entity mapping**, `CassandraRepository`, `CassandraTemplate`, and CQL; while also connecting to query-driven table design, partition keys, consistency levels, paging, and performance limits of distributed databases.

After this lesson, you will be able to:

- Distinguish API latency, service/Driver-layer query latency, and Cassandra-side latency.
- Count errors by root-cause class and track error rates rather than only looking at absolute counts.
- Distinguish **in-flight requests** from **queued/pending requests**.
- Observe Java Driver connection pools and stream occupancy instead of assuming each query needs its own dedicated connection.
- Build dashboards, configure alerts, and investigate incidents based on business-meaningful metrics.

## 1. Measuring Along the Request Path

A single call to `repository.findById(...)` does not necessarily correspond to exactly one CQL request sent to Cassandra. The driver may retry certain errors, speculative execution may issue additional requests if enabled, and the application may also perform its own retries. Different layers therefore have different call counts and latencies.

```mermaid
flowchart LR
    A[HTTP / Consumer / Job] --> B[Spring Service]
    B --> C[Repository / CassandraTemplate]
    C --> D[Java Driver]
    D --> E[Connection pools and streams]
    E --> F[Cassandra Coordinator]
    F --> G[Replica / Storage]
    B -. business latency .-> M[Metrics / Traces]
    D -. request latency and errors .-> M
    E -. in-flight, streams, connections .-> M
    F -. server latency, queues, tombstones .-> M
```

| Layer | Unit of observation | Helps answer |
| --- | --- | --- |
| **HTTP/service** | One business request execution, including mapping, retries, and waiting | How long does the user wait? How many requests fail? |
| **Spring Data / CQL operation** | One invoked repository/template operation | Which read/write operation causes latency or errors? |
| **Java Driver – session** | CQL requests from a session, client timeouts, throttling | How many requests does the Driver send? Is there client-side queuing? |
| **Java Driver – node** | Active requests and streams per node/connection pool | Which node is bearing heavy load? Does the pool still have capacity? |
| **Cassandra server** | Coordinator/replica, storage, request latency, dropped messages | Is the cluster overloaded, heavy with tombstones, or hitting hot partitions? |

For example, an API might have `p95 = 700 ms`, while the CQL timer typically shows `p95 = 80 ms`. The difference can come from waiting inside the application, processing results, executing multiple sequential queries, or retries. You cannot conclude Cassandra is slow solely from end-to-end latency. Conversely, one slow CQL query might only affect a small fraction of API calls yet put severe pressure on the connection pool.

## 2. Four Metric Groups and Their Practical Meaning

### 2.1. Latency

Latency is the time from start to completion of a unit of work. For the same query, you must define the **start and end boundaries** before measuring:

- **API latency:** total time the server spends processing a request until producing a response.
- **Operation latency:** time the service spends calling a `CassandraRepository`/`CassandraTemplate` method, including retry behavior if the measurement wraps retries.
- **Driver request latency:** time the Driver spends handling one logical CQL request; depending on the metric, it may include retries or not reflect a single network trip to a node.
- **Server-side read/write latency:** duration observed by Cassandra at the coordinator/replica; excludes network and application time.

Observe **p50**, **p95**, and **p99** to see the distribution, especially *tail latency*. A mean of `20 ms` does not rule out a scenario where 1% of queries take over one second. Percentiles are meaningful when computed over a sufficiently large time window and sample size. When aggregating across multiple instances, **do not average per-instance p95 values**; merge histograms and compute percentiles from the merged histogram.

### 2.2. Errors

Track both **errors per second** and **error rate over total requests**:

```text
error_rate = failed_operations / total_operations
```

Separate a valid `not_found` result from `findById` from infrastructure errors; do not treat `Optional.empty()` automatically as a Cassandra failure. For a timed-out write, the final outcome may be uncertain even though the application received an exception. Do not assume write retries are safe by default.

Error categories to distinguish: read timeout, write timeout, client-side timeout, unavailable/insufficient replicas for the consistency level, overloaded, connection errors, configuration/CQL errors, and others. Driver exceptions may be translated by Spring Data into `DataAccessException`; when classifying, inspect the actual **cause chain** of the version in use.

### 2.3. In-Flight vs. Queued

- **In-flight:** request has entered the execution path, such as occupying a stream on a connection to a node, and has not yet completed.
- **Queued/pending:** request is waiting for a resource or concurrency limit before it can run.
- **Throttled/rejected:** request is delayed or rejected due to a load-limiting policy.

These three states are **not the same metric**. The Driver may have many in-flight requests while the throttler queue remains at 0. Conversely, the application may be queuing on an executor or semaphore while the Driver pool still has plenty of available streams. Always measure **where the queue actually exists**.

### 2.4. Connections and Streams (*Connection Utilization*)

The Java Driver uses **long-lived connections with multiple concurrent streams** per node. Multiple CQL requests can share one TCP connection via multiplexing. Therefore:

- **Open connections** reflects the number of open connections, not the number of concurrent requests.
- **In-flight** reflects work actively traversing a node's pool.
- **Available streams** reflects remaining stream allocation capacity across the open connections.
- The ratio `in_flight / (in_flight + available_streams)` is an **estimate of stream occupancy at the measurement instant**, not "% CPU", not "% sockets used", and not a throughput guarantee.

A pool with plenty of free streams can still be slow due to server-side Cassandra issues, hotspot partitions, GC, network, or consistency levels. Increasing connection count before identifying the root cause often increases system load without improving speed.

## 3. Enabling Observability in Spring Boot and Micrometer

For a Spring Boot application, a common setup is **Spring Boot Actuator + Micrometer + Prometheus**. Specific tooling varies by organization, but measurement principles and metric definitions remain the same.

Commonly used dependencies:

```text
org.springframework.boot:spring-boot-starter-actuator
io.micrometer:micrometer-registry-prometheus
```

In `application.yml`, for example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  metrics:
    distribution:
      percentiles-histogram:
        app.cassandra.operation.duration: true
      slo:
        app.cassandra.operation.duration: 50ms,100ms,250ms,500ms,1s
```

Notes:

1. The configuration above is an **example for a custom timer** `app.cassandra.operation.duration`. Supported configuration formats and meter names may differ across Spring Boot/Micrometer versions; verify against your actual configuration.
2. `/actuator/prometheus` only works when the Prometheus registry is on the classpath and the endpoint is exposed. Protect the endpoint via internal networking or authentication; do not accidentally expose operational metrics to the Internet.
3. Histograms create additional time series and consume memory. Enable them only for operations that need monitoring, set buckets aligned with reasonable SLOs, and avoid high-cardinality tags.
4. Spring Boot may emit HTTP/JVM/connection-pool metrics from **other libraries**. Do not assume `jdbc.connections.*` or `hikaricp.*` describes the Cassandra Java Driver: Cassandra uses its own pool model.

### 3.1. Measuring an Operation in a Service

The example below uses a repository declared in the project: `OrderRepository extends CassandraRepository<Order, UUID>`. Each invocation is recorded in a **Timer**, even on failure, to compare latency between successes and failures.

```java
import java.util.Optional;
import java.util.UUID;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {
    private final OrderRepository repository;
    private final MeterRegistry metrics;

    public OrderLookupService(OrderRepository repository,
                              MeterRegistry metrics) {
        this.repository = repository;
        this.metrics = metrics;
    }

    public Optional<Order> findOrder(UUID id) {
        Timer.Sample sample = Timer.start(metrics);
        String outcome = "success";

        try {
            Optional<Order> order = repository.findById(id);
            if (order.isEmpty()) {
                outcome = "not_found";
            }
            return order;
        } catch (RuntimeException ex) {
            outcome = "error";
            Counter.builder("app.cassandra.operation.errors")
                .description("Failed application Cassandra operations")
                .tag("operation", "order.findById")
                .tag("category", classify(ex))
                .register(metrics)
                .increment();
            throw ex;
        } finally {
            sample.stop(
                Timer.builder("app.cassandra.operation.duration")
                    .description("Cassandra operation duration at service boundary")
                    .tag("operation", "order.findById")
                    .tag("outcome", outcome)
                    .register(metrics)
            );
        }
    }

    private static String classify(RuntimeException ex) {
        // Illustrative classifier; adjust according to Driver/Spring cause chain.
        if (ex instanceof QueryTimeoutException) {
            return "timeout";
        }
        if (ex instanceof DataAccessResourceFailureException) {
            return "resource";
        }
        if (ex instanceof DataAccessException) {
            return "data_access";
        }
        return "other";
    }
}
```

Here, `operation` and `outcome` take values from a **bounded set**, avoiding tags containing `id`, customer ID, partition keys, raw CQL, or exception messages. `classify` only illustrates how to produce low-cardinality categories; many timeouts and overload errors may be wrapped inside other exceptions, so in a real project inspect the cause chain and test against the exact Driver/Spring Data versions in use.

With `ReactiveCassandraRepository`, the timer must span **from subscribe to terminal signal**, while also handling cancellation separately. Do not start a timer before creating a `Mono` and stop it right after returning the publisher, because CQL may not have executed yet at that point. Use version-appropriate Reactor/Micrometer observability support or controlled `defer` and signal hooks.

### 3.2. Each Method Can Generate Multiple Statements

A service method may query multiple tables for different lookups:

```text
GET /orders/{id}                1 HTTP request
    -> orders_by_id             1 SELECT
    -> order_items_by_order     1 SELECT (may use paging)
    -> customer_by_id           1 SELECT
    -> retry 1 SELECT           1 additional request if retried
```

Therefore, do not compare total `GET /orders` calls to total CQL requests in a 1:1 ratio. With repositories using paging, a single operation may continue fetching pages from Cassandra while consuming results. Measure **operations** and **CQL request volume** separately, and observe page size and page count if business logic routinely reads many rows.

## 4. Monitoring the Java Driver: Session, Node, and Pool

Java Driver 4.x exposes **session-level** and **node-level** metrics; exact names, supporting modules, and Micrometer registration depend on the Driver version. When using a driver with the Micrometer module, it can be configured via `application.conf` following this pattern:

```hocon
datastax-java-driver {
  advanced.metrics {
    factory.class = MicrometerMetricsFactory

    session.enabled = [
      cql-requests,
      cql-client-timeouts,
      throttling.queue-size,
      throttling.errors
    ]

    node.enabled = [
      pool.open-connections,
      pool.in-flight,
      pool.available-streams
    ]
  }
}
```

This is a template for the **Java Driver 4.x** family with the corresponding metric factory, not a universal config for all Driver versions. The application needs the matching metrics support module (commonly `java-driver-metrics-micrometer`) and must ensure the factory uses the **MeterRegistry scraped by the monitoring system**. Do not assume merely enabling metric names makes Prometheus automatically see them; verify the actual meters at `/actuator/metrics` or `/actuator/prometheus`. Some runtimes auto-configure integration, while others require registering the registry or builder per version documentation.

| Driver metric (common 4.x config name) | Type/scope | What to observe |
| --- | --- | --- |
| `cql-requests` | Session timer | Distribution of CQL execution times observed by the Driver |
| `cql-client-timeouts` | Session counter | Requests timed out on the client side; distinguish from server timeouts |
| `throttling.queue-size` | Session gauge | Number of waiting requests if the request throttler uses queuing |
| `throttling.errors` | Session counter | Requests rejected due to throttling; usually tied to load limits |
| `pool.open-connections` | Node gauge | Number of open connections to the node |
| `pool.in-flight` | Node gauge | Number of requests currently executing via pool/streams to the node |
| `pool.available-streams` | Node gauge | Number of streams still available to allocate on current connections |

These metrics **may be disabled by default** to reduce overhead; names exported to Prometheus may have dots normalized, suffixes changed, and tags added. Do not build dashboards based on guessed Prometheus names. Locate the exact metric names in the running registry after enabling them, then confirm they change under test load.

### 4.1. Understanding Queued Request Counts

There is no single "Cassandra pending requests" metric applicable to every application:

- If using a **Driver request throttler** with a queue, `throttling.queue-size` reflects the queue **at the Driver**; if not using a queuing throttler, the metric may be 0 or absent.
- If the service uses **`ThreadPoolTaskExecutor`, a semaphore, a bounded scheduler, or its own queue**, measure `queue.size`, `active`, and rejections **at that component itself**; Driver metrics cannot see work waiting upstream of the Driver.
- `pool.in-flight` reflects requests **currently executing**, not queued requests.
- Cassandra servers also have executor/stage queues and status metrics; these are not identical to client-side queues.

To assess pressure, place `queue depth` alongside **request arrival rate, completion rate, error count, latency, and wait time**. If requests arrive faster than they can complete for a sustained period, the queue grows. Increasing queue capacity only lengthens wait times and increases timeout risk if processing capacity is not addressed.

### 4.2. Understanding Connection and Stream Limits

```mermaid
flowchart TD
    A[CqlSession] --> B[Pool: Node A]
    A --> C[Pool: Node B]
    B --> D[Connection 1]
    B --> E[Connection 2 if configured to open more]
    D --> F[Stream #1: in-flight]
    D --> G[Stream #2: in-flight]
    D --> H[Other streams: available]
    C --> I[Connection to Node B]
```

For a given node, you can approximate:

```text
stream_occupancy ~= in_flight / (in_flight + available_streams)
```

Compute only when the denominator is positive. The value is an **approximate indicator**, because gauge definitions and connection open/close states depend on the Driver; do not interpret it as a guaranteed capacity metric. When available streams remain very low while rejections/timeouts increase, inspect pools, request concurrency, and node response speed. When plenty of streams are available yet p99 is high, prioritize checking queries, hot partitions, network, GC, and the Cassandra server.

### 4.3. Why Connection Count Is Not "Connection Utilization"

Suppose a node has `1` open connection with `150` in-flight requests and `1000` available streams remaining. You cannot conclude the pool is "100% utilized" just because **1/1 connection** is open. Conversely, a pool with `2` connections and very few requests yet high latency may be caused by a query reading too much data. Use **open connections + in-flight + available streams + latency + errors** together.

## 5. Observing the Cassandra Server to Find Root Causes

Client metrics tell you **what the application sees**; server metrics help locate causes inside the cluster. Combine them with your Cassandra monitoring setup (JMX exporter, distribution-appropriate metric endpoints, Prometheus/Grafana, or managed cluster tooling).

| Server metric or operational signal | When unusually high, examine |
| --- | --- |
| Coordinator read/write latency and latency distribution | Request processing bottlenecks, slow replicas, or consistency level impact |
| Request timeouts, failures, unavailable, dropped messages | Overload, disconnects, replica failures, or misconfiguration |
| Pending tasks/queues of Cassandra executors/stages | Backlogged work on the server |
| CPU, heap, GC pauses, disk I/O, and network | Node resource constraints |
| Compaction backlog, SSTables, tombstone scans | Data/TTL/delete patterns that increase read and background costs |
| Partition size, hot partitions, read amplification | Table design and partition key mismatched with queries |
| Server-side thread/connection metrics | Connection intake and load, which may differ from Driver pool connection counts |

For example, an API using `CassandraRepository` reads from the `events_by_user` table. Latency spikes for a subset of users while `pool.available-streams` remains plentiful. Investigating the partition key reveals a very large partition, many tombstones from TTLs, or a query returning too many rows. In that case, the fix involves **query design, bounding result counts, partitioning/bucketing, and paging**, not merely increasing pool size.

Remember that metrics and JMX bean names depend on Cassandra version/distribution. Confirm units (µs, ms, ns), metric types, and node/cluster scope before combining charts from multiple sources.

## 6. Dashboards: Combining Latency, Errors, Queues, and Connections

A minimal dashboard should break down by **environment, service instance, operation, and node/datacenter connectivity** where supported; never add `partition_key`, user IDs, or full CQL statements as tags due to cardinality and data exposure risks.

| Dashboard panel | Charts to include | Operational question |
| --- | --- | --- |
| Traffic | API requests/sec, service operations/sec, Driver CQL/sec | Is load rising, or are requests amplified by retries/paging? |
| Latency | p50/p95/p99 by operation and read/write | Is slowness widespread or only tail latency? |
| Errors | Total error rate, timeout, unavailable, overloaded, connection errors | Where are errors occurring, and since when? |
| Pending | App/throttler queue depth and wait time, rejected count | Is the system building a request backlog? |
| Connections | Open connections, in-flight, available streams per node | Is any node/pool near its limit? |
| Server health | Read/write latency, dropped messages, GC, compaction, CPU, disk | Does the server explain client-side symptoms? |

### 6.1. PromQL for the Custom Timer in Section 3

The following examples apply **when Prometheus histograms are enabled** for `app.cassandra.operation.duration`. Series names follow typical Micrometer export conventions; verify the actual names via scraping.

**Operations/sec by outcome:**

```promql
sum by (operation, outcome) (
  rate(app_cassandra_operation_duration_seconds_count[5m])
)
```

**Error rate by operation (0 to 1):**

```promql
sum by (operation) (
  rate(app_cassandra_operation_duration_seconds_count{outcome="error"}[5m])
)
/
sum by (operation) (
  rate(app_cassandra_operation_duration_seconds_count[5m])
)
```

During periods with no traffic, the denominator may be absent or 0; dashboards should show "no data" rather than interpreting it as a 0% error rate. If the system has multiple outcomes, intentionally decide whether `not_found` belongs in the denominator per your agreed SLI.

**p95 operation latency, by operation:**

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(app_cassandra_operation_duration_seconds_bucket[5m])
  )
)
```

**Error rate by category:**

```promql
sum by (operation, category) (
  rate(app_cassandra_operation_errors_total[5m])
)
```

These expressions use the metric names defined in the service example. For Driver 4.x, Prometheus names for metrics such as `pool.in-flight`, `throttling.queue-size`, or `cql-requests` must be **read from the running registry** before writing concrete PromQL queries. Do not perform arithmetic across metrics that do not share the same unit, scope, node tags, or time interval.

### 6.2. Choosing Alerts Based on SLOs and Sustained States

The illustrative thresholds below are **not universal Cassandra standards**:

| Signal | Example condition to evaluate | Response direction |
| --- | --- | --- |
| p95 service operation exceeds SLO | p95 `> 250 ms` continuously for `10 minutes` with sufficient traffic | Compare CQL timers, retries, and server latency |
| Error rate exceeds budget | Infrastructure errors `> 1%` for `5–10 minutes` | Classify timeout/unavailable/overload |
| Queue grows continuously | Queue depth rising continuously alongside latency and timeouts | Shed load, limit concurrency, check throughput |
| Stream availability very low | Low `available-streams` alongside high `in-flight` and errors/rejections | Check node/pool, request latency, and concurrency limits |
| Per-node skew | One node has significantly higher timeouts/p99 than others | Inspect the node, GC, network, hotspots, and topology |

Alerts should be evaluated over a **sufficiently long window**, include minimum traffic conditions, and have severity based on user impact. A queue depth spike during a brief traffic burst is not necessarily an incident; a **sustained** queue growth while completion rate is low is cause for alarm.

## 7. Diagnosing by Combining All Four Metric Types

| Observed pattern | Causes to inspect | Verification steps |
| --- | --- | --- |
| High API latency, low CQL operation latency | Thread waiting, mapping, serialization, app CPU, multi-step processing | Trace from HTTP to repository, executor wait times, and app steps |
| High operation latency, low server latency | Retries, network, Driver queue/throttler, connection/routing | Check retry counts, client timeouts, queues, and selected nodes |
| High p99, high in-flight, low available streams | Client concurrency pressuring node/pool | Compare request rate, latency, errors, and pool limits |
| High app queue but low Driver in-flight | Executor/semaphore/backpressure upstream of Driver | Measure queue wait time and worker thread utilization |
| Stable open connections, plenty of available streams, high server latency | Query/partition, tombstones, GC, disk, or replicas | Inspect execution plan, query-driven table design, server metrics |
| Write timeouts rising while API errors drop after retries | Write outcome may be indeterminate; retries may mask underlying errors | Check idempotency, actual CQL attempt counts, and data state |
| Only one node shows rising in-flight and p99 | Load balancing, topology, slow node, hotspot | Compare per-node metrics, network, GC, and replica state |

### Example Investigation: Read Incident by Partition Key

Suppose `OrderRepository.findByCustomerId(...)` reads multiple rows in a partition:

1. The dashboard shows `p95` jumped from `80 ms` to `900 ms` after traffic doubled.
2. Timeout rates also rose; `pool.in-flight` on some nodes increased, while `available-streams` is not exhausted.
3. Cassandra servers report increased read latency and bytes/rows scanned.
4. Reviewing the query shows the partition by `customer_id` has grown large, while the API does not bound result count or use proper paging.
5. Potential remedies include **time-bucketing data, querying by partition key + clustering key, and using appropriate page sizes/limits**, after re-evaluating access requirements.

Key point: connection metrics are only one piece of the puzzle. In this case, increasing connections does not directly fix reading an oversized partition.

## 8. Controlling Metric Overhead and Accuracy

### 8.1. Avoid Unbounded Label Cardinality

**Good tags:** fixed operation name, operation kind `read`/`write`, outcome, exception category, environment, service name, and normalized node identity from the monitoring system.

**Tags to avoid:** customer ID, `orderId`, raw CQL with bind values, full stack traces, request IDs, specific partition keys. These create millions of time series and can leak sensitive data. Use properly access-controlled traces/logs to look up a specific request instead of stuffing identifiers into Prometheus labels.

### 8.2. Align Measurement Boundaries and Units

| Check | What goes wrong if incorrect |
| --- | --- |
| Service timer stops after query completion | Measures `Mono` assembly time rather than reactive CQL execution |
| Microseconds, milliseconds, nanoseconds converted accurately | CQL `WRITETIME` or timers display off by factors of thousands/millions |
| Histogram buckets cover the SLO region | Derived p95 is unhelpful or has poor resolution |
| Counter increments once per measured event | Double counting from retries and nested instrumentation |
| Same time window and scope when comparing metrics | Comparing one instance to the whole cluster, or 1-minute to 15-minute rates |
| Stable metrics scraping without missing samples | False alerts when exporter loses connectivity |

Do not use `Timer.mean()` or "average of latencies" in place of p95/p99. To calculate throughput and error rates, use **counter/timer count** as a rate over the same window. For in-flight/queue gauges, use instantaneous values and trends; never apply `rate()` to a gauge as if it were a counter.

### 8.3. Metrics, Logs, and Traces Complement Each Other

- **Metrics** answer "how widespread is the issue, when did it start, and which operations/nodes are affected?".
- **Logs** provide error causes, retry decisions, timeouts, and details filtered of sensitive data.
- **Traces** show how many repository calls one execution makes, how long it waits in each span, and whether retries occur.

Do not enable unbounded logging of every CQL statement with bind values in production. When needed for diagnosis, enable bounded/sampled logging and mask sensitive fields. Tracing also requires appropriate sampling and retention policies, especially for applications with high CQL request volume.

## 9. Operational Workflow When Latency, Errors, or Queues Spike

```mermaid
flowchart TD
    A[Alert: p95 or error rate rises] --> B{Traffic and sample count reliable?}
    B -- No --> C[Check scrape, metrics, and measurement window]
    B -- Yes --> D[Compare service operation and Driver CQL latency]
    D --> E{Latency rises before reaching Driver?}
    E -- Yes --> F[Check app queue, threads, backpressure, mapping]
    E -- No --> G[Check Driver queue, in-flight, available streams]
    G --> H{Pool/queue saturated?}
    H -- Yes --> I[Check concurrency, retries, throttling, and load distribution]
    H -- No --> J[Check server latency, timeouts, replicas, partitions]
    I --> K[Shed load/limit retries; test controlled improvements]
    J --> L[Optimize queries, schema, paging, or address node issues]
    F --> M[Resolve application wait point]
```

A concise runbook can follow this order:

1. **Confirm impact:** which API/operation is slow, error rate, and start time; compare against SLO and traffic.
2. **Isolate layers:** service timer vs. Driver timer and server-side read/write latency.
3. **Inspect queues:** are app queues, throttler queues, node in-flight, and available streams rising/falling together?
4. **Classify errors:** read timeout, write timeout, unavailable, overloaded, connection; check for retry amplification.
5. **Drill down to root cause:** query pattern/partition key, large data volumes, tombstones, paging, consistency level, GC, disk, network, topology, or concurrency settings.
6. **Recover safely:** throttle traffic, curb retries, temporarily restrict expensive operations, and adjust code/schema based on impact; re-verify latency, errors, queues, and stream availability after changes.

In particular, on write timeout errors, **do not blindly replay all writes** to "boost success": Cassandra may already have applied the mutation. Determine idempotency and business state before retrying.

## 10. Guided Hands-On Exercises

### Exercise A — Dashboard for a Read Operation

1. In a Spring Boot application using `CassandraRepository`, add the `app.cassandra.operation.duration` timer as shown in the example and enable Actuator/Prometheus.
2. Call `findById` multiple times with both existing and non-existing keys.
3. Inspect operation counts by `outcome`, p95, and mean latency over an appropriate window.
4. Intentionally trigger controlled failures in a test environment; verify `app.cassandra.operation.errors` increments exactly once per error at the measured boundary.
5. Verify that metrics do not contain partition keys, order IDs, or query parameters.

### Exercise B — Observing Queues and Pools

1. Enable Driver metrics appropriate for your version and confirm which series actually appear in the registry.
2. Run a test workload with bounded concurrency; observe `pool.in-flight`, `pool.available-streams`, and `pool.open-connections` per node.
3. If the application has its own queue, instrument queue depth there; if using a queuing Driver throttler, add `throttling.queue-size`.
4. Increase load in a controlled manner and record when p95 rises, queues begin building up, and client timeouts or rejections appear.
5. Reduce load and verify queues drain, in-flight drops, and latency returns to normal. Never run saturation load tests on a production cluster.

### Exercise C — Distinguishing Root Causes

Given three scenarios: **(a)** app queue rises while pool is idle, **(b)** pool in-flight is high with low available streams, **(c)** pool is idle while server read latency rises. Propose the next metric to check, a root-cause hypothesis, and a verification action. This builds the habit of **moving from symptoms to hypotheses**, rather than always increasing connections or timeouts.

## 11. Self-Check Questions

1. Why can API p95 and Driver `cql-requests` p95 differ significantly?
2. How do **in-flight** requests differ from **queued** requests? Where do you measure each?
3. Why does `pool.open-connections = 1` not mean the node can only serve one CQL request at a time?
4. When plenty of available streams remain yet p99 rises, what should you check before increasing pool size?
5. Why is `Optional.empty()` from a repository usually not counted as an infrastructure error?
6. Why can heavy application retries cause CQL request volume to grow faster than HTTP request volume?
7. To compute p95 across multiple instances, why should you merge histograms instead of averaging individual p95 values?
8. Should `customer_id`, partition keys, or raw CQL be put into Prometheus labels? Why?
9. When Cassandra returns `WriteTimeoutException`, does a "write failed" metric prove the mutation was not applied?
10. When `throttling.queue-size` is 0, can you be certain the application has no other queues?

**Key takeaway:** Effective Cassandra observability means measuring **the right layer, the right unit, and the right boundaries**. Combine latency and errors with **queued**, **in-flight**, **available streams**, and server metrics to pinpoint where pressure originates. Raw connection numbers alone do not explain everything; you usually also need to examine query design, partition keys, paging, consistency levels, and retry behavior.
