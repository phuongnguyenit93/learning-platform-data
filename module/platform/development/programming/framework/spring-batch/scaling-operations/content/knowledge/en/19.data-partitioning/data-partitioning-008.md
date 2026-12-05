# Handling Newly Arriving Data

## 1. The Problem: Data Does Not Stand Still While a Job Runs

Suppose a Spring Batch job runs from **01:00 to 02:30** to ingest 20 million transactions. Meanwhile, the ordering system keeps creating new orders, redelivering older events, editing transactions, or canceling orders. If the job splits data into multiple partitions and **each worker sees a different dataset depending on when it reads**, the system can suffer:

- **Omissions:** a transaction is inserted after the corresponding partition has already scanned past its position.
- **Duplicate processing:** new records shift read ordering, or a partition is recomputed on restart.
- **Inconsistent reads:** partition A sees pre-update data while partition B sees post-update data.
- **Broken checkpoints:** a worker records "read up to row N," while rows were inserted/deleted before N.
- **Overwriting newer updates:** retries/replays of older data arrive at the sink after a newer update.
- **Unbounded runtime:** continuously extending `MAX(id)` or file listings in a batch with no clear endpoint.

In the **Data Partitioning** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, handling newly arriving data is not just about bumping `gridSize` or worker counts. It requires combining **snapshot boundaries, partition ownership, watermarks, transaction coordination, idempotency, and retry/restart** to scale large workloads accurately.

**Core principle:** for a restartable `JobInstance`, freeze the **logical dataset eligible for processing**. Data arriving after the cutoff belongs to the next run, unless the architecture is explicitly designed to consume changes via CDC/event logs.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **new arrivals**, **late arrivals**, **updates/deletes**, and **replays**.
2. Choose among **immutable snapshots/manifests**, **windows + watermarks + overlap**, and **CDC with offsets/LSNs**.
3. Understand why `MAX(id)`, `created_at`, or `updated_at` alone does not guarantee data consistency.
4. Build a `Partitioner` over fixed ranges and a `@StepScope` reader using the exact snapshot.
5. Design idempotent writers, enforce version ordering, and recover failed partitions.
6. Evaluate freshness, completeness, throughput, API/DB capacity, and operational risks.

## 2. "New Data" Has at Least Four Meanings

| Change type | Example | Primary risk |
| --- | --- | --- |
| **New arrival** | A new order is inserted after the batch starts | Falls mid-range during reads or misses the batch |
| **Late arrival** | Event has `event_time=00:50` but arrives in the system at `01:20` | Closed event-time window may miss it |
| **Update/delete** | An already-read order is repriced or canceled before other partitions finish | Inconsistent snapshot, stale writes/tombstones |
| **Replay/duplicate delivery** | Broker redelivers an event after lost consumer ack | Duplicate writes or repeated side effects |

Distinguish **three timestamps**:

- **Event time:** when the business action actually occurred, e.g., customer placed an order at 00:50.
- **Ingestion/arrival time:** when the batch system or source datastore received the record.
- **Processing time:** when a Spring Batch worker starts or finishes processing.

```text
00:50       Customer places order: event_time = 00:50
01:00       Batch closes window event_time < 01:00
01:20       Event finally arrives in the database/broker
01:30       A worker starts reading the old partition

=> This is a late arrival: event_time is before cutoff, but arrival is after cutoff.
```

If each worker simply runs `WHERE event_time < '01:00'` at different times, **a partition can gain extra rows after the batch has started**. A business time predicate **does not equal an immutable data snapshot**.

## 3. Bounded Datasets vs. Open Streams

These two processing styles carry very different contracts:

| Characteristic | Bounded batch / closed snapshot | Continuous/incremental stream |
| --- | --- | --- |
| Input set | Frozen before dispatch | Continuously arriving |
| Endpoint | Well-defined | Potentially unbounded |
| Partition identity | Fixed for a `JobInstance` | Usually tied to shards/offsets and continuous checkpoints |
| Data arriving after cutoff | Deferred to the next batch | Consumed via new log offsets |
| Restart | Reuses manifest, bounds, and checkpoints | Uses properly committed offsets/sequences |
| Right tool | Spring Batch partitioned step | CDC consumer/stream processor, or periodic micro-batch Spring Batch jobs |

**Spring Batch fits bounded workloads**, even when scheduled every minute or hour. A continuous micro-batch schedule means **multiple distinct `JobInstance`s with clear scopes**, not one job forever stretching the partition list of its first run.

### 3.1. Quick Strategy Selection

| Strategy | Use when | What must be guaranteed |
| --- | --- | --- |
| **Frozen manifest/snapshot** | File/object imports, staging tables, materializable datasets | Input roster and contents stay immutable until restart retention expires |
| **Watermark + overlap + dedup** | Incremental polling of near append-only data requiring eventual completeness | Reliable lateness bound and idempotent write keys |
| **CDC/change log** | Must capture all inserts/updates/deletes from continuously mutating sources | Offsets/LSNs, per-key ordering, replay handling, and version-aware sinks |

In many production architectures, the practical pattern is **CDC/streaming ingestion first**, followed by sealing a **closed staging snapshot** for heavy Spring Batch partitioned processing. The two complement each other rather than always competing.

## 4. Why You Shouldn't Continuously Extend Ranges via MAX(id)

Suppose the manager splits:

```text
partition-0: id 1      .. 250000
partition-1: id 250001 .. 500000
partition-2: id 500001 .. 750000
partition-3: id 750001 .. 1000000
```

If IDs 1,000,001–1,100,000 arrive later, **do not edit `partition-3`** to stretch `toId=1,100,000` while reusing the old partition name. Doing so turns `partition-3` into a different unit of work from the metadata/checkpoint Spring Batch already saved.

The safer workflow:

1. `JobInstance A` freezes its inputs/bounds at a reliable snapshot or boundary.
2. A's workers process only that frozen scope, never expanding mid-run.
3. Newly arriving data lands in a pending/next-batch area.
4. `JobInstance B` seals the next wave, picking up changes not included in A.
5. If A fails, restart **A with the exact same manifest**, never pulling B's data/layout into old partitions.

### 4.1. A Subtle Trap: Sequence IDs Do Not Guarantee Commit Order

In a database with sequences:

```text
Transaction T1: allocates id=100, not yet COMMITTED.
Transaction T2: allocates id=101, COMMITS successfully.
Manager: SELECT MAX(id) => 101; freezes highWatermark=101.
Worker: reads COMMITTED rows, sees 101, misses 100.
T1: COMMITS id=100 after the worker already scanned past that region.
```

If the next batch only reads `id > 101`, record `id=100` is **permanently missed**. PostgreSQL sequences and many other DBMSs **do not guarantee that ID allocation order matches commit order**.

Therefore, `MAX(id)` is merely a **value bound**, not automatically a **commit-consistent high watermark**. Achieving a complete boundary requires one of these contracts:

- An append-only source **that has been closed/sealed** with zero uncommitted transactions in range.
- A staging table copied/materialized under a consistent capture workflow, then marked `READY`.
- Commit-log CDC (LSN/offset) with an exact snapshot-to-stream handoff.
- An ingestion protocol emitting a reliable **commit-visible sequence** or marking records published only post-commit.
- Overlap/lookback + deduplication if business semantics permit eventual consistency with bounded late commits.

**Never treat `created_at <= cutoff` as absolute proof all commits are visible:** a transaction can stamp an earlier timestamp yet commit after the batch finishes reading.

## 5. Strategy A: Freezing a Snapshot/Manifest

This is the easiest strategy to reason about for partitioning because all workers and restarts read **the exact same input set**.

### 5.1. Lifecycle

```mermaid
flowchart TB
    I["Continuously producing source"] --> ST["Ingest/staging area"]
    ST --> V["Validate & seal snapshot"]
    V --> MF[("Immutable manifest: snapshotId, bounds, versions")]
    MF --> P["Spring Batch Partitioner"]
    P --> W1["Worker partition 0"]
    P --> W2["Worker partition 1"]
    P --> W3["Worker partition 2"]
    W1 --> R["Aggregate + reconcile"]
    W2 --> R
    W3 --> R
    R --> O["Publish completed snapshot"]
    ST --> N["Unsealed new data"]
    N --> F["Next batch manifest"]
```

For files/objects:

1. List only objects **whose upload is complete**; never rely on files currently being written.
2. Freeze key + version/generation/checksum and size, not just an overwritable URL.
3. Persist the immutable manifest before creating the `JobInstance`, referenced by `manifestId`.
4. Partitions point to immutable entries and process once *logically*; the implementation must still tolerate physical retries.
5. Objects arriving after sealing belong to a new manifest, **never slipped into an old group**.

For databases:

1. Create a **staging dataset** identified by `snapshotId` or `businessBatchId`.
2. Write/copy data consistently per the ingestion contract. Separate active ingest from `READY` partitions.
3. Let the manager partition only after staging contents are complete and immutable.
4. Workers query `WHERE snapshot_id = :snapshotId` plus their range/key.
5. Retain the snapshot long enough for failed jobs to restart and reconcile.

### 5.2. Sample Manifest

```json
{
  "businessBatchId": "orders-2026-11-26-0100",
  "snapshotId": "snapshot-20261126-0100-v1",
  "schemaVersion": 3,
  "partitions": [
    {
      "partitionName": "range-0000",
      "startIdExclusive": 0,
      "endIdInclusive": 250000,
      "estimatedRows": 250000
    },
    {
      "partitionName": "range-0001",
      "startIdExclusive": 250000,
      "endIdInclusive": 500000,
      "estimatedRows": 250000
    }
  ]
}
```

Numbers only **illustrate structure**, not full coverage of a 20-million-record dataset. In production, the manifest must ensure every record in the snapshot belongs to **exactly one partition** or has explicit deduplication rules.

### 5.3. A "Fixed Manifest" Is Not Enough If the Source Is Mutable

Locking `startId/endId` without freezing row state inside that range **does not make the source immutable**. If record ID 50,000 is UPDATED or DELETED after manifest creation, a worker may observe different values while reading or restarting.

To hold a consistent snapshot across **multiple transactions and multiple `JobExecution`s**, you need a materialized snapshot/immutable store or a replayable versioned data protocol. A PostgreSQL transaction MVCC snapshot normally lives only for that transaction's lifetime; it **does not automatically span hours, multiple workers, and restarts**.

## 6. Strategy B: Time Windows, Watermarks, and Late-Arriving Data

Some systems cannot materialize full snapshots. When the source provides **reliable timestamps/offsets**, you can read incrementally across locked time windows.

For example, processing every 15 minutes:

```text
Window A: [00:00, 00:15)
Window B: [00:15, 00:30)
Window C: [00:30, 00:45)
...
```

Use half-open `[fromInclusive, toExclusive)` intervals so boundary records belong to exactly one window.

### 6.1. Event-Time Watermarks Differ from Ingestion-Time Watermarks

Suppose we have events:

| Event | Event time | Arrived at | Business window |
| --- | --- | --- | --- |
| A | 00:10 | 00:10 | [00:00, 00:15) |
| B | 00:12 | 00:23 | [00:00, 00:15), **late** |
| C | 00:17 | 00:18 | [00:15, 00:30) |
| D | 00:14 | 01:50 | [00:00, 00:15), **very late** |

When window A runs at 00:16, B and D do not exist yet. To achieve eventual completeness, you can:

- **Delay window close:** wait a buffer period for expected late arrivals.
- **Overlap/lookback:** have the next batch re-read a trailing lookback span while the sink deduplicates.
- **Correction lane:** route extremely late events into a separate adjustment/reconciliation job.
- **CDC/event log:** never drop events because ingestion tracks commit/append offsets, then apply event-time logic downstream.

**An event-time watermark** represents a completeness progress guarantee **assumed or provided by the source**; it does not materialize magically from wall-clock time. If arrival lateness is **unbounded**, a 15-minute lookback **cannot guarantee** capturing every late event.

### 6.2. SQL Example for Overlap

```sql
-- Re-read 30 minutes prior to the previously processed boundary.
SELECT event_id, source_version, event_time, amount
FROM incoming_event
WHERE event_time >= :lastBusinessWindowEnd - INTERVAL '30 minutes'
  AND event_time < :newBusinessWindowEnd
ORDER BY event_time, event_id;
```

This example uses PostgreSQL syntax. It is an **overlapping read mechanism**, not an exactly-once guarantee: events in the lookback region will definitely be read multiple times. The sink needs a business key and idempotency/versioning rules.

If events can arrive days late, match lookback to empirical lateness distributions or run a correction workflow. Never claim "complete processing" when the upstream contract gives no lateness bound.

### 6.3. Do Not Arbitrarily Advance the Watermark to Job Completion Time

Suppose a job starts at 01:00 and finishes at 01:45. If on completion you save `lastProcessedTime=01:45` even though the query only covered data up to 01:00, records arriving during those 45 minutes will be skipped in the next job.

**Rule:** a committed cursor/watermark must reflect **the source scope actually processed and committed**, never `LocalDateTime.now()` when the job finishes.

## 7. Strategy C: CDC and Log Offsets

For tables with continuous updates and deletes, CDC is far more reliable than polling `updated_at` to catch every change.

### 7.1. CDC Semantics

CDC reads a stream of committed changes, e.g., via WAL/LSN or transaction logs, into an offset-ordered log/topic. It separates cleanly into:

- **Capture:** captures inserts, updates, deletes, ordering, and transaction metadata.
- **Stage:** lands change events into a keyed/versioned ingest store with commit status.
- **Seal:** locks a batch of offsets/sequences or a snapshot-consistent boundary.
- **Partitioned batch:** Spring Batch processes sealed events partitioned by key/range.
- **Ack/checkpoint:** advances progress only after target data commits per protocol.

```mermaid
flowchart LR
    DB[("Source DB")] --> CDC["CDC connector"]
    CDC --> LOG[("Change log / Kafka topic")]
    LOG --> ST[("Staging with dedup + version")]
    ST --> CUT["Seal batch by committed offsets"]
    CUT --> B["Spring Batch partitioned job"]
    B --> SK[("Version-aware sink")]
    SK --> PUB["Publish / reconcile"]
```

**An offset does not replace a sink transaction.** If the sink commits and the worker crashes before advancing the offset, events will replay. Thus workers/sinks must still be idempotent. When the CDC source and batch sink live in separate systems, **never assume distributed exactly-once transactions**.

### 7.2. Inserts/Updates/Deletes Require Clear Contracts

| Change event | Example handling | Risk |
| --- | --- | --- |
| INSERT | UPSERT new record | Replay creates duplicates if keys are wrong |
| UPDATE | Write new record with higher `sourceVersion` | Older replay overwrites newer state without ordering checks |
| DELETE | Tombstone or mark deleted | Ignoring deletes leaves ghost rows in the sink |
| Schema change | Schema registry/versioned mapper | Older workers fail to deserialize |
| Snapshot → streaming handoff | Hand off at a consistent log position | Dropped or doubled changes at the boundary |

In a multi-partition pipeline, **completion order across partitions is not guaranteed**. If two versions of the same entity land on two independent workers, version 5 can write after version 6. To prevent corruption, partition by **business key** or use a **version-conditional sink update**.

### 7.3. SQL Preventing Older Versions from Overwriting Newer Ones

PostgreSQL example:

```sql
CREATE TABLE order_projection (
    source_system TEXT NOT NULL,
    order_id TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2),
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (source_system, order_id)
);

INSERT INTO order_projection (
    source_system, order_id, source_version, amount, deleted
)
VALUES (
    :sourceSystem, :orderId, :sourceVersion, :amount, :deleted
)
ON CONFLICT (source_system, order_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount,
    deleted = EXCLUDED.deleted
WHERE order_projection.source_version < EXCLUDED.source_version;
```

This statement accepts only strictly newer versions; replays of equal or older versions do not overwrite. **Critical condition:** `source_version` must be monotonically ordered **per entity** and genuinely reflect business order. Never use a timestamp that can tie or drift backward as a version without tie-breaking and clock-skew handling.

If deletes use tombstones, persist the delete version so an older INSERT replay never resurrects the row. Where GDPR/retention requires physical removal, pair business tombstones with an explicit purge/retention process.

## 8. Partitioning a Sealed Snapshot: Java Design

The next example illustrates **Spring Batch 5.x** over **sealed, immutable** data in a `staged_event` table. Only after the ingestion pipeline marks the snapshot ready does the manager launch the partitioned job.

This is a pattern illustration, **not a complete Spring Boot application**: imports, DataSource config, `Job` wiring, `SealedManifestRepository` implementation, and validation classes are omitted. The snippet covers partition boundaries, reader, and writer.

### 8.1. Staging Table with Snapshot ID

```sql
CREATE TABLE staged_event (
    snapshot_id TEXT NOT NULL,
    ingest_id BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (snapshot_id, ingest_id),
    UNIQUE (snapshot_id, event_id, source_version)
);
```

**Contract for this example:** a `snapshot_id` is marked `READY` only once all rows are inserted and committed, and is **never INSERTed/UPDATEd/DELETEd** during job retention. The primary key `(snapshot_id, ingest_id)` already creates a unique index in PostgreSQL, so no duplicate index is needed. No SQL constraint above automatically enforces "READY means immutable"; enforce that via permissions, state tables/triggers, or sealing protocols at the ingest layer.

`ingest_id` is solely a sort key **within a sealed snapshot**. Never use it to infer commit order across unsealed transactions.

### 8.2. Manifest Defining Non-Overlapping Ranges

```json
{
  "manifestId": "snap-20261126-a",
  "snapshotId": "snap-20261126-a",
  "partitions": [
    {"name": "range-0000", "lowExclusive": 0, "highInclusive": 100000},
    {"name": "range-0001", "lowExclusive": 100000, "highInclusive": 200000},
    {"name": "range-0002", "lowExclusive": 200000, "highInclusive": 300000}
  ]
}
```

Illustrative bounds must be validated against the actual snapshot; IDs need not be dense, yet no row may fall outside sealed ranges (unless covered by an explicit exclusion policy).

### 8.3. Partitioner from an Immutable Manifest

```java
record SealedSlice(
        String name,
        long lowExclusive,
        long highInclusive) {}

record SealedManifest(
        String snapshotId,
        List<SealedSlice> slices) {}

interface SealedManifestRepository {
    // Returns only the sealed READY manifest; never recomputes ranges on restart.
    SealedManifest loadReady(String manifestId);
}

final class SealedRangePartitioner implements Partitioner {

    private final SealedManifest manifest;

    SealedRangePartitioner(SealedManifest manifest) {
        this.manifest = manifest;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (SealedSlice slice : manifest.slices()) {
            if (slice.lowExclusive() >= slice.highInclusive()) {
                throw new IllegalArgumentException("Invalid range");
            }

            ExecutionContext context = new ExecutionContext();
            context.putString("snapshotId", manifest.snapshotId());
            context.putLong("lowExclusive", slice.lowExclusive());
            context.putLong("highInclusive", slice.highInclusive());

            if (result.putIfAbsent(slice.name(), context) != null) {
                throw new IllegalArgumentException(
                    "Duplicate partition name: " + slice.name());
            }
        }
        return result;
    }
}
```

**Mandatory external checks:** verify ranges do not overlap, no unauthorized gaps exist, every row belongs to exactly one range, and `snapshotId` matches the manifest. Check these invariants when creating/sealing the manifest before workers run.

### 8.4. Late-Binding the Manifest by JobParameters

```java
@Bean("sealedRangePartitioner")
@StepScope
Partitioner sealedRangePartitioner(
        SealedManifestRepository repository,
        @Value("#{jobParameters['manifestId']}") String manifestId) {

    return new SealedRangePartitioner(
            repository.loadReady(manifestId));
}
```

`@StepScope` binds `manifestId` when the manager step executes rather than eagerly at application startup. `manifestId` should be an **identifying `JobParameter`** (or durably mapped to the `JobInstance`) so restarts load the exact same snapshot.

`gridSize` is a **hint**. If the manifest has 12 slices and this partitioner ignores the parameter, it creates 12 partitions even with manager `.gridSize(4)`. Never recompute ranges using a new `gridSize` during a restart.

### 8.5. @StepScope Reader Restricted to Snapshot and Range

```java
record StagedEvent(
        long ingestId,
        String eventId,
        long sourceVersion,
        BigDecimal amount) {}

@Bean("sealedEventReader")
@StepScope
JdbcPagingItemReader<StagedEvent> sealedEventReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['snapshotId']}")
            String snapshotId,
        @Value("#{stepExecutionContext['lowExclusive']}")
            Long lowExclusive,
        @Value("#{stepExecutionContext['highInclusive']}")
            Long highInclusive) {

    return new JdbcPagingItemReaderBuilder<StagedEvent>()
            .name("sealedEventReader")
            .dataSource(dataSource)
            .selectClause(
                "SELECT ingest_id, event_id, source_version, amount")
            .fromClause("FROM staged_event")
            .whereClause(
                "WHERE snapshot_id = :snapshotId " +
                "AND ingest_id > :lowExclusive " +
                "AND ingest_id <= :highInclusive")
            .parameterValues(Map.of(
                "snapshotId", snapshotId,
                "lowExclusive", lowExclusive,
                "highInclusive", highInclusive))
            .sortKeys(Map.of("ingest_id", Order.ASCENDING))
            .rowMapper((rs, rowNum) -> new StagedEvent(
                rs.getLong("ingest_id"),
                rs.getString("event_id"),
                rs.getLong("source_version"),
                rs.getBigDecimal("amount")))
            .pageSize(200)
            .saveState(true)
            .build();
}
```

This uses standard Spring Batch 5.x `JdbcPagingItemReaderBuilder` APIs. Exact compatibility of SQL query providers, drivers, and builders must be verified against your project's version. Key points:

- `snapshot_id = :snapshotId` and frozen ranges **are isolated from new rows arriving in other snapshots**.
- `sortKeys("ingest_id")` must be **unique within the query scope**; here `PRIMARY KEY(snapshot_id, ingest_id)` guarantees uniqueness once `snapshot_id` is pinned.
- For `JdbcPagingItemReader`, official docs require a unique sort key for safe restarts. Still, **a unique sort key cannot fix mutable inputs**: you need an immutable snapshot.
- `@StepScope` isolates the reader per partition `StepExecution`; it does not make singleton processors/writers thread-safe.
- `pageSize(200)` is the read page size; `chunk(200)` on the worker is the transaction chunk size. Benchmark both independently rather than assuming they must always match.

### 8.6. Idempotent Writer and Worker Step

For outputs maintaining the latest version of each event, you can use a PostgreSQL `JdbcBatchItemWriter`. Here we inject a tested writer implementing logic equivalent to `ON CONFLICT ... WHERE source_version < EXCLUDED.source_version` from section 7.3.

```java
@Bean("sealedWorkerStep")
Step sealedWorkerStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("sealedEventReader")
            ItemStreamReader<StagedEvent> reader,
        @Qualifier("versionAwareWriter")
            ItemWriter<StagedEvent> writer) {

    return new StepBuilder("sealedWorkerStep", repository)
            .<StagedEvent, StagedEvent>chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

The `versionAwareWriter` bean is an **application-provided dependency**, not a built-in framework bean. With conditional SQL updates, replayed items may update zero rows because a newer version already exists; configure `writeCount`/`assertUpdates` semantics intentionally for this case. Never blindly treat "0 rows updated" as a bug—it can be a valid idempotent replay.

## 9. Manager Step, Bounded Executor, and Concurrency Scope

```java
@Bean("sealedPartitionExecutor")
ThreadPoolTaskExecutor sealedPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("sealed-partition-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    return executor;
}

@Bean("sealedManagerStep")
Step sealedManagerStep(
        JobRepository repository,
        @Qualifier("sealedWorkerStep") Step worker,
        @Qualifier("sealedRangePartitioner") Partitioner partitioner,
        @Qualifier("sealedPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("sealedManagerStep", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

With four workers in **one pool instance**, at most four tasks from that pool run concurrently. If the manifest generates 12 partitions, extra partitions wait in the queue; if the queue fills, the executor rejects submissions. Never assume `gridSize(4)` limits the framework to creating four partitions.

**Check your Spring Batch version:** `chunk(200, transactionManager)` illustrates Spring Batch 5.x. In Spring Batch 6.x, chunk builder syntax changed (e.g., `chunk(200).transactionManager(transactionManager)`) and several package names moved. Keep the `Partitioner → ExecutionContext → StepExecution` architecture intact while verifying against your dependency's reference docs.

### 9.1. When Is Remote Partitioning Needed?

If the sealed dataset is massive and local CPU/RAM is exhausted while the database/sink still has headroom, consider remote partitioning. In that setup:

- Send **serializable** `manifestId`, `snapshotId`, `range`, and partition identifiers.
- Remote workers must reach the exact same snapshot without relying on `/tmp` files on the manager.
- Never put credentials, raw payloads, or arbitrary SQL inside `ExecutionContext`.
- Test `JobRepository`, message correlation, retries, and worker crashes.
- **Newly arriving data still belongs to the next snapshot/batch**, never injected into an active `JobInstance` just because more nodes exist.

If the bottleneck is a DB saturated on connections or IOPS, adding nodes will only worsen contention. Always measure bottlenecks before changing topology.

## 10. Restart Semantics: Keep the Exact Snapshot, Never "Pull New Data" on Failure

Example:

```text
JobInstance A: manifestId=snap-20261126-a

sealedWorkerStep:range-0000   COMPLETED
sealedWorkerStep:range-0001   FAILED
sealedWorkerStep:range-0002   COMPLETED

While A is running: snapshot B appears with new events.

Restarting A:
- Reuses exact snap-20261126-a and old ranges.
- COMPLETED partitions generally do not re-run.
- range-0001 resumes/replays per valid checkpoint.
- Never pulls snapshot B events into range-0001.

JobInstance B:
- Processes snapshot B with its own manifest and partition identities.
```

A `JobInstance` is identified by **job name + identifying `JobParameters`**. Restarts create a **new `JobExecution`** for **the same `JobInstance`**, so never rely solely on `JobExecutionId` as the business snapshot key when the dataset must endure across restarts.

### 10.1. Failure and Recovery Matrix

| Scenario | Risk | Handling |
| --- | --- | --- |
| Worker fails before chunk commit | Chunk changes rolled back; reader may re-read | Proper transaction/checkpoint and bounded retries |
| Writer commits DB, fails before downstream ack | Already-written items replay | Unique keys and version-aware UPSERTs |
| New rows inserted into mutable source mid-paging | Row order shifts; skips/duplicates | Frozen snapshots or CDC/offsets |
| Restart with a different `manifestId` | Creates a different `JobInstance`/work scope | Keep the original batch's identifying parameters |
| `Partitioner` remaps `range-0001` | Checkpoint binds to wrong dataset | Immutable manifests and partition names |
| File/object overwritten | Reads different data than initial run | Pin versions/checksums; fail on mismatch |
| CDC consumer loses ack after sink commit | Events replay | Event/version-based idempotency |
| Backfilling very old records | Old window already closed | Dedicated correction lane or controlled replay |
| `DELETE` at source | Sink retains deleted rows | Tombstones/CDC/delete reconciliation |
| Job already `COMPLETED` | Cannot restart same `JobInstance` to append new events | New `JobInstance` for new data |

### 10.2. `ExecutionContext` Stores Checkpoints, Not "Final Truth"

Spring Batch persists step/partition `ExecutionContext`s and reader state per lifecycle/commit. That enables restarts across many workloads, yet does not wrap source, DB sink, broker, HTTP calls, and metadata in a single distributed transaction.

**Final business truth** must be verified at the sink or ledger using business IDs, versions, and control counts/sums. A step reporting `COMPLETED` does not guarantee downstream async consumers have finished processing emitted events.

## 11. Late Arrivals, Updates, and Deletes After Snapshot Publication

A snapshot pipeline can finish cleanly and still receive late corrections afterward. That is not necessarily a batch bug—it is a **freshness and correction contract** requiring explicit design.

### 11.1. Handling Options

| Post-publish change | Common handling approach |
| --- | --- |
| New insert with current event time | Include in the next batch/micro-batch |
| Late insert belonging to a closed period | Correction batch for that period, or bounded overlap when lateness is capped |
| Update to an old row | Versioned CDC event or rebuild projections for affected partitions |
| Delete of an old row | Tombstone, soft delete, or sink reconciliation |
| Supplemental file/object for an old period | New backfill manifest; never edit a completed `JobInstance`'s manifest |
| Input schema change | Versioned parsers/migrations and backward-compatibility tests |

### 11.2. Backfills Are Not Restarts

**Restart** means completing an **unsuccessful `JobInstance`** against its exact frozen scope.

**Backfill/correction** means processing **a new or adjusted business scope** after discovering missing or wrong data. It normally requires a **new `JobInstance`** with distinct identifying parameters, paired with deduplication/versioning and reconciliation.

Never delete `BATCH_*` history rows or hand-edit `StepExecution` state to trick a completed job into "reading a bit more data" without explicit operational governance.

### 11.3. Late-Handling Watermarks Must Have Clear Provenance

A watermark can represent:

- A commit offset/sequence confirmed by the ingestion pipeline.
- An event-time watermark guaranteed by upstream with a lateness bound.
- The cutoff of a sealed staging snapshot.
- A business cutoff such as invoice period close—which **does not automatically equal commit order**.

Persist both **watermark type** and **source identity/version** in business metadata. Never overload a single `lastProcessedTimestamp` column to stand for every semantic.

## 12. Race Conditions Between Ingestion, Planning, and Publishing

Several commonly overlooked races:

### Race A — Listing Inputs Too Early

The manager lists `*.csv` at 01:00 while the producer is still uploading the final file. The manifest captures an incomplete file, and the worker reads truncated data.

**Fix:** upload to staging; publish objects only upon completion, and verify size/checksum and `READY` state before sealing the manifest.

### Race B — Reading by Creation Time While Commits Lag

A transaction begins before cutoff, stamps `created_at=00:59`, and commits at 01:05. The 01:00 batch misses the row, while the next batch only reads `created_at >= 01:00`.

**Fix:** never infer commit-consistent bounds from `created_at`; use snapshots/CDC or bounded overlap + reconciliation.

### Race C — Two `JobExecution`s Claiming the Same Scope

The scheduler launches two jobs with different `manifestId`s, yet both manifests include source events lacking exclusive ownership marks.

**Fix:** maintain a single batch-ownership registry, unique business keys, and concurrency policies. `JobRepository` guards the identity of **one `JobInstance`**—it does not automatically block overlaps across **two distinct `JobInstance`s**.

### Race D — Newer Update Overwritten by Older Replay

Partition P2 writes `sourceVersion=8`, then P1 retries and writes `sourceVersion=7`.

**Fix:** enforce version-conditional writes and/or route every update for the same business key to one ordering-preserving partition.

### Race E — Publishing Before All Partitions Are Valid

One partition fails while others wrote to staging, yet the publish step still pulls the latest rows from the DB.

**Fix:** isolate staging by `businessBatchId`, verify aggregated step status and business reconciliation, and flip a versioned publish marker only once every check passes. Never assume other committed partitions automatically rolled back.

## 13. Designing a Complete Incremental Batch Cycle

Stages to implement:

```mermaid
flowchart TB
    A["1. Ingest change events / files"] --> B["2. Dedup & verify versions"]
    B --> C["3. Seal committed source snapshot"]
    C --> D["4. Persist manifest + unique ownership"]
    D --> E["5. Run partitioned Spring Batch job"]
    E --> F{"All partitions succeeded?"}
    F -->|No| G["Fix + restart same JobInstance"]
    G --> E
    F -->|Yes| H["6. Reconcile counts, keys, totals"]
    H --> I{"Results valid?"}
    I -->|No| J["Correction / fail per policy"]
    I -->|Yes| K["7. Atomically publish batch marker if DB supports"]
    K --> L["8. Advance durable successful watermark"]
    L --> M["9. Next batch picks up new data"]
```

This sequence is an **architectural pattern**, not built-in Spring Batch steps. In particular, "publish marker" and "advance watermark" may not be atomic across separate systems. Design recovery so crashing between the two never loses data—e.g., via a shared DB transaction, an outbox, or idempotent publish/retry with reconciliation.

### 13.1. Never Advance the Cursor Before the Sink Commits

If the system records `lastProcessedOffset=10000` and crashes before writing offsets 9901–10000 to the sink, resuming above 10000 drops 100 events. Conversely, committing the sink before the offset can trigger replays; an **idempotent sink** makes replays safe.

In at-least-once pipelines, controlled reprocessing is strongly preferred over advancing progress prematurely and losing data.

### 13.2. Managing Continuous Batch State

Maintain a business registry separate from `BATCH_*` tables:

| Field | Meaning |
| --- | --- |
| `business_batch_id` | Business data batch |
| `manifest_id` | Immutable partition roster |
| `source_snapshot_id` or `offset_range` | Closed source scope |
| `status` | `PREPARING/READY/PROCESSING/VERIFIED/PUBLISHED` per design |
| `input_count` / `input_checksum` | Input reconciliation |
| `output_count` / `output_checksum` | Output reconciliation |
| `published_version` | Snapshot exposed to consumers |
| `retention_until` | Retention window for restarts/audits |

Never stuff secrets, sensitive raw payloads, or millions of IDs into Spring Batch's `ExecutionContext`; reference the manifest/registry by compact IDs.

## 14. Sizing, Backpressure, and Performance

Continuously arriving data does not mean infinitely scaling workers. If the source produces 20,000 events/s while the pipeline sustains 10,000 events/s, the backlog will keep growing no matter how evenly each batch's partitions are split.

### 14.1. Metrics to Measure

| Metric | Diagnostic purpose |
| --- | --- |
| **Ingestion rate** (events/s) | How fast the source generates new data |
| **Processed rate** (events/s) | How fast the sink processes and commits |
| **Backlog size / oldest age** | Whether processing keeps pace with source and freshness SLA |
| **Watermark lag** | Gap between guaranteed input boundary and published boundary |
| **Late arrival rate** | Observed lateness distribution for tuning overlap/corrections |
| **Per-partition duration** | Detects stragglers and skew |
| **Duplicate/replay rate** | Evaluates protocol resilience and writer idempotency |
| **Update/delete correction lag** | Whether projections track business mutations promptly |
| **Executor active/queue/rejections** | Whether pools are saturated or rejecting work |
| **DB locks/connections/IOPS** | Whether source/sink bottlenecks sit outside the JVM |
| **Reconciliation mismatch** | Proof of data correctness, not just speed |

**Simple calculation:** the source produces 15,000 events/s while the pipeline commits 12,000 events/s. Backlog grows by **3,000 events/s**, or **10.8 million events/hour** if sustained. You must increase real processing capacity, shed eligible work, or revise SLAs/architecture; tweaking `gridSize` alone cannot break past a saturated DB.

### 14.2. Window Size and Partition Count

- **Windows too small:** excessive `JobInstance`s, scheduler/metadata churn, and transaction setup overhead.
- **Windows too large:** worse freshness lag, longer recovery times, and growing backlogs.
- **Too few partitions:** one worker becomes the critical path while CPUs sit idle.
- **Too many partitions:** `JobRepository`, queue, dispatch, and connection churn climb.
- **Overlapping windows too wide:** heavy re-reads, wasted sink writes and deduplication.
- **Overlapping windows too narrow:** drops late arrivals outside the lookback bound.

Benchmark with representative sources and real failure modes: processor CPU, HTTP timeouts, DB locks, broker redeliveries, snapshot build time, and source growth. Track **end-to-end freshness**, not merely the runtime of one partitioned step.

### 14.3. Concurrency Limits Are Global

`core=max=4` on a local `ThreadPoolTaskExecutor` caps workers for **that pool only**. With three concurrent `JobExecution`s or multiple pods, total DB/API traffic easily exceeds four. If a worker opens a child executor, request volume multiplies further. Enforce admission control, source/sink quotas, or shared semaphores/rate limiters as needed.

## 15. Testing Correctness Under Mutating Data

Static load tests are insufficient for this topic. Deliberately inject races around cutoff and commit boundaries.

| Test | How to inject | What must be proven |
| --- | --- | --- |
| New insert after seal | Insert records into ingest/next snapshot | Excluded from sealed batch; picked up in next batch |
| Late-committing transaction | T1 holds open; T2 commits a higher ID | Lower ID not skipped due to `MAX(id)` cutoff |
| Late-arriving past event time | Event from earlier period arrives after cutoff | Captured via contract overlap/correction without loss |
| Update after snapshot | Modify price in live source | Snapshot workers see frozen values unchanged |
| Delete after snapshot | Delete source row | CDC tombstone/correction updates sink properly |
| Worker crash after commit | Kill a worker at a chunk boundary | Restart creates zero duplicate business IDs |
| Partition restart with changed manifest | Attempt to alter `range-0001` mapping | Blocked or detected, never silently resumed |
| Overlapping jobs | Place same source record in two manifests | Unique ownership/dedup/version rules hold |
| Failed job followed by heavy arrivals | Restart with the exact same manifest | Never pulls events outside the original snapshot |
| Older source version arrives after newer | Deliver out-of-order replay | Version-aware writer never overwrites newer state |
| Lost access to old snapshot | Change retention or ACLs | Fails loudly and recovers exact version, never reads live table instead |
| Saturated DB | Ramp partitions/workers and writer load | Bounded backpressure/timeouts, no retry storm |

### 15.1. Key Assertions

- Every valid `source_event_id + source_version` is captured without omission across cycles.
- Every entity in the sink reflects the **correct business version**, even under out-of-order retries.
- Monetary totals and counts per `businessBatchId` match the sealed input (accounting for valid skips/filters).
- Completed/failed `StepExecution`s map partition names strictly to the original manifest/ranges.
- Late events exceeding lookback have an explicit **correction route or clear error/alert**, never silently dropped.
- Publishing occurs only after all required checks and reconciliations pass.
- Runtime and lag retain headroom under peak workload, not only happy paths.

## 16. Real-World Scenario: 24/7 Transaction Synchronization

A payment platform ingests **30 million transactions/day**. An aggregation job runs every 30 minutes to refresh dashboards. The source writes continuously; some transactions arrive 10–90 minutes late due to offline gateways, and some records are adjusted post-reconciliation.

**Unsafe initial design:**

1. Scheduler runs `SELECT MAX(id)` and splits ranges.
2. While workers read, an older transaction commits an ID below the cutoff.
3. The next run reads only `id > previousMaxId`.
4. Late commits are skipped permanently; dashboard totals are wrong while jobs still report `COMPLETED`.

**Improved design:**

1. Use an ingestion event log/CDC with source identity and version to capture every commit, update, and delete.
2. Land changes in staging; freeze `snapshotId` only once the committed offset window has fully materialized.
3. Build an immutable manifest for each 30-minute processing window; partition by source shard or ID ranges **over the snapshot**, never over the live mutating table.
4. `Partitioner` emits `snapshotId/start/end`; `@StepScope` workers read the snapshot, and writers execute version-conditional upserts.
5. Each job reconciles sealed event counts against projections; publish a new dashboard version only when valid.
6. Late arrivals land in the next snapshot and trigger corrections for the older event-time period. Financially finalized transactions follow a dedicated adjustment/reconciliation lane.
7. If a partition fails, restart with the same manifest; never discard metadata or pull new events into that partition.
8. Monitor `watermark lag`, backlog age, source commit offsets, per-partition runtime, duplicate/replay rate, and monetary total discrepancies.

**Why still use Spring Batch?** CDC guarantees source changes are captured reliably by protocol; Spring Batch handles bounded heavy processing, partition checkpoints, retries/restarts, and per-micro-batch reconciliation/publishing. Combining them beats forcing a single `JobInstance` to chase an endless stream.

## 17. Common Mistakes

| Misconception | Accurate fact |
| --- | --- |
| "`MAX(id)` guarantees all committed data up to that ID is present." | Sequence allocation and commit order can diverge; use an explicit contract. |
| "`created_at <= cutoff` creates a snapshot." | Rows with earlier timestamps can commit late or be updated/deleted. |
| "Just add new arrivals to unstarted partitions." | Mutates partition identity/inputs and breaks checkpoints/restarts. |
| "A new `JobExecution` means a new `JobInstance`." | Restart creates a new `JobExecution` for the same `JobInstance` when identifying parameters are unchanged. |
| "Event-time windows automatically catch late arrivals." | Old event times can arrive after the window has closed. |
| "A 15-minute lookback catches all late data." | Only if lateness is bounded within 15 minutes and outliers go to a correction lane. |
| "Setting `lastProcessedTime=now()` at job completion is enough." | Skips data created while the job was running. |
| "`JdbcPagingItemReader` with a unique sort key never misses rows." | Unique sort keys help restarts, but mutable inputs still race. |
| "A transaction snapshot stays valid for restarts hours later." | MVCC snapshots do not automatically survive across transactions/`JobExecution`s. |
| "CDC gives end-to-end exactly-once." | Offset replays and sink commits still require idempotent/transactional protocols. |
| "Updates and deletes can be treated like plain inserts." | Require version ordering, tombstones, and projection policies. |
| "Writer UPSERT always protects against old replays." | Unconditional UPSERTs can overwrite newer versions with older ones. |
| "Adding workers always reduces watermark lag." | DB/API/IOPS may be saturated or backlog may outpace capacity. |
| "Restart a `COMPLETED` job to ingest new records." | New data warrants a new `JobInstance` or dedicated correction workflow. |
| "Partition metadata guarantees external side effects are exactly-once." | No; requires business idempotency and reconciliation. |

## 18. Self-Check Questions

**Question 1.** T1 allocates ID 100 but commits after T2 with ID 101. The manager locks `MAX(id)=101` and the next batch reads only `id>101`. What happens?

*Hint:* ID 100 can be missed permanently if the first batch scanned past it before T1 committed. Use sealed snapshots, CDC commit offsets, or a late-commit detection protocol.

**Question 2.** An event has event time 00:10 and arrival time 00:23. Window `[00:00,00:15)` ran at 00:16. What kind of issue is this?

*Hint:* Late arrival. If completeness is required, delay window closing, use overlap + dedup, or route to a correction lane.

**Question 3.** Can you raise `highInclusive` of `range-0001` from 200,000 to 250,000 when restarting the same `JobInstance`?

*Hint:* You shouldn't. Partition identities and inputs must stay fixed so checkpoints map to the exact same unit of work. New events belong to a new batch/manifest.

**Question 4.** Why does `ORDER BY ingest_id` require both a unique key and an immutable snapshot?

*Hint:* Paging readers need a unique deterministic order for restarts; even with a unique sort key, mutating inputs can still shift what gets read.

**Question 5.** Event version 8 is processed before version 7 by two parallel workers. How do you prevent downgrading the sink?

*Hint:* Partition by entity key and/or use a conditional update `WHERE current.source_version < incoming.source_version`.

**Question 6.** A job starts at 01:00 and finishes at 01:45, having processed only data sealed up to 01:00. May you advance the watermark to 01:45?

*Hint:* No, because 01:00–01:45 was never processed and committed. A successful watermark must reflect only the source scope actually completed.

## 19. Production Deployment Checklist

- [ ] Clearly defined new arrivals, late arrivals, updates/deletes, and duplicates/replays.
- [ ] Explicit contract for event time, ingestion time, commit offsets, and late data.
- [ ] Clear choice among frozen snapshots, watermark + overlap, CDC, or a hybrid architecture.
- [ ] Never uses `MAX(id)`/`created_at` as proof of commit ordering without explicit guarantees.
- [ ] Manifest, partition names, and bounds remain stable across all restarts of the same `JobInstance`.
- [ ] Source snapshots or object versions stay accessible throughout the retention/restart window.
- [ ] `ExecutionContext` is compact, storing snapshot/manifest/range references and checkpoints—no secrets.
- [ ] `@StepScope` reader uses a unique sort key and is verified never to read outside the sealed snapshot.
- [ ] Ranges never overlap and leave no unauthorized gaps; new data waits for the next batch.
- [ ] Writer is idempotent by business key and enforces `sourceVersion`/ordering.
- [ ] Updates/deletes/tombstones handled directly or covered by an explicit correction policy.
- [ ] Watermark advances only after sink/publish succeeds under a recoverable protocol.
- [ ] Safeguards prevent two separate `JobInstance`s from silently processing the same source against policy.
- [ ] Tested chunk retries/restarts, worker crashes, DB failovers, and broker redeliveries.
- [ ] Backpressure controls exist when arrival rates outpace processing throughput.
- [ ] Monitored watermark lag, late arrivals, backlog age, partition skew, and reconciliation.
- [ ] Data is published only after required partitions succeed and business checks pass.
- [ ] Runbooks cover missing snapshots, late records beyond bounds, schema drift, and data corrections.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): `Partitioner`, `ExecutionContext`, `StepExecution`, and partitioned restarts.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partitioning SPI and runtime context binding.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope`, `JobParameters`, and `StepExecutionContext`.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoint/`ItemStream` and restart boundaries.
- [Spring Batch — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): paging readers, unique sort keys, and JDBC.
- [Spring Batch API — JdbcPagingItemReader](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/item/database/JdbcPagingItemReader.html): restart by last sort key and unique sort key requirement.
- [PostgreSQL — MVCC Introduction](https://www.postgresql.org/docs/current/mvcc-intro.html): snapshots and row visibility inside transactions.
- [PostgreSQL — Sequence Manipulation Functions](https://www.postgresql.org/docs/current/functions-sequence.html): sequences and transaction/value caveats.
- [PostgreSQL — Logical Decoding Concepts](https://www.postgresql.org/docs/current/logicaldecoding-concepts.html): WAL, commit ordering, and CDC sources.
- [PostgreSQL — INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): version-conditional upserts.

**Key takeaway:** Handling newly arriving data is a problem of **defining the input set and consistency over time**. Partitioning is safe only when a `JobInstance` knows the exact snapshot it owns and maintains stable checkpoints. For continuously mutating data, pair contract-backed watermarks or CDC with idempotent/version-aware writes, late-data correction lanes, and backlog monitoring—scaling throughput without dropping or duplicating records.
