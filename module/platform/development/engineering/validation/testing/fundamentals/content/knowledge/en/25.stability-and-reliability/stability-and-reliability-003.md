# Clocks, Timezones, Locales, and Time-Dependent Data

A student submits an assignment at 23:58 Vietnam time, but the server stores the timestamp in UTC. The instructor views the history the next day and sees the record on a different date. A recurring class at 09:00 in Ho Chi Minh City might be displayed as 10:00 after a user changes timezones. A deadline test running right at the deadline might alternately PASS or FAIL if the test clock and application clock differ by a few seconds. A monthly revenue report may be wrong when the system uses the wrong timezone or business calendar.

Time is semantic data, not merely a character string or a number. To test properly, you must distinguish an **instant** from a **civil date/time**, understand UTC, offsets, and timezones, control clocks, define locales, calendars, and formatting rules, and prepare reproducible time-dependent data.

This lesson explains how to design and execute tests for features involving clocks, timezones, locales, and time-varying data. Topics include timestamps, daylight saving time (DST), ambiguous or nonexistent local times, calendar arithmetic, business days, expirations, effective-dated data, clock skew across services, storage precision, and techniques for controlling time in tests.

This lesson belongs to the **Stability and Reliability** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose manual or automated testing, log defects, and evaluate coverage by risk. The goal is to make time-dependent results verifiable, reproducible, and explainable.

## Learning Objectives

After this lesson, you can:

1. Distinguish instant, local date/time, date-only, time-only, duration, and period.
2. Explain the roles of UTC, timezone identifiers, UTC offsets, and daylight saving time.
3. Identify ambiguous or nonexistent points in time during timezone conversions.
4. Distinguish locale from timezone and select appropriate formatting/parsing rules.
5. Design tests for deadlines, expiries, recurring schedules, business days, and time ranges.
6. Use fixed clocks, controllable clocks, and time providers to build deterministic tests.
7. Test timestamp precision, rounding, clock skew, and event ordering.
8. Prepare fixtures for effective-dated data, historical data, and daily-changing data.
9. Distinguish application bugs from clock, timezone, locale, or environment discrepancies.
10. Build a time-testing matrix by boundary, timezone, locale, and risk.

## 1. Time Is Part of Test Data

A test case may take inputs like birth date, deadline, order creation time, payment time, login session duration, or job execution schedule. These values can change meaning depending on timezone, locale, calendar, and execution time.

For example, the string `2026-12-14T09:00:00` could mean:

- 09:00 UTC.
- 09:00 Vietnam time.
- 09:00 in the user's timezone.
- A local date/time with no timezone attached.

If the system does not explicitly define the semantics, two components may interpret the same string in two different ways.

### 1.1. Fundamental Time Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| Instant | A single point on the global timeline | `2026-12-14T02:00:00Z` |
| Local date/time | Date and time on a local calendar/clock, not necessarily identifying an instant | `2026-12-14 09:00` |
| Date-only | A calendar date, without time of day | `2026-12-14` |
| Time-only | Time of day, without a date | `09:00` |
| Duration | Measurable elapsed time between two instants | 90 minutes |
| Period | Interval in calendar units | 1 month, 1 year |
| Timezone | Mapping rules between instants and local time by location/history | `Asia/Ho_Chi_Minh` |
| UTC offset | Difference at a point in time relative to UTC | `+07:00` |
| Locale | Language and data presentation conventions | `vi-VN` |

Do not substitute these types for one another. A birth date is usually date-only; a payment timestamp is an instant; a weekly class at 09:00 can be a local time bound to the campus timezone.

### 1.2. Instants and Local Date/Times Differ

An instant identifies a point in time independent of where it is displayed. A local date/time represents what people see on a clock and calendar in a specific place.

Example:

- Instant: `2026-12-14T02:00:00Z`.
- In `Asia/Ho_Chi_Minh`: `2026-12-14 09:00 +07:00`.

The two notations above represent the same instant. However, the local date/time `2026-12-14 09:00` without a timezone is insufficient to determine an instant.

### 1.3. Date-Only Is Not Midnight UTC

A birth date `2000-05-10` is normally just a calendar date. If stored as `2000-05-10T00:00:00Z` and displayed in another timezone, the date can become May 9 or May 10 depending on the offset. That can skew ages or reports.

Use a date-only type for date-only concepts. Convert to an instant only when the business defines a specific point in time—for example, taking effect at 00:00 in the organization's timezone.

## 2. UTC, Offsets, and Timezones

### 2.1. UTC as a Reference Baseline

UTC (Coordinated Universal Time) is the standard reference for storing and exchanging instants. Systems typically store timestamps in UTC and convert to local time for display.

Example:

~~~text
Instant UTC:       2026-12-14T02:00:00Z
Local time HCMC:   2026-12-14T09:00:00+07:00
~~~

When testing APIs or databases, verify whether the system converts consistently. Do not assume every timestamp with a `Z` suffix or offset is handled properly just because the string looks valid.

### 2.2. What Is a UTC Offset?

A UTC offset is the difference at a point in time between local time and UTC. For instance, `+07:00` means local time is seven hours ahead of UTC.

An offset alone does not fully describe a timezone. A timezone can change its offset historically or under DST rules. Storing only `+07:00` prevents the system from deriving historical or future rules for a location.

### 2.3. Use Timezone Identifiers Instead of Fixed Offsets When Local Rules Matter

Timezone identifiers like `Asia/Ho_Chi_Minh` or `Europe/Paris` represent named timezone rule sets, including historical and policy changes. Timezone names are provided by timezone databases such as the IANA Time Zone Database.

If the business rule is "class starts at 09:00 at the venue," store the local time and timezone identifier, then compute the corresponding instant for each date. Storing only `+07:00` can prevent the application from adapting correctly if timezone rules change in the future.

### 2.4. Testing UTC ↔ Local Conversions

Test both directions:

1. Send a UTC instant and verify the displayed local time is correct.
2. Input a local date/time with a timezone and verify the stored instant is correct.
3. Read back the data and verify round-tripping does not alter the instant.
4. Check that the offset applied corresponds to that specific date rather than applying today's offset to historical dates.

Test example:

~~~python
instant = parse_instant("2026-12-14T02:00:00Z")
local = convert_to_zone(instant, "Asia/Ho_Chi_Minh")

assert local.date == "2026-12-14"
assert local.time == "09:00"
assert local.offset == "+07:00"
~~~

The code above illustrates the idea; exact APIs depend on the language and time library.

## 3. Daylight Saving Time and Special Local Times

Some timezones shift clocks seasonally. When clocks spring forward to daylight time or fall back to standard time, a local time range can either not exist or occur twice.

### 3.1. Nonexistent Local Time

When clocks jump forward, an interval of local time is skipped. For example, in a hypothetical timezone jumping from 01:59 to 03:00, the local time 02:30 does not exist on that day.

The system must have a policy:

- Reject the nonexistent local time.
- Adjust automatically to the next valid time.
- Apply another business-specified rule.

Tests must verify the specific policy rather than assuming all libraries behave the same way.

### 3.2. Ambiguous Local Time

When clocks fall back, an interval of local time occurs twice. The local time 01:30 can correspond to two different instants, each with a different offset.

The system must know how to resolve it:

- Pick the earlier offset.
- Pick the later offset.
- Prompt the user to choose.
- Store the selection or fold/disambiguation flag per the API.

Without a clear policy, schedule or transaction records can be created at the wrong instant.

### 3.3. DST Test Matrix

For timezones with DST, select at least:

- A point immediately before the clock transition.
- A local time falling inside the skipped gap.
- A point immediately after the transition.
- A local time occurring twice.
- Both instants corresponding to the repeated local time.
- A normal day in the opposite season.

Do not test only the current date. DST rules vary by year and may be updated in the timezone database.

### 3.4. Timezone Databases Can Change

Policy changes can trigger timezone database updates. Conversion results for a future local date/time may change under a newer timezone data version.

For long-term scheduling systems, record the timezone identifier and the policy for handling local rule changes. Tests should include updating the timezone database in a test environment and evaluating stored schedules.

## 4. Locale Is Not Timezone

Locale governs how language and data are formatted or parsed. Timezone governs how instants map to local time. The two concepts are independent.

Examples:

- Locale `vi-VN` and timezone `Asia/Ho_Chi_Minh`.
- Locale `en-US` and timezone `Asia/Ho_Chi_Minh`.
- Locale `vi-VN` and timezone `America/Los_Angeles`.

A user may select Vietnamese as their language while located in another timezone. Never infer timezone solely from locale or language.

### 4.1. Date Formatting

The same date can be presented as:

- `14/12/2026`.
- `12/14/2026`.
- `2026-12-14`.
- `14 tháng 12, 2026`.

If tests compare displayed strings, set the locale explicitly. If tests verify an API contract, prefer the standard format specified by the contract—typically ISO 8601 for timestamps.

### 4.2. Ambiguous Date Parsing

The string `04/05/2026` can mean May 4 or April 5 depending on locale. Parsing tests must specify:

- Applied locale.
- Accepted formats.
- Whether ambiguous formats are allowed.
- Which error code/message is returned on invalid formats.
- Whether inputs are normalized before storage.

Never use the test runner's default locale as the expected baseline. Set locale explicitly in fixtures or request context.

### 4.3. Number and Currency Formatting

Locale can affect:

- Thousands separators.
- Decimal separators.
- Currency symbol placement.
- Whitespace and Unicode characters.
- Number of decimal places.

For example, `1.234,50` and `1,234.50` can represent the same value under different conventions. Tests must distinguish numeric values from formatted strings.

### 4.4. Language, Plurals, and Calendars

Locale can also affect:

- Month and weekday names.
- Singular/plural rules.
- Calendar system in use.
- First day of week.
- Weekly calendar display.
- Numerals and script direction/writing rules.

If a product supports multiple locales, maintain a matrix for critical formats. You do not need to multiply every business test across every locale; prioritize formatting/parsing, date/time, currency, and high-risk flows.

## 5. Time Calculations: Duration and Calendar Period

### 5.1. Duration Is a Measurable Time Span

Duration is typically expressed in seconds, milliseconds, or smaller units. Examples:

- 30-second timeout.
- 15-minute session lifetime.
- 2.4-second processing time.

Adding a duration to an instant is usually deterministic:

~~~text
expires_at = issued_at + 15 minutes
~~~

However, when computing in a local calendar, a day is not always equal to 24 hours due to DST or calendar rules.

### 5.2. Period Is a Calendar-Based Interval

A period such as one month or one year is calculated by the calendar, not a fixed number of seconds.

Examples:

- Adding one day to March 10.
- Adding one month to January 31.
- Extending February 29 by one year.

These cases require a policy when the target date does not exist:

- Clamp to the last day of the month.
- Spill into the next month if valid.
- Reject.
- Apply a dedicated business rule.

Tests must clearly state expected results per the policy.

### 5.3. Inclusive and Exclusive Boundaries

A deadline can be defined as:

- Submission allowed when `now <= deadline`.
- Submission allowed only when `now < deadline`.

The two rules differ right at the deadline instant. Tests should include:

1. An instant before the deadline.
2. Exactly at the deadline.
3. An instant after the deadline.

Similarly, an effective range may be `[start, end)`, meaning start-inclusive and end-exclusive. Never guess from how dates are displayed.

### 5.4. Business Days and Holidays

A rule like "process within three business days" requires a calendar, a timezone, and a holiday list. Three calendar days do not equal three business days.

Tests must specify:

- National or organizational calendar.
- Weekend days.
- Holiday set and version.
- Business day start/end hours.
- Cut-off time.
- Organization timezone.
- How calculation works when starting on a weekend/holiday.

A holiday calendar is time-dependent data that must be versioned or have its update source recorded.

## 6. Clock Control: Making Tests Deterministic

### 6.1. Why Not Depend on the Real Clock?

Tests using real time can:

- Cross a boundary during execution.
- Fail when the machine is slow or CI queues are backed up.
- Depend on the runner's timezone.
- Make testing token expiration impractical without waiting.
- Make bugs occurring at a specific time hard to reproduce.

Instead of waiting, use a clock abstraction so the test selects the instant.

### 6.2. Fixed Clock

A fixed clock always returns the same instant:

~~~python
class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now(self):
        return self.instant
~~~

Tests can set the instant before the deadline, at the deadline, or after the deadline. The same fixture yields repeatable results.

### 6.3. Mutable/Controllable Clock

A clock that can advance or rewind per scenario:

~~~python
class TestClock:
    def __init__(self, instant):
        self.current = instant

    def now(self):
        return self.current

    def advance_seconds(self, seconds):
        self.current += seconds
~~~

Session test example:

1. Fix the clock at 09:00.
2. Issue a session with a 15-minute TTL.
3. Verify the session is still valid at 09:14:59.
4. Advance the clock to 09:15:00.
5. Verify the expiry policy at the boundary.

If business logic uses wall clock and monotonic clock differently, do not use a single clock type for every measurement.

### 6.4. Wall Clock and Monotonic Clock

Wall clock represents calendar time (e.g., UTC timestamps) and can be adjusted by time synchronization or system administration. Monotonic clock only guarantees forward progression and is suitable for measuring elapsed durations/timeouts.

Use:

- Wall clock for timestamps, calendar deadlines, and creation times.
- Monotonic clock for timeouts, elapsed time, and duration measurement.

Never measure a timeout by subtracting two wall-clock timestamps if the clock can jump backward or forward.

### 6.5. Inject Clocks at a Unified Boundary

If each module calls the system clock directly, a test might set the clock for service A while service B still reads real time. Pass a time provider via dependency injection or a unified abstraction at the appropriate boundary.

In multi-service systems, one process's test clock does not automatically control another service's clock. Separate test interfaces or simulation mechanisms are needed per service.

## 7. Testing Deadlines, Expiries, and Time-to-Live

### 7.1. Deadlines

For deadline D, design three conditions:

| Condition | Test Instant | Expected |
| --- | --- | --- |
| Before deadline | D minus one unit of precision | Accepted |
| At deadline | D | Per inclusive/exclusive rule |
| Past deadline | D plus one unit of precision | Rejected |

Choose the unit of precision per the contract, such as seconds or milliseconds. Do not sleep for 1 second if you can control the clock.

### 7.2. Session/Token Expiry

Check:

- Token valid immediately after issuance.
- Token still valid just before expiry.
- Token at expiry per semantics.
- Token after expiry.
- Clock skew allowance if any.
- Refresh token and access token having different TTLs.
- Revoking a token before expiry.

If the system allows a clock skew grace period, test both before and after the grace boundary.

### 7.3. Cache TTL

Caches may expire by elapsed time or refresh upon access. Tests need to distinguish:

- Whether TTL starts on write or on read.
- Sliding expiration versus absolute expiration.
- Whether stale cache entries are served or evicted.
- Manual invalidation.
- The cache's clock source.

Do not assume a cache expires at exact millisecond granularity if the implementation uses an asynchronous scheduler/cleanup. Expected results must reflect the contract and allowed lag.

### 7.4. Licenses, Subscriptions, and Time-Limited Access

Test subscriptions:

- Effective from start inclusive or exclusive.
- Exact expiry instant.
- Renewal before/after expiry.
- Grace period.
- Changing display timezone without changing the underlying instant.
- Late payments or delayed events.

This is a high-risk area because it can impact access control and revenue.

## 8. Recurring Schedules and Background Jobs

### 8.1. Scheduled by Instant or Local Time?

"Run at 02:00 UTC daily" is a UTC-based schedule. "Send notification at 09:00 learner local time" is a schedule based on local time and the user's timezone.

The two behave differently when timezones change or DST occurs. Tests must clearly note whether a schedule is defined in:

- UTC.
- Organization timezone.
- User timezone.
- Unzoned local time.

### 8.2. Daily/Weekly/Monthly Schedules

Cases:

- Daily at a specific hour.
- Weekly on Mondays.
- First day of the month.
- Last day of the month.
- First business day.
- Every 24 hours since the last run.

"Every day" can mean the same local time each day or every 24 hours. Those two meanings diverge around DST transitions.

### 8.3. Missed Executions and Catch-Up

If a worker is down during a scheduled time, upon restart:

- Does it catch up on every missed run?
- Run only the most recent one?
- Skip if overdue?
- Cap catch-up attempts?
- How does it prevent duplicate runs across multiple active workers?

Tests should simulate clocks, schedulers, and worker restarts; verify execution counts and idempotency.

### 8.4. A Scheduler Is Not a Clock

The clock determines the current instant; the scheduler decides when work is dispatched. Testing the clock does not automatically make a real scheduler fire immediately. You need an abstraction or test harness for the scheduler, along with integration tests verifying the real scheduler is configured correctly.

## 9. Timestamps, Precision, and Event Ordering

### 9.1. Storage Precision

Systems may store timestamps at different precisions:

- Seconds.
- Milliseconds.
- Microseconds.
- Nanoseconds.

If an application emits nanosecond timestamps but the database stores microseconds, round-tripping can lose precision. Tests must verify the precision contract and expected values after save/read.

### 9.2. Rounding and Truncation

Rounding adjusts by rule; truncation drops excess precision. The two operations can yield different results.

For example, `10:00:00.987654` could be stored as:

- `10:00:00.987` if truncated to milliseconds.
- `10:00:00.988` if rounded to nearest millisecond.

Test boundaries to verify semantics. Do not use approximate comparisons if the contract specifies an exact rounding rule.

### 9.3. Clock Skew Between Services

Two machines' clocks may drift by milliseconds or more. If service A emits an event with its timestamp, and service B receives it and records its own timestamp, timestamp order does not necessarily reflect causal order.

Tests need to distinguish:

- Event creation time.
- Event publication time.
- Receive time.
- Processing time.
- Database commit time.

Never rely solely on timestamps to infer causal order if the system does not guarantee clock synchronization. Sequence numbers, versions, offsets, or correlation/causation IDs can be used instead.

### 9.4. Monotonicity and Ordering

Some behaviors require non-decreasing timestamps or increasing sequences:

- Record update versions.
- Event sequence numbers.
- Audit timestamps.
- Change history.

If the contract guarantees ordering only by sequence, assert the sequence. If timestamps must increase, define how multiple events at the same instant or under precision rounding are handled.

### 9.5. NTP and Environment

NTP or time-sync mechanisms keep servers close to a common baseline. Still, test environments can experience clock drift or clock adjustments. Record sync sources and skew when testing timeouts, distributed systems, or audit chronologies.

## 10. Time-Dependent Data and Effective-Dated Data

### 10.1. Effective-Dated Data

A record may have:

- `valid_from`: effective start time.
- `valid_to`: effective end time.
- `recorded_at`: time recorded by the system.
- `updated_at`: time updated.

These fields are not synonymous. For instance, a tuition rate effective from January 1 might be entered into the system earlier on December 15. Tests must specify at what time and along which time dimension queries run.

### 10.2. Valid Time and Transaction Time

In temporal data modeling:

- **Valid time** describes when a fact/value is effective in the business world.
- **Transaction time** describes when data was stored or recorded in the system.

For example, a decision effective March 1 might be entered on March 5. The report "what was effective on March 2?" differs from "what did the system know on March 2?".

Tests must choose the right time dimension. For bitemporal data, queries may need both valid time and transaction time.

### 10.3. Historical Data and Current Data

When a value changes over time, tests need to know:

- Current value.
- Value at a past instant.
- Projected future value.
- Change history.
- Backdating or future-dating rules.

Do not merely update the current fixture if the goal is testing history. Use data with explicit effective ranges and no unintended overlaps.

### 10.4. Time-Varying External Data

Examples:

- Exchange rates.
- Holiday calendars.
- Period-based product pricing.
- Quotas.
- Subscription status.
- Open course enrollment lists.
- Tax policies.

For reproducible tests, record the version/source and snapshot timestamp of the data. Never fetch live exchange rates or holiday calendars directly in regression tests without fixing expected values.

## 11. Locale and Timezone in the Test Environment

### 11.1. Explicit Configuration

Every relevant test should declare:

- Locale.
- Timezone identifier.
- Calendar system if non-default.
- Clock instant.
- Decimal/currency format if applicable.
- Encoding.

Do not let outcomes depend on the runner machine's or personal browser's settings.

### 11.2. Locale/Timezone Matrix

Select representative pairs based on risk:

| Locale | Timezone | Purpose |
| --- | --- | --- |
| `vi-VN` | `Asia/Ho_Chi_Minh` | Primary local formatting and time |
| `en-US` | `Asia/Ho_Chi_Minh` | Decouple locale from timezone |
| `vi-VN` | `UTC` | Test timezone differing from locale |
| `en-GB` | `Europe/London` | Test format and DST |
| `ja-JP` | `Asia/Tokyo` | Different locale and calendar/format |

This is an example matrix. Select locales and timezones actually supported by the product; there is no need to run every business test across every pair.

### 11.3. Browser and Server May Have Different Locales/Timezones

The frontend may format using the browser's locale/timezone; the backend may use the organization's timezone. Tests must specify the source of each value:

- Does the client send local date/time or an instant?
- Which timezone does the server parse against?
- Does the API return UTC or local time?
- Which preference does the UI format with?

A common bug is the browser displaying correctly while the backend saves the wrong instant, or the API being correct while the UI uses the test machine's timezone unexpectedly.

## 12. Designing Test Cases for Time-Dependent Behavior

### 12.1. Design Steps

1. Identify the data type: instant, date-only, local time, duration, or period.
2. Identify affecting timezone/locale/calendar.
3. Read rules on boundaries, precision, DST, and defaults.
4. Select a controllable clock.
5. Prepare fixtures with explicit timestamps.
6. Determine expected results via an independent oracle.
7. Run points before, at, and after boundaries.
8. Capture actuals from responses, persisted state, and side effects.
9. Verify round-trips and conversions if applicable.
10. Save timezone database version, environment, and clock context when needed.

### 12.2. Boundary-Value Analysis

For deadline D with one-second precision, choose:

- D - 1 second.
- D.
- D + 1 second.

For a 15-minute TTL:

- 14:59.
- 15:00.
- 15:01.

For month-end dates:

- Day 28/29/30/31 depending on the month.
- Add one month.
- Add one day.

For DST:

- Before the gap.
- Inside the gap.
- After the gap.
- Both occurrences of an ambiguous local time.

Boundaries must be grounded in actual precision and policy, not arbitrary points.

### 12.3. Equivalence Partitions

Inputs can be partitioned into:

- Valid instant before deadline.
- Instant at deadline.
- Overdue instant.
- Valid timezone.
- Unsupported timezone identifier.
- Existing local time.
- Nonexistent local time.
- Ambiguous local time.
- Supported locale.
- Unsupported locale.

Select representatives from each partition and add boundaries/high-risk cases.

### 12.4. Combining Time and Business Data

A deadline test does not check timestamps alone. It may require:

- Actor having the proper role.
- Assignment in `OPEN` state.
- Submission containing valid data.
- Deadline taken from the right timezone.
- Correct post-operation state.
- No record created if overdue.

Keep the objective clear: if the goal is the deadline boundary, hold other data constant so it does not introduce noise.

## 13. Common Bugs and Classification

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| Date displays off by one day | Date-only converted to instant, wrong timezone | Check data types and conversion |
| Deadline passes intermittently | Real clock, precision, or unclear boundary | Fixed clock, log instant and timezone |
| Meeting schedule shifts after DST | Stored instant instead of local schedule or vice versa | Check schedule semantics and timezone ID |
| Timestamps fail to increase | Clock skew or low precision | Compare sequence, monotonic clock, and storage precision |
| Token expires early | Clock skew, TTL, or grace policy | Compare issue/expiry/validation times |
| Monthly report inaccurate | Timezone and inclusive/exclusive date range | Determine period's start/end instants |
| Holiday counted as business day | Stale holiday dataset or wrong calendar | Check holiday set version |
| Locale parsing error | Using runner's default locale | Set locale explicitly |
| Job runs twice | Catch-up or scheduler concurrency | Idempotency and execution key |
| Test flaky around midnight | Test crossing real boundary | Fixed clock or explicit timestamp fixture |

Do not immediately conclude these are application defects. Verify runner clock, timezone, locale, timezone database, precision, and fixture data first; then compare actuals against the contract.

## 14. End-to-End Example: Assignment Deadlines and Class Schedules

### 14.1. Assignment Deadline

An assignment has a published deadline of 23:59:59 on 14/12/2026 in `Asia/Ho_Chi_Minh`. The system stores UTC instants.

Test workflow:

1. Declare timezone identifier `Asia/Ho_Chi_Minh`.
2. Convert local deadline to a UTC instant using the timezone database.
3. Inject a fixed clock.
4. Create an `ACTIVE` student and an `OPEN` assignment.
5. Run tests at instants before the deadline, at the deadline, and after the deadline.
6. Verify response, submission record, and state.

If policy allows submissions through the end of second 23:59:59, determine the clock and API precision. If the API accepts millisecond timestamps, `23:59:59.500` may still fall within the deadline date yet be after the exact `23:59:59` point. Expected results must clarify truncation or rounding.

### 14.2. Recurring Class at 09:00

A class occurs at 09:00 every Monday in the campus timezone.

The data design should store:

- Local time: `09:00`.
- Day of week: Monday.
- Campus timezone identifier.
- Start/end rules.
- Effective range of the schedule.

When generating occurrences, the system converts each day's local date/time into an instant. If the timezone observes DST, instants across weeks may shift by an hour while local time stays `09:00`.

If the actual requirement is "every 168 hours," that is a different duration schedule. Tests must distinguish the two semantics.

### 14.3. Monthly Reports

December's report in the organization's timezone must define:

- Start instant: start of day 01/12 in the organization's timezone.
- End instant: start of day 01/01 of the next month in that timezone.
- Range rule: start inclusive, end exclusive.

Queries should select records whose instant falls within `[start, end)`. Avoid computing `end` as `start + 30 days` because months have varying lengths.

## 15. Practice Exercise: Testing Dates and Effective-Dated Data

A subscription management system has the following rules:

- A subscription has a start date and end date in the organization's timezone.
- Users can view expiration according to their personal locale.
- Access is effective from the start instant and ends at the end instant.
- One-month renewal follows the calendar.
- Revenue reports are grouped by the organization's month.

Initial information:

- Organization uses timezone `Europe/Paris`.
- User selects locale `vi-VN`.
- API stores UTC timestamps.
- A subscription starts on the last day of a month.
- The team discovers the renewal test fails in some months but not others.

### Questions

1. Why does locale `vi-VN` not mean the timezone is `Asia/Ho_Chi_Minh`?
2. Which fields require distinguishing instant and date-only?
3. Which boundaries around start/end should be tested?
4. Why can't a one-month renewal be replaced by adding 30 days?
5. How should monthly reports determine time ranges?
6. What should be checked if failures occur only around month-end or when the timezone changes DST?

### Suggested Solution

**1. Locale and timezone are independent:** `vi-VN` determines formatting/language; `Europe/Paris` determines the organization's local time rules. A user can read Vietnamese while the subscription still follows the organization's timezone.

**2. Data types:** access start/end must convert cleanly to instants; calendar start dates may be stored as date-only alongside timezone/policy if defined by calendar date. UI display uses the user's locale without altering the source instant.

**3. Boundaries:** immediately before start, at start, immediately after start; immediately before end, at end, immediately after end. Verify start/end inclusivity/exclusivity and timestamp precision.

**4. Calendar month differs from 30 days:** months have 28, 29, 30, or 31 days. Renewing from day 31 requires a policy when the target month has no day 31—such as clamping to the last day of the month or another approved rule.

**5. Monthly reports:** compute the start instant of the first day of the month and the end instant of the first day of the next month in `Europe/Paris`; use `[start, end)` to avoid double-counting boundary records.

**6. Investigation:** inspect timezone database version, DST gaps/overlaps, month-end rules, ambiguous local times, fixture data timezones, precision/rounding, and runner clocks. Reproduce using fixed clocks and timezone-explicit fixtures.

## 16. Time, Timezone, and Locale Testing Checklist

### Time Model

- [ ] Is each field identified as instant, date-only, local date/time, time-only, duration, or period?
- [ ] Is a timezone identifier present where local rules are needed?
- [ ] Are UTC offset and timezone distinguished?
- [ ] Is start/end inclusivity or exclusivity clear?
- [ ] Are precision and rounding/truncation defined?

### Timezones and Calendars

- [ ] Are UTC ↔ local round-trips tested?
- [ ] Are historical/future timezones tested if required by the business?
- [ ] Are DST gaps and ambiguous local times handled per policy?
- [ ] Are month-end dates, leap years, and calendar periods tested?
- [ ] Do business day and holiday calendars have versions/sources?

### Locale

- [ ] Is locale configured explicitly?
- [ ] Is ambiguous date parsing tested?
- [ ] Do number, currency, and date formats match locale?
- [ ] Is locale prevented from being used in place of timezone?
- [ ] Do browser/client and server share consistent semantics?

### Clocks and Determinism

- [ ] Do tests use fixed/controllable clocks when appropriate?
- [ ] Do timeouts use a monotonic clock?
- [ ] Is clock skew between services accounted for?
- [ ] Are random seeds and fixture timestamps saved when needed?
- [ ] Do tests avoid depending on midnight or real execution time?

### Data and Evidence

- [ ] Are effective date, valid time, and transaction time distinguished?
- [ ] Do external data snapshots have versions and timestamps?
- [ ] Does evidence record actual instant, timezone, locale, and run ID?
- [ ] Are dependencies and schedulers controlled?
- [ ] Are failures reproducible and classified across product/environment/setup?

**Key Takeaways:** Reliable time testing starts with defining the exact data semantics. Instant, local date/time, date-only, duration, and period are not arbitrarily interchangeable. UTC is the reference baseline; timezone identifiers hold local rules; locales govern presentation and parsing. Control clocks, test boundaries, DST, month-end dates, precision, clock skew, and effective-dated data. When saving evidence, always record the instant, timezone, locale, and environmental conditions so results can be reproduced and explained.
