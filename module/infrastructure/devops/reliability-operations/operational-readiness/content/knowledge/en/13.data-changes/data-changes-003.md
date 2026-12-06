# Separating Expansion, Migration, and Contraction of Legacy Structures

Database schema changes are often deployed together with a single application release. That approach may work when there is only one instance and no other consumers, yet production environments typically run multiple versions concurrently during a rollout. Some instances still run old code, new instances already run new code, background workers may deploy on a different schedule, and reports or other services still read the same tables.

If a release renames or drops a column as soon as new code deploys, old instances can fail. If new code requires a newly added column before a migration completes in a region, rollout can fail. If data is converted too aggressively, the database can hold long locks, increase replication lag, or degrade live traffic.

**Expand-Migrate-Contract** breaks a data change into backward-compatible phases. The team expands the schema first so old versions keep running, migrates code and data step by step, and removes legacy structures only when no consumers still depend on them. This reduces the need to deploy application and schema changes at the exact same instant.

In Operational Readiness, the team must demonstrate migration ordering, cross-version compatibility, backfill progress, data verification methods, rollback conditions, and the safe timing for contracting legacy structures.

## 1. The Three Phases: Expand, Migrate, and Contract

### Expand — Adding Compatible Structures

Add new structures while keeping existing ones so running versions continue working. Examples:

- Adding a new column for an attribute currently stored in a legacy column.
- Adding a new table or mapping table.
- Adding an index in a way that avoids blocking traffic for too long.
- Adding an optional field to an event or API response.
- Adding a constraint in a mode that can be rolled out incrementally.

During this phase, do not drop or rename elements still used by old code. New structures are typically added in a way that allows legacy data not to be converted immediately.

### Migrate — Transitioning Code and Data

Deploy code capable of operating against the expanded schema, gradually shift writes and reads to the new structure, and backfill historical data. The team must verify that newly written data and converted data do not diverge.

Migration can span multiple releases:

- A compatible release reading both old and new structures.
- A release starting to write to the new structure.
- A process backfilling historical data.
- A release switching primary reads to the new structure.
- A release stopping writes to the legacy structure once all consumers have transitioned.

### Contract — Removing Legacy Structures

Only after verifying that no code, workers, reports, jobs, or integrations still use the legacy structure does the team remove the old column, table, index, or compatibility logic. This phase is more destructive because reverting the application may no longer be compatible with the contracted schema.

General flow:

~~~mermaid
flowchart TD
    A[Current schema and old application] --> B[Expand schema]
    B --> C[Deploy compatibility release]
    C --> D[Backfill and reconcile data]
    D --> E[Switch reads to new structure]
    E --> F[Stop old writes and retire old consumers]
    F --> G{All old dependencies removed?}
    G -->|No| F
    G -->|Yes| H[Contract old schema]
    H --> I[Verify service and data]
~~~

These three phases form a workflow that can span multiple deployments and change windows. Everything does not have to finish in a single release.

## 2. Why Is Cross-Version Compatibility Needed?

Production typically experiences a window where multiple versions coexist:

- Rolling deployments update one instance at a time.
- Blue/green deployments keep both old and new environments active during traffic shifts.
- Canary releases send only a fraction of traffic to the new version.
- Workers, schedulers, and message queue consumers follow separate release schedules.
- Some clients or external integrations upgrade slower than the service.

During the transition, the schema must serve both old and new code. At least four cases need to be considered:

| Application | Schema | Expectation |
|---|---|---|
| Old code | Old schema | Current behavior continues operating |
| Old code | Expanded schema | Does not fail due to newly added columns/tables |
| New code | Expanded schema | New code operates in compatibility mode |
| New code | Old schema | Permitted only if new code intentionally supports it; otherwise, migration must finish before deploying code needing the new structure |

Do not assume every additive change is safe. Adding a `NOT NULL` column without a default can fail on populated tables; adding a default can trigger a table rewrite or lock depending on database and version; adding an enum value can break old consumers that do not recognize it.

Explicitly define a compatibility matrix per release and check applications, workers, batch jobs, reporting, ETL, and event consumers.

## 3. Building an Inventory Before Changing the Schema

Before altering the database, know everywhere the structure is used. A column can be accessed by:

- API services and background workers.
- Scheduled jobs, stored procedures, or database triggers.
- BI reports, data warehouses, ETL pipelines, and exports.
- Message consumers or partner integrations.
- Operational scripts, legacy migrations, and support tools.
- Mobile apps or clients capable of sending legacy payloads.

For each component, record:

1. Owner and on-call operations team.
2. Running version and release cadence.
3. Columns, tables, views, procedures, or events used.
4. Read/write behavior and access frequency.
5. Upgradeability and lead time required to transition.
6. How to verify dependency on the legacy structure has ended.

If consumers cannot be identified, contraction cannot yet be declared safe. Query audits, database activity logs, application telemetry, or static searches can supply evidence, but account for infrequent monthly/quarterly access and reconciliation-period jobs.

## 4. Designing a Safe Expand Phase

The Expand phase must create the new schema without breaking the running version.

### Adding New Columns or Tables

Suppose the `orders` table has a `legacy_status` column and the team wants to move to `status_code`. An expansion migration can add the new column allowing `NULL`:

~~~sql
ALTER TABLE orders
ADD COLUMN status_code VARCHAR(32);
~~~

Old code continues reading and writing `legacy_status`. The new column exists but is not yet treated as the primary data source. The team can add indexes or mapping tables in a separate migration to control timing and impact.

Do not rename `legacy_status` at the same time as adding `status_code`. Renaming can break old code immediately.

### Choosing Nullable and Defaults Deliberately

Allowing `NULL` initially lets you add the column without converting all existing data at once. After backfill and verification, the team can enforce `NOT NULL` or constraints.

Defaults must be evaluated for the specific database and version. A default may apply to new rows without converting historical records as intended. Certain DDL statements may lock or rewrite large tables. Check the execution plan and documentation for the database engine in use.

### Building Indexes in a Production-Safe Manner

Building an index on a large table can consume I/O, CPU, and locks. Some databases support online or concurrent index builds, though syntax, limits, and conditions vary. Check:

- Does the index block writes or reads for an extended period?
- Are there transaction restrictions when building online/concurrently?
- If the operation fails, is an invalid/incomplete index left behind that needs cleanup?
- Is sufficient temporary disk space available?
- How do replication lag and query latency change?

Do not apply a single generic online-index syntax across all databases.

### Phased Constraints

For large tables, constraints can sometimes be added initially in an unvalidated state if supported by the database, then data verified and validated separately. This separates enforcing protection on new data from scanning all historical data. Exact behavior depends on the database engine.

## 5. Deploying Compatible Code Before Migrating Data

After Expand, deploy a code version capable of running against the expanded schema. This version must not assume the new column already holds data for every row if backfill has not finished.

Common strategies include:

### Dual-Read

Code reads the new field when a valid value is present; otherwise, it reads the legacy field and converts it according to agreed rules. Define how to handle cases where both fields have values that differ.

Do not silently prefer one field without recording the mismatch. If divergent data appears, emit metrics or controlled logs for investigation.

### Dual-Write

Code writes both the old and new fields within the same database transaction to keep both representations synchronized during transition. This lets both old and new code read newly written data.

Dual-write carries risks:

- One write branch succeeds while the other fails if they are not in the same transaction.
- The two fields may apply different normalization rules.
- Another consumer continues writing only to the old field.
- Multiple concurrent writers can overwrite each other out of order.

If both fields live in the same database, write them inside the same transaction and test all write paths. If they span two different systems, do not assume a local transaction protects both; use an outbox, events, or reconciliation.

### Read Switch

Once new data is backfilled and verified, switch primary reads to the new structure. Feature flags or group-based rollouts can limit blast radius. Retain the ability to revert to reading the legacy structure while legacy data is still maintained.

## 6. Backfilling Historical Data

Backfill is the process of converting existing data into the new structure. On large tables, avoid running a single table-wide `UPDATE` inside one long transaction by default.

A safe backfill typically includes:

- Batching by a stable key or time range.
- Bounding rows per batch and processing rate.
- Checkpointing to track progress.
- Idempotency so re-runs do not corrupt results.
- Updating only unconverted rows or rows matching an expected version.
- Retrying transient failures and isolating failing rows separately.
- Monitoring duration, row counts, errors, and replication lag.
- Pause/resume capability when production load rises.

Illustrative query example:

~~~sql
UPDATE orders
SET status_code = CASE legacy_status
    WHEN 'NEW' THEN 'PENDING'
    WHEN 'PAID' THEN 'CONFIRMED'
    WHEN 'VOID' THEN 'CANCELLED'
    ELSE 'REVIEW_REQUIRED'
END
WHERE id > :last_processed_id
  AND id <= :batch_end_id
  AND status_code IS NULL;
~~~

This is a simplified example. Before using it, establish the full mapping, data types, handling for unknown values, and synchronization with active writers. Do not allow unrecognized values to silently map to a default status that could mislead business logic.

### Handling Data Changing During Backfill

While the backfill runs, the application can still update rows. Choose a strategy so stale conversions do not overwrite newer data:

- Enable dual-write before starting the backfill so new rows always contain both representations.
- Backfill only rows whose version or state condition has not changed.
- Use optimistic concurrency or appropriate batch-level locking.
- Run a catch-up pass for rows modified during the scan.
- Reconcile data after writers stabilize.

Backfill must coordinate with code rollout. If a backfill process writes a stale value after a new request has already written the correct value to the new column, the row state can regress unless guarded by an update condition.

Specifically, old versions writing only `legacy_status` will not automatically update `status_code`. Before the final backfill pass and final reconciliation, ensure all legacy writers are upgraded or stopped. A typical safe sequence is: expand schema; deploy the compatibility release to all writers; confirm old instances, workers, and jobs have drained; run batched backfill; run catch-up for rows modified during transition; and only then close reconciliation. If legacy writers cannot be retired immediately, a temporary trigger or CDC bridge may be considered to sync, provided its semantics are tested, its impact monitored, and a plan exists to remove it before Contraction.

## 7. Validating and Reconciling Converted Data

Do not mark a migration complete merely because a batch job reports success. Verify that the new data accurately reflects the old data under business rules.

Checks can include:

- Row counts within the target migration scope.
- Rows still containing `NULL` in the new column.
- Count of unmappable values.
- Rows with mismatches between old and new representations.
- Aggregations by status, tenant, or date.
- Checksums or hashes per partition where appropriate.
- Constraints, unique keys, and foreign keys.
- Representative business queries and API responses.
- Replication lag and replica health.

When a conversion is lossy or changes semantics, matching row counts are insufficient. Define conversion rules, exceptions, and handling for unmappable records.

Run reconciliation in batches or by partition to avoid heavy production queries. Store results, timestamps, mapping versions, and inspected scope as evidence.

## 8. Switching Reads and Stopping Legacy Writes

Once backfill meets acceptance criteria, move the read path to the new structure incrementally:

1. Run shadow reads or compare old/new results without returning the new result to users.
2. Monitor mismatches, latency, and query errors.
3. Shift a small share of traffic to the new read path.
4. Increase the traffic share gradually as metrics stabilize.
5. Shift the full read path to the new structure.
6. Retain dual-writing for the agreed rollback window.
7. Stop writing to the legacy structure once all legacy writers and consumers are retired.

Shadow reads must not duplicate side effects. Execute only safe read operations with bounded load and avoid returning secondary results to clients.

After stopping writes to the legacy field, confirm no jobs or old versions still write to it. Write audits, query telemetry, or temporary triggers can be used if appropriate, noting that triggers carry overhead and must be managed as part of the migration.

## 9. Contract: Removing Legacy Structures

Contraction begins only when evidence confirms:

- All application instances and workers run compatible versions.
- No clients or consumers depend on the legacy field.
- Backfill is complete and new data is verified.
- The primary read path uses the new structure stably.
- No writers update the legacy structure.
- Reports, ETL, stored procedures, triggers, and operational tools have transitioned.
- The rollback window relying on the legacy structure has ended, or a formal risk-acceptance decision exists.
- Backup and restore plans compatible with the new schema have been verified.

Only then can old columns or tables be dropped in a separate migration. On large tables, a `DROP` DDL can still acquire locks or trigger metadata changes impacting active queries; evaluate per database engine.

Do not merge contraction into the same release as the initial new-code deployment without an observation period and evidence that legacy dependencies are gone.

### Why Is Contraction Hard to Roll Back?

Before dropping the legacy column, old code can still run if an application rollback is needed. After dropping it, old code lacks the schema it requires. If the legacy data was not retained or cannot be reconstructed, rollback may require restoring a backup or running a risky reverse migration.

Therefore, contraction is usually a destructive decision requiring separate approval. Post-contraction, the recovery strategy is usually to roll forward with a newer migration, or recover via DR procedures if data was lost.

## 10. Schema Migration and Data Migration Are Distinct Tasks

**Schema migration** alters structure: adding columns, tables, indexes, constraints, views, or removing legacy elements.

**Data migration** transforms content: backfilling, normalizing, changing encodings, migrating states, splitting/merging records, or moving data to another system.

These two types can deploy at different times. Schema expansion is usually required first; data migration can run in the background; contraction follows only after both data and code have transitioned.

Do not let applications automatically run a large data migration at startup. That can cause multiple instances to run the migration simultaneously, prolong startup, hold locks, or make rollouts difficult to control. Use a dedicated migration job with an owner, lock coordination, checkpointing, and telemetry.

## 11. Managing Migration Scripts

Migration scripts form part of schema history and belong under version control.

Each migration should document:

- Unique ID or version.
- Description of purpose and reason for change.
- Preconditions and postconditions.
- Supported database/versions.
- Estimates of locks, I/O, storage, and runtime.
- Re-runnability or how application status is determined.
- Handling if the script stops mid-run.
- Reviewers and change record.

Migrations are usually recorded as applied in a schema history table. Do not edit an old migration already applied in production to alter historical results; create a new migration to fix or append changes.

Migration idempotency must be defined carefully. Some tools mark migrations to run once; operational scripts may need resume support. Do not simply add `IF NOT EXISTS` and assume every state is valid: an object might exist with the wrong definition.

## 12. Controlling Locks and Production Impact

DDL and backfills compete for resources with live traffic. Before execution, check:

- Table size and number of rows to process.
- Associated indexes, foreign keys, triggers, and constraints.
- Statement lock mode and lock hold duration.
- Transaction duration and deadlock risk.
- Disk space, temporary storage, and transaction log growth.
- CPU, I/O, replication lag, and connection pools.
- Batch query plans and needed indexes.
- Lock wait duration and timeout behavior.

Use small batches, frequent commits, and backfill throttling. Set appropriate statement timeouts or lock timeouts so migrations do not wait indefinitely. If load or replication lag thresholds are breached, the job must throttle down or pause.

A migration that finishes quickly on small staging data may run for hours in production. Test with production-like data scale and distribution, or use grounded benchmarks when real data cannot be replicated.

## 13. Constraint Changes and Invalid Data

When converting a nullable column to `NOT NULL` or adding a unique constraint, do not assume existing data already complies.

A typical safe sequence is:

1. Add the column or constraint in a compatible mode if supported by the database.
2. Deploy code that writes valid values for all new records.
3. Backfill legacy records.
4. Query and remediate violating rows.
5. Validate the constraint or run full verification.
6. Switch code to rely on the new constraint.
7. Remove compatibility logic if no longer needed.

For unique constraints, determine how duplicates are handled before building the index. For foreign keys, locate orphan rows and define remediation rules. For enums or check constraints, verify legacy values and inputs from older clients.

Do not automatically delete or merge duplicate records without business rules and proof of which record is authoritative.

## 14. Changing API and Event Schemas Alongside the Database

Database changes often entail API or message changes. Manage compatibility end-to-end:

- Add new fields as optional or with defaults understood by old consumers.
- Do not change the meaning of existing fields without versioning or a transition plan.
- Consumers should ignore unknown fields where contracts allow.
- Producers must not emit new enum values before affected consumers can handle them.
- Maintain readability of legacy events across replay/retention windows.
- Version schemas and document compatible producers/consumers.
- Run contract tests against critical consumers.

If events persist in a broker or event store for months, removing a field from today's producer does not erase historical events. New consumers must still handle legacy schemas or have an upcasting/mapping step.

## 15. Rollback, Roll-Forward, and Points of No Return

Application rollback and data rollback are distinct operations. You can roll back a binary while keeping an expanded schema, whereas not every migration can be safely reversed.

### Before Contraction

More options are typically available:

- Roll back the application to the previous version if the schema remains compatible.
- Disable feature flags and revert to the old read path.
- Keep dual-write active so legacy data continues to be updated.
- Pause backfill and resume after resolving the root cause.
- Run a corrective migration or roll forward.

### After Contraction

Once legacy structures are dropped:

- Do not deploy old code requiring the dropped column.
- You may need to recreate structures and backfill backward if the new data still contains sufficient information.
- You may need to restore into a separate environment and extract data.
- It is often safer to repair via a new forward migration if the new schema retains required data.

Before contraction, identify the last safe rollback point and the approver. Pre-migration backups provide a recovery path, yet restoring an entire database can lose valid transactions occurring after the backup. Evaluate RPO, RTO, and reconciliation plans before choosing a full restore.

## 16. Example: Migrating Order Statuses

Suppose the `orders` table stores string statuses in `legacy_status` with values `NEW`, `PAID`, and `VOID`. The team wants to adopt `status_code` with values `PENDING`, `CONFIRMED`, and `CANCELLED` to standardize contracts across services.

**Expand**

- Add nullable column `status_code`.
- Add indexes if required by new queries and after assessing impact.
- Deploy code capable of reading both columns.
- New code writes both `legacy_status` and `status_code` inside the same transaction.

**Migrate**

- Run batched backfill by order ID.
- Map `NEW` → `PENDING`, `PAID` → `CONFIRMED`, `VOID` → `CANCELLED`.
- Route unrecognized values to a review queue; do not automatically convert them to a success state.
- Compare row counts, values, and aggregations by day/tenant.
- Run shadow reads to compare old and new results.
- Gradually shift the read path to `status_code`.
- Confirm no workers or consumers read only `legacy_status`.
- Stop writing `legacy_status` after the agreed rollback period.

**Contract**

- Confirm no queries, reports, or scripts use `legacy_status`.
- Confirm backfill and reconciliation have no unresolved mismatches.
- Review backup/restore against the new schema.
- Approve the migration to drop `legacy_status`.
- Monitor query errors, latency, and order states after contraction.

If an older client still sends legacy status values, the API layer must continue mapping during the support window or reject them according to the published contract. Never allow clients to write invalid values directly into the new column.

## 17. Example: Migrating a Large Table with Background Backfill

An `events` table with hundreds of millions of rows needs a new `normalized_type` column. Updating the entire table in a single transaction would generate huge transaction logs, hold long locks, and lag replicas.

The team can:

1. Add nullable `normalized_type`.
2. Deploy the new writer so all new events populate `normalized_type`.
3. Run backfill by ID range, e.g., a few thousand rows per batch, tuned to load.
4. Persist a checkpoint after each committed batch.
5. Monitor CPU, I/O, lock waits, replication lag, and query latency.
6. Pause when traffic exceeds thresholds or replica lag rises.
7. Run catch-up for rows modified during backfill.
8. Reconcile values by partition and handle unmapped rows.
9. Switch readers to `normalized_type`.
10. Wait for the compatibility period to expire before contracting legacy fields if any.

Batch size should not be chosen as a single hardcoded constant for all databases. Benchmark to find the right balance among throughput, transaction duration, and production workload impact.

## 18. Observability and Migration Stop Criteria

Migrations need dedicated dashboards and alerts. A job can keep running while steadily degrading the service.

Monitor:

- Migration version and per-step status.
- Backfill rows processed, remaining, throughput, and error count.
- Latest checkpoint and last batch timestamp.
- Row mismatches, remaining `NULL`s, and unmapped values.
- Lock waits, deadlocks, and transaction duration.
- CPU, memory, disk I/O, and transaction log growth.
- Database connection pool and query latency.
- Replication lag and replica health.
- Outbox/event backlog if the migration emits events.
- SLIs of affected APIs and business flows.

Every migration should define stop criteria before running:

- Error rate or latency breaches thresholds.
- Replication lag exceeds limits.
- Prolonged lock waits or rising deadlocks.
- Disk or transaction log space approaching limits.
- Mismatches increasing rather than decreasing.
- Incompatible consumers or business errors detected.

When stop criteria trigger, pause the process safely, preserve the checkpoint, and investigate. Do not kill a migration arbitrarily without understanding its active transaction and commit state.

## 19. Data Migration Runbook

The runbook should enable on-call responders to know which phase the migration is in and what actions are safe.

Contents should include:

- Change record, owner, and approver.
- Pre/post schema versions and compatibility matrix.
- Prechecks, backup/recovery points, and start conditions.
- Execution commands or job triggers, monitoring steps, and checkpoints.
- Pause/abort thresholds and safe stopping instructions.
- How to resume or re-run idempotent batches.
- Reconciliation queries and valid-data criteria.
- How to switch read/write paths or feature flags.
- Consumers requiring upgrade confirmation.
- Contraction conditions and drop approver.
- Rollback/roll-forward plan and point of no return.
- Dashboards, alerts, and escalation channels.

Do not place secrets or sensitive production data in the runbook. Data-modifying commands must be reviewed, tightly scoped, and avoid unauditable manual edits.

## 20. Integrating Expand-Migrate-Contract into Operational Readiness Review

ORR must confirm that data changes have a phased plan, that old and new versions can coexist per a tested matrix, and that legacy structures are removed only with sufficient evidence.

| Review Domain | Questions to Answer | Appropriate Evidence |
|---|---|---|
| Scope and ownership | Which tables, columns, consumers, and owners are affected? | Schema inventory, dependency map, and change record |
| Compatibility | Which old/new versions are compatible with which schemas? | Compatibility matrix, contract tests, and rollout plan |
| Expand | Is DDL safe for the table size and database version? | Migration plan, query/lock assessment, and test results |
| Backfill | Does the job have batching, checkpointing, throttling, and resume? | Job configuration, run logs, and checkpoint evidence |
| Data correctness | How are mappings and invariants verified? | Reconciliation reports, mismatch lists, and constraints |
| Read/write switch | When do reads switch, dual-writes stop, and old readers retire? | Feature flag plan, traffic metrics, and consumer sign-off |
| Contract | Is there proof no dependencies on legacy structures remain? | Query audits, version inventory, job/report owner confirmations |
| Recovery | Are backups, rollbacks, and points of no return clear? | Recovery points, rollback/roll-forward plans, and approvals |
| Operations | Who monitors the migration and when must it pause? | Dashboards, alerts, runbooks, and on-call owners |
| API/events | Do legacy consumers handle new schemas and historical events? | Schema compatibility tests and consumer matrix |

Before the review, the Technical Owner should prepare the migration sequence, compatibility matrix, test results on representative data, backfill plan, stop criteria, and contraction conditions. For destructive changes, specify who approves them and what evidence proves no dependent consumers remain.

If all consumers have not yet been identified or there is no way to validate post-backfill data, contraction must not be treated as an automatic calendar step. ORR should record risks, owners, and exit conditions required before proceeding.

## 21. Common Pitfalls

- **Renaming or dropping columns alongside new code deployment:** old instances fail during rolling deployments.
- **Adding `NOT NULL` immediately on populated tables:** migrations can fail or acquire long locks.
- **Running a full-table `UPDATE` in one transaction:** causes locks, log growth, and replication lag.
- **Backfilling without checkpoints:** failed jobs restart from scratch or lose track of processed data.
- **Dual-writing outside a transaction:** the two representations drift when one write fails.
- **Backfill overwriting newer data:** rows updated while the job runs can regress in state.
- **Checking only row counts:** matching counts do not prove mappings are accurate.
- **Switching reads before new data is ready:** APIs can return missing or wrong data.
- **Contracting too early:** legacy workers, reports, or consumers still access dropped structures.
- **Assuming application rollback is always enough:** contracted schemas may no longer support old binaries.
- **Ignoring historical events:** new consumers may fail to read old messages still within retention.
- **Omitting pause criteria:** migrations keep running even while production SLIs degrade.

## 22. Pre-Production Data Change Checklist

1. Affected schemas, data, APIs, events, reports, workers, and consumers are identified.
2. Owners are assigned for migration, backfill, application, and each critical dependency.
3. A compatibility matrix exists for old/new code with old/new schemas.
4. Expand phase only adds compatible structures without dropping existing elements.
5. DDL is assessed for database version, table size, locks, and resources.
6. Compatible code deploys before migrating data or reading new structures.
7. Dual-writes use transactions or appropriate distributed mechanisms with mismatch tests.
8. Backfill supports batching, checkpointing, throttling, idempotency, and resume.
9. New writers and backfill do not overwrite each other's data.
10. Mappings define rules for invalid values and business exceptions.
11. Reconciliation covers row counts, `NULL`s, mismatches, constraints, and invariants.
12. Read switch uses shadow/canary validation, metrics, and reversibility within the allowed window.
13. All legacy writers, readers, workers, reports, and consumers are confirmed migrated.
14. Contraction has separate approval, backup/recovery evidence, and a defined last rollback point.
15. Dashboards, pause criteria, runbooks, and on-call owners cover the entire change.
16. API and event schemas maintain compatibility with consumers and historical data per policy.
17. Migration results and ORR decisions are recorded for audit and operations.

Expand-Migrate-Contract decouples schema evolution from switching the entire application at once. Expand introduces compatible structures, Migrate transitions code and data in a controlled manner, and Contract removes legacy pieces only after proving zero dependencies remain. When each phase has an owner, verification criteria, and a recovery plan, teams can evolve production data while keeping the service available throughout rollout.
