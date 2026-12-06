# Reconciling the Entity Model Against the Real Database Schema

A Java class annotated with `@Entity` is not an exact mirror of an SQL table. The **entity model** expresses how Jakarta Persistence (JPA) maps objects, fields, and associations onto relational data; the **real database schema** comprises the actual tables, columns, data types, keys, and constraints residing in the connected database. Both sides must agree so the application reads, writes, and safeguards data accurately.

For example, source code may declare:

```java
@Column(name = "order_code", nullable = false, length = 50)
private String orderCode;
```

while the production database actually holds:

```sql
order_code VARCHAR(20) NULL
```

Ordinary reads still succeed, and basic integration tests may even pass. Yet when writing a 35-character order code, the database rejects or truncates it unpredictably; and via non-JPA writers, `NULL` values can slip into the table. This is **schema drift**: source-code expectations and physical database structures have diverged.

Another scenario:

```java
@Table(
    uniqueConstraints = @UniqueConstraint(
        name = "uq_orders_tenant_code",
        columnNames = {"tenant_id", "order_code"}
    )
)
```

If the production database **lacks that unique constraint**, the annotation alone cannot prevent two concurrent transactions from committing duplicate order codes. Conversely, a database-only foreign key or `CHECK` constraint can cause JPA `flush()` to fail even without a matching annotation.

The lesson **"Reconciling the Entity Model Against the Real Database Schema"** belongs to the **"Metadata and Schemas"** chapter of the **Data Persistence Relational Access ORM JPA** module. Its goal is establishing a systematic verification approach—spanning Java entity mappings, physical tables/columns, schema migrations, database catalogs, existing data, runtime behavior, integration tests, and safe deployment workflows.

## 1. Why Must We Reconcile Entities with the Database?

JPA frees applications from writing most boilerplate CRUD SQL, yet the provider still emits SQL driven by **mapping metadata**. Whenever metadata mismatches the database:

- `INSERT`s may fail due to unmodeled required columns or constraints.
- `SELECT`s may fail to locate tables or columns when physical names differ.
- `UPDATE`s may lose numeric precision, fail conversions, or miss expected concurrent-update checks.
- `JOIN`s may target wrong foreign keys, returning incorrect rows or creating orphans.
- Missing `UNIQUE`/`CHECK` constraints let external writers persist corrupt rows.
- Missing indexes degrade query latency even without repository code changes.
- Mismatched sequence/identity setups break primary key generation.
- Schema migrations running out of step break older app instances during rolling deployments.
- Tests running on auto-generated schemas pass green while production runs differing Flyway/Liquibase schemas.

**Reconciliation asks more than "does the entity boot and run?"**—it asks: "Do mappings accurately represent the data contract? Does the DB enforce true invariants? Are all active read/write paths compatible?"

### 1.1. Four layers to inspect

| Layer | What to Inspect | Example |
|---|---|---|
| **Java mapping** | `@Entity`, `@Table`, `@Column`, `@Id`, `@JoinColumn`, converters | `@Column(length = 50)` |
| **Physical schema** | Tables/columns, types, nullability, PK/FK, `UNIQUE`, `CHECK`, indexes, sequences | `VARCHAR(20) NULL` |
| **Existing data** | `NULL`s, duplicates, orphans, invalid enum values, precision, timestamps | `order_code=NULL` |
| **Runtime behavior** | Emitted SQL, transactions/`flush`, generated IDs, query plans, exceptions | `INSERT` fails `NOT NULL` |

Reliability holds only when all layers satisfy business requirements together.

### 1.2. Two directions of mismatch

**Code expects more than the DB enforces:**

```text
Entity: @Column(nullable=false), @UniqueConstraint(...)
DB:     nullable column, no UNIQUE
```

JPA callers may respect rules along one code path while other SQL writers violate them.

**DB enforces stricter rules than code reflects:**

```text
Entity: field length 100, no extra check
DB:     VARCHAR(40), CHECK(status IN (...))
```

Objects pass Java validation yet fail SQL writes.

### 1.3. Compatibility is semantic, not literal string matching

A Java `String` may validly map to `VARCHAR`, `TEXT`, `NVARCHAR`, or another dialect/converter-backed type. `Instant` supports multiple time-zone storage strategies. Many ORM metadata attributes serve as **schema generation hints**, not rigid requirements that every DBMS use identical DDL strings.

Reconcile based on **data semantics, dialect behavior, transaction rules, and business invariants**, rather than raw DDL string comparison alone.

## 2. Three Sources of Truth and Division of Responsibility

Real systems generally maintain multiple representations:

```mermaid
flowchart TD
    R["Business invariants + query needs"]
    E["Entity metadata\nJava/JPA"]
    M["Versioned migrations\nFlyway / Liquibase / SQL"]
    D["Physical database schema\nCatalog + constraints + indexes"]
    T["Runtime SQL + integration tests"]

    R --> E
    R --> M
    E --> T
    M --> D
    D --> T
    T -->|"drift / mismatch"| R
```

- **Business requirements** define correctness.
- **Entity mappings** tell JPA how Java models read and write data.
- **Migration files** dictate how the schema transitions across versions.
- **Database catalog** proves what **actually exists** in the connected database.
- **Integration tests and SQL logs/plans** prove live runtime compatibility.

### 2.1. When production uses migrations

When Flyway/Liquibase governs production DBs, migrations are the **controlled driver** of physical schema changes. Never treat annotations as automatic `ALTER TABLE` scripts.

### 2.2. When testing uses schema generation

JPA/Hibernate can build schemas from metadata for development/testing. While useful for quick mapping checks, auto-generated schemas **never prove production migrations are accurate**.

### 2.3. The database catalog is deployment proof

Even if Java declares `unique = true` and a migration file contains `UNIQUE`, an unapplied migration leaves production unprotected. Inspect the catalog on the **exact target database and schema instance**.

### 2.4. Keep Java and migrations under unified review

Whenever domains evolve, reviewers should examine **entity metadata + migrations + tests** together. Editing Java fields without migrations causes drift; altering columns without updating mappings breaks runtime SQL.

## 3. Running Example: Order Management

Assume a multi-tenant system storing orders with tenant-scoped order codes. Each order references a customer, tracks status, total amount, creation timestamp, and optimistic version.

### 3.1. Customer entity

```java
package example.sales;

import jakarta.persistence.*;

@Entity
@Table(name = "customers", schema = "sales")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false,
            length = 120)
    private String displayName;

    protected Customer() {}

    public Long getId() { return id; }
}
```

### 3.2. Order entity

```java
package example.sales;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(
    name = "sales_orders",
    schema = "sales",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_orders_tenant_code",
        columnNames = {"tenant_id", "order_code"}
    ),
    indexes = @Index(
        name = "idx_orders_tenant_status_created",
        columnList = "tenant_id, status, created_at DESC"
    )
)
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false,
            updatable = false, length = 64)
    private String tenantId;

    @Column(name = "order_code", nullable = false,
            length = 50)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false,
            length = 20)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private Long version;

    protected SalesOrder() {}

    public SalesOrder(
            String tenantId,
            String orderCode,
            Customer customer,
            BigDecimal totalAmount,
            Instant createdAt) {
        this.tenantId = tenantId;
        this.orderCode = orderCode;
        this.customer = customer;
        this.totalAmount = totalAmount;
        this.createdAt = createdAt;
        this.status = OrderStatus.DRAFT;
    }
}

enum OrderStatus {
    DRAFT, PAID, SHIPPED, CANCELLED
}
```

Fields lacking getters/setters in this snippet use **field access** because `@Id` rests on a field. This illustrates entity mapping only; real applications add validation, transaction boundaries, tenant authorization, and domain methods.

### 3.3. Illustrative PostgreSQL schema

```sql
CREATE SCHEMA IF NOT EXISTS sales;

CREATE TABLE sales.customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE sales.sales_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    order_code VARCHAR(50) NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(15, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL,

    CONSTRAINT uq_orders_tenant_code
        UNIQUE (tenant_id, order_code),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES sales.customers(id),
    CONSTRAINT ck_orders_nonnegative_amount
        CHECK (total_amount >= 0)
);

CREATE INDEX idx_orders_tenant_status_created
    ON sales.sales_orders
       (tenant_id, status, created_at DESC);
```

This is an **illustrative schema** for comparison. PostgreSQL `TIMESTAMP WITH TIME ZONE` and JDBC/Hibernate `Instant` mapping must match your exact Hibernate version and time-zone configuration. `CHECK` represents an extra DB invariant; JPA providers won't infer it merely from `BigDecimal`.

### 3.4. Summary reconciliation table

| Entity Metadata | Physical Schema to Verify | Significance |
|---|---|---|
| `@Table(name="sales_orders",schema="sales")` | `sales.sales_orders` exists | Exact object and schema |
| `Long id` + `IDENTITY` | `BIGINT GENERATED ... AS IDENTITY` / compatible | Insert & generated key retrieval |
| `tenantId` / `length=64` | `tenant_id VARCHAR(64) NOT NULL` | Tenant isolation scope |
| `orderCode` / `length=50` | `order_code VARCHAR(50) NOT NULL` | Business key column |
| `@ManyToOne` + `@JoinColumn` | `customer_id BIGINT NOT NULL` + FK | Referential integrity |
| `@Enumerated(STRING)` | `status VARCHAR(20)` + valid rows | Enum persistence |
| `BigDecimal(15,2)` | `NUMERIC(15,2)` or equivalent | Monetary precision |
| `Instant createdAt` | Proper temporal SQL type/storage semantics | Event ordering |
| `@Version Long` | `version BIGINT NOT NULL` + write checks | Optimistic concurrency |
| Composite `@UniqueConstraint` | `UNIQUE(tenant_id,order_code)` | Prevent duplicate codes per tenant |
| `@Index` | Index exists with matching columns/order | Query access path |
| Domain amount ≥0 | `CHECK (total_amount >= 0)` | Guard non-JPA writers |

From here, examine each aspect in detail.

## 4. Start with the Right Database and Schema

Many "mapping looks right yet fails" bugs trace back to connecting to the wrong database, schema, or tenant namespace.

### 4.1. Verify the connection target

Confirm:

- Host, port, and database name.
- Executing DB user/role.
- Default schema / `search_path`.
- Transaction isolation and read-replica routing.
- Environment: local, test, staging, production.
- Applied migration version on that exact DB.

Never log connection strings containing credentials or secrets.

### 4.2. Table name and schema

```java
@Entity
@Table(name = "sales_orders", schema = "sales")
class SalesOrder { ... }
```

must point to the intended table. If the DB holds `public.sales_orders` instead of `sales.sales_orders`, queries throw "relation does not exist" despite an identically named table existing elsewhere.

### 4.3. `@Entity(name=...)` vs `@Table(name=...)`

```java
@Entity(name = "Order")
@Table(name = "sales_orders")
public class SalesOrder { ... }
```

`Order` is the JPQL entity name (`select o from Order o`); `sales_orders` is the physical SQL table. Renaming the JPQL entity does not rename the SQL table and vice versa.

### 4.4. Identifier quoting and casing

`order_items`, `ORDER_ITEMS`, and `"Order_Items"` behave differently under quoting and case-folding rules. Align naming strategies and dialects with physical identifiers, favoring unquoted `snake_case` under migration control.

### 4.5. Views, materialized views, and synonyms

Entities sometimes map to database views or synonyms resolved via `search_path`. Checking "does an object with that name exist?" isn't enough; verify view updatability, grants, generated IDs, and DML behavior. Never assume every `@Entity` backs a writable base table.

## 5. Column Reconciliation: Presence and Physical Names

Java fields do not have to match SQL column names:

```java
@Column(name = "created_at")
private Instant createdAt;
```

Metadata maps Java `createdAt` to SQL `created_at`.

### 5.1. Column inventory table

| Java Property | Explicit SQL Name | DB Type | Nullable | Length / Precision |
|---|---|---|---|---|
| `tenantId` | `tenant_id` | `VARCHAR(64)` | No | 64 |
| `orderCode` | `order_code` | `VARCHAR(50)` | No | 50 |
| `customer` | `customer_id` | `BIGINT` | No | FK |
| `totalAmount` | `total_amount` | `NUMERIC(15,2)` | No | 15,2 |
| `createdAt` | `created_at` | `TIMESTAMPTZ` | No | Temporal |

### 5.2. Missing column

If updated code adds:

```java
@Column(name = "external_source")
private String externalSource;
```

while the DB lacks it, JPA `SELECT`/`INSERT`/`UPDATE` throws `column does not exist`. Add the column via migration before relying on it in code.

### 5.3. Extra column in DB

If the DB holds `legacy_flag` unmapped by the entity, that isn't automatically an error—it may serve triggers, older versions, or external writers. Yet if that unmapped column is **`NOT NULL` without a `DEFAULT`**, JPA `INSERT` fails. Always audit **DB columns unknown to the entity** too.

### 5.4. Inherited or embedded columns

Fields inherited from `@MappedSuperclass` or embedded via `@Embedded` don't appear directly on the subclass body. Evaluate **effective mapping** post-overrides before concluding a column is missing.

## 6. Access Type: Field Access vs Property Access

JPA reads persistent state via **fields** or **getters**, dictated by placement of `@Id`, `@Access`, and mapping rules.

### 6.1. Field access

```java
@Entity
public class Product {
    @Id
    private Long id;

    @Column(name = "product_name")
    private String name;

    public String getName() { return name; }
}
```

Provider reads annotations from fields.

### 6.2. Property access

```java
@Entity
@Access(AccessType.PROPERTY)
public class Product {
    private Long id;
    private String name;

    @Id
    public Long getId() { return id; }

    @Column(name = "product_name")
    public String getName() { return name; }

    public void setId(Long id) { this.id = id; }
    public void setName(String name) { this.name = name; }
}
```

### 6.3. Misplacing annotations triggers column mismatches

If a class defaults to field access yet a developer puts `@Column(name="product_name")` on a getter without appropriate `@Access`, the provider may ignore the annotation and compute a different default column name, triggering missing-column errors at runtime.

### 6.4. `@Transient` vs Java `transient`

`jakarta.persistence.Transient` excludes a field/property from persistence mapping, and Java's `transient` keyword also interacts with exclusion rules. Confirm which fields are truly persistent before flagging "missing DB column."

## 7. Java Types, SQL Types, and Conversion Compatibility

A matching column name can still fail over incompatible types. For example:

```java
private BigDecimal totalAmount;
```

mapped onto an `INTEGER` column can lose fractional precision or fail conversions. Conversely, a `Long` mapped to `VARCHAR` containing letters throws hydration errors.

### 7.1. Common type pairs

| Java Type | Common SQL Types | Key Properties to Reconcile |
|---|---|---|
| `String` | `VARCHAR`, `CHAR`, `TEXT`, `NVARCHAR` | Length, collation, encoding, truncation |
| `int`/`Integer` | `SMALLINT`, `INTEGER` | Range, primitive nullability vs wrapper |
| `long`/`Long` | `BIGINT`, `NUMERIC` | Range, signed/unsigned, generated IDs |
| `BigDecimal` | `DECIMAL`/`NUMERIC` | Precision, scale, rounding |
| `Boolean` | `BOOLEAN`, `BIT`, `CHAR`/`NUMBER` via converter | Stored values and `NULL`s |
| `LocalDate` | `DATE` | Calendar date only, no time zone |
| `LocalDateTime` | `TIMESTAMP`/`DATETIME` | No time zone attached |
| `Instant` | `TIMESTAMP` or TZ-aware equivalent | Absolute instant, TZ storage policy |
| `UUID` | `UUID`, `BINARY`, `VARCHAR` | Storage encoding, converters, generators |
| `byte[]` | `BLOB`/`BYTEA`/`VARBINARY` | Payload size, streaming, performance |
| `Enum` | `VARCHAR`/`CHAR`/`INTEGER` per mapping | Persistence mode and legacy data |

This table is **directional**. Exact behavior depends on Jakarta Persistence version, JDBC driver, Hibernate version, dialect, `@JdbcTypeCode`, `@Convert`, or custom user types.

### 7.2. Numeric precision and scale

```java
@Column(
    name = "total_amount",
    precision = 15,
    scale = 2,
    nullable = false
)
private BigDecimal totalAmount;
```

Conceptual DDL:

```sql
total_amount NUMERIC(15, 2) NOT NULL
```

Check:

- `15` max total digits, `2` fractional digits.
- Are massive or negative values valid?
- When altering scale 2 ↔ 4, will legacy fractional cents truncate?
- Does code round consistently with domain policy?
- Should the DB enforce `CHECK (total_amount >= 0)` or currency rules?

Never use `double`/`float` for monetary amounts requiring exact decimal representation.

### 7.3. String length and Unicode

`VARCHAR(50)` measures characters or bytes depending on DBMS/encoding/type. Java `String.length()` counts UTF-16 code units, differing from visual graphemes or UTF-8 byte counts. Test Unicode/emoji length boundaries directly on your **target database**.

### 7.4. Primitives and nullability

Java primitive `int quantity` cannot represent `NULL`, while a nullable DB column may hold `NULL`—causing hydration crashes or unexpected behavior. Use wrapper `Integer` for optional columns and enforce DB `NOT NULL` for mandatory fields.

### 7.5. Temporal types and time zones

`Instant`, `LocalDateTime`, and `OffsetDateTime` carry distinct semantics. Treating a stored local wall-clock timestamp as UTC shifts times unexpectedly. Reconcile across:

1. Java temporal type.
2. SQL column type.
3. JDBC/provider time-zone storage strategy.
4. Connection/session and server time zones.
5. API serialization format.
6. Round-trip tests spanning DST and date boundaries.

Note that `TIMESTAMP WITH TIME ZONE` does not always preserve original zone IDs; PostgreSQL `timestamptz`, for example, normalizes timestamps to an instant and renders them in session time zone.

### 7.6. Enum string vs ordinal

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

persists constant names; if legacy rows hold `0,1,2` from older `ORDINAL` mapping, switching the annotation without data migration crashes hydration.

### 7.7. JSON, arrays, and custom types

JSON/JSONB, ARRAY, and native custom types mapped via provider annotations or converters may bypass default inference. Reconcile SQL types, driver versions, converter logic, `NULL` semantics, and query operators carefully.

## 8. `@Column` vs Physical Constraints: Annotations Alone Aren't Enough

`@Column` supports:

```java
@Column(
    name = "product_code",
    nullable = false,
    unique = true,
    length = 64,
    insertable = true,
    updatable = false
)
private String productCode;
```

### 8.1. `nullable=false`

Acts as mapping/schema-generation metadata, not a Bean Validation `@NotNull` runtime guard. If production DB columns remain nullable, direct JDBC writers can still insert `NULL`. Enforce `NOT NULL` in the database whenever required.

### 8.2. `unique=true`

Hints single-column uniqueness during DDL generation, without adding constraints to existing DBs automatically. For multi-column uniqueness, use `@Table(uniqueConstraints=...)` paired with migrations.

### 8.3. `insertable=false` and `updatable=false`

Controls whether JPA includes the column in `INSERT`/`UPDATE` statements—not database immutability permissions.

Example:

```java
@Column(
    name = "created_at",
    insertable = false,
    updatable = false
)
private Instant createdAt;
```

If the DB lacks a `DEFAULT` or trigger populating `created_at`, `INSERT` fails because JPA omits a `NOT NULL` column.

### 8.4. `columnDefinition` and portability

```java
@Column(
    name = "payload",
    columnDefinition = "jsonb"
)
private String payload;
```

`columnDefinition` injects DB-specific DDL fragments during generation and implies no automatic JSON serialization/conversion at runtime. Configure explicit Java/provider mappings and verify round-trips.

### 8.5. Database default values

A column:

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT now()
```

applies its default only when `INSERT` **omits the column**. Passing `created_at = NULL` bypasses the default and trips `NOT NULL`. Inspect actual emitted SQL and `insertable`/generated settings rather than relying purely on schema `DEFAULT`.

### 8.6. Computed / generated columns

For DB-computed columns like `full_name` derived from `first_name` + `last_name`, mark mappings read-only or configure provider generation properly. Writing directly to generated columns causes DB errors.

## 9. Primary Keys: `@Id`, Composite Keys, and Physical PKs

```java
@Id
private Long id;
```

declares entity identity, requiring a compatible database key strategy.

### 9.1. Physical PK checks

Confirm:

- Does the table define a `PRIMARY KEY`?
- Which columns form the PK, and in what order?
- Does SQL type align with the Java ID?
- Is PK nullability disallowed?
- In shared-table multi-tenancy, is `id` globally unique or tenant-scoped?
- Do foreign keys reference the intended key?

### 9.2. Surrogate keys vs unique business keys

`@Id Long id` often coexists with:

```sql
UNIQUE (tenant_id, order_code)
```

Never confuse a unique business key with the primary key; unique constraints do not turn columns into a composite JPA `@Id`.

### 9.3. Composite IDs

With:

```java
@Embeddable
public class OrderKey implements Serializable {
    private String tenantId;
    private String orderCode;
    // appropriate equals/hashCode and constructors
}

@Entity
public class Order {
    @EmbeddedId
    private OrderKey id;
}
```

the DB PK must span **both columns corresponding to the embedded ID**. An `id BIGINT PRIMARY KEY` table conflicts with composite-key mappings. The same applies to `@IdClass`.

### 9.4. Entity identity inside the persistence context

`EntityManager` tracks managed instances by entity type + primary key. If the database lacks real PK uniqueness for what JPA thinks is `@Id`, duplicate rows trigger severe hydration and identity bugs; JPA's L1 map never replaces a DB `PRIMARY KEY`.

### 9.5. Primary keys should not be mutable

Using mutable business keys as `@Id` complicates foreign-key updates, persistence identity, and L1/L2 caches. Align key immutability across schemas, entities, and domain rules.

## 10. `@GeneratedValue` and Generators Must Match the Database

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

matched with PostgreSQL:

```sql
id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
```

pairs cleanly depending on provider, dialect, and version.

### 10.1. `IDENTITY` vs `SEQUENCE`

| JPA Strategy | Expected Schema |
|---|---|
| `IDENTITY` | DB identity/auto-increment column |
| `SEQUENCE` | Matching DB sequence with access grants |
| `TABLE` | Properly structured generator table |
| `UUID` | UUID generation per JPA/provider version & compatible Java type |
| `AUTO` | Provider-selected strategy; inspect actual physical schema |

Never swap `SEQUENCE` ↔ `IDENTITY` purely in annotations while production relies on a different generator.

### 10.2. `@SequenceGenerator`

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_seq_gen"
)
@SequenceGenerator(
    name = "order_seq_gen",
    sequenceName = "sales.order_id_seq",
    allocationSize = 50
)
private Long id;
```

Verify the sequence **actually exists**, permissions hold, increment/allocation semantics align, and current values match table data. Pooled optimizers with large `allocationSize` mismatched against DB increments cause warnings, errors, or skipped/colliding IDs depending on provider version.

### 10.3. Sequences lagging behind imported data

Direct bulk imports inserting `id=100000` leave the DB sequence behind at `500`, triggering future PK collisions—**generator state drift** invisible in DDL schemas. Advance sequences during imports/migrations.

### 10.4. Non-null ID does not prove transaction commit

Providers may allocate IDs before commit. On rollback, the Java object still holds an ID even though no DB row committed.

### 10.5. Sequence and identity privileges

A runtime DB user permitted to `SELECT` may lack `USAGE` on sequences or `INSERT` grants, causing runtime persist failures even with exact mappings.

## 11. `@Version` and Optimistic Locking

```java
@Version
private Long version;
```

enables optimistic concurrency checks on managed entity updates, requiring a compatible column type, nullability, and initialization state.

### 11.1. Mapping vs schema

```text
Entity: Long version, @Version
DB:     version BIGINT NOT NULL
```

Inspect generated `INSERT`/`UPDATE` SQL to confirm behavior.

### 11.2. SQL UPDATE with version predicate

Conceptual DML:

```sql
UPDATE sales.sales_orders
SET status = ?, version = ?
WHERE id = ?
  AND version = ?;
```

Zero affected rows signals a concurrent conflict. Exact Hibernate/provider SQL varies by version.

### 11.3. Bulk and native SQL can bypass version columns

A JDBC statement:

```sql
UPDATE sales.sales_orders
SET status = 'PAID'
WHERE id = 101;
```

omitting `version` updates silently breaks JPA optimistic checks. Audit every non-ORM write path alongside schema columns.

### 11.4. Legacy null version rows

When legacy rows hold `version=NULL` under a non-null `@Version Long`, backfill initial values and enforce `NOT NULL` via migration. Verify writer/provider compatibility with any SQL defaults.

### 11.5. `@Version` alone does not stop cross-request stale overwrites

If a request loads the latest DB row right before updating without comparing the client's `expectedVersion` / ETag, `@Version` only protects races *after* that reload. Pass explicit client versions when business flows span multiple HTTP requests.

## 12. Relationships: `@ManyToOne`, `@OneToOne`, and Foreign Keys

An association:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

involves:

- Target entity `Customer`.
- FK column `customer_id` on owning table `sales_orders`.
- Target referenced column (defaults to `customers.id`).
- Nullability.
- Whether the DB actually enforces an FK constraint.
- JPA cascade rules vs DB referential actions.

### 12.1. Join column names

`@JoinColumn(name="customer_id")` must match the physical DB column; if the DB holds `client_id`, joins and inserts fail. Specify `referencedColumnName` when targeting alternate unique keys.

### 12.2. `optional=false` and `nullable=false`

`optional=false` models mandatory JPA association semantics; `nullable=false` guides schema DDL. Physical integrity still requires `customer_id NOT NULL` and a real FK in the database.

### 12.3. Missing foreign keys

Without a physical FK on `customer_id`, JDBC writers can insert dangling orders pointing to nonexistent customers. Annotations alone never enforce DB referential integrity.

### 12.4. Foreign keys targeting incomplete keys

In multi-tenancy, an FK referencing only `customers(id)` allows cross-tenant references if tenants share a table. Composite FKs including `tenant_id`, scoped keys, or strict authorization/schema designs may be needed.

### 12.5. `@OneToOne` and unique FKs

`@OneToOne` relies on either a unique FK or shared PK. If the owning table permits two rows pointing to the same profile, reality is many-to-one despite `@OneToOne`. Verify unique FKs/PKs in the catalog.

### 12.6. `@OneToMany(mappedBy=...)`

Inverse collections store no FK on the parent table; the FK lives on the `@ManyToOne` child table. Inspect the **owning table** rather than looking for collection columns on the parent.

### 12.7. Cascades are not database `ON DELETE CASCADE`

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderItem> items;
```

JPA cascade removal manages provider entity lifecycles; DB `ON DELETE CASCADE` executes inside the engine. Neither fully replaces the other across bulk SQL, native deletes, and lifecycle callbacks.

### 12.8. Deferrable constraints and transaction boundaries

Deferred FK/UNIQUE checks only execute at commit—meaning clean `flush()` does not guarantee `commit()` succeeds. Design exception handling and integration tests accordingly.

## 13. Many-to-Many, Join Tables, and Element Collections

Many-to-many associations bridge through an intermediate **join table**.

### 13.1. Many-to-many mapping

```java
@Entity
@Table(name = "app_users")
public class UserAccount {
    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "user_roles",
        joinColumns = @JoinColumn(name = "user_id"),
        inverseJoinColumns =
            @JoinColumn(name = "role_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uq_user_roles_user_role",
            columnNames = {"user_id", "role_id"}
        )
    )
    private Set<Role> roles = new HashSet<>();
}
```

Confirm physical `user_roles` defines:

```sql
CREATE TABLE user_roles (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    CONSTRAINT fk_user_roles_user
        FOREIGN KEY (user_id) REFERENCES app_users(id),
    CONSTRAINT fk_user_roles_role
        FOREIGN KEY (role_id) REFERENCES roles(id),
    CONSTRAINT uq_user_roles_user_role
        UNIQUE (user_id, role_id)
);
```

Java `Set<Role>` cannot block duplicate rows written concurrently or via JDBC; enforce uniqueness in the DB.

### 13.2. Bidirectional ownership

Having `@ManyToMany` on both sides without `mappedBy` causes providers to expect two separate join tables. Keep owning/inverse metadata consistent with one join table.

### 13.3. Promoting a join table to an entity

Links holding attributes like `assigned_at`, `expires_at`, or `assigned_by` map far more cleanly as a dedicated `UserRoleGrant` entity with two FKs—requiring reconciliation of its PK, unique pair, and lifecycle.

### 13.4. `@ElementCollection`

```java
@ElementCollection
@CollectionTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "tag", nullable = false)
private Set<String> tags = new HashSet<>();
```

Verify:

- Does `product_tags` exist?
- Does owner FK match `product_id`?
- Does element column `tag` match type and length?
- Is the FK to `products` present?
- If tags are unique per product, does DB enforce `UNIQUE(product_id,tag)`?
- For ordered `List` + `@OrderColumn`, do position columns and reorder writes match?

### 13.5. Map collections

`Map<K,V>` adds `@MapKeyColumn` and value columns inside the collection table; refactoring `List` ↔ `Map` requires schema migrations even when entity field types look trivial in Java.

## 14. `@SecondaryTable` and Multi-Table Entities

One entity can distribute columns across **primary and secondary tables**:

```java
@Entity
@Table(name = "customer_accounts")
@SecondaryTable(
    name = "customer_profiles",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "customer_id",
        referencedColumnName = "id"
    )
)
public class CustomerAccount {
    @Id
    private Long id;

    @Column(name = "login_name", nullable = false)
    private String loginName;

    @Column(name = "biography",
            table = "customer_profiles")
    private String biography;
}
```

### 14.1. Expected physical tables

```text
customer_accounts
    id PRIMARY KEY
    login_name

customer_profiles
    customer_id PRIMARY KEY + FOREIGN KEY to customer_accounts.id
    biography
```

`customer_profiles.customer_id` must match the mapped join column rather than assuming an identical column name `id`.

### 14.2. Optional vs mandatory secondary rows

Whether a secondary row is optional alters hydration and update SQL depending on provider support and `@SecondaryTable(optional=...)`. Inspect DB constraints and emitted SQL.

### 14.3. Place indexes and unique constraints on the right physical table

When `biography` or `country_code` lives in `customer_profiles`, declare indexes/uniques on that secondary table—not `@Table(name="customer_accounts")`.

### 14.4. Two tables, one entity version

Multi-table entities often emit multiple SQL updates per save. Never assume a single `UPDATE`; verify optimistic locking, lifecycle callbacks, and rollbacks on the real schema.

## 15. `@Embeddable`, `@Embedded`, and Attribute Overrides

Not every Java class corresponds to its own table:

```java
@Embeddable
public class PostalAddress {
    private String city;
    private String postalCode;
}

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "city",
            column = @Column(name = "billing_city")
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "billing_postal")
        )
    })
    private PostalAddress billingAddress;
}
```

Physical table outcome:

```sql
customers (
    id,
    billing_city,
    billing_postal
)
```

not a separate `postal_address` table.

### 15.1. Effective column names

`PostalAddress.city` may become `billing_city` on `Customer` and `shipping_city` on `Order`. Reconcile against **effective post-override names** in the catalog.

### 15.2. Nested embeddables

Multi-level embeddables alter property paths in `@AttributeOverride(name="...")` and flattened physical columns; inspect full flattened mappings rather than counting top-level fields.

### 15.3. `@AssociationOverride`

Associations inside embeddables use `@AssociationOverride` to customize FK columns on the embedding entity's table.

### 15.4. Never report a missing table for `@Embeddable`

Embeddables store attributes inside owning or collection tables—confirm mapping kind before searching for standalone tables.

## 16. Inheritance Strategies Reshape the Schema

Java hierarchy:

```text
Payment
  |- CardPayment
  |- BankTransferPayment
  |- WalletPayment
```

Different JPA inheritance strategies produce vastly different physical tables.

### 16.1. `SINGLE_TABLE`

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_type")
public abstract class Payment { ... }
```

All subtypes share **one table** distinguished by a discriminator:

```text
payments
  id
  payment_type
  amount
  card_last4
  bank_reference
  wallet_provider
```

Subtype-specific columns must typically stay nullable for sibling subtypes; forcing table-wide `NOT NULL` breaks inserts for other subtypes.

### 16.2. `JOINED`

```java
@Inheritance(strategy = InheritanceType.JOINED)
```

Layout:

```text
payments (id PK, amount, ...)
card_payments (id PK + FK to payments.id, ...)
bank_transfer_payments (id PK + FK to payments.id, ...)
```

Verify:

- All subclass tables exist.
- PK/FK join columns align.
- Root and subclass IDs match consistently.
- Polymorphic joins run cleanly.
- Deletes/cascades leave no orphan rows.

### 16.3. `TABLE_PER_CLASS`

Each concrete class owns a standalone table carrying common fields:

```text
card_payments (id, amount, card_last4, ...)
bank_transfer_payments (id, amount, bank_reference, ...)
```

Per-table unique keys **do not enforce cross-table uniqueness** across siblings. Verify polymorphic query mechanics and cross-table ID generation.

### 16.4. Switching inheritance strategies is not a minor refactor

Moving from `SINGLE_TABLE` to `JOINED` requires:

- Creating subclass tables.
- Migrating rows by discriminator.
- Wiring PK/FK keys.
- Backfilling and verifying row counts/uniqueness.
- Updating queries and access patterns.
- Managing rolling-deployment cutovers.

Simple schema validators never perform data migration for you.

### 16.5. `@MappedSuperclass`

`@MappedSuperclass` **owns no database table**; its columns materialize on concrete entity subclass tables. Never hunt for a mapped superclass table in the catalog.

## 17. Entity Converters and Provider-Specific Data Types

`@Convert` translates Java attributes to DB representations:

```java
@Converter
public class CurrencyCodeConverter
        implements AttributeConverter<CurrencyCode, String> {

    @Override
    public String convertToDatabaseColumn(CurrencyCode code) {
        return code == null ? null : code.value();
    }

    @Override
    public CurrencyCode convertToEntityAttribute(String value) {
        return value == null ? null : new CurrencyCode(value);
    }
}
```

Entity usage:

```java
@Convert(converter = CurrencyCodeConverter.class)
@Column(name = "currency_code", length = 3)
private CurrencyCode currency;
```

### 17.1. Reconcile against the post-converter DB representation

Because the converter emits a 3-character `String`, verify SQL type and length match; an `INTEGER` column fails even if Java compiles cleanly.

### 17.2. Converters must handle legacy rows

If existing rows store `US_DOLLAR` while the converter only accepts `USD`, hydration throws errors. Schema diffs miss value incompatibility—run **data profiling**.

### 17.3. `@Enumerated` and converters

Check Jakarta Persistence rules around combining enum mappings and `autoApply` converters; avoid competing conversion mechanisms by picking one clear representation.

### 17.4. Hibernate-specific type annotations

`@JdbcTypeCode`, `@Type`, and custom user types alter JDBC binding/reading across versions. Mapping `Map<String,Object>` to `JSONB` relies on provider configuration and dialect support—inspect effective provider metadata, not JPA annotations alone.

### 17.5. Encryption at rest via converters

Encrypted columns need larger ciphertext column lengths, format versioning, and key-rotation migration plans; moreover, DB `UNIQUE`/indexes over randomized ciphertext no longer behave like plaintext equality.

## 18. Unique Constraints: Business Invariants Beyond Java

```java
@Table(
    uniqueConstraints = @UniqueConstraint(
        name = "uq_orders_tenant_code",
        columnNames = {"tenant_id", "order_code"}
    )
)
```

Database match:

```sql
ALTER TABLE sales.sales_orders
ADD CONSTRAINT uq_orders_tenant_code
UNIQUE (tenant_id, order_code);
```

### 18.1. Is uniqueness scoped correctly?

`UNIQUE(order_code)` blocks cross-tenant reuse, whereas `UNIQUE(tenant_id, order_code)` enforces per-tenant uniqueness cleanly.

### 18.2. `@Column(unique=true)` never replaces composite uniqueness

Two separate single-column uniques misbehave completely. Verify **all columns participate together in one constraint**, rather than checking column participation individually.

### 18.3. NULL semantics

Most RDBMSs permit multiple `NULL`s in unique keys; add DB `NOT NULL` for required business keys, or implement DB-specific `NULL` handling if "at most one NULL" is required.

### 18.4. Case sensitivity and collations

Whether `ABC` collides with `abc` hinges on collations, expression indexes, or normalization—not plain `@UniqueConstraint`.

### 18.5. Soft deletes

Active-only uniqueness:

```sql
CREATE UNIQUE INDEX ux_active_tenant_code
ON sales.sales_orders (tenant_id, order_code)
WHERE deleted_at IS NULL;
```

is a **PostgreSQL-specific partial unique index** outside standard `@UniqueConstraint`/`@Index`; migrations and team docs must account for this intentionally.

### 18.6. Pre-checks cannot prevent concurrent races

`existsByTenantAndCode()` aids UX yet loses races under concurrency. Only live DB unique constraints guard across all writers.

### 18.7. Recovering after constraint violations

When the DB rejects an `INSERT`/`UPDATE`, roll back the transaction and open a clean context before retrying rather than continuing inside a broken persistence context.

## 19. Indexes: Performance Drift vs Integrity Drift

```java
@Table(
    indexes = @Index(
        name = "idx_orders_tenant_status_created",
        columnList = "tenant_id, status, created_at DESC"
    )
)
```

A missing index still yields accurate query results—just slowly. This is **performance/operational drift**, distinct from missing constraints causing data corruption.

### 19.1. Physical column order

`(tenant_id,status,created_at DESC)` differs from `(created_at,status,tenant_id)`. Verify exact **column ordering and sort directions**.

### 19.2. Duplicate unique/backing indexes

Unique constraints usually create backing indexes automatically. Avoid adding redundant non-unique indexes on identical leading columns unless query plans justify them.

### 19.3. Partial, expression, and covering indexes

Features such as:

```sql
CREATE INDEX idx_orders_active_tenant_time
    ON sales.sales_orders (tenant_id, created_at DESC)
    WHERE status = 'PAID';
```

or PostgreSQL `INCLUDE` and `lower(email)` expression indexes are not fully described by portable JPA `@Index`. Verify them against the catalog and DDL migrations.

### 19.4. Indexes never guarantee implicit SQL ordering

An index `created_at DESC` never excuses omitting `ORDER BY` when deterministic ordering is required.

### 19.5. Indexes on foreign keys

`@ManyToOne`/`@JoinColumn` never guarantees every RDBMS creates an FK index automatically. Evaluate `(customer_id,created_at DESC)` against query plans and existing indexes.

### 19.6. Optimizers make the final choice

Index existence doesn't mandate usage. Confirm via `EXPLAIN`, fresh statistics, and representative data volumes.

## 20. Reading the Database Catalog: Proof of Deployed Schemas

With catalog access, querying the **database catalog** on the live target DB/schema provides definitive evidence.

### 20.1. PostgreSQL: listing columns

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    udt_name,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default,
    identity_generation
FROM information_schema.columns
WHERE table_schema = 'sales'
  AND table_name = 'sales_orders'
ORDER BY ordinal_position;
```

Exposes physical columns, SQL/UDT types, string lengths, decimal precision/scale, nullability, defaults, and identity generation. Exact column availability varies by DBMS/version; this targets PostgreSQL specifically.

### 20.2. PostgreSQL: constraints

```sql
SELECT
    c.conname AS constraint_name,
    c.contype AS constraint_type,
    pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint c
JOIN pg_class t
  ON t.oid = c.conrelid
JOIN pg_namespace n
  ON n.oid = t.relnamespace
WHERE n.nspname = 'sales'
  AND t.relname = 'sales_orders'
ORDER BY c.conname;
```

`pg_constraint.contype` classifies PK, `UNIQUE`, FK, `CHECK`, etc., and `definition` verifies exact columns, referenced targets, and predicates.

### 20.3. PostgreSQL: indexes

```sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'sales'
  AND tablename = 'sales_orders'
ORDER BY indexname;
```

Inspect index names, uniqueness, column ordering/direction, partial predicates, and expressions/access methods—remembering some indexes back PK/unique constraints rather than `@Index`.

### 20.4. PostgreSQL: foreign keys

```sql
SELECT
    c.conname,
    pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint c
JOIN pg_class t
  ON t.oid = c.conrelid
JOIN pg_namespace n
  ON n.oid = t.relnamespace
WHERE c.contype = 'f'
  AND n.nspname = 'sales'
  AND t.relname = 'sales_orders';
```

Verify referenced table/schema/columns, `ON DELETE`/`ON UPDATE` rules, and deferrability.

### 20.5. PostgreSQL: tables and sequences

```sql
SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema = 'sales'
ORDER BY table_name;
```

```sql
SELECT sequence_schema, sequence_name
FROM information_schema.sequences
WHERE sequence_schema = 'sales'
ORDER BY sequence_name;
```

Check identity metadata on `IDENTITY` columns, or verify `sequenceName`, permissions, and increments for `SEQUENCE` generators.

### 20.6. MySQL, Oracle, and SQL Server

Catalog views differ across engines. Start from `information_schema` where supported or vendor catalogs (`INFORMATION_SCHEMA` in MySQL, Oracle data dictionary, `sys.*` in SQL Server)—never run `pg_constraint` queries blindly elsewhere.

### 20.7. Metadata permissions

Runtime app roles may lack catalog visibility. Run checks under dedicated read-only monitoring or CI migration identities rather than granting runtime apps superuser privileges.

## 21. Reading Schemas via JDBC `DatabaseMetaData`

For relatively portable Java introspection, JDBC provides `java.sql.DatabaseMetaData`.

### 21.1. Listing columns example

```java
import java.sql.*;

DatabaseMetaData meta = connection.getMetaData();

try (ResultSet rs = meta.getColumns(
        null,
        "sales",
        "sales_orders",
        "%")) {

    while (rs.next()) {
        String column = rs.getString("COLUMN_NAME");
        String sqlType = rs.getString("TYPE_NAME");
        int length = rs.getInt("COLUMN_SIZE");
        int scale = rs.getInt("DECIMAL_DIGITS");
        int nullable = rs.getInt("NULLABLE");

        System.out.printf(
            "%s %s length=%d scale=%d nullable=%d%n",
            column, sqlType, length, scale, nullable);
    }
}
```

Assumes a live managed JDBC `connection` with sufficient metadata privileges.

### 21.2. Useful JDBC APIs

| JDBC API | Verifies |
|---|---|
| `getTables(...)` | Tables and views |
| `getColumns(...)` | Column names, JDBC types, length/scale, nullability |
| `getPrimaryKeys(...)` | PK columns |
| `getImportedKeys(...)` | Outbound foreign keys from this table |
| `getExportedKeys(...)` | Inbound foreign keys referencing this table |
| `getIndexInfo(...)` | Index metadata |
| `getSchemas(...)` | Namespaces/schemas |
| `getTypeInfo()` | Supported SQL types |

### 21.3. Portability limits

JDBC metadata captures fundamentals yet often misses:

- Partial index predicates.
- Expressions and `INCLUDE` columns.
- Driver-dependent case folding and scoping.
- Default/generated column subtleties.
- Materialized view nuances.
- Deferrability, collations, and partitioning.

Use vendor-specific SQL catalog queries and integration tests whenever those features protect critical correctness.

### 21.4. Database-specific adapter pattern

Multi-DB tools benefit from a `SchemaInspector` abstraction backed by `PostgresSchemaInspector`, `MysqlSchemaInspector`, etc., preserving vendor-specific fidelity rather than lowest-common-denominator JDBC fields.

## 22. Matrix-Based Mapping-vs-Schema Reconciliation

A clean audit pairs **expected mapping → physical DB evidence → mismatch impact**:

| Item | Expected Mapping | Actual DB | Impact of Mismatch |
|---|---|---|---|
| Table | `sales.sales_orders` | `public.sales_orders` | Runtime missing relation/schema |
| Column | `order_code` | `order_no` | `SELECT`/`INSERT` failure |
| Length | 50 | 20 | Truncation or write rejection |
| Nullability | `NOT NULL` | `NULL` | DB fails to enforce invariant |
| Decimal | 15,2 | 10,0 | Lost cents / range overflow |
| FK | `customer_id→customers.id` | No FK | Orphan / integrity risk |
| `UNIQUE` | tenant+code | Code only | Over-restricts multi-tenancy |
| Index | tenant,status,time | Absent | Latency degradation |
| Enum | `STRING` | Legacy `ORDINAL` ints | Hydration crashes |
| PK generation | `IDENTITY` | Plain `BIGINT` | `INSERT` PK generation fails |
| Version | `Long @Version` | `NULL`/missing | Optimistic update bugs |
| Temporal | `Instant` | Naive local timestamp | Time-zone shift |
| Soft delete | Active-only unique | Global unique | Blocks key reuse |

### 22.1. Classify mismatches by severity

**Critical correctness:**

- Wrong primary key mapping.
- Missing `NOT NULL`/`UNIQUE`/FK enforcing critical business invariants.
- Enum conversions corrupting semantics.
- Broken tenant scoping.

**Runtime compatibility:**

- Missing tables or columns.
- Missing generators.
- Incompatible types.

**Performance and operations:**

- Missing indexes.
- Suboptimal composite column order.
- Redundant indexes.

**Documented intentional divergence:**

- DB `CHECK` constraints with no portable JPA annotation.
- Partial/expression indexes living only in migrations.
- Generated columns or trigger-populated fields.

Sound reconciliation respects **documented intentional differences** instead of forcing 1:1 literal annotation parity.

### 22.2. Sample discrepancy report

```yaml
mapping: example.sales.SalesOrder
table: sales.sales_orders
finding: MISSING_UNIQUE_CONSTRAINT
expected: [tenant_id, order_code]
actual: []
severity: CRITICAL
impact: Duplicate order codes may commit in a tenant
fix: Versioned database migration
verification:
  - catalog_has_unique_tenant_code
  - duplicate_insert_rejected
```

Illustrative reporting format (no built-in tool requirement implied)—showing how to turn raw findings into concrete remediation and verification steps.

### 22.3. Expected differences across rollout stages

If staging runs V42 while production sits on V41 during a staged rollout, report environment and release context so planned transitional differences aren't misclassified as failures.

## 23. What Can Hibernate Schema Validation Catch?

Hibernate supports:

```properties
hibernate.hbm2ddl.auto=validate
```

In Spring Boot:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

At startup, `validate` checks core mapping alignment against DB metadata (tables, columns, types) and halts boot on mismatches.

### 23.1. Primary benefits

- Early detection of missing tables and columns.
- Catching basic type incompatibilities.
- Blocking incompatible apps from serving live traffic.
- Pairing cleanly with migration-owned production schemas.

### 23.2. What `validate` does NOT guarantee

**Never assume Hibernate `validate` proves any of the following:**

- Unique constraints match exact columns and scope.
- Indexes match column order, `ASC`/`DESC`, or predicates.
- Foreign key `ON DELETE` rules match.
- `CHECK` constraints exist.
- DB defaults or triggers match expectations.
- Collations/case-insensitive uniqueness work.
- Sequence current values match existing rows.
- Stored data satisfies business invariants.
- Partial or expression indexes exist.
- Query plans meet SLOs.

Exact coverage shifts by Hibernate version and dialect; pair `validate` with catalog assertions and integration tests.

### 23.3. `update` never replaces migrations

`hibernate.hbm2ddl.auto=update` cannot safely handle data backfills, renames, online indexes, zero-downtime rollouts, or release rollbacks. Always use reviewed versioned migrations in production.

### 23.4. `create` and `create-drop` wipe data

Limit them strictly to isolated test setups—never enable them against live databases.

### 23.5. Startup success is never full proof

Clean boot still leaves untested:

- SQL write paths.
- Concurrency constraints.
- Invalid legacy enum values.
- Query p95 latencies.

Runtime integration tests remain mandatory.

## 24. Jakarta Persistence Schema Generation and Metadata

Standard JPA exposes schema-generation configuration per spec version:

```properties
jakarta.persistence.schema-generation.database.action=none
```

or in tests:

```properties
jakarta.persistence.schema-generation.database.action=create
```

Support varies by version and provider; always **separate schema generation from schema validation and migration**.

### 24.1. Generating schemas from annotations

Providers emit tables, columns, constraints, and indexes supported by standard mappings—omitting DB-specific custom features managed via migrations.

### 24.2. DDL script exports

Exporting DDL scripts from metadata helps compare against migration files, though exported DDL rarely serves unchanged as optimal production migrations.

### 24.3. Deployed schemas live independently of annotations

Once migrations run, DB objects persist whether annotations stay or change. Removing `@Index` without a drop migration leaves the index active in the DB; adding `@Index` without running DDL leaves the DB unindexed.

### 24.4. Never run `create`/`update` just to "check" production

Audit checks must run **read-only or inside isolated test databases**—never risk altering or wiping live structures.

## 25. Migrations as the Bridge Between Both Models

In most production systems, schemas evolve via ordered, versioned migrations.

### 25.1. Adding a column

Adding `external_source` to `SalesOrder`:

```java
@Column(name = "external_source", length = 40)
private String externalSource;
```

Matching migration:

```sql
ALTER TABLE sales.sales_orders
ADD COLUMN external_source VARCHAR(40);
```

Nullable additions stay relatively backward-compatible, though `SELECT *` consumers, triggers, materialized views, and permissions still need review.

### 25.2. When a new column must be `NOT NULL`

Avoid running immediately:

```sql
ALTER TABLE sales.sales_orders
ADD COLUMN source_system VARCHAR(40) NOT NULL;
```

on a multi-million-row table without defaults/backfills while older app instances remain live. Prefer **expand → backfill → enforce → contract**:

1. Add nullable column.
2. Deploy compatible code writing/reading the new field.
3. Backfill historical rows.
4. Confirm zero `NULL`s remain.
5. Enforce `NOT NULL`.
6. Clean up fallback code later.

### 25.3. Column renames

Renaming `order_code` to `external_ref` impacts entities, SQL migrations, reports, ad-hoc queries, ETL, and active app pods. Rolling deployments often keep both columns synced temporarily instead of breaking older pods with a sudden rename.

### 25.4. Data type changes

Converting `VARCHAR` to `BIGINT` requires auditing parseability and domain semantics—turning `"00123"` into an integer strips leading zeroes, changing **data meaning**.

### 25.5. Dropping columns

Before dropping:

- Confirm zero app versions read or write the column.
- Confirm no triggers, views, or reports depend on it.
- Archive or migrate required data.
- Review rollback/recovery options.

### 25.6. Adding unique constraints onto existing data

Scan for duplicates first:

```sql
SELECT tenant_id, order_code, COUNT(*) AS total
FROM sales.sales_orders
GROUP BY tenant_id, order_code
HAVING COUNT(*) > 1;
```

Reconcile collisions per business rules instead of blindly deleting rows and breaking FKs or audit trails.

### 25.7. Adding foreign keys with orphan rows

```sql
SELECT o.id, o.customer_id
FROM sales.sales_orders o
LEFT JOIN sales.customers c
    ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

Repair broken references, backfill missing parents, archive invalid orders, or null out optional associations before enabling the FK.

### 25.8. Every production migration carries operational risk

Building large indexes or constraints acquires locks, burns I/O, and stalls writes. Plan online/concurrent DDL, maintenance windows, timeouts, monitoring, and writer coordination.

### 25.9. Never treat migration execution alone as proof of reconciliation

Post-migration checks:

- Confirm migration history applied on the intended DB.
- Introspect the physical catalog.
- Run read/write smoke tests.
- Inspect `EXPLAIN` plans on new indexes.
- Verify backfill counts/checksums.
- Monitor application error rates.

Only when all signals agree are code and schema truly aligned.

## 26. Zero-Downtime Deployments: Bidirectional Compatibility

During multi-node rollouts, both versions share one database simultaneously:

```text
Application v1 + Schema S2
Application v2 + Schema S2
```

### 26.1. Expand first

Add new columns, tables, and indexes non-destructively so v1 keeps running cleanly.

### 26.2. Deploy compatible code

v2 reads/writes new columns while tolerating un-migrated rows and v1 writes; plan reconciliation if dual-writing is used.

### 26.3. Backfill safely

Migrate historical rows in throttled, checkpointed, idempotent batches with progress monitoring.

### 26.4. Enforce constraints

Apply `NOT NULL`, `UNIQUE`, `FK`, and `CHECK` constraints only once all writers satisfy the new contract and rows are clean.

### 26.5. Contract last

Drop legacy columns and shims only after confirming zero older app versions or external consumers remain active.

### 26.6. Schema rollbacks aren't always possible

Rolling back code cannot restore dropped columns or undo lossy transforms; pair destructive steps with backups and forward-fix plans.

## 27. Data Profiling: Matching Structure Isn't Enough

Even when tables, columns, types, and constraints match, **legacy rows** can still break updated entity models.

### 27.1. NULLs before `NOT NULL`

```sql
SELECT COUNT(*) AS missing_order_code
FROM sales.sales_orders
WHERE order_code IS NULL;
```

Non-zero counts require backfill/reconciliation before adding `NOT NULL` or relying on `@Column(nullable=false)`.

### 27.2. Blank strings and domain validation

```sql
SELECT COUNT(*) AS blank_order_code
FROM sales.sales_orders
WHERE BTRIM(order_code) = '';
```

PostgreSQL `BTRIM` highlights empty/whitespace strings allowed by plain `NOT NULL`. Pair Bean Validation with DB `CHECK`/normalization policies when non-blank strings are mandatory.

### 27.3. Duplicates

```sql
SELECT
    tenant_id,
    order_code,
    COUNT(*) AS duplicates
FROM sales.sales_orders
GROUP BY tenant_id, order_code
HAVING COUNT(*) > 1;
```

Clean up groups prior to adding composite uniques—grouping by normalized/lowercased forms if case-insensitivity applies.

### 27.4. Invalid enum values

```sql
SELECT DISTINCT status
FROM sales.sales_orders
WHERE status NOT IN (
    'DRAFT', 'PAID', 'SHIPPED', 'CANCELLED'
);
```

Assumes `status` is `NOT NULL`. Unexpected strings crash `@Enumerated(EnumType.STRING)` hydration; migrate old enum names explicitly.

### 27.5. Numeric bounds

```sql
SELECT
    MIN(total_amount) AS min_amount,
    MAX(total_amount) AS max_amount
FROM sales.sales_orders;
```

Verify existing extremes before shrinking `NUMERIC(15,2)` → `NUMERIC(10,2)`.

### 27.6. Temporal anomalies

Example:

```sql
SELECT COUNT(*)
FROM sales.sales_orders
WHERE created_at > CURRENT_TIMESTAMP
      + INTERVAL '1 day';
```

Some future timestamps may be valid (e.g., scheduled orders), so interpret outliers against domain rules and time zones. Uses PostgreSQL syntax.

### 27.7. Orphan references

```sql
SELECT COUNT(*)
FROM sales.sales_orders o
LEFT JOIN sales.customers c
  ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

Non-zero results reveal missing or unvalidated FKs (`NOT VALID` constraints).

### 27.8. Discriminator values

In `SINGLE_TABLE` inheritance:

```sql
SELECT payment_type, COUNT(*)
FROM payments
GROUP BY payment_type;
```

surfaces legacy discriminator types dropped from current Java subclasses before cleanup.

### 27.9. Semantic data mismatches hidden behind identical types

`amount NUMERIC(15,2)` may pass type validation while storing cents instead of dollars. Schema validators never spot semantic unit drift; audit data meaning too.

### 27.10. Protect sensitive data while profiling

Aggregate/count queries minimize exposure vs full row dumps. Never log raw emails, tokens, passwords, or PII during drift audits.

## 28. Runtime Symptoms of Schema Drift

Common signals:

| Symptom | Likely Mismatch |
|---|---|
| `relation/table does not exist` | Wrong schema/table, unrun migration, `search_path` |
| `column does not exist` | Wrong column name, missing migration, mapping override |
| `SQLGrammarException` | DDL/SQL dialect/name/type mismatch |
| `DataException` | Length, precision, conversion, or truncation error |
| Duplicate key failure | Live `UNIQUE`/PK constraint violated by code |
| FK violation | Association points to nonexistent parent key |
| `NOT NULL` violation | Missing required value/default, `insertable=false` |
| `OptimisticLockException` | Version conflict or unexpected row/version state |
| SQLState invalid type/conversion | Java/SQL type mismatch or broken converter |
| Enum hydration failure | Unrecognized DB enum value |
| Sequence not found / permission denied | Generator config, schema, or privileges |
| Sudden slow queries post-migration | Missing index, stale stats, or data skew |
| Unexpected extra SQL on `INSERT` | Identity/generator or fetch-plan changes |
| Legacy timestamps shifted by hours | Temporal SQL type / time-zone mismatch |

### 28.1. Error messages aren't final diagnoses

"column not found" may indicate:

- A genuinely missing column.
- Querying the wrong schema.
- Quoted identifier casing differences.
- Misconfigured `@SecondaryTable`.
- An unrefreshed view.
- Outdated code vs schema.

Trace root cause across effective mappings, generated SQL, connection targets, and the catalog.

### 28.2. ORM exception wrapping

Hibernate wraps JDBC/SQL errors in provider exceptions, and Spring translates them into `DataAccessException`. Inspect root causes, SQLStates, and constraint names methodically rather than guessing from outer wrapper names.

### 28.3. Why errors often wait until `flush()`

`em.persist(entity)` frequently queues work without executing `INSERT` until `flush()` or `commit()` (aside from some ID strategies). Test full transactions end-to-end.

### 28.4. Database triggers altering row state

Triggers updating `updated_at` or computed fields leave managed entities stale until refreshed or reloaded. Include trigger definitions in physical schema reviews.

## 29. Reconciling Emitted JPA Runtime SQL

Inspecting generated SQL alongside annotations catches subtle mismatches fast.

### 29.1. Order lookup example

JPQL:

```java
SalesOrder order = em.createQuery(
        "select o from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "and o.orderCode = :code",
        SalesOrder.class)
    .setParameter("tenant", tenantId)
    .setParameter("code", orderCode)
    .getSingleResult();
```

Generated SQL resembles:

```sql
SELECT
    o.id,
    o.tenant_id,
    o.order_code,
    o.customer_id,
    o.status,
    o.total_amount,
    o.created_at,
    o.version
FROM sales.sales_orders o
WHERE o.tenant_id = ?
  AND o.order_code = ?;
```

Illustrative SQL; exact aliases, casts, and joins depend on fetch plan and provider version.

### 29.2. Missing column during `SELECT`

Missing `version` breaks even read queries when `@Version` puts `version` in `SELECT` lists—surfacing immediately on reads rather than waiting for writes.

### 29.3. Debugging failing `INSERT`s

In safe non-prod logs, verify:

- Did JPA send `created_at` or omit it?
- How was the ID allocated?
- Which `customer_id` bound?
- Did decimal scale/precision pass cleanly?
- Did SQL qualify the intended schema?

Avoid unrestricted bind logging in production where PII/secrets flow through parameters.

### 29.4. When `UPDATE` appears ignored

Check:

- Is the entity managed inside an active transaction?
- Does `@Column(updatable=false)` omit it?
- Did `@Version` fail or collide?
- Did a DB trigger overwrite the field?
- Did a concurrent native bulk writer touch the row?
- Did the transaction roll back cleanly?

Do not blame schema drift before confirming persistence context state.

### 29.5. `EXPLAIN` for slow queries

PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_code, created_at
FROM sales.sales_orders
WHERE tenant_id = 'TENANT_A'
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

Inspect scan operators, row estimates vs actuals, explicit sorts, buffer hits/reads, and latency—keeping in mind `EXPLAIN ANALYZE` executes DML if run on `UPDATE`/`DELETE`.

## 30. Comparing Schema-Generation Output vs Migration Output

In an **isolated test environment**:

```text
Entity metadata
    -> Provider generates DDL script

Versioned migrations
    -> Fresh database schema

Compare structural expectations
    -> Review intentional differences
```

### 30.1. Legitimate differences

- Migrations adding non-portable `CHECK` constraints.
- Migrations adding partial, `INCLUDE`, or functional indexes.
- Migrations adding triggers or partitioning.
- Dialect-equivalent SQL types with differing literal syntax.
- Unmapped audit tables.

### 30.2. Red-flag differences to investigate

- New mapped field missing its DB column.
- `IDENTITY` entity vs plain non-generated `BIGINT` column.
- Composite tenant+code `@UniqueConstraint` vs single-column `UNIQUE(code)`.
- Missing or mispointed child FK.
- Nullable mapping vs un-defaulted `NOT NULL` column.
- Incompatible version types or enum storage.

### 30.3. Never rely purely on raw text diffs

SQL exports vary by column order, quoting, generated constraint names, and aliases. Semantic comparison beats brittle whitespace diffs.

### 30.4. Drift can live in data, not DDL

Identical schemas can still diverge on sequence high-water marks, stored enums, or pre-constraint duplicates—pair structural checks with profiling and runtime tests.

## 31. Schema Drift Across Local, CI, Staging, and Production

Classic trap:

```text
Local: Hibernate ddl-auto=create-drop
CI: H2 auto-generated schema
Staging: PostgreSQL Flyway V42
Production: PostgreSQL Flyway V41
```

Local/CI pass cleanly while hiding missing migrations or dialect bugs.

### 31.1. Execute production's real migration chain in CI tests

Initialize a clean test DB, run **the exact migration versions production uses**, then boot `EntityManagerFactory` with validation enabled.

### 31.2. Testcontainers or equivalent DB engines

Testing PostgreSQL apps against PostgreSQL containers catches:

- Enum, type, and collation quirks.
- Partial unique index behavior.
- Identity/sequence semantics.
- Deferred constraint timing.
- PostgreSQL-specific SQL migrations.

In-memory DBs aid fast unit tests yet **never replace real-engine integration suites**.

### 31.3. Schema version as a deployment readiness invariant

If App v2 requires at least schema S2, verify migration history or compatibility gates before routing live traffic to new pods.

### 31.4. Harmonize environments toward production, never the reverse

Make tests provision schemas **the same way production does** via reviewed migrations—never enable `create-drop` in production for parity.

### 31.5. Cross-service schema consistency

When multiple services touch shared schemas, dropping or altering columns breaks external consumers—coordinate contracts across every service, not one codebase.

## 32. Runtime Integration Tests: Reads, Writes, and Rollbacks

Reliable persistence tests exercise live transactions rather than mocks.

### 32.1. Read smoke test

```java
EntityManager em = emf.createEntityManager();
try {
    SalesOrder order =
        em.find(SalesOrder.class, existingOrderId);

    assertNotNull(order);
    // Assert business fields and associations match fixture.
} finally {
    em.close();
}
```

Catches missing columns and type hydration bugs; `existingOrderId` comes from deterministic fixtures.

### 32.2. Write smoke test

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();
try {
    tx.begin();

    Customer customer =
        em.getReference(Customer.class, customerId);

    SalesOrder order = new SalesOrder(
        "TEST_TENANT",
        "TEST-SO-001",
        customer,
        new BigDecimal("120.50"),
        Instant.now());

    em.persist(order);
    em.flush();
    tx.commit();

    assertNotNull(order);
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
} finally {
    em.close();
}
```

Resource-local JPA **test skeleton**; ensure `customerId` exists cleanly in test setup rather than hard-coding magic IDs in production code.

### 32.3. Reload in a fresh EntityManager

Verify persisted state after commit using a brand-new context:

```java
EntityManager verify = emf.createEntityManager();
try {
    SalesOrder saved =
        verify.find(SalesOrder.class, persistedId);
    assertNotNull(saved);
} finally {
    verify.close();
}
```

Reading from the originating context reads L1 memory even before database commit.

### 32.4. Update and optimistic version tests

Load version `N` in two separate `EntityManager`s, commit `N → N+1` in one, and verify the stale update throws optimistic conflict in the other.

### 32.5. FK constraint tests

Attempt persisting an order referencing a nonexistent `customer_id` and flush/commit in a dedicated transaction to verify the **DB FK itself** rejects it, separate from service validation.

### 32.6. Unique constraint tests

Persist `(tenant=A, code=SO-001)` twice across independent transactions asserting the second fails, while `(tenant=B, code=SO-001)` succeeds.

### 32.7. Numeric, text, and date round-trip tests

Round-trip:

- `BigDecimal("0.01")` and max precision bounds.
- Long multi-byte Unicode/Vietnamese strings.
- `Instant` across time-zone/DST boundaries.
- Every enum constant across subtypes.
- Optional `NULL` attributes.

Assert according to **business precision contracts**, accounting for valid DB normalization where applicable.

### 32.8. Flush success does not prove transaction commit

Deferred constraints can fail at `commit()`, so assert committed DB state rather than stopping after `flush()`.

### 32.9. Manage transaction boundaries outside auto-rollback `@Transactional` test wrappers

Spring test rollbacks hide commit-time constraint bugs. Use `TransactionTemplate` or uncommitted wrapper boundaries when verifying real commit behavior.

## 33. Schema-Level Integration Tests: Columns, Constraints, and Indexes

Pair persistence smoke tests with direct catalog assertions for critical invariants.

### 33.1. Verify nullability

Query `information_schema.columns`:

```sql
SELECT column_name, is_nullable
FROM information_schema.columns
WHERE table_schema = 'sales'
  AND table_name = 'sales_orders'
  AND column_name IN (
      'tenant_id',
      'order_code',
      'customer_id',
      'total_amount'
  );
```

Expect `is_nullable='NO'` across all listed columns, reinforced by negative DB insert checks.

### 33.2. Verify composite uniqueness

Inspect constraint definitions rather than names alone:

```sql
SELECT
    conname,
    pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'sales.sales_orders'::regclass
  AND contype = 'u';
```

Confirm `(tenant_id,order_code)` sits inside **one composite constraint** rather than two separate constraints.

### 33.3. Verify FK targets

```sql
SELECT conname, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'sales.sales_orders'::regclass
  AND contype = 'f';
```

Inspect target table, schema, columns, and referential actions.

### 33.4. Verify indexes

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'sales'
  AND tablename = 'sales_orders';
```

Verify composite column ordering matches hot query predicates (`pg_indexes` on PostgreSQL; use matching catalogs elsewhere).

### 33.5. Never assert solely on object names

A constraint named `uq_orders_tenant_code` could target the wrong column; an expected index could be missing `DESC` or a predicate. Assert **definition semantics**.

### 33.6. Initialize test DBs identically to production

Run actual migrations against blank test DBs before introspecting—never let Hibernate DDL generation mask missing production migrations.

### 33.7. Never hard-code secret credentials in tests

Use Testcontainers or ephemeral test credentials, keeping production URLs and passwords completely out of test code.

## 34. Using Migration Histories and Schema Drift Reports

Migration runners track applied versions, yet environments still need clear visibility into:

```text
Application artifact version
Required DB schema/migration version
Observed DB migration version
Detected structural drift
```

### 34.1. Is matching migration version sufficient?

Not always. Two databases at V42 diverge if a DBA manually altered one afterward. History proves process steps; **the catalog proves physical structure**.

### 34.2. Manual hotfix drift

Emergency production indexes or type hotfixes must be captured promptly into tracked migrations so other environments stay aligned.

### 34.3. Naming strategy drift

Upgrading Hibernate or changing physical naming strategies can silently rename mapped columns (`orderCode` → `order_code`) while DBs retain `ordercode`—breaking mappings without source edits.

### 34.4. Multi-branch rollout drift

Concurrent feature branches adding conflicting migration versions or out-of-order deploys cause checksum/history collisions—coordinate versioning and reviews strictly.

### 34.5. Multi-tenant schema drift

Under schema-per-tenant, some tenant schemas may run V42 while others stall at V41. Reconcile **every active tenant schema**, not only the default schema.

### 34.6. Make drift reports actionable

Report concrete remediation context:

```text
Environment: staging
Entity: SalesOrder
Physical table: sales.sales_orders
Finding: order_code VARCHAR(20) vs expected 50
Risk: insert may fail for valid order codes
Remediation: migration widening column to 50
Verification: catalog + 50-char round-trip test
```

Include clear severity so operators prioritize blockers effectively.

## 35. Prioritizing Detected Mismatches

Not every mismatch warrants blocking a release equally:

<escape>1.</escape> **Data correctness/security blockers**: missing tenant-scoping FKs/`UNIQUE`, wrong PKs, writing to another user's table, silent monetary precision loss.

<escape>2.</escape> **Runtime compatibility blockers**: missing mandatory tables/columns, unhydratable types, missing sequences, DB `NOT NULL` breaking core inserts.

<escape>3.</escape> **Operational/performance majors**: missing indexes on massive tables, unindexed hot paths, lock-heavy backfills, excessive write-amplifying indexes.

<escape>4.</escape> **Documented intentional differences**: DB `CHECK`s, partial indexes, or triggers lacking portable annotations yet governed cleanly in migrations and tests.

### 35.1. Weight severity by service SLOs

A missing index on a monthly report matters far less than one on a 5,000 RPS endpoint. Prioritize by live workload impact.

### 35.2. Sensitive-data mismatches

Broken tenant FKs or unique scopes expose cross-tenant integrity risks—treat them as correctness/security incidents requiring data cleanup and auth verification.

### 35.3. Never judge purely by "happy path runs fine"

A nullable DB column under `@Column(nullable=false)` passes happy-path tests yet opens integrity holes for non-JPA writers. Verify invariants via DB constraints and negative tests.

## 36. When Provider Dialects or DB Versions Change

Even with **zero entity edits**, runtime upgrades alter SQL and schema behavior:

- New Hibernate versions alter temporal, `UUID`, or enum mappings.
- JDBC drivers change type-binding details.
- DB upgrades shift planner/index behavior.
- Naming strategies or casing behavior shift.
- Default schemas or `search_path` change.
- Newer JPA specs introduce updated semantics.

### 36.1. Never reason from Java annotations alone

An `Instant` with `@Column(name="created_at")` hides time-zone storage specifics; re-verify SQL types and round-trips across Hibernate upgrades.

### 36.2. Test migrations on exact target DB versions

Older DB engines may lack `CREATE INDEX CONCURRENTLY`, generated columns, or modern constraint options—H2 tests never catch these differences.

### 36.3. Legacy rows can trigger errors post-upgrade

Stricter converters or enum handlers can crash on dirty rows tolerated by older versions—run data profiling prior to upgrades.

### 36.4. Rolling upgrades and cross-version compatibility

Verify both old and new versions read/write the transitional schema cleanly; even unchanged SQL column types break rolling nodes if serialization/converter formats shift.

## 37. Common Misconceptions

| Misconception | Reality |
|---|---|
| `@Entity` guarantees the DB table exists | Mappings never execute migrations |
| `@Entity(name="...")` sets the SQL table name | Sets JPQL name; `@Table` sets physical table name |
| `@Column(nullable=false)` guards all writers | DB requires real `NOT NULL` |
| `@Column(unique=true)` protects production alone | DB requires physical `UNIQUE` |
| `@ManyToOne` guarantees a DB FK exists | Inspect the catalog for physical FKs |
| `@OneToOne` implies a valid unique FK | Verify DB constraints |
| `@Version` protects native SQL writes | External writers can bypass version checks |
| `@Enumerated(STRING)` reads old integer ordinals | Requires data migration |
| `@Column(length=50)` guarantees all Java len≤50 Unicode fits | DB byte/char limits differ |
| `@Column(columnDefinition="jsonb")` serializes JSON automatically | Needs explicit type/converter mapping |
| `@Index` forces optimizer index usage | Planner decides dynamically |
| `validate` proves all `UNIQUE`/FK/`CHECK`/indexes match | Checks limited structural rules only |
| Hibernate auto-DDL tests prove prod Flyway works | Auto-generated schemas diverge from migrations |
| `em.persist` returning means DB row committed | Constraint errors surface at `flush`/`commit` |
| `@MappedSuperclass` owns its own DB table | Shares columns onto concrete subclass tables |
| `@Embeddable` creates its own table | Attributes flatten onto owning tables |
| `@JoinColumn(name="customer_id")` lives on `Customer` | FK lives on the owning table |
| DB `DEFAULT` replaces JPA's explicit `NULL` | Defaults apply mainly when columns are omitted |
| Clean migration history guarantees zero drift | Manual DB edits bypass history |
| Zero runtime errors means legacy data is valid | Dirty rows crash only when touched |

## 38. Diagnostic Scenario 1: Missing Column After Deployment

Scenario:

```text
Updated entity adds SalesOrder.externalSource.
Code deployed ahead of the migration.
GET /orders/101 fails with "column external_source does not exist".
```

### 38.1. Diagnose

Verify:

1. Which artifact and entity version are deployed?
2. Which table does the emitted `SELECT` reference for `external_source`?
3. Connection target and `sales` schema?
4. Does the catalog list the column?
5. What migration version ran?

### 38.2. Remediate

Run the controlled migration or roll back to the compatible app release; never flip on `ddl-auto=update` in production. For zero-downtime rollouts, expand schemas ahead of code.

### 38.3. Prevent recurrence

Add CI suites running migrations → Hibernate `validate` → `SELECT` smoke tests, plus release gates confirming schema readiness.

## 39. Diagnostic Scenario 2: Unique Annotation Exists Yet Duplicates Commit

```java
@Table(
    uniqueConstraints = @UniqueConstraint(
        name = "uq_orders_tenant_code",
        columnNames = {"tenant_id", "order_code"}
    )
)
```

Production stores 2 orders sharing tenant and code.

### 39.1. Possible causes

- Migration omitted the constraint.
- Constraint created on the wrong table or schema.
- Constraint dropped manually.
- Nullable business key columns allowing `NULL` duplicates.
- Collation/case differences vs business rules.
- Records actually differ subtly in normalization/whitespace across tenant IDs.

### 39.2. Inspect

```sql
SELECT tenant_id, order_code, COUNT(*)
FROM sales.sales_orders
GROUP BY tenant_id, order_code
HAVING COUNT(*) > 1;
```

Query `pg_constraint`/`pg_indexes` to read live constraint definitions—never stop at grepping Java code.

### 39.3. Fix

Reconcile duplicate rows, deploy a properly scoped unique migration, test concurrent inserts, and monitor DB errors. Application `existsBy...` pre-checks never replace DB constraints.

## 40. Diagnostic Scenario 3: Monetary Amounts Shift on Round-Trip

JPA:

```java
@Column(precision = 15, scale = 2)
private BigDecimal totalAmount;
```

Real DB:

```sql
total_amount NUMERIC(12, 0)
```

### 40.1. Symptoms

`123.45` silently rounds/truncates to `123` or rejects writes depending on DB/config—hidden when tests only pass whole numbers.

### 40.2. Verify

Inspect `numeric_precision`/`numeric_scale`, test saving `BigDecimal("123.45")` and reloading in a new `EntityManager`, and verify rounding policies.

### 40.3. Fix

Plan a type-altering migration considering existing values, `ALTER TABLE` rewrite cost, locks, and cutover strategy under live writes.

## 41. Diagnostic Scenario 4: Duplicate User-Role Links

Entity:

```java
@ManyToMany
private Set<Role> roles;
```

DB join table lacks `UNIQUE(user_id,role_id)`.

### 41.1. Why duplicates occur

`Set` deduplicates only within one in-memory Java instance; concurrent requests and JDBC writers still insert duplicates, and faulty `equals`/`hashCode` breaks `Set` assumptions too.

### 41.2. Fix

Verify ownership/`@JoinTable` names, clean duplicate links, enforce composite PK/unique on the join table, and add two-transaction concurrency tests.

## 42. Diagnostic Scenario 5: App Boots Cleanly Yet Queries Crawl

Mappings and Hibernate `validate` pass, yet index:

```sql
(tenant_id, status, created_at DESC)
```

is missing in production.

### 42.1. Symptoms

Tenant order lists take seconds on large tables with zero exceptions logged.

### 42.2. Verify

- Do generated filters and pagination match index design?
- Does the catalog show the index with exact column order?
- Does `EXPLAIN`/`EXPLAIN ANALYZE` reveal large sorts or sequential scans?
- Are table statistics up to date?
- Is tenant data distribution heavily skewed?
- Are N+1 queries or join-fetch row multiplication occurring?

### 42.3. Fix

Design workload-aligned indexes, roll out online/concurrently where supported, and measure read/write trade-offs—never expect bumping pool sizes to compensate for missing indexes.

## 43. Diagnostic Scenario 6: Sequence or Identity Mismatch

Source code:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE,
                generator = "order_seq")
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "sales.order_id_seq")
private Long id;
```

DB has:

```sql
id BIGINT GENERATED BY DEFAULT AS IDENTITY
```

without the named sequence.

### 43.1. Symptoms

Persist fails with sequence not found or permission denied; `SEQUENCE` mappings won't auto-switch to identity simply because the column has an identity clause.

### 43.2. Inspect

- Active ID strategy and provider dialect.
- Emitted sequence SQL.
- Exact sequence/schema names.
- Runtime user privileges.
- Sequence increment vs `allocationSize`.
- Current sequence value vs imported PKs.

### 43.3. Fix

Standardize on one explicit generator strategy, synchronize mappings and migrations, and verify full insert/flush/commit integration tests.

## 44. Diagnostic Scenario 7: Enum Renamed While Old DB Values Remain

Previously:

```java
enum OrderStatus {
    DRAFT, APPROVED, SHIPPED
}
```

Now:

```java
enum OrderStatus {
    DRAFT, PAID, SHIPPED
}
```

With `EnumType.STRING`, production rows still store `APPROVED`.

### 44.1. Effect

Hydrating `APPROVED` fails once the Java constant disappears, even though `status VARCHAR(20)` passes schema validation cleanly—**type validation misses value semantics**.

### 44.2. Fix

If `APPROVED → PAID` represents an exact equivalence, run an explicit data migration:

```sql
UPDATE sales.sales_orders
SET status = 'PAID'
WHERE status = 'APPROVED';
```

Otherwise keep transitional enum handling or follow business reconciliation workflows.

### 44.3. Rolling deployment

If v1 reads `APPROVED` while v2 reads `PAID`, an immediate overwrite breaks v1—keep a compatibility window accepting both during transition.

## 45. Diagnostic Scenario 8: Time-Zone Shift After Mapping Change

Code changes:

```java
private LocalDateTime createdAt;
```

to:

```java
private Instant createdAt;
```

while physical columns and stored rows represent naive wall-clock local times.

### 45.1. Symptoms

Users in Vietnam see order timestamps shifted by hours post-deploy, even though column `created_at` passes Hibernate validation.

### 45.2. Investigate

Verify:

- Do stored rows mean UTC instants or local wall-clock time?
- Original SQL type and JDBC/provider TZ settings?
- Session/DB/JVM time-zone configs?
- REST API serialization formats?
- How legacy timestamps migrate to the new semantics?

### 45.3. Test

Test round-trips around midnight/DST boundaries across differing JVM/session time zones rather than assuming local laptop time matches production.

## 46. Diagnostic Scenario 9: DB Column Has `DEFAULT` Yet JPA Still Hits `NOT NULL`

DB:

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT now()
```

Entity:

```java
@Column(name = "created_at", nullable = false)
private Instant createdAt;
```

Code omits setting `createdAt`, so JPA sends:

```sql
INSERT INTO sales.sales_orders (
    tenant_id, order_code, created_at, ...
) VALUES (?, ?, NULL, ...);
```

### 46.1. Why the DB default didn't fire

SQL defaults typically trigger only when `INSERT` **omits the column**, not when `NULL` is passed explicitly—failing the `NOT NULL` constraint.

### 46.2. Three clean design choices

1. Application populates `createdAt` before persisting (constructor/`@PrePersist` with explicit clock).
2. DB generates the timestamp while mapping marks column `insertable`/generated properly so JPA omits it and reads generated values back.
3. Use triggers/defaults per DB contract paired with provider-specific refresh/generation support.

Never let app code and DB defaults overwrite timestamps inconsistently without clear authority.

### 46.3. Test

Persist without manually assigning `createdAt` inside a real transaction, flush/commit, and reload to assert the expected value—reading annotations alone proves nothing.

## 47. End-to-End Schema Mismatch Investigation Workflow

When encountering mysterious persistence errors:

<escape>1.</escape> **Establish concrete context:** app version, request/command, tenant, DB host/schema, transaction scope.

<escape>2.</escape> **Capture error signals:** exception chain, SQLState, sanitized SQL (no sensitive bind values), failure point (`persist`/`flush`/`commit`).

<escape>3.</escape> **Inspect effective mapping:** entity class, `@Table`/`@Column`/`@JoinColumn`, inherited/embedded overrides, converters, provider overrides.

<escape>4.</escape> **Inspect physical schema:** catalog tables, columns, types, nullability, PK/FK/`UNIQUE`/indexes/defaults.

<escape>5.</escape> **Classify discrepancy:** naming, structural, data-level, or behavioral drift?

<escape>6.</escape> **Profile data:** `NULL`s, duplicates, orphans, enum constants, numeric/temporal outliers.

<escape>7.</escape> **Reproduce cleanly:** production-like test DB, real migrations, real transactions and SQL.

<escape>8.</escape> **Design remediation:** migration, backfill, code mapping, compatibility window, index build, data cleanup.

<escape>9.</escape> **Add protective tests:** runtime CRUD, DB constraints, concurrency, catalog checks, performance benchmarks.

<escape>10.</escape> **Deploy and monitor:** migration history, latency, error metrics, locks, rollback/forward-fix readiness.

### 47.1. Never patch the live DB hastily without diagnosing root cause

Relaxing `NOT NULL` or dropping a constraint just to "unblock inserts" destroys invariants. Diagnose the domain/mapping/migration mismatch properly.

### 47.2. Never edit only the annotation and close the ticket

When migrations own schemas, editing annotations alone leaves the DB untouched. Deliver aligned code, migrations, and tests together.

### 47.3. Never ship a migration ignoring older running pods

Check cross-version rolling compatibility and external consumers before renaming, dropping, or converting types.

### 47.4. Restricted catalog permissions in production?

Use dedicated monitoring, DBA, or CI roles to inspect metadata safely—never grant runtime apps arbitrary DDL permissions to "self-heal" drift.

## 48. SQL Toolkit for Schema Investigation

Illustrative PostgreSQL queries for schema `sales`; review carefully before running against live databases.

### 48.1. Find duplicate business keys

```sql
SELECT tenant_id, order_code, COUNT(*) AS n
FROM sales.sales_orders
GROUP BY tenant_id, order_code
HAVING COUNT(*) > 1;
```

### 48.2. Find orders missing valid customers

```sql
SELECT o.id, o.customer_id
FROM sales.sales_orders o
LEFT JOIN sales.customers c
  ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

### 48.3. Audit unexpected enum values

```sql
SELECT status, COUNT(*)
FROM sales.sales_orders
GROUP BY status
ORDER BY status;
```

### 48.4. Inspect numeric precision and scale

```sql
SELECT
    column_name,
    numeric_precision,
    numeric_scale
FROM information_schema.columns
WHERE table_schema = 'sales'
  AND table_name = 'sales_orders'
  AND column_name = 'total_amount';
```

### 48.5. Inspect composite unique constraints

```sql
SELECT conname, pg_get_constraintdef(oid) AS ddl
FROM pg_constraint
WHERE conrelid = 'sales.sales_orders'::regclass
  AND contype = 'u';
```

### 48.6. Inspect indexes

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'sales'
  AND tablename = 'sales_orders'
ORDER BY indexname;
```

### 48.7. Inspect all constraints

```sql
SELECT conname, contype, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'sales.sales_orders'::regclass;
```

### 48.8. Confirm active DB, schema, and user

```sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema_name,
    current_user AS database_user;
```

In multi-tenant apps, results depend on connection routing, `search_path`, and per-transaction overrides—never substitute this for tenant authorization verification.

## 49. Practice Exercises

### Exercise 1 — Spot column discrepancies

Entity:

```java
@Column(name = "sku", nullable = false, length = 80)
private String sku;
```

DB:

```sql
sku VARCHAR(40) NULL
```

**Task:** list both mismatches, risks to existing data, and needed migrations. Why isn't editing the annotation enough?

### Exercise 2 — Table name vs entity name

`@Entity(name="Order") @Table(name="sales_orders", schema="sales")`. Explain which name JPQL uses, which SQL uses, and how to check connection targets upon "relation not found."

### Exercise 3 — Property access

A class places `@Id` on a getter yet `@Column(name="created_at")` on a field. Explain access-mode mismatch risks and fix annotation placement/`@Access`.

### Exercise 4 — Nullability

DB defines `external_source NOT NULL` with no default; entity omits that field. Explain why `persist` fails even with all Java fields populated.

### Exercise 5 — Numeric precision

Entity maps `BigDecimal amount` with `precision=15, scale=2`; DB uses `NUMERIC(8,0)`. Write a persist/commit/reload test catching rounding/range truncation plus a migration proposal.

### Exercise 6 — Temporal mapping

Migrating from `LocalDateTime` to `Instant`. List all DB/JDBC/provider time-zone settings to inspect and boundary tests across DST changes.

### Exercise 7 — Enum data migration

`@Enumerated(EnumType.STRING)` previously stored `APPROVED`, now only `PAID` exists. Design legacy data audits, a compatibility window, and safe migration.

### Exercise 8 — Foreign keys

`@ManyToOne @JoinColumn(name="customer_id")` while the DB lacks an FK. Write SQL locating orphan orders and a migration adding the FK safely post-cleanup.

### Exercise 9 — Composite uniqueness

Requirement: `(tenant_id,order_code)` unique. DB enforces unique `order_code` alone. Describe a failing cross-tenant scenario, catalog check, and migration fix.

### Exercise 10 — `IDENTITY` vs `SEQUENCE`

Entity specifies `GenerationType.SEQUENCE` (`sequenceName="sales.order_seq"`) while the DB column is identity-generated. Reconcile mapping and schema cleanly and write an ID-generation smoke test.

### Exercise 11 — Sequence lag post-import

A bulk import loaded high PK IDs without advancing the sequence. Propose verifying generator state and resynchronizing it safely under concurrent inserts.

### Exercise 12 — Optimistic locking

Entity declares `@Version Long version`, while legacy rows have `NULL` and a batch job ignores `version`. Design backfills and writer alignment rules.

### Exercise 13 — Join tables

`UserAccount.roles` uses `@ManyToMany`. DB lacks `UNIQUE(user_id, role_id)`. Explain why `Set<Role>` fails under concurrency and write a two-transaction DB integrity test.

### Exercise 14 — Collection tables

`@ElementCollection Set<String> tags` stored in `product_tags`. Specify columns, FK, unique pair, and index candidates for "tags of product" and "products having tag X."

### Exercise 15 — Secondary tables

`CustomerAccount` stores `biography` in `customer_profiles`, yet an index on `biography` sits on `@Table(name="customer_accounts")`. Fix the mapping and reconcile both tables.

### Exercise 16 — Embedded address

`Address.city` is overridden to `billing_city` and `shipping_city`. List physical columns needed and explain why no `Address` table exists.

### Exercise 17 — `SINGLE_TABLE`

`Payment` uses `SINGLE_TABLE`; `CardPayment` adds `card_last4`. Why would `NOT NULL` break `BankPayment` inserts? Propose discriminator-conditional DB `CHECK` or alternative models.

### Exercise 18 — `JOINED`

`Payment` uses `JOINED`, lacking an FK from `card_payments.id` to `payments.id`. Explain orphan-row risks and catalog checks.

### Exercise 19 — `TABLE_PER_CLASS`

Business mandates globally unique `reference_code` across all payment subtypes while each subtype owns its own table. Explain why per-table unique keys fail and design a schema-level fix.

### Exercise 20 — Converters

`CurrencyCodeConverter` outputs `String`, yet the DB switched the column to integer. Write a round-trip test and data conversion plan.

### Exercise 21 — Data profiling

Write SQL auditing `NULL`s, duplicates, orphan customer IDs, enum strings, and numeric outliers on `orders`. Identify steps needing human reconciliation.

### Exercise 22 — Schema validation limits

Enable `hibernate.hbm2ddl.auto=validate` in tests and list mismatches it catches vs invariants it **cannot guarantee** (`UNIQUE`, FK, indexes, `CHECK`, dirty rows).

### Exercise 23 — Generated DDL vs migrations

Compare provider-generated DDL against Flyway schemas, documenting intentional differences for partial indexes, triggers, and `CHECK` constraints.

### Exercise 24 — Zero-downtime column addition

Add `source_system NOT NULL` while multiple app versions write concurrently. Design phased expand/backfill/enforce/contract releases without breaking v1.

### Exercise 25 — Dropping columns safely

New app drops `legacy_code`, while legacy reports still query it. Design usage audits and compatibility checks before physical `DROP COLUMN`.

### Exercise 26 — Index ordering

`@Table(indexes=@Index(columnList="tenant_id,status,created_at DESC"))`, while prod has `(status,created_at,tenant_id)`. Inspect `EXPLAIN` and analyze workload impact.

### Exercise 27 — Constraint naming mismatches

Entity expects `uq_orders_tenant_code`; DB defines `uq_order_code`. Inspect definitions to separate pure naming diffs from semantic diffs, and decouple error mapping cleanly.

### Exercise 28 — Multi-tenant schema versions

In schema-per-tenant, tenant A ran V42 while tenant B remains on V41. Design deployment gates and version coverage reports preventing v2 traffic from hitting unmigrated schemas.

### Exercise 29 — Hibernate upgrade audit

A Hibernate upgrade alters `UUID`/temporal mapping behavior. Outline a pre-deploy migration and verification checklist.

### Exercise 30 — Full integration verification

On a PostgreSQL test DB:

1. Run migrations.
2. Boot JPA with schema validation.
3. Persist valid `SalesOrder`, commit, and reload.
4. Test duplicate tenant+code and invalid FK rejection.
5. Test concurrent optimistic version conflicts across two transactions.
6. Introspect columns, constraints, and indexes.
7. Compare list query plans.

Document expected evidence proving mapping-schema compatibility.

## 50. Self-Check Questions

**1. Are entity models and physical schemas completely identical?**

No. Entity metadata maps object models; physical schemas hold live DB structures and constraints. Both must stay semantically compatible.

**2. Does `@Entity(name="Order")` change the SQL table name?**

No; `@Entity(name=...)` sets the JPQL entity name, whereas `@Table(name=...)` sets the table name.

**3. Does `@Column(name="order_code")` prove that column exists in the DB?**

No. Verify executed migrations and the database catalog.

**4. Does `@Column(nullable=false)` create a guaranteed DB `NOT NULL`?**

No. It is mapping/DDL-generation metadata; confirm the physical `NOT NULL` constraint.

**5. What happens if the DB holds an unmapped `NOT NULL` column with no default?**

`INSERT` fails because the provider omits a required column.

**6. Must DB `VARCHAR` column names match Java field names literally?**

No; explicit mappings, naming strategies, and overrides decouple them.

**7. What determines whether an `@Entity` uses field or property access?**

Placement of `@Id`/`@Access` and JPA access rules.

**8. Does `@Transient` create an SQL column?**

No; it excludes the field from persistence.

**9. Which SQL aspects must align for `BigDecimal`?**

`DECIMAL`/`NUMERIC` type, precision, scale, value range, and rounding semantics.

**10. Do `Instant` and `LocalDateTime` share identical semantics?**

No; `Instant` marks a point on the timeline, whereas `LocalDateTime` carries no zone or offset.

**11. Can `@Enumerated(EnumType.STRING)` hydrate legacy integer ordinals?**

Not by default; migrate stored values first.

**12. How does `@Convert` affect schema reconciliation?**

Verify SQL types and stored values against the post-converter representation, not raw Java types.

**13. Does `@Id Long id` automatically mean `AUTO_INCREMENT` in the DB?**

No. Check the explicit `@GeneratedValue` strategy separately.

**14. What schema structure fits `GenerationType.IDENTITY`?**

A compatible DB identity/auto-increment mechanism supported by the provider/dialect.

**15. What must be verified for `@SequenceGenerator`?**

Sequence name/schema, existence, permissions, increment/`allocationSize`, and current value state.

**16. Does a generated ID prove the transaction committed?**

No. The transaction can still roll back.

**17. What is `@Version`?**

JPA optimistic locking metadata requiring compatible DB columns and write cooperation.

**18. Do native SQL `UPDATE`s automatically increment JPA version columns?**

Never assume so; non-ORM writers must explicitly follow version semantics.

**19. Can `@ManyToOne` lack a physical DB foreign key?**

Yes, when migrations omit the constraint; Java mappings never prove physical FKs exist.

**20. Which table holds the FK for `@ManyToOne`?**

Typically the owning table holding the join column.

**21. Does `@OneToMany(mappedBy=...)` require an FK column on the parent table?**

No; the FK resides on the child owning side.

**22. Is `CascadeType.REMOVE` identical to DB `ON DELETE CASCADE`?**

No. Entity lifecycle cascading and DB referential actions are separate mechanisms.

**23. Does Java `Set<Role>` prevent duplicate join-table rows across concurrent transactions?**

No. Enforce uniqueness via DB primary or unique keys.

**24. Where does `@ElementCollection` normally store values?**

In a separate collection table configured via `@CollectionTable`.

**25. Does `@SecondaryTable` require its own physical table?**

Yes; entity state spans the primary and secondary tables linked by primary key joins.

**26. Does `@Embeddable` get its own table?**

Not by default; its fields flatten into owning entity or collection tables.

**27. Does `@AttributeOverride` change physical column names?**

Yes. Reconcile against post-override effective column names.

**28. Does `@MappedSuperclass` have its own DB table?**

No; it shares mappings down to concrete entity subclass tables.

**29. Where do subtype fields live under `SINGLE_TABLE`?**

In one shared table alongside a discriminator, generally with nullable subtype columns.

**30. What requires verification in `JOINED` inheritance?**

Root and subclass tables plus matching PK/FK join keys.

**31. Do per-table uniques under `TABLE_PER_CLASS` guarantee global uniqueness across subtypes?**

Not by default; redesign schemas if global hierarchy uniqueness is needed.

**32. Does `@UniqueConstraint` block production duplicates if missing in the DB?**

No. Real DB constraints/indexes must enforce it.

**33. What do multi-tenant business keys typically need?**

Tenant-scoped uniqueness such as `UNIQUE(tenant_id, order_code)`.

**34. Why are application uniqueness pre-checks insufficient?**

Concurrent transactions pass pre-checks simultaneously; only DB `UNIQUE` stops races.

**35. Does `@Index` guarantee fast queries?**

No. Confirm optimizer selection via `EXPLAIN` and real workloads.

**36. Does Hibernate `ddl-auto=validate` verify every index?**

Never assume so; scope depends on provider/version and never replaces catalog assertions.

**37. Should Hibernate `ddl-auto=update` serve as production's migration tool?**

No. Use versioned migrations covering backfills, renames, locks, and rollbacks.

**38. Does `@Column(columnDefinition="jsonb")` configure JSON serialization automatically?**

No. Explicit JDBC/provider type handling is still required.

**39. Does a DB `DEFAULT` trigger when JPA passes explicit `NULL`?**

Normally no; SQL defaults trigger mainly when columns are omitted.

**40. How do you verify the live physical schema?**

Query `information_schema`, vendor catalogs, or JDBC `DatabaseMetaData` on the exact DB/schema.

**41. Which PostgreSQL catalog inspects unique and FK definitions?**

`pg_constraint` paired with `pg_get_constraintdef`.

**42. Which PostgreSQL view shows index definitions?**

`pg_indexes` or underlying system catalogs.

**43. Does `DatabaseMetaData.getColumns` report partial index predicates?**

No; use catalog queries dedicated to indexes/expressions.

**44. Do catalog checks replace performance benchmarks?**

No. Catalogs confirm DDL existence, not query planner adoption or SLOs.

**45. How does data profiling complement schema validation?**

Surfaces duplicates, `NULL`s, orphans, invalid enums, and semantic anomalies hidden from DDL diffs.

**46. Does migration history prove zero manual drift?**

No. Out-of-band DBA/manual SQL can mutate schemas undetected by history tables.

**47. Do H2 auto-generated tests suffice for PostgreSQL production?**

Not when PostgreSQL types, constraints, partial indexes, or SQL migrations matter.

**48. Why must integration tests execute full `persist`/`flush`/`commit`?**

Many mapping and constraint failures surface only during SQL execution or transaction commit.

**49. Should you keep using the same `EntityManager` after a flush constraint failure?**

No. Roll back the broken transaction and start a clean persistence context.

**50. What does `expand-backfill-enforce-contract` achieve?**

Evolves schemas safely across rolling releases while preserving compatibility, data integrity, and safe constraint activation.

**51. Is every extra unmapped DB column a bug?**

No; yet an unmapped `NOT NULL` column lacking a default breaks JPA `INSERT`s.

**52. Is a missing index equivalent to a missing unique constraint?**

No. Missing indexes hurt performance; missing unique constraints compromise data integrity.

**53. When DB enum values diverge from Java enums, is editing annotations enough?**

No; data migrations and compatibility planning are needed.

**54. When altering time-zone mappings, does checking SQL column types suffice?**

No; verify stored data meaning, provider/JDBC TZ settings, connections, and round-trips.

**55. Does `updatable=false` enforce immutability inside the database?**

No. It only omits the column from JPA `UPDATE` SQL.

**56. Does a valid JPA entity guarantee table-wide uniqueness?**

No. Bean Validation and annotations never replace DB `UNIQUE`.

**57. Can code and schema migrations deploy in arbitrary order?**

No. Plan compatibility and sequencing explicitly per release.

**58. When drift surfaces, what comes first?**

Verify business invariants, live physical schema, existing data state, and runtime SQL before choosing code, migration, or data fixes.

**59. What constitutes "intentional divergence"?**

DB features like partial unique indexes, triggers, or `CHECK`s lacking portable JPA annotations yet properly tracked in migrations and tests.

**60. What is the unifying rule?**

Reconcile **effective entity metadata → physical schema → existing data → runtime transactions**, rather than trusting compilation or startup alone.

## 51. Pre-Release Reconciliation Checklist

### 51.1. Mapping model

1. Identify all affected entities and tables.
2. Reconcile entity names vs table/schema names.
3. Verify access types (`FIELD`/`PROPERTY`/`@Access`).
4. Audit `@MappedSuperclass` and inheritance hierarchies.
5. Audit embeddables plus `@AttributeOverride`/`@AssociationOverride`.
6. Check `@Convert` and provider-specific type mappings.
7. Verify `@Id`, `@EmbeddedId`, `@IdClass`, and generators.

### 51.2. Physical schema

8. Confirm tables/views reside in the intended schema.
9. Verify physical column names match effective mappings.
10. Confirm SQL types, lengths, precision, and scale align.
11. Confirm `NULL`, `DEFAULT`, and generated-column behavior.
12. Verify primary keys and generator sequence state.
13. Verify FKs, referenced columns, and `ON DELETE`/`ON UPDATE` rules.
14. Confirm unique constraints match business scope, `NULL`, and collation rules.
15. Confirm required `CHECK` constraints and triggers exist.
16. Verify indexes, partial predicates, and expressions match query workloads.
17. Verify quoting, casing, privileges, and `search_path`.

### 51.3. Data and behavior

18. Verify zero legacy `NULL`s/duplicates block migrations.
19. Clean up orphan references and stale enum values.
20. Verify numeric, Unicode, and temporal round-trips match business precision/TZ contracts.
21. Confirm optimistic versioning and external writers stay consistent.
22. Test `persist`/`flush`/`commit`/read/update/delete on a production-like DB.
23. Verify `UNIQUE`/FK/`NOT NULL`/`CHECK` rejections directly in DB tests.
24. Inspect query plans, latencies, and index write amplification.
25. Confirm clean error rollbacks and safe SQL/validation exception mapping.

### 51.4. Deployment

26. Peer-review migration versions and DDL.
27. Prepare legacy backfill and reconciliation plans.
28. Confirm lock profiles, timeouts, and online indexing strategies.
29. Confirm rolling compatibility across coexisting app versions.
30. Verify rollback, forward-fix, and backup/restore plans.
31. Schedule post-migration catalog checks.
32. Enforce readiness gates verifying minimum schema versions.
33. Audit all affected tenant schemas and consuming services.
34. Run production's full migration chain in CI.
35. Monitor error rates, locks, and p95 latencies post-rollout.

## 52. Summary

**Reconciling the entity model against the real database schema** goes far beyond comparing Java field names to SQL columns. It verifies **the complete data contract** across Java objects, JPA providers, physical RDBMSs, migrations, existing rows, and runtime transactions.

Key takeaways:

1. **Entity metadata is not the physical schema.** `@Table`/`@Column`/`@UniqueConstraint`/`@Index` declare intent; live objects exist only once migrations/DDL deploy them.
2. **Consult the catalog as DB truth.** Inspect `information_schema`, vendor catalogs, and `DatabaseMetaData` across tables, columns, types, PKs, FKs, uniques, indexes, and defaults.
3. **Compare semantics, not literal DDL text.** Differing SQL types can behave identically via dialects, while identical SQL types can hide differing time zones, collations, nullability, or business units.
4. **Account for complex mappings.** `@ManyToOne`, `@ManyToMany`, `@ElementCollection`, `@SecondaryTable`, embeddables, converters, and inheritance change physical table/column placement.
5. **Align PKs, generators, and versions.** `IDENTITY`, `SEQUENCE`, composite IDs, and `@Version` need matching schemas, grants, generator high-water marks, and cooperative writers.
6. **DB constraints guard truth across every writer.** `NOT NULL`, `UNIQUE`, FK, and `CHECK` must live in the DB rather than only annotations or pre-checks.
7. **Indexes serve performance, not invariants.** Align column ordering to query workloads and verify with `EXPLAIN`; `@Index` never forces planner selection.
8. **Hibernate `validate` helps yet stays incomplete.** Pair it with migrations, catalog assertions, and integration tests.
9. **Data profiling is vital before altering populated tables.** Schema validation misses `NULL`s, duplicates, orphans, stale enums, precision mismatches, and time-zone bugs.
10. **Production changes need compatibility staging.** Expand–backfill–enforce–contract protects multi-version rollouts, downtime budgets, and rollbacks.
11. **Test on production-like databases.** Execute real migrations, verify the catalog, run full `persist`/`flush`/`commit`/reload cycles, test constraints, concurrency, and query plans.
12. **Never patch schemas blindly after an exception.** Trace exact root causes across mappings, schemas, data, and transactions first.

Summary diagram:

```text
Business rules
    |
    +--> JPA entity metadata
    |       (tables/fields/relations/types)
    |
    +--> Versioned database migrations
            (DDL, backfill, constraints, indexes)
                  |
                  v
         Physical DB schema + existing data
                  |
                  v
         JPA runtime SQL + transactions
                  |
                  v
         Integration tests + catalog/plan checks
                  |
                  v
         Evidence of compatibility
```

**Core principle to remember:** *Never conclude entities and databases agree simply because code compiles or the app boots. Inspect effective mappings, verify deployed catalogs, profile existing rows, and prove behavior through real transactions on a faithful database.*
