# findAll, count, and the Risk of Wide Scans

In **Spring Data Cassandra**, `repository.findAll()` and `repository.count()` look just like familiar CRUD methods from Spring Data JPA. However, they can become very expensive operations when an Apache Cassandra table contains many partitions distributed across multiple replicas and millions of rows.

The reason lies in the storage model: **Cassandra optimizes queries by partition key and clustering columns**, rather than operating like a relational database that can arbitrarily scan and count entire tables cheaply. `findAll()` generally corresponds to a query fetching all rows with no partition constraint; `count()` typically performs a table-wide count. These APIs are **valid**, yet the breadth of the operation depends on the data and the CQL statements they generate.

This lesson belongs to the **Repository** chapter of the **SPRING_DATA_CASSANDRA** module. The goal is to understand the cost of wide operations, distinguish `LIMIT` and paging from partition routing, replace them with targeted queries, and know when an aggregate table or separate statistics pipeline is needed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `findAll()` on a large table increases I/O, network traffic, and application memory usage.
2. Distinguish `SELECT * FROM table`, `SELECT COUNT(*) FROM table`, and queries with a `WHERE` clause specifying the full partition key.
3. State clearly that `CassandraRepository.findAll(Pageable)` returns **`Slice<T>`** and uses **paging state** to iterate sequentially.
4. Distinguish **page size**, `LIMIT`, **total row count**, and **number of partitions accessed**.
5. Design targeted query APIs based on partition keys, clustering columns, and business requirements.
6. Build counting strategies for dashboards/endpoints without running a full-table `count()` on every request.
7. Observe and diagnose wide queries via metrics, tracing, query logs, and realistic data volumes.

## 2. How Do Repository APIs Hide CQL Costs?

Suppose an application has the `OrderByCustomerMonth` entity and repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderByCustomerMonth, OrderKey> {
}
```

Three different calls:

```java
List<OrderByCustomerMonth> all = repository.findAll();

long total = repository.count();

Optional<OrderByCustomerMonth> one = repository.findById(orderKey);
```

These operations have very different meanings:

| API | Conceptual CQL Query | Work Scope |
|---|---|---|
| `findAll()` | `SELECT ... FROM orders_by_customer_month`, no `WHERE` | Can read **every partition** in the table |
| `count()` | `SELECT COUNT(*) FROM orders_by_customer_month` | May have to **count across the entire table** |
| `findById(orderKey)` | `SELECT ... WHERE` with full primary key | Targeted read of one row in one partition |
| `findAll(CassandraPageRequest.first(20))` | Reads slices of the result set with paging state | Only bounds **data returned per round trip**; scope stays wide without `WHERE` |

The table above describes **execution semantics**, not a literal guarantee of one fixed CQL string across every version. Exact generated statements also depend on Spring Data, mapping, options, and Java driver versions.

Per the **Spring Data Cassandra 4.5** API, `CassandraRepository` exposes `findAll(Pageable)` returning `Slice<T>`; `findAll()` and `count()` are inherited from the CRUD repository. This makes coding convenient, yet built-in methods **do not automatically mean they suit every production endpoint**.

### 2.1. Why Does findAll Still Run Without a Partition Key?

A statement like:

```sql
SELECT * FROM shop.orders_by_customer_month;
```

is **valid** CQL: it requests all rows in the table. Cassandra must process partitions across the table's token ranges and gather results to send to the client. Node count, SSTables, tombstones, row size, and row count all contribute to total resource consumption.

Conversely, a query filtering on a regular non-indexed column may be rejected:

```sql
-- Assume status has no index and is not part of the primary key.
SELECT * FROM shop.orders_by_customer_month
WHERE status = 'PAID';
```

These are two distinct issues:

- **No `WHERE`:** Cassandra understands this as a full-table read and allows it, though it can be very expensive.
- **`WHERE` not aligned with keys/indexes:** Cassandra may reject it to prevent uncontrolled data scans.

`ALLOW FILTERING` is not the solution to fix the statements above. It permits Cassandra to perform filtering that may require broad scanning; it does not build an efficient access path from a regular column.

### 2.2. Diagram of a Wide Read Flow

```mermaid
flowchart TD
    A["HTTP GET /orders"] --> B["repository.findAll()"]
    B --> C["Unbounded partition-less CQL"]
    C --> D["Coordinator orchestrates reads across token ranges / replicas"]
    D --> E["Many partitions and rows are read"]
    E --> F["Java driver receives result pages"]
    F --> G["Spring Data maps entities"]
    G --> H["Full List materialized in application"]
    H --> I["JSON serialized back to client"]
    J["Growing row count / row size"] --> E
    J --> G
    J --> I
```

`findAll()` also carries costs **after Cassandra**: the Java driver decodes results, converters instantiate entities, the application holds the list in memory, and the web framework serializes JSON. An endpoint can run out of memory or time out even while Cassandra is still serving pages of data.

**Consequence:** growing from 1,000 rows to 10 million rows can make the exact same `findAll()` call unviable. Never treat `findAll()` as a safe default "show everything" command on production tables.

## 3. Hands-On with a Query-Driven Table

### 3.1. Schema by Customer and Month

The system needs to fetch **a customer's 20 latest orders in a month**. Since the request knows both `customer_id` and `order_month`, we design:

```sql
-- Assume the shop keyspace already exists.
CREATE TABLE IF NOT EXISTS shop.orders_by_customer_month (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    amount decimal,
    PRIMARY KEY ((customer_id, order_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Here:

- `(customer_id, order_month)` is the **composite partition key**; both values together identify one partition.
- `created_at` and `order_id` are **clustering columns**; rows within a partition are ordered as declared.
- `status` and `amount` are **regular columns**; they do not inherently provide access paths by status or amount.

### 3.2. Loading Sample Data for Comparison

```sql
INSERT INTO shop.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, amount)
VALUES (
    11111111-1111-1111-1111-111111111111, '2026-11',
    '2026-11-25T03:00:00Z', 00000000-0000-0000-0000-000000000001,
    'PAID', 120000.00
);

INSERT INTO shop.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, amount)
VALUES (
    11111111-1111-1111-1111-111111111111, '2026-11',
    '2026-11-24T03:00:00Z', 00000000-0000-0000-0000-000000000002,
    'CREATED', 85000.00
);

INSERT INTO shop.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, amount)
VALUES (
    11111111-1111-1111-1111-111111111111, '2026-11',
    '2026-11-20T03:00:00Z', 00000000-0000-0000-0000-000000000003,
    'SHIPPED', 250000.00
);

INSERT INTO shop.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, amount)
VALUES (
    11111111-1111-1111-1111-111111111111, '2026-10',
    '2026-10-15T03:00:00Z', 00000000-0000-0000-0000-000000000004,
    'PAID', 200000.00
);

INSERT INTO shop.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, amount)
VALUES (
    22222222-2222-2222-2222-222222222222, '2026-11',
    '2026-11-25T05:00:00Z', 00000000-0000-0000-0000-000000000005,
    'PAID', 99000.00
);

INSERT INTO shop.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, amount)
VALUES (
    22222222-2222-2222-2222-222222222222, '2026-11',
    '2026-11-18T05:00:00Z', 00000000-0000-0000-0000-000000000006,
    'CREATED', 65000.00
);
```

There are **six rows across three logical partitions**:

| Customer | Month | Row Count | Scope |
|---|---|---:|---|
| `1111…` | `2026-11` | 3 | Partition A |
| `1111…` | `2026-10` | 1 | Partition B |
| `2222…` | `2026-11` | 2 | Partition C |

The UUIDs and prices are simulated data. In a real cluster, each partition is routed by token and replication strategy; do not assume three partitions equal three physical nodes.

### 3.3. Comparing Three Queries

**Full table:**

```sql
SELECT customer_id, order_month, created_at, order_id, status
FROM shop.orders_by_customer_month;
```

Expects all six sample rows. CQL does not guarantee a **global ordering by `created_at`** across multiple partitions, even though clustering order holds within each partition.

**Full-table count:**

```sql
SELECT COUNT(*)
FROM shop.orders_by_customer_month;
```

Expects `6` if only the sample data exists and no other mutations occurred. Cassandra must count the matching rows; this is not reading a precomputed, exact, instantaneously updated "total_rows" metadata field.

**Targeted read:**

```sql
SELECT customer_id, order_month, created_at, order_id, status, amount
FROM shop.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
LIMIT 20;
```

Expects the three rows in Partition A, newest first by `created_at`. This is the **query pattern the table was designed to serve**.

### 3.4. When the Table Grows to Hundreds of Millions of Rows

With six rows, full-table reads/counts cause virtually no trouble. Yet the same CQL on a massive dataset can:

- Involve many token ranges, partitions, and replicas.
- Read numerous SSTables, processing tombstones/TTLs and overlapping data.
- Generate CPU/I/O load and network traffic between coordinator and replicas.
- Prolong request lifetimes, tying up connections and driver resources.
- Create heap pressure, GC pauses, serialization overhead, or OOM when results collect into a `List`.
- Increase latency for other requests sharing the cluster.

Therefore, **the primary risk lies in the bound of data that must be traversed**, not in CQL statement length or lines of Java.

## 4. count(): Exact Counting Can Be Very Expensive

### 4.1. Never Assume COUNT(*) Is O(1)

In some other databases, users are accustomed to metadata or indexes enabling fast counts. In Cassandra, `SELECT COUNT(*)` counts the rows returned within the **query scope** and normally must scan the data in that scope.

Example:

```sql
-- Wide scope: how many rows are in the table?
SELECT COUNT(*) FROM shop.orders_by_customer_month;

-- Narrower scope: how many rows does one customer have in one month?
SELECT COUNT(*) FROM shop.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11';
```

The first query can read broadly across the cluster. The second focuses on a single partition so it is **usually significantly cheaper**, yet it still must count rows inside that partition; if the partition is huge or tombstone-heavy, it can still be resource-intensive. Never treat a query with `WHERE` as a constant-time operation.

### 4.2. Where Does Repository.count() Incur Cost?

Example dashboard endpoint:

```java
@GetMapping("/admin/orders/total")
public long countOrders() {
    return repository.count();
}
```

Even though the code is a single line, if every request calls it once and the table has millions of rows, concurrent requests will repeatedly trigger wide counts. Scaling up application instances can also **multiply read load on the cluster**.

To avoid confusion, the table below categorizes business questions:

| Question | Recommended Starting Approach |
|---|---|
| "This customer's orders in a month?" | Read/count within the exact `(customer_id, order_month)` partition |
| "Does order ID X exist?" | `orders_by_id` table, `findById` by partition key |
| "Total orders today for a dashboard?" | Daily summary table updated by an appropriate processing flow |
| "Total orders since system launch?" | Analytics job or aggregate/read model; define required freshness |
| "Export all orders for analysis?" | Dedicated batch/export with controlled scans, not synchronous HTTP requests |

### 4.3. COUNT(*) Is Not a "Free" Metric Source

The "total orders" figure also depends on business definitions: counting **table rows** differs from counting **unique orders** if the system denormalizes each order into multiple read models. In `orders_by_customer_month`, each order may appear as one row if the application enforces key uniqueness, while copies in other tables must not be double-counted as new orders.

Counts are also affected by TTLs, deletes, in-flight writes, and consistency levels. For financial reporting, reconciliation, or auditing numbers, define a **cutoff point**, reconciliation strategy, and canonical data source; never just schedule `repository.count()` and treat the output as a cluster-wide transactional snapshot.

### 4.4. COUNT and LIMIT Are Different Concepts

`LIMIT 20` on `SELECT` returns at most 20 result rows, whereas `COUNT(*)` performs aggregation. Avoid slapping `LIMIT` onto a full-table count thinking it becomes an optimized full count. If you only need to answer "does at least one row exist?", use an existence query or key-scoped query with `LIMIT 1` rather than counting everything.

Example:

```sql
SELECT order_id
FROM shop.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
LIMIT 1;
```

This asks "is there any row in **this partition**?", without computing the exact total row count of the partition.

## 5. LIMIT, Fetch Size, and Paging State: Three Independent Concepts

### 5.1. LIMIT Caps Output Rows, Not Partitions Touched

```sql
SELECT *
FROM shop.orders_by_customer_month
LIMIT 20;
```

This query returns at most 20 rows; it **specifies no customer** and does not define "the 20 newest orders across the whole system". When scanning across multiple partitions, overall ordering is not guaranteed to be stable or sorted by `created_at`.

If you need "the 20 latest orders platform-wide", you need a **dedicated read model** partitioned by time/bucket along with a strategy to prevent hot partitions. You cannot replace it with `findAll().stream().sorted(...).limit(20)`: that pulls the entire dataset into Java before sorting, defeating the goal of minimizing I/O.

### 5.2. Fetch Size / Page Size Only Bounds Each Network Round Trip

The Java driver uses paging to retrieve results in network pages; `fetch size` controls the target row count per fetch (subject to practical payload/protocol limits). For instance, 100 rows per page **does not mean the query only reads 100 rows over its lifetime**.

If code calls `repository.findAll()` and materializes an entire `List`, the driver can keep fetching pages until all data is exhausted, regardless of a small fetch size. Network-level paging benefits do not eliminate total read cost or application memory retention cost.

### 5.3. Spring Data Cassandra Supports Slice for Forward Traversal

Per Spring Data Cassandra 4.5 documentation, `CassandraRepository` provides:

```java
Slice<T> findAll(Pageable pageable);
```

Usage:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<OrderByCustomerMonth> first =
    repository.findAll(CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<OrderByCustomerMonth> next =
        repository.findAll(first.nextPageable());
}
```

**Meaning:**

- `CassandraPageRequest.first(20)` requests the first page.
- `Slice` holds the current entities and whether more exist, **without needing to count total rows** to produce "total pages".
- `first.nextPageable()` carries the information needed to continue using **paging state**.
- Cassandra paging is **forward-only**: you cannot jump directly to "page 1,000" via an offset like in relational SQL.
- This is still a full-table query if there is no `WHERE` clause. Paging breaks work into chunks; **it does not eliminate fan-out or total data read**.

Only use `findAll(Pageable)` for administrative/batch processes that genuinely require broad traversal, with proper authorization and throttling. For user-facing APIs, prefer paging **within an identified partition** via a query method with an appropriate `WHERE` clause.

### 5.4. Why Not Choose Page to Get Total Pages?

Spring Data Commons distinguishes:

| Return Type | Knows Total Elements/Pages? | Extra Cost |
|---|---|---|
| `List<T>` | No | Depends on total data requested/materialized |
| `Slice<T>` | Not needed | Can indicate whether a next page exists without counting everything |
| `Page<T>` | Yes | Typically requires a **count query** to obtain the total |

Cassandra Repository's `findAll(Pageable)` returns **`Slice`**, rather than traditional `OFFSET`-based `PageRequest.of(page, size)` mechanics. Avoid porting a "page N of total pages" API contract from JPA to Cassandra without redesigning.

### 5.5. Operational Constraints of Paging State

Paging state is tied to a specific query and traversal. When exposing cursors in an API:

- Never treat paging state as a page number or offset.
- Keep the exact CQL statement, bound parameters, limits, and filter semantics identical across pages; never reuse a state token for a different query.
- Handle client-submitted cursors safely (opaque tokens), limit size, and avoid logging sensitive data per policy.
- Concurrent mutations can alter data across pages; paging is not an immutable snapshot of the entire table.
- When the client does not request the next page, stop; do not read remaining pages just to compute a total.

## 6. Designing Tables to Answer Business Questions

### 6.1. Example: Two Different Access Patterns

An order may need to be accessed via:

1. **List** of a customer's 20 most recent orders in a month.
2. **Details** of any order given its `order_id`.

A single `orders_by_customer_month` table cannot serve both conveniently under the same key. Therefore, Cassandra typically uses **denormalization**: writing the same business data to multiple read models.

The first table is shown in Section 3. The second table:

```sql
CREATE TABLE IF NOT EXISTS shop.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    order_month text,
    created_at timestamp,
    status text,
    amount decimal
);
```

Two corresponding queries:

```sql
-- Access pattern 1: one customer-month partition.
SELECT * FROM shop.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
LIMIT 20;

-- Access pattern 2: one order by ID.
SELECT * FROM shop.orders_by_id
WHERE order_id = 00000000-0000-0000-0000-000000000001;
```

Trade-off: the application/pipeline must manage writes across related read models, retries, updates/deletes, and eventual consistency. Do not assume denormalized tables synchronize automatically like RDBMS foreign keys or multi-table transactions.

### 6.2. Partition Keys and Clustering Determine Performance

| Requirement | Starting Design |
|---|---|
| Fetch order by ID | Partition key `order_id` |
| Fetch customer's latest orders in a month | Partition key `(customer_id, order_month)`, clustering `created_at DESC` |
| View a device's events for a day | Partition key `(device_id, event_day)`, clustering `event_time` |
| View daily aggregate statistics | Aggregate table keyed by `(tenant_id, event_day)` or equivalent design |
| Filter all orders by arbitrary status | Status/bucket read model or planned index, not default full-table scan |

**Bucketing** limits partition size and hotness, though it increases the number of partitions if queries span many months. Choose buckets fitting growth and user browsing patterns; do not put `customer_id` and `order_month` in the partition key blindly just because the example does.

### 6.3. Avoiding CassandraRepository.findAll() in User APIs

An endpoint such as:

```java
@GetMapping("/orders")
public List<OrderByCustomerMonth> orders() {
    return repository.findAll();
}
```

is a poor design as data grows. Change the API to require proper access parameters:

```text
GET /customers/{customerId}/orders?month=2026-11&limit=20
```

Then the repository queries the exact partition. For multi-month requests, the application must query only the necessary buckets, stop at the display limit, and merge in explicit order. Do not assume `ORDER BY created_at` across multiple partitions provides global sorting out of the box.

## 7. Java Example: Partition-Scoped Repository Queries

The examples below follow common **Spring Data Cassandra 4.5** API conventions. Assume `CqlSession` is configured for keyspace `shop`, the table was created via migration, and Java files share a package to reduce boilerplate imports.

### 7.1. Composite Key

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0, type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "order_month", ordinal = 1, type = PrimaryKeyType.PARTITIONED)
    private String orderMonth;

    @PrimaryKeyColumn(
        name = "created_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID orderId;

    public OrderKey() {}

    public OrderKey(
        UUID customerId, String orderMonth, Instant createdAt, UUID orderId
    ) {
        this.customerId = customerId;
        this.orderMonth = orderMonth;
        this.createdAt = createdAt;
        this.orderId = orderId;
    }

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID value) { customerId = value; }

    public String getOrderMonth() { return orderMonth; }
    public void setOrderMonth(String value) { orderMonth = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    @Override
    public boolean equals(Object object) {
        if (this == object) return true;
        if (!(object instanceof OrderKey other)) return false;
        return Objects.equals(customerId, other.customerId)
            && Objects.equals(orderMonth, other.orderMonth)
            && Objects.equals(createdAt, other.createdAt)
            && Objects.equals(orderId, other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(customerId, orderMonth, createdAt, orderId);
    }
}
```

Entity:

```java
import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("amount")
    private BigDecimal amount;

    public OrderByCustomerMonth() {}

    public OrderKey getKey() { return key; }
    public void setKey(OrderKey key) { this.key = key; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }
}
```

`@PrimaryKeyColumn(type = PARTITIONED)` represents the two partition key components, while `type = CLUSTERED` represents the two clustering columns. The repository ID type is **`OrderKey`**, not just the customer `UUID`.

### 7.2. Defining a Key-Bounded and Row-Limited Method

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderRepository
        extends CassandraRepository<OrderByCustomerMonth, OrderKey> {

    @Query("""
        SELECT * FROM orders_by_customer_month
        WHERE customer_id = ?0 AND order_month = ?1
        LIMIT 20
        """)
    List<OrderByCustomerMonth> latestInMonth(
        UUID customerId, String orderMonth
    );
}
```

`latestInMonth` reads at most 20 rows from **one partition**, in the defined clustering order. `LIMIT 20` is fixed in the example to prevent unbounded user input. In a real application, limits may be configurable yet must enforce a clear **maximum cap**; to page within a partition, use an appropriate query method/`CassandraTemplate` with paging state.

**Never call `findAll()` first and filter in Java**:

```java
// Avoid: the entire table is materialized before filtering in Java.
repository.findAll().stream()
    .filter(row -> row.getKey().getCustomerId().equals(customerId))
    .limit(20)
    .toList();
```

Java's `filter` runs **after** data has traveled from Cassandra over the network and through the mapper; it does not push the partition key predicate down to CQL.

## 8. Using CassandraTemplate When Query Control Is Needed

`CassandraTemplate` allows building queries with `Criteria`, row limits, and conditional counts. Example:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class MonthlyOrderQueryService {

    private final CassandraTemplate template;

    public MonthlyOrderQueryService(CassandraTemplate template) {
        this.template = template;
    }

    private Query partition(UUID customerId, String month) {
        return Query.query(
            Criteria.where("customer_id").is(customerId),
            Criteria.where("order_month").is(month)
        );
    }

    public List<OrderByCustomerMonth> latest(
        UUID customerId, String month
    ) {
        return template.select(
            partition(customerId, month).limit(20),
            OrderByCustomerMonth.class
        );
    }

    public long countInMonth(UUID customerId, String month) {
        return template.count(
            partition(customerId, month),
            OrderByCustomerMonth.class
        );
    }
}
```

Notes:

- `Query.query(...)` accepts `CriteriaDefinition`s; `Query.limit(20)` returns a bounded query.
- `template.select(...)` returns entities matching the full partition key; it does not turn Java filters into queries.
- `template.count(Query, Entity.class)` can count a single partition, yet **still must read the data within the counted scope**.
- Replacing `partition(...)` with `Query.empty()` allows full-table counting/reading, bringing back wide-scan risks.

Choosing `CassandraTemplate` over a repository only changes the Java API; **performance depends on CQL, schema, and real data**, not the abstraction name.

## 9. If You Truly Need Totals: Design a Statistics Read Model

### 9.1. Classify the "Total" Before Choosing How to Compute It

A requirement like "display total orders" can mean several things:

- Total orders for one customer in the viewed month.
- Total orders across all customers today.
- Total paid orders on a specific day.
- Total non-deleted orders, excluding TTL-expired orders.
- A finalized cutoff total for auditing purposes.

These definitions demand **different data models and accuracy guarantees**. Define acceptable staleness (e.g., seconds/minutes of lag) and whether exact real-time numbers are actually required.

### 9.2. Aggregate / Read-Model Table

You can store pre-aggregated counts by day and status:

```sql
CREATE TABLE shop.order_daily_totals (
    report_day date,
    status text,
    total_orders bigint,
    PRIMARY KEY (report_day, status)
);
```

Dashboard read:

```sql
SELECT total_orders
FROM shop.order_daily_totals
WHERE report_day = '2026-11-25'
  AND status = 'PAID';
```

This query includes the **full primary key**, so it performs a targeted single-row read. However, the table does not update itself: you need an **aggregation pipeline** fed by order events or controlled batches. If aggregation runs asynchronously, numbers may lag; expose the "last updated at" timestamp in the API.

**Important:** With an ordinary `bigint` column, never assume `UPDATE total_orders = total_orders + 1` works as an atomic Cassandra increment. Updating/writing totals must follow a consistent process (e.g., an aggregation task with single-writer ownership, event deduplication, snapshots).

### 9.3. Cassandra Counters: Fast to Read, Hard to Guarantee Exact

Cassandra supports a dedicated `counter` type:

```sql
CREATE TABLE shop.order_counts_by_month (
    customer_id uuid,
    order_month text,
    order_total counter,
    PRIMARY KEY ((customer_id, order_month))
);
```

Incrementing a counter:

```sql
UPDATE shop.order_counts_by_month
SET order_total = order_total + 1
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11';
```

Reading a count by key:

```sql
SELECT order_total
FROM shop.order_counts_by_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11';
```

This is a **dedicated counter table**—never mix regular columns with counter columns arbitrarily. Counter mutations are **not idempotent**: retrying after a timeout when the prior write succeeded can double-increment. Order deletions, status transitions, TTLs, and event replays complicate counting further.

Thus, never swap a slow `repository.count()` for a counter and claim **absolute exactness**. Reliable counts require deduplication/idempotency, reconciliation, and suitable consistency policies; often a batch-recomputed aggregate table is a better fit.

### 9.4. Combining Approximate Real-Time Metrics and Finalized Numbers

An operational dashboard updated per minute can display near-real-time aggregates labeled "updated at…". An end-of-day finalized report can run a batch/analytics job separated from the API serving path and write results into a statistics table.

Never use a wide `SELECT COUNT(*)` on every request attempting to get both real-time freshness and exactness without assessing distributed limits and costs.

## 10. Are Full-Table findAll() or count() Ever Appropriate?

Not every wide command is wrong. Valid cases include:

- Configuration tables with **a few dozen rows** and strictly bounded growth.
- Restricted operational tools running infrequently with active resource monitoring.
- Throttled migration/export/batch scripts split by token ranges or suitable scan strategies with checkpointing and retries.
- Checking sample data in a local lab where only a handful of rows exist.

Acceptability must be **verifiable**: how small is the table, how fast does it grow, what SLAs apply, when does the job run, and what concurrency limits exist.

Never use `findAll()` for a high-volume batch job if it collects everything into a single `List` before processing. For wide-read jobs, design partitioning/range splitting, checkpointing, queries, and bounded concurrency; even `findAll(Pageable)` still incurs heavy total I/O if it traverses every page.

### 10.1. Throttling Rules for Full-Table Jobs

A wide-read job should have:

1. Defined data scope: date range, tenant, token range, or read model.
2. Rate limiting, concurrency caps, and execution time windows.
3. Cursors/checkpoints to resume if the job fails.
4. Latency alerting for online requests while the job runs.
5. Idempotent outputs or duplicate-processing protection on retries.

This model differs fundamentally from user HTTP endpoints expected to respond in hundreds of milliseconds.

## 11. Diagnosing Wide Queries Before Optimizing

### 11.1. Metrics Worth Watching

| Observation Group | Question |
|---|---|
| Request volume and endpoints | Is any endpoint calling `findAll()`/`count()` too frequently? |
| p50/p95/p99 latency | Does it correlate with table size, peak hours, or background jobs? |
| Driver metrics | Request latency, timeouts, in-flight requests, connection pool, and page counts |
| Node metrics | Local read latency, SSTable count, tombstone scans, CPU, disk I/O, and network |
| Application JVM | Heap occupancy, GC pauses, `OutOfMemoryError` when materializing/serializing `List` |
| Topology/replication | Are specific nodes/replicas slow; must coordinators contact many sources? |
| Data skew | Are there oversized partitions or unusually hot tenants? |

Note: **Cassandra does not have a SQL-style query planner / EXPLAIN like many RDBMSs**. Use CQL schemas, metadata, metrics, and tracing to understand read paths. Tracing adds overhead, so enable it selectively on representative queries only.

### 11.2. Inspecting with cqlsh

In an authorized test environment:

```sql
DESCRIBE TABLE shop.orders_by_customer_month;

TRACING ON;

SELECT customer_id, order_month, created_at, order_id
FROM shop.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
LIMIT 20;

TRACING OFF;
```

A query with the full partition key should be the baseline for measuring stable latency. Never enable tracing on a huge `SELECT * FROM table` in production just to confirm what is already obvious: that it performs a wide read.

Diagnostic command on an authorized node:

```bash
nodetool tablestats shop.orders_by_customer_month
```

Inspect SSTable counts, local read latency, tombstone indicators, and partition sizes. Per-node estimates differ from an exact cluster-wide row count; **never treat `tablestats` as a substitute API for returning `COUNT(*)` to users**.

### 11.3. Investigation Steps When an Endpoint Gradually Slows Down

1. Identify which Spring Data method is actually invoked (`findAll`, `count`, derived query, or `@Query`).
2. Capture the CQL/statement and bound values **without exposing sensitive data**.
3. Check whether the full partition key is present, whether a real `LIMIT` applies, and whether pagination uses a proper cursor.
4. Compare rows returned from Cassandra against rows **actually needed by business logic**.
5. Correlate driver latency, node latency, and JVM conversion/serialization time.
6. Apply the root-cause fix: partition-scoped query, read model, aggregate table, concurrency limits, or dedicated export job.
7. Benchmark with production-like data/load, measuring p95/p99 before and after.

**Practical warning:** shrinking fetch size can limit per-round-trip payload or streaming memory pressure, yet if an endpoint still calls `findAll()` to collect 10 million entities, the underlying problem remains unsolved.

## 12. Common Misconceptions

| Misconception | Reality |
|---|---|
| "`findAll()` is just one CQL query, so it must be fast." | One CQL query can read huge numbers of partitions, rows, and SSTables. |
| "Without `WHERE`, Cassandra rejects the query." | `SELECT * FROM table` is valid; **wide scope** is the real risk. |
| "`count()` reads a precomputed row count from metadata in O(1)." | `COUNT(*)` generally has to scan the data within the counted scope. |
| "Adding `LIMIT 20` gives the 20 newest rows across the table." | Multi-partition queries have no such global ordering. |
| "`fetch size = 100` means only 100 rows are read." | It only caps each page/fetch; iterating all pages still reads the full result. |
| "`Slice` avoids all scans." | `Slice` avoids a total-page count query, yet the underlying query can still be wide. |
| "`PageRequest.of(100, 20)` jumps straight to page 100." | Cassandra uses forward paging state, not arbitrary RDBMS-style offsets. |
| "Raising consistency level makes counts faster." | Consistency level governs replica responses, not indexes or cached totals. |
| "Switching from Repository to CassandraTemplate automatically optimizes it." | CQL and schema determine the read path; the Java API does not fix partitioning. |
| "Counters always give exact totals even when requests retry." | Counter mutations are not idempotent; retries can double-count. |

## 13. Practical Exercises

### Exercise 1 — Classifying Queries

Given `orders_by_customer_month`, classify each statement as **targeted single-partition read**, **wide read**, or **key-incompatible**:

```sql
-- A
SELECT * FROM shop.orders_by_customer_month;

-- B
SELECT * FROM shop.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
LIMIT 20;

-- C
SELECT * FROM shop.orders_by_customer_month
WHERE status = 'PAID';

-- D
SELECT COUNT(*) FROM shop.orders_by_customer_month;

-- E
SELECT COUNT(*) FROM shop.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11';
```

**Answer:** A and D are wide reads; B is a targeted read; C does not fit the existing keys without an index; E counts a single partition, though it can still be expensive if that partition is large.

### Exercise 2 — Fixing an Endpoint

Existing endpoint:

```java
@GetMapping("/orders")
public List<OrderByCustomerMonth> allOrders() {
    return repository.findAll();
}
```

Propose a URL accepting `customerId`, `orderMonth`, and a result limit. Change the read logic to `latestInMonth(customerId, month)`. Explain why `repository.findAll().stream().limit(20)` still fails the goal.

### Exercise 3 — Distinguishing Slice and Page

Write code using `CassandraPageRequest.first(20)` followed by `nextPageable()`. Answer:

1. Why does `Slice` avoid calling `repository.count()`?
2. Why can `findAll(Pageable)` still scan the entire table?
3. When should you stop fetching pages?

### Exercise 4 — Full-Table Count vs. Partition Count

Insert the six rows from Section 3. Run full-table `COUNT(*)` and Partition A `COUNT(*)`. State expected outputs, then explain why cost ratios cannot be extrapolated linearly from 6/3 rows when replication, SSTables, or tombstones are involved.

### Exercise 5 — Statistics Table

Design a table displaying "count of `PAID` orders per day". Choose the primary key, update event source, duplicate-write handling rules, and reconciliation strategy. Contrast a `bigint` aggregate table with a Cassandra `counter`.

### Exercise 6 — Controlled Wide Reads

A weekly order export job must process tens of millions of rows. Plan a bounded-range scan with cursors/checkpoints, concurrency limits, and online request p95 monitoring. Explain why `findAll()` should not collect all entities onto the heap.

## 14. Self-Check Questions

1. **Does `findAll()` always throw an error on large tables?** No. It is valid, yet it can consume heavy I/O, network, and memory, so scope must be controlled.
2. **Does `count()` read a pre-stored total from a Cassandra node?** Do not assume so; standard `COUNT(*)` typically processes the rows within its scope.
3. **Does `SELECT * FROM table LIMIT 20` produce the 20 latest orders cluster-wide?** No; there is no global ordering without a table/query designed for it.
4. **Does a small `fetch size` fix `findAll()` materializing millions of entities?** No. It only chunks page transfers; total data remains large.
5. **What does `CassandraRepository.findAll(Pageable)` return?** `Slice<T>` in Spring Data Cassandra 4.5, carrying paging state to continue forward.
6. **Why can't you jump straight to page 500?** Because Cassandra paging is sequential via state tokens, with no equivalent arbitrary offset.
7. **Why is `COUNT(*) WHERE customer_id = ... AND order_month = ...` generally better than a full-table count?** Because scope is restricted to one partition, though rows inside that partition still must be counted.
8. **When should you use an aggregate table?** When the system must serve repeated fast totals and can define update rules, freshness guarantees, and reconciliation.
9. **Are counter updates idempotent?** No. Retries can double-increment if the prior write already succeeded.
10. **What is the first rule when optimizing a Cassandra repository?** Start with the **access pattern, partition key, and actual CQL**, then choose the Java API and tune paging.

## References

- [Spring Data Cassandra — Cassandra Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): `findAll()`, `Slice`, `CassandraPageRequest`, and sequential paging traits.
- [Spring Data Cassandra 4.5 — CassandraRepository API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/CassandraRepository.html): `findAll(Pageable)`, `findAll()`, and `count()` from CRUD.
- [Spring Data Cassandra 4.5 — CassandraPageRequest API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/query/CassandraPageRequest.html): creating the first page, paging state, and forward-only bounds.
- [Spring Data Cassandra 4.5 — Query API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/query/Query.html): `Query.query`, `and`, `limit`, and `pageRequest`.
- [Spring Data Cassandra — CassandraTemplate API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/CassandraTemplate.html): `select` and `count(Query, Class<?>)`.
- [Spring Data — Defining Query Methods](https://docs.spring.io/spring-data/cassandra/reference/repositories/query-methods-details.html): `Page`, `Slice`, `Limit`, and count query costs.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `SELECT`, `COUNT(*)`, `LIMIT`, `PER PARTITION LIMIT`, `ORDER BY`, and `ALLOW FILTERING`.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven table and partition key design.
- [Apache Cassandra — Counters](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html#counters): counter increment/decrement syntax and CQL limits.
- [Apache Cassandra — nodetool tablestats](https://cassandra.apache.org/doc/stable/cassandra/managing/tools/nodetool/tablestats.html): observing per-table read metrics.
