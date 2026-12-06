# Planned Synchronization of Entity Changes and Schema Changes

In systems using **JPA/Hibernate with a relational database**, entity source code and the database schema are two halves of the same persistence contract. The entity describes **how the application reads, writes, and associates data**; the schema determines **which tables, columns, data types, constraints, and indexes actually exist**. As the product evolves, these two halves must change according to a unified deployment plan.

For example, renaming the `fullName` property to `displayName` in Java does not automatically rename the `full_name` column to `display_name` on PostgreSQL. If the application is deployed before the new column exists, queries may fail. Conversely, if the old column is dropped while older application versions are still using it, those older versions will fail during a rolling deployment.

The goal of **planned synchronization** is to execute changes in sequence: design the data contract, create trackable migrations, deploy a compatible application version, migrate data, verify the new state, and only then remove legacy structures. The steps must account for existing data, open connections, concurrently running application versions, table lock durations, and recovery capabilities.

## 1. Three Components Requiring Synchronization

| Component | Role | Example |
| --- | --- | --- |
| **JPA entity and mapping** | Defines how Java maps to tables/columns/relationships | `@Entity`, `@Table`, `@Column`, `@JoinColumn`, `@Version` |
| **Database schema** | Enforces data types, `NOT NULL`, `FOREIGN KEY`, `UNIQUE`, indexes, defaults | `customers.display_name varchar(160)` |
| **Migrations and deployment progression** | Evolves the database in a versioned way, coordinated with application changes | File `V...__add_display_name.sql`, multi-phase deployment |

In the application, for example, the following mapping means JPA will look for the `display_name` column in the `customers` table:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "display_name", length = 160, nullable = false)
    private String displayName;

    protected Customer() {}

    public String getDisplayName() {
        return displayName;
    }
}
```

If the database only has the `full_name` column, this mapping **does not safely create the new column in production**. The application will typically fail on startup during schema validation or when a query is executed. A migration is required to alter the database before putting an application version that depends on the new column into service.

Nor will every annotation change be accurately inferred by a migration tool:

- Renaming a Java field while keeping `@Column(name = "...")` unchanged may **require no schema change**.
- Changing `@Column(name = "full_name")` to `@Column(name = "display_name")` **requires** a new column or a rename strategy.
- Changing `nullable = true` to `nullable = false` requires verifying that legacy data contains no `NULL` values and creating the corresponding constraint in the DB.
- Changing `@ManyToOne`, `@JoinColumn`, or `@JoinTable` may require creating foreign key columns, indexes, and migrating relational data.
- Adding `@Index` or `@UniqueConstraint` in the mapping does not guarantee the production schema already has the corresponding index/constraint, especially when automatic schema generation is disabled.
- Changing an enum, converter, date-time type, or JSON format can change **how data is encoded**, even if the SQL column shape does not change.

**Principle:** treat entity definitions and migrations as two related changes within the same feature, but with **different application timings** when compatibility must be preserved.

## 2. Classifying Changes Before Planning

Not every schema change carries the same level of risk.

| Change Type | Example | Common Strategy |
| --- | --- | --- |
| **Compatible addition** | Adding a nullable column, adding a new table | Run migration first, then the new application uses it |
| **Constrained addition** | Adding a required column on a table with existing data | Add nullable → backfill → verify → set `NOT NULL` |
| **Rename** | `full_name` → `display_name` | Add new column → dual-write → backfill → switch reads → drop old column |
| **Type change** | `integer` → `bigint`, `varchar(80)` → `varchar(160)` | Evaluate direct widening support and DB-specific rewrite/lock cost |
| **Data narrowing** | `varchar(160)` → `varchar(80)`, reducing precision | Check out-of-bounds data, fix data before tightening |
| **Relationship** | Adding `customer_id` to `orders` | Create nullable key → backfill → validate foreign key → enforce required if needed |
| **Index/constraint** | `UNIQUE(email)`, search index | Check for duplicates, design index build to avoid prolonged locks |
| **Structure removal** | Dropping legacy columns/tables | Execute only when no source code or process uses them |
| **Data meaning change** | Changing status codes, currency units | Data migration and application must have explicit conversion rules |

For simple additive changes, a single deployment may suffice if the migration → application order is controlled. For renames, removals, or narrowing, multiple application releases and a **compatibility window** are needed.

### 2.1. The Expand → Migrate → Contract Process

```mermaid
flowchart TD
    A["Identify entity, current schema, and legacy data"] --> B["EXPAND: add compatible structures"]
    B --> C["Deploy code supporting both old and new"]
    C --> D["MIGRATE: backfill, reconcile, switch reads/writes"]
    D --> E{"Have old versions stopped using legacy data?"}
    E -- "No" --> C
    E -- "Yes" --> F["CONTRACT: apply final constraints, drop legacy columns/mappings"]
    F --> G["Monitor and verify stable state"]
```

**Expand** is the step of adding new capabilities without breaking running code. **Migrate** is the step of moving data and read/write operations to the new contract. **Contract** is the step of removing legacy compatibility elements after proving no consumers remain for them.

A migration may complete successfully while the overall system has not finished switching the data contract: old application instances, batch jobs, reports, consumers, or manual SQL queries may still be using the old column.

## 3. Walkthrough Example: Changing `customers.full_name` to `customers.display_name`

Suppose the system has the table:

```sql
CREATE TABLE customers (
    id         bigint PRIMARY KEY,
    full_name  varchar(100) NOT NULL
);
```

The current application (version **A**) uses the entity:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name", length = 100, nullable = false)
    private String fullName;

    protected Customer() {}

    public String getFullName() {
        return fullName;
    }
}
```

The new requirement is to store the display name in the `display_name varchar(160)` column; in the long term, the `full_name` column will no longer exist. If deployed via `ALTER TABLE ... RENAME COLUMN ...` in a single shot, running version A instances will fail to read/write. Therefore, make the change across multiple phases.

The SQL statements below use **PostgreSQL**. Syntax, table locking, DDL duration, and transactional capabilities differ across PostgreSQL, MySQL, SQL Server, and Oracle; when switching DBMS, adjust the migration and operational plan accordingly.

### Phase 1 — Expand: Add the New Column, Keep the Old Column

Create a versioned migration, for example `V20261115_001__add_customer_display_name.sql`:

```sql
ALTER TABLE customers
    ADD COLUMN display_name varchar(160);
```

Do not add `NOT NULL` yet because existing rows do not have a `display_name` value. Version A continues running normally because `full_name` still exists and is unchanged.

**Order:** run the column-addition migration before deploying code that references the new column.

### Phase 2 — Application B Supports Both Columns

Version **B** still **reads from `full_name`**, but every rename must **write simultaneously to `full_name` and `display_name` within the same transaction**. The entity temporarily holds both mappings:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name", length = 100, nullable = false)
    private String fullName;

    @Column(name = "display_name", length = 160)
    private String displayName;

    protected Customer() {}

    public String getName() {
        // B still reads data from the legacy column.
        return fullName;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name cannot be blank");
        }

        String normalized = newName.strip();
        // While still writing full_name, keep the 100-character limit.
        if (normalized.length() > 100) {
            throw new IllegalArgumentException("Name exceeds 100 characters");
        }

        this.fullName = normalized;
        this.displayName = normalized;
    }
}
```

The service performs the update on the managed entity inside a transaction:

```java
@Service
public class CustomerService {
    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional
    public void rename(Long id, String newName) {
        Customer customer = customers.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));

        customer.rename(newName);
        // Dirty checking writes both columns when JPA flushes/commits.
    }
}
```

This pattern maintains consistency between the two columns when B writes data. During a rolling deployment, some surviving A instances only write `full_name`; therefore, **do not switch all read paths to `display_name` yet**. Ensure all data write paths (APIs, batches, scheduled tasks) move to B or have an equivalent synchronization mechanism.

Keeping the 100-character limit in B is also important: even though the new column holds 160 characters, the old column is still capped at 100. Relax the business limit only when dependency on the old column is completely removed.

### Phase 3 — Backfill and Reconcile Data

Once **no version A instances are writing data anymore**, copy legacy data into the new column. For small tables, a migration or backfill job can use:

```sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS DISTINCT FROM full_name;
```

`IS DISTINCT FROM` is a PostgreSQL operator that handles comparisons including `NULL`. Using a difference condition makes the job safe to re-run.

Reconcile before switching reads:

```sql
SELECT COUNT(*) AS mismatch_count
FROM customers
WHERE display_name IS DISTINCT FROM full_name;

SELECT COUNT(*) AS missing_count
FROM customers
WHERE display_name IS NULL;
```

Both counts must equal 0 if required by business rules. A backfill executed **while A is still writing data** may miss subsequent updates from A; in that case, re-run reconciliation after A stops running.

For tables with millions of rows, avoid running a single large `UPDATE` in an application startup migration by default: the operation can hold locks for a long time, generate heavy WAL/redo, cause replication lag, and slow down transactions. You can backfill by primary key ranges or short batches, record progress, allow retries, throttle throughput, and measure remaining rows. Commit after each batch to release resources; final reconciliation only completes once compatible write paths are running stably.

If the system has multiple independent write sources or slow processing queues, account for all of those sources before concluding that the two columns are consistent.

### Phase 4 — Tighten New Constraints and Switch to Reading the New Column

Once backfilled and no rows have an empty `display_name`, the constraint can be enforced:

```sql
ALTER TABLE customers
    ALTER COLUMN display_name SET NOT NULL;
```

This change may require a table lock/scan depending on table size and PostgreSQL version; for very large tables, evaluate lock-reduction techniques and schedule appropriately before executing.

Deploy application **C**, where `getName()` reads `displayName`, while write operations still **dual-write both columns** for compatibility during the transition period. In annotations, you can now reflect the new condition with `@Column(name = "display_name", nullable = false, length = 160)`. Keep length validation matching the old column's limit until all dependencies on it are completely removed.

Deploy C only after **all instances still reading `full_name` have stopped**, or prove that remaining old paths are fully synchronized during the overlap window. With an easy-to-follow sequential strategy, wait for all B instances to drain before introducing a version that only reads and writes the new column.

### Phase 5 — Allow Dropping Writes to the Old Column

Before deploying a version that writes only to the new column, drop `NOT NULL` on `full_name`. Otherwise, `INSERT`s from the new version will fail because they no longer supply a value for the old column:

```sql
ALTER TABLE customers
    ALTER COLUMN full_name DROP NOT NULL;
```

Deploy application **D**, which only maps and writes `display_name`; all request-serving instances must **read from `display_name`**. Application C, if still running during the rolling update, reads `display_name` and can still write both columns. This overlap is only permitted if no B instances remain reading from `full_name`, because once D is active, the old column may no longer be synchronized.

Once certain that **no application versions, background jobs, reports, or direct SQL queries use `full_name`**, execute the final Contract migration:

```sql
ALTER TABLE customers
    DROP COLUMN full_name;
```

At this point, the entity only contains `displayName`. Wait until this stage to raise the accepted name limit from 100 to 160 characters if the business requires it.

### Cross-Phase Compatibility Table

| DB State | Running App Versions Allowed | Reads | Writes | Condition to Advance Phase |
| --- | --- | --- | --- | --- |
| Schema 1: `full_name` only | A | Old column | Old column | Column-addition migration completes before deploying B |
| Schema 2: nullable `display_name` added | A, B | Old column | A: old; B: both | Wait for all A instances to exit before final reconciliation |
| Schema 2: data backfilled | B | Old column | Both | Values in both columns are identical |
| Schema 3: `display_name NOT NULL` | B, C during transition | B: old; C: new | Both | Drain B before application stops writing old column |
| Schema 4: `full_name` nullable | C, D | New column | C: both; D: new | All read paths use the new column |
| Schema 5: `full_name` dropped | D | New column | New column | No C instances or legacy processes use old column |

This example intentionally splits into many phases to illustrate the **compatibility contract**. A single-node system with a clear maintenance window can use a plan with fewer steps; a multi-version/zero-downtime system typically requires longer overlap windows.

## 4. Organizing Versioned Migrations

**Flyway** or **Liquibase** can be used to manage change history. The chosen tool should run in CI/CD or a migration job with explicit DB privileges. Production applications typically only need DML privileges; schema-altering privileges should be restricted to the deployment pipeline.

### 4.1. Example with Flyway and Spring Boot

Typical directory structure:

```text
src/main/resources/
└── db/
    └── migration/
        ├── V20261115_001__add_customer_display_name.sql
        ├── V20261115_002__require_customer_display_name.sql
        ├── V20261115_003__allow_null_legacy_full_name.sql
        └── V20261115_004__drop_customer_full_name.sql
```

The files represent the **migration order**, but that does not mean running all four in a single deployment. For example, step 002 is only permitted after backfill/reconciliation completes; step 004 must wait until old application versions have left the system. The release process must **select the exact allowed set of migrations** per phase. Do not ship breaking Contract files prematurely into an artifact where a `migrate` command would accidentally execute all of them.

For a Spring Boot application using Gradle Kotlin DSL, a basic dependency declaration example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")
}
```

Configuration in an environment using startup migrations, for illustration:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
    locations: classpath:db/migration
```

`ddl-auto: validate` instructs Hibernate to verify that some schema elements match the current mapping; it **does not perform migrations**. Validation capability does not replace checking data, constraints, indexes, triggers, and data consumers outside JPA.

In a multi-replica environment, migrations can be run via a **dedicated deployment job** before starting the new application version, rather than having all replicas simultaneously attempt to upgrade the schema. Flyway has migration history locking, but a separate job provides better control over DDL timing, permissions, and lock timeouts. When using a separate job, the application can disable `spring.flyway.enabled` in the appropriate runtime and still keep schema validation enabled before serving requests.

A typical Flyway operational workflow checks `info` to see applied/pending migrations, runs `validate`, and executes `migrate` with environment-specific connection settings. Flyway manages history and checksums in the `flyway_schema_history` table (by default). **Do not edit the contents of an already-applied versioned migration file** as it will create checksum mismatches across environments; when changes are needed, create a new migration. Only use history repair mechanisms after root-cause analysis and an explicit operational decision.

### 4.2. Equivalent Example with Liquibase

If the project uses Liquibase, the same Expand step can be described with a YAML changeSet:

```yaml
databaseChangeLog:
  - changeSet:
      id: add-customer-display-name-20261115
      author: team
      changes:
        - addColumn:
            tableName: customers
            columns:
              - column:
                  name: display_name
                  type: varchar(160)
```

Liquibase tracks changeSets in its own history table and supports generating/defining rollbacks in appropriate cases. However, **DDL rollback is not guaranteed to restore lost data**. Standardize on a single migration mechanism with a clear owner rather than accidentally letting two tools manage schema changes on one database.

## 5. Synchronizing Common Types of JPA Changes

### 5.1. Adding a Required Field to a Table with Existing Data

Requirement: add `Customer.status` as a non-null enum. Execute in order:

1. Add a nullable `status` column or one with an explicitly designed default.
2. Deploy an application that handles records without status yet; new creation paths start writing status.
3. Backfill legacy data per business rules; reconcile all valid values.
4. Add `NOT NULL`, constraints, and `@Column(nullable = false)` mapping once data complies.
5. Remove missing-status handling branches when no longer needed.

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false, length = 24)
private CustomerStatus status;
```

`EnumType.STRING` stores enum constant names as strings. When renaming a Java constant, existing string values **do not change automatically**. You must migrate DB values, maintain compatibility with the old version, or apply a deliberate converter during the transition period. `EnumType.ORDINAL` is especially risky when adding or reordering enum constants because numeric values can change meaning.

### 5.2. Adding a Foreign Key and `@ManyToOne` Relationship

Suppose we add the `Order.customer` relationship:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

A safe path for an orders table with existing data is to add a nullable `customer_id`, update the application to write `customer_id` for new orders, populate customers for legacy orders, verify all foreign keys point to real records, and then create/validate the FK and set `NOT NULL` as required.

```sql
-- Expand phase example: not required yet and legacy data not populated.
ALTER TABLE orders ADD COLUMN customer_id bigint;

-- After all records have a valid customer:
ALTER TABLE orders
    ADD CONSTRAINT fk_orders_customer
    FOREIGN KEY (customer_id) REFERENCES customers(id);
```

If historical data contains orders belonging to no customer, a business decision is required (system customer, allow null, or exception handling). Do not assume an arbitrary default value to force everything onto a random record. For large tables, consider adding then validating the constraint with locking appropriate to the DB; evaluate indexing the foreign key column to support queries and related delete/update operations.

### 5.3. Changing Column Type or Length

For example, widening `price` from `numeric(10,2)` to `numeric(15,2)` or `varchar(80)` to `varchar(160)`. Evaluate:

- Does the change only widen the value domain, or does it require **semantic conversion** of data?
- Does the actual DDL rewrite the table or hold prolonged write locks on the DB version in use?
- Are Java mappings `@Column(precision = ..., scale = ...)`, `BigDecimal` types, and DTO validations updated simultaneously?
- Do consumers outside JPA assume the old length/precision?
- Could rolling back to the smaller type lose or round data written under the new type?

Narrowing a type requires checking beforehand, such as detecting values exceeding the new length:

```sql
SELECT COUNT(*) AS too_long
FROM customers
WHERE char_length(display_name) > 80;
```

Only after handling violating rows should you consider `ALTER COLUMN` to a narrower type. For incompatible type changes or complex conversions, the **new column + data migration + mapping switch** strategy is usually safer than altering the type in place.

### 5.4. Changing Primary Keys or Splitting/Merging Tables

Changing an ID from `int` to `bigint`, switching from a natural key to a surrogate key, or splitting one entity into two tables does not involve just one annotation. Identify all FKs from other tables, references in events/messages, cache keys, public URLs, reports, and external queries. For large models, create the new key/column in parallel, build bidirectional mappings or mapping tables, switch consumers, and only then drop the old key.

`@OneToMany` relationships with `cascade` and `orphanRemoval` also affect save/delete behavior. Schema migration must align with entity lifecycles and must not trigger unintended data deletion when the new application accesses legacy data.

### 5.5. Creating or Modifying Indexes

Indexes serve queries and can change independently of entities. Before creating a `UNIQUE` constraint, detect duplicate data; before adding a large index, evaluate size, locking, and load impact.

On PostgreSQL, for example:

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_id
    ON orders(customer_id);
```

`CONCURRENTLY` reduces blocking of reads/writes but has its own limitations, including **not running inside a normal transaction block**. The migration tool must configure that migration to run outside a transaction and define how to handle an index build failure. Do not copy this syntax verbatim to MySQL/Oracle/SQL Server; different DBs have different online indexing mechanisms.

## 6. Choosing a Schema Creation Strategy and Drift Detection

In local development, some teams enable Hibernate auto schema generation for rapid prototyping. In production, however, these modes carry very different meanings:

| `spring.jpa.hibernate.ddl-auto` | Operational Meaning | Recommendation |
| --- | --- | --- |
| `create` / `create-drop` | Recreates schema; can wipe data | Suitable only for disposable test environments |
| `update` | Hibernate attempts to adjust schema based on mapping | Do not use as a production migration mechanism |
| `validate` | Compares parts of mapping against existing schema | Useful for detecting mismatches at startup |
| `none` | Hibernate does not create/alter/validate schema | Suitable when another process handles verification |

`ddl-auto=update` does not understand full business intent: a rename may be interpreted as **adding a new column** instead of preserving old column data; nor does it handle backfills, lock timeouts, rolling deployment ordering, or rollback paths. Therefore, put DDL and data migrations into versioned files that are reviewed and executed according to plan.

Even when `validate` succeeds, **schema drift** must still be considered: manual changes in production, missing indexes, differing constraints, differing collations/timezones, or data violating code invariants. Migration history is a tracking baseline, but actual DB structural metadata must still be inspected when in doubt.

## 7. Planning Compatibility for Multi-Version Deployments

In rolling deployment, blue/green, or canary environments, **two application versions may share a single database simultaneously**. Schema changes must satisfy:

- **Backward compatibility in the Expand phase:** the new migration does not break the older version.
- **Forward compatibility before deploying the new app:** columns/tables/constraints required by the new app are ready.
- **Write compatibility:** every running version knows how to create and update data sufficiently for other versions to read.
- **Data compatibility:** data on disk already satisfies the new contract, including long-lived historical records.
- **Contract after draining the old version:** no instances, cron jobs, ETL, or reports use the structures scheduled for removal.

Consider a deployment sequence:

```text
T0:  app A ────────────────────────┐
                                   │
T1:  DB expand + new column        │
                                   │
T2:  app B (dual-write) ───────────┤  A and B overlap
                                   │
T3:  No app A remaining ───────────┘
T4:  Backfill + reconciliation
T5:  app C (read new, still dual-write)
T6:  DB relax old constraint; app D uses new only
T7:  No app C remaining
T8:  DB drop old column
```

This sequence may need to be longer if there are consumers or nightly batch jobs. Determine who owns the "old version is gone" signal—for example, the deployment control plane, active serving instance list, job scheduler, consumer dashboards, or query logs.

An **application transaction** protects updates within a single unit of work; a transaction does not automatically make two application versions compatible. If new code writes a new data format that old code cannot read, prepare a compatibility branch or stop old code before writing.

## 8. Data Migration: Repeatable, Observable, and Bounded

DDL changes and data changes should be separated when scope is too large or runtime is unpredictable.

An operational backfill program should have:

1. **Clear row selection criteria**, processing only unmigrated or mismatched data.
2. **Stable batching** by primary key or defined criteria; no skipped rows under concurrent writes.
3. **Batch commits**, rate-limited to avoid overloading DB/replicas.
4. **Re-runnability** without corrupting already validly updated data.
5. **Progress tracking**: processed count, remaining count, errors, duration, and replication lag.
6. **Stop/recovery conditions** when latency, lock waits, replication lag, or errors exceed acceptable thresholds.

Example batched backfill on PostgreSQL (illustrating one batch; the job loops until no rows remain to process):

```sql
WITH next_batch AS (
    SELECT id
    FROM customers
    WHERE display_name IS DISTINCT FROM full_name
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE customers AS c
SET display_name = c.full_name
FROM next_batch AS b
WHERE c.id = b.id;
```

The job should commit after each batch. `SKIP LOCKED` skips currently locked rows, which does not mean those rows are done; the job must loop and perform final reconciliation to ensure no skipped rows remain. If the application is concurrently writing to the table, identify when the old source is still authoritative and the cutover point to the new source. Do not backfill from the old column **after the new column has become the source of truth**, as it may overwrite newer changes.

For non-idempotent transformations (such as converting currency units or algorithmically normalizing data), use a version marker column or provably idempotent criteria to avoid double-applying transformations on retry.

## 9. DDL Has Its Own Operational Impact

Seemingly simple operations like `ADD COLUMN`, `SET NOT NULL`, `CREATE INDEX`, or `DROP COLUMN` have costs that vary by DB engine, version, table size, and live traffic.

### Locks, Transactions, and Downtime

- Some DDL statements require table or metadata locks. If long-running transactions exist, migrations may be blocked; conversely, a migration waiting for a lock can queue subsequent requests behind it.
- DDL rollback behavior is not uniform: PostgreSQL supports transactions for many DDL statements, while certain operations (like `CREATE INDEX CONCURRENTLY`) cannot run inside a transaction; other DBs may perform implicit commits.
- Changing data types may require rewriting many data pages; adding indexes can consume significant CPU/I/O and disk space.
- With replication, monitor lag and impact on read replicas.
- For risky operations, estimate duration, configure appropriate timeouts, and prepare a safe abort path.

Therefore, "the migration ran successfully on an empty database" is insufficient to conclude it is safe for a production table with tens of millions of rows.

### Backup, Rollback, and Roll-Forward

Rolling back application code is relatively straightforward if the **Expand schema remains compatible**. After dropping columns or performing lossy data conversions, running a `down` migration or reverting old code may no longer be viable.

A release plan should specify:

- In which phases **application-only** rollback is possible without changing the database.
- When only **roll-forward** via a subsequent fix migration is permitted.
- When restoration from backup or PITR (point-in-time recovery) is required, along with acceptable data loss/downtime windows.
- Who has authority to trigger restore and how backup recoverability is verified.

Do not treat `DROP COLUMN` as a reliable rollback step simply because it reverses `ADD COLUMN`: users may have already written data to that column since it was added.

## 10. Building a Controlled Release Process

A practical process can be divided into the following milestones:

**Milestone 1 — Identify current contract.** Document entities, physical table/column names, data types, indexes, foreign keys, triggers, existing data, and external callers (APIs, reports, batches). Verify both running application versions and applied migration versions.

**Milestone 2 — Design target state.** Choose column names, nullability, precision/scale, default rules, enum states, data limits, and conversion paths. Specify intermediate states needed to preserve compatibility.

**Milestone 3 — Write Expand migration.** Add structures without breaking old versions. If a migration may lock a large table, split it into an operational job and plan per engine.

**Milestone 4 — Deploy compatible application version.** New code reads/writes properly across old and new data, with transaction and error control. If dual-write is needed, cover all write paths, including scheduled jobs.

**Milestone 5 — Migrate data and verify integrity.** Backfill must be repeatable; reconcile row counts and values; verify expected FK/UNIQUE/NOT NULL invariants. Ensure no legacy-format writers remain before final data cutover.

**Milestone 6 — Switch read/write source.** Deploy the application prioritizing the new contract; monitor SQL error rates, latency, lock waits, reconciliation results, and replication lag. Cutover criteria must be explicitly defined rather than relying solely on a green pipeline run.

**Milestone 7 — Contract.** After all legacy consumers have exited, add final constraints and remove obsolete columns/tables/mapping branches. Update data documentation and recovery plans accordingly.

The sequence can be documented in a release record:

```yaml
change: customer-display-name
database: postgresql
current_contract: customers.full_name
target_contract: customers.display_name
phases:
  - name: expand
    database_change: add nullable display_name
    app_compatibility: A and B
  - name: dual_write
    application_change: B writes both columns
    exit_condition: no A writers remain
  - name: backfill
    data_change: reconcile display_name from full_name
    exit_condition: mismatch_count == 0
  - name: switch_read
    application_change: C reads display_name; still writes both
    exit_condition: no B readers remain
  - name: retire_legacy_write
    database_change: relax full_name nullability
    application_change: D writes only display_name
    exit_condition: no C instances or legacy consumers remain
  - name: contract
    database_change: drop full_name
    exit_condition: schema and application use display_name only
```

This is a **plan-description runbook template**, not a default configuration automatically executed by Flyway/Liquibase. Exit conditions between phases must be verified with real data by the pipeline and operators.

## 11. Testing Entity Changes and Migrations

Testing should reflect the real database upgrade path, avoiding creating a fresh schema from `@Entity` alone and skipping legacy data.

### From Old Schema to New Schema

A valuable integration test can follow this sequence:

1. Start a database of the same type/version as production (e.g., PostgreSQL via Testcontainers).
2. Apply migrations up to the currently deployed version; seed legacy records and edge-case data.
3. Apply the Expand migration of the new release.
4. Execute CRUD operations through the compatible application, confirming old data remains queryable and new data writes properly.
5. Run backfill, check values and constraints; verify re-running does not corrupt data.
6. Switch reads/writes and apply Contract once compatibility conditions are met.
7. Test error paths: nulls, duplicate unique values, missing FKs, oversized lengths, optimistic locking, and race conditions across concurrent transactions.

Spring Boot integration test examples often call entity manager `flush()` and `clear()` before reloading a record so they do not accidentally check an object still sitting in the persistence context that has not been synchronized to the database. Meanwhile, schema tests must run the **actual migration scripts**, not let Hibernate generate a schema matching the target state and treat that as proof of a valid migration.

### Compatibility Contract Between Two Versions

In a rolling deployment, test at minimum these pairs:

| Post-Migration Database | Application | Expected Outcome |
| --- | --- | --- |
| Expand schema | Old version | Still reads/writes data per old contract |
| Expand schema | Dual-write version | Reads old, writes both, no data loss |
| Backfilled schema | New-read version | Reads full history, updates properly |
| Contract schema | New version only | No queries referencing dropped column |

H2 or in-memory databases can be useful for some unit tests, but they differ from PostgreSQL/MySQL in DDL, locking, indexes, constraints, collations, and transactions. For critical migrations, at least one test environment using the exact production engine is required.

## 12. Design Mistakes to Avoid

**Deploying entities before running migrations.** Mappings querying nonexistent columns cause SQL errors. Release ordering must create required structures before code uses them.

**Renaming/dropping columns while old versions are still running.** When two versions share a DB, DDL operations can break part of live traffic. Use Expand–Migrate–Contract or controlled maintenance windows.

**Using `ddl-auto=update` instead of migrations.** Auto schema updates lack data migration plans, multi-version compatibility guarantees, or history auditability.

**Adding `NOT NULL` too early.** Existing records have not been backfilled or old-version requests still write `NULL`. Verify conditions before tightening constraints.

**Running backfill once while old writers remain.** Old writers can cause old and new values to diverge after backfill; require old-writer termination and final reconciliation.

**Running DDL or huge `UPDATE`s during startup of multiple instances.** Locks, timeouts, and replica lag can impact the entire system. Separate migration jobs and batched backfills when needed.

**Editing an already-applied migration file.** Leads to checksum mismatches and non-reproducible history across environments. Create a subsequent migration to make adjustments.

**Checking only that entities compile successfully.** Valid Java mappings do not prove schema alignment, clean data, existing indexes, or rollback feasibility. Execute real migrations and read data back from the DB.

**Overlooking consumers outside the main application.** Reporting SQL, workers, ETL, BI, data sync systems, or infrequent jobs may still reference old columns. Contract is safe only once these consumers are confirmed independent.

## 13. Suggested Completion Criteria for a Schema Change

An entity/schema change is considered transitioned stably when these operational questions can be answered:

- Which migrations have run in each environment, in what order, and do checksums match?
- Are running application versions compatible with the current schema?
- Is backfill complete; are there remaining `NULL`s, invalid values, orphan foreign keys, or duplicates that violate constraints?
- Do any applications, batches, reports, or consumers still query the structures scheduled for removal?
- Are DDL lock durations, SQL error rates, latency, and replication lag within acceptable levels?
- If the release must stop right at the current phase, is application rollback still safe, and when is roll-forward required?
- Are entity mappings, final migrations, API contracts, tests, and data documentation aligned?

**Key takeaway:** changing an entity in JPA changes a software contract; changing a schema changes existing persisted data state. These two changes must be **synchronized under a deployment plan**, with versioned migrations, compatible intermediate states, backfill and reconciliation, and explicit gates before removing legacy structures. Executing this sequence properly keeps the system serving users while the data model evolves and enables engineering teams to control the most critical operational and migration risks.
