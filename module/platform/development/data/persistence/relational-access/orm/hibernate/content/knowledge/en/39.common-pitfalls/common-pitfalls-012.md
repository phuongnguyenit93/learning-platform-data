# Using hbm2ddl update as the Entire Data Migration Process

## 1. Why Is hbm2ddl update Not a Migration Strategy?

Hibernate can inspect entity mappings and create or adjust parts of the database structure. Consequently, when a developer adds a field to an entity and sees the new column appear upon application startup, it is tempting to assume `hibernate.hbm2ddl.auto=update` solves database upgrades.

Example:

~~~java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    private String name;

    private String loyaltyLevel;
}
~~~

If the old schema lacks `loyalty_level`, Hibernate can detect the difference and ask the database to add the corresponding column. However, a schema change is only one piece of a data upgrade.

Suppose business logic requires:
- Adding `loyalty_level`.
- Setting `STANDARD` for all existing customers.
- Normalizing legacy values.
- Ensuring the column has no remaining `NULL`s.
- Creating an index to serve queries.
- Switching the application to read and write the new field.
- Dropping the old column once all instances have migrated.

A schema update operation does not know the full business intent of these steps. It cannot infer how to transform legacy data into the new model, verify data quality, coordinate multiple application versions, or plan rollbacks.

**Schema evolution and data migration are related yet distinct responsibilities.** Hibernate schema generation supports creating/adjusting schemas from mappings in certain scenarios; migration tools and release processes are responsible for controlled transitions of both schema and data.

This lesson belongs to the **Common Pitfalls** chapter in the *Data Persistence Relational Access ORM Hibernate* module. The focus is understanding why using `hbm2ddl update` as the entire data migration process introduces risk, and how to replace it with versioned, testable, operationally safe migrations.

### 1.1. Objectives

After this lesson, you will be able to:

1. Distinguish schema generation, schema validation, and data migration.
2. Understand the scope of `hibernate.hbm2ddl.auto=update` / `spring.jpa.hibernate.ddl-auto=update`.
3. Identify changes Hibernate cannot infer safely from entity mappings.
4. Design migrations for renames, backfills, type conversions, constraints, indexes, and cleanup.
5. Use Flyway or Liquibase as the source of truth for schema evolution.
6. Avoid multiple application instances mutating the schema concurrently on startup.
7. Apply expand-and-contract for multi-version and zero-downtime deployments.
8. Test migrations on real databases, manage rollback/recovery, and separate DDL privileges.
9. Determine when `validate`, `none`, and schema generation are appropriate.

## 2. Three Concepts to Keep Separate

### 2.1. Schema generation

Schema generation is the ORM generating DDL based on mapping metadata.

Mapping example:

~~~java
@Entity
@Table(name = "orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(nullable = false, length = 30)
    private String status;
}
~~~

Hibernate may infer a structure like:

~~~sql
CREATE TABLE orders (
    id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    PRIMARY KEY (id)
);
~~~

Actual DDL depends on dialect, identifier strategy, naming strategy, annotations, type mappings, and database.

Schema generation fits:
- Prototypes or small apps without critical data yet.
- Temporary schemas in integration tests.
- Controlled initial schema creation.
- Certain local/development workflows.

It does not produce a versioned migration history and does not know how to transform business data.

### 2.2. Schema validation

Validation checks whether mappings are compatible with the current schema to the extent Hibernate supports.

In Spring Boot:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
~~~

If an entity expects a column or type that the schema does not satisfy, application startup can fail. This is a useful signal for catching unapplied migrations or mapping/schema drift.

However, `validate` does not prove:
- All indexes and predicates are right.
- Triggers/functions exist and work.
- Legacy data was backfilled.
- Business constraints are properly enforced.
- Collations/permissions/partitioning are right.
- Query plans meet requirements.
- The migration can roll back.

Validation is a check layer, not a migration engine.

### 2.3. Data migration

Data migration transitions schemas and/or data from an old state to a new state according to a versioned plan.

For example, splitting a `full_name` field into `given_name` and `family_name`:
- Add two new columns.
- Split existing data according to business rules.
- Handle names that cannot be split unambiguously.
- Switch code reads/writes.
- Verify data.
- After a compatibility period, drop the old column.

A migration must describe **the target state, transformation logic, success criteria, and recovery plan**. An ORM mapping alone cannot express those decisions.

### 2.4. Quick Comparison

| Task | Purpose | Tool/method |
|---|---|---|
| Schema generation | Generate DDL from mappings | Hibernate schema tooling |
| Schema validation | Verify mapping/schema compatibility | Hibernate `validate`, startup checks |
| Schema migration | Versioned structural changes | Flyway/Liquibase/SQL migrations |
| Data migration | Transform existing data | SQL, migration code, controlled batch jobs |
| Deployment compatibility | Keep multiple app versions running together during transition | Expand-and-contract |
| Data verification | Prove transformation meets requirements | Counts, constraints, checksums, reconciliation |

## 3. What Do hbm2ddl.auto and ddl-auto Mean?

Hibernate uses the `hibernate.hbm2ddl.auto` property. Spring Boot exposes `spring.jpa.hibernate.ddl-auto` to configure Hibernate's schema management behavior.

Example:

~~~properties
spring.jpa.hibernate.ddl-auto=update
~~~

Common values:

| Value | General meaning | Typical usage |
|---|---|---|
| `none` | Do not ask Hibernate to manage schema | Production when a migration tool owns DDL |
| `validate` | Check schema against mappings | Production/staging after migrations |
| `update` | Attempt to adjust existing schema to match mappings | Controlled development/prototyping |
| `create` | Create new schema, potentially dropping existing schema objects per lifecycle | Tests/dev with disposable data |
| `create-drop` | Create schema on startup and drop when `SessionFactory` closes | Ephemeral test/dev |

Details and defaults depend on Hibernate version, JPA bootstrap mode, and Spring Boot configuration. Do not rely on implicit defaults; configure explicitly per environment.

### 3.1. What Does `update` Try to Do?

Broadly, Hibernate:
1. Reads mapping metadata.
2. Inspects current schema metadata via JDBC/database metadata.
3. Compares a subset of required structures.
4. Generates DDL to add/adjust objects supported by its schema tooling.
5. Sends DDL to the database per dialect.

This is not a business-authored migration plan. Hibernate lacks the context to know what business concept an old column represented, how stored values should transform, or what deployment sequence is required.

### 3.2. `update` Is Not a Change History

Hibernate schema update does not provide:
- Migration versions committed to the repository.
- Author and purpose of each change.
- Reviewable SQL before execution.
- Checksums to detect edited migrations.
- Run-once tracking and recorded execution.
- History of who/which release applied a migration.
- Rollback/compensation plans.
- Backfill progress and retry strategies.
- Coordination across multiple application instances.
- Business preconditions/postconditions.

A successful startup only indicates schema tooling finished what it attempted; it does not prove the entire data transition succeeded.

### 3.3. DDL Differs Across Databases

The same entity mapping can generate different DDL:
- PostgreSQL uses `BIGSERIAL`, identity, or sequences depending on mapping/version.
- MySQL uses `AUTO_INCREMENT`.
- SQL Server uses `IDENTITY`.
- Oracle uses identity/sequences by version and dialect.
- Booleans, timestamps, JSON, enums, and generated columns have differing semantics.

Hibernate Dialect helps emit suitable SQL for the provider/database, yet does not replace DBA/developer-designed database-specific migrations. Auto-generated DDL still needs evaluation in the target database context.

## 4. Why Can't Hibernate Transform Data Automatically?

Mappings describe how the application wants to read/write state. Mappings do not contain complete rules for converting business data from an old schema.

### 4.1. Adding a Column Does Not Mean Populating Valid Data

Old entity:

~~~java
@Entity
class Customer {
    @Id
    Long id;

    String name;
}
~~~

New entity:

~~~java
@Entity
class Customer {
    @Id
    Long id;

    String name;

    String status;
}
~~~

Schema update may add `status`. Yet 5 million existing rows will hold `NULL` unless there is a database default or a backfill migration.

The new application may:
- Throw errors when code assumes `status` is always populated.
- Return wrong results when filtering `status = 'ACTIVE'`.
- Fail to add a `NOT NULL` constraint.
- Create inconsistent data if only some code paths set the new field.

Hibernate does not know which default value is valid for each customer.

### 4.2. Column Renames Cannot Be Safely Inferred from Java Names

Old mapping:

~~~java
@Column(name = "customer_name")
private String name;
~~~

New mapping:

~~~java
@Column(name = "display_name")
private String displayName;
~~~

Hibernate sees `customer_name` is no longer mapped and `display_name` does not exist yet. If schema tooling creates the new column, existing data stays in `customer_name`.

Both columns may coexist:
- `customer_name` holds historical data.
- `display_name` is empty.
- The new application reads only `display_name`.
- Users perceive their data as lost.

Renaming is a **preserve-and-transfer data** operation requiring an explicit migration.

### 4.3. One Field Can Be Split into Multiple Fields

For example, splitting `address`:

~~~text
"12 Nguyen Hue, District 1, Ho Chi Minh City"
~~~

into:
- `street`
- `district`
- `city`

Hibernate does not know delimiters, how to handle incomplete addresses, abbreviations, malformed values, or international formats. You need parsers/business rules, review of rows that fail automated parsing, and possibly manual remediation.

### 4.4. Multiple Fields Can Be Merged into One

Combining `first_name` and `last_name` into `display_name` also requires rules:
- Where do middle names go?
- Is whitespace preserved?
- What about users with single-word names?
- What about differing locales/scripts?
- Was the new column already edited by users?

DDL cannot answer these questions.

### 4.5. Semantic Changes Are Not Just SQL Type Changes

Changing `status VARCHAR(20)` to an enum or `amount` from floating point to decimal may require:
- Mapping legacy values.
- Financial rounding/scaling rules.
- Handling unknown enum values.
- Checking out-of-range values.
- Handling `NULL`s.
- Checking length overflows.
- Maintaining compatibility with older application instances.

Schema tooling cannot decide those rules on its own.

## 5. Update Scenarios Prone to Corrupting or Losing Data

### 5.1. Field/Column Rename

When a new mapping renames a column, Hibernate may create a new column without knowing it is a rename needing data copy. The old column may linger, holding data no longer read by the application.

Migrations must run the DB-appropriate rename or add-copy-verify-drop sequence per deployment strategy.

### 5.2. Dropping Columns

Removing a field from an entity does not mean data in the old column may be deleted. It might still be:
- Used by an older running application version.
- Read by reports/ETL pipelines.
- Referenced by triggers or views.
- Required for retention/auditing.
- Needed as a source for a later backfill.

Do not assume `update` cleans up unmapped objects, nor rely on it not cleaning them up as a retention strategy.

### 5.3. Changing Types or Lengths

Examples:
- `VARCHAR(255)` to `VARCHAR(80)`.
- `BIGINT` to `INTEGER`.
- `TIMESTAMP` to `DATE`.
- `DOUBLE` to `DECIMAL(19,2)`.

These changes can:
- Require casting/rewriting the entire table.
- Fail if existing data exceeds limits.
- Lose precision/time components.
- Alter query/index behavior.
- Lock the table for extended periods.
- Generate heavy transaction logs/disk usage.

Do not let automatic schema updates make type conversion decisions on critical data.

### 5.4. Adding NOT NULL

Entity:

~~~java
@Column(nullable = false)
private String status;
~~~

If the database already has rows with `status IS NULL`, adding `NOT NULL` can fail. If a DDL tool inserts a default, that default may be wrong for some rows or incompatible with currently running app versions.

A safer sequence is usually:
1. Add the nullable column.
2. Deploy code capable of reading both old/new states.
3. Backfill data.
4. Verify no `NULL`/invalid rows remain.
5. Enforce `NOT NULL` in a separate migration.

### 5.5. Adding UNIQUE Constraints

Mapping:

~~~java
@Column(unique = true)
private String externalCode;
~~~

If legacy data contains duplicates, unique constraint creation fails. If the business key needs normalization or tenant scoping, a simple annotation can even express the wrong uniqueness rule.

You must:
- Identify duplicate rows.
- Choose the valid owner.
- Remediate data.
- Create the database index/constraint.
- Test concurrency.
- Map constraint violations in the application.

### 5.6. Foreign Key and Relationship Changes

Adding `@ManyToOne`/`@JoinColumn` can generate column/FK DDL, yet cannot figure out:
- FK values for existing rows.
- How to handle orphan records.
- How to merge duplicate parent records.
- Appropriate referential actions.
- Whether to validate all existing data immediately or use staged constraints.

Those decisions require migrations and data cleanup.

### 5.7. Indexes and Performance

Entity mappings can describe certain indexes/unique constraints, yet adding an index on a large table requires considering:
- DDL locking.
- Online/concurrent index build support.
- Disk/temporary space.
- Replication lag.
- Write amplification.
- Query workload.
- Rollback/drop cost.

Application startup should not unexpectedly kick off heavy index builds under production traffic. Use deliberate migrations with scheduling and monitoring.

### 5.8. Sequences, Identities, and Generated Columns

Changing identifier strategies or generated columns can impact:
- Existing sequence values.
- Identity values and next generated keys.
- Default expressions.
- Trigger-generated IDs.
- Hibernate identifier generator expectations.
- Multi-writer/replication behavior.

Database object state must stay aligned with Hibernate mappings; do not assume schema update reconciles all generator metadata.

### 5.9. Naming Strategies and Mapping Refactors

Changing implicit naming strategies, entity/property names, or table naming can make Hibernate expect a different column/table name from the existing schema. A seemingly internal Java refactor can cause the DDL generator to create new objects.

For production schemas, map table/column names explicitly or keep naming strategies and migrations tightly tracked in version control.

## 6. Why Is Running `update` at Application Startup Dangerous?

### 10.1. Multiple Instances May Mutate the Schema Simultaneously

A production deployment usually runs multiple replicas. If every instance starts Hibernate with schema update:
- Instance A inspects schema metadata.
- Instance B inspects schema metadata nearly simultaneously.
- Both decide to create the column/index.
- DDL statements collide or one instance fails.
- Startup readiness becomes inconsistent.
- One instance may serve traffic while another alters the schema.

Outcomes depend on database DDL semantics, locking, and how schema tooling detects objects. Never treat Hibernate schema update as a distributed migration coordinator.

### 10.2. DDL Commits Differently from DML

Many databases have implicit commits or transactional limits for certain DDL operations. For instance, `ALTER TABLE`, index creation, and constraint changes behave differently across PostgreSQL, MySQL, SQL Server, and Oracle.

Never assume:
- A migration of 5 DDL statements always rolls back atomically.
- DDL runs in the same transaction as backfill DML.
- If app startup fails, the schema automatically reverts to its prior state.
- Database locks release immediately when an app process is killed.

Read your target database's transaction/DDL rules and design recovery accordingly.

### 10.3. Schema Update Can Bottleneck Startup

On large schemas, metadata inspection or DDL operations can take significant time. If every replica runs them:
- Rolling deployments slow down.
- Readiness probes time out/fail.
- Autoscalers spawn extra instances, repeating schema checks.
- DDL locks disrupt live traffic.
- Long migrations cause deployment timeouts.

Migrations should run in an intentional stage before new application instances receive traffic.

### 10.4. Migration Tools Also Need Clear Lifecycles

Flyway/Liquibase version and track migrations, yet running migrations from every application instance still warrants thought. Many deployments choose:
1. A dedicated migration job/step runs first.
2. The job reports clear success/failure.
3. Application deployment proceeds only after migration succeeds.
4. App startup uses `validate` or `none`.

Spring Boot can auto-run migrations when the application context starts. That is convenient for small apps, yet with multi-replica production or heavy migrations, isolating migrations as a deployment job is easier to control.

### 10.5. Migration Locks Do Not Replace Deployment Planning

Migration tools include history tracking and concurrency/locking per tool/database. However, they do not solve:
- Whether the old app remains compatible with the new schema.
- Whether two different migrations can deploy simultaneously.
- Whether data backfill is safe while the app continues writing.
- Whether DDL locks will cause an outage.
- Whether rolling back the application remains compatible with the schema.

An orchestration/deployment plan is needed around the migration tool.

## 7. Database Privileges: Application Runtime Should Not Hold Blanket DDL Rights

### 11.1. Separate Migration Principals and Application Principals

A safer design typically separates:
- **Migration principal:** granted rights to create/alter tables, indexes, sequences, and constraints per migration policy.
- **Application principal:** granted only privileges needed to `SELECT`/`INSERT`/`UPDATE`/`DELETE` on the prepared schema.

Conceptual PostgreSQL example:

~~~sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_runtime;
~~~

The migration role is granted appropriate DDL rights per database ownership/`CREATE`/`ALTER` policy. Exact grant commands depend on owners, schemas, sequences, functions, and database policies. This example only illustrates separation of duties.

### 11.2. Why Separate Privileges?

If the application account holds broad DDL rights:
- Misconfiguration or a compromised app can alter the schema.
- `ddl-auto=update` could accidentally run in production.
- Any app instance has the ability to modify table structures.
- Auditing who made schema changes and from which release gets harder.

A separate migration job can use short-lived/scoped credentials that expire once migration finishes.

### 11.3. Schema Drift Must Be Detected, Not Silently Patched

If application startup detects a mapping mismatch against the schema:
- `validate` can fail and force the deployment to address it.
- The migration pipeline must apply the right version.
- Manual DBA changes must be captured back into migration history/source control.
- Do not turn on `update` to hide drift.

Schema drift is a signal to investigate: a missing migration, an unrecorded hotfix, a misversioned environment, or mappings edited outside process.

## 8. Hibernate/Spring Boot Configuration for Production

### 12.1. Use a Migration Tool, Then Validate

Spring Boot example:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
~~~

Flyway owns schema changes; Hibernate validates mappings/schema within its supported checks on startup.

If the project uses Liquibase:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.liquibase.enabled=true
~~~

Enable only the migration tool actually used. Do not enable both Flyway and Liquibase against the same schema without a clear ownership boundary.

### 12.2. When to Use `none`?

You can use:

~~~properties
spring.jpa.hibernate.ddl-auto=none
~~~

when the migration/DBA pipeline is the schema authority and the team does not want Hibernate running schema validation on startup. In that case, include another schema compatibility check in the deployment pipeline.

`none` does not mean the schema is right; it only means Hibernate does not manage or validate the schema via that property.

### 12.3. Separate Development and Production Profiles

Illustrative configuration:

`application-dev.properties`:

~~~properties
spring.jpa.hibernate.ddl-auto=update
~~~

`application-prod.properties`:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
~~~

This is only a profile illustration. For projects with meaningful local data, development should also run migrations to avoid drift. `update` can be handy for quick prototypes, yet should not become the team's sole schema creation mechanism.

### 12.4. Do Not Let Defaults Depend on Embedded Databases

Spring Boot may pick different default `ddl-auto` settings depending on embedded DBs and datasource setup. Set the property explicitly per profile to prevent:
- Tests accidentally running `create-drop`.
- Production inadvertently adopting an unexpected default.
- Local developer schemas drifting away from migrations.

### 12.5. Hibernate Validation Does Not Replace Migration Verification

`validate` does not guarantee all database objects. The migration pipeline still must:
- Confirm schema version.
- Check required indexes/constraints.
- Verify backfill completeness.
- Verify permissions.
- Run repository/integration tests.
- Monitor query plans after major changes.

## 9. Using a Migration Tool as the Source of Truth

Migration tools manage database changes as versioned artifacts stored in source control and applied in order.

Two common options:
- **Flyway:** migrations are typically SQL scripts or Java migrations, applied by version and recorded in a schema history table.
- **Liquibase:** changesets can be written in XML, YAML, JSON, or SQL, tracked via changelog metadata.

Both tell the team which version the database is on and which changes were applied. The tool does not decide business transformations on its own; developers still must author correct migrations.

### 6.1. Example Flyway Layout

~~~text
src/main/resources/db/migration/
  V1__create_customers.sql
  V2__add_loyalty_level.sql
  V3__backfill_loyalty_level.sql
  V4__require_loyalty_level.sql
~~~

Migration files are versioned. When the app starts or the pipeline runs a migration command, Flyway compares migration files against the schema history table and runs unapplied versions per Flyway rules.

A migration already applied in a shared environment should not be edited in place. If the outcome needs changing, create a new migration so history stays explainable and reproducible.

### 6.2. Adding a Column via Migration

`V2__add_loyalty_level.sql`:

~~~sql
ALTER TABLE customers
ADD COLUMN loyalty_level VARCHAR(20);
~~~

Leaving the column nullable initially allows existing rows and older application code to keep working in the first phase. This step changes only the schema, without backfilling yet.

### 6.3. Backfilling Data

`V3__backfill_loyalty_level.sql`:

~~~sql
UPDATE customers
SET loyalty_level = 'STANDARD'
WHERE loyalty_level IS NULL;
~~~

This is a simple example where a single default applies to every customer. Real cases may require mapping from legacy fields, joining other tables, or complex business rules.

On large tables, a full-table `UPDATE` can:
- Hold locks and transactions for a long time.
- Generate massive WAL/transaction log volume.
- Increase replication lag.
- Create dead tuples/bloat or undo pressure.
- Spike disk usage.
- Hurt application latency.

In such cases, use bounded batch backfills by primary key with checkpoints/progress, retries, and metrics rather than one giant transaction.

### 6.4. Enforcing Constraints After Backfill

Once verified that no `NULL`s remain:

~~~sql
ALTER TABLE customers
ALTER COLUMN loyalty_level SET NOT NULL;
~~~

The syntax above is PostgreSQL. MySQL/SQL Server/Oracle have different syntax and locking behavior. Write migrations for the target dialect/database and test on the production engine version.

### 6.5. Adding Indexes in Migrations

PostgreSQL example:

~~~sql
CREATE INDEX ix_customers_loyalty_level
ON customers (loyalty_level);
~~~

On large tables, PostgreSQL supports `CREATE INDEX CONCURRENTLY` to reduce write blocking, though this statement has transaction restrictions and cannot run inside a regular transaction block. A Flyway migration containing it requires appropriate transaction configuration per version/tool; Liquibase likewise requires corresponding execution settings.

Do not apply `CONCURRENTLY` blindly to other databases; each engine has its own online index build syntax/limitations.

## 10. Example of a Data-Preserving Column Rename

Suppose the legacy schema has `customers.customer_name`, and the new model wants `display_name`.

### 7.1. Direct Rename

For small systems with a maintenance window and no older app version running concurrently, a migration can rename the column at the DB level:

~~~sql
ALTER TABLE customers
RENAME COLUMN customer_name TO display_name;
~~~

The syntax above is a PostgreSQL example. Then the entity mapping changes to:

~~~java
@Column(name = "display_name")
private String displayName;
~~~

This preserves data, yet older application versions may break after the rename. It is safe only when a deployment/maintenance window guarantees no consumer still reads the old name.

### 7.2. Expand-and-Contract for Multi-Version Deployments

For applications that must stay available during deployment, proceed in multiple steps:

**Expand**
1. Add the new `display_name` column while keeping the old column.
2. Deploy an application version compatible with both columns.
3. Dual-write or synchronize via a designed sync strategy.
4. Backfill old data into the new column.
5. Verify both columns match consistently.

**Switch**
6. Switch reads to `display_name`.
7. Monitor errors and compare data.
8. Wait until all old instances, jobs, ETL, and consumers stop reading/writing the old column.

**Contract**
9. Stop dual-writing.
10. Drop `customer_name` in a separate migration once confirmed no dependencies remain.

Diagram:

~~~text
Schema v1:
  customer_name
       |
       | add nullable display_name
       v
Expanded schema:
  customer_name + display_name
       |
       | compatible app dual-write
       | backfill + verify
       v
Switch reads to display_name
       |
       | old app/jobs no longer depend on customer_name
       v
Contract schema:
  display_name only
~~~

### 7.3. Why Maintain Compatibility Between Steps?

During a rolling deployment, all of these can run concurrently:
- Instance A running the old app version.
- Instance B running the new version.
- A background worker not yet restarted.
- A scheduled job using old queries.
- An ETL/BI consumer reading the schema directly.

If a migration drops/renames a column the moment the new version boots, old instances can fail. Expand-and-contract creates a compatibility window so components transition gradually.

### 7.4. Dual-Write Has Its Own Risks

When writing both old and new columns:
- The two values can diverge if a code path misses one.
- A write can partially succeed if spanning two systems outside one transaction.
- Background jobs may write only to the old column.
- Sync triggers can cause recursion or write amplification.
- Concurrent updates need a single source of truth and conflict rules.

Choose a clear synchronization strategy—such as application dual-write inside the same DB transaction, thoroughly tested database triggers, or outbox/CDC for distributed systems. Never let two columns act as independent sources of truth.

## 11. Large Backfills: Do Not Default to One Giant UPDATE

### 8.1. When Is a Simple SQL Backfill Sufficient?

A single SQL migration may fit when:
- The table is small.
- Lock/transaction duration is minimal.
- Transformation rules are simple.
- A maintenance window is available.
- The database has sufficient disk/log capacity.
- It can re-run safely or has clear failure handling.

Example:

~~~sql
UPDATE customers
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

### 8.2. Batch Backfills by Key Range

On large tables, process in chunks. PostgreSQL example using a CTE to bound each batch:

~~~sql
WITH batch AS (
    SELECT id
    FROM customers
    WHERE loyalty_level IS NULL
    ORDER BY id
    LIMIT 1000
)
UPDATE customers c
SET loyalty_level = 'STANDARD'
FROM batch
WHERE c.id = batch.id;
~~~

Loop until no matching rows remain. Loop orchestration can live in a dedicated migration runner or operational job, depending on data volume and runtime.

Include:
- Checkpoints or progress queries.
- Bounded batch sizes and commit boundaries.
- Bounded retries.
- Metrics for rows processed/failed/duration.
- Idempotent predicates so reruns do not overwrite user-updated data.
- Throttling to protect the primary database.
- Pause/resume rules when latency or replication lag spikes.

### 8.3. Avoid Overwriting Newer Data

Suppose the application has already started writing `loyalty_level` for new customers. Backfill must not overwrite existing values:

~~~sql
UPDATE customers
SET loyalty_level = 'STANDARD'
WHERE loyalty_level IS NULL;
~~~

The `IS NULL` predicate ensures the example fills only rows lacking values. If backfill derives from an old column, add version/timestamp or source-state checks so concurrent user edits are not overwritten.

### 8.4. Separate Schema Migrations from Data Backfills When Needed

One organizational pattern:
- Flyway/Liquibase adds columns and small structures.
- A separate batch job backfills millions of rows.
- The job records checkpoints/progress.
- A verification query proves completion.
- A subsequent migration enforces constraints/drops old columns.

Do not force a single migration transaction to rewrite billions of rows. Migration history can track schema steps; job state can use its own tracking table.

### 8.5. Idempotency and Retries

A solid backfill can re-run without corrupting data:
- Processes only unconverted rows.
- Tracks progress via a stable key.
- Creates no duplicate side effects.
- Resumes cleanly after process crashes.
- Uses bounded transaction limits.
- Flags unconvertible rows into an error/review queue.

If a step is non-idempotent, persist enough state to know which steps completed before retrying.

## 12. Liquibase Changesets and Preconditions

Liquibase describes migrations as changesets. Simple XML example:

~~~xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-4.27.xsd">

    <changeSet id="2026-01-add-loyalty-level" author="team">
        <addColumn tableName="customers">
            <column name="loyalty_level" type="varchar(20)"/>
        </addColumn>
    </changeSet>

    <changeSet id="2026-02-backfill-loyalty-level" author="team">
        <sql>
            UPDATE customers
            SET loyalty_level = 'STANDARD'
            WHERE loyalty_level IS NULL
        </sql>
    </changeSet>
</databaseChangeLog>
~~~

This is an illustrative example; schema location, Liquibase version, DB support, and syntax must match actual dependencies.

### 9.1. Preconditions

Liquibase preconditions can check:
- Whether tables/columns exist.
- Whether the DBMS matches.
- Whether a query returns an expected result.
- That a migration runs only when schema/data is in the expected state.

Preconditions help catch drifted environments before running a changeset. They do not replace data quality checks or rollback planning.

### 9.2. Checksums and Changeset History

Liquibase stores changeset metadata/checksums. Editing an already-applied changeset triggers a checksum mismatch error on update. Flyway likewise tracks versions/checksums for versioned migrations.

This is a major advantage over letting the ORM compare mappings at every startup: migration history records **the sequence of transitions applied**, not merely what the schema looks like right now.

### 9.3. Rollback Does Not Automatically Mean Data Recovery

Some changesets can roll back automatically; complex SQL/data transformations usually require custom rollback scripts or compensating migrations.

For example, after splitting `full_name` into `given_name`/`family_name`, dropping the old data and then discovering a parser bug may leave you unable to reconstruct the original. Keeping source columns or backups/retention during transition periods may be necessary.

## 13. Safe Schema Release Process

A release involving database changes should follow a reviewable sequence:

~~~text
Developer changes entity + migration
                 |
                 v
Review SQL / data transformation / compatibility
                 |
                 v
Test on clean target DB version
                 |
                 v
Test upgrade from previous schema + representative data
                 |
                 v
Backup / recovery readiness
                 |
                 v
Run migration job once
                 |
                 v
Verify schema + data postconditions
                 |
                 v
Deploy compatible application version
                 |
                 v
Observe errors, locks, latency, replication
                 |
                 v
Contract old schema only after all consumers switch
~~~

### 13.1. Review Migrations Like Code

Reviewers should verify:
- Which objects does the migration change?
- Does it drop/truncate/rewrite data?
- Could it run slowly or lock tables?
- Does it depend on a specific DB version or extension?
- Can it be retried?
- Is there a rollback/compensation plan?
- Do old and new app versions coexist safely?
- Are preconditions/postconditions defined?
- Is a maintenance window or online DDL required?

SQL migrations are production code. They need code review, tests, and an operational plan.

### 13.2. Test from Multiple Starting States

Run migrations at least against:
- An empty database, applying all migrations.
- A snapshot of the prior schema version.
- Datasets containing `NULL`s, duplicates, and edge cases.
- Representative data volumes if DDL/backfill is heavy.
- Schemas that experienced hotfixes/manual drift if that has occurred in the environment.

Testing only from an empty database does not prove upgrading from legacy production data works.

### 13.3. Preconditions and Postconditions

Example preconditions:
- No duplicate active emails before creating a unique index.
- All source values belong to known domains.
- The old column exists.
- The prior migration version has been applied.

Example postconditions:
- No `NULL`s remain in mandatory fields.
- No orphan foreign keys exist.
- All rows have normalized keys.
- Indexes/constraints exist.
- Before/after row counts match transformation expectations.

These can be implemented as SQL assertions in the pipeline or a dedicated verification job.

### 13.4. Backups Do Not Replace Migration Tests

Backups aid recovery after a failed migration, yet restoring can be slow and lose writes made after the snapshot. Before risky migrations:
- Verify the latest backup.
- Test restoring in an appropriate environment.
- Know recovery point/recovery time objectives.
- Prepare a plan if rollback is infeasible.
- Consider forward-fixes or compensating migrations.

## 14. Rollback, Forward-Fix, and Migration History

### 14.1. Not Every Migration Has a Simple Rollback

Examples:
- Adding a nullable column: can be dropped if no app depends on it and no new data needs keeping.
- Renaming a column: can be renamed back if no new conflicting writes happened.
- Backfill: safe to roll back only if old values were preserved and converted rows are identifiable.
- Dropping an old column: data is lost without backup/copy.
- Merging records: usually cannot be split back apart accurately.
- Precision-losing type conversions: lost precision cannot be recovered.

Therefore, rollback plans must be designed alongside the migration rather than improvised during an incident.

### 14.2. Forward-Fix

In production, many issues are fixed via a new migration:
- Migration V12 created the column properly yet mis-backfilled a subset.
- V13 corrects the data from the source of truth.
- V14 adds the constraint after verification.

Forward-fixes keep migration history append-only rather than pretending an applied migration never ran.

### 14.3. Do Not Edit Already-Applied Migrations

Flyway versioned migrations and Liquibase changesets track checksums/history. Modifying an already-executed file can:
- Cause checksum mismatches.
- Make old and new environments diverge.
- Prevent others from reproducing the production schema.
- Break the audit trail.

Create a new migration instead. Tool commands like `repair` or checksum overrides should only be used per specific operational runbooks, never to mask edited migration files.

### 14.4. Application Rollback Differs from Database Rollback

If a new application deployment fails:
- The app can roll back to the previous version.
- The new schema must remain compatible with the old version.
- If the migration already dropped/renamed an old column, app rollback may fail to start.
- Data written by the new version may be unrepresentable in the old schema/app.

Expand-and-contract preserves backward compatibility during deployment so app rollbacks stay easy. Destructive contract steps should ship only after the rollback window closes and via a separate decision.

## 15. Multi-Tenant and Multiple Schemas/Databases

A Hibernate application might use:
- Single database, tenant discriminator column.
- Schema per tenant.
- Database per tenant.
- Multiple databases per region/customer.

You cannot assume migrating one schema suffices.

Determine:
- How many tenant schemas/databases must migrations run on?
- Do newly provisioned tenants receive the latest schema version?
- How is a single failed tenant migration handled?
- Is concurrency throttled to avoid overloading the DB?
- Where does the schema history table live?
- Are some tenants long-offline with lagging schema versions?
- Could the application route a tenant to an un-upgraded schema?

A migration orchestration service/job may need to track per-tenant status, retries, rate limits, and progress reporting. Hibernate `update` running when the first tenant boots is not a fleet-wide schema rollout mechanism.

## 16. Testing Migrations Against a Real Database

### 16.1. Testcontainers with the Production DB Engine

If production runs PostgreSQL, test migrations on a PostgreSQL container of the matching major/minor version. If using MySQL, use a matching MySQL container.

Objectives:
- Verify actual DDL syntax.
- Verify `NULL`/collation/index semantics.
- Verify lock/transaction behavior where needed.
- Run Flyway/Liquibase migrations from a clean schema.
- Upgrade from the prior schema version with legacy data fixtures.
- Assert data after backfill.

### 16.2. Testing from an Empty Database

A migration pipeline test:
1. Start a clean database container.
2. Execute all migrations from the beginning.
3. Verify migration history.
4. Boot Hibernate with `ddl-auto=validate`.
5. Run repository smoke tests.
6. Verify critical constraints/indexes.

This proves a brand-new environment can be built cleanly from source-controlled migrations.

### 16.3. Testing Upgrades from an Old Schema

Create schema version N with fixtures representing realistic data:
- Rows with `NULL`.
- Legacy enum values.
- Duplicates.
- Boundary values.
- Orphan references if history allowed them.
- Long strings/extreme numeric ranges.
- Timestamps/timezones.

Then apply migrations N+1..latest and verify:
- Were existing rows preserved?
- Were values converted accurately?
- Were invalid rows handled/recorded?
- Can constraints be enforced?
- Do app mappings work?

### 16.4. Testing Idempotency and Retries

Versioned migrations are typically tracked by tools to run once; not every script should be re-run arbitrarily. However, batch backfill/operational jobs must be retry-safe.

Test:
- Run the batch initially.
- Kill/simulate a failure partway through.
- Resume.
- Re-run after completion.
- Confirm no newer data is overwritten and no duplicate side effects occur.

### 16.5. Testing DDL Concurrency When Needed

If production performs online migrations or migration coordination, use a real DB with multiple connections to verify:
- DDL lock behavior.
- How ongoing queries/writes interact with the migration.
- Whether the migration job acquires exclusive/schema locks properly.
- Whether app startup during migration fails cleanly or serves safely.
- Timeout/retry semantics.

Do not use unit tests mocking `JdbcTemplate` to claim DDL concurrency is safe.

## 17. Common Misconceptions

### 17.1. "Application startup succeeded, so the database migrated properly"

False. Hibernate `update` may complete the DDL it recognizes, yet knows nothing about business backfills, data validation, rename semantics, old-instance compatibility, or postconditions. A booted application context is not proof that data transitioned cleanly.

### 17.2. "Hibernate sees the new field, so it will populate values for old rows"

Mappings carry no backfill rules. New columns may stay `NULL` or take a database default, yet defaults must be designed and applied explicitly. Correct values may depend on customer/order state, transaction history, or related tables.

### 17.3. "Deleting a field from the entity drops the old column"

Do not rely on this assumption. Schema update is not a complete or safe database cleanup tool. Even if a tool can drop objects in some mode, dropping a production column must be an explicit migration decision because data and other consumers may still depend on it.

### 17.4. "`@Column(nullable=false)` will backfill NULLs before adding the constraint"

The annotation expresses a mapping/DDL expectation. It does not supply business values for existing rows. Migrations must populate and verify data before enforcing `NOT NULL`.

### 17.5. "Adding `@Index` means production indexes are created safely"

Mapping annotations can declare indexes for schema generation, yet express nothing about online build strategies, lock budgets, concurrent index creation, progress monitoring, or rollbacks. Large indexes need dedicated migrations.

### 17.6. "Running update on every instance keeps databases in sync"

Multiple instances may inspect/execute DDL simultaneously without a reviewed versioned migration sequence. Schema drift should be caught via migration history/validation, not silently patched on every boot.

### 17.7. "Using `validate` means the migration is right"

Validation checks only the schema mappings Hibernate supports. It does not confirm backfilled data, partial index predicates, triggers, stored procedures, grants, partitioning, or performance. Postcondition tests and DB-specific assertions are still needed.

### 17.8. "Flyway/Liquibase makes every migration safe automatically"

Migration tools manage execution/history. Authors still must design:
- How long DDL locks.
- Whether data conversions are right.
- Whether scripts are retry-safe.
- Whether old/new app versions are compatible.
- How rollback/compensation works.
- When backfills run and verify.

Tools do not replace database engineering.

## 18. Reference Configuration and Workflow Example

### 18.1. Dependencies and Configuration

In a Spring Boot project, use Boot's dependency management or a compatible BOM to manage Flyway/Liquibase and JDBC drivers. Example Flyway dependency in Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")
}
~~~

Exact starter/module artifacts depend on Spring Boot version; in some versions/module setups, dependencies include `flyway-core` alongside the required database-specific module. Follow your project's dependency catalog/BOM and release-train docs rather than copying versions arbitrarily.

Production properties:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
~~~

If migrations run via an independent deployment job and the app simply connects to the prepared schema:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=false
~~~

Disable auto-run in the application only when the pipeline has a guaranteed prior migration stage. Otherwise, application startup will fail validation or runtime queries will fail on missing schema.

### 18.2. Separating the Migration Job from the Runtime Application

A pipeline can be structured as:

~~~text
Build application artifact
       |
       v
Build/test migration bundle
       |
       v
Start ephemeral target database
       |
       v
Apply migrations + verify
       |
       v
Test application against migrated schema
       |
       v
Deploy migration job to target environment
       |
       v
Wait for migration success
       |
       v
Deploy application replicas
~~~

Separating the migration job helps:
- Execute strictly once per deployment orchestration.
- Use dedicated DDL credentials.
- Produce isolated logs and exit status.
- Avoid all replicas running schema changes simultaneously.
- Ensure migrations finish before app readiness begins.

### 18.3. When Is Running Flyway at App Startup Still Reasonable?

For a small application with a single instance, brief migrations, and verified DB DDL behavior, auto-running on startup can be simple and appropriate.

When a system has multiple replicas, heavy migrations, a tenant fleet, or zero-downtime requirements, an independent migration job is usually easier to orchestrate. This is a deployment architecture choice, not an absolute rule for all apps.

### 18.4. Checking Schema Version at App Startup

You can inspect the migration history table or use an appropriate health/deployment check to confirm schema version satisfies application version. Do not check only whether one column exists; an app release may require multiple migrations and completed data backfills.

If an app version requires minimum schema version N:
- The deployment pipeline ensures migration N succeeded.
- Startup validation checks mappings.
- Health/readiness rejects traffic when schema is incompatible.
- Operational dashboards report current migration version.

## 19. Troubleshooting When Using hbm2ddl update

| Symptom | Likely cause | Fix |
|---|---|---|
| New field has a column yet values are `NULL` | Schema update only added the column | Write backfill migration and verify |
| Renamed Java field yet old data vanished from UI | New column created while old column kept data | Rename/copy migration; check old/new mappings |
| New app fails due to `NOT NULL` | Legacy rows still hold `NULL` | Add nullable, backfill, verify, enforce constraint |
| Unique index creation fails | Existing duplicates or wrong key semantics | Remediate duplicates, define normalized/tenant key |
| One replica boots while another fails | Concurrent DDL/startup race or timing | Run migration once prior to app rollout |
| Production startup hangs | DDL lock, metadata inspection, or table rewrite | Check DB locks/DDL duration; migration job and online DDL |
| Local schema differs from production | Each environment ran `update` from different mappings | Use versioned migrations and schema history |
| Field removed yet column remains | `update` is not a cleanup migration | Write drop migration after confirming consumers |
| Old column dropped manually, old app version fails | Contracted before old consumers stopped | Expand-and-contract, preserve compatibility |
| Backfill runs too slowly | Full-table `UPDATE`/huge transaction | Batch by key, throttle, checkpoint |
| Migration fails mid-DDL | Database DDL transaction semantics | Inspect actual state, recovery/forward-fix |
| Flyway checksum mismatch | Applied migration was edited | Restore original file or add new migration; use repair per runbook |
| Liquibase checksum mismatch | Executed changeset changed | Create new changeset; clear/override only per policy |
| Hibernate `validate` passes yet queries fail | Validation does not cover all DB objects/data | Test constraints, indexes, functions, and postconditions |
| Hibernate `validate` fails after migration | Mapping/schema mismatch or missing migration | Compare column/type/nullability, migration history |
| Index build hurts traffic | Improper DDL locking/online build strategy | Use DB-specific online strategy, scheduling, and monitoring |
| Old app rollback fails to run | Migration already contracted/dropped required column | Keep schema backward-compatible through rollback window |
| One tenant works, another fails | Tenant schemas/versions/data differ | Track migrations per tenant with controlled retries |
| App runtime cannot create sequence/table | Runtime account lacks DDL privileges | Separate migration principal and application principal |
| Hibernate auto-creates schema in tests | `ddl-auto` create/update or embedded DB default | Configure explicit test profile and run migrations |
| Migration passes H2 yet fails PostgreSQL | Dialect/DDL semantics differ | Testcontainers with production DB engine |
| Migration job passes yet app fails | Backfill/postconditions or mappings untested | Run app smoke tests against migrated schema |
| Startup passes yet data is wrong | Missing business data verification | Reconciliation queries and data quality assertions |

## 20. Practice Exercises

### Exercise 1 — Adding a column

An entity adds `status`, and Hibernate `update` creates the column.

**Question:** Do existing rows automatically receive `ACTIVE`?

**Answer:** No. An explicitly designed default/backfill is required; mappings do not infer per-row business values.

### Exercise 2 — Renaming a field

Renaming `customer_name` to `display_name`.

**Question:** Why isn't changing only the property/column name enough?

**Answer:** The database may create a new column while data stays in the old column. A rename or add-copy-verify migration is needed.

### Exercise 3 — Adding NOT NULL

A table has 1 million rows, and the new column is currently `NULL`.

**Question:** Can `NOT NULL` be enforced immediately?

**Answer:** Not before backfilling and verifying zero `NULL`s remain. Use expand, backfill, verify, and contract steps.

### Exercise 4 — Unique constraint

An email appears in three historical rows, two of which are active.

**Question:** Will adding a unique index succeed?

**Answer:** No if the index covers both active duplicates. Remediation and defining uniqueness predicates/scope are needed.

### Exercise 5 — Removing a field

An entity removes `legacyCode`.

**Question:** Should you rely on `hbm2ddl update` to drop the column?

**Answer:** No. Dropping a column requires its own migration after verifying old apps, ETL, reports, and audits no longer depend on it.

### Exercise 6 — Type narrowing

Changing `VARCHAR(255)` to `VARCHAR(80)`.

**Question:** Primary risk?

**Answer:** Rows longer than 80 characters can cause DDL failures or truncation depending on DB/operation. Measure data, remediate, and test the migration.

### Exercise 7 — Default backfill

All new customers have loyalty level `STANDARD`, yet VIP customers must remain `VIP`.

**Question:** Is a single `UPDATE` setting all rows to `STANDARD` right?

**Answer:** No. Backfills must consult business state/source-of-truth; populate only rows lacking values or map conditionally.

### Exercise 8 — Multi-replica startup

A deployment has 8 application instances all enabling `update`.

**Question:** Why is this dangerous?

**Answer:** Multiple instances may inspect and emit DDL concurrently, causing races/locks/startup inconsistency. Run a coordinated migration job before rollout.

### Exercise 9 — DDL rollback

A migration ran `ALTER TABLE` and then failed on the next statement.

**Question:** Is the database guaranteed to roll back everything?

**Answer:** No. DDL transaction semantics depend on engine/statement. Inspect actual state and prepare a recovery plan.

### Exercise 10 — Flyway checksum

A developer edits a versioned migration file already applied in staging.

**Question:** Should it be edited in place so production uses the new file?

**Answer:** No. Create a new migration to preserve history and checksum integrity; handle mismatches per runbook.

### Exercise 11 — Liquibase changeset

An already-executed changeset's content was modified.

**Question:** Why is checksum mismatch helpful?

**Answer:** It warns that migration history no longer matches the source-controlled changeset; do not silence warnings with arbitrary `clear-checksums`.

### Exercise 12 — Hibernate validate

The application boots with `ddl-auto=validate`.

**Question:** Does this prove the backfill is complete?

**Answer:** No. Validation mainly checks mappings/schema; dedicated data postcondition queries are needed.

### Exercise 13 — none

The application uses `ddl-auto=none`.

**Question:** Does this mean the schema is guaranteed right?

**Answer:** No. Hibernate does not validate/create schemas under this setting; the deployment pipeline must supply migrations and separate validation.

### Exercise 14 — Large table backfill

An `UPDATE` is expected to modify 200 million rows.

**Question:** What must be considered?

**Answer:** Batch size, transaction boundaries, WAL/undo, locks, replication lag, throttling, checkpoints, retries, and monitoring.

### Exercise 15 — Dual-write

The new app writes both old and new columns.

**Question:** Risks?

**Answer:** The two columns can drift if a path misses one or concurrent writes conflict. A single source of truth, atomicity, and verification are needed.

### Exercise 16 — Contract migration

The new app is deployed, yet an old background worker is still running.

**Question:** Can the old column be dropped yet?

**Answer:** Not yet. Confirm all consumers/jobs/ETL have switched and the rollback window has passed.

### Exercise 17 — DDL migration privileges

The app runtime user lacks `CREATE TABLE` permission.

**Question:** Should broad DDL rights be granted to every replica?

**Answer:** Not usually. Separate the migration principal/job holding DDL rights from the application principal holding only required runtime privileges.

### Exercise 18 — Migration Testcontainers

A migration creates a PostgreSQL partial index.

**Question:** Is an H2 test enough to prove it works?

**Answer:** No. Run the migration on a PostgreSQL container of the target version and assert index behavior.

### Exercise 19 — Empty database test

All migrations succeed on a fresh DB.

**Question:** Is that enough to prove production upgrades work?

**Answer:** Not yet. Test upgrading from the prior schema version with representative data, edge cases, and realistic volume.

### Exercise 20 — App rollback

A migration added a nullable column and the new app dual-writes, yet deployment fails.

**Question:** Can you roll back to the old app?

**Answer:** Yes if the new schema stays compatible with the old app and new writes do not create state the old app cannot understand. That is the purpose of expand-and-contract.

### Exercise 21 — Multi-tenant

There are 500 tenant schemas, and one tenant has been offline for a long time.

**Question:** Does migrating the first tenant guarantee all tenants are ready?

**Answer:** No. You need migration orchestration, per-tenant status/version tracking, retries, and an offline-tenant policy.

### Exercise 22 — Large indexes

Adding an index spikes production write latency.

**Question:** Why shouldn't Hibernate `update` create indexes automatically on startup?

**Answer:** Index builds can lock/consume I/O and disrupt writes. Use DB-specific online strategies, scheduling, and monitoring.

### Exercise 23 — Backfill retry

A job crashes after processing 70% of the data.

**Question:** How do you resume safely?

**Answer:** Stable-key checkpoints, idempotent predicates, batch commits, metrics, and not overwriting values already updated by users/the application.

### Exercise 24 — Mapping and schema drift

A DBA hotfixes a column directly in production without a migration file.

**Question:** What should the team do?

**Answer:** Record the drift, reconcile the schema, create a migration history compatible with the applied state, and check other environments. Do not let `update` silently mask differences.

## 21. Checklist Before Changing a Schema

Before shipping an entity/database change, confirm:

1. Is this a schema-only change or does it also require data transformation?
2. Can the migration be expressed as a versioned, reviewable script?
3. Are there renames/drops/type conversions Hibernate cannot infer?
4. Do existing rows have `NULL`s, duplicates, invalid values, or orphan references?
5. Is batched/checkpointed backfilling needed?
6. Are operational migration steps idempotent/retry-safe?
7. Could DDL lock/rewrite the table or raise replication lag?
8. Does the production database/version support the syntax/online DDL?
9. Can old and new app versions coexist during a rolling deployment?
10. Are expand-and-contract and the contract timing defined clearly?
11. Does the migration run once via a job or automatically on every app startup?
12. Are migration principal and application principal privileges separated?
13. Are preconditions/postconditions and data verification in place?
14. Is it tested from both an empty database and prior-version schema/data?
15. Do tests run on a real DB engine via Testcontainers when needed?
16. Are rollback/forward-fix and backup/restore plans clear?
17. Are already-applied migration files left unmodified?
18. Are schema history and per-tenant/database versions tracked?
19. Does the production app use `validate` or `none` per an explicit policy?
20. Does deployment wait for migrations to finish before routing traffic to the new app version?

## 22. Summary

### 22.1. What hbm2ddl update Can and Cannot Do

| Task | Can Hibernate `update` assist? | Needs migration/business plan? |
|---|---|---|
| Adding a simple column | Possibly | Yes, if existing rows need values |
| Creating some schema objects from mappings | Possibly, per dialect/version | Needs review on real DB |
| Renaming a column while preserving data | Cannot infer safely | Yes |
| Backfilling millions of rows per business rules | No | Yes |
| Merging/splitting/normalizing values | No | Yes |
| Remediating duplicates before `UNIQUE` | No | Yes |
| Changing online index strategies | Insufficient for orchestration | Yes |
| Rolling deployments compatible with old/new apps | No | Yes |
| Version/checksum/audit migration history | No | Yes |
| Verifying transformed data | No | Yes |
| Coordinating migrations across many tenants | No | Yes |

### 22.2. Five Principles to Remember

1. **Hibernate mappings describe the entity's desired state; migrations describe how the database and data transition from the old state to the new state.**
2. `update` knows nothing about the business semantics of renames, splits/merges, defaults, data cleanup, or backfills.
3. Use Flyway/Liquibase and versioned migrations as the source of truth for schema changes.
4. For rolling deployments, use expand-and-contract so old and new application versions work together during the transition.
5. Production should configure Hibernate `validate` or `none` per deployment policy; never let every app instance alter schemas via `update`.

### 22.3. Workflow to Remember

~~~text
Entity mapping changes
        |
        v
Identify schema + data changes
        |
        v
Write versioned migration
        |
        v
Test empty DB + prior-version data
        |
        v
Expand schema compatibly
        |
        v
Backfill + verify
        |
        v
Deploy/switch application
        |
        v
Wait for all consumers to switch
        |
        v
Contract/drop old schema via separate migration
        |
        v
Hibernate validates mapping
~~~

A useful question before enabling schema updates is:

> "If the database already has millions of rows and multiple application instances are running, does Hibernate have enough information to perform this change properly without losing data or breaking compatibility?"

For any change involving business data, the answer must be proven with migrations and tests, not assumed from a successful application startup.

## Official Documentation

- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — schema generation, schema tooling, and configuration.
- [Hibernate ORM Javadocs](https://docs.hibernate.org/orm/current/javadocs/) — APIs/configuration by Hibernate version.
- [Hibernate SchemaTooling documentation](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html#schema-generation) — schema generation actions and tooling.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/how-to/data-initialization.html) — datasource initialization, Hibernate DDL, and migration tools.
- [Spring Boot — Data JPA](https://docs.spring.io/spring-boot/reference/data/sql.html#data.sql.jpa-and-spring-data) — JPA/Hibernate configuration.
- [Flyway Documentation](https://documentation.red-gate.com/fd) — versioned migrations, schema history, validation, and repair.
- [Flyway SQL Migration](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/sql-based-migrations) — organizing SQL migration files.
- [Liquibase Documentation](https://docs.liquibase.com/) — changesets, changelogs, preconditions, and rollback.
- [PostgreSQL ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html) — DDL behavior and locking notes.
- [PostgreSQL CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html) — index building and concurrent options.
- [MySQL ALTER TABLE](https://dev.mysql.com/doc/refman/8.4/en/alter-table.html) — online DDL and algorithm/lock options.
- [Testcontainers for Java](https://java.testcontainers.org/) — database containers for integration tests.

> SQL examples in this lesson primarily illustrate PostgreSQL; syntax, DDL transaction behavior, online index builds, lock durations, and type conversions differ by database engine/version. `hbm2ddl.auto=update` has scope and capabilities that vary by Hibernate release. Before releasing a production migration, verify against your system's exact Hibernate, database, JDBC driver, and deployment topology.
