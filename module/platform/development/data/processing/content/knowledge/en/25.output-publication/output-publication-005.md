# Coordinating Result Writes with Processing Progress

> **Chapter:** Output Publication  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines across normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **computed**, **staged**, **sink committed**, **published to readers**, and **source progress acknowledged**; never collapse these milestones into a single "done" state.
2. Explain two opposite failure windows: **ACK/checkpoint before writing results** risks data loss, while **writing results before ACK** risks replays and double counting.
3. Coordinate **source cursor/offset**, **processing state**, and **sink commit** using transactions, idempotent upserts, checkpoint barriers, or staging + manifests depending on system capabilities.
4. State the exact scope of at-most-once, at-least-once, and exactly-once **effects**, without assuming a Java handler runs only once.
5. Write Java 17 code simulating a crash after the sink applies a transaction yet before acknowledging the offset, then replay safely and reconcile `SUM/COUNT` against a Stream API baseline.
6. Explain the rule of **advancing checkpoints only past contiguously completed offsets** under parallel execution, and how to keep keyed state, windows, watermarks, or CDC revisions consistent.
7. Design batch report publication using staged files, checksums, manifests/versions, and atomic visibility; handle retries, speculative tasks, backfills, and rollbacks.
8. Build a failure matrix, metrics, reconciliation invariants, and applied exercises for batch, streaming, distributed processing, and multi-sink setups.

## 2. The Problem: Revenue Written Successfully Yet the Source Does Not Know

A `DATA_PROCESSING` job reads `PAID` payment events, normalizes currencies, enriches `customerTier`, groups by `(businessDay, customerTier)`, and writes to a total-revenue table. The source may be a batch file or streaming topic; the sink may be a database, object storage, or broker.

Suppose a worker receives an event:

```text
source partition=3, offset=125
eventId=e-101, paymentId=p-01
customerId=c-01, amountUsd=100.00
```

The worker correctly computes `SUM += 100.00, COUNT += 1`. The database **commits**. Immediately afterward the worker dies, before ACKing or saving the source checkpoint. Upon restart, the system resumes from the old offset and encounters **the exact same event e-101 once more**.

If the handler simply runs the increment command again, revenue becomes `200.00`. If the worker does the reverse—ACKing the offset before the sink commits and then crashing—the event may **never be redelivered**, leaving zero contribution in the report.

### Two Opposite Errors

```mermaid
flowchart TD
    I["Receive record from source"] --> P["Parse / filter / transform / aggregate"]
    P --> C{"Execution order?"}
    C -->|ACK first, then write| A["Offset ACK succeeds"]
    A --> F1["Crash before sink commit"]
    F1 --> L["LOST CONTRIBUTION: source already advanced"]
    C -->|Write first, then ACK| W["Sink commit succeeds"]
    W --> F2["Crash before ACK"]
    F2 --> R["Source redelivers"]
    R --> D{"Does sink deduplicate?"}
    D -->|No| X["DOUBLE-COUNTED contribution"]
    D -->|Yes| OK["Single effect; safe to re-ACK"]
```

**Picking either order alone does not solve the problem.** When source and sink are two independent systems, a gap between their commits still exists. You must add a **protocol** (shared transaction when feasible, or idempotency + replay, or sink-supported coordinator/checkpointing).

## 3. Five Distinct Milestones in the Output Lifecycle

| Milestone | Exact Meaning | Safe to ACK Source Yet? |
|---|---|---|
| **Computed** | Worker computed `Stats(sum,count)` in RAM | **No**: crash loses the result |
| **Staged** | Result/partial written to staging, not yet final | Only if a durable protocol owns the unfinished work |
| **Sink committed** | Sink effect committed per storage contract | Potentially, if retries are safe and ACKs align with boundaries |
| **Published/visible** | Consumers can read the complete result version | Depends on publication model; may differ from commit time |
| **Source progress committed** | Offset/checkpoint/manifest confirms input range safely processed | Advance only past work satisfying the guarantee |

**A write response is not always a durable commit.** An API returning success may have only buffered the request; a file `flush()` does not guarantee durable sync on every filesystem; sending a message does not always mean the broker committed it and consumers see it. Know your sink's concrete durability and visibility conditions.

### Different Places Where "Progress" Lives

- **Source progress:** broker offset, file range/chunk manifest, source cursor, or database log position.
- **Processing progress:** completed tasks, keyed state, window timers, operator snapshots, partial aggregate IDs.
- **Sink progress:** transaction ID, committed version/epoch, object manifest, or outbound message sequence.
- **Publication progress:** which report version is selected as `CURRENT` or exposed to consumers.

Simply logging `lastProcessed=125` does not mean offset 125 was durably persisted in the sink.

## 4. Timeline Diagram: Crash Location Changes Everything

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Worker
    participant K as Sink
    S->>W: Delivery e-101 / offset 125
    W->>W: Validate, transform, aggregate
    W->>K: Idempotent write e-101
    K-->>W: Commit e-101 succeeded
    Note over W: Crash / network drop before ACK
    S->>W: Redelivery e-101 / offset 125
    W->>K: Retry same eventId and payload
    K-->>W: Already applied; do not add a second time
    W-->>S: ACK / checkpoint progress
```

Here there are two deliveries, two handler invocations, and possibly two write attempts, yet **one contribution** is accepted at the sink. This holds only if the sink commits the dedup marker and business change within the same commit boundary.

### Crash Matrix

| Where Did the Crash Occur? | Source Progress | Sink Effect | Recovery Action |
|---|---|---|---|
| Before parse/validate | Not advanced | None | Re-read and process |
| After computing in RAM, before write | Not advanced | None | Recompute from source |
| After staging write, before publish | Advanced or not per protocol | Not visible | Resume via manifest/staging; do not treat as published |
| After sink commit, before ACK | Not advanced | Present | Replay **same idempotency key**; skip duplicate effect, then ACK |
| ACK before sink commit | Advanced | Absent | **Risk of permanent data loss** unless another durable handoff exists |
| Commit request timed out | Uncertain | Uncertain | Query state or idempotent retry; never mint a new ID |
| After sink commit and ACK, before consumer refresh | Advanced | Present, maybe not yet visible in active report | Follow publication/version policy; never re-add |

You cannot conclude "write succeeded" just because a worker logged `INFO completed`. You need **commit** evidence, source identifiers, and recovery handling for uncertain responses.

## 5. Result Guarantees Must Specify Boundaries

| Model | Common Mechanism | What Must Be Accepted or Added |
|---|---|---|
| **At-most-once** | ACK early or do not retry | May lose data if crashing before effect |
| **At-least-once** | ACK only after safe processing; allows replay | Code/effects may repeat unless sink deduplicates |
| **Exactly-once effect in sink X** | Replay allowed; one logical contribution commits in X | Needs proper identity, atomic dedup + effect, or absolute upsert |
| **Checkpoint-aligned exactly-once in engine** | Coordinates state, source positions, and sink commits via protocol | Applies only to connectors/sinks inside the supported protocol |
| **End-to-end across multiple systems** | May require outbox/inbox/idempotent APIs/transactions | Do not assume one engine's guarantee makes HTTP, email, or another DB exactly-once |

**"Exactly once" does not mean a Java method runs strictly once.** Workers can re-execute due to node failures, timeouts, or speculation. Correctness demands that each effective event is reflected the right number of times in the **defined business state**.

### Identity of the Unit of Effect

An immutable payment event can use `eventId`. A CDC change needs `(paymentId,revision)` or `changeId`; a batch partial needs `(jobId,chunkId)` separate from `attemptId`; a snapshot output needs `(reportVersion,groupKey)`.

If a retry mints a brand-new idempotency key, the sink no longer knows it is **the same contribution**. If the same key carries a different payload, verify fingerprints/schemas/versions or raise a conflict—never silently merge into the old entry.

## 6. Core Invariants: Source Coverage and Effective Contributions

Suppose the valid input set for a snapshot is `E`, post-validation/dedup, and only `PAID` events in `E` count. For each immutable event `e`:

\[
\forall e\in E_{\mathrm{PAID}},\qquad
\mathrm{effectiveContributions}(e)=1.
\]

For `groupBy(customerId)`, `SUM/COUNT`:

\[
\sum_k\mathrm{groupCount}[k]
=|E_{\mathrm{PAID}}|,
\]

\[
\sum_k\mathrm{groupSum}[k]
=\sum_{e\in E_{\mathrm{PAID}}}\mathrm{amountUsd}(e).
\]

At the source, classify each stage:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected},
\]

\[
\mathrm{recordsAcceptedUnique}
=\mathrm{recordsPaid}+\mathrm{recordsOther}.
\]

Depending on contract, include `recordsDuplicate`, `pendingEnrichment`, `lateEvents`, and `corrections`. **Never add attempt/retry counts into effective payment counts.**

### Progress Advances Only Past Safe Input

If offsets 100 and 102 have committed effects while offset 101 is still unfinished, the checkpoint **must not** jump to 103 if recovery will resume at 103 without another durable owner for offset 101.

```text
Partition 7:
  100 → COMMITTED
  101 → PENDING
  102 → COMMITTED

Contiguous safe prefix = 100
Next offset safe to resume = 101
Must not checkpoint nextOffset=103.
```

This is especially critical under async/concurrent processing where tasks **complete out of source order**.

## 7. ACK, Checkpoint, and Cursor Do Not Share One Numbering Convention

**ACK** can apply per message, offset range, message batch, or consumer transaction. **Checkpoint** can save source position alongside operator state. **Cursor** can be an API page token or file byte offset.

For instance, Kafka typically stores the **offset of the next record to read** per partition (having read offset 125, the next position is 126). Some APIs instead record `last acknowledged offset=125`. Document explicitly whether a value is `nextOffset` or `lastAck` to avoid off-by-one bugs.

| Source Type | Progress Tracking | Publication Constraint |
|---|---|---|
| Fixed batch files | `fileVersion, byteRange/chunkId`, chunk status | Never mark chunk done before durable output |
| Kafka-like topic | `topic,partition,nextOffset` | Never skip gaps; handle retry/replay by business key |
| CDC log | `sourceLogPosition,transactionId,revision` | Preserve multi-row transaction changes and version state |
| Cursor-based API | `snapshotId,nextCursor` | Cursor must bind to an unchanging source or snapshot mechanism |
| Streaming engine | Checkpoint ID and operator state | Sink must integrate or provide boundary idempotency |

In batch, incrementing `processedRows` in RAM does not prove the job published full output. In streaming, logging `offset 126` in application logs does not prove the broker committed that offset.

## 8. Minimal Safe Workflow for Replayable Sources

For sinks supporting idempotency, use this lifecycle:

1. Receive event with source locator, stable idempotency key, and schema/config/rule versions.
2. Validate, transform, and fetch the matching reference snapshot.
3. Attempt to **write the contribution** to the sink via unique key or absolute versioned upsert.
4. Wait for **durable commit**; if commit outcome is uncertain, query status or retry with the same key.
5. Once the event is known effective or safely deduplicated, advance **contiguous** progress per partition.
6. ACK/checkpoint source progress per protocol—never skip gaps and never ACK before safe effect.
7. On replay, verify idempotency key/payload; never treat a rerun as a new payment.

```text
read(e) → process(e) → idempotentSinkCommit(e)
                              ↓
                     safe source progress
                              ↓
                      ACK / checkpoint
```

**Warning:** this workflow achieves at-least-once delivery with idempotent effects; it **does not** fuse ACK and sink writes across two systems into one physical transaction. Marker durability, key retention, replay horizons, and source capabilities must all be stated in the guarantee contract.

## 9. Complete Java 17: Crash After Sink Effect, Before Source ACK

The example below intentionally models two boundaries:

- **Sink:** a synchronized `InMemoryLedger` tracking applied events by `eventId` and `SUM/COUNT` totals.
- **Source progress:** a `Progress` tracker holding `lastAck`, allowing offset acknowledgment strictly in **contiguous** order.

The program processes five payments at offsets 0–4. At offset 1, the sink applies the effect, then the worker **intentionally crashes before ACK**. The next pass resumes at `lastAck+1`, reprocessing offset 1. The ledger recognizes `eventId` as already applied and does not add again.

**Intentional limitation:** both objects reside in RAM and persist across two passes **of the same JVM** for simulation. They are **not durable across a real process restart**. Java monitors do not replace database transactions or durable checkpoints.

Save as `PublicationAndProgressExample.java` and run with Java 17:

```java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class PublicationAndProgressExample {
    record Payment(
        long offset,
        String eventId,
        String customerId,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    enum Outcome { APPLIED, DUPLICATE }

    static void validate(Payment p) {
        if (p == null
                || p.offset() < 0
                || p.eventId() == null || p.eventId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.amountUsd() == null
                || p.amountUsd().scale() != 2
                || p.amountUsd().signum() < 0) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    // Simulates a sink with marker and aggregates under one JVM monitor.
    // Provides no durability across real process restarts.
    static final class InMemoryLedger {
        private final Map<String, Payment> applied = new HashMap<>();
        private final Map<String, Stats> totals = new HashMap<>();
        private long attempts;
        private long effective;
        private long duplicates;

        synchronized Outcome apply(Payment p) {
            validate(p);
            attempts = Math.addExact(attempts, 1);
            Payment previous = applied.get(p.eventId());
            if (previous != null) {
                if (!previous.equals(p)) {
                    throw new IllegalStateException("EVENT_ID_CONFLICT");
                }
                duplicates = Math.addExact(duplicates, 1);
                return Outcome.DUPLICATE;
            }

            Stats old = totals.getOrDefault(
                p.customerId(), new Stats(new BigDecimal("0.00"), 0));
            Stats updated = old.plus(new Stats(p.amountUsd(), 1));

            totals.put(p.customerId(), updated);
            applied.put(p.eventId(), p);
            effective = Math.addExact(effective, 1);
            return Outcome.APPLIED;
        }

        synchronized Map<String, Stats> snapshot() {
            return Map.copyOf(totals);
        }

        synchronized long attempts() { return attempts; }
        synchronized long effective() { return effective; }
        synchronized long duplicates() { return duplicates; }
    }

    // Single-partition example source with contiguous offsets 0..N-1.
    static final class Progress {
        private long lastAck = -1;

        long nextOffset() {
            return lastAck + 1;
        }

        void acknowledge(long completedOffset) {
            if (completedOffset != nextOffset()) {
                throw new IllegalStateException("NON_CONTIGUOUS_ACK");
            }
            lastAck = completedOffset;
        }

        long lastAck() { return lastAck; }
    }

    static final class SimulatedCrash extends RuntimeException {
        SimulatedCrash(long offset) {
            super("CRASH_AFTER_SINK_BEFORE_ACK: offset=" + offset);
        }
    }

    static void consume(
            List<Payment> source,
            InMemoryLedger sink,
            Progress progress,
            long crashAfterSinkAtOffset
    ) {
        for (long i = progress.nextOffset(); i < source.size(); i++) {
            Payment p = source.get((int) i);
            if (p.offset() != i) {
                throw new IllegalStateException("SOURCE_GAP_OR_REORDER");
            }

            // Step 1: apply idempotent effect at sink.
            sink.apply(p);

            // Simulate crash AFTER sink effect, BEFORE ACK.
            if (i == crashAfterSinkAtOffset) {
                throw new SimulatedCrash(i);
            }

            // Step 2: advance source progress only after effect is safe.
            progress.acknowledge(i);
        }
    }

    static Payment p(
            long offset, String eventId, String customerId,
            String amount
    ) {
        return new Payment(
            offset, eventId, customerId, new BigDecimal(amount)
        );
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            p(0, "e-001", "c-01", "100.00"),
            p(1, "e-002", "c-02", "40.00"),
            p(2, "e-003", "c-01", "15.00"),
            p(3, "e-004", "c-02", "10.00"),
            p(4, "e-005", "c-03", "5.00")
        );

        // Oracle independent of source ACK and ledger.
        Map<String, Stats> reference = source.stream()
            .peek(PublicationAndProgressExample::validate)
            .collect(Collectors.toMap(
                Payment::customerId,
                event -> new Stats(event.amountUsd(), 1),
                Stats::plus
            ));

        InMemoryLedger sink = new InMemoryLedger();
        Progress progress = new Progress();

        try {
            consume(source, sink, progress, 1);
            throw new AssertionError("EXPECTED_CRASH_NOT_TRIGGERED");
        } catch (SimulatedCrash expected) {
            System.out.println(
                "First run crashed after sink at offset=1");
        }
        System.out.println(
            "After first run: lastAck=" + progress.lastAck()
            + " sinkApplied=" + sink.effective());

        // Simulated "restart": retain existing in-RAM sink/progress.
        // Inject no fault on second pass. Offset 1 will be re-read.
        consume(source, sink, progress, -1);

        if (progress.lastAck() != 4
                || progress.nextOffset() != 5
                || sink.attempts() != 6
                || sink.effective() != 5
                || sink.duplicates() != 1
                || !sink.snapshot().equals(reference)
                || !new Stats(new BigDecimal("115.00"), 2)
                    .equals(reference.get("c-01"))
                || !new Stats(new BigDecimal("50.00"), 2)
                    .equals(reference.get("c-02"))
                || !new Stats(new BigDecimal("5.00"), 1)
                    .equals(reference.get("c-03"))) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }

        System.out.println(
            "After replay: lastAck=" + progress.lastAck()
            + " attempts=" + sink.attempts()
            + " effects=" + sink.effective()
            + " duplicates=" + sink.duplicates());

        new TreeMap<>(sink.snapshot()).forEach((customer, stats) ->
            System.out.println(
                customer + " sum=" + stats.sum().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Reconciled=true");
    }
}
```

Expected business output:

```text
First run crashed after sink at offset=1
After first run: lastAck=0 sinkApplied=2
After replay: lastAck=4 attempts=6 effects=5 duplicates=1
c-01 sum=115.00 count=2
c-02 sum=50.00 count=2
c-03 sum=5.00 count=1
Reconciled=true
```

## 10. Code Analysis: What Is Guaranteed?

1. The first pass processes offset 0, commits its effect, and ACKs; offset 1 also applies its effect but crashes before ACK. Hence `lastAck=0` while the sink holds **two applied events**.
2. The second pass reads from `lastAck+1=1`; `e-002` is classified as `DUPLICATE` yet safely finishes and ACKs offset 1. Offsets 2–4 apply for the first time.
3. Total **6 handler calls to `sink.apply`**: 5 unique events plus one replay. Revenue has only **5 contributions**, matching the oracle built from `source.stream()`.
4. `Progress.acknowledge` accepts only contiguous offsets, preventing the coordinator from skipping unfinished work.
5. `InMemoryLedger.apply` guards both the ID map and aggregates under the same monitor. Within one JVM, this simulates duplicate-free replay effects; **it is not a durable transaction**.
6. `Payment` is an immutable record; same `eventId` with differing customer, amount, or offset triggers `EVENT_ID_CONFLICT`. In practice, the same `eventId` can appear at a **different offset** on republish; idempotency keys and payload fingerprints should separate the **source locator** from **business identity** instead of comparing whole objects including offset like this single-partition demo.
7. The sample dataset is pre-validated with no `PENDING` or corrections. With CDC or filters, checkpoints must cover committed valid-skip/quarantine decisions too, not only revenue-generating events.
8. The demo is single-threaded and non-persistent; any claim of end-to-end exactly-once after a real crash requires supporting sink, checkpoint, and source protocols.

### Why Can't This Be Solved with a `processed` Boolean?

A `processed[eventId]=true` map separate from the increment operation creates two failure modes:

- Persisting `processed` before incrementing -> crash loses the contribution.
- Incrementing before persisting `processed` -> crash double-counts.

Only when the marker and business change commit atomically within the same durable boundary—or when output is an **absolute versioned upsert** guarding against older versions—can replay safety be guaranteed.

## 11. When Sink and Progress Share One Database: Combine in One Transaction

When a consumer writes results **and** stores source progress in the same ACID database, both can sit inside **one transaction**. Conceptual PostgreSQL example with three tables:

```sql
CREATE TABLE processed_events (
    consumer_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (consumer_id, event_id)
);

CREATE TABLE customer_totals (
    consumer_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount_usd NUMERIC(24,2) NOT NULL DEFAULT 0,
    payment_count BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (consumer_id, customer_id)
);

CREATE TABLE source_progress (
    consumer_id TEXT NOT NULL,
    source_partition TEXT NOT NULL,
    next_offset BIGINT NOT NULL,
    PRIMARY KEY (consumer_id, source_partition)
);
```

Assume `source_progress` is initialized with each partition's starting offset, the consumer holds valid ownership (or fencing), and events are validated.

### Sequential Per-Partition Transaction Protocol

```text
BEGIN
  SELECT next_offset FROM source_progress
    WHERE consumer_id=:id AND source_partition=:p
    FOR UPDATE

  If inputOffset < next_offset:
     → already inside committed progress range; verify state if needed
     → COMMIT, safely re-ACK; do not add money

  If inputOffset > next_offset:
     → gap: ROLLBACK, wait for preceding offset to complete

  If inputOffset == next_offset:
     → INSERT processed_events(eventId,fingerprint)
       with UNIQUE constraint; if duplicate, compare fingerprint
     → ONLY IF eventId newly claimed:
          upsert customer_totals adding (amount,1)
     → UPDATE source_progress SET next_offset=inputOffset+1
     → Atomically COMMIT marker, aggregate, and progress together

After COMMIT:
  ACK source per broker/cursor contract
```

This is **protocol pseudocode**, not a runnable stored procedure. `SELECT ... FOR UPDATE` protects the progress row; the unique constraint protects `eventId`. The application must run claim, aggregate update, and progress update **in one transaction** and handle conflicts, deadlocks, and serialization failures.

### How to Upsert the Effect on a New Claim

```sql
-- Execute inside the transaction and ONLY when INSERTing
-- the new marker succeeds. Never run for duplicate eventIds.
INSERT INTO customer_totals (
    consumer_id, customer_id, amount_usd, payment_count
)
VALUES (
    :consumer_id, :customer_id, :amount_usd, 1
)
ON CONFLICT (consumer_id, customer_id)
DO UPDATE SET
    amount_usd =
        customer_totals.amount_usd + EXCLUDED.amount_usd,
    payment_count =
        customer_totals.payment_count + EXCLUDED.payment_count;
```

**If the DB commits yet the broker ACK fails**, the broker can redeliver the old offset. Because DB `next_offset` has already passed that offset and the effect/marker committed in the same transaction, the consumer can safely re-ACK without increasing totals. Do not get stuck assuming every replay must satisfy `inputOffset==next_offset`.

**Distinguish two ACK layers:** progress in the DB is the source of truth for this stage; broker ACK can still be duplicated or delayed. If using only broker ACKs while DB progress lives on another boundary, you fall back to relying on idempotency and replay policies.

### Limits of the Single-DB Protocol

- Guarantees effects **only inside this DB** and within the defined consumerId/eventId scope; does not make a second HTTP API or email atomic.
- Timezone, currency, rule version, and reference snapshot must still be set in the report contract; **flawless transactions do not turn wrong input data into right results**.
- When handling multiple partitions concurrently, track source progress **per partition**; never save one `globalOffset` pretending every partition finished.
- If a payment has `UPSERT/DELETE` revisions, blind `(+amount,1)` addition breaks; you need versioned state, retract/add, and atomic updates.
- Operational needs remain: marker retention, transaction isolation, hot-key lock contention, overflow, and handling uncertain commit outcomes.

## 12. When Source and Sink Are Separate Systems: Match Protocol to Real Capabilities

Not every application can place source ACKs and sink commits in one ACID transaction. Options:

| Strategy | Coordination Mechanism | Guarantees and Limits |
|---|---|---|
| **Idempotent sink + ACK after commit** | Safe replay with same key | Works for at-least-once; markers must be durable/retained long enough |
| **Absolute/versioned upsert** | Write full value by `(reportVersion,key)` | Same-version retry does not double-count; must block stale overwrites |
| **Effect + progress in one DB transaction** | Single ACID transaction | Guaranteed inside DB; broker ACK may still retry |
| **Checkpoint-aware transactional sink** | Prepare/commit aligned to checkpoint/epoch | Needs engine + connector + sink supporting protocol, fencing, recovery |
| **Staging + atomic manifest** | Write multiple files/partials, then publish complete version | Fits batch/object storage reports; atomic visibility needs a stable pointer |
| **Transactional outbox/inbox** | Record emission intent with business state; downstream deduplicates | May physically publish duplicates; consumer deduplicates effects |
| **Best-effort dual write** | Write two systems independently without coordination | Cannot guarantee zero loss or zero double-counting on crash |

### Do Not Extrapolate Connector Labels to the Whole Pipeline

An engine with exact checkpointing can still invoke a non-idempotent HTTP API inside `map()`. The engine may replay the operator after a failure and call the API a second time. Engine guarantees on supported state/sinks **do not automatically extend** to out-of-protocol side effects.

Architectural decisions must answer: **who knows source progress, who owns the transaction, who holds the idempotency key, who decides output is published, and what happens if any ACK is lost?**

## 13. Writing Results and Publishing Results Are Two Separate Steps

A job can **finish writing** every file to staging before letting downstream read them. A database transaction can commit individual groups successfully while the full-period report should appear only when **all groups are complete**.

### Example Risk: "Half-New, Half-Old Report"

Suppose current report version `v1` has two groups:

```text
v1:
  c-01 = (sum=100, count=1)
  c-02 = (sum= 50, count=1)
```

A job recomputes `v2`:

```text
v2:
  c-01 = (sum=120, count=1)
  c-02 = (sum= 60, count=1)
```

If `c-01` is overwritten in place and a crash occurs before writing `c-02`, readers can observe `(120,50)`—a result belonging to **neither v1 nor v2**.

Safer design:

```text
1. Write v2 in an isolated namespace / staging area.
2. Reconcile all groups, input ranges, checksums, and rule versions.
3. Commit a manifest with deterministic v2 contents.
4. Switch the CURRENT pointer from v1 to v2 atomically.
5. Readers pin one manifest version for an entire logical read.
```

**Atomic visibility** exists only when the underlying storage and `CURRENT` swap protocol truly support atomic/compare-and-swap operations as designed. Never assume a sequence of file writes, folder copies, or renames across different storage layers is atomic.

### Publication States to Keep Distinct

| State | Meaning | Safe to Report "Ready"? |
|---|---|---|
| `CREATED` | New job, no output yet | No |
| `RUNNING` | Workers processing; some partials may exist | No |
| `STAGED` | Output written to unpublished space | No |
| `VALIDATED` | Completeness, checksums, and business rules checked | Not yet, if unpublished |
| `PUBLISHED` | Pointer/transaction made one complete version visible | Yes, within this version's scope |
| `SUPERSEDED` | Another version replaced current | Still usable for audit/rollback |
| `FAILED/ABORTED` | Ineligible for publication | No |

Do not set `jobStatus=SUCCESS` the instant all workers return `Future.get()`; the sink may still have flushing, committing, publishing, or verification pending.

## 14. Batch: Staging, Manifests, and Version Pointer Swaps

For a batch job reading a pinned snapshot, work splits into `C1…Cn` with worker-produced partials:

```mermaid
flowchart LR
    S[(Immutable input snapshot)] --> Q["Chunk manifest"]
    Q --> A["Task / attempt A"]
    Q --> B["Task / attempt B"]
    A --> T[(Staging partials)]
    B --> T
    T --> V["Pick chunk winners + reconcile"]
    V --> M["Write immutable report manifest"]
    M --> P{"Atomic publish CURRENT"}
    P --> O[(Reader: complete report version)]
```

### Identifying Partials for Accurate Recovery

A partial can be named:

```text
reportVersion / jobId / inputSnapshotId /
  chunkId / attemptId / outputPartId
```

With accompanying metadata:

```text
chunkRange, schemaVersion, ruleVersion, configDigest
recordsRead, recordsAccepted, recordsRejected
recordsPaid, recordsFiltered, sumByGroup, countByGroup
fileChecksum, fileBytes, createdAt
```

**Do not treat an attempt's filename as proof of a unique contribution.** Attempt A may write a file cleanly yet crash before reporting to the coordinator; attempt B recomputes the same chunk and also writes a file. Only **one** valid attempt enters the manifest for a given chunk.

### Sample Version Manifest

```json
{
  "reportVersion": "payments-2026-11-29-v2",
  "sourceSnapshotId": "payments-snapshot-20261129",
  "ruleVersion": "revenue-rules/3.2.0",
  "configDigest": "sha256:example-config-digest",
  "expectedChunks": 3,
  "acceptedChunks": 3,
  "inputRecords": 100000,
  "validRecords": 99800,
  "rejectedRecords": 200,
  "paidRecords": 98000,
  "groupCountTotal": 98000,
  "status": "VALIDATED",
  "parts": [
    {
      "chunkId": "C-001",
      "attemptId": "attempt-2",
      "objectVersion": "part-001-gen-5",
      "checksum": "sha256:example-part-001"
    },
    {
      "chunkId": "C-002",
      "attemptId": "attempt-1",
      "objectVersion": "part-002-gen-8",
      "checksum": "sha256:example-part-002"
    },
    {
      "chunkId": "C-003",
      "attemptId": "attempt-3",
      "objectVersion": "part-003-gen-2",
      "checksum": "sha256:example-part-003"
    }
  ]
}
```

Checksums and versions in this example are **illustrative values**, not real digests. Production computes real SHA-256 over canonicalized bytes, stores immutable reference sources, and verifies file durability before publishing.

### Why Pin Input and Rule Versions?

If one worker runs rule `3.1` and another runs `3.2`, even with all three chunks present, the report lacks unified semantics. The manifest should assert that partials share the **same source snapshot, schema, config, reference snapshot, and rule version** as required. If partitioned migrations allow mixed versions, establish an explicit transition contract and mark boundaries clearly.

### Rules for Readers

Readers read `CURRENT` **once**, obtain the exact `reportVersion` and manifest, and read only the objects listed in that manifest. If `CURRENT` changes mid-read, the reader stays on its initial version to avoid mixing groups from two releases.

Never let readers scan the entire `staging/` directory and guess the newest files by timestamp: they may pick losing attempts, incomplete files, or objects from failed jobs.

## 15. Retries and Speculative Execution in Batch: One Chunk, One Effect

Consider chunk `C-07` containing 1,000 valid payments. Due to a slow node, the coordinator launches a speculative attempt:

```text
C-07 / attempt-A → partial sum=20000, count=1000
C-07 / attempt-B → partial sum=20000, count=1000

Attempts executed = 2
Logical chunk accepted = 1
Effect in final report = (20000,1000), not (40000,2000)
```

A safe protocol:

1. Each attempt writes **separate** files, never mutating published totals directly.
2. Checksums and record coverage of the attempt are verified.
3. The coordinator selects **one winner per chunk** consistently, preventing two coordinators from picking two winners.
4. Only manifest-selected partials are merged.
5. Once all chunks arrive, run reconciliation and publish one report version.
6. Delete orphan staging per retention once guaranteed no readers or jobs need those objects.

### When Two Attempts Produce Different Results

If for the same `chunkId`, `inputSnapshotId`, and `ruleVersion`, attempt A returns `sum=20000` while B returns `sum=21000`, **do not blindly pick the faster attempt**. This signals non-determinism, snapshot drift, mutating reference data, or an aggregation bug. Fail validation or reconciliation and investigate.

**Having idempotency does not authorize publishing wrong numbers.** Idempotency prevents duplicating the same effect; it does not make a buggy computation accurate.

## 16. Streaming Checkpoints: Coordinating Offsets, Operator State, and Sinks

In continuous streaming, there is no "finished reading the entire source" moment. Engines typically checkpoint a **consistent cut** of:

- Source positions per partition.
- Operator state such as `groupBy`, dedup, join caches, and window state.
- Timers, event-time watermarks, and replay metadata.
- Sink state: uncommitted transactions, committed checkpoint IDs, or idempotency-guarded outputs.

```mermaid
sequenceDiagram
    participant S as Source
    participant E as Processing engine
    participant K as Checkpoint-aware sink
    participant C as Checkpoint coordinator
    S->>E: Events before barrier N
    C->>E: Begin checkpoint N
    E->>E: Snapshot state + source positions
    E->>K: Prepare output for checkpoint N
    K-->>C: Prepared N
    E-->>C: Snapshot persisted N
    C->>K: Commit N per supported protocol
    K-->>C: Commit confirmed N
    Note over S,K: Recovery must handle lost commit responses
```

This is a **conceptual model**, not a fixed API sequence across every engine. Some engines snapshot offsets before the sink's final commit because the sink is **prepared/transactionally coordinated**. That is completely different from independently ACKing before sending output.

### Two-Phase Protocols and Capability Boundaries

With a checkpoint-capable transactional sink:

1. Records belonging to the checkpoint enter an **uncommitted/invisible transaction or epoch** or protocol-defined staging.
2. The sink **prepares** and confirms readiness to commit while the checkpoint of processing state and source positions persists durably.
3. The coordinator records checkpoint N as complete and directs the sink to **commit N**.
4. If the coordinator crashes after checkpointing N yet before sink commit finishes, recovery resumes from N and uses the sink's commit/recovery protocol to commit N cleanly without dropping or re-running uncommitted transactions.

**Limits to keep clear:**

- Checkpoint barriers do not automatically coordinate external HTTP/SMTP calls inside `map()`.
- If consumers read at `read_uncommitted` isolation, they can still see prepared data before commit.
- If a sink lacks prepare/commit and is only idempotent, **do not promise transactional rollback**—use idempotent replay + monotonic versions.

## 17. Concurrent Processing Within a Partition: Do Not Advance Offsets Past Gaps

Suppose a worker pulls offsets 40, 41, 42 from partition P0 and runs them on an executor pool:

```text
offset 40: sink COMMIT succeeded
offset 41: still calling enrichment API / retrying
offset 42: sink COMMIT succeeded
```

If a naive callback stores `lastAck = max(lastAck, completedOffset)`:

```text
complete(40) → lastAck = 40
complete(42) → lastAck = 42  ← WRONG! 41 is not yet safe.
```

If the process crashes before offset 41 finishes, recovery resumes at 43 and **permanently loses offset 41**.

Safe rule: **commit progress only up to the contiguous completed prefix**:

```text
nextExpected = 40
complete(40) → advance to 41
complete(42) → record 42 done; nextExpected stays 41
complete(41) → advance to 42 then 43 (since 42 is already safe)

Checkpoint nextOffset:
  after 40 → 41
  after 42 → 41
  after 41 → 43
```

### A Bounded Coordination Structure

```java
// Algorithmic sketch; not a complete class.
long nextExpected = 40L;
Set<Long> safeCompleted = new HashSet<>();

// When sink COMMIT succeeds for offset k:
safeCompleted.add(k);
while (safeCompleted.remove(nextExpected)) {
    nextExpected++;
}
// Checkpoint nextExpected only after an appropriate durable mechanism
// records completed ranges and/or the coordination protocol confirms.
```

Real code needs `import java.util.Set`, `java.util.HashSet`, or an equivalent structure. In-RAM `safeCompleted` is **not durable state**, so after a crash offsets that finished without being checkpointed may replay; the sink must support idempotency.

### Bounding the Completion Buffer's Memory

If offset 41 stalls for 10 minutes while 10,000 later offsets complete, `safeCompleted` and reorder buffers can balloon. Enforce:

- Max in-flight tasks/bytes per partition.
- Per-task timeouts and classified retry budgets.
- Backpressure on the source when contiguous progress stalls.
- Policies for poison events, durable quarantine, and contract-aligned ACKs.
- Recording true source offsets—never using callback or `Future` completion order as business order.

### Multiple Partitions

Each partition maintains independent progress: `P0: nextOffset=50` does not prove `P1` reached 50. A multi-partition checkpoint is a **consistent set of positions/state**, never a single cluster-wide maximum integer.

## 18. CDC: Checkpointing the Right Position Still Fails If State Updates Wrongly

A CDC source emits changes for `paymentId=p-01`:

| Revision | Type | customerId | amountUsd | Contribution If Current State |
|---:|---|---|---:|---|
| 1 | UPSERT | c-01 | 100.00 | c-01 = (100,1) |
| 2 | UPSERT | c-01 | 120.00 | c-01 = (120,1) |
| 3 | UPSERT | c-02 | 120.00 | c-02 = (120,1), c-01 = (0,0) |
| 4 | DELETE | — | — | Zero remaining contribution |

To handle revision 2, do not run `SUM += 120`: **retract the old 100 contribution and add the new 120**, storing `latestRevision=2`. When revision 3 changes groups, move both amount and count from c-01 to c-02. On DELETE, retract the active contribution.

### What Must Commit Atomically?

With a transaction-capable state store/sink, ideally inside one commit boundary:

```text
read current(paymentId,revision,groupKey,amount)
validate incoming revision/sequence
retract old contribution (if any)
add new contribution (if still active)
update payment state + latest revision
mark change/event id as applied
advance safe source progress (if in same transaction scope)
COMMIT
```

If some steps commit while others fail, group totals drift. If source and sink do not share a transaction, use compatible checkpoint/state restoration and idempotent changelogs.

### Out-of-Order Revisions

If revision 3 arrives before revision 2, callbacks for revision 2 must **never overwrite the newer state**. Preserve per-key ordering or enforce version checks, handle gaps, and resnapshot per the CDC contract. Advancing source offsets past unapplied revisions without durable handoff risks lost updates.

**Counting processed messages does not replace final business state.** Four revisions may have been ACKed, yet the final payment was DELETEd so active payment count is 0.

## 19. Event Time, Watermarks, and Window Publication

In streaming, time-based outputs typically rely on `eventTime`, not worker completion time or sink commit time.

For example, a payment has `eventTime=10:04`, belonging to the 5-minute tumbling window `[10:00,10:05)`. The enrichment API responds at 10:08; the sink publishes an initial summary at 10:09.

**Questions to settle:**

1. May we wait for all in-flight enrichments before finalizing the window?
2. Until when do watermarks and allowed lateness allow a 10:04 event to update the window?
3. Is output an **append-only final result**, a **window-key/version upsert**, or a **changelog/retraction**?
4. If the event replays after publish, does the sink recognize **`eventId` already contributed to the window**?
5. When window state expires per TTL, can the source still replay that event?

### Watermarks Are Neither Source ACKs Nor Sink Commits

- **Watermark:** event-time progress signal per engine semantics.
- **Source offset/checkpoint:** position and state for recovery.
- **Sink commit:** output state actually taking effect.
- **Publication version:** result version visible to consumers.

Advancing a watermark does not mean corresponding outputs are durable at the sink. A sink commit does not mean a record satisfied allowed-lateness window closing. Coordinate all these progressions explicitly.

### Windows Emitting Multiple Versions

Example:

```text
(customerId=c-01, windowStart=10:00, windowEnd=10:05)

version=1 → absolute sum=100.00, count=1
version=2 → absolute sum=120.00, count=2  [late addition]
```

If the consumer receives version 2 then version 1, it must not overwrite with the stale result. Use version-conditional upserts or ordered changelogs; never sum both snapshots as two independent deltas.

Once allowed lateness expires and policy forbids updates, route late events to side output, quarantine, or traceable backfill—never bump them into window 10:05–10:10 merely because processing finished at 10:08.

## 20. Rescaling, Failover, and Write Fencing

In a distributed cluster, partition ownership can move from worker A to worker B. A loses contact with the coordinator yet **has not actually died**; A may still send late sink writes.

```text
partition P7:
  owner A, routingEpoch=17
  failover → owner B, routingEpoch=18

Sink accepts valid writes for epoch=18;
sink rejects stale attempts from epoch=17 after handoff.
```

**Fencing tokens/epochs** stop old owners from continuing to publish after ownership transfers. This differs from:

- **Idempotency keys:** prevent the same event/partial from applying twice.
- **Revision ordering:** prevent older revisions from overwriting newer ones.
- **Transactions:** keep a group of changes atomic at one commit boundary.

A stateful pipeline may need **all four**.

### Checkpoint and Partial Versions

A result key can carry:

```text
(jobId, reportVersion, stageId, partitionId,
 checkpointId, taskId, attemptId, routingEpoch)
```

Only coordinator-recognized attempts for a given checkpoint/reportVersion may publish. If the sink ignores epochs and lets any worker execute `UPDATE total = total + delta`, a late attempt can double results after failover.

### Old Checkpoints and Backfills

Restoring a job from an old checkpoint does not authorize overwriting an already-published `v2` report. Require a **publication epoch/version** or new write authority. When backfilling the same day, output `reportVersion=v3` with a manifest, compare, and flip `CURRENT`—rather than adding deltas back onto v2.

## 21. Writing to Two Sinks: Outbox, Inbox, and Limits of Dual Writes

A job may both persist revenue to a database and emit a `RevenueUpdated` event to a broker. Those two actions typically do not share one transaction:

```text
DB commit succeeds → crash → broker never received event
broker publish succeeds → crash → DB never committed
```

### Transactional Outbox

One way to shrink the gap:

```mermaid
flowchart TD
    I[(Input event)] --> T["Database A transaction"]
    T --> B["Update business state"]
    T --> O["Insert outbox record"]
    B --> C["COMMIT atomically"]
    O --> C
    C --> PUB["Outbox publisher / CDC"]
    PUB --> K[(Broker)]
    K --> IN["Consumer with inbox/idempotent effect"]
    IN --> DB[(Database B)]
```

- Business effect and emission intent **commit together** in DB A.
- Publisher reads outbox and retries until the broker accepts; due to lost ACKs, an event may be published **multiple times**.
- Consumer B uses an inbox or idempotency key to apply only one effect in DB B.
- Job A ACKs source progress only once business state and outbox have committed per policy.

Outbox prevents losing **emission intent**, yet does not prove **exactly-once physical delivery**. Each sink keeps its own commit boundary; when multi-sink instantaneous consistency is needed, evaluate true distributed transaction support or accept eventual consistency with reconciliation.

### Out-of-Protocol Side Effects

HTTP payment calls, emails, or shipping orders may be re-invoked after a crash. If the receiver lacks idempotency support, guaranteeing a single effect may be **impossible** as stated. Document the limits, supply provider idempotency keys where offered, query real state, and build compensation/reconciliation.

## 22. Timeouts, Retries, and Backpressure Around Commit Points

When a sink slows down or times out, a coordinator can hold many in-flight requests. Distinguish:

| Situation | What Can Be Inferred? | Action |
|---|---|---|
| Sink returns non-retryable validation error | Effect rejected per contract | Quarantine/fail; never ACK as success |
| Timeout before request sent | Likely no effect yet | Retry within deadline if safe |
| Timeout after request sent | **Uncertain** whether effect committed | Retry with same key, query status, or recover transaction |
| `429`/`503` | Dependency throttling/degraded | Backoff + jitter + retry budget, rate limit |
| Checkpoint commit error | No proof of safe progress | Halt/recover per protocol; never skip offsets |
| Source ACK fails after sink commit | Effect may already be safe | Allow replay; sink must be idempotent |
| Outbox publish response lost | Broker may have received it | Retry with same event ID and downstream dedup |

### Do Not Hold Unbounded Queues Waiting on Uncommitted Outputs

Suppose the source emits 5,000 events/s while the sink commits 3,000 events/s. Without backpressure, backlog grows by roughly:

\[
5000-3000=2000\ \text{events/s}.
\]

After 30 seconds, roughly 60,000 pending events accumulate. Bound `maxInFlight`, queue bytes, open transactions, rates, timeouts, and partial/reorder buffer memory; slow source reads or leave ownership in a durable queue.

**Never ACK early to "clear the backlog"** while work sits only in RAM queues. If the process dies, data vanishes without source redelivery.

### Retries Also Need Idempotency and Budgets

If a sink write succeeds yet the response times out, every retry must carry the **same business ID/payload/version**—never mint a new event ID. Enforce retry deadlines and rate limits to avoid retry storms slowing the sink further. On chunk retries, attempts get distinct IDs while logical chunk ID and input snapshot stay fixed.

## 23. Metrics and Audit Trails: Making Both Effects and Progress Visible

| Metric | Meaning |
|---|---|
| `sourceReadRecords` | Records received/read |
| `sourceLastAck / nextOffset` | Acknowledged progress per partition |
| `sourceLag` | Unprocessed source lag |
| `handlerAttempts` | Logic executions, including replays |
| `sinkWriteAttempts` | Write requests dispatched |
| `sinkCommittedEffects` | New logical business contributions committed |
| `sinkDuplicateEffectsSkipped` | Replays that did not alter state |
| `sinkCommitUncertain` | Requests with unknown commit outcome |
| `safeCompletedPendingGap` | Finished offsets waiting behind a gap |
| `checkpointSuccess/Failure` | State/progress snapshot health |
| `checkpointDuration/Bytes` | Cost of persisting state |
| `stagedParts / validatedChunks` | Pre-publication batch progress |
| `reportPublishedVersion` | Currently visible version |
| `manifestMismatchCount` | Missing/duplicate partials or bad checksums |
| `reconciliationMismatchCount` | `SUM/COUNT` or record coverage mismatches |
| `outboxBacklog / inboxDuplicates` | Cross-system messaging health |
| `lastSuccessfulPublishAt` | Last time a complete output published |

**Attempt metrics differ from effective contribution metrics.** Repeated retries raise `handlerAttempts`, yet business `SUM/COUNT` must never climb with retries.

### Audit Record for One Publication

A publication record should reference:

```text
reportVersion, sourceSnapshotId, ruleVersion, schemaVersion
jobId, checkpointId or chunkManifestId
inputRecords, acceptedRecords, rejectedRecords, paidRecords
effectiveEventCount, groupCountTotal, amountChecksum
sinkCommitId, publishedAt, publisherEpoch
validationStatus, validationPolicyVersion
```

Keep enough context to verify: **"Which source did the report readers see come from, under which rules, was completeness checked, and what progress was acknowledged?"**

Never use `paymentId` or customer PII as high-cardinality time-series labels. Keep detailed IDs in access-controlled logs/audit stores; keep metrics on low-cardinality dimensions like stage, sink type, job group, and outcome.

## 24. Test Matrix for Coordinating Output and Progress

| Case | How to Trigger | PASS Criterion |
|---|---|---|
| Empty input | Zero events | No phantom effects; progress advances per policy |
| Single event, no errors | Sink commit then ACK | Single effect, accurate checkpoint |
| Crash before sink write | Inject fault after compute | Source redelivers, event still effective once |
| Crash after sink commit, before ACK | Inject fault like Java Section 9 | Replay does not double-count |
| ACK before sink write | Intentionally invert order | Test demonstrates loss risk; never deploy |
| Sink timeout after commit | Cut connection during response | Status query or same-key retry safe; no new ID |
| Two deliveries of same eventId | Two concurrent workers | Unique constraint/transaction picks one effect |
| Duplicate eventId with differing payload | Alter amount or wrong rule version | `ID_CONFLICT`, never silently ignored |
| Offsets 40 and 42 done, 41 pending | Out-of-order future completion | Checkpoint stays `nextOffset=41`, never jumps to 43 |
| Offset 41 finishes later | Clear gap 41 | Advances from 41 to 43 |
| Two source partitions | P0 fast, P1 slow | Separate progress, no global max |
| Missing batch partial | Worker crashes before staging | Never publish reportVersion missing a chunk |
| Two speculative attempts for one chunk | Both A and B write files | Only one winner takes effect |
| Manifest checksum mismatch | Corrupt byte in staging file | Do not publish |
| Publish pointer response lost | `CURRENT` may have switched | Query version/etag, conditional retry |
| Reader reading old version | `CURRENT` switches to v2 | Reader finishes on one consistent version |
| Mixed rule versions | Tasks use different configs | Validation fails or explicit migration policy |
| Report v2 arrives before v1 | Out-of-order output upserts | v1 does not overwrite v2 |
| Checkpoint fails after sink prepare | Engine aborts/recovers | No orphaned visible output |
| Failover while stale owner still runs | Epoch moves 17 -> 18 | Sink fences owner epoch 17 |
| CDC rev 3 before rev 2 | Out-of-order completion | State does not regress version |
| CDC DELETE | Withdraw active payment | `COUNT`/`SUM` reflects deletion |
| Late event after window publish | Old EventTime | Correction/side-output per policy |
| Outbox publisher retries | Broker receives two deliveries | Consumer inbox applies one effect |
| DLQ publish fails | Data error before ACK | Invalid record not lost |
| Bounded queue full | Slow downstream | Backpressure; never ACK RAM-only queue |
| Crash after full staging, before publish | Read staging manifest | Resume/reconcile; no half-report |
| Rerun same source snapshot | Replay whole batch | Same output version or controlled new version |

### Fault Injection Must Hit Exact Boundaries

Intentionally inject failures **before and after each milestone**, not just throwing at the top of a method:

```text
read → compute → stage → sink prepare → sink commit → publish
                                         ↓
                                     source ACK
```

At each point, recover and compare **durable** state: source progress, processed-event ledger, aggregates, outbox, manifest, and the version readers actually see.

### Property / Metamorphic Testing

Over an immutable snapshot:

```text
baseline = aggregate(uniqueEligibleSourceEvents)

for each replay pattern, worker count, and crash location:
    executeWithRecovery(...)
    assert effectiveAggregate == baseline
    assert publishedReport is complete or explicitly not published
    assert nextOffset never skips uncommitted work
```

This is **test pseudocode**—do not validate two code paths by sharing the same buggy helper. Use an independent oracle or hand-calculated baseline; compare per group and source coverage, not just global totals.

## 25. Design Procedure for Safe Output Publication Pipelines

1. **Pin source units:** immutable events, current payments, CDC changes, file chunks, or windows? Define stable IDs and source locators.
2. **Pin output semantics:** append-only deltas, absolute snapshots, upserts, changelogs/retractions, or versioned final reports.
3. **Draw commit boundaries:** where does source ACK happen, where does durable state live, which sink commits, which version becomes visible, and is there a shared protocol?
4. **Enumerate failure windows:** crashes before/after stage/write/commit/ACK, lost commit responses, speculative tasks, coordinator failovers.
5. **Choose guarantee mechanisms:** shared transaction where possible; otherwise idempotent sink + replay, checkpoint-aware sink, or staged manifest.
6. **Design versions/identities:** `eventId`, `chunkId`, `attemptId`, `reportVersion`, `checkpointId`, and ownership epochs with clear scopes.
7. **Protect contiguous progress:** across workers/partitions, checkpoint only safely completed prefixes and bound gap buffers.
8. **Protect output visibility:** staging, checksums, all chunks, validation, then atomic publish or transaction commit; readers never view partials.
9. **Handle updates:** CDC versions, before/after state, group retractions/additions, event-time windows, late events, state TTL.
10. **Set error policies:** timeouts, retry budgets, backpressure, quarantine, and recovery paths; never ACK merely for RAM enqueuing.
11. **Reconcile across layers:** read/accepted/rejected/paid, ledger effective IDs, per-key `SUM/COUNT`, commit manifests, and source progress.
12. **Test real recovery:** inject crashes right after sink commit before ACK, lost commit responses, rollbacks, rescales, checkpoint failures, and mid-read version switches.

### Pre-Operations Checklist

| Question | Verifiable Answer |
|---|---|
| If a worker dies right after sink write, does the source replay? | Recovery path via idempotency or transaction exists |
| What if source ACKed yet output never committed? | Forbidden by protocol, or durable handoff exists |
| What if two attempts write the same partial? | One winner per chunk and proper fencing |
| What if the report has only 99/100 chunks? | Never marked `PUBLISHED` as complete |
| What if sink times out after commit? | No new contribution created under a different key |
| What if a higher Kafka offset finishes with a gap below it? | Checkpoint only contiguous safe prefix |
| What if a CDC revision changes group/window? | Consistent retract/add and version/checkpoint |
| What if a client reads during a report version switch? | Snapshot manifest prevents mixing versions |
| What if source and sink span two systems without a shared transaction? | Guarantees and limits are explicitly documented |
| What if replay happens days later? | Markers/manifests/versions cover the replay horizon |

## 26. Exercises

**Exercise 1 — Two dangerous orders.** Draw timelines for a `+100` payment under `ACK -> sink write` and `sink write -> ACK`. Inject a crash between steps, noting the loss case and double-count case. Propose solutions if the sink is a transactional DB vs. an HTTP API with only an idempotency key.

**Exercise 2 — Run Java 17.** Run `PublicationAndProgressExample`. Change the first run's `crashAfterSinkAtOffset` from 1 to 0, 2, and 4. Compute `handlerAttempts`, `effective`, `duplicateAttempts`, and `lastAck` after both passes; verify output still matches the Stream oracle.

**Exercise 3 — Break idempotency intentionally.** Remove the `applied` check from `InMemoryLedger` so every `apply` adds money. Run crash/replay, explain why `SUM/COUNT` breaks, then describe how unique constraints + transactions restore correctness across real JVM restarts.

**Exercise 4 — Concurrent offsets.** A partition has offsets 20, 21, 22, 23, 24. Tasks 20, 22, 24 committed to the sink; 21 and 23 remain pending. Determine safe `nextOffset`. Once 21 finishes, what is `nextOffset`? Once 23 finishes?

**Exercise 5 — Batch manifest.** A job has 10 chunks, and chunk 7 runs two attempts. Design `(jobId,reportVersion,chunkId,attemptId)`, a manifest with strictly one winner per chunk, checksums, and `CURRENT` switching so users never see 9/10 chunks as a full report.

**Exercise 6 — Single-DB transaction.** Using `processed_events`, `customer_totals`, and `source_progress`, describe how to atomically claim the event, increment totals, and advance `nextOffset`. If the DB commits then the consumer crashes before broker ACK, how does redelivery behave? What if payload changes under the same eventId?

**Exercise 7 — Streaming checkpoint.** An engine prepares output in transaction N, yet checkpoint N fails. Explain whether output N becomes visible, which checkpoint the source recovers from, and why direct HTTP side effects outside the transaction risk double effects.

**Exercise 8 — CDC and corrections.** Payment `p-01` goes through revision 1 `(c-01,100)`, revision 2 `(c-01,120)`, revision 3 `(c-02,120)`, revision 4 `DELETE`. Compute group state/counts after each revision; explain which changes must commit alongside source/version progress.

**Exercise 9 — Multi-version window.** Window `[10:00,10:05)` already published `sum=100`. A late event updates the total to 120. Design `(windowKey,version,absoluteSum,absoluteCount)`, sink updates, and protection against late-arriving stale versions overwriting newer ones.

**Exercise 10 — Backpressure and ACK.** Source produces 5,000 events/s, sink commits 3,000 events/s. Compute backlog growth after 30 seconds if unbounded. Propose bounded queues, max in-flight, retry budgets, and conditions for ACKing when events sit only in RAM.

**Exercise 11 — Outbox/inbox.** A job must write revenue to DB A and emit `RevenueUpdated` via a broker to update DB B. Diagram crash scenarios under naive dual writes, then design outbox/inbox with `eventId` and source progress, stating which system gets exactly-once effects within which scope.

**Exercise 12 — End-to-end verification.** A batch reads 10,000 records: 200 validation errors, 300 post-validation duplicates, 1,000 `PENDING`, the rest `PAID`. Compute valid effective records per stage, write the `sum(groupCount)` equation, and design the report manifest and test proving chunk replay never doubles revenue.

**Exercise 13 — Failover fencing.** Worker A holds `routingEpoch=41`, worker B receives `42`, yet A sends stale output afterward. Design the sink condition rejecting stale epochs, distinguishing fencing from idempotency keys and checkpoints.

**Exercise 14 — Version audit.** Report `v1` published under rule 3.1; backfill `v2` uses rule 3.2. Design source snapshots, checksums, config/reference snapshots, manifests, `CURRENT` pointer, and rollback rules so readers never mix v1/v2.

### Key Takeaways

**Coordinating result writes with processing progress means designing effect boundaries and recoverability—not merely calling `write()` and updating an offset variable.** ACKing too early loses data; committing the sink before ACK risks replays and double counting without idempotency. In `DATA_PROCESSING`, choose a protocol matching source–state–sink capabilities, advance progress only past safe work, retain one winner per partial, publish complete report versions, and reconcile `SUM/COUNT` by key. A pipeline publishes successfully only when readers see **the verified version**, and retries, crashes, or rescales neither drop nor duplicate contributions.
