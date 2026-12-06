# Slow Query Logging with Sensitive Data Limits

## 1. Objectives and Context

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Slow queries can stem from missing indexes, reading too much data, hot partitions, exploding graph traversals, connection waits, replica lag, network congestion, or resource contention. To optimize effectively, operations teams need evidence of when slowness occurred, the operation type, severity, and which layer introduced the latency.

However, queries and parameters easily contain **emails, phone numbers, customer IDs, payment details, addresses, access tokens, session keys, document fields, or graph relationship data**. Logging them verbatim for investigation creates a duplicate store of sensitive data inside the logging system, which often has broader access permissions and a different retention lifecycle than the source database.

The **Operational Observability** topic sets this goal: **detect slow queries, localize root causes, and protect data across the entire collection, transport, storage, and log-querying pipeline**. Learners should be able to:

- Distinguish end-to-end request latency, driver call duration, pool wait time, and database execution time.
- Design structured slow-query events containing only allowed fields with bounded cardinality.
- Understand the diagnostic capabilities and security limitations of tools in MongoDB, Redis, Cassandra, and Neo4j.
- Combine metrics, traces, slow-query events, and server statistics without logging user parameters.
- Establish thresholds, sampling, retention policies, access controls, and time-bounded deep diagnostic procedures.

## 2. Which Layer Is "Slow"?

A data read operation passes through multiple stages:

~~~text
HTTP request / message consumer
          |
          v
Java service  -- waiting for thread or executor
          |
          v
Repository    -- waiting for connection / driver queue
          |
          v
Network       -- transmit and receive
          |
          v
Database      -- executing command, waiting on resources/replicas
          |
          v
Java driver   -- reading batches, decoding, mapping results
          |
          v
HTTP response
~~~

**Client operation latency** is the interval from when the application invokes the driver until the measured operation completes. **Server execution time** is recorded by the database according to its own semantics; it typically excludes Java connection waiting and full network round-trips. **API end-to-end latency** includes additional work such as authentication, business logic, result serialization, and downstream service calls.

For example, an API takes **510 ms**: 170 ms pool wait, 55 ms network, 95 ms server processing, 190 ms reading and decoding multiple batches. Looking only at the 95 ms server execution makes it easy to wrongly conclude the query is fine. Conversely, a slow API does not mean adding an index will help if most of the time is spent in a Java queue.

| Measurement Point | Scope | What Question Can It Answer? |
| --- | --- | --- |
| API latency | From request receipt to returning response | How long did the user wait? |
| Driver/client latency | From driver invocation to operation completion | How long did the data access layer take? |
| Pool acquisition duration | From requesting a connection to receiving it | Is there pool contention? |
| Server execution duration | Duration reported by the database for the command | Is the database executing slowly? |
| Cursor/stream consumption | From first page to finishing reading needed data | Is result consumption too large? |

Actual metric names depend on the driver and observability library. When comparing metrics, verify **start/end boundary definitions** and time units. Never sum the p95 of individual components and treat it as the overall request p95, because percentiles have different distributions and correlations.

### Slow Query Thresholds

A single fixed threshold for all operations creates noise. An indexed lookup by ID typically has a much tighter budget than an aggregation report or graph traversal. Set thresholds per stable **operation ID**, grounded in SLOs and baselines under target load.

| Example Operation | Illustrative Client Threshold | Notes |
| --- | ---: | --- |
| Read product by ID | 100 ms | Simple read, small result |
| Paginated order list | 250 ms | Includes sorting/filtering and pagination |
| Update order | 350 ms | May include transaction/replica wait |
| Background report | 2,000 ms | Different target from interactive API paths |

These are **practice parameters only**, not performance standards for every system. Redis `SLOWLOG` thresholds have different semantics and units than client-side slow thresholds; do not compare them directly without converting units and understanding the measurement boundary.

## 3. Data Exposure Risks in Observability Tools

| Source | Potentially Sensitive Content | Control Measure |
| --- | --- | --- |
| MongoDB filter/pipeline/command | Emails in filters, tokens in documents, aggregation stage values | Do not log raw BSON; use fixed operation IDs |
| Redis command arguments | Keys containing user IDs, SET values, session tokens | Do not log raw commands/keys/values; use logical operations |
| Cassandra CQL/bind values | Partition keys, account codes, SELECT/INSERT parameters | Disable parameter logging; do not log raw `BoundStatement` |
| Neo4j Cypher and parameters | Literals in queries, node properties, `UNWIND` lists | Do not log literals or parameters; use predefined query IDs |
| Error messages and stack traces | Query strings or partial data embedded in exceptions | Log allowed error types/codes; avoid automatically dumping full messages |
| Query plans, tracing, profiler | Query text, namespaces, values, and schema metadata | Restrict access; sanitize before sharing |
| Auto-instrumentation | HTTP queries, headers, statements, trace baggage | Verify encoder/exporter configuration and collector filters |
| Correlation IDs | User-supplied emails, account IDs, or session tokens | Use system-generated random IDs; never embed PII |

Notably, **hashing a value does not automatically make it safe**. Emails, phone numbers, or low-entropy IDs can still be guessed and correlated across logs. If identity correlation is needed for controlled investigations, store identifiers in a dedicated system with appropriate access controls and lifecycle; default slow-query logs do not need that field.

Some systems construct key, collection, tenant, or namespace names from user data. Therefore, even resource names must come from a **fixed logical allowlist**, rather than copying raw query strings or actual key names.

## 4. Minimal Slow-Query Log Schema

For investigating common issues, most cases require only these fields:

| Field | Example | Rule |
| --- | --- | --- |
| event | db_slow_operation | Fixed enum |
| service | order-api | From service config, not from request |
| datastore | mongodb / redis / cassandra / neo4j | Allowed enum |
| operation | inventory_find_by_sku | Code-defined functional ID |
| resource | inventory | Code-defined logical name |
| duration_ms | 184 | Measured value; bounded valid range |
| threshold_ms | 120 | Threshold used for detection |
| outcome | success / timeout / error / cancelled | Enum; do not log exception message |
| trace_id | Random ID if present | Never use email, userId, session token |
| sampled | true | Distinguish sampled logs |

Example JSON event **containing no parameters or result data**:

~~~json
{
  "event": "db_slow_operation",
  "service": "order-api",
  "datastore": "mongodb",
  "operation": "inventory_find_by_sku",
  "resource": "inventory",
  "duration_ms": 184,
  "threshold_ms": 120,
  "outcome": "success",
  "sampled": true
}
~~~

This schema enables aggregation by operation, spotting anomaly timestamps, and linking to metrics or traces. Details on affected customers should be investigated via an appropriately permissioned system, not broadcast into general logs.

**Field allowlists are safer than regex redaction.** Regex patterns removing fields named `password`, `phone`, or `token` fail to protect nested BSON, Cypher literals, escaped JSON, Redis keys, or values embedded in error messages. Keep an operation ID like `orders_list_by_status_v2` from code instead of hashing or storing raw query text.

~~~text
Java app / driver instrumentation
             |
     allowlist fields
     validate enums, sizes
             |
             v
Structured logger
             |
     sampling / rate limit
             |
             v
Collector (validate attributes, quotas)
             |
             v
Central log storage
       |          |
    access       retention,
    control      deletion, audit
       |
       v
Dashboard / incident investigation
~~~

Note: frameworks may automatically append **MDC, HTTP headers, principal, userId, baggage, or exceptions** after the application creates a minimal log entry. Always inspect **the final event in log storage**, not just the message logged in the repository layer.

## 5. Java Example: Safely Measuring and Logging Slow Operations

The example below uses the MongoDB synchronous Java Driver and SLF4J. The `sku` parameter is passed to the filter but never appears in logs, and the returned document is never logged either.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import java.util.concurrent.TimeUnit;
import org.bson.Document;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class InventoryReader {
    private static final Logger LOG =
        LoggerFactory.getLogger(InventoryReader.class);

    // Illustrative only. In production, configure per operation.
    private static final long SLOW_THRESHOLD_MS = 120;

    private final MongoCollection<Document> inventory;

    public InventoryReader(MongoCollection<Document> inventory) {
        this.inventory = inventory;
    }

    public Document findBySku(String sku) {
        long startNs = System.nanoTime();
        String outcome = "error";
        try {
            Document result = inventory
                .find(Filters.eq("_id", sku))
                .first();
            outcome = "success";
            return result;
        } finally {
            long elapsedNs = System.nanoTime() - startNs;
            long elapsedMs =
                TimeUnit.NANOSECONDS.toMillis(elapsedNs);

            if (elapsedMs >= SLOW_THRESHOLD_MS) {
                LOG.warn(
                    "event=db_slow_operation datastore=mongodb " +
                    "operation=inventory_find_by_sku resource=inventory " +
                    "duration_ms={} threshold_ms={} outcome={}",
                    elapsedMs, SLOW_THRESHOLD_MS, outcome
                );
            }
        }
    }
}
~~~

**Why measure this way?** `System.nanoTime()` is suitable for elapsed durations and is unaffected by system clock adjustments unlike wall-clock time. The `finally` block measures both successful calls and calls that throw exceptions. `first()` returns once the first document is received or absence is known; for multi-batch cursors or async streams, measure until the application finishes consuming the data it actually needs.

In this illustration:

1. `operation` and `resource` are constants containing no input data.
2. Never log `sku`, BSON filters, documents, exception messages, or full `Throwable` objects; these may contain sensitive values.
3. `outcome` is a simple enum. To classify timeouts/cancellations accurately, map from driver error types without copying raw error messages.
4. Real systems can emit JSON using a structured logging encoder; the example uses readable key-value text to illustrate the content.
5. A slow-log threshold does not replace a timeout. Timeouts are configured separately according to request and driver budgets.

### Record Metrics Even When No Slow Log Is Emitted

If an operation completes quickly in 15 ms, it still belongs in the latency histogram. If it takes 1500 ms and the slow log event is dropped by sampling, it must still enter the histogram to compute p95/p99 and SLOs.

~~~java
// Pseudocode: illustrates where to record metrics, not a complete API.
long startNs = System.nanoTime();
String outcome = "error";
try {
    executeDatabaseOperation();
    outcome = "success";
} finally {
    long elapsedNs = System.nanoTime() - startNs;
    recordDurationHistogram(
        "db.client.operation.duration",
        "operation", "inventory_find_by_sku",
        "outcome", outcome,
        elapsedNs
    );
    if (elapsedNs >= configuredSlowThresholdNs) {
        emitAllowlistedSlowEvent(elapsedNs, outcome);
    }
}
~~~

Never attach `userId`, email, query text, Redis key, document ID, or account number to metric labels. High-cardinality labels overload the monitoring system and create privacy risks. Use stable `datastore / operation / outcome` enums instead.

## 6. Diagnosing Using Engine-Specific Characteristics

### 6.1. MongoDB: Diagnostic Logs, Profiler, and Query Shape

MongoDB exposes slow-operation details via **diagnostic logging**, the **database profiler**, and query statistics/explain mechanisms, depending on version and deployment type. Slow thresholds, sampling, and collection levels can be tuned, though they carry operational overhead.

Profiler or diagnostic logs can include **command, filter, aggregation pipeline, namespace, plan summary, documents examined, and execution time**. Do not assume these fields have sensitive data stripped. Data in `system.profile` must be protected with restricted read permissions and lifecycle policies, just like diagnostic logs containing user data.

Investigation workflow:

- From Java logs, find the **operation ID** and slow time window; compare driver latency with connection pool wait and database statistics.
- If server time is high, examine indexes, documents/keys examined, sorts, batch sizes, and query by **query shape**, preferring non-sensitive test data for `explain`.
- When detailed profiling must be enabled, collect only on controlled environments, time windows, and accounts. Avoid copying raw BSON/filters from production into tickets or chat.
- Inspect read/write concern, read preference, replica lag, and transactions if latency relates to replication or connection checkout.

If the server spends 30 ms while pool waiting takes 300 ms, optimizing indexes will not fix it; inspect active connections, unclosed cursors, and in-flight counts.

### 6.2. Redis: Understanding `SLOWLOG` Accurately

Redis `SLOWLOG` records commands exceeding Redis's configured execution time threshold. **`SLOWLOG` duration excludes most network send/receive time and Java client processing.** Thus a `GET` command can take 150 ms as seen from Lettuce even if Redis executed it in 2 ms.

In an authorized operational environment, recent entries can be inspected via:

~~~text
SLOWLOG GET 10
~~~

**Do not copy raw output into general log systems or tickets.** `SLOWLOG` records can contain sensitive commands and arguments/keys, even though versions/configs may cap argument count or length. Redis `SLOWLOG` thresholds are measured in **microseconds** for Redis-side execution; Java repository thresholds are typically in **milliseconds**.

Measure additionally from the client side: round-trip latency, pending command count, connection state, event-loop pressure, cache hit/miss, and network. On the server side, examine command mix, CPU, memory, hot keys, and blocking commands. Do not enable per-key/value logging to diagnose an issue already visible from aggregate metrics.

### 6.3. Cassandra: Partitions, Node Latency, and Tracing

Cassandra can be slow when reading overly large partitions, encountering many tombstones, undergoing heavy compaction, experiencing slow replicas/networks, or using a consistency level requiring responses from multiple nodes. The **Cassandra Java Driver** exposes metrics for request latency, timeouts, connections, and in-flight requests; combine these with node metrics.

Tracing/query logging, depending on version and distribution, may record **CQL text, partition keys, or trace details** sufficient to identify users or internal data. Never pass raw `BoundStatement` instances or read results to loggers. Only enable deep tracing when authorized and properly scoped.

Application logs should carry an operation ID like `orders_by_account_month`, duration, outcome, datastore, and a consistency level label if needed for analysis and within an allowed set. To find the root cause, observe partition sizes, read latency, tombstones, compaction, timeouts, and loaded nodes; changing a partition key must preserve query correctness.

### 6.4. Neo4j: Cypher Query Logs and `EXPLAIN`/`PROFILE`

Neo4j supports query logging and `EXPLAIN`/`PROFILE` to inspect query plans, node/relationship scans, expand steps, and intermediate rows. Query log configuration, thresholds, obfuscation, and parameter logging vary by version and deployment; always verify against the running environment's configuration.

Cypher can embed literals directly in the query:

~~~cypher
MATCH (u:User {email: 'example@sample.invalid'})
RETURN u
~~~

Using parameters instead of literals, such as `email: $email`, separates data from query text, but **never log parameter values by default**. Plans and query logs still require access control before exporting to shared analytics stores.

If traversals are slow, inspect starting-point indexes, traversal depth, node degree, intermediate row counts, filters, pagination, and the driver pool. A graph query that is slow due to relationship explosion needs query/model optimization rather than simply adding connections.

| DBMS | Diagnostic Source | Risk If Shared Raw | Metrics to Correlate |
| --- | --- | --- | --- |
| MongoDB | Profiler, diagnostic logs, explain | Command/filter/pipeline and namespace | Driver duration, pool checkout, keys/docs examined |
| Redis | `SLOWLOG`, server stats | Command/key/arguments | Client RTT, pending commands, network |
| Cassandra | Tracing, environment-specific query logging, node metrics | CQL, partition key, and trace | Request latency, timeouts, compaction, tombstones |
| Neo4j | Query log, `EXPLAIN`/`PROFILE` | Cypher literals/parameters, schema | Traversal rows, pool acquisition, cluster routing |

## 7. Data-Bounded Deep Investigation Process

**Default level:** collect per-operation metrics and slow logs using an allowlist schema. Use a **random trace ID** to link related spans without copying user identifiers. Keep logs centralized with proper access controls, operating dashboards by operation name and thresholds.

**When root cause remains unclear:** authorized engineers can enable stronger diagnostic tools on a targeted subset of nodes, operations, or a short time window. If a tool can capture query text/parameters, treat that data as sensitive; restrict viewers, export paths, storage locations, and retention, and confirm diagnostics are turned off afterward. Whenever possible, reproduce with synthetic/sanitized data in a controlled environment.

Do not allow clients to arbitrarily pass an HTTP parameter like `debug=true` that immediately triggers logging full queries/filters and payloads for any request. Any debug toggle must have operational scope, an owner, and automatic expiration if permitted by policy.

### Log Protection Lifecycle

| Stage | Control | Consequence If Missed |
| --- | --- | --- |
| Collection | Allowlist, schema validation, no bind-value logging | Sensitive data enters the pipeline |
| Transport | TLS, collector authentication, restricted export paths | Logs intercepted or misrouted |
| Storage | Access control, encryption at rest, environment isolation | General log viewers access sensitive data |
| Querying | Access auditing, separate export permissions, query limits | Hard to detect bulk extraction |
| Lifecycle | Retention, periodic deletion, handling copies/snapshots | Data copies outlive their purpose |
| Incident | Cut off bad collection source, scrub written data, assess impact | Leak persists even after code fix |

Log retention periods must align with purpose, organizational policy, and applicable regulations. For instance, setting a **14-day** retention is only a hypothetical discussion example, not a legal mandate or universal requirement.

## 8. Controlling Log Volume While Retaining Incident Visibility

Under rising load, operations exceeding thresholds can surge. If every request synchronously writes multiple logs, the observability pipeline can slow the application further. Common solutions include:

1. **Metric histograms for all eligible operations** to compute p50/p95/p99 and timeout rates; avoid relying on sampled logs to measure SLOs.
2. **Rate limiting or sampling slow-query events** to cap cost. Label sampling clearly and do not infer slow-operation rates from raw log line counts when sampling is active.
3. **Cap field and event sizes**, control logger and collector queues/buffers, and drop unexpected attributes.
4. **Separate access permissions** between aggregate metrics and logs/traces that might carry sensitive metadata.
5. **Alert on latency, error rate, saturation, and workload**, rather than alerting merely on a few log lines exceeding 100 ms.

When the logging pipeline fails or backs up, fallback behavior must be explicitly designed so it does not take down the transaction path; never fall back by automatically pushing raw queries to an uncontrolled destination.

## 9. Investigation Example: Slow API Despite Fast Database Processing

After a deployment, an order-listing API's p99 jumps from **180 ms to 1.2 seconds**. Java slow-query logs report operation `orders_list_by_status` taking **680 ms**, while MongoDB server execution time is around **50 ms**.

Analysis sequence:

1. Isolate the timeframe, release version, API group, and operation ID. Compare latency, throughput, timeouts, and errors for the same workload.
2. Break driver latency into pool wait, network, server time, and result consumption. If pool wait rose, inspect active connections, in-flight requests, and held transactions/cursors.
3. If server time actually increased, use safe `explain` to inspect index scans, documents examined, sorts, returned record counts, and paging.
4. Check changes in payload size, cache hit/miss, key distribution, replica count, or hot partitions (depending on the datastore).
5. Change one factor, rerun an equivalent load, and verify data correctness, throughput, and tail latency.

Example log entry sufficient for investigation without recording filters:

~~~text
event=db_slow_operation service=order-api
datastore=mongodb operation=orders_list_by_status
resource=orders duration_ms=680 threshold_ms=250
outcome=success sampled=true
~~~

If inspecting the actual query is necessary, use an authorized diagnostic channel with sanitized data; do not add emails, raw BSON, Redis keys, or `userId` to default slow-query logs just to resolve a single investigation.

## 10. Hands-On Exercise Across Three Workloads

Suppose a Java system currently has:

- MongoDB: query `order_get_by_id`, normally 30–80 ms, occasionally 400 ms; parameter `orderId`.
- Redis/Lettuce: operation `profile_cache_get`, normally 2–10 ms, occasionally 200 ms; actual key contains `customerId`.
- Neo4j: query `recommendations_by_user`, normally 90 ms, occasionally 900 ms; parameter `userId`.

Business requirement: identify the cause of slowness while ensuring **no `orderId`/`customerId`/`userId` values, emails, Redis keys, query text, params, or result records appear** in logs, metric labels, or exported traces.

**Task 1 — Design:** pick client latency thresholds per operation, such as **150/80/350 ms** for the three operations. Define the allowlist schema for slow-query events and the outcome enum. Note clearly that these thresholds are experimental and must be tuned to SLOs and load.

**Task 2 — Emit events:** for a 400 ms MongoDB query, emit:

~~~json
{
  "event": "db_slow_operation",
  "datastore": "mongodb",
  "operation": "order_get_by_id",
  "resource": "orders",
  "duration_ms": 400,
  "threshold_ms": 150,
  "outcome": "success",
  "sampled": true
}
~~~

Do the same for Redis and Neo4j using only logical operation/resource names, without copying keys or Cypher literals. Test when a query throws an exception: ensure the logger does not leak exception messages containing parameters.

**Task 3 — Test malicious and sensitive inputs:** pass synthetic parameters containing emails, bearer tokens, newline characters, JSON escape characters, and very long strings. Inspect **the final log at the collector**, trace attributes, MDC, and metric labels. Ensure no input values or unexpected string fields appear, and events cannot inject newlines or forge log entries.

**Task 4 — Compare measurement layers:** simulate 180 ms Redis client latency while `SLOWLOG` reports commands as very fast or records nothing. Explain the boundary difference and propose observing pending commands, RTT, event-loop pressure, and network. Next, simulate 250 ms MongoDB pool wait while server time is 30 ms to choose the right diagnostic direction.

**Task 5 — Verify sampling:** increase load so 60% of requests exceed the threshold while only 10% of slow events are logged due to sampling. Confirm that histograms and slow-operation rates are still calculated across all eligible operations, not from retained log line counts.

### Completion Criteria

A solution meets requirements when operators can distinguish **which operation is slow, at which layer, to what degree, and with what trend** using safe attributes; sensitive data is absent across all inspected observability points; and when deep profiling is required, there is a procedure bounding scope, permissions, and duration.

## 11. Self-Check Questions

1. Why might Redis `SLOWLOG` show no slow commands even when the Java API takes 500 ms?
2. Why can't you apply a single 100 ms threshold across Redis key GETs, MongoDB queries, and Neo4j traversals?
3. Why is regex scrubbing of words like `password` and `token` in query strings insufficient for data protection?
4. Why shouldn't `userId` or `orderId` be attached as labels in a metric histogram?
5. Can a random trace ID replace an email address for correlating logs across services? Which automatic attributes still need checking?
6. Why must query profilers and execution plans remain access-restricted even after Java repository logs are scrubbed?
7. If sampling drops 90% of slow logs, which data source must operations still use to measure p99?

## 12. Practical Summary

Slow-query logs are useful when they answer **which operation was slow, by how much, when, and which layer to investigate**. Those answers can usually be derived from **fixed operation IDs, durations, outcomes, metric histograms, safe trace IDs, and database statistics**. Logging raw queries or parameters should occur only during specialized, controlled diagnostic activities.

Across MongoDB, Redis, Cassandra, and Neo4j, always verify **the measurement timing definition and what tools actually record**, keeping sensitive data out of general observability pipelines. A well-designed observability architecture both optimizes indexes, connections, queries, and error handling, and reduces the risk of unintentionally storing user data.
