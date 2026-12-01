# Safety Conditions Before Using release-locks

## 1. Why Is a Safe Procedure Needed to Release a Liquibase Lock?

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners master managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In operations, multiple applications or pipelines can launch Liquibase against the same database. Liquibase uses a lock table to coordinate them and prevent multiple processes from modifying changelog history simultaneously.

When a process stops abnormally, loses connectivity, or its host shuts down, the lock state may remain recorded in the database. Subsequent runs may then report waiting for the changelog lock. The `release-locks` command is used to clear the leftover lock state in the `DATABASECHANGELOGLOCK` table.

However, **an existing lock does not by itself prove the owning process is dead**. A migration can run long due to DDL, DBMS locks, backfills, or large transactions. If you release the lock while the old process is still active, another Liquibase process can start at the same time. The consequences can include competing DDL, changeset errors, inconsistent history updates, or unintended data modifications.

Therefore, the single most important condition before using `release-locks` is proving that **no Liquibase operation is still running against that exact database and lock table**. You must accurately verify the target, owner, process status, database state, and post-unlock verification plan.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `DATABASECHANGELOGLOCK` and why Liquibase needs locking.
2. Distinguish a lock held by an active process from a lock abandoned after an incident.
3. Inspect lock details with `list-locks` and correlate them with processes, pipelines, and DBMS sessions.
4. Verify the exact database, catalog, schema, and lock table name before releasing.
5. Identify mandatory preconditions that must hold before running `release-locks`.
6. Execute a lock release through a controlled workflow and verify the result.
7. Inspect changeset and schema state after an incident, avoiding blind retries.
8. Design runbooks, privilege separation, and quality gates for Spring Boot/CI/CD.

**Principle:** `release-locks` only clears Liquibase's lock status. It does not stop running processes, roll back committed SQL, fix broken changesets, or restore data.

## 2. What Does the Liquibase Lock Protect?

When Liquibase performs an operation requiring coordination, it uses the `DATABASECHANGELOGLOCK` table in the target database. The default table typically has one row representing the lock, with columns such as:

| Column | Meaning |
|---|---|
| `ID` | Lock row identifier |
| `LOCKED` | Whether the lock is currently held |
| `LOCKGRANTED` | Timestamp when the lock was granted |
| `LOCKEDBY` | Host/process details recorded as the owner |

Actual column names and structure must be confirmed against your project's Liquibase version/configuration. Never modify the table structure manually.

### 2.1. Why Is a Lock Necessary?

Suppose two processes both run `update` against the same database:

- Process A reads changeset history and begins deploying.
- Process B reads history around the same time.
- Without coordination, both may decide a changeset has not run and execute it concurrently.
- DDL statements may collide; one process may see objects already existing or write history while the other is still altering the schema.

The lock enables Liquibase to serialize operations sharing the same lock table. It is a coordination mechanism at the Liquibase/database level—not a row-level business lock and not a replacement for DBMS transactions/locks.

### 2.2. The Lock Does Not Protect Every Path Modifying the Database

`DATABASECHANGELOGLOCK` does not prevent:

- A DBA running manual SQL.
- An application writing business data.
- Another migration tool that does not share the same lock table.
- A Liquibase process pointing to a different database or lock table.
- An external script altering the schema.
- A system using a separate lock table or different configuration.

Thus, seeing the lock released does not mean the database is shielded from all concurrent changes. The team still needs one migration owner and a clear release process.

## 3. Understanding the release-locks Command Correctly

The `release-locks` command instructs Liquibase to release the lock state in the changelog lock table of the database currently targeted by the connection configuration.

Example CLI command:

```bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username="migration_user" \
  list-locks
```

After verifying the lock is truly abandoned:

```bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username="migration_user" \
  release-locks
```

This is a PostgreSQL example; the URL, driver, credential source, and configuration parameters must match your environment. Never put real passwords in shell history, committed scripts, or CI logs. Use a secret manager, protected configuration files, or platform credential injection.

### 3.1. list-locks and release-locks Serve Different Roles

| Command | Purpose | Modifies Lock? |
|---|---|---|
| `list-locks` | Displays currently recorded lock information | No, this is an inspection step |
| `release-locks` | Clears lock status in the lock table | Yes |

Running `list-locks` successfully only shows that Liquibase could read the lock state at that moment. It does not prove whether the process listed in `LOCKEDBY` is alive or dead. You must cross-check with the deployment platform, logs, and database sessions.

### 3.2. The Command Is Not a Process Kill Switch

`release-locks` sends no stop signal to a JVM, container, pod, CLI process, or pipeline owner. If the old process is still running, it can keep executing SQL after the lock is cleared. Meanwhile, a new process can acquire the lock and start another operation, creating two competing activities.

Never use `release-locks` as a generic timeout handler or to "force" a migration forward without understanding what the active process is doing.

## 4. Distinguishing an Active Lock from an Abandoned Lock

A lock can remain valid even when held for a long time. DDL waiting on a DBMS lock, a changeset processing a huge table, or slow networking can make an operation last longer than anticipated.

### 4.1. Signs the Lock May Still Be Active

- The migration pipeline is in a running state.
- The container/pod owning the job is still alive.
- Logs continue showing progress or heartbeats.
- The DBMS still has a session matching the Liquibase user/application.
- The session is executing SQL, waiting on a lock, or inside a transaction.
- Lock duration aligns with expected execution time.
- Operators confirm an intentional operation is still underway.

In these cases, **do not release the lock**. Investigate why the operation is taking long and let the owner handle it per the runbook.

### 4.2. Signs the Lock May Be Stale

- The pipeline/job ended abnormally or was canceled.
- The pod/container/host owning the operation was terminated.
- No matching Liquibase process remains.
- The DBMS has no remaining session/transaction from that operation.
- Logs show the process was killed, host lost power, or connection closed.
- The lock remains marked held despite no active owner.
- The team confirmed no retry job, scheduled task, or other deployment is about to run.

No single sign is sufficient in every environment. For example, a pipeline UI may show timed out while the worker process is still running; a pod may be replaced while an old connection pool/session lingers. Combine multiple sources of evidence.

### 4.3. An Old Lock Timestamp Is Not Sole Proof

`LOCKGRANTED` is when the lock was granted. An old timestamp is suspicious, but it does not prove the process stopped. Never create a rule like "auto-release locks older than N minutes" without a mechanism proving the owner and operation have ended.

Compare elapsed time against migration type, data volume, DBMS lock duration, maintenance windows, and historical execution times. A changeset creating an index or migrating large datasets can naturally run far longer than a simple metadata change.

## 5. Mandatory Conditions Before Running release-locks

Before running the command, operators must satisfy the following conditions.

### 5.1. Verify the Exact Target Database

Cross-check:

- JDBC URL/host/port.
- Database or service name.
- Catalog and schema.
- Environment: local, test, staging, or production.
- Liquibase user and connection privileges.
- Liquibase configuration files, environment variables, and command-line overrides.
- Lock table name/schema if customized by the project.

A `release-locks` command pointed at the wrong database can clear a lock in another environment while leaving the problematic lock untouched. Pay special attention to Spring Boot profiles and external configuration outside the JAR that may override the URL.

### 5.2. Verify the Exact Lock Table

Liquibase defaults to `DATABASECHANGELOGLOCK`, but projects can customize the name or schema of history/lock tables. Verify the runtime configuration used by the failing process.

If `list-locks` reports no lock while the application still reports waiting for a lock, possible reasons include:

- The CLI and application point to different databases.
- Schemas/catalogs differ.
- One process uses a custom lock table name.
- Profiles or properties differ.
- The actual error is not a stale lock.

Do not run `release-locks` against a similar-looking configuration just because the database name sounds familiar.

### 5.3. Verify No Liquibase Operation Remains Active

Inspect every possible source capable of running migrations:

- Spring Boot application replicas.
- Migration jobs in Kubernetes/VM/container platforms.
- Liquibase CLI in terminals or runners.
- CI/CD pipelines and retry stages.
- Scheduled tasks, deployment hooks, or operators.
- DBA tools authorized to run Liquibase.
- Manual jobs queued or configured for automatic restart.

When multiple replicas exist, verify the state of all relevant instances, not just one pod. If jobs auto-retry, pause retry mechanisms per operational procedure before releasing.

### 5.4. Inspect DBMS Sessions and Transactions

Cross-check the lock table with database sessions. Know which sessions belong to Liquibase, which are executing DDL/DML, which are waiting on locks, and whether any transaction remains open.

If you cannot identify the session owner, the conditions for release are not met. Ask a DBA or database on-call engineer to help verify before altering the lock.

### 5.5. Have a Post-Unlock Plan

Before releasing, establish:

- Who will run the next migration?
- Which changesets and which artifact/commit will be used?
- Is inspection for partially committed SQL required?
- Are backups/restores or forward-fixes ready if needed?
- Which post-checks must pass before opening traffic?
- Who will monitor the job and decide whether to halt?

Never release a lock without an assigned owner ready to take over the next operation.

## 6. Diagnostic Workflow Before Execution

A workflow usable in a runbook:

```mermaid
flowchart TD
    A["Migration reports waiting on changelog lock"] --> B["Verify database, schema, and lock table"]
    B --> C["Run list-locks"]
    C --> D["Check pipelines, pods, CLI, and scheduled jobs"]
    D --> E["Inspect DBMS sessions/transactions"]
    E --> F{"Any Liquibase operation still active?"}
    F -- "Yes or unclear" --> G["Do not release; contact owner/DBA"]
    F -- "No" --> H["Reconcile logs and executed changesets"]
    H --> I{"Lock confirmed stale?"}
    I -- "No" --> G
    I -- "Yes" --> J["Approve conditions and executor"]
    J --> K["Run release-locks"]
    K --> L["list-locks confirms unlocked"]
    L --> M["Run single controlled migration owner"]
    M --> N["Post-verify schema, data, and history"]
```

### 6.1. Gathering Evidence

Record before acting:

- Time the error was detected and full error message.
- Output of `list-locks`.
- Lock granted timestamp and owner string.
- Pipeline/job ID, status, and trailing logs.
- List of related pods/containers/hosts.
- Related DBMS sessions/queries/transactions.
- Verified database/schema/lock table.
- On-call engineer and approver.

Never put passwords, access tokens, or personal data into tickets/runbooks. Hostname/IP details can be sensitive and should be shared according to internal access rules.

## 7. How to Inspect PostgreSQL Sessions

If the database is PostgreSQL and the operator has privileges to read activity statistics, sessions can be inspected via `pg_stat_activity`. Example query checking sessions by user/application:

```sql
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
    state_change,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
```

Interpret carefully:

- `active` may currently be executing a statement.
- `idle in transaction` indicates a transaction remains open even though the session is not actively running a query at the moment of observation.
- `wait_event_type`/`wait_event` can reveal whether a session is waiting on locks or resources.
- `query_start` and `xact_start` show activity duration, but do not by themselves determine whether a process can be safely terminated.
- `application_name` helps if the client sets it, though it is not always configured.

Privileges to read query text may be restricted. Never conclude Liquibase is absent just because no matching application name appears; drivers/clients may use default names.

### 7.1. Inspecting DBMS Locks

You can join `pg_locks` with `pg_stat_activity` to investigate lock wait/hold relationships. PostgreSQL knowledge is required, and heavy diagnostic queries should be avoided when the database is under high load.

A compact query to find sessions waiting on locks:

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.query_start,
    a.query
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.wait_event_type = 'Lock'
ORDER BY a.query_start;
```

This query is just one perspective. It does not replace checking processes in CI/CD or Kubernetes; a process may be between statements and not holding an active query continuously.

### 7.2. Other DBMSs

MySQL, MariaDB, Oracle, SQL Server, and managed database platforms have different session diagnostic views/commands. Use the documentation and monitoring privileges for your exact DBMS. Never run PostgreSQL queries on another DBMS or infer from an empty query result that no operation remains.

## 8. Executing release-locks by Procedure

Only after all conditions above are satisfied should the operator perform the release.

### 8.1. Step 1: Confirm Configuration

Use the exact same database URL, schema/catalog, user, Liquibase version, and lock table configuration as the process that acquired the lock. Check effective configuration, including profiles and environment overrides.

Never copy a URL from an old terminal or unverified documentation. Cross-check with the failed pipeline/job.

### 8.2. Step 2: Check Current State

```bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username="migration_user" \
  list-locks
```

If no lock exists, stop the release procedure and investigate why another process reported waiting. If a lock exists, continue correlating owner, age, and sessions; do not jump to conclusions from the output alone.

### 8.3. Step 3: Obtain Owner Confirmation and Approval

In production, both the migration owner and database on-call should confirm no process is still running. Where change approval workflows apply, log the ticket/incident and reason for release.

You do not need heavy approval ceremonies for every local environment, yet the core technical checks remain mandatory: right database, no active process, and post-verification.

### 8.4. Step 4: Run release-locks Once

```bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username="migration_user" \
  release-locks
```

Do not re-run in a tight loop if the command errors. Read connection/permission/schema errors, verify lock state, and investigate the cause. If the tool cannot release the lock, escalate to a DBA per runbook; never casually `UPDATE` the lock table with ad-hoc SQL.

### 8.5. Step 5: Verify the Lock Is Cleared

```bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username="migration_user" \
  list-locks
```

The output must confirm no lock remains held in the lock table checked by the command. At the same time, verify no old process auto-restarted and no automatic retry is about to launch.

If the lock still appears, do not run further migrations. Check configuration, permissions, lock table name, and command errors; contact a DBA if needed.

## 9. What release-locks Does NOT Do

| Action | Does `release-locks` do it? | What to do if needed |
|---|---|---|
| Mark the lock as no longer held | Yes | Verify with `list-locks` |
| Stop old JVM/container/pod | No | Stop owner via orchestrator/runbook |
| Cancel running DBMS queries | No | Inspect session and decide with DBA |
| Roll back committed DDL/DML | No | Use controlled rollback/recovery |
| Fix a broken changeset | No | Analyze failure, create compensating changeset when appropriate |
| Mark changeset as run | No | Use proper history actions only after verification |
| Restore lost data | No | Backup/PITR/archive/audit |
| Validate checksums | No | Run separate history validation workflow |
| Release application row locks | No | Investigate DBMS/application locks |

### 9.1. Do Not Confuse with Rollback

Liquibase rollback is a separate operation that executes reversal logic for changesets within the requested scope. `release-locks` does not invoke rollback and has no knowledge of what data might need recovery.

### 9.2. Do Not Confuse with clear-checksums

`clear-checksums` clears stored checksums in Liquibase's history mechanism so they are recomputed on the appropriate next update. It does not release locks and does not fix a partially applied migration. Never use it to resolve lock errors.

### 9.3. Do Not Confuse with changelog-sync

`changelog-sync` marks selected changesets as processed without executing their change SQL like `update`. It is a risky history manipulation operation; never use it to skip failed changesets or "sync" locks.

## 10. After Releasing: Inspect Database State

An unlocked lock table only allows the next Liquibase operation to acquire the lock. It does not prove the database is in a consistent state.

### 10.1. Inspect Changeset History

Inspect `DATABASECHANGELOG` on the exact database/schema. Columns commonly checked include ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, and MD5SUM; exact names/structures may vary by version.

PostgreSQL or compatible-DBMS example:

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

Identify the last recorded changeset, the failing changeset, and preceding/following changesets in the release. Never delete or edit history rows just to make the next run pass.

### 10.2. Inspect Actual Schema

Cross-check physical objects against the changeset's intent:

- Which tables/columns/indexes/constraints were created?
- Do any objects exist partially or with wrong definitions?
- Did DDL commit before the process stopped?
- Are dependent views/functions/triggers out of date?
- Was data partially updated or deleted?

Metadata inspection depends on the DBMS. Use snapshot/diff or catalog queries if needed, but never infer a valid schema from history alone.

### 10.3. Inspect Transactions and Partial Application

Liquibase typically executes changesets inside a transaction when the DBMS and operation type support it. However, not all DDL behaves transactionally in the same way. Changesets using `runInTransaction: false` or multi-statement SQL can leave partial effects upon failure.

Example:

1. The first statement creates an index and commits.
2. The next statement adds a constraint and fails.
3. The process terminates abnormally.
4. The lock remains in the table.

After releasing the lock, blindly re-running the changeset may fail because the index already exists, or produce an unexpected state. Reconcile actual SQL, existing objects, and history before choosing retry, repair, or forward-fix.

### 10.4. Inspect Data and Invariants

If the migration included DML, verify:

- Before/after row counts in the expected scope.
- NULL values, duplicates, and outliers.
- Primary-key mappings.
- Monetary totals/balances or business invariants.
- Foreign keys and inter-table relationships.
- Processed batches and checkpoints.
- Side effects in CDC, messages, caches, or reports.

Do not simply re-run the old SQL "to see if it errors." An UPDATE statement can be syntactically idempotent while overwriting source information.

## 11. Deciding Between Retry, Repair, or Forward-Fix

After releasing the lock and inspecting the database, choose an action grounded in actual state.

| Condition | Appropriate Action |
|---|---|
| No SQL executed; database remains in prior state | Can retry after confirming the cause of process termination was resolved |
| Changeset completed and history recorded it | Inspect next operation; do not re-run changeset |
| DDL partially committed; history does not reflect it fully | Isolate object and handle per DBMS/runbook; do not retry blindly |
| DML updated partially in batches | Use checkpoints, reconcile IDs, and resume under control |
| Changeset failed due to data failing precondition | Fix data/conditions per business decision, then re-run when safe |
| Deployed changeset content needs correction | Create a new changeset or forward-fix; preserve history |
| Database is inconsistent and needs recovery | Use an approved backup/PITR/restore plan |

### 11.1. Retry Only with Evidence

Before retrying, confirm:

- The old process has completely stopped.
- The lock is released.
- No other retry/job is running.
- Database and changeset state are clearly understood.
- The operation can resume safely from that state.
- Exact artifact, changelog, URL, and filters are used.

If any condition is unclear, stop and escalate to the owner/DBA. A successful re-run does not prove data was neither skipped nor double-updated.

### 11.2. Do Not Alter History to Bypass Errors

Never delete `DATABASECHANGELOG` rows, edit checksums directly, or run `changelog-sync` or `clear-checksums` solely to get past an incident error. Those actions alter how Liquibase interprets history; misused, they can send environments down divergent migration paths.

Any history repair requires analysis, a concrete plan, and approval per project governance.

## 12. Risks of Releasing a Lock Too Early

| Risk | Mechanism | Potential Consequence |
|---|---|---|
| Two Liquibase processes run concurrently | Old process still alive after release | Competing DDL/DML |
| Changeset executed twice | History unrecorded while SQL committed | Object already exists, duplicates, or errors |
| Data updated twice | Retry and old process both process rows | Incorrect numbers or repeated side effects |
| Lock re-acquired immediately | Old job/auto-retry keeps running | Owner becomes impossible to track |
| Schema diverges from history | Partially committed DDL | Subsequent changesets fail |
| Wrong database unlocked | Wrong URL/profile | Unlocks another environment |
| Custom lock table missed | Mismatched config | Actual lock remains held |
| Loss of incident evidence | Logs/sessions not captured prior to action | Difficult impact analysis |

A hasty release can turn an investigable lock-wait error into a hard-to-recover concurrency incident. Never treat exit code 0 from a command as complete proof of safety.

## 13. Organizing Operations with Spring Boot and CI/CD

### 13.1. One Migration Owner per Database Release

When Spring Boot auto-runs Liquibase across multiple replicas, locking coordinates processes sharing the lock table. Still, organizations should designate one clear migration owner per release: either selected application startup or a dedicated CI/CD job.

Never leave both application replicas and an independent migration job enabled without an explicit design. If a dedicated migration job owns changes, the runtime application can disable auto-run per policy and roll out only after the job completes.

### 13.2. Never Auto-Release Locks on Startup

A startup hook that sees a held lock and automatically calls `release-locks` is a dangerous design. It cannot know whether the previous owner is still alive and can unlock the table right in the middle of a real migration.

Never automate lock release based solely on:

- Lock age exceeding a fixed threshold.
- Previous pipeline timing out.
- One replica seeing no progress logs.
- Another app's liveness probe failing.
- A job having unknown status.

Automation should collect evidence, alert operators, and require controlled intervention. If auto-recovery is desired, proper lease/owner fencing and platform confirmation are required; checking the lock table timestamp alone is never enough.

### 13.3. Preventing Competing Retries

Pipelines need:

- A concurrency group/serialization key per target database.
- A retry policy that never launches a new job while the old job's state is unverified.
- Timeouts aligned with migration type.
- Logs capturing job ID, artifact revision, and target database.
- Post-check gates before application rollout.
- Lock-release privileges restricted to authorized operations personnel.

A CI/CD concurrency group only serializes jobs within that pipeline; it does not lock out a DBA or external CLI process. Thus, privilege controls, ownership, and database monitoring are all required.

### 13.4. Separating Privileges

- Runtime user holds only required application privileges.
- Migration user holds scoped DDL/DML privileges per policy.
- Operations user holds permission to inspect and release locks when authorized.
- Metadata/session visibility is granted separately to DBAs/monitoring roles.

Never use a default superuser account just to run `release-locks`. Use least privilege sufficient for the operation and audit the executor.

## 14. Sample Runbook for a Changelog Lock Incident

### Phase A: Detection and Containment

1. Record the lock-wait error and occurrence timestamp.
2. Identify the most recent deployment/job/CLI process that ran.
3. Verify database URL, catalog, schema, and lock table.
4. Run `list-locks` with the exact configuration.
5. Save owner, lock granted timestamp, and output.

### Phase B: Proving the Owner Has Stopped

1. Check pipeline and retry status.
2. Check pods/containers/hosts or terminal processes.
3. Verify no Liquibase operation remains running.
4. Cross-check DBMS sessions, transactions, and queries.
5. If unclear, do not release; escalate to DBA/owner.

### Phase C: Database Assessment

1. Correlate trailing logs and the active changeset.
2. Inspect `DATABASECHANGELOG`.
3. Inspect created/modified/dropped schema objects.
4. Inspect data and invariants if DML was involved.
5. Determine whether transactions could roll back or partially committed.
6. Choose retry, repair, forward-fix, or recovery.

### Phase D: Release and Resume

1. Confirm executor and approval per policy.
2. Run `release-locks` on the exact target.
3. Re-run `list-locks` to confirm unlocked status.
4. Ensure the old process cannot auto-restart.
5. Assign one migration owner to execute the next operation.
6. Monitor logs, history, schema, and data.
7. Run post-checks before opening traffic or continuing rollout.

### Phase E: Incident Closure

Document root cause, lock duration, owner process, affected changesets, release action, schema/data state, retry/repair decision, and preventive measures. If the process was killed due to timeout, tune timeouts/monitoring from evidence rather than raising timeouts indefinitely.

## 15. Pre-Execution Checklist for release-locks

### Target Identification

- [ ] Exact database, host, catalog, and schema identified.
- [ ] Exact Liquibase configuration, profile, and property overrides confirmed.
- [ ] Exact lock table name/schema confirmed.
- [ ] `list-locks` output and owner metadata saved.

### Verifying No Active Operation

- [ ] Old pipeline/job ended or confirmed stopped.
- [ ] No active Liquibase pod/container/host remains.
- [ ] No corresponding CLI process or scheduled job remains.
- [ ] Auto-retry and deployment hooks will not relaunch.
- [ ] Related DBMS sessions/transactions inspected.
- [ ] If owner is unclear, halted and escalated to DBA/owner.

### Database Assessment

- [ ] Active changeset at time of incident identified.
- [ ] `DATABASECHANGELOG` reconciled.
- [ ] Checked for partially committed DDL/DML.
- [ ] Affected schema objects and data inspected.
- [ ] Retry/repair/forward-fix/recovery decision made.
- [ ] Next migration owner designated.

### Execution and Post-Verification

- [ ] Executor has proper privileges and approval.
- [ ] `release-locks` ran against the exact target database.
- [ ] `list-locks` ran afterward and confirmed no lock remains.
- [ ] No old process self-restarted.
- [ ] Only one next Liquibase operation launched.
- [ ] Schema, data, history, and application post-checks passed.
- [ ] Incident/runbook updated.

## 16. Practice Scenario: Migration Job Timed Out

**Scenario:** A production pipeline runs a changeset creating an index and adding a constraint. After 20 minutes, CI reports a timeout. The application keeps running, but a new migration job reports waiting on the changelog lock.

### 16.1. What Cannot Be Concluded Immediately

- You cannot conclude the lock is stale just because CI timed out.
- You cannot conclude the database is unchanged because the job reported failure.
- You cannot conclude the process died because the pipeline UI no longer says running.
- You cannot conclude retrying is safe just because `list-locks` shows an old lock timestamp.

### 16.2. Investigation Steps

1. Determine whether the runner/pod of the first job is still alive.
2. Check trailing logs: was it creating the index, waiting on a lock, or moving to the next changeset?
3. Inspect PostgreSQL sessions and corresponding transactions.
4. Check `DATABASECHANGELOG` to see whether the changeset was recorded.
5. Check whether the index exists, is valid, and whether the constraint was added.
6. Determine which SQL committed and whether operations can safely continue.

### 16.3. Decisions

- If the process is still running or a session still has active work: do not release. Monitor or coordinate with owner/DBA.
- If the process stopped, no session remains, the lock is stale, and the database has been inspected: release per runbook.
- If the index was created but the changeset was not recorded: do not retry blindly. Verify index definition and DBMS state; choose repair/forward-fix per procedure.
- If the constraint was not added and data changed: verify invariants before running the next step.

### 16.4. Completion Criteria

Only resume rollout once the lock is cleared, no competing process exists, history and schema are clearly understood, constraints/indexes are in the desired state, data violates no invariants, and a single migration owner is accountable.

## 17. Anti-Patterns to Avoid

| Anti-pattern | Why It Is Dangerous | Correct Approach |
|---|---|---|
| Releasing just because lock is old | Migration may still be running | Cross-check processes, sessions, and logs |
| Releasing immediately after CI timeout | Runner may still be executing | Verify owner and retry state |
| Releasing from an app startup hook | Instance cannot know if old owner lives | Use a verified runbook |
| Releasing on a similar-looking URL | Can affect the wrong environment | Confirm target from actual job/config |
| Running release repeatedly | Masks configuration or permission errors | Stop and investigate command errors |
| Retrying immediately after release | SQL may have partially committed | Inspect history/schema/data |
| Deleting lock row with ad-hoc SQL | Bypasses Liquibase checks and auditing | Use supported commands |
| Deleting DATABASECHANGELOG | Corrupts migration history | Preserve history and repair under control |
| Using `clear-checksums` to fix locks | Command does not resolve locks | Use the right command for the right problem |
| Multiple migration owners running | Contention outside lock table | Clear serialization and ownership |
| Not checking auto-retry jobs | Lock can be re-acquired immediately | Pause retries per runbook |
| Checking only APIs, ignoring workers | Old consumers may still trigger migrations | Inventory every process |

## 18. Self-Check Questions

1. What role does `DATABASECHANGELOGLOCK` play in Liquibase?
2. Why is a long-held lock not enough proof that it is stale?
3. How do `list-locks` and `release-locks` differ in effect?
4. Why does `release-locks` not stop the process holding the lock?
5. Which components must be verified before releasing a lock in Kubernetes/CI?
6. Why must you verify the exact URL, schema, and custom lock table?
7. What should you do if a Liquibase session still exists in the DBMS?
8. Why does a pipeline timeout not prove SQL has not committed?
9. After `release-locks`, how should you inspect `DATABASECHANGELOG` and the schema?
10. Why is `clear-checksums` not a way to fix locks?
11. When can retrying a changeset cause errors or duplicate updates?
12. Who should own the next migration operation?

## 19. Key Principles to Remember

- Liquibase uses `DATABASECHANGELOGLOCK` to coordinate operations sharing the same lock table.
- `list-locks` is an observation step; `release-locks` is a state-changing operation.
- An old lock is not synonymous with a stale lock; timestamps do not replace owner verification.
- Never release while any Liquibase process, session, or transaction remains active.
- Confirm the exact database, catalog, schema, profile, URL, and custom lock table.
- Check app replicas, migration jobs, CLI, pipelines, scheduled tasks, and retries.
- `release-locks` does not kill processes, roll back SQL, fix history, or restore data.
- After an incident, inspect changesets, schema, transactions, and invariants before retrying.
- Never delete/edit `DATABASECHANGELOG` or use `clear-checksums` to bypass lock errors.
- Production requires a single migration owner, least privilege, auditing, and a runbook.
- Run only one next migration operation after the lock is cleared and database state is clear.
- Close incidents with post-verification evidence and root cause analysis.

**Conclusion:** `release-locks` is a recovery tool for Liquibase's coordination state when a lock is left behind after a verified incident. Safety depends on proving the old process stopped, targeting the exact database/lock table, understanding any SQL that may have committed, and assigning one next migration owner. After releasing, the team must still verify changeset history, schema, data, and the application; unlocking does not mean the database has been recovered.
