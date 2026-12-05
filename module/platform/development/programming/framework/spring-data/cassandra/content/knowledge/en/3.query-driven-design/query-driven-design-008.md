# Incompatible Queries and When a Separate Access Table Is Needed

In **Spring Data Cassandra**, an application can access Apache Cassandra via repositories, `CassandraTemplate`, or CQL. However, Java APIs do not alter how Cassandra organizes data: the **partition key** determines where data is stored, and **clustering columns** determine data ordering within a partition. A query that makes sense in a relational database may fail to execute, or execute at huge cost, on Cassandra.

This lesson belongs to the **Query-Driven Design** chapter. Its focus is recognizing queries incompatible with an existing table, deciding when another **access table** (read model) is needed, and understanding the cost of storing the same entity under multiple layouts. These decisions directly affect consistency, paging, and performance in a distributed application.

After this lesson, you will be able to:

1. Distinguish queries rejected by Cassandra from valid queries whose cost is excessive.
2. Recognize signs of missing partition keys, filtering on non-key columns, mismatched clustering order, or scanning too many partitions.
3. Design an additional table from a concrete API requirement, along with an update and pagination strategy.
4. Compare a dedicated access table against indexes, bounded application-side filtering, and search/analytics engines.

## 1. Why doesn't one table serve every query well?

In Cassandra, the questions to answer are usually determined **before** defining tables. The `PRIMARY KEY` structure serves two roles:

- **Partition key** determines the partition and the replica set storing the data. With a composite partition key, all components inside the nested parentheses `((...))` must be treated as a single key.
- **Clustering columns** determine how rows are sorted within the same partition. Supported filter conditions and `ORDER BY` clauses depend on the key structure and CQL rules.

Example:

~~~sql
CREATE TABLE orders_by_customer (
    customer_id uuid,
    bucket_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, bucket_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

The table has two partition key components: `customer_id` and `bucket_month`. Within a partition, data is organized by `created_at` descending, then `order_id`. `status` and `total_amount` are regular data columns; they **do not create access paths** equivalent to B-tree indexes in a relational database.

Query designed for the table:

~~~sql
-- 20 most recent orders of a customer in month 2026-11.
SELECT customer_id, bucket_month, created_at, order_id, status, total_amount
FROM orders_by_customer
WHERE customer_id = 818f7146-53cf-4a38-b0ad-0c99a71c8dd2
  AND bucket_month = '2026-11'
LIMIT 20;
~~~

Cassandra locates the partition from the exact key `(customer_id, bucket_month)`, then takes the leading rows in clustering order. Results are scoped to **one known partition**, making the read path relatively predictable.

To fetch two months, the application typically runs queries against **two separate partitions**, in month order, and merges results chronologically. Paging state from this month's partition does not automatically become paging state for another month's partition.

### 1.1. Key conditions to remember

| Read requirement | What it depends on | Design implication |
|---|---|---|
| Exact lookup by ID | Partition key of a table containing that ID | Need an ID lookup table if ID is not in the current read-path key |
| Fetch history by an actor/subject | Partition key is the subject, possibly with a time bucket | Control partition size and bound history |
| Fetch newest records | Time-based clustering order | Sort on write instead of sorting everything on read |
| Filter by status for a subject | Status must sit in the access path or be backed by a suitable index | May need a table with `status` in the partition key |
| Rank by amount or score | Clustering order by ranking attribute in an appropriate partition | A table optimized for time is not automatically optimized for ranking |
| Arbitrary multi-attribute search | Not the default strength of a Cassandra table | Consider a suitable index or a search/OLAP engine |

Note: CQL rules have exceptions and additional capabilities when indexes exist. The table above describes **standard primary-key-based access paths**, which serve as the starting point for design and cost evaluation.

## 2. When does an existing query become incompatible?

Suppose the product initially needed only the API:

~~~text
GET /customers/{customerId}/orders?month=2026-11&limit=20
~~~

The `orders_by_customer` table serves this well. Later, the product adds:

~~~text
GET /customers/{customerId}/orders?month=2026-11&status=PAID&limit=20
~~~

Someone accustomed to relational SQL might try:

~~~sql
-- Not supported by the current table via the primary-key path.
SELECT *
FROM orders_by_customer
WHERE customer_id = ?
  AND bucket_month = ?
  AND status = 'PAID'
LIMIT 20;
~~~

`status` is not part of the primary key and has no backing index. Cassandra generally rejects this because the query must filter data outside the defined access path. Adding `LIMIT 20` **does not mean only 20 rows are read**: to find 20 matching rows, the engine might have to inspect many other rows.

An obvious workaround that comes to mind is:

~~~sql
-- Syntax may be allowed to execute under some configurations,
-- but does not guarantee production-appropriate read cost.
SELECT *
FROM orders_by_customer
WHERE customer_id = ?
  AND bucket_month = ?
  AND status = 'PAID'
ALLOW FILTERING;
~~~

`ALLOW FILTERING` lets Cassandra evaluate some filtering queries outside the primary-key path. It **creates no index**, does not inherently bound the rows scanned, and can cause latency to climb steeply as data grows. Do not use it as a default fix for incompatible queries.

### 2.1. Queries that usually raise warning signals

| Query shape | Signal | Question to ask |
|---|---|---|
| `WHERE status = 'PAID'` when partitioned by customer | Missing the right read-path partition key | Across what scope does the API want to search by status? |
| `WHERE customer_id = ?` when partition key is `(customer_id, bucket_month)` | Missing a component of the composite partition key | Can callers specify the month or should another table be chosen? |
| `ORDER BY total_amount DESC` on a time-clustered table | Wants a different sort order | Is a dedicated ranking table needed? |
| `WHERE status IN (...)` scanning across many months | Multi-partition fan-out | How many partitions and rows could be read? |
| `COUNT(*)` over a very broad scope | Must inspect many rows; no free general counter | Is a separately maintained summary/counter table needed? |
| `SELECT *` on a continuously growing table | Uncontrolled payload and row counts | Can columns be narrowed, keys bounded, and results paginated? |
| One `customer_id` has millions of events in one partition | Hot/large partition despite valid CQL | Are time buckets or shards needed? |

**A valid query is not automatically an efficient one.** Cassandra may accept the statement yet suffer high latency from oversized partitions, tombstones, multi-round paging, hot partitions, low-selectivity filters, or excessive fan-out queries.

## 3. Evaluating before creating a new table

Not every new read condition must spawn another table. Write down an explicit **query contract**:

- **Who calls it?** User-facing API, overnight report, admin job, or operations dashboard?
- **Required filters?** Customer, order ID, status, time, region?
- **Which sort order?** Newest, highest amount, or order unimportant?
- **How many rows to read?** One, 20, 100, or entire history?
- **Frequency and SLA?** How many requests/second, maximum p95/p99?
- **Data freshness?** Is a few seconds of sync lag across tables acceptable?
- **Scale and distribution?** How many records per partition, any hot keys?
- **Write cost?** How often does status change, are multi-table updates acceptable?

Example of a new query contract:

> Fetch the 20 most recent `PAID` orders of **one** customer in **one** month; high traffic during peak hours, results in descending time order; a short product-approved sync lag is acceptable.

This contract is concrete enough to design a new table, pick its partition key, clustering order, paging, and update workflow.

### 3.1. Decision tree

~~~mermaid
flowchart TD
    A[New query] --> B{Matches partition key and clustering order?}
    B -->|Yes| C[Measure partition size, paging, and p95/p99]
    C --> D{Meets SLA as data grows?}
    D -->|Yes| E[Keep using current table]
    D -->|No| F[Change bucket, key, or access path]
    B -->|No| G{Frequent query with tight SLA?}
    G -->|Yes| H[Design dedicated access table]
    G -->|No| I[Evaluate index, bounded processing, or offline job]
    I --> J{Needs ad-hoc search/aggregation at large scale?}
    J -->|Yes| K[Consider search engine or OLAP]
    J -->|No| L[Benchmark the scoped choice]
~~~

**A dedicated access table is often a good choice** when a query runs frequently, has a stable pattern, demands predictable latency, and cannot be satisfied by the existing table's primary key. **An index** can make sense if the running Cassandra version supports the right index type and both data and selectivity meet requirements; measure in practice rather than inferring solely from syntax. **Offline processing or an analytics system** fits ad-hoc search, complex joins, and large-scale data-scanning reports better.

## 4. Designing a new read table for status-filtered queries

To serve `(customer_id, status, bucket_month) → newest`, create a projection:

~~~sql
CREATE TABLE orders_by_customer_status (
    customer_id uuid,
    status text,
    bucket_month text,
    created_at timestamp,
    order_id uuid,
    total_amount decimal,
    PRIMARY KEY (
        (customer_id, status, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

`customer_id`, `status`, and `bucket_month` together form the **composite partition key**. `created_at` and `order_id` are clustering columns. You can include additional UI-needed attributes to avoid reading another table per order.

The new query goes straight to one partition:

~~~sql
SELECT customer_id, status, bucket_month,
       created_at, order_id, total_amount
FROM orders_by_customer_status
WHERE customer_id = ?
  AND status = 'PAID'
  AND bucket_month = '2026-11'
LIMIT 20;
~~~

The benefit is targeting the exact record group and returning the desired order straight from stored layout. The cost is that **an order's fields are duplicated** into another table and the application must keep projections consistent with source data per system policy.

### 4.1. Why is `bucket_month` needed?

If the table used partition key `(customer_id, status)`, a customer could accumulate their entire history for one status in a single partition. Some customers can generate far higher traffic or row counts than average customers.

Monthly bucketing bounds the data range read and prevents unbounded partition growth. Yet buckets **are not free**: viewing multiple months requires querying multiple partitions and stitching results. Choose daily, weekly, monthly, or combined sharding based on actual distribution, data growth rate, and product queries.

Do not create a partition key containing only `status` with a few values such as `NEW`, `PAID`, `CANCELLED`: common statuses can form massive, hot partitions. If the problem is viewing new orders system-wide by status/day, design separately by day and consider sharding:

~~~sql
-- Example of a different access pattern only, not a table
-- for querying per-customer history.
CREATE TABLE orders_by_status_day_shard (
    status text,
    day_bucket date,
    shard smallint,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    PRIMARY KEY ((status, day_bucket, shard), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

The application needs a deterministic shard-assignment rule on write and a fan-out/merge strategy on read. To view all shards, each shard is a separate partition whose results must be merged chronologically. Size shard counts using traffic and data distribution; adding shards reduces write concentration at the cost of more read queries.

### 4.2. Each additional query may require a different read path

| Product need | Possible access table | Suggested key | Risk to measure |
|---|---|---|---|
| 20 newest orders of customer in month | `orders_by_customer` | `((customer_id, month), created_at, order_id)` | Data volume/month for large customers |
| 20 newest `PAID` orders of customer in month | `orders_by_customer_status` | `((customer_id, status, month), created_at, order_id)` | Updates when status changes |
| Look up order by ID | `orders_by_id` | `(order_id)` | Data duplication and consistency |
| New system-wide orders by status/day | `orders_by_status_day_shard` | `((status, day, shard), created_at, order_id)` | Hot partitions, multi-shard fan-out |
| Rank orders by amount | Ranking table with suitable partition or analytics engine | Clustered by amount, with tie-breaker key | Rank updates, freshness, and write cost |

These are **options driven by actual requirements**, not a mandate to create all five tables in every system.

## 5. Using Spring Data Cassandra with the new access table

Spring Data Cassandra does not synthesize read paths when a developer writes a repository method. The CQL table structure still dictates which queries are supported. An illustrative composite key mapping:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class CustomerStatusOrderKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "status", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String status;

    @PrimaryKeyColumn(name = "bucket_month", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private String bucketMonth;

    @PrimaryKeyColumn(name = "created_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED)
    private UUID orderId;

    // Add no-args constructor, getters/setters, equals, and hashCode
    // based on all key components.
}
~~~

In a real application, complete constructors, accessors, and value-based key equality before use. `ordinal` specifies column order within the key. With the defined table, the read entity can be declared:

~~~java
import java.math.BigDecimal;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_status")
public class OrderByCustomerStatus {
    @PrimaryKey
    private CustomerStatusOrderKey id;

    @Column("total_amount")
    private BigDecimal totalAmount;

    // Add constructors, getters, and setters.
}
~~~

With the repository, explicitly declare CQL for the partition-key read path:

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrdersByCustomerStatusRepository
        extends CassandraRepository<OrderByCustomerStatus, CustomerStatusOrderKey> {

    @Query("SELECT * FROM orders_by_customer_status " +
           "WHERE customer_id = ?0 AND status = ?1 " +
           "AND bucket_month = ?2 LIMIT 20")
    List<OrderByCustomerStatus> findRecentInMonth(
            UUID customerId, String status, String bucketMonth);
}
~~~

`LIMIT 20` is an example policy and should not be hardcoded if the API allows controlled page sizes. For services needing dynamic queries, `CassandraTemplate` supports the same read path:

~~~java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

// Example in a service with injected CassandraTemplate template:
Query query = Query.query(Criteria.where("customer_id").is(customerId))
        .and(Criteria.where("status").is("PAID"))
        .and(Criteria.where("bucket_month").is("2026-11"))
        .limit(20);

List<OrderByCustomerStatus> orders =
        template.select(query, OrderByCustomerStatus.class);
~~~

Whether using `@Query`, `Query/Criteria`, `CassandraTemplate`, or `CqlSession` directly, the query still must supply **all three partition key components**. Switching to `ReactiveCassandraRepository` or `ReactiveCassandraTemplate` only changes the asynchronous/reactive execution model; **it does not make a wrong-key query optimal**.

### 5.1. Pagination on the defined read path

For a partition that can return many rows, use Cassandra's **paging state** mechanism. Spring Data Cassandra pagination APIs can return `Slice<T>`; the driver also supports paging at the `Statement` level. Paging state represents the state of **one specific query** and should only be reused with a compatible query and parameters.

Do not mechanically apply relational SQL's `OFFSET 100000` pattern onto Cassandra. When querying across multiple months or shards, the application must manage results, **each partition's** paging state, and how data is concatenated or merged, rather than assuming a free global cursor exists.

## 6. Keeping data consistent across multiple access tables

Cassandra encourages query-driven design, so **denormalization** and writing the same data to multiple tables is often an intentional choice. For example, a new order is persisted in `orders_by_id`, `orders_by_customer`, and `orders_by_customer_status`.

~~~text
Receive order placement or status change
        |
        v
Validate business action and data version
        |
        +----> orders_by_id
        +----> orders_by_customer
        +----> orders_by_customer_status
        |
        v
Monitor errors, safe retries, and reconcile projections
~~~

Arrows here indicate **data synchronization logic**, not a claim that three writes form an ACID transaction. Writing across multiple partitions/tables lacks relational transaction and isolation semantics. Logged batches can help manage durability of a mutation group under specific conditions, yet **do not turn multi-table updates into isolated transactions for every reader**.

### 6.1. What problems do status changes cause?

Suppose order `O-123` changes `NEW → PAID`. The partition key of `orders_by_customer_status` includes `status`, so you must:

1. Identify the old record in partition `(customer_id, 'NEW', month)`.
2. Delete the row at the old location by its full primary key.
3. Insert the row into partition `(customer_id, 'PAID', month)`.
4. Update source data, ensuring events or retries cannot overwrite a newer status.
5. Have mechanisms to detect and recover when a projection update step fails.

During updates, readers may temporarily see the record in both places, miss it in the target place, or see the old status depending on write order and consistency level. Define **the consistency level the product accepts**, then choose an update strategy accordingly.

If the requirement is strictly "paid orders," a dedicated `paid_orders_by_customer` table written when an order **first** transitions to `PAID` can avoid moving rows across statuses, though refunds, cancellations, edits, and deletes still need handling per business rules.

### 6.2. Operational principles

- **Define the authoritative source of truth**: which data is treated as truth if two projections diverge?
- **Idempotency**: replaying the same event must not create faulty duplicates or roll back state. Use event IDs/versions and proper update logic; do not equate retrying with an inherently safe operation.
- **Event ordering**: late-arriving operations must be handled via versions and business rules, especially with multiple writers.
- **Deletes, TTL, tombstones**: projections need aligned lifecycle policies. Key changes usually mean deleting old rows and inserting new ones; excessive deletes increase tombstones and read costs.
- **Consistency level**: `LOCAL_ONE`, `LOCAL_QUORUM`, or another setting affects individual operation acknowledgments; it does not implicitly guarantee multi-table synchronization.
- **Reconciliation**: have verification jobs/paths detecting missing, extra, or stale projections, capable of rebuilding from the authoritative source.

Two common implementations are **writing tables inline in the request path** (simpler, but harder to tolerate partial failures) and **updating projections via events/outbox or an async pipeline** (decouples read/write load, while requiring monitoring and tolerating sync lag). Choose based on consistency guarantees, operational readiness, and system characteristics.

## 7. When to use an index vs. a dedicated table?

Do not set a rigid rule that "every new query must have a new table." Cassandra offers indexing capabilities depending on version and distribution, including secondary indexes or forms of **Storage-Attached Index (SAI)** in supported environments. They can fit selective filter queries on appropriate datasets; check syntax, limits, and behavior of **your running Cassandra version**.

| Option | When to consider | Risks / trade-offs |
|---|---|---|
| Keep table, filter **in application** | Already targeting one small partition with tightly capped rows read | Cost grows unpredictable as data expands; never filter after `LIMIT` expecting 20 valid matches |
| Suitable index | Filter pattern supported by index, selectivity and benchmarks meet SLA | Write/storage overhead, query constraints, latency, and data skew |
| **Dedicated access table** | Stable, frequent query pattern needing filtering/sorting by another key | Write amplification, duplicated data, projection lag, migrations |
| Search/analytics engine | Ad-hoc lookups, text search, heavy aggregations, or broad reports | Extra infrastructure, pipeline operations, and consistency management |

`ALLOW FILTERING` is not in the standard solutions list because it does not guarantee a stable-cost read path on its own. However, for a **genuinely small and bounded** dataset, filtered queries might be considered as a measured interim decision—never as a default for high-load APIs.

### 7.1. Deciding based on read and write costs

Suppose each order is replicated into `N` different access tables. Adding tables generally increases:

* **Write amplification:** every business action triggers multiple mutations.
* **Storage amplification:** read-serving columns appear in multiple tables.
* **Synchronization complexity:** requires handling updates, deletes, retries, late events, and backfills.

In return, reading by the right partition key can drastically cut rows and partitions touched, keeping latency steadier as data grows.

You cannot infer "adding two tables means the system is three times slower": measure row size, replication, compression, write paths, caches, consistency, and concrete load. Still, **every additional table must have a clear enough product query to justify itself**.

## 8. Evolving schemas while the application is running

With existing production data, adding an access table usually needs a migration path:

1. **Finalize the query contract:** define partition key, clustering order, bucket range, limits, and expected consistency.
2. **Create the new table:** review storage resources, TTL, replication/keyspace, and access permissions. Do not turn on reads from the new table while data is incomplete if the API requires full data.
3. **Set up the new update stream:** add projection writes or event pipelines; handle duplicates and late updates.
4. **Backfill historical data:** read from a verifiable source; chunk and rate-limit to avoid overloading Cassandra. Avoid uncontrolled `SELECT *` on giant tables.
5. **Reconcile:** compare counts and data samples by key/bucket, check status changes, tombstone errors, projection lag, and real queries.
6. **Run shadow reads and measure SLA:** execute controlled parallel queries against the new table, comparing results and p95/p99.
7. **Switch read traffic:** roll out in small cohorts, watch error rates, and keep a rollback plan ready.
8. **Clean up legacy paths:** remove obsolete read paths or redundant data only after confirming no consumers remain and retention policies allow it.

An easy-to-miss detail is **the gap between backfill and live writes**. The sync stream must carry enough context to catch updates occurring while historical data is copied; otherwise projections will miss records or get overwritten by stale events.

## 9. Verifying quality and performance of a new design

Before calling a new access table successful, test representative scenarios:

| Benchmark | What to observe |
|---|---|
| One low-volume customer, many low-volume customers | Baseline query cost and typical partition distribution |
| One customer with disproportionate order volume | Hot partition, read time, and paging |
| An unusually common status | Whether buckets/shards spread load adequately |
| High concurrent queries | Throughput, in-flight requests, timeouts, CPU/GC |
| Reading across many months/shards | Fan-out, memory merging, paging state count |
| Continuous status updates | Write latency, tombstones, projection sync errors |
| Slow/timed-out nodes | Retries, idempotency, temporary drift, and recovery |

Track **p50/p95/p99 latency**, rows returned, partitions touched, pages read, partition size, tombstone scans, timeouts, read/write pressure, and projection lag. Benchmarks must reflect real data distributions, not merely a tiny test set where every key appears uniformly.

**Signals to revisit the design** include: an API query requiring table scans or the app loading everything to filter; fan-out scaling with total customer count; a partition growing without bound; or a secondary query driving excessive write amplification and write latency. At that point, the fix may be **changing the query requirement**, tuning buckets, adding a read model, or moving that workload to a better-suited system.

## 10. Practice exercise

A delivery tracking system currently has the table:

~~~sql
CREATE TABLE tracking_events_by_package (
    package_id uuid,
    day_bucket date,
    event_time timestamp,
    event_id uuid,
    hub_id uuid,
    event_type text,
    PRIMARY KEY ((package_id, day_bucket), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

Evaluate four requirements:

1. Show the 30 newest events of a package on a day.
2. List all packages that arrived at a warehouse `hub_id` in the last 10 minutes.
3. Count total events by `event_type` nationwide over one year.
4. Show a package's history over 90 days.

**Analysis direction:**

- **(1)** Matches the existing primary key: query one `(package_id, day_bucket)`, fetch by `event_time DESC`, `LIMIT 30`.
- **(2)** Lacks a read path by `hub_id`; consider a table `events_by_hub_time_bucket` with a partition key combining `hub_id` and a sufficiently narrow time bucket, clustered by time. Account for very busy hubs and potential sharding.
- **(3)** Poor fit for ordinary operational queries; consider an aggregation pipeline/periodic metrics table or analytics engine instead of full-scanning `COUNT(*)`.
- **(4)** Hits multiple known daily partitions; cap partition count and results, manage per-day paging state, and merge chronologically. If this API is very frequent and costly, consider another bucket or suitable read model.

In all four cases, using `ReactiveCassandraRepository` will not automatically fix issues caused by the wrong partition key or access path. **The data model dictates where and in what order Cassandra reads; the Spring model dictates how the application invokes queries and handles results.**

## 11. Checklist before accepting a new query

- [ ] Clear query contract exists: filters, ordering, limit, SLA, and time scope.
- [ ] Full partition key identified; clustering columns are not mistaken for partition keys.
- [ ] Checked whether the query filters on regular columns or sorts outside clustering order.
- [ ] Partition size, fan-out, paging, and concurrency bounds are defined.
- [ ] If adding an access table, authoritative source, update/delete handling, and late-event handling are defined.
- [ ] If using an index, feature support is verified for the Cassandra version and benchmarked on real distributions.
- [ ] Measured p95/p99, timeouts, tombstones, projection lag, and read/write costs.
- [ ] Rollout plan covers backfill, reconciliation, read cutover, and rollback.

## References

- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html).
- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
