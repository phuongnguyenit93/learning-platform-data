# Post-Deployment Verification and Archiving Execution Evidence

## 1. Purpose and Context

A Liquibase command exiting with code 0 is an important signal, yet it is insufficient on its own to declare a database release successful. A pipeline may apply the right changesets while the application still fails to read the new column; a migration may create an index that remains invalid; a backfill may miss a subset of rows; or the application may start cleanly only to hit business errors under live traffic.

**Post-deployment verification** is the deliberate suite of checks designed to prove that the database reached the expected state, the application is compatible with the new schema, and operational impacts stay within acceptable bounds. **Execution evidence** is structured, archived information enabling others to trace who deployed, which artifact was used, which changesets ran, which checks passed, and which exceptions remain.

This lesson belongs to the **CI/CD** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module teaches how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **post-deployment verification and archiving execution evidence**, linking Liquibase history to schema state, data, application behavior, and release records.

After completing this lesson, you should be able to:

1. Design verification layers before, during, and after migrations.
2. Reconcile the release artifact against changesets, checksums, and DATABASECHANGELOG.
3. Verify DATABASECHANGELOGLOCK is released with no competing migrations running.
4. Inspect schema, indexes, constraints, data, and privileges post-deployment.
5. Run smoke tests and monitor metrics/logs to confirm application compatibility.
6. Distinguish technical evidence from release approval decisions.
7. Archive an evidence bundle with provenance, timestamps, outcomes, and auditability.
8. Establish release gates, handle failed checks, and protect sensitive data.

## 2. Why Is Post-Migration Verification Needed?

Migrations alter the database, yet the ultimate goal is keeping the system operating reliably. A changeset can execute cleanly and still fall short of real-world requirements:

- A new column exists, yet the application points to a different database.
- An index exists with the wrong columns, column order, predicate, or validity state.
- A constraint was created unvalidated or fails to enforce expected invariants.
- A backfill statement succeeded while skipping a segment of records.
- Runtime grants were omitted, causing permission errors when the app touches the new object.
- The migration spiked lock wait times, query latency, or replication lag.
- Older application instances are incompatible with the new schema.
- The pipeline finished migrating, yet rollout or smoke tests failed.

Consequently, outcomes must be evaluated across multiple layers:

| Verification Layer | Question to Answer |
|---|---|
| Artifact and configuration | Were the exact commit, changelog, Liquibase version, and target database used? |
| Liquibase history | Were expected changesets recorded accurately? |
| Locks and coordination | Is another migration still running or holding a lock? |
| Schema | Do live objects and definitions match design? |
| Data | Do backfills, constraints, and business invariants hold? |
| Application | Does the rolled-out version read/write the schema properly? |
| Operations | Are error rates, latency, lock waits, and replication lag healthy? |
| Evidence | Can outcomes and provenance be proven and traced? |

Do not collapse everything into one single check. Each layer catches a distinct class of failures.

## 3. Defining Success Criteria Before Deployment

A check is useful only when the expected state is known. Before releasing, translate migration requirements into observable assertions.

Example for adding column `customer.status` and backfilling a default value:

| Requirement | Verification Criterion |
|---|---|
| `status` column created | Column exists in `app` schema with designed data type, nullability, and default |
| Backfill complete | Zero rows within migration scope still have `status IS NULL` |
| Constraint valid | Constraint exists, matches definition, and is validated if supported by DBMS |
| Runtime accessible | Runtime role holds required privileges |
| Application compatible | Endpoints reading/writing `customer` succeed |
| Migration recorded | Changeset has matching record in DATABASECHANGELOG |
| Clean pipeline state | DATABASECHANGELOGLOCK is released after job completion |

Assertions must capture business semantics. For instance, verifying `COUNT(*) WHERE status IS NULL = 0` holds for existing rows but does not prove the application keeps writing valid statuses. Verify new write paths or protective constraints as well.

### 3.1. Classifying Assertions

- **Existence:** does the object exist?
- **Definition:** does the object have the exact type, columns, predicate, constraints, and options?
- **Data:** does data satisfy business conditions?
- **Permission:** can the runtime principal execute required operations?
- **Behavior:** does the application execute business flows cleanly?
- **Performance:** does the change stay within latency, lock, and resource thresholds?

Never substitute an existence assertion for a definition or behavior assertion. An index with the right name but wrong definition is still an incomplete migration.

## 4. Capturing Pre-Deployment Baseline State for Comparison

Post-deployment verification carries far greater value when compared against a pre-migration baseline. Before running `update`, the pipeline should record:

- Non-sensitive database identifier, DBMS, and version.
- Artifact, commit, and changelog version.
- Liquibase version and JDBC driver.
- `status --verbose` output or pending changeset state.
- `validate` results.
- Selected contexts, labels, and parameters.
- DATABASECHANGELOG and DATABASECHANGELOGLOCK state.
- Baseline metrics such as connection count, lock waits, latency, and replication lag.
- Baseline data assertions for critical tables when backfills or transformations run.

Baselines distinguish release-induced changes from pre-existing state. Never store passwords, tokens, or sensitive data in evidence.

### 4.1. Using the Exact Approved Artifact

Artifacts must remain immutable from `validate` through `update`. Rebuilding between steps risks packaging different changelogs or SQL than what was reviewed.

Record at minimum:

- Git commit or release tag.
- Artifact name/version and checksum.
- Liquibase version.
- JDBC driver version.
- Master changelog path.
- Non-sensitive contexts, labels, and parameters.
- Database/environment identifier.
- Pipeline run ID.

If external SQL files sit alongside YAML/XML, include them in the artifact manifest or verify their presence in the verified bundle. Recording only the master path does not prove child files match the reviewed build.

## 5. Verifying Liquibase Outcomes

### 5.1. validate

`validate` checks changelog structure, resource references, and Liquibase-supported checks. It is valuable before and after packaging the artifact, yet it does not perform a full comparison of live schema against business requirements.

Example:

~~~bash
liquibase --defaults-file=liquibase.properties validate
~~~

Run with the exact artifact and target environment configuration. Validating under one set of DBMS, contexts, or parameters and updating under another invalidates the check's representativeness.

### 5.2. status --verbose

`status --verbose` inspects pending changesets for the active database and filters:

~~~bash
liquibase --defaults-file=liquibase.properties status --verbose
~~~

Before `update`, the pending list should match the release plan. After `update`, no mandatory release changesets should remain pending. If any remain, determine whether they were filtered out, excluded by `dbms`, or left incomplete.

Do not assume every pending entry is an error: a changeset may target another DBMS or an unselected context/label by design. Evidence should record active filters to explain the output.

### 5.3. history and DATABASECHANGELOG

Depending on your Liquibase version, the `history` command outputs deployment history. The DATABASECHANGELOG table remains the authoritative metadata source for reconciling changesets.

Key columns:

- `ID` and `AUTHOR`: changeset identity.
- `FILENAME`: recorded logical or file path.
- `DATEEXECUTED` and `ORDEREXECUTED`: execution timestamp and sequence.
- `EXECTYPE`: execution outcome recorded by Liquibase.
- `MD5SUM`: checksum stored by Liquibase for the changeset.

Illustrative query:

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
ORDER BY orderexecuted DESC;
~~~

Exact table/schema names and identifier casing depend on DBMS and configuration. Run read-only queries; never alter or delete rows just to force a pipeline green.

### 5.4. Verifying Specific Changesets

Reconcile the expected changesets against DATABASECHANGELOG:

| Field | What to Verify |
|---|---|
| `ID` | Matches expected release changesets |
| `AUTHOR` | Matches expected author identity |
| `FILENAME` | Matches managed logical/path identity |
| `MD5SUM` | Matches artifact and Liquibase version |
| `EXECTYPE` | Matches expected execution outcome |
| `DATEEXECUTED`/`ORDEREXECUTED` | Falls within the release window and logical order |

Do not merely count new rows in DATABASECHANGELOG. A changeset could have `MARK_RAN` or an `EXECTYPE` other than `EXECUTED`; verify why and confirm approval for that outcome.

## 6. Checksums and Artifact Integrity

Liquibase stores changeset checksums in DATABASECHANGELOG to detect content alterations according to its version's checksum algorithm. This is a cornerstone of immutable migration history.

When verifying:

1. Identify the deployed commit/artifact.
2. Verify changeset ID/author/path.
3. Run `validate` with the exact Liquibase version.
4. Inspect any checksum mismatches.
5. Review intentional mechanisms like `runOnChange`/`runAlways` or `validCheckSum`.
6. Record findings and remediation decisions.

Never run `clear-checksums` as routine post-deployment verification. That command forces Liquibase to recompute checksums on the next run; it does not prove the schema is right and can mask unauthorized edits to historical changesets.

Do not write custom checksum string comparisons that ignore Liquibase version prefixes or normalization rules. Use the pinned Liquibase tool and `validate` to interpret checksums.

### 6.1. Checksums Do Not Prove Database Correctness

Checksums verify parity between changeset contents and recorded history. They do not prove that:

- A DBA did not manually alter the schema afterward.
- SQL created objects exactly as required.
- Data backfills finished completely.
- The application holds runtime access.
- Indexes deliver expected performance.
- The migration caused no side effects outside the database.

Therefore, verify catalogs, schemas, data, and application behavior independently.

## 7. Verifying DATABASECHANGELOGLOCK

Liquibase uses DATABASECHANGELOGLOCK to coordinate migrations. After a clean `update`, the lock is normally released.

Illustrative query:

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
~~~

Typical post-deployment criteria:

- No lock remains held by a finished job.
- No unexpected concurrent migration job is running.
- No orphaned DBMS session continues running SQL.
- If `LOCKED=true`, the holder and live state are explicitly accounted for.

`locked=false` does not prove the migration succeeded; a changeset could have failed earlier. Conversely, `locked=true` does not automatically indicate a stale lock; a legitimate migration may still be running.

Never blindly call `release-locks` in post-deploy cleanup. First check old processes/sessions and the lock holder. Releasing a lock only clears coordination metadata—it neither rolls back SQL nor terminates active DBMS queries.

## 8. Verifying the Live Schema

Schema checks must verify **definitions**, not mere existence.

For each object introduced or altered by the release, verify:

- Exact database and schema.
- Exact name, data type, length/precision/scale.
- Nullability, defaults, and generated/identity behavior.
- Primary key, foreign key, unique, and check constraints.
- Index columns, column order, predicates, access method, and validity state.
- View, function, and procedure definitions.
- Owners, grants, and dependencies.
- Validated/enabled status where supported by the DBMS.

Example column inspection on PostgreSQL:

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'customer'
  AND column_name = 'status';
~~~

The same query will not behave identically across every DBMS; use appropriate system catalogs and understand data type mappings. `information_schema` may omit vendor-specific attributes.

### 8.1. Checking Indexes

An index with the right name but wrong columns or predicate fails migration requirements. On PostgreSQL, inspect definition and state:

~~~sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'app'
  AND tablename = 'customer';
~~~

For concurrently created indexes, check validity flags in system catalogs when partial failure is possible. Other DBMSs require their respective catalog queries.

### 8.2. Checking Constraints

Confirm constraints exist, cover the intended columns, and are enabled/validated. For example, a foreign key may be created unvalidated depending on DBMS and migration flags. When existing rows must satisfy the constraint, seeing the object in the catalog is not enough.

## 9. Verifying Post-Migration Data

For DML/backfills, run targeted, load-bounded data assertions.

Example checking zero NULLs remain in `status`:

~~~sql
SELECT COUNT(*) AS rows_missing_status
FROM app.customer
WHERE status IS NULL;
~~~

Expected result may be `0`, provided business requirements truly mandate a non-null `status` on every row.

Other checks:

- Before/after row counts per expected rules.
- Count of rows backfilled within scope.
- Zero duplicate keys.
- Zero orphaned foreign keys.
- Monetary totals or quantities reconciled against authoritative sources.
- New data formats and ranges stay valid.
- Sequences/identity columns continue generating non-colliding values.
- Designed idempotent DML can re-run without creating duplicates.

Avoid unbounded full-table `COUNT(*)` queries on huge production tables if they impose needless load. Use indexes, partitions, batch counters, or counts captured during migration. Document the scope and limits of each check.

### 9.1. Sampling and Aggregate Checks

Sample checks catch formatting or mapping bugs. Aggregate checks catch count or sum drift. For financial or audit data, reconcile against independent sources and business rules rather than querying only the freshly migrated table.

## 10. Verifying Privileges and Principals

A migration can create an object while omitting runtime grants. DATABASECHANGELOG records success, yet the application hits permission-denied errors.

Post-checks must confirm:

- Correct runtime principal.
- Required `SELECT`/`INSERT`/`UPDATE`/`DELETE`/`EXECUTE` grants are present.
- Runtime role holds no unintended DDL or administrative privileges.
- New object owners align with ownership standards.
- Default privileges apply to newly created objects if design relies on them.
- Liquibase metadata schemas remain protected from unnecessary runtime access.
- Credentials/secrets match the target environment.

Execute verification queries or tests using the actual runtime role, never an owner or migrator role impersonating the app.

## 11. Post-Migration Application Testing

### 11.1. Smoke Tests

Smoke tests confirm critical paths function after rollout. Examples:

- Application boots and passes readiness probes.
- Database connection succeeds.
- Reading a record via repository/DAO works.
- Creating and updating a cleanable test record works.
- Key business endpoints return expected responses.
- Background jobs or consumers read the new schema cleanly.
- Runtime role encounters zero permission errors.

Smoke tests need appropriate test data and isolation. Never trigger real payments, real emails, or external side effects without sandboxes or idempotency.

### 11.2. Application and Schema Compatibility

During rolling deployments, old and new versions run side by side. Migrations should follow expand-contract where appropriate:

1. Expand: add new columns/tables while preserving compatibility with the old app.
2. Deploy the new application able to read/write the new structure.
3. Backfill and verify data.
4. Switch traffic/code paths to the new structure.
5. Contract only: drop legacy columns/objects after all consumers stop using them.

Post-deploy verification must confirm older consumers keep working throughout the transition. Never drop a column immediately after deploying new code if older replicas, background jobs, or reports still depend on it.

### 11.3. Checking Consumers Outside the Main Application

A schema may also serve:

- Batch jobs.
- ETL/ELT pipelines.
- BI and reporting tools.
- CDC/replication streams.
- Stored procedures or triggers.
- Other services querying the database directly.

Include critical consumers on the checklist or maintain explicit schema contracts. Calling a single smoke-test endpoint does not prove the broader ecosystem remains compatible.

## 12. Observing Metrics and Logs Post-Deployment

After the migration completes, monitor signals over an observation window suited to your workload:

| Signal | What to Watch |
|---|---|
| Application error rate | Spikes in SQL, mapping, constraint, or permission errors |
| Latency p95/p99 | Slow queries from plan changes, missing indexes, or locks |
| Database CPU/I/O | Unusual load from migrations or new queries |
| Lock waits / deadlocks | Lingering migration blocks or workload contention |
| Connection pool | Pool exhaustion, timeouts, or connection leaks |
| Replication lag | Large changes causing WAL/binlog backlogs |
| Disk / temp space | Index builds, sorts, or backfills consuming storage |
| Background jobs | Consumer/batch failures following schema change |
| Business metrics | Transaction rates, order counts, totals, or core flows |

Set thresholds using baselines and SLOs. Do not treat every brief fluctuation as an outage, yet maintain explicit criteria for continuing, halting rollout, or declaring an incident.

### 12.1. Monitoring During Migration

Collect key metrics while the migration runs:

- Wait time for DATABASECHANGELOGLOCK.
- Per-changeset duration.
- Statement durations and lock waits.
- Row counts processed during backfills.
- Replication lag and WAL/binlog generation rate.
- Remaining disk capacity.
- Active connection and session counts.

Never log full row payloads or secret values for extra detail. Correlation IDs and changeset identities generally suffice to join pipeline logs with DBMS logs.

## 13. Distinguishing Migration Success from Release Success

A database release progresses through distinct states:

| State | Meaning |
|---|---|
| Artifact validated | Changelog passed Liquibase validation |
| Migration started | Job connected and began coordination |
| Changesets applied | Liquibase recorded changesets as applied |
| Schema/data verified | Database assertions passed |
| Application deployed | New application version rolled out |
| Smoke tests passed | Critical functional paths succeeded |
| Observation window passed | Metrics/logs remained within thresholds |
| Release accepted | Authorized owner/process accepted the release |

Never equate migration success with overall release success while application, data, or observation gates remain pending.

If the migration succeeded while smoke tests failed, record both outcomes separately. Never re-run the migration to fix an application bug. Investigate compatibility, grants, and configuration, and decide on rollback or forward-fix per runbook.

## 14. Designing a Pipeline with Explicit Gates

Reference pipeline:

~~~text
Build changelog artifact
        |
        v
Validate + verify resources
        |
        v
Review update-sql / approval
        |
        v
Capture pre-deploy baseline
        |
        v
Liquibase update (single owner)
        |
        v
Verify DATABASECHANGELOG + LOCK
        |
        v
Verify schema + data + grants
        |
        v
Deploy / rollout application
        |
        v
Smoke tests + consumer checks
        |
        v
Observe metrics and logs
        |
        v
Store evidence bundle
        |
        v
Release gate / approval
~~~

Depending on expand-contract design, the application may roll out before migration or after migration. What matters is declaring dependencies and compatibility explicitly rather than forcing a single rigid order on every change.

### 14.1. Gates Should Produce Structured Outcomes

Each check should emit a structured status such as `PASS`, `FAIL`, `WARN`, or `NOT_APPLICABLE`, with timestamp, data source, and rationale. Do not merely grep logs for the word `SUCCESS`.

Example:

| Check | Result | Evidence |
|---|---|---|
| Liquibase validate | PASS | validate log + artifact digest |
| Expected changesets | PASS | DATABASECHANGELOG query |
| Lock released | PASS | DATABASECHANGELOGLOCK query |
| Schema assertions | PASS | catalog query output |
| Backfill completeness | PASS | aggregate query |
| Application smoke | PASS | test run ID |
| Error-rate window | WARN | monitoring snapshot |
| Release approval | PENDING | approval record |

`WARN` does not automatically mean `FAIL`; policy must define which thresholds permit proceeding and who holds authority to grant exceptions.

## 15. Archiving Execution Evidence (Evidence Bundle)

An evidence bundle is a compact, structured set of artifacts enabling others to reconstruct release decisions. It may include:

1. Release ID, pipeline run ID, and environment.
2. Git commit/tag and artifact digest.
3. Master changelog path and referenced SQL files.
4. Liquibase, JDBC driver, and DBMS versions.
5. Contexts, labels, and parameter names used (no secret values).
6. Results of `validate`, `status`, and `update`.
7. List of changesets with recorded `EXECTYPE` and checksums.
8. Post-migration DATABASECHANGELOGLOCK state.
9. Schema, data, and grant assertion outcomes.
10. Smoke test and consumer test run IDs.
11. Metrics/logs across the observation window.
12. Approvals, exceptions, and accountable owners.

You do not need to copy full raw database logs into a single file. Store pointers to access-controlled logging/monitoring systems along with the exact query, dashboard, and time range.

### 15.1. Example JSON Manifest

~~~json
{
  "releaseId": "orders-2026.11.19.3",
  "pipelineRunId": "run-18427",
  "environment": "staging",
  "database": {
    "identifier": "orders-staging",
    "dbms": "PostgreSQL",
    "version": "16"
  },
  "artifact": {
    "gitCommit": "a1b2c3d4",
    "digest": "sha256:...",
    "masterChangelog": "db/changelog/db.changelog-master.yaml"
  },
  "liquibase": {
    "version": "4.x",
    "contexts": ["staging"],
    "labels": ["release"]
  },
  "checks": {
    "validate": "PASS",
    "expectedChangesets": "PASS",
    "lockReleased": "PASS",
    "schemaAssertions": "PASS",
    "dataAssertions": "PASS",
    "applicationSmoke": "PASS",
    "observationWindow": "PASS"
  },
  "result": "ACCEPTED"
}
~~~

This is an illustrative format, not a mandatory schema. Digests, versions, and check results must come from real tooling. Never submit placeholder values as evidence for an actual release.

### 15.2. Evidence Must Carry Provenance

Each record should establish:

- Who or which job generated it?
- At what timestamp and timezone?
- Which database and environment?
- Which artifact and commit?
- Which command or assertion ran?
- What was the outcome and exit code?
- Was it altered after creation?

Store manifests with checksums or signatures in an artifact store or evidence system. A self-reported JSON file alone does not guarantee authenticity; protect storage with access control and auditing.

## 16. Securing Evidence and Logs

Evidence can reveal database names, schemas, queries, object names, SQL errors, or business data. Safeguard it by:

- Never storing passwords, tokens, private keys, or resolved secrets.
- Masking sensitive identifiers per organizational policy.
- Never writing sample data containing PII into uncontrolled logs.
- Restricting read access to evidence by role.
- Encrypting at rest and in transit where required.
- Enforcing audit retention policies.
- Auditing downloads, edits, and deletions of evidence.
- Linking to access-controlled logs instead of replicating raw data widely.

Never store raw JDBC URLs containing usernames, passwords, or sensitive parameters. Use normalized database identifiers.

### 16.1. Store Queries and Summary Results, Not Excess Data

For data assertions, archiving the normalized query, result count, expected threshold, and `PASS`/`FAIL` outcome usually suffices. Do not dump every matching row into evidence.

## 17. Handling Failed Post-Verification Steps

When an assertion returns `FAIL`, halt the pipeline per policy and classify the failure:

| Failure Type | Example | Remediation |
|---|---|---|
| Wrong artifact/target | Digest mismatch or wrong database identifier | Stop immediately; do not roll out |
| History mismatch | Mandatory changeset pending or checksum mismatch | Reconcile artifact, contexts/labels, and DATABASECHANGELOG |
| Abnormal lock | Lock still held after job finished | Verify holder/session before intervening |
| Schema mismatch | Column, index, or constraint has wrong definition | Inspect SQL, DBMS behavior, and out-of-band changes |
| Data assertion fail | Incomplete backfill or invariant violation | Halt rollout; evaluate resume, forward-fix, or restore |
| Permission fail | Runtime role lacks access to new objects | Fix grants through a reviewed migration/process |
| Smoke test fail | Endpoint errors or ORM mapping failure | Hold rollout; inspect schema/app compatibility |
| Metric threshold breach | Latency, locks, or replication lag spikes | Pause rollout or escalate incident per SLO |
| Incomplete evidence | Missing logs or untraceable artifact | Do not mark release accepted |

Never automatically roll back everything whenever a smoke test fails. Rollback can lose newly written data or break running application instances. Choose rollback, forward-fix, or restore based on the runbook and actual database state.

### 17.1. Conditional Post-Check Retries

Eventual-consistency checks may warrant a short wait and retry—such as waiting for replication lag to settle or a service rollout to stabilize. Retry only when:

- The assertion is purely read-only with zero side effects.
- Retries have bounded deadlines and attempt caps.
- Before/after results are recorded.
- Retries do not mask structural or data defects.
- Migrations are never re-run simply because a smoke test was momentarily unready.

## 18. Example Requirement-Driven Post-Check Queries

Suppose a changeset adds column `status`, creates an index, and backfills status values for `customer`.

### 18.1. Checking Column and Type

Query DBMS system catalogs to confirm `app.customer.status` has the designed type and nullability. The `information_schema.columns` example earlier covers standard attributes; use vendor-specific catalogs for specialized types.

### 18.2. Checking Data

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(status) AS rows_with_status,
    COUNT(*) FILTER (WHERE status IS NULL) AS rows_missing_status
FROM app.customer;
~~~

`FILTER` syntax here is PostgreSQL-specific. On other DBMSs, use `CASE WHEN` or equivalent syntax. Compare against predefined expected thresholds rather than logging raw numbers without acceptance criteria.

### 18.3. Checking Invalid Data

~~~sql
SELECT COUNT(*) AS invalid_status_rows
FROM app.customer
WHERE status NOT IN ('ACTIVE', 'INACTIVE', 'PENDING')
   OR status IS NULL;
~~~

If `status` permits other values, adjust the assertion to match the true domain. If the column is intentionally nullable by design, do not treat `IS NULL` as a failure criterion.

### 18.4. Checking Index Usage

Index existence does not guarantee the query planner uses it. For critical queries, inspect `EXPLAIN` or query plans against representative data. Never run `EXPLAIN ANALYZE` on statements with side effects or production workloads without assessing execution cost first.

Combine query plans with post-rollout metrics to confirm the index delivers the intended speedup without excessive write amplification.

## 19. Verification Across Multiple DBMSs

A multi-DBMS pipeline must run assertions tailored to each engine. Never assume PostgreSQL catalog queries work on MySQL, Oracle, or SQL Server.

| Category | PostgreSQL | MySQL/MariaDB | SQL Server | Oracle |
|---|---|---|---|---|
| Columns/types | `information_schema` + `pg_catalog` | `information_schema` + metadata | `sys.columns`/`sys.types` | `USER_TAB_COLUMNS`/`ALL_TAB_COLUMNS` |
| Indexes | `pg_indexes`/`pg_index` | `information_schema.statistics` | `sys.indexes`/`sys.index_columns` | `USER_INDEXES`/`USER_IND_COLUMNS` |
| Constraints | `information_schema`/`pg_catalog` | `table_constraints`/`key_column_usage` | `sys.check_constraints`/`sys.foreign_keys` | `USER_CONSTRAINTS` |
| Routines | `pg_proc`/`pg_get_functiondef` | `information_schema.routines` | `sys.objects`/`sys.sql_modules` | `USER_OBJECTS`/`USER_SOURCE` |
| Sessions/locks | `pg_stat_activity`/`pg_locks` | `processlist`/`performance_schema` | DMVs | Dynamic performance views |

Catalog read privileges vary by DBMS and principal. Grant only necessary metadata read access; never elevate migration or runtime roles to full admin just to power a dashboard.

## 20. Recording Evidence per Changeset

For major releases, attach verification results at the changeset level rather than recording only a single aggregate pass/fail.

An internal table or manifest might capture:

| Field | Example |
|---|---|
| Release ID | `orders-2026.11.19.3` |
| Changeset identity | `520-add-customer-status` / `platform-team` |
| Changelog path | `db/changelog/changes/520-add-customer-status.yaml` |
| Checksum | Value read from DATABASECHANGELOG |
| Execution type | `EXECUTED` |
| Start/end | UTC timestamps |
| DBMS | `PostgreSQL 16` |
| Postcondition | `status` column exists; null rows = 0 |
| Application check | `customer-read-write-smoke` PASS |
| Evidence reference | URI/log query ID in storage system |

Do not build a redundant second audit system duplicating DATABASECHANGELOG unless mandated. The evidence bundle adds release context and verification results; DATABASECHANGELOG remains Liquibase's authoritative changeset history.

## 21. Relationship Between Evidence and Rollback/Forward-Fix Decisions

Post-deployment evidence guides incident response:

- If changesets ran, schema/data assertions passed, and smoke tests passed, the release can enter the observation window.
- If changesets ran yet data assertions failed, scope the bad data and choose forward-fix or restore.
- If history records the changeset yet the schema is wrong, investigate out-of-band edits, wrong targets, or DBMS errors.
- If the schema changed yet history was not recorded, check transaction boundaries and execution state before retrying.
- If the app fails while the database passes, inspect compatibility, configuration, and privileges before rolling back.

Never use evidence to rubber-stamp an invalid state. If granting an exception, record who approved it, the rationale, expiration, and follow-up actions.

## 22. Release Closure Criteria

A release can be marked `ACCEPTED` when all mandatory conditions pass:

1. Artifact and database target match expectations.
2. Liquibase `validate`/`status`/`history` align with the release plan.
3. Mandatory changesets show acceptable execution results.
4. DATABASECHANGELOGLOCK shows no abnormal state.
5. Schema, data, and grant assertions pass.
6. Application and critical consumers pass smoke tests.
7. Metrics and logs remain within thresholds across the observation window.
8. The evidence bundle is archived and accessible to authorized personnel.
9. Any exceptions have explicit owners and approvals.
10. Recovery plans/runbooks are ready if subsequent issues arise.

Not every release requires the same volume of assertions. Adding an index may emphasize index definition, lock/performance impact, and query plans; backfilling financial data demands deeper business reconciliation.

## 23. Pre- and Post-Deployment Checklist

### Pre-Deployment

- [ ] Schema/data/app criteria are written as verifiable assertions.
- [ ] Baseline and database target are recorded.
- [ ] Commit, artifact digest, and Liquibase/JDBC versions are pinned.
- [ ] `validate` and `status` run with accurate contexts/labels.
- [ ] SQL previews are reviewed where required.
- [ ] Release owner and single-writer coordination are established.
- [ ] Metric thresholds, observation window, and recovery plan exist.
- [ ] Evidence storage enforces appropriate access control and retention.

### Post-Migration

- [ ] DATABASECHANGELOG records expected changesets, paths, checksums, and `EXECTYPE`.
- [ ] No unplanned mandatory changesets remain pending.
- [ ] DATABASECHANGELOGLOCK is released; no old sessions remain active.
- [ ] Schema objects match designed definitions, owners, and state.
- [ ] Data, backfills, and constraints satisfy assertions.
- [ ] Runtime role executes required operations without excessive privileges.
- [ ] Application, batch jobs, and critical consumers pass smoke tests.
- [ ] Error rate, latency, lock waits, replication lag, and resources stay within thresholds.
- [ ] Evidence bundle captures provenance, timestamps, artifacts, and outcomes.
- [ ] Exceptions and approvals are documented prior to marking accepted.

## 24. Conclusion

Post-deployment verification must prove three things: **Liquibase accurately recorded the changes, the live database matches the expected schema and data, and the application operates compatibly**. DATABASECHANGELOG, checksums, and DATABASECHANGELOGLOCK provide evidence of history and coordination; catalogs, data queries, runtime privileges, smoke tests, and metrics provide evidence of live state.

The evidence bundle ties those outcomes to the commit, artifact, tool versions, target database, pipeline run, and approvers. Evidence must carry clear provenance, timestamps, access controls, and retention while excluding secrets and excess data. Release gates rely on predefined assertions, and any exception requires an owner and recorded decision.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, this discipline makes migrations verifiable across dev, test, staging, and production—supporting failure investigation, rollback vs. forward-fix decisions, and trustworthy deployment history.
