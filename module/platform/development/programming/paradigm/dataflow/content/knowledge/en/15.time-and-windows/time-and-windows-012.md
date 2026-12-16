# Temporal Stream Joins and Managing Pending Data

## 1. Why Does Joining Two Streams Require Time?

In **Dataflow Programming**, a graph can consume multiple sources and combine them into a unified output. When two sources emit events independently, related records do not necessarily arrive simultaneously or in the same order. An event from the first source may arrive early, while its counterpart from the second source appears seconds, minutes, or even longer afterward.

For example, a machine-monitoring system ingests two streams:

- `MachineStatus`: state transitions when a machine starts, stops, or switches modes.
- `SensorReading`: temperature, pressure, or vibration readings.

We want to join a status transition with sensor readings occurring near that transition. Joining solely by `machineId` could match readings from hours earlier. Joining only elements arriving at the exact same processing instant could miss matches delayed by the network even when their business timestamps align perfectly.

A **temporal stream join** combines elements satisfying both a key predicate and a time predicate. Because the two sides can arrive skewed in time, the operator must retain unmatched elements in state/buffers, wait for matching counterparts, and evict them only when the contract confirms no further matches can occur.

```mermaid
sequenceDiagram
    participant A as MachineStatus
    participant J as Temporal Join
    participant B as SensorReading
    participant O as Output
    A->>J: machine-7, eventTime=10:00:00
    Note over J: Retain event A in pending state
    B->>J: machine-7, eventTime=10:00:03
    J->>J: Check key and time interval
    J-->>O: Emit joined pair A and B
```

The main challenge is not merely finding matching items. The system must also decide:

- How long to wait at most?
- Use event time or processing time?
- When is a record considered to have no remaining counterpart?
- Should late events update results, go to an error branch, or be dropped?
- How many elements and bytes can buffers hold at most?
- When multiple counterparts match, emit one result or many?

## 2. Join Condition: Key and Time Predicates

Suppose we have two streams:

- Left stream `L` containing events `l` with key `key(l)` and timestamp `t_l`.
- Right stream `R` containing events `r` with key `key(r)` and timestamp `t_r`.

A pair matches when:

\[
key(l)=key(r)
\]

and the declared time predicate holds. For an asymmetric interval join:

\[
\boxed{t_l-\Delta_{before}\le t_r\le t_l+\Delta_{after}}
\]

Where:

- `\Delta_{before}` is how far before the left event a right event may occur.
- `\Delta_{after}` is how far after the left event a right event may occur.
- Both bounds in this example are **inclusive**; other systems may use half-open intervals and must state so explicitly.

For instance, if `MachineStatus` occurs at 10:00:00, we can join `SensorReading` from the same machine between 09:59:55 and 10:00:10. A reading at 10:00:08 matches; a reading at 10:00:20 does not.

### 2.1. Choosing the Right Timestamp

The timestamp used for joining is typically **event time**: when the event occurred in the business domain or was recorded by the source. Distinguish:

| Time notion | Meaning | When to use |
| --- | --- | --- |
| **Event time** | When the event occurred. | Joining by business causality and handling late data. |
| **Ingestion time** | When the system received the event. | Measuring intake latency or when sources lack trustworthy timestamps. |
| **Processing time** | When the operator executed. | Operational timeouts and bounding runtime wait times. |

If status occurred at 10:00 yet reached the broker at 10:05 while the reading reached the broker promptly at 10:01, joining by processing/ingestion time yields different results than joining by event time. Standardize timestamps, timezones, precision, and invalid-timestamp handling before building the join.

### 2.2. Join Keys Must Capture the Exact Business Scope

`machineId` or `customerId` alone is not always sufficient as a join key. In multi-tenant datasets, the key may need `(tenantId, machineId)`. If one machine has multiple sensors, `(machineId, sensorType)` may be needed.

Too coarse a key creates false matches even when timestamps fall within bounds. Too narrow a key drops valid matches. Key normalization across both sources must match identically, including casing, whitespace, nulls, and versioning.

## 3. Common Temporal Join Patterns

### 3.1. Window Join

A window join places events from both streams into the same window and joins them by key. With 5-minute tumbling windows, two events match only if they fall in the same 5-minute window.

```mermaid
flowchart LR
    subgraph W1["Window 10:00–10:05"]
        L1["L: key=A"] --- R1["R: key=A"]
    end
    subgraph W2["Window 10:05–10:10"]
        L2["L: key=A"] --- R2["R: key=A"]
    end
```

Window joins are easy to understand and bound state cleanly. However, two events separated by just one second fail to join if they fall on opposite sides of a window boundary—for example, 10:04:59 and 10:05:00 land in different tumbling windows.

### 3.2. Interval Join

An interval join specifies a relative range between two event timestamps, such as:

```text
L.ts - 5 seconds <= R.ts <= L.ts + 10 seconds
```

Two events can match even across tumbling window boundaries, as long as the predicate holds. This fits best when the business relationship is defined as a time window relative to an event.

### 3.3. Temporal / As-Of Join

A temporal join matches an event with the **latest version effective at the event's timestamp**. For example, an order looks up the tax rate or price table active when the order was created.

Conceptual condition:

\[
version.validFrom\le event.eventTime
\]

selecting the version with the largest `validFrom` not exceeding `eventTime`, while also checking `validTo` if the model includes validity expiration.

This is not "all records within ±N seconds." Temporal/as-of joins typically require storing version history keyed by entity and effective time.

### 3.4. Comparison

| Join type | Time condition | Best suited for | Main risk |
| --- | --- | --- | --- |
| Tumbling window join | Same fixed, non-overlapping window. | Per-minute/hour reporting. | Missing pairs across window boundaries. |
| Sliding window join | Same overlapping window(s). | Multi-horizon lookback aggregations. | One event can appear in multiple outputs. |
| Session join | Same session by inactivity gap. | User interaction sequences. | Late events can bridge/merge sessions. |
| Interval join | Relative timestamps within before/after bounds. | Status-to-sensor, click-to-impression joins. | Must retain state until match horizon passes. |
| Temporal/as-of join | Selects version valid at event time. | Historical prices, configs, or FX rates. | Requires version history and validity rules. |

Do not pick a window join simply because a framework provides a convenient operator. Start from the business relationship between the two events and choose the join type that models it accurately.

## 4. Cardinality: How Many Events Can One Event Match?

A join can yield:

- **One-to-one:** each left event matches at most one right event.
- **One-to-many:** one left event matches multiple right events.
- **Many-to-many:** multiple events on both sides satisfy the predicate.
- **As-of/nearest:** selects one version or closest event via a tie-break rule.

For instance, one machine status transition may match 20 sensor readings within 10 seconds. If the operator emits one output per pair, one status produces 20 outputs. If only the nearest reading is desired, define the nearest-selection rule and tie-breaking when two readings are equidistant.

Cardinality directly drives memory and output volume. Never assume each event has at most one counterpart if real data permits multiple records sharing a key within the interval.

### 4.1. Duplicates Multiply Outputs

If a left event is emitted twice and three right events match, a many-to-many join produces six pairs. When duplicates carry no business meaning, deduplicate before joining or track processed event IDs.

### 4.2. Output Ordering

Both streams can arrive out of event-time order. Outputs usually emit when the operator receives both sides, not necessarily in ascending timestamp order. If downstream requires chronological order, add a reorder buffer or key/time sort downstream, which adds state and latency.

## 5. Why Must Pending Data Be Retained?

An event from only one side is insufficient to emit a join match. The operator keeps it in **pending state** until:

1. A matching event from the opposite side arrives and produces output; or
2. The watermark indicates the latest time a counterpart could appear has passed; or
3. A timeout/retention policy ends the wait; or
4. The workflow is canceled or the source finishes per defined semantics.

Example interval join:

\[
t_l-\Delta_{before}\le t_r\le t_l+\Delta_{after}
\]

For a left event at `t_l`, the latest matching right event has timestamp `t_l+\Delta_{after}`. Thus, the left event cannot be discarded immediately upon arrival; it must stay until the right stream's event-time progress passes that bound.

```mermaid
flowchart TB
    L["Left event arrives"] --> S["Store in pending state by key/time"]
    S --> Q{"Matching right event arrives?"}
    Q -->|"Yes"| M["Emit joined pair"]
    Q -->|"No"| W{"Right watermark past match bound?"}
    W -->|"No"| S
    W -->|"Yes"| X["Close pending record / unmatched policy"]
```

This explains why temporal joins consume state even when each event yields a single output. Pending volume depends on arrival rates, time skew, watermark lag, cardinality, and late-data policies.

## 6. Computing When State Can Be Evicted

For an asymmetric interval join:

\[
t_l-\Delta_{before}\le t_r\le t_l+\Delta_{after}
\]

there are two key bounds:

- A left event at `t_l` can match right events up to `t_l+\Delta_{after}`. It can be evicted once the **right stream's watermark passes** this mark.
- A right event at `t_r` can match left events up to `t_r+\Delta_{before}`. It can be evicted once the **left stream's watermark passes** this mark.

| Retained state | Latest timestamp still able to match | Watermark closing state |
| --- | --- | --- |
| Left event at `t_l` | Right event at `t_l + \Delta_{after}` | Right watermark |
| Right event at `t_r` | Left event at `t_r + \Delta_{before}` | Left watermark |

When intervals use closed bounds `<=`, the watermark must be **strictly greater than** the upper bound to confirm no valid events remain under standard watermark semantics. If the operator uses half-open intervals, cleanup conditions differ. Align boundary operators across predicate and cleanup to avoid losing exact boundary matches.

### 6.1. Watermarks Track Event-Time Progress, Not Processing Clocks

A watermark reflects the event-time progress up to which the runtime/source expects older data is unlikely to appear. It does not strictly guarantee no older event remains. An event timestamped earlier than the watermark is considered late per runtime policy.

With two inputs, each side typically has its own watermark. A combined watermark such as the minimum of both sides can express overall join progress, yet state eviction must rely on the **opposite side's watermark** as shown above. Using the same side's own watermark to evict its records can delete state before counterparts arrive.

### 6.2. Idle Inputs Can Stall Watermarks

If a partition or input temporarily stops emitting events, combined watermarks can stall. Pending state then fails to clean up even when no new data exists. The runtime needs idle detection or an appropriate watermark policy; marking idle too soon can turn late-arriving data into late events.

## 7. Watermarks, Allowed Lateness, and Late Events

Watermarks indicate when an interval can close under latency assumptions. **Allowed lateness** defines how long the system retains state or permits result updates after the watermark passes the boundary.

Example:

- Interval join allows matching up to 10:00:10.
- Right watermark passes 10:00:10.
- Join emits final results or marks unmatched records.
- If allowed lateness is 30 seconds, state may remain retained per policy to accommodate late events.

Not all runtimes apply allowed lateness identically to interval joins. Some fold lateness into watermarks, while others retain state beyond the baseline cleanup mark. Read framework semantics carefully to avoid double-counting durations or evicting state too early.

### 7.1. Late-Event Policies

| Policy | Behavior | When suitable |
| --- | --- | --- |
| Drop | Discard events arriving past the threshold. | Late data lacks business value. |
| Side output / dead-letter | Route events to a separate branch. | Auditing, investigation, or backfill needed. |
| Update/correction | Re-join and emit revised results. | Sink supports upserts/changelogs. |
| Reopen state | Reopen window/state if supported by runtime. | Higher accuracy needed and larger state acceptable. |
| Reject upstream | Return error so source retries or adjusts. | Source can accept feedback and replay. |

If a late event arrives after its counterpart was evicted, the operator cannot join it from deleted state. Supporting late repairs requires longer retention, querying historical storage, or running a backfill/correction branch.

## 8. Inner Joins vs. Outer Joins When No Counterpart Arrives

### 8.1. Inner Join

Emits output only when a matching pair is found. If no counterpart arrives, the pending record is cleaned up once the watermark passes the bound; nothing is emitted.

### 8.2. Left Outer Join

Emits pairs when counterparts match; if none match, emits `(left, null)` once policy confirms no valid right event can still arrive.

Never emit unmatched immediately when a left event arrives. A matching right event may arrive seconds later. Only after the Right watermark passes `left.ts + after` (plus any contract-specified lateness) can you conclude no counterpart exists in the interval.

### 8.3. Full Outer Join

Retains state on both sides. Once matching horizons expire, emits unmatched records for whichever records lacked counterparts on either side. Track a `matched` flag or matched IDs so you never emit an unmatched result for an already paired record.

### 8.4. One-to-One Requires a Consumption Rule

In many-to-many joins, one event can pair with multiple opposite-side events. For one-to-one joins, define whether a matched record is immediately removed from pending state, how the best counterpart is selected, and what happens if a closer counterpart arrives late. "Match the first arriving event" and "match the nearest timestamp event" are distinct semantics.

## 9. State Structures for Efficient Matching

A simple representation maps keys to lists of pending events:

```text
pendingLeft[key]  -> events sorted by eventTime
pendingRight[key] -> events sorted by eventTime
```

When a new event arrives:

1. Look up opposite-side events sharing the same key.
2. Filter by the time predicate.
3. Emit outputs for matching pairs.
4. Store the new event if it can still match future events.
5. As watermarks advance, evict expired records.

For low volume, linear lists are simple. At high volume, use timestamp-ordered indexes, interval trees, time-sliced buckets, or state stores supporting range scans. The chosen structure must support inserts, range queries, and cleanup efficiently.

### 9.1. Co-Partitioning by Key Before Joining

Both streams must be co-partitioned by the same join key or exchanged to the same partition owner. If two events sharing a key land on different workers without shuffling, they cannot see each other's pending state.

### 9.2. Retaining Only Minimal Required Data

You do not always need to keep huge full payloads. You can retain:

- Join key.
- Event ID.
- Event timestamp.
- Fields needed to build outputs.
- Metadata for deduplication, tracing, and late-event handling.

If original payloads are required for output, keep references to immutable objects or store payloads externally, carefully managing reference lifetimes and availability.

## 10. Buffer Limits and Overflow Policies

If the left input emits 10,000 events/second while the right input pauses for one minute, a join can accumulate 600,000 pending events for just one key—plus other keys. Without limits, an imbalanced partition or stalled source can cause unbounded heap growth.

Apply layered limits:

- **Per-key limit:** maximum pending events per key.
- **Per-partition limit:** total pending events or bytes on a partition.
- **Global limit:** total operator state/buffer size.
- **Age limit:** maximum age of a waiting record by processing time or event-time policy.
- **Payload limit:** maximum size of any retained event.

Options upon hitting capacity:

| Policy | Behavior | Limitation |
| --- | --- | --- |
| Backpressure | Reduce demand or pause upstream. | Effective only if sources support it. |
| Reject | Reject new events or activations. | Callers must retry or handle errors. |
| Spill to disk/state backend | Move pending state to durable storage. | Increases latency and I/O. |
| Drop oldest/newest | Evict records by rule. | May lose valid join pairs. |
| Fail partition/job | Halt processing to prevent corrupted results. | Requires alerts and recovery. |

Never choose silent dropping by default for financial transactions or audit events. For telemetry, sampling or policy-driven drops may be acceptable if output quality permits.

### 10.1. Processing-Time Timeouts Differ from Watermarks

Watermarks answer an event-time progress question: can valid events still arrive? Processing-time timeouts answer an operational question: has a record waited in a buffer too long on the system clock?

A record may not have exceeded its event-time interval yet still hit a processing-time timeout because the opposite source stalled. Timeouts help reclaim resources, yet emitting unmatched on timeout means **operational wait expired**, not necessarily that no event-time counterpart exists.

Distinguish both states in outputs and metrics:

- `NO_MATCH_AFTER_WATERMARK`: event-time horizon expired per contract.
- `EXPIRED_BY_PROCESSING_TIMEOUT`: operational wait expired; a late counterpart might still exist.

### 10.2. Hot Keys and Skew

A key with disproportionately heavy traffic can dominate pending state and slow range scans. Monitor top keys by record count, byte size, and queue age. You cannot arbitrarily salt join keys because both sides must land on the same shard; splitting keys requires a controlled replication or repartitioning strategy so matches are never missed.

## 11. Example: Computing Wait Time and Cleanup

Suppose:

- Left event `L1` has event time 10:00:00.
- Join predicate is `L.ts - 5s <= R.ts <= L.ts + 10s`.
- Current Right watermark is 10:00:06.

`L1` must remain retained because Right can still emit events up to 10:00:10. Once Right watermark passes 10:00:10, no further on-time right events are expected per watermark policy; `L1`'s state can close.

For right event `R1` at 10:00:08, matchable left events lie in:

\[
R.ts-10s\le L.ts\le R.ts+5s
\]

Hence right events must be retained until the **Left watermark passes 10:00:13**.

```mermaid
flowchart LR
    L["L1 at 10:00:00"] --> I["Allowed R interval"]
    I --> R1["09:59:55"]
    I --> R2["10:00:10"]
    W["Right watermark"] -. "Must pass upper bound" .-> R2
```

This illustrates how each side cleans up according to the **opposite side's** watermark. Using a combined minimum watermark indiscriminately for both sides can keep state longer than necessary or evict state at the wrong time.

## 12. Java 17 Example: Interval Join with Pending State and Watermarks

The example below illustrates a two-stream inner interval join following:

\[
left.ts-before\le right.ts\le left.ts+after
\]

Each side maintains per-key pending state. New events are compared against pending events on the opposite side; records are retained only if the opposite watermark has not yet passed the latest matchable timestamp. Buffers are bounded per key.

**Java 17+** code, saved as `EventTimeIntervalJoin.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class EventTimeIntervalJoin {
    public record Event(
            String key, long eventTimeMillis, String id, String value) {}

    public record Match(Event left, Event right) {}

    private final long beforeMillis;
    private final long afterMillis;
    private final int maxPendingPerKey;

    private final Map<String, List<Event>> pendingLeft = new HashMap<>();
    private final Map<String, List<Event>> pendingRight = new HashMap<>();

    // Watermark: events with timestamp < watermark are treated as late.
    private long leftWatermark = Long.MIN_VALUE;
    private long rightWatermark = Long.MIN_VALUE;

    public EventTimeIntervalJoin(
            long beforeMillis, long afterMillis, int maxPendingPerKey) {
        if (beforeMillis < 0 || afterMillis < 0 || maxPendingPerKey <= 0) {
            throw new IllegalArgumentException("Invalid join bounds/capacity");
        }
        this.beforeMillis = beforeMillis;
        this.afterMillis = afterMillis;
        this.maxPendingPerKey = maxPendingPerKey;
    }

    public synchronized List<Match> onLeft(Event left) {
        validate(left);
        if (left.eventTimeMillis() < leftWatermark) {
            throw new IllegalArgumentException("Late left event: " + left.id());
        }

        long latestRightTime =
                Math.addExact(left.eventTimeMillis(), afterMillis);
        boolean mustKeep = rightWatermark <= latestRightTime;
        if (mustKeep) {
            ensureCapacity(pendingLeft, left.key());
        }

        List<Match> matches = new ArrayList<>();
        for (Event right : pendingRight.getOrDefault(left.key(), List.of())) {
            if (matches(left, right)) {
                matches.add(new Match(left, right));
            }
        }

        if (mustKeep) {
            pendingLeft.computeIfAbsent(left.key(), ignored -> new ArrayList<>())
                    .add(left);
        }
        return List.copyOf(matches);
    }

    public synchronized List<Match> onRight(Event right) {
        validate(right);
        if (right.eventTimeMillis() < rightWatermark) {
            throw new IllegalArgumentException("Late right event: " + right.id());
        }

        long latestLeftTime =
                Math.addExact(right.eventTimeMillis(), beforeMillis);
        boolean mustKeep = leftWatermark <= latestLeftTime;
        if (mustKeep) {
            ensureCapacity(pendingRight, right.key());
        }

        List<Match> matches = new ArrayList<>();
        for (Event left : pendingLeft.getOrDefault(right.key(), List.of())) {
            if (matches(left, right)) {
                matches.add(new Match(left, right));
            }
        }

        if (mustKeep) {
            pendingRight.computeIfAbsent(right.key(), ignored -> new ArrayList<>())
                    .add(right);
        }
        return List.copyOf(matches);
    }

    public synchronized void advanceLeftWatermark(long watermark) {
        if (watermark < leftWatermark) {
            throw new IllegalArgumentException("Left watermark moved backwards");
        }
        leftWatermark = watermark;
        // Right records can only match left up to R.ts + before.
        evict(pendingRight, watermark, beforeMillis);
    }

    public synchronized void advanceRightWatermark(long watermark) {
        if (watermark < rightWatermark) {
            throw new IllegalArgumentException("Right watermark moved backwards");
        }
        rightWatermark = watermark;
        // Left records can only match right up to L.ts + after.
        evict(pendingLeft, watermark, afterMillis);
    }

    private boolean matches(Event left, Event right) {
        if (!left.key().equals(right.key())) {
            return false;
        }
        long lower = Math.subtractExact(
                left.eventTimeMillis(), beforeMillis);
        long upper = Math.addExact(
                left.eventTimeMillis(), afterMillis);
        return right.eventTimeMillis() >= lower
                && right.eventTimeMillis() <= upper;
    }

    private void ensureCapacity(
            Map<String, List<Event>> state, String key) {
        List<Event> events = state.get(key);
        if (events != null && events.size() >= maxPendingPerKey) {
            throw new IllegalStateException(
                    "Pending capacity exceeded for key: " + key);
        }
    }

    private void evict(
            Map<String, List<Event>> state, long watermark, long horizon) {
        Iterator<Map.Entry<String, List<Event>>> iterator =
                state.entrySet().iterator();
        while (iterator.hasNext()) {
            Map.Entry<String, List<Event>> entry = iterator.next();
            entry.getValue().removeIf(event ->
                    watermark > Math.addExact(
                            event.eventTimeMillis(), horizon));
            if (entry.getValue().isEmpty()) {
                iterator.remove();
            }
        }
    }

    private static void validate(Event event) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.key(), "key");
        Objects.requireNonNull(event.id(), "id");
        if (event.key().isBlank() || event.id().isBlank()) {
            throw new IllegalArgumentException("Blank key or event id");
        }
    }

    public synchronized int pendingLeftCount() {
        return pendingLeft.values().stream().mapToInt(List::size).sum();
    }

    public synchronized int pendingRightCount() {
        return pendingRight.values().stream().mapToInt(List::size).sum();
    }

    public static void main(String[] args) {
        EventTimeIntervalJoin join =
                new EventTimeIntervalJoin(2_000, 3_000, 100);

        Event left = new Event(
                "machine-7", 10_000, "status-1", "RUNNING");
        Event right = new Event(
                "machine-7", 12_000, "reading-9", "temperature=72");

        System.out.println("left matches = " + join.onLeft(left));
        System.out.println("right matches = " + join.onRight(right));

        // Right record expires when Left watermark > 12_000 + 2_000.
        join.advanceLeftWatermark(14_001);
        // Left record expires when Right watermark > 10_000 + 3_000.
        join.advanceRightWatermark(13_001);

        System.out.println("pending left = " + join.pendingLeftCount());
        System.out.println("pending right = " + join.pendingRightCount());
    }
}
```

Illustrative output:

```text
left matches = []
right matches = [Match[left=Event[key=machine-7, eventTimeMillis=10000, id=status-1, value=RUNNING], right=Event[key=machine-7, eventTimeMillis=12000, id=reading-9, value=temperature=72]]]
pending left = 0
pending right = 0
```

### 12.1. How the Example Manages Pending Data

- `onLeft` compares the new event against `pendingRight` sharing the key.
- `onRight` compares the new event against `pendingLeft` sharing the key.
- An event is buffered only if the opposite-side watermark has not yet passed the latest matchable timestamp.
- `advanceLeftWatermark` cleans up `pendingRight`; `advanceRightWatermark` cleans up `pendingLeft`.
- Once pending events for a key reach the limit, the operator rejects new events instead of growing memory unbounded.

### 12.2. Limitations of the Example

This illustrates a simple many-to-many inner join, not a production streaming engine:

- Every method uses `synchronized`, limiting each instance to one call at a time. Production should shard state by partition/key owner for parallel scaling.
- Buffer bounds count events per key; production also needs total byte, partition, and key-count limits.
- Linear lists make lookup cost grow with pending events per key; production needs timestamp indexes or range-queryable state stores.
- Events with timestamp `< watermark` throw an exception; this example does not implement allowed lateness, side outputs, or corrections.
- Only inner matches emit; outer joins require tracking matched state and emitting unmatched only after the watermark closes the match range.
- Duplicate event IDs, checkpoints, recovery, distributed routing, and source idleness are not handled.

## 13. Managing Unmatched Records and Outer Joins

For a left outer join, when a left event arrives with no right match yet, do not emit `(left, null)` immediately. A counterpart may still arrive later.

Workflow:

1. Store the left event with state `matched=false`.
2. When a matching right event arrives, emit the pair and set `matched=true`.
3. Once the Right watermark passes `left.ts + after` (plus any lateness policy), the search range closes.
4. If still `matched=false`, emit `(left, null)` exactly once.
5. Clean up state and dedup metadata after output commits.

For a full outer join, apply the symmetric logic to right events. If one record can match multiple counterparts, define an outer result as unmatched only when **zero matches** occurred by the time the match range closes.

If outputs can replay after recovery, updating `matched` and emitting outputs must be protected by checkpoints/transactions or idempotency keys so an unmatched record is never emitted alongside an already committed pair.

## 14. State Retention and Memory Estimation Formulas

A rough estimate of pending record count is:

\[
N_{pending}\approx \lambda\times T_{retention}
\]

where `\lambda` is the event rate (events/second) of the retained side and `T_{retention}` is the average duration records remain in state. This reflects average load only; bursts, skew, watermark stalls, and late events can push peaks far higher.

If each record averages `S` bytes in state:

\[
Memory\approx N_{pending}\times S
\]

Add overhead for objects, indexes, maps/lists, serialization, timers, metadata, and allocator fragmentation. On the JVM, in-heap object footprints are typically much larger than raw wire payload bytes.

### 14.1. Factors Driving State Growth

- Wider intervals extend record retention duration.
- Slower opposite-side watermarks slow down cleanup.
- Larger allowed lateness retains state longer.
- High-traffic keys bloat per-key pending lists.
- Many-to-many joins multiply outputs even at constant input rates.
- Idle inputs or partition skew can hold back combined watermarks.

### 14.2. TTL Does Not Replace Event-Time Cleanup

A processing-time TTL protects resources when a source hangs, yet does not prove valid counterparts can no longer arrive. If TTL is shorter than the valid interval plus allowed delay, the join loses valid pairs.

Use event-time watermarks for semantic closure of the match range, and processing-time TTL strictly as an operational safeguard with distinct status reporting (timeout, spill, alert, or failure).

## 15. Backpressure, Checkpointing, and Recovery

Temporal joins can produce output faster than input when one event matches many opposite-side events. A slow downstream can fill output queues while pending state keeps growing.

A runtime must coordinate:

- Demand/backpressure to throttle inputs when downstream falls behind.
- Bounded pending state to cap waiting records.
- Bounded output queues to avoid accumulating unconsumed results.
- Checkpointing state for both sides alongside watermarks and source offsets.
- Consistent recovery so replayed events do not emit duplicate outputs.

A join's checkpoint should include pending left/right records, per-input watermarks, timer/cleanup metadata, dedup state, and output progress per engine semantics. Persisting only the two pending lists without watermarks can cause wrong cleanup after restart.

If state resides in an external store, verify whether output commits and checkpoint/offset commits are atomic. Otherwise, outputs may write before offsets commit (causing duplicates on replay), or offsets may commit before outputs persist (causing lost results).

## 16. Operational Metrics to Monitor

| Metric | Meaning | Warning signs |
| --- | --- | --- |
| Pending left/right count | Waiting records per side. | Steady growth or wide imbalance between sides. |
| Pending bytes | State/buffer footprint. | Approaching memory ceiling. |
| Oldest pending age | Age of longest-waiting record. | Opposite input lagging or watermark stalled. |
| Watermark lag per input | Watermark lag behind current event time. | One input holding back cleanup. |
| Match rate | Share of events matching at least once. | Sudden drop may indicate key/time mismatch. |
| Fan-out per event | Average matched pairs per event. | Output volume surging sharply. |
| Late event count | Events arriving behind watermark. | Out-of-order source or overly aggressive watermark. |
| Unmatched count | Records closing with no counterpart. | Possible missing data or wrong interval. |
| Overflow/reject/drop count | Events rejected when buffers fill. | Scaling or policy change needed. |
| Cleanup lag | Delay from watermark eligibility to state eviction. | Timer/cleanup backlog. |

Monitor by partition and top keys to spot skew. Avoid attaching high-cardinality raw business keys as metric labels; use sampling or controlled logging instead.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Joining by key alone, ignoring timestamps | Matching unrelated events across distant times. | Define an explicit time predicate. |
| Unintentionally using processing time instead of event time | Late events join in wrong intervals. | Choose consistent timestamps and semantics. |
| Deleting pending records immediately when no counterpart exists | Later counterparts find no state to join. | Wait until opposite watermark passes match bound. |
| Cleaning up using same-side watermark | Evicting records before opposite input finishes matching range. | Clean up using the opposite side's watermark. |
| Treating watermarks as an absolute guarantee | Late events mishandled unexpectedly. | Define allowed lateness and late-data policies. |
| Setting TTL shorter than valid interval | Losing valid delayed matches. | Separate event-time cleanup from processing-time timeouts. |
| Leaving pending state unbounded | Memory grows unbounded when one input stalls. | Enforce per-key/partition/global/byte limits. |
| Assuming one-to-one cardinality | Output explodes under many-to-many matches. | Specify cardinality and tie-breaking rules. |
| Emitting unmatched right on arrival | Valid counterparts later produce conflicting results. | Wait for watermark to close match range. |
| Not deduplicating before/after join | Duplicates on either side multiply pairs. | Event IDs and idempotent outputs. |
| Not checkpointing watermarks alongside pending state | Restarts clean up wrongly or retain too long. | Snapshot state, watermarks, timers, and offsets together. |

## 18. Temporal Join Design Process

### Step 1 — Identify Both Sources and Event Semantics

Document event types, schemas, event IDs, business keys, and timestamps for each source. Determine whether sources can pause or replay.

### Step 2 — Write the Join Predicate

Express the key and time-interval conditions mathematically. Specify closed/open boundaries, timezones, timestamp units, and missing-timestamp handling.

### Step 3 — Choose Cardinality

Specify one-to-one, one-to-many, many-to-many, or as-of/nearest. Define tie-breakers, duplicate handling, and output ordering if needed.

### Step 4 — Choose Event-Time Policy

Specify per-input watermarks, out-of-order bounds, allowed lateness, idle detection, and late-event policies.

### Step 5 — Compute Retention per Side

For interval joins, calculate the latest matchable timestamp for each record type and evict using the opposite watermark. If separate lateness applies, add it once per runtime semantics.

### Step 6 — Set State Limits and Overflow Handling

Configure per-key, per-partition, global, and byte limits. Choose backpressure, reject, spill, drop, or fail; separate operational timeouts from event-time closure.

### Step 7 — Choose Output Semantics

Inner, left outer, or full outer; append, upsert, or correction. Ensure idempotent outputs across replays.

### Step 8 — Design Recovery

Checkpoint pending state, watermarks, timers, dedup state, and source offsets. Test restarts occurring when one side has arrived without the other.

### Step 9 — Test Boundaries and Measure Load

Test exact boundary events, out-of-order arrivals, duplicates, late arrivals, missing counterparts, multiple matches, idle inputs, hot keys, full buffers, and slow sinks.

## 19. Self-Assessment Exercises

**Exercise A — Computing Match Range.** A left event has timestamp 12:00:00. The predicate is `L.ts - 4s <= R.ts <= L.ts + 7s`. Do right events at 11:59:57 and 12:00:08 match?

**Hint:** the valid range is 11:59:56 to 12:00:07. Event 11:59:57 matches; event 12:00:08 is outside.

**Exercise B — Cleanup Watermark.** A left event is at 10:00:00, and the after bound is 10 seconds. Which watermark determines when the left event can be cleaned up?

**Hint:** Right watermark; once it passes 10:00:10 per the chosen inclusive boundary.

**Exercise C — Right Pending.** A right event is at 10:00:08, and the before bound is 5 seconds. Which watermark closes the search range for the right event and at what mark?

**Hint:** Left watermark must pass 10:00:13.

**Exercise D — Outer Join.** A left event just arrived with no matching right event yet. Can `(left, null)` be emitted immediately?

**Hint:** No. Wait until the Right watermark passes the upper bound of the match range (plus policy lateness) to confirm no valid counterpart remains.

**Exercise E — Buffer.** One input pauses for 90 seconds while the other emits 4,000 events/second. Without cleanup or backpressure, roughly how many events accumulate in pending state?

**Hint:** roughly 360,000 events, before accounting for overhead and other keys.

**Exercise F — Many-to-Many.** One left event matches 4 right events; two right events are duplicates without deduplication. How many outputs can be produced?

**Hint:** if all four records are treated as distinct, that left event emits 4 pairs; if each right event is delivered one extra time, output grows proportionally. Event IDs and dedup rules are needed.

**Exercise G — Timeout.** A processing-time timeout expires before the watermark passes the match bound. Can you conclude no counterpart exists in event time?

**Hint:** No. You only know the operational wait limit expired. Distinguish timeouts from watermark closure in state/output.

## 20. Key Takeaways

**Temporal joins match events by key and timestamp relation; pending state holds records awaiting counterparts.** In an interval join `L.ts - before <= R.ts <= L.ts + after`, left records close when the Right watermark passes `L.ts + after`, and right records close when the Left watermark passes `R.ts + before` (under inclusive boundaries as used here).

To join accurately without unbounded memory growth, specify event-time semantics, cardinality, watermarks, allowed lateness, unmatched policies, buffer limits, and checkpoints. Processing-time timeouts are merely operational safeguards; they never replace watermarks in concluding an event-time match range has closed.
