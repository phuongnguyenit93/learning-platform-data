# Accumulating, Replacing, and Retracting Emitted Results in Dataflow

In time-based dataflow processing, a window can emit results before the system is certain it has received every record belonging to that window. For instance, a dashboard needs to show revenue for the current minute as soon as orders arrive; later, an order with an older timestamp arrives. The emitted result must be updated. For computations such as joins, distinct counts, or top-N, a late record can even invalidate an earlier result so it must be retracted.

This lesson belongs to the **Time and Windows** chapter of the **DATAFLOW_PROGRAMMING** module. It explains how results accumulate across multiple emissions (*accumulating results*), replace older results with newer versions (*upsert/update*), and retract invalidated results (*retraction/delete*). We also analyze event time, watermarks, early/on-time/late firings, allowed lateness, changelogs, sink consistency, checkpoints, and recovery. The examples use Java 17 to illustrate a simple window manager.

## 1. Why Can Previously Emitted Results Change?

In batch processing, you typically wait for the full input before computing results. On an unbounded stream, there is no natural moment when the system knows for certain no new events remain. To reduce latency, the system can emit provisional results while a window is still open.

Example of a revenue window from 10:00 to 10:01:

| System receipt time | Order event time | Value | Cumulative total |
| --- | --- | ---: | ---: |
| 10:00:12 | 10:00:10 | +50 | 50 |
| 10:00:43 | 10:00:40 | +30 | 80 |
| 10:01:08 | 10:00:55 | +20 | 100 |

If the dashboard displayed 80 at 10:00:43, the third event arrives after the clock has passed 10:01 yet still belongs to window 10:00–10:01 in event time. The result must change from 80 to 100.

~~~mermaid
flowchart TD
    A["Window 10:00–10:01"] --> B["Early firing: sum 50"]
    B --> C["Accumulate: sum 80"]
    C --> D["Watermark past window end"]
    D --> E["Emit on-time: sum 80"]
    E --> F["Late event +20 arrives"]
    F --> G["Replace result: sum 100"]
    G --> H["Allowed lateness expires"]
    H --> I["Finalize result and clean up state"]
~~~

This is normal behavior in streaming. The system must explicitly indicate which results are provisional, which replace earlier results, and when updates stop for that window.

## 2. Distinguishing Accumulate, Replace, and Retract

These three concepts describe different kinds of output changes.

- **Accumulation:** each emission contains the aggregated state over all data incorporated so far in the window.
- **Replacement / upsert:** a new result updates the same logical key, making the older version no longer current.
- **Retraction:** emitting a signal canceling a previously emitted result because it is no longer accurate or no longer exists.

Example for windowed revenue total:
- Revision 1: sum 50.
- Revision 2: sum 80.
- Revision 3: sum 100.

If the sink supports upserts keyed by window, each revision simply overwrites the current value. If the sink is append-only, downstream may need a retraction signal for the old sum alongside the new result.

### 2.1. A Logical Result Needs a Stable Key

A window result is typically identified by:

~~~text
resultKey = (groupKey, windowStart, windowEnd)
~~~

Example:
- groupKey: service-api.
- windowStart: 10:00:00.
- windowEnd: 10:01:00.

Every re-emission for the same group and window uses the same logical key. Each update increments the revision/version. The sink can use the key to upsert and the revision to reject stale updates arriving out of order.

If every emission generated a brand-new ID, the sink would not know which result a new one replaces and could display multiple conflicting totals for the same window simultaneously.

## 3. Event Time, Processing Time, and Watermarks

Updates to emitted results typically arise when using event time.

- **Event time:** when the event occurred, carried in the payload or metadata.
- **Processing time:** when the system processes the event.
- **Ingestion time:** when the system ingests the event.

These three timestamps can differ considerably. An event created at 10:00:55 may reach the system at 10:01:08 and be processed at 10:01:09.

### 3.1. Watermarks Are Progress Signals

A watermark represents the estimated event-time progress of a source or pipeline. Once the watermark passes window end, the system can emit an on-time result. However, a watermark is not absolute proof that every older event has arrived.

Late events can still appear due to:
- Network delay.
- Producer retries.
- Broker replay.
- A partition processing slowly.
- Clock or timestamp skew.
- A data source emitting events out of order.

### 3.2. Allowed Lateness

Allowed lateness specifies how long past the watermark crossing window end the system still retains state to accept late events.

Example:
- Window end: 10:01:00.
- Allowed lateness: 1 minute.
- Watermark reaches 10:01:00: window can emit on-time.
- Watermark reaches 10:01:30: late events can still update the result.
- Watermark reaches 10:02:00: window can be finalized and state cleaned up per policy.

Systems may use different boundary conventions for cleanup timing; agree on `>` vs. `>=` in implementation. The essential rule is that state must remain alive throughout the entire period accepting late events.

## 4. Output Emission Lifecycle of a Window

A window can emit multiple times before finishing:

~~~mermaid
stateDiagram-v2
    [*] --> Open
    Open --> EarlyEmitted: Early trigger
    EarlyEmitted --> OnTimeEmitted: Watermark past window end
    Open --> OnTimeEmitted: No early firing
    OnTimeEmitted --> LateUpdated: Late event within allowed lateness
    LateUpdated --> LateUpdated: Additional late events
    OnTimeEmitted --> Finalized: Allowed lateness expires
    LateUpdated --> Finalized: Allowed lateness expires
    Finalized --> Cleaned: Checkpoint/cleanup complete
    Cleaned --> [*]
~~~

Common stages:

1. **Open:** the window receives events and updates the accumulator.
2. **Early firing:** emits provisional results on a processing-time trigger, count trigger, or other condition.
3. **On-time firing:** emits when the watermark passes window end.
4. **Late firing:** re-emits after late events arrive within allowed lateness.
5. **Finalization:** stops accepting normal updates per policy; final result is confirmed.
6. **Cleanup:** releases state and metadata once recovery is safe.

Not every framework uses these exact states or names. This serves as a conceptual model for designing semantics and tracking lifecycles.

## 5. Accumulating Panes vs. Discarding Panes

When a trigger fires multiple times, determine what data each pane contains.

### 5.1. Accumulating Panes

Each emission contains the entire window aggregate accumulated up to that firing.

Example:
- Pane 1: sum 50.
- Pane 2: sum 80.
- Pane 3: sum 100.

Pane 2 already includes the 50 from pane 1. Therefore, if downstream sums all three panes as independent deltas, the total wrongly becomes 230.

Accumulating panes fit sinks supporting upserts by logical key: newer panes replace older snapshots.

### 5.2. Discarding Panes

Each emission contains only new data since the previous firing.

Example:
- Pane 1: delta 50.
- Pane 2: delta 30.
- Pane 3: delta 20.

Downstream sums the deltas to get 100. If pane 3 = 20 were fed to an upsert sink as if it were the final snapshot, the current value would be overwritten with 20, which is wrong.

### 5.3. Comparison

| Property | Accumulating | Discarding |
| --- | --- | --- |
| New pane contains | Full aggregate up to emission time | Only new data since previous emission |
| Suitable sink | Upsert/snapshot | Append/delta accumulator |
| Repeated data across panes | Yes | No, per pane semantics |
| Late events | Aggregate snapshot is recomputed | Emits new delta or correction per contract |
| Common pitfall | Summing snapshots as deltas | Overwriting current snapshot with a delta |

Exact naming and behavior depend on the framework; check the trigger and accumulation mode of the runtime in use.

## 6. Upsert, Update-Before/Update-After, Retract, and Delete

A changelog represents changes to results over time. Common record types:

| Operation | Meaning | Example |
| --- | --- | --- |
| INSERT | Create a new result | Window/group has no existing row |
| UPDATE_BEFORE | Retract old version before replacing | Old total was 80 |
| UPDATE_AFTER | Emit new version | New total is 100 |
| UPSERT | Write new state by key | Set current total to 100 |
| DELETE | Remove an existing result | Group no longer satisfies predicate |
| FINALIZE | Signal no more late updates expected per policy | Window passed cleanup threshold |

Some systems use `-U/+U` pairs for update-before/update-after; others use upserts or tombstones. There is no universal operation name across all frameworks.

### 6.1. Replacing via Upsert

If the sink supports upserts:
- Send the logical result key.
- Send the new revision.
- Write the new aggregate value.
- The sink replaces the key's current value.

~~~text
UPSERT key=(api, 10:00, 10:01) revision=1 total=50
UPSERT key=(api, 10:00, 10:01) revision=2 total=80
UPSERT key=(api, 10:00, 10:01) revision=3 total=100
~~~

The final state in the sink is 100, not the sum of the three snapshots.

### 6.2. Retracting Then Re-Emitting

If downstream requires an explicit changelog, updates can be represented as:

~~~text
INSERT        key=window-A revision=1 total=50
UPDATE_BEFORE key=window-A revision=1 total=50
UPDATE_AFTER  key=window-A revision=2 total=80
UPDATE_BEFORE key=window-A revision=2 total=80
UPDATE_AFTER  key=window-A revision=3 total=100
~~~

Some systems emit only `UPDATE_AFTER` with key and revision; downstream must interpret it as a replacement. When using retract/add pairs, both records of an update must be processed consistently so there is no interval where the aggregate disappears or is double-counted.

### 6.3. Deleting When a Result No Longer Exists

Not every change merely increases or decreases a total. For example, a query only emits groups with `count > 10`:
- Group A reaches count 11 and is emitted.
- A late correction brings the true count to 9.
- Group A no longer satisfies the condition.
- The pipeline must emit `DELETE/RETRACT` for result A.

Similarly, a top-N query may have to retract an earlier item when another item surpasses its rank.

## 7. When Is Retraction Needed Instead of Upsert Alone?

For a single-row aggregate per window/key, upsert is usually sufficient if the sink supports key-based overwrites. Retraction is necessary or helpful when:
- A previously emitted row no longer exists.
- An earlier join produced a matched pair that a new event invalidates.
- A record drops out of a top-N ranking.
- A distinct result is withdrawn because underlying data changed.
- Downstream aggregates over the changes and needs to subtract old values.
- The sink is append-only and must express changes via a changelog.

For instance, if downstream sums window results and window A changes from 80 to 100, you cannot simply append 100 and let downstream sum to 180. You must send delta `+20`, or retract 80 then add 100, or upsert the same key to replace the snapshot.

**Retraction is a semantic data operation**, not merely a log note saying an old result was wrong. Every downstream consumer must understand and apply the operation properly.

## 8. How Do Late Events Change Results?

Suppose window 10:00–10:01 has events:
- 10:00:10, amount 50.
- 10:00:40, amount 30.
- 10:00:55, amount 20 arriving after the watermark.

An emission sequence might be:

| Revision | Trigger | Operation | Aggregate | Status |
| ---: | --- | --- | ---: | --- |
| 1 | Early | UPSERT | 50 | Provisional |
| 2 | Early | UPSERT | 80 | Provisional |
| 3 | On-time watermark | UPSERT | 80 | On-time |
| 4 | Late event | UPSERT | 100 | Corrected |
| 5 | Cleanup watermark | FINALIZE | 100 | Finalized |

Revision 3 may share the same value as revision 2 yet carry a distinct lifecycle meaning: the watermark passed window end. An implementation can skip re-emitting the snapshot if unnecessary, while still recording the on-time status internally.

### 8.1. Events Arriving After Allowed Lateness

Once state is cleaned up, the pipeline no longer has an accumulator to update normally. Depending on the contract, overly late events can:
- Be dropped and increment a metric.
- Be routed to a side output / dead-letter stream.
- Be saved to a separate correction/backfill stream.
- Trigger recomputing the window from historical storage.
- Create a new revision/epoch if the sink supports post-finalization corrections.

Do not silently accept an overly late event into a fresh state missing all prior events; the resulting aggregate would be incomplete.

## 9. Triggers and Result Emission Policies

Triggers decide when panes emit. Common forms:

- **Count trigger:** fires after N events.
- **Processing-time trigger:** fires on wall-clock intervals.
- **Event-time trigger:** fires when the watermark passes a threshold.
- **Early trigger:** fires before the window is considered on-time to cut latency.
- **Late trigger:** re-fires when late events update state.
- **Composite trigger:** combines multiple conditions.

More frequent triggers produce fresher results, yet:
- Increase sink writes.
- Increase changelog volume.
- Increase network and state-update overhead.
- Increase the likelihood downstream receives many closely spaced revisions.

Balance latency against cost and sink capacity.

### 9.1. Early Firing Does Not Mean Final Accuracy

An early result is the best snapshot at emission time based on data received so far. It can change as new events arrive. UIs or APIs should indicate provisional/estimated status if users could mistake it for a final figure.

### 9.2. Finalization Is a Separate Signal

A result can still be updated after on-time firing. Thus, "on-time" does not mean "final." Distinguish:
- On-time: watermark has passed window end.
- Late-updatable: state remains retained to accept late events.
- Finalized: policy stops accepting normal updates.
- Cleaned: state freed once checkpoints and outputs are safe.

## 10. Java 17 Example: Managing Windows and Emitting Upsert Revisions

The example below simulates an event-time tumbling window. Each event updates the aggregate and generates a new UPSERT with an incrementing revision. Watermark passing window end emits an on-time status; watermark passing end plus allowed lateness emits FINALIZE and cleans up state.

This is a single-JVM illustrative model, not a production stream processor implementation. It omits persistence, partition concurrency, complex triggers, and sink transactions.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class RevisableWindowAggregate {
    record Event(
        String eventId,
        String groupKey,
        Instant eventTime,
        long amount
    ) {}

    record WindowKey(
        String groupKey,
        Instant start,
        Instant end
    ) {}

    enum Operation {
        UPSERT,
        FINALIZE
    }

    enum Phase {
        EARLY,
        ON_TIME,
        LATE,
        FINAL
    }

    record Change(
        Operation operation,
        WindowKey key,
        long revision,
        long sum,
        long count,
        Phase phase
    ) {}

    static final class WindowState {
        long sum;
        long count;
        long revision;
        boolean onTimeFired;
        final Set<String> seenEventIds = new HashSet<>();
    }

    private final long windowMillis;
    private final Duration allowedLateness;
    private final Map<WindowKey, WindowState> states = new HashMap<>();
    private Instant watermark = Instant.MIN;

    public RevisableWindowAggregate(
            Duration windowSize, Duration allowedLateness) {
        this.windowMillis = windowSize.toMillis();
        this.allowedLateness = allowedLateness;
        if (windowMillis <= 0 || allowedLateness.isNegative()) {
            throw new IllegalArgumentException("Invalid window configuration");
        }
    }

    private WindowKey assign(Event event) {
        long eventMillis = event.eventTime().toEpochMilli();
        long startMillis =
            Math.floorDiv(eventMillis, windowMillis) * windowMillis;
        Instant start = Instant.ofEpochMilli(startMillis);
        return new WindowKey(
            event.groupKey(),
            start,
            start.plusMillis(windowMillis)
        );
    }

    public synchronized List<Change> onEvent(Event event) {
        WindowKey key = assign(event);
        Instant cleanupAt = key.end().plus(allowedLateness);

        // Window past cleanup threshold: no state left to update.
        if (!watermark.isBefore(cleanupAt)) {
            return List.of();
        }

        WindowState state = states.computeIfAbsent(
            key, ignored -> new WindowState()
        );

        // Stable event ID prevents double-counting the same event.
        if (!state.seenEventIds.add(event.eventId())) {
            return List.of();
        }

        state.sum = Math.addExact(state.sum, event.amount());
        state.count = Math.addExact(state.count, 1L);
        state.revision++;

        Phase phase = watermark.isBefore(key.end())
            ? Phase.EARLY
            : Phase.LATE;

        return List.of(new Change(
            Operation.UPSERT,
            key,
            state.revision,
            state.sum,
            state.count,
            phase
        ));
    }

    public synchronized List<Change> onWatermark(Instant nextWatermark) {
        if (nextWatermark.isBefore(watermark)) {
            throw new IllegalArgumentException("Watermark must be monotonic");
        }
        watermark = nextWatermark;

        List<Change> changes = new ArrayList<>();
        Iterator<Map.Entry<WindowKey, WindowState>> iterator =
            states.entrySet().iterator();

        while (iterator.hasNext()) {
            Map.Entry<WindowKey, WindowState> entry = iterator.next();
            WindowKey key = entry.getKey();
            WindowState state = entry.getValue();

            if (!state.onTimeFired && !watermark.isBefore(key.end())) {
                state.onTimeFired = true;
                state.revision++;
                changes.add(new Change(
                    Operation.UPSERT,
                    key,
                    state.revision,
                    state.sum,
                    state.count,
                    Phase.ON_TIME
                ));
            }

            Instant cleanupAt = key.end().plus(allowedLateness);
            if (!watermark.isBefore(cleanupAt)) {
                state.revision++;
                changes.add(new Change(
                    Operation.FINALIZE,
                    key,
                    state.revision,
                    state.sum,
                    state.count,
                    Phase.FINAL
                ));
                iterator.remove();
            }
        }

        return List.copyOf(changes);
    }

    public static void main(String[] args) {
        RevisableWindowAggregate aggregate =
            new RevisableWindowAggregate(
                Duration.ofMinutes(1),
                Duration.ofMinutes(1)
            );

        Instant base = Instant.parse("2026-12-06T10:00:00Z");

        System.out.println(aggregate.onEvent(new Event(
            "order-1", "api", base.plusSeconds(10), 50
        )));
        System.out.println(aggregate.onEvent(new Event(
            "order-2", "api", base.plusSeconds(40), 30
        )));

        System.out.println(aggregate.onWatermark(base.plusSeconds(60)));

        // Event time still inside the old window, yet event arrives late.
        System.out.println(aggregate.onEvent(new Event(
            "order-3", "api", base.plusSeconds(55), 20
        )));

        System.out.println(aggregate.onWatermark(base.plusSeconds(120)));
    }
}
~~~

Conceptual output:

~~~text
UPSERT revision=1 sum=50 phase=EARLY
UPSERT revision=2 sum=80 phase=EARLY
UPSERT revision=3 sum=80 phase=ON_TIME
UPSERT revision=4 sum=100 phase=LATE
FINALIZE revision=5 sum=100
~~~

### 10.1. What This Example Illustrates

- The same logical window key has multiple revisions.
- Late events are accepted within allowed lateness and yield a new snapshot.
- Duplicate event IDs are not added a second time.
- Watermarks must increase monotonically.
- Finalize only happens after window end plus allowed lateness.
- State is cleaned up after creating the finalize signal in this example.

In production systems, emitting `Change` and deleting state must coordinate with checkpoints or transactions. Never remove state from RAM and then crash before the `FINALIZE` output is durably persisted.

### 10.2. Limitations of the Illustrative Model

- `seenEventIds` grows with event count in the window; production needs bounded dedupe state or offsets/checkpoints.
- The example uses fixed tumbling windows; sliding/session windows require separate assignment and state-merging logic.
- A `HashMap` in one JVM does not handle cross-worker ownership or replication.
- `FINALIZE` is a control change; the sink must understand this operation.
- For overly late events, the method returns an empty list; production should return an explicit decision such as `ACCEPTED`, `DUPLICATE`, `TOO_LATE`, or emit to a side output.

## 11. Retract Model for Downstream

When downstream does not support snapshot upserts, changes can be represented using retract/add pairs.

Suppose the old aggregate is 80 and the new aggregate is 100:

~~~text
UPDATE_BEFORE key=api/window-10:00 sum=80
UPDATE_AFTER  key=api/window-10:00 sum=100
~~~

Or using deltas:

~~~text
RETRACT key=api/window-10:00 amount=-80
INSERT  key=api/window-10:00 amount=100
~~~

The two representations carry different semantics:
- `UPDATE_BEFORE/UPDATE_AFTER` describes old and new snapshots.
- Delta describes the change amount for downstream to add to an accumulator.

Never mix them. If sending `-80` then `+100`, downstream must interpret them as deltas; if sending `UPDATE_BEFORE 80` and `UPDATE_AFTER 100`, downstream must replace the row by key.

### 11.1. Retracting an Emitted Result

For example, a query emits groups whose sum exceeds 1,000:
- Before a late event, group A has sum 1,100 and was emitted.
- A late correction brings the true sum to 900.
- A no longer satisfies the condition.
- The pipeline emits `DELETE/RETRACT` for row A.

~~~mermaid
flowchart TD
    A["Aggregate A = 1,100"] --> B["Condition > 1,000"]
    B --> C["INSERT A"]
    D["Late correction -200"] --> E["Aggregate A = 900"]
    E --> F["No longer satisfies condition"]
    F --> G["DELETE / RETRACT A"]
~~~

The consumer must delete the stored row. Emitting only qualifying new results without emitting deletes leaves stale data lingering in the sink forever.

## 12. Impact on Complex Operations

### 12.1. Group By and Aggregate

A late event can change sum, count, min, max, or average. Upsert by `(groupKey, window)` usually works well when each group/window maps to a single current row.

### 12.2. Join

A late-arriving event can produce a join match that did not previously exist. Conversely, a correction or tombstone can invalidate a prior matched pair. The pipeline must then emit corresponding inserts and retractions.

### 12.3. Distinct

If a value came from only one source and that source is retracted, the distinct entry may have to disappear. State must track source counts or reference counts rather than merely a seen boolean.

### 12.4. Top-N and Ranking

When scores change, items can enter or leave the top-N. The pipeline must retract rows leaving the result set and insert/update new ones. Simply appending new leaderboards leaves consumers holding conflicting versions.

### 12.5. Session Window Merge

Two sessions may initially be treated as two separate windows. When a late event bridges the gap between them, the runtime can merge them into one larger session. In that case, retract the two old session results and emit the merged session result.

## 13. Sinks and Downstream Must Understand the Changelog

A pipeline is only correct when every downstream stage understands operation semantics.

| Sink/consumer | Appropriate handling |
| --- | --- |
| Upsert-capable database | Use stable primary key and version to overwrite |
| Materialized view | Apply insert/update/delete onto current state |
| Append-only log | Store changelog; readers reconstruct latest state |
| Downstream counter/aggregate | Consume deltas or retract/add with exact semantics |
| Dashboard snapshot | Replace values by key and revision |
| External side effect | Use compensation or dedicated business workflow |

If downstream only receives raw appends, it cannot tell on its own whether a new record is a replacement snapshot or an additive delta. Output schemas need operation, key, revision, and payload sufficient for interpretation.

### 13.1. Revisions Guard Against Out-of-Order Overwrites

In distributed systems, revision 5 may reach the sink before revision 4 due to retries or network ordering. Sinks should accept only revisions newer than the current revision:

~~~text
apply(change):
    current = read(change.key)

    if change.revision <= current.revision:
        ignore stale or duplicate change
    else:
        apply operation
        store change.revision
~~~

Checking revision and updating the row must be atomic. Reading version and writing separately lets two workers both accept updates and overwrite each other.

## 14. Checkpoints, Replay, and Exactly-Once

A late update can be re-emitted after a crash. If a sink receives the same `UPSERT` twice, key/version upserts can be idempotent. However, if a sink sums deltas twice, the result becomes wrong.

For consistent recovery, checkpoints typically include:
- Window keys and accumulator state.
- Current watermark.
- Trigger state: whether early/on-time/late already fired.
- Current revision/version.
- Processed event IDs or input offsets.
- Uncommitted pending changelogs.
- Window cleanup times.

Coordinate:
1. Updating the accumulator.
2. Producing the changelog record.
3. Durably writing output or preparing a commit.
4. Committing state/checkpoints and input offsets using appropriate transactions/barriers.

If state checkpoints before output is persisted, a crash can mark the event processed while the sink misses the correction. If output persists before the checkpoint commits, the event can replay and emit duplicates. Deduplication/versioning and transactions/outbox patterns help manage these boundaries.

Exactly-once is an end-to-end property spanning input, state, and sink. Flipping a flag on the source or consumer alone is insufficient if external side effects lack idempotency or transactions.

## 15. Retention and State Cleanup

State must be retained long enough to:
- Accept late events within allowed lateness.
- Produce required late firings.
- Recover from crashes via checkpoints.
- Complete output commits or pending changelogs.
- Perform deduplication across the possible replay horizon.

Clean up only when:
- Watermark has passed the cleanup threshold.
- No further late updates are accepted per policy.
- Finalization/output has been committed.
- Checkpoints are recent enough for recovery.
- No downstream or consumer still requires unprocessed changelogs.

Deleting state as soon as the watermark passes window end prevents late events within allowed lateness from updating the aggregate. Conversely, retaining state forever causes memory and state stores to grow without bound.

## 16. Observability and Operations

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `window_open_count` | Number of open windows |
| `window_state_bytes` | Window state size |
| `watermark_lag_seconds` | Distance between processing time and watermark |
| `late_events_total` | Events arriving after watermark/window end |
| `too_late_events_total` | Events exceeding allowed lateness |
| `early_firings_total` | Early firing count |
| `on_time_firings_total` | On-time firing count |
| `late_firings_total` | Late-event-triggered firing count |
| `changelog_upserts_total` | Upsert count |
| `changelog_retractions_total` | Retract/delete count |
| `changelog_pending_count` | Uncommitted change count |
| `stale_revision_total` | Dropped stale revisions |
| `window_finalize_delay_seconds` | Delay from cleanup threshold to finalization |

Also track:
- Late-event rate per source/partition.
- Allowed lateness sizes and state ages.
- Sink update rate.
- Gap between generated revisions and committed revisions.
- Corrections after on-time firing.
- Merged session windows.
- Events side-output or dropped.

Never use individual window keys or event IDs as high-cardinality metric labels. Use logs and traces to trace individual results.

## 17. Testing Accumulation, Replacement, and Retraction

| Scenario | Expected outcome to verify |
| --- | --- |
| Events arrive in order before window end | Early/on-time aggregates are accurate |
| Event arrives after watermark within allowed lateness | Aggregate updates with a new revision |
| Duplicate event | Not double-counted |
| Event past allowed lateness | Dropped/side-output/corrected per policy |
| Accumulating panes | New snapshot replaces old snapshot without double-summing |
| Discarding panes | Downstream adds deltas exactly once |
| Group no longer meets predicate | `DELETE/RETRACT` is emitted |
| Session windows merge | Old results retracted, merged result emitted |
| Revisions arrive out of order | Sink discards stale revisions |
| Crash before output commit | Events/state replay cleanly |
| Crash after output commit before checkpoint | Duplicates handled idempotently |
| Finalize and cleanup | No normal late updates beyond policy |
| Slow sink | Changelog applies backpressure without unbounded growth |

Invariants to verify:
- Revisions increase monotonically for the same logical result key.
- Upsert snapshots always represent the current aggregate, never a delta.
- Retracts reference an exact previously emitted result or version.
- Never delete state before outputs and checkpoints reach a safe boundary.
- Do not emit normal updates after `FINALIZE` unless the contract permits a new correction epoch.
- Consumers reconstruct identical final state when replaying the changelog.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating on-time result as final | Valid late events lost | Retain state per allowed lateness |
| Summing accumulating panes as deltas | Totals double-counted | Use upsert snapshots or retract/add |
| Writing discarding panes as snapshots | Values overwritten by small deltas | Add deltas per exact semantics |
| Emitting only new results without retracting old rows | Sink retains stale rows | Emit update/delete/retract |
| Missing logical result keys | Unclear which revision replaces which | Key by group and window |
| Missing revisions | Stale updates overwrite newer updates | Monotonically increasing version |
| Cleaning up immediately after window end | Late events cannot update | Clean up after allowed lateness |
| Treating watermarks as an absolute guarantee | Unexpected late-event loss | Define late policies and source assumptions |
| Treating retracts as numeric deltas | Downstream aggregates corrupted | Distinguish row changelogs from numeric deltas |
| Triggering irreversible side effects as if retractable | Sent emails/payments cannot be retracted | Use compensation/business workflows |
| Inconsistent checkpoints and outputs | Lost corrections or duplicates | Transactions, outbox, and idempotency |
| Not testing session merges | Stale session results remain | Test retracting two sessions and inserting the merged session |

## 19. Self-Practice Exercises

**Exercise 1 — Accumulating or Discarding?**

A window emits panes with sums 10, 25, and 40 respectively. Are these accumulating or discarding panes? How should downstream handle them?

*Hint:* Accumulating; each pane is a snapshot of the total up to emission time. Upsert by key; do not add 10 + 25 + 40.

**Exercise 2 — Delta Panes.**

A window emits deltas 10, 15, and 15. What is the final sum?

*Hint:* 40. This is how discarding panes are handled when each pane holds new contributions since the previous emission.

**Exercise 3 — Late Events.**

Window end is 12:01, allowed lateness is 30 seconds. The watermark is at 12:01:20. An event with event time 12:00:50 arrives. Can it update the window?

*Hint:* Yes, provided window state has not been cleaned up and policy allows late events; the watermark has not yet passed cleanup threshold 12:01:30.

**Exercise 4 — Retract.**

A group reaches count 11 and is emitted because of `count > 10`. A correction drops the count to 9. Which operation must downstream receive?

*Hint:* `DELETE/RETRACT` the old row because the group no longer meets the condition.

**Exercise 5 — Out-of-Order Revisions.**

A sink received revision 8 and then receives revision 7. How should it handle it?

*Hint:* Discard revision 7 as stale/duplicate; version comparison and update must be atomic.

**Exercise 6 — Session Merge.**

Two sessions emitted separately. A late event merges them into a single session. What must the changelog express?

*Hint:* Retract/delete the two old session results and insert/upsert the merged session result.

**Exercise 7 — Exactly-Once.**

State updated a late event, yet the correction output has not committed. If the worker crashes, what must checkpointing support?

*Hint:* Consistently replay events or pending changelogs; use transactions/barriers/outbox and idempotency so the sink neither loses nor double-applies the correction.

## Conclusion

**Accumulating** retains all contributions received in a window; **replacing** updates the current snapshot by logical key; **retracting** removes previously emitted results that are no longer valid. Together, these three operations underpin early results, on-time results, late events, session merges, and time-varying computations.

To implement them accurately, specify event-time windows, watermarks, allowed lateness, triggers, and accumulation modes; choose upsert or retract based on sink capabilities; attach stable logical keys and revisions; and coordinate state, changelogs, checkpoints, and cleanup. On-time results can still change during allowed lateness, while `FINALIZE` is a separate lifecycle milestone. Every downstream stage must understand the changelog so final state never suffers double-counting, lingering stale rows, or lost corrections after retries and crashes.
