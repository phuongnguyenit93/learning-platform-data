# Graceful Shutdown and Resuming from a Committed Position

> **Chapter:** Event Streams  
> **Module:** DATA_PROCESSING — Designing data pipelines across normalization, filtering, transformation, grouping, joins, and aggregation using Java Collections and Stream API; distinguishing batch, streaming, and distributed processing while addressing state, time windows, load regulation, errors, and result verification.

A service continuously reads payment events, normalizes currencies, deduplicates by `eventId`, and aggregates revenue by region and 5-minute windows. When deploying a new release, operations instructs the service to perform a **graceful shutdown**. If the process halts right after reading an event yet before writing outputs, data can be lost. If it writes outputs yet crashes before acknowledging the read position, restarting can re-deliver that event and double-count revenue.

Hence a pipeline cannot stop simply via `break` or by recording "last line seen." You must separate **reading**, **completing processing**, **persisting outputs durably**, and **committing progress** (*commit/acknowledge checkpoint*). On restart, the consumer resumes from the **committed position per contract**, prepared to reprocess records whose outcomes may not yet have been finalized.

**Core principle:** on shutdown, stop accepting new work, resolve in-flight work explicitly, finalize state and outputs per policy, and only then commit safe progress. On resume, use the committed checkpoint—**never infer from the farthest read cursor, wall-clock time, or the last printed log line**.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish `read cursor`, `in-flight`, `processed`, `sink committed`, and `checkpoint/acknowledged position`.
2. Design a shutdown sequence: stop requested → quiesce intake → wait/resolve active tasks → flush/commit → checkpoint → hand off/close resources.
3. Understand per-partition **next-offset** semantics and why you must never commit across an unprocessed "gap."
4. Distinguish *at-most-once*, *at-least-once*, and *exactly-once* across the **entire source–state–sink path**, not solely at the consumer.
5. Write a Java 17 simulation reading events in order, stopping gracefully, injecting a crash between sink write and checkpoint, and recovering cleanly via an idempotent sink.
6. Handle poison events, retries, dead-letter/quarantine, cancellation, timeouts, backpressure, and windowed state.
7. Design reconciliation across offsets, lag, checkpoints, and committed outputs, plus restart/rebalance tests for streaming and distributed systems.

## 2. Progress Vocabulary: Read Is Not Acknowledged

Consider a partition with monotonically increasing offsets:

```text
Partition p0:
  offset 100 -> event A
  offset 101 -> event B
  offset 102 -> event C
  offset 103 -> event D
```

Distinct progress levels:

| Concept | Meaning | Safe as a resume point? |
| --- | --- | --- |
| **Read/fetched position** | How far the broker/client has returned records | No, records may still be unprocessed |
| **Scheduled position** | Records queued or submitted to tasks | No, tasks may not have run or may cancel |
| **Processed** | Parse, normalize, filter, join, aggregate logic ran | Insufficient if state/output is not durable |
| **Sink committed** | Required sink effects confirmed per contract | Important, though checkpoint may still lag behind |
| **Acknowledged/committed position** | Source position persisted so prior records need not be re-read | Safe only if all corresponding effects committed or recovery handles replay |
| **Checkpointed state** | Keyed/window/dedup state snapshot aligned with source | Mandatory for stateful pipelines requiring consistent restore |

A single `poll` may prefetch 500 messages into buffers while only 200 are durably written. Committing the offset of all 500 risks **skipping 300 unfinished messages** on restart.

### Next Offset vs. Last Processed Offset

Some systems checkpoint **the next offset to read**; this is a common convention for per-partition consumer offsets. If offsets 100, 101, and 102 are safe, this convention records `nextOffset = 103`. On restart, the consumer resumes at 103.

```text
Committed outputs: 100, 101, 102
Uncommitted:       103, 104, ...

Checkpoint: nextOffset = 103
Resume:     read from 103 (inclusive)
```

Another system may store **last acknowledged offset** as 102. Both conventions work, yet **never mix them**: storing `lastProcessed=2` and restoring as `next=2` re-reads a record; storing `next=3` and restoring as `last=3` plus one skips a record.

Offsets normally scope **per partition**; never assume partition 0 offset 103 has any global ordering with partition 1 offset 103. For file sources, resume tokens may be byte offsets, logical record indices, or opaque cursors per source contract; never assume CSV line numbers work when fields contain embedded newlines.

## 3. Safety Invariant Before Acknowledging Progress

Assume sequential per-partition processing where checkpoints store `nextOffset = c`. Minimal safety contract:

> Every required source record with offset **less than c** has reached a terminal decision, and required effects are durably written or replaced by an equally durable skip/quarantine decision per policy.

If a consumer fetched offsets `[100, 105)` yet only 100–102 finished, you may commit only `nextOffset = 103`. Records 103–104 may still be executing or pending.

With concurrent per-partition execution, **never** commit `max(completedOffset)+1`. Track a **contiguous completed prefix** with no holes.

Example:

| Offset | Status |
| ---: | --- |
| 100 | Effect committed |
| 101 | Waiting for retry |
| 102 | Effect committed |
| 103 | Effect committed |

Even though 103 finished, checkpoint remains `nextOffset = 101`, never 104. Only after 101 finishes—and 102–103 effects remain valid—can the checkpoint advance to 104.

This follows offsets **present in the source-confirmed log** in source order: if a log permits non-contiguous offsets, applications must advance along valid source-issued positions or use the broker's ack API. Follow the specific broker and framework contract.

### Error Rules and Dropped Records

"Completed" does not mean "counted in revenue." A message may end as:

- **SUCCESS:** primary result written or state updated cleanly.
- **REJECTED:** excluded by published rule, e.g., non-PAID status; decision recorded if contract mandates.
- **FAILED_QUARANTINED:** invalid data durably persisted to dead-letter/quarantine.
- **PENDING/RETRYING:** unfinished; **must never** advance checkpoints past this record.
- **ABORTED/CANCELLED:** attempt halted mid-flight; must replay or restore from a consistent checkpoint.

With mutually exclusive, fully recorded branches, a micro-batch reconciles `input = success + rejected + failedQuarantined`. Unbounded sources still require choosing explicit **offset/checkpoint bounds**; never subtract "total committed at time T2" from "total read since dawn of time at time T1" and claim data loss.

## 4. Graceful Shutdown Sequence: Quiesce, Drain, Commit, Close

```mermaid
flowchart TD
    A["RUNNING: ingesting and processing events"] --> B["Receive stop / deploy signal"]
    B --> C["QUIESCE: stop polling / stop accepting new work"]
    C --> D["DRAIN: finish or resolve in-flight tasks"]
    D --> E{"All effects durable per contract?"}
    E -->|Yes| F["Flush / commit required sink and state"]
    F --> G["Checkpoint / ack safe prefix"]
    G --> H["CLOSE: release resources, hand off partitions"]
    H --> I["STOPPED, resumable from checkpoint"]
    E -->|No| J["Keep prior checkpoint; mark incomplete"]
    J --> H
```

Exact mechanics depend on the engine. Frameworks using checkpoint barriers coordinate state snapshots, source offsets, and sink commits differently from manual `poll` loops. The diagram illustrates **constraints**, not a replacement for framework-specific checkpoint protocols.

### 4.1. Quiesce — Stop Admitting New Work

Upon receiving `SIGTERM`, an orchestrator stop request, or an operator command:

- Set a thread-safe `stopping` flag.
- Stop polling/subscribing/dispatching new tasks, or pause the source via API.
- Record owned partitions and source positions.
- Never use shutdown signal time as an offset; in-flight work may span various offsets.

If the source prefetched records, track separately which finished processing vs. which merely sit in queues. Prefetching **grants no permission** to commit offsets.

### 4.2. Drain — Resolve In-Flight Work

Wait for running tasks to finish within a bounded timeout; unfinished tasks remain **unacknowledged** so restarts replay them. For failing records, apply retry/backoff/quarantine rules—never blindly "ack to unblock" without durable outcomes.

Under concurrency, compute the **contiguous ack prefix** after tasks wrap up. For actors/keyed operators, flush/snapshot state consistently as well.

### 4.3. Commit — Finalize Effects

Before advancing offsets, confirm required effects committed to sinks or durable state stores under a clear protocol. Writing to a file buffer, scheduling a `Future`, or firing an unconfirmed HTTP call **is not a commit**.

With transactional sinks, commit per protocol. With file sinks, stage → validate → atomic publish/manifest. With direct DB sinks, use idempotent upserts/unique keys or transactions.

### 4.4. Checkpoint — Acknowledge Safe Progress

Once required effects succeed, update each partition's checkpoint to **the next unacknowledged offset**. Persist checkpoints durably per recovery requirements. For stateful operators, align state/dedup/window snapshots with source checkpoints; never advance offsets while leaving older state missing those events.

### 4.5. Close — Release Resources Without Deleting Recovery State

Close owned consumers/readers, connections, file handles, and thread pools, and clean temporary scratch per policy. **Never delete** checkpoints, changelogs, idempotency keys, or newly committed outputs merely because the process is shutting down.

For shared executors or framework-owned clients, never shut down pools owned elsewhere. Never rely on JVM shutdown hooks to "patch up" wrongly committed data at the last millisecond.

## 5. Comparing Delivery Semantics

Between writing a sink and committing offsets lies a "danger window" whenever the two actions lack atomic coordination.

| Strategy | Common Order | Crash Risk | When Suitable |
| --- | --- | --- | --- |
| **At-most-once** | Ack/commit offset before processing/durable write | Crash post-ack may **lose results** | Acceptable loss, non-critical telemetry, or contract-reconstructible data |
| **At-least-once** | Process and commit sink first, then ack | Crash post-sink pre-ack triggers **replay** | Preferred when avoiding loss matters, paired with idempotent sinks |
| **End-to-end exactly-once** | Source offsets, state, and sink effects coordinated via transactions/checkpoints | Prevents duplicate effects within guaranteed scope; verify every hop | When framework and source/sink truly support and configure it properly |

**Never equate "acked" with "exactly-once."** A consumer may process a message once normally yet replay after a crash. An additive `INSERT` sink inflates revenue on redelivery. Conversely, an idempotent upsert sink produces **zero duplicate observable effects** across retries even if the message runs multiple times.

### Failure Ordering Example

```text
offset 42: read payment event +100
  -> write and commit +100 to sink
  -> crash before committing nextOffset = 43
  -> restart from checkpoint 42
  -> re-read offset 42
```

If the sink executes `UPDATE total = total + 100` again, revenue becomes 200—wrong. If the sink keys records by durable identity `(tenantId,eventId,version)` and handles duplicates per policy, replay adds nothing extra. This also needs payload-conflict checks and revision rules, not just an in-memory `HashSet` on the consumer.

## 6. Java 17: Simulating Stop, Crash, and Checkpoint Resume

This standalone example uses **one partition** to make sequential progress clear. Each event carries a 0-based offset, event ID, region, and amount. A run:

1. Reads from `checkpoint.nextOffset`.
2. Processes only the expected offset—never skipping gaps.
3. Writes to an **idempotent** sink keyed by event ID; redeliveries with identical payloads leave totals unchanged.
4. Advances `nextOffset = currentOffset + 1` only after sink write confirmation.
5. On stop request, halts **before starting the next record**.
6. Simulates a crash after writing offset 3 to the sink yet before checkpointing: on resume, offset 3 re-reads and the sink still does not double-count.

**Important:** `InMemorySink` and `Checkpoint` live in RAM and are **reused across three calls in the same process** to simulate recovery; this is **not proof** of OS-crash survival or true durability. Production requires durable, aligned sinks and checkpoints tied to partition/consumer ownership.

Save as `GracefulResumeDemo.java` and run with Java 17+:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.stream.Collectors;

public class GracefulResumeDemo {
    record Event(
        long offset,
        String eventId,
        String region,
        BigDecimal amount,
        Instant eventTime
    ) {
        Event {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(eventTime, "eventTime");
            if (offset < 0 || eventId.isBlank()
                    || region.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record StoredSale(String region, BigDecimal amount) {}

    // Models a sink with idempotent effect keyed by eventId.
    static final class InMemorySink {
        private final Map<String, StoredSale> rows =
            new HashMap<>();

        void upsert(Event event) {
            StoredSale value = new StoredSale(
                event.region(), event.amount());

            StoredSale previous = rows.putIfAbsent(
                event.eventId(), value);

            // Same eventId with different data is a conflict,
            // never silently skipped as a harmless duplicate.
            if (previous != null && !previous.equals(value)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + event.eventId()
                );
            }
        }

        int uniqueCount() {
            return rows.size();
        }

        Map<String, BigDecimal> totals() {
            return Map.copyOf(
                rows.values().stream()
                    .collect(Collectors.toMap(
                        StoredSale::region,
                        StoredSale::amount,
                        BigDecimal::add
                    ))
            );
        }
    }

    // Single-partition demo. nextOffset starts at 0.
    static final class Checkpoint {
        private long nextOffset;

        long nextOffset() {
            return nextOffset;
        }

        void commit(long expectedOld, long desiredNext) {
            if (nextOffset != expectedOld
                    || desiredNext != expectedOld + 1L) {
                throw new IllegalStateException(
                    "Checkpoint gap or concurrent update");
            }
            nextOffset = desiredNext;
        }
    }

    static final class StopSignal {
        private final AtomicBoolean requested =
            new AtomicBoolean();

        void requestStop() {
            requested.set(true);
        }

        boolean isStopRequested() {
            return requested.get();
        }
    }

    // stopAfter sets a deterministic stop point for reproducible tests.
    static int consume(
        List<Event> source,
        InMemorySink sink,
        Checkpoint checkpoint,
        StopSignal stop,
        int stopAfter,
        Long crashAfterSinkAtOffset
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(sink, "sink");
        Objects.requireNonNull(checkpoint, "checkpoint");
        Objects.requireNonNull(stop, "stop");

        if (stopAfter <= 0) {
            throw new IllegalArgumentException("stopAfter > 0");
        }

        long next = checkpoint.nextOffset();
        int processed = 0;

        for (Event event : source) {
            if (event.offset() < next) {
                continue; // Already acknowledged before checkpoint.
            }

            // Stop at record boundary, never abandoning half-done work.
            if (stop.isStopRequested()) {
                break;
            }

            if (event.offset() != next) {
                throw new IllegalStateException(
                    "Missing/unexpected offset " + next);
            }

            // Persist effect before advancing checkpoint.
            sink.upsert(event);

            // Failure may occur AFTER sink write yet BEFORE ack.
            if (crashAfterSinkAtOffset != null
                    && event.offset() ==
                        crashAfterSinkAtOffset.longValue()) {
                throw new IllegalStateException(
                    "Simulated crash after sink write");
            }

            checkpoint.commit(next, next + 1L);
            next++;
            processed++;

            if (processed >= stopAfter) {
                stop.requestStop();
            }
        }
        return processed;
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Event> source = List.of(
            new Event(0, "e1", "HCM",
                new BigDecimal("100.00"),
                Instant.parse("2026-11-29T01:00:00Z")),
            new Event(1, "e2", "HN",
                new BigDecimal("20.00"),
                Instant.parse("2026-11-29T01:01:00Z")),
            new Event(2, "e3", "HCM",
                new BigDecimal("30.00"),
                Instant.parse("2026-11-29T01:02:00Z")),
            new Event(3, "e4", "HN",
                new BigDecimal("5.00"),
                Instant.parse("2026-11-29T01:03:00Z")),
            new Event(4, "e5", "HCM",
                new BigDecimal("40.00"),
                Instant.parse("2026-11-29T01:04:00Z"))
        );

        InMemorySink sink = new InMemorySink();
        Checkpoint checkpoint = new Checkpoint();

        // Run 1: stop gracefully after exactly 2 acked records.
        StopSignal stop = new StopSignal();
        int firstProcessed = consume(
            source, sink, checkpoint, stop, 2, null);

        check(firstProcessed == 2, "Graceful stop count");
        check(stop.isStopRequested(), "Stop not requested");
        check(checkpoint.nextOffset() == 2,
            "Wrong checkpoint after graceful stop");
        check(sink.uniqueCount() == 2, "Wrong sink row count");

        // Run 2: resume from 2; crash right after sinking offset 3.
        boolean simulatedCrash = false;
        try {
            consume(source, sink, checkpoint,
                new StopSignal(), Integer.MAX_VALUE, 3L);
        } catch (IllegalStateException error) {
            if (!"Simulated crash after sink write".equals(
                    error.getMessage())) {
                throw error;
            }
            simulatedCrash = true;
        }

        check(simulatedCrash, "Failure injection did not run");
        check(checkpoint.nextOffset() == 3,
            "Offset 3 was not acknowledged yet");
        check(sink.uniqueCount() == 4,
            "Sink should already contain event at offset 3");

        // Run 3: resume from 3. e4 replays and upserts without
        // inflating totals; continues through e5 at offset 4.
        int resumed = consume(
            source, sink, checkpoint,
            new StopSignal(), Integer.MAX_VALUE, null);

        check(resumed == 2, "Resume processed count");
        check(checkpoint.nextOffset() == 5,
            "Final nextOffset must be 5");
        check(sink.uniqueCount() == 5,
            "No event should be lost or duplicated");

        Map<String, BigDecimal> totals = sink.totals();
        check(totals.get("HCM").compareTo(
                new BigDecimal("170.00")) == 0,
            "Wrong HCM total");
        check(totals.get("HN").compareTo(
                new BigDecimal("25.00")) == 0,
            "Wrong HN total");

        System.out.println("After graceful stop: next=2");
        System.out.println("After crash: next=3");
        System.out.println("After resume: next=" +
            checkpoint.nextOffset());
        System.out.println("HCM=" + totals.get("HCM"));
        System.out.println("HN=" + totals.get("HN"));
        System.out.println("Unique events=" + sink.uniqueCount());
    }
}
```

Expected output:

```text
After graceful stop: next=2
After crash: next=3
After resume: next=5
HCM=170.00
HN=25.00
Unique events=5
```

### Exact Progression Across Three Runs

| Step | Action | Checkpoint `nextOffset` | Event IDs in Sink |
| --- | --- | ---: | ---: |
| Init | Unprocessed | 0 | 0 |
| Run 1 | Process offsets 0, 1 then stop gracefully | 2 | 2 |
| Run 2 | Process offset 2 and commit | 3 | 3 |
| Run 2 | Write offset 3 event, **crash before checkpoint** | 3 | 4 |
| Run 3 | Re-read offset 3, sink gets identical duplicate | 4 | 4 |
| Run 3 | Process offset 4 | 5 | 5 |

The example clarifies that **read/sink progress can get ahead of checkpoints**. Re-reading offset 3 after restart is normal under *at-least-once* semantics. What matters is **zero duplicate business effects**.

### Limitations of the Simulation Code

- `source` is a finite, offset-sorted `List`. Real offsets come from sources, span multiple partitions or custom cursors, and do not always increment by +1.
- `InMemorySink` uses `HashMap`, unsafe for unsynchronized multi-threaded sharing. Sequential single-partition execution avoids races here; production requires concurrent, transactional, or key-partitioned sinks.
- `Checkpoint` is an in-memory field lost if the process dies. The demo **simulates failures via exceptions without killing the JVM** to show restart logic; real recovery requires durable checkpoints.
- `StoredSale` lacks revisions, rejecting conflicting payloads for the same event ID. Valid corrections need versions, winner rules, and delta/upsert updates rather than bare `putIfAbsent`.
- `StopSignal` illustrates signaling, while `stopAfter` gives reproducible test stops. Real services receive stops from control planes/shutdown hooks and must drain async tasks.
- `sink.upsert` in the demo is an instant local call. Over networks, await **durable commit confirmations**—never `sendAsync` or client buffering—before checkpointing.

## 7. Asynchronous Processing: Acking by Contiguous Prefix

To boost throughput, pipelines may dispatch multiple records across worker threads, causing completion order to differ from read order.

For example, partition p1 has offsets 10–13:

```text
Read:        10  11  12  13
Completed:   OK  ??  OK  OK
Safe ack:    nextOffset = 11
```

Even though 12 and 13 finished, never jump to 14 while 11 remains unpersisted.

### Maintaining a Contiguous Completion Tracker per Partition

Let `nextUnacknowledged` be the first unconfirmed offset and `completed` the set of offsets whose effects committed. Algorithmically:

```java
// Java pseudocode for a partition with contiguous integer offsets.
Set<Long> completed = new HashSet<>();
long nextUnacknowledged = checkpoint.nextOffset();

void markDone(long offset) {
    completed.add(offset);
    while (completed.remove(nextUnacknowledged)) {
        nextUnacknowledged++;
    }
    // Commit checkpoint <= nextUnacknowledged only
    // after all corresponding effects are durable.
}
```

This is **contiguous-prefix pseudocode**, not a standalone class. With concurrent callbacks, `completed` and `nextUnacknowledged` must be protected via synchronization, actor ownership, or thread-safe coordination—never swap `HashSet` for a concurrent set while reading/updating `nextUnacknowledged` unsafely.

If a source lacks contiguous integer offsets, replace `++` with advancing along **source-issued valid positions**, or use the source's ack protocol. Never assume every integer holds a record.

### One Checkpoint per Partition

```text
Checkpoint:
  partition-0 -> nextOffset 120
  partition-1 -> nextOffset 47
  partition-2 -> nextOffset 301
```

Never take `maxOffset = 301` and apply it to every partition. Partition 1 still needs to read from 47; seeking to 301 loses everything in between.

In distributed consumer groups, partition ownership shifts during rebalances. On handoff, coordinate acknowledged offsets/state by **partition and generation/epoch** so stale workers cannot overwrite newer workers' progress with older checkpoints.

## 8. Reconciling State on Mid-Stream Shutdown

A shutdown report should answer: how many messages were read, classified, still in-flight, confirmed by sinks, and where is the final checkpoint?

| Metric | What It Measures | Do Not Confuse With |
| --- | --- | --- |
| `fetchedCount` | Messages returned by source in attempt | Messages processed |
| `dispatchedCount` | Messages queued into task pools | Writes succeeded |
| `processedCount` | Records decided by processing logic | Sink commits |
| `sinkCommittedCount` | Effects confirmed by sink per definition | All-time unique event IDs |
| `acknowledgedCount` | Source positions committed in defined scope | Total ack calls |
| `inFlightCount` | Work lacking terminal/durable status | Automatically FAILED |
| `rejectedCount` | Records intentionally excluded by policy | Error records needing retry |
| `quarantinedCount` | Error records durably saved to side outputs | Exceptions logged then lost |
| `replayedCount` | Events redelivered post-restart/rebalance | New business records |
| `checkpointNextOffset` | Resume position per partition | Highest fetched position |

If the same message redelivers three times, attempt-level `fetchedCount` climbs by three, yet **logical committed unique events** increment per business rules. Scope metrics by `runId`, `partition`, `attemptId`, `checkpointEpoch`, and rule version; never put unbounded `eventId` into metric labels.

### Invariants for Sequential Partition Processing

Within the considered source offset range, verify:

- No offset is acknowledged before its decision/effects are durable.
- `checkpointNextOffset` never crosses an unfinished in-flight hole.
- Every committed event traces back to `eventId`/source position and output version.
- Replaying the same source and policy yields equivalent business outcomes, even if attempt counts rise.

In the Java 17 demo, after Run 2 the checkpoint stays at 3 while the sink holds four events: **that is not a leak**; it demonstrates output advancing ahead of ack. After Run 3, the sink still holds exactly five unique events.

## 9. Per-Record Failures: Retry or Dead-Letter Before Ack?

An unparseable message can stall a partition forever if consumers keep re-reading it. Yet blindly acking failing messages risks **losing evidence**.

### 9.1. Transient Errors

Examples: database timeouts, transient network drops, lookup API errors. Typical flow:

1. Never ack past the failing offset.
2. Retry with caps and backoff, avoiding hot loops that hammer brokers.
3. Preserve per-key/partition order when required by contract.
4. Past thresholds, apply partition pause, retry-queue, or durable quarantine policies.

If offset 101 fails transiently, finishing offset 102 on another thread **must never** permit acking past 101.

### 9.2. Unrecoverable Data Errors

Examples: malformed JSON, unparseable amount, missing identity keys. If policy permits **quarantine**:

1. Save the raw payload or safe source pointer, position, reason code, schema/rule version, and timestamp.
2. Wait for durable side-output write confirmation per protocol.
3. Only then treat the record as terminal and eligible for checkpoint advancement.
4. Provide quarantine replay tooling once data is fixed, without double-adding onto old results.

A `logger.error(...)` statement is not a durable dead-letter queue. If the source cannot replay, checkpointing past bad messages without saving evidence leaves no recovery path.

### 9.3. Distinction from Filtered Records

If `status != PAID` and business rules intentionally exclude it, mark it `REJECTED` and advance the checkpoint—provided any contracted metrics/decision logs have persisted per policy.

**Never call every skip a business success.** Trails must distinguish succeeded, policy-excluded, failed-needing-investigation, and unprocessed events.

## 10. Graceful Shutdown Under In-Flight Tasks and Timeouts

In real services, stopping is rarely instantaneous. Tasks may await DB writes, batch flushes, or large checkpoints.

Control state machine:

```text
RUNNING
  -> STOP_REQUESTED
  -> PAUSE_FETCH / QUIESCE
  -> DRAIN_IN_FLIGHT (with deadline)
  -> COMMIT_DURABLE_EFFECTS
  -> COMMIT_SAFE_CHECKPOINT
  -> CLOSE_OWNED_RESOURCES
  -> STOPPED
```

If the drain deadline expires with tasks still running, safely **leave those offsets unacknowledged**, retain the prior checkpoint, and let the next run replay. For external writes, lingering background tasks may still finish late—pair with **cooperative cancellation/fencing** or idempotency/transactions blocking stale writes.

### Interruption in Java

`Thread.interrupt()` is cooperative; it does not force-abort every blocking I/O call. When blocking APIs throw `InterruptedException`, orchestrators normally restore the interrupt flag appropriately and stop admitting new work:

```java
try {
    inFlightFuture.get();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Signal cancellation; owner performs cleanup/rollback.
    throw interrupted;
}
```

This is a contextual snippet, not a standalone program. On executors, `shutdownNow()` merely **requests** interruption; it neither proves tasks stopped nor rolls back sink writes. Never delete scratch files or close shared resources while tasks might still touch them.

In Java 17, manage owned `ExecutorService` instances with `shutdown`, `awaitTermination`, `shutdownNow`, and `Future` tracking. If a thread pool is shared service-wide, stopping one stream must never shut down the whole pool.

### Shutdown Hooks Do Not Replace Commit Protocols

A JVM shutdown hook can flip a stop signal, yet is not guaranteed to complete on forced kills or power loss. Checkpoint critical milestones regularly **during normal operation**—never leave everything for the final second before exit.

## 11. Stateful Recovery: Offsets, Accumulators, and Dedup Must Align

For stateless `map`/`filter`, replaying messages mainly needs idempotent side effects. Yet when pipelines retain:

- `seenEventIds` for deduplication;
- totals by `(region, windowStart)`;
- session state;
- versioned reference tables;
- watermarks and trigger progress;

checkpoints cannot save offsets while ignoring state.

Suppose event 42 added `HCM = 100`, then offset checkpoint saves 43 while state snapshot holds `HCM = 0`. Restarting from 43 **skips** event 42, leaving state short by 100.

Conversely, if state holds 100 while the source restarts at 42 without dedup/transactions, event 42 adds again. Align **source offsets, keyed state, and sinks** in checkpoints.

### Checkpoint Barriers and Snapshots

Streaming engines use barriers/snapshots to align source positions and state at consistent cuts. Recovery restores matching components and replays messages post-checkpoint. Transactional sinks reveal outputs only per completed checkpoint; idempotent sinks deduplicate/upsert replayed records by key.

Exact guarantees depend on engine and connectors. **Enabling checkpoints does not automatically grant end-to-end exactly-once**: sinks, sources, external APIs, and reference data must all meet matching semantics.

### Time Windows and Late Events Post-Restart

An event with `eventTime=01:03` redelivered at 01:15 still belongs to window `[01:00,01:05)` under event-time rules. Never assign windows from consumer restart time.

Watermarks and allowed lateness govern whether to update old windows or quarantine late records. Post-recovery, state/window expiry must match checkpoints; pruning dedup keys too early lets replayed duplicates inflate revenue.

### Revision Adjustments After Recovery

A new event revising an older transaction from HCM 100 to HN 120 requires:

```text
Old contribution: HCM / old window -> subtract 100
New contribution: HN  / new window -> add 120
```

Never treat `eventId` purely as "seen before, ignore" when sources emit valid revisions. Retain prior contributions, revisions/sequences, and winner rules, committing adjustments alongside checkpoints per contract.

## 12. Rebalancing and Partition Handoff Between Workers

In consumer groups, partitions move from worker A to B when A stops, misses heartbeats, or workers scale.

Desired handoff sequence:

1. Worker A receives partition revocation/stop signal.
2. A stops feeding new work for that partition and resolves bounded in-flight tasks.
3. A attempts to commit progress and state safely **while still holding valid ownership**.
4. Coordinator confirms A lost processing/commit authority for the partition.
5. Worker B receives the partition, loads the selected checkpoint/state, and resumes from the committed position.
6. If A finishes a stale write late, sink idempotency/fencing prevents overwriting or double-counting.

Systems use **generations/epochs** or **fencing tokens** to distinguish current owners from stale attempts. This is vital when A hangs rather than cleanly stopping, leaving A and B both trying to write.

### Offsets Are Not Automatically Ownership

Knowing `checkpoint.nextOffset = 200` does not grant worker A permission to commit 201 after losing the partition. Coordinate with group ownership/generation and source protocols.

In distributed execution, per-partition checkpoints are necessary yet insufficient. Combine:

- Partition/tenant identification to avoid namespace collisions.
- Checkpoints/versions aligned with keyed state.
- Attempt fencing on commits.
- Idempotent or transactional sinks.
- Source offset and event ID provenance for reconciliation.
- Durable output confirmation before advancing checkpoints.

## 13. Batch vs. Streaming: Shared Principles, Different Resume Points

In finite batches, resume points may be:

- Completed files/manifests.
- Committed chunks/partition indices.
- Seekable record offsets or byte positions.
- Transaction/batch IDs and output staging manifests.

In unbounded streaming, resume points are typically per-partition checkpoints, source offsets/cursors, or engine savepoints.

| Aspect | Finite Batch | Continuous Streaming |
| --- | --- | --- |
| Input scope | File snapshots, manifests, finite offset sets | Continuously evolving sources |
| Natural end | End of batch/chunk | Requires stop signal, savepoint/checkpoint |
| Temporary state | Spill files, staging reports | Buffers, keyed/window state, checkpoints |
| Resume point | Committed file/chunk/cursor | Per-partition offset/checkpoint |
| Failure handling | Retry chunk or full batch | Replay from checkpoint |
| Output commit | Staging → validate → publish | Sink upsert/transaction/checkpoint-aware |
| Count reconciliation | Input manifest vs. accepted/rejected/failed | By offset range or checkpoint epoch |
| Stop risk | Half-written output files, dangling temp data | Unacked in-flight work, duplicates, skewed state |

**Never store resume position as "lines read" if the parser lacks a one-to-one mapping to source records.** Embedded newlines in CSVs, compressed streams, or opaque paginated API cursors prevent line counts from seeking accurately. Without stable cursors, **checksummed chunk/file manifests** can be far safer than fragile custom offsets.

## 14. Backpressure, Throughput, and Shutdown Limits

When intake outpaces processing, consumers hold many fetched-yet-unfinished records. At stop time, in-flight/queued depths can be huge. Draining indefinitely delays deployments/scale-ins; killing immediately forces heavy replays.

Configure explicit bounds:

| Parameter | Meaning |
| --- | --- |
| `maxInFlight` | Maximum concurrent messages lacking durable effects |
| `pollBatchSize` | Records fetched per poll |
| `drainDeadline` | Time allotted to drain running tasks after stop |
| `checkpointInterval` | Normal interval between periodic checkpoints |
| `retryBudget` | Retry/backoff cap before quarantine or halt |
| `maxUncommittedDistance` | Gap allowed between read cursor and committed checkpoint |
| `allowedLateness` | Late window acceptance span |
| `stateRetention` | TTL matching replay, dedup, correction, and window needs |
| `rebalanceTimeout` | Partition handoff budget per consumer group protocol |

Never pick hardcoded numbers without justification. One workload drains in 30 seconds; another with long transactions/checkpoints takes more. Crucially, **when time runs out, keep checkpoints safe**—never ack unfinished records just to exit faster.

### Limiting Prefetching

Rapid growth in `readCursor - committedCursor` signals accumulating unfinished work. Pause sources, cap in-flight items, tune workers, address hot keys, or cut sink latency. Acceleration must never compromise safe ack order or duplicate outputs.

### Never Prune State Too Early

Wiping all `seenEventIds` and window state during shutdown lets post-restart retries double-count despite valid offsets. State needed across restarts must checkpoint or persist durably with proper retention; cleaning temporary scratch is separate.

## 15. Metrics and Traces for Verifying Resume Behavior

A minimal operational report should track:

| Metric / Field | Purpose |
| --- | --- |
| `source_partition` and `owner_epoch` | Identify authoritative partition/attempt |
| `fetched_position` | How far the source has delivered |
| `checkpoint_next_offset` | Where restart will resume |
| `last_checkpoint_time` / `duration` | Catch slow or failing checkpoints |
| `in_flight_count`, `queued_count` | Estimate drain time and potential replay volume |
| `sink_committed_events` | Committed source effects in appropriate units |
| `replay_count`, `dedup_hit_count` | Measure restart/rebalance impact |
| `gap_blocked_offset` | First offset blocking checkpoint progression |
| `quarantine_committed_count` | Error records durably persisted pre-ack |
| `state_bytes`, `active_windows` | Stateful recovery footprint and TTLs |
| `event_time_lag`, `processing_lag` | Separate late events from processing backlog |
| `stop_requested_at`, `drain_duration` | Monitor graceful shutdowns |
| `shutdown_timeout_count` | Instances missing drain deadlines |
| `commit_unknown_count` | Ambiguous sink commit outcomes |

**Never treat raw offset deltas as unique completed event counts.** Offsets can have gaps, independent partitions, retention drops, or source resets. Count processed records explicitly within confirmed scopes rather than subtracting offsets blindly.

### Structured Log Pattern

```text
run=stream-20261129-A partition=p0 ownerEpoch=17
action=STOP_REQUESTED readCursor=105 checkpointNext=101
inFlightOffsets=[101,102,103,104]

run=stream-20261129-A partition=p0 ownerEpoch=17
action=DRAIN_RESULT durablePrefixNext=103
uncommittedOffsets=[103,104]

run=stream-20261129-A partition=p0 ownerEpoch=17
action=STOPPED checkpointNext=103 status=PARTIAL_DRAIN
```

Values are illustrative; if draining fails to commit anything, the checkpoint stays at 101. Crucially, logs **distinguish partial states** and never report `PARTIAL_DRAIN` as "everything processed."

When logs include event IDs, error sources, or sensitive details, enforce data-protection and retention policies; never put raw payment payloads into high-cardinality metric labels.

## 16. Common Design Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Committing `lastFetchedOffset + 1` | Skips queued messages | Commit prefix safely processed/persisted |
| Acking before sink write | Crashes lose results | Clarify semantics; usually commit effects before ack |
| Non-idempotent sink writes | Replays inflate revenue | Keys/transactions/upserts or versioned corrections |
| Using max offset across partitions | Skips lagging partitions | Checkpoint per partition |
| Committing `maxCompletedOffset` under concurrency | Skips unfinished holes | Track contiguous completion prefix |
| Saving offsets without state snapshots | Restarts lose sums/dedup | Checkpoint source positions and state consistently |
| Interrupting tasks and assuming rollback | Stale tasks may still write | Cooperative stop, fencing, idempotent/transactional sinks |
| Acking and logging poison events | Loses recoverable evidence | Durable quarantine/DLQ pre-ack |
| Unbounded retries without backoff | Hot loops, stalled partitions | Retry budgets, backoff, alerts |
| Clearing dedup state on stop | Post-restart replays double-count | Proper retention and checkpoints |
| Using processing time instead of event time on replay | Events land in wrong windows | Preserve `Instant` and event-time windowing |
| Claiming "exactly-once" because happy tests lack duplicates | Breaks on mid-commit crashes | Inject faults across entire source–state–sink path |
| Treating commit timeout as guaranteed failure | Retries duplicate effects | Unknown commit state; query/idempotency keys |
| Ignoring partition ownership on rebalance | Old worker commits past new worker | Generations/epochs and fencing |
| Deleting checkpoints with temp scratch | Breaks safe resumption | Separate scratch from recovery state |
| Testing only happy paths | Bugs surface only on deploys/restarts | Fault injection between every step |

## 17. Stop–Resume Testing and End-to-End Invariants

Tests must inject failures **between every critical step**, never only at the happy end of a run.

| Test Case | Action | Expected Outcome |
| --- | --- | --- |
| Stop when idle | Request stop with empty in-flight | Checkpoint unchanged, resources closed cleanly |
| Stop after one event | Sink commits, then checkpoint succeeds | Resumes at next offset |
| Stop with far-fetched buffer | Fetched to 100, committed only to 70 | Restarts at checkpoint 70, never cursor 100 |
| Crash before sink | Read event without writing | Offset unchanged, event re-read |
| Crash post-sink pre-ack | Sink wrote, checkpoint lagged | Replay + idempotent sink avoids double-counting |
| Crash post-checkpoint | Both sink/state committed consistently | Resumes at next offset, zero loss |
| Out-of-order completion | 10, 12, 13 done; 11 pending | Never commits past 11 |
| One slow partition | p0 at 100, p1 at 20 | Independent p0/p1 checkpoints |
| Poison event | Unfixable malformed schema | Durable quarantine before ack per policy |
| Transient sink outage | Temporary DB failure | Retry/backoff, never ack pre-commit |
| Sink commit timeout | Uncertain commit status | Check idempotency/commit marker, never blind-add |
| Graceful stop timeout | Task misses deadline | Keep offset unacked, don't wipe resources still in use |
| Concurrent rebalance | A still running as B acquires partition | Owner fencing; no conflicting writes/commits |
| Post-TTL replay | Dedup state expired | Matches documented retention limits |
| Late event | Old-window event arrives post-trigger | Matches watermark/allowed-lateness policy |
| Region-changing correction | New revision moves HCM to HN | Retracts old group, adds new, proper output version |
| Checkpoint/state recovery | Restore aligned offsets and keyed state | Zero lost or duplicated contributions |
| Rule/ref version upgrade | Restart with new config | Pinned versions or intentional tracked backfill |
| Multi-attempt execution | Attempt A crashes, B commits | Final metrics never sum overlapping attempts |
| Expired source retention | Checkpoint points to deleted offset | Never silently seek latest; trigger restore/backfill or BLOCKER |

### Verification Invariants

**Invariant 1 — Acks never overtake durable outcomes:**

For prefix-based partition checkpoints, all positions before `checkpointNext` within processing scope have reached final decisions and required effects committed per policy.

**Invariant 2 — Business output conservation:**

If each logical payment contributes one amount post-dedup/revision, sink totals equal the sum of final contributions regardless of retries or attempt counts.

**Invariant 3 — Checkpoint recovery:**

On resuming from `checkpointNext`, unacknowledged items re-read or recover via an equivalent proven mechanism—never treating "fetched" as "finished."

**Invariant 4 — Partition independence:**

Every partition keeps distinct checkpoints and owners. Never commit partition B's position from progress observed on partition A.

**Invariant 5 — Consistent state:**

If keyed/window state reflects pre-checkpoint events, source offsets and sinks align. On replay, deduplication/corrections match exact semantics.

**Invariant 6 — Explicit failure semantics:**

Excluded/quarantined records become eligible for ack only once promised final decisions are durably persisted; pending retries never count as successes.

### Sequential Fault Injection

Design tests by injecting failures immediately after each step:

```text
poll -> decode -> validate -> transform -> sink write
     -> sink commit -> state snapshot -> checkpoint commit
     -> release ownership
```

At every injection point, restart from persisted input/checkpoint/sink state. Compare `(eventId, revision, committedContribution)` sets and per-key sums. **Never compare only message read counts**, since at-least-once replays raise read counts while final outputs remain exact.

## 18. Practice Exercise

A DATA_PROCESSING system has three order-event partitions. Each event carries `tenantId`, `eventId`, `revision`, `region`, `status`, `amount`, `eventTime`, `partitionId`, and `offset`. Pipeline:

```text
poll source
  -> parse / normalize
  -> resolve duplicates + revisions
  -> join reference version by event time
  -> filter status PAID
  -> groupBy(region, 5-minute tumbling window)
  -> update state
  -> sink upsert / correction
  -> checkpoint source position + state
```

Conditions:

- Partition p0 fetched up to offset 149, yet only offsets 100–119 have durable effects; 120 is retrying, while 121–130 already wrote sink effects.
- Partition p1 committed `nextOffset=57` with zero in-flight.
- Partition p2 is rebalancing: old worker A has an unconfirmed HTTP write while new worker B prepares to take over.
- One event replays with the same `eventId` after restart; another carries a new revision updating region and amount.
- The consumer must handle both planned deployment stops and stops triggered by sink outages.

Requirements:

1. Clearly define `readCursor`, `processed`, `sinkCommitted`, `checkpointNext`, and `inFlight`. For p0, what is the highest commit-eligible checkpoint if offset 120 remains unfinished?
2. Sketch the state machine `RUNNING → STOP_REQUESTED → QUIESCING → DRAINING → CHECKPOINTING → STOPPED`, adding `STOPPED_INCOMPLETE` on deadline expiry.
3. Design a checkpoint schema keyed by `(tenantId, partitionId, ownerEpoch)` storing next position, rule/reference versions, and associated state.
4. Design an async task queue and **contiguous ack prefix** algorithm that never commits past retrying offsets. Explain why `max(completedOffset)` fails.
5. Choose policies for `BAD_AMOUNT`, `UNKNOWN_REGION`, sink timeouts, and DLQ unavailability. Which cases may ack, and which must hold offsets?
6. Simulate a crash after sink commit yet before ack. Propose durable idempotency keys and checks for same-ID differing-payload duplicates.
7. Describe how A hands p2 to B using owner epochs/fencing to prevent late callbacks from A corrupting outputs.
8. Design checkpointed state for `seenEventIds` and `(region, windowStart)` totals with watermarks, TTLs, allowed lateness, and corrections.
9. Define a policy when source checkpoints point to retention-expired offsets. When must you fail, restore from snapshots, or backfill instead of silently jumping to "latest"?
10. Propose at least eight metrics covering gap offsets, checkpoint lag, drain duration, replays, dedup hits, commit-unknowns, late events, and active state bytes.
11. List at least ten tests/fault injections covering pre/post-sink crashes, idle stops, stop timeouts, out-of-order completion, rebalances, poison events, state recovery, and corrections.
12. Propose how to reconcile logical events and final sink contributions across two restarts without double-counting attempt metrics.

**Completion criteria:** a reviewer can identify the **safe resume position per partition**, why that offset was eligible, which effects may still replay, which state/sink entries must recover, and how zero lost or duplicated business data is proved.

## Key Takeaways

**Graceful shutdown is a consistency protocol, not merely calling `stop()`.** Stop admitting new work, resolve in-flight items within deadlines, finalize durable effects and state, and commit only **safe offset prefixes**; on restart, resume strictly from committed checkpoints and replay policies rather than the farthest polled cursor.

In DATA_PROCESSING, offsets belong per partition and never substitute for event IDs; keyed/window state, dedup, watermarks, TTLs, and sinks must align with source progress. Writing sinks before acking avoids drops under at-least-once delivery yet demands idempotency/transactions to survive replays. **A trustworthy pipeline can account precisely for which records are durable, which must replay, who holds commit authority, and which outputs stand published after any stop, crash, or rebalance.**
