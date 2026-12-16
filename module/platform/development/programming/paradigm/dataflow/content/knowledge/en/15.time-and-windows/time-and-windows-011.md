# Timers and Window State Cleanup

In dataflow processing, a window typically retains temporary state to aggregate events within a scope—such as transactions per minute or total revenue for an account per hour. This state must not linger forever after the window completes. The pipeline needs to know **when to emit results, how long to keep accepting late events, and when to delete state along with associated timers**.

Timers enable the scheduler to perform actions at a specific timestamp or after a waiting interval. In stream processing, timers can be driven by event time and watermarks, or by the runtime's processing time. The two timer types serve distinct purposes. One timer may trigger result emission; another may mark cleanup time. Confusing these roles can cause a pipeline to delete state too early, retain state indefinitely, or emit duplicate results.

This lesson belongs to the **Time and Windows** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on window state lifecycles, event-time and processing-time timers, watermarks, allowed lateness, TTL, timer cancellation, handling stale callbacks, checkpoints, and illustrative implementations using Java 17 and Reactor.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the role of timers in triggering windows, emitting results, and cleaning up state.
2. Distinguish event-time timers from processing-time timers.
3. Describe a window's lifecycle from state creation to cleanup.
4. Compute cleanup deadlines from window end and allowed lateness.
5. Distinguish triggers, firings, window closing, cleanup, and state TTL.
6. Handle late events arriving before and after cleanup time.
7. Design timer cancellation, idempotent callbacks, and guards against stale timers.
8. Explain the impact of stalled watermarks, idle partitions, and clock skew.
9. Manage timers alongside state across checkpoints, recovery, and rescaling.
10. Test timers using virtual clocks or test schedulers instead of real waiting time.

## 2. Why Does Window State Need Timers?

A window commonly stores data such as:

- Sum, count, min/max, or accumulators.
- Grouping keys, such as `accountId` or `deviceId`.
- Window start and window end.
- Received event counts, sequences, or deduplication metadata.
- Flags indicating whether results have been emitted.
- Allowed lateness and cleanup deadline timestamps.
- Timer IDs or generations used to manage callbacks.

For example, a per-minute revenue window may track each store's total revenue. When eligible to emit, the system outputs a provisional snapshot or on-time result. If late events are allowed for 2 additional minutes, state must remain retained for that duration to revise the result. Once the waiting period expires, the system can delete the accumulator and timers.

~~~mermaid
flowchart LR
    E["Incoming events"] --> W["Window assignment"]
    W --> S["Window state"]
    S --> T["Trigger timer"]
    T --> O["Emit / update result"]
    S --> C["Cleanup timer"]
    C --> D["Remove state and timers"]
~~~

Without proper cleanup, state grows with every window and key ever observed. On unbounded streams, this risks continuous memory growth.

### 2.1. Timers Serve Multiple Purposes

| Purpose | Action when timer fires |
| --- | --- |
| Early trigger | Emit provisional results while the window still accepts events |
| On-time trigger | Emit results when the watermark or window mark is reached |
| Processing-time trigger | Emit results after a wall-clock interval |
| Session timeout | End a session after an inactivity gap |
| Cleanup timer | Delete state and timers no longer needed |
| Retry timer | Retry a failed operation |
| Retention timer | Evict state per retention policy |

A single window may have multiple timers. Clearly document which timer only emits results, which decides the window stops accepting data, and which actually deletes state.

## 3. Lifecycle of a Window

With event-time tumbling windows using half-open intervals `[start, end)`, events with timestamp equal to `start` belong to the window; events with timestamp equal to `end` belong to the next window.

A typical lifecycle includes:

1. **Created:** the first event initializes window state.
2. **Accumulating:** subsequent events update the accumulator.
3. **Fired early (optional):** trigger emits provisional results while the window remains open.
4. **On-time fired:** watermark advances to window end and trigger emits the on-time result.
5. **Allowed lateness:** state continues to be retained to accept late events under policy.
6. **Cleanup:** watermark or timer reaches the cleanup deadline; state and timers are removed.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: first event
    CREATED --> ACCUMULATING: update state
    ACCUMULATING --> ACCUMULATING: more events
    ACCUMULATING --> EARLY_FIRED: early trigger
    EARLY_FIRED --> ACCUMULATING: more events
    ACCUMULATING --> ON_TIME_FIRED: watermark reaches window end
    EARLY_FIRED --> ON_TIME_FIRED: watermark reaches window end
    ON_TIME_FIRED --> ALLOWED_LATENESS: retain state
    ALLOWED_LATENESS --> ALLOWED_LATENESS: accepted late event
    ALLOWED_LATENESS --> CLEANED: cleanup deadline
    CLEANED --> [*]
~~~

Exact state names and firing conditions depend on the framework. Some runtimes merge on-time and allowed-lateness states; others permit multiple firings or corrections. The general rule is that **emitting a result does not mean deleting state immediately**.

### 3.1. Example: One-Minute Window, Two-Minute Allowed Lateness

Suppose the window is `[10:00, 10:01)` and allowed lateness is 2 minutes:

| Event time / watermark milestone | Action |
| --- | --- |
| 10:00:10 | First event creates state for the window |
| 10:00:40 | Next event updates state |
| Watermark reaches 10:01 | Window eligible for on-time firing |
| Watermark advances within 10:01–10:03 | Late events can still update state per policy |
| Watermark reaches cleanup deadline 10:03 | Clean up state and timers |
| After cleanup | Older events are routed to a late side output or handled by a separate policy |

The exact condition can be `>` or `>=` depending on the API and how the framework represents window end timestamps. When implementing, follow your runtime's exact semantics and test boundary values.

## 4. Event-Time Timers vs. Processing-Time Timers

### 4.1. Event-Time Timers

An event-time timer fires when the pipeline's watermark reaches or passes the registered timestamp.

Example:
- Window ends at 10:01.
- Cleanup deadline is 10:03.
- Register an event-time timer at 10:03.
- The timer runs only once the watermark crosses that mark.

Advantages:
- Tied to event occurrence time, suitable for event-time analysis.
- Results depend little on worker processing speed.
- Integrates cleanly with allowed lateness and late-event policies.

Limitations:
- If the watermark stalls, the timer never fires regardless of elapsed wall-clock time.
- Silent partitions or anomalous timestamps can slow the global watermark.
- Post-cleanup events need a separate policy and cannot by default return to a deleted window.

### 4.2. Processing-Time Timers

A processing-time timer fires according to the runtime's wall clock. For example, after receiving the first event, the system schedules a 30-second timer to flush a buffer or close an inactive session.

Advantages:
- Independent of watermarks.
- Suitable for timeouts, idle cleanup, retries, and periodic flushes.
- Easy to use when sources lack trustworthy timestamps.

Limitations:
- Worker pauses or busy schedulers can delay callbacks.
- Results depend on processing/receipt time rather than event occurrence time.
- Hard to reproduce deterministically when tests or replays rely on real wall-clock time.

| Criterion | Event-time timer | Processing-time timer |
| --- | --- | --- |
| Clock | Watermark / event timestamp | Runtime wall clock |
| Firing | Watermark passes target mark | Real time reaches deadline |
| Best suited for | Event-time windows, late data | Timeouts, idle cleanup, flushes |
| Can be delayed by | Stalled watermark | Overloaded scheduler/worker |
| Replay | Reproducible with watermarks and events | Depends on clock and restore semantics |
| When source is silent | May not fire if watermark stalls | Can still fire |

### 4.3. Count-Based or Conditional Timers/Triggers

Not every trigger is time-based. Pipelines can also emit after every 1,000 events, when an accumulator crosses a threshold, or when a business condition holds.

Count triggers and processing-time triggers can be combined—for example, emit at 1,000 events or after 5 seconds, whichever comes first. Cleanup still requires its own rule.

## 5. Computing the Cleanup Deadline

For an event-time window with an end timestamp and allowed lateness:

\[
cleanupTime = windowEnd + allowedLateness
\]

Example:
- `windowEnd = 10:01:00`
- `allowedLateness = 2 minutes`
- `cleanupTime = 10:03:00`

At the cleanup deadline, the runtime can delete the accumulator, window timers, and associated metadata. If a framework defines end timestamps inclusively, convert consistently according to timestamp precision before computing cleanup.

### 5.1. Window End and Cleanup Time Are Distinct Milestones

- **Window end:** boundary for data belonging to the window.
- **On-time firing:** when the trigger emits results per watermark.
- **Cleanup time:** when state is no longer retained to accept late events.
- **TTL:** storage retention limit per policy, potentially independent of window end.

Do not add allowed lateness twice if the runtime already computes the cleanup timestamp automatically. Likewise, do not set a TTL shorter than allowed lateness, or state may be deleted before valid late events arrive.

### 5.2. Session Windows Have Shifting Deadlines

A session window can extend when a new event arrives before the session times out. If the new event changes the end time, the old timer must be canceled or invalidated, and a new deadline registered.

Example with a 30-minute session timeout:
- Event at 10:00 creates a session projected to end at 10:30.
- Event at 10:20 extends the session; new deadline is 10:50.
- The old 10:30 timer must not be allowed to close the session.
- The new 10:50 timer ends the session if no subsequent event arrives.

This is a classic scenario requiring a generation/version to distinguish stale callbacks from the active deadline.

## 6. Triggers, Firings, and Cleanup Are Not One Operation

A common design mistake is deleting window state immediately after the first emission. If the pipeline permits early firings or late updates, deleting state prevents subsequent events from updating the result properly.

| Component | Role | Deletes state? |
| --- | --- | --- |
| Trigger | Determines when results should emit | Not necessarily |
| Firing | Executes result emission from current state | Not necessarily |
| Window close / on-time | Marks the window as reaching its primary event-time mark | Not necessarily |
| Allowed lateness | Duration keeping state alive for late events | No |
| Cleanup | Deletes state and timers at end of lifecycle | Yes |
| TTL expiry | Deletes state when retention duration expires | Yes, per policy |

For instance, a dashboard might receive:
- An early result at 10:00:30.
- An on-time result at 10:01:00.
- A late correction at 10:02:20.
- Cleanup at 10:03:00.

The sink must recognize these emissions as updates for the same window, not four separate windows. Use result key `(groupKey, windowStart, windowEnd)` plus version or update type to overwrite accurately.

## 7. Handling Late Events Before and After Cleanup

### 7.1. Late Events Before Cleanup

If a window has already fired on time yet state remains within allowed lateness, a late event can:
- Update the accumulator.
- Trigger a late firing.
- Produce a correction/upsert for the previously emitted result.
- Increment the window's counter and version.

For example, a window emitted total revenue 150. A late event worth 20 arrives before cleanup; the updated result becomes 170.

### 7.2. Late Events After Cleanup

Once state is deleted, the runtime no longer has an accumulator to update. Common policies:

- Route the event to a late side output or DLQ.
- Write a correction record for a separate reconciliation pipeline.
- Recompute the window from durable historical storage if business rules allow.
- Drop the event and increment a metric if out-of-contract data does not need ingestion.

Never silently recreate a cleaned window if doing so causes the sink to receive a "new" result without knowing it is a correction to an older window.

### 7.3. Late Events and Duplicates Are Separate Problems

- **Late event:** a valid event arriving behind expected event-time progress.
- **Duplicate:** the same event or operation delivered multiple times.
- **Out-of-order event:** an event arriving out of sequence or event-time order.

An event can be both late and duplicate. Use event IDs or idempotency keys to deduplicate; use watermarks/allowed lateness to manage delays; use sequences where ordering is required. None of these mechanisms replaces the other two.

## 8. State TTL and Timer Cleanup

TTL (time-to-live) is a policy bounding state storage duration. It can apply to:
- Per-key state inactive for some duration.
- Caches or session metadata.
- Window state after cleanup.
- Deduplication records kept across a replay horizon.

TTL may run on processing time or event time depending on the runtime. Some systems evict state lazily on access or during background compaction; therefore, TTL expiry does not guarantee memory is freed at the exact millisecond of the deadline.

### 8.1. TTL Does Not Replace Window Cleanup

Window cleanup is a semantic rule: the window has stopped accepting events under allowed lateness. TTL is a storage rule: state is kept at most some duration per policy.

If TTL runs purely on processing time, it can evict state before the watermark advances far enough. Conversely, the watermark may clean up a window while an auxiliary cache or dedup record still needs longer retention.

### 8.2. Cleaning Up Both Timers and State

During window cleanup, check every resource tied to the window:
- Accumulators and counts.
- Registered event-time timers.
- Processing-time timers.
- Reorder buffers or late-event metadata.
- Scheduler callbacks/handles.
- Auxiliary caches and references to state objects.
- Pending async tasks holding state.

Deleting only the map entry while leaving a timer active allows stale callbacks to run and resurrect state, emit wrong results, or retain references causing memory leaks.

## 9. Timer Cancellation and Guarding Against Stale Callbacks

Canceling a timer rarely guarantees a callback that has not started yet will not run. A race can occur:

1. Timer hits its deadline and the callback begins executing.
2. A new event arrives, updates state, and cancels the old timer.
3. The old callback continues running.
4. The old callback deletes state or emits results from a stale snapshot.

One defense is attaching a **generation/version** to every timer registration:
- On each deadline extension, increment the generation.
- The callback captures the generation at registration time.
- When the callback executes, compare its generation against the current state generation.
- If they differ, ignore the stale callback.
- Cleanup runs only if the callback still holds the current generation.

~~~mermaid
sequenceDiagram
    participant E as Event handler
    participant S as Window state
    participant T1 as Old timer
    participant T2 as New timer
    E->>S: Extend window deadline
    S->>S: generation = generation + 1
    S->>T1: cancel old timer
    S->>T2: register new generation
    T1-->>S: stale callback fires
    S-->>T1: generation mismatch, ignore
    T2-->>S: current callback fires
    S->>S: cleanup state
~~~

Cleanup must also be idempotent. If callbacks, shutdown hooks, and retries all request cleanup, only one execution may delete state and emit the final result. Atomic state transitions or compare-and-set operations prevent double cleanup.

## 10. Java 17: Processing-Time Cleanup with `ScheduledExecutorService`

The example below illustrates an in-JVM state store. Each window key maintains count and total; each new event extends an inactivity TTL. The timer callback deletes state only if its captured generation matches the current generation.

This example illustrates **processing-time inactivity cleanup**. It does not replace watermark-driven event-time timers in a distributed stream processor.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;

public class WindowStateCleanup implements AutoCloseable {
    record WindowKey(String groupKey, Instant windowStart) {}

    record WindowSnapshot(
        WindowKey key,
        long count,
        BigDecimal total
    ) {}

    private static final class WindowState {
        long count;
        BigDecimal total = BigDecimal.ZERO;
        long generation;
        ScheduledFuture<?> cleanupTask;
    }

    private final ConcurrentMap<WindowKey, WindowState> states =
        new ConcurrentHashMap<>();
    private final ScheduledExecutorService timer =
        Executors.newSingleThreadScheduledExecutor();
    private final long ttlMillis;
    private final Consumer<WindowSnapshot> onCleanup;

    public WindowStateCleanup(
            Duration ttl,
            Consumer<WindowSnapshot> onCleanup) {
        if (ttl.isNegative() || ttl.isZero() || ttl.toMillis() <= 0) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        this.ttlMillis = ttl.toMillis();
        this.onCleanup = onCleanup;
    }

    public void add(WindowKey key, BigDecimal amount) {
        states.compute(key, (ignored, current) -> {
            WindowState state =
                current == null ? new WindowState() : current;

            if (state.cleanupTask != null) {
                state.cleanupTask.cancel(false);
            }

            state.count++;
            state.total = state.total.add(amount);
            long currentGeneration = ++state.generation;

            state.cleanupTask = timer.schedule(
                () -> cleanupIfCurrent(key, currentGeneration),
                ttlMillis,
                TimeUnit.MILLISECONDS
            );
            return state;
        });
    }

    private void cleanupIfCurrent(WindowKey key, long expectedGeneration) {
        AtomicReference<WindowSnapshot> removed = new AtomicReference<>();

        states.computeIfPresent(key, (ignored, state) -> {
            if (state.generation != expectedGeneration) {
                return state; // stale callback, ignore
            }

            removed.set(new WindowSnapshot(
                key,
                state.count,
                state.total
            ));
            return null; // delete state matching generation
        });

        WindowSnapshot snapshot = removed.get();
        if (snapshot != null) {
            onCleanup.accept(snapshot);
        }
    }

    @Override
    public void close() {
        timer.shutdownNow();
        states.clear();
    }

    public static void main(String[] args) throws InterruptedException {
        try (var store = new WindowStateCleanup(
                Duration.ofSeconds(2),
                snapshot -> System.out.println(
                    snapshot.key() + " count=" + snapshot.count()
                        + " total=" + snapshot.total()
                )
        )) {
            WindowKey key = new WindowKey(
                "STORE-01",
                Instant.parse("2026-12-06T10:00:00Z")
            );

            store.add(key, new BigDecimal("100.00"));
            Thread.sleep(1_000);
            store.add(key, new BigDecimal("25.00"));

            // TTL is extended by the second event.
            Thread.sleep(2_500);
        }
    }
}
~~~

Execution flow:
- The first event initializes state and schedules a 2-second cleanup timer.
- After 1 second, the second event updates the total and increments generation; the old timer is canceled.
- Even if the old callback runs, a generation mismatch causes it to be ignored.
- The new timer expires 2 seconds after the second event; state is snapshotted and removed.

### 10.1. Limitations of the Example

- This is in-memory state within a single JVM; process restarts lose state and timers.
- TTL is measured from the last event, not window end plus allowed lateness.
- The cleanup callback emits the snapshot after removing the map entry. If the sink can fail, production requires persistence/outbox or transactions so the snapshot is not lost between cleanup and emission.
- `close` shuts down the scheduler immediately and clears remaining state; real applications must decide whether to drain, persist, or discard before closing.
- Timer callbacks and event updates are serialized per key via `ConcurrentHashMap.compute`, though operations outside the map need separate synchronization policies.

## 11. Reactor: Window Timeouts and Bounded Buffers

Reactor provides window operators by processing time or element count. The example below closes a window upon reaching 100 events or after 1 second, whichever comes first:

~~~java
import reactor.core.publisher.Flux;
import java.time.Duration;
import java.util.List;

public class ReactorWindowTimeout {
    record Event(String key, long amount) {}

    public static void main(String[] args) {
        Flux<Event> source = Flux.interval(Duration.ofMillis(5))
            .map(index -> new Event("STORE-01", index));

        Flux<List<Event>> batches = source
            .windowTimeout(100, Duration.ofSeconds(1))
            .concatMap(window -> window.collectList());

        batches.subscribe(batch ->
            System.out.println("Window size = " + batch.size())
        );
    }
}
~~~

This window relies on runtime processing time and count. It does not generate event-time watermarks or allowed lateness. When events carry source timestamps, a framework/operator with event-time semantics is needed to govern window assignment and watermark-based cleanup.

### 11.1. Window Completion and State Cleanup

When an inner window completes, the subscriber can emit the aggregate and release the window's collection. However, if the application maintains state outside the inner publisher, that state still needs its own cleanup.

Never retain every completed window indefinitely in a list or cache. Determine when downstream has received the result, whether retries/replays are needed, and how long deduplication metadata must remain.

## 12. Timers in Distributed Systems and Checkpointing

In distributed runtimes, timers and state must recover consistently. If state is checkpointed while timers are lost, windows may never clean up. If timers recover without state, callbacks may fire on non-existent windows.

Principles:

1. Snapshot state together with registered timers or enough metadata to reconstruct them.
2. Bind timers to key, window, and generation.
3. Upon restore, re-register timers per runtime semantics.
4. Make callbacks idempotent because recovery may trigger retries or re-firings.
5. Upon rescaling, migrate both state and timers for a key to the new owner.
6. Use owner epochs/fencing to prevent an old worker from cleaning up state after losing ownership.

### 12.1. Event-Time Timers and Watermarks on Restore

Event-time timers are usually restored with event-time state and fire as the watermark resumes advancing. When restoring watermarks from checkpoints, the runtime must ensure timers do not fire out of order relative to state.

### 12.2. Processing-Time Timers on Restore

Processing-time timers may have already expired while a job was stopped. The runtime must specify whether expired timers fire immediately on restore, reset for remaining time, or recompute deadlines. Behavior varies across frameworks and timer types; never assume all libraries behave identically.

For business timeouts, store the absolute deadline or required reference timestamp in state if exact business timing must survive restarts. On restore, compare the deadline against the current clock and apply the defined policy.

## 13. Timer Scale, Watermark Lag, and Operational Observability

A pipeline with millions of keys and multiple windows can create vast numbers of timers. Timers must be managed as a scarce resource.

Measures:
- Coalesce nearby deadlines into timer buckets when semantics permit.
- Use hierarchical timing wheels or specialized schedulers for large timer volumes.
- Avoid allocating a separate thread per timer.
- Limit active windows/keys via TTL and retention policies.
- Cancel timers when windows are replaced or state is no longer needed.
- Monitor delayed callbacks, timer backlogs, and cleanup duration.

### 13.1. Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| Active window state count | Number of windows currently retaining state |
| Registered timer count | Number of active registered timers |
| Timer firing lag | Gap between deadline and actual callback execution time |
| Watermark lag | Distance between latest event time and watermark |
| Late event count | Events arriving after the on-time mark |
| Post-cleanup event count | Events arriving after state has been deleted |
| Cleanup duration | Time spent deleting state and emitting final results |
| Stale callback count | Callbacks ignored due to obsolete generation |
| State bytes | State size per operator/key/window |

Avoid using raw keys or `windowId` values as high-cardinality metric labels. Record IDs in controlled logs or traces, and aggregate metrics by operator, timer type, outcome, and partition.

### 13.2. Stalled Watermarks

If the watermark stops advancing, event-time cleanup timers will not fire and state will linger. Check:
- Which partitions emit no events or lack idle marking.
- Whether source timestamps advance monotonically.
- Whether a producer is emitting overly old timestamps.
- Whether watermark alignment or multi-input min watermark is blocking progress.
- Whether a backlog causes event time to advance slower than processing time.

Do not "fix" watermark lag by arbitrarily shrinking TTL if doing so drops valid late events. Fix the root cause of stalled event-time progress or adjust allowed lateness per data requirements.

## 14. Testing Timers and Cleanup

Tests built on `Thread.sleep` are slow and flaky. Use controllable clocks, virtual time, or framework-provided test schedulers.

Test matrix:

| Scenario | What to verify |
| --- | --- |
| Window receives first event | State is created and timer is registered |
| Subsequent events in window | Accumulator updates accurately |
| Watermark reaches window end | On-time trigger fires exactly once per policy |
| Late event within allowed lateness | State updates and correction emits |
| Watermark reaches cleanup deadline | Associated state and timers are deleted |
| Event after cleanup | Routed to late side output or chosen policy |
| Event extends session | Old timer is canceled/invalidated |
| Old callback runs after extension | Generation mismatch causes callback to be ignored |
| Cleanup invoked multiple times | No duplicate final emissions |
| Restore after checkpoint | State and timers preserve exact semantics |
| Stalled watermark | Alert metric fires; state is not deleted prematurely |
| Timer backlog | Callback lag and active timer counts are observable |

### 14.1. Testing Time Boundaries

For window `[10:00, 10:01)`, test:
- Event at exact 10:00:00 belongs to the window.
- Event just before 10:01:00 belongs to the current window.
- Event at exact 10:01:00 belongs to the next window.
- Event after window end yet before cleanup is accepted within allowed lateness.
- Event at exact cleanup boundary follows the framework's `>` vs. `>=` rule.

Boundary testing catches off-by-one-millisecond or off-by-one-tick bugs, especially when runtimes mix timestamp precisions.

## 15. Common Design Mistakes

| Symptom | Cause | Mitigation |
| --- | --- | --- |
| Window state is never deleted | Event-time watermark is stalled | Monitor watermark lag, idle partitions, and source timestamps |
| Late events get lost | Cleanup happened before allowed lateness expired | Compute cleanup deadlines and retention accurately |
| Stale callback deletes newer state | Race during timer cancellation | Generation/version guard |
| Window results emitted multiple times | Non-idempotent cleanup or trigger | Atomic state transitions, result versions, and idempotency |
| Memory grows with window count | Missing state or timer cleanup | TTL, cleanup timers, and active-state metrics |
| Timers fire late | Overloaded scheduler or blocking callbacks | Offload work from callbacks, bound work, and monitor firing lag |
| Sessions close too early | Failed to extend or invalidate old timers | Reschedule with a new generation |
| Restores lose cleanup | Inconsistent state and timer checkpoints | Snapshot/restore timer metadata together with state |
| State deleted while timers remain alive | Cleanup only removed the map entry | Cancel timers and release related references |
| TTL drops valid events | Using processing-time TTL instead of allowed lateness | Separate storage retention from event-time semantics |

## 16. Practice Exercise

A pipeline counts page views in 5-minute windows grouped by `pageId`.

- Windows use event time `[09:00, 09:05)`.
- Allowed lateness is 3 minutes.
- An early trigger runs every 1 minute in processing time.
- Cleanup relies on the event-time watermark.
- The sink stores results keyed by `(pageId, windowStart, windowEnd)`.

Requirements:

1. Determine the on-time firing time and cleanup deadline when window end is 09:05.
2. How is an event with event time 09:04:30 arriving at watermark 09:06 handled?
3. Where should an event with event time 09:03:00 arriving after the watermark passes cleanup deadline 09:08 go?
4. Distinguish the 1-minute early trigger from the cleanup timer.
5. If a new event shifts a session timeout, explain why the old timer must be canceled or invalidated.
6. Design a generation guard so stale callbacks cannot delete newer state.
7. If the watermark stalls at 09:04 while processing time is 09:20, what happens to event-time cleanup?
8. If the process restarts from a checkpoint at watermark 09:07, how should state and timers recover?
9. Propose three metrics to detect timer backlogs and state leaks.
10. Write pseudocode or Java to delete state only when the executing callback holds the current generation.

### Reference Guide

- On-time firing occurs when the watermark reaches window end 09:05 per runtime semantics; cleanup deadline is 09:08.
- Event 09:04:30 arriving at watermark 09:06 is late yet within allowed lateness, so it can update state and emit a correction.
- Events arriving past cleanup require a late side output, DLQ, or correction/recompute flow.
- The early trigger emits provisional results; the cleanup timer deletes state after the late-event acceptance period expires.
- Generation increments whenever the timer is extended; callbacks clean up only if their captured generation equals the state's current generation.
- With the watermark stuck at 09:04, event-time cleanup has not executed even though wall-clock processing time is 09:20.
- Restore state, watermarks, and timer metadata consistently; due timers must trigger per framework semantics.
- Useful metrics: active window state count, registered timer count, timer firing lag, watermark lag, and stale callback count.

## 17. Key Takeaways

- Timers drive triggers, timeouts, and cleanup; keep these roles distinct.
- Event-time timers depend on watermarks; processing-time timers depend on the runtime clock.
- Window end, on-time firing, allowed lateness, and cleanup deadline are separate milestones.
- A common formula is `cleanupTime = windowEnd + allowedLateness`, though you must adhere to the framework's timestamp conventions.
- Late events before cleanup can update state; post-cleanup events require side outputs, corrections, or another defined policy.
- TTL is a storage retention policy, not a substitute for window cleanup semantics.
- Canceling timers does not guarantee unstarted callbacks will not run; generation guards and idempotent cleanup protect state.
- Checkpointing and recovery must keep state, watermarks, and timers consistent.
- Monitor active state, timer counts, watermark lag, and callback lag to catch state leaks.

When designing a window lifecycle, define **which milestone emits results, which stops accepting late events, which deletes state, and which timer owns each action**. Clear boundaries keep memory bounded, handle late data cleanly, and ensure safe recovery.
