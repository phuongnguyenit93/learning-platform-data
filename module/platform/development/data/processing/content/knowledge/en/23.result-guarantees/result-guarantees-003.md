# At-Least-Once Guarantees (at-least-once)

> **Chapter:** Result Guarantees  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation combined with Java Collections and Stream API. Distinguishing batch, streaming, and distributed processing; managing state, time windows, backpressure, retries, errors, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **at-least-once** accurately across **delivery, state processing, and sink effects**, distinguishing it from **at-most-once** and **exactly-once**.
2. Explain why **acknowledging offsets/ACKs only after processing** prevents skipping messages on consumer failure while potentially causing **redelivery and duplicate application**.
3. Analyze **crash windows**: before processing, after state updates, after sink commit, before ACK, and incompatible checkpoint timing.
4. Design **idempotent effects** using event IDs, business revisions, unique constraints, upserts, transactions, output change IDs, or transactional outboxes instead of relying purely on delivery counts.
5. Write a **Java 17** example that intentionally crashes a consumer **after sink write but before ACK**, recovers from the old offset, and compares a plain append sink against an idempotent sink.
6. Handle **batch/micro-batch, stateful aggregation, joins, dedup, event-time windows, and corrections**, preserving state across chunk/partition/worker boundaries.
7. Design **retries, backoff, poison events, DLQ/quarantine, dedup TTL, backpressure, checkpoints, and rebalancing** so business data is never lost on errors.
8. Establish metrics, invariants, crash/replay tests, and reconciliation across **counts, sums, source offsets, event IDs, and output revisions**.

## 2. Problem: A Payment Event Is Redelivered

A DATA_PROCESSING pipeline reads payment events from a **replayable source log**. For each valid event, the pipeline must:

- Validate schema, account ID, VND units, and event time.
- Include only **CAPTURED** events in collected-revenue KPIs; **FAILED** events contribute no revenue.
- Deduplicate by the appropriate business identifier—in this example, the **eventId** of confirmed CAPTURED events.
- Group by **(accountId, UTC minute from occurredAt)**.
- Persist state/results, then acknowledge source read progress.
- Compute accurate revenue even when a consumer crashes and restarts.

Suppose the source has **six records in a single partition**, offsets 0 to 5:

| Offset | eventId | accountId | Kind | occurredAt (UTC) | amountVnd |
| ---: | --- | --- | --- | --- | ---: |
| 0 | E01 | A | CAPTURED | 10:00:05 | 100000 |
| 1 | E02 | A | CAPTURED | 10:00:45 | 50000 |
| 2 | E03 | B | CAPTURED | 10:00:50 | 70000 |
| 3 | E04 | A | FAILED | 10:01:05 | 30000 |
| 4 | E05 | B | CAPTURED | 10:01:20 | 20000 |
| 5 | E06 | A | CAPTURED | 10:01:35 | 30000 |

All timestamps fall on **2026-11-29 UTC**. This dataset has **no business corrections or refunds**. Each eventId represents one distinct source event; eventId E03 may be **redelivered on failure** rather than becoming a second transaction.

Correct business result when processing the full source with one **effect** per event:

| GroupKey | CAPTURED count | sumVnd |
| --- | ---: | ---: |
| A / 10:00 UTC | 2 | 150000 |
| A / 10:01 UTC | 1 | 30000 |
| B / 10:00 UTC | 1 | 70000 |
| B / 10:01 UTC | 1 | 20000 |
| **Total** | **5** | **270000** |

Invariants:

\[
6\ \text{source records}=5\ \text{CAPTURED}+1\ \text{FAILED}.
\]

\[
100000+50000+70000+20000+30000
=270000\ \text{VND}.
\]

**Failure scenario:** the consumer applies E03 (+70000) to the sink, then dies **before acknowledging offset 2**. Upon restart, the source may **redeliver E03**.

- If the sink merely **appends and SUMs** without recognizing that E03 was already applied, the KPI can become **340000 VND**.
- If the sink enforces **a single business effect for E03** despite reprocessing, the total stays **270000 VND**.
- Both consumers may be complying with the source's **at-least-once delivery**; the difference lies in **the idempotency of applying effects**.

This is the central point: **"at-least-once" refers to not missing a processing opportunity across retries; it does not promise a single execution or a single sink effect.**

## 3. Defining At-Least-Once with Proper Scope

### 3.1. Basic Meaning

Within a source whose **data is durably retained and still within retention**, an at-least-once mechanism tries to ensure every message within the admitted scope is delivered/processed **once or more** until successfully acknowledged under the contract.

Upon recoverable failures, the mechanism typically:

1. Does not mark a message complete until required scope work finishes.
2. If the consumer stops before ACK/checkpoint, the source retains the right to **redeliver** the message.
3. When the consumer resumes, it reads from the **unacknowledged** position.
4. Because it cannot be sure whether external side effects already occurred, an event may be processed **twice**.

At-least-once does **not** mean data always succeeds unconditionally: sources can lose data due to retention expiry, non-durable config, missing consumers, permanent data errors, retry limits, or SLA violations. You must state **assumptions about source durability, recoverability, ACK scope, and error policies**.

### 3.2. Delivering At Least Once Differs from Exactly-Once Effects

This can be separated into three layers:

| Guarantee Layer | Question | What At-Least-Once Provides |
| --- | --- | --- |
| **Delivery** | How many times might the consumer receive E03? | At least once, possibly multiple times |
| **Processing/state** | How many times might transform or state update run? | May re-run after restart |
| **External effect** | How many times was the database/HTTP/sink mutated? | May be applied repeatedly without dedicated protection |

Never write "the pipeline is at-least-once, so payments are definitely added once." At-least-once delivery typically demands **idempotency/dedup at the effect layer** when business rules allow only one contribution.

### 3.3. Comparing the Three Common Guarantees

| Model | Failure Between Compute and ACK | Main Risk | Additional Requirement |
| --- | --- | --- | --- |
| **At-most-once** | Progress may be confirmed before processing finishes | **Lost** events/effects | Suitable only where loss is acceptable |
| **At-least-once** | Un-ACKed → source may redeliver | **Duplicate** executions/effects | Idempotency/retries/state |
| **Exactly-once effect** | Replay still yields one logical effect | Needs transaction/checkpoint/sink coordination | Clear scope and proven protocol |

Exactly-once processing inside **one engine** does not imply exactly-once in **an external database, file, or HTTP API**. Architectures exist that achieve single-effect contracts via transactional sinks, idempotency keys, versioned upserts, or atomic state/offset processing; you must evaluate **the entire pipeline**.

### 3.4. Do Not Confuse "Event" with "Delivery"

- **Event**: an identified business occurrence, e.g., E03 representing B's payment.
- **Delivery attempt**: one transfer of the event from source to worker. The same E03 can have two attempts.
- **Processing attempt**: one execution of the business handler.
- **Effect**: a change observed by consumer/sink, e.g., inserting a table row or incrementing revenue.
- **ACK/commit progress**: a marker indicating the consumer allows the source to treat a range as processed, requiring no normal redelivery.

One event can have **2 deliveries, 2 handler executions, yet only 1 accepted effect**, if the sink enforces idempotency properly.

## 4. ACK, Offset, Checkpoint, and Operation Ordering

### 4.1. Acknowledging Before Processing: Risk of Loss

A dangerous sequence when business rules forbid loss:

~~~text
Receive E03 at offset 2
ACK/commit offset 2
Consumer crashes
E03 not yet written to sink
Restart starts after offset 2
=> E03 may not be redelivered: LOST contribution.
~~~

This is why **ACK before durable effects** is generally unsuitable for at-least-once pipelines requiring successful processing before marking completion.

### 4.2. Acknowledging After Processing: Risk of Redelivery

~~~text
Receive E03 at offset 2
Write E03 to sink successfully
Consumer crashes before ACK/commit offset 2
Restart from offset 2
Receive E03 again
=> At-least-once prevents skipping E03,
   but the sink must prevent E03 from applying a second effect.
~~~

The **ACK after sink commit** rule usually closes the early-ACK loss window. Yet it **does not close** the duplicate window when the sink commits while the ACK goes unrecorded.

### 4.3. Crash Window Table

| Failure Point | State Already Reached | Restart Behavior | Risk Without Protection |
| --- | --- | --- | --- |
| Before receive | Event not at consumer | Source continues delivering | Usually no effect |
| Received, not yet applied | Event created no effect | Redeliver from old position | Needs retry until eligible |
| After in-memory compute, before sink | Temporary state may be lost | Recompute | Loss if source checkpoint moved ahead |
| After sink write, before ACK | Sink holds effect | Event may be redelivered | **Double apply** |
| After ACK while sink uncommitted | Source progress ahead of effect | Event may not be redelivered | **Lost apply** |
| After sink commit and ACK | Event completed within scope | Normally not redelivered | Still handle unexpected replay and restore/versions |
| Between independent sinks | One sink done, another not | Partial or full pipeline retry | One side duplicated, another missing |

This table describes a **simplified model**, not the guarantee of every broker/engine. Systems supporting transactions or offset-in-transaction coordinate boundaries differently; verify the specific contract.

### 4.4. Offset Is a Per-Partition Position

For a partitioned source like Kafka:

- Offsets are meaningful **within a single partition**, not as global system sequence numbers.
- With multiple in-flight records/partitions, you must not commit past **an incomplete processing gap** in the same partition.
- APIs differ on offset conventions: for example, committed position may mean **the next offset to read**, not the last completed offset.
- The Java example in Section 7 uses **lastAckedOffset** as a teaching model, **not real Kafka API calls**.

If offset 5 finishes while offset 4 is not safely persisted, committing a position claiming "all done up to 5" can **skip offset 4** on restart. Under concurrency, track **contiguous, gap-free** progress or use engine-supported checkpoints.

### 4.5. Message ACK Is Not Necessarily a Business Transaction

- For queues/brokers, ACK may confirm only **delivery**.
- For files/source snapshots, progress may be **file ID, byte offset, record index, or partition cursor**.
- For micro-batches, a checkpoint may describe **a set of offsets across many partitions**.
- For stream windows, checkpoints must also store **keyed state, timers, and output progress**.
- For HTTP/webhooks, the source may retry on timeout either before or after the server produced an effect.

Separate **"read"**, **"state applied"**, **"sink committed"**, and **"source ACKed"** in logs and design.

## 5. Techniques to Prevent Duplicate Business Effects

### 5.1. Idempotency: Re-Applying Leaves Final Results Unchanged

An operation `f` is idempotent if, regarding **committed logical effects**:

\[
f(f(x))=f(x).
\]

Examples:

- **UPSERT** record E03 by **immutable key** with deterministic payload: repeating with the same payload typically creates no second record.
- **SET total = 270000** with the right revision and snapshot: replaying the same revision can yield the same result.
- **ADD total += 70000**: **not** idempotent. Replay keeps increasing the total.
- **Sending an email/payment twice** via an API without an idempotency key: can trigger a second effect even if your handler is thread-safe.

Idempotency requires a **scope**: by eventId, business entity/revision, outputKey, or changeId. Choosing the wrong key can wrongly drop valid events or double-count on retry.

### 5.2. Unique Event Key at the Sink

Suppose the CAPTURED source is append-only and eventId represents an immutable event:

~~~text
Sink table canonical_events:
  PRIMARY KEY (source_namespace, event_id)

On receiving E03:
  INSERT canonical event E03
  If E03 already exists with identical payload:
      treat as replay, do not insert/add again
  If E03 already exists with differing payload:
      raise conflict; do not silently treat as duplicate
~~~

A table of **unique canonical events** can serve as the source for computing SUM/COUNT when needed or feed materialized aggregates. If you insert a marker ID in one table and update summaries in another, both steps must share **the same transaction** or have a compensation/recovery protocol; otherwise a mid-way crash can drop contributions.

### 5.3. Upserting Replacement Totals Instead of Unkeyed Deltas

An aggregate output can be shaped as:

~~~text
Key = (accountId, minuteStartUtc)
Value = (count, totalVnd, outputRevision, sourceCut)
Mode = UPSERT (replaces previous total value)
~~~

When the consumer receives revision 7 then revision 7 again, the effect stays unchanged. When receiving stale revision 6 later, the sink must **prevent stale versions from overwriting** revision 7. When receiving revision 8, it is a **new replacement total**, not an additive increment.

If the output is a delta:

~~~text
ChangeId=C101, GroupKey=B/10:00, delta=+70000
~~~

the sink must apply `C101` **at most once**, even if network timeouts cause producer retries. Never generate a fresh UUID on every retry as the idempotency key, because each retry would look like a distinct change.

### 5.4. Transaction Combining Dedup Marker and Aggregate Update

A conceptual SQL transactional pattern, independent of specific dialects:

~~~text
BEGIN TRANSACTION

  INSERT processed_event(namespace, event_id, fingerprint)
      with UNIQUE(namespace, event_id)

  If INSERT actually created a new row:
      UPDATE group_total for account/minute
          count += 1, totalVnd += amount

  If already exists with same fingerprint:
      Do not add again

  If duplicate ID with different fingerprint:
      Raise CONFLICT and rollback

COMMIT
Only after COMMIT is durably confirmed:
  ACK source progress per partition and safe boundary
~~~

**Both the dedup decision and the aggregate update** must live in the same transaction/isolation level protecting against contention. If the consumer crashes **after commit before ACK**, replay hits the UNIQUE key and skips adding twice. If it crashes **before commit**, the transaction rolls back and replay applies legitimately.

If the DB commits yet the client times out, the client **must not assume rollback definitely happened**; retry with the same idempotency key and inspect commit status. Across multiple sinks that cannot share a transaction, use outbox/inbox, saga/compensation, or a suitable protocol.

### 5.5. Idempotency Keys Are Not Always `eventId`

| Work Type | Potentially Suitable Key | What to Verify |
| --- | --- | --- |
| Canonical event append | `(source, eventId)` | Within which namespace is the ID unique? |
| CDC update | `(table, businessKey, revision)` | Revision ordering, before/after |
| Output delta from one event | `(sourceEventId, ruleVersion, branchId, outputIndex)` | Stable fan-out across retries |
| Aggregate snapshot upsert | `(GroupKey, outputRevision)` | Stale revisions and source cuts |
| Batch partition job | `(runId, sourcePartitionId, attempt/commitEpoch)` | Only one attempt is published |
| HTTP side effect | Business request ID | Does the server genuinely persist keys and support the idempotency horizon? |

Too coarse a dedup key drops **two distinct transactions**. Too fine/random a key on retry fails to block **duplicate effects**. Separate **redelivered events** from **valid new business revisions**.

### 5.6. Finite Dedup Retention

If eventIds stay in memory for only 10 minutes while the broker can replay after 24 hours, an old event redelivered past TTL may be treated as new. You should:

- Retain the idempotency ledger across the full **replay horizon**, or use sources/sinks with longer-lived protection.
- Separate retention for **event logs, state, windows, and output ledgers**.
- Define policies when records exceed the horizon (recompute, query durable history, quarantine/correction).
- Never use a **false-positive** Bloom filter to silently drop monetary transactions when exact accuracy is required.
- Do not hold all IDs unboundedly on a single JVM heap at high volume; use DBs, state stores, partitioning, or external sorting and budget the cost.

## 6. At-Least-Once Across Data Processing Stages

### 6.1. Stateless Operations Can Re-Run

With **pure, deterministic** `normalize(event)` and `filter(event)`, running twice on the same input yields the same logical output. Yet if each run blindly `INSERT`s a new row or makes an HTTP call with side effects, effects can still multiply.

If a `map` relies on `System.currentTimeMillis()`, a fresh random UUID, or mutable "latest" lookups, two replays can yield **two different outputs** for one event. Pin **rules, timezones, reference versions, and output identities** so idempotency applies reliably.

### 6.2. Stateful Group-By and Aggregation

A call like:

~~~java
totals.merge(key, payment.amountVnd(), Long::sum);
~~~

may be thread-safe per key if `totals` is a `ConcurrentHashMap` and the merge function is valid, yet it **still double-counts** when the same eventId is redelivered. Thread safety addresses heap data races; **at-least-once effects** require dedup/transaction/replay contracts.

Combining partial summaries across partitions is accurate only when contributions are **non-overlapping** and belong to the same source cut. Retrying the same chunk and merging two partials still doubles the sum even though the combiner is fully associative.

### 6.3. Joins and Fan-Out

One input event can generate **multiple output rows**, such as joining against multiple products or expanding via `flatMap`. On retry, outputs need **stable identities**:

~~~text
outputKey = (sourceEventId, branchId, matchedEntityId, ruleVersion)
~~~

If every retry generates a new UUID, the sink cannot recognize identical outputs. For **one-to-many** joins, confirm multiplicity is part of the real contract rather than duplicate dimension keys inflating revenue.

For stream–stream joins, state on both sides, watermarks, and late-event policies must be checkpointed; replaying an event on one side alone can emit duplicate **matched pairs** unless the sink/changelog carries stable keys.

### 6.4. Windows and Late Events

For KPIs summed by **event-time** minute, the event at offset 2 still belongs to the same `minuteStartUtc` when replayed at a later consumer time. Do not assign it to a new **processing-time window** simply because the retry ran later.

When a **valid late** new event arrives for an old window, it is not a duplicate and may need to update the aggregate. Conversely, a repeated delivery of an old event must follow the idempotency contract.

**Watermarks do not prevent duplicates.** They advance event time and govern timers/retention, but do not replace eventId ledgers, business revisions, or output changelog versions.

### 6.5. Session Windows Can Change Identity on Replay/Correction

With session inactivity gaps, a late-arriving event can bridge two previously published sessions into one. You must then:

- Merge state from the still-valid sessions.
- **Retract/supersede** the two old session outputs.
- **Upsert** the new session with a revision.
- Ensure replaying that same bridging event does not apply the merge/retraction twice as two independent changes.
- Finalize state when watermarks/allowed lateness permit, with correction/backfill paths if overdue.

At-least-once only explains why an event arrives again; **it does not specify the session merge algorithm**.

## 7. Java 17: Simulating a Crash After Sink Before ACK

### 7.1. Purpose and Scope

The example below can be saved as `AtLeastOnceExample.java` and run with **Java 17**. It simulates:

1. A `Broker` holding six source events, offsets 0..5, and `lastAckedOffset`.
2. An `AppendSink` that simply appends CAPTURED events; replay produces duplicates.
3. An `IdempotentSink` storing events by **eventId**; replaying the same payload adds nothing, while a differing payload for the same ID raises a conflict.
4. A first consumer processes E01, E02, writes E03 to **both sinks**, then intentionally crashes **before ACKing E03**.
5. A newly created second consumer resumes from the un-ACKed offset, receives E03 again, then processes E04, E05, E06.
6. Reconciles 7 handler executions, 6 source records, 5 distinct CAPTURED events, and the two sink outputs.

**This is a single-JVM simulation.** It retains the Broker and Sink objects across the "restart" to stand in for surviving external services. It **does not kill a real JVM**, write to disk, simulate WAL/fsync/DB transactions, or **prove production durability or exactly-once**.

### 7.2. Complete Program

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class AtLeastOnceExample {

    enum Kind { CAPTURED, FAILED }

    record Event(
        String eventId,
        String accountId,
        Kind kind,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || kind == null || occurredAt == null
                    || amountVnd < 0L
                    || (kind == Kind.CAPTURED && amountVnd == 0L)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record GroupKey(
        String accountId,
        Instant minuteStartUtc
    ) {}

    record Summary(long count, long sumVnd) {
        static Summary one(Event e) {
            return new Summary(1L, e.amountVnd());
        }

        static Summary merge(Summary a, Summary b) {
            return new Summary(
                Math.addExact(a.count(), b.count()),
                Math.addExact(a.sumVnd(), b.sumVnd())
            );
        }
    }

    static final class Broker {
        final List<Event> source;
        int lastAckedOffset = -1;

        Broker(List<Event> source) {
            this.source = List.copyOf(source);
        }

        void ack(int offset) {
            // Single partition, sequential processing:
            // ACKs must be contiguous, with no gaps.
            if (offset != lastAckedOffset + 1) {
                throw new IllegalStateException(
                    "Non-contiguous ACK at " + offset
                );
            }
            lastAckedOffset = offset;
        }
    }

    static final class AppendSink {
        final List<Event> accepted = new ArrayList<>();

        void apply(Event event) {
            if (event.kind() == Kind.CAPTURED) {
                accepted.add(event);
            }
        }

        List<Event> snapshot() {
            return List.copyOf(accepted);
        }
    }

    static final class IdempotentSink {
        final Map<String, Event> byId = new LinkedHashMap<>();

        void apply(Event event) {
            if (event.kind() != Kind.CAPTURED) {
                return;
            }

            Event before = byId.putIfAbsent(
                event.eventId(), event
            );

            if (before != null && !before.equals(event)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + event.eventId()
                );
            }
        }

        List<Event> snapshot() {
            return List.copyOf(byId.values());
        }
    }

    static final class SimulatedCrash
        extends RuntimeException {
        SimulatedCrash() {
            super("Crash after sink write, before source ACK");
        }
    }

    static final class Consumer {
        final Broker broker;
        final AppendSink appendSink;
        final IdempotentSink idempotentSink;
        final boolean crashAfterE03;

        int deliveryAttempts;

        Consumer(
            Broker broker,
            AppendSink appendSink,
            IdempotentSink idempotentSink,
            boolean crashAfterE03
        ) {
            this.broker = broker;
            this.appendSink = appendSink;
            this.idempotentSink = idempotentSink;
            this.crashAfterE03 = crashAfterE03;
        }

        void drain() {
            for (int offset = broker.lastAckedOffset + 1;
                    offset < broker.source.size(); offset++) {
                Event event = broker.source.get(offset);
                deliveryAttempts++;

                // Both sinks receive the same attempt merely
                // to illustrate two output designs.
                appendSink.apply(event);
                idempotentSink.apply(event);

                if (crashAfterE03 && offset == 2) {
                    // E03 already in sink, offset 2 NOT ACKed.
                    throw new SimulatedCrash();
                }

                // ACK only after sink apply returns successfully.
                broker.ack(offset);
            }
        }
    }

    static Map<GroupKey, Summary> aggregate(
        Iterable<Event> accepted
    ) {
        Map<GroupKey, Summary> result = new HashMap<>();

        for (Event event : accepted) {
            if (event.kind() != Kind.CAPTURED) {
                continue;
            }
            GroupKey key = new GroupKey(
                event.accountId(),
                event.occurredAt().truncatedTo(
                    ChronoUnit.MINUTES
                )
            );
            result.merge(key, Summary.one(event), Summary::merge);
        }

        return Map.copyOf(result);
    }

    static Summary grandTotal(
        Map<GroupKey, Summary> grouped
    ) {
        return grouped.values().stream().reduce(
            new Summary(0L, 0L), Summary::merge
        );
    }

    static List<Event> sourceEvents() {
        return List.of(
            new Event("E01", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"), 100_000L),
            new Event("E02", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:45Z"), 50_000L),
            new Event("E03", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:50Z"), 70_000L),
            new Event("E04", "A", Kind.FAILED,
                Instant.parse("2026-11-29T10:01:05Z"), 30_000L),
            new Event("E05", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:20Z"), 20_000L),
            new Event("E06", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:35Z"), 30_000L)
        );
    }

    public static void main(String[] args) {
        Broker broker = new Broker(sourceEvents());
        AppendSink append = new AppendSink();
        IdempotentSink safe = new IdempotentSink();

        Consumer first = new Consumer(
            broker, append, safe, true
        );

        boolean crashed = false;
        try {
            first.drain();
        } catch (SimulatedCrash expected) {
            crashed = true;
            System.out.println(
                "CRASH after E03 effect, before ACK offset=2"
            );
        }
        if (!crashed || broker.lastAckedOffset != 1) {
            throw new AssertionError("Crash injection failed");
        }

        // New Consumer instance; Broker and Sinks mock
        // surviving external services.
        Consumer restarted = new Consumer(
            broker, append, safe, false
        );
        restarted.drain();

        int attempts =
            first.deliveryAttempts + restarted.deliveryAttempts;

        Map<GroupKey, Summary> unsafeGroups =
            aggregate(append.snapshot());
        Map<GroupKey, Summary> safeGroups =
            aggregate(safe.snapshot());

        Summary unsafe = grandTotal(unsafeGroups);
        Summary correct = grandTotal(safeGroups);

        Map<GroupKey, Summary> expected = Map.of(
            new GroupKey("A",
                Instant.parse("2026-11-29T10:00:00Z")),
                new Summary(2L, 150_000L),
            new GroupKey("A",
                Instant.parse("2026-11-29T10:01:00Z")),
                new Summary(1L, 30_000L),
            new GroupKey("B",
                Instant.parse("2026-11-29T10:00:00Z")),
                new Summary(1L, 70_000L),
            new GroupKey("B",
                Instant.parse("2026-11-29T10:01:00Z")),
                new Summary(1L, 20_000L)
        );

        if (broker.source.size() != 6
                || attempts != 7
                || broker.lastAckedOffset != 5
                || !unsafe.equals(new Summary(6L, 340_000L))
                || !correct.equals(new Summary(5L, 270_000L))
                || !safeGroups.equals(expected)) {
            throw new AssertionError("Reconciliation failed");
        }

        System.out.printf(
            "sourceRecords=%d deliveryAttempts=%d lastAck=%d%n",
            broker.source.size(), attempts,
            broker.lastAckedOffset
        );
        System.out.printf(
            "appendCount=%d appendVnd=%d%n",
            unsafe.count(), unsafe.sumVnd()
        );
        System.out.printf(
            "safeCount=%d safeVnd=%d%n",
            correct.count(), correct.sumVnd()
        );

        safeGroups.entrySet().stream()
            .sorted(
                Comparator.comparing(
                    (Map.Entry<GroupKey, Summary> entry) ->
                        entry.getKey().accountId()
                ).thenComparing(
                    entry -> entry.getKey().minuteStartUtc()
                )
            )
            .forEach(entry -> System.out.printf(
                "%s@%s count=%d sumVnd=%d%n",
                entry.getKey().accountId(),
                entry.getKey().minuteStartUtc(),
                entry.getValue().count(),
                entry.getValue().sumVnd()
            ));

        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Save `AtLeastOnceExample.java`, run:

~~~text
javac AtLeastOnceExample.java
java AtLeastOnceExample
~~~

Expected output:

~~~text
CRASH after E03 effect, before ACK offset=2
sourceRecords=6 deliveryAttempts=7 lastAck=5
appendCount=6 appendVnd=340000
safeCount=5 safeVnd=270000
A@2026-11-29T10:00:00Z count=2 sumVnd=150000
A@2026-11-29T10:01:00Z count=1 sumVnd=30000
B@2026-11-29T10:00:00Z count=1 sumVnd=70000
B@2026-11-29T10:01:00Z count=1 sumVnd=20000
RECONCILIATION=PASS
~~~

### 7.3. Why Exactly Seven Attempts?

- First consumer: processed **offsets 0, 1, 2** = three attempts. Offsets 0 and 1 were ACKed; offset 2 **was not**.
- Restarted consumer: processed **offsets 2, 3, 4, 5** = four attempts.
- Total is \(3+4=7\) attempts for **6 source records**, with E03 delivered **twice**.

This count applies to **this specific simulation scenario**, not a universal formula for computing duplicates from arbitrary metrics. Real systems may redeliver more than one record, replay entire batches, or run concurrent attempts.

### 7.4. Why Do the Two Sinks Yield Different Totals?

`AppendSink` blindly appends every CAPTURED application. E03 is appended twice: total increases by **70000**, reaching **340000** with count=6.

`IdempotentSink` keys by `eventId`. On the second encounter of E03 with the same payload, `putIfAbsent` does not insert a second entry, so the canonical CAPTURED list remains **5 events**, totaling **270000**.

If E03 reappears with a different amount/account/time, the sink **raises a conflict** rather than treating it as a valid business UPDATE. Supporting corrections requires `paymentId`, `revision`, before/after images, or a delta contract.

### 7.5. Important Limitations of the Simulation

- An in-memory `LinkedHashMap` is **not** a durable sink across an actual JVM crash. The example intentionally preserves the sink objects across **recreating the Consumer object** to illustrate surviving external databases.
- The two calls to `AppendSink` and `IdempotentSink` do not form a **multi-sink transaction**. Failure between them would leave them out of sync; the example injects failure **after both**.
- `lastAckedOffset` lives in the mock Broker; real implementations must rely on **durably committed progress** or a contracted replay mechanism.
- An idempotent event store plus **recomputing totals from canonical events** is easy to prove. If you need to **update materialized aggregates directly** in a database, commit the aggregate update in the same transaction as the event insert/ledger.
- `Map.putIfAbsent` only illustrates per-ID semantics inside a JVM. Real DB/state-backend atomicity, concurrency, and durability **depend on transactions, uniqueness constraints, and the engine**.
- The demo processes **one partition sequentially**; it does not simulate asynchronous workers, partial ACKs, rebalancing, out-of-order versions, or late event-time windows.

## 8. Analyzing Simulation Results Against the Contract

### 8.1. What Is Guaranteed vs. What Remains Unproven

| Observation in Demo | Valid Conclusion | Invalid Inference |
| --- | --- | --- |
| Last ACK after restart = 5 | All offsets in sample source were ACKed contiguously | Real-world brokers are always durable |
| E03 processed twice | Crash after effect before ACK causes replay | Every failure replays only one event |
| Append sink total=340000 | Non-idempotent appending double-counts | No append sink can ever support dedup |
| Idempotent sink total=270000 | Event ID ledger prevents adding E03 twice in the model | Whole pipeline achieves end-to-end exactly-once |
| Two sequential consumer objects | Simulates spawning a new worker | Real process crashes preserve memory |
| `Math.addExact` used | Detects overflow in example additions | Business currency/amounts are valid in every aspect |

### 8.2. "Every Event Received At Least Once" Is a Premise, Not a Sum Check

If the broker redelivers E03, looking only at `deliveryAttempts=7` does not tell you whether money was doubled. Check two layers:

1. **Source progress**: each partition's offset is ACKed/committed at proper boundaries and remains replayable until complete.
2. **Business effects**: E03 contributes **once** to reports regardless of how many times it was delivered.

A well-instrumented system can show **more attempts** than **effects**; that is the desired behavior when pairing at-least-once delivery with an idempotent sink.

### 8.3. Do Not Confuse Event Time with Retry Time

E03's event time is **10:00:50 UTC**. Even if redelivered at **10:06**, E03's valid contribution still belongs to group **B/10:00**, not B/10:06. Parse and canonicalize event time from the payload while preserving the rule version; never use `Instant.now()` for business grouping during retries.

If an unseen eventId arrives late yet **validly**, it is a new contribution that may update an old window. If it is a **duplicate delivery**, it creates no new contribution. Both situations look "late relative to processing time" and must be distinguished by ID, version, and late policy.

## 9. At-Least-Once with Batches, Chunks, and Micro-Batches

### 9.1. One Business Batch Can Contain Multiple Processing Units

Distinguish:

- **Business batch:** dataset for a defined snapshot/period, e.g., all CAPTURED transactions for a day.
- **In-RAM chunk:** up to C records grouped for reading, transforming, and writing in one pass.
- **Micro-batch:** deliveries collected/executed per engine tick or source limit.
- **Checkpoint/commit unit:** scope of source progress and state/output safely persisted.

These four boundaries **do not automatically coincide**. For instance, a 10-million-record snapshot may split into 1,000 chunks across 8 workers, producing 200 part files, yet **publish one final manifest** only when all partitions succeed.

Writing a chunk to a buffer **is not** a durable source ACK; finishing a micro-batch computation **does not mean** state and sink have properly committed.

### 9.2. Retrying an Entire Micro-Batch Can Replay Multiple Records

Using the Section 2 data, suppose micro-batch B1 holds offsets `0,1,2` and checkpoints the source **only after all of B1 succeeds**:

~~~text
B1 attempt 1:
    E01 -> sink +100000
    E02 -> sink  +50000
    E03 -> sink  +70000
    crash before B1 checkpoint

B1 attempt 2:
    E01 -> sink +100000 (if non-idempotent)
    E02 -> sink  +50000
    E03 -> sink  +70000
    checkpoint B1
~~~

Once the rest of the source including E05/E06 completes, the wrong total can become:

\[
270000+220000=490000\ \text{VND}.
\]

At-least-once at **micro-batch granularity** can replay the entire uncommitted range, not just the last record. The sink needs dedup/transactions/upserts at **effect granularity**.

In an engine with transactions and state/output rollback, outcomes may differ; verify **the exact commit scope** rather than assuming "micro-batches always duplicate the whole batch" on every platform.

### 9.3. Writing Per Chunk and Publishing Per Job

For immutable batch inputs, an explainable strategy:

~~~text
runId=R42
sourceSnapshot=S100
ruleVersion=v5

Worker reads part-002:
    -> writes staging/R42/part-002-attemptA
    -> computes count/sum/checksum
    -> confirms output durably written

Coordinator:
    -> picks exactly one committed attempt per source partition
    -> verifies all partitions + reconciliation
    -> publishes single manifest R42
~~~

If a worker dies after writing a part but before the coordinator receives the ACK, retry may generate `part-002-attemptB`. The manifest must choose **exactly one valid attempt**, never both A and B.

**Temporary filenames, attempt IDs, and commit winners** form part of job-level idempotency. Simply writing files with `CREATE_NEW` and assuming no duplicates is insufficient if input partitions, source cuts, or rule versions changed.

### 9.4. Multi-Partition ACKs Must Be Independent and Gap-Free

Suppose a consumer reads offsets 10, 11, 12 in one partition:

~~~text
offset 10: processed successfully
offset 11: sink failed, incomplete
offset 12: processed successfully
~~~

If you commit progress claiming "done up to 12" while offset 11 is incomplete, restart can **skip offset 11**. Under at-least-once, keep commit markers **contiguous** or use engine completion tracking with an equivalent recovery policy.

Across multiple source partitions, **partition A's** offset cannot stand in for partition B's offset. Checkpoints need a **position vector** plus compatible epoch/source-version metadata.

### 9.5. Backfill Is Not Free Replay Over Already-Published Output

When rerunning a snapshot under a new rule version, output can change for business reasons rather than repeated deliveries. Never let the old eventId ledger **silently discard all data** when the goal is recomputing with new rules.

Distinguish:

- **Same-effect retry:** same source cut, same business/rule version, same output identity.
- **Intentional backfill/recompute:** new run/version, may supersede old snapshot output.
- **Business correction:** changes paymentId/revision, requiring before/after or deltas to retract and add properly.

Results should be published with **sourceSnapshotId, ruleVersion, outputVersion, and status** so snapshots are never stacked together as if they were brand-new data.

## 10. Transactions, Sinks, and Recovery Protocols

### 10.1. Transactional Inbox + Aggregate

A common implementation uses a **canonical events table with unique eventId** alongside **database transactions**.

Pseudocode:

~~~text
BEGIN DB TRANSACTION

  ACCEPT event:
    verify schema/currency/eventType
    INSERT canonical event with unique(sourceNamespace, eventId)

  IF first insertion:
    UPDATE aggregate for (accountId, minuteStartUtc)
    count = old.count + 1
    total = old.total + amount

  ELSE IF event exists with identical canonical payload:
    no-op: this is replay

  ELSE:
    raise identity conflict

COMMIT DB TRANSACTION

COMMIT source progress only after durable DB commit
~~~

Key conditions:

1. The **unique constraint** holds under concurrent consumers.
2. Checking "ID seen?" and updating totals happen in **the same transaction**; splitting transactions creates a crash window that drops contributions.
3. If commit succeeds while the client times out, retrying with the same ID acts as a **no-op**, without re-adding.
4. If **two aggregate keys** change in one correction, both need an appropriate commit boundary.
5. Additions require sufficient numeric range and overflow policies; transactions do not fix arithmetic bugs.

Some DBs support UPSERT and transactions for this pattern, yet isolation, constraints, deadlock retries, error handling, and data types must be verified against the real DB.

### 10.2. Transactional Outbox for Effects Outside the DB

Suppose after updating totals, the system must emit a notification to another service:

~~~text
In the SAME database transaction:
    write canonical event/aggregate update
    write outbox message with stable outboxId
COMMIT

Outbox dispatcher:
    reads undelivered messages
    sends to broker/API
    marks delivery progress
~~~

If the dispatcher dies after sending but before marking delivered, the outbox message may be sent again. Hence **outboxes generally provide at-least-once message delivery**, and receivers need **inbox/idempotency keys** when only one logical effect is desired.

**Do not advertise an outbox alone as system-wide exactly-once** when downstream lacks duplicate detection.

### 10.3. External APIs with Unknown Status After Timeout

A timed-out `POST /charge` request does not tell you whether the server **already** charged or **did not** charge. Retrying with a fresh request and fresh ID can create a duplicate charge.

Safe design depends on the provider and contract:

- Send an **idempotency key** derived from a **stable business operation ID**.
- Retry with the same key and canonical payload.
- On timeout, query transaction status if the API supports it.
- Respect the provider's idempotency-key retention window.
- If the provider lacks idempotency support, implement appropriate reconciliation/manual review or compensation rather than assuming safety.

In DATA_PROCESSING pipelines writing only reports, targets are usually databases or files; yet any external side effect requires analyzing the same crash windows.

### 10.4. File Writes: Staging and Publish

For file output, you can:

1. Write to staging files/partitions keyed by runId and source partition.
2. Verify part counts/sums/checksums.
3. Prevent consumers from reading staging as final.
4. Publish **one manifest/version** once all parts arrive with zero conflicts.
5. On retry, use commit winners / attempt fencing to exclude stale outputs.

`Files.move(..., ATOMIC_MOVE)` for **one file on a supporting filesystem** is not a multi-file or DB transaction. Atomic rename alone does not guarantee all bytes are `fsync`ed/durable across power loss; storage durability must be designed separately.

### 10.5. Two Systems Without a Shared Transaction

When source, state backend, and sink use three independent technologies, a single database transaction cannot protect everything. You may need:

- Consistent engine checkpoints (state+source) and **idempotent sinks**.
- Transactional sources/sinks where supported.
- Outbox/inbox for cross-service messaging.
- Versioned snapshots and manifests.
- Post-crash reconciliation with catch-up or backfill.

State **the exact achieved scope**: at-least-once delivery, idempotent sink effect, exactly-once state processing, or end-to-end exactly-once effect under explicit conditions. Avoid applying one guarantee label across every layer.

## 11. UPDATE/DELETE and Business Revisions Under At-Least-Once

### 11.1. Duplicate Deliveries Differ from New Business Events

Two deliveries sharing `eventId=E03` and identical payload are retry duplicates.

However, a payment `paymentId=P1` can have:

~~~text
eventId=E100, paymentId=P1, revision=1,
    state=CAPTURED, amountVnd=100000

eventId=E101, paymentId=P1, revision=2,
    state=CORRECTED, amountVnd=80000
~~~

These are **two valid business changes**. Deduplicating by eventId does not tell you rev2 replaces rev1; you need **business keys, revisions, and update semantics**.

If rev2 is a replacement snapshot:

\[
newTotal=oldTotal-100000+80000,
\]

not `oldTotal+100000+80000`.

### 11.2. A Correction Changing the Aggregation Key

Suppose P1 previously belonged to `(A,10:00)` at 100000 VND, and rev2 moves it to `(B,10:01)` at 80000:

~~~text
Retract from A/10:00:
    count -= 1
    total -= 100000

Add to B/10:01:
    count += 1
    total += 80000
~~~

Across two keyed partitions or two DB rows, you need transactions/changelogs/output revisions enabling **consistent recovery and publication**. Two separate `ConcurrentHashMap.merge` calls across workers are not atomic across both groups.

When E101 replays, it must not **retract/add a second time**. The idempotency key can be `(paymentId, revision)` or `eventId` tied to a verified change ledger—not `paymentId` alone if rev2 must be accepted.

### 11.3. Out-of-Order Revisions

If rev3 arrives before rev2:

- Do not blindly use "last arrival wins" when business logic requires higher revisions.
- Use **conditional upserts** accepting only higher revisions.
- If rev2's before-image is needed to apply rev3, buffer or query origin/snapshots.
- Retrying rev2 after rev3 must not overwrite rev3's result.
- If revisions change groups/windows, correctness also relies on retracting the old contribution.

**Idempotency and ordering are two independent problems.** Deduplicating event IDs does not ensure correct business revisions when arrival order reverses.

### 11.4. Source Data Changing During Batch Retry

If a batch reads a database without pinning a snapshot/transaction cut, retrying one partition may read a **newer version** than partitions that ran earlier. Two attempts are then no longer equivalent.

Pin sources via immutable file manifests, database snapshots/CDC positions, or explicit source versions. To recompute on newer data, create a **new run/output version** and define how it replaces the old result.

## 12. Event Time, Windows, and State Retention

### 12.1. Delivery Retries Do Not Change Event Time

At-least-once may deliver E03 multiple times at different processing times, yet E03's `occurredAt` remains **10:00:50 UTC**. When KPIs group by event time:

~~~text
E03 attempt 1 (processing time 10:01): Group B/10:00
E03 attempt 2 (processing time 10:06): Group B/10:00
~~~

That is properly **one contribution** to **B/10:00**. If retries create a new bucket based on processing clock, business results shift with lag and crashes.

### 12.2. Window State and Dedup State Must Be Compatible

A window aggregate may remain open for 2 hours to accept late events while the dedup store retains IDs for only 10 minutes. If E03 replays after 30 minutes while the window is still open, the old event may be double-counted.

Balance:

- Source replay/retention horizon.
- Dedup event ID TTL.
- Allowed lateness and window state retention.
- Output ledger/revision retention.
- Backfill capability after state expiry.

If storing all IDs for the full horizon is too costly, use alternatives such as a **durable canonical event table**, source compaction/version ledgers, or key-scoped snapshot recomputation from a source cut.

### 12.3. Watermarks Do Not Replace Dedup

Watermarks estimate **event-time** progression to close/evict windows. They do not guarantee every pre-watermark event arrived and **do not** verify whether an event ID was already applied.

When a valid late event arrives past the watermark, decide:

- Within allowed lateness: update/upsert/retract.
- Past deadline yet correction allowed by business: backfill/adjustment.
- Invalid/malformed: quarantine with a clear reason.
- Never silently drop valid CAPTURED records due to memory limits while reporting totals as accurate.

### 12.4. State Snapshots vs. Output Snapshots

A stream can checkpoint **keyed aggregates, dedup IDs, timers, and source offsets** under the same version. Yet an external sink may have already seen outputs between checkpoints.

To keep at-least-once state processing from double-applying sink effects:

- Emit totals via **key/revision upserts**.
- Track applied output change IDs.
- Use transactional sinks / commit protocols if supported by the engine.
- Have consumers read only **finalized window snapshots** and never sum provisional revisions.

`Map.copyOf` or local checkpoint files in Java do not make an entire system durable across machine failures.

## 13. Distributed Execution, Checkpoints, and Rebalancing

### 13.1. A Source Partition Can Change Owners

In a distributed system, a broker can reassign a partition to another worker after an old consumer dies or rebalances. If the old worker has not been invalidated and keeps writing to the sink, **two workers** can produce effects for the same event.

Require:

- **Owner/epoch/fencing tokens** on writers or task attempts.
- Epoch-compatible source progress and state checkpoints.
- Restoring keyed dedup/window state before applying new records.
- Idempotent sinks or transactions so duplicate attempts never multiply outputs.
- Reconciling source partitions and output commits after rescaling.

`synchronized` inside an old JVM **does not** protect against a race with a new JVM.

### 13.2. At-Least-Once Task Execution in Distributed Batch

A coordinator may retry a task when an ACK is delayed, even while the original task is still running. If two attempts process the same source partition and both write:

~~~text
attempt A -> partial(part-004) count=100, sum=900000
attempt B -> partial(part-004) count=100, sum=900000
~~~

If the reducer merges both, it gets count=200/sum=1800000 — **double contribution**.

Task outputs must key by **source partition and run/version**; the coordinator selects **one committed attempt**. Never simply merge every file found in staging.

### 13.3. A Checkpoint Does Not Mean Every Single Record Was ACKed

An engine checkpoint may contain:

~~~text
epoch=42
sourcePositions={
  partition-0: nextOffset=126,
  partition-1: nextOffset=83
}
stateVersion=42
outputCommitVersion=42
~~~

This format is **illustrative**. `nextOffset` follows a different convention from `lastAckedOffset` in the Java program. What matters is that source positions, keyed state, timers, and sink progress represent **a single valid recovery point**.

Restoring newer offsets with older state → risks **losing** events. Restoring newer state with older offsets → triggers **replay**, requiring appropriate idempotency/rollback.

### 13.4. Do Not Use an In-Heap Global Counter as a Ledger

An `AtomicLong` for total revenue updates atomically inside one JVM yet does not survive crashes; multiple JVMs also cannot share that atomic. Accurate post-restart totals require:

- Durable, restorable state/changelogs.
- Consistent source progress/checkpoints.
- Dedup IDs/revisions sufficient to prevent replay inflation.
- Versioned/transactional sink publication.
- Real restart and cross-node failover testing.

Thread safety helps within a single process, yet is insufficient for **end-to-end at-least-once**.

## 14. Retries, Poison Events, DLQ, and Backpressure

### 14.1. Bounded and Observable Retries for Transient Errors

A sink may return timeouts or 503 errors. Never retry in a tight infinite loop:

~~~text
on transient failure:
    retry with exponential backoff + jitter
    cap number of attempts/time per policy
    preserve stable event/output identity
    do not ACK prematurely
    record attempts and last error
~~~

Retries must reuse **the same idempotency key** and canonical payload when repeating **the exact same operation**. For timeouts with uncertain outcomes, query transaction status before resending.

Retry limits alone do not settle a record's fate once exhausted: route to **quarantine/DLQ/human review** or an approved pipeline-halt policy.

### 14.2. Poison Records Differ from Transient Infrastructure Errors

A record with invalid schema or currency **will not become valid** after 100 retries. You must:

1. Separate non-retryable data errors from transient errors.
2. Record source partition/offset, record ID, error code, and rule/schema version.
3. Quarantine or send to DLQ per contract; protect sensitive data.
4. ACK the source only after **persisting to the error path commits durably**, if policy counts that as completing the handling path.
5. Maintain a workflow to fix and replay/reprocess errored records.

**ACK after DLQ does not mean the event succeeded as a payment effect.** It only means the event was **handled via an approved error branch**. KPIs must separate **processed, accepted, rejected, and quarantined**.

If the requirement states "all valid CAPTURED events must enter the KPI," never silently route valid transactions to a DLQ and claim the business contract is met.

### 14.3. Backpressure: Retries Do Not Increase Throughput

Suppose producers send **12000 events/second** while the sink durably commits **9000 events/second**. Backlog grows by:

\[
12000-9000=3000\ \text{events/second}.
\]

After one minute:

\[
3000\times60=180000\ \text{unserved events}.
\]

At-least-once preserves retry capability when sources are durable, yet **does not raise physical throughput**. Pulling excessive records into heap/queues causes OOMs, restarts, and replays of the same data, triggering a **retry storm**.

Solutions:

- Bounded queues, capping **in-flight events/batches**.
- Pause/throttle broker polling when downstream saturates.
- Limit connections/requests and batch sizes.
- Use durable brokers/spools rather than RAM alone.
- Apply backoff/jitter and circuit breakers appropriately.
- Scale distributable bottlenecks; fix sink quotas or hot keys where congested.
- Monitor queue depth, source lag, retry attempts, checkpoint duration, and p99 latency.

A queue bounded only by **record count** without capping per-record size has no reliable byte bound; add max payload/field/record size limits.

### 14.4. Retention and Recoverability

If a broker retains data for 24 hours while consumer downtime lasts 36 hours, you cannot assume at-least-once still guarantees replaying all old events. You must:

- Size retention to cover **downtime, backlog, replay, and backfill SLAs**.
- Track the gap between oldest available offset and committed consumer position.
- Alert before source data ages out.
- Maintain archives/snapshots or backfill plans when retention is exceeded.
- Verify source durability replication and RPO/RTO, not just retry settings.

## 15. Observability and Proving Real Guarantees

### 15.1. Separating Counting Metrics

| Metric | Meaning | In Demo |
| --- | --- | ---: |
| `sourceRecords` | Actual records in source partition | 6 |
| `deliveryAttempts` | Consumer receives and handler runs | 7 |
| `replayedDeliveries` | Recognized redeliveries | 1 (E03) |
| `failedFiltered` | FAILED events excluded from KPI | 1 |
| `acceptedUniqueCaptured` | Distinct CAPTURED events with effects | 5 |
| `appendSinkRows` | Rows in non-idempotent sink | 6 |
| `idempotentSinkRows` | Canonical rows in ID-ledger sink | 5 |
| `correctTotalVnd` | KPI total after dedup | 270000 |
| `incorrectAppendTotalVnd` | KPI total when E03 double-counted | 340000 |
| `lastAckedOffset` | Contiguously acknowledged offset in demo | 5 |

In real systems, `sourceRecords + replayedDeliveries = deliveryAttempts` **holds only if every record in the source cut is processed once initially and everything else is pure replay like the model**; do not treat it as a universal invariant under filtering, partial retries, fan-out, and multi-partitioning.

### 15.2. Operational Metrics

| Category | Metric | Alert |
| --- | --- | --- |
| Delivery | Attempts, redelivery count/rate | Retry storm |
| Source | Committed offset, source lag, oldest available offset | Retention loss risk |
| Handler | Success, failure, retryable/permanent errors | Poison record |
| Idempotency | Dedup hits, ID conflicts, ledger size/TTL | Duplicate effects or insufficient horizon |
| Sink | Commit latency, unknown outcome timeouts, upsert conflicts | Double effect |
| Checkpoint | Duration, size, restore count, source/state position | Divergent recovery points |
| State | Keyed/window state bytes, dedup entries, eviction | OOM or dedup expiry |
| Windows | Watermark lag, late/too-late counts | Incomplete KPIs |
| Resources | Heap/RSS, queue depth/bytes, GC, in-flight calls | Backpressure failure |
| Correctness | Unique counts, sums by group, checksum mismatches | Wrong KPIs despite zero job errors |
| Versions | Source cut, schema/rule/reference version, output revision | Unreproducible results |

Collect sufficient evidence to answer: **how many times was E03 delivered, when did the sink commit, which eventIds were treated as duplicates, which output revision was published, and are there any offset gaps?**

### 15.3. Source and Sink Reconciliation

When inputs are replayable and the source cut is immutable, one verification approach:

~~~text
SOURCE MANIFEST / REPLAY ORACLE:
    6 distinct source records
    1 FAILED
    5 CAPTURED:
        A/10:00 -> (2,150000)
        A/10:01 -> (1,30000)
        B/10:00 -> (1,70000)
        B/10:01 -> (1,20000)

SINK:
    compare canonical event IDs
    compare (count,sum) per GroupKey
    compare output version/source cut
    ensure no missing partitions or stale revisions

EXPECTED:
    unique CAPTURED = 5
    total VND = 270000
~~~

**Checking only the grand total is insufficient.** A bug might miss 20000 in B/10:01 and wrongly add 20000 to A/10:00, leaving the grand total at 270000. Verify **keys, windows, counts, sums, and identities**.

### 15.4. Output Latency and Observed Consistency

At-least-once delivery can cause consumers to receive duplicates and sinks to retry, slowing publication. Some output modes emit **early/provisional aggregates**, followed by upserted revisions.

Dashboards must understand states:

- **IN_PROGRESS:** partitions/checkpoints still uncommitted.
- **PROVISIONAL:** subject to change from late events/corrections.
- **PUBLISHED/FINALIZED:** met reporting contract criteria.
- **CORRECTED:** superseded by a newer version.

Never treat **every total emitted by a handler** as a brand-new revenue row. Final KPI accuracy also depends on publication rules and how consumers handle revisions.

## 16. At-Least-Once Test Matrix

### 16.1. Invariants to Verify

**Invariant 1 — No ACK before safe handling.** If business rules require sink effects, source progress must never overtake events lacking durable effects or routing through an approved error branch.

**Invariant 2 — Retries do not lose events.** With replayable sources, crashing before ACK must give the new worker an opportunity to reprocess unfinished work.

**Invariant 3 — Idempotent effect.** Receiving E03 twice with the same payload leaves **one** E03 in the canonical sink.

**Invariant 4 — No silent identity conflicts.** Matching IDs with different payloads/versions must never be discarded as normal duplicates.

**Invariant 5 — Exact counts on sample source.** 6 records, 1 FAILED, 5 distinct CAPTURED; total **270000 VND**.

**Invariant 6 — Stable event time.** E03 always belongs to B/10:00 even if replayed during a different processing minute.

**Invariant 7 — Zero offset gaps.** Never acknowledge past an incomplete record in the same source partition.

**Invariant 8 — Transactional dedup and state.** When updating materialized aggregates, never let the "seen" marker commit separately before the aggregate (or vice versa), risking lost or doubled contributions.

**Invariant 9 — One committed attempt.** Retrying an input partition/chunk must never produce two partials merged as independent sources.

**Invariant 10 — Replay after worker failover.** The new owner restores valid checkpoints/source positions/sink progress, with no stale writer corrupting versions.

**Invariant 11 — Output revisions.** Replacement totals must never be summed together; deltas require unique change IDs.

**Invariant 12 — Adequate dedup horizon.** Retention of IDs/output ledgers must cover the promised replay horizon or provide backfill/reconciliation fallbacks.

### 16.2. Scenario Matrix

| Scenario | Expected Result | Bug to Catch |
| --- | --- | --- |
| Run 6-record source without crash | 5 CAPTURED, total 270000 | Wrong filter/sum |
| Crash **before** E03 sink effect and ACK | Replay E03, apply once | Early ACK causing loss |
| Crash **after** E03 sink but before ACK | E03 redelivered, idempotent sink does not multiply | Double apply |
| ACK E03 before writing sink then crash | Design rejected for zero-loss requirement | Lost apply |
| Restart consumer object against same external sink | E03 dedup remains effective | Dedup scoped only inside consumer |
| Real consumer/JVM crash, sink data lost | Fails durability requirement | In-memory-only ledger |
| Deliver E03 three times with same payload | One effect, multiple attempts | Sum scales with attempts |
| Same eventId with different amount/time | Conflict/revision path | Silently ignored or both summed |
| Replay whole micro-batch offsets 0..2 | Does not double-add 220000 VND | Dedup only per processing pass |
| Offset 12 done, offset 11 incomplete | Do not commit past 11 | Skipping event in gap |
| Sink timeout after commit | Retry same ID without multiplying | Timeout treated as rollback |
| Sink timeout before commit | Final retry applies one effect | Missed due to assuming written |
| Transaction rollback after marker insert | Marker does not remain alone | Lost contribution |
| Transaction commit insert + aggregate | Replay sees duplicate, no-op | Double-count |
| Two workers process same ID concurrently | UNIQUE/transaction/owner protects | Check-then-act race |
| DLQ write fails before ACK | Do not mark error route complete | Lost error record |
| Schema-invalid poison record | Quarantined with reason/version | Infinite retry |
| Dedup TTL shorter than replay horizon | Policy/backfill protects | Duplicate after TTL |
| Late event for emitted window | Proper correction/upsert | Pushed into new processing window |
| CDC rev2 replaces rev1 | Retract before, add after | Summing two snapshots |
| Rev3 arrives before rev2 | Older revision does not overwrite newer | Broken last-arrival-wins |
| Join fan-out + replay | Stable child output IDs | Duplicate children generated |
| Worker restart with keyed state | Restore matching state and offsets | State/offset mismatch |
| Rebalance with old/new owners | Fencing or version guard | Dual writers |
| Duplicate task attempt in batch | Only one part published | Merging both attempts |
| Sink persistently slower than source | Backpressure/lag measured | Unbounded heap queue growth |
| Source retention expires before replay | Alerted and backfill/archive available | Silent event loss |

### 16.3. Repeatable Fault-Injection Procedure

1. Pin **source snapshot S1** containing E01..E06; pin schema/rule/reference versions.
2. Build a sequential oracle of **count/sum per GroupKey**, recording canonical event IDs.
3. Run the consumer without fault injection and reconcile the sink.
4. Re-run on an isolated output/version, inject faults **before effects**, verify replay.
5. Inject faults **after sink commit before ACK**, verify duplicates are received without inflating effects.
6. Inject faults **after ACK but before sink** to demonstrate why that design is unsafe.
7. Inject ambiguous timeouts and concurrent duplicate deliveries.
8. Vary chunk sizes, micro-batch sizes, and worker counts; reconcile against the same source cut.
9. Test business revisions, late events, fan-out, and join conflicts separately.
10. Kill workers/hosts and restore, checking source positions, state bytes, and output revisions.
11. Measure throughput, p99 latency, heap/RSS, queues, retries, sink commits, and TTL boundaries.
12. **Publish** only when all run parts finish, figures reconcile, and zero unresolved errors remain.

Running a test 1,000 times without seeing duplicates **does not prove** protocol correctness. You must actively inject failures at **write/commit/ACK** boundaries and inspect post-restart state.

## 17. Practical Exercises

**Exercise 1 — Definition.** Does at-least-once guarantee the handler runs exactly once?

**Answer:** No. Handlers can re-run whenever ACK/checkpoints are incomplete. Idempotency is required if only one business effect is desired.

**Exercise 2 — Crash Before ACK.** E03 committed to the DB, yet the consumer died before ACKing offset 2. What can happen on restart?

**Answer:** E03 can be redelivered. If the sink is not idempotent, another 70000 VND may be added; with a proper ledger/transaction, it is not re-added.

**Exercise 3 — Demo Counts.** Given 6 source records, E03 processed twice, and one FAILED: how many delivery attempts and how many distinct CAPTURED events?

**Answer:** **7 attempts**, **5 distinct CAPTURED**. Attempts do not equal collected payments.

**Exercise 4 — Non-Idempotent Sum.** Why did the demo's append sink record total 340000 instead of 270000?

**Answer:** Replaying E03 +70000 appended it a second time; 270000+70000=340000.

**Exercise 5 — Early ACK.** If offset 2 is ACKed before DB writes E03, then the consumer crashes, what can happen?

**Answer:** E03 is **skipped after restart**, missing 70000. This fails the pipeline's zero-loss requirement.

**Exercise 6 — Partial Batch.** B1 contains E01..E03; all three were written before crashing prior to B1's checkpoint. If all of B1 reprocesses without idempotency, how wrong can the total become once E05/E06 finish?

**Answer:** Up to **490000 VND** because B1 contributes an extra 220000 again.

**Exercise 7 — Key Selection.** Two different payments have distinct business IDs in the same account and minute. Should `accountId+minute` be used as the per-payment dedup key?

**Answer:** No. Two valid payments in the same group would wrongly merge. You need per-event/business-operation or revision IDs; GroupKey is for aggregation.

**Exercise 8 — Dedup Marker.** A consumer commits ID E03 into `seen` and crashes before adding to total. Why can retries lose money?

**Answer:** Retry sees E03 already processed and skips it, while total was never incremented. Marker and aggregate must share a transaction, or recompute from a canonical event table.

**Exercise 9 — UPDATE.** Payment P1 has rev1=100000 and replacement snapshot rev2=80000. If rev2 carries a different eventId, is deduplicating by eventId enough?

**Answer:** No. Business revisions are required to retract 100000 and add 80000; E101 is not a duplicate delivery of E100.

**Exercise 10 — Event Time.** E03 occurred at 10:00:50 yet replays when the consumer runs at 10:06. Which minute group does it belong to?

**Answer:** **B/10:00 UTC**, not B/10:06; retries do not change event time.

**Exercise 11 — Kafka-Like Offsets.** Offsets 10 and 12 succeeded while 11 has not committed to the sink. Can you tell the source everything up to 12 is done?

**Answer:** No. Contiguous partition progress has a gap at 11; committing past it can lose 11 on restart.

**Exercise 12 — DLQ.** A schema-invalid record is routed to a DLQ per policy. Does ACKing the source after DLQ commit mean the transaction counted as succeeded in KPIs?

**Answer:** No. It may only mean **error-path completion**, requiring quarantine reporting and a fix workflow; accepted KPIs remain separate.

**Exercise 13 — TTL.** The source can replay for 24 hours while dedup IDs stay for only 10 minutes. What is the risk?

**Answer:** Old deliveries past TTL look new, creating duplicate effects. Require a longer horizon or protective/backfill mechanisms.

**Exercise 14 — HTTP Retry.** An API times out yet may have executed the side effect. Should you retry with a fresh UUID?

**Answer:** No if it is the same business operation. Use a **stable idempotency key**, query status if supported, and honor API TTL/contracts.

**Exercise 15 — Multiple Sinks.** One DB committed while an external HTTP API has not succeeded. Does a single DB transaction protect the HTTP call too?

**Answer:** No. Require outbox/inbox, idempotency, compensation, or multi-system coordination protocols.

**Exercise 16 — Backpressure.** Source emits 12000 events/s, sink handles 9000 events/s. Over 60 seconds at steady load, how much does the backlog grow?

**Answer:** Roughly **180000 events**. Require throttling, scaling sink capacity, or durable queues; retries do not remove bottlenecks.

**Exercise 17 — Changelog.** A consumer receives two totals for `B/10:00`: revision 1 is 70000, revision 2 is 90000. Can they be summed to 160000?

**Answer:** No if they are **replacement totals**. Use the latest revision, or process explicit deltas with change IDs.

**Exercise 18 — Reporting Guarantees.** A system uses an at-least-once broker, DB unique eventIds, and checkpointed state, yet calls a non-idempotent external API. Can you write "pipeline-wide exactly-once"?

**Answer:** No until external side effects are proven protected. State each layer accurately: at-least-once delivery, idempotent DB effects, and potential duplicates at the API.

## 18. Implementation Checklist and Summary

### 18.1. Checklist Before Publishing a Guarantee

1. **Guarantee scope:** delivery, state processing, or sink effect? Which sources, partitions, and versions?
2. **Replayable source:** retention, durability, replication, source snapshot/offsets, and recoverability clearly defined?
3. **ACK trigger:** after handler return, state checkpoint, durable sink commit, or DLQ commit?
4. **Offsets/partitions:** any in-flight gaps? Does committed offset mean next offset or last processed?
5. **Idempotency identity:** eventId, paymentId+revision, output changeId, or run-partition-attempt? Could distinct events collide?
6. **Dedup durability:** does the ledger survive worker/JVM/host crashes? Does TTL cover the replay horizon?
7. **Atomic boundary:** where do dedup markers, aggregate state, source progress, and sink commits align?
8. **Timeout ambiguity:** if the sink commits while the client misses ACK, do retries check status / reuse the ID?
9. **Business revisions:** do UPDATE/DELETE/compensating events handle before/after, versions, and key moves properly?
10. **Event time and windows:** do replays preserve group keys? Do watermarks/late policies handle corrections?
11. **Micro-batches:** can whole batches replay? How are partial commits and output attempts identified?
12. **Distributed ownership:** can old/new workers write the same key concurrently? Are checkpoints/rescaling/fencing present?
13. **Backpressure:** are queues, in-flight items, retries, sink QPS, and source lag bounded and metered?
14. **Poison events:** which data errors go to DLQ, when are they ACKed, and who owns reprocessing?
15. **Reconciliation:** do canonical IDs, per-key counts/sums, source cuts, and output revisions match the oracle?
16. **Publication:** are staging/provisional/finalized distinguished, shielding consumers from half-finished outputs?
17. **Fault testing:** were crashes injected **before/after sink commit and before/after source ACK**?
18. **Wording accuracy:** do SLA docs describe what the real system supports rather than loosely claiming "exactly-once"?

### 18.2. A Sample Contract

> "The event source is durably persisted per partition and retained for the committed replay horizon. Consumers acknowledge source progress only after sink effects or error-handling paths commit safely. CAPTURED VND events carry immutable IDs and are applied once via a unique event ledger; aggregates update in the same transaction as ledger writes. Deliveries may repeat after timeouts or restarts. Totals grouped by `(accountId, minuteStartUtc)` are published as versioned snapshots/upserts; consumers never add replacement totals together. Checkpoints, retries, DLQ, and backfills follow explicit procedures. Results are reconciled against canonical event IDs, counts/sums, source snapshots, and output revisions."

This specification **does not hide that deliveries can duplicate**; it clearly states how **business effects** are protected and which assumptions must hold.

### 18.3. Most Important Takeaways

**At-least-once** protects the ability to **redeliver/reprocess** unacknowledged work on failure, within a replayable source and contract. The cost is that the same event **can be delivered and executed multiple times**. Therefore:

- **ACK after durable effect** avoids losses from early ACKs, while opening a redelivery window after sink writes.
- **Idempotency, transactions, and output revisions** ensure replays never turn into doubled money, doubled outputs, or doubled external side effects.
- **Checkpoints/source positions, dedup state, event time, window state, and sinks** must be designed together; no single component alone proves end-to-end correctness.
- **Reconciliation by event ID, group key, count, sum, and version** proves business results are right—not merely that handlers ran without errors.

**Conclusion:** Choosing at-least-once is a practical choice for many DATA_PROCESSING pipelines that cannot drop data, yet for reports to be **accurate**, you must actively engineer **safe replay and idempotent effects** at business/sink boundaries.
