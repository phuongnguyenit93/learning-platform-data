# Choosing runInTransaction for Statements with Special Requirements

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Transactions and Locking** chapter explains how to choose **runInTransaction** when a SQL statement has special transaction requirements, especially commands that **cannot run inside a transaction block**.

A safe schema change needs more than valid SQL. You must know whether the statement can participate in a transaction, how far the DBMS truly supports rollback, how Liquibase records history on success or failure, and how to recover if only part of an operation completed. Therefore, **runInTransaction: false** is not a general trick to "run migrations faster"; it is a choice that alters a changeset's safety boundary.

After this lesson, you will be able to distinguish changeset-level transactions from Liquibase coordination locks, decide when to keep the default **true**, when you must use **false**, write a PostgreSQL migration creating a **CONCURRENTLY** index, recognize partial failure risks, and design verification, rollback, or forward-fix steps.

## 1. Transactions and Changesets in Liquibase

A **changeset** is an identifiable deployment unit consisting of **id**, **author**, and changelog path. Liquibase compares them against **DATABASECHANGELOG** to determine whether it has been deployed. By default, a changeset's **runInTransaction** attribute is **true**.

When **runInTransaction: true** and the DBMS supports transactions for the changes being executed, Liquibase attempts to run the changeset's statements inside **a single transaction**. If a statement fails before commit, the transaction mechanism can roll back earlier operations in the changeset. However:

- **One changeset does not equal the entire changelog.** If changeset A has already committed, a failure in changeset B does not mean A is automatically rolled back.
- **Not all DDL can be rolled back.** Many DBMSs have implicit commits or exceptions depending on statement type.
- **Not all effects live inside the database.** Operations that perform external work or advance sequences may exhibit behavior that is not undone by a normal transaction.
- **DBMS rollback differs from Liquibase rollback.** A transaction ROLLBACK on error is one mechanism; the Liquibase rollback command to reverse a recorded migration is another, usually requiring rollback SQL or reversible change types.

For example: on PostgreSQL, many standard **ALTER TABLE** statements can sit inside a transaction. Yet **CREATE INDEX CONCURRENTLY** cannot run inside a transaction block. Leaving the default true for this command usually causes the server to reject it; in that case, you need a changeset with **runInTransaction: false**.

## 2. How Do runInTransaction: true and false Actually Differ?

**runInTransaction** is a **changeset** attribute. It tells Liquibase whether to wrap the changeset's changes in a Liquibase-managed transaction.

| Attribute | Intended Execution | Benefits | Risks/Limitations |
|---|---|---|---|
| **true** (default) | Runs changeset changes inside a transaction if supported by the DBMS | Helps limit partial application of a changeset, simplifies error handling | Invalid for transaction-prohibited commands; implicit-commit DDL can still break atomicity |
| **false** | Does not wrap all changeset changes in a single Liquibase-managed transaction | Allows running certain statements that must execute outside a transaction block | With multiple operations, a mid-flight failure can leave partial changes behind; history and schema can drift |

**runInTransaction: false does not mean disabling all database transaction mechanisms.** Individual statements and drivers still obey the DBMS's transaction/autocommit semantics. It only tells Liquibase not to wrap the entire changeset in one overarching transaction as usual.

An illustration:

~~~text
Changeset A (runInTransaction: true)
    BEGIN (if supported by DBMS)
      DDL/DML #1
      DDL/DML #2
    COMMIT or ROLLBACK

Changeset B (runInTransaction: false)
      Special command #1
      [no shared transaction wrapping the whole changeset]
      Special command #2
      [if it fails here, the previous command may already have taken effect]
~~~

This is a conceptual model, not a log of SQL emitted by every Liquibase version. The DBMS, JDBC driver, executor, and change type determine how statements are actually sent and committed. To be certain, you must test on the exact DBMS being deployed.

## 3. When Is runInTransaction: false Needed?

The most legitimate reason is that **the DBMS forbids executing the statement inside a transaction block**, or a verified tool/native executor has an equivalent requirement.

Some examples to distinguish:

| Database / Statement | Reason to Pay Attention | Handling Approach |
|---|---|---|
| **PostgreSQL: CREATE INDEX CONCURRENTLY** | PostgreSQL forbids running this command inside a transaction block | Isolate into its own changeset and set runInTransaction: false |
| **PostgreSQL: DROP INDEX CONCURRENTLY** | Also forbidden inside a transaction block, with its own restrictions | If used in rollback, test rollback execution outside a transaction |
| **PostgreSQL: REINDEX ... CONCURRENTLY** | Must not run inside a transaction block | Use a dedicated changeset or job verified on your PostgreSQL version |
| **PostgreSQL: VACUUM** | Does not run inside a transaction block | Usually belongs in a separate operational/maintenance task, not a repeatable schema migration |
| **PostgreSQL: CREATE DATABASE** | Cannot run inside a transaction block; also involves privileges and connection scope | Usually provision databases outside the changelog that connects to the application database |
| **DDL commands on MySQL/Oracle** | Many DDL statements cause implicit commit or have distinct transaction semantics | Do not switch everything to false by default; study specific DDL, DBMS/version, and recovery strategy |

Do not overgeneralize that **ALTER TYPE ... ADD VALUE** always requires false on every PostgreSQL version: whether it can execute inside a transaction and when the new enum value becomes usable differ across PostgreSQL versions. Evaluate based on the target version and how the value is used in the same transaction.

Conversely, do not set **false** for every "heavy DDL" changeset. A statement that locks a table for a long time does not need to run outside a transaction; splitting migrations, optimizing statements, scheduling windows, and setting timeouts are usually the right solutions.

## 4. Primary Example: CREATE INDEX CONCURRENTLY on PostgreSQL

Suppose a system has a **purchase_order** table with millions of rows and a **customer_id** column frequently used in filters/joins. The team needs to add an index to improve performance while reducing impact on concurrent writes.

PostgreSQL supports:

~~~sql
CREATE INDEX CONCURRENTLY idx_purchase_order_customer_id
ON public.purchase_order (customer_id);
~~~

Unlike regular **CREATE INDEX**, the **CONCURRENTLY** variant is designed to reduce blocking of INSERT/UPDATE/DELETE operations while building the index, though it performs extra table scans, may wait for active transactions, and has its own limitations. It **does not mean zero locks, zero performance impact, or always finishing quickly**.

If you put that statement in a default Liquibase changeset, PostgreSQL may throw an error along the lines of: **CREATE INDEX CONCURRENTLY cannot run inside a transaction block**. The proper fix is to isolate the statement into a standalone changeset and set **runInTransaction: false**.

### YAML Changelog Example

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-order-customer-index-concurrently
      author: database-team
      dbms: postgresql
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: purchase_order
        - columnExists:
            schemaName: public
            tableName: purchase_order
            columnName: customer_id
        - not:
            - indexExists:
                schemaName: public
                tableName: purchase_order
                indexName: idx_purchase_order_customer_id
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY
                idx_purchase_order_customer_id
              ON public.purchase_order (customer_id);
      rollback:
        - sql:
            splitStatements: false
            sql: |
              DROP INDEX CONCURRENTLY
                IF EXISTS public.idx_purchase_order_customer_id;
~~~

Explanation of decisions:

- **dbms: postgresql**: this is PostgreSQL-specific SQL; it will not run verbatim on other DBMSs.
- **runInTransaction: false**: avoids wrapping CREATE INDEX CONCURRENTLY in a Liquibase-managed transaction.
- **A single SQL statement in changes**: reduces the risk of a changeset executing halfway and failing on a later statement.
- **splitStatements: false**: passes the SQL block as one statement; specifically prevents unnecessary statement splitting.
- **preConditions**: halts if the table or column is missing, or if an index with the same name already exists before deployment. They do not prove an existing index is valid or matches the columns.
- **rollback**: specifies the suggested reversal statement; verify that Liquibase executes the rollback outside a transaction on your DBMS/version and ensure the index was genuinely created by this changeset.

**Rollback note:** DROP INDEX CONCURRENTLY has restrictions for indexes backing constraints, partitioned indexes, and specific database states. In many production scenarios, a forward-fix or monitored index replacement can be safer than automatic rollback. Never run performance-impacting rollback commands on production without review.

## 5. Why Should a Changeset Contain Only One Non-Transactional Operation?

Consider a seemingly convenient changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: risky-multiple-indexes
      author: database-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY idx_order_customer
              ON public.purchase_order(customer_id);
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY idx_order_created
              ON public.purchase_order(created_at);
~~~

If the first index is created successfully but the second fails, the database may already hold the first index while Liquibase has not recorded the changeset as completed in history. A retry may hit an **index already exists** error on the first statement. Database state becomes hard to reason about, especially across consecutive releases.

The better approach is to **split into two changesets**, each with one independent statement and corresponding checks:

~~~text
010-create-order-customer-index-concurrently   [false, 1 statement]
011-create-order-created-index-concurrently    [false, 1 statement]
~~~

Splitting does not eliminate the chance that a single statement leaves an intermediate state upon failure, but it clarifies which object to inspect or repair and minimizes partially succeeded operations inside one changeset.

**Do not work around it by setting onFail: MARK_RAN when an index exists.** Matching by name does not guarantee the definition matches; PostgreSQL can even leave behind an **invalid** index after a failed CREATE INDEX CONCURRENTLY. If you blindly MARK_RAN, the pipeline may report success while queries do not get the expected index.

## 6. Verifying the Index After CONCURRENTLY

On PostgreSQL, merely checking that the index name exists is not enough. A failed CREATE INDEX CONCURRENTLY run can leave an index with **indisvalid = false**. Depending on when it failed, the planner will not use the index while writes may still pay maintenance overhead.

You can query metadata:

~~~sql
SELECT
    ns.nspname AS schema_name,
    idx.relname AS index_name,
    i.indisready,
    i.indisvalid
FROM pg_class AS idx
JOIN pg_namespace AS ns ON ns.oid = idx.relnamespace
JOIN pg_index AS i ON i.indexrelid = idx.oid
WHERE ns.nspname = 'public'
  AND idx.relname = 'idx_purchase_order_customer_id';
~~~

Interpretation:

- **No rows**: the index does not exist under the queried name/schema.
- **indisvalid = true**: the index is marked valid for its intended use.
- **indisvalid = false**: the index is in an invalid state and must be investigated before considering the migration successful.
- **indisready** indicates whether the index is ready to receive updates from write operations; it does not replace checking indisvalid.

Also verify column definitions, index method, uniqueness, and partial index predicates if any, using **pg_indexes.indexdef** or an appropriate metadata query tool. Do not trust just the index name or a changeset row in DATABASECHANGELOG.

If an invalid index exists after an error, determine whether an index-building session is still active, check logs, waiting transactions, and workload. A controlled recovery procedure can **DROP INDEX CONCURRENTLY** on the broken index and recreate it, or use a reindex strategy suited to your PostgreSQL version. Never drop a valid index actively serving queries.

## 7. Transactions and DATABASECHANGELOGLOCK Are Two Different Mechanisms

Liquibase relies on two critical metadata tables:

- **DATABASECHANGELOG**: records executed changesets, checksums, and deployment metadata.
- **DATABASECHANGELOGLOCK**: coordinates so multiple Liquibase processes do not concurrently update the schema within the same metadata scope.

When setting **runInTransaction: false**, Liquibase **does not skip the coordination lock**. The Liquibase lock and a changeset's transaction boundary solve two different problems:

| Mechanism | Purpose | What It Does Not Guarantee |
|---|---|---|
| runInTransaction | Controls whether Liquibase wraps the changeset in a transaction | Does not guarantee all DBMSs can roll back every DDL |
| DATABASECHANGELOGLOCK | Coordinates Liquibase processes executing updates concurrently | Does not lock out SQL/application writers; does not prevent all data contention |
| Locks used by the DBMS during DDL | Protects structural changes and object access | Not eliminated simply by setting runInTransaction: false |
| Application transactions | Manages business DML executed by the application | Does not replace migration coordination workflows |

A CONCURRENTLY index can run for a long time even though it avoids blocking writes like a regular index build. During that time, Liquibase's lock may still force another Liquibase process to wait. If a job is interrupted mid-way, inspect process status, lock state, and database state before intervening.

**Do not run releaseLocks arbitrarily** merely because a non-transactional change is taking a long time. If a process is genuinely still running, releasing the lock improperly can let two migration processes compete and cause further failures. Only clear a leftover lock after confirming the previous task has finished or failed.

## 8. Failures When Running Outside a Transaction: Impact on History

With **runInTransaction: true** and a DBMS supporting transactional DDL, an error can cause changes in the changeset to roll back via the transaction. With **false**, changes that took effect prior to the error **may remain**, even though Liquibase did not record the changeset as completed.

Scenarios to prepare for:

1. **Statement fails before creating the object:** the database has no new index and the changeset is unrecorded; fix the cause and retry.
2. **Statement fails but leaves an invalid object:** the database holds an invalid index; the changeset is not fully recorded. Clean up/restore state per procedure before re-running.
3. **Database finished applying the change but Liquibase lost connection before writing history:** the object may exist while DATABASECHANGELOG does not reflect the true state. Reconcile metadata, logs, and history rather than trusting only one source.
4. **Multiple statements in a false changeset, last statement fails:** earlier statements may have committed. Avoid this design.
5. **Task recorded as executed, but runtime behavior is wrong:** inspect index/object definition and data instead of assuming a history row proves all business requirements were met.

An important consequence: **runInTransaction: false can leave DATABASECHANGELOG out of sync with actual database objects** after a mid-run error. Readback checks, metadata verification, and CI/CD logging are therefore mandatory for critical migrations.

Do not directly edit the MD5SUM column or mark the changeset MARK_RAN to hide such an error. **Checksums** protect the executed changeset definition; they do not prove the statement produced a valid index or satisfactory data.

## 9. How to Handle Partial Failures Safely

A concise runbook for a failed PostgreSQL **CREATE INDEX CONCURRENTLY** migration:

1. **Halt dependent releases:** do not deploy new application code that expects an unverified index or constraint; preserve logs and failure timestamps.
2. **Verify whether any process is still running:** check Liquibase, database sessions, and index build tasks; do not rush to retry or release locks.
3. **Reconcile index state:** query pg_index, pg_indexes, and the target schema; check whether the index exists, is valid, and covers the right columns.
4. **Reconcile DATABASECHANGELOG:** check whether the changeset was recorded, whether id/author/filename match, and whether there are signs of partial metadata updates.
5. **Classify the failure:** timeout, canceled session, privilege error, insufficient disk space, long-running transactions, colliding index name, or data violating UNIQUE if building a unique index.
6. **Select the recovery path:** if the index is invalid, evaluate controlled drop/reindex; if the index is valid but history missed it, reconcile via a reviewed procedure. Do not manually fabricate or edit Liquibase records.
7. **Retry on staging/replica:** verify command, permissions, timeouts, and rollback/forward-fix plan.
8. **Resume pipeline only with sufficient evidence:** record verification SQL outputs and corresponding history rows.

Example PostgreSQL statement to **drop a verified invalid index** (do not apply mechanically; ensure exact name/schema and satisfy DROP INDEX CONCURRENTLY prerequisites):

~~~sql
DROP INDEX CONCURRENTLY IF EXISTS
    public.idx_purchase_order_customer_id;
~~~

This is an impactful operational command. Do not run it on production while the index is still building, without checking dependencies, or if the name collides with a different valid index.

## 10. Distinguishing Options That Cannot Replace runInTransaction

Several Liquibase options are commonly misused:

| Mechanism | Effect | Does It Solve Transaction-Prohibited Commands? |
|---|---|---|
| **runInTransaction: false** | Does not wrap the entire changeset in a Liquibase transaction | Possibly, if the DBMS allows the command outside a transaction |
| **runAlways: true** | Runs the changeset on every matching update | No; even dangerous for non-repeatable DDL |
| **runOnChange: true** | Allows re-running when checksum changes | No; does not replace choosing transaction boundaries |
| **splitStatements: false** | Controls how Liquibase splits a SQL string into statements | No; the SQL string can still sit inside a transaction if runInTransaction is true |
| **failOnError: false** | Allows certain changeset errors not to halt execution per config | No; can mask divergent state |
| **preConditions** | Checks conditions before applying changes | No; only guards assumptions, does not change server transaction rules |
| **runWith** | Selects an appropriate executor where supported | Not by default; must inspect executor and runInTransaction constraints |

**runInTransaction is set on the changeset**, not on individual SQL change attributes. If a changeset mixes transaction-safe and non-transaction-safe commands, split them into separate changesets.

When using Liquibase native executors for SQL*Plus, psql, or sqlcmd in supported environments, consult version documentation for constraints on combining **runWith** and **runInTransaction**. Do not copy JDBC configurations over to native executors without testing.

## 11. Implicit-Commit DBMSs: false Does Not Mean Safer

On PostgreSQL, many DDL statements can roll back; choosing runInTransaction usually has clear semantics. On MySQL, Oracle, and some other DBMSs, many DDL statements exhibit **implicit commit** behavior or do not support DDL rollback like DML.

For example, a changeset containing:

~~~sql
ALTER TABLE example_table ADD COLUMN note VARCHAR(100);
UPDATE example_table SET note = 'ready' WHERE note IS NULL;
~~~

You cannot assume these two statements roll back together if the UPDATE fails on every DBMS, even when runInTransaction stays at its default true. Exact behavior depends on the DBMS, engine, version, DDL type, and driver.

Therefore, before releasing:

- Determine whether the DBMS supports transactional DDL for the specific command.
- Consider separating schema changes from data backfills.
- Use preconditions to detect schema/data diverging from expectations.
- Review timeouts, locks, and impact of long queries.
- Prepare a forward-fix when atomic rollback is unavailable.

Do not flip to false solely because a DBMS has implicit commit; that does not make DDL "safer." Choosing false must come from **statement/DBMS requirements** or a verified operational workflow, not as a default optimization.

## 12. Choosing runInTransaction for Data Migrations

Many migrations do not create objects but perform **UPDATE** or **INSERT** on data. In those cases, transactions protecting integrity are very important.

For a short data-fix step, keeping the default true is reasonable:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-normalize-customer-status
      author: database-team
      runInTransaction: true
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
      changes:
        - sql:
            sql: |
              UPDATE customer
              SET status = 'ACTIVE'
              WHERE status IS NULL;
~~~

On a supported DBMS, the transaction prevents partial application within the changeset's scope. However, if the table is very large, a long UPDATE can hold locks, generate heavy logs, and hurt performance. The answer is not simply flipping to **false**.

Better strategies include:

- Splitting the backfill into resumable batches with idempotent filter conditions.
- Using a dedicated data job per reviewed design if processing takes many hours.
- Applying expand–migrate–verify–contract so schema and application remain mutually compatible during transition.
- Setting timeouts/throttling limits and tracking processed row counts.
- Switching to false only with a concrete transaction-boundary reason and designed retry/recovery behavior.

**runInTransaction: false does not automatically split a large UPDATE into small batches.** A single UPDATE statement may still act as one DBMS-managed transaction, still holding locks and consuming heavy resources. Batching must be designed in the SQL, job, or application.

## 13. Preconditions and Guards Before Special Commands

When choosing false, increase controls **before** and **after** the change.

Before CREATE INDEX CONCURRENTLY, verify:

- The table and column exist in the right schema.
- The index name is not already used for another definition.
- The index type/expression is supported by the target PostgreSQL version.
- No invalid index remains from a prior run.
- The database has sufficient disk space and no long-running transactions causing unexpected waits.
- The migration account has adequate privileges and timeouts accommodate the task.

An **indexExists** precondition checks existence in metadata, not full structure, validity, or build status. If an index already exists, prefer **HALT** so an operator inspects it; do not default to **MARK_RAN**.

**onFail: HALT** triggers when the condition evaluates cleanly but is unmet; **onError: HALT** triggers when evaluating the condition itself errors. Preconditions do not replace verifying **indisvalid** after the command runs.

Do not treat **validate** as proof that PostgreSQL will allow SQL to run outside a transaction. Validate checks changelog structure and certain static conditions; server transaction errors only surface when SQL actually executes in the real context.

## 14. Spring Boot and CI/CD Integration

Liquibase can run during Spring Boot startup or in a dedicated pipeline migration job. Application-driven configuration example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

When a **runInTransaction: false** changeset takes a long time, having multiple application replicas boot simultaneously and wait on migrations can slow down rollouts or hit timeouts. Liquibase uses DATABASECHANGELOGLOCK to coordinate, but it does not eliminate index build duration, resource contention, or external timeouts.

For production systems, a dedicated migration job typically provides better progress visibility and coordination:

~~~text
Pull request
    |
    v
Validate changelog + review SQL
    |
    v
Test migration on replica or staging
    |
    v
Preflight metadata, privileges, locks, disk space
    |
    v
CI/CD migration job (Liquibase update)
    |
    v
Postflight: valid index + accurate DATABASECHANGELOG
    |
    v
Deploy application version depending on the change
~~~

**Note:** do not assume **liquibase update-sql** reveals the full runtime transaction behavior identically to running update. It is very useful for reviewing anticipated SQL, yet you still need a test environment matching production's DBMS and version.

Set timeouts consistently across CI/CD jobs, JDBC, database, and infrastructure according to the operation's characteristics. If an index build may take a long time, the pipeline should emit logs and progress signals; disabling timeouts unconditionally or allowing automatic retries without state checks can make things worse.

For multi-version application rollouts, check **compatibility**: performance indexes can usually be created ahead of the code that uses them, whereas mandatory schema/data changes must be sequenced across old and new application versions.

## 15. Verified Practice Workflow

Assume you have PostgreSQL and Liquibase CLI connected to the right test database with a purchase_order table and customer_id column:

**Step 1 — Inspect schema and history.** Check existing tables, columns, colliding index names, and DATABASECHANGELOG. Note table size, privileges, and PostgreSQL version.

**Step 2 — Add the CREATE INDEX CONCURRENTLY changeset.** Use the section 4 example with **runInTransaction: false**, a single SQL statement, and a reviewed rollback. Do not reuse an existing object name.

**Step 3 — Validate and review SQL.**

~~~shell
liquibase validate
liquibase update-sql
~~~

These commands assume liquibase.properties or equivalent flags supply the changelog, JDBC URL, driver, and credentials.

**Step 4 — Update on test.**

~~~shell
liquibase update
liquibase status --verbose
~~~

Inspect logs to confirm the changeset executed without reporting a transaction block error.

**Step 5 — Postflight.** Query **pg_index.indisvalid**, **pg_indexes.indexdef**, and DATABASECHANGELOG. Measure duration and resource usage, and inspect query plans where meaningful. Do not conclude an index is helpful just because creation succeeded.

**Step 6 — Controlled failure test.** On a database copy, simulate a colliding index name or interrupt the task through an authorized safe method; observe how history and metadata can diverge. Never induce intentional failures on production.

**Step 7 — Test rollback or forward-fix.** Verify DROP INDEX CONCURRENTLY only when prerequisites are met, and confirm Liquibase executes the rollback outside a transaction if using that SQL. After rollback, inspect both database objects and DATABASECHANGELOG.

**Step 8 — Promote to CI/CD.** Run the reviewed changelog through staging and production, accompanied by index status checks, lock monitoring, and result reporting before deploying the application.

Example history check on PostgreSQL:

~~~sql
SELECT id, author, filename, exectype, md5sum, dateexecuted
FROM databasechangelog
WHERE id = '010-create-order-customer-index-concurrently';
~~~

If an executed row exists, proceed to verify the actual index. If no row exists yet the index exists, **do not immediately re-run**; determine whether it is a valid index from a partial run or an object created externally.

## 16. Common Operational Errors

| Symptom | Likely Cause | Remediation Path |
|---|---|---|
| "cannot run inside a transaction block" | Statement requires non-transactional execution; changeset is true | Isolate statement, set runInTransaction false after DBMS verification |
| Index exists after job failure | CREATE INDEX CONCURRENTLY started and left an object behind | Check indisvalid/indisready and DATABASECHANGELOG |
| Retry reports "relation already exists" | Previous run created the index or left an invalid index | Reconcile metadata; do not automatically MARK_RAN |
| Index build waits for a long time | Long-running transaction, heavy workload, low resources | Inspect sessions/locks, index build progress, timeouts |
| Database shows index exists, query still slow | Invalid index, suboptimal definition, planner chooses another plan | Inspect definition/validity, statistics, and query execution plan |
| Migration is true yet DDL did not roll back | DBMS has implicit commit or non-transactional DDL | Verify behavior per DBMS and prepare forward-fix |
| Migration is false and ran into half-done state | Multiple SQL in one changeset or error after partial effects | Split changesets, strengthen postflight, maintain recovery runbook |
| Liquibase lock still held | Job still running or interrupted before lock release | Verify active processes before touching DATABASECHANGELOGLOCK |
| Hibernate or app startup timeout | Long-running Liquibase migration during startup | Run migrations via dedicated job or adjust rollout |
| Checksum mismatch after editing SQL | Edited an already-deployed changeset | Restore original content, add a new changeset for changes |

**Do not directly modify DATABASECHANGELOG**, and do not use clear-checksums or releaseLocks as a universal fix for every error. Those actions can hide real discrepancies or allow overlapping migrations.

## 17. Scenario Exercises

The team has three requirements:

**Scenario A:** add column **customer.status** on PostgreSQL via standard ALTER TABLE. The migration must undo if a statement inside the changeset fails. **Choice:** keep default **runInTransaction: true** if supported by DBMS/DDL type, add suitable preconditions, and test rollback.

**Scenario B:** create an index on **purchase_order**, which has heavy write traffic, using **CREATE INDEX CONCURRENTLY**. **Choice:** dedicated changeset, **runInTransaction: false**, single SQL statement, pre- and post-execution index metadata checks, and invalid-index recovery scenario.

**Scenario C:** backfill 20 million rows; a long transaction causes locks and huge transaction logs. **Choice:** do not treat false as a sufficient solution. Build idempotent batches, throttle speed, monitor progress, coordinate with application versions, and decide after evaluation whether to run in Liquibase or a separate job.

Self-check question: if changeset B reports an error yet an index with the same name appears, can you use **onFail: MARK_RAN** to skip it? **No.** You must inspect the definition, validity, origin, and history before deciding how to record or recover. An invalid index does not equal a successful migration.

## 18. Decision Checklist for runInTransaction

- [ ] Verified exact DBMS, server version, Liquibase version, and JDBC/executor.
- [ ] Verified whether the statement is allowed inside a transaction block.
- [ ] Kept runInTransaction: true unless there is a concrete practical reason to disable it.
- [ ] When false is required, limited each changeset to the smallest independent operation possible.
- [ ] Reviewed failure behavior after the database applies partial work.
- [ ] Defined mandatory preconditions with appropriate onFail/onError settings.
- [ ] Prepared postflight queries verifying actual objects rather than checking DATABASECHANGELOG alone.
- [ ] Reviewed anticipated SQL and tested on a DBMS compatible with production.
- [ ] Checked locks, timeouts, connections, and impact on writers.
- [ ] Prepared a verified rollback or forward-fix plan, especially for non-transactional commands.
- [ ] Accounted for dependencies with Spring Boot/JPA applications and CI/CD jobs.
- [ ] Preserved deployed changesets without tampering with checksums or history.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, **runInTransaction** is a tool for defining transaction boundaries per changeset, not a system-wide safety toggle. Prefer transactions when supported; use **false** only for statements with special requirements like **CREATE INDEX CONCURRENTLY**, and compensate for the loss of atomic rollback with small changesets, preconditions, metadata checks, recovery runbooks, and deployment controls. By combining these mechanisms with DATABASECHANGELOGLOCK, checksums, history, and CI/CD, teams can execute migrations meeting DBMS constraints while keeping failure risks under control.
