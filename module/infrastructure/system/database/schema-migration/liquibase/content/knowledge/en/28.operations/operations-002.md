# Configuring Log Levels and Collecting Logs for Investigation

In the **Operations** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, logs serve as evidence for understanding which database Liquibase connected to, which changelog it loaded, which changesets it selected, which statements it executed, and where it stopped. When a migration fails, a brief message like "Migration failed" is not enough to identify the root cause. You need appropriate log levels, release identifiers, non-sensitive database information, active changeset details, and history state to reconstruct the timeline.

The scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** covers mastering how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson applies that scope to configuring logging and collecting logs for investigation, helping teams distinguish configuration, connection, validation, checksum, precondition, SQL, transaction, and lock failures.

Full scope of the service: Master how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. Practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The goal is not to enable DEBUG for every component in every environment. The goal is to **collect enough evidence to answer operational questions, within the required timeframe, with controlled scope and access permissions**.

## 1. What Questions Should Logs Answer?

A log set for investigating migrations should help answer:

1. Who or which job initiated the migration?
2. Which release, commit, and changelog artifact is being deployed?
3. When did it start/finish, and how long did it take?
4. Did Liquibase connect to the right DBMS, database, and schema?
5. Which master changelog and included files were loaded?
6. Which contexts, labels, dbms filters, and parameters are active?
7. Which changesets were selected, skipped, executed, or failed?
8. Did preconditions pass, fail, or error during evaluation?
9. Are there checksum errors or ID/AUTHOR/FILENAME identity errors?
10. What SQL was generated/executed, and which error came from the DBMS?
11. What state are DATABASECHANGELOG and DATABASECHANGELOGLOCK in?
12. After an incident, was the database partially modified or not?
13. Can we retry, roll back, or do we need a forward fix/restore?

Not all answers live in a single log file. You must combine application logs, Liquibase logs, database logs, pipeline output, DATABASECHANGELOG metadata, and actual schema state.

## 2. Distinguishing Log Sources

| Source | Typical Contents | Used to Investigate |
|---|---|---|
| Spring Boot application log | Startup, beans, datasource, exceptions, readiness | Why the application failed to start or become ready |
| Liquibase log | Changelog, changesets, validation, locks, updates | What Liquibase did and where it stopped |
| Migration job/CI log | Command, release, artifact, environment, exit code | Which job ran, with which config, and what the result was |
| Database server log | SQL errors, deadlocks, lock timeouts, connections, permissions | Why the engine rejected statements or hit runtime issues |
| Audit/security log | Logins, privileges, principals, audited changes | Who accessed or executed recorded actions |
| Deployment/orchestrator log | Pod/container restarts, rollouts, readiness, kill signals | Whether the migration was stopped by infrastructure or rollout order |
| DATABASECHANGELOG | Identity, timestamp, order, EXECTYPE, checksum | Which changesets Liquibase recorded |
| DATABASECHANGELOGLOCK | Lock state and lock metadata | Whether a migration runner is holding the lock |

Each source has its own lifecycle and format. Do not assume Liquibase logs contain all SQL from the database server, or that database server logs know which release artifact sent the statement.

During an incident, record common timestamps and identifiers to correlate sources. Clocks on the application host, pipeline runner, and database must be synchronized via NTP or an equivalent mechanism; if clocks drift, event ordering can be misread.

## 3. Choosing Appropriate Log Levels

The log level controls the granularity recorded. Level names and mappings may differ across logging frameworks, Spring Boot versions, Liquibase versions, and logging adapters.

| Common Level | Content | Usage |
|---|---|---|
| ERROR | Errors causing an operation to fail | Always collect |
| WARN | Abnormal or risky conditions | Collect in normal operations |
| INFO | Startup, deployment, and key outcome milestones | Suitable baseline for most environments |
| DEBUG | Internal processing details and logged configuration | Enable temporarily during investigation |
| TRACE | Very fine-grained details; can produce huge log volumes | Enable only in narrow environments/scopes when needed |

Some APIs or adapters use FINE/FINER/FINEST instead of DEBUG/TRACE. Do not convert level names mechanically. Check your actual logging backend and version.

Recommendations:
- Keep INFO or an equivalent level as the production baseline.
- Always collect ERROR/WARN and alert according to operational rules.
- Increase verbosity for Liquibase packages or migration jobs during incidents.
- Set an expiration window and an owner responsible for turning DEBUG/TRACE back off.
- Avoid enabling TRACE across the entire application during peak hours.
- Do not use log levels as a substitute for audit trails or database history.

Too little logging leaves investigations without evidence. Too much logging increases storage costs, noise, and data exposure risk. Choose levels based on the questions you need to answer.

## 4. Configuring Logging in Spring Boot

Spring Boot lets you configure log levels by logger/package. Example `application.yaml`:

~~~yaml
logging:
  level:
    root: INFO
    org.springframework: INFO
    liquibase: INFO
    liquibase.changelog: DEBUG
    liquibase.executor: DEBUG
~~~

The child loggers in this example illustrate scopes you might need to inspect. Exact logger names and emitted detail depend on the Liquibase version, logging bridge, and backend. If expected details are missing, check the actual logger names in the output or documentation for your version.

You can specify a log file:

~~~yaml
logging:
  file:
    name: logs/application.log
~~~

This path only works when the process has write permission and the environment collects files properly. In containers, writing to stdout/stderr is usually preferred so runtime agents or platform log collectors capture it; if writing to a file, configure persistent volumes, rotation, and retention explicitly.

Do not set `root=DEBUG` in production just to inspect Liquibase. Increase the narrowest possible logger, such as the Liquibase package, and only for the duration of the investigation.

### Profile-Based Configuration

You can keep defaults in `application.yaml` and increase verbosity in a diagnostics profile:

~~~yaml
# application.yaml
logging:
  level:
    root: INFO
    liquibase: INFO
~~~

~~~yaml
# application-diagnostics.yaml
logging:
  level:
    liquibase: DEBUG
    liquibase.changelog: DEBUG
    liquibase.executor: DEBUG
~~~

Only activate the diagnostics profile through an approved procedure. A profile is not a security boundary; operators must still verify whether logs might contain SQL, data values, or connection details.

If you change logging levels dynamically via Actuator or an admin platform, restrict endpoint access and audit who changed the log level, when, and for how long.

## 5. Configuring Logging for the Liquibase CLI

When running Liquibase standalone in CI/CD or a migration job, you can pass the log level and output file via CLI options supported by your version.

Example:

~~~bash
liquibase   --log-level=INFO   --log-file=liquibase-migration.log   validate
~~~

When deeper investigation is needed, you can raise the log level using your CLI version's syntax, for example:

~~~bash
liquibase   --log-level=FINE   --log-file=liquibase-diagnostics.log   update
~~~

Liquibase may use FINE/FINER/FINEST levels in some versions or adapters; verify how levels and option names are specified using `--help` or documentation for your exact version. Do not assume every CLI release accepts DEBUG the same way Spring Boot's logging framework does.

Separating logs by command or job prevents mixing `validate`, `update-sql`, and `update` into one hard-to-read file. However, keep a shared deployment/run ID to tie the parts together.

In pipelines, capture stdout/stderr along with the exit code. If the CLI supports a separate log file, collect that file as well and ensure the log collector does not lose output if the job is killed.

## 6. Recording Release and Changeset Identifiers

A useful log must tie back to the exact artifact. Record fields such as:

| Field | Example | Meaning |
|---|---|---|
| deployment_id | deploy-20261119-1842 | Identifier for one deployment run |
| release_version | 4.8.0 | Release version |
| commit_sha | a1b2c3d | Commit containing the changelog |
| artifact_digest | sha256:... | Identifies the immutable artifact |
| environment | staging | Target environment |
| dbms | PostgreSQL | Database engine |
| database_name | customer_service | Target database, if non-sensitive |
| liquibase_version | pinned version | Execution tool |
| jdbc_driver_version | pinned version | Driver |
| changelog_file | db/changelog/db.changelog-master.yaml | Entry point |
| changeset_id/author | 20261119-001/team-db | Changeset identity |
| execution_result | success/failure | Outcome |

You do not need every field on every single log line if the platform already attaches shared metadata. What matters is being able to query or correlate them.

Do not log:
- Passwords, tokens, private keys, or secrets.
- JDBC URLs with embedded user/password strings.
- Personal data or sensitive business values.
- Full request payloads when unnecessary.
- SQL literals containing sensitive data without protection policies.

Database/schema names may also be considered sensitive in some organizations; log them only in accordance with internal data classification policies.

## 7. Structured Logging and Correlation IDs

Free-form text logs are convenient for human reading but hard to query at scale. Structured logging stores discrete fields such as timestamp, level, logger, message, deployment ID, environment, and changeset ID.

Illustrative JSON example:

~~~json
{
  "timestamp": "2026-11-19T10:42:31.412Z",
  "level": "INFO",
  "service": "customer-service",
  "environment": "staging",
  "deployment_id": "deploy-20261119-1842",
  "release_version": "4.8.0",
  "component": "liquibase",
  "changeset_id": "20261119-001",
  "changeset_author": "team-db",
  "event": "changeset_completed",
  "duration_ms": 824,
  "result": "success"
}
~~~

This is an example schema for a logging pipeline; do not assume Liquibase emits this exact JSON with all fields out of the box. You may need a logging encoder, MDC, or migration orchestration layer to attach metadata.

A **Correlation ID** links logs belonging to the same deployment. You can use `deployment_id`/`run_id` from CI/CD and a trace ID for application requests.

For migrations not tied to an HTTP request, do not fabricate fake trace IDs per changeset if there is no tracing system. One stable deployment ID is usually sufficient to join CLI, database job, and deployment orchestrator logs.

If using MDC:
- Set the deployment ID before invoking the migration.
- Add the changeset ID if an appropriate hook/observer is available.
- Clear MDC in a `finally` block so values do not leak to other threads/tasks.
- Never put secrets into MDC.
- Check async executors and thread reuse.

## 8. Liquibase Events Worth Collecting

An operational log set should make these milestones identifiable:

1. Migration process starts.
2. Liquibase and DBMS versions are identified.
3. Database connection succeeds or fails.
4. Master changelog is loaded.
5. Child changelogs are included.
6. Validation starts/finishes.
7. Changesets are selected or filtered out.
8. Preconditions are evaluated.
9. Lock is acquired or waited on.
10. SQL is generated/executed.
11. Changeset completes or fails.
12. DATABASECHANGELOG is updated.
13. Migration finishes and lock is released.

Not every version or logger emits each event under the exact same name. Verify actual emitted events via a controlled test run and the corresponding documentation.

If you need more stable numbers than text logs, supplement with metrics:
- Total migration duration.
- Per-changeset duration.
- Succeeded/failed changeset counts.
- Lock-wait count.
- Retry count.
- Migration success rate by DBMS/version.

Do not use unbounded free-form values like raw SQL or unconstrained changeset names as metric labels if they can cause high cardinality. Use logs/tracing for detail and metrics for aggregation.

## 9. Collecting SQL and update-sql for Review

Before updating, you can generate the planned SQL:

~~~bash
liquibase update-sql
~~~

The `update-sql` output is evidence of the changes Liquibase plans to execute given:
- The current target database.
- The current changelog artifact.
- Context/label/dbms filters.
- Changelog parameters.
- Liquibase and driver versions.
- DATABASECHANGELOG history at generation time.

Store this output as a deployment artifact if policy permits. Attach the deployment ID, commit SHA, DBMS, and generation timestamp so you know which release the SQL belongs to.

Distinguish clearly between:
- **update-sql:** planned SQL generated ahead of execution.
- **Update execution log:** what happened as Liquibase executed.
- **Database server log:** statements the engine received and runtime errors.
- **DATABASECHANGELOG:** changeset history recorded by Liquibase.

`update-sql` does not prove statements ran successfully. Update logs also do not replace final schema evidence. If the SQL contains sensitive literals or sensitive object names, apply appropriate storage and access controls.

## 10. Do Not Confuse Logs with DATABASECHANGELOG

DATABASECHANGELOG is a history table, not a log file. It typically records ID, AUTHOR, FILENAME, DATEEXECUTED, ORDEREXECUTED, EXECTYPE, MD5SUM, and other metadata depending on the version.

Illustrative investigative query:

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
ORDER BY ORDEREXECUTED;
~~~

If the history table resides in a dedicated schema, query the configured schema.

Key questions:
- Was the failed changeset recorded or not?
- Was the changeset marked MARK_RAN or actually executed?
- Does the checksum match the artifact?
- Did FILENAME change due to moving a changelog?
- Does execution order match the release?
- Did any unexpected changeset appear?

Do not draw conclusions solely from a "Starting changeset" log line. Cross-check history rows after an incident along with the physical schema.

## 11. Collecting DATABASECHANGELOGLOCK State

Liquibase uses DATABASECHANGELOGLOCK to coordinate migration runners on the same database. When an update hangs or times out, verify the lock.

Illustrative query:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

Schema names and table structure depend on configuration and version. Check the exact table used by Liquibase.

Collect:
- Current LOCKED state.
- LOCKGRANTED.
- LOCKEDBY.
- Migration job start time.
- Corresponding host/pod/process.
- Logs of the process holding the lock.
- Process status in the orchestrator.

An active lock alone does not prove a hang. The migration may still be running or waiting on DDL. Do not force-release a lock until you verify the holder process has stopped and the database has no active migration statements running.

If releasing the lock is necessary after an incident, follow the approved DBA/Liquibase runbook and capture before/after evidence.

## 12. Logging When validate or Preconditions Fail

If `validate` or preconditions fail, collect:

- Command and arguments executed.
- Changelog file and include chain.
- ID/AUTHOR/FILENAME of the relevant changeset.
- DBMS/version and default schema.
- Context, label, and dbms filters.
- Precondition result and `onFail`/`onError` settings.
- Full exception and root cause.
- Inspected object metadata.
- DATABASECHANGELOG before/after.

Precondition example:

~~~yaml
preConditions:
  - onFail: HALT
  - tableExists:
      schemaName: app
      tableName: customer
  - not:
      - columnExists:
          schemaName: app
          tableName: customer
          columnName: display_name
~~~

When a condition fails, logs should help distinguish:
- Table does not exist.
- Table exists in a different schema.
- Column already exists due to an out-of-band change outside Liquibase.
- Account lacks permission to read metadata.
- Precondition SQL errored.
- Database is at the wrong release state.

Do not change `onFail` to `MARK_RAN` just to bypass an error. Understand the actual state before deciding to fix the schema or history.

## 13. Checksum Mismatch Logs and History Investigation

When encountering a checksum mismatch, collect:
1. Full error message and changeset ID/AUTHOR/FILENAME.
2. Current MD5SUM stored in DATABASECHANGELOG.
3. Previously deployed changelog commit/artifact.
4. Current commit/artifact.
5. Previous and current Liquibase versions.
6. Changeset content changes in Git diff.
7. Possible changes to FILENAME or logicalFilePath.
8. `runOnChange`/`runAlways`/`validCheckSum` settings if present.
9. History across development, staging, and production.

Do not overwrite checksums or delete history before preserving evidence. A differing checksum may come from editing an already-executed changeset, changing file paths, upgrading the checksum algorithm version, or deploying a different artifact. Classify the exact cause first.

Normally, already-deployed changesets should remain immutable; new changes should be added via new changesets. `clear-checksums` is not a tool for fixing schema drift or forcing an old change to re-run automatically.

## 14. Logs When SQL Execution Fails

When a changeset fails during SQL execution, collect:

- Planned SQL from `update-sql`.
- Liquibase logs around the time of failure.
- SQLState/vendor error code if available.
- Exception chain and root cause.
- DBMS server logs with matching timestamps.
- Transaction state and DDL type.
- Lock wait/deadlock/timeout details.
- DATABASECHANGELOG and actual schema after failure.
- Affected row counts/data values, masked or aggregated.

Do not copy only the last line of the stack trace. The root cause may lie deeper, such as permission denied, duplicate key, deadlock, invalid identifier, or timeout.

If SQL logs contain literals with sensitive data, do not paste them verbatim into unauthorized ticketing or chat systems. Redact or replace them with placeholders and keep the original in a log store with controlled access.

## 15. Correlating Application Logs and Migration Logs

If Liquibase runs at Spring Boot startup, logs can be correlated by:
- Application instance/pod.
- Deployment ID.
- Release version.
- Environment.
- DBMS/database alias.
- Startup attempt.
- Changeset identity.

If migrations run in a standalone job:
- Attach the same release ID as the application deployment.
- Record artifact digest and commit SHA.
- Record job ID, runner/host, and timestamps.
- Record DB target alias.
- Attach migration output to the same deployment record.
- Link with the post-migration application rollout.

Sample timeline:

~~~text
10:00:00  deploy job started       deploy-1842
10:00:04  liquibase validate PASS  deploy-1842
10:00:07  liquibase update-sql     deploy-1842
10:00:12  approval granted         deploy-1842
10:00:15  liquibase update started deploy-1842
10:00:16  changeset 001 completed  deploy-1842
10:00:18  changeset 002 failed     deploy-1842
10:00:19  database error captured deploy-1842
10:00:23  job marked failed        deploy-1842
10:03:00  investigation opened     deploy-1842
~~~

This timeline only illustrates how events are linked; it does not represent real execution durations. Every system should use timezone-aware timestamps and one consistent deployment ID.

## 16. Collecting Logs in Spring Boot

When Liquibase integrates via auto-configuration, its logs appear inside startup logs alongside other beans. To investigate:

1. Save the entire startup log from process start, not just the trailing exception.
2. Record Spring Boot, Liquibase, JDBC driver, and Java versions.
3. Record non-sensitive profile and configuration names.
4. Record DB target alias and schema.
5. Capture Liquibase loggers at the appropriate level.
6. Capture the root cause and stack trace.
7. Read DATABASECHANGELOG/LOCK.
8. Verify that Liquibase's datasource and the application's datasource point to the intended target.
9. Inspect readiness, restart count, and termination signals.
10. Tag logs with the deployment ID.

If the application restarts repeatedly, the log collector must retain logs from previous containers/pods. Reading only the current container's logs can miss the initial failed migration attempt.

Do not expose logging management endpoints publicly. If using Actuator to change log levels, restrict network access, authentication, and auditing.

## 17. Collecting Logs from CI/CD or Migration Jobs

A migration job should preserve the following operational artifacts:

| Artifact | Content |
|---|---|
| command-summary | Command executed and non-sensitive options |
| changelog-revision | Commit SHA or artifact digest |
| validate-output | Validation result |
| status-output | List of pending changesets |
| update-sql | Planned SQL reviewed |
| migration-log | Execution log |
| exit-status | Process exit code |
| dbms-metadata | DBMS/version/driver |
| history-snapshot | Before/after DATABASECHANGELOG state per policy |
| post-check | Post-migration schema/data check results |

Not every system needs a full dump of DATABASECHANGELOG if that data can already be queried safely. Choose artifacts sufficient for auditing without duplicating unnecessary data.

Pipeline logs should retain:
- Job ID and attempt number.
- Initiating or approving user/identity.
- Environment and target alias.
- Start/end timestamps.
- Artifact version.
- Exit code and status.
- Link to database logs where permitted.

If a job retries, each attempt must have its own attempt identifier while sharing the parent deployment ID. This distinguishes an initial run that created partial schema from subsequent retry attempts.

## 18. Collecting Database Server Logs

Database server logs are often the only place certain engine errors appear clearly:
- SQL syntax/vendor errors.
- Permission denied.
- Deadlocks.
- Lock timeouts.
- Connection limits.
- Transaction aborts.
- Disk/temp/WAL/transaction log exhaustion.
- Replication lag or failover.
- Prolonged DDL locks.

When requesting DBA assistance, provide:
- DBMS and version.
- Database/schema alias.
- Timezone-aware timestamp.
- Deployment ID.
- SQLState/vendor error code.
- Changeset ID.
- Session ID/process ID if available and permitted.
- Redacted SQL.
- Wait duration/timeout.
- Lock and transaction state evidence.

Do not ask DBAs to enable logging of all statements or bind parameters indefinitely in production. Increasing database logging impacts performance, storage, and privacy. Use an approved scope, duration, and audit policy.

## 19. Redacting Secrets and Sensitive Data

Logs can inadvertently expose:
- JDBC URLs with embedded username/password.
- Access tokens, API keys, or certificate paths.
- SQL literals containing emails, phone numbers, or customer info.
- Bind parameter values.
- Seed data or backfill data.
- Internal file paths or hostnames.
- Stack traces containing configuration values.

Principles:
1. Never log secrets in the first place.
2. Use environment variables/secret managers and avoid concatenating secrets into messages.
3. Redact URLs before logging.
4. Do not enable broad bind-parameter logging in production.
5. Mask personal data in SQL/error contexts.
6. Restrict log read permissions by role.
7. Encrypt in transit and at rest.
8. Enforce retention and deletion workflows per policy.
9. Audit access to sensitive logs.
10. Verify redaction before attaching logs to tickets.

Example of a URL that must not appear in logs:

~~~text
jdbc:postgresql://db.internal:5432/customer?user=admin&password=secret
~~~

Replace with non-sensitive metadata:

~~~text
db_target=customer-service-prod
dbms=PostgreSQL
connection_result=failed
error_code=08001
~~~

Do not assume a logging platform automatically masks every secret. Test redaction with dummy data and inspect the output before deploying.

## 20. Storage, Rotation, and Retention

Migration logs have investigative and audit value, but they should not be stored indefinitely or allowed to grow without bounds.

Define policies for:
- Where stdout/stderr and log files are stored.
- Size/time-based rotation.
- Retention by environment and audit requirements.
- Access permissions and encryption.
- Searching by deployment ID/changeset.
- Exporting logs for investigations.
- Preserving logs when pods/containers are deleted.
- Handling logs that contain sensitive data.
- Clock synchronization and timezones.

In containers, writing to stdout/stderr generally enables centralized platform collection. If writing files, configure rotation and volumes explicitly. Do not write logs to an ephemeral filesystem and expect to investigate after the container is removed.

Debug logs can have shorter retention than audit logs or deployment summaries. Classify by purpose rather than applying one uniform retention period.

## 21. Runbook for Investigating a Failed Liquibase Update

When receiving a migration failure alert:

### Step 1 — Identify the Run

Record deployment ID, release, commit, artifact, environment, DB target alias, DBMS/version, and timestamp.

### Step 2 — Preserve Evidence

Collect stdout/stderr, Liquibase logs, CI job logs, application startup logs, and database server logs. Do not delete logs or re-run immediately.

### Step 3 — Identify the Changeset

Find ID/AUTHOR/FILENAME and the first error message. Read log lines preceding the exception to see whether Liquibase was validating, acquiring the lock, evaluating preconditions, or executing SQL.

### Step 4 — Check History

Read DATABASECHANGELOG and DATABASECHANGELOGLOCK. Compare before/after state if a snapshot exists. Determine whether the changeset was recorded, MARK_RAN, failed, or never started.

### Step 5 — Inspect the Actual Database

Inspect relevant tables/columns/constraints/indexes, data, and transaction state. DDL may not roll back atomically on some DBMSs; do not infer the schema is untouched just because the changeset is absent from history.

### Step 6 — Classify the Root Cause

- Connection/credentials.
- Permissions/schema.
- Changelog parsing/include.
- Context/label/dbms filter.
- Precondition.
- Checksum/identity.
- SQL syntax/capability.
- Constraint/data.
- Lock/deadlock/timeout.
- Infrastructure/job termination.

### Step 7 — Choose the Action

Only retry once the database state is clear and the changeset can run safely. If objects were partially created, plan reconciliation or a forward fix. If rollback is needed, verify data impact and rollback SQL before executing.

### Step 8 — Verify After Remediation

Run `validate`/`status`/`update-sql`, review output, execute per approval, and verify history/schema/data. Document the root cause and preventive actions.

Never use `clear-checksums`, delete DATABASECHANGELOG rows, or force-release locks as the first step of a runbook.

## 22. Example History Investigation Queries

### Recorded Changesets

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
WHERE ID = '20261119-001'
ORDER BY DATEEXECUTED;
~~~

Replace the ID with the actual identifier. If IDs might collide across different authors/files, filter by AUTHOR and FILENAME as well.

### Checking the Lock

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

### Checking Columns After Migration

~~~sql
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'customer'
ORDER BY ordinal_position;
~~~

Metadata queries must be adapted to your DBMS and privileges. For Oracle, SQL Server, or other engines, system catalogs have different structures.

When sharing query results, strip personal data or sensitive object names per policy. Record the query timestamp and database alias so results remain traceable.

## 23. Distinguishing Migration Errors from Post-Migration Application Errors

A migration may have completed while the application fails due to mapping or query mismatches. Or application startup may fail before Liquibase even starts because the datasource cannot connect.

| Symptom | Likely Cause | Evidence to Inspect |
|---|---|---|
| Cannot create datasource | URL/driver/credentials/network | Spring Boot root cause, DB connection logs |
| Liquibase cannot find changelog | Resource/classpath/config | Include logs, artifact contents |
| Validation failed | Changelog/ID/checksum/precondition | Liquibase logs and DATABASECHANGELOG |
| SQL rejected by DBMS | Syntax/permissions/data/locks | Liquibase exception and DB server logs |
| Liquibase succeeded, Hibernate validate failed | Mapping/schema mismatch | Entities, schema metadata, release artifact |
| Startup succeeded, API errors | Query/data/contract | Application traces, protected SQL logs, data assertions |
| Pod restarts during migration | OOM/termination/probe/timeout | Orchestrator events, process exit, DB lock/history |

Proper classification prevents editing changelogs when the true cause is the datasource, permissions, or application code. Migration logs are only part of the evidence.

## 24. Example Logging Configuration for Two Environments

Development may need higher verbosity:

~~~yaml
# application-dev.yaml
logging:
  level:
    root: INFO
    liquibase: DEBUG
    liquibase.changelog: DEBUG
~~~

Production keeps the baseline level:

~~~yaml
# application-prod.yaml
logging:
  level:
    root: INFO
    liquibase: INFO
~~~

During a production incident, more detailed Liquibase loggers can be enabled via a protected, time-boxed administrative mechanism. Revert to normal levels after investigation.

For standalone migration jobs, set log levels via the CLI command or CLI runtime configuration. Do not assume Spring Boot's `application.yaml` automatically affects an independent Liquibase CLI process.

Every log-level change should record:
- Requester and approver.
- Reason.
- Specific logger/package.
- Old level and new level.
- Start/end timestamps.
- Log storage location.
- Person responsible for reverting it.
- Secret/data redaction check.

## 25. Diagnosing Logging Issues

| Symptom | Possible Cause | Remediation |
|---|---|---|
| No Liquibase logs visible | Logger level, backend, or auto-configuration inactive | Check classpath, logger names, and startup |
| DEBUG adds no extra info | Wrong package name or different adapter level | Verify actual logger names and version |
| Logs exist but lack changeset ID | Format/observer does not attach metadata | Correlate using deployment ID and history |
| Logs lost after pod restart | Only written to file on ephemeral filesystem | Collect stdout/stderr or use persistent volume |
| Cannot match CI and DB logs | Clock skew or missing run ID | Synchronize clocks and attach deployment ID |
| Log file grows unbounded | Rotation/retention not configured | Configure rotation and collector |
| Logs expose JDBC password | Raw URL logged verbatim | Redact, rotate secrets if needed, fix log emitter |
| Log volume too high | Global DEBUG/TRACE enabled | Narrow package scope and time window |
| SQL missing from logs | Log level/adapter omits SQL or different command | Collect `update-sql` and controlled DB server logs |
| Unsure whether changeset ran | Only reading exception message | Cross-check DATABASECHANGELOG and actual schema |
| Lock reported held too long | Migration still running or process stopped | Check process, DB sessions, and orchestrator |
| Logs do not match release | Artifact/commit not recorded | Attach commit SHA and artifact digest to job |

## 26. Lab Exercise: Collecting Logs for a Failed Migration

**Scenario:** Spring Boot integrated with Liquibase. A changeset adds a unique constraint to the `customer` table, but `update` fails because duplicate email values exist in staging.

### Part A — Preparing Logging

1. Set root to INFO.
2. Increase Liquibase loggers to DEBUG in the test environment.
3. Attach deployment ID and release version to pipeline logs.
4. Ensure passwords and customer values are not logged.
5. Save stdout/stderr and database server logs.

### Part B — Producing a Controlled Failure

1. Create a test database from the previous changelog.
2. Insert two customers sharing the same email under the unique rule.
3. Run `validate`, `status`, and `update-sql`.
4. Run `update` on the test database.
5. Capture the exception, SQLState/vendor code, and changeset ID.
6. Record timestamp, DBMS/version, and job ID.

### Part C — Investigation

1. Identify the failed changeset.
2. Read DATABASECHANGELOG to determine whether the changeset was recorded.
3. Inspect the actual schema and data.
4. Check DB server logs to confirm the unique violation.
5. Determine whether the transaction rolled back.
6. Count and classify duplicate email values.
7. Do not delete history or retry before the data is handled.

### Part D — Remediation and Verification

1. Design a duplicate-handling workflow aligned with business rules.
2. Run a data audit before adding the constraint.
3. Add appropriate preconditions/`sqlCheck` if needed.
4. Re-run `validate` and `update-sql`.
5. Review and execute `update`.
6. Verify the constraint, DATABASECHANGELOG, and logs.
7. Lower log levels back to normal operational baseline.
8. Save the root cause report and preventive measures.

### Self-Check Questions

- Is INFO logging sufficient to investigate every SQL error? **No.** Temporary detailed logging and database server logs may be needed.
- Is enabling root DEBUG in production the best approach? **No.** Narrowly scope to Liquibase loggers with a time limit.
- Does a "changeset failed" log prove the schema did not change? **No.** You must inspect transaction behavior and actual schema state.
- Is DATABASECHANGELOG a log file? **No.** It is the changeset history table managed by Liquibase.
- Can you release DATABASECHANGELOGLOCK immediately upon seeing LOCKED=true? **No.** You must verify the lock-holder process and DB sessions first.
- Does `update-sql` prove the SQL ran? **No.** It only generates planned SQL.
- Should all bind parameters be logged by default in production? **No, not by default.** It risks exposing sensitive data and increasing overhead.
- How do you correlate CI logs with DB server logs? **Use a deployment ID, timezone-aware timestamps, DB target alias, and session/process ID where permitted.**

## 27. Migration Logging and Investigation Checklist

**Configuration**
- [ ] Root logging level matches the environment.
- [ ] Liquibase loggers are configured for the required package/scope.
- [ ] CLI and Spring Boot are configured independently and properly.
- [ ] DEBUG/TRACE has an expiration window and responsible owner.
- [ ] Log files have rotation or stdout/stderr is collected by a collector.

**Identification and Correlation**
- [ ] Deployment ID, release version, commit SHA, or artifact digest is present.
- [ ] DBMS/version, DB target alias, and Liquibase version are recorded.
- [ ] Changeset ID/AUTHOR/FILENAME is available when investigating a change.
- [ ] Timestamps include timezones and clocks are synchronized.
- [ ] Pipeline, application, and database logs can be correlated.

**Evidence**
- [ ] Collect stdout/stderr and Liquibase logs.
- [ ] Save `validate`/`status`/`update-sql` and exit codes when appropriate.
- [ ] Read DATABASECHANGELOG and DATABASECHANGELOGLOCK.
- [ ] Collect database server logs on SQL errors/locks/deadlocks.
- [ ] Inspect actual schema and data after errors.
- [ ] Preserve logs before retrying or recovering.

**Security and Operations**
- [ ] Never log passwords, tokens, or secrets.
- [ ] SQL literals and personal data are redacted.
- [ ] Log read access is restricted.
- [ ] Encryption, retention, and access auditing are in place.
- [ ] Global verbose logging is not left on too long.
- [ ] History is never deleted and locks are never released before investigating.
- [ ] An error classification runbook and escalation path exist.
- [ ] A root cause report and preventive steps are recorded after incidents.

**Conclusion:** good logging turns a failed migration into a reconstructible sequence of events: which release ran, which database was connected, which changesets were selected, which SQL or precondition failed, and how far history was recorded. Combining appropriate log levels, deployment IDs, Liquibase logs, database server logs, DATABASECHANGELOG, and actual schema state enables accurate investigations. Collecting just enough evidence, protecting secrets, time-boxing DEBUG/TRACE, and keeping clear runbooks are the foundation for operating Liquibase safely across Spring Boot and CI/CD.
