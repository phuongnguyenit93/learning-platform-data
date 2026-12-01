
# Using list-locks and Assessing Lock Status

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When an update command cannot proceed, a common message is that the database is currently locked by Liquibase. Operators must determine which process holds the lock, whether the lock is still valid or left behind after an incident, and whether any database sessions are actively executing or waiting.

This lesson in the **Operations** chapter explains how to use the **list-locks** command to inspect Liquibase's coordination lock status, and then evaluate evidence from pipelines, application processes, and the DBMS lock manager. The focus is on distinguishing Liquibase locks from row/table/metadata locks created by the database, identifying active, stale, or insufficient-evidence (unknown) states, and acting according to a controlled runbook. The lesson also covers per-target lock monitoring, least-privilege access, auditing, and avoiding unlocking while a migration is still active.

The lesson scope is defined by **SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE**. According to **SERVICE_NAME_DESCRIBE**, the module covers managing schema and data changes via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. What Problem Does the Liquibase Lock Solve?

When two Liquibase processes update the same database concurrently, both could read the same list of pending changesets and attempt to execute the same change simultaneously. This can cause duplicate table creation, duplicate keys, out-of-order schema changes, or inconsistent history.

Liquibase uses the **database change log lock** mechanism to coordinate processes sharing the same lock table. In standard configurations, this table is named **DATABASECHANGELOGLOCK** and resides in the database/schema managed by Liquibase.

The purpose of the lock is to ensure that only one Liquibase process has the right to perform migration work at a time within the scope of that lock table. When work finishes normally, Liquibase releases the lock so the next process can proceed.

This lock is a **migration coordination lock**. It is not an application business lock and does not replace the DBMS's own transaction, row lock, table lock, or metadata lock mechanisms.

## 2. Distinguishing DATABASECHANGELOG and DATABASECHANGELOGLOCK

These two tables are often mentioned together, yet they serve two distinct purposes:

| Table | Role | Question Answered |
|---|---|---|
| **DATABASECHANGELOG** | Records history of processed changesets | Which changesets have been recorded? |
| **DATABASECHANGELOGLOCK** | Coordinates permission to run migrations | Is any Liquibase process currently holding the migration lock? |

DATABASECHANGELOG stores details such as ID, AUTHOR, FILENAME, MD5SUM, DATEEXECUTED, ORDEREXECUTED, and EXECTYPE. DATABASECHANGELOGLOCK stores the lock state, grant timestamp, and recorded process information.

Seeing LOCKED=true does not tell you whether the last changeset succeeded or not. To check history, you must inspect DATABASECHANGELOG and cross-check with actual schema/data. To know who holds the lock, you must combine the lock table with job metadata and database sessions.

Never delete or modify DATABASECHANGELOG to resolve a lock wait. Those are two separate concerns.

## 3. Typical Structure of DATABASECHANGELOGLOCK

The default lock table typically contains a single row used as the coordination lock, with these primary columns:

| Column | Meaning |
|---|---|
| ID | Lock row identifier; default configurations typically use ID=1 |
| LOCKED | Whether the lock is currently held |
| LOCKGRANTED | Timestamp when Liquibase recorded granting the lock |
| LOCKEDBY | Host or process descriptor recorded as holding the lock |

Illustrative output example:

~~~text
ID | LOCKED | LOCKGRANTED          | LOCKEDBY
1  | true   | 2026-11-19 09:30:00  | runner-02 (10.0.0.12)
~~~

Exact values, data types, and boolean representation may vary by DBMS and Liquibase version. The table can also be renamed or placed in a dedicated schema via configuration.

A row with LOCKED=true proves that the table currently records a held lock. It **does not by itself prove** that the process is alive, dead, executing SQL, or waiting on a DBMS lock.

## 4. What Is list-locks Used For?

The **list-locks** CLI command lets you inspect Liquibase lock information on the database pointed to by the current connection configuration.

Common command:

~~~text
liquibase list-locks
~~~

The output tells operators whether Liquibase records a held lock along with any related metadata provided by that tool version. Output formatting may differ across versions or wrappers.

This command is useful when:

- Another update reports it cannot acquire the lock.
- A pipeline has waited longer than expected.
- A migration job was canceled or a runner lost connectivity.
- Multiple Spring Boot pods start simultaneously.
- A DBA needs to inspect state before deciding on recovery steps.
- A prior deployment ended abnormally and the new deployment cannot proceed.

**list-locks is an observation step, not a lock-release command.** It does not roll back SQL, terminate processes, kill DBMS sessions, or modify application data.

## 5. Running list-locks Against the Right Database

A `list-locks` command is only meaningful when connected to the exact database/schema and lock table used by the migration.

Before running it, verify:

1. Target ID and environment.
2. Host/endpoint or database alias.
3. Current database/catalog.
4. Schema containing the history and lock tables.
5. Custom DATABASECHANGELOGLOCK table name, if customized.
6. Liquibase version and connection profile.
7. Contexts/labels that do not unexpectedly change the target.

Illustrative CLI example:

~~~text
liquibase \
  --url=jdbc:postgresql://db-host:5432/customer_db \
  --username=customer_migrator \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  list-locks
~~~

Line-continuation syntax and argument passing depend on your shell/CLI. Never pass passwords directly on the command line where they can appear in process lists or logs. Use a secret manager or your environment's secure credential-injection mechanism.

If you run `list-locks` against the wrong database, it may report no locks even while the real target database remains locked. Always record the target ID in operational reports.

## 6. Where Are Lock Tables Customized?

Some projects customize the name or schema of the history and lock tables. Common Liquibase configuration properties include:

- \`databaseChangeLogTableName\`
- \`databaseChangeLogLockTableName\`
- \`liquibaseSchemaName\`
- \`defaultSchemaName\`
- Corresponding catalog/schema settings per DBMS.

Property names, configuration locations, and how they are passed can differ across the CLI, Maven/Gradle plugins, and Spring Boot. Cross-check against your exact Liquibase version and running DBMS.

If a project uses a custom lock table, `list-locks` must run with the exact same configuration. If one job uses the default lock table while another uses a custom lock table yet modifies the same objects, the two jobs will not coordinate with each other.

Never rename the lock table just to "clear" state. If Liquibase starts looking at a new table, the old history and lock may still sit in the previous location.

## 7. Procedure for Reading list-locks Output

After running the command, record:

- Target ID, environment, and database/schema.
- LOCKED or the lock status displayed by the CLI.
- LOCKGRANTED if present.
- LOCKEDBY if present.
- Liquibase version and inspection timestamp.
- Job/runner likely owning the lock.
- Most recent command run and its outcome.

Do not draw conclusions from a single field. For instance, LOCKED=true with a LOCKGRANTED timestamp several hours old might be a stale lock, or the migration might be running a long index build or waiting on an application transaction.

`list-locks` output must be cross-checked against:

1. Pipeline/job status.
2. Process or container/Pod status.
3. Active database sessions.
4. Executing SQL or wait events.
5. Changeset history and schema/data state.

If sufficiently solid evidence cannot be found, classify it as **UNKNOWN/NEEDS_INVESTIGATION**—never automatically assume it is stale.

## 8. Three Operational States: Active, Stale, and Unknown

Evidence can be classified into three categories:

| State | Signs | Decision |
|---|---|---|
| **ACTIVE** | Job/runner still running or migration DB session active | Do not release lock; monitor and diagnose progress |
| **STALE** | Job ended abnormally, no executing owner/session remains, schema state inspected | May consider releasing lock via approved workflow |
| **UNKNOWN** | Missing logs, owner unidentifiable, sessions unobservable, or DB state unclear | Halt retries and continue investigating |

A lock must never be classified solely by the age of LOCKGRANTED. Elapsed time is a clue to prioritize investigation, not sufficient grounds to clear a lock.

When uncertain, keep the status as UNKNOWN and ask the DBA/on-call engineer and pipeline owner to verify. A long wait can still be a legitimate migration.

## 9. Correlating LOCKEDBY with Pipelines and Runners

LOCKEDBY may contain a hostname, IP address, or process identifier recorded by Liquibase. It helps locate the runner, though it is not necessarily a unique job identifier.

Cross-check:

- Pipeline run ID and job name.
- Commit SHA/artifact revision.
- Host or runner name.
- Kubernetes namespace, Job, and Pod.
- Container/process start time.
- Job start time and last log line timestamp.
- Cancel/timeout/retry status.
- User who triggered or approved the release.

A runner may be reused by another job; a Pod may have been replaced; a hostname alone may not pinpoint the exact process. Do not conclude ownership solely from the LOCKEDBY string without corroborating evidence.

If the pipeline reports canceled yet the database session still exists, SQL may still be executing or the connection may not have closed cleanly. Inspect the DBMS before releasing.

## 10. Cross-Checking with DATABASECHANGELOG

DATABASECHANGELOG helps determine which changesets were recorded before or during the run.

Reference query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    MD5SUM,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

You can filter to the changeset under investigation, while preserving full identity across ID, AUTHOR, and FILENAME. Do not filter by ID alone if the same ID is used in multiple files.

When a job fails, cross-check:

- The last recorded changeset.
- EXECTYPE values such as EXECUTED, MARK_RAN, or RERAN.
- The changeset logs report as currently running.
- Whether actual SQL/objects already appeared.
- Whether data was partially modified.

If SQL took effect yet the history row was not recorded, this can happen due to DBMS DDL auto-commit, a transaction not wrapping the whole operation, or connection loss at an indeterminate point. Do not retry before verifying actual state.

## 11. How Does a Liquibase Lock Differ from a DBMS Lock?

| Characteristic | Liquibase coordination lock | DBMS object/transaction lock |
|---|---|---|
| Goal | Coordinate Liquibase processes | Protect consistency during database access |
| Where observed | DATABASECHANGELOGLOCK/`list-locks` | DBMS lock manager and system views |
| Holder | Liquibase process | Any database session |
| Scope | Same Liquibase lock table | Rows, tables, metadata, pages, keys/ranges, or DBMS resources |
| Cause of wait | Another Liquibase process holds migration ownership | Another transaction/DDL/session holds a conflicting lock |
| Handling tools | Verify owner, Liquibase `release-locks` when stale | Handle blocker/transaction per DBMS rules |

You may encounter a situation where Liquibase already holds the coordination lock while its SQL is waiting on a DBMS table/metadata lock. `list-locks` will still show the Liquibase lock as held. Releasing the Liquibase lock will not make an application transaction release its DBMS lock; if the migration process is still alive, manual release can allow a second Liquibase process to run concurrently.

Therefore, you must identify **which lock layer is causing the wait** before taking action.

## 12. PostgreSQL: Finding Waiting and Blocking Sessions

PostgreSQL provides \`pg_stat_activity\` and the \`pg_blocking_pids\` function to aid investigation.

Read-only reference query:

~~~sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.query_start,
    pg_blocking_pids(a.pid) AS blocker_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
ORDER BY a.query_start;
~~~

Key items to check:

- Is the Liquibase session still connected?
- Is the state `active` or `idle in transaction`?
- Is the wait event lock-related?
- Are there any blocker PIDs?
- When did the query start?
- Do `application_name`/user match the migration job?

You can inspect granted/waiting locks:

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

Accessible views and visible details depend on privileges. Never assume every idle session is harmless: `idle in transaction` can still hold locks. Do not kill a PID just because a query runs long; verify owner, impact, and DBA procedures first.

## 13. MySQL/InnoDB: Checking Metadata Locks and Transactions

MySQL uses metadata locks (MDL) to protect object definitions while sessions use them. A long-running transaction can force `ALTER TABLE` to wait for a metadata lock even after Liquibase acquired its coordination lock.

Reference query on MySQL versions with appropriate Performance Schema instrumentation:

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

You may need to combine this with \`performance_schema.data_locks\`, \`data_lock_waits\`, processlist details, or transaction views depending on version. Instrumentation and monitoring privileges must be configured.

A `PENDING` status indicates a lock request has not yet been granted, though it is not enough to trace the full blocker chain. Identify the session holding the metadata/data lock and transaction age before intervening.

Do not assume MySQL and MariaDB share identical views, columns, or DDL behavior across all versions.

## 14. SQL Server: Viewing Lock Requests and Blocking Sessions

SQL Server provides the \`sys.dm_tran_locks\` DMV to inspect lock requests and \`sys.dm_exec_requests\` to observe active requests.

Read-only query example:

~~~sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status,
    resource_database_id
FROM sys.dm_tran_locks
WHERE resource_database_id = DB_ID();
~~~

Combine with request details:

~~~sql
SELECT
    session_id,
    status,
    command,
    wait_type,
    wait_time,
    blocking_session_id
FROM sys.dm_exec_requests
WHERE database_id = DB_ID();
~~~

Appropriate DMV permissions are required. A Sch-M (schema modification) lock or other lock request may be waiting on a session currently using the object. Check `blocking_session_id`, `wait_type`, and the actual request.

Never terminate a SQL Server session without identifying its transaction, owner, and rollback cost. `KILL`ing a session can trigger a long transaction rollback and prolong recovery time.

## 15. Evaluating Lock Age: Long Does Not Mean Stale

LOCKGRANTED shows when Liquibase recorded granting the lock. Compare the elapsed time since then against:

- Expected migration duration.
- Changeset type (DDL, index build, data backfill).
- Table size and row count.
- DBMS lock wait/statement duration.
- Most recent progress log.
- Pipeline and process status.
- Deployment durations of prior releases.

Creating an index on a large table can take much longer than adding a column. A batched backfill may run long while still making steady progress. A blocked session may emit no new logs for a long time even though the process is alive.

Configure alert thresholds based on workload and historical baselines. Alerts should trigger an investigation, not automatically invoke `release-locks`.

## 16. Common Reasons a Lock Persists

| Cause | Signs | What to Check |
|---|---|---|
| Migration running normally | Job running, DB session active | Monitor progress and duration |
| Migration waiting on DBMS lock | Job running, session wait event/blocker | Locate blocking transaction |
| Two Liquibase jobs on same target | One job holds lock, other waits | Pipeline run list and `list-locks` |
| Process killed abruptly | Job dead, table still LOCKED=true | Check sessions and partial schema |
| Runner/Pod lost connection | Pipeline timed out, session may persist | Check DB connections/processes |
| Auto-commit DDL failed partway | Schema changed, history may be absent | Compare objects and changesets |
| Mismatched history table config | Job sees different lock or misses history | Check table names/schemas per target |
| Old job still running while retry spawned new job | Multiple sessions on same target | Stop spawning runners and verify owner |

A long-held lock can result from multiple causes. Combine evidence from both Liquibase and the DBMS.

## 17. Step-by-Step Investigation Workflow

When a lock alert fires:

1. **Stop spawning new migration jobs** for the same target to avoid increasing contention.
2. **Verify the target**: environment, database, schema, and lock table.
3. Run **list-locks** using the exact connection profile.
4. Record LOCKED, LOCKGRANTED, LOCKEDBY, and the inspection timestamp.
5. Locate the pipeline/job/Pod/runner likely owning the lock.
6. Check the process and its latest logs.
7. Inspect DBMS sessions, transactions, blockers, and wait events.
8. Cross-check DATABASECHANGELOG and the active changeset.
9. Inspect schema/data to determine whether SQL executed completely, partially, or not at all.
10. Classify as ACTIVE, STALE, or UNKNOWN.
11. Choose the action per runbook and approval authority.
12. Post-verify history, schema, data, and lock state.

Never skip target verification. Running `list-locks` on the wrong database can create a false sense of safety.

## 18. ACTIVE: Migration Still Has a Valid Process

Signs of ACTIVE can include:

- Pipeline is running.
- Pod/container exists and the Liquibase process is active.
- Migration database session is connected.
- Query is actively running or waiting on a DBMS lock with an identifiable blocker.
- Logs show progress or the current statement.

In this situation:

- Do not run `release-locks`.
- Do not directly delete or update DATABASECHANGELOGLOCK.
- Do not launch another migration job against the same target.
- Determine whether the migration is executing or blocked.
- Coordinate with the session/blocker owner to wait, reschedule, or cancel per procedure.
- Monitor status after the owner finishes.

If a job must be stopped, use the pipeline's cancel/stop mechanism and understand how the driver/DBMS handles in-flight queries. After canceling, still inspect sessions and schema state before evaluating the lock.

## 19. STALE: When Can an Abandoned Lock Be Suspected?

A stale lock is a state where the lock table still shows LOCKED=true, yet the process that acquired the lock is no longer active and no valid migration work is continuing.

Required evidence:

- Pipeline run ended abnormally or is confirmed no longer running.
- No process/Pod/runner owns that job anymore.
- No migration DB session is executing or waiting to continue work.
- No canceled query remains with an unclosed session.
- Owner and DBA have inspected database state.
- Schema/data/history have been reconciled to detect partial changes.
- No other release is sharing the same lock table.

Do not rely solely on an old LOCKGRANTED or LOCKEDBY pointing to a vanished host. If session or process evidence is missing, keep the classification as UNKNOWN.

## 20. UNKNOWN: Handling Insufficient Evidence

Owner identification may fail due to expired logs, deleted runners, restricted DMV permissions, or incomplete visibility into database sessions.

When that happens:

- Do not release the lock.
- Do not delete the lock table or row.
- Do not run update/retry.
- Keep the target marked blocked.
- Ask the database owner/DBA to supply the missing evidence.
- Check audit logs, job history, connection audits, and monitoring.
- Inspect schema/data with read-only privileges.
- Document clearly what is known and what could not be verified.

A controlled pause is almost always less risky than mistakenly releasing a lock while a migration is still running.

## 21. release-locks: Administrative Action After Confirming Stale

Liquibase provides the **release-locks** command to clear the coordination lock state in the DATABASECHANGELOGLOCK table.

Common command:

~~~text
liquibase release-locks
~~~

Exact syntax and invocation must follow your Liquibase version/CLI/plugin. Run it with the verified connection profile, history schema, and target.

Consider running it only after:

1. The owner confirms the old job has ended.
2. No active Liquibase process remains.
3. No migration DB session is still executing or waiting.
4. Schema/data and DATABASECHANGELOG states have been inspected.
5. No competing new job is running.
6. An authorized approver signs off per operational policy.
7. Target, evidence, operator, and timestamp are recorded.

**release-locks does not roll back changesets and does not restore data.** It only releases the coordination lock recorded by Liquibase. If a migration applied partially, releasing the lock does not automatically return the database to its prior state.

## 22. Why Not Edit DATABASECHANGELOGLOCK Directly?

Some informal guides advise running SQL to set `LOCKED=false` or delete the lock row. That is not a safe default practice.

The example below merely illustrates an operation that must not be performed casually:

~~~sql
-- Do not run arbitrarily in a real environment:
UPDATE DATABASECHANGELOGLOCK
SET LOCKED = FALSE
WHERE ID = 1;
~~~

Direct manipulation can bypass Liquibase's checks and allow another job to acquire the lock while the previous owner is still active. If the DBMS/driver or configuration uses different data types, the statement may also be inappropriate.

Never delete row ID=1, drop the lock table, or edit DATABASECHANGELOG to mask errors. Prefer supported Liquibase commands after a stale lock is verified. Direct intervention belongs only to exceptional DBA procedures with approval, backups, evidence, and a specific recovery plan.

## 23. After release-locks, Do Not Retry Blindly

Before the next update:

1. Run `list-locks` again to confirm lock state.
2. Verify no old or new process/job holds the lock.
3. Read the target's DATABASECHANGELOG.
4. Identify the last recorded changeset.
5. Cross-check related schema objects and data.
6. Check whether DDL had implicit commits or the changeset used `runInTransaction=false`.
7. Identify any SQL that may have executed without being recorded in history.
8. Choose retry at the same revision, forward fix, or restore based on evidence.
9. Run `validate`/`status`/`updateSQL` as appropriate.
10. Execute with monitoring and post-verification.

If a table-creation changeset ran without recording history, retrying can fail with "table already exists." If a data-update changeset ran partially, retrying can affect additional rows. Remediate via a new changeset or a reviewed recovery plan—never delete history rows to force re-execution.

## 24. Retry Policies and Timeouts Do Not Replace Diagnostics

A pipeline may wait to acquire the Liquibase lock for a configured duration. Lock-wait/polling properties can vary by version. Increasing timeouts helps when a valid migration takes long; it does not solve stale locks, blockers, or target mismatches.

Distinguish between timeouts:

| Type | Meaning |
|---|---|
| Connection timeout | Failed to establish a connection |
| Liquibase lock wait | Waiting for another Liquibase process to release the coordination lock |
| DBMS lock timeout | Waiting on an object/transaction lock |
| Statement timeout | SQL statement execution or wait exceeded limit |
| Job timeout | Total pipeline time budget exceeded |

Retries should have limits and backoff. Never automatically run `release-locks` upon timeout; nor should you retry checksum mismatches, permission errors, or target mismatches as if they were transient network glitches.

## 25. Multi-Replica Spring Boot and list-locks

When Spring Boot enables Liquibase startup migrations, multiple replicas may start at the same time. Processes sharing DATABASECHANGELOGLOCK will contend for the lock:

- One process acquires the lock and runs the migration.
- Other processes wait or report inability to acquire the lock depending on configuration.
- Once the first process finishes, subsequent processes inspect history.
- Startup latency can increase and readiness probes may time out.

When alerted, use `list-locks` to inspect the target, then cross-check Pods/Deployments and DB sessions. Do not just count replicas; know which Pod is actually running Liquibase and which revision.

In multi-replica production environments, you can move to a dedicated migration Job and disable runtime auto-run in the application. That makes the job the clear owner, while the application starts only after the readiness gate. Whichever model you pick, never let both the pipeline and Spring Boot run migrations outside a single-writer policy.

## 26. Multiple Databases: list-locks Must Be Run Per Target

Each database typically has its own DATABASECHANGELOGLOCK. A lock in `customer_db` does not lock `order_db` or `billing_db`.

When investigating a multi-database release:

- Run `list-locks` separately on each target.
- Record the exact database/schema and history table used.
- Never infer that other targets are unlocked from one target's result.
- Correlate release/job IDs per database.
- Track success/failure status independently per target.
- Gate dependent consumers if a provider is still migrating or not ready.
- Never release a lock on database A to resolve an error on database B.

If multiple logical schemas reside in one physical database, verify whether they share or separate lock/history tables. Separating lock tables does not resolve conflicts if two jobs modify interdependent objects.

## 27. Privileges and Security When Inspecting Locks

`list-locks` requires a database connection and read access to the lock table and related metadata. Viewing DBMS sessions/lock manager views may require separate monitoring privileges.

Separate privileges cleanly:

- Migration account with scoped DDL/DML privileges.
- Monitoring account with read-only access to history/lock tables and required metadata.
- DBA/kill-session privileges restricted to authorized personnel.
- Secrets pulled from a secret manager, never stored in command logs.
- Logs scrubbed of passwords, tokens, private keys, or PII.
- Incident reports storing only database aliases/target IDs, never full JDBC URLs with credentials.

Do not grant superuser to everyone just to run `list-locks`. If DBMS lock views are needed, use scoped monitoring roles and retain audit logs.

## 28. Recording Lock Incidents for Traceability

A lock incident record should contain:

| Field | Content |
|---|---|
| Incident/release ID | Links incident and release |
| Target ID | Target database |
| Environment/DBMS | Environment and database engine |
| History/lock table | Schema and table names inspected |
| Liquibase version | Tool version |
| `list-locks` result | LOCKED, LOCKGRANTED, LOCKEDBY |
| Pipeline/process owner | Job, runner, Pod, or host |
| DBMS session | Session ID, state, wait/blocker if any |
| Last changeset | Related ID/author/filename and EXECTYPE |
| Classification | ACTIVE, STALE, or UNKNOWN |
| Decision | Wait, cancel, `release-locks`, retry, or forward fix |
| Approval/operator | Approver and executor |
| Post-check | Lock/history/schema/data after remediation |

Record timestamps with explicit timezones. If systems have different clocks, timestamp correlation must account for clock skew.

Do not include sensitive data in incident records. Provide enough evidence for the next on-call engineer to understand why a lock was kept or released.

## 29. Sample Runbook: Handling a "Liquibase Locked" Alert

**Phase A — Containment**

1. Receive target ID and release ID.
2. Stop spawning additional jobs for the same target.
3. Verify the database/schema and lock table.
4. Run `list-locks` using the exact connection profile.
5. Record the output and timestamp.

**Phase B — Owner Verification**

6. Look up the pipeline run and runner.
7. Inspect the process/Pod/container.
8. Inspect DBMS sessions, queries, wait events, and blockers.
9. Cross-check DATABASECHANGELOG and the running changeset.
10. Inspect schema/data if the job errored or was canceled.

**Phase C — Decision**

- If ACTIVE: do not release; monitor or coordinate with the owner/blocker.
- If verified STALE: obtain approval and run `release-locks` on the exact target.
- If UNKNOWN: keep blocked and request additional evidence.

**Phase D — Post-Verification**

11. Run `list-locks` again.
12. Cross-check DATABASECHANGELOG and schema/data.
13. Run `status`/`updateSQL` to inspect pending changesets.
14. Only retry once partial state is understood and a clear recovery plan exists.
15. Save the incident record and root cause.

This runbook is an investigative workflow; release and kill-session authority must follow organizational operating policies.

## 30. Lab Exercise: Evaluating Three Lock Scenarios

Practice on a disposable database, never in production.

### Scenario A — Active Migration

1. Start a sufficiently long Liquibase update on the test database.
2. From another terminal/job, run `list-locks` against the same target.
3. Correlate LOCKED/LOCKGRANTED/LOCKEDBY with the pipeline and DBMS session.
4. Confirm the process is alive and SQL is executing or waiting.
5. Classify as ACTIVE; do not run `release-locks`.
6. Wait for the job to finish and re-run `list-locks`.

### Scenario B — Coexisting Liquibase Lock and DBMS Lock

1. Application session A opens a transaction and holds a lock on the test table.
2. Liquibase job B runs a changeset attempting to ALTER/UPDATE that table.
3. Run `list-locks`: Liquibase may be holding the coordination lock.
4. Observe DBMS session B waiting on blocker A.
5. End transaction A in a controlled way in the lab environment.
6. Confirm migration B resumes, records history, and releases the Liquibase lock.

Takeaway: `list-locks` does not reveal DBMS blockers on its own.

### Scenario C — Controlled Stale Lock Simulation

1. Use a disposable database and record initial state.
2. Simulate an abnormal termination of the migration process using lab tooling.
3. Check whether any job/process/session remains active.
4. Read `list-locks` and cross-check schema/history.
5. Only after confirming no owner/session remains and the lock is truly stale, run `release-locks` on the lab database.
6. Verify the lock is released and inspect what state schema/data may be in.
7. Run `status`/`updateSQL` and decide how to proceed.

Do not intentionally edit DATABASECHANGELOGLOCK via SQL to simulate locks; use controlled test scenarios and appropriate Liquibase tools.

## 31. list-locks Operational Checklist

- [ ] Target, environment, database, and schema are accurately identified.
- [ ] DATABASECHANGELOGLOCK table name/schema is confirmed.
- [ ] Exact Liquibase version and connection profile are used.
- [ ] `list-locks` ran and output plus timestamp were saved.
- [ ] LOCKED, LOCKGRANTED, and LOCKEDBY were recorded if provided in output.
- [ ] Stale was not concluded solely from an old lock timestamp.
- [ ] Pipeline, runner, Pod/process, and job owner were cross-checked.
- [ ] DBMS sessions, transactions, wait events, and blockers were inspected.
- [ ] Liquibase coordination lock was distinguished from DBMS object locks.
- [ ] DATABASECHANGELOG, EXECTYPE, and last changeset were cross-checked.
- [ ] Schema/data were inspected to detect partial changes.
- [ ] If ACTIVE, `release-locks` was not run and no extra migration job was started.
- [ ] If UNKNOWN, target remained blocked while investigation continued.
- [ ] STALE was confirmed only when no related owner/process/session remained.
- [ ] `release-locks` ran only after approval and against the exact target.
- [ ] Lock table was not routinely modified via direct UPDATE/DELETE.
- [ ] After release, `list-locks` and history/schema/data post-checks ran.
- [ ] Retries are bounded and grounded in actual state.
- [ ] Monitoring, migration, and DBA privileges are properly separated.
- [ ] Incident record captures evidence, operator, approval, and post-check results.
- [ ] Runbook was tested on a disposable database.

**Remember:** \`list-locks\` shows the coordination lock state Liquibase records on the target database. It does not prove whether a process is alive or dead, nor does it show DBMS blockers. Verify the target, pipeline owner, process/Pod, DBMS sessions, and DATABASECHANGELOG before classifying as ACTIVE, STALE, or UNKNOWN. Only use \`release-locks\` once a stale lock is proven and approved; afterward, still reconcile schema/data and history before retrying. Evidence-based lock evaluation prevents two migrations from running concurrently and keeps Liquibase deployment history consistent.
