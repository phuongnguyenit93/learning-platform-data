# Backfilling by Token Range or Partition with Load Throttling in Spring Data Cassandra

When an application using **Spring Data Cassandra** needs to change its data model for new queries, add denormalized tables, or re-partition to reduce hotspots, simply creating the new schema is not enough: historical data still resides in the old table. **Backfilling** is the process of reading source data and writing it to the target table with support for pausing, resuming after failures, reconciling data, and protecting Cassandra performance.

Because Apache Cassandra distributes data by **partition key** across a *token ring*, there are two common ways to split the work:

- **By partition:** you know the complete set of partition keys to migrate in advance and read each partition with a keyed query.
- **By token range:** divide the token space into intervals and scan partitions belonging to each range. Suitable when no complete partition-key catalog exists.

This lesson analyzes choosing between the two approaches, organizing paging/checkpoints, implementing workers with Java Driver 4.x and Reactor alongside Spring Data Cassandra, capping concurrency and QPS, handling live data mutations during scans, idempotent retries, and pre-cutover verification.

## 1. The Query-Driven Table Migration Problem

Suppose the source table stores immutable events by ID:

~~~sql
CREATE TABLE events_by_id (
    event_id uuid PRIMARY KEY,
    account_id uuid,
    occurred_at timestamp,
    event_type text
);
~~~

The application now needs to read events by account and month. Future queries should have a target table with a suitable partition key:

~~~sql
CREATE TABLE events_by_account_month (
    account_id uuid,
    month_bucket int,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((account_id, month_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

The target uses a composite partition key `(account_id, month_bucket)` and clustering key `(occurred_at, event_id)`. The monthly bucket is calculated in UTC—for example, an event on 2026-11-25 gets `month_bucket=202611`. This bounds each partition's scope and prevents a large account's history from becoming an unbounded partition.

~~~sql
SELECT event_id, occurred_at, event_type
FROM events_by_account_month
WHERE account_id = ? AND month_bucket = ?
LIMIT 100;
~~~

`LIMIT 100` only caps the query result; it does not replace paging or load throttling. Clustering order is guaranteed **within a partition**, not globally across all accounts.

In the main code examples, events are assumed **immutable**: a given `event_id` always has the same `account_id`, `occurred_at`, and `event_type`, with no UPDATEs, DELETEs, or TTLs on events. Consequently, writing the same copy to the same target primary key multiple times has the same business effect as writing once. Section 7 explains the risks when that assumption does not hold.

~~~mermaid
flowchart LR
    A["events_by_id<br/>PK: event_id"] --> B["Backfill by partition / token"]
    B --> C["events_by_account_month<br/>PK: account_id, month_bucket"]
    D["Live writes or CDC"] --> C
    E["Checkpoint / Manifest"] -. "Progress so far" .-> B
    F["Load throttling"] -. "Concurrency and RPS" .-> B
~~~

## 2. Choosing Partition Scans vs. Token-Range Scans

| Criterion | Partition Scan | Token-Range Scan |
| --- | --- | --- |
| Prerequisite | Has a **complete partition-key catalog**. | No key catalog needed; knows key structure and partitioner. |
| Query | `WHERE partition_key = ?`. | `WHERE token(partition_key) >= ? AND token(partition_key) < ?`. |
| Work bounding | By partition count, row count, or clustering range. | By token subranges and page/row count. |
| Read efficiency | Often better when keys are known; Cassandra routes to the partition's replicas. | Can incur heavy I/O scanning bulk partitions across the cluster. |
| Completeness | Depends on completeness and freshness of the key catalog. | Depends on token-interval coverage and live mutations during the scan. |
| Checkpointing | Per key or batch of keys; large partitions require paging. | Per range; keep ranges small enough to re-run safely. |
| Risks | Missing keys, hot/large partitions, inconsistent catalog. | Boundary bugs, high load, uneven data distribution across ranges. |

**Prefer partition scans** if an upstream system owns a reliable key catalog. For example, if the source table is partitioned by `account_id` and a complete manifest of every account to migrate exists, workers can query `WHERE account_id = ?` and page over the clustering key.

In the `events_by_id` example, the source partition key is `event_id`. A list of `account_id`s **does not let you query** the source directly by account; only a complete list of `event_id`s would allow partition scans via `WHERE event_id = ?`. Without a complete catalog, token-range scanning is a practical alternative.

For a composite partition key like `PRIMARY KEY ((tenant_id, bucket_id), occurred_at)`, you must supply **both `tenant_id` and `bucket_id`** in partition queries; token scans must use `token(tenant_id, bucket_id)` in the exact column order.

Never treat a single `SELECT * FROM events_by_id` run to completion as a safe backfill architecture: it lacks work splitting, load throttling, resumability, and consistency control when the source changes.

## 3. Splitting Token Ranges with Correct Boundaries

A partitioner hashes the partition key into a token to distribute data. With **`Murmur3Partitioner`**, tokens span the 64-bit signed integer space:

\[
\text{min}=-2^{63}, \qquad \text{max}=2^{63}-1.
\]

You can generate a manifest of disjoint intervals by convention:

- Every intermediate range is **`[lowerInclusive, upperExclusive)`**.
- The first range starts at `Long.MIN_VALUE`, **inclusive** of the minimum token.
- The last range uses **`[lowerInclusive, Long.MAX_VALUE]`** to include the maximum token.
- Each subsequent range starts strictly at the previous range's upper bound; zero gaps or overlaps.

~~~text
Long.MIN_VALUE                                   Long.MAX_VALUE
     |-------------------|--------------------|-----------------|
       [min, boundary1)    [boundary1, b2)       [b2, max]
          range A              range B             range C
~~~

Scanning an intermediate range on a source with single partition key `event_id`:

~~~sql
SELECT event_id, account_id, occurred_at, event_type
FROM events_by_id
WHERE token(event_id) >= ? AND token(event_id) < ?;
~~~

The final range changes the right-hand comparison operator to `<= ?`. When binding tokens as `long`, **apply this example directly only with `Murmur3Partitioner`**. Verify your cluster's actual partitioner before building the manifest; some other partitioners do not use `bigint` tokens like this example.

**Do not compute `Long.MAX_VALUE + 1` in `long`** because it overflows. When generating N evenly spaced ranges across the token domain, use `BigInteger` to compute intermediate boundaries and validate values before converting back to `long`. Equal-length token intervals do not guarantee equal row counts or data sizes: measure and subdivide overly heavy work units as needed.

### Why Checkpointing Only `lastToken` Is Not Enough

Suppose a page contains multiple rows in the same partition, and the worker writes half of them before crashing. If it only persisted the last row's token and later resumed with `token(pk) > lastToken`, the unwritten rows sharing that partition/token would be **skipped**. Hash collisions across distinct partitions can also occur.

A simple, reliable solution: mark the **entire range `DONE`** only after all pages and writes in that range are acknowledged. If a crash happens mid-range, replay the **entire range** using idempotent writes. Keeping ranges small makes replays cheap.

If you attempt to persist paging states to resume mid-range, you must account for fixed CQL statements, driver/protocol versions, opaque paging states, and source mutations; **a paging state is not a consistent snapshot of the data**. Never treat it as a cursor resumable indefinitely across schema or query changes.

## 4. Designing Workers with Durable Checkpoints

A large job should maintain a **manifest of work units** and multiple lease-based workers:

~~~mermaid
flowchart TD
    P["Generate manifest"] --> Q["PENDING"]
    Q --> W["Worker claims lease"]
    W --> S["Read partition/range + paging"]
    S --> T["Throttle reads/writes"]
    T --> I["UPSERT target table"]
    I --> A{"All pages/writes acked?"}
    A -- "No" --> F["FAILED / retry with backoff"]
    F --> Q
    A -- "Yes" --> D["Checkpoint DONE"]
    D --> V["Reconcile and sync live changes"]
~~~

Each work unit should track:

| Attribute | Purpose |
| --- | --- |
| `job_id`, `work_id` | Identifies the migration run and unit. |
| `lower_token`, `upper_token`, `upper_inclusive` | Token-scan bounds; or full `partition_key` when sharding by partition. |
| `state` | `PENDING`, `LEASED`, `DONE`, `FAILED`. |
| `lease_owner`, `lease_until`, `fencing_version` | Prevents a stale worker from overwriting a newer lease's checkpoint. |
| `attempts`, `rows_read`, `write_acks`, `error_class` | Metrics/retries and investigation. |
| `migration_version`, `started_at`, `finished_at` | Detects workers running mismatched migration code versions. |

Workflow:

1. Claim a unit and acquire a durable lease; only the worker holding the active fencing version may **record completion**.
2. Read each page, write rows to the target within load bounds, and wait for all writes to be acknowledged.
3. If any page or write encounters an unhandled failure, **do not mark `DONE`**; return the unit to a controlled retry queue.
4. Once the whole range finishes, persist `DONE` durably with confirmation and fencing verification.
5. After restarts, pick up only incomplete units. Accept that two workers may briefly overlap when a lease expires; target writes must support **at-least-once** execution.

Conditional updates/LWT can fit coordinating **a small number of status records** if needed, but never use LWT on every data row solely to mark backfill progress. Recording `DONE` confirms worker progress; **it does not by itself prove target data matches all latest live changes**.

## 5. Worker Reading by Token and Writing Asynchronously with Java Driver + Reactor

Spring Data Cassandra handles entity mapping, repositories, and `CassandraTemplate`; meanwhile, a paginated token-scan backfill can use **Java Driver 4.x's `CqlSession`** for explicit statement control. The worker does not replace the application's repository access layer.

The example below processes **a single token range**, reading source pages sequentially and allowing up to eight concurrent target writes **within one page**.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.time.Instant;
import java.time.ZoneOffset;

final class EventRangeBackfill {
    private static final int READ_PAGE_SIZE = 200;
    private static final int WRITES_PER_RANGE = 8;
    private final CqlSession session;

    EventRangeBackfill(CqlSession session) {
        this.session = session;
    }

    // Boundaries must be generated for Murmur3Partitioner.
    Mono<Void> range(long lowerInclusive, long upper,
                     boolean includeUpper) {
        String upperPredicate = includeUpper ? "<= ?" : "< ?";
        String cql =
            "SELECT event_id, account_id, occurred_at, event_type " +
            "FROM events_by_id " +
            "WHERE token(event_id) >= ? AND token(event_id) "
            + upperPredicate;

        SimpleStatement scan = SimpleStatement.builder(cql)
            .addPositionalValue(lowerInclusive)
            .addPositionalValue(upper)
            .setPageSize(READ_PAGE_SIZE)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setIdempotent(true)
            .build();

        return Mono.fromCompletionStage(() -> session.executeAsync(scan))
            .flatMap(this::copyPage);
    }

    private Mono<Void> copyPage(AsyncResultSet page) {
        return Flux.fromIterable(page.currentPage())
            .flatMap(this::writeEvent, WRITES_PER_RANGE)
            .then(Mono.defer(() -> {
                if (!page.hasMorePages()) {
                    return Mono.empty();
                }
                return Mono.fromCompletionStage(
                        () -> page.fetchNextPage())
                    .flatMap(this::copyPage);
            }));
    }

    private Mono<Void> writeEvent(Row row) {
        Instant occurredAt = row.getInstant("occurred_at");
        var utc = occurredAt.atZone(ZoneOffset.UTC);
        int monthBucket = utc.getYear() * 100 + utc.getMonthValue();

        SimpleStatement upsert = SimpleStatement.builder(
                "INSERT INTO events_by_account_month " +
                "(account_id, month_bucket, occurred_at, " +
                "event_id, event_type) VALUES (?, ?, ?, ?, ?)")
            .addPositionalValue(row.getUuid("account_id"))
            .addPositionalValue(monthBucket)
            .addPositionalValue(occurredAt)
            .addPositionalValue(row.getUuid("event_id"))
            .addPositionalValue(row.getString("event_type"))
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setIdempotent(true) // Safe only because events are immutable.
            .build();

        return Mono.fromCompletionStage(() -> session.executeAsync(upsert))
            .then();
    }
}
~~~

Assumptions: source/target schemas exist, required fields are non-`null`, and the keyspace/cluster supports `LOCAL_QUORUM`. This code processes only **one range** and omits the manifest, checkpointing, global rate limiter, and retries. Callers must catch `onError` and avoid marking `DONE` when the pipeline fails.

If a write fails, `flatMap` may cancel subscriptions for sibling writes, yet client-side cancellation **does not guarantee** Cassandra stops or rolls back in-flight mutations. Consequently, a replay may re-write rows that succeeded in the previous attempt; this is why target writes must be idempotent.

### Limiting Concurrent Ranges

A coordinator can process a manifest via `Flux` while capping active inner subscriptions:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record TokenUnit(long fromInclusive, long to, boolean includeUpper) {}

interface CheckpointStore {
    // Persist status durably and verify lease/fencing ownership.
    Mono<Void> markDone(TokenUnit unit);
}

final class BackfillCoordinator {
    Mono<Void> migrate(Flux<TokenUnit> claimedUnits,
                       EventRangeBackfill worker,
                       CheckpointStore checkpointStore) {
        return claimedUnits
            .flatMap(unit ->
                worker.range(unit.fromInclusive(),
                             unit.to(),
                             unit.includeUpper())
                    .then(Mono.defer(
                        () -> checkpointStore.markDone(unit))),
                4)
            .then();
    }
}
~~~

This snippet **illustrates coordination**: `claimedUnits` and `CheckpointStore` must be backed by the manifest/lease system; `markDone` returns a `Mono<Void>` representing a **durable checkpoint write guarded by lease/fencing checks**. Because of `then(Mono.defer(...))`, marking `DONE` only begins once the scan and all writes for the unit succeed. The example itself does not implement the checkpoint store or lease claiming.

With 4 ranges and 8 writes/range, the pipeline keeps at most roughly **32 target writes in flight** if no other request sources exist; this excludes internal driver retries/speculative executions and other pods. `flatMap(..., 4)` bounds **one subscription**, not the entire cluster.

### Scanning by Partition with Full Key

If the source is keyed by `account_id` (a **different** model from `events_by_id`) and a complete manifest of accounts is available, workers should read partitions directly:

~~~java
SimpleStatement byPartition = SimpleStatement.builder(
        "SELECT occurred_at, event_id, event_type " +
        "FROM events_by_account WHERE account_id = ?")
    .addPositionalValue(accountId)
    .setPageSize(200)
    .setIdempotent(true)
    .build();
~~~

This snippet is valid only when `events_by_account` has partition key `account_id`; you cannot run it against a source table keyed solely by `event_id`. Large partitions still require paging and throttling. If the manifest only lists `tenant_id` while the true partition key is `(tenant_id, bucket_id)`, that manifest is insufficient to guarantee complete coverage.

## 6. Load Throttling: Concurrency, RPS, Queues, and Deadlines

Backfilling is a background workload, so user-request SLAs/SLOs take priority. **Concurrency limits** cap how many requests run simultaneously, whereas **rate limits** cap how many new requests are dispatched per second. Both are required: when Cassandra responds very quickly, a limit of 32 concurrent requests can still generate thousands of requests per second.

| Illustrative Parameter | Test Setting | Purpose |
| --- | ---: | --- |
| Concurrent ranges | 4 | Avoid opening too many simultaneous scans. |
| Concurrent writes/range | 8 | Bound target writes spawned per page. |
| `pageSize` | 200 rows | Bound memory footprint and page size. |
| Total write attempts/s | 300 | Cap QPS including retries. |
| Permit wait queue | 64 | Prevent unbounded work accumulation when cluster slows. |
| Retries on transient errors | Up to 2 more attempts within deadline | Avoid amplifying incidents. |

**These numbers are tuning examples, not recommended defaults.** Real settings depend on replication factor, consistency level, row size, node count, network, compaction, partition distribution, and live application traffic.

### Gating Every Request

Place a **shared rate gate** in front of `CqlSession.executeAsync(...)`, counting retry attempts and page fetches as well. Illustrative Reactor sketch:

~~~java
// Pseudocode: rateGate is a shared component
// with a bounded queue and explicit deadline.
Mono<Void> writeWithRateLimit(Row row) {
    return rateGate.acquireWritePermit()
        .then(Mono.defer(() -> writeEvent(row)));
}
~~~

Replace `this::writeEvent` in `copyPage` with `this::writeWithRateLimit`. This is pseudocode because `rateGate` must be implemented via a token bucket or rate-limiter library suited to your stack. If a job runs across multiple pods, enforce a **job-wide quota** or fixed per-pod allocation; a 300 RPS limit **per pod** across 10 pods generates 3,000 RPS total.

Quotas must count **attempts**, not just logical rows; each retry is a real request. Do not let waiting queues exceed request deadlines; a request spending most of its budget in a queue will likely time out before executing CQL.

### Java Driver Throttling

Java Driver 4.x provides `ConcurrencyLimitingRequestThrottler` to limit in-flight requests and queue depth at the `CqlSession` level:

~~~hocon
datastax-java-driver {
  advanced.throttler {
    class = ConcurrencyLimitingRequestThrottler
    max-concurrent-requests = 64
    max-queue-size = 128
  }
  basic.request.timeout = 5 seconds
}
~~~

These values are illustrative; verify configuration against your driver/application version. The driver throttler does not enforce a **job-wide** RPS limit and does not replace a rate gate. Avoid configuring oversized queues in both the application and the driver, causing double-queued requests and inflating timeouts to mask the bottleneck.

### Adaptive Backoff

Workers must be able to **pause** when production traffic degrades. Watch p95/p99 latency, `ReadTimeout`, `WriteTimeout`, `Overloaded`, queues, CPU/I/O, GC, compaction, dropped messages, and retry rates. When metrics cross defined thresholds, lower concurrency/RPS or stop claiming new ranges; ramp back up gradually once stable.

Never look only at cluster-wide average CPU. A single hot partition or dense/tombstone-heavy token range can overload one replica group while other nodes appear idle.

## 7. Syncing New Changes During Backfill

**Scanning the token ring does not create a cluster-wide transactionally consistent snapshot.** After a worker finishes a range, the application may still insert, update, or delete rows inside that very range. Running a one-off backfill and immediately switching queries can lose changes made during the scan.

A safer migration roadmap:

~~~mermaid
flowchart LR
    A["Create target table"] --> B["Dual-write or CDC"]
    B --> C["Historical backfill"]
    C --> D["Catch up change stream"]
    D --> E["Reconciliation + shadow read"]
    E --> F["Gradual read traffic shift"]
    F --> G["Hold rollback window"]
~~~

**Dual-write:** the application writes to both source and target. Never assume operations across different partitions form an ACID transaction; one side may succeed while the other fails. Maintain operation IDs, retries/reconciliation, and handling for ambiguous write outcomes.

**CDC / change stream:** data is written to the source and emits change events to the target. The job must track offsets/watermarks, lag, replays, and out-of-order handling. Never assume global ordering across all partitions unless the CDC system guarantees it.

**Write pause:** occasionally viable for small datasets with an approved maintenance window; confirm no other writers or message consumers continue mutating data.

### Replaying Old Data Can Overwrite New Data

Suppose backfill reads a record with `state=NEW` at T1; the app updates `state=PAID` in the target at T2; then backfill writes the old record at T3. Cassandra applies **cell-level last-write-wins by timestamp**. If the backfill write carries a newer timestamp, stale data can **overwrite** newer data.

Mutable rows require an explicit strategy:

1. Maintain a **monotonic version or logical timestamp** applied consistently across source, target, and change events.
2. If copying write timestamps from source, remember `writetime(column)` is **per cell**, not an automatic valid snapshot of the whole row.
3. Replay the change stream from the proper watermark and reconcile post-backfill so stale backfill never beats newer updates.
4. Propagate **DELETEs/tombstones** in proper order; never resurrect deleted rows.
5. Design explicitly for **TTLs, counters, collections, and LWT**. Copying a TTL row via a fresh insert without TTL can extend data lifetime improperly; retrying counter increments can over-count.

For **immutable** events in our example, the same `event_id` maps deterministically to one target key and constant values. Replaying the same UPSERT generally yields the same outcome as a single write, provided no TTL or external side effect varies across attempts.

Never use large cross-partition `BATCH`es as a throughput shortcut. Cassandra batches serve specific purposes with defined guarantees; they neither replace request throttling nor provide general multi-table ACID transactions for migrations.

## 8. Retries and Error Handling During Backfill

Long-running backfills must treat node failures, timeouts, and restarts as expected. Yet retries are safe only when the write operation can be repeated safely.

| Error | Meaning | Handling |
| --- | --- | --- |
| `UnavailableException` | Insufficient live replicas for CL. | Throttle/pause job, inspect RF/CL and nodes; bounded retry when justified. |
| `ReadTimeoutException` | Read page missed timely replica responses. | Retry uncheckpointed page/range; **never treat as end-of-data**. |
| `WriteTimeoutException` | Some replicas may have applied the mutation. | Do not assume write failed; replay only if idempotent or reconciled. |
| `OverloadedException` | Coordinator is overloaded. | Reduce concurrency/RPS, backoff with jitter; avoid immediate retry storms. |
| `RequestThrottlingException` | Driver hit in-flight/queue cap. | Reduce admission rate; monitor queue depth and deadlines. |
| `DriverTimeoutException` | Driver-side request deadline expired. | Treat outcome as uncertain, check deadline and replayability. |
| Bad CQL/schema/serialization | Permanent logic bug. | Mark unit `FAILED`, fix migration; never retry infinitely. |

Suppose a worker writes 199/200 rows of a page before hitting `WriteTimeout`. Replaying the page/range UPSERTs those 199 rows again. This is **at-least-once processing**. For immutable data with deterministic target keys, replay is acceptable; for counters or external side effects like emails or payments, replay can duplicate effects.

Set `setIdempotent(true)` on statements **only after verifying real idempotency**. Avoid stacking retry layers (driver, service, HTTP) that multiply a single record into dozens of attempts. Every retry must count against the rate budget and overall deadline. If a unit fails persistently, transition it to `FAILED` and keep independent units moving rather than blocking all workers on one bad range.

Consistency levels must fit business requirements: `LOCAL_ONE` can reduce latency yet risk reading stale replicas; `LOCAL_QUORUM` requires enough local-DC replicas. Never lower CL solely to speed up backfill without assessing data accuracy and reconciliation impact.

## 9. Verifying Data Before Cutover

Every work unit reaching `DONE` only proves workers completed their scheduled scan. Switching queries to the target table requires reconciliation:

1. **Coverage:** did the manifest cover the full token ring or every partition key? Are first/last ranges and inclusive/exclusive bounds exact?
2. **Key parity:** does the target `event_id` set match the source at the defined watermark? Are there gaps or extras from source churn, retries, or TTLs?
3. **Content accuracy:** are `account_id`, `occurred_at`, `event_type`, and UTC `month_bucket` accurate? Do clustering queries return valid results?
4. **Freshness:** have dual-write or CDC caught up with no lost events or half-failed writes?
5. **Recoverability:** did crashes/restarts or lease expirations introduce missing data or duplicate bugs?
6. **Performance:** do partition sizes, p95/p99, page counts, tombstones, and new query load meet SLOs?

### Do Not Rely Only on `COUNT(*)`

`COUNT(*)` on large Cassandra tables can be very expensive, and two tables with matching row counts can still differ in keys or values. Compare **by key or partition** and canonical hashes over normalized data, anchored to a watermark explaining in-flight changes:

| Metric | What It Verifies | Limitation |
| --- | --- | --- |
| `rows_read` | Source rows observed. | Can double-count on retries; source may mutate. |
| `write_ack` | Writes acknowledged by driver. | Does not prove target data is wholly accurate. |
| Missing target keys | Events needing replay/repair. | Must account for CDC lag and reconciliation timing. |
| Mismatched values | Mapping, version, or copy bugs. | Requires normalized formats and watermark-aligned comparison. |
| CDC high watermark/lag | How far changes have propagated. | Does not catch silent event-processing bugs. |
| Target P99 | Performance under new access pattern. | Must test across real accounts and partition shapes. |

**Shadow reads** can query the new table for a small fraction of requests while the API returns the source result, then compare outputs semantically. Shadow comparisons must also be **throttled**, scrub sensitive data from logs, and distinguish legitimate replication lag from real migration bugs. Shift live traffic only when mismatch rates and SLOs meet targets.

## 10. Observing Progress and Operating the Backfill

Emit metrics tagged by job, operation, and error class—never add `event_id`, `account_id`, or individual tokens as metric labels due to high cardinality and PII risks.

| Illustrative Metric | Purpose |
| --- | --- |
| `backfill_units_total{state}` | Units in `PENDING`, `LEASED`, `DONE`, `FAILED`. |
| `backfill_rows_read_total` | Rows read (and rows replayed if tracked separately). |
| `backfill_write_attempts_total{result}` | Total write attempts, including retries. |
| `backfill_inflight` | Active read/write requests in flight. |
| `backfill_page_fetch_duration_seconds` | Latency per page fetch. |
| `backfill_throttle_wait_seconds` | Time spent waiting on quota permits. |
| `backfill_retries_total{error_class}` | Retry rate and failure categories. |
| `backfill_cdc_lag_seconds` | Change-sync propagation lag. |
| `backfill_reconciliation_mismatches_total{type}` | Key/value/version/TTL discrepancies. |

These names are **application-defined metrics**, not built-in Java Driver metrics. Pair them with driver/Cassandra metrics for pending tasks, request latency, connection pools, dropped messages, compaction, CPU, disk I/O, and GC.

### Phased Runbook

1. **Prepare:** create target schema, verify RF/CL, partitioner, key catalog or token manifest, checkpoint store, dashboards, and pause controls.
2. **Canary:** run a few representative ranges/partitions including large/hot ones; validate mapping accuracy and production traffic impact.
3. **Ramp:** scale concurrency/RPS within SLOs rather than chasing peak throughput at all costs.
4. **Incident:** stop claiming new units, lower quotas, preserve checkpoints safely, triage error classes, and resume once cluster stabilizes.
5. **Reconcile:** complete historical backfill, watch CDC lag, verify key/value parity, and run shadow reads.
6. **Cutover:** gradually shift read traffic to the new table while keeping a rollback window and observability active.
7. **Cleanup:** remove legacy read/write paths or drop the source table only after proving zero dependencies and meeting retention/recovery rules.

## 11. Practice Scenario

**Context:** `events_by_id` holds 80 million immutable events; the new API needs to query `events_by_account_month`. Live traffic continues arriving, and multiple applications share the cluster.

A sound plan:

1. Prepare the target schema and a recoverable dual-write/CDC path.
2. Generate a token manifest spanning the Murmur3 space (or a complete `event_id` catalog); split into small leased/checkpointed units.
3. Canary a few small ranges. Start with settings like `pageSize=200`, 4 ranges, and 8 writes/range as illustrated, then tune using real measurements.
4. Apply a job-wide rate gate, bounded queue, and deadlines. Throttle down whenever production p99 spikes or Cassandra reports `Overloaded`.
5. Checkpoint `DONE` only after every page and write is acknowledged. On mid-unit crash, replay idempotently.
6. Catch up live changes, verify key/value parity, and benchmark target queries under realistic workloads.
7. Shift read traffic gradually, monitor discrepancies and latency, and only later decide to retire the old table.

**Self-check questions:** Why can checkpointing via `token(pk) > lastToken` drop rows? Why does `flatMap(..., 8)` not cap cluster-wide load? Does `WriteTimeout` mean the row was definitely not written? Why can a stale backfill overwrite a newer UPDATE? And why is every range being `DONE` still insufficient for cutover?

## 12. Summary

Backfilling in Spring Data Cassandra is a problem of **resource-bounded distributed data orchestration**. When a complete partition-key catalog exists, read directly by partition. Otherwise, split the token ring into contiguous intervals covering the token space, page safely, and checkpoint per completed unit. Both strategies require bounding **concurrency, RPS, queues, and deadlines** alongside idempotent retries.

For mutable datasets, backfill migrates only historical rows; dual-write/CDC, versioning/tombstones/TTLs, reconciliation, and shadow reads establish the safety foundation for cutover. Design the target table around the new query's partition key and measure actual performance before shifting traffic.

### References

- [Apache Cassandra — Data modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/).
- [Apache Cassandra — Architecture and partitioners](https://cassandra.apache.org/doc/latest/cassandra/architecture/).
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/).
- [Java Driver 4.x — Asynchronous API](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/async/).
- [Java Driver 4.x — Paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/).
- [Java Driver 4.x — Request throttling](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/throttling/).
- [Spring Data Cassandra — Reference Documentation](https://docs.spring.io/spring-data/cassandra/reference/).
