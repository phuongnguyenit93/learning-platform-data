# Standardizing Dates, Timezones, and Temporal Precision

**Chapter:** Data Standardization  
**Module:** `DATA_QUALITY`

Suppose three systems emit the exact same order creation time:

~~~text
System A: 2026-11-01T09:15:30.123+07:00
System B: 2026-11-01T02:15:30.123Z
System C: 2026-11-01 09:15:30.123
          source_zone_id = Asia/Ho_Chi_Minh
~~~

Under verified source contracts, all three represent the same **absolute instant**: `2026-11-01T02:15:30.123Z`. However, if System C **lacks** timezone metadata, its string **lacks sufficient evidence** to assert the same instant. If System D emits values accurate only to **seconds** and the app appends `.000`, the source's resolution **does not magically become milliseconds**.

In data pipelines, temporal standardization bugs cause cascading failures: wrong event ordering, joining the wrong historical version, attributing revenue to the wrong day, false late-arrival alerts, wrong SLA calculations, and duplicated or dropped records across batch boundaries.

**Temporal data standardization** is the process of converting varied representations into a **well-defined common model**, preserving **business semantics**, **timezone/offset**, **epoch units**, **resolution**, and **provenance** so data can be verified, compared, and reproduced. Standardization is **not** altering source timestamps to match expectations or proving source clocks are accurate.

This lesson belongs to `DATA_QUALITY`: learners combine checks across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** with data profiling, data contracts, SQL/Java rules, anomaly detection, and pipeline controls.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **calendar dates**, **local times**, **offsets**, **zone IDs**, **UTC instants**, **event occurrence times**, and **ingestion times**.
2. Design canonical schemas and source contracts for ISO 8601 timestamps, epochs, date-only fields, and zoned local times.
3. Normalize to UTC without losing **local business hours/dates** or raw evidence.
4. Handle **ambiguous/non-existent** local times during Daylight Saving Time (DST), offset-zone conflicts, mislabeled epoch units, and invalid dates.
5. Distinguish **source resolution**, **storage precision**, **rounding**, and **fractional-second truncation**, quantifying information loss.
6. Write PostgreSQL and Java 17+ code to implement conversions, classify outcomes, test boundaries, measure standardization success rates, and monitor quality.
7. Deploy versioned, replayable standardization without fabricating fake timestamps or accidentally altering historical temporal semantics.

## 1. Identify Temporal Data Types Before Standardizing

Not every date-time-looking value can be immediately converted to UTC. You must determine each field's **semantics** and **units**.

| Type | Example | Meaning | Suitable Canonical Form |
| --- | --- | --- | --- |
| **Instant** | `2026-11-01T02:15:30.123Z` | A unique point on the UTC timeline. | `TIMESTAMPTZ`/`Instant` with provenance. |
| **Offset date-time** | `2026-11-01T09:15:30.123+07:00` | Local date-time plus offset pinpointing an instant. | UTC instant, preserving offset/raw. |
| **Zoned date-time** | Local `09:15` with `Asia/Ho_Chi_Minh` | Local time governed by region rules; requires DST check. | UTC instant and zone ID, if uniquely resolved. |
| **Local date-time** | `2026-11-01 09:15:30` without zone | Cannot determine instant without a region contract. | Keep local time and `UNKNOWN_ZONE` status. |
| **Local date** | `2026-11-01` | A calendar date; does not identify a unique instant. | `DATE`/`LocalDate`; include business zone if needed. |
| **Local time-of-day** | `09:30:00` | Time within a day, detached from date/instant. | `TIME`/`LocalTime`, never auto-convert to UTC. |
| **Epoch timestamp** | `1793499330123` (e.g., millisecond unit) | Unit count since a defined epoch origin. | UTC instant **only after verifying unit and epoch**. |
| **Duration** | `PT15M` or 900 seconds | Elapsed length of time, **not a date-time**. | `INTERVAL`/`Duration` or number with explicit unit. |
| **Business schedule** | `delivery_date = 2026-11-02` | Planned delivery date; does not prove an event already happened. | Local date per region/business calendar; never arbitrarily flag as "future event time." |

### 1.1. Event Occurrence Time and Processing Time Are Two Different Milestones

A record may carry:

- `event_at_raw`: source-claimed time when the business event occurred.
- `event_at_utc`: instant **parsed/standardized** from source when eligible.
- `gateway_received_at`: when the ingestion gateway received the event.
- `ingested_at`: when the record was persisted durably.
- `ready_at`: when results became available downstream.
- `as_of`: evaluation/snapshot timestamp.

Casting everything to `TIMESTAMPTZ` **does not give them the same semantics**. If `event_at_raw` lacks a zone, substituting `ingested_at` and still calling it "event time" **alters data meaning**; store inferred fields separately under explicit policies.

### 1.2. Standardization Differs from Verifying Truth

When `2026-11-01T09:15:30+07:00` parses into `2026-11-01T02:15:30Z`, the conversion is **technically correct**. Yet the source device's clock could be 7 minutes fast or mistakenly stamping upload time instead of event time.

Therefore separate:

| Control | Question | Example States |
| --- | --- | --- |
| **Parse/format validity** | Does the string match the format and represent a real date-time? | `PARSED` / `INVALID_FORMAT`. |
| **Zone resolution** | Can a unique instant be determined? | `RESOLVED` / `AMBIGUOUS_LOCAL_TIME` / `UNKNOWN_ZONE`. |
| **Precision preservation** | Was granularity lost during standardization/storage? | `LOSSLESS` / `TRUNCATED_PRECISION`. |
| **Clock trust/accuracy** | Did the source stamp the true real-world time? | `VERIFIED_CLOCK` / `CLOCK_UNVERIFIED`. |
| **Timeliness** | Did data reach consumers before SLA? | `READY_ON_TIME` / `LATE` / `UNKNOWN`. |

**Successful standardization is only a prerequisite** for some timeliness/accuracy checks, not proof that all of those checks PASS.

## 2. UTC, Offsets, Zone IDs, and Local Time

### 2.1. One Instant Has Many Representations

~~~text
2026-11-01T02:15:30.123Z
2026-11-01T09:15:30.123+07:00
2026-10-31T22:15:30.123-04:00
~~~

All three strings describe the exact same instant. Yet the local dates **differ**: the event falls on **Nov 01 in Vietnam time** and **Oct 31 under offset -04:00**. Thus instant standardization and **business-date** reporting are two distinct tasks.

- **UTC/`Z`:** reference timeline for instants.
- **Offset `+07:00`:** difference between local clock and UTC at a specific moment.
- **Zone ID `Asia/Ho_Chi_Minh`:** regional time rules grounded in history and the timezone database.
- **Local date-time:** date-time representation lacking enough context to become an instant without an explicit offset/zone.

Never store `2026-11-01 09:15` assuming every machine reading it knows it is Vietnam time. The same zoneless string can be interpreted differently across two servers.

### 2.2. An Offset Is Not a Zone ID

At one point in the year, `America/New_York` uses `-04:00`; at another point, `-05:00`. Offset `-04:00` on one record determines **that record's** instant, yet does not tell you the zone rules for subsequent months.

For systems that must recompute **local dates**, local schedules, or effective periods, retain:

1. `source_zone_id` if confirmed by the source or data contract.
2. `source_offset_text` if the input carried an explicit offset.
3. `event_at_raw` to trace original representation.
4. `event_at_utc` for cross-source instant comparison and ordering.
5. `business_local_date` computed via an **approved business zone**, rather than taking the UTC date blindly.

### 2.3. DST: A Local Time May Have Two Instants or Zero

Example in `America/New_York` in 2026:

| Source Data | Correct Outcome |
| --- | --- |
| `2026-11-01T01:30:00`, New York zone, **no offset** | **AMBIGUOUS_LOCAL_TIME**: 01:30 occurs twice when DST ends. |
| `2026-11-01T01:30:00-04:00`, New York zone | UTC `2026-11-01T05:30:00Z`. |
| `2026-11-01T01:30:00-05:00`, New York zone | UTC `2026-11-01T06:30:00Z`. |
| `2026-03-08T02:30:00`, New York zone, missing offset | **NONEXISTENT_LOCAL_TIME**: skipped when DST starts. |
| `2026-11-01T01:30:00-06:00`, New York zone | **OFFSET_ZONE_CONFLICT** per New York rules at that moment. |

**Never automatically:**

- Pick the first or last offset during a DST overlap.
- Shift non-existent `02:30` forward to `03:30` just to "parse successfully."
- Assume a region's current offset applies across all historical dates.

If a source contract specifies an approved disambiguation rule, store the **applied rule, version, and status**; ungrounded guessing is not lossless standardization.

### 2.4. Vietnam Time in Examples

For 2026 dates in this lesson, `Asia/Ho_Chi_Minh` corresponds to UTC+07 with no DST transitions. Even so, if a source sends `2026-11-01 09:15` **without an offset or trusted zone**, keep it `UNKNOWN_ZONE`. Deploying an application in Vietnam **does not automatically confirm** every source emits Vietnam time.

### 2.5. Business Dates Must Be Determined Separately

Consider the instant:

~~~text
event_at_utc = 2026-11-01T18:30:00Z
~~~

- In UTC: **2026-11-01**.
- In `Asia/Ho_Chi_Minh`: **2026-11-02 01:30**.

If revenue KPIs close by Vietnam calendar days, this record belongs to **Nov 02**, not Nov 01. A system storing UTC accurately yet running `DATE(event_at_utc)` under the session timezone will still produce **different reporting dates** across environments.

Business rules must specify: **UTC date, store date, tenant date, origin date, or billing-cycle date**? When a contract stores only `LocalDate`, never fabricate an instant at 00:00 UTC claiming it reproduces a zoned timestamp.

## 3. Format and Temporal Precision Contracts

### 3.1. Recommended Canonical Layout

For an **instant** field, a contract may require:

~~~text
event_at_raw                = "2026-11-01T09:15:30.123456+07:00"
event_at_utc                = 2026-11-01T02:15:30.123456Z
source_offset               = "+07:00"
source_zone_id              = "Asia/Ho_Chi_Minh"
source_precision            = "MICROSECOND"
stored_precision            = "MICROSECOND"
normalization_state         = "NORMALIZED_EXACT"
normalization_rule_version  = "TS-NORM-v1"
~~~

This is an **illustrative contract**, not a mandatory format for all systems. `LocalDate` or `LocalTime` fields carry distinct semantics and must **not** be forced into an instant schema.

Principles:

- **Identify input kind explicitly:** ISO 8601 with offset, local+zone, epoch millis, date-only; never guess types by string length.
- **Require source definitions:** what event milestone does the field mark, who stamps it, can it be edited?
- **Standardize only when confirmed:** date-times with explicit offsets usually pinpoint instants; local times need zones and DST checks.
- **Preserve raw:** never overwrite `event_at_raw` with the standardized string.
- **Record state and version:** enable recomputation when parsers, schemas, or tzdb update.
- **Never fabricate resolution:** knowing a date and appending `00:00:00` does not turn it into a second-precision measurement.

### 3.2. ISO 8601 and Preferred Syntax

Contracts prefer ISO strings carrying explicit offsets:

~~~text
2026-11-01T02:15:30Z
2026-11-01T09:15:30+07:00
2026-11-01T09:15:30.123456+07:00
~~~

Never treat these strings as equivalent automatically:

~~~text
01/11/2026 09:15       -- ambiguous day/month vs. month/day
2026-11-01 09:15       -- local time missing offset/zone
2026-02-30T09:15:00Z   -- non-existent calendar date
2026-11-01T09:15:00    -- missing offset if contract requires instant
~~~

If legacy formats must be supported, declare **`source_format_version` / `date_pattern`** per source rather than guessing: a parser that "tries every format until one works" turns `03/04/2026` into **Mar 04** or **Apr 03** without an audit trail.

### 3.3. Epochs Must Declare Their Unit

Unix epoch starts at `1970-01-01T00:00:00Z`, yet numeric values may denote:

| Notation | Unit | Standard Conversion |
| --- | --- | --- |
| `epoch_seconds` | Seconds since epoch. | `Instant.ofEpochSecond(seconds)`. |
| `epoch_millis` | Milliseconds since epoch. | `Instant.ofEpochMilli(milliseconds)`. |
| `epoch_micros` | Microseconds since epoch. | Divide using `floorDiv/floorMod` when pre-1970 dates exist. |
| `epoch_nanos` | Nanoseconds since epoch. | Requires wide enough type and target-precision policy. |

**Never infer units using "13 digits means millis" as an absolute rule**: dates near the epoch, distant dates, or non-timestamp IDs break heuristics. Schemas must declare **unit** and **epoch origin**; if absent, return `UNKNOWN_EPOCH_UNIT`.

Same number, two meanings:

~~~text
epoch_seconds = 1000      -> 1970-01-01T00:16:40Z
epoch_millis  = 1000      -> 1970-01-01T00:00:01Z
~~~

Two interpretations differ by **999 seconds** despite identical integers. Wrong units shift events into wrong years, breaking ordering, lateness checks, and backfills.

### 3.4. `DATE`-Only Values Should Not Be Coerced to Timestamps

`2026-11-02` is a **calendar date**. It does not identify a unique instant without a rule like "start of day in `Asia/Ho_Chi_Minh`."

To query events within a **business day**, compute two instants marking `[start of day, start of next day)` in the approved zone. That is a **filter range**, not a claim that a date-only field inherently carries nanosecond precision.

## 4. Resolution, Storage Precision, and Information Loss

Three temporal concepts are often confused:

| Property | Meaning | Example |
| --- | --- | --- |
| **Source resolution** | Finest granularity the source distinguishes/measures. | Device clocks recording only to the **second**. |
| **Representational precision** | Number of fractional digits supplied or supported by the data type. | `2026-11-01T09:15:30.123456+07:00` has 6 fractional digits. |
| **Actual accuracy** | How close the recorded time is to the real event occurrence. | A 6-decimal timestamp whose clock lags **4 minutes** is still inaccurate. |

**Six decimal digits do not prove microsecond clock accuracy.** Trailing digits may be software padding or derived from a drifted clock.

### 4.1. Truncation and Rounding Are Distinct Policies

Consider the source timestamp:

~~~text
2026-11-01T09:15:30.123789+07:00
~~~

If the target stores only **milliseconds**:

- **Truncate:** `09:15:30.123` (drops 789 microseconds).
- **Round nearest:** `09:15:30.124` (shifts +211 microseconds).

Both are **lossy** conversions. Lock down a versioned policy rather than assuming truncation and rounding agree.

With `09:15:30.999789`, **millisecond rounding** shifts to **09:15:31.000**, potentially flipping event ordering at boundaries. A timestamp near midnight can roll over **into the next calendar day**.

### 4.2. Source Resolution Does Not Increase by Appending Zeros

~~~text
Original source:   2026-11-01T09:15:30+07:00
After adding .000: 2026-11-01T09:15:30.000+07:00
~~~

There is no evidence the event happened at exactly **millisecond 000**. `.000` is merely **zero-padding** in representation, adding zero measurement data. Record `source_precision=SECOND` even if canonical storage supports microseconds.

Similarly, a `DATE` column cannot support a 5-minute SLA. Date-only fields must stay **calendar dates** or follow an explicit assignment policy flagged `INFERRED_TIME`, never labeled as source-measured timestamps.

### 4.3. Comparison Rules After Precision Reduction

Suppose two sources differ in granularity:

~~~text
Source A: 2026-11-01T09:15:30+07:00
Source B: 2026-11-01T09:15:30.700+07:00
~~~

**You cannot simply claim both events share the exact same instant** just because both fall in second 30. At least three interpretations exist:

1. **Exact instant equality:** parsed instants must match; Source A's `09:15:30.000` representation differs from B.
2. **Same time bucket:** check whether both fall inside the same **second** under an approved truncation rule.
3. **Tolerance comparison:** check whether the delta stays within a business-approved threshold, with explicit units and uncertainty.

Depending on the goal, all three can be valid, yet yield **different conclusions**. A `same-second` rule does not prove a device had millisecond clock accuracy.

### 4.4. Precision and Batch Windows

Suppose an ingestion window is `[10:00:00.000,10:01:00.000)`. An event at `10:00:59.999789` belongs in the first window. If **rounded to seconds** prior to windowing, it becomes `10:01:00` and lands in the next window.

**Principle:** use the **finest available original instant** for range selection and ordering where appropriate; apply downstream precision/rounding policies **after** grain and business windows are assigned. If a system intentionally windows on rounded timestamps, document it clearly and test boundaries.

## 5. Designing a Canonical Model Without Losing Provenance

A standardized table should retain **original value**, **semantics**, **canonical representation**, and **state**.

~~~text
standardized_event_times(
    ingest_id               BIGINT,
    tenant_id               TEXT,
    source_system           TEXT,
    event_id                TEXT,
    raw_event_time          TEXT,
    input_kind              TEXT,         -- OFFSET_DATETIME / LOCAL_WITH_ZONE
                                          -- EPOCH_MILLIS / DATE_ONLY / ...
    source_zone_id          TEXT,
    source_offset_text      TEXT,
    source_precision        TEXT,         -- DATE / SECOND / MILLISECOND / ...
    target_precision        TEXT,
    event_at_utc            TIMESTAMPTZ,
    business_local_date     DATE,
    normalization_state     TEXT,
    precision_loss          BOOLEAN,
    normalization_version   TEXT,
    gateway_received_at     TIMESTAMPTZ,
    recorded_at             TIMESTAMPTZ
)
~~~

**Illustrative rules:**

- For valid `OFFSET_DATETIME` and `EPOCH_MILLIS`, populate `event_at_utc`.
- For `LOCAL_WITH_ZONE`, populate instant only if the zone is justified and the time does not hit a DST gap/overlap (or is resolved via a versioned policy).
- For `DATE_ONLY`, populate `business_local_date` and **never** fabricate `event_at_utc`. It may be **valid** for a date field, yet ineligible for instant-based rules.
- For invalid inputs, keep raw and record `normalization_state`; never assign `event_at_utc=NOW()`.
- `source_precision` describes **source granularity**, not output string length.
- `precision_loss` tracks granularity reduction; include `precision_policy_version` or document the policy inside `normalization_version`.
- `gateway_received_at` tracks platform-controlled ingestion, never substituting for source-claimed `event_at_utc`.

### 5.1. State Classification

| State | When | Canonical Instant Present? |
| --- | --- | --- |
| `NORMALIZED_EXACT` | Parsed, instant resolved, full represented precision preserved. | **Yes**. |
| `NORMALIZED_TRUNCATED` | Parsed, yet precision intentionally reduced (policy logged). | **Yes**, but **lossy**. |
| `DATE_ONLY` | Input is a valid calendar date with no time component. | **No**; `LocalDate` only. |
| `UNKNOWN_ZONE` | Local date-time input lacking a confirmed zone. | No. |
| `AMBIGUOUS_LOCAL_TIME` | Local time matches two offsets in a DST overlap. | No, unless governed by disambiguation policy. |
| `NONEXISTENT_LOCAL_TIME` | Local time falls inside a DST gap. | No, unless source contract has grounded remediation. |
| `OFFSET_ZONE_CONFLICT` | Input has an offset invalid for the declared zone at that local time. | Prohibited from publishing as zone-verified normalization. |
| `UNKNOWN_EPOCH_UNIT` | Numeric epoch lacks contract specifying seconds/milliseconds/... | No. |
| `INVALID_INPUT` | Non-existent date, malformed string, epoch out of range. | No. |
| `CHECK_ERROR` | Parser/registry or snapshot failed, preventing validation. | Unverified; do not treat as PASS. |

**Do not overload a single `PASS` state for everything.** A `NORMALIZED_EXACT` row can still suffer from **clock skew**, wrong source timezone, duplicate event ID, or late arrival. Downstream rules use this state while reporting their own statuses.

### 5.2. When Multiple Sources Represent the Same Instant

Once standardized to instants, you can check **consistency** across two sources: whether A's and B's `event_at_utc` match within contracted precision. Still, matching timestamps **do not prove** both refer to **the same event**. Verify logical entity keys, timestamp milestones (created/paid/settled), namespaces, and corresponding event semantics.

## 6. Reproducible Standardization Workflow

### 6.1. Reasoned Step Order

1. **Collect raw and source contract:** field name, timestamp kind, zone/offset, epoch unit, precision, business meaning, and version.
2. **Check required inputs:** raw value, source key, unit/zone fields when required by input kind; missing → specific status.
3. **Parse strictly:** validate syntax and real calendar date-times; never accept `2026-02-30` or interpret `03/04` by server locale.
4. **Resolve time zone:** explicit offset, or local time + confirmed zone; check DST overlap/gap and offset-zone consistency.
5. **Standardize instant:** emit UTC; retain original offset, zone, and raw.
6. **Apply precision policy:** deliberate truncation/rounding, logging information loss and source resolution; never fabricate timestamps when missing.
7. **Derive business local date when needed:** use source/tenant business zone, never implicit session timezone.
8. **Run independent sanity checks:** clock trust, contract date bounds, milestone ordering, duplicate events, SLA; **never conflate** these with parsing results.
9. **Publish with status:** deliver only eligible instants downstream; quarantine/retain raw for failures to remediate.
10. **Monitor and replay:** report rates per source, store versions, fix verified contracts/parsers, then reprocess idempotently.

### 6.2. Sample Records to Classify

| ID | Input | Metadata | Result |
| --- | --- | --- | --- |
| T1 | `2026-11-01T09:15:30.123+07:00` | `OFFSET_DATETIME` | `NORMALIZED_EXACT` → `2026-11-01T02:15:30.123Z`. |
| T2 | `2026-11-01T02:15:30.123Z` | `OFFSET_DATETIME` | `NORMALIZED_EXACT` → same instant as T1. |
| T3 | `2026-11-01T09:15:30.123` | `LOCAL_WITH_ZONE`, `Asia/Ho_Chi_Minh` | `NORMALIZED_EXACT` → same instant as T1. |
| T4 | `2026-11-01T09:15:30.123` | No approved zone | `UNKNOWN_ZONE`. |
| T5 | `2026-11-01T01:30:00` | `LOCAL_WITH_ZONE`, `America/New_York` | `AMBIGUOUS_LOCAL_TIME`. |
| T6 | `2026-03-08T02:30:00` | `LOCAL_WITH_ZONE`, `America/New_York` | `NONEXISTENT_LOCAL_TIME`. |
| T7 | `2026-11-01T01:30:00-04:00` | `OFFSET_DATETIME`, New York zone | UTC `05:30Z`, `NORMALIZED_EXACT`. |
| T8 | `2026-11-01T01:30:00-05:00` | `OFFSET_DATETIME`, New York zone | UTC `06:30Z`, `NORMALIZED_EXACT`. |
| T9 | `2026-11-01T01:30:00-06:00` | `OFFSET_DATETIME`, New York zone | `OFFSET_ZONE_CONFLICT`. |
| T10 | `2026-02-30T09:00:00Z` | `OFFSET_DATETIME` | `INVALID_INPUT`. |
| T11 | `2026-11-02` | `DATE_ONLY` | `LocalDate(2026-11-02)`, no instant. |
| T12 | Number `1000` | `EPOCH_MILLIS` | Instant `1970-01-01T00:00:01Z`. |
| T13 | Number `1000` | Unspecified epoch unit | `UNKNOWN_EPOCH_UNIT`. |
| T14 | `2026-11-01T09:15:30.123789+07:00` | Source microsecond, output millisecond, truncate | `NORMALIZED_TRUNCATED` → `02:15:30.123Z`; lost 789 µs. |

**Distinguishing T5/T6/T9:** T5 has **two possible instants**, T6 has **zero valid instants**, and T9 has an offset pinpointing one instant that **conflicts with the declared zone**. Investigation paths differ; never lump them into "malformed timestamp."

## 7. PostgreSQL: Handling Offset and Zoned Timestamps

In PostgreSQL:

- `TIMESTAMP WITHOUT TIME ZONE` stores a date-time **unattached to any instant**.
- `TIMESTAMP WITH TIME ZONE` (`TIMESTAMPTZ`) represents an **instant**, displayed using the session `TimeZone`. This column **does not retain the input zone ID or offset**.
- `DATE` is a calendar date, not a timestamp at 00:00 UTC.
- Fractional second precision `TIMESTAMP(p)`/`TIMESTAMPTZ(p)` stores `p` digits (`p` from 0 to 6 in PostgreSQL). `p=6` does not certify microsecond source clock accuracy.

**The SQL below illustrates PostgreSQL semantics**, not production execution. Queries assume values already have valid offsets or confirmed zones; never treat implicit casts as clock-trust checks.

### 7.1. Two Offsets Representing the Same Instant

~~~sql
SELECT
    TIMESTAMPTZ '2026-11-01 09:15:30.123+07'
        = TIMESTAMPTZ '2026-11-01 02:15:30.123+00'
        AS same_instant,
    TIMESTAMPTZ '2026-11-01 02:15:30.123+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS local_vietnam,
    TIMESTAMPTZ '2026-11-01 02:15:30.123+00'
        AT TIME ZONE 'America/New_York'
        AS local_new_york;
~~~

Result: `same_instant = true`. Local Vietnam time is `09:15:30.123` on Nov 01; New York local time is `22:15:30.123` on Oct 31 (per the active offset at that instant).

### 7.2. Two Directions of `AT TIME ZONE` Differ

~~~sql
-- Form 1: instant -> local timestamp in zone.
SELECT
    TIMESTAMPTZ '2026-11-01 02:15:30.123+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS local_display;

-- Form 2: local timestamp -> instant, ONLY when source zone is trusted.
SELECT
    TIMESTAMP '2026-11-01 09:15:30.123'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS interpreted_instant;
~~~

When the left operand is `TIMESTAMPTZ`, `AT TIME ZONE` returns **`TIMESTAMP WITHOUT TIME ZONE`** representing local clock time. When the left operand is `TIMESTAMP WITHOUT TIME ZONE`, it interprets local time in that zone and returns **`TIMESTAMPTZ`**.

**DST note:** PostgreSQL resolves certain ambiguous/non-existent local times using engine conventions. For high-precision sources, **check DST overlaps/gaps upfront** (e.g., in Java) instead of casting/`AT TIME ZONE` and assuming the instant is unique.

### 7.3. Zone-Specific Business Dates Independent of Session

~~~sql
WITH events(event_id, event_at_utc) AS (
    VALUES
        ('A', TIMESTAMPTZ '2026-11-01 18:30:00+00'),
        ('B', TIMESTAMPTZ '2026-11-01 02:15:30.123+00')
)
SELECT
    event_id,
    event_at_utc,
    (event_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS vietnam_business_date,
    (event_at_utc AT TIME ZONE 'America/New_York')::date
        AS new_york_business_date
FROM events
ORDER BY event_id;
~~~

For A, `vietnam_business_date = 2026-11-02`, while `new_york_business_date = 2026-11-01`. Never write `event_at_utc::date` relying on session timezone when contracts specify a target business zone.

### 7.4. Querying a Business Day Using Half-Open Bounds `[start, end)`

To filter **2026-11-01 in Vietnam**, convert **both day boundaries** from local zone dates into instants:

~~~sql
WITH bounds AS (
    SELECT
        TIMESTAMP '2026-11-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS from_utc,
        TIMESTAMP '2026-11-02 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS to_utc
)
SELECT
    COUNT(*) AS events_in_vietnam_day
FROM standardized_events AS e
CROSS JOIN bounds AS b
WHERE e.event_at_utc >= b.from_utc
  AND e.event_at_utc < b.to_utc
  AND e.normalization_state IN (
      'NORMALIZED_EXACT', 'NORMALIZED_TRUNCATED'
  );
~~~

**Convention:** a business day is the half-open interval **[local day start, next local day start)**. Avoid `BETWEEN 00:00 AND 23:59:59`, which drops sub-second values at the end of the day or overlaps boundaries.

In DST zones, **never add `INTERVAL '24 hours'` to a day-start instant expecting the next day start**. A fall-back DST day lasts 25 hours, and a spring-forward day lasts 23 hours. Always convert **each local midnight** to an instant in that zone.

### 7.5. Truncation and Rounding in PostgreSQL

~~~sql
SELECT
    TIMESTAMPTZ '2026-11-01 09:15:30.123789+07'
        AS original_instant,
    date_trunc(
        'milliseconds',
        TIMESTAMPTZ '2026-11-01 09:15:30.123789+07'
    ) AS truncated_to_millisecond,
    TIMESTAMPTZ(3) '2026-11-01 09:15:30.123789+07'
        AS stored_with_three_fraction_digits;
~~~

In this positive modern calendar example:

- `date_trunc('milliseconds', ...)` truncates down to `.123`.
- `TIMESTAMPTZ(3)` restricts storage/casting to **three fractional digits**, which can **round** to `.124`.

**The two operations are not equivalent.** Before applying to real data, verify target-type and JDBC/driver behavior. Never pick `TIMESTAMPTZ(3)` and claim data was "truncated" if the engine actually rounds.

### 7.6. Epoch: Unit-Explicit Conversion

~~~sql
SELECT
    to_timestamp(1000::double precision)
        AS epoch_seconds_1000,
    to_timestamp(
        1000::double precision / 1000.0
    ) AS epoch_millis_1000;
~~~

This query proves **different units yield different results**. `to_timestamp(double precision)` accepts Unix epoch seconds and uses floating point in this example; for high precision or very large timestamps, use a tested integer/`NUMERIC` strategy to avoid floating-point rounding—such as constructing `Instant.ofEpochMilli` in Java and passing it via JDBC with the proper temporal type.

Never let a system guess epoch units from digit count and call that a source contract.

## 8. SQL: Canonical Schema and Quality Checks

### 8.1. Illustrative State-Controlled Canonical Table

Suppose ingestion stores raw records separately with `ingest_id`; standardized outcomes are stored in:

~~~sql
CREATE TABLE standardized_events (
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT,
    raw_event_time TEXT,
    input_kind TEXT NOT NULL CHECK (
        input_kind IN (
            'OFFSET_DATETIME', 'LOCAL_WITH_ZONE',
            'EPOCH_MILLIS', 'DATE_ONLY'
        )
    ),
    source_zone_id TEXT,
    source_precision TEXT NOT NULL,
    normalization_version TEXT NOT NULL,
    event_at_utc TIMESTAMPTZ(6),
    business_local_date DATE,
    normalization_state TEXT NOT NULL,
    precision_loss BOOLEAN NOT NULL DEFAULT FALSE,
    gateway_received_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT chk_normalization_state CHECK (
        normalization_state IN (
            'NORMALIZED_EXACT',
            'NORMALIZED_TRUNCATED',
            'DATE_ONLY',
            'UNKNOWN_ZONE',
            'AMBIGUOUS_LOCAL_TIME',
            'NONEXISTENT_LOCAL_TIME',
            'OFFSET_ZONE_CONFLICT',
            'UNKNOWN_EPOCH_UNIT',
            'INVALID_INPUT',
            'CHECK_ERROR'
        )
    ),
    CONSTRAINT chk_instant_presence CHECK (
        (
            normalization_state IN (
                'NORMALIZED_EXACT', 'NORMALIZED_TRUNCATED'
            )
            AND event_at_utc IS NOT NULL
        )
        OR (
            normalization_state NOT IN (
                'NORMALIZED_EXACT', 'NORMALIZED_TRUNCATED'
            )
            AND event_at_utc IS NULL
        )
    ),
    CONSTRAINT chk_precision_loss_state CHECK (
        (normalization_state = 'NORMALIZED_TRUNCATED'
             AND precision_loss = TRUE)
        OR (normalization_state <> 'NORMALIZED_TRUNCATED'
             AND precision_loss = FALSE)
    )
);
~~~

**Intentional limitations of this illustrative schema:**

- In the `DATE_ONLY` state, only `business_local_date` is set and `event_at_utc` is absent; an extra constraint could enforce non-null date in that branch.
- `normalization_state=NORMALIZED_EXACT` confirms **representation standardization**. It does not guarantee clock accuracy or valid reference events.
- `source_precision` here is not enum-constrained; production can use a registry table governing values, versions, and compatibility.
- `LOCAL_WITH_ZONE` inputs are not DDL-constrained to require `source_zone_id`; parsers and completeness rules must enforce it so missing zones never become `NORMALIZED_EXACT`.
- `event_id` can repeat on retries. `ingest_id` is unique per receipt, not per logical event; run separate business-key/idempotency checks.
- `gateway_received_at` must never be substituted with source times when monitoring platform-controlled pipeline latency.

### 8.2. Data Profiling by State and Precision Loss

Assuming a month's standardized records sit in `standardized_events`, measure at the grain of **physical receipts**:

~~~sql
SELECT
    source_system,
    normalization_version,
    COUNT(*) AS receipts,
    COUNT(*) FILTER (
        WHERE normalization_state = 'NORMALIZED_EXACT'
    ) AS exact_normalization,
    COUNT(*) FILTER (
        WHERE normalization_state = 'NORMALIZED_TRUNCATED'
    ) AS truncated_precision,
    COUNT(*) FILTER (
        WHERE normalization_state = 'DATE_ONLY'
    ) AS date_only,
    COUNT(*) FILTER (
        WHERE normalization_state NOT IN (
            'NORMALIZED_EXACT',
            'NORMALIZED_TRUNCATED',
            'DATE_ONLY'
        )
    ) AS unresolved,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE normalization_state IN (
                'NORMALIZED_EXACT',
                'NORMALIZED_TRUNCATED'
            )
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS instant_resolution_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE normalization_state = 'NORMALIZED_EXACT'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE normalization_state IN (
                    'NORMALIZED_EXACT',
                    'NORMALIZED_TRUNCATED'
                )
            ), 0
        ), 2
    ) AS lossless_among_resolved_pct
FROM standardized_events
WHERE gateway_received_at >=
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND gateway_received_at <
      TIMESTAMPTZ '2026-12-01 00:00:00+07'
GROUP BY source_system, normalization_version
ORDER BY receipts DESC;
~~~

**Critical denominator points:**

- `instant_resolution_pct` = rows yielding a canonical instant / **total receipts in scope**. If a source legitimately sends `DATE_ONLY`, do not call the remainder "errors"; report by **contracted `input_kind`**.
- `lossless_among_resolved_pct` = rows standardized without precision reduction / **rows that resolved to an instant**. Never include `DATE_ONLY` rows in this denominator.
- `unresolved` aggregates zone, DST, unit, format, or infra failures; split by reason when investigating.
- A zero denominator produces `NULL` rather than fabricated 0%/100%.
- `COUNT(*)` counts **receipts**, not logical business events if brokers retry. For logical-event KPIs, deduplicate by confirmed key and define first-receipt vs. latest-version rules.

### 8.3. Detecting Which Sources Are Losing Precision

~~~sql
SELECT
    source_system,
    source_precision,
    COUNT(*) AS rows_in_group,
    COUNT(*) FILTER (
        WHERE precision_loss
    ) AS lossy_rows,
    COUNT(*) FILTER (
        WHERE normalization_state = 'UNKNOWN_ZONE'
    ) AS missing_zone_rows,
    COUNT(*) FILTER (
        WHERE normalization_state IN (
            'AMBIGUOUS_LOCAL_TIME',
            'NONEXISTENT_LOCAL_TIME'
        )
    ) AS dst_unresolved_rows
FROM standardized_events
GROUP BY source_system, source_precision
ORDER BY lossy_rows DESC, rows_in_group DESC;
~~~

If every event from one connector suddenly drops from microseconds to milliseconds after an ETL release, investigate the **normalization behavior change**. Conversely, if a source only ever emitted **SECOND** precision, do not blame the pipeline for "losing milliseconds" that never existed in the input.

### 8.4. Verifying Business Date Consistency

Assume `source_zone_id` was validated by the application against an allowed set. To avoid trusting an arbitrary free-text column, this example checks the **fixed policy for a Vietnam source**:

~~~sql
SELECT
    ingest_id,
    event_at_utc,
    business_local_date,
    (event_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS expected_business_date
FROM standardized_events
WHERE source_system = 'VN_ORDER'
  AND normalization_state IN (
      'NORMALIZED_EXACT', 'NORMALIZED_TRUNCATED'
  )
  AND business_local_date IS DISTINCT FROM
      (event_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
~~~

`IS DISTINCT FROM` catches missing `business_local_date` values too. The query assumes `VN_ORDER` is confirmed to use `Asia/Ho_Chi_Minh` dates; production should query a **versioned source/tenant zone registry** rather than inferring zones from source names.

## 9. Java 17+: Stateful Standardization Parser

Java's `java.time` clearly separates types:

- `Instant` for absolute instants.
- `OffsetDateTime` for offset-aware date-times.
- `LocalDateTime` for zoneless date-times.
- `LocalDate` for calendar dates.
- `ZoneId`/`ZoneRules` to check offset validity for a zone and DST gaps/overlaps.
- `ChronoUnit.MILLIS` for deliberate precision reduction via **truncation**.

### 9.1. Illustrative Standardizer

The following is a **single-file Java 17+ example**, explicitly dispatching by input kind rather than trying every parser. It requires a zone for local times and refuses to guess an offset during DST overlaps.

~~~java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.util.List;

enum TimeInputKind {
    OFFSET_DATETIME,
    LOCAL_WITH_ZONE,
    EPOCH_MILLIS,
    DATE_ONLY
}

enum NormalizationState {
    NORMALIZED_EXACT,
    NORMALIZED_TRUNCATED,
    DATE_ONLY,
    UNKNOWN_ZONE,
    AMBIGUOUS_LOCAL_TIME,
    NONEXISTENT_LOCAL_TIME,
    OFFSET_ZONE_CONFLICT,
    INVALID_INPUT
}

record RawTime(
        String rawValue,
        TimeInputKind kind,
        String sourceZoneId) {}

record NormalizedTime(
        NormalizationState state,
        Instant instant,
        LocalDate localDate,
        boolean precisionLoss,
        String reasonCode) {}

final class TimeNormalizer {
    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    static NormalizedTime normalize(
            RawTime input,
            boolean truncateToMillis) {

        if (input == null || blank(input.rawValue())
                || input.kind() == null) {
            return unresolved(
                    NormalizationState.INVALID_INPUT, "INPUT_MISSING");
        }

        ZoneId zone = null;
        if (!blank(input.sourceZoneId())) {
            try {
                zone = ZoneId.of(input.sourceZoneId());
            } catch (DateTimeException e) {
                return unresolved(
                        NormalizationState.UNKNOWN_ZONE, "ZONE_ID_INVALID");
            }
        }

        try {
            if (input.kind() == TimeInputKind.DATE_ONLY) {
                LocalDate date = LocalDate.parse(
                        input.rawValue(),
                        DateTimeFormatter.ISO_LOCAL_DATE);
                return new NormalizedTime(
                        NormalizationState.DATE_ONLY,
                        null, date, false, "CALENDAR_DATE_NOT_INSTANT");
            }

            Instant resolved;
            if (input.kind() == TimeInputKind.OFFSET_DATETIME) {
                OffsetDateTime value = OffsetDateTime.parse(
                        input.rawValue(),
                        DateTimeFormatter.ISO_OFFSET_DATE_TIME);

                if (zone != null) {
                    List<ZoneOffset> offsets = zone.getRules()
                            .getValidOffsets(value.toLocalDateTime());
                    if (!offsets.contains(value.getOffset())) {
                        return unresolved(
                                NormalizationState.OFFSET_ZONE_CONFLICT,
                                "OFFSET_NOT_VALID_FOR_DECLARED_ZONE");
                    }
                }
                resolved = value.toInstant();

            } else if (input.kind() == TimeInputKind.LOCAL_WITH_ZONE) {
                if (zone == null) {
                    return unresolved(
                            NormalizationState.UNKNOWN_ZONE,
                            "LOCAL_TIME_NEEDS_TRUSTED_ZONE");
                }
                LocalDateTime local = LocalDateTime.parse(
                        input.rawValue(),
                        DateTimeFormatter.ISO_LOCAL_DATE_TIME);
                List<ZoneOffset> offsets = zone.getRules()
                        .getValidOffsets(local);
                if (offsets.isEmpty()) {
                    return unresolved(
                            NormalizationState.NONEXISTENT_LOCAL_TIME,
                            "DST_GAP");
                }
                if (offsets.size() != 1) {
                    return unresolved(
                            NormalizationState.AMBIGUOUS_LOCAL_TIME,
                            "DST_OVERLAP");
                }
                resolved = local.toInstant(offsets.get(0));

            } else if (input.kind() == TimeInputKind.EPOCH_MILLIS) {
                // Enter this branch ONLY when schema confirms unit = ms.
                long millis = Long.parseLong(input.rawValue());
                resolved = Instant.ofEpochMilli(millis);
            } else {
                return unresolved(
                        NormalizationState.INVALID_INPUT,
                        "UNSUPPORTED_INPUT_KIND");
            }

            if (truncateToMillis) {
                Instant truncated =
                        resolved.truncatedTo(ChronoUnit.MILLIS);
                boolean loss = !truncated.equals(resolved);
                return new NormalizedTime(
                        loss
                                ? NormalizationState.NORMALIZED_TRUNCATED
                                : NormalizationState.NORMALIZED_EXACT,
                        truncated, null, loss,
                        loss ? "MICRO_OR_NANO_PART_DISCARDED"
                             : "MILLISECOND_PRECISION_ALREADY_FITS");
            }

            return new NormalizedTime(
                    NormalizationState.NORMALIZED_EXACT,
                    resolved, null, false, "INSTANT_RESOLVED");

        } catch (DateTimeException
                 | NumberFormatException e) {
            return unresolved(
                    NormalizationState.INVALID_INPUT, "PARSE_OR_RANGE_ERROR");
        }
    }

    private static NormalizedTime unresolved(
            NormalizationState state, String reason) {
        return new NormalizedTime(
                state, null, null, false, reason);
    }
}
~~~

**Guarantees of the example:**

1. `OFFSET_DATETIME` derives the instant from the **embedded offset**; if the source declares a zone ID, it checks whether that offset is valid for the zone at that local time.
2. `LOCAL_WITH_ZONE` requires exactly **one valid offset**; DST overlaps/gaps are never silently flattened.
3. `DATE_ONLY` keeps `LocalDate` and `instant=null`, never turning a calendar date into 00:00 UTC.
4. `EPOCH_MILLIS` uses `Instant.ofEpochMilli`, **never floating-point `double`**.
5. When reducing to milliseconds, `Instant.truncatedTo(MILLIS)` enforces **truncation** and sets `precisionLoss` only if sub-millisecond parts were actually discarded.
6. If input arrived at **second** precision, fitting into millisecond output still requires storing **`source_precision=SECOND` outside the function**. `NORMALIZED_EXACT` only means represented digits were not truncated—**not that the source clock measured milliseconds**.
7. On parse failure, instant is `null` with a reason code; never substitute `Instant.now()`.

**Important limitation:** the example omits `source_precision`, validated `source_zone_id`, `tzdb_version`, raw data, and `normalization_rule_version` from `NormalizedTime`. Production systems must persist all of these metadata fields. The code also does not verify **source clock accuracy** or parse other epoch units without schema confirmation. When unit is unspecified, the contract layer must return `UNKNOWN_EPOCH_UNIT` rather than assuming `EPOCH_MILLIS`.

### 9.2. Illustrative Invocation

~~~java
NormalizedTime a = TimeNormalizer.normalize(
        new RawTime(
                "2026-11-01T09:15:30.123456+07:00",
                TimeInputKind.OFFSET_DATETIME,
                "Asia/Ho_Chi_Minh"),
        true);

// a.state() = NORMALIZED_TRUNCATED
// a.instant() = 2026-11-01T02:15:30.123Z
// a.precisionLoss() = true

NormalizedTime b = TimeNormalizer.normalize(
        new RawTime(
                "2026-11-01T01:30:00",
                TimeInputKind.LOCAL_WITH_ZONE,
                "America/New_York"),
        false);

// b.state() = AMBIGUOUS_LOCAL_TIME
// b.instant() = null
~~~

### 9.3. Converting Instant to Local Date

When business logic needs a **date** in an evidenced zone:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant utc = Instant.parse("2026-11-01T18:30:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate = utc.atZone(businessZone).toLocalDate();

// businessDate = 2026-11-02
~~~

For multi-tenant data, derive the zone from **versioned tenant/business-unit configuration**, not the server's current timezone. If **settlement date** and **order creation date** carry distinct semantics, they need not share the same zone or instant milestone.

## 10. Regression Test Suite for Parsers and Transforms

### 10.1. Minimum Test Matrix

| Case | Input / Rule | Expected Outcome |
| --- | --- | --- |
| T01 | `2026-11-01T09:15:30.123+07:00` | UTC `2026-11-01T02:15:30.123Z`. |
| T02 | `2026-11-01T02:15:30.123Z` | Same instant as T01. |
| T03 | Local `2026-11-01T09:15:30.123`, zone `Asia/Ho_Chi_Minh` | Same instant as T01. |
| T04 | Same local time, missing zone | `UNKNOWN_ZONE`. |
| T05 | `2026-11-01T01:30:00` in New York | `AMBIGUOUS_LOCAL_TIME`. |
| T06 | `2026-03-08T02:30:00` in New York | `NONEXISTENT_LOCAL_TIME`. |
| T07 | `2026-11-01T01:30:00-04:00` in New York | UTC `05:30Z`. |
| T08 | `2026-11-01T01:30:00-05:00` in New York | UTC `06:30Z`; 1 hour after T07. |
| T09 | Offset `-06:00` with local `01:30` and New York zone on Nov 01 | `OFFSET_ZONE_CONFLICT`. |
| T10 | `2026-02-30T09:00:00Z` | `INVALID_INPUT`; do not coerce to Mar 02. |
| T11 | Date-only `2026-11-02` | Retain `LocalDate`, **no instant**. |
| T12 | Epoch `1000`, unit `milliseconds` | UTC `1970-01-01T00:00:01Z`. |
| T13 | Epoch `1000`, unit `seconds` | UTC `1970-01-01T00:16:40Z`. |
| T14 | Epoch `1000` lacking unit | `UNKNOWN_EPOCH_UNIT` per contract. |
| T15 | `09:15:30.123789` to milliseconds via truncate | `09:15:30.123`, loss `789µs`. |
| T16 | `09:15:30.123789` to milliseconds via round-nearest | `09:15:30.124`, differs from T15. |
| T17 | `23:59:59.999789` rounded to milliseconds | Can roll over to `00:00:00.000` **next day**. |
| T18 | Instant `2026-11-01T18:30:00Z` | Vietnam date `2026-11-02`, UTC date `2026-11-01`. |
| T19 | DST end day in New York, local-day filter | Start-to-next-day span can last **25 hours**. |
| T20 | Source has `SECOND` precision yet canonical shows `.000` | Keep `source_precision=SECOND`; do not claim millisecond measurement. |
| T21 | Same event ID received twice | Do not inflate logical-event denominator if rule measures business events; retain receipt counts. |
| T22 | Parser/zone registry unavailable | `CHECK_ERROR`; never treat timestamp as valid. |

### 10.2. Testing Ordering and Boundary Precision

Some transformations preserve **approximate time** while altering **event order**:

~~~text
Event A: 09:15:30.123400
Event B: 09:15:30.123800

Truncate millisecond -> both become 09:15:30.123
Round millisecond    -> A = 09:15:30.123, B = 09:15:30.124
~~~

When truncated, two events at **distinct instants** appear to happen at the **exact same millisecond**. That affects sorting, grouping, timestamp joins, and uniqueness if timestamps are used as keys.

**Never use rounded timestamps as unique keys**, unless the contract confirms that resolution and includes additional key components. Events need proper **event IDs / sequences / transaction IDs**; timestamps only support analysis and bounded ordering.

### 10.3. Cross-Source Contract Testing

To catch anomalies after pipeline upgrades:

- Source A switches from epoch seconds to milliseconds without renaming the field.
- Source B starts emitting `Z` instead of `+07:00` after a config update; compare **instants** rather than alerting merely because string formatting changed.
- Source C switches from microsecond to millisecond timestamps; `precision_loss` metrics shift.
- Source D replaces `America/New_York` with fixed `-05:00`; summer timestamps shift by an hour.
- An import file switches `dd/MM/yyyy` to `MM/dd/yyyy`, scrambling dates whenever both day and month are ≤12.
- JDBC/ORM reads `TIMESTAMPTZ` into `LocalDateTime` and writes it back under a different session timezone.
- Runtime tzdb upgrades alter historical/future zone rules; test impact whenever reproducibility matters.

Do not label every representation change an "error": if the instant is unchanged and the contract still holds, it may simply be a valid format change. Conversely, identical formatting with the wrong zone causes severe defects.

## 11. Evaluating Metrics on a Sample Dataset

Suppose in one day a system receives **10,000 physical receipts**, classified per input contract:

| `normalization_state` | Row Count | Interpretation |
| --- | ---: | --- |
| `NORMALIZED_EXACT` | 8,800 | Instant resolved, no precision truncated. |
| `NORMALIZED_TRUNCATED` | 500 | Instant resolved, precision reduced per policy. |
| `DATE_ONLY` | 200 | Valid calendar date, not an instant. |
| `UNKNOWN_ZONE` | 200 | Local time missing a trusted zone. |
| `AMBIGUOUS_LOCAL_TIME` | 100 | Local time in DST overlap. |
| `NONEXISTENT_LOCAL_TIME` | 50 | Local time in DST gap. |
| `UNKNOWN_EPOCH_UNIT` | 80 | Epoch missing unit. |
| `INVALID_INPUT` | 70 | Malformed, non-existent date, or out of range. |
| **Total** | **10,000** | Each row counted exactly once. |

### 11.1. Instant Resolution Coverage

\[
\text{Instant resolution coverage}
=\frac{8,800+500}{10,000}\times100\%
=93\%.
\]

This ratio covers **total physical receipts in scope**. It **does not imply** the remaining 7% are all bad data: the 200 `DATE_ONLY` rows can be completely valid for a business date field, yet **cannot measure instant-based SLAs**.

### 11.2. Lossless Rate Among Instant-Resolved Rows

\[
\text{Lossless among resolved}
=\frac{8,800}{8,800+500}\times100\%
\approx94.62\%.
\]

\[
\text{Lossy among resolved}
=\frac{500}{9,300}\times100\%
\approx5.38\%.
\]

**Do not add the 200 `DATE_ONLY` rows to the denominator** when measuring precision truncation among instants. When an input contract only requires `LocalDate`, lacking a timestamp is not transformation precision loss.

### 11.3. Unresolved Source Records

Rows **unresolved under the contract**:

\[
200+100+50+80+70=500,
\quad \text{unresolved rate}=5\%.
\]

In a financial system, 80 mis-scaled epoch timestamps can matter far more than 500 rows truncated from microseconds to milliseconds; prioritize severity by **business impact**, not raw row counts alone. To evaluate data quality per **logical event**, deduplicate retries via business keys and restate numerator/denominator at that grain.

### 11.4. KPIs You Must Not Infer From Parse Counts

- **Accuracy:** 9,300 parseable instants do not prove source clocks recorded true real-world times.
- **Timeliness:** measure event arrival/readiness against deadlines directly, rather than inferring from 93% resolution.
- **Consistency:** two systems with valid timestamps describing different actions are not contradictory.
- **Completeness:** if a source dropped 1,000 events altogether, none appear in the 10,000 receipts; reconcile manifests/sequences.
- **Uniqueness:** retries inflate raw receipts, so 10,000 receipts do not equal 10,000 logical events.
- **Validity:** date-only inputs can be valid for a date column yet invalid when the schema mandates an instant.

## 12. Pipeline Monitoring, Quarantine, and Recovery

### 12.1. Standardization Flow Preserving Raw Data

~~~mermaid
flowchart TD
    A[Receive raw timestamp + source metadata] --> B[Check input kind, unit, zone, precision]
    B --> C{Contract sufficient & valid parse?}
    C -->|No| D[INVALID_INPUT / UNKNOWN_UNIT / UNKNOWN_ZONE]
    C -->|Yes| E{Temporal kind?}
    E -->|DATE_ONLY| F[Keep LocalDate - no instant]
    E -->|Explicit offset or unit-declared epoch| G[Resolve instant]
    E -->|Local + trusted zone| H[Check DST gap/overlap]
    H -->|Ambiguous/non-existent| I[AMBIGUOUS / NONEXISTENT: quarantine]
    H -->|Single offset| G
    G --> J[Verify offset-zone & output precision]
    J --> K[UTC instant + loss flag + version]
    K --> L[Compute business local date via business zone]
    L --> M[Publish with status, run other DQ rules]
    F --> M
    D --> N[Investigate source & update contract]
    I --> N
    N --> O[Idempotent replay with evidence]
    O --> M
    M --> P[Monitor coverage, precision loss, timeliness]
~~~

If the parser, timezone registry, or metadata store fails, route to a **`CHECK_ERROR`** branch outside the simplified diagram: hold as unverified, never fabricate `event_at_utc`, and never publish as successfully standardized.

### 12.2. Recommended Dashboard Metrics

| Metric | Unit & Grouping Dimensions | Purpose |
| --- | --- | --- |
| `instant_resolution_pct` | % with instant / total by source, ingest date, input kind, version. | Detects format/zone shifts breaking UTC resolution. |
| `normalization_exact_pct` | % `NORMALIZED_EXACT` / eligible set. | Tracks lossless conversions. |
| `precision_loss_pct` | % `NORMALIZED_TRUNCATED` / resolved set, plus source/target precision. | Catches unexpected granularity drops post-deploy. |
| `unknown_zone_count` | Row count & samples by source/tenant. | Exposes missing or misconfigured zone metadata. |
| `dst_overlap_gap_count` | Row count by zone and date. | Separates DST transitions from malformed formats. |
| `offset_zone_conflict_count` | Row count & offset/zone pairs. | Detects sources emitting offsets invalid for the zone calendar. |
| `unknown_epoch_unit_count` | Row count by producer/schema version. | Prevents 1,000× epoch unit errors. |
| `invalid_date_format_count` | Parse errors & categories by source. | Tracks format drift or impossible dates. |
| `business_date_mismatch_count` | Rows whose canonical date differs from expected approved-zone date. | Prevents skewed daily KPIs. |
| `no_data / expected_event_gap` | Heartbeat, manifest, sequence, and expected event count. | Prevents fake 100% parse rates on zero arrivals. |
| `clock_skew_suspect_count` | Evaluated separately post-normalization. | Prevents equating valid UTC parsing with accurate clocks. |
| `reprocessing_outcome` | Remediated/unremediated error counts by version. | Tracks reproducible recovery. |

Set alerts per **window and source**, not just overall rates. For example, a connector with 90 out of 100 rows `UNKNOWN_ZONE` poses severe risk even if 10 million system-wide rows keep the aggregate percentage tiny.

### 12.3. Investigation and Recovery

When format/zone/precision failures spike:

1. **Isolate scope:** tenant, source, producer version, field, parser version, deployment time, and event/ingest window.
2. **Preserve raw** and metadata: raw string, offset/zone, epoch unit, source precision, ingest ID, event ID, run ID.
3. **Verify source contract:** is it offset datetime, local time, date-only, or epoch? Who owns assigning the zone?
4. **Separate syntax from semantics:** non-existent dates, missing zones, DST overlaps/gaps, valid syntax with clock skew, or output precision reduction.
5. **Assess downstream impact:** wrong KPI dates, CDC windows, point-in-time joins, event order, timeliness, and idempotency.
6. **Fix at source or transform**, publish a new rule version, and test **edge cases**, never swapping raw timestamps for ingestion time to boost pass rates.
7. **Idempotent replay** keyed by business key/snapshot; never duplicate events or overwrite newer corrections with stale records.
8. **Measure before/after** on the same scope; record evidence, sign off incident closure, and continue monitoring affected sources.

### 12.4. Versioning Across Timezone Rule or Parser Updates

Systems should record:

~~~text
normalization_rule_id
normalization_rule_version
raw_time_value
input_kind / source_format / epoch_unit
source_zone_id / original_offset
source_precision / stored_precision / rounding_policy
relevant tzdb_version or runtime version
normalized_instant / business_date / state / reason
as_of / snapshot_id / run_id / evidence_ref
~~~

When a country changes timezone rules, or a parser is patched to catch DST gaps it previously missed, historical records may need **re-evaluation**. Never erase old version trails; record new results and affected scopes, particularly for financial reconciliations or daily reporting.

## 13. Common Design Mistakes

| Mistake | Harm | How to Avoid |
| --- | --- | --- |
| Using server zone to parse all local times. | Wrong instants for sources in other regions. | Per-source/tenant zone contract; `UNKNOWN_ZONE` when absent. |
| Turning local time into UTC by appending `Z`. | Shifts times by hours without proper conversion. | Resolve via offset/zone first, then emit UTC. |
| Storing only `TIMESTAMPTZ` thinking original zone is kept. | Loses offset/zone evidence and source business calendar. | Store raw, zone ID, and offset separately. |
| Assuming `-05:00` is always New York's offset. | Off by 1 hour during summer. | Evaluate zone rules for the **specific date**. |
| Parsing DST overlap local time with default offset. | Picks one of two instants without evidence. | `AMBIGUOUS_LOCAL_TIME` or versioned disambiguation policy. |
| Advancing DST-gap local time to the next hour. | Silently alters source history. | `NONEXISTENT_LOCAL_TIME`; ask source to verify. |
| Guessing epoch unit by digit count. | Confuses seconds/milliseconds, corrupting years and SLAs. | Schema declares explicit unit and epoch; validate ranges. |
| Converting high-precision epochs via unverified `double`. | Loses sub-second precision due to floating point. | Use integer/`BigDecimal` appropriately; check DB/JDBC. |
| Treating `.000` timestamps as millisecond-accurate sources. | Reports fake accuracy/precision. | Keep `source_precision` independent of storage precision. |
| Conflating rounding and truncation. | Alters timestamps, event ordering, and dates. | Version precision policy and test boundary thresholds. |
| Comparing two sources' `LocalDateTime` as instants. | Different-zone local times falsely match or mismatch by environment. | Standardize instants prior to comparison. |
| Using session-dependent `event_at_utc::date`. | Reporting dates vary across environments. | Convert explicitly to the **business zone**, then cast to `DATE`. |
| Treating `DATE_ONLY` as 00:00 UTC. | Fabricates instants, distorting batches and SLAs. | Keep `LocalDate`; build **zoned day bounds** only for scoped filtering. |
| Using `BETWEEN` for end-of-day timestamps. | Drops microseconds or double-counts boundaries. | Half-open intervals `[start,end)`. |
| Overwriting `event_at_raw` with normalized instant. | Blocks auditing and parser fixes. | Preserve raw and normalization version. |
| Concluding timeliness PASS from parse success. | Source clocks may lag or pipelines may arrive late. | Measure clock trust and SLAs **separately**. |
| Reporting metrics only on parsed rows. | Hides all zone/format errors from denominators. | Count total inputs, unresolved states, and KPI coverage. |
| Using rounded timestamps as unique keys. | Merges distinct events in the same bucket. | Authoritative business/sequence keys and separate uniqueness rules. |
| Backfilling without versions/event keys. | Corrupts old timestamps or duplicates records. | Idempotent replay with lineage and rule versions. |

## 14. Practice Exercises

### Scenario A: Multi-Source Standardization

A pipeline receives the following inputs. For local times, use a zone only when explicitly given in the table. For epochs, the unit must be confirmed by the contract. Outputs should provide `event_at_utc` when an instant is resolvable and `business_local_date` in `Asia/Ho_Chi_Minh`.

| ID | Raw Input | Input Kind / Metadata |
| --- | --- | --- |
| A | `2026-11-01T09:15:30.123+07:00` | OFFSET_DATETIME |
| B | `2026-11-01T02:15:30.123Z` | OFFSET_DATETIME |
| C | `2026-11-01T09:15:30.123` | LOCAL_WITH_ZONE, `Asia/Ho_Chi_Minh` |
| D | `2026-11-01T09:15:30.123` | LOCAL_WITH_ZONE, unknown zone |
| E | `2026-11-01T01:30:00` | LOCAL_WITH_ZONE, `America/New_York` |
| F | `2026-03-08T02:30:00` | LOCAL_WITH_ZONE, `America/New_York` |
| G | `2026-11-01T01:30:00-04:00` | OFFSET_DATETIME, `America/New_York` |
| H | `2026-11-01T01:30:00-05:00` | OFFSET_DATETIME, `America/New_York` |
| I | `2026-11-01T01:30:00-06:00` | OFFSET_DATETIME, `America/New_York` |
| J | `2026-11-02` | DATE_ONLY |
| K | `1000` | EPOCH_MILLIS |
| L | `1000` | Epoch unit absent from schema |

**Questions:**

1. Do A/B/C share the same instant? Write the UTC instant.
2. Which three unresolvable states apply to D, E, and F? Why do they differ?
3. Do G and H share the same instant? How far apart are they? Can I be considered valid for New York?
4. Is J an instant at 00:00 UTC? If filtering for that Vietnam business day, what time interval must be constructed?
5. How do K and L differ in epoch-conversion reliability?
6. If A is stored as `2026-11-01T02:15:30.123Z` and its business local date is recorded in `Asia/Ho_Chi_Minh`, what date must be recorded?
7. Why can't we conclude all successfully parsed values come from accurate clocks?

### Scenario B: Computing Standardization Metrics

A pipeline receives **2,000 physical receipts**, classified as follows:

| State | Row Count |
| --- | ---: |
| `NORMALIZED_EXACT` | 1,680 |
| `NORMALIZED_TRUNCATED` | 120 |
| `DATE_ONLY` | 80 |
| `UNKNOWN_ZONE` | 60 |
| `AMBIGUOUS_LOCAL_TIME` | 20 |
| `NONEXISTENT_LOCAL_TIME` | 10 |
| `UNKNOWN_EPOCH_UNIT` | 20 |
| `INVALID_INPUT` | 10 |
| **Total** | **2,000** |

**Questions:**

1. How many rows resolve to an instant, and what percentage of the 2,000 receipts is that?
2. Among instant-resolved rows, what percentages are **lossless** and **precision-truncated**?
3. How many rows are unresolved under the contract? Should the 80 `DATE_ONLY` rows be lumped into that group?
4. If a new source begins emitting second-precision timestamps instead of microseconds, which metric detects the change?
5. If rows were resent multiple times, is using 2,000 as the business event count accurate?
6. If `23:59:59.999789` is rounded to milliseconds, can it change dates? What is the impact on `[start,end)` batches?

### Suggested Answers

**Scenario A**

1. **Yes**, A/B/C share instant `2026-11-01T02:15:30.123Z` provided C's zone is confirmed by the source.
2. D is `UNKNOWN_ZONE`; E is `AMBIGUOUS_LOCAL_TIME` because 01:30 in New York has two valid offsets on the DST fall-back day; F is `NONEXISTENT_LOCAL_TIME` because 02:30 never occurs in New York on the DST spring-forward day.
3. G = `2026-11-01T05:30:00Z`, H = `2026-11-01T06:30:00Z`, **1 hour** apart. I has offset `-06:00`, which **conflicts** with New York rules at 01:30 on that date, yielding `OFFSET_ZONE_CONFLICT`.
4. J is a **calendar date**, not an instant. To filter Nov 02 in Vietnam, use **[2026-11-02 00:00+07, 2026-11-03 00:00+07)** for Vietnam-day events without claiming J itself occurred at midnight.
5. K has explicit unit `milliseconds` → `1970-01-01T00:00:01Z`. L lacks unit → `UNKNOWN_EPOCH_UNIT`; do not guess from 1000.
6. A falls on **2026-11-01** in Vietnam. Business dates are never taken from UTC dates if the goal is the Vietnam source's local day.
7. A syntactically valid/resolvable instant can still have **clock skew**, wrong field attribution, or reflect an event that actually happened at another time.

**Scenario B**

1. **1,800** rows have instants (`1,680+120`), representing `1,800/2,000 = **90%**`.
2. Lossless among resolved = `1,680/1,800 ≈ **93.33%**`; truncated = `120/1,800 ≈ **6.67%**`.
3. Unresolved due to errors/missing metadata: **120 rows** (`60+20+10+20+10`). The **80 `DATE_ONLY`** rows may be completely valid calendar dates and must be reported **separately**. If the field contract mandates an instant, `DATE_ONLY` is a **field-contract mismatch**, not a parse failure.
4. Monitor `source_precision` distributions by source/schema version, alongside `NORMALIZED_TRUNCATED`/`precision_loss` rates and actual input granularity. Second-precision inputs have no microseconds to "lose" during standardization, potentially lowering truncation counts even though the source carries less detail.
5. **No.** 2,000 is the **physical receipt count**; if retries exist, logical-event metrics require deduplicating by an authoritative business key while tracking replays separately.
6. **Yes.** Rounding `23:59:59.999789` to milliseconds produces **00:00:00.000 the next day**, shifting the event to the next batch window or distorting daily KPI attribution. Lock down precision policies, compare at appropriate granularity, and test boundaries.

## Key Takeaways

- **Temporal standardization is more than converting strings to UTC:** you must understand **field semantics, offsets/zones, value kinds, epoch units, resolution, precision policies, and business dates**.
- **Instants, local date-times, local dates, and durations are distinct.** Date-only values must never be silently turned into 00:00 UTC timestamps.
- Resolve UTC instants only with **explicit offsets or trusted zones** and proper DST checks. DST overlaps/gaps and offset-zone conflicts require dedicated states.
- **Source resolution differs from column width.** Appending `.000` does not mean a device measured milliseconds; truncation and rounding yield different results.
- **Preserve raw + canonical + zone/offset + precision + normalization version** to audit, re-parse, and replay safely.
- Use PostgreSQL `TIMESTAMPTZ`/`AT TIME ZONE` and Java `Instant`/`ZoneRules` with proper semantics; derive business dates from **approved zones**, independent of server timezone.
- Report `instant_resolution_pct`, `precision_loss_pct`, and per-category parse/zone/DST/epoch errors with **explicit numerators, denominators, sources, and versions**; never treat empty data as PASS.
- In `DATA_QUALITY`, standardization works alongside **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, pipeline monitoring, anomaly detection, and error handling focused on **preserving evidence, fixing root causes, and replaying idempotently**.
