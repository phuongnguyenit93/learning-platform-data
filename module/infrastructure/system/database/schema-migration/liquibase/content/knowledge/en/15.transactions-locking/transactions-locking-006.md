# Multiple Processes Starting Migrations Concurrently

In development environments, we typically run Liquibase once and then start the application. Yet when deploying real systems, **multiple processes can attempt to run migrations against the same database simultaneously**: three Spring Boot replicas booting at once, a CI/CD job running while an application initializes Liquibase on startup, or two releases deploying close together. If two processes add the same column, create the same index, or update the same data without coordination, one process can hit object-already-exists errors, deadlocks, duplicate data, or partial states.

Liquibase uses the **DATABASECHANGELOGLOCK table** to coordinate changelog execution across processes sharing the same lock scope. This mechanism serializes migration runs participating in the same lock system, yet **does not replace application deployment strategy, transactions, version management, or schema compatibility**.

This lesson belongs to the **Transactions and Locking** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. Across the module, learners manage schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Specifically here, the goal is to understand what happens when multiple processes initiate migrations concurrently, how to distinguish valid locks from stale locks, and how to design observable, recoverable pipelines.

## 1. Why Is Multi-Process Concurrency a Normal Scenario?

A deployment can produce multiple independent processes pointing to the same database:

- **Multi-replica applications:** A Kubernetes Deployment scales from 1 to 4 pods; each Spring Boot instance has Liquibase enabled at startup.
- **Pipeline and application overlap:** A CI/CD job invokes Liquibase update while a new application instance boots concurrently and also invokes update.
- **Rolling deployments:** Old versions continue serving traffic while new versions boot against the same database.
- **Automatic retries:** A migration job times out and the orchestrator starts a new run while the old process may not have fully terminated yet.
- **Multiple services sharing a schema:** Two services carry changelogs or overlapping changesets without clearly defined ownership boundaries.

In every case, distinguish:

1. **Liquibase execution contention:** which process gets to apply migrations first and which must wait.
2. **Database usage contention:** applications continue reading/writing data while migration DDL or DML executes.

DATABASECHANGELOGLOCK primarily addresses the first kind. It does not block ongoing business transactions or guarantee that all application versions are compatible with the new schema.

## 2. Two Internal Tables: DATABASECHANGELOG and DATABASECHANGELOGLOCK

The two tables have separate responsibilities.

| Table | Primary Role | Notable Columns |
|---|---|---|
| DATABASECHANGELOG | History of applied changesets | ID, AUTHOR, FILENAME, MD5SUM, DATEEXECUTED, ORDEREXECUTED, EXECTYPE... |
| DATABASECHANGELOGLOCK | Lock state preventing conflicting Liquibase runs within the same lock scope | ID, LOCKED, LOCKGRANTED, LOCKEDBY |

In common default configurations, DATABASECHANGELOGLOCK holds one lock-management row with ID equal to 1. When a process is granted the lock, the LOCKED column reflects the held state; LOCKGRANTED and LOCKEDBY help diagnose when and where the lock was acquired. Table names or the schema containing these internal tables can be customized; check actual configuration rather than assuming they always sit in public.

You can inspect state in PostgreSQL with a **read-only** query:

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock
ORDER BY id;
~~~

Inspect changeset history:

~~~sql
SELECT id, author, filename, exectype,
       dateexecuted, orderexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

**DATABASECHANGELOGLOCK is not equivalent to row locks/table locks enforced by the DBMS on business tables.** A process can hold the Liquibase lock yet still wait for a business transaction to release locks on the orders table before executing ALTER TABLE. Conversely, Liquibase's lock table does not stop another application from running SQL DDL directly outside Liquibase.

## 3. Flow of Two Processes Running the Same Changelog

Suppose an application version has changelogs 001-create-customer, 002-add-email, and 003-create-index. Two processes A and B both run update using the same database and same Liquibase lock table.

~~~mermaid
sequenceDiagram
    participant A as Process A
    participant L as DATABASECHANGELOGLOCK
    participant B as Process B
    participant D as Database
    A->>L: Request lock acquisition
    L-->>A: Grant lock
    B->>L: Request lock acquisition
    L-->>B: Lock unavailable, wait
    A->>D: Read history, execute pending changesets
    A->>D: Update DATABASECHANGELOG
    A->>L: Release lock
    B->>L: Retry and acquire lock
    B->>D: Read updated changeset state
    Note over B,D: Already-applied changesets are normally skipped
    B->>L: Release lock
~~~

Logical progression:

1. A and B request migration permission around the same time.
2. Only one process is permitted to hold the Liquibase lock within the shared lock scope; suppose A wins.
3. B waits or eventually errors out if the wait policy threshold is exceeded.
4. A checks changeset history, applies unexecuted changes, and writes results to DATABASECHANGELOG.
5. A releases the lock upon completing normally.
6. B is allowed to proceed, checks the updated history, and normally skips changesets A already completed.

This assumes **the same changelog list, same context/label filters, same schema configuration, and same lock table**. If A and B carry different artifacts, after A finishes B may still apply other changesets or hit checksum mismatches. The lock guarantees coordinated execution; it does not prove two releases are compatible.

## 4. Lock Scope: When Does the Lock Actually Protect?

Understand the protection boundary to avoid a false sense of security.

**The lock is effective when** Liquibase processes point to **the same DATABASECHANGELOGLOCK system**, using Liquibase-managed locking. For example, three pods using the same datasource and same lock-table schema contend over one shared lock.

**The lock does not automatically protect when**:

- Two processes write to two different databases that operators mistakenly think are one.
- Two configurations point to the same application database but use **two different schemas or lock table names**.
- An external tool executes SQL DDL directly without acquiring Liquibase's lock.
- One Liquibase process holds the lock while applications actively write business data.
- Two service teams maintain separate changelogs with separate lock tables yet modify overlapping application tables.

Therefore, in multi-service systems, establish clear **schema and migration ownership**. Never resolve contention by creating extra lock tables so pipelines "stop waiting on each other" while still altering interdependent objects.

## 5. Spring Boot Scenario: Multiple Replicas Auto-Running Liquibase

Suppose a Spring Boot application has:

~~~properties
spring.liquibase.enabled=true
spring.liquibase.change-log=classpath:/db/changelog/db.changelog-master.yaml
~~~

Scaling from 1 to 4 replicas can cause all four Spring context initializations to attempt running Liquibase. Thanks to the shared lock table, they normally do not execute the same changeset simultaneously. Operational consequences still arise:

- The lock-holding pod may run long DDL on large tables.
- Remaining pods must wait for the lock and cannot finish startup.
- Misconfigured startup probes or liveness probes can cause pods to restart repeatedly even while the migration progresses legitimately.
- A forced restart can occur right while a changeset is executing.
- Rollout time can grow substantially even though only one process actually needs to apply changes.

**Do not interpret "Liquibase has a lock" as "every replica can self-migrate without architecture design."** Locking reduces duplicate execution risk, but does not eliminate wait times, startup failure risk, or incompatibility across application versions.

### 5.1. Readiness and Liveness Do Not Mean the Same Thing

- **Readiness:** whether the application is ready to receive traffic; normally it should not receive traffic until required schema changes are ready.
- **Liveness:** whether the process is alive or needs restarting; a legitimate migration wait should not be mistaken for a dead application.
- **Startup probe:** on platforms supporting it, gives the application initialization time before liveness checks become strict.

Size timeouts around realistic migration durations and rollout budgets rather than assuming every migration finishes in seconds.

## 6. Two Common Deployment Coordination Models

### Model A — Application Self-Runs Migrations

Each instance embeds Liquibase and shares the same changelog/database/lock configuration.

~~~text
Replica A ─┐
Replica B ─┼──> DATABASECHANGELOGLOCK ──> migrations are serialized
Replica C ─┘
~~~

**Pros:** simple for small projects; the application carries its exact changelog and self-verifies migrations on startup.

**Cons:** multiple processes contend for locks; startup time depends on DDL; harder to actively monitor long migrations; staggered application versions may carry different changelogs.

This model fits better when migrations are lightweight, replica counts are low, schemas are backward compatible, and the team has tested lock waits, restarts, and failed migrations.

### Model B — A Coordinated Migration Job Before the Application

The pipeline runs **a dedicated migration stage**, completes with verification, and only then rolls out application replicas. Runtime application config can set:

~~~properties
spring.liquibase.enabled=false
~~~

In the dedicated job, run Liquibase CLI or a specialized process with the same changelog and appropriately privileged credentials:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
~~~

These are illustrative commands; configure exact changelog, JDBC driver, database URL, account, context/labels, and Liquibase version. The update command executes live changes.

**Pros:** centralized DDL privileges; single place to inspect logs, wait times, and results; applications do not fight for locks on startup; easy to insert approval gates or rollback/forward-fix steps.

**Cons:** pipeline must enforce the dependency "roll out only after job succeeds"; requires backward-compatible migrations for old instances still serving traffic; retried jobs still rely on Liquibase locking and history.

"One Job" does not automatically mean "guaranteed single concurrent execution system-wide." Two separate pipelines, retries, or a lingering old job can still overlap. Liquibase's locking mechanism remains necessary even with an orchestrator.

## 7. How to Choose a Model for Each Scenario

| System | Typically Suitable Approach | Mandatory Verification Points |
|---|---|---|
| Small app, single instance | Running Liquibase at startup can be acceptable | Rollback, timeouts, startup failures |
| Multiple replicas with small migrations | Can run at startup if lock contention is tested | Probes, wait times, artifact consistency |
| Multiple replicas, heavy indexes/backfills | Prefer a coordinated migration job | DDL privileges, I/O, DBMS locks, job status |
| Multiple microservices sharing a schema | Single migration owner or strict coordination rules | Never run two conflicting changelogs |
| Rolling / zero-downtime deployments | Phased, backward-compatible migrations | Old and new app versions coexisting |
| Multiple environments | Dedicated history/lock per database; pipeline controls target | Never point accidentally at production or wrong schema |

Regardless of the model, a release must use a version-controlled changelog with stable IDs/authors/paths tested on both fresh databases and databases with history.

## 8. When a Process Waits Too Long for a Lock

Not every "waiting for DATABASECHANGELOGLOCK" message is an error. There are three distinct scenarios:

1. **Valid lock, migration progressing:** another process is actively building an index or backfilling data.
2. **Valid lock, migration stalled/waiting on DBMS locks:** the lock-holding process is alive, yet its statement is waiting on another transaction or resource bottleneck.
3. **Stale lock:** the lock-holding process died abnormally before normal lock cleanup ran.

Identify the scenario before acting. **LOCKED=true alone does not prove the lock is stale.** A valid large migration can hold the lock longer than expected.

Wait duration, polling intervals, and timeout mechanics depend on Liquibase version/configuration and integration method. When tuning those parameters, check documentation for your exact running version and test live behavior; never copy unverified property names or defaults from another project.

### 8.1. Handling Decision Framework

~~~mermaid
flowchart TD
  A["App/job reports waiting for Liquibase lock"] --> B["Check lock holder and grant timestamp"]
  B --> C{"Is the lock-holding process still active?"}
  C -->|Yes| D["Inspect logs, progress, DBMS locks, and load"]
  D --> E{"Is the migration progressing?"}
  E -->|Yes| F["Wait per policy; avoid pointless restarts"]
  E -->|No| G["Investigate stuck query/transaction; intervene per procedure"]
  C -->|Uncertain or no| H["Verify pod/job/session truly terminated"]
  H --> I["Assess DDL/DML state and history"]
  I --> J["Consider release-locks only after verification"]
~~~

The crux is **evaluating the holder and database state before releasing**. Clearing the lock while another process still executes DDL can let a second migration run in parallel and break coordination.

## 9. Diagnosing Locks with CLI and Read-Only SQL

Liquibase CLI provides commands to observe and manage locks, commonly including:

~~~bash
liquibase list-locks
~~~

This displays lock state via the active connection configuration. Ensure the CLI targets the exact database and schema holding the lock table used by the application.

On PostgreSQL, query:

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
~~~

If using a custom schema/table name, substitute accordingly. From this output, inspect:

- **LOCKED:** is the lock currently marked held?
- **LOCKGRANTED:** when the lock was granted; an old timestamp is a clue to investigate, not proof by itself.
- **LOCKEDBY:** holder origin recorded by Liquibase; may not suffice to prove the process is still running.

Next check the holder pod/job logs, pipeline timeline, active database sessions, query activity, and DBMS locks.

### 9.1. Checking Waiting Sessions and Statements on PostgreSQL

With an account holding appropriate monitoring privileges:

~~~sql
SELECT pid, usename, application_name, state,
       wait_event_type, wait_event,
       query_start, LEFT(query, 200) AS query_preview
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
~~~

This query aids diagnosis. Not every user can see full queries of other sessions; `query_preview` may contain sensitive literals, so control how results are shared.

If you see a process running ALTER TABLE and waiting on DBMS locks, locate the blocking transaction and assess impact—do not automatically kill the blocking session. Terminating transactions or migrations requires operational authority and a clear recovery plan.

### 9.2. Reconciling History After an Abnormal Run

~~~sql
SELECT id, author, filename, exectype, dateexecuted,
       orderexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

A changeset missing from DATABASECHANGELOG does not guarantee it had zero effect on the database. In DBMSs with auto-committing DDL or when using runInTransaction=false, changes may have partially executed before the process failed prior to recording history. You must therefore reconcile **history against actual schema/data state**.

## 10. release-locks: A Conditional Emergency Action

In supported Liquibase versions, the command:

~~~bash
liquibase release-locks
~~~

clears Liquibase's lock state. **Never run this command merely because a pipeline is waiting long or someone wants a faster deploy.**

Consider it only after verifying:

1. The exact target database/schema/lock table involved.
2. The holder process is no longer executing the migration; no other job/pod/session legitimately holds that lock.
3. Post-stop schema and data state have been inspected, especially for non-transactional changesets.
4. Which changesets are recorded in history and which remain incomplete.
5. A plan is ready for safe retry, backup, or forward-fix if needed.
6. The action is logged/documented in a runbook with clear ownership.

After release-locks, **do not blindly re-run update on production**. Check whether a step already created tables, indexes, or data without writing to DATABASECHANGELOG, since re-running could hit "object already exists" or duplicate data.

Avoid directly editing the LOCKED column via SQL, deleting rows in DATABASECHANGELOGLOCK, or deleting DATABASECHANGELOG as routine troubleshooting. Manual tampering with internal tables corrupts auditability and increases concurrent execution risk.

## 11. Process Dies Mid-Changeset: Transactions Determine the Aftermath

Suppose A holds the Liquibase lock and runs a two-step changeset:

~~~text
1. Add column orders.new_status
2. Backfill new_status data
~~~

If the process terminates after step 1, consequences depend on the DBMS and transaction:

| Condition | Likely Outcome |
|---|---|
| DBMS supports transactional DDL and changeset runs in a proper transaction | Uncommitted changes can usually roll back via transaction |
| DBMS auto-commits certain DDL | Column was added, yet changeset may not be recorded as completed |
| Changeset uses runInTransaction=false | No guarantee all steps commit/roll back as one unit |
| Job killed, yet DB session continues running | Queries/transactions may still be active; must verify live state |

For example, PostgreSQL supports transactional DDL for many operations, yet commands like CREATE INDEX CONCURRENTLY cannot run inside a transaction block and follow separate rules. If a concurrent index fails, it can leave an INVALID index behind. A partially applied SQL command is a **database state** issue—it cannot be fixed simply by unlocking Liquibase.

### 11.1. Handling Half-Completed Changes

1. Stop launching additional colliding pipeline/replica migrations.
2. Determine which change statements executed, which did not, and whether the transaction committed or rolled back.
3. Inspect tables/columns/constraints/indexes, affected data, and DATABASECHANGELOG history.
4. Choose rollback, restore, or **forward-fix** based on actual recoverability.
5. Test the remediation on a replica with matching state.
6. Resume the normal migration workflow only after the database reaches a consistent state.

Never assume "once the lock is cleared, re-running is definitely safe."

## 12. Locks Do Not Prevent Incompatibility Between Two Application Versions

This is the easiest mistake during rolling deployments.

Suppose application version A still reads orders.old_status, while version B wants to use orders.status. If B's migration drops old_status immediately, remaining unreplaced A replicas can fail even though Liquibase locked the migration perfectly.

The standard pattern is **expand–migrate–contract**:

~~~text
Phase 1 — Expand
  Add new column, keep old column; backward-compatible change

Phase 2 — Migrate
  Application transitions reads/writes appropriately; backfill and verify data

Phase 3 — Contract
  Drop old column only after no dependent application version remains
~~~

The lock only stops Liquibase processes sharing the lock scope from applying changesets simultaneously. It **does not guarantee the new schema is compatible** with running applications. For migrations adding constraints, changing column types, or dropping columns, account for un-upgraded app versions and batch jobs.

## 13. Two Different Artifacts Competing for the Lock: History Drift Risk

Suppose pipeline A carries changelog v10 with changesets 001–010; pipeline B carries changelog v11 with 001–011. Both target production.

The lock forces them to run sequentially. Yet if B runs first:

- B may apply changeset 011.
- A then reads history and sees newer changesets ran, while v10 application code may be incompatible with the schema created by 011.
- If two branches edited the same changeset ID/author/path with different contents, checksum mismatches can occur.
- If contexts/labels differ, the set of applied changesets can diverge even while sharing the same lock table.

Therefore, enforce **release-level serialization**, not just Liquibase-level serialization. Solutions include single-run-per-environment deployment pipelines, orchestrator locks, immutable artifact promotion, changelog merge rules, and release order approvals.

Never rewrite already-executed changesets to "resolve" conflicts. Add new changesets or reconcile through a verified workflow.

## 14. Lock Wait, Timeout, and Retry Policies

When multiple processes invoke update concurrently, define operational behaviors before incidents occur:

- How long is a process allowed to wait for the Liquibase lock?
- After what duration does the job fail and become eligible for retry?
- If a heavy migration runs long, do liveness/startup probes tolerate it?
- Could retries spawn a new process while the previous process has not completely stopped?
- Who is authorized to verify a stale lock and decide on release-locks?
- Are alerts triggered when lock hold duration exceeds operational thresholds?

Wait/poll configuration options exist across Liquibase versions, yet property names and defaults vary by version and integration method. Check documentation for your actual runtime rather than copying unverified values from examples.

### 14.1. Retries Are Not Always Idempotent at the Data-Change Level

Liquibase relies on history to avoid re-running completed changesets under normal conditions. However, if a process dies after committing effects but before recording history, a retry may:

- Hit a "table already exists" error.
- Insert CSV data a second time and violate unique keys.
- Create duplicate indexes or collide with an INVALID index.
- Re-update already partially modified data.

Therefore, enable retries only after understanding changeset transactionality and recoverability; never use infinite retry policies to mask a database stuck in an invalid state.

## 15. Multi-Environment Configuration and Migration Privileges

A secure architecture separates privileges clearly:

**Application account:** privileges needed to read/write business data, restricting DDL wherever possible.

**Migration account:** privileges required to apply schema/data changes and manage Liquibase history/lock tables, granted solely to approved jobs or runtimes.

**Exact connections:** confirm database URL, default schema, DATABASECHANGELOG and DATABASECHANGELOGLOCK locations, contexts/labels, changelog paths, and runtime versions.

In staging, pipelines must target the staging DB explicitly rather than relying on ambiguous environment variables. In production, manage secrets through proper vaults; never embed passwords in changelogs or error logs.

If renaming or relocating the DATABASECHANGELOGLOCK table/schema, evaluate the impact on every process that might run migrations. Changing the lock table location on one replica and not another can silently defeat the serialization the team relies on.

## 16. Observing Locks and Establishing a Runbook

An operator needs to know not just "deployment failed" but why.

Useful observability signals:

- Which job/pod/instance started Liquibase, with start/end timestamps.
- Changelog artifact/version and active context/label configuration.
- Time waiting for lock, lock hold duration, and currently executing changeset.
- Holder details from list-locks or DATABASECHANGELOGLOCK.
- Counts of executed, failed, or skipped changesets cross-checked with DATABASECHANGELOG.
- DBMS wait events, waiting queries/transactions, and resource health.
- Any release-locks or retry decisions logged with the operator's identity.

A concise runbook should cover:

~~~text
Symptom: Liquibase cannot acquire change log lock or times out.
1. Confirm target database/schema and read lock state.
2. Correlate holder with pod/job and deployment logs.
3. Verify whether holder is alive, executing SQL, or waiting on DBMS locks.
4. If alive: monitor/investigate; DO NOT run release-locks arbitrarily.
5. If dead: inspect schema, data, and DATABASECHANGELOG.
6. Only after confirming safety, run release-locks with proper authority.
7. Test recovery migration on a replica if partial state exists.
8. Perform controlled rerun, verify results, and document the incident.
~~~

A dashboard showing lock hold duration is helpful, yet never treat an old LOCKGRANTED timestamp alone as proof to auto-release locks. Correlate actual process and transaction signals.

## 17. Testing Concurrent Processes on a Lab Database

Practice using a dedicated PostgreSQL lab database, never production.

### 17.1. Setup

Create a simple changelog containing:

- A changeset creating the lock_demo table.
- A changeset adding a note column.
- A changeset creating an index on note or an operation taking enough time for two processes to overlap in the lab.

You can write an illustrative YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-lock-demo
      author: lab
      changes:
        - createTable:
            tableName: lock_demo
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false

  - changeSet:
      id: 002-add-note
      author: lab
      changes:
        - addColumn:
            tableName: lock_demo
            columns:
              - column:
                  name: note
                  type: VARCHAR(100)
~~~

Both CLIs or test processes must use **the same JDBC URL, changelog, schema, context/label, and lock table configuration**.

### 17.2. Running Concurrently from Two Terminals

After validating the changelog, start two update commands closely together against the lab database:

~~~bash
liquibase update
~~~

In the second terminal, using the exact same configuration:

~~~bash
liquibase update
~~~

Observe the logs: which process acquires the lock, which waits, the order changesets record in DATABASECHANGELOG, and lock state once both finish. With very fast changesets, you might not observe a wait; that is not an error. To observe waiting more clearly, add a controlled delay step only in the lab and ensure it never affects production.

In a separate observer terminal:

~~~bash
liquibase list-locks
~~~

Or run the read-only SELECT on DATABASECHANGELOGLOCK from section 9.

### 17.3. Failure Scenarios to Observe

1. **Normal concurrency:** expect each changeset to apply once and both processes not to execute DDL simultaneously.
2. **One process waiting long:** track elapsed time and confirm the holder is progressing.
3. **Same database with different changelog versions:** on a lab copy, test an extra changeset in the second process and explain why locks do not guarantee application compatibility.
4. **Different lock schemas/tables:** simulate only on a disposable database to observe the hazard of two processes losing coordination; never try this on production.
5. **Abnormal termination:** if simulating a forced kill in the lab, reconcile lock state, schema, and history before choosing recovery. Never auto-release locks.

Completion criteria: learners can explain lock acquisition/release ordering, distinguish live locks from stale locks, articulate limits of Liquibase locks, and propose a safe pipeline for multiple replicas.

## 18. Common Errors and Remediation

| Symptom | Likely Cause | Handling Approach |
|---|---|---|
| Liquibase cannot acquire change log lock | Another process holds the lock or lock was not released | Check list-locks, correlate holder and logs |
| Multiple pods stuck waiting on startup | All have Liquibase enabled during a heavy migration | Optimize coordination model; consider dedicated migration job |
| Pod restarts repeatedly | Probes/timeouts too short for wait time or real runtime error | Tune based on measurements; verify startup/liveness |
| Lock held long even though job reported failure | Holder still running, DB session still active, or stale lock | Check processes, transactions, schema, and history before release |
| Two pipelines run DDL nearly simultaneously | Not sharing the same DB lock table or non-Liquibase tool ran | Check schema/table configuration and ownership |
| DDL fails after acquiring lock | DBMS locks, violating data, missing privileges, incompatible SQL | Investigate SQL and DB state; do not treat as Liquibase lock error |
| Table already exists on retry | Partial changes committed without history record | Inspect actual schema and DATABASECHANGELOG |
| Checksum mismatch after multi-version deploy | Two artifacts have conflicting changeset content | Keep changelogs immutable; reconcile via new changeset |
| Old application fails after new migration | Breaking schema change during rolling rollout | Apply expand–migrate–contract |
| Still fails after release-locks | Root cause is half-done migration or blocked DDL | Fix database state per plan, not just clearing the lock |

## 19. Pre-Deployment Checklist for Multi-Process Environments

| Check Question | Required Evidence |
|---|---|
| Who owns running migrations? | One clear model: startup or dedicated job |
| Do all processes targeting the same DB use the same lock table? | Verified JDBC URL, schema, and lock table name |
| Are changelog artifacts/versions unified? | Version-controlled changelog and context/label configs |
| Can any other pipeline deploy to this environment concurrently? | Release orchestration and retry serialization |
| Are lock wait durations appropriate? | Measured migration benchmarks and timeout policies |
| Do startup/liveness/readiness probes tolerate long migrations? | Probes and rollout tested with realistic delays |
| Have DBMS DDL locks and transactions been evaluated? | Workload tested; non-transactional operations reviewed |
| Do both fresh install and upgrade succeed? | Tested on clean DB and prior-version DB |
| Can changesets recover if killed mid-way? | Clear rollback/restore/forward-fix plan |
| Can you identify who holds the lock? | list-locks, pod/job logs, DB activity access |
| Is there a safe release-locks procedure? | Runbook verifying holder is dead and DB is consistent |
| Is the new schema compatible with running old apps? | Expand–migrate–contract plan |
| Is the final outcome verified? | DATABASECHANGELOG, live schema, and data verified |

**Core principle:** DATABASECHANGELOGLOCK lets Liquibase coordinate migration processes sharing a lock scope; DATABASECHANGELOG lets each process recognize already-applied changesets. Those two mechanisms are necessary but insufficient: multi-replica systems also require changelog version governance, transaction/DDL planning, deployment scheduling, readiness design, and mid-run recovery plans. In production, prefer a migration model with clear ownership, observable lock state, zero premature lock releases without holder verification, and testing on both fresh databases and databases with realistic history.
