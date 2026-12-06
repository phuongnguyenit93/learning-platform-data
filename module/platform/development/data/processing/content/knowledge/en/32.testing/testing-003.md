# Testing Duplicate Keys, Out-of-Order Events, and Version Conflicts

## 1. Why Are These Three Bug Types Especially Dangerous?

In the **DATA_PROCESSING** module, Java pipelines often normalize, filter, transform, group, join, and aggregate data using Java Collections, the Stream API, or a data processing engine. Real-world inputs can arrive from batch files, message brokers, database CDC, or multiple distributed workers. Under those conditions, **duplicate keys**, **out-of-order events**, and **version conflicts** can corrupt results even while the program runs cleanly without throwing any exceptions.

For example, consider a system processing order state changes. The same event re-sent after a timeout causes the monetary total to be added twice; version `v3` arriving before `v2` causes state to roll backward; two sources both emitting `v5` with different values leave data replicas inconsistent. All three scenarios require **data contracts, resolution rules, and repeatable tests**.

After this lesson, learners can:

- Distinguish duplicate **event IDs**, duplicate **business keys**, duplicate **join keys**, and duplicate **versions**; know when duplication is valid.
- Test arrival order differing from business order, including replays, retries, late data, time windows, and multiple partitions.
- Detect and handle stale versions, equal versions with different payloads, reused event IDs, and concurrent updates.
- Write unit tests, property/metamorphic tests, and integration tests for batch, streaming, and distributed pipelines.
- Define PASS/FAIL criteria using output data, invariants, metrics, and recovery evidence.

## 2. Design the Data Contract Before Writing Tests

You cannot test “duplicate keys” without first defining **which key must be unique**. A change record can carry several different identifiers:

| Field | Meaning | Typical Rule |
| --- | --- | --- |
| `eventId` | Identifier of **one immutable event** | Receiving the same ID twice must have identical contents; differing contents indicate a serious error. |
| `orderId`/`entityKey` | Business key of the entity | Multiple events may share a key; only the final projection state is unique per key. |
| `version` | Update sequence **of an entity** | For the same key, a higher version represents newer state if the publisher guarantees monotonically increasing versions. |
| `eventTime` | Timestamp when event originated at the source | Used for event-time windows; do not assume it equals version or delivery order. |
| `ingestTime` | Timestamp when the system ingested the event | Used for latency observation; does not prove which event is newer. |
| `schemaVersion` | Payload structure version | Used to pick schema/deserializer; does **not** replace business version. |
| `source`/`partition`/`offset` | Source and read position | Offsets usually define order only within a partition, not global order. |

Key normalization must also be agreed upon: is it case-sensitive, whitespace-trimmed, Unicode-normalized, and are `null`/empty strings allowed? For instance, are `"ORDER-7"` and `" order-7 "` treated as one key or two? The answer must be decided in the data contract and tested at the normalization step.

**Choose the right data model:** For an **append-only event log** like `ItemPurchased`, each valid event typically must be applied exactly once by `eventId`; keeping only the highest version would drop transactions. For a **snapshot/update** like `OrderBalanceChanged`, a higher-version value can overwrite an older one. This lesson uses an **entity snapshot** model to illustrate the reducer; testing additive event aggregation is discussed separately.

## 3. Invariants to Maintain on Every Run

Before implementing, write down explicitly what must always hold. A snapshot pipeline typically has the following invariants:

1. **Key uniqueness:** the final projection contains at most one state per `entityKey`.
2. **No version regression:** the accepted version for a key never decreases when an older update arrives.
3. **Idempotency:** re-applying the exact same immutable event does not change the final state or aggregation.
4. **Observable conflicts:** two different values for the same `(entityKey, version)` must emit a conflict signal rather than silently picking by arrival order.
5. **Reproducible results:** if versions for a key are consistent and all are observed, permuting arrival order must not alter the final snapshot.
6. **No dropped records:** excluded or quarantined records must have reasons and counters; input counts must reconcile with outcome groups per the chosen policy.

Invariant #5 has a **condition**: if two events share the same version with conflicting payloads, picking the first value and keeping it depends on arrival order. The right policy must report an error, quarantine, or apply a pre-defined deterministic resolution rule; tests must not assume every dataset converges if the contract has not defined reconciliation.

## 4. Building a Golden Cases Table

For each case, start from an isolated initial state so tests stay independent. Suppose events have fields `(eventId, key, version, amountCents)`; money uses **integer smallest units** to avoid floating-point discrepancies.

| Case | Initial State | Incoming Event | Expected Outcome |
| --- | --- | --- | --- |
| T01 — first seen | Empty | `(E1, A, 1, 100)` | Create `A -> (v1, 100)`; `APPLIED`. |
| T02 — identical retry | After T01 | Replay exact `E1` | `DUPLICATE_EVENT`; state stays `(v1, 100)`. |
| T03 — newer version | `A=(v1,100)` | `(E2, A, 2, 150)` | `APPLIED`; state becomes `(v2,150)`. |
| T04 — stale arrival | `A=(v2,150)` | `(E3, A, 1, 100)` | `STALE`; does not regress to v1. |
| T05 — same version, different payload | `A=(v2,150)` | `(E4, A, 2, 999)` | `VERSION_CONFLICT`; report error and keep state until reconciled. |
| T06 — duplicate ID, changed payload | Already saw `(E2,A,2,150)` | `(E2, A, 2, 151)` | `EVENT_ID_COLLISION`; must not be treated as a valid retry. |
| T07 — same version, same value | `A=(v2,150)` | `(E5, A, 2, 150)` | `REDUNDANT_VERSION` per projection policy; no state change. |
| T08 — multiple keys | `A=(v2,150)` | `(E6, B, 1, 200)` | B is updated, A stays unchanged. |
| T09 — version gap | `A=(v1,100)` | `(E7, A, 3, 170)` | Follow policy: snapshot may accept v3; event-log requiring contiguous v2 may buffer or report missing. |
| T10 — invalid key | Any | `key=null` or empty | Validation fails/quarantined, no `null` key group created. |

A golden table is useful only when it records **input**, **expected snapshot**, **expected result code**, **error/quarantine counts**, and the policy under test. Never mark PASS merely because the job did not crash.

## 5. Testing Duplicate Keys: Distinguishing Types of Duplicates

### 5.1. Duplicate Event ID from Retries/Replays

In systems with retries, consumer restarts, or *at-least-once* delivery, the same message can be read multiple times. This is **duplicate delivery**, not necessarily bad source data. To prove idempotency, tests must demonstrate:

- Re-reading an identical event preserves the state; duplicate counters increment per policy.
- Re-reading an event after a restart/checkpoint still does not apply a second update.
- Two messages with the same `eventId` but different payloads are flagged as **ID collision**.
- Dedup keys are not lost simply due to an in-memory reset; if a TTL/window is used, state the guarantee boundaries when an event is resent after the TTL expires.

For example, in a money-summing pipeline: receiving transaction `E9` worth 100 twice and increasing the total by 200 is a bug. Deduplicating by `orderId` is also wrong if one order has multiple distinct transactions. Use an appropriate key such as `eventId` or a business idempotency key.

### 5.2. Duplicate Business Keys Are Normal in Update Streams

Two updates `(E10, A, v1, 100)` and `(E11, A, v2, 150)` share `A` but are not duplicates. Calling `Stream.distinct()` on the whole record treats them as distinct; calling `distinct()` on `orderId` and keeping the first record could drop v2. To get the latest snapshot, the reducer must compare versions and handle version ties.

In Java, the snippet below exhibits behavior that should be tested deliberately:

```java
// When two elements share a key, toMap without a merge function throws
// IllegalStateException. This is a useful signal to detect duplicate keys
// if the contract requires each key to appear only once in a batch.
Map<String, Order> unique = orders.stream()
    .collect(Collectors.toMap(Order::id, Function.identity()));
```

`(oldValue, newValue) -> newValue` is a common merge function, yet it picks the **later-arriving record**, making it unsuitable as a policy for picking the newest version when input lacks a stable order. In parallel streams, never rely on encounter order or collector merge order to resolve business conflicts. If merging with `toMap`, the merge function must have appropriate algebraic properties, yield order-independent results on valid data, and have an error-reporting strategy for conflicts.

### 5.3. Duplicate Join Keys Produce Unexpected Extra Rows

Suppose `orders` has one row for `orderId=O1`, while `customers` has two rows for `customerId=C1`. Joining on `customerId` can multiply O1 into two rows; post-join total revenue doubles even though the original order input was valid.

Cardinality testing must verify whether one side of a join is truly unique by key. For valid one-to-many relationships, test based on the expected count/structure of the relationship rather than mechanically enforcing a one-to-one rule.

```sql
-- Run against a table expected to be unique by logical key.
SELECT customer_id, COUNT(*) AS occurrences
FROM customers_snapshot
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

Combine pre/post-join counts, key sets, null/missing rows, and total monetary sums to detect join duplication. When key normalization could introduce collisions, test both raw and normalized values.

## 6. Testing Out-of-Order Events: Arrival Order Differs from Business Order

Arriving earlier does not mean an event is newer in business terms. Event `A,v2` can arrive before `A,v1` due to retries, network paths, multiple consumers, CDC snapshots, or rebalances.

```mermaid
sequenceDiagram
    participant Source as Source
    participant Pipe as Pipeline
    participant State as Projection
    Source->>Pipe: A, version 2, amount 150
    Pipe->>State: Write A = (v2,150)
    Source-->>Pipe: A, version 1, amount 100 (arrives late)
    Pipe->>State: Compare version: v1 < v2, ignore stale update
    Note over State: Keep A = (v2,150)
```

Two mandatory scenarios to compare:

| Arrival Order | Naive `state[key] = record` Assignment | **Higher Version Wins** Policy |
| --- | --- | --- |
| v1 then v2 | Ends at v2 | Ends at v2. |
| v2 then v1 | **Wrong:** ends at v1 | Ends at v2; v1 classified as `STALE`. |

Beyond two simple permutations, test `v3, v1, v2`, multiple interleaved keys, the same key spanning multiple restarts, gaps in versions, and messages arriving late after dedup state TTL expires.

**Do not equate version with timestamp.** Producer clocks can skew; timestamps can collide; messages can be backfilled. If a business version is monotonically increasing, prefer comparing versions rather than using `eventTime` or `System.currentTimeMillis()` to pick the latest snapshot. When no reliable version exists, define an alternative ordering source (such as per-key source offset/sequence) along with its guarantee limits.

### Out-of-Order Events in Streaming Windows

In event-time windows, an event with an older `eventTime` can arrive after a newer one. Windowing requires dedicated tests for `watermark`, `allowed lateness`, window closure, late-event output, and result update mechanisms. For example, the 10:00–10:05 revenue window has closed, and a transaction with eventTime 10:03 arrives later: the system must execute the published policy (drop with accounting, side output, or retract/update results) without silently losing rows.

Distinguish two types of ordering clearly:

- **Entity state order:** version/sequence per `entityKey`, preventing stale updates from overwriting newer ones.
- **Event time order:** event time/watermark, determining window assignment and late-data handling.

A pipeline can handle version ordering correctly while still miscalculating windows due to watermark configuration. Both axes must be tested.

## 7. Testing Version Conflicts and Reconciliation Policies

“Version conflict” has multiple meanings. In record-level testing, three forms are particularly important:

| Scenario | Signal | Sensible Policy |
| --- | --- | --- |
| Stale version | `incoming.version < current.version` | Ignore/quarantine as `STALE`, depending on whether historical audit events are needed. |
| Same `(key,version)` and same business value | Two events with different eventIds carrying equivalent state | Treat as redundant or report duplicate per policy; emit no extra side effects. |
| Same `(key,version)` but different business value | Two sources or writers produced conflicting revisions | Detect `VERSION_CONFLICT`, block automatic update, and record evidence. |
| Same `eventId` with altered content | Producer reused an ID or data was modified | `EVENT_ID_COLLISION`, investigate source, do not accept as a replay. |
| Version jumps `v1 -> v3` | Missing v2 or source sends spaced snapshots | Snapshot model may accept; delta model requiring continuity must buffer or report gap. |

You cannot arbitrarily apply `last-write-wins` based on arrival time to resolve two payloads with the same version, because outcomes change depending on message delivery. Nor should you blindly take `max(version)` while ignoring **two different values with the same version**: `max` does not uniquely identify a single record. Only use tie-breakers like `(version, sourcePriority, eventId)` when business truly allows it, with explicit, worker-consistent rules and conflict tests.

For concurrent updates to the same stored record, test **optimistic locking**. For example, a table row currently has `version=7`:

```sql
UPDATE orders_projection
SET amount_cents = :newAmount,
    version = :newVersion
WHERE order_id = :orderId
  AND version = :expectedVersion;
```

When two writers both read `expectedVersion=7` and attempt to update to 8: the system must ensure the update is atomic so only one writer succeeds (`affectedRows=1`); the other receives `affectedRows=0` and must re-read, retry in a controlled way, or report a conflict. You cannot do an unconditional `SELECT` followed by `UPDATE` and expect single-threaded tests to catch lost updates.

## 8. Implementing a Minimal Reducer for Java Testing

The following example uses Java 17+, `record`, and Java Collections. It is a **snapshot** reducer: an entity holds one current `amountCents` value. It tracks `eventId` to detect replays, uses version to pick snapshots, and returns result codes instead of silently swallowing errors.

Place the code in `src/main/java/example/processing/VersionedReducer.java`:

```java
package example.processing;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class VersionedReducer {
    public record Event(
            String eventId,
            String entityKey,
            long version,
            Instant eventTime,
            long amountCents) {

        public Event {
            if (eventId == null || eventId.isBlank()
                    || entityKey == null || entityKey.isBlank()
                    || eventTime == null || version < 1) {
                throw new IllegalArgumentException("Invalid event identity/version/time");
            }
        }
    }

    public record Snapshot(long version, long amountCents) { }

    public enum Result {
        APPLIED,
        DUPLICATE_EVENT,
        EVENT_ID_COLLISION,
        STALE,
        REDUNDANT_VERSION,
        VERSION_CONFLICT
    }

    private final Map<String, Event> seenEvents = new HashMap<>();
    private final Map<String, Snapshot> snapshots = new HashMap<>();

    public Result accept(Event incoming) {
        Objects.requireNonNull(incoming, "incoming");

        // Check event ID before version to detect reused IDs.
        Event first = seenEvents.putIfAbsent(incoming.eventId(), incoming);
        if (first != null) {
            return first.equals(incoming)
                    ? Result.DUPLICATE_EVENT
                    : Result.EVENT_ID_COLLISION;
        }

        Snapshot current = snapshots.get(incoming.entityKey());
        if (current == null || incoming.version() > current.version()) {
            snapshots.put(incoming.entityKey(),
                    new Snapshot(incoming.version(), incoming.amountCents()));
            return Result.APPLIED;
        }
        if (incoming.version() < current.version()) {
            return Result.STALE;
        }
        return incoming.amountCents() == current.amountCents()
                ? Result.REDUNDANT_VERSION
                : Result.VERSION_CONFLICT;
    }

    public Map<String, Snapshot> snapshot() {
        return Map.copyOf(snapshots);
    }
}
```

**Scope of the example:** the reducer keeps state in RAM, runs single-threaded, and compares business payloads via `amountCents`; it is not a production implementation for multi-threaded consumers, does not persist dedup state durably, and does not provide transactional side effects. In production, you must define all fields included in comparison, persist state/dedup as needed, partition properly by key, use atomic updates, and coordinate checkpoints/offsets with written outputs. The reducer also does not enforce contiguous versions because it models snapshots rather than a delta log.

## 9. JUnit 5 Tests Verifying Retries, Reordering, and Conflicts

Put the tests in `src/test/java/example/processing/VersionedReducerTest.java`. The project needs JUnit Jupiter in its test dependencies and an appropriate test runner configuration. Each test creates a fresh reducer so state never leaks between cases.

```java
package example.processing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import java.util.Map;
import org.junit.jupiter.api.Test;

class VersionedReducerTest {
    private VersionedReducer.Event event(String id, long version, long amount) {
        return new VersionedReducer.Event(
                id, "order-42", version,
                Instant.parse("2026-01-01T00:00:00Z").plusSeconds(version),
                amount);
    }

    @Test
    void replaySameEventMustNotChangeState() {
        VersionedReducer reducer = new VersionedReducer();
        var e1 = event("E1", 1, 100);

        assertEquals(VersionedReducer.Result.APPLIED, reducer.accept(e1));
        assertEquals(VersionedReducer.Result.DUPLICATE_EVENT, reducer.accept(e1));
        assertEquals(Map.of("order-42", new VersionedReducer.Snapshot(1, 100)),
                reducer.snapshot());
    }

    @Test
    void outOfOrderVersionsMustConvergeToNewestSnapshot() {
        var v1 = event("E1", 1, 100);
        var v2 = event("E2", 2, 150);

        VersionedReducer inOrder = new VersionedReducer();
        inOrder.accept(v1);
        inOrder.accept(v2);

        VersionedReducer reversed = new VersionedReducer();
        reversed.accept(v2);
        assertEquals(VersionedReducer.Result.STALE, reversed.accept(v1));

        assertEquals(inOrder.snapshot(), reversed.snapshot());
        assertEquals(new VersionedReducer.Snapshot(2, 150),
                reversed.snapshot().get("order-42"));
    }

    @Test
    void sameVersionWithDifferentValueMustBeReported() {
        VersionedReducer reducer = new VersionedReducer();
        reducer.accept(event("E2", 2, 150));

        assertEquals(VersionedReducer.Result.VERSION_CONFLICT,
                reducer.accept(event("E3", 2, 999)));
        assertEquals(new VersionedReducer.Snapshot(2, 150),
                reducer.snapshot().get("order-42"));
    }

    @Test
    void reusedEventIdWithChangedPayloadMustBeRejected() {
        VersionedReducer reducer = new VersionedReducer();
        reducer.accept(event("E2", 2, 150));

        assertEquals(VersionedReducer.Result.EVENT_ID_COLLISION,
                reducer.accept(event("E2", 2, 151)));
        assertEquals(new VersionedReducer.Snapshot(2, 150),
                reducer.snapshot().get("order-42"));
    }

    @Test
    void equivalentSnapshotFromDifferentEventIsRedundant() {
        VersionedReducer reducer = new VersionedReducer();
        reducer.accept(event("E1", 1, 100));
        assertEquals(VersionedReducer.Result.REDUNDANT_VERSION,
                reducer.accept(event("Eother", 1, 100)));
    }

    @Test
    void missingBusinessKeyMustFailValidation() {
        assertThrows(IllegalArgumentException.class,
                () -> new VersionedReducer.Event("E1", "", 1, Instant.now(), 100));
    }
}
```

Assertions focus on **outcomes and event classification**. The out-of-order test intentionally does not require identical `Result` sequences: receiving v1 first yields `APPLIED`, whereas receiving v1 after v2 yields `STALE`; the invariant is the final snapshot. Conversely, conflict cases must verify the conflict signal and ensure no silent overwrite occurs.

## 10. Advanced Testing with Properties and Permutations

Fixed fixtures are readable, yet they do not cover all combinations. With conditional event generators, we can verify *properties*:

| Property | Data Generation Strategy | Assertion |
| --- | --- | --- |
| **Idempotency** | Generate N distinct event IDs; interleave exact copies of each event | Final snapshot unchanged; duplicate count increments appropriately. |
| **Permutation invariance** | Updates to the same key with unique versions; randomly shuffle order | Final snapshot holds the highest version and its corresponding payload. |
| **Isolation by key** | Interleave two update streams for keys A and B | State of A is unaffected by events targeting only B. |
| **No downgrade** | Generate non-negative versions, deliver smaller versions later | Applied version never decreases. |
| **Conflict detection** | Deliberately create two distinct payloads for the same `(key,version)` | At least one conflict result/record appears per policy; not treated as consistent data. |
| **Event ID integrity** | Keep ID identical while altering one event's payload | ID collision signal emitted and no side effect from conflicting copy. |
| **Replay after restart** | Persist state/dedup, restart, replay committed events | Results do not grow/duplicate; recovered state matches pre-restart state. |

Property-based testing (e.g., jqwik or custom seeded generators) should log the `seed`, minimal input list, and emission order for reproducing failures. For small N, enumerate all permutations; for large N, sample using a fixed seed. Do not apply permutation invariance to **non-commutative cumulative events**, sequence-dependent updates, or datasets containing conflicts without a deterministic resolution policy.

A complementary strategy is **metamorphic testing**: run the pipeline with original input, then rerun with added duplicates, shuffled order within contract bounds, different batch splits, or varied worker counts. Compare business results and invariants rather than relying on completion times or unguaranteed output order.

## 11. Distinguishing Batch, Streaming, and Distributed Testing

### 11.1. Batch with Java Collections and Stream API

Batch jobs can control input order, so tests should intentionally force reversed-order runs, post-join duplicates, and files with multiple records sharing a key. A pipeline using `groupingBy(Order::id)` should verify the element count in each group; one using `toMap` must confirm the merge policy matches a clear contract. When selecting the latest version, never use `(a,b)->b` as a default merge for unordered inputs.

For instance, a post-join revenue test must catch a duplicate row in a reference table. Check at least count/unique key count, rejected record count, and pre/post-join monetary sums per business rules. Output row counts *do not always equal* input row counts because of filters and aggregations, so invariants must reflect each transformation step explicitly.

### 11.2. Streaming and Event-Time Windows

Simulate scenarios: duplicates resent after ACK timeout; v2 arriving before v1; an event arriving past the watermark; consumer restarting before/after a checkpoint; events emitted to sink before committing offsets; backpressure causing queue growth; state TTL expiring before a duplicate returns. For windows, check **final results, late-event handling, and re-emitted updates**, not just the first rows arriving at the sink.

*At-most-once*, *at-least-once*, and *exactly-once* guarantees depend on the combined scope of source, state, checkpoint, and sink. Never infer “end-to-end exactly-once” solely from consumer settings. When a sink does not support transactions/atomic commits, use idempotent writes or an equivalent mechanism and test crashes right at commit boundaries.

### 11.3. Distributed Processing, Partitions, and Concurrency

Ordering is usually maintained only within a single partition or a key-partitioned stream. If the same `entityKey` is routed across multiple partitions inconsistently, two workers can write the same state in different orders. Test:

- Whether partitioning routes updates for the same key to the same processor.
- Whether rebalances, scale-out/scale-in, and task retries preserve version and dedup invariants.
- Whether two writers competing on the same version are serialized/reconciled via transactions or compare-and-swap.
- Whether checkpoints/state are persisted and restored accurately when a worker is killed between read and write.
- Whether conflict, duplicate, and stale metrics aggregate without undercounting or double-counting during retries.

In the reducer example above, `HashMap` is **not safe for concurrent updates**. Never invoke `accept` concurrently from multiple threads and treat single-threaded unit tests as proof of correctness. Concurrency tests must run against the application's actual state store and atomic write methods; use barriers/latches to actively provoke contention and assert only one version wins per policy.

## 12. Testing Schema Versions and Backward Compatibility

Business `version` and `schemaVersion` need separate test suites. Suppose schema v1 has required `amountCents`; schema v2 adds `currency` with a specified default. Can a new consumer read stored v1 data? Can an older still-running consumer read data written by a new producer? Verify against the compatibility rules of the actual serialization format/schema registry rather than assuming every added field is bidirectionally compatible.

Basic compatibility matrix:

| Writer | Reader | Test Case |
| --- | --- | --- |
| Schema v1 | Reader v1 | Baseline case; normal deserialization and validation. |
| Schema v1 | Reader v2 | Historical data replay, default values, and new-field semantics. |
| Schema v2 | Reader v1 | Ability to ignore new fields or reject cleanly, per format/contract. |
| Invalid Schema v2 | Reader v2 | Missing fields, wrong types, illegal nulls, precision errors. |

In particular, test duplicate `eventId` payloads encoded with different **schema encodings**: decide whether event equivalence is evaluated on normalized business payloads or raw bytes. If a schema change alters value interpretation, the same business `version` can become a conflict even when deserialization succeeds.

Framework, connector, and JDK versions must also be verified before deployment because they can alter serializers or state formats. That is **environment compatibility testing**, distinct from picking an entity's latest version; both can affect replay/checkpoint viability.

## 13. Building Repeatable Integration Tests

An end-to-end integration test should follow this sequence:

1. **Clean, isolated initialization:** create dedicated topics/tables/state per test case, choose a fixed seed, specific schema version, and mock time if needed.
2. **Feed golden input:** include originals, duplicates, reordered events, late events, version gaps, and at least one intentional conflict.
3. **Trigger controlled failures:** restart consumers, kill workers after sink writes but before offset commits, trigger rebalance/scaling where relevant.
4. **Wait for bounded completion:** e.g., watermark passes window end, all target offsets consumed, or batch finishes; avoid fixed `sleep` as the sole condition.
5. **Reconcile state and outputs:** query per-key snapshots, final versions, totals, dedup/stale/conflict/quarantine counts, audit logs, and DLQs.
6. **Rerun/replay:** feed the same events again, verify idempotency across restarts, and confirm the sink triggers no unexpected side effects.
7. **Archive evidence:** inputs, expected output, actual output, seed, timestamps, offsets, app/schema versions, checkpoint config, and relevant logs/metrics.

Only use the system clock for measuring elapsed time, timeouts, and lateness when genuinely required; for version or window decision logic, use a **controllable clock** or fixed `eventTime` data to prevent flaky tests. Each run should carry a run ID to separate metrics across test cases.

## 14. PASS/FAIL Criteria and Post-Deployment Observability

| Metric / Reconciliation | Test Expectation | When It FAILS |
| --- | --- | --- |
| `duplicates_detected` | Matches exact replay count planted in fixture | Duplicates cause extra side effects or go unrecognized per policy. |
| `stale_events` | Older versions recognized without overwriting newer snapshot | State version regresses or metrics skew after reordering. |
| `version_conflicts` | Catches every `(key,version)` pair with differing payloads in received scope | Conflicts are silently merged. |
| `event_id_collisions` | Same ID with different content quarantined/errored | Conflicting payload is treated as a normal retry. |
| `output_invariants` | Key count, sums, counts, join cardinality match golden dataset | Data is duplicated or dropped. |
| `replay/restart` | State and side effects remain intact after restart/reprocess per contract | Double count, lost write, or non-convergent replay. |
| `late_events` | Matches watermark/allowed-lateness policy | Late events are dropped silently or misapplied to windows. |
| `concurrent_writes` | Competing updates resolved via atomic policy | Lost updates or multiple writers succeed against contract. |

In production, monitor duplicate, stale, and conflict rates by source/topic/schema version; consumer lag, state size, TTL expirations, checkpoint failures, retry rates, and DLQ volume. A small duplicate rate may be normal under at-least-once delivery; **alert thresholds** should reflect real baselines. Conversely, ID collisions and version conflicts may require halting updates for the affected keys because they directly threaten data correctness.

## 15. Common Mistakes and How to Design Tests to Catch Them

| Mistake | Why It Is Wrong | Test You Should Have |
| --- | --- | --- |
| Using `distinct()` on whole records to deduplicate transactions | Duplicate by business key and duplicate by event ID have different meanings | Same `eventId` altered payload; same key different eventId; multiple valid events per key. |
| Using `(old, new) -> new` as default merge | Result depends on input arrival order | Reverse `v1,v2` to `v2,v1`; run batch/parallel if supported. |
| Checking outputs only on sorted inputs | Does not reflect retries and out-of-order delivery | Permute `v3,v1,v2`, interleave keys, and restart. |
| Picking `max(version)` while ignoring payload | Misses two conflicting records sharing the same version | Two events with different IDs, same version, different values. |
| Using `eventTime` as update version | Clocks can skew, backfills can be old, multiple events share timestamps | Reverse timestamp vs. version; same timestamp different contents. |
| In-memory dedup yet claiming restart safety | Restart loses set of seen events | Write output, restart, replay old event. |
| Verifying snapshot correctness but ignoring side effects | DB is right while email/notification/sink fires twice | Replay around commit boundaries and count side effects. |
| Testing only on one worker | Misses races and partition skew | Two writers using barriers; rebalance and scaling tests. |
| Using business version to gauge schema compatibility | Same entity revision can still fail encoding deserialization | Multi-version writer/reader matrix and historical replay. |

## 16. Self-Assessment Practice Exercise

**Scenario:** An inventory system ingests stock changes from two Kafka workers, updates the `inventory_snapshot` table, and builds reports. Input records `(eventId, sku, version, quantity)` are:

```text
I1, SKU-9, 1, 10
I2, SKU-9, 3, 7
I1, SKU-9, 1, 10   # replay
I3, SKU-9, 2, 8    # stale compared to v3
I4, SKU-9, 3, 99   # conflict with v3
I5, SKU-8, 1, 5
I2, SKU-9, 3, 77   # same eventId but different payload
```

Answer and verify with tests:

1. What are the expected states of `SKU-9` and `SKU-8` under a snapshot policy “higher version wins; same version with different value gets quarantined”? List the result code for each input.
2. If reordered to `I3, I2, I1` (omitting conflict records), does the final state change? Why can the sequence of result codes differ?
3. If `quantity` is an **incremental/decremental delta** rather than an absolute snapshot, is picking only the highest version still valid? Which golden data and invariants must change?
4. If `I2` was written to the database and the consumer crashed before committing its offset, how would you test replay safety and an idempotent sink?
5. If `SKU-9` can be processed by two concurrent writers, how must the database version update be made atomic?

**Reference check:** Under the snapshot policy, after I2 `SKU-9=(v3,7)`; replayed I1 is `DUPLICATE_EVENT`; I3 is `STALE`; I4 is `VERSION_CONFLICT`; I5 creates `SKU-8=(v1,5)`; I2 with altered payload is `EVENT_ID_COLLISION`. If the business model is delta-based, discarding v1/v2 simply because v3 is higher drops valid changes: every event ID must be processed exactly once, alongside sequence/gap handling per contract and aggregated reconciliation.

## 17. Summary

Testing duplicate keys, out-of-order events, and version conflicts means testing **data correctness under the contract**, not just whether the program runs without crashing. In **DATA_PROCESSING**, separate event identity from business keys, separate state versions from timestamps and schema versions, and validate each policy with golden cases, permutation tests, replays, concurrency, and recovery tests. A trustworthy pipeline must produce consistent results for valid data while explicitly detecting and recording conflicting data so downstream state and aggregations are never corrupted.
