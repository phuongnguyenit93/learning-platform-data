# Final Results and Continuously Updated Results

In data processing, a computation can emit a result after reading the entire input dataset, or emit partial results continuously while data keeps arriving. These two approaches create two distinct experiences for downstream consumers:

- **Final result:** A result published when the processed data scope is determined to be complete according to the contract.
- **Continuously updated result:** A result emitted or written multiple times as new data arrives, windows advance, or late data alters earlier results.

In a dataflow pipeline, this choice affects latency, completeness, state, checkpointing, sink writes, and how consumers interpret data. A continuously updated result can be **provisional**, yet it can also be marked **final for a specific scope**. Conversely, a batch job can emit intermediate progress while running; therefore, batch and stream are not strict synonyms for final and provisional.

This lesson belongs to the **Batch and Stream** chapter of the `DATAFLOW_PROGRAMMING` module. The focus is on determining when a result qualifies as final, when updates should be emitted, and how downstream consumers handle updates without double-counting or corrupting state.

## 1. Two Result Modes in an Aggregation

Suppose a system receives sales events and computes total revenue per store.

With batch, the system can read a day's snapshot, compute all partitions, and publish a report:

```mermaid
flowchart LR
    D["Dataset for day D"] --> P["Batch processing"]
    P --> A["Aggregate by store"]
    A --> F["Final report"]
```

With streaming, events continue arriving throughout the day. The system updates total revenue as each event arrives or at scheduled intervals:

```mermaid
flowchart LR
    S["Event stream"] --> V["Validate"]
    V --> U["Incremental aggregate"]
    U --> R["Updated result"]
    R --> C["Dashboard / downstream"]
```

Example incoming data:

| Processing Time | Event | Provisional Total |
|---|---|---:|
| 09:00:01 | Order 100,000 VND | 100,000 |
| 09:00:04 | Order 250,000 VND | 350,000 |
| 09:00:08 | Order 50,000 VND | 400,000 |

A dashboard might display 100,000, then 350,000, then 400,000. Each value is a new version of the result. If an order with event time in 09:00 arrives late afterward, the total may need to be revised again.

**Finality is always tied to a scope and a rule.** "Final total revenue" might mean the total of a fully ingested file, a closed day, a window past its watermark and allowed lateness, or all data in a snapshot. You cannot declare "final" without specifying that scope.

## 2. Final Results Are Not Always Batch

Batch typically processes a bounded dataset: a file, partition, snapshot, business day, or finite query. Once all data in scope is processed and the sink finishes committing, the system can publish the run's final result.

However:

- A batch job can write progress, partial output, or checkpoints while running.
- A stream processor can emit final results for each window once the watermark crosses the boundary and the late-data grace period expires.
- A streaming pipeline can process a finite snapshot and terminate.
- A batch report can be re-run when historical data is corrected; the previous run's "final" result is not necessarily immutable forever.

Therefore, distinguish the **processing model** from **result status**:

| Concept | Question Answered |
|---|---|
| Batch processing | Which dataset is processed in a bounded run? |
| Stream processing | How does data arrive and get processed continuously? |
| Provisional result | Can the current result still change? |
| Final result | Which scope has completed per contract? |
| Snapshot | Which point in time or data version does the result reflect? |

A system can combine both: streaming produces fast updates for dashboards, while batch reconciliation later runs on complete data to verify and publish confirmed results.

## 3. How Provisional Results and Final Results Differ

A provisional/early result is useful when users need fast feedback even though more data may arrive. A final result prioritizes completeness within a defined scope.

| Property | Provisional Result | Final Result |
|---|---|---|
| Emission timing | When early conditions are met or new updates arrive | When completion criteria are satisfied |
| Latency | Typically low | Can be higher due to waiting |
| Completeness | May miss late-arriving data | Complete per defined policy and scope |
| Mutability | Yes; requires version/update semantics | Immutable within published final scope unless a separate correction process runs |
| Display label | "Updating", "provisional" | "Closed", "final" |
| Consumer | May have to process upserts/retractions | Safe as input for reporting or settlement |

Example daily order count:

- 10:00: 500 orders — provisional.
- 12:00: 1,200 orders — provisional.
- 23:59: business source closes the day, though some events are delayed — not yet guaranteed final.
- After cutoff and allowed lateness: 1,480 orders — final per window policy.
- Next day, source data corrections are discovered: requires a correction or a new report snapshot.

A final result does not mean "never changes in history." It means **no further changes within the published scope and finality rules**. If business rules allow post-close adjustments, corrections must be traceable new events or versions.

## 4. Event Time, Processing Time, and Finalization Timing

In stream processing, distinguish:

- **Event time:** When the event actually occurred per source data.
- **Processing time:** When the system processes the event.
- **Ingestion time:** When the system receives the event, if recorded separately.

For example, an order occurs at 10:02, network issues intervene, and it arrives at 10:07. Event time is 10:02; processing/ingestion time may be 10:07.

If a dashboard aggregates by processing time, the event is added to the 10:07 bucket. If a business report aggregates by event time, it belongs to the 10:00–10:05 window and may revise that window's already-emitted provisional result.

```mermaid
sequenceDiagram
    participant E as Event source
    participant P as Stream processor
    participant D as Dashboard
    E->>P: Event time 10:02, arrives at 10:07
    Note over P: Window 10:00–10:05 already emitted provisional
    P->>D: Update window 10:00–10:05
    Note over D: Result is revised
```

Reports requiring a "business day" should normally use event time or a business timestamp with explicit timezone rules. Processing time is useful for monitoring latency and runtime scheduling, not as a silent substitute for business time.

## 5. Windows and Watermarks Establish Stream Finality

A stream source may never terminate, so there is no natural moment when the entire stream completes. Instead, systems typically bound scope via **windows**:

- Tumbling window: non-overlapping intervals, e.g., every 5 minutes.
- Sliding window: overlapping moving intervals.
- Session window: groups events by inactivity gaps or per-key activity.

A **watermark** is an event-time progress signal used by the engine to estimate that most events prior to a timestamp have arrived. Watermarks are not absolute proof that no older events will appear.

Example 10:00–10:05 window with 2 minutes of allowed lateness:

```text
Window end             = 10:05
Allowed lateness       = 2 minutes
Finalization threshold = watermark passes 10:07
```

When the watermark passes the threshold under engine semantics, window state can be finalized and purged. Events arriving past the threshold may be dropped, sent to a side output, or handled via another correction policy. The policy must be clearly exposed to consumers.

### 5.1. Watermarks Are Not Simple Timers

Watermarks can be computed from event timestamps, allowed delay, source rates, idle partitions, and engine policies. If one partition stops emitting, the global watermark may stall depending on idle-partition handling. Consequently, windows may stay open longer than expected.

When designing finality, establish:

- Where watermarks originate.
- How much lateness is allowed.
- How idle partitions are handled.
- Where events arriving after finalization go.
- How state is checkpointed and recovered.

## 6. Early, On-Time, and Final Emissions

A window may emit multiple times:

1. **Early update:** Emits results before the watermark reaches window end so dashboards show data quickly.
2. **On-time update:** Emits when the watermark reaches or passes window end per engine triggers.
3. **Late update:** Updates when a late event arrives within allowed lateness.
4. **Final result:** Emits when the window becomes eligible to close per policy.

```mermaid
flowchart TD
    A["Window opens"] --> B["New event"]
    B --> C["Early update"]
    C --> D{"Watermark past window end?"}
    D -->|No| B
    D -->|Yes, within allowed lateness| E["On-time result"]
    E --> F["Receive late events"]
    F --> G["Late update"]
    G --> H{"Allowed lateness expired?"}
    H -->|No| F
    H -->|Yes| I["Final result and purge state"]
```

Not every engine uses these exact trigger names or sequence. This is a conceptual model distinguishing update types. In a concrete system, verify framework and sink semantics.

### Example

Total revenue for the 10:00–10:05 window:

| Version | Events Counted | Total | Status |
|---|---|---:|---|
| v1 | 10:01 = 100; 10:03 = 50 | 150 | Early |
| v2 | Added 10:04 = 70 | 220 | On-time |
| v3 | Added late event with event time 10:02 = 30 | 250 | Late update |
| v4 | Allowed lateness expired | 250 | Final |

Downstream must understand that v2 and v3 replace or adjust v1, rather than summing 150 + 220 + 250 into 620.

## 7. Representing Updates: Append, Upsert, and Retract

When results change, sinks must understand what each update means.

### 7.1. Append-Only

Each message is a new event; old messages are not mutated. Fits when downstream rebuilds state from history or when every output is an independent fact.

Example:

```text
WindowOpened(window=10:00-10:05)
RevenueUpdate(version=1, total=150)
RevenueUpdate(version=2, total=220)
RevenueUpdate(version=3, total=250)
WindowFinal(version=4, total=250)
```

Consumers must recognize updates as versions of the same result, not independent revenue amounts to sum.

### 7.2. Keyed Upsert

Each result has a stable key, such as `(storeId, windowStart, windowEnd)`. A new update overwrites the current value for that key:

```json
{
  "storeId": "STORE-7",
  "windowStart": "10:00",
  "windowEnd": "10:05",
  "total": 250,
  "version": 3,
  "final": false
}
```

When final, the same key can be upserted with `final=true`. Versions or sequence numbers are needed so the sink ignores stale updates arriving out of order after newer updates.

### 7.3. Retract and Correction

Some complex computations cannot simply overwrite a running total. The system may emit a negative change to revoke an old result before emitting the new result:

```text
retract(key, oldValue)
insert(key, newValue)
```

For example, a join emits pair A-B, and a late event changes the match. The sink must apply the retraction of the old result and insert the new one. This forms a changelog with record types like INSERT, UPDATE, DELETE, or RETRACT depending on the framework.

| Mode | Meaning | Receiver Requirements |
|---|---|---|
| Append | Only adds new events | Reconstruct state or handle each event |
| Upsert | New value replaces keyed value | Store by key, handle versions |
| Retract | Revokes previous result | Apply negative/delete changes and insert new values |
| Snapshot | Sends complete state at a point in time | Identify snapshot ID and scope |

Never mix these modes without an explicit contract. If a consumer treats upsert updates as append events, numbers will be double-counted.

## 8. What State Must Continuous Aggregations Maintain?

To emit continuous results, operators maintain intermediate state. Minimum required state depends on the operation:

| Computation | Typical State Required | Incremental Update Possible? |
|---|---|---|
| Count | Current count | Yes |
| Sum | Current sum | Yes |
| Average | Sum and count | Yes |
| Min/Max | Extremum and supporting structure for removals | Yes; more complex with retractions |
| Distinct count | Key set or probabilistic structure | Yes; requires cardinality management |
| Join | Pending events awaiting match by key/window | Yes; state can be large |
| Median/percentile | Statistical structure or sketch | Yes; depends on algorithm and accuracy needs |

For example, an average should not store only the current average and combine it arbitrarily with new events. Store sum and count:

```text
newSum   = oldSum + value
newCount = oldCount + 1
average  = newSum / newCount
```

If a correction removes an event, subtract the value and decrement the count. For min/max, if the current extremum is retracted, you need the next extremum; storing only a single current minimum is insufficient.

State can be partitioned by key and window. Bound key counts, retention duration, allowed lateness, state size, and checkpointing strategy. If windows never close or cardinality grows unboundedly, state can exhaust memory.

## 9. Snapshots, Checkpoints, and Result Recovery

A **snapshot** is a point-in-time capture of state/results or a data version. A **checkpoint** is a mechanism saving processing progress and state for failure recovery. They are related but not synonymous.

A streaming system may checkpoint:

- Offsets or sequence numbers read from sources.
- State of aggregations, windows, and joins.
- Watermarks and related timers.
- Sink progress or transaction metadata, if supported by the framework.

Upon restart, the system must restore state and read positions consistently. Restoring old state while reading from newer input positions drops data; restoring new state while re-reading older inputs double-counts data.

A batch reconciliation can generate the final snapshot of historical data. Snapshots should record an ID or timestamp, partition scope, cutoff, and logic version so reports remain traceable.

**Checkpoints alone do not guarantee exactly-once across every sink.** If database writes or external API calls do not participate in compatible transactions, duplicate side effects can occur during recovery. Use idempotency keys, keyed upserts, transactions, or appropriate commit protocols.

## 10. Designing a Contract for Continuous Results

A result record should specify at least:

| Field | Purpose |
|---|---|
| `resultKey` | Stable key for the result scope |
| `windowStart/windowEnd` | Time bounds, if windowed |
| `value` | Aggregate value or state |
| `version/sequence` | Version ordering |
| `status` | EARLY, ON_TIME, LATE, FINAL, or system-defined status |
| `isFinal` | Whether result satisfies finality condition |
| `eventTimeCutoff` | Event-time watermark/cutoff considered |
| `updatedAt` | Update timestamp in processing time |
| `correctionOf` | Reference to superseded/adjusted version if needed |
| `schemaVersion` | Schema version |

Example:

```json
{
  "resultKey": "STORE-7|10:00|10:05",
  "windowStart": "2026-12-06T10:00:00+07:00",
  "windowEnd": "2026-12-06T10:05:00+07:00",
  "value": {
    "revenueMinor": 250000,
    "orderCount": 3
  },
  "version": 4,
  "status": "FINAL",
  "isFinal": true,
  "updatedAt": "2026-12-06T10:08:10+07:00",
  "schemaVersion": 1
}
```

These fields illustrate a sample contract. If the sink uses upserts, `resultKey` must be stable; if using an append changelog, `version/sequence` must suffice to reconstruct state and handle out-of-order messages.

Do not simply name a topic `final-results` and assume every message is final. Finality must be represented inside the payload or metadata under a clear contract.

## 11. Java 17 Example: Event-Driven Result Updates and Window Finalization

The following example simulates an event-time window. Each event increments the total and emits a new version. Once the watermark passes window end plus allowed lateness, the result is marked final. This is a logic simulation, not a stream-processing engine's watermark implementation.

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;

public class ContinuousResultDemo {
    record SaleEvent(String eventId, long amountMinor, Instant eventTime) {}

    record Result(
            String windowKey,
            long totalMinor,
            long version,
            boolean isFinal,
            Instant updatedAt) {}

    static final class WindowAggregate {
        private final String key;
        private final Instant end;
        private long total;
        private long version;
        private boolean finalized;

        WindowAggregate(String key, Instant end) {
            this.key = key;
            this.end = end;
        }

        Result add(SaleEvent event, Instant processingTime) {
            if (finalized) {
                throw new IllegalStateException("Window already finalized");
            }
            total += event.amountMinor();
            version++;
            return snapshot(processingTime, false);
        }

        Result finalizeAt(Instant watermark, Instant processingTime,
                          long allowedLatenessSeconds) {
            Instant threshold = end.plusSeconds(allowedLatenessSeconds);
            if (watermark.isBefore(threshold)) {
                throw new IllegalStateException("Watermark not yet eligible");
            }
            finalized = true;
            version++;
            return snapshot(processingTime, true);
        }

        private Result snapshot(Instant updatedAt, boolean isFinal) {
            return new Result(key, total, version, isFinal, updatedAt);
        }
    }

    public static void main(String[] args) {
        Instant windowEnd = Instant.parse("2026-12-06T03:05:00Z");
        WindowAggregate aggregate =
                new WindowAggregate("STORE-7|10:00|10:05", windowEnd);

        List<SaleEvent> events = List.of(
                new SaleEvent("EV-1", 100_000,
                        Instant.parse("2026-12-06T03:01:00Z")),
                new SaleEvent("EV-2", 70_000,
                        Instant.parse("2026-12-06T03:04:00Z")),
                new SaleEvent("EV-3", 30_000,
                        Instant.parse("2026-12-06T03:02:00Z"))
        );

        Instant processingTime = Instant.parse("2026-12-06T03:06:00Z");
        events.stream()
                .sorted(Comparator.comparing(SaleEvent::eventTime))
                .forEach(event -> {
                    Result update = aggregate.add(event, processingTime);
                    System.out.println("UPDATE v" + update.version()
                            + " total=" + update.totalMinor()
                            + " final=" + update.isFinal());
                });

        Instant watermark = Instant.parse("2026-12-06T03:08:00Z");
        Result finalResult = aggregate.finalizeAt(
                watermark, processingTime, 120);

        System.out.println("FINAL v" + finalResult.version()
                + " total=" + finalResult.totalMinor()
                + " final=" + finalResult.isFinal());
    }
}
```

Save as `ContinuousResultDemo.java`, compile with `javac ContinuousResultDemo.java`, and run `java ContinuousResultDemo` (Java 17 or newer). Output:

```text
UPDATE v1 total=100000 final=false
UPDATE v2 total=130000 final=false
UPDATE v3 total=200000 final=false
FINAL v4 total=200000 final=true
```

**What the example illustrates:**

- Each event mutates state and creates a result snapshot with an incrementing version.
- Provisional results can be displayed immediately by consumers.
- Finalization checks that the watermark has passed window end plus allowed lateness.
- After finalization, the example rejects new events for that window. Real systems may instead route late events to a side output or emit corrections per policy.

**Limitations of the example:** It does not deduplicate `eventId`, lacks a state store/checkpoint, does not manage multiple windows, does not simulate watermarks across multiple partitions, and does not guarantee sink transactions. Events are sorted by event time solely for readable output; real streaming systems must handle out-of-order arrivals. Timestamps use UTC (`Z`); convert timezones explicitly when displaying local time.

## 12. How Should Consumers Handle Updates?

A dashboard or downstream service must know which result semantics it receives.

### With Upsert

- Use `resultKey` to identify the current record.
- Apply updates only if the version is newer than the stored version.
- Handle duplicate identical versions idempotently.
- Ignore older versions or log them for audit per policy.

### With Append Changelog

- Use sequence/version numbers to reconstruct state.
- Handle INSERT/UPDATE/DELETE/RETRACT appropriately by type.
- Persist applied offsets/sequences for recovery.
- Never sum all snapshots as independent deltas.

### With Final Results

- Feed settlement or closed reporting workflows only when `isFinal=true` per contract.
- Record snapshot ID, cutoff, and logic version.
- If post-close corrections occur, emit an adjustment version with an audit trail.

An append-only consumer cannot automatically interpret upserts or retractions. Either introduce a translation adapter or pick a sink with matching semantics.

## 13. Latency, Completeness, and State Cost

Emitting early lowers latency but increases update volume and forces downstream to process corrections. Waiting longer captures more late events and reduces revisions, at the cost of delayed visibility.

| Option | Benefit | Trade-Off |
|---|---|---|
| Emit per event | Very fast updates | High message count, write amplification |
| Emit per micro-batch | Lower overhead, steady cadence | Delayed up to batch accumulation time |
| Emit per trigger/window | Easy to manage frequency and finality | Requires state and watermarks |
| Emit final only | Simple consumer, minimal corrections | Users must wait |
| Early + late updates | Both fast and correctable | Sink must support versions/retractions |

Longer state retention handles later events, but increases memory/disk usage and checkpoint overhead. Balance retention against SLAs and business rules rather than keeping data around unnecessarily long.

Pipelines commonly emit provisional results to dashboards while persisting raw events durably so batch reconciliation produces final snapshots. This decouples fast feedback from exact reconciliation requirements.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling every update final | Consumers act on incomplete figures | Provide explicit status/finality flags |
| Summing every snapshot update | Totals are double-counted | Upsert by key or process changelog properly |
| Using processing time for event-time reports | Late events land in wrong periods | Specify event time and timezone |
| Treating watermarks as guarantees of no late events | Late data is dropped or mishandled | Configure allowed lateness and late-event policy |
| Missing version/sequence | Stale updates overwrite newer ones | Monotonically increasing version per result key |
| Never purging window state | Memory grows over time | Watermarks, TTL, and state retention |
| Storing only current average | Cannot update accurately on add/remove | Store sum/count or retractable state |
| Desynchronized checkpoints and sinks | Missing or duplicate side effects on restore | Transactional sinks or idempotency |
| Final results lacking snapshot/cutoff | Reports are not reproducible | Record snapshot ID, cutoff, and logic version |
| Consumer lacks retraction support | Results corrupt after corrections | Use a changelog-capable sink or rematerialize |

## 15. Workflow for Designing Final and Continuous Results

Before publishing a computation in a dataflow, define:

1. **Result scope:** Full dataset, partition, key, session, or window?
2. **Does the source terminate?** If not, what creates bounded scopes?
3. **Which time matters?** Event time, processing time, or business cutoff?
4. **When are updates emitted?** Per event, batch, timer, watermark, or trigger?
5. **What defines finality?** Source completion, snapshot commit, watermark + allowed lateness, or reconciliation?
6. **How are late events handled?** Drop, side output, update, retract, or post-final correction?
7. **What are the output semantics?** Append, upsert, retract, or snapshot?
8. **How are versions and idempotency handled?** How are duplicate or out-of-order updates detected?
9. **How is state retained and recovered?** TTL, checkpoints, snapshots, retention, and partitioning.
10. **What may consumers do?** Display provisionally, compute further, or restrict settlement to final results?

A solid contract specifies both **the value** and **the status of the value**. Consumers must know which scope, version, and finality state a result represents.

## 16. Practice Exercise

A system counts orders per store within 10-minute event-time windows. Under current policy, the source may send events up to 3 minutes late. Dashboards need updates whenever new data arrives; reconciliation reports must use only final results.

Incoming events:

| Event | Event Time | Processing Time | Store | Value |
|---|---|---|---|---:|
| E1 | 10:01 | 10:01 | S1 | 100 |
| E2 | 10:04 | 10:04 | S1 | 50 |
| E3 | 10:02 | 10:12 | S1 | 30 |
| E4 | 10:11 | 10:11 | S1 | 70 |

**Questions:**

1. Which window does E3 belong to if tumbling windows are 10:00–10:10?
2. If the dashboard displayed 150 before E3 arrived, how should the result change?
3. Why must you not sum snapshot 150 and new snapshot 180 to get 330?
4. If allowed lateness is 3 minutes, what determines finality for the 10:00–10:10 window?
5. Which window does E4 belong to?
6. Should the sink use append, upsert, or retract if the dashboard only needs the current value per store/window?
7. What metadata should reconciliation reports store to remain reproducible?

**Suggested Answers:**

1. E3 has event time 10:02, so it belongs to window 10:00–10:10 despite having processing time 10:12.
2. The total updates from 150 to 180 (based on the sample data and assuming E1/E2/E3 are all valid).
3. Because 150 and 180 are two snapshots of the same result key; the newer snapshot replaces the older one, not an additive delta.
4. Whether the watermark has passed window end plus allowed lateness under engine semantics. Processing time reaching 10:13 does not by itself prove the watermark passed the threshold.
5. E4 has event time 10:11, so it belongs to window 10:10–10:20.
6. Upsert keyed by `(storeId, windowStart, windowEnd)` with version/finality fits if the dashboard only needs current state. If full change history is needed, use an append changelog.
7. Snapshot ID, window/cutoff, watermark/finality policy, schema version, logic version, and source/partition progress.

### Key Takeaway

**Final results and continuously updated results differ in completion criteria and mutability contracts.** With batch or bounded snapshots, results become final once the entire scope is processed and committed. With unbounded streams, define scopes such as windows, apply event time/watermarks/allowed lateness for finalization, and express updates via append, upsert, or retract semantics. Versions, idempotency, state retention, and checkpoints allow downstream consumers to ingest updates cleanly without double-counting or missing corrections.
