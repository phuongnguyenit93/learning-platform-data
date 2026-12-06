# Choosing the Timestamp Matching Business Semantics

## 1. Why Is a Timestamp Not Just a Single `timestamp` Field?

In the **DATA_PROCESSING** module, data can be read from collections, files, queries, or event streams; then normalized, filtered, transformed, joined, grouped, and aggregated using Java Collections, the Stream API, or batch, streaming, and distributed systems. Many steps require a timestamp: classifying transactions by day, finding the latest record, determining a 5-minute window, measuring processing lag, joining reference data by effective period, or building audit reports.

The problem is that a record often carries **multiple valid timestamps with different meanings**. For example, a payment occurs at 23:59 Vietnam time, arrives at the broker at 00:01 the next day, and is processed by a worker at 00:05. If the worker's processing time is used to compute daily revenue, the amount is pushed into the next day even though it occurred before midnight.

**Choosing the timestamp matching business semantics** means selecting the time point that answers the right question:

- *When did the transaction actually happen?* — occurrence time (event time).
- *When did the system receive the data?* — intake time (ingestion/received time).
- *When did the pipeline execute the calculation?* — processing time.
- *When was the change confirmed/committed by the source?* — source transaction time (commit/recorded time).
- *Since when has the rule, price, or state been in effect?* — effective/valid time.
- *Which business day does the amount belong to?* — business date according to timezone and cutoff rules.

If all of these concepts are collapsed into a single `timestamp` field, processing may **run without errors yet produce wrong reports, wrong ordering, wrong windows, or wrong history**.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish event time, ingestion time, processing time, source commit time, valid/effective time, and business date.
2. Select the right time field for **reporting, monitoring, CDC, temporal joins, deduplication, and streaming windows**.
3. Use Java 17 `java.time`: `Instant`, `OffsetDateTime`, `ZonedDateTime`, `LocalDate`, `Duration`, `Clock`.
4. Normalize timestamps and epoch units/precision without losing source offset or timezone information when needed.
5. Properly handle day boundaries, timezones, cutoff rules, and Daylight Saving Time (DST) transitions.
6. Design event-time windows, watermarks, allowed lateness, corrections/retractions, and appropriate state TTL.
7. Verify with Java Collections/Stream API examples, batch/streaming reconciliation, and boundary test matrices.

## 2. Classification of Common Timestamps

| Term | Meaning | Who generates or knows it accurately? | Example fields |
| --- | --- | --- | --- |
| **Event time** | When the business event actually happened per source contract | Producer / device / originating system | `occurredAt`, `paidAt`, `measurementAt` |
| **Ingestion/received time** | When a component receives the record into the system | Gateway, broker, ingest worker | `receivedAt`, `ingestedAt` |
| **Processing time** | When an operator/worker performs a processing step | Processing runtime | `processedAt`, worker clock |
| **Source commit time** | When the change was confirmed by a source transaction | Database / CDC source | `committedAt`, CDC metadata |
| **Source log position** | Position of the change in the log, usable to decide ordering within source domain | Database / broker | LSN, binlog position, topic-partition-offset |
| **Valid/effective time** | When a rule/price/attribute takes effect in the business domain | Business contract or master-data system | `validFrom`, `effectiveFrom`, `validTo` |
| **Recorded/system time** | When a data version was recorded in the history-management system | Storage / audit system | `recordedAt`, `systemFrom` |
| **Business date** | Business day/period containing the transaction per zone and cutoff | Versioned business function | `businessDate` |
| **Observed time** | When data is observed/read by a monitoring system in a given context | Observer / monitor | `observedAt` |

**Source log position is not a timestamp**; it is often more important than timestamps when replaying CDC in commit order. In a partitioned source, offsets are ordered only within their **respective partition**; you must not directly compare offsets from two partitions to conclude which event is globally newer.

Some sources provide only one or two of the fields above. In that case, document **assumptions and reliability**, rather than blindly treating `createdAt`, `updatedAt`, or read time as event time.

### 2.1. An Event Can Have Multiple Times

Suppose payment `e-1`:

~~~json
{
  "eventId": "e-1",
  "customerId": "A",
  "currency": "USD",
  "amount": "10.00",
  "occurredAt": "2026-11-29T16:50:00Z",
  "receivedAt": "2026-11-29T16:50:03Z",
  "processedAt": "2026-11-29T17:15:00Z",
  "sourceCommitAt": "2026-11-29T16:50:01Z",
  "businessZone": "Asia/Ho_Chi_Minh",
  "schemaVersion": "payment-event-v2"
}
~~~

UTC occurrence `16:50` corresponds to **23:50 on 29/11/2026** in Vietnam. UTC processing time `17:15` corresponds to **00:15 on 30/11/2026**.

If the report "revenue by customer payment date" selects `processedAt`, the record falls into **30/11**; if it selects `occurredAt` and the Vietnam zone, it belongs to **29/11**. Both results are computable, but only one matches the assumed business definition here.

`sourceCommitAt` may come after `occurredAt`, and before or after `receivedAt` depending on systems and network paths; never assume all clocks are perfectly synchronized.

## 3. Choosing the Timestamp Using Business Questions

The decision table below is a starting point and does not replace your system's contract:

| Task | Time to consider | Why |
| --- | --- | --- |
| Revenue by when customer paid | Source-verified `paidAt/occurredAt` | Tied to when the transaction occurred |
| Accounting report by posting date | `postedAt` or approved accounting date | Accounting date may differ from when customer acted |
| Orders by order date | `orderCreatedAt` per contract | Does not shift periods when reprocessed |
| Inventory "when was it recorded in system" | `recordedAt` or commit timestamp | Answers what the system knew and when |
| Price list effective at sale time | `sale.occurredAt` vs `price.validFrom/validTo` | Picks the right price version by effective time |
| Finding latest change to a CDC row | Source revision / commit sequence / log position | Event time can be old in a new correction |
| Measuring delivery duration | `deliveredAt - shippedAt` | Measures two consistent business milestones |
| Measuring source → ingest lag | `receivedAt - occurredAt` | May be affected by source clock skew |
| Measuring processing duration inside worker | Monotonic elapsed timer | Avoids drift when system clock is adjusted |
| 5-minute event window report | Event time + window semantics | Late events still belong to occurrence window |
| Technical rate limit / timeout | Processing / monotonic time | Based on current execution rather than event time |
| Audit "when record was modified" | `sourceCommittedAt` + log position/version | Tied to authoritative recording order |
| Contract validity analysis | `effectiveFrom/effectiveTo` | Does not equate record creation date with effective date |

**Payment example:** "date customer clicked pay," "date payment gateway confirmed," and "date accounting posted" can differ. Before generating `businessDate`, implementers must explicitly pick **which milestone is authoritative**; a generic `eventTime` field cannot answer all three questions by itself.

### 3.1. What Should a Timestamp Contract Answer?

Each time field should state:

- **Business definition:** which action generates this timestamp?
- **Source of truth:** producer, DB, gateway, or worker clock?
- **Data type:** global instant, calendar date, local time, or duration?
- **Units/precision:** ISO-8601 UTC, epoch millis, micros, nanos; maximum precision.
- **Timezone/offset:** store zone ID or just offset? Must original zone be preserved?
- **Null and fallback:** is a missing timestamp rejected, quarantined, or defaulted to receipt time with a quality flag?
- **Immutability:** can corrections alter the timestamp, and how must versions/retractions be emitted?
- **Ordering:** may the field be used to compare versions, or does it only describe the event?
- **Usage scope:** business date, windows, TTL, SLAs, joins, or auditing?
- **Policy/version:** does changing timezone, cutoff, or parser require backfill?

If a source provides no reliable event time, ingestion time may be used as a **proxy** for a report explicitly defined as receipt-time reporting; however, document the limitation rather than naming gateway-measured time `occurredAt`.

## 4. Running Scenario: Transactions Crossing Vietnam Day Boundary

Suppose four USD events have passed validation and deduplication, and the contract requires reporting by **transaction occurrence time**, with the business day starting at 00:00 in `Asia/Ho_Chi_Minh`.

| eventId | occurredAt (UTC) | receivedAt (UTC) | Amount (USD) | VN Business date |
| --- | --- | --- | ---: | --- |
| `e-1` | 29/11 16:50:00 | 29/11 16:50:03 | 10.00 | 29/11 |
| `e-2` | 29/11 16:59:59 | 29/11 17:00:20 | 20.00 | 29/11 |
| `e-3` | 29/11 17:00:01 | 29/11 17:00:04 | 5.00 | 30/11 |
| `e-4` | 29/11 16:58:00 | 29/11 17:12:00 | 7.00 | 29/11 |

All timestamps in the table are in **2026**. Since Vietnam is at UTC+07:00, **17:00:00Z on 29/11/2026** is **00:00:00 on 30/11/2026** Vietnam time.

Correct result under the event-time contract:

| Business date | eventId | Count | Total USD |
| --- | --- | ---: | ---: |
| 29/11/2026 | e-1, e-2, e-4 | 3 | **37.00** |
| 30/11/2026 | e-3 | 1 | **5.00** |
| **Total** | | **4** | **42.00** |

If grouped by `receivedAt`, `e-2` and `e-4` would shift to **30/11**, even though the transactions occurred on 29/11. That is a business discrepancy, not an arithmetic bug.

### 4.1. How Late Did Record e-4 Arrive?

`e-4` occurred at 16:58:00Z and was received at 17:12:00Z, yielding a source→receipt lag of **14 minutes** according to the two provided clocks. However, in a streaming system, whether a record is a **window "late event"** cannot be concluded from minutes of delay alone: it depends on **the current watermark, allowed lateness, and how operators close windows**.

If the system's watermark has already passed the end of the window containing `e-4`, this record may need to go through a correction/side-output path, even though the record itself is valid.

## 5. Choosing the Right `java.time` Type for the Data's Nature

Java 17 provides several types with distinct meanings. Do not choose `LocalDateTime` merely because a string looks like `yyyy-MM-dd HH:mm:ss`.

| Java Type | Representation | When appropriate | What it does not inherently know |
| --- | --- | --- | --- |
| `Instant` | A point on the UTC timeline | Determined event/ingest/commit timestamps | Display timezone or business date |
| `OffsetDateTime` | Date-time + offset such as `+07:00` | Source requires keeping declared offset | Historical/future rules of a timezone region |
| `ZonedDateTime` | Date-time + `ZoneId` + offset per region rules | Display and calendar math in `Asia/Ho_Chi_Minh`, `Europe/Paris` | Business semantics without explicit rules |
| `LocalDateTime` | Date and time **without zone/offset** | Local schedules not yet bound to timeline | A unique instant, especially under DST |
| `LocalDate` | Calendar date without time | Business date / reporting period | Start instant of day without zone/cutoff |
| `LocalTime` | Hour-minute-second without date | Shift start / cutoff time | A global instant |
| `Duration` | Amount of time in seconds/nanos | Latency, elapsed time, 5-minute window | Calendar months/years |
| `Period` | Years, months, days by calendar | Terms like "add one month" | Fixed second duration |
| `ZoneId` | Timezone region with date-based offset rules | Converting instants to local date/time | Business time policy |
| `Clock` | Injectable time source | Recording `processedAt` and deterministic tests | Producer-side event time |

**Recommendation:** if the source specifies an **instant that already occurred**, normalize to `Instant` for processing; keep **original timestamp, offset/zone, and source quality** when auditing or reproduction is required. If the source only states "shifts open at 08:00 daily in Paris," that is `LocalTime + ZoneId + applicable calendar`, not a fixed `Instant`.

### 5.1. Example: Converting Instant to Business Date

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant eventTime = Instant.parse("2026-11-29T16:50:00Z");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate eventDay = eventTime.atZone(zone).toLocalDate();
System.out.println(eventDay); // 2026-11-29

LocalDate utcDay = eventTime.atZone(
    ZoneId.of("UTC")).toLocalDate();
System.out.println(utcDay); // 2026-11-29

Instant another = Instant.parse("2026-11-29T17:00:01Z");
System.out.println(another.atZone(zone).toLocalDate());
// 2026-11-30
~~~

Two events with the same UTC date can still belong to **two different business dates** in Vietnam.

### 5.2. Why `LocalDateTime` Is Not a Timestamp by Itself

`LocalDateTime.parse("2026-11-29T01:30:00")` describes only a wall clock and calendar date; without an offset or `ZoneId`, it does not pinpoint a unique moment on the timeline. When paired with a DST-observing zone, the same local time can:

- **Not exist** if the clock springs forward.
- **Occur twice** if the clock falls back.

If data is transmitted as ISO-8601 with `Z` or an offset, parse it into `Instant`/`OffsetDateTime` appropriately instead of stripping the offset and treating the local part as UTC.

## 6. Timezone, Offset, and Daylight Saving Time (DST)

An **offset** is the UTC difference at a point in time, such as `+07:00`. A **ZoneId** is a region name with offset rules that vary across history and may change in the future. `ZoneOffset.ofHours(7)` fits when a contract guarantees a fixed offset; `ZoneId.of("Asia/Ho_Chi_Minh")` fits when expressing **a geographical region's timezone**.

Other regions observe DST. For instance, in `America/New_York`, on **08/03/2026**, local `02:30` does not exist because the clock jumps ahead to 03:00. On **01/11/2026**, local `01:30` occurs twice with two different offsets.

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId ny = ZoneId.of("America/New_York");
ZoneRules rules = ny.getRules();

LocalDateTime springGap =
    LocalDateTime.parse("2026-03-08T02:30:00");
List<ZoneOffset> gapOffsets =
    rules.getValidOffsets(springGap);
System.out.println(gapOffsets.size()); // 0: local time does not exist

LocalDateTime fallOverlap =
    LocalDateTime.parse("2026-11-01T01:30:00");
List<ZoneOffset> overlapOffsets =
    rules.getValidOffsets(fallOverlap);
System.out.println(overlapOffsets.size()); // 2: local time is ambiguous
~~~

This demonstrates known timezone rules; real systems must use the deployment environment's tzdb and keep it updated per policy.

### 6.1. Rules for Handling Ambiguous Times

If source data only provides `LocalDateTime` in a DST-observing zone, specify:

- For a **gap**, reject, shift to the next valid time, or apply explicit source rules.
- For an **overlap**, pick a specific offset based on source data or an evidenced policy.
- When information is insufficient to determine a single instant, record status `AMBIGUOUS_TIME` rather than guessing arbitrarily.
- For recurring open/cutoff schedules, define rules for DST transitions and write tests.

`LocalDateTime.atZone(zone)` has default behavior for gaps/overlaps; that is an API behavior, **not automatically the right business decision**.

### 6.2. A Day Is Not Always 24 Hours Long

A **calendar day** in a DST zone can be 23 or 25 hours long. Therefore:

- "A 24-hour window starting from instant X" means `Duration.ofHours(24)`.
- "All of 01/11 in New York" means `[startOfDay(day,zone),startOfDay(nextDay,zone))`, which can span 25 hours.
- "Same calendar day next month" requires `Period`/calendar math, not `30 × 24` hours.

Do not use `eventTime.truncatedTo(DAYS)` in UTC to infer business dates across all regions.

## 7. Business Date and Business Cutoff

Many businesses do not close their day at 00:00. For example, an operational shift starts at **06:00**; a transaction at 02:00 local time on 30/11 may still belong to **business day 29/11**.

A simple function when cutoff is a fixed `LocalTime` in a zone:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

static LocalDate businessDate(
        Instant instant, ZoneId zone, LocalTime cutoff) {
    ZonedDateTime local = instant.atZone(zone);
    LocalDate day = local.toLocalDate();
    return local.toLocalTime().isBefore(cutoff)
        ? day.minusDays(1)
        : day;
}
~~~

Example:

~~~java
ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
LocalTime start = LocalTime.of(6, 0);

Instant at0200Local =
    Instant.parse("2026-11-29T19:00:00Z");
System.out.println(
    businessDate(at0200Local, vietnam, start));
// 2026-11-29, even though local calendar date is 2026-11-30

Instant at0700Local =
    Instant.parse("2026-11-30T00:00:00Z");
System.out.println(
    businessDate(at0700Local, vietnam, start));
// 2026-11-30
~~~

**Note:** this illustrative function assumes a local-time cutoff can be applied uniformly. If the cutoff falls inside a DST gap/overlap, if business schedules change on holidays, or if stores have individual shift schedules, a **business calendar** and clearer policy are needed.

### 7.1. Business Date Differs from Posting Date

A transaction occurring on 29/11 might be posted on 30/11 under accounting regulations or closing schedules. If a report states "revenue by posting date," you must use the authoritative **posting date**, not compute it from `occurredAt` via a timezone.

Name fields meaningfully:

~~~text
occurredAt        : instant of the business transaction
postedAt          : posting instant, if present
businessDate      : revenue date per business rules
accountingDate    : official accounting date
receivedAt        : instant received by ingestion system
processedAt       : instant processed by worker
businessTimePolicyVersion : zone/cutoff/calendar version
~~~

## 8. Timestamp Normalization, Epoch Units, and Precision

Many sources transmit timestamps as integers, yet **integers do not carry their own units**.

| Representation | Meaning | Note |
| --- | --- | --- |
| `2026-11-29T17:00:00Z` | ISO-8601 UTC instant | Unambiguous on timeline |
| `2026-11-30T00:00:00+07:00` | ISO-8601 with offset | Same instant as row above |
| Epoch seconds | Seconds since Unix epoch | Differs from milliseconds by a factor of 1,000 |
| Epoch milliseconds | Milliseconds since Unix epoch | Use `Instant.ofEpochMilli` |
| Epoch microseconds | Microseconds since Unix epoch | Must split seconds/remainder properly |
| Epoch nanoseconds | Nanoseconds since Unix epoch | `long` nanos over the full epoch has a limited year range |
| Local datetime without zone | Local calendar time without specified zone | Not a unique instant |

Example:

~~~java
import java.time.Instant;

long raw = 1_764_000_000L;
Instant secondsInterpretation = Instant.ofEpochSecond(raw);
Instant millisInterpretation = Instant.ofEpochMilli(raw);

System.out.println(secondsInterpretation);
System.out.println(millisInterpretation);
// Vastly different due to different units.
~~~

**Do not guess units from string/digit length** as a long-term contract: small values, negative values, historical timestamps, and other systems can break such heuristics. Units must reside in the schema, field name, or source metadata.

### 8.1. Converting Epoch Microseconds, Including Pre-1970

Standard division `/ 1_000_000` rounds toward zero for negative numbers. For pre-epoch timestamps, decompose using `floorDiv/floorMod`:

~~~java
import java.time.Instant;

static Instant fromEpochMicros(long epochMicros) {
    long seconds = Math.floorDiv(epochMicros, 1_000_000L);
    long micros = Math.floorMod(epochMicros, 1_000_000L);
    return Instant.ofEpochSecond(seconds, micros * 1_000L);
}

System.out.println(fromEpochMicros(-1L));
// 1969-12-31T23:59:59.999999Z
~~~

When converting precision from nanos → millis, specify **truncation vs. rounding** and its impact on ordering, joins, deduplication, and window ranges. Two events microseconds apart can land in the same millisecond after rounding; never assume a reduced-precision timestamp is a unique key.

### 8.2. Properties of Source Clocks

Even a well-formed ISO-8601 timestamp can be **factually wrong** if a producer's clock drifts, a device is offline, or a user manually edits the time. You should:

- Check for timestamps unusually far from `receivedAt`.
- Define future/past error thresholds per source.
- Store source quality and clock synchronization status if available.
- Never silently replace every "weird" `occurredAt` with `Instant.now()` and still call it event time.

## 9. Java 17 Example: Grouping by Event Time, Not Receipt Time

The complete example below runs on **Java 17+**. It uses `Instant` for both timestamps, `ZoneId` to determine business date, and `BigDecimal` to aggregate accurately by currency.

Contract:

- Events have already been validated and deduplicated by `eventId` in a prior step.
- `amount` is non-negative, scale 2, and only USD is supported in the example.
- Business day starts at 00:00 in `Asia/Ho_Chi_Minh`.
- `receivedAt` is only for monitoring lag and **does not determine revenue grouping**.
- Uses `Clock.fixed` to illustrate when the worker observed the data without tying it to business keys.

~~~java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class BusinessTimestampExample {

    record Payment(
        String eventId,
        Instant occurredAt,
        Instant receivedAt,
        String currency,
        BigDecimal amount
    ) {}

    record BusinessKey(LocalDate date, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                total.add(other.total())
            );
        }
    }

    static Payment payment(
            String id, String occurred, String received,
            String amount) {
        Payment p = new Payment(
            id,
            Instant.parse(occurred),
            Instant.parse(received),
            "USD",
            new BigDecimal(amount)
        );
        validate(p);
        return p;
    }

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.eventId() == null || p.eventId().isBlank()
                || p.occurredAt() == null
                || p.receivedAt() == null
                || !"USD".equals(p.currency())
                || p.amount() == null
                || p.amount().scale() != 2
                || p.amount().signum() < 0) {
            throw new IllegalArgumentException("Invalid payment");
        }
    }

    static LocalDate businessDate(
            Instant time, ZoneId zone) {
        return time.atZone(zone).toLocalDate();
    }

    static Map<BusinessKey, Summary> summarize(
            List<Payment> payments, ZoneId zone) {
        return payments.stream().collect(Collectors.toMap(
            p -> new BusinessKey(
                businessDate(p.occurredAt(), zone),
                p.currency()),
            p -> new Summary(1L, p.amount()),
            Summary::merge
        ));
    }

    public static void main(String[] args) {
        List<Payment> input = List.of(
            payment("e-1", "2026-11-29T16:50:00Z",
                "2026-11-29T16:50:03Z", "10.00"),
            payment("e-2", "2026-11-29T16:59:59Z",
                "2026-11-29T17:00:20Z", "20.00"),
            payment("e-3", "2026-11-29T17:00:01Z",
                "2026-11-29T17:00:04Z", "5.00"),
            payment("e-4", "2026-11-29T16:58:00Z",
                "2026-11-29T17:12:00Z", "7.00")
        );

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Map<BusinessKey, Summary> result =
            summarize(input, zone);

        BusinessKey day29 =
            new BusinessKey(LocalDate.of(2026, 11, 29), "USD");
        BusinessKey day30 =
            new BusinessKey(LocalDate.of(2026, 11, 30), "USD");

        System.out.println(result.get(day29));
        // Summary[count=3, total=37.00]
        System.out.println(result.get(day30));
        // Summary[count=1, total=5.00]

        BigDecimal grandTotal = result.values().stream()
            .map(Summary::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println(grandTotal); // 42.00

        Duration delayE4 = Duration.between(
            input.get(3).occurredAt(),
            input.get(3).receivedAt());
        System.out.println(delayE4.toMinutes()); // 14

        Clock testingClock = Clock.fixed(
            Instant.parse("2026-11-29T17:15:00Z"),
            ZoneOffset.UTC);
        System.out.println(testingClock.instant());
        // 2026-11-29T17:15:00Z: worker processing time,
        // not used to alter businessDate.
    }
}
~~~

### 9.1. Key Takeaways from the Example

- `Instant` stores a point on the timeline and does not decide the reporting date by itself.
- `ZoneId` is passed explicitly from the contract instead of calling `ZoneId.systemDefault()`.
- `BusinessKey` includes **business date + currency** to avoid mixing currencies.
- `Collectors.toMap` merges daily count/sum without retaining a list of records per group.
- `Math.addExact` detects `long` overflow in counts; `BigDecimal` keeps decimal addition exact.
- `Duration.between(occurredAt,receivedAt)` measures observed delay, but **is not a framework's late-event classifier**.
- `Clock.fixed` enables reproducible tests; do not abuse it as a source of `occurredAt`.
- The example uses a small `List` and assumes deduplication is already complete; production needs cursors/partitions/state/checkpoints and a data error policy.

### 9.2. How Do Results Differ If Grouped by receivedAt?

With the data above, the Vietnam dates of `receivedAt` are:

- e-1 belongs to 29/11.
- e-2 belongs to 30/11.
- e-3 belongs to 30/11.
- e-4 belongs to 30/11.

When grouped by receipt time, the output becomes **29/11: 10.00 USD**, **30/11: 32.00 USD** — the grand total of 42.00 still matches, yet daily attribution is wrong. Tests that compare only the **grand total** cannot catch wrong-timestamp bugs; you must reconcile by **date, window, currency unit, and event set**.

## 10. Event-Time Windowing

A *window* aggregates events within a bounded range. Picking the wrong timestamp makes the entire window calculation wrong even if `SUM` is right.

### 10.1. 5-Minute Tumbling Window

A half-open window:

\[
W = [start,\ end)
\]

includes instant `start` and excludes the instant equal to `end`.

For example, window `[16:55:00Z, 17:00:00Z)` contains e-2 at 16:59:59Z and e-4 at 16:58Z. e-3 at 17:00:01Z belongs to the next window. If `receivedAt` were chosen, e-2 and e-4 would move into other windows.

For a fixed 300-second tumbling window, one way to determine UTC `windowStart`:

~~~java
import java.time.Instant;

static Instant fiveMinuteWindowStart(Instant eventTime) {
    long seconds = eventTime.getEpochSecond();
    long start = Math.multiplyExact(
        Math.floorDiv(seconds, 300L), 300L);
    return Instant.ofEpochSecond(start);
}

System.out.println(fiveMinuteWindowStart(
    Instant.parse("2026-11-29T16:59:59.999Z")));
// 2026-11-29T16:55:00Z

System.out.println(fiveMinuteWindowStart(
    Instant.parse("2026-11-29T17:00:00Z")));
// 2026-11-29T17:00:00Z
~~~

These are **fixed windows aligned to the UTC epoch**, not windows aligned to local opening or business hours in each timezone. For calendar-day windows or session/hopping windows, use the corresponding algorithm. `Math.floorDiv` handles pre-epoch timestamps better than integer division truncating toward zero.

### 10.2. Window Types

| Type | Event set | Characteristics |
| --- | --- | --- |
| **Tumbling** | Contiguous, non-overlapping intervals | Each event typically belongs to one window |
| **Hopping/sliding** | Overlapping intervals by size/slide | One event can belong to multiple windows |
| **Session** | Groups events by inactivity gap | Sessions can merge/split when late events arrive |
| **Calendar/day** | By business day/month in a zone | Watch out for DST, cutoffs, holidays |
| **Processing-time** | By worker processing time | Simple, but results are not reproducible under event time |

With hopping windows, a record may be assigned to multiple windows. During reconciliation, the sum of `count(window,key)` can exceed the original event count; check against **window assignments**, rather than mistaking them for duplicates.

### 10.3. Do Not Use Micro-Batches as Event-Time Boundaries

A micro-batch collecting messages **received** from 17:00 to 17:01 can include e-2 (occurred before 17:00) and e-3 (occurred after 17:00). One batch can span **multiple event-time windows**, and one event-time window can be updated across **multiple micro-batches**.

Calling Stream API `groupingBy` over a batch does not replace keyed window state in a continuous streaming system.

## 11. Watermarks, Allowed Lateness, and Late Events

**Event time** answers when the event occurred; a **watermark** is a progress mechanism/estimate used to decide when a window can be closed by policy. A watermark **is not a business timestamp field** on individual records.

A streaming system typically advances watermarks based on observed event times, allowable out-of-orderness, and partition states. An advancing watermark does not guarantee no older event will ever arrive again; it is a **framework and configuration-dependent processing assumption/commitment**.

### 11.1. Late-Event Example: e-4

e-4 occurred at 16:58Z, yet arrived at 17:12Z. It belongs to window `[16:55Z,17:00Z)`.

- If the watermark has not passed the framework's closing threshold, it can be added to the window state.
- If the window has already emitted a provisional result and the sink supports updates, a **correction/upsert/retraction** can be emitted per policy.
- If the window's state has already been purged and the source cannot re-supply context, side output or scheduled recomputation is required.
- If the contract drops overly late events, record metrics and log dropped records; do not publish figures as complete if they are incomplete.

**Allowed lateness** is interpreted differently across platforms, so consult your engine's actual contract; do not assume "receivedAt − occurredAt exceeds N minutes ⇒ always drop" across all frameworks.

### 11.2. State TTL Does Not Imply the Window Is Completely Correct

TTL helps free state by key/window, but if evicted before late corrections or the replay horizon ends, results can suffer missing data or double counting. You must align:

- Event-time watermarks and allowed lateness.
- State TTL, broker retention, and checkpoints/changelogs.
- Sink correction and retraction contracts.
- The cutoff deadline for accepting edits to closed periods.
- A deduplication horizon separate from window state.

Do not call `Instant.now()` during replay to determine window keys for historical events; it will shift groupings between runs.

### 11.3. Event-Time Order Is Not Necessarily Update Order

A CDC UPDATE committed today may **modify the eventTime of yesterday's order**. Picking the "latest record" via `max(eventTime)` can discard a newer update whose event time is older. To pick an entity's latest state, use **source revision/commit order** within the guaranteed domain; to aggregate daily revenue, use the **event time/effective business time** of the accepted state.

These are two independent comparisons: **selecting the right version** and **allocating to the right period**.

## 12. Timestamps in CDC, INSERT/UPDATE/DELETE, and Corrections

In incremental processing, a change event might look like:

~~~text
entityId = order-17
operation = UPDATE
sourceRevision = 3
sourceCommitAt = 2026-11-30T02:00:00Z
before.occurredAt = 2026-11-29T16:59:59Z
after.occurredAt  = 2026-11-29T17:00:01Z
~~~

Although the UPDATE committed on 30/11 UTC, it shifts the business time from before midnight in Vietnam to after midnight in Vietnam.

If the order belongs to a revenue group keyed by `(customerId,currency,businessDate)`:

1. Use **revision/commit order** to accept the authoritative UPDATE.
2. Retract the contribution from `businessDate(before.occurredAt)`.
3. Add the contribution to `businessDate(after.occurredAt)`.
4. Write the correction/outbox and checkpoint safely.
5. If the old period was already published, perform a retraction or emit a new report version per policy.

Do not use `sourceCommitAt` as `businessDate` unless the report **is defined as revenue by commit/posting date**. For DELETE, you may need `before` or prior state to know which window/group to retract from; `deletedAt` alone is not necessarily enough.

### 12.1. Source Transaction Time and Log Position

If you need to reconstruct change order when two records share the same `sourceCommitAt`, you must have an appropriate **source revision, transaction sequence, or log position**. Timestamps have finite precision and multiple transactions can share the same timestamp; comparing timestamps alone does not yield a total order.

Across different log partitions, do not construct a global order solely from offsets. If cross-table consistency is needed, handle transaction boundaries/source snapshots according to your CDC system's capabilities.

## 13. Valid Time and Temporal Joins

A price table may contain multiple versions:

| productId | price (USD) | validFrom (UTC) | validTo (UTC) |
| --- | ---: | --- | --- |
| p-1 | 10.00 | 2026-11-01T00:00Z | 2026-11-29T17:00Z |
| p-1 | 12.00 | 2026-11-29T17:00Z | 2026-12-15T00:00Z |

A transaction for p-1 occurring at `2026-11-29T16:59:59Z` should apply price **10.00** under the example contract; one occurring at `17:00:00Z` should apply **12.00**. When the transaction arrives at the pipeline does not change when the price was effective.

Temporal join condition:

\[
validFrom \le occurredAt < validTo.
\]

Can be implemented with `Instant`:

~~~java
import java.time.Instant;

static boolean validAt(
        Instant occurredAt, Instant validFrom, Instant validTo) {
    return !occurredAt.isBefore(validFrom)
        && occurredAt.isBefore(validTo);
}
~~~

Policies are required when:

- No effective version exists: explicit reject/quarantine/fallback.
- Two versions are simultaneously effective: flag reference-data error or tie-break per contract.
- `validTo` is open-ended: use null or a carefully defined sentinel, never guess.
- Historical prices are corrected later: select by *valid time* and *recorded/system time* when reproducing historical reports.

### 13.1. Bitemporal: When Was It Effective vs. When Did the System Know?

**Bitemporal** data has two dimensions:

- **Valid time:** when was the price effective for transactions?
- **System/recorded time:** when did the system record this price version?

The question "what price do we now know was correct on 29/11?" differs from "on 29/11, what price did the system believe was correct?". Answering both requires storing effective intervals and recording history, not just the latest `updatedAt`.

A reproduced report run may need an **old reference snapshot** to explain past figures, or a corrected reference to compute a new correction. That is a RunSpec/policy decision, not a simple join.

## 14. Batch: Snapshots, Replay, and Immutable Reporting Dates

Batch jobs typically read finite datasets and may retry on failure. If each retry calls `Instant.now()` to compute dates, the same record can be assigned to different days between attempt 1 and attempt 2.

### 14.1. Pinning Factors That Affect Results

A run should persist:

~~~text
jobId = daily-revenue
runId = run-2026-11-29-v1
inputSnapshotId = payments-s42
eventTimeField = occurredAt
businessTimeZone = Asia/Ho_Chi_Minh
businessCutoff = 00:00
businessTimePolicyVersion = v1
schemaVersion = payment-event-v2
referenceSnapshot = pricing-s11
outputVersion = report-v1
~~~

To retry the **same run**, keep every factor that affects grouping and windowing fixed. Changing zone from UTC to Vietnam, swapping `occurredAt` for `receivedAt`, or changing cutoff from 00:00 to 06:00 **changes the meaning of the result**; normally this requires a new run, comparison, and publishing a new version.

### 14.2. Do Not Derive BusinessDate from Filenames That Represent Ingest Dates

A file named `events_received_2026-11-30.csv` can contain late transactions that occurred on 29/11. Do not assign every record in this file to `businessDate=2026-11-30` if the report uses event time. Filenames or ingest partitions reflect transport scope only; `businessDate` must be derived from the authoritative field and policy.

### 14.3. Reproducibility Contract

Store raw timestamps and parser/zone/cutoff versions, and reconcile results against the same source snapshot. For DST regions, record the **policy version and tzdb/runtime info when historical reproduction is needed**, since timezone rules can be updated. When doing a full backfill under new rules, distinguish replacement snapshots from incremental deltas to avoid double-counting.

## 15. Streaming: Where Is Processing Time Used?

**Processing time is not useless.** It is appropriate for technical decisions that must rely on the worker's clock:

- Flushing a buffer after `maxWait` from when the first element enters.
- Setting timeouts for HTTP/database calls.
- Monitoring queueing latency and throughput.
- Assessing consumer lag alongside appropriate source markers.
- Granting technical leases via a distributed system's time mechanism.
- Tracking checkpoint age or time since last processed event.

However, for **SLAs based on customer payment time** or event-time reporting, processing time must not replace `occurredAt`. When workers restart or face backpressure, the same event is processed at a different time; reports grouped by processing time will shift accordingly.

### 15.1. Using a Monotonic Clock to Measure Processing Intervals

Within a single JVM, `System.nanoTime()` is suitable for measuring relative **elapsed durations**, rather than subtracting two `Instant.now()` calls when wall clocks may be adjusted by NTP.

~~~java
long started = System.nanoTime();
try {
    // Perform an operation to be measured.
} finally {
    long elapsedNanos = System.nanoTime() - started;
    System.out.println(elapsedNanos);
}
~~~

`nanoTime()` is not a Unix epoch timestamp and must not be stored as `occurredAt`, `processedAt`, or compared across two JVMs. Only differences between values captured within the same measurement scope carry duration meaning; for very long intervals, API assumptions and overflow must still be considered.

### 15.2. Distinguishing Latency Types

~~~text
source_to_ingest = receivedAt - occurredAt
ingest_to_process = processedAt - receivedAt
end_to_end = committedAtSink - occurredAt
processing_duration = monotonic end - monotonic start
~~~

Differences based on timestamps from **multiple systems** can be negative if clocks are unsynchronized or sources emit future event times. Do not clamp negative latencies to 0 and pretend there is no error; maintain separate clock-skew/data-quality metrics.

For processing duration, do not label a `Duration` metric in seconds if it actually records nanos/millis; every metric must publish its unit.

## 16. Common Practical Mistakes

**Using `LocalDateTime.now()` for event time.** It measures when the worker ran, depends on default zone, and prevents reproducible reports on retry.

**Grouping by UTC calendar date when the contract uses Vietnam dates.** UTC events at 16:59:59 and 17:00:01 share the same UTC day yet fall on two different Vietnam dates.

**Treating `receivedAt` as `occurredAt`.** Delayed data shifts into a newer day/window, distorting temporal distribution.

**Using `MAX(eventTime)` to choose the latest UPDATE.** A newer correction can alter data with an older event time; use revision/commit order.

**Stripping offsets and parsing `LocalDateTime`.** Loses the actual timeline instant and triggers DST/zone bugs.

**Reading epoch seconds as milliseconds.** Same integer, decades apart in time.

**Silently reducing precision.** Two events nanoseconds apart collide in the same millisecond and appear duplicated or reordered.

**Computing dates using `ZoneId.systemDefault()`.** Workers in environments with different default zones produce different outputs.

**Assuming every day has exactly 24 hours.** Fails in DST regions and non-UTC calendars.

**Using `Duration.ofDays(1)` for every business day.** A local calendar day may not span 24 hours; use `startOfDay` with zone/cutoff.

**Treating watermarks as guarantees no late events remain.** Late events can still arrive; correction/side-output paths are mandatory.

**Using TTL as a late-event policy.** Early eviction loses state or causes replays to be recounted.

**Checking only the grand total.** Sums can still balance while daily or window allocations are wrong; reconcile by time key.

**Not versioning business clock policy.** Changing cutoff or timezone without backfilling yields inconsistent reports.

## 17. Test Matrix for Timestamp Selection

| Test | Condition | Expected outcome |
| --- | --- | --- |
| T01 | Event has different UTC timestamp and `receivedAt` | `BusinessDate` comes from the declared field |
| T02 | `2026-11-29T16:59:59Z` in VN | BusinessDate = 29/11 |
| T03 | `2026-11-29T17:00:01Z` in VN | BusinessDate = 30/11 |
| T04 | Event e-4 arrives 14 minutes late | Assigned event-date 29/11; late handling follows watermark |
| T05 | Four sample events | By `occurredAt`: day 29 sums 37.00, day 30 sums 5.00 |
| T06 | Erroneously grouped by `receivedAt` | Test catches 10.00/32.00 split differing from truth |
| T07 | Local business cutoff 06:00 | 02:00 on day 30 belongs to `businessDate` 29 |
| T08 | Event exactly at cutoff | Belongs to new day when contract uses `[cutoff, nextCutoff)` |
| T09 | A `LocalDateTime` in a DST gap | Detects 0 valid offsets / applies policy |
| T10 | A `LocalDateTime` in a DST overlap | Detects 2 valid offsets / does not guess arbitrarily |
| T11 | Full day in New York during DST | Range determined by `startOfDay(zone)`, not fixed 24h |
| T12 | ISO timestamp `Z` vs equivalent `+07:00` | Parses to the exact same `Instant` |
| T13 | Epoch seconds parsed as millis | Unit/schema validation catches the error |
| T14 | Epoch micros = -1 | Result `1969-12-31T23:59:59.999999Z` |
| T15 | Precision reduction nanos → millis | Clear truncation/rounding rule; not used as ID if insufficient |
| T16 | Null or unparseable timestamp | Reject/quarantine per policy, no silent `now()` fallback |
| T17 | Future event time due to clock skew | Range/source-quality check catches it |
| T18 | CDC modifies entity's `occurredAt` | Retract old group and apply new group |
| T19 | Newer UPDATE with older `eventTime` | Selects version by revision, not max `eventTime` |
| T20 | Two changes share commit timestamp | Uses source sequence/position when ordering is needed |
| T21 | Temporal price join at `validTo`/`validFrom` boundary | `[validFrom,validTo)` boundary is exact |
| T22 | Price table has two overlapping versions | Flags conflict or applies authoritative rule |
| T23 | Hopping window | Reconciles by assignment count, not unique input count |
| T24 | Late event after window closes | Correction/side output per contract, no silent loss |
| T25 | Restart/replay with same input and RunSpec | Grouping date / windows remain unchanged |
| T26 | Timezone/cutoff change | Creates new policy version/run; tests before/after reports |
| T27 | Two workers have different system default timezones | Identical results because `ZoneId` is passed explicitly |
| T28 | `System.nanoTime()` used as epoch timestamp | Test/code review rejects wrong unit and meaning |
| T29 | Multi-currency input | Does not sum different currencies together |
| T30 | Source snapshot and live stream overlap | Dedup and reconciliation avoid double-counting by day |

### 17.1. Reconciliation Invariants

If each valid deduplicated event belongs to **exactly one businessDate** and one currency:

\[
N_{\text{validUnique}}
= \sum_{day,currency} count(day,currency).
\]

Within the same currency:

\[
\sum_{event \in ValidUnique} amount(event)
= \sum_{day} total(day,currency).
\]

Both invariants can still hold even if the wrong timestamp was chosen for daily allocation. Therefore, add **daily/window allocation reconciliation**, boundary events, and late corrections.

If an event belongs to multiple hopping windows, `sum(count)` must match **event-window assignments**. If refunds/corrections exist, define signed amounts and the corresponding active snapshot scope.

## 18. Practice Exercise: Payments, Price Lists, and Posting Dates

A commercial system has:

- A payment topic containing `eventId`, `paidAt`, `receivedAt`, `postedAt`, `customerId`, `amount`, `currency`.
- Order CDC containing revision, source commit position, and `before/after`.
- A price table with `validFrom/validTo` and correction history.
- A dashboard showing revenue by **customer payment date** and an accounting report by **posting date**.
- A domestic source using `Asia/Ho_Chi_Minh` and an international source using a DST-observing zone.
- Events can arrive 20 minutes late, workers can restart, and backfills run concurrently.

**Requirements:**

1. Write a data contract for every timestamp; specify source, Java type, units, timezone, null policy, and reliability.
2. Choose timestamps for both reports and explain why they diverge for payments near midnight.
3. Implement `businessDate(Instant,ZoneId,cutoff)`; add DST/calendar policy logic.
4. Group revenue using `Collectors.toMap` or `groupingBy` with `BigDecimal`, keeping currency in the key.
5. Compute source-to-ingest and ingest-to-process delays, stating the effect of clock skew.
6. Choose a 5-minute event-time window and explain late events entering closed windows.
7. Design a temporal join to the price table on `paidAt` and `validFrom/validTo`.
8. Use CDC revision/commit sequence to pick the latest state instead of `MAX(paidAt)`.
9. When an UPDATE shifts time from an old date to a new date, design retraction and an idempotent sink.
10. Test replaying the same snapshot after changing the runtime timezone: results must remain stable thanks to RunSpec.
11. Design a dashboard for late events, watermark lag, timestamp parse errors, clock skew, and daily mismatches.
12. Propose a backfill/versioning plan when the business changes cutoff from 00:00 to 06:00.

**Solution hints:** use `Instant` for timeline instants, `ZoneId` and a business calendar to compute dates, and `LocalDate` for posting dates if supplied directly by the source. For joins, use the price table's effective time; for deciding which UPDATE is latest, use source revision/sequence. Reconcile by snapshot, currency, date, and window; store raw timestamps alongside policy versions for reproducibility.

### 18.1. Mini Java Exercise

Using `BusinessTimestampExample`:

1. Add `e-5` occurring at `2026-11-29T16:59:59.999Z`, amount `2.50`: day 29 increases to 39.50 USD.
2. Add a duplicate `e-5` and deduplicate before grouping: the total does not increase a second time.
3. Compute `windowStart` for e-2/e-4; explain why both fall in `[16:55Z,17:00Z)`.
4. Compute totals by `receivedAt` and compare with `occurredAt` to detect day misalignment.
5. Change business cutoff from 00:00 to 06:00 and verify group shifts; record `policyVersion`.
6. Write tests for DST gap/overlap using `ZoneRules.getValidOffsets`.
7. Simulate a correction moving e-3's `occurredAt` to 16:59Z; design retract/re-add so each group is updated once.

## 19. Production Readiness Checklist for Timestamps

- [ ] Each time field has a clear **business meaning**, source of truth, and unit/precision.
- [ ] Event, ingestion, processing, source commit, effective, and business dates are separated as needed.
- [ ] No zoneless `LocalDateTime` is used to represent an instant that occurred.
- [ ] `ZoneId`, cutoff, business calendar, and policy version are explicitly defined.
- [ ] Numeric timestamps have schema units: seconds, millis, micros, or nanos; no digit-length heuristics.
- [ ] Parsers check null, invalid format, clock skew, valid range, and precision.
- [ ] Tests cover date boundaries, cutoffs, DST gaps/overlaps, and events near window edges.
- [ ] Windows clearly define event time vs. processing time, and tumbling/hopping/session/calendar type.
- [ ] Watermark, allowed lateness, state TTL, and corrections are designed consistently.
- [ ] CDC selects revision/commit order within source scope, not just max event time.
- [ ] Temporal joins use valid time / appropriate reference snapshots and handle overlaps/gaps.
- [ ] Batch retries/replays pin snapshot and timezone/cutoff/policy versions rather than arbitrary wall clock.
- [ ] Business results are separated from technical metrics and processing timers.
- [ ] Reconciliation checks by date/window/currency, not just grand total.
- [ ] Monitoring covers watermark lag, late-event volume, source clock skew, timestamp parse errors, and correction counts.

**Conclusion:** In DATA_PROCESSING, choosing the right timestamp means choosing the **business semantics**, not just parsing a date-time string. `occurredAt` serves occurrence-time analysis, `receivedAt` and `processedAt` serve operational observability, source revision/commit order serves change processing, `validFrom/validTo` serves temporal joins, and `businessDate` requires versioned timezone and cutoff rules. Combining Java `java.time`, Collections, and Stream API with event-time windows, watermarks, checkpoints, corrections, and reconciliation yields batch, streaming, and distributed pipelines that are consistent, reproducible, and faithful to the business question.
