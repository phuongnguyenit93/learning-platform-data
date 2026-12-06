# Distinguishing Content Duplicates from Redelivery of the Same Event

In data processing systems, observing two records with identical content **is not enough to conclude that one record is redundant**. Two customers can execute two transactions for the exact same amount, at the same timestamp down to the second, and with the same status. Conversely, **a redelivered event** after a timeout usually retains the same business identifier while differing in delivery timestamp, attempt count, or transport metadata. Deleting by content in the first case loses real data; keeping every copy in the second case artificially inflates revenue, click counts, or inventory levels.

Within the **Deduplication** chapter of the **DATA_PROCESSING** module, this lesson focuses on two independent questions: **“Do two records have the same values?”** and **“Do two records represent the same business event?”**. The answers determine how you design normalization, filtering, transformation, grouping, join, and aggregation pipelines with Java Collections and the Stream API. For batch, streaming, or distributed execution, you must also add key scope, event-retention duration, checkpoints, error handling, and replay-safe output writes.

## 1. Two Different Meanings of “Duplicate”

**Content duplicate** means the selected comparison fields share the same values after applying normalization rules. For example, two rows have the same `customerId`, `amountCents`, and `eventTime`. Comparison scope must be stated explicitly: identical bytes, identical normalized JSON, or identical subset of business attributes?

**Redelivery of the same event** (*redelivery/replay*) means separate deliveries represent **a single event created at the source**. The source typically issues a stable `eventId` for that event. When the system resends due to timeouts, retries, restarts, or log replays, **the original event identity does not change**; `deliveryAttempt`, `receivedAt`, or processing offsets may differ.

| Observed Signal | Content Duplicate | Redelivery of the Same Event |
|---|---|---|
| Primary basis | Values of the chosen comparison fields | Source-guaranteed event identity |
| Example | Two payments both for 120,000 VND | `eventId=evt-81` sent twice after a timeout |
| Could they be two real events? | **Yes** | **No**, if the ID truly identifies a single event uniquely |
| Can payloads differ? | Not in the compared fields | **Yes**, in delivery metadata; if business data differs, check conflicts/versions |
| Safe default handling | Keep both until a business rule says otherwise | Apply the event's effect only once within the committed dedup scope |

A payload `hash` helps locate records with matching content; it **does not automatically become business identity**. Likewise, sharing an `orderId` does not always mean the same event: an order can go through multiple valid events such as `CREATED`, `PAID`, `CANCELLED`, or different update revisions.

## 2. Four Scenarios That Must Be Distinguished

Suppose events use identifying key `(sourceId, eventId)`, and the normalized business payload consists of `customerId`, `amountCents`, `currency`, and `eventTime`.

| Delivery | Event Key | Business Content | Correct Interpretation |
|---|---|---|---|
| A | `(gateway-A, evt-01)` | KH01, 12.00 USD, 10:00 | First sighting of event 01 |
| B | `(gateway-A, evt-01)` | **Same as A** | Likely a redelivery of the same event |
| C | `(gateway-A, evt-02)` | **Same as A** | **Different** event; keep if source guarantees distinct IDs and no other rule applies |
| D | `(gateway-A, evt-01)` | KH01, **15.00 USD**, 10:00 | **Same-ID conflict** or an unmodeled update |
| E | `(gateway-B, evt-01)` | **Same as A** | Different source, usually a distinct event key if IDs are unique per source |

Decisions:

- **A:** accept and apply once.
- **B:** recognize as redelivery; avoid adding or writing the effect again.
- **C:** retain as an independent real transaction. Do not drop solely because its payload equals A.
- **D:** do not silently “take first,” “take last,” or sum both. Requires a conflict rule or an event contract with `revision`/`sequence`.
- **E:** do not treat as duplicating A when identity is scoped per source.

If a producer replays **the same business operation yet issues a new `eventId`**, looking only at `eventId` will miss it. Fix the source contract to preserve the original ID, or use a source-guaranteed **business operation key / idempotency key**. Constructing a key yourself from `(customerId, amountCents, timestamp)` can accidentally merge two independent transactions.

### Practical Scenario: User Clicks Pay Twice

Two clicks on the same button can produce two requests for the same amount. If the system supplies a **stable idempotency key for a single payment intent**, two retries of *that same intent* can be handled as one operation. If the user intentionally creates **two separate orders**, two equal amounts must still be recorded separately. You cannot decide based on amount or time interval unless the business contract defines that behavior.

## 3. Identifying Scope: How Do Event, Operation, and Entity Keys Differ?

Three common key types have distinct scopes:

| Key | Represents | Example | Common Pitfall |
|---|---|---|---|
| **`eventId`** | One event emitted by a producer | One emission of `PaymentCaptured` | Producer must preserve ID on redelivery |
| **`businessOperationId`** | One business operation or intent | A charge request with an idempotency key | One operation may emit **multiple valid events** |
| **`entityId`** | An object updated multiple times | `orderId` | All changes to the same order are **not** duplicates |

For example, `orderId=O1` can emit:

```text
event=evt-10, order=O1, type=ORDER_CREATED, revision=1
event=evt-11, order=O1, type=ORDER_PAID,    revision=2
event=evt-11, order=O1, type=ORDER_PAID,    revision=2  // redelivery
event=evt-12, order=O1, type=ORDER_REFUNDED,revision=3
```

Deduplicating by `orderId` loses the payment and refund events. Deduplicating by event ID removes only the redelivery of `evt-11` if ID stability is guaranteed. If one event can have multiple revisions by design, identity may require `(sourceId, eventId, revision)` **or** a dedicated state-update mechanism; never change keys arbitrarily without understanding the producer.

### Uniqueness Scope of Keys

An ID is useful only when you know **where it is unique**:

- `eventId` unique system-wide: key needs only `eventId` if the source genuinely commits to it.
- ID unique **within a producer**: use `(producerId, eventId)`.
- ID unique per tenant: requires `(tenantId, eventId)`, optionally plus `sourceId` per contract.
- ID reusable after a period or counter reset: requires an appropriate namespace/epoch/version.

Do not use Kafka offsets as business IDs in place of `eventId`: an offset identifies **a record's position within a topic/partition**, whereas a business operation can be published at another position upon retry or topic migration. Offsets remain useful for checkpoints and detecting replays of **the same log position** within a specific scope.

## 4. Comparing Content Properly Without Accidental Deletion

Content can match at several levels:

1. **Byte-for-byte:** payload bytes match. Two semantically identical JSON objects with different field ordering or whitespace can differ byte-for-byte.
2. **Structural:** parse JSON and compare specified fields; serialization, `null`s, numbers, and field types must agree.
3. **Semantic:** normalize units, locale, timestamps, and identifiers per contract before comparing. For instance, `12.0 USD` and `12.00 USD` represent the same amount after normalizing to cents.

Still, **semantic content equality does not prove the same event**. Two independent transactions can share every observed business field. Therefore, fingerprints/hashes can help **flag cases worth checking** or verify conflicts on the same ID, while decisions to drop events must rest on identity and business policy.

A few precautions:

- Choose **stable fields belonging to the business payload**. `receivedAt`, `deliveryAttempt`, and `traceId` can change on each redelivery and must not be used to check business content equivalence.
- A hash is only a fingerprint; **collisions are possible**. For critical data, compare normalized content or use extra verification/reconciliation when hashes match.
- Same `eventId` with differing hashes may signal a producer bug, unversioned payload edits, or inconsistent normalization across nodes.
- Avoid building fingerprints via undelimited string concatenation: `("ab","c")` and `("a","bc")` look identical when concatenated directly. When hashing, use a canonical schema representation with explicit field boundaries/lengths and versioning.
- For JSON mixing numbers and strings, distinguish `"12"` from `12` unless the schema equates them. For money, normalize units before comparing.

## 5. Java 17: Classifying First Occurrence, Redelivery, and Identity Conflict

This example uses `record` types to store **normalized payloads** and a stable event key. The source is assumed to guarantee that each `(sourceId, eventId)` pair identifies exactly one event and **never mutates its business payload**. `receivedAt` and `deliveryAttempt` are transport metadata and **do not** participate in checking business-content duplication.

### 5.1. Data Types

```java
import java.time.Instant;

record PaymentPayload(
    String customerId,
    long amountCents,
    String currency,
    Instant eventTime
) {}

record PaymentEvent(
    String sourceId,
    String eventId,
    PaymentPayload payload,
    String deliveryAttempt,
    Instant receivedAt
) {}

record EventKey(String sourceId, String eventId) {}

sealed interface DedupDecision
    permits FirstOccurrence, Redelivery, IdentityConflict {}

record FirstOccurrence(PaymentEvent event)
    implements DedupDecision {}

record Redelivery(EventKey key, String deliveryAttempt)
    implements DedupDecision {}

record IdentityConflict(
    EventKey key,
    PaymentPayload original,
    PaymentPayload incoming
) implements DedupDecision {}
```

### 5.2. Classifier Over a Finite Set

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class PaymentDeduplicator {
    private PaymentDeduplicator() {}

    static void validate(PaymentEvent event) {
        if (event == null
                || event.sourceId() == null
                || event.sourceId().isBlank()
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.payload() == null) {
            throw new IllegalArgumentException("Missing event identity/payload");
        }

        PaymentPayload p = event.payload();
        if (p.customerId() == null || p.customerId().isBlank()
                || p.currency() == null || !"USD".equals(p.currency())
                || p.eventTime() == null || p.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid canonical payment");
        }
    }

    static List<DedupDecision> classify(List<PaymentEvent> input) {
        Map<EventKey, PaymentPayload> seen = new HashMap<>();
        List<DedupDecision> decisions = new ArrayList<>(input.size());

        for (PaymentEvent event : input) {
            validate(event);
            EventKey key = new EventKey(
                event.sourceId(), event.eventId());
            PaymentPayload previous = seen.putIfAbsent(
                key, event.payload());

            if (previous == null) {
                decisions.add(new FirstOccurrence(event));
            } else if (Objects.equals(previous, event.payload())) {
                decisions.add(new Redelivery(
                    key, event.deliveryAttempt()));
            } else {
                decisions.add(new IdentityConflict(
                    key, previous, event.payload()));
            }
        }
        return List.copyOf(decisions);
    }
}
```

Key points to read carefully:

- `seen` is keyed by **event identity**, not payload. Two events with different IDs and identical payloads produce **two `FirstOccurrence` decisions**.
- Same key and same `PaymentPayload` produce `Redelivery`; differing `receivedAt` or `deliveryAttempt` **does not turn it into a new event**.
- Same key with differing business payload produces `IdentityConflict` for separate handling; never double-add or silently overwrite.
- `record.equals` compares every field in `PaymentPayload`. The example intentionally uses normalized `long amountCents` and `Instant`; it does not compare locale-formatted money strings or raw JSON.
- The `seen` state persists **only within a single invocation**. It classifies a finite set in `List` encounter order; it offers no dedup guarantees across batches/jobs or after restarts.
- `validate` throws on invalid inputs. When other records must continue processing, place a rejected/quarantine branch **before** the classifier with an explicit error contract.

### 5.3. Example Demonstrating the Two Distinct Phenomena

```java
import java.time.Instant;
import java.util.List;

Instant t = Instant.parse("2026-11-29T10:00:00Z");
PaymentPayload p12 = new PaymentPayload("KH01", 1200L, "USD", t);
PaymentPayload p15 = new PaymentPayload("KH01", 1500L, "USD", t);

List<PaymentEvent> events = List.of(
    new PaymentEvent("gateway-A", "evt-01", p12, "try-1", t),
    new PaymentEvent("gateway-A", "evt-01", p12, "try-2",
        t.plusSeconds(5)),
    new PaymentEvent("gateway-A", "evt-02", p12, "try-1", t),
    new PaymentEvent("gateway-A", "evt-01", p15, "try-3",
        t.plusSeconds(9))
);

List<DedupDecision> result = PaymentDeduplicator.classify(events);
// result[0]: FirstOccurrence(evt-01)
// result[1]: Redelivery(evt-01)          // same event, redelivered
// result[2]: FirstOccurrence(evt-02)     // same content, different event
// result[3]: IdentityConflict(evt-01)    // same ID, different content
```

Under the illustrative contract, only the two first occurrences can contribute to aggregation: `1200 + 1200 = 2400 cents`; the redelivery is not added again, and the conflict must be handled separately. If replaced with `events.stream().distinct()` on `PaymentEvent`, the result differs: the record includes `deliveryAttempt`/`receivedAt`, so both deliveries of `evt-01` can be treated as distinct objects.

The example does not handle refunds, transaction statuses, cancellations, or amending events. When any of those apply, extend the **event model and application policy** rather than just swapping comparison functions.

## 6. Why `distinct()` and `groupingBy(...)` Are Not Enough

In the Java Stream API:

```java
List<PaymentEvent> differentByFullRecord = events.stream()
    .distinct()
    .toList();
```

`distinct()` uses element `equals/hashCode` to determine “identical” records. With `record PaymentEvent`, transport metadata fields also participate. To distinguish event identity, select the right key `(sourceId, eventId)` and handle conflicts rather than assuming `distinct()` knows business invariants.

Grouping for inspection example:

```java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

Map<EventKey, List<PaymentEvent>> byIdentity =
    events.stream().collect(Collectors.groupingBy(
        e -> new EventKey(e.sourceId(), e.eventId())
    ));
```

`groupingBy` lets you **inspect every delivery of the same key**, check content equivalence, detect conflicts, and choose a representative. However, it may keep an entire `List` per key in RAM. For large datasets, aggregate minimal summary info or use an external state store as needed.

### Be Careful With `toMap` and “Keep First Row”

```java
Map<EventKey, PaymentEvent> firstByKey = events.stream().collect(
    Collectors.toMap(
        e -> new EventKey(e.sourceId(), e.eventId()),
        java.util.function.Function.identity(),
        (first, next) -> first
    )
);
```

This keeps the first element per key in an ordered sequential pass, yet **silently drops** all subsequent arrivals, including `IdentityConflict`. If the source can emit conflicting content, this hides bugs. In `parallelStream`, relying on “arrives first” also requires checking encounter order and merge rules. Specify policies explicitly and report conflicts before finalizing a representative.

## 7. Using an Idempotency Key at the Sink: Dedup Must Tie to Side Effects

A pipeline can detect duplicates in RAM and still add revenue twice if it crashes **after writing successfully, before acknowledging processing**:

```text
Receive evt-01 -> validate -> add +1200 to total -> DB commit
                                                  |
                                                  +-- crash before ack
Restart -> receive evt-01 again -> add +1200 -> total is doubled
```

Therefore, “once in effect” processing requires an **idempotent sink** or coordinated state/checkpoint/transaction mechanisms. If the event-marker table and revenue totals reside in **the same database**, they can run in **one transaction**:

```text
BEGIN
  check/insert key (sourceId, eventId) into processed_events
  if key is new and payload is valid:
      write business effect once
  if key already exists:
      compare hash/payload to distinguish replay vs. conflict
COMMIT
ACK source once required durability is reached
```

Example PostgreSQL DDL to establish the key invariant:

```sql
CREATE TABLE processed_events (
    source_id    TEXT NOT NULL,
    event_id     TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_id, event_id)
);
```

This is only **one piece of stateful storage design**: safety requires transactions and conflict-checking writes, plus updating totals/revenue within the same transaction when in the same DB. `payload_hash` aids comparison; for critical cases, retain the ability to inspect raw/canonical payloads to avoid ambiguity from hashing or algorithm changes. A primary key alone **does not** make external side effects (APIs, email, queues, banks) idempotent.

If the sink and dedup state live in separate systems without a shared transaction, use patterns such as **transactional outbox**, upsert by stable key, sinks with idempotency keys, or runtime-supported checkpoints/transactions. Never label a pipeline “exactly-once end-to-end” merely because `HashSet.add` returned `false` on the second call.

### Aggregate Outputs Should Have Stable Identities

For totals per customer and window, the output key can be `(customerId, windowStart, windowEnd, currency)`. On replay or late-event updates, having the sink **upsert by result key** with version/revision is safer than always `INSERT`ing a new total. Yet if upstream state already double-counted, simply upserting the wrong number **does not fix the root cause**; deduplicate or recompute totals accurately before writing.

## 8. Batch: Reconciling Content Duplicates vs. Redelivered Events

For a closed batch file, follow these steps:

1. **Lock input snapshot**: file/manifest, time range, schema version, and record count.
2. **Parse/normalize**: standardize monetary units, convert timestamps to `Instant`, normalize keys per contract, isolate invalid records.
3. **Determine event key**: within what scope does the source guarantee a stable ID?
4. **Group/reconcile by event key**: first occurrence, same key/same payload, same key/different payload.
5. **Report “same content, different ID” separately** as a data-quality signal; **do not drop automatically** without a business rule confirming it is a business duplicate.
6. **Publish clean data and reconciliation stats** once branches succeed; record `runId`/`snapshotId` for safe replay.

Illustrative counters:

```text
input=1000
invalid=10
valid=990
first_occurrence=940
redelivery=45
identity_conflict=5

1000 = 10 + 940 + 45 + 5
```

This balance holds when **each input is classified exactly once in a batch run** and no branch drops records. The metric `content_equal_different_id` is an **overlapping flag**—do not add it into the equation as an independent classification branch: a new event can match another new event in content while still counting under `first_occurrence`.

When processing many large files, key state may exceed RAM. Use **external sort by `(sourceId,eventId)`**, hash partitioning with a consistent version, or a database with unique keys. Partitioning by payload hash can split redeliveries if mutable business metadata changes; partitioning by **event identity** is generally appropriate for redelivery protection.

## 9. Streaming: Dedup Windows and State Retention Duration

In at-least-once streaming, an event can reappear seconds later, hours later, or after job recovery. The deduplicator must retain seen state by key long enough to satisfy **retry/replay commitments**.

### 9.1. TTL Is a Business and Operational Decision

Suppose dedup state retains IDs for 24 hours. An `evt-01` redelivered after **25 hours** may be treated as a new event because its marker expired. In that case, the system **cannot claim unbounded deduplication**. Determine:

- How long producers can retry and consumers can replay old data.
- How long offsets/logs or backfills persist; can historical data be replayed months later?
- Whether TTL uses **processing time**, **event time**, or another mechanism; how do late records affect it?
- Beyond TTL, does the sink have a durable business-level idempotency key to protect side effects?
- When recovering from a checkpoint, are seen-key state and source progress restored compatibly?

**Watermarks** track event-time progress for windows; they **do not prove** all redeliveries have finished. Do not set dedup TTL merely to the reporting window size. An event belonging to a 5-minute window can still be replayed days later.

### 9.2. Keyed State and Partitioning

```text
Producer --> partition by event key --> stateful deduplicator
                                         | first occurrence
                                         +---> aggregate/window --> sink
                                         | replay
                                         +---> metrics
                                         | same ID, different payload
                                         +---> conflict/quarantine
```

In distributed processing, records with the same event key must route to **the same state owner**, or access a consistent marker store with atomic writes. Two workers checking `if (!seen.contains(key))` and writing concurrently can race and double-count. Use atomic `putIfAbsent` in an appropriate store, unique constraints, or checkpointed runtime keyed state.

If multiple partitions emit duplicate events under an incompatible partition key, repartition by `EventKey` before dedup, or use a shared dedup store. On rescale/rebalance, state must migrate properly; redistributing workers while losing seen keys turns old events into “new” ones.

### 9.3. Duplicates in Update and Retraction Data

In **upsert/changelog** streams, the same `entityId` can appear across multiple valid versions. Dropping all subsequent records using `entityId` alone is wrong. Distinguish:

- **Replay of a change event**: same `changeEventId` or same `(entityKey, version)` per contract.
- **New update**: higher version; replace old state rather than adding the full new value onto a current-state sum.
- **Delete/tombstone**: remove the prior contribution from state rather than “ignoring due to duplicate ID.”

If a payment changes from 1000 cents to 1500 cents, current total must increase by **500 cents**, or be recomputed from state; adding 1500 onto 1000 is wrong. If the dataset is an append-only ledger with separate adjustment entries, model **compensating events** rather than assuming in-place updates. These semantics must be defined before deduplication.

## 10. Same-ID Conflicts: How to Handle Them

When `EventKey` matches while the business payload differs, you cannot safely infer a redelivery:

| Possible Cause | Symptom | Handling |
|---|---|---|
| Producer reused an ID due to bug | Same ID, different transaction/customer | Quarantine and alert producer |
| Payload mutated on retry | Same `eventId`, `amount`/`timestamp` changed | Verify immutability contract; report conflict if violated |
| Schema/normalization change between deliveries | Raw payloads differ while canonical content may match | Interpret using the same rule version; keep raw for traceability |
| Events explicitly support revisions | Same entity/event group, increasing revision | Use version/sequence, apply updates in order |
| Source merges multiple ID streams | IDs unique only per tenant/source | Fix key namespace |

A “keep last” policy works only with **reliable version ordering**. Network arrival order, consumer receive time, or offsets across two partitions do not inherently establish the newest business version. If two records have the same revision yet different content, that remains a conflict to handle per contract.

Record conflict counts, store references to both payloads under security policies, and enable reconciliation. Avoid logging full payment data or unnecessary personal identifiers.

## 11. Techniques and Trade-Offs

| Technique | Best Fit | Pros | Limitations |
|---|---|---|---|
| `HashSet<EventKey>` in batch | Finite data, sufficiently small key set | Simple, fast average lookup | Lost on restart; does not detect conflicting payloads |
| `Map<EventKey, Payload>` | Batches needing replay/conflict classification | Compares payloads per ID | Memory scales with key count |
| External sort by key | Very large batches | Processes out of RAM | I/O cost and requires stable input snapshot |
| Unique key in DB | Multiple consumers, durable idempotency | Atomic constraint at data store | Protects only effects inside the same transaction/design guarantee |
| Keyed state + checkpoint | Streaming with clear partitioning | Handles replay within retention | TTL, rescale, checkpoint, and sink must coordinate |
| Bloom filter | Hints whether key **may have been seen** | Memory-efficient | **False positives** can drop real events if used to drop directly |
| Content hash/fingerprint | Finding identical data, anomaly checks | Useful for data quality | Does not identify events; collision risk |
| Fuzzy similarity | Cleaning human-entered data | Identifies near-duplicate candidates | False matches/errors; requires policy and sometimes manual review |

A Bloom filter can report “seen” for a key that **never actually appeared**; hence for payments, inventory, or critical metrics, never drop a record solely on a positive Bloom signal. Use it as a pre-filter, then confirm against an exact key store. A negative Bloom check in a properly configured filter indicates the key was not yet added, though unsynchronized state/lifecycle must still be accounted for.

## 12. Verifying With Cases That Separate Identity From Content

A dedup test suite that feeds only two completely identical rows will miss the most dangerous bug: **accidentally deleting two genuine events that share identical content**.

| Test Case | Data | Expected Result |
|---|---|---|
| Normal replay | Same `EventKey`, same payload, different `receivedAt` | Applied once, second is `Redelivery` |
| Content duplicate, different ID | Different `eventId`, identical payload | Two `FirstOccurrence` |
| Same ID, different source | `(A, evt-1)` and `(B, evt-1)` | Two events if ID is scoped per source |
| Same ID, different amount | `evt-1`: 1200 then 1500 cents | `IdentityConflict`, do not silently overwrite |
| Events of same entity | `ORDER_CREATED` and `ORDER_PAID` share `orderId` | Both kept per event identity |
| Producer resends with new ID | Same business operation, new ID | Deduplicate only with reliable operation key; else flag missing guarantee |
| Metadata changes | `deliveryAttempt` or trace ID changes | Does not create a new event |
| Representation variance | `12.0` and `12.00` per monetary contract | Compare normalized values, not mechanical text |
| Duplicate after restart | Sink written, crash before ack, replay | Sink does not double-apply effect |
| TTL expired | Replay after retention deadline | Follows committed behavior; do not claim infinite dedup |
| Worker race | Two workers receive same ID concurrently | Only one effect committed if guaranteed |
| Update and delete | Existing `entityId` with new revision/tombstone | Updates or removes prior contribution with right semantics |
| State cost | Millions of keys, one hot key, slow sink | State and backpressure stay within defined bounds |

Example directly verifying decisions from Section 5:

```java
List<DedupDecision> decisions = PaymentDeduplicator.classify(events);

if (decisions.size() != 4
        || !(decisions.get(0) instanceof FirstOccurrence)
        || !(decisions.get(1) instanceof Redelivery)
        || !(decisions.get(2) instanceof FirstOccurrence)
        || !(decisions.get(3) instanceof IdentityConflict)) {
    throw new AssertionError("Event identity classification is incorrect");
}
```

When checking event sums, test **varying batch sizes** and **permuting event order**. With a source containing only payload-identical replays and stable identities, the final unique set must stay identical. When same-ID conflicts exist, “keep first” output can depend on order; a good design flags conflicts instead of silently emitting a seemingly stable sum.

## 13. Operational Observability and Reconciliation

Metrics should have clear scope and definitions:

| Metric | Interpretation |
|---|---|
| `input_attempts` | Transport deliveries received, **may include replays** |
| `unique_event_keys` | Event keys seen for the first time within state scope |
| `redelivery_count` | Deliveries with duplicate key and matching business payload |
| `identity_conflict_count` | Duplicate key with differing canonical payload |
| `content_equal_different_id` | Data quality flag, **not automatically data to drop** |
| `invalid_count{reason}` | Records failing schema, ID, unit, or timestamp validation |
| `dedup_state_entries`, `state_evictions` | Retained key count and evicted keys |
| `replay_age` | Latency from first sighting to redelivery |
| `checkpoint_lag`, `sink_retry_count` | Replay and duplicate-effect risk |

Metrics must not use individual `eventId` or `customerId` values as labels due to high cardinality; use labels like source type, error code, and contract version. Specific IDs can be recorded in controlled logs/traces for investigation, avoiding exposure of personal or sensitive data.

### Sample Deduplication Contract

| Attribute | Illustrative Rule |
|---|---|
| Identity key | `(sourceId, eventId)`; producer does not reuse within published scope |
| Content comparison fields | `customerId`, `amountCents`, `currency`, `eventTime` after normalization |
| Fields ignored in payload comparison | `receivedAt`, `deliveryAttempt`, trace metadata |
| First sighting | Emit event to business processing branch |
| Same ID, same payload | Record replay metric, do not apply effect again |
| Same ID, different payload | Quarantine/conflict; do not auto-pick first/last |
| Different ID, same payload | Retain both as separate events |
| State retention | Equal to or longer than the committed replay horizon; recorded as versioned config |
| Sink guarantee | Idempotent/transactional writes appropriate to effect type |
| Recovery | Seen-key state and source progress restored consistently within runtime scope |
| Reconciliation | Classify first/replay/conflict/invalid with counters and run metadata |

## 14. Self-Check Questions

1. Two transactions have different `eventId`s yet the same customer, amount, and millisecond timestamp. Why should you **not** drop one by default?
2. The same `eventId` is redelivered with a new `receivedAt`. Which field should identify the event, and which only tracks the delivery attempt?
3. Why is `Stream.distinct()` on a Java record containing `deliveryAttempt` not equivalent to deduplicating by event ID?
4. An `orderId` has three events: `CREATED`, `PAID`, `REFUNDED`. How would deduplicating by `orderId` go wrong?
5. Same `eventId` yet `amount` changes. When is that a conflict, and when is it a valid versioned update?
6. Why does a 24-hour state TTL fail to protect against a replay one week later?
7. After sink commit, the consumer crashes before ack; what contract is needed to avoid adding funds a second time?
8. A Bloom filter reports a key as seen. Why must you not use that result directly to drop a financial transaction?
9. In distributed processing, what happens if two deliveries of the same event route to two workers that do not share state?
10. In batch reconciliation, why must `content_equal_different_id` not be added to `redelivery_count`?

**Conclusion:** “content duplicate” is a relationship between **values**, whereas “redelivered event” is a relationship between **deliveries of one event identity**. Design ID keys with the right scope, check normalized content only to verify/flag conflicts, keep distinct real events even when they look identical, and pair deduplication with idempotent writes. Only those decisions keep pipeline aggregations accurate across redeliveries, updates, pagination, batch runs, or distributed execution.
