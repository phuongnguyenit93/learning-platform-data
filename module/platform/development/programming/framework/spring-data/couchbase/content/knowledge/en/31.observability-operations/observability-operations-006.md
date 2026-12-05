# Observing Index Load, Memory, Storage Capacity, and the Query Service

## 1. Operational Problem: KV Is Still Fast While Order Lists Are Very Slow

A Spring Boot service using **Spring Data Couchbase** has two endpoints:

- `GET /orders/{id}` reads documents directly via `CouchbaseRepository.findById`.
- `GET /customers/{id}/orders` finds Orders by `customerId`, typically executed via SQL++ through the **Query Service** and **Index Service**.

As Order creation volume rises, the second endpoint's p99 climbs from normal to several seconds or times out, while the ID-lookup endpoint still responds quickly. The dashboard only shows “Couchbase UP”, one node's memory is high, and disk usage is nearly full. You need to know whether the cause lies in **GSI update load, index scan cost, the Query Service, memory quotas, or storage capacity** — and whether those signals are truly causal or merely coincidental.

This is the topic of **“Observing Index Load, Memory, Storage Capacity, and the Query Service”**, in the **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module. The module focuses on building the Couchbase data access layer with document mapping, Repositories, `CouchbaseTemplate`, and SQL++, designing buckets/scopes/collections, indexes, TTL, CAS, transactions, reactive APIs, and operating reliably under load.

**After this lesson, you will be able to:**

1. Distinguish Data Service, Query Service, and Index Service, and know which services each API depends on.
2. Read signals for **index update load**, **index scan query load**, **backlog**, **residency/memory**, **disk/storage**, and **Query Service admission/latency**.
3. Explain why “index online”, “free memory remaining”, and “KV UP” are all insufficient to prove SQL++ queries meet SLOs.
4. Use `EXPLAIN`, SQL++ metadata/metrics, active/completed request lists, and service dashboards to investigate slow queries.
5. Design Micrometer metrics and tracing for Java SDK/Spring Data without assuming unverified SDK/Server metric names across versions.
6. Formulate alerting, capacity planning, testing/benchmarking, and incident runbooks without triggering retry loops or running DDL inside health probes.

> **Rule:** Every chart line must explicitly state its **service**, **node/index/query shape**, **unit**, **metrics source**, **time window**, and **Couchbase version** before being used as evidence.

## 2. Operational Architecture: One Cluster, Multiple Load Types

~~~mermaid
flowchart LR
    APP["Spring Data Couchbase application"] --> SDK["Java SDK"]
    SDK --> KV[("Data Service: KV")]
    SDK --> Q[("Query Service: SQL++")]
    Q --> IDX[("Index Service: GSI scans")]
    Q --> KV
    KV -.-> DCP["Mutation stream / index maintenance"]
    DCP --> IDX
    SDK --> S[("Search, if used")]
    IDX --> STORAGE["Index storage + cache"]
    KV --> DATASTORAGE["Bucket Data storage"]
~~~

This is a conceptual dependency diagram, not a substitute for your deployment's network protocol/topology diagram. For a **Global Secondary Index (GSI)**, there are two major load directions:

- **Write/update path:** mutations on the Data Service generate index maintenance work; the Index Service receives/applies index updates via the corresponding pipeline.
- **Query/scan path:** the Query Service picks an index in the plan, requests an index scan from the Index Service, optionally fetches documents from the Data Service, then filters/sorts and returns results.

**KV gets by document ID normally do not need GSIs.** Thus an Index Service backlog can coexist with healthy KV gets. Conversely, not every SQL++ query scans a GSI; for instance, `SELECT RAW 1` does not touch collection indexes.

### 2.1. Do Not Collapse Services into One Average CPU

A cluster may have dedicated Data nodes, dedicated Query nodes, dedicated Index nodes, or co-located services depending on topology. Cluster-wide average CPU may look normal even while **one Query/Index node hits a bottleneck**. Break metrics down by node, service, workload, and critical index.

### 2.2. Not Every Cluster Runs Search/Analytics/Eventing

Auxiliary services may or may not be deployed. This lesson focuses on **Data/KV, Query/SQL++, and GSI Indexes**. Search indexes and Analytics datasets have their own indexing metrics and mechanics; never use GSI residency or Query request count to conclude they are healthy.

## 3. Case Study and API Paths to Classify

Suppose bucket `shop`, scope `sales`, collection `orders` stores documents like:

~~~json
{
  "customerId": "customer-1001",
  "status": "PAID",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 485000
}
~~~

Key: `order::o-1001`.

| Use Case | API | Dependencies | Metrics to Watch |
| --- | --- | --- | --- |
| Order detail | `findById(id)` | Data/KV | KV latency, timeouts, Data nodes |
| Create Order | `repository.save(order)` | KV write, possibly CAS/durability | Write throughput/latency, conflicts, durability |
| Customer Order list | Derived `findByCustomerId` | Query + GSI, sometimes KV fetch | Query p95/p99, index scans, index backlog |
| Dynamic Order filter | `CouchbaseTemplate.findByQuery(...)` | Query/Index | Query shape, plan, result count |
| New Order appears immediately in list | KV mutation → GSI → SQL++ | Consistency and GSI updates | Index freshness, consistency wait |
| Aggregation/report | SQL++ aggregate | Query CPU/memory, index/fetch/sort | Query plan, temp/memory pressure, latency |

**Avoid a single “database latency” meter**: KV gets have a different workload from SQL++ sorting, and transactions span multiple operations unlike a single write.

## 4. Four Scopes to Check Before Reading Charts

| Scope | Question | Evidence |
| --- | --- | --- |
| **Service availability** | Are Query/Index Services running? | Endpoint health, service errors |
| **Service saturation** | Are Query/Index nodes overloaded? | CPU, memory, queues/backlog, admission/rejections |
| **Per-index health** | Is the required named GSI online, up to date, and scannable? | Index state, resident ratio, scan/update stats |
| **Functional SLO** | Does real SQL++ return accurate, sufficiently fresh data on time? | App p95/p99, Query metadata/profile, `EXPLAIN` |

**Index Service process UP** does not guarantee a named index is online. **An online index** does not guarantee updates keep up with mutations. **Query Service UP** does not guarantee `WHERE customerId = ... ORDER BY ...` meets its SLO.

### 4.1. One Symptom Can Originate in Multiple Scopes

For example, rising `Query p99` could stem from slow GSI index scans, Query Service busy sorting/aggregating, app waiting, SDK retries, networking, mapping, or large results. Place signals side by side over the same time window to eliminate hypotheses systematically.

## 5. Index Service Observability: Key Metric Groups

When monitoring a specific GSI, look for these metric **groups** in your Server metrics/console/API for your exact version:

| Group | Practical Question |
| --- | --- |
| **Index state** | Is the index online, building, deferred, errored, or another state? |
| **Index items/keys** | Do entry counts rise/fall consistently with data and predicates? |
| **Index data size** | What is the total persistent byte size of the index, and how is it changing? |
| **Memory usage/quota** | How much RAM is the Index Service using relative to its budget? |
| **Memory residency/cache** | Is the active index working set kept in memory/cache per the engine? |
| **Mutation/update throughput** | How many updates/sec is the index applying? |
| **Pending mutations/backlog** | Is pending update work growing continuously? |
| **Scan requests/latency** | How many index scans does Query Service request, and how long do they take? |
| **Disk I/O/read amplification** | Are there heavy reads/writes, high IOPS/latency, or cache misses? |
| **Storage fragmentation/compaction** | Is there compaction demand/activity or disk-space pressure? |
| **Build/rebalance progress** | Is the index building, rebalancing, failing over, or moving? |
| **Errors/rejections** | In which scope are scan/update/index availability errors occurring? |

These are **conceptual metric group names**, not a fixed list of time-series names. Couchbase Server version, edition, storage engine, and monitoring stack may use different names, units, or fields.

### 5.1. Metric Names Must Be Verified, Not Guessed

Before creating Prometheus alerts, inspect **what the actual metrics endpoint emits** and your Server edition/version schema. Do not assume a name like `couchbase_index_memory_used_bytes` always exists or that a `resident_percent` field has identical semantics across storage engines.

### 5.2. Per-Node Differs from Per-Index

Total Index Service RAM on a node does not show which index is driving load; per-index scan/size counts alone do not fully show node-wide CPU and disk saturation. Dashboards should allow drilling down from **cluster → service/node → named index → Query shape**.

## 6. Index Update Path: Write Rate and GSI Maintenance

When the app writes an Order, KV mutation success does not mean the GSI is updated instantaneously. The GSI must process the change stream and update matching index entries.

~~~mermaid
sequenceDiagram
    participant API as Orders API
    participant DATA as Data/KV
    participant PIPE as Index maintenance pipeline
    participant IDX as Index Service
    participant QUERY as Query Service

    API->>DATA: upsert Order / ACK
    DATA-->>API: mutation ACK
    DATA-->>PIPE: change notification
    PIPE->>IDX: update relevant GSIs
    QUERY->>IDX: scan by customerId
    IDX-->>QUERY: index results at serving watermark
~~~

Creating many indexes, indexing frequently mutated fields, or writing large payloads can increase index maintenance work. **Not every mutation affects every index equally**: index keys, partial predicates, and actual field values determine update work.

### 6.1. When Mutation Input Exceeds Update Capacity

If the rate of index-relevant mutations stays above what the Index Service can process, backlog/lag grows. This can manifest as:

- Index memory/disk write pressure.
- Growing mutation queues.
- Degraded index freshness.
- `REQUEST_PLUS` queries waiting longer or timing out.
- KV writes still ACKing normally because GSI consistency is a separate mechanism.

### 6.2. Do Not Compute “lag_seconds” Directly from Queue Length

A backlog of 10,000 updates does not automatically mean “10 seconds of index lag”. Time depends on throughput, key distribution, compaction/builds, concurrency, topology, and ingestion behavior. To talk about **freshness**, use actual lag/processed-timestamp metrics or synthetic write-then-query tests aligned with SLOs.

### 6.3. TTL and Write-Heavy Workloads

Document expiry/TTL changes the number of live documents and generates index state maintenance work per Server mechanics. Do not measure only `insert` rate; account for upserts, deletes, expirations, and index entry churn in real workloads.

## 7. Index Scan Path: Query Rate Differs from Update Rate

An index with few mutations can still saturate from excessive queries/scans. Separate:

| Load Type | Driven By | Usual Bottlenecks to Inspect |
| --- | --- | --- |
| **Update/ingest load** | KV mutations affecting the index | Update throughput, DCP pipeline, memory/disk writes |
| **Scan/read load** | SQL++ queries using the GSI | Scan latency/rate, cache residency, disk reads |
| **Build/rebuild load** | CREATE/BUILD INDEX, deploy/rebalance | Resource utilization, build progress, temp disk |
| **Background maintenance** | Compaction, recovery, rebalance | I/O, storage, CPU, completion state |

### 7.1. “High Index Service CPU” Does Not Tell You Which Load Caused It

The Index Service may be burning CPU on index update writes, query scans, index builds, or compaction. Compare **mutation rate**, **scan requests/sec**, and **maintenance events** over the same time window.

### 7.2. Index Scan Latency Can Drive Query p99

The Query Service issues Index Scans; if the Index Service reads many entries, suffers cache misses, or hits slow disk I/O, Query p99 climbs. Yet Query can also be slow due to post-scan sorting/fetching — use `EXPLAIN`, profiles, or server Query metrics to separate them.

### 7.3. Covering Indexes and Data Fetch

A **covering index** lets a SQL++ query return its projection from the index without fetching document bodies from Data Service, within optimizer/plan support. A Repository query returning full entities may still require Data Service fetches. Always compare **projections and actual generated SQL++**, rather than benchmarking `SELECT RAW META(o).id` and assuming every query is equally fast.

## 8. Relationship Between Update Backlog and Consistency Wait

Spring Data/Java SDK SQL++ scan consistency policies tie directly to GSI freshness:

| Mode | Execution Meaning | Observable Impact |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not require the index to catch up to the latest mutation watermark | Often avoids freshness waits, but can see stale data |
| `REQUEST_PLUS` | Requires the index to reach the request's consistency watermark | May wait on backlogs, raising latency/timeouts |
| Mutation-based `consistentWith(...)` | Waits for client-supplied mutation tokens | Useful when read-after-specific-writes is needed |

**An online GSI can still lag.** Never fix p99 by switching every query to `NOT_BOUNDED` if the app requires read-after-write or strict freshness.

### 8.1. A Query Engine Ping Cannot Measure Index Wait

`SELECT RAW 1` does not touch Orders' named GSI. When it runs fast while Repository queries time out, check index plans, GSI freshness, Query Service queues, and request consistency.

### 8.2. “Missing Data” May Simply Be Index Lag

An Order is visible via KV get by ID yet missing from `findByCustomerId` running with `NOT_BOUNDED`. Do not immediately assume the KV write failed. Check Query consistency, index state, and predicates/type mapping first.

### 8.3. Never Run Heavy `REQUEST_PLUS` Health Probes Every Few Seconds

Kubernetes probes typically run on every pod. If every probe waits for GSI catch-up during Index Service congestion, probes pile extra load onto Query/Index Service and can turn **all pods NotReady**. Keep readiness lightweight on vital dependencies; run deep freshness checks in rate-limited synthetic monitors.

## 9. Index Service Memory: Quota, Cache, Residency, and OS RAM

Several concepts are frequently conflated:

| Concept | Right Question |
| --- | --- |
| **Index Service memory quota** | Configured memory budget for the service per topology/Server version |
| **Process RSS/heap/native allocation** | How much physical RAM is the Index Service process using? |
| **Index cache usage** | Are index data/blocks cached and reused effectively? |
| **Residency metric** | Fraction of index data in memory as defined by engine/metric |
| **OS page cache** | How much disk page caching is the OS doing, and is there pressure? |
| **Node available memory** | Does the node have headroom for OS, SDK/network, and co-located services? |

**Do not draw full conclusions from a single “used RAM” number.** Index quota is a service budget; process RSS and OS page cache sit at different layers and cannot simply be added/subtracted to get “free RAM for indexes”.

### 9.1. Low Residency Does Not Automatically Mean a Broken Index

An index larger than cache can have low residency and still serve well; query cost depends on working set, access patterns, storage backend, cache hit/miss rates, and I/O latency. Low residency **paired with** high scan p99, rising disk read latency, and changing query selectivity is much stronger evidence than one residency number alone.

### 9.2. High Residency Does Not Guarantee Fast Queries

Even when an index sits mostly in memory, Query Service can burn CPU sorting/aggregating, handling large row counts, or fetching document bodies from Data Service. Check Query plans/profiles and row counts.

### 9.3. Approaching Quota

Depending on engine/version, memory pressure can increase disk access, change eviction/caching behavior, or slow index operations. Do not assume every “90% quota” scenario behaves identically; check supported Server metrics and benchmark on real topology.

## 10. Memory Sizing: Working Set Matters More Than Total Size

Ask yourself:

1. Which indexes are scanned most frequently?
2. Which key ranges are “hot” based on query filters, `customerId`, and time windows?
3. How many GSIs are maintained together on one node?
4. How much do composite/covering indexes increase index data size?
5. Do queries perform scattered random scans that hurt cache locality?
6. Does the node co-locate Index with Query/Data/other services?
7. Do rebalance/build/compaction tasks need temporary memory headroom?
8. Will customer/Order growth or retention horizons expand over the coming months?

### 10.1. Working-Set Example

A large persistent index whose queries target only recent Orders can have a small working set; conversely, a smaller index with uniformly random scans can suffer high cache misses. Thus **`size_index_disk` does not equal `memory_working_set`**.

### 10.2. Capacity Planning Requires Representative Data Testing

Tiny indexes in integration tests do not reflect production with millions of documents, continuous updates, and many tenants. Use datasets with representative distributions/selectivity, real query shapes, and realistic write/read mixes to measure latency alongside RAM/disk I/O.

## 11. Storage: Separating Data Size, Index Size, and Filesystem Usage

| Metric | Interpretation | What to Avoid |
| --- | --- | --- |
| **Bucket Data storage** | Space for data/replicas/metadata in Data Service | Treating it as total Index Service disk |
| **GSI index storage** | Space for index structures per engine and node | Double/mis-counting replicas and partitions |
| **Compaction/temp/maintenance space** | Headroom needed for background work per engine | Counting only “index bytes” and leaving zero buffer |
| **OS filesystem used/free** | Remaining capacity on the actual volume | Confusing with bucket quota or allocated bytes |
| **Read/write IOPS and latency** | Speed/cost of I/O | Looking only at percent disk used |
| **Storage growth rate** | Growth trend by retention/index count | Forecasting capacity from a single snapshot |

### 11.1. Disk Models Vary by Platform

Self-managed clusters may use local filesystems/volumes or attached storage for the Index Service. Hosted/cloud deployments may present storage, quotas, and disk I/O differently. Inspect your **actual running topology, storage engine, and version** rather than applying a storage formula from another environment.

### 11.2. Full Disk Consequences Go Beyond “Slow”

If the Index Service volume nears exhaustion, index builds, compaction, updates, or recovery can hit limits; query/index availability can suffer too. Never wait for filesystem free = 0 to alert, since maintenance/rebalance requires temporary space.

### 11.3. One Newly Added GSI Can Multiply Load

An index `(customerId, createdAt)` increases index storage and write maintenance, especially if replicated/partitioned. Adding an index helps Query plans yet carries **storage and mutation maintenance costs**; choose indexes using read SLOs **alongside** write/storage budgets.

## 12. Fragmentation and Compaction: Know Your Storage Engine

Depending on Couchbase Server version and storage backend, indexes exhibit different fragmentation and compaction/cleanup mechanics. Do not blindly enforce a rule like “compact whenever fragmentation hits 30%” across every Index engine.

Inspect:

- Index storage engine and supported maintenance modes.
- Useful disk bytes vs. allocated/fragmented bytes **per metric definition**.
- Whether compaction/cleanup runs, how long it takes, and how much extra I/O/space it uses.
- Whether index builds/rebalances run concurrently with compaction.
- Whether write rates and scan latency shift before/during/after maintenance.
- Whether sufficient disk headroom exists for failover/rebuild scenarios.

### 12.1. When Compaction Contends with Queries

If disk I/O is busy with compaction, SQL++/GSI scans may see higher latency. Yet the Query Service might also be slow due to sorting or networking even while compaction runs. Compare timings and I/O metrics rather than assuming two concurrent events are automatically causal.

### 12.2. Do Not Trigger Compaction Reflexively When p99 Degrades

Storage maintenance will not fix a missing index, bad query plan, or wrong RBAC. Establish version/engine-appropriate thresholds, preconditions, and runbooks, and assess impact on user traffic.

## 13. Query Service: Different Load Sources from the Index Service

The Query Service handles SQL++ parsing/planning/execution, orchestrates GSI scans, document fetches, filters, joins, sorts, aggregates, and returns results per plan. Load signals to observe:

| Group | Question |
| --- | --- |
| **Query request rate** | How many SQL++ requests/s by query shape? |
| **Active/running requests** | How many requests are currently executing? |
| **Queued/admission/waiting** | Are requests waiting on admission/concurrency controls? |
| **Errors/timeouts** | What are timeout/cancellation/permission/query error rates? |
| **Query elapsed/latency** | What are p50/p95/p99 by query type/phase? |
| **CPU / memory / allocation** | Are parsing, sorting, aggregation, or operators saturating resources? |
| **Result count/bytes** | Are queries returning huge payloads compared to pagination? |
| **Prepared query behavior** | Is there compile/plan churn or plan invalidation? |
| **Index scan / fetch / sort operators** | Where does time go inside the query plan? |
| **Endpoints/nodes** | Is one Query node failing or the entire service impacted? |

### 13.1. “High Query Node Memory” Needs More Context

High memory usage may come from many concurrent sorts/aggregates, large in-flight results, query plans, or resource pressure. Never diagnose a “memory leak” from a single snapshot. Inspect growth under load, garbage collection, allocations, quotas, errors, and whether memory recovers when load drops.

### 13.2. Query Queue and GSI Update Backlog Are Not the Same

- **Query request queue:** SQL++ requests waiting for admission/execution on Query Service, if supported by metrics/version.
- **GSI update backlog:** mutations waiting to be applied to indexes.
- **Application in-flight:** unfinished DB calls at the code wrapper.
- **SDK pending:** requests in client-side states exposed by the SDK.
  
These four do not map 1:1 and should never share one generic name `pendingRequests`.

## 14. Representative SQL++ Query and Composite Index

An Orders history query can be written:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

An index designed to support this filter+sort:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

**SQL++ snippets are structural examples**, not commands to run directly in production. `CREATE INDEX` belongs to approved, load-bounded migrations—never a health handler routine.

### 14.1. `EXPLAIN` Answers Which Index the Query Uses

~~~sql
EXPLAIN
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = "example"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Observe:

- Does it pick the expected named index?
- Does the index key order match `WHERE`/`ORDER BY`?
- Does it scan many more rows than it returns?
- Does it fetch document bodies because the projection is not covered?
- Is there a memory-heavy sort/aggregate?
- Can filter/sort/limit be pushed down per plan/version?
- Does Spring Data-generated SQL++ include an extra type discriminator?

**`EXPLAIN` describes the plan, not full execution timings.** To learn which operator is slow, inspect Query Service profiles/metrics from a controlled execution.

## 15. Inspecting Index Metadata and State Without DDL

In supported Couchbase Server versions, the Query Service exposes the `system:indexes` system keyspace to view index metadata/state. **Read-only** example:

~~~sql
SELECT name, state
FROM system:indexes
LIMIT 20;
~~~

With a discovery query before filtering by bucket/scope:

~~~sql
SELECT *
FROM system:indexes
LIMIT 3;
~~~

**Before using:**

1. Verify access permissions for system metadata and inspect field schemas on your real Server version.
2. Identify which index corresponds to `shop.sales.orders`; never filter using field names guessed from another release.
3. Check online/building/deferred/error states per your version's lifecycle.
4. Inspect index definitions, partial predicates, index keys, and replica/partition placements if any.
5. Inspect index metrics/console for the **named index**, not only its state.
6. Never print full metadata/topology onto public health endpoints.

### 15.1. Online Status Does Not Replace a Scan Test

An index can be online while the query planner picks another index, or while scans run very slowly. Run representative SQL++, `EXPLAIN`, and compare scan metrics.

### 15.2. An Offline Index Is a Deployment Issue, Not Something Fixed by Raising Timeouts

If the app relies on a GSI that has not been provisioned/brought online, infinite query retries will not create the index. Fix migration/deployment, add alerts and a recovery runbook; never grant DDL permissions to a business service account just so a health check can “self-heal”.

## 16. Query Metadata, Metrics, and Profile from the Java SDK

When you need a deeper view of a SQL++ request, Couchbase Java SDK 3.x offers `QueryOptions.metrics(...)` and `QueryOptions.profile(...)` in supported versions.

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryProfile;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrdersQueryDiagnostic {
    private final Cluster cluster;

    public OrdersQueryDiagnostic(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult run(String customerId) {
        String sql = """
            SELECT META(o).id AS documentId,
                   o.status, o.createdAt
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            ORDER BY o.createdAt DESC
            LIMIT 20
            """;

        return cluster.query(
                sql,
                QueryOptions.queryOptions()
                        .parameters(JsonObject.create()
                                .put("customerId", customerId))
                        .scanConsistency(
                                QueryScanConsistency.NOT_BOUNDED)
                        .metrics(true)
                        .profile(QueryProfile.TIMINGS)
                        .timeout(Duration.ofSeconds(3)));
    }
}
~~~

After receiving the result:

~~~java
QueryResult result = diagnostic.run("customer-fixture");

// Query metadata may include ID, metrics, and profile.
var meta = result.metaData();
String queryServerRequestId = meta.requestId();
var metrics = meta.metrics();
var profile = meta.profile();

// Read only fields present in your SDK version;
// do not log raw profiles or SQL parameters publicly.
~~~

### 16.1. Separate Query Service Elapsed Time from SDK/Client Elapsed Time

Server Query metadata measures according to Query engine semantics. `System.nanoTime()` around the SDK call measures a different span, potentially including bootstrap, networking, retries, response parsing, and application code depending on timer placement. **Never subtract two metrics with different clocks/boundaries and call it exact network latency.**

### 16.2. Profiling Has Overhead and May Be Sensitive

Operator timings pinpoint costly index scans/fetches/sorts, yet enabling `profile(TIMINGS)` on every production request inflates payloads and CPU cost. Use controlled trace sampling/synthetic monitors and enforce access/retention policies.

### 16.3. Timeouts May Yield No `QueryResult`

When the SDK throws before receiving metadata, do not try to read `result.metaData()`. Log the pre-dispatch client context ID, error class, and timestamp; check Query Service active/completed requests if available and authorized.

## 17. Tracking Active/Completed Requests in the Query Service

In many Couchbase Server versions, the Query Service exposes system keyspaces such as `system:active_requests` and `system:completed_requests`. With proper authorization in a controlled environment, they help inspect currently running SQL++ requests and retained completed requests.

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

**Key points to remember:**

- These system keyspaces hold **diagnostic information**, not business tables.
- Fields like `requestId`, `clientContextID`, state, elapsed/phase times, or statement may differ in name, content, and availability by Server version.
- Completed-request records have retention/threshold/size limits; do not assume every SQL++ request is stored.
- A missing request **does not prove** it never reached the Query Service.
- Multiple Query Service nodes may exist; inspect records in a scope matching how Server stores/shares them.
- Raw records can contain SQL text, parameters/endpoints/topology—restrict access and apply redaction.

### 17.1. Request IDs Link Records; They Are Not Load Metrics

Each Query request may have a server request ID, and the SDK can send a `clientContextId`. These IDs locate **one** specific query; they must not become Prometheus labels due to high cardinality.

To measure load, use **request rate, active/queued counts, duration histograms, and errors**. To investigate an incident, use **request ID + query shape + time window** to inspect profiles and logs.

### 17.2. Active Requests Are Not Full Query Queue Depth

The active/tracked requests list does not automatically equal all internal Query Service or SDK queues. When you need queue depth, fetch the exact metric supported by your version and verify its definition.

## 18. Instrumenting Query Latency at the Application Boundary with Micrometer

Alongside server metrics, a Timer around the DB call shows how long the application waits for results at that code boundary.

~~~java
import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class OrdersDbTiming {
    private final MeterRegistry meters;
    private final OrderRepository repository;

    public OrdersDbTiming(
            MeterRegistry meters,
            OrderRepository repository) {
        this.meters = meters;
        this.repository = repository;
    }

    public List<OrderDocument> byCustomer(String customerId) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";

        try {
            return repository.findByCustomerId(customerId);
        } catch (RuntimeException failure) {
            outcome = "error";
            throw failure;
        } finally {
            sample.stop(
                    Timer.builder("app.couchbase.query.duration")
                            .description("Repository query call duration")
                            .tags("service", "query",
                                  "shape", "orders_by_customer",
                                  "outcome", outcome)
                            .publishPercentileHistogram()
                            .register(meters));
        }
    }
}
~~~

*Assumption:* `OrderRepository.findByCustomerId` returns `List<OrderDocument>` synchronously and completes materialization before returning. If the Repository returns `Flux`/`Mono`, this timer **only measures Publisher creation**, not actual I/O.

### 18.1. Tags Should Form a Finite Set

Use tags `service=query`, `shape=orders_by_customer`, `outcome=error/success`. Never put `customerId`, Order IDs, raw SQL++, or exception messages in tags; they cause high cardinality and leak data.

### 18.2. A Timer Alone Does Not Identify Where Slowness Lives

A Repository Timer can encompass SDK calls, mapping/converters, and method logic. When p99 climbs, cross-check SDK spans, Query Service metrics, and `EXPLAIN`. Never conclude “Index disk is slow” solely from a wrapper Timer.

### 18.3. “0 Rows” Can Be a Success

A SQL++ query whose `WHERE` matches nothing returning an empty list can be valid. Conversely, an SDK timeout must never be caught and turned into an empty list / HTTP 200; doing so prevents error rates and latency metrics from surfacing outages.

## 19. Distinguishing Request Rate, Active, Queued, Pending, and Backlog

Similar-looking metrics with different semantics:

| Metric | Scope | Question Answered |
| --- | --- | --- |
| **HTTP requests in-flight** | Web server/app | How many HTTP requests are unfinished? |
| **DB operations in-flight** | Spring/SDK wrapper | How many DB calls are executing/awaiting results? |
| **Application admission waiting** | App semaphore/rate limiter | How many callers are waiting for a permit? |
| **SDK pending** | SDK operation lifecycle if exposed | Which requests are waiting client-side per SDK semantics? |
| **Query Service queued** | Query engine if metric exists | Are SQL++ requests waiting for admission/execution? |
| **Query Service active** | Query engine | How many requests are tracked/running? |
| **Index scan requests** | Index Service | How many scans are sent to named indexes? |
| **GSI mutation backlog** | Index maintenance | How many updates are unapplied/lagging? |

**Do not equate** “GSI pending mutations = 10,000” with “10,000 Query requests waiting”. Nor should you treat an app in-flight Gauge as the Query Service concurrent request count if code makes multiple DB calls per HTTP request.

### 19.1. One Query Has Multiple Waiting Stages

~~~text
HTTP request
  -> wait for application admission permit
  -> SDK dispatch / retry / network
  -> Query Service admission / execution
  -> GSI scan or freshness wait
  -> Data Service fetch
  -> Java SDK receives rows
  -> Spring Data converter/serialization
~~~

If server Query execution time is small while end-to-end is large, the issue lies before or after the server. If Query Service queues grow, examine capacity/admission and query mix—not just index memory quotas.

### 19.2. Queues Can Be 0 While the System Is Overloaded

If a rate limiter rejects immediately once permits run out, waiting queue depth stays 0 while rejected counts climb. Observe **accept/reject/timeout/active/waiting** together.

## 20. Query Memory Pressure and Memory-Heavy Operators

The Query Service can consume substantial memory when:

- Executing `ORDER BY` over large datasets where sorting is not cleanly satisfied by an index.
- Running `GROUP BY`/aggregations with many groups.
- Running `JOIN`s, nested processing, or large working sets.
- Materializing huge results or many concurrent requests.
- Churning many prepared statements/plans.
- Handling traffic bursts that spike active Query requests.

Depending on Couchbase Server version, different configurations/quotas/limits apply to the Query Service. **Do not assume a quota property exists or behaves identically across every release.** Check your exact Server/edition settings and monitor memory allocation/usage alongside errors.

### 20.1. High Query CPU with Normal Index CPU

The Query Service may be sorting/aggregating/fetching lots of data or spending time planning. Inspect operator profiles and row counts. Raising Index quota will not fix a heavy Query-node sort plan.

### 20.2. Query Memory Rising with Concurrency

If memory scales with active requests and drops when load subsides, that may be normal working memory. If it does not fall with workload, examine caches, memory management/GC, time-series metrics, and server logs before calling it a “memory leak”.

### 20.3. Do Not Tune Concurrency Blindly

Lowering concurrency can curb overload/tail latency yet lowers throughput. Raising concurrency when the Query Service is already saturated worsens queueing and timeouts. Step-test loads in a controlled lab and watch throughput, p95/p99, memory/CPU, and rejections to pick limits.

## 21. Storage Capacity and Growth: From Snapshot to Forecast

A dashboard showing only “disk used 72%” at time T does not say when space runs out. You need growth rate, reserved headroom, and operations that expand data/indexes.

Suppose on **one specific volume**:

\[
S_{\mathrm{free}}=S_{\mathrm{capacity}}-S_{\mathrm{used}}
\]

If usage grows steadily at `g` (bytes/day), a theoretical estimate is:

\[
T_{\mathrm{fill}}\approx \frac{S_{\mathrm{free}}-S_{\mathrm{reserve}}}{g}
\]

**This is only meaningful when** `g > 0`, data/quotas/volumes share the same scope, the trend is reasonably stable, and reserve covers maintenance, rebalance/build/failover per policy. Never use this formula as a guarantee the cluster will survive exactly `T` days.

### 21.1. Index Capacity Does Not Equal Document Bytes

GSI stores index key structures and metadata per the storage engine; size depends on index keys, partial/array indexes, document count, distribution, and replica/partition design. Covering indexes reduce Query fetches yet increase index bytes and maintenance work.

### 21.2. Replicas, Partitions, and Rebalance Change Storage Footprint

Index replicas improve resilience and distribute scan load in supported topologies, yet each replica requires extra storage, memory/cache, and update maintenance. Rebalance/build needs headroom; never multiply one index's size by replica count while ignoring metadata, temp space, and placement.

### 21.3. Choose Thresholds by Headroom, Not Only Percentage

“10% free disk” may suffice for a small, steady volume yet be far too little for a large index rebuild; conversely, a huge volume still holds many gigabytes even at a high percentage. Alerts should combine **free bytes, growth rate, reserve, and workload schedule**.

## 22. Correlating Query p99 with Index Service and Disk I/O

A hypothetical example:

~~~text
09:00  Write rate begins rising
09:05  Index update backlog begins rising
09:08  REQUEST_PLUS Query latency rises
09:10  Index disk write utilization/latency rises
09:11  Orders list timeout rate rises
09:15  KV get p95 remains near baseline
~~~

These numbers are an **illustrative timeline**, not real measured data.

Hypothesis: the Index Service cannot apply updates fast enough, causing SQL++ consistency waits. Still, verify further:

- Did the index scan request rate rise at the same time?
- Did Query Service queued requests, CPU, or memory increase?
- Did the storage device hit IOPS/throughput/latency limits, or is it merely writing more than usual?
- Is an index build/compaction/rebalance running?
- Did the query plan change, or did query result sizes grow?
- What do index lag metrics report for actual freshness?
- Are application timeouts/retries amplifying load?

**Never conclude causality from a single correlation.** You need query plans/profiles, resource metrics, and controlled load-reduction/optimization tests.

## 23. Recommended Dashboard: 5 Chart Groups in Investigation Order

| Group | Panels to Include | Special Notes |
| --- | --- | --- |
| **A. User impact** | HTTP throughput, 5xx, p95/p99 by route | Avoid global averages hiding one endpoint |
| **B. SDK/app access** | KV/query latency, timeouts/retries, in-flight/waiting | Document exact timer boundaries |
| **C. Query Service** | Requests/s, active/queued, p95/p99, CPU/memory, errors | Slice by Query node and query shape |
| **D. Index Service** | Named index state, scans/s, updates/s, mutation backlog, residency/cache | Separate per-index and per-node |
| **E. Storage/capacity** | Index/data disk bytes, filesystem free, disk I/O latency, compaction/build/rebalance | Separate Data and Index volumes |

### 23.1. Use a Common Time Window and Annotations

Spring request latency, index backlog, and Query CPU must be viewed **in the same time window**. Annotate deployments, DDL/migrations, index builds, rebalances, volume resizes, and server upgrades so unrelated events are not blamed on traffic.

### 23.2. Document Source, Units, and Dimensions on Every Panel

For instance, an “Index cache residency” panel should state which **Index Service metric** it reads, whether units are percent or ratio, which storage engine it applies to, and whether aggregation is per-index or per-node. Never let viewers confuse `0.7` with `0.7%` vs. `70%`.

### 23.3. Use Drill-Downs, Not Unbounded Labels

Drill down by bucket/scope/collection/named index if cardinality stays manageable. Never put per-document IDs, `customerId`, raw SQL++ parameters, or Query server `requestId` into Prometheus labels; per-request IDs belong in traces/logs.

## 24. Prometheus: Illustrating App Meters Without Pretending They Are Server Metrics

Suppose application code registers a Micrometer Timer:

~~~java
Timer.builder("app.couchbase.query.duration")
    .tags("service", "query",
          "shape", "orders_by_customer",
          "outcome", "success")
    .publishPercentileHistogram()
    .register(meterRegistry);
~~~

If the Prometheus exporter produces typical series (verify on your version):

~~~text
app_couchbase_query_duration_seconds_bucket
app_couchbase_query_duration_seconds_count
app_couchbase_query_duration_seconds_sum
~~~

**Query throughput**:

~~~promql
sum by (shape) (
  rate(app_couchbase_query_duration_seconds_count[5m])
)
~~~

**p95 query duration**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, shape) (
    rate(app_couchbase_query_duration_seconds_bucket[5m])
  )
)
~~~

**p99 of Orders shape**:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(app_couchbase_query_duration_seconds_bucket{
      shape="orders_by_customer"
    }[5m])
  )
)
~~~

### 24.1. An App Timer Is Not Server Index Backlog

The PromQL above reads **application-registered metrics**; it will never magically reveal Index storage size or Query Service queued requests. Server-side metrics must come from a Couchbase Server exporter/metrics API or compatible observability stack after verifying field names, units, permissions, and versions.

### 24.2. Never Average Histogram Percentiles

Never average per-pod p99s into a fleet-wide p99. If compatible histogram buckets are available, sum buckets by `le` and desired dimensions, then apply `histogram_quantile`. Percentiles remain noisy if sample counts are low, buckets are coarse, or windows are poorly chosen.

### 24.3. Timeouts Must Not Disappear from Dashboards

If a Timer records only successful queries, p99 can look great even while many requests time out and drop out of the sample. Measure error/timeout/cancellation rates independently, and define SLOs around logical requests and application contracts.

## 25. Alerting: Combine Load, Errors, Timing, and Storage Trends

Good alerts specify **subject, symptom, threshold, sustained duration, and runbook**. Example alert groups (do not hardcode fixed numbers for every cluster):

| Alert | Signals to Combine | Impact to Assess |
| --- | --- | --- |
| **SQL++ SLO violation** | Query p95/p99, timeouts/errors, sufficient samples | Is the Orders list impacted? |
| **Index update lag** | Sustained rising mutation backlog, update rate, consistency waits | Are read-after-write queries timing out? |
| **Index scan saturation** | Scan rate/latency, disk reads, residency/cache, and Query p99 | Which named index is hot? |
| **Index disk capacity risk** | Free bytes, growth rate, compaction/build reserve | When is capacity action needed? |
| **Query memory/CPU pressure** | Process memory/CPU, active/queued, errors | Which queries/plans are driving load? |
| **Index state degraded** | Named GSI offline/building too long, failing queries | Which capability is lost? |
| **Readiness flapping** | Pod Ready transitions, shared DB errors | Are probes causing a cascading outage? |

### 25.1. Do Not Alert on a Single Outlier Sample

A brief 95% CPU spike during a query burst is not necessarily an incident. Check time windows, backlog growth, queue length, user impact, and error budgets. Calibrate thresholds against real load baselines and capacity.

### 25.2. Alerts Must Be Actionable

An “Index disk nearly full” alert should state node/volume, index/service, free bytes, growth rate, and runbook. A “Query slow” alert should link route/query shape, p99, error rate, and access-controlled diagnostic traces/logs.

### 25.3. Separate Capacity Alerts from Immediate Failure Alerts

A disk growth trend is capacity planning; an offline named GSI causing Query failures is an active incident. Do not assign the same severity and response cadence to both.

## 26. Resource Tuning Directions Once the Bottleneck Is Proven

| Proven Bottleneck | Actions to Consider | Post-Change Verification |
| --- | --- | --- |
| Query plan uses wrong scan | Design index for filter/order/projection | `EXPLAIN`, p95/p99, index size |
| GSI update backlog under write load | Evaluate Index capacity/resources/topology | Update rate, lag, Query `REQUEST_PLUS` wait |
| High index scan misses/disk I/O | Review working set, quota, storage IOPS/latency | Scan p99, cache/residency, I/O |
| Query Service CPU/memory saturated | Lower query cost, tune Query resources/concurrency | Throughput, queued, p99/errors |
| Low Index disk/headroom | Expand capacity/retention/index cleanup per plan | Free bytes/growth, maintenance success |
| Too many indexes | Retire unused indexes via change management | Which indexes do query plans still use? |
| Oversized query results | Appropriate pagination/projections/covering indexes | Result bytes, converter time, client p99 |
| Retry storm | Add backoff/rate limits/circuit breakers | Retry rate, errors, recovery |
| Build/rebalance degradation | Schedule carefully, allocate resources, throttle concurrency per runbook | Progress and user SLOs |

### 26.1. Adding an Index Replica Does Not Make Load Vanish

Replicas improve resilience and can share read/scan load depending on layout/Server capabilities, yet each replica consumes extra storage, memory/cache, and update maintenance. Verify routing/placement, sizing, and SLAs after adding one.

### 26.2. Raising Quotas Does Not Fix a Bad Index

If the Query planner scans millions of entries for one `customerId`, adding RAM may trim some I/O but will not fix poor query/index design. Inspect `EXPLAIN` and data distribution before making capacity changes.

### 26.3. Retiring Indexes Requires Dependency Verification

An index “barely used this week” might serve monthly batch/reporting jobs. Never drop a production index solely because scan counts look low at one moment; check workload calendars, query inventories, rollback plans, and change-management approval.

## 27. Reactive WebFlux: Measure Operations When Subscribed

In Spring WebFlux, `ReactiveCouchbaseTemplate`/Repositories return `Mono`/`Flux`. Placing a Timer when **creating** a Publisher can record near-zero duration before I/O begins.

~~~java
// Wrong measurement boundary: creating a Publisher does not run the DB call.
long start = System.nanoTime();
Mono<OrderDocument> mono = reactiveRepo.findById(id);
long elapsedNs = System.nanoTime() - start;
~~~

A better measurement pattern:

~~~java
import java.util.concurrent.atomic.AtomicReference;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;

public final class ReactiveDbTimer {
    private final MeterRegistry meters;

    public ReactiveDbTimer(MeterRegistry meters) {
        this.meters = meters;
    }

    public <T> Mono<T> measure(String shape, Mono<T> source) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(meters);
            AtomicReference<String> outcome =
                    new AtomicReference<>("success");

            return source
                    .doOnError(error -> outcome.set("error"))
                    .doOnCancel(() -> outcome.set("cancelled"))
                    .doFinally(signal ->
                            sample.stop(
                                    Timer.builder(
                                            "app.couchbase.reactive.duration")
                                            .tags("service", "query",
                                                  "shape", shape,
                                                  "outcome", outcome.get())
                                            .register(meters)));
        });
    }
}
~~~

**Conditions:** `shape` is a fixed template name, never taken from input. This measures **one subscription** at this boundary; when retries/cancellations exist, wrapper placement decides whether it counts attempts or logical operations. For `Flux`, also track time-to-first-row, stream completion, and rows consumed.

### 27.1. Never Block the Event Loop Waiting for Queries

Calling `reactiveRepository.find...().block()` inside a WebFlux request can block the event loop and spike HTTP p99 even when Couchbase Query Service is not the bottleneck. Keep the chain reactive with bounded backpressure/concurrency, and avoid blocking SDK diagnostics on the event loop.

### 27.2. Never Equate Reactor In-Flight with Query Queue

A subscription awaiting I/O belongs to the application scope; it does not prove the Query Service has received or queued the request. Use dedicated SDK/server metrics for real queues.

## 28. Controlled Load Testing and Capacity Benchmarking Plan

On a lab cluster with documented topology and versions, prepare:

1. A dataset with representative document count/size, `customerId` distribution, and write/read mix.
2. Bucket/scope/collection and online named indexes.
3. A list of Query shapes and pre-test `EXPLAIN` plans.
4. Warm-up for JVM, SDK/cluster connections, and caches separate from cold-start runs.
5. Explicit write durability levels and query consistency modes, avoiding comparing mismatched semantics.
6. Bounded step increases in rate and concurrency without dangerous overload.
7. Record HTTP/SDK Query p50/p95/p99, timeouts, errors, and throughput.
8. Record Index update rate/backlog, scans, residency/cache, and memory/CPU/disk I/O.
9. Record Query active/queued, memory/CPU, and profiles for representative queries.
10. Analyze whether the Index Service behaves differently under scan-heavy vs. write-heavy loads.
11. Ramp load down and measure backlog drain and latency recovery.
12. Repeat experiments and archive dataset/version/resource configs for comparison.

### 28.1. Illustrative Workload Matrix

| Test | Workload | Goal |
| --- | --- | --- |
| KV baseline | `get` by ID | Separate Data latency from Query/Index |
| Query baseline | `WHERE customerId` + LIMIT | Observe standard Query/GSI path |
| Write-heavy | Increasing KV upsert/replace rate | Mutation backlog / update I/O |
| Read-heavy | Concurrent SQL++ scans | Index scans / cache / Query queues |
| Mixed | Concurrent Order creates and lists | Consistency wait, capacity trade-off |
| Index build | In lab/maintenance window | Build I/O, temporary storage/headroom |
| Recovery | Drop load back to baseline | Does backlog drain and p99 recover? |

### 28.2. Never Hide Errors by Dropping Timeout Samples

A benchmark with 99% fast requests and 1% severe timeouts cannot be called “fast across the workload”. Report total attempts, completed, timeouts, cancelled, retries, offered rate, achieved rate, and errors.

### 28.3. Beware of Coordinated Omission

A closed-loop load generator sending the next request only after a response arrives slows its offered load when the server slows down, making latency distributions look artificially good. In serious performance evaluations, document open-loop vs. closed-loop setup, intended arrival schedules, and measurement methodology.

## 29. Instrumentation Unit Tests: Verify the Boundary Without Real Couchbase

Before wiring a dashboard to live traffic, test **application-defined metrics**. Example with Micrometer `SimpleMeterRegistry`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class TimerContractTest {
    @Test
    void timerCountsOneCompletedOperation() {
        try (var registry = new SimpleMeterRegistry()) {
            Timer timer = Timer.builder(
                    "app.couchbase.query.duration")
                    .tags("service", "query",
                          "shape", "orders_by_customer",
                          "outcome", "success")
                    .register(registry);

            Timer.Sample sample = Timer.start(registry);
            // Fake operation, no real Couchbase call.
            String response = "OK";
            sample.stop(timer);

            assertEquals("OK", response);
            assertEquals(1L, timer.count());
        }
    }
}
~~~

This tests **the meter contract**, not SDK/Query Service latency. A real test for the wrapper in section 18 should inject a fake/mock Repository and verify:

- When the query returns a list: Timer count increments with `outcome=success`.
- When the query throws: Timer still records duration with `outcome=error`.
- A valid empty list does not become a database failure.
- Neither `customerId` nor raw SQL++ appears in metric labels.
- Across retries/multiple attempts, sample counts match **the defined boundary** without double-counting.
- Clocks/time units are consistent, and instrumentation adds no extra Couchbase workload.

### 29.1. Testing Errors Is Just as Important as Testing Success

If code only records the Timer in the success branch, time spent waiting until timeout never enters the histogram. Latency dashboards during outages then look deceptively healthy. Use `finally` for synchronous code and terminal signals for reactive code, while tracking timeout/error rates separately.

### 29.2. Never Treat a Fake Backlog as a Real Server Metric

An app-owned `AtomicInteger waiting` is neither Query Service queued requests nor GSI pending mutations. Unit tests only prove the variable/gauge is updated properly, not anything about Couchbase internal queues.

## 30. Lab Cluster Integration Tests: Measure KV, SQL++, and Index Paths Separately

Against an authorized Couchbase **test cluster** with the right bucket/scope/collection and pre-provisioned GSI, verify layer by layer:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.UUID;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class QueryAndIndexPathIT {
    @Autowired
    private Cluster cluster;

    @Test
    void queryEngineResponds() {
        var result = cluster.query("SELECT RAW 1");
        assertNotNull(result.metaData());
    }

    @Test
    void queryCanReadOrdersIndexPath() {
        String sql = """
            SELECT RAW META(o).id
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            LIMIT 1
            """;

        var result = cluster.query(
                sql,
                QueryOptions.queryOptions()
                        .parameters(JsonObject.create()
                                .put("customerId", "it-no-match")));

        assertNotNull(result.metaData());
        // Empty results are valid if the keyspace/query has an index
        // yet the sentinel customerId matches no document.
    }
}
~~~

**Limitations:**

1. `SELECT RAW 1` only checks the Query Engine; it does not prove Orders' GSI is online.
2. Field queries may pick an unexpected index; use `EXPLAIN` to verify the plan.
3. Returning 0 rows is not a query error by default.
4. Use test-only datasets/credentials. Never run DDL or shut down Index Service in production to test.
5. To test read-after-write, prepare mutation fixtures, the right consistency mode, and controlled cleanup.
6. Asserting “query must finish under X ms” in CI can be flaky under shared runner load; separate **functional smoke tests** from **benchmark/SLO tests**.

### 30.1. Testing Partial Failures in the Lab

| Simulated Incident | KV | Query Engine | Named Index Path | Expected Observation |
| --- | --- | --- | --- | --- |
| Query node unavailable | May be UP | May be DOWN | DOWN without Query path | KV does not need GSI |
| Index offline/missing | UP | `SELECT RAW 1` may be UP | DOWN/unusable | Do not mark Query Engine DOWN instead |
| Rising GSI backlog | UP | May be UP | Query freshness/latency degrades | Measure consistency |
| Index volume lacks headroom | May be UP | May be UP | Index maintenance/scans may fail | Check storage risk |
| Query node CPU/memory pressure | KV may be UP | Some requests slow | Query path degrades | Inspect admission/plan |
| App Reactor event loop stalled | Server services may be UP | Query Server normal | HTTP p99 still climbs | Separate client/app latency |

Never induce real node/network/storage failures in production. When fault injection is required, obtain operational authorization, use an isolated cluster, and follow a rollback/runbook.

## 31. Incident Analysis A: Writes Rise, Index Lags, `REQUEST_PLUS` Times Out

**Hypothetical symptoms:**

~~~text
10:00  Order KV upserts surge
10:02  Index update throughput rises
10:05  GSI pending mutations/backlog climbs continuously
10:07  REQUEST_PLUS query latency rises
10:08  Query timeouts climb
10:09  KV get stays normal, Data Service health UP
~~~

**Hypothesis:** The Index Service cannot update the GSI fast enough for the mutation stream, forcing freshness-bound queries to wait. Still, verify with:

1. Which index serves `WHERE customerId`, and are replicas/partitions involved?
2. Did `EXPLAIN` change query plans?
3. Do index update rates, backlog, and disk/memory/CPU correlate with the write rate?
4. Are Query Service queued requests rising independently, or only query execution waits?
5. Is an index build/compaction/rebalance competing for resources?
6. Are too many GSIs being maintained for the same mutation?
7. Is an application retry storm amplifying Query load?
8. Which business contract requires `REQUEST_PLUS` on that query?

**Actions to consider:** Throttle load/retries safely; optimize index count/definitions; adjust Index Service capacity/storage; reschedule builds/rebalances; align query workloads with consistency contracts. **Never** switch `REQUEST_PLUS` → `NOT_BOUNDED` silently if the business requires seeing newly written Orders immediately.

**Recovery criteria:** Mutation backlog stabilizes, Query latency and timeouts return to SLO, data freshness meets contracts, and write/KV error rates do not rise.

## 32. Incident Analysis B: Query Service Congested While GSI Is Online

**Hypothetical symptoms:**

~~~text
KV p95          near baseline
Index state     online
Index backlog   no significant increase
Query CPU       high
Query memory    rises with concurrent reports
Query p99       poor during report runs
HTTP 5xx        rises on report endpoints
~~~

Possibilities to check:

- `GROUP BY`/aggregation/sort queries create large working sets.
- Queries lack proper `LIMIT` or return tens of thousands of rows.
- Query plans use an index yet fetch many non-covered documents.
- Query Service capacity/admission is insufficient for concurrent reports.
- Reporting SQL++ queries contend with Orders list traffic.
- Network/SDK retries or app mapping also contribute.

**Remediation direction:** Compare query profiles/`EXPLAIN`, concurrency, result sizes, sorts/aggregates, and Query CPU/memory/queues. Consider throttling report concurrency, optimizing projections/indexes, isolating reporting workloads/Query resources, or precomputing reports per approved architecture. Never raise Index cache quota merely because “an index is online”.

**Recovery criteria:** Query p95/p99, timeouts, and active/queued counts return to target ranges without breaching resource quotas or result correctness.

## 33. Decision-Tree Investigation Runbook

~~~mermaid
flowchart TD
    A["SQL++ slow or timing out"] --> B["Separate KV vs SQL++ and node/route scope"]
    B --> C{"Index state valid and Query Engine responsive?"}
    C -->|No| D["Check service/topology/RBAC/index provisioning"]
    C -->|Yes| E["Inspect EXPLAIN and Query profile/metrics"]
    E --> F{"Index update backlog rising?"}
    F -->|Yes| G["Write rate, Index CPU/memory/disk, consistency wait"]
    F -->|No| H{"Index scan latency/misses high?"}
    H -->|Yes| I["Working set, resident/cache, I/O, scan selectivity"]
    H -->|No| J["Query CPU/memory/queued, sort/fetch/mapping"]
    D --> K["Fix root cause, re-measure"]
    G --> K
    I --> K
    J --> K
~~~

**Practical on-call sequence:**

1. Pinpoint timeframe and user impact: routes, query shapes, error/timeout rates, p95/p99.
2. Separate KV operations from SQL++ paths; avoid declaring all of Couchbase “DOWN”.
3. Extract request/trace/client context IDs if available, correlating with Query Service diagnostics and controlled logs.
4. Check Query Service nodes, Index Service nodes, endpoint errors, and network/TLS/RBAC.
5. Check named index state, index definitions, and `EXPLAIN` for the real query.
6. Pull Index per-index/per-node stats: scans, updates, backlog, residency/cache, memory/disk.
7. Pull Query per-node stats: active/queued, CPU/memory, latency, operator profiles, and result counts.
8. Compare Data write rate, KV get/write p95, CAS conflicts, and durability/TTL behavior.
9. Check deployments, index DDL, builds/rebalances/compaction, and volume events in the same window.
10. Separate application admission/SDK pending from Query queues and Index mutation backlogs.
11. Inspect consistency mode, especially `REQUEST_PLUS` waiting on Index Service.
12. Inspect quota vs. RSS, OS memory, filesystem free bytes, and disk I/O latency.
13. Throttle retries/concurrency or non-critical traffic during overload; avoid heavy diagnostic loops.
14. Decide whether to tune indexes, queries, capacity, topology, or storage based on evidence.
15. After remediation, measure recovery of latency, errors, backlog, disk headroom, and freshness SLOs.
16. Document metric sources/units/versions, remaining uncertainties, and preventive actions.

**Never start by mass-restarting pods or rebuilding indexes.** Those actions can amplify outages, burn headroom, and fail to fix bad query plans or RBAC.

## 34. Security and Operational Safety When Gathering Diagnostics

Sources like `system:indexes`, `system:active_requests`, `system:completed_requests`, Query profiles, and admin metrics can expose statement text, hosts/topology, index definitions, and tenant-related data.

Rules:

1. Use least privilege for monitoring identities; never grant cluster-wide admin to the Orders API.
2. Never return raw Query profiles or management payloads from public HTTP endpoints.
3. Bind SQL++ parameters; never concatenate raw `customerId` into statements.
4. Log fixed query shapes instead of raw SQL text/parameters in routine logs.
5. Never attach document IDs, customer IDs, or server request IDs to Prometheus labels.
6. Bound log/debug/profile sampling and retention; enforce audited access controls.
7. Keep synthetic queries read-only with capped rows, timeouts, and low frequency.
8. Never run index build/drop/compact/rebalance inside Kubernetes readiness handlers.
9. Never load/stress-test production clusters outside approved procedures.
10. Keep runbooks free of credentials, tokens, sensitive hostnames, and raw profiles containing PII.

### 34.1. A Health Probe Is Not a Capacity Dashboard

An `UP` on `/actuator/health` only proves the defined health check passed; it does not prove the Index Service has enough disk to rebuild or that Query p99 meets SLOs. Use continuous monitoring and separate capacity forecasting.

## 35. Misconceptions to Eliminate

1. **“KV GET is fast, so the Index Service must be healthy.”** KV by ID usually does not use GSIs.
2. **“Online index means instantaneous updates.”** Indexes can still carry backlogs.
3. **“Query Engine `SELECT RAW 1` is fast, so every SQL++ query is fast.”** Business queries have distinct indexes/fetches/sorts.
4. **“High Index Service CPU is only caused by queries.”** It can come from updates, builds, or compaction.
5. **“High Query Service CPU is only caused by Index scans.”** It can come from sorting/aggregation/planning.
6. **“Free memory remaining means no I/O issues.”** Disk latency and cache misses can still be high.
7. **“Low residency means the index is broken.”** The working set may exceed cache while still performing acceptably.
8. **“High residency guarantees fast queries.”** Query sorting and mapping still carry costs.
9. **“Index disk size equals total storage needed.”** You also need space for replicas/temp/maintenance/headroom.
10. **“Percent disk used is enough to forecast exhaustion.”** You need bytes and growth trends.
11. **“All storage engines share one compaction threshold.”** Rules vary by version and engine.
12. **“Index backlog equals Query queue.”** Those are two distinct types of work.
13. **“App in-flight equals SDK pending.”** Measurement boundaries differ.
14. **“Queue = 0 means no overload.”** The system may be rejecting requests immediately.
15. **“`REQUEST_PLUS` is slow, so switch to `NOT_BOUNDED`.”** That can break freshness contracts.
16. **“`EXPLAIN` gives actual execution time.”** It gives the plan; you need profiles/metrics for timing.
17. **“Profiling every request is free.”** It adds overhead and exposes sensitive metadata.
18. **“Raising memory quota fixes a missing index.”** Fix the plan/index first.
19. **“Adding a GSI has zero cost.”** It adds write amplification, storage, and update overhead.
20. **“Adding an index replica uses no disk.”** Replicas consume storage, memory, and maintenance.
21. **“Dropping low-scan-count indexes is always safe.”** Periodic batch/report jobs may rely on them.
22. **“A timeout means the data was not written.”** Write timeouts can be ambiguous.
23. **“404/not-found after TTL expiry means Data Service DOWN.”** It may be legitimate expiration.
24. **“Per-pod p99s can be averaged into fleet p99.”** Statistically invalid.
25. **“Creating a reactive `Mono` means the query has run.”** I/O typically starts on subscription.
26. **“Scaling out pods always fixes Index overload.”** It can add even more load onto a shared dependency.
27. **“SDK meter names are identical across all versions.”** Verify in your actual runtime.
28. **“Health probes can run heavy `REQUEST_PLUS` queries.”** Easily triggers probe storms and flapping.

## 36. Hands-On Exercises

### A. KV Healthy, SQL++ Slow

`findById` has good p99 while `findByCustomerId` times out.

**Hint:** Inspect Index/Query paths, `EXPLAIN`, Query Service queues, index scan/update load, and consistency mode. Do not call Data Service down.

### B. Rising Write Rate and Backlog

Index update throughput rises, yet backlog grows faster and `REQUEST_PLUS` queries slow down.

**Hint:** Analyze write/index update capacity, resource pressure, mutation backlog/freshness, and Index Service placement. Do not alter consistency policy without checking business needs.

### C. Index Online, Report Queries Very Slow

Query Service burns CPU/memory while GSI state is online.

**Hint:** Profile sort/aggregate/fetch/result size, Query resource limits, and concurrency—not just Index health.

### D. Residency Drops

Index residency falls from baseline while index size grows.

**Hint:** Inspect working set, query scan patterns, cache misses, disk I/O, and p99; do not assume the index is broken.

### E. Disk Usage Rises After Adding a Covering Index

**Hint:** Covering indexes cut fetches at the cost of storage and maintenance. Measure Query p99 gains against storage/Index update costs before committing.

### F. Large Mutation Backlog While Query Queue Is Low

**Hint:** Those are two separate backlogs; queries may wait on Index freshness mid-execution, or few SQL++ requests may be arriving. Check both GSI lag and `REQUEST_PLUS` latency.

### G. Query Queue Low While HTTP Timeouts Climb

**Hint:** App admission waits, SDK retries/network, mapping/result serialization, stale caches, or fail-fast errors may be responsible. Use traces over the same time window.

### H. 8% Disk Space Left

**Hint:** Insufficient data to forecast. You need free bytes, growth rate, build/compaction reserves, topology/replicas, and timeline.

### I. Two Query Pods Have Different p99s

**Hint:** Never average p99s. Aggregate compatible histogram buckets if available, or compare Query node/pod load balance and sample counts.

### J. Index Optimized, Yet App p99 Unchanged

**Hint:** Verify whether the actual query plan picked the new index, and inspect SDK/HTTP boundaries, app queues, caching, result mapping, and networking. The index improvement might not have been the primary bottleneck.

## 37. Pre-Production Monitoring Checklist

- [ ] Mapped KV, Query, and Index Service dependencies for each major use case?
- [ ] Separated service UP, per-index state, and functional Query SLOs?
- [ ] Per-node and per-named-index Index Service metrics available?
- [ ] Separated index update throughput, scan throughput, and build/maintenance load?
- [ ] Mutation backlog sources, units, and freshness SLOs clearly understood?
- [ ] `REQUEST_PLUS`/`NOT_BOUNDED`/mutation-state chosen per business requirements?
- [ ] Avoided treating an online GSI as automatically fresh?
- [ ] Measured Index cache/residency and understood storage engine semantics?
- [ ] Separated Index quota, process memory, OS page cache, and node headroom?
- [ ] Dedicated dashboard for Query Service CPU/memory/active/queued and timeouts?
- [ ] Kept app in-flight, SDK pending, Query queue, and GSI backlog separate?
- [ ] Tracked Index storage size, filesystem free bytes, growth, and disk I/O latency?
- [ ] Capacity forecasts include replicas, compaction, and build/rebalance reserves?
- [ ] Alert thresholds calibrated to real workloads and versions?
- [ ] Query metrics and profiles read with version-accurate APIs and never left on unconditionally?
- [ ] `EXPLAIN` captured for real SQL++ during investigations?
- [ ] Spring Data generated queries/type discriminators checked when needed?
- [ ] SQL++ result sizes, fetches, sorts, and pagination included in analysis?
- [ ] Clear boundaries between SDK/client and Query/server durations?
- [ ] Micrometer Timers include counts/histograms alongside error/timeout rates?
- [ ] Histogram p95/p99 never averaged across pods?
- [ ] Prometheus/Actuator metrics endpoints protected by network policies and RBAC?
- [ ] Excluded user IDs, document IDs, raw SQL++, and request IDs from metric labels?
- [ ] Reactive timing starts at subscription and ends on terminal signals?
- [ ] Reactive cancellations/retries clearly classified?
- [ ] Benchmarks cover lab cluster, representative dataset, index plan, load mix, and recovery?
- [ ] Avoided mutation-heavy synthetic checks on every readiness probe?
- [ ] Load tests preserve timeout/cancelled/rejected samples?
- [ ] Incident runbooks inspect Query/Index CPU, memory, disk, plans, and backlogs?
- [ ] SLOs and capacity headroom re-measured after optimizations?
- [ ] Dangerous DDL/rebuilds/compaction strictly kept inside change management?

## 38. Conclusion

**Observing index load, memory, storage capacity, and the Query Service requires separating metrics by the exact work performed.** Data Service serves KV, Index Service maintains GSIs from mutations and serves scans, and Query Service plans/executes SQL++—potentially absorbing heavy load from sorts, aggregates, fetches, or consistency waits. A single “database UP” indicator cannot capture those distinctions.

With **SPRING_DATA_COUCHBASE**, pair **Query p95/p99 and error rates** with **Index update/scan load**, **GSI mutation backlog**, **memory quota/residency**, **filesystem headroom/I/O**, and **Query Service active/queued/CPU/memory**. Use `EXPLAIN` with profiles/metadata to analyze plans and operator costs; use Micrometer/tracing to inspect time before and after the SDK; and use controlled benchmarks to validate index, storage, and capacity changes.

A well-operated system does not merely warn that a cluster is “filling up” or “running slow”—it pinpoints **which index is under load, which Queries are impacted, which resource limit is being approached, whether data freshness still meets contracts, and which action restores health without sacrificing correctness**.
