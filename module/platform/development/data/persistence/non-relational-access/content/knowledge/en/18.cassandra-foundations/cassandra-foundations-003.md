# Designing Tables Around Access Patterns Instead of Expecting Arbitrary Joins

A Java application stores orders, customers, and line items. Coming from a relational background, a developer might create three normalized tables—`customers`, `orders`, and `order_items`—and expect to run a `JOIN` to return a customer's 20 newest orders, filtered by status and sorted by time. With Apache Cassandra, that approach usually leads to unsupported queries or very expensive data scans: **Cassandra is optimized for read paths where the partition key is known upfront, not arbitrary runtime joins**.

This lesson belongs to the **Cassandra Foundations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module examines how Java applications access document, key–value, wide-column, and graph stores via MongoDB, Redis, Cassandra, and Neo4j, along with driver selection, read/write models, indexing, consistency, transactions, scaling, and error handling. Here, the focus is **query-first data modeling**: deriving tables, partition keys, clustering columns, partition sizing, and projection update strategies from business queries—without trying to emulate a full relational database in Cassandra.

After this lesson, you will be able to:

- Explain why Cassandra organizes data by **partitions** and **clustering order**, unlike "store one normalized copy and JOIN when needed."
- Inventory API questions before creating tables; choose keys and controlled **table-per-query** models.
- Write CQL for ID lookups, order lists by customer and month, single-order event histories, and valid paginated queries.
- Identify oversized partitions, hot partitions, scan queries, `ALLOW FILTERING`, indexes, and the difference between single-partition and cross-partition queries.
- Design denormalization using event IDs, versions, idempotency, consistency levels, and reconciliation when multiple tables cannot update as a general SQL transaction.
- Use Java Driver 4.x with prepared statements, bound values, paging, and consistency levels, and validate the model against representative data and load.

## 1. Shifting the Question: From "Which Entities?" to "Which Keys Does the API Query By?"

In relational databases, schemas usually separate entities and relationships, joining via foreign keys at query time. Cassandra prioritizes efficient read paths when **the target partition key is known beforehand**; therefore, start from the APIs:

| API or use case | Inputs actually known at query time | Data to return | Ordering / limits |
| --- | --- | --- | --- |
| `GET /orders/{id}` | `tenantId` and `orderId` | Order details | Single order |
| `GET /customers/{id}/orders?month=...` | `tenantId`, `customerId`, month | Order list | Newest first, page size 20 |
| `GET /orders/{id}/events` | `tenantId`, `orderId` | Event history | Newest first, page size 50 |
| `GET /tenant/orders?status=PAID&day=...` | Tenant, status, day | Orders by status | Paginated; may span shards |
| `GET /products/{sku}` | Tenant and SKU | Product description | Single product |
| `GET /search?q=...` | Keyword string without partition key | Catalog-wide text search | Usually needs separate search model/index or engine |

If an API demands "allow filtering and sorting by any user-chosen column," that is not a natural workload for pure Cassandra. You may need to **revise the API contract**, add dedicated access tables, or choose another database/engine instead of assuming you can run `SELECT ... WHERE anything ORDER BY anything`.

### Five-Step Query-First Mindset

1. **Write the query in business terms**: what parameters are known at read time, how many rows are needed, and how are they ordered?
2. **Define the partition**: which set of rows is commonly read together and should sit on the same access path?
3. **Define clustering**: row ordering within the partition and range-query needs.
4. **Define size and growth**: how large can a partition grow, and could it create a hotspot?
5. **Intentionally accept data duplication**: a single entity may appear in multiple tables serving different APIs.

Cassandra **does not forbid** having an entity table keyed by ID. However, an `orders_by_id` table will not automatically serve "a customer's 20 newest orders" just because it contains `customer_id` and `created_at`. If those fields do not align with the access keys, the query will require substantial distributed work or be rejected.

## 2. Partition Keys and Clustering Columns Dictate Query Shape

In CQL, `PRIMARY KEY` has two conceptual layers:

- **Partition key** determines token/data distribution across nodes and groups rows belonging to a logical partition.
- **Clustering columns** determine row ordering and uniqueness **within** a partition; they support traversal and filtering along suitable prefixes/ranges.

Example:

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_minor bigint,
    currency text,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Breakdown:

| Component | Example value | Role |
| --- | --- | --- |
| `tenant_id` | `T-1` | Scopes tenant inside partition and access policies |
| `customer_id` | Customer UUID | Groups orders by customer |
| `month_bucket` | `2026-11` | Bounds unbounded partition growth over time |
| `created_at` | Order creation timestamp | Primary clustering column, reads newest first |
| `order_id` | Order UUID | Distinguishes two orders with the same timestamp, ensures stable ordering |
| `status`, `total_minor` | Display data | Payload columns; do **not** automatically provide arbitrary filter paths |

**The entire triple** `(tenant_id, customer_id, month_bucket)` is the partition key. Two customers in the same month do not share a partition, and one customer across two months spans two distinct partitions.

Reading along the designed path:

```sql
SELECT order_id, created_at, status, total_minor, currency
FROM orders_by_customer_month
WHERE tenant_id = 'T-1'
  AND customer_id = 2d219b5e-18a5-4ac4-bd82-dcfa3fc6dcab
  AND month_bucket = '2026-11'
LIMIT 20;
```

Rows in the partition are traversed in the defined clustering order, so `LIMIT 20` returns up to 20 rows in the table's default order. You may write `ORDER BY created_at DESC, order_id ASC` when consistent with clustering order and CQL rules, but you **cannot** arbitrarily sort by `total_minor` if the schema does not support it.

### Distinguishing Two PRIMARY KEY Syntaxes

```sql
-- Single-column partition key, one clustering column:
PRIMARY KEY (customer_id, created_at)

-- Composite three-column partition key, two clustering columns:
PRIMARY KEY ((tenant_id, customer_id, month_bucket), created_at, order_id)
```

The nested parentheses in the second variant are a crucial part of the schema: they denote a **composite partition key**. Changing column positions or parentheses changes both data distribution and supported queries.

### Cassandra Has No Default "Table-Wide Order"

Clustering order applies **within each partition**, not as a cluster-wide sorted index. If you ask for "the 20 newest orders across all customers in a tenant," Cassandra cannot merge all partitions for free simply because each partition is sorted by `created_at`.

## 3. Why Not Expect Arbitrary JOINs, Foreign Keys, and GROUP BY?

A familiar relational model:

```sql
-- Relational SQL illustrating the need; NOT a valid CQL query.
SELECT o.id, o.created_at, o.status, c.display_name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.tenant_id = ?
  AND c.id = ?
ORDER BY o.created_at DESC
LIMIT 20;
```

Cassandra CQL does not provide **arbitrary server-side relational JOINs** between two tables like that example. Cassandra also lacks automatic foreign-key constraints/cascades like a general-purpose relational SQL engine. If you need customer names when listing orders, several strategies exist:

1. **Denormalize** only the display fields actually needed into `orders_by_customer_month`, such as `customer_name_at_purchase`.
2. **Application-side batch fetch**: read orders by partition, then look up customer details from `customers_by_id` with bounded requests; handle consistency between the two reads.
3. **Keep historical snapshots** on the order when business meaning requires values at purchase time rather than "joining current info" and retroactively altering old invoices.
4. If complex relationships, deep graph traversals, ad-hoc aggregations, or search are mandatory, **evaluate Neo4j/MongoDB or specialized engines** against workload and synchronization costs.

### GROUP BY and Aggregations Are Limited, Not an Analytics Warehouse

Cassandra supports certain aggregations or `GROUP BY` forms constrained by primary key/query shape in specific versions, but that does not mean you can freely execute `GROUP BY status, region` across the cluster cheaply. A `COUNT(*)` across many large partitions can also be very expensive.

If an API requires daily order totals, better options include:

- An aggregate summary table `daily_order_totals_by_tenant` updated from deduplicated events.
- An analytics system or batch job for large-scale aggregations.
- Reading a known set of partitions and aggregating **within bounds** in Java if fan-out is small and SLOs are clear.

Never pick one table simply because it "has every field" and hope the server will join, filter, and aggregate arbitrarily.

## 4. Example Order System: One Entity, Many Tables

This design assumes a business source emitting events containing `tenantId`, `orderId`, `customerId`, `createdAt`, `status`, and `version`. Cassandra serves known query paths; depending on the architecture, it may be authoritative for certain data or a read model fed from another source.

### 4.1. Lookup by ID

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    customer_id uuid,
    created_at timestamp,
    status text,
    version bigint,
    total_minor bigint,
    currency text,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Query:

```sql
SELECT customer_id, created_at, status, version, total_minor, currency
FROM orders_by_id
WHERE tenant_id = ?
  AND order_id = ?;
```

Strength: both partition key values are supplied, routing the query to a single partition. It **does not solve** finding all orders for a customer because customer is not part of the key.

### 4.2. Order List by Customer and Month

Use `orders_by_customer_month` from Section 2. The same order exists in both `orders_by_id` and `orders_by_customer_month`. This is **intentional data duplication to support queries**, not accidental over-modeling.

If a user wants the last three months, the application can query up to three monthly partitions and merge results chronologically with a bounded fan-out and clear pagination/continuation token. You cannot assume a single `SELECT ... WHERE month_bucket IN (...) ORDER BY created_at DESC` will provide global ordering like a joined, sorted SQL table.

### 4.3. Event History for One Order

```sql
CREATE TABLE order_events_by_order (
    tenant_id text,
    order_id uuid,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload_json text,
    PRIMARY KEY ((tenant_id, order_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

Query:

```sql
SELECT event_time, event_id, event_type, payload_json
FROM order_events_by_order
WHERE tenant_id = ?
  AND order_id = ?
LIMIT 50;
```

Because the event log is keyed by `order_id`, reading **one order's** history is natural. However, if an aggregate accumulates millions of events in a single partition, it still risks growing too large. In that case, add a **time bucket** to the partition key or use an appropriate archival mechanism.

`payload_json` is illustrative; sensitive fields, schema versioning, serializer format, and payload size must be managed carefully. Do not stuff unboundedly large blobs into every row just because the partition key is right.

### 4.4. Orders by Status for a Tenant on a Day

An easy-to-get-wrong design:

```sql
-- Illustrating an ANTI-PATTERN under high write volume.
CREATE TABLE orders_by_status_bad (
    status text,
    created_at timestamp,
    order_id uuid,
    tenant_id text,
    PRIMARY KEY ((status), created_at, order_id)
);
```

With only a handful of statuses like `CREATED`, `PAID`, and `CANCELLED`, all `PAID` orders pile into one giant/hot partition. All tenants are also mixed into the same access key. This is not a sound "status index" for a high-load multi-tenant system.

A bounded alternative:

```sql
CREATE TABLE orders_by_tenant_status_day_shard (
    tenant_id text,
    status text,
    day_bucket date,
    shard smallint,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, status, day_bucket, shard),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Reading `PAID` orders for `T-1` on 2026-11-29 requires querying **the relevant shards** and merging in the application; `shard` can be computed deterministically via `hash(orderId) mod N` under a versioned convention. If N=8, the application may read 8 partitions to compute the day's top 20. This is an explicit trade-off: **better write distribution at the cost of higher read fan-out**.

Do not pick N arbitrarily. Choose it based on projected volume, tenant distribution, concurrency, and read SLOs. For small tenants, extra shards can add unnecessary complexity.

## 5. Oversized Partitions, Hot Partitions, and Bucketing

A partition can be excessive in **size** or excessive in **traffic**. These are two distinct problems:

- **Large partition:** holds too many rows/tombstones, slowing reads, compaction, repair, and increasing memory pressure.
- **Hot partition:** receives excessive request rates on a single key, creating a hotspot even if the partition is small.
- **Skew:** one customer/tenant owns a disproportionate share of data, making an "average 20 orders per customer" model blind to worst cases.

### Estimating Before Creating Tables

Suppose a typical customer places 30 orders/month, each summary row roughly 400 bytes before metadata/index overhead. A 30-order monthly partition is small. Yet a wholesale customer placing 300,000 orders/month yields a drastically different row set; meanwhile, 10,000 writes/second to a single partition causes a hotspot even with short retention.

A rough estimation formula:

```text
rows_per_partition ≈ writes_for_entity_per_day × days_per_bucket

logical_payload_bytes ≈ rows_per_partition × avg_payload_bytes

physical_storage_bytes depends on:
  replication factor, column/metadata overhead, tombstones,
  compaction, compression, indexes, and system version
```

This formula is only for **guidance**, not a substitute for real cluster measurements. Cassandra has no single row/partition count that is "right for every application." Inspect P95/P99 distributions, hottest customers/tenants, largest partition sizes, and growth rates.

### Time-Based Bucketing

Use `month_bucket=2026-11` if monthly data stays within budget. If too large, move to `day_bucket` or `week_bucket`, keeping in mind:

- Smaller buckets reduce rows/partition.
- Smaller buckets increase the number of partitions read for longer date ranges.
- If a single day is still hot, add a **deterministic shard** to the partition key.
- When changing bucket/shard rules, existing data stays under old rules; you need migrations or multi-version query support.

### Event Time vs. Ingest Time

For late-arriving events, decide consistently whether `day_bucket` uses **eventTime** or **ingestedAt**. Bucketing by ingest date while querying history by event date misses late events. This is a data-semantics decision, not merely picking a CQL `date` type.

### TTL Is Not "Free Deletion"

TTL can be used for temporary data:

```sql
INSERT INTO order_events_by_order (
    tenant_id, order_id, event_time, event_id, event_type, payload_json
) VALUES (?, ?, ?, ?, ?, ?)
USING TTL 2592000;
```

Here, TTL is an illustrative 30 days (2,592,000 seconds). Expired records generate tombstones and are physically reclaimed according to compaction, GC, and repair rules; never treat TTL as instantaneous zero-cost deletion. Applying TTL to financial, audit, or legally regulated retention data requires separate review.

## 6. Valid Queries: Partition Equality, Clustering Ranges, and LIMIT

With `orders_by_customer_month`:

```sql
-- Read an entire partition, capped row count:
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 20;

-- Range on clustering column:
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
  AND created_at < ?
LIMIT 50;
```

Cassandra enforces specific CQL rules around:

1. Providing the **full partition key** when directly targeting a partition.
2. Clustering column predicates following supported **prefix/order** constraints.
3. Range filters generally appearing after suitable clustering equalities.
4. `ORDER BY` adhering to declared clustering order and supported access paths.
5. `LIMIT` capping **returned rows**, without making a partition-less query cheap.

An unsuitable query:

```sql
-- No access path by customer/status in this table's design:
SELECT *
FROM orders_by_id
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
```

`orders_by_id` has neither a partition key on `status` nor clustering sort on `created_at`. Do not expect an optimizer to scan the entire cluster, sort, and join like an analytical database.

### Can IN Replace a Cluster-Wide Scan?

`IN` is supported by CQL under certain conditions, yet fanning out across many partitions or values carries substantial cost. Using `IN` with thousands of partition keys as a shortcut around schema design still yields unpredictable queries. If the application knows a small partition set upfront, bounded concurrent queries and controlled merges are sometimes easier to manage.

### Ordering and Tie-Breaker Keys on Timestamp Collisions

If two orders share `created_at`, the `order_id` clustering column guarantees deterministic ordering inside the partition. For keyset pagination, consider **both timestamp and tie-breaker key**. Filtering only `created_at < lastTimestamp` can skip orders sharing the boundary timestamp.

## 7. ALLOW FILTERING, Indexes, and Why They Do Not Replace Query-First Design

You may encounter a Cassandra error when a query requires unsupported filtering. Adding `ALLOW FILTERING` just to make it run **does not** make the query optimal.

```sql
-- WARNING ILLUSTRATION, not a default production choice:
SELECT * FROM orders_by_id
WHERE status = 'PAID'
ALLOW FILTERING;
```

At scale, the coordinator may touch many partitions/rows to locate a small result set. Latency grows with cluster size, data distribution, and filter selectivity; tests passing on 500 rows tell you nothing about 500 million rows.

### Alternative Access Options

| Tool | When to consider | What still must be designed |
| --- | --- | --- |
| **Dedicated query table** | Critical APIs, frequent access, stable filters/sorts | Multi-write cost, partitioning, replay, consistency |
| **Traditional secondary index** | Certain attribute lookups under suitable workload/version conditions | Selectivity, cardinality, data distribution, node load |
| **Storage-Attached Index (SAI)** | When **Cassandra version/distribution supports it**, for querying selected non-key columns | Index does not replace JOIN; evaluate query planner, resources, and limits |
| **Materialized view (MV)** | When version/deployment supports it and constraints fit | Primary-key/consistency constraints, build/repair, write cost, operations |
| **Dedicated search/analytics system** | Full-text search, ad-hoc sorts/filters, global reporting | Event sync, projection lag, source of truth |
| **Bounded client-side aggregation** | Small, known partition set, lightweight responses | Fan-out, timeouts, merge/sort, pagination |

Never assume index/MV features have identical support across **Apache Cassandra, different Cassandra releases, and CQL-compatible services**. When selecting one, document exact version/distribution, index type, workload, consistency, and measure on a representative cluster.

### Why Not Put an Index on Every Field?

Relational CRUD systems often allow flexible queries and tack on indexes later. In Cassandra, each index carries maintenance overhead and still cannot synthesize arbitrary cross-partition joins or sorts. If an API must find orders by `customerId + month` always sorted newest first, a dedicated query table is far more predictable than relying on scattered indexes.

## 8. Denormalization: Write Multiple Copies for Fast Reads, but Define the Source of Truth

From a single `OrderCreated` event, the application may update:

```text
Command accepted / authoritative event
            |
            v
        OrderCreated
        (eventId, orderId, customerId, version, ...)
            |
            +------> orders_by_id
            |
            +------> orders_by_customer_month
            |
            +------> order_events_by_order
            |
            +------> optional status/day read model
```

A single order row appears across multiple tables with different keys. They are **not the same physical record**, and Cassandra does not synchronize contents across tables just because they share `orderId`.

### Three Distinct Roles to State Clearly

- **Authoritative model / source of truth:** decides whether a state transition is valid and committed.
- **Read model / projection:** table tailored to an API, updated from the source or events.
- **Aggregate / report:** derived metrics that may need deduplication, watermarks, and reconciliation.

If Cassandra is the authoritative store, you must design conditional operations, logical uniqueness keys, and invariant-protecting boundaries. If Cassandra is purely a read model fed by MongoDB events, the application **must not** tell MongoDB to roll back simply because the Cassandra projection is lagging.

### The Hardest Case: Status Updates or Deletions

Suppose an order transitions from `CREATED` to `PAID`:

- `orders_by_id` must update `status` and increment `version`.
- `orders_by_customer_month` holds a copy of `status` that needs updating.
- `orders_by_tenant_status_day_shard` may need to delete the row from the `CREATED` partition and insert one into the `PAID` partition.
- `order_events_by_order` needs the new transition event appended.

You cannot assume these four changes **update atomically and become visible simultaneously like a cross-table SQL transaction**. You need a protocol, progress markers/versions, idempotent retry handling, and reconciliation if a worker crashes mid-flight.

### Do Not Treat Logged Batches as General SQL Transactions

Cassandra supports **logged batches**, helping mutations within a batch eventually apply under batch-log semantics where supported; however, they **do not** guarantee general multi-partition read isolation, arbitrary joins, or ACID-style runtime rollbacks across multi-store workflows.

Multi-partition unlogged batches lack even the eventual atomicity properties of logged batches. Batches should not be used as a "speed button" to ingest across thousands of partitions; doing so puts heavy load on the coordinator. For independent writes, bounded-concurrency asynchronous prepared statements are usually a better fit.

## 9. Consistency Levels, Concurrent Writes, and Event Ordering

Cassandra allows setting consistency level per operation. In a single datacenter with replication factor `RF=3`:

| Consistency level | Illustrative response scope | Misconceptions to avoid |
| --- | --- | --- |
| `LOCAL_ONE` | One local replica | Confirmed write may not have reached other replicas; reads may see stale data |
| `LOCAL_QUORUM` | Majority of replicas in local DC, e.g., 2/3 | Does not make multi-table updates an atomic transaction |
| `QUORUM` | Majority across the request's replica scope | Not necessarily optimal for multi-DC topologies |
| `ALL` | All required replicas respond | Sensitive to slow/unavailable nodes; does not enable JOINs |
| `LOCAL_SERIAL` / `SERIAL` | Serial consistency for **LWT/conditional operations** | Does not replace regular CL and does not apply to all updates |

The `R + W > RF` intuition shows that quorum reads and writes overlap on at least one replica under proper conditions; however, that is **insufficient** to declare the whole workload linearizable. Cassandra still uses cell-level timestamps/last-write-wins for regular operations, repair, tombstones, and conflict resolution. Clock skew or out-of-order event arrival can still produce unexpected final projections.

### LWT When Conditions Are Truly Needed

Example:

```sql
UPDATE orders_by_id
SET status = 'PAID', version = 5
WHERE tenant_id = 'T-1'
  AND order_id = 2af41a1c-0c31-445b-9006-ea765f1fbbdb
IF status = 'CREATED' AND version = 4;
```

Statements with `IF` execute a **lightweight transaction (LWT)**. Returning `[applied]=true` or `false` is a processed conditional result, distinct from a timeout exception. LWT carries consensus overhead; do not turn every projection mutation into an LWT without an invariant to protect.

**Limitation:** LWT guards the condition within the supported operation/partition scope. It does not create an arbitrary ACID transaction across four tables in four partitions, nor does it guarantee external payment processing happens only once.

### Event Versions and Idempotency

A projection consumer should track `eventId`, `aggregateId`, `aggregateVersion`, and `payloadHash`. When receiving:

```text
OrderPaid(orderId=O-17, version=9)
OrderCancelled(orderId=O-17, version=8)   # arrives late
OrderPaid(orderId=O-17, version=9)        # redelivered
```

Never blindly "apply in arrival order." Implement policies to reject stale/replayed events, or use an ordered event-sourced model with rebuild capability. Cassandra timestamps must not be treated as a reliable business-ordering mechanism; a late message arriving with a newer write timestamp can overwrite state unless versions are checked.

One design pattern is a **progress/version row** guarded by conditional updates within an eligible partition, paired with stable event keys and projection rebuilds. If the progress marker and the read-model row live in **different partitions**, an LWT on the marker alone does not make both commit together; you need an appropriate outbox/processing protocol and failure reconciliation.

## 10. Java Driver 4.x: Queries Must Reflect the Designed Keys

Cassandra Java Driver 4.x provides `CqlSession`, `PreparedStatement`, `BoundStatement`, and execution profiles/consistency levels. For fixed-shape queries, prepared statements separate CQL from input, cut parse overhead, and prevent arbitrary CQL string concatenation.

### Query by Partition Key

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraOrderByIdRepository {
    private final CqlSession session;
    private final PreparedStatement select;

    public CassandraOrderByIdRepository(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
            "SELECT customer_id, created_at, status, version, " +
            "total_minor, currency FROM orders_by_id " +
            "WHERE tenant_id=? AND order_id=?"
        );
    }

    public OrderView find(String authorizedTenant, UUID orderId) {
        var bound = select.bind(authorizedTenant, orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(bound).one();
        if (row == null) return null;

        return new OrderView(
            orderId,
            row.getUuid("customer_id"),
            row.getInstant("created_at"),
            row.getString("status"),
            row.getLong("version"),
            row.getLong("total_minor"),
            row.getString("currency")
        );
    }

    public record OrderView(
        UUID orderId,
        UUID customerId,
        java.time.Instant createdAt,
        String status,
        long version,
        long totalMinor,
        String currency
    ) {}
}
```

`authorizedTenant` must come from an authenticated/authorized context rather than blindly trusting client input. The code assumes required columns are non-null and match types; production code needs null/missing handling, codec error handling, timeouts, and domain types. `LOCAL_QUORUM` only carries its intended meaning when the session's local datacenter and replication strategy are properly configured.

### Listing by Customer and Bucket

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraCustomerOrdersRepository {
    private final CqlSession session;
    private final PreparedStatement listByMonth;

    public CassandraCustomerOrdersRepository(CqlSession session) {
        this.session = session;
        this.listByMonth = session.prepare(
            "SELECT order_id, created_at, status, total_minor " +
            "FROM orders_by_customer_month " +
            "WHERE tenant_id=? AND customer_id=? AND month_bucket=? " +
            "LIMIT 20"
        );
    }

    public List<OrderListRow> firstPage(
            String authorizedTenant, UUID customerId, String monthBucket) {
        var bound = listByMonth.bind(
                authorizedTenant, customerId, monthBucket)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setPageSize(20);

        List<OrderListRow> result = new ArrayList<>();
        for (Row row : session.execute(bound)) {
            result.add(new OrderListRow(
                row.getUuid("order_id"),
                row.getInstant("created_at"),
                row.getString("status"),
                row.getLong("total_minor")
            ));
        }
        return result;
    }

    public record OrderListRow(
        UUID orderId,
        java.time.Instant createdAt,
        String status,
        long totalMinor
    ) {}
}
```

Because the CQL has `LIMIT 20`, this example returns at most 20 rows and **is not a full multi-page implementation**. `setPageSize(20)` adjusts the driver's fetch page size, not "offset 20." For a real paginated API, use paging state or a clustering-compliant keyset approach, and document what happens if data mutates during pagination.

A single-partition `LIMIT 20` read can be fast, but if the UI wants the 20 newest orders **across three months**, the application must cap and coordinate the monthly partitions and merge them. There is no way to automatically sort across all partitions with that CQL statement alone.

### Driver Routing Cannot Fix a Broken Schema

The driver uses routing keys and statement metadata to choose coordinators; prepared statements with full partition keys enable effective token-aware routing under properly configured topologies. However, the driver cannot turn a query missing its partition key into an efficient lookup, and setting `LOCAL_QUORUM` does not index `status`.

Avoid creating a new `CqlSession` per HTTP request. Manage the session lifecycle at the application tier, reusing pools/connections, tracking pool-wait and query timeouts, and closing the session on shutdown.

## 11. Pagination, Fan-Out, and Result Bounds

### Pagination Within a Single Partition

Cassandra Java Driver supports paging state to fetch subsequent pages without SQL-style offset re-scans. Paging state is an opaque token tied to the query, parameters, and driver context; never alter it or reuse it across different queries.

API rules:

- Rely on explainable clustering order and expose **cursors** instead of arbitrary `OFFSET`s.
- Protect client-held cursors via encoding/signing/validation bound to tenant, query, and expiration; prevent clients from swapping tokens to access unauthorized data.
- When data is concurrently inserted/deleted while paging, pages do not automatically reflect a fixed historical snapshot.
- Cap maximum pages/rows and enforce deadlines; never let one request pull an entire huge partition into memory.

### Fan-Out Across Multiple Partitions

Consider "the 20 newest orders across an entire month for a tenant" spread over 16 shards and multiple customers. One strategy reads a small page from each shard, merges by `created_at + order_id`, and returns 20 items—requiring:

1. Bounded shard count and concurrent request limits.
2. Per-shard cursors or traversal checkpoints.
3. Deterministic tie-breaking comparison when timestamps match.
4. Timeout policy when one shard stalls: explicit partial result, retry that shard, or return unavailable?
5. Measuring P95/P99 latency under realistic fan-out and data volume.

If fan-out grows to thousands of partitions per page, this access pattern likely does not fit Cassandra or needs a different read model/analytics engine.

### Distinguishing ORDER BY from Sorting in Java

Using clustering for ordered single-partition reads is far cheaper than pulling millions of rows into Java to sort. Having Java merge a **small, known set of partitions** can be reasonable; sorting an entire database in Java is not a sustainable solution.

## 12. Comparing Cassandra with MongoDB, Redis, and Neo4j by Workload

| Application need | Cassandra | MongoDB | Redis | Neo4j |
| --- | --- | --- | --- | --- |
| Partition-key lookup, high write throughput, stable queries | Natural if partitioning/clustering are designed properly | Possible with document indexes | Natural for key lookups | Possible, though not its sole strength |
| Arbitrary relational JOINs across entities | **Not the default model** | Supports `$lookup` within supported scopes/configs | Usually handled by app/scripts | Relationships/traversal are a core strength |
| Fetching co-accessed data together | Denormalize into query-specific tables | Embed documents | Single value/hash per key | Fetch via relationship patterns |
| Ad-hoc cluster-wide sort/filter | Needs benchmarked index/read model/analytics | Depends on indexes/aggregation | Needs custom structures | Depends on schema/indexes/traversals |
| Counters / ephemeral caches | Has counter semantics, but watch retries | Atomic document updates | `INCR`, TTL fit caches/rate-limiting well | Not primary use case |
| Multi-hop, evolving relationships | Requires many specialized tables/queries | Limited aggregation depending on model | No native general traversal | Well suited to graph traversal |

This table is not meant for picking an engine from a single buzzword. Consider data volume, read/write ratio, durability/consistency needs, operational expertise, and multi-store synchronization cost. Moving a complex query from Cassandra to Neo4j does not eliminate cross-product transactions; it introduces event synchronization and another read model to manage.

## 13. Diagnosing Bad Models Through Anti-Patterns

| Anti-pattern | Why it causes trouble | Fix |
| --- | --- | --- |
| Creating `orders(id, customer_id, status, created_at, ...)` and filtering every field | Lacks suitable partition keys for most queries | Inventory APIs and create bounded dedicated tables |
| Partitioning cluster-wide by `status` | Low cardinality, hot/large partitions, mixed tenants | Tenant + time bucket + shard when needed |
| One partition holding all tenant events forever | Unbounded partition growth, costly tombstones/repair | Time bucketing and retention strategy |
| Adding `ALLOW FILTERING` to "fix" every query | Can trigger massive scans/fan-out | Redesign primary keys, dedicated tables, or benchmarked indexes |
| Using `LIMIT 20` assuming the query is cheap | LIMIT does not prevent scans/filters lacking an access path | Ensure bounded partitions or real index paths |
| Using multi-partition batches as SQL transactions | No general cross-table isolation/rollback | Event protocols/idempotency/reconciliation; LWT per invariant |
| Writing to four tables assuming simultaneous visibility | Projections can lag or partially fail | Source of truth, outbox, replay, and versioning |
| Using client clocks/timestamps as sole business ordering | LWW/timestamps can let stale events win | Aggregate versions, dedup, order validation |
| Setting `month_bucket` without watching whale customers | A single "whale" customer still creates huge/hot partitions | Worst-case analysis, smaller buckets, or sharding |
| Omitting tenant from keys | Risk of mixing data and data leaks | Scope queries by authenticated tenant |
| Using row-level reads assuming multi-table snapshots | Projections do not commit at the same instant | Freshness contracts, CL choices, read source when needed |
| Treating paging state as permanent offsets | Cursors depend on query/time predicates | Protect and expire cursors |
| Opening a new Cassandra session per HTTP request | Pool/connect/topology overhead | Long-lived, preconfigured session lifecycle |

### When Does Query-First Not Mean One Table per Endpoint?

If two endpoints share the **same partition/clustering path** and only differ in returned fields, one table can serve both. Do not create a new table for every controller method. The goal is ensuring every **important query shape** has a predictable access path while keeping update, storage, and migration costs bounded.

Split tables when the difference truly lies in partition key, clustering order, retention, consistency/freshness, or load. Maintain just enough tables to avoid JOINs and scans without duplicating every field into dozens of unmanageable copies.

## 14. Testing Query-First Models Against Real Data and Failures

A CQL schema that looks right on paper does not prove performance or consistency. Test against representative data distributions—including heavy tails—and under slow nodes/replicas.

| Scenario | Test condition | Oracle / expectation |
| --- | --- | --- |
| Lookup by order ID | Valid tenant + order UUID | Reads one partition, zero cross-tenant leakage |
| Customer/month list | Customer with 40 orders in a month | Returns exact 20 newest in clustering order |
| Timestamp collision | Multiple orders with identical `created_at` | `order_id` differentiates rows; none lost |
| Month boundary | Orders at month end and start | Application reads and merges required buckets |
| Whale customer | Customer with hundreds of thousands of orders | Detects large/hot partitions; validates buckets/shards |
| Skewed status | 90% of orders `PAID` | Status/day/shard design avoids piling into one partition |
| Wrong-key query | `WHERE` only on `status` against by-id table | Fails or flagged as scan/filter; no `ALLOW FILTERING` abuse |
| Multi-shard daily read | 8 or 16 shards | Correct top-N merge, deadline, shard-timeout handling |
| Late-arriving data | Yesterday's event arrives today | Bucketing and ordering follow event-time convention |
| Duplicate event | Same event ID redelivered | No duplicate side effects or lost history |
| Out-of-order updates | Version 9 arrives before version 8 | Projection does not regress contrary to contract |
| Partial write across two tables | Worker stops after writing first table | Reconciliation/replay repairs missing table |
| Replica lag | Read/write with `LOCAL_ONE` or `LOCAL_QUORUM` | Classify stale/timeout per chosen contract |
| Tombstones/TTL | Many rows deleted/expired in same bucket | Measure read latency and compaction cost |
| Mutating paged set | Inserts/deletes during user pagination | Paging never implicitly promises immutable snapshots |
| Cluster node changes | Permitted decommission/repair in test | Measure errors and recovery per topology/consistency |

### How to Measure

A report should capture: Cassandra/driver versions, node count, topology/DC, replication strategy/RF, schema DDL, list of query shapes, P50/P95/P99/max partition sizes, read/write ratio, consistency level, payload size, TTL, concurrency, P95/P99 latencies, timeouts, partitions touched, and post-recovery data state.

**Never run chaos/failover tests on shared production.** For multi-replica behavior testing, a standalone single container cannot substitute for a multi-node cluster. Timed-out mutations have **unknown application status**, so tests must record event IDs/versions and verify via a suitably consistent read path before drawing conclusions.

### Exercise: Designing "Order History and Events" with Cassandra

A Java system exposes:

- `GET /orders/{id}`: returns order by tenant and ID, including current status/version.
- `GET /customers/{id}/orders?month=YYYY-MM`: 20 newest orders, paginated.
- `GET /orders/{id}/events`: 50 newest events, retained for 90 days.
- `GET /ops/orders?status=PAID&day=...`: view orders by status/day for a large tenant.
- `OrderCreated`/`OrderPaid` events may replay, arrive late, or arrive out of order.
- A few whale customers generate 300,000 orders/month, while most generate only a few dozen.

**Practice tasks:**

1. Write an **API → partition key → clustering columns → payload → retention → read consistency** table for the four read paths.
2. Create DDL for `orders_by_id`, `orders_by_customer_month`, `order_events_by_order`, and (if needed) `orders_by_tenant_status_day_shard`.
3. Explain why a single normalized `orders` table by ID cannot serve the three list APIs without scans/JOINs.
4. Propose month/week/day buckets and `shard` values for whale customers; explain how the application merges and paginates results.
5. Write two valid CQL queries: lookup by full partition key, and reading 20 newest orders for a customer/month. Explain why `ORDER BY total_minor` is not freely supported.
6. Write a Java Driver 4.x repository with prepared statements/bound values, consistency levels, and paging. Never concatenate input into CQL strings.
7. Design updates for `OrderPaid` spanning multiple tables: authoritative source, version, eventId, retries, idempotency, and reconciliation.
8. Design tests for duplicate events, late updates, whale customers, hot partitions, timeouts, replica lag, and pagination under mutation.
9. Explain when to offload an ad-hoc search query to MongoDB/an analytics engine or a complex relationship query to Neo4j, along with the resulting sync costs.

**Reference guide:** tables are built around access paths. `orders_by_id` uses `(tenant_id, order_id)`; `orders_by_customer_month` uses `(tenant_id, customer_id, month_bucket)` clustered by `created_at, order_id`; `order_events_by_order` uses `(tenant_id, order_id)` clustered by `event_time, event_id`. Customers with 300,000 orders/month may require smaller buckets or sharding depending on load, requiring multi-partition merges on read. Never use `ALLOW FILTERING` to bypass design; never assume logged batches/LWTs atomically guard all tables. Pick an authoritative source, replay via event ID/version, reconcile read models, and measure on a representative topology.

**Key takeaway:** With Cassandra, **tables are designed to answer a known set of queries**. Partition keys locate data, clustering columns order rows within partitions, and denormalization shifts cost from reads to writes/synchronization. Never expect relational-style arbitrary JOIN, GROUP BY, or ORDER BY; evaluate cardinality, hot/large partitions, consistency, retries, and recovery paths before locking in schemas for a Java application.
