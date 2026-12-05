# What Is Spring Data Cassandra and Which Data Access Problems Does It Solve?

## Learning Objectives

After completing this lesson, you will be able to:

- Explain the relationship between **Apache Cassandra**, **Spring Data Cassandra**, and a Spring application.
- Identify problem domains suitable for a distributed database with high read/write throughput and relatively stable query patterns.
- Understand why you must **design tables around queries**, especially `partition key` and `clustering column`.
- Distinguish between `CassandraRepository`, `CassandraTemplate`, and direct CQL, and choose the appropriate access approach.
- Recognize decisions affecting consistency, paging, and performance before putting a feature into production.

## 1. Separating Cassandra from Spring Data Cassandra

**Apache Cassandra** is a distributed *wide-column* NoSQL database management system. Data is divided into **partitions** and distributed across multiple nodes by partition key. Cassandra supports data *replication* across nodes, horizontal scaling, and write-heavy workloads. A row is identified by a primary key consisting of a partition key and, if present, clustering columns.

**Spring Data Cassandra** is a library in the Spring Data ecosystem that provides an integration layer for Spring applications working with Cassandra. Instead of manually rewriting conversions between Java objects and CQL records for each operation, an application can use:

- **Entity mapping**: map Java classes/fields to Cassandra tables/columns via annotations.
- **Repository**: declare data access interfaces following the repository model, including CRUD operations and clearly defined queries.
- **`CassandraTemplate` / `CassandraOperations`**: programmatic API to build queries, read, write, and manipulate entities.
- **CQL** (*Cassandra Query Language*): write queries close to Cassandra's capabilities when exact statement control is needed.
- **Spring Boot integration**: connection configuration, dependency injection, and management of data access objects.

Spring Data Cassandra typically works through the Cassandra Java driver. The library **does not turn Cassandra into a relational database**, does not provide arbitrary JOINs across tables, and does not automatically design partition keys or guarantee that every query is efficient. Distributed data design decisions remain the responsibility of the system designer.

| Component | Primary Responsibility | Questions to Answer |
| --- | --- | --- |
| Apache Cassandra | Storage, partitioning, replication, and serving data | Which partition holds the data? What consistency level do reads/writes require? |
| Spring Data Cassandra | Mapping, repository, template, and Spring integration | Which API is used to save/retrieve Java objects? |
| Application | Business rules, query design, and error handling | What does the user need to see, in what order, and with what limits? |

## 2. Real-World Problem: Reading a Customer's Recent Orders

Suppose an order service receives many orders per second. A screen needs to display the **20 most recent orders for a customer**. Known requirements:

1. High-throughput order writes.
2. Read by `customer_id`, sorted newest first.
3. Limit the number of rows returned, with the ability to fetch subsequent pages.
4. Ability to scale the Cassandra cluster as data volume grows.

With Cassandra, we start from **the questions that will be queried**, then define a table to serve those queries. A suitable table model is:

```sql
CREATE TABLE orders_by_customer (
    customer_id  uuid,
    created_at   timestamp,
    order_id     uuid,
    status       text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Meaning of the primary key:

- **`customer_id` is the partition key**: all orders of the same customer belong to the same logical partition. Cassandra uses it to locate data in the cluster.
- **`created_at` is the first clustering column**: orders records within the partition, newest first.
- **`order_id` is the second clustering column**: distinguishes orders created at the same timestamp while providing a deterministic order.
- **`status` and `total_amount` are regular data columns**: not part of the primary key.

Query for the screen:

```sql
SELECT customer_id, created_at, order_id, status, total_amount
FROM orders_by_customer
WHERE customer_id = ?
LIMIT 20;
```

Here, `WHERE customer_id = ?` directly identifies the partition to read; the declared clustering order retrieves the newest orders without requiring a full dataset sort. The `?` placeholder is a bound parameter value, not a string to concatenate manually.

**Why not just have a single general `orders` table?** With relational databases, you may be used to storing one `orders` table and then creating indexes or JOINs for various reports. In Cassandra, a table is typically designed for **a specific set of query patterns**. If you need to look up an order by `order_id` without knowing `customer_id`, you may need a separate table such as `orders_by_id`, with an appropriate data synchronization process. Storing duplicated data across query-specific tables is an intentional choice; it increases write cost and requires managing consistency across application replicas.

> **Key takeaway:** Cassandra performs well when queries follow the partition key and the read path is predictable. A convenient repository layer does not make a query without a partition key cheap.

## 3. Data Access Flow Diagram

```mermaid
flowchart TD
    A["REST API / Service"] --> B["Spring Data Cassandra"]
    B --> C["Repository or CassandraTemplate"]
    C --> D["Cassandra Java Driver"]
    D --> E["Cassandra Cluster"]
    E --> F["Partition by customer_id"]
    F --> G["Rows ordered by created_at DESC"]
```

In this flow, Spring Data Cassandra handles mapping and driver calls, while Cassandra decides which node/replica serves the partition. To design properly, you need to examine both the **Java API** and the **cluster access model**.

## 4. Entity Mapping: From Cassandra Primary Key to Java Class

The following example illustrates how to represent a composite primary key. The annotations live in the `org.springframework.data.cassandra.core.mapping` package.

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderKey implements Serializable {

    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "created_at", ordinal = 0,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 1,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID orderId;

    public OrderKey() {}

    public OrderKey(UUID customerId, Instant createdAt, UUID orderId) {
        this.customerId = customerId;
        this.createdAt = createdAt;
        this.orderId = orderId;
    }

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID customerId) { this.customerId = customerId; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID orderId) { this.orderId = orderId; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof OrderKey other)) return false;
        return Objects.equals(customerId, other.customerId)
                && Objects.equals(createdAt, other.createdAt)
                && Objects.equals(orderId, other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(customerId, createdAt, orderId);
    }
}
```

Corresponding entity:

```java
import java.math.BigDecimal;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer")
public class OrderByCustomer {

    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public OrderByCustomer() {}

    public OrderByCustomer(OrderKey key, String status, BigDecimal totalAmount) {
        this.key = key;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public OrderKey getKey() { return key; }
    public void setKey(OrderKey key) { this.key = key; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

In this example:

- `@Table` maps the entity to the CQL table.
- `@PrimaryKeyClass` and `@PrimaryKeyColumn` describe key components and partition/clustering order.
- `@PrimaryKey` attaches the composite key to the entity.
- Java `Instant` corresponds to type `timestamp`, `UUID` to `uuid`, and `BigDecimal` to `decimal`.
- The primary key must reflect **the exact actual schema**; changing annotations does not automatically transform already-stored data.

Implementing complete `equals`/`hashCode` on the key class gives key comparisons in Java clear behavior. In real projects, split classes into separate files and keep mappings consistent with the schema managed via migrations or a separate deployment process.

## 5. Repository: Accessing Data Through an Interface

When CRUD and a few stable queries are needed, `CassandraRepository` helps the business layer avoid repetitive mapping code. Example of declaring a direct CQL query on a repository method:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrdersByCustomerRepository
        extends CassandraRepository<OrderByCustomer, OrderKey> {

    @Query("SELECT customer_id, created_at, order_id, status, total_amount "
         + "FROM orders_by_customer WHERE customer_id = ?0 LIMIT 20")
    List<OrderByCustomer> findRecent(UUID customerId);
}
```

In the service, use dependency injection to call `repository.findRecent(customerId)`. Beyond built-in methods like `save` and `findById`, Spring Data Cassandra can derive queries from method names in supported cases. However, convenient derived method names **do not change Cassandra's querying rules**: efficient access still requires an appropriate partition key, and you should not expect JOINs or arbitrary filtering like relational SQL.

Note: `save` with an existing primary key follows Cassandra's write/upsert semantics; do not assume an `INSERT` operation always fails on a duplicate key. If business logic requires "create only if it does not exist", you must explicitly design a conditional operation, such as `IF NOT EXISTS`, and accept the cost of a lightweight transaction (LWT).

## 6. CassandraTemplate: When Programmatic Query Control Is Needed

`CassandraTemplate` provides lower-level operations than repositories while still leveraging entity mapping. Example:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    private final CassandraTemplate template;

    public OrderReadService(CassandraTemplate template) {
        this.template = template;
    }

    public List<OrderByCustomer> recentOrders(UUID customerId) {
        Query query = Query.query(
                Criteria.where("customer_id").is(customerId)
        ).limit(20);
        return template.select(query, OrderByCustomer.class);
    }
}
```

Here, the `customer_id = ...` condition still routes to **the exact partition**. The template is useful when you need to compose allowed criteria, limit records, or write query logic more complex than a repository interface supports; it does not exempt you from designing the schema properly.

| Access Approach | Suitable When | Things to Watch |
| --- | --- | --- |
| `CassandraRepository` | CRUD, clearly named queries, simple services | Derived queries are still constrained by CQL capabilities |
| `CassandraTemplate` | Need to build queries programmatically and reuse mapping | Control conditions by partition/clustering |
| Direct CQL via driver/session | Need fine-grained tuning or specific CQL features | Manage binding, results, and lower-level abstraction yourself |

You do not have to pick a single approach for the whole project. You can use repositories for common access paths and template/CQL for operations with specialized requirements.

## 7. Connection Configuration in a Spring Boot Application

Example configuration for a **local** Cassandra instance with Spring Boot using the `spring.cassandra` namespace:

```yaml
spring:
  cassandra:
    contact-points: localhost:9042
    local-datacenter: datacenter1
    keyspace-name: shop
    schema-action: NONE
```

The `datacenter1` value must match the actual datacenter name advertised by the cluster; `shop` must exist before accessing it. Configuration properties depend on the Spring Boot version in use: older versions used the `spring.data.cassandra` namespace. Avoid blindly copying configuration across major versions.

A test keyspace on a single node can be created with CQL:

```sql
CREATE KEYSPACE shop
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
```

This is only a **development-environment illustration**. In multi-node/multi-datacenter environments, choose the replication strategy and replication factor according to the actual architecture (typically `NetworkTopologyStrategy`) and test behavior when nodes or networks fail. Schema creation/modification policies should be managed separately from regular read/write flows.

## 8. Partition Key, Clustering Key, and Query Limitations

In Cassandra, key design directly affects data placement, bandwidth, and latency:

| Component | Role | Common Mistake |
| --- | --- | --- |
| Partition key | Selects the partition for query routing | Omitting the partition key condition, causing wide scans or invalid queries |
| Clustering columns | Orders rows **within a partition** | Thinking they automatically provide a global order across the whole table |
| Complete primary key | Uniquely identifies a single row in the table | Choosing a key that causes unintended row overwrites |
| Regular data columns | Hold business values | Using them for arbitrary filtering without a supporting access model |

Suppose a new screen needs to "find all orders with `status = 'PAID'` across all customers over time". The `orders_by_customer` table was not designed for that question. Adding `WHERE status = 'PAID'` or `ALLOW FILTERING` is not the default fix: it can force Cassandra to read large amounts of data and then filter it, making costs unpredictably high. Consider creating a table serving the new query, precomputing results, or using a suitable search/analytics system.

**Avoid oversized or hot partitions.** In the example, a customer with millions of orders could turn `customer_id` into a huge partition; a customer generating disproportionate write volume could create a hotspot. One redesign approach is time bucketing:

```sql
CREATE TABLE orders_by_customer_month (
    customer_id  uuid,
    year_month   text,
    created_at   timestamp,
    order_id     uuid,
    status       text,
    PRIMARY KEY ((customer_id, year_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Now, reading orders for month `2026-11` requires both `customer_id` and `year_month`. To display the 20 newest orders across multiple months, the application must query consecutive buckets in order and stop once enough data is collected. Bucket size must be based on measured data distribution and traffic; **bucketing has no automatic benefit if the read path is not adjusted accordingly**.

## 9. Consistency: Choosing by Business Requirements

Cassandra replicates data across multiple replicas. The **consistency level** of each operation governs the acknowledgment required from replicas before a read/write completes. This enables balancing latency, availability, and the freshness of read data.

For example, in a datacenter with a replication factor of 3:

- `LOCAL_ONE`: the operation typically needs one replica in the local datacenter to respond; it can offer lower latency, but reads risk encountering stale replicas.
- `LOCAL_QUORUM`: requires a majority of local replicas, i.e., 2/3 in the example. When both reads and writes meet quorum across an appropriate overlapping set of replicas, the chance of observing the latest value improves, at the corresponding cost of latency/availability.
- `ALL`: requires all involved replicas to respond; more sensitive to replica failures.

Standard quorum helps strengthen guarantees of observing completed writes under matching assumptions, **but does not turn every sequence of concurrent updates into a strictly serialized transaction**. Cassandra resolves conflicts based on write timestamps; business logic requiring "check-then-write" conditions may need LWT/CAS or an alternative design.

Examples of choosing consistency levels by need:

| Scenario | Consideration |
| --- | --- |
| Activity feeds, view counts | Can tolerate briefly stale data |
| Recently changed order status | Determine how critical it is to immediately read back the written result |
| Reservations, resource locks, concurrent inventory deduction | Do not assume normal read + write is atomic; use an appropriate coordination mechanism |

Do not confuse **replication factor** (configured number of copies) with **consistency level** (number of responses required for an operation to be considered complete). Also review driver settings, timeouts, retries, and behavior under replica failures before making data guarantees.

## 10. Paging and Bounded Queries

When a customer has many orders, do not load the entire partition into memory before paginating. Cassandra supports **paging based on query continuation state** (*paging state*), rather than skipping millions of rows with `OFFSET` as in many SQL systems.

A sensible flow for an order list:

1. Send a query by `customer_id` with an appropriate page size.
2. Retrieve the current result set and the paging state returned by the driver when more pages remain.
3. When the user selects "Load more", resend the compatible query with the next paging state.
4. Stop when there is no paging state left; do not assume a total page count is cheap to precompute.

`LIMIT 20` in CQL limits **the maximum total number of rows returned by the query**, whereas **page size** configures how the driver fetches results in chunks. These two mechanisms serve different purposes. If you want continuous traversal over large page sets, choose appropriate limits and paging methods, and verify support for your Spring Data Cassandra/driver version.

Paging state is a continuation marker tied to the query and session; it is not an independent page number you can jump to arbitrarily. Do not reuse a paging state with a modified query, sort order, or parameter set. If exposed in an external API, treat it as a token that may need protection and expiration.

## 11. Performance and Operations: What Can Slow the System Down?

Spring Data Cassandra reduces application boilerplate **but does not eliminate distributed access costs**. Key areas to watch:

- **Query-driven design**: do search conditions specify the partition, and are queries reading too many partitions or too many rows?
- **Partition distribution**: does partition size grow unbounded, and are there hot partitions compared to the rest?
- **Data volume returned**: select only needed columns, bound result sizes sensibly, and use paging for large datasets.
- **Writes and deletes**: TTLs, deletes, and updates can generate *tombstones*; large numbers of tombstones make reads and compaction expensive.
- **Batches**: batches are not a default tool for speeding up writes; cross-partition batches can add load and do not replace multi-table SQL transactions.
- **LWT and consistency**: conditional writes and stronger consistency generally increase round-trips between replicas; measure latency rather than guessing.
- **Retries and idempotency**: retrying after a timeout can resend a write when the first outcome was unknown. Design keys and writes to be safe to retry where appropriate.
- **Monitoring**: track p95/p99 latency, timeouts, retry counts, connection queues, tombstones, partition sizes, and load distribution across nodes.

Do not assume that **adding a secondary index or `ALLOW FILTERING`** will solve an unmodeled query pattern. Evaluate the index types supported by your Cassandra version, data size/selectivity, and actual workload characteristics.

## 12. When Should and Shouldn't You Choose Spring Data Cassandra?

**Suitable** when the Spring application has well-defined query patterns, requires high write volume distributed across nodes, can organize data around stable partition keys, and accepts the trade-offs of Cassandra's model. Examples: event data, device state, per-user activity, time-ordered audit history, or tenant-organized read tables.

**Consider another technology** if most requirements involve multi-table JOINs, ad-hoc analytical queries, complex relational constraints, or frequent multi-record ACID transactions. Spring Data Cassandra is a good access layer **when Cassandra already fits the data problem**; it is not by itself a reason to migrate from a relational database to Cassandra.

## 13. Feature Implementation Checklist

Before creating repositories or writing CQL, check:

1. **Query pattern**: what parameters will the API accept, which fields are filtered and sorted, and how many rows at most are returned?
2. **Keys**: does the partition key appear in the main query; do the clustering columns produce the required viewing order?
3. **Size**: how large is a partition expected to grow after 1 month or 1 year; is time or tenant bucketing needed?
4. **Consistency**: can business logic tolerate slightly stale reads; are there concurrent writes requiring conditions?
5. **Access API**: is a repository clear enough, or are template/CQL needed to express the query accurately?
6. **Paging**: are row limits and continuation via paging state in place?
7. **Verification**: test against real Cassandra with sufficiently large data; inspect CQL, latency, timeout errors, and behavior under node/replica failures.

### Reasoning Example from Requirement to Design

| Requirement | Design Decision |
| --- | --- |
| "20 most recent orders of customer A" | Partition by `customer_id`, clustering `created_at DESC`, limit results |
| "Open an order by order ID" | Needs a read path by `order_id`, typically a dedicated query table |
| "Customer A has millions of orders" | Measure partition size; consider monthly bucketing |
| "View next page" | Use paging state / driver paging; do not build `OFFSET` |
| "Must not accept duplicate creation requests" | Define an idempotency key or appropriate conditional write mechanism |

## 14. Knowledge Summary

Spring Data Cassandra helps Spring applications access Apache Cassandra through entity mapping, `CassandraRepository`, `CassandraTemplate`, and CQL, reducing boilerplate in the data layer. Its greatest value lies in organizing data access code cleanly and integrating with the Spring ecosystem.

To solve data problems properly, you must still start from **user queries**, design the corresponding **partition key** and **clustering key**, and then select consistency levels, paging strategies, and partition size bounds. An application truly benefits from Cassandra only when the data model, read/write paths, and business guarantees are designed together.
