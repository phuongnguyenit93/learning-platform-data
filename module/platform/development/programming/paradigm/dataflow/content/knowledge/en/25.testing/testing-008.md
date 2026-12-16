# Controlling Time to Test Windows and Late-Arriving Records

> **Key idea:** Testing streaming pipelines requires controlling event time, processing time, and watermarks. Relying solely on wall-clock time or `Thread.sleep` makes tests flaky and makes late-event scenarios hard to reproduce. Apache Beam provides `TestStream` to emit timestamped elements, advance watermarks, and advance processing time step by step. This enables deterministic testing of windows, triggers, panes, allowed lateness, and cleanup, proving the pipeline handles events arriving before, within, and after the acceptance horizon.

This lesson belongs to the **Testing** chapter of the **DATAFLOW_PROGRAMMING** module. It connects the dataflow model to time-based pipeline testing: sources emit events, windows group data, watermarks track event-time progress, triggers emit results, and state is retained until allowed lateness expires. The focus is using `TestStream`, `TestPipeline`, and `PAssert` to test windows, late records, processing-time triggers, pane accumulation, and cleanup boundaries without depending on the host machine's wall clock.

## 1. Why control time during testing?

In batch pipelines, datasets are finite, so tests can supply a fixed input set and inspect outputs. In streaming, data arrives continuously and results depend on time.

An event may:
- Arrive before the watermark passes the end of its window.
- Arrive after the window has emitted an on-time pane yet still within allowed lateness.
- Arrive after the window's state has expired.
- Arrive early in processing time while carrying a future event timestamp.
- Arrive late in event time even though it is processed immediately upon receipt.

If a test simply emits data and waits a few seconds, it does not precisely control watermarks or triggers. Host wall-clock speed, schedulers, and test runners can make outcomes vary across runs.

~~~mermaid
flowchart LR
    E["Timestamped events"] --> W["Window assignment"]
    W --> M["Watermark progress"]
    M --> T["Trigger"]
    T --> P["Pane output"]
    P --> A["Assertions"]
    L["Late event"] --> W
~~~

Time-based testing must control both when an event appears and how far the system believes event time has progressed.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish event time, processing time, and ingestion time.
2. Explain windows, watermarks, triggers, panes, and allowed lateness.
3. Use `TestStream` to emit events with intentional timestamps.
4. Advance watermarks and processing time without `sleep`.
5. Test on-time panes, late panes, and past-horizon events.
6. Test accumulation modes and pane contents.
7. Write per-window assertions without assuming global order.
8. Structure deterministic tests for fixed, sliding, and session windows.

## 2. Three time concepts to distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred per its attached timestamp | Order created at 10:02 |
| **Processing time** | When a worker processes the event | Worker processes event at 10:05 |
| **Ingestion time** | When the ingestion system receives the event | Broker receives event at 10:03 |

An event occurring at 10:02 may experience network delay and reach the pipeline at 10:05. Event time is 10:02, whereas processing time is around 10:05. Under event-time windowing, the event belongs to the 10:00–10:05 window even though the worker received it near the window's end.

Tests must specify which timestamp is used. If a pipeline accidentally substitutes processing time for event time, tests may pass while business results drift.

### 2.1. Timestamps are part of the input contract

For each event, specify:
- Whether the timestamp originates from the producer or is assigned by the source.
- Whether units are milliseconds, microseconds, or seconds.
- Timezone and conversion rules.
- How much missing or skewed timestamp drift is allowed.
- Whether future timestamps are permitted.
- Whether replayed events retain their original timestamps.

In tests, assign timestamps explicitly via `TimestampedValue`. Never let results depend on when the test happens to run.

## 3. Windows define data boundaries

Windows partition a stream into finite intervals for aggregation or timed emission.

| Window type | Rule | Use case |
| --- | --- | --- |
| Fixed | Non-overlapping fixed intervals | Total transactions every 5 minutes |
| Sliding | Potentially overlapping intervals | Event counts over 10 minutes updated every minute |
| Session | Groups events separated by inactivity gaps | User activity sessions |

With 5-minute fixed windows, an event at 10:02 falls into `[10:00, 10:05)`. Windows are typically half-open intervals: inclusive of start, exclusive of end. An event exactly at 10:05 belongs to the next window.

### 3.1. Boundary tests

Always test timestamps at:
- Just before window end.
- Exactly at window end.
- Just after window end.
- Exactly at the next window's start.

A single-millisecond bug or seconds/milliseconds unit mixup can place events in the wrong window. Use explicit, readable boundary timestamps.

## 4. Watermarks track event-time progress

A watermark is the system's estimate of event-time completeness: the system believes most events with timestamps earlier than the watermark have been observed.

A watermark:
- Is not a wall-clock timer.
- Is not the timestamp of the latest event received.
- May advance slower than processing time.
- May differ across sources or partitions.
- Signals when windows trigger and clean up state.

Once the watermark passes the end of a window, the on-time trigger can fire. Afterward, if allowed lateness remains active, late-arriving events can still produce late panes.

~~~mermaid
flowchart LR
    T0["Window starts"] --> T1["Events arrive"]
    T1 --> T2["Watermark passes window end"]
    T2 --> T3["On-time pane"]
    T3 --> T4["Allowed lateness period"]
    T4 --> T5["Late event / late pane"]
    T5 --> T6["Window state cleanup"]
~~~

### 4.1. Watermarks and late events

An event is late based on the relationship between its timestamp and the current watermark. An event belonging to an older window that arrives after the watermark passed the window's end can trigger a late firing as long as state remains within allowed lateness.

Watermarks are estimates. In production, sources may advance watermarks slowly due to idle partitions, delayed events, or incomplete metadata. `TestStream` lets you set exact watermarks to test each case deterministically.

## 5. Triggers and panes

Triggers govern when a window emits results. A single window can emit multiple panes:
- **Early pane:** emitted before the watermark passes the end of the window.
- **On-time pane:** emitted when the watermark passes the end of the window.
- **Late pane:** emitted after on-time when an accepted late event arrives.

Accumulation mode determines each pane's contents:
- **Accumulating:** subsequent panes contain accumulated state from the start of the window.
- **Discarding:** subsequent panes contain only new data since the previous firing.

Example for a window receiving two events:
- On-time pane has `count = 1`.
- One late event arrives.
- Late pane has `count = 2` in accumulating mode.
- Late pane has `count = 1` in discarding mode.

The sink must know whether panes are cumulative snapshots or deltas. If a sink appends both `1` and `2` and sums them, revenue could be counted as `3` instead of `2`.

### 5.1. Allowed lateness

Allowed lateness specifies how long window state is retained after the watermark passes the end of the window. Events arriving within this horizon can be accepted and trigger late panes.

Once the watermark passes `windowEnd + allowedLateness`, state may be cleaned up and new events for that window are normally dropped per default policy.

Allowed lateness is not a wait duration measured from the first event's arrival. It is measured relative to the window end and the watermark.

## 6. `TestStream` as the test's controllable clock

Apache Beam `TestStream` is a test source for streaming pipelines. It lets you script an ordered sequence of events:
- `addElements`: emit elements, optionally with explicit timestamps.
- `advanceWatermarkTo`: advance the watermark to an `Instant`.
- `advanceProcessingTime`: advance processing time by a duration.
- `advanceWatermarkToInfinity`: terminate input with an infinite watermark.

Skeleton example:

~~~java
TestStream<String> events =
    TestStream.create(StringUtf8Coder.of())
        .addElements(
            TimestampedValue.of("order-1", new Instant(60_000L))
        )
        .advanceWatermarkTo(new Instant(6 * 60_000L))
        .advanceWatermarkToInfinity();
~~~

`TestStream` drives the pipeline's logical time. It does not wait six real wall-clock minutes for the watermark to reach minute six.

### 6.1. Watermarks must advance monotonically

Watermarks only move forward. You cannot:
1. Advance the watermark to 10 minutes.
2. Move it back to 8 minutes.
3. Expect the pipeline to forget it saw watermark 10.

To simulate a late event, advance the watermark past the window end first, then emit an element with a timestamp belonging to the older window. The watermark stays where it is or keeps advancing; the new event's timestamp can be earlier than the watermark.

### 6.2. Processing time is independent of the watermark

`advanceProcessingTime(Duration)` shifts processing time. It does not automatically advance the event-time watermark.

This matters when testing combined triggers:
- Event-time triggers wait on the watermark.
- Processing-time triggers wait on processing time.
- A test can advance processing time while holding the watermark.
- Then advance the watermark without adding extra processing time.

## 7. Structure of a pipeline test

A Beam test typically uses:
- `TestPipeline` to build the test pipeline.
- `TestStream` to control inputs and time.
- Windows/triggers to configure semantics.
- `PAssert` to assert outputs.
- `DirectRunner` or a compatible test runner to execute.

Skeleton example:

~~~java
@Test
public void countsEventsInWindow() {
    TestPipeline pipeline = TestPipeline.create();

    TestStream<String> input = TestStream
        .create(StringUtf8Coder.of())
        .addElements(
            TimestampedValue.of("shop-A", new Instant(60_000L)),
            TimestampedValue.of("shop-A", new Instant(120_000L))
        )
        .advanceWatermarkTo(new Instant(6 * 60_000L))
        .advanceWatermarkToInfinity();

    PCollection<KV<String, Long>> counts = pipeline
        .apply("Events", input)
        .apply("FiveMinuteWindow",
            Window.<String>into(
                FixedWindows.of(Duration.standardMinutes(5))
            ))
        .apply("CountPerShop", Count.perElement());

    PAssert.that(counts)
        .containsInAnyOrder(KV.of("shop-A", 2L));

    pipeline.run().waitUntilFinish();
}
~~~

Both events at minute 1 and minute 2 fall into window `[0, 5 minutes)`. The watermark advances to minute 6 past the window end, then to infinity to terminate the test stream.

The example uses Joda `Instant`/`Duration` per standard Beam Java APIs. Match your project's Beam SDK version and dependencies.

## 8. Testing on-time window results

First verify the baseline without late events:
1. Emit one or more events with timestamps inside the window.
2. Advance the watermark past the window end.
3. Wait for the on-time trigger to fire.
4. Close the source.
5. Assert window outputs.

No `sleep` is needed. If the test fails to advance the watermark past the window end, the on-time trigger may never fire even after long processing-time pauses.

Example:
- Window: `[0, 5 minutes)`.
- Event timestamps: 1 minute and 2 minutes.
- Watermark: 6 minutes.
- Expected count: 2.

This is the foundational test before introducing late events or early triggers.

## 9. Testing late events within allowed lateness

The example below simulates:
- First event belongs to the 0–5 minute window.
- Watermark advances to minute 6 and emits the on-time pane.
- An event timestamped at minute 4 arrives after the watermark but within allowed lateness.
- Watermark advances to minute 8 to clean up the window.
- Another event for the old window arrives past the horizon and is dropped.

~~~java
@Test
public void emitsOnTimeAndLatePanes() {
    TestPipeline pipeline = TestPipeline.create();

    TestStream<String> events = TestStream
        .create(StringUtf8Coder.of())
        .addElements(
            TimestampedValue.of("shop-A", new Instant(60_000L))
        )
        .advanceWatermarkTo(new Instant(6 * 60_000L))
        .addElements(
            TimestampedValue.of("shop-A", new Instant(4 * 60_000L))
        )
        .advanceWatermarkTo(new Instant(8 * 60_000L))
        .addElements(
            TimestampedValue.of("shop-A", new Instant(3 * 60_000L))
        )
        .advanceWatermarkToInfinity();

    PCollection<KV<String, Long>> counts = pipeline
        .apply("Events", events)
        .apply("WindowWithLateData",
            Window.<String>into(
                FixedWindows.of(Duration.standardMinutes(5))
            )
            .triggering(
                AfterWatermark.pastEndOfWindow()
                    .withLateFirings(
                        AfterPane.elementCountAtLeast(1)
                    )
            )
            .withAllowedLateness(Duration.standardMinutes(2))
            .accumulatingFiredPanes())
        .apply("CountPerShop", Count.perElement());

    IntervalWindow firstWindow = new IntervalWindow(
        new Instant(0),
        new Instant(5 * 60_000L)
    );

    PAssert.that(counts)
        .inWindow(firstWindow)
        .containsInAnyOrder(
            KV.of("shop-A", 1L),
            KV.of("shop-A", 2L)
        );

    pipeline.run().waitUntilFinish();
}
~~~

Reading the timeline:
- Minute-1 event arrives before the watermark.
- Minute-6 watermark passes window end at minute 5; on-time pane has count 1.
- Minute-4 event arrives while watermark is 6; it is late yet still within the 2-minute allowed lateness.
- Late trigger emits the accumulated pane with count 2.
- Minute-8 watermark passes the minute-7 cleanup horizon; minute-3 event arrives too late and does not change the output.

The assertion uses `inWindow` to scope checks to the target window. `containsInAnyOrder` avoids relying on runner emission order.

### 9.1. What must be verified separately?

The test above checks the pane values emitted for the window. If you must verify exact timing metadata (`EARLY`, `ON_TIME`, or `LATE`), expose `PaneInfo` in a test `DoFn` as shown in Section 12.

Do not infer pane timing solely from count values. Two panes with the same value can still come from different firings.

## 10. Testing events past allowed lateness

Too-late events arrive after the watermark has passed `windowEnd + allowedLateness`. By default, events targeting an already cleaned-up window produce no new panes.

Verify:
- The event genuinely belongs to the expired window.
- The watermark has passed the cleanup horizon.
- The event does not alter aggregate outputs.
- Other windows continue processing normally.
- If business rules require retaining too-late events, a separate path handles them.

Do not assume Beam automatically routes all too-late events to a side output. If dead-lettering for too-late data is required, design an explicit classification and storage mechanism—such as comparing timestamps against watermarks at the source/ingestion boundary or retaining an event log for reconciliation.

### 10.1. A late event is not a malformed event

A too-late event can still be valid from a business perspective. It simply no longer fits the current window's lifecycle.

Options include:
- Writing to a late-event audit stream.
- Recomputing the window from durable source storage.
- Emitting a correction event.
- Accepting the drop if SLAs allow.

Document the policy in the data contract.

## 11. Controlling processing-time triggers

A trigger can emit an early pane after a processing-time delay from the first element:

~~~java
Window.<String>into(
    FixedWindows.of(Duration.standardMinutes(5))
)
.triggering(
    AfterWatermark.pastEndOfWindow()
        .withEarlyFirings(
            AfterProcessingTime.pastFirstElementInPane()
                .plusDelayOf(Duration.standardMinutes(1))
        )
        .withLateFirings(
            AfterPane.elementCountAtLeast(1)
        )
)
.withAllowedLateness(Duration.standardMinutes(2))
.accumulatingFiredPanes();
~~~

`TestStream` can advance processing time to fire the early trigger:

~~~java
TestStream<String> events = TestStream
    .create(StringUtf8Coder.of())
    .addElements(
        TimestampedValue.of("shop-A", new Instant(60_000L))
    )
    .advanceProcessingTime(Duration.standardMinutes(1))
    .advanceWatermarkTo(new Instant(6 * 60_000L))
    .advanceWatermarkToInfinity();
~~~

Timeline:
1. Element is added.
2. Processing time advances one minute, enabling the early trigger to fire.
3. Watermark advances past window end, enabling the on-time trigger.
4. Source terminates.

### 11.1. Processing time is not event time

Calling `advanceProcessingTime` alone does not advance the watermark. A test advancing only processing time may fire early panes without ever firing on-time panes.

Conversely, advancing the watermark does not satisfy a processing-time delay. Tests must drive whichever clock the trigger actually watches.

## 12. Checking `PaneInfo` and pane timing

To distinguish `EARLY`, `ON_TIME`, and `LATE`, add a test-only `DoFn` converting pane metadata into easily assertable outputs.

~~~java
static class DescribePaneFn
    extends DoFn<KV<String, Long>, String> {

    @ProcessElement
    public void process(
        @Element KV<String, Long> value,
        PaneInfo paneInfo,
        OutputReceiver<String> output
    ) {
        output.output(
            value.getKey()
                + "=" + value.getValue()
                + ":" + paneInfo.getTiming()
                + ":index=" + paneInfo.getIndex()
        );
    }
}
~~~

Apply after the aggregate:

~~~java
PCollection<String> paneDescriptions =
    counts.apply("DescribePanes", ParDo.of(new DescribePaneFn()));
~~~

When tests have early, on-time, and late firings, you can assert timing and pane indices per scenario. Remember:
- Pane index starts at 0 per window.
- Pane timing can be `EARLY`, `ON_TIME`, `LATE`, or `UNKNOWN`.
- Pane index and `isLast` have their own semantics.
- Avoid coupling to pane index if the test only needs business results.

When runners or triggers differ, verify exact contracts before over-constraining pane details.

## 13. Accumulating and discarding panes

The two accumulation modes produce different outputs when a window fires multiple times.

| Mode | On-time pane | Late pane after one new event | Typical matching sink |
| --- | --- | --- | --- |
| Accumulating | Total from window start | New total including old and new events | Upsert/snapshot per window |
| Discarding | Data since previous firing | Only new data since previous firing | Append/delta with summing consumer |

To test accurately:
1. Use the same `TestStream` with on-time and late events.
2. Run a pipeline with `accumulatingFiredPanes`.
3. Run an equivalent pipeline with `discardingFiredPanes`.
4. Assert pane outputs separately for each mode.
5. Verify the sink never adds cumulative snapshots as deltas.

Accumulating example:
- On-time: 10 transactions.
- Late: 2 additional transactions.
- Next pane: 12 transactions.

Discarding example:
- On-time: 10 transactions.
- Late: next pane contains 2 new transactions.

Never sum 10 + 12 in accumulating mode.

## 14. Testing fixed, sliding, and session windows

### 14.1. Fixed windows

Test boundary events to confirm elements right at `end` land in the next window. Use `PAssert.inWindow` for each `IntervalWindow` so windows never cross-contaminate.

### 14.2. Sliding windows

One event can belong to multiple overlapping windows. Tests should check:
- Window duration.
- Period/slide.
- How many windows an event joins.
- Late events updating every still-open window.
- Cleanup per each window's end and allowed lateness.

Do not assert only total output count; assert specific key windows.

### 14.3. Session windows

Session windows group nearby events separated by a gap duration. A late event can merge two previously separate sessions if its timestamp bridges the gap.

Session tests should cover:
- Two events inside one session.
- Events farther apart than the gap creating a new session.
- A late event merging two sessions.
- Watermarks and allowed lateness cleaning up sessions.
- Results after merging and pane updates.

Because session windows merge dynamically, never assume an event stays in a single fixed window from the start.

## 15. Assigning timestamps before windowing

If a source does not provide accurate timestamps, use `WithTimestamps` to attach event time from a business field.

~~~java
PCollection<OrderEvent> timestamped = rawEvents.apply(
    "AssignEventTime",
    WithTimestamps.of(
        event -> new Instant(event.eventTimeMillis())
    )
);
~~~

Test timestamp assignment with:
- Normal timestamps.
- Missing or null timestamps.
- Wrong units.
- Far-future timestamps.
- Timestamps older than the watermark.
- Window-boundary timestamps.

Never call `Instant.now()` inside a transform when deterministic event-time testing is the goal. Supply timestamps in the inputs.

## 16. Multiple sources and independent watermarks

A graph can join multiple `PCollection`s arriving from distinct sources. Each source's watermark can advance at a different pace. Downstream watermarks are typically constrained by the slower source or incomplete inputs.

When testing multiple sources:
- Control each `TestStream`'s watermark explicitly.
- Do not assume two sources emit at the same cadence.
- Check whether an idle source stalls downstream watermarks.
- Test events from a slow source arriving after on-time firings.
- Check whether join state remains alive during allowed lateness.

When testing relative timing across sources, design an explicit timeline for each source rather than relying on runner thread scheduling.

## 17. Per-window assertions and output contents

`PAssert` can verify:
- Unordered element collections.
- Outputs within a specific window.
- Element counts.
- Custom predicates via `satisfies`.
- Singleton outputs when one value is expected.

Example:

~~~java
PAssert.that(windowedCounts)
    .inWindow(expectedWindow)
    .containsInAnyOrder(
        KV.of("shop-A", 2L),
        KV.of("shop-B", 1L)
    );
~~~

Use per-window assertions to avoid mixing panes across windows. When multiple firings occur, clarify whether the test checks:
- All emitted panes.
- Only the final pane.
- One pane by timing.
- The final sink state after upsert/merge.

Asserting only a final total can miss premature firings or duplicate panes.

## 18. Deterministic tests: avoiding `sleep` and wall-clock time

Never write:

~~~java
Thread.sleep(5_000);
assertEquals(expected, result);
~~~

`sleep` does not guarantee watermarks advanced or triggers ran. It merely slows tests and causes flakiness.

Instead:
- Use `TestStream` to add timestamped elements.
- Use `advanceWatermarkTo` to fire event-time triggers.
- Use `advanceProcessingTime` for processing-time triggers.
- Use `advanceWatermarkToInfinity` to end input.
- Use `PAssert` to wait for pipeline assertions to finish.
- Use latches/barriers only when testing concurrency outside Beam's clock.

Deterministic tests should use fixed timestamps and test boundaries explicitly. Never use current system time or unseeded random timestamps.

## 19. Common mistakes

### 19.1. Confusing processing time with event time

Advancing processing time does not advance the watermark. Event-time triggers may still stay silent.

### 19.2. Failing to advance the watermark past window end

Having elements in a window does not mean an on-time pane will emit. You must advance the watermark past the window end.

### 19.3. Adding a "late" event before the watermark passes end

At that point the event is still on-time. To test late events, advance the watermark first, then emit the older timestamp.

### 19.4. Emitting past allowed lateness while expecting a late pane

State may already be cleaned up. Align watermarks and event timestamps with the timeline.

### 19.5. Using `sleep` to wait for triggers

`sleep` does not drive watermarks. Use `TestStream`.

### 19.6. Assuming `PCollection` is ordered

Distributed runners may emit outputs in any order. Use `containsInAnyOrder` or assert dedicated ordering contracts.

### 19.7. Not checking accumulation mode

Subsequent panes may be cumulative snapshots or deltas. Sinks must match the semantics.

### 19.8. Over-constraining tests to pane indices

If business logic only needs final totals, asserting pane indices can couple tests unnecessarily to implementation details. Assert pane metadata only when it is part of the protected contract.

### 19.9. Assuming too-late events automatically enter a DLQ

Windowing does not automatically send dropped post-lateness events to dead-letter outputs. Design an explicit late-data route.

## 20. Workflow for designing a late-data test

1. **Choose window:** fixed, sliding, or session.
2. **Choose timestamps:** assign event times for each input.
3. **Choose watermark milestones:** before end, past end, and past allowed lateness.
4. **Choose triggers:** on-time, early, and late firings.
5. **Choose accumulation mode:** accumulating or discarding.
6. **Build `TestStream`:** arrange `addElements` and time advances along the timeline.
7. **Run transforms:** apply windows, triggers, aggregates, and sink logic under test.
8. **Assert per window:** check panes and results.
9. **Test too-late:** emit events past the cleanup horizon.
10. **Test boundaries:** events right at start/end and skewed timestamps.
11. **Test faults:** source restarts, duplicates, late bursts, and sink retries.
12. **Run on compatible runners:** confirm `TestStream` and semantics are supported.

A well-written test clearly expresses the timeline in minutes/seconds and expected panes. Reviewers can read the test and immediately see why an event is on-time or late.

## 21. Sample timeline table

Assume fixed window `[0, 5 minutes)` with 2-minute allowed lateness:

| Step | Processing action | Watermark | Event timestamp | Expectation |
| --- | --- | --- | --- | --- |
| 1 | Add event A | Before end | 1 minute | On-time candidate |
| 2 | Advance watermark | 6 minutes | — | On-time pane |
| 3 | Add event B | 6 minutes | 4 minutes | Late yet still accepted |
| 4 | Advance watermark | 8 minutes | — | Window past allowed lateness |
| 5 | Add event C | 8 minutes | 3 minutes | Too late, does not update window |
| 6 | Advance watermark to infinity | Infinity | — | End source/test |

This table represents a logical timeline, not wall-clock duration. `TestStream` executes each step immediately without waiting real minutes.

## 22. Practice exercise: testing 5-minute window revenue

A pipeline receives `PaymentEvent` records containing:
- `paymentId`
- `storeId`
- `amount`
- `eventTime`

The pipeline totals revenue per store in 5-minute fixed windows:
- On-time pane when watermark passes window end.
- Early pane after 1 minute of processing time.
- Late pane on late events within 2-minute allowed lateness.
- Accumulating mode.
- Events past allowed lateness recorded per separate policy.

Design the `TestStream` and answer:

1. Which window does an event at minute 1 belong to?
2. To which milestone must the watermark advance to emit the on-time pane?
3. How do you trigger the early pane without advancing the watermark?
4. Is a minute-4 event added after watermark 6 considered late?
5. Which watermark passes the window's cleanup horizon?
6. How is a minute-3 event added after watermark 8 handled?
7. In accumulating mode, does the late pane hold the total or a delta?
8. How do you assert pane timings `EARLY`, `ON_TIME`, and `LATE`?
9. By which key should the sink upsert to avoid double-counting snapshots?
10. How do you verify an event right at minute 5 belongs to the next window?

<details>
<summary>Solution hints</summary>

An event at minute 1 belongs to window `[0, 5 minutes)`. Advance the watermark to minute 6 past the end to fire the on-time pane. Call `advanceProcessingTime(Duration.standardMinutes(1))` to fire the early trigger while holding the watermark steady. A minute-4 event arriving after watermark 6 is late yet still within the 2-minute allowed lateness because cleanup occurs at minute 7. Watermark 8 passes the horizon; a minute-3 event arriving afterward is too late per default policy.

Accumulating panes hold the total from the start of the window, so the sink should upsert by a composite key such as `storeId + windowStart`, possibly alongside pane/version metadata. To assert timing, project `PaneInfo` into test outputs via a `DoFn` and check with `PAssert`. An event right at minute 5 belongs to window `[5, 10 minutes)` because the previous window's end is exclusive.

</details>

### Self-check questions

1. **What can `TestStream` control?** Timestamped events, watermarks, and processing time.
2. **Does `advanceProcessingTime` advance the watermark?** No.
3. **When does an event become late?** When its event timestamp belongs to a window already passed by the watermark.
4. **How long does allowed lateness retain state?** Until the watermark passes `windowEnd + allowedLateness`.
5. **What triggers early panes?** Processing-time triggers or other early firing conditions.
6. **What triggers on-time panes?** The watermark passing the window end per trigger configuration.
7. **When do late panes fire?** When an accepted late event satisfies the late trigger.
8. **What do accumulating panes contain?** Cumulative data from the start of the window.
9. **Why avoid `Thread.sleep`?** Sleep does not deterministically drive watermarks or triggers.
10. **When is `PAssert.inWindow` useful?** When verifying outputs scoped to a specific window.

## 23. Key terms to remember

| Term | Meaning |
| --- | --- |
| **Event time** | When the event occurred |
| **Processing time** | When the worker processes it |
| **Ingestion time** | When the system receives the event |
| **Watermark** | Estimate of event-time progress |
| **Window** | Grouping of events by time interval or session |
| **Trigger** | Rule governing when a window emits results |
| **Pane** | A single emission from a window |
| **Early pane** | Pane emitted before the end-of-window watermark |
| **On-time pane** | Pane emitted when the watermark passes window end |
| **Late pane** | Pane emitted due to an accepted late event |
| **Allowed lateness** | Duration state is retained after window end |
| **Accumulating mode** | Subsequent panes include cumulative data |
| **Discarding mode** | Subsequent panes include only new data |
| **TestStream** | Test source allowing control of events, watermarks, and processing time |
| **TestPipeline** | Pipeline harness used in Beam tests |
| **PAssert** | Assertion API for `PCollection` |
| **Event age** | Elapsed time between event timestamp and processing/observation time |

## 24. Conclusion

Testing windows and late data requires controlling event time, processing time, and watermarks independently. `TestStream` lets you emit timestamped elements and advance watermarks and processing time along a deterministic timeline; `TestPipeline` and `PAssert` verify per-window results without relying on global ordering.

Test on-time, early, late, and too-late events; verify triggers, pane accumulation, allowed lateness, and cleanup. Use fixed timestamps, boundary tests, and per-window assertions; avoid `Thread.sleep` and wall-clock time. When tests clearly state timelines and sink contracts, windowing bugs, late-record errors, and double-counting issues become much easier to reproduce and fix.
