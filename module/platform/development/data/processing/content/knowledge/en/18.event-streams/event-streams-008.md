# Handling Duplicate, Late, or Out-of-Order Events

In **event stream** pipelines, data rarely arrives exactly once and in strict business order. Producers may retry after timeouts, brokers replay when consumers restart from older checkpoints, network paths reorder earlier events behind later ones, and historical updates can arrive after window reports were already published. Treating every delivery as a brand-new event doubles `COUNT` or `SUM`; assuming "last arrived is newest" can regress state; closing windows the instant the wall clock hits the end time drops valid late arrivals.

Within the **Event Streams** chapter of **DATA_PROCESSING**, this lesson establishes how to detect, classify, and handle **duplicate, late, and out-of-order events** using clear data contracts, Java Collections/Stream API, and streaming principles. The goal is to preserve accuracy across normalization, filtering, transformation, grouping, joins, and aggregation while designing state, event-time windows, watermarks, load regulation, checkpoints, sinks, and verification safe for batch, streaming, or distributed execution.

> **Three independent questions:** (1) Is this **the exact same event** seen earlier? (2) **When did this event occur**, and is it still accepted by its window? (3) If it represents a **state change**, what version is it in the entity's update sequence? Never use a single timestamp or one `distinct()` call to answer all three.

## 1. Distinguish the Three Phenomena Before Fixing Data

| Phenomenon | Definition | Example | Common Mistake |
|---|---|---|---|
| **Duplicate / redelivery** | Multiple receipts representing **one event identity** | `evt-71` redelivered after timeout | Counting revenue twice |
| **Late arrival** | Event whose `eventTime` is older than recorded event-time progress | Event from 10:03 arrives after 10:00–10:05 totals emitted | Dropping valid events or corrupting reports |
| **Out-of-order** | Receipt order differs from required event/change order | Receiving revision 3 before revision 2 | Overwriting newer state with older state |

All three **can occur together**. A redelivery can carry an old event time and arrive past the watermark; an older revision update can arrive before or after other events; two events occurring in the same millisecond **are not automatically the same event**.

Distinguish:

- **Delivery attempt:** one transport transmission delivering a message to a consumer.
- **Business event:** an occurrence emitted by a source with a stable identity.
- **State change:** an event carrying `UPSERT`, `DELETE`, patch, or delta affecting active state.
- **Window contribution:** the value a valid event contributes to a key/window.

One delivery attempt can duplicate an old event; one entity can emit many valid events; one event can contribute to multiple sliding windows. **Counting grain** must be declared before calling `COUNT(*)`, `distinct()`, or `groupingBy`.

## 2. Minimal Event Contract for Accurate Classification

Without sufficient metadata, consumers cannot reliably separate "two independent events with identical values" from "one redelivered event."

| Field | Role | Recommended Guarantee |
|---|---|---|
| `sourceId` / `tenantId` | ID namespace | Never merge identical IDs across sources/tenants if uniqueness is scoped |
| `eventId` | Single-event identity | Producer keeps constant across retries/replays; never reused |
| `entityId` | Affected object | One entity can have many events |
| `eventType` | Event category | Distinguish `CREATED`, `UPDATED`, `DELETED`, `PAYMENT_CAPTURED`, etc. |
| `eventTime` | Actual business occurrence time | Parse/normalize to `Instant`; define reliability and backdating rules |
| `revision` / `sequence` | Update sequence for an entity | Clear scope, monotonicity, and gap policy |
| `payload` | Business content | Schema version, units, currency, and immutability rules |
| `receivedAt` / `attemptId` | Transport metadata | May change on retry; never use as event identity |
| `partition` / `offset` | Log position | Used for partition checkpoint/replay, never as business event ID |

Example of two deliveries for the same event:

```text
source=GW, eventId=e1, amountCents=1000,
eventTime=2026-11-29T10:01:00Z, deliveryAttempt=1

source=GW, eventId=e1, amountCents=1000,
eventTime=2026-11-29T10:01:00Z, deliveryAttempt=2
```

`deliveryAttempt` differs while **identity and business payload match**, making the second a redelivery. If the producer emits a new transaction with `eventId=e2` and the same amount, time, and customer, that can still be an **independent transaction**. Never delete it merely because its payload fingerprint equals `e1`.

If a source mints a new ID on every retry of one operation, consumers need a reliable **idempotency key/business operation ID** from the source. Guessing via `(customerId,amount,eventTime)` usually fails: two real purchases can share price and timestamp.

## 3. Transport Guarantees Are Not Business Guarantees

Messages redeliver for many reasons: producer unsure whether the broker accepted the request, consumer finished processing before committing offset, worker rebalance, sink timeout, or operator checkpoint restore. Transport features reduce duplication within **their own protocol scope**, yet cannot replace business keys and safe sink writes.

| Delivery Model | What Can Happen | Pipeline Impact |
|---|---|---|
| **At-most-once** | Skips retries on some failures; messages can be lost | Limits duplicates, unsuitable when loss is unacceptable |
| **At-least-once** | Retries/replays prevent loss; multiple deliveries possible | Needs dedup/idempotent effects |
| **Runtime-scoped exactly-once** | State/source/sink coordinated under a specific protocol | Define **exact guarantee scope**, especially external side effects |

In partitioned logs like Kafka, offset order applies **within each partition**. Never infer a global order across multiple partitions. Routing all events for an `entityId` to one partition gives stable log order in that scope, yet event times can still fluctuate, producers can publish late updates, and backfills can reintroduce old data.

**Offset checkpoints** measure log consumption progress, not side-effect success. Committing offsets before durable writes risks data loss on crashes; committing sinks before offsets risks duplicate writes on replays. Pair with idempotency/transactions and rules for ambiguous commit timeouts.

## 4. Four Scenarios on One 5-Minute Window

Suppose a pipeline sums payment amounts by `customerId`, event-time window `[10:00,10:05)`, **allowed lateness = 2 minutes**. All times below are **November 29, 2026 UTC**. Each `eventId` is an append-only payment with `amountCents > 0`; no refunds or updates in this first example.

| Receipt Order | eventId | eventTime | Customer | Cents | Interpretation |
|---|---|---|---|---:|---|
| 1 | e01 | 10:01 | KH01 | 1000 | New event |
| 2 | e02 | 10:04 | KH01 | 2000 | New event |
| 3 | e02 | 10:04 | KH01 | 2000 | **Redelivery of e02** |
| 4 | e03 | 10:04 | KH01 | 2000 | **Different eventId**, still a new payment |
| — | — | — | — | — | Watermark advances to **10:05**, emit provisional total |
| 5 | e04 | **10:03** | KH01 | 3000 | **Late yet within grace**, update total |
| — | — | — | — | — | Watermark advances to **10:07**, finalize window |
| 6 | e05 | **10:02** | KH01 | 4000 | **Too late** under demo policy |

Correct interpretation:

- Before watermark 10:05, **3 valid events** (e01, e02, e03) total **5,000 cents**. Replayed e02 adds nothing.
- After emitting provisional results, e04 (`eventTime=10:03`) still belongs to the window and falls within allowed lateness; total updates to **8,000 cents** across **4 events**.
- When watermark hits closing deadline **10:07** under demo rules, the window closes. Arriving afterward, e05 is excluded from normal outputs; route to **too-late/reconciliation** instead of silently dropping it.

This is a **specific policy for learning**, not every engine's default rule. Frameworks differ on `>=`/`>` at boundaries, triggers, allowed lateness, and final emissions. Verify exact semantics when adopting a real runtime.

## 5. Detecting Redeliveries: Use Identity, Not Content

An event classifier typically records seen `EventKey(sourceId,eventId)` keys:

```text
key unseen
    -> FIRST: validate, update state, emit contribution once

key seen + identical business payload
    -> REDELIVERY: do not add again

key seen + different business payload
    -> IDENTITY_CONFLICT: never silently pick first or last
```

**Payload comparison** should exclude `receivedAt`, `deliveryAttempt`, or per-delivery trace IDs. Conversely, business fields like amount, currency, event-time, event-type, and schema version **may require comparison** if the contract guarantees they are immutable per event.

### Why Is `Stream.distinct()` Insufficient?

```java
record RawDelivery(
    String eventId,
    long amountCents,
    String deliveryAttempt
) {}

// Two distinct records because deliveryAttempt differs.
var deliveries = java.util.List.of(
    new RawDelivery("e02", 2000L, "try-1"),
    new RawDelivery("e02", 2000L, "try-2")
);

long distinctFullRecords = deliveries.stream()
    .distinct()
    .count(); // 2, not the count of unique business events
```

`distinct()` relies on `equals/hashCode`; for Java `record`s, all fields participate in equality. To count unique events, select proper key fields and namespaces; to catch **same ID with differing payloads**, also retain comparison metadata rather than only a `Set<String>`.

### Hash/Fingerprint Is Only an Auxiliary Tool

Hashing normalized payloads speeds up duplicate checks, yet hashes can collide and **never establish event identity**. Two separate transactions with identical payloads must remain distinct when their IDs differ. Critical pipelines should compare canonical payloads, versions, and origins whenever the same ID shows differing fingerprints.

### Dedup Has a Retention Scope

An in-JVM `HashSet<EventKey>` knows only events seen **during that map's lifetime**. Restarts, worker swaps, or TTL expirations erase that trace. If producers can replay after 30 days while dedup retains 24 hours, the pipeline cannot advertise "infinite deduplication." Durable sink idempotency, checkpointed state, or business-aligned event history may be needed.

## 6. Event Time and Watermarks: Distinguish "Late" from "Too Late"

**Event time** reflects business occurrence time in the payload; **processing time** reflects when the operator executes; **ingestion time** reflects when ingress/broker recorded the message. These can diverge by minutes, hours, or days.

For 5-minute tumbling windows:

\[
W(t)=[\operatorname{floorWindow}(t), \operatorname{floorWindow}(t)+5\text{ minutes}).
\]

An event at exactly 10:05:00 enters **the next window**, not `[10:00,10:05)`. Half-open intervals **`[start,end)`** prevent an event from landing in two adjacent tumbling windows.

A **watermark** is an event-time progress signal used by runtimes to decide when to trigger outputs or prune state. A watermark **is neither wall-clock now** nor an **absolute guarantee** that older events have stopped arriving. Systems balance wait latency against tolerance for late arrivals.

| Window State | Illustrative Condition | Behavior |
|---|---|---|
| **Open** | Watermark has not reached `windowEnd` | Accumulates valid events |
| **Provisionally emitted** | Watermark reached `windowEnd` but not `windowEnd+lateness` | May emit initial result; keeps state to update on late events |
| **Closed** | Watermark reached `windowEnd+lateness` | Emits final result; cleans up window state per policy |
| **Too-late event** | New event targeting a closed window | Side output, quarantine, backfill, or logged discard |

This example closes on **watermark `>=` deadline**, chosen explicitly in code. Real frameworks may use different inequalities; test boundary behavior on the target engine.

### Watermarks Across Multiple Partitions

In distributed execution, join/window operators track **progress across all relevant inputs**; if one partition holds older data while another runs ahead, taking the maximum watermark closes windows too early. Runtimes commonly advance conservatively based on active partitions with dedicated **idle-partition** policies to avoid stalling forever. Never take one worker's `max(eventTimeSeen)` as a "system-wide watermark" and drop older arrivals.

### Very Late Events Are Not Necessarily Business Errors

An event arriving past allowed lateness can still be a real transaction. **TOO_LATE** means "excluded from normal window updates" under the active contract—**not "corrupt event safe to erase from business ledgers."** Accounting systems may require adjustment entries, recomputed reports, or raw-event stores for separate reconciliation.

## 7. Java 17: Simulating Event-Time Windows with Dedup and Late Updates

The example below is a **finite, single-threaded simulator** letting callers feed events and advance watermarks explicitly. It uses:

- `EventKey` to identify events and `BusinessPayload` to verify business content.
- `WindowKey` to group by **customer + window start**.
- `Math.addExact` to catch overflow on money or counts.
- `WindowEmission` to publish **INITIAL, UPDATE, FINAL** with incrementing output versions.
- `TOO_LATE` once the watermark reaches the window cleanup deadline.

This code **does not implement brokers, checkpoints, distributed keyed state, or real watermarks**; it demonstrates the algorithm and boundaries a streaming runtime must enforce.

### 7.1. Data Types and State

```java
import java.time.Instant;

record PaymentEvent(
    String sourceId,
    String eventId,
    String customerId,
    long amountCents,
    Instant eventTime,
    String deliveryAttempt
) {}

record EventKey(String sourceId, String eventId) {}
record BusinessPayload(
    String customerId, long amountCents, Instant eventTime
) {}
record WindowKey(String customerId, Instant start) {}

enum EventDecision { ACCEPTED, REDELIVERY, IDENTITY_CONFLICT, TOO_LATE }
enum EmissionKind { INITIAL, UPDATE, FINAL }

record WindowEmission(
    WindowKey key,
    Instant end,
    long uniqueEvents,
    long totalCents,
    long outputVersion,
    EmissionKind kind
) {}
```

In this example, each event is an **immutable, append-only payment in USD cents**. Every amount is positive; retries cannot alter `eventTime` or amount. Corrections or refunds must be modeled as separate events with proper offsetting logic rather than mutating the payload of an existing `eventId`.

### 7.2. Accumulator and Watermark Management

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class EventTimePaymentWindows {
    private static final long WINDOW_SECONDS = 5L * 60L;

    private static final class Accumulator {
        long count;
        long totalCents;
        long outputVersion;
        boolean initialEmitted;
    }

    private final Duration allowedLateness;
    private Instant watermark = Instant.MIN;
    private final Map<EventKey, BusinessPayload> seen = new HashMap<>();
    private final Map<WindowKey, Accumulator> windows = new HashMap<>();
    private final List<WindowEmission> output = new ArrayList<>();

    EventTimePaymentWindows(Duration allowedLateness) {
        Objects.requireNonNull(allowedLateness, "allowedLateness");
        if (allowedLateness.isNegative()) {
            throw new IllegalArgumentException("Negative allowed lateness");
        }
        this.allowedLateness = allowedLateness;
    }

    private static void validate(PaymentEvent event) {
        if (event == null
                || event.sourceId() == null || event.sourceId().isBlank()
                || event.eventId() == null || event.eventId().isBlank()
                || event.customerId() == null || event.customerId().isBlank()
                || event.eventTime() == null
                || event.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid payment event");
        }
    }

    private static WindowKey windowFor(PaymentEvent event) {
        // floorDiv handles timestamps before the Unix epoch properly too.
        long epochSeconds = event.eventTime().getEpochSecond();
        long startSeconds = Math.floorDiv(
            epochSeconds, WINDOW_SECONDS
        ) * WINDOW_SECONDS;
        return new WindowKey(
            event.customerId(), Instant.ofEpochSecond(startSeconds)
        );
    }

    private static Instant endOf(WindowKey key) {
        return key.start().plusSeconds(WINDOW_SECONDS);
    }

    private void emit(
            WindowKey key, Accumulator a, EmissionKind kind) {
        long nextVersion = Math.addExact(a.outputVersion, 1L);
        output.add(new WindowEmission(
            key, endOf(key), a.count, a.totalCents,
            nextVersion, kind
        ));
        a.outputVersion = nextVersion;
    }

    EventDecision accept(PaymentEvent event) {
        validate(event);
        EventKey eventKey = new EventKey(
            event.sourceId(), event.eventId()
        );
        BusinessPayload payload = new BusinessPayload(
            event.customerId(), event.amountCents(), event.eventTime()
        );
        BusinessPayload previous = seen.get(eventKey);

        // Check identity first so redelivered events never double-add.
        if (previous != null) {
            return previous.equals(payload)
                ? EventDecision.REDELIVERY
                : EventDecision.IDENTITY_CONFLICT;
        }

        WindowKey key = windowFor(event);
        Instant deadline = endOf(key).plus(allowedLateness);
        if (!watermark.isBefore(deadline)) {
            // Do not accept into an already-closed window state.
            return EventDecision.TOO_LATE;
        }

        Accumulator a = windows.get(key);
        if (a == null) {
            a = new Accumulator();
        }

        // Compute first, mutate state only after all checks pass.
        long nextCount = Math.addExact(a.count, 1L);
        long nextTotal = Math.addExact(
            a.totalCents, event.amountCents()
        );
        a.count = nextCount;
        a.totalCents = nextTotal;
        windows.put(key, a);
        seen.put(eventKey, payload);

        // Initial already emitted? Valid late event triggers UPDATE.
        if (a.initialEmitted) {
            emit(key, a, EmissionKind.UPDATE);
        } else if (!watermark.isBefore(endOf(key))) {
            // Key/window first appeared AFTER initial trigger,
            // yet still within allowed lateness: emit INITIAL immediately.
            emit(key, a, EmissionKind.INITIAL);
            a.initialEmitted = true;
        }
        return EventDecision.ACCEPTED;
    }

    void advanceWatermark(Instant nextWatermark) {
        Objects.requireNonNull(nextWatermark, "nextWatermark");
        if (nextWatermark.isBefore(watermark)) {
            throw new IllegalArgumentException("Watermark moved backwards");
        }
        watermark = nextWatermark;

        Iterator<Map.Entry<WindowKey, Accumulator>> it =
            windows.entrySet().iterator();
        while (it.hasNext()) {
            Map.Entry<WindowKey, Accumulator> entry = it.next();
            WindowKey key = entry.getKey();
            Accumulator a = entry.getValue();
            Instant end = endOf(key);
            Instant close = end.plus(allowedLateness);

            if (!watermark.isBefore(close)) {
                // If watermark jumps past close, emit only FINAL.
                emit(key, a, EmissionKind.FINAL);
                it.remove();
            } else if (!watermark.isBefore(end) && !a.initialEmitted) {
                emit(key, a, EmissionKind.INITIAL);
                a.initialEmitted = true;
            }
        }
    }

    List<WindowEmission> emissions() {
        return List.copyOf(output);
    }
}
```

**Explanation of key boundaries:**

1. `seen` is keyed by `(sourceId,eventId)`, not amount or customer. Identical redeliveries return `REDELIVERY`; same ID with altered content returns `IDENTITY_CONFLICT`.
2. `windowFor` assigns an event to its 5-minute window by **eventTime**, not `accept` call time. `Math.floorDiv` avoids errors on pre-Unix-epoch timestamps.
3. `watermark >= windowEnd + allowedLateness` is treated as expired. Arrivals afterward cannot recreate the closed window.
4. A valid event arriving after `INITIAL` triggers an `UPDATE`—it does **not** represent incremental revenue by itself. If **a new key** first appears after watermark passed `windowEnd` yet before close deadline, it immediately emits `INITIAL` without waiting for another watermark jump. Sinks must replace earlier values for that `WindowKey` using the higher output version.
5. `FINAL` emits the finalized total and removes the accumulator. `seen` **is retained** in the simulation to recognize replays post-closure; production requires separate retention policies.
6. If watermark jumps from before `windowEnd` past `close`, only `FINAL` emits, avoiding a pointless `INITIAL`.

### 7.3. Running on the Section 4 Dataset

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

Instant t0 = Instant.parse("2026-11-29T10:00:00Z");
EventTimePaymentWindows processor =
    new EventTimePaymentWindows(Duration.ofMinutes(2));

PaymentEvent e01 = new PaymentEvent(
    "GW", "e01", "KH01", 1000L,
    t0.plusSeconds(60), "try-1"
);
PaymentEvent e02 = new PaymentEvent(
    "GW", "e02", "KH01", 2000L,
    t0.plusSeconds(240), "try-1"
);
PaymentEvent e02Retry = new PaymentEvent(
    "GW", "e02", "KH01", 2000L,
    t0.plusSeconds(240), "try-2"
);
PaymentEvent e03 = new PaymentEvent(
    "GW", "e03", "KH01", 2000L,
    t0.plusSeconds(240), "try-1"
);
PaymentEvent e04 = new PaymentEvent(
    "GW", "e04", "KH01", 3000L,
    t0.plusSeconds(180), "try-1"
);
PaymentEvent e05 = new PaymentEvent(
    "GW", "e05", "KH01", 4000L,
    t0.plusSeconds(120), "try-1"
);

EventDecision d1 = processor.accept(e01);      // ACCEPTED
EventDecision d2 = processor.accept(e02);      // ACCEPTED
EventDecision d3 = processor.accept(e02Retry); // REDELIVERY
EventDecision d4 = processor.accept(e03);      // ACCEPTED

processor.advanceWatermark(t0.plusSeconds(300)); // 10:05 UTC
// INITIAL: KH01, 3 events, 5000 cents, outputVersion=1

EventDecision d5 = processor.accept(e04);      // ACCEPTED
// UPDATE: KH01, 4 events, 8000 cents, outputVersion=2

processor.advanceWatermark(t0.plusSeconds(420)); // 10:07 UTC
// FINAL: KH01, 4 events, 8000 cents, outputVersion=3

EventDecision d6 = processor.accept(e05);      // TOO_LATE
List<WindowEmission> published = processor.emissions();
```

Output list:

| outputVersion | Kind | Window | uniqueEvents | totalCents |
|---:|---|---|---:|---:|
| 1 | INITIAL | KH01, 10:00–10:05 | 3 | 5000 |
| 2 | UPDATE | KH01, 10:00–10:05 | 4 | 8000 |
| 3 | FINAL | KH01, 10:00–10:05 | 4 | 8000 |

**Never sum 5000 + 8000 + 8000 to compute revenue.** These three rows are **three published versions of the same window result**; the finalized value is 8000 cents. If a sink appends all three and consumers run `SUM(totalCents)`, reports inflate erroneously.

### 7.4. Limitations of the Example

The example is deliberately simple to highlight policies:

- `HashMap` and `ArrayList` run **single-threaded in one JVM**, undurable; crashes lose `seen`, window state, and uncommitted outputs.
- `seen` and `output` **grow unboundedly** with events/windows. Production needs state TTLs, checkpointed backends, quotas, and durable sinks; never copy this prototype verbatim into unbounded streams.
- Callers invoke `advanceWatermark` manually. Real runtimes compute watermarks across partitions, handle idle partitions, restore watermark/timers, and enforce lateness policies.
- No deduplication **across two producers issuing different IDs for one business action**.
- No malformed schema/amount handling beyond rejecting inputs or returning conflict enums; production needs durable error channels, metrics, and traceability.
- No versioned updates/deletes or old-contribution retractions; this source models **append-only payment captures**.
- No atomic transactions tying state, offsets, and sink. `emissions()` lives **in RAM** and does not prove end-to-end exactly-once.
- `emit`/`advanceWatermark` lack rollback if writing real outputs fails; production requires commit protocols and replay/idempotency.

## 8. Out-of-Order in Time Differs from Out-of-Order in Version

For **independent append-only** events, using exact integer arithmetic and deduplication means receipt order of valid events **does not change the final total** within one window:

\[
1000+2000+3000=3000+1000+2000.
\]

This reflects commutativity and associativity of addition **within overflow-free bounds**. Still, order affects **when provisional outputs emit**, **whether events cross allowed lateness**, and **how published numbers are revised**.

For **state-updating** events, summing all versions is usually wrong. Consider an order:

```text
revision 1: UPSERT amount=1000
revision 2: UPSERT amount=1800
revision 3: UPSERT amount=2500
revision 4: DELETE
```

If revision 3 arrives before revision 2, consumers must know whether the payload is a **full after-image** or a delta:

| Change Type | Out-of-Order Strategy | What Never to Do |
|---|---|---|
| **Full after-image** | Keep highest version per `entityKey` and source revision; discard stale updates | Overwrite revision 3 with late revision 2 |
| **Sequential delta/patch** | Buffer/replay missing links; apply only when predecessor holds or operator is proven safe | Skip middle revisions and blindly add/subtract anyway |
| **Versioned DELETE** | Retain tombstone/fence to block old UPSERT resurrection | Wipe revision history and re-accept old versions as new |
| **Same revision, differing payload** | Mark `CONFLICT`, inspect source/transaction metadata | Arbitrarily pick last arrived by `receivedAt` |

**Important property:** delta addition being commutative does not make it **idempotent**. Applying the same `+100` twice due to replay still increases totals by 200. Patch sequences mixing `SET`, `MULTIPLY`, `DELETE`, or state transitions are not even commutative; reliable source ordering is mandatory.

### Version Guard for Full After-Images

Logical pattern:

```text
key = (sourceId, entityId)
previous = state[key]  // contains lastRevision and after-image/tombstone

if revision > previous.revision:
    apply new after-image/tombstone atomically
else if revision < previous.revision:
    mark STALE; do not regress state
else if same changeId and same immutable payload:
    mark REDELIVERY
else:
    mark CONFLICT; never overwrite silently
```

Across multiple workers, the **read-revision-then-write-state** sequence needs per-key ownership or atomic compare-and-set (CAS/conditional update). Two workers reading old revisions and concurrently writing `v3` and `v2` can regress state despite having the `if` check.

### Late Relative to a Finalized Report

A new order revision may **modify the amount or eventTime of last week's order**. It is not a "stale revision" just for targeting an old window: it can be a **valid retroactive correction**. If the window is closed, use historical correction/backfill paths or adjustment entries per reporting contract. Watermarks **do not replace** revision checks; revisions **do not replace** window closure policies.

## 9. Revising Group/Window Totals on Updates or Deletes

With mutable entities, a new `UPSERT` replaces an old contribution. Merely adding the new after-image inflates totals.

Suppose an order currently holds `amount=1000` cents in window A, and a new revision sets `amount=1500` and moves `eventTime` to window B. You must:

```text
Before: (order=O1, window=A, amount=1000)
After:  (order=O1, window=B, amount=1500)

aggregate[A] -= 1000
aggregate[B] += 1500
entityState[O1] = latest after-image + revision
```

If both before and after sit in the same group, delta is `+500`. On DELETE, retract the old contribution and retain a tombstone/version. If an update arrives late yet carries a newer revision, update the emitted window; if past automatic revision bounds, route to a policy-defined correction path.

Preconditions for accurate adjustments:

1. Have a **before-image** or enough state to determine old value, group, and window.
2. Execute each new revision **once**, with conflict/replay checks.
3. Update entity state and all affected aggregates **atomically**, or via recoverable changelogs/transactions/outboxes.
4. Sinks support **UPSERT/retraction** by `(groupKey,windowStart,windowEnd)` and version, never appending replacement totals as independent rows.
5. Support recomputation/reconciliation if old state was evicted or reference updates alter grouping.

Never use `SUM(DISTINCT amount)` to mask replays or join fan-out: two independent events can share identical amounts. Separate **event identity**, **entity version**, and **result grain**.

## 10. State Retention: Dedup and Windows Need Separate Lifetimes

State is a major streaming cost. Yet a single TTL does not fit every stage:

| State Type | Purpose | Retention Basis |
|---|---|---|
| **Seen-event IDs** | Avoid recomputing redeliveries | Log retention, producer retries, outages, replay/backfill, sink idempotency |
| **Window accumulator** | Aggregate and apply late updates | `windowEnd`, allowed lateness, and watermark policy |
| **Pending join state** | Wait for match from opposite stream | Join interval/window, dual watermarks, retention |
| **Latest entity version/tombstone** | Prevent older overwrites or resurrections | Entity lifecycle, replay horizon, backfill, version fences |
| **Sink output version** | Prevent appending or overwriting with stale results | Correction/replay duration and sink durability |

**Logical expiration** can occur before **physical cleanup**. Expired entries are excluded from logic even before compaction/sweeps reclaim bytes. Conversely, pruning dedup markers too early turns redeliveries into brand-new events.

### Pitfall of Processing-Time TTLs

Retaining `seen IDs` for 10 minutes from first receipt does not protect an event-time window with 10 minutes of allowed lateness if sources retry or replay hours later. An event from 10:01 arriving at 10:20 might redeliver at 11:00. Depending on business needs, even after the window closes, the sink still requires idempotency to guard durable effects.

For session windows, late events can **merge two prior sessions**, demanding updates/retractions; for sliding windows, one event spans **multiple windows**; for interval joins, both sides stay until no valid match remains. Never apply a naive cache TTL uniformly across all state.

### Checkpoints and Recovery

On restore, window/dedup state, source offsets, watermarks/timers, and output progress must align within checkpoint scope. If outputs wrote to the sink before checkpointing, replays may re-emit INITIAL/UPDATE/FINAL; sinks must be idempotent on window keys and output versions or use matching transactions. Losing seen-keys on restore causes old events to be counted again.

**Checkpoints do not create end-to-end exactly-once on their own.** Guarantees depend on sinks, external side effects, and handling uncertain commit outcomes.

## 11. Joining Out-of-Order Streams and Unmatched Events

A **stream–stream join** retains records on both sides because right-side events can arrive before left-side events or vice versa.

```text
Payment event: orderId=O7, eventTime=10:03, arrived at 10:04
Order event:   orderId=O7, eventTime=10:02, arrived at 10:07
```

When joining payments and orders within a permitted event-time interval, the order arriving at 10:07 **does not preclude** matching: decisions rely on **event-time intervals**, watermarks, allowed lateness, and state retention. Never enforce "whichever arrives first won't match" unless specified by contract.

For **outer joins**, a left record paired with `null` right is a **provisional result** while valid right events can still arrive. Once a match arrives later, downstream needs **UPDATE/retraction**, or emission must wait until wait windows expire. Publishing "unmatched" too early skews KPIs.

### Fan-Out Risk

If a key has `L(k)` left records and `R(k)` right records, an unbounded equality join generates `L(k)×R(k)` pairs. Replays on one side or keeping multiple reference versions in state **multiplies output rows**. Safeguards:

- Deduplicate by identity pre-join when contracted.
- Define 1:1, N:1, or N:M cardinality; never assume one match per key.
- For temporal/as-of joins, select **the version valid at eventTime** instead of joining every revision.
- Bound pending joins, bytes, and in-flight outputs; apply backpressure on high fan-out.
- Reconcile `matchedEvents`, `unmatchedEvents`, `multiMatchedEvents`, and output counts by grain.

**Watermarks do not guarantee uniqueness of reference tables**; check data uniqueness independently.

## 12. Structuring Streaming Pipelines for Explicit Error Handling

A logical diagram:

```text
SOURCE / BROKER
   |
   v
[parse + validate schema, ID, units, eventTime]
   | invalid
   +------------------------------> QUARANTINE / METRICS
   |
   v
[normalize keys, currency, timestamps]
   |
   v
[dedup by sourceId + eventId]
   | duplicate                | same ID, different payload
   +-> replay metrics         +-> IDENTITY_CONFLICT / quarantine
   |
   v
[event-time window / keyed state / join]
   | too-late                   | state/capacity error
   +-> reconciliation path     +-> bounded retry/fail
   |
   v
[aggregate / revisions / output updates]
   |
   v
[idempotent / transactional sink]
   |
   v
[checkpoint state + source progress per runtime]
```

This is a **conceptual sequence**: concrete runtimes coordinate snapshots, checkpoints, and sink commits differently. Never assume every pipeline must deduplicate globally up front; identity scope can be per-partition, tenant, or event type, and changelogs may need **version guards** instead of discarding subsequent events sharing `entityId`.

### Error Channels Are Not Places to Silently Lose Data

| Branch | Minimum Info to Record | Action |
|---|---|---|
| `INVALID_SCHEMA` | Source, position, error type, schema version | Quarantine, alert producer; never retry deterministically bad inputs forever |
| `REDELIVERY` | Event key and delivery attempt (PII-safe metrics) | Do not reapply effect |
| `IDENTITY_CONFLICT` | Event key, original/new payload refs, checksum/version | Report contract breach; never pick last blindly |
| `TOO_LATE` | Event-time, window, watermark, lateness policy | Reconcile/backfill or logged discard per contract |
| `STALE_REVISION` | Entity key and old/new revisions | Do not overwrite state; audit if needed |
| `MISSING_REVISION` | Contract-confirmed gap | Buffer/replay/fetch appropriate snapshot |
| `CAPACITY_EXCEEDED` | Operator, quota, pending age/bytes | Backpressure, spill, or safe failure |
| `SINK_UNKNOWN_COMMIT` | Stable output key, request/commit reference | Query status or idempotent retry |

Handle quarantine/dedup metrics under security policies: never place raw `eventId` or `customerId` into high-cardinality metric labels, and avoid logging sensitive full payloads unnecessarily.

## 13. Time-Varying Outputs: Use Keys and Versions to UPSERT

In the window example, INITIAL, UPDATE, and FINAL all belong to **one** `WindowKey`. Sinks must treat them as **versions of the same value**, not three payment events:

```text
sink key = (customerId, windowStart, windowEnd)
v1 INITIAL: count=3, total=5000
v2 UPDATE:  count=4, total=8000
v3 FINAL:   count=4, total=8000

Consumers should observe final state: count=4, total=8000.
```

With a conditional-upsert store, follow:

```text
if incoming.outputVersion > stored.outputVersion:
    replace stored value
else if same version and exactly same payload:
    recognize retry
else if same version but different payload:
    conflict
else:
    ignore stale output
```

**Output versions must stay stable across replays/restores or come from a durable ordered protocol.** In the in-memory simulator, `outputVersion` increments by emission count; crashing and restarting from different state can yield inconsistent version sequences. Production must checkpoint emission sequences with state, or derive deterministic output IDs/versions from runtime/sink. Never rely solely on `System.currentTimeMillis()` or random UUIDs generated per retry to decide which emission is newer.

For **append-only** sinks, emit changelogs with `INSERT/UPDATE_BEFORE/UPDATE_AFTER/DELETE` or contracted correction events; consumers must interpret them properly. Appending provisional sums without version/retraction tags causes downstream `SUM` to multiply numbers.

### When Can FINAL Be Emitted?

Here, FINAL only means **closed under normal stream allowed-lateness policy**. A correction confirmed after deadline may still require updating historical reports or posting an adjustment entry. Never promise "guaranteed immutable forever" if source contracts allow backfills or retroactive edits.

## 14. Backpressure, State Quotas, and Distributed Processing

A solution working on a handful of test events can fail in production when:

- Bursts of late events keep many windows alive in state.
- A hot `customerId` sends tens of thousands of events/second.
- One slow partition stalls the operator's entire watermark.
- Sinks cannot keep up with `UPDATE`/retraction writes.
- Pending joins or revision-gap buffers grow unboundedly.

Enforce quotas on **keys, records, bytes, pending age, and in-flight outputs**, paired with backpressure. Never evict seen-keys or window accumulators randomly to free RAM if doing so breaks totals or deduplication.

### Strategies by Execution Model

| Model | Suitable Strategy | What to Protect |
|---|---|---|
| **Finite batch** | Sort by event-time/revision, hash partition, external sort, group/merge | Fixed snapshots, identity dedup, consistent replay |
| **Continuous streaming** | Keyed state, timers, watermarks, allowed lateness, checkpoints | Late updates, source replays, TTLs, idempotent sinks |
| **Distributed** | Partition by event/entity key, state ownership, rescaling | Same keys reach same owners, consistent versions, race-free updates |

Sorting all records via `stream.sorted(...)` works in finite batches to verify logic, yet **cannot generalize to unbounded streams** because no endpoint signals completeness. Streaming defines order **within key/window scopes** and bounded lateness.

### Distributed Execution and Per-Key Ordering

Partitioning changes sharing `entityId` onto one keyed state owner—or writing through atomic versioned compare-and-set stores—is good practice. Yet if same-key events already span independent sources/partitions, re-routing merely ensures they **meet at the same state**, without restoring business order automatically; reliable `revision` or log positions remain necessary.

When rescaling from 4 to 8 workers, `seen` state, window accumulators, timers, and positions must migrate under the new mapping. Starting with empty maps treats redeliveries as new events and drops contributions from open windows. Checkpoints/restores must preserve aligned state, sources, and schema versions.

### Resources and Correctness

Shortening TTLs to save memory risks misclassifying duplicates or late events; over-extending TTLs fills backends and slows checkpoints. Forecast state sizes from key/window cardinality and retention, measure actual memory/state bytes, and enforce deterministic quota actions: backpressure, spill, durable handoff, or fail-safe halt.

## 15. Boundary Testing Across Failure Modes

Test the three phenomena **together**, not purely in isolation.

| Test Case | Input / Condition | Required Outcome |
|---|---|---|
| Redeliver same event | Same `sourceId,eventId` and payload, new attempt | Contributes once; subsequent marked `REDELIVERY` |
| Identical content, different ID | Two events sharing amount & timestamp, distinct IDs | Both retained |
| Same ID, differing payload | Changed amount/eventTime with same eventId | `IDENTITY_CONFLICT`, never silently added/overwritten |
| Out-of-order timestamps | Event 10:04 arrives before 10:01, within grace | Same final append-only sum |
| Window boundary exact hit | Event at exactly 10:05:00 | Lands in next window per `[start,end)` |
| Watermark hits window end | Watermark = 10:05 | Emits INITIAL per demo rules |
| Late yet within grace | Event 10:03 after watermark 10:05, before 10:07 | Accepted and emits UPDATE |
| Too late | Event 10:02 after watermark 10:07 | `TOO_LATE`; does not recreate closed window |
| Large watermark jump | Jumps from before end past close | Direct FINAL, no duplicate emissions |
| Watermark regression | Watermark earlier than previous | Rejected |
| Same source event on another partition | Replay after repartition/rescale | Dedup state still recognizes identity |
| Out-of-order UPSERT | v3 arrives before v2 | Full after-image is not overwritten by stale v2 |
| Delta missing version | Receives v1 then v3 missing v2 | Buffers/reconciles; never applies patches blindly |
| Late DELETE | DELETE revision 4 after UPSERT revision 5 | Never deletes newer entity |
| Key/window change | Updates amount/time/customer | Retracts old group, adds new; report revised |
| Crash after sink commit | Output persisted, checkpoint behind | Replay does not multiply effects |
| State TTL expires pre-replay | Old event redelivered past TTL | Follows retention scope; sink protects if contracted |
| Multi-row reference join | One event joins multiple rows | Verify fan-out, cardinality, and grain |
| High scale | Many keys, lagging watermarks, slow sink | Backpressure/quotas engage; zero silent drops |

### Testing the Java Simulator Directly

Using the variables from Section 7.3:

```java
if (d1 != EventDecision.ACCEPTED
        || d2 != EventDecision.ACCEPTED
        || d3 != EventDecision.REDELIVERY
        || d4 != EventDecision.ACCEPTED
        || d5 != EventDecision.ACCEPTED
        || d6 != EventDecision.TOO_LATE) {
    throw new AssertionError("Wrong event classification");
}

List<WindowEmission> result = processor.emissions();
if (result.size() != 3
        || result.get(0).kind() != EmissionKind.INITIAL
        || result.get(0).totalCents() != 5000L
        || result.get(0).uniqueEvents() != 3L
        || result.get(1).kind() != EmissionKind.UPDATE
        || result.get(1).totalCents() != 8000L
        || result.get(2).kind() != EmissionKind.FINAL
        || result.get(2).totalCents() != 8000L
        || result.get(2).outputVersion() != 3L) {
    throw new AssertionError("Incorrect event-time window results");
}

PaymentEvent conflictingE02 = new PaymentEvent(
    "GW", "e02", "KH01", 2500L,
    t0.plusSeconds(240), "try-conflict"
);
if (processor.accept(conflictingE02)
        != EventDecision.IDENTITY_CONFLICT) {
    throw new AssertionError("Same ID with changed payload must conflict");
}

// New customer arriving late after window-end trigger:
// still emits INITIAL immediately if within allowed lateness.
EventTimePaymentWindows lateFirst =
    new EventTimePaymentWindows(Duration.ofMinutes(2));
lateFirst.advanceWatermark(t0.plusSeconds(300));
EventDecision firstArrival = lateFirst.accept(new PaymentEvent(
    "GW", "e99", "KH02", 900L,
    t0.plusSeconds(180), "try-1"
));
if (firstArrival != EventDecision.ACCEPTED
        || lateFirst.emissions().size() != 1
        || lateFirst.emissions().get(0).kind() != EmissionKind.INITIAL) {
    throw new AssertionError("Late first event did not emit");
}
```

**These tests verify only single-JVM algorithm behavior.** Production testing must cover stop/restart between sink commit and checkpoint, state migration on rescale, lagging partitions, boundary watermarks, TTL limits, durable side outputs for too-late arrivals, and comparing final snapshots against recomputations from finalized event logs.

### Testing Arrival Order Permutations

Over a finite append-only set with no late cutoff and unique identities, permuting arrival order must yield **identical finalized results**. Yet actively shifting **where `advanceWatermark` runs** relative to deliveries can move an event between ACCEPTED and TOO_LATE per runtime contract. Therefore:

- Test aggregate commutativity over **the same valid event set**.
- Test **lateness policy** separately against published watermark/window progressions.
- Never demand "every arrival permutation gives the same result" when permutations cross window closure boundaries.

## 16. Metrics and Reconciliation to Trust Outputs

Track metrics per stage, source, and error category:

| Metric | Interpretation |
|---|---|
| `delivery_attempts` | Total receipts including retries/replays |
| `first_seen_events` | Distinct event identities accepted within state scope |
| `redelivery_attempts` | Receipts matching prior ID/payload |
| `identity_conflicts` | Same ID with differing business payload |
| `too_late_events` | Events arriving past window update deadline per policy |
| `invalid_events` | Schema, key, unit, or timestamp errors |
| `watermark_lag` / `idle_partitions` | Event-time progress and stalled partitions |
| `window_open_count` / `window_finalized_count` | Window state lifecycle |
| `late_update_emissions` | Output updates triggered by late data |
| `dedup_state_entries` / `state_evictions` | Memory pressure and replay protection horizon |
| `stale_revisions` / `revision_conflicts` | Out-of-order and changelog conflicts |
| `sink_retries` / `unknown_commit_outcomes` | Risk of duplicate or missing outputs |
| `checkpoint_duration` / `restore_failures` | Pipeline recoverability |
| `backpressure_time` / `pending_bytes` | Resource pressure, bottlenecks, overflow risk |

In a finite input set where each receipt falls into **exactly one branch**, reconcile:

\[
\text{deliveryAttempts}=
\text{acceptedAttempts}+
\text{redeliveryAttempts}+
\text{conflictAttempts}+
\text{tooLateAttempts}+
\text{invalidAttempts}.
\]

This identity holds only when branches are **mutually exclusive under classification rules** and share scope/cutoff. In the sample code, identity is checked **before** lateness, so a redelivery arriving past deadline classifies as `REDELIVERY`, never double-counted into `TOO_LATE`. Measuring "redeliveries that were also past deadline" is an **overlapping metric**; never add it as an independent branch in that equation.

### Distinguish Emitted Messages from Final Values

If one window emits INITIAL, UPDATE, and FINAL, `output_messages=3` yet **logical window count is 1**. Compute KPIs from the latest versioned state or properly folded changelogs; never sum output message counts as transaction counts. Persist `snapshotId`, watermark/cutoff, schema version, and lateness policy for reproducibility and reconciliation.

## 17. Pre-Implementation Design Checklist

1. **Event identity:** What is it? Do keys include namespace/source/tenant? Do producers preserve IDs across retries?
2. **Immutable payload or state updates?** If revisions/DELETEs exist, are source ordering and conflict rules explicit?
3. **Event time:** Where is it sourced, what timezone/resolution applies, and can it be backdated?
4. **Watermarks:** Which partitions drive them? Are idle partitions and source progress rules accurate?
5. **Windows:** Tumbling/sliding/session, exact `[start,end)` bounds, and allowed lateness?
6. **TOO_LATE:** Excluded only from regular windows, or permanently ignored in reports? Is there a side-output/backfill/correction path?
7. **Dedup TTL:** Long enough for retries, restores, log retention, and backfills? Does the sink have durable idempotency if markers expire?
8. **Updates/retractions:** Do outputs have stable keys and versions so consumers never sum provisional snapshots?
9. **Out-of-order changes:** Full after-images or deltas/patches? Can gaps be skipped, or must they buffer/reconcile?
10. **Joins:** Dual-sided state, temporal versions, fan-out caps, and match horizons defined?
11. **Checkpoints:** Do checkpoints align state, offsets, timers/watermarks, and sinks per stated guarantees?
12. **Distribution:** Per-key ownership, rescaling, conditional writes/fencing, and identical schemas/normalization across workers?
13. **Resources:** Quotas by key/bytes/age/in-flight plus bounded retries and backpressure?
14. **Reconciliation:** Shared cutoffs, event identities, units, and explicit error-branch accounting?
15. **Testing:** Replays, out-of-order arrivals, exact window boundaries, post-final late data, crashes, rescales, and payload/version conflicts covered?

**Conclusion:** handling duplicate, late, or out-of-order events requires **three coordinated layers of rules**: identity keys and idempotency so events never apply twice; event time, watermarks, and allowed lateness to decide when contributions enter windows; and revisions plus state transitions so business state never regresses. Combined with versioned upsert outputs, checkpoints, state retention, backpressure, and boundary tests, DATA_PROCESSING pipelines can aggregate and enrich streaming data while staying traceable, reconcilable, and resilient to failures.
