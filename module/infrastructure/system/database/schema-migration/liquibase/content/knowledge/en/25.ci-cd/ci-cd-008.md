# Handling Canceled, Retried, or Partially Failed Pipelines

## 1. Context and Objectives

A CI/CD pipeline can be interrupted when a user clicks Cancel, a runner times out, a pod is evicted, network connectivity drops, or a downstream check fails. When the pipeline was running Liquibase, those events raise a critical question: **how far did the database actually change?**

Job status is not sufficient evidence of database state. A runner can report a timeout while an SQL statement is still executing on the DBMS; a DDL statement may have committed before Liquibase wrote its history row; or the changesets finished and recorded history while the pipeline failed later in post-deployment verification. Each scenario requires a distinct response.

This lesson belongs to the **CI/CD** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module teaches managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **handling canceled, retried, or partially failed pipelines**, helping teams recover under control and preserve accurate migration history.

After completing this lesson, you should be able to:

1. Distinguish pipelines canceled before migration, mid-SQL execution, and after migration completion.
2. Understand the roles of DATABASECHANGELOG and DATABASECHANGELOGLOCK when a job terminates abnormally.
3. Reconcile logs, DBMS session state, changeset history, schema, and data before retrying.
4. Identify risks around transactions, implicit-commit DDL, and non-transactional changesets.
5. Choose between retry, rollback, cleanup, or forward fix based on actual live state.
6. Design pipelines enforcing a single migration owner per database.
7. Use preconditions, post-checks, immutable artifacts, and runbooks to lower retry risks.
8. Test cancel/timeout/failure scenarios on disposable databases before applying procedures to production.

## 2. Why Job Failure Does Not Imply Database Failure

A deployment run spans multiple stages: fetching artifacts, connecting to the database, validating the changelog, acquiring locks, executing SQL, recording history, running post-checks, and reporting status. The pipeline can halt at any stage.

Example:

~~~text
CI/CD job
   |
   v
Fetch artifact and configuration
   |
   v
Connect to database
   |
   v
Liquibase acquires DATABASECHANGELOGLOCK
   |
   v
Run changesets / SQL
   |
   v
Write DATABASECHANGELOG
   |
   v
Verify schema and application
   |
   v
Pipeline reports success
~~~

If the pipeline is canceled during post-checks, the migration may already be complete. If the runner drops connectivity while the DBMS executes DDL, the outcome may be indeterminate. If the job is canceled before Liquibase starts, the database may be untouched.

Therefore, separate two distinct states:

- **Orchestration state:** jobs, runners, pods, processes, and CI/CD steps.
- **Database state:** DBMS sessions, transactions, locks, schema, data, and Liquibase history.

Only after reconciling both sources can operators decide whether to retry or execute recovery.

## 3. Common Interruption Scenarios

| Incident Type | What May Have Happened | What Must Be Verified |
|---|---|---|
| Canceled before Liquibase `update` | No changesets executed | Confirm `update` was never invoked and no other job ran |
| Canceled while waiting on DATABASECHANGELOGLOCK | Liquibase may not have started changesets | Inspect which job holds the lock and lock status |
| Canceled while executing SQL | SQL may not have run, may still be running, or may have completed | Inspect sessions, transactions, and affected objects |
| Runner timeout / network drop | Client lost contact while server may still be processing | Inspect DB sessions and live state; ignore exit code alone |
| Single changeset failed | Transaction may have rolled back or partially applied depending on DBMS | Reconcile DATABASECHANGELOG with live schema and data |
| One changeset succeeded, subsequent one failed | Part of the release was applied | Identify last completed changeset and pending remainder |
| Migration finished, post-check failed | Schema may already be fully updated | Inspect post-check failure and app compatibility |
| Two jobs launched in parallel | One job holds the lock; the other waits or fails | Identify lock owner and prevent parallel retries |
| Container/pod killed | Connection may drop or server may detect closure late | Inspect sessions, transactions, and lock table |

**Never assume the database is unchanged solely from "Canceled", "Timed out", or a non-zero exit code.**

## 4. The Two Liquibase Tables to Inspect

### 4.1. DATABASECHANGELOG Records Changesets

Liquibase stores changeset history in DATABASECHANGELOG. Typical columns include `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `ORDEREXECUTED`, `EXECTYPE`, and `MD5SUM`; exact names and structures depend on Liquibase version and configuration.

These rows indicate how Liquibase recorded historical changesets. They are not a full schema snapshot and do not prove that statements executed outside Liquibase are accounted for.

Illustrative read-only query:

~~~sql
SELECT
    id,
    author,
    filename,
    dateexecuted,
    orderexecuted,
    exectype,
    md5sum
FROM databasechangelog
ORDER BY orderexecuted;
~~~

Adjust schema and table names per your actual configuration. If metadata sits in a dedicated schema, query that exact schema.

### 4.2. DATABASECHANGELOGLOCK Coordinates Runs

DATABASECHANGELOGLOCK prevents concurrent Liquibase processes from updating the same history in an uncoordinated manner. Typical fields include `ID`, `LOCKED`, `LOCKGRANTED`, and `LOCKEDBY`.

Illustrative query:

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
~~~

This lock differs from table or row locks used by the DBMS during SQL execution. A job can hold the Liquibase lock while its DDL waits on a DBMS lock. Conversely, seeing no Liquibase lock does not prove no other SQL session is blocking migrations.

### 4.3. Reading Both Tables Together

| DATABASECHANGELOG | DATABASECHANGELOGLOCK | Initial Interpretation |
|---|---|---|
| No new changesets | `LOCKED=false` | Job may not have started or stopped before `update`; still check schema if SQL may have started |
| New changesets recorded | `LOCKED=false` | Changesets were recorded; verify remaining post-checks |
| New changesets recorded | `LOCKED=true` | Job may still be running next changesets or lock was not released |
| No new records | `LOCKED=true` | Job may be running, waiting, or crashed; locate the holder |
| No new records | `LOCKED=false` | Not proof SQL had no effect; non-transactional DDL may have altered schema |

This table is only an investigative guide. Never use a status combination to automatically run `release-locks` or retry without inspecting logs, sessions, and live schema.

## 5. Understanding Changeset Transaction Boundaries

Liquibase normally executes a changeset inside a transaction when supported by the DBMS and operation type. If a statement inside the changeset fails and all statements reside inside a rollable transaction, the DBMS can roll back uncommitted changes.

However, never assume all DDL is transactional on every DBMS:

- PostgreSQL supports transactions for many DDL statements, with exceptions such as `CREATE INDEX CONCURRENTLY`, which cannot run inside a regular transaction block.
- Oracle enforces implicit commits around many DDL operations.
- MySQL implicit commit and atomic DDL behavior depend on version, storage engine, and statement type.
- SQL Server supports transactions for many DDL statements, though specific commands and options require checking.

Consequently, a failed changeset can leave different states depending on the DBMS, statements, and settings.

### 5.1. runInTransaction

The `runInTransaction` attribute controls whether Liquibase executes a changeset within a transaction when supported. Its default is typically `true`, though behavior must be checked per version and DBMS.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 120-create-index-concurrently
      author: platform-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY ix_orders_created_at
              ON app.orders (created_at);
~~~

PostgreSQL forbids running `CREATE INDEX CONCURRENTLY` inside a standard transaction block, so the changeset must be structured accordingly. If it fails, an invalid index may remain; inspect system catalogs and clean up under control before retrying.

**`runInTransaction: false` is not a generic fix for transaction errors.** If a changeset contains multiple statements, earlier statements may succeed before a later statement fails, leaving the database partially applied.

### 5.2. Non-Transactional Changesets Must Be Small and Easy to Verify

When non-transactional operations are unavoidable:

- Place a single primary operation in its own dedicated changeset.
- Add preconditions checking entry conditions.
- Identify possible leftover states on failure.
- Provide post-check queries confirming whether the operation completed.
- Prepare reviewed cleanup or forward-fix procedures.
- Never auto-retry without inspecting live objects.

Do not pack multiple non-transactional DDL statements into one long changeset without a compelling reason.

## 6. Why DATABASECHANGELOG Might Not Reflect Partial Changes

Liquibase records a changeset after successful execution according to tool and DBMS mechanics. For transactional changesets, execution and history insertion can commit together. With implicit-commit DDL or non-transactional changesets, an early statement can alter the database before a later step fails.

Example:

~~~text
Changeset X (runInTransaction=false)
   |
   +-- CREATE TABLE staging_copy  -> succeeded
   |
   +-- CREATE INDEX ix_copy       -> failed
   |
   +-- Write DATABASECHANGELOG    -> not yet written
~~~

On the next run, `update` treats Changeset X as pending and attempts to re-run it. If the SQL is not idempotent or `staging_copy` already exists, the retry fails again.

This is why you must inspect **live schema and data** alongside DATABASECHANGELOG. History is critical evidence, but not the sole truth when partial commits are possible.

## 7. Uncertain States After Cancellation or Timeout

Distinguish three categories:

### 7.1. Known Unchanged

Logs confirm Liquibase never invoked `update`, or the DBMS confirms the transaction rolled back leaving zero changes. After checking for competing jobs, proceed per standard workflow.

### 7.2. Known Complete

DATABASECHANGELOG contains records for the changesets, schema and data match design, and post-checks confirm state. If the pipeline failed solely on notifications or archiving post-check artifacts, re-run only the missing downstream step or post-checks. Never re-run the migration just to turn CI green.

### 7.3. Unknown / Indeterminate

The client disconnected, the job was killed, logs were truncated, or a DBMS session remains alive. This is the highest-risk state. Halt retries, inspect processes/sessions, locks, history, and schema. Proceed only after establishing certainty about live state.

A useful operational rule: **whenever you do not know whether SQL committed, treat the outcome as indeterminate and investigate before issuing further mutating commands.**

## 8. Investigation Workflow After a Pipeline Is Canceled

### Step 1. Capture Event Details and Artifact Metadata

Record:

- Pipeline/job/run ID and deployed commit.
- Changelog artifact and checksum or version.
- Liquibase, Java, and JDBC driver versions.
- Environment, database, schema, and migration account.
- Start time, cancellation time, and last logged step.
- Cancellation reason: manual cancel, timeout, runner loss, network, SQL error, or post-check failure.

Do not swap artifacts or commits during investigation. You must know the exact changelog payload the job ran.

### Step 2. Verify Old Processes and Sessions

Inspect runners, containers, pods, and Liquibase processes. Then inspect DBMS sessions to answer:

- Is the migration connection still open?
- Is any SQL statement still running or waiting on a lock?
- Is a transaction still open?
- Which job and user own the session?
- Is another job actively running a migration?

When a client drops network connectivity, the DBMS may take time to detect the closed socket depending on driver, network, and server settings. Never launch a parallel retry while the old session might still execute.

### Step 3. Inspect DATABASECHANGELOGLOCK

Check `LOCKED`, `LOCKGRANTED`, and `LOCKEDBY`, and cross-reference against processes/sessions. `LOCKED=true` may represent an active valid job or a leftover crash lock. Never conclude a lock is stale solely from the age of `LOCKGRANTED`.

### Step 4. Inspect DATABASECHANGELOG

Identify the last recorded changeset. Compare `ID`, `AUTHOR`, `FILENAME`, `EXECTYPE`, and checksums against the deployed artifact.

If a new changeset has no row, do not immediately assume its SQL never ran. Check DDL behavior, transaction boundaries, and the live schema.

### Step 5. Inspect Schema and Data

For every suspected changeset, verify:

- Do the table, column, index, constraint, view, or function exist?
- Do their definitions match the changelog?
- How far did inserts, updates, or deletes progress?
- Are sequences/identity columns in a consistent state?
- Were privileges or owners altered?
- Are there partial or invalid objects?
- Were there side effects on applications or replication?

Run DBMS-appropriate metadata queries. Avoid immediately patching objects "to make them match" before capturing evidence.

### Step 6. Choose Resolution and Record the Decision

Classify the state explicitly: not started, completed, rolled back, partially applied, or indeterminate. Only after verification should you select retry, cleanup, rollback, or forward fix.

## 9. Deciding Whether It Is Safe to Retry

| Verified State | Safe to Retry Immediately? | Action |
|---|---|---|
| Job stopped before Liquibase `update`, no active sessions | Can proceed after preflight | Re-run from the migration step |
| Failed only waiting on changelog lock while holder is still active | No | Wait for holder to finish or coordinate jobs |
| Changesets recorded in DATABASECHANGELOG and post-checks pass | No migration retry needed | Re-run missing post-checks, notifications, or downstream CI steps |
| Changesets recorded yet post-checks fail | No | Investigate schema/data; plan forward fix or rollback |
| Changeset not recorded, transaction rolled back cleanly with zero leftover changes | Safe to retry after verification | Re-run exact same artifact after preflight |
| Changeset not recorded yet partial DDL exists | No | Reconcile state; perform safe cleanup or forward fix |
| Old DBMS session still running | No | Monitor and terminate session per runbook |
| DATABASECHANGELOGLOCK=true with unknown holder | No | Investigate first; release only after proving stale |
| Unknown whether SQL committed | No | Keep pipeline paused; inspect DBMS and objects |

Retries are safe only when you understand what happened. Saying "`update` is resumable" does not mean every changeset is idempotent.

## 10. Is Liquibase update Idempotent?

Liquibase uses changeset identities and DATABASECHANGELOG to skip changesets already recorded as completed. That enables resuming a release after earlier changesets succeeded.

However, **history-tracking idempotency** differs from **SQL idempotency**:

- If a changeset is already recorded, `update` normally skips re-running it.
- If a changeset is unrecorded while SQL partially ran, `update` will attempt it again.
- If SQL runs `CREATE TABLE` without state checks, retrying hits "object already exists."
- If DML is additive or lacks stable keys, retrying can duplicate rows or corrupt updates.
- If operations ran non-transactionally, partial state must be resolved first.

Do not slap `IF NOT EXISTS` onto every statement just to mask retry failures. An existing object with the wrong definition is not a success state. Use preconditions and post-checks that verify **definitions**, not merely existence.

## 11. Designing Changesets for Easier Recovery

### 11.1. Keep Changesets Small with One Clear Purpose

One changeset should represent one verifiable logical change. Avoid bundling table creation, multi-million-row backfills, concurrent index builds, privilege grants, and column drops into one indivisible unit that cannot be diagnosed on failure.

Splitting changesets pinpoints exactly which step finished and narrows investigation scope.

### 11.2. Purposeful Preconditions

Preconditions can verify DBMS type, object existence, or data conditions before execution. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 205-add-customer-status
      author: platform-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: app
            tableName: customer
        - not:
            - columnExists:
                schemaName: app
                tableName: customer
                columnName: status
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(30)
~~~

This example requires the table to exist and the `status` column not to exist yet. If the column already exists from an incomplete DDL run, the precondition halts for operator investigation. That is intentional: failing loudly is safer than assuming a column with a matching name has the right definition.

Never use `MARK_RAN` to hide an ambiguous state. Apply `MARK_RAN` only when skipping the changeset is proven valid and documented.

### 11.3. Keyed, Deterministic DML

When seeding reference data, use natural keys or stable business keys with before/after verification. Avoid uncontrolled duplicate inserts.

For large backfills, batch over stable keys with checkpoints and completion criteria. Liquibase does not automatically split one massive `UPDATE` into smaller transactions; consider a dedicated backfill job or multi-phase migration design.

### 11.4. Never Edit Historical Changesets to Recover

When a deployed changeset needs correction, author a new changeset to adjust state. Modifying old contents triggers checksum mismatches and breaks consistency across environments.

## 12. Handling DATABASECHANGELOGLOCK After a Killed Job

Liquibase normally releases the changelog lock when a run ends cleanly. If a process is killed or connectivity drops abruptly, the lock row may stay held and block subsequent runs.

Safe recovery sequence:

1. Confirm the old process/runner/pod has terminated.
2. Verify no DBMS session from that job continues running SQL.
3. Confirm no other pipeline holds migration ownership.
4. Read `LOCKEDBY`/`LOCKGRANTED` and cross-check logs.
5. Inspect DATABASECHANGELOG alongside live schema/data to determine progress.
6. Only once proven genuinely stale, invoke the appropriate Liquibase administrative command.
7. After releasing, run `status`/`validate` and pre-checks before `update`.

Common CLI command to clear a stale changelog lock:

~~~bash
liquibase --defaults-file=liquibase.properties release-locks
~~~

Exact syntax varies by version. **`release-locks` only clears Liquibase's coordination lock**; it does not roll back SQL, kill active DBMS sessions, or repair partial objects.

Never attach `release-locks` automatically to a pipeline's `finally`/cleanup block. If job A is still running, job B or a cleanup hook could strip A's lock and let another migration collide with it. Nor should you directly update `LOCKED` via raw SQL outside a DBA-approved, verified emergency procedure.

## 13. Choosing Rollback or Forward Fix?

### 13.1. Rollback

Rollback fits when:

- The change completed and has a reviewed rollback path.
- Data is recoverable or no new data requiring retention was written.
- The DBMS supports the corresponding rollback operations.
- The application remains compatible with the post-rollback schema.
- Backups and verification procedures exist.

Liquibase can roll back by tag, count, date, or supported scopes. However, rollback only acts on changesets recorded in history with corresponding rollback logic. Partially committed DDL whose changeset was never recorded will not be undone automatically by rollback commands.

### 13.2. Forward Fix

Forward fix fits when:

- The migration completed and the application may already have written data to new structures.
- Rolling back would destroy data or trigger major downtime.
- A new changeset can transition schema/data to the intended healthy state.
- A non-transactional operation left a partial object needing reconciliation.

For example, if a new column already exists and holds valid data while its changeset was never recorded, do not immediately drop the column. Inspect its definition, nullability/default, data, and dependencies; then reconcile history or deploy a corrective migration following an approved workflow.

### 13.3. Comparison

| Criterion | Rollback | Forward Fix |
|---|---|---|
| Goal | Return to prior state | Advance to the next valid state |
| Newly written data | At risk of loss if rollback is destructive | Can be preserved and transformed |
| Dependencies | Rollback logic, DBMS support, and history state | New corrective changeset and post-checks |
| Best suited for | Recent isolated change with no critical data/consumers | Widely adopted release or risky rollback |
| Risk | Incomplete or incompatible rollback | Requires accurate corrective migration design |

There is no universal rule that forward fix always beats rollback. Choose based on data preservation, recoverability, and application impact.

## 14. Commands That Are Not Universal Fix Buttons

| Command / Mechanism | Intended Purpose | Why It Cannot Replace Recovery |
|---|---|---|
| `update` | Apply pending changesets | May re-run SQL when prior state is unclear |
| `rollback` | Undo changesets that define rollbacks | May miss partial DDL not yet recorded in history |
| `release-locks` | Clear a stale changelog lock | Does not roll back or cancel active DBMS SQL |
| `clear-checksums` | Clear stored checksums for recomputation | Does not fix schema or reconcile partial changesets |
| `changelogSync` | Record changesets as ran without running SQL | Can falsify history if schema does not actually match |
| `markNextChangeSetRan` | Mark the next changeset ran per command rules | Executes no SQL to finish incomplete work |
| `validCheckSum` | Whitelist a specific checksum | Repairs neither schema nor data state |
| `runOnChange` | Re-run a changeset when checksum changes per rule | Not a retry mechanism for failed partial migrations |
| `runAlways` | Re-run a changeset on every applicable update | Does not make arbitrary DML/DDL safe to repeat |

Never pick a command simply because its name sounds like it clears the symptom. Establish actual database state first.

## 15. Safe Retry Workflow

Execute a controlled retry in this sequence:

1. **Freeze the old run:** confirm the prior job can no longer issue commands.
2. **Preserve the artifact:** keep the exact commit/changelog that ran; never swap in new changes mid-investigation.
3. **Verify target:** host, database, schema, user, and environment.
4. **Inspect locks:** check DATABASECHANGELOGLOCK and its holder.
5. **Inspect history:** last recorded changeset, checksums, and `EXECTYPE`.
6. **Inspect schema/data:** verify against expected postconditions of each suspected changeset.
7. **Reconcile partial state:** perform reviewed cleanup or forward fix if needed.
8. **Confirm zero blockers:** no stray sessions or competing migration jobs.
9. **Run `validate`/`status`:** inspect pending changesets before `update`.
10. **Review planned SQL:** run `update-sql` where appropriate.
11. **Bounded retry:** execute a single-owner migration job with timeouts and full logging.
12. **Post-check:** verify schema, data, history, and application behavior.

Retries must have finite limits and stop conditions. Never loop indefinitely on lock timeouts, deadlocks, checksum mismatches, or precondition failures—those demand root-cause diagnosis, not blind repetition.

## 16. Case Study: Runner Killed During Index Creation

Suppose a pipeline runs a PostgreSQL changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 310-create-orders-index
      author: platform-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY ix_orders_created_at
              ON app.orders (created_at);
~~~

The runner is killed after sending the SQL statement but before logging the final outcome.

### 16.1. Do Not Retry Immediately

The statement might:

- Never have reached the server.
- Still be running.
- Have built the index successfully.
- Have failed, leaving an invalid index behind.

DATABASECHANGELOG may lack the row if Liquibase never completed history recording. Hence, history alone is inconclusive.

### 16.2. Inspecting PostgreSQL

Check whether the old runner's session is still active via `pg_stat_activity`. Inspect the index in the catalog, for example:

~~~sql
SELECT
    ns.nspname AS schema_name,
    tbl.relname AS table_name,
    idx.relname AS index_name,
    i.indisvalid,
    i.indisready
FROM pg_index AS i
JOIN pg_class AS idx ON idx.oid = i.indexrelid
JOIN pg_class AS tbl ON tbl.oid = i.indrelid
JOIN pg_namespace AS ns ON ns.oid = tbl.relnamespace
WHERE ns.nspname = 'app'
  AND idx.relname = 'ix_orders_created_at';
~~~

This query checks whether the index exists and its `valid`/`ready` flags. Also inspect the full index definition and options; a matching name alone does not prove structure matches.

### 16.3. Choosing Next Steps

- If no index exists and no old session remains: confirm root cause, verify locks, and retry per plan.
- If the index is valid, matches definition, and the changeset is unrecorded: reconcile history via a reviewed workflow; never blindly re-run `CREATE INDEX`.
- If the index is invalid: determine why, run safe cleanup once sure no index build is running, and only then retry.
- If the index exists with wrong columns or predicates: do not treat as complete; plan replacement or forward fix.

This example demonstrates how one exit code can correspond to four distinct database states.

## 17. Case Study: Migration Completed, Pipeline Timed Out

The pipeline runs `update` cleanly and DATABASECHANGELOG records the changesets. Afterward, the smoke-test step waits too long for application startup and the job times out.

Never re-run the migration just to turn the job green. Instead:

1. Confirm all changesets are recorded.
2. Verify schema and data.
3. Confirm the application points to the right database.
4. Debug the smoke test: startup, connectivity, grants, caches, or business logic errors.
5. Re-run post-deployment checks if safe.
6. Record migration success and post-check failure as separate outcomes.

If the application is incompatible with the new schema, choose rollback or forward fix based on recoverability and compatibility strategy.

## 18. Case Study: Single Changeset with Multiple Statements

A changeset has three SQL statements with `runInTransaction=false`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 320-create-reporting-objects
      author: platform-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            sql: CREATE TABLE app.report_stage (id BIGINT PRIMARY KEY);
        - sql:
            sql: CREATE INDEX CONCURRENTLY ix_report_stage_id ON app.report_stage (id);
        - sql:
            sql: GRANT SELECT ON app.report_stage TO report_reader;
~~~

If the first statement succeeds, the second fails, and the third never runs, the database holds the table without the expected index or grant, while the changeset remains unrecorded.

A naive retry immediately fails on `CREATE TABLE` because the table already exists. Better design splits these into small changesets with explicit preconditions and post-checks. For non-transactional operations, every unit should have a single easily verifiable pass/fail state.

This example is purely illustrative of partial-failure risk; if an index duplicates a primary key or existing index, evaluate whether a separate index is needed before deploying.

## 19. Designing Pipelines with a Single Migration Owner

A database should have at most one migration orchestration owner at any time. Achieve this via:

- CI/CD concurrency groups or locks.
- A dedicated migration job running before application rollout.
- Rules allowing only one release pipeline to run Liquibase on the database.
- Separating the migration account from the runtime account.
- Preventing uncoordinated simultaneous updates from Spring Boot startup and CI jobs in production.

DATABASECHANGELOGLOCK is Liquibase's safeguard, but it does not replace pipeline orchestration. Another job can still burn runner time waiting on locks or time out, and direct SQL tools bypass the changelog lock altogether.

### 19.1. Example Staged Pipeline

~~~text
Build
  |
  v
Package immutable artifact
  |
  v
Validate changelog + verify artifact
  |
  v
Review update-sql + environment approval
  |
  v
Migration job (single owner)
  |
  v
Verify history + schema + data
  |
  v
Deploy / rollout application
  |
  v
Smoke test + observation
  |
  v
Record release outcome
~~~

Depending on architecture, the application may roll out before or after migration under expand-contract. Clearly define compatibility between active application versions and schema at each phase.

### 19.2. Artifacts Must Remain Immutable

Never rebuild changelogs from a moving branch between retries. Keep identical:

- Release commit/tag.
- JAR or migration bundle.
- Liquibase version.
- JDBC driver.
- Reviewed configuration.
- Contexts/labels list.
- Target database identity.

If a fix is needed after an incident, build a new artifact/release containing a new corrective changeset. Never alter already-executed changesets inside the old artifact.

## 20. Timeouts, Cancellations, and Shutdown Mechanisms

Set timeouts per layer: acquiring connections, waiting on Liquibase locks, waiting on DBMS locks, statement execution, and overall job runtime. An overall job timeout does not guarantee the DBMS stopped executing SQL.

On cancellation:

- Send a graceful termination signal if the runner supports it.
- Give the process a chance to close connections and flush final logs.
- If a hard kill is necessary, mark database outcome as indeterminate until verified.
- Never run automated cleanup that strips locks without identifying the holder.
- Collect logs, sessions, and database state before destroying runners/pods whenever possible.

On network loss, the server may detect connection closure late. Tune timeouts, keepalives, and session monitoring appropriately, without treating them as an absolute guarantee that server queries halt the instant a client vanishes.

## 21. Retry Policy per Error Type

| Error | Auto-Retry? | Appropriate Policy |
|---|---|---|
| Transient DNS/connect error before SQL sent | Possible, bounded attempts | Backoff; re-verify database identity upon reconnect |
| Database in maintenance | Only within an explicit retry window | Scheduled wait, never infinite looping |
| DATABASECHANGELOGLOCK held by another job | Never run in parallel | Wait for holder to finish or fail explicitly |
| DBMS lock timeout | Not by default | Locate blocker; evaluate maintenance window |
| Deadlock | Business logic may retry; migrations need investigation | Inspect transactions and side effects before retrying |
| Checksum mismatch | No | Compare changelog/Git/versions; never auto-run `clear-checksums` |
| Precondition `HALT` | No | Fix condition or data after review |
| SQL syntax / permission error | No | Fix SQL or grants and release a new changeset if needed |
| Statement timeout | Not by default | Check whether SQL committed; evaluate resources |
| Runner killed / network drop mid-SQL | No | Indeterminate state; reconcile DB first |
| Post-check failed after `update` | Do not re-run migration immediately | Investigate app and schema; choose rollback or forward fix |

Retries with backoff fit only transient errors known to have caused zero database mutations or verified safe. Never wrap every Liquibase error in one generic retry loop.

## 22. Post-Checks After Retry or Recovery

After a retry, rollback, or forward fix, verify:

### 22.1. Liquibase History

- Are expected changesets recorded?
- Do `ID`, `AUTHOR`, and `FILENAME` match?
- Does `EXECTYPE` reflect the intended execution outcome?
- Do checksums match the released artifact?
- Are there zero unplanned pending changesets?
- Was DATABASECHANGELOGLOCK released properly?

### 22.2. Schema and Data

- Do tables, columns, indexes, constraints, views, and functions match definitions?
- Is backfilled data complete, duplicate-free, and accurate?
- Are sequences/identity columns and foreign keys valid?
- Are owner, runtime, and migration privileges accurate?
- Do zero partial objects or invalid indexes remain?
- Are replication, backups, and query performance unaffected?

### 22.3. Application and Release

- Application connects to the right database.
- Readiness and liveness probes meet criteria.
- Critical read/write paths succeed.
- Logs show zero schema-compatibility errors.
- Smoke tests and post-deploy monitoring pass.
- Release record documents migration, post-checks, and any exceptions.

Mark the release complete only when all runbook-defined criteria pass, never merely because Liquibase returned exit code 0.

## 23. Testing Interruption Scenarios in Disposable Environments

Do not wait for production to learn how to handle a killed pipeline. Rehearse scenarios on disposable databases or anonymized clones.

| Drill | How to Induce | What to Observe |
|---|---|---|
| Cancel before `update` | Stop job right after `validate` | Zero new changesets; zero leftover sessions/locks |
| Cancel while waiting on lock | Hold lock with another test job | Second job waits and exits cleanly at timeout |
| Cancel during transactional DDL | Run rollable change then cancel | Transaction rolls back; history stays accurate |
| Cancel after non-transactional DDL | Stop after first statement of multi-step changeset | Identify partial objects and execute cleanup |
| Client network loss | Drop connection mid-SQL | Inspect server session and commit status |
| Cancel after `update` before smoke test | Stop pipeline at post-check stage | Avoid re-running migration when history/schema passed |
| Concurrent job launch | Intentionally start two migration jobs | Only one acquires lock; second is coordinated |
| Retry after failure | Re-run exact artifact post-reconciliation | Zero duplicate objects or duplicate data |

Record timestamps, logs, lock state, DATABASECHANGELOG, catalogs/schema, and recovery decisions. Drills succeed when operators can clearly explain why a state is proven safe to retry.

## 24. Short Incident Response Runbook

When alerted to a canceled, timed-out, or partially failed pipeline:

**Halt Further Changes**
- Pause other migration pipelines targeting the same database.
- Do not automatically retry, roll back, run `clear-checksums`, `changelogSync`, or `release-locks`.
- Preserve the old job's artifact and logs.

**Verify**
- Is the old job, process, or runner still running?
- Does the DBMS still have active sessions or transactions from the old job?
- Who holds DATABASECHANGELOGLOCK?
- What is the latest changeset recorded in DATABASECHANGELOG?
- How far did live schema and data change?
- Was implicit-commit DDL or `runInTransaction=false` involved?

**Classify**
- Not started.
- Completed.
- Rolled back.
- Partially applied.
- Indeterminate.

**Recover**
- Retry if state is verified clean and safe.
- Clean up partial objects per DBMS and runbook.
- Roll back if rollback logic and data state allow.
- Forward fix if changes are already in use or rollback is risky.
- Release stale locks only after confirming zero active holders.

**Post-Check**
- Verify history, schema, data, privileges, and application health.
- Record decision, operator, artifact, and outcomes.
- Reopen pipelines only once a single migration owner is restored.

## 25. Mistakes to Avoid

| Mistake | Consequence | Correct Practice |
|---|---|---|
| Retrying immediately upon job timeout | Prior SQL may still be running or committed | Reconcile sessions, history, and schema first |
| Treating DATABASECHANGELOG as sole truth | Partial DDL may not appear in history | Inspect live catalogs and data |
| Always calling `release-locks` in cleanup | Can strip lock from a still-running job | Release only after proving stale |
| Assuming all DDL rolls back | Some DBMSs auto-commit or disallow transactional DDL | Verify behavior per DBMS and command |
| Using `runInTransaction=false` on large changesets | Easily leaves partially applied state | Split changesets and plan recovery |
| Auto-running `clear-checksums` on checksum error | Masks tampered historical changesets | Compare Git/artifact and fix root cause |
| Using `changelogSync` to skip failed migrations | History claims applied while schema lacks objects | Sync only after proving schema matches |
| Treating matching object name as valid object | Definition, columns, or index options may differ | Compare full definitions and attributes |
| Running app startup and CI migrations concurrently | Lock contention and uncoordinated releases | Enforce a single migration owner |
| Rebuilding artifact during retry | Changelog contents may differ from initial run | Keep artifacts immutable |
| Raising timeouts indefinitely | Prolongs blocking and hides root causes | Diagnose blockers; budget timeouts per layer |
| Rolling back without checking new data | Can destroy business data written post-deploy | Assess data and compatibility before rollback |

## 26. Pre-Retry Checklist

- [ ] Old job and runner/container stopped and cannot send commands.
- [ ] Zero DBMS sessions from the old job remain active or waiting.
- [ ] Zero other jobs hold migration ownership on the database.
- [ ] Target host, database, schema, and user are verified.
- [ ] DATABASECHANGELOGLOCK was inspected and holder identified.
- [ ] Latest recorded changeset in DATABASECHANGELOG was identified.
- [ ] Unrecorded changesets that may have mutated the DBMS were checked.
- [ ] Live schema, data, indexes, constraints, and privileges were inspected.
- [ ] Transaction, implicit-commit, and `runInTransaction` behavior per statement is understood.
- [ ] State is classified: not started, completed, rolled back, partial, or indeterminate.
- [ ] Resolution (retry, cleanup, rollback, or forward fix) is chosen and documented.
- [ ] Exact reviewed artifact, commit, Liquibase version, and configuration are used.
- [ ] Retry caps, timeouts, logging, and post-checks are configured.
- [ ] An accountable owner monitors the migration through completion.

## 27. Conclusion

Canceled, retried, or partially failed pipelines must be handled according to **actual database state**, not displayed job status. DATABASECHANGELOG shows which changesets Liquibase recorded; DATABASECHANGELOGLOCK coordinates execution runs; and live schema, data, and DBMS sessions reveal what actually changed. All three sources must be reconciled—especially when DDL is non-transactional or changesets use `runInTransaction=false`.

The safe workflow is halting competing migrations, keeping artifacts immutable, verifying processes/sessions and locks, inspecting history, checking schema/data, classifying state, and only then choosing retry, cleanup, rollback, or forward fix. Pipelines should enforce a single migration owner, immutable artifacts, bounded retries, preconditions, and explicit post-checks.

This operational discipline supports the goals of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**: managing verifiable changesets, checksums, and deployment history while coordinating multiple environments and Spring Boot or CI/CD workflows with consistency, recoverability, and audit trails.
