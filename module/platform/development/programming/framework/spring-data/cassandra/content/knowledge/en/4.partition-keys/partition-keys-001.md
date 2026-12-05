# Primary key consists of partition key and clustering columns

In Apache Cassandra, the **primary key** uniquely identifies a table row, but it also serves a more critical role than a typical primary key in a relational database: it determines **which replicas hold the partitioned data** and **how rows are ordered inside each partition**.

For **Spring Data Cassandra** users, understanding this exact structure is the foundation for query-driven table design, entity mapping, writing repositories or `CassandraTemplate`, pagination, and performance control. If the key model is wrong, adding more repository methods or increasing cache size usually will not fix slow queries or queries unsupported by Cassandra.

## 1. The two roles of a primary key

General syntax of a Cassandra table:

```sql
CREATE TABLE keyspace_name.table_name (
    partition_column_1 data_type,
    partition_column_2 data_type,
    clustering_column_1 data_type,
    clustering_column_2 data_type,
    ordinary_column data_type,
    PRIMARY KEY (
        (partition_column_1, partition_column_2),
        clustering_column_1,
        clustering_column_2
    )
);
```

Where:

- **Partition key** consists of one or more columns; the value of the **entire partition key** determines the partition that holds the data. Cassandra computes a token from the partition key to determine its position on the token ring and the replica set according to the replication strategy.
- **Clustering columns** (optional) determine the order of rows **within the same partition**. They also participate in uniquely identifying the row.
- **Full primary key** = partition key + all clustering columns; two rows cannot coexist with the exact same set of primary key values.

A partition can contain multiple rows with the same partition key, as long as their clustering columns differ. When a table has **no clustering columns**, each partition key value corresponds to at most one logical row.

### 1.1. Distinguishing three easily confused syntaxes

```sql
-- (A) One partition key, no clustering column
PRIMARY KEY (customer_id)

-- (B) customer_id is the partition key; created_at is a clustering column
PRIMARY KEY (customer_id, created_at)

-- (C) customer_id and created_at TOGETHER form the partition key;
--     this table has no clustering column
PRIMARY KEY ((customer_id, created_at))
```

The **double** parentheses around the columns in `PRIMARY KEY ((...))` make a decisive difference. With (B), all events for a customer can reside in the same partition and be ordered by time. With (C), each customer–time pair is **a different partition key**.

You can visualize the layers as follows:

```mermaid
flowchart TD
    A["Full PRIMARY KEY"] --> B["Partition key"]
    A --> C["Clustering columns (0..n)"]
    B --> D["Hashed into a token"]
    D --> E["Partition replicas"]
    C --> F["Row ordering and identity within partition"]
    E --> G["One partition can contain multiple rows"]
    F --> G
```

**Do not equate a partition with a replica.** A partition is a logical group of data sharing the same partition key; Cassandra typically stores **multiple copies** of a partition across nodes, depending on the replication factor, datacenter, and replica placement mechanism. Clustering columns do not select storage nodes by themselves.

## 2. What does each primary key component do?

| Component | Question it answers | Impact on queries |
|---|---|---|
| **Partition key** | Which partition does the data belong to, and which replicas hold it? | Usually must provide the full partition key value for targeted reads |
| **First clustering column** | Along which dimension are rows in the partition grouped/ordered first? | Enables range bounds and ordering according to the key structure |
| **Subsequent clustering columns** | Further distinguish and order rows sharing the clustering prefix | Filtering effectively on later columns usually requires constraining preceding columns |
| **Regular column** | What is the business data of the row? | Does not automatically create an access path by value; arbitrary filtering/sorting may not be supported |

### 2.1. Partition key: routing and data distribution

Suppose a log management table uses:

```sql
PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
```

Here, **`(tenant_id, event_day)` is a composite partition key**. Cassandra hashes the pair of values together to generate a token; `tenant_id` alone or `event_day` alone is not enough to identify the partition.

Example:

| tenant_id | event_day | Logical partition | Meaning |
|---|---|---|---|
| T1 | 2026-11-25 | P(T1, 25/11) | Events for T1 on Nov 25 |
| T1 | 2026-11-26 | P(T1, 26/11) | Different partition from Nov 25 |
| T2 | 2026-11-25 | P(T2, 25/11) | Different partition even on the same day |

Tokens may lie close together or far apart; physical location or partition ordering cannot be inferred from tenant name or date. Cassandra distributes partitions by token and replication strategy; the system does not automatically balance a **hot partition** just because the cluster has many nodes.

### 2.2. Clustering columns: order within a partition

In the example above, `occurred_at` and `event_id` are clustering columns. We can configure:

```sql
WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
```

For the same `(tenant_id, event_day)`, rows with newer `occurred_at` are ordered first; `event_id` helps identify and order rows sharing the same timestamp. **This order is only meaningful within each partition**, not across the entire cluster.

If not configured, the default clustering order is ascending (ASC). The sort direction is declared on the clustering columns and can support reverse-order reads according to CQL rules; you cannot arbitrarily `ORDER BY` a regular column.

### 2.3. Full primary key: row identity

If two writes have the same partition key and the same **all** clustering columns, Cassandra treats them as the same row; the newer write can update cells according to timestamps and conflict resolution rules. It does not create an extra duplicate-key row like an append-only history table.

Therefore:

- If `occurred_at` can collide across multiple events, you need to add `event_id` to prevent two events from writing to the same key.
- If you need to change a value that is part of the primary key, the standard approach is to create a row with the new key and then delete the old row according to the application's consistency workflow. You cannot directly `UPDATE` a primary key component like a regular column.
- Every primary key component must have a valid value when creating a row; `NULL` cannot be used for partition/clustering keys.

## 3. Query-driven table design example: customer's latest orders

Requirement: an e-commerce system needs to **fetch the 20 most recent orders for a customer in a given month**, with the newest creation date first.

A suitable design is monthly bucketing:

```sql
-- Assume the shop keyspace has already been created and configured
CREATE TABLE shop.orders_by_customer (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY (
        (customer_id, order_month),
        created_at,
        order_id
    )
)
WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Key breakdown:

| Column | Role | Reason |
|---|---|---|
| `customer_id` | Partition key component | Read only data for the customer being viewed |
| `order_month` | Partition key component | Split a customer's data into monthly partitions |
| `created_at` | First clustering column, DESC | Display newest orders first within the partition |
| `order_id` | Second clustering column, ASC | Distinguish orders with the same timestamp |
| `status`, `total` | Regular columns | Store business attributes; do not determine storage location or row order |

Sample data:

| customer_id | order_month | created_at | order_id | status |
|---|---|---|---|---|
| C1 | 2026-11 | 25/11 10:30 | O3 | PAID |
| C1 | 2026-11 | 24/11 09:10 | O2 | CREATED |
| C1 | 2026-11 | 10/11 18:00 | O1 | SHIPPED |
| C1 | 2026-12 | 01/12 08:00 | O4 | CREATED |
| C2 | 2026-11 | 25/11 11:45 | O5 | PAID |

The first three rows belong to the same logical partition `(C1, 2026-11)` and are ordered by `created_at DESC`. C1's row in December belongs to a different partition. C1/C2/O1/O2 are illustrative labels only; in a real schema, `uuid` columns use valid UUID values.

### 3.1. Valid queries thanks to providing the full partition key

```sql
SELECT customer_id, order_month, created_at, order_id, status, total
FROM shop.orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
LIMIT 20;
```

Because both `customer_id + order_month` are specified, Cassandra knows the target partition. Rows in the partition are already in clustering order to serve the latest list. `LIMIT 20` caps the number of rows returned, though it does not guarantee identical physical cost across all queries if a partition is large, has many tombstones, or spans many SSTables.

A time-range query within the same partition:

```sql
SELECT created_at, order_id, status, total
FROM shop.orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
  AND created_at >= '2026-11-20T00:00:00Z'
  AND created_at <  '2026-11-26T00:00:00Z';
```

Here `created_at` is the **first** clustering column, so range filtering on it aligns with the key. For queries that need to filter on later clustering columns, preceding clustering columns typically must be restricted with equality or conditions compatible with CQL rules.

### 3.2. Queries unsuitable for this key

```sql
-- Missing order_month: incomplete composite partition key
SELECT * FROM shop.orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111;

-- Only order_id is known, but it is not the partition key
SELECT * FROM shop.orders_by_customer
WHERE order_id = 22222222-2222-2222-2222-222222222222;

-- Cannot arbitrarily ORDER BY regular column total
SELECT * FROM shop.orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
ORDER BY total DESC;
```

These queries **do not have a suitable normal access path** and are rejected by Cassandra under this schema without special indexes/mechanisms. Adding `ALLOW FILTERING` just to make CQL execute can cause Cassandra to scan large amounts of data, creating unpredictable load; this is not a default option for high-traffic endpoints.

If business logic needs to look up an order by `order_id`, you can create **another query-serving table**, for example:

```sql
CREATE TABLE shop.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    order_month text,
    created_at timestamp,
    status text,
    total decimal
);
```

Order data can be **denormalized** into both tables. In return, the application must manage synchronized writes, retries, and consistency between copies of the business data; Cassandra does not automatically provide multi-table transactions in the way familiar from RDBMSs.

## 4. How is a composite partition key different from multiple clustering columns?

This is a design decision that directly affects data scope and query capabilities.

| Definition | Partition key | Clustering columns | Data reads |
|---|---|---|---|
| `PRIMARY KEY (user_id)` | `user_id` | None | At most one row per user |
| `PRIMARY KEY (user_id, created_at)` | `user_id` | `created_at` | Multiple rows/user, ordered by time |
| `PRIMARY KEY ((user_id, month))` | `user_id + month` | None | One row per user–month pair |
| `PRIMARY KEY ((user_id, month), created_at)` | `user_id + month` | `created_at` | Multiple rows in each user–month bucket |
| `PRIMARY KEY ((tenant_id, day), created_at, event_id)` | `tenant_id + day` | `created_at, event_id` | Multiple events per tenant per day |

A common mistake is thinking that putting `created_at` inside double parentheses is equivalent to creating a clustering column; in reality it **changes how partitions are split**. If users want to retrieve multiple rows ordered by time within one partition, `created_at` should usually be **outside** the double parentheses, in the clustering section.

It is also important to distinguish two terms commonly seen in documentation: **composite partition key** means a multi-column partition key; whereas **compound primary key** can refer generally to a primary key that has both a partition key and clustering columns. Always inspect the CQL syntax rather than relying solely on terminology.

## 5. CQL query rules derived from the primary key

Cassandra is optimized for access patterns that can identify a partition and read a contiguous slice by clustering. Some practical rules:

1. **Specify all partition key components** for a single-partition query. With a composite partition key, omitting a component usually prevents routing a single-partition read.
2. **Filter clustering columns in key order.** After equality conditions on a clustering prefix, range bounds can be used on the next column according to CQL rules; you cannot arbitrarily skip preceding clustering columns.
3. **Order by clustering columns**, not by arbitrary columns. `CLUSTERING ORDER BY` defines the storage order within a partition, supporting forward/reverse read patterns allowed by CQL.
4. **Regular columns are not automatically indexed.** If you need to search by `status`, `email`, or `total`, you must design a table for that query or evaluate index types suitable for your version/workload.
5. **`IN` does not turn multiple partitions into a globally ordered list.** Querying multiple partitions can increase fan-out, coordinator work, and latency. Avoid using `IN` with large partition lists as a way to simulate a scan.

A Cassandra table typically serves **a specific set of query patterns**. Unlike relational databases, Cassandra systems embrace duplicating data across multiple tables for fast reads by different access keys.

### 5.1. Does the partition key determine uniqueness?

Yes, but **only partially**. The partition key identifies the partition; the **entire primary key** uniquely identifies a row. In the order example:

- Two rows with the same `customer_id + order_month` are still valid if `created_at` or `order_id` differs.
- Two rows with the same `customer_id + order_month + created_at + order_id` actually share the same key; a subsequent `INSERT` is an **upsert**, not creating a second record with the same key.
- If the schema only has `PRIMARY KEY (order_id)`, then `order_id` is both the entire primary key and the partition key.

There is no requirement that every partition key must be a UUID; many CQL types permitted as keys can be used. What matters is **value distribution, partition size, and query patterns**.

### 5.2. Primary key and data ordering are not relational indexes

In an RDBMS, you can start from a normalized table and then add B-tree indexes for various filters. In Cassandra, the **partition key and clustering** are the physical structure of rows and partitioning, directly determining which queries are designed to run efficiently. Secondary indexes, if present, have their own rules and costs; they should not be treated as a universal substitute for query-driven table modeling.

## 6. When should you use a multi-column partition key?

Suppose you use `PRIMARY KEY (customer_id, created_at, order_id)` for the entire order history. Each customer is a single partition; for a customer with millions of orders, the partition can grow too large. One way to bound its size is **bucketing**:

```sql
PRIMARY KEY ((customer_id, order_month), created_at, order_id)
```

Bucketing trades off balance:

| Choice | Advantage | Trade-off |
|---|---|---|
| `customer_id` as partition key | Read a customer's entire history from a single partition | Partition can grow unbounded; very active customers cause hotspots |
| `(customer_id, order_month)` as partition key | Bounds data by month, targeted access to a single month | Cross-month queries must read multiple partitions |
| `(customer_id, order_month, shard)` as partition key | Can spread load for an extremely hot bucket | Requires write/shard-selection logic, reading multiple shards and merging |

There is no single optimal partition size for every system. You must consider row size, row count, TTL, tombstone count, compaction strategy, read/write throughput, and hardware characteristics. Making buckets too small can increase query fan-out; making buckets too large can cause high I/O, hotspots, and compaction pressure.

**Business example:** an endpoint for "a customer's 20 latest orders across **all months**" cannot simply query the current month's bucket and assume there are 20 orders. The application needs to query earlier months until enough data is collected, handle empty buckets, and merge results by `created_at`. When using monthly buckets, establish a consistent timezone convention for computing `order_month` from `created_at`.

### 6.1. A high-cardinality partition key is not necessarily good

Choosing a key that is completely unique for every row can create too many tiny partitions and make collection queries inefficient. Conversely, a key with only a few values (e.g., `status = 'ACTIVE'`) easily creates huge partitions/hotspots. A composite partition key should be designed from **access patterns + data distribution + partition size/load targets**, not just from the question "is this column unique?".

If the query requirement is "all latest orders across all customers", the `orders_by_customer` table cannot directly satisfy it; another read model with suitable partitioning/bucketing and its own trade-offs is needed.

## 7. Mapping composite keys in Spring Data Cassandra

Spring Data Cassandra provides `@Table`, `@PrimaryKey`, `@PrimaryKeyClass`, and `@PrimaryKeyColumn` to represent CQL primary keys. The example below uses the `orders_by_customer` structure created earlier.

Composite key class (file `OrderByCustomerKey.java`):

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
public class OrderByCustomerKey implements Serializable {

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

    public OrderByCustomerKey() {
    }

    public OrderByCustomerKey(
        UUID customerId, String orderMonth, Instant createdAt, UUID orderId
    ) {
        this.customerId = customerId;
        this.orderMonth = orderMonth;
        this.createdAt = createdAt;
        this.orderId = orderId;
    }

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID customerId) { this.customerId = customerId; }

    public String getOrderMonth() { return orderMonth; }
    public void setOrderMonth(String orderMonth) { this.orderMonth = orderMonth; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID orderId) { this.orderId = orderId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderByCustomerKey that)) return false;
        return Objects.equals(customerId, that.customerId)
            && Objects.equals(orderMonth, that.orderMonth)
            && Objects.equals(createdAt, that.createdAt)
            && Objects.equals(orderId, that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(customerId, orderMonth, createdAt, orderId);
    }
}
```

Entity class (file `OrderByCustomer.java`):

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

    @Column("total")
    private BigDecimal total;

    public OrderByCustomer() {
    }

    public OrderByCustomer(
        OrderByCustomerKey key, String status, BigDecimal total
    ) {
        this.key = key;
        this.status = status;
        this.total = total;
    }

    public OrderByCustomerKey getKey() { return key; }
    public void setKey(OrderByCustomerKey key) { this.key = key; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }
}
```

Repository (file `OrderByCustomerRepository.java`):

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByCustomerRepository
        extends CassandraRepository<OrderByCustomer, OrderByCustomerKey> {

    @Query("""
        SELECT * FROM orders_by_customer
        WHERE customer_id = ?0 AND order_month = ?1
        LIMIT 20
        """)
    List<OrderByCustomer> findLatestInMonth(
        UUID customerId, String orderMonth
    );
}
```

Explanation:

- `@PrimaryKeyClass` declares a composite key type; `@PrimaryKeyColumn(type = PARTITIONED)` marks the **two partition key columns**, while `type = CLUSTERED` marks the two clustering columns.
- `ordinal` represents the order of columns within each key structure; do not arbitrarily swap the order without reviewing the CQL schema.
- `@PrimaryKey` places the key type on the entity; the ID type of `CassandraRepository` is **`OrderByCustomerKey`**, not just the `UUID` of `customer_id`.
- `@Query` specifies both partition key components. Cassandra still executes reads via the driver/coordinator; Spring Data does not silently fix queries missing keys.
- `@Table("orders_by_customer")` assumes the Cassandra session is configured with the `shop` keyspace. If using a different keyspace, adjust the configuration or mapping accordingly.

> **Schema note:** Spring Data annotations describe the Java ↔ Cassandra mapping; in a running system, manage the actual schema using appropriate CQL/migrations. Do not assume changing annotation order will automatically migrate data or alter the primary key of an existing table.

If a query needs dynamic filtering on clustering columns, you can use `CassandraTemplate` and build a `Query` with `Criteria`, though CQL's partition/clustering constraints **still apply**. A repository method with an appealing name does not turn a regular column into an index either.

### 7.1. Reading across multiple partitions with Spring Data

If you want to display the 20 newest orders **across multiple months**, one approach is for the service to sequentially read a few recent monthly buckets and stop once 20 rows are collected. You must address:

1. The rule for generating `order_month` matching the stored timestamps.
2. Cases where the current month is empty or has only a few records.
3. Merging results that may come from multiple partitions while preserving stable ordering by `created_at` and `order_id`.
4. Multi-partition query cost and paging state per query.

Do not invent `OFFSET 10000` for pagination as in relational SQL; Cassandra/the driver uses **paging state** (when result pagination is needed). Paging only limits the size of each fetch; it does **not** change partition routing or turn a full-table filter query into a targeted query.

## 8. Primary key and consistency level: two different concepts

The **partition key** determines logical placement and which replicas hold the data; the **consistency level** determines the response condition for a read/write operation in the context of replication. For example, with an appropriate replication factor, a `LOCAL_QUORUM` read requires receiving enough responses according to the quorum rule in the local datacenter. It can affect latency and availability, but it **does not change the primary key or clustering order**.

Common situations:

- For the same key, the coordinator may contact multiple replicas to satisfy the consistency level.
- A query missing the partition key still does not become a good query just by raising the consistency level.
- Clustering columns help locate a range of rows within a partition; they do not guarantee that read results across replicas are always equally up-to-date at every moment.

Therefore, when choosing keys, prioritize **query patterns and data distribution**; when choosing consistency levels, evaluate freshness, latency, availability, and replication requirements.

## 9. Diagnosing primary key design in practice

Some signs that a key design needs review:

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| CQL requires `ALLOW FILTERING` or reports missing key constraints | Query does not match partition/clustering key | Identify access patterns, design another read table |
| A group of customers overloads a node/replica | Hot partition, key value skew | Measure key distribution; consider bucketing/sharding and corresponding fan-out |
| Querying a single partition takes a long time | Partition too large, many SSTables/tombstones | Check partition size, TTL, compaction, tracing |
| Want `ORDER BY status` but rejected | `status` is not a clustering column | Design a table according to the desired read order |
| Has `LIMIT 20` but API is still slow | Reading many SSTables/partitions, consistency, network, tombstones | Measure latency at driver and node; review actual query plan |
| Next page reads duplicates/missing rows under continuous writes | Data changes between requests or unstable paging | Review paging state, display strategy, and key ordering |

Useful observation command when you have access to the Cassandra environment:

```bash
nodetool tablestats shop.orders_by_customer
```

Combine SSTable counts, read latency, partition/tombstone statistics, and tracing of representative CQL queries. Do not infer causes from a single slow request. Adding application/driver timing logs helps separate connection time, sending to the coordinator, and processing on replicas.

A key design checklist before creating a table:

1. Write down the **queries to run**: what parameters do they take? do they fetch a single row, a time range, or multiple partitions?
2. Choose a partition key so reads can **route directly** from the query parameters.
3. Estimate **row count and size per partition**, traffic distribution, hot keys, TTL, and growth over time.
4. Choose clustering columns according to **filtering and return order**, adding columns to guarantee uniqueness when needed.
5. If another query uses different filters, consider a **separate denormalized table** or an appropriate index and its update cost.
6. Test with realistic data, page size, and load; observe the number of partitions read, SSTables/tombstones, and latency.

## 10. Self-check

**Question 1.** With `PRIMARY KEY ((tenant_id, day), event_time, event_id)`, which columns determine the partition?

**Answer:** The entire `tenant_id + day` pair. `event_time` and `event_id` are clustering columns.

**Question 2.** Are two events with the same `tenant_id + day`, the same `event_time`, but different `event_id` the same row?

**Answer:** No. They have different full primary keys, so they are two rows in the same partition.

**Question 3.** Is `PRIMARY KEY (customer_id, created_at)` equivalent to `PRIMARY KEY ((customer_id, created_at))`?

**Answer:** No. The first syntax uses `customer_id` as the partition key and `created_at` as a clustering column; the second uses both as a composite partition key with no clustering columns.

**Question 4.** Why is `SELECT ... WHERE order_id = ?` unsuitable for the `orders_by_customer` table above?

**Answer:** `order_id` is only the second clustering column, insufficient to identify the partition and lacking a direct access path from `order_id`. A suitable read model/index is needed if this query is a frequent requirement.

**Question 5.** Does monthly bucketing guarantee reading a customer's 20 newest orders across all months with just a single query?

**Answer:** No. Each month is a separate partition; the application must determine and read the necessary buckets and then merge the results.

## References

- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): `PRIMARY KEY` syntax, partition key, clustering order, and table options.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): query constraints, `WHERE`, `ORDER BY`, and `LIMIT`.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): principles for access-pattern-driven table and partition design.
- [Apache Cassandra — Dynamo Architecture](https://cassandra.apache.org/doc/stable/cassandra/architecture/dynamo.html): tokens, partitioner, and replication.
- [Spring Data for Apache Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/mapping.html): entity mapping, `@PrimaryKeyClass`, and `@PrimaryKeyColumn`.
- [Spring Data for Apache Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/repositories.html): repository mechanism and queries.
