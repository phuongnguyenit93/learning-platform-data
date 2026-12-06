# Time-Bounded Deduplication and Bounded State

In a data pipeline, the same event can arrive multiple times due to producer retries, consumer failure recovery, batch reruns, or *at-least-once* delivery guarantees. If every arrival increments a counter or adds to revenue, aggregated results will be wrong. A simple approach is to remember every identifier seen so far and drop duplicate records. However, for continuously running streams, that identifier set grows without bound unless there is a retention policy.

**Time-bounded deduplication** establishes a contract: which records count as duplicates, within what time range, based on which clock/time semantics, and what happens when data arrives late or state expires. **Bounded state** ensures memory, storage capacity, or the number of tracked entries does not grow indefinitely over time.

This lesson belongs to the **Deduplication** chapter of the **DATA_PROCESSING** module. Its contents connect directly to designing normalization, filtering, transformation, grouping, join, and aggregation pipelines using Java Collections and the Stream API, while clarifying how to apply them across batch, streaming, and distributed systems with time windows, state, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Define a **duplicate-identifying key** and distinguish redelivering the same event from a new business event.
2. Distinguish full-dataset deduplication, deduplication within **fixed windows**, and deduplication over a **rolling time horizon**.
3. Explain the differences among *event time*, *processing time*, watermarks, allowed lateness, and state TTL.
4. Write an illustrative deduplicator in Java 17 using `Map`, `Set`, and explicit expiration conditions.
5. Estimate state size, enforce bounds, and select safe responses when hitting limits.
6. Verify that deduplication neither drops valid events nor double-counts during retries, recovery, or parallel execution.

## 2. First Define What “Duplicate” Means

Consider a sales stream with these records:

| Delivery | Source | `eventId` | `orderId` | Event Type | Meaning |
|---:|---|---|---|---|---|
| 1 | POS | EV-101 | O-7 | CREATED | Initial order creation event |
| 2 | POS | EV-101 | O-7 | CREATED | Redelivery of the same event |
| 3 | POS | EV-102 | O-7 | PAID | Valid payment event, distinct from creation |
| 4 | CRM | EV-101 | O-8 | CREATED | Potentially distinct event because it comes from another source |

If the contract defines `(sourceSystem, eventId)` as the unique event identifier, the second record duplicates the first, whereas the third and fourth records must be kept.

If you deduplicate solely by `orderId`, the valid **PAID** record is dropped because it shares `O-7`. One order can go through multiple states, and each transition may be an event requiring processing.

### Three Common Identification Approaches

| Identification Approach | Example Key | Pros | Conditions and Risks |
|---|---|---|---|
| **By event ID** | `(sourceSystem, eventId)` | Clear if producer issues stable IDs across retries | Producer must not issue a new ID for each redelivery |
| **By business ID and version** | `(orderId, eventType, version)` | Suits updates carrying version numbers | Must define which events qualify as valid new updates |
| **By content fingerprint** | Hash of normalized fields | Usable when source provides no reliable ID | Two valid events with identical content can be merged; hash collisions can occur |

**Do not assume “two identical rows” are one event.** Two purchases of the same product for the same amount by the same customer can still be two valid transactions. Conversely, a redelivery may alter technical fields such as `receivedAt` or headers; comparing the full raw record will miss the duplicate.

The key must express the exact **uniqueness scope**: by source, tenant, event type, or version as needed. If `eventId` is missing, do not lump all ID-less records into one empty key; flag invalid data or apply a business-approved fallback policy.

## 3. Why Can Deduplication Not Keep State Forever?

In a finite batch, we can use a `HashSet` to store seen keys. In a long-running stream, every new key adds another entry:

```text
Day 1:  100,000 new eventIds     -> 100,000 keys to remember
Day 2:  100,000 new eventIds     -> 200,000 keys if not cleaned up
Day 30: 100,000 eventIds/day     -> 3,000,000 keys if not cleaned up
...
```

State consumes more than just the ID string: every entry carries objects, hash buckets, metadata, expiration timestamps, and storage-backend overhead. Large state can trigger GC pauses, slow lookups, long checkpoints, slow recovery, or RAM/disk exhaustion.

To bound state, you must answer:

- **How late can a redelivery arrive and still be treated as a duplicate?** For example, within 2 hours of the event timestamp.
- **Based on which clock?** Event timestamp or the time the worker observes the record?
- **When is state cleaned up?** When the window closes, after a TTL, or upon a time-progress signal?
- **What happens to data arriving after expiration?** Dropped as too late, admitted as a new event, or routed to separate reconciliation?
- **What if input rate exceeds estimates?** Pause the source, scale state capacity, spill off-heap/out-of-memory, or reject in a controlled way?

Bounding by **retention time** prevents state from living forever, yet does not guarantee a hard RAM ceiling if traffic or distinct-ID cardinality spikes. Add bounds on **entry count/bytes** or use scalable storage backends.

## 4. Three Time Semantics That Must Be Distinguished

| Concept | Meaning | Example |
|---|---|---|
| **Event time** | Business timestamp recording when the event occurred | `2026-11-29T10:01:00Z` in payload |
| **Processing time** | Timestamp when the worker actually processes the record | Worker reads event at 10:07 |
| **Watermark** | Event-time progress signal used by the engine to close windows per policy | Watermark reaches 10:05 |

If an event occurs at 10:01 yet network delay causes the worker to process it at 10:07, event-time dedup and processing-time dedup can yield different outcomes.

### Processing-Time TTL

With a 10-minute processing-time TTL, you can record the first sighting of `eventId` at 10:07 and expire it at 10:17. This mechanism is straightforward to implement, but depends on execution schedules, backlogs, and retries. Rerunning the same source data on another day may produce different outputs unless state is preserved.

You must specify whether TTL counts from **first acceptance**, **last sighting**, or **last duplicate**. If every redelivery resets TTL, a continuously retried ID can remain in state indefinitely.

### Event-Time Windows and Allowed Lateness

With event-time window `[10:00, 10:05)`, a record with `eventTime = 10:04:59` belongs to that window; a record at exactly `10:05` belongs to the next window.

If 2 minutes of lateness is allowed, you can set the rule **window expires when watermark reaches 10:07**. An event belonging to `[10:00, 10:05)` arriving at `watermark = 10:06` can still be checked for duplicates; once the watermark reaches `10:07`, that window's state is cleaned up and later arrivals follow the *too late* policy.

Watermarks are neither wall-clock time nor proof that all older events have arrived. They are policy-driven progress signals in the engine; late events can still occur, so their handling must be explicitly defined.

## 5. Deduplication in Fixed Windows vs. Rolling Intervals

These two designs are **not equivalent**.

### 5.1. Fixed Windows (Tumbling Windows)

Divide the timeline into contiguous, non-overlapping intervals, for example:

```text
10:00          10:05          10:10
  |-------------|---------------|
       W0                W1

POS/EV-9 at 10:04:59 -> key (W0, POS, EV-9)
POS/EV-9 at 10:04:59 -> duplicate in W0
POS/EV-9 at 10:05:01 -> key (W1, POS, EV-9), treated as new
```

Typically a `Set<EventKey>` is stored per window. The effective dedup key is `(windowStart, sourceSystem, eventId)`. Once a window expires per watermark and allowed lateness, the entire window's state can be dropped.

**Pros:** simple, aligns naturally with windowed aggregations, clean bucket-level state eviction.

**Limitations:** two redeliveries falling on opposite sides of a window boundary **are not treated as duplicates**, even if only seconds apart. This is a consequence of the window contract, not a code bug. If business rules require catching duplicates across boundaries, choose another design.

### 5.2. Rolling Time Horizon (Rolling Dedup Horizon)

For example, business rules require: *the same `eventId` appearing within 10 minutes of first acceptance is counted only once*, regardless of 5-minute boundaries.

State must be tracked per ID and timestamps compared under a consistent rule. With event time, records can arrive **out of order**, so keeping only the “most recent” timestamp and doing a one-way check can fail: a late event with a smaller timestamp could be skipped or shift the remembered anchor. Depending on the contract, you may need a set of timestamps, the earliest accepted timestamp within a session, or a state backend supporting intervals/timers.

**Example:** record A at 10:04:59 and a redelivery at 10:05:01 must be merged under a 10-minute rolling horizon; 5-minute tumbling windows will not merge them.

| Criterion | Tumbling Window | Rolling Horizon / Per-ID TTL |
|---|---|---|
| State key | `(window, eventId)`, optionally with source | `eventId` or full business key |
| Boundaries | Fixed by window schedule | Anchored to original event or sighting per policy |
| Cross-boundary duplicates | May go undetected | Detected within the horizon |
| State cleanup | Upon window closure | Upon per-key expiration |
| Out-of-order events | Handled via window watermark/lateness | Requires careful comparison rules and timers |
| Reproducibility | Good when event time, watermark, and policy are fixed | Depends on time basis, TTL refresh policy, and replay |

Another variant is overlapping **sliding windows** in windowing engines. Do not equate this with per-ID rolling TTL: a single event can fall into multiple windows, and you must specify whether deduplication applies per window or across the whole sliding span.

## 6. Finite Batch Example With Java Collections and the Stream API

For batch datasets fitting in memory, `LinkedHashMap` selects the **first occurrence in `List` order** while preserving the order of kept elements:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

record BatchEvent(String source, String eventId, long amountCents) {}
record EventKey(String source, String eventId) {}

List<BatchEvent> input = List.of(
        new BatchEvent("POS", "EV-101", 1200),
        new BatchEvent("POS", "EV-101", 1200), // Redelivery
        new BatchEvent("POS", "EV-102", 500),  // New event
        new BatchEvent("CRM", "EV-101", 900)   // Different source
);

Map<EventKey, BatchEvent> firstById = new LinkedHashMap<>();
for (BatchEvent event : input) {
    if (event.source() == null || event.eventId() == null
            || event.source().isBlank() || event.eventId().isBlank()) {
        throw new IllegalArgumentException("Missing event key");
    }
    firstById.putIfAbsent(
            new EventKey(event.source(), event.eventId()), event);
}

List<BatchEvent> kept = List.copyOf(firstById.values());
System.out.println(kept.size()); // 3
System.out.println(input.size() - kept.size()); // 1 duplicate
```

`putIfAbsent()` selects the first record traversed per key. If the policy is **keep the latest record by event time**, you need an explicit comparator and tie-breaking rule—never use `putIfAbsent()` and label it “keep latest.”

`Stream.distinct()` normally compares elements using `equals()/hashCode()`. With `record BatchEvent` above, two records sharing an ID with different `amountCents` are **not equal** under `equals()`; if the business contract says they duplicate by `EventKey`, whole-record `distinct()` is insufficient. Furthermore, `distinct()` on an unbounded stream must retain ever-growing state; it provides no built-in TTL or watermark.

Memory-wise, the batch map holds roughly `O(D)` entries for `D` distinct keys, excluding the input list. For very large batches, read in chunks and store keys in durable state or partition appropriately; deduplicating each chunk independently **does not** eliminate cross-chunk duplicates.

## 7. Java 17: Event-Time Window Deduplicator With Bounded State

The example below intentionally models **a single processing unit in one JVM**, receiving watermarks externally. It does not synthesize watermarks from wall-clock time or assume the latest event equals the watermark. The algorithm retains accepted keys per 5-minute window, allows 2 minutes of lateness, and caps active entry count.

Returned outcomes:

- `ACCEPTED`: key not yet seen in a still-valid window; proceed with processing.
- `DUPLICATE`: exact key already seen in that window; drop duplicate contribution.
- `TOO_LATE`: window already closed per watermark and allowed lateness; handle under late-event policy.
- Exceeding `maxActiveEntries`: **throws a capacity error** so the caller can pause/apply backpressure or switch state stores, rather than arbitrarily evicting unexpired keys.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class EventTimeWindowDedupDemo {
    record Event(
            String sourceSystem,
            String eventId,
            Instant eventTime,
            long amountCents
    ) {}

    record EventKey(String sourceSystem, String eventId) {}

    enum Outcome { ACCEPTED, DUPLICATE, TOO_LATE }

    static final class WindowDeduplicator {
        private final long windowSeconds;
        private final Duration allowedLateness;
        private final long maxActiveEntries;

        // windowStartEpochSecond -> IDs accepted within that window.
        private final Map<Long, Set<EventKey>> seenByWindow =
                new HashMap<>();
        private long activeEntries = 0L;
        private Instant watermark = Instant.MIN;

        WindowDeduplicator(
                long windowSeconds,
                Duration allowedLateness,
                long maxActiveEntries
        ) {
            if (windowSeconds <= 0 || maxActiveEntries <= 0
                    || allowedLateness == null
                    || allowedLateness.isNegative()) {
                throw new IllegalArgumentException("Invalid configuration");
            }
            this.windowSeconds = windowSeconds;
            this.allowedLateness = allowedLateness;
            this.maxActiveEntries = maxActiveEntries;
        }

        // synchronized protects only this instance's state within one JVM.
        synchronized Outcome process(Event event) {
            Objects.requireNonNull(event, "event");
            Objects.requireNonNull(event.eventTime(), "eventTime");
            if (event.sourceSystem() == null
                    || event.sourceSystem().isBlank()
                    || event.eventId() == null
                    || event.eventId().isBlank()) {
                throw new IllegalArgumentException(
                        "Missing sourceSystem or eventId");
            }

            long start = Math.multiplyExact(
                    Math.floorDiv(
                            event.eventTime().getEpochSecond(),
                            windowSeconds),
                    windowSeconds);
            Instant expiresAt = Instant.ofEpochSecond(start)
                    .plusSeconds(windowSeconds)
                    .plus(allowedLateness);

            if (!expiresAt.isAfter(watermark)) {
                return Outcome.TOO_LATE;
            }

            EventKey key = new EventKey(
                    event.sourceSystem(), event.eventId());
            Set<EventKey> seen = seenByWindow.get(start);
            if (seen != null && seen.contains(key)) {
                return Outcome.DUPLICATE;
            }

            // Do not silently let records pass when state is full.
            if (activeEntries >= maxActiveEntries) {
                throw new IllegalStateException(
                        "State limit exceeded, backpressure required");
            }
            if (seen == null) {
                seen = new HashSet<>();
                seenByWindow.put(start, seen);
            }
            seen.add(key);
            activeEntries++;
            return Outcome.ACCEPTED;
        }

        // Watermark must advance monotonically; source is managed by engine.
        synchronized void advanceWatermark(Instant newWatermark) {
            Objects.requireNonNull(newWatermark, "newWatermark");
            if (newWatermark.isBefore(watermark)) {
                throw new IllegalArgumentException(
                        "Watermark cannot move backward");
            }
            watermark = newWatermark;

            Iterator<Map.Entry<Long, Set<EventKey>>> iterator =
                    seenByWindow.entrySet().iterator();
            while (iterator.hasNext()) {
                Map.Entry<Long, Set<EventKey>> window = iterator.next();
                Instant expiresAt =
                        Instant.ofEpochSecond(window.getKey())
                                .plusSeconds(windowSeconds)
                                .plus(allowedLateness);
                if (!expiresAt.isAfter(watermark)) {
                    activeEntries -= window.getValue().size();
                    iterator.remove();
                }
            }
        }

        synchronized long activeEntries() {
            return activeEntries;
        }
    }

    static Event event(String source, String id, String occurredAt) {
        return new Event(source, id, Instant.parse(occurredAt), 100);
    }

    public static void main(String[] args) {
        WindowDeduplicator dedup = new WindowDeduplicator(
                5 * 60, Duration.ofMinutes(2), 10_000);
        dedup.advanceWatermark(
                Instant.parse("2026-11-29T10:03:00Z"));

        System.out.println(dedup.process(event(
                "POS", "EV-9", "2026-11-29T10:04:59Z")));
        System.out.println(dedup.process(event(
                "POS", "EV-9", "2026-11-29T10:04:59Z")));
        System.out.println(dedup.process(event(
                "CRM", "EV-9", "2026-11-29T10:04:59Z")));
        System.out.println(dedup.process(event(
                "POS", "EV-9", "2026-11-29T10:05:01Z")));

        dedup.advanceWatermark(
                Instant.parse("2026-11-29T10:07:00Z"));
        System.out.println(dedup.process(event(
                "POS", "EV-10", "2026-11-29T10:03:00Z")));
        System.out.println("activeEntries=" + dedup.activeEntries());
    }
}
```

Output:

```text
ACCEPTED
DUPLICATE
ACCEPTED
ACCEPTED
TOO_LATE
activeEntries=1
```

Explanation:

1. `POS/EV-9` at `10:04:59` is accepted in window `[10:00, 10:05)`.
2. The next arrival shares the key and window, so it is `DUPLICATE`.
3. `CRM/EV-9` is accepted because the key includes the source; it is a distinct event per contract.
4. `POS/EV-9` at `10:05:01` falls into `[10:05, 10:10)`, so it is still accepted in this **tumbling window** example. If in reality it is a redelivery that must be dropped across boundaries, change the contract and algorithm.
5. When the watermark reaches `10:07`, state for `[10:00, 10:05)` is purged. `POS/EV-10` with event time `10:03` becomes `TOO_LATE` even though its ID was never seen.
6. After cleanup, one entry remains: `POS/EV-9` in window `[10:05, 10:10)`.

The example keeps `EventKey` verbatim; real systems may need to normalize identifiers prior to dedup **per source contract**, such as trimming permitted whitespace. Never automatically uppercase or strip accents from an ID if case or diacritics are significant. Implausible future timestamps, timezone-less timestamps, and malformed values must also be validated at ingestion/normalization.

### Correctness Scope of the Example

`synchronized` prevents two threads from both seeing “not present” on **one instance**, yet provides no atomic guarantee across multiple JVMs/workers. State still resides strictly in RAM, lacking snapshots/checkpoints, durable TTL, transactions, or coordination with sink writes. If the process dies and rereads from an older offset, already-processed IDs can be re-received unless state is restored alongside progress.

On each watermark update, the example scans every stored window; this keeps the mechanics simple to follow. Large systems typically use per-window timers, structures ordered by expiration time, or state backends with native TTL to avoid frequent full-state scans.

## 8. Estimating and Controlling State Capacity

The number of entries to retain depends on **the total number of distinct keys across unexpired windows**, not merely total incoming events.

Let:

- `r`: average creation rate of **new dedup keys** (unique IDs/sec), distinct from total message rate.
- `W`: window length.
- `L`: allowed lateness.
- `B`: average bytes per entry including overhead.

For a **rough steady-state estimate**, live state corresponds roughly to data over `W + L` seconds behind the watermark, so entry count is on the order of `r × (W + L)`. This is a planning baseline, **not a hard ceiling**: actual bucket lifetimes vary, watermarks can stall, arrival rates can burst, and multiple windows can coexist.

Example:

```text
r = 2,000 new IDs/sec
W = 5 minutes = 300 seconds
L = 2 minutes = 120 seconds

Estimate over 420-second horizon:
2,000 × 420 = 840,000 entries

Assuming 120 bytes/entry (illustrative only):
840,000 × 120 ≈ 100.8 MB
```

The figure of 120 bytes/entry is **not the actual footprint of `HashSet`**; exact bytes depend on ID format, JVM, hash table load, serializer, metadata, and state backend. Measure on real data and runtime environments, adding headroom for traffic bursts, checkpoints, and GC.

### At Least Three Distinct Kinds of Limits

| Limit Type | Purpose | On Threshold Breach |
|---|---|---|
| **Time** limit | Avoid retaining keys past expiration | Purge state via watermark/timer/TTL |
| **Entry count/byte** limit | Cap maximum RAM/disk | Backpressure, spill, scale state backend, or controlled rejection |
| **Pending task/input** limit | Prevent producer from outrunning processing capacity | Throttle polls, queues, batch size, or parallelism |

Never silently evict an **unexpired** key just to free RAM and keep processing as if nothing happened: redeliveries of that key will be mistaken for new. If early eviction is unavoidable, explicitly acknowledge the altered dedup contract or move state to another exact store.

### Exact State vs. Probabilistic Structures

Exact `HashSet`/keyed state makes accurate decisions based on stored keys. **Bloom filters** use less memory but carry **false positives**: an unseen key can be reported as “already seen.” If used directly to drop events, valid data can be lost. For financial or business-critical figures where drops are unacceptable, use the filter as a **pre-check** and verify against exact state before dropping, or use another durable store.

Some probabilistic structures also require bucket rotation or refresh mechanisms to support expiration. Do not assume a standard Bloom filter natively provides exact per-key TTL.

## 9. Pipeline Ordering: Normalize, Dedup, Join, and Aggregate

```mermaid
flowchart TD
    A[Receive record from file / message] --> B[Decode and validate schema]
    B --> C[Normalize fields forming dedup key]
    C --> D{Valid key?}
    D -->|No| E[Quarantine / error metric]
    D -->|Yes| F[Check timestamp and lateness condition]
    F --> G{Key seen in scope?}
    G -->|Yes| H[Count duplicate, do not contribute again]
    G -->|No| I[Record dedup state, continue processing]
    I --> J[Filter / join / groupBy / aggregate]
    J --> K[Write sink and commit progress]
    F -->|Too late| L[Late-event policy]
    E --> M[Reconcile by status]
    H --> M
    L --> M
    K --> M
```

The diagram shows logical flow; in real systems, **updating dedup state, updating aggregate state, writing the sink, and committing offsets/checkpoints** must coordinate to avoid inconsistencies on mid-flight failures.

### Why Usually Dedup Before Aggregation?

Suppose two messages with the same ID both carry `amountCents = 1200`. Adding amounts before catching the duplicate yields `2400` instead of `1200`. Likewise, dedup usually must run before counting, summing, many-to-many joins, or triggering side effects when the contract requires each event to contribute only once.

However, placement depends on the **business key**:

- When deduplicating by **original event ID**, run it before transformations that split one event into multiple records.
- If `flatMap` generates multiple valid child rows from one event, do not dedup each child row using only the parent ID unless child identifiers are added. Otherwise distinct child rows will look like duplicates.
- If every order update is a new event, do not dedup solely by `orderId` before updating state.
- If data from multiple sources shares `eventId` values, include `sourceSystem` or an appropriate namespace in the key.

### Choosing “Which Record Is Kept”

Some systems only need to **drop redeliveries**, keeping the first valid record in a window. Others need to **keep the highest-version record** or **latest update by event time**, which is a record-selection and state-update problem rather than simple ID membership. That requires a comparator, out-of-order handling, and sink upsert or retraction rules.

## 10. Batch, Streaming, and Distributed Processing

### Finite Batch

In batch, dedup scope can be defined as **one day**, a set of files, or an entire source table. Reading file by file and deduplicating internally allows cross-file duplicates to slip through. Align keys and dedup scope before partitioning, or add a cross-partition key-merging step.

Hash partitioning by dedup key sends all records sharing a key to the same worker for checking. However, **hash partitioning** does not preserve record order; when keeping the first or latest by event time, apply an explicit selection criterion. For massive inputs, consider external sort, database unique constraints, or keyed state instead of keeping all IDs on the heap.

### Streaming

Streaming must define when state is purged and how late events are handled. Watermarks can stall if one partition lags, increasing the number of open buckets. Setting a processing-time TTL as a memory safeguard can evict state **before an event-time window is eligible to close**, altering semantics. Watermarks, allowed lateness, and TTL must align to avoid unintended gaps.

In Kafka or similar brokers, offset ordering is guaranteed within a single partition per broker semantics, with no global order across partitions. Offsets, `eventId`, and `eventTime` answer three separate questions. When consumers change partitions or rebalance groups, keyed state and checkpoints must migrate/restore along with keys.

### Distributed Execution and Atomicity

If two workers look up `eventId` in two independent `HashSet` instances, both can see “not seen” and accept duplicates. Choose a consistent strategy:

1. **Keyed partitioning** so all records with the same key process sequentially on the same operator/state owner.
2. **A store supporting atomic create-if-absent (`putIfAbsent`)** with appropriate TTL/scope.
3. **Unique constraints at the sink** on the business key if supported, coordinated with retry/transaction handling.

Which option to pick depends on required guarantees, latency, throughput, and recovery capabilities. `ConcurrentHashMap.putIfAbsent()` provides atomicity only within **a single JVM**, not consistency across separate processes.

## 11. Exactly-Once, Checkpoints, and Retries

Windowed deduplication **does not automatically create end-to-end exactly-once semantics**. Consider:

```text
1. Consumer receives EV-101.
2. Dedup marks EV-101 as seen.
3. Pipeline writes EV-101's revenue to the sink.
4. Process crashes before committing offset/checkpoint.
5. Consumer restarts and rereads EV-101.
```

Whether the result stays correct depends on whether dedup state restores **in sync** with source progress and sink state:

- If dedup state is lost while the sink already wrote, replay can double-count revenue.
- If dedup state was saved while the sink did not write, restoring across misaligned boundaries can drop revenue.
- If the sink writes keyed by `eventId` via an appropriate idempotent/unique operation, replay may avoid duplicate results, yet you must still verify mutable data handling and transaction failures.

Mechanisms such as consistent checkpoints, transactions, transactional outbox, idempotent upserts, or unique constraints help depending on the platform. Do not call a pipeline “exactly-once” merely because it uses a `Set` or filters by ID.

**Limits of the dedup horizon:** once state expires, the same ID reappearing can be treated as new or classified too late per contract. If **an ID must be written at most once across all history**, enforce a longer-lived durable constraint such as a sink unique-key table. You cannot keep tiny ephemeral state while promising to recognize every duplicate infinitely far into the future without a durable source of truth.

## 12. Policies for Too-Late Records and Full State

| Case | Available Handling | Trade-Off |
|---|---|---|
| Record belongs to expired window | Tag `TOO_LATE`, write to side output/reconciliation, omit contribution per SLA | May drop valid very-late events; must publish policy |
| New event whose key was lost due to state loss | Stop and restore checkpoint, or use durable state store | Slower recovery, better correctness |
| Unique ID spike | Pause ingestion, spill to backend, scale resources | Lower throughput or higher cost |
| Redelivery after TTL | Accept or route through long-term verification per contract | Defines duplicate risk beyond horizon |
| Missing/invalid ID | Quarantine or apply approved fallback rule | Avoids blindly dropping all ID-less records |
| State store write failure | Do not ack/commit unprocessed input; controlled retry | May reprocess upon recovery |

Note: “enough time” does not mean “enough memory.” If state hits its ceiling before a window may close, **do not** prematurely evict still-valid IDs and keep ingesting without disclosing the accuracy impact. Apply backpressure to the source or switch state backends.

## 13. Operational Metrics and Correctness Verification

### Metrics to Monitor

| Group | Metrics | Purpose |
|---|---|---|
| Input | `received_count`, `valid_count` | Track input volume and quality |
| Classification | `accepted_count`, `duplicate_count`, `too_late_count`, `invalid_count` | Reconcile each outcome |
| State | `active_entries`, open window count, bytes stored, eviction count | Detect leaks or overly long retention |
| Time | Watermark lag, event-time skew, arrival-delay distribution | Evaluate allowed lateness policy |
| Overload | Capacity errors, backpressure duration, queue size | Prevent correctness loss when memory fills |
| Recovery | Checkpoint latency, restore duration, replay count | Spot discrepancies on restarts |
| Output | Events contributing to sums, sink duplicate IDs, post-dedup amount sum | Verify business impact |

Do not put `eventId` as a **metric label** due to extreme cardinality; instead use controlled error logs, sampling, or reconciliation tables with proper access controls.

### Fundamental Invariant

For every input record classified exactly once in a processing pass:

```text
received = accepted + duplicate + too_late + invalid
```

If a record is blocked due to capacity exhaustion before reaching a final decision, it **does not yet belong to any terminal status**; track `inFlight/retry` or `failedCapacity` separately per measurement rules rather than marking it accepted. At a completed boundary, the invariant must account for every business branch.

If the contract states an event is accepted at most once **per window**:

```text
For each (window, sourceSystem, eventId):
  count(accepted records with that key) <= 1
```

Post-dedup monetary totals must equal the sum over **accepted events** under the right record-selection policy, not necessarily the raw incoming sum since duplicates were removed.

### Required Test Suite

| Scenario | Expected Outcome |
|---|---|
| Same ID sent twice in same window | First `ACCEPTED`, second `DUPLICATE` |
| Same ID across two different sources | Not merged when key includes `sourceSystem` |
| Two different IDs on same order | Not merged merely due to matching `orderId` |
| Same ID immediately across window boundary | Two `ACCEPTED` under tumbling; revisit if business wants rolling |
| Late event arriving before window expiration | Still checked for dedup against retained state |
| Watermark reaches `windowEnd + allowedLateness` | Window state purged; new arrivals for that window are `TOO_LATE` |
| Watermark moves backward | Reject invalid update |
| `maxActiveEntries` reached | Halt/throttle; never silently “forget” valid keys |
| Multiple threads calling one instance | Never concurrently accept two duplicates of the same key |
| Two independent workers receive duplicate | Requires keyed state or atomic store; end-to-end test |
| Restart between sink write and commit | Recovery/idempotent write obeys guarantees |
| Redelivery after TTL expires | Behavior matches horizon and too-late policies |

### Verification Check Using the Example

In the Java output in Section 7, four events are classified while the window is open: three `ACCEPTED`, one `DUPLICATE`. After the watermark advances to `10:07`, one additional event is classified `TOO_LATE`. Totals:

```text
received = 5
accepted = 3
duplicate = 1
too_late = 1
invalid = 0
5 = 3 + 1 + 1 + 0
```

State holds one entry because the first window expired. These counts **illustrate the windowed contract**, not a claim that the same `eventId` appears at most once across all history.

## 14. Common Mistakes

1. **Deduplicating solely by `orderId`** and dropping valid updates for the same order.
2. **Using `Stream.distinct()` on an unbounded stream** assuming it bounds memory or retains IDs for the desired period.
3. **Confusing event time with processing time**, causing two replays to yield different results.
4. **Using 5-minute tumbling windows while expecting to catch duplicates seconds apart across a boundary**.
5. **Purging state immediately when a window ends** even though allowed lateness still remains.
6. **Generating watermarks from the max event time without accounting for slow sources**, misclassifying valid delayed events as too late.
7. **Assuming setting a TTL alone keeps RAM under a ceiling**, even though traffic and cardinality can spike.
8. **Evicting unexpired IDs when state fills up**, then continuing to write to the sink as if accuracy were unaffected.
9. **Letting two workers dedup in independent maps** for the same key without consistent partitioning or atomic operations.
10. **Failing to synchronize dedup state, source progress, and output**, causing retries to double-count or drop data.
11. **Lacking policies for late events or missing IDs**, producing clean-looking dashboards that fail reconciliation.
12. **Storing every `eventId` forever to promise “exactly-once”** without the ability to manage state scale and failures.

## 15. Applied Exercises

**Exercise 1 — Dedup key.** An order `O-7` has events `CREATED` (`EV-1`), `PAID` (`EV-2`), and a redelivery of `EV-1`. Choose a key that removes only the duplicate while keeping both valid transitions. Explain what happens if `orderId` is used.

**Exercise 2 — Window boundary.** A 5-minute tumbling window starts at `10:00`. The same `eventId` arrives at `10:04:58` and `10:05:02`. Under the design in Section 7, how many events are accepted? If business rules require counting the same ID at most once within 10 minutes, how must the contract change?

**Exercise 3 — Watermark and late events.** An event with event time `10:04:00` belongs to `[10:00, 10:05)`. With 2 minutes allowed lateness, is it still checked against dedup state when the watermark is `10:06:59`? What when the watermark is `10:07:00`?

**Exercise 4 — State bounds.** A stream produces 5,000 unique IDs/sec, 10-minute windows, 5-minute allowed lateness. Estimate the order of entries retained when the watermark advances steadily. Explain why this number is not a hard memory cap and how to handle a 4× traffic spike.

**Exercise 5 — Retries and sink.** The system receives `EV-10`, marks it seen, writes the report successfully, then crashes before checkpointing. Why is an in-memory `HashSet` insufficient to stop revenue from being added twice after restart? Propose an appropriate state/sink mechanism.

**Exercise 6 — Distributed execution.** Two workers receive the same ID because partitioning does not follow the dedup key. Explain the race condition and propose a partitioning or atomic storage strategy.

**Exercise 7 — Data quality.** Out of 10,000 messages, 9,400 are accepted, 450 duplicate, 120 too-late, and 30 invalid. Check the classification invariant. If raw total amount exceeds post-dedup total amount, what extra info must be reconciled to confirm the result matches the contract?

### Hint for Exercise 3

Window `[10:00, 10:05)` expires at watermark **10:07:00** given allowed lateness = 2 minutes. At `10:06:59`, the system still retains state and checks the event's ID; at exactly `10:07:00`, state is purged and events from that window route to the `TOO_LATE` policy.

## 16. Key Takeaways

Time-based deduplication comprises **three tightly coupled decisions**: defining the right **event key**, specifying the **time horizon allowed for duplicate detection**, and managing **state lifecycle** alongside late-arrival policy. In `DATA_PROCESSING`, tumbling-window dedup, rolling dedup, and full-history dedup are distinct contracts. Each must coordinate with normalization, joins, aggregations, checkpoints, and sinks.

Bounding state retention avoids keeping IDs forever, yet systems still need entry/byte ceilings, backpressure, and full-state handling. Finally, verify **dropped counts, kept counts, monetary totals, and behavior after retries/replays**; a pipeline that is merely fast and memory-frugal without defining when it is permitted to “forget” an ID is not yet a reliable deduplication pipeline.
