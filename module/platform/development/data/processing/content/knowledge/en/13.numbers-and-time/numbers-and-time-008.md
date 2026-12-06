# Calculating Time Intervals Across Day Boundaries and Local Time Changes

> **Chapter:** Numbers and Time  
> **Module:** DATA_PROCESSING — Designing data processing pipelines across normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result verification.

A system needs to compute a store's daily operating hours, transaction durations, and revenue by **local date**. Treating "one day" as always 24 hours produces wrong results in regions with Daylight Saving Time (DST): one day has only **23 real hours**, and another has **25 real hours**. A shift starting at 23:30 and ending at 00:15 the next day likewise cannot be computed accurately by subtracting two `LocalTime` values while ignoring dates.

In DATA_PROCESSING, temporal bugs do more than miscompute durations: they place events in the wrong window, corrupt daily group metrics, break batch reconciliation, cause streaming replays to diverge, and make effective-time joins pick the wrong reference version.

**Core rule:** before subtracting two timestamps or grouping by day, identify which question you are answering:

- **How much real time actually elapsed?** Compute on the absolute timeline, typically using `Instant` and `Duration`.
- **How many calendar days/weeks/months apart?** Compute using `LocalDate`, `Period`, or regional calendar rules.
- **What local time/date in which region?** Require a `ZoneId` and an offset-transition policy.
- **Which window contains an event?** Define event time, reporting zone, inclusive/exclusive boundaries, and late-event policy.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish `Instant`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, `ZoneOffset`, `Duration`, and `Period`.
2. Compute exact elapsed time across midnight, across multiple days, and across local offset changes.
3. Explain why `plusDays(1)` and `plusHours(24)` do not always land on the same instant.
4. Detect local-clock *gaps* and *overlaps* during DST transitions and select valid handling policies.
5. Define local-day windows as `[startInclusive, endExclusive)` and use them to filter, group, and aggregate data with Java Collections and the Stream API.
6. Distinguish regional calendar windows from fixed 24-hour windows, and event time from processing time in streaming.
7. Verify timezone consistency, boundaries, error rates, and reproducibility in batch and distributed processing.

## 2. One "Point in Time" Can Be Represented in Many Ways

Java's `java.time` provides distinct types to answer different questions. Do not swap them interchangeably by intuition.

| Type | Description | Commonly Used When | Do Not Implicitly Assume |
| --- | --- | --- | --- |
| `Instant` | A unique instant on the UTC timeline with no timezone name | Event timestamps, auditing, latency, absolute comparison | You cannot derive a "local business date" from an `Instant` without a `ZoneId` |
| `LocalDate` | Calendar date with no time or zone | Report dates, birthdates, invoice dates in a known zone | Does not represent an absolute instant; a day is not guaranteed to be 24 hours |
| `LocalTime` | Hour-minute-second within a day, no date/zone | Schedule opening hours | Insufficient for shifts crossing midnight |
| `LocalDateTime` | Local date and wall time **without offset or zone** | Appointments before attaching zone; raw input with zone in metadata | Does not always map uniquely to one `Instant` |
| `ZoneOffset` | Fixed offset from UTC, e.g., `+07:00` or `+02:00` | Reconstructing an instant when source declares the offset | Does not contain historical/future DST rules of a region |
| `ZoneId` | Region ID and offset rule set, e.g., `Europe/Berlin` | Local calendar rules, historical clock changes | Not equivalent to a fixed offset |
| `ZonedDateTime` | Local date-time paired with `ZoneId` and resolved offset | Regional display/scheduling; calendar day arithmetic across DST | Not every local date-time exists or is unique |
| `OffsetDateTime` | Date-time paired with declared offset | Parsing messages with `+02:00` or `Z` | An offset alone does not capture all regional rules like Berlin's |
| `Duration` | Time length in seconds/nanoseconds on the timeline | Elapsed SLA, processing time, lag, distance between two `Instant`s | `Duration.ofDays(1)` is **24 hours**, not "next calendar day" |
| `Period` | ISO calendar years, months, days | Age, billing cycles, adding one calendar month | Months do not have a fixed second count; can depend on start date |

A transaction occurring at `2026-03-29T01:30:00Z` is one unique `Instant`. In `Europe/Berlin` at that moment, clocks show `03:30` (after DST begins); in `Asia/Ho_Chi_Minh`, clocks show `08:30`. **The same instant can fall on different local dates** across multiple time zones.

### Do Not Equate Offset with Zone

For instance, `+01:00` is an offset Berlin uses in winter; `+02:00` appears in summer. Storing only `+01:00` is insufficient to convert dates under Berlin rules months later. To compute report dates for a Berlin branch, store or resolve `ZoneId.of("Europe/Berlin")`. When exact historical replay is required, record both the zone ID and the time zone rule version used.

## 3. Three Distinct Questions About an Interval

Suppose a branch's schedule runs from 00:00 on 2026-03-29 in Berlin to 00:00 on 2026-03-30 in Berlin. During this span, clocks jump directly from `02:00` to `03:00` as DST starts.

| Question | Representation | Answer |
| --- | --- | --- |
| How many **calendar days** apart are the two endpoints? | `LocalDate` 03-29 → 03-30 | 1 calendar day |
| How many **real hours actually elapsed** between them? | Start `Instant` → end `Instant` | 23 hours |
| What time is **"exactly 24 hours after"** 00:00 on 03-29 in Berlin? | Add `Duration.ofHours(24)` | 01:00 on 03-30 (local time) |

Conversely, Berlin ends DST on **2026-10-25**: clocks repeat one hour in the morning. The span from 00:00 on 10-25 to 00:00 on 10-26 is **1 calendar day yet 25 real hours**.

This is not a Java bug. The answers differ because they answer **different questions**.

### "Crossing Midnight" Does Not Automatically Mean "Within 24 Hours"

A shift starting at `23:30` the previous day and ending at `00:15` the next day lasts 45 minutes **when** the two timestamps are actually that close. If inputs supply only `LocalTime.of(23,30)` and `LocalTime.of(0,15)` with no dates/zones, you cannot tell whether the shift lasted 45 minutes, spanned multiple days, or crossed a clock transition.

Attach **start date**, **end date**, and **timezone/offset** per source contract, or accept two `Instant` values. Never blindly fix negative minute differences by adding `24*60`: that assumes the shift always ends on the **immediately following day** and ignores DST and multi-day shifts.

## 4. Computing Real Elapsed Length with `Instant` and `Duration`

To compute actual elapsed time, convert both timezone-verified endpoints to `Instant` and subtract:

```java
import java.time.Duration;
import java.time.Instant;

Instant started = Instant.parse("2026-03-28T23:30:00Z");
Instant ended   = Instant.parse("2026-03-29T00:15:00Z");

Duration elapsed = Duration.between(started, ended);
System.out.println(elapsed.toMinutes()); // 45
```

`Instant` holds identical meaning regardless of the sender's timezone, provided parsing determined the true point in time. `Duration.between(start, end)` returns a signed length: if `end` precedes `start` on the timeline, the result is negative. Do not use `abs()` to hide inverted timestamps; those usually warrant validation or explicit handling rules.

**Precision:** `Duration.toHours()` and `toMinutes()` return **whole units** by truncating toward zero per API rules. When sub-minute or nanosecond precision is needed, retain `Duration`/`Instant` until presentation rather than rounding early.

For example, a span of 59 minutes 59 seconds has `toMinutes() == 59`, not 60. For hourly billing or SLAs, specify explicit rounding rules (round up, down, 15-minute blocks, etc.) before converting to business units.

### When to Use `Period` and `ChronoUnit.DAYS`?

For **calendar days**:

```java
import java.time.LocalDate;
import java.time.Period;
import java.time.temporal.ChronoUnit;

LocalDate from = LocalDate.of(2026, 3, 29);
LocalDate to   = LocalDate.of(2026, 3, 30);

Period calendar = Period.between(from, to);
long calendarDays = ChronoUnit.DAYS.between(from, to);

System.out.println(calendar);    // P1D
System.out.println(calendarDays); // 1
```

This is 1 calendar day, not a claim of "exactly 24 hours." For months, `LocalDate.plusMonths(1)` is a calendar operation, not a fixed number of seconds. For instance, January 31 shifts to the last day of February when adding one month; billing cycle and month-end policies must be explicitly decided.

## 5. Local-Day Windows Require a `ZoneId`

To compute revenue for **2026-03-29 in Berlin**, do not use `[2026-03-29T00:00Z, 2026-03-30T00:00Z)`. That is a **UTC day**, which does not match Berlin's local day.

Instead, define:

\[
\text{start}(d,z)=d.\operatorname{atStartOfDay}(z).\operatorname{toInstant}()
\]

\[
\text{end}(d,z)=(d+1\ \text{calendar day}).\operatorname{atStartOfDay}(z).\operatorname{toInstant}()
\]

and use a **half-open** interval `[start, end)`: inclusive of start, exclusive of end.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Europe/Berlin");
LocalDate day = LocalDate.of(2026, 3, 29);

Instant startInclusive = day.atStartOfDay(zone).toInstant();
Instant endExclusive = day.plusDays(1)
    .atStartOfDay(zone).toInstant();

// Berlin on 2026-03-29:
System.out.println(startInclusive); // 2026-03-28T23:00:00Z
System.out.println(endExclusive);   // 2026-03-29T22:00:00Z
```

The interval spans **23 hours** in absolute time. An event at `2026-03-29T21:59:59.999Z` belongs to March 29 in Berlin; an event at `2026-03-29T22:00:00Z` belongs to March 30.

### Why Use `[start, end)`?

If two consecutive days both checked `<= end`, an event at exact midnight would be counted **twice**. With half-open bounds:

```text
Day D:     [start(D),   start(D+1))
Day D+1:   [start(D+1), start(D+2))
                        ^
An event at exact start(D+1) belongs only to Day D+1.
```

This also applies cleanly to 5-minute windows, hourly windows, months, quarters, and time-based partitions. Never substitute `23:59:59` as an end bound instead of `00:00` the next day, because events with sub-second nanoseconds at the end of the day would be missed.

### Not Every Zone Has a Valid Midnight

`LocalDate.atStartOfDay(ZoneId)` returns **the earliest valid instant on that date in that zone**. In some zones/histories, an offset transition occurs right at midnight; the boundary may not read `00:00`. There are even historical zone transitions where **an entire local calendar date was skipped**. Therefore, derive boundaries from zone rules rather than pinning a fixed offset or constructing `LocalDateTime 00:00` and assuming it always exists.

For very long reporting spans, store `ZoneId` and business rules for anomalous local dates. A calendar date with zero real duration in a rare historical transition should not be forced into "24 hours" by a naive formula.

## 6. Local Time Transitions: Gaps and Overlaps

In regions with DST changes, a `LocalDateTime` can have:

- **Exactly one valid offset:** an unambiguous local time.
- **No valid offset (gap):** clocks skip past that time; that local time **never occurred**.
- **Two valid offsets (overlap):** clocks fall back; the same local time **occurred twice**.

Example using `Europe/Berlin` in 2026:

| Local Date-Time | Valid Offsets | Meaning |
| --- | --- | --- |
| 2026-03-29 01:30 | `+01:00` | Before DST starts |
| 2026-03-29 02:30 | None | Clocks jump from 02:00 to 03:00 |
| 2026-03-29 03:30 | `+02:00` | After DST starts |
| 2026-10-25 02:30 | `+02:00` **or** `+01:00` | 02:30 occurs twice as clocks fall back |

### Gap: Nonexistent Local Time

If a device sends `"2026-03-29 02:30 Europe/Berlin"` without an offset, a pipeline cannot validate it as a real instant. Options:

1. **Reject/quarantine** and ask the source to fix or supply an offset — safest when accuracy matters.
2. **Shift to the next valid instant** if an approved scheduling policy specifies this (never treat it as a guaranteed "true fix" for actual event logs).
3. **Query the offset-bearing source** if reliable raw records exist.

`LocalDateTime.atZone(zone)` handles gaps by default by advancing local time to the next valid instant. That is convenient for **scheduling**, yet when parsing logs/audits you should check explicitly so invalid events are not silently "repaired."

### Overlap: One Local Time Maps to Two Real Instants

`2026-10-25 02:30 Europe/Berlin` could be:

- `02:30+02:00` — first occurrence.
- `02:30+01:00` — second occurrence, **one real hour later**.

If only `LocalDateTime` is stored, you cannot tell which one it is. Require sources to send an offset or `Instant`/sequence number to disambiguate. When entering appointments and picking one of the two, document the rule in the contract and metadata rather than depending accidentally on processing order.

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

ZoneId berlin = ZoneId.of("Europe/Berlin");
LocalDateTime repeated = LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> validOffsets =
    berlin.getRules().getValidOffsets(repeated);
// validOffsets contains +02:00 and +01:00.

ZonedDateTime first = ZonedDateTime.ofLocal(
    repeated, berlin, ZoneOffset.ofHours(2));
ZonedDateTime second = ZonedDateTime.ofLocal(
    repeated, berlin, ZoneOffset.ofHours(1));

// Both display 02:30, yet their Instants differ by exactly 1 hour.
```

**Note:** `ZonedDateTime.ofLocal` prefers the supplied offset if it is valid for that local time. If the offset is invalid, the API falls back to zone defaults; for strict data handling, validate the offset beforehand or use a strict helper.

## 7. Java 17: Computing by Local Day and Handling DST Explicitly

This comprehensive example uses `Europe/Berlin` **for illustration**, without assuming all locations observe DST. Save as `CivilDayIntervalDemo.java` and run with Java 17+.

Contract:

- `Sale.eventTime` is always an `Instant`; no offset-less timestamps are parsed implicitly.
- Each reporting day is a half-open interval from start of local day to start of next local day.
- `localToZonedStrict` rejects nonexistent local times and requires an offset when a time occurs twice.
- Daily revenue totals depend on `eventTime` and the reporting `ZoneId`, not arrival time.
- Calculations use `BigDecimal`, avoiding floating-point drift in money sums.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class CivilDayIntervalDemo {
    record Sale(String id, Instant eventTime, BigDecimal amount) {
        Sale {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(eventTime, "eventTime");
            Objects.requireNonNull(amount, "amount");
            if (id.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record DayRange(
        LocalDate day, ZoneId zone,
        Instant startInclusive, Instant endExclusive
    ) {
        DayRange {
            Objects.requireNonNull(day, "day");
            Objects.requireNonNull(zone, "zone");
            Objects.requireNonNull(startInclusive, "start");
            Objects.requireNonNull(endExclusive, "end");
            if (endExclusive.isBefore(startInclusive)) {
                throw new IllegalArgumentException("Reverse interval");
            }
        }

        boolean contains(Instant eventTime) {
            Objects.requireNonNull(eventTime, "eventTime");
            return !eventTime.isBefore(startInclusive)
                && eventTime.isBefore(endExclusive);
        }

        Duration elapsed() {
            return Duration.between(startInclusive, endExclusive);
        }
    }

    static DayRange dayRange(LocalDate day, ZoneId zone) {
        Objects.requireNonNull(day, "day");
        Objects.requireNonNull(zone, "zone");

        Instant start = day.atStartOfDay(zone).toInstant();
        Instant end = day.plusDays(1)
            .atStartOfDay(zone).toInstant();
        return new DayRange(day, zone, start, end);
    }

    // Do not implicitly accept times inside a DST gap or overlap.
    static ZonedDateTime localToZonedStrict(
        LocalDateTime local, ZoneId zone,
        ZoneOffset preferredOffset
    ) {
        Objects.requireNonNull(local, "local");
        Objects.requireNonNull(zone, "zone");

        List<ZoneOffset> valid =
            zone.getRules().getValidOffsets(local);

        if (valid.isEmpty()) {
            throw new IllegalArgumentException(
                "Nonexistent local time: " + local);
        }

        if (valid.size() == 2
                && (preferredOffset == null
                    || !valid.contains(preferredOffset))) {
            throw new IllegalArgumentException(
                "Ambiguous local time: require a valid offset");
        }

        ZoneOffset chosen = preferredOffset;
        if (chosen == null) {
            chosen = valid.get(0);
        }
        if (!valid.contains(chosen)) {
            throw new IllegalArgumentException(
                "Offset not valid for this local time");
        }

        return ZonedDateTime.ofLocal(local, zone, chosen);
    }

    static Map<LocalDate, BigDecimal> totalsByLocalDay(
        List<Sale> sales, ZoneId zone
    ) {
        Objects.requireNonNull(sales, "sales");
        Objects.requireNonNull(zone, "zone");

        Map<LocalDate, BigDecimal> totals = sales.stream()
            .collect(Collectors.toMap(
                sale -> sale.eventTime()
                    .atZone(zone)
                    .toLocalDate(),
                Sale::amount,
                BigDecimal::add
            ));
        return Map.copyOf(totals);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        LocalDate spring = LocalDate.of(2026, 3, 29);
        LocalDate autumn = LocalDate.of(2026, 10, 25);

        DayRange springDay = dayRange(spring, berlin);
        DayRange autumnDay = dayRange(autumn, berlin);

        check(springDay.elapsed().equals(Duration.ofHours(23)),
            "Spring day must have 23 elapsed hours");
        check(autumnDay.elapsed().equals(Duration.ofHours(25)),
            "Autumn day must have 25 elapsed hours");
        check(Period.between(spring, spring.plusDays(1))
                .equals(Period.ofDays(1)),
            "Exactly one calendar day");
        check(ChronoUnit.DAYS.between(
                spring, spring.plusDays(1)) == 1,
            "Calendar day count mismatch");

        ZonedDateTime springStart = spring.atStartOfDay(berlin);
        check(springStart.plusDays(1).toLocalTime()
                .equals(LocalTime.MIDNIGHT),
            "plusDays must land on next local midnight");
        check(springStart.plusHours(24).toLocalTime()
                .equals(LocalTime.of(1, 0)),
            "plusHours(24) must land at 01:00 local time");

        LocalDateTime gap = LocalDateTime.of(2026, 3, 29, 2, 30);
        check(berlin.getRules().getValidOffsets(gap).isEmpty(),
            "DST spring gap was not detected");

        LocalDateTime overlap =
            LocalDateTime.of(2026, 10, 25, 2, 30);
        check(berlin.getRules()
                .getValidOffsets(overlap).size() == 2,
            "DST autumn overlap was not detected");

        ZonedDateTime first0230 = localToZonedStrict(
            overlap, berlin, ZoneOffset.ofHours(2));
        ZonedDateTime second0230 = localToZonedStrict(
            overlap, berlin, ZoneOffset.ofHours(1));
        check(Duration.between(
                first0230.toInstant(),
                second0230.toInstant()
            ).equals(Duration.ofHours(1)),
            "Same 02:30 wall time must be one hour apart");

        // Local wall clock differs by 2 hours, real elapsed time is 1 hour.
        ZonedDateTime beforeGap = localToZonedStrict(
            LocalDateTime.of(2026, 3, 29, 1, 30),
            berlin, null);
        ZonedDateTime afterGap = localToZonedStrict(
            LocalDateTime.of(2026, 3, 29, 3, 30),
            berlin, null);
        check(Duration.between(
                beforeGap.toInstant(), afterGap.toInstant()
            ).equals(Duration.ofHours(1)),
            "Elapsed time across DST gap must be 1 hour");

        List<Sale> sales = List.of(
            new Sale("s1",
                Instant.parse("2026-03-28T23:30:00Z"),
                new BigDecimal("10.00")),
            new Sale("s2",
                Instant.parse("2026-03-29T21:30:00Z"),
                new BigDecimal("20.00")),
            new Sale("s3",
                Instant.parse("2026-03-29T22:00:00Z"),
                new BigDecimal("30.00"))
        );

        check(springDay.contains(sales.get(0).eventTime()),
            "First sale must belong to Berlin March 29");
        check(springDay.contains(sales.get(1).eventTime()),
            "Second sale must belong to Berlin March 29");
        check(!springDay.contains(sales.get(2).eventTime()),
            "Sale at endExclusive must belong to next day");

        Map<LocalDate, BigDecimal> totals =
            totalsByLocalDay(sales, berlin);
        check(totals.get(spring)
                .compareTo(new BigDecimal("30.00")) == 0,
            "Wrong Berlin March 29 total");
        check(totals.get(spring.plusDays(1))
                .compareTo(new BigDecimal("30.00")) == 0,
            "Wrong Berlin March 30 total");

        System.out.println(
            "Spring elapsed hours: " + springDay.elapsed().toHours());
        System.out.println(
            "Autumn elapsed hours: " + autumnDay.elapsed().toHours());
        System.out.println(
            "March 29 total: " + totals.get(spring));
        System.out.println(
            "March 30 total: " + totals.get(spring.plusDays(1)));
    }
}
```

Expected output:

```text
Spring elapsed hours: 23
Autumn elapsed hours: 25
March 29 total: 30.00
March 30 total: 30.00
```

### Section-by-Section Explanation

1. `dayRange` builds start and end from **two separate calendar days** before converting to `Instant`. Duration measurement yields 23 hours on the DST start day and 25 hours on the DST end day.
2. `springStart.plusDays(1)` advances to the same local time on the next calendar day; `springStart.plusHours(24)` advances by 24 real hours. They differ on offset-change days.
3. `localToZonedStrict` queries `ZoneRules` for valid offsets. Gaps are rejected; overlaps require the caller to supply an offset from the valid set. Thus the code never silently converts ambiguous input into an arbitrary instant.
4. `totalsByLocalDay` maps each sale's `Instant` to a Berlin `LocalDate`. This groups by **the local date meaningful to the report**, rather than UTC date.
5. `Map.copyOf` publishes an unmodifiable result; `BigDecimal` retains decimal precision for money. Do not infer map iteration order from input order: sort `Map.Entry` entries by `LocalDate` whenever ordered display is needed.
6. Checks use a `check` helper rather than Java's `assert` keyword, which is disabled unless `-ea` is passed. They verify both exact midnight boundaries and 23/25-hour lengths.

**Assumption scope:** the JVM's timezone database version must reflect Berlin's 2026 transition schedule. In production operations, timezone database (tzdb) updates can change historical or future interpretations due to legislation changes; record/reproduce rule versions when strict auditing is required.

## 8. Adding Calendar Days vs. Adding 24 Hours

Two seemingly similar requirements:

- "Schedule report for **tomorrow at 00:00 Berlin time**": compute via local date then `atStartOfDay(zone)`.
- "Send alert **24 hours from now**": compute via `Instant.plus(Duration.ofHours(24))`.

On the spring DST transition day in Berlin:

```java
ZoneId berlin = ZoneId.of("Europe/Berlin");
ZonedDateTime start =
    LocalDate.of(2026, 3, 29).atStartOfDay(berlin);

ZonedDateTime nextCalendarDay = start.plusDays(1);
ZonedDateTime after24Hours = start.plusHours(24);

// nextCalendarDay: 2026-03-30T00:00+02:00[Europe/Berlin]
// after24Hours:    2026-03-30T01:00+02:00[Europe/Berlin]
```

Never replace `plusDays` with `plusHours(24)` thinking days are always 24 hours; likewise never use `plusDays` when the requirement is an actual 86,400-second TTL.

A similar distinction holds for **months** and **years**: "one month from January 31" is not a fixed number of seconds. Business schedules also involve holidays, working days, and opening hours. Model those via a versioned **business calendar**, not a bare `Duration`.

## 9. Daily Grouping vs. Fixed 24-Hour Windows

Two window types are frequently confused in pipelines:

| Window Type | Boundaries | Purpose | Notes |
| --- | --- | --- | --- |
| Local calendar day | Start of day in a `ZoneId` to start of next day | Branch daily revenue, orders per local day | Can be 23, 24, or 25 real hours, or even more unusual historically |
| UTC day | `[00:00Z, 00:00Z next day)` | UTC-standardized reports, system logs | Does not necessarily align with branch days |
| Rolling 24-hour window | `[t, t + Duration.ofHours(24))` | SLA, last 24 hours, rolling metrics | Not anchored to local midnight |
| 5-minute event-time tumbling window | Consecutive 300-second absolute spans | Real-time 5-minute statistics | Need timezone/offset when rendering local labels |
| "Local wall-clock hour" window | Each regional clock hour label | Sales reports by opening hours | Clock hours can repeat or be skipped during DST |

### 5-Minute Windows on the Absolute Timeline

When each window must be **exactly 300 seconds**, use timeline timestamps:

```java
import java.time.Instant;

static Instant startOfFiveMinuteWindow(Instant t) {
    long seconds = t.getEpochSecond();
    long startSeconds = Math.floorDiv(seconds, 300L) * 300L;
    return Instant.ofEpochSecond(startSeconds);
}
```

`Math.floorDiv` handles pre-epoch timestamps properly, where truncating integer division toward zero yields wrong windows. `Instant` also preserves nanosecond resolution; two events right on a 5-minute boundary go into adjacent windows under the half-open contract.

If a report needs **5-minute windows by local clock time**, explicitly define how DST skipped/repeated intervals are handled. You cannot group merely by string `"2026-10-25 02:30"`, because on an overlap day there are **two distinct windows sharing the 02:30 label**. Labels can include offsets (`02:30+02` and `02:30+01`) or be keyed by window-start `Instant`.

### "Local Day" Grouping Depends on Region

An event at `2026-03-29T22:30:00Z` falls on **March 30 in Berlin**, while still **March 29 in UTC**. In multi-branch systems, each transaction must join with its branch's zone **at event time** before daily grouping. A global summary report may use UTC while branch reports use local days; both are valid when clearly contracted.

## 10. Day Boundaries in Storage and Queries

### 10.1. Querying SQL/DB by Absolute Instants

A clean query pattern for events stored as absolute timestamps:

```sql
-- start_utc, end_utc are computed from local date
-- using the specified ZoneId and tzdb rules.
SELECT COUNT(*), SUM(amount)
FROM sales
WHERE occurred_at >= :start_utc
  AND occurred_at <  :end_utc;
```

Avoid `WHERE DATE(occurred_at) = '2026-03-29'` without knowing how the DB interprets timezones; wrapping the column in a function can also prevent efficient index usage. Computing `Instant` bounds outside the query usually gives clearer control over boundaries.

**Never convert a local date to UTC using today's offset.** The offset of the requested date can differ from today's offset or even change between the start and end of that same day.

### 10.2. Store Both Timestamp and Semantic Zone

A typical data contract:

| Field | Example | Role |
| --- | --- | --- |
| `eventId` | `evt-0001` | Dedup, replay, audit |
| `occurredAt` (Instant) | `2026-03-29T21:30:00Z` | Absolute instant |
| `businessZoneId` | `Europe/Berlin` | Determines branch date/time |
| `businessLocalDate` (derived) | `2026-03-29` | Partition/reporting; meaningful only alongside zone/rule version |
| `receivedAt` (Instant) | Ingestion instant | Measures lag; never replaces event time |
| `timeRuleVersion` | tzdb version or schedule config | Reproduces numbers if zone rules change |
| `qualityStatus` | `VALID` / `AMBIGUOUS` / `INVALID` | Tracks unverified local time inputs |

If a system stores only `LocalDateTime` without zone/offset, converting later to `Instant` may be **impossible to determine uniquely**. Never guess the zone from the current server location; obtain it from the source or confirmed contract.

## 11. Time Discrepancies in Batch and Streaming Processing

### Batch: One Dataset, Multiple Ways to Read "Day"

In batch, daily aggregation is common. Recommended sequence:

```text
read → validate timestamp & timezone
  → parse to Instant (or error-explicit ResolveResult)
  → attach business ZoneId
  → determine LocalDate / [dayStart, dayEnd)
  → filter, deduplicate, join reference data at event time
  → group by local day, aggregate
  → write report with zoneId, version, coverage
```

A batch job may run after the day ends, yet **the grouping day must come from the requested event time**, not job execution time. If source data is amended later, clarify whether it is a replay under old rules or a backfill with updated data.

Reconciliation: every valid event belongs to **exactly one local day** under a fixed `ZoneId`. Under those conditions:

\[
N_{\mathrm{valid}}=\sum_{d}N_{\mathrm{localDate}=d}.
\]

If there are timezone errors, filtered events, or one-to-many joins expanding row counts, adjust the equation at the exact boundary.

### Streaming: Event Time and Processing Time

In event streams, distinguish:

- **Event time:** source timestamp of when the event occurred. Validate offset/zone to construct `Instant`.
- **Processing time:** when the operator processes it, delayed by network, retries, or backpressure.
- **Ingestion time:** when the system received the event; useful for measuring lag, rarely a substitute for transaction event time.

Suppose a transaction has event time `2026-03-29T21:50:00Z`, belonging to **March 29 in Berlin**, yet network delay delivers it after Berlin midnight on March 30. Grouping by processing time puts the transaction into **March 30**. If the reporting contract tracks occurrence date, you must group by event time.

#### Watermarks and Late-Arriving Events

Watermarks coordinate/estimate event-time progress without guaranteeing no older events remain. Once a local-day window has emitted, a valid late event may require:

1. **Drop/quarantine** if beyond allowed lateness, with explicit metrics.
2. **Upsert** the daily result with a new version if the sink supports it.
3. **Retraction/delta** so consumers subtract old totals and add updated ones accurately.

Day window bounds must be computed via `ZoneId` and start/end `Instant`s, **never fixed to 86,400 seconds**. Do not inspect a UTC watermark timestamp and assume a local day ends at 00:00Z.

#### State TTL and Backpressure

Keyed daily state must survive until the late-update deadline expires. A TTL measured in real elapsed or processing time does not automatically match "one local calendar day." On a 25-hour day, a 24-hour TTL from day start expires **before the local day even ends**.

Backpressure causes processing time to lag behind event time; if daily assignment relies on the processing clock, the same event can shift dates on retries. Always prefer verified event timestamps, regional day boundaries, and stable rule versions.

## 12. Distributed Processing and Effective-Time Joins

Across multiple workers or partitions, two common bugs arise:

1. **Inconsistent timezone rules:** worker A uses `Europe/Berlin`, worker B uses fixed `+01:00`. Summer transactions get assigned to the wrong day by worker B.
2. **Mismatched tzdb versions:** if DST legislation changes and nodes are not updated in sync, the same `Instant` can map to different local dates/times at boundaries.

Make `ZoneId` and day-grouping logic a unified contract, distribute versioned rules/configurations, and store versions when strict replay is needed. You do not always need to pass `ZonedDateTime` across every node; passing `Instant` (or typed UTC timestamps) and `ZoneId` is usually cleaner to control.

### Joining with Time-Varying Reference Tables

An `orderId` event has `eventTime` 01:55 while a price/tax/segment table takes effect at 02:00. Joining by `processingTime` at 02:10 picks the **new version** even though the event belongs to the **old version**. For historical accuracy, use an *as-of join* on the event's `Instant` and half-open validity intervals `[validFrom, validTo)`.

If the reference table stores validity in **local time**, convert bounds to `Instant` using the exact zone/offset and check for gaps/overlaps before indexing. Validity intervals for the same key must not overlap unless policy explicitly allows it.

### Associativity in Aggregation

Summing revenue via `BigDecimal::add` generally merges cleanly across partitions under shared units and scale policies. However, "day assignment" based on timezone interpretation must be aligned **before** aggregating. Prevent nodes from grouping by OS default timezone.

In multi-region systems, group by composite keys such as `(businessId, ZoneId, LocalDate)` or `(businessId, LocalDate)` when `ZoneId` is fixed per `businessId` and effective time. If a branch's zone changes due to metadata edits, reruns can shift events across days; establish clear snapshot/backfill rules.

## 13. Error Rules, Missing Data, and Ambiguity

Not every user-provided timestamp converts immediately into an absolute instant:

| Input | Issue | Appropriate Decision |
| --- | --- | --- |
| `2026-03-29T01:30:00Z` | Explicit UTC offset | Parse to `Instant` |
| `2026-03-29 08:30`, no zone | Missing offset/zone metadata | Request backfill or quarantine; do not use server default zone |
| `2026-03-29 02:30 Europe/Berlin` | Nonexistent time | Reject or apply explicit scheduling policy |
| `2026-10-25 02:30 Europe/Berlin` | Two valid offsets | Require offset/source sequence or explicit choice policy |
| Negative/inverted start-end duration | Endpoints violate expectation | Preserve sign for inspection; never silently `abs()` |
| `LocalDate` mismatches `Instant + ZoneId` | Auxiliary date wrong or different zone used | Log mismatch, recompute from designated authoritative source |
| Reporting window crosses DST | Actual day is 23/25 hours | Use local calendar bounds, never fixed 24 hours |
| Missing events during a skipped hour | Could be a valid DST gap, not always a sensor outage | Check expectations against `Instant` timeline and zone schedule |

Invalid/ambiguous `LocalDateTime` values must never be replaced with `Instant.now()`, because that fabricates data and forces events into processing day. For scheduling data where business rules permit adjusting a gap, preserve the raw input, rule ID, version, and adjusted result so users can trace it.

### Business Hours and Holiday Calendars

"A two-day span" does not always equal "business hours." An SLA counting only 09:00–17:00 Monday through Friday requires a concrete work calendar, timezone, holiday rules, and shifts crossing DST. Intersect `[start, end)` with valid working intervals already resolved to `Instant`, rather than multiplying days by `Duration`.

For critical schedules, use shift lists with validity intervals and calendar versions, ensuring nonexistent times are never silently "rounded" and repeated hours are not misassigned.

## 14. Testing Critical Boundaries

A thorough test suite checks more than normal days; it must cover spring/fall DST, exact boundaries, fixed zones, and missing-metadata inputs.

| Scenario | Sample Data | Expected Outcome |
| --- | --- | --- |
| Normal day in Berlin | Date with no DST transition | Length 24 hours |
| DST start in Berlin | 2026-03-29 | 1 calendar day, 23 real hours |
| DST end in Berlin | 2026-10-25 | 1 calendar day, 25 real hours |
| Gap | 2026-03-29 02:30 Berlin | No valid offset |
| Overlap | 2026-10-25 02:30 Berlin | Two valid offsets `+02` and `+01` |
| Both 02:30 occurrences | Overlap, two distinct offsets | Two `Instant`s 1 hour apart |
| Crossing midnight | 23:30 → 00:15 next day | 45 minutes when both full timestamps exist |
| Day/hour arithmetic | Start of 03-29 Berlin +1 day vs +24 hours | 00:00 vs 01:00 next day |
| End exclusive | Event at exact start of next day | Does not belong to prior day |
| End-of-day nanosecond | Immediately before `endExclusive` | Belongs to prior day |
| Event time differs from processing time | Event arrives after midnight | Grouped by event-time date |
| Fixed zone `Asia/Ho_Chi_Minh` | Normal day currently has no offset change | 24-hour normal day; do not assume all zones behave alike |
| Rule version change | Replay under different tzdb | Versioned, discrepancy controlled |
| Bad data | Timestamp missing offset or ambiguous local time | Halt/quarantine or apply explicit resolution policy |

### Invariants That Catch Pipeline Bugs

1. **Day partitioning:** for a fixed zone, each `Instant` belongs to exactly one local day; when grouping by `toLocalDate()`, no valid record maps to two days.
2. **Non-overlapping half-open bounds:** an event at `endExclusive(d)` belongs to day `d+1` (absent special custom calendar rules), never `d`.
3. **Boundary continuity:** `endExclusive(d) == startInclusive(d+1)` under the same `ZoneId`.
4. **Absolute duration:** `Duration.between(startInstant, endInstant)` is signed and independent of display formatting.
5. **Replayability:** identical `Instant` inputs, zone, rule version, and calendar version produce identical daily groupings.
6. **Never substitute local-time string filters for absolute comparisons** during overlaps, as the same clock label appears twice.

### Property-Based Testing

Across thousands of randomly generated `Instant`s in zones with and without DST:

- Converting `Instant → ZonedDateTime(zone) → Instant` must yield back the exact original `Instant`.
- `dayRange(date, zone).contains(instant)` matches `instant.atZone(zone).toLocalDate().equals(date)` for days modeled under valid zone rules.
- Consecutive day windows never overlap at boundaries.
- Never assert every `Duration.between(startOfDay, nextStartOfDay)` equals 24 hours.
- Sum of daily group totals equals overall total across all sales when no filters/duplicates exist, currency matches, and addition is exact.

You do not need an exhaustive academic test run while writing documentation; these properties serve as the blueprint for automated tests in real pipelines.

## 15. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming one day always equals `Duration.ofHours(24)` | Wrong day windows across DST | Use `LocalDate.plusDays(1).atStartOfDay(zone)` |
| Subtracting two `LocalTime` values without dates | Negative or wrong overnight shift duration | Use date+zone timestamps or `Instant` |
| Calling `atZone` on a gap time without checking | Silently shifts nonexistent time | Check `ZoneRules.getValidOffsets` with explicit policy |
| Assuming `LocalDateTime` suffices during overlap | Confuses two events sharing a clock label | Store offset or `Instant` and source |
| Using `+01` year-round for Berlin | Misassigns summer dates/times | Use `ZoneId("Europe/Berlin")` |
| Grouping by UTC day instead of branch day | Wrong regional report | `eventTime.atZone(businessZone).toLocalDate()` |
| Adding 24 hours to find next day start | Wrong across DST | Derive from next calendar day in zone |
| Using inclusive end boundary | Double-counts exact midnight events | Interval `[start, end)` |
| Ending day at "23:59:59" | Drops end-of-day sub-second events | Use `startInclusive/endExclusive` |
| Substituting processing time when event time is missing | Wrong groups; changes on replay | Keep error/quality status; never silently impute |
| Using JVM default timezone | Results depend on execution machine | Pass `ZoneId` explicitly |
| Using a 24-hour TTL for a 25-hour local day | State expires early | Define TTL/retention via actual window end and lateness |
| Looking up FX/reference data by processing time | Wrong historical join | As-of join by event time with explicit source/version |
| Ignoring tzdb version in long-term audits | Replay numbers shift when rules change | Store and synchronize rule versions |

## 16. Practice Exercise

An e-commerce platform has branches in `Europe/Berlin` and `Asia/Ho_Chi_Minh`. Each event carries `eventId`, `branchId`, `amount`, UTC `eventTime`, and `ingestedAt`. The business needs:

- Revenue reports **by local date of each branch**.
- Real-time 5-minute processing windows by event time.
- A delivery SLA of "completed within 24 real hours."
- A scheduled job at "start of the next local day."
- Metric updates when late events arrive within policy limits.
- Reproducible batch reports even if replayed after zone/calendar config updates.

Tasks:

1. Design raw input and normalized DTO `record`s, noting which fields are `Instant`, `ZoneId`, and derived `LocalDate`.
2. Write a function taking `(LocalDate, ZoneId)` and returning `[startInclusive, endExclusive)` in `Instant`; explain why 86,400 seconds must not be added.
3. Compute local days and real durations for `2026-03-29` and `2026-10-25` in Berlin; compare against a normal day in HCMC.
4. Explain how to handle input `2026-10-25 02:30 Europe/Berlin` when offset is omitted; define policies for measured events vs. scheduled appointments.
5. Write a Stream API pipeline grouping revenue by `(branchId, localDate)`, ensuring each sale contributes once after deduplication.
6. Compute 5-minute windows from `Instant` and prove boundary events are never double-counted.
7. Propose how to emit `upsert/retraction` for late events after a day/window has already published.
8. List at least eight test cases covering DST gap/overlap, day start/end, overnight shifts, nanoseconds, differing timezones, replays, and missing-offset timestamp errors.

**Completion criteria:** for any aggregated output, a reviewer can determine **which timezone** the date belongs to, **which `Instant` interval** was used, why that day might be 23 or 25 hours long, and how late events are handled.

## Key Takeaways

**Calendar days, elapsed hours, and local wall-clock times are three distinct concepts.** In Java, use `Instant` and `Duration` for real elapsed time; `LocalDate`/`Period` for calendar dates; and `ZoneId` with `ZonedDateTime` for regional calendars, including DST gaps and overlaps. To compute a business day accurately, derive boundaries from **consecutive local day starts**, convert to `Instant`, and use `[start, end)`.

In DATA_PROCESSING, these decisions directly impact filtering, grouping, effective-time joins, aggregation, watermarks, TTLs, backpressure, and replays. Whenever computations depend on timezones, make **event time, `ZoneId`, rule version, boundaries, and error policies** explicit so results remain explainable, verifiable, and reproducible.
