# Tracking Execution Time, Status, and Failed Changesets

A Liquibase migration can take a few seconds when adding a small column, or it can run for many minutes or hours when creating an index on a large table, transforming data, or waiting on locks from another transaction. If an operations team only looks at the final result as success or failure, it will be hard to tell whether the migration is making progress, which changeset is slow, whether it is waiting on the database, or whether it has stopped abnormally.

Tracking a migration requires combining **execution time**, **per-changeset status**, **Liquibase logs**, **history in DATABASECHANGELOG**, **DATABASECHANGELOGLOCK status**, and actual DBMS activity. These signals answer different questions: when the command started, which changes have completed, whether a process is holding a lock, which SQL statement is running, and whether the database is still in a safe state to proceed.

This lesson belongs to the **Operations** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The goal of the module is to understand how to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson guides you in building investigable monitoring, detecting slow or failed changesets, classifying root causes, deciding on retry/rollback/forward-fix, and recording evidence after each deployment.

## 1. What Needs to Be Tracked?

A Liquibase run has multiple status layers. You should not collapse everything into a single SUCCESS/FAILED label.

| Tracking Layer | Questions to Answer | Signal Source |
|---|---|---|
| Run/deployment | Which run, on which database, using which artifact? | CI/CD job, application startup log, deployment metadata |
| Duration | Start, end, total duration, and per-changeset duration? | Timestamped logs, wrapper/CI step, instrumentation |
| Changeset progress | Which changesets have been recorded? | DATABASECHANGELOG, logs |
| Pending changes | Which changesets have not run yet? | Liquibase status |
| Lock | Is a Liquibase process holding the lock? | DATABASECHANGELOGLOCK, list-locks |
| DBMS activity | Is SQL running, waiting on locks, or blocked? | DBMS catalog/session views |
| Outcome | Did the run complete, fail, or get canceled? | Exit code, exception, pipeline result |
| Post-check | Are the actual schema and data correct? | SQL assertions, application smoke test |

A run can fail even though some preceding changesets already completed. Conversely, a command may exit with a success code while post-checks discover that the schema or data does not match expectations. Therefore, you must record both **process status** and **database state after the process**.

## 2. Distinguishing Run Status from Changeset Status

A run is a single invocation of Liquibase, usually tied to a deployment or startup. A changeset is a unit of change declared in a changelog. One run can contain many changesets.

Example:

~~~text
Run: release-2026.11 / target=staging
  001-create-customer       EXECUTED
  002-add-customer-email    EXECUTED
  003-create-email-index    executing
  004-add-customer-status   not run
~~~

If changeset 003 fails:

- The run has a FAILED outcome.
- Changesets 001 and 002 may still have completed and been recorded in DATABASECHANGELOG.
- Changeset 003 may have no completion record in history, depending on when the error occurred and DBMS behavior.
- Changeset 004 has not been run yet.
- The schema may be in the state prior to 003, or have partial changes if the operation is non-atomic.

You should not mark the entire run as "nothing done" just because the final command failed. Nor should you assume all preceding changesets were applied based solely on their order in the changelog; you must inspect the history and database state.

## 3. Identifying a Run for Traceability

Each run should have a consistent set of identifiers:

- Release or build ID.
- Target ID and database identity without secrets.
- Artifact/changelog version or digest.
- Liquibase version and DBMS/driver version.
- Changelog root.
- Context, label, and DBMS filter.
- Start/end timestamps.
- User or pipeline that initiated the run.
- Final outcome and failed changeset if any.

Example operational record:

~~~text
run_id=release-2026.11.19-region-a-02
target_id=region-a
database=orders_prod
schema=app
artifact=orders-service:2026.11.19.2
liquibase_version=PINNED_VERSION
dbms=PostgreSQL
started_at=2026-11-19T10:02:14Z
finished_at=2026-11-19T10:04:51Z
result=FAILED
last_completed_changeset=20261119-014
failed_changeset=20261119-015
~~~

The values above are illustrative only. Do not include passwords, tokens, JDBC URLs with credentials, or business data in metadata/logs. If the DBMS or pipeline has its own deployment ID, store that ID to correlate logs and events.

Target identity must be verified before running. A log labeled region-a that accidentally connects to region-b will corrupt the entire investigation.

## 4. Measuring Execution Time at the Run Level

Total duration is the baseline signal:

\[
T_{\text{run}} = T_{\text{finished}} - T_{\text{started}}
\]

However, total duration does not tell you which step made the migration slow. You should record at least:

- Pipeline start time.
- DB connection initialization time.
- Liquibase lock acquisition time.
- Start/end time of each changeset if instrumentation is available.
- Lock release time.
- Post-check completion time.

This can be broken down as:

\[
T_{\text{run}} =
T_{\text{startup}} +
T_{\text{lock-wait}} +
T_{\text{migration}} +
T_{\text{post-check}}
\]

This is a time-breakdown model, not built-in counters that Liquibase always emits automatically. Your pipeline or instrumentation layer needs to record the appropriate milestones.

Example:

| Phase | Duration |
|---|---:|
| JVM/DataSource initialization | 4 seconds |
| Waiting for Liquibase lock | 1 second |
| Changeset execution | 118 seconds |
| Post-migration checks | 3 seconds |
| Total | 126 seconds |

If a run increases from 30 seconds to 126 seconds, looking only at total duration is not enough. You must know whether the increase came from lock waiting, DDL, backfill, or startup.

## 5. Measuring Per-Changeset Execution Time

For long migrations, you need to know which changesets consume the time. A useful log entry should include:

- ID.
- AUTHOR.
- FILENAME or logical path.
- Start timestamp.
- Completion timestamp.
- Duration.
- Change type or short description.
- Outcome.
- Target ID and run ID.

Example tracking table:

| Changeset | Start | Duration | Outcome |
|---|---|---:|---|
| 011-create-customer | 10:02:15 | 0.4 seconds | EXECUTED |
| 012-add-email | 10:02:16 | 0.2 seconds | EXECUTED |
| 013-backfill-email | 10:02:17 | 92 seconds | EXECUTED |
| 014-create-index | 10:03:49 | 18 seconds | EXECUTED |

Liquibase logs can record execution timestamps and changeset details, though format and granularity depend on the version, logging configuration, and integration. If you need accurate duration per changeset, you can use timestamped logs, version-appropriate event listeners/instrumentation, or wrappers splitting migration groups. Do not assume every version emits a standard metric named changeset_duration.

### 5.1. Duration Baseline

After several deployments, build a baseline by changeset type:

- Small DDL: usually short duration.
- Index creation: depends on table size, load, and algorithm.
- Backfill: depends on row count, batch size, and indexes.
- Adding constraints: depends on existing data and DBMS.
- Bulk DML: depends on transactions, WAL/redo, locks, and I/O.

Do not apply a single 10-second threshold to every changeset. A large index may require several minutes, while an addColumn with a complex default can have unexpected impact depending on the DBMS/version. Alert thresholds should be grounded in observed measurements and your downtime/lock budget.

## 6. Using Liquibase Logs to Track Progress

Logs are usually the first place to see which changelog Liquibase read, which changesets it selected, and which statement caused an error.

A Spring Boot logging configuration can start with:

~~~yaml
logging:
  level:
    liquibase: INFO
~~~

When investigating in detail, you can raise the log level for the logger group matching your Liquibase version and integration. Do not keep DEBUG/TRACE enabled globally in production long-term without evaluating log volume and sensitive data exposure.

An operational log should answer:

1. Which Liquibase version is running?
2. Which database/target is connected?
3. Which changelog root is loaded?
4. Which contexts/labels are applied?
5. Which changesets started and completed?
6. Which SQL or change type caused the error?
7. Are there connection, permission, checksum, precondition, or lock errors?
8. Did the process exit normally and release the lock?

Logs may contain SQL or literal values. Before sharing logs outside the team, scrub credentials and sensitive data. Do not log full connection strings containing passwords.

## 7. Checking Pending Changesets with status

The status command tells you which changesets are still waiting to be applied given the current database configuration and history.

~~~bash
liquibase status --verbose
~~~

This information is useful both before and after update:

- Before update: see which changesets are still pending.
- After a successful update: confirm that normal changesets have been recorded and are no longer in the pending list.
- After a failure: inspect the remaining unrecorded changesets.

Status is a state check; it does not execute migrations and does not replace post-checks. Its output depends on the changelog root, context, label, DBMS filter, default schema, and connected database.

To avoid misreading the state, run status with the exact target configuration and artifact that will be used for update. If status is run against staging while update runs against production, the two results cannot be compared directly.

## 8. Inspecting History in DATABASECHANGELOG

DATABASECHANGELOG is the history of changesets recorded by Liquibase on the target database. Columns commonly used for investigation:

| Column | Meaning |
|---|---|
| ID | Changeset ID |
| AUTHOR | Author |
| FILENAME | Changelog path |
| MD5SUM | Checksum calculated by Liquibase |
| DATEEXECUTED | Timestamp when recorded |
| ORDEREXECUTED | Execution/recording order |
| EXECTYPE | Execution/recording type |
| DEPLOYMENT_ID | Deployment ID if stored by the version/configuration |

PostgreSQL query example:

~~~sql
SELECT id, author, filename, md5sum,
       exectype, dateexecuted, orderexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

Finding a specific changeset:

~~~sql
SELECT id, author, filename, md5sum,
       exectype, dateexecuted, orderexecuted
FROM databasechangelog
WHERE id = '20261119-015'
  AND author = 'database-team';
~~~

Table/schema names and identifiers must be adjusted to match your actual configuration. You may use the history table in a dedicated metadata schema.

**Not every failed changeset produces a FAILED row in DATABASECHANGELOG.** If an error happens before Liquibase records changeset completion, the changeset may not appear at all. Therefore, concluding a failure must rely on logs, exit codes, database state, and history—not merely querying EXECTYPE.

## 9. Understanding EXECTYPE When Reading History

Common EXECTYPE values and their meanings:

- EXECUTED: the changeset was executed.
- RERAN: the changeset was re-executed under settings such as runOnChange/runAlways.
- MARK_RAN: the changeset was recorded as run without executing the change under the mark-ran mechanism.
- SKIPPED: may appear in certain execution paths/versions.
- FAILED: do not assume this value is always recorded for every failure.

Actual values and recording behavior depend on the version, change type, and execution path. When investigating, check the table schema, logs, and documentation for your exact runtime.

In particular, MARK_RAN does not mean the SQL actually ran. A history record does not prove the schema/data is in the expected state. You must query the actual objects and data.

## 10. Monitoring DATABASECHANGELOGLOCK

DATABASECHANGELOGLOCK indicates whether a Liquibase process currently holds the right to run migrations within the scope of that lock table.

PostgreSQL query example:

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock
ORDER BY id;
~~~

Useful fields:

- LOCKED: lock state.
- LOCKGRANTED: timestamp when the lock was granted.
- LOCKEDBY: process/host information as recorded by Liquibase.

If a changeset runs for a long time, the lock may still be legitimately held. Do not conclude a stale lock solely because the lock hold duration exceeds expectations.

You can use the following CLI command in supported versions:

~~~bash
liquibase list-locks
~~~

If releasing the lock is necessary, do so only after verifying that the holder process has stopped, no session is still running the migration, and the database state has been investigated. Do not manually edit LOCKED via SQL as a routine fix.

## 11. Distinguishing Execution Time from Lock-Wait Time

A "slow" migration might not have executed any SQL yet. It may be waiting on another Liquibase process holding DATABASECHANGELOGLOCK.

Signs:

- Logs indicate it could not acquire the change log lock or is waiting for the lock.
- DATABASECHANGELOGLOCK shows LOCKED=true.
- LOCKGRANTED is older than the current run's start time.
- Another process has logs showing it is actively executing a migration.

In this situation, run duration increases even though changeset execution has not started. If lock-wait is not separated from migration duration, dashboards may wrongly conclude that the changeset itself is slow.

Investigation procedure:

1. Verify target/database identity.
2. Read the DATABASECHANGELOGLOCK state on the exact target.
3. Identify the holder from LOCKEDBY and deployment logs.
4. Check whether the process/pod/job is still alive.
5. Check DBMS sessions for running or lock-waiting queries.
6. Wait if the migration is still making progress; investigate if it is blocked.
7. Only consider release-locks after proving the holder has stopped and the DB state is safe.

## 12. Monitoring Running SQL and DBMS Waits

Liquibase logs show changesets and tool-level errors; DBMS catalogs help explain which SQL statement is running or waiting.

PostgreSQL example:

~~~sql
SELECT pid, usename, application_name, state,
       wait_event_type, wait_event,
       query_start, state_change,
       LEFT(query, 200) AS query_preview
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
~~~

You can inspect blocked sessions using PostgreSQL lock views/functions such as pg_locks and pg_blocking_pids. When doing so, distinguish between:

- Liquibase waiting on DATABASECHANGELOGLOCK.
- Liquibase SQL waiting on row/table locks in the DBMS.
- DBMS executing DDL or building an index.
- An idle or dropped connection.
- A long-running business transaction blocking DDL.

Query previews may contain sensitive literals. Restrict access permissions and do not paste verbatim query results into public tickets.

Other DBMSs have corresponding catalogs and queries, such as performance views or dynamic management views. Use observability tools appropriate for your DBMS—do not copy PostgreSQL queries for Oracle/MySQL/SQL Server.

## 13. Classifying Failed Changesets

A changeset can fail for many different reasons. Proper classification helps avoid unsafe or ineffective retries.

| Error Category | Example | Signs to Look For |
|---|---|---|
| Connection | Timeout, TLS, authentication | Connection exception, never reaches execution |
| Permissions | Missing CREATE/ALTER privilege | Permission denied |
| Syntax | Invalid SQL on the DBMS | Syntax error, SQL state |
| Data | Unique/FK/NOT NULL violation | Constraint violation, conflicting rows |
| Precondition | Condition not met | Precondition failed, onFail policy |
| Checksum | Changeset content was modified | Validation/checksum error |
| Lock | Cannot acquire Liquibase lock | Cannot acquire change log lock |
| DBMS lock | DDL blocked by another transaction | Wait event, lock timeout/deadlock |
| Resource | SQL/CSV/changelog not found | Resource/path exception |
| Transaction | Non-transactional DDL or partial commit | DBMS-specific error, object state after failure |

Do not lump every failure into "Liquibase failed". Each category requires a different owner and recovery strategy.

## 14. Investigation Order When a Changeset Fails

An investigation workflow can follow this sequence:

**Step 1 — Confirm the right run and target.** Cross-check the run ID, database name, schema, artifact, and Liquibase version.

**Step 2 — Read the root error.** Find the deepest exception, SQL state, table/column/index name, and changeset ID. Outer wrapper messages often only say migration failed.

**Step 3 — Check locks.** Determine whether a process legitimately holds the lock or a stale lock remains.

**Step 4 — Check history.** Cross-check the most recent changesets recorded in DATABASECHANGELOG.

**Step 5 — Inspect actual schema/data.** Determine whether SQL left partial effects.

**Step 6 — Check transaction behavior.** Check whether the DBMS rolls back DDL/DML within a transaction, and whether the changeset sets runInTransaction=false.

**Step 7 — Choose the recovery path.** Fix configuration/permissions/data, retry, forward-fix, rollback, or restore based on the actual state.

Do not re-run update immediately just because a changeset is missing from DATABASECHANGELOG. It may have already created objects or written data without recording history.

## 15. Why a Changeset Can Leave Partial State

Liquibase typically runs changesets inside a transaction when the DBMS and operation type support it. However, you cannot assume all DDL is transactional.

Notable cases:

- The DBMS auto-commits certain DDL statements.
- The changeset sets runInTransaction=false.
- A SQL script contains multiple statements and fails on a middle statement.
- The connection drops after the database commits but before the client receives the response.
- A DDL command has its own intermediate state, such as a failed index build.
- A changeset contains multiple dependent operations and the DBMS does not roll them all back as a unit.

After a failure, inspect:

- Whether the table/column/index/constraint exists.
- Whether the index is in a valid state.
- Whether data was partially inserted/updated.
- Whether the transaction is still open or already finished.
- Whether DATABASECHANGELOG recorded the changeset.
- Whether the lock is still held or already released.

Do not rely on a single exception message to deduce that the database is definitely unchanged.

## 16. Retry: When Is It Safe?

Retry is only appropriate once you understand the current state and the change can continue safely.

You can retry after fixing simple causes such as:

- Expired credentials properly rotated.
- DDL privileges granted per approval.
- Temporary database unavailability.
- A valid lock released by the prior process.
- A missing changelog resource in the artifact fixed by a proper release.

Before retrying, verify:

1. The old process has completely stopped.
2. DATABASECHANGELOGLOCK no longer has a valid holder.
3. Whether the failed changeset was recorded in history.
4. Whether schema/data changed partially.
5. Whether the SQL is idempotent or guarded by preconditions.
6. Whether retrying could create duplicate objects, duplicate data, or constraint conflicts.

Do not configure infinite retries for migrations. A retry loop can repeatedly open connections, contend on locks, or re-run unsafe DDL.

## 17. Rollback or Forward-Fix?

After a failed changeset, the recovery choice depends on the change type and database state.

| Situation | Potentially Suitable Approach |
|---|---|
| Failed before making changes and transaction rolled back | Fix root cause, then retry |
| Objects fully created but history not recorded | Reconcile state via a verified procedure; do not blindly mark-ran |
| Data partially transformed | Analyze data, backup/restore, or forward-fix |
| Changeset completed but application fails | Evaluate rollback or application hotfix |
| Rollback would lose newly written data | Prefer forward-fix or planned restore |
| DDL cannot be cleanly reversed | Use corrective migration and appropriate backup/restore |

Rollback is not always the safest option. A DROP COLUMN statement can destroy data generated after deployment. A changeset creating a constraint may be resolved by cleaning violating rows and continuing, rather than tearing down all prior changes.

Before rolling back, preview the SQL, check dependencies, check new data, and verify the running application version. For major changes, test on a database clone in an equivalent state.

## 18. Alerting on Execution Time and Locks

Alerts should be based on baselines, not just a single fixed threshold.

Useful alert types:

- Run exceeds expected duration.
- Lock-wait exceeds threshold.
- A changeset runs longer than the percentile/baseline for its own category.
- No progress logs for an unusual period.
- DATABASECHANGELOGLOCK remains held after the job has finished.
- Changeset failed or run exit code is non-zero.
- Update succeeded but post-check failed.
- One target is slow or failed while other targets already completed.

Illustrative policy example:

| Level | Condition | Action |
|---|---|---|
| INFO | Migration within baseline duration | Record run and changesets |
| WARNING | Duration exceeds warning threshold | Check locks, queries, and load |
| HIGH | No progress or prolonged DBMS lock | Page database operator to investigate |
| CRITICAL | Changeset failed, schema/data state uncertain | Halt dependent rollouts, preserve logs and state |
| RECOVERY | Retry/forward-fix verified | Re-run under control, run post-checks |

Do not automatically release locks just because a CRITICAL alert fires. Alerts must trigger investigation, not replace operational judgment.

## 19. Monitoring Migrations in Spring Boot

When Liquibase runs at Spring Boot startup, migration time falls inside ApplicationContext initialization time. If startup probes or orchestration timeouts are too short, pods may be restarted while the migration is still running.

Observe:

- Time from process start to datasource ready.
- Time for Liquibase initialization.
- Last changeset in the logs.
- Readiness/liveness/startup probe status.
- Restart count and reasons.
- DATABASECHANGELOGLOCK.
- DBMS session state.

Example logging configuration:

~~~yaml
logging:
  level:
    liquibase: INFO
    org.springframework.boot.autoconfigure.liquibase: INFO
~~~

Specific logger names may vary by version and integration. Check actual logs to identify which categories emit Liquibase details in your project.

If multiple replicas enable Liquibase simultaneously, only one process can hold the lock within the same scope; other replicas may wait during startup. For long migrations or heavy DDL, consider running migrations as a dedicated job before rolling out the application and disabling runtime auto-run per your project architecture.

Do not treat a not-yet-ready pod as an immediate migration failure. Inspect the process and DBMS before restarting or killing the job.

## 20. Monitoring Multiple Databases and Environments

An artifact may be deployed to staging, region A, region B, or multiple tenants. Each target has its own history, lock, duration, and outcome.

Per-target reporting should include:

| Field | Example |
|---|---|
| target_id | region-a |
| database | orders_prod |
| release | release-2026.11.19 |
| started_at | start timestamp |
| duration | total duration |
| last_completed_changeset | last recorded changeset |
| failed_changeset | failed changeset, if any |
| lock_state | unlocked/locked |
| outcome | completed/failed/pending |
| post_check | pass/fail/pending |

If region A fails while region B succeeds, do not overwrite region B's status with the overall pipeline result. Retry only the failed target after inspecting its history and schema. Do not use an external summary table to replace each target's DATABASECHANGELOG.

## 21. Producing a Post-Deployment Report

A concise operational report should let someone else continue an investigation without reading the entire log.

Example:

~~~text
Release: orders-2026.11.19.2
Target: region-a / orders_prod
Artifact: changelog-digest=...
Liquibase: pinned-version
DBMS: PostgreSQL / major-version

Run:
  started: 10:02:14Z
  finished: 10:04:51Z
  duration: 157s
  outcome: FAILED

Progress:
  completed: 014 changesets
  failed: 015-add-order-status-index
  pending: 016-backfill-order-status

Lock:
  state: verify-required
  holder: ...

Failure:
  category: DBMS_LOCK_TIMEOUT
  sql_state: ...
  summary: DDL blocked by long-running transaction

Next action:
  verify blocking session, data, and index state;
  retry only after the database has been inspected.
~~~

Do not fill in unverified fields. If you do not yet know whether a changeset made partial changes, record UNKNOWN/NEEDS_INVESTIGATION instead of guessing ROLLED_BACK.

## 22. Organizing Logs and Metrics Safely

Logs and metrics should use labels with bounded, reasonable cardinality:

- target_id.
- environment.
- release_id or artifact version.
- outcome.
- DBMS family/version.
- changeset_id when the metrics system supports it and the number of changesets is bounded.

Do not use unbounded values or sensitive data as labels. For example, full JDBC URLs, SQL literals, customer IDs, or per-run UUIDs should not become metric labels in high-cardinality metric backends.

You can store the full run ID in logs/tracing while aggregating metrics by target, environment, outcome, and migration group. If you want per-changeset duration metrics, design controlled instrumentation with consistent identifiers.

Useful operational metrics:

- liquibase_run_duration_seconds.
- liquibase_run_total by outcome.
- liquibase_lock_wait_seconds.
- liquibase_changeset_duration_seconds if instrumented.
- liquibase_pending_changesets.
- liquibase_migration_failures_total.
- liquibase_post_check_failures_total.

These are **suggested project-defined metric names**, not a guarantee that Liquibase provides those metrics out of the box. You must build an exporter/listener/wrapper or collect them from CI logs in a tested manner.

## 23. Runbook When a Changeset Fails

When a pipeline or Spring Boot reports migration failed:

1. Halt rollouts of dependent components if the schema state is unclear.
2. Record the run ID, target ID, release, artifact, and timestamp.
3. Read the root exception and identify the failed changeset.
4. Check DATABASECHANGELOG and DATABASECHANGELOGLOCK on the exact target.
5. Verify whether the old process/connection is still running.
6. Check DBMS sessions, locks, and related SQL statements.
7. Inspect schema/data to detect partial changes.
8. Determine transaction behavior and actual rollback feasibility.
9. Choose retry, rollback, forward-fix, or restore.
10. Test the recovery plan on a database clone in an equivalent state when needed.
11. Re-run under control and verify post-checks.
12. Save the outcome report along with the root cause.

Do not delete DATABASECHANGELOG rows, edit EXECTYPE, or release locks via SQL to hide errors. Those actions can destroy evidence or cause Liquibase to re-run dangerous changes.

## 24. Lab Exercise: Tracking a Slow Changeset and a Failed Changeset

Use PostgreSQL Testcontainers or an isolated lab database. Never test on production.

### Part A — Tracking Execution Time

1. Create a changelog with one changeset creating a table and one changeset creating an index.
2. Run Liquibase update with timestamped logging.
3. Record the run duration and per-changeset duration if instrumentation supports it.
4. Query DATABASECHANGELOG to verify recording order and timestamps.
5. Query DATABASECHANGELOGLOCK after the run finishes.
6. Compare duration between the initial run and a run with no pending changesets.

### Part B — Simulating a Data-Induced Changeset Failure

1. Create a table containing duplicate rows.
2. Write a changeset adding a unique constraint.
3. Run update and observe the failure.
4. Check whether the changeset was recorded in DATABASECHANGELOG.
5. Check whether the constraint partially exists.
6. Query the violating row groups.
7. Fix the fixture or design a data-cleanup step.
8. Retry after verifying the database state.

### Part C — Simulating Lock Wait

1. Open a lab transaction holding a lock on the target table.
2. Start a DDL changeset from Liquibase.
3. Observe logs, DATABASECHANGELOGLOCK, and DBMS sessions.
4. Distinguish Liquibase lock wait time from DBMS lock wait time.
5. Finish the lab transaction as planned.
6. Confirm the migration either proceeds or fails per the configured timeout.
7. Inspect locks and history afterward.

### Part D — Creating an Operational Report

Summarize target, release, duration, last changeset, failed changeset, lock state, DBMS error, and post-check result. Record only what was directly observed.

Completion criteria: the learner can distinguish run failure from changeset history, identify which layer a migration is waiting on, inspect partial state, and choose a recovery strategy based on evidence.

## 25. Production Migration Monitoring Checklist

| Question | Required Evidence |
|---|---|
| Does the run have a clear ID and target identity? | Logs/pipeline metadata |
| Are artifact and Liquibase/DBMS versions recorded? | Release manifest |
| Are start/end timestamps and duration captured? | Timestamps and pipeline result |
| Is lock-wait separated from SQL execution? | Logs and DATABASECHANGELOGLOCK/DBMS sessions |
| Can the last completed changeset be identified? | DATABASECHANGELOG and logs |
| Does the failed changeset have clear ID/author/path? | Exception and changelog |
| Is SQL state/root cause preserved? | Scrubbed logs |
| Is schema/data state checked after an error? | SQL assertions/catalog |
| Are transaction behavior and partial commits checked? | DBMS behavior, runInTransaction, sessions |
| Is there a bounded retry policy? | Pipeline policy and runbook |
| Is there a rollback/forward-fix/restore plan? | Reviewed plan |
| Are post-checks executed after update? | Schema/data/application assertions |
| Is there an isolated report per target? | Unoverwritten result artifact |
| Are duration/lock/failure alerts configured? | Baseline-driven thresholds |
| Do logs/metrics protect secrets and PII? | Redaction rules and access control |

**Final principle:** effective Liquibase monitoring requires combining run duration, changeset progress, DATABASECHANGELOG history, DATABASECHANGELOGLOCK status, logs, and DBMS activity. When a changeset fails, identify the exact target and root cause, check whether changes were partially committed, and only then decide to retry, roll back, or forward-fix. A report containing the run ID, duration, last changeset, root error, and post-check helps operations teams recover safely and improve the reliability of future deployments.
