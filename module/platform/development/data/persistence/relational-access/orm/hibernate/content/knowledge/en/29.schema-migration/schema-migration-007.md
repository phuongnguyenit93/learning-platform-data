# Column Types, Sequences, Constraints, Indexes, and Dialect Capabilities

A Hibernate entity does not exist in isolation from the database. When Java declares `String`, `BigDecimal`, `UUID`, `Instant`, `@ManyToOne` relationships, or a `@GeneratedValue` strategy, Hibernate must translate those declarations into **SQL data types, primary keys, foreign keys, sequences, constraints, and statements compatible with the DBMS**. Part of this work happens through the **Dialect**, yet not every schema design decision can or should be handed over to Hibernate automation.

Example:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, precision = 19, scale = 4)
    private BigDecimal total;

    @Column(nullable = false, length = 40, unique = true)
    private String orderCode;
}
```

From this mapping, Hibernate can propose a table with a primary key column, a decimal column, a string column, and a sequence. Even so, critical questions still require active decisions:

- Is `BigDecimal(19,4)` stored as `NUMERIC`, `DECIMAL`, or another database type?
- Are sequences actually supported by the DBMS, or must Hibernate use another ID mechanism?
- Does `@SequenceGenerator`'s `allocationSize` match the sequence in the database?
- What constraint does `unique=true` create, what is its name, and how does it treat `NULL`?
- Which indexes support frequent queries and match column ordering?
- Can production schemas be upgraded with `ddl-auto=update`, or must versioned migrations be used?
- When switching from PostgreSQL to MySQL, which DDL must be rewritten?
- If Hibernate reports `Schema-validation: wrong column type`, is the data actually wrong or merely represented differently?

This lesson explains how to reason from Java mappings to physical schemas, the capabilities and limits of Hibernate Dialects, and how to manage **schema evolution** safely using migrations.

## 1. Three Mapping Layers to Distinguish

A Java field passes through multiple layers:

```mermaid
flowchart TD
    A["Java property / entity mapping"] --> B["Hibernate Java type + JDBC/SQL type resolution"]
    B --> C["Dialect and SQL generation"]
    C --> D["Physical database column, constraint, sequence, index"]
    D --> E["JDBC driver / query execution"]
    E --> A
```

Example:

```java
@Column(precision = 19, scale = 4)
private BigDecimal totalAmount;
```

The Java layer is `java.math.BigDecimal`. Hibernate chooses an appropriate JDBC or SQL type code/descriptor. The Dialect uses its knowledge of the DBMS to choose the DDL type name, potentially generating a `NUMERIC(19,4)`, `DECIMAL(19,4)`, or another compatible representation.

**Java type does not equal SQL column type.** `String` can be stored in `VARCHAR`, `CHAR`, `CLOB`, `NVARCHAR`, or `TEXT`; `UUID` can be stored as native UUID, binary, or character representation depending on mapping/Dialect.

### 1.1. Four Sources Defining the Schema

| Source | Responsibility |
|---|---|
| Entity annotations and XML mappings | Describe entities, columns, relationships, generators |
| Hibernate type system | Select Java/JDBC conversions and SQL type codes |
| Dialect | Render DDL/SQL per DBMS, SQL capabilities, and strategies |
| Migration scripts / DBA | Create and evolve the actual physical schema with control |

When letting Hibernate generate the schema, mappings and Dialect strongly shape DDL. In production deployments with Flyway/Liquibase, **migrations are the record of actual schema changes**, and Hibernate mappings must stay compatible with that schema.

### 1.2. Schema Generation Is Not Schema Design

Auto-generated DDL can create tables and keys from mappings, but it does not fully understand:

- Workload characteristics and index selectivity.
- Zero-downtime migration requirements.
- Data backfills across millions of records.
- Legacy naming and data outside the ORM.
- Security, partitioning, replication, and storage options.
- Foreign-key deferrability and specialized indexes.
- Data transformation rules between old and new columns.

Use Hibernate schema generation for initializing test environments and comparing mappings; do not treat it as a complete production migration system.

## 2. Unified Business Example

Suppose we have `Customer`, `PurchaseOrder`, and `OrderLine`:

```mermaid
erDiagram
    CUSTOMERS ||--o{ PURCHASE_ORDERS : places
    PURCHASE_ORDERS ||--o{ ORDER_LINES : contains
    CUSTOMERS {
        bigint id PK
        varchar email UK
        varchar display_name
    }
    PURCHASE_ORDERS {
        bigint id PK
        bigint customer_id FK
        varchar order_code UK
        decimal total_amount
        timestamp created_at
    }
    ORDER_LINES {
        bigint id PK
        bigint order_id FK
        varchar sku
        int quantity
    }
```

Example mapping:

```java
@Entity
@Table(
    name = "customers",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_customers_email",
            columnNames = "email"
        )
    }
)
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "customer_seq_gen")
    @SequenceGenerator(
        name = "customer_seq_gen",
        sequenceName = "customer_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, length = 254)
    private String email;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected Customer() {}
}

@Entity
@Table(
    name = "purchase_orders",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_purchase_orders_code",
            columnNames = "order_code"
        )
    },
    indexes = {
        @Index(
            name = "ix_orders_customer_created",
            columnList = "customer_id, created_at"
        ),
        @Index(
            name = "ix_orders_status_created",
            columnList = "status, created_at"
        )
    }
)
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "purchase_order_seq_gen")
    @SequenceGenerator(
        name = "purchase_order_seq_gen",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "order_code", nullable = false, length = 40)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private OrderStatus status;

    @Column(name = "total_amount",
            nullable = false, precision = 19, scale = 4)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_orders_customer")
    )
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}
}

@Entity
@Table(
    name = "order_lines",
    indexes = {
        @Index(
            name = "ix_order_lines_order",
            columnList = "order_id"
        )
    }
)
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "order_line_seq_gen")
    @SequenceGenerator(
        name = "order_line_seq_gen",
        sequenceName = "order_line_seq",
        allocationSize = 50
    )
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "order_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_lines_order")
    )
    private PurchaseOrder order;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}
}
```

The mapping above illustrates JPA constructs. A real application needs getters, constructors/domain methods, transaction handling, and proper imports; each `public` entity typically sits in its own file.

Do not assume equivalent SQL scripts look identical across PostgreSQL, MySQL, Oracle, and SQL Server. The following sections point out where Dialects create differences.

## 3. Column Types: `String`, `VARCHAR`, `CHAR`, `TEXT`, `CLOB`

Hibernate looks at `String` and mapping metadata to pick an appropriate SQL type.

### 3.1. `@Column(length)`

```java
@Column(name = "order_code", nullable = false, length = 40)
private String orderCode;
```

In many DBMSs, the DDL corresponds to:

```sql
order_code VARCHAR(40) NOT NULL
```

`length = 40` is a mapping column-length requirement, not a substitute for API/domain validation. Nor does it guarantee uniform string/Unicode length measurement across DBMSs: some engines count characters, while others restrict byte length or depend on character set/collation.

### 3.2. `@Column` Differs from Bean Validation

```java
@NotBlank
@Size(max = 40)
@Column(nullable = false, length = 40)
private String orderCode;
```

Three layers have distinct responsibilities:

- `@NotBlank` and `@Size` can validate at the Java validation layer when a validation framework is active.
- `@Column(nullable = false, length = 40)` supplies schema metadata to the ORM.
- Database `NOT NULL` and `VARCHAR(40)` constrain data regardless of whether requests go through Hibernate or another writer, per DBMS semantics.

Hibernate Validator can integrate certain validation metadata with DDL generation if configured; however, **never depend solely on Bean Validation to ensure production schemas have proper constraints**.

### 3.3. `@Lob` and Large Text Data

```java
@Lob
private String description;
```

Typically represents a character large object, yet the physical SQL type may be `CLOB`/`TEXT`/another LOB representation depending on Dialect. Do not assume `@Lob` is always `TEXT` on every database, and do not use `@Lob` solely to "avoid `VARCHAR` limits" when a DBMS has a dedicated text type with better semantics.

Some DBMSs/drivers have special streaming, locator, and transaction-scope semantics for LOBs. If an application reads many very large blobs/texts, consider separating tables or using object storage instead of eager-loading them with the entity.

### 3.4. Nationalized Strings

Hibernate offers `@Nationalized` for mappings needing nationalized character types per DBMS capabilities:

```java
@Nationalized
@Column(length = 120)
private String displayName;
```

The Dialect may choose `NVARCHAR`/`NCHAR` or a matching representation. Check the database's character set/Unicode support before adding the annotation; on DBMSs where `VARCHAR` already supports Unicode per collation/encoding, switching to a different column type may be unnecessary.

### 3.5. Avoid Gratuitous `columnDefinition`

```java
@Column(columnDefinition = "text")
private String description;
```

`columnDefinition` passes a raw SQL fragment to DDL; it can help when a vendor-specific type is needed. However:

- `text` has different semantics across DBMSs.
- The validator may need to compare against the actual type.
- The SQL fragment may not run on another database.
- Changing the type later requires a migration.

Prefer portable metadata such as `length`, `precision`/`scale`, or specialized Hibernate type annotations when appropriate. Use `columnDefinition` only after deliberately committing to a physical DBMS contract.

## 4. Numeric: `BIGINT`, `INTEGER`, `DECIMAL`, and Floating Point

### 4.1. Integers

| Java Type | Common SQL Types | Notes |
|---|---|---|
| `short` / `Short` | `SMALLINT` | Limited range |
| `int` / `Integer` | `INTEGER`/`INT` | Used for quantities, bounded status numbers |
| `long` / `Long` | `BIGINT` | Typically suitable for IDs, large counters |
| `BigInteger` | `NUMERIC`/`DECIMAL` per Dialect | Specify range/precision explicitly when needed |
| `boolean` / `Boolean` | `BOOLEAN`, `BIT`, `NUMBER`, `TINYINT`... | Representation depends on Dialect |

Physical SQL types may vary in name and behavior even while Hibernate JDBC mapping remains accurate. Do not force all booleans to `BOOLEAN` if a DBMS lacks a native boolean type.

### 4.2. `BigDecimal` and Precision/Scale

```java
@Column(
    name = "total_amount",
    precision = 19,
    scale = 4,
    nullable = false
)
private BigDecimal totalAmount;
```

General meaning of `DECIMAL(19,4)`:

- **Precision**: up to 19 significant digits total.
- **Scale**: 4 digits after the decimal point.
- Integer part typically holds up to 15 digits under standard `DECIMAL` semantics.

Example:

```text
123456789012345.6789  -> 19 digits, scale 4
1234567890123456.7890 -> 20 digits, may overflow precision
```

Never use `double` for monetary values requiring exact decimal arithmetic; `double` is binary floating-point and introduces representation rounding errors.

### 4.3. `@Digits` and `@Column`

```java
@Digits(integer = 15, fraction = 4)
@Column(precision = 19, scale = 4)
private BigDecimal totalAmount;
```

`@Digits` belongs to Bean Validation, handling application-layer validation; `@Column` is for mapping/DDL. Database `DECIMAL` remains the final constraint against external writers.

### 4.4. Changing Precision/Scale Requires a Data Migration

If a schema currently stores `DECIMAL(12,2)` and wants to move to `DECIMAL(19,4)`, verify:

- Does it affect indexes/storage?
- Do existing data values remain intact?
- Are stored procedures/ETL affected?
- Does reading/writing code need rounding policy updates?
- Does the database support direct `ALTER COLUMN` or require a table rebuild?

Editing an annotation and booting with `ddl-auto=update` is not a controlled data migration strategy.

## 5. Temporal Types: `DATE`, `TIME`, `TIMESTAMP`, and Timezones

Common Java types:

| Java Type | Meaning | Commonly Considered SQL Storage |
|---|---|---|
| `LocalDate` | Calendar date without timezone | `DATE` |
| `LocalTime` | Time of day without timezone | `TIME` |
| `LocalDateTime` | Date-time without timezone/offset | `TIMESTAMP` |
| `Instant` | Absolute point in time | `TIMESTAMP`/`TIMESTAMP WITH TIME ZONE` or normalized type |
| `OffsetDateTime` | Date-time + offset | Depends on timezone storage strategy |
| `ZonedDateTime` | Date-time + zone semantics | Requires intentional timezone storage |
| `java.util.Date`/`Calendar` | Legacy API | Has corresponding mapping/`@Temporal` rules |

Some SQL types like PostgreSQL `TIMESTAMP WITH TIME ZONE` do not store the original IANA timezone name; they represent an instant according to database semantics. Do not assume a `timestamptz` column can return the exact original `Asia/Ho_Chi_Minh` zone.

### 5.1. Designing Timestamps Soundly

For order creation time:

```java
@Column(name = "created_at", nullable = false)
private Instant createdAt;
```

Clarify:

- Actual database type per Hibernate release and Dialect.
- Connection/session timezone.
- How the application produces `Instant` (clock/provider).
- Timestamp precision (microseconds, milliseconds...).
- Migration when switching from `LocalDateTime` to `Instant`.
- Whether comparisons/sorting apply timezone semantics properly.

Recent Hibernate releases offer timezone storage strategies and `@TimeZoneStorage` for offset/zoned temporal types. Choose the strategy based on whether you need to preserve the **instant** or also the **offset/zone**; never force a single choice across every DBMS.

### 5.2. Temporal Precision

Some mappings/DDL allow specifying timestamp precision via corresponding Hibernate annotations/metadata. Physical DBMSs have their own precision limits and rounding rules. If the system calculates idempotency or optimistic concurrency using timestamps, test actual precision so two closely spaced timestamps do not round to the same value.

## 6. Enum, Boolean, UUID, JSON, and Specialized Data Types

### 6.1. `Enum.STRING` Is Preferable to `Enum.ORDINAL` for Many Domains

```java
public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    SHIPPED,
    CANCELLED
}

@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false, length = 24)
private OrderStatus status;
```

`EnumType.STRING` stores the enum name, avoiding bugs when constant order changes. `EnumType.ORDINAL` stores the ordinal/index; inserting an enum constant in the middle can cause old data to be misinterpreted.

However:

- Renaming an enum constant is a **data migration** if the database stores old values.
- DDL may use `VARCHAR`, `CHECK`, or native enum types depending on Hibernate version/Dialect.
- Systems with non-Java writers should treat enum values as a data contract, not merely Java constant names.

### 6.2. UUID

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
```

Compatible Jakarta Persistence versions support `GenerationType.UUID`; Hibernate also has release-specific UUID generators.

For UUID columns:

- PostgreSQL has a native `uuid` type.
- Some other DBMSs use `BINARY`/`VARBINARY`/`CHAR`/`VARCHAR`.
- Index size and key ordering depend on representation and ID generation algorithm.
- Hibernate `@JdbcTypeCode` or configuration can adjust the JDBC type when needed.

Do not hardcode `columnDefinition = "uuid"` if the application must run on a database lacking that SQL type.

### 6.3. JSON

Hibernate 6 supports explicit JSON mapping via:

```java
@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "attributes")
private Map<String, Object> attributes;
```

With imports:

```java
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
```

Requires a compatible serializer library on the classpath and a Dialect/driver that binds JSON appropriately. The physical column may be `JSON`/`JSONB` or another representation.

If targeting PostgreSQL specifically and needing a `jsonb` column:

```java
@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "attributes", columnDefinition = "jsonb")
private Map<String, Object> attributes;
```

that is a **vendor-specific** decision. On MySQL, `jsonb` is not the same type. DDL should be created by a migration for the target DBMS while checking that Hibernate mappings match the physical column.

JSON helps store variable structures, yet does not replace relational design when deep FKs/uniqueness/queries/indexes are needed.

### 6.4. Array

Some DBMSs such as PostgreSQL support SQL `ARRAY`. Hibernate can map Java arrays/collections to SQL `ARRAY` or other representations depending on Dialect/version. Do not assume:

```java
private String[] tags;
```

will always create `text[]` on every DBMS. If arrays need specialized queries/indexes, verify type mappings and database capabilities; sometimes a relational table `product_tags(product_id, tag)` is more portable.

### 6.5. Binary and LOB

`byte[]`, `Byte[]`, and `@Lob` have different mapping strategies. Large binary data can bloat entity rows, caches, and backups. If the business stores large files, consider object storage and keep only metadata/URLs in the DB instead of large `CLOB`/`BLOB` values in main transaction tables.

## 7. `@JdbcTypeCode`, `@JavaType`, and Converters

Hibernate's type system separates Java representations from JDBC/SQL representations. An attribute may need explicit JDBC mapping:

```java
@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> metadata;
```

or a converter:

```java
@Converter(autoApply = false)
public class CurrencyCodeConverter
        implements AttributeConverter<Currency, String> {

    @Override
    public String convertToDatabaseColumn(Currency value) {
        return value == null ? null : value.getCurrencyCode();
    }

    @Override
    public Currency convertToEntityAttribute(String dbValue) {
        return dbValue == null
            ? null
            : Currency.getInstance(dbValue);
    }
}
```

Usage:

```java
@Convert(converter = CurrencyCodeConverter.class)
@Column(name = "currency_code", length = 3)
private Currency currency;
```

The converter controls **value** conversion. `@Column` and Dialect decide the physical type/DDL within mapping bounds; the converter does not automatically create a check constraint ensuring currency codes belong to valid ISO codes.

### 7.1. When to Use Native Types?

Use native types when they deliver clear value: JSON queries/indexes, UUIDs, spatial types, ranges, arrays. However, document portability and migration-tooling trade-offs. When simple storage across multiple DBMSs is all that is needed, a converter + `VARCHAR`/`DECIMAL` can be more stable.

## 8. What Does `Dialect` Do?

Hibernate `Dialect` is the class describing **SQL grammar and capabilities of a specific DBMS** so the ORM produces compatible SQL/DDL.

It influences:

- Column data type names in generated DDL.
- Syntax for creating sequences and fetching next values.
- Identity columns and generated keys/returning.
- Pagination (`LIMIT`/`OFFSET`, `FETCH FIRST`, `ROW_NUMBER`...).
- String concatenation, booleans, temporals, and functions.
- Locking clauses, `FOR UPDATE`/lock timeouts.
- Upsert/merge or SQL extensions depending on release.
- Support for checks, constraints, indexes, and temporary tables.
- Generated/identity columns and certain DML optimizations.
- SQL rendering for JSON/array/window/CTE functions if supported by Hibernate.

### 8.1. Configuration Example

In Spring Boot/Hibernate:

```properties
spring.jpa.properties.hibernate.dialect=org.hibernate.dialect.PostgreSQLDialect
```

In many cases, Hibernate **can auto-detect the Dialect** from JDBC metadata when connecting to the database. Explicitly declaring the Dialect class is not always necessary.

Misconfiguring it can make Hibernate choose SQL syntax/type names incompatible with the DBMS. Specifying a Dialect also does not guarantee Hibernate knows the exact **database version**; a Dialect may need version info to toggle corresponding features.

### 8.2. Do Not Pick a Dialect by Marketing Name

For instance, a codebase using PostgreSQL 16 should verify which Hibernate release supports that DBMS version and what current dialect class applies. In newer Hibernate 6 releases, do not retain legacy version-specific dialect classes solely because a Hibernate 5 tutorial used them.

Classes like `PostgreSQLDialect`, `MySQLDialect`, `OracleDialect`, and `SQLServerDialect` are common generic names, yet exact APIs, minimum base versions, and community dialect modules change per Hibernate release.

**Read documentation/Javadocs for your exact binary version**, rather than inferring signatures and defaults of older versions from "Hibernate current" docs.

### 8.3. Dialect Is Not a Universal Schema Translator

Dialect can render `DECIMAL(19,4)` differently and pick `SEQUENCE` vs. identity generators appropriately; it will not turn a PostgreSQL partial index into a SQL Server/MySQL equivalent, nor does it know whether the domain needs to avoid long locks during `ALTER TABLE` on millions of rows.

Portability must be decided in schema design and migrations—it cannot be delegated completely to Hibernate.

## 9. Generated DDL and Physical Naming

Suppose:

```java
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Column(name = "order_code", nullable = false)
    private String orderCode;
}
```

The names `purchase_orders`/`order_code` are specified. When omitted, Hibernate uses an implicit naming strategy and may then apply a physical naming strategy to turn logical names into physical database identifiers.

In Spring Boot, conventions may convert camelCase to snake_case; that comes from naming strategies and configuration, not a hard rule of Jakarta Persistence.

### 9.1. Naming Strategy Is a DDL Contract

If an application currently has column `createdAt` and the naming strategy changes to generate `created_at`, schema generation/update may treat them as two separate columns rather than a safe data-preserving rename.

In production:

- Define explicit naming conventions.
- Give constraints/indexes meaningful names in migrations.
- Never change naming strategies without migration and compatibility reviews.
- Avoid reserved words like `order`, `user`, or `group` unless a consistent quoting strategy is in place.

### 9.2. Identifier Quoting

Hibernate offers settings to quote identifiers when needed. Quoting can make object names case-sensitive on certain DBMSs and cause friction when scripts/migrations access them directly.

Do not enable global quoted identifiers just to work around one column named after a keyword if renaming in the schema is safer.

## 10. Sequences: Table-Independent ID Allocators

A sequence is a database object generating numbers, commonly used to assign primary keys. PostgreSQL SQL example:

```sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1
    INCREMENT BY 50;
```

Hibernate mapping:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "purchase_order_seq_gen"
)
@SequenceGenerator(
    name = "purchase_order_seq_gen",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
private Long id;
```

With an appropriate ID optimizer, Hibernate can fetch a single sequence value representing a **range of identifiers**, then assign multiple IDs to entities without calling `nextval` before every `INSERT`.

### 10.1. `allocationSize` Is Not JDBC Batch Size

| Setting | Controls |
|---|---|
| `@SequenceGenerator(allocationSize = 50)` | How Hibernate allocates IDs via the sequence generator |
| `hibernate.jdbc.batch_size=50` | Number of compatible statement executions per JDBC batch |
| `hibernate.order_inserts=true` | Ordering `INSERT` actions to group by SQL shape |
| `hibernate.default_batch_fetch_size=50` | Batching `SELECT`s for lazy associations on read |

All three numbers being 50 does not mean they synchronize automatically. They govern completely different mechanisms.

### 10.2. Aligning Database Sequence Increment

When using Hibernate's pooled/pooled-lo sequence optimizers, `allocationSize` and the physical sequence increment usually must match per generator configuration and optimizer strategy. For example, a migration creating a sequence with `INCREMENT BY 1` while the mapping declares `allocationSize = 50` can trigger schema validation errors or ID allocation risks depending on how Hibernate handles mismatches.

Do not fix a mismatch by "turning off validation". Workflow:

1. Identify the generator/optimizer in use.
2. Inspect the actual sequence DDL and increment in the DB.
3. Align `allocationSize`, sequence name, and schema.
4. Run a controlled migration to synchronize.
5. Ensure compatibility when multiple application versions write concurrently.
6. Verify uniqueness under realistic concurrency.

**Do not generalize** that every generator with `allocationSize=50` needs DDL `INCREMENT BY 50`; exact details depend on the optimizer. With common pooled configurations, both values must be tightly coordinated.

### 10.3. Sequence Gaps Are Normal

Sequences are not designed to produce continuous gap-free business numbers:

- Transaction rollbacks do not "return" allocated sequence values.
- Sequence caching/pooling and JVM restarts create gaps.
- Multiple application instances request distinct value ranges.

Never use an entity's `id` as a legally required gapless invoice number. If the domain requires formatted document numbers, design a dedicated numbering mechanism and concurrency/transaction contract.

### 10.4. Sequences and JDBC `INSERT` Batching

When Hibernate can determine IDs before `INSERT`, entity inserts can enter the write-behind queue and be JDBC-batched. This is a practical advantage of sequence/pooled generators over many uses of `IDENTITY`.

However, sequences alone do not guarantee batching: SQL shapes, flush boundaries, drivers, and `hibernate.jdbc.batch_size` must still align.

## 11. `IDENTITY`, `TABLE`, `UUID`, and `GeneratedValue.AUTO`

### 11.1. `IDENTITY`

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

With an identity/autoincrement column, the DB generates the ID during `INSERT`. Hibernate typically must execute the `INSERT` early to obtain the ID. Thus **JDBC insert batching is typically restricted for entities using `IDENTITY`** in Hibernate.

DDL depends on the DBMS:

- PostgreSQL supports identity columns and sequences.
- MySQL commonly uses `AUTO_INCREMENT`.
- SQL Server uses its own identity syntax.
- Oracle supports identity and sequences in applicable versions.

Do not copy SQL `GENERATED BY DEFAULT AS IDENTITY` directly across every DBMS.

### 11.2. `TABLE` Generator

```java
@TableGenerator(
    name = "order_ids",
    table = "id_allocation",
    pkColumnName = "segment_name",
    valueColumnName = "next_value",
    allocationSize = 50
)
```

A `TABLE` generator uses a database table to manage IDs. It works on DBMSs lacking native sequences, yet introduces extra locking/contention and ID-fetching SQL, especially under high concurrency. Do not choose `TABLE` merely for portability while ignoring throughput/locking.

### 11.3. `UUID`

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
```

With supporting Jakarta Persistence/Hibernate versions, UUIDs can be generated application-side, avoiding needing `INSERT` to know the ID. However, the physical column may be native UUID, `BINARY`, or `CHAR` depending on Dialect/type config. Random UUIDs also affect index locality and storage.

### 11.4. `AUTO` Is Not a Fixed DDL Contract

`GenerationType.AUTO` lets the provider pick an appropriate strategy. It is handy in demos, yet production migrations must know specifically which schema/generator is chosen. Upgrading Hibernate or switching DBMSs can cause generated objects to differ from expectations.

For systems needing explicit schema contracts, choose a deliberate generator strategy and declare sequence/generator names explicitly.

## 12. Primary Keys: Stability and Naming

Every entity must have an identity. The physical primary key can be:

- A surrogate key (`BIGINT`/UUID).
- A natural key such as a country code if truly immutable and unique.
- A composite key when the domain identifier spans multiple columns.

### 12.1. Surrogate Key and Unique Business Key

```java
@Id
private Long id;

@Column(name = "order_code", nullable = false)
private String orderCode;
```

`id` serves as PK, while `order_code` is a business key needing its own `UNIQUE` constraint. Never rely solely on checking `existsByOrderCode` in Java because two transactions can concurrently read "not found" and insert duplicates.

### 12.2. Composite Key

Jakarta Persistence supports `@EmbeddedId`/`@IdClass` for composite identity. Pay attention to `equals`/`hashCode`, association mappings, and FK columns when using composite keys.

```java
@Embeddable
public class LineKey implements Serializable {
    private Long orderId;
    private Integer lineNumber;

    // Constructors, equals/hashCode
}

@Entity
public class OrderLine {
    @EmbeddedId
    private LineKey id;
}
```

The snippet illustrates a composite key shape only. When `@MapsId` is involved, owning-side mappings and FK columns must be declared accurately. Composite PKs widen downstream FKs/indexes; weigh domain and storage trade-offs instead of applying them mechanically.

## 13. `NOT NULL`: Java, Mapping, and Database

Two declarations appear frequently:

```java
@Column(nullable = false)
private String orderCode;

@ManyToOne(optional = false)
@JoinColumn(nullable = false)
private Customer customer;
```

`optional=false` is object-model relationship metadata; `nullable=false` states that column DDL rejects `NULL` and can affect SQL/mapping validation. However, **a database `NOT NULL` constraint is the ultimate safeguard** against writers bypassing Hibernate.

### 13.1. Null Fields and Schema Mismatches

If the mapping says `nullable=false` while the production schema allows `NULL`, the app may still boot, yet external writes can insert unwanted data.

Conversely, if the mapping allows null while the DB enforces `NOT NULL`, flushes can fail at the database. Do not patch the issue by adding arbitrary defaults: clarify the business invariant.

### 13.2. Promoting a Nullable Column to `NOT NULL`

A safe workflow typically is:

1. Add application validation and stop new writes from producing `NULL`.
2. Backfill rows currently holding `NULL`.
3. Confirm `SELECT COUNT(*) WHERE col IS NULL` returns `0`.
4. Add the database `NOT NULL` constraint via migration.
5. Update/align Hibernate mapping.
6. Ensure older running app versions do not keep inserting `NULL`.

On large tables, constraint verification/DDL lock costs depend on the DBMS and require a rollout plan.

## 14. `UNIQUE` Constraints: Business Invariants and SQL Semantics

On the entity:

```java
@Table(
    name = "customers",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_customers_email",
            columnNames = "email"
        )
    }
)
```

or single column:

```java
@Column(unique = true)
private String email;
```

Both express uniqueness so schema tooling can generate constraints. For production, explicitly named constraints make migration and error management much easier.

### 14.1. Composite Uniqueness

```java
@Table(
    name = "tenant_users",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_tenant_username",
            columnNames = {"tenant_id", "username"}
        )
    }
)
```

Meaning: within the same `tenant_id`, two identical usernames are forbidden under SQL collation/constraint semantics.

### 14.2. `UNIQUE` and `NULL`

Databases follow different rules regarding multiple `NULL` values in unique constraints and indexes. Do not assume:

```sql
UNIQUE(email)
```

always forbids two rows having `email IS NULL`. If email is required, add `NOT NULL`. If uniqueness is desired only for non-null values, you may need a partial/filtered unique index or a DBMS-specific feature.

### 14.3. Case-Insensitive Uniqueness

A "case-insensitive email" requirement is not completely solved by `@UniqueConstraint(columnNames="email")` across all DBMSs. Determine the collation or functional unique index:

```sql
-- Illustrative PostgreSQL-specific migration
CREATE UNIQUE INDEX uk_customers_email_lower
ON customers (lower(email));
```

In MySQL/SQL Server, collations can produce different behavior. Establish normalization and business policy clearly before indexing; do not assume every email or username follows one universal lowercasing rule.

### 14.4. `UNIQUE` Is Correctness, Not Just Optimization

A unique constraint lets the DB block duplicates even under concurrency. A unique index also helps lookups, yet uniqueness is a **business rule** requiring appropriate transaction exception handling—never replaced by an application-level pre-check.

## 15. Foreign Keys and Entity Relationships

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(
    name = "customer_id",
    nullable = false,
    foreignKey = @ForeignKey(name = "fk_orders_customer")
)
private Customer customer;
```

Corresponding DDL might be:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(id);
```

With the FK, the database prevents an order from referencing a nonexistent customer, even when writers bypass Hibernate.

### 15.1. Only the Owning Side Determines the FK Value

In the relationship:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

the inverse collection does not directly store the FK. The owning side is `PurchaseOrder.customer` with `@JoinColumn`. Simply adding an order to `customer.orders` without setting `order.customer` can leave the FK `NULL` or wrong. Use business helper methods to synchronize both sides.

### 15.2. JPA Cascade Differs from Database `ON DELETE CASCADE`

`cascade = CascadeType.REMOVE` is ORM behavior propagating remove operations to related entities per mapping. Database `ON DELETE CASCADE` is constraint behavior when deleting a parent row.

Hibernate offers dedicated annotations such as `@OnDelete(action = OnDeleteAction.CASCADE)` to request database-level cascades in applicable mappings, though DDL, cache invalidation, and lifecycle behavior must be verified. Never put `ON DELETE CASCADE` on a shared `ManyToOne` if deleting an order must not delete a shared customer.

### 15.3. Foreign-Key Columns Do Not Always Have Optimal Indexes

One DBMS may create an index for an FK in certain scenarios; another DBMS does not automatically index referencing columns. For query:

```sql
SELECT * FROM purchase_orders
WHERE customer_id = ?
ORDER BY created_at DESC;
```

an index `(customer_id, created_at)` can be helpful. Do not assume having a `FOREIGN KEY` guarantees an optimal physical index already exists on `purchase_orders.customer_id`.

### 15.4. Deferrable Constraints

Some DBMSs support `DEFERRABLE INITIALLY DEFERRED` for FK/unique constraints within limits. This capability is not portably expressed by standard JPA annotations, nor supported identically by every DBMS.

If a domain needs circular FK dependencies or multi-row updates temporarily violating constraints inside a transaction, evaluate the specific DBMS and migration rather than merely enabling `hibernate.order_inserts` and expecting Hibernate to solve it.

## 16. `CHECK` Constraints and Domain Invariants

A `CHECK` constraint enforces a conditional expression in the DB:

```sql
ALTER TABLE order_lines
ADD CONSTRAINT ck_order_lines_quantity
CHECK (quantity > 0);
```

Hibernate provides `@Check` in applicable releases:

```java
import org.hibernate.annotations.Check;

@Entity
@Check(constraints = "quantity > 0")
public class OrderLine {
    @Id
    private Long id;

    private int quantity;
}
```

However, syntax, `CHECK` support, and constraint placement can vary by DBMS/Dialect/Hibernate version. For production schemas, explicit migration DDL keeps constraint names like `ck_order_lines_quantity` unambiguous.

### 16.1. `CHECK` and `NULL`

In SQL three-valued logic, `CHECK (quantity > 0)` usually does not forbid `NULL` because the expression evaluates to `UNKNOWN`, not `FALSE`. If `quantity` is required, add `NOT NULL`.

### 16.2. Bean Validation Does Not Replace `CHECK`

```java
@Min(1)
@Column(nullable = false)
private int quantity;
```

`@Min` protects when validation runs; database `CHECK` protects against all writers. Keep validation, mapping, and migrations aligned. If a complex business rule spans multiple tables, a single-table `CHECK` cannot enforce it; transaction logic, unique/exclusion constraints, or DBMS-specific triggers may be required.

### 16.3. Enum Values and `CHECK`

A DBMS/Dialect may generate `CHECK` or native enum representations for `EnumType.STRING` depending on Hibernate version. However, when adding a new status:

```java
public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    SHIPPED,
    RETURNED
}
```

the schema constraint/native enum must be updated by a migration before the application writes the new value. Never assume adding a Java enum constant updates production constraints under `ddl-auto=validate`.

## 17. Default Values, Generated Columns, and Entity State

A database may declare a default:

```sql
ALTER TABLE purchase_orders
ADD COLUMN created_at timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP;
```

In Hibernate:

```java
@Column(name = "created_at", nullable = false)
private Instant createdAt;
```

**Do not assume** the database default will be used when Hibernate `INSERT` explicitly sends `NULL` for the column. Many DBMSs apply defaults only when the column is omitted from `INSERT` (unless explicit `DEFAULT` syntax is used).

### 17.1. `@ColumnDefault`

Hibernate provides:

```java
@ColumnDefault("CURRENT_TIMESTAMP")
@Column(name = "created_at", nullable = false)
private Instant createdAt;
```

`@ColumnDefault` expresses a SQL default expression for schema generation; it does not necessarily cause Hibernate to omit the column from `INSERT` or auto-refresh the Java field after `INSERT`.

### 17.2. `@DynamicInsert`

```java
@Entity
@DynamicInsert
public class PurchaseOrder {
    @ColumnDefault("CURRENT_TIMESTAMP")
    private Instant createdAt;
}
```

`@DynamicInsert` tells Hibernate to emit `INSERT` containing only required/non-null columns per state/mapping, letting the DB default apply when the field is null and omitted. However, this varies SQL `INSERT` shapes, reduces JDBC batching, and the app still needs a mechanism to re-read generated values if the Java field must reflect them right after flush.

### 17.3. `@Generated` and Database-Managed Fields

Hibernate offers annotations/APIs like `@Generated` and strategies to retrieve DB-generated values at `INSERT`/`UPDATE` time. Use the right API for your Hibernate version, or `refresh()` when needed, to avoid Java objects retaining stale values.

If a column is maintained by a trigger or stored generated expression, `insertable = false, updatable = false` may be needed, though this **does not guarantee the entity holds the updated value after `UPDATE`**.

### 17.4. Never Use Database Defaults to Hide Domain Errors

`status DEFAULT 'DRAFT'` can be domain-accurate. By contrast, `customer_id DEFAULT 1` just to bypass `NOT NULL` errors is dangerous design: an order missing a customer would silently attach to the wrong customer.

Defaults and generated columns must be justified by business invariants, not added to "make schema validation green".

## 18. `@Index` and Common B-Tree Indexes

JPA lets you declare table-level indexes:

```java
@Table(
    name = "purchase_orders",
    indexes = {
        @Index(
            name = "ix_orders_customer_created",
            columnList = "customer_id, created_at"
        ),
        @Index(
            name = "ix_orders_status",
            columnList = "status"
        )
    }
)
```

This means a schema generator can create those indexes during DDL generation; it does not create or alter indexes in production when the application runs `validate`.

### 18.1. Designing Indexes from Queries

Query:

```sql
SELECT *
FROM purchase_orders
WHERE customer_id = ?
ORDER BY created_at DESC
LIMIT 20;
```

A composite index `(customer_id, created_at)` can help because:

1. The first column serves the equality filter.
2. The second column serves the range/order per customer.
3. With B-trees, the DBMS can scan in index order depending on direction/plan.

However, adding a `status` filter or different cardinalities may call for a different index. **There is no absolute index formula from query text alone**; inspect `EXPLAIN`/execution plans and realistic data.

### 18.2. Column Order in Composite Indexes Matters

Compare:

```sql
CREATE INDEX ix_a ON purchase_orders (customer_id, created_at);
CREATE INDEX ix_b ON purchase_orders (created_at, customer_id);
```

These two indexes serve different queries. In many B-tree DBMSs, the leading prefix strongly governs lookup efficiency by `customer_id`. Never write `columnList = "created_at, customer_id"` and assume equivalent performance.

### 18.3. Indexes Have Write Costs

Every `INSERT`/`UPDATE`/`DELETE` may need to update index entries. Excessive indexes:

- Increase write amplification.
- Consume disk/memory and slow bulk imports.
- Increase index build/rebuild times.
- Complicate vacuum/maintenance and locking behavior.

Do not index every column simply because Hibernate annotations allow it.

### 18.4. Low-Cardinality Columns

A single-column index on `status` (with only a few distinct values) is not always chosen if queries return a large share of the table. Composite/partial indexes tailored to workload may perform better; the planner needs accurate statistics. Measure against production-like data.

## 19. Portable `@Index` Does Not Cover All Specialized Indexes

JPA `@Index` can express basic indexes, yet the following typically require vendor-specific migrations:

- Partial/filtered indexes with `WHERE`.
- Functional/expression indexes such as `lower(email)`.
- PostgreSQL GIN/GiST, operator classes, trigram, JSONB.
- DBMS-specific full-text search indexes.
- Included/covering columns such as `INCLUDE`.
- Concurrent index creation.
- Index options like fillfactor, compression, tablespaces.
- Certain `NULLS FIRST`/`LAST` orderings or special collations.
- Unique indexes with special `NULL` semantics.
- Spatial indexes and vector indexes.

### 19.1. PostgreSQL Partial Index

```sql
-- Index only open/incomplete orders
CREATE INDEX ix_orders_open_created
ON purchase_orders (created_at DESC)
WHERE status IN ('DRAFT', 'CONFIRMED');
```

A partial index can be far smaller than a full-table index if only a small fraction of orders remain open. However, query predicates must match well enough for the planner to use it; parameter values/binds and statistics affect plans.

Do not write `@Index(columnList = "created_at", ...)` expecting Hibernate to automatically infer `WHERE status IN (...)`.

### 19.2. PostgreSQL Functional Unique Index

```sql
CREATE UNIQUE INDEX uk_customers_email_normalized
ON customers (lower(email));
```

This enforces case-insensitive uniqueness per a specific function/collation. Before creating the index, migrations must clean up duplicates after normalization, or `CREATE INDEX` will fail.

### 19.3. PostgreSQL JSONB GIN

```sql
CREATE INDEX ix_products_attributes_gin
ON products USING gin (attributes);
```

Helpful for certain JSONB operators, though the index opclass and SQL query dictate effectiveness. Basic JPA `@Index` is not a portable API for describing GIN.

### 19.4. Creating Indexes Without Long Locks

On tables with tens of millions of rows, creating an index can hold locks, generate heavy I/O, or block writes depending on DBMS. PostgreSQL has `CREATE INDEX CONCURRENTLY` with its own transaction restrictions; other DBMSs have their own online index operations.

Design independent index migrations with retry/cleanup handling on failure and duration monitoring. Never use Hibernate `ddl-auto=update` as a zero-downtime index deployment orchestrator.

## 20. Unique Constraints vs. Non-Unique Indexes

| Object | Primary Purpose |
|---|---|
| Primary key | Guarantees unique, non-null identity |
| Unique constraint/index | Guarantees a uniqueness rule |
| Non-unique index | Accelerates queries, joins, sorting |
| Foreign key | Guarantees referenced target exists |
| Check constraint | Guarantees row-level expression validity |
| Not-null constraint | Guarantees values are not `NULL` |

Many DBMSs implement `UNIQUE`/PK using underlying indexes, yet in schema contracts and migrations you must distinguish a **business constraint** from a **performance index**.

For example, JPA `@Index(unique = true)` can request a unique index in schema generators, whereas for a business rule needing a clear constraint name and portability, `@UniqueConstraint` + controlled migrations are usually easier to maintain. Avoid creating both redundantly on the exact same columns when the DBMS already creates an index backing the constraint.

## 21. Dialect Capability Matrix: Example Differences

The table below describes general tendencies, **not an absolute support matrix across every DBMS version**.

| Feature | PostgreSQL | MySQL | SQL Server | Oracle |
|---|---|---|---|---|
| Standalone sequence | Yes | Not via common native `SEQUENCE` | Yes in modern versions | Yes |
| Identity/autoincrement | Yes | `AUTO_INCREMENT` | `IDENTITY` | Yes in applicable versions |
| Native UUID SQL type | Yes | Typically binary/char | `uniqueidentifier` | Representation varies by version/mapping |
| JSON | `JSON`/`JSONB` | `JSON` | Depends on version/representation | Depends on version/representation |
| Boolean SQL type | Yes | Often `TINYINT`/`BIT` semantics | `BIT` | Version-dependent |
| Partial/filtered index | Yes | Not via PostgreSQL syntax | Filtered indexes | Specialized solutions |
| Functional index | Yes | Per capability/version | Computed-column patterns | Function-based indexes |
| Timestamp with time zone | Distinct semantics | Differs | `datetimeoffset` | Corresponding types |
| `CHECK` | Yes | Version-dependent | Yes | Yes |
| Online/concurrent index | `CONCURRENTLY` | Online DDL options per engine | Online options per edition/version | Online ops per version/license |

Do not pick a database solely from this table; supported features, syntax, editions, and licensing vary. Hibernate `Dialect` helps generate SQL for the subset the ORM supports, but does not make DBMS capabilities uniform or replace DBA/schema design.

### 21.1. PostgreSQL Sequence DDL Example

```sql
CREATE SEQUENCE customer_seq START WITH 1 INCREMENT BY 50;

CREATE TABLE customers (
    id BIGINT NOT NULL PRIMARY KEY,
    email VARCHAR(254) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    CONSTRAINT uk_customers_email UNIQUE (email)
);
```

### 21.2. MySQL Identity/Autoincrement Example

```sql
CREATE TABLE customers (
    id BIGINT NOT NULL AUTO_INCREMENT,
    email VARCHAR(254) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT uk_customers_email UNIQUE (email)
);
```

Neither script is a fully portable migration, and Hibernate mappings must use a generator strategy matching the actual schema. If mappings declare `@GeneratedValue(SEQUENCE)` on MySQL without native sequences, do not assume Hibernate automatically aligns with a manually created `AUTO_INCREMENT`.

## 22. Schema Generation Settings: `create`, `update`, `validate`, `none`

Hibernate offers schema tooling; Spring Boot typically configures it via:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

Common values:

| Mode | General Meaning | Environment |
|---|---|---|
| `create` | Creates schema from mapping; may drop/recreate objects | Temporary test/dev database |
| `create-drop` | Creates on startup, drops on `SessionFactory` close | Test/embedded DB |
| `update` | Attempts to adjust schema per mapping | Prototypes/dev; does not replace production migrations |
| `validate` | Compares mapping against existing schema | Production after migration |
| `none` | Performs no automatic schema action | When other tooling owns the schema |

Verify your Hibernate/Spring Boot version for exact mode behavior, DB permissions, and startup sequencing.

### 22.1. Why Is `update` Not a Migration Engine?

`ddl-auto=update` generally cannot handle:

- Renaming columns while preserving data.
- Backfilling a new column.
- Phased constraint changes.
- Controlled dropping of old indexes/columns.
- Creating functional/partial indexes.
- Online rebuilds for large tables.
- Moving data across tables.
- Enforcing rollback and migration history across environments.

Renaming `orderCode` → `externalCode` may be interpreted by schema update as adding a new column rather than knowing you want to migrate old data.

### 22.2. Why Doesn't `validate` Replace Integration Tests?

`validate` catches certain mismatches between mappings and physical schemas, such as missing tables/columns/types/sequence increments. It **does not prove**:

- Workload indexes are optimal.
- All check/unique/FK policies match intent.
- SQL queries run fast.
- Legacy data satisfies rules.
- Migrations are zero-downtime.
- DB-specific JSON/array features work properly.

Use `validate` as one protective layer, not a certificate of a flawless schema.

### 22.3. JPA Schema Generation Properties

Jakarta Persistence also defines schema generation properties such as:

```properties
jakarta.persistence.schema-generation.database.action=none
```

When running through Spring Boot, watch out for interacting configuration sources such as `spring.jpa.hibernate.ddl-auto`, standard JPA properties, and direct Hibernate config. Specify one clear schema-generation owner to avoid unexpected DDL at startup.

## 23. DDL Output: Use as Reference, Never Copy Blindly

Hibernate can export DDL for schema generation, useful for:

- Checking which mappings create which tables/columns/constraints.
- Observing SQL type names selected by the Dialect.
- Identifying sequence/identity generator shapes.
- Comparing ORM expectations against migration scripts.
- Bootstrapping an initial dev environment.

However, auto-generated DDL is strictly **output from mapping + Dialect**, not an approved production migration. When using it as a starting point for migrations, add:

- Consistent object names.
- Legacy data and backfill steps.
- Workload-driven indexes.
- Staged DDL steps to minimize locking.
- App/DB rollout ordering.
- DBMS-specific syntax, permissions, and rollback plans.

Never take a `create table ...` log straight into production while skipping migration review.

## 24. Flyway/Liquibase: Managing Schema Evolution

A clean layout:

```text
db/migration/
  V1__create_customers.sql
  V2__create_purchase_orders.sql
  V3__add_order_status.sql
  V4__backfill_order_status.sql
  V5__set_order_status_not_null.sql
  V6__add_query_indexes.sql
```

Flyway or Liquibase tracks executed changesets/migrations, ordering, and schema state per environment.

**Do not run Hibernate `ddl-auto=update` and a migration tool simultaneously as equal owners of the production schema**. Usually configure Hibernate `validate` (or `none` intentionally) so migrations build/update the schema before the ORM runs.

### 24.1. PostgreSQL Table and Sequence Migration Example

```sql
-- V1__create_orders.sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1
    INCREMENT BY 50;

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(40) NOT NULL,
    status VARCHAR(24) NOT NULL,
    total_amount NUMERIC(19,4) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,

    CONSTRAINT uk_purchase_orders_code UNIQUE (order_code),
    CONSTRAINT ck_purchase_orders_total CHECK (total_amount >= 0),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE INDEX ix_orders_customer_created
    ON purchase_orders (customer_id, created_at);
```

This script assumes `customers` exists, `status` is mapped as string, and the Hibernate/timezone strategy matches `TIMESTAMP WITH TIME ZONE`. It is a **PostgreSQL-oriented** example, not universal SQL across all DBMSs.

### 24.2. Sequence Increment Mismatch During Migration

If an entity uses a pooled generator `allocationSize=50` while a migration creates a sequence `INCREMENT BY 1`, Hibernate may report a mismatch or allocate IDs unexpectedly depending on the optimizer.

To fix this, inspect **both the optimizer configuration and actual sequence**, rather than arbitrarily bumping annotation numbers while multiple application instances are writing.

### 24.3. Migrations with Data

For example, adding a required `shipping_region` column to a 10-million-row `orders` table:

- Deploy code able to read both old and new states.
- Add the column allowing `NULL` first.
- Backfill in appropriate batches.
- Switch application writers to always populate the new value.
- Confirm existing data completeness.
- Enable `NOT NULL` and constraints.
- Once older app versions stop running, remove fallback code.

This is the **expand–migrate–contract** approach. A single direct `ALTER` can cause long locks or break rolling deployments.

## 25. Coordinating Migrations with Applications: Zero-Downtime

### 25.1. Do Not Deploy Code Requiring New Columns Before the DB Migration

If the new app reads `purchase_orders.shipping_region` before the column exists, queries will fail with `column does not exist`. The standard sequence creates backward-compatible schema additions first, then deploys new reading/writing code.

### 25.2. Do Not Drop Columns While Old Apps Still Use Them

If rolling deployment has two versions active:

```text
App version A: still uses legacy_status
App version B: uses status
```

A migration dropping `legacy_status` too early breaks version A. Use a dual-read/dual-write phase or business compatibility window before contracting the schema.

### 25.3. Changing Enums and `CHECK`

Adding a new enum value requires expanding the constraint/native DB enum before the app writes that value. Renaming an enum may require a data transformation migration.

### 25.4. Creating Indexes on Large Tables

With Postgres, `CREATE INDEX CONCURRENTLY` may be needed to avoid blocking writes, yet it cannot run inside a transaction block. The migration tool must configure separate execution for that migration. Do not paste the statement into a default transactional migration assuming it will succeed.

## 26. Aligning DDL with Java: Drift and Validation

**Schema drift** happens when databases across environments diverge from expected migration history/mappings:

- Dev has a new column from Hibernate `update`, staging does not.
- Production has an index added manually by a DBA without a migration record.
- Tests use H2 type mappings differing from production Postgres.
- An app node runs an older Hibernate version with an older naming strategy.
- A sequence increment was altered directly in the DB.

### 26.1. Signs of Drift

- `Schema-validation: missing column`.
- `Schema-validation: wrong column type`.
- `Schema-validation: sequence increment mismatch`.
- SQL errors such as `relation does not exist` or `column does not exist`.
- Constraint violations appearing only in production.
- Dramatically different query plans due to missing indexes.
- Generated SQL using features absent on the DB version.

### 26.2. Drift Resolution Workflow

1. Read the exception and identify the specific table/column/sequence.
2. Inspect the physical schema with metadata/DB tooling.
3. Compare Java mappings, Dialect, and migration history.
4. Never turn on `ddl-auto=update` to "quick-fix" production.
5. Write an intentional migration or fix mappings.
6. Run the migration on a production-like environment.
7. Run `validate` and integration tests.
8. Deploy according to the compatibility plan order.

### 26.3. Equivalent Column Types Need Not Share the Same Name

A driver may report `NUMERIC` instead of `DECIMAL`, `TIMESTAMP WITH TIME ZONE` instead of another representation, or a different SQL type code depending on version. Do not rush to alter the database merely because of a type mismatch message; first check the Dialect, JDBC driver metadata, Hibernate type resolution, and actual data semantics.

Equally, never ignore a mismatch when it affects range, precision, timezone, or binding correctness.

## 27. Testing on a Real DBMS Instead of Only H2

H2 is convenient for fast unit/integration tests, yet differs from PostgreSQL/MySQL/SQL Server/Oracle in:

- DDL syntax and sequences/identity.
- JSON/JSONB, UUID, arrays, CLOB/LOB.
- Native enums and `CHECK`.
- Collation/case sensitivity.
- Generated columns/triggers.
- Locking/transaction isolation.
- Unique `NULL` semantics.
- Partial indexes and index plans.
- SQL functions and datetime precision.

If production uses PostgreSQL, run integration tests on production-like PostgreSQL (e.g., containerized test databases) for migrations and specialized mappings.

### 27.1. Testing Sequences

Test creating multiple entities across two transactions/sessions and verify:

- IDs do not collide.
- The generator does not report sequence increment mismatches.
- Hibernate inserts cleanly with the chosen generator.
- Multiple app instances do not allocate overlapping ID ranges.
- Rollbacks/restarts do not produce duplicate IDs.

Do not test for "strictly contiguous gap-free IDs" because sequences make no such promise.

### 27.2. Testing Constraints

```sql
-- DB-specific DDL, intent illustration
INSERT INTO order_lines (id, order_id, sku, quantity)
VALUES (100, 1, 'X', 0);
```

With `CHECK(quantity > 0)`, the database must reject it. Testing external SQL writers demonstrates that integrity does not rely solely on Java validation.

Similarly, test unique email/order codes using two concurrent transactions rather than a single sequential `existsByCode` flow.

### 27.3. Testing Indexes

Do not only verify "the index exists". For critical queries, run `EXPLAIN`/`EXPLAIN ANALYZE` per DBMS on representative data. Inspect estimated/actual rows, sorts, scans, and planner stats—remembering that not choosing an index can sometimes be the DBMS's optimal plan.

### 27.4. Testing Schema Changes with Data

Do not test only creating an empty schema. Test migrating from a database containing legacy data and old constraints, confirming backfill/constraints and app compatibility.

## 28. Hibernate DDL and Database Access Privileges

A normal production application typically needs only `SELECT`/`INSERT`/`UPDATE`/`DELETE` on its tables, depending on architecture. If it holds schema-wide `DROP`/`ALTER`/`CREATE` privileges and accidentally boots with `ddl-auto=create` due to misconfiguration, data loss risk is massive.

Separate:

- Migration user with DDL privileges, running in the deployment pipeline.
- Runtime application user with minimal required DML privileges.
- Hibernate runtime `ddl-auto=validate` or `none`.

This mitigates incident severity; it does not replace backups, migration rollback strategies, and reviews.

## 29. Common Deployment Pitfalls

### 29.1. "Changing `@Column(length)` automatically changes production `VARCHAR`"

False when schemas are managed by migrations and Hibernate uses `validate`/`none`. An `ALTER` migration is required; even with `update`, it should not be treated as safe for production.

### 29.2. "`@Size(max=40)` is equivalent to `VARCHAR(40)`"

False. `@Size` is a validation contract; the physical column needs separate schema DDL. Even when Hibernate integrates Bean Validation into DDL, do not rely on implicit side effects for migrations.

### 29.3. "`allocationSize=50` means Hibernate `INSERT`s 50 rows in one statement"

False. Allocation size governs the ID pool; JDBC batching governs statements. Two independent mechanisms.

### 29.4. "`IDENTITY` and `SEQUENCE` behave identically for bulk writes"

False. `IDENTITY` generally requires executing `INSERT` immediately to get the ID, restricting standard JDBC insert batching; `SEQUENCE` can pre-allocate IDs.

### 29.5. "Adding `@Index` creates the index right away"

False if Hibernate does not create/update the schema. With Flyway/Liquibase, indexes require migrations.

### 29.6. "FKs automatically create the best index for queries"

Not every DBMS auto-creates referencing-side indexes. Composite indexes tailored to `WHERE`/`ORDER BY` may be needed.

### 29.7. "`@UniqueConstraint` makes email comparisons case-insensitive"

Not automatically. Collation/functional index/normalization determine semantics.

### 29.8. "`CHECK(quantity > 0)` forbids `NULL`"

Usually false. Add `NOT NULL` if `quantity` is required.

### 29.9. "`@ColumnDefault` always populates the entity field after `INSERT`"

False. Hibernate may still send `NULL`; generated value re-reading must be configured if Java state should stay synchronized.

### 29.10. "`Dialect` supports SQL for every DBMS"

False. A `Dialect` implements support for one DBMS family/version, not a universal translator.

### 29.11. "Green H2 runs mean PostgreSQL schema is right"

False. `JSONB`, sequences, index DDL, and timezone semantics can differ.

### 29.12. "`ddl-auto=update` handles renames and backfills"

Never assume this. Use explicit versioned migrations for changes that preserve or transform data.

## 30. Tool Selection Table by Requirement

| Requirement | Commonly Suitable Mechanism | Notes |
|---|---|---|
| String max 40 chars | `@Column(length=40)` + validation | Requires matching `VARCHAR(40)` migration |
| Exact monetary amount | `BigDecimal` + `precision`/`scale` | Never use `double` |
| UUID | `UUID` + matching JDBC type/generator | DDL per Dialect |
| JSON | `@JdbcTypeCode(SqlTypes.JSON)` | Check provider/DB JSON support |
| Sequence ID | `@SequenceGenerator` | Align optimizer/physical increment |
| Identity ID | `GenerationType.IDENTITY` | Watch `INSERT` batching |
| Unique email | `@UniqueConstraint` | Collation and `NULL` semantics |
| FK Customer → Order | `@ManyToOne` + `@JoinColumn` | Owning side, explicit FK name |
| Positive quantity | Bean Validation + DB `CHECK` | `CHECK` and `NOT NULL` |
| Simple B-tree index | `@Table(indexes=@Index(...))` | Use migration in production |
| Partial/functional/GIN index | Native migration SQL | DBMS-specific |
| Generated/default column | `@ColumnDefault`/`@Generated` + DDL | Verify `INSERT` and re-read |
| Rename/backfill column | Versioned migration | Needs compatibility plan |
| Schema consistency | `ddl-auto=validate` + tests | Does not replace migrations |
| Query/index tuning | `EXPLAIN`, statistics, benchmarks | Do not rely on annotations alone |

## 31. Designing a Schema from a Use Case

A practical workflow:

1. **Lock down business data rules**: required values, string bounds, enum states, money precision, timestamp semantics.
2. **Choose identifier strategy**: `Long` sequence/identity or UUID, matching DBMS and write throughput.
3. **Declare JPA/Hibernate mappings**: entities/tables, columns, relationships, nullability, types.
4. **Define database constraints**: PK, `UNIQUE`, FK, `NOT NULL`, `CHECK`, defaults.
5. **Analyze query workload**: filters, joins, ordering, pagination, cardinality.
6. **Design indexes from workload**: composite leading columns, uniqueness, specialized indexes where needed.
7. **Check Dialect/version matrix**: SQL types, sequences, JSON, generated columns, constraint syntax.
8. **Write migrations**: deployable steps, clear naming, backfills.
9. **Run schema migrations before the app**, keeping `ddl-auto=validate`/`none`.
10. **Test on real DBMS**: ID concurrency, constraints, type round-trips, timezones, indexes.
11. **Benchmark SQL and DDL impact**: `EXPLAIN`, lock durations, throughput.
12. **Monitor drift**: schema validation, migration checksums, observability.

```mermaid
flowchart TD
    A["Business logic and data to store"] --> B["Java mapping / type resolution"]
    B --> C["Dialect and DBMS capabilities"]
    C --> D["Versioned DDL migration"]
    D --> E["Actual database schema"]
    E --> F["Hibernate validate"]
    F --> G{"Mapping/schema match?"}
    G -- "No" --> H["Compare mapping + migration + driver"]
    H --> D
    G -- "Yes" --> I["Integration test constraints/types/IDs"]
    I --> J["Measure query plans and indexes"]
    J --> K["Controlled deployment"]
```

## 32. Comprehensive Scenario: Deploying Orders on PostgreSQL

### 32.1. Requirements

- Unique order code.
- Customer exists before order is created.
- Non-negative total amount, exact to 4 decimal places.
- Each order has status and creation timestamp.
- Query "20 most recent orders for a customer".
- Bulk-insert many orders per transaction.
- Schema upgraded via migrations.

### 32.2. Mapping

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "order_seq_gen")
    @SequenceGenerator(
        name = "order_seq_gen",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "order_code", length = 40, nullable = false)
    private String code;

    @Column(name = "total_amount", precision = 19,
            scale = 4, nullable = false)
    private BigDecimal total;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 24, nullable = false)
    private OrderStatus status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;
}
```

### 32.3. Illustrative PostgreSQL Migration

```sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1
    INCREMENT BY 50;

CREATE TABLE purchase_orders (
    id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(40) NOT NULL,
    total_amount NUMERIC(19,4) NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,

    CONSTRAINT pk_purchase_orders PRIMARY KEY (id),
    CONSTRAINT uk_purchase_orders_code UNIQUE (order_code),
    CONSTRAINT fk_purchase_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT ck_purchase_orders_total
        CHECK (total_amount >= 0)
);

CREATE INDEX ix_purchase_orders_customer_created
ON purchase_orders (customer_id, created_at DESC);
```

Verify `Instant` mapping/timezone strategy on your Hibernate version and Dialect to ensure the timestamp column matches. Sequence increment must align with the generator optimizer. Do not copy this script if `customers` has not been created yet or naming conventions differ.

### 32.4. Target Query

```sql
SELECT id, order_code, total_amount, created_at
FROM purchase_orders
WHERE customer_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Composite index `(customer_id, created_at DESC)` helps this query, though the `id` tie-breaker also matters. Consider index `(customer_id, created_at DESC, id DESC)` if execution plans and workload justify it. Do not add every index variant eagerly because each index increases write cost.

### 32.5. If Switching to MySQL

Re-evaluate:

- Whether native sequences exist or identity/assigned IDs are needed.
- Physical timestamp/timezone representations.
- JSON storage, check constraint support by version, collations.
- Index/`ALTER TABLE` DDL syntax.
- Generator strategy and JDBC insert batching capabilities.
- Driver options and storage engines.

Do not just swap `hibernate.dialect` from `PostgreSQLDialect` to `MySQLDialect` and assume PostgreSQL migration SQL still works.

## 33. Conclusion

Hibernate maps Java entities onto database rows, yet **the schema is a long-term data contract** among the application, DBMS, and external writers.

- **Column types** must weigh Java types, JDBC mappings, Dialect, and DBMS limits together. `@Column(length/precision/scale)` does not replace validation or migrations.
- **Sequences and identifier generation** govern both PK correctness and write throughput. `allocationSize` must match the generator/physical sequence; sequences do not guarantee gapless IDs.
- **Constraints** (PK, FK, `UNIQUE`, `NOT NULL`, `CHECK`) protect data integrity in the database; Java validation/cascading are a separate layer.
- **Indexes** are designed from workloads and execution plans, not field counts. `@Index` expresses basic indexes; partial/functional/GIN/online indexes usually require dedicated migrations.
- **Dialect** helps Hibernate emit DBMS-specific SQL/DDL, yet does not make every schema feature portable or replace DBA/schema design.
- **Schema generation** is useful for dev/test and validation. In production, favor **versioned migrations**, compatibility rollouts, and testing on real DBMSs.

Treat annotations and Dialect as tools for expressing mappings; treat migrations and database constraints as the authoritative proof of physical schemas; and use `EXPLAIN`, integration tests, and monitoring to verify your design is truly accurate and performant.

### References

- [Hibernate ORM User Guide — Schema Generation](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#schema-generation) — Hibernate schema tooling, constraints, and DDL.
- [Hibernate ORM User Guide — Basic Types](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#basic) — Java/JDBC types, temporals, enums, LOB, JSON, and custom types.
- [Hibernate ORM User Guide — Identifiers](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#identifiers) — sequences, identity, and ID optimizers.
- [Hibernate ORM Javadocs — Dialect](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/dialect/Dialect.html) — dialect capabilities/SQL rendering per release.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `@Column`, `@Table`, `@UniqueConstraint`, `@Index`, `@SequenceGenerator`, relationships, and schema generation.
- [Flyway Documentation](https://documentation.red-gate.com/fd/) — versioned migrations, history, and deployment workflows.
- [Liquibase Documentation](https://docs.liquibase.com/) — changesets, checksums, and schema change management.
- [PostgreSQL Documentation](https://www.postgresql.org/docs/) — sequences, data types, constraints, indexes, concurrent DDL, `EXPLAIN`.
- [MySQL Reference Manual](https://dev.mysql.com/doc/) — data types, indexes, identity, collations, and constraint behavior.

When applying these practices, check your **actual Hibernate release, JDBC driver, Dialect, database version, and migration history**. Never treat DDL examples for one DBMS as production scripts for another without re-evaluating semantics, performance, and deployment mechanics.
