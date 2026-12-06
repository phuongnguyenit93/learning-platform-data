# Limits of Auto Schema Updates When Data Preservation Is Required

## 1. The Problem: Changing an Entity Does Not Mean Transforming Data

While learning Hibernate, a very convenient setting is:

```properties
hibernate.hbm2ddl.auto=update
```

or with Spring Boot:

```properties
spring.jpa.hibernate.ddl-auto=update
```

When a developer adds a field to an entity or creates a new entity, Hibernate can attempt to adjust the database structure based on the mapping metadata. This approach speeds up prototyping, but easily fosters a misconception:

> If Hibernate can automatically update tables, it can also migrate the schema without losing existing data.

This is **not a guarantee of schema update**. Hibernate understands entity names, attributes, data types, and many mapping rules. It cannot automatically infer the full **business meaning** of already-stored data.

Example:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name")
    private String fullName;
}
```

After refactoring:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;
}
```

Hibernate can observe that the new mapping requires `display_name` while the table currently has `full_name`. Yet there is no information confirming this is a **column rename** rather than **adding a new concept**.

A possible outcome:

```text
Before:
customers
  id | full_name
  1  | "Nguyễn An"
  2  | "Lê Bình"

After an add-column-style schema change:
customers
  id | full_name   | display_name
  1  | "Nguyễn An" | NULL
  2  | "Lê Bình"   | NULL
```

Data in the old column remains there, while new application code may read `display_name = NULL`. If the new column is required to be `NOT NULL` immediately, the `ALTER` may fail because rows already exist.

Goal of this lesson: understand these limits, know when to use `update`/`validate`, and design **intentional, versioned, verified** migrations to preserve data in Hibernate systems.

## 2. Three Layers to Distinguish: Mapping, Schema, and Data

Do not treat an entity class as the entire database.

| Layer | Includes | Who Is Primarily Responsible? |
|---|---|---|
| Java/ORM mapping | Entities, fields, annotations, associations, inheritance, ID generators | Application and Hibernate |
| Database schema | Tables, columns, data types, indexes, FKs, `CHECK`, sequences, triggers, views, privileges | Database/migration tool |
| Historical data | Rows, values, relationships, business states, data versions | Business logic and migration logic |

Example annotation:

```java
@Column(
    name = "email",
    length = 254,
    nullable = false,
    unique = true
)
private String email;
```

The annotation states that the target schema needs a non-null, unique `email` column. However, it **does not say**:

- If existing rows have `email IS NULL`, how should they be handled?
- Are two accounts sharing an email allowed to be merged?
- Should emails be trimmed, lowercased, or Unicode-normalized?
- If an email longer than 254 characters exists, may it be truncated?
- While the old application is still writing, will the new constraint break old requests?
- Are dashboards, ETL, CDC, or other services using this column?

Those are data migration decisions and cannot be inferred solely from annotations.

## 3. What Does Hibernate Schema Management Do?

Hibernate provides schema management tooling, commonly invoked via `hibernate.hbm2ddl.auto`. When initializing `SessionFactory`/`EntityManagerFactory`, the tool can read mappings and JDBC database metadata to generate or check certain DDL.

Common values:

| Value | General Behavior | When Suitable? |
|---|---|---|
| `none` | Does not create, modify, or validate schema via this mode | Schema is managed by another tool |
| `validate` | Checks compatibility of schema parts supported by validator; does not alter | Production after migration |
| `update` | Attempts to update some structural differences from mapping | Dev/prototype with unimportant data |
| `create` | Creates new schema; may drop/recreate existing objects | Temporary test DBs with no data to preserve |
| `create-drop` | Creates on startup and drops on `SessionFactory` close lifecycle | Disposable test databases |

Hibernate also has other schema tooling/actions and standard Jakarta Persistence schema generation mechanisms. The table above summarizes commonly seen modes.

### Two Important Points

1. **`update` is not a data migration inference engine.**
2. Exact DDL behavior depends on **Hibernate version, SQL dialect, JDBC metadata, and current database**.

Do not conclude "Hibernate never changes column types" or "Hibernate always creates index X". Some versions/dialects can execute specific `ALTER` statements. What is missing is a **general guarantee** that all data and business constraints are safely converted.

## 4. What Can `update` Handle?

When mappings change, Hibernate can detect that a table or column does not exist yet and emit additive DDL if supported. Some differences in sequences, constraints, or types may be handled depending on version/dialect.

Example of an entirely new entity:

```java
@Entity
@Table(name = "categories")
public class Category {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;
}
```

On a dev database lacking the `categories` table, auto-create/update can create the table. This case **requires little old-data transformation**, making it convenient.

Conversely, changing a `VARCHAR` holding historical values into a new enum/business model is more than a DDL statement. Even if the tool changes the physical type, it will not necessarily transform the **values** properly.

### Do Not Expect Auto-Update to:

- Recognize a renamed column instead of adding a new one.
- Move data when splitting/merging two tables.
- Deduplicate rows before creating `UNIQUE`.
- Choose valid values for existing rows when adding `NOT NULL`.
- Clean up orphan references before adding a foreign key.
- Preserve precision when converting amounts/dates/enums.
- Coordinate old and new schemas during rolling deployments.
- Provide batched backfills, checkpoints, and business rollbacks.
- Run non-blocking DDL on large tables.
- Maintain versioned history and schema reviews.

**Do not rely on auto-update to decide things only the business owner knows.**

## 5. Renaming a Java Field Does Not Always Require Renaming the SQL Column

If merely refactoring code:

```java
// Before
@Column(name = "full_name")
private String fullName;

// After
@Column(name = "full_name")
private String displayName;
```

then the `full_name` column in the database continues to be used. If semantics do not change, renaming the Java property can be done **without DDL**.

This is a benefit of ORM mapping: code names and physical names can differ.

HQL/Criteria use the new Java property name `displayName`, whereas native SQL continues using `full_name`. Specific queries must be updated during refactoring, but you should not rename DB columns purely for cosmetic uniformity if there is no practical gain.

## 6. When Actually Renaming a Column, Hibernate Does Not Know Intent

Old mapping:

```java
@Column(name = "full_name")
private String fullName;
```

New mapping:

```java
@Column(name = "display_name")
private String displayName;
```

A tool looking only at the final schema cannot tell whether this is:

1. Renaming `full_name` to `display_name` while keeping values.
2. Creating a brand-new `display_name` field with different business semantics.
3. Splitting out a display-only field computed from multiple sources.

If no older app version uses the old column, a PostgreSQL migration could be:

```sql
ALTER TABLE customers
RENAME COLUMN full_name TO display_name;
```

However, in a rolling deployment, older application versions still querying `full_name` will fail immediately. Hence you must consider a **compatibility window** and potentially use an add-column/backfill/dual-write approach before dropping the old column.

## 7. Adding a `NOT NULL` Column to a Table with Existing Data

Suppose:

```java
@Column(name = "sync_status", nullable = false)
private String syncStatus;
```

On a table with existing rows, the statement:

```sql
ALTER TABLE customers
ADD COLUMN sync_status VARCHAR(20) NOT NULL;
```

may be rejected by the database because it cannot assign a valid value to already-stored rows. Hibernate does not know whether existing customers should be `SYNCED`, `PENDING`, or `UNKNOWN`.

### Three-Step Implementation Pattern

**Expand — add nullable**

```sql
ALTER TABLE customers
ADD COLUMN sync_status VARCHAR(20);
```

**Backfill — transform data according to decided rules**

```sql
UPDATE customers
SET sync_status = 'PENDING'
WHERE sync_status IS NULL;
```

This is an illustrative rule only. In a real domain, if each customer has a distinct state, compute it from the proper source data.

**Enforce — verify then tighten constraint**

```sql
SELECT COUNT(*)
FROM customers
WHERE sync_status IS NULL;

ALTER TABLE customers
ALTER COLUMN sync_status SET NOT NULL;
```

SQL uses PostgreSQL as an example. On large tables, each step may incur locks and I/O. Verify all new writers populate valid `sync_status` values before tightening `NOT NULL`.

### Why Adding `DEFAULT` May Not Solve It

`DEFAULT 'PENDING'` can give old/new rows a value, depending on how DDL and the database version handle it. Yet that does not prove `PENDING` is the **business-correct** state for all historical data.

## 8. Narrowing `VARCHAR` Risks Data Loss

Original mapping:

```java
@Column(name = "description", length = 1000)
private String description;
```

New mapping:

```java
@Column(name = "description", length = 200)
private String description;
```

Before changing, analyze:

```sql
SELECT id, LENGTH(description) AS actual_length
FROM products
WHERE LENGTH(description) > 200;
```

If strings exceed 200:

- The database may reject the `ALTER`.
- A chosen conversion/truncation may lose trailing text.
- The new app may fail reads/writes if the schema has not changed yet.

Do not blindly run:

```sql
UPDATE products
SET description = SUBSTRING(description FROM 1 FOR 200);
```

just to make the migration pass. If truncation is needed, require business rules, preserve original values, and prepare a recovery plan.

## 9. Changing `String` to `Integer` Requires Data Conversion

Suppose the `score` column holds values:

```text
"10"
"25"
"N/A"
""
NULL
"120 points"
```

The entity changes from:

```java
private String score;
```

to:

```java
private Integer score;
```

Questions that cannot be resolved automatically:

- Is `"N/A"` `NULL` or an error?
- Does `""` mean missing data or `0`?
- Is `"120 points"` `120` or invalid data?
- Are negative scores allowed?
- Which quarantine table will hold rejected rows?

If all values are guaranteed valid on PostgreSQL, you might need:

```sql
ALTER TABLE ratings
ALTER COLUMN score TYPE INTEGER
USING score::INTEGER;
```

However, with real data, it is usually safer to add a new numeric column, convert and verify batches, and only then drop the text column. An in-place type alteration can also rewrite the table and hold locks.

## 10. Numeric Precision and Scale Have Business Meaning

Replacing:

```java
@Column(precision = 18, scale = 2)
private BigDecimal amount;
```

with:

```java
@Column(precision = 10, scale = 0)
private BigDecimal amount;
```

is not just changing numbers in DDL.

You must determine:

- Are any rows exceeding the new numeric range?
- Should fractional parts be rounded or truncated?
- Are the new storage units different?
- How should reporting/reconciliation data be converted?
- Is there an audit requirement to keep the original amount?

**Never let the database's default conversion decide how monetary amounts are rounded.** If converting currency units or scales, run reconciliation before and after by business keys, total amounts, and boundary cases.

## 11. Changing Enum Mapping Can Misread Old Data

Example:

```java
@Enumerated(EnumType.ORDINAL)
private OrderStatus status;
```

Initially:

```java
enum OrderStatus { NEW, PAID, SHIPPED }
```

Stored data:

```text
0 = NEW
1 = PAID
2 = SHIPPED
```

After inserting an enum in the middle:

```java
enum OrderStatus { NEW, CANCELLED, PAID, SHIPPED }
```

the old value `1` may be read as `CANCELLED`. Since the schema may remain a numeric column, the validator may not even detect this **semantic bug**.

### Switching to `STRING`

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

Do not just change the annotation. You need a mapping based on **the enum order in effect when the data was written**, e.g. `0 -> NEW`, `1 -> PAID`, `2 -> SHIPPED`, and then migrate the values.

If the enum order changed multiple times historically, you must reconstruct the mapping per past release. Even when storing `STRING`, renaming an enum constant may still require a migration or compatibility handling.

## 12. Changing Relationships and Foreign Keys Is Not Just Creating a New Table

Suppose the old model:

```text
order_lines.order_id -> orders.id
```

The new model uses a join table:

```text
order_line_links(order_id, line_id)
```

Hibernate can see the new mapped table, but cannot decide automatically:

- Which rows to generate in `order_line_links` from the old foreign key.
- How to handle orphan rows.
- Whether a line can be shared across multiple orders.
- Collection ordering when `@OrderColumn` is used.
- When to drop the old foreign key.

You need a data migration from the old model to the new model, link count reconciliation, and constraint checks. An ORM association mapping does not contain the full relationship migration rules.

## 13. Adding a `UNIQUE` Constraint Must Handle Duplicates First

Mapping:

```java
@Column(name = "external_key", unique = true)
private String externalKey;
```

If the table contains:

```text
id = 1, external_key = "ABC"
id = 2, external_key = "ABC"
id = 3, external_key = "abc"
```

a standard `UNIQUE` constraint will fail on the two `"ABC"` rows. If business rules are case-insensitive, `"ABC"` and `"abc"` may also collide.

Detection query:

```sql
SELECT external_key, COUNT(*)
FROM entities
WHERE external_key IS NOT NULL
GROUP BY external_key
HAVING COUNT(*) > 1;
```

With normalization:

```sql
SELECT LOWER(TRIM(external_key)) AS normalized_key,
       COUNT(*)
FROM entities
WHERE external_key IS NOT NULL
GROUP BY LOWER(TRIM(external_key))
HAVING COUNT(*) > 1;
```

These SQL queries **do not decide** which record may be deleted, where related FKs should point, or whether business history must be merged. Never delete duplicate rows solely to make constraint creation succeed without approval.

## 14. `NOT NULL`, `CHECK`, and Foreign Keys All Require Data Checks

Adding `CHECK`:

```sql
ALTER TABLE orders
ADD CONSTRAINT chk_total_nonnegative
CHECK (total_amount >= 0);
```

If rows have `total_amount < 0`, investigate their source and meaning. They could be refunds, discounts, or bad data.

Adding a foreign key:

```sql
ALTER TABLE orders
ADD CONSTRAINT fk_order_customer
FOREIGN KEY (customer_id) REFERENCES customers(id);
```

If orphan `customer_id`s exist, the migration may fail or require database-specific validation mechanisms.

Cannot be inferred from annotations:

- Should orphan FKs be deleted, updated, or kept?
- Should a valid `"unknown customer"` be created?
- Can referenced data change while the constraint is being created?

When tightening invariants, agree on a data repair policy, logging, and auditability.

## 15. A Created Index Does Not Mean It Is Optimal

JPA mapping:

```java
@Table(
    name = "orders",
    indexes = @Index(
        name = "ix_orders_status_created",
        columnList = "status, created_at"
    )
)
```

Hibernate schema tooling can generate certain indexes from metadata. However, production workloads may need:

- Indexes with `DESC` ordering.
- Partial/filtered indexes.
- Functional/expression indexes.
- `INCLUDE` columns, BRIN, GIN, or vendor-specific mechanisms.
- Online/concurrent index creation.

PostgreSQL example:

```sql
CREATE INDEX CONCURRENTLY ix_orders_status_created
ON orders(status, created_at DESC, id DESC);
```

`CREATE INDEX CONCURRENTLY` cannot run inside a standard PostgreSQL transaction block. The migration tool must be configured for this operation. A failed DDL can also leave an invalid index requiring cleanup.

Do not expect `ddl-auto=update` to select a non-blocking index build strategy, and do not conclude an index is helpful before checking query plans on real data.

## 16. Identifier Generation and Sequence Migration

Entity:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "order_sequence",
    allocationSize = 50
)
private Long id;
```

Changing a generator or sequence can lead to:

- Sequence missing or in the wrong schema.
- Next value lower than existing IDs, risking duplicates.
- Physical increment not matching pooled generator optimization.
- Old/new app versions using different ID allocations.
- Batch insert characteristics changing because `IDENTITY`/`SEQUENCE` have different requirements.

A preflight check could be:

```sql
SELECT MAX(id) FROM orders;
```

but adjusting a sequence requires dialect-accurate commands suitable for transactions/concurrency. Do not change `allocationSize` alone and trust Hibernate `update` to maintain uniqueness across all writers.

## 17. Adding `@Version`: Must Handle Existing Rows and Old Writers

New entity:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

Illustrative PostgreSQL migration:

```sql
ALTER TABLE orders ADD COLUMN version BIGINT;

UPDATE orders SET version = 0
WHERE version IS NULL;

ALTER TABLE orders
ALTER COLUMN version SET NOT NULL;
```

The initial value must match the actual Hibernate mapping. Furthermore, if older versions of the application still update `orders` without incrementing `version`, optimistic locking may become inconsistent with the new version.

**Do not treat creating the version column as guaranteeing complete concurrency control.** Plan rollouts so every significant writer follows the same version protocol, and test concurrent updates.

## 18. Database Objects Outside Entity Metadata

Production databases typically contain additional items:

- Views, materialized views, and indexed views.
- Triggers, stored procedures, and functions.
- Database-level permissions, roles, and grants.
- Row-Level Security policies.
- Partitions and tablespaces.
- Custom types, JSONB/arrays, full-text indexes.
- Constraints with separate validation states.
- Replication, CDC, and audit configurations.

A renamed column can break a view, trigger, or ETL even if the Hibernate entity boots cleanly. A schema migration must consider **all consumers** of the data structure, not just a single `SessionFactory`.

## 19. `create` and `create-drop` Are Unsuitable for Databases Preserving Data

```properties
hibernate.hbm2ddl.auto=create
hibernate.hbm2ddl.auto=create-drop
```

These modes can be helpful on temporary test databases, but are very dangerous if accidentally pointed to a real database:

- Schema objects may be dropped/recreated.
- Existing data may be lost.
- Custom triggers/views/indexes are unlikely to be recreated.
- `create-drop` can drop the schema when `SessionFactory` closes.

### Protecting Environments

- Separate test databases with credentials distinct from production.
- Production role lacks `DROP`/`ALTER` privileges where unnecessary.
- Never allow a development `create-drop` profile to be activated in a release build.
- Verify target JDBC URL/schema/role before deploying.
- If validation fails, **never switch to `create`** to force the app to start.

In production, the right response to a schema mismatch is investigating which migration is missing or which schema drifted—not destroying the schema.

## 20. `validate`: Useful Choice, Not a Comprehensive Test

```properties
hibernate.hbm2ddl.auto=validate
```

This mode asks Hibernate to verify the schema parts supported by the validator without modifying data.

Common flow:

```text
Flyway/Liquibase migration
           |
           v
Versioned database schema
           |
           v
Hibernate validate
           |
           v
Application serves requests
```

If an important column/table does not match, the application can fail fast. That is a major benefit.

**However, `validate` does not prove:**

- Data backfills succeeded properly.
- No duplicates remain under normalization rules.
- Triggers/indexes/RLS/grants are all right.
- DDL is safe with respect to locks and query performance.
- App V1 still functions against the new schema.
- Historical data lost no precision.

`validate` is a mismatch-detection layer, not a substitute for integration tests and data reconciliation.

### `none` vs. `validate`

`none` tells Hibernate not to run this schema action. If the schema is wrong, errors may only surface at query time. Hence many systems choose `validate` for early detection after migrations.

## 21. Flyway and Liquibase Manage Versioned Changes

Instead of relying on schema diffs on every app startup, a migration tool manages a sequence of changes:

```text
V1: create customers table
V2: add display_name
V3: backfill display_name
V4: create final constraints
V5: drop full_name when safe
```

Flyway example:

```text
db/migration/
  V1__create_customers.sql
  V2__add_display_name.sql
  V3__backfill_display_name.sql
  V4__enforce_display_name.sql
```

Flyway manages migration history, versions, and checksums via its mechanisms. Liquibase manages changesets and changelogs in appropriate formats.

Key points:

- Every change is reviewed like code.
- Ordered execution, preconditions, and history are maintained.
- Environments can rebuild the schema from scratch.
- The tool identifies which migrations have been applied.
- Upgrading older databases across multiple versions can be tested.

Do not casually edit migrations already applied in production to "rewrite history"; instead, create a new forward-fix migration or follow the tool's workflow.

### Note on Rollback

A Liquibase/Flyway SQL rollback or manual script cannot automatically restore data that was truncated, merged, deleted, or irreversibly transformed. Distinguish **undoing DDL** from **restoring business data**.

## 22. Spring Boot: Schema Tooling Should Have One Owner

When using Flyway:

```properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
```

When using Liquibase:

```properties
spring.liquibase.enabled=true
spring.jpa.hibernate.ddl-auto=validate
```

These are examples; projects need matching dependencies, datasource, migration paths, and startup ordering.

Do not let both:

```properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=update
```

become a production default without a specific governance reason. Hibernate could alter the schema **outside Flyway history**, causing environments to drift and future migrations to run against the wrong state.

Principle: **one versioned schema management source**; Hibernate mappings own data access and can validate after the migration step.

## 23. Expand–Migrate–Contract: A Data-Preserving Change Pattern

In multi-instance systems with rolling deployments, you should not drop/rename everything in a single release.

```mermaid
flowchart TD
    A["Old schema and data"] --> B["EXPAND: create new columns/tables"]
    B --> C["Old/new compatible code"]
    C --> D["MIGRATE: verified backfill"]
    D --> E["Switch readers/writers to new"]
    E --> F{"Any clients still using old structure?"}
    F -->|"Yes"| G["Maintain compatibility, sync, and monitor"]
    G --> F
    F -->|"No"| H["CONTRACT: constraints, drop old columns/tables"]
```

### Expand

Add compatible columns/tables/constraints. Do not delete old data.

### Migrate

The new application may dual-write, read-fallback, or use synchronization triggers during transition. Run backfill and reconcile data.

### Contract

Only drop old columns, tighten `NOT NULL`, or remove old APIs/mappings once no readers/writers need the old structure and a rollback/forward-fix plan is in place.

Not every system needs multiple releases. With a single app instance, a maintenance window might suffice. But with multiple services/rolling deploys, compatibility is as important as valid DDL.

## 24. Complete Example: Safely Changing `full_name` to `display_name`

Current schema:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL
);
```

### Step 1: Add the New Column Without Applying `NOT NULL` Yet

```sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(255);
```

### Step 2: Deploy Compatible Code

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name")
    private String fullName;

    @Column(name = "display_name")
    private String displayName;

    public String getNameForDisplay() {
        return displayName != null ? displayName : fullName;
    }

    public void changeName(String name) {
        this.fullName = name;
        this.displayName = name;
    }
}
```

The new application can write both columns. However, **older V1 instances may update only `full_name`**.

If V1 still exists after backfill, the two columns can diverge. You must:

- Wait for V1 writers to stop before final reconciliation, or
- Design tested temporary trigger/CDC/sync mechanisms, or
- Have conflict resolution and backfill retries to catch missed updates.

Do not treat V2's dual-write as sufficient while V1 is still allowed to write data.

### Step 3: Migrate Data in Batches

A simple SQL statement:

```sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS NULL;
```

For large tables, run by range:

```sql
UPDATE customers
SET display_name = full_name
WHERE id >= :fromId
  AND id < :toId
  AND display_name IS NULL;
```

The `:fromId` and `:toId` placeholders represent bound parameters of a migration runner, not raw SQL to paste verbatim into `psql`.

### Step 4: Reconcile

```sql
SELECT COUNT(*) AS null_new_names
FROM customers
WHERE display_name IS NULL;

SELECT COUNT(*) AS mismatched_names
FROM customers
WHERE display_name IS DISTINCT FROM full_name;
```

`IS DISTINCT FROM` is PostgreSQL's NULL-safe comparison. If there are other business transformations like trimming/normalization, verify against **the defined transformation rules** rather than necessarily comparing raw text.

### Step 5: Switch Reads/Writes Completely

Once backfill, monitoring, and writers are stable:

- Read paths switch to the new column.
- Writes always populate the new value.
- Downstream ETL/reporting is updated.
- An observation period confirms no usage of the old column.

### Step 6: Enforce `NOT NULL` and Drop the Old Column

```sql
ALTER TABLE customers
ALTER COLUMN display_name SET NOT NULL;

-- Only perform in a contract release once dependencies are gone.
ALTER TABLE customers
DROP COLUMN full_name;
```

Do not merge both operations into a single deploy if code rollback still requires `full_name`. Dropping the old column is usually the step with the highest recovery risk.

## 25. Batched Backfill and Idempotency

A single command:

```sql
UPDATE customers
SET display_name = full_name;
```

across hundreds of millions of rows can consume heavy WAL/redo, locks, replication traffic, and rollback cost.

A solid migration job should:

1. Read by ID/business-key range or appropriate partitions.
2. Transform data according to defined rules.
3. Commit each chunk of a tested size.
4. Record checkpoints only after commit.
5. Be able to re-run a chunk if interrupted.
6. Count migrated, failed, and skipped rows.
7. Monitor DB load/replication lag.

### Idempotency Alone Does Not Solve Concurrent Writes

The condition:

```sql
WHERE display_name IS NULL
```

prevents overwriting new data if the column already holds a value. Yet if app V1 updates `full_name` **after** a row was backfilled, the stale `display_name` is non-null, so a rerun would skip the mismatched row.

To stay safe, coordinate writers, use temporary triggers, or run reconciliation after V1 stops. This cannot be inferred from Hibernate mappings.

## 26. Changing Schema During a Rolling Deployment

A multi-instance system:

```text
App V1 -----+
App V1 -----+----> Database S1
App V2 -----+
```

If V2 enables `ddl-auto=update` at startup:

- V2 may alter the schema while V1 is still running.
- V1 may not understand the new schema.
- Two V2 instances may attempt to emit DDL concurrently.
- Rolling back V2 code does not roll back the schema.
- DDL may run during peak traffic.

Therefore, production should separate migrations into a coordinated deployment step with one DDL-authorized actor/job, rather than letting every application instance alter the schema at startup.

### Privilege Separation

A model:

```text
Migration role:
  CREATE / ALTER / DROP within approved scope

Application runtime role:
  SELECT / INSERT / UPDATE / DELETE as needed
  No ALTER/DROP privileges if unnecessary
```

Limiting DDL privileges mitigates the fallout from misconfiguration or unintended startup code.

## 27. Code Rollback, Schema Rollback, and Data Rollback Differ

Suppose:

```text
V1 uses full_name
V2 uses display_name
```

Once `full_name` is dropped:

- Reverting to V1 binary can fail even though `display_name` still holds data.
- Reversing `DROP COLUMN` with `ADD COLUMN` does not automatically restore old values.
- Restoring the DB to an earlier point in time can lose newer transactions committed since then.

Thus you must distinguish:

1. **Code rollback:** running the older application version.
2. **Schema rollback:** returning DDL to the older structure.
3. **Data rollback:** restoring old values/semantics.

These cannot automatically be collapsed into a single "Undo" button.

### Forward Fix

In a system that has already accepted writes on the new schema, a corrective forward migration is often safer than attempting to roll back data. Practical strategy:

- Keep the expanded schema compatible so code rollback works during a transition phase.
- When bugs occur, prefer code rollback if the schema remains compatible.
- Write forward-fix migrations to repair data/schema.
- Reserve backup/PITR for disasters with an evaluated RPO, not as casual undo.

## 28. Backups Must Accompany Restore Tests

Before a risky migration:

- Have a timely backup/snapshot.
- Know RTO (recovery time objective) and RPO (recovery point objective).
- Have tested restores in a controlled environment.
- Know how post-snapshot writes will be handled.
- Have a recovery plan for app schemas and corresponding consumers.

Merely having a dump file that has never been test-restored is insufficient proof that data rollback can be performed properly.

### Point-in-Time Recovery Is Not a Single-Column Undo

PITR returns the database to a snapshot/point in time; it can discard recent transactions unless replay/reconciliation solutions exist. Do not treat PITR as an easy undo for a column rename migration in a system with continuous transactions.

## 29. DDL Transactions Differ by Database

PostgreSQL supports transactions for many DDL statements, though some commands like `CREATE INDEX CONCURRENTLY` cannot run inside a standard transaction block.

Some DDL statements in MySQL implicitly commit or have specific atomic DDL rules; Oracle, SQL Server, and other engines have different online DDL, isolation/locking, and rollback rules.

Never assume that:

```sql
BEGIN;
ALTER TABLE ...;
UPDATE ...;
ROLLBACK;
```

will undo everything identically on every database/version.

Before deploying, confirm:

1. Is the DDL transactional?
2. Does the statement trigger a table rewrite?
3. What locks are acquired and for how long?
4. Is there an online/concurrent alternative?
5. Does the migration tool wrap runs in a transaction by default?
6. If step three fails, do the first two steps remain committed?

## 30. Locks and Performance on Large Tables

```sql
ALTER TABLE orders
ALTER COLUMN amount TYPE NUMERIC(24, 4);
```

This statement can be fast on a small table yet have heavy impact on a 100-million-row table depending on database/version:

- Holds locks impacting reads/writes.
- Table rewrite or large scan.
- Increased WAL/redo and replication lag.
- Long transactions exhausting connection pools.
- Timeouts/expensive rollbacks.

### Deployment Plan

- Run on a test database of the same engine/version with representative data.
- Check DDL documentation regarding locking/table rewrites.
- Use a maintenance window if needed.
- Set appropriate lock/statement timeouts.
- Backfill in chunks.
- Use online index/constraint validation when supported by the database.
- Monitor latency, replication lag, and errors.
- Prepare stop conditions and failure handling.

Hibernate entity annotations do not design this operational plan for you.

## 31. Schema Changes Affect Multiple Consumers

A column can be used by:

- Other microservices.
- REST APIs and native SQL reporting.
- ETL/data warehouses.
- BI dashboards.
- CDC streams/replication.
- Batch jobs.
- Database views/triggers.
- Audit, security, and monitoring queries.

If you only update one service's entity, those consumers can still fail when a column is dropped/renamed.

Before a contract migration:

1. Discover dependencies.
2. Assign owners.
3. Communicate compatibility timelines.
4. Upgrade consumers first or create compatibility views.
5. Monitor whether old reads/writes still happen.
6. Drop only after evidence of zero remaining dependencies.

A database schema is a **shared contract**, not merely an implementation detail of a Java entity.

## 32. Multi-Tenant and Tenant-Level Migration Management

Multi-tenant architectures may use:

- Shared tables with `tenant_id`.
- Schema per tenant.
- Database per tenant.

With schema-per-tenant, migrations must track:

- Which tenants have upgraded successfully.
- Which tenants have drifted or are offline.
- If migration fails on tenant 200, should everything stop?
- Which app versions support old and new schemas concurrently.
- How many DDL jobs run in parallel.

Auto-update at app startup cannot replace a migration scheduler/registry across hundreds of schemas.

With shared tables, backfills and reconciliations must preserve tenant scope; an `UPDATE` missing `tenant_id` can cause a severe data isolation breach.

## 33. Schema Drift: Same Code, Different Environments

Suppose:

```text
Developer A:
  used update when renaming a field
  still has full_name and display_name

Developer B:
  manually renamed the column with SQL
  only has display_name

QA:
  empty database created with create

Production:
  migrations executed sequentially by history
```

With the exact same entity code, actual schemas can differ. When deploying a new migration, script assumptions hold only in some environments.

### Reducing Drift

- All environments run the same versioned migration chain.
- Tests build databases from migrations instead of ad-hoc auto-updates.
- Startup uses `validate`.
- Never hand-edit production while bypassing migration history.
- If a DBA hotfix is required, reconcile the change into controlled history.
- Rebuilding the schema from scratch is an important check.

**Being able to build an empty database does not prove an old database can upgrade.** Test both paths.

## 34. Why You Should Not Use `create` to Fix a `validate` Error

Startup example:

```text
Schema-validation: missing column [display_name]
```

Wrong reaction:

```properties
spring.jpa.hibernate.ddl-auto=create
```

This can destroy data.

Risky reaction:

```properties
spring.jpa.hibernate.ddl-auto=update
```

This may add a new column without transforming data and without recording migration history.

Appropriate reaction:

1. Confirm the connection points to the right JDBC URL/schema and database role.
2. Check which migration versions have run.
3. Compare expected schema with mappings.
4. Identify which migration is missing or failed.
5. Write/fix the migration following review and backup procedures.
6. Run against a copy/test DB with data.
7. Deploy the migration, then re-run `validate`.

Fail-fast validation is an error signal to investigate—not a reason to turn on auto-destructive DDL.

## 35. Hibernate Schema Generation Remains Useful

Do not dismiss the value of schema tooling just because auto-update has limits.

Sensible uses:

- Creating temporary schemas for unit/integration tests with disposable data.
- Bootstrapping prototypes.
- Observing what column types/DDL entity mappings are expected to generate.
- Generating reference DDL when authoring migrations.
- Validating the schema after migrations run.

Jakarta Persistence supports schema script generation, e.g., properties like:

```properties
jakarta.persistence.schema-generation.scripts.action=create
jakarta.persistence.schema-generation.scripts.create-target=target/generated-schema.sql
```

Depending on provider/version, you also configure source and schema generation options. A script generated from **current mappings** is a schema-creation reference, not automatically a data-transformation script from an older schema.

If reusing generated DDL for production, review it, add conversion/backfill/compatibility steps, and test the actual migration.

## 36. Data Migrations Need Value Reconciliation, Not Just Column Checks

After migration:

```sql
SELECT COUNT(*) FROM customers;

SELECT COUNT(*)
FROM customers
WHERE display_name IS NULL;

SELECT COUNT(*)
FROM customers
WHERE display_name IS DISTINCT FROM full_name;
```

These are illustrative checks. If the migration normalizes via trim/lowercase, reconcile against the conversion formula rather than comparing raw values.

For financial data, you can check:

- Total row count and transformed row count.
- Total amounts before/after per business rules.
- Outliers/rounding differences.
- Unconvertible IDs.
- FK integrity and duplicates.
- Samples by tenant and business key.
- Checksums or aggregate reconciliations where appropriate.

A migration reporting `SUCCESS` while corrupting 1% of names/emails/amounts is still a **broken migration**.

## 37. Integration Testing Migrations on Old Schemas with Representative Data

Two distinct test flows:

**Flow A — Creating a new schema:**

```text
Empty database -> run V1..Vn -> Hibernate validate -> run queries
```

**Flow B — Upgrading an existing database:**

```text
Old schema + old historical data
        -> run V(k+1)..Vn
        -> reconcile values
        -> Hibernate validate
        -> test old/new app compatibility
```

Flow A does not replace Flow B.

Test cases:

- `NULL`/duplicate/orphan rows.
- Strings exceeding limits.
- Legacy enum values.
- Extreme precision/scale values.
- Diacritics/Unicode.
- Rows updated during backfill.
- Rollback/retry per chunk.
- Locks/timeouts on large datasets.

With PostgreSQL/MySQL, Testcontainers or a real test DB of the same vendor/version usually reflects `ALTER`/constraints far better than H2. Do not use H2 results to declare all production DDL safe.

## 38. Recommended Migration Workflow for a Development Team

```text
Domain change request
        |
        v
Classify: rename / add / split / merge / type / constraint
        |
        v
Data profiling + dependency inventory
        |
        v
Versioned migration scripts + backfill code
        |
        v
Review migration + backup/rollback plan
        |
        v
Test on old schema with representative data
        |
        v
Apply EXPAND migration
        |
        v
Deploy compatible app + backfill + reconciliation
        |
        v
Deploy final app/read paths
        |
        v
Apply CONTRACT when no old clients remain
        |
        v
Hibernate validate + monitor
```

Not every change requires multiple releases. At minimum, however, identify whether the change has **data semantics** and **compatibility-breaking potential** before running DDL.

## 39. Practice Exercise 1: Rename While Preserving Data

Create:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL
);

INSERT INTO customers(id, full_name) VALUES
    (1, 'Nguyễn An'),
    (2, 'Lê Bình'),
    (3, 'Trần Cường');
```

Requirements:

1. Rename the Java property while keeping `@Column(name = "full_name")`; observe whether DDL is needed.
2. Change `@Column` to `display_name`; try `update` on a test DB **with no real data**.
3. Observe which columns are created and where old data remains.
4. Write add/backfill/validate/contract migrations.
5. Simulate app V1 still writing `full_name` while V2 dual-writes.
6. Design reconciliation for writes occurring after backfill.
7. Drop the old column only when no consumers remain.

Explain why "changing a Java field", "renaming an SQL column", and "data conversion" are three separate decisions.

## 40. Practice Exercise 2: Adding `NOT NULL` to an Existing Table

Create 100,000 customers without `sync_status`:

1. Try adding a `NOT NULL` column on a test DB.
2. Add a nullable column.
3. Choose a business rule for existing rows.
4. Backfill by ID ranges/transactions.
5. Test interrupting the job midway and re-running it.
6. Check for remaining `NULL` rows.
7. Enable `NOT NULL` once new writers are compatible.
8. Run Hibernate `validate`.
9. Observe locks, WAL/redo, and replication lag on the test DB.

Goal: distinguish **successful DDL** from **correctly transformed data**.

## 41. Practice Exercise 3: `UNIQUE` on Duplicate Data

Seed:

```text
id=1 email='A@example.com'
id=2 email='a@example.com'
id=3 email=NULL
id=4 email='  a@example.com  '
```

Business requirement: normalized email must be case-insensitive and non-empty.

Steps:

1. Count `NULL`/blank/duplicates under the normalization rule.
2. Determine an audited duplicate resolution strategy.
3. Transform data per the plan.
4. Add a DB-appropriate constraint/index.
5. Test that duplicate inserts are rejected.
6. Check foreign keys and history for merged accounts if applicable.

Do not delete records just because emails "look alike"; identify data ownership and invariants.

## 42. Practice Exercise 4: Converting Enums and Numerics

1. Seed an `ORDINAL` enum using historical 0/1/2 mapping.
2. Insert an enum constant in the middle and observe read states.
3. Write an ordinal → `STRING` migration based on the old mapping.
4. Check invalid data as well.
5. Try changing `NUMERIC(18,2)` to `NUMERIC(10,0)`.
6. Compare total amounts and rounded/out-of-range values.
7. Apply conversion only once business rules are approved.

## 43. Practice Exercise 5: Old Schema and Rolling Deployment

Write V1 reading/writing `full_name` and V2 reading `display_name` with fallback while writing both.

1. Apply expand migration.
2. Run V1 and V2 concurrently.
3. Run backfill.
4. Have V1 update a row after backfill.
5. Detect column divergence.
6. Choose a sync/resolution strategy.
7. Wait for V1 to stop completely.
8. Reconcile and switch reads.
9. Apply constraint/drop when safe.
10. Test rolling back V2 → V1 at each stage.

Identify the exact release at which rolling back old code ceases to be safe.

## 44. Practice Exercise 6: Fresh Database vs. Existing Database

Create two integration test suites:

- **A**: fresh database, running all migrations.
- **B**: old schema with historical data, running only upgrade migrations.

For both A and B:

1. Hibernate `validate`.
2. Run key HQL/Criteria queries.
3. Check constraints/indexes.
4. Reconcile values after migration.
5. Test null/duplicate/orphan data.
6. Test migration failure and retry policies.
7. Confirm consistent schema history.

Both test suites must converge on the same expected schema, while **B must also prove historical data was not corrupted**.

## 45. Self-Check Questions

1. Why can `ddl-auto=update` not automatically distinguish column rename from adding a new column?
2. Does renaming a Java field necessarily require `ALTER TABLE`?
3. What must be done before adding `NOT NULL` to a table with existing rows?
4. Why might adding `DEFAULT` be business-incorrect?
5. What happens when narrowing `VARCHAR` with longer existing data?
6. Does converting an `ORDINAL` enum to `STRING` require a data migration?
7. Why must `UNIQUE` on email handle normalization/duplicates first?
8. How can a new FK encounter orphan data?
9. What must sequence migrations check to avoid duplicate IDs?
10. Is having `@Version` enough if app V1 still updates without incrementing version?
11. Does `validate` prove data backfill is accurate?
12. Why should one migration tool own the production schema?
13. What problem does expand–migrate–contract solve?
14. Does dual-write from app V2 guarantee sync while app V1 still writes the old column?
15. Do code rollback, DDL rollback, and data rollback mean the same thing?
16. Why do backups require restore tests?
17. Is DDL transaction behavior identical across PostgreSQL/MySQL/Oracle?
18. Why should backfills run in chunks on large tables?
19. Is testing an empty database enough to prove a migration is safe?
20. When Hibernate `validate` fails, why shouldn't you enable `create` to fix it?

**Hints:** (1) metadata lacks intent; (2) no if column mapping is preserved; (3) backfill and writer compatibility; (4) default may violate semantics; (5) error/truncation; (6) yes; (7) handle invariants and old rows; (8) references missing targets; (9) `MAX(ID)`/allocation/sequence state; (10) no; (11) no; (12) version/history/review; (13) compatible rolling deploy; (14) no; (15) no; (16) proves recoverability; (17) no; (18) reduces locks/redo/retry cost; (19) no; (20) can cause data loss.

## 46. Principles to Remember

1. **Hibernate auto-update is a metadata/schema sync utility, not a data migration engine.**
2. **Schema changes can alter or destroy the meaning of old data.** Successful DDL alone is not proof of safety.
3. **Renames, splits, merges, type conversions, enums, amount precision, and constraints require explicit migrations.**
4. **Never run `create`/`create-drop` on a database with data to preserve.**
5. **In production, use versioned migrations and let Hibernate validate rather than auto-updating schema at startup.**
6. **Expand–migrate–contract preserves compatibility across multiple app versions.** Never drop old structures before old readers/writers are gone.
7. **Backfills require business policies, batching, idempotency, and reconciliation.** Do not arbitrarily round money or delete duplicates.
8. **Code rollback does not automatically roll back schema or data.** Have forward fixes, backups/PITR, and restore tests.
9. **DDL locks and transactional behavior depend on database/version.** Measure on realistic workloads.
10. **A schema has many consumers and tenants.** Migrations must look beyond one service's entity classes.
11. **Test against old schemas with representative data**, not only by creating an empty database and running Hibernate `validate`.
12. **Keep schema history, ownership, and DDL privileges explicit** so migrations remain reproducible, reviewable, and auditable.

When a database holds business data that must be preserved, replace the question **"Can Hibernate automatically add this column?"** with **"How is existing data transformed, can old apps still run, and how do we verify/recover?"**. Those answers belong to a versioned migration process and cannot be handed over entirely to `hibernate.hbm2ddl.auto=update`.

### Official References

- [Hibernate ORM User Guide — Schema generation](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#schema-generation)
- [Hibernate ORM Javadocs — Schema tooling Action](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/tool/schema/Action.html)
- [Jakarta Persistence Specification — Schema generation](https://jakarta.ee/specifications/persistence/)
- [Spring Boot Reference — Database initialization](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html)
- [Flyway Documentation](https://documentation.red-gate.com/fd/)
- [Liquibase Documentation](https://docs.liquibase.com/)
- [PostgreSQL Documentation — ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html)
- [PostgreSQL Documentation — CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html)
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
