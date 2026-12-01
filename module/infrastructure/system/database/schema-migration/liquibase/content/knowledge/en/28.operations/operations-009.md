# Post-Release Operations and Handoff Procedures

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes using **changelogs**, **changesets**, **preconditions**, **checksums**, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Operations** chapter focuses on procedures after a database release has been deployed: verifying outcomes, monitoring the system, archiving evidence, handling exceptions, and executing a complete handoff to the receiving operations team.

A `liquibase update` command finishing successfully only indicates Liquibase completed the operations it processed during that run. For a release to truly be operationally ready, the team must also confirm **the right database was updated, the right changesets were recorded, schema and data match the expected state, the application works, operational metrics are stable, and on-call engineers have the information needed to handle incidents**.

A post-release handoff is not just sending a "deploy done" message. It is the formal transfer of technical state, remaining risks, evidence, and ownership across development, DBAs, SREs, application teams, and on-call engineers. The goal is for the receiving party to quickly answer: which release ran, where it ran, what changed, what was verified, what still needs monitoring, and what to do if an incident occurs.

## 1. Post-Release Operational Lifecycle

A database release should follow clear steps once migration completes:

~~~text
Liquibase update completes
          |
          v
Verify DATABASECHANGELOG and changeset status
          |
          v
Verify schema, data, privileges, and dependencies
          |
          v
Verify application and operational metrics
          |
          v
Monitor during observation window
          |
          v
Collect logs, snapshots, queries, and approvals
          |
          v
Update release record / runbook
          |
          v
Hand off to DBA, SRE, application, and on-call
          |
          v
Close release or retain with documented exceptions
~~~

This sequence catches failures that Liquibase logs cannot surface, such as application incompatibility, missing runtime role privileges, or rising replication lag after creating an index.

**Never close a release while state remains unclear.** If migration succeeded yet postflight checks are incomplete, the proper status is verifying or pending action—not handed off.

## 2. Distinguishing Migration Outcome from Operational Readiness

At least four layers of outcomes must be tracked:

| Layer | Question | Evidence |
|---|---|---|
| **Liquibase execution** | Did Liquibase process the changesets? | Logs, exit code, DATABASECHANGELOG |
| **Database state** | Are the actual schema and data right? | DBMS metadata, data assertions, snapshot/diff |
| **Application state** | Can the app and background jobs use the new schema? | Smoke tests, error rates, application logs |
| **Operational readiness** | Can operations monitor and recover the system? | Dashboards, alerts, backup/restore plan, runbooks, handoff |

These layers complement each other. For instance, DATABASECHANGELOG might record an index-creation changeset, yet a DBA dropped the index afterward; execution history remains historically accurate while database state is no longer valid. Or the schema may be right while the new application accesses it using a role lacking privileges, causing application state to fail.

A release is considered ready only when every mandatory layer in scope meets agreed criteria.

## 3. Locking In Release and Deployed Target Identity

Before post-release verification, maintain a release manifest or record containing:

- Release ID and application version.
- Git commit/tag and released build artifact.
- Commit or checksum of the changelog artifact.
- Liquibase version and JDBC driver version.
- DBMS, server version, database/catalog, and schema.
- List of in-scope tenants/databases.
- Contexts, labels, and parameters affecting changeset selection.
- Start/end timestamps in UTC.
- Job ID, execution ID, operator, and approver.

Never rely on pipeline names or connection aliases to conclude which target ran. Verify the actual connected database with a DBMS-appropriate query.

PostgreSQL example:

~~~sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    current_user AS connected_role,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port,
    current_setting('server_version') AS server_version;
~~~

Compare the output against the target in the release manifest. When connecting through a proxy or managed database service, the server address may differ from the JDBC hostname; use additional platform-provided identifiers.

**If target identity does not match, halt all post-release sign-off.** First determine where the migration actually ran and which environment was affected.

## 4. Verifying DATABASECHANGELOG After Release

DATABASECHANGELOG is the history source showing which changesets Liquibase recorded. On PostgreSQL with metadata in the `public` schema, inspect:

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted,
    orderexecuted,
    tag,
    deployment_id
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

Table names, metadata schemas, and certain columns may be configured or vary by version; adjust queries to your actual configuration.

For a specific release, confirm:

1. Every mandatory changeset has a record.
2. ID, author, and filename/logical path match the released changelog artifact.
3. Checksums show no deviations outside approved policy.
4. EXECTYPE matches expectations; distinguish EXECUTED, RERAN, and MARK_RAN.
5. No unexpected out-of-scope changesets were recorded.
6. Changesets not belonging to this release remain pending as expected.
7. Tags or deployment metadata were recorded accurately if used by your workflow.

Do not filter by ID alone if multiple files reuse identical IDs. Changeset identity encompasses author and logical path as well.

Example checking one changeset:

~~~sql
SELECT
    id, author, filename, exectype, md5sum, dateexecuted
FROM public.databasechangelog
WHERE id = '060-add-invoice-status'
  AND author = 'billing-team';
~~~

If no record is found, do not re-run `update` immediately. Check the exact database/schema, root changelog, contexts/labels, run logs, and the possibility that statements altered the database without recording history.

## 5. Checking DATABASECHANGELOGLOCK and Active Processes

Liquibase uses **DATABASECHANGELOGLOCK** to coordinate metadata/database updates within the same metadata scope. After release, confirm no unexpected migration process still holds the lock.

PostgreSQL example when metadata resides in `public`:

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM public.databasechangeloglock;
~~~

Normally there is a single lock row. If `locked = true`, verify:

- Is a Liquibase job still running?
- Which database session holds the connection?
- Is any DDL or transaction still executing?
- Was the job killed or disconnected after a statement committed?
- Is another process sharing the same metadata table?

Never manually update `locked = false` or delete the lock table just to unblock a pipeline. If a session is still running, clearing the lock can allow another process to run concurrently. Use Liquibase's supported lock-release mechanism only after confirming the lock-holding process ended and the database is safe.

## 6. Inspecting the Actual Schema

Changeset history does not guarantee objects still exist or retain the right definitions. After release, verify relevant objects via DBMS metadata.

Example checking PostgreSQL columns via `information_schema`:

~~~sql
SELECT
    column_name,
    data_type,
    character_maximum_length,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'invoice'
ORDER BY ordinal_position;
~~~

Checking constraints:

~~~sql
SELECT
    conname,
    contype,
    convalidated
FROM pg_constraint
WHERE conrelid = 'public.invoice'::regclass;
~~~

Checking indexes:

~~~sql
SELECT
    idx.relname AS index_name,
    i.indisready,
    i.indisvalid
FROM pg_class AS idx
JOIN pg_index AS i ON i.indexrelid = idx.oid
WHERE idx.relnamespace = 'public'::regnamespace;
~~~

These queries target PostgreSQL; MySQL, SQL Server, Oracle, and SQLite have different catalogs. For each changeset, inspect only relevant objects, but check enough attributes to verify intent—not merely object existence by name.

For instance, an index that exists with `indisvalid = false` has not succeeded. A constraint with the right name attached to the wrong column or left unvalidated also fails verification.

## 7. Checking Data and Business Postconditions

A data migration may complete in SQL terms without achieving business correctness. Every data-modifying changeset should have a pre-defined **postcondition**.

Example after backfilling `invoice.status`:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE status IS NULL) AS null_rows
FROM public.invoice;
~~~

If every existing invoice must have a status, expect `null_rows = 0`. The `FILTER` clause is PostgreSQL syntax; other DBMSs can use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`.

Other assertions may include:

- Zero orphaned foreign keys.
- Zero duplicate values prior to adding `UNIQUE`.
- Converted row count matches expected scope.
- Monetary/timestamp values suffered no precision loss.
- Required reference or lookup records exist.
- Row counts and business checksum totals fall within expected ranges.

For huge tables, you do not necessarily need a full-table `COUNT` during peak hours. Use batches/checkpoints, verified statistics, or indexed queries. Verification methods must be reliable without creating excessive load.

If a data assertion FAILS, never mark the release complete even if `liquibase update` returned exit code 0.

## 8. Verifying Privileges and Dependencies

A migration may create the right objects while the application cannot access them. Verify:

- Runtime role has appropriate `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges.
- Privileges on sequences, functions, procedures, and schemas.
- Default privileges or explicit grants required for new objects.
- Views, triggers, functions, and stored procedures depending on modified columns/tables.
- Background jobs, reports, ETLs, CDC pipelines, and other consumers using that schema.
- Applications or services sharing the database run compatible versions.

Never test all application flows using the migration account and conclude runtime permissions work. Migration roles usually hold broader DDL privileges than runtime roles; smoke tests must run under the actual application identity.

For destructive changes or column renames, audit consumers across the dependency graph. A rarely used application or scheduled job might not surface failures until hours after release.

## 9. Monitoring the Application During the Observation Window

Once database postflight passes, monitor the application over an observation window suited to workload and risk.

Key metrics to watch:

| Category | Metrics |
|---|---|
| Application | Error rate, p95/p99 latency, timeouts, throughput |
| Database | Connection count, active sessions, lock waits, deadlocks |
| Resources | CPU, memory, I/O, free disk, transaction logs/WAL |
| Replication | Replica lag, apply delay, CDC backlog |
| Queries | Slow queries, execution plans, rows scanned, buffer/cache |
| Background jobs | Queue depth, retry count, batch duration, failed jobs |
| Integrity | Constraint violations, data assertions, read/write errors |

Compare against pre-release baselines and service SLOs. A single snapshot value is insufficient; inspect trends across the measurement window.

For example, a new index can speed up target queries while increasing `INSERT` latency or disk consumption. A column type change may not break APIs immediately yet slow down a nightly batch job. Watch both intended effects and side effects.

If approved abort thresholds are breached, pause further rollout, investigate, and choose a response. Do not wait for the observation window to expire if signs of data loss or severe errors already appear.

## 10. Handling Post-Release Alerts and Incidents

An incident workflow should standardize these steps:

1. Identify the latest release and affected databases/tenants.
2. Correlate alerts with modified changesets or objects if possible.
3. Inspect the application, database sessions, locks, and replication.
4. Read Liquibase logs and DATABASECHANGELOG for the exact target.
5. Compare actual schema against pre-/post-release state.
6. Determine whether the fault stems from migration, app code, data, infrastructure, or out-of-band changes.
7. Halt related rollouts or traffic if blast radius is expanding.
8. Choose application rollback, database rollback, forward-fix, or restore/PITR.
9. Verify postconditions after recovery.
10. Document the incident timeline, decisions, and follow-up actions.

### Never Auto-Rollback Purely Because an Alert Fired

Alerts may originate from code, networking, or workload unrelated to DDL. A database rollback can destroy newly written data or break running code. Before rolling back, verify causality, data scope, and reversibility.

If database state is unclear after a partial failure, transition to **RECONCILIATION_REQUIRED**. Inspect history, objects, and actual data before retrying or rolling back.

## 11. Preparing Recovery and Rollback Runbooks

Post-release runbooks should document for each critical migration:

- Possible symptoms and how to recognize them.
- Relevant changeset ID/author/path.
- In-scope databases/schemas/tenants.
- State-inspection queries.
- Liquibase commands verified for your exact version.
- Planned rollback SQL and data impact.
- Conditions forbidding rollback.
- Forward-fix or restore/PITR plans.
- Approving authority and escalation path.
- Postconditions required after recovery.

You can preview rollback by tag or changeset count using corresponding Liquibase commands, though exact syntax/options depend on version. Illustrative example:

~~~shell
liquibase rollback-sql --tag=release_2_4_0
~~~

Previewing only lets you review planned SQL; it does not prove rollback will be safe on live data. Before executing, inspect subsequent changesets, new data, dependencies, and application compatibility.

If a migration deleted data or performed a one-way transformation, rollback SQL cannot restore original values. You need backups/PITR or a specially designed forward-fix. Backups must be verified for restorability—not merely checking that backup jobs reported success.

## 12. Backups, Restores, and Recovery Evidence

The handoff must specify:

- Latest backups before/after release.
- Backup types: full, incremental, snapshot, transaction log/WAL archive.
- Timestamps and retention.
- Applicable RPO/RTO.
- Personnel authorized to initiate restores.
- Latest restore-test environment.
- Steps to reconcile DATABASECHANGELOG after restore/PITR.

PITR can return a database to before a migration, yet it may also discard legitimate transactions after that recovery point. Plan for write freezes, capturing interim writes, and replay workflows if business requirements demand it.

**Schema snapshots do not replace backups.** Snapshots aid structural comparison; backups/PITR are the actual data recovery mechanism provided by the DBMS.

After a restore, never assume DATABASECHANGELOG and schema match the prior release record. Inspect both, determine which changesets truly hold at the recovery point, and decide the next `update`/forward-fix steps.

## 13. Archiving Deployment Evidence and Provenance

Post-release evidence should let someone else reconstruct what happened without guessing.

An evidence bundle can include:

- Release ID, Git commit, and artifact version.
- Changelog files/changeset IDs.
- Liquibase/JDBC/DBMS versions.
- Target database/schema/tenant identity.
- Contexts, labels, and execution parameters.
- Reviewed SQL preview and approvals.
- Execution logs with execution/job ID.
- Post-deploy DATABASECHANGELOG query output.
- Schema/data postflight results.
- Smoke tests and observation-window metrics.
- Before/after snapshots if required by policy.
- Backup references and restore verification results.
- Exceptions, incidents, and resolution decisions.

Example release record structure:

~~~text
RELEASE_ID: billing-2.4.1
APPLICATION_ARTIFACT: billing-service:2.4.1
CHANGELOG_COMMIT: <reviewed-commit>
LIQUIBASE_VERSION: <pinned-version>
DBMS: PostgreSQL <server-version>
TARGET:
  database: customer_db
  schema: public
  environment: production

MIGRATION:
  changesets:
    - billing-team:060-add-invoice-status
    - billing-team:061-create-invoice-status-index
  execution_id: <pipeline-job-id>
  result: SUCCEEDED

POSTFLIGHT:
  history: PASS
  schema: PASS
  data_assertions: PASS
  application_smoke: PASS
  observation: PASS

RECOVERY:
  backup_reference: <backup-id>
  runbook: <runbook-reference>
  rollback_review: <approval-reference>

HANDOFF:
  owner_team: database-operations
  on_call: <rotation-reference>
  open_items: NONE
~~~

This is an illustrative template only. Never include passwords, tokens, connection strings with secrets, customer data, or personal information in release records. Artifacts can reveal internal topology and structure, so restrict storage access appropriately.

## 14. Cross-Team Handoffs

A solid handoff clarifies who receives which responsibilities:

| Team | What They Need to Receive |
|---|---|
| Development | Changesets, rationale, dependencies, and compatibility bounds |
| DBA | Executed SQL, lock/resource impact, schema/data state, backup/restore |
| SRE/Platform | Dashboards, alerts, deployment jobs, rollback/escalation |
| Application operations | Code version, smoke tests, runtime permissions, business flows to watch |
| Security | Credential/role changes, new grants, audits, and secret rotation if any |
| On-call | Symptoms, inspection queries, contacts, and threshold-breach decisions |
| Release manager | Release status, approvals, evidence, and open exceptions |

Never hand off by dumping full raw logs without a summary. Highlight key changes, check outcomes, residual risks, and links to properly access-controlled evidence/runbooks.

### Minimum Handoff Contents

1. Which release, which commit, and when it deployed.
2. Which databases/schemas/tenants were updated.
3. Which changesets ran and which states were verified.
4. Which schema, data, and application checks passed.
5. Which dashboards/alerts to watch and for how long.
6. Which changes carry risks or rollback constraints.
7. Where backups/PITR and recovery runbooks live.
8. Open exceptions, owners, and due dates.
9. Escalation contacts and who holds emergency decision authority.

## 15. Handoff Checklist and Notification Template

A practical checklist:

~~~text
[ ] Release ID / commit / artifact recorded
[ ] Target DB/schema/tenant confirmed
[ ] Liquibase and DBMS versions recorded
[ ] DATABASECHANGELOG reconciled
[ ] DATABASECHANGELOGLOCK free of unexpected jobs
[ ] Schema postflight passed
[ ] Data assertions passed
[ ] Runtime permissions and dependencies verified
[ ] Application smoke tests passed
[ ] Metrics in observation window healthy
[ ] Backup/restore reference recorded
[ ] Rollback/forward-fix runbook reviewed
[ ] Evidence archived and accessible to authorized staff
[ ] On-call briefed on risks and escalation path
[ ] Exceptions have owners and expiration dates
~~~

Handoff notification template:

~~~text
Release: <release-id>
Environment: <environment>
Target: <database>/<schema>
Changesets: <id/author list>
Deployment window: <start UTC> - <end UTC>
Result: COMPLETED / PARTIAL / BLOCKED

Verified:
- Liquibase history: <PASS/FAIL>
- Schema and data: <PASS/FAIL>
- Application smoke: <PASS/FAIL>
- Operational observation: <PASS/FAIL>

Watch items:
- <metric or behavior>
- <threshold and observation window>

Recovery:
- Backup/PITR: <reference>
- Runbook: <reference>
- Rollback/forward-fix constraints: <summary>

Owner / on-call: <team or rotation>
Open issues: <none or list>
Next review: <time>
~~~

Use `COMPLETED` only when every mandatory condition is satisfied. If a tenant or environment was deferred with approval, report `PARTIAL` or `COMPLETED WITH APPROVED EXCEPTIONS` per organizational convention; never misrepresent the whole scope as succeeded.

## 16. Operating Across Multiple Environments and Tenants

With database-per-tenant or schema-per-tenant setups, track post-release state per individual unit. Never use a single shared DATABASECHANGELOG to conclude every tenant succeeded.

Example tracking table:

| Tenant | Changeset release | Schema postflight | App smoke | Status |
|---|---|---|---|---|
| tenant_001 | PASS | PASS | PASS | SUCCEEDED |
| tenant_002 | PASS | FAIL | Not run | BLOCKED |
| tenant_003 | Not run | Not run | Not run | QUEUED |

The orchestrator can roll out in canary/wave stages. When `tenant_002` fails, halt subsequent waves per policy, reconcile that tenant's state, and assess blast radius before continuing to other tenants.

With shared schemas/shared tables, DDL normally executes once on the shared physical schema. Per-tenant data jobs still need independent status and post-checks if they transform per-tenant data.

The handoff must specify:

- Total tenants/databases in scope.
- Counts succeeded, failed, pending, blocked, or needing reconciliation.
- Exempted/deferred tenants and reasons.
- Verified release version per tenant.
- Gate conditions to open the next wave.

## 17. Operating Spring Boot After Migration

If Spring Boot runs Liquibase automatically at startup, explicitly define this behavior in the operating model:

- Is the application or CI/CD the migration owner?
- How many replicas can boot simultaneously?
- Does the production profile enable `spring.liquibase.enabled`?
- Which root changelog and datasource are used?
- Does the runtime role hold DDL privileges or only business privileges?
- Does startup readiness wait for migration completion?
- Is there a gate blocking application traffic when the schema is not ready?

If a separate pipeline runs Liquibase, normally configure the application not to re-run migrations unexpectedly, e.g., in a runtime profile:

~~~yaml
spring:
  liquibase:
    enabled: false
  jpa:
    hibernate:
      ddl-auto: validate
~~~

This is only an illustrative config for the CI/CD-owned migration model. If the application is designed to run Liquibase at startup, keep appropriate configuration and coordinate replicas per architecture. Never let both the pipeline and application claim migration ownership without coordination.

After release, check startup logs, schema validation, datasources, runtime roles, and smoke tests. A successful migration does not guarantee all old/new instances are compatible.

## 18. Managing Changesets, Checksums, and Post-Release Hotfixes

After release, treat executed changesets as part of immutable history. If a bug is found:

- Never edit an already-deployed changeset just to patch the schema.
- Create a new forward-fix changeset.
- Keep id/author/path stable when backporting the same change.
- Verify checksums and DATABASECHANGELOG in every environment.
- Link incidents, hotfix commits, and release records.
- Update runbooks and postflight assertions.

If a DBA must patch production directly in an emergency, record the SQL, timestamp, executor, and reason; then create an appropriate migration or baseline/reconcile procedure to bring the change back into source-controlled history. Never let manual hotfixes become an unmanaged permanent state.

Checksums detect changes to changeset definitions, yet do not prove actual schema has not drifted. After a hotfix, inspect both DATABASECHANGELOG and object metadata.

## 19. Handling Inconsistent State Across Logs, History, and Schema

Common scenarios:

| Observation | Likely Cause | Action |
|---|---|---|
| Logs report update succeeded, changeset in DBCL, object accurate | Migration likely succeeded | Run data/app/ops postflight and close once satisfied |
| Logs report error, changeset absent, object unchanged | Likely failed pre-execution | Fix root cause, re-run preflight, then retry |
| Logs report error, object appeared, absent from DBCL | Partial/non-transactional execution | RECONCILIATION_REQUIRED; inspect object and decide cleanup/retry |
| DBCL has changeset, yet object is missing | Post-migration drift or out-of-band change | Check logs/DBA changes; create forward-fix |
| DBCL checksum mismatch | Changelog edited or identity changed | Compare artifact/path/version; never `clear-checksums` casually |
| DBCL lock still true with unclear job | Process still running or stale lock | Inspect sessions and workers before releasing lock |
| Schema accurate, yet app errors | Permissions, mapping, code, or dependencies | Check runtime roles and application |
| Some tenants pass, some tenants fail | Partial rollout | Report partial, reconcile per tenant |

Never force all data sources to agree by manually editing DATABASECHANGELOG or deleting objects. First establish the true state and action history; then pick a reviewed remediation.

## 20. Closing the Release and Capturing Operational Knowledge

A release can be closed when:

### Technical Criteria

- Mandatory changesets verified in DATABASECHANGELOG.
- Checksums and changeset identities match the released artifact.
- Schema and data assertions pass.
- No unresolved partial failures or locks remain.
- Application and critical dependencies are healthy.

### Operational Criteria

- Metrics and alerts stay within thresholds during the observation window.
- Backup/restore plan clearly referenced.
- Runbooks and escalation paths ready.
- All in-scope tenants/databases have clear states.
- Any exceptions have owners, rationale, and deadlines.
- On-call or receiving team confirmed handoff.

### Governance Criteria

- Release records and evidence archived.
- Approvals and executors traceable.
- Hotfixes/backports or follow-ups tracked as owned work items.
- Manual changes scheduled for reconciliation.
- Operational documentation updated.

After release, capture lessons learned: actual vs. estimated duration, lock/resource impact, effective postflight queries, missing alerts, awkward runbook steps, and processes needing standardization. This improves predictability for the next release.

## 21. Example Handoff Workflow After Adding an Index

Suppose a billing release adds index `idx_invoice_status_created` in PostgreSQL production.

**Before Handoff:**

1. Record release ID, commit, Liquibase version, and target database/schema.
2. Verify the index-creation changeset appears in DATABASECHANGELOG.
3. Inspect the index in `pg_index`, confirming both `indisready` and `indisvalid` are true.
4. Verify the index definition covers the exact `status` and `created_at` columns.
5. Inspect query plans or target query metrics to confirm effectiveness.
6. Monitor insert/update latency, disk usage, and replication lag.
7. Run API smoke tests and background jobs touching `invoice`.
8. Archive SQL preview, logs, query results, and observation dashboard window.

**Handoff:**

- DBAs receive index name, schema, changeset identity, and verification queries.
- SREs receive dashboards, alerts, and monitoring thresholds.
- Application team receives smoke test results and expected performance changes.
- On-call receives runbooks for invalid indexes, slow queries, or replication lag.
- Release manager receives completion status and evidence.

If the index exists by name yet `indisvalid = false`, never mark complete. Record BLOCKED/RECONCILIATION_REQUIRED, investigate the index build, and retry only after handling the invalid object.

## 22. Common Handoff Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Sending only "deploy succeeded" | Operations lacks verification details | Send release record and postflight evidence |
| Omitting target database/schema | Investigating the wrong environment | Attach target identity to logs and handoff |
| Omitting changeset identities | Hard to link incidents to migrations | Record id/author/path and changelog commit |
| Omitting exceptions | Receivers assume all tenants succeeded | Report partial/blocked explicitly |
| Omitting rollback constraints | On-call takes risky action | Document rollback/forward-fix/restore limits |
| Skipping backup restore checks | True recoverability unknown | Record restore tests and RPO/RTO |
| Omitting dashboards/alerts | Late incident detection | Specify metrics, thresholds, and observation window |
| Logs containing secrets | Credential exposure | Scrub logs and use secret managers |
| Checking only DATABASECHANGELOG | Misses schema drift | Cross-check actual object metadata |
| No follow-up owner | Exceptions linger indefinitely | Assign owner and due date |

## 23. Post-Release Operations and Handoff Checklist

**Identity and History**

- [ ] Release ID, commit, artifact, and Liquibase version recorded.
- [ ] Database/schema/tenant and DBMS/version confirmed.
- [ ] Changeset ID/author/filename/logical path reconciled.
- [ ] DATABASECHANGELOG/checksums/EXECTYPE match expectations.
- [ ] DATABASECHANGELOGLOCK free of unexpected processes.

**Database and Application**

- [ ] Schema postflight passed.
- [ ] Data assertions passed.
- [ ] Indexes/constraints/sequences and critical dependencies valid.
- [ ] Runtime roles hold proper privileges.
- [ ] Smoke tests and background jobs passed.
- [ ] Metrics/SLOs healthy during observation window.

**Recovery and Evidence**

- [ ] Backup/PITR reference and RPO/RTO recorded.
- [ ] Rollback/forward-fix/restore runbooks reviewed.
- [ ] SQL preview, execution logs, and approvals archived.
- [ ] Snapshots/query results archived per policy.
- [ ] Zero unresolved partial failures or checksum conflicts.

**Handoff**

- [ ] DBA/SRE/application/on-call received clear ownership.
- [ ] Dashboards, alerts, thresholds, and observation windows specified.
- [ ] Incomplete exceptions/tenants have owners and deadlines.
- [ ] Escalation paths and decision-makers documented.
- [ ] Release status accurately reflects COMPLETED, PARTIAL, or BLOCKED.
- [ ] Follow-ups and operational lessons recorded.

With **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, post-release operations must combine changeset history, schema/data state, application health, and recovery evidence. A handoff is complete only when recipients know exactly which release ran where, what was verified, what still needs watching, and how to respond when thresholds are breached. A clear post-release workflow turns Liquibase into an auditable part of database operations—rather than ending at a log line claiming `update` succeeded.
