# Testing Migrations and Backfills with Representative-Size Data

## 1. Why Test Migrations and Backfills at Near-Production Scale?

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, learners compare Recreate, Rolling Update, Blue-Green, and Canary across downtime, resources, and risk; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or the cloud.

Migrations modify database structure or storage rules. Backfills read existing records and compute, normalize, or populate new values matching the new schema. Both can directly impact service availability, data correctness, and rollback safety.

A migration succeeding on a few thousand rows does not prove safety on hundreds of millions of rows. As scale grows, problems emerge that small datasets never reveal:

- Execution time increases due to row counts, indexes, and relationships.
- Long-held locks cause production requests to queue or time out.
- Huge transactions generate heavy WAL/redo logs, replication lag, and storage pressure.
- Backfills compete for CPU, I/O, and connections against live workloads.
- Skewed data, large tenants, or hot keys make certain batches vastly slower.
- Nulls, duplicates, legacy values, and anomalies break transformation logic.
- Interrupted jobs leave partial update states behind.
- Non-idempotent retries overwrite fresh writes or trigger duplicate side effects.
- Replicas, caches, search indexes, and event consumers fall behind source data.

Testing with representative size and distribution uncovers these issues before production feels the impact. The goal is not merely proving a migration completes, but measuring duration, resource consumption, workload impact, resumability, and post-run correctness.

After this lesson, learners can:

1. Construct test datasets representative of production volume and distribution.
2. Choose safe data generation, masking, or synthesis approaches.
3. Build production-equivalent test environments.
4. Distinguish schema migrations, data migrations, and backfills.
5. Design expand-contract patterns so old and new versions coexist.
6. Run backfills in bounded batches with checkpoints and idempotency.
7. Measure duration, locks, I/O, WAL, replication lag, and request impact.
8. Verify correctness using counts, aggregates, checksums, and reconciliation.
9. Rehearse pause, resume, retries, failures, and rollbacks.
10. Make go/no-go decisions grounded in evidence and RTO.

## 2. Distinguishing Schema Migration, Data Migration, and Backfill

These three concepts are related but not synonymous.

| Change Type | Objective | Example | Primary Risk |
|---|---|---|---|
| Schema migration | Alter database structure | Add column, index, constraint, or table | Locks, table rewrites, DDL duration |
| Data migration | Move data into a new structure or semantics | Migrate legacy table to new table, remap status codes | Wrong mapping, data loss, consistency |
| Backfill | Compute and populate new values for existing records | Populate `normalized_status` for historical orders | Heavy load, batch failures, overwriting fresh updates |

A single release may require all three. For example:

1. Add a new column to store normalized status.
2. Update the application to dual-write both old and new fields.
3. Backfill historical records in batches.
4. Verify new data.
5. Switch read paths to the new field.
6. Drop the old field in a separate release once the rollback window closes.

Never bundle the entire process into one giant migration statement if doing so creates massive transactions, prolonged locks, or non-resumable runs.

## 3. In What Dimensions Must Representative Data Match Production?

### 3.1. Overall Size

The dataset must reflect expected operational scale:

- Row counts per table.
- Average and p95 row sizes.
- Index counts and index sizes.
- Partition counts.
- Foreign keys and inter-table relationships.
- Tenant or customer counts.
- Ratio of recent vs. historical records.
- Total database footprint and growth rate.

A table of 10 million narrow rows with two indexes does not represent 10 million rows containing large JSON blobs, six indexes, and multiple foreign keys.

### 3.2. Data Distribution

Matching row counts alone is not enough. Model distributions:

- Ratios of NULLs, empty strings, and default values.
- Distributions across enum/status values.
- Skew across tenants.
- Rates of duplicates or near-duplicates.
- Boundary values and legacy data.
- Old/new timestamps and timezones.
- Short, average, and very large payloads.
- Missing relationships or deep hierarchies.
- Ratio of archived/deleted/soft-deleted records.

For instance, if one production tenant holds 45% of all orders, evenly splitting test data across 1,000 tenants misses hot partitions or hot index pages that occur in production.

### 3.3. Temporal Distribution and Write Patterns

Backfills usually run while applications keep writing data. Reflect:

- Insert/update/delete rates for live traffic.
- Update frequency on older records.
- Concurrent transaction counts.
- Hourly burst patterns.
- Overlapping batch jobs.
- Retention and archival policies.
- Downstream event streams triggered by data updates.

Testing a backfill only on an idle database misses race conditions against live writes.

### 3.4. Indexes, Constraints, and Physical Layout

Migrations can be dominated by physical layout:

- B-tree or specialized index types.
- Partial and composite indexes.
- Foreign keys and unique constraints.
- Partitioning schemes.
- Table bloat/dead tuples.
- Fragmentation or clustering.
- Compression.
- Replication topology.

Never strip indexes in test data just to make a migration run fast if production carries those indexes and needs them for live queries.

### 3.5. Anomalous and Legacy Data

Include:

- Status values absent from new enums.
- Malformed timestamps or missing timezones.
- Text containing unexpected characters.
- Decimals exceeding precision.
- Orphan records.
- Duplicate IDs from legacy imports.
- Data encrypted in legacy formats.
- Rows with unusually large payloads.

Migrations need explicit handling rules: transform, quarantine, flag for review, or halt. Never silently coerce unknown values to a default if that hides data corruption.

## 4. Generating Test Data Safely

### 4.1. Synthetic Data

Synthetic data is generated fresh matching target schemas and distributions. Advantages:

- Contains no real personal data.
- Allows tuning volume, skew, and edge cases.
- Reproducible via fixed seeds.
- Easy to inject controlled error states.
- Partitionable by tenant, region, and time.

Its limitation is that synthetic data may miss subtle real-world historical quirks. Document clearly which properties are modeled and which are omitted.

### 4.2. Masked Production Snapshots

Production snapshots mirror true distributions and physical layouts more closely, but require:

- Formal access approval.
- Masking or tokenizing personal information.
- Stripping credentials, tokens, secrets, and sensitive data.
- Preserving referential integrity post-masking.
- Checking logs, backups, and exports for leaked data.
- Restricting access and retention.
- Deleting snapshots per policy when no longer needed.

Masking must preserve properties relevant to testing. For example, replace emails with random strings of matching length, uniqueness, and tenant distribution if those traits affect indexes or query plans.

### 4.3. Preserving Referential Integrity

When rewriting IDs or foreign keys, apply consistent mappings across all related tables. Otherwise, foreign keys and join cardinalities diverge from production.

Synthetic data must preserve:

- Cardinalities.
- One-to-many/many-to-many ratios.
- Legacy orphan ratios if production tolerates accepted orphans.
- Tenant ownership.
- Parent/child distributions.
- Key uniqueness.

### 4.4. Reproducible Data Generation

Archive dataset metadata:

- Dataset ID and seed.
- Creation timestamp.
- Generator version.
- Row counts per table.
- Primary distributions.
- Index/partition layouts.
- Masking version.
- Snapshot or fixture reference.
- Intentional differences from production.

Never store sensitive data inside release records; store only metadata and references to secure storage.

## 5. Representativeness Levels and Scaling Strategy

### 5.1. Testing Tiers

| Tier | Data Volume | Objective |
|---|---|---|
| Unit/logic | Handful of edge-case rows | Verify mapping and semantics |
| Component | Thousands to hundreds of thousands of rows | Verify transactions, retries, idempotency |
| Scale rehearsal | Substantial fraction of production | Measure throughput, locks, I/O, and batch behavior |
| Full-size rehearsal | Near-production or masked snapshot | Estimate duration and impact at true scale |
| Production canary | Live data within bounded scope | Verify behavior with real traffic and workloads |

Row counts are illustrative. A smaller table with complex indexes may require early scale testing; a huge append-only table without rewrites will behave differently.

### 5.2. Never Extrapolate Linearly by Rote

If backfilling 1 million rows takes 2 minutes, never assume 100 million rows will take 200 minutes. As scale increases:

- Working sets overflow memory caches.
- I/O shifts from memory to disk.
- Larger indexes suffer lower cache hit rates.
- WAL/redo volume grows.
- Replica lag slows progress or forces pauses.
- Vacuum/compaction competes for resources.
- Hot partitions or lock contention emerge.
- Throughput often degrades over time.

Test at multiple scale points and plot the throughput curve rather than extrapolating from a single small run.

### 5.3. Estimating Duration

A rough estimate:

~~~text
estimated_backfill_time =
  rows_remaining / effective_rows_per_second
  + validation_time
  + index_or_constraint_work
  + replication_catchup_time
  + operational_pause_budget
~~~

Measure effective throughput under concurrent workloads and production-like resource limits. If throughput varies across batches, use p50/p95 speeds or conservative scenarios for estimation.

### 5.4. Accounting for Growth Within Rollback Windows

Do not test only today's row count. If the migration deploys months from now, project volume at release time. Testing should cover:

- Current dataset.
- Projected dataset at release.
- Live insert rate during the backfill.
- Growth across the observation window.
- Concurrent retention or archival jobs.

## 6. Production-Equivalent Test Environments

### 6.1. Database Engine and Version

Match engine and version, or document exact differences:

- PostgreSQL/MySQL/SQL Server/Oracle or relevant engine.
- Major/minor version.
- Extensions.
- Collation and timezone.
- Isolation level.
- Replication mode.
- Parameter groups.
- DDL behavior.

A DDL statement may run instantly on one engine/version while triggering a blocking table rewrite on another.

### 6.2. Compute and Storage

Compare:

- CPU and memory.
- Storage class and IOPS.
- Disk throughput.
- Network bandwidth.
- Cache/buffer pool size.
- Disk latency.
- WAL/redo log capacity.
- Replica count and replication topology.

If the test database is far smaller than production, throughput can look artificially high because the entire index fits in memory.

### 6.3. Concurrent Workload

Run representative workloads during migrations/backfills:

- Frequent read queries.
- Inserts/updates/deletes.
- Long-running transactions.
- Batch jobs.
- Event consumers.
- Reporting/analytics queries.
- Backups or replication streams.

The goal is measuring the migration while the database serves live applications—not peak speed on an idle database.

### 6.4. Checking Environment Drift

Document test vs. production configs:

- Database parameters.
- Indexes/constraints.
- Connection pools.
- Network paths.
- Replica topology.
- Migration tool version.
- Batch sizes and concurrency.
- Monitoring queries.

Where test differs from production, note explicit interpretation limits.

## 7. Designing Multi-Version Compatible Migrations

### 7.1. Expand-Contract

Expand-contract splits breaking changes across multiple releases:

1. **Expand:** add new schema elements without breaking old code.
2. **Compatibility release:** new code reads/writes both old and new formats.
3. **Backfill:** convert old data to the new format in batches.
4. **Verify:** validate data correctness and sync.
5. **Switch reads:** point read paths to the new schema.
6. **Stop old writes:** cease writing old fields once all old writers are replaced.
7. **Contract:** drop old schema elements in a separate release after the rollback window closes.

This supports Rolling Updates and Blue-Green deployments since old and new code run simultaneously.

### 7.2. Sequencing Application and Migration Rollouts

A typical sequence:

- Deploy expanded schema.
- Deploy code supporting both old and new schemas.
- Enable dual-write or sync mechanisms.
- Run backfill.
- Validate and reconcile.
- Switch reads to the new field.
- Monitor through the rollback window.
- Stop old writers.
- Contract schema once no old consumers remain.

Exact order depends on compatibility direction. Never deploy code that reads exclusively from the new field before backfill and validation complete.

### 7.3. Dual-Writes and Race Conditions

When applications update records concurrently with a backfill, prevent the backfill from overwriting newer values with stale reads.

Example:

- A request updates status from `PENDING` to `SHIPPED`.
- Dual-write updates both old and new columns to `SHIPPED`.
- Backfill had read the earlier `PENDING` value and writes it to the new column.
- Without guards, the backfill overwrites `SHIPPED` back to `PENDING`.

Solutions include:

- Deploying dual-write before starting backfill.
- Backfilling only rows lacking the new value.
- Using version numbers, timestamps, or optimistic concurrency.
- Updating inside transactions checking that version has not changed.
- Using CDC or change logs to apply concurrent changes during backfill.
- Reconciling post-backfill to catch discrepancies.

### 7.4. Backfill Does Not Replace Change Capture

Backfill processes records existing when scanned. It does not automatically capture changes occurring after the scan cursor passes.

When data mutates continuously, pair backfill with dual-writes, CDC, event logs, or a final reconciliation pass so nothing slips through.

## 8. Testing DDL and Lock Impact

### 8.1. Classifying DDL

DDL operations include:

- Adding nullable columns.
- Adding columns with defaults.
- Changing column data types.
- Adding constraints.
- Creating indexes.
- Renaming or dropping columns.
- Creating tables or partitions.
- Rebuilding indexes.
- Changing primary keys.

Lock behavior and execution time vary heavily by engine and version. Never assume a statement is online based purely on its name or syntax.

### 8.2. Lock Duration and Lock Queues

Even a brief migration lock can cause major disruption if it queues behind a long transaction and blocks subsequent application queries.

Measure:

- Lock wait time.
- Lock hold time.
- Blocked transaction counts.
- p95/p99 query latency.
- Timeouts/deadlocks.
- Lock queues and transaction age.

Configure lock timeouts so migrations fail fast rather than sitting in a lock queue blocking incoming service requests.

### 8.3. Online / Concurrent Index Creation

Many databases support index creation modes reducing write blocking. PostgreSQL example:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_status_v2
ON orders (normalized_status);
~~~

In PostgreSQL, `CREATE INDEX CONCURRENTLY` cannot run inside a standard transaction block. It takes longer and can still fail; inspect index validity and drop invalid indexes before retrying. Exact behavior depends on engine and version.

### 8.4. Testing DDL at Representative Scale

Measure:

- Total DDL duration.
- Lock acquisition and hold times.
- Disk growth.
- CPU/I/O.
- WAL/redo generation.
- Replica lag.
- Query latency during DDL.
- Cancellation and post-cancel recovery.

Do not run heavy DDL concurrently with backfills and index rebuilds without testing resource contention.

## 9. Designing Batched Backfills

### 9.1. Why Avoid Updating an Entire Table in One Transaction?

A monolithic transaction can:

- Hold row locks for long durations.
- Generate massive WAL/redo volume.
- Spike replication lag.
- Cause lengthy rollbacks on failure.
- Impede vacuum/cleanup.
- Exhaust disk space.
- Cause lock contention with live traffic.

Small batches create natural checkpoints and allow pause/resume. Too-small batches add overhead; too-large batches spike locks and I/O. Measure to choose the right size.

### 9.2. Sizing Batches

Start small, measure duration and impact, and ramp up carefully. Record:

- Rows per batch.
- Batch duration.
- Rows per second.
- Lock waits.
- CPU/I/O.
- WAL generation.
- Replica lag.
- Query p95/p99.
- Error/retry counts.

Adjust batch sizes or pause between batches based on thresholds. Never size batches purely by row count without considering row width and index maintenance costs.

### 9.3. Keyset Pagination

For a single sequential worker, use keyset pagination on the primary key instead of large `OFFSET` queries:

~~~sql
SELECT id
FROM orders
WHERE id > :last_id
ORDER BY id
LIMIT :batch_size;
~~~

After each batch succeeds, persist the `last_id` checkpoint. Large `OFFSET` values force the database to scan and discard many rows; keyset pagination performs consistently when ordering keys are stable and indexed.

Decide how to handle new records inserted below the checkpoint or skipped by filters. If records can enter already-scanned ranges, pair with CDC or a reconciliation pass.

### 9.4. Multiple Workers and SKIP LOCKED

On databases supporting row-level lock skipping, split work across workers with `SKIP LOCKED`. Illustrative PostgreSQL example:

~~~sql
WITH batch AS (
  SELECT id
  FROM orders
  WHERE normalized_status IS NULL
    AND old_status IN ('P', 'S', 'C')
  ORDER BY id
  LIMIT 1000
  FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET normalized_status = CASE o.old_status
  WHEN 'P' THEN 'pending'
  WHEN 'S' THEN 'shipped'
  WHEN 'C' THEN 'cancelled'
END
FROM batch
WHERE o.id = batch.id;
~~~

This example targets a specific schema; verify syntax and execution plans on your exact engine and version.

With multiple workers, never advance a single global checkpoint past rows currently locked but unfinished by another worker. Workers can re-scan remaining NULL rows or consume explicitly tracked work queues/partition assignments. `SKIP LOCKED` keeps workers from blocking one another, though you must still monitor straggler rows and isolate poison rows.

### 9.5. Idempotency

An idempotent batch can be re-executed without corrupting state. Techniques:

- Update only rows lacking the new value.
- Guard updates with version or `updated_at` conditions.
- Record migration markers.
- Persist checkpoints only after the transaction commits.
- Use deterministic transformations.
- Avoid emitting uncontrolled external side effects on retries.

Checkpoints must commit atomically with the batch or use reconciliation. Saving a checkpoint before data commits risks skipping rows on resume.

### 9.6. Transaction Per Batch

Each batch needs explicit transaction boundaries:

1. Select candidate rows.
2. Update rows.
3. Verify affected row count and errors.
4. Commit.
5. Persist checkpoint/evidence.
6. Sleep or throttle before the next batch.

If a worker dies after commit but before saving the checkpoint, the next run re-reads the batch safely thanks to idempotency. If checkpoints and data reside in separate stores, design protocols to prevent state divergence.

## 10. Throttling Backfills to Protect Production Workloads

### 10.1. Resource Throttling

Enforce limits on backfills:

- Rows per second.
- Batch size.
- Concurrent workers.
- Inter-batch sleep/interval.
- Maximum database connections.
- Maximum transaction duration.
- CPU/I/O budgets where supported.

The objective is completing within operational windows without breaching live request SLOs.

### 10.2. Adaptive Throttling

Automatically slow down or pause backfills when:

- Query p95/p99 exceeds thresholds.
- Lock waits spike.
- Replica lag breaches limits.
- CPU/I/O nears saturation.
- WAL disk nears capacity.
- Connection pools exhaust.
- Queue age climbs.
- Business error rates rise.

Once metrics recover, ramp speed back up gradually per policy. Never rely on a single metric; low CPU paired with high replica lag still demands pausing.

### 10.3. Capping Concurrency

Adding workers does not scale throughput linearly. Excessive workers contend on locks, index pages, I/O, and connections.

Benchmark throughput across concurrency levels and select the sweet spot preserving application SLO headroom.

### 10.4. Scheduling

Heavy backfills can be scheduled off-peak or partitioned by tenant. Never assume nighttime means zero traffic; use actual telemetry to verify sufficient headroom.

### 10.5. Never Run Backfills Inside Application Startup

Do not embed large backfills in application instance startup hooks. Rolling Updates launch multiple instances simultaneously, causing duplicate runs and database spikes.

Use dedicated migration jobs featuring:

- Single owner/lease or concurrency control.
- Job ID and version.
- Checkpoints.
- Retry/resume.
- Throttling.
- Metrics and alerts.
- Pause/cancel controls.

## 11. Expand-Contract Example for `orders`

Suppose `orders` has `old_status` with values `P`, `S`, `C`. The new version requires `normalized_status` with values `pending`, `shipped`, `cancelled`.

### 11.1. Expand Schema

Add the new nullable column without dropping the old one:

~~~sql
ALTER TABLE orders
ADD COLUMN normalized_status text;
~~~

This DDL is an example. Actual locks and execution times depend on engine, version, table size, and workload. Test first on a representative environment.

### 11.2. Deploy Compatibility Code

The new application version:

- Reads the new field when populated with valid values.
- Falls back to the old field during transition.
- Writes both `old_status` and `normalized_status` within the same transaction or consistency boundary.
- Emits metrics tracking remaining unmigrated rows.
- Retains fallback read logic until backfill and rollout finish.

Ensure all writers, workers, and batch jobs adhere to compatibility rules.

### 11.3. Backfill Historical Data

Backfill in batches targeting only rows missing `normalized_status` whose `old_status` matches known mappings.

Count unmapped values and route them to an exception workflow. Never silently default unknown values to `pending`, which masks corrupted records as valid.

### 11.4. Validate

Verify:

- Total eligible rows.
- Backfilled rows.
- Remaining NULL rows.
- Rows with invalid `old_status`.
- Mapping accuracy between old and new fields.
- Dual-write mismatch rate.
- Business queries reading the new field return accurate results.
- Replicas and caches are in sync.

### 11.5. Switch Reads and Contract

Once validation gates pass:

1. Switch read paths to `normalized_status`.
2. Monitor business metrics and mismatches.
3. Keep `old_status` throughout the rollback window.
4. Stop old writers once all legacy instances/workers are replaced.
5. Drop `old_status` in a dedicated release only after confirming zero consumers remain.

Never drop old columns immediately upon backfill completion. Backfill completion does not mean the rollback window has closed.

## 12. Verifying Data Correctness

### 12.1. Row Counts

Compare row counts by table, partition, tenant, and status. Total counts can match while one tenant is missing records and another has duplicates.

### 12.2. Aggregates

Compare:

- Summed amounts.
- Min/max timestamps.
- Counts by status.
- Counts by tenant/region.
- NULL counts.
- Duplicate counts.
- Orphan counts.
- Distributions by day or partition.

Compute aggregates against a consistent snapshot or watermark. Comparing moving targets produces false discrepancies.

### 12.3. Checksums/Hashes

Partition- or key-range checksums locate diverging segments. Normalize encodings, null representations, timestamps, and column ordering before hashing.

Do not hash an entire massive table in one pass if doing so overloads I/O. Partition by tenant, date, or key range with rate limits.

### 12.4. Business-Rule Reconciliation

Verify semantics, not just structure:

- Are order lifecycles valid?
- Do monetary totals match?
- Do payment references remain linked?
- Are event sequences intact without gaps or inversions?
- Is tenant ownership preserved?
- Were any operations applied twice?

### 12.5. Exceptions/Quarantine

Unconvertible rows need explicit tracking:

- Row ID/reference.
- Failure reason.
- Transformation version.
- Discovery timestamp.
- Remediation path.
- Owner or ticket.

Avoid logging PII unnecessarily. Quarantined rows must not be ignored silently; enforce thresholds and gates.

## 13. Measuring Performance and Service Impact

### 13.1. Backfill Throughput

Track:

- Rows processed per second.
- Remaining rows.
- Batch duration.
- Batch success/failure counts.
- Retry counts.
- Estimated time remaining.
- Progress by partition/tenant.
- Quarantine row rate.

Update remaining-time estimates dynamically from recent throughput rather than extrapolating from early batches if later data skews differently.

### 13.2. Database Health

Track:

- CPU, memory, and disk I/O.
- Free storage space.
- IOPS and throughput.
- Active connections.
- Lock waits and deadlocks.
- Transaction age.
- WAL/redo log generation.
- Replication lag.
- Vacuum/compaction progress.
- Buffer/cache hit ratios.

### 13.3. Application Health

During backfill, measure:

- Request rate.
- Error rate.
- p95/p99 latency.
- Timeouts.
- Connection pool saturation.
- Queue lag.
- Business success rate.
- SLO burn rate.

Even if database CPU looks fine, API p99 violating SLO due to connection-pool contention means the backfill is causing unacceptable impact.

### 13.4. Replica and CDC Lag

Heavy backfill writes can stall read replicas or CDC consumers. Monitor:

- Replication lag over time.
- WAL/binlog retention.
- Replica disk usage.
- CDC offset/lag.
- Search index lag.
- Downstream consumer lag.

Rising replica lag causes stale reads from replicas. Throttle or pause the backfill to let replicas catch up.

### 13.5. Storage and Log Growth

Mass updates inflate WAL, undo/redo logs, dead tuples, and temp storage. Ensure storage headroom before starting and set threshold alerts. Never wait until disk hits 100% to halt the job.

## 14. Failure Drills and Resumability

### 14.1. Failure Injection

Test scenarios:

- Killing a backfill worker mid-batch.
- Restarting a worker after commit but before saving checkpoint.
- Database connection timeouts.
- Deadlocks or lock timeouts.
- Network partitions.
- Replication lag breaching thresholds.
- Near-full disks.
- A batch containing malformed data rows.
- Two workers starting concurrently.
- Live application writes updating the same row.
- Deployment rollback mid-backfill.

The goal is proving jobs pause/resume cleanly without dropping rows or corrupting data.

### 14.2. Pause and Resume

A well-behaved job should:

- Track states: `RUNNING`, `PAUSED`, `FAILED`, `COMPLETED`.
- Store progress by partition/key range.
- Stop cleanly after finishing the current batch.
- Never hold open transactions while paused.
- Resume from valid checkpoints.
- Re-scan incomplete ranges.
- Log transformation logic version.
- Emit metrics and alerts if paused too long.

### 14.3. Retries and Poison Rows

When one bad row repeatedly fails a batch:

- Isolate the bad row from the batch.
- Record the exception cleanly.
- Continue valid rows if policy allows.
- Enforce a maximum exception threshold.
- Never skip errors that threaten business correctness.

### 14.4. Job Concurrency and Leases

If multiple workers or pipelines can launch a migration:

- Use distributed locks/leases or singleton orchestration.
- Enforce lease expirations and owner IDs.
- Prevent two releases from running conflicting transformation versions simultaneously.
- Verify migration version before execution.
- Audit lock acquisitions and releases.

Never rely solely on Kubernetes Job names for singleton enforcement if pipelines generate dynamic names.

## 15. Rollback, Forward-Fix, and Limitations of Down-Migrations

### 15.1. Code Rollback Does Not Undo Backfills

Once a backfill writes new data, rolling back application binaries does not revert database state. Old code can run against the expanded schema if designed backward compatibly; otherwise, rollback crashes the service.

### 15.2. Down-Migrations Can Destroy Data

Dropping new columns or converting formats backward can lose information. For example, if multiple legacy statuses collapsed into one normalized status, original values cannot be recovered without an audit history or mapping log.

Never run down-migrations automatically just because an app rollout fails.

### 15.3. Forward-Fix Is Often Safer

If a migration partially or fully ran and new data is valid:

- Keep the expanded schema.
- Pause or throttle the backfill if needed.
- Fix the transformation or reader/writer code.
- Run a controlled corrective migration/backfill.
- Reconcile data.
- Promote the fix.
- Contract the schema only after stability is confirmed.

### 15.4. Backups and Point-in-Time Recovery

For high-risk changes, verify:

- Most recent backup.
- Point-in-time recovery (PITR) window.
- Actual restore duration.
- Whether backups include all required schemas/data.
- Ability to restore into an isolated environment for verification.
- Who holds restore permissions.
- Resulting RPO/RTO after restoration.

Having backups does not prove recovery works. Rehearse restores at representative scale.

### 15.5. Rollback Window

Maintain old schemas, code compatibility, and required data throughout a defined window covering:

- Traffic cycles.
- Background jobs.
- Queue/event delays.
- Business settlements.
- Data reconciliation.
- Canary/stability observation.
- Recovery objectives.

Contract schemas only after the rollback window intentionally closes.

## 16. Integrating with Recreate, Rolling Update, Blue-Green, and Canary

### 16.1. Recreate

Recreate stops old versions before new versions serve. Migrations may run during maintenance windows, requiring:

- Backups and verified restores.
- DDL/backfill duration budgets.
- Confirming the new app matches the new schema.
- Plans to keep the service down if migration fails.
- Knowing whether data allows reverting to old code or mandates a forward-fix.

Long backfills can blow past maintenance windows. Consider running expand/backfill ahead of cutover if schemas permit.

### 16.2. Rolling Update

Old and new versions coexist temporarily, requiring backward/forward compatibility:

- Expand schema first.
- Old code remains healthy alongside new columns.
- New code handles un-backfilled records.
- Dual-write or CDC syncs live mutations.
- Backfill never overwrites fresh writes.
- Contract only after zero old instances remain.

### 16.3. Blue-Green

Two pools sharing a database risk Green writing data Blue cannot read. Verify compatibility before cutover.

Keeping Blue alive in a rollback window is useless if Green mutates schemas incompatibly with Blue. Route rollback is safe only when Blue reads current database state cleanly.

### 16.4. Canary

Canary limits traffic to candidate code, yet backfills usually touch the entire table. A 5% traffic canary does not mean only 5% of the database is affected.

Separate:

- Candidate traffic exposure.
- Backfill data scope.
- Write amplification rate.
- Database-wide load impact.
- Stable version compatibility with migrated records.

You can scope backfills by tenant or partition to shrink blast radius, provided partitioning introduces no bias or skipped rows.

## 17. Pre-Production Rehearsal Procedure

A complete rehearsal follows these steps:

1. Finalize migration design and compatibility matrix.
2. Build a dataset with representative size and distribution.
3. Restore or provision a database with equivalent indexes/partitions.
4. Generate production-like background workload.
5. Capture baseline latency, throughput, resources, and replication lag.
6. Run DDL alone and measure locks.
7. Run backfill at low batch size/concurrency.
8. Step up speed and measure impact.
9. Verify correctness and reconciliation.
10. Pause and resume the job.
11. Inject failures mid-batch.
12. Test retries and idempotency.
13. Rehearse rollback or forward-fix.
14. Measure restore/scale/catch-up times.
15. Record total duration, peak resources, and safe operational limits.
16. Update runbooks, thresholds, and go/no-go criteria.

### 17.1. Pre-Migration Baseline

Record:

- Query p50/p95/p99.
- Request errors/timeouts.
- CPU/memory.
- Free storage.
- IOPS/throughput.
- Connection counts.
- Lock waits.
- Replication lag.
- Queue age.
- Business success rate.

### 17.2. Comparing During and Post-Migration

Compare identical metrics across three phases:

- Before migration.
- During DDL/backfill.
- After backfill and validation complete.

Do not merely report "migration complete." Prove production-like workloads stayed within SLO and data is accurate.

## 18. Go/No-Go Gates for Migrations and Backfills

### 18.1. Pre-Run Gates

- Dataset matches representative size and distribution.
- Backup/restore rehearsed.
- Schema compatibility confirmed.
- DDL locks/duration measured.
- Batch size/concurrency benchmarked.
- Checkpoints/resume tested.
- Idempotency and dual-write/CDC verified.
- Disk/WAL/replica headroom sufficient.
- Monitoring and owners ready.
- Rollback/forward-fix plan clear.

### 18.2. In-Flight Gates

Pause or throttle when:

- Query p95/p99 breaches thresholds.
- Lock waits/deadlocks climb.
- Replica lag exceeds threshold.
- Disk/WAL headroom drops low.
- Application errors or timeouts rise.
- Queue age increases.
- Batch duration spikes anomalously.
- Exception rate exceeds threshold.

Abort on data corruption, severe mapping defects, duplicate side effects, or compromised correctness.

### 18.3. Post-Run Gates

- Backfill scope completed or exceptions handled per policy.
- Row counts and aggregates match.
- Mappings and constraints pass.
- Replicas/CDC/search indexes caught up.
- Business queries execute accurately.
- Errors/latencies returned to baseline.
- No duplicate jobs or ambiguous checkpoints remain.
- Compatibility and rollback window confirmed.

## 19. Lab Exercise: Testing Orders Migration/Backfill

### Objective

Add `normalized_status` to `orders`, backfill historical records in batches, and prove the job runs safely on a representative dataset while the application actively reads and writes.

### Setup

- Test database matching production engine and version.
- Representative synthetic or masked dataset.
- `orders` table containing `old_status`, `tenant_id`, `created_at`, and relevant indexes.
- Application V1 and compatibility release V2.
- Dedicated migration/backfill job.
- Workload generator simulating live requests.
- Database/application/replication dashboards.
- Backup/restore fixture.
- Dataset metadata and expected aggregates.

### Scenario A — Small vs. Representative Data

1. Create a small dataset to validate transformation logic.
2. Create a representative dataset with tenant skew, varied row sizes, nulls, and legacy statuses.
3. Run the identical migration on both datasets.
4. Record throughput, batch duration, locks, and resource usage.
5. Compare speeds across scale.
6. Explain why linear extrapolation from the small dataset fails.

### Scenario B — Backfill Under Concurrent Writes

1. Add the new nullable column.
2. Deploy V2 compatibility code with dual-writes.
3. Start live insert/update workload.
4. Run batched backfill.
5. Simulate updating an order while backfill is active.
6. Verify backfill never overwrites the newer write.
7. Reconcile remaining unmigrated rows.
8. Check for mismatches between `old_status` and `normalized_status`.

### Scenario C — Throttling and Replica Lag

1. Run background workload.
2. Step up backfill concurrency.
3. Monitor query p95/p99, CPU, I/O, and replica lag.
4. Upon crossing thresholds, shrink batches or pause.
5. Wait for recovery.
6. Resume and verify checkpoint continuity.
7. Record effective throughput and safe operating ceilings.

### Scenario D — Failures and Resume

1. Kill a worker mid-batch.
2. Restart a worker right after commit before checkpoint save.
3. Re-run the batch to verify idempotency.
4. Insert a row with an unmapped status.
5. Confirm it quarantines cleanly without infinite retry loops.
6. Confirm checkpoints skip zero valid rows.
7. Run final validation.

### Scenario E — Rollback and Forward-Fix

1. Switch V2 to read `normalized_status`.
2. Simulate a V2 regression after partial backfill.
3. Verify whether V1 reads current database state cleanly.
4. If compatible, route back to V1 while retaining the expanded schema.
5. If incompatible, never blindly roll back routes; prepare a forward-fix or adapter.
6. Contract the schema only once the rollback window closes.

### Results Log Table

| Run | Dataset Size | Batch Size | Workers | Rows/sec | Query p95/p99 | Replica Lag | Exceptions | Outcome |
|---|---:|---:|---:|---:|---|---|---:|---|
| Logic test |  |  |  |  |  |  |  |  |
| Representative |  |  |  |  |  |  |  |  |
| Concurrent writes |  |  |  |  |  |  |  |  |
| Throttled |  |  |  |  |  |  |  |  |
| Resume |  |  |  |  |  |  |  |  |

### Analysis Questions

- Why can identical row counts with different distributions dramatically slow a migration?
- Which data traits must be preserved during masking?
- Why does a huge backfill transaction spike replication lag?
- When should you choose keyset pagination vs. `SKIP LOCKED`?
- How do you prevent backfills from overwriting dual-writes?
- When must checkpoints be committed?
- How do you determine optimal batch size?
- Why do matching row counts alone fail to prove correctness?
- When are CDC or reconciliation passes necessary?
- How should poison rows that fail repeatedly be handled?
- Why does a 5% traffic canary not limit database migration blast radius to 5%?
- When is code rollback safe vs. requiring a forward-fix?
- What conditions allow contracting the old schema?

### Completion Criteria

- Dataset includes metadata and representative distribution.
- Test environment uses appropriate database configuration.
- Baselines and concurrent workloads are established.
- DDL locks and backfill throughput are measured.
- Backfill is batched and checkpointed.
- Retries never duplicate or overwrite newer writes.
- Throttling honors SLOs and replica lag.
- Validation includes counts, aggregates, and business rules.
- Pause/resume/failure injection pass.
- Rollback/forward-fix decision includes compatibility evidence.
- Go/no-go report is backed by measured data.

## 20. Pre-Production Migration/Backfill Checklist

- [ ] Schema migration, data migration, and backfill clearly separated.
- [ ] Test dataset reflects projected volume.
- [ ] Distributions of tenants, statuses, nulls, duplicates, and row sizes are representative.
- [ ] Indexes, partitions, constraints, and replication topology match.
- [ ] Data is synthetic or masked per policy.
- [ ] Referential integrity preserved after masking.
- [ ] Metadata and seeds archived for dataset reproducibility.
- [ ] Test environment matches CPU, memory, storage, and I/O closely enough.
- [ ] Production-like concurrent workload runs during tests.
- [ ] Baseline latency, resources, and replica lag recorded.
- [ ] DDL locks/duration rehearsed.
- [ ] Expand-contract and mixed-version compatibility verified.
- [ ] Dual-writes/CDC handle concurrent mutations.
- [ ] Backfill uses bounded batches, short transactions, and checkpoints.
- [ ] Retries are idempotent and never overwrite fresh updates.
- [ ] Batch size/concurrency throttled with assigned owners.
- [ ] Pause/resume and failure injection tested.
- [ ] Poison row handling and exception thresholds defined.
- [ ] Row counts, aggregates, checksums, and business reconciliation implemented.
- [ ] Sufficient WAL/disk/replica headroom verified.
- [ ] Backups and restores rehearsed.
- [ ] Rollback/forward-fix plan documented.
- [ ] No large backfills run in individual application startup hooks.
- [ ] Monitoring, alerts, and go/no-go criteria in place.
- [ ] Schema contracted only after rollback window closes.

## 21. Self-Assessment

Learners complete this lesson when they can prove migrations and backfills operate safely across representative data sizes, distributions, and concurrent workloads. Reports must cover duration, batch sizes, throughput, locks, I/O, replica lag, API impact, exception row counts, and validation outcomes.

**Mistakes to avoid:** extrapolating hundreds of millions of rows from a few thousand rows; generating uniform synthetic data when production is skewed; running single whole-table transactions; adding workers without measuring locks/I/O; saving checkpoints before committing data; letting backfills overwrite dual-writes; assuming equal counts equal correctness; running migrations inside every Pod's startup; and rolling back code without checking migrated data compatibility.

The final deliverable is a rehearsed, production-ready migration/backfill plan: representative test data, equivalent environments, controlled batches, idempotent checkpoints, multi-layered validation, bounded workload impact, and rollback/forward-fix decisions grounded in compatibility and real evidence.
