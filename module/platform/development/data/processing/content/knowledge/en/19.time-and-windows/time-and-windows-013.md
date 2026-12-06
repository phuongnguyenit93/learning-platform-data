# Testing Window Boundaries, Out-of-Order Events, and Very Late Data

A sales system aggregates revenue in five-minute windows. Which window should an event at **10:04:59.999** belong to? Is an event at exact **10:05:00.000** counted twice across two adjacent windows? If a customer pays at 10:03 yet the record only arrives at 10:08, should the published report update? And if a transaction from last month suddenly appears today, should all old state reopen in memory?

These are not merely timestamp-division questions. They concern **time contracts**, event ordering, watermarks, late-data policies, updatability of emitted outputs, state bounds, and post-recovery verification. A pipeline can run fast without throwing exceptions and still miscount money by misclassifying a single millisecond at a boundary.

This lesson belongs to the **Time and Windows** chapter of the **DATA_PROCESSING** module. We design and test data operations from normalization, filtering, transformation, grouping, and joining to aggregation using Java Collections and the Stream API—contrasting batch, streaming, and distributed execution while controlling state, backpressure, failures, and final outputs.

## 1. Learning Objectives

After this lesson, you can:

1. Define **half-open** `[start, end)` windows precisely and test events right at window start and end.
2. Distinguish **event time**, **ingestion time**, and **processing time**, plus how out-of-order arrivals affect results.
3. Design test cases for **tumbling**, **sliding/hopping**, and **session windows**, including adjacent boundaries and expanding/shrinking gaps.
4. Explain watermarks, emission triggers, allowed lateness, and when state is freed.
5. Distinguish **acceptable late events**, **very late events needing out-of-band handling**, and **retried redeliveries**.
6. Implement a Java 17 processor with **controllable watermarks**, emit upserts when windows change, and verify against explicit expected outcomes.
7. Build arrival-permutation tests, property-based/metamorphic tests, checkpoint/replay tests, multi-partition tests, and DST-transition tests.
8. Reconcile record counts, monetary sums, updates/retractions, state, and metrics tied to watermarks and late data.

## 2. Lock Down the Test Contract First

You cannot claim "late events are handled correctly" without defining what *correct* means. A sample contract:

| Component | Illustrative choice in this lesson | Questions to clarify in production |
|---|---|---|
| Time axis | `eventTime` from event, type `Instant` | Which system emits the timestamp, and is it trustworthy? |
| Aggregation | `SUM(amountCents)` and `COUNT(*)` | Are there adjustments/refunds or distinct counts? |
| Window type | 5-minute tumbling aligned to UTC epoch | Aligned to UTC or local business hours? |
| Window interval | Half-open `[start, end)` | Does the exact end mark count toward the prior window? |
| Watermark | Monotonic value passed by source/framework | Which partitions does it reflect; are any idle? |
| Initial emission | When `watermark >= windowEnd` | Are there early count or processing-time triggers? |
| Result updates | Up to 2 minutes past `windowEnd` by watermark | Does sink support upsert/retraction and versions? |
| Window closure | When `watermark >= windowEnd + 2 minutes` | Are late events at the exact boundary still accepted? |
| Too late | Record `TOO_LATE` and route separately | Drop with stats, quarantine, or backfill? |
| Duplicates | Demo assumes source already deduplicated | What is the dedup key and retention duration? |
| Invalid records | Error/quarantine per rule | Can host clock ever silently replace `eventTime`? |

**Important:** the thresholds above are **this lesson's test-model conventions**, not universal defaults across streaming engines. Frameworks differ in timers, triggers, and strict inequalities for allowed lateness. With real tools, write tests matching your exact API and configuration.

### Lock Down Time and Money Units

- Use `Instant` for absolute moments; never confuse `LocalDateTime` with a unique timestamp when `ZoneId`/offset is missing.
- Use `Duration` for five-minute or two-minute spans; avoid scattered raw millisecond constants.
- Use `long amountCents` or an exact decimal type; never use `double` for revenue totals.
- Every event needs an ID and dedup contract; `SUM` alone does not prevent duplicate writes.
- With multiple currencies, group separately per currency or convert under a contracted FX rate before summing.

## 3. Tumbling Window Boundaries: Exact Behavior at `start` and `end`

**Tumbling windows** partition time into non-overlapping fixed-width intervals. For a five-minute window:

```text
W0 = [10:00:00.000, 10:05:00.000)
W1 = [10:05:00.000, 10:10:00.000)
W2 = [10:10:00.000, 10:15:00.000)
```

Bracket `[` means **inclusive of start**; parenthesis `)` means **exclusive of end**. Therefore:

| `eventTime` | Assigned window | Reason |
|---|---|---|
| `09:59:59.999` | `[09:55, 10:00)` | Before 10:00 |
| `10:00:00.000` | `[10:00, 10:05)` | Equals start: included |
| `10:04:59.999` | `[10:00, 10:05)` | Still less than 10:05 |
| `10:05:00.000` | `[10:05, 10:10)` | Equals W0's end; excluded from W0 |
| `10:09:59.999` | `[10:05, 10:10)` | Before 10:10 |
| `10:10:00.000` | `[10:10, 10:15)` | Starts W2 |

One event **must never count in both W0 and W1** under properly partitioned tumbling windows. Half-open intervals tile time continuously without overlapping at shared edges.

### 3.1. Computing Window Start

When windows align to the epoch:

```text
startEpochMillis =
    floorDiv(eventEpochMillis, windowSizeMillis) * windowSizeMillis

end = start + windowSize
```

**Always use floor division** `floorDiv` rather than integer division truncating toward zero when timestamps can be negative (before 1970-01-01T00:00:00Z). Epoch `-1 ms` belongs to the window ending at epoch, not the window starting at epoch.

If inputs need nanosecond precision, lock down resolution upfront. Calling `toEpochMilli()` operates at millisecond precision; when sources record nanoseconds, verify you aren't silently losing boundary precision. For whole-second/minute aligned windows, test unit conversions across valid ranges.

### 3.2. Boundary Tests at ±ε

For each window and chosen timestamp resolution, test at least:

```text
start - ε    -> previous window
start        -> current window
start + ε    -> current window
end - ε      -> current window
end          -> next window
end + ε      -> next window
```

`ε` can be 1 ms or 1 ns **matching the data's real resolution**. Never write a test passing 1 ns if the code silently truncates to milliseconds, making the test meaningless.

## 4. Sliding/Hopping Windows: One Event Can Belong to Multiple Windows

Unlike tumbling, **sliding/hopping windows** typically have `size > slide`. For `size=10 minutes`, `slide=5 minutes`:

```text
W0: [10:00, 10:10)
W1:       [10:05, 10:15)
W2:              [10:10, 10:20)
```

An event at 10:07 belongs to **both W0 and W1**—**by contract**, not as a duplicate. An event at exact 10:10 belongs to W1 and W2, no longer W0.

| `eventTime` | Containing windows |
|---|---|
| 10:04:59.999 | W0 |
| 10:05:00.000 | W0, W1 |
| 10:09:59.999 | W0, W1 |
| 10:10:00.000 | W1, W2 |
| 10:14:59.999 | W1, W2 |

**Invariant:** each window's result aggregates the events falling inside **that window**. Never compare the sum of all sliding windows against the input sum as if each event counted once; overlapping windows intentionally produce multiple contributions.

Tests must verify the **full set of windows** an event joins, not just one `windowStart`. When `size` is not divisible by `slide` or an alignment offset exists, use the exact contracted assignment algorithm and test negative/pre-epoch instants too.

## 5. Session Windows: Boundaries Can Shift on Late Events

**Session windows** group keyed events separated by gaps not exceeding `gap`; windows can extend or **merge two sessions** when an intervening event arrives.

With `gap = 10 minutes` for a customer, if the rule keeps adjacent events within the same session when spacing is **strictly less than 10 minutes**:

```text
10:00, 10:08                     -> one session
10:00, 10:10                     -> two sessions under < 10 minutes
10:00, 10:08, 10:16              -> one session
10:00, 10:16, then 10:08 arrives -> must merge the two earlier sessions
```

In an engine using `<= gap`, **exact 10 minutes** behaves differently. Testing **gap boundaries** is therefore mandatory rather than relying on intuition about "within 10 minutes."

### Scenarios to Test

- Events at `gap - ε`, exact `gap`, and `gap + ε`.
- Late event bridging two earlier sessions; sums, start/end, and emission count must update.
- Multiple tight sessions or identical timestamps for one user.
- Session already emitted provisionally then merged; does the sink support **retracting/deleting old keys** and upserting the new session?
- Late event arriving after session state purged; result must follow the very-late policy rather than inventing a historically wrong session.

Sessions do not always have fixed `windowEnd` upfront. As new or late events arrive, **boundaries move**, so tests checking only timestamp division are insufficient.

## 6. Out-of-Order Arrivals: Never Turn Arrival Order into Event Order

Consider four events:

| `eventId` | `eventTime` | Amount (cents) |
|---|---|---:|
| E-01 | 10:01 | 100 |
| E-02 | 10:04 | 200 |
| E-03 | 10:06 | 300 |
| E-04 | 10:03 | 50 |

Worker arrival order might be `E-03 → E-01 → E-02 → E-04`. If all four are accepted:

```text
W0 [10:00, 10:05): E-01 + E-02 + E-04 = 350 cents
W1 [10:05, 10:10): E-03                 = 300 cents
```

For `SUM` and `COUNT`, **arrival order must not alter the final totals**, provided:

1. Same valid event set and normalization/dedup version;
2. No event was dropped by watermark/late policies;
3. Appropriate arithmetic without overflow or order-sensitive rounding;
4. No unintended order-dependent behavior.

Conversely, if the watermark closed W0 before E-04 arrived, E-04 is routed as **too late**, so main-path W0 totals differently from 350. That difference reflects **the data-closing policy**, not a broken `SUM`. Tests must specify **event order AND watermark schedule** as inputs, not just a flat event list.

### Which Operations Are Order-Sensitive?

| Operation | When to verify ordering |
|---|---|
| `SUM` / `COUNT` | Usually permutation-invariant over the same accepted set |
| `MIN` / `MAX` | Permutation-invariant when tie/null rules are clear |
| `FIRST` / `LAST` | Must specify event time, processing time, or sequence |
| Top-k with ties | Needs deterministic comparator/tie-breaker |
| Session | Late events can extend/merge sessions |
| Sequential CEP | Order and intervening events define the pattern |
| Stream–stream join | Matches depend on both streams, intervals, and state eviction |
| Approximate median/percentile | Sketches can be sensitive to update/merge order |
| Money using `double` | Floating-point rounding error depends on addition order |

Notably, `Stream.sorted()` over a finite `List` **does not substitute** for out-of-order handling on an unbounded stream. Real streaming requires bounded buffers, watermarks/timers, and late-event policies.

## 7. Watermarks, Provisional Results, and Too-Late Thresholds

With `W0 = [10:00, 10:05)` and **two-minute allowed lateness by watermark after window end**, this lesson's model sets:

```text
Watermark < 10:05:
  W0 is still collecting events; no ON_TIME emitted yet.

Watermark = 10:05:
  Emit current ON_TIME result for W0.

10:05 <= watermark < 10:07:
  W0 emitted, yet still accepts late W0 events;
  emit UPSERT/CORRECTION when total changes.

Watermark = 10:07:
  Emit FINAL state, purge W0 state.
  W0 events arriving afterward -> TOO_LATE.
```

Here, **allowed lateness does not mean each event can arrive at most two minutes behind its own `eventTime`**. It extends **the window's lifetime** past `windowEnd` along watermark progression in this model.

For example, a W0 event at 10:00:00 arriving at watermark 10:06:30 still enters W0 despite a >6-minute gap between its timestamp and watermark, because **the window is not yet final**. At watermark 10:07:00, an event at 10:04:59 is overdue per contract.

### 7.1. Trigger Boundaries Also Need Testing

| Watermark | W0 state | Are new W0 events accepted? |
|---|---|---|
| 10:04:59.999 | Before `ON_TIME` | Yes |
| 10:05:00.000 | Eligible for `ON_TIME` | Yes, as late updates |
| 10:06:59.999 | `ON_TIME` emitted, not yet final | Yes, as updates |
| 10:07:00.000 | `FINAL`, state purged | **No** |
| 10:07:00.001 | Already final | **No** |

If your framework uses different timer inequalities or defines watermarks as a **lower bound on future event timestamps**, adapt tests to match your framework. Never mix `>` and `>=` across code, tests, and docs.

### 7.2. "Emitted" May Not Mean "Final"

Suppose a report emitted:

```text
10:05:00  W0 ON_TIME  total=300, count=2
10:06:00  W0 UPSERT   total=350, count=3
10:07:00  W0 FINAL    total=350, count=3
```

If downstream **appends all three rows and calls `SUM`**, it reports 1,000 cents erroneously. These are **three versions of one window result**, not three transactions. Sinks must key by `(windowStart, groupKey, logicVersion)` using **versioned upserts** or retractions.

Systems emitting only after finalization avoid this `ON_TIME`/`UPSERT` sequence at the cost of higher reporting latency. Choose emission semantics based on SLAs and business needs.

## 8. Very Late Data: Cannot Be Treated Like Slightly Delayed Events

**Late** and **very late** are not distinguished solely by elapsed wall-clock minutes. Definitions bind to window state and acceptance policies:

- **Out-of-order yet valid:** arrived out of order while window is not finalized.
- **Accepted late:** initial result emitted, state still open, revision emits.
- **Very late / too late:** event targets an already-finalized window or exceeds main-path limits.
- **Replay/duplicate:** already-counted event resent; even inside open windows, never recount if uniqueness is contracted.
- **Historical correction:** old record changed; requires retracting old contribution / adding new or rebuilding partitions, not a plain late insert.

### 8.1. Options When Very Late

| Policy | Effect | Must specify |
|---|---|---|
| Controlled drop | Leaves final output unchanged | Count metrics, reasons, audit trail if needed |
| Side output / dead-letter | Saves event separately for analysis | Retention, access control, retry handling |
| Quarantine | Awaits human or automated triage | SLA and replay criteria |
| Backfill/recompute | Recomputes historical partitions/windows | Source data, logic version, mappings/FX, new publication |
| Versioned correction/upsert | Revises old outputs | Sink/downstream support for revisions/retractions |

Never **reopen purged state** by instantiating an empty `HashMap` for an old timestamp and emitting another "final": that erases previously counted records. To fix history, use full authoritative sources or correction mechanisms preserving prior contributions.

### 8.2. Common Causes of Very Late Data

- Devices offline for days syncing backlogs.
- Message brokers/connectors reconnecting and replaying old data.
- Wrong timestamp timezone or format shifting times by hours.
- Clock drift, misconfigured producer clocks, or parsing seconds as milliseconds.
- Auxiliary sources synced only in daily batches.
- CDC backfills supplying event times from prior months.

A very late event can still be **valid business data**. Routing it to a side output does not automatically exclude it from all financial reports; final accounting obeys publication and reconciliation contracts.

## 9. Boundary and Out-of-Order Test Matrix

At minimum, a test suite should span these independent dimensions:

| Test group | Input / condition | Assertion |
|---|---|---|
| Exact `start` | 10:00:00.000 | Belongs to W0 |
| One tick before `start` | 09:59:59.999 | Belongs to prior window |
| Exact `end` | 10:05:00.000 | Belongs to W1, not W0 |
| One tick before `end` | 10:04:59.999 | Belongs to W0 |
| Watermark at exact `end` | 10:05:00.000 | Emits W0 `ON_TIME` |
| Watermark one tick before final | 10:06:59.999 | W0 still accepts late |
| Watermark at exact final | 10:07:00.000 | W0 finalizes and purges state |
| Event after final | `eventTime` in W0, arrives past wm 10:07 | `TOO_LATE` |
| Arrival permutation | Same event set, same acceptance policy | Final aggregate invariant if all accepted |
| Regressing watermark | New `wm` smaller than old `wm` | Throws error, never applied |
| Watermark jumps two thresholds | From 10:00 straight to 10:08 | Under convention, `ON_TIME`/`FINAL` consistent |
| Empty window | No events in W1 | No phantom zero row unless policy requests |
| Duplicate input | Same `eventId` read again | Dedup/idempotency per contract |
| Edited/deleted event | Counted event gets new version | Subtract old / add new or rebuild |
| Invalid timestamp | Null, parse failure, extreme future | Reject/quarantine, never fallback to wall clock |
| Wrong unit | Epoch seconds read as millis | Test catches massive window offset |
| Arithmetic overflow | `SUM(long)` exceeds limit | Throws error, no silent wrap |
| Multi-currency | USD and VND in same window | Never summed without currency conversion |

Never just assert "some output appeared." Verify **window keys**, amounts, counts, version ordering, emission types (`ON_TIME`/`UPSERT`/`FINAL`), diverted late-event counts, and state cleanup.

## 10. Java 17: Tumbling Window Processor with Controllable Watermarks

For repeatable tests, the example below **never calls `Instant.now()`**. A processor receives `Sale` records alongside test-supplied watermarks. Window size is 5 minutes; allowed lateness is 2 minutes. Once `ON_TIME` has emitted, accepted new events emit **`UPSERT`**. When watermark reaches `end + 2 minutes`, it emits **`FINAL`** and deletes state.

This illustrates Section 2's contract, **not a production streaming engine**. It holds state in a `TreeMap` for deterministic test output order and expects inputs to be pre-validated and deduplicated.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class WindowBoundaryDemo {
    static final Duration SIZE = Duration.ofMinutes(5);
    static final Duration ALLOWED_LATENESS = Duration.ofMinutes(2);

    record Sale(String eventId, Instant eventTime, long amountCents) {}

    enum Decision {
        ACCEPTED,
        ACCEPTED_LATE,
        TOO_LATE
    }

    enum Kind {
        ON_TIME,
        UPSERT,
        FINAL
    }

    record Update(
            Instant start,
            Instant end,
            long count,
            long totalCents,
            long version,
            Kind kind
    ) {}

    static final class Accumulator {
        long count;
        long totalCents;
        long version;
        boolean published;
    }

    static final class Processor {
        private final Map<Instant, Accumulator> windows =
                new TreeMap<>();
        private final List<Update> updates = new ArrayList<>();
        private final List<Sale> veryLate = new ArrayList<>();
        private Instant watermark = Instant.MIN;

        static Instant startFor(Instant time) {
            // Demo limited to Instants representable in epoch ms.
            long sizeMs = SIZE.toMillis();
            long startMs = Math.floorDiv(
                    time.toEpochMilli(), sizeMs) * sizeMs;
            return Instant.ofEpochMilli(startMs);
        }

        static Instant endFor(Instant start) {
            return start.plus(SIZE);
        }

        private void emit(
                Instant start, Accumulator state, Kind kind
        ) {
            state.version = Math.addExact(state.version, 1L);
            updates.add(new Update(
                    start,
                    endFor(start),
                    state.count,
                    state.totalCents,
                    state.version,
                    kind
            ));
        }

        Decision onEvent(Sale sale) {
            if (sale == null || sale.eventId() == null
                    || sale.eventId().isBlank()
                    || sale.eventTime() == null) {
                throw new IllegalArgumentException(
                        "Event missing ID or eventTime");
            }

            Instant start = startFor(sale.eventTime());
            Instant end = endFor(start);
            Instant finalThreshold = end.plus(ALLOWED_LATENESS);

            // At exact final watermark, window is already closed.
            if (!watermark.isBefore(finalThreshold)) {
                veryLate.add(sale);
                return Decision.TOO_LATE;
            }

            Accumulator state = windows.computeIfAbsent(
                    start, k -> new Accumulator());
            // Compute first so overflow never leaves half-updated state.
            long nextCount = Math.addExact(state.count, 1L);
            long nextSum = Math.addExact(
                    state.totalCents, sale.amountCents());
            state.count = nextCount;
            state.totalCents = nextSum;

            if (state.published) {
                emit(start, state, Kind.UPSERT);
                return Decision.ACCEPTED_LATE;
            }
            return Decision.ACCEPTED;
        }

        void advanceWatermark(Instant next) {
            if (next == null || next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                        "Watermark must not regress");
            }
            watermark = next;

            var iterator = windows.entrySet().iterator();
            while (iterator.hasNext()) {
                var entry = iterator.next();
                Instant start = entry.getKey();
                Instant end = endFor(start);
                Accumulator state = entry.getValue();

                if (!state.published && !watermark.isBefore(end)) {
                    state.published = true;
                    emit(start, state, Kind.ON_TIME);
                }

                Instant finalThreshold = end.plus(ALLOWED_LATENESS);
                if (!watermark.isBefore(finalThreshold)) {
                    // Even if watermark jumps past both thresholds,
                    // demo emits ON_TIME then FINAL.
                    emit(start, state, Kind.FINAL);
                    iterator.remove();
                }
            }
        }

        List<Update> updates() {
            return List.copyOf(updates);
        }

        List<Sale> veryLateEvents() {
            return List.copyOf(veryLate);
        }

        int openWindowCount() {
            return windows.size();
        }
    }

    static Sale sale(String id, String time, long cents) {
        return new Sale(id, Instant.parse(time), cents);
    }

    public static void main(String[] args) {
        Processor processor = new Processor();

        processor.onEvent(
                sale("E1", "2026-11-29T10:00:00Z", 100));
        processor.onEvent(
                sale("E2", "2026-11-29T10:04:59.999Z", 200));
        processor.onEvent(
                sale("E3", "2026-11-29T10:05:00Z", 300));

        // W0 reaches initial emission condition.
        processor.advanceWatermark(
                Instant.parse("2026-11-29T10:05:00Z"));

        // E4 occurred in W0 but arrived after ON_TIME.
        Decision late = processor.onEvent(
                sale("E4", "2026-11-29T10:03:00Z", 50));

        // W0 reaches final threshold; E5 afterward is dropped.
        processor.advanceWatermark(
                Instant.parse("2026-11-29T10:07:00Z"));
        Decision tooLate = processor.onEvent(
                sale("E5", "2026-11-29T10:04:00Z", 999));

        for (Update update : processor.updates()) {
            System.out.println(update.kind()
                    + " start=" + update.start()
                    + " count=" + update.count()
                    + " cents=" + update.totalCents());
        }
        System.out.println("late=" + late);
        System.out.println("tooLate=" + tooLate);
        System.out.println(
                "veryLateCount=" + processor.veryLateEvents().size());
    }
}
```

Expected output (`Instant.toString()` formatting):

```text
ON_TIME start=2026-11-29T10:00:00Z count=2 cents=300
UPSERT start=2026-11-29T10:00:00Z count=3 cents=350
FINAL start=2026-11-29T10:00:00Z count=3 cents=350
late=ACCEPTED_LATE
tooLate=TOO_LATE
veryLateCount=1
```

E3 at exact 10:05 enters **W1**, so it does not appear in W0's three updates above. At watermark 10:07, W1 has not reached `end = 10:10`, so it stays open. Advancing the watermark further to 10:10 emits `ON_TIME` for W1 totaling 300 cents.

### Important Demo Limitations

- Lacks **deduplication**, corrections/updates/deletes, currency units, joins, or out-of-JVM state; those steps need separate contracts before passing events to `onEvent`.
- Uses `long` and `Math.addExact` to catch overflow, assuming amounts already share units and currency.
- `startFor` uses millisecond precision and epoch alignment; it does not cover extreme `Instant` bounds or local timezone/DST windows.
- `updates` and `veryLate` accumulate in RAM `List`s for testing. In unbounded streams, replace with **sinks/side outputs** providing backpressure, idempotency, retention, and checkpoints.
- `TreeMap` gives deterministic window iteration, yet advancing watermarks scans every open window; real engines use **event-time timers** and state backends.
- The model emits **`ON_TIME` and `FINAL`** even when the watermark leaps past both thresholds in one step. Real frameworks may emit final-only or trigger differently.
- If an event arrives past `windowEnd` before any state was created for that window, the model creates state, accepts it, and emits `ON_TIME`/`FINAL` on the next watermark advance. That is a simplification; production needs **immediate triggers** for windows already past end yet before final.
- Each update gets an in-memory version; production sinks need durable idempotency keys and revision rules recoverable across checkpoints. Never treat the demo's local version as an end-to-end exactly-once guarantee.

## 11. Java 17: Clock-Independent Verification Suite

You can write standalone assertions calling `WindowBoundaryDemo` directly. Idea: **time and watermarks are test-controlled inputs**, avoiding `Thread.sleep()`.

Place the class below in the same package as `WindowBoundaryDemo`, or in the same directory if using the default package.

```java
import java.time.Instant;
import java.util.List;

public class WindowBoundaryChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Instant at(String iso) {
        return Instant.parse(iso);
    }

    static void testHalfOpenBoundary() {
        Instant w0Start = at("2026-11-29T10:00:00Z");
        Instant w1Start = at("2026-11-29T10:05:00Z");

        check(WindowBoundaryDemo.Processor.startFor(
                at("2026-11-29T10:00:00Z")).equals(w0Start),
                "Wrong start");
        check(WindowBoundaryDemo.Processor.startFor(
                at("2026-11-29T10:04:59.999Z")).equals(w0Start),
                "Wrong end-epsilon");
        check(WindowBoundaryDemo.Processor.startFor(
                at("2026-11-29T10:05:00Z")).equals(w1Start),
                "Exact end must enter next window");

        Instant epochBefore = Instant.ofEpochMilli(-1L);
        check(WindowBoundaryDemo.Processor.startFor(epochBefore)
                .equals(Instant.ofEpochMilli(-300000L)),
                "Floor division failed on negative timestamp");
    }

    static void testOnTimeLateFinal() {
        var p = new WindowBoundaryDemo.Processor();
        p.onEvent(WindowBoundaryDemo.sale(
                "A", "2026-11-29T10:01:00Z", 100));
        p.advanceWatermark(at("2026-11-29T10:05:00Z"));

        check(p.updates().size() == 1, "Expected one ON_TIME");
        check(p.updates().get(0).kind()
                == WindowBoundaryDemo.Kind.ON_TIME,
                "Expected ON_TIME");

        var late = p.onEvent(WindowBoundaryDemo.sale(
                "B", "2026-11-29T10:04:59.999Z", 200));
        check(late == WindowBoundaryDemo.Decision.ACCEPTED_LATE,
                "Late event should be accepted before final");
        check(p.updates().size() == 2, "Expected UPSERT");
        check(p.updates().get(1).totalCents() == 300,
                "Wrong sum after UPSERT");

        p.advanceWatermark(at("2026-11-29T10:06:59.999Z"));
        check(p.openWindowCount() == 1,
                "Must not clean up before final threshold");
        p.advanceWatermark(at("2026-11-29T10:07:00Z"));
        check(p.openWindowCount() == 0,
                "Must clean up at final threshold");

        var dropped = p.onEvent(WindowBoundaryDemo.sale(
                "C", "2026-11-29T10:03:00Z", 400));
        check(dropped == WindowBoundaryDemo.Decision.TOO_LATE,
                "Very late must route to side output");
        check(p.veryLateEvents().size() == 1,
                "Wrong very-late count");
    }

    static void testReorderBeforeWatermark() {
        List<WindowBoundaryDemo.Sale> events = List.of(
                WindowBoundaryDemo.sale(
                        "A", "2026-11-29T10:01:00Z", 100),
                WindowBoundaryDemo.sale(
                        "B", "2026-11-29T10:03:00Z", 50),
                WindowBoundaryDemo.sale(
                        "C", "2026-11-29T10:04:00Z", 200)
        );

        var p1 = new WindowBoundaryDemo.Processor();
        var p2 = new WindowBoundaryDemo.Processor();
        for (var event : events) p1.onEvent(event);
        for (int i = events.size() - 1; i >= 0; i--) {
            p2.onEvent(events.get(i));
        }

        Instant finalWm = at("2026-11-29T10:07:00Z");
        p1.advanceWatermark(finalWm);
        p2.advanceWatermark(finalWm);

        var u1 = p1.updates().get(p1.updates().size() - 1);
        var u2 = p2.updates().get(p2.updates().size() - 1);
        check(u1.kind() == WindowBoundaryDemo.Kind.FINAL,
                "P1 needs FINAL");
        check(u2.kind() == WindowBoundaryDemo.Kind.FINAL,
                "P2 needs FINAL");
        check(u1.totalCents() == 350 && u2.totalCents() == 350,
                "Total depended on arrival order");
        check(u1.count() == 3 && u2.count() == 3,
                "Count depended on arrival order");
    }

    public static void main(String[] args) {
        testHalfOpenBoundary();
        testOnTimeLateFinal();
        testReorderBeforeWatermark();
        System.out.println("ALL WINDOW CHECKS PASSED");
    }
}
```

Expected output:

```text
ALL WINDOW CHECKS PASSED
```

These checks demonstrate **deterministic assertions**, not full production streaming QA. Add tests for watermarks jumping across multiple windows, partition changes, restarts, duplicates, late events right at thresholds, and session windows.

## 12. Permutation and Property Testing Instead of Single Timelines

### 12.1. Properties of Tumbling Windows

For a valid timestamp and fixed configuration:

```text
start(eventTime) <= eventTime < end(eventTime)
end(eventTime) = start(eventTime) + windowSize
start(eventTime + windowSize)
  = start(eventTime) + windowSize
```

The last property applies to fixed-duration, epoch-aligned windows over non-overflowing timestamp ranges. Generate thousands of random timestamps right before/after boundaries to expose floor-division, precision, and addition bugs.

### 12.2. Permutation Invariance

Given set `S` with unique event IDs, identical filtering, and **no events dropped by watermarks/lateness**:

```text
Aggregate(S)
  = Aggregate(permutation(S))
```

Do not insist on **identical intermediate update sequences** across runs if events interleave with watermarks differently. Compare **final state per window key** or a canonical multiset of outputs per contract.

### 12.3. Permuting Events Against a Fixed Watermark Schedule

In streaming tests, reordering events while **keeping the same watermark schedule** can push some previously accepted events into `TOO_LATE`. Hence, if a test requires invariant results, ensure all permutations stay inside the **accepted** domain. When intentionally crossing watermarks, verify that **differences match the late policy** and corresponding metrics rather than forcing outputs to stay equal.

### 12.4. Repartitioning

Split the same dataset across two or more partitions and rerun with varied worker counts. For `SUM/COUNT`:

- The final valid event set stays identical.
- No event is counted twice due to replay or uncontracted fan-out.
- Totals per window and grouping key match.
- Multi-partition watermarks follow engine combination rules, usually constrained by slow partitions; **idle partition** policies must also be tested.

## 13. Timezones, DST, and Precision: Easily Missed Edges

### 13.1. `Instant` vs. Local Date-Time

`Instant` represents an absolute instant. `LocalDateTime` is merely a wall-clock date/time **without timezone**, so `2026-11-01 01:30` can be **non-unique** during a DST fall-back transition. Conversely, spring-forward jumps create local times that never exist.

If reports require **daily totals in local time**, build windows using the business `ZoneId` rather than adding 24 hours from UTC midnight. DST transition days span 23 or 25 hours.

**Tests to include:**

1. Two distinct instants sharing the same local wall-clock time on "fall back" day.
2. Nonexistent local time on "spring forward" day.
3. Windows crossing exact midnight and day/month/year boundaries.
4. Inputs carrying mixed timezones/offsets resolving to the same `Instant`.
5. Conversions between `ZonedDateTime` and `Instant` under the environment's timezone database version.

### 13.2. Seconds, Milliseconds, and Nanoseconds

Epoch timestamps may be stored in `seconds` or `milliseconds`. Parsing `1_700_000_000` as milliseconds instead of seconds shifts timestamps by decades; records suddenly appear "very late."

Parsing tests should cover:

| Input | Contract | Check |
|---|---|---|
| ISO-8601 with `Z` | UTC instant | Parse to `Instant` |
| ISO-8601 with `+07:00` | Same absolute instant after offset conversion | Compare epoch |
| Epoch seconds | Seconds since epoch | Use `Instant.ofEpochSecond` |
| Epoch milliseconds | Milliseconds since epoch | Use `Instant.ofEpochMilli` |
| Local date/time missing zone | Cannot infer unique instant | Reject or apply contracted zone |
| Leap seconds / unusual formats | Library/source-dependent | Never silently invent uncontracted rules |

**Choose data and window precision before writing ±ε tests.** Never mix milliseconds from source A with nanoseconds from source B without defining a canonical precision.

## 14. Joins, CEP, and Stateful Windows: Testing Other Time-Dependent Paths

Pipelines rarely do only `groupBy(window)`. Joins and CEP also depend on boundaries:

### Interval Joins

If valid payment requires `orderTime <= paymentTime <= orderTime + 5 minutes`:

```text
payment = orderTime - ε       -> DO NOT MATCH
payment = orderTime           -> MATCH
payment = orderTime + 5m      -> MATCH
payment = orderTime + 5m + ε  -> DO NOT MATCH
```

Moreover, purging pending order state depends on **the payment stream's watermark**, and purging pending payment state depends on **the order stream's watermark**. Test payments arriving before orders, stalled watermarks, and many-to-many key collisions to prevent drops or double-counted pairs.

### Sequential CEP

For a pattern of three consecutive `FAILED` events within ten minutes:

- `FAILED–FAILED–FAILED` within limit: emit alert.
- `FAILED–SUCCESS–FAILED–FAILED`: **no** three consecutive failures after `SUCCESS`.
- Late `SUCCESS` arriving between three already-alerted `FAILED`s: per contract, revise/retract alert or route to side output.
- Three `FAILED`s at exact ten-minute boundary: verify `<` vs `<=`.
- Two events sharing timestamp: require sequence/tie-breaker for deterministic order.

CEP patterns can hold many partial matches; you cannot fix a window total with `UPSERT` if the entire match set and emitted alerts changed.

## 15. Checkpoints, Retries, and Failures: Tests That Actively Inject Faults

Events can be reread and reprocessed when jobs crash before committing checkpoints. Emitted outputs can also be resent if sinks do not participate in transactions or lack idempotency keys.

**A solid recovery test should:**

1. Run the verification dataset without faults and save reference outputs.
2. Re-run the same data, deliberately killing the worker after processing some events yet before checkpointing.
3. Restore **window state, source positions, watermarks/timers, and dedup state** from the last valid mark.
4. Replay uncommitted events.
5. Compare final state, record counts, and sink upsert/retraction outcomes against the reference run.
6. Repeat at different crash points: right before `ON_TIME`, after `UPSERT` before checkpoint, and right during `FINAL`/state cleanup.

Comparing only in-RAM `sum` leaves **sink** paths untested: a sent `UPSERT` could replay, a `FINAL` could vanish, or a replayed record could bypass expired dedup state.

### Result Keys and Revisions

An aggregate may be identified by:

```text
(logicVersion, windowStart, windowEnd, groupKey)
```

Each update carries a revision or transaction ID per system design. The sink must enforce **which update wins** and prevent an older revision from overwriting a newer one when outputs arrive out of order. Never assume every sink gives exactly-once automatically just because workers checkpoint.

### Testing Very Late Arrivals After State Cleanup

Scenario:

```text
10:05  W0 ON_TIME
10:07  W0 FINAL, state removed
10:20  E-old(eventTime=10:03) arrives
```

The main path must enforce **the exact `TOO_LATE` policy**, never recreating an empty W0 and emitting a brand-new sum overwriting 350 cents. If business rules demand historical edits, route the event through a versioned correction/backfill pipeline with full data.

## 16. Testing Distributed Systems and Multi-Input Watermarks

In multi-partition jobs, job-wide watermarks usually track the slowest relevant input. Example:

```text
Partition A watermark = 10:15
Partition B watermark = 10:03
Window W0 end        = 10:05
```

If the engine uses min watermark to avoid dropping valid events from B, W0 **must not finalize globally** merely because A hit 10:15. A disconnected or empty partition can freeze watermarks and stall state cleanup.

**Idleness** mechanisms allow genuinely idle partitions not to block progress, yet require strict rules and tests:

- If Partition B is marked idle too early, does B's subsequent data get falsely classified very late?
- When B resumes after silence, can the watermark regress, and how does the engine handle it?
- Scaling from 4 to 8 workers: do keyed state and timers restore onto the right new owners?
- When a worker replays old data, does the sink receive duplicate aggregates or stale versions?
- When key skew lags one worker, does the watermark reflect that partition's true progress?

**Never use the system-wide maximum timestamp as watermark assuming all sources caught up.** Future outlier timestamps or one fast partition cause premature closure of slow partitions' windows.

## 17. Measuring and Observing Test Outcomes

| Metric | Meaning |
|---|---|
| `events_ingested` / `events_accepted` | Total inputs vs. main-path accepted events |
| `events_too_late` | Events classified very late |
| `event_time_lag` | Gap between source time and processing progress |
| `watermark_lag_by_partition` | Which partition holds back the watermark |
| `on_time_emissions` | Initial emissions |
| `upsert_emissions` / `retractions` | Revisions to previously emitted outputs |
| `final_emissions` | Finalized windows |
| `open_windows` / `state_bytes` | State pressure and cleanup progress |
| `checkpoint_duration` / `restore_duration` | Recovery overhead |
| `duplicate_rejections` | Redeliveries caught by dedup |
| `reconciliation_diff` | Discrepancy vs. reference source/snapshot |
| `sink_conflict_revision` | Older update arriving after newer update |

Monitoring only dropped events misses worse bugs: **events accepted into the wrong window**, or an `UPSERT` misread by downstream as an append multiplying totals.

Also test under **backpressure**: slow sinks, prolonged checkpoints, frozen watermarks, and growing queues. Correct event-time processing may require more state than planned; never "solve" memory pressure by artificially advancing watermarks and dropping valid data.

### Reconciliation Invariant

For **tumbling windows**, normalized inputs where each valid ID contributes once satisfy:

```text
SUM(final totals across non-overlapping windows)
  = SUM(amountCents of accepted events)
```

assuming windows cover all evaluated events without unapplied corrections; if overdue records were excluded from the main path, **reconcile them separately** rather than pretending final totals match all inputs regardless of late policy. For sliding windows, one event enters multiple windows, so simple global output summing no longer equals input sum.

## 18. Common Mistakes

1. **Making `end` inclusive across adjacent windows.** Boundary events count twice.
2. **Using truncation-toward-zero integer division for negative timestamps.** Misbuckets pre-epoch timestamps.
3. **Confusing event time with processing time.** Backlogs or replays alter results.
4. **Calling `Instant.now()` inside tests.** Tests become flaky and host-speed-dependent.
5. **Testing only in-order arrivals.** Misses out-of-order bugs.
6. **Treating watermark as max observed timestamp.** Drops slow-partition data.
7. **Confusing allowed lateness with per-event delay.** Breaks window closing rules.
8. **Deleting state right at `ON_TIME`.** Loses ability to absorb permitted late events.
9. **Recreating an empty window when an event arrives past `FINAL`.** Risks overwriting historical reports.
10. **Appending `ON_TIME`/`UPSERT`/`FINAL` rows and summing them.** Multiplies the same window total.
11. **Summing all sliding windows and comparing to input totals.** Ignores intentional overlap.
12. **Assuming exact-gap session boundaries always merge.** `<` vs `<=` depends on policy.
13. **Ignoring DST/timezones and precision.** Shifts events across dates or windows.
14. **Summing multi-currency amounts together.** Timestamps may be right while money is meaningless.
15. **Skipping checkpoint, replay, and sink idempotency tests.** In-RAM logic passes while published outputs duplicate or lose data.
16. **Checking only row counts without checking keys, totals, and revisions.** Two broken outputs can share identical counts.
17. **Manually pushing watermarks ahead to save RAM.** Forces valid events into very-late drops.
18. **Failing to persist very-late traces for reconciliation/backfill.** Hides historical errors.

## 19. Practice Exercises

**Exercise 1 — Tumbling boundaries.** For 5-minute window `[10:00,10:05)`, classify `09:59:59.999`, `10:00:00`, `10:04:59.999`, and `10:05:00`. Explain why half-open intervals are used.

**Exercise 2 — Pre-epoch timestamps.** With 5-minute UTC epoch windows, which window does `eventTime = 1969-12-31T23:59:59.999Z` enter? Why can ordinary integer division fail?

**Exercise 3 — Sliding windows.** Size 10 minutes, slide 5 minutes. List windows containing events at exact `10:05` and `10:10`. Should you sum all window totals and compare against input totals?

**Exercise 4 — Session gaps.** A user has events at 10:00 and 10:16, then receives 10:08. With a 10-minute gap under `< gap`, must the two sessions merge? If the middle event arrives after one session finalized, what extra policy is needed?

**Exercise 5 — Watermark at exact thresholds.** With W0 end 10:05 and 2-minute allowed lateness under this lesson's model, advance the watermark to `10:04:59.999`, `10:05:00`, `10:06:59.999`, and `10:07:00`. State status and late-event acceptance at each point.

**Exercise 6 — Out-of-order arrivals.** Events `10:01/100`, `10:04/200`, and `10:03/50` arrive in order `10:04`, `10:01`, `10:03` before watermark passes 10:05. Compute the final sum and write tests with at least two input permutations.

**Exercise 7 — Very late data.** W0 finalized at watermark 10:07. An event with event time 10:02 is ingested at 11:00. Name three handling approaches and how to reconcile if financial reports demand full history.

**Exercise 8 — Upserts.** A window emitted `count=2,sum=300`. A late event revises it to `count=3,sum=350`. Design the result key/schema and sink behavior so totals count as 350, not 650.

**Exercise 9 — Recovery.** Kill a job after emitting `UPSERT` yet before checkpointing. On recovery, the event replays. Identify which state, source positions, and sink/idempotency data must persist so the final result reflects it once.

**Exercise 10 — Slow partition.** Partition A has watermark 10:15; B has 10:03. Using min watermark, has W0 ending 10:05 finalized? When can B be marked idle, and what must be tested when B resumes?

**Exercise 11 — Timezones.** A "daily local revenue" report runs in a DST-observing timezone. Why can't every day be a fixed 86,400-second window? Design two tests on DST transition days.

**Exercise 12 — Timestamp precision.** One source emits seconds; another emits nanoseconds. Specify a canonical representation and tests preventing boundary events from jumping windows due to truncation/rounding.

**Exercise 13 — Property testing.** Write a timestamp generator around tumbling boundaries verifying `start <= t < end` and `start(t+size)=start(t)+size`. Include negative pre-epoch timestamps.

**Exercise 14 — Arithmetic unit mismatches.** One window receives `100 USD` and `200 VND`. Why is `SUM(amount)=300` wrong in business terms despite correct windowing? Propose grouping keys and handling rules.

**Exercise 15 — Windows and joins.** An order at 10:00 has payments at 10:05 and 10:05:00.001 under a join rule inclusive of `+5 minutes`. Which pair matches, and which stream's watermark governs purging pending orders?

### Hint for Exercise 5

```text
W0 = [10:00, 10:05), allowed lateness 2 minutes

watermark 10:04:59.999 -> not yet ON_TIME, accepts W0
watermark 10:05:00.000 -> ON_TIME, still accepts W0 and UPSERTs
watermark 10:06:59.999 -> not yet FINAL, still accepts late
watermark 10:07:00.000 -> FINAL, purges state, new W0 events are TOO_LATE
```

## 20. Takeaway

**Testing windows is far more than testing a `groupBy`.** Verify `[start,end)` boundaries, timestamp precision, timezones, arrival permutations, watermark schedules, allowed-lateness thresholds, and post-finalization behavior. For sliding windows, one event legitimately belongs to multiple windows; for sessions, late events can move boundaries; for joins/CEP, state eviction and event ordering directly govern outcomes.

In **DATA_PROCESSING**, write the time contract first, use `Instant`/`Duration` and exact arithmetic, build tests with **controllable watermarks**, compare final results by key and version, inject crashes/replays to verify idempotency, and measure very-late streams separately. Never reduce memory by prematurely closing windows outside contract; instead use state backends, backpressure, retention policies, and backfill/reconciliation workflows. A reliable time-processing pipeline **preserves exact boundaries, accepted records, and final outputs**, even when events arrive out of order or long after occurrence.
