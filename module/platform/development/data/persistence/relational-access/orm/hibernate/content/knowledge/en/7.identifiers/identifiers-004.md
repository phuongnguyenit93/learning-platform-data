# UUID Generators and Identifier Choices by Version

## 1. What Problem Does an Entity Identifier Solve?

In Hibernate ORM, every entity needs an **identifier** so Hibernate can distinguish records and track them in the persistence context. The identifier usually maps to the table's **primary key**. When two objects have the same entity type and the same identifier value within a single persistence context, Hibernate treats them as representing the same record.

For example, an order management application might store:

```text
orders
┌──────────────────────────────────────┬──────────────┐
│ id                                   │ status       │
├──────────────────────────────────────┼──────────────┤
│ 550e8400-e29b-41d4-a716-446655440000 │ CREATED      │
│ a2d9d10e-cf0b-4cc6-9781-c8a63f4b1acc │ SHIPPED      │
└──────────────────────────────────────┴──────────────┘
```

The identifiers above are **UUIDs (Universally Unique Identifiers)**: 128-bit identifiers represented by 32 hexadecimal digits, commonly grouped into a 36-character hyphenated string. UUIDs are useful when multiple components need to generate IDs independently—such as distributed services, devices, or data import jobs creating records without immediately contacting a centralized ID counter.

However, choosing UUIDs is not merely picking the `UUID` type in Java. You need to clarify:

1. **Who generates the ID?** The Java application, a Hibernate generator, the database, or a dedicated ID-issuing service?
2. **Which generation algorithm?** Random UUID, time-based UUID, or another variant?
3. **How is the ID stored?** Native SQL `uuid`, `binary(16)`, or `varchar(36)`?
4. **Which annotations does your version support?** `GenerationType.UUID`, `@UuidGenerator`, or legacy generator declarations?
5. **What does the system prioritize?** Portability, offline generation, index ordering, log readability, or ease of schema migration?

This lesson focuses on **UUID generation options for entity identifiers in Hibernate ORM** and how to choose based on the Jakarta Persistence/Hibernate versions in use.

## 2. How Do UUIDs Differ from Numeric IDs?

Hibernate supports many identifier strategies, not just UUIDs:

| Option | Example | Typical ID Source | Key Advantages | Considerations |
|---|---|---|---|---|
| `SEQUENCE` | `1001`, `1002` | Database sequence, optionally with block allocation | Compact, index-friendly; Hibernate optimizes via allocation size | Needs a suitable sequence or centralized allocation mechanism |
| `IDENTITY` | `1`, `2` | Database identity/auto-increment column | Easy to use on supporting databases | ID usually only known after INSERT; can affect insert batching |
| `TABLE` | Numeric values | Auxiliary counter table | Works across many databases | Extra accesses/contention points; generally less attractive than sequence |
| Hibernate-generated UUID | `550e8400-...` | Hibernate code before INSERT | No separate round trip to fetch ID; fits distributed systems | Larger key/index size than `BIGINT`; ID distribution affects performance |
| Application-generated UUID | `UUID.randomUUID()` | Service/domain code | Generates ID before entity is persisted, easy across threads | Application must ensure consistent rules everywhere |
| Database-generated UUID | `gen_random_uuid()` | Database default/function, DB-dependent | ID generation rule centralized in database | Differences across databases; mapping to retrieve ID must match |

**UUID is an identifier type/format; the Hibernate strategy is the mechanism creating that value.** For instance, two entities may both use Java `UUID`, while one assigns `UUID.randomUUID()` in an application service and the other uses `@GeneratedValue(strategy = GenerationType.UUID)`. Both yield the same type, yet **differ in who is responsible for generating the ID**.

## 3. UUID Version Is Not Hibernate Version

Two concepts are easily confused:

- **UUID version**: describes the identifier structure/algorithm, such as UUID version 4 (random) or version 7 (time-ordered).
- **Hibernate ORM version**: describes the library and API version supported by the project, such as Hibernate ORM 5.x, 6.1, 6.2, or 6.6.

```mermaid
flowchart TD
    A["Choose entity identifier"] --> B{"Want UUID-style ID?"}
    B -->|No| C["SEQUENCE / IDENTITY / other strategy"]
    B -->|Yes| D["Choose generation site: app / Hibernate / database"]
    D --> E["Choose UUID algorithm"]
    E --> F["Choose API per Hibernate + Jakarta Persistence version"]
    F --> G["Choose JDBC mapping and database column type"]
```

### Some Common UUID Versions

| UUID Version | Principle | Characteristics to Note |
|---|---|---|
| **v4** | Primarily based on random bits | Suitable for distributed generation, relatively uniform random distribution |
| **v1** | Includes time factor and node identifier per traditional UUID model | May expose information related to time/source; implementations may vary |
| **v6** | Reordered time-based UUID representation aiming for sortability | Requires a library/generator that truly supports it; not present in every Hibernate version by default |
| **v7** | Uses a timestamp component alongside variable/random bits | Generally friendlier to creation order and indexes; does not guarantee strict global order across nodes |

Options like v6/v7 belong to modern UUID standards, yet **support for generating them must be confirmed for your specific Hibernate version or ID generator library**. Never assume using `@UuidGenerator` automatically provides every UUID version.

Random UUID v4 has a vast value space so random collision probability is extremely low when using a proper random source. Even so, the database should still enforce **primary key/unique constraints**, because data integrity must never rely solely on probability.

## 4. Choosing an API by Hibernate and Jakarta Persistence Version

This is the most critical part when reading older tutorials or upgrading projects.

| Environment | Declaration Approach to Consider | Compatibility Notes |
|---|---|---|
| Hibernate ORM **5.x** with legacy JPA (`javax.persistence.*`) | Hibernate-specific `@GenericGenerator` and `"uuid2"` strategy; or application-assigned UUID | Lacks the `GenerationType.UUID` enum from Jakarta Persistence 3.1 |
| Hibernate ORM **6.0–6.1** with Jakarta Persistence 3.0 | Hibernate `@UuidGenerator` combined with `@GeneratedValue`; or application-generated | `GenerationType.UUID` is not yet in Jakarta Persistence 3.0 |
| Hibernate ORM **6.2+** with Jakarta Persistence **3.1+** | `@GeneratedValue(strategy = GenerationType.UUID)` when standard API is desired | Can use `@UuidGenerator` when algorithm control via Hibernate API is needed |
| **Newer** Hibernate versions, UUID v6/v7, or special customizations | Check API/Javadoc and generator capabilities for **your exact project version**; if needed, use a custom generator or generate IDs in the application | Do not assume an enum value or algorithm exists in every minor version |

**Do not adapt a Hibernate 5.x example merely by replacing `javax.persistence` imports with `jakarta.persistence`.** Major version upgrades can change type mappings, generator SPIs, annotations, and configurations. Always consult documentation for the exact runtime version.

Beyond Hibernate ORM, check the **actual Jakarta Persistence API version on the compile classpath**. Your IDE will not recognize `GenerationType.UUID` if the Jakarta Persistence dependency lacks that enum constant, even if you saw it in newer documentation.

### Quick Ways to Identify Versions in a Codebase

- `import javax.persistence.GeneratedValue;` usually appears in older-generation JPA/Hibernate projects.
- `import jakarta.persistence.GeneratedValue;` is the newer Jakarta namespace, though **insufficient** to conclude `GenerationType.UUID` is present; check the API version.
- `import org.hibernate.annotations.UuidGenerator;` indicates Hibernate-specific features are in use.
- `@GenericGenerator(name = "...", strategy = "uuid2")` is the traditional generator declaration style; some legacy `@GenericGenerator` APIs have been deprecated in modern Hibernate versions.

## 5. Standard Jakarta Persistence Option: GenerationType.UUID

Starting with Jakarta Persistence 3.1, UUID identifier generation can be declared with `GenerationType.UUID`:

```java
package com.example.catalog;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.UUID;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    private String name;

    protected Product() {
        // Constructor for JPA.
    }

    public Product(String name) {
        this.name = name;
    }

    public UUID getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

### Usage Mechanism

```java
Product product = new Product("Mechanical keyboard");

entityManager.getTransaction().begin();
entityManager.persist(product);
entityManager.getTransaction().commit();

UUID generatedId = product.getId();
```

This snippet assumes `EntityManager` is directly managed by the application with a resource-local transaction; in a container/framework, transactions may be managed externally. When the entity is persisted, Hibernate uses the identifier strategy to assign the ID before executing `INSERT` according to the provider's UUID generator mechanism.

**Key points to remember:**

1. `GenerationType.UUID` only asks the persistence provider to generate a UUID; **the Jakarta Persistence specification does not mandate a specific UUID version**.
2. In common Hibernate ORM releases, the default generator usually produces a random UUID, though source behavior depends on provider and version. If business logic strictly requires v4/v7, verify or specify the algorithm at the appropriate layer.
3. Declaring the generator does not mean the database automatically runs a function like `gen_random_uuid()`. In this example, **Hibernate** is responsible for generating the ID.
4. With UUIDs generated prior to INSERT, there is not necessarily a separate SQL round trip to fetch the ID as with some database-side generation approaches.

### Can `String` Be Used as the Identifier Type?

Jakarta Persistence 3.1 allows the UUID strategy with suitable ID types, commonly `java.util.UUID` and `String`. Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private String id;
```

However, when the application fully controls the model, **`UUID` usually expresses identifier semantics more clearly**; `String` can be useful when compatibility with legacy schemas, payloads, or external systems is needed. Whichever type you pick, inspect the actual JDBC/column mapping because `String` and `UUID` do not automatically map to the same SQL column type.

## 6. Hibernate-Specific Option: @UuidGenerator

Hibernate ORM provides `org.hibernate.annotations.UuidGenerator` to select a UUID generator at the Hibernate level. Common form:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

import org.hibernate.annotations.UuidGenerator;
import java.util.UUID;

@Entity
public class EventRecord {
    @Id
    @GeneratedValue
    @UuidGenerator
    private UUID id;

    private String eventType;

    protected EventRecord() {}
}
```

Combining `@GeneratedValue` and `@UuidGenerator` indicates the ID is created by Hibernate via this UUID generator. When explicitly selecting random generation on versions supporting `UuidGenerator.Style.RANDOM`:

```java
@Id
@GeneratedValue
@UuidGenerator(style = UuidGenerator.Style.RANDOM)
private UUID id;
```

`Style.RANDOM` is commonly used for random UUIDs, corresponding to the UUID v4 choice.

Some Hibernate versions provide `Style.TIME`:

```java
@Id
@GeneratedValue
@UuidGenerator(style = UuidGenerator.Style.TIME)
private UUID id;
```

This is **a time-based option within the Hibernate implementation** and should not automatically be equated with UUID v7. Depending on the version, time-based algorithm details and UUID standard conformance can vary. When choosing it for ordering or regulatory/architectural reasons, read the Javadoc and observe behavior on your project's version.

### When Is @UuidGenerator More Useful Than GenerationType.UUID?

- The project uses Hibernate APIs and needs to **specify a style/algorithm** supported by that version.
- The project uses Hibernate ORM 6.0–6.1, where the Jakarta Persistence API lacks `GenerationType.UUID`.
- The project already configures generators through Hibernate and does not prioritize migrating to standard JPA syntax.

The trade-off is tighter coupling to Hibernate-specific APIs. If the primary goal is **portability across JPA providers**, `GenerationType.UUID` is usually more portable when the environment meets Jakarta Persistence 3.1.

## 7. Hibernate 5.x: @GenericGenerator and uuid2

In Hibernate ORM 5.x projects, a common declaration uses a named generator:

```java
import javax.persistence.Entity;
import javax.persistence.GeneratedValue;
import javax.persistence.Id;

import org.hibernate.annotations.GenericGenerator;
import java.util.UUID;

@Entity
public class LegacyAudit {

    @Id
    @GeneratedValue(generator = "uuid-generator")
    @GenericGenerator(
        name = "uuid-generator",
        strategy = "uuid2"
    )
    private UUID id;

    protected LegacyAudit() {}
}
```

Here:

- `@GenericGenerator` declares a generator named `"uuid-generator"` using Hibernate's `"uuid2"` strategy.
- `@GeneratedValue(generator = "uuid-generator")` selects that generator to issue IDs.
- `UUID` is the Java type of the identifier property.

`"uuid2"` is a common legacy strategy name for generating RFC 4122–style UUIDs in older Hibernate systems. Do not confuse it with the newer `@UuidGenerator` annotation; both aim for similar results yet are **declaration mechanisms from different API generations**.

### Should Legacy Snippets Be Carried Verbatim into Hibernate 6.x?

It should not be treated as the default design for new code. In modern Hibernate, using `@GenericGenerator` with strategy strings is legacy API and some forms are deprecated. If a project is already running stably, upgrading should begin by checking:

1. The new Hibernate ORM and Jakarta Persistence versions to be used.
2. Equivalent generator replacements, such as `@UuidGenerator` or `GenerationType.UUID`.
3. The Java type and SQL column currently storing the ID.
4. Assumptions about the generated UUID variant, serialization, historical data, and foreign key relationships.

Changing the generator merely for newer syntax can inadvertently alter **characteristics of the generated UUID**, while the existing database still expects a particular format or ordering property.

## 8. Application-Generated Option: UUID.randomUUID()

If an entity needs an ID **before calling Hibernate**, the application can generate the UUID itself:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.UUID;

@Entity
public class OutboxMessage {

    @Id
    private UUID id;

    private String payload;

    protected OutboxMessage() {}

    public OutboxMessage(String payload) {
        this.id = UUID.randomUUID();
        this.payload = payload;
    }

    public UUID getId() {
        return id;
    }
}
```

Usage:

```java
OutboxMessage message =
    new OutboxMessage("{\"type\":\"ORDER_CREATED\"}");

UUID idBeforeInsert = message.getId();
entityManager.persist(message);
```

Java's `UUID.randomUUID()` generates a version 4 UUID. In this approach, **do not add `@GeneratedValue`**, because the ID is already supplied by the application and the entity is mapped as an **assigned identifier**.

### Applicable Scenarios

- Needing an ID to attach to events, object links, or logs **before opening a transaction**.
- Creating data offline and synchronizing later.
- Multiple services needing a uniform ID generation rule directly in the domain/application layer.
- Wanting a Hibernate-independent ID generation library, such as a specifically chosen UUID v7 generator.

### Conditions for Use

- Every creation path for the entity must ensure the ID is assigned before `persist(...)`.
- The database needs a primary key or unique constraint to reject duplicate IDs.
- Never share an already issued ID across two different entities.
- Consider `equals()`/`hashCode()`: if designed around the ID, always having the ID upon object creation can be more convenient than late-generated IDs; still verify domain equality semantics.

Because `UUID.randomUUID()` needs no database access to generate the value does not mean transactions can be skipped when saving the entity: INSERTs, foreign keys, and business updates still require proper transactions.

## 9. Database-Generated UUID Option

Some databases provide UUID-generation functions. For example, in PostgreSQL, a schema can be defined so the database assigns a UUID when the INSERT omits the `id` column:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_ref VARCHAR(100) NOT NULL
);
```

And an SQL statement intentionally omitting `id`:

```sql
INSERT INTO orders (customer_ref)
VALUES ('customer-123')
RETURNING id;
```

In this example, the **database** invokes the UUID-generation function. Whether `DEFAULT gen_random_uuid()` works depends on PostgreSQL version/environment support for that function.

### Important Difference When Using Hibernate

Simply adding `DEFAULT gen_random_uuid()` to the schema **does not automatically turn**:

```java
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
```

into a database-generated ID mechanism. When Hibernate already issues an ID and sends the `id` column in the INSERT, the database default will not be invoked to overwrite that value. If you genuinely want the database to be the key source, choose a **generator mapping supporting database-generated identifiers** and ensure Hibernate's retrieval of generated values is verified for your Hibernate version, dialect, and driver.

Database-generated UUIDs are useful when multiple non-Hibernate applications or SQL clients also write into the same table. However, if the application needs to know the ID before sending the INSERT, this approach does not directly satisfy that requirement.

## 10. How Are UUIDs Stored? Java Type Differs from SQL Column Type

Three common storage formats:

| SQL Column | Example | Advantages | Limitations to Consider |
|---|---|---|---|
| Native UUID | PostgreSQL `uuid` | Database understands UUID semantics, compact size | Not every DB has a type named `uuid` |
| 16-byte binary | `BINARY(16)` or suitable binary type | Compact, avoids storing hyphens/hex characters | Hard to read directly; byte conversion and byte order rules must stay consistent |
| Text | `VARCHAR(36)` / `CHAR(36)` | Easy to read in logs/SQL, convenient for legacy integration | Typically uses more space; comparisons/indexes depend on collation and encoding |

In modern Hibernate ORM:

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
```

Hibernate selects an appropriate JDBC mapping for `UUID` based on the mapping, dialect, and configuration. On PostgreSQL, native UUID is a natural choice. On other databases, Hibernate may use binary or an equivalent representation.

**Do not assume Java `UUID` always maps to `CHAR(36)` or `BINARY(16)`.**

### 10.1. Specifying JDBC Mapping When Needed

In Hibernate ORM 6.x, `@JdbcTypeCode` can be used to select the desired JDBC type code:

```java
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Id
@GeneratedValue(strategy = GenerationType.UUID)
@JdbcTypeCode(SqlTypes.CHAR)
private UUID id;
```

Here the Java value remains `UUID`, while Hibernate is directed toward JDBC character mapping. Configuration must align with the actual text/varchar column in the database. Depending on version and dialect, column length/DDL also needs to be declared or managed appropriately via migrations.

Some Hibernate 6.x versions also provide the setting:

```properties
hibernate.type.preferred_uuid_jdbc_type=CHAR
```

This setting affects the **preferred JDBC type when mapping UUIDs** per your version's capabilities. It is a global configuration option; when only a single legacy column must be stored as a string, placing the annotation on that specific field reduces impact on other entities.

### 10.2. columnDefinition Does Not Replace JDBC Mapping

Example:

```java
@Column(columnDefinition = "uuid")
private UUID id;
```

`columnDefinition` primarily affects DDL syntax generated by Hibernate. It does not guarantee every driver will bind a `UUID` into a `varchar` column or vice versa. When encountering mismatch errors, trace **Java type → Hibernate JdbcType → database column type** rather than merely changing the type name in the annotation.

### 10.3. UUIDs and Indexes

With ascending `BIGINT`, B-tree indexes typically append new keys near the end, aiding locality. Random UUID v4 scatters insert positions across the index, potentially increasing page splits, fragmentation, or I/O pressure under heavy write volume.

UUIDs with a time component such as v7 can offer benefits regarding **relative ordering of generated IDs**, yet actual effectiveness still depends on:

- How the database stores/compares UUID or binary types.
- How the generator encodes timestamps and byte order.
- Multiple nodes generating IDs concurrently, clock skew, and concurrency patterns.
- Index type, concurrency level, and storage engine.

Do not pick v7 solely from seeing the label "time-ordered"; verify that generated IDs are **sorted by the database as desired** and benchmark on a real workload.

## 11. Choosing Identifiers by System Architecture

### 11.1. CRUD Monolith with a Single Relational Database

When tables are very large and there is no requirement for independent ID generation, `SEQUENCE` is usually an efficient, easy-to-manage choice:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE,
                generator = "order_seq")
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "order_sequence",
    allocationSize = 50
)
private Long id;
```

With a sequence-capable database and matching schema, Hibernate can allocate IDs in blocks to reduce sequence queries. There is no need to switch to UUID if numeric keys already meet business needs.

### 11.2. Distributed Services Needing Independent Record Creation

If multiple services create entities with unique IDs without querying a shared sequence, UUID is a natural choice. On Hibernate ORM 6.2+ / Jakarta Persistence 3.1+, you can start with `GenerationType.UUID`; if services need IDs before persistence, opt for application-side generation.

### 11.3. High-Speed Data Ingestion Where Indexing Is a Bottleneck

Consider time-ordered UUIDs (such as v7) **when a verified compatible generator is available**, or sequence/snowflake IDs tailored to your infrastructure. Do not assume Hibernate `Style.TIME` in any arbitrary version is UUID v7. Decide after checking insertion speed, index size, cache hit rate, and fragmentation.

### 11.4. Public APIs Using IDs

UUIDs can make IDs harder to guess than sequential numbers, yet they **are not an authorization mechanism**. Every endpoint like `GET /orders/{id}` must still check object access permissions. UUID v7 may reveal creation-time information; UUIDs in general should not be treated as secrets.

### 11.5. Integrating with Existing Databases

Do not convert a `BIGINT` primary key to UUID solely for API uniformity. You can keep the internal numeric key and add a UUID **external ID** with a unique constraint for external exchange:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;

@Column(name = "public_id", nullable = false, unique = true)
private UUID publicId;
```

For the external ID, assign the value in a constructor/domain service or configure a dedicated generator for the non-ID property if your version supports it. This strategy preserves internal foreign key relationships while still providing a stable identifier for APIs.

## 12. Complete Example with Hibernate ORM 6.2+ and PostgreSQL

### Entity

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.UUID;

@Entity
@Table(name = "orders")
public class Order {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "customer_ref", nullable = false, length = 100)
    private String customerRef;

    protected Order() {}

    public Order(String customerRef) {
        this.customerRef = customerRef;
    }

    public UUID getId() {
        return id;
    }

    public String getCustomerRef() {
        return customerRef;
    }
}
```

### PostgreSQL Schema

For a migration-managed schema:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_ref VARCHAR(100) NOT NULL
);
```

`DEFAULT gen_random_uuid()` is unnecessary here because the ID is created by Hibernate. When the ORM sends `INSERT`, it passes the generated ID over JDBC into the `uuid` column.

### Writing and Reading via Native Hibernate Session

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

import java.util.UUID;

public class OrderRepository {

    private final SessionFactory sessionFactory;

    public OrderRepository(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public UUID create(String customerRef) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                Order order = new Order(customerRef);
                session.persist(order);
                tx.commit();
                return order.getId();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        }
    }

    public Order findById(UUID id) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                Order order = session.find(Order.class, id);
                tx.commit();
                return order; // Entity becomes detached when the Session closes.
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        }
    }
}
```

The application must bootstrap `SessionFactory` with the `Order.class` mapping, datasource, and compatible PostgreSQL driver. This example illustrates the ID strategy and transaction handling; in framework-based applications, sessions and transactions are typically managed by the framework.

### What If Switching Column Type to VARCHAR(36)?

You must align the entire mapping and migration. Do not merely change the `CREATE TABLE` statement; also determine how Hibernate binds/reads `UUID` as JDBC text, e.g., using `@JdbcTypeCode(SqlTypes.CHAR)` when supported by your version/dialect and adjusting DDL/column length accordingly.

## 13. Common Errors When Switching Hibernate Versions

### 13.1. GenerationType.UUID Not Found

**Symptom:** IDE reports `UUID` does not exist in enum `GenerationType`.

**Possible cause:** Project compiles against Jakarta Persistence API lower than 3.1, or still uses `javax.persistence.GenerationType`.

**Resolution:** check the framework's dependency tree/BOM; if you cannot upgrade to a compatible API yet, use a Hibernate-specific generator supported by your current version or an assigned ID. Do not "patch" it by adding a newer Jakarta Persistence API JAR while ignoring Hibernate/framework runtime compatibility.

### 13.2. @UuidGenerator or a Specific Style Not Recognized

**Cause:** The Hibernate ORM version lacks that annotation or enum value, or the wrong package was imported.

**Resolution:** check the `hibernate-core` artifact and Javadoc for the exact same version. Do not mix snippets from Hibernate 7.x/6.x/5.x without verifying.

### 13.3. Database Reports Column Type Mismatch

Java example:

```java
@Id
private UUID id;
```

but legacy schema:

```sql
id VARCHAR(36) PRIMARY KEY
```

Hibernate may expect JDBC UUID/native mapping while JDBC metadata reports a character column. Decide whether to **keep the text schema and fix the JDBC mapping**, or **migrate to native UUID** if the database supports it and data can be safely converted.

### 13.4. Duplicate Identifiers During Import

Random UUID collisions are unlikely, yet duplicates can still happen due to event replay, re-importing data, cloned test fixtures, or application bugs reassigning old IDs. Database primary key/unique constraints and idempotency remain necessary.

### 13.5. Identifier Has No Value When Used

With assigned IDs, the application must set the ID before `persist`. With Hibernate generators, when the ID gets its value depends on the generator mechanism and lifecycle. Do not assume every `@GeneratedValue` is populated in the constructor; if you truly need the ID upon object creation, consider an assigned UUID.

### 13.6. Unexpected UUID Version

`GenerationType.UUID` does not guarantee v4 or v7 by specification. If an external system validates a specific version, merely seeing a 36-character ID is not enough. Verify the algorithm and generator used at runtime.

### 13.7. Assuming UUIDs Optimize Every Query

UUIDs help distributed ID generation, but they do not inherently make SQL JOINs, index scans, or lookups faster. Wider keys can increase the size of related indexes, especially when UUIDs serve as foreign keys on large tables. Choose based on real requirements.

## 14. Migrating from Numeric or String IDs to UUID

Changing the primary key of a live table typically affects foreign keys, ORM mappings, APIs, caches, logs, external integrations, and historical data. Therefore, do not replace `Long id` with `UUID id` and run schema update expecting data to convert safely on its own.

A controlled migration process:

1. **Scope assessment:** identify foreign key tables, join tables, APIs, external integrations, and places storing IDs.
2. **Choose strategy:** replace the primary key outright, or add a public UUID alongside the numeric key.
3. **Add column and backfill:** generate unique UUIDs for existing data; maintain a mapping between old ID and new ID.
4. **Update new write paths:** ensure newly created records always receive the new ID under the chosen strategy.
5. **Migrate relationships:** if replacing the primary key, backfill foreign keys and update constraints and indexes in a safe migration order.
6. **Gradually transition queries/APIs:** support a compatibility phase if needed; verify data consistency.
7. **Complete cutover:** drop legacy columns/contracts only after all consumers have migrated and a clear rollback plan is ready.

In many systems, adding `public_id UUID UNIQUE NOT NULL` is far less disruptive than replacing the entire primary key, especially when data has extensive relationships.

### Migrating from Text UUIDs to Native UUID

If an existing `varchar(36)` column contains valid UUIDs, PostgreSQL allows type conversion using an appropriate cast. Even so, malformed data, foreign keys, indexes, downtime, and app deployment must be planned first. Never run a bare `ALTER TABLE` in production without proper migration/rollback preparation.

## 15. Choosing a Strategy via Decision Questions

| Question | If the Answer Is... | Option to Consider |
|---|---|---|
| Need to generate IDs outside the database? | Yes | App- or Hibernate-generated UUID |
| Need the ID immediately when creating the domain object? | Yes | Application-assigned UUID |
| Using Jakarta Persistence 3.1+ and supported Hibernate? | Yes | `GenerationType.UUID` |
| Using Hibernate 6.0–6.1? | Yes | `@UuidGenerator`, matching API version |
| Maintaining Hibernate 5.x without upgrading? | Yes | `@GenericGenerator(..., strategy = "uuid2")` or app-generated ID |
| Need UUID v7 to favor index ordering? | Yes | **Version-verified** v7 generator, or UUID v7 library with assigned ID |
| Database uses native UUID? | Yes | Prefer Java `UUID` with corresponding JDBC mapping |
| Legacy schema stores ID as text? | Yes | Consistent JDBC character mapping or controlled migration |
| No distributed generation needed and table is very large? | Yes | Evaluate `SEQUENCE`/`BIGINT` before deciding |
| Want unguessable IDs for URLs? | Yes | UUID can fit; object authorization checks remain mandatory |

### Quick Guide by Version

**Hibernate ORM 5.x / legacy JPA namespace:**

```java
@Id
@GeneratedValue(generator = "uuid2")
@GenericGenerator(name = "uuid2", strategy = "uuid2")
private UUID id;
```

**Hibernate ORM 6.0–6.1:**

```java
@Id
@GeneratedValue
@UuidGenerator
private UUID id;
```

**Hibernate ORM 6.2+ with Jakarta Persistence 3.1+:**

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
```

**ORM-independent, need ID immediately in the application:**

```java
@Id
private UUID id = UUID.randomUUID();
```

The final example illustrates an assigned identifier using UUID v4. In real systems with lifecycle rules, the ID can be assigned in a constructor/factory method rather than directly in a field initializer, provided all new-entity creation paths follow that design.

## 16. Key Takeaways

- **UUID is a 128-bit identifier; UUID version is the structure/algorithm; Hibernate version determines available generator APIs.**
- **`GenerationType.UUID`** is the standard Jakarta Persistence choice from 3.1 onward, convenient for keeping code portable; **it does not mandate UUID v4 or v7**.
- **`@UuidGenerator`** is the Hibernate-specific choice for projects needing generator control; check which `Style` values are supported in your exact version.
- **`@GenericGenerator` + `"uuid2"`** belongs to the Hibernate 5.x/legacy style and should be revisited when upgrading.
- **`UUID.randomUUID()`** lets the application issue UUID v4 before persistence, though it does not replace transactions and database uniqueness.
- **Java type `UUID` does not solely dictate the SQL column type.** JDBC mapping, dialect, and schema must agree.
- **UUID v4 can produce random index insertion distribution; UUID v7 tends to be friendlier to ordering**, yet should only be chosen after verifying the implementation and real workload.
- **IDs are not a security mechanism.** Every resource operation still requires authentication and authorization.

When starting a design, first decide **who generates the ID** and **which UUID properties are needed**, then choose **the annotation matching your Hibernate/Jakarta Persistence version** and verify the **database column type**. This approach avoids subtle bugs during framework upgrades and data migrations.

### Official References

- [Hibernate ORM — project page and versioned documentation](https://hibernate.org/orm/)
- [Hibernate ORM User Guide — Identifiers](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#identifiers)
- [Hibernate ORM Javadocs — UuidGenerator](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/UuidGenerator.html)
- [Hibernate ORM Javadocs — JdbcTypeCode](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/JdbcTypeCode.html)
- [Jakarta Persistence 3.1](https://jakarta.ee/specifications/persistence/3.1/)
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562.html)
