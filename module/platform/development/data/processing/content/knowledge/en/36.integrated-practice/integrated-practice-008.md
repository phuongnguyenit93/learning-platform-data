# Handling Out-of-Order Events in Time Windows

In the **Integrated Practice** chapter of the **DATA_PROCESSING** module, we connect Java Collections and the Stream API to pipelines for normalization, filtering, transformation, grouping, joining, and aggregation. Unlike a finite sorted list, streaming events can arrive **out of occurrence-time order**. A payment made at 10:02 may reach the system after a payment at 10:06 due to network delays, queue backlogs, worker retries, or multiple upstream sources.

If 5-minute revenue windows are computed from arrival time, a 10:00–10:05 transaction can be miscounted into 10:05–10:10. If a window closes immediately upon seeing any timestamp past 10:05, late-arriving events are dropped. Conversely, if windows never close, retained state grows without bound.

This practice exercise builds an **event-time tumbling window** processor in Java 17 simulating **watermarks**, **allowed lateness**, **duplicate event suppression**, **too-late events**, **window finalization**, and **reconciliation**. We then examine how to translate this design to streaming engines, batch jobs, and distributed systems with checkpoints, backpressure, and durable sinks.

**Learning outcomes:**

- Explain the differences among *event time*, *processing time*, arrival time, and observed order.
- Define half-open windows `[start, end)`, watermarks, and late-event policies.
- Handle out-of-order events without prematurely closing windows or double-counting on replay.
- Build a standalone Java 17 example with clear test inputs and verifiable answers.
- Choose a finalization policy: wait to emit one stable result, emit early updates followed by corrections, or route too-late events to a separate branch.
- Identify the effects of multiple partitions, changing reference data, memory bounds, failures, and checkpoints on aggregated results.

## 1. Practice Context and Data Contract

Assume the system receives payment events. Each event has:

| Field | Meaning | Example |
| --- | --- | --- |
| `eventId` | Unique event identifier within the scoped source | `P-004` |
| `region` | Grouping dimension for revenue aggregation | `HN`, `HCM` |
| `eventTime` | Time when payment **actually occurred**, as UTC `Instant` | `2026-11-28T10:02:00Z` |
| `amountVnd` | Monetary value in VND, non-negative | `30000` |
| `arrivalOrder` | Order in which the system observes the event in the test | 4 |

In this example, `eventId` is unique within a single-tenant stream. In multi-tenant systems, use a composite key such as `(tenantId, eventId)` so events from different organizations are never conflated.

**Business rule:** Count each valid payment event **once**, grouped by `region` and **5-minute event-time windows**. For whole VND, use `long` with `Math.addExact` to detect overflow; for exchange rates or fractional money, use `BigDecimal` with explicit rounding rules.

Exercise scope:

- *Tumbling* windows: each event belongs to **exactly one** 5-minute window.
- Illustrative watermark: `maxEventTimeSeen - 2 minutes`.
- Accept window updates until the watermark **reaches** `windowEnd + 2 minutes`.
- **Emit final results only** upon window close; no early emissions with updates in the illustrative Java version.
- Events with matching ID and payload are ignored; events with matching ID and conflicting payload raise an error.
- Events targeting an already-closed window are recorded as **too late** and do not alter published results.

These rules are **this exercise's specific contract**. Streaming engines differ in watermark/timer semantics, grace periods, and boundary handling; always verify the exact semantics of the engine in use.

## 2. Event Time, Processing Time, and Arrival Time

Three timestamps are often confused:

1. **Event time:** When the event happened at the source, e.g., a customer paid at 10:02.
2. **Ingestion/arrival time:** When the broker or application received the event, potentially later due to networks, retries, or offline sync.
3. **Processing time:** When the worker actually processes the event; even later when queues back up.

Example:

```text
Event A: occurred 10:01 → arrived 10:01:10 → processed 10:01:15
Event B: occurred 10:06 → arrived 10:06:02 → processed 10:06:20
Event C: occurred 10:02 → arrived 10:06:30 → processed 10:06:40

Processing order: A → B → C
Event-time order: A → C → B
```

Grouping by processing time places C in a different window than when it occurred. For revenue by transaction time, use event time; for requests **handled** by a server in 5 minutes, processing time may be intentional.

**Event time must also be trustworthy:** client-device clocks can skew, be tampered with, or lack time zones. Real systems must bound timestamps against unreasonable past/future drift, define trusted time sources, and handle invalid timestamps explicitly.

## 3. Five-Minute Windows with Half-Open Boundaries

For 5-minute tumbling windows in UTC:

```text
10:00:00Z ├──────────── [10:00, 10:05) ────────────┤ 10:05:00Z
10:05:00Z ├──────────── [10:05, 10:10) ────────────┤ 10:10:00Z
10:10:00Z ├──────────── [10:10, 10:15) ────────────┤ 10:15:00Z
```

Notation `[start, end)` means **start inclusive, end exclusive**:

- Event at `10:04:59.999Z` belongs to `[10:00, 10:05)`.
- Event at exact `10:05:00Z` belongs to `[10:05, 10:10)`.
- Event at exact `10:10:00Z` belongs to `[10:10, 10:15)`.

With millisecond timestamps and `windowSize = 300000 ms`, compute:

\[
\text{windowStartMs}
= \left\lfloor \frac{\text{eventEpochMs}}{300000}\right\rfloor
\cdot 300000
\]

Use `Math.floorDiv` rather than truncating integer division if timestamps prior to the 1970 epoch must be supported. In this example, all events occur on 2026-11-28 at second precision.

### When to Use Sliding or Session Windows?

| Type | Example | Meaning and caveats |
| --- | --- | --- |
| **Tumbling** | 10:00–10:05, 10:05–10:10 | One event belongs to one window; easy total reconciliation |
| **Sliding/hopping** | 5-minute window, sliding every 1 minute | One event can belong to multiple windows; do not sum windows as unique transactions |
| **Session** | Session ends after 10 minutes of inactivity | Late events can merge two prior sessions, requiring state updates or merges |

We use tumbling windows to focus on out-of-order handling. Other window types complicate closing boundaries and reconciliation.

## 4. Watermarks and Allowed Lateness Are Two Distinct Concepts

A **watermark** estimates **event-time** progress: the system assumes most events earlier than that timestamp have been seen. A watermark is not a guarantee that older events will never arrive; events slower than the assumption can still show up.

In our single-stream simulation:

\[
W = \max(\text{seen eventTime}) - \text{outOfOrderBound}
\]

Choose `outOfOrderBound = 2 minutes`. When the latest timestamp seen is `10:06`, the watermark is `10:04`. An event at `10:02` arriving afterward is **behind the watermark**, yet not necessarily too late for its window.

**Allowed lateness** here is how long a window stays open past its end timestamp. Choose `allowedLateness = 2 minutes`, so `[10:00, 10:05)` finalizes when:

\[
W \geq \text{10:05} + \text{2 minutes} = \text{10:07}
\]

Therefore:

- Watermark `10:04`: a `10:02` event **is still accepted** into `[10:00, 10:05)`.
- Watermark `10:06:59`: a `10:03` event can still be accepted under this policy.
- Watermark `10:07` onward: window `[10:00, 10:05)` **is closed**; any new event for it routes to the too-late branch.

Never equate "`eventTime < watermark`" with "must drop the event." With allowed lateness, an event behind the watermark can still update an **unexpired** window. Moreover, watermarks and allowed lateness are not simply extra processing-time delays; they control **event-time progress semantics and state lifecycle**.

```mermaid
flowchart TD
    A["Receive event"] --> B["Validate and check format"]
    B --> C{"Event ID already processed?"}
    C -->|Yes, same content| D["Drop duplicate / increment duplicateCount"]
    C -->|Yes, conflicting content| X["Raise data error"]
    C -->|No| E["Compute event-time window"]
    E --> F{"Watermark past close deadline?"}
    F -->|Yes| G["Too late / quarantine"]
    F -->|No| H["Update count + sum by key"]
    H --> I["Update max event time and watermark"]
    I --> J["Finalize eligible windows"]
```

**Order in the example:** Check the window's status against the current watermark **before accepting the current event**, then advance the watermark if the event carries a new maximum timestamp. This is implemented explicitly in the Java code below.

## 5. Test Data: Intentionally Out-of-Order and Duplicated

We receive nine deliveries in the exact arrival order below. The time column is **UTC event time**, not arrival time:

| Arrival | Event ID | Event time | Region | VND | Test purpose |
| ---: | --- | --- | --- | ---: | --- |
| 1 | P-001 | 10:01 | HN | 100 | First record |
| 2 | P-002 | 10:04 | HN | 50 | Same 10:00 window |
| 3 | P-003 | 10:06 | HCM | 20 | Advances watermark to 10:04 |
| 4 | P-004 | 10:02 | HN | 30 | Out of order, **still accepted** |
| 5 | P-002 | 10:04 | HN | 50 | Exact duplicate, must be ignored |
| 6 | P-005 | 10:10 | HN | 10 | Watermark to 10:08, closes 10:00 window |
| 7 | P-006 | 10:03 | HN | 60 | Too late, must not enter closed window |
| 8 | P-007 | 10:07 | HCM | 40 | Behind watermark 10:08, but 10:05 window still open |
| 9 | P-008 | 10:15 | HN | 5 | Watermark to 10:13, closes 10:05 window |

Watermark progression after each arrival:

| Arrival | `maxSeenEventTime` | Watermark | Notable state |
| ---: | --- | --- | --- |
| 1 | 10:01 | 09:59 | Window 10:00 open |
| 2 | 10:04 | 10:02 | Window 10:00 open |
| 3 | 10:06 | 10:04 | Window 10:00 open |
| 4 | 10:06 | 10:04 | P-004 accepted |
| 5 | 10:06 | 10:04 | P-002 duplicate, not added |
| 6 | 10:10 | 10:08 | Finalizes `[10:00,10:05)` |
| 7 | 10:10 | 10:08 | P-006 routed to late branch |
| 8 | 10:10 | 10:08 | P-007 accepted into 10:05 window |
| 9 | 10:15 | 10:13 | Finalizes `[10:05,10:10)` |

**Final answers** once the bounded source completes:

| Window UTC | Region | Retained events | Count | Sum VND |
| --- | --- | --- | ---: | ---: |
| `[10:00,10:05)` | HN | P-001, P-002, P-004 | 3 | 180 |
| `[10:05,10:10)` | HCM | P-003, P-007 | 2 | 60 |
| `[10:10,10:15)` | HN | P-005 | 1 | 10 |
| `[10:15,10:20)` | HN | P-008 | 1 | 5 |
| **Total** | — | — | **7** | **255** |

Arrivals **9 = 7 accepted + 1 duplicate + 1 too late**. This is the delivery-count invariant for the test set; if format-invalid events occur, add a corresponding rejected branch. The total **255 VND** sums only eligible events; the 60 VND too-late payment must not be silently added to the published report.

## 6. Standalone Java 17: Tumbling Windows with Watermarks

The program uses **only the Java standard library**, with no Kafka, Flink, or external dependencies. It deliberately constrains the model to **a single observed stream and single process** so watermark logic is crystal clear before introducing checkpoints/partitions.

Components:

1. `Payment` holds ID, region, event time, and amount.
2. `WindowKey` holds window start timestamp and region.
3. `WindowState` maintains `count` and `sum`, updated via `Math.addExact`.
4. `Processor` tracks max event time, watermark, seen IDs, open windows, and too-late records.
5. When watermark reaches `windowEnd + allowedLateness`, the processor **emits the final result and removes window state**.
6. `finishBoundedInput()` is used only when a **bounded input is known to have ended**; unbounded streams must never flush all windows merely because events pause briefly.

### Source Code

Save as `OutOfOrderWindowDemo.java` and run with JDK 17:

```text
javac OutOfOrderWindowDemo.java
java OutOfOrderWindowDemo
```

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class OutOfOrderWindowDemo {

    record Payment(
        String eventId, String region, Instant eventTime, long amountVnd
    ) {}

    record WindowKey(long startEpochMillis, String region) {}

    record Report(
        Instant windowStart, Instant windowEnd,
        String region, long eventCount, long totalVnd
    ) {}

    static final class WindowState {
        private long count;
        private long sum;

        void add(Payment event) {
            // Compute both additions before mutating state,
            // so overflow never leaves partially updated state.
            long nextCount = Math.addExact(count, 1L);
            long nextSum = Math.addExact(sum, event.amountVnd());
            count = nextCount;
            sum = nextSum;
        }
    }

    static final class Processor {
        private static final long WINDOW_MS =
            Duration.ofMinutes(5).toMillis();
        private static final long OUT_OF_ORDER_MS =
            Duration.ofMinutes(2).toMillis();
        private static final long ALLOWED_LATENESS_MS =
            Duration.ofMinutes(2).toMillis();

        private final Map<WindowKey, WindowState> openWindows =
            new HashMap<>();
        private final Map<String, Payment> seenByEventId =
            new HashMap<>();
        private final List<Payment> tooLateEvents =
            new ArrayList<>();
        private final List<Report> emitted =
            new ArrayList<>();

        private long maxSeenEventMs = Long.MIN_VALUE;
        private long watermarkMs = Long.MIN_VALUE;
        private long acceptedCount;
        private long duplicateCount;
        private long tooLateCount;
        private boolean finished;

        void onEvent(Payment event) {
            if (finished) {
                throw new IllegalStateException(
                    "Bounded source already finished"
                );
            }
            validate(event);

            // Demo: whole-stream dedup by eventId.
            // Unbounded streams need TTL or durable dedup storage.
            Payment previous = seenByEventId.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalArgumentException(
                        "Same eventId with different payload: " + event.eventId()
                    );
                }
                duplicateCount++;
                return;
            }

            long eventMs = event.eventTime().toEpochMilli();
            long startMs = Math.multiplyExact(
                Math.floorDiv(eventMs, WINDOW_MS), WINDOW_MS
            );
            long deadlineMs = Math.addExact(
                startMs, WINDOW_MS + ALLOWED_LATENESS_MS
            );

            // Closed windows do not revise emitted results.
            if (watermarkMs >= deadlineMs) {
                tooLateCount++;
                tooLateEvents.add(event);
                return;
            }

            WindowKey key = new WindowKey(startMs, event.region());
            WindowState state = openWindows.computeIfAbsent(
                key, unused -> new WindowState()
            );
            state.add(event);
            seenByEventId.put(event.eventId(), event);
            acceptedCount++;

            if (eventMs > maxSeenEventMs) {
                maxSeenEventMs = eventMs;
                watermarkMs = Math.subtractExact(
                    maxSeenEventMs, OUT_OF_ORDER_MS
                );
                closeReadyWindows();
            }
        }

        private void closeReadyWindows() {
            Iterator<Map.Entry<WindowKey, WindowState>> iterator =
                openWindows.entrySet().iterator();

            while (iterator.hasNext()) {
                Map.Entry<WindowKey, WindowState> entry =
                    iterator.next();
                WindowKey key = entry.getKey();
                long deadlineMs = Math.addExact(
                    key.startEpochMillis(),
                    WINDOW_MS + ALLOWED_LATENESS_MS
                );
                if (watermarkMs >= deadlineMs) {
                    emitFinal(key, entry.getValue());
                    iterator.remove();
                }
            }
        }

        private void emitFinal(WindowKey key, WindowState state) {
            long endMs = Math.addExact(
                key.startEpochMillis(), WINDOW_MS
            );
            emitted.add(new Report(
                Instant.ofEpochMilli(key.startEpochMillis()),
                Instant.ofEpochMilli(endMs),
                key.region(), state.count, state.sum
            ));
        }

        // Only applies when all inputs of a bounded source have been read.
        void finishBoundedInput() {
            if (finished) {
                return;
            }
            for (Map.Entry<WindowKey, WindowState> entry
                    : openWindows.entrySet()) {
                emitFinal(entry.getKey(), entry.getValue());
            }
            openWindows.clear();
            finished = true;
        }

        List<Report> reports() {
            return emitted.stream()
                .sorted(Comparator
                    .comparing(Report::windowStart)
                    .thenComparing(Report::region))
                .toList();
        }

        List<Payment> lateEvents() {
            return List.copyOf(tooLateEvents);
        }

        long acceptedCount() { return acceptedCount; }
        long duplicateCount() { return duplicateCount; }
        long tooLateCount() { return tooLateCount; }
        long watermarkMillis() { return watermarkMs; }

        private static void validate(Payment event) {
            Objects.requireNonNull(event, "event");
            if (event.eventId() == null || event.eventId().isBlank()
                    || event.region() == null || event.region().isBlank()
                    || event.eventTime() == null
                    || event.amountVnd() < 0L) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    static Instant instant(String time) {
        return Instant.parse("2026-11-28T" + time + ":00Z");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Payment duplicateOfP2 =
            new Payment("P-002", "HN", instant("10:04"), 50);

        List<Payment> arrivals = List.of(
            new Payment("P-001", "HN",  instant("10:01"), 100),
            duplicateOfP2,
            new Payment("P-003", "HCM", instant("10:06"), 20),
            new Payment("P-004", "HN",  instant("10:02"), 30),
            duplicateOfP2, // Same event ID and same payload.
            new Payment("P-005", "HN",  instant("10:10"), 10),
            new Payment("P-006", "HN",  instant("10:03"), 60),
            new Payment("P-007", "HCM", instant("10:07"), 40),
            new Payment("P-008", "HN",  instant("10:15"), 5)
        );

        Processor processor = new Processor();
        for (Payment event : arrivals) {
            processor.onEvent(event);
        }

        // Before finish: watermark 10:13 has already closed 2 windows.
        check(processor.reports().size() == 2,
            "Wrong number of windows closed by watermark");
        check(processor.watermarkMillis()
                == instant("10:13").toEpochMilli(),
            "Wrong watermark timestamp");

        processor.finishBoundedInput();

        List<Report> expected = List.of(
            new Report(instant("10:00"), instant("10:05"),
                       "HN", 3, 180),
            new Report(instant("10:05"), instant("10:10"),
                       "HCM", 2, 60),
            new Report(instant("10:10"), instant("10:15"),
                       "HN", 1, 10),
            new Report(instant("10:15"), instant("10:20"),
                       "HN", 1, 5)
        );

        check(processor.reports().equals(expected),
            "Window results differ from oracle");
        check(processor.acceptedCount() == 7,
            "Wrong accepted event count");
        check(processor.duplicateCount() == 1,
            "Did not catch exact duplicate");
        check(processor.tooLateCount() == 1,
            "Did not catch too-late event");
        check(processor.lateEvents().get(0).eventId().equals("P-006"),
            "Wrong event routed to late branch");
        check(arrivals.size()
                == processor.acceptedCount()
                 + processor.duplicateCount()
                 + processor.tooLateCount(),
            "Arrivals not fully accounted for");

        long resultCount = processor.reports().stream()
            .mapToLong(Report::eventCount).sum();
        long resultAmount = processor.reports().stream()
            .mapToLong(Report::totalVnd).sum();
        check(resultCount == 7 && resultAmount == 255,
            "Wrong totals after aggregation");

        System.out.println("PASS: 4 windows, 7 events, 255 VND");
        System.out.println("PASS: 1 duplicate, 1 too-late");
        processor.reports().forEach(System.out::println);
    }
}
```

### Expected Output

First two verification lines:

```text
PASS: 4 windows, 7 events, 255 VND
PASS: 1 duplicate, 1 too-late
```

The program then prints the four `Report` instances sorted by start time, then region. Values must match the answer table in Section 5.

**Intentional design choices in the demo:**

- Watermark advances **monotonically** when a larger timestamp arrives. Subsequent older events never move the watermark backward.
- Before accepting a new event, the processor checks whether the event's window has passed its close deadline; after accepting, the event's timestamp can advance the watermark and close **older windows**.
- `seenByEventId` stores all IDs to illustrate replay protection. On unbounded streams, this map **has unbounded memory** and is unsuitable for production; use state TTL, durable storage, or engine-managed deduplication.
- Upon window close, `WindowState` is removed from `openWindows`. Closed windows are not updated; too-late events go to `tooLateEvents` for investigation or custom handling.
- `finishBoundedInput()` applies only to **bounded sources truly finished reading**; a live streaming service cannot treat a quiet pause as end-of-stream.
- `Math.addExact` catches integer overflow on `count` and `sum`. If refunds/negative numbers exist, update validation and total checks accordingly.

### What the Demo Does Not Provide

The program lacks durable sources, checkpoints, transactions, DB writes, multi-partition handling, event authentication, or crash recovery. It is an **educational simulator of event-time aggregation**. In production, using a framework with native watermarks and state backends is usually far more practical than reimplementing the entire streaming lifecycle from scratch.

## 7. Why Both Out-of-Order Bound and Allowed Lateness Are Needed

Suppose the source has seen `10:10` and uses `outOfOrderBound = 2 minutes`:

```text
maxSeenEventTime = 10:10
watermark        = 10:08

window [10:00, 10:05)
  close deadline = 10:05 + 2 minutes = 10:07
  watermark 10:08 >= 10:07 → finalized

window [10:05, 10:10)
  close deadline = 10:10 + 2 minutes = 10:12
  watermark 10:08 < 10:12 → still accepts late events
```

The two parameters serve two distinct purposes:

| Parameter | What does it control? | Trade-offs when changing it |
| --- | --- | --- |
| **Out-of-order bound** | How far behind the max event time the watermark trails | Small bound → closes early, more late events; large bound → delays output, holds state longer |
| **Allowed lateness** | How long after window end the window keeps accepting events | Small lateness → fewer revisions/waits; large lateness → holds state longer, delays finalization |

Neither interval guarantees capturing 100% of events. They express **trade-offs among publication latency, state memory, and tolerance for delayed events**. Choose them from actual latency distributions and SLAs, never by guessing.

When the watermark reaches `windowEnd + allowedLateness`, the example arbitrarily closes **at equality** (`>=`). In a real streaming engine, verify whether timers/allowed lateness trigger at `windowEnd - 1ms` or `windowEnd` and how boundary events behave.

## 8. Policies for Too-Late Events

Once a window has emitted its final result, an event arriving too late has three common paths:

1. **Drop from primary output, but record metrics:** increment counters and store metadata to track how many events/values were excluded.
2. **Quarantine/side output:** route the event to a separate topic or table for investigation, controlled replay, or supplemental reports.
3. **Amend published reports:** emit a correction/upsert or retraction keyed by window, if business rules and sinks permit.

In the demo, P-006 at 10:03 arrives after watermark 10:08. HN window `[10:00,10:05)` already closed at **180 VND**, so P-006 **is not added**. If historical amendments are permitted, that window's HN total would change to **240 VND**. Never simply emit another `+60` row into a snapshot table with the same key expecting readers to sum them: an explicit update/retraction contract is required.

### Early Provisional Emissions and Updates

A streaming engine can emit aggregates before window finalization so dashboards respond quickly:

```text
Key = (tenant, region, windowStart)

UPSERT {key=(A,HN,10:00), count=2, sum=150, version=1}
UPSERT {key=(A,HN,10:00), count=3, sum=180, version=2}
FINAL  {key=(A,HN,10:00), count=3, sum=180, version=3}
```

These are three **versions of one aggregate**, not three separate transactions to sum together. The sink must understand upserts or changelogs (sometimes `UPDATE_BEFORE`/`UPDATE_AFTER`), enforce unique keys, and handle retries and version order. If P-006 arrives after `FINAL` and must still be counted, use an agreed *correction* mechanism rather than silently mutating history behind consumers' backs.

**Operational rule:** Never let late events disappear silently if they impact financial reporting. Logs, metrics, and quarantine must retain counts, scope, lateness, and handling reasons while protecting sensitive data in side outputs.

## 9. Reconciling Against a Sequential Calculation on Accepted Data

A simple oracle can take **the exact set of accepted events** and recompute via the Java Stream API or SQL. This verifies group keys and arithmetic, though it **does not verify that the late-event classification policy was right**; that must be checked against input timelines and watermark rules.

For the 7 valid events P-001, P-002, P-003, P-004, P-005, P-007, P-008:

```java
// acceptedEvents is List<Payment> already classified as ACCEPTED,
// excluding duplicates, too-late, and invalid records.
record GroupKey(Instant windowStart, String region) {}

Map<GroupKey, Long> sums = acceptedEvents.stream()
    .collect(java.util.stream.Collectors.groupingBy(
        e -> {
            long millis = e.eventTime().toEpochMilli();
            long start = Math.floorDiv(millis, 300_000L) * 300_000L;
            return new GroupKey(Instant.ofEpochMilli(start), e.region());
        },
        java.util.stream.Collectors.summingLong(Payment::amountVnd)
    ));
```

This **illustrative snippet** assumes `Payment`, `acceptedEvents`, and imports `Map`, `Instant`. `summingLong` does not report `long` overflow; for large amounts, use a collector summing with `Math.addExact`/`BigDecimal` or wider integer types.

On accepted events persisted to PostgreSQL (versions supporting `date_bin`), run a SQL cross-check:

```sql
-- accepted_events contains validated, deduplicated events
-- admitted by the watermark policy.
SELECT
    date_bin(
        INTERVAL '5 minutes',
        event_time,
        TIMESTAMPTZ '1970-01-01 00:00:00+00'
    ) AS window_start,
    region,
    COUNT(*) AS event_count,
    SUM(amount_vnd) AS total_vnd
FROM accepted_events
WHERE run_id = :run_id
GROUP BY window_start, region
ORDER BY window_start, region;
```

`:run_id` is a named-parameter placeholder, not raw `PreparedStatement` syntax; in plain JDBC, replace with `?` and bind. Ensure identical `runId`, snapshot, and timestamp semantics (UTC, time zone, resolution) for a fair comparison.

**Reconciliation invariants for the exercise:**

\[
\text{arrivals}
= \text{accepted} + \text{duplicate} + \text{tooLate}
= 7 + 1 + 1 = 9
\]

\[
\sum_{\text{windows}} \text{eventCount} = 7,\qquad
\sum_{\text{windows}} \text{totalVnd} = 255
\]

Reconcile **per `(windowStart,region)`** as well, not just grand totals. If an HN event is misgrouped into HCM, the grand total might still read 255 while regional reports are wrong.

In real pipelines, include `invalid`, `skipped`, `failed`, `retried`, and `uncommitted` branches as needed; attempt counts must never be confused with unique business event counts.

## 10. Integrating Enrichment and Temporal Joins

Real pipelines rarely just sum source amounts; they normalize region codes, filter statuses, and join dimensions like customer segment. In event-time processing, joins must answer: **which point-in-time of the reference data applies?**

For example, customer C01 is in segment RETAIL before 10:05 and VIP from 10:05 onward:

| customerId | segment | validFrom UTC | validTo UTC |
| --- | --- | --- | --- |
| C01 | RETAIL | 00:00 | 10:05 |
| C01 | VIP | 10:05 | no end yet |

An event occurring at **10:02** but arriving at **10:08** must attach **RETAIL** under an *as-of event-time join* contract. Joining against current customer state at 10:08 would misclassify the past transaction as VIP.

A temporal dimension SQL condition (assuming half-open validity intervals):

```sql
SELECT p.event_id, p.amount_vnd, d.segment
FROM accepted_payments p
JOIN customer_versions d
  ON d.tenant_id = p.tenant_id
 AND d.customer_id = p.customer_id
 AND d.valid_from <= p.event_time
 AND (d.valid_to > p.event_time OR d.valid_to IS NULL);
```

The data contract must guarantee **no overlapping validity intervals** per customer within a tenant; otherwise joins multiply transactions and double-count revenue. In Java processing, normalize/validate keys before looking up the matching version, avoiding per-item remote API calls where caching, bulk lookups, or storage-side joins work better.

**Preserve logical order:** Verify the event is valid and tenant-scoped, check duplicate IDs, resolve the event-time dimension version, and then aggregate by key. If a dimension is retroactively corrected, define whether previously published results must be recomputed.

## 11. Deploying on a Streaming Engine

Engines like Flink, Kafka Streams, or other event-processing platforms provide built-in windows, watermarks/grace periods, state, checkpoints, and sinks. Conceptual architecture:

```mermaid
flowchart LR
    A["Broker / input"] --> B["Parse + validate"]
    B --> C["Dedup eventId"]
    C --> D["Assign event time, watermark"]
    D --> E["Key by tenant + region"]
    E --> F["5-minute tumbling window"]
    F --> G["State sum + count"]
    G --> H["Finalize / update / late side output"]
    H --> I["Idempotent sink + audit"]
```

### Watermarks Across Multiple Partitions

The simulation used **one `maxSeenEventTime` variable**. In distributed streams, one partition may receive events at 10:30 while another is still at 10:04. Closing windows using the cluster-wide maximum would drop valid events from the slower partition.

Most engines compute downstream watermarks as the **minimum across active input watermarks**, combined with idle-partition policies. Understand your engine's exact mechanics: an idle partition emitting no signals can stall the entire pipeline's watermark, while falsely marking a partition idle closes windows prematurely and inflates late events.

When keying by `(tenantId, region)`, ensure events reach the right keyed state, state checkpoints safely, and ownership transfers cleanly on rescale. Arrival order across partitions is generally nondeterministic, so aggregations must use associative merges rather than depending on "who ran first."

### Checkpoints, Replays, and Sinks

A safe execution path:

```text
Read event / offset
  → validate, deduplicate, and update state
  → checkpoint state and corresponding source progress
  → sink writes results with transaction or idempotent upsert
  → publish checkpoint/offset under guaranteed protocol
```

Exact ordering depends on the engine. **Never assume** every source/sink provides atomic transactions or end-to-end exactly-once semantics. When a checkpoint succeeds before an external sink write, or the sink commits before offsets are persisted, transactions, replay handling, or idempotency are required.

If a process is killed, the demo's in-memory `HashMap` vanishes. In production, open windows, dedup records, and watermark progress must be persisted/restored by the framework; emitted sink outputs need keys like `(tenantId, region, windowStart)` plus version to prevent duplicates on replay.

### Late Data and Performance

Slower watermarks admit more late events at the cost of longer state retention and higher finalization latency. Under heavy load, monitor:

- Watermark lag and event-time vs. processing-time skew.
- Open window count, state size, and checkpoint duration.
- Rates of too-late, duplicate, invalid, and corrected events.
- Queue depth, wait times, consumer lag, backpressure, and sink latency.
- Key distribution to spot a region/tenant causing skew.

Adding workers does not fix every bottleneck: if the DB writer allows only 10 connections or an external API caps requests, higher concurrency only lengthens queues. Prefer early filtering/normalization, bounded queues, batching, and resource-aware backpressure.

## 12. Tricky Cases and Design Decisions

| Scenario | Risk | Decision to specify |
| --- | --- | --- |
| Event at exact `10:05:00Z` | Placed in wrong window if bounds are off | Use `[start,end)`, goes to 10:05 window |
| Event behind watermark while window still open | Falsely dropped if checking only `eventTime < W` | Check actual deadline `windowEnd + lateness` |
| Event arriving after window closes | Lost revenue | Quarantine, correction, or approved late policy |
| Two events with same ID and payload | Double-counted on retry | Dedup by ID within appropriate scope |
| Two events with same ID, different payload | Conflicting data silently overwritten | Raise error/quarantine, never pick arbitrarily |
| Order version update | Sums both old and new | Pick winning version; use delta/retraction if needed |
| Partitions advancing at different speeds | Global watermark advances too fast | Combine watermarks per engine, handle idle partitions |
| Device writes skewed timestamp | Event lands in wrong window | Check clock skew, timestamp bounds, trusted time sources |
| Dimension changes | Current-state join distorts history | Temporal/as-of join by event time |
| Window has zero events | No output row in demo | If 0s are required for all regions, generate explicit calendar/reference rows |
| Source temporarily quiet | Streaming window fails to close | Idleness/watermark policy, never treat pauses as EOF |
| Replay after checkpoint failure | Totals double-counted | Durable state/checkpoint and idempotent sink |
| Multi-tenant events | Data leaks across organizations | Dedup/state/window keys and ACLs must include tenant |

### Arithmetic Correctness of Money

With financial data, `double` can yield different totals under parallel merge orders. This exercise uses whole VND and `Math.addExact`; fractional currencies should use `BigDecimal` and explicit rounding rules. In distributed windows, results must be **merge-order independent**, meaning the merge operation needs an identity element and associativity. When overflow or non-associative operations arise, change the numeric representation or algorithm.

### Invalid Data and Security

Schema errors, invalid statuses, or out-of-bounds timestamps must be separated before summing. Never use `null` to silently signal end-of-stream in a custom reader, nor silently filter out unparseable transactions. Quarantine, logs, and traces carrying payloads remain protected assets; enforce tenant-level access control and avoid placing sensitive values into metrics.

## 13. Integration Test Plan

Tests must verify both **accept/reject decisions** and **final outputs**, not just grand monetary totals.

| Scenario | Expected verification |
| --- | --- |
| Empty source | No phantom windows; no crash |
| Event at exact window start | Included in that window |
| Event at exact window end | Routed to the next window |
| Two regions in same window | Two independent state keys |
| Out-of-order event with open window | Added to its proper earlier window |
| Event right at close threshold | Follows the chosen `>=` boundary rule |
| Too-late event | Final report untouched, recorded in late side output |
| Replay with same event ID | Not added a second time |
| Duplicate ID with different payload | Raises data error, never silently dropped |
| `long` overflow | Caught by `Math.addExact` |
| Two partitions at different watermark speeds | Fast partition alone does not close windows |
| Idle partition | Advances watermark per engine policy |
| Restart before/after sink commit | No lost or duplicated data |
| Multiple tenants sharing an event ID | No cross-tenant dedup or aggregation |
| Empty window | Emits no group unless contract specifies zero-filling |

### Property-Based Testing

**Aggregation invariant:** over accepted events within non-overlapping tumbling windows:

\[
\sum_{\text{windows}} \text{count} = \text{acceptedUniqueEvents}
\]

**Monetary invariant:** when each event contributes once with unchanged amount:

\[
\sum_{\text{windows}} \text{amount} =
\sum_{\text{accepted events}} \text{amount}
\]

**Idempotency invariant:** receiving the same `eventId` and payload twice leaves totals unchanged. In engines with bounded dedup TTLs, this holds only **within the TTL/sink deduplication window**, not across all eternity.

**Split–merge invariant:** splitting inputs into non-overlapping partitions with coordinated watermarks/late policies makes per-key sums equal the merge of local results. Note: simply permuting input order and expecting **identical late events** is invalid when watermarks advance based on **arrival order**. Different arrival sequences alter which events are admitted; to test correctness, keep watermark policies fixed and verify accept/reject decisions for each arrival schedule.

## 14. Self-Practice Exercises

**Exercise 1 — Tuning watermarks.** Reduce out-of-order bound from 2 minutes to 1 minute while keeping allowed lateness at 2 minutes and the same event order. Record the watermark after each event, window close times, and the too-late list. Explain how parameter changes alter results.

**Exercise 2 — Boundary checks.** Add events at `10:05:00Z`, `10:04:59Z`, and an event arriving right when the watermark hits the close deadline. Assert each routes to the right window or late branch per contract.

**Exercise 3 — Early results.** Modify `Processor` to emit provisional figures after each accepted event, keyed by `(region,windowStart)` with an increasing `version`. Design an upsert sink retaining one active row per key; show why upserts must never be summed directly like independent transactions.

**Exercise 4 — Post-final corrections.** For the too-late 60 VND payment P-006, design an audited historical adjustment table with approval controls. Show how HN's 10:00 window updates from 180 to 240 VND without double-counting.

**Exercise 5 — Customer-level enrichment.** Add `customerId` and a time-effective `customer_versions` table. Perform an event-time join, testing a segment change between 10:00 and 10:05. Catch join fan-out if two validity intervals overlap.

**Exercise 6 — Multi-tenant / multi-partition.** Add `tenantId`, create two tenants sharing `eventId=P-001`, and partition by `(tenantId,region)`. Confirm tenants never mix, and simulate a lagging partition alongside the engine's watermark aggregation.

**Exercise 7 — Fault injection.** Checkpoint open windows and seen IDs; simulate a crash after sink write but before source acknowledgment. Restart and replay events, verifying final totals and unique keys match the oracle.

**Exercise 8 — Load testing.** Generate 100,000 events with skewed timestamps and 5% duplicates under bounded queues/workers. Measure throughput, p95/p99 queue wait, watermark lag, open windows, late count, dedup state size, and checkpoint time. Never optimize purely for throughput if correctness or DB/API quotas break.

## Key Takeaways

Handling out-of-order events in time windows is far more than `groupBy(timestamp / 5 minutes)`. Pipelines must separate **event time** from **processing time**, explicitly define `[start,end)` windows, watermark progression, admission deadlines, late-event policies, and replay deduplication. Aggregations must reconcile by window and key and persist durable state when running continuously.

In **DATA_PROCESSING**, this exercise connects normalization, filtering, joins, aggregation, Java Collections/Stream API, streaming/distributed execution, and system operations. A sound design **never silently drops or double-counts events**, while controlling memory, backpressure, checkpoints, and explainability when data arrives late or malformed.
