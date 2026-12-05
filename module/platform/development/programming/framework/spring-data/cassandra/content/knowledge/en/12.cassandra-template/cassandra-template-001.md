# CassandraTemplate and the CassandraOperations Interface

In **Spring Data Cassandra**, `CassandraTemplate` provides a way to work with Apache Cassandra in Java without manually writing the entire `Row`-to-entity mapping step. Instead of relying solely on the built-in methods of `CassandraRepository`, an application can use the template to build CQL queries for specific conditions, insert/update/delete entities, check data existence, and coordinate operations that require explicit control over the access path.

The core foundation of this lesson is distinguishing **`CassandraOperations` — the interface defining the operations contract** — from **`CassandraTemplate` — the class implementing that contract**. Choosing a template or a repository does not change Cassandra's distributed architecture: you must still design tables around queries, choose partition keys, follow clustering key rules, and manage consistency, paging, and performance.

This lesson belongs to the **CassandraTemplate** chapter of the `SPRING_DATA_CASSANDRA` module. The Java examples use package names common in modern Spring Data Cassandra releases (especially 4.x) and do not assume they were executed against a specific project version. When applying them, check the API signatures in your resolved dependency.

## 1. CassandraOperations and CassandraTemplate: Different Roles

`CassandraOperations` is an **interface** describing high-level data operations based on object mapping, such as reading entities, inserting/updating/deleting, and executing queries. `CassandraTemplate` is the commonly used **synchronous (imperative) implementation** of this interface. Both reside in the `org.springframework.data.cassandra.core` package.

| Component | Role | When to choose |
|---|---|---|
| `CassandraOperations` | Contract for Cassandra operations at the entity/query level | Dependency type in services, easy to swap implementations or test |
| `CassandraTemplate` | Synchronous implementation class of `CassandraOperations` | Use directly when implementation-specific APIs/details are needed |
| `CassandraRepository<T, ID>` | Repository abstraction for entities, CRUD operations, and declarative query methods | Repetitive CRUD, simple and stable queries |
| `CqlOperations` | Lower-level CQL API working with statements and rows | When you want control over CQL/row mapping for a specific purpose |
| `CqlSession` (Java Driver) | Session managing connections/topology and executing statements | Prepared statements, driver options, codecs/paging, or specialized CQL paths |
| `ReactiveCassandraOperations` / `ReactiveCassandraTemplate` | **Reactive** API branch | Applications using a reactive stack instead of imperative calls |

**`CassandraTemplate` is not a Cassandra server or a physical connection.** It relies on configured components to interact with the driver, execute statements, and convert data. An application can use repositories and templates simultaneously on **the same session/keyspace**.

High-level diagram:

```mermaid
flowchart TD
    A["Business Service"] --> B["CassandraRepository"]
    A --> C["CassandraOperations (interface)"]
    C --> D["CassandraTemplate (implementation)"]
    B --> E["Spring Data Cassandra mapping/query infrastructure"]
    D --> E
    E --> F["Java Driver: CqlSession"]
    F --> G["Cassandra Coordinator / Replicas"]
    A -. "When lower-level control is needed" .-> F
```

The diagram illustrates relationships at a conceptual level. Internal details of the repository factory or template depend on the Spring Data version and application configuration; do not treat the diagram as exact bean names guaranteed to appear identically in every release.

## 2. Why Should a Service Depend on an Interface?

A common design principle is to **depend on the contract, not on the implementation**, unless implementation-specific features are required.

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {

    private final CassandraOperations operations;

    public OrderLookupService(CassandraOperations operations) {
        this.operations = operations;
    }

    public Optional<OrderById> findById(UUID orderId) {
        return Optional.ofNullable(
            operations.selectOneById(orderId, OrderById.class)
        );
    }

    public void save(OrderById order) {
        operations.insert(order);
    }
}
```

In this example, the service **does not need to know how `CassandraTemplate` is instantiated**. When using an appropriate Spring Boot Spring Data Cassandra configuration, the infrastructure creates or provides a bean implementing `CassandraOperations`; dependency injection passes that implementation into the constructor. If the application has multiple sessions/templates, you must explicitly specify which bean to inject, such as via qualifiers or separate configuration.

You can inject `CassandraTemplate` directly when you need an API specific to that class, but using the interface is a sensible starting point for most business services.

**A difference from JPA:** returned objects are not considered entities "managed and dirty-checked" as in a Hibernate persistence context. Modifying a field on a Java object does not automatically generate CQL statements; write operations must be invoked explicitly.

## 3. Designing a CQL Example Based on Query Patterns

Suppose a service has two query patterns:

- **Q1:** view the details of an order by `order_id`.
- **Q2:** retrieve the 20 most recent orders for a customer in a given month.

If there is only an `orders_by_id` table, reading all orders for a customer by month will not have a suitable partition access path. Because Cassandra favors *query-driven design*, we use two tables:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    placed_at timestamp,
    state text,
    total_minor bigint
);

CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    placed_at timestamp,
    order_id uuid,
    state text,
    total_minor bigint,
    PRIMARY KEY ((customer_id, bucket_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id DESC);
```

In Q1, `order_id` is a single partition key. In Q2, `(customer_id, bucket_month)` is a **composite partition key**; `placed_at` and `order_id` are **clustering columns**. `bucket_month` is defined by the application as the first day of the month in a consistent business time zone.

Queries matching the design:

```sql
-- Q1: single partition by ID
SELECT *
FROM orders_by_id
WHERE order_id = ?;

-- Q2: single partition by customer and month
SELECT order_id, placed_at, state, total_minor
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
LIMIT 20;
```

Do not use `ALLOW FILTERING` to turn `orders_by_id` into a lookup table for listing by customer. Data across the two tables may be intentionally duplicated; **the template does not automatically synchronize two projections** when you write an entity to only one table.

In a real environment, the keyspace and replication factor must be configured beforehand, such as `NetworkTopologyStrategy` per datacenter. The `CREATE TABLE` statements above assume the session has selected the appropriate keyspace.

## 4. Mapping a Table to a Java Entity

For `CassandraTemplate` to read rows from `orders_by_id` into objects, Spring Data needs mapping metadata.

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("placed_at")
    private Instant placedAt;

    @Column("state")
    private String state;

    @Column("total_minor")
    private Long totalMinor;

    public OrderById() {}

    public OrderById(
            UUID orderId,
            UUID customerId,
            Instant placedAt,
            String state,
            Long totalMinor) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.placedAt = placedAt;
        this.state = state;
        this.totalMinor = totalMinor;
    }

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID orderId) { this.orderId = orderId; }

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID customerId) { this.customerId = customerId; }

    public Instant getPlacedAt() { return placedAt; }
    public void setPlacedAt(Instant placedAt) { this.placedAt = placedAt; }

    public String getState() { return state; }
    public void setState(String state) { this.state = state; }

    public Long getTotalMinor() { return totalMinor; }
    public void setTotalMinor(Long totalMinor) { this.totalMinor = totalMinor; }
}
```

This class serves as the example in this lesson. The annotations have the following roles:

| Annotation | Purpose |
|---|---|
| `@Table("orders_by_id")` | Binds the entity to the CQL table |
| `@PrimaryKey("order_id")` | Identifies the single primary key of the table |
| `@Column("customer_id")` | Maps the Java property name to the CQL column |
| `@Column("placed_at")` | Maps `Instant` to CQL `timestamp` via converter/driver |
| `@Column("total_minor")` | Monetary amount in minor units stored as `bigint`; avoids floating-point precision errors |

Use `Long` instead of `long` if the domain allows an absent/nullable value; if the business rules require a total amount, validate it before writing. The Java object, CQL types, and codecs/converters must be consistent.

For the Q2 table, you can use `@PrimaryKeyClass` and `@PrimaryKeyColumn` to map the composite key, or an entity structure compatible with your Spring Data version. Condensed example:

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

    @PrimaryKeyColumn(name = "placed_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant placedAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID orderId;

    // Add constructor, getters/setters, and equals/hashCode.
}
```

Entity for the projection:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private CustomerMonthOrderKey key;

    @Column("state")
    private String state;

    @Column("total_minor")
    private Long totalMinor;

    // Add constructor and getters/setters.
}
```

When the application needs Q2, `customerId` and `bucketMonth` in the key class locate the partition; `placedAt` and `orderId` identify each row within it. **Do not** use only `UUID orderId` as the repository ID if the CQL primary key is a composite key. Place Java classes in separate files; the key class needs consistent `equals/hashCode`.

## 5. Spring Boot Configuration and Template Lifecycle

In Spring Boot 3.x with the corresponding Cassandra starter, properties typically take this form:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: shop_dev
    schema-action: NONE
```

The names `shop_dev`, `dc1`, and the IP are **examples**, not an active environment configuration. `local-datacenter` must match Cassandra's DC; the keyspace must contain the required schema. `schema-action: NONE` is a safe choice when the schema is created by CQL migrations and existing data must be preserved.

In older Spring Boot releases, you may encounter the `spring.data.cassandra.*` prefix. When using an actual dependency, check the property metadata for the Boot version you are running; do not copy configuration between releases without checking.

Components typically involved:

```mermaid
flowchart TD
    A["Spring Boot configuration"] --> B["CqlSession / session factory"]
    B --> C["MappingCassandraConverter"]
    B --> D["CassandraTemplate"]
    C --> D
    D --> E["CassandraOperations bean"]
    E --> F["Application service"]
```

The diagram illustrates **configuration and injection roles** and does not reflect every constructor dependency or bean name in every version. If an application has multiple keyspaces, sessions, or custom templates, clearly identify which bean belongs to which schema to avoid accidentally writing to the wrong keyspace.

Default configuration does not mean Spring automatically creates the keyspace for every project. Do not enable `RECREATE` or `RECREATE_DROP_UNUSED` on a keyspace containing data just to test the template: these modes can **drop tables and delete data**.

## 6. Basic Read and Write Operations via CassandraOperations

Some commonly used methods of the interface:

| Need | Conceptual API Example | Notes |
|---|---|---|
| Read by ID | `selectOneById(id, Entity.class)` | ID must represent the entire primary key |
| Read by query | `select(query, Entity.class)` | Query needs proper partition/clustering keys |
| Read a single result | `selectOne(query, Entity.class)` | Does not guarantee a single row if schema/query design is wrong |
| Insert entity | `insert(entity)` | Does not automatically sync other projection tables |
| Update entity | `update(entity)` | CQL update follows Cassandra timestamp/upsert semantics |
| Delete entity | `delete(entity)` | Creates deletion markers/tombstones per Cassandra mechanics |
| Check existence | `exists(query, Entity.class)` | Needs a query with deterministic keys to avoid scans |
| Count | `count(query, Entity.class)` | Must consider cost; not a free aggregation across the cluster |

Exact names, overloads, and return types may vary by Spring Data Cassandra version. The runnable examples below focus on common APIs; check the signatures in your resolved dependency, especially if you want to receive metadata or configure per-statement options.

### 6.1. Insert and Read by Primary Key

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraOperations;

UUID orderId = UUID.randomUUID();
UUID customerId = UUID.randomUUID();

OrderById order = new OrderById(
    orderId,
    customerId,
    Instant.parse("2026-11-25T09:30:00Z"),
    "NEW",
    125000L
);

operations.insert(order);

OrderById loaded =
    operations.selectOneById(orderId, OrderById.class);
```

Here `operations` is an injected `CassandraOperations`. When turning the example into real code, place the snippet inside a service/method with proper variable declarations and Cassandra connectivity.

Reading by `orderId` is valid because the `orders_by_id` table uses it directly as the partition key. When no row is found, `selectOneById` may return `null` (depending on overload/contract), so the business layer should represent missing data explicitly, such as with `Optional.ofNullable(...)`.

### 6.2. Reading with Query and Criteria

Spring Data provides `Query` and `Criteria` to express query conditions in Java:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

UUID id = orderId;

Query query = Query.query(
    Criteria.where("order_id").is(id)
);

OrderById selected =
    operations.selectOne(query, OrderById.class);
```

This is a balanced middle ground: the application does not concatenate raw CQL strings, yet the condition `order_id = ?` remains **clearly visible**. Spring Data builds the CQL and maps the results using metadata. When conditions become dynamic, you can build `Query` incrementally using the API of your version, while never omitting required partition key components.

For the Q2 table, the proper CQL pattern remains:

```sql
SELECT order_id, placed_at, state, total_minor
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
LIMIT 20;
```

To build a `Query` for Q2, every condition must supply both `customer_id` **and** `bucket_month`. Passing only `customer_id` is not a complete single-partition query, because `bucket_month` is the second component of the partition key. Do not expect the template to choose buckets or paginate across multiple partitions on the application's behalf.

### 6.3. Update and Delete

```java
// Example: the entity to update has already been read.
loaded.setState("PAID");
operations.update(loaded);

// Delete that same entity when business logic requires it.
operations.delete(loaded);
```

In Cassandra, `INSERT` and `UPDATE` generally have **upsert** semantics for the same primary key, unlike the expectation in many relational systems that "UPDATE succeeds only if the row already exists." A conditional write, such as `IF state = 'NEW'`, requires the appropriate CQL/LWT mechanism; it does not happen automatically just by calling `update(entity)`.

Deleting data does not immediately free SSTable disk space: Cassandra uses **tombstones**, and reclaiming space depends on compaction and safety conditions related to replication/repair.

## 7. Insert or Update: Do Not Apply a JPA Mindset

CassandraTemplate provides an API that generates CQL; **it has no persistence context/dirty-checking model like a JPA EntityManager**.

| Topic | Common JPA Mindset | Spring Data Cassandra |
|---|---|---|
| Java entity state | May be managed inside a persistence context | Plain object; persisted via explicit calls |
| Insert/update | May depend on managed/new entity state | CQL operation per API; Cassandra has upsert semantics |
| `flush()` | Pushes SQL from the persistence context | Cassandra flushes memtables to SSTables on its own, not equivalent to JPA flush |
| Transactions | Often has ACID transactions across multiple rows/tables | No default multi-table/multi-partition relational transactions |
| Joins | Has SQL JOINs in the database | Tables designed around query patterns; data may be denormalized |
| Primary keys | May be DB-generated via sequence/identity | Cassandra usually receives application-generated keys |
| Concurrency control | Has ORM locking and versioning mechanisms | Requires understanding timestamps, consistency, and LWT for conditional writes |

For example, if two requests update an order's state concurrently, writing `PAID` or `CANCELLED` is not automatically locked by CassandraTemplate in a transaction. Business design must answer: which state transitions are valid, how to detect duplicate writes, whether retries are idempotent, and when LWT is needed despite its higher consensus cost.

In addition, whole-entity operations may treat null fields differently from partial-column updates. Inspect the generated CQL and the `null`/unset rules for your mapping version if you want to **preserve fields that were not provided**. For partial column updates, use the appropriate query/update API or a prepared statement instead of assuming saving a partially populated entity is safe.

## 8. CassandraTemplate or CassandraRepository?

Both rely on mapping metadata, but they serve different code organization styles.

### Repository: When Queries Are Stable and Simple

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
```

Methods such as `findById`, `save`, and `deleteById` are convenient for repetitive CRUD operations. Repositories also support query methods and `@Query` in applicable versions.

### CassandraOperations: When Flexible Queries/Operation Flows Are Needed

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class OrderReadService {
    private final CassandraOperations operations;

    public OrderReadService(CassandraOperations operations) {
        this.operations = operations;
    }

    public OrderById lookup(UUID orderId) {
        Query query = Query.query(
            Criteria.where("order_id").is(orderId)
        );
        return operations.selectOne(query, OrderById.class);
    }
}
```

This approach makes sense when a service builds conditions from controlled inputs, coordinates multiple queries, or wants to keep read logic in a service layer without creating too many repository methods.

**There is no rule that "template is always faster than repository."** If both approaches produce equivalent CQL with the same driver/session/CL, the largest costs still lie in **which partitions are read, network hops, replicas, SSTables/tombstones, and result size**. Choose the API for clarity and control, then measure performance with realistic workloads.

## 9. CassandraOperations, CqlOperations, and CqlSession: Three Abstraction Levels

Sometimes an application needs a specialized CQL statement or a driver feature not conveniently expressed via the mapping API. In those cases, understand the boundaries:

```text
Business code
  ├─ CassandraRepository         CRUD + query methods
  ├─ CassandraOperations         Mapped entity/query operations
  │     └─ CassandraTemplate     Common implementation
  ├─ CqlOperations               CQL operations, less entity mapping
  └─ CqlSession                  Driver: statements, metadata, paging, codecs
```

**CqlOperations** can be convenient for manual CQL, callbacks, and custom row mapping when needed. **CqlSession** gives direct access to driver primitives such as `PreparedStatement`, `BoundStatement`, `SimpleStatement`, and session metadata.

Example using `CqlSession` (without a mapper) for Q1:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public class RawOrderLookup {
    private final CqlSession session;
    private final PreparedStatement findById;

    public RawOrderLookup(CqlSession session) {
        this.session = session;
        this.findById = session.prepare(
            "SELECT order_id, customer_id, placed_at, state, total_minor " +
            "FROM orders_by_id WHERE order_id = ?"
        );
    }

    public String findState(UUID id) {
        Row row = session.execute(findById.bind(id)).one();
        return row == null ? null : row.getString("state");
    }
}
```

This path requires manually managing mapping, nulls, column names, and column selection. It is useful if you need a specific driver feature or only read a single small column, though it increases boilerplate and risks coupling CQL logic into the service.

**Do not create a new session per request.** The driver manages connections, topology, and prepared statement metadata; reuse a properly configured and lifecycle-managed session. In Spring Boot, inject the application's managed session and avoid creating a second session with different contact points, keyspaces, or codec registries without a clear reason.

## 10. Querying by Partition Key Remains the First Requirement

The template is a convenience layer, not an optimizer that can "fix" a Cassandra schema.

Suppose a screen needs to fetch all orders in the `PAID` state across the entire system. The `orders_by_id` table is organized only by `order_id`. A query like:

```sql
SELECT *
FROM orders_by_id
WHERE state = 'PAID'
ALLOW FILTERING;
```

can force Cassandra to filter large amounts of data and incur rapidly growing costs as row counts increase. Calling `CassandraOperations.select(query, ...)` does not turn that situation into an efficient access path. For important queries, design an additional table tailored to the access pattern — for example, partitioned by **state + time bucket + shard** — along with a projection write/sync flow.

On `orders_by_customer_month`, `placed_at` is useful for range queries only when **both `customer_id` and `bucket_month`** are already known. The clustering prefix rule still applies: with multiple clustering columns, leading columns generally require equality constraints before applying range filters to subsequent ones.

Decisions to review before writing a template query:

1. **Partition key:** do the input conditions identify a single partition or multiple partitions?
2. **Clustering key:** do the ordering and range conditions match the schema?
3. **Partition size:** is day/month bucketing needed to avoid oversized partitions?
4. **Rows/page:** does the query have appropriate limits and paging?
5. **Consistency:** do RF/CL match the SLA and risks when a replica is unavailable?
6. **Load and tombstones:** could the query be slowed by heavy TTLs/deletes, compaction, or hot partitions?

## 11. Paging: LIMIT Is Not the Whole Story

Cassandra supports **paging state** at the driver level. Pages of data are fetched based on query state, unlike incremental `OFFSET` in relational SQL.

For Q2:

```sql
SELECT order_id, placed_at, state, total_minor
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?;
```

If there are tens of thousands of orders in a single partition, do not load all of them into a single `List` during a web request. Configure an appropriate page size and obtain/pass the next-page cursor using the Spring Data/driver mechanism in use.

Example with the Java Driver showing the difference between page size and LIMIT:

```java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT order_id, placed_at, state, total_minor " +
        "FROM orders_by_customer_month " +
        "WHERE customer_id = ? AND bucket_month = ?")
    .addPositionalValues(customerId, bucketMonth)
    .setPageSize(50)
    .build();
```

`setPageSize(50)` sets the fetch page size, **not the total row count of the entire query**. `LIMIT 50` caps the total number of rows returned by CQL. If accessing paging via the template, check the API of your specific Spring Data Cassandra version; do not assume every `select` overload exposes paging state the same way as the Java Driver.

Paging state is **opaque** and bound to the statement/parameter context; it does not automatically become "page number 7." When crossing into another month, `bucket_month` is a different partition key, so you must execute a separate query and manage state/result merging in the application. Under concurrent updates, do not assume pages form an immutable snapshot.

## 12. Consistency Level, Timeout, and Retry When Using the Template

`CassandraOperations` handles mapped entity operations, while **consistency level** determines how many replicas must acknowledge each request. Configuring the number of contact points does not directly set CL or replication factor.

Example with keyspace RF=3 in a single DC:

| CL | Illustrative Write Requirement | When One Replica Is Down |
|---|---|---|
| `LOCAL_ONE` | Needs one local replica acknowledgment | Can usually still write if a live replica remains |
| `LOCAL_QUORUM` | Needs a majority: two out of three | Can write if two suitable replicas remain |
| `ALL` | Needs all three | Cannot complete when a required replica is missing |

Actual numbers depend on **RF, topology, and live replica state**. A successful return from `operations.insert(order)` does not guarantee data has already been flushed to SSTables; each replica first writes to the commit log/memtable according to configured durability settings.

Depending on the version, Spring Data Cassandra offers options for insert/update/delete/query; the Java Driver also allows setting consistency and timeout per statement. What matters is verifying the **actual statement** and driver defaults rather than assuming the template always uses a fixed CL.

**A timeout does not mean the write definitely did not happen:** the coordinator or some replicas may have received the mutation before the client timed out. If a retry generates a new `order_id` each time, the application can create duplicate business records. Use a stable ID tied to the business request, controlled retries, and LWT or idempotency rules when needed.

Writes to two denormalized tables **do not automatically become a multi-table transaction** simply by using the same CassandraTemplate. You need an explicit projection sync flow and handling for partial write failures.

## 13. Error Handling and Observability

When using the template through Spring, query errors may be translated into exceptions in the **Spring `DataAccessException`** hierarchy; the direct `CqlSession` path throws driver exceptions. Check the exact exception types for your version.

| Symptom | Causes Worth Checking | Remediation |
|---|---|---|
| Cannot connect on startup | Contact points, `local-datacenter`, auth/TLS, keyspace | Check driver startup logs, topology, and network |
| `selectOneById` always empty | Wrong ID, different keyspace/table, data does not exist | Verify primary key and CQL using the same session |
| Query rejected by Cassandra | Missing partition key, invalid clustering prefix filter, schema mismatch | Fix schema/query; do not abuse `ALLOW FILTERING` |
| Entity fields wrong or null | `@Column` annotation, converter, Java/CQL type mismatch | Inspect mapping metadata and raw row values |
| WriteTimeout/ReadTimeout | Slow replica, high CL, network, or compaction | Check latency, topology, resources, and retry policy |
| Status search on `by_id` table very slow | Query not using partition key | Design a read table matching the access pattern |
| Reading many rows causes OOM | Template fetching all results without paging | Query by bucket and enforce page size |
| Disk usage unchanged after `delete` | Tombstones and compaction have not reclaimed space yet | Check TTL, tombstones, repair, and compaction |
| Wrote one table, other screen unchanged | Other projection has not been updated | Implement multi-table update flow and reconciliation |

You can combine Spring Data logging, driver metrics, Cassandra tracing, node metrics, and direct CQL inspection to distinguish **mapping-layer errors** from **distributed data-model issues**. Avoid enabling logs containing sensitive payloads or user-identifying bind parameters in production.

## 14. A Lab from Schema to CassandraOperations

Practice on a dedicated test Cassandra instance; do not modify production schemas:

1. Create keyspace `shop_dev` with `NetworkTopologyStrategy` and an RF appropriate for your lab node count.
2. Create tables `orders_by_id` and `orders_by_customer_month` as shown in Section 3.
3. Configure `spring.cassandra.*`, keeping `schema-action: NONE`.
4. Declare `OrderById` as in Section 4 and inject `CassandraOperations` into a service.
5. Generate a stable UUID and call `operations.insert(order)`.
6. Read it back with `operations.selectOneById(orderId, OrderById.class)`; verify `customerId`, `placedAt`, `state`, and `totalMinor`.
7. Read the same row using `Query.query(Criteria.where("order_id").is(orderId))` to see how the template constructs queries.
8. Try updating `state` with `operations.update(order)` and reading it back; test deletion in the lab environment.
9. Write a separate mutation for `orders_by_customer_month`. Observe that **writing to `orders_by_id` does not automatically create a row in `orders_by_customer_month`**.
10. Test Q2 using standard CQL and verify the application passes both `customer_id` and `bucket_month`; observe result limits, paging, and clustering order.
11. Use sufficiently large synthetic data to inspect partition sizes rather than drawing performance conclusions from a handful of records.
12. Compare with a repository approach: the same keys and equivalent CQL should yield equivalent business results.

The goal of the lab is to understand **the template's role in mapping/querying**, not to prove multi-node failover or measure production performance. Consistency, repair, tombstones, and hot partitions require dedicated tests on a cluster with representative topology.

### Minimal Integration Test Illustration

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.CassandraOperations;

@SpringBootTest
class CassandraOperationsIntegrationTest {

    @Autowired
    CassandraOperations operations;

    @Test
    void insertThenSelectById() {
        UUID id = UUID.randomUUID();

        OrderById input = new OrderById(
            id,
            UUID.randomUUID(),
            Instant.parse("2026-11-25T09:30:00Z"),
            "NEW",
            12345L
        );

        operations.insert(input);

        OrderById loaded =
            operations.selectOneById(id, OrderById.class);

        assertNotNull(loaded);
        assertEquals(id, loaded.getOrderId());
        assertEquals("NEW", loaded.getState());
        assertEquals(Long.valueOf(12345L), loaded.getTotalMinor());

        // Delete only test data created in the lab keyspace.
        operations.delete(loaded);
    }
}
```

This is an **integration test skeleton**: it requires JUnit/Spring Boot Test dependencies, a running test Cassandra instance, and matching keyspace, table, and entity mappings. Never run it directly against live user data. Delete operations at the end can create tombstones; in tests, use an isolated environment to avoid skewing other measurements.

## 15. Common Misconceptions

| Statement | Assessment |
|---|---|
| "`CassandraTemplate` and `CassandraOperations` are two separate connection mechanisms." | **False.** One is the implementation; the other is the contract interface. |
| "`CassandraTemplate` replaces every part of the Java Driver." | **False.** The template builds on the driver/infrastructure; some cases still require `CqlSession`. |
| "Using the template removes the need to design partition keys." | **False.** CQL still follows partition/clustering key rules. |
| "`insert` succeeds only when the record does not already exist." | **False.** Cassandra has upsert semantics unless conditional options are used. |
| "Calling `update` automatically locks the row." | **False.** You must account for timestamps, CL, and LWT under concurrent contention. |
| "The template has JPA's dirty-checking mechanism." | **False.** Java objects are not tracked for implicit persistence. |
| "`LIMIT 20` solves all paging problems." | **False.** `LIMIT` and driver paging state are two different concepts. |
| "A session with three contact points means RF=3." | **False.** RF belongs to the keyspace configuration. |
| "Repositories are always faster than templates." | **No general basis.** Compare the actual CQL, CL, and workload. |

## 16. Checklist Before Choosing CassandraTemplate in a Feature

1. **What are the read requirements?** Are partition keys, clustering, time bounds, and result ordering fully defined?
2. **Can a repository be used?** For very simple CRUD, a repository is often more concise.
3. **Are dynamic `Query`/`Criteria` needed?** `CassandraOperations` fits well when conditions are constructed in a controlled manner.
4. **Is entity mapping accurate?** `@Table`, `@PrimaryKey`, `@Column`, Java/CQL types, and composite keys match the schema.
5. **Are the right beans injected?** Session, keyspace, local DC, and converters match the environment profile.
6. **Are upsert/null semantics understood?** Do not confuse Cassandra insert/update with JPA transactions or dirty checking.
7. **What consistency is required?** RF, CL, timeouts, and retries meet the feature's requirements.
8. **Is paging required?** Avoid returning entire large partitions; use appropriate page sizes and paging state.
9. **Are there projection tables?** Define dedicated write, update, delete, retry, and reconciliation mechanisms.
10. **Has it been tested against real Cassandra?** Verify CQL queries, mapping round-trips, node failures, and latency with representative data.

In summary, **`CassandraOperations` defines how the application requests data operations, while `CassandraTemplate` implements those operations using Spring Data Cassandra's mapping and query infrastructure**. Together they reduce boilerplate and keep persistence logic structured, yet system correctness and performance still depend on **query-driven table design, partition keys, consistency, paging, and cluster operations**.

## References

- [Spring Data Cassandra — Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): overview of `CassandraTemplate`, `CassandraOperations`, and read/write operations.
- [Spring Data Cassandra — CassandraOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/CassandraOperations.html): interface and method signatures in the current release.
- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): object mapping, primary keys, and constructor/property binding.
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories.html): repository abstraction and query methods.
