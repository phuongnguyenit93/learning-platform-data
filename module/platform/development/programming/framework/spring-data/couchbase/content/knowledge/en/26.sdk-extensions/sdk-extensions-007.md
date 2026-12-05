# Query Result Metadata, Warnings, and Metrics

In **Spring Data Couchbase**, a SQL++ query can return the right documents while still running slowly, hitting an unsuitable index, or emitting warnings. If the data access layer extracts only `rows` and discards everything else, the application struggles to answer: **which query is slow, did the slowdown happen on the server or the client, which request matches Couchbase logs, and did the result carry warnings?**

The **Couchbase Java SDK** returns more than raw data. For the SQL++ Query Service, `QueryResult` includes `QueryMetaData`, containing request identifiers, status, warnings, metrics, result signature, and profiling when requested. The Analytics Service and Search Service also provide metadata, yet **their Java types and metric semantics differ**; never force every query engine into an identical set of assumed properties.

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module. While building an access layer with document mapping, Repository, `CouchbaseTemplate`, SQL++, indexes, TTL, CAS, transactions, and reactive APIs, we must know not only **how to fetch data**, but also **how to verify and observe query execution**.

> **Core Principle:** **Rows are business data; metadata describes query execution.** Enable metrics deliberately, handle `Optional` safely, act on warnings by severity, measure end-to-end latency separately, and enable heavy profiling only for diagnostics. Metadata **does not automatically guarantee** business correctness, complete results, or a consistent snapshot.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `rows` from `QueryMetaData` in the Couchbase Java SDK's `QueryResult`.
2. Read `requestId()`, `clientContextId()`, `status()`, `warnings()`, `metrics()`, `signature()`, and `profile()`.
3. Understand why `QueryMetaData.metrics()` returns `Optional<QueryMetrics>` and how to enable `queryOptions().metrics(true)`.
4. Correctly interpret `elapsedTime`, `executionTime`, `resultCount`, `resultSize`, `sortCount`, `mutationCount`, `errorCount`, and `warningCount`.
5. Distinguish **server-reported timings** from latency observed in Java/HTTP.
6. Recognize how warnings differ from exceptions, and identify mapping errors, timeouts, server-side failures, or partial results per service.
7. Use `QueryProfile.PHASES`/`TIMINGS` to investigate slow queries without enabling them globally unchecked.
8. Use `clientContextId` to correlate application requests with Couchbase logs and query monitoring.
9. Read **Analytics** and **Search** metadata without mixing up `QueryMetrics`/`AnalyticsMetrics`/`SearchMetrics`.
10. Collect metadata at the right time when using **ReactiveQueryResult**, avoiding requesting metadata before consuming rows.
11. Design an SDK adapter, monitoring, integration tests, and tenant-safe logging policies.
12. Distinguish business counts, returned row counts, and the number of documents actually processed.

## 2. Scenario: A Query Returns 20 Orders Very Slowly

Suppose orders reside in `shop.sales.orders`:

~~~json
{
  "tenantId": "tenant-01",
  "status": "PAID",
  "channel": "WEB",
  "totalCents": 245000,
  "createdAt": "2026-11-24T09:15:00.000Z"
}
~~~

API:

~~~http
GET /orders?status=PAID&page=0&size=20
~~~

Corresponding SQL++:

~~~sql
SELECT META(o).id AS id,
       o.status AS status,
       o.totalCents AS totalCents,
       o.createdAt AS createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC, META(o).id DESC
LIMIT $limit OFFSET $offset;
~~~

Suppose the HTTP response returns 20 items after 480 ms. Looking at the rows alone cannot tell you:

- Did the Query Service spend 400 ms or 15 ms?
- How much came from index scan, `Fetch`, sorting, or queueing?
- Was JSON decoding or extra application hydration expensive?
- Is the network or client thread pool saturated?
- Did the query emit warnings despite succeeding?
- Which server request ID links this query to diagnostic logs?
- Did `LIMIT 20` cause the Query Service to inspect only 20 documents?

**Metadata and client measurements** help ask the right questions. **`EXPLAIN`/profiling** uncover root causes, while business correctness must still be tested separately.

## 3. SQL++ Query Service Response Structure

A conceptual Query Service JSON response looks like:

~~~json
{
  "requestID": "server-request-id",
  "clientContextID": "orders-list-req-42",
  "signature": {
    "id": "string",
    "status": "string",
    "totalCents": "number",
    "createdAt": "string"
  },
  "results": [
    {
      "id": "order::1001",
      "status": "PAID",
      "totalCents": 245000,
      "createdAt": "2026-11-24T09:15:00.000Z"
    }
  ],
  "status": "success",
  "metrics": {
    "elapsedTime": "25ms",
    "executionTime": "18ms",
    "resultCount": 1,
    "resultSize": 118
  }
}
~~~

**This is an illustrative diagram**, not a rigid payload: `signature`, `metrics`, `warnings`, and `profile` may be absent or structured differently depending on request options, the query, and Server version.

The SDK maps this to:

~~~text
QueryResult
  ├── rowsAsObject()     -> List<JsonObject>
  ├── rowsAs(Class<T>)  -> List<T>
  └── metaData()        -> QueryMetaData
       ├── requestId()         -> String
       ├── clientContextId()   -> String
       ├── status()            -> QueryStatus
       ├── warnings()          -> List<QueryWarning>
       ├── metrics()           -> Optional<QueryMetrics>
       ├── signature()         -> Optional<JsonObject>
       └── profile()           -> Optional<JsonObject>
~~~

Never treat `results` as Java document entities carrying CAS. Rows with an `id` alias are simply query results; they do not automatically carry Spring Data entity metadata.

## 4. `QueryResult` Contains Data and Metadata

A simple query:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryMetaData;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public void inspectQuery(Cluster cluster) {
    QueryResult result = cluster.query(
            "SELECT 1 AS value",
            queryOptions().metrics(true));

    for (JsonObject row : result.rowsAsObject()) {
        System.out.println("Business row: " + row);
    }

    QueryMetaData meta = result.metaData();

    System.out.println("requestId = " + meta.requestId());
    System.out.println("clientContextId = " + meta.clientContextId());
    System.out.println("status = " + meta.status());
}
~~~

In the blocking Java SDK, `QueryResult.rowsAsObject()` returns `List<JsonObject>`. It is not a `Flux` and does not stream unbounded rows with backpressure. If a query returns millions of rows, use streaming/reactive or pagination/batching instead of materializing a giant `List`.

If a query succeeds with zero matching rows, `result.rowsAsObject()` is an empty list **while still carrying valid metadata**. Never equate `0 rows` with a query failure.

## 5. Enabling `metrics(true)` and Handling `Optional`

In the Java SDK for the SQL++ Query Service, metadata exposes:

~~~java
Optional<QueryMetrics> metrics()
~~~

This means **metrics might not be returned**. The Java SDK documentation shows enabling them:

~~~java
import com.couchbase.client.java.query.QueryMetrics;

QueryResult result = cluster.query(
        "SELECT 1 AS value",
        queryOptions().metrics(true));

QueryMetaData meta = result.metaData();

meta.metrics().ifPresent(metrics -> {
    System.out.println("elapsed = " +
            metrics.elapsedTime());
    System.out.println("execution = " +
            metrics.executionTime());
    System.out.println("result count = " +
            metrics.resultCount());
});
~~~

**Do not write:**

~~~java
// Wrong assumption: metrics are always present.
QueryMetrics metrics = result.metaData().metrics().get();
~~~

if the request does not guarantee metrics are enabled or does not handle absence. `Optional.get()` can throw `NoSuchElementException` and mask the real issue.

Safer approach:

~~~java
QueryMetrics metrics = result.metaData()
        .metrics()
        .orElseThrow(() -> new IllegalStateException(
                "Query metrics not returned"));
~~~

This fits **observability verification tests** where metrics are mandatory. In production services, handle missing metrics via appropriate logging/metrics rather than failing a business query just because optional telemetry was absent.

### Enable Metrics on Every Query?

`metrics(true)` has much lower overhead than full query profiling and is generally suitable for production queries needing visibility. Still evaluate:

- Latency and response-size impact under actual load.
- Whether metrics are needed on every request or only key/sampled queries.
- Logging/tracing retention policies and cardinality.
- API SLAs: should a business query ever fail merely because metrics are missing?

Never assume performance telemetry requires exposing full metadata back to the frontend.

## 6. Key Fields of `QueryMetaData`

| Method | Java Type | Purpose |
| --- | --- | --- |
| `requestId()` | `String` | Request identifier assigned by Query Service for server-side diagnostics |
| `clientContextId()` | `String` | Correlation ID generated by SDK or supplied by application |
| `status()` | `QueryStatus` | Status reported by the Query Service for the request |
| `warnings()` | `List<QueryWarning>` | Non-terminal warnings; may be empty |
| `metrics()` | `Optional<QueryMetrics>` | Timings and counters when requested and returned |
| `signature()` | `Optional<JsonObject>` | Result shape description when available |
| `profile()` | `Optional<JsonObject>` | Plan/timing breakdown when profiling is enabled |

`Optional` is part of the **Java API contract**, not mere formatting. When a field is absent, the accurate meaning is **"that metadata was not provided"**—never fabricate `0 ms`, `0 rows`, or an empty meaningful profile.

`warnings()` returns a list; an empty list means the Query Service sent no warnings in metadata—it **does not prove** the query is business-correct or index-optimal.

## 7. How `requestId` and `clientContextId` Differ

Both identifiers support tracing, yet originate differently:

- **`requestId()`**: generated on the Couchbase side for that specific request.
- **`clientContextId()`**: generated as a UUID by the Java SDK or explicitly supplied by the application.

~~~java
import java.util.UUID;

String correlationId = "orders-list-" + UUID.randomUUID();

QueryResult result = cluster.query(
        "SELECT 1 AS value",
        queryOptions()
                .clientContextId(correlationId)
                .metrics(true));

QueryMetaData meta = result.metaData();

System.out.println("clientContextId=" +
        meta.clientContextId());
System.out.println("requestId=" +
        meta.requestId());
~~~

Best practices:

1. Use `clientContextId` to correlate application logs, telemetry, and query requests.
2. Record `requestId` on errors so operators can look up Query Service logs.
3. Never embed tenant PII, emails, tokens, passwords, or raw SQL++ containing secrets into IDs.
4. Never reuse one fixed `clientContextId` for every request, or events become impossible to distinguish.
5. On retries, each execution may receive a new server request ID; keep a shared correlation ID at the business-command level and append an attempt ID.
6. Never treat either ID as a token for CAS, transactions, consistency, or idempotency.

### Multi-Layer Correlation Pattern

~~~text
HTTP traceId:       trace-abc123
Business operation: list-paid-orders
SDK clientContextId:orders-list-...-attempt-1
Server requestId:   query-service-generated-id
~~~

Use tracing frameworks to link layers; when logging inside the SDK adapter, record allowlisted operation names and trace IDs without logging raw PII.

## 8. `QueryMetrics.elapsedTime` and `executionTime`

`QueryMetrics` exposes two primary timings:

~~~java
Duration elapsed = metrics.elapsedTime();
Duration execution = metrics.executionTime();
~~~

Per the SDK:

- **`elapsedTime()`**: total server-reported time from when the Query Service received the request until results were returned.
- **`executionTime()`**: execution portion of the request, from execution start until the server returned results as defined by the Query Service.

Both are `java.time.Duration`, not `long` milliseconds. To display milliseconds:

~~~java
System.out.println("Server elapsed ms = " +
        metrics.elapsedTime().toMillis());

System.out.println("Server execution ms = " +
        metrics.executionTime().toMillis());
~~~

**Do not interpret `elapsedTime` as full browser-to-browser HTTP latency.** It excludes network transport, client JSON decoding, controller logic, and downstream processing.

### Illustrative Timing Breakdown

| Layer | Illustrative Duration |
| --- | ---: |
| Server execution (`QueryMetrics`) | 18 ms |
| Server elapsed (`QueryMetrics`) | 25 ms |
| JVM-measured Query SDK call + decode | 43 ms |
| End-to-end HTTP endpoint | 72 ms |

These figures are illustrative only. Intervals **can overlap** depending on timing boundaries and serialization. Never subtract them mechanically and declare the difference exact "network latency" or "parsing time."

## 9. Measuring Java Latency Alongside Server Metadata

One way to time a request from the application side:

~~~java
import java.time.Duration;

long started = System.nanoTime();

QueryResult result = cluster.query(
        "SELECT 1 AS value",
        queryOptions().metrics(true));

var rows = result.rowsAsObject();
long observedNanos = System.nanoTime() - started;

Duration clientElapsed = Duration.ofNanos(observedNanos);

System.out.println("Client observed = " +
        clientElapsed.toMillis() + " ms");
~~~

`System.nanoTime()` is suitable for measuring **elapsed durations**; do not rely on `System.currentTimeMillis()` as a high-resolution clock for microbenchmarks.

Define start and end boundaries explicitly:

- From just before `cluster.query(...)` until after `rowsAsObject()`.
- From service entry until after DTO mapping.
- From controller entry until the HTTP response finishes sending.
- From frontend dispatch until rendering completes.

These four measurements answer **four different questions**. When comparing indexes or query options, keep measurement scope, concurrency, and dataset identical; never compare one query's server `executionTime` directly against another endpoint's HTTP p95.

## 10. Counters in `QueryMetrics`

The SDK documents:

| Method | Type | Meaning |
| --- | --- | --- |
| `resultCount()` | `long` | Number of result rows returned by the query |
| `resultSize()` | `long` | Byte size of result rows reported by server |
| `sortCount()` | `long` | Number of results selected/entered into sort phase prior to `LIMIT` per Query Service definition |
| `mutationCount()` | `long` | Number of mutations performed by the query, if any |
| `errorCount()` | `long` | Number of server-recorded errors for the request |
| `warningCount()` | `long` | Number of server-recorded warnings |
| `elapsedTime()` | `Duration` | Server elapsed time |
| `executionTime()` | `Duration` | Server execution time |

Code:

~~~java
meta.metrics().ifPresent(m -> {
    System.out.println("resultCount=" + m.resultCount());
    System.out.println("resultSize=" + m.resultSize());
    System.out.println("sortCount=" + m.sortCount());
    System.out.println("mutationCount=" + m.mutationCount());
    System.out.println("errorCount=" + m.errorCount());
    System.out.println("warningCount=" + m.warningCount());
});
~~~

These counters are **not**:

- Total documents fetched via KV across the service.
- Number of index entries scanned, unless the API states so.
- Total results across all pages.
- Total entities in the bucket.
- Total HTTP bytes sent over the wire.
- An exact dataset state in a cross-request snapshot.

For "index entries scanned" or operator bottlenecks, inspect **profiling, `EXPLAIN`, and Query Service monitoring**—never force `resultCount`/`sortCount` to represent those numbers.

## 11. `resultCount` Is Not the Total Records Matching the Filter

Consider:

~~~sql
SELECT META(o).id AS id, o.status
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID"
LIMIT 20;
~~~

There may be 100,000 `PAID` orders, yet the server returns only **20 rows**; `metrics.resultCount()` reflects the rows returned for this request, **not 100,000**.

Similarly:

~~~sql
SELECT COUNT(1) AS totalOrders
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID";
~~~

This query returns **one row**:

~~~json
{
  "totalOrders": 100000
}
~~~

For that count query, `metrics.resultCount()` is **1**, while `row.getLong("totalOrders")` is **100000**.

Never construct `Page<T>` totals from `QueryMetrics.resultCount`. When an API needs a total, run a `COUNT` query with matching predicates and semantics; for `GROUP BY`, count **groups**, not source documents.

## 12. `resultSize` Is Not Total Network Payload

The SDK describes `resultSize()` as the byte size of the **query results**. It must not be interpreted as:

- The size of the entire JSON response envelope including all metadata.
- Total bytes including retransmissions or TLS/TCP overhead.
- Java object heap size after decoding.
- Size of the HTTP JSON response Spring sends to clients.
- Total bytes of every source document read on the server.

For example, a query returning 20 slim DTOs has a small `resultSize`, yet the Query Service might still scan millions of index entries. Conversely, `SELECT o.*` can return large bodies, inflating both `resultSize` and JVM heap.

Therefore monitor all of:

1. `resultSize` and `resultCount`.
2. Client/network bytes if network telemetry provides them.
3. JVM heap/GC and decoding latency.
4. Query plan, scanned rows, Fetch, and sort operators.
5. Query Service CPU, memory, and I/O.

Shrinking payload via projections can help substantially, yet may not fix the root cause if predicates or indexes are too expensive.

## 13. `sortCount` and the Cost of `ORDER BY`

A query:

~~~sql
SELECT META(o).id AS id, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
ORDER BY o.createdAt DESC, META(o).id DESC
LIMIT 20 OFFSET 1000;
~~~

`sortCount()` can help evaluate the sort phase and candidate count prior to limits. However, never directly equate:

~~~text
sortCount = number of index entries scanned
~~~

or:

~~~text
sortCount = total documents matching WHERE
~~~

Exact behavior depends on the execution plan, index ordering, and Server version.

Verify:

- Does an index support both the predicate and the sort order?
- Does the query plan include `Order`/`Fetch` operators?
- Does sorting process many rows prior to `LIMIT`/`OFFSET`?
- Can keyset/seek pagination replace deep offsets?
- Does lowering `sortCount` yield measurable latency/memory gains in benchmarks?

`sortCount` is a **signal**, not a complete explanation. For root causes, use `EXPLAIN` and operator-level profiling.

## 14. `mutationCount` Is Not CAS or Durability

When running a mutating SQL++ DML statement, `mutationCount()` can reflect the mutations executed by the server.

~~~sql
UPDATE `shop`.`sales`.`orders` AS o
SET o.reviewed = TRUE
WHERE o.tenantId = $tenantId
  AND o.status = "PAID";
~~~

This example only explains metadata; never execute broad updates in production without strict conditions and review.

Important:

- `mutationCount` is not `CAS`/`@Version` for any document.
- It does not prove mutations reached desired durability unless configured by policy.
- It does not replace business invariant checks or auditing.
- Never use it to deduce how many documents existed before a complex conditional DML statement.
- On timeout/exception, classify the outcome as potentially ambiguous; never assume `mutationCount=0` merely because metadata never arrived.

For KV `collection.replace(...)`, the return object is a KV `MutationResult` carrying CAS/mutation token; **it does not return `QueryMetaData`**. Use the right metadata for the right API.

## 15. Warnings Are Not Query-Terminating Errors

`QueryMetaData.warnings()` returns a `List<QueryWarning>`. Warnings are non-terminal notices produced by the engine during query execution.

~~~java
import com.couchbase.client.java.query.QueryWarning;

QueryMetaData meta = result.metaData();

for (QueryWarning warning : meta.warnings()) {
    System.out.println(
            "Warning code=" + warning.code());
    System.out.println(
            "Warning message=" + warning.message());
}
~~~

A request can **succeed** and return all expected rows per engine contract while still attaching warnings worth reviewing.

Scenarios to watch for:

- The engine chose a fallback execution path or optimization with noteworthy constraints.
- Unusual data or runtime conditions triggered an engine notice.
- A behavior is deprecated for a future release.
- A query expression behaved differently than intended.

**Never invent specific warning codes** in production logic without verifying against your actual Couchbase Server version. `warning.code()` can work for allowlist-based classification, whereas `warning.message()` is diagnostic text that may change.

### Recommended Policy

1. When warnings are empty, record `warningCount=0` when metrics are present or simply skip.
2. When a warning code impacts correctness per defined rules, **escalate severity** and cover it with integration tests.
3. For purely informational notices, log codes with sampling to prevent log storms.
4. Never expose raw warning messages containing queries, bodies, or PII to unauthorized clients.
5. Never turn every warning into HTTP 500: non-terminal notices could cause outages.
6. Never assume every warning is harmless: financial settlement reports may require review and blocking publication.

## 16. `warningCount` and the `warnings()` List Are Not Identical

When metrics are enabled, you have:

~~~java
long count = meta.metrics()
        .map(QueryMetrics::warningCount)
        .orElse(-1L);
~~~

Whereas:

~~~java
int returnedWarnings = meta.warnings().size();
~~~

The two values serve different purposes:

- `warningCount` is reported by the Query Service inside metrics when metrics are present.
- `warnings().size()` is the count of warning objects received by the SDK.

Never assert they must always match across all versions/cases: the server may cap or summarize warnings, or metrics might not be requested. When they differ, record diagnostics rather than mutating business data.

**Never use `orElse(0L)` and claim the server reported zero warnings** when metrics metadata is absent. In telemetry, distinguish `0` from **unknown/not-collected**.

## 17. `QueryStatus` and Query Failures

`meta.status()` reports the raw status returned by the Query Service. In the blocking Java SDK, terminal failures like parse, planning, timeout, or permission errors typically cause `cluster.query(...)` to **throw an exception** rather than returning a usable `QueryResult` whose `status` you must inspect.

Pattern:

~~~java
try {
    QueryResult result = cluster.query(
            statement,
            queryOptions().metrics(true));

    QueryMetaData meta = result.metaData();
    System.out.println("status=" + meta.status());

} catch (com.couchbase.client.core.error.CouchbaseException ex) {
    // Classify by error type and ErrorContext,
    // log correlation ID, and report an appropriate API error.
    throw ex;
}
~~~

Never write:

~~~java
// Flawed by design:
try {
    return cluster.query(statement).rowsAsObject();
} catch (Exception ignored) {
    return List.of();
}
~~~

An empty list is a valid query outcome; swallowing every exception disguises syntax, index, RBAC, and timeout failures as "no orders found."

### Error Categories and Handling

| Category | Example | Handling |
| --- | --- | --- |
| Parsing/planning failure | Invalid SQL++ / missing index | Fix query or index; never fall back blindly |
| Authentication/authorization | Missing RBAC | Reject, audit, never escalate privileges |
| Timeout/network | Exceeded time budget | Return transient error; classify retryability |
| Decoding/mapping | Wrong JSON alias or field type | Fix contract/schema; never return fake DTOs |
| Application cancellation | Client aborted request | Do not log as business not-found |
| Non-terminal warning | Query returned results plus warnings | Apply logging/severity policy |
| Missing optional metrics | `metrics(true)` not set | Mark telemetry unavailable; do not fail business flow |

For SQL++ mutations, timeouts can be ambiguous; never auto-retry side-effecting writes without idempotency.

## 18. `signature()` Describes Shape, Not a Schema Contract

`meta.signature()` returns `Optional<JsonObject>` if provided by the server:

~~~java
meta.signature().ifPresent(sig -> {
    System.out.println("Result signature: " + sig);
});
~~~

The signature helps inspect SQL++ result shape—such as aliases `id`, `status`, and `amount`. However:

- It is not a full JSON Schema or domain validator.
- It does not replace integration tests for `NULL`/`MISSING` or numeric types.
- It may be absent.
- It reflects query-engine types, not Java record constraints.
- For `SELECT RAW` returning scalars, metadata representation differs from object rows.
- Signature carries no entity CAS or ID semantics automatically.

Avoid writing business logic that relies on `signature()` to decide whether a query result "can be saved as an entity." Projections and aggregates belong in explicit DTO contracts.

## 19. `profile()`: When Do You Need Deep Execution Data?

Enabling profiling:

~~~java
import com.couchbase.client.java.query.QueryProfile;

QueryResult result = cluster.query(
        statement,
        queryOptions()
                .metrics(true)
                .profile(QueryProfile.PHASES));

result.metaData().profile().ifPresent(profile -> {
    System.out.println(profile);
});
~~~

`QueryProfile` levels:

| Value | Meaning | Relative Cost |
| --- | --- | --- |
| `OFF` | Do not request query profile in response | Lowest |
| `PHASES` | Summary phase info and stats | Higher than metrics |
| `TIMINGS` | Detailed plan and operator timings | Detailed and heavier |

During deep investigation:

~~~java
QueryResult result = cluster.query(
        statement,
        queryOptions()
                .metrics(true)
                .profile(QueryProfile.TIMINGS));

result.metaData().profile().ifPresent(profile -> {
    // Route to a controlled diagnostic channel,
    // do not expose the full JSON profile to end users.
});
~~~

**Profiling increases server overhead and response size.** Never enable `TIMINGS` across all production queries merely to grab a duration number. `metrics(true)` is far better suited for routine monitoring.

## 20. `EXPLAIN` Differs from `profile(TIMINGS)`

`EXPLAIN` shows the **planned execution strategy** chosen by the optimizer:

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-01"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC, META(o).id DESC
LIMIT 20;
~~~

`QueryProfile.TIMINGS` captures data **when the query actually runs**, with operator-level timings and counters where supported by the server.

| Tool | Best Answers |
| --- | --- |
| `metrics(true)` | Was the query slow? How many rows/bytes were returned? |
| `EXPLAIN` | Are `IndexScan`, `Fetch`, `Order`, and `Join` used as intended? |
| `profile(PHASES)` | Which execution phase consumed most of the time? |
| `profile(TIMINGS)` | Which operator processed many items or dominated duration? |
| Client stopwatch/tracing | Where was time spent outside the server? |
| Index/Query Service dashboards | Is the cluster congested by competing queries? |

Never substitute `EXPLAIN` for live execution metrics, and never treat `QueryMetrics.resultCount` as proof of an optimal query plan.

### Protect Sensitive Details

`EXPLAIN`, profiling output, and raw SQL++ can contain keyspace names, expressions, parameters, and sensitive details. Restrict diagnostic access via proper authorization and redact before shipping to external telemetry.

## 21. Metrics Alone Do Not Tell How Many Index Entries Were Scanned

Suppose `resultCount=20` and `resultSize=1500` bytes. That does not prove the server touched only 20 documents.

A query might execute:

~~~text
IndexScan: scans many index entries
Fetch:     reads many document bodies
Filter:    discards most rows
Order:     sorts many rows
Limit:     returns 20 rows
~~~

Therefore you need:

- `EXPLAIN` to inspect logical plan operators.
- `profile(TIMINGS)` or Query Service monitoring to inspect operator counters and timings.
- Indexes aligned with tenant/status/sort predicates.
- Projections to avoid unnecessary `Fetch` where helpful.
- Keyset/seek pagination instead of deep `OFFSET` when feasible.
- Checking whether `REQUEST_PLUS` scan consistency increases latency.
- Re-measuring the exact same workload after index changes.

Never label `resultCount` as "records scanned" on dashboards.

## 22. Metadata Helps Investigate Speed, Not Guarantee Correctness

A very fast query can still be wrong:

~~~sql
SELECT o.channel, SUM(o.totalCents) AS revenue
FROM `shop`.`sales`.`orders` AS o
UNNEST o.items AS item
WHERE o.status = "PAID"
GROUP BY o.channel;
~~~

If each Order has multiple line items, `SUM(o.totalCents)` after `UNNEST` adds the order-level amount multiple times. Metrics may report:

~~~text
elapsedTime = 3ms
resultCount = 3
warnings = []
~~~

yet the revenue figures are **business-wrong**. Always test unit-of-analysis, tenant filters, currency, timezones, `NULL`/`MISSING`, JOIN cardinality, and count/sum specifications.

Never treat `status=success` or `warningCount=0` as proof of business correctness or a snapshot.

## 23. `Page`, `Slice`, and Metadata Limits

A paginated listing:

~~~sql
SELECT META(o).id AS id, o.status
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
ORDER BY o.createdAt DESC, META(o).id DESC
LIMIT 21 OFFSET 40;
~~~

If the business page size is 20, fetching 21 rows checks `hasNext`. Here:

- `metrics.resultCount()` is at most 21, **not the total**.
- `resultCount=21` tells you the query returned the look-ahead row, matching how the app determines `hasNext=true`.
- If the client trims the extra look-ahead row before building the API response, displayed items = 20 while server `resultCount` = 21.
- `PageImpl` is just an application metadata container; it does not run `COUNT` on Couchbase automatically.
- A separate `COUNT(1)` query must use identical tenant/status filters, and data may change between the two queries.
- With `GROUP BY`, the total for `Page<AggregateDto>` is the number of groups, not source documents.

**Never substitute `sortCount` or `resultCount` for a `Page` total.**

## 24. From Repository/Template to SDK Metadata

A Repository:

~~~java
public interface OrderRepository
        extends CouchbaseRepository<Order, String> {

    Page<Order> findByStatus(
            String status,
            Pageable pageable);
}
~~~

handles entity mapping and lifecycle cleanly, yet repository methods do not automatically return a `QueryMetaData` to business code. `Page<Order>` returns domain data and pagination info, not `requestId` or `QueryMetrics`.

If Query Service metadata is needed for a specific operation, your options are:

1. Use application tracing/metrics around Repositories and monitor the Query Service independently.
2. Use Template or query APIs exposed by your Spring Data version where they provide enough visibility.
3. Write a **custom SDK adapter** with `Cluster.query(...)` for queries requiring explicit control over SQL++, results, and metadata.

**Do not rewrite an entire Repository in raw SDK just to read one `elapsedTime` number.** Doing so sacrifices converters, `@Id`/`@Version`, auditing, and Spring Data collection conventions. Lower the abstraction only with a clear use case and concrete evidence.

## 25. SDK Adapter Pattern Returning Rows and Internal Telemetry

Separate the business read model from internal telemetry:

~~~java
public record OrderCard(
        String id, String status) {}

public record QueryDiagnostics(
        String requestId,
        String clientContextId,
        String status,
        long warnings,
        Long serverResultCount,
        Long serverResultSize,
        Long serverElapsedMillis) {}

public record OrderQueryResponse(
        List<OrderCard> items,
        QueryDiagnostics diagnostics) {}
~~~

Nullable `Long` fields are intentional: when metrics are absent, **never fabricate 0**.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryMetaData;
import com.couchbase.client.java.query.QueryMetrics;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;
import java.util.UUID;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public OrderQueryResponse fetch(
        Cluster cluster,
        String tenantId,
        int limit) {

    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalArgumentException("Invalid tenant");
    }
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid limit");
    }

    String sql = """
        SELECT META(o).id AS id, o.status AS status
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.tenantId = $tenantId
        ORDER BY o.createdAt DESC, META(o).id DESC
        LIMIT $limit
        """;

    String correlationId = "orders-" + UUID.randomUUID();

    QueryResult result = cluster.query(
            sql,
            queryOptions()
                    .parameters(JsonObject.create()
                            .put("tenantId", tenantId)
                            .put("limit", limit))
                    .clientContextId(correlationId)
                    .readonly(true)
                    .metrics(true));

    List<OrderCard> items = result.rowsAsObject().stream()
            .map(row -> new OrderCard(
                    row.getString("id"),
                    row.getString("status")))
            .toList();

    QueryMetaData meta = result.metaData();
    QueryMetrics metrics = meta.metrics().orElse(null);

    QueryDiagnostics diagnostic = new QueryDiagnostics(
            meta.requestId(),
            meta.clientContextId(),
            meta.status().toString(),
            meta.warnings().size(),
            metrics == null ? null : metrics.resultCount(),
            metrics == null ? null : metrics.resultSize(),
            metrics == null ? null :
                    metrics.elapsedTime().toMillis());

    return new OrderQueryResponse(items, diagnostic);
}
~~~

**Implementation note:** `QueryDiagnostics` should stay in internal logging/metrics or operator diagnostics—never automatically expose full server request metadata in public end-user APIs. Field and DTO names here are illustrative contracts only.

Production adapters must also add real tenant authorization, error handling, timeouts, log redaction, and production metrics integration.

## 26. Reactive: Metadata Is Only Ready After Rows Are Consumed

The reactive Couchbase Java SDK provides:

~~~text
ReactiveQueryResult
  ├── rowsAsObject() -> Flux<JsonObject>
  └── metaData()     -> Mono<QueryMetaData>
~~~

An important detail documented by the SDK:

> Reactive query metadata **is only available after all rows have been received/processed**.

Requesting metadata before consuming rows can cause unwanted buffering or execution ordering issues.

Wrong approach:

~~~java
// Do not request metadata first and consume rows afterward.
cluster.reactive().query(sql)
        .flatMap(result ->
                result.metaData().flatMap(meta ->
                        result.rowsAsObject().collectList()));
~~~

Reasonable approach when the query **already has a low server `LIMIT`**:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.ReactiveQueryResult;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public Mono<OrderQueryResponse> fetchReactive(
        Cluster cluster,
        String sql,
        JsonObject params) {

    return cluster.reactive()
            .query(sql, queryOptions()
                    .parameters(params)
                    .metrics(true)
                    .readonly(true))
            .flatMap(result ->
                    result.rowsAsObject()
                            .map(row -> new OrderCard(
                                    row.getString("id"),
                                    row.getString("status")))
                            .collectList()
                            .flatMap(items ->
                                    result.metaData().map(meta -> {
                                        var m = meta.metrics().orElse(null);

                                        var diagnostic =
                                            new QueryDiagnostics(
                                                meta.requestId(),
                                                meta.clientContextId(),
                                                meta.status().toString(),
                                                meta.warnings().size(),
                                                m == null ? null :
                                                    m.resultCount(),
                                                m == null ? null :
                                                    m.resultSize(),
                                                m == null ? null :
                                                    m.elapsedTime().toMillis());

                                        return new OrderQueryResponse(
                                                items, diagnostic);
                                    })));
}
~~~

**Prerequisite:** the `sql` query bounds result rows on the server, making `collectList()` safe. For millions of rows, use a streaming or batched architecture instead.

### Why Avoid `Mono.zip(rows, metadata)` Right Away?

Subscribing to both publishers concurrently forces metadata to wait until all rows arrive while downstream handling might not sequence cleanly. The SDK recommends **consuming rows first, then accessing metadata** to avoid unnecessary buffering.

The flow above uses `collectList().flatMap(...metaData())` so ordering is explicit. For large streams, use `rowsAsObject().doOnNext(...).then(result.metaData())` to process rows incrementally before reading trailing metadata (any side effect inside `doOnNext` must remain non-blocking and controlled).

## 27. When Cancellation Drops Metadata

A reactive stream can be canceled early:

~~~java
result.rowsAsObject()
        .take(10);
~~~

If the server still had more rows, `take(10)` can **cancel upstream** once the limit is reached. Do not assume the query completed normally or that trailing metadata will arrive complete.

Principles:

1. Put `LIMIT` inside SQL++ if business rules want 10 rows.
2. Consume rows and metadata following SDK contracts.
3. Track cancellations separately from successes and errors.
4. Never emit success metrics based on metadata that never arrived.
5. Never use `Flux.take` as a way to count total rows.
6. If a client navigates away mid-query, telemetry should record **client cancellation**, not `QueryStatus.SUCCESS`.
7. Query timeouts may fire before metadata emits; classify errors in Reactor `doOnError`/`doFinally` and the SDK `ErrorContext`.

Cancellation does not guarantee server-side work halts immediately either. Monitor actual service load depending on operation and timeouts rather than inferring server state from client cancel events.

## 28. Analytics Metadata Differs from SQL++ Query Metadata

Java SDK:

~~~java
import com.couchbase.client.java.analytics.AnalyticsResult;
import com.couchbase.client.java.analytics.AnalyticsMetaData;
import com.couchbase.client.java.analytics.AnalyticsMetrics;

AnalyticsResult result = cluster.analyticsQuery(
        "SELECT 1 AS value");

AnalyticsMetaData meta = result.metaData();
AnalyticsMetrics metrics = meta.metrics();

System.out.println(meta.requestId());
System.out.println(meta.clientContextId());
System.out.println(meta.status());
System.out.println(metrics.executionTime());
System.out.println(metrics.elapsedTime());
System.out.println(metrics.resultCount());
System.out.println(metrics.resultSize());
System.out.println(metrics.processedObjects());
System.out.println(meta.warnings().size());
~~~

Key differences:

- `QueryMetaData.metrics()` returns **`Optional<QueryMetrics>`** for the Query Service.
- `AnalyticsMetaData.metrics()` returns **`AnalyticsMetrics`** in this Java SDK Analytics API, **not `Optional<QueryMetrics>`**.
- `AnalyticsMetrics.processedObjects()` reflects objects/tuples processed by Analytics under engine semantics, not Search hits or KV gets.
- Analytics relies on ingestion/shadow datasets: fast metrics and zero warnings **do not prove** data is as fresh as the Data Service source.
- Metadata `signature`/`warnings` may differ in structure and types.
- Never treat an Analytics query as a Query Service query just because both speak SQL++.

For freshness, track ingestion lag, `AnalyticsScanConsistency`, and reporting policies. Never substitute `QueryScanConsistency.REQUEST_PLUS` for Analytics options.

## 29. Search Service Metadata Can Contain Partial Errors

Couchbase Search/FTS returns `SearchResult` with search hits and `SearchMetaData`.

~~~java
import com.couchbase.client.java.search.SearchQuery;
import com.couchbase.client.java.search.SearchResult;

import static com.couchbase.client.java.search.SearchOptions.searchOptions;

SearchResult result = cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê").field("name"),
        searchOptions().limit(20));

var meta = result.metaData();

System.out.println("Search total rows: " +
        meta.metrics().totalRows());

if (!meta.errors().isEmpty()) {
    System.out.println("Search partial errors: " +
            meta.errors().size());
}
~~~

**Crucial:** the Search Service can return **partial hits** alongside shard/partition errors in `SearchMetaData.errors()`, rather than throwing an exception for the whole request.

Therefore, for APIs requiring complete results:

~~~java
if (!result.metaData().errors().isEmpty()) {
    throw new IllegalStateException(
            "Search result may be incomplete");
}
~~~

Never map a Search result containing errors to "no products found" or treat partial facet totals as authoritative financial numbers.

### Distinguishing Metadata Across Services

| Service | Result | Specific Metadata / Metrics |
| --- | --- | --- |
| Query Service | `QueryResult` | `QueryMetaData`, `Optional<QueryMetrics>`, warnings, profile |
| Analytics Service | `AnalyticsResult` | `AnalyticsMetaData`, `AnalyticsMetrics.processedObjects` |
| Search Service | `SearchResult` | `SearchMetaData.metrics()`, `errors()`, hits/scores/facets |
| KV | `GetResult`, `MutationResult` | CAS, mutation token (when present), expiry on applicable paths |

You cannot call `rowsAsObject`/`metaData.metrics().resultCount()` identically across **every service**. Each API has its own contract.

## 30. KV CAS and Mutation Tokens Are Not Query Metrics

When reading by key:

~~~java
var get = collection.get("order::1001");

long cas = get.cas();
var body = get.contentAsObject();
~~~

When writing:

~~~java
var mutation = collection.replace(
        "order::1001",
        updatedBody);

long newCas = mutation.cas();
~~~

CAS is a **single-document** version token for optimistic locking. A mutation token (when provided by SDK/server) can supply read-your-own-writes consistency for queries or indexes.

However:

- `cas()` is not elapsed time.
- CAS is not `clientContextId`/`requestId`.
- CAS is not an "edit count" comparable across documents.
- `MutationResult` does not contain `QueryMetrics` for a `Cluster.query(...)`.
- SQL++ `resultCount` tells you nothing about any document's CAS.
- Selecting `REQUEST_PLUS`/`consistentWith` governs freshness and latency, not turning CAS into a query-wide snapshot.

Because this lesson focuses on **query result metadata**, distinguishing KV metadata keeps concepts named "metadata" from getting conflated when they solve completely different problems.

## 31. Server Metrics Do Not Replace End-to-End Tracing

One HTTP request can execute:

~~~text
Controller
  |
  +-- Validate/auth
  +-- List query
  |     +-- Query Service executionTime
  |     +-- Query Service elapsedTime
  |
  +-- 20 KV gets to hydrate
  +-- Map DTO
  +-- JSON serialize
  +-- HTTP send
~~~

A single `QueryMetrics.elapsedTime` measures **one Query Service call**, not:

- The 20 subsequent KV gets.
- Auth checks, database retries, or JSON mapping.
- Application queueing.
- Network transport to the browser and UI rendering.
- Separate retry attempts with different request IDs.

For meaningful observability, instrument **HTTP spans**, **service spans**, **SDK query spans**, and **KV spans**, sharing a correlation ID while distinguishing individual attempts.

### Slow-Query Diagnostic Matrix

| Observation | Likely Area to Investigate |
| --- | --- |
| High server elapsed, high execution | Plan, index, scan, sort, JOIN, compute |
| High server elapsed, low execution | Queueing, waiting, consistency, or pre-execution overhead |
| High client elapsed, low server elapsed | Network, decoding, connection pool, thread scheduling, downstream |
| Large `resultSize`, high client heap | Selecting extra body fields, missing projection, pagination |
| Fast query yet slow HTTP | Hydration, serialization, external calls |
| Small `resultCount`, large `sortCount` | Sorting many candidates; inspect `EXPLAIN` |
| Unexpected warnings | Inspect warning codes/messages, check query/index |
| Non-empty Search errors map | Potentially partial results; do not trust totals |

These are **diagnostic hypotheses**, not guaranteed root-cause rules. Verify with profiling and server metrics before altering code or indexes.

## 32. Designing Telemetry That Is Both Useful and Safe

Include in structured logs/metrics:

- Static operation names: `listPaidOrders`, `revenueByChannel`.
- Service name: `SPRING_DATA_COUCHBASE` or actual subsystem identifier.
- Engine type: `query`, `analytics`, `search`.
- `clientContextId`/`requestId` when available.
- `status`, warning count, error category.
- `serverElapsedMs`, `serverExecutionMs` when present.
- `resultCount` and `resultSize` when present.
- Client-observed duration, retry attempts, cancellations.
- Index/query class or normalized **fingerprint**, never raw SQL++ with secrets.
- Page size bounds, query consistency mode, and failure category where genuinely useful.

**Never** use high-cardinality values like `requestId`, emails, document keys, or tenant IDs directly as Prometheus histogram/counter labels. Those identifiers belong in **sampled logs/traces**, whereas metric labels should stay bounded to **operation/engine/outcome**.

### Suggested Log Structure

~~~json
{
  "operation": "listPaidOrders",
  "engine": "query",
  "outcome": "success",
  "clientContextId": "orders-1e2b",
  "serverRequestId": "server-generated",
  "serverElapsedMs": 25,
  "serverExecutionMs": 18,
  "serverResultCount": 20,
  "serverResultSize": 1800,
  "warningCount": 0,
  "clientElapsedMs": 43
}
~~~

This is a **recommended application log format**, not raw JSON emitted by the SDK. When metrics are absent, emit `null` or omit the key—**never substitute 0** and present it as measured telemetry.

## 33. Query Errors, Retries, and Consistency

A failed query may have:

- Never started executing on the server.
- Partially executed before the client timed out.
- Failed due to RBAC, parsing, or planning.
- Been canceled by the client.
- Applied partial mutations if it was DML without an appropriate transaction.

Classify accordingly:

1. **Read-only queries**: bounded retries may be considered depending on error type, time budget, and consistency.
2. **DML/mutating queries**: never blindly retry when outcomes may be ambiguous; enforce idempotency/transaction policies.
3. **Warnings**: do not automatically retry, as they are usually non-terminal.
4. **Missing optional metadata**: never fail a valid business response.
5. **Search partial errors**: follow completeness contracts—either label partial responses or fail closed.
6. **Analytics ingestion lag**: retrying does not guarantee immediate new data; evaluate scan consistency, lag, and SLAs.

Always check the Java SDK's **ErrorContext** and exception hierarchy for your exact version; `requestId`/`clientContextId` may live in metadata on success or inside error contexts on failure. Never assume `QueryMetaData` is always populated in a `catch` block.

## 34. Testing Metadata on Successful Queries

A minimal integration test should verify:

~~~java
@Test
void queryMetricsAreAvailableWhenEnabled() {
    QueryResult result = cluster.query(
            "SELECT 1 AS value",
            queryOptions().metrics(true));

    assertThat(result.rowsAsObject()).hasSize(1);

    QueryMetaData meta = result.metaData();

    assertThat(meta.requestId()).isNotBlank();
    assertThat(meta.clientContextId()).isNotBlank();
    assertThat(meta.metrics()).isPresent();

    QueryMetrics m = meta.metrics().orElseThrow();
    assertThat(m.resultCount()).isEqualTo(1);
    assertThat(m.elapsedTime())
            .isGreaterThanOrEqualTo(Duration.ZERO);
}
~~~

This is an **illustrative test skeleton**: declare `cluster`, add JUnit/AssertJ imports, and pick an appropriate SDK test environment. Do not run Gradle/Python during STEP 4; real integration testing belongs in the QA phase.

For duration assertions, `Duration.ZERO` is an explicit lower bound for non-negative checks:

~~~java
assertThat(m.elapsedTime())
        .isGreaterThanOrEqualTo(Duration.ZERO);
~~~

Never assert `elapsedTime` equals exactly 10 ms, since latency varies with load. Focus on **API contracts and metric meaning**, not brittle absolute timings in noisy environments.

## 35. Testing Warnings and Query Failures

### Warnings

Not every Couchbase Server release emits identical warnings for identical inputs. Therefore:

- Prefer fixtures/queries verified on your test version if asserting specific warning codes.
- For business logic, unit-test warning mapping branches using appropriate test doubles.
- Verify warnings are not silently dropped when policy requires recording them.
- Verify non-terminal warnings do not turn valid results into `HTTP 500` unless policy mandates it.
- Never assert exact `warning.message()` strings, as phrasing can change across Server releases.

### Failures

Cases to test:

| Case | Expected Behavior |
| --- | --- |
| Invalid SQL++ syntax | SDK throws appropriate exception; never returns fake empty rows |
| Dropped/missing index | Planning/query error observed cleanly |
| User lacks RBAC | Rejected without falling back to a privileged account |
| Query timeout | Client error telemetry recorded; retryability classified |
| Field decoded with wrong type | Mapping error caught; never silently skips rows |
| Metrics disabled/absent | Business response valid; diagnostics marked unavailable |
| `QueryProfile` disabled | `meta.profile()` absent; never fabricates an empty profile |
| Warnings present | Codes/messages processed safely |
| Analytics query failure | Never coerced into `QueryResult` |
| Search partial errors | Never mistaken for complete results |
| Early reactive cancel | Never asserts complete trailing metadata |

## 36. Testing Pagination and Result Counts

Suppose tenant A has **105 `PAID` orders**, queried with page size 20.

| Query | SQL++ Rows | `QueryMetrics.resultCount` | Business Total |
| --- | ---: | ---: | ---: |
| `SELECT ... LIMIT 20 OFFSET 0` | 20 | 20 | 105 |
| `SELECT ... LIMIT 21 OFFSET 0` | 21 | 21 | 105 |
| `SELECT ... LIMIT 20 OFFSET 100` | 5 | 5 | 105 |
| `SELECT COUNT(1) AS total` | 1 | 1 | Row `total=105` |
| `GROUP BY channel` with 3 groups | 3 | 3 | 3 groups |

These sample figures assume static data and successful queries with metrics enabled.

Verification points:

- `resultCount` is the **request's result row count**, not the source total.
- `Page` requires a `COUNT` matching the exact filter predicate.
- `Slice` can fetch 1 look-ahead row to determine `hasNext`.
- `GROUP BY` shifts result granularity from source documents to **groups**.
- Never compare `resultCount` across queries with different SQL++ text and conclude data was lost.
- Writes occurring between data and count queries can cause mismatched totals; metadata provides no shared snapshot.

## 37. Layered Benchmarking and Profiling

When an alert fires because p95 latency jumped from 60 ms to 400 ms:

1. **Identify the operation** via logs and correlation IDs.
2. Check whether `clientElapsedMs` increased or only HTTP latency increased.
3. Inspect `QueryMetrics.elapsedTime` and `executionTime` when enabled.
4. Check for spikes in `resultCount` or `resultSize`.
5. Check warnings, timeout rate, and consistency options.
6. Run `EXPLAIN` for a representative statement and parameters.
7. Sample `QueryProfile.PHASES` or `TIMINGS` under controlled load/environments.
8. Inspect GSI indexes, `Fetch`, `Order`, `JOIN`, deep pagination, and scan caps.
9. Inspect Query Service nodes, CPU/RAM, queues, and concurrent requests.
10. If the server is fast yet the client is slow, check JSON decoding, DTO mapping, extra KV gets, thread pools, and networking.
11. Compare before/after benchmarks using identical datasets, query options, and traffic.
12. Retain sample `clientContextId`/`requestId` values for trace lookup without turning IDs into metric labels.

Never alter indexes blindly just because `executionTime` looks high; the query might be waiting on consistency, experiencing contention, or returning huge `resultSize`. Measurements should lead to testable hypotheses.

## 38. Decision Table: Which Signal Answers Which Question?

| Question | Primary Signal | Supporting Signal |
| --- | --- | --- |
| Did the query succeed? | SDK exception/outcome, `QueryStatus` | Server request ID |
| Were there warnings? | `warnings()`, `warningCount()` | Warning codes/messages and query context |
| How long did the server take? | `elapsedTime`, `executionTime` | Phase/operator profiling |
| Where did users experience slowness? | HTTP/client tracing | Server metrics, network, hydration |
| How many rows did the query return? | `resultCount` | `rowsAsObject().size()` when bounded |
| How many documents match? | SQL++ `COUNT(1)` with exact filter | Never use `resultCount` |
| How much did the query scan? | Query profile / `IndexScan` / `EXPLAIN` | Query monitoring |
| Did the server return many bytes? | `resultSize` | Client/network byte counters |
| Did the query mutate data? | `mutationCount` for DML | Transactions/audit/CAS |
| Is the index fresh? | Scan consistency + actual data state | Never infer solely from metadata |
| Is Analytics fresh? | Ingestion lag / Analytics consistency | `AnalyticsMetrics` |
| Are Search results complete? | `SearchMetaData.errors()` | `SearchMetrics`, facets |
| Is there a multi-request snapshot? | Dedicated snapshot/version contract | Single-query metadata is insufficient |

## 39. SDK Adapter Review Checklist

### Metadata and Correctness

- [ ] `QueryMetaData.metrics()` is handled safely as `Optional`.
- [ ] Queries needing metrics explicitly enable `queryOptions().metrics(true)`.
- [ ] `QueryProfile.TIMINGS` is never enabled globally in production.
- [ ] `warnings()` are classified according to policy.
- [ ] `status=success`/`warningCount=0` are never treated as proof of business correctness.
- [ ] `resultCount` is never substituted for `COUNT` or `Page` totals.
- [ ] `sortCount` is never mislabeled as "index entries scanned."
- [ ] `resultSize` is never compared directly with total HTTP bytes.
- [ ] Absent signature/profile values are handled gracefully.
- [ ] DML timeouts have idempotency and ambiguity strategies.

### Lifecycle, Reactive, and Services

- [ ] SDK `Cluster` is Spring-managed with the right keyspace.
- [ ] Reactive rows are consumed **before** accessing metadata.
- [ ] `collectList()` is used only on server-bounded queries or controlled batches.
- [ ] Cancellations and errors are never recorded as successes.
- [ ] Analytics, Query, and Search metadata are never forced into one shared type.
- [ ] Search `errors()` are checked whenever complete results are required.
- [ ] KV CAS and mutation tokens are never confused with `QueryMetrics`.
- [ ] Logic does not depend on unverified version-specific raw JSON/profile fields.

### Security and Operations

- [ ] `clientContextId` is traceable and free of secrets.
- [ ] `requestId`/correlation IDs live in logs/traces, never as high-cardinality metric labels.
- [ ] Raw SQL++ params, bodies, and warnings are sanitized and redacted.
- [ ] p50/p95/p99 metrics track operation/engine/outcome.
- [ ] Query/Analytics/Search Services and index lag are monitored appropriately.
- [ ] Tests cover absent metrics, warnings, errors, timeouts, and pagination.
- [ ] Integration tests run against pinned Couchbase Server and Java SDK versions.
- [ ] Heavy profiling, DDL, or risky mutations are never exposed via public endpoints.

## 40. Hands-On Exercise

Build a **Query Diagnostics Adapter** for an Orders listing endpoint.

**Part A — Queries and Metadata**

1. Inject the Spring-managed `Cluster`.
2. Write a SQL++ query against `shop.sales.orders` using `$tenantId` and a bounded `LIMIT`.
3. Call `queryOptions().metrics(true).clientContextId(...)`.
4. Return `List<OrderCard>` to the application while keeping `QueryDiagnostics` internal.
5. Log `requestId`, `clientContextId`, `status`, warning count, elapsed/execution, `resultCount`, and `resultSize` when available.
6. Remove `metrics(true)` in a test and verify no `NoSuchElementException` is thrown.
7. Compute `totalOrders` via a separate `COUNT(1)` query and compare against the data query's `resultCount`.

**Part B — Performance Diagnostics**

1. Create an index matching tenant, status, and `createdAt`.
2. Measure `QueryMetrics` on the first page vs. a deep `OFFSET` page.
3. Run `EXPLAIN` and compare plan operators before and after adding the index.
4. Enable `profile(QueryProfile.PHASES)` on a sample run.
5. Enable `TIMINGS` in a controlled environment and inspect operator latencies.
6. Compare server `elapsedTime` against a Java-side stopwatch.
7. Verify `resultSize` shrinks when switching from `SELECT o.*` to a slim projection.

**Part C — Reactive**

1. Stream `ReactiveQueryResult.rowsAsObject()` into `Flux<OrderCard>`.
2. For a small bounded page, `collectList()` first and only then call `result.metaData()`.
3. Cancel a request early and observe cancellation and missing trailing metadata.
4. Avoid `Mono.zip` patterns that pull metadata before consuming rows.
5. Never call `block()` on the WebFlux event loop.

**Part D — Differences Across Services**

1. Run `analyticsQuery(...)` and inspect `AnalyticsMetrics.processedObjects()`.
2. Run Search and inspect `SearchMetaData.metrics()` and `errors()`.
3. Simulate Search partial errors in a fault-injected test environment.
4. Build a comparison table of Query, Analytics, Search, and KV metadata.
5. Demonstrate that no single-query metadata guarantees a multi-request snapshot.

### Self-Check Questions

1. What two primary groups of information does `QueryResult` contain?
2. Why does `QueryMetaData.metrics()` return `Optional`?
3. Which option must be enabled to collect SQL++ Query Service metrics?
4. How do `elapsedTime` and `executionTime` differ per the SDK definition?
5. Why can HTTP latency exceed server execution time?
6. Can `resultCount=1` coexist with `COUNT(1) AS total=100000`?
7. Does `resultSize` equal total HTTP/TCP wire bytes?
8. Is `sortCount` equal to `IndexScan` rows scanned?
9. How do warnings differ from terminal exceptions?
10. Does `warningCount=0` prove business data is correct?
11. What purposes do `requestId` and `clientContextId` serve?
12. Should `QueryProfile.TIMINGS` be enabled on every request?
13. How does `EXPLAIN` differ from execution profiling?
14. Can `signature()` replace Java DTO validation?
15. At what point is reactive query metadata available?
16. Why can `take(10)` prevent receiving complete trailing metadata?
17. Does `AnalyticsMetaData.metrics()` return `Optional<QueryMetrics>` as well?
18. Why must Search `metaData().errors()` be checked when complete results are required?
19. Is KV `GetResult.cas()` directly related to `QueryMetrics.elapsedTime`?
20. Why should request IDs never be used as Prometheus metric labels?
21. If server elapsed time is low yet client responses are slow, what should you measure next?
22. Does metadata guarantee that a count query and a page query share one snapshot?

## 41. Official Documentation and Version Notes

- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryResult`, `QueryMetaData`, `metrics(true)`, `clientContextId`, and `profile`.
- [Java SDK API — QueryResult](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryResult.html): `rowsAsObject()`, `rowsAs(...)`, and `metaData()`.
- [Java SDK API — QueryMetaData](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryMetaData.html): status, warnings, metrics, signature, and profile.
- [Java SDK API — QueryMetrics](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryMetrics.html): elapsed/execution, resultCount/resultSize/sortCount/mutationCount/errors/warnings.
- [Java SDK API — QueryProfile](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryProfile.html): `OFF`, `PHASES`, and `TIMINGS`.
- [Java SDK API — QueryOptions](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryOptions.html): `metrics(true)`, `clientContextId`, `profile(...)`, and query settings.
- [Java SDK API — ReactiveQueryResult](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/ReactiveQueryResult.html): `Flux` rows, `Mono<QueryMetaData>`, and post-rows metadata behavior.
- [Couchbase Java SDK — Analytics](https://docs.couchbase.com/java-sdk/current/howtos/analytics-using-sdk.html): `AnalyticsResult` and metrics differences.
- [Java SDK API — AnalyticsMetaData](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/analytics/AnalyticsMetaData.html): Analytics metadata and warnings.
- [Java SDK API — AnalyticsMetrics](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/analytics/AnalyticsMetrics.html): `processedObjects` and analytics metrics.
- [Couchbase Java SDK — Search](https://docs.couchbase.com/java-sdk/current/howtos/full-text-searching-with-sdk.html): `SearchResult`, Search metadata, and partial errors.
- [Java SDK API — SearchMetaData](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/search/SearchMetaData.html): `metrics()` and `errors()`.
- [Couchbase Server — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): pre-execution query plans.
- [Couchbase Server — Query Monitoring](https://docs.couchbase.com/server/current/manage/monitor/monitoring-n1ql-query.html): Query Service operations, active/completed requests, and profiling.
- [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html) and [Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity/mapping paths and SDK extension options.

**Version limitations:** This lesson illustrates Java SDK 3.x APIs with a compatible Couchbase Server. Classes, method signatures, profiling fields, warning codes/messages, Search/Analytics metrics, and monitoring capabilities can change across SDK/Server releases. Verify against pinned dependencies and test on a real cluster; never treat JSON profiles, metadata, or sample payloads as immutable schemas to parse blindly forever. Technical/editorial Content QA takes place after authoring.

> **Key Takeaway:** Metadata answers **how a query was executed**, not **whether the business result is guaranteed accurate or up to date**. For the SQL++ Query Service, enable `metrics(true)` when needed, read `Optional<QueryMetrics>` safely, inspect warnings, request IDs, and controlled profiling. Measure client latency separately; keep Query, Analytics, Search, and KV metadata distinct; and in reactive code, **consume rows before requesting metadata**. Never substitute `resultCount` for business counts, never hide errors as empty lists, and never leak sensitive telemetry into public APIs or logs.
