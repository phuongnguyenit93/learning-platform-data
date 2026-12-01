# Lock Remaining After Process Termination

Liquibase uses the **DATABASECHANGELOGLOCK** table to coordinate migration processes operating on the same database. When a process is killed, the job runner loses connectivity, or a CI agent stops abruptly, the lock row can still record a locked state even though the original process is no longer running. Subsequent Liquibase runs may then wait or fail to acquire the lock.

Handling this situation requires determining whether the lock is still held by a live process or is merely a stale state that was never released. Releasing a lock too early can allow two update processes to run concurrently and put schema/history into an uncontrolled state. Conversely, waiting indefinitely on an orphaned lock stalls pipelines and releases.

This lesson belongs to the **Troubleshooting** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson guides you through investigating a Liquibase lock left behind after process termination, distinguishing Liquibase locks from DBMS locks, verifying processes/sessions, deciding when to use **release-locks**, inspecting partial state after an incident, and establishing preventive controls to avoid recurrence.

After this lesson, you will be able to:

1. Explain the role and scope of `DATABASECHANGELOGLOCK`.
2. Read `LOCKED`, `LOCKGRANTED`, and `LOCKEDBY` to inspect lock metadata.
3. Distinguish a lingering Liquibase lock from DBMS transaction or metadata locks.
4. Investigate pipelines, processes, hosts, and database sessions before intervening.
5. Release a stale lock using the appropriate Liquibase command after verifying safety.
6. Inspect schema, data, and `DATABASECHANGELOG` when a process dies mid-changeset.
7. Restore a controlled update workflow and prevent incidents in CI/CD.

## 1. How Does DATABASECHANGELOGLOCK Work?

Liquibase uses the **DATABASECHANGELOGLOCK** table to prevent multiple Liquibase processes from executing changes against the same lock table at the same time. When a process prepares to run coordinated commands such as `update`, Liquibase acquires the lock; upon normal completion, the process releases it.

The default table typically contains these columns:

| Column | Meaning |
|---|---|
| `ID` | Lock row identifier; default configuration typically has a single row with `ID = 1` |
| `LOCKED` | Lock state, `true` when the lock is held |
| `LOCKGRANTED` | Timestamp when the lock was granted |
| `LOCKEDBY` | Host/machine or process information holding the lock, depending on version and deployment |

The table name and schema are configurable. If your project renames the table or places metadata in a separate schema, identify the exact table your Liquibase connection uses.

### 1.1. What Does the Lock Protect?

The lock prevents Liquibase processes sharing the same metadata lock table from running overlapping migrations. For example, if two pipelines invoke `update` on one database using the same `DATABASECHANGELOGLOCK`, the second process will not be allowed to execute concurrently with the process holding the lock.

This lock does not:

- Merge changelogs or resolve Git conflicts.
- Stop DBAs from running DDL directly outside Liquibase.
- Stop applications from writing data during a migration.
- Replace DBMS table locks, row locks, or metadata locks.
- Guarantee a changeset will not leave partial state after a crash.
- Verify the operator has production approval.
- Guarantee coordination between two processes using different lock tables.

**Protection scope depends on processes actually sharing the same lock table.** If two pipelines point to the same database with different metadata schema configurations, they can use two separate lock tables and fail to coordinate with each other.

### 1.2. Why Can a Lock Persist After the Process Stops?

Liquibase normally releases the lock during its clean shutdown path. If the JVM receives `kill -9`, a container is forcibly deleted, a runner loses power, or the process terminates before running cleanup, the lock row can remain `LOCKED = true`.

The database cannot infer from that metadata row alone that the client process has died. Therefore, a stale lock must be verified and intentionally released.

## 2. Recognizing Symptoms

Common signs:

- A new Liquibase pipeline waits too long to acquire the lock.
- Logs report failure to acquire the changelog lock.
- Messages indicate the lock is held by a host or process that is no longer active.
- `DATABASECHANGELOGLOCK` has `LOCKED = true` for an extended period.
- The previous job was cancelled, timed out, or lost runner connectivity.
- The previous `update` ended abnormally with no lock-release log entry.
- Multiple environments report locks even though operators believe only one job exists.

Exact messages vary by Liquibase version. Never rely solely on a single log line; inspect the metadata table and process/database state.

### 2.1. Distinguishing Three Commonly Confused States

| State | Symptom | Investigation Direction |
|---|---|---|
| Liquibase lock still actively held | `LOCKED = true` | Identify the owning job/process/session |
| DBMS session/transaction holding a lock | Query blocked, DBMS reports lock wait | Investigate DBMS sessions and transactions |
| Job died without releasing metadata | `LOCKED = true`, no matching process/session found | Verify all runners/hosts before running `release-locks` |

Multiple states can occur simultaneously. For instance, the Liquibase lock may remain `true` while a DBMS transaction also holds a metadata lock. Never resolve one layer and assume the other cleared automatically.

## 3. Gathering Information Before Intervening

First document the incident and identify the exact database:

- Environment name: dev, integration, staging, or production.
- Database/catalog and business schema.
- Schema/catalog holding `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- Liquibase version and JDBC driver.
- Root changelog and `context`/`labels` parameters.
- Pipeline run ID, job ID, and start timestamp.
- Host/runner/container that ran Liquibase.
- Last command and final log lines before the process stopped.
- Currently executing changeset if identifiable from logs.
- Lock acquisition timestamp and `LOCKEDBY` value.

Never record passwords, tokens, or connection strings containing secrets in incident logs.

### 3.1. Identifying Metadata Configuration

Inspect the configuration used by the failed job:

- Database URL.
- `liquibaseSchemaName` or corresponding metadata schema configuration.
- `liquibaseCatalogName` if the DBMS supports catalogs.
- Custom lock table name if configured by the project.
- Dedicated Liquibase datasource in Spring Boot.
- Profile, environment, and `context`/`labels`.
- Root changelog and defaults file.

If the new job uses a different metadata schema than the old job, inspecting the wrong lock table leads to wrong conclusions. Always query the exact metadata database the process actually used.

## 4. Reading DATABASECHANGELOGLOCK State

Use a read-only query to inspect the lock row:

~~~sql
SELECT
    ID,
    LOCKED,
    LOCKGRANTED,
    LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

If metadata resides in a separate schema, specify the schema using DBMS syntax, for example:

~~~sql
SELECT
    ID,
    LOCKED,
    LOCKGRANTED,
    LOCKEDBY
FROM liquibase_meta.DATABASECHANGELOGLOCK;
~~~

The second example illustrates schema qualification; actual names depend on configuration. For quoted identifiers or case-sensitive table names, use the exact syntax of your DBMS.

### 4.1. Interpreting Results

| `LOCKED` | `LOCKGRANTED` | `LOCKEDBY` | Initial Interpretation |
|---|---|---|---|
| `false` | `NULL` or empty | `NULL` or empty | No Liquibase lock currently recorded |
| `true` | Recent timestamp | Identifiable host/job | Process may still be active |
| `true` | Old timestamp | Host no longer exists | Likely a stale lock; investigate further |
| `true` | Old timestamp | Host still exists | Job may be hung or session still alive |
| Unusual value | Missing/inconsistent | Unknown | Inspect metadata, schema, and operational history |

Never use `LOCKGRANTED` age alone as the release criterion. A large migration can run for hours; an active process does not become stale merely by crossing an arbitrary time threshold.

### 4.2. LOCKEDBY Is Not Complete Proof

`LOCKEDBY` may only show a hostname/IP or environment string, not necessarily a directly queryable PID. Containers may have been replaced, hostnames reused, and runners may have lost logs.

Cross-check `LOCKEDBY` against CI jobs, container runtimes, host inventories, and database sessions. Never terminate a process based solely on a stale hostname string.

## 5. Checking the Pipeline and Process Owning the Lock

Locate the job that invoked Liquibase:

1. Look up pipeline runs around the `LOCKGRANTED` timestamp.
2. Check whether the job is running, cancelled, failed, or timed out.
3. Check whether the job had a cleanup/`finally` step.
4. Identify the runner or container that executed the command.
5. Check for retry jobs or another deployment targeting the same database.
6. Read the final logs to see whether the process stopped before, during, or after a changeset.
7. If a runner was lost, inspect host/container status via the orchestration/infrastructure platform.

A pipeline displaying `Failed` does not always prove child processes exited. Sometimes the orchestrating job times out while the Liquibase process keeps running inside a background runner or container.

### 5.1. Checking Processes on the Host

If you have host/runner administrative access, check Java/Liquibase processes and their command lines. Match process IDs, start times, working directories, and job IDs to avoid confusing unrelated processes.

On container orchestrators, inspect whether the pod/container still exists, its termination state, and logs. Never delete pods or kill active processes just to free a lock without verifying migration impact.

### 5.2. When the Process Is Gone but the Database Session Remains

A lost client connection does not always mean the DBMS terminated the session immediately. Network partitions, TCP timeouts, or connection pools can leave an active session/transaction inside the database.

Check DBMS sessions before releasing the lock. If a session is still running, handle it via an approved DBMS/DBA procedure; never assume `release-locks` will terminate that transaction.

## 6. Distinguishing Liquibase Locks from DBMS Locks

This is the most critical step before intervening.

**DATABASECHANGELOGLOCK** is a metadata lock managed by Liquibase. The DBMS also maintains its own locks:

- Row locks and table locks.
- Metadata locks.
- DDL locks.
- Transaction locks.
- Advisory locks or application locks depending on the DBMS.

For instance, a new pipeline might fail to acquire the Liquibase lock because `LOCKED = true`. In another case, the Liquibase lock is already `false`, yet an older DDL transaction still blocks `ALTER TABLE`. The two failures look different and require different remedies.

### 6.1. PostgreSQL: Checking Sessions and Wait Activity

Example query to read session details:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start;
~~~

To inspect locks and blocking chains, join `pg_locks` with `pg_stat_activity`. Adjust queries according to monitoring privileges and PostgreSQL version.

Do not expose or share queries containing sensitive data in incident reports.

### 6.2. MySQL/MariaDB

You can inspect processes/sessions via `SHOW PROCESSLIST` or views in `performance_schema`. Available views and visibility permissions depend on version and configuration.

Pay attention to metadata locks, open transactions, and implicit DDL commits. Releasing the Liquibase lock does not automatically free a lingering database session.

### 6.3. SQL Server

You can inspect sessions, requests, and locks via dynamic management views such as `sys.dm_exec_sessions`, `sys.dm_exec_requests`, and `sys.dm_tran_locks`. Ensure appropriate monitoring privileges and filter to the exact database/session.

### 6.4. Oracle

You can investigate sessions, transactions, and locks via administrative views such as `V$SESSION`, `V$TRANSACTION`, and `V$LOCK`, depending on granted privileges and version.

The queries above are only starting points. Consult documentation for your exact DBMS version and collaborate with DBAs when elevated privileges are needed.

## 7. Verifying No Other Liquibase Process Is Running

Before releasing a lock, prove no legitimate migration process is still using the same lock table.

Check:

- Running pipelines across all related projects/repositories.
- Scheduled jobs or automated deployments.
- Post-timeout retry jobs.
- Developers running Liquibase from local workstations.
- Spring Boot instances auto-running Liquibase at startup.
- Another service sharing the same database/metadata.
- Manual processes inside containers or admin hosts.
- Processes using a different datasource/config yet pointing to the same lock table.

Do not inspect only a single repository's pipeline. Two applications can share one database and one metadata table.

### 7.1. Spring Boot Can Be a Second Process Source

If multiple Spring Boot instances enable Liquibase auto-configuration, each instance can initialize Liquibase at startup. The lock table coordinates them if they share the same metadata table, yet startup retries and timeouts can make logs noisy.

Verify:

- `spring.liquibase.enabled`.
- Which datasource Liquibase uses.
- Instances/pods currently restarting.
- Deployment rollouts and autoscaling events.
- Liquibase schema/table metadata.
- Whether the project uses a standalone migration job.

If the organization moved to a dedicated migration job, ensure applications no longer run migrations unintentionally at startup.

## 8. Decision Matrix Before Releasing the Lock

Do not apply the same action to every situation.

| Evidence | Decision |
|---|---|
| Liquibase job/process still active | Do not release; monitor and handle the process per runbook |
| Job timed out, child process still alive | Verify process; stop cleanly if approved, then check DB sessions |
| Process gone, DB session still active | Investigate session/transaction first; handle at DBMS level per DBA procedure |
| No matching job, process, or session; `LOCKED` still `true` | Highly likely stale lock; safe to run `release-locks` after verifying target |
| `LOCKED = false`, yet migration still waiting | Investigate DBMS locks, connectivity, network, or other causes |
| Partial DDL/data after crash | Reconcile schema/data before re-running |
| Cannot identify owner or metadata target | Halt intervention and gather more evidence |

**Prerequisites before releasing:** all Liquibase processes capable of using the same lock table have exited or been verified stopped; no DB session/transaction needs preservation; the exact database and metadata schema are confirmed; and post-incident changeset state is understood well enough to plan next steps.

## 9. Using the release-locks Command

Liquibase provides the **release-locks** command to clear a lingering changelog lock. Command names and invocation details may differ in older versions; check `--help`/documentation for your installed Liquibase version.

Illustrative example:

~~~bash
liquibase \
  --defaults-file=liquibase.properties \
  release-locks
~~~

Or pass connection configuration using your environment's secure mechanism:

~~~bash
liquibase \
  --url=JDBC_URL \
  --username=MIGRATION_USER \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  release-locks
~~~

Uppercase strings are placeholders, not real connection values. Never put real passwords on the command line, in shell history, or in logs. Use a secret manager/protected variables and secure pipeline configuration.

### 9.1. Why Must You Use the Exact Metadata Configuration?

`release-locks` must point to the exact database and lock table currently locked. Running with a different URL or `liquibaseSchemaName` may fail to release the lock row created by the previous job.

Before running, cross-check:

- JDBC URL and database/catalog.
- `liquibaseSchemaName`/`catalogName`.
- Lock table name if customized.
- Credentials and profile.
- Target environment.
- Liquibase version.

Never assume two properties files are identical just because they share a filename; contents and environment variables may differ.

### 9.2. What Does release-locks Do and Not Do?

This command clears the Liquibase lock state in the metadata table per Liquibase's mechanism.

It does not:

- Roll back an in-flight changeset.
- Undo committed DDL.
- Restore deleted or transformed data.
- Repair `DATABASECHANGELOG` checksums.
- Terminate any DBMS sessions.
- Prove the database is in a consistent state.
- Confirm the operator has production approval.

Therefore, releasing the lock is just one step in recovery, not the completion of recovery.

## 10. Do Not Manually Update DATABASECHANGELOGLOCK Arbitrarily

You may come across SQL snippets like:

~~~sql
UPDATE DATABASECHANGELOGLOCK
SET LOCKED = FALSE,
    LOCKGRANTED = NULL,
    LOCKEDBY = NULL
WHERE ID = 1;
~~~

This illustrates metadata structure, **not a default command to run in production**.

Direct manual edits carry risks:

- Overwriting a lock held by a still-active process.
- Bypassing Liquibase's built-in checks and mechanisms.
- Updating the wrong metadata schema or database.
- Creating race conditions with waiting processes.
- Erasing information useful for investigation.
- Failing to resolve lingering transactions/sessions inside the DBMS.

Prefer `release-locks` with the matching version and configuration. If an extraordinary incident forces direct metadata manipulation, follow an approved DBA procedure, confirm zero active processes, log before/after values, and re-verify schema/history. Never automate this SQL as a pipeline timeout workaround.

## 11. Verifying State Immediately After Releasing

After `release-locks` finishes, query metadata again:

~~~sql
SELECT
    ID,
    LOCKED,
    LOCKGRANTED,
    LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

Normal expectation:

- `LOCKED = false`.
- `LOCKGRANTED` cleared or empty.
- `LOCKEDBY` cleared or empty.

If it is still `true`, do not immediately re-run `update`. Check:

- Did another process just re-acquire the lock?
- Did `release-locks` target the wrong configuration?
- Is the observed metadata table different from the one being locked?
- Did the command fail or lack sufficient privileges?
- Did an automated retry job kick in?

### 11.1. Checking list-locks If Supported by Your Version

Some Liquibase versions provide a `list-locks` command to view lock details. Verify availability in your version's help. Querying the metadata table directly remains useful for confirmation.

## 12. Investigating an Interrupted Changeset Before Retrying

This step is frequently skipped. When a process dies, you need to know where it stopped:

- Before acquiring the lock.
- After acquiring the lock, before the first changeset.
- Mid-way through executing SQL/DDL.
- After DDL completed, before writing history.
- After writing history, before releasing the lock.
- After finishing migration, but the client lost connection before receiving the response.

Each scenario leaves a different database state.

### 12.1. Inspecting Liquibase Logs

Look for:

- Last changeset ID, author, and filename.
- Last SQL/command logged.
- Changeset start/end timestamps.
- JDBC/DBMS errors.
- Transaction rollback or commit messages.
- `DATABASECHANGELOG` write confirmations.
- Lock release messages.

Logs may be incomplete if the process suffered a hard kill. When evidence is missing, inspect actual database catalogs and data.

### 12.2. Inspecting DATABASECHANGELOG

Example query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Compare the last recorded changeset against logs. Absence of a history row for a changeset does not prove it made no database changes; DDL may have committed before Liquibase wrote history depending on DBMS and transaction behavior.

## 13. Partial State and Implicit Commits

A changeset can execute multiple statements. If the process stops partway through, the outcome depends on the DBMS, DDL type, and transaction settings.

- Some DBMSs support transactional DDL across multiple statements.
- Some DDL statements trigger implicit commits.
- Some operations cannot run inside a transaction block.
- `runInTransaction=false` changes transaction boundaries.
- Custom SQL may invoke procedures or actions outside transactions.

Example changeset:

~~~yaml
- changeSet:
    id: "ORD-901-expand-order-schema"
    author: "orders-team"
    changes:
      - createTable:
          schemaName: app
          tableName: order_archive
          columns:
            - column:
                name: id
                type: bigint
      - createIndex:
          schemaName: app
          tableName: order_archive
          indexName: idx_order_archive_id
          columns:
            - column:
                name: id
~~~

If the process dies after the table is created but before the index finishes, retrying will hit `table already exists`. Never resolve this by marking the changeset as ran while the index is still missing.

### 13.1. Inspecting Actual Schema

Use the DBMS catalog to verify every object in the changeset:

- Do the tables/columns exist?
- Are data types and nullability correct?
- Does the index exist and is it valid?
- Are constraints created/validated?
- Do views/functions match their definitions?
- How far did data backfills progress?

Do not check object names alone. An object can exist with incomplete or wrong properties.

### 13.2. Inspecting Data

For DML changesets, verify:

- Number of rows updated.
- Affected key ranges.
- Before/after values if a snapshot exists.
- Whether rows were partially updated.
- Whether other jobs or applications kept writing during the incident.
- Whether execution can resume via idempotent predicates or requires reconciliation.

## 14. Choosing a Recovery Strategy After Releasing the Lock

Once you confirm the lock is released, do not immediately run `update` by default. Choose based on database state:

| Post-Incident State | Strategy |
|---|---|
| No changes from the changeset took effect | Safe to rerun after verifying target/history |
| Changeset completed and history was recorded | Check remaining pending changesets and continue |
| Partial DDL, history not recorded | Reconcile objects per DBMS; fix/restore state before retrying |
| Partial DML, history not recorded | Reconcile data; design safe continuation or data restore |
| Changeset cannot be safely reversed | Plan a forward fix or restore per runbook |
| History and schema mismatch | Halt `update`, prepare a reviewed reconciliation plan |
| State cannot be determined | Leave database untouched, gather more evidence, and escalate to DBA |

### 14.1. When Is Retrying Safe?

Retry only when:

- No stale processes/sessions remain.
- Lock is released.
- Target database and metadata schema are verified.
- Schema/data are in a state compatible with the changeset.
- `DATABASECHANGELOG` is consistent.
- Any partial-state handling plan is confirmed.
- No other pipeline is poised to run concurrent updates.

Then run `status`, `validate`, and `update-sql` per procedure before executing the real `update`.

### 14.2. When Should You Create a Forward Fix?

If a changeset already applied partial state and reversing it is unsafe, you may need a new changeset to transition the database from its actual state to the desired state. A forward fix must document the starting state, preconditions, and target outcome; never edit an already-released changeset to mask history.

## 15. Why Should MARK_RAN Not Be Used to Skip Partial State?

`MARK_RAN` marks a changeset as processed without executing its changes. It does not automatically verify that every object or piece of data from the changeset exists properly.

For example, a changeset creates a table and an index. After a crash, only the table exists. If an overly broad precondition triggers `MARK_RAN`, Liquibase records the changeset as ran even though the index is missing.

Use `MARK_RAN` only when the database state is proven equivalent to the changeset's output and the behavior is reviewed. If objects are missing or misconfigured, perform reconciliation or a forward fix.

## 16. Do Not Run clear-checksums to Fix a Stale Lock

The `clear-checksums` command manages checksums; it does not release `DATABASECHANGELOGLOCK` and does not repair partial DDL.

If you encounter both a stale lock and a checksum mismatch:

1. Handle the lock through its dedicated workflow.
2. Investigate checksums and changeset identity.
3. Compare released artifacts.
4. Inspect schema/data.
5. Create a new changeset if needed.
6. Use special checksum operations only with an approved decision.

Never run a habitual `"release-locks, clear-checksums, update"` chain. Each step has a distinct blast radius and requires separate evidence.

## 17. Step-by-Step Stale Lock Runbook

Apply the following sequence during an incident:

### Step 1 — Stop Spawning New Migration Jobs

Temporarily block pipeline retries or other deployments from automatically targeting the same database. Note any queued jobs.

### Step 2 — Identify the Exact Database and Metadata Table

Verify JDBC URL, catalog/database, Liquibase schema, and lock table name. Never act before confirming the target.

### Step 3 — Read Lock Status

Query `LOCKED`, `LOCKGRANTED`, and `LOCKEDBY`. Save results along with the query timestamp.

### Step 4 — Locate the Owning Process/Job

Inspect pipeline runs, runners, containers, hosts, and logs. Determine whether the process is still running.

### Step 5 — Inspect DBMS Sessions/Transactions

Check DBMS sessions, requests, transactions, and locks. Distinguish Liquibase sessions from other workloads.

### Step 6 — Confirm No Migration Is Still Running

Obtain evidence that the old process/job exited and no session/transaction needs preservation. If unverifiable, stop and escalate to DBA/on-call.

### Step 7 — Assess Partial State

Cross-check logs, `DATABASECHANGELOG`, catalogs, and data to determine how far the last changeset progressed.

### Step 8 — Release the Lock

Run `release-locks` using the exact connection and metadata configuration of the locked database. Record operator, timestamp, and output.

### Step 9 — Verify the Lock Is Cleared

Re-query the lock table or run `list-locks` if supported. Confirm `LOCKED = false`.

### Step 10 — Reconcile Before Running Update

If schema/history/data diverge, follow a reviewed remediation plan. If state is consistent and retrying is safe, run `status`, `validate`, `update-sql`, and then `update`.

### Step 11 — Post-Recovery Verification

Verify changeset history, schema, data, application health, and absence of abnormal processes/locks. Save the incident record.

~~~mermaid
flowchart TD
    A[Liquibase lock still present] --> B[Stop retries/new deployments]
    B --> C[Verify database and metadata table]
    C --> D[Check job/process/host]
    D --> E[Check DBMS sessions and transactions]
    E --> F{Active process or session?}
    F -->|Yes| G[Do not release; handle process/session]
    G --> D
    F -->|No| H[Check history and partial schema/data]
    H --> I[Release lock via Liquibase]
    I --> J{Is LOCKED false?}
    J -->|No| K[Check config, privileges, and new locks]
    J -->|Yes| L{Schema/history consistent?}
    L -->|No| M[Reconciliation or forward fix]
    L -->|Yes| N[Validate, status, update-sql]
    M --> N
    N --> O[Controlled update retry]
    O --> P[Verify and save audit]
~~~

## 18. Scenario Example: CI Runner Killed

**Context:** Staging pipeline runs Liquibase `update`. The runner is killed due to an infrastructure timeout. A new pipeline reports failure to acquire the lock.

Observed details:

~~~text
LOCKED       = true
LOCKGRANTED  = 2026-11-19 14:20:00
LOCKEDBY     = ci-runner-42
Previous job = cancelled
Current job  = waiting for changelog lock
~~~

Investigation steps:

1. Look up runner `ci-runner-42` and the corresponding job run.
2. Confirm the Liquibase container/process has stopped.
3. Check for retry jobs or Spring Boot instances running migrations.
4. Check DBMS sessions originating from the old runner.
5. Read logs of the last changeset.
6. Query `DATABASECHANGELOG`.
7. Inspect schema objects created or altered by the last changeset.
8. Once no active processes/sessions remain and metadata confirms a stale lock, run `release-locks`.
9. Verify `LOCKED = false`.
10. If the last changeset left partial state, reconcile before retrying.

Never run `release-locks` immediately just upon seeing a `Cancelled` job status. Child processes or DBMS sessions might still be alive.

## 19. Scenario Example: Lock Cleared but Update Still Hangs

**Context:** DBA confirms `LOCKED = false`. Liquibase `update` still blocks during `ALTER TABLE`.

Possibilities:

- Application transactions hold table locks.
- Another DDL operation is running.
- A DBMS metadata lock is blocking.
- An old session still exists even though the Liquibase lock was released.
- Connected to a different database than the one checked.

How to investigate:

1. Confirm the job's JDBC URL and database identity.
2. Inspect waiting sessions in the DBMS.
3. Identify blocker and blocked sessions.
4. Check transaction age and active queries.
5. Coordinate with the session owner before terminating anything.
6. Assess impact on applications and data.
7. Once the blocker clears, re-run per procedure.

Do not run `release-locks` again if `LOCKED` is already `false`. That command does not release DBMS table/row/metadata locks.

## 20. Scenario Example: Multiple Lock Tables for One Database

A project has two applications modifying the `app` schema. Application A stores `DATABASECHANGELOGLOCK` in schema `liquibase_a`; Application B stores its lock table in `liquibase_b`. Both run `update` against schema `app`.

Because they do not share a lock table, Liquibase's locking mechanism cannot serialize the two processes. This can result in competing DDL or changesets running on unpredictable state.

Long-term resolution:

- Define migration ownership for the database/schema.
- Standardize on a shared metadata schema/table or coordination mechanism.
- If separating metadata is intentional, enforce an external deployment mutex protecting the shared target.
- Never allow two pipelines to run DDL concurrently unchecked.
- Document clearly which service is the migration owner.

A lock table does not automatically protect a database from every Liquibase process; it only coordinates processes configured to use that exact table.

## 21. What Not to Do When Facing a Stale Lock

- Do not release a lock solely because `LOCKGRANTED` is old.
- Do not release when a job/process/session might still be running.
- Do not kill processes or terminate DB sessions without understanding their transactions.
- Do not habitually update `LOCKED` via manual SQL.
- Do not drop `DATABASECHANGELOGLOCK` or `DATABASECHANGELOG`.
- Do not run `clear-checksums` to handle locks.
- Do not use `MARK_RAN` to hide partial changesets.
- Do not retry `update` without checking schema and history.
- Do not launch multiple concurrent jobs "to see which one gets in".
- Do not assume `LOCKED = false` means zero DBMS locks remain.
- Do not record credentials or sensitive data in incident logs.

## 22. Preventing Orphaned Locks

### 22.1. Design Single-Flight Pipelines

For a single database target, only one migration job should be allowed to run at a time. Options include:

- Environment concurrency groups.
- Deployment mutexes.
- Per-database queues.
- A dedicated migration job instead of every application instance auto-updating.
- Policies disallowing parallel retries.

External coordination is especially valuable when multiple services use separate lock tables yet modify one database.

### 22.2. Manage Timeouts and Cancellation

Distinguish:

- Pipeline timeout.
- Liquibase lock wait timeout.
- JDBC socket/network timeout.
- DBMS statement timeout.
- Transaction timeout.
- Runner/container termination.

Align timeouts so pipelines do not report failure while the Liquibase process keeps running in the background. When cancelling a job, give cleanup steps a chance to run—while never relying completely on cleanup, as hard kills remain possible.

### 22.3. Log Process Metadata

Deployment logs should capture:

- Pipeline run ID.
- Job ID.
- Host/runner/container ID.
- Standardized database/environment identifier.
- Liquibase version.
- Root changelog.
- Start/end timestamps.
- Active changeset if applicable.
- Update and cleanup outcomes.

This information helps correlate `LOCKEDBY` and `LOCKGRANTED` during incidents.

### 22.4. Alert on Abnormally Long Locks

Monitor `LOCKED = true` exceeding expected operational durations and trigger alerts. Thresholds must reflect realistic migration times for each system rather than one global number for every database.

Alerts should open an incident and trigger investigation. Never auto-release locks on a TTL without verifying processes/sessions; a long migration may still be legitimately running.

## 23. Safe Spring Boot Integration

If Spring Boot enables Liquibase auto-configuration:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

Clarify:

- Which instances are allowed to run migrations.
- How many instances start concurrently.
- Whether Liquibase datasources share the same metadata table.
- Startup timeouts and shutdown grace periods.
- How evicted/restarted pods are handled.
- Whether to use a dedicated migration job versus startup migrations.
- Whether logs identify instance and deployment IDs.

In rolling-deployment systems, a dedicated migration job cleanly separates schema responsibility from application instance counts. If running at startup, ensure instances share the metadata lock and configure appropriate timeouts.

## 24. Post-Recovery Verification

After releasing the lock and resuming `update`, verify across multiple layers:

### 24.1. Liquibase Metadata

- `DATABASECHANGELOG` contains the expected changesets.
- `ID`, `AUTHOR`, and `FILENAME`/`logicalFilePath` are correct.
- `EXECTYPE` is appropriate.
- No unresolved checksum mismatches.
- No changesets outside filters ran.

### 24.2. Actual Schema

- Tables/columns/indexes/constraints match target state.
- No duplicate objects created.
- Indexes are valid per DBMS.
- Views/functions have expected definitions.
- Defaults, nullability, and data types are accurate.

### 24.3. Data and Applications

- Backfills cover full scope.
- No unintended data loss or duplication.
- Business invariants hold.
- Applications can read/write normally.
- No lingering blocked queries or abnormal replication lag.
- Pipeline finished and lock released cleanly.

### 24.4. Audit

Store:

- Incident ID.
- Previous job and retry job.
- Evidence that old processes/sessions stopped.
- Lock values before and after.
- Who ran `release-locks`.
- Timestamp and target configuration.
- Reconciliation results.
- Final changesets and artifact.
- Post-update verification results.

Never store secrets inside audit evidence.

## 25. Common Error and Resolution Reference Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `LOCKED = true` after runner killed | Cleanup did not run | Verify process/session, then run `release-locks` |
| `LOCKEDBY` points to missing host | Runner/container destroyed | Check pipeline and host inventory, not hostname alone |
| New job waits despite old job failing | Child process alive or stale lock | Check processes and DB sessions |
| `release-locks` ran yet lock stays `true` | Wrong URL/schema/table or another process re-locked | Compare config and re-query |
| `LOCKED = false` yet DDL blocked | Another DBMS lock/transaction | Investigate DBMS sessions/blockers |
| Retry fails with `table already exists` | Partial DDL commit | Inspect catalog and reconcile |
| Missing history row yet object exists | DDL committed before history or manual edit | Inspect artifact/logs/schema; never blind `MARK_RAN` |
| History recorded yet pipeline timed out | Client lost connection after DB completed | Check history/schema before retrying |
| Multiple jobs acquire separate locks | Metadata lock tables separated | Standardize lock table or use external mutex |
| Spring Boot restarts repeatedly wait on lock | Multiple instances or hung migration process | Define migration owner and startup behavior |
| Lock reappears immediately after release | Another job auto-retried or started | Pause triggers and locate the new process |
| Lock cleared yet hung session remains | Liquibase lock differs from DBMS session | Handle session/transaction separately with DBA |
| Checksum mismatch after crash | Changeset edited or different artifact | Compare release artifacts and identity |
| `MARK_RAN` left schema missing objects | Overly broad precondition | Reconcile and create a forward fix if needed |
| Lock table lacks expected row | Wrong metadata schema or custom config | Locate the exact metadata location |

## 26. Stale Lock Incident Checklist

- [ ] Halted or controlled new pipeline retries.
- [ ] Confirmed the exact database/catalog/environment.
- [ ] Confirmed the exact Liquibase metadata schema and lock table.
- [ ] Recorded `LOCKED`, `LOCKGRANTED`, and `LOCKEDBY` before intervening.
- [ ] Identified the pipeline run/job that acquired the lock.
- [ ] Verified the old process/runner/container exited.
- [ ] Checked other Liquibase jobs and Spring Boot instances.
- [ ] Checked DBMS sessions, transactions, and blockers.
- [ ] Confirmed no process/session needs preservation before releasing.
- [ ] Read logs and identified the last changeset if possible.
- [ ] Inspected `DATABASECHANGELOG`.
- [ ] Inspected schema/data for partial state.
- [ ] Ran `release-locks` with the matching version and metadata config.
- [ ] Verified `LOCKED = false` afterward.
- [ ] Reconciled partial DDL/DML if needed.
- [ ] Ran `validate`/`status`/`update-sql` before retrying per procedure.
- [ ] Ran controlled `update` and verified schema/history/data.
- [ ] Saved incident evidence and operator identity.
- [ ] Identified root cause and preventive actions.

## 27. Self-Check Questions

**1. What is the role of `DATABASECHANGELOGLOCK`?**

It coordinates Liquibase processes sharing the same lock table to avoid overlapping migration runs.

**2. Why can `LOCKED` stay `true` even after the process dies?**

The lock-release cleanup path may not run when a process is killed, a runner loses power, or connectivity drops abruptly.

**3. Is an old `LOCKGRANTED` timestamp enough to conclude a lock is stale?**

No. Migrations can run for a long time; you must verify jobs, processes, and DBMS sessions.

**4. Is `LOCKEDBY` an exact PID?**

Not necessarily. It may be a hostname/IP or environment metadata; correlate with CI and host/container records.

**5. Does `release-locks` roll back changesets?**

No. It only releases the Liquibase metadata lock; it does not undo DDL or DML.

**6. What can cause `ALTER TABLE` to wait even when `LOCKED = false`?**

DBMS table, metadata, or transaction locks held by another session.

**7. Why must you inspect `DATABASECHANGELOG` after a crash?**

To see which changesets were recorded; however, you must still inspect the schema because DDL may have partially committed prior to history recording.

**8. Should `LOCKED = false` be updated directly with SQL?**

Not arbitrarily. Prefer `release-locks`; direct updates belong strictly to approved and verified DBA exception procedures.

**9. Why can two applications fail to block each other despite targeting the same database?**

If they use different metadata lock tables, Liquibase has no shared lock to coordinate them.

**10. Should locks be auto-released when exceeding a TTL?**

No. A TTL does not prove a process died; auto-releasing can cause two migrations to run concurrently.

**11. When is it safe to retry `update`?**

After confirming no old processes/sessions remain, the lock is cleared, target is verified, schema/history/data are reconciled, and retrying is safe.

**12. What evidence should be saved after an incident?**

Job/process identity, before/after lock metadata, DBMS sessions, last changeset, artifact, release action, reconciliation notes, and verification results.

**Conclusion:** A Liquibase lock left behind after process termination must be treated as a stateful incident, not an error cleared by flipping the `LOCKED` flag. Confirm the exact metadata table, investigate pipelines/processes/DBMS sessions, assess the last changeset and partial state, and only then run `release-locks`. After unlocking, inspect schema, data, and `DATABASECHANGELOG` before retrying. Separating Liquibase locks from DBMS locks, enforcing single-flight execution per database target, and preserving audit evidence ensure safe recovery while reducing the risk of overlapping migrations in future releases.
