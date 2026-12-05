# Defining CassandraRepository with Entity and Key Types

**`CassandraRepository`** is the **Spring Data Cassandra** repository interface for performing Apache Cassandra access operations on mapped entities. When declaring `CassandraRepository<Entity, Id>`, the two generic types must correspond to the **entity type** and its **full primary key type**. Choosing the wrong `Id` often leads to mapping errors or repository usage that does not fit Cassandra's partition model.

This lesson belongs to the **Repository** chapter in the **SPRING_DATA_CASSANDRA** module. We will declare repositories for single-key and composite-key tables, explain `@Table`, `@PrimaryKey`, `@PrimaryKeyClass`, and `@PrimaryKeyColumn`, cover CRUD execution, and write CQL queries with the proper partition key. The examples use Java, Spring Data Cassandra, and assume an existing `commerce` keyspace.

## 1. Understanding the Two Parameters of `CassandraRepository<Entity, Id>`

Basic syntax:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ProductRepository
        extends CassandraRepository<ProductById, UUID> {
}
```

| Component | Meaning | Example |
| --- | --- | --- |
| `ProductRepository` | Application-defined interface. | A repository serving the products table. |
| `ProductById` | Entity mapped with `@Table` to a Cassandra table. | Table `products_by_id`. |
| `UUID` | **Java type of the full primary key** on the entity. | Key field `product_id uuid`. |
| Inherited methods | Operations such as `save`, `findById`, `existsById`, `deleteById`. | Work by row identifier. |
| Custom query methods | Additional methods using `@Query` or suitable query derivation. | Read rows within a partition. |

**Common point of confusion:** `Id` is not the type of an arbitrary column, nor is it necessarily the type of *a single partition key component*. For a table with a **composite primary key**, `Id` is typically a **key class containing all primary key columns**, including clustering columns.

An entity may use a single partition key yet still have a multi-column full primary key:

```sql
-- Partition key has only customer_id.
PRIMARY KEY (customer_id, created_at, order_id)

-- Composite partition key consisting of tenant_id + event_day.
PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
```

In both cases, if the full primary key has multiple columns, the repository's `Id` type needs to represent the **exact full primary key**. Conversely, when `PRIMARY KEY (product_id)` has only one column, using `UUID` directly is appropriate.

## 2. Single-Key Table: One Entity, One Simple ID Type

Business requirement: fetch product details by `product_id`. Design the table around that query:

```sql
-- Assume the commerce keyspace already exists.
CREATE TABLE commerce.products_by_id (
    product_id uuid PRIMARY KEY,
    product_name text,
    price decimal,
    status text
);

INSERT INTO commerce.products_by_id (
    product_id, product_name, price, status
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'Mechanical Keyboard',
    1250000.00,
    'active'
);
```

Here, `product_id` is the entire primary key as well as the single partition key. With `SELECT ... WHERE product_id = ?`, Cassandra has enough information to compute the token and locate the replicas holding the corresponding partition.

### 2.1. Defining the Entity with `@Table` and `@PrimaryKey`

```java
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("products_by_id")
public class ProductById {

    @PrimaryKey("product_id")
    private UUID productId;

    @Column("product_name")
    private String productName;

    @Column("price")
    private BigDecimal price;

    @Column("status")
    private String status;

    public ProductById() {}

    public UUID getProductId() { return productId; }
    public void setProductId(UUID productId) { this.productId = productId; }

    public String getProductName() { return productName; }
    public void setProductName(String productName) {
        this.productName = productName;
    }

    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

- `@Table("products_by_id")` selects the CQL table.
- `@PrimaryKey("product_id")` designates a single Java field as both the full primary key and the partition key.
- `@Column` maps camelCase Java names to snake_case CQL column names.
- `UUID` matches the CQL `uuid` column; `BigDecimal` fits `decimal`.

Spring Data does not turn a regular column into a partition key merely because the property is named `id`. **The CQL schema and mapping metadata must match.**

### 2.2. Defining the Repository

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ProductRepository
        extends CassandraRepository<ProductById, UUID> {
}
```

There is no need to write `findById` or an implementation class yourself for basic CRUD. Spring Data creates the repository proxy when appropriate repository scanning is configured.

Usage example in a service:

```java
import java.math.BigDecimal;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<ProductById> load(UUID productId) {
        return products.findById(productId);
    }

    public ProductById createProduct(String name, BigDecimal price) {
        ProductById product = new ProductById();
        product.setProductId(UUID.randomUUID());
        product.setProductName(name);
        product.setPrice(price);
        product.setStatus("active");
        return products.save(product);
    }

    public void delete(UUID productId) {
        products.deleteById(productId);
    }
}
```

IDs are generated at the application layer with `UUID.randomUUID()`; Cassandra does not automatically generate auto-incrementing numeric IDs like `AUTO_INCREMENT`. In production, appropriate ID generation rules, data validation, and access controls are required.

### 2.3. `save` Is an Upsert Operation with Cassandra Semantics

One difference from JDBC/JPA is that `INSERT` in Cassandra generally has **upsert** semantics: it writes data to a row by primary key, and can update values if the key already exists. You should not assume `repository.save(entity)` means "insert new or throw an error on duplicate ID".

| Requirement | What to Understand |
| --- | --- |
| Save a product by `product_id` | `save` uses the key metadata to write the corresponding row. |
| Create only if the ID does not exist | Conditional operations like `INSERT ... IF NOT EXISTS` / lightweight transactions (LWT) are needed if the business logic truly requires it. |
| Check `existsById` then `save` | Two separate requests can interleave writes; **this does not provide an atomic guarantee**. |
| Write a partial entity | You must understand how the mapper handles unset fields, `null`, tombstones, and TTL; do not rely on `save` as "PATCH only changed fields". |

Detailed behaviors of `save`, insert/update strategies, and writing `null` values depend on the Spring Data version and configuration. Before handling partial updates or concurrency, verify the actual CQL and use an appropriate API such as `CassandraTemplate` or controlled CQL queries.

## 3. Composite Key: The `Id` Type Must Contain the Full Primary Key

Consider a multi-tenant event log problem. The application often asks for "the 20 latest events of tenant X on day D". The table below uses a **composite partition key** `(tenant_id, event_day)` to bound the read scope, while `occurred_at` and `event_id` are clustering columns:

```sql
CREATE TABLE commerce.events_by_tenant_day (
    tenant_id text,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Breakdown:

| Column | Role in Primary Key | Usage |
| --- | --- | --- |
| `tenant_id` | Partition key, component 1 | Identifies the tenant. |
| `event_day` | Partition key, component 2 | Partitions data by day. |
| `occurred_at` | Clustering column, position 1 | Orders events within the partition. |
| `event_id` | Clustering column, position 2 | Distinguishes events with the same timestamp. |
| `event_type`, `payload` | Regular columns | Store business information. |

The **full primary key** consists of four columns. Therefore, do not declare `CassandraRepository<TenantEvent, String>` just because `tenant_id` is a `String`, and do not declare the repository ID as `LocalDate` just because `event_day` is present.

### 3.1. Declaring `@PrimaryKeyClass`

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class TenantEventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0, type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 1, type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "occurred_at", ordinal = 2, type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3, type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    public TenantEventKey() {}

    public TenantEventKey(String tenantId, LocalDate eventDay,
                          Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.eventDay = eventDay;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) { this.tenantId = tenantId; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate eventDay) { this.eventDay = eventDay; }

    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant occurredAt) {
        this.occurredAt = occurredAt;
    }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID eventId) { this.eventId = eventId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantEventKey)) return false;
        TenantEventKey that = (TenantEventKey) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(occurredAt, that.occurredAt)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, eventDay, occurredAt, eventId);
    }
}
```

`@PrimaryKeyColumn` marks each column as `PARTITIONED` or `CLUSTERED`. `ordinal` defines the column order within the key; Java types need to be compatible with `text`, `date`, `timestamp`, and `uuid`. For key classes, `equals` and `hashCode` based on all components keep identifier comparisons consistent across the application.

The CQL above has `CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)`. If the project uses **schema auto-generation from annotations** instead of CQL migrations, you must declare and verify the clustering ordering attributes appropriate for your Spring Data version. This example assumes the table has already been created with CQL matching the schema.

### 3.2. Entity Containing a Single `@PrimaryKey` Field

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class TenantEvent {

    @PrimaryKey
    private TenantEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public TenantEvent() {}

    public TenantEventKey getKey() { return key; }
    public void setKey(TenantEventKey key) { this.key = key; }

    public String getEventType() { return eventType; }
    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    public String getPayload() { return payload; }
    public void setPayload(String payload) { this.payload = payload; }
}
```

Even though the Java entity only has **one field named `key`**, it holds all four components forming the full primary key in Cassandra. `TenantEventKey` can be passed directly into `repository.findById(key)`.

### 3.3. Repository Using the Key Class as ID

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 LIMIT 20")
    List<TenantEvent> findRecentInDay(String tenantId, LocalDate eventDay);
}
```

The two methods serve **two different query patterns**:

- `findById(fullKey)`: requires all of **tenant ID, day, timestamp, and event ID** to locate a single *row*.
- `findRecentInDay(tenantId, day)`: only requires the full **composite partition key**, and can return **multiple rows** within the partition in the declared clustering order; `LIMIT 20` caps the number of rows.

Usage example:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class TenantEventService {
    private final TenantEventRepository events;

    public TenantEventService(TenantEventRepository events) {
        this.events = events;
    }

    public Optional<TenantEvent> getOne(String tenantId,
                                        LocalDate day,
                                        Instant occurredAt,
                                        UUID eventId) {
        TenantEventKey id =
            new TenantEventKey(tenantId, day, occurredAt, eventId);
        return events.findById(id);
    }

    public List<TenantEvent> latestOfDay(String tenantId, LocalDate day) {
        return events.findRecentInDay(tenantId, day);
    }
}
```

The `public` classes in the example are presented in separate blocks for readability; when implementing, place them in appropriate Java files and packages. Declaring `TenantEventKey` with all columns does **not** mean callers must pass clustering columns into every query: a query reading an *entire partition* only needs the full **partition key**, whereas `findById` locating *a single row* needs the full **primary key**.

## 4. Distinguishing Partition Key, Full Primary Key, and Generic ID

The following view helps prevent design mistakes:

```mermaid
flowchart TD
    A["CQL PRIMARY KEY"] --> B["Partition key: identifies partition/token"]
    A --> C["Clustering columns: identify row within partition"]
    B --> D["Full-partition query requires full partition key"]
    C --> E["Single-row query also requires all clustering columns"]
    D --> F["Appropriate @Query / query method"]
    E --> G["repository.findById(fullId)"]
    B --> H["CassandraRepository<Entity, Id>"]
    C --> H
```

| CQL Schema | Suitable Java Type for `Id` | Notes |
| --- | --- | --- |
| `PRIMARY KEY (product_id)` | `UUID` | Single-column primary key. |
| `PRIMARY KEY (customer_id, created_at)` | A key class with `UUID` and `Instant` | Single partition key, but the full key has **two columns**. |
| `PRIMARY KEY ((tenant_id, day))` | A key class with `String` and `LocalDate` | Composite partition key, no clustering columns. |
| `PRIMARY KEY ((tenant_id, day), ts, event_id)` | A key class with **four fields** | Full key has two partition columns and two clustering columns. |

A method such as `findById(UUID)` cannot infer "read all rows with the same `customer_id`" when the table also has clustering columns. That is a **different query**, typically declared using `@Query` or a derived query method properly backed by metadata.

Cassandra distributes data by hashing the **entire partition key**; the number of replicas is determined by the keyspace replication strategy, not by the number of fields in the Java ID class.

## 5. Connecting and Letting Spring Create Repository Beans

With Spring Boot 3.x and the appropriate Spring Data Cassandra dependency, a basic configuration can look like this:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1:9042
    local-datacenter: datacenter1
    keyspace-name: commerce
```

`127.0.0.1` and `datacenter1` are for illustrative development environments only; `local-datacenter` must match the **actual DC name** advertised by Cassandra. Production deployments typically also require authentication and TLS.

How it works:

1. Spring Boot creates `CqlSession`/connection components (when the appropriate auto-configuration is enabled).
2. Spring Data scans repository interfaces within the configured package scope.
3. The framework generates implementations/proxies for `ProductRepository` and `TenantEventRepository`.
4. The service injects the repository via its constructor and invokes CRUD/query methods.
5. The repository uses Spring Data mapping and the driver to send CQL to Cassandra.

```mermaid
flowchart LR
    S["@Service"] --> R["CassandraRepository<Entity, Id>"]
    R --> M["Spring Data Mapping / CassandraTemplate"]
    M --> D["CqlSession / Java driver"]
    D --> DB["Cassandra cluster"]
```

In a standard Spring Boot application, repository scanning is typically configured automatically when the packages lie within the component scan scope. If your package layout falls outside the scan scope or uses manual Spring configuration, configure `@EnableCassandraRepositories` with the proper base package along with the required Cassandra infrastructure.

Do not manually instantiate `new ProductRepository()`: it is an interface; the repository instance is created by Spring. Likewise, do not open and close a new `CqlSession` for every `findById` call. A single session managed according to the `ApplicationContext` lifecycle can serve multiple repositories.

## 6. Declaring Repository Queries Fitting Cassandra's Model

Spring Data supports **derived query methods** and `@Query`, but Cassandra still enforces CQL rules on partition keys, clustering, and indexes.

Assuming the `events_by_tenant_day` table, here is a valid query example:

```sql
SELECT *
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25'
LIMIT 20;
```

The application supplies both partition key components. Conversely:

```sql
-- Missing event_day: cannot locate a specific partition.
SELECT *
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42';

-- Filtering only on a regular column, not the partition key.
SELECT *
FROM commerce.events_by_tenant_day
WHERE event_type = 'ORDER_CREATED';
```

These queries do not become efficient merely by attaching `@Query` or naming a Java method `findByEventType`. Cassandra may reject the query if no supporting index or data model exists; forcing `ALLOW FILTERING` usually leads to scans with uncontrolled cost.

### 6.1. Adding Conditions on Clustering Columns

Because the table has `occurred_at` as its first clustering column, you can bound a time range *within a single partition*:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.Query;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 " +
           "AND occurred_at >= ?2 LIMIT 50")
    List<TenantEvent> since(String tenantId, LocalDate day,
                            Instant fromInclusive);
}
```

This example replaces/extends the repository declaration above; in a real project, **combine the methods into a single interface** rather than creating two interfaces with the same name in one package.

When using `@Query`, keep in mind that the author is responsible for the table name, column names, primary key structure, and CQL syntax. Parameter values `?0`, `?1`, `?2` are bound positionally; never concatenate user input directly into query strings.

### 6.2. Adding Queries Based on Requirements, Not Method Names

Cassandra favors query-driven (*query-first*) data modeling. If the product team wants to "fetch products by status" when the table only has `PRIMARY KEY (product_id)`, you cannot simply add:

```java
// Illustrating a requirement without a valid query path yet:
List<ProductById> findByStatus(String status);
```

And expect the repository to find products efficiently on its own. You need to evaluate a **dedicated read table**, a secondary index appropriate for your workload and version, or another search/analytics solution. If you build a read table such as `products_by_status_bucket`, the application must also manage status updates across partitions.

### 6.3. Repository CRUD Does Not Automatically Guarantee Relational Transactions

- A single `save` follows Cassandra write semantics; modifying multiple partitions does not automatically provide a general ACID transaction like an RDBMS.
- `saveAll` does not by default create an atomic transaction across entities in different partitions.
- `deleteById` operates on the full primary key. If you want to delete all rows in a partition that has clustering columns, you must design a different CQL operation and verify its conditions.
- `existsById` incurs a read cost; it is not a distributed lock and does not prevent another client from interleaving a write.
- Read/write consistency depends on `ConsistencyLevel`, RF, topology, and business requirements—not on the repository name.

For queries requiring conditional writes, TTL, custom timestamps, batching, or paging state, `CassandraTemplate`/`CqlSession` may be more appropriate; repositories remain a convenient layer for CRUD and stable queries.

## 7. Multi-Row Results, LIMIT, and Paging

An event partition can hold thousands to millions of rows. A method returning `List<TenantEvent>` with an unbounded query can consume excessive memory and time. Therefore, the `findRecentInDay` example caps at 20 rows, fitting a "latest" view.

Other scenarios require pagination:

- The Cassandra driver uses **paging state** to fetch subsequent pages of data; this is not like pagination with arbitrary `OFFSET` in relational SQL.
- With Spring Data Cassandra, consider repository methods that accept `Pageable` and return `Slice<T>` or the paging API matching your version, instead of requesting total record counts for every page by default.
- `LIMIT 20` caps the number of rows returned **in the query**, which does not imply the ability to jump to "page 100" via an offset.
- Multi-request paging does not automatically create a **consistent snapshot** while data continues to change.
- Do not expose `findAll()` over a large table as a default API path: this operation can force reads across many partitions, defeating query-driven table design.

For products requiring time-based pagination, a clearer option is often combining the **full partition key** with a clustering condition (e.g., `occurred_at < lastSeenTimestamp`) and handling the `event_id` tie-breaker. Ordering, boundary conditions, and behavior under concurrent writes should be clearly defined.

## 8. Common Mistakes When Defining Repositories

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `CassandraRepository<TenantEvent, String>` for a four-column key | `Id` does not represent the full primary key. | Use `TenantEventKey` containing all partition/clustering columns. |
| `findById` using `tenantId` to fetch all events | `findById` targets one row and needs the full primary key. | Write a query method keyed by the full partition key. |
| `@PrimaryKey` points to the wrong column name | Java mapping does not match the CQL schema. | Check `system_schema`, `@Table`, `@PrimaryKeyColumn`, and quoted/unquoted names. |
| Query error when filtering by `event_type` | Column is not in the partition/clustering key or lacks a suitable index. | Design a query-driven table or an intentional indexing strategy. |
| API slow when calling `findAll()` | Full-table read across many partitions. | Require partition key criteria and appropriate limits/paging. |
| `save` with the same ID overwrites the old record | Cassandra writes by the same primary key (upsert). | If uniqueness on creation is needed, use appropriate conditional writes; do not rely solely on `existsById` then `save`. |
| Cannot inject repository bean | Package not scanned, missing dependency, or repository misconfiguration. | Check starter, base package, `@EnableCassandraRepositories`, and `ApplicationContext`. |
| `InvalidQueryException` despite valid repository declaration | CQL is missing key columns or has wrong schema/table name. | Log the actual query and inspect CQL schema and key conditions. |
| Tests intermittently fail with session closed | Service/test closes the shared `CqlSession`. | Let Spring manage the session via the context lifecycle. |

When diagnosing issues, distinguish between **bean initialization errors**, **entity/ID mapping errors**, **CQL syntax or rule errors**, and **cluster/consistency/timeout errors**. Changing the repository's generic type will not fix topology issues or hot partitions.

## 9. Repository Design Checklist for a New Table

Before declaring a `CassandraRepository`, verify:

1. What is the **most important query** of the screen/API? Which partition key is needed, and does it read multiple rows in a partition?
2. Does the **CQL schema** accurately describe the partition key and clustering columns?
3. Does the entity use the right `@Table`, `@PrimaryKey` or `@PrimaryKeyClass`/`@PrimaryKeyColumn`, Java types, and column names?
4. Does `Id` in `CassandraRepository<Entity, Id>` match the **full primary key**?
5. Are `findById` (single row) and custom methods (full-partition queries) clearly distinguished?
6. Do multi-row queries have explicit `LIMIT`, paging, or business bounds?
7. Are queries on non-key columns genuinely supported efficiently by Cassandra, or is another read table needed?
8. For writes, are upsert semantics, ID generation, uniqueness requirements, consistency, and retries understood?
9. Are repository bean creation and `CqlSession` managed within Spring's lifecycle?
10. Have both read and write paths been tested against the actual matching schema before going to production?

## 10. Self-Check Exercises

**Exercise 1.** Given the schema:

```sql
CREATE TABLE commerce.readings_by_device (
    device_id uuid,
    measured_at timestamp,
    reading_id uuid,
    temperature decimal,
    PRIMARY KEY (device_id, measured_at, reading_id)
);
```

Someone writes:

```java
public interface ReadingRepository
        extends CassandraRepository<Reading, UUID> {
}
```

What needs to be reconsidered if `Reading` maps the full primary key? How would you retrieve the 100 most recent readings for a device?

**Exercise 2.** For `events_by_tenant_day`, someone creates `TenantEventKey("shop-42", 2026-11-25, null, null)` and passes it to `findById` to get all events for that day. What is the problem here? Choose an appropriate repository method.

**Exercise 3.** Why does calling `save` after `existsById` still not guarantee duplicate prevention when two requests run concurrently?

**Exercise 4.** A repository has `findByEventType("ORDER_CREATED")`, but Cassandra rejects the query. Why is renaming the Java method insufficient to fix it?

**Exercise 5.** Given `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`, classify which columns are required to (a) locate the partition and (b) locate an exact row.

**Suggested Answers:**

1. `UUID` only represents `device_id`, while the full primary key also includes `measured_at` and `reading_id`. You should use a key class containing all three columns. To get the 100 latest readings, query by `device_id` using clustering order with `LIMIT 100`, or an appropriate time range condition.
2. `findById` requires a complete ID, not a query pattern using `null` in place of clustering columns. Use `findRecentInDay("shop-42", day)` or a `@Query` with both partition key components.
3. Two independent calls have a race condition; if conditional creation is required, an appropriate conditional write/LWT approach is needed.
4. Queries must be compatible with the partition key and indexes/schema; the method name does not cause Cassandra to build a different query structure.
5. (a) `tenant_id` and `event_day`; (b) additionally `occurred_at` and `event_id`.

**Key Takeaway:** When defining `CassandraRepository<Entity, Id>`, start from the **CQL table and full primary key**. For a single-column key, `Id` can be `UUID`/`String`; for a multi-column key, `Id` must be the full key class. Repositories provide convenient operations on entities, but efficiency, consistency, and paging remain governed by **partition keys, clustering columns, and Cassandra's distributed mechanics**.
