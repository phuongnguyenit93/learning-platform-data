# Validating Dates, Times, Time Zones, and Calendar Validity

## Learning Objectives

After completing this lesson, you can:

1. Distinguish **syntactically valid**, **calendar-valid**, **time-zone-valid**, and **business-calendar-valid** date/time values.
2. Explain how **UTC, UTC offsets, IANA time zones, and local times** are used and where differences arise when storing or displaying timestamps.
3. Detect **nonexistent dates, leap years, out-of-range times, and DST skipped (gap) or repeated (overlap) hours**.
4. Design rules across the six data quality dimensions, separating **validity** from **completeness, accuracy, consistency, and timeliness**.
5. Validate raw date/time strings in **PostgreSQL** and strictly verify zoned timestamps in **Java 17**.
6. Apply **business calendars, holidays, effective dates, cutoffs, and SLAs**, while reporting metrics, root causes, and remediation for failing records.

## 1. "Well-Formatted" Dates and Times Can Still Be Wrong

In **DATA_QUALITY**, format checks are only one piece of **validity**. When profiling data or gating pipelines with SQL/Java, evaluate whether data is **complete, valid, accurate, consistent, unique, and timely** for its intended use.

Consider four values:

~~~text
2026-02-29T10:30:00+07:00
2024-02-29T10:30:00+07:00
2026-03-08T02:30:00-05:00   [America/New_York]
2026-12-09T10:30:00+08:00   [Asia/Ho_Chi_Minh]
~~~

All look like ISO timestamps with offsets, yet:

- **2026-02-29** does not exist because 2026 is not a leap year.
- **2024-02-29** is a valid date.
- **2026-03-08 at 02:30 in New York** is a **nonexistent local time** because clocks spring forward from 01:59:59 to 03:00:00 on that date; merely writing `-05:00` does not make that local time valid in New York's time zone.
- **2026-12-09 at 10:30 in Ho Chi Minh City** carries offset `+08:00` in the last example, which disagrees with `Asia/Ho_Chi_Minh` at that time (UTC+07:00).

A simple regex only confirms **string shape**, not calendar validity, time-zone transitions, or business policies.

### 1.1. Four Required Validation Layers

| Layer | Question | Failing Example | Source of Rule |
|---|---|---|---|
| **Syntactic / Type** | Does the string match the contract with year–month–day–time–offset? | `2026/12/09 10:30` when ISO 8601 with offset is required | Data contract, parser |
| **Calendar and Range** | Is the date real, and are hours–minutes–seconds in allowed bounds? | `2026-02-29`, `25:00:00`, month 13 | Gregorian calendar and field policy |
| **Zoned Time** | Does the local time exist in that zone, and does the offset match? | DST gap hour, `+08:00` paired with Ho Chi Minh City in 2026 | IANA/tzdb time-zone database |
| **Business Calendar** | Does the time fall within the period, working day, operating hours, or effective window? | Transaction posted on a holiday when prohibited by contract | Versioned business calendar |

**Any "PASS" verdict must state which layer passed.** A completely real timestamp can still be prohibited by a business contract; a valid Gregorian date-time still cannot identify an **absolute instant** without a time zone or offset.

## 2. Temporal Types That Must Be Distinguished

| Concept | Meaning | Example | When to Use |
|---|---|---|---|
| **Local date** | Calendar date without time or time zone | `2026-12-09` | Birth dates, regional holidays |
| **Local date-time** | Wall-clock date and time, insufficient alone to identify an instant | `2026-12-09 10:30:00` | Branch appointment wall-clock time |
| **UTC offset** | Clock difference from UTC at an instant | `+07:00`, `-05:00` | Converting local date-time to instant when offset is trustworthy |
| **IANA time zone** | Rule set of historical and ongoing offsets | `Asia/Ho_Chi_Minh`, `America/New_York` | Local schedules/appointments, DST handling |
| **Instant** | Unique point on the timeline | `2026-12-09T03:30:00Z` | Events, reconciliation, latency |
| **Business date** | Accounting/cutoff business day, not necessarily UTC date | `2026-12-09` | Settlement, end-of-day reconciliation |
| **Calendar version** | Version of holidays/opening hours per region or business unit | `VN-SETTLEMENT-v3` | Reproducing validity verdicts at a historical point |

Example:

~~~text
2026-12-09 10:30:00 +07:00
           = 2026-12-09 03:30:00 UTC
2026-12-09 03:30:00 UTC
           = 2026-12-08 22:30:00 -05:00
~~~

All three represent **the exact same instant**, yet their local dates differ. When aggregating by day, explicitly declare whether **UTC date, source local date, or business date** is used.

### 2.1. An Offset Is Not a Time Zone

Offset `-05:00` does not identify a location or DST rules. New York uses different offsets in winter and summer, and many regions share `-05:00` under different rules. Storing only `-05:00` lets an application derive an instant, yet **cannot reliably project future local schedules**.

An IANA zone like `America/New_York` carries historical and updated rules. For future appointments, store **local date-time + zone ID** along with a policy for rule updates; if a user confirmed a specific offset, also store the offset/instant and rule version for traceability.

### 2.2. What Do PostgreSQL and Java Store?

- PostgreSQL `DATE` stores a date; `TIME` stores clock time; `TIMESTAMP WITHOUT TIME ZONE` is a **local date-time**; `TIMESTAMPTZ` represents an **instant** and renders in the session's time zone.
- **`TIMESTAMPTZ` does not retain the original time-zone name** such as `Asia/Ho_Chi_Minh`. To trace the user-supplied zone, store it in a separate column.
- Java `LocalDate`, `LocalDateTime`, `Instant`, `OffsetDateTime`, and `ZonedDateTime` model distinct concepts. Prefer `java.time` types rather than strings or `java.util.Date`.
- Both PostgreSQL and Java rely on updatable time-zone rules. For long-term reconciliation, track the **tzdb version** and data-restatement policy.

**Never treat the server's default time zone as the business time zone.** A job on a UTC host and another in Asia will assign different days if code omits an explicit time zone.

## 3. Gregorian Calendar and Leap-Year Checks

### 3.1. Valid Calendar Dates

Under the Gregorian calendar (used for this lesson's examples):

- Months 1, 3, 5, 7, 8, 10, 12 have **31 days**.
- Months 4, 6, 9, 11 have **30 days**.
- Month 2 has **28 days**, or **29 days** in a leap year.

Leap-year rule:

\[
\operatorname{leap}(y)
= (y \bmod 400 = 0)
\lor ((y \bmod 4 = 0)\land(y \bmod 100 \ne 0)).
\]

Therefore:

| Year | Note | Feb 29 |
|---|---|---|
| 2024 | Divisible by 4, not by 100 | Valid |
| 2026 | Not divisible by 4 | Invalid |
| 1900 | Divisible by 100, not by 400 | Invalid |
| 2000 | Divisible by 400 | Valid |

A regex like `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` **cannot** catch `2026-02-29` or `2026-04-31`. A parser must validate real calendar rules or equivalent logic.

### 3.2. Year Bounds and Calendar Systems

Whether `0000-01-01` is valid depends on **the calendar system, data type, and input contract**. Specify bounds explicitly, e.g., `0001-01-01` through `9999-12-31` for sources supporting four-digit positive years. Java and databases support wider year ranges, yet software storage limits must not be confused with business acceptance.

Legacy historical records, birth dates, legal effective dates, or non-Gregorian calendars require dedicated policies. Japanese calendars, lunar calendars, or 4-4-5 fiscal calendars **cannot be validated with standard Gregorian month/weekday rules alone**.

### 3.3. Validating Hours, Minutes, Seconds, and Sub-Second Resolution

| Component | Typical Contract Bounds `HH:mm:ss` | Notes |
|---|---|---|
| Hour | 00–23 | A few standards allow `24:00` with special semantics; reject unless allowed by contract |
| Minute | 00–59 | `12:60` is invalid |
| Second | 00–59 | Leap seconds `23:59:60` vary by policy and system support |
| Fractional seconds | Per contract precision | Nanoseconds, microseconds, or milliseconds; avoid silent truncation that shifts instants |

In this lesson, the illustrative contract accepts seconds **00–59**, rejects `24:00`, and **rejects `:60` leap seconds in input strings**. When integrating sources that emit leap seconds or smeared clocks, define formal conversion conventions rather than letting them pass or silently altering them.

### 3.4. Business-Invalid Values Despite Valid Calendar Dates

- `1900-01-01` may be a legacy placeholder for "missing date of birth."
- Delivery date earlier than order date may violate a business constraint.
- Contract effective dates can validly lie in the future—**there is no universal rule forbidding future dates**.
- Very old timestamps still parse cleanly yet may predate system launch.

Separate **calendar_validity** (does the date exist?) from **business_validity** (does the contract permit it?) to avoid mislabeling errors.

## 4. DST: Nonexistent and Ambiguous Local Times

**Daylight Saving Time (DST)** shifts clocks in certain regions, creating two critical validity cases.

### 4.1. Skipped Hour (*Gap*)

In **`America/New_York`**, on **2026-03-08**, clocks jump from 01:59:59 to 03:00:00. Hence:

~~~text
2026-03-08 01:30:00 America/New_York  -> exists
2026-03-08 02:30:00 America/New_York  -> DOES NOT EXIST
2026-03-08 03:30:00 America/New_York  -> exists
~~~

**Never silently shift 02:30 to 03:30** to "rescue" an appointment without a business policy and audit trail. Some APIs auto-adjust local times inside a DST gap; strict quality gates must detect and flag them explicitly.

### 4.2. Repeated Hour (*Overlap*)

On **2026-11-01** in New York, clocks fall back from 02:00 to 01:00. Local clock time **01:30** occurs **twice**:

~~~text
2026-11-01T01:30:00-04:00 [America/New_York]
2026-11-01T01:30:00-05:00 [America/New_York]
~~~

These are two **distinct instants one hour apart** despite sharing the same local date-time.

If data contains only:

~~~text
2026-11-01 01:30:00  America/New_York
~~~

there is **insufficient information** to tell whether it is the first or second 01:30. The system can emit `UNKNOWN_AMBIGUOUS`, require an explicit offset, or apply an approved disambiguation policy recorded in metadata. Never treat such local time as a single instant by assumption.

### 4.3. Do Not Apply DST Arbitrarily to Vietnam

`Asia/Ho_Chi_Minh` uses UTC+07:00 across the modern span of these examples; do not apply New York's DST transitions to Ho Chi Minh City timestamps. Equally, never assume **every place in the world has a fixed offset**, or hardcode a static offset per country across all historical dates.

### 4.4. Cross-Checking Local Date-Time, Zone ID, and Offset

If an input supplies all three:

~~~text
local time : 2026-12-09T10:00:00
zone       : Asia/Ho_Chi_Minh
offset     : +08:00
~~~

an offset-only parser can compute `2026-12-09T02:00:00Z`, yet the record is **inconsistent with the declared zone**. Validation must fetch valid offsets for **that zone at that local date-time** and verify whether the input offset belongs to them:

- **0 valid offsets:** nonexistent time (gap), `FAIL`.
- **1 valid offset:** input offset must match, otherwise `FAIL`.
- **2 valid offsets:** repeated hour (overlap); if input supplies one valid offset, the instant is resolved while noting the overlap.
- **Missing offset** during an overlap: `UNKNOWN`, or apply an approved resolution policy.

Java's `ZoneRules.getValidOffsets(LocalDateTime)` provides this directly.

## 5. Temporal Data Contract and Outcome Classification

A data product contract should specify:

~~~text
field: payment_event_at
source: payment_gateway
type: timestamp with explicit offset
accepted_text_format: yyyy-MM-dd'T'HH:mm:ss[.fraction]+/-HH:mm or Z
zone_id_field: source_zone
approved_zones: registry of IANA zone IDs
calendar_system: proleptic Gregorian for supported range
allowed_years: 2000..2100 (business policy example)
offset_zone_match: required
dst_gap_policy: reject and quarantine
dst_overlap_policy: accept only if offset disambiguates
missing_time_policy: UNKNOWN for validity, FAIL for required completeness
clock_skew_tolerance: 2 minutes (example; not a universal rule)
business_date_basis: event_at localized to source_zone
owner: Payment Data Owner
rule_version: DQ-TIME-01-v1
~~~

This is an **illustrative data contract**, not an additional configuration to be added to lesson YAML metadata.

### 5.1. Four Evaluation States

| Status | Meaning | Example |
|---|---|---|
| **PASS** | Sufficient evidence and satisfies condition | Feb 29, 2024 with valid offset |
| **FAIL** | Evidence of violation | Feb 29, 2026; offset mismatches zone; DST gap hour |
| **UNKNOWN** | Insufficient data to evaluate | Missing timestamp, missing required zone, missing reference calendar |
| **NOT_APPLICABLE** | Rule does not apply under verified conditions | Counter closing hours do not apply to 24/7 API events |

If a required timestamp is `NULL`, **completeness** may be FAIL while **validity** is UNKNOWN. Never replace NULL with `1970-01-01`, `1900-01-01`, `0000-00-00`, or `Instant.EPOCH` just to keep a parser from failing.

### 5.2. Every Rule Needs Actionable Reason Codes

Example:

| Code | Category | Remediation Direction |
|---|---|---|
| `MISSING_EVENT_TIME` | Missing input | Reconcile source, request backfill |
| `INVALID_DATE_FORMAT` | Syntax error | Check contract and parser |
| `INVALID_CALENDAR_DATE` | Nonexistent date | Inspect mapping and raw source |
| `TIME_OUT_OF_RANGE` | Hour/minute/second out of bounds | Check units/conversion libraries |
| `INVALID_ZONE_ID` | Disallowed time zone | Normalize from approved registry |
| `NONEXISTENT_LOCAL_TIME` | DST gap | Quarantine or fix from evidence |
| `AMBIGUOUS_LOCAL_TIME` | Unresolved DST overlap | Request offset/instant |
| `OFFSET_ZONE_MISMATCH` | Offset invalid for zone | Check source and tzdb rules |
| `OUTSIDE_BUSINESS_CALENDAR` | Violates business calendar | Check branch calendar/exceptions |
| `CLOCK_ORDER_INVALID` | Timestamp order violates allowed bounds | Investigate clock skew or mapping |
| `REFERENCE_CALENDAR_MISSING` | No trusted calendar available | UNKNOWN; do not default to working day |

Reason codes let profiling detect anomaly patterns, quantify impact, assign owners, and replay affected events. One record may contain **multiple error types**, so when counting **distinct failing records**, count by logical key rather than summing per-rule errors.

## 6. Data Profiling for Temporal Fields

Before enabling blocking gates, collect statistics on:

- Rates of NULL, empty strings, and placeholders (`0000-00-00`, `N/A`, `1900-01-01`) per source system.
- Actual formats observed: ISO 8601 with offset, local-time strings without offset, epoch numbers, `dd/MM/yyyy` vs. `MM/dd/yyyy`.
- Parse success rate, calendar errors, offset-zone mismatches, DST gaps/overlaps.
- Year/month/day distributions, counts near year boundaries, month ends, Feb 29, and DST transitions.
- Lag of `event_at` vs. `ingested_at` and `published_at`, per source and time zone.
- Out-of-business-bounds timestamps, especially suspicious default timestamps.
- Records marked UNKNOWN due to missing zone, missing reference calendar, or missing source timestamp.

An `America/New_York` cohort may spike in errors around March and November while `Asia/Ho_Chi_Minh` shows no DST errors in the example years. Segment by **source × zone × day** before blaming the entire pipeline.

### 6.1. Be Careful with Epoch Numbers

~~~text
1730000000       -> usually Unix seconds
1730000000000    -> usually Unix milliseconds
~~~

The two differ by 1,000×, yet **never guess the unit from digit count alone** if the source contract is unclear. Confusing seconds with milliseconds shifts dates by millennia or causes overflow. Define `epoch_unit` per source, check post-conversion year bounds, and store both the confirmed unit and raw value.

In PostgreSQL, `to_timestamp(numeric)` takes **Unix seconds**, not milliseconds. To process millisecond values per contract, divide by **1000.0** first:

~~~sql
SELECT
    to_timestamp(1730000000) AS from_seconds,
    to_timestamp(1730000000000 / 1000.0) AS from_milliseconds;
~~~

Both expressions yield the same instant in this example. They cannot resolve unit ambiguity if a source mixes both units without metadata.

## 7. PostgreSQL: Checking Syntax and Calendar Before Casting

### 7.1. Why Not Cast Every String Immediately?

A statement like:

~~~sql
SELECT raw_event_time::timestamp
FROM staging_event_times;
~~~

can **fail the entire query** upon hitting a nonexistent date. Moreover, a lenient parser accepting a string does not prove the string conforms to the **exact ISO standard** mandated by the contract. Classify bad values in the raw stage and cast only after prerequisites pass.

The example below uses standard PostgreSQL patterns without relying on version-specific safe-cast features. It demonstrates **shape regex + year/month/day/time bounds** before building a local timestamp.

### 7.2. Validating Local Date-Time via Numeric Components

Assume the example contract is `YYYY-MM-DD HH:MM:SS`, years `0001..9999`, seconds `00..59`, no offset. The inline `VALUES` table is read directly; in a real pipeline, substitute the staging table.

~~~sql
WITH raw(event_id, local_text, zone_id) AS (
    VALUES
      ('E01', '2024-02-29 09:15:00', 'Asia/Ho_Chi_Minh'),
      ('E02', '2026-02-29 09:15:00', 'Asia/Ho_Chi_Minh'),
      ('E03', '2026-13-09 10:00:00', 'Asia/Ho_Chi_Minh'),
      ('E04', '2026-12-09 25:00:00', 'Asia/Ho_Chi_Minh'),
      ('E05', '2026/12/09 10:00:00', 'Asia/Ho_Chi_Minh'),
      ('E06', NULL,                  'Asia/Ho_Chi_Minh'),
      ('E07', '2026-03-08 02:30:00', 'America/New_York'),
      ('E08', '2026-11-01 01:30:00', 'America/New_York')
),
shape AS (
    SELECT *,
           COALESCE(
               local_text ~
                 '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$',
               FALSE
           ) AS shape_ok
    FROM raw
),
parts AS (
    SELECT *,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 1, 4)::int END AS yr,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 6, 2)::int END AS mon,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 9, 2)::int END AS dy,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 12, 2)::int END AS hr,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 15, 2)::int END AS mi,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 18, 2)::int END AS sec
    FROM shape
),
bounds AS (
    SELECT *,
           CASE
             WHEN mon IN (1,3,5,7,8,10,12) THEN 31
             WHEN mon IN (4,6,9,11) THEN 30
             WHEN mon = 2
               THEN CASE
                 WHEN MOD(yr,400) = 0
                   OR (MOD(yr,4) = 0 AND MOD(yr,100) <> 0)
                 THEN 29 ELSE 28 END
             ELSE 0
           END AS max_day
    FROM parts
),
validated AS (
    SELECT *,
           CASE
              WHEN local_text IS NULL OR BTRIM(local_text) = ''
                THEN 'UNKNOWN_MISSING'
              WHEN NOT shape_ok THEN 'FAIL_FORMAT'
              WHEN yr NOT BETWEEN 1 AND 9999
                OR mon NOT BETWEEN 1 AND 12
                OR dy NOT BETWEEN 1 AND max_day
                OR hr NOT BETWEEN 0 AND 23
                OR mi NOT BETWEEN 0 AND 59
                OR sec NOT BETWEEN 0 AND 59
                THEN 'FAIL_CALENDAR_OR_TIME_RANGE'
              ELSE 'PASS_CALENDAR'
           END AS calendar_status
    FROM bounds
)
SELECT
    event_id, zone_id, local_text, calendar_status,
    CASE WHEN calendar_status = 'PASS_CALENDAR'
      THEN make_timestamp(yr, mon, dy, hr, mi, sec)
    END AS local_timestamp
FROM validated
ORDER BY event_id;
~~~

Expected output:

| ID | Calendar Check Result | Notes |
|---|---|---|
| E01 | PASS_CALENDAR | 2024-02-29 exists |
| E02 | FAIL_CALENDAR_OR_TIME_RANGE | 2026-02-29 does not exist |
| E03 | FAIL_CALENDAR_OR_TIME_RANGE | Month 13 |
| E04 | FAIL_CALENDAR_OR_TIME_RANGE | Hour 25 |
| E05 | FAIL_FORMAT | Delimiters violate contract |
| E06 | UNKNOWN_MISSING | NULL; check completeness separately |
| E07 | PASS_CALENDAR | **DST not yet checked**: 02:30 may not exist in New York |
| E08 | PASS_CALENDAR | **DST not yet checked**: 01:30 is ambiguous in New York |

**This is only the calendar and clock layer**, not time-zone validation. Never promote `PASS_CALENDAR` into `PASS_ALL_RULES`. Call `make_timestamp` only after validating bounds to avoid cast errors; at scale, route failing rows into an error table with reason codes.

### 7.3. Converting Local Time and Re-Checking the Zone

PostgreSQL provides the `AT TIME ZONE` operator:

~~~sql
SELECT
    TIMESTAMP '2026-12-09 10:30:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS event_instant,
    (
       TIMESTAMPTZ '2026-12-09 03:30:00+00'
         AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS local_in_vietnam;
~~~

- `timestamp WITHOUT time zone AT TIME ZONE zone` interprets a local timestamp in `zone` to produce a `timestamptz` (instant).
- `timestamptz AT TIME ZONE zone` converts an instant into a local timestamp in `zone`.
- Verify `zone` against an **approved zone list** first; an unrecognized zone name causes the query to fail.
- For DST gaps/overlaps, PostgreSQL applies its own resolution rules. Never treat a successful conversion to an instant as conclusive proof that the original local time existed and was unambiguous.

You can use a **round-trip** check as a signal to detect DST gaps after validating the zone:

~~~sql
WITH sample(local_time, zone_id) AS (
    VALUES
      (TIMESTAMP '2026-03-08 02:30:00', 'America/New_York'),
      (TIMESTAMP '2026-11-01 01:30:00', 'America/New_York')
)
SELECT
    local_time,
    zone_id,
    ((local_time AT TIME ZONE zone_id)
        AT TIME ZONE zone_id) AS round_trip_local_time,
    (
      ((local_time AT TIME ZONE zone_id)
          AT TIME ZONE zone_id) = local_time
    ) AS survives_round_trip
FROM sample;
~~~

If the local time does not survive round-trip, it was **adjusted during interpretation**, indicating a likely gap. However, **surviving round-trip does not prove the local time is unambiguous**: during an overlap, both instants map back to the same local time. To enumerate **0/1/2 valid offsets** and match an input offset, the Java approach below is more suitable.

## 8. SQL: Verifying Business Dates and Normalized Data

Assume data has been normalized by a trusted parser into:

~~~text
normalized_events(
    event_id TEXT,
    source_system TEXT,
    event_at TIMESTAMPTZ,
    source_zone TEXT,
    ingested_at TIMESTAMPTZ,
    business_date DATE,
    calendar_code TEXT,
    calendar_version TEXT
)

approved_time_zones(zone_id TEXT PRIMARY KEY)
business_calendar(
    calendar_code TEXT,
    calendar_version TEXT,
    local_date DATE,
    is_working_day BOOLEAN
)
~~~

Catalog `approved_time_zones` holds business-approved zones; `business_calendar` holds calendars keyed by **business code + version + date**, unique per combination. Never use one global holiday calendar across all branches or countries.

### 8.1. Checking Business Date Against Source Time Zone

~~~sql
SELECT
    e.event_id,
    e.source_system,
    e.source_zone,
    e.business_date,
    CASE
        WHEN e.event_at IS NULL THEN 'UNKNOWN_MISSING_EVENT_TIME'
        WHEN e.source_zone IS NULL
          OR BTRIM(e.source_zone) = ''
          THEN 'UNKNOWN_MISSING_ZONE'
        WHEN z.zone_id IS NULL THEN 'FAIL_UNAPPROVED_ZONE'
        WHEN e.business_date IS NULL
          THEN 'UNKNOWN_MISSING_BUSINESS_DATE'
        WHEN e.business_date IS DISTINCT FROM
             (e.event_at AT TIME ZONE z.zone_id)::date
          THEN 'FAIL_BUSINESS_DATE_MISMATCH'
        ELSE 'PASS'
    END AS business_date_check
FROM normalized_events AS e
LEFT JOIN approved_time_zones AS z
       ON z.zone_id = e.source_zone;
~~~

Only use time zones from the joined whitelist table, avoiding passing unverified source strings into conversion functions. Validity of `event_at` as an instant **does not prove the raw timestamp matched its zone**; the raw layer must be checked earlier.

A business date may **differ from the local date of `event_at`** if the business rolls over at 03:00 or uses a custom accounting period. In that case, replace the date comparison above with a **versioned business-cutoff rule**. Never assume every business cuts off at 00:00.

### 8.2. Checking Working Days and Versioned Calendars

Suppose a system restricts a certain event type so `event_at` falls on a working day. This is a **domain-specific business rule**, not universal across transactions, since many services run on weekends.

~~~sql
WITH local_events AS (
    SELECT e.*,
           z.zone_id AS verified_zone,
           CASE WHEN z.zone_id IS NOT NULL
                  AND e.event_at IS NOT NULL
             THEN (e.event_at AT TIME ZONE z.zone_id)::date
           END AS source_local_date
    FROM normalized_events AS e
    LEFT JOIN approved_time_zones AS z
           ON z.zone_id = e.source_zone
)
SELECT
    e.event_id,
    e.calendar_code,
    e.calendar_version,
    e.source_local_date,
    CASE
      WHEN e.event_at IS NULL OR e.verified_zone IS NULL
        THEN 'UNKNOWN_TIME_OR_ZONE'
      WHEN e.calendar_code IS NULL
        OR e.calendar_version IS NULL
        THEN 'UNKNOWN_CALENDAR_REFERENCE'
      WHEN c.local_date IS NULL
        THEN 'UNKNOWN_CALENDAR_DAY_MISSING'
      WHEN c.is_working_day IS NULL
        THEN 'UNKNOWN_CALENDAR_FLAG_MISSING'
      WHEN c.is_working_day THEN 'PASS_WORKING_DAY'
      ELSE 'FAIL_NON_WORKING_DAY'
    END AS business_calendar_check
FROM local_events AS e
LEFT JOIN business_calendar AS c
  ON c.calendar_code = e.calendar_code
 AND c.calendar_version = e.calendar_version
 AND c.local_date = e.source_local_date;
~~~

If `business_calendar` lacks a date, return **UNKNOWN** and alert on reference data; **never default** the missing date to a working day. If holiday opening exceptions exist, evaluate **exceptions for the exact branch and calendar version**, not merely Saturday/Sunday checks.

### 8.3. Checking Temporal Order and Timeliness

A record with `event_at` after `ingested_at` may stem from clock skew, broken sync, or future-dated timestamps. Never declare every "future" date invalid, since e.g. `scheduled_at` on an appointment is validly in the future.

Specifically for **events that already occurred**, with `ingested_at` as receipt time at the sink, two illustrative thresholds can be used:

- Allowed clock skew of **2 minutes**: `event_at <= ingested_at + interval '2 minutes'`.
- Ingest SLA of **15 minutes**: `ingested_at <= event_at + interval '15 minutes'`.

~~~sql
SELECT
    event_id,
    event_at,
    ingested_at,
    CASE
      WHEN event_at IS NULL OR ingested_at IS NULL
        THEN 'UNKNOWN_MISSING_TIMESTAMP'
      WHEN event_at > ingested_at + INTERVAL '2 minutes'
        THEN 'FAIL_CLOCK_ORDER'
      ELSE 'PASS_CLOCK_ORDER'
    END AS clock_order_check,
    CASE
      WHEN event_at IS NULL OR ingested_at IS NULL
        THEN 'UNKNOWN_MISSING_TIMESTAMP'
      WHEN ingested_at < event_at
        THEN 'UNKNOWN_NEGATIVE_DELAY_INVESTIGATE'
      WHEN ingested_at <= event_at + INTERVAL '15 minutes'
        THEN 'PASS_TIMELY'
      ELSE 'FAIL_LATE'
    END AS ingest_timeliness
FROM normalized_events;
~~~

**These two rules have different scopes:**

- `clock_order_check` permits event time to lead ingest by up to 2 minutes to reflect skew policy; verify actual clock drift.
- `ingest_timeliness` in this example requires **non-negative** delay to PASS; negative delay is classified UNKNOWN for investigation rather than assumed early and on-SLA. Under an approved policy, businesses may handle negative delay within skew tolerance differently.
- Timeliness is the **timeliness** dimension, distinct from date/time validity and factual accuracy.

To measure end-to-end timeliness including **unarrived events**, reconcile against a **source manifest**. Queries over target rows alone cannot count lost events.

## 9. Java 17: Strict Offset Parsing and DST Rules

For schedules or events carrying local date-time, offset, and IANA zone, Java `java.time` provides APIs to verify **valid times within a zone**.

This example accepts strictly ISO local date-time + seconds + offset such as `2026-12-09T10:30:00+07:00`. Input must include an **offset**, and the zone ID must be in the approved list; permitting 1–9 fractional second digits is intentional.

~~~java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.time.temporal.ChronoField;
import java.time.zone.ZoneRules;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class StrictTemporalValidator {
    private static final Set<String> APPROVED_ZONES = Set.of(
            "Asia/Ho_Chi_Minh", "America/New_York");

    private static final DateTimeFormatter INPUT_FORMAT =
            new DateTimeFormatterBuilder()
                    .appendPattern("uuuu-MM-dd'T'HH:mm:ss")
                    .optionalStart()
                      .appendFraction(
                          ChronoField.NANO_OF_SECOND, 1, 9, true)
                    .optionalEnd()
                    .appendOffsetId()
                    .toFormatter(Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    enum Status { PASS, FAIL, UNKNOWN }

    record Validation(
            Status status,
            String reason,
            Instant instant,
            boolean dstOverlap
    ) {}

    static Validation check(String raw, String zoneText) {
        if (raw == null || raw.isBlank()) {
            return new Validation(
                    Status.UNKNOWN, "MISSING_EVENT_TIME", null, false);
        }
        if (zoneText == null || zoneText.isBlank()) {
            return new Validation(
                    Status.UNKNOWN, "MISSING_ZONE_ID", null, false);
        }
        if (!APPROVED_ZONES.contains(zoneText)) {
            return new Validation(
                    Status.FAIL, "UNAPPROVED_ZONE", null, false);
        }

        try {
            OffsetDateTime parsed =
                    OffsetDateTime.parse(raw, INPUT_FORMAT);
            ZoneId zone = ZoneId.of(zoneText);
            LocalDateTime local = parsed.toLocalDateTime();
            ZoneOffset claimedOffset = parsed.getOffset();

            ZoneRules rules = zone.getRules();
            List<ZoneOffset> offsets = rules.getValidOffsets(local);

            if (offsets.isEmpty()) {
                return new Validation(
                        Status.FAIL, "NONEXISTENT_LOCAL_TIME",
                        null, false);
            }
            if (!offsets.contains(claimedOffset)) {
                return new Validation(
                        Status.FAIL, "OFFSET_ZONE_MISMATCH",
                        null, offsets.size() == 2);
            }

            return new Validation(
                    Status.PASS,
                    offsets.size() == 2
                        ? "VALID_RESOLVED_DST_OVERLAP" : "VALID",
                    parsed.toInstant(), offsets.size() == 2);
        } catch (DateTimeParseException ex) {
            return new Validation(
                    Status.FAIL, "INVALID_FORMAT_OR_CALENDAR",
                    null, false);
        } catch (DateTimeException ex) {
            return new Validation(
                    Status.FAIL, "INVALID_DATE_OR_ZONE",
                    null, false);
        }
    }

    static String ingestSla(
            Validation validation,
            Instant ingestedAt,
            Duration maximumDelay
    ) {
        if (validation.status() != Status.PASS
                || ingestedAt == null) {
            return "UNKNOWN";
        }
        Duration delay = Duration.between(
                validation.instant(), ingestedAt);
        if (delay.isNegative()) {
            return "UNKNOWN_NEGATIVE_DELAY";
        }
        return delay.compareTo(maximumDelay) <= 0
                ? "PASS_TIMELY" : "FAIL_LATE";
    }

    public static void main(String[] args) {
        String[][] samples = {
            {"2024-02-29T10:30:00+07:00", "Asia/Ho_Chi_Minh"},
            {"2026-02-29T10:30:00+07:00", "Asia/Ho_Chi_Minh"},
            {"2026-03-08T02:30:00-05:00", "America/New_York"},
            {"2026-11-01T01:30:00-04:00", "America/New_York"},
            {"2026-12-09T10:30:00+08:00", "Asia/Ho_Chi_Minh"},
            {"2026-12-09T10:30:00+07:00", "Asia/Ho_Chi_Minh"}
        };
        for (String[] sample : samples) {
            System.out.printf("%s | %s => %s%n",
                    sample[0], sample[1],
                    check(sample[0], sample[1]));
        }
    }
}
~~~

**Expected semantic outcomes:**

| Case | Verdict | Why |
|---|---|---|
| 2024-02-29, `+07`, Ho Chi Minh | PASS | Real leap day, valid offset |
| 2026-02-29, `+07`, Ho Chi Minh | FAIL | Nonexistent date; STRICT parser rejects |
| 2026-03-08, 02:30, New York | FAIL | Nonexistent DST gap hour |
| 2026-11-01, 01:30 `-04`, New York | PASS, overlap=true | Offset disambiguates occurrence |
| 2026-12-09, 10:30 `+08`, Ho Chi Minh | FAIL | Offset absent from valid offsets for zone |
| 2026-12-09, 10:30 `+07`, Ho Chi Minh | PASS | Offset and zone compatible |

**Key details in the Java snippet:**

- The pattern uses `uuuu` (proleptic year) with `ResolverStyle.STRICT` so the parser does not silently adjust nonexistent dates. Avoid lenient parsers for data-quality gates.
- An offset is **mandatory** in this example contract; if a source provides only local time + zone, model an unresolved DST overlap state instead of picking an offset arbitrarily.
- `getValidOffsets(local)` returns **0, 1, or 2 offsets** per zone rules at that local time; never infer using the server's current offset.
- `ingestSla` is a **separate timeliness rule**. A timestamp passing calendar/zone checks can still fail SLA, and vice versa.
- `APPROVED_ZONES` here is a small exercise set; production systems should use an owned, versioned registry.
- Parse errors are grouped under `INVALID_FORMAT_OR_CALENDAR`; production systems can classify more granularly and record the failing field without logging sensitive data.
- Store **raw input, zone ID, supplied offset, normalized instant, tzdb/rule version, and evaluation timestamp** to allow investigation when libraries or calendar rules change.

## 10. Business Calendar Checks by Source, Region, and Effective Date

A technically valid timestamp may still be invalid for a data product:

- Banks settle certain instructions only on **working days** and before cutoff time.
- Warehouses permit delivery bookings only within **each branch's opening hours**.
- Contracts have **`effective_from`/`effective_to`**; events outside effective windows must be flagged.
- A 24/7 customer support system permits weekend events and therefore **does not apply** payment-settlement holiday rules.

### 10.1. Designing a Versioned Calendar Table

A reference calendar table may include:

~~~text
calendar_id
calendar_version
region_or_branch
local_date
is_working_day
opening_time
closing_time
holiday_code
effective_from
effective_to
approved_by
~~~

Never treat all weekends as holidays if a business operates differently, and never apply this year's holiday schedule to evaluate last year's history. Holiday schedules change due to regulations or announcements; evaluations and publications must record **calendar version**, **effective dates**, and owner.

For opening hours, specify:

- Whether endpoints are inclusive or exclusive, e.g., `[09:00,17:00)`.
- Overnight spans, e.g., a `22:00–06:00` shift.
- Days with DST gaps/overlaps.
- Exceptions for maintenance, holidays, or business units.
- Effective period of the calendar and its time zone.

If a branch's calendar table is missing, the rule outcome is **UNKNOWN / REFERENCE_CALENDAR_MISSING**, never defaulted to working or holiday.

### 10.2. Recommended Check Order

~~~mermaid
flowchart LR
    A["Raw source data"] --> B["Check missing / placeholders"]
    B --> C["STRICT syntactic parse"]
    C --> D["Check calendar and bounds"]
    D --> E["Check zone / offset / DST"]
    E --> F["Normalize to Instant"]
    F --> G["Apply versioned business calendar"]
    H["Check temporal relations & timeliness"]
    G --> H
    H --> I["Store PASS / FAIL / UNKNOWN + evidence"]
    I --> J["Alert / quarantine / reconcile / replay"]
~~~

**Never convert to an absolute instant before resolving local ambiguity** if the source provides only local date-time; doing so may pick the wrong instant during an overlap. Likewise, never auto-correct a nonexistent local time via a default mechanism without recording it.

## 11. Measuring Quality and Building Temporal SLOs

A validity rule emits results over a snapshot or window. Let:

- \(P\): records with PASS.
- \(F\): records with confirmed FAIL evidence.
- \(U\): records with UNKNOWN due to missing timestamp, zone, or reference calendar.
- \(A\): records with NOT_APPLICABLE.

Compute:

\[
\operatorname{PassAmongEvaluated}=\frac{P}{P+F},
\qquad
\operatorname{Evaluability}=\frac{P+F}{P+F+U}.
\]

\[
\operatorname{ConservativePass}=\frac{P}{P+F+U}.
\]

If the denominator is zero, return `NO_DATA` or `NOT_APPLICABLE` per contract; never report 100% PASS.

### Example: 1,000 Source Events

Suppose a finalized source manifest expects **1,000 event IDs**. At cutoff, the target has received **990 distinct IDs**, where:

- **960** timestamps PASS required validity rules.
- **18** timestamps FAIL (nonexistent date or invalid zone/offset).
- **12** timestamps are UNKNOWN (missing a required component).
- **10** event IDs have not yet arrived at the target.

Distinct metrics:

| Metric | Calculation | Result |
|---|---:|---:|
| Source–Target Coverage | 990 / 1,000 | **99.0%** |
| PASS Among Evaluated | 960 / (960 + 18) | **98.16%** |
| Evaluability Among Received | 978 / 990 | **98.79%** |
| Conservative PASS Among Received | 960 / 990 | **96.97%** |
| PASS Against Expected Source IDs | 960 / 1,000 | **96.0%** |

The last two rows answer **two different questions**. The final row is a composite metric ("present and valid at cutoff"), not pure validity over received records. Every dashboard must state its denominator so 10 unarrived records or 12 unverifiable records are never hidden.

### 11.1. When Should Data Be Blocked?

- **Hard gate:** Do not publish settlement data whose timestamp cannot determine the accounting period if misposting or reconciliation failure is at stake.
- **Quarantine:** Preserve raw data and metadata, preventing invalid records from corrupting curated tables.
- **Defer:** When a reference calendar is missing or delayed timestamps are still within the grace window.
- **Alert:** When temporal error rates spike by source, zone, or DST transition dates.
- **Correct and replay:** Fix only from source evidence, version changes, and replay idempotently.

When invalid records are quarantined, **serving-layer coverage** can drop even as **published-set validity** rises. Track completeness and timeliness concurrently to avoid artificially polished rates.

### 11.2. Tracking Drift and Anomalies

Suggested dashboard breakdown by **source × zone × day/window**:

| Metric | Purpose |
|---|---|
| Count of NULL/empty timestamps | Detect completeness failures |
| Strict parse pass rate | Track format drift |
| Count of `INVALID_CALENDAR_DATE` | Spot calendar/leap-year bugs |
| Count of DST gap/overlap | Verify zone and offset handling |
| Count of offset-zone mismatches | Detect wrong zone mappings |
| Business calendar PASS/UNKNOWN rates | Monitor reference calendar readiness |
| Rate of `business_date` matching event time | Check period consistency |
| p50/p95/p99 latency and clock-order failures | Detect timeliness/clock incidents |
| Unresolved quarantined record count | Track backlog and impact |

`event_at` can still be **factually wrong** even after passing all validity rules. Accuracy requires corroboration against source devices, authoritative transaction logs, or independent business milestones; the existence of a valid timestamp is not proof it reflects when the event actually occurred.

## 12. Hands-on Exercises

### Scenario A: Classifying Dates and Times

Assume the contract requires ISO 8601 with **offset**, an independently declared IANA zone, Gregorian calendar validity, and offset matching the zone.

| ID | Timestamp | Zone |
|---|---|---|
| T1 | `2024-02-29T08:00:00+07:00` | Asia/Ho_Chi_Minh |
| T2 | `2026-02-29T08:00:00+07:00` | Asia/Ho_Chi_Minh |
| T3 | `2026-03-08T02:30:00-05:00` | America/New_York |
| T4 | `2026-11-01T01:30:00-04:00` | America/New_York |
| T5 | `2026-11-01T01:30:00-05:00` | America/New_York |
| T6 | `2026-12-09T08:00:00+08:00` | Asia/Ho_Chi_Minh |
| T7 | NULL | Asia/Ho_Chi_Minh |
| T8 | `2026/12/09 08:00:00` | Asia/Ho_Chi_Minh |

**Tasks:**

1. Classify PASS/FAIL/UNKNOWN for each row and state the reason code.
2. T4 and T5 share the same local clock time, yet are they the same instant?
3. If data records only `2026-11-01 01:30:00 America/New_York` without an offset, can a unique instant be determined?
4. If T6 has valid syntax and hours in 00–23, why does it still FAIL?
5. On which dimension is T7 FAIL and on which is it UNKNOWN?

**Solutions:**

| ID | Classification | Explanation |
|---|---|---|
| T1 | **PASS** | 2024 is a leap year; +07:00 matches |
| T2 | **FAIL** | 2026-02-29 does not exist |
| T3 | **FAIL** | DST gap in New York; local 02:30 does not exist |
| T4 | **PASS**, overlap resolved | 01:30 `-04:00` is the first occurrence |
| T5 | **PASS**, overlap resolved | 01:30 `-05:00` is the second occurrence |
| T6 | **FAIL** | Offset `+08:00` does not match `Asia/Ho_Chi_Minh` |
| T7 | **UNKNOWN** in validity; **FAIL** in completeness if time is required | Missing timestamp |
| T8 | **FAIL_FORMAT** | Does not follow contracted ISO 8601 with offset |

T4 and T5 are **one hour apart on the timeline**. If an offset is omitted on a repeated local time, conclude **UNKNOWN_AMBIGUOUS** or apply an approved resolution policy; never treat them as one instant by default.

### Scenario B: Computing Rates and Assessing Impact

A dataset expects 1,000 events and receives 990 IDs at the target. Among received records: 960 PASS, 18 FAIL, 12 UNKNOWN.

1. What is coverage at cutoff?
2. What is the validity pass rate on evaluable records?
3. What is the UNKNOWN rate among received records?
4. If only `960 / (960+18)` is reported, what is hidden?
5. Propose one source–zone alert and one action for invalid records belonging to critical payment transactions.

**Answers:**

1. `990/1,000 = 99%`.
2. `960/978 ≈ 98.16%`.
3. `12/990 ≈ 1.21%`.
4. **12 records lack sufficient evidence** and **10 IDs have not arrived**. Report coverage and evaluability alongside pass rate.
5. Alert on a spike in `OFFSET_ZONE_MISMATCH` for a source within 15 minutes; quarantine/flag, reconcile against authoritative source data, and replay traceably prior to settlement.

### Scenario C: Business Date and Holidays

An order is created in Ho Chi Minh City at `2026-12-09T00:15:00+07:00`. The system stores timestamps in UTC and derives the date via `event_at::date` in a session with timezone UTC.

**Question:** Does `event_at::date` always equal the Ho Chi Minh City business date? If the order follows a schedule permitting work only on approved days, can validity be concluded solely using `EXTRACT(DOW FROM event_at)`?

**Answer:** No. Converted to UTC, the instant is `2026-12-08T17:15:00Z`, so the UTC date is **Dec 08**, whereas the local date in Ho Chi Minh City is **Dec 09**. Compute dates in the defined business zone or cutoff. Moreover, day-of-week alone is insufficient because calendars have **holidays, exceptions, branch differences, versions, and effective windows**.

## 13. Temporal Controls Checklist for Pipelines

- [ ] Explicit contract for **type, format, resolution, year range, and requiredness**.
- [ ] Preserve **raw timestamp, zone ID, offset, normalized instant, and check status**.
- [ ] Use **STRICT** parsers, not regex alone, and never auto-adjust nonexistent dates.
- [ ] Validate **leap years, real month/day, hours/minutes/seconds, epoch unit**, and placeholders.
- [ ] Match **offset against IANA zone** at the exact local time; check DST gap/overlap.
- [ ] Never infer time zones from **database session, host server, or IP address** when the contract specifies a zone.
- [ ] Maintain dedicated rules for **business date, opening hours, holidays, effective windows, and calendar versions**.
- [ ] Distinguish **event time, ingest time, publish time** and never confuse timeliness with validity.
- [ ] Check **completeness** for NULL timestamps and **accuracy** against independent sources when needed.
- [ ] When timestamp or reference calendar is missing, emit **UNKNOWN** with a reason and deadline.
- [ ] Track PASS, FAIL, UNKNOWN rates, source–target coverage, and quarantined counts.
- [ ] Segment errors by **source × time zone × time window**, especially on DST transition days.
- [ ] Maintain **idempotent** correction/backfill, versioning, audit trail, and downstream verification.
- [ ] When updating tzdb or holiday calendars, review impacts on **future schedules and historical reports**.

## Key Takeaways

- **Valid syntax does not mean valid calendar; valid calendar does not mean valid in a time zone or business calendar.**
- A UTC offset expresses only the offset at a single point, whereas an **IANA time zone** contains offset-transition rules; DST creates **nonexistent or repeated hours**.
- `TIMESTAMPTZ` stores an instant, not the original IANA zone. Store zone/offset and metadata whenever interpretation must be explained or reproduced.
- When evaluating in SQL/Java, **parse strictly, verify real dates, zones, and business calendars**, emit PASS/FAIL/UNKNOWN with reason codes, and report clear denominators.
- Temporal validity is only **one quality dimension**: measure completeness, accuracy, consistency, uniqueness, and timeliness in parallel so technically valid records are not mistaken for business-trustworthy data.
