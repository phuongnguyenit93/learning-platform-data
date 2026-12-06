# Testing Failures Between Output Writes and Progress Confirmation

In a data processing pipeline, finishing transformations **does not mean the data has been safely processed**. After normalizing, filtering, joining, or aggregating, the program still must **write results to storage** and **confirm how far it has processed** so the next run knows where to resume. If the process stops between those two steps, the system can write duplicate results or lose data.

This lesson belongs to the **Testing** chapter of the **DATA_PROCESSING** module. We test this failure window across both batch and streaming, from Java Collections/Stream API loops to consumers with offsets, checkpoints, or distributed processing systems. The objective is proving final data stays accurate after failures and recovery, not merely proving a clean run raises no exceptions.

## 1. Identifying the Two Independent Operations

Consider a consumer reading order events and updating total revenue:

1. Read event `order-42` at offset `42`, amount `100`.
2. Validate, normalize, and compute.
3. **Write output**: update total revenue in the database.
4. **Confirm progress**: write a checkpoint or commit an offset so the next run does not re-read the event.

In this example, suppose a dedicated checkpoint stores **the last successfully processed offset**, initially `41`. For a Kafka consumer, distinguish carefully: committing an offset to Kafka normally represents **the next offset to read**; after processing offset `42`, the committed value is typically `43`. Never conflate these two representations in code.

```mermaid
sequenceDiagram
    participant S as Event source
    participant W as Worker
    participant D as Result store
    participant P as Progress store
    S->>W: Event offset 42
    W->>W: validate / transform / aggregate
    W->>D: Write result
    D-->>W: Confirm durable write
    Note over W,P: Failure point to test
    W->>P: Confirm offset 42 processed
    P-->>W: Progress confirmed
```

If the worker dies **after the database commits the result but before the checkpoint commits**, restarting still sees checkpoint `41` and re-reads offset `42`. If an additive write runs again, total revenue jumps to `200` instead of `100`.

Reversing the order does not magically solve the problem: if you **confirm the offset before writing results** and the process crashes, the source considers the event done while the database received nothing. That causes **data loss**.

The key is pinpointing the **durability boundary**: a `write()` call returning, a message queued, a file closed, and a database transaction truly `COMMIT`ting can carry vastly different guarantees. Tests must inject faults right at the boundary where **the result is truly durable** while **progress is not yet durable**.

## 2. Define the Processing Contract Before Testing

Not every pipeline shares the same guarantee. Explicitly document at least four factors:

| Factor | Design Question | Example |
|---|---|---|
| Is the source replayable? | After restart, can unconfirmed records be re-read? | Kafka partition, immutable input files, batch with run ID |
| How are results written? | `INSERT`, keyed `UPSERT`, accumulation, object write, or API call? | Adding revenue differs from overwriting by `eventId` |
| Where is progress kept? | Offset, checkpoint, batch status, watermark, or session ID? | `processing_progress` table, Kafka offset commit |
| What is the correctness scope? | Zero loss, zero duplicate effects, ordering, or multi-sink atomicity? | Each order adds revenue only once |

Terms to distinguish:

- **At-most-once:** events can be dropped if confirmed before write effects succeed.
- **At-least-once:** unconfirmed events are replayed; **they can be processed and written multiple times**.
- **Exactly-once effect:** even if an event is re-read/reprocessed, **observable business effects at the sink occur only once** within the defined scope. Achievable via shared transactions or durable idempotency/deduplication; does not mean code executes only once.

In pipelines with `filter`, an excluded event may emit no output row yet **still must be marked processed** per checkpoint policy. With `join` and windowed aggregations, buffered state also participates in the contract: restoring offsets without matching state yields wrong outputs.

### Invariants to Prove

1. **No lost results:** every valid event accepted by the source and in processing scope eventually produces its expected effect, unless excluded by published rules.
2. **No duplicated effects:** replaying the same event does not inflate record counts, monetary amounts, or non-idempotent external calls.
3. **Progress never leads results:** the system does not confirm an event before its required effects are durably persisted, unless an atomic transaction protocol commits both together.
4. **Recoverable:** after failure, a worker restarts, re-reads the exact required range, and resumes forward progress.
5. **Consistent state:** checkpoints, aggregation state, watermarks, and emitted outputs align to the same processing point per the system's published guarantees.

## 3. Fault-Injection Matrix at Critical Moments

Use an event with stable identity `eventId=order-42`, offset `42`, value `100`, initial checkpoint `41`, and initial result sum `0`.

| When the Worker Fails | Durable State at Failure | Behavior on Restart | What to Assert |
|---|---|---|---|
| **Before writing** | No result yet, progress still `41` | Re-reads `42` and writes result | Final sum `100`, progress `42` |
| **Mid-write, commit unknown** | Either committed or rolled back | Must handle both outcomes safely | Final sum still `100` |
| **After result commit, before checkpoint** | Result `100`, progress `41` | Replays event `42` | Must not add up to `200` |
| **Mid-checkpoint, confirmation lost** | Checkpoint may be `41` or `42` | Continues or replays | Zero loss, zero duplicate effects |
| **After durable checkpoint** | Result `100`, progress `42` | Continues from next event | Does not rewrite `42` |
| **Checkpoint before write (flawed design)** | Progress `42`, result `0` | Source skips `42` | Test must catch lost `100` |

This matrix inspects **durable results** and **durable progress**, never relying on how many times a Java method was invoked. In particular, lost response from a sink or checkpoint store leaves state **indeterminate from the worker's view**: you cannot rely on an in-process boolean `writeSucceeded` to infer what actually committed.

## 4. Fix Patterns: Idempotency or Transactions

### 4.1. Idempotent Writes Using Stable Identifiers

If the same event replays, the sink must recognize it as **the same effect**. A key like `(pipeline, partition, eventId)` or a defined stable business key prevents duplicate writes. This key must **stay identical across retries, restarts, and rebalances**, never generated as a fresh UUID per attempt.

Examples:

- When output is a current-state record, `UPSERT` by immutable key and version, with rules blocking version regression.
- When output **adds revenue**, `UPSERT total = total + amount` is **not idempotent** by itself. You need a marker table of applied events, and marking + summing must run inside **the same transaction**.
- For file/object writes, use deterministic output naming, write to staging then publish atomically as storage supports, plus manifests or commit markers preventing duplicate publication.
- For external APIs, prefer idempotency keys supported by the receiver; if unsupported, handle dual-effect risk explicitly.

**Never insert into `processed_events` and update totals in two separate transactions**: the process can crash between statements, leaving state “processed” while revenue never increased.

### 4.2. Writing Results and Checkpoints in the Same Transaction

If both results and progress live inside **one transactional database**, commit them together. PostgreSQL-style SQL illustration:

```sql
BEGIN;

-- Lock the progress row for the exact job + partition in this transaction.
SELECT last_offset
FROM processing_progress
WHERE job = :job AND partition_id = :partition
FOR UPDATE;

-- Application verifies event is unprocessed and order is valid.
-- Table applied_events has UNIQUE(job, event_id).
WITH accepted AS (
    INSERT INTO applied_events (job, event_id)
    VALUES (:job, :event_id)
    ON CONFLICT (job, event_id) DO NOTHING
    RETURNING event_id
)
INSERT INTO daily_totals (day_bucket, total_amount)
SELECT :day_bucket, :amount
FROM accepted
ON CONFLICT (day_bucket)
DO UPDATE SET total_amount =
    daily_totals.total_amount + EXCLUDED.total_amount;

UPDATE processing_progress
SET last_offset = :current_offset
WHERE job = :job
  AND partition_id = :partition
  AND last_offset = :previous_offset;

-- Verify UPDATE affected exactly 1 row; otherwise ROLLBACK.
COMMIT;
```

Assumptions: the progress row is initialized; the app processes **in order within each partition**, holds the transaction lock until commit, and checks `:previous_offset`. When a record is already recorded in the checkpoint, the app skips or reconciles before executing SQL. Do not assume source offsets are always strictly contiguous: gaps can occur between records delivered to consumers, so track observed checkpoints rather than hardcoding offset arithmetic.

If the process dies **before COMMIT**, both revenue changes and checkpoint roll back. If it dies **after COMMIT**, both are durable. If the external broker did not receive the offset ack, the consumer may re-read, yet `applied_events` blocks double-counting and the DB progress shows the event already applied.

A database transaction **does not automatically pull external broker offset commits into the same transaction**. Achieving an exactly-once effect relies on replay rules, durable dedup, and sink boundaries. Across multiple independent sinks, you may need a transactional outbox, idempotent downstream consumers, or a coordination protocol; one DB `COMMIT` does not cover external side effects.

## 5. Java Tests: Simulating Crashes and Replays

The following example uses **Java 17+ and JUnit 5**. We simulate two separate durable stores: `FakeSink` holding total revenue and applied IDs, and `FakeProgress` holding the last confirmed offset. “Restarting” is modeled by re-running the processor against **the exact same two stores**. This is a unit test of the replay contract; it **does not** prove real database transactions or durability.

```java
import org.junit.jupiter.api.Test;
import java.util.HashSet;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class WriteThenConfirmTest {
    record Event(long offset, String eventId, long amount) {}

    static final class FakeSink {
        final Set<String> appliedEventIds = new HashSet<>();
        long totalAmount = 0;

        // In this fake, checking ID + summing is atomic.
        // Production must use durable transactions/conditional writes.
        void applyOnce(Event event) {
            if (appliedEventIds.add(event.eventId())) {
                totalAmount += event.amount();
            }
        }
    }

    static final class FakeProgress {
        long lastConfirmedOffset = 41;
    }

    enum CrashAt {
        NONE,
        BEFORE_WRITE,
        AFTER_WRITE_BEFORE_CONFIRM,
        AFTER_CONFIRM
    }

    static final class SimulatedCrash extends RuntimeException {}

    static void process(
            Event event,
            FakeSink sink,
            FakeProgress progress,
            CrashAt crashAt) {
        // Skip replay of an already confirmed event.
        if (event.offset() <= progress.lastConfirmedOffset) {
            return;
        }

        if (crashAt == CrashAt.BEFORE_WRITE) {
            throw new SimulatedCrash();
        }

        sink.applyOnce(event); // Simulate committed result.

        if (crashAt == CrashAt.AFTER_WRITE_BEFORE_CONFIRM) {
            throw new SimulatedCrash();
        }

        progress.lastConfirmedOffset = event.offset();

        if (crashAt == CrashAt.AFTER_CONFIRM) {
            throw new SimulatedCrash();
        }
    }

    @Test
    void replayAfterEachCrashKeepsExactlyOneBusinessEffect() {
        Event event = new Event(42, "order-42", 100);

        for (CrashAt fault : new CrashAt[] {
                CrashAt.BEFORE_WRITE,
                CrashAt.AFTER_WRITE_BEFORE_CONFIRM,
                CrashAt.AFTER_CONFIRM
        }) {
            FakeSink sink = new FakeSink();
            FakeProgress progress = new FakeProgress();

            assertThrows(SimulatedCrash.class,
                    () -> process(event, sink, progress, fault));

            // Simulate a fresh worker re-reading the event from source.
            process(event, sink, progress, CrashAt.NONE);

            assertEquals(100, sink.totalAmount,
                    "Revenue must not be lost or double-counted: " + fault);
            assertEquals(Set.of("order-42"), sink.appliedEventIds);
            assertEquals(42, progress.lastConfirmedOffset);
        }
    }

    @Test
    void redeliveryWithoutCrashAlsoDoesNotDoubleCount() {
        Event event = new Event(42, "order-42", 100);
        FakeSink sink = new FakeSink();
        FakeProgress progress = new FakeProgress();

        process(event, sink, progress, CrashAt.NONE);
        process(event, sink, progress, CrashAt.NONE);

        assertEquals(100, sink.totalAmount);
        assertEquals(42, progress.lastConfirmedOffset);
    }
}
```

Critical assertions check **the total value** `100`, **the applied ID set** containing only one ID, and **the confirmed offset** `42`. If `applyOnce` is changed to unconditional addition, the `AFTER_WRITE_BEFORE_CONFIRM` fault test fails because replay leaves total `200`. If the order changes to confirming before writing, the pre-write fault catches the lost revenue on rerun.

To extend this model beyond single-threaded tests, define per-partition ordering, atomicity of ID-check and total updates, locking against two workers racing on the same ID, and handling offsets processed before checkpoint persistence. In-memory `HashSet`, `long`, and variables **are not durability mechanisms in production**.

## 6. Upgrading from Unit Tests to Integration Tests with Real Faults

An exception-based unit test only simulates logical decisions. It does not reproduce a process killed mid-database-commit, unflushed buffers, transaction timeouts, network partitions, or consumer group rebalances. Integration tests require a **replayable source**, **real durable sink**, **checkpoint store**, and **spawning a fresh process** after fault injection.

### Repeatable Workflow

1. **Prepare data:** emit a small set with fixed keys, e.g., `A=100`, `B=50`, `C=20`; record expected sum `170` and unique `eventId`s upfront.
2. **Plant a controlled fault point:** use a fault hook firing right after the sink confirms commit and right before checkpointing. Stop the worker once at that exact boundary; never use `Thread.sleep()` to guess timing.
3. **Inspect intermediate state:** confirm the sink contains `A` while the checkpoint has not passed `A`. If the sink uses transactions, verify actual commit state.
4. **Start a fresh worker:** launch a new process/consumer with clean memory sharing the same source, sink, and checkpoint. Let the source replay `A`.
5. **Wait for a deterministic completion condition:** all test data is processed and progress reaches the target offset. Use bounded polling with explicit conditions rather than arbitrary sleeps.
6. **Final reconciliation:** output has the exact expected keys/sums, zero duplicates, zero extra side effects, valid checkpoint, and no swallowed errors in logs.
7. **Repeat at other boundaries:** before write, after write, mid-commit, after checkpoint, on lost ack, during retries, and with two workers racing.

Test flow diagram:

```mermaid
flowchart TD
    A[Seed data with fixed eventIds] --> B[Run worker]
    B --> C[Sink commits successfully]
    C --> D[Inject fault before checkpoint]
    D --> E[Start new worker]
    E --> F[Re-read from old offset]
    F --> G[Idempotent sink or safe transaction]
    G --> H[Checkpoint advances]
    H --> I{Reconcile output and progress}
    I -->|Match| J[Test pass]
    I -->|Lost or duplicated| K[Test fail]
```

For brokers with consumer groups, verify that partitions really reassign and offsets really re-read, rather than accidentally hitting the old worker's cache or memory. For databases, query from a separate connection post-commit to prove durability and visibility.

### Testing “Commit Succeeded Yet Response Lost”

When an app sends a write and the connection drops before receiving the response, **two valid server-side outcomes** exist: the transaction committed or it did not. Tests must provoke/verify both branches and then retry with the same `eventId`.

- If the commit **did not** occur, retry must apply the effect once.
- If the commit **did** occur, retry must recognize the prior effect and skip re-applying it.

Asserting only “do not retry on timeout” loses data on the uncommitted branch. Blindly doing “retry and add again” duplicates data on the committed branch.

## 7. Advanced Scenarios by Pipeline Type

| Pipeline Type | Fault to Inject | What Tests Must Guarantee |
|---|---|---|
| **File-reading batch** | Write target table then crash before marking batch done | Re-running the same `batchId` creates no duplicate exports; row counts reconcile |
| **Offset-based stream** | Sink commits yet broker misses offset commit | Redelivery does not inflate totals or re-insert records |
| **Windowed stream** | Emit window sum then crash before state checkpoint | Recovery does not emit the sum twice to sink or uses idempotent result keys |
| **Two-stream join** | Crash when one side updated state, output unconfirmed | Restores consistent state/offsets; no dropped or doubled join rows |
| **Distributed partitions** | Worker dies and partition reassigns to another worker | Only one state published; stale writers fenced via ownership/fencing tokens |
| **Multiple sinks** | Sink A commits, Sink B fails | Recovery brings system to contract-consistent state or logs compensating tasks |
| **Dead-letter queue** | Write bad record to DLQ then fail before checkpoint | No duplicate DLQ entries beyond policy; stable ID enables deduplication |
| **Backpressure** | Slow sink, full buffers, worker restart | Never confirm data still sitting in volatile buffers; memory stays bounded |

### Special Attention to Aggregate, GroupBy, and Join

Asserting “output row count did not grow” is often insufficient. With `Collectors.groupingBy(...)` or keyed aggregations, a replayed event may **create zero new rows** yet double the value inside an existing row. Therefore, assert **per-group values**, total amounts, item counts, and cross-checks between source and sink.

In stateful/windowed streaming, add cases for:

- Crash after updating in-memory state but before durable snapshot/checkpoint.
- Crash after emitting window results but before checkpointing corresponding offsets/state.
- Late event amending an already-emitted window; outputs carry versions or keys to update rather than double-adding.
- Reprocessed partition after rebalance; zombie writes from the old worker rejected via fencing tokens or safe ownership checks.

Even if a streaming engine claims internal state exactly-once, verify whether **external sinks** participate in the commit protocol or handle retries idempotently. Internal guarantees do not automatically cover external HTTP APIs or databases.

## 8. Designing Metrics and PASS/FAIL Criteria

Never rely on `log.info("processed")` to judge success. Logs can be written before commit, lost in a crash, or duplicated on retry. Inspect durable state directly.

| Metric / Assertion | Example for `A=100, B=50, C=20` | Bugs Caught |
|---|---|---|
| Unique `eventId` count with effect | `3` | Dropped events or multiple writes per key |
| Total business amount | `170` | Double counting even when row counts stay flat |
| Result key set | `{A,B,C}` | Missing or misassigned events |
| Final progress | Confirmed through entire input set | Stuck replay or checkpoint running ahead |
| Restart recovery | Fresh worker finishes within timeout | Unrecoverable crash or infinite retry loop |
| External side effects | Each task sharing an idempotency key executes at most once | Duplicate emails/payments/webhooks |
| Window consistency | Per-window sums match data and late-event policy | State/output out of sync with checkpoint |

When randomizing crash points, log the seed, IDs, fault location, checkpoint type, and final state for reproducibility. Separate outcomes into three buckets: **passed**, **failed due to invariant violation**, and **inconclusive** because fault injection missed the intended boundary.

A strong test **fails** if you intentionally swap the idempotent sink for an un-deduplicated addition, or move progress confirmation ahead of writing. That confirms the test genuinely catches the target bug.

## 9. Common Test Design Mistakes

**Asserting the function ran only once.** After restarts, reprocessing is completely expected and often required. Assert **effects at the sink**, not execution counts.

**Relying solely on in-JVM exceptions.** Simulated exceptions help at the unit level, yet fail to prove durability when a process dies abruptly. Add integration tests with real restarts and persisted external state.

**Confusing buffer writes with commits.** Kafka producers, DB drivers, or object storage clients often accept writes asynchronously. “After write” only makes sense when you know what confirms durability.

**Regenerating IDs on replay.** If workers generate a fresh random `eventId` on every attempt, dedup treats retries as brand-new events. Use source-provided IDs or deterministic record keys.

**Checking row counts only.** Aggregations can double values while keeping one row per key. Verify counts, values, and data constraints.

**Confusing read offset with processed offset.** Consumers can prefetch many records, process concurrently, and finish out of order. Never confirm past the earliest unfinished record.

**Ignoring secondary sinks.** If primary outputs and DLQ/audit/outbox carry business weight, specify which side effects need exactly-once semantics, which permit redelivery, and how partial commits recover.

**Treating a successful crash as a passing test.** The real requirement is **recovering after the crash** with accurate outputs. A test only proving the worker died at the right line verifies the fault injector, not data correctness.

## 10. Hands-On Exercise

Design a pipeline receiving `(eventId, productId, quantity)` events, filtering `quantity > 0`, grouping by `productId`, and updating a total-quantity table. The source can replay unconfirmed records; the sink and checkpoint reside in two separate systems.

1. Create data `E1=(A, X, 3)`, `E2=(B, X, 2)`, `E3=(C, Y, 4)`. Expected outcome is `X=5`, `Y=4`.
2. Inject a crash after adding `E2` to the result but before confirming progress. Re-run with the same IDs. If `X=7`, diagnose why and add durable deduplication.
3. Inject faults before writing and after checkpointing; verify zero dropped records and resumption from the proper offset.
4. Test the case where the sink commits yet the response is lost: does retrying create an extra effect?
5. Extend to 5-minute windows and two partitions: identify which checkpoints/state must synchronize to prevent wrong sums on replay.

**Completion criteria:** across all listed failure points, final results stay `X=5`, `Y=4`; zero valid events are lost, zero double counts occur, and progress confirms only after required effects are durable. Document the mechanism ensuring this (shared transaction, idempotent dedup, outbox, or equivalent sink guarantees) and add at least one deliberately broken test variant proving the suite catches the bug.
