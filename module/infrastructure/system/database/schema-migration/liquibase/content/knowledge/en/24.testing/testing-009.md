# Testing Rollback and Application Compatibility

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. For this testing lesson, the focus is verifying two closely coupled capabilities: **whether the database can be safely recovered when a migration must be reverted, and whether application versions continue operating properly throughout schema changes**.

Rollback is often misunderstood simply as running a Liquibase command to undo changesets. In practice, database rollback and application rollback are two separate actions. Reverting the application binary to an older version does not restore the schema or data. Conversely, rolling back the schema can break the newly deployed application version. A migration may be reversible at the DDL level yet fail to restore deleted or lossily transformed data.

Therefore, testing must cover the entire release lifecycle: pre-migration state, post-migration state, coexisting application versions, rollback paths, data generated during transition periods, and forward-fix options whenever rollback is unsafe.

## 1. Distinguishing Database Rollback from Application Rollback

At least three components may need reverting:

- **Application artifact:** JAR, container image, or running service version.
- **Database schema:** tables, columns, indexes, constraints, views, functions, and metadata.
- **Database data:** rows inserted, updated, transformed, or deleted.

These components do not automatically revert together.

| Action | What Changes | What Does Not Automatically Revert |
|---|---|---|
| Application rollback | Reverts code to older binary | Database schema and data |
| Liquibase rollback | Executes rollback logic for selected changesets | Any lost data or external side effects |
| Restore/PITR | Restores database to a snapshot/point in time | Transactions after the restore point and app state |
| Forward-fix | Adds a new migration bringing DB to a valid state | Does not return the system to the old schema |
| Redeploy old artifact | Starts older binary | Does not undo executed DDL/DML |

A release plan must specify which components will roll back and which will remain. Avoid vague phrases like "roll back the release" without defining how database, application, and data are handled.

## 2. Compatibility Between Application and Schema

The application accesses the database through a schema contract: table/column names, data types, nullability, constraints, indexes, views, functions, and data semantics.

A schema change can affect:

- Code reading columns or tables.
- Code writing values to columns.
- ORM mappings and validation.
- Stored procedures, views, and triggers.
- Batch jobs, ETL pipelines, reports, and other consumers.
- Older application instances still running during a rolling deployment.

Verify both directions:

1. Does the old application work against the expanded schema?
2. Does the new application work against the schema before contraction completes?

Not every release requires full bidirectional compatibility. Yet during rolling deployments, old and new code often access the same schema concurrently. Transition contracts must be designed for that overlap window.

### 2.1. Compatibility Matrix

Example adding a `delivery_status` column:

| Application | Old Schema | Post-Expand Schema | Post-Contract Schema |
|---|---:|---:|---:|
| App 1.8 | PASS | PASS if new column is nullable and old code ignores it | May FAIL if old code still needs old column |
| App 1.9 | Not guaranteed PASS | PASS, reads/writes new column | PASS |
| App 2.0 | Not guaranteed PASS | PASS | PASS after old column is removed |

This table is illustrative. Each change needs its own matrix grounded in real queries and behavior. Never assume "optional new column" automatically means every old app is compatible: triggers, views, `SELECT *`, ORM mappings, or stored procedures can still break.

## 3. The Expand-and-Contract Strategy

Expand-and-contract splits a breaking change across multiple smaller releases so the application and database get transition time.

    Initial state
       |
       v
    EXPAND
    Add new structures, retain old structures
       |
       v
    COMPATIBLE APPLICATION
    Deploy code reading/writing compatibly
       |
       v
    BACKFILL / RECONCILE
    Migrate legacy data and reconcile
       |
       v
    SWITCH
    Switch primary reads to new structure
       |
       v
    OBSERVE
    Confirm zero legacy consumers remain
       |
       v
    CONTRACT
    Drop old structure in a later release

### 3.1. Expand Phase

Add only structures that do not break running code, such as nullable columns, new tables, or indexes. Do not drop or rename columns still used by older versions.

Tests:

- Old app starts up and queries cleanly against the expanded schema.
- Old app still writes data properly.
- Migration runs cleanly across environments without creating invalid structures.
- No locks or table rewrites exceed thresholds.

### 3.2. Compatible Application Phase

Deploy new code able to read old and new data, or write both according to strategy. If dual-writing, test consistency when one of the two writes fails.

Never turn on dual-writes casually. If two columns update in two separate statements, crashing in between creates drifted data. A single DB transaction, outbox, or reconciliation job may be needed depending on architecture.

### 3.3. Backfill and Reconcile Phase

Migrate data in batches with checkpoints, idempotency, and load limits. Reconcile row counts, keyed checksums, or domain rules. Switch consumers to new data only once post-conditions pass.

### 3.4. Contract Phase

Drop old columns/tables only after:

- Zero application instances still read/write the old structure.
- Batch jobs and integrations have migrated.
- Monitoring confirms zero legacy queries/traffic remain.
- Backups or tested recovery procedures exist.
- The release can accept losing the ability to revert to the older app version.

Contraction should usually sit in a separate release to allow an observation window after switching.

## 4. Defining a Rollback Contract for Each Changeset

Liquibase supports automatic rollback for many change types, though support varies by change type and version. Custom SQL typically requires explicit rollback blocks. Even a syntactically valid rollback statement can still be unsafe for data.

Before writing a changeset, document:

- Pre-change state.
- Post-change state.
- Rollback statement or rollback procedure.
- Whether data will be lost.
- Whether rollback requires writers to stop first.
- Whether external side effects exist.
- Preconditions required before rollback may run.
- Post-conditions to verify after rollback.

### 4.1. Classifying Reversibility

| Change Type | Typical Rollback Capability | Risks |
|---|---|---|
| Add nullable column | Can drop column | Loses new data written into the column |
| Add index | Can drop index | Performance drop; dropping may require locks |
| Add constraint | Can drop constraint | Loses data protection |
| Rename column | Can rename back | Newer app version may still expect new name |
| Backfill | Cannot auto-invert accurately | Original values unknown unless saved |
| Delete data | Usually irreversible without backup | Permanent data loss |
| Lossy datatype change | May not convert backward | Loss of precision, formatting, or leading zeros |
| Create view/function | Usually droppable/restorable definition | Consumers may depend on it |

### 4.2. Rollback Can Lose Newly Written Data

For example, after adding a new `status` column, the new application writes values into it. Rolling back via `DROP COLUMN` deletes those values. If the new app is later redeployed, that data is gone.

Before authorizing a rollback, decide whether losing post-migration data is acceptable. If not, retain the column, reverse-migrate data, or forward-fix.

## 5. Declaring Rollback in Liquibase

Example adding a column with rollback:

    databaseChangeLog:
      - changeSet:
          id: orders-100-add-delivery-status
          author: database-team
          changes:
            - addColumn:
                schemaName: app
                tableName: orders
                columns:
                  - column:
                      name: delivery_status
                      type: VARCHAR(24)
          rollback:
            - dropColumn:
                schemaName: app
                tableName: orders
                columnName: delivery_status

This rollback is appropriate only if values in the new column are expendable. In production, verify whether the application already wrote new data and whether exporting/saving is needed before dropping.

### 5.1. Rollback for Custom SQL

Example creating a view:

    databaseChangeLog:
      - changeSet:
          id: reporting-020-create-open-orders-view
          author: database-team
          changes:
            - sql:
                sql: |
                  CREATE VIEW app.open_orders AS
                  SELECT id, customer_id, created_at
                  FROM app.orders
                  WHERE status = 'OPEN';
          rollback:
            - sql:
                sql: DROP VIEW app.open_orders;

Syntax and dependency handling must be verified on the target DBMS. If other views or applications depend on this view, rollback must stop consumers or handle dependency order first.

### 5.2. When Is Custom Rollback Needed?

Custom rollback is needed when:

- An SQL change lacks an appropriate automatic rollback.
- Data must be reverse-mapped.
- Objects must be dropped or restored in dependency order.
- Preconditions are required prior to rollback.
- DBMS differences exist.
- Rollback needs business post-condition verification.

If a change cannot be safely reversed, never write a fake rollback just to satisfy pipeline checks. Explicitly document that forward-fix or restore is required.

## 6. Testing Rollback with Liquibase CLI

Preview commands display SQL before execution. Command names and options vary by Liquibase version; check the `--help` output of your pinned version.

Example verification flow:

    liquibase validate
    liquibase status --verbose
    liquibase update-sql

After updating on a test database and placing a tag at the right milestone:

    liquibase rollback-sql --tag=before-release-2.1
    liquibase rollback --tag=before-release-2.1

Rollback SQL previews must be reviewed before execution. Never run rollback directly in production merely because the preview output looks reasonable.

### 6.1. Place Tags at the Right Time

A tag should represent a database milestone the release can safely revert to. Agree on whether tags are applied before or after a group of changesets and confirm tag semantics for your Liquibase version.

Never reuse tag names across differing states or environments. Record the tag, artifact version, target database, and timestamp in the release record.

### 6.2. Inspecting History After Rollback

After rollback, verify:

- Affected changesets were handled accurately per Liquibase semantics.
- `DATABASECHANGELOG` reflects the current history.
- Physical schema matches the target state.
- Data meant to be preserved remains intact.
- The application is compatible with the post-rollback schema.
- No stale locks or dangling transactions remain.

Do not stop at "Rollback completed" output. Inspect catalogs, data, and the application.

## 7. Testing Rollback on Isolated Databases

Every rollback test should use a resettable or restorable database. Never test on production or shared environments without an approved plan.

A test cycle:

1. Create a database at the baseline state.
2. Run the migration using the exact artifact and config.
3. Generate representative data, including new writes from the new app version.
4. Run rollback SQL preview.
5. Execute rollback.
6. Verify schema, history, and data.
7. Run the application version expected post-rollback.
8. Run smoke tests and domain queries.
9. Record duration, locks, and errors.

Test on the exact production DBMS and version. H2 or another engine does not faithfully emulate transactional DDL, locking, indexes, and constraints of the real engine.

## 8. Testing Fresh Install and Upgrade Paths

Fresh install and upgrade paths expose different classes of failures.

| Test Type | Starting Point | What Must Be Proven |
|---|---|---|
| Fresh install | Empty database | Root changelog creates the final schema |
| Upgrade path | Database from prior release | New changesets work on existing schema and data |
| Rollback path | Post-update database | Rollback returns to the defined target state |
| Re-upgrade path | Rolled-back database | Can re-deploy if required by release strategy |
| Mixed-version | Expanded schema, old and new app concurrent | Zero compatibility errors during rolling deploy window |

A migration can pass on an empty database yet fail in production because legacy data contains `NULL`s, duplicates, or orphans. Upgrade paths require representative data and real history from supported releases.

### 8.1. Test Every Supported Upgrade Path

If the application supports upgrading from multiple older versions, define realistic upgrade paths. You do not need to test infinite combinations; pick supported milestones, common schema drift patterns, and environments with special data profiles.

Record exact baseline database states and changeset histories so tests remain reproducible.

## 9. Testing Application Compatibility

Schema testing alone is insufficient. Run actual application binaries against each critical schema state.

Test categories:

- Startup test: Spring context and `DataSource` initialize cleanly.
- Repository/DAO test: reads and writes behave accurately.
- Contract test: columns, types, nullability, and semantics hold.
- Integration test: transactions, constraints, and triggers work.
- API regression: request/response payloads stay within expectations.
- Background job test: batches, schedulers, and message consumers stay compatible.
- Performance test: query plans and latencies stay within thresholds.
- Mixed-version test: old and new app run concurrently against the expanded schema.

If Hibernate uses `validate`, verify mappings for the exact persistence unit. Never let Hibernate auto-update the schema in tests and mistakenly assume Liquibase created the structure.

### 9.1. Testing Read/Write Compatibility

For example, when migrating from `customer_name` to `customer_display_name`:

- Old app reads/writes only `customer_name`.
- New app can read both and write per transition strategy.
- Backfill copies legacy values.
- Reconciliation confirms both columns match.
- Only after all legacy writers stop is the old column contracted.

Test scenarios where the old app writes during backfill, the new app writes while the old app still runs, and retries happen after a failure between writes. When dual-writing, include mechanisms to detect and repair drifted data.

## 10. Testing Rolling Deployments and Mixed Versions

During rolling deployments, instances are not replaced atomically. Simultaneously active actors may include:

- Old app instances serving requests.
- New app instances just starting up.
- Background workers not yet restarted.
- Message consumers on the older version.
- Scheduled jobs already running prior to release.

Thus, the schema must support all active versions concurrently.

### 10.1. Safe Deployment Sequence

An example sequence:

1. Deploy expand migration.
2. Verify old app continues operating.
3. Deploy compatible new app.
4. Wait until all old instances and jobs are replaced.
5. Backfill and reconcile.
6. Switch read paths to the new structure.
7. Monitor for an adequate observation window.
8. Contract in a separate release.

Exact ordering depends on the change. Some changes require deploying compatible code before enabling constraints; others allow expanding the database first. Document dependencies clearly in the release plan.

### 10.2. Testing Application Rollback After Expand

This is a critical test: once the schema is expanded and the new app has run, roll the application back to the old version while keeping the database in the expanded state.

If the old app fails to boot or write data, the expand schema is not backward-compatible. Fix the design before production rollout.

### 10.3. Testing Application Rollback After Backfill

The old app might read the schema cleanly yet misinterpret new data. For instance, old code assumes an enum has only three values while the new app wrote a fourth value.

Test actual data created post-migration rather than checking column existence alone.

## 11. Testing Data Changes and Recoverability

Data migrations are typically harder to roll back than DDL because historical information may be lost.

For example, converting free-text `status` strings to numeric codes:

- Legacy mapping may not be one-to-one.
- Multiple old strings may map to one code.
- Unrecognized values may collapse to `UNKNOWN`.
- The new app may write codes the old app cannot interpret.

If reversibility is required, preserve enough information to restore original values, such as a mapping/audit table or snapshot with suitable retention.

### 11.1. Testing Data Rollback with Newly Generated Data

Do not test rollback solely immediately after migration. Generate new transactions, update records, run jobs, and let the app operate over a representative window before attempting rollback.

This reveals whether rollback destroys new data or fails to invert values written by the app.

### 11.2. Backups Do Not Replace Rollback Testing

Backups help only if restores complete within required RTO/RPO. Tests must measure restore time, integrity, and transaction replay capabilities if applicable.

Point-in-time recovery rolls the entire database back prior to the migration, discarding valid transactions committed after that point. Understand the blast radius on all services sharing that database.

## 12. Testing Non-Transactional DDL and Partial Execution

Some DDL statements auto-commit or cannot execute inside transaction blocks. For example, PostgreSQL concurrent index creation must run outside a transaction. If interrupted, it can leave an invalid index behind.

For changesets with `runInTransaction=false`:

- Keep one primary operation per changeset.
- Test failures before, during, and after the statement.
- Inspect physical state after cancellation or timeout.
- Determine whether retrying is safe.
- Inspect Liquibase history.
- Have a reviewed repair/cleanup procedure ready.

Never assume Liquibase undoes already-committed DDL simply because the changeset threw an error. Tests must simulate partial failures and verify recovery.

### 12.1. Testing Locks and Timeouts

Open a transaction holding a lock in a lab database, then run a migration configured with a lock timeout. Verify:

- The migration fails at the expected timeout.
- No unexpected half-baked schema remains.
- Application traffic does not suffer cascading hangs.
- Liquibase locks are handled properly.
- Retrying after the blocker clears succeeds as designed.

Never run load or lock tests in production without an approved plan.

## 13. Rollback Tests by Common Change Type

| Change Type | Update Test | Rollback Test |
|---|---|---|
| `addColumn` | Old/new app read and write properly | Check if new data exists before dropping |
| `createTable` | PK, FK, defaults, grants accurate | Confirm zero remaining consumers and data expendable |
| `addNotNullConstraint` | Data non-null, writers compatible | Can old app write `NULL` again? |
| `addForeignKeyConstraint` | Zero orphans, new writes enforced | Does dropping FK lose required invariants? |
| `createIndex` | Query plans and write latency | Does dropping index breach SLA? |
| `renameColumn` | Transition code reads/writes properly | Does old code work with old name or need views/aliases? |
| `update`/SQL backfill | Mapping and row counts accurate | Can original values be restored? |
| `loadData` | CSV, keys, and reference data accurate | Does deleting seeds break active references? |
| `createView`/function | Consumers run cleanly | Do dependent objects need dropping first? |

Do not judge rollback solely by command exit status. Verify post-conditions and application behavior.

## 14. Testing Checksums and History Stability

A release may pass in staging yet fail in production because the changelog differs from the artifact or a deployed changeset was edited.

Tests must confirm:

- Test and release artifacts share the exact same digest.
- Changeset `id`/`author`/logical file path stay stable.
- Checksums do not drift unexpectedly.
- Executed changesets are never modified directly.
- `context`/`label` and `dbms` filters match release config.
- Rollback and re-upgrade do not corrupt history.
- `DATABASECHANGELOG` records accurate execution types.

Never run `clear-checksums` to force tests green without understanding the mismatch root cause. Investigate files, artifacts, encoding, property substitution, and Liquibase version.

## 15. Testing Across Multiple DBMS Engines and Environments

If the module supports multiple DBMS engines, rollback and compatibility must be tested on every supported engine/version. One statement may be transactional on one DBMS yet auto-commit on another.

A test matrix may cover:

| Axis | Examples |
|---|---|
| DBMS | PostgreSQL, MySQL, SQL Server, Oracle |
| Version | Supported major/minor versions |
| Environment | Local, CI, staging, production-like |
| Database state | Fresh, upgrade from old release, anomalous data |
| Application | Old, compatible, new |
| Migration | Update, rollback, retry, forward-fix |
| Workload | Idle, steady traffic, batch/peak |
| Failure | Lock timeout, constraint violation, connection loss |

You do not need to run every full combination exhaustively. Prioritize high-risk combinations, supported release paths, and engines with differing semantics.

### 15.1. Testing Environment Configurations

The same artifact may receive different contexts, labels, properties, or `DataSource` settings. Verify staging and production use the right root changelog, filters, and migration principal. Never let tests accidentally target a different default schema from production.

## 16. Organizing Integration Tests with Spring Boot

With Spring Boot, boot the application alongside an ephemeral/containerized database of the exact DBMS. Tests must verify Liquibase runs prior to schema-dependent beans and Hibernate does not mutate the schema itself.

Items to verify:

- `DataSource` URL and credentials match the target.
- `SpringLiquibase` or auto-configuration is wired properly.
- Root changelog and included resources exist inside the artifact.
- Liquibase finishes before repositories/`EntityManagerFactory` require the schema.
- Application context boots cleanly.
- Migration errors fail startup per policy.
- Runtime user holds no unnecessary DDL privileges.
- Rollback executes via the appropriate runner/CLI and target app versions still run.

When using multiple `DataSource`s, test each target separately and confirm each Liquibase bean binds to its right `DataSource` and root changelog.

### 16.1. Testcontainers or Ephemeral Databases

Database containers provide clean, repeatable environments ideal for CI. Pin DBMS image versions/digests, wait for health checks, create dedicated databases/schemas, and clean up afterward.

Container tests do not replace performance tests on production-like data. Storage, I/O, replication, and locking on CI hosts can differ significantly.

### 16.2. Checking Hibernate

When Liquibase owns the schema, configure Hibernate to `validate` or disable schema mutation per project policy. Tests should fail whenever entity mappings diverge from the Liquibase-created schema.

Never allow Hibernate `update` to add missing columns and trick tests into thinking the migration succeeded.

## 17. Testing in CI/CD

A migration and rollback test pipeline can include:

    Pull request
       |
       v
    Changelog validation + SQL preview
       |
       v
    Fresh install on target DBMS
       |
       v
    Upgrade from supported baseline
       |
       v
    Application compatibility tests
       |
       v
    Data and constraint verification
       |
       v
    Rollback SQL preview + review
       |
       v
    Execute rollback on test database
       |
       v
    Test post-rollback app version
       |
       v
    Re-upgrade / forward-fix test if needed
       |
       v
    Publish test evidence

### 17.1. Running `update` Successfully Is Not Enough

A pipeline running only `liquibase update` on an empty database fails to verify rollback, legacy data, mixed-version behavior, or partial execution.

Depending on risk, add dedicated gates:

- Changelog validation.
- SQL preview.
- Fresh install.
- Upgrade path.
- Data invariants.
- Compatibility tests.
- Rollback preview and execution.
- Application smoke tests.
- Performance/lock tests for heavy DDL.
- Re-upgrade or forward-fix tests.

### 17.2. Test and Promote the Exact Same Artifact

Do not rebuild the artifact after staging passes. Record digests of the JAR/image/changelog bundle, Liquibase version, JDBC driver, and configuration identifiers. Production must run the exact tested artifact.

Secrets and endpoints differ by environment, yet migration content must never silently shift.

## 18. Testing Observability and Stop Criteria

Rollback may be unnecessary when bugs are caught early and a forward-fix is safe; conversely, some incidents require halting rollout before broader data impact occurs.

Monitor:

- Application error rates and p95/p99 latency.
- Startup, readiness, and liveness probes.
- Database connection pools and timeouts.
- Lock waits, deadlocks, and long-running transactions.
- Replication lag.
- Query plans and slow queries.
- Backfill row counts, `NULL`s, duplicates, and orphans.
- Constraint/index validity.
- Liquibase execution duration and changelog locks.
- Consumer lag, batch jobs, and message retries.

Define halt thresholds before deployment. For instance, if latency breaches SLO, replication lag climbs steadily, or constraint violations spike, pause rollout and assess state immediately. Never wait until all new instances finish deploying to begin investigating.

## 19. Deciding Between Rollback and Forward-Fix

Rollback fits when changes are reversible, data has not been lossily transformed, and the target application version is compatible with the post-rollback schema.

Forward-fix fits when:

- The migration created or mutated data actively used by the app.
- Rollback would delete valid newly generated data.
- DDL cannot be safely inverted.
- The database sits in a partial state or multiple environments diverged.
- A new changeset can repair the issue without breaking compatibility.

Restore/PITR suits severe data incidents, provided RPO/RTO and lost intermediate transactions are evaluated.

| Question | If the Answer Is No |
|---|---|
| Does rollback preserve data that must be kept? | Consider forward-fix or restore |
| Does the older app run against the post-rollback schema? | Keep a compatible app version or design transitional schema |
| Is the DDL verified to be reversible? | Stop and evaluate repair |
| Do all targets share identical history state? | Handle per database; never bulk-rollback blindly |
| Does a tested backup/restore exist? | Never rely on untested backups |

## 20. Hands-On Exercise: Testing Rollback and Two-Version Compatibility

**Objective:** Verify a migration adding a column and transitioning the application to use it. Use a disposable lab database, never production.

### Step 1. Create the Baseline

Create an `orders` table with `id`, `status`, and representative data. Run the baseline root changelog and record `DATABASECHANGELOG`. Build or select an old app version that reads/writes only `status`.

### Step 2. Expand the Schema

Create a changeset adding a nullable `delivery_status` column with a `dropColumn` rollback for the lab database. Run `validate`, `update-sql`, and `update`.

Verify the old app still starts, reads, and writes. If the old app fails due to ORM mapping or `SELECT *`, record the cause and fix the expand strategy.

### Step 3. Deploy Compatible App

Build a new app version able to read both old and new data and write `delivery_status` per business rules. Test old and new app instances running concurrently against the expanded schema.

### Step 4. Backfill

Run a batched job migrating legacy data. Record checkpoints and reconcile row counts. Generate new live transactions during backfill to confirm the job does not overwrite newer values.

### Step 5. Test Application Rollback

Keep the schema in the expanded state and revert one instance to the old app. Confirm the old app stays operational. Verify whether data written by the new app is interpreted properly by the old app.

### Step 6. Test Database Rollback on a Clone

Clone the database after expand/backfill with newly generated data. Generate rollback SQL, review, and run it on the clone. Check whether dropping the column destroys data that must be kept. If retention is required, document that this rollback is forbidden in production and design a forward-fix or reverse data migration.

### Step 7. Enforce and Contract in a Separate Release

Once zero legacy writers remain and data invariants hold, add `NOT NULL` or required constraints. Cut all consumers over to the new column. Drop the old column only in a subsequent release after monitoring proves zero reads/writes remain.

### Step 8. Record Evidence

Retain:

- Artifact digest and application version.
- Liquibase version and DBMS/version.
- Root changelog and changeset history.
- Update and rollback SQL previews.
- Compatibility matrix and test results.
- Row count and reconciliation outcomes.
- Migration duration, locks, and latencies.
- Post-rollback smoke test results.
- Rollback/forward-fix decision and rationale.

## 21. Rollback and Compatibility Acceptance Checklist

- [ ] Application rollback, schema rollback, and data recovery distinguished.
- [ ] Compatibility matrix defined across app versions and schema states.
- [ ] Expand-and-contract divided into releases/steps with post-conditions.
- [ ] Every changeset has an appropriate rollback or documented irreversibility rationale.
- [ ] Rollback SQL reviewed prior to execution.
- [ ] Rollback tested on databases holding representative data.
- [ ] New data written post-migration before testing rollback.
- [ ] Old app tested against expanded schema.
- [ ] New app tested against transitional schema.
- [ ] Mixed-version / rolling deployment tested.
- [ ] Fresh install and upgrade paths tested.
- [ ] Partial execution and non-transactional DDL tested where applicable.
- [ ] `DATABASECHANGELOG`, checksums, and schema state verified post-rollback.
- [ ] Zero data loss verified or recovery plan established.
- [ ] Forward-fix/restore tested where rollback is unsafe.
- [ ] Test DBMS/version reflects production.
- [ ] CI/CD promotes the exact tested artifact and retains digests/evidence.
- [ ] Stop thresholds, monitoring, and decision owners defined.
- [ ] Historical changesets never edited and `DATABASECHANGELOG` never arbitrarily wiped.
- [ ] Approvals obtained for contract/destructive operations.

## 22. Conclusion

Testing rollback and application compatibility must validate **the full coordinated state of code, schema, and data**. Liquibase can execute changeset rollbacks, yet real-world recoverability depends on DDL behavior, newly generated data, DBMS transaction semantics, and active application versions. Therefore, test rollbacks on databases holding representative data while running both old and new application versions across transitional schema states.

Expand-and-contract, compatibility matrices, fresh-install/upgrade/rollback tests, mixed-version tests, and post-migration data checks form a repeatable workflow. Whenever rollback risks losing data or breaking application contracts, a forward-fix or controlled restore is often safer. Release only once SQL previews, migrations, rollback paths, application smoke tests, and operational criteria are backed by clear evidence.
