# Distinguishing Schema Generation for Testing from Controlled Schema Migration

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Metadata and Schemas  
> **Lesson:** Distinguishing Schema Generation for Testing from Controlled Schema Migration

When building a Jakarta Persistence (JPA) application, we commonly declare `@Entity`, `@Table`, `@Column`, `@Id`, `@ManyToOne`, `@JoinColumn`, and `@Index`, then let a JPA provider such as Hibernate ORM generate tables and foreign keys on an empty database. This works wonderfully in demos or automated tests: simply booting the persistence unit produces a clean schema ready to test mappings.

Production systems, however, have different demands: **the database already holds live data, multiple application versions may run concurrently during a deployment window, and every structural change requires history, access control, verification, and a recovery plan**. Letting an ORM automatically "synchronize schemas" never replaces a controlled database migration process.

Two needs must stay strictly separate:

- **Schema generation for tests:** creating or dropping/recreating a schema—typically from JPA metadata—in an ephemeral environment. Optimized for developer speed, test isolation, and bootstrapping from a clean state.
- **Controlled schema migration:** transitioning a schema **from a deployed version to a new version** via identified/versioned, reviewed, ordered steps that preserve data, stay reproducible, and remain observable. Commonly managed with Flyway or Liquibase.
- **Schema validation:** checking to a certain degree whether current mappings align with an existing schema without **modifying the schema itself**. This serves as a useful safeguard alongside migrations, not absolute proof that every index, constraint, or data invariant matches.

The single most critical rule of this lesson:

> **Creating a brand-new schema from the current model is not the same as upgrading an existing schema containing live data to the current model.**

For instance, Hibernate can easily generate a new `customers` table with column `status NOT NULL`. Yet if production already holds one million `Customer` records lacking a `status` column, a migration must also answer: how to add the column, how legacy rows get backfilled, whether older APIs can still insert rows, whether the command locks the table, how to roll back or roll forward, and how to verify zero data loss.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences among **JPA metadata**, **DDL/schema generation**, **schema validation**, and **versioned database migration**.
2. Identify appropriate uses for Hibernate's `create`, `create-drop`, `update`, `validate`, and `none`.
3. Understand standard JPA properties such as `jakarta.persistence.schema-generation.database.action` and `jakarta.persistence.schema-generation.scripts.action`.
4. Distinguish **portable Jakarta Persistence** properties from **Hibernate-specific** properties and Spring Boot configuration.
5. Explain why `hbm2ddl.auto=update` is not a safe production migration engine.
6. Design an ephemeral recreated test database for verifying entity mappings.
7. Design integration tests that **run real migrations** against a production-compatible database.
8. Understand the role of Flyway/Liquibase, migration versioning, ordering, history tables, checksums, and coordination locks.
9. Author SQL migrations evolving the `customers` schema using **expand → backfill → contract**.
10. Design backward-compatible changes across multiple live app versions during rolling deployments.
11. Distinguish creating new tables from altering existing tables holding live data.
12. Add columns, rename columns, drop columns, change data types, and add unique/FK/`NOT NULL` constraints with minimal risk.
13. Understand why controlled data backfill must precede constraint enforcement.
14. Understand database locks, transaction semantics, and DBMS-specific DDL syntax differences.
15. Distinguish schema drift from migration history integrity.
16. Choose rollback, restore, forward-fix, and backup strategies suited to each change type.
17. Integrate migrations into CI/CD with test and staging verification steps.
18. Separate application runtime privileges from migration runner DDL privileges.
19. Avoid assuming H2 faithfully emulates PostgreSQL, MySQL, Oracle, or SQL Server.
20. Verify post-migration data integrity, not merely application startup.
21. Understand how `@Column(nullable=false)`, `@Index`, and `@Version` drive migration requirements.
22. Design dual test tracks: **fresh install** and **upgrade from an older version**.
23. Decide when migrations must span multiple releases vs run in a single release.
24. Build an approval checklist keeping destructive schema-generation modes out of production.

---

## 2. Core Terminology

| Concept | Meaning | Example |
|---|---|---|
| JPA mapping metadata | Mapping rules linking Java models and storage structures | `@Entity`, `@Column`, `@JoinColumn` |
| DDL | Database structure definition language | `CREATE TABLE`, `ALTER TABLE`, `DROP INDEX` |
| Schema generation | Generating/applying DDL from ORM metadata or scripts | Hibernate creating `customers` in tests |
| Schema validation | Comparing partial mappings against existing schema without edits | Hibernate `validate` |
| Schema migration | Evolving existing schemas/data across controlled versions | Flyway `V2__add_status.sql` |
| Data migration | Transforming stored rows to fit new schemas/domains | Backfilling `status='ACTIVE'` |
| Migration history | Audit log of applied migrations | Flyway schema history |
| Checksum | Content digest detecting modified migration scripts | Modified `V2` flagged as mismatch |
| Schema drift | Divergence between actual database and expected state | DBA adding a column manually |
| Repeatable migration | Migration re-run by policy whenever content changes | Flyway `R__...` for suitable views/functions |
| Baseline | Starting point bringing a pre-existing DB under migration tracking | Onboarding a legacy DB into history tracking |
| Expand/contract | Phased changes keeping old and new code compatible | Adding new column first, dropping old column later |
| Forward-fix | A subsequent migration fixing an issue rather than editing applied scripts | `V4__fix_status.sql` |

Never equate "the entity has the field" with "the DB already has the column." ORM metadata is an **input describing intent**; the database schema is the **physical reality**; migrations are the **controlled path changing that reality**.

---

## 3. Two Different Questions Require Two Different Tools

### 3.1. Schema generation's question

> "Given my current entity mappings, how can I spin up a clean database quickly to test my code?"

Flow:

```text
Entity classes
  @Entity
  @Table(name="customers")
  @Id
  @Column(...)
  @ManyToOne
  @JoinColumn(...)
        |
        v
JPA provider / SQL dialect
        |
        v
CREATE TABLE / constraints / indexes
        |
        v
Fresh test database
```

This fits cases where **discarding previous test state is completely acceptable**.

### 3.2. Migration's question

> "The database sits at version N with live data. How do we transition safely to version N+1 without breaking running apps or losing data?"

Flow:

```text
Current production schema + rows
        |
        v
Known migration history
        |
        v
Reviewed SQL changes
        |
        v
Compatibility/locking/backup plan
        |
        v
Apply exactly pending migrations
        |
        v
Verify new schema and data invariants
```

This process requires **state transition history**, not merely current entity classes.

### 3.3. A simple illustration of the gap

New model:

```java
@Column(name = "status", nullable = false, length = 20)
private String status;
```

Fresh schema creation:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);
```

Upgrading an existing schema:

```sql
-- Database already has table customers and 1 million rows.
-- You cannot simply overwrite existing data with a fresh table.
ALTER TABLE customers ADD COLUMN status VARCHAR(20);
-- Must resolve/backfill values for existing rows.
-- Only enforce NOT NULL afterward once the system is ready.
```

That gap is precisely what migrations solve.

---

## 4. Which Structures Can JPA Metadata Generate?

A provider inspects annotations and mapping declarations:

```java
@Entity
@Table(
    name = "customers",
    indexes = @Index(
        name = "idx_customers_email",
        columnList = "email"
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email",
            nullable = false,
            unique = true,
            length = 255)
    private String email;

    @Column(name = "full_name",
            nullable = false,
            length = 200)
    private String fullName;

    protected Customer() {}
}
```

The provider can derive:

- Table `customers`.
- Column `id`, primary key, and ID generation strategy.
- Column `email` with nullability and unique constraint.
- Column `full_name` with length.
- Email index when requested by mapping.
- Foreign keys, join tables, and collection tables for associations.
- Version columns, discriminators, or inheritance tables when mapped.

### 4.1. Annotations express logical descriptions, not exact DDL

`@Column(length=255)` does not guarantee every DBMS emits the exact same SQL type. Providers/dialects may pick `VARCHAR(255)`, an equivalent type, or a custom type.

`@GeneratedValue(strategy=IDENTITY)` emits differing syntax across PostgreSQL, MySQL, SQL Server, and other engines.

### 4.2. Not every DB requirement fits in JPA metadata

Examples:

- Complex `CHECK` constraints or partial indexes.
- PostgreSQL expression indexes or `CREATE INDEX CONCURRENTLY`.
- Database functions, triggers, views, and materialized views.
- Row-level security policies.
- Grants and roles.
- Table partitioning.
- Custom domains, types, and extensions.
- Online index rebuild strategies.
- Data backfills and cleanup.
- Constraints tied to legacy data or deployment timing.

These requirements are far better managed via migration scripts.

### 4.3. JPA schema generation never replaces DBA/data-architecture reviews

Auto-generated DDL may suffice for bootstrapping test schemas while omitting performance tuning, backup considerations, privileges, observability, and rolling-upgrade compatibility.

---

## 5. Jakarta Persistence Standard Schema-Generation Properties

Jakarta Persistence defines standard schema-generation properties configurable when booting a persistence unit.

Example:

```xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit
        name="testPU"
        transaction-type="RESOURCE_LOCAL">

        <class>demo.domain.Customer</class>

        <properties>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

Here, the provider drops and recreates schema objects matching metadata in a test environment. This is a **destructive** setting—never point it accidentally at a database holding valuable data.

### 5.1. `database.action`

Standardized values:

| Value | General Meaning | Suitable Environment |
|---|---|---|
| `none` | Do not apply DDL via this property | Production / migration-managed |
| `create` | Create schema objects | Clean/new database |
| `drop-and-create` | Drop then recreate | Ephemeral test database |
| `drop` | Drop schema objects | Dedicated cleanup; dangerous with live data |

**`update` and `validate` are NOT portable standard values of `jakarta.persistence.schema-generation.database.action`.** Those appear in Hibernate configuration rather than the standard JPA property.

### 5.2. Differences across JPA versions

Legacy `javax.persistence.*` projects use the `javax.persistence.*` property prefix. Do not mix both property namespaces unless specifically supported by your provider.

### 5.3. Schema generation requires DDL privileges

Even when properly configured, the database account must hold permissions to create or drop tables and constraints. A runtime account restricted to DML operations cannot perform schema generation—and that restriction is **intentional** in production.

---

## 6. Exporting SQL Scripts Instead of Modifying the DB Directly

Schema generation can **output DDL** for review without applying it immediately.

Example:

```xml
<properties>
    <property
        name="jakarta.persistence.schema-generation.database.action"
        value="none"/>

    <property
        name="jakarta.persistence.schema-generation.scripts.action"
        value="create"/>

    <property
        name="jakarta.persistence.schema-generation.scripts.create-target"
        value="generated-schema.sql"/>
</properties>
```

Target paths, resource resolution, and file permissions depend on the runtime and provider; build/production pipelines should configure explicit paths and inspect output files.

### 6.1. `scripts.action` vs `database.action`

- `database.action`: operates directly on the database when enabled.
- `scripts.action`: writes SQL scripts to configured targets.

A project may choose **script export only** for review. Never assume exported files are ready to execute as production migrations.

### 6.2. Greenfield DDL differs from upgrade DDL

An exported create script assumes **an empty target database**. It lacks answers to:

- Which version production currently runs.
- How legacy rows should be backfilled.
- Whether objects were renamed rather than dropped and recreated.
- How old and new APIs coexist concurrently.
- Which vendor-specific grants, triggers, and indexes must survive.
- What deployment windows and lock budgets apply.

Use generated DDL as **reference material**, then write and review targeted upgrade migrations.

---

## 7. Script Sources and Metadata Sources in JPA

Besides generating DDL from annotations, Jakarta Persistence provides properties such as:

```properties
jakarta.persistence.schema-generation.create-source=metadata
jakarta.persistence.schema-generation.drop-source=metadata
```

Source options include `metadata`, `script`, and ordered combinations of metadata and scripts. When supplying scripts, point to them via properties such as:

```properties
jakarta.persistence.schema-generation.create-script-source=...
jakarta.persistence.schema-generation.drop-script-source=...
```

### 7.1. Never confuse script-source with migration history

SQL scripts configured as schema-generation sources lack:

- Version numbering.
- Checksum history for applied scripts.
- Guarantee of running pending migrations exactly once.
- Baseline tracking.
- Flyway/Liquibase coordination locking.
- Review/approval and deployment ordering workflows.

They remain part of create/drop schema initialization rather than replacing migration engines.

### 7.2. SQL load scripts for test seeding

Properties exist for running an initial data load script right after schema creation where supported. Hibernate also supports proprietary import SQL files depending on version.

Use them for test data only when you understand exactly when they run. Never leave dummy test seeds or test accounts in configurations that might accidentally run in production.

---

## 8. Hibernate `hbm2ddl.auto`: Common Configuration

Hibernate ORM exposes its own schema tooling property, commonly written as:

```properties
hibernate.hbm2ddl.auto=create-drop
```

Familiar modes:

| Value | General Effect | Caveat |
|---|---|---|
| `none` | Do not create/alter/drop schemas automatically | Appropriate when migrations own schemas |
| `validate` | Validate mapping vs schema on startup | Does not fix schemas or verify all invariants |
| `create` | Recreate structures via Hibernate tooling | May wipe prior objects/data depending on mode/version |
| `create-drop` | Create on startup and drop on `SessionFactory` shutdown | Disposable test DBs only |
| `update` | Attempt altering existing schemas to match mappings | **Not a versioned migration tool** |
| `create-only` | Available in certain Hibernate versions to create without dropping first | Check exact version/config behavior |

Never treat these mode names as portable JPA standards; exact behavior depends on Hibernate version.

### 8.1. Decision diagram

```text
Disposable test database?
    |
    +-- Yes --> Can use create/create-drop to test mappings

Database holds data worth keeping?
    |
    +-- Yes --> Flyway/Liquibase migrations
                  +
               Hibernate validate/none

Want to add columns to production DB?
    |
    +-- Never pick hbm2ddl.auto=update as migration strategy
```

### 8.2. Limitations of `update`

An ORM schema updater cannot infer full business intent:

- Is changing `old_name` to `new_name` a column rename or drop-plus-add?
- Which value should old rows get for a new `status` column?
- Must data cleanup run before adding a unique constraint?
- Must an index build online to avoid blocking traffic?
- Must backward compatibility hold across old/new app versions?
- Was an older migration previously run in production outside current source?
- Do stored procedures or triggers reference the old column?

Thus `update` can assist quick sandbox iterations, yet is **never a trustworthy production schema evolution mechanism**.

### 8.3. `validate` has limits too

`validate` detects missing tables/columns, mismatched types, and major mapping bugs depending on Hibernate version and dialect. Yet it is not a complete diff engine certifying **every index, unique/check constraint, trigger, grant, partition, collation, or data invariant**.

Passing startup validation is a **helpful signal**, not complete proof of migration correctness.

---

## 9. Spring Boot and `ddl-auto`

In Spring Boot with Hibernate:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: create-drop
```

This property is **Spring Boot configuration** forwarded to Hibernate schema management—not standard `jakarta.persistence.schema-generation.database.action`.

### 9.1. Configuration values depend on environment

Example test profile:

```yaml
# application-test-schema.yml
spring:
  datasource:
    url: jdbc:h2:mem:testdb;DB_CLOSE_DELAY=-1
  jpa:
    hibernate:
      ddl-auto: create-drop
  flyway:
    enabled: false
```

This is an **illustrative test-only configuration**, not advice to rely on H2 for every test. When using Liquibase instead of Flyway, configure Liquibase similarly so two tools never fight to create the schema.

### 9.2. Production profile

```yaml
# application-prod.yml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
```

Here Flyway applies versioned migrations while Hibernate checks structural compatibility on boot within its validation scope.

### 9.3. Never rely blindly on "Boot defaults"

Spring Boot alters defaults based on whether an embedded DB is detected, whether migration tools sit on the classpath, and across Boot versions. In systems holding real data, **explicitly configure your schema policy** and verify effective runtime settings before deploying.

### 9.4. Profile guardrails

If a production deployment accidentally activates a test profile, `ddl-auto=create-drop` can wipe tables if the DB user holds DDL permissions. Defense layers include:

- Strict separation of test and prod credentials.
- Production runtime DB users denied `DROP`/`CREATE` privileges.
- Startup guardrails rejecting destructive modes in production.
- Deployment config reviews.
- Verifying effective runtime settings and connection targets.

---

## 10. When Is Schema Generation the Right Tool?

Well suited for:

1. Unit/integration tests against ephemeral databases.
2. Disposable demos and tutorials.
3. Prototyping new entity mappings.
4. Verifying inheritance, join columns, and naming behavior.
5. Testing basic repository CRUD on clean schemas.
6. Exporting reference DDL snapshots for inspection.
7. Verifying the provider bootstraps the persistence unit cleanly.
8. Local development environments where wiping data is acceptable.

### 10.1. A tangible benefit

When trying out a new association:

```java
@OneToMany(mappedBy = "customer")
private List<Order> orders;
```

you can boot a clean DB and inspect generated SQL and foreign keys immediately without authoring production migrations upfront. It creates a tight feedback loop during modeling.

### 10.2. Yet it only tests greenfield schemas

If every test rebuilds the database from zero, you will miss:

- Legacy production columns that must stay untouched.
- Existing `NULL` values blocking a new `NOT NULL`.
- Stored enum/string values needing transformation.
- Collisions with legacy constraint or index names.
- Duplicate rows breaking a new unique constraint.
- Older app versions needing compatibility during schema expansion.

Catching those requires **migration upgrade tests**.

---

## 11. Why "Passing create-drop Tests" Does Not Prove Migrations Are Safe

Suppose release 1 launched with:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);
```

New release adds:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false, length = 255)
    private String email;

    @Column(nullable = false, length = 20)
    private String status;
}
```

A `create-drop` test immediately creates a table containing `status` and inserts new rows with `status` populated. Every test passes.

Yet production's existing schema **lacks `status`**. Deploying the new app with `ddl-auto=validate` rejects startup over the missing column. Letting ORM `update` force a `NOT NULL` column onto legacy rows can fail or misbehave unpredictably.

A proper migration prepares existing data:

```text
V1 DB:
  customers(id,email)
  contains 1,000,000 rows

V2 requirement:
  customers(id,email,status)
  status must hold valid values

Plan:
  add nullable column
  accommodate old writers
  backfill old rows
  verify invariants
  enforce constraints
```

**Fresh-schema tests** and **legacy-upgrade tests** complement each other cleanly.

---

## 12. Flyway: Versioned Migrations

Flyway tracks migration files using naming/versioning conventions and a schema history table.

Example layout:

```text
src/main/resources/
  db/
    migration/
      V1__create_customers.sql
      V2__add_customer_status.sql
      V3__enforce_customer_status.sql
      V4__add_customer_status_index.sql
```

Under standard configuration, Flyway executes unapplied migrations in version order and records them in schema history.

### 12.1. Why are versions needed?

Once a database has applied `V1`, subsequent releases **do not re-run `V1` like a clean install**. They determine which pending migrations remain.

### 12.2. What are checksums for?

If `V2` ran successfully and someone later edits its contents in the repository, Flyway detects a checksum mismatch against recorded migration history. That protects **applied history integrity**.

Team principle:

> **Never modify or delete a versioned migration already applied to shared or production environments just to tidy up history.** Create a new migration to move forward.

### 12.3. Flyway does not replace code review

A cleanly named `V5` script can still hold an accidental `DROP TABLE customers`. Versioning and checksums cannot validate SQL safety; review SQL, locks, data transitions, and tests carefully.

### 12.4. One migration coordinator at a time

Flyway coordinates history locks where supported, yet deployment pipelines should prevent multiple app nodes from running arbitrary DDL simultaneously during parallel rollouts—often by running migrations from a dedicated deployment step prior to app rollout.

---

## 13. Liquibase: changeSets and Database Changelogs

Liquibase likewise manages tracked database changes, typically expressed in YAML, XML, JSON, or formatted SQL changelogs.

Illustrative YAML example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: database-team
      changes:
        - createTable:
            tableName: customers
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
```

Liquibase records applied `changeSet`s, checksums, and execution status in dedicated tracking tables, alongside capabilities such as preconditions, contexts/labels, and structured change abstractions.

### 13.1. Flyway and Liquibase are alternatives, rarely run side-by-side

Projects generally designate one migration engine as the **authoritative history owner**. Letting both apply migrations to the same schema without strict boundaries risks overlapping DDL, lock conflicts, and conflicting history tables.

### 13.2. Do not choose based solely on SQL vs YAML syntax

Other selection criteria include:

- Migration review ergonomics.
- Organizational DBMS support.
- Transactional DDL handling.
- Preconditions and rollback support.
- Schema history and audit trails.
- CI integration.
- Failure recovery workflows.
- Permission and approval gates.

### 13.3. Learn the shared underlying principle

With either tool, the essence is **governing state-change history**, not blindly running a folder of SQL scripts at boot.

---

## 14. End-to-End Example: Customer Application

Suppose v1 tracks basic customer details:

```text
Customer
  id
  email
  fullName
  version
```

After one release, business adds customer status:

```text
status = ACTIVE | BLOCKED
```

Later, enforce `NOT NULL` and enable status queries.

We implement this using **PostgreSQL-oriented Flyway SQL**. These statements are not guaranteed portable verbatim to MySQL, Oracle, or SQL Server; on other DBMSs, author dialect-specific migrations and verify against the target engine.

### 14.1. Initial entity

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email",
            nullable = false,
            unique = true,
            length = 255)
    private String email;

    @Column(name = "full_name",
            nullable = false,
            length = 200)
    private String fullName;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Customer() {}

    public Customer(String email, String fullName) {
        this.email = email;
        this.fullName = fullName;
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getFullName() { return fullName; }
    public long getVersion() { return version; }
}
```

### 14.2. Schema Version 1

File `V1__create_customers.sql`:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_customers_email UNIQUE (email)
);
```

PostgreSQL provisions the table and constraints cleanly.

### 14.3. Why intentionally separate V1 from schema generation?

`V1` is a **reviewed, version-tracked artifact**. While Hibernate can derive similar DDL from the entity, keeping explicit migrations creates a stable contract across releases.

Whenever we want explicit constraint names, column defaults, or index types, the migration expresses that exact intent.

---

## 15. Migration V2: Adding `status` in Expand Mode

Goal: introduce the new column without breaking older running instances.

File `V2__add_customer_status.sql`:

```sql
ALTER TABLE customers
ADD COLUMN status VARCHAR(20);

ALTER TABLE customers
ALTER COLUMN status SET DEFAULT 'ACTIVE';
```

### 15.1. Why not enforce `NOT NULL` immediately?

Existing rows reside in the table. Before backfilling (depending on command/default semantics and DBMS), adding `NOT NULL` prematurely can fail or trigger costly table rewrites/locks.

### 15.2. `DEFAULT` protects legacy writers

Older app instances unaware of `status` omit it from `INSERT` statements, allowing the database to apply default `'ACTIVE'` and maintain compatibility while old and new app versions run together.

**However, `DEFAULT` does not guard against a writer explicitly passing `status=NULL`.** Audit write paths before tightening to `NOT NULL`.

### 15.3. Adding the column does not immediately make strict new app code safe

If the new app maps:

```java
@Column(name = "status", nullable = false)
private String status;
```

while `V2` has not backfilled legacy records, the app reads `NULL` and hits invariant failures. During the transition phase, backfill data or let transitional application logic handle `NULL` cleanly before enforcing constraints.

---

## 16. Migration V2 Continued: Backfilling Data

For small tables, an inline statement may work:

```sql
UPDATE customers
SET status = 'ACTIVE'
WHERE status IS NULL;
```

Followed by verification:

```sql
SELECT COUNT(*) AS null_status_rows
FROM customers
WHERE status IS NULL;
```

Expecting `0` **at inspection time**.

### 16.1. Why does backfill matter?

Without backfilling, the schema contains rows violating domain invariants. Putting `@Column(nullable=false)` in Java never goes out and fills millions of legacy rows automatically.

### 16.2. Avoid updating huge tables in one giant transaction

Across tens of millions of rows, a single monolithic `UPDATE` can:

- Flood WAL/redo logs.
- Spike replication lag.
- Hold row locks for prolonged periods.
- Trigger table bloat and heavy I/O pressure.
- Cause application query timeouts.
- Incur massive rollback overhead if canceled.

Instead, run an **online batch backfill job** with checkpoints, progress metrics, throughput throttling, and clear exit gates before entering the contract phase.

### 16.3. Illustrative batch pattern

```text
repeat:
  select bounded IDs with status IS NULL
  update those IDs to ACTIVE
  commit small batch
  record progress
until no eligible rows

then:
  verify no null rows
  check concurrent writers
  move to constraint enforcement phase
```

Never blindly copy a PostgreSQL batch snippet verbatim to every DBMS; optimal batch locking and commit intervals depend on engine and load.

---

## 17. Migration V3: Enforcing `NOT NULL` and Domain Constraints

Once all active writers follow the contract and legacy rows are clean, tighten constraints.

File `V3__enforce_customer_status.sql`:

```sql
UPDATE customers
SET status = 'ACTIVE'
WHERE status IS NULL;

ALTER TABLE customers
ALTER COLUMN status SET NOT NULL;

ALTER TABLE customers
ADD CONSTRAINT ck_customers_status
CHECK (status IN ('ACTIVE', 'BLOCKED'));
```

### 17.1. This is the contract phase

The database now rejects `NULL` or invalid `status` values. Adding constraints can scan tables and acquire locks—especially on large tables—so assess production workload impact first.

### 17.2. Synchronize JPA mapping

In the matching application release, map:

```java
public enum CustomerStatus {
    ACTIVE,
    BLOCKED
}

@Enumerated(EnumType.STRING)
@Column(
    name = "status",
    nullable = false,
    length = 20)
private CustomerStatus status;
```

This goes into the existing `Customer` entity, not a duplicate class.

### 17.3. `EnumType.STRING` still needs migrations when enums rename

Later renaming `BLOCKED` to `SUSPENDED` in Java breaks hydration on stored `'BLOCKED'` rows. Data migrations remain necessary even when the SQL column type stays unchanged.

### 17.4. Schema constraints and app validation reinforce each other

Applications validate inputs before saving. Database constraints protect invariants across every writer, including scripts and direct JDBC. Use both when data integrity is critical.

---

## 18. Expand–Migrate–Contract Across Multiple Releases

Running V2 and V3 in a single release isn't always safe.

Safer multi-instance rollout:

```text
Release A:
  App v1 reads/writes (id,email,full_name,...)

Migration expand:
  ADD status NULL + DEFAULT

Release B:
  App v2 begins writing status explicitly
  App v1 continues running during rolling deploy
  Code v2 tolerates legacy nulls temporarily

Backfill:
  Populate old rows with ACTIVE per policy
  Monitor remaining NULLs and writer behavior

Release C:
  App v1 fully retired
  App v2 honors new invariant

Migration contract:
  SET NOT NULL
  ADD CHECK constraint
  Later clean up compatibility fallbacks
```

### 18.1. Why split across releases?

Requiring a new column immediately while older app instances still serve traffic breaks writes from instances unaware of the new contract. Expand/contract creates a **safe compatibility window**.

### 18.2. Migration ordering depends on dependencies

Common sequence:

1. Apply backward-compatible schema expansion.
2. Deploy code supporting both old and new states.
3. Execute data backfill/migration.
4. Observe correctness.
5. Retire old code paths.
6. Enforce strict constraints and drop obsolete columns.

Never apply a single sequence mechanically; certain changes require code-first deployment before DDL. Build an explicit compatibility matrix.

### 18.3. Migration versions and app versions move on separate axes

Database migration `V3` does not necessarily correspond 1:1 to app release 3. One app release may ship multiple migrations, or a migration may precede several app releases to preserve compatibility. Record exact mappings in deployment manifests/runbooks.

---

## 19. Compatibility Matrix for Rolling Deployments

| App Version | Schema v1 | Expanded Schema v2 | Contracted Schema v3 |
|---|---|---|---|
| App v1 (unaware of `status`) | Works | Works via default if SQL lists columns | Must confirm compatibility or retire |
| App v2 transitional | Fails if referencing `status` | Works with NULL-tolerant logic | Works |
| App v3 strict `status` | Incompatible | Hits legacy NULLs | Works once migration completes |

### 19.1. Never "guess compatibility" from annotations

If App v1 executes native `INSERT INTO customers VALUES (...)` without naming columns, adding `status` immediately breaks inserts despite SQL defaults. Positional `INSERT` without column lists is an anti-pattern for schema evolution.

### 19.2. Verify compatibility in both directions

Check:

- Can the old app still `INSERT`/`UPDATE`?
- Can the new app read un-backfilled legacy rows?
- Does the new app write values the old app cannot parse?
- Do existing indexes and triggers keep functioning?
- Do API/serialization contracts stay compatible?

### 19.3. You don't have to keep App v1 compatibility forever

Once the contract migration finishes and all old writers are verified retired (via deployment inventory, logs, DB connection owners, and job schedules), clean up transitional shims.

---

## 20. Why Column Renames Are Riskier Than They Look

Suppose `full_name` must become `display_name`.

The naive approach:

```sql
ALTER TABLE customers
RENAME COLUMN full_name TO display_name;
```

While fast on metadata in some engines, every running app version, query, or batch job referencing `full_name` fails immediately afterward.

### 20.1. Expand–contract for renames

A phased plan:

```text
Phase 1: ADD display_name nullable.
Phase 2: App dual-writes full_name and display_name.
Phase 3: Backfill display_name = full_name.
Phase 4: App reads display_name, falling back when needed.
Phase 5: Retire all full_name readers and writers.
Phase 6: Enforce constraints on display_name.
Phase 7: DROP full_name in a later migration.
```

### 20.2. Dual-writes need a consistency policy

Writing two columns can drift if external write paths touch only one column. Perform dual-writes inside the same DB transaction and check triggers/external jobs. Trigger-based sync or backfill pipelines are valid alternatives with their own trade-offs.

### 20.3. Never rely on ORM auto-update to guess renames

When a Java field renames, a schema updater typically interprets it as "old column unused, add a new blank column," losing existing values. Explicit migrations preserve rename intent and data.

---

## 21. Profile Data Before Changing Column Types

Existing column:

```sql
status VARCHAR(100)
```

Target:

```sql
status VARCHAR(20)
```

If rows exceed 20 characters, `ALTER` fails or silently truncates depending on engine/mode. Inspect first:

```sql
SELECT MAX(LENGTH(status)) AS max_status_length
FROM customers;
```

Also inspect character encoding, collations, enum strings, and query behavior on real values.

### 21.1. Converting `VARCHAR` to `INTEGER` is even trickier

Source values containing `"0007"`, `"7A"`, `NULL`, or leading spaces require explicit cleansing/transformation rules. Testing only clean `"123"` fixtures masks production hazards.

### 21.2. Never guess cast behavior

PostgreSQL, MySQL, Oracle, and SQL Server differ in cast syntax, implicit conversions, and failure behavior. Author and test migrations directly on your target DBMS.

### 21.3. Consider shadow columns on massive tables

Adding a shadow column, backfilling in batches, dual-writing, and switching reads minimizes downtime compared to table-rewriting `ALTER` operations on certain DBMSs.

---

## 22. Unique Constraints: Clean Data First

Suppose `email` allowed duplicates historically, and a new release mandates uniqueness.

Before adding the constraint:

```sql
SELECT LOWER(email) AS normalized_email,
       COUNT(*) AS duplicate_count
FROM customers
GROUP BY LOWER(email)
HAVING COUNT(*) > 1;
```

This illustrates a normalization check; exact case-sensitivity and collation rules must be decided explicitly.

### 22.1. Duplicate cleanup requires a business policy

- Which record survives?
- How are profiles merged?
- Do foreign keys reference records being merged?
- Should rows be archived or emails modified?
- Must affected users be notified?
- Does remediation require audit logs or manual review?

`@Column(unique=true)` alone resolves none of this.

### 22.2. Unique index builds can lock or slow writes

Online/concurrent unique index creation varies by DBMS and version. Evaluate lock modes and engine capabilities on large tables.

### 22.3. Pre-checks remain subject to races

Between duplicate cleanup and adding the constraint, live traffic can insert fresh duplicates. Coordinate writer enforcement, constraint creation, and concurrency controls cleanly.

---

## 23. Foreign Keys and Orphan Records

Suppose adding FK `orders.customer_id` → `customers.id`.

Before applying the migration:

```sql
SELECT o.id
FROM orders AS o
LEFT JOIN customers AS c
    ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

This surfaces orphan rows.

### 23.1. Adding an FK never repairs orphan rows automatically

JPA `@ManyToOne` and `@JoinColumn` only express relationships. Migrations must decide how existing orphans get reassigned, backfilled, or archived.

### 23.2. Decide delete actions explicitly

`ON DELETE CASCADE`, `RESTRICT`, and `SET NULL` carry distinct DB-level semantics. Never confuse JPA `CascadeType.REMOVE` with DB `ON DELETE CASCADE`; one manages provider entity lifecycles while the other executes in the database.

### 23.3. Evaluate validation cost on large tables

Adding an FK validates all existing rows and takes locks. Some DBMSs let you create an FK `NOT VALID` first and validate later with lighter locking—vendor-specific capabilities worth checking.

---

## 24. Index Migrations and Online DDL

Adding an index:

```sql
CREATE INDEX idx_customers_status
ON customers(status);
```

can dramatically help queries filtering by `status`. Yet building indexes on massive tables can block concurrent reads/writes depending on engine, version, index type, and options.

### 24.1. PostgreSQL `CONCURRENTLY`

PostgreSQL provides:

```sql
CREATE INDEX CONCURRENTLY idx_customers_status
ON customers(status);
```

This has a strict transactional restriction: it cannot run inside an ordinary transaction block. Configure your migration runner to execute this script non-transactionally.

### 24.2. Never reuse this exact syntax across MySQL/Oracle/SQL Server

Other DBMSs offer their own online DDL keywords subject to edition, version, and engine constraints. `CONCURRENTLY` is not portable SQL.

### 24.3. Indexes belong in migration history

Never add `@Index` on an entity expecting `ddl-auto=validate` to create the index in production. Put the `CREATE INDEX` statement in your migration scripts.

### 24.4. Measure post-migration performance

Verify not only existence, but also `EXPLAIN` plans, index usage stats, write amplification, and replication/storage overhead. Successfully built indexes can still hurt workloads if unneeded.

---

## 25. Transactional DDL Differs Across DBMSs

A multi-statement migration:

```sql
ALTER TABLE ...;
UPDATE ...;
CREATE INDEX ...;
```

exhibits different transactional guarantees depending on the engine.

### 25.1. PostgreSQL

Most PostgreSQL DDL executes transactionally and rolls back cleanly on error, with key **exceptions** like `CREATE INDEX CONCURRENTLY` that cannot run inside transaction blocks.

### 25.2. MySQL / InnoDB

Many MySQL DDL statements trigger implicit commits or engine-specific atomic DDL; never assume a multi-statement script containing DDL + DML rolls back atomically like a user transaction on PostgreSQL.

### 25.3. Oracle and SQL Server

Syntax, implicit commits, and lock escalation rules differ significantly. Always consult target DBMS/version behavior.

### 25.4. Consequences for rollback

Mid-script failures can leave a **partially mutated schema** depending on DBMS and runner settings. History tables mark failed state; recovery requires inspecting actual DB structures rather than assuming "failure means nothing changed."

---

## 26. Why Do We Need a Migration History Table?

Given sequential migrations:

```text
V1 create customers
V2 add status
V3 enforce status
V4 add index
```

the runner must track what this database has already executed.

Conceptual table:

```text
migration_history
  version | description              | success
  ------------------------------------------------
  1       | create customers         | true
  2       | add customer status      | true
  3       | enforce customer status  | true
```

When deploying a release containing `V4`, the runner executes **only pending `V4`**, never re-running `V1`–`V3`.

### 26.1. Never substitute app version for DB history

Databases can upgrade ahead of app pods, or app deployments can fail right after migrations finish. App version and DB migration version do not always stay 1:1.

### 26.2. Checksums catch silent history edits

Editing `V2` after deployment breaks checksum validation against history. Treat checksum mismatches as an investigation signal—never casually disable checksum validation.

### 26.3. Never truncate history tables to "re-run"

Wiping migration history on a populated DB blinds the runner; re-executing `CREATE TABLE` fails or destructive scripts risk data loss. Use controlled baseline/repair workflows instead.

---

## 27. Why Should Applied Migrations Stay Immutable?

Suppose `V2` already ran in staging/production:

```sql
ALTER TABLE customers
ADD COLUMN status VARCHAR(20);
```

A developer wants to change `V2` to:

```sql
ALTER TABLE customers
ADD COLUMN status VARCHAR(30);
```

Modifying `V2` leaves deployed DBs stuck at `VARCHAR(20)` while the repo claims `V2` creates `VARCHAR(30)`, triggering checksum failures.

### 27.1. Better approach: add `V4`

```sql
-- V4__widen_customer_status.sql
ALTER TABLE customers
ALTER COLUMN status TYPE VARCHAR(30);
```

Illustrative PostgreSQL syntax. History stays clear:

```text
V2: add VARCHAR(20)
V4: widen to VARCHAR(30)
```

### 27.2. Controlled exceptions to immutability

On an unshared local sandbox, resetting the local DB and revising uncommitted migrations is normal. Once a migration hits shared environments or teammates' branches, **add a new migration rather than editing applied ones**.

### 27.3. Flyway `repair` is not a logic eraser

Tools offer repair commands to align checksums/history under policy. Only run `repair` after inspecting exact live DB state, understanding why scripts diverged, and confirming data safety—never to paper over diverging production schemas.

---

## 28. When Do Repeatable Migrations Fit?

Objects such as views or functions can often use repeatable migrations where supported.

Flyway example:

```text
R__create_customer_summary_view.sql
```

Whenever its contents change, the runner re-executes the script according to checksum/version policy.

### 28.1. Never use repeatable migrations for arbitrary data backfills

Putting `UPDATE customers SET status=...` in a repeatable script risks overwriting newer data on every edit. Restrict repeatables to inherently idempotent/recreatable definitions.

### 28.2. Views and functions still require rollout compatibility

Removing a column from a view via a repeatable migration breaks older app instances reading that column. "Repeatable" never removes the need for expand/contract discipline.

---

## 29. Baselining a Legacy Database

Many production DBs predate Flyway or Liquibase adoption.

### 29.1. The problem

An active DB already contains:

```text
customers
orders
order_lines
indexes
constraints
triggers
years of live rows
```

Pointing a new migration runner at a non-empty schema with no history table cannot assume it matches `V1`. You must establish a verified **baseline**.

### 29.2. Baseline workflow

1. Capture a full inventory of the live schema.
2. Identify exact current production structure/state.
3. Diff across production, staging, and dev.
4. Create a verified baseline script or baseline marker per tool policy.
5. Verify fresh installs reproduce matching structures.
6. Test pending migrations on a realistic DB clone.
7. Document rationale and verification evidence.
8. Ensure baselining never accidentally skips migrations that actually need to run.

### 29.3. Avoid unconditional `baseline-on-migrate`

Auto-baselining helps onboarding legacy DBs, yet mispointing it at the wrong database or schema masks targeting mistakes. Require explicit conditions and reviews.

### 29.4. Baselining never means wiping and rebuilding

The whole point is bringing populated databases under migration governance **without losing data**. Never truncate live rows just to get a clean history slate.

---

## 30. Schema Drift: Changes Outside Migration History

Scenario:

```text
Git migrations: V1-V4
Staging DB:    V1-V4 + column manually added by DBA
Production DB: V1-V4, without the extra column
```

Both report migration version 4, yet physical schemas diverge.

### 30.1. Drift invalidates testing conclusions

If staging gained a manual index, benchmarks fly there while production suffers latency spikes. Migration history alone cannot detect out-of-band DDL edits.

### 30.2. Prevention

- Restrict direct manual DDL permissions.
- Route all structural edits through reviewed PR migrations.
- Run periodic schema snapshot comparisons across environments.
- Inspect both migration history and live catalog objects.
- Define incident protocols for emergency hotfixes.
- Reconcile any hotfixes promptly into controlled migrations afterward.

### 30.3. Hibernate `validate` cannot catch every drift

Hibernate generally ignores extra unused indexes or differing triggers. Use schema diff tools or DB catalog inspection beyond ORM validation when drift risk is high.

---

## 31. Two Complementary Test Tracks Should Coexist

Mature JPA repositories typically keep **at least two distinct database test tracks**:

```text
A. Mapping-focused tests
   start empty disposable DB
   ORM creates schema
   exercise entity mapping/CRUD

B. Migration-focused integration tests
   start empty DB or old-schema snapshot
   run actual Flyway/Liquibase migrations
   boot ORM with ddl-auto=validate/none
   run repositories/services
   verify schema and data
```

### 31.1. Track A is fast and isolated

Uses an ephemeral DB configured with `create-drop` in test config to catch mapping conflicts, missing IDs, broken associations, and cascades rapidly.

### 31.2. Track B mirrors deployment reality

Disables ORM DDL generation. Provisions the database using **the exact production migrations** before booting the app to catch missing scripts, wrong ordering, and column/type drift.

### 31.3. Never treat Track A success as a replacement for Track B

Under Track A alone, a newly annotated field passes cleanly on an ORM-built schema even when someone forgot to write the migration file.

### 31.4. Pure unit tests don't need migrations at all

Keep pure Java domain tests DB-free. Slice test suites cleanly for fast CI while maintaining strong persistence integration coverage.

---

## 32. H2 Is Convenient, Not Production-Equivalent

H2 works well for quick repository checks due to fast startup, yet differs noticeably from production DBs in:

- SQL dialect and DDL syntax.
- Identity and sequence semantics.
- JSON, array, and native enum types.
- Timestamp precision and time zones.
- Identifier quoting and case sensitivity.
- Index and constraint features.
- Transaction isolation and locking.
- Query planners and pagination behavior.
- Generated columns, triggers, and functions.

### 32.1. "PostgreSQL compatibility mode" does not turn H2 into PostgreSQL

Compatibility flags accept selected syntax without replicating PostgreSQL's planner, transactions, locks, or advanced DDL features.

### 32.2. Match test fidelity to risk

H2 works well for simple models prioritizing speed. For PostgreSQL-specific migrations, run tests on real PostgreSQL (e.g., an ephemeral PostgreSQL container).

### 32.3. Testcontainers and ephemeral DBs close the gap

Running matching database engine families in CI catches non-portable SQL migrations and constraint behaviors H2 ignores.

### 32.4. Pay attention to exact engine versions

PostgreSQL 12 containers lack certain DDL features, lock optimizations, and planner behaviors present in PostgreSQL 16 production. Align container versions and test upgrades deliberately.

---

## 33. Testcontainers with PostgreSQL Migration Tests

Spring Boot + JUnit 5 + Testcontainers example:

```java
package demo.persistence;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
class CustomerMigrationIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername);
        registry.add(
            "spring.datasource.password", postgres::getPassword);

        registry.add("spring.flyway.enabled", () -> "true");
        registry.add(
            "spring.jpa.hibernate.ddl-auto",
            () -> "validate");
    }

    @Autowired
    CustomerRepository customers;

    @Test
    void migrated_schema_supports_repository() {
        Customer customer = new Customer(
            "test@example.com", "Example Customer");

        Customer saved = customers.saveAndFlush(customer);

        assertNotNull(saved.getId());
    }
}
```

This is a **Flyway + Spring Boot test skeleton**: supply Testcontainers PostgreSQL/JUnit dependencies, PostgreSQL JDBC driver, matching Flyway integration, `CustomerRepository`, and entity fields matching the migrated schema. If newer entity versions require `status`, pass it in test construction; the test illustrates container + migration + Boot wiring.

### 33.1. Do not let `@DataJpaTest` swap the container for H2

When using `@DataJpaTest`, disable embedded test DB replacement (e.g., `@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)` per your Spring Boot version) so Testcontainers stays active.

### 33.2. Modern Boot offers `@ServiceConnection`

Recent Spring Boot versions support Testcontainers `@ServiceConnection`; pick one clean wiring style matching your Boot version rather than mixing patterns.

### 33.3. Flyway must execute before JPA `validate`

Migrations build the schema first, then Hibernate validates mappings. Boot auto-configuration orders these automatically; custom `DataSource`/`EntityManagerFactory` beans must enforce initialization ordering explicitly.

### 33.4. `validate` does not replace data assertions

The test above checks fresh-schema structure, not legacy data backfills. Add dedicated upgrade-path tests for data transitions.

---

## 34. Fresh-Install Migration Tests

A fresh-install test starts from a completely empty database:

```text
Empty database
    |
    v
Run V1
    |
    v
Run V2
    |
    v
Run V3
    |
    v
Validate schema
    |
    v
JPA repository CRUD
```

This proves a greenfield environment can bootstrap cleanly from **full migration history**.

### 34.1. Do not confuse this with `create-drop` tests

Fresh-install tests execute **Flyway/Liquibase scripts**, not Hibernate `create-drop`. Both leave a fresh schema, yet come from entirely different sources.

### 34.2. If migration schemas diverge from metadata

Hibernate `validate` catches missing columns/tables, while additional catalog/SQL tests should cover constraints, indexes, and features Hibernate does not validate.

### 34.3. Test re-running the migration runner

Verify a second invocation reports zero pending migrations without dropping/recreating tables or altering existing records.

---

## 35. Upgrade-Path Tests Matter Even More for Populated Databases

An upgrade test starts from **V1 schema holding realistic legacy data**, never an empty DB:

```text
Create DB at V1
    |
    v
Insert representative legacy records
    |
    v
Run pending V2/V3 migrations
    |
    v
Check schema + transformed data
    |
    v
Boot new application model
    |
    v
Read/update/create records
```

### 35.1. Sample test scenario

Before upgrading:

```sql
INSERT INTO customers (email, full_name, version)
VALUES
    ('alice@example.com', 'Alice', 0),
    ('bob@example.com', 'Bob', 0);
```

After `V2`/`V3`:

```sql
SELECT id, email, status
FROM customers
ORDER BY id;
```

Expected:

```text
alice@example.com -> ACTIVE
bob@example.com   -> ACTIVE
```

And:

```sql
SELECT COUNT(*)
FROM customers
WHERE status IS NULL;
```

must return `0` in the contracted schema.

### 35.2. Never test with a single trivial row

Include legacy test cases covering:

- Legacy `NULL`s and blank strings.
- Potential duplicate candidates.
- Special Unicode strings.
- Records holding FKs across tables.
- Min/max string lengths.
- Deprecated enum values.
- Boundary numeric/timestamp values.
- Soft-deleted or inactive rows where applicable.

### 35.3. Large migrations require performance rehearsals

A CI suite with 100 rows cannot predict how long a 100-million-row backfill takes or how long locks hold. Run staging rehearsals on representative data scale, metrics, and time budgets.

---

## 36. Distinguishing DB Transaction Rollbacks from Release Rollbacks and Backups

Migration failures involve at least two distinct layers:

1. **DDL transaction rollback** inside the DBMS.
2. **Application release rollback** (redeploying the previous app artifact).

They are not interchangeable.

### 36.1. DDL rollback

On engines supporting transactional DDL for those statements, a failed migration rolls back atomically. Never assume every statement across every DBMS has that property.

### 36.2. Application rollback

You can roll back App v2 → App v1 against schema v2 only if schema v2 stayed backward-compatible. If a migration already dropped a column v1 needs, rolling back the app cannot recover.

### 36.3. Data rollbacks are often hard or impossible

Merging two fields destructively makes writing an exact lossless `DOWN` migration infeasible. Snapshots/backups or forward-fixes are more realistic paths.

### 36.4. Never auto-drop columns during deploy rollback

A script running "app rollback → immediately `DROP COLUMN`" destroys data written by v2 before rollback. Maintain dedicated rollback and restore runbooks.

---

## 37. Forward-Only Migrations and Roll-Forward

Many teams standardize on **forward-only migrations**:

```text
V1 -> V2 -> V3
            |
            +-- bug discovered
            |
            v
            V4 fix
```

Benefits:

- Linear, auditable history.
- Avoids writing fragile inverse scripts for lossy data transforms.
- Integrates cleanly with multi-version rolling deployments.

### 37.1. "Forward-only" never eliminates backups

Forward-only is an engineering workflow, not a substitute for backups, PITR (point-in-time recovery), rehearsals, and incident response.

### 37.2. When restoration is unavoidable

If a bug corrupts or deletes unrecoverable data, restore from backup/PITR and execute a pre-rehearsed plan reconciling subsequent writes—high-risk operations requiring practice and executive sign-off.

### 37.3. Forward-fix migrations need review too

Adding `V4` isn't automatically right. Test `V4` against a snapshot replicating the broken production state first.

---

## 38. Database Privileges: Runtime App vs Migration Runner

Safe privilege separation:

```text
Migration runner:
  CREATE / ALTER / DROP under scoped grants
  Executes in approved deployment stage

Application runtime:
  SELECT / INSERT / UPDATE / DELETE as required
  Denied arbitrary DROP TABLE / ALTER TABLE rights
```

### 38.1. Why separate privileges?

If production accidentally launches with `ddl-auto=create-drop`, restricting runtime credentials blocks destructive table drops—critical defense-in-depth alongside config guardrails.

### 38.2. Scope migration DDL permissions too

Migration runners rarely need full superuser privileges. Grant only rights required for target schemas and objects.

### 38.3. Never embed secrets inside migration files

Migrations should never contain real passwords, API tokens, or secrets. Supply credentials via secret managers or secure CI variables.

---

## 39. When Should Migrations Run?

Common execution models:

1. Flyway/Liquibase embedded at application startup.
2. Dedicated migration job running in CI/CD prior to app rollout.
3. Dedicated privileged migration service/job.
4. Pipeline with manual approval gates before production DDL.

### 39.1. Running at app startup

Simple for small services, yet multi-replica rollouts require careful coordination locking and shared DDL privileges—and long migrations delay or time out pod readiness probes.

### 39.2. Dedicated pipeline job

Ideal when you need:

- Isolated DDL credentials.
- Approval gates and maintenance windows.
- Clear progress telemetry.
- Strictly one migration executor at a time.
- Halting new app deployment if migrations fail.

### 39.3. Verify version compatibility before executing DDL

Always order migrations relative to app releases. Complex transitions cannot deploy safely in one step regardless of how cleanly the job runs.

---

## 40. A Controlled CI/CD Pipeline

```text
Developer changes entity model
         |
         v
Add versioned migration(s)
         |
         v
Peer review SQL + risk assessment
         |
         v
CI:
  - lint migration naming
  - create clean DB
  - apply all migrations
  - Hibernate validate
  - repository/service tests
  - upgrade tests from old schema
         |
         v
Staging rehearsal:
  - representative data
  - timing/locks
  - rollback/forward-fix drill
         |
         v
Production deployment:
  - backup/restore plan verified
  - migration applied
  - app rollout
  - health/data checks
         |
         v
Monitoring and post-deploy verification
```

### 40.1. Never decouple entities and migrations into random uncoordinated deploys

If new code queries a column missing in DB, startup or requests break immediately. Review mappings and migrations together in PRs even when expand/contract staggers deployment timing.

### 40.2. Failed DB migrations must halt rollout appropriately

Never suppress startup validation simply to push an incompatible app release past a broken migration.

### 40.3. Health checks go beyond HTTP 200

A service can return healthy while new query paths hit missing indexes, stale views, or half-backfilled rows. Track smoke tests and data integrity metrics.

---

## 41. What Metrics Should Data Migrations Measure?

Example backfill for `Customer.status`:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE status IS NULL) AS null_rows,
    COUNT(*) FILTER (WHERE status = 'ACTIVE') AS active_rows,
    COUNT(*) FILTER (WHERE status = 'BLOCKED') AS blocked_rows
FROM customers;
```

This uses PostgreSQL `FILTER`; other DBMSs may use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`.

### 41.1. Before-and-after counts

Log baseline counts, target counts, and expected invariants instead of assuming "SQL completed cleanly" implies correctness.

### 41.2. Row counts alone don't verify transformations

When merging/splitting columns, check checksums, sample reconciliations, and domain invariants:

- Zero lost rows.
- Preserved monetary totals.
- Referential FK integrity.
- Valid normalized emails.
- Zero invalid status codes.
- Intact audit histories and timestamps.

### 41.3. Backfill progress telemetry

For batched backfills, track:

```text
rows processed
remaining rows
elapsed time
average batch latency
DB lock waits
replication lag
errors/retries
```

Avoid logging unnecessary PII.

---

## 42. Transactions and Locking During Migrations

Heavy DDL and long `UPDATE`s can disrupt live traffic.

### 42.1. Key operational risks

- Table locks and metadata locks.
- Long-held row locks.
- Query timeouts and deadlocks.
- WAL/redo/undo log spikes.
- Replication lag.
- Connection pool exhaustion.
- Long transactions blocking `VACUUM`/purge.
- Plan cache invalidations.

### 42.2. Pre-execution assessment

Review:

1. Table size and live write QPS.
2. DBMS, version, and storage engine.
3. DDL lock modes acquired.
4. Long-running existing transactions blocking locks.
5. Index/constraint creation algorithm.
6. Estimated runtime.
7. Lock-wait and statement timeouts.
8. Batch sizing.
9. Maintenance window vs online DDL strategy.
10. Cancellation, retry, and cleanup plan.

### 42.3. Meaningful timeouts

PostgreSQL `lock_timeout` differs from statement timeouts, transaction timeouts, and connection-pool timeouts. Understand failure semantics across both DB and migration runner rather than lumping everything into "script timed out."

### 42.4. Short SQL doesn't mean light locking

A one-line `ALTER TABLE` can still acquire exclusive locks. Assess real lock semantics rather than counting SQL lines.

---

## 43. Large-Scale Data Backfills: Decoupling Schema from Data Deployments

Example with 50 million customers:

```text
Phase A:
  ADD COLUMN status NULL
  DEFAULT for future rows
  commit quick DDL when engine supports fast metadata path

Phase B:
  Application reads/writes safely with transitional logic

Phase C:
  Background job updates status in batches
  progress + retries + metrics
  never hold a single massive transaction

Phase D:
  Verify 0 remaining nulls
  confirm writer compatibility

Phase E:
  Enforce NOT NULL/CHECK using DBMS-safe strategy
```

### 43.1. Why avoid running a 6-hour migration inside one runner transaction?

Schema runners designed for short DDL steps aren't ideal for multi-hour online backfills. Dedicated idempotent jobs or batch workers give checkpoints, throttling, and safe observability.

### 43.2. Still record "phase complete" cleanly

When backfills run outside Flyway history, maintain explicit completion records and validation queries gating the contract migration—never rely on verbal assurances that "the job finished."

### 43.3. Concurrency with live writes

While backfilling runs, active requests keep inserting and updating rows. Never overwrite a `BLOCKED` state set by a user:

```sql
UPDATE customers
SET status = 'ACTIVE'
WHERE status IS NULL;
```

The `WHERE status IS NULL` predicate scopes updates to untouched rows, while still requiring attention to isolation, worker batching, and retries.

---

## 44. Idempotency in Migrations

Versioned Flyway scripts normally execute once per history tracking. Still, **backfill jobs** and recovery operations should be idempotent whenever feasible.

### 44.1. Idempotent data update example

```sql
UPDATE customers
SET status = 'ACTIVE'
WHERE status IS NULL;
```

Re-running once complete leaves populated rows untouched.

### 44.2. Never substitute `IF NOT EXISTS` for migration history

`CREATE TABLE IF NOT EXISTS` silences errors on existing tables yet masks schema drift when an existing table lacks columns or constraints. Do not scatter it everywhere just to keep scripts error-free.

### 44.3. Idempotency criteria

An idempotent operation yields identical final state across retries within contract bounds without double-applying increments or creating duplicate audit rows. Use checkpoints or idempotency keys when side effects exist.

---

## 45. Mid-Migration Failures: How to Recover

Suppose:

```text
V5:
  add column A -> succeeded
  copy values -> partially succeeded
  create constraint -> failed
```

On engines lacking full multi-statement DDL rollback, the database now sits in a partial state.

### 45.1. Do not blindly re-run the whole script immediately

Since `ADD COLUMN A` succeeded, re-running throws duplicate-column errors or duplicates partial effects. First:

1. Inspect migration history state.
2. Inspect physical schema state.
3. Check partial data mutation status.
4. Determine exact transaction boundaries.
5. Read exact DB error/vendor codes.
6. Author a targeted recovery/repair plan.
7. Get peer review/approval before resuming.

### 45.2. Backup and restore preparedness goes beyond having files

Verify:

- Is the latest backup validated?
- How long does restore take (RTO)?
- Is PITR available?
- How will writes after the snapshot be reconciled?
- Was restore rehearsed on staging?
- Who holds authority to trigger a restore?

### 45.3. Checksum mismatches require root-cause investigation

Never blindly run `repair` or disable checksums just to turn CI green without explaining why the script changed relative to history.

---

## 46. Identifying Target Database Environments Clearly

Executing a spotless migration against the **wrong database** is still an incident.

### 46.1. Pre-flight environment fingerprint

Log/verify:

```text
Environment: staging / production
DBMS + version
Host/cluster/instance identity
Database/schema name
Migration account
Expected previous version
Pending migration list
Application release
Backup/snapshot reference
Approval ticket/change ID
```

### 46.2. Do not trust connection URL strings alone

DNS overrides, secret rotations, proxy routing, and aliases can redirect connections unexpectedly. In critical systems, verify DB identity, version, and schema via read-only checks first.

### 46.3. Multi-tenant per-schema tracking

With schema-per-tenant layouts, migration runners must manage:

- Total count of tenant schemas.
- Sequential vs parallel execution plan.
- Identifying which specific tenant failed.
- Per-schema vs shared history tracking.
- Whether app rollout waits on all tenants.
- Which version newly provisioned tenants bootstrap from.

Never assume one shared history table reflects every individual tenant schema accurately.

---

## 47. Migration Naming and Repository Conventions

Flyway examples:

```text
V1__create_customers.sql
V2__add_customer_status.sql
V3__enforce_customer_status.sql
V4__add_index_customers_status.sql
R__refresh_customer_reporting_view.sql
```

### 47.1. Names should state clear intent

`V2__fix.sql` is far harder to audit than `V2__add_customer_status.sql`.

### 47.2. Scope each migration sensibly

A 2,000-line script mixing customer statuses, payment tables, and massive data purges is painful to debug and review. Split logically to isolate dependencies, lock profiles, and ownership.

### 47.3. Do not over-split atomic intent

Steps belonging to one atomic data transform should stay together inside one migration/transaction where the DBMS supports transactional DDL. Don't split files purely to reduce line count.

### 47.4. Never manipulate execution order via ad-hoc filenames

Follow your migration tool's exact naming, versioning, and directory rules so untracked scripts aren't silently ignored or run out of sequence.

---

## 48. Comparing Practical Deployment Configurations

| Environment | Schema Source | ORM Auto-DDL | Migration Runner | ORM Validate |
|---|---|---|---|---|
| Pure Java unit tests | None | None | No | No |
| Ephemeral demo DB | JPA/Hibernate metadata | `create-drop` allowed | Optional | Optional |
| Repository mapping tests | Ephemeral schema | `create-drop` allowed | Disabled for this track | Optional |
| Migration integration test | Versioned SQL/changeSets | **No** | Yes | Yes |
| Staging | Migrations | No | Yes | Yes |
| Production | Migrations | **Never create/update/drop** | Yes, privilege-controlled | `validate` or `none` per policy |
| Historical upgrade rehearsal | Old DB snapshot + pending migrations | No | Yes | Yes, post-upgrade |

This represents a mature standard architecture. Smaller apps may simplify configuration while still strictly banning destructive schema generation on persistent databases.

---

## 49. Hibernate `validate` and Detecting "Mismatches"

Suppose new code adds:

```java
@Column(name = "status", nullable = false, length = 20)
private String status;
```

before the migration runs.

With Hibernate `ddl-auto=validate`, startup fails reporting missing column `status`—preventing incompatible code from serving live traffic.

### 49.1. Validation scope limits

`validate` checks basic column/table/type compatibility depending on provider and dialect, yet cannot replace checks for:

- Index performance.
- Foreign key constraint enforcement.
- Unique or partial constraints.
- Default column expressions.
- Data backfills.
- Trigger, function, and view definitions.
- Row-level security.

### 49.2. CI `validate` acts as a guardrail

Running migrations followed by JPA `validate` in CI ensures baseline structural alignment. When validation fails, fix the migration or mapping—**never switch `validate` to `update` just to pass tests**.

### 49.3. Migrations own schema history; annotations express code contract

Migrations evolve the database; entity mappings specify what code expects to read and write. Both must align without forcing 100% auto-generation from a single source.

---

## 50. Adding `@Version` After Data Already Exists

Legacy entity lacked optimistic locking:

```java
@Entity
public class Product {
    @Id
    private Long id;

    private String name;
}
```

Updated model:

```java
@Version
@Column(name = "version", nullable = false)
private long version;
```

### 50.1. Fresh schema creation shows zero issues

Hibernate creates `version` seamlessly on blank test DBs.

### 50.2. Existing data needs migration + backfill

PostgreSQL example:

```sql
ALTER TABLE products
ADD COLUMN version BIGINT;

UPDATE products
SET version = 0
WHERE version IS NULL;

ALTER TABLE products
ALTER COLUMN version SET NOT NULL;
```

All ORM writers must then follow optimistic check/increment semantics.

### 50.3. Native and bulk updates

If external jobs update `products` without incrementing `version`, optimistic locking fails to cover all write paths. Adding the column is only step one; audit non-ORM writers too.

---

## 51. Migrating Enum Data and JPA Mappings

Example:

```java
@Enumerated(EnumType.STRING)
@Column(name = "status")
private OrderStatus status;
```

If values change from `NEW, DONE` to `PENDING, COMPLETED`, production still stores `NEW`/`DONE` strings.

### 51.1. Fresh schemas miss legacy enum values

`create-drop` tests inserting only `PENDING`/`COMPLETED` pass cleanly, while production crashes hydrating legacy `NEW` rows.

### 51.2. Explicit data migration

```sql
UPDATE orders
SET status = 'PENDING'
WHERE status = 'NEW';

UPDATE orders
SET status = 'COMPLETED'
WHERE status = 'DONE';
```

Verify all writers, queries, and older running versions before mutating enum strings.

### 51.3. Expand if old and new apps coexist

Often code must temporarily accept both old and new enum constants before backfilling data, rather than dropping old constants while legacy pods remain live.

---

## 52. Migrating `@ManyToOne` Relationships and Foreign Keys

Suppose adding:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(
    name = "preferred_store_id",
    nullable = false)
private Store preferredStore;
```

Existing `customers` lack `preferred_store_id`.

### 52.1. Migration must choose valid values

You cannot assign every customer to `Store#1` unless business rules approve. Decide default store rules, reconciliation logic, or temporary nullability.

### 52.2. Staged rollout

1. Add nullable `preferred_store_id`.
2. Ensure target `Store` records and indexes exist.
3. Backfill per business rules.
4. Audit orphans and null coverage.
5. Add FK constraint.
6. Enforce `NOT NULL` once writers and data are ready.
7. Update JPA mappings and queries.

### 52.3. Cascades are not migrations

Adding `cascade=CascadeType.PERSIST` neither backfills existing data nor installs foreign keys. Lifecycle cascading and schema evolution remain separate duties.

---

## 53. Should Test Schemas Retain Data Between Runs?

Local suites sometimes keep a persistent migrated DB for speed, requiring strict care over:

- Test isolation.
- State reset mechanisms.
- Migration history consistency.
- Parallel test contention.
- Schema drift across developer laptops.

### 53.1. Never run destructive automated tests on shared staging DBs

A `create-drop` test wipes tables others rely on. Always isolate via ephemeral DBs, unique schemas, or dedicated containers.

### 53.2. Parallel test execution

Concurrent suites running drop/create on the same database race unpredictably. Isolate per-suite containers/schemas or coordinate locks.

### 53.3. Test fixtures are not production migrations

Dummy seed rows belong strictly in test fixtures, never mixed into production migrations or reference seed policies.

---

## 54. Testing Metadata-Generated DDL

Useful exercise workflow:

1. Boot `EntityManagerFactory` on a blank test DB.
2. Enable schema create/drop.
3. Introspect generated tables/columns via DB metadata.
4. Persist entities.
5. Trigger negative constraint errors.
6. Close `EntityManagerFactory` to clean up.
7. Compare observations with annotations.

### 54.1. High-value elements to test

- `@Column(nullable=false)`.
- `@Column(unique=true)`.
- `@JoinColumn`/FKs.
- `@ElementCollection`/collection tables.
- `@Embedded`/`@AttributeOverride`.
- `@Version`.
- `@Inheritance` strategies.
- Naming strategies.
- `Enum`/`Instant`/`BigDecimal` mappings.

### 54.2. Never equate "Hibernate generated it" with production readiness

Successful auto-generation only tests **mapping generatability**, never production constraint completeness, indexing, or migration safety.

---

## 55. Testing Migrations with Real Assertions

After Flyway/Liquibase runs, verify more than basic repository calls.

Checking null backfill completeness:

```java
Long nullCount = em.createQuery(
    """
    SELECT COUNT(c)
    FROM Customer c
    WHERE c.status IS NULL
    """,
    Long.class)
    .getSingleResult();

assertEquals(0L, nullCount);
```

This assumes the updated entity mapping `status`.

### 55.1. Direct SQL checks for constraint enforcement

Seeing zero `NULL` rows doesn't prove `NOT NULL` blocks future bad inserts. Verify via:

- Metadata/DDL catalog inspection.
- Negative JDBC inserts in isolated rolled-back transactions.
- Schema assertion libraries or DBMS catalog queries.

### 55.2. Negative tests

Attempt inserting a `Customer` omitting `status` via raw JDBC on the migrated test DB and assert the DB constraint rejects it. Never run destructive experiments against production.

### 55.3. Verify mutation paths end-to-end

Verify new application inserts, updates, optimistic locking, relationships, and rollbacks—because a clean schema with misconfigured mappings still emits broken SQL.

---

## 56. Testing Multi-Release Upgrade Paths

Simulation blueprint:

```text
Step 1:
  Apply migrations only up to V1.
  Insert legacy Customers.
  Assert V1 app works.

Step 2:
  Apply V2.
  Assert V1 app still works if compatibility required.
  Assert new column/default present.

Step 3:
  Run backfill.
  Assert legacy rows have status.

Step 4:
  Boot transitional app mapping.
  Insert/update data.

Step 5:
  Apply V3 after old writers retired.
  Assert constraints.

Step 6:
  Boot strict app version.
  Run repository/service tests.

Step 7:
  Run migration runner again.
  Assert no pending changes/repeated data mutation.
```

### 56.1. Tool support for staged version targets

Flyway supports migrating up to a configured target version; Liquibase uses contexts, tags, and labels. API details depend on tool versions, yet testing the **upgrade trajectory** is the central objective.

### 56.2. Not every migration can stay backward-compatible

Some changes legitimately demand planned downtime/maintenance windows. Document non-rolling changes upfront and coordinate shutdown, backup, migration, verification, and restart cleanly.

---

## 57. Multi-Service Shared Databases

When multiple microservices share one schema, migration ownership must be explicit.

### 57.1. Letting each service independently ALTER shared tables is hazardous

Service A drops a column Service B reads; separate migration histories mask collisions on a single physical schema. One green deploy breaks sibling services.

### 57.2. Ownership models

Options include:

- Designating one schema owner service/team.
- Sharing a unified migration repository.
- Isolating schemas per service.
- Enforcing cross-team compatibility reviews.
- Managing formal data contracts across table consumers.

### 57.3. Producer/consumer rollout ordering

Ensure consumers handle new columns/formats before producers switch writes. Schema DDL never substitutes for explicit API/data contract coordination.

---

## 58. Production Operational Factors

Syntactically valid SQL can still trigger production incidents.

### 58.1. Backups

Confirm validated backups/PITR prior to risky migrations. "Backups enabled" means little unless restore drills actually succeeded.

### 58.2. Monitoring

Watch DB CPU, I/O, replication lag, lock waits, active transactions, connection pools, query latencies, and error rates.

### 58.3. Migration duration

Benchmark on production-scale data. Never extrapolate from 100 rows on a laptop to millions of live rows.

### 58.4. Abort and continue criteria

Pre-define abort thresholds, escalation owners, and incomplete-state cleanup—never let automated pipelines retry failed destructive DDL in loops.

### 58.5. Deployment markers

Record timestamps, migration versions, app versions, and change tickets in observability dashboards for post-deploy correlation.

---

## 59. Common Failures and Remedies

| Symptom | Root Cause | Resolution |
|---|---|---|
| Tests pass yet prod fails with missing column | Relied solely on ORM `create-drop`, skipped migration | Add migration integration tests |
| Production loses tables on restart | Destructive `ddl-auto` pointed at wrong DB | Ban destructive modes, enforce least privilege & profiles |
| `hbm2ddl.auto=update` fails to rename column | Cannot infer rename/data intent | Write explicit migrations |
| Hibernate `validate` fails after Flyway | Schema mismatch or unrun migrations | Check ordering, history, and DDL |
| Migration `V2` checksum mismatch | Applied file modified post-run | Investigate and add a new version instead |
| Re-running `V1` table creation fails | Wiped history or missing baseline | Restore history or verified baseline |
| Old app fails right after column rename | Skipped expand/contract | Stagger releases with dual-write |
| Adding `NOT NULL` fails on legacy nulls | Unbackfilled rows | Backfill and verify before tightening |
| Adding `UNIQUE` fails | Existing duplicates | Reconcile duplicates + integrity tests |
| FK creation fails | Orphan rows | Clean up orphans before enforcing FK |
| Migration hangs for hours | Huge table update or index lock | Use batched backfills and online DDL |
| Migration passed tests yet fails in prod | Tested only on H2 dialect | Test against target DBMS |
| New app crashes reading legacy enums | Unmigrated enum strings | Transitional mapping + data conversion |
| Staging runs far faster than production | Manual index/schema drift | Diff schemas and align migrations |
| Migration reports failed yet column exists | Non-transactional DDL on DBMS | Inspect live schema before retrying |
| Rolling deploy breaks despite clean migration | Missing app version compatibility | Build compatibility matrix |
| Disabling `validate` just to boot app | Hiding schema drift | Fix migrations and mappings properly |
| Both Liquibase and Flyway edit one schema | Split sources of truth | Pick one authoritative migration engine |
| App denied `ALTER` rights | Restricted runtime privileges | Intentional security; run migrations via dedicated job |
| Production picks up test config | Broken profile/env isolation | Add startup guardrails and least privilege |
| Live schema differs from migration history | Manual hotfix drift | Schema diff and controlled reconciliation |
| Heavy migration spikes replication lag | Massive backfill or DDL I/O | Throttle batches and monitor |
| Deploy rollback fails | Contract phase dropped old column too soon | Expand/contract + clear rollback plan |
| SQL default skipped when writer sends `NULL` | Defaults apply when columns are omitted | Fix write paths, backfill, enforce constraints |
| ORM creates tables yet views/functions vanish | ORM ignores custom DB objects | Put views/functions into migrations |
| Test accounts leak into production | Shared seed scripts across environments | Isolate test fixtures from production seeds |

---

## 60. Practice Lab A — Hibernate Schema Generation for Tests

1. Create a persistence unit containing the `Customer` entity.
2. Connect to a disposable test database.
3. Set Hibernate `ddl-auto=create-drop`.
4. Boot `EntityManagerFactory`.
5. Confirm table `customers` appears.
6. Persist a `Customer`.
7. Flush, commit, and reload.
8. Close `EntityManagerFactory`.
9. Verify cleanup behavior per provider/test DB.
10. Explain why this mode must never run in production.

## 61. Practice Lab B — Standard Jakarta Schema-Generation Properties

1. Configure `jakarta.persistence.schema-generation.database.action`.
2. Try `create` on an empty DB.
3. Try `drop-and-create` on a DB holding **test-only data**.
4. Set `scripts.action=create` with `create-target`.
5. Inspect emitted SQL.
6. Compare database actions vs script actions.
7. Contrast standard JPA modes with Hibernate `update`/`validate`.
8. Explain why generated create SQL is not an upgrade migration.

## 62. Practice Lab C — Flyway Fresh Install

1. Add Flyway to a Spring Boot project.
2. Author `V1__create_customers.sql`.
3. Use an empty DB with ORM schema generation disabled.
4. Run Flyway migration.
5. Inspect the history table.
6. Boot Hibernate with `ddl-auto=validate`.
7. Persist and read a `Customer`.
8. Re-run Flyway and confirm zero pending migrations.
9. Keep applied `V1` immutable.

## 63. Practice Lab D — Adding `status` Column Safely

1. Provision a DB at V1 holding two `Customer` rows.
2. Add `V2__add_customer_status.sql`.
3. Add nullable column via `ALTER`.
4. Add `DEFAULT` for future inserts.
5. Backfill legacy rows.
6. Assert zero `NULL` `status` rows remain.
7. Test an old writer `INSERT` omitting `status`.
8. Write transitional application tolerance.
9. Enforce constraints in `V3`.
10. Explain why a single fresh DDL statement wasn't enough.

## 64. Practice Lab E — Testing Upgrades from V1

1. Start a PostgreSQL container.
2. Apply migrations up to V1 only.
3. Insert legacy rows with edge-case values.
4. Apply V2 and run backfill.
5. Query rows confirming `status` populated accurately.
6. Apply V3.
7. Verify `NOT NULL` and `CHECK` enforcement.
8. Boot the updated JPA model with `validate`.
9. Test inserts and updates.
10. Compare findings with a `create-drop` test.

## 65. Practice Lab F — Demonstrating `update` Fails Renames

1. Create V1 entity with `fullName`/column `full_name`.
2. Populate rows in DB.
3. Change mapping to `displayName`/column `display_name`.
4. Observe Hibernate `update` in a sandbox.
5. Verify whether old values transferred to `display_name`.
6. Author explicit expand/dual-write/backfill/contract migrations.
7. Verify old/new app compatibility.
8. Explain why annotations cannot convey rename intent.

## 66. Practice Lab G — Checksums and History Integrity

1. Apply V1/V2 to a test DB.
2. Inspect migration history.
3. Edit applied V2 content.
4. Run migration validation.
5. Observe the checksum mismatch error.
6. Restore original V2 verbatim.
7. Author V3 for the desired change instead.
8. Document the immutability rule for applied migrations.

## 67. Practice Lab H — Constraint Migration Ordering

1. Populate rows with `status = NULL`.
2. Attempt applying `NOT NULL` directly.
3. Record the failure.
4. Backfill rows cleanly.
5. Apply `NOT NULL`.
6. Attempt inserting `NULL` via JDBC in tests.
7. Attempt inserting values violating `CHECK`.
8. Verify transaction rollback on negative tests.
9. Distinguish application validation from DB constraint guarantees.

## 68. Practice Lab I — Adding Email Uniqueness Safely

1. Create `Customer` without unique email constraint.
2. Insert duplicate emails.
3. Run duplicate-detection queries.
4. Define reconciliation rules.
5. Clean up duplicates via script.
6. Add the unique constraint.
7. Confirm duplicate inserts fail.
8. Contrast raw uniqueness vs case-insensitive uniqueness.
9. Note index and collation effects.

## 69. Practice Lab J — Foreign Keys and Orphan Records

1. Create `Customers` and `Orders`.
2. Insert an `Order` pointing to a nonexistent `Customer` ID.
3. Query orphan rows.
4. Attempt adding the FK constraint.
5. Observe the failure.
6. Define cleanup/reconciliation policy.
7. Re-apply FK successfully.
8. Test parent delete semantics.
9. Contrast DB FK rules with JPA cascade modes.

## 70. Practice Lab K — PostgreSQL `CREATE INDEX CONCURRENTLY`

1. Populate a sizable test table.
2. Test regular `CREATE INDEX`.
3. Observe locking/latency.
4. Switch to `CREATE INDEX CONCURRENTLY`.
5. Observe non-transactional execution requirements.
6. Configure migration runner flags accordingly.
7. Document invalid-index cleanup procedures.
8. Confirm non-portability across non-PostgreSQL DBMSs.

## 71. Practice Lab L — Rolling Back Apps Against Expanded Schemas

1. Maintain V1 schema and App v1.
2. Apply migration adding `status` with default.
3. Deploy transitional App v2.
4. Simulate an App v2 bug.
5. Roll back to App v1 **without dropping `status`**.
6. Verify App v1 runs cleanly.
7. Patch App v2 and redeploy.
8. Enforce strict constraints once old writers stop.
9. Record the compatibility matrix.

## 72. Practice Lab M — Detecting Schema Drift

1. Apply V1–V3 to two test DBs.
2. Manually run `CREATE INDEX` on DB #1.
3. Compare migration history across both DBs.
4. Compare live catalog metadata.
5. Document the detected drift.
6. Capture the index via a reviewed migration.
7. Plan reconciling environments where the index already exists.
8. Explain why identical history versions don't guarantee identical schemas.

## 73. Practice Lab N — Multi-Tenant Schema Migrations

1. Provision `tenant_a` and `tenant_b` schemas.
2. Apply V1 to both tenants.
3. Inspect per-tenant migration history tracking.
4. Apply V2 to `tenant_a`.
5. Simulate V2 failure on `tenant_b`.
6. Audit per-tenant versions.
7. Test routing enforcement per tenant.
8. Build idempotent retry/recovery avoiding blindly re-running clean tenants.
9. Define rollout coordination policies.

## 74. Practice Lab O — Full CI Verification Pipeline

1. DB-free unit tests.
2. Disposable `create-drop` mapping smoke tests.
3. Fresh-install migration suite on PostgreSQL container.
4. Upgrade-path suite starting from V1 snapshot.
5. Hibernate `validate` post-migration.
6. Data invariant assertions.
7. Checksum validation.
8. SQL catalog/index checks.
9. Staging rehearsal with realistic data volume.
10. Production approval gates and post-deploy observability.

---

## 75. Pre-Merge Migration PR Checklist

| Question | Required Confirmation |
|---|---|
| Do entity changes have matching migrations? | Yes |
| Are migration versions and filenames descriptive? | Yes |
| Were previously applied migrations left untouched? | Yes (unless reviewed under strict exception policy) |
| Are current target schemas across all environments known? | Yes |
| Does fresh install from empty DB pass? | Yes |
| Does upgrade from legacy schema snapshot pass? | Yes |
| Was legacy data profiled? | Yes |
| Are backfill invariants defined? | Yes |
| Does backfill handle idempotency/batching? | When needed |
| Was old/new app compatibility analyzed? | Yes |
| Is expand/contract required? | Evaluated |
| Is there destructive DDL? | Special review completed |
| Will column drops/changes lose needed data? | Mitigated |
| Were lock levels and durations assessed? | Yes |
| Do large indexes use online build modes? | When needed |
| Are DBMS transactional DDL rules understood? | Yes |
| Verified against target DBMS/version/dialect? | Yes |
| Tested against production-like DB engine? | Yes |
| Data checked before adding `UNIQUE`/FK/`NOT NULL`? | Yes |
| Migrations execute prior to JPA `validate`? | Yes |
| Hibernate `ddl-auto` non-destructive in prod? | Confirmed |
| Migration runner privileges scoped? | Yes |
| Runtime app credentials denied arbitrary DDL? | Yes |
| History and checksums tracked? | Yes |
| Schema drift monitored? | Yes |
| Backup/restore plan verified? | Yes |
| Rollback or forward-fix plan ready? | Yes |
| DB metrics and alerts configured? | Yes |
| Release rollout sequence clear? | Yes |
| Multi-tenant/shared-DB ownership clear? | Where applicable |
| Post-deploy smoke and invariant checks ready? | Yes |
| New JPA/SQL queries tested? | Yes |

---

## 76. Common Misconceptions

### 76.1. "Hibernate already has `update`, so we don't need Flyway"

False. Hibernate `update` maintains no version history and cannot orchestrate data transformations, column renames, backfills, rolling compatibility, or controlled rollbacks.

### 76.2. "`create-drop` only touches tests since it drops at shutdown"

False. It wipes data whenever pointed at a persistent DB; the setting doesn't know test from production.

### 76.3. "`@Column(nullable=false)` populates old rows automatically"

False. Mapping annotations never backfill legacy records.

### 76.4. "Hibernate `validate` guarantees every constraint and index is right"

False. Validation covers limited mapping metadata and never replaces catalog or integrity verification.

### 76.5. "Adding a Java enum value never needs a migration"

False. DB `CHECK` constraints or native enum types may fail, and renamed enum constants require data updates.

### 76.6. "Fresh-table migrations and `ALTER` migrations only differ in syntax"

False. Altering populated tables involves locks, availability, legacy data, and rolling compatibility.

### 76.7. "Passing on H2 guarantees passing on PostgreSQL"

False. DDL syntax, transactional DDL, SQL types, and constraints differ.

### 76.8. "Letting every app replica run migrations at once is faster"

False. Concurrent DDL execution risks lock contention and race conditions without strict coordinator locks/ownership.

### 76.9. "Editing V1 lets old databases pick up fixes automatically"

False. Applied versioned scripts are skipped or fail checksum checks; write a forward migration.

### 76.10. "Having backups enables instant rollback"

False. Restores must be tested, carry real RTO/RPO windows, and require reconciling writes committed post-snapshot.

### 76.11. "Dropping an old column immediately after deploying the new app is safe"

False if old pods, batch jobs, reporting SQL, or downstream consumers still read it.

### 76.12. "Data backfills must execute in one giant transaction"

False. Huge tables often require throttled batched jobs with checkpoints to protect locks and replication lag.

### 76.13. "Adding a unique constraint automatically deduplicates rows"

False. The DB rejects the constraint until duplicates are cleaned up per business policy.

### 76.14. "Matching migration versions guarantee zero schema drift"

False. Manual hotfixes, misconfigurations, or partial failures still cause drift.

### 76.15. "JPA-exported SQL makes the best production migration"

False. Greenfield DDL omits data transforms, zero-downtime staging, and vendor tuning.

### 76.16. "App rollback always pairs with running a `DOWN` migration"

False. `DOWN` scripts can wipe v2 data or fail to invert transforms. Plan expand/contract + forward-fix/restore cleanly.

### 76.17. "`DEFAULT` fills in when writers pass `NULL`"

False. Standard SQL `DEFAULT` applies when a column is omitted or `DEFAULT` is explicitly given; passing `NULL` stays `NULL` unless handled otherwise.

### 76.18. "Clean app startup proves migration success"

False. Data invariants, index performance, grants, and business queries still require verification.

### 76.19. "Testcontainers in CI removes the need for staging rehearsals"

False. Containers catch dialect bugs, yet cannot replicate production data volume, skew, or cluster topology.

### 76.20. "Adding `@Index` creates production indexes when `ddl-auto=validate`"

False. `validate` never emits `CREATE INDEX`; add indexes via migrations.

---

## 77. Review Questions

1. How do schema generation and schema migration differ in purpose?
2. Why does fresh schema creation fail to address data backfills?
3. What types of info live inside JPA mapping metadata?
4. Which DB features typically require SQL migrations beyond JPA annotations?
5. Which modes exist on `jakarta.persistence.schema-generation.database.action`?
6. Is `update` a standard value for `database.action`?
7. How does `scripts.action` differ from `database.action`?
8. Why isn't generated DDL automatically an upgrade migration?
9. Is `hibernate.hbm2ddl.auto=create-drop` safe for production?
10. What does `hibernate.hbm2ddl.auto=validate` check?
11. Why can't `update` infer column rename intent?
12. Which configuration layer owns `spring.jpa.hibernate.ddl-auto`?
13. Why should production declare its schema policy explicitly?
14. What benefits do Flyway versioned migrations provide?
15. What do migration checksums catch?
16. Why should applied production `V2` scripts stay immutable?
17. How does a Liquibase `changeSet` differ from an untracked SQL file?
18. Should Flyway and Liquibase manage the same schema simultaneously?
19. What role does the migration history table play?
20. What is schema drift?
21. What must be inventoried before baselining a legacy DB?
22. Why doesn't baselining mean dropping and rebuilding the schema?
23. How do you safely add `status NOT NULL` onto a populated table?
24. Does `DEFAULT` replace backfilling?
25. Why can explicit `NULL` still violate `NOT NULL` even with a `DEFAULT`?
26. What are the core stages of expand/migrate/contract?
27. Why does old/new app compatibility matter during rolling deployments?
28. How can a column rename break older running instances?
29. What risks accompany dual-writing during a column transition?
30. What is needed when migrating stored enum values?
31. Before shrinking `VARCHAR(100)` to `VARCHAR(20)`, what data profiling is needed?
32. Which queries should precede adding a unique constraint?
33. Why can adding an FK fail against existing rows?
34. Does `@ManyToOne` automatically clean up orphan rows?
35. What migration does adding `@Version` require?
36. Why must native/bulk writers honor optimistic version columns?
37. How can index builds impact production writes?
38. What transaction restriction applies to PostgreSQL `CREATE INDEX CONCURRENTLY`?
39. Is transactional DDL uniformly portable across DBMSs?
40. Why can a mid-migration failure leave a partial schema?
41. How does forward-fix differ from `DOWN` migrations?
42. Why does app rollback not equal database rollback?
43. When is backup restoration required?
44. What do fresh-install migration tests verify?
45. What do upgrade-path migration tests verify?
46. Why do `create-drop` tests still pass when a migration file was forgotten?
47. Does H2 compatibility mode replace real PostgreSQL testing?
48. How does Testcontainers improve migration testing?
49. Where can Spring `@DataJpaTest` unintentionally replace your container `DataSource`?
50. Why must migrations complete before Hibernate `validate` runs?
51. Why test data integrity after migrations finish?
52. When should large tables be backfilled in batches?
53. What defines an idempotent backfill job?
54. Which DB objects fit repeatable migrations?
55. What risks arise if both schema generation and Flyway touch the same table?
56. Should runtime apps hold `DROP TABLE` privileges?
57. Which grants belong to the migration runner?
58. Which details belong in an environment fingerprint before running migrations?
59. Why can't migration history alone detect every drift incident?
60. How should multi-tenant schemas track migration versions?
61. In shared-DB architectures, who should own migrations?
62. How can syntactically valid SQL cause an outage?
63. Which metrics should be monitored during index builds and backfills?
64. Why doesn't SQL line count predict lock severity?
65. What sequence resolves a migration checksum mismatch?
66. Which edge cases belong in legacy upgrade test fixtures?
67. Should re-running a migration runner mutate existing data again?
68. How do schema validation success and business invariant integrity differ?
69. After rolling back an app, why keep expanded schema columns?
70. Design a zero-data-loss migration from V1 `Customer` to V3 `Customer` while supporting legacy writers.

---

## 78. Cheat Sheet

| Need | Suitable Tool / Strategy | Key Reminder |
|---|---|---|
| Clean DB for mapping tests | JPA/Hibernate `create`/`create-drop` | Ephemeral test DBs only |
| Export metadata DDL for review | JPA scripts generation | Never an upgrade migration |
| Leave schema untouched at runtime | `none` | External mechanism owns schema |
| Check mapping/schema on boot | Hibernate `validate` | Doesn't check every constraint |
| Evolve populated schemas | Flyway / Liquibase | Versions, history, checksums |
| Onboard legacy DB into history | Baseline | Survey live schema first |
| Add mandatory column safely | Expand → backfill → enforce | Handle old writers & `NULL`s |
| Zero-downtime rename/drop | Expand / dual-write / contract | Build compatibility matrix |
| Index huge tables | DBMS-specific online DDL | Mind locks & transactions |
| Transform huge datasets | Batched backfill + checkpoints | Throttle for replication lag |
| Verify greenfield migration history | Fresh-install integration test | Distinct from ORM `create-drop` |
| Verify upgrades on populated DBs | Upgrade-path integration test | Populate legacy fixtures |
| Verify real production SQL | Target DBMS / Testcontainers | H2 is not equivalent |
| Detect manual schema changes | Schema drift detection | History can hide manual edits |
| Previously applied scripts | Immutable versioned files | Author new forward versions |
| Mid-migration failure | Inspect DB state + recovery plan | DDL rollback varies by DBMS |
| Support app rollback | Backward-compatible schema | Don't drop columns prematurely |
| Recovery strategy | Roll-forward / backup / PITR | Test restores ahead of time |
| Safeguard production data | Least privilege + profile guards | Ban destructive auto-DDL |
| Certify correctness | Schema + constraints + data assertions | Booting cleanly isn't enough |
| Certify availability | Lock / timing / perf rehearsals | Syntax checks aren't enough |

### Final decision flowchart

```text
         Does the database hold data to preserve?
                  /                 \
                NO                  YES
                 |                   |
                 v                   v
       Disposable test DB       Production/staging/
                 |              shared persistent DB
                 v                   |
          Can use ORM                v
        create / create-drop    Versioned migration
                 |              Flyway / Liquibase
                 |                   |
                 v                   v
        Mapping/CRUD tests     Review + compatibility
                 |             + data migration
                 |                   |
                 v                   v
         Rebuild from zero      Apply pending steps
                 |                   |
                 v                   v
        Wiping test data OK     Validate schema/data
                 |                   |
                 +---------+---------+
                           |
                           v
               What should integration tests verify?
                 /                  \
                 v                  v
         Current model        Upgrading populated
         mappings cleanly     legacy schemas safely
                 |                  |
                 v                  v
        ORM schema test       Real migrations test
                 |                  |
                 +---------+--------+
                           |
                           v
             Production deployment gate
            backups / locks / approvals /
              health checks / monitoring
```

**Closing principle:** **Schema generation from JPA metadata** excels at rapidly spinning up clean structures—especially in disposable test databases. **Controlled schema migration** excels at evolving existing populated databases while preserving data, audit history, and multi-version compatibility. Hibernate `ddl-auto=create-drop` and `update` are not migration frameworks; `validate` is a supporting safeguard, not a schema-repair command; Flyway and Liquibase govern **versioned, checksummed state transitions**. A dependable JPA delivery pipeline pairs **mapping tests on ephemeral schemas** with **real migration upgrade tests from legacy states**, promoting changes to production only after reviewing data impact, version compatibility, lock profiles, backfills, backups, and incident recovery plans.
