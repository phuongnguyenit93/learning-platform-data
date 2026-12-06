# Verifying Consistency Between Migrations, Actual Schemas, and Hibernate Metadata

In Java projects using JPA/Hibernate, databases are typically changed via **migrations** (Flyway, Liquibase, or self-managed SQL migrations), while applications access data through **entity mappings** and Hibernate metadata. After several months of development, the three places describing data structures can fall out of sync:

1. **Migration scripts and migration history**: how the project intended to create, modify, or drop tables/columns/constraints, and which migrations have been applied.
2. **Actual database schema**: which tables, columns, data types, indexes, foreign keys, sequences, defaults, and constraints currently exist.
3. **Hibernate mapping metadata**: `@Entity`, `@Table`, `@Column`, `@JoinColumn`, `@Version`, `@Enumerated`, `@EmbeddedId`, naming strategies, and Hibernate-specific mappings describing what the ORM expects.

An application can **start up successfully** yet still have severe schema bugs: a column meant to be `NOT NULL` is nullable, a unique index is missing, an FK has the wrong delete behavior, a sequence generates incompatible IDs, an enum stores a different representation, or A/B deployments use different schema versions.

Therefore, verifying consistency is not merely enabling:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

Hibernate schema validation is an important check layer, yet **it is not a full schema comparator**. Flyway/Liquibase `validate` does not automatically prove the actual schema matches migration files identically either. This lesson constructs a multi-layered workflow: **check migration history → apply migrations on an empty production-equivalent database → Hibernate `validate` → verify constraints/indexes/defaults/sequences via metadata/SQL → run integration tests → monitor drift in live environments**.

---

## 1. Understanding Three Different Information Sources

Visualize:

```text
Source code repository
  |
  +-- db/migration/V1__create_customers.sql
  |-- db/migration/V2__add_order_status.sql
  |-- db/migration/V3__add_fk.sql
  |
  +-- JPA entities:
      Customer.java
      PurchaseOrder.java
      OrderLine.java
          |
          v
    Hibernate Mapping Model
          |
          |      Migration runner (Flyway/Liquibase)
          |                  |
          v                  v
        Schema validation -> Actual database schema
                                  |
                                  +-- tables / columns
                                  +-- primary & foreign keys
                                  +-- nullability / unique
                                  +-- indexes / check constraints
                                  +-- sequences / identities
                                  +-- views / triggers / defaults
                                  +-- permissions / RLS / extensions
```

These concepts answer different questions:

| Component | Question | Does Not Guarantee |
| --- | --- | --- |
| Migration source | What do we intend to change, and in what order? | Real DB applied it properly and had no manual edits |
| Migration history | Which files/versions did the migration tool record as executed? | Every table/index/constraint remains intact |
| Actual DB schema | Which physical structures exist right now? | ORM mappings and applications expect the same |
| Hibernate metadata | What do entity/association/type mappings expect? | Constraints/indexes/defaults outside validator scope are valid |
| Hibernate `validate` | Does part of the mapping match the DB schema? | Full semantic equivalence among migration, DB, and code |
| Integration tests | Does data access behave right on a test DB? | Production has zero drift |

**No single command** is usually enough to verify all of these perspectives.

## 2. Common Types of Schema Drift

For example, the team changes:

```java
@Column(name = "email", nullable = false, length = 320)
private String email;
```

yet the database still has:

```sql
email VARCHAR(255) NULL
```

There are three differences:

- Java expects up to 320 characters; DB only allows 255.
- Java mapping says non-nullable; DB allows `NULL`.
- The schema-changing migration may not have run or may be incomplete.

Another case:

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", length = 30)
private OrderStatus status;
```

yet the DB stores `SMALLINT` from an older `EnumType.ORDINAL` mapping. If runtime tries to read an integer as an enum name, conversion fails or data is misinterpreted.

Typical drift categories:

- Missing tables/columns/sequences.
- Wrong column type, length, precision/scale, or timezone.
- Wrong `NULL`/`NOT NULL`.
- Missing/different primary keys, unique constraints, FKs, or check constraints.
- Missing indexes, index columns/ordering, or partial/expression indexes.
- Sequence allocation/increment mismatches.
- Wrong enum storage or converters.
- Wrong naming, schema/catalog, or quoted identifiers.
- Triggers/defaults/generated columns differing from expectations.
- Edited migration history, skipped versions, or out-of-order execution.
- A database modified directly by a DBA/manual SQL.
- Test/H2 schemas differing from production DBs.
- Rolling deployments where old and new app versions access an evolving schema concurrently.

Each category needs suitable verification; not every category is caught by `ddl-auto=validate`.

## 3. Migrations Are Change History, Not a Current Schema Snapshot

Flyway-style migrations are typically named:

```text
src/main/resources/db/migration/
  V1__create_customers.sql
  V2__add_customer_status.sql
  V3__create_purchase_orders.sql
  V4__add_order_indexes.sql
```

Flyway tracks state with a schema history table, usually named `flyway_schema_history`.

Liquibase uses XML/YAML/JSON/SQL changelogs and metadata tables such as `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.

A migration history entry typically records:

- Version or changeset identifier.
- Script name/description.
- Checksum.
- Execution order and timestamp.
- Success/failure status per tool/dialect.
- Context/label/author or corresponding metadata.

**History records what ran**, not whether every schema object remained intact afterward.

For example, `V3` created an FK, and Flyway recorded V3 as applied. Later, a DBA directly runs `ALTER TABLE ... DROP CONSTRAINT ...`. Flyway history may still consider V3 valid; checking checksums alone will not detect the missing FK.

## 4. A Concrete Migration Model

Assume PostgreSQL is the production database.

**`V1__create_customers.sql`**

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT uk_customers_email UNIQUE (email)
);
```

**`V2__create_purchase_orders.sql`**

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(50) NOT NULL,
    total NUMERIC(18, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT pk_purchase_orders PRIMARY KEY (id),
    CONSTRAINT uk_purchase_orders_number
        UNIQUE (order_number),
    CONSTRAINT fk_purchase_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id),
    CONSTRAINT ck_purchase_orders_total_nonnegative
        CHECK (total >= 0)
);
```

**`V3__add_order_lookup_indexes.sql`**

```sql
CREATE INDEX idx_orders_customer_status
ON purchase_orders (customer_id, status);

CREATE INDEX idx_orders_status_id
ON purchase_orders (status, id);
```

This is illustrative PostgreSQL DDL: `GENERATED BY DEFAULT AS IDENTITY` and `TIMESTAMP WITH TIME ZONE` have syntax/semantics differing across DBMSs.

Entities are written to align with these primary columns:

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 255, unique = true)
    private String email;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected Customer() {}

    public Long getId() { return id; }
}
```

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

enum OrderStatus {
    DRAFT, PAID, CANCELLED
}

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "order_number", nullable = false, length = 50)
    private String orderNumber;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal total;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @Version
    @Column(nullable = false)
    private long version;

    protected PurchaseOrder() {}
}
```

**Mapping note:** `@Column(unique=true)` expresses uniqueness intent for schema generation, though the actual constraint name is chosen by naming strategy/provider unless `@UniqueConstraint` is explicitly declared. The DDL example uses `uk_customers_email`. `Instant` on modern PostgreSQL/Hibernate has JDBC mappings depending on Hibernate version, preferred SQL type, and timezone settings; confirm column types via integration tests rather than guessing solely from Java types.

## 5. Entity Changes Must Have Corresponding Migrations

A developer adds a field:

```java
@Column(name = "loyalty_tier", nullable = false, length = 20)
private String loyaltyTier;
```

If code is merged without a migration, the database lacks `loyalty_tier`.

An appropriate migration for a table already containing data must also handle **backfill**:

```sql
ALTER TABLE customers
ADD COLUMN loyalty_tier VARCHAR(20);

UPDATE customers
SET loyalty_tier = 'STANDARD'
WHERE loyalty_tier IS NULL;

ALTER TABLE customers
ALTER COLUMN loyalty_tier SET NOT NULL;
```

On very large tables, adding the column/backfill/constraint may need multi-phase deployment to avoid long locks. A migration working on an empty test dataset is not guaranteed safe on hundreds of millions of rows.

Do not merely check whether the column exists; evaluate:

- Do existing rows have valid values?
- Can `NOT NULL` be applied?
- Is the business default a Java value or database default?
- Might older app versions still write data after the migration runs?
- What is the rollback/roll-forward plan if deployment fails?

## 6. The Database Schema Is the Runtime Source of Truth

When SQL runs, the database enforces physical constraints:

```sql
INSERT INTO customers(email, display_name, created_at)
VALUES (NULL, 'An', CURRENT_TIMESTAMP);
```

If column `email` is `NOT NULL` in the DB, the database rejects it regardless of Java entity annotations.

Conversely, if the mapping declares:

```java
@Column(nullable = false)
private String email;
```

yet the DB column is nullable, the database still accepts raw SQL writing `NULL` unless an actual constraint exists.

**Annotations do not replace DDL migrations** in a migration-owned schema architecture.

### 6.1. JPA Mappings and Database Constraints Serve Different Roles

- Mappings help the ORM construct SQL, bind/extract values, manage relationships, and handle lifecycle.
- Database constraints protect integrity across **all writers**, including JDBC, ETL, admin scripts, and other services.
- Bean Validation like `@NotNull` runs at the validation layer when configured; it does not replace `NOT NULL` in the database.
- Hibernate schema validation does not automatically convert mapping constraints into DB constraints.

For critical data, rely on proper DB constraints and verify them with tests.

## 7. `ddl-auto=validate`: A Drift Detection Tool at the ORM Layer

In Spring Boot with Hibernate:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

or the Hibernate property in manual bootstraps:

```properties
hibernate.hbm2ddl.auto=validate
```

Idea: when Hibernate bootstraps `SessionFactory`, it checks whether selected DB structures are compatible with entity mappings instead of creating or updating the schema.

If a table is missing:

```text
Schema-validation: missing table [customers]
```

If a column is missing:

```text
Schema-validation: missing column [loyalty_tier] in table [customers]
```

If a column type mismatches, an error like this may appear:

```text
Schema-validation: wrong column type encountered ...
```

Exact messages and check coverage depend on Hibernate major version, dialect, JDBC metadata, and naming strategy.

### 7.1. `validate` Does Not Alter Data

```properties
spring.jpa.hibernate.ddl-auto=validate
```

does not run `ALTER TABLE` to fix the DB. When validation fails, the application refuses to start, catching mismatches before serving traffic.

This **fail-fast** behavior is valuable in CI, staging, and suitable production environments.

### 7.2. Never Use `update` as a Production Migration Mechanism

```properties
spring.jpa.hibernate.ddl-auto=update
```

allows Hibernate to try updating the schema from mappings. It does not replace migration workflows with history, review, backfills, rollbacks, lock awareness, index migrations, and compatibility planning.

Specifically, automatic `update` is not a full semantic diff capable of dropping/editing all constraints properly. In migration-owned production:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

or:

```properties
spring.jpa.hibernate.ddl-auto=none
```

with validation executed in a separate step depending on architecture, is usually far sounder.

### 7.3. Comparing DDL Modes

| Mode | Primary Behavior | Suitable For |
| --- | --- | --- |
| `none` | No schema management via this mode | Production with a migration pipeline |
| `validate` | Partial schema check against metadata | Fail-fast at startup/tests |
| `create` | Creates schema, risking replacement of existing objects | Temporary test databases |
| `create-drop` | Creates then drops on `SessionFactory` close | Isolated tests; never on DBs with important data |
| `update` | Attempts to sync schema to mapping via DDL | Very limited dev; never replaces production migrations |

Note: Hibernate schema tooling also includes JPA schema-generation properties; avoid setting conflicting configuration groups or assuming identical precedence across versions.

## 8. Hibernate `validate` Is Not a Comprehensive Schema Diff

This is the single most important takeaway of this lesson:

**Hibernate's validator primarily checks structural elements needed for the ORM to function**, not a proof that every database schema detail matches migrations.

Depending on version/driver, validation can recognize:

- Whether mapped tables exist.
- Whether required columns exist.
- Certain JDBC/SQL type differences.
- Compatible sequences and increments/allocations in some setups.

However, do not rely on `validate` as the sole check guaranteeing:

- `NOT NULL`, `UNIQUE`, `CHECK`, and foreign-key actions are always right.
- Full index names and definitions.
- Triggers, views, and row-level security policies.
- Database defaults and generated expressions.
- Collations, partial indexes, and expression indexes.
- Privileges, grants, and extensions.
- Migration checksums and applied migration order.
- Existing data satisfying business invariants.
- Rolling upgrade compatibility across app versions.

A green `validate` startup only means **the checks the validator ran passed**. It does not mean the DB is 100% spotless.

## 9. Flyway `validate` Checks Migration History, Not Live Constraints

In Flyway, `validate` focuses on consistency between **migrations on classpath/filesystem** and **schema history**.

Issues it can detect (per Flyway version/config):

- An already-applied migration whose file was edited, changing its checksum.
- An already-applied migration file missing or renamed.
- Conflicting migration versions/metadata.
- Abnormal applied/pending/ignored/out-of-order states.
- History entries mismatched under tool rules.

Example flow:

```text
Repository:
  V1, V2, V3
        |
        v
Flyway validate
        |
        +-- Compare scripts with flyway_schema_history
        |
        v
Flyway migrate (if pending exist)
        |
        v
Actual database schema
```

**Flyway `validate` does not guarantee** a DBA didn't `DROP INDEX` after V3 succeeded. History can remain valid while the schema has drifted.

### 9.1. Do Not Edit Already-Applied Migrations

Once a migration is deployed:

```text
V2__create_purchase_orders.sql
```

do not edit V2 afterward to "patch" a bug in production. A checksum mismatch signals history was altered.

Instead of editing V2, create a new migration:

```text
V4__fix_order_status_constraint.sql
```

so every environment follows an auditable evolutionary history.

### 9.2. Be Cautious with `repair`

Flyway `repair` can fix history metadata/checksums in certain cases. **Never use `repair` as a default reflex when checksums fail**, as it can hide unauthorized migration edits or drifted environments.

Before repairing: determine the root cause, keep an audit trail, and compare released migrations against the actual schema; only repair under clear review knowing the exact behavior for your Flyway version.

## 10. Liquibase Validation and Diff

Liquibase manages changelogs/changesets and `DATABASECHANGELOG`.

XML changeset example:

```xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="add-loyalty-tier" author="team">
        <addColumn tableName="customers">
            <column name="loyalty_tier" type="varchar(20)"/>
        </addColumn>
    </changeSet>
</databaseChangeLog>
```

In practice you must also backfill and apply `NOT NULL` once valid values exist, per DBMS/data volume.

Liquibase typically provides:

- `validate` to verify changelog validity and changeset rules.
- `status` to inspect pending changesets.
- `update` to apply changes.
- `diff`, `diff-changelog`/snapshot tools to compare two databases/schemas per supported capabilities.

**Liquibase `validate` does not always check the entire physical schema.** To catch actual drift between a reference database and a target, run a properly configured schema diff/snapshot and review its output.

### 10.1. Diffs Often Produce Considerable "Noise"

Schema diffs can flag harmless differences caused by:

- Auto-generated constraint names.
- Drivers reporting JDBC types differently.
- Equivalent default expressions formatted differently.
- Different schemas/catalogs.
- Changed index names.
- Serial/identity/sequence representations.
- Collations/extensions or vendor metadata.

Hence a diff report is **input for triage**, not a 100% safe auto-generated migration script.

## 11. Startup Order: Migrations First, Hibernate Validation Second

When running the application, the desired sequence is:

```text
Acquire datasource
       |
       v
Run pending Flyway/Liquibase migrations
       |
       v
Validate Hibernate entity mapping against current DB schema
       |
       v
Build EntityManagerFactory successfully
       |
       v
Start serving requests
```

In Spring Boot, auto-configuration coordinates Flyway/Liquibase with JPA per lifecycle. Inspect actual config if the app manually defines multiple `DataSource`s/`EntityManagerFactory` instances.

Example:

```properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
```

When the migration runner finds pending migrations, it applies them per policy. Hibernate then verifies required structures. If validation fails, startup fails fast.

### 11.1. Do Not Let Hibernate Create the Schema Before Flyway

If misconfigured:

```properties
spring.jpa.hibernate.ddl-auto=create
spring.flyway.enabled=true
```

Hibernate may create/modify schemas in the same lifecycle, causing ownership collisions between the two tools.

Pick **one DDL owner** per database/environment. In migration-owned projects, Hibernate only validates; migrations handle schema changes.

### 11.2. Production May Not Run Migrations Inside Every Pod

With multiple replicas, a separate pipeline/job may need to run migrations ahead of app deployment instead of letting all pods contend for migration locks. Flyway/Liquibase have locking mechanisms, yet deployment architectures should specify who runs migrations and how migration failures behave.

One option:

```text
CI/CD:
  Build artifact
      -> Migration job (one controlled executor)
      -> Verify DB schema/version
      -> Deploy new application pods (ddl-auto=validate)
```

Startup migrations can still work in small systems provided locking, readiness, and failure handling are clearly designed.

## 12. Naming Strategy: Java Field Does Not Always Equal DB Column

Entity:

```java
private String displayName;
```

may map to `display_name` when using an appropriate physical naming strategy.

Merely changing:

```properties
spring.jpa.hibernate.naming.physical-strategy=...
```

can make Hibernate expect different column names while migrations leave names unchanged.

Concept:

```text
Java attribute
  displayName
       |
       v
Implicit logical name
       |
       v
PhysicalNamingStrategy
       |
       v
DB column
  display_name
```

When changing naming strategies or Hibernate/Spring Boot major versions, inspect:

- Table/column names for all entities.
- Join table/foreign-key columns.
- Embedded attribute names.
- Quoted identifiers and case folding.
- Default schema/catalog settings.
- Constraint/sequence names if generated by tools.

### 12.1. Use Explicit Names Where Drift Is Likely

```java
@Column(name = "display_name", nullable = false)
private String displayName;

@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

You do not have to declare every name explicitly, yet with long-lived schemas and manual SQL migrations, explicit names reduce reliance on naming-strategy defaults.

## 13. Schema, Catalog, and `search_path`

A table may reside in:

```text
public.customers
billing.customers
tenant_a.customers
```

If Hibernate searches the wrong default schema, the validator may report a missing table even though a table of that name exists in the database.

In mappings:

```java
@Table(name = "customers", schema = "billing")
```

or configuration:

```properties
hibernate.default_schema=billing
```

can specify the schema per architecture. In PostgreSQL, `search_path` also affects resolution of unqualified table names.

### 13.1. Do Not Accidentally Use Different Schemas in Flyway and Hibernate

Flyway might apply migrations to `public`, while Hibernate validates `billing.customers`. Align:

- Connection URL/schema.
- Flyway `schemas`, `defaultSchema`, and history table location.
- Hibernate `default_schema`/`@Table(schema)`.
- Database user privileges.
- Multi-tenant schema mappings.

A test using the same JDBC URL with a different `search_path` can produce baffling results.

### 13.2. Quoted Identifiers

PostgreSQL treats unquoted `CustomerData` as lowercase per identifier folding rules, whereas `"CustomerData"` preserves case.

If a migration writes:

```sql
CREATE TABLE "CustomerData" (...);
```

while Hibernate searches for `customerdata`, the validator may fail to find the right table.

Avoid quoted mixed-case names unless genuinely necessary; in legacy projects, declare mappings/quoting consistently.

## 14. Column Types: ORM Compatibility Is Not Just SQL Names

An attribute:

```java
@Column(precision = 18, scale = 2)
private BigDecimal total;
```

may correspond to:

```sql
NUMERIC(18, 2)
```

Yet if the DB has:

```sql
NUMERIC(10, 0)
```

saving fractional currency values may round or fail, and the numeric range is smaller than expected.

Types to inspect:

| Java/Hibernate Mapping | Common DB Representation | Risks |
| --- | --- | --- |
| `String` + `length` | `VARCHAR(n)`, `TEXT`, `NVARCHAR` | Truncation, index length, encoding |
| `BigDecimal` + precision/scale | `DECIMAL(p,s)`, `NUMERIC(p,s)` | Precision/scale loss, overflow |
| `Instant` | Timestamp, timestamp with timezone, UTC-normalized type | Offset/timezone interpretation |
| `LocalDate` | `DATE` | Timezone/conversion bugs on wrong mapping |
| `LocalDateTime` | `TIMESTAMP WITHOUT TIME ZONE` or equivalent | Timezone ambiguity |
| `UUID` | Native UUID, `BINARY(16)`, `VARCHAR(36)` | Driver/dialect/extraction |
| `Boolean` | `BOOLEAN`/`BIT`/`SMALLINT`/`CHAR` | Representation/converter mismatch |
| `Enum` | String/ordinal/native enum | Incompatible legacy values |
| JSON mapping | `JSON`/`JSONB`/`CLOB`/`VARCHAR` | Different DDL/types/indexes/operators |
| LOB | `BLOB`/`CLOB`/`OID` | JDBC lifecycle and dialect |

Do not assume two columns sharing a JDBC type code have 100% identical semantics. `VARCHAR(255)` and `VARCHAR(1000)` share the same basic JDBC type yet have different storage bounds.

### 14.1. `columnDefinition` Does Not Modify the Real DB

```java
@Column(
    name = "payload",
    columnDefinition = "jsonb"
)
private String payload;
```

`columnDefinition` affects schema generation/type expectations per provider, but does not modify existing database columns when migrations own the schema.

If the DB still uses `TEXT`, a migration is needed to convert the type (potentially requiring `USING ...::jsonb` in PostgreSQL), validating old data and updating indexes.

## 15. Enums: Mapping and Legacy Data Must Stay Compatible

Two common forms:

```java
@Enumerated(EnumType.ORDINAL)
private OrderStatus status;
```

stores the enum's ordinal number, while:

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

stores the enum name as supported by provider/dialect.

If a migration converts `SMALLINT` to `VARCHAR`, `ALTER COLUMN TYPE` alone may be insufficient; a **data migration** is needed.

PostgreSQL example (illustrating legacy states 0/1/2):

```sql
ALTER TABLE purchase_orders
ALTER COLUMN status TYPE VARCHAR(20)
USING CASE status
    WHEN 0 THEN 'DRAFT'
    WHEN 1 THEN 'PAID'
    WHEN 2 THEN 'CANCELLED'
    ELSE NULL
END;
```

Handle out-of-range values and constraints, and verify non-null output before applying `NOT NULL`. Using enum ordinals as business codes risks corruption whenever source code reorders constants.

### 15.1. Native PostgreSQL Enums Differ from `VARCHAR`

Hibernate versions/dialects may support native SQL enum types under specific conditions. A PostgreSQL native enum column and `@Enumerated(STRING)` are not guaranteed compatible across every Hibernate version. When migrations use native enums, test actual binding/extraction and schema validation on your exact stack.

## 16. Sequences, Identities, and Allocation

Schema drift is not restricted to columns.

Example entity:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_id_gen"
)
@SequenceGenerator(
    name = "order_id_gen",
    sequenceName = "order_id_seq",
    allocationSize = 50
)
private Long id;
```

Migration:

```sql
CREATE SEQUENCE order_id_seq
    START WITH 1
    INCREMENT BY 50;
```

Hibernate sequence optimizer/validation behavior depends on version. If a migration creates `INCREMENT BY 1` while the mapping expects allocation 50, some Hibernate configs fail with a mismatch on boot; other configs or legacy code risk generating colliding IDs if optimizer and sequence disagree.

Verify:

- The sequence exists in the right schema.
- Name and increment match the generator.
- Allocation size/mapping optimizer align.
- The current sequence value will not re-issue existing IDs.
- Initial value, max/min/cycle, and `USAGE` privileges.
- Other writers share the same sequence following the same convention.

### 16.1. Never Change `allocationSize` in Isolation in Production

Changing `allocationSize` in an entity without planning a sequence/optimizer migration can cause errors or ID uniqueness risks. Review behavior for your Hibernate version, current DB sequence state, and concurrent multi-version pods.

### 16.2. Identity Also Needs Matching DDL

If an entity uses:

```java
@GeneratedValue(strategy = GenerationType.IDENTITY)
```

yet the database ID column lacks an appropriate default/identity generator, `INSERT`s will fail when Hibernate expects the DB to generate keys.

Validation should not be the only check; run real integration tests calling `persist()` and reading back generated IDs.

## 17. Nullability: Mapping, DDL, and Data

Entity:

```java
@Column(nullable = false)
private String email;
```

Database:

```sql
email VARCHAR(255) NULL
```

This is an integrity mismatch; SQL outside Hibernate can still insert nulls.

Conversely:

```java
@Column(nullable = true)
private String nickname;
```

with DB `NOT NULL` causes persisting/flushing an entity with a null nickname to fail in the database.

### 17.1. Test Constraints at the Database Level

Do not just assert mapping annotations:

```java
assertNotNull(
    Customer.class.getDeclaredField("email")
);
```

Reflection tests do not prove the real database enforces `NOT NULL`.

Query `information_schema` or `DatabaseMetaData`, and test rolled-back transactions attempting to insert null when behavioral guarantees are needed.

### 17.2. Bean Validation Does Not Replace `NOT NULL`

```java
@jakarta.validation.constraints.NotNull
private String email;
```

is checked at the Bean Validation layer when integrated, yet direct SQL outside JPA bypasses Bean Validation. For long-lived data protection, DDL constraints remain the final gate.

## 18. Foreign Keys and JPA Relationships

Mapping:

```java
@ManyToOne(optional = false, fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Database needs FK:

```sql
CONSTRAINT fk_purchase_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(id)
```

However, things can diverge:

- `customer_id` column exists yet the FK was dropped.
- FK points to the wrong table/schema.
- FK allows `ON DELETE CASCADE` while business logic expects `RESTRICT`.
- FK is `DEFERRABLE`/`NOT DEFERRABLE` contrary to deployment assumptions.
- `customer_id` is nullable in the DB despite `optional=false`.
- Composite FK is missing a column.

`ddl-auto=validate` **should not be treated as full proof** of every FK property.

### 18.1. ORM Cascade Differs from `ON DELETE CASCADE`

```java
@OneToMany(cascade = CascadeType.REMOVE)
```

is Hibernate/JPA behavior when removing entities through the ORM.

```sql
ON DELETE CASCADE
```

is database FK behavior. They are not fully equivalent and differ in handling, versioning, and flushing.

If a migration adds `ON DELETE CASCADE` unexpectedly, external SQL `DELETE`s can wipe child data outside ORM paths. Verify FK actions separately.

## 19. Unique Constraints, Indexes, and Check Constraints

Entity has:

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

Corresponding DDL:

```sql
ALTER TABLE customers
ADD CONSTRAINT uk_customers_email UNIQUE (email);
```

An important query has an index:

```sql
CREATE INDEX idx_orders_customer_status
ON purchase_orders (customer_id, status);
```

And a business constraint:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT ck_orders_total
CHECK (total >= 0);
```

These objects are vital for **data integrity and performance**, yet Hibernate schema validation is not a full auditor of all unique/index/check definitions.

### 19.1. Missing Unique Constraints Cause Subtle Bugs

If you rely only on `@Column(unique=true)` or `@NaturalId` in Java while the DB lacks `UNIQUE`, two concurrent transactions can insert the same email in a race.

Even if the app checks email before inserting:

```text
T1: SELECT email -> not found
T2: SELECT email -> not found
T1: INSERT email
T2: INSERT email
```

Only a DB `UNIQUE` constraint (or an equivalently strong designed consistency mechanism) prevents duplicates at the database boundary.

### 19.2. Indexes Absent from Mappings Still Need Protection

A partial/expression index:

```sql
CREATE INDEX idx_paid_orders_recent
ON purchase_orders (id)
WHERE status = 'PAID';
```

is PostgreSQL-specific and may lack a complete JPA annotation equivalent.

Check indexes via catalog/schema snapshots or migration tests rather than expecting Hibernate metadata to verify all vendor-specific features.

## 20. Defaults, Computed Columns, and Triggers

Migration:

```sql
ALTER TABLE purchase_orders
ALTER COLUMN status SET DEFAULT 'DRAFT';
```

does not mean Hibernate omits `status` from `INSERT` when the Java field is null.

For example:

```java
private OrderStatus status;
```

if Hibernate sends:

```sql
INSERT INTO purchase_orders (status, ...) VALUES (NULL, ...);
```

the DB default **will not apply**, because `NULL` was explicitly provided for the column.

Defaults typically apply when the column is **omitted** or SQL uses `DEFAULT`, per DB semantics.

Options:

- Assign defaults in Java constructors/domain methods.
- Use `@PrePersist` where appropriate.
- Configure Hibernate generated/dynamic insert behavior and test it.
- Rely on DB defaults while explicitly configuring ORM `INSERT` to omit the column.

### 20.1. `@ColumnDefault` Is Not a Migration

Hibernate `@ColumnDefault` helps express defaults during DDL generation, yet **does not alter an existing database** when migrations own the schema. Nor does it initialize Java fields prior to `INSERT`.

### 20.2. Generated Columns and Triggers

Databases may use:

- `GENERATED ALWAYS AS` computed columns.
- Triggers updating `updated_at`.
- Server-side UUID generation.
- Row-level security policies.
- Audit triggers.

These details are not thoroughly verified by `ddl-auto=validate`. Check catalogs or write behavioral tests, and verify mappings read generated values accurately.

## 21. Inspecting Schemas with JDBC `DatabaseMetaData`

JDBC offers a relatively portable introspection API:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import javax.sql.DataSource;

public void inspectCustomers(DataSource dataSource)
        throws Exception {

    try (Connection con = dataSource.getConnection()) {
        DatabaseMetaData meta = con.getMetaData();

        try (ResultSet columns = meta.getColumns(
                con.getCatalog(),
                "public",
                "customers",
                "%"
        )) {
            while (columns.next()) {
                String name = columns.getString("COLUMN_NAME");
                int jdbcType = columns.getInt("DATA_TYPE");
                String typeName = columns.getString("TYPE_NAME");
                int size = columns.getInt("COLUMN_SIZE");
                int digits =
                    columns.getInt("DECIMAL_DIGITS");
                int nullable = columns.getInt("NULLABLE");

                System.out.printf(
                    "%s: %s typeCode=%d size=%d scale=%d nullable=%d%n",
                    name, typeName, jdbcType,
                    size, digits, nullable
                );
            }
        }
    }
}
```

With the PostgreSQL driver, `schemaPattern="public"` and `tableNamePattern="customers"` illustrate usage. On other DBs, case folding and catalog/schema parameters may differ.

### 21.1. Useful Metadata APIs

`DatabaseMetaData` offers:

```java
meta.getTables(catalog, schemaPattern, tableNamePattern, types);
meta.getColumns(catalog, schemaPattern, tableNamePattern, columnPattern);
meta.getPrimaryKeys(catalog, schema, table);
meta.getImportedKeys(catalog, schema, table);
meta.getExportedKeys(catalog, schema, table);
meta.getIndexInfo(catalog, schema, table, unique, approximate);
```

You can verify:
- Does the table exist?
- Column name/type/length/nullable?
- PK columns?
- FK referenced table/columns and update/delete rules?
- Indexes visible to JDBC metadata?

### 21.2. JDBC Metadata Also Has Limits

Not every DBMS/driver returns:
- Partial index predicates.
- Expression indexes.
- Deferrability details.
- Check constraint text.
- Triggers.
- RLS policies.
- Extensions.
- Enum values.

With PostgreSQL, querying `pg_catalog` is sometimes needed instead of relying solely on JDBC metadata.

## 22. SQL `information_schema` to Inspect the Real Schema

On PostgreSQL, you can query:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'purchase_orders'
ORDER BY ordinal_position;
```

Results let you compare:
- Does `customer_id` have `is_nullable = 'NO'`?
- Does `total` have precision/scale `(18,2)`?
- Does `status` have `VARCHAR` length 20?
- Does `version` have default 0?
- What type is `created_at`?

`information_schema` is conceptually portable, yet visibility and database-specific type rendering vary. Do not parse `data_type` assuming every dialect prints the exact same string for UUID/JSON/ENUM.

### 22.1. Querying Constraints on PostgreSQL

```sql
SELECT
    conname,
    contype,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'public.purchase_orders'::regclass
ORDER BY conname;
```

Reveals PK, FK, `UNIQUE`, and `CHECK`. `contype` and `pg_get_constraintdef` are PostgreSQL-specific.

### 22.2. Checking Indexes

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'purchase_orders'
ORDER BY indexname;
```

A schema test can assert key indexes exist with matching definitions, though avoid raw string equality on `indexdef` as DB versions format output differently; normalize or check essential attributes.

### 22.3. Checking Sequences

```sql
SELECT
    schemaname,
    sequencename,
    increment_by,
    cache_size
FROM pg_sequences
WHERE schemaname = 'public'
ORDER BY sequencename;
```

Applies only to PostgreSQL versions supporting `pg_sequences`. For `IDENTITY`-backed sequences or custom schemas, check the actual owning object.

## 23. Checking Drift via Schema Snapshots / Reference Databases

A strong workflow:

1. Create an empty database using the same DBMS major version as production.
2. Apply **all repository migrations** in order.
3. Capture a structural snapshot of `tables, columns, constraints, indexes, sequences, views...`.
4. Capture a snapshot of the target environment (staging/prod) using a read-only account.
5. Compare structures, filtering out whitelisted system/ephemeral objects.
6. Triage differences and author new migrations as needed.

Model:

```text
Repository migrations
         |
         v
Ephemeral reference DB
         |
         +--------------------+
         |                    |
         v                    v
Reference schema         Target schema snapshot
         |                    |
         +---------diff-------+
                   |
                   v
           Drift report/review
```

A **reference database** beats guessing expected schemas from individual SQL files alone, because migrations can include backfills, conditionals, and vendor-specific behavior.

### 23.1. Do Not Compare Prod Schemas by Granting CI DDL Privileges

A production drift detector needs appropriate **read-only metadata access**. Never let an "auto-sync" step execute destructive `ALTER`/`DROP` upon spotting differences.

Diff reports must be reviewed; remediation goes through the migration/release process.

## 24. Testing Migrations on Both Empty DBs and DBs with Data

A migration can pass on an empty DB yet fail on a real database.

Example:

```sql
ALTER TABLE customers
ADD COLUMN loyalty_tier VARCHAR(20) NOT NULL;
```

On an empty table it succeeds. On a table with existing rows, DBMSs reject it because existing rows lack a value for the new column.

Therefore CI needs two test types:

**Fresh-install test**
- Create clean DB.
- Run all migrations from the start.
- Hibernate `validate`.
- Insert/load via ORM.

**Upgrade-path test**
- Initialize DB at the previous schema version.
- Seed realistic data and edge cases.
- Apply pending migrations.
- Hibernate `validate`.
- Verify data is preserved/backfilled and business behavior works.

A pipeline testing only fresh installs misses many production migration bugs.

## 25. Testcontainers with PostgreSQL and Flyway

With Spring Boot, Testcontainers runs a DBMS close to production:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.ResultSet;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Testcontainers
class SchemaContractIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProps(DynamicPropertyRegistry props) {
        props.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        props.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        props.add(
            "spring.datasource.password",
            postgres::getPassword
        );

        props.add(
            "spring.jpa.hibernate.ddl-auto",
            () -> "validate"
        );
        props.add(
            "spring.flyway.enabled",
            () -> "true"
        );
    }

    @Autowired
    DataSource dataSource;

    @Test
    void customersEmailColumnIsNotNullable()
            throws Exception {

        try (Connection con = dataSource.getConnection();
             ResultSet rs =
                 con.getMetaData().getColumns(
                     con.getCatalog(),
                     "public",
                     "customers",
                     "email"
                 )) {

            assertTrue(rs.next(), "Missing customers.email");

            int nullable = rs.getInt("NULLABLE");

            assertEquals(
                java.sql.DatabaseMetaData.columnNoNulls,
                nullable
            );
        }
    }
}
```

Conditions for this test to be genuinely valuable:

- `spring-boot-starter-data-jpa`/Hibernate and Flyway dependencies are present.
- `db/migration` is packaged on the test runtime classpath.
- Database image version is explicitly pinned.
- Container starts before datasource bootstrap via Testcontainers/JUnit integration.
- Spring Boot runs Flyway before Hibernate metadata validation per configuration.
- Tests do not use `create-drop` schemas in place of migrations.

### 25.1. Watch Out for `@DataJpaTest` and Embedded DBs

In some setups, `@DataJpaTest` replaces the datasource with an embedded database by default when auto-configured. When using Testcontainers, ensure tests **actually connect to the container**, potentially needing:

```java
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
```

depending on Spring Boot version and test annotations.

If the test accidentally targets H2, a green `validate` proves only that mappings match the generated H2 schema—not that PostgreSQL migrations are right.

### 25.2. Do Not Treat Testcontainers as the Whole Migration Test Suite

Fresh DB containers lack historical data. Supplement with upgrade-path or snapshot-based tests for risky migrations.

## 26. Schema Contract Tests for Indexes, FKs, and Constraints

JDBC metadata can verify FKs:

```java
try (Connection con = dataSource.getConnection();
     ResultSet keys =
         con.getMetaData().getImportedKeys(
             con.getCatalog(),
             "public",
             "purchase_orders"
         )) {

    boolean fkExists = false;

    while (keys.next()) {
        String fkColumn = keys.getString("FKCOLUMN_NAME");
        String pkTable = keys.getString("PKTABLE_NAME");

        if ("customer_id".equalsIgnoreCase(fkColumn)
                && "customers".equalsIgnoreCase(pkTable)) {
            fkExists = true;
        }
    }

    assertTrue(fkExists);
}
```

This checks that FK column `customer_id` references `customers`; production-grade tests should also check `PKCOLUMN_NAME`, delete/update rules, schema, multi-column key ordering, and expected constraint name if the name is part of the contract.

For PostgreSQL-specific `CHECK`/partial indexes:

```java
String sql = """
    select conname, pg_get_constraintdef(oid)
    from pg_constraint
    where conrelid = 'public.purchase_orders'::regclass
    """;
```

Use `JdbcTemplate`/JDBC to assert `ck_purchase_orders_total_nonnegative` exists with the non-negative total condition, or run a **behavioral test** attempting to insert a negative total inside a rolled-back transaction.

### 26.1. Metadata Tests and Behavioral Tests Complement Each Other

- Metadata tests prove the structure/constraint is present.
- Behavioral tests prove the DB rejects invalid data in concrete scenarios.
- ORM integration tests prove Hibernate actually binds/extracts the data.

If a `CHECK` constraint has the right name yet a broken expression, asserting only its name is insufficient.

## 27. Behavioral Tests for Drift-Prone Areas

Behaviors to test after migrations and Hibernate `validate`:

1. Does `persist(Customer)` generate valid IDs and `INSERT` cleanly?
2. Saving `BigDecimal("123.45")`, does reading it back preserve scale and value?
3. Does `Instant` through DB/JDBC match instant/timezone expectations?
4. Reading/writing `STRING` enums works for all existing values?
5. Does inserting a duplicate email fail via `UNIQUE` constraint?
6. Does inserting an order with a nonexistent `customer_id` fail via FK?
7. Does inserting `total = -1` fail via `CHECK`?
8. Does `@Version` increment properly via managed `UPDATE`?
9. Do queries on index-critical columns get sensible SQL plans on sufficiently large datasets?
10. Do entities with secondary tables/embedded attributes read/write all columns?

### 27.1. Testing Constraint Errors Needs Rollbacks / Fresh Contexts

When the database throws an exception on flush due to `UNIQUE`/FK, the transaction may be marked rollback-only. Do not keep using the same `EntityManager` to run more assertions as if nothing failed.

Separate test transactions, roll back, and close the context after constraint violations; with Spring test-managed transactions, watch out for rollback-only semantics.

## 28. Drift Caused by Manual Edits in Production

A DBA runs:

```sql
ALTER TABLE purchase_orders
DROP CONSTRAINT ck_purchase_orders_total_nonnegative;
```

Migration history stays unchanged. Hibernate may still boot because all mapped fields remain present.

Hence you need:

- Policies requiring all schema changes to pass migration code review.
- Least-privilege DDL restrictions on the runtime application user.
- Auditing DDL events if supported by the DBMS.
- Periodic schema snapshots/diffs against production.
- Alerts for drift on critical constraints/indexes/sequences.
- Never patching production with Hibernate `update`.

If an emergency hotfix truly requires direct SQL, backport it into tracked migration history and reconcile promptly—never let the repo and DB diverge long-term.

## 29. Three Environments on Three Different Schema Versions

Example:

```text
development : migrations V1..V12
staging     : migrations V1..V11
production  : migrations V1..V10
```

This can be a normal release state, not necessarily broken drift. What matters is that **each deployed application build is compatible with that environment's schema version**.

When verifying:

- Compare script versions against the release manifest.
- Know each environment's target migration.
- Confirm no failed/partial migrations exist.
- Never compare staging V11 straight to production V10 and label it drift without release context.
- Check the exact tenant/schema/database in multi-DB systems.

### 29.1. Record App Build Version Alongside Migration Version

Example in deployment metadata:

```text
app.version=2.7.0
db.migration.target=V12
hibernate.version=6.x
database=PostgreSQL 16
```

Values are illustrative. Maintaining a version matrix helps triage "app has new code yet migration hasn't run" errors and orchestrates rolling deploys.

## 30. Rolling Deployment and Expand–Contract Migrations

Multi-pod systems cannot always "rename a column immediately" while old pods stay running.

Suppose renaming `customer.name` to `display_name`:

**Expand phase**
- Add nullable `display_name`.
- Deploy compatible read/write or dual-write code.
- Backfill from `name`.
- Verify data.

**Migrate traffic phase**
- Deploy all pods reading `display_name`.
- Confirm zero writers/readers still touch `name`.

**Contract phase**
- Ensure `display_name` `NOT NULL`/constraints.
- Drop `name` via migration once old pods are gone.
- Remove dual-write.

Diagram:

```text
Schema V1           Schema V2 expand           Schema V3 contract
  name                  name                      display_name
                        display_name
    |                      |                            |
  App old          App old + App new                 App new
```

**Schema validation must account for the compatibility window.** A new Hibernate build can fail `validate` before the new column appears; an old Hibernate build can fail or error queries if the old column drops too soon.

Never design rollouts assuming all app instances switch versions at one atomic instant.

## 31. Transactions and Locks When Running Migrations

Some DDL can:

- Run inside a transaction and roll back (depending on DBMS/operation).
- Not support running inside transactions.
- Hold table locks blocking queries.
- Rebuild indexes slowly.
- Backfill millions of rows consuming WAL/redo and I/O.
- Increase replication lag.

Flyway/Liquibase manage migration history/locking per tool and DB capabilities, yet **a syntactically valid migration can still be operationally dangerous**.

PostgreSQL example:

```sql
CREATE INDEX CONCURRENTLY ...
```

cannot run inside a standard transaction block; the migration pipeline must configure execution appropriately per tool and operation.

Another DB may use different online index DDL. Do not copy `CONCURRENTLY` SQL across dialects.

### 31.1. Testing Migrations with Production-Like Data

Alongside schema validation, measure:
- Migration duration.
- Lock durations and blocked sessions.
- Disk/log growth.
- Index build time.
- Replication lag.
- Backfill throughput.
- Rollback/roll-forward behavior.

A migration adding an index in 20 ms on an empty table does not prove it is safe on a production table with billions of rows.

## 32. Snapshots and Checksums Must Not Be Used for the Wrong Purpose

There are at least three kinds of "checksums/snapshots":

1. **Migration checksum**: detects whether a script changed relative to history.
2. **Schema snapshot fingerprint**: describes physical structure at a point in time.
3. **Data checksum**: describes or verifies data values per defined calculation/bounds.

They are distinct.

- Equal migration checksums do not prove current schemas match.
- Matching schema fingerprints do not prove data contents match.
- Matching data checksums do not prove FKs/indexes/defaults are intact.

A sound drift detector pairs each check with its actual goal instead of letting one `"validate OK"` stamp cover all dimensions.

## 33. Multiple Datasources and Persistence Units

An application may use:
- A primary transactional database.
- A reporting database.
- One tenant database per customer.
- One persistence unit for catalog and one for billing.

Verify **each datasource and each `EntityManagerFactory` independently**:

```text
DataSource billing
  -> Flyway billing migrations
  -> Hibernate billing EMF
  -> billing schema validation

DataSource catalog
  -> Liquibase catalog changesets
  -> Hibernate catalog EMF
  -> catalog schema validation
```

Never validate only the primary datasource and assume secondary datasources match.

### 33.1. Multi-Tenant Schemas/Databases

With schema-per-tenant or database-per-tenant, one tenant might miss V12 while another applied it. You need:
- An accurate tenant registry.
- Migration history and schema snapshots per target tenant.
- Canary tenants / staged rollouts.
- Error aggregation and retries.
- Tenant identifiers in drift alerts.
- Stopping deployments if tenant failure rates exceed thresholds.

Running `ddl-auto=validate` on the default tenant at startup does not verify all tenant schemas.

## 34. Do Not Auto-Generate "Fix-All Migrations" from Metadata

Hibernate has schema generation and diff tools, and Liquibase has `diff-changelog`, yet **diff output does not equal a production-safe migration**.

Scenario:

```text
New code:
  @Column(name="display_name")

Old DB:
  name
```

A schema diff lacking business context may propose:
- `DROP` `name`.
- `ADD` `display_name`.

If applied blindly, old `name` data is lost. Real migrations require:
- `ADD`.
- `BACKFILL`.
- Dual-write/read transition.
- `VALIDATE`.
- `DROP` later.

Similarly, narrowing `NUMERIC(18,2)` to `NUMERIC(8,2)` can invalidate large existing amounts. A diff tool cannot infer rounding rules or business contracts.

**Schema diffs are signals requiring reviewed action**, not permission to auto-mutate production DBs.

## 35. A Multi-Layered Protective CI Workflow

Recommended pipeline:

```text
Code change
   |
   v
1. Check migration naming/history consistency
   |
   v
2. Build application and migration artifact
   |
   v
3. Start isolated production-like DB
   |
   v
4. Apply every migration from scratch
   |
   v
5. Bootstrap Hibernate with ddl-auto=validate
   |
   v
6. Assert critical DB metadata/contracts
   |
   v
7. Run ORM integration tests
   |
   v
8. Test upgrade from prior released schema
   |
   v
9. Generate reviewed schema snapshot/diff
   |
   v
10. Deploy with migration/rollback plan
```

What each layer catches well:

| Layer | Catches Best |
| --- | --- |
| Migration validate | Changelog/history checksum/version consistency |
| Fresh migrations | Missing scripts, DDL syntax errors, ordering dependencies |
| Hibernate validate | Missing mapped tables/columns, certain type/sequence mismatches |
| Metadata contract tests | Critical FKs, uniques, not-nulls, indexes, defaults |
| Behavioral integration tests | DML, converters, enums, FK/unique enforcement |
| Upgrade tests | Backfills and compatibility with pre-existing data |
| Schema snapshot/diff | Drift introduced outside the migration pipeline |
| Production monitoring | Manual DDL, multi-node/tenant discrepancies |

### 35.1. Do Not Use H2 as a Production Compatibility Oracle

H2 is useful for lightweight unit/integration tests, yet PostgreSQL/MySQL/Oracle/SQL Server differ in:
- Data types.
- Identity/sequences.
- JSON/UUID.
- Enums.
- DDL transactions.
- Constraints/defaults.
- Collations/timezones.
- SQL dialects and index semantics.

If production is PostgreSQL, at least the critical schema contract suite must run against a matching PostgreSQL container/instance.

## 36. Production Startup and Health Checks

An application with `ddl-auto=validate` fails startup on mismatch. This is a good fail-fast mechanism, requiring deployment planning:

- Migrations must run first if the new app needs new columns.
- Readiness turns green only after `EntityManagerFactory` bootstraps cleanly.
- Avoid infinite crash-restart loops on unrecoverable schema errors.
- Log errors with enough detail to pinpoint table/column/type.
- Never flip `ddl-auto=update` in an emergency just to get pods running.
- Keep the old app serving if a new migration/deployment fails per rollback strategy, when compatible.

### 36.1. Even a Correct Schema May Lack Permissions

The validator might see a table while the runtime user lacks `SELECT`/`INSERT`/`UPDATE` or sequence `USAGE` privileges. To ensure the app works, add permission checks or integration tests running as the **exact production runtime database role**.

Never run all tests as superuser and assume the application user can access everything.

## 37. Triaging a Startup Validation Error

Suppose logs show:

```text
Schema-validation: missing column [loyalty_tier]
in table [customers]
```

Workflow:

1. Identify the exact application artifact/build and `Customer` entity.
2. Confirm the actual JDBC URL, schema, user, and tenant.
3. Check which migration was meant to add `loyalty_tier`.
4. Check Flyway/Liquibase history: is the migration pending, failed, or applied?
5. Query `information_schema.columns` to verify whether the physical column exists.
6. If the column lives in another schema, fix schema/naming config instead of adding a duplicate column.
7. If the migration has not run, apply it via the release process.
8. If history says it ran yet the column is missing, investigate manual DDL/drift.
9. If mapping renamed a column while the migration lacked backfill, author a proper new migration.
10. Re-run Hibernate `validate` and integration tests.
11. Never edit an already-applied migration file to hide checksum errors.
12. Record the root cause and add a corresponding CI check.

### 37.1. `"wrong column type"` Errors

Inspect:
- Actual SQL type and JDBC type code.
- Hibernate version/dialect and preferred SQL type settings.
- Attribute annotations like `@JdbcTypeCode`, `@Enumerated`, converters.
- Target migration DBMS.
- Driver metadata behavior.
- Whether existing data is valid for the desired type.

Never tweak `columnDefinition` merely until the validator shuts up without confirming runtime binding/extraction works properly.

### 37.2. Sequence Increment Mismatch Errors

Compare:
- `@SequenceGenerator(allocationSize=...)`.
- DB sequence increment.
- Hibernate ID optimizer/version.
- Existing ID ranges and concurrent deployments.

Fix mapping/migration coherently per plan rather than silencing validation.

## 38. Distinguishing Schema Drift from Corrupt Data

A schema can be valid while data is wrong:

```sql
SELECT COUNT(*)
FROM purchase_orders
WHERE total < 0;
```

If the DB lacked a `CHECK` constraint, bad data indicates an integrity gap. Even after adding `CHECK` in a new migration, older legacy data may need remediation/backfill depending on DB constraint validation state.

A schema drift detector checking columns/indexes will not verify all domain invariants. For changes involving backfills, add data checks:

```sql
SELECT COUNT(*)
FROM customers
WHERE loyalty_tier IS NULL;
```

Expect `0` before adding `NOT NULL`.

### 38.1. Do Not Run Heavy Data Checks on Production Hot Paths

`COUNT(*)` or large table scans consume heavy I/O. Use evaluated migration validation queries, suitable indexes, batched scanning, or offline checks. Never put full-table scans inside per-request health checks.

## 39. Common Errors and Anti-Patterns

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Flyway `validate` green yet FK missing | Valid history; FK dropped outside migrations | DB metadata/schema diff |
| Hibernate `validate` green yet `UNIQUE` missing | Validator does not audit all constraints | Contract tests/schema catalog |
| Hibernate reports missing table | Wrong schema/`search_path` or unmigrated | Check connection/schema/history |
| Hibernate reports missing column | New entity missing migration | Create/apply proper migration |
| Hibernate reports wrong type | Enum/JSON/UUID/temporal/dialect mismatch | Check mapping, JDBC metadata, migrations |
| App passes on H2, fails on prod | DB dialect/DDL differences | Testcontainers on production DB |
| `ddl-auto=update` edits prod uncontrollably | Mixed DDL ownership | Migration-owned schema, `validate` |
| Checksum mismatch | Applied migration edited | Review history, new migration; no careless repair |
| Migration passes empty DB, fails prod | Existing rows/backfills/locks | Upgrade-path and load tests |
| Runtime role fails sequence generation | Missing `USAGE`/privileges | Test with exact DB role |
| Duplicate emails despite `unique=true` | DB lacks unique constraint | Add/migrate `UNIQUE`, clean existing data |
| `@Version` behaves wrongly | Mismatched version column/mapping/DML paths | Test optimistic locking and schema types |
| Bulk update leaves L1 stale | ORM state out of sync | Refresh/clear transaction context properly |
| Index missing after DBA edit | Manual drift | Snapshot diff and DDL audit |
| New pods fail while old pods remain | Migration lacks expand–contract | Design compatibility windows |
| Flyway and Hibernate both create tables | Two DDL owners | Disable create/update in migration-owned app |
| Tenants on diverging schemas | Migration missed some tenants | Per-tenant history/validation |
| Tests run as superuser | Permission drift undetected | Test runtime DB role |
| Schema diff flags hundreds of false positives | Default names/type rendering differ | Normalize/whitelist and manual triage |
| "Fixing" validation by tweaking annotations blindly | Masks mismatch instead of fixing root cause | Lock expected schema, migrate properly |

## 40. Scenario Exercises

### Exercise 1 — Flyway Green Yet DB Wrong

Flyway `validate` succeeds, yet `purchase_orders` lacks the `customer_id` FK to `customers`.

**Answer:** Flyway compares scripts against history, without verifying the FK still exists. Use metadata/catalog/contract tests and investigate manual DDL.

### Exercise 2 — Is Hibernate `validate` Enough?

An app runs with `ddl-auto=validate` and boots cleanly. Is `email` guaranteed to be `UNIQUE` in the database?

**Answer:** No. The validator is not a full constraint auditor; verify `UNIQUE` via database metadata or behavioral tests.

### Exercise 3 — Missing Migration for a New Field

A dev adds `@Column(name="loyalty_tier")`; the app fails with `missing column`.

**Answer:** Author a new migration to add the column, backfill if needed, and apply constraints; never turn on `update` casually in production.

### Exercise 4 — `NULL` Before `NOT NULL`

A table has 10 million customers. A migration adding `loyalty_tier VARCHAR(20) NOT NULL` with no default fails.

**Answer:** Use staged expand/backfill/validate/`NOT NULL` with a performance and locking plan.

### Exercise 5 — Editing an Old Migration

V2 already applied in prod; a developer edits V2 and Flyway reports a checksum mismatch.

**Answer:** Never edit released historical migrations. Author a new corrective migration; use `repair` only under reviewed justification.

### Exercise 6 — Wrong Schema

`billing.customers` exists yet Hibernate looks for `public.customers`.

**Answer:** Align `@Table(schema)`, Hibernate default schema, Flyway schema settings, and JDBC `search_path`.

### Exercise 7 — `BigDecimal` Mismatch

Entity declares `BigDecimal precision=18 scale=2`, yet DB has `NUMERIC(10,0)`. What are the risks?

**Answer:** Fractional truncation/smaller numeric range, binding/validation failures. Migrate the type properly and inspect existing data.

### Exercise 8 — Sequence Mismatch

Entity `allocationSize=50`, DB sequence `INCREMENT BY 1`. Should we disable `validate`?

**Answer:** No. Inspect Hibernate optimizer/version and align mapping/sequence through a planned migration ensuring ID uniqueness.

### Exercise 9 — UUID/JSON

H2 tests storing JSON as `VARCHAR` pass; production PostgreSQL uses `JSONB` and reports a type mismatch.

**Answer:** Test against PostgreSQL with the actual mapping/driver/DDL; H2 does not prove `JSONB` compatibility.

### Exercise 10 — Unique Yet Unprotected

`@Column(unique=true)` is in code, yet raw SQL inserts duplicate emails cleanly.

**Answer:** The DB lacks unique enforcement. Annotations do not replace schema migrations; create the constraint after resolving duplicate data.

### Exercise 11 — `CHECK` Constraint

A migration creates `CHECK(total >= 0)`, yet a schema diff compares only columns. Is that sufficient?

**Answer:** No. Inspect constraints via catalog or behavioral tests with negative totals.

### Exercise 12 — DB Default

The DB has `status DEFAULT 'DRAFT'`. Hibernate `INSERT`s `status=NULL`. Does the default apply?

**Answer:** Not under normal semantics; defaults apply when the column is omitted/`DEFAULT`. Assign the Java value or explicitly configure insert omission.

### Exercise 13 — Two Versions Rolling

Old app reads `name`, new app reads `display_name`. Can `name` be `DROP`ped immediately when deploying the new app?

**Answer:** No while old pods remain running. Use expand–contract and a compatibility window.

### Exercise 14 — Fresh-Install Passes, Upgrade Fails

Migration V5 passes on an empty database yet fails on production containing data.

**Answer:** Missing upgrade-path tests with legacy rows; add backfills, staging migrations, and load/lock plans.

### Exercise 15 — Manual Hotfix

A DBA adds an index directly in production to rescue latency. How do you prevent long-term drift?

**Answer:** Capture the DDL, formalize it as a reviewed migration across all environments, and reconcile history/schema per workflow.

### Exercise 16 — Multiple Tenants

App validation runs only on the default tenant; other tenants miss a column. Can the system be considered consistent?

**Answer:** No. Maintain migration history/validation for every tenant schema/database in operational scope.

### Exercise 17 — App Runtime Privileges

CI passes as superuser, yet the prod user lacks privileges to use a sequence.

**Answer:** Missing role-permission contract tests; run behavioral tests using a DB role matching production.

### Exercise 18 — Can Schema Diffs Auto-Apply?

A diff proposes dropping `name` and adding `display_name` to match a new entity.

**Answer:** Do not auto-apply. That can lose data; design backfill/dual-read/write migrations and proper contract phases.

## 41. References

- [Hibernate ORM User Guide — Schema Generation](https://docs.hibernate.org/stable/orm/userguide/html_single/#schema-generation): schema tools, generation/validation, and configuration.
- [Hibernate ORM User Guide — Mapping Types](https://docs.hibernate.org/stable/orm/userguide/html_single/#basic): basic type mapping, JDBC/Java types, and mapping options.
- [Hibernate ORM User Guide — Identifiers](https://docs.hibernate.org/stable/orm/userguide/html_single/#identifiers): ID generation, sequences, identity.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): schema generation, entity metadata, mapping, constraints, and lifecycle.
- [Spring Boot Reference — Database Initialization](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html): Flyway/Liquibase/JPA schema initialization.
- [Flyway Documentation](https://documentation.red-gate.com/fd/): migrations, schema history, migrate/validate/repair, and compatibility.
- [Liquibase Documentation](https://docs.liquibase.com/): changelogs, validate, update, status, diff, and snapshots.
- [Testcontainers Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): integration tests using PostgreSQL containers.
- [JDBC `DatabaseMetaData` Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/DatabaseMetaData.html): introspection of tables, columns, indexes, and keys.
- [PostgreSQL Information Schema](https://www.postgresql.org/docs/current/information-schema.html): schema objects and SQL metadata.
- [PostgreSQL System Catalogs](https://www.postgresql.org/docs/current/catalogs.html): `pg_constraint`, `pg_indexes`, `pg_sequences`, and database metadata.

**Version scope:** Hibernate validator behavior, metadata inspection, naming strategies, sequence validation, Flyway/Liquibase CLI, and SQL syntax vary across major versions, database drivers/dialects, and configurations. In particular, PostgreSQL examples are not 100% portable to MySQL, Oracle, or SQL Server. Consult official documentation and verify on your exact stack.

## Conclusion

**Migration history, database schema, and Hibernate metadata are three distinct perspectives**, so consistency must be verified across multiple layers. Flyway/Liquibase manage schema change history without guaranteeing every constraint/index remains intact; Hibernate `ddl-auto=validate` catches certain table/column/type/sequence bugs yet is not a full schema diff. Database metadata, integration tests, and schema snapshots fill those gaps.

A reliable workflow is: **author a migration for every mapping change → apply migrations to a production-equivalent database → bootstrap Hibernate with `validate` → verify critical constraints/indexes/defaults → run ORM behavioral tests and upgrade-path tests → monitor drift in staging/production**. In multi-pod/multi-tenant systems, also account for compatibility windows, migration locks, and version matrices.

Never use `ddl-auto=update`, edit historical migrations, run uncontrolled `repair`, or auto-apply schema diffs to paper over mismatches. Use reviewed migrations, fail-fast validation, introspection on real databases, and business-level data testing to keep all three sources aligned across every deployment.
