# Value Distinctiveness, Result Size, and Query Cost

## 1. Why Can an Index Exist Yet Queries Still Be Slow?

When learning **Spring Data Cassandra**, we usually start with `@Table`, `@PrimaryKey`, repositories, `CassandraTemplate`, and CQL queries by partition key. Later, new business requirements arrive: *"Find all orders with status PAID"*, *"Look up an order by external reference code"*, or *"Display the 20 newest orders for a given status"*. A familiar reaction is to add an index on the filtered column.

However, **having an index** does not mean **reading little data**, and **returning few results** does not mean **processing little data**. Latency in Apache Cassandra also depends on the number of partitions contacted, value prevalence, matching row counts, bytes read, tombstones, replicas, consistency level, paging, and overall cluster load.

Three questions must be answered separately:

1. **Value distinctiveness (cardinality):** how many *distinct* values does the column have?
2. **Selectivity:** how many rows match a specific condition relative to the relevant dataset?
3. **Query cost:** to produce those results, how much work must the cluster perform—index lookups, partition reads, filtering, network transfer, decoding, paging, and replica reconciliation?

```mermaid
flowchart TD
    A["API requests 20 PAID orders"] --> B["WHERE status = 'PAID'"]
    B --> C["Cardinality of status"]
    B --> D["Ratio of rows matching PAID"]
    B --> E["Partitions and indexes to access"]
    C --> F["Actual cost"]
    D --> F
    E --> F
    F --> G["p95/p99 latency, CPU, I/O, network"]
    B --> H["LIMIT 20"]
    H -. "Caps returned rows, does not guarantee cheap reads" .-> F
```

**Remember:** Spring Data Cassandra does not automatically transform a difficult CQL query into an efficient one. Repository `@Query`, `CassandraTemplate`, and the Java Driver are all subject to the exact same Cassandra constraints. Therefore, design access paths around queries first, and only then consider whether an index is an appropriate extension.

## 2. Baseline Example: ID-Based Table and Condition Types

Suppose an application has a table to look up orders by ID:

```sql
-- Single-node local practice example.
CREATE KEYSPACE IF NOT EXISTS shop_demo
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop_demo.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    external_ref text,
    total_amount decimal,
    note text
);
```

`order_id` is the **partition key**, and also the entire primary key. The following query has a direct routing path:

```sql
SELECT order_id, status, total_amount
FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

Conversely, the following queries **do not naturally have a suitable access path** on `orders_by_id` alone:

```sql
-- Not naturally valid/efficient without an index or suitable read model:
SELECT order_id, status
FROM shop_demo.orders_by_id
WHERE status = 'PAID';

SELECT order_id, status
FROM shop_demo.orders_by_id
WHERE external_ref = 'PAY-2026-000123';
```

**Do not use `ALLOW FILTERING` as a default solution.** It may allow Cassandra to execute certain broad-filtering queries, but it does not add a data-locating path. On large tables, the number of rows inspected can grow rapidly. If an endpoint frequently reads by `status` or `external_ref`, make an explicit choice between an index and a **query-driven read table**.

## 3. Cardinality: Distinct Values Are Not Row Counts

**Cardinality of a column** is the number of distinct values in the dataset under consideration. For example, in a table of 20 million orders:

| Column | Assumed Distinct Values | Assessment |
| --- | ---: | --- |
| `status` | 4 | **Low cardinality**: `PENDING`, `PAID`, `SHIPPED`, `CANCELLED` |
| `region_code` | 30 | Low relative to row count |
| `customer_id` | 500,000 | Relatively high, though customers may be unevenly distributed |
| `external_ref` | 19,000,000 | Very high, almost one code per order |
| `order_id` | 20,000,000 | Very high, one key per row |

These numbers are for analysis only, not measurements from a live system.

**Low cardinality does not mean an index is always useless.** It means a single value can correspond to many rows, yet the *actual concentration* still depends on distribution. For instance, `status` has four values, where `PAID` takes 90% and `CANCELLED` takes only 0.1%: two queries on the exact same index can behave markedly differently.

**High cardinality does not guarantee fast queries.** Looking up a nearly unique `external_ref` sounds very selective, but if the index must contact many nodes and maintain a vast number of index entries, operational costs can exceed those of a key-based lookup table.

### 3.1. Cardinality of Which Dataset?

Always specify the scope:

- **Table-wide:** how many `status` values exist across all orders?
- **Within a tenant:** how many statuses or customers exist?
- **Within a partition/day bucket:** how many `event_type` values exist?
- **Over time:** does the recent week differ from historical data?

A field with high table-wide cardinality can still have very few values in a particular partition. Conversely, a hot partition can hold huge numbers of rows sharing **a single low-distinctiveness value**.

### 3.2. Do Not Merely Count Distinct Values

Cardinality does not reflect **distribution skew**. With 20 million orders and 4 statuses, even division gives an average of 5 million orders per status. In reality, it might be:

| `status` | Assumed Rows | Ratio |
| --- | ---: | ---: |
| `PAID` | 12,000,000 | 60% |
| `SHIPPED` | 5,000,000 | 25% |
| `CANCELLED` | 2,000,000 | 10% |
| `PENDING` | 1,000,000 | 5% |
| **Total** | **20,000,000** | **100%** |

`status` still has cardinality **4**, yet querying `status = 'PAID'` has a potential match scope 12 times larger than querying `status = 'PENDING'`. When evaluating an index, check **per-value frequency**, not just distinct count.

## 4. Selectivity: How Many Rows Does a Condition Match?

To avoid ambiguity in the term *selectivity* (some sources treat higher selectivity as more selective), this lesson defines it explicitly:

```text
N = total number of rows in the dataset under consideration
M = number of rows matching the condition
match_ratio = M / N
```

- **Small** `match_ratio`: **high selectivity**, such as a nearly unique external ID.
- **Large** `match_ratio`: **low selectivity**, such as `status = 'PAID'` matching most orders.

For the hypothetical 20-million-row table:

| Condition | Assumed Matching Rows | `M / N` | Assessment |
| --- | ---: | ---: | --- |
| `order_id = ?` | 1 | 0.000005% | Highly selective and **has a direct partition key** |
| `external_ref = ?` | 1 | 0.000005% | Highly selective, but still needs a lookup path |
| `status = 'PENDING'` | 1,000,000 | 5% | Less selective |
| `status = 'PAID'` | 12,000,000 | 60% | Very low selectivity |

From this, an index on `external_ref` **might** be useful for a query returning very few results, whereas an index on `status` serving `PAID` queries may have to manage a massive matching key set. Still, the final decision must weigh **index type, data distribution, combined predicates, and real workload**.

### 4.1. Selectivity After Knowing the Partition Key

Consider the table:

```sql
CREATE TABLE IF NOT EXISTS shop_demo.orders_by_customer_day (
    customer_id uuid,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

If a request supplies the **full** `(customer_id, day_bucket)`, Cassandra can locate a single partition. Within this scope, even though `status` has only a few values, the query has already avoided a full-table scan.

However, `status` is still a **regular column**: you cannot arbitrarily append `AND status = 'PAID'` and expect CQL to be valid or cheap. To filter frequently by status alongside customer/day, you need an additional read model or a supported index with measured efficiency.

**Selectivity of a value and the ability to locate a partition are two distinct issues.** That is why query-driven tables usually hold an advantage for APIs with clear access keys.

## 5. Result Size Does Not Equal Read Cost

A frequent question: *"The API only needs 20 rows—is adding `LIMIT 20` fast enough?"* The answer is **not necessarily**.

Distinguish between:

1. **Rows returned** to the client.
2. **Index entries or candidates inspected** before producing results.
3. **Partitions/replicas contacted** to obtain results.
4. **Bytes and columns read**, including large columns/collections.
5. **Tombstones or expired records** affecting read traversal.
6. **Pages/round trips**, concurrency, and intermediate data volume.

```mermaid
flowchart LR
    A["WHERE condition"] --> B["Locate partition / index"]
    B --> C["Scan candidates & live data"]
    C --> D["Apply limit / paging"]
    D --> E["20 rows to client"]
    B -.-> F["CPU, I/O, network, coordinator"]
    C -.-> F
    D -.-> F
```

`LIMIT 20` **caps the number of rows in the CQL result**, without promising Cassandra only processes 20 physical rows. A good index may stop early once enough candidates are found; a poor filter condition, heavy tombstones, or widely scattered rows can require far more work. Do not assume the system scans all 12 million rows to return 20 results; nor should you assume it touches only 20 rows.

### 5.1. Cost by Byte Volume, Not Just Row Count

Two queries returning 20 rows can differ dramatically:

```sql
-- Fetch only columns needed for the list view.
SELECT order_id, status, created_at
FROM shop_demo.orders_by_id
WHERE order_id = ?;

-- Using SELECT * may load large payloads or collections.
SELECT *
FROM shop_demo.orders_by_id
WHERE order_id = ?;
```

With an ID lookup, both statements hit the same partition, yet `SELECT *` can transfer far more bytes. In a list view, projecting only ID/status/timestamp reduces network transfer and Java mapping overhead. **Projection does not fix fan-out cost**, however, if the `WHERE` clause still forces the cluster to search across many partitions.

### 5.2. No Global Sorting Merely Because an Index Exists

An index on `status` does not automatically give *"the 20 newest PAID orders system-wide"* a global order by `created_at`. Cassandra permits `ORDER BY` along clustering order within supported query scopes; do not assume you can arbitrarily run `ORDER BY created_at DESC` across rows spanning many partitions.

To view chronologically ordered lists, design **partition and clustering columns** to serve the desired order, then bound the API's time window/shard.

## 6. Traditional Secondary Index (2i): A Lookup Path, Not Free

A traditional secondary index can be created if your server version supports the syntax:

```sql
-- Illustrates a traditional secondary index, not a default recommendation.
CREATE INDEX IF NOT EXISTS orders_status_2i
ON shop_demo.orders_by_id (status);
```

Once the index finishes building, Cassandra can accept a query on `status` even though the base table's partition key is absent from `WHERE`:

```sql
SELECT order_id, status, total_amount
FROM shop_demo.orders_by_id
WHERE status = 'PAID'
LIMIT 20;
```

**Important to understand:** the index adds a search path; it does not turn `status` into the base table's partition key, nor does it guarantee cost comparable to `WHERE order_id = ?`. Indexed queries may touch multiple nodes/partitions depending on distribution and index mechanics.

### 6.1. Factors Making 2i Hard to Operate

- **Common values:** `PAID` spanning millions of orders can create huge volumes of index entries and matching candidates.
- **Distributed data:** there is no business-key partition bounding the read set; fan-out or extra coordinator work may occur.
- **Updates to indexed values:** changing `PENDING -> PAID` triggers index maintenance work and can generate tombstone/index-entry lifecycle overhead.
- **Deletes and TTLs:** writes, expirations, and deletes affect index data, compaction, and tombstone counts.
- **Large datasets:** building an index on a table already holding massive rows takes resources and time; monitor build completion before shifting traffic.
- **Data skew:** the same index can perform differently for `status='PAID'` versus `status='PENDING'`.

Do not conclude "2i is always bad" or "indexes exist so table design is unnecessary." Proper usage depends on Cassandra version, data distribution, update volume, acceptable latency, and whether the partition key is present in queries.

## 7. SAI: Storage-Attached Index and Scope of Applicability

In environments supporting **Storage-Attached Index (SAI)**—such as **Apache Cassandra 5.x**—you can use an indexing mechanism integrated with the storage format and better optimized for certain column-search workloads. SAI maintains and queries indexes differently from **legacy 2i**, so do not equate the two when evaluating performance.

Reference syntax example for environments supporting SAI:

```sql
-- Alternative experiment REPLACING 2i above; do not create both indexes
-- for the same purpose in a single benchmark without isolating test variables.
CREATE CUSTOM INDEX IF NOT EXISTS orders_status_sai
ON shop_demo.orders_by_id (status)
USING 'StorageAttachedIndex';
```

**Version and distribution dependent:** SAI support, index creation syntax, operators, multi-condition combinations, collection limits, and operational options must be verified against documentation for **your exact Cassandra distribution and version**. Do not assume every Cassandra 3.x/4.x cluster or CQL-compatible deployment includes SAI by default.

### 7.1. What Does SAI Help With?

In fitting use cases, SAI can improve column-search capabilities over older secondary indexes, support certain well-selective conditions, and avoid designing a separate auxiliary table for **every** individual filter.

However, SAI **does not**:

- Automatically create a global sorted index for arbitrary fields or `ORDER BY` combinations.
- Turn a very common condition into a query reading only a few bytes.
- Replace partition sizing, bucketing design, or sensible pagination.
- Automatically provide transactions across read model tables.
- Guarantee every combination of `AND`, range, and collection query works across every version.

### 7.2. 2i, SAI, and Query-Driven Tables

| Option | Strengths | Key Costs and Limits |
| --- | --- | --- |
| **Primary-key lookup** | Clear read path, direct partition routing | Requires providing full schema-aligned keys |
| **Legacy 2i** | Adds lookup ability for some non-key columns | Fan-out, index updates/deletes, behavior tied to cardinality and skew |
| **SAI (where supported)** | More flexible column searches across many workloads | Higher write/storage cost, query/version limits, does not replace modeling |
| **Dedicated read table** | Explicit partition/clustering per endpoint, controllable sort and paging | Duplicate writes, data syncing, backfills, operating multiple tables |

Base your decision on the **specific workload**: selectivity, matching row count, bytes returned, read/write ratio, update frequency of indexed columns, latency SLOs, and maintenance cost.

## 8. Query-Driven Table Design to Avoid Indexing Common Values

Suppose the actual requirement is:

> Show the **newest PAID orders for a single day**, up to 20 rows, with support for loading subsequent pages.

An index on `status` does not produce a cluster-wide `created_at DESC` ordering. We can introduce a dedicated read model:

```sql
CREATE TABLE IF NOT EXISTS shop_demo.orders_by_status_day (
    status text,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount decimal,
    PRIMARY KEY ((status, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Query:

```sql
SELECT order_id, created_at, customer_id, total_amount
FROM shop_demo.orders_by_status_day
WHERE status = 'PAID'
  AND day_bucket = '2026-11-25'
LIMIT 20;
```

The query knows the **full partition key** `(status, day_bucket)` and reads along `created_at DESC` clustering order. Compared to a table-wide status index, the scope is narrowed to **one status on one day**.

Still, `status` itself has **low cardinality**. If the entire system processes millions of PAID orders per day, partition `(PAID, 2026-11-25)` can grow huge and hot on writes. Query-driven tables **must still bound partition size**—they are not automatically efficient in every case.

### 8.1. Adding Shards When a Status/Day Is Too Large

A variant for high-volume workloads:

```sql
CREATE TABLE IF NOT EXISTS shop_demo.orders_by_status_day_shard (
    status text,
    day_bucket date,
    shard int,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount decimal,
    PRIMARY KEY ((status, day_bucket, shard), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The service layer computes a deterministic `shard`, e.g., a value in `0..7` derived from `order_id` using a hash function standardized across the application. The shard count must be chosen based on **write rate, partition size, and fan-out limits**, rather than treating 8 as a universal constant for every system.

Querying a single shard:

```sql
SELECT order_id, created_at, total_amount
FROM shop_demo.orders_by_status_day_shard
WHERE status = 'PAID'
  AND day_bucket = '2026-11-25'
  AND shard = 3
LIMIT 20;
```

To show the **20 newest PAID orders for the entire day**, the service must query multiple shards (with bounded concurrency), **merge by `(created_at DESC, order_id ASC)`**, and take the top 20 results. Cassandra has no mechanism to globally sort across partitions merely because they share a clustering order.

Diagram:

```mermaid
flowchart TD
    A["GET /orders?status=PAID&day=..."] --> B["Application service"]
    B --> C["Shard 0: top 20"]
    B --> D["Shard 1: top 20"]
    B --> E["... Shard 7: top 20"]
    C --> F["Merge + sort + top 20"]
    D --> F
    E --> F
    F --> G["Response and multi-shard cursor"]
```

The advantage is better load distribution and partition-size bounding; the cost is multiple queries per request and more complex cursors/pagination. You must measure both **read and write costs**, not just items per page.

### 8.2. Lookup Path by `external_ref`

For a nearly unique reference code:

```sql
CREATE TABLE IF NOT EXISTS shop_demo.order_id_by_external_ref (
    external_ref text PRIMARY KEY,
    order_id uuid
);

SELECT order_id
FROM shop_demo.order_id_by_external_ref
WHERE external_ref = 'PAY-2026-000123';
```

The application then reads `orders_by_id` by `order_id`, or stores needed fields in the read model to skip the second lookup. This is a **key-based lookup table**, offering much more predictable latency and partition count when the workload primarily looks up an exact external ID.

However, the existence of a lookup table **does not automatically enforce business uniqueness across all systems**. If you must bind one external reference to exactly one order under concurrent contention, design idempotent/LWT writes and corresponding synchronization workflows.

## 9. Does Spring Data Cassandra Change Index Decisions?

No. A repository interface can express indexed CQL while still paying Cassandra's underlying costs.

Simple entity example:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("created_at")
    private Instant createdAt;

    @Column("total_amount")
    private BigDecimal totalAmount;

    protected OrderById() {
    }

    // Add constructors/getters for actual deployment.
}
```

Repository declaration with an indexed query, **purely illustrative** when the corresponding index already exists and is ready:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    @Query("""
        SELECT * FROM orders_by_id
        WHERE status = ?0
        LIMIT ?1
        """)
    List<OrderById> findSomeByIndexedStatus(String status, int limit);
}
```

`?0`, `?1` are bind parameters, avoiding literal interpolation and query-shape explosion. Still, **`findSomeByIndexedStatus("PAID", 20)` does not mean "20 newest PAID orders"**, does not guarantee the index works well for a huge match set, and does not solve chronological pagination. When "newest" semantics are needed, use a table with clustering order and clear partition bounds as shown earlier.

For `orders_by_status_day_shard`, a service or persistence adapter can use prepared CQL:

```java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderStatusShardReader {

    private final CqlSession session;
    private final PreparedStatement readShard;

    public OrderStatusShardReader(CqlSession session) {
        this.session = session;
        this.readShard = session.prepare("""
            SELECT order_id, created_at, total_amount
            FROM shop_demo.orders_by_status_day_shard
            WHERE status = ? AND day_bucket = ? AND shard = ?
            LIMIT ?
            """);
    }

    public void readPage(String status, LocalDate day, int shard, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }
        if (shard < 0 || shard >= 8) {
            throw new IllegalArgumentException("Invalid shard");
        }

        var statement = readShard.bind(status, day, shard, limit)
            .setPageSize(Math.min(limit, 50));

        var resultSet = session.execute(statement);
        // Map Rows to DTOs and manage paging state per actual API design.
        // Do not pass ResultSet directly to HTTP controllers.
    }
}
```

This example shows a request knowing the full **partition key**; no secondary index is needed at all. In production, do not hardcode the shard count in multiple places: make the sharding rule a configuration or versioned contract, and test migrations whenever shard counts change.

`CassandraTemplate` and `CqlTemplate` do not bypass CQL limits either: the same `WHERE status = ?` on a table without a proper access path hits the same issues. Pick tools to express and map queries; **never try to fix a data model by switching APIs**.

## 10. Paging, COUNT, and Large Results

### 10.1. `LIMIT` Does Not Replace Page Size

CQL example:

```sql
SELECT order_id, created_at, total_amount
FROM shop_demo.orders_by_status_day
WHERE status = 'PAID' AND day_bucket = '2026-11-25'
LIMIT 200;
```

If the driver sets a page size of 50, a single query may fetch multiple pages to traverse up to 200 rows. With a synchronous `ResultSet`, iterating through all rows can automatically trigger fetching subsequent pages; **do not treat `setPageSize(50)` as a contract returning exactly 50 rows in an HTTP response**.

Three distinct concepts:

| Concept | Meaning |
| --- | --- |
| `LIMIT` | Caps total rows returned by the query |
| Driver page size | Target page size for the fetch mechanism |
| Paging state | Continuation token for **the exact same query and parameters** |

For large listing APIs, return an opaque cursor bound to tenant/status/day/shard/filters and query version. Do not use paging state as a generic offset across partitions or as an authorization boundary. Paginating across shards requires **multi-partition state** managed by the service.

### 10.2. Result Size vs. Total Result Count

One page of 20 orders does not tell you how many PAID orders exist in total. `COUNT(*)` across many partitions or a broad index predicate can be very expensive; it is not automatically optimized into a cheap metadata lookup like in some relational databases.

If the UI asks for `totalCount`, consider:

- Showing only **whether a next page exists** instead of total page count.
- Using separately maintained aggregate metrics if business rules tolerate lag/approximation.
- Building a dedicated analytics pipeline for large reports.
- Avoiding full-table scans just to render a decorative count in an API.

### 10.3. Large Results Must Be Bounded Up Front

An endpoint `GET /orders?status=PAID` without a date or tenant bound can correspond to millions of orders. An index helps locate candidates, **not reduce a business demand to read millions of rows**. Require a time window, tenant, or primary supported filter; cap `LIMIT`/page size and plan separate export/analytics jobs if full history is required.

## 11. Writes, Deletes, and TTLs Alter Index Cost

Indexes do not just increase read cost; they also affect the **write path**:

```text
New order: INSERT status = PENDING
  -> write base table data
  -> maintain corresponding index state

Payment: UPDATE status = PAID
  -> write new value
  -> update index entries for PENDING / PAID

TTL expiry or DELETE
  -> data becomes invalid
  -> tombstones / compaction / server-side index state updates
```

Implementation details differ between 2i and SAI, yet **write amplification, storage overhead, and index maintenance time** must all be measured. An index on a frequently changing status column can cost more than an index on a rarely updated column.

Also keep Cassandra's **upsert** behavior in mind: `INSERT` and `UPDATE` can overwrite values by primary key. Changing `external_ref` must synchronize old/new lookup table entries if a separate lookup model is used. When updating multiple read models, the service must design **idempotency, retries, reconciliation, and eventual consistency expectations**; no Spring annotation automatically turns multiple Cassandra tables into a relational transaction.

## 12. Measure in Practice Before Committing to an Index

Rather than debating *"Is SAI or an auxiliary table faster?"* by intuition, measure on representative data and workloads.

### 12.1. Preparing the Test Dataset

Include at least these categories:

1. **Low distinctiveness:** `status` with a few values and skewed distribution such as 60% `PAID`.
2. **High distinctiveness:** nearly unique `external_ref`.
3. **Hot keys:** a tenant/customer or bucket heavily read and updated.
4. **Data with TTLs and frequent deletes:** to expose tombstone impact.
5. **Wide vs. narrow rows:** `SELECT *` compared to projecting needed columns.
6. **Small vs. large tables:** an index that performs fine on small data may fail SLAs at future scale.

Compare at least three approaches per endpoint: **primary-key query**, **index supported on the running version**, and **dedicated read model** if the use case warrants it.

### 12.2. Metrics to Monitor

| Metric | What It Reveals |
| --- | --- |
| p50/p95/p99 latency per query type | Typical latency and tail latency |
| Rows returned and bytes returned | Actual result size sent to the client |
| Partitions/nodes contacted, fan-out | Distributed cost that cannot be inferred from LIMIT |
| CPU, memory, disk I/O, network on replicas/coordinators | Resources spent finding and returning results |
| Read/write throughput, write latency | Cost of maintaining indexes and read models |
| Tombstone scans/compaction pressure | Impact of DELETEs/TTLs/mutated columns |
| Query timeouts, retries, overload | Stability under rising load |
| Index disk size and build time | Storage and deployment cost of the index |
| Hot partitions, partition size | Whether more bucketing or sharding is needed |

Not every metric carries the same name across all Cassandra distributions, Java Driver versions, or observability stacks. Check the metrics/driver API of **the version in use** instead of assuming a specific metric name is always present.

### 12.3. CQL Tracing and Testing

In `cqlsh`, you can enable tracing when testing a narrow query:

```sql
TRACING ON;

SELECT order_id, status
FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;

TRACING OFF;
```

`TRACING ON/OFF` are **cqlsh** control commands; tracing adds overhead and should not be enabled broadly across production workloads. Tracing reveals part of a query's execution path; it does not replace p95/p99 benchmarks under real concurrency. Do not assume Apache Cassandra has an RDBMS-style `EXPLAIN` command to inspect query plans.

### 12.4. Controlled Experiment

1. **Baseline:** run ID-based queries and status queries (only where syntax is valid), recording latency and errors.
2. **Experimental index:** on an environment with representative data, create the appropriate index (2i *or* SAI), wait for index build completion, and measure queries for both common and rare values.
3. **Measure write overhead:** update `status` repeatedly, run deletes/TTLs, and observe write p99 alongside compaction/index size.
4. **Read model:** create a status/day or status/day/shard table; backfill at a controlled rate, and measure read latency and write amplification.
5. **Evaluate across load levels:** compare concurrency, read/write ratios, tenant counts, dataset sizes, and large/small result sets.
6. **Choose by SLO and total cost:** do not rely solely on one fast query in a local RF=1 setup.

Note: creating an index on a large production table carries distinct costs and operational risks; prepare a rollout plan and safeguards. Do not repeatedly create and drop indexes on a main cluster just to experiment without protection.

## 13. Decision Matrix by Use Case

| Use Case | Cardinality / Selectivity | Priority Option to Evaluate | Reason |
| --- | --- | --- | --- |
| Lookup by `order_id` | Very selective, unique ID per table | **Primary-key lookup** | Direct partition routing |
| Lookup by nearly unique `external_ref` | High, low match count | **Lookup table** or SAI if workload fits | Avoids full-table scan; weigh maintenance cost |
| List all `PAID` orders across years | Low, huge match count | **API limits / analytics pipeline** | Indexes do not make loading millions of rows cheap |
| 20 newest PAID orders in a day | Low-cardinality status, needs time ordering | **Table by status + day + clustering** | Scoped and ordered CQL access |
| Daily `PAID` group has millions of orders | Risk of huge/hot partition | **Smaller buckets or controlled sharding** | Spreads load; trades off merge/fan-out |
| Infrequent, selective auxiliary filter | Depends on data and version | **Test suitable SAI/index**, measure empirically | May not justify a dedicated table for rare filters |
| Search across arbitrary multiple attributes | Many filter combinations | **Assess index/search architecture limits** | Cassandra is not a general ad-hoc SQL engine |

**Never use cardinality as the sole rule.** A column with one million distinct values can still make an expensive index if queries span many nodes, or if update and TTL rates are high. Conversely, an index on a low-cardinality column may still be acceptable if queries always include a strong partition restriction and workload measurements show acceptable latency and cost.

## 14. Mental Traps and How to Fix Them

| Misconception | Why It Is Wrong | Fix |
| --- | --- | --- |
| "Status has 4 values so an index will surely be fast" | A single value can match millions of rows | Measure distribution and per-value match ratio |
| "External reference is nearly unique so an index is always optimal" | Queries still traverse index mechanics and multiple nodes | Compare SAI against a primary-key lookup table |
| "LIMIT 20 means the database only reads 20 rows" | It may scan candidates, tombstones, and multiple partitions | Measure work/latency and test both common and rare values |
| "Having an index enables cluster-wide ORDER BY" | Cassandra primarily sorts by clustering within supported scope | Design a time-ordered read model |
| "Just use `ALLOW FILTERING`" | Can scan unbounded amounts of data | Choose proper partition keys, index, or read table |
| "Indexes do not affect writes" | Indexes must be maintained on insert/update/delete/TTL | Benchmark reads and writes together |
| "SAI exists in every Cassandra version" | Support depends on version/distribution | Verify features on the real cluster |
| "Few rows returned means few bytes processed" | `SELECT *` can load huge payloads/collections | Project only needed columns |
| "A status/day table can never get hot" | Status has few values; one day may hold huge row counts | Measure partition sizes, buckets, and shards |
| "Spring repository auto-optimizes `findByStatus`" | Derived queries do not alter CQL constraints | Start from schema/queries, then choose APIs |
| "One cursor works across any filter/query" | Paging state is tied to query and parameters | Use versioned, opaque cursors bound to auth and filters |
| "`COUNT(*)` on an index is always cheap" | Counting may process large datasets | Use `Slice`/cursors or separately maintained stats |

## 15. Practice Exercises

**Exercise 1 — Cardinality and Selectivity.** A table has 10 million rows; `status` has 5 values and `PAID` makes up 70%. Compute the matching rows for `PAID` and `match_ratio`. Why is `WHERE status='PAID' LIMIT 20` insufficient to prove the query is lightweight?

**Exercise 2 — Two Values on the Same Index.** `CANCELLED` accounts for 0.1% while `PAID` accounts for 70%. On the same status index, propose a benchmark for both queries, which metrics to collect, and why runtime should not be inferred from overall cardinality.

**Exercise 3 — SAI and 2i.** On a Cassandra cluster verified to support SAI, describe how to test SAI on `external_ref` and compare it with a lookup table. Which metrics should be measured across reads, writes, index builds, and operations? Why must the test be isolated from legacy 2i?

**Exercise 4 — Top 20 by Time.** From the requirement "20 newest PAID orders of a day", design a table with partition key by status/day and clustering `created_at DESC`. Explain why an index solely on status does not automatically provide global ordering.

**Exercise 5 — Hot Partitions.** One day sees 4 million PAID orders. Propose splitting by shard or hourly bucket; explain how to compute a deterministic shard, how many partitions must be read for the top-20 API, how to merge, and how multi-partition cursors work.

**Exercise 6 — Projection and Paging.** Compare `SELECT *` with selecting only `order_id`, `created_at`, `status` on a table with large `note` and payload fields. Identify which cost dimensions decrease and which still depend on partitions/indexes.

**Exercise 7 — Writes and Deletes.** An indexed `status` column frequently changes from `PENDING` to `PAID` while the system also uses TTLs. Propose tests to observe write p99, index maintenance, and tombstones, plus reconciliation measures when using a separate read model table.

### Self-Check Questions

1. How do cardinality, match ratio, and returned row count differ?
2. Why can a low-cardinality column still behave vastly differently between two values?
3. Does a highly selective condition automatically guarantee an efficient query without a partition key?
4. What does `LIMIT` constrain, and what does it fail to guarantee regarding I/O and CPU?
5. Why does a secondary index not automatically grant global `ORDER BY` by timestamp?
6. Can SAI and legacy 2i be evaluated as the exact same index mechanism?
7. When should you add an `orders_by_status_day` table instead of only indexing `status`?
8. Why does sharding reduce hot partitions while increasing merge and paging work?
9. Is `COUNT(*)` a lightweight operation for total page counts on large tables?
10. When benchmarking an index, what must you measure beyond p50 latency of a single SELECT?

## Conclusion

In **Spring Data Cassandra**, evaluating an index must start from **value distinctiveness**, **actual matching row ratio**, **result size**, and above all **the distributed work required to return those results**. A value like `PAID` can be very common, forcing an indexed query to process a massive candidate set even with `LIMIT 20`; a nearly unique code is more selective, yet still requires weighing lookup and index maintenance costs. Legacy 2i, SAI, and query-driven read tables are distinct options with different trade-offs across reads, writes, TTLs, compaction, and operations. For critical endpoints, design partition/clustering keys around the access path, bound data and cursors, measure p95/p99 on realistic workloads, and only then decide on the right extension mechanism. **An index can assist a read path; it does not replace query-driven Cassandra data modeling.**
