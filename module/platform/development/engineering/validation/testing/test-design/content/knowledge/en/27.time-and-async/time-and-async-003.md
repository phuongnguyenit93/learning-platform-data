# Timezones, DST, Calendars, and Date Boundaries

## Objectives and Scope

Time appears in business requirements through phrases such as "today," "before midnight," "after 30 days," "the next business day," "at 9:00 AM branch time," or "on the last day of every month." These expressions look simple yet can carry multiple meanings. An absolute point in time, a date on a local calendar, and a time on a local clock are not the same kind of data. If a system treats them identically, bugs can surface at date boundaries, across timezone changes, during Daylight Saving Time (DST) transitions, at month ends, or when holiday calendars apply.

Test design for time must begin by clarifying which quantity the requirement refers to. Is the system handling an instant on a timeline, a local date, a local time, an elapsed duration, or a calendar rule? Which timezone is authoritative? Which DST rules apply? When a local time repeats or does not exist, how must the system respond? Are day boundaries calculated in UTC or in a business timezone? These questions determine test inputs, expected results, and test coverage.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on turning time requirements into clear test cases—particularly around timezones, DST, calendars, and date boundaries. Topics include distinguishing instants from calendar time, converting between UTC and local time, handling non-existent or repeated hours, date/month arithmetic, business calendars, serialization, and persistence. Tests must use timezone rules from defined sources, control clocks, and check values right around boundaries. Do not invent timezones, DST policies, or calendar rounding rules when requirements do not specify them.

After this lesson, learners will be able to:

- Distinguish instants, local dates, local times, local datetimes, offsets, and timezones.
- Determine when to store UTC instants versus preserving business timezones.
- Distinguish fixed offsets from timezones carrying historical and DST rules.
- Design tests for DST gaps and DST overlaps.
- Determine expected results for start/end dates in local timezones.
- Test midnight boundaries, month ends, leap years, and year transitions.
- Distinguish elapsed durations from calendar arithmetic.
- Test business calendars, weekends, and holidays.
- Control clocks, timezone databases, and locales in tests.
- Design tests for serialization, APIs, databases, and recurring schedules.
- Use half-open time intervals to prevent boundary discrepancies.
- Trace every time rule to an authoritative requirement and policy.
- Classify failures caused by logic, timezone data, configuration, or environment.

## 1. Distinguishing Time Concepts

### 1.1. Instant: An Absolute Point in Time

An instant is a specific point on the timeline, independent of how it is displayed in any timezone. For example, the same instant may be represented as 09:00 in one region and 02:00 UTC in another.

An instant fits events that occurred or timestamps requiring global comparison:

- When an order was created.
- When a payment was confirmed.
- When a message was received.
- When a token expires.
- When a login session started.

If two systems must determine which event happened first, compare instants. Do not compare unnormalized local time strings, since the same clock string can represent different instants across different timezones.

### 1.2. Local Date: A Date on the Local Calendar

A local date is a calendar date like `2026-12-10`, without time of day or timezone. Examples:

- Delivery date.
- Birthdate.
- Public holiday.
- Revenue recognition date in an accounting calendar.
- Working day at a branch.

A local date does not convert into UTC by itself. If a system stores a birthdate as a timestamp at 00:00 UTC and displays it in another timezone, users may see the previous or next day. A birthdate is normally a calendar date, not an instant.

### 1.3. Local Time: Time on a Local Clock

A local time is a time of day such as `09:30` or `17:00`, which does not identify an instant without a date and timezone. For instance, "the counter opens at 09:00" is a local time rule; determining the opening instant on a specific day requires both the date and the location's timezone.

Local time is commonly used for:

- Opening hours.
- Shift start times.
- Daily reminder times.
- Order cutoff times.
- Customer support hours.

### 1.4. Local Datetime: Local Date and Time

A local datetime combines date and time, such as `2026-12-10 09:30`. It still does not always identify a unique instant without a timezone and DST disambiguation rules.

In certain timezones, a local datetime may:
- Map to exactly one instant.
- Map to no instant because the clock skips over that interval.
- Map to two instants because the clock falls back and the hour repeats.

This is why local datetime should not be treated as a complete timestamp.

### 1.5. UTC Offset and Timezone

A UTC offset is the difference relative to UTC at a point in time, such as `+07:00` or `-05:00`. An offset tells how to convert a specific timestamp to UTC.

A timezone is a set of rules associated with a region, commonly identified by an IANA name like **Asia/Ho_Chi_Minh**, **Europe/Paris**, or **America/New_York**. A timezone may contain:

- Current offset.
- Historical offset changes.
- DST rules.
- Changes enacted by legislation.
- Future rules per the timezone database version.

A fixed offset cannot replace a timezone. For example, storing `-05:00` is insufficient to apply a region's DST rules when scheduling across different months.

### 1.6. Duration and Calendar Period

A duration is an elapsed span of time, typically measured in seconds or smaller units. For example, 90 minutes equals 5,400 seconds as an absolute duration.

A calendar period is a shift on the calendar, such as:
- Adding one calendar day.
- Adding one month.
- Advancing to the next business day.
- Moving to the end of the quarter.
- Same day in the next month.

"After 24 hours" and "tomorrow at the same local time" can yield different results across a DST transition. Never substitute one rule for the other.

### 1.7. Comparison Table

| Type | Example | Identifies an Instant? | Used For |
|---|---|---|---|
| Instant | `2026-12-10T02:30:00Z` | Yes | Events, expiry, global ordering |
| Local date | `2026-12-10` | No | Birthdates, holidays, accounting dates |
| Local time | `09:30` | No | Opening hours, reminder times |
| Local datetime | `2026-12-10 09:30` | Not necessarily | Appointments at a location |
| Offset | `+07:00` | Not by itself | Interpreting a specific timestamp |
| Timezone | `Asia/Ho_Chi_Minh` | Needs date/time to resolve instant | Regional rules |
| Duration | 90 minutes | Elapsed interval | Timeouts, SLAs, processing time |
| Calendar period | 1 month | Depends on calendar and policy | Billing cycles, terms |

## 2. Identifying the Authoritative Timezone

### 2.1. Timezones Can Come from Multiple Sources

A system may encounter timezones from:

- Tenant or organization configuration.
- Branch or delivery location address.
- User profile.
- Headers or parameters sent by the client.
- Server/container configuration.
- Data persisted alongside the event.
- Partner system policies.

Do not assume the server's timezone is the business timezone. Servers may run in UTC while users operate in local time. If a requirement states "end of day at the branch," the branch's timezone is generally more appropriate than the browser's or server's timezone.

### 2.2. Precedence of Timezone Sources

Requirements should specify the authoritative source. Examples:

- Delivery date follows the delivery address timezone.
- Financial reports follow the timezone configured for the legal entity.
- Token expiration follows UTC instants.
- Reminders follow the timezone selected in the user's profile.
- Technical logs store UTC instants and may render in the viewer's timezone.

If a request sends a timezone different from the stored timezone, specify whether the system:
- Rejects it.
- Ignores the client-supplied value.
- Uses it only for display.
- Allows changing the timezone based on permissions.
- Normalizes and stores it per policy.

This is a requirement to test, not an arbitrary choice left to the test author.

### 2.3. Timezone Names Instead of Fixed Offsets

When business logic depends on regional rules, store the timezone ID alongside calendar or appointment data. The offset at creation time can also be saved for auditing, but it must not replace the timezone ID if future schedules must be calculated.

For example, an appointment at "09:00 in New York on a future date" needs **America/New_York**. Storing only the offset from the booking date can cause the future appointment to drift away from 09:00 local time if DST or local law changes.

### 2.4. Timezone Database and Versioning

Runtimes typically rely on a timezone database (usually the IANA tz database) for offset conversions. Rules can change due to legislation. Two machines running different database versions may compute different future instants.

Tests should record:
- Runtime and version.
- Timezone database version if determinable.
- Timezone ID.
- Test date.
- Expected offset or instant per the test's reference data.

For far-future schedules, define the policy when the timezone database updates: recalculate according to the new rules, preserve the locked-in instant, or prompt the user to reconfirm.

### 2.5. Testing Invalid or Wrong Timezone Sources

Cases to consider:

- Missing required timezone.
- Non-existent timezone ID.
- Offset in an invalid format.
- Client sends a timezone conflicting with tenant policy.
- User changes timezone after creating a schedule.
- Location changes timezone due to an address update.
- Server runs in a different timezone while business results must stay unchanged.

Do not only test parsing errors; verify the system does not silently fall back to the server timezone.

## 3. Converting Between Instants and Local Time

### 3.1. Converting an Instant to a Local Datetime

To display an instant, the system needs a target timezone:

    localDateTime = convert(instant, timezone)

The same instant can produce different local datetimes across regions. Tests should fix an instant and verify results across multiple timezones if the product supports multi-region users.

### 3.2. Converting a Local Datetime to an Instant

The reverse direction is more complex:

    instant = resolve(localDateTime, timezone, disambiguationPolicy)

If the local datetime lies in a DST gap, no matching instant exists. If it lies in a DST overlap, two instants exist. The system needs an explicit policy:
- Reject.
- Shift to the next valid time.
- Pick the earlier or later offset.
- Ask the user to choose one of the two.
- Apply another published business rule.

Do not let library defaults decide for the requirement without testing.

### 3.3. Round-Trips Do Not Always Preserve Local Representation

Converting a local datetime to an instant and back to the timezone may:
- Preserve the local datetime when valid and unambiguous.
- Return a different local datetime if the policy shifts across a gap.
- Pick one of the two offsets during an overlap.
- Lose information about the original choice if the offset/fold indicator is not stored.

Therefore, round-trip tests must define which property must be preserved: instant, local date/time, offset, or DST choice.

### 3.4. Compare Instants, Not Strings

Two timestamp strings can represent the same instant with different offsets. If the contract requires the same point in time, parse and compare instants. If the contract requires preserving the input offset for audit purposes, compare the offset or representation as well.

Example:
- `2026-12-10T09:00:00+07:00`
- `2026-12-10T02:00:00Z`

These two strings represent the same instant, yet they are not the same representation.

## 4. Daylight Saving Time: Non-Existent and Repeated Hours

### 4.1. DST Gap: Clocks Spring Forward

When clocks jump ahead to start DST, an interval of local time may not exist. For example, clocks jump from 01:59:59 to 03:00:00; local time 02:30 never occurs that day.

If a user schedules 02:30 in this timezone, the system must apply its policy:
- Reject as an invalid time.
- Automatically push to 03:00.
- Shift while keeping minutes, e.g., to 03:30.
- Use a business-approved rule.

Each approach yields a different expected result. Tests must not guess the shift behavior.

### 4.2. DST Overlap: Clocks Fall Back

When clocks move back, an interval of local time occurs twice. For example, 01:30 can occur once before the offset change and once after the offset change.

Two distinct instants can display identically as 01:30. The system must define:
- Whether to choose the first or second occurrence.
- Which offset to use.
- What selection to persist for reproducibility.
- How to display it to users to avoid ambiguity.

If a user selects an appointment during a repeated hour, storing only local datetime and timezone may be insufficient; also store the offset/fold choice or the resolved instant.

### 4.3. Do Not Assume DST Always Shifts by One Hour

Some regions shift by an amount other than one hour; some regions do not observe DST; historical rules may differ from current ones. Do not hardcode "add one hour" in tests. Use the timezone database and transition dates of the target timezone.

### 4.4. DST Test Matrix

| Case | Input | What to Verify |
|---|---|---|
| Before gap | Local time immediately before jump | Correct offset and instant |
| Inside gap | Non-existent local time | Per policy: reject or resolve |
| After gap | Valid local time right after transition | Not erroneously shifted |
| Before overlap | Local time before fallback | Pre-transition offset |
| Inside overlap, 1st | Same local time, first offset | Selects first instant |
| Inside overlap, 2nd | Same local time, second offset | Selects second instant |
| After overlap | Local time after fallback | Post-transition offset |
| No DST | Timezone without offset changes | DST is not mistakenly applied |

### 4.5. Example Test for a Repeated Hour

Suppose a requirement asks users to explicitly select an offset when local time is repeated. A test can:

1. Pick a timezone with an overlap from a fixed timezone database.
2. Construct a local datetime inside the repeated interval.
3. Submit a request without an offset/fold choice.
4. Expect the system to report ambiguity and not auto-create the schedule.
5. Resubmit with the first offset choice.
6. Verify the corresponding instant is stored.
7. Submit with the second offset choice.
8. Verify a different instant is stored while local display looks identical.

Do not hardcode a city's DST example if that timezone is outside the product's supported domain. Use a fixture with controlled timezone names and transition dates.

## 5. Date Boundaries by Timezone

### 5.1. "Today" Depends on Timezone

An instant can fall on the 10th in one timezone and the 11th in another. Therefore, a condition like "orders created today" must state which timezone defines "today."

Example:
- Server runs in UTC.
- Branch operates in **Asia/Ho_Chi_Minh**.
- A request arrives near UTC midnight.
- The branch's business date may differ from the UTC date.

Tests must pin an instant and calculate the expected local date in the business timezone.

### 5.2. Defining the Span of One Day

For a local date D in timezone Z, the instant interval of the day is typically defined as:

    [startOfDay(D, Z), startOfDay(D + 1 day, Z))

This is a half-open interval: inclusive of the start instant and exclusive of the next day's start instant. Avoid always adding 24 hours to start, because a local day can be shorter or longer than 24 hours across DST transitions.

### 5.3. Avoid 23:59:59.999

Filtering "up to 23:59:59.999" depends on timestamp precision. Databases may store microseconds or nanoseconds, causing records at the very end of the day to be dropped.

Prefer:
- `timestamp >= start`
- `timestamp < nextStart`

This approach avoids guessing the system's finest precision and works cleanly across precisions.

### 5.4. Testing Day Boundaries

For interval `[start, nextStart)`, test:

- Immediately before `start`: excluded.
- Exactly `start`: included.
- Immediately after `start`: included.
- Immediately before `nextStart`: included.
- Exactly `nextStart`: excluded.
- Immediately after `nextStart`: excluded.

Use the actual precision of storage and APIs to construct boundary-adjacent values. If the system stores milliseconds, test at millisecond granularity; if microseconds, test microseconds.

### 5.5. Days with DST

Local days with a DST gap or overlap may not span 24 hours. Compute the day's start and next day's start using timezone rules. Do not compute `start + 24h` as a substitute for `startOfDay(D+1)`.

Tests should include both a shorter day and a longer day in a DST timezone, verifying:
- Day intervals have no gaps.
- Adjacent days do not overlap.
- Every instant belongs to exactly one day in the chosen timezone.
- Database queries return all records at both ends.

## 6. Week, Month, Quarter, and Year Boundaries

### 6.1. Start of Week

Not every system treats Monday as the first day of the week. Rules may depend on:
- ISO week standards.
- Locale.
- Country.
- Accounting calendars.
- Tenant configuration.

Tests must state the week start day and how days near year boundaries are handled.

### 6.2. Month End

Adding one month to the 29th, 30th, or 31st requires a policy. For example, adding one month to January 31 might:
- Clamp to the last day of February.
- Return an error because the day does not exist.
- Shift to a corresponding day per another rule.
- Keep end-of-month alignment if the input is the last day of the month.

Do not assume a library's date arithmetic defaults match the business policy.

### 6.3. Leap Years

Leap years affect February 29 and day-count calculations. Gregorian rules:
- Years divisible by 4 are generally leap years.
- Years divisible by 100 are not leap years.
- Years divisible by 400 are still leap years.

Tests should cover:
- Feb 28 in a common year.
- Mar 1 in a common year.
- Feb 28 in a leap year.
- Feb 29 in a leap year.
- Mar 1 in a leap year.
- Transitioning from a leap year to a common year.
- Anniversary rules for Feb 29 if the business domain defines them.

### 6.4. Year End and ISO Week-Year

Early January days can belong to the previous ISO week-year; late December days can belong to the next ISO week-year. If reports use ISO weeks, tests must verify both calendar year and week-based year rather than relying on week numbers alone.

### 6.5. Quarter and Fiscal Period Boundaries

Reporting periods may follow:
- Calendar quarters.
- Fiscal years starting in a different month.
- 4-4-5 periods.
- Custom accounting cycles.

Tests must use the actual configured calendar. Do not infer fiscal quarters from calendar months if policy differs.

### 6.6. Test Matrix for Calendar Boundaries

| Group | Representative Values | Expectation |
|---|---|---|
| 30-day month end | Last day and next day | Clean month rollover |
| 31-day month | 30th, 31st, and 1st of next month | No skipped or duplicated day |
| Common Feb | Feb 28 and Mar 1 | Common-year rule |
| Leap Feb | Feb 28, Feb 29, Mar 1 | Leap-year rule |
| Year end | Dec 31 and Jan 1 | Clean year rollover |
| Week start | Day before and week start day | Per week configuration |
| ISO week-year | Days near year boundary | Accurate week and year |
| Fiscal period | Day before, at, and after cutoff | Per fiscal calendar |

## 7. Duration Differs from Calendar Arithmetic

### 7.1. After 24 Hours vs. Next Day

Suppose an appointment is at 09:00 local time on the day before DST starts. These two rules differ:

- Adding a 24-hour duration to the instant.
- Adding one calendar day and keeping 09:00 local time.

If the offset changes in between, the two outcomes can differ by an hour. Requirements must use the exact concept intended.

### 7.2. Timeouts and Deadlines

Timeouts are typically durations or deadlines based on a monotonic clock. For example, a request is allowed to run for at most 3 seconds. Do not use a wall clock—which can jump due to NTP sync or system clock edits—to measure elapsed duration.

Distinguish:
- **Wall clock:** calendar point in time like `2026-12-10T02:00Z`.
- **Monotonic clock:** continuously increasing clock used to measure elapsed time, not representing date-time.
- **Calendar clock:** date/time by calendar and timezone.

Timeout tests should use a fake monotonic clock or a controllable scheduler.

### 7.3. Adding Days, Months, and Years

Calendar additions have specific rules:
- Adding one calendar day preserves local time if possible.
- Adding 24 hours preserves elapsed duration.
- Adding one month needs a policy for non-existent days.
- Adding one year needs a policy for Feb 29.
- Adding one business day needs holiday and weekend calendars.

Do not use a single `addSeconds` helper for every requirement containing the word "after."

### 7.4. Testing Duration vs. Calendar

| Requirement | Calculation Type | Verification Approach |
|---|---|---|
| Session expires after 30 minutes | Duration | `expiry instant = issued instant + duration` |
| Remind at 09:00 local time tomorrow | Calendar | Local date + 1, keep local time per policy |
| Invoice due in one month | Calendar period | End-of-month rule defined |
| API timeout after 2 seconds | Monotonic duration | Fake clock and deadline |
| Deliver on next business day | Business calendar | Skip weekends/holidays per calendar |

## 8. Business Calendars, Holidays, and Cutoffs

### 8.1. Business Days Are Not Just Monday Through Friday

Business calendars can depend on:
- Country or region.
- National public holidays.
- Regional holidays.
- Organizational holidays.
- One-off special holidays.
- Work shifts.
- Branch-specific calendars.
- Makeup working days.

Tests for "next business day" must know which calendar applies and which calendar version is active.

### 8.2. Local Time Cutoffs

For example, orders placed before 15:00 local time are processed the same day. Clarify:
- Does exactly 15:00 count?
- After 15:00, which day does it move to?
- How are non-working days handled?
- Is the timezone taken from the branch or the user?
- If DST changes the offset of 15:00, does the cutoff remain 15:00 local or a fixed instant?

### 8.3. Holidays and Calendar Versioning

Holiday calendars can be updated. If a due date is computed from the active calendar, updating a holiday calendar can change outcomes. Clarify:
- Calculated against the calendar at creation time or the current calendar?
- Are locked-in due dates recalculated?
- Is the calendar version persisted?
- Do newly added holidays apply retroactively?

### 8.4. Tests for Business Calendars

Create explicit calendar fixtures, for instance:
- Saturday and Sunday are non-working days.
- A public holiday on Monday.
- A makeup working day on Saturday.
- Cutoff at 15:00.
- A special closure day.

Test:
- Friday before cutoff.
- Friday at cutoff.
- Friday after cutoff.
- Saturday.
- Sunday.
- Public holiday.
- Makeup working day.
- Day immediately after a holiday.
- Calendar version change.

Do not rely on live holiday calendars present on the test machine; use controlled calendar fixtures.

## 9. Testing Appointments and Scheduled Jobs

### 9.1. One-Time Appointments

An appointment may store:
- Resolved instant.
- User-selected local date/time.
- Timezone ID.
- Offset or fold choice if needed.
- Policy when timezone rules change.

If the requirement only cares about the finalized instant, the instant may be the primary data. If the requirement states "09:00 branch local time" even when timezone rules change, preserve local intent and timezone.

### 9.2. Recurring Schedules

Recurring schedules like "every day at 09:00" must define:
- Under which timezone?
- Preserve local time or space runs exactly 24 hours apart?
- What happens when that hour falls in a DST gap?
- When that hour repeats, run once or twice?
- If the system experiences downtime, does it catch up?
- Are missed runs coalesced?
- Is there a catch-up limit?

Do not convert recurrence into an instant plus repeated duration if the requirement calls for a fixed local time.

### 9.3. Cron and Timezones

Cron expressions are often insufficient to describe full DST policies. Check whether the scheduler supports timezone IDs, gap/overlap handling, misfires, and catch-up. A cron running in the server's timezone can differ from a tenant's local schedule.

### 9.4. Scheduled Job Idempotency

Jobs can be triggered repeatedly due to retries, failovers, or multiple schedulers. Tests must verify:
- One logical occurrence has a stable identifier.
- Retrying the same occurrence creates no duplicate side effects.
- Two competing workers do not process the same occurrence beyond policy.
- Delayed jobs exhibit correct catch-up behavior.
- Occurrences on DST days are neither skipped nor duplicated unintentionally.

## 10. Clock Control and Test Determinism

### 10.1. Do Not Rely on Real Current Time

Tests calling `now()` directly are prone to flakiness:
- Running near midnight can change dates between setup and assertions.
- Tests running across month or year boundaries.
- DST differences across environments.
- Tests depending on machine timezone.
- Real time makes reproduction hard.

Inject a clock or time provider so tests control the current instant.

### 10.2. Fixed Clock

A fixed clock returns the same instant throughout a test. Use it when verifying:
- Expiration before, at, and after a boundary.
- Calculating the current date.
- Cutoffs.
- Generating audit timestamps.
- Determining reporting periods.

### 10.3. Mutable or Advancing Clock

A clock can advance step by step to test:
- Timeouts.
- Retry backoff.
- Polling.
- Scheduled tasks.
- Overall deadlines.
- Lease expiry.

Prefer a fake clock or deterministic scheduler instead of real-time sleeps.

### 10.4. Wall Clock and Monotonic Clock

A system may need both:
- Wall clock to record timestamps, display calendars, and apply timezones.
- Monotonic clock to measure durations, timeouts, and elapsed time.

Tests must verify the right clock type. If the wall clock is set backward, timeouts must not extend unexpectedly. If the host changes timezone, stored instants must not change.

### 10.5. Dependency Injection Example

~~~python
class SubscriptionService:
    def __init__(self, clock):
        self.clock = clock

    def is_expired(self, expires_at):
        return self.clock.now_instant() >= expires_at


def test_expiry_at_exact_boundary():
    clock = FixedClock("2026-12-10T02:00:00Z")
    service = SubscriptionService(clock)

    assert service.is_expired("2026-12-10T02:00:00Z") is True
~~~

Illustrative examples should use the actual `Instant` type of the project's language or library. Do not compare strings when the contract requires comparing instants.

## 11. Serialization, APIs, and Databases

### 11.1. Timestamp Formats

APIs may use RFC 3339/ISO 8601 or custom formats. Clarify:
- Is a timezone offset required?
- Is `Z` accepted?
- Maximum precision?
- Are fractional seconds allowed?
- Are response timestamps normalized to UTC?
- Is the input offset preserved?
- Are values without a timezone rejected or interpreted per policy?

Never allow parsers to fall back to the host machine's default timezone.

### 11.2. Local Dates Are Not UTC Timestamps

Fields like `birthDate`, `invoiceDate`, or `businessDate` should usually remain date-only types if their semantics are calendar dates. Serialization tests must verify no timezone conversion shifts the date.

### 11.3. Database Storage

Database engines offer different timestamp column types:
- Timestamp with timezone.
- Timestamp without timezone.
- Date-only.
- Time-only.
- Varying precisions.

Understand how the actual driver and database store and read values. Some types store normalized instants; others store local fields without preserving timezone IDs. Integration tests should verify round-trips against a real or compatible database.

### 11.4. Precision and Rounding

If the API accepts nanoseconds while the database stores microseconds, round-trips can lose precision. Requirements must specify:
- Truncate or round?
- Maximum precision.
- Are two timestamps differing below storage precision considered equal?
- At what precision are expected values compared?

Test values near precision boundaries to avoid false failures or hidden defects.

### 11.5. Query Intervals

Use half-open intervals `[start, end)` when allowed by the contract. Test:
- Records at exactly `start` are included.
- Records at exactly `end` are excluded.
- No records are lost at the finest precision.
- Two adjacent intervals neither overlap nor leave a gap.
- Timezone conversion does not alter the expected result set.

## 12. Key Time Test Case Categories

### 12.1. Instant Boundaries

- One tick before expiry.
- Right at expiry.
- One tick after expiry.
- Right at interval start.
- Immediately before end.
- Right at end.
- Clock adjusted forward or backward if the system must handle it.

### 12.2. Local Calendar Boundaries

- `00:00:00` local time.
- Immediately before midnight.
- Last day of month.
- First day of month.
- Feb 28, Feb 29, and Mar 1.
- Dec 31 and Jan 1.
- Start/end of week per configuration.
- Holidays and makeup working days.

### 12.3. Timezone Boundaries

- UTC.
- Positive and negative offsets.
- Timezone without DST.
- Timezone with DST.
- DST transition day.
- Invalid timezone ID.
- Timezone changing via tenant configuration.
- Same instant across two different timezones.

### 12.4. Recurring Schedule Boundaries

- First execution.
- On-time execution.
- Delayed execution.
- Occurrence inside a DST gap.
- Occurrence inside a DST overlap.
- Re-run job.
- Two workers picking up the same occurrence.
- Scheduler restart after missing a run.

## 13. Practical Example: Daily Revenue Report in Local Time

Suppose a requirement specifies that each branch's daily report must include transactions occurring during the calendar day in the branch's timezone. The database stores transaction timestamps as UTC instants.

### 13.1. Defining Conditions

| Field | Content |
|---|---|
| Requirement ID | REP-DAY-01 |
| Condition ID | REP-TZ-01 |
| Trigger | Generate report for a local date |
| Input | Local date D and branch timezone Z |
| Precondition | Z is the timezone configured for the branch |
| Expected range | `startOfDay(D,Z)` to `startOfDay(D+1,Z)`, end exclusive |
| Data source | Transaction UTC instant |
| Expected result | Sum of transactions within the interval |
| Forbidden behavior | Do not group by UTC date or server timezone |

### 13.2. Boundary Tests

Create transactions at:
- One instant immediately before `start`.
- Exactly `start`.
- One tick after `start`.
- One tick before `end`.
- Exactly `end`.
- One tick after `end`.

Expectations:
- `start` is included.
- `end` is excluded.
- Transactions outside the interval are not summed.
- No transaction is double-counted across two consecutive days.

### 13.3. Testing a DST Day

For a timezone with DST, select a transition day:
- Compute day start in the timezone.
- Compute next day start in the timezone.
- Do not add a fixed 24 hours.
- Verify every instant in the interval maps to the right local date.
- Verify adjacent days do not overlap.

### 13.4. Testing Wrong Timezone Source

Send a request with a timezone differing from the branch configuration. Per policy, the system must:
- Ignore the client timezone and use the branch timezone; or
- Reject if clients are not permitted to specify it; or
- Use the client timezone only for display, not for aggregation.

The expected result must come from the requirement. Tests must not pick one of these behaviors arbitrarily.

## 14. Practical Example: One-Month Term and Month Ends

Suppose a requirement says "the payment due date is the same calendar day of the next month; if that day does not exist, use the last day of that month."

### 14.1. Stating the Rule

- Input: local date and invoice timezone.
- Transformation: add one calendar month.
- If target day exists: keep day number.
- If it does not exist: clamp to the last day of the month.
- Preserve local time if the deadline includes time of day.
- Resolve timezone per gap/overlap policy if the deadline falls in an anomalous DST period.

### 14.2. Test Cases

| Input date | Expected date | Reason |
|---|---|---|
| `2026-01-15` | `2026-02-15` | Target day exists |
| `2026-01-31` | `2026-02-28` | Clamp to month end |
| `2024-01-31` | `2024-02-29` | Leap year |
| `2026-03-31` | `2026-04-30` | Target month has 30 days |
| `2026-12-31` | `2027-01-31` | Year rollover |

These outcomes are valid only for the example's assumed policy. If the requirement states "30 days" or "one accounting month," expected results differ.

### 14.3. Preventing Drift Across Multiple Cycles

If each renewal uses the previous month's clamped date as its base, the schedule can drift: Jan 31 becomes Feb 28, then Mar 28. If the requirement wants to preserve the original 31st whenever possible, store an anchor day or an end-of-month rule. Test multi-cycle sequences, not just a single month addition.

## 15. Practical Example: Daily Reminder at 09:00

Suppose a user creates a reminder "every day at 09:00 in timezone Asia/Ho_Chi_Minh."

### 15.1. Conditions to Clarify

- Is 09:00 local time or spaced 24 hours apart?
- Does the timezone change when the user travels?
- If the user changes their profile timezone, do existing schedules change?
- If a DST gap occurs in another timezone, does the reminder shift or skip?
- On overlap, send once or twice?
- On scheduler downtime, is there catch-up?
- How are occurrences identified and deduplicated?

### 15.2. Recurrence Tests

- Two normal days: one occurrence each day at 09:00 local time.
- Across a DST day: local time remains 09:00 if policy preserves local time.
- Scheduler restart: does not create duplicate occurrences.
- Delayed execution: catches up per policy.
- User changes timezone: schedule behaves per published policy.
- Two concurrent workers: one logical occurrence creates side effects within defined limits.

### 15.3. Expected Results Should Record Both Local Time and Instant

For each occurrence, record:
- Occurrence ID.
- Expected local date/time.
- Timezone ID.
- Resolved instant.
- Offset used.
- Calendar/timezone database version if needed for auditing.

This helps investigate cases where users see reminders fire at the wrong time.

## 16. Time Test Design Templates

### 16.1. Temporal Requirement Record

| Field | Content |
|---|---|
| Requirement ID | TIME-001 |
| Condition ID | TIME-001-A |
| Temporal type | Instant / LocalDate / LocalTime / LocalDateTime / Duration / Calendar |
| Timezone source | Tenant / Location / User / Fixed UTC |
| Timezone ID | IANA zone or UTC |
| DST policy | Gap / Overlap resolution |
| Calendar policy | Week start, holiday, fiscal calendar |
| Precision | Second / Millisecond / Microsecond |
| Trigger | Action or event |
| Expected behavior | Verifiable outcome |
| Source/version | Requirement and timezone/calendar data |

### 16.2. Temporal Test Case

| Field | Content |
|---|---|
| Test ID | TC-TIME-001 |
| Requirement ID | TIME-001 |
| Input instant | Fixed instant value |
| Local representation | Local date/time |
| Timezone | Timezone ID |
| Preconditions | DST, calendar, and config |
| Transformation | Convert / Add duration / Add period |
| Expected instant/date | Expected result |
| Boundary relation | Before / At / After |
| Clock | Fixed / Mutable / Monotonic |
| Expected side effects | Event, schedule, or state |
| Evidence | Stored value, response, trace |

### 16.3. DST Case Template

| Field | Content |
|---|---|
| DST Case ID | DST-001 |
| Timezone | IANA zone |
| Transition date | Transition date in fixture |
| Local datetime | Value under test |
| Classification | Normal / Gap / Overlap |
| Resolution policy | Reject / Shift / Earlier / Later / Explicit choice |
| Expected instant | Resolved instant |
| Expected display | Local representation |
| Database value | Stored value |
| Timezone data version | Data version |

### 16.4. Calendar Boundary Template

| Field | Content |
|---|---|
| Calendar Case ID | CAL-001 |
| Calendar | Gregorian / Business / Fiscal / Custom |
| Input date | Source date |
| Operation | Add day/month/year / Next business day |
| Rule | Clamp / Reject / Preserve end-of-month |
| Holiday set | Holiday calendar version |
| Expected date | Target date |
| Expected instant range | If time and timezone apply |
| Evidence | Output and persisted state |

### 16.5. Time Discrepancy Analysis Template

| Field | Content |
|---|---|
| Failure ID | TIME-FAIL-001 |
| Requirement | TIME-001 |
| Input | Instant/local datetime |
| Timezone source | Actual configuration |
| Expected | Date/time or instant |
| Actual | Date/time or instant |
| Runtime timezone | Environment zone |
| Timezone database version | Version |
| Clock source | Wall/monotonic/fake |
| Suspected cause | Conversion / DST / Calendar / Precision |
| Evidence | Logs, request, DB row |
| Decision | Product defect / Config issue / Requirement gap |

## 17. Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Treating local datetime as an instant | Ambiguity under DST and timezones | Store timezone and resolution policy |
| Using fixed offsets instead of timezones | Time shifts when local rules change | Use timezone IDs when calendar rules apply |
| Using server timezone for business dates | Reports shift by a day | Use the authoritative timezone |
| Adding 24 hours for the next day | Wrong on DST transition days | Compute next day's start in the timezone |
| Using `23:59:59.999` as end of day | Drops high-precision records | Use half-open intervals |
| Assuming DST always shifts by 1 hour | Fails for regions with other rules | Rely on timezone database |
| Not handling gaps/overlaps | Schedules rejected or run at wrong hour | Define explicit policy |
| Calling `now()` directly in tests | Flaky tests near boundaries | Inject fixed/mutable clock |
| Using wall clock to measure timeouts | Sensitive to sync or clock adjustments | Use monotonic clock |
| Treating 30 days as a month | Wrong terms and billing | Distinguish duration from calendar period |
| Adding months without month-end policy | Due dates drift | Specify clamp/reject/anchor |
| Ignoring holiday calendars | Wrong business-day calculations | Use versioned calendar fixtures |
| Testing only timestamp serialization | Misses local-date semantics | Test both type and meaning |
| Not recording timezone database version | Future schedules hard to reproduce | Record runtime and timezone data |
| Testing only an ordinary day | Misses gaps, overlaps, and leap days | Add calendar boundary cases |

## 18. Test Design Process for Time

1. **Read requirements:** find phrases like today, tomorrow, end of day, after N hours, next month, business day, and local time.
2. **Classify temporal types:** instant, local date, local time, local datetime, duration, or calendar period.
3. **Identify timezone authority:** UTC, tenant, location, user, or another approved timezone.
4. **Define DST policy:** how non-existent or repeated local times are handled.
5. **Define calendar:** Gregorian, week, holiday, fiscal calendar, or custom calendar.
6. **Define precision:** seconds, milliseconds, microseconds, or other units.
7. **Define arithmetic:** elapsed duration or calendar arithmetic.
8. **Define boundaries:** before, at, and after a point in time/day/cycle.
9. **Pin the clock:** use appropriate fixed, mutable, or monotonic fakes.
10. **Pin timezone/calendar data:** record versions or fixtures.
11. **Select test scope:** unit for logic, integration for storage/scheduler/query, contract for API/event temporal semantics.
12. **Design expected results:** record both local representation and instant where needed.
13. **Verify round-trips:** request, serialization, database, and response.
14. **Analyze failures:** separate logic defects, timezone sources, timezone data, precision, and environment issues.
15. **Trace and maintain:** link tests to requirements, policies, and calendar data versions.

## 19. Pre-Handoff Checklist

- [ ] Requirements are classified into instant, local date/time, duration, or calendar period.
- [ ] Authoritative timezone source is identified.
- [ ] Timezone IDs are used whenever regional rules are needed.
- [ ] Server timezone is not used in place of business timezone.
- [ ] Offsets and timezones are not confused.
- [ ] DST gaps have an expected policy.
- [ ] DST overlaps have an expected policy.
- [ ] DST transitions are not assumed to always equal one hour.
- [ ] Local dates map to accurate instant intervals.
- [ ] Query intervals use inclusive start and exclusive end where appropriate.
- [ ] Before, at, and after boundaries are tested.
- [ ] Feb 29 and month ends are covered.
- [ ] Week start, weekend, and fiscal calendar rules are explicit.
- [ ] Durations are distinguished from calendar arithmetic.
- [ ] Timeouts use monotonic clocks where appropriate.
- [ ] Tests do not depend on `now()` or host timezone.
- [ ] Fixed/mutable clocks are injected and controlled.
- [ ] Serialization and database precision are tested.
- [ ] Recurring schedules define policies for gaps, overlaps, misfires, and duplicates.
- [ ] Timezone database/calendar versions are recorded when needed for reproducibility.
- [ ] Expected results trace back to requirements and policies.
- [ ] Failure evidence is sufficient to distinguish product defects, configuration issues, and environment data.

## Conclusion

Reliable time testing starts by clarifying whether the system is processing an instant, a local date/time, a duration, or a calendar calculation. Timezones must come from an authoritative source; fixed offsets cannot substitute for timezones when DST and historical rules apply. DST gaps, overlaps, days not equal to 24 hours, month ends, leap years, and holidays all require expected behaviors confirmed against requirements.

Use half-open intervals for date boundaries where appropriate, inject clocks for test reproducibility, and distinguish wall clocks from monotonic clocks. Verify data across APIs, adapters, and databases at the right scope; record timezone/calendar versions when outcomes depend on calendar data. Every test should document its temporal type, timezone, policy, precision, boundary, and requirement source so results remain traceable and maintainable.
