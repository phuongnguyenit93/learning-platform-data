# Adding, Splitting, Attaching, and Dropping Partitions Under Load

## 1. Why Must Partition Maintenance Under Live Load Be Designed?

Data partitioning splits a logical table into multiple physical or storage units that can be managed separately. Systems commonly partition by time, tenant, geographic region, or key hash. As data grows continuously, operations teams must add new partitions, split oversized partitions, attach preloaded tables into partitioned tables, or remove partitions past their retention period.

These operations often occur while applications continue reading and writing data. A DDL statement may require metadata locks, table locks, or partition locks; it may scan data to validate boundaries; it may rebuild indexes; and in some engines it may move rows in bulk. Left uncontrolled, maintenance can block active transactions, build lock queues, spike transaction logs/WAL, saturate I/O, increase replication lag, or trigger query timeouts.

In database performance optimization, the goal of partition maintenance is preserving accurate data boundaries, minimizing lock duration and data movement, keeping indexes and constraints consistent, and maintaining read/write workload availability. Distinguish metadata-only operations from operations that scan or move rows. Two operations sharing the same name across different DBMSs can have vastly different locking behavior and cost.

This lesson explains how to add (`ADD`), split (`SPLIT`), attach (`ATTACH`), detach (`DETACH`), and drop (`DROP`) partitions under load; how to prepare staging tables; how to handle indexes, constraints, foreign keys, and replication; and procedures for rollout, monitoring, and recovery. Exact syntax and online capabilities depend on engine, version, partition type, and table structure. PostgreSQL and SQL Server examples are labeled separately and do not represent every DBMS.

## 2. Understand the Partitioning Model Before Making Changes

### 2.1. Partition Key and Boundaries

The partition key is the column or expression used to route a row into a partition. A table may be partitioned by:

- **RANGE:** each partition accepts an interval of values, typically dates/timestamps or increasing numbers.
- **LIST:** each partition accepts a specific set of values, typically tenants, regions, or business categories.
- **HASH:** key values are hashed to distribute rows across a number of partitions.
- **Composite:** multi-level partitioning, such as RANGE by month followed by HASH by tenant.

For RANGE, boundaries are commonly expressed as half-open intervals `[from, to)`: inclusive of the lower bound and exclusive of the upper bound. Two adjacent partitions might be `[2026-07-01, 2026-08-01)` and `[2026-08-01, 2026-09-01)`. This prevents overlap at month transitions.

Before running `ADD`, `SPLIT`, `ATTACH`, or `DETACH`, clearly verify:

1. The partition key and its data type.
2. Current bounds of every partition, including endpoint inclusion/exclusion rules.
3. Whether a default partition or out-of-range catch-all partition exists.
4. Whether multi-level subpartitions exist and which level the operation targets.
5. Related `CHECK` constraints, unique keys, primary keys, foreign keys, and routing rules.

A boundary error can cause writes to be rejected, route rows into the default partition, or break expected partition pruning. Never infer ranges from partition names; verify actual bounds and data.

### 2.2. Partition Pruning and Queryability

Partition pruning lets the optimizer skip partitions that cannot hold rows matching predicates. For instance, a query over `event_time` in July can read only the July partition if predicates are compatible with the partition key and metadata/statistics are valid.

After maintenance operations, confirm:

- New rows route into the intended partition.
- Existing rows remain in partitions with valid bounds.
- Range queries still prune irrelevant partitions.
- Queries do not accidentally scan the default partition or the full table.
- Execution plans and accessed partition counts match the workload.

Partition pruning does not replace indexes. If a partition remains very large and queries fetch only a few rows, indexes inside the partition may still be required.

### 2.3. Partitioned Tables and Associated Objects

A partition is more than a row container. It can own local indexes, statistics, constraints, triggers, permissions, compression, tablespaces/filegroups, foreign keys, or security policies. Some engines also maintain global indexes spanning multiple partitions.

Before making changes, inventory every object that must stay compatible. Attaching a table with valid data that lacks required indexes or constraints can still degrade queries, cause failures, or compromise integrity.

## 3. Distinguishing ADD, SPLIT, ATTACH, DETACH, and DROP

These operations sound similar yet differ in purpose and cost:

| Operation | Goal | Must Data Move? | Main Risks Under Load |
|---|---|---|---|
| `ADD` partition | Create a new target for incoming data | Usually no if new partition is empty; depends on engine and default partition | Metadata locks, default partition validation, index/metadata updates |
| `SPLIT` partition | Divide one partition into multiple parts along new bounds | May require redistributing rows; depends on engine and data state | Row scans/moves, log/WAL, I/O, locking, and index rebuilds |
| `ATTACH` partition | Bind an existing table into a partitioned table | May require a validation scan for bounds; usually no row copy if eligible | Validation scans, table locks, schema/index/constraint checks |
| `DETACH` partition | Separate a partition into a standalone table | Usually leaves data in place, depending on engine | Metadata locks, handling indexes/FKs/dependencies and open transactions |
| `DROP` partition | Remove a partition and its data | Avoids row-by-row deletion, yet operation is destructive | Data loss, DDL locks, indexes/dependencies, logs, and replication |

Do not treat these operations as interchangeable. For instance, `DETACH` typically keeps the table and data for archival or further processing; `DROP` removes the partition and data according to engine semantics. `SPLIT` can be expensive because rows may need redistribution; pre-creating empty partitions and migrating data in batches can reduce lock time.

## 4. ADD: Creating New Partitions Before They Are Needed

### 4.1. Pre-Creating Partitions on Schedule

For a monthly-partitioned events table, steady operations require creating the upcoming period's partition before the first row arrives. Writes then avoid waiting on emergency DDL right at the period rollover.

Illustrative example for monthly RANGE:

```sql
-- Illustrative PostgreSQL declarative partitioning syntax
CREATE TABLE events_2026_08
PARTITION OF events
FOR VALUES FROM ('2026-08-01') TO ('2026-09-01');
```

The bound includes the first day of August and excludes the first day of September. Confirm actual column type, timezone, and timestamp storage before choosing literals. This syntax is not universal across all engines.

### 4.2. ADD When a Default Partition Exists

A default partition can catch rows not matching any specific partition. When adding a new partition, rows belonging to the new bounds might already sit inside the default partition. Some engines require handling those rows first, or require scanning/checking constraints to guarantee no overlap.

Before running `ADD`:

1. Check whether the default partition contains values within the new range.
2. Count and inspect rows inside the default partition belonging to the new bounds.
3. Plan migration of those rows into the new partition.
4. Confirm bounds do not overlap existing partitions.
5. Verify indexes, constraints, and permissions on the new partition.

Never assume `ADD` is always an instant metadata operation. Moving rows out of a default partition or validating table-wide conditions can significantly increase duration and locking.

### 4.3. ADD Under Load: Minimizing Lock Duration

Perform heavy preparation prior to the partition switchover point: provision tablespaces/filegroups, build matching indexes, update statistics where appropriate, and validate data. Pick a low-traffic window for DDL, set short lock timeouts if supported by the engine, and monitor lock queues.

If DDL cannot acquire locks promptly, let it fail early and retry on schedule rather than waiting indefinitely and blocking incoming transactions behind it. Lock timeout, statement timeout, and retry behavior depend on the DBMS.

## 5. SPLIT: Dividing a Large Partition into Smaller Parts

### 5.1. When Is SPLIT Needed?

`SPLIT` is typically considered when a partition has grown too large, historical data needs finer periods, data distribution shifts, or separate storage tiers are desired. However, if a large partition still meets query and maintenance requirements, splitting does not automatically improve performance.

Before splitting, identify the concrete bottleneck: queries reading too many pages, lengthy index maintenance, difficult retention, oversized backups/restores, or a hot partition causing I/O contention. If the root cause is non-sargable predicates or stale statistics, splitting will not fix it.

### 5.2. Splits May Be Metadata-Only or Require Moving Rows

Behavior depends on the engine and boundary placement. If the new boundary falls inside a populated partition, the system may have to reclassify rows, rewrite pages, update indexes, and generate logs/WAL. Some platforms offer online algorithms or metadata optimizations in specific scenarios; others hold long locks or require substantial free space.

If a split carves out an empty partition beyond existing data bounds, the operation can be far cheaper than splitting down the middle of a populated partition. That is why pre-creating future partitions ahead of incoming data beats letting a default or active partition bloat.

### 5.3. Preparing Space and Logs

Before splitting a populated partition, estimate:

- Row count and total data size inside the partition.
- Temporary space needed to move or rebuild pages/indexes.
- Transaction log/WAL generation rate and available log space.
- I/O bandwidth and impact on concurrent reads/writes sharing storage.
- Replication lag or log-apply time on replicas.
- Index rebuild/validation and statistics update durations.

If the engine fully logs row movement, logs can grow faster than expected. Monitor log usage and replicas throughout; never start a large split when logs or storage are near capacity.

### 5.4. Splitting via Multi-Step Provisioning and Data Migration

When direct `SPLIT` holds locks or costs too much, a multi-step strategy can be used if the DBMS and data model permit:

1. Create target partitions or staging tables with matching schemas and constraints.
2. Copy subsets of data in bounded, rate-limited batches.
3. Synchronize ongoing changes occurring during the copy via CDC, triggers, or an engineered dual-write mechanism.
4. Verify row counts, keys, checksums, or aggregates per range.
5. Switch ownership/routing in a brief, controlled cutover step.
6. Stop writes to the old region, verify no in-flight write transactions remain, and finalize cutover.

This workflow is more complex than a single DDL statement and requires consistent synchronization design. Never improvise dual-writes without handling retries, event ordering, idempotency, and partial failures between targets. If completeness and consistency cannot be proven, use native engine mechanisms or execute within an appropriate maintenance window.

## 6. ATTACH: Binding a Staging Table as a Partition

### 6.1. When to Use ATTACH?

`ATTACH` is valuable when data is loaded and validated in a standalone table first, then brought into the partitioned structure. For example, a data team loads next month's events into a staging table, validates the data, builds indexes, and finally attaches the table as a partition.

The benefit is offloading bulk loading and validation from the live serving table. Final cutover can be brief if the engine only needs metadata verification or relies on pre-validated constraints. Still, `ATTACH` is not automatically free: the engine may scan the table to prove every row fits the partition bounds.

### 6.2. Preparing the Staging Schema

The staging table must match the parent table per engine requirements:

- Column count, column order, data types, collations, and generated columns.
- Nullability, defaults, and identity/generated behavior.
- `CHECK` constraints matching the partition bounds.
- Required indexes, including unique keys and partitioned indexes if applicable.
- Compression, tablespace/filegroup, permissions, triggers, and related policies.
- Foreign keys and dependencies that could block attaching or alter semantics.

Do not check column names alone. Differences in type, collation, precision, or constraints can cause `ATTACH` to fail or trigger unexpected conversions.

### 6.3. Loading and Validating Staging Before Attach

Recommended workflow:

1. Create the staging table with a compatible schema.
2. Load data in batches to control transaction logs, WAL, and I/O.
3. Build required indexes and constraints before attaching.
4. Verify every row satisfies partition bounds, with no disallowed `NULL`s or out-of-range values.
5. Check unique keys, duplicates, row counts, and control aggregates.
6. Update statistics if the engine does not handle it automatically or the workload needs fresh stats.
7. Run `ATTACH` in a short DDL step while monitoring lock waits and validation duration.

If data is loaded while the source continues changing, use a snapshot or CDC mechanism to ensure staging reflects exact state at attach time. Comparing before/after row counts alone is insufficient if two datasets can differ while matching in row count.

### 6.4. CHECK Constraints Can Avoid Validation Scans

Some DBMSs can skip the bound-validation scan if the staging table already has a proven `CHECK` constraint covering the exact partition range. Illustrative PostgreSQL example:

```sql
CREATE TABLE events_2026_08
(LIKE events INCLUDING DEFAULTS INCLUDING CONSTRAINTS);

ALTER TABLE events_2026_08
ADD CONSTRAINT events_2026_08_bound
CHECK (
    event_time >= TIMESTAMP '2026-08-01 00:00:00'
    AND event_time < TIMESTAMP '2026-09-01 00:00:00'
);

-- Load and validate data before attaching.
ALTER TABLE events
ATTACH PARTITION events_2026_08
FOR VALUES FROM ('2026-08-01') TO ('2026-09-01');
```

This PostgreSQL example must be adapted to your schema, `event_time` type, timezone, and version. The constraint must genuinely prove all rows fall within bounds; never add an unvalidated `CHECK` just to skip scans without verifying data. Index attachment and attach-time locking also depend on version and parent structure.

## 7. DETACH: Separating a Partition While Retaining Data

### 7.1. DETACH Differs from DROP

`DETACH` removes a partition from the parent structure while usually leaving the child table intact as an independent table. Data remains available for archival, export, backup, separate queries, or downstream processing. `DROP` partition removes both the partition and its data according to engine semantics.

Operational example: once data exceeds online retention, operators detach the oldest monthly partition, verify and move it to an archival tablespace, and only later decide whether to keep or delete it per retention policy.

### 7.2. Pre-DETACH Checks

- Do any queries, views, stored procedures, or applications reference the partition name directly?
- Do foreign keys, triggers, policies, permissions, or maintenance jobs depend on the parent table?
- Do global indexes or parent indexes need updating?
- Are active transactions reading/writing the partition, or are long-running snapshots open?
- Do replication/CDC subscribers still need to receive changes?
- Do backup/restore or retention policies require retaining the standalone table?

After detaching, applications querying the parent table no longer see rows in that partition. If historical access is still required, provide an explicit archive access path such as a union view, history table, or multi-source query.

### 7.3. DETACH CONCURRENTLY and Online Operations

Some DBMSs offer less-blocking detach variants or multi-phase partition separation. Supported PostgreSQL versions provide `DETACH PARTITION ... CONCURRENTLY`; SQL Server, Oracle, and other engines offer their own maintenance mechanisms. These variants have restrictions, intermediate states, and completion requirements if interrupted.

Never assume the keyword `CONCURRENTLY` means zero locking. DDL still needs metadata locks or synchronization steps; some forms cannot run inside a transaction block; default partitions, foreign keys, or partitioned indexes may restrict eligibility. Check exact version documentation and test under realistic load.

## 8. DROP: Removing Expired Partitions

### 8.1. Why Is DROP Partition Often Faster Than Bulk DELETE?

Deleting rows via `DELETE` logs each row change, updates indexes, generates vacuum/cleanup work, and holds locks across many rows or pages. Dropping a partition can remove a large storage unit via metadata or allocation-level operations, reducing work compared to row-by-row deletion.

Still, actual speed and log volume depend on the engine, storage, indexes, foreign keys, replication, and logging policy. `DROP` can still require DDL locks, metadata updates, global index maintenance, or waiting on older transactions.

### 8.2. Verify Retention Before Running DROP

Before deleting:

1. Verify the partition key and bounds of the target partition.
2. Confirm the retention cutoff in the right timezone and legal/business policy.
3. Check row count, min/max timestamps, and data origin.
4. Confirm required backups, archives, or replicas are complete and restorable.
5. Verify no applications or reports still need that data via the parent table.
6. Check foreign keys, global indexes, CDC, replication, and dependent jobs.
7. Establish a recovery plan if the wrong partition is targeted.

`DROP` generally cannot be rolled back cleanly once committed or DDL completes. When in doubt, detaching and holding the standalone table during a verification period is safer if architecture and policy allow.

### 8.3. DETACH Followed by DROP After a Grace Period

A two-phase retention strategy:

1. `DETACH` the expired partition from the active serving table.
2. Rename or move the table to an archive schema/tablespace.
3. Verify row counts, checksums, permissions, and historical queryability.
4. Retain for a policy-defined grace period.
5. `DROP` the standalone table once confirmed unneeded and backups are verified.

This preserves a recovery path if missing data or hidden dependencies surface. It also requires tracking storage usage so archived tables are not forgotten indefinitely.

## 9. Locks, Transactions, and Workload Impact

### 9.1. DDL Can Create Lock Queues

A DDL command may need a strong lock briefly to update metadata. If a long transaction holds an incompatible lock, DDL must wait. Meanwhile, new incoming transactions queue behind the waiting DDL, spiking latency even though the DDL itself has not started executing.

Monitor:

- DDL lock waits and blocking transactions.
- Transaction age and long-running queries.
- Number of blocked sessions and queue length.
- Deadlocks, timeouts, and retry rates.
- Lock acquisition time vs. actual execution time once locked.

If DDL waits beyond a threshold, cancel or time it out instead of waiting indefinitely. Identify the blocking transaction, let it finish or handle it per operational procedure, and retry under suitable conditions.

### 9.2. Long Transactions and Snapshots

Long-running transactions hold locks, snapshots, or old row versions, slowing cleanup and detach operations. In MVCC systems, long snapshots prevent vacuum/garbage collection from reclaiming dead versions; partition operations can create additional data needing cleanup.

Before maintenance, check transaction ages, idle-in-transaction sessions, replication slots, and snapshot consumers. Never kill application sessions arbitrarily; coordinate per policy to avoid rolling back critical work or failing active requests.

### 9.3. Differing DDL Transaction Semantics

Some DBMSs allow DDL inside transactions with rollback support; some commands or engines auto-commit; some concurrent operations cannot execute inside a transaction block; some commands have multi-phase states. Never assume `ADD`/`SPLIT`/`ATTACH`/`DETACH`/`DROP` share identical rollback semantics.

Confirm semantics for your exact engine/version, plan error recovery between phases, and mark points of no return. Never wrap a multi-step procedure in one giant transaction if doing so prolongs locks, swells logs, or is disallowed by the engine.

## 10. Indexes, Constraints, and Foreign Keys During Partition Changes

### 10.1. Local Indexes and Global Indexes

Local indexes align per partition; global indexes can span multiple partitions. During `ADD` or `ATTACH`, ensure the new partition has matching indexes. During `DETACH` or `DROP`, global indexes may require updates, rebuilds, or special maintenance.

Local indexes generally simplify independent partition operations, though multi-partition queries must combine results across indexes. Global indexes assist global lookups, yet make detaching/dropping partitions costlier since the index references rows across partitions.

Never assume engines create or maintain all indexes identically. Before `ATTACH`, verify required indexes, how the engine binds child indexes into the partitioned index, and when indexes become usable. Afterward, check index state, uniqueness, and execution plans.

### 10.2. Unique Constraints and the Partition Key

Some DBMSs require unique constraints or primary keys on partitioned tables to include the partition key so uniqueness can be checked locally across partitions. Other engines support global unique indexes differently. Exact rules depend on the platform.

If a table-wide unique key excludes the partition key, verify how the engine enforces uniqueness. Never drop constraints merely to get an attach to succeed if doing so compromises data integrity.

### 10.3. Foreign Keys and Cross-Partition Relationships

Foreign keys can restrict detach/drop operations or require reference updates. Check both incoming references into the partition and outgoing references from the partition to other tables. If archived data must preserve relationships, keep referencing tables intact, move relations into an archive schema, or adjust access paths carefully.

Avoid disabling constraints during maintenance without a plan to revalidate all data before re-enabling. Skipping validation can leave hard-to-detect orphan records.

## 11. Replication, CDC, Backups, and Downstream Systems

Partition changes affect replicas and downstream systems in different ways:

- Some replication mechanisms replicate DDL or metadata; others require schema changes to be applied separately on replicas.
- Moving rows during a split can generate heavy logs and lag replicas.
- CDC or logical decoding may emit DDL events, bulk row events, or require schema updates in consumers.
- Physical and logical backups may handle detached partitions/tables differently.
- ETL jobs, warehouses, search indexes, and reports may reference partition names or assume older layouts.

Before rollout, confirm schema-update ordering across primary and replicas, DDL apply compatibility, acceptable replication lag, slot/disk retention, and consumer handling. Afterward, verify replicas match in structure and state and consumers have not stalled or dropped data.

Never treat DDL completion on the primary as proof the entire system is done. A partition operation is stable only once replicas, CDC, backups, and downstream consumers are verified.

## 12. SQL Server Example: SWITCH and SPLIT Boundary

SQL Server provides `ALTER TABLE ... SWITCH` to move a partition or table between compatible objects as a metadata operation under specific conditions. Source and target tables must satisfy schema, index, constraint, partition alignment, and related requirements. It is not a generic command usable between arbitrary tables.

Conceptual example moving an old partition to an archive table:

```sql
-- Illustrative syntax; target table must be prepared with full compatibility.
ALTER TABLE dbo.Events
SWITCH PARTITION 1 TO dbo.Events_Archive;
```

Before running, verify the archive table is empty or in a valid state, indexes/constraints align, and the partition number is exact. `SWITCH` typically acquires schema/metadata locks for the duration of the operation; unmet preconditions fail the statement. Do not treat it as a lock-free online data move.

For partition functions, `SPLIT RANGE` adds a new boundary. Splitting a range already holding heavy data can force the engine to move rows between partitions and generate substantial logs. A common operational pattern keeps an empty boundary partition at the edge and splits the empty range to avoid moving live data. Verify partition states, filegroups, and `NEXT USED` requirements for your exact setup.

## 13. PostgreSQL Example: Attaching Staging Tables and Detaching Partitions

PostgreSQL declarative partitioning supports creating partitions directly or attaching standalone tables. For staging tables, a `CHECK` constraint proving bounds can avoid a full-table validation scan in supported cases.

Conceptual workflow:

```sql
-- 1. Create a staging table compatible with the parent table.
CREATE TABLE measurements_2026_08
(LIKE measurements INCLUDING DEFAULTS INCLUDING CONSTRAINTS);

-- 2. Constrain data within the exact partition interval.
ALTER TABLE measurements_2026_08
ADD CONSTRAINT measurements_2026_08_bound
CHECK (
    measured_at >= TIMESTAMP '2026-08-01 00:00:00'
    AND measured_at < TIMESTAMP '2026-09-01 00:00:00'
);

-- 3. Load data, verify, and build indexes before this step.

-- 4. Attach the partition to the parent table.
ALTER TABLE measurements
ATTACH PARTITION measurements_2026_08
FOR VALUES FROM ('2026-08-01') TO ('2026-09-01');
```

When removing a partition from the parent table, `DETACH` can be used with syntax and concurrency options supported by your version:

```sql
ALTER TABLE measurements
DETACH PARTITION measurements_2026_01;
```

Supported versions offer `DETACH PARTITION ... CONCURRENTLY` with specific preconditions and limits. Check your PostgreSQL version, partition state, transaction blocks, default partition, and foreign keys before using it. Once detached, the child table remains as a standalone table; queries on the parent no longer read its data automatically.

These examples illustrate the operational flow only. Verify version documentation, permissions, indexes, triggers, constraints, and lock levels before applying in production.

## 14. Process for Executing Partition Maintenance Under Load

### Phase A — Assessment and Planning

1. Define the objective: create new partition, split old data, attach staging, detach for archival, or drop expired data.
2. Verify bounds, partition key, default partition, and row counts in the affected range.
3. Inspect execution plans and workload to identify hot partitions and affected queries.
4. Check long transactions, lock waits, indexes, constraints, foreign keys, and dependencies.
5. Estimate I/O, CPU, log/WAL, temp space, storage headroom, and replication capacity.
6. Confirm backup/restore, CDC, and rollback procedures.
7. Verify online limits of the exact engine/version in a test under comparable load.

### Phase B — Off-Cutover Preparation

1. Create future partitions or staging tables.
2. Align schemas, `CHECK` constraints, and indexes.
3. Load data in bounded batches, avoiding massive transactions.
4. Verify row counts, min/max partition keys, duplicates, constraints, and checksums/aggregates.
5. Update appropriate statistics and verify plans for key queries.
6. Prepare DDL scripts, timeouts, abort criteria, and owners.

### Phase C — Controlled Cutover

1. Pick a low-traffic window or quiet interval on the target partition.
2. Confirm no abnormal blocking transactions exist.
3. Execute one DDL operation at a time; avoid running competing splits/attaches/drops that saturate I/O.
4. Use appropriate lock/statement timeouts where supported by the engine.
5. Monitor lock acquisition time, blocked sessions, log/WAL, I/O, CPU, and replication lag.
6. If any predefined threshold is breached, halt or abort per engine semantics; never press on solely because work already started.

### Phase D — Verification and Completion

1. Re-read partition metadata and bounds.
2. Confirm data sits in the right partition; check row counts and control aggregates.
3. Verify indexes are usable, constraints valid, and foreign keys and permissions intact.
4. Run representative queries and inspect execution plans to confirm partition pruning.
5. Check latency, throughput, lock waits, I/O, log growth, and replication lag.
6. Confirm CDC, backups, and downstream consumers are synchronized.
7. Document timestamps, actions, row counts, lock durations, outcomes, and any anomalies.

## 15. Monitoring and Abort Thresholds

Establish thresholds before starting changes. Exact thresholds must reflect SLOs and system capacity rather than a universal number across environments.

| Monitoring Group | Warning Signals | Action When Threshold Breached |
|---|---|---|
| Locking | DDL waiting long, rising blocked sessions, growing lock queue | Abort/timeout DDL, identify blocker, retry after short transactions clear |
| Latency | Abnormal spike in query p95/p99 | Pause next steps, identify affected partition/index |
| Throughput | Drop in completed transactions | Throttle batch speed or defer heavy actions |
| CPU and I/O | Elevated CPU, read/write latency, or queue depth | Reduce parallelism/batch size, wait for load to drop, or reschedule |
| Log/WAL | Rapid log growth risking disk exhaustion | Pause work, inspect checkpoints/backups/consumers per engine |
| Replication/CDC | Rising lag, retained log slots, lagging consumers | Halt further changes, restore apply capacity, and verify data |
| Storage | Free space drops below reserve margin | Do not start new splits/rebuilds; free or expand space per procedure |
| Correctness | Mismatched row counts, bounds, checksums, or constraints | Halt rollout, preserve source data, and run reconciliation/recovery |

Do not watch averages alone. A DDL waiting on a lock for a few seconds can cause a long latency tail for many requests; monitor p95/p99, block durations, and affected session counts.

## 16. Rollback Plans and Error Handling

Rollback depends on the operation:

- **ADD partition:** if empty or receiving no writes yet, detach/drop the new partition per procedure. If data has arrived, determine where to migrate rows before removing it.
- **ATTACH partition:** can be detached back if engine conditions permit, though writes hitting the partition post-attach and new dependencies must be reconciled.
- **DETACH partition:** can be re-attached if data, bounds, schema, and indexes still match. While detached, applications might have written elsewhere; reconcile before re-attaching.
- **SPLIT:** if rows moved, rollback may require merging/moving data back or restoring from backup; never assume a single `ROLLBACK` suffices.
- **DROP partition:** once data is deleted and DDL committed, recovery typically requires restoring from backup/archive or a replica. This is why retention checks and detaching first when uncertain are vital.

Before execution, identify commit points, transactional DDL support, data generated during cutover, and handling of in-flight requests. A sound rollback restores structure, data, indexes/constraints, and application access paths.

## 17. Common Mistakes

- **Waiting until a partition runs out of space/range before creating the next:** emergency DDL during peak hours blocks writes or dumps rows into the default partition.
- **Assuming `ADD` is always metadata-only:** default partitions or validation can force scans or row movement.
- **Running `SPLIT` on a hot partition without estimating logs:** saturates I/O, fills logs, and lags replicas.
- **Running `ATTACH` on staging without a bound constraint:** forces a full-table validation scan or fails.
- **Checking row counts only:** two distinct datasets can match in row count; verify keys/ranges and checksums/aggregates.
- **Ignoring indexes and unique constraints:** partition attaches cleanly yet indexes are missing, unusable, or uniqueness breaks.
- **Confusing `DETACH` with `DROP`:** detach preserves a standalone table; drop deletes data.
- **Assuming `CONCURRENTLY` means lock-free:** online operations still include locking phases and restrictions.
- **Running multiple heavy DDLs concurrently:** competing I/O, logs, and metadata raise system-wide risk.
- **Ignoring long transactions:** old transactions block DDL or stall cleanup.
- **Forgetting replicas and CDC:** primary finishes while downstream lags in schema or data.
- **Lacking a recovery plan:** `DROP` or data-moving splits are hard to reverse after commit.
- **Skipping partition pruning checks:** new layout looks right yet queries still scan many partitions due to predicates or stale stats.

## 18. Operational Checklist

### Before the Operation

- [ ] Confirmed exact table, partition, bounds, and partition key.
- [ ] Explicitly confirmed whether operation is `ADD`, `SPLIT`, `ATTACH`, `DETACH`, or `DROP`.
- [ ] Checked default partition, overlaps, and out-of-range data.
- [ ] Evaluated schema, indexes, constraints, foreign keys, and dependencies.
- [ ] Checked long transactions, lock waits, and current load.
- [ ] Estimated storage, log/WAL, I/O, CPU, and replication capacity.
- [ ] Confirmed backups, CDC, downstream consumers, and rollback plan.
- [ ] Tested the procedure on the exact engine version with comparable data/load.

### During the Operation

- [ ] Execute one DDL at a time in the approved order.
- [ ] Monitor lock waits, blocked sessions, latency, and throughput.
- [ ] Monitor CPU, I/O, log/WAL, storage, and replication lag.
- [ ] Abort upon breaching thresholds or detecting data discrepancies.

### After the Operation

- [ ] Partition metadata and bounds are accurate.
- [ ] Row counts, key ranges, and data checks pass.
- [ ] Indexes are usable; constraints and foreign keys are valid.
- [ ] Representative queries exhibit proper partition pruning.
- [ ] Latency, throughput, I/O, and replication return to steady levels.
- [ ] CDC, backups, and downstream systems are synchronized.
- [ ] Recorded outcomes and completion timestamps.

## 19. Self-Check Exercises

**Exercise 1.** A monthly RANGE-partitioned table is approaching a new month. Why should the new partition be created before next month's data arrives?

*Hint:* Avoids emergency DDL under peak load, lowers risk of writes hitting the default partition or failing, and allows preparing indexes/constraints upfront.

**Exercise 2.** A large partition needs to be split in two. Which factors determine whether `SPLIT` will heavily impact the workload?

*Hint:* Row count, boundary placement, volume of rows moved, local/global indexes, transaction log/WAL, I/O, locks, temp space, and replication lag.

**Exercise 3.** A staging table gets a bound-matching `CHECK` constraint before `ATTACH`. What is the benefit and what must be verified?

*Hint:* Some engines can use the constraint to skip the bound-validation scan. Confirm the constraint is truly accurate, no rows violate it, schema/indexes align, and version-specific behavior matches.

**Exercise 4.** Why is `DETACH` usually safer than `DROP` when operators are unsure whether data is still needed?

*Hint:* `DETACH` typically preserves data in a standalone table for archival, inspection, or re-attaching; `DROP` deletes data and may require backup restoration if mistaken.

**Exercise 5.** DDL is waiting on a lock and blocked requests are piling up rapidly. What should be done?

*Hint:* Enforce predefined timeouts/thresholds, abort the DDL if exceeded, identify the blocking transaction, and retry under suitable conditions. Never let DDL wait indefinitely and build a lock queue.

**Exercise 6.** After `ATTACH`, monthly queries still scan multiple partitions. What should be checked?

*Hint:* Bounds, partition key type and timezone, predicate sargability, plans/pruning, statistics, and child partition structure.

## 20. Key Optimization Takeaways

Maintaining partitions under load combines metadata, data, locks, indexes, transaction logs, and workload behavior. Pre-creating future partitions via `ADD` avoids emergency work; `SPLIT` demands assessing row movement and log pressure; `ATTACH` works best when staging is prepared and proven within bounds; `DETACH` retains data for follow-up; `DROP` should only run after verifying retention and recoverability.

Before every change, verify exact engine/version behavior, lock durations, I/O volume, and replica/CDC impact. During execution, watch lock queues, latency, throughput, logs/WAL, and replication lag with clear abort thresholds. Afterward, confirm bounds, data, indexes, constraints, and partition pruning. Consider maintenance complete only once both data integrity and workload performance are verified.
