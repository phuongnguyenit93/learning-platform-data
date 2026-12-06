# Verifying Recoverability, State Management, and Output Sinks of Processing Tools

> **Scope:** Data processing tools in the **DATA_PROCESSING** module. This lesson focuses on verifying that a pipeline still produces accurate results under failure, persisting and restoring processing state, and selecting and controlling output destinations (*sinks*). These principles apply to pipelines performing normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections/Stream API, as well as batch, streaming, and distributed systems.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **recoverability**, **processing state**, and **sink correctness**; identify failure boundaries for each component.
2. Explain *at-most-once*, *at-least-once*, *effectively-once*, and the conditions required for *exactly-once* within a defined scope.
3. Design identifying keys, state, checkpoints, and replay strategies for pipelines involving aggregations, joins, or time windows.
4. Choose safe ways to write to files, databases, or message systems; handle retries, duplicate writes, partial writes, and partial failures.
5. Build deliberate fault-injection tests, measure recoverability, and verify outputs after re-runs.

## 2. Running Example: Order Revenue Aggregation

Suppose a source provides records `{eventId, orderId, customerId, amountCents, eventTime}`. The pipeline must filter invalid records, normalize data, group by customer and day, and write total revenue to a reporting database.

```mermaid
flowchart LR
    S[Source: file / queue] --> V[Validate + normalize]
    V --> D[Deduplicate by eventId]
    D --> G[Group / window / aggregate]
    G --> K[(State / checkpoint)]
    G --> O[(Sink: DB / file / queue)]
    O --> C[Mark source progress]
    K -. restore .-> G
```

On a normal run, each record arrives once and results look right. Yet we must still answer:

- If the process stops **after writing to the DB but before saving the offset**, will re-read records double revenue?
- If the tool writes half a file and runs out of disk space, will readers see the corrupted partial file?
- If the process restarts, where do the processed `eventId` set and windowed totals live?
- If events arrive late or out of order, are previously published totals updated properly?
- If the sink is slower than the source, do queues and memory grow unboundedly?

These questions must be verified experimentally; a single clean run only proves the *happy path*.

## 3. Three Layers of Guarantees to Consider Together

| Layer | What Must Be Protected | Failure Example | Handling / Verification |
| --- | --- | --- | --- |
| Source & read progress | Records can be re-read when needed; none skipped | Process crashes before committing offset | Replay from saved position; reconcile input record counts |
| Processing state | Aggregations, windows, join keys, deduplication sets | Restart wipes an in-memory `HashMap` | Durable snapshots/checkpoints or recompute from source |
| Output destination (*sink*) | No missing, duplicated, misordered, or incomplete results exposed | DB commit succeeds while client gets timeout | Writes with idempotency keys, transactions, atomic publish |

**Pipeline reliability cannot be inferred from a single library.** `Stream.map()`, `filter()`, and `collect()` express transformations; `parallelStream()` and `CompletableFuture` support concurrent execution, yet neither provides durable checkpoints, replay, source-coupled transactions, or duplicate-write prevention. Streaming/distributed frameworks may offer these mechanisms, but they still require compatible sink configuration.

### 3.1. Understanding Processing Guarantees Accurately

| Guarantee Level | Typical Failure Behavior | Conditions or Limits |
| --- | --- | --- |
| *At-most-once* | Records may be lost, usually not reprocessed | Marks progress before processing; no replay |
| *At-least-once* | Does not drop durably stored source records under recovery assumptions, though items may be reprocessed | Marks progress only after successful processing; source retains data |
| *Effectively-once* at sink | May execute multiple times, yet business effect appears only once | Proper idempotency keys or upsert/transaction design |
| *Exactly-once* within a boundary | Observed state and output match applying every event once | Requires coordinated consistency across state, source, and sink, e.g., checkpoints + transactional sink or a single shared transaction |

For instance, reading from Kafka *at-least-once* and deduplicating by `eventId` in PostgreSQL can achieve **effectively-once impact on that target table**. That alone does not prove an email, external HTTP call, or multi-system pipeline is *exactly-once*.

### 3.2. Why Write Order Matters

With a replayable source and an idempotent sink:

1. Read the record, validate it, and compute a stable identifying key.
2. Persist the result and deduplication marker within **the same sink transaction** (when possible).
3. Only after the sink confirms commit, mark read progress (offset/checkpoint) at the source.
4. If step 3 fails, re-read the record and let the sink recognize it was already applied.

Marking progress **before** sink commit risks data loss on a mid-flight crash. Conversely, if the sink allows duplicate blind writes like `total = total + amount` without deduplication, a crash before offset commit risks double counting.

## 4. State Design and Management

*State* is any information retained across multiple records or runs. Beyond final results, state typically includes:

| State Type | Example | Decisions Needed |
| --- | --- | --- |
| Keyed aggregation | Total revenue by `customerId` and day | Key structure, data types, concurrent updates, overflow |
| Join | Order record awaiting missing customer data | Retention duration, missing-side handling, late arrivals |
| Window | Totals over 5-minute windows | Event time vs. processing time, watermarks, late data |
| Deduplication | Already-applied `eventId` values | Retention long enough to cover replay window |
| Progress | File position, partition offset, batch ID | Commit strategy, compatibility across partition rebalances |
| Versioning | Snapshot schema and version | Upgrades, reading older snapshots, rollbacks |

**In-memory state** (`HashMap`, `HashSet`) fits small batches or fully recomputable jobs. It disappears when a process exits and is unsafe if multiple workers mutate the same key without synchronization. **Durable state** can reside in a DB, dedicated state store, durable checkpoints on storage, or be rebuilt from retained input logs.

Operational principles:

- Use stable, business-meaningful keys. For windows, use `(customerId, windowStart)` rather than worker processing clock time if event-time semantics apply.
- Partition data by key so state updates for the same key follow clear ordering; distributed additions must consider concurrency and replayability.
- Checkpoints must capture **consistent state alongside source position** or guarantee identical recomputation from that source position. Saving new state with an old offset risks re-applying updates.
- Define state retention and cleanup (TTL); expiring deduplication `eventId` entries too early turns late replays into new records.
- For *event-time* streaming, document watermarks, *allowed lateness*, and revision policies for already-published results. TTLs, watermarks, and replay horizons must align.
- Version snapshots alongside input metadata; test restoring prior versions before deploying. Corrupted snapshots must be detected (e.g., via checksums), never silently replaced with empty state.

**Example:** If daily revenue closes at 00:05 but orders can arrive 30 minutes late, the pipeline needs a policy to revise the window, emit adjustments, or route late items to reconciliation. Silently dropping late events causes undercounting without raising any exception.

## 5. The Output Sink Determines Observable Recoverability

A sound sink provides **result keys**, **commit rules**, **duplicate detection**, and **a way to read completed outputs**. Choose sinks based on data shape and query needs:

| Sink | Strengths | Controls Needed |
| --- | --- | --- |
| Memory / collections | Very fast, convenient for tests and intermediate steps | Lost on restart; persist durably if it is final output |
| Local file / CSV / JSON | Portable, fits batch workflows | Partial writes, filename collisions, atomic rename, filesystem durability |
| Object storage | Suits large batches and versioned datasets | Publish via manifest/pointer; multiple objects lack cross-object transactions |
| Relational database | Transactions, unique constraints, upserts | Contention, locks, ambiguous timeouts, schemas/indexes, batch sizing |
| Message broker / log | Broadcasts to multiple consumers, supports replay | Offsets/transactions, per-partition ordering, consumers still need idempotency |
| External API / service | Direct integration | Timeout retries can double-call; needs idempotency keys or reconciliation |

**Never treat a successful `write()` return as proof data is safe in all circumstances.** Distinguish data sitting in a buffer, a closed file, a committed transaction, published visibility, and replicated backups. Each tier carries different durability assumptions.

### 5.1. Example: Idempotent PostgreSQL Sink in One Transaction

Suppose we sum `amountCents` per customer with a unique `eventId` per business event. Both tables live **in the same PostgreSQL database**:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY
);

CREATE TABLE customer_totals (
    customer_id VARCHAR(128) PRIMARY KEY,
    total_cents BIGINT NOT NULL DEFAULT 0
);
```

Java function using JDBC; inputs have been validated in a prior step:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

record RevenueEvent(String eventId, String customerId, long amountCents) {}

final class RevenueWriter {
    static void applyOnce(DataSource ds, RevenueEvent event) throws SQLException {
    try (Connection connection = ds.getConnection()) {
        connection.setAutoCommit(false);
        try {
            int inserted;
            try (PreparedStatement mark = connection.prepareStatement("""
                    INSERT INTO processed_events(event_id)
                    VALUES (?) ON CONFLICT DO NOTHING
                    """)) {
                mark.setString(1, event.eventId());
                inserted = mark.executeUpdate();
            }

            if (inserted == 1) {
                try (PreparedStatement total = connection.prepareStatement("""
                        INSERT INTO customer_totals(customer_id, total_cents)
                        VALUES (?, ?)
                        ON CONFLICT (customer_id) DO UPDATE
                        SET total_cents = customer_totals.total_cents
                                          + EXCLUDED.total_cents
                        """)) {
                    total.setString(1, event.customerId());
                    total.setLong(2, event.amountCents());
                    total.executeUpdate();
                }
            }
            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}
}
```

Why is this example recoverable?

- The `PRIMARY KEY` on `processed_events.event_id` ensures an event is recorded only once; for duplicates, `inserted == 0`, so totals are not incremented again.
- The deduplication marker and total update **commit or roll back together**. If the process fails before commit, re-running executes cleanly; if it committed before saving the offset, re-running skips the increment.
- `ON CONFLICT ... DO UPDATE` performs the increment inside the DB, avoiding lost updates from read-modify-write races under concurrency.

**Explicit limitations:** `ON CONFLICT` is PostgreSQL syntax, not universal SQL; the code requires stable event IDs never reused for different events, and should detect conflicting payloads under the same ID. If the connection drops during `commit()`, the client cannot tell whether commit succeeded: query or replay with the same `eventId` rather than assuming failure and adding manually. Processed markers must be retained long enough to cover replay policies or replaced by durable reconciliation. This guarantees atomicity across **two tables in one DB**, not across external APIs or files.

### 5.2. Example: Batch File Output via Temp File and Atomic Publish

Never write work-in-progress directly to the path readers consume. On filesystems supporting atomic move within the same filesystem, write to a temporary file in the same directory and publish only once complete:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class BatchFileWriter {
static void publishBatch(Path destination, byte[] content) throws IOException {
    Path target = destination.toAbsolutePath();
    Path directory = target.getParent();
    Files.createDirectories(directory);
    Path temporary = Files.createTempFile(directory, "batch-", ".tmp");
    try {
        Files.write(temporary, content,
                StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING);
        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE)) {
            channel.force(true);
        }
        Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE);
    } finally {
        Files.deleteIfExists(temporary);
    }
}
}
```

Choose **immutable target filenames keyed by `batchId`** so one batch never overwrites another. If the destination already exists, verify whether it matches the same content/batch rather than blindly overwriting. `ATOMIC_MOVE` can throw `AtomicMoveNotSupportedException`; when atomicity is mandatory, **never** silently downgrade to a non-atomic move. `FileChannel.force(true)` flushes file data, though atomic rename does not automatically sync parent directory metadata on all systems; power-loss durability requires checking filesystem semantics and directory fsync behavior. For object storage, upload immutable object keys and publish a manifest or pointer once uploads verify completely.

## 6. Retries, Backpressure, and Error Types to Distinguish

Not every exception should be retried. Recommended policy:

| Situation | Appropriate Action |
| --- | --- |
| Network timeout, transient sink overload | Bounded retry with exponential backoff and jitter; keep the same idempotency key |
| Malformed schema, missing required fields | Route to quarantine/DLQ with reason per data policy; do not retry infinitely |
| Valid duplicate event | Skip duplicate side effect; increment dedup metric |
| Out of storage space | Pause/throttle intake, alert, protect state; resume only after capacity returns |
| Corrupted or incompatible state/checkpoint | Never initialize empty state and report success; restore valid backup or verified replay |
| Sink persistently slower than source | Backpressure, bounded queues, concurrency and batch size limits; address growing lag |

When processing concurrently via `ExecutorService`, `CompletableFuture`, or partitions, bound **queued tasks**, batch sizes, timeouts, and state size. Unbounded queues exhaust RAM long before retries help. When stopping mid-run, preserve consistent recovery points and fence in-flight workers so they cannot keep writing after the batch is marked failed.

## 7. Testing Recovery with Controlled Fault Injection

Create a small input set whose result can be calculated by hand:

| `eventId` | `customerId` | `amountCents` | Notes |
| --- | --- | ---: | --- |
| `e-01` | `A` | 1.000 | Valid |
| `e-02` | `A` | 2.000 | Valid |
| `e-01` | `A` | 1.000 | Replay of `e-01` |
| `e-03` | `B` | 500 | Valid |

Expected result after processing and every recovery: `A = 3.000`, `B = 500` (in cents), **three unique eventIds**. Distinguish reading 4 lines from applying 3 events: a valid replay must not add twice.

### 7.1. Minimum Test Matrix

| Test | Injection Point | PASS Evidence |
| --- | --- | --- |
| Baseline run | No errors | Valid count, totals, output count match oracle |
| Crash before sink commit | After computing state or right before `commit()` | Restart/replay loses no events; uncommitted data does not appear |
| Crash after sink commit | After `commit()`, before offset commit | Replay does not double totals; progress eventually converges |
| Lost write response | Sink commits while client times out | Retry with same key produces one business effect |
| Restart from checkpoint | After several batches/windows | State and offsets restore consistently; output matches clean run |
| Duplicate / out-of-order events | Replays and shuffled inputs | Totals follow contract; late data follows policy |
| Corrupt / poison event | Bad schema or invalid value | Isolated, observed, handled per policy; healthy events proceed |
| Slow / congested sink | Throttle sink, speed up source | Memory, queues, wait times stay bounded; backpressure engages |
| Disk full / connection drop | Mid-file, state, or DB write | Partial output not published; error reported with recovery path |
| Cross-version restore | Snapshot from prior app version | Compatible or fails cleanly with migration procedure |

### 7.2. Repeatable Testing Procedure

1. **Lock the contract:** define event IDs, validity rules, time zones/event time, duplicate/late policies, and what counts as committed.
2. **Build an independent oracle:** for small datasets, compute expected totals without reusing the production code under test.
3. **Execute a clean run:** record output checksums, input/valid/invalid/duplicate counts, final state, and offsets.
4. **Inject faults at explicit boundaries:** right before/after `commit`, after checkpoints, during file publish, and on timeouts using fake sinks, fault-injecting proxies, or process kills in test environments.
5. **Restart/replay per operational runbook:** do not wipe DBs, state, or checkpoints before recovering; running fresh on empty data only tests recomputation, not recovery.
6. **Compare via invariants:** totals, unique ID counts, output counts, absence of partial writes, offsets/state, and per-key values must match the oracle. For unordered sinks, compare by key or multiset rather than line order.
7. **Repeat across timing boundaries:** especially around *sink commit* and *source progress commit*; log batch ID, event ID, and checkpoint ID for traceability.

Critical tests should run as **integration tests** against real DB/broker/storage instances in test environments. Pure mocks cannot verify transaction isolation, real timeout behavior, atomic renames, or multi-worker race conditions.

### 7.3. Measuring Recoverability

Track at minimum: read/valid/error/dedup counts, retry counts, backlog depth, end-to-end latency, checkpoint duration, restore duration, records replayed, sink errors, and reconciliation discrepancies. Useful operational metrics:

- **RTO** (*Recovery Time Objective*): maximum acceptable downtime before processing resumes.
- **RPO** (*Recovery Point Objective*): maximum acceptable data loss, usually expressed in time; must match actual source durability and replay retention.
- **Post-recovery lag and backlog:** a restarted process whose backlog does not drain has not yet restored business throughput.

An RPO of zero is only realistic when sources retain data and commit boundaries allow replay without loss or double application. Measure RTO/RPO **during drills** under operational constraints rather than leaving them as paper targets.

## 8. Common Design Bugs and Fixes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Totals inflate after every restart | Additive replay without idempotency | Use durable event IDs and deduplicating transactions |
| Output files occasionally truncated | Writing directly to path read by consumers | Write temp file, fsync, then atomic rename or manifest publish |
| No crash yet numbers are short | Late events dropped, parse errors swallowed, short TTL | Track metrics/quarantine, enforce event-time policies and reconciliation |
| Restored state diverges from clean run | Checkpoint misaligned with offset or serialization changed | Keep snapshot/offset atomic, version state, test migrations |
| CPU/RAM spikes endlessly when sink slows | Unbounded retries, unbounded buffers | Add backpressure, bounded queues, retry/concurrency caps |
| Reports success even though a partition failed | Uncollected errors from tasks/futures | Aggregate every task outcome; fail batch if incomplete |
| Duplicate processing after state cleanup | TTL shorter than replay window | Align retention with replay contract and test late replays |

## 9. Production Readiness Checklist

- [ ] Expected outputs and input/output identifying keys defined; independent reconciliation data available.
- [ ] Scope of *at-least-once*, idempotency, or *exactly-once* specified explicitly at each boundary.
- [ ] State, retention, partition keys, checkpoints, and restore steps defined; version upgrades tested.
- [ ] For joins/windows: event time, watermarks, allowed lateness, and output update rules finalized.
- [ ] Sink supports deduplication or atomic publishing; partial writes cannot be read as complete outputs.
- [ ] Sink and source commit order verified; ambiguous timeouts handled safely.
- [ ] Retries are bounded, distinguishing transient failures from bad data; DLQ/quarantine and alerts configured.
- [ ] Queues, concurrency, memory, and intake rates throttled when sinks slow down.
- [ ] Tested crashes before/after commit, replays, duplicate writes, late events, disk full, and checkpoint restores.
- [ ] Dashboards/alerts monitor backlog, sink errors, retries, restore duration, and data drift; RTO/RPO rehearsed.

## 10. Self-Check

1. **Why can retrying after a DB timeout be dangerous?** Because a timeout does not reveal whether the transaction committed; non-idempotent increments can apply twice.
2. **Does `parallelStream().collect(groupingBy(...))` provide recovery?** No; you must still design input/progress persistence, state, sink writes, and error re-runs.
3. **When can a processed `eventId` marker be deleted?** Only when retention policies, replay windows, and business rules allow it, or another durable dedup guard covers it.
4. **Once a file is closed, is it safely published?** Not yet; ensure readers cannot observe half-written files and verify atomic publish and filesystem/object-store durability.
5. **What must a passing recovery test compare?** Results after crash + restore + replay against the oracle/clean run, including outputs, state, source progress, duplicates, and business invariants.

**Practical conclusion:** When evaluating any data processing tool, trace how a single record moves through **source → state → sink → progress commit** during both normal runs and crashes. Correctness after replay and observable output integrity are the decisive criteria for recoverability.
