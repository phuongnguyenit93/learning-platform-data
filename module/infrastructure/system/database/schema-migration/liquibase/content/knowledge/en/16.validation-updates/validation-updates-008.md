# Reading Liquibase Command Results, Exit Codes, and Execution Logs

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and integrate with Spring Boot or CI/CD. In the **Validation and Updates** chapter, understanding **command output, exit codes, and execution logs** determines whether a migration run can be confirmed as successful, must halt a release, or requires investigating the actual database state.

**Core principle:** console output printed to screen, the process exit code, and actual database state are **three distinct signal sources**. They complement one another; never treat a single "success" message or an exit code of 0 as the sole proof that the schema and data meet business requirements.

## 1. Objectives and result-reading model

After this lesson, you will be able to:

1. Distinguish standard output, standard error, log levels, and exit codes of the Liquibase CLI.
2. Understand what `validate`, `status`, `update-sql`, `update`, and `history` actually check and perform.
3. Recognize the difference between **command succeeded**, **changeset recorded**, and **actual object/data correctness**.
4. Investigate errors such as checksum mismatches, locks, preconditions, SQL errors, connection failures, and missing privileges.
5. Build CI/CD gates that do not swallow errors and do not leak credentials or sensitive data.
6. Correlate Spring Boot application logs with Liquibase logs and history, then produce an auditable deployment record.

Three-layer model:

~~~text
Layer 1: Execution process
  Which command was called? Exit code? stdout / stderr / log?
                         |
                         v
Layer 2: Liquibase history
  Which changesets are pending, EXECUTED, RERAN, MARK_RAN?
  Checksum, timestamp, outcome, locks?
                         |
                         v
Layer 3: Database and application
  Are actual tables/columns/indexes right? Is data complete?
  Do postconditions and application smoke tests pass?
~~~

Passing one layer does not guarantee the other two pass. For example, **`validate` succeeding does not mean `update` ran**; **`update` succeeding does not mean the expected table exists in the right schema** if the runner connected to the wrong database or the changeset was filtered out.

## 2. Types of information Liquibase provides

When using the Liquibase CLI, there are at least four channels to inspect:

| Channel | Signal | How to use |
|---|---|---|
| **stdout** | Content printed to standard output | Progress messages, command results, SQL preview content depending on command and config |
| **stderr** | Content printed to standard error | Often used for error messages; having output on stderr does not always mean a fatal error |
| **Exit code** | Integer returned by the process to the shell/CI | Machine-readable signal deciding whether to proceed or stop the pipeline |
| **Log file / logging framework** | Events at INFO, WARNING, and finer levels depending on config | Investigating root causes, execution sequence, error locations, and step relationships |

Do not infer outcomes solely from whether a line appears on stdout or stderr. How logs display changes with **Liquibase version, JDBC driver, shell platform, wrapper caller, and logging configuration**. Determine status using exit codes and database evidence rather than searching only for a hardcoded string in the console.

### 2.1. What information should be collected when reading logs?

For each migration run, try to answer:

- **Target:** DBMS, host/database, catalog, application schema, schema holding Liquibase metadata tables; presented with sensitive details redacted.
- **Change source:** changelog path, artifact/version, release commit/tag.
- **Run mode:** validate, status, update-sql, update, history, or rollback; context and label filters.
- **Timing:** start/end, timezone, duration, and anomalous intervals.
- **Contents:** changeset id/author/file path, pending changes, executed, skipped, or marked-ran entries.
- **Signals:** exit code, first meaningful error, root cause, specific SQL/constraint.
- **Physical outcome:** post-migration schema/data and verified postconditions.

Never store passwords, tokens, JDBC URLs containing credentials, or full SQL payloads containing personal data in reports just to have "complete logs."

## 3. Reading exit codes accurately

For a standard CLI program:

- **0:** the process reports successful completion according to the invoked command's criteria.
- **Non-zero:** the program reports an error or unsuccessful termination; the pipeline must treat this as a signal requiring investigation.

There is no need to memorize a fixed numeric error table for Liquibase: specific meanings and codes can depend on version, command runner, or Java/JDBC exceptions. **Never assign an arbitrary numeric code to "checksum mismatch," "lock," or "permission denied" without exact documentation for the version in use.**

### 3.1. Exit code 0 does not mean "new migrations ran"

All of these scenarios can return success:

- `validate` succeeded, yet ran no migrations;
- `status` finished listing pending changesets;
- `update-sql` generated an SQL preview without deploying the expected DDL/DML;
- `update` ran and applied one or more changesets;
- `update` ran, yet **had no new changesets to apply**;
- `history` retrieved history successfully.

Therefore, examine **which command was invoked** and **how many changesets actually executed**. Never report "new schema deployed" just because `validate` exited with code 0.

### 3.2. When a command fails yet the database was partially modified

Some DBMSs auto-commit DDL or have statements that cannot run inside a transaction. With `runInTransaction: false` changesets, one SQL statement may complete before the next fails. In that case, the CLI returns an error even though the database may have been partially modified.

Safe procedure after a non-zero exit code:

1. Halt subsequent deployment steps.
2. Do not blindly auto-retry the entire job.
3. Read logs to identify the failing changeset and SQL statement.
4. Reconcile DATABASECHANGELOG with actual schema/data, accounting for DBMS transaction behavior.
5. Retry only after selecting a verified recovery or remediation plan.

**Never manually edit DATABASECHANGELOG, MD5SUM, or DATABASECHANGELOGLOCK to turn the state into "success."**

## 4. Reading exit codes in shells and pipelines

### 4.1. Bash and POSIX-compatible shells

Example when Liquibase connection settings are already configured via a secure source:

~~~bash
liquibase validate
code=$?

printf 'validate exit code: %s\n' "$code"

if [ "$code" -ne 0 ]; then
  echo "Liquibase validation failed" >&2
  exit "$code"
fi
~~~

Capture **$? immediately after the command to check**. If you run `echo`, `grep`, or another program first, `$?` holds that latest program's exit code rather than Liquibase's.

A pipeline pattern:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

`set -e` helps the script stop on many command failures; `set -u` catches undefined variables; `pipefail` ensures a pipeline reflects failures from commands mid-pipe. However, `set -e` rules have exceptions inside `if`, command substitutions, and certain shell constructs. For release-gating steps, check exit codes explicitly or run well-tested scripts.

### 4.2. Do not let tee/grep mask Liquibase failures

Dangerous example:

~~~bash
liquibase update | tee liquibase-output.log
~~~

In some shells, a pipeline's exit code defaults to **tee**'s exit code, so Liquibase can fail while the pipeline still succeeds.

In Bash:

~~~bash
set -o pipefail
liquibase update 2>&1 | tee liquibase-output.log
code=$?
exit "$code"
~~~

`2>&1` merges stderr into stdout before piping to `tee`. The log file created by this example is a **real-pipeline artifact**, not a requirement to create extra files in this lesson. In production, control read permissions and log retention because logs may contain SQL or connection details.

Likewise, do not determine success by grepping for the word "success." Log wording can change, and a failed run might still contain a "success" line from an earlier step.

### 4.3. Windows PowerShell

When invoking a native program like the Liquibase CLI from PowerShell, read `$LASTEXITCODE` immediately after the call:

~~~powershell
liquibase validate
$liquibaseCode = $LASTEXITCODE

Write-Host "Liquibase validate exit code: $liquibaseCode"

if ($liquibaseCode -ne 0) {
    exit $liquibaseCode
}
~~~

Do not confuse `$LASTEXITCODE` with `$?`: `$?` indicates success status of the last PowerShell command/expression, whereas `$LASTEXITCODE` captures the exit code of native executables. If you run another command in between, save the code first.

### 4.4. When a runner catches exceptions instead of using exit codes

If Liquibase is invoked via **Java API, Gradle/Maven plugin, or Spring Boot**, the wrapper may catch exceptions and decide the parent process exit code itself. Not every internal Liquibase failure automatically surfaces to CI as non-zero if a wrapper swallows errors or runs best-effort.

Principle: migration failures must **propagate** to the orchestrator and mark the job as failed. Never catch an exception, log a WARNING line, and let the application keep starting as if nothing happened—unless that behavior is intentionally designed, risk-assessed, and monitored.

## 5. Reading outputs of common verification commands

The examples below assume Liquibase already has appropriate URL, credentials, changelog, and environment filters. Configuration may come from CLI options, defaults files, environment variables, or application integration, but **never put real passwords into command history**.

### 5.1. validate: checking definitions and history

~~~bash
liquibase validate
~~~

Understand that:

- The command checks changelog validity and validation rules supported by Liquibase, including checksum consistency on recorded changesets.
- The command **does not execute pending changesets**.
- Exit code 0 means validation passed within its check scope; **it does not prove DBMS-specific SQL will execute**, data is valid, or schema has not drifted.
- On error, find the changeset id, author, file, config location, and the first meaningful diagnostic message.

**Illustrative** message example, not an exact output string for every version:

~~~text
[INFO] Reading changelog db/changelog/master.yaml
[INFO] Validation completed successfully
Process exit code: 0
~~~

A successful validation log must be read alongside `status`, SQL preview, and schema/data checks, never used alone to declare deployment complete.

### 5.2. status --verbose: what is still pending?

~~~bash
liquibase status --verbose
~~~

Its purpose is viewing which changesets Liquibase identifies as **undeployed under the current changelog, database, and filters**.

Two situations must be separated:

- Pending changesets exist: inspect the id/author/file path list and check whether it matches the release.
- No pending changesets: this may be right because all changes are already applied; or it may mean the runner points to the wrong database, wrong changelog, or context/label filters excluded the expected changesets.

**Having zero pending changesets is not an error on its own**, nor does it prove a new change was released. When migrations are expected yet status returns empty, check configuration and history before re-running.

### 5.3. update-sql: reviewing the plan before running

~~~bash
liquibase update-sql
~~~

This command generates the expected SQL statements for `update` under current configuration. Verify:

1. Schema/catalog and object names are accurate.
2. Expected DDL, DML, constraints, indexes, or objects are created/dropped.
3. No unapproved DROP/DELETE or destructive operations appear outside scope.
4. Changelog properties resolved properly.
5. Changeset ordering matches dependencies and preconditions.
6. DBMS-specific SQL syntax is supported by the target engine.
7. SQL statements contain no personal data, secrets, or sensitive literals.

**update-sql does not replace update.** Preview output does not confirm the SQL will succeed on real data, does not guarantee lock and transaction behavior, and does not verify postconditions.

For certain preconditions or changes depending on database state, interpret preview output in the context of current data and config; do not treat the preview script as an exact simulation of every runtime effect.

### 5.4. update: executing migrations

~~~bash
liquibase update
~~~

When running `update`, distinguish among:

- Changesets selected and prepared.
- Changesets actually executed successfully.
- Changesets previously recorded and skipped.
- Changesets marked MARK_RAN under matching rules where SQL never ran.
- `runOnChange`/`runAlways` changesets re-executed per config.
- Changes halted by validation, preconditions, locks, SQL, or connectivity.

Do not infer meaning from a "completed" or "processed" number without knowing what definition your Liquibase version uses. If your version provides an update summary, read **executed count, filtered count, already-applied count, and execution types**; cross-check against the pre-deployment pending list.

**Illustrative** log example, not a guarantee of exact format:

~~~text
[INFO] Starting update for database commerce_stage
[INFO] Running changeset: db/changelog/017-index.yaml::017-index-orders::db-team
[INFO] ChangeSet executed
[INFO] Update command completed
Process exit code: 0
~~~

A log like this is only evidence that Liquibase reported execution. Verify the actual index in the expected schema, index validity, and application postconditions.

### 5.5. history: inspecting what was recorded

~~~bash
liquibase history
~~~

`history` is useful for seeing which changesets Liquibase recorded on the current database. It is **not** an exact record of all DDL/DML that actually ran: if a changeset is MARK_RAN, its contents may not have run; if manual edits happened outside Liquibase, history does not know; if DDL failed after partially committing, actual state may diverge from history.

When investigating, combine `history` with queries against DATABASECHANGELOG and specific schema metadata.

## 6. How to read a DATABASECHANGELOG record

Liquibase maintains history in the **DATABASECHANGELOG** table (name and location may be configured differently from defaults). An illustrative SQL query on a DBMS supporting the syntax:

~~~sql
SELECT ID,
       AUTHOR,
       FILENAME,
       DATEEXECUTED,
       ORDEREXECUTED,
       EXECTYPE,
       MD5SUM,
       DEPLOYMENT_ID
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED DESC;
~~~

If the system places metadata tables in a separate schema, point the query to that schema. Columns may vary by Liquibase version or DBMS naming/casing rules; verify the real schema before embedding queries in operational tools.

| Field | Diagnostic meaning |
|---|---|
| ID | Changeset identifier |
| AUTHOR | Person/team declaring the changeset |
| FILENAME | Logical changelog path used in identity |
| DATEEXECUTED | Timestamp when Liquibase recorded execution per database mechanism |
| ORDEREXECUTED | Execution/recording order in database history |
| EXECTYPE | Recorded execution status type, e.g., EXECUTED, RERAN, MARK_RAN |
| MD5SUM | Recorded checksum used to detect changeset definition differences |
| DEPLOYMENT_ID | Value grouping changesets executed in the same deployment run per Liquibase mechanism |

### 6.1. EXECUTED, RERAN, and MARK_RAN

- **EXECUTED:** the changeset was recorded by Liquibase as executed.
- **RERAN:** a changeset with an eligible rerun mechanism executed again according to version/changelog rules.
- **MARK_RAN:** Liquibase recorded the changeset as ran under the chosen policy **without executing its corresponding business SQL**.

This is a critical distinction: **MARK_RAN does not mean the expected object was created**. If a precondition uses `onFail: MARK_RAN`, inspect why it was marked and whether the schema actually matches the target state.

Other status types may be recorded depending on version and features. Never assume a FAILED row always exists when SQL errors: a change rolled back by a transaction or failing midway may not be recorded as completed in a way easily guessed from logs.

### 6.2. Do not equate checksums with schema state

MD5SUM checks consistency of the changeset definition, **not the checksum of the entire database**. A DBA can alter a table directly after migration while the changeset's MD5SUM still matches. When logs confirm checksums match yet the application reports a missing column, inspect the schema and out-of-band changes outside Liquibase.

Never edit SQL inside an already-executed changeset for a "quick fix." Keep history immutable and add a corrective changeset, except when explicitly designed from the start to re-run (such as `runOnChange` for appropriate objects).

## 7. Reading lock state with DATABASECHANGELOGLOCK

Liquibase uses **DATABASECHANGELOGLOCK** to coordinate migrations sharing the same metadata set. When logs report inability to acquire the lock or prolonged waiting, check whether another process is running.

Read-only query example:

~~~sql
SELECT ID,
       LOCKED,
       LOCKGRANTED,
       LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

These fields normally show whether the lock is held, when it was granted, and info about the holding process. Cross-check CI logs, running processes, database connections, and any migrations auto-started by Spring Boot.

**Never delete the lock row, update LOCKED directly, or run release-locks immediately just because the lock looks old.** A live migration process may actively be altering the schema; forcing lock release can allow two processes to run concurrently.

Procedure when suspecting an orphaned lock:

1. Identify which job/instance is running and when it started.
2. Inspect DB sessions, executing DDL, and transaction state.
3. Confirm the original process genuinely terminated with no pending work.
4. Verify current database/schema, history, and retry plan.
5. Only use Liquibase-supported lock-release tooling following an approved operational procedure.
6. After releasing, re-check the lock and run `validate`/`status` before `update`.

Locking is a coordination mechanism, not a checksum repair tool or automatic recovery for incomplete DDL.

## 8. Recognizing errors via log signatures

The examples below are **symptom categories**, not fixed log strings or mandated error codes across every Liquibase release.

| Error category | Common symptoms | What to check |
|---|---|---|
| Malformed changelog structure | Parse/validation error, unrecognized change type | File, YAML/XML/SQL format, error line, Liquibase version |
| Checksum mismatch | Validation Failed, stored checksum differs from current | Changeset id/author/path, old commit, edited content, MD5SUM |
| Duplicate changeset identifier | Duplicate changeset identifier | id, author, logical path after include/file move |
| Database connection | Connection refused, timeout, authentication failed | URL, DNS, network, TLS, credentials, driver, DBMS |
| Missing privileges | Permission denied, insufficient privileges | Migration account, schema, DDL/DML/sequence grants |
| SQL error | Syntax error, object already exists, constraint violation | Generated SQL, DBMS/version, actual data, transactions |
| Precondition | Precondition failed/error | Condition, onFail/onError, data, contexts/labels |
| Lock | Waiting for changelog lock, cannot acquire lock | Running jobs, LOCKED/LOCKGRANTED/LOCKEDBY |
| No pending changesets seen | Empty status when migration is expected | Wrong database, wrong changelog, wrong filters, already in history |
| Rollback failed | Inverse SQL fails, dependencies or missing data | Rollback scope, SQL, recoverability, backups |
| Log/artifact write error | Cannot create log file or lost stdout | Filesystem permissions, redirection, disk space, runner |

### 8.1. Read errors bottom-up or top-down?

In Java stack traces, the outer wrapper may be "LiquibaseException," inside it DatabaseException, and deeper down the DBMS's JDBC error. Recommended approach:

1. Read the initial message indicating which command/changeset was running.
2. Identify the meaningful **root cause** (e.g., specific constraint, SQLSTATE, or permission).
3. Cross-check the SQL and failing object.
4. Determine whether SQL executed partially.
5. Formulate a fix plan instead of pasting the entire stack trace blindly.

Do not simply search for the last "ERROR" line at the bottom and ignore the changeset or DBMS details above it.

### 8.2. Checksum mismatch is not a connection error

If `validate` reports a checksum mismatch, the database successfully provided history for comparison. Check whether someone edited an already-deployed changeset, changed id/author/path, moved files, upgraded Liquibase versions, or altered algorithms/formatting.

**Never use `clear-checksums` as a knee-jerk reaction.** That command does not fix the schema and can destroy the signal that detects historical edits. Prefer restoring the old changeset and adding a new one; only apply checksum-acceptance mechanisms with proper evidence and approval.

### 8.3. Precondition failure: distinguishing HALT, CONTINUE, MARK_RAN

Preconditions can be configured to halt, skip per rules, or mark the changeset processed. When reading logs, identify the changeset's **onFail** and **onError** policies as well as the actual database state.

With `onFail: HALT`, the migration may have stopped intentionally to protect data. With `MARK_RAN`, the SQL may never have run. For mandatory migrations, an error-free `update` containing MARK_RAN changesets must not automatically be considered compliant; inspect the cause and postconditions.

## 9. Logging enough to investigate without leaking data

The CLI typically supports options such as log level and log file. Illustrative example when the log path is approved:

~~~bash
liquibase --log-level=INFO --log-file=liquibase-run.log validate
~~~

Notes:

- Option names/availability and log levels must be checked against your project's Liquibase version.
- INFO level is generally helpful for operations; finer detail should only be enabled during controlled troubleshooting.
- The command above needs no password directly in arguments; credentials should come from a managed secret source.
- Log files can contain paths, database names, SQL statements, or sensitive details; restrict read access, retention, and upload locations.
- When capturing CI/CD logs, mask credentials and avoid printing full INSERT/UPDATE statements containing real data.

### 9.1. Classifying log levels

| Conceptual level | Purpose | Example information |
|---|---|---|
| Severe error | Reports failures requiring halt or intervention | SQL failure, connection failure, validation failure |
| Warning | Signals requiring review | Ignored options, config anomalies, operational conditions |
| Operational info | Tracks progress | Changelog, changes being processed, completion times |
| Detail/debug | Deep investigation | Internal components, SQL, config, stack traces |

Exact level names are not identical across all loggers. Never assert a fixed set of names or JSON format without checking the exact Liquibase version and logging backend.

### 9.2. Logs are not the sole source of truth

A log file can be truncated due to a killed process, full disk, or CI timeout. Conversely, a "changeset succeeded" line can appear before a later step in the same deployment fails. Thus, logs must be reconciled against **exit code, DATABASECHANGELOG history, and actual queries**.

Never edit history records to "match the logs." If logs are missing, mark the evidence as incomplete and reconstruct state from metadata and the DBMS with verification.

## 10. Auditable deployment records

For a production run, keep at least a minimal deployment record:

~~~text
Deployment:
  Application/version: service-orders 2.x.y
  Artifact/commit: <commit-id>
  Liquibase version: <actual-version>
  DBMS/database: PostgreSQL / commerce-prod (redacted host)
  Changelog: db/changelog/master.yaml
  Context/labels: prod / <configured-labels>
  Start/end: <UTC timestamps>
  Commands: validate -> status -> update-sql -> update -> history
  Exit code of each command: <captured code>
  Planned changesets: <count and IDs>
  Executed/marked/rerun changesets: <verified details>
  Deployment ID: <if available>
  Schema/data postconditions: PASS/FAIL with evidence
  Application smoke test: PASS/FAIL
  Approver / incident reference: <reference if applicable>
~~~

This is a **record template**, not a built-in Liquibase output format. Populate it with values from actual tools and databases; never fill in numbers or conclusions without verification.

### 10.1. Why record the artifact and commit?

If a migration succeeds on staging yet hits a checksum mismatch on production, you need to know whether **the exact same changelog was packaged**. Filename alone is insufficient when the file changed across commits.

The id, author, filename, and checksum fields link history to source control. An immutable artifact lets you trace which migration shipped, which parameters ran, and any discrepancies introduced outside Liquibase.

### 10.2. Log timestamps and timezones

CI runners, JVMs, and databases may use different timezones. Store timestamps in UTC in operational records and state the timezone explicitly in local reports. Do not rely solely on log timestamps to conclude whether a changeset ran before or after another event if clocks are unsynchronized.

## 11. Real-world scenario A: update reports success yet no new changes appear

Suppose the pipeline expects changeset 021-add-index. The `update` command exits with code 0, yet the index is missing. Possibilities:

1. The pipeline pointed to a different database.
2. The root changelog used did not include the file containing the changeset.
3. Context/label or dbms filters excluded the changeset.
4. The changeset was marked MARK_RAN due to a precondition.
5. DATABASECHANGELOG recorded the changeset as executed, yet the actual schema was manually altered.
6. The index was created in a different schema than the one being inspected.
7. `update` was never actually called; the pipeline only ran `validate` or `update-sql`.

Workflow:

~~~text
Verify job actually called update?
                 |
                 v
Confirm effective DB URL + schema + changelog
                 |
                 v
status --verbose with the exact same filters
                 |
                 v
history / DATABASECHANGELOG
                 |
                 v
Inspect catalog/indexes on the exact database
                 |
                 v
Conclude: filtered, MARK_RAN, drift, wrong target,
or migration not included in artifact
~~~

**Never re-run by deleting DATABASECHANGELOG rows.** When an index is missing due to drift, create a verified corrective changeset; when filters or artifacts were wrong, fix the pipeline and review the plan before updating.

## 12. Real-world scenario B: update fails mid-batch

Suppose changeset A adds a column successfully, changeset B fails updating data, and changeset C has not run.

You cannot simply conclude "none of the migration ran." Depending on the DBMS and transactions, A may have committed and B may have partially modified state. You must:

1. Capture the non-zero exit code and halt the release.
2. Read logs to pinpoint the boundary among A/B/C.
3. Check DATABASECHANGELOG for A/B/C.
4. Inspect actual schema and data, especially committed DDL changes.
5. Check transaction behavior and the changeset's `runInTransaction`.
6. Inspect locks and active sessions.
7. Choose a verified rollback or forward-fix.
8. Retry with the appropriate artifact only once state is understood.

If B was a large SQL UPDATE, a "reset values" rollback may fail to restore pre-migration data. You need a backup or forward-fix plan; never assume an automated rerun is enough.

## 13. Real-world scenario C: locks and multiple Spring Boot instances

A Spring Boot system starts three instances simultaneously, each with Liquibase enabled. One instance's log shows it waiting for the changelog lock. This is not automatically an error; another instance may be running the migration.

Distinguish:

- **Expected wait:** one instance is running `update`; others wait via the lock mechanism.
- **Abnormal wait:** the original process died leaving metadata locked; or migration takes very long due to DBMS DDL/locks.
- **Misconfiguration:** instances use different root changelogs/metadata schemas or connect to the wrong database.

Spring Boot configuration example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
    contexts: prod
~~~

In a Java application, Liquibase failures can surface as Spring context startup exceptions, with a Liquibase wrapper message and a deeper JDBC cause. Read the **cause chain**, logs from the instance holding the lock, and DATABASECHANGELOGLOCK state.

With CI/CD, a more controllable design is often running migrations via a **dedicated job** before application rollout, and disabling automatic runtime migration if suitable for the architecture. The pipeline then checks the migration job's exit code and deploys new instances only once postconditions pass.

## 14. CI/CD: which signals should gate the pipeline?

A safe pipeline requires multiple gates:

~~~text
Approved artifact
        |
        v
Verify target DB / schema / changelog version
        |
        v
validate -> exit code 0?
        | no: STOP
        v
status --verbose -> pending matches plan?
        | no: REVIEW
        v
update-sql -> SQL matches target?
        | no: STOP
        v
Operational / destructive change approval
        |
        v
update -> exit code 0?
        | no: STOP + INVESTIGATE PARTIAL STATE
        v
history + DATABASECHANGELOG / LOCK
        |
        v
Schema/data postconditions + application smoke test
        | no: INCIDENT / FORWARD-FIX
        v
Release PASS
~~~

### 14.1. Bash example for mandatory steps

~~~bash
#!/usr/bin/env bash
set -euo pipefail

echo "Step 1: validate"
liquibase validate

echo "Step 2: inspect pending changes"
liquibase status --verbose

echo "Step 3: preview SQL"
liquibase update-sql

# Only an approved step may call update.
echo "Step 4: apply approved migration"
liquibase update

echo "Step 5: inspect history"
liquibase history

# Schema/data postconditions and smoke tests must run separately.
~~~

This snippet illustrates the flow; **it does not guarantee on its own** that a human reviewed `update-sql`, the target DB is right, or postconditions were checked. In real CI/CD, add separate gates for privileges, destructive changes, configuration, and test verification.

When running multiple commands in one job, never use patterns like `liquibase update; echo success` without checking exit codes. Never attach `always()` or `continue-on-error` to a mandatory migration and still release if it failed.

### 14.2. Using logs responsibly in CI/CD

Log **non-sensitive** details: commit, artifact, command, exit code, timestamp, changeset count, target schema, and postcheck results. For SQL details, store at a safe sensitivity level; SQL previews and debug logs can expose real data or access details.

Restrict log access permissions, retention periods, masking, and artifact download policies. Never paste raw stack traces containing sensitive details into public channels.

### 14.3. Warning on "no changes"

If deploying a new release that expects migrations yet `status`/`update` reports nothing to do, the pipeline may need to compare expected changeset IDs against history and the artifact. However, for a code-only release with no database changes, **0 changesets** is completely normal. The decision criteria must come from the release manifest/plan, not a rigid rule that "every update must have at least one changeset."

## 15. Verifying schema and data after commands

Any command reporting success must be checked against specific postconditions. For example, a migration creating an index on the `orders` table in PostgreSQL:

~~~sql
SELECT schemaname,
       tablename,
       indexname,
       indexdef
FROM pg_indexes
WHERE schemaname = 'app'
  AND tablename = 'orders'
ORDER BY indexname;
~~~

For a newly added column:

~~~sql
SELECT column_name,
       data_type,
       is_nullable
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'orders'
ORDER BY ordinal_position;
~~~

Both queries above inspect **metadata** only and do not execute migrations. For a data backfill:

~~~sql
SELECT COUNT(*) AS pending_count
FROM app.orders
WHERE new_status IS NULL;
~~~

Postcondition queries must fit real invariants and account for valid NULL cases. A count of 0 only proves that specific condition, not that the entire dataset is error-free.

If `update` created an index CONCURRENTLY, verify the index is valid, as PostgreSQL can leave an invalid index behind if the operation fails. If `update` modified large datasets, check row counts, distributions, foreign keys, and application behavior.

### 15.1. "Recorded in history" does not replace real observation

DATABASECHANGELOG reflects Liquibase history. The database can still experience schema drift from out-of-band SQL, partially failed migrations, or DBA operations. When discrepancies appear, document clearly:

- What Liquibase history records.
- What actually exists in the database.
- What the application expects.
- Which supplemental changeset or recovery plan brings all layers back into alignment.

Never manually sync history by adding/removing rows just to skip investigation.

## 16. Reading rollback logs and recovery plans

During rollback, command output and exit codes likewise reflect only **the success of the rollback procedure itself**, not a guarantee that previous data was fully restored.

You can preview rollback using supported Liquibase mechanisms, such as `rollback-sql` targeting a specific tag:

~~~bash
liquibase rollback-sql --tag=before-release
~~~

Confirm flag syntax with your CLI version. Only apply an actual rollback once you know the database has that tag, which changesets will be reverted, dependency order, transaction support, and that the rollback SQL can properly restore state.

Check:

- Which changesets were selected for rollback.
- Generated or explicitly declared inverse SQL.
- Warnings about operations that cannot be automatically reversed.
- Exit code of the rollback command.
- History and schema after rollback.
- Business data, especially DELETE/DROP operations that cannot self-restore.

A technically successful rollback can still cause data loss if an earlier change dropped a data-bearing column without a backup. When rollback is unsafe, you may need a **forward-fix changeset** and restoration from a verified snapshot.

## 17. Practice exercise: reading results across three scenarios

**Environment:** a dedicated test database with table-creation privileges and no real data. Liquibase CLI is configured to target that test database. Never use production to induce errors deliberately.

### 17.1. Scenario A – valid new change

Create a test changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-create-audit
      author: learner
      changes:
        - createTable:
            tableName: lab_audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: message
                  type: VARCHAR(255)
~~~

Then run sequentially:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

**Practice report** must include:

1. Exit code of each command.
2. How many changesets were pending before `update`.
3. Whether table-creation SQL appeared in `update-sql`.
4. After `update`, whether history contains `lab-001-create-audit`.
5. Whether `lab_audit_event` actually exists with the exact two columns.

### 17.2. Scenario B – re-running update with no changes

Without editing the changelog, invoke again:

~~~bash
liquibase status --verbose
liquibase update
liquibase history
~~~

Expected result: the already-recorded changeset does not recreate the table; `status` should show no pending changesets and `update` completes without applying new migrations. **Do not treat "no new migrations" as an error** when history and target state already match.

### 17.3. Scenario C – intentionally triggering a checksum mismatch in the lab

Strictly in the lab, change the `message` column type in changeset `lab-001` from VARCHAR(255) to VARCHAR(512) **after `lab-001` has already run**, then run:

~~~bash
liquibase validate
~~~

Record:

- Exit code and validation message.
- Affected changeset id/author/file path.
- Old and new checksums if provided in logs.
- Whether the actual database schema was modified by `validate`.
- Why this is not a valid way to widen an existing column.

Restore `lab-001` back to VARCHAR(255), then **add a new changeset** to alter the type instead of modifying history:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-create-audit
      author: learner
      changes:
        - createTable:
            tableName: lab_audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: message
                  type: VARCHAR(255)

  - changeSet:
      id: lab-002-expand-message
      author: learner
      changes:
        - modifyDataType:
            tableName: lab_audit_event
            columnName: message
            newDataType: VARCHAR(512)
~~~

Run `validate`, `status`, and `update-sql` before `update`. Support for `modifyDataType` depends on the DBMS; only proceed on the test engine once generated SQL is valid and reviewed. After `update`, verify that only `lab-002` ran and the `message` column has the new length.

### 17.4. Result recording template

| Run | Command | Actual exit code | Pending/executed changesets | Notes |
|---|---|---|---|---|
| A1 | validate | Record from shell | DB unchanged | Definition check |
| A2 | status --verbose | Record from shell | Record pending | Plan check |
| A3 | update-sql | Record from shell | Changes not executed | SQL review |
| A4 | update | Record from shell | Record executed | Schema check |
| B | 2nd update | Record from shell | Likely 0 new changesets | Must not duplicate table |
| C1 | validate after history edit | Record from shell | DB unchanged | Mismatch investigation |
| C2 | update after adding lab-002 | Record from shell | Only new changeset | Column type check |

Do not pre-fill fake exit codes as observed results. Students must collect codes from their own process runs and cross-check database metadata.

## 18. Checklist for reading command outputs before release sign-off

- [ ] Confirmed the exact command invoked: validate, status, update-sql, update, history, or rollback.
- [ ] Captured Liquibase's exit code directly without grep/tee/wrappers masking errors.
- [ ] Confirmed URL/DBMS, database, catalog/schema, and migration account match the environment.
- [ ] Confirmed root changelog, commit/artifact, and contexts/labels match the plan.
- [ ] Read pending and executed changeset counts; distinguished 0 changesets from failure.
- [ ] Inspected messages/stack traces down to root cause; did not just search for "success."
- [ ] Reconciled id, author, filename, checksum, and EXECTYPE in DATABASECHANGELOG.
- [ ] Checked MARK_RAN/RERAN if present, rather than assuming every history row ran new SQL.
- [ ] On lock contention, checked active running processes before considering release.
- [ ] On non-zero exit code, halted rollout and checked for partially applied DDL/DML.
- [ ] Reviewed update-sql and rollback SQL on the target DBMS with matching config.
- [ ] Executed postchecks on schema, indexes, constraints, data, and application.
- [ ] Kept credentials, secrets, PII, and sensitive SQL literals out of logs.
- [ ] Preserved timestamps, commit, artifact, Liquibase version, and CI/CD results for audit.
- [ ] Never edited the history table directly to legitimize a failed run.
- [ ] Concluded PASS only when **exit code, history, and postconditions** all meet release goals.

## 19. Conclusion

When operating Liquibase, reading logs means more than hunting for the words success or failure. You must understand **what a command is designed to do**, what that exact process's exit code is, which changesets were selected or recorded, and whether the real database meets postconditions. Exit code 0 is a vital technical signal yet does not replace schema, data, and application verification; a non-zero exit code can accompany partially committed changes requiring investigation.

Combining `validate`, `status --verbose`, `update-sql`, `update`, and `history` with DATABASECHANGELOG/DATABASECHANGELOGLOCK queries, SQL/transaction checks, and controlled logging pinpoints problems accurately. In Spring Boot and CI/CD, ensure migration errors propagate into job failure states, preserve auditable evidence, protect sensitive data, and proceed with deployment only when postconditions genuinely pass.
