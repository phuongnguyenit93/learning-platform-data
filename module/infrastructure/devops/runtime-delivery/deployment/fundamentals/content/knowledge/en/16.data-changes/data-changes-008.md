# Verifying Correctness and Progress Before Removing Old Structures

A data migration may finish all its batches yet still leave missing records, wrong values, or changes occurring during copying un-migrated to the new structure. If old columns, tables, indexes, or write paths are removed as soon as the backfill job reports completion, the system can lose recoverability or corrupt business data.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, data changes must roll out in phases with verification evidence before removing old structures. Teams must know which data has migrated, which is missing, how far concurrent updates have synced, whether results satisfy business rules, and whether any components still read or write the old structure.

This lesson focuses on the verification phase in the **Expand–Migrate–Contract** model. Backfill completion is merely a progress signal; the decision to contract must rest on data reconciliation, behavior verification, consumer observation, a stability window, and evaluated rollback capability.

## 1. Why Verify Before Removing Old Structures?

Schema changes typically happen while the application continues serving requests. For example, a team wants to move data from `legacy_code` to `canonical_code`. While backfill is running:

- New requests may create or modify records.
- An application version may still write only the old column.
- The new version writes both columns, yet one write might fail.
- Backfill batches might overwrite newer updates with stale values.
- Background jobs or reports may still read the old structure.
- Queues or retry jobs may carry payloads using the previous schema.
- Database read replicas may not yet have applied the latest changes.

If you only count processed rows, you can miss issues with correctness, update ordering, or consumers still depending on the old structure.

### Questions That Must Be Answered

Before removing old structures, gather evidence answering:

1. Has the target data scope been completely defined?
2. How many records require migration, how many completed, and how many failed?
3. Does the new data match the old data under business rules?
4. Have updates arriving during backfill been fully synchronized?
5. Are there zero writers left updating only the old structure?
6. Are there zero readers, reports, jobs, or consumers relying on the old structure?
7. Do replicas and dependent systems observe the same data state?
8. Is rollback still viable, or is forward recovery required?
9. Do backups, snapshots, or recovery tests meet requirements?
10. Who is authorized to confirm and execute the contract step?

## 2. Distinguishing Migration Progress and Data Correctness

These two concepts are related but not interchangeable.

**Progress** indicates how far the migration has advanced: scanned record count, processed batch count, watermark position, processing throughput, and estimated time remaining.

**Correctness** indicates whether the converted data satisfies the new contract and preserves business meaning: no missing records, no wrong values, no broken relationships, no missed concurrent updates, and no duplicate side effects.

A migration can reach 100% of records scanned and still be wrong because:

- A failed batch was marked complete.
- Records created after the snapshot were never processed.
- Source data contained unexpected nulls or formats.
- Backfill overwrote newer updates.
- Unit or timezone conversions were misapplied.
- The target has the right row count, yet keys were mapped incorrectly.
- Some consumers still read the old source, meaning system behavior has not truly switched.

Therefore, dashboards must separate progress metrics from correctness metrics, and release gates must evaluate both.

## 3. The Expand–Migrate–Contract Model

The Expand–Migrate–Contract pattern breaks a breaking change into controllable phases.

### Expand: Add the New Structure

- Add new columns, tables, indexes, or fields.
- Keep the old structure so current application versions keep running.
- Set constraints and defaults compatible with existing data.
- Verify the schema migration causes no unexpected locks or downtime.
- Deploy code able to read/write under the transition strategy.

### Migrate: Convert Data and Behavior

- Define the dataset to migrate and snapshot boundary.
- Backfill in bounded batches.
- Capture changes occurring after the snapshot via dual-write, outbox, or CDC.
- Reconcile old and new data.
- Shift readers to the new structure in cohorts.
- Monitor errors, lag, drift, and business behavior.
- Maintain old compatibility paths throughout the rollback window.

### Contract: Remove the Old Structure

Execute only after gathering evidence that:

- Backfill and change synchronization are complete.
- New data passed required verification checks.
- No readers or writers need the old structure anymore.
- Jobs, queues, retries, reports, and external consumers are handled.
- The rollback window has closed or an alternative recovery path is approved.
- Backups/restores and recovery plans are verified.
- Data owners and service owners have approved.

~~~mermaid
flowchart TD
    A[Expand: add new structure] --> B[Freeze scope and capture baseline]
    B --> C[Backfill in batches]
    C --> D[Sync concurrent changes]
    D --> E[Reconcile and verify business rules]
    E --> F{Data correct and progress caught up?}
    F -->|No| G[Investigate, fix, and re-run safely]
    G --> C
    F -->|Pass| H[Switch readers to new structure]
    H --> I[Observe and confirm no legacy dependencies remain]
    I --> J{Contract criteria met?}
    J -->|No| I
    J -->|Pass| K[Backup/approval and drop old structure]
~~~

Phases can span multiple releases. There is no need to bundle expand, backfill, cutover, and contract into one deployment.

## 4. Defining Scope and Baseline Before Migrating

To measure progress and correctness, you must first identify the exact dataset to migrate.

### Define Scope

Specify:

- Involved tables, collections, partitions, or object prefixes.
- Record selection filters—e.g., tenant, status, or time range.
- Identifying keys and handling of missing/duplicate keys.
- Relationships with other tables or collections.
- Deleted records, soft-deleted records, and cold-archived data.
- Pending state data or uncommitted transactions.
- Exclusion rules and their justifications.

If scope is time-based, align on timezone, timestamp precision, and inclusive/exclusive boundaries. If scope is tenant-based, determine whether tenants created mid-migration enter the backfill or follow the new path directly.

### Capture Baseline

A baseline is a snapshot of source state at an identifiable reference point. A baseline can include:

- Total records in scope.
- Record counts by status or partition.
- Min/max keys or timestamps.
- Aggregates of key fields.
- Partition or key-group checksums.
- Transaction positions, log sequence numbers, or CDC offsets if supported by the platform.

Baselines must anchor to a clear snapshot or watermark. Running `COUNT` at two different timestamps while data changes yields differences reflecting live requests rather than migration errors.

### Separating Source Data from Newly Arriving Data

A common approach takes a snapshot at time `T0`, backfills data existing at `T0`, and synchronizes all changes after `T0` via change logs, outbox, or CDC. This lets the team distinguish backfill data from continuous change traffic.

Without snapshots or change capture, design range locks, write pauses, or repeated scans so new records are not missed. The choice must match load and availability requirements.

## 5. Designing Checkpointed and Idempotent Backfills

Backfills often handle large data volumes, so split them into bounded batches. Avoid multi-hour single transactions whenever possible.

### Batching

Batch by:

- Ascending key ranges.
- Partitions or tenants.
- Time windows.
- Shards.
- Pages via keyset pagination.

Prefer stable-key pagination over large offsets if the database supports it well. Offset pagination degrades over time and risks skipping or duplicating rows when datasets mutate.

### Checkpointing

After each batch succeeds, store a checkpoint showing where the next run starts. Checkpoints should record:

- Migration ID and transformation logic version.
- Range or partition.
- Last processed key.
- Relevant snapshot/CDC watermark.
- Counts read, written, skipped, and errored.
- Update timestamp.
- Batch status and checksum if needed.

Checkpoints must update only after batch output is durably persisted. Writing checkpoints before data risks skipping unwritten rows on crash. Writing data before checkpoints can re-run the batch; hence operations must be idempotent.

### Idempotency

Re-running the same batch must not corrupt data or create duplicates. Techniques include:

- Upserts on unique keys.
- Unique constraints.
- Migration IDs and source versions.
- Conditional updates ensuring the target does not already hold a newer version.
- Updating data and checkpoints in the same transaction when both reside in one database.
- Deduplication records for actions outside a single transaction.

Never assume a batch executes "only once". Retries, restarts, worker replacements, and pipeline resumes all trigger re-runs.

### Example Version-Checked Upsert Logic

~~~sql
INSERT INTO customer_profile_new (
    customer_id,
    display_name,
    source_version
)
SELECT
    customer_id,
    normalize_name(legacy_name),
    row_version
FROM customer_legacy
WHERE customer_id > :last_key
  AND customer_id <= :batch_end
ON CONFLICT (customer_id) DO UPDATE
SET
    display_name = EXCLUDED.display_name,
    source_version = EXCLUDED.source_version
WHERE customer_profile_new.source_version
      <= EXCLUDED.source_version;
~~~

This SQL is illustrative. Syntax and version representation depend on the database. The version condition prevents an older backfill row from overwriting a target updated by a newer write stream.

## 6. Handling Concurrent Changes During Backfill

Data sources usually continue accepting writes while migrations run. Copying a snapshot once leaves post-snapshot updates missing from the target.

Three common strategies:

### Write Pause

Temporarily block or queue write operations for a brief window, perform a final sync, and cut over to the new structure.

Its advantage is simplicity and fewer race conditions. Its drawback is downtime or reduced write availability, making it viable only when an interruption window is acceptable.

### Dual-Write

The application writes to both old and new structures during transition. The target receives new updates while backfill processes historical records.

The risk is a write succeeding on the old source yet failing on the target, or vice versa. Without a shared transaction, use outbox, retries, reconciliation, and partial-failure handling. Never issue two independent statements assuming both always succeed.

### Change Data Capture (CDC)

CDC tails the source transaction log or change stream and applies changes to the target. It keeps the target caught up without making the request path write directly to two structures.

Monitor:

- Read log/offset position.
- Successfully applied position.
- Replication lag.
- Change ordering per key or partition.
- Handling multi-record transactions.
- Deletes, tombstones, and schema changes.
- Replay capability after failures.

CDC does not automatically ensure transformation logic is right. Wrong mappings or out-of-order application still leave the target corrupted even at zero lag.

### Combining Snapshot and CDC

A common pattern:

1. Capture snapshot at `T0` and its corresponding log position.
2. Start capturing changes from that position.
3. Backfill the snapshot in batches.
4. Apply post-`T0` changes in order.
5. Monitor lag until the target catches up.
6. Run final reconciliation and cut over.

Ensure no gap exists between the snapshot and the change stream. Exact mechanics depend on the database and CDC tooling.

## 7. Verifying Record Counts

`COUNT` is simple and useful, yet insufficient to prove data correctness.

Compare:

- Total records in scope.
- Records per partition/tenant/day.
- Records per status.
- Unique keys.
- Records with nulls in mandatory fields.
- Records excluded by rule.

Example:

~~~sql
SELECT status, COUNT(*)
FROM customer_legacy
GROUP BY status
ORDER BY status;

SELECT status, COUNT(*)
FROM customer_profile_new
GROUP BY status
ORDER BY status;
~~~

The two outputs may not match directly if schemas or status taxonomies changed. Map legacy statuses to new statuses and compare under identical business definitions.

### Partition-Level Checks

Equal total counts can hide distribution bugs. If Partition A is missing 100 rows while Partition B has 100 extra rows, the overall totals match. Reconcile across independent buckets like tenant, date, region, or hash bucket.

## 8. Verifying Keys, Relationships, and Integrity

Beyond counts, verify relational structure:

- Every source key has a matching target.
- No duplicate target keys exist outside allowed rules.
- Foreign keys or referential links have no orphans.
- One-to-many and many-to-many relationships are preserved accurately.
- Soft-deletes and archive states map properly.
- Unique constraints and business keys are intact.
- Ordering or sequence numbers were not altered erroneously.

Example check for source records missing in target:

~~~sql
SELECT s.customer_id
FROM customer_legacy s
LEFT JOIN customer_profile_new t
  ON t.customer_id = s.customer_id
WHERE t.customer_id IS NULL;
~~~

This query requires the same snapshot or watermark if the source is still mutating. Otherwise, records created after the snapshot appear in the source before reaching the target and get falsely flagged as missing.

### Referential Integrity

Verify relationships such as every `order.customer_id` existing in `customer_profile_new`. If the migration remapped keys, reconcile the source-to-target ID mapping table and verify all references use the new keys properly.

## 9. Verifying Values via Checksums and Aggregates

`COUNT` only verifies quantity. Checksums or hashes reveal content differences.

### Row-Level Hashing

Normalize fields to compare into a deterministic representation and compute a hash per key. Compare source and target hashes to pinpoint divergent records.

Normalize:

- Nulls and empty strings.
- Unicode normalization.
- Datetime formats and timezones.
- Decimal scale and rounding.
- Field ordering and JSON formatting.
- Defaults and deprecated fields.

Without normalization, business-equivalent values can yield different hashes; conversely, omitting an important field can cause hashes to miss bugs.

### Partition-Level Hashing

Rather than comparing row-by-row globally, compute checksums by key group, partition, or time window. When a group diverges, narrow down to specific batches or keys.

A global checksum does not tell you which record failed. Maintain drill-down capability for investigation.

### Business Aggregates

Checks more informative than raw hashes include:

- Total balances or total order values.
- Total counts by status.
- Min/max timestamps.
- Record counts by currency or region.
- Total line items per order.
- Counts of completed, canceled, or refunded transactions.

Business aggregates catch unit conversion, rounding, or status mapping errors that row counts miss.

## 10. Verifying Business Transformation Rules

A migration may preserve row counts yet distort business meaning.

Examples:

- Converting local times to UTC with the wrong timezone offset.
- Misapplying currency units or decimal precision.
- Normalizing names while stripping valid characters.
- Collapsing multiple old statuses into one new status under flawed conditions.
- Changing keys while mapping to the wrong tenant.
- Converting nulls to empty strings when the two carry distinct meanings.
- Recomputing derived values from mutated source data.

Specify mappings as versioned contracts. Each rule needs input/output examples, edge cases, null handling, rounding, timezones, and invalid-value policies.

### Testing Mappings

Combine:

- Unit tests for conversion functions.
- Golden tests with reviewed input/output sets.
- Property-based tests over broad value domains.
- Boundary tests for nulls, negatives, maxima, Unicode, and timestamps.
- Integration tests against representative data copies.
- Business reconciliation with domain owners.

Never let migration scripts invent business rules without owner sign-off.

## 11. Shadow Reads and Result Comparison

Shadow reading queries the new structure alongside the primary read path to compare outcomes without serving the target result to users initially.

A typical flow:

1. Live requests are served by the old reader.
2. The application or a background task runs the equivalent query against the new structure.
3. New results are compared against old results.
4. Discrepancies are logged/metered under controlled rules.
5. Shadow results are not returned to clients until gates pass.

Shadow reads expose differences in queries, joins, mappings, sorting, and filters. Rate-limit and bound load to avoid overwhelming the database. Never log full sensitive records; record only reference keys and mismatch types needed.

If the two structures differ semantically, build a business-level comparator instead of byte-for-byte JSON comparison.

## 12. Reconciliation: Finding and Fixing Discrepancies

Reconciliation compares two data states and determines how to resolve discrepancies.

A reconciliation workflow:

1. Fix the snapshot/watermark used for comparison.
2. Partition data by partition or key range.
3. Compare counts, key sets, checksums, and aggregates.
4. Classify discrepancies: missing, extra, value mismatch, broken relation, or state mismatch.
5. Identify the authoritative source for each discrepancy class.
6. Generate idempotent correction batches.
7. Re-run verification after corrections.
8. Record results and approver sign-off.

Do not blindly overwrite targets with source values before determining authority. During migration, targets may have received newer updates than the source snapshot. Corrections must respect versions, timestamps, or transaction ordering to avoid regressing data.

### Discrepancy Classification

| Discrepancy Type | Example | Handling |
|---|---|---|
| Missing | Source has key, target lacks it | Find snapshot/CDC gap and backfill again |
| Extra | Target has key outside scope | Inspect new data, duplicates, or bad scope |
| Value mismatch | Same key, different values | Check mapping, versions, and concurrent updates |
| Duplicate | One business key has multiple targets | Define dedup rule and keep canonical record |
| Orphan reference | Relation points to missing key | Fix migration order or mapping table |
| State mismatch | Business status differs | Review mapping rules with domain owner |

## 13. Measuring Progress and Synchronization Lag

A migration dashboard must display both completed work and unapplied changes.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `migration_rows_scanned_total` | Records scanned |
| `migration_rows_written_total` | Records written to target |
| `migration_rows_skipped_total` | Records skipped per rule |
| `migration_rows_failed_total` | Errored records/batches |
| `migration_batches_completed` | Completed batches |
| `migration_checkpoint_key` | Last confirmed backfill position |
| `migration_backfill_lag` | Distance between source range and checkpoint |
| `cdc_source_position` | Change source log position |
| `cdc_applied_position` | Change position applied to target |
| `cdc_lag_seconds` | Change application lag |
| `migration_mismatch_total` | Discrepancies detected |
| `migration_reconciliation_pending` | Unresolved discrepancies |
| `migration_last_success_timestamp` | Most recent successful batch/sync timestamp |

Do not rely solely on percentage complete. A migration at 99% may be stuck on the hardest 1% of records or failing continuously. Track progress rate, checkpoint age, error counts, lag, and ETA.

### Throughput and ETA

ETA can be estimated by dividing remaining records by recent throughput, yet is reliable only under steady throughput. Account for heavy batches, lock contention, throttling, retries, and peak hours.

When throughput drops, diagnose the root cause before scaling workers. Raising concurrency can overload the database, slowing down both production workloads and the migration.

### Watermarks

A watermark is a progress marker indicating up to what point data has been processed. It can be a final key, timestamp, log sequence number, or CDC offset.

Watermarks must reflect safely completed data—not merely read data. With parallel processing, never advance a watermark past an earlier uncommitted batch. If batches commit out of order, track per-partition/range status and compute a safe contiguous watermark.

## 14. Controlling Consistency at Cutover

Before cutover, the target must catch up with the source up to a defined boundary. A workflow can:

1. Throttle or briefly block writes on the old path if required.
2. Wait for in-flight transactions to complete.
3. Record the final source watermark.
4. Wait for CDC/outbox to apply up to that watermark.
5. Run final reconciliation for the required scope.
6. Confirm the target passes correctness criteria.
7. Switch readers/writers to the new structure.
8. Monitor errors and discrepancies post-cutover.

If writes cannot be paused, use a gapless transition protocol: dual-writes or CDC must operate continuously with a deterministic handoff point. Never switch readers based solely on a momentary near-zero lag reading without pinning a final watermark.

### Replica Lag and Read Consistency

If reading from replicas, verify replicas have applied up to the required watermark. Queries on the primary may see new data while read replicas still lag. That can cause migration checks to report false discrepancies or serve stale data right after cutover.

## 15. Criteria for Allowing Removal of Old Structures

Dropping old structures is not easily reversible. Require clear, verifiable, owner-approved gates.

### Data Gate

- Backfill finished across the entire scope.
- All failed batches resolved or covered by approved exceptions.
- Counts and key coverage pass against snapshot/watermark.
- Checksums/aggregates and business invariants meet thresholds.
- No unresolved discrepancies exceed acceptable limits.
- CDC/outbox lag is at or below threshold at the final watermark.
- New data has been read and served successfully over an observation window.

### Behavioral Gate

- Primary readers have moved to the new structure.
- No writers remain updating only the old structure.
- Shadow-read mismatches are within acceptable bounds or completed per plan.
- Reports, schedulers, workers, retries, and DLQs are migrated.
- No external consumers still require the old structure.
- No abnormal spike in business errors post-cutover.

### Operational and Recovery Gate

- Dashboards and alerts can detect discrepancies.
- Backups/snapshots exist and restore capability is tested as required.
- Rollback window has closed or forward recovery is approved.
- Data owners, service owners, and approvers signed off.
- Drop plan specifies timing, scope, and post-execution checks.
- Contingency plan exists if drop DDL fails or is interrupted.

Never rely on a generic single threshold like "counts match" or "CDC lag equals 0". Gate on snapshots, data semantics, and business requirements.

## 16. Executing Contraction Safely

Before dropping old columns/tables/indexes:

1. Verify zero queries still read or write the old structure.
2. Inspect query logs, telemetry, dependency maps, and code search across relevant scopes.
3. Disable or remove old compatibility paths in a separate release if possible.
4. Monitor for a period to surface unknown consumers.
5. Take policy-compliant backups/snapshots.
6. Review DDL impact: locks, rewrites, execution time, and replication.
7. Run the drop during an appropriate operational window.
8. Verify applications, reports, workers, and migration monitors stay healthy.
9. Archive post-contract audits and outcomes.

### How Can Drops Impact Production?

An `ALTER TABLE DROP COLUMN` command can take locks or cause heavy impact depending on the database, table size, and version. Dropping indexes can slow down queries whose plans relied on them. Dropping tables can break views, triggers, stored procedures, reports, or uninventoried consumers.

Inspect execution plans and database documentation. You may need to split dropping constraints, indexes, views, and columns into separate migrations to shorten lock holds and improve observability.

### Remove Old Code First or Old Schema First?

A generally safe order is deploying code that no longer reads/writes the old schema first, observing confirmation, and only then dropping the schema. Dropping the schema first breaks any old instances still running during a rolling update or rollback.

## 17. Rollback and Recovery During Migration

During Expand and Migrate, rollbacks are usually more feasible because the old structure remains intact. However, data already written to the target or transformed into a new format can complicate rollback.

Distinguish:

- **Application rollback:** reverting code to the previous version.
- **Configuration rollback:** restoring mappings or feature flags.
- **Data compensation:** fixing or offsetting business changes that already occurred.
- **Restore:** recovering from backups/snapshots when data is corrupted.
- **Forward fix:** fixing forward when safe reversal is impossible.

Not every migration has a runnable down migration. If new data merged fields or lost information, returning to the old schema may not recover original data.

### Recovery Plan

Before running a migration, define:

- Safe stopping points.
- Resuming from checkpoints.
- Re-running idempotent batches.
- Detecting and repairing discrepancies.
- Required backups/snapshots.
- Target recovery time.
- Designated decision-maker for rollback versus forward fix.

Do not drop old structures before confirming the recovery plan has been appropriately tested.

## 18. Example: Migrating `legacy_code` to `canonical_code`

Suppose the `customer` table has a `legacy_code` column. The new version wants to use `canonical_code` under different normalization rules.

### Expand Phase

- Add `canonical_code` and required indexes.
- Keep `legacy_code`.
- Deploy code able to read `canonical_code` if present, falling back to `legacy_code` otherwise.
- Track a source version per record to guard updates.

### Backfill Phase

- Capture baseline and `T0` snapshot.
- Split customers by `customer_id` range.
- Transform `legacy_code` to `canonical_code` using a tested normalization function.
- Persist checkpoints after each batch commit.
- Capture new changes via outbox/CDC or dual-write.
- Cap batch size and concurrency to avoid overloading the database.

### Verify Phase

- Compare counts per tenant and partition.
- Confirm every customer has a `canonical_code` per mandatory rules.
- Compute checksums by `customer_id` after normalization.
- Check for duplicate `canonical_code` values if the business key must be unique.
- Compare null, invalid, and collision counts.
- Shadow-read queries using `legacy_code` and `canonical_code`.
- Reconcile reports and business flows with the data owner.
- Confirm CDC has applied up to the final watermark.

### Cutover Phase

- Switch readers to `canonical_code`.
- Monitor fallbacks to `legacy_code`; target zero fallbacks during the observation window.
- Switch writers to `canonical_code` and verify no updates touch only `legacy_code`.
- Retain `legacy_code` throughout the rollback window.

### Contract Phase

Once gates pass:

- Confirm no code, jobs, or reports use `legacy_code`.
- Verify backup and restore plans.
- Drop old indexes/columns per database plan.
- Run post-drop smoke tests and business reconciliation.
- Record migration results, approvals, and completion timestamp.

If an old report is discovered still reading `legacy_code`, halt contraction, update the report, and continue observing. Never ignore a consumer just because the primary request path has migrated.

## 19. Common Mistakes

- **Treating 100% backfill as valid data:** progress does not prove accurate contents and relationships.
- **Comparing counts across different snapshots:** live requests create false discrepancies.
- **Checking only total counts:** opposing partition discrepancies cancel out.
- **Ignoring concurrent updates:** new records or post-snapshot edits get dropped.
- **Backfill overwriting newer data:** missing versions or update guards.
- **Checkpointing before data commits:** restarts skip an uncommitted range.
- **Lacking idempotency:** retries create duplicates or repeated side effects.
- **Dual-write without reconciliation:** one side fails silently.
- **Low CDC lag despite gaps:** capture start position or transaction ordering was wrong.
- **Skipping business invariants:** row counts match while business meaning is broken.
- **Testing only sample data:** misses edge cases hiding in historical records.
- **Ignoring queues, retries, and DLQs:** legacy payloads can resurface post-contract.
- **Dropping schemas before stopping old readers/writers:** active instances or jobs crash immediately.
- **Untested restores:** backups exist with no certainty they can actually restore.
- **Missing owner approval:** destructive actions rely solely on incomplete technical signals.

## 20. Pre-Removal Verification Checklist

### Scope and Progress

- [ ] Data scope and exclusion criteria are documented.
- [ ] Baseline is anchored to a clear snapshot/watermark.
- [ ] Batches and checkpoints are resumable.
- [ ] Totals for read, written, skipped, and errored rows are tracked.
- [ ] CDC/outbox lag and applied positions are tracked.
- [ ] No failed batches or indeterminate-state batches remain.

### Correctness

- [ ] Row counts and key coverage are reconciled per partition.
- [ ] No duplicates or orphans exist outside permitted rules.
- [ ] Checksums/aggregates pass under defined canonicalization.
- [ ] Business invariants and mapping rules are confirmed by owners.
- [ ] Shadow-read mismatches are resolved.
- [ ] Final reconciliation uses the same snapshot/watermark.
- [ ] Concurrent updates are neither missed nor overwritten.

### Consumers and Behavior

- [ ] Readers have switched to the new structure.
- [ ] Writers no longer update only the old structure.
- [ ] Jobs, schedulers, reports, queues, retries, and DLQs are handled.
- [ ] External consumers are confirmed or past their support window.
- [ ] No fallbacks remain outside accepted thresholds.

### Contract and Recovery

- [ ] Rollback window has closed or forward recovery is approved.
- [ ] Backups/snapshots and restores are verified.
- [ ] DDL impact, locks, and replication impact are evaluated.
- [ ] Drop plan names an executor and approver.
- [ ] Post-drop smoke tests and reconciliation are prepared.
- [ ] Outcomes, exceptions, and decisions are archived for audit.

## Conclusion

Before removing old structures, prove both migration progress and data correctness. Progress shows how much scope has been processed; reconciling counts, keys, checksums, relationships, and business invariants proves whether the data is right; CDC watermarks and reconciliation confirm concurrent changes have synced; reader/writer telemetry reveals whether anything still relies on the old path.

Contract only once new data is verified against the same snapshot or watermark, consumers have migrated, discrepancies are resolved, rollback/recovery is evaluated, and owners approve. Splitting expand, migrate, and contract into gated steps reduces data-loss risk, preserves recoverability, and makes schema changes observable, testable, and repeatable.
