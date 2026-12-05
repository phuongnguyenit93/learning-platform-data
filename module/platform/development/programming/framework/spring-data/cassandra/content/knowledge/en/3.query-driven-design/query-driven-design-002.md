# Designing One or Multiple Tables to Serve Each Query Pattern in Cassandra

When building applications with **Spring Data Cassandra**, table design should start from **the queries the application will actually execute**. In a relational database, we typically normalize data into entity tables and then use `JOIN`, `GROUP BY`, and arbitrary filters to satisfy new read requirements. Apache Cassandra prioritizes a distributed model: efficient queries usually identify the **partition key**, read a range of rows ordered by **clustering columns**, and avoid scanning data across many nodes.

For this reason, a business entity such as an **order** can be stored in **an ID-lookup table** while also being deliberately duplicated into **one or more list-serving tables**. This organization is commonly called *query-driven data modeling*: designing tables around query patterns, accepting denormalization to trade storage space and synchronization cost for predictable read paths.

This lesson belongs to the **Query-Driven Design** chapter of `SPRING_DATA_CASSANDRA`. Its focus is translating query requirements into CQL schemas, recognizing when multiple tables are needed, ensuring writes to data copies, and mapping them using entities, repositories, and `CassandraTemplate` in Spring Data Cassandra.

## 1. Before writing CQL: list exact query patterns

Suppose a system receives orders with these fields: `order_id`, `customer_id`, `created_at`, `status`, `total_amount`. The product team proposes three screens:

| ID | Application query pattern | Input conditions | Order/result size | Load profile |
|---|---|---|---|---|
| Q1 | View details of a single order | `order_id` | Exactly one order | Frequently called, low latency prioritized |
| Q2 | View recent orders of a customer | `customer_id` and selected month | Newest first, 20–50 orders per fetch | Paginated, customers have varying order volumes |
| Q3 | View orders in a given status for staff processing | `status` and day, possibly multiple shards | Oldest first, in batches | Volume can be large, `status` has low cardinality |

A vague requirement like "find orders" is not enough to design a table. You must add: which keys are always available, whether a time-range filter is needed, which field to sort by, how many rows are capped, query frequency, and latency targets.

For example, "view customer orders" could mean **the 20 most recent orders in a month** or **the entire 10-year history**. Those two requirements lead to very different partitioning and paging strategies.

### Mental model

```mermaid
flowchart TD
    A["List query patterns"] --> B["Identify required conditions"]
    B --> C["Choose partition key"]
    C --> D["Choose clustering columns and order"]
    D --> E["Estimate partition size and load skew"]
    E --> F{"Does one schema serve the queries?"}
    F -->|Yes| G["Reuse the table"]
    F -->|No| H["Create an additional read table"]
    G --> I["Design writes, TTL, consistency, paging"]
    H --> I
    I --> J["Validate with real CQL queries"]
```

**You do not need one table per query by default.** If multiple queries share the same partition key, share the same clustering order, and differ mainly in result limit, they can share one table. Only add a table when an important query pattern cannot be served efficiently by the existing schema.

## 2. Mastering the three decisions that form a Cassandra primary key

A Cassandra primary key typically has the form:

```sql
PRIMARY KEY ((partition_key_1, partition_key_2), clustering_1, clustering_2)
```

- **Partition key** determines the data partition and the replica set storing it. An unevenly distributed key can create a *hot partition* and overload a subset of nodes.
- **Clustering columns** determine row order **within each partition**; they support clustering-key prefix reads, ranges, and `LIMIT`.
- **Composite keys** allow using multiple columns as one partition key or adding clustering columns to distinguish rows.

With the table:

```sql
PRIMARY KEY ((customer_id, bucket_month), created_at, order_id)
```

`customer_id` and `bucket_month` **together** form the partition key. You cannot treat `customer_id` alone as a complete partition key. `created_at` and `order_id` determine row ordering and uniqueness within the partition. If two orders share the exact same creation timestamp, `order_id` ensures they remain two separate rows.

Cassandra has secondary indexing mechanisms, including Storage-Attached Index (SAI) in supported versions, but they do not eliminate the need to evaluate selectivity, load distribution, and query cost. For core read paths that must perform predictably at scale, partition-key-driven design remains the most predictable starting point.

## 3. First table: exact lookup by `order_id` (Q1)

Q1 already has a key identifying a unique order, so a simple table fits well:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal
);
```

Corresponding query:

```sql
SELECT order_id, customer_id, created_at, status, total_amount
FROM orders_by_id
WHERE order_id = ?;
```

Here, each `order_id` is an independent partition key. If IDs are generated with sufficient spread (such as random UUIDs), load is generally distributed better than with a low-cardinality partition key like `status`.

This table works well as the **reference source for an order's current state** at the application layer. However, the question "give me customer X's 20 most recent orders" cannot be answered efficiently using `orders_by_id` alone, because `customer_id` is not the table's query key.

The following example should not be treated as a general solution:

```sql
-- Should not be used as a substitute for a customer-keyed table design.
SELECT * FROM orders_by_id
WHERE customer_id = ?
ALLOW FILTERING;
```

`ALLOW FILTERING` does not create a predictable access path; its cost can be large and volatile as data grows. The fact that the statement runs on a small development dataset does not prove it will meet production SLAs.

## 4. Second table: recent orders by customer and month (Q2)

For Q2, the application always knows which customer to look up and selects a data month. A dedicated read table is designed:

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, bucket_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

Adopt the convention that `bucket_month` is the **first day of the month** in an agreed business timezone, such as `2026-11-01` representing November 2026. The application must derive this value on both write and read; Cassandra does not auto-generate buckets from `created_at`.

Query:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
LIMIT 20;
```

Why choose this schema?

1. `customer_id + bucket_month` scopes data to **one predictable partition**.
2. `created_at DESC` places the newest orders first without sorting the entire dataset in the application.
3. `order_id` adds uniqueness and deterministic ordering when multiple orders share a timestamp.
4. Records needed for the list screen are already in the table, reducing the need for extra lookups per `order_id`.

A conceptual visualization of the structure:

```text
Partition (customer_id = C01, bucket_month = 2026-11-01)
  ├─ 2026-11-25 10:15:00 | order O103 | PAID   | 350.00
  ├─ 2026-11-24 08:10:00 | order O102 | NEW    | 180.00
  └─ 2026-11-22 14:02:00 | order O101 | SHIPPED| 720.00

Partition (customer_id = C01, bucket_month = 2026-10-01)
  ├─ 2026-10-30 17:20:00 | order O099 | ...
  └─ ...
```

This is a logical illustration; actual UUIDs, timestamps, and physical file structures are represented differently.

### Reading history across multiple months

Cassandra does not automatically join and sort partitions across multiple months like a relational SQL query. If a user opens "full history," the application can:

- Read the current month, using paging state to fetch subsequent pages **within the same query pattern**.
- Once that month's data is exhausted, move to the previous month's bucket.
- Stop once enough rows are collected for display; define clear month boundaries to avoid missing or duplicate records.

The **paging state** provided by the Cassandra driver is an opaque cursor tied to a query context. Do not treat it as a page number or reuse it arbitrarily for another query. Avoid `OFFSET 100000` patterns: Cassandra is not designed to skip huge numbers of rows by offset like some SQL engines.

## 5. Third table: queue by status and day (Q3)

A naive model is:

```sql
-- Example requiring caution: few statuses make partitions prone to hotspots/growth.
PRIMARY KEY (status, created_at, order_id)
```

Because `status` typically has only a few values like `NEW`, `PAID`, `SHIPPED`, all orders with the same status can pour into one giant partition; other nodes in the cluster cannot evenly split that single partition.

A typical solution is **splitting by day and shard**, if Q3 handles heavy load:

```sql
CREATE TABLE orders_by_status_day (
    status text,
    bucket_day date,
    shard int,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount decimal,
    PRIMARY KEY ((status, bucket_day, shard), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at ASC, order_id ASC);
```

To read the list to process in one shard:

```sql
SELECT order_id, customer_id, created_at, total_amount
FROM orders_by_status_day
WHERE status = ?
  AND bucket_day = ?
  AND shard = ?
LIMIT 50;
```

At write time, you can compute `shard = positiveHash(order_id) % shardCount` using a deterministic algorithm and store/manage `shardCount` in a way that is retrievable at read time. `bucket_day` is derived from `created_at` using a consistent timezone. If the system uses 16 shards for a day, an aggregate screen must read the necessary shards and then **merge by `created_at`**, maintaining a pagination cursor per shard if continuing to read.

The third table illustrates a practical trade-off:

| Option | Benefit | Cost |
|---|---|---|
| Only `status` as partition key | Very simple query | Risk of hot partition and unbounded growth over time |
| `(status, bucket_day)` | Bounds volume by day | A single status/day can still receive very heavy traffic |
| `(status, bucket_day, shard)` | Better write distribution and partition sizing | Requires fan-out and result merging when reading the whole status |

**Sharding is not free.** Choose the shard count based on peak write rate, row size, partition size, read concurrency, and node capacity. If you change the shard count over time, the application must know the configuration per bucket so older data is not missed. There is no single optimal shard count for every workload.

### Special note: `status` can change

If an order transitions from `NEW` to `PAID`, the row in `orders_by_status_day` has `status` inside its **partition key**, so you cannot simply `UPDATE status` to move it to another partition. The application needs to:

1. Write/conditionally transition the new status in `orders_by_id`.
2. **Delete** the row from the old status index table using the **complete old primary key**.
3. **Insert** the row into the new status partition with the corresponding `bucket_day`, `shard`, `created_at`, and `order_id`.
4. Update the `status` field in `orders_by_customer_month` if the customer list needs to display the current status.

These steps can fail or be observed mid-flight. They do not automatically form a multi-table transaction with RDBMS-style isolation. If the business requires an exact processing queue, a status-based projection table may need a **synchronizer with retries, idempotency, reconciliation, and out-of-order event handling rules**. In some systems, a dedicated message queue is more suitable than treating this Cassandra table as a delivery-guaranteed job queue.

## 6. Comparing "one table" vs "multiple tables" via read–write cost

For the three queries above, the design mapping is:

| Query | Serving table | Required filter keys | Read scope |
|---|---|---|---|
| Q1: Order details | `orders_by_id` | `order_id` | One small partition |
| Q2: Customer orders by month | `orders_by_customer_month` | `customer_id`, `bucket_month` | One partition ordered newest first |
| Q3: Orders by status/day | `orders_by_status_day` | `status`, `bucket_day`, `shard` | One partition/shard; fan-out if reading multiple shards |

Three tables do not mean three independent entity types. They are **three layouts of the same slice of data** for three different read paths:

```mermaid
flowchart LR
    O["Business order"] --> A["orders_by_id<br/>Lookup by ID"]
    O --> B["orders_by_customer_month<br/>Customer list"]
    O --> C["orders_by_status_day<br/>List by status"]
    A --> Q1["Q1"]
    B --> Q2["Q2"]
    C --> Q3["Q3"]
```

Key trade-offs:

- **Faster reads:** data for each screen is already grouped, ordered, and narrowed to needed columns.
- **More expensive writes:** creating one order requires additional mutations on related tables; updates/deletes must manage replicas.
- **Higher storage usage:** shared columns are stored multiple times, generating additional SSTables/compaction.
- **Harder application consistency:** one projection may lag or drift when partial writes fail.
- **Changing read requirements requires design:** an entirely new query pattern may need a new table and backfill.

Therefore, replicate only **the columns actually needed for the query**. For instance, the Q2 list does not need full shipping addresses or large JSON payloads if the screen only shows ID, timestamp, status, and total amount.

## 7. Multi-table write flow: defining the consistency contract

Suppose a user creates order `O104`. An illustrative processing flow:

```text
1. Generate deterministic order_id and created_at for the request.
2. Compute bucket_month, bucket_day, and shard using a deterministic function.
3. Write orders_by_id.
4. Write orders_by_customer_month.
5. Write orders_by_status_day.
6. Confirm result according to the business contract;
   monitor and repair missing/failed projections.
```

Steps 3–5 are cross-partition mutations. Cassandra does not provide multi-table/multi-partition ACID transactions with full isolation like a relational system. A **logged batch** has its own role and overhead, providing batch-level atomicity guaranteed by Cassandra, but it does not turn this operation into a multi-table transaction with instantaneous consistent reads across all replicas. Do not use batches solely expecting all writes to become faster.

There are two common strategies:

| Strategy | When appropriate | What must be addressed |
|---|---|---|
| **Synchronous projection updates in request flow** | Lists must appear quickly; few projections | Slower writes; on timeout/partial failure must retry and reconcile |
| **Asynchronous projection updates from event stream/CDC** | Display lag acceptable; many query patterns need their own data | Ensure event replay, idempotency, lag monitoring, and projection recovery |

There is no universal "correct mode": data freshness SLAs must be agreed upon upfront. For example, if the Q1 detail page must show the new status immediately after confirmation while the Q2 history screen tolerates a few seconds of lag, Q1 can serve as the primary write path and Q2 as a projection updated afterward.

### Idempotency on timeouts and retries

A driver call timing out **does not prove the mutation was not applied**. Keep `order_id`, `created_at`, and projection keys deterministic across retries of the same business request; generating a new UUID on each attempt can create extra duplicate rows on retry.

For contended state updates, such as "transition `NEW` to `PAID` exactly once," you can use a **lightweight transaction (LWT)**:

```sql
UPDATE orders_by_id
SET status = 'PAID'
WHERE order_id = ?
IF status = 'NEW';
```

This is a condition on **a row/partition within that table**, carrying its own consensus cost; it **does not automatically synchronize projection tables**. Reflecting the succeeded event into Q2/Q3 still needs separate handling. To prevent older events from overwriting newer status in projections, use business versioning or controlled event ordering; relying solely on timestamps auto-generated on different nodes is insufficient to guarantee business ordering.

### Consistency level does not equal transaction

Depending on replication factor, topology, and fault-tolerance goals, the application chooses `LOCAL_ONE`, `LOCAL_QUORUM`, or an appropriate level. `LOCAL_QUORUM` gives each mutation stronger acknowledgment within the local datacenter, but mutations into **three different partitions/tables** can still become visible at different moments. Distinguish between:

- **Per-query/mutation consistency across replicas.**
- **Consistency of business copies across denormalized tables.**

These two concerns require two different layers of design.

## 8. When should you NOT add a new table?

Not every read requirement justifies increasing operational cost.

**You can reuse a table** when the new query shares the exact full partition key and compatible clustering conditions. For instance, Q2 can serve both "10 most recent orders" and "50 most recent customer orders in the month" by changing `LIMIT`, without needing a new table.

**You can consider a suitable index** when an additional filter condition with good selectivity is needed, the Cassandra version supports that feature, and latency has been measured on representative data. Do not use indexes as a shortcut to skip evaluating cardinality, partition distribution, or engine limitations.

**You can use a dedicated search/analytics engine** if the product needs ad-hoc queries across many fields, complex `LIKE`, full-dataset `GROUP BY` statistics, or full-text search. Cassandra is optimized for predictable access patterns; do not expect a Cassandra table to act as a general-purpose data warehouse.

**You can adjust UI requirements** when "view all without limits" causes excessive fan-out. For example, requiring users to pick a date range, showing only a recent time window, or using offline reports is sometimes more sensible than creating dozens of projection tables.

## 9. Optimizing partition size, bucketing, and fan-out

Choosing a partition key is not just "will the query run?" You need to estimate:

- **Rows per partition:** e.g., orders per customer per month, or orders per status/day/shard.
- **Average row size:** duplicated columns, metadata, and actual storage overhead.
- **Mutations/second hitting a partition:** indicates hot partition risk even before total storage grows large.
- **Deleted/TTL portions:** affects tombstones and compaction.
- **Number of partitions read for one screen:** fan-out increases network pressure and client-side merging.

For example, if Q3 sees 240,000 new orders in one day in the same status across 16 shards, the average is roughly 15,000 rows/shard/day before accounting for real skew. If each row is about 1 KiB, raw data is roughly 15 MiB per partition, excluding overhead, replication, compaction, and shard imbalance. This figure is for **initial estimation**, not a fixed configuration threshold. Measure with representative data and load.

Do not assume smaller buckets are always better. Overly small buckets force history queries to traverse many partitions; overly large buckets produce wide partitions. Choose based on the dominant read pattern and growth rate. Standardize timezones when computing buckets: store timestamps in UTC, while business day/month boundaries may follow a product-defined timezone; writes and reads must follow the exact same rule.

## 10. Mapping read tables with Spring Data Cassandra

Spring Data Cassandra provides **entity mapping**, **repositories**, **`CassandraTemplate`**, and direct CQL execution when query control is needed. Each projection table should have an explicit mapping matching its CQL primary key; do not try to force a single entity to automatically represent every denormalized table.

Condensed mapping example for Q1:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.repository.CassandraRepository;

@Table("orders_by_id")
public class OrderById {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("created_at")
    private Instant createdAt;

    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    // Constructor, getters, and setters.
}

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
```

For Q2, the composite primary key must fully map **partitioned** and **clustered** columns:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class CustomerMonthOrderKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "bucket_month", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketMonth;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID orderId;

    // Constructor, getters/setters, equals, and hashCode.
}
```

```java
import java.math.BigDecimal;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.repository.CassandraRepository;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {
    @PrimaryKey
    private CustomerMonthOrderKey key;

    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    // Constructor, getters, and setters.
}

public interface OrdersByCustomerMonthRepository
        extends CassandraRepository<OrderByCustomerMonth, CustomerMonthOrderKey> {
}
```

These Java snippets illustrate the mapping; in a real project, each `public` class/interface typically resides in its own file, with constructors, getters/setters, key `equals/hashCode`, and connection configuration added. The `UUID`, `Instant`, `LocalDate`, and `BigDecimal` types correspond to the CQL types used.

The calls:

```java
orderByIdRepository.save(orderById);
ordersByCustomerMonthRepository.save(orderByCustomerMonth);
```

issue write operations to the **two corresponding tables**; repositories do not automatically replicate data from `orders_by_id` to `orders_by_customer_month`. The application must actively maintain projections or organize a separate update pipeline.

### Using CQL and CassandraTemplate in their proper roles

For queries hard to express via derived method names, you can use `@Query`, `CassandraTemplate`, or driver prepared statements. Repository example for a Q2 partition:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.Query;

public interface OrdersByCustomerMonthQueryRepository
        extends CassandraRepository<OrderByCustomerMonth, CustomerMonthOrderKey> {

    @Query("SELECT * FROM orders_by_customer_month " +
           "WHERE customer_id = ?0 AND bucket_month = ?1 LIMIT 20")
    List<OrderByCustomerMonth> latestInMonth(
        UUID customerId, LocalDate bucketMonth);
}
```

When row counts are large, leverage Spring Data Cassandra / driver pagination mechanisms instead of returning an unbounded `List`. For paging state logic, consistency, fetch size, or multi-shard queries, `CassandraTemplate` and the driver layer offer finer control. The dependency version determines exact APIs and configuration options.

**What remains unchanged:** neither repositories nor `CassandraTemplate` turn `WHERE customer_id = ?` on a table keyed only by `order_id` into an efficient query. The schema must derive from the access pattern.

## 11. Testing a design before production

A "syntactically valid" table is not guaranteed to meet performance goals. For each of Q1–Q3, check the following areas:

| Test | Objective | Verification question |
|---|---|---|
| **Data correctness** | Complete and properly ordered rows | Do two orders with the same `created_at` collapse into one? |
| **Read scope** | Queries follow the key | Does the condition specify the full partition key? Is broad filtering used? |
| **Partition size** | Does not bloat over time | Are high-volume customers or peak days accounted for? |
| **Latency and load** | Meets p95/p99 targets | As data and users grow, do coordinators/replicas bottleneck? |
| **Projection sync** | No lost records on partial write failures | Were timeouts, duplicate events, retries, and out-of-order events tested? |
| **Status transition** | No stale row left in Q3 | Is the old primary key deleted and the new key inserted accurately? |
| **Paging** | No duplicate or skipped rows | Is each partition/shard cursor preserved accurately? |
| **Operations** | Read and write costs stay controlled | Are tombstones, compaction, SSTables, repair, and latency monitored? |

Use real CQL queries against data simulating production-like distribution, combined with tracing/metrics to observe touched partitions, disk I/O, and latency. Do not draw conclusions from a few dozen rows in a local environment, because query-driven design issues usually surface when data volume and key distribution shift.

## 12. Design exercise: same data, one new requirement

The product team adds requirement **Q4: "View the 30 most recent orders of a customer, regardless of status, in the current month."**

**Solution:** reuse `orders_by_customer_month`. This table already has the complete `customer_id + bucket_month` partition key and `created_at DESC` ordering. Simply change `LIMIT 20` to `LIMIT 30`; no new table is needed.

Next, they ask for **Q5: "Find all orders with `total_amount > 1,000,000` across the entire system and sort by descending amount."**

**Analysis:** the three current tables are not organized by `total_amount` at a system-wide scale. Adding `ALLOW FILTERING` or scanning every partition is a signal that the requirement needs redesign. If Q5 is a core feature and can be bounded appropriately by day/customer group, you can design a bucketed read table keyed to serve the query. If it is a flexible analytical report, consider a dedicated analytics/search engine or periodic aggregation pipeline.

This exercise shows the crucial criterion is not "how many tables look clean," but that **every critical query has a clear read path, bounded cost, and defined data maintenance workflow**.

## 13. Checklist before finalizing a new Cassandra table

1. **Query pattern:** required inputs, ordering, row count, and SLA are known; real CQL examples exist.
2. **Partition key:** query conditions supply the full key; load distribution and partition size are estimated.
3. **Clustering:** which columns sort, which guarantee uniqueness within a partition, and whether range queries exist.
4. **Bucketing/sharding:** justified by traffic, size, and partition fan-out; rules exist for switching buckets when reading.
5. **Table count:** checked whether existing schemas can be reused before adding a projection.
6. **Duplicated data:** each table keeps only the columns needed for reading; reference table and freshness contract are defined.
7. **Writes and updates:** handles retries, idempotency, primary key updates, deletes/tombstones, and reconciliation.
8. **Consistency:** agreed on RF, consistency level, and distinguished per-mutation CL from multi-projection synchronization.
9. **Paging and errors:** strategy for continuing reads, handling timeouts, and returning partial results.
10. **Real measurement:** tested data volume, hot partitions, p95/p99, compaction, and node failure scenarios.

A good Cassandra design is not judged by counting tables. It is judged by whether **every read path can pinpoint the partition to look up**, data is laid out in the right order to serve the query, and the team clearly understands the write, synchronization, and operational costs of the replicas created. With Spring Data Cassandra, entity mapping and repositories keep code concise, while system quality still starts from query-driven CQL table design decisions.
