# Key-Based Queries and the Role of Secondary Indexes

When getting started with **Spring Data Cassandra**, developers are often used to writing repository methods such as `findByStatus("PAID")`, `findByCustomerId(...)`, or `findByCreatedAtAfter(...)`. In a relational database, such a query typically suggests using a B-tree index or relying on the query planner's optimization. With **Apache Cassandra**, however, the first question to ask is: **which partitions is the data divided into, and do the query conditions lead directly to the right partition?**

Cassandra is designed to distribute data across multiple nodes. The **partition key** determines the logical location of the data and the replicas that need to participate. **Clustering columns** determine how rows are ordered and located within a partition. **Secondary indexes** or extended search mechanisms can support certain other filtering patterns, but they do not turn every query into a fast lookup like in a relational database.

This lesson belongs to the **Indexes and Extensions** chapter. We will learn how to:

- Design and recognize **key-based access** queries.
- Understand the roles of **traditional secondary indexes (2i)** and **Storage-Attached Indexes (SAI)** by Cassandra version and distribution.
- Compare **secondary indexes** with **query-driven read model tables**.
- Distinguish indexes from `ALLOW FILTERING`, `ORDER BY`, uniqueness, and pagination.
- Use Spring Data Cassandra repositories, `CassandraTemplate`, and CQL without bypassing cluster constraints.
- Measure selectivity, node load, write cost, and handle migrations/index builds before deploying to production.

> **Key takeaway:** In Cassandra, **querying by the full partition key and appropriate clustering keys** is usually the access path with the most predictable cost. **Secondary indexes are conditional supporting tools**, not a default replacement for read-pattern-driven table design.

## 1. How Does Cassandra Locate Data?

Imagine an order management service with millions of orders and multiple tenants. Data does not sit in a central table on a single server; Cassandra splits data into **partitions** and distributes them across the cluster based on the partition key's token.

A query such as:

```sql
SELECT tenant_id, order_id, status
FROM commerce_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

provides the full partition key of the sample table that will be introduced later. The driver and coordinator can use the key information/metadata to route the request, contact the responsible replica set, and perform the read according to the consistency level.

Conversely:

```sql
SELECT tenant_id, order_id, status
FROM commerce_ks.orders_by_id
WHERE status = 'PAID';
```

does not provide a partition key. Without an appropriate index/query mechanism, Cassandra has no way to locate a small set of partitions solely from the regular column `status`.

### Read Path Diagram

```mermaid
flowchart TD
    Q["Order read request"]
    D{"Has full partition key?"}
    K["Token-aware routing / locate replicas"]
    R["Read partition and clustering range"]
    I{"Has suitable index?"}
    X["Index lookup by index mechanism"]
    B["No suitable access path"]
    T["Selected rows"]
    Q --> D
    D -->|Yes| K --> R --> T
    D -->|No| I
    I -->|Yes| X --> T
    I -->|No| B
```

This is a **logical** diagram, not an exact description of every step of each implementation. Different indexes may use different local lookup, request distribution, filtering, or paging mechanisms. What matters is knowing the **actual access path** rather than inferring it from a Java method name.

## 2. Three Important Column Kinds: Partition, Clustering, and Regular

A Cassandra table is designed around its **`PRIMARY KEY`**. With a composite partition key, the columns inside the **inner parentheses** form the partition key; the columns following those parentheses are clustering columns.

For example:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_events_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    bucket_month text,
    event_time timestamp,
    event_id uuid,
    order_id uuid,
    event_type text,
    summary text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

| Group | Columns | Role in the table |
| --- | --- | --- |
| **Partition key** | `tenant_id`, `customer_id`, `bucket_month` | Identifies the partition containing events for a customer in a given month |
| **Clustering columns** | `event_time`, `event_id` | Identifies and orders rows within the partition |
| **Regular columns** | `order_id`, `event_type`, `summary` | Business values, not inherently a key-based access path |

A partition can contain many rows, ordered by the declared clustering order. That makes the query "25 most recent events for customer X in month Y" a natural fit for this table.

```sql
SELECT event_time, event_id, order_id, event_type, summary
FROM commerce_ks.order_events_by_customer_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND customer_id = 33333333-3333-3333-3333-333333333333
  AND bucket_month = '2026-11'
LIMIT 25;
```

This is a **key-based query**: no secondary index is needed to locate the partition or achieve the ordering that is already built in.

### A Composite Partition Key Must Be Understood as a Unit

In the example, all three fields:

```text
(tenant_id, customer_id, bucket_month)
```

form **a single composite partition key**. Having only `tenant_id` is not enough to point to a specific partition; having only `tenant_id + customer_id` is also not enough when `bucket_month` is the remaining component.

Do not gloss over the `((...))` parentheses in CQL. The difference between:

```sql
PRIMARY KEY ((tenant_id, customer_id, bucket_month), event_time)
```

and:

```sql
PRIMARY KEY (tenant_id, customer_id, bucket_month, event_time)
```

is **enormous**. In the second statement, `tenant_id` is a single partition key, while the following columns are clustering keys. The two schemas lead to completely different placement, cardinality, and query patterns.

## 3. Querying by Partition Key: The Preferred Path

Cassandra works best when the application can supply the **full partition key** or a valid token/key path designed up front.

### Querying a Single Order by Identifier

Table:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    created_at timestamp,
    total_amount decimal,
    PRIMARY KEY ((tenant_id, order_id))
);
```

A row is identified by `(tenant_id, order_id)`:

```sql
SELECT customer_id, status, created_at, total_amount
FROM commerce_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

**No index on `order_id` is needed** just to serve this read path, because it is already part of the composite partition key and the query provides the full key.

If an API only knows `order_id` without knowing `tenant_id`, you have a **query contract and identity** problem. You may need to pass the tenant from the authentication context or design another lookup table. You should not simply create an index on `order_id` and assume every query will be efficient and properly authorized.

### Querying Multiple Rows in the Same Partition

The `order_events_by_customer_month` table stores many events in a customer/month partition. Queries use:

```sql
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_month = ?
```

and can add conditions on **clustering columns** when they comply with CQL rules.

For example, restricting by time within the partition:

```sql
SELECT event_time, event_id, event_type, summary
FROM commerce_ks.order_events_by_customer_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND customer_id = 33333333-3333-3333-3333-333333333333
  AND bucket_month = '2026-11'
  AND event_time >= '2026-11-01T00:00:00Z'
LIMIT 25;
```

Because `event_time` is the first clustering column, this is a range condition that aligns with the partition read path. Extending conditions to `event_id` must follow clustering prefix/ordering rules and be tested with the exact CQL query.

### Clustering Order Is Ordering Within a Partition

```sql
WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
)
```

returns the newest results first **within a single partition**. It does not create cluster-wide sorting across all tenants or all months.

Some `ORDER BY` queries in Cassandra can reverse the clustering order according to supported rules, but Cassandra does not support arbitrary sorting on regular columns as in SQL RDBMSs. If the UI needs sorting by `total_amount`, you may need a different table with a suitable clustering key.

## 4. Queries That Look Simple but Are Not Key-Based

Suppose the `orders_by_id` table has `status`, `customer_id`, and `created_at` as regular columns:

```sql
-- No partition-key access path on the current table:
SELECT *
FROM commerce_ks.orders_by_id
WHERE status = 'PAID';
```

```sql
-- Only part of the composite partition key:
SELECT *
FROM commerce_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111;
```

```sql
-- Cannot simply request sorting by a regular column:
SELECT *
FROM commerce_ks.orders_by_id
ORDER BY created_at DESC;
```

These queries cannot be considered sound merely because a Java repository has a corresponding method. If the database rejects the condition or requires extra filtering/indexing, you must revisit the read pattern design.

### Does ALLOW FILTERING Replace an Index?

In Cassandra, `ALLOW FILTERING` is syntax that permits certain queries where Cassandra must perform additional filtering and would otherwise reject due to unpredictable cost. It **does not create an index** and does not turn a full-table scan into a key-based read.

Example to **recognize the risk**, not recommended for production:

```sql
SELECT tenant_id, order_id, status
FROM commerce_ks.orders_by_id
WHERE status = 'PAID'
ALLOW FILTERING;
```

When the dataset is large or widely distributed, Cassandra may have to read a vast number of rows/partitions and discard those that do not match the condition. The cost can grow sharply with data size and node count, especially when the ratio of matching records is small.

**Do not use `ALLOW FILTERING` as a default solution** for a production query that lacks a read model. It can only be acceptable in limited cases with a proven safe scope, small datasets, or controlled administrative tasks.

## 5. What Is a Secondary Index?

A **secondary index** creates an access structure outside the primary key path to support lookups on a column that is not part of the partition key, depending on the index type and actual Cassandra capabilities.

For example, an `orders_by_id` table is optimized for "reading an order by ID". If you occasionally need to search by `status`, you might consider an index on that column, provided you understand the data size, selectivity, version, and index distribution behavior.

### An Index Does Not Change the Primary Key

Even with an index on `status`:

- Data **is still partitioned by `(tenant_id, order_id)`**.
- The index helps locate matching rows by another condition; it **does not move** the underlying data into a table sorted by status.
- It does not automatically create a **unique constraint** ensuring only one row has `status = 'PAID'`.
- It does not automatically allow cluster-wide `ORDER BY created_at DESC`.
- It does not make `JOIN` queries, arbitrary group-by operations, or relational transactions available.
- It does not place rows of the same status together in a single partition for sequential reads like a status-oriented read model.

### Why Can Indexes Incur Distributed Cost?

Many secondary index mechanisms in Cassandra store the index **on the same node/replica** as the data. If a query does not specify the partition key, the coordinator may need to contact multiple nodes or multiple relevant shards/replicas to find results.

```mermaid
flowchart TB
    Q["SELECT ... WHERE status = PAID"]
    R{"Access path?"}
    K["Has partition key: locate partition replicas"]
    I["Index lookup: search within supported index scope"]
    N1["Node A / local index"]
    N2["Node B / local index"]
    N3["Node C / local index"]
    M["Merge matching rows"]
    Q --> R
    R -->|Key-based| K --> M
    R -->|Index-based| I
    I --> N1 --> M
    I --> N2 --> M
    I --> N3 --> M
```

This diagram only illustrates the potential **fan-out** of an index path without a partition key; it does not claim that every index type always scans all nodes or sends exactly one request per node. With SAI and different Cassandra versions, query planner and index internals may differ. Nevertheless, **having an index does not mean having a constant-cost lookup across the entire cluster**.

## 6. Traditional Secondary Index (2i)

In Cassandra versions that support default secondary indexes, the index creation syntax is typically:

```sql
CREATE INDEX IF NOT EXISTS orders_by_id_status_idx
ON commerce_ks.orders_by_id (status);
```

This statement illustrates a **traditional/default index** on a single regular column. The default syntax and implementation depend on the Cassandra version and distribution; do not assume this command is equivalent to SAI or behaves identically across every cluster.

Once the system has created an appropriate index, a supported query form may look like:

```sql
SELECT tenant_id, order_id, customer_id, status
FROM commerce_ks.orders_by_id
WHERE status = 'PAID';
```

This is an **illustration of an index-based query capability**, not a guarantee that it will be efficient on a large production table. You must verify on the exact version, schema, index state, and representative dataset.

### Selectivity Matters More Than Column Name

Suppose `status` only has three values: `NEW`, `PAID`, `CANCELLED`. On a table with 10 million orders, `status = 'PAID'` alone could match a very large portion of the dataset.

In that case:

- The query lacks a partition key.
- The index condition can return far too many candidate rows.
- The coordinator/driver must process many results.
- Using `LIMIT 20` alone does not necessarily eliminate search cost or produce the "20 newest" order.
- Reading a huge number of orders by status can degrade the latency of user-facing key-based queries.

**An index on a low-cardinality column does not automatically make a good query.** Selectivity must be evaluated together with data scale, distribution across nodes, the ability to restrict by partition key, and business intent.

### When Can 2i Be Considered?

Some situations where it may be reasonable to evaluate:

- Relatively small tables/partitions, infrequently called secondary queries, backed by load testing.
- A column whose value distribution fits the index mechanism of the specific version.
- An indexed query combined with other conditions that keep the read scope bounded, if Cassandra allows it and there is a test plan.
- Small administrative tools or internal support queries without strict SLAs like primary APIs.

Traditional 2i should not be treated as the default choice for **system-wide feeds, large cross-tenant searches, or high-volume reporting**.

## 7. Storage-Attached Index (SAI) and Support Scope

**Storage-Attached Index (SAI)** is a newer indexing mechanism in the Cassandra ecosystem designed to improve column-based lookups over many limitations of traditional secondary indexes. SAI's capabilities and implementation vary depending on the **Apache Cassandra version, distribution, and managed service**.

In environments that support the corresponding SAI syntax, an example of creating an index might be:

```sql
-- Use only if your version/distribution supports StorageAttachedIndex:
CREATE CUSTOM INDEX IF NOT EXISTS orders_by_id_status_sai
ON commerce_ks.orders_by_id (status)
USING 'StorageAttachedIndex';
```

**This example is version-conditional.** Before running it, check the documentation and actual capabilities of your cluster. Do not assume older clusters or every Cassandra-compatible service support the same syntax/implementation.

In addition, **do not create both a default index and an SAI index on the same column just to experiment**. The two `CREATE INDEX` blocks in this lesson are **two separate illustrative options** and should be tested on a clean test schema matching your version's capabilities.

### How Does SAI Differ from 2i in Design Decisions?

| Criterion | Traditional Secondary Index | SAI |
| --- | --- | --- |
| Implementation approach | Local index using the version's legacy mechanism | Storage-attached indexing mechanism using structures optimized for supported queries |
| Predicate support | Depends on type/index and version | May support more predicate types depending on version |
| Combining conditions | Significant limitations | May offer better combination of index predicates in supported versions |
| Write/storage cost | Overhead to maintain index | Still has index build/write/storage overhead |
| Efficiency without partition key | Depends on selectivity and fan-out | **Still requires measuring selectivity/fan-out**, not free |
| Cluster-wide result ordering | Not provided automatically | Not provided automatically |
| Unique constraint | No | No |
| Replaces all read models | No | No |

Do not assume SAI supports every combination of `AND`, ranges, collections, tokenization, or indexing on UDTs. Those capabilities must be verified against the **running Cassandra/distro and index version**. A feature named SAI in one managed product does not necessarily carry the exact same capability set as in another.

### SAI Is Not an All-Purpose Search Engine

If the product needs:

- Rich full-text search, tokenization, fuzzy search.
- Relevance ranking or scoring.
- Dynamic sorting across multiple fields on large datasets.
- Cross-tenant and cross-time analytics/aggregations.
- Ad-hoc multi-dimensional queries with strict SLAs.

then you must evaluate an appropriate read model, search engine, or analytical system. SAI is an access tool within the Cassandra ecosystem, **not a drop-in replacement** for a search engine or analytical database.

## 8. SASI and Other Index Extensions

In some older Cassandra systems or specific distributions, you may encounter the name **SASI** (SSTable-Attached Secondary Index). This is a technology/extension with its own history and limitations; support or recommendation for its use depends on version and product policy.

Do not copy `CREATE CUSTOM INDEX` from old documentation into a new production system. Before choosing it:

1. Verify whether it is supported/accepted by the running Cassandra version.
2. Check stability status, recommendation policies, operational limits, and upgrade support.
3. Compare it against SAI, legacy 2i, and query-driven read models.
4. Test with realistic data, representative write workloads, and compaction.

The goal of this lesson is **deciding the access path**, not picking whichever index technology name is mentioned most often.

## 9. Query-Driven Read Models: Often the Better Choice for Primary Read Paths

Instead of asking `orders_by_id` to find all orders by status per day, we can create a dedicated table for this list:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_status_day (
    tenant_id uuid,
    status text,
    bucket_day date,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, status, bucket_day),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

Read pattern: "25 newest orders for tenant T with status PAID on day D".

```sql
SELECT created_at, order_id, customer_id, total_amount
FROM commerce_ks.orders_by_status_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND status = 'PAID'
  AND bucket_day = '2026-11-25'
LIMIT 25;
```

Now `status` is no longer a regular column needing an index: it is **a partition key component** of a dedicated table. Cassandra knows which partition to read; the clustering columns help retrieve the newest orders within that partition.

### Why Is a Daily Bucket Needed?

If a tenant has millions of `PAID` orders, partitioning solely by `(tenant_id, status)` can become huge and hot. Adding `bucket_day` splits data by time. However, choosing day/week/month must be based on actual traffic and row counts:

- Bucket too large -> partitions can become very large/hot.
- Bucket too small -> historical queries must read many partitions.
- Tenants of varying sizes -> may require a thoughtful sharding/bucketing policy.
- Queries spanning multiple days -> the service must coordinate multiple partitions/cursors.

There is no fixed "good partition size" for every workload. You need to measure actual bytes, row counts, write rates, and latency.

### Changing Status Means Moving Position in the Read Model

Suppose an order is `NEW` in `orders_by_status_day` and later transitions to `PAID`. Because `status` is part of the **partition key**, updating the status in the read model is not just `UPDATE status = 'PAID'` on the same row.

The workflow typically needs to:

1. Write the new row into the `status = PAID` partition.
2. Handle the old row in the `status = NEW` partition: delete or apply retention per policy.
3. Ensure `orders_by_id` and `orders_by_status_day` stay synchronized according to contract.
4. Handle retries, duplicate events, and partial failures.
5. Reconcile data before declaring the read model converged.

Cassandra does not automatically update denormalized tables just because they represent the same order. Synchronization lag may be acceptable depending on the SLA, but it must be explicitly designed.

## 10. Comparing Key Paths, Secondary Indexes, and Read Models

| Query Need | Key-Based Path | Secondary Index | Dedicated Read Model |
| --- | --- | --- | --- |
| Find an order by tenant + order ID | **Ideal fit** | Not needed | `orders_by_id` table already fits |
| Get 25 newest events for customer/month | **Ideal fit** | Not needed | Customer-month table |
| PAID orders by day, frequently used | By-ID table does not satisfy | Consider, but risks large results/fan-out | **Usually better fit**: by_status_day |
| Rare support query, small dataset | Depends on schema | Can evaluate | May not be necessary yet |
| Lookup by highly selective specific code | If key does not yet support | Can test version-appropriate index | Lookup table if read path is critical |
| Full-text/relevance ranking | Not built in | Depends on extension; often insufficient | Appropriate search engine/read service |
| Cluster-wide aggregate reports | Not optimal if reading many partitions | Does not replace analytics | Dedicated aggregate/pipeline |
| Arbitrary sort by amount/date | Only if clustering schema matches | Index does not globally sort | Read model/analytics aligned with sort |
| Unique email/transaction reference | Keys can be designed to support | Index **is not a unique constraint** | Controlled lookup/CAS/uniqueness workflow |

This table is an **architectural decision guide**, not an absolute ranking. An appropriate SAI index benchmarked on a newer version may effectively serve needs that previously required another table. Still, the decision must be based on **query shape, selectivity, SLA, and operational cost**, not merely the ability to create an index.

## 11. Selectivity, Cardinality, and Unbalanced Results

**Cardinality** here can be understood as the number of distinct values in a column. **Selectivity** is the proportion of data matching a specific condition relative to the scope under consideration.

Examples:

| Predicate | Illustrative Characteristics | Considerations |
| --- | --- | --- |
| `status = 'PAID'` | Few distinct values, may match very many rows | Easily produces large result sets |
| `payment_reference = 'ref-...'` | May be rare, matches few rows | May suit an index or a lookup table |
| `country = 'VN'` | Few values, many rows | Should not be considered a narrow filter on a global table |
| `tenant_id = ?` | Value may identify a tenant, but incomplete for composite key | Must check full key/schema |
| `created_at > ?` | Time range, potentially very many rows | Needs bucketing and clustering for frequent queries |

You cannot evaluate an index solely by "how many distinct values the column has":

- A rare value may fit, but what sorting/aggregation does the query need after the lookup?
- A common value can cause an index lookup to return a huge number of rows.
- A large tenant can create a hotspot while small tenants show no issues.
- Data skew makes results diverge far from uniform-distribution assumptions.
- Updates/deletes/TTLs can produce different index and tombstone costs.

A guiding formula:

\[
\operatorname{selectivity}(v)
= \frac{\text{number of rows matching condition }v}
       {\text{number of rows in the scope under consideration}}
\]

For example, 40% of orders being in status `PAID` means the status predicate alone is not narrow. Do not infer from `LIMIT 25` that Cassandra only needs to inspect 25 rows; the query planner/index implementation determines the cost of finding 25 rows, and the results may not even be sorted as the UI expects.

## 12. An Index Does Not Mean Arbitrary ORDER BY and Paging

A common misconception:

> "We indexed `status` and `created_at`, so `WHERE status = 'PAID' ORDER BY created_at DESC LIMIT 20` will work just like SQL."

In Cassandra, an index on a column does not turn another regular column into a clustering key allowed in `ORDER BY`. CQL sorting restrictions still apply; SAI does not automatically provide cluster-wide sorting either.

If you need the "20 newest PAID orders", prefer a table designed to **partition by status/day and cluster by time**, or another query system that supports the desired sorting.

### LIMIT Only Caps the Number of Rows Returned by the Query

```sql
SELECT ...
FROM commerce_ks.orders_by_status_day
WHERE tenant_id = ?
  AND status = ?
  AND bucket_day = ?
LIMIT 20;
```

`LIMIT 20` fetches at most 20 rows according to the query and appropriate clustering order, not a cursor for reading page 2. In the **Cassandra Java Driver**, **page size** and **paging state** control fetching chunks of results. Spring Data Cassandra provides `Slice`/paging APIs depending on the version. There is no cheap general offset pagination like `OFFSET 10000` in an RDBMS.

### Index Results Do Not Guarantee Stable Cluster-Wide Ordering

If an index-based query matches multiple partitions, **do not rely on the order of returned rows** when there is no CQL ordering contract. Use cursors/paging state appropriate to the query and clarify what the UX requires. If the service has to sort a large set in memory, it may have to hold a large amount of data; in that case, revisit the read model/query design.

## 13. Spring Data Cassandra: Entity and Primary Key Mapping

The `orders_by_id` table has a composite partition key. The entity can be represented using `@PrimaryKeyClass`.

```java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public final class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private final UUID tenantId;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private final UUID orderId;

    @PersistenceCreator
    public OrderKey(UUID tenantId, UUID orderId) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.orderId = Objects.requireNonNull(orderId);
    }

    public UUID getTenantId() { return tenantId; }
    public UUID getOrderId() { return orderId; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof OrderKey other)) return false;
        return tenantId.equals(other.tenantId)
            && orderId.equals(other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
```

Entity:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public final class OrderById {

    @PrimaryKey
    private final OrderKey key;

    @Column("customer_id")
    private final UUID customerId;

    @Column("status")
    private final String status;

    @Column("created_at")
    private final Instant createdAt;

    @Column("total_amount")
    private final BigDecimal totalAmount;

    @PersistenceCreator
    public OrderById(
        OrderKey key,
        UUID customerId,
        String status,
        Instant createdAt,
        BigDecimal totalAmount
    ) {
        this.key = Objects.requireNonNull(key);
        this.customerId = customerId;
        this.status = status;
        this.createdAt = createdAt;
        this.totalAmount = totalAmount;
    }

    public OrderKey getKey() { return key; }
    public UUID getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
```

This example uses Java 17+ for `instanceof` pattern matching and text blocks. Constructor binding requires parameter name metadata (e.g., `-parameters`) or a compatible mechanism; in production, verify CQL <-> Java mapping and nullability against the actual schema.

**Key point:** `@PrimaryKeyClass` and `@PrimaryKeyColumn` inform Spring Data about the primary key; they do not create a secondary index on `status`. Any secondary indexes, if present, belong to the **Cassandra schema** and are managed by the corresponding DDL/migrations.

## 14. Repository Derived Queries: Method Names Do Not Create Indexes

An ID-based repository:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, OrderKey> {

    Optional<OrderById>
        findByKey_TenantIdAndKey_OrderId(
            UUID tenantId,
            UUID orderId
        );
}
```

This method describes a query using two properties belonging to `key`. It fits `orders_by_id` because both fields compose the partition key.

Meanwhile, a method like:

```java
// Just a Java declaration; does not prove efficient CQL:
List<OrderById> findByStatus(String status);
```

**does not create an index** and does not redirect the query to `orders_by_status_day`. At runtime, Spring Data must generate CQL from the mapping; if the schema does not support querying by status, the application may receive a Cassandra error or perform inefficient reads when an index/filtering is allowed.

### Java Property Names Are Not CQL Column Names

- Java properties: `key.tenantId`, `key.orderId`, `status`.
- CQL columns: `tenant_id`, `order_id`, `status`.
- Derived methods use **Java property** names, while `@PrimaryKeyColumn(name=...)`/`@Column` map them to the actual column names.

A method accepted by the parser **does not prove** that the resulting query has a valid distributed access path. You must inspect the generated CQL and run integration tests.

### Should You Use @Indexed on Entities?

Some versions of Spring Data Cassandra provide index-related annotations or metadata. However, **declaring a mapping annotation is not enough to guarantee an index exists on the cluster**, especially when `SchemaAction.NONE` and standalone migrations are used in production.

If a project uses an index annotation:

1. Check whether the annotation is actually supported in the current version.
2. Verify **what kind of index** it creates—do not assume it is SAI.
3. Check the schema action configuration and DDL permissions.
4. Prefer reviewed migrations to create indexes in production environments.
5. Verify the actual index via system schema/operational tools rather than just looking at Java code.

## 15. @Query and CassandraTemplate Do Not Bypass CQL Limits

An explicit `@Query` by primary key:

```java
import org.springframework.data.cassandra.repository.Query;

@Query("""
    SELECT tenant_id, order_id, customer_id, status,
           created_at, total_amount
    FROM orders_by_id
    WHERE tenant_id = ?0 AND order_id = ?1
    """)
Optional<OrderById> findOneByCompositeKey(
    UUID tenantId,
    UUID orderId
);
```

This is an **illustrative method declaration inside a repository interface**, not a standalone runnable class. The CQL selects both components of the partition key, so no secondary index is needed.

With `CassandraTemplate`:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId)
        .and("order_id").is(orderId)
);

OrderById order =
    cassandraTemplate.selectOne(query, OrderById.class);
```

This template path still uses the Cassandra mapping and schema. It does not change key-based access rules.

### Does a @Query by Status Need an Index?

```java
@Query("""
    SELECT tenant_id, order_id, customer_id, status,
           created_at, total_amount
    FROM orders_by_id
    WHERE status = ?0
    """)
List<OrderById> findByStatusIndexed(String status);
```

This query can only be used if the **actual Cassandra schema/index supports the condition** and the workload is reasonable. `@Query` does not instruct Cassandra to create an index, nor does it make this a good query just because the method name contains "Indexed".

With the `orders_by_status_day` read model, instead of searching `status` in the by-ID table, we use a key-aligned CQL query:

```sql
SELECT created_at, order_id, customer_id, total_amount
FROM commerce_ks.orders_by_status_day
WHERE tenant_id = ?
  AND status = ?
  AND bucket_day = ?
LIMIT 25;
```

The read model's own entity and repository map that query. A single Spring Data entity does not automatically span all read model tables simply by adding different methods when the schemas do not match.

## 16. Indexes and Request Consistency: A Separate Concern

If a keyspace has RF = 3 in the local datacenter and a request uses `LOCAL_QUORUM`, the coordinator needs enough local responses according to the request/partition consistency policy.

An index does not automatically change:

- The **replication factor** of the table/keyspace.
- The number of replicas required to acknowledge under the **consistency level**.
- Data reconciliation rules when concurrent writes collide by timestamp.
- Node availability or cross-datacenter latency.
- Multi-partition transaction contracts.

If an index query fans out, multiple nodes may participate in processing, creating different latency and failure surfaces compared to a key-based point lookup. Do not infer from one successful index query that every subsequent index query will be cheap or return a cluster-wide consistent snapshot.

### An Index Is Not Optimistic Locking

Suppose there is an index on `payment_reference`; that **does not create a unique constraint** preventing two orders from sharing the same reference. If business rules require uniqueness, you must design a key-based lookup/claim workflow, potentially using **LWT/CAS** where Cassandra supports it, along with idempotency and reconciliation mechanisms.

An index helps **find** rows with a given reference; it is not a mechanism for **reserving exclusive usage rights** for that reference.

## 17. Indexes Have Write, Compaction, and Operational Costs

Every secondary index creates additional data or structures that must be maintained when the base table changes. Although 2i and SAI implementations differ, they share one truth: **indexes are not free**.

| Cost Component | What to Monitor |
| --- | --- |
| **Write amplification** | A mutation to an indexed column may trigger extra work to maintain the index |
| **Disk / storage** | Indexes consume disk space alongside data SSTables |
| **Index build** | When creating an index on an existing table, the system must build index state |
| **Compaction** | Storage/cleanup operations may involve index structures |
| **Tombstones / TTL** | Deletes and expirations can affect lookup and maintenance costs |
| **Fan-out / coordinator** | Queries without a partition key may contact multiple nodes |
| **Read amplification** | An index lookup may locate candidates and then fetch actual rows |
| **P95/P99 latency** | Tail latency when the cluster is under load or data is skewed |
| **Availability / node failure** | A lookup spanning multiple nodes can be affected by a slow node |
| **Backup / upgrade** | Snapshot, rebuild, and rolling upgrade procedures must account for indexes |

This is a list of cost categories, not a claim that every implementation produces the exact same overhead. In particular, SAI has a storage-specific design; in operations, you must rely on **metrics and guidelines for your current Cassandra/distro version**.

### Creating an Index on a Table with Existing Data

Do not treat a successful `CREATE INDEX` return as a signal that all index queries are ready and have stable performance. Depending on the version, the system may need time to build/index existing SSTables and converge schema agreement across nodes.

A sound rollout plan includes:

1. Check version compatibility and indexed data types.
2. Measure current disk usage/load, estimate impact, and pick an appropriate window.
3. Create the index via a reviewed migration and monitor build progress.
4. Confirm schema agreement and index status using supported tools.
5. Run canary queries on representative data, measuring row counts, latency, and resources.
6. Only then enable features/traffic that depend on the index.
7. Have a rollback/migration plan if queries fail to meet SLAs.

Dropping an index is a schema change that can break the application. Never drop an index just because it uses disk space without checking which queries depend on it.

## 18. Inspecting Schemas and Indexes with CQL

When troubleshooting, start from the **actual schema** rather than Java annotations.

Check table definitions:

```sql
SELECT keyspace_name, table_name
FROM system_schema.tables
WHERE keyspace_name = 'commerce_ks';
```

Check columns and key types:

```sql
SELECT column_name, kind, position, type, clustering_order
FROM system_schema.columns
WHERE keyspace_name = 'commerce_ks'
  AND table_name = 'orders_by_id';
```

Check index metadata in Cassandra versions that expose the corresponding schema table:

```sql
SELECT index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'commerce_ks'
  AND table_name = 'orders_by_id';
```

Display format, columns/options, and level of index detail in system tables can vary by version. Read the exact metadata of your running cluster.

In `cqlsh`, you can view human-readable DDL:

```text
DESCRIBE TABLE commerce_ks.orders_by_id;
```

`DESCRIBE` is a **cqlsh** command, not a regular CQL statement sent by a repository. If you want to verify that SAI has finished building and is serving queries on every node, you need additional tools/index status checks specific to your Cassandra version; having a row in `system_schema.indexes` is not complete operational verification.

## 19. How to Evaluate Whether an Index Makes Sense

A practical decision workflow:

### Step 1 — Describe the Query with Real Numbers

Example:

```text
Goal:
  Return the 20 newest PAID orders for a tenant on a given day.

Input:
  tenant_id, status = PAID, bucket_day.

Output:
  order_id, customer_id, created_at, total_amount.

Load:
  1000 requests/second at peak hour.

SLA:
  P95 below the threshold set by the product.
```

These numbers are only an **example of how to document requirements**, not an actual Cassandra benchmark.

### Step 2 — Compare Schema Against Query

`orders_by_id` is partitioned by `(tenant_id, order_id)`. A query by `status + day` has no corresponding partition key. Another path is needed.

### Step 3 — Compare Options

- **Secondary index/SAI:** may satisfy certain predicates, but fan-out and sorting must be measured; not naturally suited for top-20 per day.
- **Read model `orders_by_status_day`:** the key identifies the exact partition and clustering retrieves the newest rows; the trade-off is maintaining duplicate data and synchronizing state.
- **Search/analytics:** makes more sense for ad-hoc multi-field queries or when aggregations/relevance are required.
- **Cache/aggregates:** can help for highly repetitive queries, but requires handling invalidation/freshness.

### Step 4 — Verify

Measure on a representative dataset:

| Metric to Measure | Why It Matters |
| --- | --- |
| Partitions/nodes contacted | Distinguishes point reads from fan-out |
| Bytes read/returned | Avoids returning excessive unused data |
| P50/P95/P99 under load | Validates SLAs, especially tail latency |
| Throughput and in-flight requests | Reveals impact under increasing load |
| CPU, disk, compaction, tombstones | Evaluates operational cost of the index |
| Write latency with index on/off | Measures write-path overhead |
| Behavior when a node fails | Evaluates availability under CL |
| Index build time/cost | Checks whether deployment is safe |
| Query planning/version compatibility | Avoids relying on unstable features |

A benchmark without data skew, concurrent writes, and TTLs can lead to overly optimistic conclusions.

## 20. Difference Between an Index and a Value-Based Lookup Table

Another need: finding an order by payment code `payment_reference`.

If this is a critical lookup path and the code is relatively unique, you can design a **lookup table**:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_lookup_by_payment_ref (
    tenant_id uuid,
    payment_reference text,
    order_id uuid,
    PRIMARY KEY ((tenant_id, payment_reference))
);
```

Lookup:

```sql
SELECT order_id
FROM commerce_ks.order_lookup_by_payment_ref
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND payment_reference = 'pay-2026-0001';
```

Then use `order_id` to fetch the details from `orders_by_id`.

**Advantage:** The lookup query follows the partition key, making it more predictable for requests with both tenant and reference.

**Cost:** You must maintain consistency between the lookup table and the main table; you must handle reference creation/deletion/updates, orphaned data, and retries. A lookup table does not inherently guarantee business uniqueness if the application has races; if uniqueness matters, an appropriate workflow/CAS is required.

### Why Not Always Put payment_reference in the Main Table's Primary Key?

A table needs to serve its primary read pattern. If you change the primary key of `orders_by_id` to be keyed by payment reference, reading by `order_id` becomes inconvenient. Cassandra typically uses **multiple tables denormalized around key queries**, rather than forcing a single table to satisfy every filter and sort.

## 21. Pagination for Key-Based Queries vs. Index Queries

With `orders_by_status_day`:

```sql
SELECT created_at, order_id, customer_id
FROM commerce_ks.orders_by_status_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND status = 'PAID'
  AND bucket_day = '2026-11-25';
```

The driver can fetch multiple pages according to page size. Spring Data Cassandra exposes APIs such as `Slice`/`CassandraPageRequest` depending on the version.

With index queries, paging must still respect index/driver capabilities and query shape. **Paging state does not turn index results into a time-sorted cursor.** If an API requires a controllable "newest" ordering with continuous load-more support, a read model with a clustering key is usually a better fit.

### Things to Avoid

- Using `PageRequest.of(1000, 20)` and expecting Cassandra to offer cheap OFFSET.
- Using `LIMIT 20` and treating it as the first page of an unbounded result set that can continue past that limit.
- Reusing paging state after changing keys, filters, or the query.
- Using tenant A's paging state for tenant B without checking authorization.
- Assuming multiple pages represent an immutable snapshot under concurrent writes.
- Scanning the entire cluster via an index just to fetch the 20 "newest" rows without a valid ordering.

If a query spans multiple days, the service must manage multiple partitions/buckets; the cursor may need to store the current bucket along with the appropriate page state.

## 22. Changing Indexes or Keys While the Application Is Running

**Index creation** and **primary-key redesign** are two different kinds of migrations.

### Adding an Index

If the current schema/index supports it, a migration can add a new index to a live table. You must monitor index build progress, schema agreement, and read/write impact. Do not treat `SchemaAction.CREATE_IF_NOT_EXISTS` in Spring Boot as a tool that manages the entire index lifecycle.

### Changing Partition/Clustering Keys

If from the table:

```sql
PRIMARY KEY ((tenant_id, order_id))
```

you want to move to:

```sql
PRIMARY KEY ((tenant_id, status, bucket_day), created_at, order_id)
```

this means **designing a new table**—adding a secondary index will not create the desired partition layout. The typical process is:

1. Create the new read model table.
2. Update write paths to maintain both tables according to the desired consistency policy.
3. Backfill historical data in batches/buckets with checkpoints.
4. Reconcile counts and values by business key.
5. Gradually shift read queries to the new table.
6. Monitor incidents/rollback code, and only remove the old path when no consumers remain.

Cassandra does not automatically transform an old table into a new one and does not automatically copy data into another table when Spring Data mappings change.

## 23. Security: Indexes Do Not Replace Tenant Isolation

Suppose an application shares a keyspace across multiple tenants. A query:

```sql
SELECT tenant_id, order_id, status
FROM commerce_ks.orders_by_id
WHERE status = 'PAID';
```

can return rows belonging to **multiple tenants** if the index/schema allows it. Just because a query returns rows does not mean the caller is authorized to see all of them.

Always:

- Determine the tenant from the **authentication/authorization context**; never trust a tenant field sent freely by the client.
- Design partition keys and query paths so tenant scope can be restricted when business rules require it.
- Do not assume adding `WHERE tenant_id = ?` is safe if the CQL does not match a key/index and falls back to application-side filtering after reading other tenants' data.
- Review DB role permissions, service authorization, and data minimization.
- Avoid logging bind values or index search results containing personal data.
- Assess whether indexing a sensitive column expands data access scope or exposure vectors.

**An index is not an authorization system.** A tenant-scoped read model can make query boundaries clearer, but access permissions must still be verified independently.

## 24. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | Investigation Path |
| --- | --- | --- |
| `findByStatus` is rejected | `status` is a regular column without a valid index/query | Check keys, actual indexes, and generated CQL |
| Query with `ALLOW FILTERING` is very slow | Filtering over too much data/too many partitions | Design a properly keyed read model/query |
| Index created, yet P99 remains high | Low selectivity, fan-out, index build, high node load | Measure query/cluster metrics and selectivity |
| Query returns many rows not sorted by created_at | Index does not provide cluster-wide clustering order | Query by_status_day or sort via another model |
| `CREATE INDEX` succeeds, yet nodes are not ready | Index build/schema agreement has not converged | Check index/node status for your version |
| Spring Data annotation has index, yet DB lacks it | SchemaAction/migration did not create index | Inspect system schema, config, and DDL |
| CQL on SAI is rejected | Cluster does not support SAI/syntax/type/predicate | Check Cassandra/distro/version and schema |
| Query by `tenant_id` fails on composite key | Binding only part of `(tenant_id, order_id)` | Provide full key or use a lookup/read model table |
| Status change leaves order in both NEW and PAID | Old row in status read model not deleted/reconciled | Design event/dual-write and reconciliation |
| Index disk usage is too large | Cardinality/index type/data volume/write amplification | Measure storage/index metrics and plan cleanup |
| Deleted data still impacts queries | Tombstones/TTL/compaction/repair | Check retention policy and node health |
| Writes slow down after adding index | Overhead of maintaining the index | Benchmark write P95/P99 before/after |
| Payment reference lookup returns multiple rows | Mistaking an index for a unique constraint | Use key-based lookup/claim workflow, CAS if needed |
| Data exists in DC A, yet query in DC B misses it | Replication/CL/timing or replica state | Check RF, CL, topology, and lag |
| Query returns another tenant's data | Missing scope/authorization | Check authorization and partition design |

**Debugging order:** actual CQL -> system_schema -> partition/clustering key -> index capability -> consistency/replicas -> load/metrics -> Spring Data mapping. Do not change too many layers at once, or it becomes hard to pinpoint the root cause.

## 25. Controlled Practice: Comparing Three Approaches

Work only in an **isolated test keyspace**. Never create or drop indexes in production just for practice.

### Step A — Query by Key

1. Create `orders_by_id` with a composite partition key as in the example.
2. Insert a few orders for tenant A and tenant B.
3. Read an order using both `tenant_id` and `order_id`.
4. Record the latency, CQL statement, and number of rows returned.

**Expected:** The query identifies the partition and has a clear read path without needing an index.

### Step B — Try a Non-Key Condition

1. On the table without a `status` index, try querying `WHERE status = 'PAID'`.
2. Note how Cassandra handles or reports the query.
3. Do not add `ALLOW FILTERING` into production code as a fix.
4. Compare whether the query satisfies real read patterns.

**Expected:** See the difference between a key-based query and filtering on a regular column; exact error/message behavior depends on the version.

### Step C — Try a Secondary Index in an Appropriate Environment

1. Determine which index types your version supports.
2. In the **test** keyspace, create **one suitable index type** for `status`.
3. Wait for the index build/readiness status using version-appropriate tools.
4. Run the indexed query on a small dataset first.
5. Increase data volume in a controlled way and measure read/write latency.
6. Observe that the index does not automatically solve `created_at` ordering.

**Expected:** Understand the **actual capabilities and costs** of an index in your environment, rather than merely seeing the query stop throwing an error.

### Step D — Create a Read Model by Status/Day

1. Create `orders_by_status_day`.
2. Write the same order record into the read model in the right status/day partition.
3. Test a top-25 query by status/day and observe clustering order.
4. Transition an order from NEW to PAID and simulate a failure between updating the two partitions.
5. Write a reconciliation step to detect stale/new rows.

**Expected:** The read model makes the target query much clearer, but introduces responsibility for data synchronization.

## 26. Self-Check Exercises

### Question 1 — Is an Index Needed?

Table `orders_by_id` has `PRIMARY KEY ((tenant_id, order_id))`. The service has both tenant ID and order ID when looking up an order.

**Question:** Do we need to create an index on `order_id` to make this query faster?

<details>
<summary>Suggested Answer</summary>

No, not for this read pattern that provides the **full composite partition key**: the query already has a path to locate the partition. Adding an index incurs storage/write cost and does not make a key-based point lookup faster. If another use case only knows the order ID, you must separately evaluate the tenant contract and lookup table/query design.

</details>

### Question 2 — Should a Low-Cardinality Status Be Indexed?

A table holds tens of millions of orders, and `status` only takes NEW, PAID, and CANCELLED. An API displays the 20 newest PAID orders per second.

**Question:** Is simply adding a secondary index on status enough?

<details>
<summary>Suggested Answer</summary>

No. The predicate can match many rows, and an index does not automatically provide cluster-wide ordering by `created_at`. You need a table designed around `tenant/status/bucket_day` with time-based clustering or an appropriate query solution, while measuring read model maintenance costs and freshness requirements.

</details>

### Question 3 — Part of a Composite Partition Key

`orders_by_id` has `PRIMARY KEY ((tenant_id, order_id))`, but a query only passes `tenant_id`.

**Question:** Can Cassandra treat tenant_id as the entire partition key?

<details>
<summary>Suggested Answer</summary>

No. In this table, both `tenant_id` and `order_id` together form the composite partition key. Having only the tenant ID does not locate a specific partition; if you need "all orders of a tenant", you should have an appropriate read model or a purposefully designed query path, rather than inferring from column names.

</details>

### Question 4 — What Does SAI Solve?

A project enabled SAI on `status`. The team proposes `ORDER BY total_amount DESC` across all orders without tenant, claiming "SAI is like a SQL index".

**Question:** Is this proposal guaranteed to work?

<details>
<summary>Suggested Answer</summary>

No. SAI supports index predicates according to version capabilities; it does not automatically provide arbitrary `ORDER BY` or global sorting across all partitions. You must check CQL rules and choose a read model/search/analytics solution suited to the sorting requirement.

</details>

### Question 5 — Does an Index Guarantee Uniqueness?

An application creates a secondary index on `payment_reference` and assumes two orders cannot share the same reference.

**Question:** Is this correct?

<details>
<summary>Suggested Answer</summary>

No. A secondary index is not a unique constraint. If a unique reference is required, you must design a suitable key/claim workflow and concurrency control, potentially using conditional mutations/LWT within Cassandra's supported scope.

</details>

### Question 6 — Spring Data Repository Method

A repository declares `List<OrderById> findByStatus(String status)`. There is no index or read model by status.

**Question:** Just because Spring Data can parse the method, is the query valid?

<details>
<summary>Suggested Answer</summary>

No. The parser only interprets property names and conditions. Cassandra still determines whether the CQL has a valid read path or requires an index/filtering. You must inspect the generated CQL, schema, and integration tests; if the query is a frequent read path, prioritize designing a query-driven table.

</details>

### Question 7 — Querying Across Multiple Days

A read model has `PRIMARY KEY ((tenant_id, status, bucket_day), created_at, order_id)`. The UI wants the PAID list for the three most recent days.

**Question:** Does a single `ORDER BY created_at DESC` across three buckets guarantee global ordering?

<details>
<summary>Suggested Answer</summary>

No. Clustering order only applies within each partition/bucket. The service needs to coordinate reading the buckets in chronological order or merge multiple sources with separate cursors, while also considering another read model if cross-day queries are very common.

</details>

### Question 8 — Deploying an Index on an Existing Table

A migration just created an index and immediately enabled 100% of traffic for the new query.

**Question:** What steps are missing?

<details>
<summary>Suggested Answer</summary>

You must verify index build/readiness and schema agreement according to your version, run canary queries, measure latency/write overhead/disk/compaction, and have a rollback plan. `CREATE INDEX` returning success does not by itself prove the cluster is ready to handle production workloads at the expected SLA.

</details>

## 27. Checklist for Choosing Access Paths in Spring Data Cassandra

- [ ] Listed real read patterns: inputs, filters, sorting, row counts, SLAs, and frequency.
- [ ] Checked the **full partition key**, without confusing composite partition keys with clustering columns.
- [ ] Verified whether range conditions and `ORDER BY` are compatible with the clustering schema.
- [ ] If key-based queries already satisfy the need, **avoided creating redundant indexes**.
- [ ] Did not treat `findByXxx` as proof that Cassandra has an index or an efficient query.
- [ ] Did not treat `ALLOW FILTERING` as a default production solution.
- [ ] Considered a query-driven read model before choosing an index for critical read paths.
- [ ] If choosing a secondary index, identified the specific **index type, Cassandra version/distro, and supported predicates**.
- [ ] Did not conflate legacy 2i, SAI, SASI, and search extensions.
- [ ] Evaluated cardinality, selectivity, and potential fan-out using real data.
- [ ] Did not assume indexes enable global `ORDER BY`, unique constraints, or SQL transactions.
- [ ] Accounted for write amplification, index storage, compaction, and index builds.
- [ ] Verified `system_schema` and index status on the cluster, not just Java annotations.
- [ ] Prepared migrations, canary queries, benchmarks, and a rollback plan before rollout.
- [ ] Separated DDL/migration permissions from runtime permissions where appropriate.
- [ ] Evaluated multi-tenant scope and authorization for every query.
- [ ] Selected consistency levels suited to RF/replicas, without confusing indexes with consistency.
- [ ] For denormalized tables, established dual-write/event/backfill/idempotency and reconciliation strategies.
- [ ] Bounded partition size via bucketing/sharding when the workload requires it.
- [ ] Used paging state/`Slice` properly per query instead of relying on offset pagination.
- [ ] Measured P95/P99, read/write throughput, bytes, CPU, disk, and node load on representative data.
- [ ] Added integration tests for key-based queries, index queries, and new read models.
- [ ] Tested node failure scenarios, TTLs/tombstones, ongoing index builds, and data skew.

**Conclusion:** The **partition key** tells Cassandra where data lives; **clustering columns** enable efficient reading and ordering within a partition. **Secondary indexes** (2i, SAI, or extensions supported by your Cassandra version) can open additional filtering paths, but they come with maintenance overhead and query limitations. With **Spring Data Cassandra**, repositories and `CassandraTemplate` are simply ways to express and execute CQL against that schema: they do not automatically fix a flawed table model. Starting from **query-driven design**, measuring with real data, and using secondary indexes only when evidence shows they fit the workload will give your system predictable performance in a distributed environment.
