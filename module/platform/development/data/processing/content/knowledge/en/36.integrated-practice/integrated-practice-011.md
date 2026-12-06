# Simulating Failures and Verifying Recovery Without Loss or Duplication

> **Chapter: Integrated Practice — `DATA_PROCESSING` module.** When building pipelines to normalize, filter, transform, group, join, and aggregate with Java Collections and the Stream API, passing the normal run is not enough. Batch jobs can halt between files; streaming jobs can replay events after a worker dies; distributed processors can reassign partition ownership. This lesson guides an integrated **fault injection → restart → replay → reconciliation** exercise aimed at never dropping valid events and never duplicating effects on outputs. The simulation uses Java 17 / JUnit 5, then extends to checkpoints, state, time windows, backpressure, real sinks, and operational runbooks.

## 1. Objectives and Pass Criteria

After this lesson, learners can:

1. Explain why **at-least-once delivery** causes double-counting if the sink is not idempotent.
2. Distinguish **processed in RAM**, **sink committed**, **source position persisted**, and **success acknowledged**: four milestones that do not happen simultaneously by default.
3. Build a processor with **event identities**, updating totals and processed markers inside an atomic boundary before advancing checkpoints.
4. Inject failures at three or more points, start a new worker from simulated durable state, and reconcile against an independent oracle.
5. Design additional verification checks for bad records, data mutations/deletions (CDC), time windows, multiple partitions, and real sinks.

**PASS criteria for the simulation:** over the fixed dataset, after every recovery path the run completes to the final offset; per-customer totals match recomputation; every valid `eventId` applies its business effect once; checkpoints never drift past committed effects; and conflicting payloads sharing an ID are never silently accepted.

## 2. Defining "No Loss or Duplication" Precisely

Three concepts to separate:

| Property | Meaning | Insufficient on its own |
| --- | --- | --- |
| **At-most-once** | May drop events to avoid redelivery | Fails zero-data-loss requirements |
| **At-least-once** | May redeliver events until acknowledged | Does not prevent double-counting in totals |
| **Effectively-once at sink** | Multiple deliveries produce **a single committed business effect** | Does not imply every side effect in every external system is exactly-once |

In this exercise, the source is an immutable list of events with contiguous `offset` positions. The model achieves **effectively-once effects on one sink** via `eventId` and a logical transaction; source checkpoints persist **after** sink commits. The simulation does not claim to prove end-to-end exactly-once across separate DBs, brokers, external APIs, or multiple independent sinks.

**Invariants to verify:**

- **No loss:** for every source position marked complete, its event has a durable outcome: applied once, recognized as a valid replay, or durably quarantined per error policy.
- **No duplication:** one `eventId` with the same payload contributes to totals once, regardless of how many times it is reread or repeated across offsets.
- **Correct result:** per-key sink totals equal recomputation over unique contributing `eventId`s at **the same source cut and rules**.
- **Repeated recovery:** restarting a worker again after completion changes neither outputs, recorded IDs, nor source position.

Invariants depend on the input contract. Two events with the same `eventId` but differing payloads constitute a **conflict requiring handling**, never arbitrarily picking the first one and calling it "deduplicated."

## 3. Scope and Fixed Dataset of the Exercise

We process **append-only, immutable** order events. Each event has `offset`, `eventId`, `customerId`, whole-cent amount, and status. Customer keys are normalized (trim outer whitespace, uppercase via `Locale.ROOT`). Only `PAID` records with `amountCents > 0` contribute revenue. `PENDING` and zero-cent records are still recorded as processed without incrementing totals.

**Sample input dataset:**

| Offset | Event ID | Customer | Cents | Status | First-time effect |
| ---: | --- | --- | ---: | --- | --- |
| 0 | `e1` | ` a ` | 100 | PAID | A +100 |
| 1 | `e2` | B | 200 | PAID | B +200 |
| 2 | `e3` | A | 50 | PENDING | Not added |
| 3 | `e2` | B | 200 | PAID | Exact duplicate `e2`: not added |
| 4 | `e4` | A | 25 | PAID | A +25 |
| 5 | `e5` | B | 0 | PAID | Not added |

Hand-calculated oracle:

- Read **6 positions**, containing **5 distinct `eventId`s**.
- **3 events contribute money**: `e1`, `e2`, and `e4`.
- Totals: `A = 125` cents, `B = 200` cents; pipeline grand total = **325 cents**.
- Final completed offset is **5** (0-indexed).

> This example **does not** model CDC updates/deletes. If `e2` is amended from 200 to 250, you cannot simply resend `e2` with a new payload expecting an automatic update: the current model flags a conflict. CDC requires `recordId + version`, retaining before/after images and applying deltas or rebuilds. We keep an append-only example first to highlight fault injection and replay protection before scaling.

## 4. Simulation Architecture and Commit Order

```mermaid
flowchart LR
    A[(Immutable offset-ordered source)] --> B[Worker / validate]
    B --> C{Sink transaction}
    C --> D[(eventId ledger + keyed totals)]
    D --> E[(Checkpoint offset)]
    E --> F[ACK / complete]
    B -.-> X1[Inject fault before sink]
    D -.-> X2[Inject fault before checkpoint]
    E -.-> X3[Inject fault before ACK]
    A -. Recover .-> B
```

Components:

1. **Source:** indexed list 0..N allowing workers to reread from any position on restart.
2. **TxSink:** keeps two structures in one commit boundary: `processed[eventId] = payload` and `totals[customer] = totalCents`. Recording the marker before updating totals—or vice versa—is **insufficient** unless both writes are atomic.
3. **OffsetStore:** remembers `lastCommittedOffset`; starts at `-1` and updates only after sink completion.
4. **Worker:** reads sequentially from offsets greater than the checkpoint. If the same event arrives again, the sink recognizes it and skips re-adding.
5. **Fault injector:** deliberately throws at one of three points, modeling process termination before the caller sees completion.

**Mandatory order in this model:**

```text
read next event
  -> validate input + identity
  -> sink transaction: dedup marker + business effect
  -> sink commit returns
  -> checkpoint(offset) durable
  -> ACK / return success
```

At each boundary, observe:

| Stop point | What is already durable? | On restart |
| --- | --- | --- |
| **Before sink commit** | No effect for current event; checkpoint unchanged | Rereads and applies event |
| **After sink commit, before checkpoint** | Sink applied once; checkpoint still at prior offset | Rereads; `eventId` marker prevents duplicate effect |
| **After checkpoint, before ACK** | Both sink and checkpoint committed | New worker skips committed offset |

**Dangerous counterexample:** persisting the checkpoint **before** the sink commits and crashing in between causes the new worker to skip an event that never reached the sink. That causes *data loss* and must be avoided.

## 5. Preparing the Lab

Code requirements: Java 17+ and JUnit Jupiter 5 on the test classpath. No real broker or database is needed to run the **unit-level simulation**. The two example files in this guide are:

- `src/main/java/example/processing/RecoveryLab.java`: source, sink, checkpoint, and fault injection models.
- `src/test/java/example/processing/RecoveryLabTest.java`: automated recovery and reconciliation tests.

These are **illustrative exercise paths**; the documentation does not create files in your workspace automatically. To run them, place them into a Java project with JUnit 5 and execute via your IDE or build tool.

### 5.1. Java 17 Simulation Code

```java
package example.processing;

import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RecoveryLab {
    private RecoveryLab() {}

    public enum Status { PAID, PENDING }

    public record Payload(String customerId, long amountCents, Status status) {}

    public record Event(long offset, String eventId, String customerId,
                        long amountCents, Status status) {
        public Event {
            if (offset < 0 || eventId == null || customerId == null
                    || status == null || amountCents < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
            eventId = eventId.strip();                 // Case-sensitive ID
            customerId = customerId.strip().toUpperCase(Locale.ROOT);
            if (eventId.isEmpty() || customerId.isEmpty()) {
                throw new IllegalArgumentException("Blank event/customer ID");
            }
        }

        public Payload payload() {
            return new Payload(customerId, amountCents, status);
        }
    }

    public enum CrashPoint {
        NONE,
        BEFORE_SINK_COMMIT,
        AFTER_SINK_BEFORE_CHECKPOINT,
        AFTER_CHECKPOINT_BEFORE_ACK
    }

    public record Fault(CrashPoint point, long atOffset) {
        public Fault {
            Objects.requireNonNull(point, "point");
        }

        public static Fault none() {
            return new Fault(CrashPoint.NONE, -1);
        }
    }

    public static final class SimulatedCrash extends RuntimeException {
        public SimulatedCrash(String message) {
            super(message);
        }
    }

    private static void failIf(Fault fault, CrashPoint point, long offset) {
        if (fault.point() == point && fault.atOffset() == offset) {
            throw new SimulatedCrash(point + " at offset " + offset);
        }
    }

    // SIMULATES durable storage. New workers reuse this same instance.
    // Both maps are prepared completely before swapping simulated state.
    public static final class TxSink {
        private Map<String, Payload> processed = Map.of();
        private Map<String, Long> totals = Map.of();

        public synchronized void applyOnce(Event event) {
            Objects.requireNonNull(event, "event");
            Payload payload = event.payload();
            Payload previous = processed.get(event.eventId());

            if (previous != null) {
                if (!previous.equals(payload)) {
                    throw new IllegalStateException(
                            "Same eventId with conflicting payload: "
                            + event.eventId());
                }
                return; // valid replay: do not reapply
            }

            Map<String, Payload> nextProcessed = new HashMap<>(processed);
            Map<String, Long> nextTotals = new HashMap<>(totals);

            if (event.status() == Status.PAID && event.amountCents() > 0) {
                nextTotals.merge(event.customerId(),
                        event.amountCents(), Math::addExact);
            }
            nextProcessed.put(event.eventId(), payload);

            // Prepare before publishing updated snapshots.
            Map<String, Payload> committedProcessed =
                    Map.copyOf(nextProcessed);
            Map<String, Long> committedTotals = Map.copyOf(nextTotals);
            processed = committedProcessed;
            totals = committedTotals;
        }

        public synchronized Map<String, Long> totals() {
            return totals;
        }

        public synchronized Set<String> processedIds() {
            return Set.copyOf(processed.keySet());
        }
    }

    // SIMULATES durable checkpoint for a single-partition contiguous source.
    public static final class OffsetStore {
        private long lastCommitted = -1;

        public synchronized long lastCommitted() {
            return lastCommitted;
        }

        public synchronized void commit(long next) {
            if (next != lastCommitted + 1) {
                throw new IllegalStateException(
                        "Offset gap: expected " + (lastCommitted + 1));
            }
            lastCommitted = next;
        }
    }

    public static final class Worker {
        private final TxSink sink;
        private final OffsetStore checkpoint;

        public Worker(TxSink sink, OffsetStore checkpoint) {
            this.sink = Objects.requireNonNull(sink, "sink");
            this.checkpoint = Objects.requireNonNull(checkpoint, "checkpoint");
        }

        public void run(List<Event> source, Fault fault) {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(fault, "fault");

            for (Event event : source) {
                long last = checkpoint.lastCommitted();
                if (event.offset() <= last) {
                    continue; // already committed up to here
                }
                if (event.offset() != last + 1) {
                    throw new IllegalStateException(
                            "Source gap or out-of-order offset");
                }

                failIf(fault, CrashPoint.BEFORE_SINK_COMMIT,
                        event.offset());
                sink.applyOnce(event);

                failIf(fault, CrashPoint.AFTER_SINK_BEFORE_CHECKPOINT,
                        event.offset());
                checkpoint.commit(event.offset());

                failIf(fault, CrashPoint.AFTER_CHECKPOINT_BEFORE_ACK,
                        event.offset());
            }
        }
    }

    public static List<Event> fixture() {
        return List.of(
                new Event(0, "e1", " a ", 100, Status.PAID),
                new Event(1, "e2", "B", 200, Status.PAID),
                new Event(2, "e3", "A", 50, Status.PENDING),
                new Event(3, "e2", "B", 200, Status.PAID),
                new Event(4, "e4", "A", 25, Status.PAID),
                new Event(5, "e5", "B", 0, Status.PAID));
    }

    // Independent oracle: builds unique event set from source without reading sink.
    public static Map<String, Long> fullRecompute(List<Event> source) {
        Objects.requireNonNull(source, "source");
        Map<String, Payload> byEventId = new LinkedHashMap<>();

        for (Event event : source) {
            Payload old = byEventId.putIfAbsent(
                    event.eventId(), event.payload());
            if (old != null && !old.equals(event.payload())) {
                throw new IllegalStateException("Conflicting eventId");
            }
        }

        Map<String, Long> result = new HashMap<>();
        for (Payload payload : byEventId.values()) {
            if (payload.status() == Status.PAID
                    && payload.amountCents() > 0) {
                result.merge(payload.customerId(),
                        payload.amountCents(), Math::addExact);
            }
        }
        return Map.copyOf(result);
    }
}
```

**Important design points:**

- `eventId` trims whitespace via `strip()` **without** folding case; `customerId` canonicalizes under the illustrative contract. Changing key contracts alters outputs and requires new tests.
- Every valid event enters `processed`, even `PENDING` or 0-cent events. That ensures future pipeline filter changes will not cause old replays to double-apply.
- The logical transaction in `applyOnce()` keeps **the dedup marker and totals** together; arithmetic uses `Math.addExact` to avoid silent overflow.
- `OffsetStore.commit()` advances one offset at a time because the source is **single-partition with contiguous offsets**. Reusing this directly on multi-partition Kafka is wrong; multi-partition sources need per-partition offset vectors coordinated with the runtime.
- Neither store is recreated when instantiating `new Worker(...)`, simulating external storage surviving worker crashes.

**Boundaries of the simulation:** `synchronized` and map copying model atomicity within **one live process**, not durability across power loss or `kill -9`. In production, `processed_event` and `totals` must commit atomically in a real DB or transactional state backend, and `OffsetStore` must be durable. The unit tests below **do not prove** disk durability, DB isolation, multi-worker concurrency, or cross-broker/sink transactions.

## 6. Writing JUnit 5 Tests: Fault Injection and Restart

We test every `CrashPoint` at **every offset**. Each test creates fresh sink and checkpoint stores, faults the first worker, and **launches a second worker sharing the same two stores**. The second worker runs without faults, reads from the source, and must match the oracle.

```java
package example.processing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import example.processing.RecoveryLab.CrashPoint;
import example.processing.RecoveryLab.Event;
import example.processing.RecoveryLab.Fault;
import example.processing.RecoveryLab.OffsetStore;
import example.processing.RecoveryLab.SimulatedCrash;
import example.processing.RecoveryLab.Status;
import example.processing.RecoveryLab.TxSink;
import example.processing.RecoveryLab.Worker;

class RecoveryLabTest {
    private static final List<Event> SOURCE = RecoveryLab.fixture();
    private static final Map<String, Long> EXPECTED =
            Map.of("A", 125L, "B", 200L);
    private static final Set<String> EXPECTED_IDS =
            Set.of("e1", "e2", "e3", "e4", "e5");

    private static void assertFullyRecovered(
            TxSink sink, OffsetStore checkpoint) {
        assertEquals(5L, checkpoint.lastCommitted());
        assertEquals(EXPECTED, RecoveryLab.fullRecompute(SOURCE));
        assertEquals(EXPECTED, sink.totals()); // hand-calculated oracle
        assertEquals(RecoveryLab.fullRecompute(SOURCE), sink.totals());
        assertEquals(EXPECTED_IDS, sink.processedIds());
    }

    @Test
    void happyPathAndRepeatedRestartRemainStable() {
        TxSink sink = new TxSink();
        OffsetStore checkpoint = new OffsetStore();

        new Worker(sink, checkpoint).run(SOURCE, Fault.none());
        assertFullyRecovered(sink, checkpoint);

        for (int i = 0; i < 3; i++) {
            new Worker(sink, checkpoint).run(SOURCE, Fault.none());
            assertFullyRecovered(sink, checkpoint);
        }
    }

    @Test
    void crashAtEveryOffsetAndEveryPointThenResumeWithoutLoss() {
        for (CrashPoint point : CrashPoint.values()) {
            if (point == CrashPoint.NONE) continue;

            for (long offset = 0; offset < SOURCE.size(); offset++) {
                TxSink sink = new TxSink();
                OffsetStore checkpoint = new OffsetStore();
                Worker first = new Worker(sink, checkpoint);
                Fault fault = new Fault(point, offset);

                assertThrows(SimulatedCrash.class,
                        () -> first.run(SOURCE, fault),
                        point + " offset=" + offset);

                Worker restarted = new Worker(sink, checkpoint);
                restarted.run(SOURCE, Fault.none());
                assertFullyRecovered(sink, checkpoint);

                // Subsequent restart also produces no new effects.
                new Worker(sink, checkpoint).run(SOURCE, Fault.none());
                assertFullyRecovered(sink, checkpoint);
            }
        }
    }

    @Test
    void afterSinkCommitBeforeCheckpointReallyReplays() {
        TxSink sink = new TxSink();
        OffsetStore checkpoint = new OffsetStore();
        Worker worker = new Worker(sink, checkpoint);

        assertThrows(SimulatedCrash.class, () ->
                worker.run(SOURCE, new Fault(
                        CrashPoint.AFTER_SINK_BEFORE_CHECKPOINT, 0)));

        assertEquals(-1L, checkpoint.lastCommitted());
        assertEquals(Map.of("A", 100L), sink.totals());
        assertEquals(Set.of("e1"), sink.processedIds());

        new Worker(sink, checkpoint).run(SOURCE, Fault.none());
        assertFullyRecovered(sink, checkpoint); // e1 not added a second time
    }

    @Test
    void conflictingPayloadIsRejectedWithoutAdvancingCheckpoint() {
        List<Event> inconsistent = List.of(
                new Event(0, "e1", "A", 100, Status.PAID),
                new Event(1, "e1", "A", 999, Status.PAID));
        TxSink sink = new TxSink();
        OffsetStore checkpoint = new OffsetStore();

        assertThrows(IllegalStateException.class, () ->
                new Worker(sink, checkpoint).run(
                        inconsistent, Fault.none()));

        assertEquals(0L, checkpoint.lastCommitted());
        assertEquals(Map.of("A", 100L), sink.totals());
        assertEquals(Set.of("e1"), sink.processedIds());
    }

    @Test
    void sourceGapStopsProcessingInsteadOfSkippingEvents() {
        List<Event> gap = List.of(
                new Event(0, "e1", "A", 100, Status.PAID),
                new Event(2, "e2", "B", 200, Status.PAID));
        TxSink sink = new TxSink();
        OffsetStore checkpoint = new OffsetStore();

        assertThrows(IllegalStateException.class, () ->
                new Worker(sink, checkpoint).run(gap, Fault.none()));
        assertEquals(0L, checkpoint.lastCommitted());
        assertEquals(Map.of("A", 100L), sink.totals());
    }
}
```

**Reading test coverage:** the nested loop runs 3 crash points × 6 offsets = **18 crash/restart scenarios**. Each checks keyed totals, processed ID sets, and final offset—not merely "no exception thrown." `afterSinkCommitBeforeCheckpointReallyReplays` directly exercises the tricky case: sink already added 100 cents while checkpoint remained `-1`, so restarting rereads `e1` and deduplicates it.

To catch critical ordering bugs, try **deliberately breaking the order** in a temporary scratch copy: move `checkpoint.commit(event.offset())` before `sink.applyOnce(event)`. Injecting a crash between them marks the source processed even though totals never updated. A negative test should catch this discrepancy; never deploy that broken order to production.

## 7. Predicted State Table at Each Fault Injection Point

Suppose a fault triggers at `offset=4` (event `e4`, A +25). Before reading offset 4, checkpoint reached 3, sink holds `A=100, B=200`, and `e1/e2/e3` are recorded.

| Fault point | Checkpoint right at crash | Totals right at crash | Behavior on restart |
| --- | ---: | --- | --- |
| Before sink commit offset 4 | 3 | A=100, B=200 | Applies `e4`, advances offset to 4 |
| After sink, before checkpoint offset 4 | 3 | A=125, B=200 | Rereads `e4`; sees marker, skips second add |
| After checkpoint, before ACK offset 4 | 4 | A=125, B=200 | Skips `e4`, continues at offset 5 |

After completing offset 5, **all three scenarios** must reach `A=125, B=200` and checkpoint 5. Never check only the grand total: a bug misattributing 25 cents from A to B keeps the grand total at 325 cents while still corrupting keyed outputs.

## 8. The "Processed" Contract Must Cover Every Data Branch

In the simulation, every event is structurally valid, differing only in whether it contributes money. Real pipelines add parsing/validation/filtering, joins, and quarantine. Safe rules:

1. **Structurally invalid:** never silently advance checkpoints and drop the record; stop or write to **durable quarantine** with `source offset`, `eventId`, error code, and rule version.
2. **Valid but filtered:** mark processed by ID even without producing monetary output. A `PENDING` event is not "lost" just because it adds zero revenue.
3. **Replay with identical payload:** suppress duplicate business effects; optionally increment a `delivery_attempts` metric.
4. **Replay with conflicting payload:** stop/quarantine for investigation; never overwrite the marker or advance checkpoints as if successful.
5. **Join missing reference data:** choose inner join, left join, or pending lookup explicitly; an inner-join miss may be valid, whereas missing references due to outages must not be misclassified as business filters.
6. **Sink timeout with unknown commit status:** query by `eventId/operationId` or execute an idempotent retry rather than guessing from the timeout.
7. **Overflow or logic bug:** never commit "processed" when the business effect failed to commit; in our example, `Math.addExact` throws before swapping state.

A sufficient condition for per-event processing:

```text
The checkpoint may advance past offset N only when every offset <= N
has a durable business effect OR a durable, traceable
exclusion/quarantine decision under the contract.
```

Quarantining a record does not include it in financial figures. When reconciling, report `rejected/quarantined` counts and the ability to reprocess them.

## 9. From Simulation to Real Sinks: Atomicity, Idempotency, and Checkpoints

### 9.1. Transactional Database Architecture Example

With PostgreSQL or an equivalent transactional DB, tables might look like:

```sql
-- Illustrative SQL, not a deployed migration.
CREATE TABLE processed_events (
    event_id       TEXT PRIMARY KEY,
    payload_digest TEXT NOT NULL
);

CREATE TABLE customer_totals (
    customer_id    TEXT PRIMARY KEY,
    cents          BIGINT NOT NULL
);

CREATE TABLE source_checkpoints (
    consumer_name  TEXT NOT NULL,
    partition_id   INTEGER NOT NULL,
    last_offset    BIGINT NOT NULL,
    PRIMARY KEY (consumer_name, partition_id)
);
```

**Sink transaction** must couple the marker and total update in one transaction:

```text
BEGIN TRANSACTION
  1. Attempt INSERT processed_events(event_id, payload_digest).
  2. If marker already exists:
       - compare payload_digest to detect conflicts;
       - if valid duplicate: do not add to totals.
  3. If new marker INSERT succeeded:
       - UPSERT customer_totals using exact addition.
  4. COMMIT both marker and totals.
On error before COMMIT: roll back both.
Commit source checkpoint only after COMMIT succeeds.
```

In real applications, the UPSERT must handle concurrent workers on the same key, numeric types/overflow, transaction isolation, and retry limits. If checkpoints live in **the same DB**, they can share a transaction with the sink when architecture permits. When offsets reside in an external broker, expect replays after sink commits and rely on dedup/idempotency to preserve single-effect semantics. Never claim a distributed transaction where the infrastructure does not genuinely provide one.

**Marker retention:** retain `eventId` markers longer than the full replay horizon. Expiring markers after 24 hours when the source replays up to 7 days lets old events get re-counted. At high scale, use checkpointed/snapshotted dedup, bounded retention, partition scoping, and verified backfill policies.

### 9.2. Do Not Confuse a Total Upsert with "Exactly-Once"

A statement like `UPDATE totals SET cents = cents + :amount` **is not idempotent**: running twice adds twice. Logging `eventId` in application logs without committing a lock/marker alongside results is also insufficient.

Conversely, inserting a naturally keyed record via `INSERT ... ON CONFLICT ...` is idempotent **only for that record**, and does not protect emails, HTTP requests, exported files, or secondary sink writes from duplicating. Every external side effect needs its own contract, outbox/inbox, or coordination mechanism.

## 10. Simulating Crashes in Real Systems: Raising Realism

Unit tests merely reinstantiate `Worker`. To test power loss, process kills, or broker redelivery, run integration experiments **in disposable test environments**, never injecting random faults in production:

| Level | Fault method | Evidence to collect |
| --- | --- | --- |
| Unit | Throw `SimulatedCrash` at fixed hooks | Simulated sink/offset accurate after restart |
| Integration | Kill worker process pre-commit, post-commit, or on timeout | DB ledger, totals, offsets, transaction outcome accurate |
| Broker + DB | Kill worker after DB COMMIT before broker ACK/offset COMMIT | Broker redelivers; sink deduplicates, never double-adds |
| Checkpoint/state | Interrupt snapshot, restore from prior checkpoint | State and source position align |
| Distributed | Revoke lease / rebalance partition while old worker runs | Old worker blocked from writing after losing ownership (*fencing*) |
| End-to-end | Recover service with real sink and downstream consumers | Final output matches oracle; no repeated downstream effects |

Recommended test loop:

1. **Pin fixture** with `eventId`, `partition/offset`, checksum, and hand-calculated expected totals.
2. **Run fault-free baseline**, reconciling full recomputation against the sink.
3. **Inject fault at one exact point**; log source position, commit call, and crash timing.
4. **Start a fresh worker** from persisted checkpoint without hand-editing offsets.
5. **Wait for source/sink to reach the same cut**; distinguish "ACKed" from "published."
6. **Inspect ledger and outputs**: `missing ID`, `extra ID`, `duplicated effect`, keyed and windowed totals.
7. **Repeat** across multiple points, failure modes, and worker counts; save seeds/configs for reproducibility.

When exact crash timing is hard to trigger naturally, place **test hooks** around transaction boundaries and use network-fault proxies, fault-injection frameworks, or test harnesses. Never rely solely on `Thread.sleep()` assuming crashes land cleanly between two commits.

## 11. How Batch, Streaming, and Distributed Systems Differ

### 11.1. Batch

A batch job may read multiple files and build summary tables. Safe design:

- Input snapshot/manifest lists **exact file set**, checksums, and rule version.
- Write results to a `runId`-scoped **candidate** path or table instead of mutating live tables in place.
- Once complete, write a result manifest and reconcile; publish via atomic pointer/transaction only on PASS.
- On worker death, retries reuse `runId` to recognize committed outputs or create a controlled fresh candidate version.
- A batch marked "DONE" while missing a partition or file fails the no-data-loss criterion.

### 11.2. Streaming and Time Windows

With event time, reconciliation keys may be `(customerId, windowStart)`. For UTC window `[10:00, 10:05)`, an event at `10:04:59.999` belongs to 10:00; `10:05:00.000` belongs to 10:05. Beyond dedup, verify:

- **Watermarks and allowed lateness:** are late events applied, amending emitted windows, or routed to late/drop branches?
- **State retention:** expiring dedup markers or window state too early breaks replays.
- **Timers and checkpoints:** restores must recover window state, scheduled timers, and source positions per runtime contract.
- **Updated outputs:** if windows emit provisional versions, sinks must handle upsert/retraction or versioned outputs; never treat updates as additive amounts.
- **Backpressure:** GC pauses or slow sinks grow lag; bound queues and replay rates without sacrificing correctness for speed.

An event processed **exactly once** may still be excluded from final business output if the too-late policy drops it. Thus, "no data loss" must cover both **business outputs** and **traceable intentional exclusions**.

### 11.3. Distributed and Multi-Partition

The sample had one linear offset. In multi-partition systems:

- Persist checkpoints per **(topic/stream, partition)**; the cut-off is an offset vector, never a global max offset.
- Route keys requiring ordering to the same owner, or enforce synchronization/transactions preserving rules.
- During rebalances, **fencing** stops deposed workers from mutating state/sinks.
- Test overlap windows where old and new workers process the same event during handoff: dedup and transactions must still prevent double-counting.
- On rescale, restore state and rule versions accurately; never initialize empty maps against old checkpoints.

For CDC **update/delete**, `eventId` alone is insufficient: track `recordId`, `version`, before/after payloads, and old-contribution retraction. When join keys or window timestamps change, records switch groups; tests must check subtraction from the old group and addition to the new one. Never apply the append-only formula directly to CDC without changing the contract.

## 12. Recovery Reconciliation: Never Just One Grand Total

A complete reconciliation report records:

| Group | Example metrics | Meaning |
| --- | --- | --- |
| Source | `input_cut`, `offset_by_partition`, `records_read` | Which branch observed which records |
| Identity | `unique_event_ids`, `replay_deliveries`, `conflicts` | Valid duplicates vs. payload conflicts |
| Correctness | `totals_by_key`, `mismatched_keys`, `missing_keys` | Which specific records/keys diverged |
| State | `checkpoint_version`, `last_committed_offset`, `dedup_size` | Whether clean crash resume is possible |
| Errors | `quarantined_records`, `retry_attempts`, `unknown_commits` | Unresolved or incomplete items |
| Performance | `source_lag`, `sink_latency`, `checkpoint_duration`, `backpressure` | Whether recovery catches up without overload |

For our fixture, a final PASS report might look like:

```text
source_cut                 : offset 5
records_in_source          : 6
unique_event_ids           : 5
duplicate_delivery_rows    : 1
paid_positive_unique_ids   : 3
processed_ids_in_sink      : {e1,e2,e3,e4,e5}
last_committed_offset      : 5
expected_totals_cents      : {A=125, B=200}
actual_totals_cents        : {A=125, B=200}
mismatched_keys            : 0
missing_or_extra_ids       : 0
status                     : VERIFIED
```

If checkpoint reached 5 yet `processedIds` lacks `e4`, that is a critical failure even if a grand total accidentally matches. If A's total drops, check source data, filters, state, rule versions, and sink failures. If one partition has not yet reached the cut-off, report `NOT_READY` rather than claiming an algorithm error.

### 12.1. Using Full Recomputation as an Oracle Still Requires Independent Answers

`fullRecompute()` scans all inputs and builds unique IDs without incremental state, making it a convenient oracle. Still, if both algorithms share a broken normalization rule, they can agree on wrong numbers. Therefore, testing also needs **hand-calculated answers**, boundary cases, property-based tests, and business-owner contract sign-offs.

## 13. Design Bugs to Proactively Catch

| Mistake | Consequence | Suggested test |
| --- | --- | --- |
| Commit offset before sink | Drops records on mid-window crash | Inject crash post-offset, pre-sink |
| Update totals first, persist dedup marker in separate tx | Post-crash replay double-adds | Crash post-total, pre-marker |
| Persist marker first, update totals in separate tx | Marker exists while total missing | Crash post-marker, pre-total |
| Dedup only in worker RAM `HashSet` | Loses history on kill/redeploy | Start fresh process, replay source |
| Marker TTL shorter than replay horizon | Old events get re-added | Replay event older than TTL |
| Ignore differing payloads sharing an ID | Hides data conflicts | Test differing `amountCents` with same `eventId` |
| Use `double` for revenue | Sum drift or order sensitivity | Test cents, overflow, and per-key sums |
| Check only `job.status=SUCCESS` | Misses dropped partitions/records | Reconcile source cuts, counts, IDs, totals |
| Drop poison events and commit offset | Silent data loss without audit | Verify durable quarantine pre-commit |
| Replay CDC as append-only | Double-counts updates, ignores deletes | Test updates, tombstones, versions |
| Reuse checkpoints across rule changes | Stale state semantics corrupt totals | Rebuild/migrate + full recompute |
| Skip checking sink after commit timeout | Duplicate retries or false failures | Query by ID, idempotent retry |

## 14. Extension Exercises

**Exercise 1 — Crash right on a duplicate.** Inject a fault after sink commit at offset 3 (replayed `e2`). Before and after restart, inspect `processedIds`, `totals`, and `lastCommitted`. Explain why the checkpoint must still advance past offset 3 even though no money was added.

**Exercise 2 — Deliberately create a hole.** Split `processed.put(id)` and `totals.merge(...)` into two uncommitted-together operations. Identify two crash points leading to **data loss** or **double-counting**. Fix with a DB transaction.

**Exercise 3 — Multiple partitions.** Split the six events across two partitions with separate offsets. Design `Map<Partition, Offset>`, a vector reconciliation cut, and a test where one partition finishes while the other lags. Never use `max(offset)` as global proof.

**Exercise 4 — Late events.** Add `eventTime`, 5-minute tumbling windows, and watermarks. Send a deduplicated event after window publication; decide whether to amend output, emit a correction, or quarantine per policy.

**Exercise 5 — CDC updates.** Turn `e2` into entity `orderId=o2` with `version=1 amount=200` and `version=2 amount=250`. Redesign state by `orderId/version`, subtracting old contributions before adding new ones; add a delete tombstone and replay the older version to prove it does not resurrect.

**Exercise 6 — Real sink integration.** In a test environment, create marker and total tables in a transactional DB, then kill the worker right **after DB COMMIT but before offset COMMIT**. Compare `processed_events`, `customer_totals`, and source position against the oracle. Repeat after a network timeout leaving commit status ambiguous.

## 15. Short Runbook for a Recovery Incident

1. **Detect:** capture `jobId`, error class, time range, partition/offset, backlog, and affected data.
2. **Isolate:** verify source retention suffices, snapshot/rule versions haven't drifted, last checkpoint is trustworthy, and how far the sink committed.
3. **Stop safely:** prevent two workers mutating state concurrently without fencing/transactions; preserve evidence for investigation.
4. **Identify boundary:** before sink, post-sink/pre-offset, or post-offset? On ambiguous timeouts, query the sink by identity instead of guessing.
5. **Approve recovery:** lock `inputCut`, source offset vector, rule version, idempotency policy, quotas, and sink scope; forbid backfills from overwriting live outputs unguarded.
6. **Controlled replay:** resume from valid checkpoint, apply rate limits if needed, keep durable dedup markers active, and log correlation IDs for retries.
7. **Reconcile:** compare records by ID, keyed/windowed totals, and DLQ counts at **the exact same cut-off**, not just message counts or job status.
8. **Publish:** promote candidates only after verification and sign-off, using conditional pointers/transactions so partial results never leak.
9. **Report:** document root cause, timeline, retry counts, before/after diffs, achieved RTO/RPO, and recovery evidence.
10. **Prevent recurrence:** add fault-injection tests, alerts for checkpoint lag/mismatch, replay caps, and source/marker retention audits.

## 16. Lab Completion Checklist

- [ ] Immutable fixture with at least one replayed event and hand-calculated per-key totals.
- [ ] Event identity decoupled from source offset; duplicate ID + same payload applies once.
- [ ] Dedup marker and business effect share **the same commit boundary**.
- [ ] Checkpoints advance only after durable sink writes or contracted quarantine commits.
- [ ] Faults injected before sink, post-sink/pre-checkpoint, and post-checkpoint/pre-ACK.
- [ ] Fresh worker restarts from retained state/checkpoints without resetting outputs.
- [ ] All IDs, per-key totals, and final offsets verified after every recovery.
- [ ] Tests catch conflicting payloads sharing an ID, source offset gaps, and integer overflow.
- [ ] Clear distinction between in-RAM simulation and real DB/broker durability guarantees.
- [ ] Plan for extending tests to multi-partition, stateful windows, backpressure, DLQ, and CDC where applicable.
- [ ] Reconciliation evidence pack, runbook, and PASS/FAIL gates ready before publication.

**Remember:** safe recovery is never proven by "the worker restarted without errors." What must be proven is that **every acknowledged event has a durable outcome, every replay produces zero duplicate effects, and final outputs match the oracle at the exact same source point and rules**. Proactively inject faults **between commit boundaries**, not just at job start and end.
