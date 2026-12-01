# Testing Date Boundaries, Day Rollovers, Timezones, and Interval Edges

> **Module:** Database SQL  
> **Chapter:** Testing and Debugging  
> **Lesson:** Testing Date Boundaries, Day Rollovers, Timezones, and Interval Edges

Date and time bugs rarely show up when testing midday data. They surface at **00:00**, month-end, February 29, year-end, Daylight Saving Time (DST) transitions, or right on the boundary between two time intervals.

A reporting query may drop events occurring exactly at midnight. A scheduled reminder may run twice during the repeated hour when clocks fall back. A contract valid through the end of the day may close early because the system interprets the end date as 00:00 at the start of the day. Adding 24 hours can yield a different local wall-clock time across DST. A test passing on a developer's laptop may fail in CI because the host or database session timezone differs.

To test properly, first determine **what kind of time a value represents**:

- A calendar date, such as a birth date or leave date.
- A local wall-clock time, such as 09:00 at the office.
- An absolute instant, such as an event occurring at a point on the UTC timeline.
- A point in time with an offset, such as `09:00+07:00`.
- A recurring schedule in a timezone with DST rules, such as 09:00 daily in `Europe/Paris`.
- A time interval with start/end edges, such as from the start of one day to the start of the next day.

This lesson shows how to build fixtures, queries, and boundary tests for dates and times across **PostgreSQL, MySQL, SQL Server, Oracle Database, SQLite, and Java/JDBC**. The focus is on producing predictable results, distinguishing calendar dates from elapsed durations, and preventing implicit timezones from altering business logic.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `DATE`, local datetime, offset datetime, zoned datetime, and instant.
2. Identify the authoritative timezone for a domain: UTC, user timezone, or organization timezone.
3. Explain why an offset like `+07:00` cannot replace a timezone region ID.
4. Write test suites for start of day, end of day, midnight, and day rollovers.
5. Use half-open intervals `[start, end)` to filter daily data without depending on timestamp precision.
6. Distinguish inclusive `BETWEEN` from half-open boundary predicates.
7. Test empty intervals, adjacent intervals, overlaps, containment, and intersections.
8. Handle month-end dates, leap years, year-end transitions, and ISO week rollovers.
9. Distinguish adding one calendar day from adding 24 elapsed hours.
10. Test DST gaps (nonexistent local times) and DST overlaps/folds (local times occurring twice).
11. Understand datetime type and precision differences across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
12. Recognize the effects of session timezone, server timezone, and driver timezone.
13. Bind temporal values over JDBC using proper Java types, avoiding contractless string conversions.
14. Make tests deterministic with `Clock`/fixed clocks instead of relying on real wall-clock time.
15. Create repeatable boundary fixtures and expected results.
16. Verify rounding and truncation of fractional seconds.
17. Avoid wrapping timestamp columns in `DATE()`/`CAST()` which inhibits index usage.
18. Design tests for recurring schedules, expirations, retention, and local-day reporting.
19. Spot timezone database mismatches across Java, OS, and DBMS.
20. Build an integration test matrix across multiple DBMSs and drivers.

## 2. Time Model: Identifying the Right Thing to Store

Before writing SQL, clarify the domain.

| Concept | Example | Identifies a Unique Instant? | Typical Appropriate Storage |
|---|---|---:|---|
| Calendar date | 2026-10-03 | No instant needed | `DATE` or `LocalDate` |
| Local time | 09:30 | No | `TIME` or `LocalTime` |
| Local date-time | 2026-10-03 09:30 | No, without zone | Timezone-less `TIMESTAMP` or `LocalDateTime` |
| Offset date-time | 2026-10-03T09:30+07:00 | Yes, if offset is valid | Offset-aware type or convert to instant |
| Instant | 2026-10-03T02:30:00Z | Yes | UTC instant, `timestamptz`, `datetimeoffset` per contract |
| Zoned schedule | 09:00 daily in Asia/Ho_Chi_Minh | Not a single instant across days | Local time + zone ID + recurrence rule |

### 2.1. DATE Is Not a Timestamp at Midnight

A `DATE` value like `2026-10-03` is purely a calendar date. Do not automatically interpret it as UTC midnight or local midnight unless the domain explicitly defines a timezone.

Examples:
- Birth date `1990-05-12` is not an instant.
- Leave date `2026-10-03` is an employee's calendar date under the organization's timezone/policy.
- An event occurring at `2026-10-03T00:15:00+07:00` is a specific instant.

If you store a birth date in a timestamp and convert timezones, it can shift to the day before or after. Choose `DATE` for data that genuinely represents only a calendar date.

### 2.2. LocalDateTime Is Not Automatically UTC

The value `2026-10-03 09:00` lacks enough information to pinpoint a global instant. 09:00 in Ho Chi Minh City and 09:00 in London are two distinct moments in time.

If you store a local timestamp that must later be converted, you need a zone or offset from another source. Never name a column `created_at` and implicitly assume UTC if the column type carries no timezone and the application does not enforce the contract.

### 2.3. Offsets Are Not Timezones

`+07:00` is an offset from UTC at a specific moment. `Asia/Ho_Chi_Minh` is a timezone region ID carrying historical and current rules.

Two regions can share the same current offset yet have different historical or future rules. For recurring schedules, store the **zone ID**, not just an offset.

### 2.4. Instants and Display Formatting

One instant can be rendered into many local wall-clock times:

~~~text
Instant: 2026-10-03T02:30:00Z

UTC:                 2026-10-03 02:30
Asia/Ho_Chi_Minh:    2026-10-03 09:30
America/New_York:    2026-10-02 22:30
~~~

This is the exact same instant. When comparing or ordering events, compare instants; when displaying or grouping by business date, convert to the appropriate timezone.

## 3. Identifying the Authoritative Timezone

A system can involve multiple timezones:

- **UTC:** storing/comparing instants and exchanging across services.
- **Business timezone:** e.g., store, branch, or organization timezone.
- **User timezone:** UI presentation.
- **DB session timezone:** affects certain functions and data types.
- **Host/OS/container timezone:** affects applications or localtime functions.
- **JVM default timezone:** affects code calling `ZoneId.systemDefault()` or legacy APIs.

Never let a component's incidental default timezone dictate business timezone semantics.

### 3.1. A Common Policy

- Store event instants in UTC or a type with instant semantics.
- Store birth dates, leave dates, and effective calendar dates as `DATE`.
- Store the branch/user zone ID when business rules depend on region.
- When querying by local date, compute both boundary instants in that timezone.
- Bind both boundaries into SQL using a half-open interval.
- Configure session timezone explicitly if the DBMS performs implicit conversions.

### 3.2. Tenant Timezones

If an application serves multiple countries, do not apply a single global timezone to all reports. An order for tenant A may belong to Oct 03 in `Asia/Ho_Chi_Minh` while still belonging to Oct 02 in `America/Los_Angeles`.

Resolve the timezone from an authenticated tenant/store/business entity; never accept an arbitrary timezone string from a request without authorization and allowlist validation.

## 4. Time Intervals and Boundary Rules

A time interval must specify clearly:
- Is the lower bound inclusive?
- Is the upper bound inclusive?
- Can the interval be empty?
- Can adjacent intervals overlap?
- Is timestamp precision microsecond or nanosecond?
- Is the interval measured by instants or local calendar time?

### 4.1. Closed vs. Half-Open Intervals

A closed interval `[start, end]` includes both `start` and `end`.

A half-open interval `[start, end)` includes `start` and excludes `end`.

Example:

~~~text
Interval A: [10:00, 11:00)
Interval B: [11:00, 12:00)
~~~

An event at exactly 11:00 belongs to B, not A. Two adjacent intervals neither overlap nor leave a gap.

### 4.2. Why Use [start, end)?

Suppose you need all events on 2026-10-03 in the business timezone:

~~~sql
WHERE created_at >= :start_instant
  AND created_at <  :next_day_start_instant
~~~

Advantages:
- No guessing end-of-day timestamps like `23:59:59.999`.
- Independent of whether the column stores milliseconds, microseconds, or nanoseconds.
- Adjacent days partition cleanly without overlap.
- Never misses values with finer fractional seconds than guessed.
- Easy to generalize to months, weeks, quarters, and retention windows.

### 4.3. Why Does BETWEEN Commonly Fail at the Upper Bound?

`BETWEEN` is inclusive on both ends:

~~~sql
WHERE created_at BETWEEN :start AND :end
~~~

If Oct 03 uses `start = 00:00:00` and `end = 23:59:59.999`, a value `23:59:59.999500` gets missed when source/target precision exceeds milliseconds.

If you use `end = 00:00:00` on Oct 04 with `BETWEEN`, an event right at midnight Oct 04 gets counted in both Oct 03 and Oct 04.

For daily reports, `>= start AND < next_start` is unambiguous.

### 4.4. Do Not Fabricate "End of Day" with 23:59:59.999

DBMSs differ in precision:
- Millisecond.
- Microsecond.
- 100-nanosecond units.
- Nanosecond.
- Older types with special rounding increments.

No single `23:59:59.xxx` literal works across every column type. Express the upper bound as **the exclusive start of the next day**.

## 5. Pattern for Filtering by Local Date

Suppose `created_at` stores instants and you need a report for 2026-10-03 in `Asia/Ho_Chi_Minh`.

Compute:
- `start` = start of Oct 03 in `Asia/Ho_Chi_Minh`, converted to UTC.
- `end` = start of Oct 04 in `Asia/Ho_Chi_Minh`, converted to UTC.

With offset `+07:00` on these example dates:

~~~text
start = 2026-10-02T17:00:00Z
end   = 2026-10-03T17:00:00Z
~~~

SQL:

~~~sql
SELECT id, created_at
FROM orders
WHERE created_at >= :start_utc
  AND created_at <  :end_utc;
~~~

If the local timezone observes DST, the two UTC boundaries are not necessarily 24 hours apart. Compute both day starts independently using timezone rules.

### 5.1. Filtering by UTC Day

If the business defines days in UTC, the boundaries are straightforward:

~~~text
start = 2026-10-03T00:00:00Z
end   = 2026-10-04T00:00:00Z
~~~

Never compute these boundaries using the server's local timezone.

### 5.2. Filtering by Store Date

A store in New York reports by `America/New_York`, even while the service runs in UTC and the user sits in Vietnam. Compute boundaries using the store's zone ID—not the service's `systemDefault()` or an incidental session timezone.

### 5.3. Avoid Wrapping Columns in Functions

Easy to write, yet often prevents index usage:

~~~sql
WHERE DATE(created_at) = :business_date
~~~

Or:

~~~sql
WHERE CAST(created_at AS DATE) = :business_date
~~~

These expressions also depend on session timezone and DBMS casting rules. When the column has a B-tree index, compute boundaries outside and filter directly:

~~~sql
WHERE created_at >= :start_instant
  AND created_at <  :end_instant
~~~

Expression/function indexes can assist certain queries when designed and benchmarked intentionally; never wrap indexed columns thoughtlessly.

## 6. Testing Month-End, Year-End, and Leap Years

Calendar intervals do not have fixed lengths.

### 6.1. Days per Month

| Month | Days |
|---|---:|
| January | 31 |
| February (common year) | 28 |
| February (leap year) | 29 |
| April, June, September, November | 30 |
| March, May, July, August, October, December | 31 |

### 6.2. Gregorian Leap Year Rules

A year is a leap year if:
- Divisible by 400; or
- Divisible by 4 and not divisible by 100.

Examples:
- 2000 is a leap year.
- 1900 is not a leap year.
- 2024 is a leap year.
- 2026 is not a leap year.
- 2100 is not a leap year.

Do not only test 2024; test century years too to catch custom code getting the 100/400 rule wrong.

### 6.3. Leap Day Fixture

| Input | Expected |
|---|---|
| 2024-02-28 + 1 calendar day | 2024-02-29 |
| 2024-02-29 + 1 calendar day | 2024-03-01 |
| 2025-02-28 + 1 calendar day | 2025-03-01 |
| 2000-02-29 | Valid |
| 1900-02-29 | Invalid |
| 2100-02-29 | Invalid |

### 6.4. Month-End and Adding Months

Adding one month to Jan 31 is not trivial:
- Some libraries clamp to the last day of February.
- Some APIs error or adjust under custom rules.
- SQL date arithmetic semantics vary by DBMS.

Example clamping policy:
- `2025-01-31 + 1 month` → `2025-02-28`.
- `2024-01-31 + 1 month` → `2024-02-29`.

If a business rule specifies "the 31st of every month," define behavior for shorter months: run on the last day of the month, skip the month, or move to the 1st of the next month.

### 6.5. Year Rollovers and Week Boundaries

Test:
- Dec 31 to Jan 01.
- 2024-12-30 and 2025-01-01 under ISO weeks.
- ISO weeks start on Monday, and week 1 is the week containing the first Thursday.
- Locale week start days may differ from ISO.
- Fiscal quarters may not align with calendar quarters.

Never call `WEEK()` or `DAYOFWEEK()` without verifying whether the engine uses ISO weeks, Sunday-first weeks, or custom modes.

## 7. DST: Local Times That Do Not Exist or Occur Twice

DST (Daylight Saving Time) shifts local clocks forward or backward according to regional rules.

### 7.1. Gap — Nonexistent Local Time

When clocks spring forward from `01:59:59` to `03:00:00`, local times from `02:00` to `02:59` do not exist.

A schedule set to "run at 02:30" on that day needs an explicit policy:
- Skip the run.
- Run immediately at the next valid instant.
- Shift to 03:30.
- Apply another domain-defined rule.

You cannot merely store `LocalDateTime 02:30` and expect it to map unambiguously to a unique instant.

### 7.2. Overlap/Fold — Local Time Occurring Twice

When clocks fall back, e.g., from `02:59:59` back to `02:00:00`, local time `02:30` occurs twice with two different offsets.

A schedule set to `02:30` might:
- Run on the first occurrence.
- Run on the second occurrence.
- Run twice.
- Run strictly once per a defined policy.

A bare `LocalDateTime` cannot distinguish those two instants.

### 7.3. DST Shifts Are Not Always Exactly One Hour

Some zones shift by 30 minutes, some historical shifts were larger, and some regions skipped an entire calendar day when shifting across the International Date Line. Never hardcode assumptions that all DST transitions are +1 hour in March and -1 hour in November.

### 7.4. Zone Rules Can Change

Governments can alter timezone laws after an application is deployed. The JVM, OS, and DBMS may update their timezone databases at different times. A future schedule may resolve to a different instant after a `tzdb` update.

When the business must reproduce historical calculations accurately, store the actual executed instant, the zone ID, and audit metadata per retention policy.

## 8. Testing DST in Java

The `java.time` API provides `ZoneId`, `ZoneRules`, and `ZoneOffset`.

~~~java
ZoneId zone = ZoneId.of("America/New_York");
LocalDate date = LocalDate.of(2026, 3, 8);

ZonedDateTime start = date.atStartOfDay(zone);
ZonedDateTime nextStart = date.plusDays(1).atStartOfDay(zone);

Instant startInstant = start.toInstant();
Instant endInstant = nextStart.toInstant();

Duration actualDay = Duration.between(startInstant, endInstant);
System.out.println(actualDay);
~~~

On a spring-forward DST day in an observing zone, `actualDay` can be shorter than 24 hours. On a fall-back DST day, it can be longer than 24 hours.

### 8.1. Checking Local Times for Gaps and Overlaps

~~~java
ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local = LocalDateTime.of(2026, 11, 1, 1, 30);

List<ZoneOffset> offsets =
    zone.getRules().getValidOffsets(local);

if (offsets.isEmpty()) {
    // Local time falls inside a DST gap: does not exist.
} else if (offsets.size() == 1) {
    // Local time has exactly one valid offset.
} else {
    // Local time falls inside an overlap: two valid offsets exist.
}
~~~

Verify illustrative dates against the runtime `tzdb` rules; official test fixtures should pick real DST dates for the zone and pin/update `tzdb` deliberately.

### 8.2. atStartOfDay

~~~java
LocalDate businessDate = LocalDate.of(2026, 10, 3);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();
~~~

`atStartOfDay(zone)` returns the valid start of day per zone rules—not necessarily `00:00` if midnight itself was skipped forward. For dates skipped entirely in historical timezone changes, define business policy explicitly.

### 8.3. Two Non-Equivalent Additions

~~~java
ZonedDateTime zdt = ...;

ZonedDateTime nextCalendarDay = zdt.plusDays(1);
ZonedDateTime after24Hours = zdt.plus(Duration.ofHours(24));
~~~

`plusDays(1)` follows the calendar day in that zone. Adding a 24-hour `Duration` adds absolute elapsed time. Across DST, the local wall-clock times of the two results differ.

## 9. Testing Timezones with Instant and ZoneId, Not Machine Assumptions

In Java, use:
- `Instant` for absolute points in time.
- `LocalDate` for calendar dates.
- `LocalTime` for wall-clock times.
- `LocalDateTime` for local wall-clock without a zone.
- `OffsetDateTime` when an offset is needed.
- `ZonedDateTime` when zone rules are needed.
- `Duration` for absolute elapsed time.
- `Period` for calendar intervals in years/months/days.

### 9.1. Do Not Use systemDefault in Business Logic Unintentionally

~~~java
ZoneId.systemDefault()
~~~

returns the JVM/host default timezone. It can differ across developer machines, CI, containers, and production.

Instead:

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
~~~

or retrieve the stored/configured zone ID for the tenant.

### 9.2. Testing with Clock

Avoid scattering `LocalDate.now()` or `Instant.now()` in business logic when deterministic tests are needed. Inject `Clock`:

~~~java
public final class BillingService {
    private final Clock clock;
    private final ZoneId businessZone;

    public BillingService(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public LocalDate today() {
        return LocalDate.now(clock.withZone(businessZone));
    }

    public Instant now() {
        return Instant.now(clock);
    }
}
~~~

Test:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-10-03T02:30:00Z"),
    ZoneOffset.UTC
);

BillingService service =
    new BillingService(fixed, ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Results never fluctuate based on when the test runs or the machine's default timezone.

## 10. Timestamp Precision and Rounding

Not every timestamp type stores the same precision.

| DBMS | Common Types | Precision Notes |
|---|---|---|
| PostgreSQL | `timestamp`/`timestamptz` | Storage resolution typically up to microseconds |
| MySQL | `DATETIME`/`TIMESTAMP` | Fractional seconds precision up to 6 digits |
| SQL Server | `datetime2`/`datetimeoffset` | Configurable precision 0–7; legacy `datetime` has its own rounding steps |
| Oracle | `TIMESTAMP` variants | Fractional seconds precision up to 9 digits |
| SQLite | `TEXT`/`REAL`/`INTEGER` | No dedicated timestamp storage class; precision depends on chosen representation |

### 10.1. Milliseconds Are Not Microseconds

Examples:
- `12:00:00.123`
- `12:00:00.123456`
- `12:00:00.123999`

If Java holds nanoseconds while the column holds microseconds, values may be truncated or rounded by the DBMS or driver. Never assert exact timestamp equality after a round-trip without normalizing precision.

### 10.2. Rounding and Truncation

Determine:
- Does the DBMS round or truncate excess digits?
- How does the driver convert Java nanoseconds?
- What does `CAST` to a lower-precision type do?
- Is there any drift between before and after?
- Must the raw source timestamp be stored for audit?

For example, `10:00:00.123456789` written to a microsecond column may become `.123456` or `.123457` depending on conversion rules. Test with your actual driver and column type.

### 10.3. Interval Bounds Independent of Precision

Using `[start, end)` eliminates inventing `23:59:59.999999`. However, still test values rounded across the boundary when source and target precisions differ.

### 10.4. Leap Seconds

Many DBMSs and Java time APIs do not represent leap seconds as `:60` in the same way astronomical clocks do. Some time sources smear or normalize them. If scientific/telecom timekeeping accuracy is required, use an explicit contract and specialized timekeeping source; never assume SQL timestamps are an ideal physical UTC clock.

## 11. Date and Time Types in PostgreSQL

PostgreSQL provides:
- `DATE`.
- `TIME [WITHOUT TIME ZONE]`.
- `TIME WITH TIME ZONE` (`timetz`).
- `TIMESTAMP WITHOUT TIME ZONE`.
- `TIMESTAMP WITH TIME ZONE` (`timestamptz`).
- `INTERVAL`.

### 11.1. TIMESTAMP WITHOUT TIME ZONE

Stores local date-time without representing an instant. When binding/reading, never silently convert to UTC without a zone contract.

### 11.2. TIMESTAMPTZ

`TIMESTAMP WITH TIME ZONE` represents an instant; PostgreSQL normalizes it internally and displays it in the session timezone. It **does not preserve the original zone ID** such as `Asia/Ho_Chi_Minh`.

Two inputs with different offsets representing the same instant represent the exact same point in time.

### 11.3. Inspecting Session Timezone

~~~sql
SHOW TimeZone;
~~~

You can set it for a test session:

~~~sql
SET TIME ZONE 'UTC';
~~~

or:

~~~sql
SET TIME ZONE 'Asia/Ho_Chi_Minh';
~~~

The same `timestamptz` renders different wall-clock hours per session, yet the underlying instant does not change.

### 11.4. Computing Dates by Timezone

For timezone-aware timestamps, truncating/casting to date can depend on the session timezone. Compute boundaries in the application using `ZoneId` or use PostgreSQL expressions with an explicit timezone, then test under both UTC and non-UTC sessions.

### 11.5. Interval Query Test

~~~sql
SELECT id
FROM event_log
WHERE occurred_at >= TIMESTAMPTZ '2026-10-02 17:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-10-03 17:00:00+00';
~~~

This represents one local `UTC+07` day in this specific example, not a general formula for zones with DST.

## 12. Date and Time Types in MySQL

MySQL provides `DATE`, `TIME`, `DATETIME`, `TIMESTAMP`, and `YEAR`.

### 12.1. DATETIME and TIMESTAMP

- `DATETIME` stores calendar/clock values as formatted without automatic session timezone conversion like `TIMESTAMP`.
- `TIMESTAMP` converts between the connection/session timezone and UTC storage according to MySQL semantics.

Thus the exact same string bound to `DATETIME` vs. `TIMESTAMP` can render differently when `session.time_zone` changes.

### 12.2. Inspecting Session Timezone

~~~sql
SELECT
    @@session.time_zone,
    @@global.time_zone,
    NOW(),
    UTC_TIMESTAMP();
~~~

In tests, set `session.time_zone` explicitly. Do not inspect only global settings because connection pools may configure sessions independently.

### 12.3. CONVERT_TZ

~~~sql
SELECT CONVERT_TZ(
    '2026-10-03 09:00:00',
    'Asia/Ho_Chi_Minh',
    '+00:00'
);
~~~

Named timezone conversions require MySQL timezone tables to be loaded and maintained. If the function returns NULL, inspect the timezone tables and zone names rather than assuming the input data was NULL.

### 12.4. DATE Arithmetic

MySQL offers `DATE_ADD`/`DATE_SUB`:

~~~sql
SELECT DATE_ADD(DATE '2026-01-31', INTERVAL 1 MONTH);
~~~

Verify month-end outcomes under MySQL semantics and argument types; do not assume they match Java `Period` or Oracle intervals.

### 12.5. Precision

`DATETIME(fsp)` and `TIMESTAMP(fsp)` support fractional seconds precision up to 6. If sources carry nanoseconds, specify rounding/truncation rules on import.

## 13. Date and Time Types in SQL Server

Common types:
- `DATE`.
- `TIME(p)`.
- `DATETIME`.
- `SMALLDATETIME`.
- `DATETIME2(p)`.
- `DATETIMEOFFSET(p)`.

### 13.1. DATETIME2 and DATETIMEOFFSET

`DATETIME2` stores date/time with configurable precision and no timezone. `DATETIMEOFFSET` stores local date/time plus an offset, representing an offset-aware point in time; it does not retain an IANA/Windows zone ID as a schedule zone.

To reproduce recurring schedules in a region, store the zone ID separately.

### 13.2. Legacy DATETIME

Legacy `DATETIME` has different precision and rounding increments than `DATETIME2`. Do not test only with millisecond strings and assume exact round-tripping. For new schemas, `DATETIME2` with explicit precision is usually preferred.

### 13.3. AT TIME ZONE

SQL Server supports `AT TIME ZONE` using Windows timezone names:

~~~sql
SELECT
    CAST('2026-10-03T09:00:00' AS datetime2)
    AT TIME ZONE 'SE Asia Standard Time';
~~~

Windows zone names do not always match IANA IDs like `Asia/Ho_Chi_Minh`. Maintain a controlled mapping between the two naming systems and test DST.

### 13.4. GETDATE, SYSDATETIME, and SYSUTCDATETIME

These functions differ in type, precision, and timezone:
- `GETDATE()`: `datetime` in server local time.
- `SYSDATETIME()`: higher-precision `datetime2` in server local time.
- `SYSUTCDATETIME()`: `datetime2` in UTC.

Never swap one for another without verifying domain semantics and return types.

## 14. Date and Time Types in Oracle

Oracle provides:
- `DATE`: date plus hours/minutes/seconds.
- `TIMESTAMP(p)`.
- `TIMESTAMP WITH TIME ZONE`.
- `TIMESTAMP WITH LOCAL TIME ZONE`.
- `INTERVAL YEAR TO MONTH`.
- `INTERVAL DAY TO SECOND`.

### 14.1. Oracle DATE Is Not Date-Only

Oracle `DATE` includes hours, minutes, and seconds. If a column stores birth dates yet values are inserted with times other than `00:00:00`, equality comparisons against a `DATE` literal can unexpectedly miss rows.

Using `TRUNC(date_column)` strips time during comparison but hampers regular indexes; prefer enforcing midnight-only values per contract or querying half-open intervals up to the next day's start.

### 14.2. TIMESTAMP WITH TIME ZONE

Carries timezone/offset information within the value per Oracle rules. When comparing or rendering, verify source and session semantics.

### 14.3. TIMESTAMP WITH LOCAL TIME ZONE

Oracle normalizes storage to the database timezone and displays values in the session timezone; it does not preserve the client's original region timezone. Test by changing `SESSIONTIMEZONE` and observing outputs.

### 14.4. Inspecting Environment Timezones

~~~sql
SELECT DBTIMEZONE, SESSIONTIMEZONE
FROM dual;
~~~

These two values can differ. Never assume session timezone equals database timezone or OS timezone.

### 14.5. CURRENT_DATE, CURRENT_TIMESTAMP, and SYSDATE

Oracle's current-time functions differ in timezone source and return type:
- `CURRENT_DATE`: session timezone, type `DATE`.
- `CURRENT_TIMESTAMP`: session timezone, type `TIMESTAMP WITH TIME ZONE`.
- `SYSDATE`: database host clock, type `DATE`.
- `SYSTIMESTAMP`: host system clock with host timezone/offset.

Choose according to contract; never substitute them casually.

## 15. SQLite: Dates and Times Are an Application Contract

SQLite has no dedicated `TIMESTAMP` storage class. Dates and times are typically stored as:
- `TEXT` in an agreed ISO-8601 format.
- `REAL` as Julian days.
- `INTEGER` as Unix epoch (typically seconds or milliseconds as defined by the application).

### 15.1. Pick One Representation and Pin the Unit

Example `INTEGER` milliseconds:

~~~sql
CREATE TABLE event_log (
    id INTEGER PRIMARY KEY,
    occurred_at_epoch_ms INTEGER NOT NULL
);
~~~

The column name clarifies the unit. Never mix seconds and milliseconds in the same column.

Example UTC `TEXT`:

~~~text
2026-10-03T02:30:00.123Z
~~~

Standardize:
- Always `Z`/UTC?
- How many fractional-second digits?
- Fixed zero-padding/formatting?
- Any non-UTC offsets stored?
- Does lexicographic order match chronological order across all permitted formats?

### 15.2. Date/Time Functions

~~~sql
SELECT datetime('now');
SELECT date('now');
SELECT time('now');
SELECT unixepoch('now');
~~~

Modifiers like `localtime`/`utc` and format support depend on SQLite version. `'now'` reads SQLite's clock, not a mocked Java `Clock`.

### 15.3. Do Not Use localtime as a General IANA Zone Converter

The `localtime` modifier depends on the host's local environment. Built-in SQLite does not replace a full timezone database for arbitrary zone IDs or tenants. For business timezones, compute boundaries in Java/application code using `tzdb` and bind values into SQLite.

### 15.4. Runtime Verification

SQLite embedded via JDBC may bundle a native library version different from the machine's CLI. Query `sqlite_version()` from the application connection itself and verify needed JSON/date/`RETURNING` features.

## 16. CURRENT_TIMESTAMP and DBMS Clocks

"Now" functions do not share identical semantics across DBMSs.

| DBMS | Example Functions | What to Verify |
|---|---|---|
| PostgreSQL | `CURRENT_TIMESTAMP`, `now()`, `statement_timestamp()`, `clock_timestamp()` | `now()`/`CURRENT_TIMESTAMP` return transaction start time; others differ |
| MySQL | `NOW()`, `CURRENT_TIMESTAMP`, `UTC_TIMESTAMP()` | Session timezone and statement evaluation time |
| SQL Server | `GETDATE()`, `SYSDATETIME()`, `SYSUTCDATETIME()` | Local server clock vs. UTC; type/precision |
| Oracle | `SYSDATE`, `SYSTIMESTAMP`, `CURRENT_DATE`, `CURRENT_TIMESTAMP` | DB host vs. session timezone; `DATE` vs. `TIMESTAMP` |
| SQLite | `datetime('now')`, `unixepoch('now')` | UTC clock/runtime and representation |

### 16.1. Do Not Write Tests Depending on Wall-Clock Time

A test like:

~~~sql
INSERT INTO event_log(created_at) VALUES (CURRENT_TIMESTAMP);
SELECT * FROM event_log WHERE created_at = CURRENT_TIMESTAMP;
~~~

can fail because the two calls run at different instants, different precisions, or under different transaction semantics.

Instead:
- Bind fixed timestamp fixtures.
- Or use a clock abstraction in the application.
- If testing DB current-time functions directly, assert within a defined tolerance window isolated from business logic.

### 16.2. Application Clocks and Database Clocks Can Drift

If the app generates `created_at` with Java's `Clock` while the DB generates `updated_at` with `DEFAULT CURRENT_TIMESTAMP`, the two timestamps can diverge due to NTP, timezones, or transaction duration.

Pick one authoritative source:
- DB clock for all write timestamps; or
- Synchronized app clock bound into the DB; or
- Store both `source_event_time` and `received_at` when distinguishing occurrence time from ingestion time.

Never mix two clock sources without documenting semantics.

## 17. SQL Functions and Date Arithmetic Across DBMSs

Similar function names do not guarantee identical semantics.

| Need | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Truncate to day/unit | `date_trunc` | `DATE()`/`DATE_FORMAT` | `DATETRUNC` (by version); `CAST` | `TRUNC(date)` | `date()`/`strftime` |
| Add days/units | `+ INTERVAL` | `DATE_ADD` | `DATEADD` | `+ number`/`INTERVAL` | date/time modifiers |
| Convert timezone | `AT TIME ZONE` | `CONVERT_TZ` | `AT TIME ZONE` | `AT TIME ZONE`/`FROM_TZ` | App/host/extension |
| Current UTC | `now()` with zone semantics; session timezone | `UTC_TIMESTAMP` | `SYSUTCDATETIME` | `SYSTIMESTAMP`/`AT TIME ZONE UTC` | `datetime('now')` |
| Extract year/month | `EXTRACT` | `YEAR`/`MONTH` | `DATEPART` | `EXTRACT` | `strftime` |
| Epoch | `EXTRACT(EPOCH...)` | `UNIX_TIMESTAMP` | `DATEDIFF_BIG`/logic | Epoch calculation | `unixepoch` |

Verify return types, timezones, precision, null handling, and invalid-date behavior.

### 17.1. DATE_TRUNC and Timezones

PostgreSQL `date_trunc` on `timestamptz` uses the session timezone unless explicitly specified. A test running in a UTC session vs. an `Asia/Ho_Chi_Minh` session can yield different date buckets. Compute boundaries with an explicit zone or pass the timezone argument where supported by your version.

### 17.2. DATEADD and Calendar Semantics

SQL Server `DATEADD(month, 1, '2026-01-31')` clamps to a valid month-end date. Oracle `ADD_MONTHS` has its own semantics and can be affected by `NLS_CALENDAR`. Java `Period` also has its own API rules. Test the 28th, 29th, 30th, and 31st explicitly.

### 17.3. Week Numbering

ISO week, locale week-of-year, and MySQL `WEEK()` modes all differ. Test dates near year-end and year-start, especially when Jan 01 falls in the prior ISO week-year or week 1 of the new year.

## 18. Testing Time Interval Boundaries

For an interval `[start, end)`, build a fixture:

| ID | Timestamp | Expected for `[10:00, 11:00)` |
|---|---|---|
| A | 09:59:59.999999 | Outside, before start |
| B | 10:00:00.000000 | Inside, at start |
| C | 10:30:00.000000 | Inside |
| D | 10:59:59.999999 | Inside, before end |
| E | 11:00:00.000000 | Outside, at end |
| F | 11:00:00.000001 | Outside, after end |

Then run the same logic at the column's actual precision. If the DBMS only keeps milliseconds, verify round-tripping and how boundary values get stored.

### 18.1. Adjacent Days

Day A: `[2026-10-03T00:00, 2026-10-04T00:00)`  
Day B: `[2026-10-04T00:00, 2026-10-05T00:00)`

An event at exactly `2026-10-04T00:00` belongs solely to Day B. The sum of events in A and B never double-counts boundary events.

### 18.2. Empty Intervals

If `start = end`, then `[start, end)` is empty. If `end < start`, the input is typically invalid.

Never let a query accidentally treat `start = end` as including that single instant. Validate `start < end` when empty intervals are disallowed.

### 18.3. Overlaps

Two intervals `[a, b)` and `[c, d)` overlap when:

~~~text
a < d AND c < b
~~~

If `b = c`, they merely touch and do not overlap.

### 18.4. Containment and Intersection

Interval `[a, b)` contains instant `t` when:

~~~text
a <= t AND t < b
~~~

Interval `[a, b)` contains `[c, d)` entirely when `c >= a` and `d <= b`, subject to your policy for empty intervals.

Intersection of two intervals:
- `start = max(a, c)`
- `end = min(b, d)`
- Non-empty intersection exists if `start < end`.

## 19. SQL for Testing Intervals and Overlaps

Example reservation table:

~~~sql
CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    starts_at TIMESTAMP NOT NULL,
    ends_at TIMESTAMP NOT NULL,
    CHECK (starts_at < ends_at)
);
~~~

Check whether a new schedule `[new_start, new_end)` overlaps any existing one:

~~~sql
SELECT id
FROM reservation
WHERE starts_at < :new_end
  AND :new_start < ends_at;
~~~

If the query returns rows, an overlap exists.

### 19.1. Avoid the BETWEEN Mistake

Wrong for overlaps:

~~~sql
WHERE starts_at BETWEEN :new_start AND :new_end
   OR ends_at BETWEEN :new_start AND :new_end
~~~

This misses the case where an existing interval completely encloses the new interval. The general overlap condition is the two strict inequalities above.

### 19.2. Concurrent Insert Checks

Two transactions can simultaneously verify no overlap exists and both `INSERT` overlapping intervals. Running a `SELECT` check before `INSERT` does not enforce the invariant under concurrency.

Enforce it with:
- Exclusion/range constraints where supported by the DBMS.
- Appropriate locking.
- `SERIALIZABLE` transactions or predicate locking.
- A lock table keyed by resource and transaction.
- Unique/constraint modeling of discrete slots.

### 19.3. PostgreSQL Range Types

PostgreSQL provides range types like `tstzrange` and the overlap operator `&&`:

~~~sql
SELECT *
FROM reservation
WHERE period && tstzrange(:start_at, :end_at, '[)');
~~~

You can pair an exclusion constraint with GiST to prevent overlaps per resource. This is PostgreSQL-specific; other DBMSs require engine-appropriate alternatives.

## 20. Testing Recurring Schedules and Expirations

Not every "repeat daily" rule means adding 24 hours.

### 20.1. Schedules by Local Time

Suppose a store opens at `09:00` daily in `America/New_York`. The schedule should store:
- Local time = `09:00`.
- Zone ID = `America/New_York`.
- Recurrence = daily.
- Effective date range.
- Policy when that hour falls in a DST gap or overlap.

Each day, compute the next instant from local date + local time + zone rules.

### 20.2. Jobs Running Every 24 Hours

If the requirement is "run exactly 24 hours after the previous run," that is a duration schedule—use `instant.plus(Duration.ofHours(24))`.

If the requirement is "run at 09:00 local time every day," that is a calendar schedule—use `ZonedDateTime`/local date + zone.

These two diverge across DST transitions.

### 20.3. Contracts Valid Through End of Day

Do not store `end_at` as `23:59:59.999`. Store the final effective calendar date as `DATE`, or convert it to an exclusive boundary at the start of the next day:

~~~text
effective_from = 2026-10-01
effective_until_inclusive = 2026-10-31
query interval = [2026-10-01T00:00 zone,
                  2026-11-01T00:00 zone)
~~~

Column names must clarify inclusive vs. exclusive. Storing `end_date_exclusive` removes ambiguity.

### 20.4. Day-Count Expirations

"Within 30 days" can mean:
- `30 × 24` hours from issuance instant.
- 30 calendar days in the business timezone.
- Issue day plus the next 29 days.
- Expires at the start of day 31.
- Expires at the end of the local day.

Write clear acceptance criteria before choosing `Duration`, `Period`, or SQL `INTERVAL`.

## 21. Java/JDBC: Binding and Reading Types

Use the `java.time` API:

| Java | Domain | Common JDBC Mapping |
|---|---|---|
| `LocalDate` | Calendar date | `DATE` |
| `LocalTime` | Local wall-clock time | `TIME` |
| `LocalDateTime` | Zone-less local timestamp | `TIMESTAMP` |
| `Instant` | Absolute point in time | Often converted via UTC/`OffsetDateTime` or driver-specific mapping |
| `OffsetDateTime` | Date-time with offset | `TIMESTAMP WITH TIME ZONE`/`DATETIMEOFFSET` per driver |
| `ZonedDateTime` | Date-time + zone rules | Usually requires storing zone ID separately; DBs rarely preserve it whole |
| `Duration` | Absolute elapsed duration | Numeric units or interval type per adapter |
| `Period` | Calendar span | Months/days or interval per DBMS |

### 21.1. Binding LocalDate

~~~java
ps.setObject(1, LocalDate.of(2026, 10, 3));
~~~

Reading:

~~~java
LocalDate date = rs.getObject("business_date", LocalDate.class);
~~~

The driver must support the corresponding JDBC 4.2 mapping.

### 21.2. Binding Instant

Not all drivers map `Instant` identically. An explicit approach is converting to UTC `OffsetDateTime` where supported by the driver and DBMS:

~~~java
OffsetDateTime utc = instant.atOffset(ZoneOffset.UTC);
ps.setObject(1, utc);
~~~

Or use timestamp/`Calendar` APIs per driver and column type. Test round-trips with your exact driver/version; never assume `setTimestamp(Timestamp.from(instant))` is always immune to JVM/session timezones.

### 21.3. Avoid java.sql.Date/Time/Timestamp in New Code

These legacy classes interact with the JVM default timezone in several overloads. When using legacy APIs, pass an explicit UTC `Calendar` where appropriate and test the environment. Prefer `java.time` and JDBC 4.2 typed mappings when supported.

### 21.4. Do Not Pass Timestamps as Arbitrary Strings

The string `'2026-10-03 09:00:00'` can be parsed differently depending on session timezone, locale, or target column type. Use typed binds, and ISO formats with explicit offsets/`Z` whenever crossing text boundaries.

## 22. Deterministic Test Suites Using Clock

Example service test:

~~~java
@Test
void reportUsesBusinessDate() {
    Instant fixedInstant =
        Instant.parse("2026-10-03T02:30:00Z");

    Clock clock = Clock.fixed(fixedInstant, ZoneOffset.UTC);
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

    LocalDate businessDate = LocalDate.now(clock.withZone(zone));

    assertEquals(LocalDate.of(2026, 10, 3), businessDate);
}
~~~

No `sleep` or waiting for the real clock to strike midnight.

### 22.1. Testing Rollovers

Choose instants immediately before and right at local midnight:

~~~java
Instant before = Instant.parse("2026-10-02T16:59:59.999Z");
Instant after  = Instant.parse("2026-10-02T17:00:00Z");

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
~~~

Expected:
- `before` belongs to Oct 02 in `+07`.
- `after` belongs to Oct 03 in `+07`.

### 22.2. Testing Month and Year Boundaries

Set fixed clocks at:
- Jan 31 23:59:59.999.
- Feb 01 00:00:00.
- Feb 28 in a common year.
- Feb 29 in a leap year.
- Dec 31 23:59:59.
- Jan 01 00:00:00.

Test business dates, expirations, billing periods, and week numbers.

### 22.3. Testing DST

Use a `ZoneId` with DST and real gap/fold fixtures. Do not test solely with `Asia/Ho_Chi_Minh`, because it currently does not observe DST; a test suite using only that zone leaves DST logic completely untested.

## 23. Testing Session Timezones and Connection Pools

Every connection can carry independent session state:
- PostgreSQL `TimeZone`.
- MySQL `time_zone` and `sql_mode`.
- SQL Server language/`dateformat`, session settings, and type conversions.
- Oracle `SESSIONTIMEZONE`/NLS settings.
- SQLite lacks a session timezone setting, though `localtime` depends on the host.

### 23.1. Connection Pools

A connection returned to a pool can retain session settings if the pool does not reset them. For example:
1. Request A changes the session timezone.
2. The connection returns to the pool.
3. Request B borrows it and queries `CURRENT_DATE`.
4. Request B's result is corrupted by Request A's leftover session state.

Always:
- Initialize session state on connection creation or at transaction boundaries.
- Reset state before returning to the pool if needed.
- Avoid letting individual requests mutate connection timezone arbitrarily.
- Write tests that reuse the same connection to catch state leakage.

### 23.2. Testing Multiple Concurrent Sessions

Run two sessions:
- Session A with timezone UTC.
- Session B with timezone `America/New_York`.
- Query the same timezone-aware instant.
- Verify instant comparisons match while formatted local dates/displays may differ.

Never use formatted display text as the equality criterion for instants.

## 24. Building a Date/Time Boundary Test Matrix

A helpful matrix:

| Category | Fixture | Outcome to Verify |
|---|---|---|
| Midnight | Immediately before 00:00 | Belongs to previous day |
| Midnight | Exactly 00:00 | Belongs to new day |
| Day end | Just before exclusive end | Still inside interval |
| Day end | Exactly at end | Outside interval |
| Month | Jan 31 → Feb 01 | Day/month roll over cleanly |
| Leap | Feb 28 in leap year | Next day is Feb 29 |
| Leap | Feb 29 | Next day is Mar 01 |
| Century | 1900 / 2000 / 2100 | Leap year rules |
| Year | Dec 31 → Jan 01 | Year rolls over cleanly |
| ISO week | Year-end / year-start | Correct ISO week-year |
| DST gap | Nonexistent local time | Follows gap policy |
| DST fold | Local time with two offsets | Follows overlap policy |
| DST day | Short / long day | UTC boundaries reflect exact span |
| Precision | Fractional seconds | Round-trips per policy |
| Zone | Same instant, different zones | Equal instants, local dates may differ |
| Offset | Different offsets, same instant | Compares as equal instant |
| Range | `end = start` | Empty interval or rejected |
| Range | `end = next start` | No overlap |
| Range | Encloses another interval | Overlap detected |
| Session | Change session timezone | Conversion follows contract |
| Pool | Reuse connection | No session state leakage |
| Clock | Fixed clock | Deterministic test repeats |

## 25. SQL Fixture for Midnight Boundaries

Example column storing UTC timestamps at microsecond precision:

~~~sql
CREATE TABLE event_fixture (
    id VARCHAR(20) PRIMARY KEY,
    occurred_at TIMESTAMP NOT NULL
);
~~~

Load data in the UTC representation agreed upon by DBMS and driver:

~~~sql
INSERT INTO event_fixture (id, occurred_at) VALUES
('before', '2026-10-02 23:59:59.999999'),
('start',  '2026-10-03 00:00:00.000000'),
('middle', '2026-10-03 12:00:00.000000'),
('end',    '2026-10-04 00:00:00.000000'),
('after',  '2026-10-04 00:00:00.000001');
~~~

Query:

~~~sql
SELECT id
FROM event_fixture
WHERE occurred_at >= :start_utc
  AND occurred_at < :end_utc
ORDER BY occurred_at;
~~~

With `start = 2026-10-03 00:00:00` and `end = 2026-10-04 00:00:00`, expected IDs: `start`, `middle`. This fixture illustrates a UTC day; if the column is PostgreSQL `timestamptz` or SQL Server `datetimeoffset`, bind typed instants rather than relying on implicit string parsing.

## 26. Testing Timezone-Based Dates Across Five DBMSs

A local date should be converted into two boundary instants in the application layer or via a clearly defined timezone function, then queried as `[start, end)`.

### 26.1. PostgreSQL

If the column is `timestamptz`, bind two zone-computed `OffsetDateTime`/`Instant` boundaries:

~~~sql
SELECT id
FROM event_log
WHERE occurred_at >= :start_instant
  AND occurred_at <  :end_instant;
~~~

To test session behavior:
~~~sql
SET TIME ZONE 'UTC';
SHOW TimeZone;
~~~

Then repeat with another timezone. The instant-filtered result set stays unchanged if the bound instants remain identical; only formatted column display changes.

### 26.2. MySQL

If using `TIMESTAMP`, session timezone affects conversions. Inspect:

~~~sql
SELECT @@session.time_zone, @@global.time_zone;
~~~

Configure the test session explicitly and bind boundaries per driver rules. If `DATETIME` is used by convention for UTC, enforce that convention across every writer/reader because the type itself carries no timezone.

### 26.3. SQL Server

If using `datetimeoffset`, bind offset-aware values. If using `datetime2` by UTC convention, ensure all writers store UTC. When converting via `AT TIME ZONE`, verify Windows zone names and DST behavior on your SQL Server version.

### 26.4. Oracle

Inspect `SESSIONTIMEZONE`/`DBTIMEZONE`. For `TIMESTAMP WITH TIME ZONE`, bind offset-aware values; for `TIMESTAMP WITH LOCAL TIME ZONE`, test the same value under different session timezones to verify display behavior.

### 26.5. SQLite

Pick `INTEGER` epoch or ISO UTC `TEXT`. Compute boundaries using `ZoneId` in the application; never rely on host `localtime` for tenant timezones. Bind the same representation and unit across every query.

## 27. Interval Calculations and Sargability

A date-filtering query should usually look like:

~~~sql
WHERE occurred_at >= :start
  AND occurred_at < :end
~~~

Rather than:

~~~sql
WHERE CAST(occurred_at AS DATE) = :d
~~~

Reasons:
- A B-tree index on `occurred_at` can perform a range seek.
- No per-row function evaluation.
- No dependence on implicit timezone casting.
- Boundaries are computed once and easy to log and test.
- Query plans remain comparable across DBMSs.

### 27.1. Do Not Convert the Column's Timezone per Row

Expressions like `CONVERT_TZ(occurred_at, ...)` or `AT TIME ZONE` applied to a column make predicates non-sargable. Convert `start`/`end` to the column's timezone beforehand and filter directly.

### 27.2. Partition Pruning

If a table is partitioned by UTC day or month, local-date queries must convert to an instant range before filtering. Wrapping the partition key in a function can prevent the optimizer from pruning partitions.

Verify with `EXPLAIN`/actual execution plans on normal days, DST days, and multi-partition spans.

## 28. Testing Expirations and Adjacent Intervals

Suppose a coupon is valid from the start of Oct 01 through the end of Oct 31 in the store's timezone.

Testable representation:
- `start` inclusive = start of Oct 01.
- `end` exclusive = start of Nov 01.

Test:
- Sep 30 23:59:59.999... → invalid.
- Oct 01 00:00 → valid.
- Oct 31 23:59:59.999... → valid.
- Nov 01 00:00 → expired.

Do not store `end` as `Oct 31 23:59:59.999999999`. Keep it independent of column precision.

### 28.1. Grace Periods

"Pay within 15 minutes" should be defined either as:
- `deadline = issued_at + 15 minutes` duration; or
- expires at a specific calendar timestamp.

Test:
- `deadline - 1 microsecond`.
- Exactly `deadline`.
- `deadline + 1 microsecond`.

If the contract says valid while `now < deadline`, at exact `deadline` it is expired. If valid while `now <= deadline`, at exact `deadline` it remains valid. Document inclusive/exclusive explicitly.

### 28.2. Retention

"Delete data older than 90 days" is typically:

~~~sql
DELETE FROM event_log
WHERE occurred_at < :cutoff_instant;
~~~

Clarify whether 90 days means `90 × 24` hours or 90 calendar days in a zone. If retention is calendar-day based, compute cutoff in the business timezone. If duration-based, subtract `Duration` from the instant.

## 29. Testing Business Calendars and Holidays

Business days are not simply all calendar days:
- Country-specific weekends.
- Local public holidays.
- Observed/compensatory holidays.
- Seasonal opening hours.
- Shifts crossing midnight.
- Working days with DST transitions.

Never infer business days solely from `DAYOFWEEK` or Mon–Fri if the domain has a holiday calendar.

Store holiday/working calendars per jurisdiction/organization and test:
- Day before holiday.
- Holiday itself.
- Compensatory holiday.
- Weekends.
- Year rollover.
- Calendar version updates.

## 30. Testing Dates and Times in Distributed Systems

In multi-service architectures:
- Event producers suffer clock skew.
- Messages carry different `event_time` and `received_at`.
- Consumers retry minutes later.
- DB insert time can lag behind event time.
- Events arrive out of order.
- One service emits millisecond timestamps while another emits nanoseconds.

Distinguish:
- `occurred_at`: when the business event happened at the source.
- `received_at`: when the system received it.
- `processed_at`: when it was processed.
- `committed_at`: when it committed, if recorded.

Never overload a single `created_at` column for all of these meanings.

### 30.1. Clock Skew

If Service A runs 3 seconds ahead of Service B, timestamps from the two services may not reflect causal order. When exact ordering matters, use sequences, offsets, event versions, or causal metadata—never rely solely on sorting timestamps.

### 30.2. Monotonic Clock vs. Wall Clock

Wall clocks can jump via NTP adjustments. To measure elapsed processing duration inside a process, use a monotonic clock (such as `System.nanoTime()` in Java) rather than subtracting two `Instant`s when measuring short intervals safely.

## 31. Testing Timezone Databases and Environments

Timezone rules do not live solely in application code:
- JVM `tzdb`.
- OS `zoneinfo`.
- MySQL timezone tables.
- SQL Server Windows timezone registry/data.
- Oracle timezone files.
- Container images and OS package updates.

Log environment versions in test runs:
- DBMS product and version.
- JDBC driver version.
- JVM version.
- OS/container image.
- JVM default timezone.
- DB session timezone.
- DB timezone file / `tzdb` version where accessible.

### 31.1. Never Pin Offset Instead of Zone ID in Future Schedules

If you schedule an event for `2027-04-01` in a DST-observing zone, today's offset may not match the offset on that date. Store the zone ID and compute the offset for the target date using up-to-date timezone rules.

### 31.2. Policy When Laws Change After Schedule Creation

Two models exist:
- **Floating local schedule:** always runs at 09:00 under the region's updated law.
- **Fixed instant schedule:** locked to a single instant once computed regardless of later timezone law changes.

Choose per domain. Flights, calendar meetings, and payment schedules can carry different expectations.

## 32. Extended Boundary Test Dataset

Include these fixture groups:

**Calendar dates**
- Month start / month end.
- Feb 28, Feb 29, Mar 01.
- Years divisible by 100 and 400.
- Dec 31 and Jan 01.
- ISO week spanning year boundary.
- Skipped calendar dates in historical timezone transitions if supporting those zones.

**Instants**
- One precision unit before `start`.
- Exactly at `start`.
- Immediately before `end`.
- Exactly at `end`.
- Immediately after `end`.
- Same instant with different offsets.
- Fractional seconds exceeding target precision.

**Timezones**
- UTC.
- Non-DST zone.
- DST gap zone.
- DST fold zone.
- Zone with non-hour offset shifts.
- Session timezone differing from app timezone.

**Intervals**
- `start < end`.
- `start = end`.
- `start > end`.
- Two adjacent intervals.
- Two partially overlapping intervals.
- One interval enclosing another.
- Disjoint intervals.
- Inclusive/exclusive boundaries.

**Application**
- Fixed clock.
- Clock right before/after midnight.
- Connection pool reuse.
- Driver bind/read round-trip.
- Retries after timeout.
- DST `tzdb` upgrades.

## 33. Common Pitfalls and How to Fix Them

| Mistake | Consequence | Fix |
|---|---|---|
| Treating DATE as UTC midnight | Calendar date shifts across zones | Keep DATE / LocalDate |
| Treating LocalDateTime as an instant | Cannot pinpoint point in time | Attach zone/offset per contract |
| Storing offset instead of zone ID for recurring schedules | Breaks across DST or law changes | Store IANA zone ID |
| Relying on machine default timezone | Dev/CI/prod disagree on dates | Configure explicit ZoneId |
| Filtering dates with BETWEEN end-of-day | Drops sub-precision or double-counts midnight | Use `[start, next_start)` |
| Hardcoding 23:59:59.999999 | Depends on column precision | Exclusive next boundary |
| Filtering with DATE(column) = date | Hurts index use and depends on session | Range predicate |
| Adding 24 hours for next local day | Drifts across DST | Calendar day + zone |
| Adding 1 calendar day for 24h deadline | Elapsed span may be 23h or 25h | Use Duration |
| Assuming DST is always 1 hour | Breaks in certain regions | Use ZoneRules/tzdb |
| Missing gap policy | Jobs skipped or shifted unexpectedly | Explicit gap policy |
| Missing fold policy | Jobs run once or twice unexpectedly | Explicit offset/first/second/both policy |
| Testing only in Vietnam | Leaves DST completely untested | Add DST-observing zones |
| Using systemDefault() | Tests depend on host | Inject ZoneId/Clock |
| Scattering Instant.now() | Flaky tests | Inject Clock |
| Comparing formatted text across zones | Same instant renders different strings | Compare Instant |
| Ignoring session timezone | Silent conversion/display shifts | Set/assert session state |
| Confusing DB timezone with session timezone | Wrong dates/times | Inspect both |
| Assuming DATETIME carries timezone | No automatic conversion | Explicit UTC/local contract |
| Assuming TIMESTAMPTZ keeps zone ID | Loses source region name | Store zone ID separately |
| Assuming Oracle DATE is date-only | Misses time-of-day component | Respect Oracle DATE semantics |
| Assuming SQLite has native TIMESTAMP | Ambiguous mapping | Pick TEXT/INTEGER/REAL and unit |
| Mixing epoch seconds and milliseconds | Off by ×1000 | Clear column/unit naming |
| Not checking fractional seconds | Wrong round-trip | Test precision/rounding |
| Testing milliseconds on microsecond columns | Misses edge values | Build fixtures at target precision |
| Using BETWEEN for overlaps | Misses enclosing intervals | Formula `a < d AND c < b` |
| SELECT overlap check then INSERT | Race condition | Constraints/locking/serializable |
| Not validating `start < end` | Unexpected inverted/empty ranges | Check constraint / validation |
| Using locale week instead of ISO week | Wrong weekly reports | Standardize week convention |
| Equating 90 days with 3 calendar months | Wrong retention/billing periods | Duration vs. calendar policy |
| Mixing event time and received time | Wrong ordering/reporting | Separate columns, clear semantics |
| Measuring elapsed time with wall clock | Breaks on NTP clock jumps | Monotonic clock |
| Stale timezone tables | Named conversion returns NULL/wrong | Manage tzdb/table versions |
| Passing Windows zones as IANA IDs | Mapping fails | Controlled mapping table |
| Not testing connection pool reuse | Session state leaks | Reset/init sessions |
| Using current timestamp in equality tests | Flaky tests | Bind fixed fixtures |
| Emitting events before COMMIT | Events describe rolled-back work | Outbox / after-commit |
| Using timestamp as sole optimistic version | Precision collisions | Integer version column |

## 34. Practice Exercises with Answers

### Exercise 1 — DATE or TIMESTAMP?

Should birth date `1990-05-12` be stored as a UTC instant?

<details>
<summary>Answer</summary>

No. A birth date is a calendar date—use `DATE`/`LocalDate`. Do not attach UTC midnight unless the business explicitly requires an instant.

</details>

### Exercise 2 — LocalDateTime

Does `2026-10-03 09:00` identify a unique instant?

<details>
<summary>Answer</summary>

No. A timezone or offset is needed to map a local date-time to an instant.

</details>

### Exercise 3 — Offset and Zone

Can `+07:00` replace `Asia/Ho_Chi_Minh` in a multi-year recurring schedule?

<details>
<summary>Answer</summary>

No. An offset is only the displacement at one moment; a zone ID contains historical and future rules.

</details>

### Exercise 4 — Half-Open Interval

Does `[10:00, 11:00)` include `11:00` exactly?

<details>
<summary>Answer</summary>

No. Start is inclusive, end is exclusive.

</details>

### Exercise 5 — BETWEEN

Does `BETWEEN` usually include both bounds or only the lower bound?

<details>
<summary>Answer</summary>

Both bounds. That is why you should not use an estimated end-of-day bound when filtering dates.

</details>

### Exercise 6 — Adjacent Days

Does an event at exactly `00:00` on Oct 04 belong to Oct 03's interval `[Oct 03 00:00, Oct 04 00:00)`?

<details>
<summary>Answer</summary>

No. It belongs to Oct 04's interval starting at that exact instant.

</details>

### Exercise 7 — End-of-Day

Why shouldn't `23:59:59.999999` be used as `end`?

<details>
<summary>Answer</summary>

Column or driver precision may be higher or different, risking missed values right near the end of the day. Use the exclusive start of the next day.

</details>

### Exercise 8 — Overlap

When do `[a, b)` and `[c, d)` overlap?

<details>
<summary>Answer</summary>

When `a < d` and `c < b`. If `b = c`, they are adjacent and do not overlap.

</details>

### Exercise 9 — Empty Interval

Does `[start, start)` contain the instant `start`?

<details>
<summary>Answer</summary>

No. Under half-open semantics, this is an empty interval.

</details>

### Exercise 10 — Leap Years

Is 2000 a leap year? Is 1900 a leap year?

<details>
<summary>Answer</summary>

2000 is, because it is divisible by 400; 1900 is not, because it is divisible by 100 but not 400.

</details>

### Exercise 11 — Year 2100

Is `2100-02-29` valid in the Gregorian calendar?

<details>
<summary>Answer</summary>

No. 2100 is divisible by 100 but not 400.

</details>

### Exercise 12 — Adding Months

Does `2025-01-31 + 1 month` always yield the exact same result across Java, Oracle, and SQL Server?

<details>
<summary>Answer</summary>

Not automatically. Month-end adjustment rules depend on the API/DBMS; define a policy and test it.

</details>

### Exercise 13 — Calendar Day vs. Duration

How does adding one calendar day differ from adding 24 hours?

<details>
<summary>Answer</summary>

Calendar days follow local dates and zone rules; 24 hours is an absolute duration. Across DST, their local wall-clock times can differ.

</details>

### Exercise 14 — DST Gap

Local time `02:30` falls in a gap. How many valid offsets exist?

<details>
<summary>Answer</summary>

Zero valid offsets. You must apply a policy to skip, shift, or handle it explicitly.

</details>

### Exercise 15 — DST Fold

Local time `01:30` falls in an overlap. How many valid offsets can exist?

<details>
<summary>Answer</summary>

Two valid offsets, corresponding to two distinct instants.

</details>

### Exercise 16 — DST Day Length

How many hours long can a local day be?

<details>
<summary>Answer</summary>

Typically 23, 24, or 25 hours in 1-hour DST zones; some regions have other shifts, so never hardcode those numbers globally.

</details>

### Exercise 17 — Java ZoneId

To compute the start of a day in New York, should you use `LocalDate.atStartOfDay(ZoneId)` or append `'00:00Z'` manually?

<details>
<summary>Answer</summary>

Use `atStartOfDay(zone)` and convert to `Instant`. It applies zone rules and handles invalid midnights per the API.

</details>

### Exercise 18 — Java Clock

Why is injecting `Clock` better than calling `Instant.now()` directly in a business service?

<details>
<summary>Answer</summary>

You can supply `Clock.fixed` for deterministic tests independent of wall-clock time or default timezone.

</details>

### Exercise 19 — PostgreSQL timestamptz

Does `TIMESTAMPTZ` retain the source zone ID `Asia/Ho_Chi_Minh`?

<details>
<summary>Answer</summary>

No. It represents an instant; display depends on session timezone. If the zone ID is needed, store it separately.

</details>

### Exercise 20 — PostgreSQL Session

The same `timestamptz` displays differently after `SET TIME ZONE`. Did the instant change?

<details>
<summary>Answer</summary>

No. Only the representation/display in the session timezone changed.

</details>

### Exercise 21 — MySQL DATETIME

Does `DATETIME` convert automatically by session timezone like `TIMESTAMP`?

<details>
<summary>Answer</summary>

Not with the same semantics. `DATETIME` stores local date-time; `TIMESTAMP` converts based on session timezone.

</details>

### Exercise 22 — MySQL Named Zones

`CONVERT_TZ` returns NULL for a valid zone name. What is one cause to check?

<details>
<summary>Answer</summary>

MySQL's timezone tables may not be loaded/updated, or the zone name is unrecognized in that environment.

</details>

### Exercise 23 — SQL Server

Does `DATETIME2` store a zone ID?

<details>
<summary>Answer</summary>

No. `DATETIMEOFFSET` stores an offset, yet also does not store a region name like an IANA ID.

</details>

### Exercise 24 — Oracle DATE

Does Oracle `DATE` store hours/minutes/seconds?

<details>
<summary>Answer</summary>

Yes. Oracle `DATE` is not date-only.

</details>

### Exercise 25 — SQLite

Does SQLite have a dedicated native `TIMESTAMP` storage class?

<details>
<summary>Answer</summary>

No. It is typically stored as `TEXT`, `REAL`, or `INTEGER` per application contract.

</details>

### Exercise 26 — Precision

A microsecond column receives a Java `Instant` with nanoseconds. Is a round-trip test needed?

<details>
<summary>Answer</summary>

Yes. Determine whether the driver/DBMS truncates or rounds, and normalize equality checks to target precision.

</details>

### Exercise 27 — Sargability

Why can `WHERE DATE(created_at) = :d` perform worse than a range predicate?

<details>
<summary>Answer</summary>

Wrapping the column in a function prevents index range seeks and can depend on session timezone/casting. Compute `start`/`end` and filter directly.

</details>

### Exercise 28 — Session Timezone

Does a correct global timezone guarantee every pooled connection has the right session timezone?

<details>
<summary>Answer</summary>

No. Sessions can be modified per connection and pools can retain state. Initialize/reset sessions and test connection reuse.

</details>

### Exercise 29 — ISO Week

Why can Jan 01 belong to the previous ISO week-year?

<details>
<summary>Answer</summary>

ISO week 1 is the week containing the first Thursday; early days of January can still fall in the final week of the prior ISO week-year.

</details>

### Exercise 30 — 90 Days

Is "90 days retention" always equal to "3 calendar months"?

<details>
<summary>Answer</summary>

No. 90 days is a fixed count of days/duration per contract; 3 calendar months vary in total length.

</details>

### Exercise 31 — Event Time

How does `occurred_at` differ from `received_at`?

<details>
<summary>Answer</summary>

`occurred_at` is when the business event happened at its source; `received_at` is when the system received it. They differ under network delay or retries.

</details>

### Exercise 32 — Clock Skew

Why can't timestamps from two services always determine causal order?

<details>
<summary>Answer</summary>

Clocks on two hosts can skew or jump. Use versions, sequences, or causal metadata when causal ordering matters.

</details>

### Exercise 33 — Monotonic Clock

Which API should be preferred for measuring processing duration in Java?

<details>
<summary>Answer</summary>

`System.nanoTime()` for intra-process elapsed duration; `Instant`/wall clock for business timestamps.

</details>

### Exercise 34 — Contract Through End of Day

A coupon is valid through the end of Oct 31. What should the exclusive boundary be?

<details>
<summary>Answer</summary>

The start of Nov 01 in the business timezone, converted to an instant and checked with `created_at < end`.

</details>

### Exercise 35 — Grace Period

If a contract is valid when `now < deadline`, is it still valid right at `deadline`?

<details>
<summary>Answer</summary>

No. Strict less-than excludes the exact `deadline` instant.

</details>

### Exercise 36 — Oracle Timezone

Which two values should be queried to inspect DB timezone and session timezone?

<details>
<summary>Answer</summary>

`DBTIMEZONE` and `SESSIONTIMEZONE`.

</details>

### Exercise 37 — SQL Server Timezone Names

Which timezone naming system does SQL Server `AT TIME ZONE` typically use?

<details>
<summary>Answer</summary>

Windows timezone names; map carefully to IANA IDs if the application uses Java `ZoneId`.

</details>

### Exercise 38 — Recurring Schedules

A store runs at 09:00 daily in local time. Should you add `Duration` of 24 hours or compute the next day using `ZoneId`?

<details>
<summary>Answer</summary>

Compute the next calendar day using `ZoneId`. Adding 24 hours shifts the local hour across DST.

</details>

### Exercise 39 — Fixed Instant Schedule

A job must run strictly 24 elapsed hours after the previous run. Should you use `Period` or `Duration`?

<details>
<summary>Answer</summary>

24-hour `Duration` on an `Instant`.

</details>

### Exercise 40 — Testing Only in UTC

Will UTC-only tests catch DST bugs in New York?

<details>
<summary>Answer</summary>

No. You need fixtures in a zone with DST gaps and folds.

</details>

### Exercise 41 — Overlap Query

What case does `starts_at BETWEEN new_start AND new_end OR ends_at BETWEEN ...` miss?

<details>
<summary>Answer</summary>

It misses an existing interval that completely encloses the new interval. Use `starts_at < new_end AND new_start < ends_at`.

</details>

### Exercise 42 — Concurrent Reservations

Can two transactions both `SELECT` no overlap and then `INSERT` overlapping reservations?

<details>
<summary>Answer</summary>

Yes. You need constraints, locking, or suitable transaction isolation to protect the invariant under concurrency.

</details>

### Exercise 43 — Precision at End of Day

Can a microsecond column accept a nanosecond timestamp without losing information?

<details>
<summary>Answer</summary>

No. It must round/truncate to column precision, or store the raw source separately.

</details>

### Exercise 44 — Timezone Updates

A government changes DST rules for next year. What should a recurring-schedule app do?

<details>
<summary>Answer</summary>

Store the zone ID and recurrence rule, and update `tzdb` per policy. Distinguish floating local schedules from fixed instant schedules.

</details>

### Exercise 45 — Testing Database Current Time

Why can asserting equality between two calls to `CURRENT_TIMESTAMP` be flaky?

<details>
<summary>Answer</summary>

Evaluation timing, precision, and transaction semantics can differ. Use fixed bound values or assert within a defined tolerance.

</details>

### Exercise 46 — Connection Pools

What happens if a request changes the session timezone and returns the connection to the pool without resetting it?

<details>
<summary>Answer</summary>

The next request can receive that connection with the leftover timezone and compute unexpected dates/times.

</details>

### Exercise 47 — UTC Storage

If a `DATETIME` column is designated by convention to hold UTC, does the DBMS enforce UTC automatically?

<details>
<summary>Answer</summary>

No. `DATETIME` carries no timezone; all writers and readers must follow the contract or use appropriate types/constraints/adapters.

</details>

### Exercise 48 — Synthesis

Design tests for a local-day report for a New York store where the event column stores UTC instants and `occurred_at` is indexed.

<details>
<summary>Answer</summary>

1. Pick `ZoneId.of("America/New_York")` and the business date.
2. Compute `start = date.atStartOfDay(zone).toInstant()` and `end = date.plusDays(1).atStartOfDay(zone).toInstant()`.
3. Bind both instants into `occurred_at >= start AND occurred_at < end`.
4. Add fixtures immediately before `start`, at `start`, immediately before `end`, and at `end`.
5. Also pick DST gap/fold days and verify the UTC span can be 23 or 25 hours.
6. Test under both UTC and non-UTC session timezones.
7. Verify index range seek / partition pruning via `EXPLAIN`.
8. Use a fixed `Clock` for business logic and verify JDBC round-trip precision.

</details>

## 35. Pre-Release Checklist for Date and Time Features

- [ ] Identified whether each field is a `DATE`, local time, instant, or zoned schedule.
- [ ] Identified the authoritative timezone for each business flow.
- [ ] Stored zone ID whenever schedules depend on timezone rules.
- [ ] Finalized inclusive/exclusive semantics for deadlines and intervals.
- [ ] Used `[start, end)` for interval queries where appropriate.
- [ ] Tested right at `start`, just before `end`, right at `end`, and just after `end`.
- [ ] Tested month-end, leap years, year-end, and ISO weeks.
- [ ] Tested DST gaps/folds with a DST-observing zone.
- [ ] Tested local days shorter or longer than 24 hours.
- [ ] Verified precision and rounding over JDBC.
- [ ] Verified DB timezone and session timezone.
- [ ] Verified timezone tables / `tzdb` versions.
- [ ] Injected `Clock` in business logic.
- [ ] Tested connection pools for session state leakage.
- [ ] Bound typed parameters without implicit locale string parsing.
- [ ] Used range predicates to leverage indexes where appropriate.
- [ ] Tested overlaps and concurrency if reservations/scheduling exist.
- [ ] Distinguished event time, received time, and processing time.
- [ ] Specified retry/idempotency behavior for jobs crossing time boundaries.
- [ ] Ran integration tests against exact production DBMS/driver/runtime versions.

## 36. Key Takeaways to Remember

1. **DATE is a calendar date; LocalDateTime is not automatically an instant; Instant is an absolute point in time.**
2. **An offset is not a zone ID.** Recurring schedules need timezone rules, not just `+07:00`.
3. Identify the business timezone explicitly instead of relying on JVM, OS, or DB session defaults.
4. Intervals **[start, end)** let daily, monthly, weekly, and adjacent intervals filter cleanly without double counting.
5. `BETWEEN` is typically inclusive at both ends; never use `23:59:59.999` as a portable end-of-day.
6. Compute both day boundaries independently via `ZoneId`; DST days can be shorter or longer than 24 hours.
7. A DST gap has zero valid local times; a DST fold can have two offsets. Schedules must define policies clearly.
8. Adding a calendar day differs from adding a 24-hour `Duration`.
9. Leap years follow Gregorian rules; test century years like 1900, 2000, and 2100.
10. Adding months on month-end dates has engine-specific semantics across Java and DBMSs.
11. ISO week-years can differ from calendar years at year boundaries.
12. PostgreSQL `timestamptz` stores instants and renders per session; it does not retain the source zone ID.
13. MySQL `TIMESTAMP` converts per session timezone; `DATETIME` carries no timezone.
14. SQL Server `datetime2` has no timezone; `datetimeoffset` stores an offset without a zone ID.
15. Oracle `DATE` includes time components; `TIMESTAMP WITH LOCAL TIME ZONE` renders per session.
16. SQLite needs an explicit contract for `TEXT`/`INTEGER`/`REAL` and epoch units.
17. Timestamp precisions vary; test rounding/truncation with real drivers.
18. Use `Clock.fixed` and Java `ZoneId`/`ZoneRules` for deterministic tests.
19. Filter by range on columns rather than wrapping them in `DATE()`/`CAST()` when indexes are needed.
20. Inspect session timezones, connection pools, timezone tables, and `tzdb`/OS updates.
21. Separate `occurred_at`, `received_at`, `processed_at`, and commit time.
22. Test overlaps and concurrency using constraints/locking, not only `SELECT` before `INSERT`.
23. Tests running only in UTC or `Asia/Ho_Chi_Minh` do not test DST; include zones with gaps/folds.
24. Always ask: **"Is this value a calendar date, a local time, or an instant; which bounds are included; and which timezone and precision govern the outcome?"**

### Official Documentation References

- **Java Documentation:** `java.time`; `Instant`; `LocalDate`; `LocalDateTime`; `ZonedDateTime`; `ZoneRules`; `Clock`; `Duration`; `Period`; JDBC 4.2 temporal mappings.
- **PostgreSQL Documentation:** Date/Time Types; Date/Time Functions and Operators; Time Zones; Date/Time Input and Output; Range Types.
- **MySQL Reference Manual:** Date and Time Data Types; Time Zone Support; Date and Time Functions; Fractional Seconds; Server System Variables.
- **Microsoft Learn — SQL Server:** Date and Time Data Types; `AT TIME ZONE`; Date and Time Functions; `datetime2`; `datetimeoffset`; `SET DATEFIRST`/`DATEFORMAT`.
- **Oracle Database SQL Language Reference:** Datetime Data Types and Time Zone Support; Datetime Expressions; `CURRENT_DATE`; `CURRENT_TIMESTAMP`; `DBTIMEZONE`; `SESSIONTIMEZONE`; Interval Types.
- **SQLite Documentation:** Date And Time Functions; Datatypes; `unixepoch`; datetime modifiers; Compile-Time Options.
- **IANA Time Zone Database:** Zone rules and release notes for changes in civil time.
- **JDBC Driver Documentation:** Temporal type mappings, `Calendar` handling, precision, session initialization, and timezone connection properties.

**Final takeaway:** Date and time testing must start from data semantics and boundary rules. Use instants for absolute points in time, zone IDs for local schedules, half-open intervals for queries, fixed fixtures for tests, and verify exact DBMS precision and session timezones. Only when points before, right on, and after every boundary produce defined outcomes can an application remain trustworthy at midnight, month-end, and across clock changes.
