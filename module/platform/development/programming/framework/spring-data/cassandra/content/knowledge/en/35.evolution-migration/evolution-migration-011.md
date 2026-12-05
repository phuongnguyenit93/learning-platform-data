# Backups, Result Verification, and Recovery Plans When Migration Fails

## 1. Problem: A Successful Schema Transition Does Not Mean Data Is Safe

In **Spring Data Cassandra**, modifying entities, repositories, `CassandraTemplate`, or CQL queries often entails altering Apache Cassandra table structures. Cassandra is designed around **query patterns**: the partition key determines where data is distributed, and clustering keys determine ordering within a partition. Consequently, changing read requirements can force an application to create a new table and migrate records onto a new key.

A migration can "finish running" and still be broken:

- The target table has all the rows, yet some sit in the wrong partition due to miscalculating the date or tenant.
- Newer data was overwritten by a backfill reading before the latest updates, leaving target values older than the source.
- Backfill dropped TTLs, turning nearly expired records into data retained far longer than intended.
- Two application versions are concurrently reading and writing under conflicting rules.
- Reads succeed on a small partition yet fail or stall under real paging, consistency levels, and production load.
- The old table was dropped before testing restore from backup.

Safe transitions require **three coordinated mechanisms**:

1. **Recoverable backups:** capture data, schemas, and artifacts needed to rebuild a consistent state.
2. **Result verification:** prove that data and queries in the new table satisfy business invariants—never just count total rows.
3. **Failure recovery plans:** know when merely flipping reads back to the old table works, when reverse data synchronization is needed, and when restoring from backup is mandatory.

This lesson belongs to the **Evolution and Migration** chapter and applies to services using Spring Data Cassandra with repositories, `CassandraTemplate`, and CQL queries. Illustrated commands are operational in nature; verify them against your **actual Cassandra version, driver, and cluster configuration** before running.

## 2. Running Example: Changing the Partition Key to Partition by Day

### 2.1. Old Table

An order service currently queries all orders of a customer inside one partition:

```sql
CREATE TABLE commerce.orders_by_customer (
    customer_id text,
    created_at  timestamp,
    order_id    uuid,
    status      text,
    total       decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

`customer_id` is the partition key; `created_at` and `order_id` are clustering columns. When a customer accumulates huge order volumes, the partition grows large and hurts latency, compaction, or paging. One evolution path is splitting partitions by day.

### 2.2. New Table

```sql
CREATE TABLE commerce.orders_by_customer_day (
    customer_id text,
    order_day   date,
    created_at  timestamp,
    order_id    uuid,
    status      text,
    total       decimal,
    PRIMARY KEY ((customer_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The new partition key is **(customer_id, order_day)**. To derive `order_day` deterministically, specify computing the UTC date from `created_at`:

```java
LocalDate orderDay =
    createdAt.atZone(ZoneOffset.UTC).toLocalDate();
```

If part of the application computes the date in the host server's local time zone, rows near `00:00` can land in different partitions. Test month-end, year-end, and DST transition timestamps in regions observing daylight saving time.

The new table's repository must query with both partition key components, for example:

```sql
SELECT created_at, order_id, status, total
FROM commerce.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?;
```

An API needing to read **multiple days** must query the appropriate daily partitions and aggregate results per the application contract; do not assume you can keep the old single-`customer_id` query unchanged.

### 2.3. Invariants to Preserve

For every order within migration scope, after transition the following must hold:

- Logical identity `(customer_id, created_at, order_id)` is unique per source data.
- `order_day = UTC_DATE(created_at)`.
- `status`, `total`, and business attributes migrate accurately, including `null` per convention.
- Updates and deletes occurring during migration are neither lost nor overwritten by stale copies.
- TTL/retention rules preserve the **expiration instant** rather than unintentionally extending lifetime.
- Day-partitioned query APIs return complete records, proper sort order, and paging per the new contract.
- Verification is repeatable and traceable to the release and dataset under comparison.

These are **acceptance criteria** to write down before creating the new table. "Zero CQL errors" is not completion criteria.

## 3. Distinguishing Backups, Migration Copies, and Replicas

Three concepts are easily confused:

| Concept | Purpose | Why Is It Insufficient for Recovery? |
| --- | --- | --- |
| **Cassandra replicas** | Increase availability and meet consistency for live data | Bad writes, bad deletes, and tombstones replicate across replicas |
| **New table / dual-write** | Transition query model, maintaining data in two schemas during transition | Bugs in backfill or dual-write can corrupt both tables |
| **Independent backup** | Preserve a recoverable point-in-time copy protected from accidental deletes/edits | Requires schemas, metadata, restore procedures, and real restore tests |

**Replication factor is not a backup policy.** A table with RF=3 can still suffer logical data loss if the application writes corrupted data to all three replicas. Conversely, backups sitting only on the running node's local disk do not protect against node destruction, volume loss, or datacenter outages.

### 3.1. RPO and RTO

Agree on these targets before migrating:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, e.g., "zero lost confirmed orders" or "at most an approved time window."
- **RTO (Recovery Time Objective):** time to restore business service after an incident, accounting for downloading backups, rebuilding schemas, replaying changes, validating, and switching routing.

Zero RPO cannot be achieved solely from a pre-migration snapshot if live writes continue during migration. Avoiding loss of acknowledged writes requires a replayable change log/stream, or a **controlled write-pause window** at the data cutover point with verification.

## 4. Backing Up Cassandra Before Transitioning

### 4.1. SSTable Snapshots via `nodetool`

Cassandra supports node-level SSTable snapshots. You can snapshot the source table before cutover:

```text
# Illustrative commands on a Cassandra node; check nodetool help for your version.
nodetool snapshot -t before_orders_day -cf orders_by_customer commerce

# Check snapshots visible on that node.
nodetool listsnapshots
```

In many Cassandra versions, `nodetool snapshot` creates hard links to SSTables and normally flushes memtables beforehand unless configured not to flush. A snapshot lives on **that specific node and its data directory**; the command itself does not copy data off-node to safe storage.

For multi-node clusters, execute the snapshot plan across **all required cluster nodes**, collecting all data segments and metadata per topology/replication. Never treat one node's snapshot as a complete cluster backup. A multi-node snapshot sweep is also **not an instantaneous cluster-wide atomic snapshot** while writes continue.

In production workflows:

1. Check disk capacity and compaction state before snapshotting; hard links retain old SSTables and increase disk usage while compaction runs.
2. Record tag, keyspace/table, start/end times, node, datacenter, Cassandra version, topology, and keyspace replication.
3. Take snapshots per runbook aligned with replica distribution.
4. Copy snapshot contents and required metadata to **off-cluster** backup storage with separate permissions and retention policies.
5. Compute file checksums and verify after upload; apply appropriate encryption, access controls, and versioning/immutability locks.
6. Test restoring into an isolated environment before allowing old-table deletion.

Never delete local snapshots right after an upload reports success. Prune local snapshots per policy only after verifying off-cluster backups, copy counts, and disk capacity.

### 4.2. Protecting Schemas and Dependent Metadata

SSTable snapshots **do not replace** schema configuration backups and cluster rebuild capability. Preserve:

- CQL definitions for keyspaces, replication, tables, primary keys, clustering orders, default TTLs, indexes, materialized views, and related user-defined types.
- Compatible versions of migrations/schemas, application, Cassandra, drivers, and restore tools.
- Topology/datacenter layout, RF, and node/token details where needed by your recovery strategy.
- Secured roles, permissions, and credential provisioning procedures; **never place secret passwords inside backup manifests**.
- Snapshot metadata, checksums, object storage paths, encryption key references, retention period, and owners.
- Backfill/dual-write checkpoints and change-mutation logs.

With `cqlsh`, export schema descriptions alongside backups:

```text
DESCRIBE KEYSPACE commerce;
DESCRIBE TABLE commerce.orders_by_customer;
```

`DESCRIBE` is a `cqlsh` command, not driver-executed CQL. You can query metadata directly from `system_schema`:

```sql
SELECT column_name, kind, position, type, clustering_order
FROM system_schema.columns
WHERE keyspace_name = 'commerce'
  AND table_name = 'orders_by_customer';
```

Verify exported CQL schemas against original migration files. If data backups survive while old schemas, table UUIDs, UDTs, or versions mismatch, recovery can fail or misinterpret data.

### 4.3. Incremental Backups and Commit Logs: Limitations to Understand

Beyond snapshots, Cassandra supports incremental backups of newly flushed SSTables when enabled. **Incremental backups do not automatically provide point-in-time recovery**: they do not provide a globally ordered application transaction stream and do not automatically contain every recent mutation still sitting in memtables/commit logs at an arbitrary instant.

If a low RPO is required, you may need to combine snapshots, incremental SSTable backups, properly configured commit log archiving/replay, and business change logs/CDC. Any point-in-time recovery procedure must be validated for your **exact Cassandra version**; never assume having commit log files lets you replay safely across arbitrary schemas and topologies.

Certain migration changes (such as changing partition keys, splitting/merging columns, or deriving `order_day`) are **logical transformations** that cannot be recovered merely by loading old SSTable bytes into a different-schema table. In such cases, restore source data under a compatible schema first, then re-run the verified transformation.

### 4.4. Backup Manifest Template

Store a secret-free manifest alongside the backup:

```yaml
release: orders-day-v2
cluster: example-cluster
keyspace: commerce
source_table: orders_by_customer
snapshot_tag: before_orders_day
snapshot_scope: all-required-nodes
schema_revision: v1
backup_storage: restricted-off-cluster-location
checksums: verified
cutover_checkpoint: not-yet-established
restore_test: pending
```

These values illustrate structure only. Real manifests need node/SSTable/checksum lists and concrete recovery details; never write `checksums: verified` without storing verification evidence.

## 5. Migration Plan with Stop Gates and Rollback Criteria

A controllable roadmap:

```mermaid
flowchart TD
    A[Define RPO/RTO and invariants] --> B[Back up source + verify restore]
    B --> C[Create new table and matching entity/repository]
    C --> D[Enable dual-path updates or change capture]
    D --> E[Checkpointed, load-throttled backfill]
    E --> F[Reconcile data and queries]
    F --> G{Meets acceptance thresholds?}
    G -- No --> R[Keep source authoritative; fix and re-backfill]
    G -- Yes --> H[Feature-flagged read cutover]
    H --> I[Monitor, continuous reconciliation]
    I --> J{Stable through observation window?}
    J -- No --> K[Revert to source if still synced]
    J -- Yes --> L[Finalize cutover; retain source and backups per policy]
```

This sequence emphasizes **reversibility**. The source table stays authoritative during initial phases; never drop the old table just because a few queries on the new table succeed.

### 5.1. Preflight

Before running backfill:

- Freeze source/target schema versions for the release and record migration checksums.
- Define owners and permissions for runtime, backfill, and schema-migration accounts; runtime must not hold DDL privileges.
- Inspect topology, RF, consistency levels, node/replica health, disk space, compaction, and p95/p99 latency baselines.
- Estimate partition counts, data volume, bandwidth, backfill speed, dual-write cost, TTLs, and tombstones.
- Choose the source of truth for live updates, deletion markers, and detection of split-brain/half-failed writes.
- Define safe checkpoints, pause conditions, and resumption behavior if the backfill process is killed.
- Verify off-cluster backups and execute at least one credible restore test before cutover.

### 5.2. Dual-Write Is Not a Multi-Table Transaction

One transition pattern writes to both old and new tables concurrently. However, two writes emitted by the application **do not form an atomic business transaction spanning all partitions/tables** simply by sitting inside one Spring service or running back-to-back.

Consider three outcomes to handle:

| Old Table Write | New Table Write | Meaning |
| --- | --- | --- |
| Succeeded | Succeeded | Both write paths reported success for this request; still check consistency/semantics |
| Succeeded | Failed | New table lacks the change; requires idempotent retry or reconciliation |
| Failed | Succeeded | New table holds a change missing from the authoritative source; reconcile per source-of-truth rules |

Timeouts are trickier: a missing client response **does not prove** the write failed to apply. Cassandra applies writes by timestamp and consistency; retries or backfills can beat or lose to each other via last-write-wins. A backfill write arriving later with a newer timestamp can **overwrite** a live update in the target even though it holds an older business value.

Hence you need a concrete strategy: idempotent keys, versioned/event-based change capture, business-ordered updates/deletes, reconciliation, and checkpoints. Without reliable change capture, a more verifiable option is **pausing or restricting writes during a final lock window**, draining remaining deltas, reconciling, and then cutting over.

Never treat `LOGGED BATCH` as a general multi-table transaction or substitute for ordering, consistency, and business rollback controls. If using Cassandra CDC, verify that it is enabled, how it is consumed, retention, completeness, and replayability in your actual design; CDC is not automatically active for every table.

### 5.3. Distributed-Friendly Backfill

Backfill must read the source through a mechanism covering every partition without triggering `ALLOW FILTERING` or ad-hoc scans in an online request. Depending on scale, plan token ranges, use approved bulk/data pipelines, or use a reliable business partition-key catalog.

When writing the target table:

- Compute `order_day` in UTC deterministically.
- Use the idempotent key `(customer_id, order_day, created_at, order_id)`.
- Cap concurrency, page sizes, read/write rates, and retries.
- Track progress in resumable work units (token range/partition + accurate checkpoints).
- Account for remaining TTLs, tombstones, deleted rows, and update rules.
- Avoid `COUNT(*)` across the entire table on the hot path to gauge progress; use job metrics, partition manifests, and controlled reconciliation.

**Subtle trap:** if a source record has 30 minutes of TTL left and backfill resets a 30-day TTL or drops TTL entirely, target data outlives policy. Preserve expiration instants per required semantics. For deleted records, a stale snapshot row can resurrect deleted data unless tombstones/versions and newer updates are handled.

## 6. Data Verification: Layered Checks Beyond Row Counts

No single count can replace full-migration correctness checks. Layer checks from cheap to deep using **the exact same time/checkpoint scope**.

### 6.1. Layer 1 — Schema and Permissions

After creating the new table:

- Cross-check column names, CQL types, partition/clustering keys, and ordering against the Java entity.
- Confirm keyspace, replication, default TTL, compaction, and related schema options.
- Exercise the real runtime role via repository or `CassandraTemplate` for permitted reads/writes; confirm that role cannot execute DDL.
- Verify schema agreement via appropriate tooling/driver mechanisms before routing new traffic.
- Run integration tests for queries supplying the full partition key `(customer_id, order_day)`.

A schema mismatch is a hard **blocker** for cutover even if data was copied.

### 6.2. Layer 2 — Business-Meaningful Grouped Counts

A helpful verification is counting orders per customer and UTC day. However, Cassandra is not an arbitrary SQL analytics engine: never run cluster-wide `GROUP BY` or `COUNT(*)` through a repository just to verify a migration.

Instead, a reconciliation job reads the source through a controlled scan, emitting:

```text
(customer_id, UTC_DATE(created_at)) -> source_count
```

and reads each daily partition in the target table to obtain:

```text
(customer_id, order_day) -> target_count
```

The two sets are comparable only when scoped to **the exact same dataset at a checkpoint**. If the source continuously accepts new writes, before/after counts legitimately diverge. Freeze the scope or use watermarks/versions alongside a delta log.

### 6.3. Layer 3 — Per-Key and Value Reconciliation

Define a normalized logical record:

```text
Identity = (customer_id, created_at, order_id)

CanonicalValue = (
    identity,
    status,
    decimal_value(total),
    expiry_policy
)
```

For each customer/day (or token-range batch):

1. Read source records within checkpoint scope and convert to `CanonicalValue`.
2. Read the corresponding target partition and convert to the same shape.
3. Compare **key sets**, flagging missing, extra, and duplicate keys.
4. For matching keys, compare `status`, `total`, `null` rules, TTL/expiration, and versions.
5. Persist a reconciliation report with checkpoint, timestamp, error counts, and checksums; store anomalous key lists securely for targeted repair.

For monetary values, `BigDecimal("20.0")` and `BigDecimal("20.00")` are numerically equal yet have different string representations/scales. Define canonicalization by **business meaning**, rather than hashing raw `toString()` when equivalent formats differ.

For `timestamp`, avoid inconsistent rounding between Java `Instant` and CQL storage precision. Normalize to Cassandra's precision before comparing.

### 6.4. Layer 4 — Query, Sort Order, and Paging Tests

Illustrative CQL for both read paths:

```sql
-- V1: all orders in one customer partition.
SELECT created_at, order_id, status, total
FROM commerce.orders_by_customer
WHERE customer_id = ?;

-- V2: partition for the exact customer and day.
SELECT created_at, order_id, status, total
FROM commerce.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?;
```

Tests must verify:

- Orders just before/after `00:00` UTC land in the right daily partition.
- Separate customers never leak into each other's results.
- `created_at DESC` ordering matches each partition's contract; multi-day APIs merge cleanly.
- Small page sizes neither drop nor duplicate rows on stable datasets.
- `WHERE` predicates include the full partition key; never use `ALLOW FILTERING` to patch over a mismatched schema.
- Production consistency levels deliver expected replica availability and latency in test environments.

Cassandra paging states are bound to specific queries and parameters. Never carry a paging state from an old-table query to a new-table query or assume cursors across two schemas are interchangeable; APIs need a cursor reset/translation policy at cutover.

### 6.5. Layer 5 — Operational Checks

To verify migration does not degrade performance:

| Group | Metrics | When to Pause/Throttle? |
| --- | --- | --- |
| Backfill | Partitions/s, rows/s, backlog, checkpoint age | Queues climb steadily or progress stalls |
| Cassandra client | Request latency, timeouts, retries, in-flight pool | Sharp rise above baseline/SLO |
| Cluster | CPU, disk, compaction, dropped messages, pending tasks | Cluster low on capacity or prolonged compaction backlog |
| Data correctness | Missing/extra/mismatch counts, sync lag | Drift breaches defined threshold |
| API | Error rate, p95/p99, paging failures | User impact or SLO breach |

Never rely solely on `nodetool status` to declare the "cluster healthy." Nodes being `UP` does not prove new partitioned queries perform well under load.

## 7. Application Reconciliation Test Example

An integration reconciliation check can run against a fixed sample fixture. Use dedicated Spring Data repositories per entity/schema or `CassandraTemplate`, avoiding mapping one Java entity simultaneously to two tables with different primary keys.

Suppose the fixture is:

| customer_id | created_at UTC | order_id | Status |
| --- | --- | --- | --- |
| KH-01 | 2026-02-28 23:59:59 | UUID-A | PAID |
| KH-01 | 2026-03-01 00:00:01 | UUID-B | NEW |
| KH-02 | 2026-03-01 00:00:01 | UUID-C | PAID |

After backfill finishes, at a minimum:

- `(KH-01, 2026-02-28)` contains `UUID-A`.
- `(KH-01, 2026-03-01)` contains `UUID-B`.
- `(KH-02, 2026-03-01)` contains `UUID-C`.

A test pattern independent of read order:

```java
@Test
void migrationDistributesOrdersIntoCorrectUtcDayPartitions() {
    // Fixture already prepared using V1 repository in test Cassandra.
    migrationBackfill.runForTestFixture();

    List<OrderByCustomerDay> feb28 =
        dayRepository.findByKeyCustomerIdAndKeyOrderDay(
            "KH-01", LocalDate.parse("2026-02-28")
        );

    List<OrderByCustomerDay> mar01 =
        dayRepository.findByKeyCustomerIdAndKeyOrderDay(
            "KH-01", LocalDate.parse("2026-03-01")
        );

    assertThat(feb28)
        .extracting(row -> row.getKey().getOrderId())
        .containsExactly(uuidA);

    assertThat(mar01)
        .extracting(row -> row.getKey().getOrderId())
        .containsExactly(uuidB);
}
```

`OrderByCustomerDay`, `dayRepository`, and `migrationBackfill` are the expected components in this example, implemented to match the v2 schema. This test checks only one slice; a real suite must add post-backfill updates, deletes, TTLs, retries, and paging.

### 7.1. Intentional Fault Injection

A reliable test suite should simulate:

1. **Stopping the job after one batch:** re-running produces no bad outputs and does not overwrite newer updates.
2. **V2 write failure while V1 succeeds:** error signals fire and reconciliation converges both tables.
3. **Retrying after an ambiguous timeout:** business side effects are never doubled.
4. **Updating/deleting orders mid-backfill:** target reflects latest state per published rules.
5. **Cross-timezone boundaries:** orders near UTC midnight land in the exact right partition.
6. **Half-applied schema changes:** new app cannot cut over while target table is unready.
7. **Node loss or reduced replica availability:** system pauses/throttles per thresholds without masking consistency errors.
8. **Restoring from backup into an isolated environment:** data and CQL actually work end-to-end.

Single-node Testcontainers suits basic mapping, CQL, and backfill tests. Testing quorums, failed replicas, and distributed performance requires a multi-node environment with representative topology/RF.

## 8. Recovery Plans When Migration Fails

Not every failure requires SSTable restoration. Reversibility depends on **when cutover occurred** and which table still holds the most complete dataset.

| Failure Timing / Scenario | Which Data Source Remains Trustworthy? | Priority Safe Action |
| --- | --- | --- |
| Backfill incomplete, reads not switched | V1 remains authoritative | Stop/throttle backfill, fix bug, resume from checkpoint |
| V2 has drift while dual-write active and V1 complete | V1 remains current | Disable V2 reads, reconcile deltas, fix/repair V2 |
| Reading V2 while still writing fully to V1 | V1 remains up to date | Flip read flag back to V1 after verifying sync and API contract |
| Stopped writing V1; only V2 receives new writes | V1 is **stale** | Do not switch straight back to V1; run controlled reverse sync/replay |
| Migration corrupted or deleted source data | Requires backups + matching change logs | Isolate blast radius, choose restore point, restore, and reconcile |
| Wrong role/permissions or incomplete schema | Data may still be intact | Fix permissions/schema/deploy; inspect before deciding to restore |
| Latency spike from hot partition | Data may still be accurate | Throttle load/backfill; investigate query/partition and cluster health |

**Code rollback** and **data recovery** are not the same operation. A feature flag flipping reads back is only safe when the target fallback table holds every change from the period the new table served traffic.

### 8.1. Failure Before Cutover

If V1 still receives all authoritative writes and V2 is only backfilling:

1. Stop backfill or switch to read-only/no-write mode.
2. Record final checkpoints, errors, and unverified batches.
3. Confirm V1 is unaffected; verify key queries and metrics.
4. Fix the transformation logic or clean bad V2 rows within the identified scope.
5. Re-run idempotent ranges and reconcile from checkpoint.

In this scenario, there is no need to restore snapshots just because V2 is wrong. V1 remains the accurate source.

### 8.2. Failure After Switching Reads to V2

If both V1 and V2 still received complete updates:

1. Stop routing further traffic to V2.
2. Inspect sync lag, unprocessed events, and V1 completeness.
3. Revert the read path to V1 via feature flag/controlled rollout.
4. Reconcile whatever bug affected V2 before attempting cutover again.

If V1 writes were already disabled earlier, step 2 **must** perform reverse sync, log replay, or another mechanism to bring new mutations back to V1. Simply flipping a config flag back to the old table at that point would "lose" post-cutover orders even though they exist in V2.

### 8.3. Failure After Deleting or Corrupting the Source

This is when restore must be considered:

1. **Isolate the faulty writer:** halt migration jobs or misbehaving writers; consider freezing partial writes to stop further corruption.
2. **Preserve evidence:** retain logs, checkpoints, schema metadata, SSTables, and discovery timestamps.
3. **Determine the recovery point:** most recent verified snapshot or backup set, plus deltas/commit logs/events if reliably replayable.
4. **Restore into an isolated environment** or a target designed to avoid overwriting newer records.
5. **Verify schema and data:** check partitions, TTLs, tombstones, update/delete states, business correctness, and read consistency.
6. **Replay post-snapshot changes** in proper order and semantics to hit committed RPO.
7. **Restore traffic after passing gates:** reopen APIs only once outputs and latency pass, keeping rollback ready if issues appear.

Never load old SSTables directly into a live table receiving new writes without analyzing timestamps, tombstones, TTLs, and schemas. Restored cells may win or lose against new writes unexpectedly, and restoring can accidentally resurrect deleted rows.

## 9. Practicing Snapshot Restores in an Isolated Environment

Node snapshots are SSTable files and must be restored in a version-appropriate way. A principled safe procedure:

### Step 1 — Stand Up a Compatible Environment

Use an isolated restore cluster with matching Cassandra/tooling versions, exact keyspaces/schemas, and evaluated replication settings. Never let production jobs or backfills connect to this cluster automatically.

### Step 2 — Inspect the Backup

Read the manifest, node list, snapshot timestamp, schema structure, and checksums. Download SSTables from off-cluster storage and verify integrity. If files are missing or schemas mismatch, mark the restore incomplete; never approve cutover based on incomplete restore tests.

### Step 3 — Recreate the Source Schema

Restore the table schema **matching the backup version**. To move to V2 schema, restore V1 in a compatible environment first and then run the logical V1 -> V2 migration; merely renaming a table will not make SSTable bytes match new partition/clustering keys.

### Step 4 — Load SSTables Using the Right Tooling

Depending on your scenario and Cassandra version, use an `sstableloader`-based workflow to bulk-load SSTables into the target cluster, or a controlled node-local SSTable recovery procedure suited to the topology (potentially involving `nodetool refresh`). Each method has distinct preconditions; **never** copy files into an arbitrary node's data directory and assume the driver will read them properly.

Follow the restore documentation for your running Cassandra version, including keyspace/table directory layouts, SSTable formats, file permissions, schemas, and version compatibility. Replacing a node, building a new cluster, and restoring a single table typically involve different steps.

### Step 5 — Verify Restore from the Application Side

Connect using an appropriate read-only account and use repositories/`CassandraTemplate`/CQL to:

- Query by source partition keys.
- Verify logical key sets and values against the chosen checkpoint.
- Inspect updated, deleted, and TTL-bearing rows.
- Verify schemas, consistency levels, and paging.
- Compare checksums/manifests against expectations and log any discrepancies for triage.

A restore where "SSTables loaded cleanly" yet the application reads wrong data is still a failed restore.

### Step 6 — Decide Readiness for Production Use

After replaying post-snapshot changes, compare data at the actual recovery point against RPO/SLO and approve cutover. Measure RTO **from incident detection until the service returns to operation**, not merely data-loading tool runtime.

If no logs/deltas exist to replay newer writes, explicitly publish the missing data window relative to backup time; never claim complete recovery from an old snapshot alone.

## 10. Special Cases: TTL, Tombstones, and Timestamps

### 10.1. TTL

Suppose the source stores an event with a 7-day TTL. After 6 days, backfill writes it to V2 with a fresh 7-day TTL. V2 data will survive **several extra days** beyond source policy.

Choose a business-appropriate solution:

- Store `expiresAt` as business metadata to compute remaining TTL when writing V2.
- Or extract remaining TTL from the source where CQL and column types permit, accounting for elapsed time between read and write.
- When columns lack TTLs or expire independently per column, design canonicalization accordingly.
- Reconcile soon-to-expire and already-expired cases; avoid "resurrecting" records.

Cassandra TTLs carry specific precision and per-column/row semantics; reading `TTL(column)` helps inspect applicable cases, yet cannot be applied arbitrarily to primary-key columns and is not enough on its own to build a generic migration tool.

### 10.2. Deletes and Tombstones

Cassandra uses tombstones to represent deletes. A backup or copy taken before a delete still holds the old value; restores or backfills unaware of delete markers can bring that value back.

Account for:

- Timestamps of writes and deletes.
- Delete events occurring during dual-write.
- Ability to replay or reconcile deletes from the source of truth.
- Retention/`gc_grace_seconds`, repair, and backup/restore configurations.

Never tweak `gc_grace_seconds` or run `nodetool repair` as a blanket trick for every discrepancy. Both mechanisms serve specific purposes with operational consequences; follow a runbook tailored to your real version and topology.

### 10.3. Last-Write-Wins and Backfill Overwriting Newer Data

Cassandra resolves conflicting mutations by timestamp; if backfill reads an older value from V1 and writes to V2 with a timestamp newer than a live application update, V2 can **regress**. Handling this requires ordered, idempotent synchronization by data version, or a verified write-freeze/delta catch-up—not merely adding retries.

A single `INSERT` returning success does not prove the stored value is the newest business state. Reconciling frequently updated fields is just as important as reconciling row counts.

## 11. Recovery Plan Test Matrix

| Scenario | Evidence to Collect | Acceptance Outcome |
| --- | --- | --- |
| Backup right before migration | Manifest, schema, SSTable checksums | Required copies retrievable from off-cluster storage |
| Test restore | Completion time, data parity, query checks | App reads data meeting RPO/RTO |
| Backfill job halted | Checkpoints, data across both tables | Re-run never overwrites newer values |
| Dual-write V1 succeeds, V2 fails | Event/reconciliation logs | V2 gets repaired or cutover halts |
| Timezone bug at `00:00` boundary | Key comparison across two days | Mis-partitioned records detected and fixed |
| UPDATE/DELETE during backfill | Versions/tombstones and key diffs | Zero resurrected or overwritten updates |
| V2 reads fail post-cutover | Feature flag and V1 sync state | Revert to V1 **only when** V1 holds complete data |
| Snapshot older than recent writes | Cutover watermark and delta logs | Full replay within RPO |
| Cluster loses replica under QUORUM | Node/driver/server metrics | Process pauses cleanly; UP nodes alone never assumed sufficient |
| High load during reconciliation | p95/p99, compaction, disk | Throttles/stops at thresholds without breaching SLOs |

For integration exercises, start in an isolated Testcontainers keyspace, then move to multi-node staging when verifying replication, consistency, and restore topology. Testing on just a handful of rows cannot estimate recovery times for large datasets.

## 12. Go/No-Go Decision Before Dropping the Old Table

Never delete the source table until **every single condition** below is met:

- [ ] Source backups reside off-cluster with checksums/manifests and a verified test restore.
- [ ] V2 schema is stored in versioned migrations; keyspace, RF, and partition/clustering keys are exact.
- [ ] Backfill is checkpointed and finished for the defined scope.
- [ ] Creates, updates, and deletes during migration are reconciled with zero unresolved delta gaps.
- [ ] Per-partition/day key and value comparisons pass thresholds; anomalies are resolved.
- [ ] TTLs, nulls, decimals, timestamps, tombstones, and legacy records have been checked.
- [ ] New repository, `CassandraTemplate`, and `@Query` queries behave properly without arbitrary distributed filtering.
- [ ] Paging, ordering, consistency, and latency are verified under representative data and load.
- [ ] V2 read path stayed stable through the observation window with no abnormal error spikes.
- [ ] It is clearly documented how to revert after stopping V1 writes and how long recovery takes.
- [ ] RPO/RTO were measured or estimated from an **evidenced drill**, not just paper targets.
- [ ] Release approval, backup retention schedule, and temporary schema/credential cleanup plans are ready.

If any criterion fails, keep V1 protected or postpone destructive cleanup. For large systems, the cost of retaining the old table a bit longer is far easier to manage than unrecoverable data loss.

## 13. Brief Incident-Response Operational Checklist

1. **Stop the faulty actor:** pause relevant migration/backfill jobs or writers; record checkpoints and versions.
2. **Identify the authoritative source:** is V1 still updated? Did V2 take new writes alone? Is there a CDC/event log to replay?
3. **Classify the failure:** query/schema error, logical data error, physical data loss, replica/consistency shortage, or permission error.
4. **Choose the recovery branch:** fix and re-run backfill; flip read flag back if V1 is complete; reverse sync; or restore from off-cluster backup.
5. **Verify the recovery point:** data, schemas, TTLs/tombstones, permissions, latency, paging, and RPO/RTO thresholds.
6. **Reopen traffic gradually:** watch error rates, latency, drift, and ongoing recoverability.
7. **Write the postmortem:** root cause, impacted data, timeline, applied changes, and preventive actions.

**Key takeaway:** In Cassandra, having replicas and snapshots alone does not guarantee recoverability. A safe migration must verify data **by query keys and change watermarks**, keep the authoritative source until cutover stabilizes, and validate restores from off-cluster backups. Spring Data Cassandra helps build entities, repositories, and CQL, yet it does not replace distributed backup policies, consistency verification, or data-recovery runbooks.
