# Coordinating Application Deployment with the Expand-Migrate-Contract Sequence

## 1. Why must application deployment coordinate with data changes?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn how to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud. A release often changes both code and how the application reads, writes, and interprets data. If database schemas change out of order, older application instances can fail even when the rollout controller reports Pods as healthy.

For example, version 1 reads the `full_name` column. Version 2 wants to replace it with `given_name` and `family_name`. If the migration drops `full_name` before all v1 instances stop running, requests still hitting v1 will fail. If the two new columns are added and version 2 writes to them while version 1 continues reading and writing `full_name`, data can become inconsistent. If code rolls back to v1 after version 2 has written data in the new schema, v1 may fail to read it or overwrite and lose information.

**Expand-Migrate-Contract (EMC)** breaks data changes into compatible phases so old and new applications can coexist during the transition:

1. **Expand:** add new structures in a way that does not break current code.
2. **Migrate:** copy or backfill data into the new structure, potentially in batches with verification.
3. **Switch:** transition the application to read/write using the new structure once data is ready.
4. **Contract:** remove old structures only after no code, job, or consumer depends on them.

Some references fold Switch into Migrate or describe EMC as three phases: Expand, Migrate, and Contract. In this lesson, Switch is separated out to clarify when application behavior changes. This is an execution organizing technique, not a mandatory standalone stage in every system.

After this lesson, you can:

- Explain why schemas need backward and forward compatibility during rollouts.
- Plan Expand-Migrate-Contract for a data change.
- Coordinate migrations with Recreate, Rolling Update, Blue-Green, and Canary.
- Design idempotent backfills with checkpoints, throttling, and verification.
- Manage dual-read, dual-write, events, and queue consumers.
- Determine when it is safe to switch and when it is safe to contract.
- Distinguish application rollback from data rollback.
- Establish release gates, observability, and runbooks for migrations.

## 2. Compatibility concepts to understand

A database can be accessed concurrently by multiple application versions, migration jobs, workers, scheduled jobs, and consumers. Each component may be released at a different time.

### 2.1. Backward compatibility

The new schema continues supporting old code. For instance, adding a new nullable column unknown to old code is typically backward compatible, provided constraints, triggers, or semantic changes do not break old code.

### 2.2. Forward compatibility

New code can operate against the old schema during a transition period. For instance, the new version can read the old column if the new column has not yet been backfilled. Not every release needs forward compatibility, but it helps when application deploys and database migrations cannot happen atomically.

### 2.3. Compatibility window

The period during which multiple app/schema versions coexist. Rolling Update can run old and new Pods concurrently; Blue-Green retains both pools; Canary keeps stable and canary active. The schema must support every version capable of receiving requests or processing events during this window.

### 2.4. Contract

Contract is the point where old columns, tables, indexes, API fields, event fields, or behaviors are removed. Contraction is safe only once it is proven no consumers still need the old element, rollback targets do not depend on it, and related jobs/backups/analytics have been addressed.

### 2.5. Data compatibility differs from schema compatibility

Two versions can run against the same schema while interpreting data differently. For example, a new version changes stored units from cents to decimal or alters the meaning of a status field. Therefore, verify data types, nullability, defaults, semantics, invariants, and side effects.

## 3. The Expand-Migrate-Contract sequence

EMC reduces risk by splitting compatibility-breaking changes into small verifiable steps.

~~~mermaid
flowchart TD
    A[Current schema and app v1] --> B[Expand: add compatible schema]
    B --> C[Deploy app v2 compatible with old and new]
    C --> D[Migrate: backfill and verify data]
    D --> E[Switch reads and writes to new representation]
    E --> F[Wait for old app and consumers to disappear]
    F --> G[Contract: remove obsolete schema]
    G --> H[App v3 uses new schema only]
~~~

Ordering may vary by architecture. Some systems require running migrations before deploying code; others add schemas, deploy dual-supporting code, and backfill afterward. The general rule is that every step must allow all active producers and consumers to interact safely.

### 3.1. Expand

Add new structures additively: new columns, new tables, new indexes, optional fields, or event fields with defaults. Never immediately drop or rename objects currently used by old code.

### 3.2. Migrate

Move legacy data into the new structure. Backfills may run multiple times and require checkpoints, batch sizing, rate limits, retries, and reconciliation. Avoid one giant transaction that locks tables or induces replication lag.

### 3.3. Switch

Once data is ready and compatible code is deployed, switch the read path or write path to the new structure. Feature flags or controlled configs can govern this. Monitor results and retain the ability to fall back to the old read path during a safe window.

### 3.4. Contract

Remove legacy structures or transitional constraints after all consumers have moved. Contraction is typically released as a separate migration, decoupled from the first release that introduced the new schema.

## 4. Pre-rollout compatibility matrix

Before deploying, build a matrix for versions that may run concurrently.

Example replacing `full_name` with `given_name` and `family_name`:

| App version | Read `full_name` | Write `full_name` | Read new columns | Write new columns |
| --- | --- | --- | --- | --- |
| v1 | Yes | Yes | No | No |
| v2 transition | With fallback | Per transition policy | With fallback | Optional dual-write |
| v3 new-only | No | No | Yes | Yes |

The schema must support all behaviors in the matrix during each phase. Test not only v1 against the old schema and v3 against the new schema; test transitional combinations such as `v1 + expanded schema`, `v2 + expanded schema`, and `v2 + in-progress backfill`.

### 4.1. Identify surviving versions

Account for:
- Web/API instances.
- Background workers and scheduled jobs.
- Consumers still processing older messages.
- Batch jobs or reporting processes.
- Older client apps if clients access APIs/schemas directly.
- Read replicas, CDC connectors, and data pipelines.
- Disaster recovery environments that might be activated.

Do not contract merely because a Deployment finished. Old Pods may be gone while old workers or daily jobs still depend on the schema.

## 5. Designing a safe Expand phase

Expand must avoid breaking running code or causing prolonged locks.

### 5.1. Adding new columns

Illustrative example:

~~~sql
ALTER TABLE customers ADD COLUMN given_name VARCHAR(120);
ALTER TABLE customers ADD COLUMN family_name VARCHAR(120);
~~~

This is generic SQL. Syntax, locking behavior, default handling, and online support depend on the database engine/version. Before production, consult your database documentation and test on production-scale data.

### 5.2. Avoid early renames or drops

Renaming a column can leave old code unable to find the column name. Dropping a column guarantees breaking consumers still using it. Run the new columns alongside, migrate applications, and contract afterward.

### 5.3. Indexes and constraints

Creating indexes on large tables can consume heavy I/O, CPU, and locks. Use online/concurrent index creation if supported by the database and understand its limits. Adding `NOT NULL` or unique constraints may require table scans or locks; typically backfill, check duplicates, and validate before enabling constraints.

### 5.4. Defaults and nullability

Do not assume adding a column with a default is always free or harmless to code. A default may change insert behavior for old versions; new nullability constraints may break code expecting populated data. Choose an initial state accepted by old code.

### 5.5. DDL is a release with its own risks

Monitor duration, lock waits, replication lag, disk usage, transaction log/WAL growth, and query latency. Migrations need timeouts and safe cancellation mechanisms. If DDL is interrupted, determine actual state before retrying.

## 6. Designing the Migrate and backfill phase

Backfilling converts old data to the new representation. On large tables, run it as a separate workload rather than embedding all work in application startup.

### 6.1. Idempotency

Re-running a batch must not corrupt data or overwrite newer updates. Use stable keys, explicit update predicates, and version/timestamp checks. Never assume a job runs only once.

### 6.2. Checkpointing

Store checkpoints by primary key range, partition, or cursor. When a job stops, it can resume from the last confirmed position. Checkpoints must advance only after a batch commits successfully.

### 6.3. Batch sizing and throttling

Pick small batches and measure duration and locks. Throttle rate according to CPU, I/O, replication lag, query latency, and production traffic. Increase batch sizes only when system headroom permits.

### 6.4. Concurrent writes

During backfill, the application may continue modifying data. Define a source of truth and race-resolution rules:
- Use transactional dual-write or outbox.
- Backfill up to a watermark, then replay change logs.
- Use `updated_at`/version checks to avoid backfills overwriting newer data.
- Briefly lock a specific operation if business logic allows.

### 6.5. Verification

Reconcile record counts, null counts, per-partition checksums/hashes, aggregates, and business invariants. Matching row counts alone are insufficient if individual record contents are wrong. For sensitive data, use verification methods that avoid exposing raw contents.

## 7. Dual-read and dual-write

Dual-read/dual-write can aid transitions, though they increase complexity. Do not enable both merely because two schemas exist.

### 7.1. Dual-read

The application reads the new structure first, falling back to the old structure when new data is absent. Track metrics for fallback rate. If fallbacks remain frequent, do not contract the old column yet.

### 7.2. Dual-write

The application writes both old and new structures. If the two writes are not inside the same transaction or backed by reconciliation, one write may succeed while the other fails.

Prefer a single source of truth. If two updates must span multiple systems, consider transactional outbox, CDC, or idempotency-keyed events. Monitor write mismatches and have a repair path.

### 7.3. Never let both sides act as source of truth

If v1 writes `full_name` and v2 writes `given_name`/`family_name` while both sides sync without clear rules, race conditions can lose data or revert to stale values. Define write ownership per phase and timestamps/versions for conflict resolution.

### 7.4. Stopping dual-write at the right time

Once all writers have moved to the new structure and backfill/verification are complete, stop writing the old structure. Observe for a sufficient window before dropping. If legacy readers remain, keep read compatibility or migrate consumers first.

## 8. The Switch phase: transitioning read and write paths

Switch is the decision where the application begins treating the new representation as primary. This can be rolled out via a new release, feature flag, or controlled configuration.

### 8.1. Pre-switch conditions

- Schema expansion is complete and verified.
- Backfill meets coverage and invariant checks.
- New writes are synchronized or have a replay mechanism.
- Current app versions support the new schema.
- Workers, reports, and consumers are compatible.
- Metrics exist for read fallbacks, write mismatches, and data errors.
- Rollback targets can function against current data state.

### 8.2. Switch reads first or writes first?

There is no single universal order. One common sequence:
1. Expand schema.
2. Deploy app able to read old and new, while still writing the old source or dual-writing.
3. Backfill data.
4. Verify.
5. Switch reads to new.
6. Switch writes to new and stop old writes.
7. Observe.
8. Contract.

Some domains require switching writes before reads; choose based on your consistency model and business invariants. Document the authoritative data source at every step.

### 8.3. Feature flags

Flags can control read or write paths, but flags do not replace schema compatibility. Ensure:
- Safe default values.
- Flag owner and expiration.
- Metrics sliced by flag state.
- Change permissions and auditing.
- Flag rollback procedure.
- Plan to remove the flag post-contraction.

### 8.4. Never switch on gut feeling

Switch only when verification passes, telemetry is valid, and guardrails are clear. If data is incomplete or lag is high, stay in the prior phase and investigate.

## 9. The Contract phase: removing legacy structures

Contraction is usually the compatibility-breaking step and the hardest to roll back. Separate it from the initial release that added the new schema.

### 9.1. Contraction conditions

- No application version reads/writes the old structure.
- Workers, cron jobs, reporting, and consumers have migrated.
- Read fallbacks to old structures are zero or at an explained, approved level.
- Dual-write has stopped with zero mismatches.
- Backfill is complete and verification passes.
- Rollback windows for versions depending on the old schema have closed.
- Backup/restore and retention have been reviewed.
- Approval is granted for the compatibility-breaking migration.

### 9.2. Drop incrementally

You can stop writes first, then stop reads, and only then drop columns/indexes/tables. Monitor dependencies and query logs if supported by the database. Drop one object at a time to catch impacts easily and avoid large hard-to-recover migrations.

### 9.3. Contracting APIs and events

Not only databases need EMC. API fields, protobuf fields, event schemas, queue payloads, and cache keys also have lifecycles. Old consumers may process messages lingering long after producers deployed. Remove fields only after all supported consumers have migrated and old message retention windows have elapsed.

### 9.4. Contraction is not casual cleanup

When it isn't yet proven that zero consumers remain, keeping the legacy structure longer is generally safer. Still, assign an owner and deadline so old schemas do not linger forever. Document reasons for delays and the removal plan.

## 10. Coordinating EMC with Recreate

Recreate stops the old group before starting the new group. This can shorten how long two versions coexist, but does not remove the need for data compatibility.

### 10.1. Recommended sequence

1. Expand schema while old version still runs.
2. Verify DDL safety.
3. Stop or drain old app per plan.
4. Deploy new app compatible with both old and new schemas.
5. Backfill/verify in appropriate order.
6. Switch reads/writes.
7. Keep old schema during the rollback window.
8. Contract in a later release.

### 10.2. Specific risks

Recreate incurs downtime during boot and readiness. Running long migrations inside the downtime window stretches outage duration. Offload long backfills outside the service downtime window whenever possible.

### 10.3. Rollback

Rolling back the app to the old image is safe only if the schema remains compatible with the old app. Therefore, never contract immediately after Recreate. If the new version wrote data the old version cannot understand, roll forward or perform a controlled data conversion.

## 11. Coordinating EMC with Rolling Update

Rolling Update typically runs old and new Pods serving traffic concurrently. This scenario requires the clearest backward compatibility.

### 11.1. Recommended sequence

1. Expand schema.
2. Deploy new version capable of running against expanded schema and legacy data.
3. Let old/new coexist during rollout.
4. Backfill via a separate job or controlled worker.
5. Verify and switch reads/writes in stages.
6. Wait for all old Pods/workers to drain.
7. Keep old schema during the rollback window.
8. Contract once no old consumers remain.

### 11.2. Mixed-version compatibility

During rollout, requests may land on v1 or v2. A request written via v2 and subsequently read via v1 must still produce deterministic behavior. Check sessions, caches, queues, and transactions across both versions.

### 11.3. Rollout gates

Halt batches if:
- New Pods fail Readiness.
- Schema migrations cause locks or replication lag.
- Error rates or latency breach SLOs.
- Read fallbacks or write mismatches exceed thresholds.
- DB connections or CPU saturation spike abnormally.
- Backfill impacts primary workloads.

## 12. Coordinating EMC with Blue-Green

Blue-Green keeps two pools coexisting and enables rapid traffic shifts. Both Blue and Green usually share the same database, so the schema must support both versions for as long as Blue remains a rollback target.

### 12.1. Recommended sequence

1. Expand schema prior to spinning up Green.
2. Verify Blue still operates on the expanded schema.
3. Create Green from the new image and run smoke checks.
4. Keep Green at low or zero traffic during verification.
5. Backfill/verify if not yet done.
6. Switch Green to new reads/writes via flag or release.
7. Shift traffic and observe.
8. Keep Blue ready during the rollback window.
9. Contract only when Blue is no longer used as a rollback target.

### 12.2. Shared database

Blue and Green commonly share a database; do not assume each pool gets its own database. If Green writes new schema/data, Blue must still read it upon rollback. If separate databases are needed, design replication, consistency, cutover, and reconciliation as a separate engineering problem.

### 12.3. Rollback limits

Shifting traffic back to Blue does not revert data written by Green. If Green created new representations, Blue must remain compatible with that data. Contracting old schemas breaks rollback to Blue if Blue relies on legacy columns.

## 13. Coordinating EMC with Canary

Canary limits blast radius by letting a small slice run the new version, yet old and new access production data concurrently.

### 13.1. Recommended sequence

1. Expand schema.
2. Deploy Canary capable of safely reading/writing old and new data.
3. Route a portion of traffic and monitor.
4. Backfill in batches if needed.
5. Check data mismatches, read fallbacks, write errors, and business invariants.
6. Ramp traffic by stage as samples and gates pass.
7. Switch all writers/readers.
8. Keep old schema during the rollback window.
9. Contract once no old versions/consumers remain.

### 13.2. Never let Canary arbitrarily alter data semantics

A Canary might receive only 5% of traffic while writing data that the entire stable version must read. If Canary changes enums, formats, or invariants in ways v1 does not understand, the blast radius is no longer bounded to 5%.

### 13.3. Monitor by version and cohort

Separate metrics for:
- Read fallbacks.
- Dual-write mismatches.
- Null/missing fields.
- Parse/validation failures.
- Duplicate/lost events.
- Business invariant violations.
- DB locks, replication lag, and query latency.

### 13.4. Aborting Canary

If data corruption, severe mismatches, or inability of the old version to read new data is detected, stop Canary traffic and retain the expanded schema. Investigate written data; do not simply roll back traffic and assume the database reverted to its prior state.

## 14. Migration jobs: ownership, retries, and concurrency

Migrations need an owner, explicit state, and operational lifecycles decoupled from application Pod lifecycles.

### 14.1. Avoid running migrations on every replica startup

If every Pod runs the same migration on startup, instances may contend for locks or execute concurrently. A dedicated migration job/controller governs concurrency, permissions, logs, and checkpoints.

### 14.2. Single-writer or locking

Use appropriate locking/leasing so two identical migrations never run concurrently by accident. Locks need timeouts, owner identities, and release mechanisms if a process dies. Never use indefinite locks without a recovery procedure.

### 14.3. Idempotent migrations

Each step must track completion status. Use a migration ledger or checkpoint with transactional semantics. If a step stops midway, the next run must detect state and resume safely.

### 14.4. Retries and failure handling

Distinguish transient failures like network timeouts from logic/schema errors. Retry with backoff and limits. If a batch commits before its checkpoint is written, retries must not create duplicates or overwrite data. If DDL is non-transactional on your database engine, runbooks must describe how to detect partial states.

### 14.5. Dedicated permissions

Migration identities typically need higher DDL/DML privileges than application runtimes. Grant separate permissions, use short-lived credentials where possible, audit usage, and revoke post-migration. Routine application workloads should not run as schema owner.

## 15. Controlling locks, replication lag, and performance impact

Logically safe migrations can still cause operational incidents.

Monitor:
- DDL duration and lock waits.
- Long-running transactions.
- Deadlocks and statement timeouts.
- CPU, I/O, disk space, and transaction log/WAL growth.
- Replication lag and replica freshness.
- Query p95/p99 and connection pool waits.
- Autovacuum/maintenance or compaction backlogs depending on database.
- Queue lag and batch completion time.

Tune batch sizes based on real observations. Pause backfills if latency or replication lag exceeds thresholds. Avoid running heavy migrations alongside peak traffic, backups, or critical batches when they compete for resources.

### 15.1. Lock timeouts and statement timeouts

Set timeouts so migrations never wait indefinitely for locks or hold transactions too long. Align timeouts with the DDL and database engine. On timeout, inspect what the migration altered before retrying.

### 15.2. Killing does not mean rolling back

Killing a migration process does not guarantee committed DDL/DML was reverted. Verify schemas, row counts, checkpoints, and transaction states. You may need to resume, repair, or roll forward.

## 16. Application rollback vs. data rollback

These are two distinct operations.

### 16.1. Application rollback

Shifting traffic back to a prior version or deploying an old image. This is safe only when the old version is compatible with the current schema and data.

### 16.2. Schema rollback

Restoring the old schema or reversing the migration. Not every migration is reversible. Dropping/transforming data can lose information; adding columns is generally easier to retain than dropping columns.

### 16.3. Roll-forward

If schemas/data changed in ways that cannot be safely reversed, releasing a new fix compatible with the current state is usually safer than forcing the old schema back. Record the decision and protect data.

### 16.4. Safety rules

- Never contract in the same initial release that changes representations.
- Never roll back an app to a version that does not understand written data.
- Never run down migrations automatically without assessing data.
- Keep backups/PITR per RPO/RTO, without treating backups as routine release rollback.
- Rehearse rollbacks with representative data and actual app versions.

## 17. Release gates and observability for EMC

Each phase needs clear entry/exit criteria.

| Phase | Entry gate | Exit gate to next phase |
| --- | --- | --- |
| Expand | DDL review, backup/recovery, capacity and lock plan | New schema exists; old app remains healthy |
| Deploy compatible app | Compatibility matrix and tests pass | Old/new run concurrently; zero schema errors |
| Migrate | Idempotent backfill, checkpoints, rate limits | Coverage and invariants met; lag/latency within thresholds |
| Switch | New read/write paths tested; rollback plan ready | Fallbacks/mismatches within limits; business outcomes pass |
| Contract | Zero old consumers remain; rollback window closed | Old schema removed; queries and consumers error-free |

### 17.1. Required metrics

- Migration progress: rows scanned, rows updated, checkpoint.
- Backfill throughput and ETA.
- Failed/retried batches.
- Read fallback rate.
- Dual-write mismatch rate.
- Null/missing values and invariant violations.
- DB lock waits, deadlocks, replication lag.
- App errors/latency by version.
- Worker/consumer versions and queue lag.
- Contract dependency scans or query usage if available.

### 17.2. Dashboards and alerts

Tag logs/metrics with migration ID, release ID, app version, and schema version. Alert when backfill stalls, mismatches spike, lag breaches thresholds, locks linger, or old apps still query columns slated for contraction. A single aggregate dashboard is insufficient if it does not distinguish old vs. new.

## 18. Example: replacing `full_name` with `given_name` and `family_name`

Currently, the `customers` table has `full_name`. App v1 only reads/writes `full_name`. A new requirement needs split names for search and personalization.

### 18.1. Expand

Add nullable `given_name` and `family_name`. Do not drop `full_name`. Verify DDL and index plans.

### 18.2. Deploy transition version

v2 can read the new structure if populated; otherwise it falls back to `full_name`. During transition, the write path is explicitly defined so data does not diverge. You can dual-write within a transaction or use a single write source with reliable synchronization.

### 18.3. Backfill

Convert `full_name` into two fields per business rules. Human names vary in components, diacritics, whitespace, and ordering; never assume splitting on spaces is always accurate. Records that cannot be parsed automatically must be flagged for separate handling.

Run checkpointed batches with conditional updates to avoid overwriting fresh user changes. Reconcile record counts, nulls, sample records, and edge cases.

### 18.4. Switch

Once backfill passes and the transition version is running, switch the read path to `given_name`/`family_name`. Monitor fallbacks and mismatches. Stop writing `full_name` once all writers have migrated.

### 18.5. Contract

After the rollback window, verify no app, report, or export job still reads `full_name`. Contract via a separate migration to drop `full_name`. If displaying full names is still needed, generate a derived value in the application or an appropriate view rather than keeping legacy columns indefinitely.

## 19. Practice exercise: coordinating EMC with Rolling Update and Canary

An `orders` service currently stores `amount_cents` as an integer. The new release wants `amount_decimal` and `currency_code`. There are API v1, API v2, queue workers, and reporting jobs. Rolling Update can run v1/v2 together; Canary starts at 5%. Workers can process older messages for up to 24 hours.

Design:

1. Compatibility matrix for API v1, v2, old/new workers, and schemas.
2. Expand changes needed before deployment.
3. Conversion rules from `amount_cents` to `amount_decimal`.
4. Handling `currency_code` and records with unknown currencies.
5. Backfill batching, checkpoints, retries, and concurrency.
6. Handling older messages still sitting in queues.
7. Read/write switches and metrics to observe.
8. Conditions for rolling the app back to v1.
9. Timing for contracting `amount_cents`.
10. Plan if data mismatches appear after Canary writes data.

### Reference solution approach

Expand by adding `amount_decimal` and `currency_code` so v1 keeps working. Do not drop `amount_cents`. v2 must understand both old and new representations within the compatibility window. Define units and rounding rules by domain contract; never merely cast integers to decimals if semantics can differ. Records missing currencies must follow an authoritative business source rather than arbitrary defaults.

Run an idempotent backfill by primary key with checkpoints, rate limits, and conditional updates to avoid overwriting new transactions. New workers must handle older messages; messages need version/schema identifiers or compatibility decoders. Retain old workers until queue retention and maximum processing age have elapsed.

Canary at 5% must monitor mismatches, null currencies, rounding, duplicate/lost orders, query latency, and business reconciliation. Switch writers only after v2 is compatible, data is verified, and stable v1 can still read it. Rollback to v1 is safe only if v1 can read every record written by v2; otherwise roll forward or deploy a compatibility adapter.

Contract `amount_cents` only when zero API/worker/reporting consumers use it, old queues are drained or handled by new decoders, the rollback window has closed, and reconciliation passes. If mismatches occur, pause Canary, stop altering representations, identify the authoritative data source, repair via forward migration/reconciliation, and never drop the old column.

## 20. Checklist and operational principles

### Before Expand

- [ ] Schema/app/worker compatibility matrix exists.
- [ ] All producers, consumers, jobs, and reporting dependencies are identified.
- [ ] DDL is reviewed for locks, duration, and engine-specific behavior.
- [ ] Backup/PITR and recovery plans are in place.
- [ ] Migration identity holds minimum required privileges.

### Before Migrate

- [ ] Backfill is idempotent with checkpoints and retry policy.
- [ ] Concurrent write handling is defined.
- [ ] Batch sizes and throttling are tested.
- [ ] Verification checks counts, nulls, checksums, and business invariants.
- [ ] Pause/resume and failure recovery runbooks exist.

### Before Switch

- [ ] Old/new apps operate together on the expanded schema.
- [ ] Backfill and reconciliation pass.
- [ ] Read fallbacks and dual-write mismatches are within thresholds.
- [ ] Workers and legacy queue messages are compatible.
- [ ] App rollback has been tested against current data.

### Before Contract

- [ ] Zero readers/writers/consumers use legacy structures.
- [ ] Periodic jobs and reporting have migrated.
- [ ] Queue retention and delayed event windows have elapsed.
- [ ] Rollback window is closed and approval granted.
- [ ] Contraction migration has monitoring and recovery plans.

### Operational principles

Coordinate deployment with Expand-Migrate-Contract by keeping schemas and data compatible throughout any period where multiple application versions can coexist. Expand first, deploy code understanding both old and new structures, migrate with checkpoints and verification, switch behind gates, and contract only after old consumers vanish and rollback windows close.

Rolling Update, Canary, and Blue-Green all create compatibility windows; Recreate can shorten overlap yet still requires rollback-safe schemas. Migrations need dedicated owners, identities, locks, timeouts, throttling, and observability. Application rollback does not automatically revert data. When data has moved to a new representation, rolling forward or applying a compatibility adapter is often safer than forcing schemas backward.

Never combine Expand and Contract into a single compatibility-breaking migration. Split changes into observable, stoppable, resumable, and verifiable steps. Delete legacy structures only when evidence confirms no app, worker, job, event consumer, or rollback target depends on them.
