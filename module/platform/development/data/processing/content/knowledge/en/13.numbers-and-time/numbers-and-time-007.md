# Distinguishing Absolute Instants, Local Time, and Time Zones

> **Numbers and Time · DATA_PROCESSING** — In a pipeline performing normalization, filtering, transformation, joining, grouping, and aggregation, time is not merely a display string. **The same absolute instant can be represented by many different local times**, while a single local time does not necessarily identify a unique instant. Confusing `Instant`, `LocalDateTime`, UTC offsets, and regional time zones can corrupt daily reports, temporal joins, streaming windows, and data replays. This lesson establishes a temporal contract and implements it using Java 17 Collections/Stream API, then connects it to batch, streaming, and distributed processing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish an **absolute point in time** (*instant*), **local calendar date-time**, **UTC offset**, and **rule-based time zone**.
2. Choose properly among `Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime`, `ZoneId`, and `Duration` in Java.
3. Parse timestamps with offsets into a definite instant; convert to business dates in a specified time zone without relying on the machine's default time zone.
4. Detect **nonexistent or ambiguous local times** caused by Daylight Saving Time (*DST gap/overlap*) and design handling policies.
5. Group, filter, join, or window timestamps along exact boundaries; distinguish **event time**, **ingestion time**, and **processing time**.
6. Verify results with near-midnight data, multi-offset timestamps, late/duplicate records, batch, streaming, and distributed execution.

## 2. Three Concepts That Must Stay Separate

### 2.1. Absolute Point in Time (*Instant*)

`Instant` represents **a single point on the UTC timeline**, for example:

```text
2026-11-01T17:10:00Z
```

The `Z` indicator denotes offset `+00:00` (UTC). This is the exact same point in time as:

```text
2026-11-02T00:10:00+07:00
```

Both parse to equal `Instant` values. If a pipeline treats them as verbatim strings, they differ; if comparing **points in time**, they are identical.

**Important:** `Instant` does not retain the source string, original offset, or sender's time zone name. Whenever source representation must be proven, store the raw timestamp or corresponding metadata.

### 2.2. Local Date and Time (*local date-time*)

`LocalDateTime` describes a **wall-clock time and calendar date**, for example:

```text
2026-11-02T00:10:00
```

This value has **no offset and no time zone name**. It does not tell you whether 00:10 is in Vietnam, New York, or a system on a private clock. Hence **a unique `Instant` cannot be inferred** from `LocalDateTime` alone.

Similarly, `LocalDate` is only a calendar date (`2026-11-02`), and `LocalTime` is only a wall-clock time (`00:10`). These types fit **schedules, opening hours, and business dates** where local semantics are contracted, but do not by themselves represent absolute instants.

### 2.3. UTC Offset Differs from Regional Time Zone

An **offset** is the difference from UTC at a given moment, such as `+07:00` or `-04:00`. A **regional time zone** is a set of rules that can change across dates, history, and policy, such as `Asia/Ho_Chi_Minh` or `America/New_York`.

- `+07:00` **does not uniquely identify** a region. Multiple places can share the same offset at a given time.
- `America/New_York` can apply `-05:00` or `-04:00` depending on date and DST rules.
- `Asia/Ho_Chi_Minh` is a region identifier; for the 2026 dates used in our examples, its offset is `+07:00`.
- Pinning `ZoneOffset.ofHours(7)` can work for data declaring a fixed offset, yet does not replace `ZoneId` when **historical/future regional rules** must apply.

**Conclusion:** an offset lets you derive `Instant` given a date-time; a region lets you derive the **applicable offset at that moment**, though a local time within a region can still be nonexistent or ambiguous.

## 3. Essential Temporal Types in Java

| Type | What Does It Retain? | What Does It Omit? | Used For |
|---|---|---|---|
| `Instant` | UTC timeline instant up to nanosecond precision per API model | Region name, original offset, source format | Event time, chronological ordering, absolute intervals |
| `LocalDate` | Calendar year–month–day | Time of day, offset, zone | Business date, daily grouping |
| `LocalTime` | Hour–minute–second/nano | Date, offset, zone | Wall-clock opening hours |
| `LocalDateTime` | Wall-clock date and time | Offset, zone | Local appointment times, source inputs lacking zone |
| `OffsetDateTime` | Local date-time + concrete offset | Regional rules such as DST | Reading timestamps with `Z` or `+07:00` |
| `ZonedDateTime` | Date-time, regional zone, and rule-resolved offset | Verbatim source string | Display, scheduling, regional date conversion |
| `ZoneOffset` | Concrete offset from UTC | Historical/future regional rules | Parsing or expressing fixed offsets |
| `ZoneId` | Region identifier or offset zone | A concrete instant | Reporting zone selection, regional scheduling |
| `Duration` | Time span in seconds/nanos | Calendar months or local days | Latency measurement, absolute intervals |
| `Period` | Calendar years/months/days | Fixed second count | Adding "one month" or "one calendar day" |

`java.time` separates these meanings into distinct types to avoid using a single `Date`/string for every question. **Choose types by business semantics**, not merely by input format.

### 3.1. Basic Conversions

```java
import java.time.*;

Instant instant = Instant.parse("2026-11-01T17:10:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime localView = instant.atZone(businessZone);
LocalDate businessDate = localView.toLocalDate();
// localView: 2026-11-02T00:10+07:00[Asia/Ho_Chi_Minh]
// businessDate: 2026-11-02

OffsetDateTime fromSource =
    OffsetDateTime.parse("2026-11-02T00:10:00+07:00");
boolean sameInstant = fromSource.toInstant().equals(instant); // true
```

`atZone(...)` does not shift the event to another instant; it **expresses the same `Instant` on a region's clock**. `toLocalDate()` drops time-of-day; use it as a **daily group key** only after selecting the right `ZoneId`.

### 3.2. `withZoneSameInstant` vs. `withZoneSameLocal`

For `ZonedDateTime`:

- `withZoneSameInstant(newZone)`: **preserves the instant**, changes display to the new zone.
- `withZoneSameLocal(newZone)`: keeps **local date and wall time** and re-resolves in another zone; **the instant usually changes**.

```java
ZonedDateTime hcm = ZonedDateTime.of(
    2026, 11, 2, 0, 10, 0, 0,
    ZoneId.of("Asia/Ho_Chi_Minh")
);

ZonedDateTime utcView = hcm.withZoneSameInstant(ZoneOffset.UTC);
// utcView: 2026-11-01T17:10Z

ZonedDateTime differentMoment =
    hcm.withZoneSameLocal(ZoneOffset.UTC);
// differentMoment: 2026-11-02T00:10Z (differs from original Instant)
```

When converting transaction timestamps across zones, you almost always want to **preserve the `Instant`**, not force wall-clock numbers to remain identical.

## 4. Reading and Normalizing Timestamps at the Source Boundary

A pipeline may ingest JSON, CSV, databases, or event brokers. The source contract must state:

| Item | Decision Required |
|---|---|
| **Format** | ISO-8601 with offset, numeric epoch, or local string in a defined pattern? |
| **Unit** | Epoch **seconds**, **milliseconds**, or micro/nanoseconds? |
| **Source timezone** | Does the timestamp carry `Z`/offset? If not, which region is specified by the source? |
| **Precision** | Round/truncate to seconds, milliseconds, microseconds, or nanoseconds? |
| **Required fields** | Is `occurredAt` used as event time while `receivedAt` is system-added ingestion metadata? |
| **Bad data** | Should missing offsets, nonexistent times, or invalid strings be quarantined or resolved by explicit policy? |
| **Versioning** | Are format, default zone, or parse rule changes versioned? |

### 4.1. Timestamps with Offsets Identify an Instant

```java
Instant a = OffsetDateTime
    .parse("2026-11-01T17:10:00Z")
    .toInstant();

Instant b = OffsetDateTime
    .parse("2026-11-02T00:10:00+07:00")
    .toInstant();

System.out.println(a.equals(b)); // true
```

`OffsetDateTime.parse` fits when the source guarantees an **ISO-8601 timestamp with offset**. If a source sends `2026-11-02T00:10:00` without an offset, do not guess it as UTC. Require the source to supply it or apply the **region specified in the contract**, then also handle ambiguous local times.

### 4.2. Epoch: Seconds Differ from Milliseconds

```java
long seconds = 0L;
long milliseconds = 0L;

Instant a = Instant.ofEpochSecond(seconds);
Instant b = Instant.ofEpochMilli(milliseconds);
// Both are 1970-01-01T00:00:00Z only because both source values are 0.
```

For non-zero values, mixing up `ofEpochSecond` and `ofEpochMilli` produces timestamps wildly far from expectations. **Never guess epoch units by digit count** when a schema can specify them; sources vary in timestamp range and precision.

In JSON, use names/definitions such as `occurredAtEpochMillis` or formal schema contracts to prevent ambiguity. For large epoch integers, check `long` bounds and target storage capabilities.

### 4.3. Keep the Raw Value When Auditability Is Needed

After parsing:

```text
Raw:    "2026-11-02T00:10:00+07:00"
Parsed: Instant("2026-11-01T17:10:00Z")
```

Although the **exact instant** is preserved, an `Instant` alone cannot tell you whether the raw input was `+07:00`, `Z`, or had a different number of fractional digits. When reconciliation/audit requires source proof, store `sourceTimestampText` or a reference to the raw record and `schemaVersion`.

## 5. Daylight Saving Time: Local Time Is Not Always Unambiguous

A region can change its offset due to DST rules or policy updates. In `America/New_York` in 2026:

- On **2026-03-08**, clocks jump from around **01:59:59** to **03:00:00**; local time `02:30` **does not exist** (*gap*).
- On **2026-11-01**, clocks fall back from around **02:00** to **01:00**; local time `01:30` occurs **twice** (*overlap*), corresponding to `-04:00` and `-05:00`.

```java
import java.time.*;
import java.util.List;

ZoneId ny = ZoneId.of("America/New_York");

LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);
List<ZoneOffset> gapOffsets =
    ny.getRules().getValidOffsets(gap); // []: no valid time

LocalDateTime overlap = LocalDateTime.of(2026, 11, 1, 1, 30);
List<ZoneOffset> overlapOffsets =
    ny.getRules().getValidOffsets(overlap);
// Typically 2 offsets: -04:00 and -05:00.
```

**Do not treat `LocalDateTime.atZone(zone)` as a strict validator:** on a gap, the API **pushes the time forward to the next valid instant**; on an overlap, it picks an offset by default rule. When business logic requires accurate appointments, reconciliation, or billing, inspect `getValidOffsets`:

- `size() == 1`: the local time uniquely determines one offset in the zone.
- `size() == 0`: time **does not exist**; reject or prompt/apply a documented shift policy.
- `size() == 2`: time is **ambiguous**; require a source-supplied offset or a published earlier/later choice policy.

In a region without DST at the time considered, most local times have one offset, yet never write logic assuming **all regions and all years behave that way**. Furthermore, the time zone database (*tzdb*) can be updated when historical/policy rules change; control environment versions when strict reproducibility is required.

### 5.1. "Two Hours on the Clock" Can Be Just One Real Hour

```java
Instant before = OffsetDateTime
    .parse("2026-03-08T01:30:00-05:00")
    .toInstant();

Instant after = OffsetDateTime
    .parse("2026-03-08T03:30:00-04:00")
    .toInstant();

long elapsedMinutes = Duration.between(before, after).toMinutes();
// elapsedMinutes = 60, not 120.
```

`Duration` measures **real elapsed time**, unlike subtracting two local wall-clock values. SLA, latency, and throughput reports usually need `Duration.between(instants)`. Reporting "per calendar day" or shift schedules may require different day/zone semantics.

## 6. A Local Day Does Not Default to 24 Absolute Hours

In a zone with offset transitions, the span from **start of one calendar day to start of the next calendar day** can be 23, 24, or 25 hours, depending on the date and historical rules.

For business date `d` and `ZoneId zone`, construct a **half-open** interval `[start, end)`:

```java
static Instant dayStart(LocalDate date, ZoneId zone) {
    return date.atStartOfDay(zone).toInstant();
}

LocalDate day = LocalDate.of(2026, 11, 2);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = dayStart(day, zone);
Instant end = dayStart(day.plusDays(1), zone);
// start = 2026-11-01T17:00:00Z
// end   = 2026-11-02T17:00:00Z

boolean inBusinessDay =
    !eventTime.isBefore(start) && eventTime.isBefore(end);
```

Half-open intervals help prevent:

- Counting an event at exact midnight in **both days**.
- Using `23:59:59.999` and missing data with micro/nanosecond precision.
- Blindly adding `Duration.ofHours(24)` for local days in DST zones.
- Using UTC dates when business logic requires regional dates.

**Note:** in this snippet `eventTime` is an `Instant` variable available in the calling scope. Across a dataset, every element must be compared against the same resolved `start` and `end`.

### 6.1. Filter by Absolute Interval or by Local Date?

These two approaches are equivalent **provided** they share the same zone and date:

1. Convert each `Instant` to `LocalDate` in the zone, then compare with the reporting date.
2. Convert the zone's day boundaries into two `Instant` bounds, then filter `start ≤ instant < end`.

Approach (2) is often convenient for databases indexed on absolute timestamps. However, for reports per **customer across different time zones**, pick the zone per customer/record and record the zone snapshot rather than applying one `ZoneId.systemDefault()` system-wide.

## 7. Event Time, Ingestion Time, and Processing Time

In data systems, three timestamps carry distinct meanings:

| Timestamp | Created By | Question Answered | Risk If Confused |
|---|---|---|---|
| **Event time** (`occurredAt`) | Business domain, device, or producer | When did the transaction occur? | Source clocks may drift; events arrive late |
| **Ingestion time** (`receivedAt`) | Ingestion system / broker | When did the system first receive it? | Not when the transaction occurred |
| **Processing time** (`processedAt`) | Running operator | When did the program process it? | Depends on load, queues, retries, rerun timing |

Example transaction:

```text
occurredAt  = 2026-11-01T16:59:00Z
receivedAt  = 2026-11-01T17:02:00Z
processedAt = 2026-11-01T17:08:00Z
```

In `Asia/Ho_Chi_Minh`:

- **Event time** date is **2026-11-01** (23:59 local).
- **Ingestion time** date is **2026-11-02** (00:02).
- **Processing time** date is also **2026-11-02** (00:08).

If reporting revenue by **sales date**, using processing time misclassifies the order into the next day. If reporting system load by **ingestion hour**, ingestion time may be the right choice. **No single timestamp is "right for every problem"**; document the metric definition.

### 7.1. Latency and Out-of-Order Data

Ingestion lag can be computed as:

\[
\mathrm{ingestLag}=\mathrm{receivedAt}-\mathrm{occurredAt}.
\]

Processing lag:

\[
\mathrm{processingLag}=\mathrm{processedAt}-\mathrm{receivedAt}.
\]

Subtractions use `Duration.between(Instant,Instant)`. When system clocks are unsynchronized, lag can be negative; that **does not mean a transaction traveled backward in time**, rather it can reflect bad source timestamps, clock skew, or records written under different rules. Set monitoring thresholds and error classifications instead of silently patching values.

## 8. Java 17: Normalize Instants Then Group Revenue by Business Date

Complete example using `java.time`, Collections, and the Stream API to compute **`PAID` order revenue by local date in `Asia/Ho_Chi_Minh` and region**. Source timestamps **must contain a UTC offset**. Records missing an offset are rejected; an `eventId` redelivered with two different offset representations that resolve to the **same `Instant`** is treated as a duplicate if all other normalized fields match.

**Data contract:**

1. `eventId`, `orderId`, and `customerId` are required; codes are `strip()`ped and uppercased via `Locale.ROOT`.
2. `amountText` is a positive integer VND amount; stored as `BigDecimal` in the example.
3. `status` is `PAID` or `CANCELLED`; `CANCELLED` orders are valid but excluded from revenue.
4. `occurredAtText` must be an ISO timestamp with offset (`Z` or `±HH:MM`); parsed with `OffsetDateTime.parse(...).toInstant()`.
5. Deduplicate by normalized `eventId`. Same ID with a different parsed `Event` is a **conflict that must be blocked**, not arbitrarily resolved.
6. Inner join customer → region on snapshot `C01→North`, `C02→South`; orders missing a region are counted separately and excluded from the report.
7. Business date is derived **from `Instant` and `ZoneId.of("Asia/Ho_Chi_Minh")`**, never sliced from the source timestamp string.

### 8.1. Pipeline Diagram

```mermaid
flowchart LR
    A["RawEvent<br/>timestamp with offset"] --> B["Parse OffsetDateTime<br/>→ Instant + validate"]
    B -->|Bad/missing offset| E["Rejected + error code"]
    B --> C["Dedup by eventId<br/>compare normalized payload"]
    C -->|Redelivery| D["Duplicate counter"]
    C -->|ID conflict| X["Block/quarantine for investigation"]
    C --> F["Filter PAID status"]
    F --> G["Join region"]
    G -->|Missing reference| U["Unmatched counter"]
    G --> H["Instant.atZone(reportingZone)<br/>→ LocalDate"]
    H --> I["Group (day, region)<br/>SUM(amount), COUNT"]
    I --> J["Reconcile row counts, revenue"]
```

### 8.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class TimeAwareProcessingDemo {
    record RawEvent(
        String eventId, String orderId, String customerId,
        String amountText, String statusText, String occurredAtText
    ) {}

    enum Status { PAID, CANCELLED }

    record Event(
        String eventId, String orderId, String customerId,
        BigDecimal amount, Status status, Instant occurredAt
    ) {}

    record Enriched(Event event, String region) {}
    record GroupKey(LocalDate day, String region) {}

    record Totals(long orderCount, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.orderCount(), b.orderCount()),
                a.revenue().add(b.revenue()));
        }
    }

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event) implements ParseResult {}
    record Rejected(String eventId, String reason) implements ParseResult {}

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");

        String id = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Rejected(id, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null || raw.amountText().isBlank())
            return new Rejected(id, "MISSING_AMOUNT");

        String amountText = raw.amountText().strip();
        if (!amountText.matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");
        BigDecimal amount = new BigDecimal(amountText);
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null ||
                raw.occurredAtText().isBlank())
            return new Rejected(id, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime
                .parse(raw.occurredAtText().strip())
                .toInstant();
            return new Accepted(new Event(
                id, orderId, customerId, amount,
                Status.valueOf(status), occurredAt));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String eventId, String orderId, String customerId,
        String amount, String status, String occurredAt
    ) {
        return new RawEvent(
            eventId, orderId, customerId, amount, status, occurredAt);
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            row("E01", "O101", "C01", "100000", "PAID",
                "2026-11-01T16:50:00Z"),
            row("E02", "O102", "C02", "80000", "PAID",
                "2026-11-01T17:10:00Z"),
            row("E03", "O103", "C01", "60000", "PAID",
                "2026-11-02T00:25:00+07:00"),
            row("E04", "O104", "C99", "30000", "PAID",
                "2026-11-01T18:00:00Z"),
            row("E05", "O105", "C01", "50000", "CANCELLED",
                "2026-11-01T16:40:00Z"),
            row("E06", "O106", "C02", "40000", "PAID",
                "2026-11-02T01:10:00"),
            row("E07", "O107", "C02", "20000", "PAID",
                "2026-11-01T23:45:00+07:00"),
            row(" E02 ", "O102", "C02", "80000", " paid ",
                "2026-11-02T00:10:00+07:00")
        );

        Map<String, String> regionByCustomer =
            Map.of("C01", "North", "C02", "South");
        ZoneId reportingZone = ZoneId.of("Asia/Ho_Chi_Minh");

        List<ParseResult> parsed = input.stream()
            .map(TimeAwareProcessingDemo::parse)
            .toList();

        List<Rejected> rejected = parsed.stream()
            .filter(value -> value instanceof Rejected)
            .map(value -> (Rejected) value)
            .toList();

        List<Event> valid = parsed.stream()
            .filter(value -> value instanceof Accepted)
            .map(value -> ((Accepted) value).event())
            .toList();

        Map<String, Event> uniqueEvents = new LinkedHashMap<>();
        int duplicates = 0;
        for (Event event : valid) {
            Event previous = uniqueEvents.putIfAbsent(
                event.eventId(), event);
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + event.eventId());
                }
                duplicates++;
            }
        }

        List<Event> paid = uniqueEvents.values().stream()
            .filter(event -> event.status() == Status.PAID)
            .toList();

        List<Event> unmatched = paid.stream()
            .filter(event ->
                !regionByCustomer.containsKey(event.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(event -> Optional.ofNullable(
                    regionByCustomer.get(event.customerId()))
                .map(region -> new Enriched(event, region))
                .stream())
            .toList();

        Map<GroupKey, Totals> report = included.stream().collect(
            Collectors.toMap(
                row -> new GroupKey(
                    row.event().occurredAt()
                        .atZone(reportingZone)
                        .toLocalDate(),
                    row.region()),
                row -> new Totals(1L, row.event().amount()),
                Totals::merge
            )
        );

        System.out.printf(
            "input=%d valid=%d invalid=%d duplicates=%d " +
            "unique=%d paid=%d cancelled=%d unmatched=%d " +
            "included=%d groups=%d%n",
            input.size(), valid.size(), rejected.size(),
            duplicates, uniqueEvents.size(), paid.size(),
            uniqueEvents.size() - paid.size(),
            unmatched.size(), included.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | orders=%d | revenue=%s%n",
                entry.getKey().day(),
                entry.getKey().region(),
                entry.getValue().orderCount(),
                entry.getValue().revenue().toPlainString()));

        rejected.forEach(r -> System.out.println(
            "REJECT " + r.eventId() + " " + r.reason()));
        unmatched.forEach(e -> System.out.println(
            "UNMATCHED " + e.eventId()));
    }
}
```

### 8.3. Expected Output

```text
input=8 valid=7 invalid=1 duplicates=1 unique=6 paid=5 cancelled=1 unmatched=1 included=4 groups=4
2026-11-01 | North | orders=1 | revenue=100000
2026-11-01 | South | orders=1 | revenue=20000
2026-11-02 | North | orders=1 | revenue=60000
2026-11-02 | South | orders=1 | revenue=80000
REJECT E06 INVALID_OR_MISSING_OFFSET
UNMATCHED E04
```

### 8.4. Interpreting the Output by Temporal Meaning

- `E01` occurred at `2026-11-01T16:50Z`, i.e., **23:50 on Nov 01** in HCMC → **business date 2026-11-01**.
- `E02` occurred at `17:10Z on Nov 01`, i.e., **00:10 on Nov 02** in HCMC → **business date 2026-11-02**, not Nov 01.
- `E03` has raw timestamp `2026-11-02T00:25+07:00` → **Nov 02** in HCMC.
- `E07` records `2026-11-01T23:45+07:00` → **Nov 01** in HCMC.
- The last `E02` row is a **redelivery**, because `"2026-11-02T00:10+07:00"` and `"2026-11-01T17:10Z"` represent the same `Instant`. After normalizing `eventId` and `status`, the two `Event` objects are equal.
- `E06` lacks an offset in its timestamp; this example **refuses to guess whether source time is UTC or Vietnam** → rejected.
- `E04` has a valid timestamp, yet `C99` does not match the region table; never assign a fallback region to make the report look complete.
- `E05` is valid yet `CANCELLED`, so it is excluded from `PAID` revenue metrics.

Daily totals: **Nov 01 = 120000 VND**, **Nov 02 = 140000 VND**, overall **260000 VND** under the contract.

### 8.5. Reconciliation

```text
input = invalid + duplicates + cancelled + unmatched + included
      = 1 + 1 + 1 + 1 + 4 = 8

input = invalid + valid
      = 1 + 7 = 8

valid = duplicates + unique
      = 1 + 6 = 7

unique = cancelled + paid
       = 1 + 5 = 6

paid = unmatched + included
     = 1 + 4 = 5

SUM(report.orderCount) = included = 4
SUM(report.revenue) = 100000 + 20000 + 60000 + 80000
                    = 260000 VND

SUM(PAID before join) = 260000 + 30000 (E04)
                      = 290000 VND
```

**These identities depend on the example contract**: no valid event is multiplied into multiple rows after joining, the customer lookup is N:1, and error/classification branches are mutually exclusive. When handling multi-error records, one-to-many joins, refunds, or versioned updates, tailor reconciliation formulas rather than copying them mechanically.

## 9. Time Windows: Half-Open Boundaries and Late-Arriving Events

Reporting by **local calendar day** differs from partitioning into **5-minute `Instant` windows**. For 5-minute tumbling windows aligned to the UTC epoch:

\[
\mathrm{windowStart}(t)
= \left\lfloor\frac{\mathrm{epochSeconds}(t)}{300}\right\rfloor\times 300.
\]

```java
static Instant fiveMinuteWindowStart(Instant time) {
    long startSeconds =
        Math.floorDiv(time.getEpochSecond(), 300L) * 300L;
    return Instant.ofEpochSecond(startSeconds);
}

Instant event = Instant.parse("2026-11-01T17:12:34Z");
Instant start = fiveMinuteWindowStart(event);
// start = 2026-11-01T17:10:00Z
```

Using `Math.floorDiv` instead of truncating integer division properly handles timestamps **before the 1970 epoch**. The window covers events in **`[17:10,17:15)`**. For windows aligned to **local wall time**, including across DST, explicitly define window alignment schedules, timezones, and gap/overlap handling; never assume epoch division matches every calendar window.

### 9.1. Event Time Need Not Match Arrival Order

Consider incoming events:

```text
Received 09:07: eventTime=08:59
Received 09:08: eventTime=09:06
Received 09:09: eventTime=08:57 (late arrival)
```

When aggregating by event time:

- Events `08:59` and `08:57` belong to window `[08:55,09:00)`.
- Event `09:06` belongs to window `[09:05,09:10)`.
- A **watermark** tracks estimated event-time progress to decide when to close/emit windows. There is no absolute guarantee that older events will never arrive after a watermark.
- Late-event policies specify whether to **drop with metrics**, **route to a side output**, or **update/retract previously emitted results**.

A pipeline storing only `LocalDate` after normalization cannot place these events into 5-minute windows. **Preserve `Instant` for event time**, and derive window/date keys at the proper aggregation step.

## 10. Batch: Filtering by Business Date Independently of Execution Host

In batch jobs, reports typically compute over a fixed snapshot. Recommended workflow:

1. Lock `sourceSnapshotId`, `contractVersion`, `reportingZone`, and business date or date range.
2. Parse source timestamps per contract (ISO offset/epoch unit/source zone), catching missing or malformed values.
3. Normalize to `Instant`; retain raw timestamp or source reference if needed for audit.
4. Use `LocalDate.atStartOfDay(reportingZone).toInstant()` for the **two half-open bounds** of the reporting period.
5. Normalize, filter, join, and aggregate; reconcile dropped, duplicate, or unmatched records.
6. Write outputs keyed by date/region/snapshot for safe reruns; track late-event impacts or data amendments.

When sources reside in SQL with timestamps representing absolute instants, a common filter pattern is:

```sql
SELECT order_id, occurred_at, amount
FROM orders
WHERE occurred_at >= :utc_start
  AND occurred_at < :utc_end;
```

Here `:utc_start` and `:utc_end` are **two absolute instants computed from the local date and reporting zone**. Writing `WHERE DATE(occurred_at) = :day` without checking session timezone or DB semantics can shift outputs across environments and impair index usage depending on the DBMS.

**PostgreSQL example:** for a `timestamptz` column, `(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date` extracts the calendar date in the chosen zone. Timestamp column types, zone conversions, and offset storage **differ across databases**; check the actual dialect and column type. A `timestamp without time zone` column does not self-declare whether it holds UTC or local wall time.

### Relying on JVM Default Timezone Is a Risk

`ZoneId.systemDefault()` depends on host environment configuration. A job running on a developer laptop or two containers with different default timezones can compute different dates unless the zone is passed explicitly.

Therefore, select the reporting zone from a **versioned contract and configuration**, and pass `ZoneId` explicitly into functions; never let revenue/date logic depend on the execution host.

## 11. Streaming and Distributed Processing: One Shared Temporal Contract

### 11.1. Per-Event and Per-Window State

Streaming requires state such as:

```text
Key = (region, windowStart)
State = (count, sumAmount, seenEventIds or dedup state reference)
Output = (region, windowStart, windowEnd, count, sumAmount, resultVersion)
```

As a valid event moves through the pipeline, the system:

1. Verifies `eventId` and version so redeliveries are not double-counted.
2. Reads `occurredAt: Instant` and determines the window via published rules.
3. Joins needed reference attributes and updates `count/sumAmount` in keyed state.
4. Handles late events and emits updates/retractions if policy permits.
5. Checkpoints state and read offsets per engine capabilities, writing to sinks with idempotency keys.

**Never use processing time for window assignment** when the metric requires revenue by transaction occurrence time. Conversely, for KPIs like "events processed by server per minute," processing time may be the right axis.

### 11.2. Effective-Time Joins

Suppose customer `C01` lived in North before a cutoff time and moved to South afterward. Joining `order.customerId → customer.region` against the **current snapshot** can move all historical orders to South, even though the customer lived in North when those orders occurred.

When historical accuracy requires the region at order time, use a **temporal/as-of join** on both key and validity interval:

```text
customerId = C01
version A: region=North, validFrom=t0, validTo=t1
version B: region=South, validFrom=t1, validTo=t2

Order at occurredAt=t:
  pick the customer row where validFrom <= t < validTo
```

Version intervals for the same key must be **non-overlapping** if each event may match at most one row. Timestamps on both sides must be normalized to consistent `Instant` semantics before comparison; never directly compare `LocalDateTime` values from two different timezones.

### 11.3. Correctness Across Multiple Workers

In distributed systems, all workers must agree on:

- Controlled `ZoneId` and temporal rule version.
- Identical timestamp parsing (offset or region), precision, and epoch unit.
- Identical window alignment and half-open boundaries.
- Identical event/group keys and dedup/replay policies.
- Identical effective-time join rules, watermarks, and late-event handling.
- Identical currency units and summation/aggregation policies for reconciliation.

**Do not mix UTC and local time across nodes:** if worker A uses UTC and worker B uses `Asia/Ho_Chi_Minh` to derive `businessDate`, the same event can land in two different groups. JVM `parallelStream()` likewise does not provide watermarks, checkpoints, or durable state; those guarantees belong to the streaming engine/broker/sink.

**Backpressure:** when ingestion outpaces parsing, joining, state updates, or sink writes, throttle ingestion and monitor consumer lag, watermark lag, state size, retries, and open windows. Never silently drop records or switch from event time to processing time merely to reduce lag.

## 12. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Parsing `2026-11-02T00:10` as UTC when source did not specify | Shifts instant by 7 hours or more | Require explicit offset or source zone |
| Assuming `+07:00` is a specific regional timezone | Misses region-specific rule changes | Distinguish `ZoneOffset` from `ZoneId` |
| Using `LocalDateTime` as an absolute event time | Cannot uniquely determine an `Instant` | Use `Instant` when real point in time is known |
| Slicing date from a `Z` string for Vietnam reports | Wrong date near midnight | `instant.atZone(reportingZone).toLocalDate()` |
| Using `ZoneId.systemDefault()` | Output varies by execution host | Pass zone from contract |
| Adding exactly 24 hours for next calendar day | Wrong across DST transitions | Compute `date.plusDays(1).atStartOfDay(zone)` |
| Using `23:59:59` as end of day | Drops sub-second/nanosecond timestamps | Half-open interval `[start,nextStart)` |
| Treating offset as immutable for a region | Wrong during DST or historical changes | Apply zone rules per `Instant` |
| Calling `LocalDateTime.atZone` without checking DST | Silently shifts gaps / picks default overlap offset | Check `getValidOffsets` and enforce policy |
| Confusing epoch seconds with milliseconds | Dates wildly off | Explicit unit schema and matching API |
| Using processing time as event time | Shifts windows under lag/replay | Attach and retain proper `occurredAt` |
| Keeping only calendar date after parsing | Cannot regroup into minute windows | Preserve full-precision `Instant` |
| Inner-joining historical tables without time predicate | Row blow-up or wrong historical region | Temporal join on validity bounds |
| Deduplicating on verbatim timestamp strings | Same `Instant` with different offsets counted twice | Normalize to `Instant` and event key |
| Dropping late events after watermark without metrics | Untraceable missing revenue | Side output/metrics and update policy |
| Omitting zone/schema version on replay | Reruns cannot explain discrepancies | Store version and snapshot metadata |

## 13. Verification Checklist for Temporal Pipelines

- **Definition:** does the metric use event time, ingestion time, or processing time? Why?
- **Schema:** do source fields carry offset, region, epoch, or local time? What are the unit and precision?
- **Parsing:** where are missing offsets, invalid dates, malformed strings, and nonexistent/ambiguous times handled?
- **Clocks:** are source clocks trustworthy? Are negative lags or anomalies detected?
- **Zone:** is `reportingZone` passed explicitly and versioned?
- **Days:** do `[start,nextStart)` bounds use the right zone? Are near-midnight edge cases tested?
- **DST:** are gaps and overlaps tested in zones with offset transitions?
- **Dedup:** are identical events expressed in `Z` and `+07:00` recognized as duplicates?
- **Joins:** do reference lookups match the version effective at `occurredAt`?
- **Windows:** are tumbling/sliding/session type, anchor, watermark, and late-event policy defined?
- **State:** do retention/TTL settings accommodate expected lateness and replays?
- **Reconciliation:** do input, invalid, duplicate, cancelled, unmatched, and included counts balance?
- **Operations:** are lag, backpressure, checkpointing, sink idempotency, and updates to published results tested?
- **Reproducibility:** do identical snapshots, zone/time rules, and contracts yield identical outputs?

## 14. Practice Exercises

1. Do the strings `2026-11-01T17:10:00Z` and `2026-11-02T00:10:00+07:00` describe the same `Instant`? Prove it in Java.
2. Can `LocalDateTime.of(2026,11,2,0,10)` convert directly to an `Instant` with no other information? If not, what is needed?
3. An order occurs at `2026-11-01T16:59Z` and is processed at `2026-11-01T17:05Z`. What is its revenue date in `Asia/Ho_Chi_Minh`?
4. Construct the `Instant` boundaries for `2026-11-02` in Vietnam and explain why half-open intervals are used.
5. Why may a DST day not be 24 hours long? Compute `Duration.between(start, nextStart)` for `America/New_York` on `2026-03-08`.
6. Use `getValidOffsets` to inspect `2026-03-08T02:30` and `2026-11-01T01:30` in New York. Propose policies when a source provides only local time.
7. An event payload is delivered twice: once with offset `Z` and once with `+07:00`, with identical `eventId` and `Instant`. Why is string-based timestamp dedup insufficient?
8. In the example code, if `reportingZone` changes to UTC, which dates do `E01`, `E02`, and `E03` fall into? Does the **global** revenue total change?
9. A customer changes region at `t1`. Write the temporal join condition ensuring orders with `occurredAt < t1` stay in the old region.
10. Explain the difference between 5-minute UTC-epoch windows and local calendar-day windows, especially across DST.
11. Design the metrics `input, invalid, duplicate, businessFiltered, unmatched, included` for the example and explain why they sum to 8.
12. A batch job is rerun after a timezone database update. Which metadata and source artifacts should be retained to investigate any output difference?

**Key Takeaways:** **`Instant`** identifies an absolute point in time; **`LocalDateTime`** is wall-clock time without a zone; an **offset** is a UTC shift; **`ZoneId`** holds time zone rules; **`ZonedDateTime`** pairs an instant with a regional view. In `DATA_PROCESSING`, parse timestamps with explicit contracts, keep event time at sufficient precision, pass business zones explicitly, and use half-open intervals for filtering and grouping. Across Java Collections/Stream API, batch, streaming, and distributed pipelines, also manage late data, state, windows, backpressure, failures, replays, and reconciliation so temporal outputs always remain explainable.
