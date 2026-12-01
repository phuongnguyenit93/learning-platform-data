# Reviewing DDL Ordering, Data Loss Risks, and Rollback Capability

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Schema Diff** chapter, reviewing DDL ordering, data loss risks, and rollback capability ensures a database change can deploy safely against live reality, without breaking running applications, and with a clear recovery plan.

A changeset can be syntactically valid yet dangerous at runtime: creating a foreign key before its target table exists, altering a column type in a way that loses data, adding NOT NULL while NULL rows exist, dropping a column still used by the application, or writing a rollback that cannot restore deleted data. Therefore, DDL review must answer three questions:

1. **Ordering:** which objects must exist first, and which operations depend on which?
2. **Impact:** how does the DDL/DML affect data, locks, transactions, applications, and environments?
3. **Recoverability:** can it truly roll back, does it require backup/forward-fix, or is the change irreversible?

## 1. Distinguishing DDL, DML, and Operational Changes

DDL (Data Definition Language) modifies database structure; DML (Data Manipulation Language) reads or modifies data rows. A migration frequently combines both.

| Operation Type | Example | Risks to Review |
|---|---|---|
| Create object | CREATE TABLE, CREATE SEQUENCE, CREATE VIEW | Dependency order, privileges, target schema |
| Alter structure | ALTER TABLE ADD/ALTER COLUMN, ADD CONSTRAINT | Locks, compatibility, existing data |
| Create index | CREATE INDEX, CREATE UNIQUE INDEX | Build duration, concurrent writes, storage, locks |
| Drop object | DROP TABLE, DROP COLUMN, DROP INDEX | Data loss, dependencies, recoverability |
| Data movement | UPDATE, INSERT, DELETE, backfill | Row counts, correctness, transaction logs, rollback |
| Privilege changes | GRANT, REVOKE, owner change | App/job losing access or overly broad rights |
| Database logic changes | View, function, procedure, trigger | Application compatibility, creation order, dependencies, and definition versioning |

DDL is not always instantaneous or metadata-only. An `ALTER TABLE` may scan an entire table, rewrite data, hold long locks, or consume temporary space. A `DROP COLUMN` can permanently destroy data if no copy exists.

In Liquibase, change types like `createTable`, `addColumn`, `addForeignKeyConstraint`, `createIndex`, or `modifyDataType` express structured intent. When using `sql`/`sqlFile` for platform-specific DDL, reviewing statements, transactions, rollbacks, and portability becomes even more critical.

## 2. Reviewing Dependencies to Determine DDL Ordering

Do not order changesets merely by filename or creation date. Build a dependency graph of objects and operations.

A common sequence:

~~~text
Required schema / privileges / sequences
             |
             v
Foundation tables and referenced tables
             |
             v
Columns + primary keys / unique constraints
             |
             v
Dependent tables and foreign keys
             |
             v
Reference data / backfill
             |
             v
Indexes / views / functions / triggers
             |
             v
Application adopts new structure
             |
             v
Drop old structure once no consumers remain
~~~

This is a conceptual diagram, not a mandatory sequence for every DBMS. For example, indexes may need to be created before or after backfilling depending on scale and query plans; triggers may need to exist before new writes begin; constraints may need to be added after data cleanup.

### 2.1. Common Dependencies

| Object/Operation | Typical Dependencies |
|---|---|
| CREATE TABLE | Schema exists, object creation privilege |
| PRIMARY KEY | Table and columns exist; data is non-NULL/unique if applied to populated table |
| FOREIGN KEY | Source and referenced tables/columns exist; compatible datatypes |
| UNIQUE constraint/index | Columns exist; existing data has no uniqueness violations |
| DEFAULT/identity | Column exists; sequence/generator must exist if using a dedicated sequence |
| VIEW | Referenced tables, columns, views/functions exist |
| FUNCTION/PROCEDURE | Required datatypes, schemas, and dependencies |
| TRIGGER | Table and functions/procedures invoked by trigger exist |
| DROP TABLE/COLUMN | Consumers, FKs, views, triggers, procedures, and apps no longer depend on it |
| GRANT | Target user/role and target object exist |

### 2.2. Create in Dependency Order, Drop in Reverse Order

A helpful rule is **create objects in dependency order from foundation to consumer; drop in reverse order from consumer back to foundation**.

For example: if `orders` has a foreign key to `customers`, create `customers` before `orders` and the foreign key. When cleaning up schemas, resolve constraints/consumers before dropping `customers`. Never use `CASCADE` carelessly to bypass dependency errors, as it may delete unintended objects.

### 2.3. Include Order in Changelog Must Be Intentional

Example root changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/001-create-customers.yaml
  - include:
      file: db/changelog/002-create-orders.yaml
  - include:
      file: db/changelog/003-add-order-constraints.yaml
  - include:
      file: db/changelog/004-create-report-view.yaml
~~~

The files above illustrate structure only. When using `includeAll`, understand your Liquibase version's file-sorting rules and ensure ordering does not depend on unstable filesystem or build artifact behavior. When dependencies matter, explicit `include` entries are easier to review.

Never move or change the logical filepath of already-deployed changesets without a plan to preserve historical identity. Reordering includes also requires checking whether deployed changesets would run in a different order on fresh databases.

## 3. Building a Dependency Example Between `customers` and `orders`

Suppose the application has two tables:

- `customers` holds customers.
- `orders` holds orders and references `customers.id`.

An illustrative changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: ddl-001-create-customers
      author: database-team
      changes:
        - createTable:
            schemaName: app
            tableName: customers
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_code
                  type: VARCHAR(40)
                  constraints:
                    nullable: false
                    unique: true

  - changeSet:
      id: ddl-002-create-orders
      author: database-team
      changes:
        - createTable:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false

  - changeSet:
      id: ddl-003-add-orders-customer-fk
      author: database-team
      changes:
        - addForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: orders
            baseColumnNames: customer_id
            referencedTableSchemaName: app
            referencedTableName: customers
            referencedColumnNames: id
            constraintName: fk_orders_customers
~~~

In this example, creating `customers → orders → foreign key` makes sense. If the foreign key were created before `orders` or `customers` existed, the migration would fail. If `orders` already holds data, `customer_id` must contain valid referenced values before the constraint is added.

This is an illustrative DDL example; `autoIncrement` style, `schemaName`, constraint naming, and generated SQL must be checked on your target DBMS. If the application requires initial seed data, add separate seed/reference-data changesets and verify their ordering.

## 4. Adding Constraints on Tables That Already Hold Data

A DDL change can pass on an empty table yet fail on a table with existing rows.

Example adding NOT NULL:

~~~yaml
- changeSet:
    id: ddl-010-add-required-status
    author: database-team
    changes:
      - addColumn:
          schemaName: app
          tableName: orders
          columns:
            - column:
                name: status
                type: VARCHAR(20)
                defaultValue: NEW
                constraints:
                  nullable: false
~~~

This may work for certain DBMSs and data sizes, yet never assume adding a column with a default is always cheap or lock-free. The DBMS may rewrite the table, apply defaults differently, or enforce platform limits.

Before adding constraints to populated tables, know:

- How many rows does the table have and what is the current write rate?
- Are there NULL or duplicate values violating the constraint?
- How does this DBMS apply defaults to existing rows?
- Does the change require a full table scan or data rewrite?
- Can it deploy online without prolonged locks?
- Do older application versions understand the new column?

### 4.1. Safer Strategy for Large Tables

For systems requiring continuous uptime, split into phases:

1. **Expand:** add a nullable column without forcing immediate application writes.
2. **Deploy compatible application:** new app can read both old and new data; begins writing new values.
3. **Backfill:** update existing rows in batches with checkpoints and checks.
4. **Validate:** confirm zero remaining NULLs or invalid values.
5. **Enforce:** add NOT NULL/constraints once data qualifies.
6. **Cleanup:** remove legacy fallback once every app version is compatible.

Example first changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-020-add-status-nullable
      author: database-team
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
~~~

Once backfill completes and is verified:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-021-enforce-status-not-null
      author: database-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.orders
              WHERE status IS NULL
      changes:
        - addNotNullConstraint:
            schemaName: app
            tableName: orders
            columnName: status
            columnDataType: VARCHAR(20)
~~~

This precondition example halts if NULLs remain. Adjust SQL syntax, datatypes, and support for your DBMS. Preconditions do not replace evaluating locks, scan duration, and `ALTER TABLE` impact.

## 5. Analyzing Data Loss Risks Before Writing DDL

Every change must be classified by data impact and reversibility.

| Operation | Risk | Mandatory Questions |
|---|---|---|
| ADD COLUMN nullable | Low to medium | Does it impact locks/storage/ORM? |
| ADD COLUMN NOT NULL | Medium to high | How are legacy rows populated? Is there a rewrite/scan? |
| ALTER TYPE | Medium to very high | Precision loss, truncation, cast failure, or rewrite? |
| DROP COLUMN | Very high | Is data still needed by apps, reports, or rollback? |
| DROP TABLE | Very high | Any retained data, FKs, views, or consumers? |
| DELETE/UPDATE | Depends on row count and logic | Is WHERE accurate? Is original state backed up? |
| ADD UNIQUE | Medium to high | Does existing data contain duplicates? |
| ADD FOREIGN KEY | Medium to high | Are there orphan rows? |
| CREATE INDEX | Medium | Locks, storage, build time, and write impact? |
| DROP INDEX | Medium to high | Which queries depend on the index for performance? |

Do not look solely at whether a statement can roll back syntactically. Evaluate **whether actual data values can be recovered**. `DROP COLUMN` followed by `ADD COLUMN` with the same name does not restore deleted contents; it creates a brand-new empty column.

### 5.1. DROP, TRUNCATE, and DELETE Are Not the Same

- **DROP TABLE:** removes the table object and all data inside it.
- **TRUNCATE:** removes all rows per DBMS semantics; often impacts identities/sequences, triggers, or FKs depending on engine.
- **DELETE:** deletes rows matching a condition; can be scoped by WHERE yet still requires checking row counts and transaction impact.
- **DROP COLUMN:** removes the column and all values stored in it.
- **ALTER TYPE:** can convert, round, truncate, or reject incompatible data.

Syntax and transactional behavior differ across DBMSs. Never rely on one generic rollback statement across engines.

### 5.2. Subtle Forms of Data Loss

- Changing `VARCHAR(200)` to `VARCHAR(50)` may fail or silently truncate depending on DBMS/conversion mode.
- Changing `DECIMAL(18,4)` to `DECIMAL(12,2)` can lose precision or overflow limits.
- Changing Timestamp timezone or precision can alter semantic meaning.
- Changing collation/case sensitivity can surface collisions in unique constraints.
- Changing encoding can render characters unrepresentable.
- Adding NOT NULL with a wrong default can assign the exact same incorrect value to all legacy rows.
- Dropping constraints too early can allow invalid data to enter during rollout.

## 6. Reviewing `ALTER TYPE` and Data Conversions

For example, changing column `amount` from `DECIMAL(18,2)` to `DECIMAL(10,2)` looks like a simple type tweak, yet the maximum range drops sharply. If records exceed the new limit, DDL may fail; if conversion rounds or truncates, data changes.

Before changing a type:

1. Query MIN/MAX and inspect current precision/scale.
2. Identify values outside the new range.
3. Evaluate whether casting loses data.
4. Check dependent indexes, constraints, views, functions, procedures, and apps.
5. Check whether DDL rewrites the table or holds locks.
6. Prepare batched conversion if needed.
7. Save a snapshot/backup if the change risks irreversibility.
8. Verify data after conversion with business queries.

Example check before narrowing precision:

~~~sql
SELECT COUNT(*) AS out_of_range_count
FROM app.invoice_line
WHERE amount >= 100000000;
~~~

The threshold above only illustrates one specific range; compute bounds accurately for precision/scale, negative signs, and DBMS rounding rules. Never reuse a sample query without checking business value ranges.

### 6.1. Use a New Changeset for Conversions

If a column was created in an already-deployed changeset, do not edit the old changeset to alter its type. Add a new changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: invoice-030-adjust-amount-precision
      author: database-team
      changes:
        - modifyDataType:
            schemaName: app
            tableName: invoice_line
            columnName: amount
            newDataType: DECIMAL(18,2)
~~~

This illustrates a reviewed change; it is not a recommendation to alter precision in every system. Liquibase may emit different SQL per DBMS, and automatic rollback does not guarantee restoring lost values.

## 7. Renaming Columns/Tables: Changing a Name Changes a Contract

Renaming a column or table may not delete data, yet easily breaks live applications:

- Older app instances still query the old column name.
- Batch jobs, reports, views, or stored procedures still depend on the old name.
- ORM mappings are not yet updated.
- External consumers or ETL run direct SQL.
- Application rollback to an older binary breaks against the new schema.

Direct rename example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customers-040-rename-display-name
      author: database-team
      changes:
        - renameColumn:
            schemaName: app
            tableName: customers
            oldColumnName: display_name
            newColumnName: full_name
            columnDataType: VARCHAR(160)
~~~

A direct rename can fit when downtime is acceptable and every consumer deploys simultaneously. For rolling deployments or multi-service architectures, use expand-contract:

1. Add the new column `full_name`.
2. Deploy application code compatible with reading/writing both columns.
3. Backfill `full_name` from `display_name`.
4. Synchronize new writes during the transition period.
5. Verify both columns remain consistent.
6. Switch all consumers to `full_name`.
7. Wait for older versions and legacy jobs to drain.
8. Drop `display_name` in a later release.

**Never drop the old column in the same release where older app instances still need it.** Application rollback cannot restore a dropped column once destructive migration has run.

## 8. Expand-Contract for Compatibility-Breaking Changes

The expand-contract pattern is especially valuable when schemas and applications deploy at different times.

~~~text
Phase 1: EXPAND
  Add new structure, retain old structure
          |
          v
Phase 2: COMPATIBLE APP
  New app reads/writes compatibly with both
          |
          v
Phase 3: MIGRATE
  Backfill and verify data
          |
          v
Phase 4: SWITCH
  Move consumers to new structure
          |
          v
Phase 5: CONTRACT
  Remove old structure once unused
~~~

Each phase may need its own changeset or separate release. Do not force everything into a single transaction if doing so creates long locks or breaks rollout compatibility.

### 8.1. Backward and Forward Compatibility

During a rolling deployment:

- Old application instances may run against the expanded schema.
- New application instances may read both old and new data.
- Backfilling may run concurrently with live traffic.
- An application rollback may restore old code while the new schema remains.

Therefore, for every change, establish **the oldest app version that can run on the new schema** and **the oldest schema supported by the new app version**. Contract only when no consumers need the old structure.

### 8.2. When Is Expand-Contract Unnecessary?

For small databases, downtime-allowed apps, synchronized releases, and clean rollbacks, a direct rename/alter changeset may suffice. Base the choice on lock duration, data volume, dependencies, and rollout strategy—not by applying expand-contract mechanically to every DDL change.

## 9. Reviewing DROP Ordering and Dependencies During Cleanup

Drop operations should be ordered in reverse dependency order. Example:

~~~text
Triggers / views / procedures referencing table
                  |
                  v
Dependent foreign keys and constraints
                  |
                  v
Child tables
                  |
                  v
Parent tables / standalone sequences
~~~

Exact order depends on real dependencies. Some sequences are owned by a column, while standalone sequences may be shared by multiple tables; never drop a sequence before confirming ownership and consumers.

Example dropping a constraint before dropping a table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: cleanup-010-drop-orders-fk
      author: database-team
      changes:
        - dropForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: orders
            constraintName: fk_orders_customers

  - changeSet:
      id: cleanup-011-drop-orders-table
      author: database-team
      changes:
        - dropTable:
            schemaName: app
            tableName: orders
~~~

This illustrates cleanup in an environment with an approved plan to remove the table and its data. If the table still holds data to retain, archive/export/verify before dropping. Never use `CASCADE` just to make a changelog pass without knowing which objects will be wiped alongside it.

### 9.1. Consumers May Live Outside the Database

A column may be used by:

- Spring Boot apps or other microservices.
- BI/reporting, ETL, data warehouses.
- Stored procedures outside the application schema.
- Scheduled jobs, admin scripts, or ops tooling.
- CDC, replication, logical decoding, or sync systems.
- Analysts running ad-hoc queries directly.

Database catalogs cannot list every external consumer. Reviews should combine repository searches, telemetry, query logs, and system owner sign-off.

## 10. Indexes and Constraints: Check Both Ordering and Deployment Duration

Creating indexes helps queries yet consumes resources and affects writes. Adding a unique constraint or foreign key on a large table may scan data and hold locks depending on DBMS.

Before creating a unique index:

~~~sql
SELECT normalized_email, COUNT(*) AS duplicate_count
FROM app.customer
GROUP BY normalized_email
HAVING COUNT(*) > 1;
~~~

This query is illustrative; verify NULL handling, collation, case sensitivity, and normalization match the unique index definition. If duplicates exist, adding the unique constraint will fail.

### 10.1. Creating Indexes Online/Concurrently

Some DBMSs offer index creation modes that minimize write blocking. For example, PostgreSQL supports `CREATE INDEX CONCURRENTLY`, though it cannot run inside a transaction block and can leave an invalid index behind if it fails.

Illustrative Liquibase changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-050-create-open-index
      author: database-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY idx_orders_open_created
              ON app.orders (created_at)
              WHERE status = 'OPEN';
      rollback:
        - sql:
            splitStatements: false
            sql: |
              DROP INDEX CONCURRENTLY app.idx_orders_open_created;
~~~

This example is PostgreSQL-specific. Before running, check table, column, duplicate/invalid index names, duration, resources, and post-execution status. Because the changeset runs outside a transaction, plan recovery if SQL partially fails.

### 10.2. Adding Foreign Keys After Data Cleanup

Before adding an FK, check for orphan rows:

~~~sql
SELECT COUNT(*) AS orphan_count
FROM app.orders o
LEFT JOIN app.customers c ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
~~~

If the DBMS supports adding constraints unvalidated (`NOT VALID`) and validating later, a multi-step approach can reduce impact. However, syntax and semantics vary across PostgreSQL, Oracle, and other DBMSs; verify engine documentation and Liquibase change types.

## 11. Transactions, Auto-Commit, Locks, and DDL Runtime

A change with a syntactic rollback is not necessarily transactionally rollbackable. DDL behavior varies across DBMSs:

- PostgreSQL supports transactional DDL for many operations, with exceptions such as `CREATE INDEX CONCURRENTLY`.
- MySQL causes implicit commits on many DDL statements; atomic DDL capabilities vary by version and operation.
- Oracle DDL typically triggers implicit commits before/after per engine rules.
- SQL Server supports transactional DDL for many operations, yet individual statements, locks, and features must still be verified.

These are generalizations, not substitutes for checking your exact DBMS version. Determine:

1. Does Liquibase run the changeset inside a transaction?
2. Does DDL auto-commit or forbid running inside a transaction?
3. If the second statement fails, does the first remain committed?
4. How long are locks held, and will they block live traffic?
5. Are there risks of timeouts, deadlocks, or lock queues?
6. Is transaction log/WAL/temp space sufficient?
7. Could there be replication lag or CDC impact?
8. Is it safe to retry?

### 11.1. Splitting Changesets Along Recovery Boundaries

A changeset bundling multiple dependent operations can be hard to recover if the DBMS lacks transactional DDL. Split into units with clear postconditions:

- Changeset A creates the new object.
- Verify A succeeded.
- Changeset B migrates data.
- Verify data.
- Changeset C adds constraints.
- Verify constraints and application.

Do not split mechanically if atomic execution is required; design boundaries around actual DBMS capabilities.

## 12. Rollback Capability in Liquibase

Rollback is the ability to return the database to the state prior to one or more changesets using defined reversal logic. There are three cases:

1. **Automatic rollback:** Liquibase can generate rollbacks for certain supported change types.
2. **Explicit rollback:** the author declares explicit reversal changes/SQL.
3. **No safe rollback:** the change loses data or lacks prior state info; requires backup/restore or forward-fix.

Never assume every change type supports automatic rollback across every DBMS. Raw `sql`/`sqlFile` almost always requires explicit rollback definitions if Liquibase is to know how to reverse them.

### 12.1. Rollback Example for a Reversible Change

Standard index creation:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-060-add-created-index
      author: database-team
      changes:
        - createIndex:
            schemaName: app
            tableName: orders
            indexName: idx_orders_created_at
            columns:
              - column:
                  name: created_at
      rollback:
        - dropIndex:
            schemaName: app
            tableName: orders
            indexName: idx_orders_created_at
~~~

Dropping the index on rollback is appropriate if this changeset created it and no dependencies require keeping it. Yet it cannot restore data altered by another operation. Before rolling back, confirm the exact tag/changeset and inspect actual SQL.

### 12.2. Rollback Example for Adding a Column

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customers-061-add-middle-name
      author: database-team
      changes:
        - addColumn:
            schemaName: app
            tableName: customers
            columns:
              - column:
                  name: middle_name
                  type: VARCHAR(80)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: customers
            columnName: middle_name
~~~

This rollback deletes the column and any data written to it since deployment. Thus, even though the DDL reverses cleanly, **data inside the column is not preserved** without a backup. On a live system that already wrote real data into the new column, rollback may no longer be safe.

### 12.3. DML Rollback Requires Saving Prior State

Suppose an `UPDATE` changes `status` from `OLD` to `NEW`. A naive rollback flipping `NEW` back to `OLD` can overwrite legitimate post-migration updates. To reverse accurately, you must know which rows the migration changed and their prior values.

You may need an audit/staging table, snapshot, or key-to-old-value mapping. If exact state cannot be restored, prepare a forward-fix rather than assuming an inverse SQL statement suffices.

## 13. When Rollback Is Unsafe: Forward-Fix and Restore

Some changes are practically irreversible:

- `DROP TABLE`/`COLUMN` that deleted data.
- `UPDATE` transformations that discarded original info.
- Precision reductions that truncated decimal digits.
- Deletes/merges performed without retaining ID mappings.
- Non-transactional data changes that triggered external side effects.
- Schema changes already used for writes by the new application version.

Options:

| Option | When Appropriate | Limitations |
|---|---|---|
| Rollback changeset | Accurate rollback exists and data remains recoverable | May wipe newly written data |
| Forward-fix changeset | Need to repair current state moving forward | Does not automatically restore lost data |
| Restore backup/snapshot | Need to recover database or lost data | May lose transactions after backup timestamp; needs app coordination |
| Point-in-time recovery | Supported by DBMS/infra with intact logs | Requires ops workflow, time, and consistency checks |
| Data repair from another source | Authoritative source or audit log exists | Must prove source and mapping accuracy |

**Rolling back code is not rolling back the database.** If the new app already ran on the new schema, reverting to an old binary may be incompatible. Coordinate rollbacks across application, database, messages/events, and data.

## 14. Reviewing `rollback-sql` and Rollback Scope

Before rolling back, inspect the SQL that will execute. For instance, Liquibase may support previewing rollback by tag or changeset count depending on version and configuration:

~~~bash
liquibase rollback-sql --tag=before-schema-change
~~~

Only decide to run the corresponding rollback after reviewing. Exact syntax and tag management must be confirmed against your project's CLI version.

Review checklist:

- Are the tag or rollback scope accurate?
- Are any changesets missing rollbacks?
- Is the reverse dependency order right?
- Does the SQL DROP/DELETE or wipe newly created data?
- Does the DBMS allow DDL inside transactions?
- Does the running app still depend on objects about to be dropped?
- Are backups/snapshots and recovery plans ready?
- Does rollback require pausing writers or coordinating other jobs?
- How will schema and data be verified after rollback?

Never trigger a production rollback merely because a prior `update` reported an error. First determine which changesets completed, which DDL committed, and the database's actual state.

## 15. Preconditions and Postconditions in DDL Review

Preconditions verify assumptions before a changeset runs. Example before dropping a column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: cleanup-070-drop-obsolete-column
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: customers
        - columnExists:
            schemaName: app
            tableName: customers
            columnName: obsolete_code
      changes:
        - dropColumn:
            schemaName: app
            tableName: customers
            columnName: obsolete_code
~~~

This precondition only proves the table and column exist. It **does not prove the column is no longer used by apps, data was archived, or rollback can recover it**. Inspect dependencies across apps, reports, ETL, jobs, and catalogs.

Postconditions to verify after running:

- Columns/constraints/indexes are in the desired state.
- Data violates no invariants.
- Foreign keys remain valid.
- Application reads/writes cleanly.
- No legacy dependencies remain active.
- Changesets are recorded properly in `DATABASECHANGELOG`.

Never use `MARK_RAN` to bypass preconditions on mandatory operations. `MARK_RAN` records a changeset without executing its SQL, desynchronizing history from expected schema state.

## 16. Comparing Before and After Schemas with Liquibase Diff

In the Schema Diff chapter, remember that diff assists review without replacing DDL risk analysis.

A reference workflow:

1. Prepare a reference database/snapshot reflecting the desired schema.
2. Prepare the current target database.
3. Run `diff` with exact drivers, schemas/catalogs, and object filters.
4. Analyze differences: tables, columns, types, constraints, indexes, sequences, views.
5. Generate a changelog from diff only after review and adjustments.
6. Verify dependency order, data impact, and rollbacks before deploying.

Conceptual commands:

~~~bash
liquibase diff
liquibase diff-changelog
~~~

Command names, how reference/target URLs are passed, and options can vary by version/edition. Use actual CLI help and ensure credentials come from a secret source.

### 16.1. Diff Does Not Know Full Business Intent

Diff can show a missing column or differing type, yet cannot decide on its own:

- Does that column hold data that must be kept?
- Is a rename more accurate than drop + add?
- Is the change compatible with older application versions?
- Must the index be built concurrently?
- Can the constraint validate immediately?
- How should legacy rows be backfilled?
- Can rollback recover data?

Diff is input for review, not an instruction to auto-apply every change to production.

### 16.2. Beware Drops in Diff-Generated Changelogs

If target lacks an object present in reference or vice versa, `diff-changelog` can emit drop/alter operations depending on comparison direction. Verify reference and target roles before generating a changelog. Never review a generated changelog merely by checking its filename.

## 17. Pre-Merge DDL Review Process

A migration pull request should include complete evidence:

1. **Business objective:** what change is needed and which consumers use it?
2. **Dependencies:** how do tables, columns, constraints, indexes, sequences, views, functions, and triggers relate?
3. **Ordering:** which changesets must run before/after and why?
4. **Data:** are there truncates, casts, defaults, backfills, drops, or bulk updates?
5. **Locks/performance:** expected runtime, table size, indexes, transaction log, and timeouts?
6. **Compatibility:** can old and new applications run during rollout?
7. **Rollback:** what is the rollback SQL, does it lose new data, is backup/forward-fix ready?
8. **Preconditions:** how are pre-run assumptions checked?
9. **Postconditions:** which queries verify the outcome?
10. **Environments:** which DBMS/versions were tested?
11. **History:** were old changesets left untouched? Are id/author/path stable?
12. **Privileges:** are migration and runtime roles sufficient yet least-privilege?

### 17.1. Short Review Template

~~~text
Change objective:
Affected objects:
Dependency/order:
Existing data impact:
Lock / runtime estimate:
Application compatibility:
Preconditions:
Expected postconditions:
Rollback SQL / recovery plan:
DBMS and version tested:
Fresh-install test:
Upgrade-path test:
Approver:
~~~

This is an adoptable team template, not a required file to create in this lesson. Every entry must rely on real data and tests; never mark "rollback supported" without testing it.

## 18. Verifying on Both Empty and Populated Databases

DDL must be tested in two states:

### Fresh Database

- Create a new test database/schema.
- Run the entire root changelog.
- Verify ordering, dependencies, and final schema.
- Verify reference data and objects.
- Run `update` a second time to check idempotency/stability.

### Database with Existing History and Data

- Restore a representative snapshot/fixture matching realistic size and distribution.
- Run `status` and `update-sql`.
- Check pre-DDL data conditions.
- Measure runtime, locks, storage, and write impact.
- Execute migration and post-checks.
- Test rollback/forward-fix on a disposable copy.
- Verify old/new application versions.

A migration passing on an empty database **does not prove** it is safe on a multi-million-row table. Conversely, migrating an existing database does not prove the root changelog can provision a fresh database cleanly.

## 19. Spring Boot and Rolling Deployments

When Spring Boot runs Liquibase at startup, DDL changes may occur while multiple instances or application versions are rolling out. Decide:

- Does migration run at app startup or in a dedicated job?
- How many processes may run Liquibase?
- Are old app versions compatible with the expanded schema?
- Can the new version run before contraction?
- If the app rolls back, does the schema remain compatible?
- How are connection pools, startup timeouts, and lock behavior controlled?

Configuration example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

This is minimal configuration only. Production environments need database settings, credentials, profiles, contexts, privileges, and migration coordination. Multiple instances sharing `DATABASECHANGELOGLOCK` can be coordinated by Liquibase, yet that does not replace ensuring consistent artifacts and root changelogs.

For compatibility-breaking changes, consider a dedicated migration job, followed by rolling out compatible app instances, then contracting in a later release once all consumers switch.

## 20. CI/CD: Controlling Ordering, Data, and Rollbacks with Gates

A pipeline can enforce these steps:

~~~text
Pull request
    |
    v
Review changesets / dependencies / destructive operations
    |
    v
Validate changelog
    |
    v
Test fresh database
    |
    v
Test upgrade database with representative data
    |
    v
Review update-sql + locks / transactions
    |
    v
Review rollback-sql or recovery plan
    |
    v
Deployment approval
    |
    v
Update on target environment
    |
    v
Postflight schema + data + application checks
~~~

Automated gates can:

- Detect edits, deletions, or identifier changes in already-deployed changesets.
- Flag DROP, TRUNCATE, DROP COLUMN, precision narrowing, or un-WHERE'd DELETE for heightened review.
- Verify include ordering and known dependencies.
- Run `validate`, `status`, and `update-sql`.
- Spin up a clean test database for fresh install.
- Use a synthetic/sanitized data copy to test migrations on large tables.
- Verify before/after row counts and invariants.
- Confirm a rollback or recovery plan exists.
- Run app smoke tests and critical consumer checks.
- Archive logs, commits, artifacts, Liquibase version, and redacted outcomes.

Do not rely purely on regex to declare DDL safe. SQL can reside inside `sqlFile`, stored procedures, or dynamic statements; skilled human review remains essential.

## 21. Common Mistakes When Reviewing Ordering and Rollbacks

| Symptom | Possible Cause | Resolution |
|---|---|---|
| FK creation fails | Referenced table/column missing or orphan data | Order dependencies and check data before constraint |
| ADD NOT NULL fails | Table contains NULLs | Backfill, validate, then enforce |
| ALTER TYPE times out | Table rewrite/scan or long locks | Test on representative data, phase steps, or use online strategy |
| DROP COLUMN breaks app | Old consumers still reference column | Expand-contract, telemetry, wait for rollout completion |
| Unique constraint fails | Duplicate data | Analyze and clean duplicates under business rules |
| Column-add rollback loses data | Rollback drops new column holding live writes | Backup/forward-fix; do not roll back blindly |
| DML rollback fails to restore old values | Prior state not saved | Audit/snapshot or forward-fix |
| Concurrent index becomes invalid | `CREATE INDEX CONCURRENTLY` failed | Inspect catalog and clean invalid index before retry |
| Migration fails yet some DDL committed | DBMS lacks transactional DDL or `runInTransaction=false` | Inspect actual state before retrying |
| Diff emits unwanted DROP | Wrong reference/target or filters | Verify diff direction and review every change |
| Second update creates duplicate data | `runAlways`/seed not idempotent | Isolate seed, enforce unique keys, and clean up |
| Checksum mismatch after refactor | Edited deployed changeset or moved resource | Restore history and author a new changeset |
| Passes on H2, fails in production | Different DBMS semantics | Test on production-representative engine/version |

## 22. Hands-On Exercise: Reviewing a Migration with Data-Loss Risk

**Precondition:** isolated test database containing no real data, freely recreatable. Never run this exercise on production.

### Step 1. Create Initial State

Create table `orders` with representative rows:

~~~sql
CREATE TABLE app.orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(40),
    legacy_code VARCHAR(30)
);

INSERT INTO app.orders (id, status, legacy_code)
VALUES
    (1, 'NEW', 'A-001'),
    (2, NULL, 'A-002'),
    (3, 'PAID', 'A-003');
~~~

DDL syntax and schema creation rights depend on DBMS; run in lab only. Record row counts, NULLs, and current values.

### Step 2. Review Dangerous Changes

Hypothetical requirement: make `status` NOT NULL, shrink length to `VARCHAR(10)`, then drop `legacy_code`.

Do not run yet. Analyze:

- How many rows have `status IS NULL`?
- Do any `status` values exceed 10 characters?
- Does `legacy_code` have any consumers?
- If the column is dropped, will rollback restore `A-001`/`A-002`/`A-003`?
- Will the DDL lock/rewrite the table?
- Are older app versions still writing `legacy_code`?

Example inspection queries:

~~~sql
SELECT COUNT(*) AS null_status_count
FROM app.orders
WHERE status IS NULL;

SELECT MAX(CHAR_LENGTH(status)) AS max_status_length
FROM app.orders;
~~~

If your DBMS uses a different string-length function, adjust the query for your engine. Read the output and decide which changes must be phased.

### Step 3. Design Expand/Backfill/Constraint

Instead of immediate destructive changes, add or update data through reviewed steps:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-backfill-status
      author: learner
      changes:
        - sql:
            sql: |
              UPDATE app.orders
              SET status = 'NEW'
              WHERE status IS NULL;

  - changeSet:
      id: lab-002-enforce-status
      author: learner
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.orders
              WHERE status IS NULL
      changes:
        - addNotNullConstraint:
            schemaName: app
            tableName: orders
            columnName: status
            columnDataType: VARCHAR(40)
~~~

The `'NEW'` value is only an illustrative rule. In real systems, confirm the business-valid default. Large-scale backfills may require batching and separate transactions.

### Step 4. Evaluate Contraction

Do not drop `legacy_code` until:

- New app versions no longer read/write the column.
- Jobs/reports/ETL no longer use it.
- Backfilling or archiving retained data is complete.
- Traffic has been observed across a representative window.
- Application rollback no longer needs the old column.
- A recovery plan exists if a late consumer surfaces.

Only then create a dedicated drop changeset with preconditions and data retention plans if needed.

### Step 5. Inspect `update-sql` and `rollback-sql`

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Review SQL for the exact DBMS. Inspect rollback SQL per changeset or clearly mark which changes lack automatic rollback. Where original data cannot be restored, document a recovery plan instead of marking rollback safe.

### Step 6. Post-Deployment Verification

- `status` column has zero NULLs.
- `status` values were not truncated or altered outside rules.
- `orders` row count stayed unchanged if no deletes were intended.
- NOT NULL constraint exists.
- `legacy_code` was removed only after approval.
- Application reads/writes normally.
- `DATABASECHANGELOG` recorded changesets in the right order.
- Rollback/forward-fix tested on a lab clone.

## 23. Final Checklist for DDL Reviewers

- [ ] Mapped dependencies across schemas, tables, columns, sequences, constraints, indexes, views, functions, and triggers.
- [ ] Changesets ordered by dependencies; cleanup ordered in reverse.
- [ ] Checked whether tables contain data and whether data violates new constraints.
- [ ] Analyzed DROP, TRUNCATE, DELETE, type narrowing, renames, and default changes.
- [ ] Evaluated locks, table rewrites, transaction logs, timeouts, and replication impact.
- [ ] Verified compatibility of old/new apps, jobs, reports, and external database consumers.
- [ ] Prepared expand-contract and multi-phase rollouts for compatibility-breaking changes.
- [ ] Preconditions check true assumptions; never used `MARK_RAN` to mask broken states.
- [ ] Postconditions verify schema, data, and application behavior.
- [ ] Rollbacks reviewed per DBMS, not assumed from change-type names alone.
- [ ] Deleted/transformed data has appropriate backups, audits, or recovery plans.
- [ ] Tested `update-sql`, `rollback-sql`, or forward-fix plans on an equivalent database.
- [ ] Both fresh-install and upgrade-path tests passed.
- [ ] No deployed changesets edited; new changes use new changesets with consistent checksums/history.
- [ ] CI/CD archives artifacts, logs, exit codes, and post-verification evidence.
- [ ] Data and application owners reviewed impact prior to production deployment.

## 24. Conclusion

DDL review must begin with **dependencies and ordering**, continue through data, lock, transaction, and compatibility analysis, and only then settle deployment and recovery approaches. Create objects in dependency order, drop in reverse order; verify data before adding constraints or narrowing types; use expand-contract whenever applications and databases roll out asynchronously.

Rollbacks must be judged by their ability to recover real data, not merely by whether reverse SQL can be written. For destructive or non-transactional operations, rely on backups, forward-fixes, or tested restore procedures. Combining Liquibase preconditions, checksums, `update-sql`, diff, schema/data post-checks, and CI/CD on representative DBMSs keeps migrations cleanly ordered, minimizes data loss, and ensures viable recovery paths.
