# Normalizing Dates, Times, and Timezones

In a data pipeline, the two strings `2026-11-28T17:05:00Z` and `2026-11-29T00:05:00+07:00` represent **the exact same instant**, even though their displayed date and time differ. If a system groups by the date substring of the raw value, transactions can end up in two different reporting days. If a system treats ingestion time as event occurrence time, retries or processing delays can alter historical figures.

Therefore, **date and time normalization** is not merely changing a string format. It is the process of determining temporal semantics, validating inputs, converting to a consistent representation, and applying the right timezone for each filter, join, grouping, and aggregation.

This lesson belongs to the **Data Normalization** chapter of the **DATA_PROCESSING** module. We use Java 17, Java Collections, and the Stream API to demonstrate the workflow on a bounded batch, while examining event time, windows, state, late data, backpressure, and verification requirements when the pipeline moves to streaming or distributed processing.

## 1. Distinguishing Instants, Local Date-Times, and Timezones

A temporal value can carry very different meanings:

| Concept | Question answered | Example | Notes |
| --- | --- | --- | --- |
| **Absolute instant** (*instant*) | When did the event happen on the timeline? | `2026-11-28T17:05:00Z` | Compare, order, and compute latency using instants |
| **Local date-time** (*local date-time*) | What did a clock and calendar read in one place? | `2026-11-29T00:05:00` | **Does not uniquely identify an instant** without a clear offset or zone |
| **Offset from UTC** | How far does local time differ from UTC at that instant? | `+07:00`, `-05:00`, `Z` | An offset is a delta; it does not describe a region's full historical rules |
| **Regional time zone** (*time zone*) | Which clock rules does a region apply over time? | `Asia/Ho_Chi_Minh`, `America/New_York` | Subject to rule changes and daylight saving time (DST) depending on place and era |
| **Business date** (*business date*) | Which reporting day does the event belong to? | `2026-11-29` in `Asia/Ho_Chi_Minh` | Depends on timezone and business cutoff rules |
| **Time span** (*duration/period*) | How is an elapsed length or calendar interval measured? | 5 minutes; 1 calendar month | `Duration` and `Period` are not interchangeable |

`Z` means a UTC offset of `+00:00`. In ISO-8601, `2026-11-28T17:05:00Z` already specifies an instant; so does `2026-11-29T00:05:00+07:00`. The two representations are equal on the timeline:

```text
2026-11-28T17:05:00Z
           + 07:00
= 2026-11-29T00:05:00+07:00
```

By contrast, `2026-11-29 00:05:00` **lacks enough information** to determine which instant it represents: the sender might be in Vietnam, Japan, UTC, or elsewhere. You must check which timezone the source contract specifies and whether inferring it from the source is valid.

### 1.1. Regional Timezones Differ from Fixed Offsets

`Asia/Ho_Chi_Minh` uses offset `+07:00` in modern data, yet you **should not equate every regional timezone with a fixed offset**. For example, `America/New_York` uses `-05:00` or `-04:00` depending on the time of year. Rules can also change by government decision and are updated in the timezone database (tzdb).

To determine "9:00 AM New York time on an arbitrary date," you must use a **zone ID** and that day's rules. With only `-05:00`, you know the offset for one specific representation, not New York's DST rules in other months.

### 1.2. Reporting Date Is Not Necessarily the UTC Date

Suppose an order is paid at `2026-11-28T17:05:00Z`. In Vietnam, that is **00:05 on November 29, 2026**. A report for "November 29 revenue in Vietnam" must place this order in November 29 even though the UTC string contains `2026-11-28`.

The proper definition is:

```text
businessDay = eventInstant.atZone(businessZone).toLocalDate()
```

If reporting is based on each store's local date rather than a single Vietnam date, `businessZone` may vary by store. Then zone ID becomes reference data to join, requiring version selection rules and evaluation as of the transaction time.

## 2. Java Time API: Choosing the Right Data Type

Modern Java provides types in `java.time`, avoiding reliance on a single type for every temporal meaning.

| Java type | Representation | When to use? | When unsuitable? |
| --- | --- | --- | --- |
| `Instant` | Absolute instant on the UTC timeline | Storing and comparing event times, canonical timestamps | When carrying regional display calendar date/time itself |
| `OffsetDateTime` | Local date-time with a specific offset | Parsing ISO-8601 events with `Z` or `+07:00` | When historical/future regional timezone rules are needed |
| `ZonedDateTime` | Date-time with a `ZoneId` and effective offset | Regional calendar display, computing days and calendar boundaries | When only a canonical instant is needed for grouping/comparison |
| `LocalDateTime` | Date and time **without zone/offset** | Local scheduled appointments paired with a zone rule | Recording global events without zone context |
| `LocalDate` | Calendar date | Business dates, daily report grouping keys | Representing an instant with hours/minutes/seconds |
| `ZoneId` | Regional timezone rule set | `Asia/Ho_Chi_Minh`, `America/New_York` | Treating it as if it were always an invariant offset |
| `ZoneOffset` | Concrete UTC offset | `+07:00` in an input record | Replacing a regional zone across multi-year calendars |
| `Duration` | Elapsed time length | 5-minute intervals, latency between two `Instant`s | Exactly representing "one calendar day" across DST zones |
| `Period` | Calendar-based span | Adding 1 calendar month or 1 calendar day | Measuring exact seconds between two instants |

Conversion example in Java 17:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.LocalDate;

OffsetDateTime fromSource = OffsetDateTime.parse(
    "2026-11-28T17:05:00Z");
Instant canonical = fromSource.toInstant();
ZoneId reportZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDay = canonical.atZone(reportZone).toLocalDate();
System.out.println(businessDay); // 2026-11-29
```

**Practical principle:** store a representation with unambiguous temporal meaning—typically `Instant` or a timezone-aware/UTC database timestamp per contract; derive `LocalDate` and display formats using the business zone. For auditability, also retain the raw string, source offset/zone, schema version, and conversion metadata. Never discard the context provided by the source.

## 3. Input Normalization Contracts Must Be Written Before Parsing

Two sources may both have a column named `timestamp` while differing in format, precision, and semantics. A data contract should specify:

| Component | Contract example | What happens if missing? |
| --- | --- | --- |
| **Semantics** | `eventTime` is when the transaction succeeded per the business source | Easily confused with ingestion time or record update time |
| **Format** | ISO-8601 with offset: `2026-11-29T00:05:00+07:00` | Forces guessing between `dd/MM` and `MM/dd` or accepting zoneless strings |
| **Precision** | Millisecond or nanosecond per source | Rounding/truncation can shift a record across a window boundary |
| **Numeric timestamp unit** | Unix epoch **milliseconds** (`epochMillis`) | Mixing seconds with milliseconds shifts timestamps by tens of thousands of years |
| **Timezone/offset** | Offset required, or source commits to a specific zone ID | Local date-times may be ambiguous or non-existent |
| **Error policy** | Quarantine unparseable timestamps and record the reason | Substituting current time corrupts data silently |
| **Reporting timezone** | `Asia/Ho_Chi_Minh` per event | Records can land in the wrong day/group |
| **Domain constraints** | Reject dates implausibly far from expected business bounds | Parseable values can still be corrupted source data |

There is no single "automatically right format" for every system. For instance, `01/02/2026` can be February 1 or January 2. When the contract is unclear, the safe response is **quarantine and confirm the format**, rather than guessing from the server's locale.

### 3.1. Do Not Mix Unix Epoch Seconds and Milliseconds

```java
import java.time.Instant;

Instant bySeconds = Instant.ofEpochSecond(1_700_000_000L);
Instant byMillis  = Instant.ofEpochMilli(1_700_000_000_000L);
System.out.println(bySeconds.equals(byMillis)); // true
```

The two numeric values differ in **unit**, yet represent the exact same `Instant`. Field names should carry the unit (`createdAtEpochSeconds`, `createdAtEpochMillis`) and schemas should declare it explicitly. For numeric timestamps, validate the range before converting; do not guess units by digit count, as historical and future dates can break such heuristics.

### 3.2. Strict Parsing and Consistent Normalization

When the contract requires ISO-8601 with an offset:

```java
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

String raw = "2026-11-29T00:05:00+07:00";
var parsed = OffsetDateTime.parse(raw, DateTimeFormatter.ISO_OFFSET_DATE_TIME);
var normalized = parsed.toInstant();
System.out.println(normalized); // 2026-11-28T17:05:00Z
```

A string `2026-11-29T00:05:00` **missing an offset** will fail this parse step. When missing an offset is a contract error, never attach `ZoneId.systemDefault()` or `+07:00` merely to avoid an exception. The host's timezone can change when deployed to another machine or container.

If the source contract specifies **local date-time + zone ID**, handle it differently: parse `LocalDateTime`, check the `ZoneId` rules at that time, and resolve gaps or overlaps under the business policy in the next section.

## 4. DST: Local Times Can Be Non-Existent or Occur Twice

Some regions adjust clocks for daylight saving time (DST). When clocks spring forward, a local time interval is skipped (**gap**). When clocks fall back, a local time interval occurs twice (**overlap**).

Example with `America/New_York` in 2026:

- **Gap:** on **2026-03-08**, clocks jump from ~01:59 to 03:00. `2026-03-08T02:30:00` does not exist as a valid local time in this region.
- **Overlap:** on **2026-11-01**, clocks fall back from ~01:59 to 01:00. `2026-11-01T01:30:00` can correspond to **two instants** (`-04:00` or `-05:00`).

`LocalDateTime` cannot distinguish either case on its own. Some APIs constructing `ZonedDateTime` silently shift gaps or pick a default offset in overlaps, which may violate business contracts. For events requiring exact traceability, **detect and handle them explicitly**.

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

static Instant parseStrictLocal(String text, String zoneName) {
    LocalDateTime local = LocalDateTime.parse(text);
    ZoneId zone = ZoneId.of(zoneName);
    List<ZoneOffset> possible = zone.getRules().getValidOffsets(local);

    if (possible.isEmpty()) {
        throw new IllegalArgumentException("NON_EXISTENT_LOCAL_TIME");
    }
    if (possible.size() > 1) {
        throw new IllegalArgumentException("AMBIGUOUS_LOCAL_TIME");
    }
    return ZonedDateTime.ofStrict(local, possible.get(0), zone).toInstant();
}
```

This snippet is an illustrative method meant to be placed **inside a Java class**, rejecting both gaps and overlaps. If business rules allow overlaps, specify a rule for choosing the offset or require the source to send the offset. When a string provides both zone ID and offset, verify that the offset is valid under the zone's rules at that date-time.

**Note:** a "calendar day" in a DST region can sometimes span **23 or 25 real hours**. Therefore, a "local day" reporting window should not always be calculated as `startInstant.plus(Duration.ofHours(24))`.

Example determining a calendar day:

```java
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.Instant;

ZoneId zone = ZoneId.of("America/New_York");
LocalDate day = LocalDate.of(2026, 3, 8);
Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();
// Local day window is [start, end); duration is not necessarily 24 hours.
```

## 5. Normalization Pipelines Should Output Both Results and Error Data

A typical pipeline for payment events:

```mermaid
flowchart LR
    A["Source: timestamp, amount, status"] --> B["Validate schema and format"]
    B -->|"Valid"| C["Parse to Instant"]
    B -->|"Invalid"| X["Quarantine + error code"]
    C --> D["Convert to business date / window key"]
    D --> E["Normalize, filter, join, group, sum"]
    E --> F["Store results + reconcile"]
```

Responsibilities of each step:

1. **Ingest** raw values from the source, keeping `eventId`, source/offset, and `ingestedAt` for traceability.
2. **Validate and parse** per contract; malformed records or records lacking timezone context go to quarantine with a reason code.
3. **Normalize instants** to `Instant` and only then derive `businessDay`, `windowStart`, or other time dimensions using the business `ZoneId`.
4. **Filter, join, group, and aggregate** using normalized keys; apply deduplication rules and distinguish valid records excluded by scope.
5. **Write and verify** counts of received/valid/quarantined records, reconcile group totals, check zone configuration versions, and verify replayability on identical data.

If multiple stores sit in different timezones, joining `storeId -> ZoneId` must specify which version of the reference table applies at which timestamp; a store changing reporting timezone can shift historical day keys during reprocessing. Maintain a **day-calculation rule version** to support reconciliation.

## 6. Java 17 Example: Normalizing, Quarantining, Filtering, and Aggregating by Vietnam Day

The following example processes a received batch of events. Each `eventId` identifies one event; the source may redeliver the same record. Illustrative rules: `eventTime` must be ISO-8601 with offset; VND amounts are non-negative integers; only `PAID` counts toward revenue; reporting date uses `Asia/Ho_Chi_Minh`. Same ID with identical normalized content is counted once; same ID with differing content is quarantined for investigation.

```java
import java.math.BigDecimal;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class DateTimeNormalizationDemo {
    record RawEvent(String eventId, String eventTime,
                    String amountVnd, String status) {}

    record NormalizedEvent(String eventId, Instant eventTime,
                           LocalDate businessDay, BigDecimal amountVnd,
                           String status) {}

    static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_FIELD");
        }
        return value.trim();
    }

    static NormalizedEvent normalize(RawEvent raw) {
        String id = required(raw.eventId());
        String timeText = required(raw.eventTime());

        // ISO_OFFSET_DATE_TIME requires an offset: Z, +07:00, -04:00 ...
        Instant eventInstant = OffsetDateTime.parse(
            timeText, DateTimeFormatter.ISO_OFFSET_DATE_TIME).toInstant();

        String amountText = required(raw.amountVnd());
        if (!amountText.matches("[0-9]+")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);

        String status = required(raw.status()).toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }

        LocalDate businessDay = eventInstant.atZone(BUSINESS_ZONE)
                                            .toLocalDate();
        return new NormalizedEvent(id, eventInstant, businessDay,
                                   amount, status);
    }

    public static void main(String[] args) {
        List<RawEvent> received = List.of(
            new RawEvent("E1", "2026-11-28T23:55:00+07:00", "100000", "paid"),
            new RawEvent("E2", "2026-11-28T17:05:00Z", "250000", "PAID"),
            new RawEvent("E3", "2026-11-29T00:05:00+07:00", "50000", "PAID"),
            new RawEvent("E4", "2026-11-28T16:58:00Z", "90000", "CANCELLED"),
            new RawEvent("E1", "2026-11-28T23:55:00+07:00", "100000", "paid"),
            new RawEvent("E5", "2026-11-29T00:10:00", "80000", "PAID"),
            new RawEvent("E6", "2026-11-29T01:20:00+07:00", "-2000", "PAID")
        );

        Map<String, NormalizedEvent> uniqueById = new LinkedHashMap<>();
        List<String> rejected = new ArrayList<>();
        int duplicateDeliveries = 0;

        for (RawEvent raw : received) {
            try {
                NormalizedEvent event = normalize(raw);
                NormalizedEvent old = uniqueById.putIfAbsent(
                    event.eventId(), event);
                if (old != null) {
                    if (old.equals(event)) {
                        duplicateDeliveries++;
                    } else {
                        rejected.add(event.eventId() + ": CONFLICTING_EVENT_ID");
                    }
                }
            } catch (DateTimeException | IllegalArgumentException ex) {
                rejected.add(raw.eventId() + ": " + ex.getMessage());
            }
        }

        long excluded = uniqueById.values().stream()
            .filter(e -> !e.status().equals("PAID")).count();

        Map<LocalDate, BigDecimal> revenueByDay = uniqueById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                NormalizedEvent::businessDay,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, NormalizedEvent::amountVnd, BigDecimal::add
                )
            ));

        long paidCount = uniqueById.size() - excluded;
        BigDecimal total = revenueByDay.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal expected = uniqueById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .map(NormalizedEvent::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Invariant applies at the same received-batch boundary.
        if (received.size() != uniqueById.size()
                               + duplicateDeliveries + rejected.size()) {
            throw new IllegalStateException("COUNT_MISMATCH");
        }
        if (total.compareTo(expected) != 0) {
            throw new IllegalStateException("TOTAL_MISMATCH");
        }

        revenueByDay.forEach((day, amount) ->
            System.out.printf("%s | %s VND%n", day, amount.toPlainString()));
        System.out.printf("received=%d acceptedUnique=%d duplicate=%d "
                + "rejected=%d paid=%d excluded=%d total=%s VND%n",
            received.size(), uniqueById.size(), duplicateDeliveries,
            rejected.size(), paidCount, excluded, total.toPlainString());
    }
}
```

Expected output:

```text
2026-11-28 | 100000 VND
2026-11-29 | 300000 VND
received=7 acceptedUnique=4 duplicate=1 rejected=2 paid=3 excluded=1 total=400000 VND
```

Reading the output:

- `E2` uses `Z` and `E3` uses `+07:00`, both representing `2026-11-28T17:05:00Z`. Because they have **two different `eventId`s**, they remain **two distinct events** per contract, each counted once on November 29.
- `E1` is redelivered with identical content; the duplicate delivery does not inflate November 28 revenue.
- `E4` is valid but `CANCELLED`, so it contributes no revenue. `E5` (missing offset) and `E6` (negative amount) are quarantined.
- Count reconciliation: `7 deliveries = 4 unique events + 1 duplicate delivery + 2 rejected records`; `4 unique events = 3 PAID + 1 CANCELLED`. Group sum `100000 + 300000 = 400000 VND` matches the sum of eligible events.

This snippet demonstrates processing over a **finite in-memory collection**, not a production pipeline. In a real system, deduplication state requires retention limits and durable storage; quarantined records need stable reason codes and source/offset references; reference data needs versioning; sink writes need idempotency. Furthermore, comparing `NormalizedEvent.equals` depends on all normalized fields: if the same ID is resent with differing non-business metadata, the contract must specify which fields are compared instead of arbitrarily treating it as a duplicate or conflict.

## 7. Event Time, Ingestion Time, and Processing Time in Streaming

Continuous streams have no natural end point. For each event, at least three timestamps may be relevant:

| Timestamp | Who sets it? | Primary use |
| --- | --- | --- |
| **Event time** | Business source when the event occurred | Business day/window assignment; consistent recomputation |
| **Ingestion time** | Collection layer upon receiving the event | Measuring arrival lag, detecting slow producers |
| **Processing time** | Worker when executing processing | Measuring processing latency, infrastructure operations |

For example, a transaction occurs at **10:03**, suffers a network drop, reaches the broker at **10:08**, and is processed by a worker at **10:11**. If the metric is "transactions by payment time," it belongs to window **10:00–10:05** under event time. Processing at 10:11 must not shift the transaction into window **10:10–10:15**.

### 7.1. Time Windows and Group Boundaries

A 5-minute tumbling window can use `Instant` as the time key:

```java
import java.time.Duration;
import java.time.Instant;

static Instant fiveMinuteWindowStart(Instant eventTime) {
    long widthMs = Duration.ofMinutes(5).toMillis();
    long startMs = Math.floorDiv(eventTime.toEpochMilli(), widthMs) * widthMs;
    return Instant.ofEpochMilli(startMs);
}
```

With this UTC-aligned bucketing, each window is `[windowStart, windowStart + 5 minutes)`; an element exactly on the end boundary falls into the next window. This suits fixed-length **5-minute** windows. For windows defined by **local calendar days** or months, build boundaries with `LocalDate`/`ZonedDateTime` in the business zone; DST days are not always 24 hours long.

**Precision note:** `toEpochMilli()` converts `Instant` to milliseconds and truncates nanoseconds. This is appropriate when the contract requires only millisecond precision; if nanosecond precision is required, compute boundaries in a unit capable of preserving it and validate the `Instant` range.

### 7.2. Watermarks and Late Data

In a continuous stream, events can arrive **out of order** or after a window has already emitted results. A watermark expresses the engine's estimate of event-time progress, helping decide when windows can be finalized or their state purged. A watermark is **not an absolute guarantee** that no older events remain.

Suppose the engine has observed event time 10:09 and then receives an event with event time 10:03. If the system already published the 10:00–10:05 total, the contract must choose how to handle the late record: accept and **upsert an updated result**, keep the window open longer, quarantine when beyond the threshold, or reconcile via a batch backfill. Never silently drop late records when financial metrics require high accuracy.

With overlapping **sliding windows**, one event can contribute to multiple windows by definition, so the tumbling-window invariant "each event in exactly one group" no longer applies. Document window type, length, slide interval, timezone/alignment, allowed lateness, and update emission mechanics.

## 8. Time Normalization in Batch, Streams, and Distributed Systems

| Scenario | Condition to preserve | Risk |
| --- | --- | --- |
| **Batch** reading daily cutoff files | Identical input and zone rules yield the same `businessDay` | Host timezone changes alter group keys |
| **Micro-batch** reading slices of a stream | No window drift when an event sits on a slice boundary | Using job run time instead of event time |
| **Streaming** updating windowed state | Late events handled per policy | Publishing final results too early, purging state too soon |
| **Distributed** across multiple workers | All workers share the same schema, zone ID, parse policy, and rule version | Machines with differing tzdb or locale configs form different groups |
| **Joining** two event streams by time | Consistent time semantics and `Instant` representation with clear time bounds | One side joining in UTC and the other by local string |

If workers in a cluster run **inconsistent tzdb versions**, conversions in regions with changing DST rules can diverge. Synchronize runtime/tzdb versions, record rule versions for auditability, test boundary timestamps, and reprocess when rules change if required by the business.

**State** for windowed aggregations must be checkpointed alongside read progress; if a worker crashes after writing results but before committing offsets, the source may redeliver events. Combine `eventId`, idempotency/upserts, and state/checkpoint coordination so totals are not double-counted. Never infer *exactly-once* guarantees merely from successful timestamp parsing.

**Backpressure** also affects latency: when input outpaces processing capacity, backlog grows and `processingTime - eventTime` widens. Backpressure, queue bounds, controlled buffering, and worker scaling are operational controls; they do not change the data's `eventTime`. Never "overwrite" event time with worker arrival time to mask lag.

## 9. Verifiable Invariants

Define invariants before implementation, then verify with datasets having known expected outputs:

| Invariant | How to verify |
| --- | --- |
| **Instant preservation** | Parsing the same event in `Z` and `+07:00` yields equal `Instant`s |
| **Host-zone independence** | Normalization produces identical results regardless of the runtime's default timezone |
| **Correct business date** | `2026-11-28T17:05:00Z` belongs to `2026-11-29` in `Asia/Ho_Chi_Minh` |
| **No unapproved ambiguous times** | Missing-offset strings, DST gaps, and DST overlaps are detected and handled explicitly |
| **Count reconciliation** | `received = acceptedUnique + duplicateDeliveries + rejected` within a closed scope with mutually exclusive branches |
| **Amount conservation** | Sum across days equals sum of amounts from eligible, unique `PAID` events |
| **Correct windowing** | An event exactly at `windowEnd` lands in the next tumbling window |
| **Replay does not alter totals** | Re-delivering events with the same ID does not double results after checkpoint/restart |
| **Late-data updates** | System corrects or quarantines per policy and retains result-version lineage |

For `BigDecimal`, compare monetary amounts with differing scales via `a.compareTo(b) == 0`. For timestamps, compare with `Instant.equals(...)` or `compareTo(...)` to test temporal equality; **never compare display strings**, because different offsets can represent the same instant.

### Boundary Scenarios to Test

1. Two timestamp strings with different offsets representing the same `Instant`.
2. **23:59:59** and **00:00:00** in the business timezone; a record right on the day boundary.
3. ISO-8601 with milliseconds/nanoseconds and cases where source precision differs from expectations.
4. Unix timestamps in seconds and milliseconds; negative values representing pre-1970 times if permitted by contract.
5. Invalid dates like `2026-02-30`, ambiguous strings like `01/02/2026`, and timestamps missing offsets.
6. DST gaps/overlaps, 23/25-hour days in DST zones, and historical records with changed zone rules.
7. Out-of-order, redelivered, late events, or records with `eventTime` far in the future.
8. Multiple workers processing data with identical zone configurations and rule versions.

## 10. Common Pitfalls and How to Prevent Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `LocalDateTime` without a zone for an event that already occurred | Cannot uniquely identify the instant | Require offset/zone or an explicit source contract |
| Using `ZoneId.systemDefault()` | Different hosts yield different day groups | Use a controlled `ZoneId` from business configuration |
| Slicing `substring(0, 10)` from a UTC timestamp as the reporting date | Wrong date near midnight in non-UTC regions | Convert `Instant` to the reporting zone then take `LocalDate` |
| Confusing Unix epoch seconds with milliseconds | Timestamps off by huge margins | Separate types/fields by unit; validate bounds |
| Using a fixed offset for a DST region | Wrong during part of the year and historically | Use a regional zone ID with proper tzdb rules |
| Silently adjusting DST gaps or picking overlaps without declaration | Can shift appointment or event meaning | Check `getValidOffsets`, apply a transparent policy |
| Comparing timestamps as strings | Two offsets representing the same instant appear different | Compare `Instant`; keep display formatting separate |
| Replacing invalid `eventTime` with ingestion time | Bad data is legitimized and misgrouped | Quarantine, keep raw input and error code |
| Using `processingTime` as the business window key | Retries/overload distort historical figures | Bucket by event time per contract |
| Defining local days as exactly 24 hours | Wrong on DST transition days | Use consecutive `atStartOfDay(zone)` bounds |

## 11. Practice Exercises

**Exercise 1 — Same instant, different strings.** Two events have timestamps `2026-11-29T00:15:00+07:00` and `2026-11-28T17:15:00Z`. Convert them to `Instant` and reporting date in `Asia/Ho_Chi_Minh`. If they have two distinct `eventId`s, are they considered duplicates merely because their timestamps match?

**Exercise 2 — Wrong day from string slicing.** Data contains `2026-11-30T18:30:00Z`; one pipeline slices the first 10 characters as the date, while another converts to Vietnam time before grouping. Which day does each pipeline compute? Explain why the results differ.

**Exercise 3 — Non-existent time.** A source sends `2026-03-08T02:30:00` with `America/New_York`, without an offset. Describe what `getValidOffsets()` returns and how to handle it if the contract requires every timestamp to identify a unique instant.

**Exercise 4 — Windows and lateness.** An event occurs at 10:03, reaches the broker at 10:09, and is processed at 10:11. The pipeline computes 5-minute event-time windows, and later another worker reprocesses it due to a checkpoint failure. Identify the window, deduplication mechanism, and update strategy if the total was already published before arrival.

**Self-check hints:** Exercise 1 yields the same `Instant` and Nov 29, yet distinct `eventId`s are not automatically duplicates; Exercise 2 slicing gives Nov 30 whereas Vietnam time is **01:30 on Dec 01**; Exercise 3 is a DST gap with no valid offsets, requiring rejection or a published adjustment rule; Exercise 4 belongs to `[10:00, 10:05)`, requiring event identity, checkpoints, and late-event/upsert rules.

### Key Takeaways

- **Time normalization** must preserve exact `Instant` values and event semantics; reformatting strings alone is insufficient.
- An **offset** specifies the UTC delta for a single representation; a **ZoneId** captures regional rules. `LocalDateTime` without zone context can be ambiguous.
- In Java, use `OffsetDateTime` to parse strings with offsets, `Instant` to store and compare instants, and `ZonedDateTime`/`LocalDate` to compute business dates.
- **Reporting dates and time windows** must use defined timezones and boundaries; a calendar day is not always 24 hours in DST regions.
- Across batch, streaming, and distributed execution, standardize parse rules, zone/tzdb versions, event time, watermarks, state, and checkpoints; monitor lag and reconcile outputs to catch misgrouping, missing events, or double-counting.
