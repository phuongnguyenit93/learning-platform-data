# The runInTransaction Attribute and Transaction Control Scope

## 1. Lesson objectives

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Learners need to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson in the **Changeset** chapter focuses on the **runInTransaction** attribute and a practical question: *What work can Liquibase undo when a migration fails mid-way?* This is critical because a DDL statement may succeed in the database while the changeset still fails before deployment history is recorded.

After this lesson, you should be able to distinguish:

- The transaction boundary of **one changeset** versus the boundary of the entire changelog or a release rollout.
- The meaning of **runInTransaction: true** and **runInTransaction: false**.
- The guarantee Liquibase requests versus the actual transactional guarantee provided by the DBMS.
- Cases requiring SQL to execute outside a transaction, especially statements like PostgreSQL **CREATE INDEX CONCURRENTLY**.
- How to respond when a changeset runs partially, how to inspect `DATABASECHANGELOG`, and how to design safe rollbacks, preconditions, and deployment workflows.

## 2. Understanding transactions properly in Liquibase

### 2.1. What is a transaction?

A **transaction** is a group of database operations that can be confirmed (**commit**) or undone (**rollback**) according to the DBMS's mechanisms. When a group of operations truly runs inside a transaction and the database supports rollback for those operations, a failure before commit can restore uncommitted changes back to the initial state.

An intuitive business example is transferring money between two accounts: debiting A and crediting B must either both succeed or both fail. In migrations, a similar desire is creating two related structures without leaving a "half-created" state if the second statement fails.

However, **DDL and DML do not share identical transactional behavior across all DBMSs**:

- DML such as `INSERT`/`UPDATE`/`DELETE` can normally roll back inside a transaction, depending on table type, storage engine, and configuration.
- Many DDL operations in PostgreSQL can run inside a transaction; yet certain statements must run outside a transaction.
- Many DDL operations in MySQL and Oracle cause an implicit commit or cannot roll back like DML.
- SQL Server and other DBMSs have their own scope of transactional DDL support depending on statement and version.

Therefore, evaluating migration safety requires examining **changeset attributes, generated SQL, and target DBMS capabilities**.

### 2.2. Default transaction unit: the changeset

Liquibase uses one or more changelogs to organize **changesets**. Under normal conditions, Liquibase finds unapplied changesets, evaluates preconditions, executes changes, and records history in **DATABASECHANGELOG**.

When **runInTransaction: true** and the DBMS supports transactions for the running operations, Liquibase attempts to execute **each changeset** inside a transaction. This does not mean the entire changelog file, the entire release version, or dozens of changesets sit inside one giant transaction.

Example:

~~~text
Release changelog
  |
  +-- Changeset A: create customer    -> transaction A -> commit
  |
  +-- Changeset B: add status         -> transaction B -> commit
  |
  +-- Changeset C: create index       -> transaction C -> error
~~~

If C fails, **A and B that committed earlier will not automatically roll back** just because C errored. On a DBMS supporting transactional DDL, C's uncommitted work may roll back, yet A and B remain valid committed deployment history.

This is a key point when running Liquibase in CI/CD: failing mid-way through a migration batch does not mean the entire batch reverts to its pre-run state.

## 3. What is the runInTransaction attribute?

**runInTransaction** is a **changeset** attribute controlling whether Liquibase attempts to wrap the changes inside the changeset in a transaction.

| Value | Meaning | When to use |
|---|---|---|
| **true** | Liquibase runs the changeset inside a transaction when the DBMS supports it; this is the default | Most structural or data changes capable of running inside a transaction |
| **false** | Liquibase does not wrap the changeset in a Liquibase-managed transaction | Cases where the DBMS requires statements to run outside a transaction or for a clear technical reason |
| Omitted | Retains default **true** behavior | Preferred choice for standard changesets |

Place the attribute on **changeSet**, not at the root `databaseChangeLog` level and not inside a change type:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: schema-team
      runInTransaction: true
      changes:
        - createTable:
            tableName: feature_flag
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: flag_key
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
~~~

In this example, **runInTransaction: true** is written explicitly to show intent; omitting that line still keeps the default `true`. Never set `false` simply because a changeset runs slowly, encounters locks, or to "speed things up". Disabling transactions changes crash-recovery behavior; it does not automatically optimize performance.

## 4. How does runInTransaction: true work?

Suppose a changeset adds two columns to a table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-002
      author: schema-team
      runInTransaction: true
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: email_verified
                  type: BOOLEAN
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: verified_at
                  type: TIMESTAMP
      rollback:
        - dropColumn:
            tableName: customer
            columnName: verified_at
        - dropColumn:
            tableName: customer
            columnName: email_verified
~~~

On a DBMS supporting rollback for those DDL operations, if adding the second column fails before commit, the transaction can undo adding the first column as well. Liquibase reports the error and the changeset is not marked as executed.

However, **runInTransaction: true cannot force a database to support something it does not support**. If a DBMS performs an implicit commit on `ALTER TABLE`, the first column may already exist even though Liquibase reported an error on the second column. Thus, never infer atomicity solely from the attribute's value.

### Conditions needed for desired atomicity

1. Every SQL statement in the changeset must support transactions on the exact DBMS and version in use.
2. Connection and transaction modes must match; no statement may auto-commit or require running outside a transaction.
3. When using Liquibase change types that generate SQL, inspect the actual generated SQL because one change type can emit multiple statements depending on the DBMS.
4. If external side effects exist (service calls, file writes, external procedures), SQL transactions will not automatically roll those back.
5. Failure rollback behavior must be verified on a test database matching the target environment.

### Transaction rollback is not deployment rollback

**Transaction rollback** undoes uncommitted changes from a single execution attempt.

**Migration rollback** is an active procedure returning the database to a state prior to already-committed changesets, typically using Liquibase-declared rollback definitions or administrative tools.

These two are distinct. An already-committed changeset will not be transactionally rolled back when a later changeset fails. Undoing it requires running a verified rollback, and lost data may not be recoverable through DDL alone.

## 5. When is runInTransaction: false needed?

Some database statements **are prohibited from running inside a transaction block**. For example, PostgreSQL requires **CREATE INDEX CONCURRENTLY** to run outside a transaction block. This is the classic reason to set **runInTransaction: false**.

The purpose of `CONCURRENTLY` is to reduce write blocking on the table compared to standard index builds in certain scenarios; index creation still consumes resources and can run for a long time. Assess system load and table characteristics before applying.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-003
      author: schema-team
      dbms: postgresql
      runInTransaction: false
      comment: Create orders.created_at index outside transaction
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: orders
        - not:
            - indexExists:
                tableName: orders
                indexName: idx_orders_created_at
      changes:
        - sql:
            sql: CREATE INDEX CONCURRENTLY idx_orders_created_at ON orders (created_at)
      rollback:
        - sql:
            sql: DROP INDEX CONCURRENTLY IF EXISTS idx_orders_created_at
~~~

**Example breakdown:**

- **dbms: postgresql** restricts the changeset to PostgreSQL.
- **runInTransaction: false** lets `CREATE INDEX CONCURRENTLY` execute outside a Liquibase-managed transaction.
- **preConditions** requires the table to exist and an index with that name not to exist yet, helping catch unexpected state.
- The changeset holds **one primary operation** to limit blast radius if interrupted.
- **rollback** specifies dropping the index, and `DROP INDEX CONCURRENTLY` itself likewise requires running outside a transaction.

**Test on the exact Liquibase and PostgreSQL versions used by your project.** Administration tools, driver versions, and rollback execution methods can all influence actual deployment behavior.

### Specific pitfall of CREATE INDEX CONCURRENTLY

If PostgreSQL encounters an error during a concurrent index build, an **invalid index** may remain in the catalog. When that happens:

- Index creation SQL may not have completed its intended work.
- A precondition checking the index name may see the index as existing even though it is unusable as intended.
- A retry may fail with a duplicate-name error unless the leftover state is cleaned up first.

Therefore, after a failure, inspect PostgreSQL's catalog, index validity flags, and deployment logs. Clean up or rebuild the index only after knowing the exact database state. Mechanically adding **IF NOT EXISTS** can cause an existing yet invalid index to be silently skipped.

## 6. Risks when runInTransaction: false is paired with multiple statements

Consider this changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-004
      author: schema-team
      runInTransaction: false
      changes:
        - sql:
            sql: UPDATE customer SET status = 'ACTIVE' WHERE status IS NULL
        - sql:
            sql: INSERT INTO audit_log(event_type) VALUES ('CUSTOMER_STATUS_BACKFILL')
~~~

Suppose `UPDATE` succeeds, while `INSERT` fails because `audit_log` does not exist. With `runInTransaction=false`:

1. `UPDATE` may already have committed or taken effect, depending on the database and statement execution mode.
2. `INSERT` raises an error; Liquibase halts the changeset and cannot automatically undo the `UPDATE` that succeeded.
3. `DATABASECHANGELOG` history may not record the changeset as completed even though the database was partially modified.
4. The next `update` run may retry the entire changeset, repeating changes or causing data errors.

The consequence is that **the actual database and changeset history can fall out of sync**. Liquibase itself warns of potential inconsistency with `DATABASECHANGELOG` if a non-transactional changeset fails mid-way.

**Strong rule:** keep every `runInTransaction=false` changeset narrowly scoped—ideally a single statement that cannot run inside a transaction. If multiple independent operations are needed, consider splitting them into separate changesets and designing clear rerunnability, state checks, and recovery procedures.

### Never set false just to work around random errors

When a changeset fails in `true` mode, diagnose the root cause first: SQL syntax, permissions, schema dependencies, deadlocks, timeouts, DBMS transactional DDL behavior, or a statement genuinely forbidden inside transactions. Switch to `false` only after confirming it is a valid database requirement. If the failure stems from a missing column or invalid data, disabling transactions will not solve the root cause and usually makes recovery harder.

## 7. Behavior matrix: the attribute does not decide everything

| runInTransaction | SQL/DBMS characteristics | If a later statement fails | Assessment |
|---|---|---|---|
| **true** | All operations supported in a transaction by the database | Can roll back uncommitted parts of the same changeset | Desired default case |
| **true** | A DDL statement triggers implicit commit | May leave already-applied operations behind | No atomicity guarantee from the attribute alone |
| **false** | One statement required to run outside a transaction | On failure, inspect whether leftover state remains | Sometimes necessary, but requires a recovery plan |
| **false** | Multiple independent statements | Earlier statements may already be persisted when later ones fail | High risk; should split or redesign |
| **true/false** | Multiple changesets in one changelog | Previously committed changesets do not auto-undo if a later one fails | Requires deployment-level rollback strategy |

Never equate **enabling transactions** with **absolute safety**, or **disabling transactions** with **faster execution**. Safety depends on actual SQL, the database engine, and operational procedures.

## 8. How transactions affect checksums and deployment history

Liquibase identifies changesets via **id, author, and changelog path** (or `logicalFilePath` when configured). It records executed changesets in **DATABASECHANGELOG** and stores checksums to detect edits to already-run definitions.

**runInTransaction is not a tool to "bypass history".** Once a changeset has deployed to a shared environment:

- Keep `id`, `author`, logical path, and content of the executed changeset unchanged.
- Do not flip `runInTransaction` from `true` to `false` inside a historical changeset just to try working around an incident.
- Do not edit SQL and run `clear-checksums` to hide history edits.
- To adjust schema, create a new changeset; to recover from a deployment failure, inspect actual database state and `DATABASECHANGELOG` records before deciding.

Actual changes and history can diverge due to failures in non-transactional changesets. Resolution requires reconciling data/schema, logs, and changeset metadata; never manually insert a row into `DATABASECHANGELOG` or force `MARK_RAN` just to push the pipeline forward.

### What role does DATABASECHANGELOGLOCK play?

Liquibase uses **DATABASECHANGELOGLOCK** to coordinate migration processes and prevent multiple processes from updating the same database concurrently. This lock does **not** turn non-transactional changes into an atomic transaction. If a process is interrupted, verify no migration is still running before releasing a stuck lock.

## 9. Preconditions and choosing onFail in non-transactional changesets

Preconditions verify state prior to execution. For instance, before `CREATE INDEX CONCURRENTLY`, verify the table exists and the index name does not yet appear.

Common `onFail` values:

| onFail | Primary behavior | When using with sensitive migrations |
|---|---|---|
| **HALT** | Stops when the condition fails | Usually the safest choice when database state requires investigation |
| **WARN** | Logs a warning and continues running the changeset | Use only if failing the condition does not affect correctness |
| **CONTINUE** | Skips the changeset on this run; not recorded as executed | Useful in well-designed scenarios; avoid overuse |
| **MARK_RAN** | Records the changeset as ran without executing changes | Only after verifying the database already matches the desired state |

With `CREATE INDEX CONCURRENTLY`, a precondition checking only **indexExists** is not enough to prove an existing index is valid, structurally correct, or finished building. If index creation failed, inspect the catalog and actual state before considering `MARK_RAN` or retrying.

Note: preconditions evaluated before a changeset **do not eliminate race conditions**; between the check and SQL execution, another system could alter the schema. Coordinate deployment permissions, locking configuration, and migration plans.

## 10. runInTransaction and rollback: related yet distinct concepts

In Liquibase, a changeset's **rollback** section describes how to **undo an already-deployed change**. It is not guaranteed to run automatically whenever a changeset fails mid-way.

Non-transactional SQL example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-005
      author: schema-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            sql: CREATE INDEX CONCURRENTLY idx_orders_status ON orders (status)
      rollback:
        - sql:
            sql: DROP INDEX CONCURRENTLY IF EXISTS idx_orders_status
~~~

If the changeset succeeds and is recorded in history, Liquibase's rollback mechanism can invoke the declared rollback block after checking rollback SQL and database conditions. If `CREATE INDEX CONCURRENTLY` fails before completion, do not assume Liquibase rollback will automatically run to drop the incomplete index.

A good rollback answers:

1. Is the reversing operation valid when run outside a transaction?
2. If partial DDL/data was applied, what state must be inspected before rolling back?
3. Will rollback cause data loss or impact locks, indexes, or live queries?
4. If rollback is unsafe, should a new changeset fix forward (**forward fix**) instead?
5. Has the procedure been tested on a database copy with matching data and DBMS version?

For example, a `DROP COLUMN` rollback permanently loses that column's data even if `DROP` runs inside a transaction. Technical rollback capability does not mean business data recovers itself.

## 11. Designing changesets by transactional goal

Suppose you need to add a column, backfill data, and create an index on a very large `orders` table. Instead of lumping everything into one changeset, split into steps with clear goals.

### Step A: add column with default transaction

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-006
      author: order-team
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: processing_state
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            tableName: orders
            columnName: processing_state
~~~

This is an independent schema change. Verify whether the DBMS supports transactions for `ALTER TABLE` if expecting atomic rollback at the changeset level.

### Step B: planned backfill

Large backfills can cause locks, spike WAL/redo logs, or keep transactions open too long. Depending on size and business needs, teams can use a transactional DML changeset, multiple controlled small batches, or a separate data job capable of restarting and tracking progress. Never set `runInTransaction=false` on a multi-million-row `UPDATE` just to avoid a long transaction; design update scope, batching, and recoverability first.

If moving the backfill to a job outside Liquibase, clearly document ownership boundaries: which job performs updates, what completion criteria look like, and when subsequent changesets are allowed to run.

### Step C: create index outside transaction when required by DBMS

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-007
      author: order-team
      dbms: postgresql
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - columnExists:
            tableName: orders
            columnName: processing_state
      changes:
        - sql:
            sql: CREATE INDEX CONCURRENTLY idx_orders_processing_state ON orders (processing_state)
      rollback:
        - sql:
            sql: DROP INDEX CONCURRENTLY IF EXISTS idx_orders_processing_state
~~~

This step is a legitimate case for `false`. Separating it avoids mixing index-creation DDL with data backfills inside one non-atomic changeset.

### Coordinating with running applications

If the application still uses the old schema, follow **expand-contract**: add new structures in a backward-compatible way, deploy application versions reading/writing appropriately, migrate data if needed, and drop old structures only once zero dependencies remain. `runInTransaction` does not replace compatibility planning between application versions and schema.

## 12. Execution failure: what investigation sequence to follow?

When Liquibase reports an error on a **runInTransaction=false** changeset, follow a verified sequence:

1. **Halt automatic retries:** avoid repeating DDL or DML before understanding existing impact.
2. **Capture changeset and environment details:** `id`, `author`, path, DBMS/version, timestamp, SQL, and error logs.
3. **Check still-running processes:** especially with `CREATE INDEX CONCURRENTLY`, which can take significant time.
4. **Inspect actual database state:** tables, columns, indexes, constraints, data; in PostgreSQL, check index validity in the catalog.
5. **Check DATABASECHANGELOG:** does the changeset have an `EXECUTED`/`RERAN`/`MARK_RAN` entry, or is it still pending?
6. **Check DATABASECHANGELOGLOCK:** touch the lock only after confirming no migration is actively running.
7. **Pick a recovery strategy:** clean up incomplete remnants, fix forward, or perform a verified rollback; clearly assess data impact.
8. **Re-verify:** run `validate`, `status`, planned SQL, and inspect database state; resume the pipeline only once everything is consistent.

On PostgreSQL, a query checking for invalid indexes can inspect the catalog as follows:

~~~sql
SELECT n.nspname AS schema_name,
       c.relname AS index_name,
       i.indisvalid,
       i.indisready
FROM pg_class AS c
JOIN pg_index AS i ON i.indexrelid = c.oid
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE c.relname = 'idx_orders_created_at';
~~~

This is a **read-only** diagnostic query. Never rely on a single column alone to judge overall index safety; combine index build status, logs, and business queries.

### Why not edit history to make it "match"?

A row in `DATABASECHANGELOG` does not prove every non-transactional operation finished if the environment previously errored. Conversely, the absence of a history row does not prove no SQL touched the database. Manually inserting/deleting/editing history records can cause Liquibase to skip a needed change or re-run an already-effective change. Resyncing history requires careful evaluation and explicit governance.

## 13. Pre-deployment verification

An appropriate verification sequence for sensitive changesets:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

These commands assume connection details and changelog are configured. **validate** checks changelog structure and supported issues; **status** identifies pending changesets; **update-sql** displays planned SQL; **update** applies migrations; **history** inspects deployment history.

Key points to verify:

- For SQL requiring execution outside transactions, verify **runInTransaction: false** directly in the changeset and review generated SQL on the exact target DBMS.
- Use a test database with production-like history to gauge actual SQL, runtime, locks, and recoverability.
- Split non-transactional statements into small, purposeful changesets with post-execution checks.
- Verify preconditions, `dbms`, `context`, `label`, rollback, and partial-change recovery plans.
- Do not assume `update-sql` proves runtime safety: it does not simulate locks, data volume, or mid-statement failures.
- Maintain one controlled migration deployment flow, avoiding uncoordinated concurrent runs from multiple instances or pipelines.

## 14. Spring Boot and CI/CD integration

Spring Boot can integrate Liquibase at application startup. Basic configuration example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

**runInTransaction** is declared **inside each changeset**, not as a Spring Boot flag that turns off transactions for the entire changelog.

For products with multiple instances or environments, decide who owns migration execution:

- **Application startup runs Liquibase:** ensure consistent Liquibase configuration and controlled rollout.
- **CI/CD pipeline runs Liquibase:** integrate `validate` and SQL review into the pipeline; allow only one deployment step to run `update` against a target database at a time.
- **Dedicated migration job:** fits sensitive DDL needing monitoring or long runtimes; manage credentials, progress tracking, and recovery procedures.

In all approaches, setting `runInTransaction=false` on a changeset does not replace multi-instance coordination. `DATABASECHANGELOGLOCK` handles Liquibase locking, while operations must still govern application versions and risky changes.

### Review checklist for a runInTransaction=false changeset

| Review question | Reason |
|---|---|
| Does the DBMS genuinely forbid running this statement inside a transaction? | Avoid disabling transactions unnecessarily |
| Does the changeset contain exactly one primary operation? | Minimize partial-change blast radius |
| Could the SQL leave intermediate state or invalid objects? | Prepare diagnostics and recovery |
| Are preconditions tight enough and `dbms` properly scoped? | Prevent running on the wrong schema or DBMS |
| Was planned SQL reviewed and tested on the target DBMS/version? | Reduce environment discrepancies |
| Is there a verified rollback or forward-fix plan? | Proactively handle failures |
| Were load, locks, and deployment windows evaluated? | Limit application impact |
| Is there a plan to reconcile `DATABASECHANGELOG` if the command fails? | Keep history aligned with actual state |

## 15. Practice scenarios

### Scenario A: CREATE INDEX CONCURRENTLY on PostgreSQL

An `orders` table handles heavy write traffic. The team needs an index on `created_at` while minimizing write locks. Create a PostgreSQL changeset with a single `CREATE INDEX CONCURRENTLY`, `runInTransaction=false`, preconditions checking the table and index name, and a `DROP INDEX CONCURRENTLY` rollback. Before production, inspect the SQL, test on a database with substantial data, and simulate an interruption to practice identifying invalid indexes.

**Key takeaway:** `false` has a clear technical justification; isolate the operation; have a non-transactional recovery procedure.

### Scenario B: adding two columns on PostgreSQL

A changeset uses two consecutive `addColumn` steps. The database supports transactional DDL for those commands. Should you switch to `runInTransaction=false` to "reduce lock risk"?

**Hint:** No. Keeping `true` or default helps roll back uncommitted parts on error. If locks last too long, analyze the SQL and deployment strategy rather than blindly disabling transactions. Whether to place two columns in one changeset or two depends on verification needs and how tightly related they are.

### Scenario C: MySQL DDL fails after the first statement succeeds

A changeset with `runInTransaction=true` runs two `ALTER TABLE` statements, and the second `ALTER` fails. Can you assert the first `ALTER` rolled back?

**Hint:** No. Check the implicit-commit behavior of your MySQL version and `ALTER` types, then verify the actual schema and `DATABASECHANGELOG`. Setting `true` only expresses how Liquibase attempts to organize the transaction.

### Scenario D: non-transactional changeset modified data without history

A `runInTransaction=false` changeset has an `UPDATE` followed by an `INSERT`. `UPDATE` took effect, `INSERT` failed. The team considers marking status as `MARK_RAN` to push the deployment past that step.

**Hint:** That risks masking incomplete data changes. Determine the post-`UPDATE` state, unmet conditions, retry impact, and fix/undo plan. Update history to an accurate state only after full verification and explicit governance approval.

## 16. Summary

**runInTransaction: true** is the default and fits most changesets; it asks Liquibase to manage transactions at the changeset level when supported by the database. **runInTransaction: false** should only be used for clear technical or operational reasons, classically SQL such as PostgreSQL `CREATE INDEX CONCURRENTLY` that must execute outside a transaction.

No attribute can guarantee atomicity beyond what the DBMS itself supports. No transaction automatically wraps an entire changelog merely via per-changeset settings. When a non-transactional change fails, partial schema or data changes may persist out of sync with `DATABASECHANGELOG`.

The core lesson in Liquibase migration management is **controlling change boundaries**: write small changesets, choose transaction modes matching SQL and DBMS capabilities, verify SQL, design rollbacks or forward fixes, govern deployment history, and monitor actual state in every environment.
