# Migration Failures Due to Data, Constraints, or Dependencies

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a migration fails due to data, constraints, or dependencies, the primary task is identifying **which condition prevented the changeset from completing and what state the database is currently in**.

Messages such as duplicate key, cannot insert NULL, foreign key violation, or relation does not exist typically indicate only the point of failure. They do not answer whether earlier DDL committed, which rows were updated, whether the changeset was recorded in `DATABASECHANGELOG`, or whether retrying is safe.

A sound remediation process must be evidence-based: read the root error, confirm the exact database and changeset, inspect history alongside physical state, locate violating rows, fix according to business rules, and only then re-run. Never delete Liquibase history or rerun the entire migration reflexively.

## 1. Classify the Error Before Fixing

A migration can fail at many stages. Proper classification prevents fixing the wrong layer.

| Stage | Common Symptoms | What to Verify |
|---|---|---|
| Reading changelog | YAML/XML/JSON parse error, include not found | Syntax, encoding, paths, and resources |
| Runtime initialization | Cannot load driver/extension, class not found | Dependencies, classpath, versions |
| Database connection | Authentication failed, timeout, connection refused | URL, network, TLS, credentials, DB availability |
| Lock acquisition | Waiting for changelog lock | Another runner, transaction, or lingering lock |
| Precondition | Preconditions failed or errored | Data/schema conditions, `onFail`/`onError` |
| SQL execution | Constraint violation, syntax error, permission denied | SQL, data, DBMS, privileges, and dependencies |
| Recording history | Error writing `DATABASECHANGELOG` | Metadata schema, privileges, connection, and DDL state |
| Application startup | Spring context fails to initialize, startup timeout | Liquibase bean, initialization order, DataSource |

Do not start by editing changelogs when the real fault is an unreachable database. Conversely, rotating credentials will not fix a duplicate key or foreign key violation.

### 1.1. Collect Minimum Evidence

Before intervening, record:

- Environment, database/catalog, schema, and DBMS/version.
- Application version, migration artifact, and Liquibase version.
- Root changelog, changeset `id`, `author`, and `filename`.
- Active context, label, DBMS filter, and properties.
- Start/end timestamps and deployment/job ID.
- Root JDBC/DBMS error and related SQL statement if logged.
- Which changesets completed prior to the failure.
- Current `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` rows.
- Whether related data/objects already exist or changed.

Redact logs before sharing. Never paste passwords, tokens, JDBC URLs containing credentials, or personal data into tickets.

### 1.2. Confirm the Exact Target

A system may have multiple DataSources, databases, or schemas. Before reading history, confirm which connection Liquibase actually uses. Querying the wrong database can lead you to believe a changeset never ran when it already ran on another target.

In Spring Boot, inspect the DataSource/qualifier and root changelog of the Liquibase bean. In CLI or CI/CD, inspect defaults files, environment variables, profiles, contexts, and the resolved target.

## 2. Understanding Changeset State After a Failure

Liquibase tracks changesets in `DATABASECHANGELOG`. Each history row typically stores `id`, `author`, `filename`, checksum, execution timestamp, and execution type. This table is crucial evidence, yet it does not replace inspecting the actual schema and data.

### 2.1. Three States to Distinguish

| Scenario | Meaning | Action |
|---|---|---|
| Changeset not in history, database unchanged | Likely never executed or stopped before SQL | Fix root cause and rerun once prerequisites are ready |
| Changeset not in history, yet database partially changed | Likely auto-commit DDL or non-transactional SQL | Inspect catalog/data; complete or clean up partial state cleanly |
| Changeset already in history | Liquibase recorded the corresponding execution type | Do not rerun by deleting history; verify postconditions and add a new changeset if fixes are needed |

Never infer the database is untouched solely because the changeset is missing from `DATABASECHANGELOG`. Some DBMSs auto-commit DDL; changesets may use `runInTransaction=false`; or an SQL sequence may partially complete prior to failing.

### 2.2. Transactions Differ Across DBMSs

Liquibase usually runs changesets inside a transaction by default when supported by the DBMS. However, DDL rollback capability depends on the engine and statement. Certain DDL statements auto-commit or cannot execute inside a transaction block.

Therefore, after a failure:

1. Check whether the changeset sets `runInTransaction=false`.
2. Check whether the DBMS supports transactional DDL for that statement.
3. Inspect which objects were created/altered/dropped.
4. Inspect how far data updates progressed.
5. Check whether the changeset was recorded in history.
6. Only then decide among retry, repair, rollback, or forward-fix.

### 2.3. Never Edit DATABASECHANGELOG Directly to Bypass Errors

Never delete history rows, edit `MD5SUM`, or insert fake rows to trick Liquibase into believing a migration ran. Doing so destroys deployment auditability and causes the database to diverge from the changelog.

If history restoration is ever required after an extraordinary incident, follow a reviewed procedure, back up evidence, and verify database state. Usually, fixing the root cause and running pending changesets—or creating a forward-fix changeset—is far easier to audit.

## 3. Read DBMS Errors Rather Than Stopping at Liquibase Messages

Liquibase error messages typically wrap JDBC exceptions. The highest diagnostic value often lies in nested exceptions, `SQLState`, or vendor error codes.

Example:

~~~text
Migration failed for changeset orders/045-add-customer-fk.yaml
Reason: liquibase.exception.DatabaseException
Caused by: SQLIntegrityConstraintViolationException
Message: foreign key constraint violated
SQL: ALTER TABLE ...
~~~

Look for:

- Changeset `id` and `filename`.
- Actual SQL statement.
- DBMS error code/`SQLState`.
- Constraint or object name.
- Offending key values if reported by the DBMS.
- Transaction/connection state.
- First log line and deepest root cause.

Do not copy only the `Migration failed` line. Read deep enough in the stack trace to tell whether the error originated in the parser, Liquibase, the JDBC driver, or the database engine.

### 3.1. Distinguish Data Errors from Privilege Errors

For example, `permission denied for table orders` is a privilege error; `violates check constraint` is a data error. They require completely different remedies.

Never grant owner/superuser privileges just to bypass a constraint error. Never drop a constraint to work around a privilege error. Preserve data invariants and grant exact minimal privileges.

## 4. Migration Fails Due to NOT NULL

Common error when adding or enforcing `NOT NULL`:

~~~text
ERROR: column "delivery_status" contains null values
~~~

Cause: rows still contain `NULL` in the column being made mandatory, or an active writer continues inserting `NULL` while the migration runs.

### 4.1. Count Violating Rows

PostgreSQL example:

~~~sql
SELECT COUNT(*) AS null_count
FROM app.orders
WHERE delivery_status IS NULL;
~~~

To inspect sample records:

~~~sql
SELECT id, created_at, status
FROM app.orders
WHERE delivery_status IS NULL
ORDER BY id
LIMIT 100;
~~~

Do not stop at the count. Identify which data segments are missing values, what produces them, and what business-valid values belong there.

### 4.2. Find Writers Still Producing NULL

Inspect all write sources:

- Older API/service versions.
- Batch imports and scheduled jobs.
- Message consumers.
- Operational scripts.
- External integrations.
- Triggers or stored procedures.
- Another application sharing the database.

If you backfill without stopping new `NULL` writes, the count may drop and climb right back up. Deploy compatible writers first, or use DBMS-appropriate database guards on new writes.

### 4.3. Backfill According to Business Rules

Example updating rows that can be deterministically derived:

~~~sql
UPDATE app.orders
SET delivery_status = 'PENDING'
WHERE delivery_status IS NULL
  AND status = 'CREATED';
~~~

`PENDING` here is purely illustrative. Never assign the same default to every row if true status depends on business history. For rows that cannot be inferred, perform mapping, reconcile against authoritative sources, or route through an exception-handling workflow.

On large tables, batch the backfill and commit incrementally. Track checkpoints, count processed rows, and monitor duration and replication lag. Make `UPDATE` predicates idempotent—for instance, updating only rows still `NULL`—so retries do not overwrite newer application updates.

### 4.4. Verify Before Enforcing

After backfilling, run exact verification queries. Also check any temporary constraints if used. If the database supports `CHECK NOT VALID`/`VALIDATE`, understand engine semantics: some mechanisms skip checking legacy rows on creation while enforcing all new `INSERT`/`UPDATE` statements. An `UPDATE` on an old row may trigger re-validation even when modifying a different column.

Enforce `NOT NULL` only when:

- Existing data satisfies the invariant.
- All required writers are compatible.
- No legacy jobs are still running.
- A lock and timeout plan is in place.
- Tested on a representative DBMS/version.

## 5. Migration Fails Due to UNIQUE or Duplicate Keys

Common error:

~~~text
duplicate key value violates unique constraint
~~~

This can arise when adding a `UNIQUE` constraint/index or inserting seed data. Typical causes include duplicate legacy data, collation/normalization treating two values as equal, or concurrent writers creating the same key.

### 5.1. Locate Duplicates

Example checking email addresses:

~~~sql
SELECT lower(email) AS normalized_email, COUNT(*) AS row_count
FROM app.customers
WHERE email IS NOT NULL
GROUP BY lower(email)
HAVING COUNT(*) > 1
ORDER BY row_count DESC;
~~~

This example assumes business rules treat emails case-insensitively. Use the exact normalization, collation, and `NULL` rules of your DBMS. Query duplicates using the exact expression the unique index enforces; a plain `GROUP BY` on the raw column can miss collisions.

### 5.2. Pick the Canonical Record and Reassign References

Never blindly delete duplicate rows. First:

1. Define criteria for the canonical record.
2. Find child tables referencing each duplicate record.
3. Repoint references to the canonical record if business rules allow.
4. Reconcile data differences and maintain an audit trail.
5. Confirm writers no longer create new duplicates.
6. Re-run duplicate checks.
7. Create the `UNIQUE` constraint/index once data is clean.

If both records must be kept because they represent distinct entities, fix the key model or uniqueness rule. Never force valid distinct data into an incorrect constraint.

### 5.3. Race Condition Between Checking and Creating UNIQUE

A duplicate query returning zero does not guarantee no new duplicate is written before the index/constraint builds. Coordinate writers, temporary locks/constraints, or DBMS-specific unique build mechanisms to close the race window.

In PostgreSQL, `CREATE UNIQUE INDEX CONCURRENTLY` can be used in a controlled procedure; if violating data arrives during the build, the operation fails and leaves behind an `INVALID` index. Inspect the catalog before retrying.

## 6. Migration Fails Due to FOREIGN KEY

Foreign key errors typically look like:

~~~text
insert or update on table "orders" violates foreign key constraint
Key (customer_id)=(...) is not present in table "customers"
~~~

Two main scenarios exist:

- Legacy rows in the child table reference nonexistent parent keys.
- Concurrent writes during migration introduce new orphan rows.

### 6.1. Find Orphan Rows

Example:

~~~sql
SELECT o.id, o.customer_id
FROM app.orders o
LEFT JOIN app.customers c ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL
ORDER BY o.id
LIMIT 100;
~~~

Total count:

~~~sql
SELECT COUNT(*) AS orphan_count
FROM app.orders o
LEFT JOIN app.customers c ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
~~~

On large tables, anti-joins can be expensive. Ensure suitable indexes exist and test on a representative environment. A query limited to 100 rows shows samples, yet does not prove total orphans equal zero.

### 6.2. Resolve Orphans According to Business Rules

Options may include:

- Restoring parent records from an authoritative source.
- Correcting `customer_id` to the valid key after reconciliation.
- Setting `NULL` if the relationship is genuinely optional and the schema permits it.
- Moving rows into an audited quarantine workflow.
- Halting migration if valid relationships cannot be determined.

Never insert fake parent rows or delete valid child rows just to make FK validation pass.

### 6.3. Foreign Key Rollout Sequence

A common sequence:

1. Ensure the parent table and `PRIMARY KEY`/`UNIQUE` key exist.
2. Verify data types and schemas of both columns match.
3. Create an index on the foreign key column if needed by workload/DBMS.
4. Prevent new writers from creating orphans.
5. Clean up existing orphans.
6. Add the FK using the mode appropriate for your DBMS.
7. Validate existing data if the engine supports splitting validation.
8. Verify constraint metadata shows `validated`.

In PostgreSQL, `ADD FOREIGN KEY ... NOT VALID` followed by `VALIDATE CONSTRAINT` separates legacy data validation from locking new writes. Never apply that syntax to other DBMSs without verifying support.

## 7. Migration Fails Due to CHECK Constraint

A `CHECK` constraint fails when values fall outside the permitted domain, for example:

~~~sql
ALTER TABLE app.orders
ADD CONSTRAINT ck_orders_total_nonnegative
CHECK (total_amount >= 0);
~~~

If legacy rows have negative `total_amount`, adding the constraint directly fails.

Locate violating rows:

~~~sql
SELECT id, total_amount
FROM app.orders
WHERE total_amount < 0
ORDER BY id
LIMIT 100;
~~~

Before fixing, determine whether negative numbers are corrupt data or carry valid business meaning such as refunds or adjustments. Perhaps the model needs a separate reversal transaction rather than forbidding negatives.

In PostgreSQL, `CHECK ... NOT VALID` allows adding the constraint without scanning legacy rows immediately, then cleaning up data and running `VALIDATE`. Note that `UPDATE`s on legacy rows still must satisfy the new `CHECK`. Design backfills and compatible writers before enabling the constraint.

## 8. Migration Fails Due to Data Type Conversion

Type conversion errors frequently happen when converting `VARCHAR` to `INTEGER`/`DATE`/`DECIMAL`, narrowing lengths, or altering precision/scale.

Example:

~~~sql
ALTER TABLE app.orders
ALTER COLUMN external_code TYPE BIGINT
USING external_code::BIGINT;
~~~

The statement above uses PostgreSQL syntax. It fails if any value cannot be cast, overflows range, or has an invalid format.

### 8.1. Find Unconvertible Values

In PostgreSQL, test format with a pattern prior to casting, for example:

~~~sql
SELECT id, external_code
FROM app.orders
WHERE external_code IS NOT NULL
  AND external_code !~ '^[0-9]+$'
ORDER BY id
LIMIT 100;
~~~

Regex only checks digit characters; you must also check `BIGINT` range limits, signs, and leading zeros. If `external_code` is an identifier code, casting to a numeric type strips leading zeros and alters its meaning. Never convert types merely because current strings look numeric.

### 8.2. Use a New Column for Risky Conversions

For large tables or complex conversions, consider:

1. Add a new column with the target type.
2. Deploy application dual-writes or compatible reads.
3. Backfill the new column in batches.
4. Reconcile old and new values.
5. Switch consumers to the new column.
6. Enforce constraints on the new column.
7. Retain the old column during the compatibility window.
8. Drop the old column in a later release.

This takes more time, yet avoids full-table rewrite risk and lets you inspect values prior to cutover.

## 9. Migration Fails Due to Seed Data or loadData

Seed data can violate `UNIQUE`, `FK`, `NOT NULL`, or `CHECK` constraints. Additionally, CSV files may have mismatched headers, encodings, delimiters, quotes, or column ordering.

Check:

- File is packaged properly at the right version.
- Headers match column mappings.
- UTF-8 encoding and special characters are intact.
- `NULL`, empty strings, and default values are distinguished accurately.
- Referenced lookup data was loaded beforehand.
- Unique keys do not collide with existing rows.
- Whether the seed changeset needs to be idempotent.

Reference data example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: reference-010-seed-order-status
      author: database-team
      changes:
        - loadData:
            schemaName: app
            tableName: order_status
            file: data/order-status.csv
            relativeToChangelogFile: true
            encoding: UTF-8
            separator: ","
~~~

If re-running seed data triggers duplicates, check whether the changeset already ran and where existing rows originated. Never delete history rows to force `loadData` to rerun. For repeatedly updated reference data, design `loadUpdateData` or upsert patterns per DBMS capabilities and business rules; still verify keys and side effects.

## 10. Migration Fails Due to Object Dependencies

A changeset can depend on a table, column, sequence, view, function, trigger, type, extension, or privilege created earlier.

Example errors:

~~~text
relation "customers" does not exist
column "customer_code" does not exist
function normalize_code(...) does not exist
permission denied for schema app
~~~

### 10.1. Check Changelog Ordering

The root changelog must load changesets in dependency order:

~~~text
Create schema
    |
    v
Create parent table / primary key
    |
    v
Create child table
    |
    v
Create supporting index
    |
    v
Load or backfill data
    |
    v
Add and validate foreign key
    |
    v
Create view / trigger / dependent function
~~~

This diagram is illustrative; exact ordering depends on the DBMS and object types. A view may require a function first; a trigger requires both table and function; an FK requires a parent key; seed data requires the target table.

### 10.2. Check include/includeAll

If the root changelog includes the wrong path or `includeAll` loads files in an unexpected order, dependencies may not exist yet when a changeset runs.

Check:

- Actual configured root changelog.
- All include paths exist inside the artifact.
- Whether child files include additional files.
- Whether `includeAll` picks up out-of-scope files.
- Whether filenames and sort order are deterministic.
- Whether included files have the expected `context`/`label`/`dbms` filters.

Do not assume numbered filenames guarantee order if `includeAll`, filters, or directory layouts vary across artifacts.

### 10.3. Dependencies on Schema/Search Path

A table existing in another schema can still be reported missing if `search_path`/default schema is wrong. Specify `schemaName`/`catalogName` explicitly where appropriate and verify the actual connection.

In PostgreSQL, check `current_database()`, `current_schema()`, and `search_path`. In other DBMSs, inspect the equivalent catalog/session metadata. Never rename objects before confirming the target schema.

### 10.4. Dependencies on Extensions and Privileges

A changeset may require a DBMS extension, function, or object creation privileges. If an extension is not installed, check version, owner, and installation privileges. If `permission denied` occurs, identify the exact privilege needed; avoid granting full DBA rights for routine migrations.

## 11. Circular Dependencies and Multi-Step Changes

Some models contain circular references: table A references B and B references A; views depend on other views; triggers invoke functions referencing other tables.

Do not try to create every constraint inside the initial table-creation step if the referenced object does not exist yet. You can:

1. Create all tables and primary keys first.
2. Load or transform required data.
3. Add FKs after both tables exist.
4. Create views/functions in dependency order.
5. Validate constraints last.

Circular relationships may require temporarily allowing `NULL`, deferrable constraints if supported by the DBMS, or splitting write workflows. Clarify business semantics and test engine behavior before choosing.

## 12. Context, Label, and DBMS Filters Skipping Dependencies

A changeset creating a parent table may be excluded by a `context`/`label`, while a changeset creating an FK is still selected. The result is a missing-object error even though the file is included properly.

When investigating:

- Inspect context/label flags passed to the exact `update` command.
- Inspect `context`/`label` declarations in changelogs and changesets.
- Inspect `dbms` filters.
- Confirm Spring Boot profiles and environment variables.
- Compare SQL preview from the exact artifact/config.
- Determine whether the filtered-out changeset was intentional or a configuration bug.

Never strip filters just to force a run through if they protect test data or other environments. Fix selection configuration within approved scope.

## 13. Precondition Failed or Evaluated Incorrectly

Preconditions check conditions prior to running a changeset, such as whether a table exists, a column is present, or an SQL query returns an expected result.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-070-add-customer-index
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: customer_id
      changes:
        - createIndex:
            schemaName: app
            tableName: orders
            indexName: idx_orders_customer
            columns:
              - column:
                  name: customer_id
~~~

If a precondition fails, read exactly which condition failed. `schemaName` might be wrong, the connection might point to another database, the object might not be included yet, or an earlier changeset was filtered out.

### 13.1. Distinguishing onFail and onError

- `onFail` applies when the precondition runs cleanly yet evaluates to false.
- `onError` applies when an error occurs while evaluating the precondition, such as an unexecutable query.

Common behaviors include `HALT`, `WARN`, `CONTINUE`, and `MARK_RAN` depending on scope/Liquibase configuration. Understand the exact behavior of your version and where the precondition is declared.

For mandatory migrations, `HALT` safely stops when assumptions fail. `WARN` lets execution continue; use it only if deliberately designed and reviewed. `CONTINUE` skips the changeset in the current run. `MARK_RAN` records the changeset as ran without executing its changes; it never creates missing objects.

### 13.2. Never Use MARK_RAN to Mask Dependency Errors

If a parent table or mandatory constraint is missing, `MARK_RAN` makes history appear complete while the schema remains broken. Use `MARK_RAN` only when the migration truly does not need to run because the verified postcondition already exists—never to skip a missing change.

### 13.3. SQL Checks Must Have Reasonable Cost

SQL preconditions can run every time Liquibase evaluates the changelog depending on configuration. A `COUNT(*)` over a table with hundreds of millions of rows can stall startup. Prefer metadata/catalog checks or native constraint validation when appropriate; run heavy data queries in planned, load-measured verification steps.

## 14. Dependencies and Database Privileges

A dependency error is sometimes actually a privilege error:

- Missing `USAGE` privilege on a schema.
- Missing `CREATE` privilege in a schema.
- Missing `ALTER`/`DROP` privilege on an object.
- Missing privilege to create extensions or functions.
- Missing write privilege on `DATABASECHANGELOG`/`LOCK`.
- Object owned by a different owner and migration user lacks rights.

Check the connection's effective principal, role memberships, schema owner, and grants. Grant exact privileges on the exact schema/objects. Avoid bulk ownership changes or granting superuser without understanding the impact.

### 14.1. Separating Migration and Runtime Privileges

The migration user may need DDL privileges, while the runtime user only needs business DML privileges. If migrations run on Spring Boot startup, clarify which DataSource Liquibase uses and which DataSource serves application requests.

Separating credentials reduces blast radius if the application is compromised. Inject secrets at runtime and never store them in changelogs, committed properties, or logs.

## 15. Liquibase Reports Checksum or Already-Run Changeset Errors

When an already-deployed changeset is edited, it triggers a checksum mismatch. While not directly a data error, it halts `update` before reaching subsequent changesets.

Investigate:

1. Read `id`, `author`, `filename`, and checksum in `DATABASECHANGELOG`.
2. Compare against the file in the running artifact.
3. Identify which environments already deployed the changeset.
4. Check whether the edit was intentional or outside process.
5. Restore released content or create a new changeset as required.

Never edit historical changesets to fix current data. Create a new changeset or forward-fix procedure. Never run `clear-checksums` before determining root cause and impact.

### 15.1. File Path Is Part of Identity

Liquibase typically identifies changesets by `id`, `author`, and logical file path. Moving a changelog or changing its path alters identity unless `logicalFilePath` is preserved appropriately. When an error claims a changeset never ran yet the database already holds its objects, check `filename`/path and history before adding DDL again.

## 16. Distinguishing SQL Errors from Partial State

This is the most critical step before retrying.

Suppose a changeset contains:

~~~sql
CREATE TABLE app.invoice (...);
CREATE INDEX idx_invoice_customer ON app.invoice(customer_id);
ALTER TABLE app.invoice ADD CONSTRAINT fk_invoice_customer ...;
~~~

If the first and second statements committed while the third failed, the database may have the table and index yet lack the FK. This outcome depends on DBMS and changeset transaction behavior.

### 16.1. Partial Execution Inspection Workflow

- Check whether the table exists.
- Check column definitions, defaults, and nullability.
- Check whether indexes exist and are valid.
- Check whether constraints exist and are validated.
- Check how far data inserts/updates progressed.
- Check whether history has a matching row.
- Determine which statements committed.

Never check object names alone. Compare actual definitions against changelog intent.

### 16.2. Retry Decision Table

| Physical State | Remedy |
|---|---|
| No changes applied | Fix cause and retry when safe |
| Object already exists accurately | Verify origin and use a reviewed repair/adjustment changeset |
| Object exists with wrong definition | Plan `ALTER`/replacement with backups and testing |
| Invalid index | Clean up or rebuild invalid index per DBMS before retrying |
| Data partially transformed | Resume idempotent backfill or restore from checkpoint |
| Changeset in history yet postconditions wrong | Inspect execution type; create a forward-fix rather than deleting history |

If a changeset contains multiple statements that could partially apply, consider splitting future changes into smaller changesets. For already-released changesets, never edit history across environments without assessing checksums and each database's state.

## 17. Locks and Timeouts During Migration Failures

Migrations can stall waiting on `DATABASECHANGELOGLOCK` or locks held by other transactions/DDL. Distinguish Liquibase locks from DBMS operational locks.

### 17.1. When Liquibase Waits on Changelog Lock

Check:

- Is another Liquibase process currently running?
- Was the previous job killed mid-migration?
- Which database holds the lock table?
- Is the lock held by an active runner?
- Did the deployment launch two auto-migrating application instances concurrently?

Never clear a lock solely because it appears locked. First confirm the lock-holding process exited and no transaction/DDL remains active. Then use Liquibase's supported lock-release mechanism per runbook on the right database and environment.

### 17.2. When DDL Waits on a Lock

Identify blockers and long-running transactions using DBMS tools. Decide whether to wait, cancel DDL, pause writers, or move to another maintenance window. If cancelling a statement, inspect object state afterward; never assume cancellation left zero changes.

Configure lock timeouts and statement timeouts deliberately. Timeouts let DDL fail fast instead of queuing application requests, yet you must still inspect for partial state afterward.

## 18. Step-by-Step Troubleshooting Workflow

Use this workflow for a failed production migration:

### Step 1. Halt Related Rollouts

If the schema may be in an intermediate state, halt rollouts of application versions depending on that change. Do not auto-retry the pipeline or launch additional Liquibase runners.

### Step 2. Confirm Target and Artifact

Record database, schema, root changelog, artifact version/digest, Liquibase version, context/label, and migration user. Confirm you are investigating the exact environment.

### Step 3. Identify the Changeset and Root Error

Read nested exceptions, `SQLState`/vendor codes, and the SQL statement. Classify whether it is a data, constraint, dependency, privilege, lock, or connectivity error.

### Step 4. Inspect History and Database State

Read `DATABASECHANGELOG`, checksums, execution types, and `DATABASECHANGELOGLOCK`. Inspect the actual catalog and affected data.

### Step 5. Capture Evidence Before Fixing

Save redacted logs, query results, schema definitions, constraint/index states, violating row counts, and backups/snapshots proportional to risk.

### Step 6. Find the Root Cause

Identify the corrupt data source, violating writer, missing dependency, wrong filter, insufficient privilege, or unexpected DBMS behavior. Do not fix symptoms alone.

### Step 7. Choose the Remediation Plan

This may involve data cleanup, deploying compatible writers, adding dependencies, granting minimal privileges, creating indexes, reordering, backfilling, retrying, or forward-fixing. Choose an option that preserves business invariants.

### Step 8. Test on a Clone

Run the exact artifact and configuration against a database with representative schema/data. Test both fresh installs and upgrade paths when needed. Measure duration, locks, and impact.

### Step 9. Execute Under Control

Retry only after confirming retrying is safe. If partial state requires repair, log every step and approver.

### Step 10. Post-Check and Close Incident

Verify schema, data, constraints, indexes, history, applications, and replication. Document root cause, impact, fix, and preventive actions.

## 19. Choosing Retry, Rollback, or Forward-Fix

There is no single default action for every failure.

| Option | When Appropriate | Risks to Consider |
|---|---|---|
| Retry | Transient cause resolved, changeset idempotent, prior state verified | DDL/data may have partially applied |
| Rollback | Tested rollback exists and safely reverses current state | Data loss, non-transactional DDL, app already wrote new data |
| Forward-fix | Database partially progressed or rollback risks data loss | Requires designing new changeset and compatibility checks |
| Restore/PITR | Data or schema cannot be safely repaired in place | RPO/RTO, loss of transactions after backup point |
| Halt and investigate | State or blast radius unclear | Need to keep system safe and communicate operationally |

### 19.1. Retrying Must Be Conditional

Before retrying, confirm:

- Root cause is resolved.
- Changeset is not recorded as completed, or has an explicit rerun design.
- Database contains no conflicting partial objects.
- Data satisfies requirements.
- No other runner holds the lock.
- Artifact/config matches what was tested.
- Retry will not duplicate or overwrite data.

### 19.2. Forward-Fix When Already Deployed

If a changeset already ran in some environments, create a new changeset to fix the state. Never edit old content merely to make every environment share the same checksum.

Example: an FK changeset succeeded in staging, yet production has orphans. Clean up production data per business rules, then run the appropriate validation step; never alter the changeset already deployed in staging.

## 20. Example of Controlled Precondition and Repair Structure

Example checking data prior to adding a constraint:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-080-require-valid-customer-reference
      author: database-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.orders o
              LEFT JOIN app.customers c ON c.id = o.customer_id
              WHERE o.customer_id IS NOT NULL
                AND c.id IS NULL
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

This example illustrates checking for orphans before adding an FK directly. On large tables, the precondition query can scan substantial data and `ADD FK` can hold long locks. In PostgreSQL, consider splitting `ADD NOT VALID` and `VALIDATE` into separate steps. In other DBMSs, choose the appropriate mechanism.

Do not add `COUNT(*)` preconditions to every startup if the cost is inappropriate. Move heavy data checks into a dedicated job/approval gate, store the result, and run the enforcing changeset only after passing.

## 21. Quick Error Lookup Table

| Error | First Query/Check | Resolution Direction |
|---|---|---|
| Cannot insert NULL | Count `NULL`s, identify writers | Clean data and writers, then enforce |
| Duplicate key | `GROUP BY` on unique expression | Merge/reconcile duplicates, block duplicate writes |
| Foreign key violation | Anti-join for orphans | Restore/fix relationships, then validate |
| Check constraint violation | Query rows failing expression | Fix per business rules or review invariant |
| Invalid input syntax/type cast | Locate unconvertible values | Normalize or use new column/backfill |
| Relation/table not found | Check target, schema, includes, and order | Fix root/path/dependency |
| Column not found | Check column-adding changeset, filters, casing | Fix order or filters |
| Function/sequence missing | Check object dependencies and privileges | Create object first, verify owner/grants |
| Permission denied | Check principal and grants | Grant minimal privileges on right schema |
| Checksum mismatch | Compare file with `DATABASECHANGELOG` | Restore history or forward-fix |
| Changelog lock timeout | Verify runners and lock owner | Wait/stop process properly, release lock under control |
| Index already exists/invalid | Inspect catalog and index definition | Clean up partial index before retry |
| Fails only in production | Compare DBMS/version/data/filters/privileges | Reproduce on equivalent data and config |

## 22. Hands-On Lab: Investigating a Failed FK Migration

**Goal:** practice the full workflow on a reproducible lab database. Never use production data.

### Step 1. Prepare Data

~~~sql
CREATE TABLE app.customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE app.orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT
);

INSERT INTO app.customers (id, name)
VALUES (1, 'An'), (2, 'Binh');

INSERT INTO app.orders (id, customer_id)
VALUES (101, 1), (102, 2), (103, 999);
~~~

Row 103 intentionally references a nonexistent customer.

### Step 2. Run Migration Adding FK Directly

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-010-add-orders-customer-fk
      author: lab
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

The migration is expected to fail due to the orphan row. Read the root cause from logs and note the changeset `id`.

### Step 3. Inspect History and Physical State

- Check whether the changeset is in `DATABASECHANGELOG`.
- Verify whether the FK exists.
- Run an anti-join to find orphans.
- Do not delete history or rerun immediately.

Record findings before fixing.

### Step 4. Fix Data per Lab Rules

In the lab, row 103 can be deleted since it is synthetic error-testing data. In real systems, restore/correct the relationship per business rules and audit.

~~~sql
DELETE FROM app.orders
WHERE id = 103;
~~~

### Step 5. Verify Data and Retry

Re-run the anti-join and confirm zero orphans remain. Verify the FK does not yet exist and the changeset is not recorded as succeeded. Then rerun the migration using the exact artifact/config.

### Step 6. Post-Check

Verify:

- FK exists and is validated.
- Inserting a valid `customer_id` succeeds.
- Inserting a nonexistent `customer_id` is rejected by the DBMS.
- `DATABASECHANGELOG` records the exact changeset.
- Applications continue reading/writing data cleanly.

### Step 7. Try the NOT VALID Variant on PostgreSQL

In a fresh lab database, add the FK `NOT VALID`, clean up orphans, then run `VALIDATE CONSTRAINT`. Observe that legacy rows are checked during validation while new writes must obey the FK immediately after the constraint is added. Compare locking and duration against adding the FK directly.

## 23. Checklist Before Re-Running a Migration

- [ ] Confirmed exact database, schema, DataSource, and artifact.
- [ ] Recorded changeset `id`, `author`, `filename`, and root cause.
- [ ] Read nested exceptions, `SQLState`/vendor code, and failing SQL.
- [ ] Checked `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- [ ] Determined whether DDL/DML may have partially committed.
- [ ] Inspected actual schema/catalog and data.
- [ ] Identified the source of `NULL`s, duplicates, orphans, or invalid values.
- [ ] Verified parent keys, object dependencies, schema, and privileges.
- [ ] Checked `context`/`label`/`dbms` filters and include order.
- [ ] Cleaned data per business rules with an audit trail.
- [ ] Confirmed new writers no longer introduce violations.
- [ ] Verified retry is idempotent and does not clash with partial objects.
- [ ] Chose rollback/forward-fix based on actual state.
- [ ] Tested on a database with representative data.
- [ ] Did not arbitrarily edit or delete history.
- [ ] Did not use `MARK_RAN` to mask unexecuted mandatory migrations.
- [ ] Post-checks passed for constraints, indexes, schema, data, and applications.
- [ ] Redacted secrets and sensitive data from logs/tickets.

## 24. Conclusion

When a migration fails due to data, constraints, or dependencies, start by classifying the failure stage, reading the root cause, and confirming the exact target. Next, reconcile `DATABASECHANGELOG` against the actual schema and data state to determine whether the changeset has not run, already ran, or left partial changes. That evidence determines whether to clean data, add dependencies, adjust privileges, retry, roll back, or forward-fix.

`NOT NULL` requires handling `NULL`s and every writer; `UNIQUE` requires searching duplicates with the exact index expression/collation; `FOREIGN KEY` requires finding orphans and ensuring parent keys; `CHECK` requires locating violating rows; type conversions require verifying convertibility and semantic meaning. Dependencies must be verified across include ordering, schemas, filters, objects, and privileges. Liquibase manages history and coordinates changesets, yet does not guarantee every DDL can roll back or retry safely on its own. Proceed only after physical state is verified, root causes are addressed, and postconditions can be proven.
