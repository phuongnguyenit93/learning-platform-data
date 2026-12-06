# Wide-Column Model and Query-Driven Data Organization

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the **wide-column** model and distinguish it from relational databases as well as **columnar storage for analytics**.
2. Design `partition key` and `clustering key` from concrete queries, and estimate the size and load of each partition.
3. Build query-specific read tables, understand data duplication costs, and handle cross-table updates.
4. Implement a bounded query in Java and recognize risks around pagination, hot partitions, consistency, and data deletion.

This lesson falls within **DATA_PERSISTENCE_FUNDAMENTALS**: designing persistence boundaries for Java applications, from data models, schemas, and queries to concurrency control, failures, security, and performance. Examples use **Apache Cassandra/CQL**; query-first design principles also carry over to ScyllaDB, HBase, and Bigtable, though syntax, key ordering, and consistency guarantees **are not identical across these systems**.

## 1. What Is Wide-Column?

The wide-column model stores data in **rows belonging to a partition/group**, where each row can carry its own set of columns and keys. Rows close in key order are typically arranged for efficient co-retrieval. The term *column family* originated because these systems organize columns into families; in modern Cassandra, the unit developers interact with is a **table**.

The key difference lies in the **access goal**: rather than normalizing data first and expecting the DBMS to join tables on the fly for arbitrary new queries, wide-column design typically starts from **the questions the application will ask**, then constructs tables and keys tailored to each query pattern. This suits write-heavy workloads, horizontal scaling, and predictable, repetitive access patterns.

| Model | Organization and Primary Access | When Favorable | Related Limitations |
| --- | --- | --- | --- |
| Relational (e.g., PostgreSQL) | Tables, foreign keys, JOINs, indexes, multi-row transactions | Evolving queries, strict constraints, transactional logic | Distributed scaling can be complex |
| Wide-column (e.g., Cassandra) | Partitioned by key; rows within a partition ordered by clustering key | Known-key queries, large datasets, distributed load | Arbitrary JOINs/scans are restricted; often needs duplicated tables |
| Columnar analytics (e.g., Parquet/ClickHouse) | Values of the same column stored together for scanning, compression, and aggregation | Multi-row analytics, `GROUP BY`, aggregations | Not synonymous with wide-column models used for OLTP queries |

**Avoid confusion:** the word "column" in *wide-column* does not mean every analytical query scanning millions of records will be as fast as a columnar data warehouse.

## 2. Key Structure in Cassandra

A Cassandra table has a **primary key** with two parts:

- **Partition key**: identifies the logical partition and routes data to nodes. A partition key can be a single column or a composite tuple of columns.
- **Clustering columns**: order rows *within a partition*, enabling ordered reads or range queries on keys.

General key example:

```sql
PRIMARY KEY ((tenant_id, customer_id, order_month), created_at, order_id)
```

`(tenant_id, customer_id, order_month)` is a **composite partition key**; `created_at` and `order_id` are two **clustering columns**. Notice the nested parentheses: the inner parentheses group the components of the partition key—they are not decorative.

Illustration of a customer's orders for a month:

```text
Partition key = (shop-a, customer-42, 2026-11)
    created_at DESC       order_id        status
    2026-11-21 10:10      o-103           PAID
    2026-11-19 08:00      o-102           SHIPPED
    2026-11-03 14:15      o-101           DELIVERED

Partition key = (shop-a, customer-42, 2026-10)
    2026-10-28 09:40      o-090           DELIVERED
    ...
```

This diagram illustrates logical ordering only. Cassandra distributes replicas and physical data according to cluster configuration; never infer that every partition resides exclusively on a single machine. Queries supplying the full partition key allow the system to locate data directly without scanning unrelated partitions.

For systems like HBase or Bigtable, translate this principle to **row keys and lexicographical row-key ordering**; do not copy Cassandra primary key syntax verbatim to those systems.

## 3. Start from Queries, Not Entity Tables

Consider a multi-store Java order management service. The UI requires three operations:

| ID | Read Need | Frequency and Goal | Suitable Design |
| --- | --- | --- | --- |
| Q1 | View a customer's 20 newest orders in a month | Very frequent, low latency | `orders_by_customer_month` |
| Q2 | View order details by order ID | Frequent, returns one order | `orders_by_id` |
| Q3 | List all `PAID` orders for a store on a given day | Operational processing | Dedicated read table by `(tenant, status, day)`, event stream, or search engine |

The same order may appear in multiple tables. This is **intentional denormalization** to avoid joins and global scans. In return, every replica table needs update rules, drift checks, and a recovery strategy.

A repeatable design workflow:

1. Specify each query: filters, sort order, row limit, SLA, and frequency.
2. Pick the partition key from predicates the application **always knows at query time**, while checking load distribution.
3. Pick clustering keys for ordering/range filters commonly used **within a partition**.
4. Include needed return columns directly in the read table; avoid server-side JOINs.
5. Estimate rows, bytes, and operations per partition over time; decide whether a *time bucket* or grouping is required.
6. Design write, update, delete, pagination, and cross-table reconciliation paths before finalizing the schema.

## 4. Schema Serving Two Core Queries

Below is illustrative CQL for Cassandra. `order_month` is a `YYYY-MM` string computed consistently in **UTC**; the application must convert timestamps to UTC before deriving the bucket.

### Q1 — Order History by Customer and Month

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id    text,
    customer_id  uuid,
    order_month  text,
    created_at   timestamp,
    order_id     uuid,
    status       text,
    amount       decimal,
    currency     text,
    PRIMARY KEY ((tenant_id, customer_id, order_month),
                 created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

Query:

```sql
SELECT order_id, created_at, status, amount, currency
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND order_month = ?
LIMIT 20;
```

Key takeaways from the schema:

- `tenant_id` is in the key to scope queries cleanly per store, though it **does not replace** application-layer authorization checks.
- `customer_id` narrows history to the right customer.
- `order_month` bounds partitions by time so years of history do not accumulate into an ever-growing partition.
- `created_at DESC` optimizes newest-first reads; `order_id` disambiguates two orders sharing the same timestamp.
- `LIMIT 20` caps returned rows; by itself, it **cannot rescue** a query that must filter across the entire table.

For a screen spanning multiple months, the service can query the current month and then walk prior months until enough orders are gathered. Do not assume a global `ORDER BY` works across multiple partitions.

### Q2 — Detail Lookup by Order ID

```sql
CREATE TABLE orders_by_id (
    tenant_id    text,
    order_id     uuid,
    customer_id  uuid,
    order_month  text,
    created_at   timestamp,
    status       text,
    amount       decimal,
    currency     text,
    PRIMARY KEY ((tenant_id, order_id))
);
```

```sql
SELECT customer_id, order_month, created_at, status, amount, currency
FROM orders_by_id
WHERE tenant_id = ?
  AND order_id = ?;
```

Table Q2 duplicates data from Q1. With only table Q1, "look up order by ID" lacks `customer_id` and `order_month` to route to the partition. Cassandra does not automatically provide an efficient lookup path merely because `order_id` exists in a table.

**Do not blindly add `ALLOW FILTERING`** to work around missing key predicates. Post-read filtering at large scale produces unpredictable latency. Secondary indexes and materialized views have narrow applicability depending on version, cardinality, and real load; benchmark before choosing them over a dedicated read table.

### Adding Q3

A table `orders_by_status_day` with partition key `(tenant_id, status, order_day)` and clustering `(created_at, order_id)` can list orders by status/day. However, changing status from `PAID` to `SHIPPED` requires **removing the old projection row** and writing the new one. For flexible aggregation or search, an event-driven analytics/search store may fit better than maintaining excessive Cassandra tables.

## 5. Implementing Queries in Java

The following example uses the **Apache Cassandra Java Driver 4.x** API. A lifecycle-managed `CqlSession` is injected into the repository. `PreparedStatement` is prepared once and reused; record limits are validated in the service layer.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public final class OrderHistoryRepository {
    public record OrderSummary(
            UUID orderId,
            Instant createdAt,
            String status,
            BigDecimal amount,
            String currency) {}

    private final CqlSession session;
    private final PreparedStatement findByCustomerMonth;

    public OrderHistoryRepository(CqlSession session) {
        this.session = session;
        this.findByCustomerMonth = session.prepare(
            "SELECT order_id, created_at, status, amount, currency " +
            "FROM orders_by_customer_month " +
            "WHERE tenant_id = ? AND customer_id = ? " +
            "AND order_month = ? LIMIT ?");
    }

    public List<OrderSummary> findRecent(
            String tenantId, UUID customerId, YearMonth month, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        ResultSet rows = session.execute(findByCustomerMonth.bind(
                tenantId, customerId, month.toString(), limit));

        List<OrderSummary> result = new ArrayList<>();
        for (Row row : rows) {
            result.add(new OrderSummary(
                row.getUuid("order_id"),
                row.getInstant("created_at"),
                row.getString("status"),
                row.getBigDecimal("amount"),
                row.getString("currency")));
        }
        return result;
    }
}
```

This example assumes tables exist, the session keyspace is configured, and inputs passed identity/authorization checks upstream. `YearMonth.toString()` formats `YYYY-MM` matching the bucket convention; when deriving the month from an `Instant`, use `YearMonth.from(instant.atZone(ZoneOffset.UTC))` so timezone differences never split one order across two buckets.

Distinguish **`LIMIT`** from **pagination**: `LIMIT` caps rows for this query; for longer lists, the driver fetches pages via Cassandra paging state. Production APIs need a cursor/paging state, per-page bounds, and logic to transition across months. Do not use `OFFSET`-style pagination as in relational SQL; Cassandra does not support random-offset skipping efficiently. When new writes arrive continuously, define stable ordering rules to prevent duplicates or skipped rows across pages.

## 6. Writing Data and Cross-Table Consistency

When creating an order, the application must:

1. Generate a stable `order_id` and compute `order_month` from `created_at`.
2. Write order details to `orders_by_id`.
3. Update the corresponding projection in `orders_by_customer_month`.
4. Ensure failures between the two writes are detected, retried, and reconciled.

Two conceptual CQL statements:

```sql
INSERT INTO orders_by_id (
    tenant_id, order_id, customer_id, order_month,
    created_at, status, amount, currency
) VALUES (?, ?, ?, ?, ?, ?, ?, ?);

INSERT INTO orders_by_customer_month (
    tenant_id, customer_id, order_month, created_at,
    order_id, status, amount, currency
) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
```

Never treat two read tables as independent entities that both "own" truth. Choose an **authoritative source**, then decide how projections are built and repaired: e.g., write order state to the authoritative source, emit events over a durable channel, let consumers upsert the history table by stable ID, and run reconciliation jobs for missing rows. That design accepts **projections temporarily lagging** behind the source.

Cassandra offers batches and tunable consistency levels, yet **multi-partition batches are not equivalent to SQL transactions with full isolation and rollback**. Do not use large batches over unrelated partitions expecting higher throughput. When needing "insert only if absent", evaluate **lightweight transactions (LWT)** such as `IF NOT EXISTS` and their latency trade-offs; do not enable LWT indiscriminately on every write.

In Java, repositories should separate transient retryable errors from data/authorization errors that must not retry forever. Fixed primary keys make idempotent rewrites easier to control; if data mutates across retries, enforce explicit versioning, write timestamps, or event ordering rules.

## 7. Partition Size and Load Distribution

Choosing a partition key solely for `WHERE` convenience is insufficient. You must examine **row count** and **access concentration**:

- **Oversized partition**: one customer accumulates millions of orders over years in a single partition; compaction, reads, and maintenance become costly.
- **Hot partition**: one store/customer gets massive traffic; adding cluster nodes does not split requests hitting the exact same partition key.
- **Tiny partitions or overly fine buckets**: the application must read dozens of partitions for one screen; query round trips and merge overhead spike.
- **Skewed keys**: partitioning by `status` with a few values like `PAID` and `NEW` creates hotspots even with many customers.

Sample estimate: if a customer places **10,000 orders/month** and each row in the history table averages **1 KiB/order**, raw row data alone is ~**10 MiB/partition**, excluding metadata and storage overhead. If a customer has 100× that volume, monthly buckets stop working. Consider daily buckets, deterministic sharding, or separate read paths—accounting for how the application queries and merges results.

Base design on actual distributions: p50 and p99 rows/partition, partition byte sizes, per-key throughput, p95/p99 latency, tombstones, timeouts, and compaction overhead. No single partition size is "right" for all systems and workloads.

## 8. Query Limitations and Common Pitfalls

| Pitfall | Why It Causes Problems | Mitigation |
| --- | --- | --- |
| "Create an orders table like SQL and query anything" | Queries missing the partition key trigger costly scans/filtering | Enumerate access patterns before finalizing keys |
| "Use only `customer_id` as partition key" | Unbounded history yields huge partitions | Add an appropriate time bucket |
| "Partition by `status`" | Low cardinality funnels load onto one key | Combine keys and time; consider sharding |
| "Use `ALLOW FILTERING` for system-wide search" | Drives up bytes read and unpredictable latency | Dedicated read table or search/analytics engine |
| "Updating two tables sequentially is transactional" | Network failures leave tables out of sync | Authoritative source, retries, events, and reconciliation |
| "`DELETE`/TTL is always cheap" | Tombstones degrade reads and compaction | Define retention, TTL design, and tombstone monitoring |
| "`COUNT(*)` is an instant statistic" | Counting large datasets can be very expensive | Maintain separate counters/aggregates |
| "Reading in any sort order is fast" | Ordering relies on clustering keys inside a partition | Design clustering order from queries upfront |

Regarding data lifecycle: for order records needed for financial reconciliation, **never enable TTL arbitrarily**. Deletions and TTLs generate tombstones in Cassandra's storage engine; retention/deletion must align with business rules, backups, recovery, and legal requirements. For sensitive data, encrypting in transit and at rest, enforcing tenant authorization, binding parameters, and avoiding sensitive log dumps are shared responsibilities of Java and the store.

## 9. When to Choose Wide-Column?

**A good fit** when scale is large, write volume is high, query patterns are stable, lookups use known routing keys, data duplication is acceptable, and the team can operate a distributed cluster. Examples: device event series by time range, account activity history, sensor readings by device and day.

**Consider alternatives** when business logic depends on ad hoc JOINs, exploratory analytics, multi-entity transactions with strict invariants, or when small data sizes make the cost of maintaining read tables and distributed clusters outweigh benefits. A Java system may keep a relational DB as the transactional source, wide-column for high-load operational reads, and an analytics store for aggregations—requiring clear sync pipelines and data ownership.

## 10. Applied Exercise and Self-Check

**Scenario:** an IoT platform ingests 2,000 measurements/minute from a device, needs the latest 100 readings, and displays data for a given hour. Initial proposal:

```sql
PRIMARY KEY (device_id, measured_at)
```

Answer:

1. What problems can `device_id` cause after several months? If there are many devices where most emit little data, how does load distribution shift?
2. How would you add an hour/day bucket to the partition key, and why must you understand read patterns before choosing?
3. To find "all devices with temperature > 70°C", is the per-device readings table sufficient?
4. When late events arrive, how can older records alter "latest" result pages? What client rules are needed?

**Reference notes:** a lone `device_id` partition grows unboundedly over time; adding `(device_id, day_bucket)` or `(device_id, hour_bucket)` with `measured_at DESC` bounds partitions, though hourly buckets require reading more partitions when viewing multi-hour ranges. Finding all devices exceeding a threshold requires an alert projection, stream processor, or dedicated index rather than scanning every partition in real time. Sequential pagination requires deterministic ordering by timestamp plus a unique tie-breaker key, along with a clear cursor/paging state strategy.

**Pre-production design checklist:**

- Every read API has a `WHERE` clause matching the partition/clustering keys and sort order.
- Partition size/load distribution is estimated using growth projections and largest customers.
- Every duplicated table has an authoritative source, update pipeline, retry logic, and reconciliation.
- Query bounds, pagination, timeouts, and consistency levels are tested under representative load.
- Plans exist for schema evolution, monitoring, security, retention/deletion, and recovery.

The decisive principle in the wide-column model is **modeling data from queries and real load behavior**. A sound schema enables Java applications to hit the right partition and read the exact row slice needed while keeping duplication, growth, and update consistency under control.
