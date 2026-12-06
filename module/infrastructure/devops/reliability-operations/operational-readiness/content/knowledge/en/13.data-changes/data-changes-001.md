# Assessing the Risks of Schema Changes and Data Migrations

A schema change or data migration can affect every running application instance, every query, and every service reading from or writing to the same data source. A DDL statement can hold a lock for a long time, increase replication lag, or cause requests to time out. A backfill job can saturate I/O, create duplicate data, or overwrite newer updates. A seemingly simple data type change can prevent an older application version from reading the new data.

Therefore, before bringing a data change into production, the team needs to evaluate **compatibility**, **execution impact**, **data correctness**, **recoverability**, and **observability**. The goal is to know who the change affects, what failures it can cause, how to roll it out incrementally, and what evidence proves the data remains correct after the transition.

## 1. Distinguishing Schema Changes from Data Migrations

A **schema change** alters the structure or rules of data: adding/dropping columns, changing types, adding indexes, constraints, tables, partitions, or relationships. A **data migration** transforms existing values or records into a new format, structure, or set of rules.

These two types of changes often go together but carry different risks:

| Change Type | Examples | Primary Risks |
|---|---|---|
| Additive schema change | Adding a nullable column, a new table, or a new index | Older applications may fail to handle the new schema; DDL may acquire locks or generate I/O load |
| Alter schema | Changing data types, increasing/decreasing length, changing nullability | Data rewrite, locks, truncation/rounding, compatibility errors |
| Destructive schema change | Dropping a column/table, removing an index, narrowing a value domain | Legacy code or consumers still depend on it; difficult to roll back after data loss |
| Data backfill | Populating new values for legacy records | Heavy load, race conditions, overwriting newer data, repeated job runs |
| Data transformation | Normalizing formats, converting units, splitting/merging fields | Incorrect business logic, loss of precision or information |
| Data movement | Moving tables, partitions, databases, or storage | Divergence between source and target, downtime, replication lag, and cutover failures |

A single change can span multiple categories. For example, splitting `full_name` into `given_name` and `family_name` involves adding columns, backfilling, updating read/write code, validating data, and only then dropping the old column. This entire effort should not be treated as a single indivisible migration.

## 2. Starting from Purpose and Impact Scope

Before writing a migration, identify why the change is needed and which components depend on the current structure.

### Identifying the Data Scope

- Databases, schemas, tables, partitions, columns, indexes, and constraints affected.
- Record count, data size, growth rate, and value distribution.
- Proportions of NULL, duplicate, malformed, or out-of-domain values under the new rules.
- Primary/foreign key relationships and referential data.
- Running transactions, triggers, stored procedures, views, and scheduled jobs.
- Backups, replication, CDC, data warehouses, search indexes, and reporting systems.

Do not search only within a single service repository. Data may be read by batch jobs, dashboards, ETL pipelines, ad hoc queries, consumers, partners, or legacy applications. You need to identify the owner of each consumer and how to contact them when a change affects them.

### Building a Schema Dependency Map

For each table or field being changed, record the producers, readers, writers, consumers, data flows, and deployed application versions. Identify whether any writers bypass the main service. An application may have stopped using an old column, while a nightly report or reconciliation job still reads it.

### Assessing Criticality

Evaluate the impact if the change fails:

- Could it lose or corrupt transactional data?
- Does it affect payments, balances, orders, access permissions, or regulatory/legal data?
- Does it halt writes for the entire service or only a secondary feature?
- Can it be recovered from backup/PITR, and does that meet the RPO?
- Can it be redeployed or rolled forward without downtime?
- Is the blast radius limited to a single tenant, a single table, or multiple services?

The level of control and approval should be based on criticality, reversibility, and the organization's change policy.

## 3. Classifying Risk by the Nature of the Change

### Additive Changes

Adding a nullable column, table, or index is generally more compatible than a destructive change, yet still requires checking:

- Does legacy code use `SELECT *`, positional mapping, or ORM mappings sensitive to column order?
- Does adding a column with a default cause the database to rewrite the table in the target engine version?
- Does creating the index hold locks or significantly increase I/O?
- Does the new schema exceed row size, index size, or storage limits?
- Will consumers reject a new field in payloads or event schemas?

### Data Type or Nullability Changes

Changing a data type can cause precision loss, alter comparison semantics, or require a table rewrite. Narrowing a `VARCHAR`, converting decimals to integers, or changing timestamps/timezones requires surveying existing data first. Adding `NOT NULL` requires verifying that all existing records and all writers during the rollout window provide valid values.

### Destructive Changes

Dropping old columns, tables, indexes, or enum values is a high-risk change because it can immediately break older code or eliminate recoverability. Perform it only after proving no readers/writers remain, having an appropriate backup, and completing the planned observation period.

### Large-Scale Data Changes

Backfilling or transforming millions of records can cause sustained load, lock contention, replication lag, increased log volume, and impact on production queries. Evaluate processing throughput, batch size, concurrency, runtime, pause/resume capability, and I/O limits.

## 4. Checking Compatibility Across Application Versions

In continuous deployment, not all instances are updated simultaneously. For a period of time, old and new versions may read from and write to the database concurrently. The schema must support that transition period.

### Backward Compatibility

The new application version continues to work with the old schema or old data during the transition window. This allows rolling out new code before all data migrations finish.

### Forward Compatibility

The old application version continues to work when the schema or data already includes new extensions. This is useful when the schema is expanded first while some old instances are still running.

Both concepts depend on how the application queries and maps data. For example, adding a column is usually compatible with old code that uses explicit column lists, but can break a mapper that assumes a fixed column count or a consumer that rejects unknown fields.

### Compatibility at the API and Event Layers

Database changes often propagate to API payloads and events. Consider:

- Does adding an optional/defaulted or nullable field affect old consumers?
- Are any consumers still using a field being renamed or removed?
- Will changing an enum prevent old clients from parsing new values?
- Does changing units, date/time formats, or semantics break contracts?
- Do schema registries or contract tests catch incompatibilities?

Do not inspect only the database schema. Inspect every contract derived from that data.

## 5. Using the Expand-and-Contract Strategy

Expand-and-contract breaks a large change into smaller steps, allowing old and new code to coexist during the transition period. This strategy is generally appropriate when changing data structures without service downtime.

Example: replacing `customer_name` with two fields, `first_name` and `last_name`:

### Phase 1: Expand

1. Add `first_name` and `last_name` as nullable or in an appropriately compatible state.
2. Keep the legacy `customer_name` column.
3. Deploy new code that can read the new data and fall back to the old field when needed.
4. Ensure old code still operates against the expanded schema.

### Phase 2: Dual-Write or Writer Transition

1. Update writers to populate the new fields and maintain the old field during the transition window if needed.
2. Define write ordering and error handling when one of the two write paths fails.
3. Track the proportion of records with both fields populated and detect divergence between them.
4. Do not assume two independent writes are atomic; prefer a shared transaction or a recoverable synchronization mechanism.

Dual-write can leave only one side updated if the process fails mid-flight. You need an authoritative source, idempotent retry mechanisms, reconciliation, and conflict-resolution rules. Whenever possible, use a single writer or a single transaction to avoid having two data sources act as the source of truth at the same time.

### Phase 3: Backfill

1. Convert legacy records to the new fields in batches.
2. Use checkpoints to resume from the last completed position.
3. Only update records not yet handled by the new writer, or use a version condition to avoid overwriting newer data.
4. Monitor progress, errors, lag, and resources.
5. Reconcile the new data against the source data.

### Phase 4: Switch Reads

1. Shift readers to the new fields gradually by group or canary.
2. Compare old and new read results within safe bounds if needed.
3. Monitor errors, null rates, mismatches, and business behavior.
4. Keep fallback active for the defined observation period.

### Phase 5: Contract

1. Confirm that no code, job, consumer, or report still reads or writes the old field.
2. Stop dual-writing and remove fallback logic once exit conditions are met.
3. Drop the old field in a separate, approved change.
4. Monitor after the DDL and retain a data recovery plan if still required.

Do not combine expand and contract into a single release if doing so makes application rollback incompatible with the schema. Schema contraction should usually occur only after the new version has stabilized and all consumers have migrated.

## 6. Evaluating DDL Risks, Locks, and Execution Time

DDL statements may require metadata locks, table locks, or data rewrites. Exact behavior depends on the database engine, version, table type, data size, and specific statement.

Before running DDL, determine:

- What lock type is acquired and how it impacts `SELECT`/`INSERT`/`UPDATE`/`DELETE`.
- Whether a full table scan or table rewrite is required.
- Expected execution duration on production-like data sizes.
- Temporary space, transaction log/WAL, and I/O required.
- Impact on replicas, CDC, backups, and running read jobs.
- How to cancel or stop the statement and the consequences of mid-execution cancellation.
- Whether it can run online/concurrently or per partition.

### Online DDL Does Not Mean Zero Risk

Some database engines support online or concurrent operations, such as creating indexes concurrently in PostgreSQL or online DDL modes in certain MySQL versions. However, each option has its own limitations: it may still acquire brief locks at the start/end, generate heavy I/O, wait on long transactions, or fail under concurrent modifications. Check documentation for the exact engine version and test on representative data.

### Locks and Long Transactions

A migration running inside a long transaction can hold locks, delay vacuum/cleanup, or cause WAL/undo growth. If a migration waits for a lock, new requests may queue behind it and cause an outage even if the statement has done little actual work. Set appropriate lock timeouts, statement timeouts, or time-limiting mechanisms; monitor blocking sessions and assign someone authorized to stop the run when thresholds are exceeded.

### Indexes and Constraints

Building an index on a large table can consume CPU, I/O, and storage and impact write performance. Adding a constraint can require a full table scan. If the engine supports creating a constraint in an unvalidated state and validating it separately, you can split the steps to reduce locking; understand the intermediate state and ensure the application does not rely on a constraint that is not yet fully enforced.

## 7. Planning Backfills and Data Transformations

A backfill should be designed as a bounded production workload, not a one-off script that you run and hope finishes.

### Batching and Checkpointing

- Partition work by a stable key, range, or partition so each batch has a clear scope.
- Make batch size and concurrency configurable.
- Persist a checkpoint after each committed batch.
- Design the job to be idempotent so re-runs do not create duplicates or corrupt results.
- Support pause, resume, and rate limiting when production is busy.
- Avoid offset pagination on large, mutating datasets where it can skip or duplicate rows; use keyset/range pagination over a stable key where appropriate.

### Preventing Overwrites of Newer Updates

Suppose a backfill reads a record at 10:00, a new writer updates that record at 10:01, and the backfill writes its stale result at 10:02. The newer data can be overwritten. Safeguards include:

- Updating only when the target column is still NULL or does not yet have a newer version.
- Using `updated_at`, a row version, or compare-and-set to detect whether the record changed since it was read.
- Running the backfill against a snapshot/sequence with a watermark and processing changes occurring after the watermark.
- Designating a single authoritative writer and avoiding uncoordinated dual-writes.

Update conditions must reflect actual semantics. Relying solely on timestamps may be insufficient if clocks skew or timestamps are not updated consistently.

### Estimating Throughput and Impact

Estimate record counts, sizes, processing rate, and completion time. If 50 million records remain and the safe throughput is 5,000 records/second, the theoretical time is about 10,000 seconds, excluding retries, throttling, index maintenance, and cool-down intervals. Use benchmark measurements to tune parameters rather than relying on peak speed in a small environment.

Monitor:

- Rows scanned, rows updated, rows skipped, and rows failed.
- Batch duration, retry count, checkpoint, and estimated time remaining.
- CPU, memory, IOPS, lock waits, connection pools, and transaction logs/WAL.
- Replication lag, CDC lag, query latency, and application error rates.
- Rates of NULLs, mismatches, duplicates, and out-of-domain values after conversion.

## 8. Verifying Data Quality Before and After Migration

Do not run a migration solely on the assumption that legacy data is clean. Before transforming, profile distributions and anomalies.

### Preflight Checks

- Count total records and records in each state.
- Count NULLs, empty strings, duplicates, out-of-domain values, and orphan records.
- Identify min/max values, string lengths, precision, and formats.
- Check foreign keys, unique keys, and business invariants.
- Estimate records requiring transformation and unmappable cases.
- Sample and manually inspect edge cases.

### Post-Migration Validation

- Count records converted, skipped, and failed; explain every discrepancy.
- Compare pre/post control totals such as total amounts, counts, balances, or event counts.
- Verify uniqueness, foreign keys, nullability, and the new value domain.
- Cross-check sample records by identifier and verify the mapping.
- Check integrity between source/target tables and downstream systems.
- Run business queries and smoke tests through the application.
- Monitor constraint errors, query latency, replication lag, and SLIs after cutover.

Matching total row counts does not prove the content is right. Two records could be swapped, values rounded, or statuses wrong while the totals still match. Validate by identifier, invariants, and appropriate control totals.

### Handling Unconvertible Records

Do not silently skip or assign defaults to invalid records. Identify error categories, the source of truth, impact, and remediation: fix the data, route to quarantine, ask the business owner for a decision, or halt the migration. Maintain a controlled list of excluded records while ensuring no sensitive data is exposed.

## 9. Rollback, Roll-Forward, and Recovery Limits

Rolling back a schema or data change is not as simple as reverting a code commit. Once new data has been written, a migration may be irreversible if legacy information was dropped, rounded, or transformed lossily.

### When Rollback Is Feasible

- The old schema still exists and remains compatible with the old application.
- Original data is preserved or can be reconstructed accurately.
- New writers have not created states that old code cannot understand.
- The migration has a down script tested on representative data.
- Suitable backups/PITR exist and recovery time meets targets.

### When Roll-Forward Is Safer

If columns have been dropped, semantics changed, or new data written that cannot be cleanly reversed, fixing via a subsequent migration may be necessary. For example, after converting currency from floating point to decimal, if old values were rounded, a rollback cannot restore the original precision. Or once new transactions occur under the new schema, old code may misinterpret the state.

### Do Not Run Down Migrations by Default

Before executing a rollback, determine:

- Will newer data or post-migration updates be lost?
- Can the down script execute safely against the current data state?
- Are there side effects in systems outside the database?
- How must replicas, CDC, caches, search indexes, and event consumers be resynchronized?
- Do writers or traffic need to be paused during recovery?
- Can the post-rollback state be validated and reconciled?

For critical data changes, recovery may mean restoring into a staging environment, extracting valid data, and merging through a controlled process rather than overwriting all of production via a full restore.

## 10. Deploying Migrations in a Safe Release

A deployment plan must coordinate schema, code, backfill, and traffic. Exact sequencing depends on the change, though the following pattern can be used:

```mermaid
flowchart TD
    A[Assess scope and consumers] --> B[Run data and compatibility preflight]
    B --> C[Verify backups and recovery]
    C --> D[Expand schema]
    D --> E[Deploy compatible code]
    E --> F[Switch writers / controlled dual-write]
    F --> G[Backfill in batches]
    G --> H[Validate and reconcile]
    H --> I[Switch reads via canary]
    I --> J[Observe and confirm stability]
    J --> K[Contract in a separate release]
    H --> L{Mismatch or degraded SLIs?}
    I --> L
    L -->|Yes| M[Halt rollout, assess rollback/roll-forward]
    M --> N[Recover and verify]
    L -->|No| J
```

### Before Deployment

- Confirm data owners, consumers, scope, and change window.
- Run preflight checks and record baselines.
- Test the migration on data with production-like size and distribution.
- Verify backups/PITR and restore capability against requirements.
- Review locks, runtime, resource impact, and stop conditions.
- Prepare dashboards, alerts, runbooks, and on-call coverage.

### During Deployment

- Execute DDL in the planned order and observe locks/blocking.
- Deploy code following the compatibility strategy.
- Run backfill with batching, checkpointing, and throttling.
- Monitor replication/CDC lag, query latency, error rates, and data mismatches.
- Stop if defined thresholds are breached; do not push forward merely to hit a schedule.

### After Deployment

- Run full-scope validation and reconciliation.
- Confirm readers, writers, and consumers have transitioned to the new schema.
- Monitor throughout the agreed stabilization period.
- Contract only after old dependencies are gone and approval is obtained.
- Record migration version, outcomes, findings, and closure evidence.

## 11. Controlling Impact on Replication, Backups, and Operations

Migrations can increase WAL/binlog/transaction logs, causing replicas or CDC consumers to lag. A backfill job updating too many rows can cause replication queues to pile up, increase storage usage, and cause read replicas to serve stale data.

Before and during migration, monitor:

- Replication lag by time and by bytes/transactions where available.
- CDC connector lag, offsets, and ability to catch up after backfill ends.
- Transaction log/WAL/binlog volume, retention, and disk space.
- Backup duration and ability to finish backups within operational windows.
- Application query latency and lock waits.
- Delayed vacuum, compaction, index builds, or maintenance tasks.
- Temporary space and added storage after adding columns/indexes.

If replica lag exceeds thresholds, reduce batch size/concurrency or pause the backfill. Do not conclude everything is safe simply because the primary database looks healthy; consumers may read from replicas and encounter stale data.

## 12. Observing Migrations and Setting Stop Conditions

Migrations need dedicated telemetry so operators know progress and impact. At a minimum, track:

- Migration ID, version, start/end times, and per-step status.
- Rows scanned/updated/skipped/failed and current checkpoint.
- Batch duration, throughput, retries, and estimated completion time.
- Lock waits, blocking sessions, deadlocks, and statement duration.
- CPU, memory, I/O, storage, transaction logs, and connection pools.
- Replication/CDC lag, query latency, error rates, and business SLIs.
- Data validation mismatches, constraint violations, and quarantined record counts.

Stop conditions can include:

- Locks exceeding allowed duration or impacting production requests.
- Replication/CDC lag breaching thresholds or failing to catch up.
- Error rates, latency, or availability breaching SLO thresholds.
- Abnormally rising batch failures or data mismatches.
- Disk or log space approaching safety limits.
- Detection of broken mappings or unexpected data loss.

Stop conditions must map to specific actions: pause the job, stop DDL, throttle rate, switch to read-only, roll back, or trigger the incident process. Define who has authority to stop and who decides whether to resume.

## 13. Example: Restructuring Customer Addresses

An application stores the entire address in an `address_text` field. The team wants to move to `street`, `ward`, `city`, and `postal_code` to support search and reporting.

The assessment finds 40 million records, many old addresses lacking postal codes, and several reporting systems reading `address_text` directly. The change is split into steps:

1. Add the new columns as nullable; keep `address_text`.
2. Deploy read code with fallback, and writer code that populates both the new fields and the old field in a single transaction according to agreed rules.
3. Run the backfill by key range, bounding batches to keep query latency and replication lag within thresholds.
4. Reconcile parsed records and route entries that cannot be split accurately to quarantine for a data owner decision.
5. Shift a portion of readers to the new structure, compare results, and monitor errors.
6. Confirm reports, ETL jobs, and consumers have migrated; stop reading the legacy field.
7. Drop `address_text` only in a separate release after an observation period and formal approval.

During backfill, the team detects some records being updated concurrently. The job uses a version condition so it never overwrites newer data. After completion, the team verifies parse success rate, quarantine count, completeness of the new fields, query plans, and replication lag. When records cannot be mapped accurately, they preserve the original information and record business decisions instead of guessing.

This example shows that a migration is not just a statement to add columns; it encompasses code compatibility, data transformation, consumers, verification, and timing the removal of legacy structures.

## 14. Evidence Needed in an Operational Readiness Review

In an ORR, the team must present the plan and risk-control results for schema and data changes.

| Evidence Area | Contents | Review Question |
|---|---|---|
| Change scope | Migration ID, schema diff, tables/columns, owners, and consumers | Have all places using the old schema been identified? |
| Data inventory | Row counts, sizes, nulls/duplicates/orphans, and data distribution | Do we understand current data quality and scale? |
| Compatibility | Contract tests, code versions, readers/writers, and rollout order | Do old and new code work together during the transition window? |
| DDL assessment | Locks, rewrites, online mode, duration, and resource usage | Is there a risk of blocking requests or exhausting storage? |
| Backfill plan | Batching, checkpointing, idempotency, throttling, and resume | Can the job stop and restart without corrupting data? |
| Data validation | Invariants, control totals, mismatches, and reconciliation | Can we prove the data is accurate after transformation? |
| Recovery plan | Backups/PITR, rollback/roll-forward, and limits | Can we recover if the migration fails mid-flight? |
| Operations | Dashboards, alerts, stop conditions, owners, and runbooks | Who monitors the run and decides whether to stop or continue? |
| Completion evidence | Migration status, consumer cutover, and contract approval | Is there sufficient evidence before dropping legacy structures? |

Evidence should include schema diffs, migration scripts/versions, preflight reports, tests on representative data, query plans, lock tests, backfill run logs, checkpoints, validation/reconciliation reports, backup/restore evidence, dashboards, and approval records. Explicitly note the database engine/version, environment, data size, timestamps, and test limitations.

### Pre-Go-Live Review Questions

- Does the change maintain backward/forward compatibility throughout the rollout window?
- Do any readers, writers, jobs, or consumers still depend on the old schema?
- Will DDL trigger table rewrites, locks, or transaction log growth severe enough to impact production?
- Is the backfill idempotent, checkpointed, pausable/resumable, and protected against overwriting newer updates?
- Has legacy data been profiled, and do unconvertible cases have an owner?
- Are backups/PITR and recovery procedures verified for the affected data scope?
- Are replication/CDC lag, query latency, and capacity monitored?
- Are stop conditions, rollback/roll-forward paths, and decision authorities clear?
- Are post-migration validation and evidence requirements defined before contracting?

## 15. Common Pitfalls

- **Assuming adding a column is always safe:** mappers, `SELECT *`, schema contracts, or defaults can break older code.
- **Assuming online DDL means no locks:** many operations still require brief locks, heavy I/O, or waiting on transactions.
- **Assuming running a large migration in a single transaction is safe:** long transactions hold locks and grow logs, causing wide blast radius.
- **Assuming backfills only need to run once:** jobs can crash, be paused, or need re-runs; checkpointing and idempotency are mandatory.
- **Assuming dual-write automatically stays synchronized:** one side may succeed while the other fails.
- **Assuming equal row counts mean correct data:** content may be wrong, swapped, or rounded.
- **Assuming rolling back code is enough:** changed schemas and data may be incompatible with older code.
- **Dropping columns right after deploying new code:** legacy jobs, reports, or consumers may still use them.
- **Contracting as soon as the migration finishes:** all readers/writers must be verified and an observation period completed.
- **Skipping backups because the migration has a down script:** down scripts can lose data or fail to reverse transformations.
- **Ignoring replicas:** lag can cause downstream systems to read stale data or breach freshness SLOs.
- **Skipping failed records to let a job finish:** this can hide data loss; quarantine, ownership, and explicit decisions are needed.

## 16. Schema Change and Data Migration Assessment Checklist

1. Have purpose, owners, table/column scope, and affected consumers been identified?
2. Have scale, quality, and anomalies of existing data been profiled?
3. Is the change additive, altering, or destructive; is it compatible with all code versions during rollout?
4. Is there an expand-and-contract plan with a separate contract timing?
5. Has DDL been assessed for locks, rewrites, index builds, transaction logs, and duration?
6. Does the backfill include batching, checkpointing, idempotency, pause/resume, and protection against overwriting newer updates?
7. Does dual-write or writer transition define an authoritative source, partial-failure handling, and reconciliation?
8. Are preflight checks, post-migration validation, invariants, and control totals in place?
9. Have backups/PITR, rollback/roll-forward paths, and data loss limits been confirmed?
10. Are dashboards/alerts configured for replication lag, CDC, query latency, storage, and SLIs?
11. Are stop conditions, owners, runbooks, and decision authorities defined when thresholds are breached?
12. Is there evidence that legacy contracts will only be removed after all consumers have transitioned?
13. Do findings and residual risks have appropriate owners, deadlines, and risk acceptors?

Assessing the risks of schema changes and data migrations enables the team to see impacts across databases, applications, consumers, and operations. When compatibility is ensured across phases, DDL and backfills are bounded, data is reconciled, and recovery procedures are tested, ORR has a solid basis to decide whether the change can be safely deployed to production.
