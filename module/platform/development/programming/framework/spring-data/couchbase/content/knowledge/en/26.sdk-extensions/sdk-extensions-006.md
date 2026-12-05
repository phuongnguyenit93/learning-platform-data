# Analytics: Data Analysis vs. Transactional Queries

In a **Spring Data Couchbase** application, Repository and `CouchbaseTemplate` typically handle near-transactional operations: reading a document by key, saving entities, updating with CAS, running business-filtered SQL++ queries, and returning responses quickly enough for UI screens or APIs. When the problem shifts to **analyzing millions of orders, joining large datasets, grouping over time, comparing revenue across segments**, or running ad hoc reports, the processing profile looks very different.

**Couchbase Analytics Service (CBAS)** is an analytical engine built for heavy query workloads like these. It features a parallel execution engine, maintains **synchronized analytical datasets** ingested from the Data Service, and executes **SQL++ for Analytics** through dedicated APIs such as `Cluster.analyticsQuery(...)` in the Couchbase Java SDK.

The most important distinction is not the method name:

> **Analytics is optimized for large-scale scanning, grouping, joining, and aggregating; the transactional KV/Query path needs latency and consistency tailored to current state operations. Analytical copies are synchronized in near real time—they are not guaranteed to be strictly up-to-the-instant at every moment.**

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase data access layer via document mapping, Repository, `CouchbaseTemplate`, and SQL++; and understanding buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **OLTP** (transactional/operational processing) from **OLAP** (analytical processing).
2. Explain the roles of the Data Service, Query Service/GSI, and Analytics Service.
3. Understand how Analytics creates/maps **Analytics collections (datasets/shadow copies)** from the Data Service and keeps them updated via ingestion.
4. Use SQL++ for Analytics for `JOIN`, `GROUP BY`, `HAVING`, aggregations, and non-entity results.
5. Call `Cluster.analyticsQuery(...)` or `Scope.analyticsQuery(...)` via the Java SDK and map `AnalyticsResult` to DTOs.
6. Configure named parameters, `readonly`, client context IDs, and `AnalyticsScanConsistency`.
7. Distinguish `AnalyticsScanConsistency.NOT_BOUNDED` from `REQUEST_PLUS`, without assuming a snapshot across multiple queries.
8. Use `cluster.reactive().analyticsQuery(...)` to stream rows without assuming reactive makes a heavy query cheap.
9. Choose the right tool for dashboards, report exports, quota/inventory checks, payments, and strict-SLA APIs.
10. Test ingestion lag, mutating data, tenant authorization, performance, failures, and environments without the Analytics Service.

## 2. Running Example: Sales Revenue Reporting

Suppose operational data resides in Couchbase:

~~~text
Bucket: shop
  |
  +-- Scope: sales
  |     +-- Collection: orders
  |     +-- Collection: refunds
  |
  +-- Scope: crm
        +-- Collection: customers
~~~

An `orders` document:

~~~json
{
  "tenantId": "tenant-01",
  "orderId": "ORD-1001",
  "customerId": "customer::42",
  "channel": "WEB",
  "status": "PAID",
  "totalCents": 245000,
  "createdAt": "2026-11-24T09:15:00.000Z"
}
~~~

A `customers` document:

~~~json
{
  "tenantId": "tenant-01",
  "segment": "LOYAL",
  "country": "VN",
  "registeredAt": "2025-02-10T10:00:00.000Z"
}
~~~

The product has two kinds of screens:

- **Checkout screen:** checks whether the current order is already `PAID`, verifies conditions, and updates via CAS/transactions if needed.
- **Analytics dashboard:** computes daily revenue by channel and customer segment over 12 months, compares quarters, and exports hundreds of thousands of rows.

Both screens read from **the same operational source**, yet require **different execution paths**. Never route every operation through Analytics simply because a query uses `SELECT` or `COUNT`.

## 3. OLTP and OLAP Differ by More Than Row Count

| Criterion | OLTP: Operational / Transactional | OLAP: Analytical |
| --- | --- | --- |
| Goal | Read, write, verify state, process orders | Aggregate trends, metrics, segments |
| Unit | Usually one/a few documents or a small filtered result | Potentially millions of documents/groups |
| Frequency | Many small, frequent requests | Fewer queries, each much heavier |
| Latency | Typically requires low, predictable latency | Can tolerate longer execution per reporting SLAs |
| Freshness | Critical for writes, permissions, money | Can tolerate bounded lag with published `asOf` |
| Indexes | KV by key; GSI for predicates/`ORDER BY` | Dedicated Analytics datasets/indexes for workloads |
| Operations | CRUD, lookup, filtering, bounded aggregation | Joins/sets/grouping/windowing/ad hoc analysis |
| Result | Entity, projection, or small DTO | Aggregate DTO, scalars, summary tables, large streams |
| Failures to handle | CAS conflicts, timeouts, durability, transactions | Long-running queries, ingestion lag, memory/disk, timeouts |
| Concurrency model | Many fast requests | Must bound concurrency of heavy queries |

**There is no magic threshold** such as "above 100,000 documents you must use Analytics." The Query Service still handles aggregations and joins well in many scenarios; Analytics is a better fit when **evidence shows heavy, complex processing or resource contention with OLTP**.

## 4. Three Read Paths That Must Not Be Conflated

~~~text
                  Application service
                         |
        +----------------+------------------+
        |                |                  |
   Repository/KV   Cluster.query(...)   Cluster.analyticsQuery(...)
        |                |                  |
   Data Service      Query Service       Analytics Service
        |                |                  |
  Active document    GSI / Index        Analytics collection
       state         Service            (shadowed dataset)
        |                |                  ^
        +----------------+                  |
             Source operational data  -- ingestion -->
~~~

Operational paths:

- `collection.get(id)`: KV by document key on the Data Service; no secondary index needed.
- `cluster.query(sql)`: **SQL++ Query Service**, typically relying on GSI/Index Service for predicates, sorting, JOINs, and aggregations.
- `cluster.analyticsQuery(sql)`: **SQL++ for Analytics**, executing against Analytics collections/datasets on the Analytics Service.

Seeing `SQL++` in both Query and Analytics does not make their syntax, query plans, or consistency semantics identical. Never just swap `query(...)` for `analyticsQuery(...)` assuming all existing SQL++ works unchanged.

## 5. What Is the Couchbase Analytics Service?

The Analytics Service is a **massively parallel processing (MPP)** engine for data analysis, supporting large scans, aggregations, JOINs, and ad hoc queries. In traditional Couchbase Server, the Analytics Service maintains **shadow copies** of selected operational data for analysis.

Notable points:

1. The application continues writing operational documents via the Data Service/Repository/KV.
2. An Analytics collection is mapped to the data source, and an **ingestion link** connects the data stream.
3. Inserts, updates, and deletes appear progressively in Analytics via ingestion.
4. Analytics runs queries over ingested analytical data to isolate heavy read workloads from operational traffic.
5. Shadow copies **do not necessarily reflect every mutation instantaneously**.
6. Analytics nodes should be deployed and sized for their own workload; do not apply small-KV-API RAM/CPU assumptions.

"Near real-time" means **low update latency by design**, not a guarantee that every query sees the latest mutation immediately under all conditions.

### Analytics Service vs. Standalone Capella Analytics / Enterprise Analytics

In the Couchbase ecosystem, product names evolve across generations:

- **Couchbase Analytics Service (CBAS)** inside self-managed Couchbase Server / Capella Operational: queried using the **operational Java SDK** via `Cluster.analyticsQuery(...)`.
- **Capella Analytics** (formerly branded **Columnar**) and standalone/next-generation Analytics offerings: have **their own SDKs and connection models** per product documentation.

This lesson **focuses primarily on CBAS within an operational cluster**. Do not blindly apply `cluster.analyticsQuery(...)` to a standalone Capella Analytics endpoint if that product requires a separate Analytics SDK. Always verify edition, deployment model, and version before choosing an API.

## 6. An Analytics Collection Is Not a KV Collection Handle

They may share the same name:

~~~text
Data Service source:
  shop.sales.orders

Analytics shadow collection:
  shop.sales.orders  (under same-name mapping)
~~~

Yet they serve **two distinct storage roles**:

| Concept | Owning Layer | Purpose |
| --- | --- | --- |
| `com.couchbase.client.java.Collection` | Java SDK Data/KV | `get`, `insert`, `replace`, `mutateIn` by key |
| Spring Data `@Collection("orders")` | Entity mapping | Selects operational KV/SQL++ collection |
| Analytics collection/dataset | Analytics Service | Dataset for analytical queries |
| Analytics ingestion link | Analytics Service | Connects source data and replication progress |
| SQL++ GSI index | Index Service | Serves the Query Service |
| Analytics index/structure | Analytics Service | Serves analytical queries per version capabilities |

Annotating a Spring Data entity with `@Collection("orders")` **does not automatically enable Analytics ingestion**. Conversely, creating an Analytics collection does not cause `repository.save(...)` to write directly into the analytical shadow copy.

## 7. Preparing the Analytics Service and Data Link

Before running examples:

1. Verify the deployment **includes the Analytics Service** and a supporting edition.
2. Ensure source collection `shop.sales.orders` exists with sample data.
3. Create or map the corresponding **Analytics collection**.
4. Connect the ingestion link from Analytics to the Data Service.
5. Wait for initial ingestion to reach an acceptable state.
6. Grant appropriate RBAC privileges to the user running Analytics queries.
7. Verify a simple query sees sample rows.

In Couchbase Server versions supporting same-keyspace mapping, a documented command is:

~~~sql
-- Run via Analytics Workbench/Analytics DDL,
-- not a SQL++ statement to update an entity in Repository.
ALTER COLLECTION `shop`.sales.orders ENABLE ANALYTICS;
~~~

Conceptually equivalent to creating an Analytics scope/collection from its source. Depending on version, administration may use **Map From Data Service**, `CREATE ANALYTICS COLLECTION`/`CREATE DATASET`, and **CONNECT** link operations.

Not every cluster can run `ALTER COLLECTION ... ENABLE ANALYTICS` if metadata, links, or edition prerequisites are unmet. In production apps, manage DDL through dedicated migrations/ops workflows—never have a controller create Analytics datasets on the first HTTP request.

### DDL Varies Across Versions

Older documentation may use **Dataverse/Dataset**, while newer documentation uses **Analytics Scope/Collection**; statements like `CREATE DATAVERSE` and `CREATE DATASET` may appear as legacy or equivalent syntax depending on Server version.

What must be verified is **which dataset is being queried** and **which Data collection it shadows**, rather than forcing one DDL syntax across every cluster.

## 8. Ingestion Model and Data Freshness

~~~text
T0  Data Service has 10,000 PAID Orders.
T1  Analytics collection has ingested 10,000 Orders.
T2  A new Order transitions to PAID; KV mutation succeeds.
T3  Analytics ingestion has not caught up yet.
T4  Analytics COUNT(PAID) may still be 10,000.
T5  Ingestion catches up.
T6  Analytics COUNT(PAID) becomes 10,001.
~~~

This is a conceptual timeline, not a millisecond latency prediction.

Many factors can prevent reports from being "instant":

- Ingestion backlog from spikes in mutation rate.
- Rebalances, failovers, or overloaded Analytics nodes.
- Disconnected links or source access errors.
- Incomplete initial ingestion.
- Queries running before relevant data is ingested.
- Dataset filters/mappings intentionally excluding some documents.
- Writers modifying documents while a query runs.

Never blame a lower `COUNT` than source on a Spring Data converter bug without checking ingestion status and dataset filters first.

## 9. Your First Query with `Cluster.analyticsQuery(...)`

Couchbase Java SDK 3.x supports:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.analytics.AnalyticsResult;
import com.couchbase.client.java.json.JsonObject;

public void runAnalyticsHello(Cluster cluster) {
    AnalyticsResult result = cluster.analyticsQuery(
            "SELECT 'hello analytics' AS greeting");

    for (JsonObject row : result.rowsAsObject()) {
        System.out.println(row.getString("greeting"));
    }

    System.out.println(
            result.metaData().metrics().executionTime());
}
~~~

This dataset-free query is ideal for verifying that the SDK and Analytics Service are reachable and active.

`AnalyticsResult` contains **rows and metadata**; it is not a Query Service `QueryResult`. Never call `repository.findAll()` and aggregate in JVM memory to "emulate" Analytics.

**Never call `Cluster.connect(...)` for every report run.** Reuse the Spring-managed `Cluster` already used by Repository/Template with unified environment, TLS, credentials, and lifecycle.

## 10. SQL++ for Analytics: Aggregation Queries

Assume the `shop.sales.orders` Analytics collection is mapped and connected. Revenue and order counts by channel:

~~~sql
SELECT o.channel AS channel,
       COUNT(*) AS orderCount,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.sales.orders AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID"
GROUP BY o.channel
ORDER BY revenueCents DESC, channel ASC;
~~~

Example output:

~~~json
[
  {
    "channel": "WEB",
    "orderCount": 8421,
    "revenueCents": 1925440000
  },
  {
    "channel": "APP",
    "orderCount": 6150,
    "revenueCents": 1099000000
  }
]
~~~

Numbers are illustrative only.

**Each row of an Analytics `GROUP BY` represents a group.** It is not a Spring Data `Order` entity and has no single document ID or CAS covering all contributing Orders.

Map results to a DTO/read model:

~~~java
public record ChannelRevenue(
        String channel,
        long orderCount,
        long revenueCents) {}
~~~

Never call `repository.save(new ChannelRevenue(...))`. If you need to persist materialized summaries, design a **dedicated report document** and write pipeline with an explicit source of truth and consistency model.

## 11. Java SDK Analytics with Named Parameters

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.analytics.AnalyticsResult;
import com.couchbase.client.java.json.JsonObject;
import java.util.List;

import static com.couchbase.client.java.analytics.AnalyticsOptions.analyticsOptions;

public List<ChannelRevenue> revenueByChannel(
        Cluster cluster,
        String tenantId) {

    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalArgumentException("tenantId required");
    }

    String sql = """
        SELECT o.channel AS channel,
               COUNT(*) AS orderCount,
               SUM(o.totalCents) AS revenueCents
        FROM `shop`.sales.orders AS o
        WHERE o.tenantId = $tenantId
          AND o.status = "PAID"
        GROUP BY o.channel
        ORDER BY revenueCents DESC, channel ASC
        """;

    JsonObject parameters = JsonObject.create()
            .put("tenantId", tenantId);

    AnalyticsResult result = cluster.analyticsQuery(
            sql,
            analyticsOptions()
                    .parameters(parameters)
                    .readonly(true));

    return result.rowsAsObject().stream()
            .map(row -> new ChannelRevenue(
                    row.getString("channel"),
                    row.getLong("orderCount"),
                    row.getLong("revenueCents")))
            .toList();
}
~~~

Key details:

1. `analyticsOptions()` comes from `com.couchbase.client.java.analytics`.
2. `$tenantId` is a **named parameter for a value**; never concatenate input into raw SQL++.
3. `readonly(true)` marks the query as read-only, helping the SDK/Server apply read-only policies.
4. `rowsAsObject()` fits because `SELECT ... AS ...` produces a JSON object per row.
5. SQL++ aliases and DTO field names must match.
6. `getLong(...)` assumes `COUNT/SUM` fit in Java `long` per schema; monetary or fractional calculations require checking types and overflow bounds.
7. `shop.sales.orders` in the query refers to the **Analytics collection** mapped from the Data source.
8. A query may scan huge numbers of source rows even when returning only two summary groups.

**Illustrative limitation:** this service method lacks custom timeouts, RBAC checks, metrics, warning inspection, and memory budgets for high-cardinality groups. Add them in production per application contracts.

## 12. SQL++ for Analytics and SQL++ for Query Are Not Identical

Both dialects share a SQL++ foundation and many common constructs: `SELECT`, `FROM`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `JOIN`, and subqueries.

However, they differ in:

- Dataset/collection naming and scoping.
- Expressing certain JOINs, `META()`/key functions, and built-in function sets.
- Data source/link management and Analytics DDL.
- Indexes, optimizers, runtime engines, and query plans.
- Request options, consistency, and result/metadata details.
- Version-specific extensions.

For instance, Query Service `USE KEYS` may need rewriting as a predicate on document metadata in Analytics per Couchbase compatibility tables. **Never copy-paste a production statement from `Cluster.query` to `analyticsQuery` assuming it is guaranteed to run.**

### Side-by-Side Comparison

Query Service:

~~~java
cluster.query(
        "SELECT COUNT(1) AS n FROM `shop`.sales.orders");
~~~

Analytics Service:

~~~java
cluster.analyticsQuery(
        "SELECT COUNT(*) AS n FROM `shop`.sales.orders");
~~~

They look nearly identical, yet:

- The first reads via the Query/Index Service over the operational collection.
- The second reads the shadowed Analytics collection.
- Data freshness, optimizers, and SLAs differ.
- Never assert both must return identical numbers right after a mutation and blame one engine if they differ.

## 13. Large JOINs Are a Strong Case for Analytics

Problem: revenue by customer segment.

In the Data Service, `orders.customerId` holds the Customer's document key, while `customers` stores `segment`. Once **both source collections are mapped into Analytics**, you can run:

~~~sql
SELECT c.segment AS segment,
       COUNT(*) AS orderCount,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.sales.orders AS o
JOIN `shop`.crm.customers AS c
  ON o.customerId = META(c).id
WHERE o.tenantId = $tenantId
  AND c.tenantId = $tenantId
  AND o.status = "PAID"
GROUP BY c.segment
ORDER BY revenueCents DESC, segment ASC;
~~~

This is an **illustrative Analytics query**: verify document ID metadata syntax and JOIN support against your actual Server version and dataset mappings. In some datasets, storing `customerId` inside both JSON bodies lets you join on regular fields rather than metadata keys.

For large workloads, Analytics's parallel architecture suits heavy JOINs and aggregations well. Yet the SQL++ Query Service also supports JOINs and aggregations; before switching, measure:

- Source dataset size and predicate selectivity.
- Total documents scanned.
- Join-key cardinality and row-explosion risk.
- RAM, CPU, and temp-disk spill.
- Query Service latency/resource contention during peak hours.
- Report SLA and tolerable ingestion lag.

### Beware of Row Multiplication

If an Order contains multiple line items and a query runs `UNNEST o.items`, `COUNT(*)` after `UNNEST` counts **line items**, no longer Orders. Likewise, `SUM(o.totalCents)` after `UNNEST` can sum the same order total multiple times.

Analytics handles big data—**it does not automatically fix faulty aggregation granularity**.

## 14. `WHERE`, `GROUP BY`, `HAVING` on Analytical Data

Example keeping only channels with at least 100 `PAID` orders:

~~~sql
SELECT o.channel AS channel,
       COUNT(*) AS orders,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.sales.orders AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID"
GROUP BY o.channel
HAVING COUNT(*) >= 100
ORDER BY revenueCents DESC, channel ASC;
~~~

- `WHERE` filters records **before aggregation**.
- `GROUP BY` forms groups.
- `HAVING` filters **aggregated groups**.
- `ORDER BY` sorts the grouped result rows.
- `LIMIT/OFFSET` (if used) truncates **output rows**; it does not make the server scan only a handful of source documents.

An aggregation report can consume substantial CPU/RAM even if the final JSON response is tiny. Adding `LIMIT 20` at the end does not mean Analytics only processes 20 orders.

## 15. `NULL`, `MISSING`, and Heterogeneous Schemas

Because Couchbase stores JSON, `totalCents` or `channel` can be:

- Absent (`MISSING`).
- Present as `null`.
- Typed differently—such as `"145000"` as a string instead of a number.
- Recorded in another currency.
- Written under a legacy schema version.

Decide upfront:

- Which rows does `COUNT(*)` count?
- How does `COUNT(o.totalCents)` skip missing/null values?
- Should `SUM` on mistyped fields be treated as a data error or skipped?
- Does `AVG` divide by total records or only valid numeric values?
- Should missing `channel` values roll into an `UNKNOWN` bucket?
- Are orders with differing currencies separated?

Example accepting only documents with a valid numeric total under the normalized schema:

~~~sql
SELECT o.channel AS channel,
       COUNT(*) AS countOrders,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.sales.orders AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID"
  AND IS_NUMBER(o.totalCents)
GROUP BY o.channel;
~~~

This query **excludes** documents with mistyped `totalCents`. If the product needs to know "how many orders have malformed data," build a separate exception report rather than silently dropping rows and claiming revenue is complete.

Store money in the smallest unit (cents/smallest currency unit per system standard) with numeric-range and currency checks. Never sum mixed currencies as if they shared one unit.

## 16. `AnalyticsScanConsistency`: Freshness Is an Explicit Choice

The Couchbase Java SDK exposes:

~~~java
import com.couchbase.client.java.analytics.AnalyticsScanConsistency;
import static com.couchbase.client.java.analytics.AnalyticsOptions.analyticsOptions;

var fastOptions = analyticsOptions()
        .scanConsistency(AnalyticsScanConsistency.NOT_BOUNDED);

var fresherOptions = analyticsOptions()
        .scanConsistency(AnalyticsScanConsistency.REQUEST_PLUS);
~~~

Per documentation:

- `NOT_BOUNDED` (typically the default): executes against currently available Analytics state without waiting for ingestion to catch up on all recent mutations.
- `REQUEST_PLUS`: tells Analytics to catch up the required datasets with available Data Service mutations up to the request point per service semantics before executing; may wait and add latency.

**Never assume** `REQUEST_PLUS` means "every report in a user session shares one snapshot." It constrains freshness for **a single query**, not across two queries executed seconds apart as a transaction.

### Example Requiring Fresher Results

~~~java
AnalyticsResult result = cluster.analyticsQuery(
        """
        SELECT COUNT(*) AS countOrders
        FROM `shop`.sales.orders AS o
        WHERE o.tenantId = $tenantId
          AND o.status = "PAID"
        """,
        analyticsOptions()
                .parameters(JsonObject.create()
                        .put("tenantId", tenantId))
                .scanConsistency(
                        AnalyticsScanConsistency.REQUEST_PLUS)
                .readonly(true));
~~~

Higher latency may be acceptable on a "Just-Closed Period Report" page, whereas a 5-minute overview dashboard can use `NOT_BOUNDED` and display its calculation timestamp.

## 17. Do Not Confuse Analytics Consistency with Query Consistency

The enum names differ:

~~~java
// SQL++ Query Service:
QueryScanConsistency.REQUEST_PLUS

// Analytics Service:
AnalyticsScanConsistency.REQUEST_PLUS
~~~

And the invocation paths differ:

~~~java
// Operational query:
cluster.query(sql, queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS));

// Analytical query:
cluster.analyticsQuery(sql, analyticsOptions()
        .scanConsistency(AnalyticsScanConsistency.REQUEST_PLUS));
~~~

Each option belongs to **a separate query engine and index pipeline**. Setting `REQUEST_PLUS` on SQL++ Query Service does not force Analytics ingestion to catch up; setting `REQUEST_PLUS` on Analytics does not change Repository `findById(...)` or KV get behavior.

Do not conflate these with:

- CAS/`@Version`: single-document concurrency control.
- Durability: write acknowledgment per durability policy.
- TTL: source document lifetime.
- Search consistency: Search index/FTS freshness.
- Cross-request snapshots: require dedicated report versioning or snapshot exports.

## 18. Two Analytics Reads Do Not Automatically Share a Snapshot

Suppose a dashboard executes:

1. Query A computes total `PAID` orders by day.
2. Query B computes top customers by revenue.
3. Query C computes channel totals.

Meanwhile, orders are being created, canceled, refunded, or expiring via TTL. The three queries can observe slightly different states due to ongoing ingestion and read timing.

Even if all three specify `REQUEST_PLUS`, **there is no default guarantee** that separate queries observe the exact same point-in-time dataset.

If the product states:

> October revenue after period close must never change, and every table in the report must reconcile to the exact same dataset.

then you must design:

- Period cutoff and source data boundaries.
- Materialized reports/snapshots with an explicit ID and version.
- Stored `asOf`, job status, provenance, and checksums/reconciliation.
- APIs reading the same `reportVersion` across all pages and widgets.
- An audited post-close adjustment (restatement) policy.

Analytics is a query processing engine; it does not replace defining **point-in-time metric correctness**.

## 19. Analytics Results Are Usually DTOs, Not Entities

A row like:

~~~json
{
  "channel": "WEB",
  "orderCount": 8421,
  "revenueCents": 1925440000
}
~~~

does not represent an `Order`. It has no:

- Single source document ID.
- Single CAS covering thousands of contributing documents.
- Full entity fields.
- Meaningful `save(...)` semantics to mutate thousands of Orders.

Therefore, `ChannelRevenue` is a **read model**. Never slap `@Document`/`@Id` onto it just to satisfy a Repository API.

If you need to store aggregated summaries for downstream reads, design a dedicated **report aggregate document** keyed by tenant/period/version with a consistent writer pipeline. A persisted materialized aggregate document is very different from a transient SQL++ Analytics row.

## 20. `AnalyticsResult` and Metadata for Observability

The SDK provides:

~~~java
AnalyticsResult result =
        cluster.analyticsQuery(statement, analyticsOptions()
                .readonly(true));

for (JsonObject row : result.rowsAsObject()) {
    // Map DTO or handle bounded stream/batch processing.
    System.out.println(row);
}

var metadata = result.metaData();

System.out.println("requestId=" + metadata.requestId());
System.out.println("clientContextId=" + metadata.clientContextId());
System.out.println("status=" + metadata.status());
System.out.println("executionTime=" +
        metadata.metrics().executionTime());
System.out.println("warnings=" + metadata.warnings());
~~~

`AnalyticsMetaData` can contain `requestId`, `clientContextId`, `status`, metrics, signature, and warnings. Do not check merely "Java threw no exception" and ignore warnings when a report requires complete data.

When logging:

- Log query class/name, `clientContextId`, and elapsed/execution time.
- Never log PII, tenant secrets, or sensitive SQL++ parameters carelessly.
- Include a shared correlation ID with the HTTP request or background job.
- Bound log size; never dump millions of result rows.
- Emit metrics to dashboards for latency, errors, lag, and resource consumption.

## 21. Named Parameters and Query Security

The SDK supports:

~~~java
AnalyticsResult result = cluster.analyticsQuery(
        """
        SELECT o.channel AS channel, COUNT(*) AS n
        FROM `shop`.sales.orders AS o
        WHERE o.tenantId = $tenantId
          AND o.createdAt >= $fromDate
        GROUP BY o.channel
        """,
        analyticsOptions()
                .parameters(JsonObject.create()
                        .put("tenantId", authenticatedTenant)
                        .put("fromDate", fromDateIso)));
~~~

This assumes `authenticatedTenant` comes from an authenticated **security context** and `fromDateIso` is consistently formatted and validated.

Named parameters are for **values**, not a valid way to pass collection names, sort fields, or arbitrary SQL++ fragments.

Never do this:

~~~java
String sql = "SELECT * FROM " + userSuppliedDataset;
~~~

unless the dataset comes from a strict internal allowlist and the SQL++ statement is constructed safely.

Multi-tenant SQL++ reports must enforce authorization predicates on **every source** (especially both sides of a JOIN), rather than relying on the SDK user having permission to read the shared dataset.

## 22. Scope and Dataset Routing via the SDK

If the Analytics collection mirrors Data Service naming:

~~~text
shop.sales.orders
~~~

you can query from `Cluster`:

~~~java
AnalyticsResult result = cluster.analyticsQuery(
        "SELECT COUNT(*) AS n FROM `shop`.sales.orders");
~~~

or from a `Scope` with the matching query context:

~~~java
import com.couchbase.client.java.Scope;

Scope analyticsScope = cluster.bucket("shop").scope("sales");

AnalyticsResult result = analyticsScope.analyticsQuery(
        "SELECT COUNT(*) AS n FROM `orders`");
~~~

**Prerequisite:** the Analytics dataset/scope must be mapped/named accordingly and connected. `Scope.analyticsQuery` does not auto-create an Analytics collection from `shop.sales.orders`.

When an Analytics dataset has a different name from the operational source, use the **exact Analytics dataset name**—do not default to Spring Data's `@Collection` annotation.

## 23. Reactive Analytics for Multi-Row Reports

The SDK offers a reactive path:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.analytics.ReactiveAnalyticsResult;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Flux;

import static com.couchbase.client.java.analytics.AnalyticsOptions.analyticsOptions;

public Flux<ChannelRevenue> streamRevenue(
        Cluster cluster,
        String tenantId) {

    String statement = """
        SELECT o.channel AS channel,
               COUNT(*) AS orderCount,
               SUM(o.totalCents) AS revenueCents
        FROM `shop`.sales.orders AS o
        WHERE o.tenantId = $tenantId
          AND o.status = "PAID"
        GROUP BY o.channel
        ORDER BY revenueCents DESC, channel ASC
        """;

    return cluster.reactive().analyticsQuery(
            statement,
            analyticsOptions()
                    .parameters(JsonObject.create()
                            .put("tenantId", tenantId))
                    .readonly(true))
        .flatMapMany(ReactiveAnalyticsResult::rowsAsObject)
        .map(row -> new ChannelRevenue(
                row.getString("channel"),
                row.getLong("orderCount"),
                row.getLong("revenueCents")));
}
~~~

This example lives inside a **custom SDK adapter**. `Cluster` is Spring-injected—never create a new connection per report.

Reactive execution helps:

- Emit `Flux<ChannelRevenue>` incrementally as rows arrive.
- Propagate downstream backpressure along the streaming pipeline per SDK/Reactor semantics.
- Compose cancellation, timeouts, and error handling in the pipeline.
- Avoid holding all result rows in a `List` when consumers process row by row.

**Reactive does not make server-side JOINs or aggregations cheaper.** Heavy queries still process large datasets on the Analytics Service. Never allow users to open thousands of unbounded analytical subscriptions just because the app runs on WebFlux.

### Never Block on the Event Loop

~~~java
// Wrong approach in WebFlux:
AnalyticsResult blocking = cluster.analyticsQuery(statement);
return Mono.just(blocking);
~~~

`cluster.analyticsQuery` already blocked before `Mono.just` was created. Use `cluster.reactive().analyticsQuery(...)` or an appropriate async path.

## 24. Be Careful with `collectList()` and Large Results

A small endpoint might collect rows:

~~~java
Mono<List<ChannelRevenue>> smallReport =
        streamRevenue(cluster, tenantId)
                .take(100)
                .collectList();
~~~

However, Reactor's `take(100)` **does not guarantee** the Analytics Service processes only 100 groups or source rows. If capping output is an endpoint policy, put `LIMIT 100` in the SQL++ Analytics query and tune datasets/query plans.

A report exporting 10 million rows should never call `collectList()` and serialize everything into a single HTTP JSON response. Better approaches:

1. Return paged/batched streams and bound concurrent requests.
2. Export to a file/job artifact outside synchronous HTTP when needed.
3. Track checkpoints/progress with idempotent job semantics.
4. Handle cancellation and timeouts cleanly.
5. Keep heap usage bounded rather than buffering millions of row objects.
6. Distinguish output row count from source data scanned by Analytics.

Only call `collectList()` when you know the row stream **is already bounded in the query or in controlled batches**.

## 25. Paginating Analytics Reports

For a top revenue-by-channel table, you can paginate **grouped rows**:

~~~sql
SELECT o.channel AS channel,
       COUNT(*) AS orderCount,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.sales.orders AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID"
GROUP BY o.channel
ORDER BY revenueCents DESC, channel ASC
LIMIT $limit OFFSET $offset;
~~~

Remember:

- `LIMIT 20` returns at most 20 **groups**, rather than aggregating only 20 Orders.
- Deep `OFFSET` pages can still be expensive.
- `ORDER BY` needs a deterministic tie-breaker key for repeatable ordering over a static dataset.
- `revenueCents` changes as new data ingests, shifting group positions between requests.
- Total group count for building a `Page` must count **groups** after `GROUP BY`/`HAVING`, not source orders.
- Separate data and group-count queries do not automatically share a snapshot.

If the UI only needs "Load more," request `LIMIT size + 1` and compute `hasNext` from the extra row, without letting `PageRequest` size grow unboundedly or pretending `OFFSET` stays consistent across live ingestion.

For exports needing fixed results, choose `reportVersion`/snapshot materialization rather than expecting offset/keyset pagination across a continuously ingesting dataset.

## 26. Analytics Must Not Be Used to Confirm Payments

Consider this scenario:

~~~text
T0    Order is not PAID yet.
T1    Payment callback confirms payment, Order transitions to PAID.
T2    Analytics ingestion has not received the new mutation yet.
T3    Checkout service calls analyticsQuery to inspect Order.
T4    Analytics reports not PAID -> service makes the wrong decision.
~~~

Never use Analytics as the sole source for:

- Checking recently updated payment state.
- Approving credit limits, deducting inventory, or verifying quotas.
- Checking permission revocations, account locks, or deleted tokens.
- Reading state for compare-and-swap writes.
- Writing transactions on operational entities.
- Allocating key-scoped atomic IDs/sequences.
- Handling commands requiring strong read-your-own-writes and low latency.

Those flows require **active KV reads, Repository/Template, CAS, or transactions** with explicit invariants.

Analytics works well for **historical payment reports**, cohort trends, and dashboard anomaly detection once the pipeline converges—never as a substitute for payment state checks or ledgers.

## 27. Ingestion Lag: A Metric to Measure, Not Guess

A report may lag or slow down because:

- Analytics ingestion has not caught up with source mutations.
- Query nodes are computing large groups or JOINs.
- Network transfer or large result payloads slow delivery.
- Multiple concurrent reports compete for resources.
- CPU, RAM, or temp-disk space is exhausted.
- A link disconnected, RBAC broke, or ingestion stalled.

To pinpoint causes, monitor separately:

| Metric | Meaning |
| --- | --- |
| Ingestion backlog / pending mutations | How far the Analytics shadow lags behind source |
| Observed lag via sample revision/timestamp | Effective data freshness |
| Analytics query p50/p95/p99 | Client-observed query latency |
| `AnalyticsMetaData` execution time | Server-reported execution duration |
| Query errors/warnings/timeouts | Result reliability |
| Processed objects / output rows | Whether queries scan too much data |
| CPU, memory, temp disk | Resource bottlenecks |
| Active request count / concurrency | Too many heavy queries running simultaneously |
| Per-tenant query volume | Specific users/reports causing spikes |
| Data freshness SLA breaches | How often reports exceed allowed lag |

Couchbase Server provides APIs and UI views for ingestion status. When deploying the Analytics Service, monitor both ingestion and query runtime—not merely HTTP latency.

## 28. Timeouts and Concurrency Limits

Because Analytics queries can run long, set explicit resource budgets:

1. Limit concurrent reports per tenant/user.
2. Configure SDK/server timeouts tailored to analytical workloads.
3. Never share a single timeout budget between tiny KV gets and multi-million-document analytics.
4. For long queries, prefer **asynchronous jobs** over holding HTTP connections open indefinitely.
5. Avoid aggressive retries when Analytics nodes are already overloaded.
6. Set `clientContextId` for tracing and correlation.
7. Never run DDL or alter Analytics links inside business requests.
8. Enforce RBAC separating query privileges from DDL/link admin privileges.
9. Provide cancellation/cleanup when users abort reports.
10. For large outputs, stream or batch instead of loading everything onto the heap.

### Example: Setting a Client Context ID

~~~java
import java.util.UUID;

AnalyticsResult result = cluster.analyticsQuery(
        statement,
        analyticsOptions()
                .readonly(true)
                .clientContextId("channel-report-" + UUID.randomUUID()));
~~~

Never put account numbers, passwords, or PII into monitoring IDs; use normalized random identifiers or correlation IDs.

## 29. `priority` and `readonly` Are Not Silver Bullets

The SDK offers:

~~~java
var options = analyticsOptions()
        .readonly(true)
        .priority(false);
~~~

- `readonly(true)` marks the query as non-mutating, fitting read reports and enabling safer SDK retry handling in certain situations.
- `priority(true)` requests dispatch priority from the Analytics Service; it does not magically add CPU or RAM to the cluster.
- Marking every query high-priority defeats prioritization and worsens contention.
- Never treat `readonly(true)` as a substitute for **RBAC** and query validation; proper permissions and code review remain essential.
- `raw(...)` is an SDK escape hatch; use it only when you know the Server supports that parameter and have tested the pinned version.

Heavy analytical queries need throttling and admission control, not just priority flags.

## 30. Why Not Use Analytics for Every Report?

The SQL++ Query Service may still be the better fit when:

- Data volume is small and queries are highly selective via GSI.
- APIs need tighter synchronization with a just-completed mutation.
- Row counts are low and SLAs are strict.
- Reports read just a few documents by key or simple predicates.
- The cluster has no Analytics Service deployed or operational cost outweighs benefit.
- Queries run rarely while maintaining Analytics datasets/indexes costs more than it saves.

Conversely, Analytics fits better when you have:

- Large JOINs across multiple sources.
- Multi-month or multi-year historical aggregations.
- Ad hoc analytics and multi-dimensional executive tables.
- Operational workloads you want shielded from peak-hour Query Service contention.
- Tolerance for near-real-time freshness instead of instant transactional state.
- Operations capacity to provision Analytics resources and monitor ingestion.

**Growing document count alone proves nothing.** Compare performance, indexes, operational overhead, correctness, and freshness on representative workloads.

## 31. Architectural Strategy: Separating Commands, Queries, and Analytics

~~~text
Client command (payment / order placement)
         |
    Application service
         |
 Repository / Template / KV + CAS / Transaction
         |
    Data Service (source of truth)
         |
        ingestion
         |
    Analytics Service
         |
 AnalyticsReportPort / SDK adapter
         |
    Dashboard / Export job
~~~

Example domain ports:

~~~java
public interface OrderCommandPort {
    void markPaid(String orderId, String paymentId);
}

public interface SalesAnalyticsPort {
    List<ChannelRevenue> revenueByChannel(
            String tenantId,
            String fromIso,
            String toIso);
}
~~~

The SDK adapter implements only the analytical side. Controllers and command services never call `analyticsQuery(...)` to guard entity state transitions.

Benefits:

- Explicit consistency contracts per use case.
- Separate timeout and concurrency budgets.
- Ability to swap the Analytics backend independently of entity CRUD.
- Easy mocking of `SalesAnalyticsPort` in unit tests.
- Integration tests focused cleanly on Analytics ingestion and queries.
- No raw `Cluster`/`AnalyticsResult` leaking across the domain.

## 32. Spring-Managed `Cluster` and Lifecycle

A Spring adapter sharing `Cluster`:

~~~java
import com.couchbase.client.java.Cluster;
import org.springframework.stereotype.Component;

@Component
public final class CouchbaseSalesAnalyticsAdapter {

    private final Cluster cluster;

    public CouchbaseSalesAnalyticsAdapter(Cluster cluster) {
        this.cluster = cluster;
    }

    // cluster.analyticsQuery(...) can be called here.
}
~~~

Rules:

- `Cluster` is centrally managed by Spring Boot/Spring Data or custom configuration.
- Never call `Cluster.connect(...)` per report.
- Never call `cluster.disconnect()` in the adapter; Spring owns the lifecycle.
- A Spring-managed `Cluster` can serve KV, SQL++, and Analytics through their respective APIs if the deployment supports them.
- Sharing `Cluster` does not mean every operation shares the same consistency or snapshot.
- With multiple clusters, route explicitly via `@Qualifier` beans and clear data contracts.
- Never assume Analytics exists in every edition or environment just because KV/Repository connected.

## 33. Multi-Tenancy, RBAC, and Sensitive Data

Analytics datasets can centralize data across many tenants and years of history. Even an aggregation query can **leak sensitive figures** without returning individual documents.

Principles:

1. Extract the tenant from the authenticated principal/context.
2. Filter `tenantId` on every dataset participating in a JOIN.
3. Never let users choose datasets, links, schemas, or fields outside an allowlist.
4. Restrict which metrics and dimensions are exposed publicly.
5. Query using dedicated Analytics RBAC privileges, separating **query** roles from **DDL/link admin** roles.
6. Minimize PII replicated into Analytics when unnecessary.
7. Manage data lifecycle and deletion to satisfy retention policies and erasure requests.
8. Never assume a report named "total" is allowed to return cross-tenant system totals.
9. Protect exported files containing sensitive data with TTLs and download authorization.
10. Never dump raw SQL++ parameters or full result rows into logs or traces.

**Important:** SQL++ named parameters mitigate query injection on **values**, but they **do not replace authorization**.

## 34. Schema Evolution, TTL, and Missing Data

Analytics data mirrors the operational source, yet:

- A field may have been renamed via Spring Data `@Field` migrations.
- Legacy JSON documents may lack `channel` or `totalCents`.
- Source TTL/deletes propagate via ingestion and may lag.
- Dataset filters may ingest only a subset of source documents.
- Disconnected links leave analytical data stale.
- DDL/index/reindexing changes can temporarily disrupt reports.
- One report version may follow a different schema than the next.

For example, if an entity uses `@Field("total_cents")`, the Analytics query must reference the **actual JSON field** `o.total_cents` rather than expecting Spring Data converters to remap `totalCents`.

Never pass Analytics DTOs to `repository.save(...)` as partial entities. When an entity needs updating, read through the live KV/Repository path with proper CAS/`@Version`.

## 35. Integration Testing: Mapping and Ingestion

Tests should run against an environment with a **real Analytics Service**, not merely a mocked `Cluster`.

### A. Setup

1. Create an isolated test bucket/scope/collection.
2. Seed 10 orders spanning different tenants, statuses, and channels.
3. Map or enable the Analytics collection for the source.
4. Connect the ingestion link.
5. Wait for initial ingestion sufficient for testing.
6. Run `analyticsQuery("SELECT COUNT(*) ...")` and verify rows.
7. Never sleep a fixed 100 ms assuming ingestion finished; poll with a deadline or use appropriate consistency.

### B. Freshness

~~~text
Given Analytics has ingested 10 orders
When  KV inserts the 11th order
And   Analytics NOT_BOUNDED is called
Then  the result may not yet reflect the new order

When  Analytics REQUEST_PLUS completes successfully
Then  the query result is evaluated under consistency semantics
      at request time (not a permanent snapshot)
~~~

Do not assert `NOT_BOUNDED` is **always** stale; ingestion can be very fast. Tests should allow for staleness and verify the contract rather than forcing probabilistic timing.

### C. Deletes/TTL and Schema

- Delete an order and verify the analytical count eventually reflects the deletion after ingestion.
- If TTL is enabled, observe count changes after source documents expire.
- Write orders missing `channel`, `totalCents`, or with wrong types; verify the query does not silently miscount.
- Test multi-currency data and varied `createdAt` formats.
- Test dataset filters to confirm Analytics row counts need not equal the entire source collection.

## 36. Testing Metric Correctness and Consistency

Static sample dataset:

| Channel | PAID Orders | Total Cents |
| --- | ---: | ---: |
| WEB | 5 | 5000 |
| APP | 3 | 3600 |
| STORE | 1 | 700 |

Expected Analytics `GROUP BY channel`: 3 groups, overall `PAID` `COUNT(*)` is **9**, and `SUM(totalCents)` is **9300**.

Tests:

1. `GROUP BY` returns 3 groups.
2. `WHERE tenantId` excludes other tenants.
3. `HAVING COUNT(*) >= 3` keeps only WEB and APP.
4. `COUNT(*)` after `UNNEST` is not confused with Order count.
5. Revenue totals never mix currencies or invalid types.
6. `totalGroups` queries count groups, not source documents.
7. Ordering uses `ORDER BY` with an appropriate tie-breaker.
8. Queries executed during mutations may return differing numbers; do not mislabel them as a "snapshot."
9. A finalized report version remains identical across all pages/tables via a mechanism outside raw Analytics queries.

## 37. Testing Load, Failures, and Operations

Essential test cases:

- Analytics Service not deployed → SDK query fails clearly; API reports dependency unavailable or executes a **designed** fallback rather than dumping heavy queries onto the Query Service.
- Ingestion link disconnected → report flags stale/lagging data instead of presenting old numbers as live truth.
- Analytics query timeout → mapped cleanly to an error, never returned as a valid empty report.
- Missing Analytics RBAC → rejected cleanly without falling back to privileged credentials.
- Queries with large JOINs / many groups → measure CPU, RAM, and temp disk.
- `NOT_BOUNDED` vs. `REQUEST_PLUS` → measure latency and data convergence.
- Reactive streaming of millions of rows → check memory, backpressure, and cancellation.
- Per-user/tenant concurrent query limits.
- Wrong field or dataset names → clear planning/parsing errors.
- Test cleanup never touches production data.

### Minimal Benchmark

Compare identical workloads on `Cluster.query(...)` (Query Service) vs. `Cluster.analyticsQuery(...)` once Analytics has ingested:

| Criterion | What to Measure |
| --- | --- |
| p50/p95 latency | Actual user experience |
| Total execution time | Engine metadata |
| Documents/rows processed | Actual workload size |
| CPU/RAM/temp disk | Server cost |
| Index/ingestion cost | Data maintenance overhead |
| Freshness lag | Divergence from source under writes |
| Data correctness | Accurate groups, sums, numeric types |
| Concurrency | Impact on OLTP traffic |
| Network/payload | Client and result transfer load |
| Operational effort | Link config, RBAC, backup/restore, deployment |

Never conclude Analytics is "faster than Query" for every SQL++ query: a selective lookup returning 10 documents with a well-designed GSI can be very fast on the Query Service.

## 38. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| "Analytics is just `Cluster.query` with another name" | Different engine, datasets, and SDK API |
| "Having `@Document` gives you an Analytics dataset" | Must map/create/connect the Analytics collection |
| "Analytics always sees the latest mutation" | Ingestion can lag |
| "`REQUEST_PLUS` gives all requests one snapshot" | Scoped to a single query per Server semantics |
| "Use Analytics to verify payment status" | Unsuitable when business logic needs current state |
| "Every Query SQL++ statement runs unchanged in Analytics" | Syntax, capabilities, and metadata differ |
| "Analytics `GROUP BY` 20 groups reads only 20 documents" | Must process relevant source records to form groups |
| "Analytics results are `Order` entities" | Usually aggregated rows / DTOs |
| "`getLong` is always safe for money `SUM`" | Verify schema, range, and currency |
| "Reactive reduces server-side query cost" | Only changes client execution and streaming |
| "Same `Cluster` = same transaction" | Separate transaction contexts and scope |
| "Report only returns totals, so tenant security is optional" | Aggregates can leak sensitive metrics |
| "Dataset DDL can run per request" | Must be managed via deployment/migrations |
| "Enabling `REQUEST_PLUS` adds zero latency" | Can wait for ingestion or time out |
| "Month-end reports are immutable automatically" | Require report snapshots/versioning and restatement policy |

## 39. Selection Matrix for Spring Data Couchbase Applications

| Need | Preferred Access Path | Reason |
| --- | --- | --- |
| Read one `Customer` by ID | Repository / Template / KV | Key lookup, live state |
| Update `Order` with CAS | Repository `@Version` or conditional SDK KV | Requires optimistic locking |
| Enforce quota or inventory | CAS / transaction / conditional model | Invariants cannot rely on stale analytics |
| Fetch 20 newest Orders for a tenant | SQL++ Query / GSI | Selective query, low limit |
| Search Vietnamese product names | Search Service / FTS | Analyzers, relevance, highlights |
| 12-month revenue report | Strong Analytics candidate | Heavy aggregation, offloads OLTP |
| Multi-million-row Order + Customer JOIN | Strong Analytics candidate | MPP / analytical JOIN |
| Summary dashboard refreshed every 5 minutes | Analytics / materialized aggregate | Tolerates lag with `asOf` |
| Exact live `PAID` order count before a decision | Operational source / Query / KV per invariant | Cannot tolerate ingestion lag |
| Closed-period financial export | Analytics + snapshot/version workflow | Preserves an immutable report version |
| Analytics Service absent in environment | Query Service or another pipeline after benchmarking | Never assume CBAS is always present |
| Real-time multi-source external analytics | Check Capella Analytics / other solutions | May require dedicated SDK and architecture |

## 40. Hands-On Exercise

**A. Set Up Source Data and Analytics Dataset**

1. Create `shop.sales.orders` in a development environment.
2. Seed at least 30 Orders across multiple tenants, channels, and statuses.
3. Enable the Analytics Service on an appropriate deployment.
4. Map the Analytics collection from the Data Service and connect the link.
5. Run `SELECT COUNT(*)` in the Analytics Workbench on the dataset.
6. Record initial ingestion duration and link status.

**B. Write a Spring SDK Adapter**

1. Inject the Spring-managed `Cluster`.
2. Call `cluster.analyticsQuery(...)` with named parameters.
3. Return `List<ChannelRevenue>` or `Flux<ChannelRevenue>`.
4. Set `readonly(true)` and an appropriate `clientContextId`.
5. Filter strictly by the tenant from the authenticated context.
6. Inspect metadata execution time and warnings.
7. Never close `Cluster` inside the method.
8. Never map `GROUP BY` rows into `Order` entities.

**C. Compare with the Query Service**

1. Write an equivalent query using `Cluster.query(...)` backed by a suitable GSI index.
2. Measure latency, CPU, and result correctness.
3. Insert another `PAID` Order and call both queries immediately.
4. Test `NOT_BOUNDED` vs. `REQUEST_PLUS` on each service's respective API.
5. Document how ingestion lag differs from GSI index lag.
6. Analyze when the Query Service is preferable to Analytics.

**D. Extension**

1. Map `shop.crm.customers` into Analytics.
2. JOIN Orders with Customers and group by `segment`.
3. Test missing fields, mixed currencies, and `UNNEST` on line items.
4. Run a multi-row analytical query via the Reactive SDK with bounded streaming.
5. Simulate link disconnection, timeouts, and RBAC errors.
6. Propose a `reportVersion`/`asOf` and snapshot strategy for closed-period reports.

### Self-Check Questions

1. How do OLTP and OLAP differ in goals, latency, and freshness?
2. Which services handle `Cluster.query` vs. `Cluster.analyticsQuery`?
3. Is an Analytics collection/shadow copy the same as an active KV document?
4. Does Spring Data's `@Collection` trigger Analytics ingestion automatically?
5. Why is "near real-time" not the same as "latest state"?
6. What does `AnalyticsScanConsistency.REQUEST_PLUS` do, and what are its limits?
7. Why do an Analytics data query and count query not automatically share a snapshot?
8. How does `rowsAsObject()` map SQL++ aliases into a DTO?
9. Does `GROUP BY` return one row per document or one row per group?
10. Why can a `JOIN` or `UNNEST` distort revenue sums?
11. What does reactive `Flux` change on the client, and does it reduce server-side MPP work?
12. When is the Query Service with GSI better than Analytics?
13. What can a per-tenant report leak even if it returns only totals?
14. Why must Analytics never drive inventory-deduction decisions?
15. If an environment uses standalone Capella Analytics, why must you re-check the SDK?
16. How do you verify that an ingestion link is catching up?
17. What design keeps a closed monthly report unchanged across subsequent reads?
18. When should Analytics be wrapped in a dedicated SDK adapter behind a domain port?

## 41. Official Documentation and Version Notes

- [Couchbase Java SDK — Analytics](https://docs.couchbase.com/java-sdk/current/howtos/analytics-using-sdk.html): `Cluster.analyticsQuery`, named parameters, `AnalyticsResult`/metadata, consistency, reactive, and scoped queries.
- [Couchbase Server — Analytics Service](https://docs.couchbase.com/server/current/learn/services-and-indexes/services/analytics-service.html): MPP architecture, shadow copies, and analytical workloads.
- [Couchbase Server — Managing Analytics Collections](https://docs.couchbase.com/server/current/analytics/manage-datasets.html): mapping collections, local/remote links, and ingestion.
- [Couchbase Server — Analytics DDL](https://docs.couchbase.com/server/current/analytics/5_ddl.html): CREATE/ALTER, Analytics scopes/collections, and links.
- [Couchbase Server — SQL++ for Analytics Queries](https://docs.couchbase.com/server/current/analytics/3_query.html): SELECT, GROUP BY, JOIN, and SQL++ structure.
- [Couchbase Server — SQL++ Analytics vs Query](https://docs.couchbase.com/server/current/analytics/6_n1ql.html): syntax and capability differences table.
- [Couchbase Server — Analytics Query Parameters](https://docs.couchbase.com/server/current/analytics/query-params.html): `scan_consistency`, request settings, and query context.
- [Couchbase Server — Analytics Query Responses](https://docs.couchbase.com/server/current/analytics/query-responses.html): metrics/status/warnings and results.
- [Couchbase Server — Analytics REST API](https://docs.couchbase.com/server/current/analytics-rest-service/index.html): querying, administration, and monitoring.
- [Couchbase Server — Query Data with SQL++](https://docs.couchbase.com/server/current/n1ql/query.html): roles of the Query Service and Index Service.
- [Couchbase Java SDK — SQL++ Query](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `Cluster.query`, GSI, and `QueryScanConsistency`.
- [Couchbase — Analytics SDK Overview](https://docs.couchbase.com/home/analytics-sdk.html): distinguishing operational CBAS from other Analytics/Columnar products.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html) and [Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): entity mapping, CRUD, and SQL++ for application access.

**Version and deployment cross-check:** Java SDK APIs, Analytics permissions, collection/dataset DDL, scoped query paths, Capella Analytics/Enterprise Analytics offerings, and SQL++ for Analytics syntax vary by **Couchbase Server/edition, Capella, and SDK versions**. Verify against your actual deployment; never assume the Analytics Service exists merely because Repository connects successfully. This writing focuses on architecture and examples, and does not replace Content QA or later-stage integration testing.

> **Key Takeaway:** **Analytics is a near-real-time analytical read path, not a transactional write path.** Choose Repository/KV/Query Service when you need current state and strict invariants; choose the Analytics Service when you need heavy JOINs/aggregations, can tolerate bounded ingestion lag, and provision matching operational resources. Use `analyticsQuery`/`AnalyticsResult` with proper APIs, map to DTOs, pick `AnalyticsScanConsistency` for required freshness, and materialize report versions when immutable snapshots are required.
