# Overlapping Sliding Windows (Sliding Window)

A payment system needs to display **revenue over the last 10 minutes, updated every 5 minutes**. An event at 10:07 must contribute to both `[10:00,10:10)` and `[10:05,10:15)`. This is not two transactions: **one valid transaction is included in two windows according to the statistical contract**.

That is the nature of an **overlapping sliding window**: the window size is longer than the slide step, so multiple windows span the same point in time. This helps track recent trends smoothly, yet easily causes confusion over **record counts, total amounts, latency, retained state, and reconciliation**.

This lesson belongs to the **Time and Windows** chapter of the **DATA_PROCESSING** module. It covers pipelines performing **normalization, filtering, transformation, grouping, joining, and aggregation** with Java Collections and the Stream API, while detailing constraints of **batch, streaming, and distributed processing**, including event time, watermarks, late data, backpressure, failures, checkpoints, and post-replay correctness.

## 1. Definition: Window Size and Slide Step

A time-based sliding window is typically defined by:

- **Window size `W`:** the duration of a single window, e.g. **10 minutes**.
- **Slide `S`:** the interval between two consecutive window start times, e.g. **5 minutes**.
- **Alignment/anchor:** the alignment grid reference, e.g., minutes divisible by 5 on the UTC timeline.
- **Time domain:** **event time**, ingestion time, or processing time.
- **Boundary convention:** how to decide whether an event falling exactly on a boundary is included.
- **Key dimensions:** e.g. `(tenantId, windowStart)` or `(tenantId, segment, windowStart)`.

This lesson uses **half-open** intervals `[start, end)`: an event at timestamp `t` is accepted if `start <= t < end`. The window **includes** the left boundary and **excludes** the right boundary, removing ambiguity at exact boundary instants.

With `W=10 minutes` and `S=5 minutes`, consecutive windows in Vietnam time are:

| Window ID | Start | End (exclusive) | Width |
| --- | --- | --- | --- |
| A | 09:55 | 10:05 | 10 minutes |
| B | 10:00 | 10:10 | 10 minutes |
| C | 10:05 | 10:15 | 10 minutes |
| D | 10:10 | 10:20 | 10 minutes |

```text
Timeline:         09:55    10:00    10:05    10:10    10:15    10:20
                  |--------|--------|--------|--------|--------|
Window A:         [-----------------)
Window B:                  [-----------------)
Window C:                           [-----------------)
Window D:                                    [-----------------)
                                    ^
                         E at 10:07 is in B and C
```

**Two adjacent windows overlap by 5 minutes.** This differs from a **tumbling window** (non-overlapping windows) where `W=S`:

| Condition | Typical behavior |
| --- | --- |
| `W > S` | Overlapping windows; one event can belong to multiple windows |
| `W = S` | Contiguous non-overlapping windows (*tumbling*) |
| `W < S` | Time gaps belong to no window if starts step by `S` |

A system may also use **count-based sliding windows** instead of time-based ones, such as "last 100 records, updated every 20 records"; that is a different contract. In this lesson, **sliding windows are by event time**.

### 1.1. Overlapping Does Not Mean Duplicate Delivery

Logical event `(T1, E4)` at 10:07:

```text
E4 -> window B: contributes 1 transaction, 50 VND
E4 -> window C: contributes 1 transaction, 50 VND
```

These are **two valid contributions** to **two window metrics**. Conversely, a redelivery of **the same `eventId=E4`** must not increment B and C a second time.

Therefore, distinguish:

1. **Logical event:** a unique business event with a stable identifier key.
2. **Delivery:** one attempt delivering the event to a worker, which can be retried.
3. **Window membership:** the windows containing a single logical event's event time.
4. **Contribution:** one addition to a `(windowKey, logicalEvent)` pair per contract.

If the event set is `E` and the set of windows containing event `e` is `M(e)`, the total number of window contributions is **`sum(|M(e)|)`**, not necessarily the number of unique events.

## 2. How to Determine Which Windows an Event Belongs To

To be precise, let width be `W`, step be `S`, and starts lie on a grid:

```text
windowStart(k) = anchor + k * S
window(k)      = [windowStart(k), windowStart(k) + W)

event t belongs to window(k)
     when windowStart(k) <= t < windowStart(k) + W
```

With an anchor at a UTC instant divisible by 5 minutes, `W=10 minutes`, `S=5 minutes`:

| Event time (Vietnam time) | Containing windows |
| --- | --- |
| 10:02:00 | A `[09:55,10:05)` and B `[10:00,10:10)` |
| 10:04:59 | A and B |
| **10:05:00** | **B and C**, **not** A because A ends at 10:05 |
| 10:07:00 | B and C |
| 10:09:59 | B and C |
| **10:10:00** | **C and D**, **not** B |
| 10:14:59 | C and D |

### 2.1. Formula to Find Windows from Event Time

Given timestamp `t` and slide `S`, the largest start not exceeding `t` is found via **floor division on the grid**:

```text
latestStart = anchor + floor((t - anchor) / S) * S
```

Then walk backward:

```text
start = latestStart
while t < start + W:
    emit window [start, start+W)
    start = start - S
```

This is a **membership determination algorithm**, not a rule that slides one window forward whenever data arrives. Even if events arrive out of time order, generating windows from grid-aligned starts remains consistent.

**Do not use `round-to-nearest` for starts.** For an event at 10:04:59, "rounding the timestamp up to 10:05" loses its contribution to window A if code computes windows from the rounded time. Generate window keys directly from the original `Instant` and the half-open condition.

### 2.2. How Many Windows Can One Event Belong To?

With `W=10 minutes`, `S=5 minutes`, and evenly spaced starts, every instant belongs to **exactly 2 windows**:

```text
membershipPerEvent = W / S = 10 / 5 = 2
```

However, **do not generalize this division to every ratio**. With `W=7 minutes`, `S=5 minutes`:

- An event at **10:06** belongs to `[10:00,10:07)` and `[10:05,10:12)`: **2 windows**.
- An event at **10:08** belongs only to `[10:05,10:12)`: **1 window**.

For periodic time windows with `W>S>0`, the number of windows containing an instant never exceeds **`ceil(W/S)`**; at different positions it can be smaller. If `W` is an integer multiple of `S`, every instant (including exact boundaries under half-open semantics) belongs to the same number of windows, `W/S`.

**Resource consequence:** computational contributions and open window/group counts grow when `S` shrinks or `W` grows. A 60-minute window sliding every 1 minute makes **each event contribute to up to 60 windows**. Budget CPU, network, state, and sink update volume before choosing sizes.

## 3. Grouping Keys Must Include the Window

Aggregation is not just by `tenantId`. In sliding windows, the same tenant has **multiple concurrent groups**:

```text
WindowKey = (windowStart, tenantId)
Metric    = (count, sumAmountVnd)
```

For revenue by segment:

```text
WindowKey = (windowStart, tenantId, segment)
```

The `windowStart` key must use the exact same anchor, slide, and timezone/time convention across all workers. If one worker uses a 5-minute grid while another slides from "job startup time," they produce **unmergeable** groups despite identical 10/5-minute parameters.

A helpful convention:

```text
windowId = (metricVersion, windowStartInstant, windowSize, slide, tenantId)
windowEndInstant = windowStartInstant + windowSize
```

You can store `windowEnd` for query convenience, but validate that it matches `start+size`. Whenever width or slide changes, **version the metric**; never reuse the same output key across different configurations.

### 3.1. UTC, Timezones, and Window Alignment

`Instant` describes an absolute point in time. `2026-11-29T03:07:00Z` and `2026-11-29T10:07:00+07:00` are the exact same instant and must enter the exact same set of windows.

In the example, windows are **true minutes on the Instant axis**, anchored at the UTC epoch. When displaying, convert start/end to `Asia/Ho_Chi_Minh`; since Vietnam has a +07:00 offset at that date, 5-minute boundaries still fall on minutes 00, 05, 10, ...

If **local calendar-day windows** are required, never mechanically substitute "one day = 24 hours" across all timezones: some regions observe DST where days can be 23 or 25 hours long. Distinguish:

- **Duration:** real elapsed time on `Instant`.
- **Calendar period:** days/weeks/months per `ZoneId` and calendar rules.

This document uses fixed 10-minute `Duration` windows; do not apply epoch-millisecond arithmetic directly to simulate all business day/month calendars.

## 4. Hand-Calculated Example: Revenue with Overlapping Windows

Assume normalization, deduplication, and `PAID` filtering are complete. Eight transactions are included:

| ID | Tenant | Event time 29/11/2026 (Vietnam time) | Amount VND |
| --- | --- | --- | ---: |
| E1 | T1 | 10:02:00 | 100 |
| E2 | T1 | 10:04:59 | 200 |
| E3 | T1 | **10:05:00** | 300 |
| E4 | T1 | 10:07:00 | 50 |
| E5 | T1 | 10:09:59 | 100 |
| E6 | T1 | **10:10:00** | 400 |
| E7 | T2 | 10:07:30 | 80 |
| E10 | T1 | 10:14:59 | 75 |

Total of the **8 logical events**:

```text
T1: 100 + 200 + 300 + 50 + 100 + 400 + 75 = 1225 VND
T2: 80 VND
Valid PAID source total = 1305 VND
```

Each event belongs to **exactly 2 windows**, yielding **16 contributions**. Grouping by `(windowStart,tenantId)`:

| Window (Vietnam time) | Tenant | Contributing events | Count | Sum VND |
| --- | --- | --- | ---: | ---: |
| `[09:55,10:05)` | T1 | E1, E2 | 2 | 300 |
| `[10:00,10:10)` | T1 | E1, E2, E3, E4, E5 | 5 | 750 |
| `[10:00,10:10)` | T2 | E7 | 1 | 80 |
| `[10:05,10:15)` | T1 | E3, E4, E5, E6, E10 | 5 | 925 |
| `[10:05,10:15)` | T2 | E7 | 1 | 80 |
| `[10:10,10:20)` | T1 | E6, E10 | 2 | 475 |
| **Sum of result cells** | | | **16** | **2,610** |

**2,610 VND is not 2,610 VND of actual revenue.** It is the **sum of all window values**, where each transaction is represented twice due to overlapping windows. If a dashboard asks for "source revenue for 10:00–10:15," use a **filter on the original time range** or a separately defined aggregation; never naively sum all sliding-window cells.

### 4.1. Correct Reconciliation for the Example

```text
includedUnique = 8
sumIncludedAmount = 1305 VND
windowMembershipCount = 16 = 8 × 2
sum(window.count) = 16
sum(window.sum) = 2610 VND = 1305 × 2
```

These factor-of-2 equalities hold only because **`W=10`, `S=5`**, the anchor is uniform, all events lie inside the generated window span, and **every event has exactly 2 memberships**. For non-integer `W/S`, session sliding windows, or clipped edge windows, compute the **actual membership count** per event.

## 5. Java 17: Assigning Membership and Sliding-Window Aggregation

The self-contained example below simulates a **finite batch of 12 deliveries**:

1. Parse offset timestamps to `Instant`, non-negative integer VND amounts, statuses, and `(tenantId,eventId)` keys.
2. Use `LinkedHashMap` for deduplication: same ID/normalized content is `DUPLICATE`; same ID/different content is `REJECTED`.
3. Filter `PAID`, keeping valid `CANCELLED` in an `EXCLUDED` branch.
4. Use `windowsFor` to determine the **two windows** containing each event time at `W=10 minutes`, `S=5 minutes`.
5. Use `flatMap` to expand **valid memberships** and `Collectors.groupingBy` to compute `count/sum` per `WindowKey`.
6. Reconcile: 12 deliveries, 9 unique valid events, 8 `PAID`, 16 contributions, 6 groups, source sum 1,305 VND, and grouped sum 2,610 VND.

This is an illustrative example on a finite **in-RAM** set — **not** a streaming engine or broker-level exactly-once guarantee. Requirements for checkpoints, lateness, state backends, and durable retries are analyzed in later sections.

### 5.1. Complete Program

Save as `OverlappingSlidingWindowDemo.java` when practicing with Java 17:

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class OverlappingSlidingWindowDemo {
    static final Duration SIZE = Duration.ofMinutes(10);
    static final Duration SLIDE = Duration.ofMinutes(5);
    static final ZoneId REPORT_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record Raw(String sourceRef, String tenantId, String eventId,
               String status, String amountVnd, String eventTime) {}

    record EventKey(String tenantId, String eventId) {}

    record Event(EventKey key, String status,
                 BigDecimal amountVnd, Instant eventTime) {}

    record WindowKey(Instant start, String tenantId)
            implements Comparable<WindowKey> {
        @Override
        public int compareTo(WindowKey other) {
            int byStart = start.compareTo(other.start);
            return byStart != 0
                ? byStart : tenantId.compareTo(other.tenantId);
        }
    }

    record Contribution(WindowKey window, EventKey eventKey,
                        BigDecimal amountVnd) {}

    record Audit(String sourceRef, String decision, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }

    static final class Stats {
        long count;
        BigDecimal sum = BigDecimal.ZERO;

        void add(Contribution contribution) {
            count++;
            sum = sum.add(contribution.amountVnd());
        }

        Stats merge(Stats other) {
            count += other.count;
            sum = sum.add(other.sum);
            return this;
        }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        // Illustrative contract: non-negative integer VND.
        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, id), status, amount, time
        );
    }

    // Windows over Instant, anchored at UTC epoch, half-open [start,end).
    // Demo uses fixed millisecond Duration.
    static List<WindowKey> windowsFor(
            Instant eventTime, String tenantId) {
        long stepMs = SLIDE.toMillis();
        if (stepMs <= 0 || SIZE.toMillis() <= 0) {
            throw new IllegalStateException("INVALID_WINDOW_CONFIGURATION");
        }

        // floorDiv is important for timestamps before Unix epoch.
        long latestStartMs =
            Math.floorDiv(eventTime.toEpochMilli(), stepMs) * stepMs;

        List<WindowKey> result = new ArrayList<>();
        for (long startMs = latestStartMs;
             ; startMs -= stepMs) {
            Instant start = Instant.ofEpochMilli(startMs);
            Instant end = start.plus(SIZE);

            if (!eventTime.isBefore(end)) {
                break; // Right boundary is exclusive.
            }
            // Because startMs <= eventTime, left boundary is inclusive.
            result.add(new WindowKey(start, tenantId));
        }
        return result;
    }

    static BigDecimal sumAmounts(List<Event> events) {
        return events.stream()
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static BigDecimal sumGroups(Map<WindowKey, Stats> groups) {
        return groups.values().stream()
            .map(s -> s.sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static long countGroups(Map<WindowKey, Stats> groups) {
        return groups.values().stream()
            .mapToLong(s -> s.count).sum();
    }

    static void expectGroup(
            Map<WindowKey, Stats> groups,
            String startUtc, String tenant,
            long expectedCount, String expectedSum) {
        WindowKey key = new WindowKey(
            Instant.parse(startUtc), tenant);
        Stats value = groups.get(key);
        if (value == null
                || value.count != expectedCount
                || value.sum.compareTo(
                    new BigDecimal(expectedSum)) != 0) {
            throw new IllegalStateException(
                "WRONG_WINDOW_GROUP: " + key);
        }
    }

    public static void main(String[] args) {
        List<Raw> received = List.of(
            new Raw("events#1", "T1", "E1", "PAID", "100",
                "2026-11-29T03:02:00Z"),
            new Raw("events#2", "T1", "E2", "PAID", "200",
                "2026-11-29T03:04:59Z"),
            new Raw("events#3", "T1", "E3", "PAID", "300",
                "2026-11-29T03:05:00Z"),
            new Raw("events#4", "T1", "E4", "PAID", "50",
                "2026-11-29T03:07:00Z"),
            new Raw("events#5", "T1", "E5", "PAID", "100",
                "2026-11-29T03:09:59Z"),
            new Raw("events#6", "T1", "E6", "PAID", "400",
                "2026-11-29T03:10:00Z"),
            new Raw("events#7", "T2", "E7", "PAID", "80",
                "2026-11-29T03:07:30Z"),
            new Raw("events#8", "T1", "E8", "CANCELLED", "900",
                "2026-11-29T03:07:30Z"),
            new Raw("events#9", "T1", "E9", "PAID", "-5",
                "2026-11-29T03:11:00Z"),
            new Raw("events#10", "T1", "E10", "PAID", "75",
                "2026-11-29T03:14:59Z"),
            // Same E4, same Instant, different offset representation.
            new Raw("events#11", "T1", "E4", " paid ", "50",
                "2026-11-29T10:07:00+07:00"),
            // Same event key E1 but conflicting amount.
            new Raw("events#12", "T1", "E1", "PAID", "777",
                "2026-11-29T03:02:00Z")
        );

        Map<EventKey, Event> uniqueByKey = new LinkedHashMap<>();
        List<Audit> audit = new ArrayList<>();
        for (Raw raw : received) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem ex) {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED", ex.getMessage()));
                continue;
            }

            Event previous = uniqueByKey.putIfAbsent(
                event.key(), event);
            if (previous == null) {
                audit.add(new Audit(
                    raw.sourceRef(), "ACCEPTED", "VALID_UNIQUE"));
            } else if (previous.equals(event)) {
                audit.add(new Audit(
                    raw.sourceRef(), "DUPLICATE", "SAME_EVENT"));
            } else {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED",
                    "CONFLICTING_EVENT_ID"));
            }
        }

        List<Event> included = uniqueByKey.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();

        List<Contribution> memberships = included.stream()
            .flatMap(e -> windowsFor(
                e.eventTime(), e.key().tenantId()
            ).stream().map(window ->
                new Contribution(
                    window, e.key(), e.amountVnd())))
            .toList();

        Map<WindowKey, Stats> groups = memberships.stream()
            .collect(Collectors.groupingBy(
                Contribution::window,
                TreeMap::new,
                Collector.of(Stats::new, Stats::add, Stats::merge)
            ));

        long accepted = audit.stream()
            .filter(a -> a.decision().equals("ACCEPTED")).count();
        long duplicate = audit.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = audit.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();
        long excluded = uniqueByKey.size() - included.size();

        BigDecimal sourceSum = sumAmounts(included);
        BigDecimal membershipSum = memberships.stream()
            .map(Contribution::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (received.size() != audit.size()
                || received.size() != accepted + duplicate + rejected
                || accepted != uniqueByKey.size()
                || accepted != included.size() + excluded
                || received.size() != 12 || accepted != 9
                || duplicate != 1 || rejected != 2
                || included.size() != 8 || excluded != 1
                || sourceSum.compareTo(new BigDecimal("1305")) != 0
                || memberships.size() != 16
                || groups.size() != 6
                || countGroups(groups) != memberships.size()
                || sumGroups(groups).compareTo(membershipSum) != 0
                || membershipSum.compareTo(
                    sourceSum.multiply(BigDecimal.valueOf(2))) != 0) {
            throw new IllegalStateException(
                "SLIDING_WINDOW_RECONCILIATION_FAILED");
        }

        // Golden dataset: verify every key exactly, not just total.
        expectGroup(groups,
            "2026-11-29T02:55:00Z", "T1", 2, "300");
        expectGroup(groups,
            "2026-11-29T03:00:00Z", "T1", 5, "750");
        expectGroup(groups,
            "2026-11-29T03:00:00Z", "T2", 1, "80");
        expectGroup(groups,
            "2026-11-29T03:05:00Z", "T1", 5, "925");
        expectGroup(groups,
            "2026-11-29T03:05:00Z", "T2", 1, "80");
        expectGroup(groups,
            "2026-11-29T03:10:00Z", "T1", 2, "475");

        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d sourceSum=%s%n",
            received.size(), accepted, duplicate, rejected,
            included.size(), excluded, sourceSum.toPlainString());

        groups.forEach((key, value) -> {
            ZonedDateTime local = key.start().atZone(REPORT_ZONE);
            System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                local.toLocalDate(), local.toLocalTime(),
                key.tenantId(), value.count,
                value.sum.toPlainString());
        });

        System.out.printf(
            "memberships=%d groupedCount=%d groupedSum=%s groups=%d%n",
            memberships.size(), countGroups(groups),
            sumGroups(groups).toPlainString(), groups.size());
        System.out.println("RECONCILIATION=PASS");
    }
}
```

Compile and run when practicing Java 17:

```text
javac OverlappingSlidingWindowDemo.java
java OverlappingSlidingWindowDemo
```

**Expected output** (windows printed in Vietnam time, `TreeMap` sorted by start then tenant):

```text
received=12 accepted=9 duplicate=1 rejected=2 included=8 excluded=1 sourceSum=1305
2026-11-29 | 09:55 | T1 | count=2 sum=300 VND
2026-11-29 | 10:00 | T1 | count=5 sum=750 VND
2026-11-29 | 10:00 | T2 | count=1 sum=80 VND
2026-11-29 | 10:05 | T1 | count=5 sum=925 VND
2026-11-29 | 10:05 | T2 | count=1 sum=80 VND
2026-11-29 | 10:10 | T1 | count=2 sum=475 VND
memberships=16 groupedCount=16 groupedSum=2610 groups=6
RECONCILIATION=PASS
```

**Explanation of results:**

- Both deliveries of `T1/E4` share the same key, amount, and normalized `Instant`: **DUPLICATE**, creating no extra memberships.
- `T1/E1` is resent with amount `777` instead of `100`: **REJECTED/CONFLICTING_EVENT_ID**, does not silently overwrite the prior event.
- `T1/E9` has a negative amount, violating the non-negative VND contract: **REJECTED/INVALID_AMOUNT**.
- `T1/E8` has status `CANCELLED`: valid and counted in `accepted`, but excluded from revenue windows.
- `E3` and `E6` at **exact boundaries 10:05, 10:10**: belong to the window starting at the new boundary and preceding unclosed windows, but not to the window closing at that exact instant.
- Two T1 records at 10:02 and 10:04:59 appear in the window starting at **09:55**, even though the input table begins at 10:02. That is characteristic of windows starting before the first event in the source.

### 5.2. Why Are `flatMap` and `groupingBy` Suitable?

`windowsFor` emits **multiple keys** per event; `flatMap` turns `Stream<Event>` into `Stream<Contribution>`. Then `groupingBy` collects all contributions sharing a `WindowKey`, while `Collector.of` updates `count/sum` with `BigDecimal`:

```java
var byWindow = included.stream()
    .flatMap(event -> windowsFor(
        event.eventTime(), event.key().tenantId()
    ).stream().map(window ->
        new Contribution(window, event.key(), event.amountVnd())))
    .collect(Collectors.groupingBy(
        Contribution::window,
        TreeMap::new,
        Collector.of(Stats::new, Stats::add, Stats::merge)
    ));
```

`Stats.merge` enables combining parts of the same group (e.g., across batch splits), yet **does not solve** redelivered events or double-written partials. Deduplication and commit must happen at the proper layer before contributions take effect.

### 5.3. Clear Limitations of the Example

`windowsFor` uses a **millisecond** epoch axis and fixed `Duration` with `W=10 minutes`, `S=5 minutes`. The code checks membership via `Instant.isBefore(end)`, but directly suits only non-overflowing duration configs and timestamps within `Instant.toEpochMilli()` range; applications handling nanoseconds, calendar days/months, or extreme dates need a matching window function, boundary checks, and arithmetic guards.

The source `List`, `List<Contribution>`, and `TreeMap` all live in RAM; memory scales with **retained events/memberships/groups**, not bounded streaming. Production requires incremental processing, a state backend, key partitioning, active window limits, and watermarks instead of collecting an unbounded stream and waiting for completion.

The example code also lacks durable **transactions, checkpoints, sinks, and quarantine**. `RECONCILIATION=PASS` proves logic on the demo set, **not** exactly-once guarantees across crashes/restarts.

## 6. Streaming: State of Multiple Open Windows

In batch, you can materialize all `Contribution`s and call `groupingBy`. In streaming, the source may have no end; hence **stateful window aggregation** is required:

```mermaid
flowchart TD
    A["Log source / event stream"] --> B["Validate, normalize, deduplicate"]
    B --> C["Determine event time, grouping attributes"]
    C --> D["Generate memberships for sliding windows"]
    D --> E["State by (windowStart, tenant, ...)"]
    E --> F["Timers / triggers by watermark"]
    F --> G["Versioned upsert output"]
    E <--> H["Checkpoint / durable state backend"]
    B --> I["Quarantine with sourceRef"]
    D --> J["Late-event policy / backfill"]
```

Each valid logical event is applied to the `WindowKey`s containing `eventTime`. For each key, the worker keeps `count`, `sum`, and other required statistics. At reporting milestones, the engine emits a **group snapshot** or **change log** per contract.

### 6.1. Simultaneously Open Windows and State Size

With 10-minute width and 5-minute slide, **two windows typically span the current time**; factoring in allowed lateness, already-ended windows may still retain state for late updates. Thus, the number of **windows stored in the backend** can exceed two.

With 100,000 tenant/segment keys and 6 concurrent window start versions retained, up to **600,000 state entries** could theoretically exist. Actual usage depends on active keys and backend policies. Keying by `(customerId, windowStart)` can yield far higher cardinality than grouping by segment.

Two limits must be controlled:

1. **Windows/memberships generated per event:** depends on `W/S`, and unusual configs can create very high fan-out.
2. **Window keys residing in the backend:** depends on group cardinality, open window count, retention, lateness, and state cleanup rate.

Never just add more heap when keys grow: use a **spill-capable state backend, contracted TTL, partitioning, bounded queues**, and monitor state bytes.

### 6.2. Event Time vs. Processing Time

Suppose E4 occurred at **10:07**, yet the source or worker stalled and processed it at **10:18**. If the metric is defined by **event time**, E4 still belongs to B and C:

```text
E4.eventTime      = 10:07
E4.processingTime = 10:18

Correct membership:
  B [10:00,10:10)
  C [10:05,10:15)
```

**Do not** move E4 into `[10:10,10:20)` or `[10:15,10:25)` just because it was processed at 10:18. Computing by **processing time** may be valid for a different operational metric, yet that is a **different metric definition**, not a fix for event-time data lag.

### 6.3. Early Triggers, Provisional Results, and Final Results

An engine may support:

- **Early trigger:** emits provisional figures before the window is considered complete, updating dashboards faster.
- **On-time trigger:** emits when the watermark crosses window end per engine semantics.
- **Late trigger:** updates figures when a late event still falls within the allowed range.
- **Finalization/cleanup:** marks finalized and purges state per watermark, allowed lateness, and system rules.

Do not assume every engine emits all three result kinds automatically. APIs, trigger semantics, whether snapshots or deltas are emitted, and cleanup timing **depend on the platform**; configure and verify specifically.

## 7. Watermarks and Late Events in Overlapping Windows

A **watermark** is an event-time progress signal under an assumption about ordering and data latency. It helps the system decide when to fire timers and clean up state. A watermark **is not an absolute promise that no older events remain**.

For example, consider the two windows of E4 at 10:07:

| Window | End | When is E4 still meaningful? |
| --- | --- | --- |
| B `[10:00,10:10)` | 10:10 | E4 belongs to B even if arriving at 10:12; whether it is processed depends on retention/lateness |
| C `[10:05,10:15)` | 10:15 | E4 belongs to C; C may still be open when B has already finalized |

**An event can be accepted into window C while already overdue for window B**, depending on arrival time, watermark, and per-window lateness configuration. Do not treat "late or not" as a single permanent boolean on an event without considering the **target window**.

### 7.1. State Cleanup Deadlines Must Be Explicitly Defined

Suppose allowed lateness is **5 minutes**:

```text
B: [10:00, 10:10)
windowEnd = 10:10
allowedLateness = 5 minutes
cleanup threshold (conceptual) ≈ 10:15 in event time

C: [10:05, 10:15)
windowEnd = 10:15
cleanup threshold (conceptual) ≈ 10:20
```

These milestones **illustrate policy**; actual firing conditions (e.g., watermark `>` vs `>=`, timer timestamps, how allowed lateness is computed) depend on the engine. Avoid implementing against wall-clock time: processing time reaching 10:20 does not prove the watermark has passed 10:20.

If E4 arrives past B's deadline yet within C's deadline, choices must be defined:

1. Drop the contribution to B per late policy, **record audit/metrics**, and still apply E4 to C if valid.
2. Maintain a **late-event side output** for batch compensation of already-closed window B.
3. Retain state longer or change policy if the business requires long-term accuracy.

If the metric is fully reconciled revenue, dropping E4 from B requires a **correction/compensation mechanism**; you cannot promise "all transactions included" while silently dropping late events from one window.

### 7.2. Multi-Partition Watermarks

In distributed processing, a fast partition may have watermark 10:25 while a slow partition is still at 10:08. As long as the system still receives events from the slow partition, it cannot assume all windows ending at 10:10 are complete based solely on the fast partition.

Engines typically have watermark-coordination rules across inputs and may support **idle partition** detection. Coordination and idle timeouts must be verified, since prematurely marking a slow partition idle can finalize windows before valid data arrives.

## 8. Updating and Retracting Contributions on Corrections

The Java example in Section 5 uses **append-only logical events**. In practice, events can carry **revisions**, orders can be refunded, or timestamps can be corrected. Storing only `sum/count` is then insufficient without knowing **which old contribution to retract**.

Suppose `E4` was a T1 transaction at **10:07** for **50 VND**. Later a valid modification arrives:

### 8.1. Changing Amount Without Changing Timestamp

```text
old(E4): time=10:07, amount=50, memberships={B,C}
new(E4): time=10:07, amount=70, memberships={B,C}

B.sum: -50 + 70 = +20
C.sum: -50 + 70 = +20
B.count, C.count: unchanged
```

Logical event revenue increases by **20 VND**, yet **the sum across all window cells** increases by **40 VND** because E4 sits in two windows. That is correct under overlapping metrics, not a duplication bug.

### 8.2. Changing Event Time Alters the Window Set

If E4 shifts from **10:07** to **10:16**, memberships change:

```text
old = { B [10:00,10:10), C [10:05,10:15) }
new = { D [10:10,10:20), E [10:15,10:25) }

Retract E4 from B and C.
Add E4 to D and E.
```

Merely adding E4 to D/E without retracting B/C counts revenue **four times across windows**. Updating `eventTime` inside state without changing group keys is also wrong.

An incremental design supporting edits looks like:

```text
entityKey = (tenantId, orderId)
oldState  = latestKnownState(entityKey)
newState  = validateRevision(change)

for (window in memberships(oldState)):
    retract old contribution from window

for (window in memberships(newState)):
    apply new contribution to window

persist latestState + updatedWindows + sourceProgress atomically
or use an equivalent idempotent/transactional protocol
```

**Apply each correction exactly once.** Arbitrate revisions (new, stale, duplicate, or conflicting) before mutating state. If B has already been purged under the lateness policy, retracting from B may require **batch backfill** or another correction mechanism rather than assuming state is still in RAM.

### 8.3. Which Statistics Retract Easily?

| Metric | Adding a contribution | Retracting a contribution |
| --- | --- | --- |
| `count` | `+1` | `-1` if contribution existed |
| `sum` | Add amount | Subtract exact old value |
| `average` | Recompute from `(sum,count)` | Recompute from `(sum,count)` |
| `min/max` | Compare against extreme | If retracting the extreme, need multiset/other state or recompute |
| Exact `countDistinct` | Add key to set | Need frequency counts to know if key still exists |
| `median/percentile` | Insert into summary structure | Need deletion-supporting structure or rebuild; approximations require contracts |

When sliding-window fan-out is high, one correction can touch many window keys. Measure `correctionWindowUpdates`, I/O cost, and latency—not just new-event throughput.

## 9. Optimizing Sliding Windows with Non-Overlapping Panes

Directly generating `ceil(W/S)` memberships per event can consume excessive CPU and network when `W/S` is large. One optimization is **pane-based aggregation**: divide time into small **non-overlapping** segments, compute partial aggregates per pane, and merge panes into the target windows.

With `W=10 minutes`, `S=5 minutes`:

```text
Pane P0: [09:55,10:00)
Pane P1: [10:00,10:05)
Pane P2: [10:05,10:10)
Pane P3: [10:10,10:15)
Pane P4: [10:15,10:20)

Window A [09:55,10:05) = P0 + P1
Window B [10:00,10:10) = P1 + P2
Window C [10:05,10:15) = P2 + P3
Window D [10:10,10:20) = P3 + P4
```

An event at 10:07 is added **once to pane P2**. When emitting window B or C, the engine merges the relevant panes. For `count/sum`, merging is trivial; for `average`, merge `(sum,count)` before dividing.

**Important limitations:**

- Simply summing **per-pane distinct counts** is wrong if the same customer appears in multiple panes; you must union customer sets or use an appropriate mergeable sketch.
- For `min/max`, pane extremes can merge under **append-only** data. When a correction deletes a record that was a min/max, the pane needs underlying state to recompute the extreme.
- A late event alters a pane shared by **multiple windows**: all affected windows must update/re-emit per output semantics.
- Choose pane size based on alignment of window size and slide (for durations in consistent units, `gcd(W,S)` can work), but do not blindly apply duration arithmetic to **calendar months or DST** windows.
- Old panes have their own lifecycle/retention; do not "compute once and delete immediately" while trailing windows still need them.

Panes are an **execution optimization** that does not change window definitions. Results after pane merging must reconcile against direct membership assignment on a golden dataset.

## 10. Batch and Streaming: Implementations Differ

### 10.1. Finite Batch

In batch:

1. Pin file/snapshot/offset scope, parser, and rule versions.
2. Normalize, deduplicate, check dimension joins, and filter for the metric.
3. Assign sliding windows per event and aggregate by key.
4. Reconcile **membership count**, **per-window count/sum**, and business outputs.
5. Write final result table to the sink by `(metricVersion, windowStart, groupDimensions)`.

With millions of events and large `W/S`, `flatMap(...).collect(groupingBy(...))` in a single JVM can exceed RAM. Replace with:

- Reading chunks, producing versioned partial aggregates, and merging;
- External sort by `(windowKey,eventKey)` or sorting/grouping in storage;
- Partitioned aggregation publishing outputs only after all required partials commit;
- Pane-based aggregation or a spill-capable engine.

If a batch covers only events in `[10:00,10:15)` while computing a window starting at 09:55, determine **whether pre-10:00 data is in scope to complete that window**. Do not publish window A as complete if the batch truncated the real source at 09:55–10:00.

### 10.2. Continuous Streaming

In streaming:

- Maintain keyed/window state and deduplication metadata sufficient for replays.
- Accept out-of-order events, computing memberships by **eventTime**, not poll/ingress time.
- Emit windows with statuses such as `PRELIMINARY`, `ON_TIME`, `FINAL`, or `CORRECTED` per contract.
- Use watermarks/lateness to drive triggers and retention; provide handling for late events past cleanup.
- Upsert snapshots or emit unambiguous deltas; downstream must not sum snapshot versions as new events.
- Coordinate checkpoints and sink commits to reprocess without duplication.

An unbounded stream cannot `collect` all groups before finishing like batch. Even with finite windows, retained open windows/keys and pending data require **resource bounds**.

### 10.3. State May Already Exist from Prior Batches

A micro-batch from 10:05 to 10:10 updates windows starting at 10:00 and 10:05. Aggregating that micro-batch alone and overwriting both windows without merging prior-batch state erases the 10:00–10:05 events that also belong to window B.

**Micro-batch boundaries are not window boundaries.** State must be merged by **business window key**, and emissions must specify whether they are **partial, delta, or complete snapshots**.

## 11. Distributed Processing, Checkpoints, and Backpressure

### 11.1. Key Partitioning

If the source is partitioned by `eventId`, two events for the same `(windowStart,tenantId)` can land on different workers. The engine must **shuffle by WindowKey** or use mergeable partials/panes to combine all valid contributions.

```mermaid
flowchart LR
    A["Partition 0: E1, E4"] --> B["Membership / pane partial"]
    C["Partition 1: E2, E7"] --> D["Membership / pane partial"]
    B --> E["Shuffle by WindowKey"]
    D --> E
    E --> F["Merge count/sum"]
    F --> G["Upsert window result + version"]
```

If tenant T1 accounts for 80% of events, T1's windows can become a **hot key** bottlenecking one partition. For `sum/count`, **partial aggregation or technical salting** followed by merging back to the business key can help. For `countDistinct`, do not simply add distinct counts across shards.

### 11.2. Checkpoints and Replay

Failure scenario:

```text
1. E4 is added to B and C.
2. Worker writes B's result to the sink.
3. Worker crashes before writing C and before committing offsets.
4. Source redelivers E4.
```

Without preserving **all of E4's memberships** alongside source progress, the pipeline can count E4 twice in B and once in C, or vice versa. In-RAM deduplication alone does not survive restarts.

Combine:

- **Consistent checkpoints** across source/offsets, window state, and dedup.
- **Idempotent/transactional sinks** or versioned output-key writes.
- **Retry and correction rules** so replays do not inflate totals while valid edits are still applied.
- **Snapshot/reference rebuilds** for reconciliation if checkpoints or outputs diverge.

Do not claim end-to-end exactly-once simply because code calls `groupingBy` or the broker supports offset commits: final guarantees depend on **source–state–sink** coordination.

### 11.3. Backpressure and Memory

With `W=60 minutes`, `S=1 minute`, each event generates **60 contributions**. At 10,000 incoming events/sec, naive direct membership assignment generates **600,000 window updates/sec**, before accounting for joins, dedup, serialization, and sink I/O.

Mitigations:

| Bottleneck | Symptoms | Mitigation |
| --- | --- | --- |
| Too many memberships | CPU, allocations, shuffle grow with `W/S` | Pane aggregation, combined partials |
| Many active keys/windows | State bytes, checkpoint time grow | Spill-capable state store, policy-aligned retention |
| Single-tenant hot key | One partition lags heavily | Partial/salting and clean merge |
| Slow sink | Queue/backlog and in-flight counts grow | Bounded queues, backpressure, batch upserts |
| Windows close late due to watermark | Old state not evicted | Check lag, idle partitions, allowed lateness |
| Frequent late corrections | Many retractions and output versions | Design update policy, backfill/reconcile |

**Do not drop financial events just to shed load** unless the contract explicitly permits a lossy metric and discloses completeness. If backpressure pushes backlog into the broker, monitor broker retention and catch-up capacity.

## 12. Reconciling Data When Events Are Intentionally Counted Multiple Times

Sliding windows clearly demonstrate **output totals exceeding source totals** while the algorithm remains exact. Verification must account for **membership count**, rather than mechanically applying tumbling-window invariants.

### 12.1. Two Layers of Invariants

**Logical events layer** (as in the Java example):

```text
received = acceptedUnique + duplicateDelivery + rejected
acceptedUnique = includedByRule + excludedByRule

12 = 9 + 1 + 2
 9 = 8 + 1
```

**Window contributions layer**:

```text
contributionCount
    = sum(over included events e: membershipCount(e))

sum(window.count) = contributionCount
sum(window.sum)
    = sum(over included events e: e.amount × membershipCount(e))

10/5 example:
contributionCount = 8 × 2 = 16
sum(window.sum) = 1305 × 2 = 2610 VND
```

When examining a subset of emitted windows, or when lateness policy drops some contributions, actual counted memberships differ from theoretical ones. Reconcile at **the same cutoff and window state**, with traces of dropped/quarantined/compensated contributions.

### 12.2. Per-Key and Version Reconciliation

Two sums of `2610` can still match if one window overcounted by 100 and another undercounted by 100. Therefore:

1. Compare the **union of window keys** between incremental output and full recomputation.
2. Compare `count`, `sum`, publication status (`PRELIMINARY/FINAL`), `outputVersion`, and source snapshot.
3. For corrections, compare **latest logical state** or finalized changelogs, not just latest ingested counts.
4. Check join cardinality and identity to avoid accidental multiplication **beyond** overlap membership.
5. When using panes, compare **pane partials + merges** against direct membership assignment on a golden dataset.

### 12.3. Useful Operational Metrics

| Metric | Verification question |
| --- | --- |
| `accepted_unique`, `duplicate_delivery`, `rejected_by_reason` | Are input records fully classified? |
| `window_memberships_emitted` | Is the expected number of memberships generated per config? |
| `active_window_keys`, `window_state_bytes` | How much does state grow by cardinality/retention? |
| `watermark_lag`, `late_event_count` | Are many events late or failing to finalize windows? |
| `late_by_window_count` | Was an event accepted in one window yet overdue in another? |
| `window_upsert_count`, `retraction_count` | Are outputs revised frequently? |
| `checkpoint_duration`, `checkpoint_failures` | Can state and source progress recover consistently? |
| `hot_window_key_share` | Is a single tenant/window causing contention? |
| `reconciliation_mismatch_count` | Are any groups diverging from recomputation? |
| `source_lag`, `backpressure_wait` | Is the bottleneck at source, worker, or sink? |

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Assigning each event only to the nearest window start | Drops earlier windows that still contain the event | Assign all memberships satisfying `start <= t < start+W` |
| Using closed intervals `[start,end]` | Boundary events can be miscounted | Use half-open `[start,end)` |
| Rounding event time up to nearest slide mark | Misbuckets events near boundaries | Compute from original `Instant`, floor on anchor |
| Treating an event in 2 windows as duplicate | Loses valid contributions | Separate **delivery dedup** from **window membership** |
| Summing all window totals as actual revenue | Multiplies money by overlap factor | Compute logical source totals independently or pick exact range |
| Assuming membership is always `W/S` | Wrong when ratio is non-integer or clipped | Count actual memberships; use `ceil(W/S)` as upper bound |
| Using processing time only because it is easy | Backpressure/lateness alters metric meaning | Use event time if business metric requires it |
| Evicting state right at window end | Cannot accept valid late events | Watermark, allowed lateness, backfill |
| Summing upsert records as new events | Dashboard double-counts figures | Keyed/versioned upsert or defined delta |
| Subtracting only amount when timestamp changes | `count` stays in old group | Retract both `count` and `sum` from old window set |
| Unbounded `HashMap` for all windows | OOM as keys or retention grow | Bound, spill/state backend, panes, or partitioning |
| Summing arithmetic distinct counts across panes | Customers spanning panes are counted multiple times | Union ID sets / suitable sketches with guarantees |
| Retrying after crash without output protection | Same event increments windows again | Source–state–sink checkpoints and idempotency |
| Benchmarking with few events/fixed keys | Misses hot keys, lateness, and fan-out | Test skew, lateness, high cardinality, and failures |

## 14. Practice Exercises

**Exercise 1 — Window identification.** With `W=15 minutes`, `S=5 minutes`, windows aligned to 00, 05, 10, ... List every window containing an event at **10:07**, then check whether an event at **exact 10:10** belongs to `[09:55,10:10)`.

**Exercise 2 — Non-integer ratio.** With `W=7 minutes`, `S=5 minutes`, count how many windows contain events at 10:06 and 10:08. Why can't you say "each event contributes to 1.4 windows"?

**Exercise 3 — Amount reconciliation.** There are 8 unique PAID transactions totaling 1,305 VND in the `W=10`/`S=5` example. When emitting all relevant windows, what are total `window.count` and total `window.sum`? Can `sum(window.sum)` be published as source revenue?

**Exercise 4 — Editing amount.** E4 is at 10:07 for 50 VND. A new revision changes it to 70 VND while keeping event time unchanged. Which windows change, and how do `count` and `sum` change? Why does the sum of windows rise by 40 VND when logical source total rises by only 20 VND?

**Exercise 5 — Editing event time.** E4 keeps 50 VND, yet its timestamp is corrected from 10:07 to 10:16. List the windows to retract E4 from and the windows to add E4 to. If old windows already finalized, what else does the system need?

**Exercise 6 — Late event.** An event has event time 10:07 but is processed at 10:18. Window B ends at 10:10; C ends at 10:15. Why can't you conclude the event is automatically overdue for both from processing time alone? Explain the role of watermarks and allowed lateness.

**Exercise 7 — State budget.** With a **60-minute window sliding every 1 minute**, how many memberships does each event have for unclipped uniform windows? At an input rate of 10,000 events/sec, roughly how many window updates/sec occur under the direct algorithm? Name a valid optimization for `sum/count`.

**Exercise 8 — Micro-batch vs. window.** Micro-batch A processes `[10:00,10:05)`; micro-batch B processes `[10:05,10:10)`. If the target window is `[10:00,10:10)`, why is overwriting with batch B's output alone wrong? Propose how to retain state or merge partials.

**Exercise 9 — Pane outputs.** With `W=10`, `S=5`, write the panes forming window `[10:00,10:10)`. If customer C1 transacts in both panes, why is adding the two panes' `distinctCustomers` inaccurate?

**Exercise 10 — Failure after sink write.** A worker incremented B and C, the sink persisted B, and then the worker crashed. On restart, E4 is replayed. Describe requirements on dedup state, checkpoints, sink, and output versions to avoid overcounting E4 in one window.

**Reference answers:** Exercise 1: 10:07 belongs to `[09:55,10:10)`, `[10:00,10:15)`, `[10:05,10:20)`; 10:10 does not belong to the window ending at 10:10. Exercise 2: **2** and **1** memberships respectively. Exercise 3: **16** contributions, cell total **2,610 VND**, source revenue remains **1,305 VND**. Exercise 4: windows B/C rise by **20 VND each**, counts unchanged. Exercise 5: retract B/C, add `[10:10,10:20)` and `[10:15,10:25)`, needs correction/backfill if cleaned up. Exercise 6: lateness depends on watermark and per-window policy. Exercise 7: **60 memberships** per event, 10,000 events/sec becomes **600,000 window updates/sec**, optimizable via panes. Exercise 8: must merge contributions across both batches. Exercise 9: window B consists of panes `[10:00,10:05)` and `[10:05,10:10)`; must union customer IDs to deduplicate. Exercise 10: needs consistent source progress, state, and sink commit/idempotency.

### Takeaway

- **Sliding windows overlap** when `W>S`; a single event can belong to **multiple windows** under `[start,end)` half-open semantics. This is metric semantics, **not duplicate delivery**.
- **Window membership** must be computed from `eventTime` using consistent anchor, `W`, `S`, and timezone/time rules. Never arbitrarily round timestamps before selecting windows.
- Total `count/sum` across all sliding windows can **exceed** source event counts and amounts. Reconciliation must compute **actual memberships**, sum per key, and compare full results over the same dataset.
- **Streaming** requires keyed window state, watermarks, allowed lateness, triggers, retention, and upsert/retraction mechanisms. When amount or timestamp changes, retract old contributions and add new ones across all affected windows.
- At scale, **panes, partial aggregation, state backends, checkpoints, idempotency, backpressure, and key partitioning** contain overlap costs while keeping results accurate in batch, streaming, and distributed processing.
