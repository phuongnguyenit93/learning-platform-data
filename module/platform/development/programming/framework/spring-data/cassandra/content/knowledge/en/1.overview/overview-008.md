# Differences from JPA in Mapping, Relationships, Entity Lifecycle, and Transactions

## Learning Objectives

After completing this lesson, you will be able to:

- Contrast Spring Data JPA's **relational mapping and object-state management** mindset with Spring Data Cassandra's **query-driven table design** mindset.
- Translate JPA entities with relationships into Cassandra tables using partition keys, clustering columns, and intentional data duplication.
- Explain why mutating an object read from Cassandra does not automatically persist changes like JPA's dirty checking mechanism.
- Choose appropriately among regular writes, batches, and lightweight transactions (LWT), and recognize which guarantees Cassandra **does not** provide compared to relational ACID transactions.

This lesson stays within the scope of **SPRING_DATA_CASSANDRA**: accessing Apache Cassandra via Spring Data Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL. When comparing against JPA, always remember that Cassandra is a distributed wide-column database designed to serve known queries and scale across multiple nodes.

## 1. Two Different Mental Models

With **Spring Data JPA**, application modeling usually starts from domain entities such as `Customer`, `Order`, and `OrderItem`. Objects map to relational tables; applications use foreign keys, `JOIN`s, and transactions to combine data and update multiple tables consistently.

With **Spring Data Cassandra**, modeling usually starts from the questions the application must answer: "Find an order by ID", "Fetch a customer's 20 most recent orders", "List orders by status at a branch". Each access pattern may require its own table with an appropriate partition key. Tables may duplicate the same data; the application is responsible for updating those copies.

| Aspect | Spring Data JPA / RDBMS | Spring Data Cassandra |
| --- | --- | --- |
| Design starting point | Entities, normalization, relationships, and constraints | Concrete queries, data distribution, and partition keys |
| Mapping | `@Entity`, `@Id`, `@JoinColumn`, `@ManyToOne`… | `@Table`, `@PrimaryKey`, `@PrimaryKeyClass`, `@PrimaryKeyColumn`… |
| Keys | Primary key; often foreign keys across tables | Partition key and clustering columns; no relational foreign keys |
| Combining data | `JOIN`s, ORM relationships, lazy/eager loading | Read query-designed tables or assemble data in application code |
| Object management | Persistence context; managed/detached states, dirty checking | Maps CQL results to objects; no JPA persistence context |
| Persisting changes | Can flush managed entity changes on commit | Explicit `save`/`insert`/`update` calls or CQL execution |
| Transactions | RDBMS transactions with commit/rollback and DB-level isolation | No multi-statement, multi-table ACID transactions equivalent to JPA |
| Querying and pagination | JPQL/SQL, joins, indexes, commonly offset/limit | CQL by access key; paging state, partition-scoped limits |
| Consistency | Depends on transaction isolation and database | Configurable consistency levels; duplicated data across tables does not auto-sync |

> **Remember:** Both have Java classes called "entities", yet a Cassandra entity **does not** automatically carry the full semantics of a managed JPA entity.

## 2. Entity Mapping: From Business Identity to Query Keys

### 2.1. JPA Example

Suppose a sales system has customers and orders. In a relational model, an order may hold an object reference to a customer:

~~~java
@Entity
@Table(name = "orders")
public class JpaOrder {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private JpaCustomer customer;

    private String status;
    private BigDecimal amount;

    // Constructor, getters, setters...
}
~~~

Here:

- `@ManyToOne` expresses an object relationship. The relational database can enforce a `customer_id` foreign key for integrity if the schema declares that constraint.
- JPA/Hibernate can load `customer` through the association when needed; the application can use `JOIN`s in queries.
- `@Id` primarily identifies a row; key organization does not necessarily dictate all query capabilities.

### 2.2. The Same Problem in Cassandra

Suppose there are two critical queries:

1. Look up an order by `order_id`.
2. View the **20 newest orders** for a `customer_id`.

If you create only a table keyed by `order_id`, the second query will be inefficient because Cassandra cannot freely scan and sort cluster-wide data like an RDBMS. Therefore, create two tables for the two read paths:

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    amount decimal
);

CREATE TABLE orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    amount decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

~~~sql
-- Single partition/row by order ID
SELECT * FROM orders_by_id WHERE order_id = ?;

-- Read the newest orders within one customer's partition
SELECT * FROM orders_by_customer
WHERE customer_id = ?
LIMIT 20;
~~~

`orders_by_id` has partition key `order_id`. In `orders_by_customer`, the **partition key** is `customer_id`, while `created_at` and `order_id` are **clustering columns**. Rows inside the same partition are stored in the declared clustering order, allowing the "customer's newest orders" query to leverage storage ordering directly.

The same order appears in both tables. This is **intentional denormalization**, unlike normalizing tables and joining them in JPA. When an order's status changes, the program must define how to update both places.

> **Performance note:** A partition keyed by a single customer can grow huge if that customer creates extremely high order volumes. In that case, use a composite key like `(customer_id, month_bucket)` and have the application read the required buckets. Choose buckets based on actual load; avoid unbounded partitions.

### 2.3. Java Entities and Composite Keys in Spring Data Cassandra

The ID lookup entity maps straightforwardly:

~~~java
@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("created_at")
    private Instant createdAt;

    @Column("status")
    private String status;

    @Column("amount")
    private BigDecimal amount;

    // Constructor, getters, setters...
}
~~~

For the customer-oriented table, the entity has a **composite primary key**. Spring Data Cassandra uses `@PrimaryKeyClass` and `@PrimaryKeyColumn` to represent key component roles:

~~~java
@PrimaryKeyClass
public class OrderByCustomerKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "created_at",
        ordinal = 1,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING
    )
    private UUID orderId;

    // No-arg constructor, getters, setters, equals(), and hashCode()...
}

@Table("orders_by_customer")
public class OrderByCustomer {

    @PrimaryKey
    private OrderByCustomerKey key;

    @Column("status")
    private String status;

    @Column("amount")
    private BigDecimal amount;

    // Constructor, getters, setters...
}
~~~

*Examples omit `import` statements and boilerplate methods to focus on mapping.* The key class must implement consistent `equals()`/`hashCode()` across key fields. In real applications, verify that clustering orders in annotations match the deployed CQL schema.

Crucial difference: in Cassandra, **partition key selection directly determines where data lives and which queries are served efficiently**. Adding annotations onto an existing JPA class does not solve table design.

### 2.4. Repository, CassandraTemplate, and CQL

Cassandra repositories still expose familiar methods like `findById` and `save`:

~~~java
public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}

public interface OrderByCustomerRepository
        extends CassandraRepository<OrderByCustomer, OrderByCustomerKey> {
}
~~~

For queries needing explicit condition and limit control, use `CassandraTemplate`:

~~~java
// cassandraTemplate is injected via constructor.
Query query = Query.query(
    Criteria.where("customer_id").is(customerId)
).limit(20);

List<OrderByCustomer> orders =
    cassandraTemplate.select(query, OrderByCustomer.class);
~~~

Spring Data Cassandra assists with mapping and query construction, **but does not erase CQL constraints**: access conditions must fit keys and schema. For instance, `WHERE status = 'PAID'` across all of `orders_by_customer` does not magically become efficient via a repository; consider another table per access pattern, a suitable index, or adjusting the requirement.

## 3. Relationships: No JPA-Style JOINs or Cascades

### 3.1. Object References Are Not Data Relationships

In JPA, a model can declare:

~~~java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<JpaOrderItem> items;
~~~

When calling `save` or deleting an order, cascade behavior depends on the mapping and persistence context state. A JPQL query can use `JOIN FETCH` to load related records.

Cassandra **has no foreign keys, relational JOINs, lazy proxy associations, or JPA-style delete/save cascades**. If a Cassandra entity holds a `customerId` field, that is merely a data value; Spring Data does not follow the ID to load `Customer` or automatically delete rows in other tables.

Three common ways to model "related" needs:

| Read Need | Common Design | Trade-off to Manage |
| --- | --- | --- |
| Display a few customer details alongside an order | Store `customer_name`/display fields in the order table | Duplicate data; must update or tolerate sync lag |
| Fetch many line items of one order | `items_by_order` table with partition key `order_id` | Must bound partition size; write/delete in a separate table |
| Look up both customer → order and order → customer | Two tables keyed for the two query paths | Multi-table writes, partial failures, and reconciliation |

Avoid putting an **entire** unbounded relationship list into a collection column inside one Cassandra row. Collections suit small, clearly bounded data; an unbounded one-to-many relationship easily produces oversized rows/partitions and high update costs.

### 3.2. Write Flow When One Object Has Multiple Representations

Example of an order-creation service serving both queries above:

~~~mermaid
flowchart TD
    A["Receive create-order request + orderId"] --> B["Validate business rules and idempotency"]
    B --> C["Write orders_by_id"]
    C --> D["Write orders_by_customer"]
    D --> E["Confirm result to application"]
    C --> F["If a step fails: record for retry/reconciliation"]
    D --> F
~~~

The diagram depicts **two logical write operations**, not one ACID transaction. If writing the first table succeeds and the second fails, data can temporarily diverge. Choose a mitigation matching business needs: compensating writes with retries and idempotency keys, event processing, queues, and reconciliation jobs. When designing write flows, explicitly document which table is the source of truth per business flow and how much synchronization lag readers tolerate.

Even where batch or LWT can help, you must still understand the transaction limits covered next.

## 4. Entity Lifecycle: Managed and Detached Differ Completely from Cassandra Objects

### 4.1. JPA Has a Persistence Context and Dirty Checking

A typical JPA transaction:

~~~java
@Transactional
public void markPaid(UUID orderId) {
    JpaOrder order = entityManager.find(JpaOrder.class, orderId);
    order.setStatus("PAID");
    // The object is managed: JPA detects changes
    // and flushes to the DB when appropriate, usually before/at commit.
}
~~~

Within a persistence context, JPA tracks managed entities. Entities transition across transient, managed, detached, and removed states. Hibernate typically emits an `UPDATE` SQL statement on flush if it detects dirty fields, even without calling `save()` again.

This relies on the transaction and entity state: modifying a **detached** object outside a persistence context does not automatically update the database.

### 4.2. Cassandra Does Not Have JPA-Style Dirty Checking

With a Cassandra repository:

~~~java
public void markPaid(UUID orderId) {
    OrderById order = orderByIdRepository.findById(orderId)
        .orElseThrow();

    order.setStatus("PAID");

    // Must issue an explicit write command.
    orderByIdRepository.save(order);

    // If the system also maintains orders_by_customer:
    // update that representation using the designed sync strategy.
}
~~~

Calling `order.setStatus(...)` only mutates the in-memory object. Spring Data Cassandra **does not maintain a persistence context to detect and auto-flush changes** later. Calling `save()` explicitly sends a write operation based on mapping and keys; many Cassandra writes carry **upsert** semantics. Do not assume `save()` fails if a row does not exist or protects against concurrent writes automatically.

Other common points of confusion:

- **Callbacks:** JPA has `@PrePersist`/`@PostLoad` and lifecycle listeners. Spring Data Cassandra has its own entity callbacks/events, such as `BeforeConvertCallback` and `BeforeSaveCallback`; do not assume they are equivalent.
- **Primary keys:** Cassandra requires full key components to address the exact row. "Modifying" a primary-key field effectively addresses a different row; changing a logical key requires creating the new row and deleting the old one.
- **Lazy loading:** Fetching a Cassandra entity does not trigger proxies to load related entities. The application must query explicitly.
- **Auditing/versioning:** Metadata support or optimistic locking features must be configured and understood with Cassandra semantics; full JPA lifecycle behavior is not present simply because Spring Data annotations are shared.

### 4.3. Deletes Do Not Cascade Across Tables Either

In JPA, you can declare `CascadeType.REMOVE` or `orphanRemoval = true` on eligible relationships. Cassandra does not automatically delete copies in `orders_by_customer` when `orders_by_id` is deleted. Each table needs its own deletion/TTL strategy.

Deletes in Cassandra also generate **tombstones**, cleaned up during compaction. Bulk deletes, heavy TTL expiration, or frequent write/delete churn can put pressure on reads; therefore, delete behavior should never be copied mechanically from a JPA design.

## 5. Transactions: How Do @Transactional, Batches, and LWT Differ?

### 5.1. @Transactional Does Not Turn Cassandra Into an RDBMS

With JPA and a relational transaction manager, the following can execute in a single DB transaction:

~~~java
@Transactional
public void payAndReserve(UUID orderId) {
    // UPDATE orders
    // UPDATE inventory
    // On an eligible error, the transaction can roll back both.
}
~~~

With Cassandra, placing `@Transactional` on a method containing two `repository.save(...)` calls **does not create** an ACID transaction that rolls back both writes across tables/partitions. Spring Data Cassandra does not provide a JPA-like persistence-context transaction. If the application also has a JPA transaction manager, that annotation may coordinate the RDBMS work **without pulling Cassandra statements into the same commit/rollback**.

Once a Cassandra write has been accepted by the cluster, throwing an exception afterward does not undo already-written data.

### 5.2. Distinguishing Write Mechanisms

| Mechanism | Primary Guarantee | What Not to Assume |
| --- | --- | --- |
| Single-row CQL write | Mutations on a single row are atomic at the row level | Not a transaction across rows or tables |
| Same-partition CQL batch | Groups mutations; often efficient for data in the same partition | No full RDBMS-style isolation or rollback |
| Multi-partition logged batch | Batchlog helps ensure all mutations in the batch eventually apply on recovery | Does not guarantee atomic visibility to readers; adds overhead, not a bulk-write speedup tool |
| Lightweight transaction (LWT) with `IF` | Conditional compare-and-set to handle contention on target data | Does not replace general multi-table/multi-partition transactions |
| Consistency levels like `LOCAL_QUORUM` | Governs how many replicas must respond per read/write | Does not add rollback, foreign keys, or cross-table isolation |

Cassandra provides appropriate atomicity for specific operations, **but does not offer a full-rollback "unit of work" like a JPA transaction**. In particular, a logged batch ensures mutations are eventually applied; it is not a lock preventing readers from seeing intermediate states.

### 5.3. LWT Example to Prevent Unconditional Overwrites

When you must guarantee an `order_id` is created only once, use a conditional statement:

~~~sql
INSERT INTO orders_by_id (
    order_id, customer_id, created_at, status, amount
) VALUES (?, ?, ?, 'NEW', ?)
IF NOT EXISTS;
~~~

Or transition state only while a condition still holds:

~~~sql
UPDATE orders_by_id
SET status = 'PAID'
WHERE order_id = ?
IF status = 'NEW';
~~~

The application must inspect the conditional result (such as the `[applied]` flag at the CQL/driver level) before reporting success. LWT uses a consensus protocol, incurring higher latency/throughput cost than regular writes; use it only when contention coordination is genuinely needed. An LWT on `orders_by_id` does not automatically update `orders_by_customer` atomically.

### 5.4. Replica Consistency vs. Business Consistency

In Cassandra, **consistency level** governs replica acknowledgment requirements for a single read/write operation. Choosing an appropriate level, such as `LOCAL_QUORUM` in a multi-replica setup, improves read freshness reliability while affecting latency and availability. It **does not** automatically keep two application tables holding the same `order_id` synchronized.

Separate two questions:

1. **Replica consistency:** How many replicas does one read/write on **a single logical record** wait for?
2. **Business consistency:** When an order transitions from `NEW` to `PAID`, how soon do both `orders_by_id` and `orders_by_customer` reflect the same state?

The second question requires application-level write orchestration, retries, idempotency, and reconciliation. Increasing consistency level alone cannot solve it.

## 6. Impact on Queries, Paging, and Performance

In JPA, applications are used to a repository filtering by arbitrary fields, adding `JOIN`s, and using offset-based `PageRequest`. In Cassandra, queries are only efficient when predicates align with the key model or an indexing mechanism specifically designed, load-tested, and cost-accepted.

For this example:

- `WHERE order_id = ?` uses `orders_by_id`.
- `WHERE customer_id = ? LIMIT 20` uses `orders_by_customer`.
- `WHERE status = 'PAID'` cluster-wide has no good access path yet: define the practical query scope (by branch, date, status, etc.), then design a table with an appropriate partition key.
- `ALLOW FILTERING` is not the default fix for a schema that does not fit the query; it can cause expensive data scans.
- Cassandra pagination relies on **paging state** provided by CQL/driver; it does not support jumping to deep pages via SQL-style `OFFSET`. Do not assume `Page`, total counts, or full-table `COUNT(*)` are cheap.

An application serving customer order lists should bound page sizes and adopt an API-appropriate strategy for storing/passing paging state. For very long lists, monitor partition sizes, tombstone counts, load distribution across partition keys, read durations, and retry rates.

## 7. Migration Scenario: Leaving JPA Is More Than Swapping Annotations

Suppose an existing application does this:

~~~java
@Transactional
public void payOrder(UUID orderId) {
    JpaOrder order = jpaOrderRepository.findById(orderId)
        .orElseThrow();
    order.setStatus("PAID");
    order.getCustomer().increaseLoyaltyPoints(10);
    // JPA dirty checking + relational database transaction.
}
~~~

You cannot mechanically port this to Cassandra by swapping `@Entity` for `@Table` and `JpaRepository` for `CassandraRepository`: the system would lose automatic association loading, dirty checking, cascades, and relational atomic commits.

Proper analysis starts from business requirements:

1. **List supported queries.** Who reads orders by ID, by customer, by day? Do we need to query customer loyalty points by ID?
2. **Design tables per access pattern.** Decide partition keys, clustering, partition size limits, and which data must be duplicated.
3. **Identify business invariants.** Must order status transition strictly `NEW → PAID`? Are duplicate payment requests allowed?
4. **Choose coordination mechanisms.** Use LWT for conditional row writes; use idempotent retries and reconciliation across tables; if an ACID transaction spanning both order update and loyalty points is strictly required, consider keeping that part in a transactional store or redesigning the workflow for eventual consistency.
5. **Measure and load-test.** Verify CQL queries hit exact keys, pagination works, data avoids hotspots, and failure modes are handled when any write step fails.

For example, if a payment request updates an order and adds points across two Cassandra tables, you need a unique request ID and a way to detect "already processed" so retries do not double-credit points. Simply calling `save` twice in one method does not provide that guarantee.

## 8. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "A Cassandra entity is just like a JPA entity." | Similar as a mapping class; differs in keys, relationships, state, and lifecycle. |
| "Adding `@ManyToOne` makes Cassandra auto-JOIN." | Cassandra does not support ORM relationships like that; design read paths explicitly. |
| "Mutating an object auto-flushes." | Must issue explicit write calls or CQL statements. |
| "`save()` is an update that checks row existence." | Many Cassandra operations are upserts; existence/conditional checks require explicit handling. |
| "`@Transactional` rolls back multiple Cassandra statements." | No multi-table Cassandra ACID transactions equivalent to JPA. |
| "Logged batch equals a SQL transaction." | Batches have specific purposes and limits; they lack RDBMS isolation/rollback. |
| "Using `LOCAL_QUORUM` keeps duplicated tables always in sync." | Consistency levels govern replicas per operation, not application-level data copies. |
| "Missing an index? Just use `ALLOW FILTERING`." | Revisit access patterns and partition design first. |

## 9. Self-Check

**Question 1.** A page needs the 20 newest orders for a customer. Only `orders_by_id` keyed by `order_id` exists. Should you add a `findByCustomerId` repository method and expect Cassandra to optimize it automatically?

*Hint:* No. You need a table or access path designed around `customer_id`, with clustering for chronological ordering and bounded partition size.

**Question 2.** Inside a method, code loads `OrderById`, calls `setStatus("PAID")`, and returns without calling `save()`. Does the database change?

*Hint:* There is no JPA-style dirty checking; changes remain only in the Java object unless an explicit write occurs elsewhere.

**Question 3.** After successfully writing `orders_by_id`, writing `orders_by_customer` fails. Does adding `@Transactional` completely solve this?

*Hint:* No. You need idempotent retries, reconciliation mechanisms, and acceptable consistency semantics; evaluate business transaction boundaries.

**Question 4.** Two requests concurrently try to transition status from `NEW` to `PAID`. How do you prevent both from treating their operation as "the successful transition" on a single row?

*Hint:* Use a CQL conditional update `IF status = 'NEW'` (LWT), check `[applied]`, and evaluate contention overhead.

**Question 5.** Why can `SELECT ... WHERE customer_id = ? LIMIT 20` be efficient on `orders_by_customer`, whereas `SELECT ... WHERE status = 'PAID'` is not necessarily efficient?

*Hint:* The first query specifies the partition key and leverages clustering; the second does not specify a matching partition key.

## Conclusion

Spring Data Cassandra supports Spring Data-style entities, repositories, and templates, **but does not inherit JPA's guarantees**. When using Cassandra, the priority questions are: "Which keys will the application query this data by, how is the data distributed, and how will copies of the same information stay synchronized?". Answering these questions before writing annotations prevents hard-to-query schemas, oversized partitions, inconsistent updates, and false transaction assumptions.
