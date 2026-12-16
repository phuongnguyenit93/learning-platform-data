# Provisional Results, Progress, and Determining When to Finalize

## 1. Why Distinguish Provisional Results from Final Results?

In **Dataflow Programming**, data often arrives piece by piece. A pipeline may receive thousands of events per second, update state after each event, and emit results to a dashboard before all data for a time interval has arrived. The ability to update results as more data arrives is the core of **incremental computation**.

An early emitted result is valuable because users see trends and the system responds quickly. However, that result can change when late events arrive, an upstream branch completes, a join finds a missing record, or a computation is corrected. If downstream treats every output as final, it may send wrong notifications, double-book ledger entries, or close reports too early.

For example, consider a pipeline computing revenue over 5-minute windows. At 10:05, the orders stream has reached the end of the window, while the payments stream still has an event with event time 10:03 in transit. A dashboard can display provisional revenue; reconciliation reports should finalize only when input progress contracts permit concluding no valid data remains in the window, related computations have completed, and outputs are durably committed.

This lesson belongs to the **Incremental Computation** chapter of the **DATAFLOW_PROGRAMMING** module. We will learn how to emit provisional results, represent progress, handle updates and corrections, track watermarks/frontiers, and determine when a result can be finalized.

After this lesson, you can:

1. Distinguish provisional results, on-time results, and final results.
2. Explain how input deltas modify incremental results.
3. Choose between emitting outputs as snapshots, deltas, upserts, or retractions.
4. Measure progress via offsets, watermarks, active tasks, state, and sink commits.
5. Determine when a window or an entire graph qualifies for finalization.
6. Distinguish watermark advancement from successful checkpoints and graph completion.
7. Design idempotent sinks to receive multiple result revisions without duplicate side effects.
8. Test late events, corrections, source completion, and recovery.

## 2. Incremental Computation: Updating Results Using Changes

In traditional batch processing, a program may wait for all inputs before computing results once. In incremental computation, operators retain state and update results as more data arrives.

For example, computing sum and count:

\[
sum_{n+1}=sum_n+\Delta sum
\]

\[
count_{n+1}=count_n+\Delta count
\]

\[
average_{n+1}=\frac{sum_{n+1}}{count_{n+1}}
\]

When a new event with value 12 arrives, the operator does not need to re-read every prior event. It adds 12 to the sum, increments count by one, and recalculates the average.

### 2.1. Example of Results Changing per Event

Suppose a window receives three values: 10, 20, and 30:

| Receipt time | Sample count | Provisional sum | Provisional average |
|---|---:|---:|---:|
| After event 10 | 1 | 10 | 10 |
| After event 20 | 2 | 30 | 15 |
| After event 30 | 3 | 60 | 20 |

Each row is a revision of the same logical result. A dashboard can update its displayed value after each event, while the system tracks that the revision may still change.

### 2.2. Deltas Are Not Necessarily Just New Data

A delta can be:

- **Insert:** add a new record.
- **Update:** change the value of a known record.
- **Delete:** remove a record from the result.
- **Retraction:** withdraw a previously emitted result or contribution.
- **Correction:** emit an adjustment to fix a previously computed result.

For example, an event with value 20 is corrected to 25. If the aggregate holds a sum, the delta is `-20 + 25`, not adding 25. For counts, a correction might leave count unchanged; for averages, both sum and count must be updated accurately.

### 2.3. Not Every Computation Updates Incrementally Easily

| Computation | How to update | Notes |
|---|---|---|
| Sum | Add delta | Supports negative deltas when corrections occur |
| Count | Increment/decrement count | Requires duplicate definition |
| Average | Maintain sum and count | Cannot simply average averages if weights differ |
| Min/Max | Maintain structure supporting extremum queries | Deleting an extremum may require finding the next one |
| Distinct count | Maintain set/reference counts | State can grow large |
| Join | Buffer records awaiting match by key | Requires retention and late-counterpart handling |
| Top-K | Maintain ranking structure | Updates/deletes can promote new elements into top-K |

Incremental operator designs must specify required state and how old data edits/deletes are handled. Without sufficient state, the system may need partial or full scope recomputation.

## 3. Provisional Results and Output Contracts

An early output should carry metadata about its completion level. Downstream needs to know whether it is receiving a preview, an update, or a finalized result.

### 3.1. Result States

| State | Meaning | Can change further? |
|---|---|---|
| PROVISIONAL | Tentative result from data received up to emission | Yes |
| ON_TIME | Watermark passed the main event-time boundary of the scope | Late updates may still arrive within allowed lateness |
| CORRECTED | A prior revision was adjusted | May continue being corrected |
| FINAL | Data acceptance deadline under contract passed and computation completed | Not under normal contract |
| FAILED / INCOMPLETE | Cannot finalize due to missing inputs or processing errors | Requires retry, backfill, or publishing as incomplete |

Exact status names vary by application. What matters is that consumers can distinguish completion levels and act accordingly.

### 3.2. Outputs Must Identify Result Identity

A result message should include fields such as:

| Field | Purpose |
|---|---|
| `resultKey` | Identifies the logical result, e.g., window + group key |
| `revision` | Monotonically increasing version of the result |
| `status` | PROVISIONAL, CORRECTED, or FINAL |
| `value` | Result payload |
| `eventTimeRange` | Business time range |
| `asOfWatermark` | Event-time mark processed so far |
| `runId` / `epoch` | Identifies the run or epoch |
| `updatedAt` | Output emission timestamp |
| `sourceCompleteness` | Status of related inputs if needed |

`updatedAt` does not replace `asOfWatermark`. A result emitted at 10:10 might only reflect event-time data up to 10:02.

### 3.3. Three Emission Styles

**Accumulating snapshot:** each emission contains the full current value. Sinks can upsert by `resultKey` and accept only newer revisions.

**Delta output:** each emission carries only the change, such as sum increasing by 12 or a record being added. Consumers must apply deltas in order and be able to deduplicate.

**Retracting output:** when a previous result is no longer accurate, the operator emits a retraction to withdraw the old result and then emits the new result. Useful for joins, distincts, or aggregates with corrections.

| Output style | Advantages | Consumer requirements |
|---|---|---|
| Snapshot | Easy to display current value | Upsert by key and revision |
| Delta | Small payload, fits high-change streams | Apply in order, deduplicate |
| Retract + add | Explicitly represents changes to emitted results | Support retracts and atomic/ordered processing |

Do not send a sequence of snapshots into an append-only sink and leave consumers guessing which is last. Explicitly define revisions and how old revisions are superseded.

## 4. Triggers for Emitting Provisional Results

Operators can emit outputs on various triggers. Triggers decide **when to emit**, while watermarks/frontiers and source contracts decide **when data is eligible to finalize**.

| Trigger | When emitted | Goal |
|---|---|---|
| Per event | After every state update | Low latency |
| Count-based | Every N events | Reduce output frequency |
| Processing-time | On wall-clock intervals | Periodic dashboard updates |
| Event-time / watermark | When watermark crosses a boundary | Emit results aligned with data progress |
| End-of-input | When a bounded source signals completion | Finalize batch or partition |
| Checkpoint | When a consistent snapshot is created | Recovery and emitting recoverable state |
| External/manual | When requested by an operator | Backfill or reconciliation |

### 4.1. Triggers Are Not Proof of Finality

A processing-time timer may emit snapshots every 10 seconds, yet it does not prove event time from 10 seconds ago is complete. A successful checkpoint proves state/offsets were saved under the checkpoint protocol, not that no valid late events remain.

Similarly, `CompletableFuture` completion shows a task returned a result. `CompletableFuture.allOf` only indicates all futures in a known set finished; it cannot prove an unbounded stream has ended. In Reactive Streams, demand indicates how many items a subscriber can accept, not event-time completeness.

### 4.2. Tuning Provisional Emission Frequency

If every event produces a full snapshot, sinks can become overloaded. Options include:
- Batching multiple deltas and emitting by count.
- Emitting on processing-time intervals.
- Emitting only when values change significantly.
- Emitting previews on watermarks and corrections when late events arrive.
- Sampling for dashboards while keeping complete data in logs.

Never drop business-meaningful deltas solely to cut output volume. When coalescing, ensure the final snapshot still reflects every accepted change.

## 5. How Is Progress Measured?

Graph progress is not just the count of processed records. Multiple dimensions must be tracked:

1. **Source progress:** which offset or sequence has the source emitted/read up to?
2. **Event-time progress:** where has the watermark/frontier advanced?
3. **Operator progress:** which tasks are pending, running, or completed?
4. **State progress:** which state has updated and at which epoch is it snapshotted?
5. **Output progress:** which revision has the sink received/committed?
6. **Checkpoint progress:** how far have input positions and operator state been durably saved together?

A graph may have processed 99% of records yet still cannot finalize if the remaining 1% contains events capable of altering results. Conversely, a graph might receive no new records for several minutes yet already qualify to finalize a window if sources provide valid watermarks.

### 5.1. Offsets, Watermarks, and Checkpoints Answer Different Questions

| Signal | Answers | Does not by itself prove |
|---|---|---|
| Offset/sequence | Up to which position in the source was read? | No older event times remain |
| Watermark | Up to which event time has the source/graph committed progress? | Outputs are durably committed |
| Task completion | Did the task finish executing? | No new tasks will be spawned |
| Checkpoint | Are state and input positions saved consistently? | Sources have finished |
| Sink commit | Was output stored per durability contract? | No future corrections will occur |
| End-of-input | Has a bounded source ended? | The entire graph drained all in-flight tasks |

Tracking distinct signals clarifies whether the system is waiting on data, computation, commits, or completion confirmation.

## 6. Watermarks and Frontiers: Measuring Event-Time Progress

For time-ordered event streams, a watermark \(W\) is commonly understood as the boundary prior to which the runtime treats data as sufficiently arrived under source assumptions. If an operator receives multiple active inputs, its output watermark is usually bounded by the slowest input:

\[
W_{out}=\min(W_1,W_2,\ldots,W_n)
\]

For example, if A reached 10:20 and B reached 10:12, a join's output watermark can usually advance only to 10:12. Input B may still emit events belonging to windows before 10:12.

### 6.1. Watermarks Are Contractual Commitments

A watermark is not a mathematical proof that an older event will never arrive. It relies on source characteristics, watermark generators, heartbeats, out-of-orderness bounds, or runtime rules.

If a source violates the commitment and sends an older event, the system needs a late-event policy: accept within allowed lateness, emit corrections, route to side output, or drop with metrics.

### 6.2. Frontiers in Distributed Graphs

In a simple graph with a single event-time axis, progress can be represented by one watermark. In complex distributed graphs, progress can be multi-dimensional across partitions, epochs, or logical timestamps. When timestamps are not totally ordered, runtimes may use a **frontier** consisting of a minimal set of mutually incomparable points (an antichain).

Intuitively: a timestamp is considered complete only once the frontier has moved past it under the system's ordering relation. Thus, graph progress cannot always be collapsed into a single percentage or single timestamp.

### 6.3. Idle and Completed Inputs

An idle input can resume activity; a completed input has ended by contract. The runtime may exclude idle inputs from watermark aggregation per policy, but must prepare to handle late events if an input resumes. Completed inputs can be treated as contributing no further data.

Never assume an input is completed merely because no records arrived for a period. An explicit end-of-input or completion signal is required.

## 7. When Can a Window Finalize?

Consider an event-time window:

\[
[T,T+\Delta)
\]

Let `windowEnd = T + Δ`. If the engine uses watermarks and allowed lateness \(L\), we can model:

- **On-time firing:** watermark passed `windowEnd`.
- **Finalization/cleanup:** watermark passed `windowEnd + L`.

In this simplified example, \(W \geq windowEnd\) triggers on-time emission and \(W \geq windowEnd+L\) triggers finalization. Some engines use strict inequalities or custom trigger/cleanup semantics; follow your runtime's documentation.

### 7.1. Four Conditions Before Finalizing

A window result can finalize when:

1. **Completeness:** the watermark/frontier has passed the end time plus allowed lateness per input contract.
2. **Computation:** every accepted event in that scope has passed through relevant operators and state transitions.
3. **Consistency:** state, revision, and output align at the same consistent boundary.
4. **Durability:** the sink has committed the FINAL revision under its storage contract.

If the watermark reaches the threshold while tasks are still executing, output is not ready. If output is computed while the sink has not committed, results are not durably persisted.

### 7.2. Timeline Example

Window `[10:00, 10:05)`, allowed lateness 2 minutes:

| Point | Event/progress | Appropriate state |
|---|---|---|
| 10:01 | Receive first event | PROVISIONAL |
| 10:03 | Receive another event | PROVISIONAL new revision |
| Watermark 10:05 | Crosses window end | ON_TIME, corrections still possible |
| 10:06 | Late event with event time 10:04 arrives | CORRECTED |
| Watermark 10:07 | Crosses window end + lateness | Ready to FINALIZE |
| After sink commit | FINAL revision stored | FINAL |

This table illustrates a simplified contract; exact firing/cleanup timing depends on the engine. If a source remains active with its watermark stuck at 10:02, the window cannot finalize simply because the processing clock reads 10:07.

### 7.3. Empty Windows

If results must be emitted even for windows with no events, operators must know the required time range and have an empty-value emission policy (such as count 0). A map created lazily upon the first arriving event will not automatically generate empty windows. This matters for per-minute/hourly reporting where a missing row may be mistaken for incomplete processing.

## 8. When Can an Entire Graph Finalize?

One window can finalize while the graph continues processing subsequent windows. A bounded batch graph completes only when all sources have ended and all work generated by inputs has been processed.

For bounded graphs, overall finalization conditions typically include:

- All sources signaled end-of-input or provided a complete manifest/range.
- No in-flight messages or tasks remain capable of producing further output for the scope.
- Operators flushed all necessary buffers, state, and timers.
- All final outputs committed under the sink contract.
- Final checkpoints/manifests recorded completion positions and results if recovery/auditing is required.

### 8.1. Empty Queues Do Not Mean the Graph Has Finished

Seeing all queues empty at an instant is insufficient to conclude the graph is quiescent. A worker may be running a task that will emit new messages; an async request may be waiting on I/O; a callback may inject more events into the graph.

In distributed systems, proper mechanisms are needed to track in-flight work, barriers/epochs, credits, or termination detection. Completion conditions must include both messages in transit and tasks able to spawn new work.

### 8.2. Unbounded Streams Have No Global Finality

A continuous stream has no global end-of-input. Nonetheless, individual windows, partitions, or keys can finalize as frontiers advance past their scopes. Therefore, distinguish:
- Finality of a window.
- Finality of a partition/range.
- Finality of a batch/run.
- Completion of the entire graph.

A real-time dashboard can show provisional values for the current window alongside final values for older windows.

## 9. Checkpoints, Commits, and Finality

Checkpoints persist state for fault recovery. A checkpoint can record source offsets, operator state, and output progress at a consistent epoch. However, a checkpoint does not mean sources have completed or watermarks have passed every window.

### 9.1. Three Concepts to Keep Separate

| Concept | Purpose | Condition |
|---|---|---|
| Checkpoint complete | Consistent recovery of state/offsets | Barrier/snapshot protocol completed |
| Output committed | Sink stored output per durability contract | Transaction/ack/commit succeeded |
| Result final | No more valid updates under input contract | Frontier, lateness, and computation completed |

A result can be logically FINAL yet not yet committed to the sink. A checkpoint can succeed while current windows remain provisional.

### 9.2. Consistent Output Commits and Checkpoints

If the sink writes output first while the checkpoint has not committed, a restart may reprocess inputs and emit duplicate outputs. If the checkpoint advances ahead of durable output, a restart may skip records whose outputs were never persisted.

Use transactions spanning source/sink, idempotent upserts keyed by `resultKey + revision`, or transactional outboxes. Define a clear sequence:
1. Compute new state/revision.
2. Write output or durable outbox.
3. Commit checkpoint/offset per protocol.
4. Recovery must recognize already-written revisions to avoid repeating side effects.

### 9.3. Checkpoints Do Not Replace Progress Frontiers

Checkpoints answer "which state to recover from?" Frontiers/watermarks answer "what data can still arrive before which mark?" Both signals complement each other and must be observed separately.

## 10. Handling Corrections, Retractions, and Sinks

When a late event alters an already-emitted result, the operator needs a correction representation understood by the sink.

### 10.1. Upsert by Result Key and Revision

For snapshot outputs, use a stable key such as:

```text
resultKey = (windowStart, groupKey)
revision = 4
status = CORRECTED
value = { count: 125, sum: 8230.50 }
```

The sink applies a revision only if it is greater than the existing revision. This guards against delayed messages or retries. If the sink receives revision 3 after revision 4, it ignores the older revision.

### 10.2. Retract and Add

Some computations cannot represent corrections with simple snapshots. Operators can emit:
- Retract the previous result.
- Add the replacement result.

Consumers must process both operations within one transaction or a recoverable order. Crashing after retracting before adding makes results vanish; adding before retracting double-counts during the transition.

### 10.3. Idempotency and Duplicates

An event may be redelivered by retries or replays. Use event IDs or idempotency keys to avoid applying the same logical update multiple times. For delta outputs, deduplicate by message ID/revision; for snapshots, key-and-revision upserts are usually easier to operate.

Do not deduplicate solely by payload hash if two independent business events can share identical payloads. IDs must reflect event identity per the source contract.

### 10.4. Side Effects Cannot Self-Retract

A dashboard can overwrite displayed numbers, yet a sent email or money transfer cannot be "deleted" merely by emitting a new snapshot. For irreversible side effects:
- Wait for finality before executing the action.
- Send notifications explicitly labeled provisional if business rules allow.
- Use compensation workflows if executed actions must be amended.
- Retain revisions and audit trails to explain corrections.

## 11. Java 17 Example: Windowed Aggregation and Watermark Finalization

The following example maintains 5-minute window aggregates. Each new event produces a provisional snapshot. When the watermark crosses window end, the operator emits `ON_TIME`. Events arriving within allowed lateness trigger `CORRECTED`. Once the watermark passes window end plus allowed lateness, the operator emits `FINAL` and cleans up state.

This is a single-threaded educational model using one input watermark and a console-printing sink. Real runtimes require durable checkpoints, per-partition/input watermarks, sink commits, backpressure, and state recovery.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class IncrementalWindowDemo {
    private static final long WINDOW_SECONDS = Duration.ofMinutes(5).getSeconds();
    private static final Duration ALLOWED_LATENESS = Duration.ofMinutes(2);

    record ReadingEvent(String eventId, Instant eventTime, double value) {
        ReadingEvent {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(eventTime, "eventTime");

            if (eventId.isBlank()) {
                throw new IllegalArgumentException("eventId is blank");
            }
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException("value must be finite");
            }
        }
    }

    static final class WindowState {
        final Instant start;
        final Instant end;
        long count;
        double sum;
        long revision;
        boolean onTimeEmitted;

        WindowState(Instant start) {
            this.start = start;
            this.end = start.plusSeconds(WINDOW_SECONDS);
        }

        void add(ReadingEvent event) {
            sum += event.value();
            count++;
        }

        double average() {
            return count == 0 ? 0.0 : sum / count;
        }
    }

    private final Map<Instant, WindowState> windows = new HashMap<>();
    private final Set<String> seenEventIds = new HashSet<>();
    private Instant watermark = Instant.MIN;

    void accept(ReadingEvent event) {
        if (!seenEventIds.add(event.eventId())) {
            System.out.println("DUPLICATE eventId=" + event.eventId());
            return;
        }

        Instant start = windowStart(event.eventTime());
        Instant end = start.plusSeconds(WINDOW_SECONDS);
        Instant finalBoundary = end.plus(ALLOWED_LATENESS);

        if (!watermark.isBefore(finalBoundary)) {
            System.out.println("LATE_SIDE_OUTPUT eventId=" + event.eventId()
                + " eventTime=" + event.eventTime());
            return;
        }

        WindowState state = windows.computeIfAbsent(start, WindowState::new);
        state.add(event);

        String status = watermark.isBefore(end)
            ? "PROVISIONAL"
            : "CORRECTED";

        emit(state, status);
    }

    void advanceWatermark(Instant nextWatermark) {
        Objects.requireNonNull(nextWatermark, "nextWatermark");
        if (nextWatermark.isBefore(watermark)) {
            throw new IllegalArgumentException("watermark must be monotonic");
        }
        watermark = nextWatermark;

        Iterator<Map.Entry<Instant, WindowState>> iterator =
            windows.entrySet().iterator();

        while (iterator.hasNext()) {
            WindowState state = iterator.next().getValue();

            if (!state.onTimeEmitted && !watermark.isBefore(state.end)) {
                state.onTimeEmitted = true;
                emit(state, "ON_TIME");
            }

            Instant finalBoundary = state.end.plus(ALLOWED_LATENESS);
            if (!watermark.isBefore(finalBoundary)) {
                emit(state, "FINAL");
                iterator.remove();
            }
        }
    }

    private static Instant windowStart(Instant eventTime) {
        long bucket = Math.floorDiv(
            eventTime.getEpochSecond(), WINDOW_SECONDS);
        return Instant.ofEpochSecond(bucket * WINDOW_SECONDS);
    }

    private static void emit(WindowState state, String status) {
        state.revision++;
        System.out.printf(
            "%s window=[%s,%s) revision=%d count=%d sum=%.2f average=%.2f%n",
            status,
            state.start,
            state.end,
            state.revision,
            state.count,
            state.sum,
            state.average()
        );
    }

    public static void main(String[] args) {
        IncrementalWindowDemo demo = new IncrementalWindowDemo();

        demo.accept(new ReadingEvent(
            "evt-1", Instant.parse("2026-12-06T10:01:00Z"), 10.0));
        demo.accept(new ReadingEvent(
            "evt-2", Instant.parse("2026-12-06T10:03:00Z"), 20.0));

        demo.advanceWatermark(Instant.parse("2026-12-06T10:05:00Z"));

        // This event belongs to the same window and is within allowed lateness.
        demo.accept(new ReadingEvent(
            "evt-3", Instant.parse("2026-12-06T10:04:00Z"), 30.0));

        demo.advanceWatermark(Instant.parse("2026-12-06T10:07:00Z"));

        // The window is final; this event is sent to the late side output.
        demo.accept(new ReadingEvent(
            "evt-4", Instant.parse("2026-12-06T10:04:30Z"), 40.0));
    }
}
```

Save as **IncrementalWindowDemo.java**, compile with **javac IncrementalWindowDemo.java**, and run **java IncrementalWindowDemo** with JDK 17 or higher.

### 11.1. Interpreting Output and Example Limitations

- The first two events produce two `PROVISIONAL` versions with increasing revisions.
- Watermark 10:05 emits `ON_TIME`; the window remains open for late events within allowed lateness.
- Event 10:04 arriving afterward updates the aggregate and emits `CORRECTED`.
- Watermark 10:07 passes the 10:05 + 2-minute boundary, emitting `FINAL` and removing window state.
- Events arriving after the window finalizes are routed to `LATE_SIDE_OUTPUT`.
- Event IDs are deduplicated in memory; production needs durable dedup state with appropriate retention.
- `emit` only prints to console. Production sinks need upserts by window key/revision or retraction support; never treat console output as a durable commit.
- The example does not create empty windows. If reports need every bucket, generate windows from a schedule/requested range.
- The example uses a single composite watermark. With multiple inputs, watermarks must reflect the frontier of all relevant inputs.

### 11.2. Why Does the Code Not Finalize by Processing Time Alone?

`advanceWatermark` accepts only event-time progress marks. No timer advances the watermark by machine wall clock. If inputs stall, the watermark stalls and windows stay open. This is intentional: elapsed real time does not prove a source has finished sending events belonging to a window.

## 12. Measuring Progress and Finality

An operational dashboard should display progress layers separately:

| Metric | Meaning | Signal to investigate |
|---|---|---|
| `source_offset_lag` | Distance to source/log head | Consumer reading slowly |
| `source_watermark` | Source event-time progress | Stalled input or stalled watermark generator |
| `operator_input_frontier` | Per-input frontier | One input holding back an operator |
| `operator_output_frontier` | Progress emitted downstream | Graph cannot finalize range yet |
| `pending_tasks` | Queued or running tasks | Scheduler/worker not finished |
| `inflight_messages` | Messages in transit or processing | Graph not yet quiescent |
| `window_state_bytes` | Retained state size | Windows not cleaned up |
| `provisional_results` | Non-final result count | Scope still open |
| `late_events_total` | Events arriving after on-time boundary | Source disorder or idle policy |
| `corrections_total` | Revisions modifying emitted outputs | Sinks must support revisions |
| `sink_commit_latency` | Output commit duration | Final results waiting on durability |
| `checkpoint_duration` | Consistent snapshot duration | Recovery point may lag |

Never attach event IDs or user IDs as high-cardinality metric labels. Use controlled logs/tracing to inspect specific results.

### 12.1. Measuring Time from Provisional to Final

A useful metric is `finalization_delay`:

\[
finalizationDelay=finalCommittedAt-firstProvisionalAt
\]

This shows how long users wait from the first preview to the finalized version. Tracking p50/p95/p99 by source, window size, and workload helps uncover slow inputs or overly large allowed lateness.

### 12.2. Tracking Revisions and Corrections

For each result key, observe:
- Latest emitted revision.
- Latest committed revision.
- First provisional timestamp.
- On-time and final timestamps.
- Correction/late event count.
- Reason not yet final: watermark, pending tasks, incomplete source, or uncommitted sink.

This answers "why is it not final yet?" rather than displaying a generic `PENDING` label.

## 13. Procedure for Determining Whether a Result Can Finalize

### Step 1 — Define Result Scope

Specify `resultKey`, window/range, group key, involved sources/partitions, and transform version. Avoid vague questions like "is all data done?" when finalizing a single window.

### Step 2 — Verify Input Contracts

Identify bounded vs. unbounded sources, retention, watermark guarantees, idle policies, late-event policies, and mandatory sources. Never use arbitrary timeouts to assume mandatory inputs finished.

### Step 3 — Check Frontiers/Watermarks

For windows, verify the frontier has passed end time plus allowed lateness per runtime semantics. For multi-dimensional graphs, check all relevant frontiers rather than one aggregated timestamp.

### Step 4 — Drain Computation Within Scope

Ensure all accepted events for that scope have passed through operators, all joins/state transitions completed, and no in-flight tasks remain capable of producing corrections.

### Step 5 — Verify State and Output Revisions

Ensure state versions/revisions are consistent, no updates await commit, and all corrections apply in order.

### Step 6 — Commit to Sink

Await sink confirmation of durable commit. If the sink is asynchronous, hold status `FINALIZING` until commit completes.

### Step 7 — Record Manifest/Finality Marker

Persist scope, source offsets/frontiers, transform version, final revision, commit ID, and finalization time. This metadata supports auditing, replay, and reconciliation.

### Step 8 — Clean Up State per Policy

Delete state only when no valid late updates remain under contract and recovery no longer needs that snapshot. Retain manifests or separate archives if auditing requires them.

## 14. Common Mistakes

**Calling every output final.** Dashboards may display provisional snapshots; consumers must inspect status and revision.

**Finalizing by processing clock.** Wall-clock time passing window end does not prove all event-time inputs have arrived.

**Treating watermarks as sink commit confirmation.** Watermarks measure data progress; sink commits provide durability.

**Treating checkpoints as source completion.** Checkpoints succeed routinely while streams keep running.

**Assuming empty queues mean graph quiescence.** Running tasks or in-flight messages can generate more work.

**Ignoring corrections/retractions.** Late events can invalidate previously emitted results.

**Appending every snapshot without revisions.** Consumers cannot tell which snapshot supersedes another and may double-count.

**Deduplicating by payload alone.** Two distinct business events can legitimately carry identical payloads.

**Finalizing windows with uncontrolled side effects.** Replays or retries can send duplicate emails or payments.

**Deleting state immediately at on-time firing.** With allowed lateness, operators can no longer update results.

**Failing to distinguish idle vs. completed inputs.** Idle sources can resume and emit historical events.

**Measuring percentage progress without a denominator.** Unbounded streams have no known total record count for reliable percent completion.

## 15. Testing Provisional Results and Finality

| Scenario | Setup | What to prove |
|---|---|---|
| Incremental update | Send events sequentially | Revision and aggregates increment accurately |
| Provisional output | Emit before watermark crosses end | Consumers receive provisional status |
| On-time firing | Watermark crosses end | On-time result emitted |
| Late correction | Event arrives within allowed lateness | Result updates accurately |
| Finalization | Watermark crosses end + lateness | State finalizes and cleans up |
| Too-late event | Event arrives after final boundary | Side output/drop policy triggers |
| Watermark stall | One input stops advancing | Results do not finalize wrongly |
| Multiple inputs | One fast input, one slow input | Frontier/min reflects the slow input |
| Sink failure | Computation finishes, commit fails | Do not declare durable final |
| Crash after sink write | Output written, checkpoint uncommitted | Retries do not duplicate |
| Crash before sink write | Checkpoint has not passed output | Inputs are reprocessed |
| Duplicate event | Same event ID sent multiple times | Delta is not added twice |
| Retraction | Edit/delete old contribution | Consumers apply corrections accurately |
| End-of-input | All bounded sources finish | Graph drains before finalizing batch |
| In-flight task | Queues empty while task runs | Quiescence is not declared prematurely |

### 15.1. Invariants to Verify

- Revisions for the same `resultKey` increase monotonically.
- Newer snapshots replace older snapshots by revision.
- Deltas with the same message ID are never applied twice.
- Watermarks/frontiers never regress per contract.
- Never finalize before passing allowed lateness.
- Never finalize while computations capable of producing corrections remain.
- `FINAL` is published only after durable sink commit succeeds.
- Checkpoints align source positions, operator state, and output progress.
- Bounded batch graphs complete only after end-of-input and draining in-flight work.
- Late events after finalization route per the published policy.

## 16. Lab Exercise: Building a Dashboard with Provisional and Final Results

### Context

A transaction monitoring system receives events from `orders` and `payments`. A dashboard displays total amounts over 5-minute windows. Payment events may arrive up to 2 minutes late under the source contract. The finance team needs a final version for reconciliation.

### Requirements

Design a pipeline with two output modes:
- Fast-updating dashboard previews.
- Final aggregates emitted only after scope data qualifies for finalization.

Each output contains `resultKey`, `revision`, `status`, `value`, `asOfWatermark`, and `transformVersion`.

### Implementation Steps

1. Create aggregate state by window and currency.
2. Update sum/count via deltas as new events arrive.
3. Emit provisional snapshots on count or processing-time triggers.
4. Aggregate watermarks across `orders` and `payments`.
5. Emit on-time results when the watermark crosses window end.
6. Retain state across the 2-minute allowed lateness.
7. Apply late payment events using corrections or retract/add.
8. Emit the final revision when the watermark crosses end + lateness.
9. Upsert into the sink by result key and revision; deduplicate by event ID.
10. Mark final only after durable sink commit.
11. Test idle sources, stalled watermarks, duplicates, late events, and sink failures.
12. Persist a final manifest containing source frontiers, transform version, and commit ID.

### Acceptance Criteria

- Dashboard receives provisional outputs before window finalization.
- Both inputs participate in determining the watermark.
- Slow inputs prevent premature window finalization.
- Late events within allowed lateness update aggregates.
- Events past the final boundary follow the side-output/drop policy.
- Older revisions do not overwrite newer revisions.
- Sink retries produce no duplicate side effects.
- Final markers appear only after commit.
- Metrics explain why results remain provisional or finalizing.
- Bounded batches report completion only after end-of-input and graph draining.

## 17. Checklist Before Finalizing Incremental Results

1. **Scope:** does the result belong to a window, partition, key, batch, or the whole graph?
2. **Output contract:** snapshot, delta, upsert, or retract?
3. **Revision:** how do consumers identify the latest version?
4. **Input completeness:** which sources are required and which watermarks/frontiers apply?
5. **Late data:** what are the allowed lateness and correction policies?
6. **Progress:** are offsets, watermarks, tasks, state, outputs, and checkpoints tracked separately?
7. **Quiescence:** can any in-flight message/task still produce output?
8. **Consistency:** do state, revisions, and outputs share one commit boundary?
9. **Durability:** has the sink confirmed the final commit?
10. **Idempotency:** can retries/replays produce duplicates or repeat side effects?
11. **Cleanup:** is state deleted only once no valid updates remain and recovery no longer needs it?
12. **Audit:** is there a manifest containing source frontier, transform version, revision, and commit ID?
13. **Unbounded input:** are results finalized per window/key rather than waiting for an infinite graph to end?
14. **Failure:** if the sink or checkpoint fails during finalization, where does recovery resume?

Provisional results help pipelines respond early, while progress and finality determine when results are trustworthy enough for business use. Watermarks/frontiers indicate up to where data may still arrive; computation progress shows whether related tasks have finished; sink commits confirm results are durably stored. Only when all these conditions satisfy the scope's contract should the system publish FINAL results. For unbounded streams, finalize by window, partition, or key; never wait for the whole graph to finish.
