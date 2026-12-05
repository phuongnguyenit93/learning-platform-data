# Tracking Slow Queries, Request IDs, and Trace Context

## 1. Context: Queries Run Slowly, but Logs Only Say “Couchbase timeout”

An order-history API sometimes responds in 80 ms and other times takes over 2 seconds. Developers see `/actuator/health` is still `UP` and KV `findById` works fine, yet `findByCustomerId` misses its SLO. The log only has:

~~~text
2026-11-25T09:10:40Z ERROR Database timeout
~~~

That message cannot answer the critical questions: **which HTTP request**, **which SQL++ statement**, **which Query Service request**, **which index/query plan**, and **which layer spent the time**? Finding the root cause requires combining request correlation, profiling, and safe observability data.

This lesson belongs to the **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module, where we build the Couchbase data access layer with document mapping, Spring Data Repositories, `CouchbaseTemplate`, and SQL++; involving buckets/scopes/collections, indexes, TTL, CAS, transactions, reactive APIs, consistency, and performance.

**After this lesson, you will be able to:**

1. Identify and properly use **HTTP request/trace IDs**, **SQL++ client context IDs**, **server Query request IDs**, and **SDK error contexts**.
2. Capture latency, timeouts, query shape, row counts, query plans, and metadata without logging customer data.
3. Know when to use `EXPLAIN`, SQL++ profiling/metrics, and active/completed request sources in the Query Service.
4. Distinguish queries slowed by GSI/scan/fetch/sort, consistency waits, load, client queues, networking, mapping, or result streaming.
5. Build Java SDK, Spring Data service, and Micrometer examples to link slow requests with trace IDs.
6. Trace across reactive streams at accurate subscription/completion times.
7. Design dashboards, alerts, and runbooks correlating application–SDK–Query–Index Service.
8. Protect PII, credentials, query parameters, and control profiling/logging overhead.

**Core message:** An ID helps *find the right request*, a measurement tells you *how slow it was*, and profiles/plans/metrics help *find the cause*. Never substitute one of the three for the others.

## 2. Running Example: Orders API and SQL++ by customerId

The application uses namespace:

~~~text
Bucket      : shop
Scope       : sales
Collection  : orders
Sample ID   : order::o-1001
~~~

Illustrative JSON document:

~~~json
{
  "customerId": "c-1001",
  "status": "PAID",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 480000
}
~~~

Endpoints:

| API | Spring Data / SDK | Couchbase Path |
| --- | --- | --- |
| `GET /orders/{id}` | `CouchbaseRepository.findById` | KV get by key |
| `GET /customers/{id}/orders` | Derived `findByCustomerId` | SQL++ via Query and usually GSI |
| `GET /orders/recent` | `CouchbaseTemplate.findByQuery` | SQL++ + converter |
| `POST /orders` | `save` / KV mutation | Data Service, possibly CAS/durability |
| `GET /orders/search` | Search API if deployed | Search index; distinct from SQL++ GSI |

Illustrative query:

~~~sql
SELECT META(o).id AS documentId,
       o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

**Note:** `customerId` may be sensitive data—do not write raw parameters into logs/traces. Name the query template `orders_by_customer_recent` and use parameter binding. In production, Spring Data-generated SQL++ may differ from the raw SDK example due to type discriminators, aliases, or projections.

## 3. One Query Has Multiple IDs: Do Not Confuse Them

| ID | Creator / Scope | What Is It Used For? |
| --- | --- | --- |
| **HTTP request ID** | Gateway/app, one HTTP request | Looking up HTTP/controller logs |
| **trace ID** | Distributed tracing system | Linking spans across services/processes |
| **span ID** | Tracing per span | Separating individual steps inside a trace |
| **SQL++ client context ID** | Supplied by client when sending Query | Correlating client requests with the Query Service |
| **Query server request ID** | Generated/recorded by Query Service | Looking up requests in Query Service, profiles/logs |
| **SDK operation/error context** | SDK per operation | Analyzing endpoints, timing, retries, timeouts |
| **Document ID / CAS** | Couchbase data model/mutation | Identifying data and version; **not** a request ID |

### 3.1. HTTP Request ID Is Not Necessarily Trace ID

A gateway may attach `X-Request-ID`; OpenTelemetry/Micrometer Tracing may generate a separate trace ID. One HTTP request can also fire multiple SQL++ queries. Therefore, maintain a **one HTTP request → many spans/DB operations** relationship rather than forcing a 1:1 map onto Query server request IDs.

### 3.2. clientContextId Is Not the Server's requestId

With SDK SQL++, the client can attach `clientContextId` for the server to echo/record per API. Server Query request ID is a different ID issued by the Query Service. When an operation succeeds and metadata has both fields, log **both** per security policy alongside your app's trace/request ID.

### 3.3. CAS and Mutation Tokens Are Not Tracing IDs

CAS detects update conflicts; mutation tokens can drive mutation-based scan consistency. Do not stuff CAS or business timestamps into `clientContextId` as if they were request IDs, and never use them as substitutes for trace IDs.

## 4. Diagram of ID Flow and Observability Data

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as Gateway / Controller
    participant S as Order Service
    participant D as Java SDK
    participant Q as Query Service
    participant I as Index Service

    C->>G: GET /customers/{id}/orders
    Note over G: httpRequestId, traceId
    G->>S: Request context / trace
    S->>D: SQL++ + clientContextId
    D->>Q: Query request + clientContextId
    Note over Q: server requestId
    Q->>I: GSI index scan
    I-->>Q: Document keys / projected data
    Q-->>D: Rows, metadata requestId
    D-->>S: QueryResult or error context
    S-->>G: API response / status
    G-->>C: Response with safe correlation ID
~~~

A request can be slow before SQL++ is sent, during Query Service execution, or after rows return (mapping/serialization). Hence logs need **timing landmarks**, not only IDs.

## 5. “Slow Query” Needs a Concrete Definition

Slow from which viewpoint?

- **HTTP slow:** total time the user waits for the API.
- **Service slow:** service logic, cache, mapper, DB, and response preparation.
- **SDK query slow:** from SDK API call until result receipt per specific instrumentation.
- **Query Service slow:** time Query Service spends processing the request per server metrics.
- **Index scan slow:** time/metrics spent scanning on the GSI path.
- **Time to first row:** important for streaming; differs from total time to read all rows.
- **Timeout:** unfinished within deadline; cannot be treated as row count = 0.

An API can be slow even when queries are fast because the application waits on a semaphore, maps a huge result, misses cache, or hits network issues. Conversely, Query Service p99 can look bad because `REQUEST_PLUS` waits for indexes to catch up with mutations while KV latency stays great.

### 5.1. “Slow” Thresholds Must Come from SLOs

Do not apply a single hardcoded threshold like “over 100 ms = slow” to every query. A KV lookup by ID, a `LIMIT 20` list query, and an analytical aggregate have different latency targets. Define SLOs per route and query template:

~~~text
route                      queryTemplate              SLO
GET /orders/{id}           kv_get_order               separate
GET /customers/{id}/orders orders_by_customer_recent  separate
GET /reports/sales         sales_report               separate
~~~

This is a definition framework, **not actual benchmark numbers**.

## 6. Latency Chain: Application, SDK, Query, and Index

~~~text
t0  HTTP request arrives at application
t1  Service method starts
t2  Waits on application concurrency/admission gate
t3  Repository/SDK query call begins
t4  SDK dispatch / network
t5  Query Service executes query / GSI scan / Data fetch
t6  SDK receives metadata/rows per API
t7  Spring Data mapping + app postprocessing finish
t8  HTTP response completes
~~~

Several quantities:

\[
L_{\mathrm{http}}=t_8-t_0
\]

\[
W_{\mathrm{admission}}=t_3-t_2
\]

\[
L_{\mathrm{app\_db}}=t_7-t_3
\]

**Do not blindly add** HTTP duration to SDK/server durations — intervals overlap. `t4` and `t5` are not always directly captured by `System.nanoTime()` in the app; you need traces/Query Service metrics and profiles to look deeper.

### 6.1. Monotonic Clock for Durations

~~~java
long startedNs = System.nanoTime();
try {
    return repository.findByCustomerId(customerId);
} finally {
    long elapsedNs = System.nanoTime() - startedNs;
    // Record to Timer/histogram; do not log customerId.
}
~~~

`System.nanoTime()` is suited for measuring duration within a single process. Use UTC wall-clock time for timestamps, never subtracting wall-clock times across nodes with unknown clock skew and treating it as exact latency.

### 6.2. Result Parsing May Fall Outside Duration If the Timer Is Misplaced

An SDK call may return `QueryResult`, and code processes `rowsAsObject()` or mapping afterward. If a timer wraps only the query call and omits row materialization, the recorded duration will not equal the total time the app takes to produce the result list. Place timers intentionally.

## 7. Generating a Controlled clientContextId for SQL++

The Java SDK 3.x supports passing `clientContextId` via `QueryOptions` in compatible versions. The value should be an **opaque** ID containing no customer name, JWT, or SQL++ parameters.

Example using a random ID per Query operation:

~~~java
import java.util.UUID;

String clientContextId =
        "orders-query-" + UUID.randomUUID();
~~~

Production designs may prepend a short, non-sensitive request/span prefix, but:

- Never use email, user ID, or raw order ID.
- Never use trace ID as a metric label if cardinality is high.
- Never allow untrusted external clients to inject arbitrary strings into diagnostics/logging.
- Never store this ID as a business primary key.
- An HTTP request running multiple DB operations needs **multiple clientContextIds**, or an operation sequence suffix to avoid collisions.

### 7.1. Why Use clientContextId Instead of Only Logging Trace ID?

Trace ID belongs to your application's tracing system; the Query Service does not automatically know that correlation unless passed through a supported mechanism. Client context ID is a Query protocol field built to locate requests from the Query Service side. It is the **bridge** between application logs and Query engine diagnostics.

## 8. Java SDK: SQL++ with clientContextId, Metadata, and Timeout

The example below targets SDK 3.x supporting the shown methods; verify exact dependency versions before production use.

~~~java
import java.time.Duration;
import java.util.UUID;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public final class OrderHistoryDao {
    private static final String SQL = """
        SELECT META(o).id AS documentId,
               o.status, o.createdAt
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.customerId = $customerId
        ORDER BY o.createdAt DESC
        LIMIT 20
        """;

    private final Cluster cluster;

    public OrderHistoryDao(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult findRecent(String customerId) {
        String clientId = "orders-" + UUID.randomUUID();

        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .clientContextId(clientId)
                .scanConsistency(QueryScanConsistency.NOT_BOUNDED)
                .timeout(Duration.ofSeconds(2));

        return cluster.query(SQL, options);
    }
}
~~~

**Result:** When the query succeeds, `QueryResult.metaData()` can extract the Query Service `requestId` and client context details if provided by your SDK/version. Conceptual example:

~~~java
QueryResult result = dao.findRecent(customerId);

String serverRequestId = result.metaData().requestId();

// clientContextId can be retained in the caller scope
// and/or read from metadata per your SDK version's API.
// Do not log JSON rows or parameters due to sensitive data.
~~~

### 8.1. Watch the ID Handoff Point

In production, keep `clientId` in the same execution scope as the query (or a dedicated context/wrapper). Never generate a UUID in the caller and forget to pass it into `QueryOptions`; and never generate a fresh ID when logging success so logs and server records fail to match.

### 8.2. Same Query May Repeat with Different clientContextIds

`clientContextId` is a **per-invocation** correlation tag. Do not set a single static ID like `"orders-query"` for every request and expect it to pinpoint one incident. A fixed query template name is a separate field, such as `queryShape=orders_by_customer_recent`.

### 8.3. Do Not Treat the SDK Snippet Above as Complete Instrumentation

A timeout can occur **before any `QueryResult` exists**, meaning no `requestId()` metadata is available via the success path. You need exception/error-context logging and client-side correlation IDs **even when queries fail**. That is why the ID must be generated and retained before dispatch.

## 9. Three Fields to Log Together When SQL++ Succeeds

An illustrative application-defined record:

~~~text
ts=2026-11-25T09:10:40Z
route=GET /customers/{id}/orders
traceId=4ab6...   (opaque)
requestId=req-174  (HTTP app ID)
db.service=query
db.operation=sqlpp
db.queryShape=orders_by_customer_recent
db.clientContextId=orders-...  (opaque)
db.serverRequestId=...         (when metadata available)
db.keyspace=shop.sales.orders
db.consistency=NOT_BOUNDED
db.rows=20
db.durationMs=78
db.outcome=success
~~~

This is **not default SDK logging**, and values merely illustrate structure. In real deployments, use structured/JSON logging and restrict sensitive fields by role.

### 9.1. When a Query Times Out

Without a successful `QueryResult`, the server request ID metadata cannot be read via the success path. Instead log:

~~~text
traceId=...
db.clientContextId=...
db.queryShape=orders_by_customer_recent
db.service=query
db.durationMs=2001
db.outcome=timeout
db.exceptionClass=<actual exception class name>
~~~

If the SDK exception/error context includes a server-side request ID or endpoint information, extract supported fields for your version and **redact**. Never fabricate a fake server request ID to fill the gap.

## 10. Distinguishing Server Request ID from HTTP Gateway Request ID

Both IDs may carry a “request ID” label in logs:

| Context | Recommended Name in Your System |
| --- | --- |
| Reverse proxy/ingress | `http.requestId` |
| Distributed trace | `trace.id`, `span.id` |
| SQL++ client-provided context | `db.query.clientContextId` |
| Query Service generated | `db.query.serverRequestId` |
| SDK operation context | `db.sdk.operationId` if actually provided by SDK |

**Namespaced** naming prevents dashboards from joining mismatched fields. Do not assume an ingress `X-Request-ID` header is automatically preserved verbatim by the Couchbase Query Service; pass context through a supported mechanism.

### 10.1. HTTP and SQL++ Have Different Cardinality

One HTTP request can execute 0, 1, or many KV/Query operations. When correlation is needed, record each operation as its own span/event sharing the trace ID with its own `clientContextId`. Avoid overwriting everything into one `lastQueryId` field and accidentally losing earlier queries in the request.

## 11. Slow Logging at the Application Boundary with a Timer

Measuring latency at the application layer shows how long callers actually wait around Repository/Template calls. The following illustrates synchronous code controlling timing boundaries:

~~~java
import java.time.Duration;
import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public final class OrderHistoryService {
    private static final Logger log =
            LoggerFactory.getLogger(OrderHistoryService.class);

    private final OrderRepository repository;
    private final MeterRegistry meters;

    public OrderHistoryService(
            OrderRepository repository,
            MeterRegistry meters) {
        this.repository = repository;
        this.meters = meters;
    }

    public List<OrderDocument> history(String customerId) {
        Timer.Sample sample = Timer.start(meters);
        long started = System.nanoTime();
        String outcome = "success";

        try {
            return repository.findByCustomerId(customerId);
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000;

            sample.stop(Timer.builder("app.db.query.duration")
                    .tags("service", "query",
                          "queryShape", "orders_by_customer",
                          "outcome", outcome)
                    .publishPercentileHistogram()
                    .register(meters));

            if (elapsedMs >= 500) {
                log.warn(
                        "event=slow_db_call service=query"
                        + " queryShape=orders_by_customer"
                        + " durationMs={} outcome={}",
                        elapsedMs, outcome);
            }
        }
    }
}
~~~

**Notes:**

- `500 ms` is purely an **illustrative threshold**, not a standard Couchbase SLO.
- The log contains no raw `customerId`, JSON body, or SQL++ parameters.
- `Timer.Sample` records durations for both success and exceptions, though `outcome=error` is still coarse.
- When a Repository returns an empty list because nothing matched, that can be **success**, not a Query error.
- This code does not automatically attach SQL++ `clientContextId` to derived queries. Tighter Query Service correlation requires an explicit hook/SDK path rather than assuming Repository annotations expose the same API.
- This Timer measures the **synchronous service method call**, which may include converters/mapping and does not necessarily equal server execution time.

### 11.1. Can Threshold-Based Logs Miss High Timeouts?

If an operation throws after timing out, `finally` still logs a slow event. However, if an event loop stalls, the process crashes, or the logging pipeline drops messages, not every request will be logged. Hence **aggregated metrics and traces** remain essential.

## 12. Error Classification: A Query Returning Zero Rows Differs from a Failed Query

| Outcome | Meaning | Logging Recommendation |
| --- | --- | --- |
| SQL++ returns 0 rows, allowed by HTTP contract | Query succeeded | `success`, `rowCount=0` |
| KV get key does not exist | Not found may be valid | `not_found`, not “Couchbase DOWN” |
| Query syntax/semantic error | Bad statement or schema | `query_invalid` |
| Index does not exist / offline | Query path unservable as planned | `index_unavailable` or appropriate error class |
| Permission denied | Wrong RBAC/identity | `permission` |
| Query timeout | Query did not complete within deadline | `timeout` |
| SQL++ cancelled | Client/server cancellation | `cancelled` |
| Index lagging | Freshness issue, query may succeed | Separate freshness metric |
| Cache serves stale data | Query may not have run | Cache hit/invalidation, not DB error by default |

Never use raw exception messages as metric tags due to cardinality, version drift, and potential SQL parameter leaks. Build a finite classifier from exception types/causes and unit-test it.

## 13. SQL++ Query Metrics: Use Within Scope

The Couchbase Query Service provides metrics/metadata describing query time, row counts, errors, warnings, and processing phases; exact APIs and fields depend on Server/SDK version.

When needed, SDK `QueryOptions` can request Query metrics:

~~~java
import com.couchbase.client.java.query.QueryOptions;

QueryOptions options = QueryOptions.queryOptions()
        .metrics(true);
~~~

When metadata is available:

~~~java
var metadata = result.metaData();
var metrics = metadata.metrics();

// If metrics.isPresent(), read the relevant metrics fields
// using your SDK version's API.
// Do not guess field names or units from another version.
~~~

### 13.1. Do Not Equate Query Execution Time with HTTP Time

Server query metrics use different boundaries than the SDK/application. A query can finish server execution fast while the client is slow due to networking, large output, result processing, or waiting at an application admission gate before dispatching SQL++.

### 13.2. Record Only What You Need

Useful items:

- Query duration and elapsed time per API definition.
- Result count/size if available.
- Error/warning counts.
- Index scan times or internal operator timings when profiling is enabled.
- Server Query request ID and client context ID.
- Query shape, consistency mode, keyspace, and versions.

Do not put raw query text containing customer literals into routine logs.

## 14. EXPLAIN: Inspect the Execution Plan, Not Execution Timing

SQL++ `EXPLAIN` describes the query plan and chosen index, but it is **not** a full business query run.

~~~sql
EXPLAIN
SELECT META(o).id AS documentId,
       o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = "example"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

An appropriate index to consider:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

**Use `EXPLAIN` to answer:**

1. Which named index does the query select?
2. Is the index scan overly broad?
3. Does it fetch document bodies from the Data Service?
4. Is there an expensive sort/aggregate?
5. Can the projection be covered by the index?
6. At which stage is `LIMIT` pushed down/applied in the plan?
7. Does Spring Data-generated SQL++ include type discriminators or filters differing from raw queries?

### 14.1. Never Run DDL from Health/Profiling Endpoints

`CREATE INDEX` belongs to migrations/deployments. Never auto-create/rebuild indexes just to turn a health check green, as DDL is costly and requires different privileges. In production, access `EXPLAIN`/index metadata under appropriate RBAC.

### 14.2. Plans Can Change

Changes in data distribution, statistics, server version, query text/params, or index definitions alter query plans. During a slow-query investigation, capture the plan **at or near the incident time** whenever possible; do not cite an old `EXPLAIN` and assume the server still executes identically.

## 15. Query Profiling: Observing Execution Phases

When the Query Service supports profiling, the Java SDK can request profiling per call via the corresponding API, such as `QueryProfile.TIMINGS` in Java SDK 3.x.

~~~java
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryProfile;

QueryOptions diagnosticOptions = QueryOptions.queryOptions()
        .profile(QueryProfile.TIMINGS)
        .metrics(true);
~~~

Profiles may include timings for operators such as index scan, fetch, filter, sort, and projection depending on query plan and server version. Use it to distinguish:

- Waiting on indexes / request consistency.
- Scanning many GSI entries.
- Fetching large or numerous documents.
- Sorting or aggregating over large datasets.
- Time breakdown across operators.
- Impact of result materialization and client-side handling.

**Important:** Profiling incurs overhead and adds extra data/metadata to responses. Do not leave detailed profiling enabled for **every production request permanently** without measuring overhead and logging policies. Use sampling, temporary flags, or controlled synthetic queries.

### 15.1. Reading Profile When a Query Succeeds

A `QueryResult` may provide profile metadata via the SDK API; conceptual example:

~~~java
var metadata = result.metaData();
var profile = metadata.profile();

if (profile.isPresent()) {
    // Analyze operator timings / scanned rows per
    // your running schema; avoid logging raw profiles publicly.
}
~~~

Do not force-assert `profile.isPresent() == true` if the query did not request profiling or the SDK/server version does not supply it.

### 15.2. Profile May Be Absent on Timeout

Timed-out/canceled queries or incomplete SDK responses may lack profile metadata in `QueryResult`. In those cases, rely on `clientContextId`, SDK error context, server-side completed/active requests, and metrics. **Never fabricate a profile** from client-side elapsed time.

## 16. Active and Completed Requests: Querying the Query Service

The Couchbase Query Service offers diagnostic sources such as **active requests** and **completed requests**, commonly exposed via system keyspaces `system:active_requests` and `system:completed_requests` in supported versions. Retention settings for completed requests, sampling/thresholds, field names, and access permissions vary by version.

In an authorized environment, conceptual inspection queries:

~~~sql
SELECT *
FROM system:active_requests
LIMIT 10;
~~~

~~~sql
SELECT *
FROM system:completed_requests
LIMIT 10;
~~~

**Do not copy raw results directly into public logs.** Rows may contain statement text, addresses/endpoints, client context IDs, and operational details that can be sensitive.

### 16.1. What Questions Do Active Requests Answer?

- Are any requests currently running or waiting a long time?
- Which Query Service instance do they belong to?
- Are `clientContextId`/server `requestId` present to correlate logs?
- Which statement/query shape and status/timing fields are reported?
- Are many identical requests piling up together?

### 16.2. What Questions Do Completed Requests Answer?

- Which queries recently finished (including slow queries matching retention/threshold configuration)?
- What durations, errors, result counts, or profile metadata did they have?
- Are request ID/`clientContextId` available to locate the exact application call?

**Do not assume every Query appears in completed requests.** Recording depends on configuration, slow-query thresholds, memory/retention limits, server version, and load. A request missing from the table **does not prove** it never ran.

### 16.3. Searching by ID Must Match Actual Schema Fields

Different versions/docs may use field names like `requestId`, `clientContextID`, or other conventions. Before writing SQL++ filters, inspect the real schema in an authorized environment and consult your server version docs. Never build dashboards on guessed field names.

## 17. Correlating Slow Requests with a Verifiable Workflow

When an API is reported slow, do not start by randomly querying `system:completed_requests`. Follow an orderly workflow:

1. Find `http.requestId` or `trace.id` from API responses/logs.
2. Open the trace and locate the exact DB operation span with `queryShape`.
3. Extract the `clientContextId` sent by the app via `QueryOptions`.
4. If a `QueryResult` returned successfully, grab `serverRequestId` from Query metadata.
5. Cross-reference Query Service active/completed request records by **ID, timestamp, and service instance**.
6. Inspect `EXPLAIN` and profile/metrics for that query shape/plan.
7. Compare against Query Service, GSI Index, and SDK/client metrics in the same time window.
8. Draw an evidence-based conclusion: is Query/Index slow, or is something waiting before/after the SDK?

~~~mermaid
flowchart TD
    A["HTTP requestId / traceId"] --> B["Application request log"]
    B --> C["DB span + queryShape"]
    C --> D["SQL++ clientContextId"]
    D --> E{"Has serverRequestId?"}
    E -->|Yes| F["Query Service request records"]
    E -->|No| G["SDK error context + time window"]
    F --> H["EXPLAIN, profile, and service metrics"]
    G --> H
    H --> I["Root cause / action / re-measure SLO"]
~~~

**When information is missing at any step, state the gap clearly.** For example, a query timing out before metadata arrives will not yield a `QueryResult` request ID, yet the pre-dispatch `clientContextId` remains valuable.

### 17.1. One HTTP Request Can Execute Multiple SQL++ Queries

An endpoint may run query A to fetch Orders, query B to count, and query C to verify state. They share the HTTP request's `traceId` yet carry **distinct span IDs and clientContextIds** when instrumented properly.

### 17.2. Retry IDs Do Not Necessarily Match the Initial ID

Distinguish one logical business operation with multiple application retries from SDK-level retries. One HTTP request can correspond to multiple server Query requests. Never cite a single attempt's `serverRequestId` as representing the entire logical operation when retries occur.

## 18. An SDK Wrapper with Safe Correlation

Example consolidating `clientContextId` generation, SQL++ dispatch, elapsed timing, and metadata logging at a single boundary. This is synchronous code for SDK 3.x supporting these options.

~~~java
import java.time.Duration;
import java.util.UUID;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CorrelatedOrderQueries {
    private static final Logger log =
            LoggerFactory.getLogger(CorrelatedOrderQueries.class);

    private static final String SQL = """
        SELECT META(o).id AS documentId, o.status
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.customerId = $customerId
        ORDER BY o.createdAt DESC
        LIMIT 20
        """;

    private final Cluster cluster;

    public CorrelatedOrderQueries(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult recentOrders(String customerId) {
        String clientId = "orders-" + UUID.randomUUID();
        long startNs = System.nanoTime();

        try {
            QueryResult result = cluster.query(
                    SQL,
                    QueryOptions.queryOptions()
                            .clientContextId(clientId)
                            .parameters(JsonObject.create()
                                    .put("customerId", customerId))
                            .scanConsistency(
                                    QueryScanConsistency.NOT_BOUNDED)
                            .timeout(Duration.ofSeconds(2)));

            long elapsedMs =
                    (System.nanoTime() - startNs) / 1_000_000;

            log.info("event=db_query service=query"
                    + " shape=orders_recent clientContextId={}"
                    + " serverRequestId={} elapsedMs={}"
                    + " outcome=success",
                    clientId,
                    result.metaData().requestId(),
                    elapsedMs);

            return result;
        } catch (RuntimeException failure) {
            long elapsedMs =
                    (System.nanoTime() - startNs) / 1_000_000;

            log.warn("event=db_query service=query"
                    + " shape=orders_recent clientContextId={}"
                    + " elapsedMs={} outcome=error errorClass={}",
                    clientId,
                    elapsedMs,
                    failure.getClass().getSimpleName());
            throw failure;
        }
    }
}
~~~

**Note:** The code does not log `customerId`, document bodies, query parameters, or raw SQL++ statements. On timeout without a `QueryResult`, log only `clientContextId`—**never fabricate a fake `serverRequestId`**.

### 18.1. SDK Success Differs from HTTP Success

The DAO may receive a valid `QueryResult`, yet Spring Data conversion, JSON serialization, or the controller may fail afterward. `dbQuery=success` and `httpOutcome=error` can both be true; keep measurement boundaries explicit.

### 18.2. How to Add Trace ID

Applications can obtain `traceId` from Micrometer Tracing or verified MDC configuration. Never blindly call `MDC.get("traceId")` assuming it exists across every thread/Reactive signal; verify context propagation on your Spring Boot version.

## 19. Repository and Template Differ from Direct QueryOptions

Spring Data Couchbase offers `CouchbaseRepository`, `@Query`, and `CouchbaseTemplate` to build SQL++. SDK `Cluster.query` exposes lower-level `QueryOptions` closer to the protocol.

**Do not assume** every Spring Data version lets you attach `clientContextId` to derived queries via the exact same SDK API. When needed:

1. Check which extension/options API is supported in your Spring Data version.
2. Pass context via the official hook if available.
3. If no suitable hook exists, instrument at the service/Repository boundary to record query shape, duration, and `traceId`.
4. Use the SDK directly for controlled diagnostic operations, but compare SDK SQL++ against Repository SQL++ before comparing latencies.
5. Never patch SDK internals or mutate global query settings just to force correlation.

### 19.1. Generated SQL++ May Add a Type Discriminator

The Spring Data mapper may inject type conditions. A raw SDK query returning rows does not guarantee a Repository query with the same filter returns identical results. During investigations, inspect generated SQL++/converters/`@Document` mapping and type filters before blaming GSI lag for missing data.

### 19.2. Caches May Bypass Couchbase Entirely

A `@Cacheable` hit in the service can return results without issuing SQL++. Finding no `clientContextId` in the Query Service for that HTTP request is normal. Instrument cache hit/miss and invalidation separately.

## 20. Tracing with Spring Boot and Micrometer

When an app configures Micrometer Tracing with an exporter backend, the desired trace structure looks like:

~~~text
HTTP GET /customers/{id}/orders (traceId)
  Service: customerHistory (spanId)
    cache.lookup (spanId)
    couchbase.sqlpp orders_by_customer_recent (spanId)
      event query.dispatched
      event query.completed / query.failed
~~~

This is a **target design model**; there is no guarantee every SDK/Boot version creates all spans automatically.

| Span Attribute | Should Record | Should Not Record |
| --- | --- | --- |
| Route | `/customers/{id}/orders` | URL with specific customer ID |
| Database system | `couchbase` | Login username/secret |
| Operation | `query` / `kv_get` | Raw JSON body |
| Query name | `orders_by_customer_recent` | SQL++ parameter values |
| Keyspace | `shop.sales.orders` if policy allows | Dynamic tenant ID |
| Query client context | Opaque ID in protected traces/logs | Prometheus label |
| Status | `success/timeout/permission` | Raw exception text with PII |

### 20.1. Trace Sampling and Slow Requests

Sampling bounds overhead, yet can miss a rare slow request. Even when a trace is not sampled, metrics/histograms and minimally correlated app logs remain available for alerting. If using tail-based sampling, verify backend/pipeline support and assess retention/security.

### 20.2. Never Put Request IDs in Metric Tags

`clientContextId`, `serverRequestId`, and `traceId` have high cardinality. Keep them in access-controlled logs/traces with appropriate retention; metrics should stick to finite `service`, `queryShape`, route template, and `outcome`.

## 21. Reactive WebFlux: Timers Start at Subscription

With `ReactiveCouchbaseRepository` or the reactive SDK, creating a `Mono` does not start I/O. Thus the following **measures the wrong thing**:

~~~java
long started = System.nanoTime();
Mono<OrderDocument> order = reactiveRepository.findById(id);
long elapsed = System.nanoTime() - started; // measures only Publisher creation
~~~

Wrapper example using `Mono.defer`:

~~~java
import java.util.concurrent.atomic.AtomicReference;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;

public final class ReactiveQueryTimer {
    private final MeterRegistry registry;

    public ReactiveQueryTimer(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> Mono<T> measure(
            String shape,
            Mono<T> queryPublisher) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            AtomicReference<String> outcome =
                    new AtomicReference<>("success");

            return queryPublisher
                    .doOnError(error ->
                            outcome.set("error"))
                    .doOnCancel(() ->
                            outcome.set("cancelled"))
                    .doFinally(signal ->
                        sample.stop(Timer.builder(
                                "app.couchbase.query.duration")
                                .tags("shape", shape,
                                      "outcome", outcome.get())
                                .register(registry)));
        });
    }
}
~~~

**Caveats:**

- `shape` must belong to a finite label set, never raw SQL++ text or user input.
- With `retryWhen`, wrapper placement determines whether you measure logical operations or individual attempts.
- When a `Flux` emits multiple rows, separate time-to-first-row from time-to-terminal-signal.
- `doFinally` ensures samples are recorded even on errors/cancellations.
- Some Reactor setups use other operator instrumentation; this structure illustrates the boundary.

### 21.1. MDC Does Not Automatically Cross Every Scheduler

WebFlux can switch threads; use Reactor Context or Micrometer context propagation for your version. Write integration tests proving `traceId` and `clientContextId` stay correlated across scheduler hops.

### 21.2. Never Call `block()` on the Event Loop to Fetch a Profile

A blocking `block()` inside a WebFlux event loop stalls HTTP processing and spikes tail latency. Use reactive APIs or run blocking diagnostics off the event loop with bounded concurrency/timeouts.

## 22. Timeouts Without a Server Request ID

A Query timeout may leave you with no `QueryResult`, and hence no metadata from which to extract `requestId()` via the success path.

Recommended workflow:

1. Generate an opaque `clientContextId` before the Query call.
2. Log a start event or retain the context inside your designed trace/span.
3. Pass `clientContextId` in `QueryOptions`.
4. Catch the failure, recording elapsed time and error category.
5. If the SDK error context holds useful endpoint/request details, extract them via your version's API and redact.
6. Use `clientContextId` + time window to look up Query Service active/completed requests subject to permissions and retention.
7. If no record is found, check Query Service retention/thresholds, network/dispatch, timeouts, or log sampling before concluding the request never reached the server.

**Do not assume a client timeout means the server immediately stopped executing.** Under certain cancellation/timeout modes, server-side execution may finish at a different time than the client deadline.

### 22.1. When the Application Retries

One logical call may emit additional query request IDs. If the SDK also retries internally, check retry reasons via SDK instrumentation rather than guessing attempt counts from log lines. For queries with mutating side effects, timeouts and retries demand stricter idempotency checks.

## 23. Diagnosing Types of Slow Queries

| Evidence | Hypothesis | Next Check |
| --- | --- | --- |
| Plan picks suboptimal index | GSI scan is too broad | `EXPLAIN`, index definitions |
| Many entries scanned/fetched | Low selectivity or non-covering query | Filters, index keys, projections |
| Large sort | Index does not support `ORDER BY` well | Index key order, pushdown, `LIMIT` |
| Query returns many rows | Payload and conversion take time | Pagination, row count, size |
| SDK slow while server execution fast | Client queue, retries, network, mapping | SDK spans, app admission |
| `REQUEST_PLUS` slow during high writes | Index freshness wait | GSI mutation backlog |
| Query engine `SELECT RAW 1` fast | Basic Query path healthy | Do not infer GSI query is healthy |
| One pod slow, other pods fast | Local network/CPU/GC/config | SDK diagnostics per pod |
| Empty results while KV shows Order | Query filter/type/cache/index lag | SQL++ plan, mapping, consistency |

### 23.1. `EXPLAIN` Is a Plan; Profiling Measures Execution

Do not replace profiling with `EXPLAIN`. A reasonable-looking plan can still run slowly under real data distributions/load. Conversely, one query's profile may not represent the entire distribution across varied query parameters.

### 23.2. Raw SDK Queries May Not Represent Repository Mapping

A raw `SELECT RAW META(o).id` may be covered by a GSI, whereas a Repository returning full entities must fetch bodies and deserialize. Comparing p99 between two different queries without documenting projections and converters is unfounded.

### 23.3. Pagination and Query Shape

With deep `OFFSET`, Query may process many entries before slicing the last page. Consider keyset/seek pagination where domain semantics permit, benchmarking and verifying semantics rather than swapping techniques blindly.

## 24. Consistency Can Make Queries Slower While Still Correct

| SQL++ Scan Consistency | Requirement | Latency Impact |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not wait for mutations up to request timestamp | Can be faster, allows stale indexes |
| `REQUEST_PLUS` | Waits for index to catch up to request watermark | Can be slower during backlogs |
| `consistentWith(MutationState)` | Waits for supplied mutation tokens | Scoped read-after-specific-writes |

An API creating an Order and immediately reading history may require read-after-write. Never switch `REQUEST_PLUS` to `NOT_BOUNDED` merely to improve a p99 chart if doing so breaks the freshness contract.

### 24.1. Log Consistency Mode

Logging a fixed value like `consistency=request_plus` or `not_bounded` alongside `queryShape` explains why queries with the same plan have different latencies. Never use mutation tokens as metric labels.

### 24.2. An Online Index Can Still Lag

Index Service being online does not prove the GSI has processed the latest mutation. Freshness SLOs need backlog/freshness metrics and mutation-aware tests; a fast Query Engine probe does not reflect that.

## 25. Histograms, p95/p99, and SLOs by Query Shape

Example **target framework** without fabricated benchmark numbers:

~~~text
route: GET /customers/{id}/orders
queryShape: orders_by_customer_recent
latency SLO: team-agreed threshold
availability SLO: success/error per API contract
time window: rolling 5m / 1h
consistency mode: explicitly documented
~~~

- p95/p99 must be paired with sample counts and histogram bucket resolution.
- Never average per-pod p99s to produce a fleet-wide p99.
- Timeouts/cancellations must be reported separately; success-only latency is not enough.
- Slow-query log thresholds should be separate from latency SLOs: one captures diagnostic samples, the other evaluates service health.
- At low traffic, one-minute percentiles are noisy; alerts need minimum sample/sustained-violation rules.

### 25.1. Slow Logs and Metrics Answer Different Questions

Slow logs help find **individual slow requests and their IDs**. Histograms/metrics show **frequency and distributions**. Sampling/retention may exclude some requests from logs; never cite missing log lines as proof of zero errors.

## 26. Prometheus: Example Queries for a Custom Timer

Suppose Micrometer's actual exporter converts `app.couchbase.query.duration` into these series (verify names/versions in your setup):

~~~text
app_couchbase_query_duration_seconds_bucket
app_couchbase_query_duration_seconds_count
app_couchbase_query_duration_seconds_sum
~~~

Query rate:

~~~promql
sum by (shape) (
  rate(app_couchbase_query_duration_seconds_count[5m])
)
~~~

p95 across query shapes:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, shape) (
    rate(app_couchbase_query_duration_seconds_bucket[5m])
  )
)
~~~

p99 for successful Orders queries:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(app_couchbase_query_duration_seconds_bucket{
      shape="orders_by_customer_recent",
      outcome="success"
    }[5m])
  )
)
~~~

**Note:** Histograms only exist if the Timer is configured to publish appropriate histogram/SLA buckets. Do not copy PromQL assuming exporters emit all series automatically. When plotting success-only p99, dashboards **must display timeout/error rates alongside it** to avoid fake-green SLOs.

### 26.1. Never Put `clientContextId` in Labels

Per-query IDs are unique per operation, causing cardinality explosions. Keep them in access-controlled logs/traces, never Prometheus labels. The `shape` tag must come from fixed template names.

## 27. Controlled Query Profiling and Benchmarking

Before concluding that optimizing a GSI sped up Queries:

1. Record Couchbase Server, Java SDK, Spring Data, Spring Boot, and Micrometer versions.
2. Prepare a dedicated test cluster and a dataset with representative size and skew.
3. Verify bucket/scope/collection and index definitions/online states.
4. Keep SQL++ shape, projections, pagination, and consistency mode explicit.
5. Warm up JVM/SDK and prepared query plans where applicable; separate cold start.
6. Run workloads at bounded concurrency tiers.
7. Collect SDK/app/HTTP durations, Query/Index metrics, and errors/timeouts.
8. Select representative queries for deep profiling/metrics and capture operator timings safely.
9. Record `clientContextId` and `serverRequestId` when SDK metadata is present.
10. Never drop timeout/cancelled samples from summary reports.
11. Observe recovery when load drops.
12. Repeat runs; avoid concluding from a single slow request.

### 27.1. Coordinated Omission

A load generator that sends the next request only after the previous finishes slows down when the server slows down, making latency distributions look better than a fixed arrival rate. Report actual QPS, client concurrency, and open-loop vs. closed-loop behavior in capacity studies.

### 27.2. Never Profile Every Production Request in Detail

Detailed profiling adds overhead and can put sensitive statements/metadata into logs. Use sampling or time-boxed feature flags, limit operator access, and disable after incidents.

## 28. Integration Test Verifying Query IDs with the SDK

A test against a **test Couchbase cluster**, with Query Service and a Spring Boot `Cluster` bean configured:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.UUID;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.query.QueryOptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class QueryCorrelationIT {
    @Autowired
    private Cluster cluster;

    @Test
    void queryResponseContainsServerRequestId() {
        String clientId = "it-" + UUID.randomUUID();

        var result = cluster.query(
                "SELECT RAW 1",
                QueryOptions.queryOptions()
                        .clientContextId(clientId)
                        .metrics(true));

        String serverRequestId = result.metaData().requestId();
        assertNotNull(serverRequestId);
        assertFalse(serverRequestId.isBlank());

        // clientId must match what was sent in QueryOptions;
        // do not assert serverRequestId == clientId.
    }
}
~~~

`SELECT RAW 1` only exercises the Query Engine and does not prove Orders' GSI is online. To test the real GSI, run SQL++ by `customerId` with the proper index/fixture and inspect `EXPLAIN`.

### 28.1. Unit-Testing the Query Timeout Path

A fake/mock gateway can throw a timeout before returning a `QueryResult`; assert that `clientContextId` was created/passed, and that outcome/error class/duration are logged **without touching `result.metaData()`**. Also test redaction: ensure no full `customerId`/email/token leaks into logs.

### 28.2. Never Induce Query Timeouts in Production

Fault tests for unavailable Query Service/networks must run in an isolated lab cluster with a recovery runbook. Never shut down production services just to inspect completed requests.

## 29. Runbook: Finding Root Cause from Request IDs

~~~mermaid
flowchart TD
    A["HTTP/API SQL++ slow"] --> B["Look up traceId / HTTP requestId"]
    B --> C["Find queryShape and clientContextId"]
    C --> D{"Has serverRequestId?"}
    D -->|Yes| E["Query Service request record"]
    D -->|No| F["SDK error context, time window"]
    E --> G["EXPLAIN, profile, Query/Index metrics"]
    F --> G
    G --> H{"Query/server or client/application?"}
    H -->|Server| I["GSI scan/fetch/sort/consistency"]
    H -->|Client| J["Queue/retry/network/mapping/cache"]
    I --> K["Fix and re-measure SLO"]
    J --> K
~~~

**Step-by-step on-call checklist:**

1. Identify route, timestamp, blast radius, p95/p99, and error rate.
2. Pull HTTP request ID/trace ID and find all DB spans in that request.
3. Extract `queryShape` and `clientContextId`, distinguishing multiple SQL++ calls inside one HTTP call.
4. If metadata exists, capture `serverRequestId`; on timeout, use SDK error context and timestamps.
5. Query active/completed requests according to your Query Service's real schema, retention, and permissions.
6. Capture `EXPLAIN` for the generated SQL++ of the running version.
7. Compare profile/Query metrics with Index Service backlog, Query CPU/queues, and server timings.
8. If server execution is fast while the client is slow, check SDK retries, app admission, networking, mappers, and serialization.
9. If queries wait on indexes, review consistency mode and freshness SLOs.
10. If no Query ID exists on the server, check cache hits or pre-dispatch failures instead of guessing.
11. Bound retries/concurrency, tune indexes/queries/pagination, or scale capacity based on evidence.
12. Re-measure p95/p99, errors, throughput, and business correctness after changes.
13. Turn off temporary DEBUG/profiling, redact incident artifacts, and update the runbook.

## 30. Security When Storing Query Metadata, Profiles, and Traces

A Query profile/completed request record can contain SQL++ statements, endpoints, operational details, and literal data if code fails to use parameter binding. Request IDs can also correlate customer activity across systems.

**Principles:**

- Use named parameters in SQL++.
- Log `queryShape` instead of raw statements and parameters.
- Keep `clientContextId` opaque—never embed user IDs/emails/order IDs.
- Never return query profiles or raw SDK exceptions in public HTTP responses.
- Restrict access to system keyspaces/completed requests to authorized operators.
- Enforce retention, sampling, rate limits, and auditing.
- Isolate test credentials/namespaces from production.
- Strip hosts/private IPs, TLS details, and credentials before sharing incidents.
- Use correlation IDs for customer support without exposing query data.

### 30.1. Do Not Destroy Diagnostic Value Through Over-Redaction

Preserve `queryShape`, duration, outcome, timestamp, and opaque IDs in secure channels so events remain linkable. Balance privacy with investigability rather than exposing raw SQL parameters.

## 31. Common Mistakes

1. Collapsing HTTP request ID and server Query request ID into one field.
2. Generating `clientContextId` but forgetting to pass it into `QueryOptions`.
3. Reusing the exact same `clientContextId` across thousands of SQL++ calls.
4. Logging SQL parameters or full `customerId` alongside raw statements.
5. Using `traceId`/`clientContextId`/`serverRequestId` as metric labels.
6. Logging only “Couchbase timeout” with no `queryShape`/operation.
7. Reading `QueryResult` metadata in a `catch` block when no result exists.
8. Concluding a Query never ran because completed requests had no record.
9. Seeing `SELECT RAW 1` succeed and assuming Orders' GSI is healthy.
10. Treating `EXPLAIN` as an execution profiler.
11. Leaving `QueryProfile.TIMINGS` enabled on all traffic forever.
12. Treating Query server duration and HTTP latency as having identical boundaries.
13. Dropping timeout/error samples to produce a fake-good p99.
14. Averaging per-pod p99s into a fleet p99.
15. Ignoring `REQUEST_PLUS` queries waiting on GSI backlogs.
16. Optimizing a tiny raw SDK query and assuming Repository entity mapping behaves identically.
17. Failing to separate cache hits from fresh queries.
18. Confusing empty rows with Query Service failures.
19. Failing to test WebFlux trace context propagation.
20. Timing a reactive `Mono` before subscription.
21. Ignoring stream cancellations or time-to-first-row.
22. Giving end users access to raw `system:completed_requests`.
23. Running heavy synthetic queries inside liveness/readiness.
24. Inducing network partitions in production to test timeouts.
25. Raising Query timeouts endlessly without checking query plans, capacity, or RBAC.
26. Forgetting to turn down SDK DEBUG/profiling after incidents.

## 32. Case Exercises

### A. Three IDs

An HTTP request has an HTTP request ID, a Query `clientContextId`, and a server request ID.

**Task:** Explain who generates each ID and how to link them.

**Guidance:** HTTP/gateway/app, client `QueryOptions`, and Query Service respectively; record them together in an operation event/span to correlate without forcing their values to be identical.

### B. Query Timeout Without Metadata

A developer tries to read `result.metaData().requestId()` when `cluster.query` throws.

**Guidance:** Generate `clientContextId` before the call, log start/failed events, and use error context plus server diagnostics when available; never fabricate a server request ID.

### C. `SELECT RAW 1` Fast, History Query Slow

**Guidance:** The Query Engine may be healthy while GSI/index plan/fetch/sort/consistency wait causes slowness. Use `EXPLAIN`, profiling, Index metrics, and SDK timelines.

### D. GSI Does Not Show New Order Yet

KV get sees the Order, while a `NOT_BOUNDED` query does not.

**Guidance:** Separate freshness from availability; inspect GSI updates and use `REQUEST_PLUS` or mutation-state consistency where the business requires it.

### E. Success p99 Low, Timeouts Rising

**Guidance:** The SLO cannot be considered healthy; report error rates and success-only latency separately without dropping timeouts.

### F. Trace Lost After WebFlux Scheduler Hop

**Guidance:** Use version-appropriate Reactor Context/Micrometer context propagation, and test spans and MDC end-to-end rather than assuming `ThreadLocal` propagates automatically.

### G. Query Profile Contains Customer Data

**Guidance:** Redact/mask sensitive data, enforce admin-only RBAC, retention, and sampling; never paste raw profiles into public tickets.

### H. Completed Requests Empty When Clients Are Slow

**Guidance:** Check retention/thresholds/server version, whether requests actually reached the Query Service, and SDK/client queues; an empty table alone is inconclusive.

### I. One HTTP Call Runs Three Query Requests

**Guidance:** One shared trace ID, three distinct spans/`clientContextId`s, each paired with its own server request ID when available.

### J. `LIMIT 20` Query Still Sorts Many Rows

**Guidance:** Inspect `ORDER BY`, leading index keys, plan pushdown, scan counts, and data skew; do not rely solely on `LIMIT`.

## 33. Pre-Deployment Checklist

- [ ] Slow-query SLOs defined per route/`queryShape` instead of one global threshold?
- [ ] HTTP `requestId`, `traceId`, `clientContextId`, and `serverRequestId` clearly separated?
- [ ] `clientContextId` generated before dispatch, passed in `QueryOptions`, and logged on failure?
- [ ] Each SQL++ operation gets its own correlation when one HTTP call executes multiple queries?
- [ ] Never fabricating server `requestId` on SDK timeouts?
- [ ] Traces connect Controller → Service → Repository/SDK cleanly for your version?
- [ ] Logs include `queryShape`, duration, keyspace, consistency, and outcome?
- [ ] Excluded SQL params, `customerId`, credentials, and document bodies from logs?
- [ ] Avoided using opaque request IDs as Prometheus metric tags?
- [ ] `QueryResult` `metaData`/metrics/profile read via the exact SDK version's API?
- [ ] Separated Query server execution, SDK client, app mapper, and HTTP durations?
- [ ] `EXPLAIN` run against actual generated SQL++ and current index plans?
- [ ] Profiling enabled only with bounded frequency, duration, and overhead?
- [ ] System active/completed requests governed by clear retention, RBAC, and field schemas?
- [ ] Empty completed-record lists not treated as proof a request never ran?
- [ ] Index backlog and consistency mode checked whenever Query p99 climbs?
- [ ] Cache hit/miss and mapping bugs measured/investigated separately?
- [ ] App and SDK retries have clear logical vs. attempt correlation?
- [ ] WebFlux timers start at subscription and record complete/error/cancel?
- [ ] Query shape metrics publish histograms/counts and separate timeout rates?
- [ ] Percentiles include reasonable sample counts and bucket resolution?
- [ ] Avoided averaging p99 across pods?
- [ ] Tested IDs, slow-query thresholds, and redaction in an isolated environment?
- [ ] Fault injection strictly excluded from production?
- [ ] Diagnostic system keyspaces and Query profiles kept non-public?
- [ ] Runbook includes steps linking trace IDs to server requests/profiles/plans?
- [ ] SLOs re-measured and debug/profiling disabled after incidents?

## 34. Self-Assessment Questions

**1. Is `clientContextId` the server's Query `requestId`?** No. The client sends a context ID; the Query Service issues its own ID.

**2. Why must `clientContextId` be generated before the query?** Because a timeout may return no `QueryResult` metadata, yet error logs still need a correlation ID.

**3. What does `EXPLAIN` tell you?** The query plan and selected index, not the timing of a full execution.

**4. What is query profiling for?** Inspecting execution phases/operator timings when available; it has overhead and requires proper permissions/security.

**5. Why might `completed_requests` miss the query you are looking for?** Retention, slow-query thresholds, version differences, sampling, cancellation, or the request never reaching the server.

**6. Does a fast `SELECT RAW 1` guarantee Orders' GSI is online?** No.

**7. Does a slow `REQUEST_PLUS` query prove the Query Service is down?** No; it may be waiting for GSI to catch up with mutations.

**8. When should a reactive timer start?** At the subscription that triggers I/O, ending on terminal signal/cancellation per the defined scope.

**9. Why shouldn't request IDs be put in metric labels?** Cardinality is extremely high, inflating storage and risking correlation leaks.

**10. Should you log raw SQL++ parameters for debugging?** Not in regular logs; use `queryShape` and redacted context.

## 35. Conclusion

**Tracking slow queries in Spring Data Couchbase is about connecting user experience to the exact SQL++ request and query plan.** HTTP request/trace IDs, `QueryOptions.clientContextId`, Query Service request IDs, and SDK error contexts each have their own scope; when properly linked, they pinpoint a specific query instead of leaving you with only “Database timeout”.

Safely record **query template, duration, outcome, consistency mode, and correlation IDs**; use `EXPLAIN` for plans, Query metrics/profiles to locate costly operators, active/completed requests to inspect the server side, and traces to see time spent before/after the SDK. Separate **application queues, network/retries, Query Service, Index Service, mapping, and caching**, and always report p95/p99 alongside timeout/error rates.

An operable system is one that **can trace back the exact request, explain with evidence why it was slow, fix it safely, and re-verify SLOs without leaking data or compromising consistency**.
