# Query-Driven Data Modeling and Its Impact on Application APIs

In relational database systems, a normalized data model can serve many read patterns thanks to `JOIN`s, indexes, and query optimizers. With **Apache Cassandra**, a more effective approach is to start from **the queries the application actually needs**, then design tables so each query routes to the right partition and reads appropriately ordered data. **Spring Data Cassandra** helps map entities, build repositories, use `CassandraTemplate`, and execute CQL, but it does not turn Cassandra into a relational database.

This topic explains the bidirectional relationship between data modeling and API contracts: the filter criteria an API needs drive the tables and keys; conversely, the queries a Cassandra table can serve dictate what filters, sorting, pagination, and consistency guarantees the API can support.

## 1. Query-First Thinking: Starting from Read Operations

Suppose an ordering system needs three features:

| Application Need | Query to Optimize | Characteristics to Clarify |
| --- | --- | --- |
| Customer views recent orders | Read orders for **one customer**, newest first | `customerId`, descending time, paginated reads |
| View order details | Look up **a single order** by `orderId` | Single-record read, predictable latency |
| Customer filters orders by status | Read orders for **one customer and one status** | `customerId`, `status`, descending time |

Before creating tables, you also need to answer: how many orders does each customer have, which customer generates the most orders, what is the retention period, does the API need near-immediate status updates, and what latency must queries meet under high load? Two APIs returning the same payload with different filter criteria may require **two physical tables**.

The design process typically follows this loop:

```mermaid
flowchart LR
    A[Use cases and API contract] --> B[List CQL queries to execute]
    B --> C[Choose partition key and clustering columns]
    C --> D[Create tables per read path]
    D --> E[Map entities and repositories]
    E --> F[Test load distribution, latency, and consistency]
    F -->|Bottleneck found| A
```

What to avoid is creating a single `orders` table out of SQL habit and expecting every endpoint to freely add `WHERE`, `ORDER BY`, `JOIN`, or `OFFSET`. Cassandra is optimized for predictable access paths, especially when the partition key is known.

## 2. Partition Keys and Clustering Columns Determine Read Paths

Table design serving `GET /customers/{customerId}/orders`:

```sql
CREATE TABLE orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Primary key analysis:

| Component | Role | Query Implications |
| --- | --- | --- |
| `customer_id` — partition key | Identifies the partition and distributes data across nodes | Queries for one customer locate the partition directly; all orders for that customer share one logical partition |
| `created_at` — first clustering column | Orders records within the partition | Conveniently reads newest orders and applies time-range conditions |
| `order_id` — second clustering column | Distinguishes orders with identical timestamps | Deterministic ordering when multiple orders share `created_at` |

Queries matching this layout:

```sql
-- Fetch recent orders for a specific customer.
SELECT * FROM orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
LIMIT 20;

-- Bound by time range within the same partition.
SELECT * FROM orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND created_at >= '2026-01-01T00:00:00Z'
LIMIT 20;
```

Under this design, the following requirements are **not naturally supported** by an efficient single read on the same table:

- `GET /orders/{orderId}`: `customer_id` is unknown, so the partition cannot be determined from `orderId`.
- `GET /customers/{id}/orders?status=PAID`: `status` is a regular column and is not part of this query's key path.
- `GET /orders?sort=totalAmount`: global sorting by `total_amount` is unavailable in the table structure.

Do not turn `ALLOW FILTERING` into a quick fix for these endpoints. It can force Cassandra to read and filter huge amounts of data, making latency hard to control as scale grows. Secondary indexes or Storage-Attached Indexes (SAI) may fit certain specific query patterns, but they must be evaluated by Cassandra version, cardinality, data distribution, and real load; they do not replace proper read-path design for high-traffic primary queries.

### A Good Partition Key Fits Both the Query and Load Distribution

Choosing `customer_id` makes per-customer queries efficient, yet a customer with millions of orders can create a **large partition** or **hot partition** if high read/write traffic hits it concurrently. Estimate size and traffic based on *the highest-load customer*, not just the average.

One option for long-term data growth is time bucketing:

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Here `month_bucket` could be `2026-11`. The API must know which month to read; when fetching history spanning more than one month, the service must query multiple monthly partitions, merge results, and manage the corresponding cursor. Bucketing shrinks each partition but increases read and pagination complexity. Add it only when justified by traffic, storage, and retention; there is no universal safe partition-size threshold for every workload.

## 3. One Business Object May Require Multiple Read Tables

To look up an order by `orderId`, create an additional table:

```sql
CREATE TABLE order_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal
);

SELECT * FROM order_by_id
WHERE order_id = 22222222-2222-2222-2222-222222222222;
```

If status filtering is a critical, frequently called endpoint, another table can serve it directly:

```sql
CREATE TABLE orders_by_customer_and_status (
    customer_id uuid,
    status text,
    created_at timestamp,
    order_id uuid,
    total_amount decimal,
    PRIMARY KEY ((customer_id, status), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Consequences of these choices:

| Table | Endpoints Served Well | Trade-off Cost |
| --- | --- | --- |
| `orders_by_customer` | Order list by customer and time | Partitions can grow large; no direct status filtering |
| `order_by_id` | Single order detail by ID | Extra data copy that must be written/updated |
| `orders_by_customer_and_status` | Order list by customer, status, and time | Must move rows when status changes; added write amplification |

This is **intentional denormalization**: duplicating certain fields to make application queries predictable. There are no automatic `JOIN`s between these tables. In Cassandra, table names like `orders_by_customer` or `order_by_id` usually communicate *how the table is read* better than names describing only a domain entity.

### When an Order Status Changes

Suppose order `O1` transitions from `PENDING` to `PAID`:

1. Update the status in `order_by_id`.
2. Update the corresponding record in `orders_by_customer`.
3. Delete the row keyed by `(customer_id, PENDING, created_at, order_id)` from `orders_by_customer_and_status`, then insert the row with status `PAID`.
4. Design retries, idempotency, and reconciliation mechanisms to handle cases where only a subset of copies were updated.

**Cassandra `BATCH` is not a SQL-style ACID transaction**, and large multi-partition batches are not a write-acceleration tool. With multiple read tables, you must explicitly define the source of truth, update order, when the API may observe stale data, retry handling, and drift repair. A read model can be updated asynchronously if business rules tolerate synchronization lag; when doing so, document it clearly in the API contract.

## 4. Mapping Keys and Tables with Spring Data Cassandra

Spring Data Cassandra uses annotations to map CQL tables into Java. For composite keys, place the partition key and clustering columns in a `@PrimaryKeyClass`:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderByCustomerKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "created_at", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING
    )
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING
    )
    private UUID orderId;

    // Add constructors, getters/setters, equals(), and hashCode().
}
```

```java
import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer")
public class OrderByCustomer {

    @PrimaryKey
    private OrderByCustomerKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    // Add constructors and getters/setters per project mapping conventions.
}
```

`@PrimaryKeyColumn` expresses **the position and role of each key component**, while `@Column` maps regular data fields. Having an entity with valid keys **does not** mean every derived query method is valid or efficient: every CQL statement must still obey Cassandra's partition/clustering restrictions.

You can use a dedicated repository per read model:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface OrdersByCustomerRepository
        extends CassandraRepository<OrderByCustomer, OrderByCustomerKey> {

    @Query("SELECT * FROM orders_by_customer WHERE customer_id = ?0")
    Slice<OrderByCustomer> findByCustomerId(UUID customerId, Pageable pageable);
}
```

The goal of `@Query` is to make the read path explicit: the customer order list API supplies only `customer_id` and requests pagination. For an endpoint looking up `orderId`, use a separate entity/repository mapped to `order_by_id`, instead of scanning `orders_by_customer`.

When CQL is dynamic or access logic exceeds what fits cleanly in a repository, use `CassandraTemplate` to control queries, result mapping, and execution options. Whether you choose repositories or templates, **partitioning rules and performance come from the schema and CQL**; Spring tooling does not alter the underlying query mechanics.

## 5. Designing APIs Around Actual Query Capabilities

Example of a controlled API contract:

```http
GET /customers/11111111-1111-1111-1111-111111111111/orders?limit=20

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "orderId": "22222222-2222-2222-2222-222222222222",
      "createdAt": "2026-11-25T02:00:00Z",
      "status": "PAID",
      "totalAmount": 175000
    }
  ],
  "nextCursor": "opaque-page-token"
}
```

`nextCursor` in the example is an illustrative placeholder, **not** an actual paging state string. Any real cursor must be generated by the server and safely validated when sent back by clients. A clear contract should specify:

- **Supported filters:** e.g., `customerId` is required; `status` is supported only if the backend has a corresponding table or query path. Do not advertise arbitrary `filter` parameters if Cassandra cannot serve them.
- **Ordering:** newest first by `created_at`; use `order_id` as a tie-breaker to avoid ambiguity on identical timestamps. Do not promise arbitrary `sort` options.
- **Page size:** set sensible defaults and maximum bounds based on actual load; `limit=20` is just an example.
- **Pagination:** prefer cursor/paging state over `page=500&size=20` or `OFFSET`. Cassandra does not support cheap offset-based jumps to page N like some SQL databases.
- **Total record count:** do not promise `totalPages`/`totalElements` if doing so requires scanning or counting across partitions. Returning the item list plus a next-page indicator is usually better suited.
- **Data freshness:** if multiple read models update asynchronously, document the possibility that displayed status lags behind writes.

### Cursors and `Slice` in Spring Data Cassandra

Spring Data Cassandra provides `CassandraPageRequest` and supports fetching via `Slice`, aligning well with Cassandra's paging-state pagination. Typical processing flow:

1. For the first page, create `CassandraPageRequest.first(pageSize)` and call the repository method returning a `Slice`.
2. If the slice has more data, the backend uses the next-page information from the result or driver to prepare the subsequent request.
3. The backend wraps the paging info into an **opaque** cursor, validating it and binding it to the query context (such as customer, filter, and page size).
4. When the client sends back the cursor, the backend reconstructs the continuation read; never let clients directly tamper with paging state or reuse a cursor on a different query.

Paging state depends on the query and execution parameters, not an independent page number. Because data may be inserted or deleted while a client paginates, traversing multiple pages is **not automatically a consistent snapshot**; the API should define acceptable behavior when new orders or concurrent updates occur.

## 6. Operational Constraints That Also Shape the API

### Partition Distribution and Hot Keys

A design with valid CQL queries can still become slow if traffic concentrates on a few partitions. Monitor key distribution, partition size, requests per partition, write rate, p95/p99 latency, and node load. Consider bucketing when there is evidence of hot partitions or data outgrowing a single partition; accept that the API may need to fan out reads across multiple buckets.

### Consistency Levels and Read-After-Write Expectations

Cassandra lets you pick consistency levels per operation (such as `LOCAL_ONE` or `LOCAL_QUORUM`, depending on topology and configuration). Raising consistency generally trades off against latency or availability during failures. Consistency levels tune how replicas are read/written, **but do not automatically synchronize denormalized tables immediately** or create multi-table transactions. The API must communicate accurate business guarantees, especially after `POST /orders` or `PATCH /orders/{id}/status`.

### TTL, Deletes, and Tombstones

When orders expire, deletes or TTLs can create tombstones. Queries reading across many deleted/expired records can incur high read costs. Define retention per use case, monitor tombstones, and re-verify query patterns after applying TTL; avoid applying TTL indiscriminately without evaluating query patterns and compaction.

### Schema and API Evolvability

Adding a filter criterion is not merely adding an HTTP parameter: it can require creating a new read table, backfilling historical data, updating write paths, testing synchronization, and rolling out a staged cutover. Therefore, treat **query patterns as part of API design** and plan schema changes alongside endpoint changes.

## 7. Practical Workflow from Requirements to Measurement

Suppose the product requires: "Customers view their 20 newest orders, filter by status, and click an order to view details." You can implement in this order:

1. **List the queries:** list by customer, list by customer + status, detail by ID. Record filter keys, ordering, page size, expected load, and data retention.
2. **Design the tables:** `orders_by_customer`, `orders_by_customer_and_status`, `order_by_id`. Verify each CQL statement locates a partition and uses suitable ordering.
3. **Map in Spring Data Cassandra:** create matching entities/keys for each table and repositories or `CassandraTemplate` using bound parameters.
4. **Design the write/update flow:** identify the source of truth, how writes propagate to read models, status transitions, idempotency, retries, and reconciliation.
5. **Publish the API contract:** allow only filters/sorts backed by valid read paths; use cursors with bounded page sizes and clearly documented consistency behavior.
6. **Test with realistic data distributions:** simulate both low-volume and high-volume customers; measure p95/p99 latency, partitions touched, timeout rates, partition sizes, tombstones, and replication/denormalization costs under increasing load.

Example of evaluating a new requirement:

> **Requirement:** "Add a `minAmount` filter to the customer's order list."  
> **Technical questions to answer:** Where is `total_amount` currently located in the key? Is there an index suited to the actual data distribution and load? Do we need a separate read model, a bounded time window, or a change in filtering UX? Are the write, storage, backfill, and latency impacts acceptable?

Never make this decision solely based on whether Spring Data Cassandra lets you declare the corresponding repository method.

## 8. Common Mistakes and How to Check Them

| Mistake | Symptom in the Application | Remedy |
| --- | --- | --- |
| Designing one table for every endpoint | Queries need `ALLOW FILTERING` and scan many partitions | Design tables around primary access paths |
| Looking only at average load | A few hot customers cause steep p99 spikes | Measure key distribution; consider controlled bucketing |
| Using offset pagination | API tries to jump to page N and read latency grows | Use cursors/paging state; do not promise random access |
| Treating `Page` and total counts as free | Counting all matching rows consumes heavy resources | Return `Slice`, `hasNext`, or `nextCursor` |
| Duplicating tables without designing updates | Order statuses disagree across endpoints | Idempotent retries, consistency rules, reconciliation |
| Supporting arbitrary filters/sorts | Sudden slowdowns when new parameters are combined | Restrict API contract to supported queries |
| Overusing TTL/deletes | Many tombstones, slow reads | Review retention, compaction, and real query behavior |

## Self-Check

1. Why does `PRIMARY KEY ((customer_id), created_at, order_id)` fit a customer order list but not looking up an order by `order_id` alone?
2. If the API also needs to filter by `status`, what are the data-modeling options and how does each affect writes?
3. Why should a Cassandra cursor not be treated as a page number or a snapshot of the entire result set?
4. When a customer has millions of orders, what problem does adding `month_bucket` solve and what extra work must the API handle?
5. When updating order status across multiple tables, why is a single read's consistency level not enough to guarantee all endpoints return the same status?

**Key takeaway:** In Spring Data Cassandra, table design, CQL queries, entities/repositories, and API contracts must be built together. Partition keys determine which data is located, clustering columns determine read ordering inside a partition, and supporting multiple read paths typically entails denormalized tables plus the responsibility of keeping them consistent. Good design turns every critical endpoint into a well-scoped query with bounded load and explainable behavior for API consumers.
