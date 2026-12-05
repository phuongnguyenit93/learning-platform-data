# Request Tracking, Query Tracing, and Diagnostic Logging

An API using **Spring Data Cassandra** may call `CassandraRepository`, `CassandraTemplate`, or `CqlSession` and receive a timeout error. With only a log line saying `Query timed out`, operations teams struggle to tell which user's request failed, which business operation owned the CQL statement, which coordinator handled it, and whether the delay occurred in the application layer, the Java Driver, or the Cassandra cluster. **Request tracking, query tracing, and diagnostic logging** connect these signals into a verifiable chain of events.

This lesson belongs to the **Observability and Operations** chapter of `SPRING_DATA_CASSANDRA`. The focus is tracking requests across the application–driver–Cassandra layers, diagnosing queries by **partition key**, consistency level, paging, and cluster resources, while avoiding turning observability itself into a source of overload or sensitive data leaks.

## 1. Distinguishing Three Observability Mechanisms

| Mechanism | Observed from where? | Questions it answers | Limitations |
| --- | --- | --- | --- |
| **Application correlation / distributed tracing** | Spring API, services, and related calls | Which business request invoked which Cassandra operation, and how long did it take across services? | Does not automatically show coordinator/replica internals unless those layers are instrumented. |
| **Java Driver request tracking** | Cassandra client side, at `CqlSession` | How did a CQL statement end (success/error), what latency did the client observe, and what execution/routing metadata is available? | Does not independently explain every internal execution step inside replicas. |
| **Cassandra server-side query tracing** | Coordinator and replicas in the Cassandra cluster | Which internal operations occurred for a **traced request**? | Incurs overhead and covers only traced requests; does not replace end-to-end tracing. |
| **Diagnostic logging and metrics** | Application, driver, Cassandra nodes | Error/latency distributions over time, CPU/I/O shifts, anomalous events | Isolated logs lack context without correlation IDs, stable labels, and synchronized timestamps. |

Concepts that share the word *trace* **do not share the same identifier**. An API `requestId`, an observability `traceId` (such as from OpenTelemetry), and a `tracingId` returned by Cassandra when query tracing is enabled serve different layers. To link them, you must **explicitly record their relationship** at request handling time.

## 2. Request Flow Through Spring Data Cassandra

```mermaid
sequenceDiagram
    participant Client as Client / Gateway
    participant API as Spring API
    participant Repo as Repository / Template
    participant Driver as Cassandra Java Driver
    participant C as Coordinator
    participant R as Replica
    Client->>API: GET /customers/{id}/orders
    Note over API: Generate / accept requestId, traceId
    API->>Repo: findOrders(customerId)
    Repo->>Driver: CQL statement
    Driver->>C: Send CQL over connection
    C->>R: Read data at consistency level
    R-->>C: Result / error
    C-->>Driver: Response + tracing ID if tracing enabled
    Note over Driver: Request tracking + metrics + ExecutionInfo
    Driver-->>Repo: Rows / error
    Repo-->>API: Entity / exception
    Note over API: Log requestId, operation, latency, outcome
    API-->>Client: Response
```

Within an API, a single repository call may trigger multiple page requests. Retries or speculative execution can generate additional CQL dispatches to another coordinator. Therefore:

- **One HTTP request** does not necessarily equal **one CQL request**.
- **One driver call** does not guarantee only **one network dispatch** under all configurations.
- API `p95` and driver `p95` measure **two different time scopes**; do not add or compare them as the same measurement.
- `ResultSet.getExecutionInfo()` reflects execution metadata for the corresponding execution/result portion; when consuming multiple pages, inspect the metadata of **each fetch** rather than assuming the first page represents the entire query.

## 3. Standardizing Tracked Fields

To compare requests meaningfully, define a consistent set of fields for logs and dashboards:

| Field | Example | Purpose |
| --- | --- | --- |
| `request_id` | UUID of an API invocation | Correlate application logs for the same request. |
| `trace_id` / `span_id` | ID assigned by the distributed tracing system | Trace execution across multiple services/spans. |
| `cassandra_tracing_id` | UUID returned when server-side tracing is enabled | Look up `system_traces` for a specific CQL request. |
| `operation` | `orders.find_page_by_customer` | **Stable** operation name independent of actual parameters. |
| `table` / `query_shape` | `orders_by_customer` / `by_partition_key` | Isolate table design and query patterns. |
| `consistency` | `LOCAL_QUORUM` | Understand replica requirements and evaluate latency appropriately. |
| `page_size` | `50` | Distinguish small-page reads from multi-row scans. |
| `latency_ms` | `83` | Latency from a defined measurement point in app/driver. |
| `coordinator` | Host from `ExecutionInfo` | See which node handled the request; log when needed. |
| `outcome` / `error_type` | `success` / `ReadTimeoutException` | Analyze error rates and failure categories. |

Record only fields that are **actually available**; do not guess the coordinator or retry count if the measurement layer does not provide them. When logging user/customer IDs is necessary to investigate a specific case, apply appropriate data protection and access restrictions. For metrics, avoid putting UUIDs, user IDs, IP addresses, CQL containing real values, or free-form exception messages into **tags/labels**, as doing so drives up cardinality rapidly.

## 4. Attaching `requestId` to Spring Application Logs

In a Spring MVC application, you can generate a correlation ID at the HTTP boundary and place it into **MDC** (Mapped Diagnostic Context) so logs emitted on the same thread share the same `requestId`.

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class RequestIdFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain chain)
            throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        MDC.put("requestId", requestId);
        response.setHeader("X-Request-Id", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
```

The example above intentionally generates a UUID to avoid blindly trusting a client-supplied header. If the system accepts `X-Request-Id` from a trusted gateway, validate length/format and trust boundaries before accepting it. A Logback layout can include `%X{requestId}`:

```text
2026-11-25T08:10:21Z INFO requestId=... operation=orders.find_page_by_customer latencyMs=82 outcome=success
```

**Limitations:** MDC relies on thread-local context. With `@Async`, `CompletableFuture`, Reactor, and `ReactiveCassandraTemplate`, threads can switch. Use your platform's context propagation mechanisms (such as Reactor Context / Micrometer Context Propagation) and test `requestId` propagation; do not assume MDC automatically crosses reactive chains. In Spring Boot with Micrometer Tracing/OpenTelemetry, prefer the system's configured trace/span context generation and propagation rather than inventing a separate disconnected distributed trace ID.

## 5. Request Tracking from the Cassandra Java Driver

In Java Driver 4.x, client-side observability can use the **`RequestTracker` SPI**, logging/metrics mechanisms, and `ExecutionInfo`. Depending on version and configuration, a request tracker receives callbacks when a request succeeds or fails, along with latency and execution metadata. This is useful when aggregating queries by `operation`, consistency, success/error, and latency distribution directly at the driver layer.

Spring Data Cassandra does not require application code to build a separate `CqlSession` per repository. Typically the framework uses a managed session; request tracking configuration must be applied to **the exact session** that `Repository`/`CassandraTemplate` actually uses, otherwise collected metrics/logs will miss most traffic.

When implementing, verify the capabilities of the **exact Java Driver version** in your project:

1. How to register a `RequestTracker` with the session or driver configuration.
2. Which metadata is supplied on success and on failure; for instance, chosen coordinator, warnings, and retries/speculative execution.
3. Which metrics already exist and which need to be added; avoid creating two duplicate histograms with different tags.
4. Logger safety: by default log only **operation name**, statement type, and necessary technical details; do not log bound parameters or full returned rows.

`RequestTracker` observes **client-side calls**. It is not proof that a mutation executed only once in the cluster; timeouts or retries can leave outcomes uncertain. For non-idempotent writes such as counter increments, design retries and deduplication separately.

### Example: Retrieving Metadata via `ExecutionInfo`

To see the metadata available for the driver to record, the following code runs a paginated read query and logs the first page result. Tracing is controlled by the `traceSampled` parameter so **not every request is traced**:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ExecutionInfo;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrderQueryProbe {
    private static final Logger log = LoggerFactory.getLogger(OrderQueryProbe.class);
    private final CqlSession session;

    public OrderQueryProbe(CqlSession session) {
        this.session = session;
    }

    public void readFirstPage(UUID customerId, boolean traceSampled) {
        SimpleStatement statement = SimpleStatement.builder("""
                SELECT order_id, created_at, status
                FROM orders_by_customer
                WHERE customer_id = ?
                """)
            .addPositionalValue(customerId)
            .setPageSize(50)
            .setIdempotent(true)
            .setTracing(traceSampled)
            .build();

        long started = System.nanoTime();
        try {
            ResultSet rs = session.execute(statement);
            ExecutionInfo info = rs.getExecutionInfo();
            // The example aims to measure time to receive the first page result and metadata.
            long elapsedMs = (System.nanoTime() - started) / 1_000_000;

            log.info("cassandra_query operation={} outcome={} latencyMs={} " +
                     "coordinator={} tracingId={} warnings={}",
                     "orders.find_page_by_customer", "success", elapsedMs,
                     info.getQueriedHost(), info.getTracingId(),
                     info.getWarnings().size());
        } catch (RuntimeException ex) {
            long elapsedMs = (System.nanoTime() - started) / 1_000_000;
            log.warn("cassandra_query operation={} outcome={} latencyMs={} errorType={}",
                     "orders.find_page_by_customer", "failure", elapsedMs,
                     ex.getClass().getSimpleName());
            throw ex;
        }
    }
}
```

The snippet illustrates **Java Driver 4.x** and a `CqlSession` with an appropriate default keyspace. A synchronous `ResultSet` fetches the first page when `session.execute` runs; if you subsequently iterate over rows and later pages, consumption and page-fetching times will differ. To set an SLO for **returning 50 records to a user**, measure row reading, mapping, and API serialization as well—do not rely solely on `elapsedMs` in this example to claim end-to-end latency is met.

`getTracingId()` is typically only useful when tracing is enabled on the statement and the server returns an ID. The value may be absent; operational code must handle missing IDs. Limit per-request INFO logging to investigation windows or selective sampling: logging INFO for every CQL statement at high traffic can cause heavy log I/O.

## 6. Cassandra Server-Side Query Tracing

**Server-side query tracing** records CQL execution steps on the coordinator and replicas. Trace data is written by Cassandra into `system_traces` tables, typically with brief write/visibility delay and bounded retention. This is an analysis tool for **specific requests**, not a mechanism for continuously capturing all queries.

### Option 1: Temporarily Enable Tracing in `cqlsh`

```sql
TRACING ON;

SELECT order_id, created_at, status
FROM test_orders.orders_by_customer
WHERE customer_id = 2b06b38a-3d2c-4aad-93c2-95bd8bac960b;

TRACING OFF;
```

`cqlsh` displays the trace session ID and events if available. `TRACING ON` applies to that `cqlsh` session; it does not change defaults for the Spring application. Keyspace, table, and UUID values in the example are illustrative; replace them with your actual test schema and data.

### Option 2: Enable Tracing for a Statement in the Java Driver

```java
SimpleStatement traced = SimpleStatement.builder("""
        SELECT order_id FROM orders_by_customer
        WHERE customer_id = ?
        """)
    .addPositionalValue(customerId)
    .setTracing(true)
    .setIdempotent(true)
    .build();

ResultSet result = session.execute(traced);
UUID cassandraTracingId = result.getExecutionInfo().getTracingId();
```

During debugging, record `cassandraTracingId` alongside the application `requestId`/`traceId` to connect client-side and server-side behavior. Enabling tracing on writes requires weighing overhead and sensitivity; **do not re-run a risky write command just to obtain a trace**, especially counters, list appends, or operations with side effects outside Cassandra.

### Reading Events in `system_traces`

```sql
-- Replace UUID with the actual tracing ID received.
SELECT session_id, coordinator, duration, started_at
FROM system_traces.sessions
WHERE session_id = 8f1a4b39-68d9-47a4-aafc-2fe11b919c15;

SELECT event_id, activity, source, source_elapsed, thread
FROM system_traces.events
WHERE session_id = 8f1a4b39-68d9-47a4-aafc-2fe11b919c15;
```

Because trace metadata may be written **asynchronously**, the first queries might not immediately show all events. If needed, pause briefly and retry with a bounded limit; avoid tight polling loops against `system_traces`. Verify exact table/column names and TTL policies against your running Cassandra version. Use query tracing strictly for targeted investigation; do not treat `system_traces` as a long-term observability store.

### How to Read a Trace

| Clue in the trace | Hypothesis to investigate next |
| --- | --- |
| Coordinator waits long for replica responses | Replica latency, network, consistency level, GC, or I/O on the target node. |
| Many read activities for a small request | Overly wide partition, SSTable reads, tombstones, suboptimal table or query design. |
| Unusual replica cost on a single node | Hot partition, disk bottleneck, or load imbalance across nodes. |
| Total time in Cassandra is small yet API is slow | Client-side driver/network, multiple CQL calls, mapping/serialization, or application thread pool. |
| Trace missing / some events absent | Tracing was not enabled, events not yet flushed, or trace TTL expired. |

A trace is **diagnostic evidence**, not proof of root cause from a single sample. Compare it with metrics from the same timeframe and inspect multiple representative requests before drawing conclusions.

## 7. Safe and Structured Diagnostic Logging

Good logs answer four questions: **which request**, **which operation**, **how long it took**, and **where it failed**. Use fixed event/operation names and JSON structured logging or a consistent pattern so log analytics systems can filter and group accurately.

Illustrative log example (ID, timestamp, and host are dummy values):

```json
{
  "time": "2026-11-25T08:12:31Z",
  "level": "WARN",
  "service": "order-api",
  "request_id": "71e68354-eec9-473a-876d-8796c988090a",
  "trace_id": "d302adf5fa984586a11e393ac2b4e415",
  "operation": "orders.find_page_by_customer",
  "table": "orders_by_customer",
  "consistency": "LOCAL_QUORUM",
  "page_size": 50,
  "elapsed_ms": 410,
  "outcome": "timeout",
  "error_type": "ReadTimeoutException",
  "cassandra_tracing_id": null
}
```

Here `cassandra_tracing_id` is `null` because Cassandra query tracing was not enabled for this request; never fabricate it from an OpenTelemetry trace ID. Timeouts can happen **without knowing for sure** how far the prior request progressed; exercise particular caution when retrying write operations.

**Do not log by default:**

- Passwords, tokens, connection secrets, row contents, or full entity objects.
- Bound values containing personal data or sensitive business information; keep only the **query shape**/operation name.
- Uncontrolled raw CQL if statements contain embedded real data literals.
- Repeated stack traces for every timeout during overload; use sampling/rate limiting with a few full samples for investigation.

Set log levels as needed: `INFO` for essential service events, `WARN`/`ERROR` for actionable anomalies, and `DEBUG` only within a bounded window, logger scope, and appropriate environment. You may temporarily raise log levels on Cassandra Java Driver packages, but verify **what data the running driver version's logger emits** before enabling it in production. Enabling `DEBUG` across the entire driver or tracing every query can cost more in CPU/log volume than the diagnostic benefit.

## 8. Combining Metrics, Logs, and Traces to Find Root Causes

The three signal types play distinct roles:

| Signal | Example | Usage |
| --- | --- | --- |
| **Metrics** | Read `p95` jumps from 70 ms to 450 ms; timeout rate rises | Detect scope, onset time, and magnitude of anomalies. |
| **Logs** | `request_id`, `operation`, error, coordinator when available | Locate specific affected requests and operations. |
| **Traces** | Application spans linked with Cassandra tracing ID via logs | Understand which layer spent time and which server activity had trouble. |

With Spring Boot, Micrometer can record a `Timer` by **normalized** operation, outcome, and exception class. New custom metrics should fill concrete observability gaps and avoid double-counting what Actuator or driver metrics already provide. Keep metric cardinality low, for example:

```text
cassandra_operation_duration_seconds{operation="orders.find_page_by_customer",outcome="success"}
cassandra_operation_duration_seconds{operation="orders.find_page_by_customer",outcome="timeout"}
```

These are **illustrative names/labels**, not default metric names emitted by every version of Spring Data Cassandra. Check your instrumentation, Prometheus/OpenTelemetry backend, and metric naming rules in your actual system.

On Cassandra nodes, correlate with CPU, memory/GC pauses, disk I/O, read/write latency, pending tasks, compaction backlog, tombstone scans, per-node request distribution, and connection state. You cannot conclude Cassandra is slow solely from an application timeout log; the cause may be client-side queuing, thread blocking, network issues, or misconfigured timeouts.

## 9. Investigation Workflow for Slow Requests or Timeouts

Suppose an API listing customer orders starts seeing frequent timeouts after a deployment. You can proceed in this order:

1. **Pin down timeline and scope.** Identify when errors began, application version, affected endpoints, timeout rate, and `p95/p99`. Check whether errors affect all queries or only one operation.
2. **Pull sample requests via `request_id` or `trace_id`.** Locate matching API, service, and Cassandra call logs; determine CQL call count, page count, consistency, and exception type. Never rely solely on one final log line.
3. **Compare latency across layers.** If the API takes 900 ms while CQL time records 60 ms, investigate mapping/serialization, thread waiting, or other calls. If driver latency rises alongside timeouts, broaden investigation to network/coordinators/replicas.
4. **Inspect query shape and schema.** Does the CQL include the full partition key? Are there secondary indexes/`ALLOW FILTERING`, hot partitions, unbounded pagination, or excessive bytes loaded? A `Repository` method name does not guarantee a Cassandra-friendly query if mapping is wrong.
5. **Cross-check per-node metrics.** Examine CPU, GC, disk latency, compaction, tombstone scans, pending tasks, skew, and topology changes in the same timeframe.
6. **Capture Cassandra query traces selectively.** Enable tracing for a representative **idempotent read query** in a controlled environment or at a very small sampling rate where permitted. Record `cassandra_tracing_id` and query `system_traces`; avoid tracing every request while the cluster is overloaded.
7. **Form a hypothesis and validate.** For instance: one customer's partition grew too large, driving up SSTable reads. Test adjusting the query/page size, changing partition design, or reducing scanned data in a test environment; re-compare SLIs and cluster metrics.
8. **Document operational findings.** Record the query shape, verified root cause, fix, consistency impact, and load test results. Do not treat raising timeouts or enabling blanket retries as fixing the root cause.

### Quick Analysis of Two Scenarios

**Scenario A — `p99` rises while Cassandra read latency does not:** examine Cassandra command count per API call (N+1 calls), pagination fetching many pages, blocking threads, serialization, and contention in the Spring layer. Do not tune compaction just because an endpoint is slow.

**Scenario B — timeouts cluster around only a few partitions:** analyze partition key, partition size, concurrent reads on the same key, tombstones, and load skew across nodes. Changing the partition key/bucketing may be a better fix than increasing connection pools or Java Driver threads.

## 10. Observability Overhead, Sampling, and Security

Observability carries real costs: logs create I/O and storage expense; high-cardinality metrics consume memory; server-side tracing adds work for coordinators/replicas; collecting every span can overload collectors. A practical strategy:

| Signal | Recommended usage |
| --- | --- |
| Latency/count/error metrics per operation | Collect continuously; bounded tags and appropriate histograms. |
| Anomaly logs with correlation ID | Log failures/timeouts clearly; sample or rate-limit repetitive logs during major error storms. |
| Detailed per-request diagnostic logs | Enable during investigation windows for selected requests/operations. |
| Distributed tracing in application | Sample appropriately for traffic; prioritize error/slow requests if supported by the stack. |
| Cassandra server query tracing | Enable only for specific requests or a tiny sample; disable promptly once evidence is gathered. |

Correlation IDs can appear across logs in multiple systems; apply retention policies, log access controls, transport encryption, and sensitive data stripping. Never put `request_id`, `customer_id`, or `cassandra_tracing_id` as Prometheus labels; they belong as **log/trace attributes** with restricted access rather than metric tags.

In Spring WebFlux/`ReactiveCassandraTemplate`, pay attention to **asynchronous** pipelines, cancellation, and context propagation. Distinguish `Mono`/`Flux` assembly time from **subscription and row consumption time**; measuring only publisher creation scarcely reflects actual CQL execution.

## 11. Common Mistakes When Implementing Observability

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Merging `requestId`, OpenTelemetry `traceId`, and Cassandra `tracingId` into one | Cannot query server traces accurately or mis-correlates events | Store fields separately; link only when real values exist. |
| Running `TRACING ON` in `cqlsh` expecting all `Repository` calls to be traced | Tracing only applies to that session/command | Enable sampled tracing on the actual statements under investigation. |
| Logging raw CQL with bound values or printing entire entities | Sensitive data leaks, bloated logs | Log operation/query shape, redact, and restrict access. |
| Putting UUIDs/user IDs in metric tags | Cardinality explosion, higher cost and metric backend latency | Use low-cardinality tags; put IDs in logs/traces. |
| Only reading ERROR logs when `p99` rises | Misses successful requests that are very slow | Combine histograms, per-operation latency, and sampled traces. |
| Assuming a timeout means no mutation occurred | Risky retries creating duplicate side effects | Use idempotency keys, check state, review retry policies. |
| Measuring only `execute()` when the API reads multiple pages | Misses page-fetching and mapping time | Measure individual pages and full result consumption time. |
| Losing MDC across Reactor/async boundaries | Logs missing request IDs | Verify context propagation in the actual runtime environment. |
| Enabling blanket debug/tracing while cluster is overloaded | Adds I/O, CPU, and log volume | Enable selectively with time bounds and monitor overhead. |
| Forgetting to correlate traces with node metrics | Misblaming CQL/driver | Compare sample requests against CPU, GC, disk, and pending compaction in the same window. |

## 12. Operational Checklist

- [ ] Application generates/propagates a request correlation ID and, if needed, distributed trace/span IDs properly across async/reactive boundaries.
- [ ] Every critical Cassandra access path has a stable `operation` name and distinguishes `Repository`, `CassandraTemplate`, or specific CQL during investigation.
- [ ] Metrics expose `p50/p95/p99` latency, request volume, timeout/error rate, and actual query volume; metric tags have low cardinality.
- [ ] Driver request tracking/metrics are enabled on **the exact session Spring uses**; version-specific APIs are verified.
- [ ] Error logs include timestamp, operation, outcome, exception type, and request ID; secrets and bound values are masked or omitted.
- [ ] A controlled mechanism exists to enable Cassandra query tracing selectively, capture `cassandra_tracing_id`, inspect `system_traces`, and turn tracing off afterward.
- [ ] Dashboards correlate application/driver metrics with per-node Cassandra metrics, especially CPU, I/O, GC, tombstones, and compaction.
- [ ] For paging, measurements cover the first page, subsequent pages, and full stream; for reactive, measurements cover subscription through consumption.
- [ ] Timeout investigation runbooks do not assume write operations failed to apply and do not enable blind retries.
- [ ] Sampling, retention, log access policies, and observability overhead controls are in place.

**Key takeaway:** to diagnose a Cassandra query, first identify the relevant **business request** and **CQL operation**, then correlate Java Driver latency/logs with coordinator/replica metrics. Reserve **server-side query tracing** for selective requests and record `cassandra_tracing_id` accurately. Combining these signals is far more effective than a massive DEBUG log archive lacking correlation IDs, query shapes, and resource context.
