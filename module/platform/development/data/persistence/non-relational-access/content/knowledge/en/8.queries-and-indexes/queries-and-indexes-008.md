# Counting, Aggregating, and Distinguishing Exact vs. Approximate Results

In Java applications using NoSQL, the question “How many orders today?” can be answered by scanning source data, reading a maintained counter, checking database statistics, or estimating via a probabilistic structure. These approaches can yield **different numbers without necessarily indicating a bug**: they differ in evaluated dataset, observation time, precision, cost, and resilience to duplicate writes.

This lesson belongs to the **Queries and Indexes** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, where Java applications access document, key–value, wide-column, and graph models through MongoDB, Redis, Cassandra, and Neo4j. Learners must know when to use exact count/aggregation queries, when to accept estimates, and how to express that distinction through APIs, consistency settings, indexes, and error-handling strategies.

After this lesson, learners will be able to:

- Clearly define **what is counted, within what scope, and as of when**, including handling duplicates, soft deletes, TTLs, and late-arriving events.
- Distinguish `COUNT`, `COUNT DISTINCT`, `SUM`, `AVG`, `GROUP BY`, pre-maintained counters, and cardinality estimation.
- Write illustrative queries and Java code for MongoDB, Redis, Cassandra, and Neo4j.
- Explain why a count that is exact at the command level can still be inaccurate at the business level or lag behind real time.
- Select indexes, partitions, aggregation models, and error-measurement methods aligned with load and latency goals.

## 1. “Exact” Must Have a Clear Definition

Before picking a function or library, establish **the metric definition**. For “count paid orders on Nov 20”, specify at minimum:

1. Count **distinct orders** by `orderId` or every `PaymentSucceeded` event?
2. Which tenants are included; are soft-deleted or refunded orders excluded?
3. Which timezone defines “Nov 20”; filter by order creation time, payment time, or event ingestion time?
4. Observe data up to **right now**, or only data processed up to a cutoff (`watermark`)?
5. Must the number be **exact against the source at a consistent point**, or can it lag by a few seconds or tolerate a defined error rate?

For instance, an order might emit three payment-succeeded events due to retries. `COUNT(event)` yields 3, while `COUNT(DISTINCT orderId)` yields 1. Both are exact under **two different definitions**. Ambiguity in metric definitions cannot be fixed by adding an index.

| Result Kind | Meaning | Typical Source | Key Limitations |
| --- | --- | --- | --- |
| **Exact query count** | Counts matching records **within the query's observation scope** | MongoDB `countDocuments(filter)`, Cypher `count(*)`, Cassandra partition scan | Concurrent writes, read concern, replica lag, or snapshots affect the point observed |
| **Exact maintained counter** | Accurate counter if **every change applied exactly once** with zero drift | Redis `INCR`, business counter inside a document | Vulnerable to retries, missed writes, lost events, deletes forgetting decrements, or incomplete rebuilds |
| **Eventually consistent aggregate** | Aggregated from a projection up to a defined processing boundary | Hourly/daily aggregate tables, materialized read models | Can lag; accurate for processed scope while missing recent events |
| **Approximate count** | Estimate with statistical error bounds or derived from metadata | Redis HyperLogLog, sampling, collection size metadata | Not guaranteed equal to exact count; must document error bounds and scope |
| **Planner estimate** | Row-count prediction for query plan selection | `EXPLAIN`, planner statistics/cost | **Not a business count** to display as user-facing results |

### Exact ≠ Instantaneous ≠ Globally Consistent

A `COUNT` exact against one replica can still miss writes that just landed on another replica. An aggregated report may be exact up to 10:00 while not yet ingesting a 10:01 event. A Redis counter incremented atomically per `INCR` call still miscounts real orders if clients retry increments after timeouts.

When publishing a metric, besides `value`, consider returning `asOf`, `watermark`, `exactness`, `window`, and `source`. This metadata tells readers whether they are viewing a “live value”, “settled number”, or “rough estimate”.

## 2. Counting, Aggregating, and Distinct Differ in Cost

Common operations:

| Operation | Question | Example |
| --- | --- | --- |
| `COUNT(*)` | How many matching rows/records exist? | Number of events in a day |
| `COUNT(field)` | How many non-`null` field values per engine semantics? | Records containing an email value |
| `COUNT(DISTINCT key)` | How many **distinct** key values? | Unique customer count |
| `SUM(amount)` | Total of an additive quantity | Revenue in minor currency units |
| `AVG(value)` | Mean of observations in filtered scope | Order processing duration |
| `GROUP BY dimension` | Results broken down per group | Paid orders per day and tenant |
| Windowed aggregation | Results over sliding or tumbling time windows | Events per 5-minute interval |

Sample dataset:

| eventId | orderId | status | amountMinor |
| --- | --- | --- | ---: |
| E1 | O1 | PAID | 150000 |
| E2 | O1 | PAID | 150000 |
| E3 | O2 | PAID | 220000 |
| E4 | O3 | FAILED | 100000 |

If records are **events emitted by a payment provider**, `COUNT(*) WHERE status=PAID` is 3; `COUNT(DISTINCT orderId)` with the same filter is 2. `SUM(amountMinor)` across the three events is 520000, whereas the sum across **distinct paid orders** is 370000. Computing revenue requires deciding which record is the authoritative status source and how to exclude duplicate events, refunds, and adjustments. Never try to “fix” results via `DISTINCT` across all fields, since duplicate payload events often carry distinct `eventId`s.

### Indexed Queries Are Not Always O(1)

An index locates the range to scan, yet a count request may still traverse vast index entries or records. Covering indexes cut I/O compared to reading full documents, but counting 100 million entries remains fundamentally different from reading a single pre-maintained counter key.

Conversely, maintaining precomputed counters makes reads fast at the expense of **writes, synchronization, drift correction, and recovery**. Evaluate the entire data lifecycle, not just `GET /metrics` latency.

### Summing Money Requires Exact Numeric Types

Never use `double`/floating point for business money when minor units with overflow-checked integers or exact decimal types fit currency rules. When running `SUM` across millions of transactions, plan for intermediate accumulator bounds, refunds, and currency conversions; never add mixed currencies together and label the sum “revenue”.

## 3. MongoDB: `countDocuments`, `estimatedDocumentCount`, and Aggregation

MongoDB exposes APIs that are easily confused:

| API / Query | Behavior | Fitting Use Case |
| --- | --- | --- |
| `collection.countDocuments(filter)` | Counts documents matching filter via query execution; not just metadata | Counting orders for a tenant, status, date range |
| `collection.estimatedDocumentCount()` | Estimates **whole collection** from metadata; accepts no business filter | High-level scale display, rough monitoring |
| Aggregation `$match → $group/$count` | Filters, groups, sums, and transforms conditionally | Orders by status, daily revenue |
| `distinct` or grouping by key | Extracts/counts distinct values | Unique customers, subject to distinct-set cost |

**Never use `estimatedDocumentCount()` to answer “tenant A's paid orders”**: it ignores filters. “Estimated” also does not guarantee a fixed percentage error margin on every call; estimate quality depends on metadata, topology, and storage state. Always label it as an estimate.

Suppose collection `orders` has schema:

```json
{
  "_id": "O-101",
  "tenantId": "T-1",
  "customerId": "C-10",
  "status": "PAID",
  "amountMinor": 250000,
  "currency": "VND",
  "paidAt": { "$date": "2026-11-20T02:30:00Z" },
  "deletedAt": null
}
```

Exact filtered count in the MongoDB Java Driver:

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

public final class MongoCountQueries {
    private final MongoCollection<Document> orders;

    public MongoCountQueries(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public long countPaidActiveOrders(String tenantId) {
        return orders.countDocuments(and(
            eq("tenantId", tenantId),
            eq("status", "PAID"),
            eq("deletedAt", null)
        ));
    }

    public long estimateWholeCollection() {
        return orders.estimatedDocumentCount();
    }
}
```

MongoDB's `eq("deletedAt", null)` matches both documents with `deletedAt: null` and documents lacking `deletedAt`. If only one of those means active/not deleted, adjust the filter with field-existence rules. In multi-tenant apps, source tenant ID from a trusted authorization context.

### Aggregating by Status and Currency

Sample MongoDB aggregation pipeline:

```javascript
db.orders.aggregate([
  { $match: {
      tenantId: "T-1",
      deletedAt: null,
      currency: "VND"
  }},
  { $group: {
      _id: "$status",
      orders: { $sum: 1 },
      totalMinor: { $sum: "$amountMinor" }
  }},
  { $sort: { _id: 1 } }
]);
```

The `PAID` group gives the count and sum across **order documents** in the filtered set. If revenue must reflect only settled payments, never accidentally sum `CREATED`, `CANCELLED`, refunds, or documents representing multiple payment attempts. You may need a different source or stricter filter.

Equivalent pipeline in Java (assuming `orders` is the field above):

```java
import java.util.ArrayList;
import java.util.List;

import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Aggregates.group;
import static com.mongodb.client.model.Aggregates.match;
import static com.mongodb.client.model.Aggregates.sort;
import static com.mongodb.client.model.Accumulators.sum;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.ascending;

public List<Document> summarizeByStatus(String tenantId) {
    List<Bson> pipeline = List.of(
        match(and(eq("tenantId", tenantId),
                  eq("currency", "VND"),
                  eq("deletedAt", null))),
        group("$status", sum("orders", 1), sum("totalMinor", "$amountMinor")),
        sort(ascending("_id"))
    );
    return orders.aggregate(pipeline).into(new ArrayList<>());
}
```

This method sits inside a class holding `MongoCollection<Document> orders`. When mapping results to DTOs, inspect returned numeric types (`int64`, `Decimal128`, etc.) and overflow bounds. At large scales, check execution plans and decide whether aggregations belong on online transaction paths or separate batch/read models.

### Indexes, Consistency, and Query Plans

For queries frequently filtering `tenantId`, `status`, and `paidAt`, evaluate an index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  paidAt: 1
});
```

Pick indexes for **actual filters**, equality/range order, sorting, and write rate; for example, the aggregation above does not filter `paidAt`, so this index may not be optimal for it. Inspect `explain("executionStats")` to observe examined keys/documents and runtime. A count query can use an index yet still scan huge numbers of entries.

Under concurrent writes or secondary reads, “exact” depends on read concern, read preference, and observation time. A `countDocuments` call does not automatically lock a system-wide snapshot while writes continue. When reporting multiple correlated metrics as of a single moment, evaluate snapshots/transactions or watermark-cut datasets per engine capabilities and system requirements.

## 4. Redis: Exact Structure Cardinality, Counters, and HyperLogLog

Redis offers data structures that **read current element counts quickly**:

| Command | What Does It Count? | Notes |
| --- | --- | --- |
| `SCARD setKey` | Members in a Set | Duplicate additions do not inflate count |
| `ZCARD sortedSetKey` | Members in a Sorted Set | Useful for scored/time-ordered sets |
| `ZCOUNT key min max` | Members with scores inside range | Counts within score-indexed sets |
| `HLEN hashKey` | Fields in a Hash | Fields represent object attributes per convention |
| `LLEN listKey` | Elements in a List | Duplicate elements are counted |
| `INCR key` | Atomically increments a counter | Command is atomic, yet retries can over-increment |
| `PFADD/PFCOUNT` | Estimates **distinct elements** via HyperLogLog | Statistical error; cannot test individual member presence |

Suppose 100,000 user IDs visit in a day. Stored in a Redis Set `visitors:2026-11-20`, `SCARD` returns the exact cardinality of the **currently stored** set and supports membership checks or `SREM`. However, Sets retain every member, so memory scales with ID count.

If you only need an “estimate of today's unique visitors” for a dashboard, use HyperLogLog:

```text
PFADD unique-visitors:2026-11-20 user-a
PFADD unique-visitors:2026-11-20 user-b
PFADD unique-visitors:2026-11-20 user-a

PFCOUNT unique-visitors:2026-11-20
```

Adding the same ID again via `PFADD` does not create a queryable member entry; HyperLogLog keeps statistical summaries for estimation. `PFCOUNT` returns an **estimated** integer. Redis HyperLogLog has a standard relative error typically documented around **0.81%**, not a hard ceiling guaranteeing ≤0.81% on every dataset. Do not interpret 100,000 as guaranteed inside [99,190, 100,810].

### Lettuce Example: Comparing Set vs. HyperLogLog

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisCardinalityExample {
    public static void sample(RedisClient client) {
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String exactKey = "visitors:set:2026-11-20";
            String approxKey = "visitors:hll:2026-11-20";

            redis.sadd(exactKey, "user-a", "user-b", "user-a");
            redis.pfadd(approxKey, "user-a", "user-b", "user-a");

            long exact = redis.scard(exactKey);
            long estimate = redis.pfcount(approxKey);
            System.out.printf("exact=%d, estimate=%d%n", exact, estimate);
        }
    }
}
```

The code uses a string Lettuce connection and assumes a fitting Redis instance. Across repeated runs, keys may hold prior data; for deterministic tests, isolate namespaces per test and clean up. In production, configure TTLs or retention cleanup. In Redis Cluster, `DBSIZE` reflects only a single node's keyspace; never treat it as a cluster-wide or per-tenant business count.

### When Is `INCR` an “Exact” Counter?

Calling `INCR paid-orders` once per new event increments atomically on Redis. However:

1. Client sends `INCR`, Redis executes it.
2. Connection drops before the client reads the reply.
3. Client retries `INCR`.
4. Counter increments twice for one event.

Thus, **atomic increment does not guarantee business-level exactly-once semantics**. When counts must be strictly exact, track operation IDs for once-only application, or recompute from a deduplicated source. A Lua script can check an ID set and increment atomically **within allowed Redis node/hash-slot scopes**, though ID-set retention and loss/replay recovery must still be designed. For caches or operational metrics, counters can rely on periodic reconciliation.

**HyperLogLog fits large distinct counts when error is acceptable and per-element deletion is unneeded.** Never use it for money, inventory, billing, quotas, or gating/blocking business actions.

## 5. Cassandra: COUNT Can Scan Partitions; Aggregates Are Usually Query-Driven

Cassandra is a wide-column store tuned for queries with **explicit partition keys** and high write throughput. `SELECT COUNT(*)` does not make counting free across arbitrary data; depending on the query, it can read many rows in a partition or exceed latency budgets. Above all, never treat Cassandra as an analytics engine supporting arbitrary `GROUP BY` on non-primary-key columns.

Suppose device events are stored as:

```sql
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    day_bucket date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, device_id, day_bucket), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

Counting one identified partition:

```sql
SELECT COUNT(*)
FROM events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND day_bucket = ?;
```

This query specifies the partition key so scope is tightly bounded. Yet if a device generates millions of events in a single day, counting can still be heavy. A query counting **all tenant events across 180 days** cannot be optimized simply by filtering on tenant when partitioning includes device and day. You must read many partitions or design a tenant/time aggregate read model.

Java Driver example:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.LocalDate;

public final class CassandraDailyEventCounter {
    private final CqlSession session;
    private final PreparedStatement countByDay;

    public CassandraDailyEventCounter(CqlSession session) {
        this.session = session;
        this.countByDay = session.prepare(
            "SELECT COUNT(*) FROM events_by_device_day " +
            "WHERE tenant_id=? AND device_id=? AND day_bucket=?"
        );
    }

    public long count(String tenantId, String deviceId, LocalDate day) {
        Row row = session.execute(
            countByDay.bind(tenantId, deviceId, day)
        ).one();
        if (row == null) throw new IllegalStateException("No count row");
        return row.getLong(0);
    }
}
```

This illustrates a single partition; configure keyspace, consistency level, timeouts, and benchmark at real partition scales. Never wrap this method in an unbounded loop scanning all tenant partitions inside an HTTP request.

### Cassandra Counter Columns

Cassandra supports the `counter` data type:

```sql
CREATE TABLE event_counts_by_tenant_day (
    tenant_id text,
    day_bucket date,
    event_count counter,
    PRIMARY KEY ((tenant_id), day_bucket)
);

UPDATE event_counts_by_tenant_day
SET event_count = event_count + 1
WHERE tenant_id = 'T-1' AND day_bucket = '2026-11-20';
```

The date literal illustrates the value; production apps should use prepared statements/bound values matching CQL types. Counter tables carry distinct schema and operational restrictions compared to regular tables. **Counter increments are not idempotent**: retries after timeouts or consumer redeliveries can double-count. They suit statistical counters once drift/reconciliation costs are evaluated; never rely on them as exact order counters across distributed retries.

### Periodic or Event-Driven Aggregation

If a dashboard needs event totals per tenant per minute/hour, a typical design is:

```text
Source:
  events_by_device_day((tenant, device, day), time, event_id, type)

Derived aggregate:
  event_summary_by_tenant_hour((tenant), hour, event_type, event_count)

Write path:
  Ingest event -> persist id/event at source -> emit durable event
  -> consumer deduplicates -> update/report per bucket
```

Aggregate tables can be recomputed from source in batches or maintained via events. If updating Cassandra counters in real time, accept and reconcile drift. When per-bucket exactness is mandatory, a safer route is storing deduplicated events, computing/sealing aggregates from that deterministic set, and writing results via **idempotent upserts** keyed by version/watermark instead of blind increments on replays.

Cassandra supports limited aggregate functions, yet does not replace data warehouses or stream processors for arbitrary multi-dimensional analytics. Define workloads clearly and observe table-design limits.

## 6. Neo4j: Counting Pattern Matches and Traversal Cost

Neo4j stores graphs, so counts depend on **the `MATCH` pattern**. Counting nodes, relationships, paths, and distinct nodes are not equivalent.

```cypher
// Number of Order nodes with status PAID in tenant
MATCH (o:Order {tenantId: $tenantId, status: 'PAID'})
RETURN count(o) AS paidOrders;

// Number of PURCHASED relationships in tenant (assuming user/order scoped properly)
MATCH (u:User {tenantId: $tenantId})-[r:PURCHASED]->(p:Product)
RETURN count(r) AS purchaseRelations;

// Distinct users with at least one PURCHASED relationship
MATCH (u:User {tenantId: $tenantId})-[:PURCHASED]->(p:Product)
RETURN count(DISTINCT u) AS uniqueBuyers;
```

One user can create multiple `PURCHASED` edges, so `count(*)` over pattern matches can exceed `count(DISTINCT u)`. If `Product` is shared across tenants, enforce tenant scoping appropriately across nodes and relationships; keeping tenant ID solely on User may not cover every access policy.

Another distinction:

- `count(*)` counts **result rows** after `MATCH/WHERE`.
- `count(n)` counts rows where expression `n` is non-`null`.
- `count(DISTINCT n)` counts distinct nodes/values for the expression.
- `OPTIONAL MATCH` produces rows with nullable variables; `count(*)` and `count(r)` can differ in grouped outputs.

### Java Driver Returning a Count

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jPurchaseQueries {
    private final Driver driver;
    private final String database;

    public Neo4jPurchaseQueries(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public long paidOrders(String tenantId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeRead(tx -> tx.run(
                "MATCH (o:Order {tenantId:$tenantId, status:'PAID'}) " +
                "RETURN count(o) AS total",
                parameters("tenantId", tenantId)
            ).single().get("total").asLong());
        }
    }
}
```

Create indexes/constraints suited for locating `Order` by tenant and status, enforce tenant authorization in the application layer, and run `PROFILE`/`EXPLAIN` to measure cost. For simple patterns, Neo4j can optimize using its count store; **do not assume** every pattern, filter, or traversal executes in O(1). Multi-hop counting through high-degree nodes can still blow up.

`EXPLAIN` reports **estimated rows** for planner selection; that is an optimizer prediction. `RETURN count(...)` computes the actual query count under database observation semantics. Never display estimated rows as real user order counts.

## 7. Designing Time-Based Aggregations: Source of Truth, Buckets, and Watermarks

Suppose Java ingests 5 million events/day and a dashboard needs:

- Events per minute: updated within 10 seconds, slight temporary variance acceptable.
- Unique devices per day: analytics use, ~1% error acceptable.
- Confirmed paid transactions: must match the ledger exactly at settlement close.

All three are “counts”, yet require **different contracts**:

| Metric | Candidate Approach | Exactness | Prerequisites |
| --- | --- | --- | --- |
| Events/minute for live charts | Bucketed aggregation from stream tracking watermarks | Exact through watermark if deduplicated; live edge may lag | Event IDs, late-data handling, replay |
| Unique devices/day | Daily or tenant-daily HyperLogLog | Approximate | Error tolerance defined, TTL, scope |
| Payments for financial settlement | Count/sum from status-verified source transactions | Exact per closed period | Dedup, reconciliation, clear snapshot/cutoff, exact decimal |

### Late-Arriving Data and Bucketing

If an event occurs at 23:59 on Nov 20 but reaches the server at 00:05 on Nov 21, bucketing by **ingest time** differs from **event time**. Specify which business timestamp defines the day, handle timezones, and plan for events arriving after dashboards already displayed totals.

Two lifecycle states can help:

```text
11:00 — realtime bucket: estimate/current, subject to updates
11:15 — watermark passed 11:00: bucket considered complete per policy
Next day — reconciliation: reconcile and adjust out-of-window late data
```

A watermark is a pipeline progress signal; **it does not automatically guarantee every producer finished sending all events**. Closed reports may require post-close adjustment policies when late transactions or historical corrections arrive.

### Exact Counting Usually Requires Identities

To prevent double-counting, record/enforce unique `eventId` or business keys at the source. Aggregation consumers apply an event only if its ID is unseen, or recompute over the deduplicated source. If the source upserts by key, counting must still know whether an event is **genuinely new** or an update; otherwise increments drift.

Account for deletions, rollbacks, refunds, and adjustments. In event-sourced ledgers, append an identified, reasoned adjustment event rather than deleting a settled accounting event while leaving counters untouched.

## 8. Approximation: Know What the Algorithm Is Estimating

**HyperLogLog** uses a fixed-size statistical sketch to estimate the cardinality of a **set of distinct items**. It excels at counting unique users/devices at scale without storing every ID. Feed values using consistent normalization; `user-01` and `USER-01` count as two distinct items unless normalized, even if business rules treat them as one user.

**Sampling** evaluates a fraction of data and extrapolates. Accuracy depends on sampling method, stratification, weighting, and distribution skew. A 1% sample holds only if representative and grounded statistically; taking the first 1% chronologically skews heavily when traffic varies across the day.

**Metadata/database statistics** estimate physical storage size rather than automatically evaluating business filters or duplicates. For example, `estimatedDocumentCount` covers the whole collection, not distinct users over 30 days.

### Quantifying Error

Given a test set with true value `N` and estimate `N_hat`:

```text
absolute_error = |N_hat - N|
relative_error = |N_hat - N| / N   (when N > 0)
```

For instance, if real unique users equal 100,000 and an estimator outputs 100,700, observed relative error is `700 / 100000 = 0.7%`. **This is only the observed error on one run**, not proof that every run stays ≤ 0.7%. For probabilistic algorithms, distinguish standard error, confidence intervals, and target error bounds; never treat one standard error value as a hard maximum bound.

For metrics whose ground truth is too costly to count continuously in production, build smaller representative control sets or periodic exact batch checks. Measure error separately across small/large tenants, time windows, duplicate rates, and skewed distributions.

### Do Not Use Approximations for Sensitive Decisions

Questions like “have we crossed 10,000 units in stock?”, “is balance sufficient for payment?”, “have 100 coupons been claimed?”, or “settlement transaction count” require consistent, exact logic per business rules. Using HLL for quota enforcement risks blocking eligible users or overshooting limits. If an estimate serves as a **pre-check**, always verify against authoritative data before committing.

## 9. Java APIs Should Expose Metric Confidence

Avoid naming both an exact query and an HLL estimate `countUsers()` returning a bare `long`, misleading clients into treating them identically. Define an explicit result wrapper:

```java
import java.time.Instant;

public enum CountAccuracy {
    EXACT_AT_SOURCE_READ,
    EXACT_THROUGH_WATERMARK,
    APPROXIMATE
}

public record CountMetric(
    long value,
    CountAccuracy accuracy,
    Instant observedAt,
    Instant watermark,
    String unit
) {
    public CountMetric {
        if (value < 0) throw new IllegalArgumentException("negative count");
        if (accuracy == null) throw new IllegalArgumentException("accuracy");
        if (unit == null || unit.isBlank()) {
            throw new IllegalArgumentException("unit");
        }
    }
}
```

`EXACT_AT_SOURCE_READ` applies only where accuracy against the source within read scope is assured; it **does not automatically mean** stability across reads or inclusion of in-flight unarrived events. For `EXACT_THROUGH_WATERMARK`, attach a valid watermark. For `APPROXIMATE`, attach algorithm/error-margin metadata if clients need it, such as a separate field describing HyperLogLog and its relative standard error.

Example APIs:

| API | Intent | Result |
| --- | --- | --- |
| `countPaidOrdersForInvoice(tenant, closedPeriod)` | Exact settled count for invoicing | Exact, with cutoff timestamp |
| `estimateUniqueVisitors(tenant, day)` | Traffic trend | Approximate, HLL method |
| `getProcessedEventsByMinute(tenant, minute)` | Aggregation up to processing boundary | Value + watermark |
| `countCurrentSessions(tenant)` | Live sessions under a specific definition | Specify whether from Set, counter, or another source |

For APIs returning `202 Accepted` on heavy report jobs, compute exact totals asynchronously and allow downloading upon completion. This avoids HTTP timeouts; include data window and metric definition version in the output.

## 10. Process for Choosing Queries, Indexes, and Aggregation Strategies

A practical workflow:

1. **Define the metric**: entity, filters, tenant, status, distinct key, time window, timezone, delete and refund semantics.
2. **Record quality requirements**: exact vs. approximate; acceptable error, data freshness lag, query SLO, requests/second.
3. **Estimate load**: records scanned, filter selectivity, group cardinality, partitions/nodes/edges, and 6–12 month growth.
4. **Pick computation path**: direct queries for small/exact needs; read models/pre-aggregations for large dashboards; HLL/sampling for distinct counts when error is tolerated.
5. **Design indexes/partitions**: MongoDB filter/sort indexes; Redis keys by tenant and bucket; Cassandra query-driven partition keys; Neo4j entry-node indexes/constraints.
6. **Specify updates and failure handling**: event IDs, replays, retries, dedup, late data, soft deletes, invalidation, rebuilds, and reconciliation.
7. **Test against control datasets**: compare exact, approximate, and concurrent mutations; never validate solely on dozens of records.
8. **Measure real performance**: P50/P95/P99, keys/rows/nodes visited, Java CPU/GC, I/O, memory, write amplification, and error margins across scenarios.
9. **Publish results with semantics**: clarify what time window the metric covers and which decisions it supports.

### Quick Selection Matrix

| Need | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Count records by multiple filters | `countDocuments(filter)` with matching index | No arbitrary query filters; dedicated structures needed | Query-designed partition/read tables | `MATCH/WHERE/COUNT` on graph model |
| Grouped aggregation | Aggregation pipeline `$group` | Precomputed per key/bucket | Query-driven read tables/aggregates; avoid broad scans | Cypher pattern aggregation |
| Exact distinct | `distinct`/`$group`, control memory/cost | `SCARD` if stored in an exact Set | Read/compute on suitably organized data | `count(DISTINCT ...)` |
| Approximate distinct | Usually external pipelines or verified alternatives | HyperLogLog `PFCOUNT` | Separate processing/analytics layer | Separate processing/analytics layer |
| High-frequency count reads | Materialized summaries where needed | Counters or Sets/Sorted Sets | Aggregate tables with drift/reconciliation policies | Precompute when traversals are too costly |
| Financial settlement numbers | Authoritative source query, snapshot/cutoff/reconciliation | Never use HLL or un-deduplicated counters | Exact batch from deduplicated source, sealed results | Can support domain logic, still needs consistent close |

No single choice wins for every metric. Running all four stores just for counting is unnecessary if one engine satisfies functionality, latency, and operational cost.

## 11. Practice: Payment and Device Dashboard

A Java service ingests `12,000,000` events/day across `80,000` devices. Retries can create duplicate `eventId`s; late events typically arrive within a few hours. The system needs three metrics:

1. `eventsReceivedToday`: **messages received**, including retries, refreshed every 10 seconds.
2. `uniqueDevicesToday`: **distinct devices** emitting at least one event; dashboard accepts ~1% error.
3. `paidOrdersForSettlement`: distinct valid paid orders and total revenue by payment date; double counting is unacceptable.

**Deliverables:**

- Write metric definitions, distinct keys, timezones, and data scopes for all three.
- Select fitting storage/query approaches among MongoDB, Redis, Cassandra, or Neo4j; explain why using all four is unnecessary.
- Propose key/partition/index structures to read daily per-tenant metrics.
- Identify consequences if an `INCR` call times out after server execution, or if late events arrive past the watermark.
- Design a test suite covering exact control counts, HLL estimates, duplicate event replays, writes/deletes/refunds, late data, and high-traffic skewed tenants.

**Reference Hints:**

- For `eventsReceivedToday`, **if defined to include every received message**, each arrival counts as one unit regardless of duplicate event IDs. Count per bucket from the ingest stream accepting minor lag; to count durably persisted messages accurately, rely on authoritative log/offset mechanics rather than blind retry `INCR` double-counting.
- For `uniqueDevicesToday`, `PFADD unique-devices:{tenant}:{day} deviceId` with `PFCOUNT` provides an approximate solution with TTL/retention. Against a control set, compare with `SCARD` or exact batch counts and note statistical variance.
- For `paidOrdersForSettlement`, query the authoritative payment ledger using a unique business key (`paymentId` or `orderId` per definition), handle refunds/adjustments, and close periods via controlled queries/batches. Use exact minor units/decimals for `SUM`, with versioning and reconciliation. Read models can feed dashboards, while settlement totals need verifiable auditability.
- MongoDB suits transaction sources and aggregate queries; Redis suits HLL/caching; Cassandra suits event ingestion and bucketed tables; Neo4j is only warranted if distinct relationship/traversal problems exist. This is an illustrative split for benchmarking, not a mandatory four-store deployment.

**Key takeaway:** a number can be *mathematically right* yet *business-wrong* when source scope, duplicates, time windows, or consistency rules remain undefined. Exact counts, pre-aggregated counts, and approximate counts require separate contracts. Use indexes/partitions to cut cost, use metadata/estimates where appropriate, and always anchor critical decisions to trustworthy source data.
