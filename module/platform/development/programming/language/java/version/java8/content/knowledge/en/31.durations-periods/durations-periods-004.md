# Distinguishing Calendar Days from 24 Hours in Java: Period, Duration, and Time Zones

## 1. Core Mental Model: "One Day" Has at Least Two Meanings

In Java programming, the phrase "add one day" is easily interpreted in two different ways:

1. **A calendar day**: moving from one day on the local calendar to **the next day**, typically keeping the same wall-clock time in that region. For example, an employee is scheduled for **12:00 tomorrow New York time**, not "exactly 86,400 seconds from now".
2. **An exact 24-hour elapsed duration**: adding **24 × 60 × 60 = 86,400 seconds** along the timeline, regardless of whether local clocks change their UTC offset during that span. For example, a token expires **exactly 24 hours after issuance**.

In regions observing **daylight saving time (DST)**, a civil calendar day can be **23 hours** long when clocks spring forward, or **25 hours** long when clocks fall back. Some regional rule changes also involve shifts that are not whole hours. Therefore, **"a calendar day" is not always synonymous with "24 real elapsed hours"**.

Classes in `java.time` express the intended meaning cleanly:

- `LocalDate`: **calendar date** (year/month/day), storing neither time of day nor time zone.
- `Period`: **calendar year/month/day** amount, such as `Period.ofDays(1)`.
- `Duration`: **elapsed seconds and nanoseconds** amount, such as `Duration.ofHours(24)`.
- `Instant`: **point on the timeline**, unattached to any fixed local wall clock.
- `ZoneId`: **region with date-dependent offset rules**, e.g., `America/New_York`.
- `ZonedDateTime`: local date and time bound to **regional time-zone rules**, so adding by days and adding by hours can differ.
- `LocalDateTime`: date/time **without a `ZoneId`**, so it cannot know whether an actual day in that region is 23 or 25 hours long.

These are current APIs since Java 8, not legacy knowledge. All runnable demo programs in this article use **Java 17+**. This article focuses specifically on **"Distinguishing Calendar Days from 24 Hours"** within the **"Time Intervals"** group, rather than becoming a general tutorial on every date-time method.

### After This Lesson You Will Be Able To

- Choose `Period.ofDays(1)` or `Duration.ofDays(1)` according to the intended semantics.
- Distinguish `ZonedDateTime.plusDays(1)` from `plusHours(24)` and `plus(Duration.ofDays(1))`.
- Compute how long a **local calendar day actually lasts** using two day boundaries in a `ZoneId`, rather than assuming 24 hours.
- Understand that `ChronoUnit.DAYS.between` depends on input types and is not identical to a count of 24-hour intervals.
- Handle **DST gaps** (nonexistent local times) and **overlaps** (repeated local times), and understand default policies.
- Design deadlines, appointments, billing cycles, daily jobs, and calendar reports without confusing them with elapsed time.
- Write stable tests using fixed data and `Clock.fixed(...)`, rather than testing only on ordinary days.

## 2. Why Are There 23-Hour or 25-Hour Days?

Many geographic regions shift their UTC offset seasonally:

- **At the start of daylight saving time (spring forward):** clocks are moved forward. A range of local wall-clock times is skipped; a single calendar day can be only **23 hours** long.
- **At the end of daylight saving time (fall back):** clocks are moved backward. A range of local wall-clock times occurs twice; a single calendar day can be **25 hours** long.
- **Days with no offset transition:** typically **24 hours** long in the Java Time model.

Real examples from `America/New_York` rules:

| Local Date | Situation | Length from Start of Day to Start of Next Day |
| --- | --- | ---: |
| 2024-03-09 | Before spring forward | 24 hours |
| **2024-03-10** | Transitions from UTC-05:00 to UTC-04:00 | **23 hours** |
| 2024-03-11 | After clock change | 24 hours |
| **2024-11-03** | Transitions from UTC-04:00 back to UTC-05:00 | **25 hours** |
| 2024-11-04 | After clock change | 24 hours |

These dates are **specific historical events that occurred**, requiring no prediction of future DST rules. Systems running different tzdb/JDK releases may update regional rules, so future-date logic should rely on `ZoneId` and current runtime rules rather than hardcoding transition dates for all years.

Visualizing the spring transition day:

```text
New York, 2024-03-10
01:59:59 -05:00
        ↓ clocks spring forward
03:00:00 -04:00

Local times 02:00..02:59 do not exist.
From 00:00 on the 10th to 00:00 on the 11th = 23 elapsed hours.
```

And the fall transition day:

```text
New York, 2024-11-03
01:59:59 -04:00
        ↓ clocks fall back
01:00:00 -05:00

The range 01:00..01:59 occurs twice with two different offsets.
From 00:00 on the 3rd to 00:00 on the 4th = 25 elapsed hours.
```

**Do not assume** every DST shift is always exactly one hour. `java.time.zone.ZoneOffsetTransition` can describe other offset shifts, and some regions have skipped an entire calendar date. The durable principle is: **the length of a local day must be calculated from `ZoneId` rules and the specific date**.

## 3. `Period.ofDays(1)` Is Not `Duration.ofDays(1)`

Two similar-looking expressions express **different time domains**:

```java
Period calendarDay = Period.ofDays(1);
Duration elapsedDay = Duration.ofDays(1);

System.out.println(calendarDay); // P1D
System.out.println(elapsedDay);  // PT24H
```

In `java.time`:

| Property | `Period` | `Duration` |
| --- | --- | --- |
| Internal units | Calendar years, months, days | Seconds and nanosecond fraction |
| One "day" | One calendar day step | **86,400 seconds** |
| Example | `Period.ofDays(1)` | `Duration.ofDays(1)`, equivalent to `ofHours(24)` |
| Suitable for | Tomorrow at the same local time, calendar terms | TTL, timeout, elapsed time |
| Behavior when applied to `ZonedDateTime` across DST | May change UTC offset while keeping local day meaning | Preserves elapsed seconds on the timeline |
| One month | `Period.ofMonths(1)` has calendar meaning | No fixed 1-month length in seconds |

**API detail:** `Duration.ofDays(n)` is defined as **n × 86,400 seconds**, without asking which local date is involved. Conversely, `Period.ofDays(1)` simply means "1 day in the calendar"; to know exactly how many seconds elapse, it must be applied to a point in time that has a date and time-zone rules.

### 3.1. Same Representation of "1 Day", Different Result on ZonedDateTime

```java
ZoneId zone = ZoneId.of("America/New_York");
ZonedDateTime start = ZonedDateTime.of(
        2024, 3, 9, 12, 0, 0, 0, zone);

ZonedDateTime byCalendar = start.plus(Period.ofDays(1));
ZonedDateTime byElapsed = start.plus(Duration.ofDays(1));
```

Exact results:

```text
start      = 2024-03-09T12:00-05:00[America/New_York]
byCalendar = 2024-03-10T12:00-04:00[America/New_York]
byElapsed  = 2024-03-10T13:00-04:00[America/New_York]
```

Same target date, yet **different displayed times**. `byCalendar` preserves 12:00 on the next day per zone rules, so it is only **23 hours** after `start` on the timeline; `byElapsed` is exactly **24 hours** after `start`, so once clocks jump forward it lands on 13:00.

### 3.2. A Calendar Day Is Defined by Calendar System and Display Zone

`Period` operates in the ISO calendar system (standard classes `LocalDate` and `ZonedDateTime` use the ISO calendar). Certain non-ISO calendars have their own date/amount types in `java.time.chrono`. Do not treat "calendar day" as an operation on `Instant` without context: `Instant` carries no local calendar date.

Using `Period.ofDays(1)` does not attach a time zone by itself; only when added to an appropriate date/time type does it produce a calendar result.

## 4. `ZonedDateTime.plusDays(1)` and `plusHours(24)` Are Two Different Operations

`ZonedDateTime` has two important "timelines":

- **Local timeline:** the date and time someone living in that region sees on the clock.
- **Instant timeline:** absolute time after accounting for UTC offset.

By the `ZonedDateTime` contract, **day-based** operations like `plusDays` operate on the local timeline; **hour-based** operations like `plusHours` operate on the instant timeline.

Suppose in New York:

```java
ZonedDateTime spring = ZonedDateTime.of(
        2024, 3, 9, 12, 0, 0, 0,
        ZoneId.of("America/New_York"));

ZonedDateTime calendarNext = spring.plusDays(1);
ZonedDateTime exactly24h = spring.plusHours(24);
```

Results:

```text
spring       = 2024-03-09T12:00-05:00[America/New_York]
calendarNext = 2024-03-10T12:00-04:00[America/New_York]
exactly24h   = 2024-03-10T13:00-04:00[America/New_York]
```

Comparison table:

| Intent | Recommended Call | Why |
| --- | --- | --- |
| "Tomorrow **at the same wall-clock hour** in New York" | `spring.plusDays(1)` | Adds a calendar day in the zone |
| "**Exactly 24 hours** from now" | `spring.plusHours(24)` | Keeps exact elapsed 86,400 seconds |
| "One calendar-day `Period`" | `spring.plus(Period.ofDays(1))` | Equivalent in semantics to `plusDays(1)` |
| "One 24-hour `Duration`" | `spring.plus(Duration.ofDays(1))` | Equivalent to 24 elapsed hours |
| "Absolute instant 24 hours later" | `spring.toInstant().plus(Duration.ofHours(24))` | Explicitly states the absolute timeline |

**Important warning:** `ZonedDateTime.plus(1, ChronoUnit.DAYS)` adds a calendar day, whereas `plus(24, ChronoUnit.HOURS)` adds a 24-hour duration. The fact that `ChronoUnit.DAYS.getDuration()` has an estimated value of 24 hours **does not** turn calendar days into 24 hours in every region.

### 4.1. Fall Transition Day: The Effect Reverses

Starting from `2024-11-02 12:00` in New York:

```java
ZonedDateTime fall = ZonedDateTime.of(
        2024, 11, 2, 12, 0, 0, 0,
        ZoneId.of("America/New_York"));

ZonedDateTime calendarNext = fall.plusDays(1);
ZonedDateTime exactly24h = fall.plusHours(24);
```

Results:

```text
fall         = 2024-11-02T12:00-04:00[America/New_York]
calendarNext = 2024-11-03T12:00-05:00[America/New_York]
exactly24h   = 2024-11-03T11:00-05:00[America/New_York]
```

This time `calendarNext` is **25 hours** after `fall` because the local clock moved back one hour. Adding **exactly 24 hours** produces 11:00 the next day, one hour earlier than "same clock hour".

### 4.2. For Times in a Gap or Overlap, plusDays May Adjust Local Time

Saying `plusDays(1)` "preserves the time" describes the **common** goal, not an absolute guarantee when the target time **does not exist**. If adding days puts the local time into a gap, `ZonedDateTime` adjusts forward to a valid instant; if it falls into an overlap, it tries to retain the previous offset if valid, otherwise typically choosing the earlier offset per contract.

Therefore, an appointment at "02:30 every day" in a DST region must define a **policy**: skip the occurrence, shift the time, or apply another resolution rule. Merely calling `plusDays(1)` and trusting the hour will always stay intact is insufficient for all business cases.

## 5. Counting Calendar Days Differs from Computing Elapsed Hours

This case easily tricks tests:

```java
ZonedDateTime start = ZonedDateTime.of(
        2024, 3, 9, 12, 0, 0, 0,
        ZoneId.of("America/New_York"));
ZonedDateTime next = start.plusDays(1);

long calendarDays = ChronoUnit.DAYS.between(start, next); // 1
long elapsedHours = Duration.between(start, next).toHours(); // 23
```

`ChronoUnit.DAYS.between(start, next)` on two `ZonedDateTime`s in the same zone uses the day-unit rule on the **local timeline**; `Duration.between(start, next)` computes elapsed time based on instants.

When converting both to `Instant`:

```java
long complete24hDays = ChronoUnit.DAYS.between(
        start.toInstant(), next.toInstant()); // 0
```

Because only **23 hours** have elapsed, it has not yet reached one full 24-hour day unit. The name `DAYS` in both calls looks identical, yet **different temporal types** yield different semantics under DST.

### 5.1. `ChronoUnit.DAYS.between(LocalDate, LocalDate)`

With just two dates, counting date boundaries is clearest:

```java
LocalDate first = LocalDate.of(2024, 3, 9);
LocalDate second = LocalDate.of(2024, 3, 10);
long days = ChronoUnit.DAYS.between(first, second); // 1
```

This result is **not directly affected by DST** because `LocalDate` has no zone. It returns the number of ISO calendar days between the two points, not how many hours the user experiences during those two days.

**Watch out for "inclusive of both endpoints":** `ChronoUnit.DAYS.between(first, second)` measures day distance by **boundaries**, and does not add 1 for inclusivity. For example, from day 9 to day 10 is a distance of **1 day**, whereas a report saying "including both the 9th and the 10th" might list **2 days**. Define the policy clearly before calculating.

### 5.2. With Only LocalDateTime, DST Cannot Be Known

```java
LocalDateTime first = LocalDateTime.of(2024, 3, 9, 12, 0);
LocalDateTime second = LocalDateTime.of(2024, 3, 10, 12, 0);

long hoursWithoutZone = Duration.between(first, second).toHours(); // 24
```

The result is **24 hours in local date-time fields**, not proof that 24 hours elapsed on the New York timeline. Once `ZoneId.of("America/New_York")` is properly attached per rules, that pair of local times corresponds to two `Instant`s **23 hours** apart.

This is why you should not store a bare `LocalDateTime` as an **absolute point in time** for cross-timezone timeouts, deadlines, and SLAs.

### 5.3. `Duration.toDays()` Does Not Count Calendar Days

`Duration.toDays()` converts a duration into **whole 24-hour units** via division of seconds; for a 23-hour duration, it returns 0, not 1 calendar day. For 25 hours, it returns 1 (with 1 hour remaining). Do not use `duration.toDays()` to count days on an invoice or date transitions in a user's region.

## 6. Computing the Actual Length of a Local Day

When you need to know **how many real elapsed hours a specific date has in a region**, the clearest approach is measuring from **start of this day** to **start of the next day** in that zone:

```java
static Duration actualCalendarDateLength(
        LocalDate date, ZoneId zone) {
    ZonedDateTime start = date.atStartOfDay(zone);
    ZonedDateTime next = date.plusDays(1).atStartOfDay(zone);
    return Duration.between(start.toInstant(), next.toInstant());
}
```

This is an **illustrative method** requiring `import java.time.*;`. Inputs must be a valid date/zone; if `date.plusDays(1)` exceeds `LocalDate` bounds, it can throw `DateTimeException`.

For the 2024 dates discussed earlier:

```text
actualCalendarDateLength(2024-03-10, America/New_York) = PT23H
actualCalendarDateLength(2024-11-03, America/New_York) = PT25H
actualCalendarDateLength(2024-03-10, UTC)              = PT24H
```

**Do not simply compute** `Duration.between(date.atStartOfDay(), date.plusDays(1).atStartOfDay())` because those two `LocalDateTime` values **have no zone**, so they always describe 24 wall-clock hours even when an hour was skipped.

### 6.1. `atStartOfDay(ZoneId)` Is Not Always 00:00

`LocalDate.atStartOfDay(zone)` returns the **earliest valid time of the day in that zone**, which may not be `00:00` if the time zone shifts its offset right at midnight. In rare historical cases, entire dates were skipped due to major time-zone changes.

Therefore, when filtering data by **local date**, compute **both boundaries via zone rules**, rather than concatenating `"T00:00"` and blindly applying a fixed offset.

### 6.2. Local Day Boundaries Form a Half-Open Interval

A suitable definition for many event queries:

```text
[startOfDay(date, zone), startOfDay(date.plusDays(1), zone))
```

- **Includes** the start of the day.
- **Excludes** the start of the next day.
- Prevents the same event from falling into two days when chaining consecutive intervals.
- Avoids assuming `"23:59:59.999999999"` is a valid endpoint across every DB precision.

Example filtering an `Instant event`:

```java
LocalDate day = LocalDate.of(2024, 3, 10);
ZoneId zone = ZoneId.of("America/New_York");
Instant from = day.atStartOfDay(zone).toInstant();
Instant to = day.plusDays(1).atStartOfDay(zone).toInstant();

boolean inDay = !event.isBefore(from) && event.isBefore(to);
```

This snippet is inside a method where `Instant event` already exists. Do not use `to = from.plus(Duration.ofDays(1))` to determine the end boundary, because on a DST day, `to` could be **01:00 of the following day** (short day) or **23:00 of the same day** (long day).

**Skipped-date case:** If a region historically skipped an entire civil date, the two interval endpoints may coincide: the interval for that day is empty under the interval policy. Systems should clarify whether skipped dates are accepted rather than assuming every `LocalDate` in every `ZoneId` always contains 24 hours of events.

## 7. Gap and Overlap: A Local Time May Not Exist or May Have Two Instants

`ZonedDateTime` and `ZoneId` must handle cases where local time does not map 1-to-1 to an `Instant`.

### 7.1. DST Gap: Clocks Spring Forward

In New York, `2024-03-10T02:30` does not exist. Checking:

```java
ZoneId ny = ZoneId.of("America/New_York");
LocalDateTime missing = LocalDateTime.of(2024, 3, 10, 2, 30);

int validOffsets = ny.getRules().getValidOffsets(missing).size();
// 0
```

Calling:

```java
ZonedDateTime adjusted = missing.atZone(ny);
// 2024-03-10T03:30-04:00[America/New_York]
```

`LocalDateTime.atZone` applies a default rule: a local time in a gap is shifted forward by the gap's duration to a valid instant. This is **the API's default decision**, not proof that a 02:30 appointment actually took place at 03:30. If the application needs to reject impossible schedules, inspect `ZoneRules.getValidOffsets(...)` or use an explicit zoned date-time creation policy instead of accepting the default shift.

### 7.2. DST Overlap: One Hour Occurs Twice

`2024-11-03T01:30` happens twice:

```java
LocalDateTime repeated = LocalDateTime.of(2024, 11, 3, 1, 30);
List<ZoneOffset> offsets =
        ny.getRules().getValidOffsets(repeated);
// Two offsets: -04:00 and -05:00
```

Default creation:

```java
ZonedDateTime earlier = repeated.atZone(ny);
// 2024-11-03T01:30-04:00[America/New_York]

ZonedDateTime later = earlier.withLaterOffsetAtOverlap();
// 2024-11-03T01:30-05:00[America/New_York]
```

Both values share the **same `LocalDateTime`**, yet `earlier.toInstant()` is one hour before `later.toInstant()`. If an application logs or schedules during a repeated hour, **it must decide which occurrence to choose**, rather than storing only the string `"2024-11-03 01:30"`.

### 7.3. When to Use a Fixed `ZoneOffset`?

`ZoneOffset.ofHours(-5)` is a fixed offset: it has no DST rules, so every day in that model is typically 24 hours long. However, `America/New_York` uses `-05` at some times and `-04` at others. Using a fixed offset to represent a store's schedule in a DST city will produce wrong results on transition days.

**Selection rule:**
- Need civil calendar by **location** → `ZoneId` (region ID).
- Need 24h elapsed from a timestamp → `Instant` + `Duration`, then format in a zone if needed.
- Need to convert a timestamp that already carries an offset and needs no regional calendar → `OffsetDateTime` can be suitable, though fixed offsets do not replace `ZoneId` for future schedules.

## 8. A Calendar Month Doesn't Even Have a Fixed Number of Days

The difference between a calendar period and an elapsed duration is not limited to DST. **Months have 28, 29, 30, or 31 days**, so you cannot write "one month = 30 × 24 hours" for all cases.

Example:

```java
LocalDate jan31 = LocalDate.of(2024, 1, 31);
LocalDate nextMonth = jan31.plusMonths(1);
// 2024-02-29
```

This is the contract behavior of `LocalDate.plusMonths`: when the target month has no 31st day, the result clamps to the **last valid day** of that month. In a non-leap year, February normally ends on the 28th.

Compare:

```java
Period oneMonth = Period.ofMonths(1);
// No Duration.ofMonths(1) exists in the standard API.
Duration thirtyDays = Duration.ofDays(30);
// Exactly 30 × 86,400 seconds, not "add one calendar month".
```

Similarly:

```java
LocalDate.of(2024, 2, 28).plusDays(1); // 2024-02-29
LocalDate.of(2025, 2, 28).plusDays(1); // 2025-03-01
```

This is why monthly billing should rely on **`LocalDate` + `Period`/`YearMonth` + end-of-month policy**, rather than assuming every cycle is 30 days or 720 hours.

### 8.1. "Working Day" Is Not Built Into `Period.ofDays(1)`

`Period.ofDays(1)` adds **one calendar day**, including Saturdays, Sundays, and holidays. It has **no** concept of a "company business day". If business logic asks for "2 business days before", you need a separate business/holiday calendar combined with `LocalDate` and the relevant time zone.

Do not convert "business day" into a 24h/48h `Duration`—that is a different concept.

## 9. Business Scenarios: How to Choose "Day" vs. "24 Hours"?

| Scenario | Typically Intended Meaning | Suggested Type/Operation |
| --- | --- | --- |
| OTP/token expires after exactly 24h | Elapsed time | `Instant issuedAt` + `Duration.ofHours(24)` |
| SLA "must respond within 24 hours" | Elapsed 24h if terms mean real time | `Instant` / `Duration` |
| Appointment "12:00 tomorrow in New York" | Calendar day and local time | `ZonedDateTime.plusDays(1)` or build target date with `LocalDate` |
| Revenue report for Mar 10 New York time | All events in the civil day | `LocalDate.atStartOfDay(zone)` for both bounds |
| Deadline "end of tomorrow" in a specific location | Calendar day boundary | Start of next day in zone, using half-open interval |
| Maintain daily job at 08:00 store time | Recurring local wall clock | `LocalDate` + `LocalTime` + `ZoneId` and DST policy |
| Run job steadily every 24 hours | Elapsed 24h | `Instant`/`Duration` or scheduler with explicit fixed delay |
| Hotel booking charged per "night" | Calendar dates / check-in / check-out per agreement | Count `LocalDate` boundaries, explicit policy |
| Equipment rental charged by actual hours | Elapsed seconds/hours | `Duration.between(instants)` |
| Monthly billing cycle | Calendar month | `Period.ofMonths(1)`/`YearMonth`, month-end rule |
| Add "7 working days" | Working days per custom calendar | `LocalDate` + business calendar |
| Measure code execution time | Elapsed monotonic clock | `System.nanoTime()` for measurement, not timestamp |

**There is no single universally right choice for the word "day".** Contract terms or business definitions must decide. One service can calculate return windows in **calendar days** while authentication tokens in the very same service expire after **24 elapsed hours**.

### 9.1. Exact Token TTL

If a token has a 24-hour lifetime from issuance:

```java
Instant issued = Instant.parse("2024-03-09T17:00:00Z");
Instant expires = issued.plus(Duration.ofHours(24));
// 2024-03-10T17:00:00Z
```

These are two `Instant`s exactly 86,400 seconds apart. If displayed in New York, `issued` is `2024-03-09 12:00 -05:00` and `expires` is `2024-03-10 13:00 -04:00`. **Do not use `issued.atZone(ny).plusDays(1)`** to set a TTL if the contract requires 24 hours.

### 9.2. Appointment "Same Time Tomorrow"

If you want 12:00 the next day in New York:

```java
ZoneId ny = ZoneId.of("America/New_York");
ZonedDateTime meeting =
        ZonedDateTime.of(2024, 3, 9, 12, 0, 0, 0, ny);

ZonedDateTime tomorrowSameLocalHour = meeting.plusDays(1);
// 2024-03-10T12:00-04:00[America/New_York]
```

The 23-hour `Instant` difference **is not a bug**: it is the intended behavior of calendar days and local time. If the target hour falls in a gap/overlap, an appropriate DST resolution must be specified.

### 9.3. Reporting by Local Day Instead of Dividing Unix Time by 86400

Given an `Instant event`, determine the day the user sees:

```java
LocalDate localDay = event.atZone(zone).toLocalDate();
```

If you need to query events for a local date, use two boundary `Instant`s as in Section 6. Dividing `event.getEpochSecond() / 86400` only groups by 24-hour blocks from the epoch, **not** by calendar days in every zone.

**Caution with negative numbers:** if manually dividing negative epoch seconds with Java's `/` operator, truncation toward zero differs from the floor division needed for pre-epoch dates. Use the date-time/zone API instead of implementing grouping via integer division.

### 9.4. "Before Day D" and "End of Day D" Cutoffs

Do not construct endpoints like `23:59:59.999` when databases may store different nanosecond/microsecond precisions.

Example requirement to retrieve all events on day `D` in time zone `zone`:

```java
Instant includedFrom = D.atStartOfDay(zone).toInstant();
Instant excludedFrom = D.plusDays(1).atStartOfDay(zone).toInstant();

boolean belongs = !event.isBefore(includedFrom)
        && event.isBefore(excludedFrom);
```

This snippet is inside a method where `LocalDate D`, `ZoneId zone`, and `Instant event` are already defined. Both bounds are calculated **according to zone rules**, not a fixed 24-hour offset.

## 10. Mistake of Using Only `LocalDateTime` to Compute Elapsed Time

`LocalDateTime` represents date and time fields **without a UTC offset**. It cannot uniquely identify an `Instant` across multiple zones or overlaps.

Example:

```java
LocalDateTime a = LocalDateTime.of(2024, 3, 9, 12, 0);
LocalDateTime b = LocalDateTime.of(2024, 3, 10, 12, 0);

long localHours = Duration.between(a, b).toHours(); // 24
```

However, when interpreting those same two values in `America/New_York` on those dates:

```java
ZoneId zone = ZoneId.of("America/New_York");
long timelineHours = Duration.between(
        a.atZone(zone).toInstant(),
        b.atZone(zone).toInstant()).toHours(); // 23
```

This is not a `Duration` bug: the first source **has no zone information**, whereas the second establishes two `Instant`s. If the goal is measuring time-on-the-clock from wall-clock data, `LocalDateTime` can be useful; if the goal is measuring **real elapsed time**, a type with sufficient context is required.

**Do not blindly replace every `LocalDateTime` in a system with `ZonedDateTime`**: applications should select types by meaning. An appointment **whose zone is not yet known** can still be modeled as `LocalDateTime` with a zone stored separately. Just do not treat `LocalDateTime` as an absolute timestamp without a `ZoneId`/offset.

## 11. `ChronoUnit.DAYS`: "One Day Unit" Does Not Dictate How It Applies

In `java.time.temporal.ChronoUnit`:

- `DAYS` is a **date-based unit**.
- `HOURS` is a **time-based unit**.
- `DAYS.getDuration()` returns an **estimated standard length** of 24h for a day; date-based units are **estimated** with respect to the timeline and zones.
- `HOURS.getDuration()` is the exact standard 3,600-second duration of an hour in the API's semantics.

Example:

```java
boolean daysEstimated = ChronoUnit.DAYS.isDurationEstimated();
// true

Duration nominalDay = ChronoUnit.DAYS.getDuration();
// PT24H
```

This is why you must distinguish the **estimated duration of a calendar unit** from **how the unit is applied to a concrete temporal**. On `ZonedDateTime`, adding one `ChronoUnit.DAYS` uses the local timeline; on `Instant`, adding one `DAYS` unit is interpreted as a fixed amount of seconds per `Instant`'s API.

**Do not use `ChronoUnit.DAYS.getDuration().toHours() == 24` as proof that "every local day has 24 hours".** That value is the unit's nominal computational duration, not a reflection of all historical time-zone shifts.

### 11.1. `Period.between` and `ChronoUnit.DAYS.between`

`Period.between(LocalDate start, LocalDate end)` returns **years, months, and days in calendar structure**. `ChronoUnit.DAYS.between(start, end)` returns **total calendar day difference**. The two measurements have different formats and purposes.

Example:

```java
LocalDate from = LocalDate.of(2024, 1, 1);
LocalDate to = LocalDate.of(2024, 3, 1);

Period calendarParts = Period.between(from, to); // P2M
long totalCalendarDays = ChronoUnit.DAYS.between(from, to); // 60
```

2024 is a leap year, so those two months have 31 + 29 = 60 days. `Period` says "2 calendar months", while the day difference is 60. Do not arbitrarily equate `P2M` to 60 days for **all** two-month intervals.

## 12. DST Is Not an Issue for Every ZoneId

Some regions during certain eras do not change offset within the year. For example, `Asia/Ho_Chi_Minh` currently uses UTC+07:00 and has no annual DST; normal operating days today measure 24 hours. However, you should not infer that **all regions, all years, and all days** behave that way.

The right modeling choices remain:

- Stores, users, and civil schedules: store regional `ZoneId` (when relevant).
- Timestamps of occurred events: store `Instant`.
- Elapsed durations: use `Duration`.
- Calendar periods in days/months/years: use `Period`/`LocalDate`/`YearMonth`.

**Note on historical offsets:** Even places currently without DST may have had historical UTC offset changes due to administrative decisions. Do not hardcode "this region is always +07:00" when processing historical data.

### 12.1. Fixed ZoneOffset Cannot Model DST

`ZoneOffset.ofHours(-5)` is always -05:00. Calculating 2024-03-10 with a fixed offset yields 24 hours, whereas using `America/New_York` makes that day 23 hours long because it shifts to -04:00. If an application only stores a snapshot offset without storing the `ZoneId`, it may lack the information needed to deduce **12:00 tomorrow in that region's local time**.

### 12.2. DST Is a Policy Issue, Not Just Addition

For a recurring appointment at 02:30, that hour may be missing during a gap. For a 01:30 appointment, that hour may occur twice during an overlap. **Software must decide** whether to shift to the nearest valid time, skip the occurrence, pick the earlier/later occurrence, or prompt the user for confirmation. No single default fits every schedule and business contract.

## 13. Complete Java 17+ Program: Measuring 23/25-Hour Days, Gaps, and Overlaps

This program uses actual 2024 dates in New York and `Clock.fixed`. It validates directly using custom assertions without depending on the host machine's current date or time.

Create file **`CalendarDayVs24HoursDemo.java`**:

```java
import java.time.*;
import java.time.temporal.*;
import java.util.*;

public class CalendarDayVs24HoursDemo {
    static void check(boolean ok, String label) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    static long dayLengthHours(LocalDate date, ZoneId zone) {
        ZonedDateTime first = date.atStartOfDay(zone);
        ZonedDateTime next = date.plusDays(1).atStartOfDay(zone);
        return Duration.between(
                first.toInstant(), next.toInstant()).toHours();
    }

    public static void main(String[] args) {
        ZoneId ny = ZoneId.of("America/New_York");

        ZonedDateTime spring = ZonedDateTime.of(
                2024, 3, 9, 12, 0, 0, 0, ny);
        ZonedDateTime springCalendar = spring.plusDays(1);
        ZonedDateTime springElapsed =
                spring.plus(Duration.ofHours(24));

        check(Duration.between(
                spring, springCalendar).toHours() == 23,
                "spring 23");
        check(springElapsed.toLocalTime().equals(
                LocalTime.of(13, 0)), "spring 24");

        System.out.println("springStart=" + spring);
        System.out.println("springPlusCalendarDay=" + springCalendar);
        System.out.println("springPlus24Hours=" + springElapsed);
        System.out.println("springElapsedToSameWallHour=" +
                Duration.between(
                        spring, springCalendar).toHours());
        System.out.println("springCalendarDaysBetween=" +
                ChronoUnit.DAYS.between(spring, springCalendar));
        System.out.println("springInstant24hDaysBetween=" +
                ChronoUnit.DAYS.between(
                        spring.toInstant(),
                        springCalendar.toInstant()));
        System.out.println("springLocalDateTimeHoursBetween=" +
                Duration.between(
                        spring.toLocalDateTime(),
                        springCalendar.toLocalDateTime()).toHours());

        ZonedDateTime fall = ZonedDateTime.of(
                2024, 11, 2, 12, 0, 0, 0, ny);
        ZonedDateTime fallCalendar = fall.plusDays(1);
        ZonedDateTime fallElapsed = fall.plusHours(24);

        check(Duration.between(fall, fallCalendar).toHours() == 25,
                "fall 25");
        check(fallElapsed.toLocalTime().equals(
                LocalTime.of(11, 0)), "fall 24");

        System.out.println("fallStart=" + fall);
        System.out.println("fallPlusCalendarDay=" + fallCalendar);
        System.out.println("fallPlus24Hours=" + fallElapsed);
        System.out.println("fallElapsedToSameWallHour=" +
                Duration.between(fall, fallCalendar).toHours());

        System.out.println("springDateHours=" +
                dayLengthHours(LocalDate.of(2024, 3, 10), ny));
        System.out.println("fallDateHours=" +
                dayLengthHours(LocalDate.of(2024, 11, 3), ny));
        System.out.println("utcSpringDateHours=" +
                dayLengthHours(LocalDate.of(2024, 3, 10),
                        ZoneOffset.UTC));
        System.out.println("fixedNewYorkOffsetHours=" +
                dayLengthHours(LocalDate.of(2024, 3, 10),
                        ZoneOffset.ofHours(-5)));

        LocalDate feb = LocalDate.of(2024, 2, 28);
        System.out.println("feb28PlusCalendarDay=" + feb.plusDays(1));
        System.out.println("jan31PlusCalendarMonth=" +
                LocalDate.of(2024, 1, 31).plusMonths(1));
        System.out.println("calendarPeriodOneDay=" +
                Period.ofDays(1));
        System.out.println("elapsedDurationOneDay=" +
                Duration.ofDays(1));

        LocalDateTime gap = LocalDateTime.of(
                2024, 3, 10, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(
                2024, 11, 3, 1, 30);

        check(ny.getRules().getValidOffsets(gap).isEmpty(),
                "gap");
        check(ny.getRules().getValidOffsets(overlap).size() == 2,
                "overlap");

        System.out.println("gapValidOffsets=" +
                ny.getRules().getValidOffsets(gap).size());
        System.out.println("gapAdjusted=" + gap.atZone(ny));
        System.out.println("overlapValidOffsets=" +
                ny.getRules().getValidOffsets(overlap).size());
        System.out.println("overlapEarlier=" +
                overlap.atZone(ny));
        System.out.println("overlapLater=" +
                overlap.atZone(ny).withLaterOffsetAtOverlap());

        System.out.println("apparentSameDate=" +
                spring.toLocalDate().equals(
                        springCalendar.toLocalDate()));

        Clock fixed = Clock.fixed(
                Instant.parse("2024-03-10T06:30:00Z"), ny);
        System.out.println("fixedClock=" +
                ZonedDateTime.now(fixed));

        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run:

```bash
javac CalendarDayVs24HoursDemo.java
java CalendarDayVs24HoursDemo
```

**Exact expected stdout:**

```text
springStart=2024-03-09T12:00-05:00[America/New_York]
springPlusCalendarDay=2024-03-10T12:00-04:00[America/New_York]
springPlus24Hours=2024-03-10T13:00-04:00[America/New_York]
springElapsedToSameWallHour=23
springCalendarDaysBetween=1
springInstant24hDaysBetween=0
springLocalDateTimeHoursBetween=24
fallStart=2024-11-02T12:00-04:00[America/New_York]
fallPlusCalendarDay=2024-11-03T12:00-05:00[America/New_York]
fallPlus24Hours=2024-11-03T11:00-05:00[America/New_York]
fallElapsedToSameWallHour=25
springDateHours=23
fallDateHours=25
utcSpringDateHours=24
fixedNewYorkOffsetHours=24
feb28PlusCalendarDay=2024-02-29
jan31PlusCalendarMonth=2024-02-29
calendarPeriodOneDay=P1D
elapsedDurationOneDay=PT24H
gapValidOffsets=0
gapAdjusted=2024-03-10T03:30-04:00[America/New_York]
overlapValidOffsets=2
overlapEarlier=2024-11-03T01:30-04:00[America/New_York]
overlapLater=2024-11-03T01:30-05:00[America/New_York]
apparentSameDate=false
fixedClock=2024-03-10T01:30-05:00[America/New_York]
ALL CHECKS PASSED
```

### 13.1. Output Analysis by Group

**Spring group:**

- `springStart` is at `-05:00`; the same clock hour on the next day has switched to `-04:00`. Computing elapsed time with `Duration.between` gives **23 hours**, even though `ChronoUnit.DAYS.between` on the two `ZonedDateTime`s gives **1 calendar day**.
- When adding an exact 24 hours, `springPlus24Hours` becomes **13:00**. Observing only local time without the offset can mislead someone into thinking an extra hour was added—in reality, it preserves 86,400 seconds.
- `springInstant24hDaysBetween=0` because the two `Instant`s are only 23 hours apart. `springLocalDateTimeHoursBetween=24` because `LocalDateTime` has no awareness of DST.

**Fall group:**

- `fallStart` is at `-04:00`; after one calendar day it moves to `-05:00`, and total elapsed time is **25 hours**.
- `fallPlus24Hours` becomes **11:00** the next day. This feels counterintuitive if you assume "24 hours = tomorrow same time", yet is completely accurate along the timeline.

**Day length and offset group:**

- Spring day in New York is 23 hours long; fall day is 25 hours long.
- The same spring date in UTC or fixed offset `-05:00` is **24 hours** long, demonstrating that **`ZoneId`** and **`ZoneOffset`** cannot be treated as equivalent for schedules with DST.

**Calendar group:**

- 2024 is a leap year, so `2024-02-28.plusDays(1)` becomes `2024-02-29`.
- `2024-01-31.plusMonths(1)` clamps to `2024-02-29`, unlike adding a fixed number of days.
- `Period.ofDays(1)` prints `P1D`; `Duration.ofDays(1)` prints `PT24H`. The two types do not share semantics when added to zoned time across DST.

**Gap/overlap group:**

- `gapValidOffsets=0`: `02:30` on Mar 10 does not exist; default `atZone` rules shift it to 03:30.
- `overlapValidOffsets=2`: `01:30` on Nov 3 occurs twice. `withLaterOffsetAtOverlap` selects the second occurrence, one hour later on the timeline.
- `Clock.fixed` keeps tests deterministic: UTC `06:30` on Mar 10 corresponds to local `01:30 -05:00` in New York prior to the clock jump.

## 14. Common Application Bugs

### Bug 1: Using `Duration.ofDays(1)` for an Appointment "Tomorrow at the Same Time"

With DST, adding exactly 24 hours can yield 11:00 or 13:00 instead of 12:00. **Fix:** use calendar day `plusDays(1)` or build target `LocalDate` + `LocalTime` + `ZoneId` according to gap/overlap policies.

### Bug 2: Using `plusDays(1)` for a 24-Hour Token TTL

On DST transition days, the time-to-live becomes 23h or 25h. **Fix:** store `Instant` and add `Duration.ofHours(24)` for TTL.

### Bug 3: Computing Report Days via `startInstant.plus(Duration.ofDays(1))`

The report interval drifts past local day boundaries on offset-change days. **Fix:** compute boundaries `date.atStartOfDay(zone)` and `date.plusDays(1).atStartOfDay(zone)`, then use `[from, to)`.

### Bug 4: Treating `LocalDateTime` as a Zoned Timestamp

`Duration.between(LocalDateTime, LocalDateTime)` lacks DST; a `LocalDateTime` in a gap/overlap may not map uniquely to an `Instant`. **Fix:** supply a valid `ZoneId`/offset or use `Instant` when real elapsed time is needed.

### Bug 5: Grouping by `epochSecond / 86400`

This produces standard 24-hour blocks from the epoch, not local dates in a region. **Fix:** use `event.atZone(zone).toLocalDate()` or local day boundaries.

### Bug 6: Thinking `ChronoUnit.DAYS.getDuration() == PT24H` Proves Calendar Days Are Always 24 Hours

`ChronoUnit.DAYS` is a date-based unit with an **estimated** duration. **Fix:** distinguish calendar addition from elapsed addition; convert endpoints to `Instant` when needing actual hours.

### Bug 7: Lacking a DST Gap/Overlap Policy

A 02:30 appointment may not exist; 01:30 may happen twice. **Fix:** check `ZoneRules.getValidOffsets`, decide whether to reject/reschedule, and pick the offset per requirements.

### Bug 8: Assuming a Month Is 30 Days

`Period.ofMonths(1)` is not equivalent to `Duration.ofDays(30)`. **Fix:** use `LocalDate.plusMonths`/`YearMonth` and end-of-month policies.

### Bug 9: Treating "Working Day" as Calendar Day

`plusDays(1)` still steps across weekends and holidays. **Fix:** integrate an appropriate business calendar/holiday policy. Do not replace it with a fixed amount of seconds.

### Bug 10: Treating a Fixed `ZoneOffset` as Equivalent to a Regional `ZoneId`

Fixed offsets know nothing of DST or historical/future rule changes. **Fix:** store the region ID when a schedule is tied to a location.

### Bug 11: Testing Dates and Times Only in UTC

UTC hides DST bugs. **Fix:** include tests in regions with gaps and overlaps, such as New York on specific historical dates.

### Bug 12: Testing `now()` Directly and Expecting a Fixed Hour

Results depend on the host machine and execution time. **Fix:** inject `Clock` and use `Clock.fixed` when testing business rules.

### Bug 13: Storing "End of Day" as 23:59:59.999

Databases may support higher precision; events after that timestamp still belong to the same day. **Fix:** use `event < nextDayStart` rather than hardcoding a maximum time of day.

### Bug 14: Catching Everything or Treating Adjusted Times as Business-Valid

`atZone` has a default policy when a local time does not exist, but that does not mean an appointment at "02:30" should silently become "03:30". **Fix:** validate and document the resolution policy, notifying users if a schedule is adjusted.

## 15. Testing Boundaries and Date Rules

| Test | Input | Expected |
| --- | --- | --- |
| Add 1 calendar day before spring DST | New York 2024-03-09 12:00 | 2024-03-10 12:00 -04, elapsed 23h |
| Add 24 hours before spring DST | New York 2024-03-09 12:00 | 2024-03-10 13:00 -04 |
| Add 1 calendar day before fall DST | New York 2024-11-02 12:00 | 2024-11-03 12:00 -05, elapsed 25h |
| Add 24 hours before fall DST | New York 2024-11-02 12:00 | 2024-11-03 11:00 -05 |
| Spring day length | 2024-03-10, New York | 23h |
| Fall day length | 2024-11-03, New York | 25h |
| Same date with fixed offset | 2024-03-10, -05:00 | 24h |
| Same date with UTC | 2024-03-10, UTC | 24h |
| LocalDate + 1 day in leap year | 2024-02-28 | 2024-02-29 |
| LocalDate + 1 month at month-end | 2024-01-31 | 2024-02-29 |
| `ChronoUnit.DAYS` on ZonedDateTime | Two noon points 1 calendar day apart across spring | 1 |
| `ChronoUnit.DAYS` on Instant | Two Instants 23h apart | 0 |
| `Duration.between` on LocalDateTime | Two LocalDateTimes at the same time on consecutive days | 24h (unaware of DST) |
| Gap | 2024-03-10 02:30, New York | 0 valid offsets |
| Overlap | 2024-11-03 01:30, New York | 2 valid offsets |
| Instant round-trip | `zdt.toInstant().atZone(zone)` | Preserves the same Instant |
| Fixed clock | 2024-03-10T06:30Z in New York | 01:30 -05 |

**Do not test against thread counts or current wall-clock time**; dates and times need deterministic expectations from fixed data. In multi-region systems, add regions without current DST and regions with special DST rules as dictated by real business scope.

### 15.1. Crucial Invariant When Converting Zones

`ZonedDateTime.withZoneSameInstant(newZone)` preserves the `Instant`; `withZoneSameLocal(newZone)` tries to keep the local date-time, which may change the `Instant`. These two methods mirror the two concepts "same real point in time" and "same wall-clock time". Never change zones merely by editing offset string characters.

## 16. Exercises and Answers

**Exercise 1.** How many seconds exactly is `Duration.ofDays(1)` equivalent to?

**Answer:** **86,400 seconds** (`Duration.ofHours(24)`). This does not assert that every local day is also 86,400 seconds long.

**Exercise 2.** Does adding `Period.ofDays(1)` to a `ZonedDateTime` in New York before spring DST preserve 12:00?

**Answer:** In the 2024-03-09 12:00 example, the result is 2024-03-10 12:00 -04:00, 23 hours later. However, if the target hour falls inside a gap, the API may adjust the time per zone rules.

**Exercise 3.** Why does `plusHours(24)` from noon on Mar 9, 2024 in New York give 13:00 on Mar 10?

**Answer:** Local clocks sprang forward one hour. Adding 24 elapsed hours preserves seconds on the timeline, so the displayed hour is one hour later.

**Exercise 4.** Why is `plusDays(1)` from noon on Nov 2, 2024 in New York 25 hours earlier than noon on Nov 3?

**Answer:** Clocks fell back one hour on Nov 3; the interval between the same local hour on two consecutive days is 25 hours.

**Exercise 5.** What end boundary should a daily report for Mar 10, 2024 in New York compute?

**Answer:** Compute `2024-03-11.atStartOfDay(America/New_York)` and take its `Instant` as the exclusive upper bound. Do not take the start of Mar 10 plus 24 hours.

**Exercise 6.** `ChronoUnit.DAYS.between` on two consecutive noon `ZonedDateTime`s across DST returns 1, while on their two `Instant`s it returns 0. Is that contradictory?

**Answer:** No. `ZonedDateTime` applies days on the local timeline, whereas `Instant` counts standard 24-hour blocks; the two `Instant`s are only 23h apart.

**Exercise 7.** Is `LocalDateTime.of(2024,3,10,2,30)` valid? Does it occur in New York?

**Answer:** The `LocalDateTime` is valid because it has no zone. However, in New York, that local time lies in a DST gap and does not correspond to a valid `Instant` on that day's local clocks.

**Exercise 8.** Does `2024-11-03 01:30` in New York uniquely identify a single `Instant`?

**Answer:** No. It occurs twice, with -04:00 and -05:00; the business logic must choose the offset/occurrence.

**Exercise 9.** What date is `LocalDate.of(2024,1,31).plusMonths(1)`?

**Answer:** `2024-02-29`, because it is a leap year and Java clamps to the last valid day of the target month.

**Exercise 10.** To make a token expire after exactly 24h, choose `Period.ofDays(1)` or `Duration.ofHours(24)`?

**Answer:** `Duration.ofHours(24)` on the issuance `Instant`.

**Exercise 11.** Can "a holiday after 2 working days" be computed with `Period.ofDays(2)` alone?

**Answer:** No. Business days require a working calendar, weekends, and specific holidays; `Period.ofDays` represents calendar days only.

**Exercise 12.** Is a `LocalDate` in a region with historical offset changes guaranteed to be 24h long?

**Answer:** No. Use `LocalDate.atStartOfDay(zone)` for that day and the next, and compare the two `Instant`s. Some regional transitions do not follow the standard 1-hour DST pattern.

**Exercise 13.** Why should you avoid storing "end of day" as `23:59:59.999`?

**Answer:** It can miss events at higher micro/nanosecond precision and complicates boundary logic. Use an exclusive upper bound at the start of the next day in the `ZoneId`.

**Exercise 14.** When running tests involving the current time, why is `Clock.fixed(...)` better than default `ZonedDateTime.now()`?

**Answer:** It fixes the instant and zone deterministically, independent of the environment, enabling accurate testing before/after DST or on boundaries.

## 17. Decision Workflow for Any Requirement Containing the Word "Day"

**Step 1 — Ask "calendar date or number of seconds?".** If you need a day seen by users, pick `LocalDate`/`Period` and `ZoneId`. If you need exact 86,400 seconds, pick `Instant`/`Duration`.

**Step 2 — Identify the location where the day is evaluated.** Mar 10 in New York does not share the same `Instant` boundaries as Mar 10 in Hanoi. If the requirement is location-based, obtain that location's `ZoneId`.

**Step 3 — Identify recurring clock times.** "12:00 every day" must preserve `LocalTime` plus gap/overlap rules; "every 24 hours" does not necessarily keep the same `LocalTime` across DST.

**Step 4 — Define interval bounds.** For daily queries, use `[startOfDay, nextStartOfDay)`. For deadlines, specify "before date", "before time", or "after exactly N hours".

**Step 5 — Apply a business calendar when needed.** Calendar days are not working days; calendar months do not have a fixed number of days.

**Step 6 — Check operand types.** `ChronoUnit.DAYS.between` on `LocalDate`, `ZonedDateTime`, and `Instant` can return answers with different semantics. Do not look only at the unit name.

**Step 7 — Check offset transition zones.** If local date-time lands in a gap/overlap, pick a policy so schedules are not silently shifted incorrectly.

**Step 8 — Write tests on DST transition days and month-ends.** Test both calendar units and elapsed units with independent expectations from fixed timestamps, not just ordinary days.

**Step 9 — Store enough data to reconstruct.** Event timestamp: `Instant`. Local calendar appointment: `LocalDate` + `LocalTime` + `ZoneId` (plus resolution rule if needed). Depending on the system, store both the resolved `Instant` and the zone for auditing.

**Step 10 — Verify systems outside Java.** Databases, schedulers, and external APIs may use different offsets or time-zone settings than Java. Ensure the full pipeline preserves calendar-vs-duration semantics.

## 18. Pre-Production Checklist

- [ ] Confirmed whether "one day" in the requirement means a calendar day or 86,400 elapsed seconds?
- [ ] For regional schedules, using the location's `ZoneId` rather than substituting a fixed offset where DST rules exist?
- [ ] For TTL, timeouts, and real-hour SLAs, using `Instant`/`Duration`?
- [ ] For daily reports, using `LocalDate` and **two zoned start-of-day boundaries**, rather than adding 24h to the start of the day?
- [ ] Understood that `Period.ofDays(1)` and `Duration.ofDays(1)` differ in semantics?
- [ ] Understood that `ZonedDateTime.plusDays(1)` and `plusHours(24)` can differ by a local hour?
- [ ] Tested 23h/25h spring/fall DST cases (or offset transitions relevant to the app's regions)?
- [ ] Defined a policy for local times landing in a gap/overlap?
- [ ] Avoided using zoneless `LocalDateTime` to measure absolute elapsed time?
- [ ] Avoided equating `Duration.toDays()` with calendar day counting?
- [ ] If month calculations are required, using `Period`/`LocalDate`/`YearMonth` and end-of-month policies?
- [ ] If business days are required, using an actual working calendar and holidays?
- [ ] Using `[from, to)` instead of `"23:59:59.999"` to filter full days?
- [ ] When changing zones, distinguished preserving `Instant` vs. preserving local date-time?
- [ ] Injected `Clock`/fixed data in unit tests instead of relying on system time?

## Official References Still Applicable

1. [Oracle JDK 26 — ZonedDateTime: date-based addition on local timeline, time-based on instant timeline, and gap/overlap handling](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
2. [Oracle JDK 26 — Duration: ofDays is a standard 86,400-second day, not the length of every local day](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html)
3. [Oracle JDK 26 — Period: ISO calendar years, months, and days](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html)
4. [Oracle JDK 26 — LocalDate.atStartOfDay(ZoneId): earliest valid time of day per regional rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html)
5. [Oracle JDK 26 — ChronoUnit: date-based units, estimated duration, and between](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoUnit.html)
6. [Oracle JDK 26 — ZoneId and ZoneRules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html)
7. [Oracle JDK 26 — ZoneOffsetTransition: gaps/overlaps during offset changes](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneOffsetTransition.html)
8. [Oracle JDK 26 — Instant: points in time on the timeline](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
9. [Oracle JDK 26 — Clock: fixed Clock for reliable testing](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html)

**Most important takeaway:** A **calendar day** is a step on the local calendar per **`ZoneId`**, whereas **24 hours** is a fixed amount of **86,400 seconds**. They often coincide, yet **they are not the same** across UTC offset transition boundaries. Whenever a requirement mentions "day", clarify the intended meaning before choosing `Period`, `Duration`, and the addition operator.
