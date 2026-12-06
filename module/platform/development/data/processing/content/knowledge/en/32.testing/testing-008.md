# Controlling the Clock to Test Windows and Late Data

A **DATA_PROCESSING** pipeline may receive sales events out of order, aggregate revenue over 5-minute windows, join with a product catalog, and write summaries. An event occurring at 10:02 might be processed only at 10:07 due to network lag. If a test uses real machine time and waits with `Thread.sleep()`, outcomes fluctuate with CI speed, thread scheduling, or the time of day the test runs.

The solution is **explicitly controlling the time source**. For rules depending on current time, pass `java.time.Clock` into the component under test. For **event-time** windows, pass timestamps inside records and explicitly drive the **watermark** (event-time progress) inside the test suite. These two mechanisms are distinct and do not substitute for one another.

This lesson belongs to the **Testing** chapter and applies to normalization, filtering, transformation, grouping, joining, and aggregation pipelines using Java Collections/Stream API, across both batch and streaming. The goal is writing repeatable tests for **window boundaries, late arrivals, wait times, state, and final results**, while understanding the limits of fake clocks when moving to Apache Flink, Spark, or asynchronous applications.

## 1. First Identify Which Type of Time Is Under Test

| Concept | Source of Time | Used For What? | How to Control in Tests |
| --- | --- | --- | --- |
| **Event time** | Business timestamp carried in the record, e.g., `order.occurredAt`. | Grouping by when the event actually occurred. | Construct events with fixed `Instant`s, including out-of-order delivery. |
| **Processing time** | Clock when a worker executes processing. | Business timeouts, processing-time TTL, wall-clock triggers. | Inject `Clock.fixed` or an advanceable `Clock`. |
| **Ingestion time** | When the record entered the system or broker. | Measuring ingestion lag, source SLAs. | Assign explicit ingest timestamps separate from event time. |
| **Watermark** | Logical signal tracking stream event-time progress. | Deciding when windows emit results, purge state, classify late events. | Emit test-controlled watermarks via the engine's API or test harness. |
| **Deadline/elapsed time** | Deadlines and duration timers. | Bounding I/O waits, cancelling tasks, testing retries. | Use fake schedulers/timers supporting those tasks; do not assume `Clock` drives all timeouts. |

Example for a single order:

```text
eventTime      = 2026-11-29T10:02:00Z  (order placement time)
ingestionTime  = 2026-11-29T10:06:00Z  (entered the system)
processingTime = 2026-11-29T10:07:00Z  (worker processed it)
watermark      = 2026-11-29T10:05:00Z  (current event-time progress)
```

The event with `eventTime` 10:02 belongs to the 10:00–10:05 window even though it was ingested at 10:06 and processed at 10:07. Whether it is accepted or too late depends on **the watermark and allowed-lateness policy**, not merely the gap between `Instant.now()` and `eventTime`.

### Document Window Conventions Explicitly

For 5-minute tumbling windows, use **start-inclusive, end-exclusive** intervals: `[10:00, 10:05)`.

- An event at **10:00:00.000** belongs to window 10:00–10:05.
- An event at **10:04:59.999** still belongs to window 10:00–10:05.
- An event at **10:05:00.000** belongs to the next window 10:05–10:10.
- When windows align to UTC `Instant`s, results do not depend on the test machine's timezone.
- Sliding/session windows have different membership rules; define length, slide, or gap before writing tests.

## 2. Why Are Tests Based on Real Time Usually Flaky?

An example to avoid:

```java
long deadline = System.currentTimeMillis() + 1_000;
Thread.sleep(1_050);
assertTrue(System.currentTimeMillis() >= deadline);
```

This test depends on CPU scheduling, machine load, and the OS scheduler. Generating hundreds of timestamp scenarios would make tests painfully slow. Worse, a test can **pass** even when the event-time algorithm is broken because it only observed wall-clock time elapsing.

Common sources of flaky time tests:

- Calling `Instant.now()` or `LocalDateTime.now()` directly inside business logic makes time hard to control.
- Using `Thread.sleep()` to wait for a window without knowing whether the watermark has advanced.
- Equating “5 real minutes elapsed” with “watermark passed window end.”
- Running tests in a local timezone while data uses UTC or observes DST.
- Inconsistent timestamp truncation: minutes, seconds, milliseconds, nanoseconds.
- Emitting events from multiple threads and asserting execution order matches submission order.

The principle is separating **pure transformation logic** from side effects (reading clocks, awaiting schedulers, I/O, updating watermarks), then testing with deterministic inputs and timestamps.

## 3. Controlling Processing Time with `java.time.Clock`

Java provides `Clock` so components depending on current time can accept a caller-supplied clock. Production passes `Clock.systemUTC()`; tests pass `Clock.fixed(...)`.

Example business rule: a record is considered expired if its age is **strictly greater than 10 minutes** at check time. Records carrying future timestamps receive a distinct status so clock-skewed data does not slip through silently.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class FreshnessPolicy {
    public enum Status { FRESH, EXPIRED, FUTURE_TIMESTAMP }

    private final Clock clock;
    private final Duration maxAge;

    public FreshnessPolicy(Clock clock, Duration maxAge) {
        this.clock = Objects.requireNonNull(clock);
        this.maxAge = Objects.requireNonNull(maxAge);
        if (maxAge.isNegative()) {
            throw new IllegalArgumentException("maxAge must be >= 0");
        }
    }

    public Status evaluate(Instant eventTime) {
        Objects.requireNonNull(eventTime);
        Duration age = Duration.between(eventTime, clock.instant());

        if (age.isNegative()) {
            return Status.FUTURE_TIMESTAMP;
        }
        return age.compareTo(maxAge) > 0
                ? Status.EXPIRED
                : Status.FRESH;
    }
}
```

Usage in application code and tests:

```java
Clock productionClock = Clock.systemUTC();
FreshnessPolicy production = new FreshnessPolicy(
        productionClock, Duration.ofMinutes(10));

Clock testClock = Clock.fixed(
        Instant.parse("2026-11-29T10:10:00Z"),
        java.time.ZoneOffset.UTC);

FreshnessPolicy underTest = new FreshnessPolicy(
        testClock, Duration.ofMinutes(10));

// At test time: age of exactly 10 minutes is still FRESH.
assertEquals(FreshnessPolicy.Status.FRESH,
        underTest.evaluate(Instant.parse("2026-11-29T10:00:00Z")));
```

In the closing lines, `assertEquals` comes from JUnit 5; this snippet is an excerpt placed inside a test method. Every `clock.instant()` call returns the chosen point in time, eliminating sleeps or hoping the test runs at the right moment.

**Caution:** `Clock.fixed` stands still and never ticks as tests run. `Clock.offset(base, duration)` creates a clock offset relative to `base`; if `base` is the system clock, time still advances. `Clock.tick(...)` truncates observation ticks; it does not mean tests can actively trigger schedulers.

### Testing Boundaries with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class FreshnessPolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-11-29T10:10:00Z");

    private final FreshnessPolicy policy =
            new FreshnessPolicy(
                    Clock.fixed(NOW, ZoneOffset.UTC),
                    Duration.ofMinutes(10));

    @Test
    void exactlyTenMinutesIsStillFresh() {
        assertEquals(FreshnessPolicy.Status.FRESH,
                policy.evaluate(NOW.minus(Duration.ofMinutes(10))));
    }

    @Test
    void oneMillisecondBeyondLimitIsExpired() {
        assertEquals(FreshnessPolicy.Status.EXPIRED,
                policy.evaluate(
                        NOW.minus(Duration.ofMinutes(10))
                                .minusMillis(1)));
    }

    @Test
    void futureTimestampIsNotSilentlyAccepted() {
        assertEquals(FreshnessPolicy.Status.FUTURE_TIMESTAMP,
                policy.evaluate(NOW.plusMillis(1)));
    }
}
```

These tests verify **the boundary comparison operator** (here `> 10 minutes` expires) rather than merely testing two points far from the threshold.

## 4. An Advanceable Clock: Multi-Stage Testing Without Sleeping

When a single test must simulate “before deadline → at deadline → past deadline,” create a `MutableClock`. Keep time advancement controlled and avoid sharing it across parallel tests.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)),
                Objects.requireNonNull(zone));
    }

    private MutableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(current, Objects.requireNonNull(newZone));
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    public void advance(Duration duration) {
        Objects.requireNonNull(duration);
        if (duration.isNegative()) {
            throw new IllegalArgumentException("Cannot go backwards");
        }
        current.updateAndGet(now -> now.plus(duration));
    }
}
```

Example:

```java
MutableClock clock = new MutableClock(
        Instant.parse("2026-11-29T10:00:00Z"),
        java.time.ZoneOffset.UTC);

FreshnessPolicy policy = new FreshnessPolicy(
        clock, Duration.ofMinutes(10));

Instant occurredAt = clock.instant();
assertEquals(FreshnessPolicy.Status.FRESH,
        policy.evaluate(occurredAt));

clock.advance(Duration.ofMinutes(10));
assertEquals(FreshnessPolicy.Status.FRESH,
        policy.evaluate(occurredAt));

clock.advance(Duration.ofMillis(1));
assertEquals(FreshnessPolicy.Status.EXPIRED,
        policy.evaluate(occurredAt));
```

`AtomicReference` makes reading/updating `Instant` atomic across threads, yet it **does not automatically create a virtual scheduler** and does not order external task execution. For unit tests, keep one clock per test and do not advance it from multiple threads unless explicitly testing concurrency.

An important limitation: injecting `MutableClock` into business code **does not** fast-forward `Thread.sleep`, `CompletableFuture.orTimeout`, `ScheduledExecutorService`, or HTTP timeouts. Those rely on separate schedulers/timers; to mock them, extract the scheduler into a controllable dependency, use appropriate virtual-time tools, or run integration tests with real timeouts.

## 5. Event Time Differs from System Clock: Control the Watermark

For **event-time** windows, advancing the application's `MutableClock` from 10:05 to 10:10 will not close a window if the algorithm has not received a new watermark. Conversely, you can test watermark 10:10 immediately even while the processing clock stays at 10:00.

Define a simple test contract:

- Fixed 5-minute windows `[start, end)`, aligned to UTC.
- Watermark is supplied externally, increases monotonically, and signals event-time progress.
- When `watermark >= end`, emit **ON_TIME** for windows holding data.
- Allow late updates while `watermark < end + 2 minutes`.
- When `watermark >= end + 2 minutes`, emit **FINAL** and purge window state; subsequent records for that window are rejected as **TOO_LATE**.
- An event is **LATE_ACCEPTED** when the window has already emitted ON_TIME but has not passed FINAL. No automatic deduplication exists in this minimal model.

These are **illustrative test-defined semantics**. Do not assume Flink and Spark always emit these exact ON_TIME/UPDATE/FINAL message types; real engines have their own triggers, output modes, and state cleanup rules.

### Expected Progression Table

| Action | Watermark | Event-Time Window | Result |
| --- | --- | --- | --- |
| Receive A: 10:01, 100 | Not advanced | 10:00–10:05 | Accepted, interim sum 100. |
| Receive B: 10:04, 50 | Not advanced | 10:00–10:05 | Accepted, interim sum 150. |
| Advance watermark to 10:05 | 10:05 | 10:00–10:05 | Emit ON_TIME = 150. |
| Receive C: 10:02, 30 | 10:05 | 10:00–10:05 | LATE_ACCEPTED, emit UPDATE = 180. |
| Advance watermark to 10:07 | 10:07 | 10:00–10:05 | Emit FINAL = 180, release state. |
| Receive D: 10:03, 20 | 10:07 | 10:00–10:05 | TOO_LATE, not added. |
| Receive E: 10:05, 40 | 10:07 | 10:05–10:10 | Accepted into next window. |

Key insight: **C arrives late relative to the watermark and past the first close**, yet remains inside the allowed update interval. D arrives past the final bound and is dropped. E has event time exactly 10:05 and belongs to the next window.

## 6. Java 17 Example: Window Aggregator with Test-Controlled Watermarks

To practice the core logic without depending on Flink/Spark, build a simple aggregator keyed by `customerId`. It maintains sums per `[start, end)` and **advances logical time only when the caller invokes `advanceWatermark`**. The code uses `long` (smallest monetary unit, such as VND or cents depending on the system) to avoid floating-point rounding bugs.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class EventTimeWindow {
    public record Event(String customerId, Instant occurredAt, long amount) {}
    public record Key(String customerId, Instant start) {}
    public enum Phase { ON_TIME, UPDATE, FINAL }
    public enum Disposition { ACCEPTED, LATE_ACCEPTED, TOO_LATE }
    public record Output(Key key, long total, Phase phase) {}
    public record IngestResult(
            Disposition disposition, Optional<Output> update) {}

    private final Duration windowSize;
    private final Duration allowedLateness;
    private final Map<Key, Long> sums = new HashMap<>();
    private final Set<Key> initiallyEmitted = new HashSet<>();
    private Instant watermark = Instant.MIN;

    public EventTimeWindow(Duration windowSize, Duration allowedLateness) {
        this.windowSize = Objects.requireNonNull(windowSize);
        this.allowedLateness = Objects.requireNonNull(allowedLateness);
        if (windowSize.isZero() || windowSize.isNegative()
                || windowSize.toMillis() <= 0
                || allowedLateness.isNegative()) {
            throw new IllegalArgumentException("Invalid window configuration");
        }
    }

    private Instant windowStart(Instant eventTime) {
        long sizeMillis = windowSize.toMillis();
        long bucket = Math.floorDiv(eventTime.toEpochMilli(), sizeMillis);
        return Instant.ofEpochMilli(Math.multiplyExact(bucket, sizeMillis));
    }

    public IngestResult ingest(Event event) {
        Objects.requireNonNull(event);
        Objects.requireNonNull(event.customerId());
        Objects.requireNonNull(event.occurredAt());

        Key key = new Key(event.customerId(), windowStart(event.occurredAt()));
        Instant end = key.start().plus(windowSize);

        if (!watermark.isBefore(end.plus(allowedLateness))) {
            return new IngestResult(
                    Disposition.TOO_LATE, Optional.empty());
        }

        long newTotal = sums.merge(key, event.amount(), Math::addExact);

        if (initiallyEmitted.contains(key)) {
            return new IngestResult(
                    Disposition.LATE_ACCEPTED,
                    Optional.of(new Output(key, newTotal, Phase.UPDATE)));
        }

        return new IngestResult(Disposition.ACCEPTED, Optional.empty());
    }

    public List<Output> advanceWatermark(Instant next) {
        Objects.requireNonNull(next);
        if (next.isBefore(watermark)) {
            throw new IllegalArgumentException("Watermark must be monotonic");
        }
        watermark = next;

        List<Output> emitted = new ArrayList<>();
        // Copy to allow removing state while iterating.
        for (Map.Entry<Key, Long> entry :
                new ArrayList<>(sums.entrySet())) {

            Key key = entry.getKey();
            Instant end = key.start().plus(windowSize);
            long total = entry.getValue();

            if (!watermark.isBefore(end.plus(allowedLateness))) {
                emitted.add(new Output(key, total, Phase.FINAL));
                sums.remove(key);
                initiallyEmitted.remove(key);
            } else if (!watermark.isBefore(end)
                    && initiallyEmitted.add(key)) {
                emitted.add(new Output(key, total, Phase.ON_TIME));
            }
        }
        return emitted;
    }
}
```

Assumptions of the example:

- `windowSize` is specified as a **positive millisecond multiple**; events and timestamps fit in epoch milliseconds. Applications needing nanosecond precision must replace the bucketing calculation.
- `HashMap` does not guarantee **output emission order** when multiple windows close together; tests should match by key, phase, and value rather than map iteration order.
- The code **does not** handle deduplication, transactions, distributed sources, engine event-time timers, or per-partition watermarks. Its purpose is testing business logic in a single process.
- When the watermark jumps straight past `end + allowedLateness`, the example emits `FINAL` immediately without emitting `ON_TIME` first. This rule is defined explicitly to prevent ambiguity in tests.
- A window with **zero events** emits no output; if business needs a 0 result for silent intervals, generate empty windows on a separate schedule.

Key distinction: `ingest` takes `Event.occurredAt` from the data, whereas `advanceWatermark` takes a **logical** signal from the test. No line calls `Instant.now()` or `sleep()`.

## 7. JUnit 5: Testing Windows, Lateness, and Exact Boundaries

With `EventTimeWindow` above, tests are completely synchronous, independent of CPU speed or CI execution time.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class EventTimeWindowTest {
    private static Instant at(String time) {
        return Instant.parse("2026-11-29T" + time + "Z");
    }

    @Test
    void lateEventUpdatesWindowBeforeFinalWatermark() {
        EventTimeWindow windows = new EventTimeWindow(
                Duration.ofMinutes(5), Duration.ofMinutes(2));

        var first = windows.ingest(
                new EventTimeWindow.Event("A", at("10:01:00"), 100));
        var second = windows.ingest(
                new EventTimeWindow.Event("A", at("10:04:00"), 50));

        assertEquals(EventTimeWindow.Disposition.ACCEPTED,
                first.disposition());
        assertEquals(EventTimeWindow.Disposition.ACCEPTED,
                second.disposition());

        var initial = windows.advanceWatermark(at("10:05:00"));
        assertEquals(1, initial.size());
        assertEquals(EventTimeWindow.Phase.ON_TIME, initial.get(0).phase());
        assertEquals(150, initial.get(0).total());

        var late = windows.ingest(
                new EventTimeWindow.Event("A", at("10:02:00"), 30));
        assertEquals(EventTimeWindow.Disposition.LATE_ACCEPTED,
                late.disposition());
        assertEquals(180, late.update().orElseThrow().total());
        assertEquals(EventTimeWindow.Phase.UPDATE,
                late.update().orElseThrow().phase());

        var finished = windows.advanceWatermark(at("10:07:00"));
        assertEquals(1, finished.size());
        assertEquals(EventTimeWindow.Phase.FINAL, finished.get(0).phase());
        assertEquals(180, finished.get(0).total());

        var tooLate = windows.ingest(
                new EventTimeWindow.Event("A", at("10:03:00"), 20));
        assertEquals(EventTimeWindow.Disposition.TOO_LATE,
                tooLate.disposition());
        assertTrue(tooLate.update().isEmpty());
    }

    @Test
    void eventExactlyAtWindowEndBelongsToNextWindow() {
        EventTimeWindow windows = new EventTimeWindow(
                Duration.ofMinutes(5), Duration.ofMinutes(2));

        windows.ingest(new EventTimeWindow.Event(
                "A", at("10:04:59.999"), 10));
        windows.ingest(new EventTimeWindow.Event(
                "A", at("10:05:00.000"), 20));

        var emitted = windows.advanceWatermark(at("10:05:00"));
        assertEquals(1, emitted.size());
        assertEquals(at("10:00:00"), emitted.get(0).key().start());
        assertEquals(10, emitted.get(0).total());

        // Second window has not emitted yet when watermark is only 10:05.
        var next = windows.advanceWatermark(at("10:10:00"));
        assertTrue(next.stream().anyMatch(output ->
                output.key().start().equals(at("10:05:00"))
                        && output.total() == 20));
    }

    @Test
    void watermarkCannotMoveBackwards() {
        EventTimeWindow windows = new EventTimeWindow(
                Duration.ofMinutes(5), Duration.ofMinutes(2));

        windows.advanceWatermark(at("10:06:00"));

        assertThrows(IllegalArgumentException.class,
                () -> windows.advanceWatermark(at("10:05:00")));
    }
}
```

**Why does the second test only check for output presence?** At watermark 10:10, the first window can emit `FINAL`, while the second emits `ON_TIME`. Because the example uses `HashMap`, the relative order of the two outputs is not part of the contract; checking by key and sum is far more resilient.

This logic is **asynchronous with real source data yet synchronous inside tests**: every step is driven by test method calls, so tests finish immediately upon calling those methods.

## 8. Test Case Matrix for Windows and Late Data

A strong test suite covers both normal paths and boundary scenarios. For a 5-minute window with 2 minutes allowed lateness:

| Test Case | Input Data / Signal | What to Verify |
| --- | --- | --- |
| Window start | Event `10:00:00.000` | Belongs to `[10:00, 10:05)`. |
| Just before window end | Event `10:04:59.999` | Still belongs to first window. |
| Exactly at window end | Event `10:05:00.000` | Belongs to next window. |
| Out-of-order before close | Send 10:04 then 10:01; watermark < 10:05. | Same sum, independent of arrival order. |
| Watermark at close mark | Watermark advances to 10:05. | Emits ON_TIME for first window per example contract. |
| Late within grace | Watermark 10:05, eventTime 10:02. | LATE_ACCEPTED and UPDATE, sum increases. |
| Just before final cutoff | Watermark `10:06:59.999`, eventTime 10:03. | Update still accepted. |
| Exactly at final cutoff | Watermark `10:07:00.000`, eventTime 10:03. | TOO_LATE, window state purged. |
| Backward watermark | After 10:06, send watermark 10:05. | Rejected under monotonic contract. |
| Large watermark jump | From 10:00 straight to 10:20. | Closes/purges state properly without requiring intermediate ticks. |
| Idle source | One partition receives no new events. | Test engine's watermark/idleness policy during integration. |
| Duplicate event | Same event ID received twice. | Verify deduplication policy; **Java example does not implement this yet**. |
| Timezone/DST | Two UTC instants corresponding to confusing wall-clock intervals. | Window grouping relies on `Instant`; zone rules apply if using business day. |
| Recovery failure | Save state, simulate restart and replay. | No duplicates/losses per engine and sink guarantees. |

Rather than writing one giant test covering everything, split into pure Java unit tests for boundary rules, engine integration tests for watermarks/timers, and end-to-end tests for sources, sinks, checkpoints, and restarts.

## 9. Flink and Spark: Java Fake Clocks Do Not Control Every Engine

### With Apache Flink

Flink processes event time via timestamps, watermarks, and stateful operators/windows. In integration tests, **supply events and watermarks in a controlled way** using methods, test sources, or test harnesses appropriate for your Flink version. When testing processing-time timers, use operator processing-time harnesses rather than just passing `Clock.fixed` into business code.

Points to watch:

- Multi-partition watermarks usually follow the minimum watermark or a combining strategy; one idle partition can stall progress.
- Windows fire when watermarks/timers meet Flink API conditions; internal conventions for window-end timestamps can differ from the illustrative Java model.
- `allowedLateness`, late-data side outputs, triggers, and state cleanup carry distinct semantics per window/operator type.
- In recovery tests, verify state across checkpoints/savepoints and source replays; advancing a clock cannot simulate a JobManager or sink crash.
- Exact window-end boundary tests must consult the **documentation and API of your specific Flink version**.

### With Apache Spark Structured Streaming

Structured Streaming supports event-time watermarks and window aggregations. Outputs are emitted per **trigger/micro-batch** and output mode. Therefore, test both output contents and when the query processes data, instead of just swapping `Clock` in Java code.

Points to observe:

- `withWatermark` defines the lateness threshold for supported stateful operations; outputs also depend on watermark advancement across data/triggers.
- `append`, `update`, and `complete` modes differ in supported operations and emission timing.
- A watermark does not mean every event strictly below the threshold is guaranteed accepted and every event beyond it is dropped at an absolute instant regardless of batch scheduling.
- You can use deterministic test sources and sinks, driving the query to process available data per the version's API.
- Restart tests need isolated checkpoint locations per case; never reuse incompatible checkpoints across tests.

**Never extrapolate numbers from pure Java examples as exact Flink or Spark outputs.** Each engine has its own windowing, watermark, late-data, and output-mode contract. During integration testing, verify against the engine itself.

## 10. Testing Timers, Retries, Timeouts, and Asynchrony

In data pipelines, **time logic** goes beyond windows:

- Retry after 1 second with exponential backoff.
- Cancel a `Future` when a processing task times out.
- Stop accepting data when source lag exceeds SLA.
- Evict state by TTL or cleanup schedules.
- Emit reports after the business day closes.

To test these behaviors, separate **a clock that reads timestamps** from **a scheduler that triggers work**.

| Component | Does a Fake `Clock` Help Test It? | What Else Is Needed for Real Timers? |
| --- | --- | --- |
| `isExpired(Instant)` rule | Yes, if logic reads from injected `Clock`. | Usually nothing. |
| Processing-time freshness check | Yes. | Separate event timestamps, check future timestamps. |
| `ScheduledExecutorService.schedule` | Does not fire just by advancing `Clock`. | Fake/virtual-time scheduler or integration test with real timeout. |
| `CompletableFuture.orTimeout` | Does not time out using `Clock.fixed`. | Appropriate scheduler/timeout test; check cancellation and side effects. |
| `Thread.sleep` / `Object.wait` | Does not wake up when advancing `MutableClock`. | Avoid sleeps in unit tests; use synchronization/fake timers. |
| Flink event-time window | Not enough. | Control timestamps + engine watermarks/timers. |
| Spark stateful streaming | Not enough. | Control inputs, triggers/query progress, and watermarks. |

**Do not turn window logic tests into machine-speed tests.** For unit tests, pass timestamps/watermarks; for integration tests requiring the real engine, use controlled inputs and wait on observable state with a safe timeout rather than fixed sleeps guessing progress.

When measuring execution duration, `System.nanoTime()` is better than `System.currentTimeMillis()` for elapsed time; it is also **not** controlled by `Clock.fixed`. For logic needing fake elapsed time, abstract the duration source or corresponding time controller.

## 11. Testing Result Correctness, Not Just “Window Closed”

In DATA_PROCESSING, windows typically contain `filter`, `map`, `groupBy`, `join`, and aggregation. Tests must verify correctness when events arrive out of order, late, or replayed.

Useful invariants:

1. **Determinism:** given the same events and policies, final results must match even when emission order varies within permitted bounds.
2. **Value conservation:** when nothing is filtered or dropped, sums across windows equal sums of accepted (deduplicated) events.
3. **No double counting:** replaying the same event ID after failure does not inflate sums if the contract requires deduplication.
4. **Late results:** events accepted after ON_TIME must update results or follow the published output mode; never drop silently.
5. **No reviving closed state:** events marked TOO_LATE do not reopen a FINAL window in the example model.
6. **Clear boundaries:** an event right at window end belongs to the next window; results do not depend on default local timezones.
7. **Distinguish late events from bad data:** old timestamps are not automatically corrupt data; schema-invalid data is not automatically a late event.
8. **Recovery:** replaying the same source after restart creates no missing/duplicate outputs when source, checkpoint, and sink meet promised guarantees.

For stream-stream joins, add tests for time correlation between both sides, left/right arriving first, one-sided data, and state expiration. For multi-partition windows, test watermarks when one partition is slow or idle, and events arriving after state purge.

### What Test Evidence Should Be Retained?

On failure, logs or assertions should answer:

- `eventId`, `eventTime`, `ingestionTime`, and arrival order.
- Watermark **before and after** each injection into the engine.
- Window key, `[start, end)`, allowed lateness, and output mode.
- Emitted outputs per revision (ON_TIME/UPDATE/FINAL or equivalent semantics).
- Counts of accepted, late accepted, dropped, invalid, and deduplicated records.
- Job/schema/rule versions, checkpoints, and reconciliation against expected data.

Do not dump full sensitive payloads into logs; record IDs, aggregated values, hashes, or masked samples when investigating.

## 12. Applied Scenarios and Common Mistakes

| Symptom | Common Root Cause | How to Fix |
| --- | --- | --- |
| Test fails occasionally when running near minute boundaries. | Reading `Instant.now()` directly. | Inject `Clock` or pass `Instant` explicitly. |
| Test runs slowly waiting 7 minutes for a late event. | Using `sleep` to simulate time. | Advance virtual watermark and inject chosen event times. |
| Advanced `Clock` yet Flink window does not emit. | Confusing processing clock with watermark. | Supply watermarks/timers via engine API. |
| Record at 10:05 lands in first window in tests. | Wrong open/closed boundary rule. | Use `[start, end)` and test boundary points. |
| CI test differs from local run. | Different default zone, DST, scheduler, or thread ordering. | Use `Instant`/UTC, injected time sources, order-independent assertions. |
| Expired event still increases total. | Missing cleanup/horizon check. | Test at `end + allowedLateness` and 1 ms before. |
| Replay after restart inflates revenue. | Missing deduplication/idempotency. | Verify event IDs, checkpoints, and end-to-end sink commits. |
| Structured Streaming emits no output despite sending all data. | Trigger/watermark has not advanced to emit results. | Check query progress and watermark/output-mode semantics. |
| One idle partition prevents window closure. | Shared watermark stalls. | Test idle partitions and configure engine watermark/idleness settings. |
| Test checks only `isDone()` or “job finished.” | Business results never verified. | Reconcile sums, record counts, windows, and final outputs. |

**Scenario A:** An order has `eventTime=10:02`, processed at 10:08, while watermark is 10:04. For window `[10:00,10:05)` with 2-minute allowed lateness, can this be labeled TOO_LATE?

**Answer:** Under the example model, **not yet**. The watermark is still before window close, so the event is accepted. Processing time 10:08 does not replace watermark 10:04.

**Scenario B:** Watermark has reached 10:05 when an event for `10:03` appears; watermark has not reached 10:07. How must the result update?

**Answer:** In the Java model above, the event is late-accepted and emits UPDATE. A real system must define how old outputs are updated or retracted per trigger and output mode.

**Scenario C:** A test advances `MutableClock` by 3 seconds and expects `CompletableFuture.orTimeout(3, SECONDS)` to complete immediately. Why doesn't the test work?

**Answer:** `orTimeout` uses its own internal scheduler rather than reading `MutableClock`. Test with an appropriate scheduler abstraction or a bounded real-timeout test.

**Scenario D:** Watermark jumps directly from 10:00 to 10:20 while window `[10:00,10:05)` is in state. Must ON_TIME and UPDATE emit before FINAL?

**Answer:** Not necessarily. In the example contract, it emits FINAL directly. In Flink/Spark, behavior depends on trigger, watermark, and output mode. Unit tests must match the defined contract instead of guessing emission counts.

## 13. Checklist Before Concluding Tests Pass

- Are **event time, processing time, ingestion time, and watermark** clearly distinguished?
- Does business logic accept `Clock` or external timestamps without hiding `Instant.now()` inside pure functions?
- Are window start, immediately before window end, and exact window end all tested?
- Are in-order, out-of-order, late-within-grace, and too-late events tested?
- Do tests use controllable watermarks/schedulers, avoiding `Thread.sleep()` to guess state?
- When watermark passes closure marks, are emission, updates, cleanup, and remaining state verified?
- Are results checked after joins, filters, aggregations, deduplication, and replays?
- If using Flink/Spark, have integration tests run on the real engine with version-accurate semantics?
- Are source/sink, checkpoints, state recovery, and end-to-end data reconciliation verified?

**Takeaway:** To test windows and late data reliably, **control the exact time source the algorithm actually reads**. `Clock` freezes or advances processing time in clock-injected Java logic; **event-time windows require independently controlled timestamps and watermarks**. Good tests verify boundaries, late updates, state cleanup, and result correctness without waiting on wall-clock time.
