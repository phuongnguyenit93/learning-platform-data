
# Liquibase Coordination Locks and Database Object Locks

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When multiple applications, pipelines, or processes connect to the same database, two kinds of locks are easily confused: **Liquibase's coordination lock**, which prevents multiple Liquibase processes from running migrations concurrently without coordination; and **object/transaction locks managed by the DBMS**, which protect consistency when executing DDL or DML on tables, rows, metadata, and other resources.

This lesson belongs to the **Transactions and Locking** chapter and explains the difference, how they interact, why a pipeline can wait even after Liquibase acquires the coordination lock, and how to safely handle stalled migrations, long lock waits, or mid-run failures. The content applies to migrations run from the CLI, Maven/Gradle plugins, Spring Boot, or CI/CD, with illustrative examples for PostgreSQL, MySQL, SQL Server, and similar DBMSs.

After this lesson, you should be able to: read DATABASECHANGELOGLOCK state; distinguish a Liquibase lock from a database lock; diagnose blocked sessions, deadlocks, and lock timeouts; decide when you **must not** release a lock; and design schema/data changes that minimize application blocking across environments.

## 1. Two Lock Layers Solving Two Different Problems

| Aspect | Liquibase Coordination Lock | DBMS Object/Transaction Locks |
|---|---|---|
| Goal | Coordinates Liquibase commands managing a shared migration history | Protects consistency when transactions, DDL, and DML access database resources |
| Responsible component | Liquibase's lock service and the default DATABASECHANGELOGLOCK table | Lock manager of PostgreSQL, MySQL, SQL Server, Oracle, etc. |
| Target | Permission to proceed with Liquibase migration on the configured database/schema | Rows, tables, indexes, metadata/schema, pages, keys/ranges, or other resources |
| Lifetime | Typically while Liquibase holds permission to run the migration task, released on normal completion | Depends on statement, transaction, DBMS, and lock mode |
| Scope | Liquibase processes pointing to the same lock mechanism/table | Any session accessing locked objects, including non-Liquibase applications |
| Directly protects application data? | No; does not replace transactions/isolation | Yes, per DBMS rules |
| Prevents manual schema edits outside Liquibase? | No | May conflict/wait via corresponding DBMS locks, not via DATABASECHANGELOGLOCK |
| During incidents | A lock state may remain held after an abnormal job termination | Blocking sessions, deadlocks, lock timeouts, or unfinished transactions may exist |

**Core takeaway:** holding the Liquibase lock does not mean SQL can execute immediately. Liquibase may hold migration permission while **waiting on a table lock or metadata lock** held by another application. Conversely, if an application transaction holds a lock on customer, that does not mean it owns DATABASECHANGELOGLOCK.

## 2. Typical Sequence When Liquibase Runs Update

A simplified flow:

~~~text
Pipeline / application invokes Liquibase update
                |
                v
Read connection config, changelog, history
                |
                v
Request migration execution permission
via DATABASECHANGELOGLOCK
                |
          +-----+------+
          |            |
       Acquired    Already held
          |            |
          v            v
   Determine pending  Wait/retry or error
   changesets         per configuration
          |
          v
   Evaluate applicable conditions
          |
          v
   Send DDL/DML to DBMS
          |
          v
   DBMS resolves object locks,
   transactions, wait/deadlock/timeout
          |
          v
   Update DATABASECHANGELOG
   based on migration result
          |
          v
   Release Liquibase lock
   when command completes normally
~~~

This model illustrates the order of responsibilities, not every internal call of every Liquibase version. Certain checks, validations, or history table initializations may occur at different points depending on mechanism and command. The key point to retain is: **Liquibase coordinates running migrations**, while the DBMS decides **whether the actual statement acquires resource locks and executes**.

For rollbacks or other database-changing commands with locking mechanisms, you still need to consider both lock layers. Do not assume read-only commands like status or validate always acquire the coordination lock in the same way as update.

## 3. The DATABASECHANGELOGLOCK Table and Column Meanings

By default, Liquibase creates/uses a table named **DATABASECHANGELOGLOCK** to coordinate migrations. In standard configurations, the table holds one coordination lock row with these primary columns:

| Column | Typical Meaning |
|---|---|
| ID | Lock row identifier; default setup typically uses ID=1 |
| LOCKED | Flag indicating whether the Liquibase lock is currently held per table state |
| LOCKGRANTED | Timestamp recorded when the lock was granted |
| LOCKEDBY | Descriptive host or process info recorded as holding the lock |

Reference **read-only** query:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

This SQL is valid only when the lock table uses the default name and schema or the right schema is selected. If Liquibase is configured with **databaseChangeLogLockTableName**, a separate history schema, or another naming convention, query the corresponding location. Access privileges and boolean representations also depend on the DBMS.

Illustrative result:

~~~text
ID | LOCKED | LOCKGRANTED          | LOCKEDBY
1  | true   | 2026-11-19 14:05:10  | migration-job@runner-01
~~~

This shows **the table records that the lock is held**. It does not by itself prove the job is still active, show which table a transaction is blocking, or prove migration SQL succeeded. The timestamp and LOCKEDBY value are clues to investigate alongside CI/CD logs and database sessions.

## 4. DATABASECHANGELOG and DATABASECHANGELOGLOCK Are Not the Same

The two tables serve distinct roles:

- **DATABASECHANGELOG** records changeset history by id, author, FILENAME, checksum, EXECTYPE, timestamp, etc. It answers "which changesets have been processed on this database?".
- **DATABASECHANGELOGLOCK** coordinates permission to run migrations. It answers "does Liquibase currently record a process holding migration permission?".

For example, a pipeline may acquire the lock yet not finish any new changeset because it is waiting for a DDL lock. In that case:

1. DATABASECHANGELOGLOCK may show LOCKED=true.
2. DATABASECHANGELOG has no row yet for the new changeset.
3. The DBMS may have a session waiting on the table due to a lock held by an application transaction.

Seeing LOCKED=true and deleting rows from DATABASECHANGELOG or altering checksums is **solving the wrong problem**. Conversely, just because DATABASECHANGELOG lists all expected changesets does not mean no other process is currently holding the lock to evaluate new updates.

## 5. Coordination Lock Scope: Same Database and Same History Config

The Liquibase lock coordinates Liquibase commands **using the same effective lock table**. In projects with multiple schemas, multiple databases, and multiple services, this scope must be identified accurately.

Some scenarios:

- Two Spring Boot pods pointing to **the same database and the same DATABASECHANGELOGLOCK**: they contend for the same lock. One pod gets permission to run migrations first; the other typically waits.
- Two pipelines pointing to **two different databases**: each database has its own history and lock; they do not coordinate with each other.
- Two Liquibase jobs pointing to the same database but configured with **different lock table names or different schemas**: they may not share the same coordination mechanism even while modifying the same application tables. This is a dangerous setup if migrations depend on each other.
- A DBA running ALTER TABLE manually: this operation is not a Liquibase process participating in the coordination lock; the DBMS can still encounter resource contention if both run concurrently.

Do not treat DATABASECHANGELOGLOCK as a **general-purpose distributed lock** for the entire application or all systems. It serves Liquibase migration management and does not replace business locks, leader election, job schedulers, or deployment ordering across services.

## 6. Two Concurrent Liquibase Processes: What Usually Happens?

Suppose two pipelines A and B both try to update the same database:

~~~text
Time      Pipeline A                       Pipeline B
T0        Starts update                    Starts update
T1        Acquires Liquibase lock          Fails to acquire, waits
T2        Runs pending changesets          Continues waiting
T3        Writes history and releases lock May now acquire lock
T4        Finishes                         Reads current state
T5                                         Skips recorded changesets,
                                           or processes remaining pending ones
~~~

This mechanism reduces the risk of **two Liquibase jobs applying the same changeset to one database simultaneously**. However, it does not guarantee pipelines A and B carry the same changelog revision or compatible code.

If A deploys release 12 and B uses an older changelog from release 11, history and configuration issues can arise when B checks checksums, changelogs, or attempts a rollback. If B carries an unapproved newer revision, acquiring the lock after A can execute migrations out of the organization's intended release order.

**Locks solve concurrency, not release version governance.** You need deployment orchestration that enforces artifacts, schema versions, ordering, and approvals.

## 7. DBMS Locks Arising from DML

While Liquibase holds migration permission, DML statements execute under the DBMS's transaction and isolation mechanisms.

Example:

~~~sql
UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

On a DBMS supporting row-level locking, UPDATE typically acquires appropriate locks on target rows and may wait on another transaction holding conflicting resources. Beyond row locks, the DBMS may use other lock mechanisms depending on access paths, indexes, isolation level, foreign keys, triggers, or MVCC implementation.

Practical impacts:

- Long-lived application transactions holding locks force migration UPDATEs to wait.
- Updating a huge number of rows can hold locks for extended periods and generate large WAL/redo/undo volume.
- Foreign keys or triggers can trigger additional accesses and locks on other tables.
- Lacking a suitable index for the WHERE clause causes more rows to be scanned/touched than expected.
- Replication lag, deadlocks, or timeouts can still happen even after the Liquibase lock was acquired cleanly.

Do not conclude that "the update only modifies 100 rows so there are surely only 100 locks." Locking rules vary by DBMS; for instance, SQL Server lock escalation or MySQL InnoDB gap/next-key locks differ from PostgreSQL.

## 8. DBMS Locks Arising from DDL

Commands such as CREATE INDEX, ALTER TABLE, ADD CONSTRAINT, and DROP COLUMN can require table, schema, or metadata locks. Lock strength and hold duration depend on the DBMS, DDL options, and version.

| Operation Type | Common Risks |
|---|---|
| ADD COLUMN | Requires metadata/schema locks; some variants may require rewriting data |
| ALTER COLUMN TYPE | May require table rewrite, full data scan/validation, and long locks |
| CREATE INDEX | Can read/scan large tables and block certain concurrent operations |
| ADD FOREIGN KEY | May need access/locks on both source and referenced tables; validation takes time |
| DROP COLUMN / DROP TABLE | Can block active queries and break applications still depending on the object |
| RENAME TABLE / COLUMN | Can require metadata locks and create application version compatibility risks |

Not every CREATE INDEX locks exclusively for its entire duration. Some DBMSs provide online/concurrent options, though those carry their own constraints and still require metadata locks or specific wait phases.

PostgreSQL example:

~~~sql
CREATE INDEX CONCURRENTLY idx_customer_status
ON customer (status);
~~~

CREATE INDEX CONCURRENTLY reduces certain blocking impacts compared to standard index creation, but **cannot run inside a transaction block** and has distinct waiting phases. When used via Liquibase, it usually requires a PostgreSQL-specific changeset with suitable transaction configuration, such as runInTransaction: false, tested on the exact version. Running outside a transaction also changes your recovery plan if the statement fails.

## 9. Liquibase Locks Do Not Replace Transactions

A changeset can set **runInTransaction** so Liquibase uses a transaction when supported by the DBMS. Yet coordination locks and transactions serve two separate responsibilities.

| Concept | Question It Addresses |
|---|---|
| DATABASECHANGELOGLOCK | Is another Liquibase process currently coordinating this migration? |
| runInTransaction | Should Liquibase attempt to execute the changeset's changes inside a transaction? |
| DBMS transaction | When are object locks acquired/released, and which changes can roll back? |
| Database isolation | How does this transaction observe and conflict with other transactions? |
| Liquibase rollback | Which sequence of changes executes to reverse history per plan? |

For instance, consider a changeset containing UPDATE followed by ALTER TABLE. Even though Liquibase holds the coordination lock throughout the update, atomicity of the two statements still depends on DBMS transactional DDL support. Several DBMSs implicitly commit on many DDL operations; when the second statement fails, the first statement may already have effects that do not automatically revert as expected.

**runInTransaction: false does not disable DATABASECHANGELOGLOCK.** Conversely, holding DATABASECHANGELOGLOCK does not guarantee all DDL/DML will roll back together. Never use one mechanism to reason in place of the other.

## 10. How Long Are Locks Held?

Three durations deserve monitoring:

1. **Waiting for the Liquibase lock:** before the process gains permission to run migrations; typically caused by another Liquibase job holding the lock table.
2. **Executing changesets:** after acquiring the Liquibase lock, SQL is running or waiting on DBMS locks.
3. **Finalizing and releasing:** updating history, committing/rolling back as applicable, and releasing coordination permission.

A slow migration does not automatically mean **the Liquibase lock is stuck**. It may be legitimately held by a running process performing an index build, large backfill, or waiting on application table locks. Increasing the Liquibase lock wait timeout only lets the second process wait longer; it **does not fix the DBMS session blocking the SQL statement**.

In operations, log separately:

- Time spent waiting for the Liquibase lock.
- Time spent waiting on DBMS locks.
- Actual execution duration per changeset.
- Total migration duration and final outcome.
- Changelog, application, and DBMS versions.

Timeout parameters, retry counts, and option names can vary by Liquibase, JDBC, or DBMS version; verify exact configuration before tuning production.

## 11. Distinguishing Lock Waits, Lock Timeouts, Statement Timeouts, and Deadlocks

Four conditions are often lumped together as "the database is locked," yet each requires different handling.

**Lock wait (blocking):** a transaction/DDL is waiting for a resource held by another session. Waiting may resolve normally once the blocking session commits.

**Lock timeout:** the DBMS or driver refuses to wait longer than the configured threshold to acquire a lock. Identify the blocker and reschedule or shorten the operation.

**Statement/query timeout:** the statement exceeds its overall allowed execution time. It could be slow because of large work, blocking, or a poor execution plan; do not assume a lock automatically.

**Deadlock:** two or more transactions hold resources needed by each other, forming a wait cycle. The DBMS typically detects it and chooses a victim transaction to break the cycle. Long-term fixes require aligning data access ordering, shortening transactions, and controlling concurrency—not merely raising timeouts.

Correlate error logs, DBMS sessions, active SQL, and changeset order before deciding to retry. If the migration is non-idempotent or partially executed, an unverified retry can corrupt data.

## 12. PostgreSQL: Inspecting Waiting Sessions and Blockers

In PostgreSQL, system views (given appropriate privileges) identify waiting sessions and blocking processes. Example **read-only** query:

~~~sql
SELECT
    a.pid,
    a.usename,
    a.state,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocker_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
ORDER BY a.pid;
~~~

If a Liquibase session has a non-empty blocker_pids array, inspect the blocking session, statement, transaction age, and ownership before intervening. An idle in transaction session can hold locks for a long time even while executing no active SQL.

You can view an overview of requested/granted locks:

~~~sql
SELECT
    pid,
    locktype,
    mode,
    granted,
    relation
FROM pg_locks
WHERE pid IS NOT NULL
ORDER BY pid, locktype, mode;
~~~

These queries are diagnostic starting points, not a complete deadlock analysis. Visibility into query text, sessions, or locks may be restricted by monitoring privileges and system configuration. Never log queries containing secrets or personal data into public reports.

**PostgreSQL specifics:** DDL can take strong lock modes such as ACCESS EXCLUSIVE for many ALTER TABLE operations, though exact lock modes depend on the command and version. Do not assume every ALTER TABLE takes the exact same lock mode or duration.

## 13. MySQL/InnoDB: Metadata Locks and Transactions

MySQL uses metadata locking (MDL) to keep object structures stable while other sessions use them. A long-running read/write transaction on the customer table can force ALTER TABLE to wait for a metadata lock, even if the application query looks simple.

On MySQL versions with appropriate Performance Schema instrumentation, reference query:

~~~sql
SELECT
    OBJECT_SCHEMA,
    OBJECT_NAME,
    LOCK_TYPE,
    LOCK_DURATION,
    LOCK_STATUS
FROM performance_schema.metadata_locks
WHERE OBJECT_SCHEMA = DATABASE();
~~~

Monitoring privileges and instrumentation must be enabled/configured. A PENDING status signals something to investigate, though it does not show the entire blocking chain by itself; combine with session, transaction, and DBA tools.

Many MySQL DDL operations have different commit behavior than PostgreSQL; **never assume DDL rolls back safely inside a transaction**. Online/in-place/instant DDL options also depend on engine, ALTER variant, and version. Even an "online" ALTER can still require metadata locks during specific phases and cause waits.

Also do not equate MariaDB with MySQL across all syntax, timeouts, and DDL mechanisms. When both appear in your product matrix, test them separately.

## 14. SQL Server and Oracle: Structural Locks Still Require Monitoring

In SQL Server, beyond data locks there are schema modification / schema stability locks. A DDL statement may require a schema modification lock (Sch-M) and wait on sessions using the object. Lock escalation, isolation levels, and online index operations all influence live behavior.

Reference SQL Server monitoring query:

~~~sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status
FROM sys.dm_tran_locks
WHERE resource_database_id = DB_ID();
~~~

Appropriate monitoring permissions are required, and you should join with session/request DMVs to identify the actual blocker.

In Oracle, DDL locks and dictionary/object locks have their own mechanics; many DDL commands implicitly commit and some alterations require exclusive locks or wait on related locks. DBA-privileged session/locked-object views may be needed. Never apply rules observed on PostgreSQL or MySQL directly to Oracle.

**General rule:** Liquibase describes changes via changelogs; **the DBMS decides lock types, wait queues, timeouts, transaction support, and rollback capability for specific SQL**.

## 15. Stale Liquibase Locks: Why Do They Happen?

A normal job releases DATABASECHANGELOGLOCK upon finishing, even when errors are handled cleanly. However, a process can crash abruptly, get killed, lose connectivity, or be terminated by the platform before lock release completes.

When that happens:

- DATABASECHANGELOGLOCK may still show LOCKED=true.
- No actual Liquibase process remains running the migration.
- Subsequent jobs wait or fail to acquire the coordination lock.
- The database may have executed **part** of the migration before the job died.

Important note: **LOCKED=true alone does not prove the lock is stale**. A valid migration can run for a very long time, especially during index builds, large backfills, or while waiting on application transactions. If LOCKGRANTED looks old, correlate process status, logs, DBMS sessions, and schema state.

The LOCKEDBY value is a clue about where the lock was acquired. Hosts may have been replaced, runners reused, or the string may not carry full job identity. Never decide to release solely based on LOCKEDBY.

## 16. Distinguishing a Stale Liquibase Lock from an Active Database Lock

Two scenarios look deceptively similar on the surface:

### Scenario A — Liquibase Lock Still Held by a Valid Active Job

- The lock table shows LOCKED=true.
- CI/CD shows the migration job is still running.
- The DBMS shows an active migration session.
- The session may be executing or waiting on locks from application transactions.

**Do not release the coordination lock.** Find the blocker, reschedule deployment, or coordinate with the transaction owner. Manually releasing the lock while the job is running can allow a second Liquibase job to start, causing genuine migration contention.

### Scenario B — No Job Holds the Lock, Yet the Table Shows LOCKED=true

- Cross-checked all runners, pods, and Liquibase processes targeting the same database.
- No live migration process remains.
- Checked DBMS sessions/transactions and final execution status.
- Evidence confirms the prior job terminated abnormally.

This is a **suspected stale lock**. After confirming no owner remains, the team can use Liquibase's official command to release the lock, then **inspect schema/data state before updating again**. Releasing the lock does not undo changes that already ran.

A DBMS session can still be running even after a CI UI marks a job "cancelled," because connection teardown or query cancellation happens asynchronously. Therefore, do not rely solely on pipeline UI status.

## 17. list-locks and release-locks: Using Them Properly

Liquibase provides commands/mechanisms to inspect and release the coordination lock, commonly via CLI as:

~~~text
liquibase list-locks
liquibase release-locks
~~~

Syntax and flags for connection, changelog, schema, and lock table names vary by Liquibase version or Maven/Gradle plugin. Use your project's exact wrapper/documentation and confirm the target database before acting.

**list-locks** inspects lock information known to Liquibase. **release-locks** is an administrative action that clears the coordination lock state; it **does not** release DBMS transaction locks to unstick a waiting SQL statement, and **does not** roll back a partially executed migration.

Do not run release-locks simply because:

- A job is taking longer than expected.
- LOCKGRANTED shows an old timestamp.
- Spring Boot is starting up slowly.
- A dashboard reports a pod unhealthy without confirming the DB session ended.

Use it only after confirming no active owner exists and preparing a plan to reconcile schema, data, and DATABASECHANGELOG. Restrict release-locks permissions in production, and log the approver, target database, evidence, and outcome.

## 18. Runbook for Investigating a Suspected Stuck Coordination Lock

A safe runbook should follow this order:

1. **Stop spawning extra runners.** Temporarily pause pipelines or auto-retries from launching more jobs targeting the same database.
2. **Confirm database/schema.** Verify the actual endpoint, DBMS, history schema, and configured lock table name.
3. **Read the Liquibase lock.** Check LOCKED, LOCKGRANTED, LOCKEDBY, or run list-locks.
4. **Trace the originating job.** Locate the pipeline run, pod/container, host, artifact, and commit that could hold the lock.
5. **Observe DBMS sessions.** Look for the migration session, transaction, active query, blockers, and wait events.
6. **If the job is still alive:** do not run release-locks. Investigate blocking, notify the owner, and decide whether to wait or cancel safely.
7. **If the job is dead:** confirm no background SQL migration or transaction is still running on the database.
8. **Reconcile actual state.** Inspect DATABASECHANGELOG, schema, indexes, constraints, and data from recent changesets.
9. **Identify partial migrations.** Check non-transactional DDL, runInTransaction=false, and backfills that may have partially applied.
10. **Only once stale lock is confirmed:** execute the official release-locks mechanism with proper privileges and approval.
11. **Assess before retrying:** if drift exists, use a forward-fix changeset or recovery runbook; never delete history rows arbitrarily.
12. **Re-run under monitoring:** validate, status, SQL preview, controlled update, and verify schema and application health.
13. **Record post-check notes:** document root cause, duration, changesets, DBMS locks, remediation, and preventive actions.

The highest-risk mistake is **releasing the lock while a migration is still running**. That can let two actors modify the schema simultaneously—the exact situation Liquibase's lock exists to prevent.

## 19. Why Should You Not UPDATE DATABASECHANGELOGLOCK Directly?

A common word-of-mouth workaround is editing it directly:

~~~sql
-- Do not run arbitrarily in real environments:
UPDATE DATABASECHANGELOGLOCK
SET LOCKED = FALSE;
~~~

The statement above **is strictly an example of a dangerous action**, not an operational instruction. It bypasses Liquibase's mechanisms and checks, may not match boolean/DBMS conventions, and ignores who holds the lock. If the real job is still alive, it can cause two processes to run migrations concurrently.

Similarly, do not manually delete the ID=1 row, drop DATABASECHANGELOGLOCK, or edit DATABASECHANGELOG just "to let the application boot." Those actions destroy auditability and make migration state even harder to verify.

The preferred path is the official tool matching your version and privileges, **after verifying no owner remains active**. Exceptional cases requiring direct DBA intervention must have a runbook, backup, evidence, and approval—never ad-hoc tricks.

## 20. Multiple Spring Boot Replicas and Lock Contention

In Spring Boot, if Liquibase Core and auto-configuration are present, the application can run migrations on startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

Suppose a deployment scales to 5 replicas and all 5 boot at once:

- All replicas may initialize Liquibase and hit the same DATABASECHANGELOGLOCK table.
- One replica acquires permission to run migrations while the others wait.
- A slow migration can stretch startup time, triggering readiness/liveness failures or configured timeouts.
- If the orchestrator restarts waiting pods, database load and log noise increase.
- The lock prevents concurrent changeset execution, yet does not guarantee **old running application instances** remain compatible with the new schema.

Two operational strategies:

**A. Migration on application startup:** suitable with tight coordination, short migration duration, and pod lifecycles designed to tolerate wait times. Control concurrent booting replicas and readiness probes.

**B. Dedicated migration job before rollout:** a pipeline or standalone job runs Liquibase once to update the database, and the application deploys only after verification. At runtime, configure **spring.liquibase.enabled=false** if the job is the sole migration owner. This separates migration failures from application startup failures.

Do not enable both strategies unintentionally in production. Locking does not replace deciding who owns migrations and when they run.

## 21. CI/CD: One Migration Owner per Deployment Target

A release pipeline can be structured as:

~~~text
Build + test changelog
            |
            v
Pin immutable artifact/revision
            |
            v
Single migration job per target database
            |
            v
validate -> status -> review update SQL
            |
            v
Approve production update
            |
            v
Liquibase update + check locks / schema / history
            |
            v
Deploy compatible application
            |
            v
Post-check and monitor
~~~

Useful guards:

- **Serialize jobs per target database**, not solely by Git branch name.
- Never allow two release pipelines for the same application to run ad-hoc migrations concurrently.
- Pin Liquibase version, JDBC driver, and changelog revision.
- Use a migration account with necessary privileges rather than granting DDL rights to every runtime replica.
- Configure timeouts/alerts based on realistic workload rather than infinite timeouts.
- Log Liquibase lock wait time and DBMS lock wait time where tooling supports it.
- Monitor deadlocks, lock timeouts, and long-running transactions at the database layer.
- Never auto-run release-locks whenever a job fails; that can open the door for a second migration while the first job's SQL is still running.

An intelligent retry needs to know the **final state**: whether the changeset was recorded, remains pending, or partially executed—not just the job's exit code.

## 22. Reducing Object Locks with Expand–Migrate–Contract

In systems with continuous read/write traffic, you cannot always wait for downtime to run a large ALTER TABLE. Plan changes across phases instead.

For example, adding customer.status and migrating the application gradually:

**Expand:**

1. Add the new column in a way compatible with old application code, avoiding immediately breaking constraints.
2. Deploy code capable of reading both old and new states.
3. Where appropriate, set defaults or application logic for newly written data.

**Migrate:**

4. Backfill existing rows in batches with checkpoints and clear conditions.
5. Monitor locks, logs, replication, and progress.
6. Verify data no longer contains violating states.

**Contract:**

7. Switch the application completely to the new schema.
8. Only when no old writers remain, add NOT NULL or constraints and remove unused structures.
9. Evaluate DDL changes requiring heavy locks on large tables and choose an appropriate window/method.

This strategy avoids a single huge change blocking all application versions at once. However, not every ALTER has an online option; SQL and locking behavior must be verified for your exact DBMS, table size, and version.

## 23. Large Data Migrations: Limiting Impact on Transactions and Locks

Suppose you need to update status on millions of rows:

~~~sql
UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

A single monolithic UPDATE can hold many locks, generate massive logs, and block application transactions. Before putting it into a changeset:

1. Measure target row counts and expected throughput on representative data.
2. Check whether an index supports the WHERE condition.
3. Estimate log/undo volume, replication lag, and rollback cost.
4. Batch by a stable key whenever possible.
5. Maintain checkpoints or a way to know which batches succeeded.
6. Ensure operations can resume safely if the job is canceled.
7. Monitor application latency and lock waits during testing.
8. Define thresholds for pausing, rolling back, or forward fixing.

Liquibase excels at managing **milestones and history**, but an enormous backfill may make more sense as a dedicated coordinated batch/ETL job while the changelog manages schema and related invariants.

**Do not treat runInTransaction=false and splitStatements=false as universal lock-reduction techniques.** Those parameters change execution/transaction wrapping; they do not automatically turn a huge UPDATE into small safe batches.

## 24. How Preconditions, Checksums, and Rollbacks Relate to Locks

Locks alone do not confirm data or schema correctness. Combine them with other mechanisms:

- **Preconditions:** verify conditions prior to execution, such as table/column existence or data invariants. If a check runs heavy SQL, it can itself create load or wait on locks; do not write arbitrary full-table-scan preconditions.
- **Checksums:** detect edits to already-recorded changesets. Liquibase locks do not make editing old changesets safe; keep history immutable.
- **DATABASECHANGELOG:** identifies recorded changesets; reconcile before retrying after a crash.
- **Rollback:** may need to acquire the coordination lock and DBMS locks just like update; rollback is not necessarily faster or less risky than forward migration.
- **runInTransaction:** affects recoverability within a single changeset, not concurrency protection across parallel jobs.
- **Contexts, labels, and dbms:** determine which changesets are selected; they do not replace coordination locks or DBMS concurrency control.

For example, a changeset marked **MARK_RAN** by a precondition can appear in history even though its DDL/DML never ran. If missing objects are discovered later, releasing locks or retrying update usually **will not** re-execute that changeset. Diagnose using EXECTYPE and actual state, then design a verified corrective changeset.

## 25. Common Errors and How to Distinguish Them

| Symptom | Possible Cause | Appropriate Investigation Step |
|---|---|---|
| Liquibase reports waiting for lock | Another Liquibase job holds DATABASECHANGELOGLOCK | Run list-locks, query lock table, check active runners |
| LOCKED=true longer than expected | Long migration or stale lock after dead job | Inspect jobs, DB sessions, current SQL, and logs before acting |
| Update acquired lock but is very slow | DBMS blocking, index build, or large backfill | Check wait events, blockers, metadata/row/table locks |
| ALTER TABLE waits even though app only runs SELECT | DDL needs schema/metadata lock incompatible with active sessions | Find long transactions, read queries, and DBMS lock modes |
| Deadlock during data update | Transactions acquire locks in conflicting order | Inspect deadlock graph/logs, access order, transaction scope |
| SQL Server reports lock timeout | Statement could not acquire lock within limit | Find blocker, inspect isolation/indexes and runtime |
| MySQL ALTER waits for metadata lock | Session holds metadata lock on the table | Use Performance Schema and transaction info |
| PostgreSQL lock wait drags on | A session holds a required lock | Query pg_stat_activity, pg_blocking_pids, pg_locks |
| Two jobs still modify the same table concurrently | They use different Liquibase lock tables/schemas or one bypasses Liquibase | Compare configs and DBMS sessions |
| Spring Boot pod starts then restarts repeatedly | Migration or lock wait exceeds health-check grace period | Check logs, probes, migration job architecture |
| release-locks succeeded but update fails again | Schema partially executed or active transaction effects remain | Reconcile DATABASECHANGELOG against schema/data and prior logs |
| Changelog shows EXECUTED yet object is missing | Drift outside Liquibase, another operation altered it, or inconsistent history | Inspect live schema, executed SQL, changesets/rollbacks |
| Rollback does not fully restore data | Auto-committing DDL or backfill lacked snapshot | Use forward fix/backup plan; test rollback before production |

Reading the error message accurately is the first step, not the whole answer. Some timeouts originate from connections, transactions, or statements rather than the Liquibase lock. Classify the incident by **lock layer** before choosing a fix.

## 26. Hands-On Practice: Three Lock-Wait Scenarios

Practice on a disposable database using authorized accounts, never touching production sessions.

### Scenario A — Two Liquibase Processes on One Database

Prepare a master changelog with a simple changeset and a fresh database.

1. Set up two processes/test runners using **the same URL, schema, and DATABASECHANGELOGLOCK table**.
2. Arrange for runner A to run a migration long enough for runner B to start concurrently.
3. Observe runner B waiting or logging lock-related messages depending on version/configuration.
4. After A finishes, verify runner B checks DATABASECHANGELOG before deciding which changesets remain pending.
5. Verify the lock table returns to unlocked once both finish normally.

Do not assume runners always print identical messages or wait intervals. The goal is observing that **no two valid Liquibase actors apply the same changeset concurrently** under a unified lock setup.

### Scenario B — Liquibase Holds Lock While Waiting on a Database Transaction

On a test database, application session A starts a transaction and holds a lock on the customer table. Session B runs Liquibase with a changeset attempting to ALTER or UPDATE that table.

1. Observe that DATABASECHANGELOGLOCK can be held by Liquibase.
2. Observe DBMS session B waiting on an object or metadata lock.
3. Conclude session A's transaction intentionally on the test database.
4. Watch session B resume and finish the migration.
5. Reconcile DATABASECHANGELOG, schema, and data after both complete.

Lesson: **Liquibase locks and database locks can coexist**, and the actual bottleneck sits in the DBMS rather than the coordination layer.

### Scenario C — Simulating a Stale Lock Without Breaking the Database

Never intentionally edit DATABASECHANGELOGLOCK manually in a shared environment. In a fully resettable test environment, study a scenario where a Liquibase job terminates abnormally.

1. Save preflight outputs and changeset details.
2. Start a migration job under controlled conditions.
3. Observe state when the job is abnormally terminated via test tooling.
4. Determine whether the lock actually remains held; do not assume every dead job leaves a stale lock.
5. Confirm no migration process/session remains and inspect which changes took effect.
6. If a stale lock is confirmed, follow the approved release-locks procedure on the disposable database.
7. Retry only after reconciling history, schema, and data.

Results vary by DBMS, interruption timing, and error handling. The goal is building **the habit of verifying before releasing**, not practicing destructive lock overrides.

## 27. Deployment and Lock-Handling Checklist

- [ ] Distinguished Liquibase coordination locks from DBMS row/table/metadata locks.
- [ ] Identified the exact configured database, schema, and DATABASECHANGELOGLOCK table.
- [ ] Enforced a single primary migration owner/job per target database per release.
- [ ] Pinned changelog revision, Liquibase version, and JDBC driver.
- [ ] Tested migrations on the real DBMS with representative data and scale.
- [ ] Analyzed locks/DDL and transactions for ALTER TABLE, CREATE INDEX, and backfills.
- [ ] Considered online/concurrent DDL per DBMS capabilities without extrapolating from other engines.
- [ ] Set appropriate timeouts, expected durations, and monitoring metrics.
- [ ] Established a way to detect blockers and long-running transactions in the DBMS.
- [ ] Verified status, anticipated SQL, and pending changeset scope.
- [ ] Planned expand–migrate–contract stages for large schema changes when needed.
- [ ] Designed batching, checkpoints, and recovery for large backfills.
- [ ] Ensured pipelines never auto-run release-locks on timeouts or errors.
- [ ] Proved no active owner remains before clearing a suspected stale lock.
- [ ] Reconciled DATABASECHANGELOG with actual schema/data before retrying.
- [ ] Avoided direct edits to DATABASECHANGELOGLOCK or DATABASECHANGELOG to hide incidents.
- [ ] Verified rollback/forward-fix plans and secured backups for critical data.
- [ ] Clearly separated Spring Boot runtime and migration job responsibilities to avoid uncoordinated startup races.
- [ ] Captured CI/CD logs, audit trails, production approvals, and post-deployment checks.

**Remember:** **DATABASECHANGELOGLOCK** lets Liquibase coordinate migration processes sharing the same history; it **does not replace** row, table, or metadata locks created by the DBMS during SQL execution. A migration can hold a valid Liquibase lock while still waiting on an application transaction. When a lock appears stuck, verify the owner, DBMS sessions, history, and live schema before releasing it. Maintaining a single clear migration owner, minimizing DBMS lock hold time, choosing verified rollback strategies, and monitoring both lock layers form the foundation for safe schema migrations via Spring Boot or CI/CD.
