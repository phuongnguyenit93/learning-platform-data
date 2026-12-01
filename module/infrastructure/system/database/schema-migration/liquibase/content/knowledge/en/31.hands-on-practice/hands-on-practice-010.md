# Finalizing the Migration Review Process and Acceptance Criteria

A changeset executing without errors is not enough to declare a migration accepted. The database may have applied DDL yet lack grants for the application; a backfill may finish technically yet touch the wrong row count; an index may exist yet be invalid; or history may record a changeset while a consumer still relies on the old schema. Migration acceptance must simultaneously confirm **the right changes, the right data, the right environment, the right privileges, application compatibility, and recoverability**.

This lesson belongs to the **Hands-on Practice** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson builds an end-to-end review process from intake through post-deployment, establishing control gates, measurable acceptance criteria, role ownership, and archived evidence for auditability.

## 1. What Does Migration Acceptance Mean?

**Migration review** is the activity of inspecting design, changelogs, SQL, data impact, operational impact, and recovery plans before permitting deployment.

**Migration acceptance** is the evidence-backed confirmation that changes achieved the expected state after execution, and that the application and dependent systems operate cleanly under the new contract.

These two activities are related but occur at different points in time:

- Pre-deployment review answers: is the change safe and deployable according to plan?
- Post-deployment acceptance answers: did the live database actually reach the committed state?

A green pipeline proves only that pipeline steps finished under their configured checks. If a pipeline merely runs `liquibase update` and checks the exit code, it has not necessarily verified data accuracy, runtime permissions, performance, consumers, or rollback readiness.

### 1.1. Six Dimensions of Acceptance

| Dimension | Question to Answer | Typical Evidence |
|---|---|---|
| Schema contents | Are objects defined accurately and in the right schema? | Metadata catalogs, schema diffs, verification queries. |
| Data | Is backfilled/seeded data complete, accurate, and duplicate-free? | Counts, aggregates, invariants, source reconciliation. |
| Liquibase history | Are changesets recorded accurately with consistent checksums? | DATABASECHANGELOG, `status`, deployment logs. |
| Privileges and security | Do migration and runtime roles hold the right privileges? | Grants, current user checks, permission tests. |
| Compatibility and operations | Are apps, consumers, locks, latency, and replication healthy? | Integration/smoke tests, metrics, logs. |
| Recoverability | Can failures be handled without unintended data loss? | Rollback SQL, forward fix, backup/PITR, and drills. |

Never substitute one dimension for another. A clean schema diff does not prove a backfill is accurate; rows in DATABASECHANGELOG do not prove the runtime application has permission to read a new table.

## 2. End-to-End Workflow from Request to Acceptance

A practical workflow can be structured into eight gates. Each gate has inputs, an accountable owner, and exit criteria to advance.

~~~mermaid
flowchart TD
    A[1. Request intake and scoping] --> B[2. Schema and data design]
    B --> C[3. Review changelog and SQL]
    C --> D[4. Validate and test on representative DB]
    D --> E[5. Readiness and deployment approval]
    E --> F[6. Monitored execution]
    F --> G[7. Postcondition verification]
    G --> H{Acceptance criteria met?}
    H -->|Yes| I[8. Record evidence and close release]
    H -->|No| J[Incident: halt, investigate, recover]
    J --> G
~~~

### Gate 1 — Request Intake and Scoping

Before authoring a changeset, document:

- The business or technical problem to solve.
- Affected database, catalog, schema, and services.
- Objects to create/alter/drop: tables, columns, indexes, constraints, views, sequences, routines.
- Data requiring backfill, seeding, normalization, or cleanup.
- Dependent applications, jobs, reports, and consumers.
- Target environments and deployment sequence.
- Downtime, locking, throughput, and maximum runtime requirements.
- RPO/RTO and recovery options proportional to risk.

Scoping must separate necessary changes from opportunistic changes. A single migration should not bundle unrelated goals merely because they touch the same table.

**Gate exit criteria:** data owner and application owner agree on the exact target state; database/schema, consumers, and major impacts are identified.

### Gate 2 — Schema and Data Design

Design changesets around before-and-after states:

1. Describe current schema and target schema.
2. Define expand, migrate, validate, and contract order for breaking changes.
3. Specify input dataset, filter predicates, mappings, and postconditions.
4. Determine transaction boundaries, DDL behavior, and retry safety.
5. Define migration privileges and runtime privileges.
6. Assess locks, index builds, replication lag, and storage growth.
7. Author rollback blocks or explain why forward recovery/restore is chosen.

For large backfills, estimate row count, batch size, throughput, and total runtime. Never assume a full-table `UPDATE` is safe merely because it runs fast on a tiny database.

**Gate exit criteria:** target state specification, verification methods, and failure-handling plans for each step are documented.

### Gate 3 — Review Changelog and SQL

Reviewers verify:

- `id`, `author`, and filename/logical path are stable.
- Previously released changesets were not arbitrarily edited.
- Include order and root changelog are accurate.
- Contexts, labels, DBMS filters, and preconditions are explicit.
- Change types, `schemaName`/`catalogName`, and object names are exact.
- Native SQL suits the target DBMS and version.
- Rollback or forward recovery is addressed.
- DML includes filter predicates and before-images/checkpoints where needed.
- No secrets or hardcoded environment values appear in changelogs.

**Gate exit criteria:** a reviewer other than the author can explain what the changeset does, its blast radius, and how to verify it.

### Gate 4 — Validate and Test on a Representative Database

Execute appropriate checks:

- `liquibase validate` to check changelog syntax and references.
- `liquibase status --verbose` to list pending changesets under current configuration.
- `liquibase update-sql` (or equivalent SQL preview command) to review SQL to be executed.
- Test migration on a representative DBMS/version.
- Test both a clean database and a database upgraded from an older version.
- Verify schema/data, privileges, locking, and performance.
- Generate rollback SQL preview and test rollback if rollback is the chosen recovery path.

`validate` is no substitute for executing on the real DBMS. It does not prove native SQL runs cleanly, data is valid, or lock duration stays within limits. `status` is also not a comprehensive schema drift detector.

Command names and flags vary across Liquibase versions. Check `liquibase --help` and documentation for your project's version before automating in pipelines.

**Gate exit criteria:** static checks pass, representative DBMS tests pass, and logs/evidence are captured.

### Gate 5 — Readiness and Deployment Approval

Before the release window, confirm:

- Exact reviewed application and changelog artifacts.
- Exact URL/database/schema and Liquibase version.
- Migration secrets are valid and scoped to the right environment.
- Migration role holds needed rights; runtime role will hold post-migration rights.
- No competing migration or out-of-band DDL is running.
- Backup/PITR or restore points are ready when risk demands them.
- On-call observer, abort decision-maker, and communication channels are assigned.
- Clear abort thresholds and concrete recovery procedures exist.

**Gate exit criteria:** deployment owner and database owner confirm readiness; no unmitigated critical blockers remain.

### Gate 6 — Monitored Execution

While running the migration:

1. Record deployment ID, commit/artifact, database identity, and start time.
2. Execute the exact approved command, contexts, labels, and changelog.
3. Monitor Liquibase logs, DBMS sessions, locks, CPU, I/O, and replication lag.
4. Halt per runbook if thresholds are breached or unexpected errors occur.
5. Never run parallel retries or clear locks without identifying active processes.
6. Record changesets that executed, were skipped, or failed.

**Gate exit criteria:** command completes with expected outcome, no abnormal migration processes/locks remain, and logs suffice for traceability.

### Gate 7 — Postcondition Verification

Verify schema, data, history, privileges, and application behavior against predefined criteria. Compare live state against target state rather than relying on exit codes alone.

**Gate exit criteria:** all mandatory criteria pass, or any minor exceptions are formally accepted by owners with documented scope and due dates.

### Gate 8 — Record Evidence and Close Release

Archive artifacts, logs, SQL previews, post-check outputs, decisions, and exceptions. Update release status and notify stakeholders per organizational process.

**Closure criteria:** evidence, accountable owners, and acceptance timestamps are logged; open follow-ups have assigned owners and deadlines.

## 3. Building Measurable Acceptance Criteria

A strong criterion specifies expected state, measurement method, evidence source, and pass threshold. Vague phrases like "ran fine", "no issues", or "schema looks good" are insufficient for acceptance.

### 3.1. Criterion Template

| Element | Description |
|---|---|
| Condition | State or behavior that must hold. |
| Check method | SQL, command, test, or metric used to verify. |
| Pass threshold | Exact target value or expected outcome. |
| Evidence | Saved log, query output, report, or artifact. |
| Owner | Person confirming the result. |
| Timing | Pre-, mid-, or post-migration. |

Example:

| Criterion | Check Method | Pass Threshold |
|---|---|---|
| New column has right type and nullability | Query system catalog or schema diff | `VARCHAR(80)`, nullable per design, in target schema. |
| Backfill populated all eligible rows | Count eligible rows still missing value | `missing_rows = 0` at defined snapshot/condition. |
| Zero duplicates introduced | Group by business key | New duplicate group count equals 0. |
| Changesets recorded | Query DATABASECHANGELOG | Exact ID/author/path and expected execution type. |
| Runtime holds permissions | Execute smoke query as runtime role | Required SELECT/DML succeeds; DDL rejected if policy requires. |
| No out-of-bounds degradation | Monitor latency/locks/replication | Within agreed SLO/thresholds. |
| Recovery ready | Check backup/restore drill | Valid restore point and runbook with assigned owner. |

Concrete thresholds must be set by the system and its owners. Never apply generic latency or downtime numbers across all databases.

### 3.2. Schema Criteria

At minimum, verify:

- Tables/columns exist in the right catalog/schema.
- Data types, precision/scale, lengths, nullability, and defaults match.
- Primary keys, unique, foreign key, and check constraints match.
- Indexes exist with exact definitions and valid status.
- Views, triggers, functions/procedures have exact definitions.
- Sequences/identities and ownership match.
- Grants and owners are right.
- No extra or unexpectedly colliding objects were created.

For PostgreSQL indexes built `CONCURRENTLY`, seeing the index name in the catalog is not enough. Check validity flags such as `pg_index.indisvalid` and `indisready`.

### 3.3. Data Criteria

For backfills or data migrations, define:

- Eligible row population.
- Processed row population.
- Remaining missing row population.
- Skipped row counts and reasons.
- NULLs, duplicates, orphans, and out-of-domain values.
- Transformation mapping from legacy to new values.
- Business invariants that must hold.
- How to measure cleanly under concurrent writes.

PostgreSQL example:

~~~sql
-- Total rows needing backfill
SELECT COUNT(*) AS eligible_rows
FROM customer_profile
WHERE preferred_language IS NULL
  AND migration_source = 'legacy';

-- Rows still missing after backfill
SELECT COUNT(*) AS missing_rows
FROM customer_profile
WHERE migration_source = 'legacy'
  AND preferred_language IS NULL;

-- Detect duplicate business keys
SELECT customer_id, COUNT(*) AS row_count
FROM customer_profile
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

Queries are illustrative and must match business rules. If data changes continuously, before/after counts cannot be compared cleanly without snapshots, consistent transactions, or write-flow controls.

Never check total row counts alone. Two datasets with identical counts can still differ in contents. For critical migrations, reconcile by keys, partitioned checksums/aggregates, or segment-by-segment comparisons per business rules.

## 4. Reviewing Changesets Before Acceptance

### 4.1. Identity and Immutability

Changesets already run in shared environments must be treated as immutable history. Check:

- No duplicate IDs within identity scope.
- Clear author attribution.
- Stable filename/logical path.
- Contents untouched post-deployment.
- Checksum mismatches investigated rather than wiped just to turn pipelines green.
- Corrective changes represented as new changesets rather than rewriting history.

### 4.2. Preconditions

Preconditions should verify the exact assumptions a changeset relies upon. `tableExists` proves only that a table exists; it does not prove column types, valid indexes, or clean data.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 080-add-preferred-language
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: customer
            tableName: customer_profile
        - not:
            - columnExists:
                schemaName: customer
                tableName: customer_profile
                columnName: preferred_language
      changes:
        - addColumn:
            schemaName: customer
            tableName: customer_profile
            columns:
              - column:
                  name: preferred_language
                  type: VARCHAR(80)
~~~

This illustrates table/column preconditions. Before applying, check YAML syntax and behavior on your exact Liquibase version. If the column already exists, `HALT` forces drift investigation instead of silently skipping an ambiguous state.

### 4.3. Transactions and DDL

Reviewers must identify:

- Does the changeset execute inside a transaction?
- Does the DBMS support transactional DDL for those statements?
- Must any statement (like concurrent index creation) run outside a transaction?
- If a statement fails mid-way, what side effects could persist?
- Would retrying create duplicates or overwrite data?

A single changeset bundling multiple non-transactional DDL statements can leave partial state behind. Split along recovery boundaries and add post-checks per step.

### 4.4. Rollback and Forward Recovery

Not every change can be safely rolled back. Review should classify:

| Change | Review Question |
|---|---|
| Add column | If dropped on rollback, is newly written data lost? |
| Rename/drop column | Are old/new binaries and consumers compatible? |
| Modify data type | Is there truncation, overflow, or precision loss? |
| Update/delete | Is there a before-image or recovery source? |
| Create/drop index | What are the lock, validity, and query plan impacts? |
| Constraint | Does current data comply and could app writes be rejected? |
| Native SQL | Is rollback explicit and valid for the target DBMS? |

If rollback is unsafe, document a forward-fix or restore/PITR plan. Lacking an automatic rollback does not necessarily block every migration, provided a risk-appropriate recovery strategy exists.

## 5. Inspecting SQL Preview and Schema Diff

### 5.1. SQL Preview

Before execution, generate SQL using the exact root changelog, URL, contexts, labels, and schema planned for deployment. Reviewers should check:

- Does SQL target the right objects and schemas?
- Are there unexpected `DROP`/`DELETE`/`TRUNCATE` statements?
- Could defaults or constraints trigger table rewrites/locks?
- Are indexes built appropriately for table scale?
- Does any DML lack a `WHERE` clause or use overly broad predicates?
- Are statements properly ordered for dependencies?
- Are any statements valid only on a different DBMS?

Archive the SQL preview alongside the artifact/commit to preserve an exact record of what was reviewed.

### 5.2. Schema Diff

Schema diffs help spot drift between a database and a reference changelog/model. However:

- Diffs do not replace SQL review.
- Diffs do not inspect business data.
- Diffs may report noise due to DBMS metadata normalization.
- A matching current schema does not prove migrations ran with clean history.
- An empty diff does not prove grants, performance, or consumers are healthy.

When using `diff`, explicitly define source/target, schema filters, and compared object types. Never convert raw diff output directly into deployed changesets without thorough review.

### 5.3. Distinguishing validate, status, update-sql, and update

| Command | Purpose | What It Does Not Prove |
|---|---|---|
| `validate` | Checks changelog structure/references per Liquibase. | SQL will execute, data is valid, performance is safe. |
| `status --verbose` | Lists changesets Liquibase considers pending. | All schema drift has been detected. |
| `update-sql` | Generates expected SQL statements. | SQL ran or the DBMS will accept every statement. |
| `update` | Executes pending changesets. | Data quality, runtime privileges, and app health. |
| `rollback-sql` | Generates expected rollback SQL. | Rollback is safe for live data. |
| `diff` | Compares schemas between configured source/target. | History and business data correctness. |

Acceptance requires combining multiple forms of evidence.

## 6. Testing Across Diverse Database States

A migration can pass on a clean database yet fail on a long-lived production database. Review and testing must cover realistic states.

### 6.1. Test Environment Matrix

| State | Test Objective |
|---|---|
| Clean database | Root changelog builds the final schema accurately. |
| Upgraded from latest release | New changesets run cleanly without corrupting legacy data. |
| Production-like dataset | Backfills, constraints, uniqueness, and performance meet goals. |
| Simulated drift database | Preconditions detect abnormal state accurately. |
| Partially migrated lab database | Retry/recovery restores a consistent state. |
| Restricted runtime role | Application uses new objects without needing DDL rights. |
| Mixed app instances/versions | Rolling deployment and schema compatibility hold. |

### 6.2. Testing on a Production-Equivalent DBMS

H2 or mocks are fine for simple logic, yet cannot substitute for the production DBMS when migrations use:

- Native DDL.
- Sequences, identities, triggers, or stored procedures.
- Concurrent/online index builds.
- Locking, transaction isolation, or implicit commits.
- Engine-specific data types, collations, and JSON implementations.
- Authentication, TLS, and permission models.

Testcontainers or staging databases running the matching engine/version provide realistic validation. Test datasets should represent real cardinality, distribution, and edge cases while using synthetic or policy-compliant masked data.

## 7. Assessing Operational Impact

A structurally valid migration can still cause an operational outage. Review must evaluate execution duration and traffic impact.

### 7.1. Locks and Downtime

For every DDL statement, determine:

- Which lock mode the DBMS acquires.
- Expected lock hold duration.
- Whether `SELECT`/`INSERT`/`UPDATE`/`DELETE` are blocked.
- Whether statement/lock timeouts are needed.
- Whether online/`CONCURRENTLY` execution is available.
- Whether splitting or off-peak execution is required.

Never apply one universal lock threshold across all DBMSs. Base limits on production-scale testing and service SLOs.

### 7.2. Indexes and Query Plans

After creating an index:

- Verify the index exists and is valid.
- Inspect execution plans for target queries.
- Compare latency and rows scanned before and after.
- Monitor write amplification, disk usage, and maintenance overhead if applicable.
- Check for redundant or unused indexes.

If the optimizer does not immediately choose the new index, that does not automatically mean the migration failed; examine statistics, query shapes, and workload patterns.

### 7.3. Capacity and Replication

For large backfills or index builds:

- Estimate temporary and final disk usage.
- Monitor WAL/binlog volume and replication lag.
- Monitor free disk space, IOPS, CPU, and memory.
- Configure batch sizes and pause/resume controls if available.
- Define abort thresholds before SLOs degrade.

### 7.4. Post-Deployment Observability

Select metrics aligned with the change:

- Error rates of affected APIs.
- Query latency and timeouts.
- Database connection pool saturation.
- Lock waits and deadlocks.
- Replication lag.
- Queue lag or job backlogs.
- Remaining pending rows in backfills.
- Rate of invariant-violating data.

Observe over a window representative of live workload; the service owner defines the exact observation window and thresholds.

## 8. Verifying Privileges and Security

### 8.1. Migration Role

The migration role requires privileges for the changelog's change types plus read/write access to Liquibase metadata tables. Never grant `superuser` or `db_owner` by default.

Check:

- Database `CONNECT`/access.
- Schema `USAGE`/`CREATE` or equivalent rights.
- `ALTER`/`DROP` privileges on existing objects.
- Sequence, routine, view, or trigger privileges if needed.
- Read/write access to DATABASECHANGELOG and DATABASECHANGELOGLOCK.
- DBMS-specific ownership/role memberships.

### 8.2. Runtime Role

The runtime role needs only operational application privileges:

- `SELECT`/`INSERT`/`UPDATE`/`DELETE` on permitted objects.
- Sequence usage or routine execution as required.
- No broad DDL rights unless explicitly required.
- No privileges to modify Liquibase history during normal operations.

Post-migration, test using real runtime credentials or an equivalent role. Migration success does not guarantee the runtime role was granted access to newly created objects.

### 8.3. Secrets and Configuration

- Never commit passwords, tokens, or private certificate keys.
- Never log resolved secrets.
- Verify exact profile, URL, and database identity.
- Supply migration secrets just-in-time and scoped to the target environment.
- Prevent staging credentials from pointing to production.
- Define credential rotation and revocation procedures.

## 9. Checking Liquibase History Post-Migration

After `update` runs, inspect DATABASECHANGELOG:

- Accurate ID, author, and filename.
- Checksums match the deployed artifact.
- Execution types match expected behavior.
- Timestamps and deployment IDs (if present) align with the release.
- No unexpected pending changesets remain.

Verify DATABASECHANGELOGLOCK holds no abnormal locks. If a lock remains, inspect processes/sessions before releasing.

Never manually edit history to make an acceptance report look clean. If history and schema diverge, open an incident/reconciliation record with evidence and an owner.

## 10. Acceptance Criteria by Migration Type

### 10.1. Adding Tables/Columns

- Objects sit in the right schema.
- Data types, nullability, defaults, and constraints are right.
- Runtime grants are applied.
- Old/new applications handle new objects as designed.
- No lock/downtime exceeded thresholds.
- Rollback/forward recovery reviewed.

### 10.2. Changing Data Types

- Boundary values, overflow, precision, and truncation checked.
- Cast/conversion tested across the full dataset.
- Dependent indexes/constraints checked.
- Queries and application serialization tested.
- Recovery path exists if conversion fails or loses precision.

### 10.3. Backfills

- Eligible row total defined.
- Processed and remaining row counts measured.
- Duplicates/orphans/invalid values within bounds.
- Retries/resumes neither duplicate rows nor overwrite newer writes.
- Batching/locking/replication lag within bounds.
- Audit trail or recovery source exists for irreversible edits.

### 10.4. Indexes/Constraints

- Index/constraint exists with exact definition.
- Index is in a valid state.
- Constraint is validated (or in planned validation state).
- Query plans and write overhead assessed.
- Existing data satisfies the constraint.
- Rollback does not discard valid data.

### 10.5. Rename/Drop/Contract

- Zero consumers still reference old names/objects.
- All applications/jobs have switched over.
- Observation window long enough to confirm zero dependencies.
- Data worth keeping has been migrated and reconciled.
- Compatibility of binary rollback with post-contract schema verified.
- Backup/restore or forward recovery evaluated.

## 11. Example: Acceptance Criteria Set for a Backfill Migration

**Requirement:** add `preferred_language` to `customer_profile`, populate values from a legacy source, and transition the application to the new column.

### 11.1. Illustrative Changelog Design

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 090-add-preferred-language
      author: customer-team
      changes:
        - addColumn:
            schemaName: customer
            tableName: customer_profile
            columns:
              - column:
                  name: preferred_language
                  type: VARCHAR(80)

  - changeSet:
      id: 091-backfill-preferred-language
      author: customer-team
      changes:
        - sql:
            sql: >
              UPDATE customer.customer_profile
              SET preferred_language = legacy_language
              WHERE preferred_language IS NULL
                AND legacy_language IS NOT NULL;
~~~

This example illustrates structure only. On large tables, consider batch/job-based backfills with checkpoints, bounded transactions, and lock limits. If `legacy_language` is not authoritative or contains out-of-domain values, add explicit mappings and preconditions/validation.

### 11.2. Pre-Deployment Criteria

- `customer.customer_profile` exists.
- `preferred_language` does not yet exist.
- Mapping and eligible row set defined.
- Cardinality, NULLs, out-of-domain values, and duplicates measured.
- Tested on an equivalent DBMS/version.
- SQL preview reviewed.
- Runtime role will have required permissions.
- Contingency plan exists if backfill fails mid-way.

### 11.3. Post-Deployment Criteria

Example queries:

~~~sql
SELECT COUNT(*) AS missing_language
FROM customer.customer_profile
WHERE legacy_language IS NOT NULL
  AND preferred_language IS NULL;

SELECT COUNT(*) AS mismatched_language
FROM customer.customer_profile
WHERE legacy_language IS NOT NULL
  AND preferred_language <> legacy_language;
~~~

If normalization mapping applies, comparison queries must use the same mapping rather than direct equality. Handle NULLs explicitly because SQL comparisons against NULL do not evaluate to TRUE/FALSE like ordinary values.

Passing criteria might look like:

- `missing_language = 0` for eligible rows at verification snapshot.
- `mismatched_language = 0` after applying mapping.
- Zero duplicate business keys introduced.
- DATABASECHANGELOG contains both schema and backfill changesets with expected identities/checksums.
- Runtime role reads/writes the column cleanly.
- API smoke tests and consumer tests pass.
- Locks/latency/replication stay within approved thresholds.

### 11.4. When Data Continues Changing

If the application still writes to `legacy_language` during backfill, a single count query can go stale immediately after running. Choose one strategy:

- Controlled dual-write during transition.
- CDC or continuous sync job.
- Brief write restriction window.
- Batched backfill followed by final reconciliation.

Acceptance must specify the snapshot timestamp and how rows changed post-snapshot are handled.

## 12. Pre-Deployment Review Checklist

### Scope and Design

- [ ] Requirements and target schema/data state are clear.
- [ ] Dependent services, jobs, reports, and consumers listed.
- [ ] Expand–migrate–contract chosen where needed.
- [ ] Row counts, runtime, storage, and lock impact estimated.
- [ ] DBMS transaction/DDL behavior identified.

### Changelog and SQL

- [ ] ID/author/path stable; historical changesets untouched.
- [ ] Includes, contexts, labels, and DBMS filters accurate.
- [ ] Preconditions verify key assumptions.
- [ ] SQL preview matches target database/schema and is reviewed.
- [ ] DML includes `WHERE` predicates, mappings, and row-count checks.
- [ ] Rollback/forward recovery designed and reviewed.
- [ ] Zero hardcoded secrets or environment-specific values.

### Testing

- [ ] `validate` and `status` executed.
- [ ] Clean-database and upgrade-database tests pass.
- [ ] Tested on production-equivalent DBMS/version.
- [ ] Migration and runtime privileges tested.
- [ ] Boundary values, duplicates, NULLs, and orphans tested.
- [ ] Failure/retry/recovery tested in lab where warranted.
- [ ] Rollback SQL preview and rollback drill completed if applicable.

### Readiness

- [ ] Artifact/commit locked for release.
- [ ] URL, schema, profile, and Liquibase version accurate.
- [ ] Secrets and privileges verified.
- [ ] Backup/restore points and runbooks ready per risk level.
- [ ] Observer, abort decision-maker, and abort thresholds defined.

## 13. Post-Deployment Acceptance Checklist

- [ ] Liquibase command exited with expected outcome.
- [ ] No abnormal migration processes or locks remain.
- [ ] DATABASECHANGELOG holds accurate changesets, paths, checksums, and execution types.
- [ ] No unexpected pending changesets remain.
- [ ] Schema objects, columns, types, defaults, constraints, and indexes are accurate.
- [ ] Indexes and constraints are in valid states.
- [ ] Backfilled data passes counts, mappings, and invariants.
- [ ] No out-of-bounds duplicates, orphans, or NULLs exist.
- [ ] Runtime role holds business privileges without excessive DDL rights.
- [ ] Applications and consumers read/write the updated schema cleanly.
- [ ] API/job smoke tests pass.
- [ ] Latency, locks, error rate, replication lag, and resource usage within limits.
- [ ] Backup/PITR/forward recovery ready if needed.
- [ ] Evidence and exceptions archived; owners signed off.

## 14. Acceptance Record Template

Use the following template in pull requests, release records, or deployment tickets:

~~~text
MIGRATION ACCEPTANCE RECORD

Service:
Environment:
Database / Catalog:
Schema:
Liquibase version:
Application version:
Changelog artifact / commit:
Deployment ID:
Execution time:

Scope:
- Changeset IDs:
- Objects changed:
- Data migration:
- Consumers affected:

Pre-deployment review:
- Changelog review:
- SQL preview:
- Validate / status:
- DBMS integration test:
- Permission review:
- Recovery plan:

Post-deployment evidence:
- DATABASECHANGELOG:
- Schema verification:
- Data verification:
- Runtime permission test:
- Application smoke test:
- Performance / lock / replication:
- Backup / recovery readiness:

Acceptance:
- Required criteria passed:
- Exceptions:
- Exception owner and due date:
- Decision: ACCEPT / REJECT / ACCEPT WITH EXCEPTIONS

Approvers:
- Migration owner:
- Database owner:
- Application owner:
- Release/incident owner:

Evidence links:
~~~

Never put secrets into the acceptance record. Evidence links should point to access-controlled storage systems.

## 15. Roles and Responsibilities

| Role | Primary Responsibilities |
|---|---|
| Migration author | Authors changelogs, SQL previews, preconditions, rollback/recovery, and data criteria. |
| Database reviewer | Checks DDL/DML, transactions, locks, privileges, and DBMS impact. |
| Application owner | Confirms binary, repository, API, and consumer compatibility. |
| Data owner | Confirms mappings, invariants, counts, and reconciliation results. |
| Release owner | Coordinates windows, readiness, abort thresholds, and go/no-go calls. |
| DBA/SRE | Monitors DBMS, backups, locks, replication, and supports recovery. |

One person may wear multiple hats in small teams, yet high-risk changes should have an independent reviewer and clear abort authority.

## 16. Classifying Acceptance Outcomes

| Outcome | Meaning | Action |
|---|---|---|
| ACCEPT | All mandatory criteria passed with complete evidence. | Close migration/release per process. |
| ACCEPT WITH EXCEPTIONS | Mandatory criteria passed; minor exceptions have owners, deadlines, and mitigations. | Track exceptions until closed. |
| REJECT | One or more mandatory criteria failed or lacked evidence. | Halt rollout expansion; handle via incident/recovery plan. |
| INCOMPLETE | Cannot conclude due to missing test data or unstable environment. | Keep under observation, gather evidence, then decide. |

Never use `ACCEPT WITH EXCEPTIONS` for data loss, incompatible schemas, severe security flaws, or unknown database state. Those must go through incident response and clear remediation decisions.

## 17. Common Mistakes During Acceptance

| Insufficient Practice | Why It Falls Short | Required Addition |
|---|---|---|
| Checking only exit code 0 | Reflects only that the command exited cleanly. | Verify schema, data, history, and app. |
| Running only `validate` | Does not execute SQL on the DBMS. | Test on real DBMS and review SQL preview. |
| Checking only `tableExists` | Table may lack columns/constraints or have wrong types. | Verify full object definitions. |
| Counting total rows only | Matching counts do not prove matching contents. | Reconcile by keys and invariants. |
| Checking only DATABASECHANGELOG | History can diverge from physical schema. | Query catalogs and verify data. |
| Testing only with migration account | Runtime role may lack permissions. | Smoke-test using runtime credentials. |
| Testing only on H2 | Differs in DDL, locking, and data types. | Test on production-equivalent DBMS. |
| Skipping rollback preview | Could wipe new data or prove irreversible. | Review rollback SQL and recovery options. |
| Not archiving evidence | Decisions cannot be reproduced or audited. | Save logs, reports, query outputs, and approvers. |
| Closing release right after `update` | Runtime errors or live load not yet observed. | Monitor post-deploy over a defined window. |

## 18. Complete End-to-End Exercise

**Context:** a customer management system needs to add `preferred_language`, backfill from `legacy_language`, create an index for new queries, and switch the application to the new column.

### Phase A — Scoping

1. Document requirements and target schema/data state.
2. List APIs, batch jobs, and reports touching the old column.
3. Measure row count, NULL distribution, and current language values.
4. Select expand–migrate–contract and release ordering.
5. Set lock, latency, and runtime criteria aligned with SLOs.

### Phase B — Author and Review Changelog

1. Create changeset adding nullable column.
2. Create separate backfill step or checkpointed job.
3. Create index using a DBMS-appropriate method.
4. Add preconditions and rollback/recovery plans.
5. Review ID/author/path, contexts/labels, schema, and privileges.
6. Generate SQL preview and inspect every statement.

### Phase C — Testing

1. Run `validate`/`status`.
2. Test clean database and database with legacy data.
3. Test on production-equivalent DBMS/version.
4. Test boundary values, duplicates, NULLs, and mappings.
5. Simulate failure between backfill and index creation.
6. Test retry/resume and rollback/forward fix.
7. Test runtime role and application compatibility.

### Phase D — Staging Trial and Acceptance

1. Run migration on staging with representative data.
2. Inspect history, schema, and counts.
3. Run smoke tests using runtime credentials.
4. Monitor locks, latency, replication lag, and error rate.
5. Reconcile data by keys/invariants.
6. Complete `ACCEPT`/`REJECT` record with evidence.

### Phase E — Production

1. Confirm readiness and backup/recovery.
2. Run the exact reviewed artifact within the release window.
3. Monitor execution and abort thresholds.
4. Re-run all mandatory post-checks.
5. Switch consumers to the new column during rollout.
6. Contract the old column only once evidence proves zero dependencies remain.
7. Close release and archive the record.

**Exercise completion criteria:** can produce a review checklist, measurable schema/data/history/permission/performance/recovery criteria, execute tests on a representative DBMS, and complete an acceptance record with clear evidence, owners, and decision.

## 19. Self-Check Questions

1. How do migration review and migration acceptance differ in timing and objective?
2. Why is a zero exit code insufficient to close a release?
3. What do `validate`, `status`, `update-sql`, and `update` each prove?
4. What components must a measurable acceptance criterion include?
5. Why does a schema diff not prove backfilled data is accurate?
6. Which metadata attributes must be checked for columns, constraints, and indexes?
7. Why do equal total row counts not prove identical data?
8. How do you accept a backfill when the application continues writing concurrently?
9. Why test both a clean database and a database upgraded from an older release?
10. Why must the runtime role be tested separately?
11. When is rollback SQL preview mandatory during review?
12. Which metrics must be monitored for large DDL/backfill migrations?
13. When can exceptions be accepted and when must a release be rejected?
14. What evidence should an acceptance record retain?
15. Why contract the schema only after confirming zero legacy consumers remain?

## Conclusion

Finalizing a migration review and acceptance process requires verifying **changelogs, SQL, schema, data, history, privileges, application compatibility, performance, and recoverability** across evidence-backed gates. `validate`, `status`, and exit codes are useful signals, yet never replace post-checks against the real database and running application. When every criterion has a concrete measurement, pass threshold, evidence source, and accountable owner, **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** supports consistent deployments across local, staging, production, and CI/CD while keeping every acceptance decision fully traceable for audits and incident response.
