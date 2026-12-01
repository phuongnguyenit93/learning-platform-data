
# Inserting, Updating, and Deleting Data with Change Types in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Not every migration is a CREATE TABLE or ALTER TABLE. When adding catalog codes, normalizing legacy data, transitioning status values, or removing invalid records, we need **data migration**: controlled, versioned, and verifiable data modifications.

This lesson in the **Data Migration** chapter focuses on three common change types: **insert**, **update**, and **delete**. They let you declare record additions, updates, and deletions in YAML, XML, or JSON changelogs without writing raw SQL for every case. However, change types only describe the operation; safety depends heavily on the WHERE clause, existing data, constraints, transactions, rollbacks, and coordinating migrations across environments.

Goals after this lesson: write insert/update/delete changesets with accurate scope; distinguish reference data from business data; verify affected row counts and post-migration consistency; design rollbacks with awareness of data-loss risks; and deploy safely with Liquibase in Java, Spring Boot, or CI/CD projects.

## 1. Distinguishing Schema Migration and Data Migration

**Schema migration** alters structure: tables, columns, indexes, constraints, views, and database objects. **Data migration** modifies the contents of records inside those tables.

For example, a customer management system has a customer table with id, email, and status fields. The development team wants to convert legacy status values from NULL to ACTIVE before adding a NOT NULL constraint. These are two distinct steps:

1. **Data migration:** UPDATE customer SET status = 'ACTIVE' WHERE status IS NULL.
2. **Schema migration:** add the NOT NULL constraint after the data is verified.

If you add the constraint before handling legacy data, the migration can fail. If you update all statuses unconditionally, you can overwrite customers who already have SUSPENDED or INACTIVE statuses.

A system with a long history must combine both migration types in a clear order. Liquibase lets you place each step in its own changeset, attach an id/author, check preconditions, track checksums, and record history in **DATABASECHANGELOG**.

## 2. Three Fundamental Change Types

| Change type | Purpose | Impact Scope | Primary Risk |
|---|---|---|---|
| **insert** | Add a record with declared columns/values | Typically one row per insert change | Duplicate keys, duplicate reference data, wrong defaults |
| **update** | Modify one or more columns on matching rows | One or more rows; **entire table if unconstrained** | Overwriting valid data, updating too many rows, long locks |
| **delete** | Remove matching rows | One or more rows; **possibly entire table if WHERE is omitted** | Data loss, cascade deletes, loss of rollback capability |

In Liquibase, a single changeset can contain multiple changes. However, you should split them by business goal and risk level, especially with production data. For traceability and recovery, you generally should not pack a multi-million-row UPDATE and a destructive DELETE into the same changeset.

These change types share common attributes such as **tableName**, optionally **schemaName** depending on the project, and a **columns** list for insert/update. Liquibase translates the declarations into appropriate SQL within the limits supported by the DBMS.

## 3. Sample Data and Assumptions

The examples use two tables:

**customer_type** — customer category catalog:

| code | display_name | active |
|---|---|---|
| INDIVIDUAL | Individual customer | true |
| BUSINESS | Business customer | true |

**customer** — business data:

| id | email | status |
|---|---|---|
| 101 | a@example.invalid | NULL |
| 102 | b@example.invalid | SUSPENDED |
| 103 | c@example.invalid | NULL |

Assumptions:

- The customer_type table has columns code (unique key), display_name (string), and active (boolean or equivalent type).
- The customer table has id (primary key), email, status, and already exists before the data migration.
- Boolean storage, Unicode characters, and schema naming depend on the DBMS.
- The data above is purely sample test data; do not assume all real databases have the same row count or state.

If a table does not exist yet, create it in a **prior schema changeset** before running data changesets. In the final lab, we will see how to organize ordering and test against both an empty database and a populated database.

## 4. insert: Adding a Reference Record

A YAML changeset adding a new customer type:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-insert-vip-customer-type
      author: customer-team
      comment: Add VIP type for customer care policy.
      changes:
        - insert:
            tableName: customer_type
            columns:
              - column:
                  name: code
                  value: VIP
              - column:
                  name: display_name
                  value: Priority customer
              - column:
                  name: active
                  valueBoolean: true
      rollback:
        - delete:
            tableName: customer_type
            where: "code = 'VIP'"
~~~

Meaning of each section:

- **id + author + changelog path** form the changeset identifier. It runs only when Liquibase determines it is pending based on history and execution conditions.
- **insert** specifies the table and values per column. Undeclared columns use the database default or NULL if allowed by the schema; values are not auto-generated beyond DBMS/driver capabilities.
- **value** represents a string value; **valueBoolean** expresses intent to pass a boolean value.
- **rollback** is declared explicitly to delete the reference row if reverting is needed. This is not a guarantee that rollback is safe.

**Critical risk:** if the application has already created data referencing the VIP code via a foreign key, deleting VIP during a rollback may be blocked by the constraint or destroy related data if cascading is enabled. Never use a delete rollback blindly without analyzing dependencies.

For catalog codes, place a unique constraint on the code column. A unique constraint prevents creating two rows with the same code, though it does not make insert idempotent: a duplicate insert will fail, which is consistent with data protection mechanisms.

## 5. How to Declare Value Types in column

A Liquibase column offers several attributes to specify data types clearly. You should not put every value into value as plain text.

| Common attribute | Example | Purpose |
|---|---|---|
| **value** | ACTIVE | Character string |
| **valueNumeric** | 42 | Numeric value |
| **valueBoolean** | true | Boolean value formatted as supported by the DBMS |
| **valueDate** | "2026-11-19 09:30:00" | Date/time value converted by Liquibase |
| **valueComputed** | CURRENT_TIMESTAMP | SQL expression evaluated by the database, not a literal string |
| Omit column | Omit created_at | Let the database apply its default, if any |

Example illustrating multiple value types:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-02-insert-event-code
      author: platform-team
      changes:
        - insert:
            tableName: event_catalog
            columns:
              - column:
                  name: code
                  value: CUSTOMER_REGISTERED
              - column:
                  name: priority
                  valueNumeric: 10
              - column:
                  name: enabled
                  valueBoolean: true
              - column:
                  name: created_at
                  valueComputed: CURRENT_TIMESTAMP
~~~

This example runs only when the event_catalog table and its columns already exist, and the generated SQL is compatible with the DBMS. **valueComputed** instructs Liquibase to pass the expression to the database for evaluation, unlike **value: CURRENT_TIMESTAMP** (a literal string depending on context). Never inject untrusted user input into valueComputed.

Date/time values can be affected by time zones, DATE/TIMESTAMP types, and drivers. For business data requiring exact timestamps, explicitly define UTC rules, time zones, and representation. Do not rely on an ad-hoc default timestamp if your goal is to reproduce identical data across environments.

## 6. Inserting Multiple Rows: Multiple insert Changes or loadData?

One insert change typically adds one row, so for a few stable reference values you can write multiple insert changes in a single changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-03-insert-customer-categories
      author: customer-team
      comment: Initialize canonical customer categories.
      changes:
        - insert:
            tableName: customer_type
            columns:
              - column:
                  name: code
                  value: INDIVIDUAL
              - column:
                  name: display_name
                  value: Individual customer
              - column:
                  name: active
                  valueBoolean: true
        - insert:
            tableName: customer_type
            columns:
              - column:
                  name: code
                  value: BUSINESS
              - column:
                  name: display_name
                  value: Business customer
              - column:
                  name: active
                  valueBoolean: true
~~~

To roll back this block, **design an intentional rollback** rather than relying purely on seeing two insert changes. Those reference codes may already be in use after deployment; a rollback that deletes catalog entries is not always appropriate.

When you have dozens or thousands of rows from a CSV, writing numerous manual insert blocks makes the changelog verbose, hard to review, and error-prone. Liquibase provides **loadData** and **loadUpdateData** for file-based data, with different semantics and requirements. That option is worth considering for large reference datasets or when you have a clear sync strategy, provided you also verify unique keys, encoding, quoting, data types, reproducibility, and rollback.

**Do not mechanically use an insert changeset for millions of business records.** For large volumes, use a dedicated ETL/batch/migration job with checkpointing, observability, and lock control.

## 7. update: Conditional Modifications

Example updating the display name of a catalog code:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-04-rename-vip-label
      author: customer-team
      comment: Standardize VIP display name to match new branding.
      changes:
        - update:
            tableName: customer_type
            columns:
              - column:
                  name: display_name
                  value: Special customer
            where: "code = 'VIP'"
~~~

Liquibase generates the appropriate UPDATE statement for the database. The **where** clause determines which rows are modified.

You can update multiple columns in the same change:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-05-change-vip-status
      author: customer-team
      changes:
        - update:
            tableName: customer_type
            columns:
              - column:
                  name: display_name
                  value: Priority customer
              - column:
                  name: active
                  valueBoolean: true
            where: "code = 'VIP'"
~~~

If code is a unique key, the maximum scope is one row when data and constraints are valid. Without a unique constraint, or if where filters on a non-unique column, the actual affected row count may exceed expectations.

**Omitting where** means the UPDATE can affect every row in the table. Before reviewing a migration, the author must answer: "Which rows are allowed to be modified, and why does this condition select exactly that set?"

## 8. Backfill: Updating Legacy Data Before Tightening Constraints

A common data migration scenario is backfilling missing values. Suppose customer.status was recently added without NOT NULL yet:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-06-backfill-customer-status
      author: customer-team
      comment: Backfill ACTIVE for customers without a status.
      changes:
        - update:
            tableName: customer
            columns:
              - column:
                  name: status
                  value: ACTIVE
            where: "status IS NULL"
~~~

With the sample data from Section 3:

| id | status before | status after |
|---|---|---|
| 101 | NULL | ACTIVE |
| 102 | SUSPENDED | SUSPENDED |
| 103 | NULL | ACTIVE |

The critical piece is **where: "status IS NULL"**. Without where, customer 102's SUSPENDED value would be overwritten with ACTIVE, potentially altering permissions or business state.

A safer release sequence is usually:

1. Add the status column in a state compatible with the old application.
2. Deploy new code that knows how to read/write status, if parallel execution is needed.
3. Conditionally backfill legacy records.
4. Verify no violating records remain.
5. Only then add NOT NULL or other constraints in a new changeset.
6. Verify the application and rollback/forward-fix plan before closing the transition phase.

If the dataset is very large, backfilling with a single UPDATE can hold long locks, generate heavy WAL/binlog/redo volume, exceed timeouts, or cause replication lag. In that case, design checkpointed batches with monitoring and rate limiting instead of defaulting to a single update change.

## 9. How Precise Must WHERE Be?

**where** is a SQL condition string embedded into the UPDATE/DELETE statement. It is not a Java Stream filter expression. Its syntax must be valid for the target DBMS and match the real schema.

Some condition patterns to consider:

| Goal | Example where | What to verify |
|---|---|---|
| Update one catalog code | "code = 'VIP'" | Does code have a unique constraint? |
| Backfill missing values | "status IS NULL" | Are there empty strings '' or non-NULL sentinels? |
| Fix a fixed range | "id BETWEEN 1000 AND 1999" | Is this the exact record set across all environments? |
| Process legacy status | "status = 'PENDING_OLD'" | Are there business exceptions or spelling variants? |
| Delete test data | "source = 'TEST_FIXTURE' AND is_test = 1" | Does the condition reliably distinguish test from real data? |

These conditions are illustrative; column names and boolean literals vary by DBMS. **Never construct where by directly interpolating user-supplied data into the changelog.** A reviewed changelog is deployment configuration; if parameterization is needed, strictly control value sources and SQL injection risks, because text substitution is not automatically equivalent to a prepared statement.

Before any broad-impact UPDATE/DELETE, run a corresponding SELECT query against a copy of the data:

~~~sql
SELECT COUNT(*)
FROM customer
WHERE status IS NULL;
~~~

Only after checking row counts, inspecting sample rows, and verifying business constraints should you decide whether the operation is appropriate. Note that COUNT(*) can be expensive on large tables; in production, consider query plans and appropriate statistics tools.

## 10. delete: Deleting Records Conditionally

A changeset removing an experimental catalog record confirmed to be unused:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-07-delete-obsolete-code
      author: customer-team
      comment: Remove obsolete category code after verifying dependencies.
      changes:
        - delete:
            tableName: customer_type
            where: "code = 'LEGACY_UNUSED'"
~~~

**delete** removes matching rows. It does not drop tables or columns; it is a DML operation. However, deletion scope can propagate to other tables if the database defines **ON DELETE CASCADE** foreign keys, or be blocked if RESTRICT/NO ACTION foreign keys exist.

**Omitting where can delete every row in the table.** Such a changeset is only appropriate in explicit cases, such as clearing a disposable staging table after confirming the environment and verifying no retained data exists. In normal production migrations, omitting where is a review-blocking red flag.

Before deleting:

1. Identify the target record set using SELECT and verify the count.
2. Check foreign keys and dependent tables.
3. Check DELETE triggers, audit trails, soft-delete policies, and retention rules.
4. Assess the impact on currently running application versions.
5. Take a backup or snapshot if the data may need to be restored.
6. Test the migration on representative data and verify the actual affected row count.
7. Schedule the release window carefully if deletion causes locks or query degradation.

## 11. Hard Delete, Soft Delete, and Archiving Before Deletion

Not every "delete data" requirement should use a delete change.

**Hard delete:** removes rows from the table. Suitable for unused reference data or data explicitly permitted to be purged. Recovery requires a data backup or complete insert statements.

**Soft delete:** UPDATEs a column such as archived_at or active=false. The data remains present, and the application actively filters it out of primary queries. Useful when auditability, status rollback, or retention compliance is required.

**Archive/move:** transfers records to an archive table or another data store after verification before deleting. You must check integrity and recoverability; do not assume INSERT into an archive table is sufficient if the overall operation is not transactional on your DBMS.

Example of soft delete using update:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-08-disable-old-customer-type
      author: customer-team
      comment: Deprecate LEGACY_UNUSED code without deleting historical data.
      changes:
        - update:
            tableName: customer_type
            columns:
              - column:
                  name: active
                  valueBoolean: false
            where: "code = 'LEGACY_UNUSED'"
~~~

Soft delete also carries risk: if legacy application versions do not filter by active=false, the data can still surface. Code, queries, indexes, and business logic must be coordinated.

## 12. Data Rollback Is Harder Than Schema Rollback

A table creation can be rolled back with dropTable, but rolling back data is not simply reversing the change type name. Reverting an UPDATE or DELETE requires knowing **the values before the change**.

| Forward operation | Candidate rollback | Why can't it be done mechanically? |
|---|---|---|
| insert a new reference code | delete by unique key | The record may already be referenced or modified later |
| update a fixed display name | update back to known old value | Old values may differ across environments |
| backfill status for NULL rows | Restore snapshot of modified rows | Current data cannot tell which rows were originally NULL without prior state |
| delete reference rows | re-insert saved records | Requires all columns, keys, relationships, and original values |
| delete many business records | Restore backup/snapshot | Full records cannot be reconstructed from the where clause alone |

Example of a relatively controllable rollback when the team **knows for certain** a code is newly created by this changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-09-insert-new-channel
      author: platform-team
      changes:
        - insert:
            tableName: sales_channel
            columns:
              - column:
                  name: code
                  value: PARTNER
              - column:
                  name: description
                  value: Partner channel
      rollback:
        - delete:
            tableName: sales_channel
            where: "code = 'PARTNER'"
~~~

A prerequisite for safe rollback is that PARTNER did not exist prior to the migration and no dependent data was created afterward. If orders already use that channel, deletion can fail or cause data loss.

For conditional UPDATEs, **rollback should not simply set all rows back to NULL** unless there is exact proof that every modified row was originally NULL and no valid new writes occurred in that group. Otherwise, doing so can wipe out data created by the application after the migration.

## 13. Preconditions Help Verify State Before insert/update/delete

Preconditions enforce assumptions before Liquibase executes a changeset. For example, inserting the VIP code while rejecting execution if the code already exists:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-10-insert-vip-strict
      author: customer-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer_type
        - sqlCheck:
            expectedResult: "0"
            sql: >-
              SELECT COUNT(*)
              FROM customer_type
              WHERE code = 'VIP'
      changes:
        - insert:
            tableName: customer_type
            columns:
              - column:
                  name: code
                  value: VIP
              - column:
                  name: display_name
                  value: Priority customer
~~~

Here the team explicitly chose **HALT** instead of silently skipping. If a VIP record already exists with a different description, the pipeline must stop for investigation rather than masking data drift.

Options when a precondition fails:

- **HALT:** stop; appropriate when modifying data is not sufficiently safe.
- **WARN:** log a warning but does not replace verification; understand whether the changeset still executes in your version.
- **CONTINUE:** skip the changeset this time and re-evaluate on a future run.
- **MARK_RAN:** mark the changeset as processed even though changes did not execute. Use only when the expected target state is verified to actually exist.

MARK_RAN is not a safe "INSERT IF NOT EXISTS". If a row has a duplicate key with incorrect content, an existence-only check can prevent the data from ever being fixed while DATABASECHANGELOG reports the changeset is no longer pending.

For destructive UPDATE/DELETE operations, preconditions should guard **scope and prerequisites**. You can use sqlCheck to block execution if row counts exceed a threshold or if related foreign keys remain. However, adding preconditions does not replace transaction checks and real data verification.

## 14. Verifying Expected vs. Actual Row Counts

Before a data migration, define **verifiable outcomes**:

- Exactly one new VIP code exists with the expected display_name.
- Zero customer rows remain with status NULL.
- The LEGACY_UNUSED code no longer exists, and no dependent rows were lost.
- No changes occurred outside the intended record set.

Example post-backfill verification:

~~~sql
SELECT COUNT(*) AS missing_status
FROM customer
WHERE status IS NULL;

SELECT status, COUNT(*) AS amount
FROM customer
GROUP BY status;
~~~

Example post-insert verification for catalog data:

~~~sql
SELECT code, display_name, active
FROM customer_type
WHERE code = 'VIP';
~~~

Example pre-delete verification:

~~~sql
SELECT COUNT(*) AS candidates
FROM customer_type
WHERE code = 'LEGACY_UNUSED';
~~~

Liquibase does not automatically guarantee "exactly N rows affected" merely because a statement executed without error. Many UPDATEs can affect 0 rows and still succeed in SQL; that may be expected (data already in the target state) or a sign of a broken where clause.

In systems requiring exact row-count evidence, capture affected row counts or compare pre/post key sets using DBMS tools, migration logs, or automated tests. Avoid logging sensitive data or lists of personal identifiers in CI/CD logs.

## 15. How Do Idempotency and Reproducibility Differ?

**Idempotency** is the property that an operation can run repeatedly without producing unintended side effects. **Reproducibility** is the ability to arrive at the same expected state given the same changelog revision, configuration, and defined initial state.

Examples:

- UPDATE customer SET status='ACTIVE' WHERE status IS NULL is effectively idempotent with respect to that state: re-running generally does not alter rows already set to ACTIVE.
- INSERT customer_type (code='VIP') is not idempotent if running it again causes a unique key error, unless an appropriate mechanism handles it.
- DELETE ... WHERE code='LEGACY_UNUSED' may find zero rows to delete on a subsequent run, yet missing initial data and dependency impacts must still be considered.

Liquibase **normally does not re-run changesets already recorded** in DATABASECHANGELOG. Therefore, do not confuse "runs once because of history" with "SQL is safe when invoked multiple times." A changeset should still be designed defensively against accidental re-runs from operational actions, special attributes, or environments with lost history.

If environment A already had the VIP code before migration while B did not, they behave differently when running the same insert. To achieve reproducibility, clearly define initial state requirements, HALT/continue behavior, and data reconciliation policies. Never edit an already-deployed changeset to adapt to individual environments.

## 16. Changeset Ordering in Data Migrations

Data needs structure to live in; the schema needs compliant data before enforcing constraints. A Liquibase pipeline typically follows this order:

~~~text
001 — Create tables/columns (schema)
      |
      v
002 — Insert canonical catalog codes (insert)
      |
      v
003 — Backfill legacy data (update)
      |
      v
004 — Verify data completeness, zero violating values
      |
      v
005 — Add NOT NULL, CHECK, FOREIGN KEY (schema)
      |
      v
006 — Clean up legacy data after transition period (update/delete)
~~~

Numbers in filenames or IDs **do not automatically cause Liquibase to reorder changesets**: execution order is determined by the master changelog, include/includeAll, and changeset structure.

For rolling or blue-green deployments, account for old and new application versions running concurrently. For instance, if an older version still writes status=NULL after a backfill, a single pre-deploy UPDATE is insufficient. You may need temporary defaults, backward-compatible app logic, supplemental batches, and to tighten constraints only once old write paths are gone.

**Expand–migrate–contract** is a valuable strategy: extend the schema non-destructively, migrate data and code, and only then tighten constraints and remove old fields.

## 17. Data Migrations and DBMS Transaction Semantics

The insert/update/delete change types typically execute via DML statements generated by Liquibase. When the DBMS supports transactions for those operations and the changeset allows transactions, Liquibase generally attempts to apply them inside a transaction.

However:

- Mixing DDL and DML in the same changeset can exhibit different commit behavior across DBMSs.
- Triggers, stored procedures, foreign key cascades, and side effects can cause the actual affected rows to exceed the direct SQL target.
- A large-table UPDATE can hold prolonged locks, trigger deadlocks, or degrade application latency.
- Long transactions generate heavy WAL/redo/undo volume, impacting log storage, replication, and backups.
- runInTransaction: false can leave a changeset partially applied if one statement succeeds and a subsequent one fails.

Never blindly set runInTransaction: false just to bypass a timeout. Understand the root cause and build a dedicated batch migration for large datasets. For critical data, verify atomicity and rollback behavior on the **exact DBMS/version** used in production.

## 18. Large Datasets: Avoid Unplanned Full-Table UPDATE/DELETE

Suppose tens of millions of customers need status normalization. A full-table update changeset can prolong deployment time and impact live traffic. Questions to answer:

1. Is there an index supporting the where condition?
2. What is the estimated number of rows to modify?
3. Will the operation exceed the deployment timeout?
4. Will it fire triggers, auditing, or extra replication overhead?
5. Can it be chunked into batches over a stable key?
6. How will you know which batches completed if the job is interrupted?
7. How will you ensure running code does not write back legacy data?
8. Are there business requirements around update ordering or eligible records?

For large problems, options include splitting into multiple validated scoped changesets or using a batch/ETL job with checkpointing and monitoring. Liquibase can still manage schema changes and transition milestones, but not every data migration belongs inside one giant UPDATE.

Avoid chunking by assumed ID ranges if those ranges are unstable or prone to gaps/misses. When using watermarks/checkpoints, clearly define idempotency, the target snapshot, and concurrent-write detection.

## 19. Cross-Environment Differences and Reference Data

Catalog data like customer_type should generally stay consistent across development, test, staging, and production. Business data in customer does **not** need to be identical.

| Data Type | Examples | Typically Appropriate Management |
|---|---|---|
| Reference/master data | Customer type codes, canonical statuses | Reviewed changesets, stable keys, presence checks |
| Configuration data | Feature flags or business thresholds | Separate environment-specific values with clear owners |
| Test fixtures | Fake users, fake orders | Run only in test environments with proper filters and guards |
| Transactional data | Real transactions, customers, payments | Controlled migration, security controls, bounded scope |
| Derived data | Summary tables, caches | Evaluate rebuilding instead of always updating row-by-row |

Never put production personal data into changelogs or fixtures. Do not rely solely on setting context: test to keep test data out of production: depending on Liquibase semantics, **a changeset with a context may still be evaluated if no context filter is passed**. If you use required contexts, labels, or dbms filters, verify the exact deployment configuration.

Shared catalog codes must remain consistent across environments. Avoid using sequences or auto-generated IDs as cross-system reference keys when environments may assign different numbers; unique, immutable business keys yield far more reproducible migrations.

## 20. Sensitive Changes: Data Privacy, Auditing, and Security

Data migrations can read or write sensitive data even when the changelog only contains abstract statements.

Principles:

- Use a migration account with least-privilege permissions; do not grant full DBA privileges for routine updates.
- Never hardcode credentials, tokens, personal identification numbers, or real data dumps in YAML/SQL.
- Never print full rows containing PII into CI logs as proof of migration success.
- Check retention and deletion/archival policies before executing delete.
- Determine whether the operation affects audit logs, CDC, triggers, reports, or downstream systems.
- Ensure deleted records are either recoverable or legally cleared for permanent deletion.
- Retain records of approvals, commits, artifacts, execution logs, and verification results.

If data requires anonymization or re-hashing, distinguish security migrations from plain string replacements. Encryption/hashing involves strict requirements around algorithms, salts, rotation, and verifiability; do not write an ad-hoc update change without a dedicated security design.

## 21. Common Errors with insert/update/delete

| Symptom | Likely Cause | Resolution |
|---|---|---|
| insert fails with duplicate key | Code already exists or unique constraint violated | Compare keys, current content, and reconciliation policy; do not arbitrarily delete old data |
| insert fails with NOT NULL | Required column missing or lacks default | Check actual schema and columns list |
| Wrong boolean/date values | Used value instead of valueBoolean/valueDate, or DBMS differences | Declare explicit types and test on target DBMS |
| update affects too many rows | Missing where or overly broad condition | Halt and verify scope, counts, and affected data |
| update affects zero rows | No matching rows, wrong where, or data already in new state | Verify with SELECT and business expectations |
| delete wipes entire table | Missing where | Enforce reviews, mandatory conditions, and backups |
| delete fails on foreign key | Rows still referenced by other tables | Investigate dependencies; choose soft delete or transition strategy |
| delete removes extra data | Cascade or trigger | Inspect DDL and test on a copy with data |
| update rollback fails to restore properly | Prior values were not saved | Design snapshots or forward fix; avoid blind bulk resets |
| Staging succeeds but production fails | Different input data, scale, permissions, or constraints | Test on representative dataset and verify preconditions |
| Migration completes yet schema drifts | Missing DDL, wrong changeset order, data violates constraints | Inspect master changelog, DATABASECHANGELOG, and live schema |
| Old changeset reports checksum mismatch | Migration content was edited after deployment | Compare old revision and create a new changeset for subsequent changes |
| Slow Spring Boot startup | Locks/transactions from large data migration | Separate migration job and monitored batching; evaluate deployment model |
| Table not found | Wrong schemaName/defaultSchema or table not created yet | Check database, schema, and include order |

Never resolve errors by manually editing DATABASECHANGELOG, deleting history rows, or altering EXECTYPE to force re-execution. First identify the id/author/FILENAME, actual schema, transaction state, and affected data.

## 22. Spring Boot and CI/CD Integration

With Spring Boot, Liquibase can read changelogs from the classpath on application startup:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
~~~

Datasource configuration must be supplied separately and securely. The insert/update/delete change types are processed in the same changelog alongside schema changesets.

There are two models:

**Application runs migrations on startup:** suitable for some small apps or tightly coordinated environments. The risk is that a large data update can extend startup times and complicate multi-replica rollouts.

**Pipeline runs migrations separately:** a Liquibase CLI/Maven/Gradle job runs validate, status, updateSQL, and update before or during a controlled release stage. Only after completion and schema/data verification is the compatible application deployed. Disable automatic startup execution in Spring Boot if the pipeline is designated as the migration owner for that environment.

A solid CI/CD workflow:

1. Pin Liquibase version, JDBC driver, and changelog revision.
2. Verify target database, schema, permissions, DBMS type, and secret configuration.
3. Review every insert/update/delete, especially WHERE clauses and rollbacks.
4. Run validate; check status against the target database.
5. Generate planned SQL via updateSQL or the equivalent tool command.
6. Test on both a fresh database and a populated clone of the previous release.
7. Verify record sets, constraints, and application impact.
8. Run update upon approval.
9. Reconcile DATABASECHANGELOG, live data, and logs.
10. Archive release records, rollback/forward-fix details, and post-verification results.

Successful validate does not guarantee WHERE selects the right rows in production. UpdateSQL lets you review generated SQL without executing it, so it does not replace real data verification.

## 23. Hands-On Lab: Verified insert, update, and delete

Goal: practice three independent data changes on a test database. **Do not use a production database.**

### Step 1 — Prepare Schema and Data

Create the two tables customer_type and customer with the columns described in Section 3. Insert at least three customers: two rows with NULL status and one row with SUSPENDED. If deploying via Liquibase, create the tables in a schema changeset first before inserting data.

### Step 2 — insert Reference Code

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-insert-vip
      author: lab-team
      comment: Add VIP code for test scenarios.
      changes:
        - insert:
            tableName: customer_type
            columns:
              - column:
                  name: code
                  value: VIP
              - column:
                  name: display_name
                  value: Priority customer
              - column:
                  name: active
                  valueBoolean: true
      rollback:
        - delete:
            tableName: customer_type
            where: "code = 'VIP'"
~~~

Verify there is exactly one VIP row, with the accurate display value and no duplicate codes. On a test database without a VIP row, the first run must insert the record.

### Step 3 — update Customers Without a Status

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-002-backfill-status
      author: lab-team
      comment: Backfill status only for rows that are still NULL.
      changes:
        - update:
            tableName: customer
            columns:
              - column:
                  name: status
                  value: ACTIVE
            where: "status IS NULL"
~~~

Verify that ids 101 and 103 become ACTIVE, while id 102 remains SUSPENDED. Note that an exact rollback of this step requires a snapshot/set of affected keys; you cannot blindly reset all ACTIVE statuses to NULL without risking corruption of valid data.

### Step 4 — Soft Delete Before Hard Delete

Suppose an unused test code LEGACY_UNUSED exists with no dependent rows. First update active=false via update and verify application/relationship behavior. Only when confirmed unused, apply the delete changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-003-remove-obsolete-code
      author: lab-team
      comment: Delete test data confirmed to have no remaining dependencies.
      changes:
        - delete:
            tableName: customer_type
            where: "code = 'LEGACY_UNUSED'"
~~~

If that record does not exist, DELETE may delete zero rows and still succeed. Evaluate whether that outcome is acceptable using your pre-defined verification criteria.

### Step 5 — Execute and Reconcile History

Run Liquibase against a test database with a changelog containing the three changesets in exact order:

~~~text
validate
status
updateSQL / update-sql
update
status
~~~

Command names may vary by CLI or Maven/Gradle plugin and Liquibase version. After update, query DATABASECHANGELOG to inspect id, author, filename, checksum, timestamp, and EXECTYPE. Verify VIP data, customer statuses, and LEGACY_UNUSED using SELECT.

### Step 6 — Test Different Initial States

Test on a second database that already contains a VIP code with a different description. Observe that insert may be blocked by a unique constraint. This is a **lesson in preconditions**, not a bug to hide with MARK_RAN or by deleting existing data. Compare against a changeset using an explicit HALT precondition and decide how to handle drift.

Test a database with fewer rows and another with more NULL rows to evaluate UPDATE impact. Then incorporate this into your upgrade test plan before releasing to live systems.

## 24. Data Migration Release Checklist

- [ ] Operation is clearly insert, update, or delete, with a clear business purpose.
- [ ] Target tables/columns exist in the right schema.
- [ ] Values use proper typed attributes (value, valueNumeric, valueBoolean, valueDate, valueComputed).
- [ ] insert has appropriate business keys or duplicate-prevention constraints.
- [ ] update/delete have reviewed where clauses; no unintended full-table impact.
- [ ] Expected row counts and sample data verified with read-only queries.
- [ ] Foreign keys, triggers, cascades, auditing, and downstream systems evaluated.
- [ ] Soft delete/archive considered before hard delete.
- [ ] Rollback has sufficient original data and does not lose newer writes.
- [ ] If rollback is unsafe, backup and clear forward-fix/runbook exist.
- [ ] Preconditions do not mask drift with unverified MARK_RAN.
- [ ] Backfills are ordered properly before tightening NOT NULL or constraints.
- [ ] Concurrent old and new apps accounted for during rolling deployments.
- [ ] Large migrations have a batch/lock/timeout/replication plan.
- [ ] Changelog keeps the same revision across environments while config/secrets are separated.
- [ ] No sensitive data or production fixtures embedded in changelogs.
- [ ] Validated, checked status, and reviewed generated SQL.
- [ ] Tested on target DBMS in a test environment with representative data.
- [ ] Reconciled DATABASECHANGELOG and live data after update.
- [ ] Did not edit deployed changesets; new changes use new changesets.

**Remember:** **insert** adds records, **update** modifies records, and **delete** removes records. They enable versioned data migration history in Liquibase, but they do not automatically guarantee a correct WHERE clause, preservation of prior data on rollback, or identical initial states across environments. A reliable migration must be designed with explicit preconditions, row-count and business-invariant verification, immutable changelogs, and controlled deployment with Spring Boot or CI/CD.
