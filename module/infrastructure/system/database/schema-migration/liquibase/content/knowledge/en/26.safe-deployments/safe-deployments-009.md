# Establishing Stop Points and Completion Criteria

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes using **changelogs**, **changesets**, **preconditions**, **checksums**, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Safe Deployments** chapter explains how to establish **stop points (gates)** and **completion criteria** for a database release.

A migration should not be considered complete simply because the Liquibase command returned a zero exit code. The team must verify that the exact right database was targeted, the right changesets were recorded, schema and data meet post-conditions, applications continue operating, operational metrics remain within accepted thresholds, and deployment evidence is archived. Conversely, when a critical condition fails, the pipeline must halt at the right point to prevent errors from propagating to additional tenants, environments, or downstream release steps.

The goal of this lesson is to turn deployment into an auditable sequence of decisions: **what conditions allow starting, what forces a halt, who decides to proceed, which states require reconciliation, and what evidence proves the release is complete**.

## 1. Why Are Stop Points and Completion Criteria Necessary?

A changeset can succeed at the SQL level yet still fail release goals. For example:

- Liquibase ran against staging instead of production.
- A changeset was recorded in DATABASECHANGELOG, but the index was later dropped manually.
- ALTER TABLE succeeded, yet older application versions can no longer write data.
- Backfill updated only a subset of rows, yet the pipeline marked the release successful.
- The migration held long locks, pushing API latency past SLO.
- One tenant upgraded while another failed to run, yet the orchestrator reported the group complete.
- The job was killed after DDL committed but before Liquibase recorded history.
- Postflight failed, yet the deployment job proceeded to roll out the application.

Stop points enable the team to **prevent an unverified state from advancing to the next step**. Completion criteria avoid relying on gut feelings or a single signal.

A workflow can use explicit gates:

~~~text
G0: Release identified and approved
       |
       v
G1: Database and changelog preflight PASS
       |
       v
G2: Expected SQL reviewed and approved
       |
       v
G3: Migration executed with monitoring
       |
       v
G4: Postflight history + schema + data PASS
       |
       v
G5: Application and operations stable in observation window
       |
       v
G6: Evidence complete, release closed
~~~

Each gate must have a responsible person or job, inputs, PASS criteria, FAIL criteria, stop actions, and archived evidence.

## 2. Distinguishing Gate, Stop, Abort, Rollback, and Completion

These terms are not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| **Gate / checkpoint** | A decision step determining whether to proceed | Reviewing SQL before production |
| **Stop / pause** | Pausing rollout or subsequent steps to evaluate | Halting opening a new tenant wave |
| **Abort** | Cancelling a waiting step or halting in a DBMS-supported manner | Refusing to start DDL on wrong target |
| **Rollback** | Executing a designed reversal operation | Dropping a newly created index |
| **Forward-fix** | Authoring a new migration to repair current state | Adding a changeset to fix a constraint |
| **Restore/PITR** | Recovering database from backup or log point | Recovering after data loss |
| **Completion** | All mandatory conditions pass with evidence | Schema, data, app, and ops all PASS |

Stopping a rollout does not necessarily mean killing a running statement. With long or non-transactional DDL, killing a session can leave partial objects behind or trigger lengthy cleanup. Operators must determine the DBMS's current state and follow prepared safe procedures.

Similarly, rollback is not the default reflex whenever a gate FAILS. Sometimes the schema changed cleanly while application smoke tests fail due to code bugs; rolling back the schema could worsen the situation. In that case, halt application rollout, roll back code, or forward-fix depending on compatibility.

## 3. Defining Release Scope and Ownership

Before setting thresholds, know what the release deploys:

- Release ID, artifact/build, and changelog commit.
- Target database, schema, tenant, or database group in scope.
- DBMS/version and Liquibase/JDBC versions.
- Master changelog, contexts, labels, and expected changesets.
- Pre- and post-migration application versions.
- Approvers, migration owner, and stop-decision authority.
- Deployment window, SLAs, and operational thresholds.
- Rollback, forward-fix, or restore plan.

Each database or schema can sit in a different state. With database-per-tenant or schema-per-tenant architectures, completion must be determined per migration unit; one tenant succeeding does not prove all tenants succeeded.

Designate **a single migration owner** per database/schema at any given time. The owner is responsible for confirming the target, running Liquibase, monitoring progress, running postflight checks, and recording outcomes. DBAs, SREs, application engineers, and approvers participate at relevant gates, but two independent pipelines must never decide to mutate the same target concurrently.

## 4. Designing Gate G0: Can the Release Start?

Gate G0 confirms the release has a clear identity and meets organizational readiness to deploy.

**PASS when:**

- Application artifacts and changelog were built from a reviewed commit.
- Release ID and database/tenant scope are defined.
- New changesets have stable ID/author/path; already-deployed changesets remain untouched.
- Deployment plan and accountable owners are clear.
- Key risks, estimated duration, and recovery plans have been reviewed.
- Required approvals are recorded.

**FAIL when:**

- Release/commit to run is unidentifiable.
- Changelog changed after review or artifacts are not immutable.
- Target databases/tenants in scope are unknown.
- A destructive changeset lacks a recovery plan.
- No migration owner or incident decision-maker is assigned.
- Another release currently owns the same target.

If G0 FAILS, do not run preflight against production using write credentials and do not start migrations. Independent prep like reviewing changelogs or standing up test databases can continue, but the target remains closed to updates.

## 5. Designing Gate G1: Database and Liquibase Preflight

G1 verifies the real environment matches the target and current state satisfies changeset assumptions.

### 5.1. Confirming Target Identity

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

Compare results against the approved environment. A connection name or environment variable labeled production is insufficient proof; verify the actual database/schema/role.

**PASS:** target, schema, role, and DBMS/version match the supported matrix.

**FAIL:** wrong target, unidentifiable database, or missing metadata read privileges. Halt before update.

### 5.2. Confirming History and Changelog

Common CLI commands:

~~~shell
liquibase --version
liquibase validate
liquibase status --verbose
~~~

Verify:

- Liquibase/JDBC versions match pinned versions.
- Changelog parses and validates cleanly.
- Pending changesets match the expected release.
- Zero unresolved checksum mismatches exist.
- Context/label filters are accurate.
- DATABASECHANGELOG and DATABASECHANGELOGLOCK belong to the right target.
- No other migration job is currently running or holding the lock.

Validation passing does not prove SQL will succeed against real data. Status does not replace inspecting DATABASECHANGELOG and physical schema directly when drift is suspected.

### 5.3. Confirming Data Assumptions

Example before adding NOT NULL:

~~~sql
SELECT COUNT(*) AS null_status_count
FROM public.invoice
WHERE status IS NULL;
~~~

If the post-condition requires zero NULLs, expected result is 0. Also verify running applications do not continue writing NULLs during deployment.

**PASS:** preflight queries return expected results and no uncontrolled writer can invalidate assumptions before DDL runs.

**FAIL:** data violations exist, queries cannot execute, or uncontrolled concurrent writes remain. Halt to backfill/coordinate writers or revise the plan.

## 6. Designing Gate G2: Reviewing SQL and Change Plan

Before production, inspect the SQL Liquibase plans to execute:

~~~shell
liquibase update-sql
~~~

Verify exact command/flag names for your CLI version. Pass the exact same changelog, target, contexts, and labels as the real update command.

Focus review on:

- Are only in-scope changesets included?
- Are there DROP, TRUNCATE, DELETE, or type-narrowing statements?
- Are there table rebuild/copy operations or large index builds?
- Does any DDL require running outside a transaction?
- Are significant locks, metadata locks, or replication lag expected?
- Are preconditions and post-conditions explicit enough?
- Does rollback recover data or only reverse structure?
- Are old and new applications compatible across every phase?
- Does SQL target the right schema and object ownership?

**PASS:** SQL reviewed, scope and risks accepted, recovery plan ready.

**FAIL:** SQL diverges from plan, unapproved destructive actions appear, rollback/forward-fix is missing, or adequate time/resources are unavailable. Do not run update.

A preview is not an absolute runtime guarantee. Preconditions, concurrent data, locks, and DB state can alter outcomes. If artifacts, filters, or targets change after review, re-run gate G2.

## 7. Designing Gate G3: Monitored Execution

Only after G0–G2 PASS does the migration owner run:

~~~shell
liquibase update
~~~

While running, monitor:

- Logs and currently executing changeset.
- DATABASECHANGELOGLOCK.
- Elapsed duration and statement timeouts.
- Lock waits, long transactions, and deadlocks.
- CPU, I/O, disk capacity, and transaction logs/WAL/redo.
- Replication lag/CDC.
- Application request latency, timeouts, and error rates.
- Backfill or index build progress if applicable.

Set thresholds before running. For example, the team may require halting opening the next wave if replication lag breaches SLA for a sustained window, or if request error rates exceed the agreed baseline. Specific values must come from system SLOs, workloads, and recovery capabilities; never reuse one number across all databases.

### When Must Execution Stop?

- Target or effective role no longer matches.
- A statement errors or a changeset shows partial execution.
- Lock waits exceed approved limits.
- Replication lag, disk usage, or error rate breaches stop thresholds.
- Signs of out-of-scope data impact appear.
- Operators lose visibility into execution state.
- Another migration attempts to modify the same target.

**Stopping a rollout** means not launching the next changeset/tenant/wave. For an actively running statement, determine DBMS state and cancellation consequences before intervening. Never blindly kill sessions or release DATABASECHANGELOGLOCK merely because a job runs long.

## 8. Designing Gate G4: Liquibase History Postflight

After update finishes, inspect DATABASECHANGELOG. PostgreSQL example when metadata resides in public schema:

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted,
    orderexecuted
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

For a specific changeset:

~~~sql
SELECT id, author, filename, exectype, md5sum
FROM public.databasechangelog
WHERE id = '060-invoice-status-not-null'
  AND author = 'billing-team';
~~~

Verify:

- Mandatory changesets have entries with exact ID, author, and filename/logical path.
- Checksums match release policy.
- EXECTYPE matches expected execution mode; never confuse MARK_RAN with executed DDL.
- Zero unexpected out-of-scope changesets were recorded.
- Subsequent changesets intended for later phases remain pending as designed.

**PASS:** history matches the release with zero unexpected checksum or execution anomalies.

**FAIL:** missing changesets, checksum mismatch, unexpected MARK_RAN, or unexplained history. Halt rollout and reconcile before retrying.

Never manually edit DATABASECHANGELOG or MD5SUM to force a gate green. Identify the root cause and resolve through a reviewed Liquibase process.

## 9. Designing Gate G4: Schema and Data Postflight

Clean history is insufficient. Verify physical objects via DBMS metadata and post-condition queries.

Column check example:

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'invoice'
  AND column_name = 'status';
~~~

If the goal is NOT NULL, expect is_nullable = NO. Next, verify data:

~~~sql
SELECT COUNT(*) AS null_status_count
FROM public.invoice
WHERE status IS NULL;
~~~

Expect 0. For PostgreSQL indexes, verify valid/ready status; for FKs, verify constraints and validation state; for sequences, verify attributes and how applications allocate IDs.

Every change requires **clear quantitative or qualitative post-conditions**:

| Change Type | Example Completion Criteria |
|---|---|
| Add table | Table exists in target schema; columns/PK/FK/defaults match |
| Add column | Type, nullability, default accurate; app reads/writes cleanly |
| Add index | Index exists, matches columns/attributes, and is valid |
| Add UNIQUE | Constraint/index valid and zero duplicate rows exist |
| Add FK | FK matches columns/actions, zero orphans, validation passed |
| Backfill | Target row count, updated count, and post-check values pass |
| Change type | New type accurate; zero unexpected truncation/overflow |
| Drop object | Dependencies and consumers removed; post-conditions confirmed |

**PASS:** all mandatory post-conditions pass on the exact target database/schema.

**FAIL:** missing/wrong objects, invalid data, invalid indexes, or unplanned drift. Do not mark the release successful.

## 10. Designing Gate G5: Application and Operational Stability

A migration can be structurally sound while applications remain incompatible. Gate G5 checks the system after the database changes.

Typical checks required:

1. Applications start up and connect to the datasource cleanly.
2. ORM/schema validation reports no missing or mismatched mappings.
3. Runtime roles possess required privileges.
4. Smoke tests across critical read/write flows pass.
5. Invalid operations are rejected by constraints as designed.
6. Error rates, latency, and timeouts stay within thresholds.
7. Replication/CDC/downstream consumers catch up per criteria.
8. Old and new application versions remain compatible during rolling rollouts.
9. Background jobs, reports, and integrations do not fail on the new schema.

A single smoke test does not prove all business flows work. Select tests matching the changeset's blast radius and workflow criticality.

### Observation Window

For high-risk migrations, enforce a post-deploy observation window before expanding rollout. This window can be anchored to:

- A peak/off-peak traffic cycle.
- Completion of critical background jobs.
- Replication catch-up time.
- A representative volume of requests or transactions.
- Continuous error rate/latency compliance over a sustained interval.

Never declare stability after a few error-free minutes if real workloads only arrive hourly or in scheduled batches.

## 11. Defining Measurable PASS/FAIL Criteria

Every gate should express criteria in verifiable terms, avoiding vague phrases like "database behaves normally."

Example criteria table:

| Gate | PASS | FAIL |
|---|---|---|
| Target identity | DB/schema/role matches release manifest | Any component mismatches |
| Changelog validation | Validate succeeds, zero checksum conflicts | Parse/validation/checksum error |
| Pending changesets | Exact reviewed changeset set | Out-of-scope or missing mandatory changesets |
| Data precondition | All assertions match expected results | Violating data exists or uncheckable |
| SQL review | Preview matches plan and is approved | Unreviewed/destructive DDL present |
| Runtime execution | Update finishes in expected state | Errors, timeouts, or unreconciled partial failure |
| History | DATABASECHANGELOG matches identity/checksum | Missing, wrong, or abnormal status |
| Schema | Metadata satisfies post-conditions | Missing/wrong/invalid objects |
| Data | Assertions pass | Wrong or incomplete data |
| Application | Smoke tests and SLOs pass | Functional failures or threshold breach |
| Evidence | Logs, release, approvals, and results archived | Missing mandatory evidence |

Numeric thresholds must be configured per system. For example, if SLO requires p95 latency not to increase beyond an approved margin during observation, the pipeline must measure before/after p95 and evaluate against that exact margin. Never hardcode arbitrary numbers inside changesets.

### Distinguishing FAIL and UNKNOWN

- **PASS:** evidence exists and satisfies criteria.
- **FAIL:** evidence proves criteria violation.
- **UNKNOWN:** insufficient data or unable to inspect.

For mandatory gates, UNKNOWN must never default to PASS. For instance, if index metadata cannot be read due to missing privileges, the state is UNKNOWN—fix privileges or use an approved verification query.

## 12. Stage-by-Stage Stop Rules

| Stage | Stop Condition | Safe Next Action |
|---|---|---|
| Before update | Wrong target, validate error, checksum anomaly, precondition FAIL | Do not run; investigate config/changelog/data |
| After SQL preview | Unplanned DROP/ALTER, missing approval | Revise plan, re-review preview |
| During execution | Locks/resources/errors breach threshold | Halt opening next steps; assess running statement |
| Update failed | Unclear how far DDL committed | Transition to RECONCILIATION_REQUIRED; inspect objects and history |
| Postflight failed | Schema/data checks fail | Block dependent apps/waves; choose forward-fix/rollback/restore |
| Smoke test failed | DB valid but app incompatible | Halt app rollout; evaluate code rollback or forward-fix |
| Observation failed | SLO breached | Halt promotion/waves; investigate and shed load |
| Missing evidence | Cannot prove system state | Keep release open; gather missing evidence |

An update command returning an error does not guarantee all changes rolled back. With implicitly committing DDL or `runInTransaction=false` changesets, partial effects may persist. Always inspect before retrying.

## 13. Classifying States When Jobs Fail or Are Interrupted

For CI/CD or orchestrators, use explicit state definitions:

- **QUEUED:** selected, not yet started.
- **PREFLIGHT:** verifying target and preconditions.
- **RUNNING:** Liquibase executing.
- **SUCCEEDED:** update and all mandatory postflight checks passed.
- **FAILED:** categorized failure with database state clearly understood.
- **RECONCILIATION_REQUIRED:** job interrupted or partial failure with unclear state.
- **BLOCKED:** requires decision or intervention by accountable owner.
- **SKIPPED:** deferred/bypassed under an approved exception.

Example:

~~~text
QUEUED
  |
  v
PREFLIGHT ---- FAIL ----> BLOCKED
  |
 PASS
  v
RUNNING ------ ERROR ---> RECONCILIATION_REQUIRED
  |
  v
POSTFLIGHT --- FAIL ----> BLOCKED
  |
 PASS
  v
OBSERVING ---- SLO FAIL -> BLOCKED
  |
 PASS
  v
SUCCEEDED
~~~

These states belong to the pipeline/orchestrator; they are not Liquibase EXECTYPE values. DATABASECHANGELOG remains the source of changeset history in the database. A central registry serves as the orchestration state source.

If a worker crashes after Liquibase finishes but before recording SUCCEEDED, never mark FAILED and blindly re-run. Read DATABASECHANGELOG, inspect schema/data, confirm release ID, and only then reconcile the registry.

## 14. Handling Partial Failures and Recovery Decisions

When an error occurs, proceed in order:

1. **Halt new rollouts:** do not deploy to further tenants/waves or dependent apps.
2. **Preserve evidence:** logs, job ID, last statement, timestamps, DBMS session, and errors.
3. **Check process state:** is Liquibase still running, which session holds locks, is DDL cleaning up?
4. **Reconcile history:** which changesets were recorded, checksums, and EXECTYPE.
5. **Reconcile physical schema:** which objects were created/altered/dropped, are indexes valid, are constraints validated?
6. **Reconcile data:** were any rows partially backfilled/deleted/converted?
7. **Select path:** proceed, retry after reconciliation, roll back, forward-fix, or restore.
8. **Re-run gates:** preflight, review, postflight, and observation across affected scope.

### When to Retry?

Retry is appropriate only when transient causes are resolved and database state proves re-execution is safe. For example, a connection failure occurring before statements started can be retried after confirming zero impact.

### When Not to Retry?

- Invalid indexes or partial objects remain.
- DDL may have committed without history recorded.
- Backfill partially updated rows without checkpoints/idempotency.
- Unexplained checksum mismatch or schema drift.
- Constraint failed due to invalid data.
- Unclear whether the final statement completed.

### Choosing Rollback, Forward-Fix, or Restore

Rollback fits when changes have tested reversal logic and will not destroy new data. Forward-fix fits when applications already use the new schema or rollback increases risk. Restore/PITR suits cases requiring recovery of data or structures that migrations cannot safely reverse, with evaluated RPO/RTO and post-point transaction impact.

## 15. Setting Stop Thresholds for Resources and SLOs

Stop thresholds should map to specific risks:

| Metric | Example Predefined Threshold | Action if Breached |
|---|---|---|
| Lock wait | Maximum wait per SLA | Halt next step; identify blocking transactions |
| Statement duration | Bound per operation/maintenance window | Assess progress and impact before cancelling |
| Replication lag | Maximum acceptable lag | Pause waves; monitor catch-up |
| Disk free | Minimum space needed to finish index/table copy | Stop before exhaustion; free/expand space safely |
| CPU/I/O | Threshold preserving system latency | Reduce concurrency or pause waves |
| API error rate | Error budget/SLO limit | Halt promotion; investigate compatibility |
| p95/p99 latency | Maximum delta over baseline | Pause rollout or throttle load |
| Deadlocks/timeouts | Frequency above limit | Inspect lock ordering and workload |
| Backfill progress | Throughput or checkpoint failure | Pause data job and investigate |

These are threshold categories, not universal defaults. Operations must capture baselines from real systems, define measurement intervals, and distinguish alerts from hard stop thresholds.

Do not abort a migration already in cleanup without understanding the impact. Thresholds may force halting **promotion** immediately while the owner manages the active statement per the DBMS runbook.

## 16. Completion Criteria per Changeset

Each changeset should carry completion criteria matching its impact, recorded in reviews/PRs/runbooks:

~~~text
CHANGESET:
  id: 060-invoice-status-not-null
  author: billing-team
  target: customer_db / public
  expected_schema:
    - invoice.status exists
    - data_type = varchar(30)
    - is_nullable = NO
  expected_data:
    - count(status IS NULL) = 0
  liquibase_history:
    - id/author/path matches
    - checksum matches approved artifact
    - execution type is expected
  application:
    - runtime role can insert/update/read
    - invalid NULL write is rejected as designed
  operations:
    - error rate and latency within release SLO
    - replication lag within agreed limit
  decision: PASS / FAIL / UNKNOWN
~~~

This template shows reviewers clearly when a change is done. If a changeset only creates an index, criteria verify exact index definition and valid state; unrelated columns need not be checked. For data backfills, include expected row counts or business assertions.

Avoid generic criteria like "Liquibase update succeeded." Specify relevant objects, data, applications, and operational thresholds.

## 17. Completion Criteria for the Entire Release

A release closes only when all mandatory conditions pass:

### Technical

- Update finishes in the expected state.
- Mandatory changesets are accurately recorded in DATABASECHANGELOG.
- Zero unresolved checksum conflicts remain.
- Schema/objects satisfy post-conditions.
- Data assertions pass.
- Zero unreconciled partial failures remain.
- Applications and runtime roles function properly.

### Operational

- Error rates, latency, locks, and replication lag remain within thresholds.
- Mandatory tenants/databases in scope completed or have approved exceptions.
- No other migration job holds target ownership.
- Monitoring and alerts return to acceptable states.
- Post-release observation window completed if required by policy.

### Governance and Evidence

- Release ID, commit, artifact, and Liquibase version recorded.
- SQL preview, approvals, and execution logs archived.
- Preflight/postflight results and verifier identities archived.
- Schema/snapshot evidence or check query outputs archived per policy.
- Incidents/exceptions have assigned owners and remediation deadlines.
- Runbooks and release status updated.

If one tenant remains BLOCKED under an approved deferral, describe the overall release as a **partial rollout** or **completed with approved exceptions**—never report "all tenants succeeded." Status wording must accurately reflect scope.

## 18. Example: Releasing NOT NULL for invoice.status

Suppose the goal is adding a NOT NULL constraint to invoice.status.

**G0 — Release:** lock changelog commit, compatible code, tenant/database scope, and accountable owners.

**G1 — Preflight:**

- Verify database/schema/role.
- Validate changelog, inspect status and checksums.
- Count rows where status is NULL.
- Confirm running applications do not keep writing NULL.
- Confirm backup/forward-fix readiness and deployment window.

If NULLs remain, G1 FAILS. Run checkpointed backfill or repair data before retrying.

**G2 — SQL Review:**

- Confirm changeset adds only the expected constraint.
- Evaluate ALTER TABLE locking on the target DBMS/version.
- Inspect preconditions and rollback.
- Review estimated duration and impact on writers and apps.

**G3 — Execution:** run Liquibase update with a single owner while monitoring locks, statement duration, and error rates.

**G4 — Postflight:**

~~~sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'invoice'
  AND column_name = 'status';

SELECT COUNT(*) AS null_count
FROM public.invoice
WHERE status IS NULL;
~~~

Expect one status column with is_nullable = NO and null_count = 0. Check DATABASECHANGELOG to confirm the changeset.

**G5 — Application:** run smoke tests creating invoices with valid status, test missing status in a test database to confirm rejection as designed, and watch error rates and latency.

**G6 — Completion:** archive logs, query outputs, release ID, commit, approvals, and observation results. Close the release only when all mandatory gates PASS.

This example also shows that if G4 PASSES while G5 FAILS, the release must not be marked complete. The schema may be valid while the application remains incompatible.

## 19. Multiple Databases or Tenants: Per-Unit Completion

With database-per-tenant or schema-per-tenant setups, each tenant needs an independent outcome:

| Tenant | Liquibase Update | Postflight | Status |
|---|---|---|---|
| tenant_001 | PASS | PASS | SUCCEEDED |
| tenant_002 | PASS | FAIL | BLOCKED |
| tenant_003 | Not run | Not run | QUEUED |

Never use one shared DATABASECHANGELOG entry to infer all tenants ran. Each database/schema has its own history; the orchestration registry tracks per-tenant execution state.

The orchestrator can roll out via canaries and waves. If tenant_002 fails postflight, halt the next wave per policy, reconcile tenant_002, and decide whether tenant_003 may proceed independently. Base this decision on blast radius, application compatibility, and release policy.

**All tenants complete** applies only when every mandatory tenant in scope passes completion criteria. If any tenant is exempted or deferred, document the list, reason, approver, and deadline; never roll exceptions into a "succeeded" summary.

## 20. Integrating Gates into CI/CD

Pipelines should model each gate as a job/step with an explicit exit status:

~~~text
Build immutable release
        |
        v
G0: Approval + scope
        |
        v
G1: Target / validate / history / data preflight
        |
        v
G2: update-sql + review
        |
        v
G3: Liquibase update + monitoring
        |
        v
G4: DATABASECHANGELOG + schema + data assertions
        |
        v
G5: application smoke + SLO observation
        |
        v
G6: evidence + release completion
~~~

A job must never print "PASS" or exit 0 when an assertion fails. For example, a COUNT(*) query running without SQL errors yet returning 12 when 0 is expected must FAIL the gate.

Principles:

- Pin Liquibase, JDBC driver, and changelog artifacts.
- Pass explicit target identity, never unverified variables.
- Pull secrets from a secret manager; never print them to logs.
- Every gate archives outputs linked to release/execution ID.
- Production approval binds to reviewed artifacts and SQL.
- Block application deployment steps if mandatory postflight FAILS.
- Retry only after reconciliation if database state is unclear.
- Halt new waves when operational metrics exceed limits.

With Spring Boot, clearly assign migration ownership: application startup vs a dedicated CI/CD job. If a dedicated job runs Liquibase, runtime profiles typically disable auto-running the same changelog unexpectedly. DATABASECHANGELOGLOCK coordinates Liquibase processes, but does not replace deployment locks or pipeline gates.

## 21. Designing Gate and Evidence Reports

A release report should contain enough detail for an independent reviewer to audit the decision:

~~~text
RELEASE_ID: billing-2.4.1
CHANGELOG_COMMIT: <reviewed-commit>
LIQUIBASE_VERSION: <pinned-version>
TARGET:
  database: customer_db
  schema: public
  dbms: PostgreSQL
  version: <server-version>

GATES:
  G0_scope_and_approval: PASS
  G1_preflight: PASS
  G2_sql_review: PASS
  G3_execution: PASS
  G4_history_schema_data: PASS
  G5_application_observation: PASS
  G6_evidence: PASS

EXCEPTIONS: NONE
DECISION: COMPLETED
EVIDENCE:
  pipeline_job: <job-id>
  sql_review: <approval-id>
  preflight_results: <artifact-id>
  postflight_results: <artifact-id>
  logs: <artifact-id>
~~~

This is an illustrative content template. Exclude passwords, tokens, personal data, or URLs containing credentials. Artifacts may reference sensitive schema/object names, so enforce proper access controls.

If a gate does not apply, record **NOT_APPLICABLE** with rationale. If unverified, record **UNKNOWN**. If an exception is granted, record owner, scope, expiration, and closure criteria.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Relying solely on update exit code | Misses schema/data/app failures | Enforce postflight assertions |
| Not verifying target identity | Mutates wrong database | Identity gate before update |
| Treating UNKNOWN as PASS | Proceeds without evidence | UNKNOWN blocks mandatory gates |
| Stopping pipeline while abandoning active statement | Leaves partial DDL behind | Verify session and DBMS semantics |
| Retrying immediately after timeout | Re-execution or collision with partial objects | Reconcile history and schema first |
| Rolling back every error | Risks data loss or compatibility break | Choose rollback/forward-fix/restore by state |
| Checking only DATABASECHANGELOG | Misses post-migration drift | Inspect physical object metadata |
| Marking tenant succeeded before postflight | Registry state inaccuracies | Record SUCCEEDED only after all gates |
| Skipping observation window | Late outage discovery after wide rollout | Define observation criteria |
| Closing release with unrecorded exceptions | Misrepresents completion level | Document partial rollout/approved exceptions |

## 23. Checklist for Setting Stop Points and Completion Criteria

**Before Execution**

- [ ] Release ID, commit, artifact, and changelog pinned.
- [ ] Target database/schema/tenants confirmed.
- [ ] Migration owner and approvers assigned.
- [ ] Liquibase/JDBC/DBMS versions match support matrix.
- [ ] Validate, status, checksums, and preconditions pass.
- [ ] Data satisfies pre-migration conditions.
- [ ] SQL preview reviewed and approved.
- [ ] Rollback/forward-fix/restore plan evaluated.
- [ ] Lock, duration, resource, and SLO thresholds set.

**During Execution**

- [ ] Single owner runs update against target.
- [ ] Logs, DATABASECHANGELOGLOCK, and sessions monitored.
- [ ] Lock waits, resources, replication, and app metrics within limits.
- [ ] Next wave blocked until current gate passes.
- [ ] On failure, rollout halted and partial state verified before retry.

**After Execution**

- [ ] DATABASECHANGELOG matches changeset identity/checksum/EXECTYPE.
- [ ] Schema and objects satisfy post-conditions.
- [ ] Data assertions pass.
- [ ] Runtime role and application smoke tests pass.
- [ ] SLOs and observation window satisfied.
- [ ] Each tenant/database in scope has an individual status.
- [ ] Evidence, approvals, logs, and release record archived.
- [ ] Exceptions have owner, rationale, and expiration.
- [ ] Release closed only once all mandatory conditions pass.

With **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, safe deployment requires explicit stop points from release definition through release closure. Each gate must state concrete evidence and PASS/FAIL criteria; whenever state is unclear, halt rollout and reconcile the actual database before retrying. Confirm completion only when Liquibase history, schema, data, applications, operational metrics, and release evidence all satisfy agreed criteria. This discipline helps teams catch drift early, bound blast radius, and make grounded recovery decisions rather than trusting a single update-succeeded message.
