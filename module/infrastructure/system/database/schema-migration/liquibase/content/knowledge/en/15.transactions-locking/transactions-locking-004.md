# Risks of Partial States When a Changeset Runs Without a Transaction

## 1. Objective and Context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Learners need to perform verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson belongs to the **Transactions and Locking** chapter and addresses a crucial question: **what happens if a changeset runs outside a transaction, some statements take effect, and then a later statement fails or the Liquibase process is interrupted?**

This situation is more dangerous than a simple syntax error. The database may already have changed, while Liquibase has not recorded the changeset as completed in **DATABASECHANGELOG**. If the pipeline retries blindly, it can create duplicate objects, update data a second time, or fail in a state that is much harder to recover from.

After this lesson, you should be able to:

- Understand **runInTransaction** and transaction boundaries at the changeset level, without confusing them with the entire changelog.
- Distinguish errors **before commit**, errors **after partial effects have taken place**, and errors **recording history**.
- Explain why a non-transactional changeset can leave a partial state even when DATABASECHANGELOG has not recorded EXECUTED.
- Distinguish **DATABASECHANGELOGLOCK** from transactions and understand why Liquibase's lock does not protect SQL atomicity.
- Design small changesets, DBMS-appropriate SQL, preconditions, verification workflows, retry handling, rollbacks, or forward fixes.
- Build an incident response procedure applicable to Spring Boot, CI/CD, and production.

## 2. Transactions in Liquibase: Where Is the Actual Scope?

A **transaction** is a mechanism that allows a group of operations to be confirmed with commit or undone with rollback, within the limits supported by the DBMS. If operations belong to an actual transaction and an error occurs before commit, the database can undo uncommitted changes.

A **changeset** is Liquibase's core unit of execution and history tracking. Normally, Liquibase processes changesets in changelog order, checks DATABASECHANGELOG history, and applies the required changes.

With **runInTransaction: true** (default), Liquibase attempts to execute each changeset in a transaction when supported by the database. However, **one changeset does not equal the entire release**:

~~~text
Changelog
  |
  +-- Changeset A (create table)       --> commit A
  |
  +-- Changeset B (insert seed data)   --> commit B
  |
  +-- Changeset C (create index)       --> error
  |
  +-- Changeset D                      --> not yet processed
~~~

If C fails, A and B that already committed earlier are not automatically rolled back. Returning to the state before the entire release must be a verified rollback plan, not an implicit property of the changelog.

When a changeset has **runInTransaction: false**, Liquibase does not wrap the changeset's operations in a Liquibase-managed transaction. How each SQL statement takes effect depends on the database, driver, autocommit, DDL/DML statement, and connection state. **False is not a directive for the database to always commit after every line of SQL under one uniform rule across all DBMSs.**

## 3. Three Layers of Guarantees to Distinguish

A Liquibase change has at least three state layers:

| Layer | Question | Example |
|---|---|---|
| **SQL statement** | Has the DDL/DML been executed by the database and taken effect? | The status column was added; rows were UPDATED |
| **Changeset** | Have all changes in a single changeset completed? | UPDATE succeeded but INSERT failed |
| **Liquibase history** | Has DATABASECHANGELOG recorded the changeset's result? | An EXECUTED record exists or no record exists |

Desired **atomicity** means application state and deployment history do not end up in a "half applied, half unrecorded" situation. Yet a statement can be committed by the database while the Liquibase process subsequently fails before finishing the history write.

Therefore, during an incident, do not look only at the **pipeline exit code** or only check **DATABASECHANGELOG**. Inspect both the **actual schema/data** and execution logs.

## 4. runInTransaction: true and false

An example explicitly declaring both options:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: migration-team
      runInTransaction: true
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: loyalty_tier
                  type: VARCHAR(30)

  - changeSet:
      id: 2026-11-19-002
      author: migration-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            sql: >
              CREATE INDEX CONCURRENTLY idx_customer_loyalty_tier
              ON customer (loyalty_tier)
      rollback:
        - sql:
            sql: >
              DROP INDEX CONCURRENTLY IF EXISTS idx_customer_loyalty_tier
~~~

**Meaning:**

- The first changeset uses Liquibase's transactional default. DDL rollback capability depends on the DBMS and operation type.
- The second changeset uses PostgreSQL's **CREATE INDEX CONCURRENTLY**, a command forbidden inside a standard transaction block. That is a valid reason to choose false.
- Running index creation outside a transaction does not mean the entire index build is an atomic step free of intermediate states. On failure, PostgreSQL may leave an invalid index behind.
- The rollback block in the changeset describes how to undo when intentionally rolling back an eligible changeset; **Liquibase does not automatically run the declared rollback block simply because a mid-update statement fails**.

### When Should You Not Use false?

- Because a migration runs slowly or takes locks: inspect the SQL, table size, and deployment workflow first.
- Because you want to bypass data errors: changing the transaction mode does not fix violated data conditions.
- Because a changeset contains multiple unrelated operations: split the changes instead of disabling transactions.
- Because you want "the pipeline to keep moving": that is an easy way to hide bugs and introduce drift.
- Because you hope rollback will be easier: on the contrary, false usually makes recovery harder.

**Default principle:** keep runInTransaction=true; choose false only when there is a clear technical requirement verified on the target DBMS, accompanied by a plan for handling partial work.

## 5. Typical Scenario: First Statement Committed, Second Statement Failed

Suppose the **customer** table already has a status column, while the **migration_audit** table does not exist yet. The following changeset attempts to update data and then write an audit log:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-003
      author: migration-team
      runInTransaction: false
      changes:
        - sql:
            sql: >
              UPDATE customer
              SET status = 'ACTIVE'
              WHERE status IS NULL
        - sql:
            sql: >
              INSERT INTO migration_audit(event_name)
              VALUES ('CUSTOMER_STATUS_BACKFILL')
~~~

On a DBMS/connection where the first UPDATE commits independently and the INSERT fails, the resulting state can be:

1. UPDATE modified customers whose status was NULL.
2. INSERT failed because the migration_audit table does not exist.
3. Liquibase reported an error for the changeset.
4. DATABASECHANGELOG has no completion record for this changeset, even though UPDATE took effect.
5. A subsequent run may fail on INSERT again; if the first change is not idempotent, data could be modified repeatedly.

**This example illustrates risk, not a recommended changeset pattern.** Do not combine two statements with distinct purposes in a non-transactional changeset.

### Why Is Even a Conditional UPDATE Not Safe Enough?

In the example, WHERE status IS NULL prevents rows already set to ACTIVE from being updated again. That helps, but it is not enough to declare the entire workflow idempotent:

- Was new data created after the first run?
- Did another service modify status during the migration?
- Should a NULL row always be set to ACTIVE?
- Can the verification and audit-logging step repeat safely?
- Was the updated row count reconciled against business criteria?

You must evaluate **the entire change sequence and real data**, not just one WHERE clause.

## 6. Forms of Partial State

Partial state is more than "one column exists while the second column does not."

### 6.1. Partial Schema

- Table created, but foreign keys not added yet.
- New column added, but data not backfilled yet.
- Object renamed, while the application still references the old name.
- Index partially created or left invalid.
- Constraint dropped, but replacement constraint not created yet.

### 6.2. Partial Data

- Some rows updated, remaining rows untouched.
- Reference rows added, while business rows have not migrated to the new code.
- Some tables updated IDs while related tables have not updated foreign keys.
- A SQL statement took effect, while the subsequent audit or checkpoint was not written.

### 6.3. Partial History

- Actual changes took effect, yet the changeset still appears in the pending list.
- A changeset was marked MARK_RAN even though actual changes are not equivalent.
- Manual edits caused DATABASECHANGELOG to no longer reflect deployment reality.
- The pipeline reports migration complete while constraints/indexes are not actually valid.

### 6.4. Partial Application State

- A new application version deployed while migration prerequisites are incomplete.
- Some instances write to the old column while others write to the new column.
- Background jobs still rely on the old structure while the table is mid-change.
- A feature flag is enabled before backfill and post-checks complete.

These forms can occur simultaneously. Incident recovery therefore requires evaluating **the database, the application, and deployment history**, not just fixing one SQL statement.

## 7. Why Does runInTransaction=true Not Guarantee Absolutes Either?

DDL atomicity depends on the DBMS and individual statement. Liquibase can request a transaction, yet the database still has operations that trigger implicit commit or do not roll back like DML.

| DBMS | What to Evaluate |
|---|---|
| **PostgreSQL** | Many DDL statements support transactions; some commands like CREATE INDEX CONCURRENTLY require running outside a transaction block |
| **MySQL** | Many DDL statements cause implicit commit; engine atomic DDL does not mean rolling back an entire changeset sequence |
| **Oracle** | Many DDL statements perform implicit commit; transaction rollback cannot undo committed DDL |
| **SQL Server** | Many DDL statements support transactions, though restrictions still apply by statement type and version |
| **SQLite** | Supports transactions for many schema changes, though ALTER TABLE and locking have specific limits |

**Atomic DDL** in some engines ensures a single DDL statement does not leave corrupted structures after a crash, but it does not mean a DDL statement rolls back together with all other statements in a changeset. Never extrapolate a feature's name into guarantees beyond the DBMS documentation.

Accordingly, an actual assessment matrix must record **DBMS/version, SQL type, engine, Liquibase version, and driver**. Testing on H2 or SQLite does not replace verifying against production MySQL/PostgreSQL when DDL behavior is a risk factor.

## 8. PostgreSQL CREATE INDEX CONCURRENTLY: Even One Statement Can Leave Traces

A major case is CREATE INDEX CONCURRENTLY. It reduces write blocking in many situations, but must run outside a transaction block and can take substantial time.

When it fails, PostgreSQL can leave behind an **invalid index**. In that state:

- The index may appear in the catalog even though it cannot serve its intended purpose.
- Another CREATE INDEX with the same name may fail with a duplicate-name error.
- A precondition checking only **indexExists** may return true without confirming validity.
- An automatic MARK_RAN policy based on index name can mask the fact that the index is unusable.

You can inspect the PostgreSQL catalog with a read-only query:

~~~sql
SELECT n.nspname AS schema_name,
       t.relname AS table_name,
       c.relname AS index_name,
       i.indisvalid,
       i.indisready
FROM pg_index AS i
JOIN pg_class AS c ON c.oid = i.indexrelid
JOIN pg_class AS t ON t.oid = i.indrelid
JOIN pg_namespace AS n ON n.oid = t.relnamespace
WHERE n.nspname = 'public'
  AND c.relname = 'idx_customer_loyalty_tier';
~~~

**indisvalid** shows whether the index is considered valid for query usage; **indisready** relates to whether the index is maintained on writes. Analyze both logs and active index-build processes to decide whether to wait, clean up, or recreate.

If an invalid index must be cleaned up, dropping or recreating it must be confirmed against actual state and performed via a separate controlled procedure. Never run a drop command based solely on a Liquibase warning.

## 9. DATABASECHANGELOG Is Not a Per-Statement SQL Log

Liquibase uses **DATABASECHANGELOG** to track executed changesets. Each changeset is identified by **id, author, and changelog path** (or configured logicalFilePath) along with metadata such as timestamp and execution type.

This table is not a detailed log guaranteeing every SQL statement took effect:

- **No row** for a changeset does not guarantee the database was untouched by that changeset.
- **An EXECUTED row** means Liquibase recorded changeset completion, not a substitute for business post-checks.
- **A MARK_RAN row** usually means the changeset was recorded without executing its changes in that run.
- **A RERAN row** relates to changesets permitted to re-run under the corresponding mechanism.

### Risk Window When History Is Written After SQL

When one or more operations commit outside a shared transaction, and the process fails before writing history, the next update may still see the changeset as pending. This explains why **retries must not be performed blindly** immediately after receiving an error.

To repair history drift, you must have complete evidence of which changes took effect; do not manually insert rows into DATABASECHANGELOG, tamper with checksums, or use clear-checksums to hide inconsistent state.

## 10. DATABASECHANGELOGLOCK Does Not Solve This Problem

**DATABASECHANGELOGLOCK** helps Liquibase coordinate to prevent multiple Liquibase processes from updating the same database concurrently via its locking mechanism.

This lock **is not equivalent to a migration transaction**:

- It does not roll back SQL that has already taken effect.
- It does not make a multi-statement changeset atomic.
- It does not lock all application operations on business tables.
- It does not stop a DBA or another tool from changing the schema outside Liquibase.
- It does not guarantee indexes or constraints were created completely.

If Liquibase is interrupted, the lock may remain in a state requiring investigation. Before acting on the lock, verify **no migration process is still running or waiting**, especially during long DDL. Releasing the lock while a process is still executing can make overlapping runs much worse.

### Two Lock Layers to Distinguish

| Layer | Purpose | Does It Solve Partial Migration? |
|---|---|---|
| DATABASECHANGELOGLOCK | Coordinates Liquibase execution runs | No |
| DBMS-managed locks | Protects concurrent consistency of tables, DDL/DML | Only within the limits of lock type, transaction, and specific SQL |

Disabling transactions does not mean SQL stops using database locks. CREATE INDEX CONCURRENTLY, UPDATE, ALTER TABLE, and other operations can still require locks or wait on other transactions.

## 11. Signs of a Partial State

During operations, the following signs warrant investigation rather than an immediate retry:

1. Liquibase reports an error after logging the execution of some statements.
2. A changeset still appears pending in status, yet the expected table/column/index already exists.
3. A retry reports duplicate table, duplicate column, or duplicate index.
4. There is a discrepancy between DATABASECHANGELOG and the live catalog.
5. Backfill row counts increased partially while remaining rows were not converted.
6. An index exists with the expected name but is **invalid**, a constraint is unvalidated, or violating data remains.
7. The pipeline failed due to timeout, killed process, container restart, or connection loss.
8. The application hits data-write errors because a new schema stage is incomplete.

Changes outside Liquibase can produce similar symptoms. Use timestamps, logs, deployment history, and database metadata to trace the origin before acting.

## 12. Incident Response Workflow: Stop, Observe, Reconcile, Decide

When a non-transactional changeset fails, follow a controlled workflow:

### Step 1: Stop Retries and Dependent Deployments

Pause the next Liquibase run and prevent pipeline auto-retries. If the new application version depends on the incomplete schema, consider keeping a compatible version or disabling the feature per operational plan.

**Do not assume restarting Spring Boot is safe** when the application auto-runs Liquibase: a restart can trigger another update attempt on the same changeset.

### Step 2: Determine Process State

- Is a Liquibase process or long DDL statement still active?
- Are any transactions, locks, sessions, or index-build tasks running?
- Is the database experiencing abnormal locks or replication lag?
- Are multiple pipelines/instances attempting to run update concurrently?

If an active process remains, do not arbitrarily drop objects or release locks just to turn the pipeline green.

### Step 3: Collect Evidence

Record:

- Database/schema name, DBMS, and version.
- Git commit containing the changelog, Liquibase version, and driver.
- **id, author, file path** of the failed changeset.
- runInTransaction, dbms filter, context/label, and deployment parameters.
- Actual SQL, logs, failure timestamp, and elapsed time before interruption.
- Relevant DATABASECHANGELOG records.
- List of created/modified objects and altered data.

Do not include credentials or unnecessary sensitive data in incident reports.

### Step 4: Inspect the Database Directly

For DDL: inspect tables, columns, indexes, constraints, defaults, and validation status via the DBMS catalog. For data: check row counts, value distributions, integrity, missing records, and converted rows.

For high-impact operations, run read-only diagnostic queries first. Never rely on the mere presence of an object name to conclude all SQL in the changeset completed.

### Step 5: Classify Completion Level

| Verified Status | Remediation Path |
|---|---|
| Nothing took effect | Fix root cause and re-run after verification |
| Partially applied, safely reversible | Perform controlled cleanup/rollback, then retry |
| Partially applied, not safely reversible | Design a forward fix and reconcile data |
| All changes took effect, only history is missing | Reconcile thoroughly and follow an approved history-alignment workflow; do not hand-edit DATABASECHANGELOG |
| Unclear / undetermined | Stay halted, gather more evidence, and preserve data |

### Step 6: Test Recovery in a Test Environment First

Test on a replica with similar history and data when feasible. For production, recovery changes must have an owner, reviewed SQL, and stop gates if outcomes diverge from expectations.

### Step 7: Post-Check and Resume Deployment

Proceed only when the database, Liquibase history, and application are in a unified state. Document the root cause and refine changeset design to reduce recurrence risk.

## 13. Choosing Rollback, Cleanup, or Forward Fix?

These options do not replace one another.

**Transaction rollback** is the database mechanism that undoes uncommitted operations. If a changeset ran outside a transaction and part of it took effect, rolling back the current connection's transaction will not necessarily reclaim that part.

**Liquibase rollback** uses the rollback definition of a changeset properly recorded in history. If a changeset failed and **was not recorded as executed**, do not assume a standard rollback command will automatically undo the partial effects that already took hold.

**Controlled manual cleanup** means verifying and then removing/fixing leftovers to bring the database back to a state where the plan can continue cleanly—for example, cleaning up an invalid index. Cleanup must be evidence-based, not trial-and-error deletion until errors stop.

**Forward fix** means creating a new change or forward-moving repair process to bring the database to the desired state without trying to reverse data already in use. This is often the safer option when a migration has altered business data while new transactions keep arriving.

### Why Can Automatic Rollback Be Dangerous?

Suppose a changeset adds a status_code column, and the new application writes thousands of values into it. Running DROP COLUMN to "put things back" will destroy newly generated data, even if the rollback syntax is valid.

Do not ask only **is there a reversal SQL statement?**. Ask **is current data still compatible with that reversal operation?**.

## 14. Designing Non-Transactional Changesets: Small and Verifiable

A well-designed non-transactional changeset should satisfy these points:

1. **A mandatory or verified reason** to run outside a transaction.
2. **Narrow scope**, ideally one primary operation like CREATE INDEX CONCURRENTLY.
3. **Explicit DBMS** when SQL uses engine-specific syntax.
4. **Strict preconditions** evaluating prior state and catching harmful drift.
5. **No blind MARK_RAN** merely because an object with the same name exists.
6. **Post-check steps** verifying real outcomes, such as a valid index or complete row counts.
7. **A cleanup/forward-fix plan** if the operation fails, not just a rollback block.
8. **Sufficient logs and observability** to determine which SQL took effect.
9. **No editing already-executed changesets**, preserving identity and checksums.

Example of a single-index changeset with conservative preconditions:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-004-create-customer-index
      author: migration-team
      dbms: postgresql
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
        - not:
            - indexExists:
                tableName: customer
                indexName: idx_customer_loyalty_tier
      changes:
        - sql:
            sql: >
              CREATE INDEX CONCURRENTLY idx_customer_loyalty_tier
              ON customer (loyalty_tier)
      rollback:
        - sql:
            sql: >
              DROP INDEX CONCURRENTLY IF EXISTS idx_customer_loyalty_tier
~~~

**Warning:** this example only illustrates minimal conditions. Before production, confirm the loyalty_tier column exists with the expected type, no index with the same name is used for a different definition, and no invalid index remains from a previous run. An indexExists precondition alone **does not prove the index is valid**. If the precondition fails, HALT intentionally triggers investigation instead of MARK_RAN.

Do not place DML backfill or dependent DDL after CREATE INDEX CONCURRENTLY inside the same runInTransaction=false changeset. Separate them with verification steps before proceeding.

## 15. Preconditions Do Not Fix Partial States

Preconditions are filters and pre-change checks; they are not a transaction mechanism.

| Precondition Behavior | Risk If State Is Already Partial |
|---|---|
| **HALT** | Stops for investigation; usually the safe choice when database state is uncertain |
| **WARN** | Still executes SQL when the condition fails; can cause further damage |
| **CONTINUE** | Skips the changeset on the current run while leaving it pending; can leave a release missing a mandatory step |
| **MARK_RAN** | Records the changeset as executed even though SQL was skipped; easily masks incorrect real state |

If an index-creation changeset failed and left only an invalid index of the same name, a precondition configured as "if indexExists then MARK_RAN" is especially dangerous. Liquibase can record history as complete while the index remains invalid.

**onFail** handles conditions evaluating to unmet. **onError** handles errors while evaluating the condition. For sensitive migrations, use onError: HALT so privilege errors or metadata query failures are not turned into skip decisions.

CONTINUE and MARK_RAN are only valid on **changeset-level preconditions**, not global/changelog-level preconditions. HALT and WARN have broader scope. Regardless of the choice, preconditions do not clean up data that already took effect outside a transaction.

## 16. Do runOnChange, runAlways, and failOnError Help?

These three mechanisms are frequently misunderstood as "retry solutions."

- **runOnChange:** allows certain changesets to re-run when content changes per Liquibase's checksum mechanism. It is not a way to fix a partially applied non-transactional changeset, because altering history can cause SQL to run against unpredictable state.
- **runAlways:** allows a changeset to run on every matching update. For non-transactional operations, re-runnability must be explicitly designed and tested; never use it for CREATE TABLE or non-idempotent DML.
- **failOnError:** changes how Liquibase reacts to changeset execution errors. Using failOnError=false to avoid failing a pipeline can mask partial database state; it does not make operations that already occurred atomic.

If a changeset failed in production, the first action is **determining actual state**, not toggling a flag for a quick retry.

## 17. When There Are Multiple SQL Statements: How Should You Split Them?

Suppose a release needs to:

1. Add a new column.
2. Backfill the column from existing data.
3. Create an index concurrently.
4. Add a constraint or enable a new application feature.

A sound layout is generally **one goal per changeset**, with appropriate transaction boundaries:

~~~mermaid
flowchart TD
    A["Changeset A: add column (default transaction)"] --> B["Changeset B: verified backfill"]
    B --> C["Reconcile row counts and values"]
    C --> D["Changeset C: CREATE INDEX CONCURRENTLY (false)"]
    D --> E["Verify index is valid"]
    E --> F["Changeset D: constraint or contract step"]
    F --> G["Enable feature in application"]
~~~

Benefits:

- If index creation fails, you immediately know the index is the incomplete step without investigating a batch of DML in the same changeset.
- If the backfill is incomplete, you do not necessarily have to roll back the new column structure.
- CI/CD can halt before enabling the feature if post-checks do not pass.
- Each step has a dedicated owner, logs, and recovery plan.

However, **splitting changesets does not create cross-changeset atomicity**. When A and B have committed and C fails, the release can still sit in a partially upgraded state. Therefore, design application compatibility and acceptance gates accordingly.

## 18. Large Backfills: Short Transactions and Checkpoints

With millions of rows, backfills are one of the easiest places to create partial states. A single UPDATE in a long transaction can hold locks and spike load; running outside a transaction without checkpoints easily misses rows when a process fails.

A controlled backfill job needs:

- **Batch ranges** based on ID or a stable condition.
- **Clear checkpoints**, recording progress markers and processed row counts.
- **Idempotency**, ensuring re-running a batch does not cause erroneous duplicate updates.
- **Not overwriting newer records**, checking versions/timestamps or prior state conditions.
- **Load limits**, concurrency controls, and pause capability.
- **Post-verification**, comparing source rows, converted rows, error counts, and unconverted rows.
- **Exception investigation workflow**, never blindly coercing unexpected values to a default.

For large backfills that must progress gradually while the application serves traffic, a dedicated job with checkpoints and orchestration can fit better than a long changeset. Liquibase still manages the schema and required state-transition milestones.

Do not treat DATABASECHANGELOG as a fine-grained checkpoint system for business data batches: it tracks changesets, not ETL job progress logs.

## 19. Application Compatibility and the Expand–Migrate–Contract Pattern

Even if Liquibase runs flawlessly, deployment can still fail if new or old application code is incompatible with intermediate schema states between steps.

A generally safe plan:

### Expand

- Add new columns or tables in a way compatible with the old application.
- Do not drop old columns immediately.
- If creating an index outside a transaction, build it separately and verify before relying on it.

### Migrate

- Move data according to defined rules and checkpoints.
- Allow the application to read/write via a designed sync mechanism so new rows created during migration are not missed.
- Reconcile and handle exceptions.

### Contract

- Tighten NOT NULL/FK constraints or drop old columns only when data and the application are ready.
- Create new changesets and review SQL separately.
- Prepare a forward fix if a step cannot be safely rolled back.

With **rolling deployments**, multiple application versions may run simultaneously. You must therefore define which intermediate states are **temporarily permissible** and which states require the pipeline to HALT.

## 20. Pre-Production Verification Workflow

In CI/CD, maintain at least three layers of verification.

### 20.1. Changelog and SQL Inspection

Typical Liquibase commands once connection and changelog are configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

- **validate** catches issues Liquibase can detect prior to execution.
- **status** lists changesets considered pending.
- **update-sql** supports reviewing anticipated SQL; it does not fully simulate deadlocks, timeouts, dropped connections, or partial states.

From the changelog, clearly identify which changesets set runInTransaction=false, their technical rationale, and their actual SQL.

### 20.2. Testing Two Paths

1. **Fresh database:** run the entire changelog to verify ordering and dependencies from scratch.
2. **Database with history:** upgrade a replica from an older version containing realistic DATABASECHANGELOG and data.

For non-transactional changesets, test failure scenarios in an isolated environment: interruption after the first statement, timeout during DDL, and retry attempts. Run destructive tests only in authorized test environments, never on production.

### 20.3. Live Post-Checks

After update, reconcile:

- DATABASECHANGELOG and expected changesets.
- Schema, column types, constraints, indexes, and validity status.
- Backfill results, affected row counts, and exceptions.
- Application read/write capability.
- System load, lock duration, connection errors, and replication lag if any.

Only declare the migration operationally complete once post-checks pass. **Exit code 0 or the log line "update successful" does not replace business criteria and actual schema verification.**

## 21. Spring Boot and CI/CD: Avoiding Accidental Retries

Spring Boot can run Liquibase on startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

In a multi-instance cluster, if instances start together and all have Liquibase enabled, Liquibase's lock coordinates the update. However, when a non-transactional changeset fails and an instance restarts, Liquibase may encounter the same pending changeset against a partially altered database.

Therefore, make an intentional choice:

- Let the application run Liquibase when the system is simple and changesets are safe with predictable runtime.
- Use a **dedicated migration job in CI/CD** when sensitive changes require monitoring, SQL review, and post-deployment checks.
- Separate long DDL or large backfills into workflows with clear ownership.
- Do not allow continuous automatic restarts that cause **rapid-fire retries** of a failing changeset.
- Distinguish application startup failures from migration failures and preserve logs for investigation.

If the pipeline automates application rollback when a migration fails, remember that **rolling back the application does not automatically roll back the database**. The older application version must be designed to tolerate partially applied schema states.

## 22. Review Checklist for Non-Transactional Changesets

| Question | If Unanswered |
|---|---|
| Why is runInTransaction=false needed? | Keep default true and investigate the requirement |
| Does the DBMS/version require the statement outside a transaction? | Insufficient basis to change transaction mode |
| Does the changeset have one primary goal, minimal SQL, and clear dependencies? | Split it smaller |
| Could partial objects or data remain after a failure? | Must design verification and cleanup |
| Do preconditions check real state rather than just object names? | Do not use automatic MARK_RAN |
| Is retrying idempotent and safe with newly arriving data? | Forbid automatic retries |
| Is rollback feasible, or is a forward fix needed? | Determine before deployment |
| Can you distinguish precondition errors from SQL errors? | Add logging and halt conditions |
| How will DATABASECHANGELOG reflect a failure? | Strengthen history and catalog checks |
| Can you observe long DDL, locks, and other active sessions? | Not ready for production |
| Was it tested on a database with realistic history? | Do not treat a fresh test DB as sufficient |
| Are old/new applications compatible with intermediate states? | Design expand–migrate–contract |

## 23. Practical Scenario

### Prompt

An e-commerce system uses PostgreSQL. The purchase_order table has millions of rows, and services write continuously. A new release needs an index on created_at via CREATE INDEX CONCURRENTLY. Liquibase uses a changeset with runInTransaction=false. After running for a while, the pipeline is interrupted and restarts. An index with the same name appears in the catalog, yet Liquibase status still reports the changeset as incomplete.

### Questions

1. Can you conclude the changeset did not affect the database because there is no DATABASECHANGELOG row?
2. Should you enable MARK_RAN when indexExists returns TRUE?
3. Does DATABASECHANGELOGLOCK fix an invalid index?
4. Should you immediately re-run update?
5. What must be inspected before cleanup or retry?
6. If the index is valid and matches the definition but history is missing, should you manually insert a DATABASECHANGELOG row?
7. How should the changeset or pipeline design change to reduce recurrence risk?

### Solution Approach

1. **No.** SQL may have partially taken effect or left objects behind even though the changeset was not recorded.
2. **No.** An index with the same name may be invalid or have the wrong definition; verify state via catalog and logs.
3. **No.** The Liquibase lock coordinates runs; it does not turn an invalid index into a valid one.
4. **No.** First stop automatic retries, inspect active processes, objects, and history.
5. Check whether any Liquibase run is still active, index indisvalid/indisready, index definition, locks, retry count, and the actual error.
6. **Do not hand-insert.** This is a history synchronization issue requiring a governed workflow and complete equivalence evidence; the exact action depends on database state and operational policy.
7. Keep one primary operation in the false changeset; add post-deployment verification, alerts, automatic halt on failure, and an invalid-index recovery runbook.

### Extended Exercise

A runInTransaction=false changeset runs two SQL statements: an UPDATE on customer data and an INSERT into an audit record. The UPDATE succeeds, and the INSERT fails. Explain why fixing the error by creating the audit table and then **re-running the exact same changeset** is not necessarily safe, even if the second run returns success.

Hint: inspect whether the UPDATE logic is idempotent; how many rows were modified previously; new data created during the error window; whether audit rules expect one or two execution records; and whether DATABASECHANGELOG matches the final business outcome.

## 24. Common Mistakes to Avoid

| Mistake | Consequence | Alternative |
|---|---|---|
| Believing a failed changeset means the database definitely did not change | Retries cause duplicates or overwrite data | Inspect the live catalog and actual data |
| Disabling transactions to "run faster" | Easily leaves partial states | Analyze SQL/locks; keep true whenever possible |
| Putting multiple DDL/DML statements in one false changeset | Hard to determine what committed | Isolate one primary operation per changeset |
| Checking only DATABASECHANGELOG | Misses created objects/data | Reconcile history against schema/data |
| Using MARK_RAN when an object with the same name exists | Masks invalid indexes or wrong constraints | HALT and verify equivalence |
| Immediately releasing DATABASECHANGELOGLOCK on error | Can overlap with a still-running migration | Inspect sessions, DDL, and processes first |
| Letting CI/CD retry infinitely | Can repeat side effects | Stop, investigate, and design safe retries |
| Assuming the rollback block auto-runs when SQL fails | Partially applied changes are not cleaned up as assumed | Maintain separate cleanup/forward-fix runbooks |
| Using clear-checksums to bypass mismatches | Masks history edits | Preserve changesets; create new migrations |
| Checking only startup success | Misses drift and bad business data | Verify DATABASECHANGELOG, catalog, and data |
| Ignoring concurrent application writes | Can lose or overwrite new data | Use expand–migrate–contract and checkpoints |

## 25. Key Takeaways

**runInTransaction=false** can be mandatory for certain SQL such as PostgreSQL's CREATE INDEX CONCURRENTLY, but it also forfeits the expectation of a Liquibase-managed transaction wrapping the changeset's operations. One or more operations may take effect before the changeset fails, leaving **the actual database and DATABASECHANGELOG inconsistent**.

Three core principles:

1. **Narrow the change boundary:** one primary goal per non-transactional changeset; avoid chaining dependent statements.
2. **Reconcile actual state:** after failure, halt retries and inspect committed SQL, objects, data, processes, and history; never treat an object name or exit code as sufficient.
3. **Prepare recovery:** design conservative preconditions, post-checks, controlled cleanup or forward fixes, and application compatibility plans.

Safe migration management with Liquibase is not just pushing SQL through changelogs—it is controlling intermediate states that can arise and ensuring every deployment can be verified, explained, and recovered responsibly.
