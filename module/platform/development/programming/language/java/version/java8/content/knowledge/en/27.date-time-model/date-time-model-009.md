# Designing Time Data at API Boundaries, Persistence, and Display with `java.time`

A timestamp is business data, not merely a string for display. The string `"2026-01-20 09:30"` cannot identify a global point in time on its own: whose wall clock is it, does it obey daylight saving time (DST) rules, has it already been resolved to an instant, or is it an intended appointment time? If the API, backend, database, and UI guess different answers, the system can shift hours, shift dates, or miscalculate deadlines.

Java 8 provides the `java.time` package with immutable types such as `Instant`, `LocalDate`, `LocalTime`, `LocalDateTime`, `ZonedDateTime`, `OffsetDateTime`, `ZoneId`, `Duration`, `Period`, `DateTimeFormatter`, and `Clock`. This remains the supported model in modern Java.

**Principle:** distinguish **an actual point in time**, **a calendar date**, **a local time**, and **an intent to schedule in a time zone region**. Decide the data type before deciding the format.

## 1. Three Questions Before Creating a Time Field

1. **Is it a timestamp that already occurred or is uniquely fixed?** E.g., `createdAt`, `paidAt`, `eventOccurredAt`: use `Instant` or an ISO 8601 representation with an explicit offset.
2. **Is it a local calendar date/time?** E.g., birth date, holiday, store opening hours: use `LocalDate`, `LocalTime`; if both date and time exist without a zone attached yet, use `LocalDateTime`.
3. **Which region's schedule is needed?** For appointments in New York or Paris, an IANA region `ZoneId` is needed, not just an offset `+01:00`/`-05:00`. When accepting input, define a policy for nonexistent or repeated local times under DST.

Correspondingly, an appointment record might have `createdAt: Instant`, `appointmentDate: LocalDate`, `appointmentTime: LocalTime`, `appointmentZone: ZoneId`, and `resolvedStartAt: Instant`. These fields express **different facts**; do not collapse all of them into a single `String` or `LocalDateTime`.

## 2. Choosing the Right Type in Java

| Type | Meaning | Example | Scope of use |
| --- | --- | --- | --- |
| `Instant` | A point on the timeline | `2026-01-20T02:30:00Z` | Events, logs, finalized timestamps, point-in-time comparisons |
| `LocalDate` | Calendar date without time, offset, or zone | `2026-01-20` | Birthdays, holidays, date-based deadlines |
| `LocalTime` | Wall-clock time without date/zone | `09:30` | Operating hours, work shifts |
| `LocalDateTime` | Local date + time, unknown zone | `2026-01-20T09:30` | Scheduling intent before resolving a zone |
| `ZoneOffset` | Fixed offset from UTC | `+07:00` | Offset known at a point in time |
| `ZoneId` | Time zone region with historical/future rules | `Asia/Ho_Chi_Minh` | Location-based schedules, regional display |
| `OffsetDateTime` | Date/time + offset | `2026-01-20T09:30:00+07:00` | API payloads carrying an offset |
| `ZonedDateTime` | Date/time + region + resolved offset | `2026-01-20T09:30+07:00[Asia/Ho_Chi_Minh]` | Converting local schedule into an instant |
| `Duration` | Time length in seconds/nanoseconds | `PT30M` | Timeouts, SLAs measured in real hours |
| `Period` | Length in calendar years/months/days | `P1M` | One-month extensions, calendar-based age |
| `Clock` | Replaceable time source | `Clock.fixed(...)` | Writing tests independent of machine clock |

**Distinctions to keep clear:**

- `LocalDateTime` is **not** a UTC instant. It does not yet know a time zone. Do not coerce `LocalDateTime` to UTC unless the data contract explicitly defines it that way.
- `ZoneOffset` is merely an hour/minute difference, **not** a region name. The `Europe/Paris` region has different offsets depending on the calendar; a current offset is insufficient for future recurring schedules.
- `Instant` does not dictate which date/time to **display** where. The same instant can belong to different local dates.

## 3. Designing APIs for Absolute Points in Time

If a field is `createdAt`, `completedAt`, `eventTime`, or `expiresAt` and is already fixed, send an ISO string with an **explicit offset**; using UTC with `Z` is an easy choice for interchange:

```json
{
  "id": "booking-42",
  "createdAt": "2026-01-15T02:03:04.123Z",
  "appointmentStartsAt": "2026-01-20T02:30:00Z"
}
```

Another representation of the same appointment moment:

```json
{
  "appointmentStartsAt": "2026-01-20T09:30:00+07:00"
}
```

`2026-01-20T02:30:00Z` and `2026-01-20T09:30:00+07:00` are **the same instant**, despite being different strings. The backend can parse the offset form and normalize:

```java
OffsetDateTime apiTime =
    OffsetDateTime.parse("2026-01-20T09:30:00+07:00");
Instant normalized = apiTime.toInstant();
// 2026-01-20T02:30:00Z.
```

An offsetless form like `2026-01-20T09:30:00` is **insufficient** for a globally used instant. Do not assume server, app, and client share the same time zone. Clearly specify in OpenAPI/JSON schema: the field is an offset-aware timestamp, accepted precision, whether UTC is required, and how inputs missing an offset are handled.

**Field names and units:** `epochSeconds` differs from `epochMillis`. Plain long integers without unit labels are easily misinterpreted by a factor of 1,000 by parsers. If forced to use numeric epochs, name the unit accurately and document negative/overflow handling; whenever possible, ISO timestamps with explicit offsets are easier to read and interchange.

## 4. APIs for Local Appointments

A case where a user selects **Jan 20, 2026, at 09:30 in Vietnam** should not be stored merely as an ambiguous string. A clean contract is:

```json
{
  "appointmentDate": "2026-01-20",
  "appointmentTime": "09:30:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

The backend can parse these into `LocalDate`, `LocalTime`, and `ZoneId`; combine them into `LocalDateTime`; and then resolve to an `Instant`.

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate date = LocalDate.of(2026, 1, 20);
LocalTime time = LocalTime.of(9, 30);
LocalDateTime local = LocalDateTime.of(date, time);
ZonedDateTime zoned = local.atZone(businessZone);
Instant actual = zoned.toInstant();
// 2026-01-20T02:30:00Z.
```

In the reverse direction, from a stored instant:

```java
Instant actual = Instant.parse("2026-01-20T02:30:00Z");
ZonedDateTime forVietnam =
    actual.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
// 2026-01-20T09:30+07:00[Asia/Ho_Chi_Minh].
```

For appointments in DST regions, resolving `LocalDateTime` must account for missing or repeated hours (section 6). If the API sends all three—`appointmentLocal`, `timeZone`, and `appointmentStartsAt`—the server must verify consistency and designate which field is the source of truth rather than trusting all three independently.

A **recurring schedule** every Monday at 09:00 in New York must preserve the recurrence rule, `LocalTime`, and `ZoneId.of("America/New_York")`. Storing only one instant and adding `Duration.ofDays(7)` for each subsequent occurrence can shift the displayed time from 09:00 to 10:00 or 08:00 after DST transitions.

## 5. Offset and `ZoneId` Are Not Interchangeable

`ZoneOffset.of("+07:00")` indicates a fixed difference from UTC. `ZoneId.of("Asia/Ho_Chi_Minh")` represents a region governed by historical and future rules from the time-zone database. A zone can change offsets across years or seasons.

For example, `America/New_York` has offset `-05:00` or `-04:00` depending on the time of year. Thus:

- **`Instant` at a fixed point in time:** suffices to identify a global moment.
- **`OffsetDateTime`:** holds local fields and an offset, so it also determines an instant.
- **`ZonedDateTime`:** additionally retains the region zone, supporting conversions under that location's rules.
- **`LocalDateTime`:** cannot identify an instant until a specified zone or offset is supplied.

You cannot **uniquely infer backwards** a `ZoneId` from an instant or an offset: multiple regions share the same offset at any given time. If the original location matters for auditing, scheduling policy, or reporting, **store the zone ID separately**.

## 6. DST: Missing Hours (Gap) and Repeated Hours (Overlap)

A local date-time has three possible states per `zone.getRules().getValidOffsets(localDateTime)`:

| State | Valid offsets | Meaning |
| --- | --- | --- |
| Normal | 1 | Corresponds to one instant |
| Gap | 0 | Clock jumps forward; local time does not exist |
| Overlap | 2 | Clock falls back; local time occurs twice |

Under New York rules for 2024:

```java
ZoneId ny = ZoneId.of("America/New_York");
LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);
LocalDateTime overlap = LocalDateTime.of(2024, 11, 3, 1, 30);

System.out.println(ny.getRules().getValidOffsets(gap));
// []

System.out.println(ny.getRules().getValidOffsets(overlap));
// [-04:00, -05:00]
```

`LocalDateTime.atZone(zone)` has default rules: on a gap, it generally shifts the time forward by the gap duration; on an overlap, it generally picks the earlier offset. For ticketing or transaction scheduling applications, **silent automatic choices** can violate business semantics.

You can adopt a strict policy accepting only local times with **exactly one** valid offset:

```java
static ZonedDateTime resolveStrict(LocalDateTime local, ZoneId zone) {
    List<ZoneOffset> valid = zone.getRules().getValidOffsets(local);
    if (valid.size() != 1) {
        throw new IllegalArgumentException(
            "invalid or ambiguous local time");
    }
    return ZonedDateTime.ofStrict(local, valid.get(0), zone);
}
```

This is an illustrative method; it requires importing `java.time.*` and `java.util.*`. On a gap, the application can ask the user to pick another time; on an overlap, it can ask the user to choose an offset and verify it belongs to the valid offsets list before calling `ZonedDateTime.ofStrict(local, selectedOffset, zone)`.

Do not use the offset from **the current time** to resolve a schedule in another month: the offset must be looked up for **the exact date and time of that schedule**.

### A Local Day Is Not Always 24 Hours Long

When switching to DST, a day in New York can be only 23 hours long; when falling back to winter time, it can be 25 hours long. For example:

```java
ZonedDateTime before = ZonedDateTime.of(
    LocalDate.of(2024, 3, 9),
    LocalTime.NOON,
    ZoneId.of("America/New_York"));

long elapsedHours = Duration.between(
    before.toInstant(),
    before.plusDays(1).toInstant()).toHours();
// 23 hours.
```

`plusDays(1)` on `ZonedDateTime` adds one **local calendar** day, differing from `plus(Duration.ofDays(1))`, which adds 24 actual hours. Choose whichever matches the requirement (extending by a local day vs an exact-hours SLA).

## 7. Persisting by Semantics, Not Using One `TIMESTAMP` for Everything

When designing a database schema, distinguish:

- **Instant that occurred:** use a timestamp column with offset/instant semantics matching the database in use.
- **Calendar date:** use a `DATE` column; do not force birth dates or date-based deadlines to `00:00 UTC`.
- **Unresolved local date-time:** a zoneless local timestamp column **paired with** a `ZoneId` region column.
- **Recurring schedule:** include recurrence rules and zone; do not freeze all occurrences with a single offset.
- **Time interval:** store two instants or a duration with an explicit unit, depending on business rules.

### 7.1. Illustrative PostgreSQL Schema

```sql
CREATE TABLE appointment (
    id                  BIGINT PRIMARY KEY,
    created_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    local_start         TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    time_zone_id        VARCHAR(64) NOT NULL,
    resolved_start_at   TIMESTAMP WITH TIME ZONE NOT NULL,
    service_date        DATE NOT NULL
);
```

- `created_at`: when the actual event occurred.
- `local_start`: scheduled time on the local clock.
- `time_zone_id`: e.g., `Asia/Ho_Chi_Minh`.
- `resolved_start_at`: instant resolved at booking confirmation.
- `service_date`: business date, **not** shifted to another day by UTC offset.

**PostgreSQL specifically:** `TIMESTAMP WITH TIME ZONE`, or `timestamptz`, stores points in time in UTC; it **does not store the input time zone name or offset**. Output formatting from SQL may depend on the session's `TimeZone`. `TIMESTAMP WITHOUT TIME ZONE` performs no time zone conversions and cannot uniquely represent an instant; for inputs already typed as without time zone, offsets in strings may be ignored.

Do not project PostgreSQL semantics onto every RDBMS: MySQL, SQL Server, and other engines/drivers have their own mappings, precisions, and session time-zone behaviors. Consult the documentation for the **actual engine and version**, then test.

### 7.2. Java JDBC, ORM, and Precision

JDBC 4.2 and modern drivers support many `java.time` types via `setObject`/`getObject`, yet direct support for `Instant` and `OffsetDateTime` or how `TIMESTAMP WITH TIME ZONE` maps depends on the driver/ORM. Do not assume every driver handles UTC identically.

Conceptually, given a `PreparedStatement ps` and `LocalDate serviceDate`:

```java
ps.setObject(1, serviceDate);
```

In integration tests, generate data with nanoseconds and a non-UTC session time zone, write → read back, and compare **domain values**. `Instant` holds nanoseconds in Java, whereas PostgreSQL typically stores timestamps at microsecond resolution. Comparing exact `Instant.equals` without precision normalization can fail even when the database behaves strictly according to contract.

If the contract uses milliseconds:

```java
Instant normalized =
    incoming.truncatedTo(ChronoUnit.MILLIS);
```

This is an illustrative snippet requiring `import java.time.temporal.ChronoUnit;`. `truncatedTo` **truncates** precision finer than milliseconds, rather than rounding half-up.

### 7.3. Do Not Lose Calendar Intent in Stored Data

For an event that has already occurred, `Instant` usually suffices. For future or recurring appointments, storing only `Instant` can lose the intent `"09:30 local time"` if time zone rules change.

Consider storing `local_start` + `time_zone_id` + `resolved_start_at` together and explicitly documenting the policy:

1. Once an appointment is confirmed, keep the confirmed instant or update it to preserve local clock time if time zone laws change?
2. For recurring schedules, is each occurrence recomputed from the local calendar under updated zone rules?
3. If legal auditing is needed, do you store the offset at confirmation time or a snapshot of the notice displayed to the user?

These are domain requirements; there is no single universal choice for every product.

## 8. Querying by Local Date: Half-Open Intervals

To find all events occurring on `2026-01-20` for a branch in Vietnam, **never** infer from `DATE(timestamp)` in an arbitrary session time zone. Compute both boundaries in the business zone:

```java
LocalDate day = LocalDate.of(2026, 1, 20);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant fromInclusive = day.atStartOfDay(zone).toInstant();
Instant toExclusive =
    day.plusDays(1).atStartOfDay(zone).toInstant();
```

And query:

```sql
SELECT id, created_at
FROM appointment
WHERE created_at >= :from_inclusive
  AND created_at < :to_exclusive
ORDER BY created_at, id;
```

**Why use `[start, end)`?** An event exactly at the start of the next day belongs to **the next day** and is never double-counted. There is no need to guess millisecond/microsecond precision for `23:59:59.999999`.

Both boundaries are computed independently from two calendar dates; the span between them can be 23 or 25 hours in DST regions. `LocalDate.atStartOfDay(zone)` picks the earliest valid moment of the day; for regions/historical dates with transitions right at midnight, do not assume every start of day is `00:00`.

Querying the timestamp column directly with range conditions is also generally friendlier to indexes than wrapping the column in conversion functions, though actual performance must be verified via real query plans.

## 9. Display Is the Responsibility of the UI Boundary

The backend should return semantically typed time data, while the UI formats it per the user's or business unit's **zone + locale**. Do not pick a zone from the server's OS time zone, and never use formatted display strings for service-to-service data interchange.

Example:

```java
Instant instant = Instant.parse("2026-01-20T02:30:00Z");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
DateTimeFormatter format = DateTimeFormatter.ofPattern(
    "dd/MM/uuuu HH:mm",
    Locale.forLanguageTag("vi-VN"));

String visible = format.format(instant.atZone(zone));
// "20/01/2026 09:30".
```

UX decisions to specify explicitly:

- Does the viewer want **their own** local time, the **branch's** time, or the **event venue's** time?
- Should the **zone/offset** be shown alongside to prevent confusion in cross-border interactions?
- Day/month/year or month/day/year, 12-hour or 24-hour clock, and label language?
- How should `null`/unset values be displayed so they are not mistaken for the Unix epoch?
- When a viewer switches zones, **the stored instant must remain unchanged**; only the presentation changes.

`DateTimeFormatter` is immutable and thread-safe, making it convenient to reuse on the backend. For fully locale-driven formatting, `ofLocalizedDateTime(...)` may fit better than a custom pattern. In patterns, `uuuu` is the proleptic year; **`YYYY` is the week-based-year** and can give the wrong year at year boundaries. Never use `YYYY-MM-dd` to format ordinary calendar dates.

Do not use time zone abbreviations like `CST`/`IST`/`EST` as API data because they are ambiguous and fail to fully describe DST. Use IANA zones and explicit ISO offsets.

## 10. `Duration` or `Period`?

`Duration` represents an elapsed time amount in seconds/nanoseconds. `Period` represents a calendar amount in years/months/days.

| Case | Recommended | Reason |
| --- | --- | --- |
| 30-second request timeout | `Duration.ofSeconds(30)` | Real seconds |
| 48-hour deadline from recorded moment | `Instant.plus(Duration.ofHours(48))` | Exactly 48 hours |
| Extend by one calendar month | `LocalDate.plusMonths(1)` or `Period.ofMonths(1)` | Months have varying day counts |
| Daily 09:00 appointment | `LocalTime` + recurrence + `ZoneId` | Preserves local clock time across DST |
| Age from birth date | `Period.between(birthDate, todayInZone)` | Calendar years/months/days |

Example:

```java
Instant start = Instant.parse("2026-01-20T02:30:00Z");
Instant finish = start.plus(Duration.ofMinutes(30));
Duration elapsed = Duration.between(start, finish);
// PT30M.
```

"1 month later" does not automatically equal 30 days. "24 hours later" is not always "the same clock time tomorrow" in DST regions.

## 11. Testing Time with `Clock` and Boundary Inputs

Calling `Instant.now()` directly everywhere makes tests depend on the real clock. `Clock`, available since Java 8, provides a deterministic point in time:

```java
Clock clock = Clock.fixed(
    Instant.parse("2026-01-15T02:03:04.123Z"),
    ZoneOffset.UTC);

Instant createdAt = Instant.now(clock);
// 2026-01-15T02:03:04.123Z.
```

Applications can inject `Clock` via constructor; production selects `Clock.systemUTC()`/`system(zone)` with clear intent, while tests pass `Clock.fixed(...)`. To get "today" for a branch, use `LocalDate.now(clock.withZone(businessZone))` instead of defaulting to the CI machine's date.

### Essential Test Matrix

1. **Serialize/parse:** ISO instant sent through the API and parsed back remains the same instant within specified precision.
2. **Two offsets for the same instant:** `2026-01-20T02:30:00Z` and `2026-01-20T09:30:00+07:00`.
3. **Local date differing from UTC:** an instant near midnight can fall on a different date in distant zones.
4. **DST gap:** nonexistent local time is rejected or shifted according to policy.
5. **DST overlap:** local time with two offsets is handled intentionally.
6. **Day length:** a day can be 23/24/25 hours; compare `plusDays` vs `Duration`.
7. **Half-open `[start,end)` interval:** start is included, end is excluded.
8. **Precision:** database round-trip retains micro/milli/nano per contract.
9. **Session time zone:** test with a database connection zone different from the user's zone.
10. **Boundary dates and years:** leap February, invalid Feb 31, month-end, week-year boundaries.
11. **Recurring schedules:** local clock time stays stable across multiple occurrences spanning DST.
12. **Bad inputs:** invalid zone ID, missing offset, wrong epoch unit, out-of-range timestamps.

If an application requires exactness for a business workflow, test **domain types**, SQL mappings, and UI together—not just a single formatting helper.

## 12. Complete Java Program: Testing API, Zone, UI, and DST

Create the file **`TimeBoundaryDemo.java`**. The program uses only Java 8 APIs and runs on JDK 17+; it does not connect to a database. All points in time are fixed so results are easily verifiable.

```java
import java.time.*;
import java.time.format.*;
import java.time.zone.*;
import java.util.*;

public class TimeBoundaryDemo {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");
    private static final ZoneId NEW_YORK =
            ZoneId.of("America/New_York");

    static ZonedDateTime resolveStrict(LocalDateTime local, ZoneId zone) {
        List<ZoneOffset> valid = zone.getRules().getValidOffsets(local);
        if (valid.size() != 1) {
            throw new IllegalArgumentException("invalid or ambiguous local time");
        }
        return ZonedDateTime.ofStrict(local, valid.get(0), zone);
    }

    public static void main(String[] args) {
        Clock fixed = Clock.fixed(
                Instant.parse("2026-01-15T02:03:04.123Z"),
                ZoneOffset.UTC);
        Instant createdAt = Instant.now(fixed);

        LocalDate bookingDate = LocalDate.of(2026, 1, 20);
        LocalTime bookingTime = LocalTime.of(9, 30);
        LocalDateTime localBooking =
                LocalDateTime.of(bookingDate, bookingTime);
        ZonedDateTime booking =
                resolveStrict(localBooking, BUSINESS_ZONE);
        Instant storedInstant = booking.toInstant();

        String apiUtc = DateTimeFormatter.ISO_INSTANT.format(storedInstant);
        String apiOffset = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd'T'HH:mm:ssXXX").format(booking);
        Instant decoded = OffsetDateTime.parse(
                apiOffset, DateTimeFormatter.ISO_OFFSET_DATE_TIME).toInstant();

        String display = DateTimeFormatter.ofPattern(
                "dd/MM/uuuu HH:mm", Locale.forLanguageTag("vi-VN"))
                .format(storedInstant.atZone(BUSINESS_ZONE));

        Instant endExclusive =
                storedInstant.plus(Duration.ofMinutes(30));

        LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(2024, 11, 3, 1, 30);
        List<ZoneOffset> overlapOffsets =
                NEW_YORK.getRules().getValidOffsets(overlap);
        Instant laterInstant = ZonedDateTime.ofStrict(
                overlap, ZoneOffset.of("-05:00"), NEW_YORK).toInstant();

        ZonedDateTime beforeDst = ZonedDateTime.of(
                LocalDate.of(2024, 3, 9),
                LocalTime.NOON,
                NEW_YORK);
        long hoursInCalendarDay = Duration.between(
                beforeDst.toInstant(),
                beforeDst.plusDays(1).toInstant()).toHours();

        System.out.println("created: " + createdAt);
        System.out.println("local booking: " + localBooking);
        System.out.println("stored: " + apiUtc);
        System.out.println("API offset: " + apiOffset);
        System.out.println("same instant: " + storedInstant.equals(decoded));
        System.out.println("UI: " + display + " [" + BUSINESS_ZONE + "]");
        System.out.println("business date: " +
                storedInstant.atZone(BUSINESS_ZONE).toLocalDate());
        System.out.println("duration: " +
                Duration.between(storedInstant, endExclusive));
        System.out.println("start in interval: " +
                (!storedInstant.isBefore(storedInstant)
                        && storedInstant.isBefore(endExclusive)));
        System.out.println("end in interval: " +
                (!endExclusive.isBefore(storedInstant)
                        && endExclusive.isBefore(endExclusive)));
        System.out.println("gap offsets: " +
                NEW_YORK.getRules().getValidOffsets(gap).size());
        System.out.println("overlap offsets: " + overlapOffsets);
        System.out.println("chosen overlap instant: " + laterInstant);
        System.out.println("NY calendar day hours: " + hoursInCalendarDay);
        System.out.println("fixed-clock local date: " +
                LocalDate.now(fixed.withZone(BUSINESS_ZONE)));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 TimeBoundaryDemo.java
java TimeBoundaryDemo
```

Expected output:

```text
created: 2026-01-15T02:03:04.123Z
local booking: 2026-01-20T09:30
stored: 2026-01-20T02:30:00Z
API offset: 2026-01-20T09:30:00+07:00
same instant: true
UI: 20/01/2026 09:30 [Asia/Ho_Chi_Minh]
business date: 2026-01-20
duration: PT30M
start in interval: true
end in interval: false
gap offsets: 0
overlap offsets: [-04:00, -05:00]
chosen overlap instant: 2024-11-03T06:30:00Z
NY calendar day hours: 23
fixed-clock local date: 2026-01-15
```

Fifteen output lines demonstrate: the same instant in both UTC and offset forms; displaying local time without mutating stored data; a half-open interval; a gap local time with 0 offsets; an overlap with 2 offsets; choosing `-05:00` yielding a specific instant; and a calendar day in New York having 23 actual hours during a DST shift.

The demo uses existing time zone rules for the 2024/2026 dates. If an organization must reconstruct legal history under a prior rule version, define a policy for storing offsets/versions/snapshots rather than relying solely on the current environment's tzdb.

## 13. Separation of Responsibilities Across Layers

```text
Client selects LocalDate + LocalTime + ZoneId
                  |
                  v
API parses and validates the contract
                  |
                  v
Domain resolves DST gap/overlap with explicit policy
                  |
                  v
Resolved Instant   +   local intent/ZoneId
         |                       |
         v                       v
  DB: instant              DB: local calendar
         |                       |
         +-----------+-----------+
                     v
       API response carries ISO timestamp
                     |
                     v
       UI selects display zone + locale
                     |
                     v
       dd/MM/uuuu HH:mm + region label
```

Not every service must store both branches: an audit service may only need `Instant`; a recurring calendar service needs local calendar data and zone. **The key point** is that conversions must happen at a well-defined step, never letting an ORM or frontend guess from OS configuration.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing events as `LocalDateTime` without offset | Different regions interpret it as different points in time | Use `Instant` |
| Sending timestamps without `Z` or offset | Cannot identify an instant | Use an offset-aware ISO timestamp contract |
| Storing birthdays as `00:00 UTC` | Users in negative zones can see the previous day | `LocalDate` / SQL `DATE` |
| Storing the current offset for future appointments | Breaks in DST regions or when rules change | Use IANA `ZoneId` |
| Assigning an arbitrary `LocalDateTime` to UTC | Misinterprets local data | Require the proper zone/offset |
| Letting `atZone` decide DST silently without checks | Schedules can shift or pick the wrong `01:30` occurrence | Check `getValidOffsets` and apply policy |
| Using the server's time zone to format for all users | Displays wrong times when deployed in another region | User's or branch's zone |
| Assuming `timestamptz` preserves the original region name | Original `ZoneId` is not retained | Store zone separately if needed |
| Assuming `timestamp without time zone` is automatically UTC | Has no default UTC semantics | Separate local values from instants |
| Skipping DB round-trip precision checks | `Instant.equals` fails due to lost nanoseconds | Define precision and test |
| Confusing epoch seconds and milliseconds | Timestamps shift by a factor of a thousand | Name units explicitly in fields |
| Using `<= end` for consecutive ranges | Double-counts boundary events | `[start,end)` |
| Adding 24 hours to find the same local time tomorrow | Fails when DST makes days 23/25 hours | `LocalDate.plusDays` and zone |
| Formatting with `YYYY-MM-dd` | Week-year can skew the year | `uuuu-MM-dd`/ISO |
| Comparing raw timestamp strings with different offsets | Same instant can have different string forms | Parse and compare `Instant` |
| Keeping one `Instant` for weekly recurring schedules | Schedule can drift in hour after DST | Local time + zone + recurrence |
| Tests depending on `Instant.now()`/OS zone | Flaky, hard to reproduce | `Clock.fixed` and explicit zone |
| Changing source data mid-conversion | Inconsistent outcomes | Lock down data/time zone policy per request |
| Assuming every JDBC driver maps time identically | Precision/offset/session time zone bugs | Integration test per DB/driver |
| Formatting event times without showing the region | Users in other countries misread the time | Show zone label when needed |

## 15. Applied Exercises

**Exercise 1 — Birth Date.** The birthday field is `1999-07-12`. Why should it not be stored as `1999-07-12T00:00:00Z`?

**Answer:** A birth date is a **calendar date**, not a global instant. Changing the time zone of an instant can produce the previous day. Choose `LocalDate` and SQL `DATE`.

**Exercise 2 — Offset-Bearing APIs.** Do `2026-01-20T02:30:00Z` and `2026-01-20T09:30:00+07:00` represent the same instant?

**Answer:** Yes. Use `OffsetDateTime.parse(...).toInstant()` to compare. Do not compare raw strings.

**Exercise 3 — Weekly Schedule.** A class in New York starts at `09:00` on Mondays. Should you add `7×24` hours for each occurrence?

**Answer:** No, if the requirement is to always stay at `09:00` local time. Store `LocalTime`, `ZoneId`, and calendar recurrence rules, and resolve each occurrence.

**Exercise 4 — Gap.** A user picks `2024-03-10T02:30` in `America/New_York`. Are there any valid offsets?

**Answer:** No. `getValidOffsets` returns an empty list. Reject it or apply a documented time-shifting policy.

**Exercise 5 — Overlap.** How many valid instants does `2024-11-03T01:30` in New York have?

**Answer:** Two, corresponding to `-04:00` and `-05:00`. Determine the offset or policy before finalizing the instant.

**Exercise 6 — Querying by Date.** How do you retrieve all events on Jan 20 in Vietnam time?

**Answer:** Two `Instant`s from `day.atStartOfDay(zone)` and `day.plusDays(1).atStartOfDay(zone)`; query `>= start AND < end`.

**Exercise 7 — Deadlines.** Can `"48 hours"` use `Period.ofDays(2)`?

**Answer:** For an SLA in exact real hours, prefer `Duration.ofHours(48)`. `Period` is a calendar unit and can differ from 48 hours across DST.

**Exercise 8 — Database.** Reading back an `Instant` loses three nanosecond digits compared to what was sent. Is the system guaranteed to have a bug?

**Answer:** Not necessarily. Check column resolution, driver behavior, and rounding/truncation rules; normalize precision according to the contract.

**Exercise 9 — Display.** The same event is viewed from Tokyo and Vietnam; must two timestamps be stored?

**Answer:** No, if it is a single event. Store `Instant` and convert to the appropriate zone at formatting time.

## 16. Pre-Release Checklist

- [ ] Every field clearly designates `Instant`, `LocalDate`, `LocalTime`, or local schedule + `ZoneId`.
- [ ] API absolute timestamps include `Z` or a numeric offset with consistent precision.
- [ ] Local schedules include an IANA zone when resolution or recurrence is needed.
- [ ] DST gaps/overlaps have a transparent handling policy.
- [ ] Database schema never mixes calendar dates with points in time.
- [ ] If using PostgreSQL `timestamptz`, it is understood that the input `ZoneId` name is not stored in that column.
- [ ] JDBC/ORM has round-trip tests covering differing session time zones and precisions.
- [ ] Epoch units (seconds/millis/micros) are explicitly named.
- [ ] Local-date queries use half-open intervals constructed in the zone.
- [ ] UI formats by appropriate locale and zone, avoiding reliance on the server time zone.
- [ ] Patterns are checked for `uuuu` and never mistakenly use week-based-year `YYYY`.
- [ ] Actual durations use `Duration`, and calendar days/months use `Period` or calendar methods.
- [ ] Tests use `Clock.fixed` alongside boundary and DST cases.
- [ ] Recurring schedules preserve local wall-clock intent rather than advancing strictly by seconds.
- [ ] Policies for tzdb updates, auditing, and schedule adjustments are defined.

**Remember:** time at the API must carry **clear semantics**, stored data must preserve the corresponding **instant or local intent**, and display must rely on a specific **zone + locale**. This is the current design from Java 8 through modern JDKs.

### Current Official/API Documentation

- [`java.time` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html): date-time model and types.
- [`Instant` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): absolute points in time.
- [`LocalDateTime` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html): zoneless local date-time.
- [`ZonedDateTime` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): DST gaps/overlaps and zone rules.
- [`ZoneRules` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html): `getValidOffsets` and transitions.
- [`DateTimeFormatter` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html): parsing, formatting, locales.
- [`Clock` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html): deterministic time testing.
- [PostgreSQL 18 — Date/Time Types](https://www.postgresql.org/docs/18/datatype-datetime.html): `timestamptz` semantics, time zones, and precision.
