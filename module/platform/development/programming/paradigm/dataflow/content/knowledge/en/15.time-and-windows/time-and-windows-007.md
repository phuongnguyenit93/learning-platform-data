# Result Emission Conditions (Triggers)

In time-based dataflow processing, placing an event into a window and emitting the window's result are two separate decisions. A window defines which data scope an event belongs to; a **trigger** defines when the system emits results from the data collected in that scope.

A window may receive data for several minutes yet emit only once upon completion. It can also emit early after a number of events, emit again as the watermark advances, and continue updating if late events arrive. Thus, a trigger is the mechanism controlling when results are emitted and how many times a window produces output.

This lesson belongs to the **Time and Windows** chapter of the `DATAFLOW_PROGRAMMING` module. The focus is distinguishing windows, watermarks, and triggers; choosing firing conditions by event time, processing time, or data count; managing early/on-time/late firings; and keeping state and outputs consistent when a trigger fires multiple times.

## 1. Windows Define Scope, Triggers Define Emission Time

Suppose a system aggregates revenue in 5-minute intervals. Window 10:00–10:05 identifies events whose event times fall in that interval. The trigger decides when to emit the current sum.

~~~mermaid
flowchart LR
    E["Events"] --> W["Assign window<br/>10:00–10:05"]
    W --> S["Window state"]
    S --> T{"Trigger condition"}
    T -->|"Count / timer / watermark"| F["Fire pane"]
    F --> O["Output"]
    S --> S
~~~

These concepts do not substitute for one another:

- **Window assignment:** maps an event to a data scope, typically based on event time, processing time, or session key.
- **Trigger:** decides when to emit a pane (an emitted result slice of the window).
- **Watermark:** an event-time progress signal used by the engine to assess data completeness along event time.
- **Allowed lateness:** the additional duration during which the window retains state to accept late events under policy.

Watermarks often drive event-time triggers, yet a watermark is not a trigger. A trigger is a rule; a watermark is a time signal observed by that rule.

A single window can emit multiple panes. For instance, a dashboard receives a provisional revenue total every 100 events, then an update when the watermark passes window end, and a final version when allowed lateness expires.

## 2. What Are Trigger Firing and Panes?

An occurrence where a trigger condition is met and instructs the operator to emit output is called a **firing**. The result emitted in that firing is commonly called a **pane**.

A window can produce:

- Early panes before the window finishes.
- An on-time pane when the event-time watermark reaches window end.
- Late panes when late-arriving events alter state after the on-time firing.
- A final pane when the system closes the window per its finality policy.

~~~mermaid
flowchart TD
    A["Window open, state accumulating"] --> B["Early firing"]
    B --> C["Watermark past window end"]
    C --> D["On-time firing"]
    D --> E["Late event within allowed lateness"]
    E --> F["Late firing"]
    F --> G["Allowed lateness expires"]
    G --> H["Final firing / cleanup"]
~~~

Exact naming and ordering depend on the framework. Some engines omit empty panes; some allow multiple late firings; some default triggers fire only at the watermark and emit no early panes. Treat this as a conceptual model, then map it to your runtime's specific API and semantics.

Triggers do not necessarily fire only once. If the condition is "every 100 events," it can fire repeatedly within the same window. If the condition is "watermark past window end," that is typically one on-time milestone; late events can trigger subsequent emissions if policy allows.

## 3. Common Trigger Condition Categories

| Trigger category | Condition | Best suited for |
|---|---|---|
| **Event-count trigger** | N events or records reached | Small-batch emission, reducing overhead |
| **Processing-time trigger** | A runtime wall-clock time is reached | Periodic dashboard refreshes |
| **Event-time trigger** | Watermark reaches an event-time mark | Emitting results aligned with data progress |
| **Inactivity/session trigger** | No events for a duration | Closing a session after an idle gap |
| **Punctuation/control trigger** | Control marker or signal received | Source signals end of a data segment |
| **Custom trigger** | Combined condition over state, timers, and data | Custom business rules |

A trigger can be configured to repeat, stop after the first firing, or continue until the window closes. Know how trigger state resets after each firing.

## 4. Event-Count Trigger: Firing After N Elements

A count trigger fires when the window has received a specified count of elements since the last reset or since window start, depending on configuration.

Example N = 3:

~~~text
Event 1 -> do not fire
Event 2 -> do not fire
Event 3 -> fire pane
Event 4 -> do not fire
Event 5 -> do not fire
Event 6 -> fire pane
~~~

Advantages:

- Produces relatively consistent batch sizes.
- Reduces sink writes compared to emitting on every event.
- Independent of clock speed.
- Useful when downstream processes data in batches.

Limitations:

- If events arrive sparsely, the window may never accumulate N items to fire.
- If events arrive in bursts, a count trigger may fire rapidly and generate heavy I/O.
- A count trigger does not prove the window is finished or complete.
- If the trigger resets counts on each firing, verify whether window state is retained or cleared so accumulated data is not lost.

Count triggers are commonly paired with processing-time or event-time triggers so sparse data still emits within a time bound.

## 5. Processing-Time Trigger: Firing on the Processing Clock

A processing-time trigger uses the runtime clock. For example, emit a snapshot every 30 seconds since window creation or since the last firing.

~~~mermaid
sequenceDiagram
    participant S as Stream processor
    participant T as Processing-time timer
    participant O as Output
    S->>T: Register timer at 10:00:30
    T-->>S: Timer fires
    S->>O: Emit current pane
    S->>T: Register next timer at 10:01:00
    T-->>S: Timer fires
    S->>O: Emit next pane
~~~

Suitable when the goal is keeping a dashboard refreshed steadily in real wall-clock time even when data arrives unevenly.

Keep in mind:

- Processing time can be delayed by slow scheduling, GC pauses, or high load.
- Timers may fire later than scheduled; do not treat scheduled timer times as strict SLAs.
- Processing-time triggers do not know which business time events belong to.
- If a late event carries an event time from an older window, a processing-time trigger may emit an update for that window at the current wall-clock time.
- Upon restore, timers must be recovered or re-registered per engine semantics.

If the system needs reporting by event hour, do not treat a processing-time trigger as proof that an event-time window is complete.

## 6. Event-Time Triggers and Watermarks

An event-time trigger fires when the watermark reaches or passes a time mark. For a window ending at 10:05, the on-time trigger usually fires once the watermark reaches or crosses 10:05 per engine convention.

~~~text
windowEnd = 10:05
onTime condition: watermark >= windowEnd
~~~

The watermark reflects the runtime's estimate of event-time progress. It does not strictly guarantee no events before 10:05 remain. Events arriving after the watermark may still be valid if the window retains allowed lateness.

Example:

- Window 10:00–10:05.
- Watermark passes 10:05: on-time trigger fires.
- An event with event time 10:03 arrives when the watermark is 10:06: this event is late yet can still be accepted.
- Allowed lateness is 2 minutes.
- When the watermark reaches 10:07, the window can finalize and state is cleaned up per policy.

Distinguish the trigger threshold from the cleanup threshold. An engine can emit an on-time pane when the watermark passes window end, while keeping state through allowed lateness to accept late events.

## 7. Combining Early, On-Time, and Late Triggers

A common dashboard policy is:

1. Emit early panes by count or processing time so users see progress.
2. Emit an on-time pane when the watermark passes window end.
3. Emit late panes when late events update the aggregate within allowed lateness.
4. Finalize and clean up state when the watermark crosses the final threshold.

~~~mermaid
flowchart TD
    W["Window state"] --> E{"Early condition?"}
    E -->|Count / timer met| EP["Emit EARLY"]
    E -->|Not yet| WT{"Watermark >= window end?"}
    EP --> WT
    WT -->|No| W
    WT -->|Yes| OP["Emit ON_TIME"]
    OP --> L{"Late event arrives?"}
    L -->|Yes, within lateness| LP["Update state, emit LATE"]
    LP --> L
    L -->|Watermark past end + lateness| F["FINAL / cleanup"]
~~~

Do not blindly emit output on every single late event. If late events arrive in bursts, batch them with a count or processing-time trigger to reduce write amplification. In exchange, downstream sees updates slightly later.

If a window must finalize cleanly in event time, define explicitly:
- On-time firing threshold.
- Allowed lateness.
- Trigger for late updates.
- Behavior for events arriving after finalization.
- State cleanup timing.

## 8. Composite and Repeating Triggers

Many systems allow combining trigger conditions. Examples:

- Fire at 100 events **or** after 10 seconds.
- Fire at 100 events **and** once the watermark passes window end.
- Fire once on the first event, then repeat every 1 minute.
- Fire early multiple times, then stop upon finalization.

This can be expressed as:

~~~text
fire when:
  countSinceLastFire >= 100
  OR processingTime >= nextTimer
~~~

With AND conditions, beware that both conditions might never be true simultaneously. For example, "100 events AND watermark past window end" will never fire if events are sparse or the watermark stalls.

A composite trigger should define:
- Precedence and AND/OR combination rules.
- Independent state for each condition branch.
- Reset behavior after firing.
- Stopping rules after finalization.
- Behavior when one branch is canceled or a timer is replaced.

Repeating triggers must avoid registering unbounded timers or leaving stale timers active after window finalization. When a window merges—such as a session window merging two sessions—trigger state and timers must also merge per engine semantics.

## 9. Trigger Firing Does Not Decide Snapshot vs. Delta

A trigger only decides **when** to emit. It does not by itself determine whether output represents the full state or only new data since the previous firing.

Two common modes:

### Accumulating Mode

Each pane contains the cumulative result from the start of the window up to that firing.

~~~text
v1: total = 150
v2: total = 220
v3: total = 250
~~~

Consumers typically upsert by result key and version. If a consumer appends and sums all three snapshots, the total erroneously becomes 620.

### Discarding Mode

After each firing, previously emitted contributions are cleared from subsequent accumulation; the next pane contains only new contributions since the prior firing (depending on operator/engine).

~~~text
pane1: delta = 150
pane2: delta = 70
pane3: delta = 30
~~~

Consumers can sum the deltas if the contract ensures no duplicates and proper ordering.

Some engines also support retractions or changelogs to withdraw prior results when late data changes a computation. That is a property of operator/sink semantics; not every trigger generates retractions automatically.

| Output mode | Contents of each pane | How consumers typically process |
|---|---|---|
| Accumulating | Cumulative snapshot | Upsert by key/version |
| Discarding | New delta since prior emission | Add delta exactly once |
| Retracting/changelog | Insert, update, or delete changes | Apply INSERT/UPDATE/DELETE/RETRACT |

When designing triggers, choose the output mode alongside the sink contract. A trigger firing at the right time still produces wrong results if consumers mistake snapshots for deltas.

## 10. Triggers, Watermarks, Allowed Lateness, and Cleanup

These four concepts are configured together yet play distinct roles:

| Component | Question answered |
|---|---|
| Window | Which data scope does an event belong to? |
| Trigger | When should a pane be emitted from current state? |
| Watermark | How far has the runtime progressed on the event-time timeline? |
| Allowed lateness | How long past the on-time boundary is state kept for late events? |
| Cleanup/retention | When are state and timers released? |

Example with window end 10:05 and allowed lateness 2 minutes:

~~~text
watermark >= 10:05 -> on-time trigger
watermark >= 10:07 -> finalization / cleanup eligible
~~~

If the trigger fires at 10:05 and deletes state immediately, a late event at 10:06 can no longer be applied. That contradicts a 2-minute allowed lateness. Hence, triggers and state lifecycle must be designed consistently.

An event arriving after state cleanup may:
- Be discarded.
- Be routed to a side output for separate handling.
- Produce a correction/revision in another pipeline.
- Trigger a late-data alert.

Choose one behavior and document it in the data contract.

## 11. Triggers for Global Windows and Unbounded Data

A global window puts data into a scope with no natural end time. Consequently, an event-time end-of-window trigger cannot fire automatically as it does for fixed windows.

Common options:
- Count triggers to emit every N events.
- Processing-time triggers to emit periodically.
- Punctuation/control markers from the source signaling segment completion.
- Custom triggers based on business conditions.
- Combined conditions plus retention to bound state.

Because global windows never close on their own, you must specify state cleanup, snapshots, and capacity limits. If emitting periodic snapshots without resetting or compacting state, state can grow unbounded. If resetting after each firing, verify that the output mode is delta and downstream handles it properly.

## 12. Triggers and Session Windows

Session windows group events of the same key within an active period; a long enough inactivity gap closes the session. When a new event arrives, two sessions can merge if the gap between them meets the threshold.

This affects triggers:
- A session's inactivity timer may be canceled or postponed when a new event arrives.
- When two sessions merge, their state and trigger state must merge accordingly.
- Session on-time/finalization depends on the engine's event-time and watermark semantics.
- Late events can bridge sessions or trigger corrections if a session was already emitted.

Do not treat a session timer as a trigger independent of window assignment. The window defines which session holds an event; the trigger decides when to emit that session's current state.

## 13. Trigger State and Checkpoint/Recovery

Triggers may maintain:
- Event count since the last firing.
- Next processing-time timer timestamp.
- Event-time mark to wait for.
- Flag indicating whether on-time firing occurred.
- Late update count or finalized status.
- Metadata for timers and composite conditions.

This state must be checkpointed together with window state. Restoring the aggregate without count/timer state can cause triggers to miss or repeat firings. Restoring a timer without the finalized flag can cause an already closed window to emit invalid output.

Sinks must also handle cases where a firing was written successfully before a checkpoint committed, causing the pane to replay after a restart. Transactions, idempotent upserts by key/version, or sequence numbers help avoid duplicate side effects.

## 14. Java 17 Example: Early, On-Time, Late, and Final Triggers

The example below simulates a 10:00–10:05 window. The trigger emits early every two events, emits on-time when the watermark reaches window end, emits late updates when late events arrive within a 2-minute allowed lateness, and emits final when the watermark reaches 10:07.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public class WindowTriggerDemo {
    record SaleEvent(String id, long amountMinor, Instant eventTime) {}

    record Pane(String kind, long totalMinor, long version) {}

    static final class WindowState {
        private final Instant windowEnd;
        private final Duration allowedLateness;

        private long totalMinor;
        private long version;
        private int eventsSinceEarly;
        private boolean onTimeFired;
        private boolean finalized;

        WindowState(Instant windowEnd, Duration allowedLateness) {
            this.windowEnd = windowEnd;
            this.allowedLateness = allowedLateness;
        }

        Pane onEvent(SaleEvent event) {
            if (finalized) {
                System.out.println("Late-after-final: " + event.id());
                return null;
            }

            totalMinor = Math.addExact(totalMinor, event.amountMinor());

            if (!onTimeFired) {
                eventsSinceEarly++;
                if (eventsSinceEarly >= 2) {
                    eventsSinceEarly = 0;
                    return emit("EARLY");
                }
                return null;
            }

            // Event arrives after on-time firing but before finalization.
            return emit("LATE");
        }

        List<Pane> onWatermark(Instant watermark) {
            List<Pane> panes = new ArrayList<>(2);
            if (!onTimeFired && !watermark.isBefore(windowEnd)) {
                onTimeFired = true;
                eventsSinceEarly = 0;
                panes.add(emit("ON_TIME"));
            }

            Instant finalAt = windowEnd.plus(allowedLateness);
            if (onTimeFired && !finalized
                    && !watermark.isBefore(finalAt)) {
                finalized = true;
                panes.add(emit("FINAL"));
            }

            return panes;
        }

        private Pane emit(String kind) {
            version++;
            return new Pane(kind, totalMinor, version);
        }
    }

    static void print(Pane pane) {
        if (pane != null) {
            System.out.println(pane.kind()
                    + " v" + pane.version()
                    + " total=" + pane.totalMinor());
        }
    }

    static void printAll(List<Pane> panes) {
        panes.forEach(WindowTriggerDemo::print);
    }

    public static void main(String[] args) {
        Instant windowEnd = Instant.parse("2026-12-06T03:05:00Z");
        WindowState window =
                new WindowState(windowEnd, Duration.ofMinutes(2));

        // Events already assigned to the same 10:00–10:05 window.
        window.onEvent(new SaleEvent(
                "E1", 100, Instant.parse("2026-12-06T03:01:00Z")));
        print(window.onEvent(new SaleEvent(
                "E2", 50, Instant.parse("2026-12-06T03:02:00Z")));

        // Watermark passes window end: emit on-time pane.
        printAll(window.onWatermark(
                Instant.parse("2026-12-06T03:05:00Z")));

        // Event time 10:04 yet arrives after on-time firing.
        print(window.onEvent(new SaleEvent(
                "E3", 30, Instant.parse("2026-12-06T03:04:00Z")));

        // Watermark passes window end + 2 minutes: finalize window.
        printAll(window.onWatermark(
                Instant.parse("2026-12-06T03:07:00Z")));
    }
}
~~~

Save as **WindowTriggerDemo.java**, compile with **javac WindowTriggerDemo.java**, and run **java WindowTriggerDemo** (Java 17 or newer). Expected output:

~~~text
EARLY v1 total=150
ON_TIME v2 total=150
LATE v3 total=180
FINAL v4 total=180
~~~

**Reading the example:**

- E1 and E2 push the count trigger to 2, emitting EARLY with sum 150.
- The watermark reaches 10:05, emitting ON_TIME with the same cumulative sum 150.
- E3 has an event time inside the old window yet arrives after on-time firing; state remains open within allowed lateness, so sum becomes 180 and emits LATE.
- The watermark reaches 10:07, marking the window FINAL.

The example uses accumulating output: each pane holds the sum from window start. Consumers must upsert by window key and version; never add the four snapshots together.

**Limitations:** this simulates one window and one simple watermark, not a production trigger engine. The code assumes events are already assigned to the right window; it does not check duplicate IDs, out-of-order watermarks, multiple partitions, timer persistence, checkpoints, or sink transactions. In real systems, late events after finalization must follow a chosen policy rather than simply logging.

## 15. Testing Triggers

Triggers should be tested with controllable data and time rather than relying on wall-clock time.

Key scenarios:

1. **Count boundary:** N-1 events do not fire; the N-th event fires exactly once.
2. **Count reset:** after firing, verify the counter resets properly and confirm which pane the next event enters.
3. **Sparse input:** count never reaches the threshold, yet a processing-time trigger still emits if configured.
4. **Watermark boundary:** test immediately before, right at, and right after window end.
5. **Late events:** events arriving after on-time yet before finalization update properly.
6. **After final:** events after cleanup are dropped, side-output, or corrected per contract.
7. **Composite triggers:** verify AND/OR behavior and state resets follow exact logic.
8. **Timer cancellation:** stale timers do not fire after a window/session merges or finalizes.
9. **Checkpoint/restore:** counts, timers, and on-time/final flags restore cleanly without unintended duplicate firings.
10. **Sink semantics:** accumulating panes are upserted; discarding panes are summed as deltas; retractions are applied properly.

Use virtual clocks or the framework's test harness where available. Testing with fixed timestamps accurately reproduces boundaries and avoids flaky real-time tests.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating watermark as a trigger | Confusing a progress signal with an emission rule | Document how triggers observe watermarks |
| Treating on-time firing as final | Dropping valid late events | Retain state per allowed lateness |
| Using only a count trigger | Sparse data may never emit | Combine with timers or watermarks |
| Using processing time to finalize event-time windows | Late events misclassified | Use watermarks and late policies |
| Repeating trigger without resetting count/timer | Fires continuously or stops firing | Define explicit trigger state transitions |
| Appending snapshot panes as deltas | Downstream totals double-count | Upsert by key/version |
| Treating discarding panes as snapshots | Losing earlier data | Explicit delta contract |
| Cleaning up right after on-time | Late events ignored despite allowed lateness | Separate on-time firing from cleanup threshold |
| Not canceling timers on session merge | Firing wrong windows or duplicate emissions | Merge/cancel timer state |
| Not checkpointing trigger state | Restores miss or repeat firings | Snapshot counts, timers, and firing flags |
| Firing too frequently | Write amplification, overloaded sink | Debounce, count/time batching |
| Global window without cleanup | State grows unbounded | Triggers + retention + capacity policy |

## 17. Workflow for Choosing a Window Trigger

When designing a trigger, determine:

1. **Output goal:** low latency, small batches, on-time reports, or final results?
2. **Time domain:** event time, processing time, or control markers?
3. **Firing condition:** count, timer, watermark, inactivity, or custom?
4. **Frequency:** fire once, repeat periodically, or threshold-based?
5. **Trigger state:** which counters, timers, or flags must be stored and reset?
6. **Late data:** what are the on-time boundary and allowed lateness?
7. **Output mode:** accumulating, discarding, or retracting/changelog?
8. **Sink contract:** append, upsert by key/version, or apply deltas?
9. **Cleanup:** when are state and timers released?
10. **Recovery:** how are trigger state, watermarks, and sink progress checkpointed?
11. **Capacity:** what are the peak panes, timers, state, and write rates?
12. **Testing:** how are boundaries, sparse inputs, late events, restores, and duplicate firings tested?

There is no single best trigger for every pipeline. The right trigger meets latency and completeness SLAs while producing output semantics the sink can process accurately.

## 18. Applied Exercise

A pipeline totals revenue per store in 5-minute tumbling windows. Configuration:

- Window: 10:00–10:05.
- Early trigger: every 2 events.
- On-time trigger: watermark reaches window end.
- Allowed lateness: 2 minutes.
- Late trigger: emit immediately when a late event is accepted.
- Output mode: accumulating.
- Sink: upsert by window key and version.

Events:

| Event | Event time | Arrival time | Amount |
|---|---|---|---:|
| E1 | 10:01 | 10:01 | 100 |
| E2 | 10:02 | 10:02 | 50 |
| E3 | 10:04 | 10:06 | 30 |
| E4 | 10:03 | 10:08 | 20 |

Assume the watermark reaches 10:05 after E2 and 10:07 after E3; before E4 arrives, the window has passed the 10:07 finalization threshold.

**Questions:**

1. Which trigger fires after E2 and what total is emitted?
2. When the watermark reaches 10:05, which pane is emitted?
3. Is E3 accepted into the window? What is the new total?
4. When the watermark reaches 10:07, what state does the window transition into?
5. Which policy should handle E4 arriving after finalization?
6. Why must a sink upserting by key/version not sum the snapshots?
7. If only a count trigger exists without a timer/watermark trigger, what risk arises with sparse data?

**Suggested Answers:**

1. The early trigger fires after E2 because 2 events arrived; cumulative total is 150.
2. The on-time trigger fires when the watermark reaches window end 10:05; the snapshot remains 150.
3. Yes. E3's event time falls in the window and arrives before finalization; the new total is 180, emitting a late pane.
4. The window becomes eligible for finalization and cleanup per the allowed lateness configuration.
5. E4 arrives after finalization; drop, side output, or correction/reconciliation per contract. Do not silently reopen cleaned state if unsupported.
6. Each pane is a cumulative snapshot of the same window; a new version replaces the old version rather than acting as an independent delta.
7. Without enough events, the trigger may never fire; results remain buffered even though the window has data. Time- or watermark-based triggers are needed.

### Key Takeaways

**A window defines which data belongs to a scope; a trigger defines when to emit results from that scope.** Count and processing-time triggers enable early emission; event-time triggers rely on watermarks for on-time emission; late triggers allow updates within allowed lateness. Trigger firing neither finalizes a window by itself nor dictates snapshot vs. delta output. Manage trigger state, timers, output modes, sink versioning, and cleanup as a unified contract so results are emitted timely and never double-counted.
