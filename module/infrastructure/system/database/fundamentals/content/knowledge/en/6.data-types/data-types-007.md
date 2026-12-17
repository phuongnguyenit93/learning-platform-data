# Dates, Times, Instants, and Time Zones

A customer in Hanoi books an appointment for **10:00 on 15/01/2026**, while a staff member in London opens the same appointment in the system. Both need to see the **exact same real-world event**, though the local clock times displayed to each will differ. Conversely, a store rule stating "opens at 09:00 every day" makes **09:00** a recurring local clock time, not a single fixed UTC instant across all days.

That is why databases must distinguish **calendar date**, **local time of day**, **local date-time**, **absolute instant**, **UTC offset**, and **regional time zone**. Picking the wrong data type leads to shifted appointments, revenue reports attributed to the wrong day, incorrect expiration deadlines, or bugs when countries change Daylight Saving Time rules.

This lesson belongs to the **Data Types** chapter of the **DATABASE_FUNDAMENTALS** module. These concepts bridge table and constraint design with SQL, transactions, index queries, application integration, and data warehouse reporting.

After this lesson, you will be able to:

- Classify business requirements to choose **`DATE`**, **`TIME`**, **timezone-less timestamps**, or **timestamps representing absolute instants**.
- Distinguish **UTC**, an offset like `+07:00`, and a time zone identifier like `Asia/Ho_Chi_Minh` or `America/New_York`.
- Explain why *Daylight Saving Time* (DST) creates **non-existent hours** and **repeated hours**.
- Write queries that filter and aggregate by local day while keeping predicates index-friendly.
- Recognize differences among PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite regarding date-time types.

## 1. Six Concepts That Cannot Be Used Interchangeably

| Concept | Question Answered | Example | Typical Use Case |
| --- | --- | --- | --- |
| **Calendar date** | **Which day** on the calendar? | `2026-01-15` | Birthdays, public holidays, calendar due dates. |
| **Local time** | What **time on the clock**? | `09:00:00` | Daily opening hours, recurring class start times. |
| **Local date-time** (*wall time*) | What **date and time on a local clock**? | `2026-01-15 10:00:00` | Scheduled appointment at a venue; calendar picker input. |
| **Instant** | **At what point on the timeline** did it happen? | `2026-01-15T03:00:00Z` | Payment time, record creation time, session expiration. |
| **UTC offset** | How far does local time differ from UTC **at that moment**? | `+07:00`, `-05:00` | Interpreting offset timestamps, API payloads. |
| **Time zone** | **Which set of time rules** applies where and when? | `Asia/Ho_Chi_Minh` | Appointments, work schedules, DST and historical conversions. |

For example, **10:00 on 15/01/2026** in Vietnam (UTC+07:00) corresponds to:

```text
Local time:     2026-01-15 10:00:00
Zone:           Asia/Ho_Chi_Minh
Offset that day:+07:00
UTC instant:    2026-01-15T03:00:00Z
```

The strings `2026-01-15T10:00:00+07:00` and `2026-01-15T03:00:00Z` represent the **same instant**, expressed differently.

By contrast, `2026-01-15 10:00:00` alone is **not enough** to pinpoint an instant: you also need the time zone or offset and the regional rules.

## 2. Distinguishing Calendars, Clocks, and the Timeline

Imagine a single **UTC timeline**; every completed event occupies one point on that line. Users in different regions view **that same point** through their local clocks and calendar dates.

```mermaid
flowchart LR
    A["10:00, 15/01/2026<br/>Asia/Ho_Chi_Minh"] --> C["Instant<br/>2026-01-15T03:00:00Z"]
    B["03:00, 15/01/2026<br/>UTC"] --> C
    C --> D[("Instant stored<br/>in the DB")]
    D --> E["Displayed in the<br/>viewer's time zone"]
```

When designing, distinguish three needs:

1. **Recording a past event:** "when was the order paid?" This is an **instant**; the value must denote a single point in time.
2. **Recording a schedule rule:** "the store opens at 09:00 Monday through Friday in Hanoi." This is **local time + schedule rule + zone**, not a single instant.
3. **Recording a timeless date:** "born on 15/01/2000." This is a **calendar date**; converting through UTC can shift the birth date if a time and zone are accidentally attached.

A good temporal value carries the **right semantics from the outset**. Dumping everything into timestamps and patching it later forces applications to guess what a time originally meant.

## 3. How Do UTC, Offsets, and Regional Time Zones Differ?

**UTC** (Coordinated Universal Time) is the standard shared time reference across systems. The `Z` suffix in a timestamp string denotes **UTC (offset +00:00)**.

An **offset** is the difference between a local clock and UTC at a specific instant. For example:

- `2026-01-15T10:00:00+07:00` is **03:00 UTC**.
- `2026-01-15T10:00:00-05:00` is **15:00 UTC**.
- `2026-01-15T10:00:00Z` is **10:00 UTC**.

All three strings show **10:00**, yet they are not the same instant because their offsets differ.

A **regional time zone** like `America/New_York` or `Europe/London` stores **rules**: a region can change its offset over time due to historical laws or DST. For New York alone:

| Local Time in New York | Offset Under 2026 Rules | Corresponding UTC |
| --- | --- | --- |
| `2026-01-15 10:00` | `-05:00` | `2026-01-15T15:00:00Z` |
| `2026-07-15 10:00` | `-04:00` | `2026-07-15T14:00:00Z` |

Therefore:

- **`+07:00` is an offset**, not a regional time zone name.
- **`Asia/Ho_Chi_Minh` is a zone identifier** in the IANA time zone database; on the example dates, it has offset `+07:00`.
- **`America/New_York` is not equivalent to `-05:00` year-round**, because during part of the year its offset is `-04:00`.
- Abbreviations like `CST` or `IST` are ambiguous across regions. In long-lived interchange data, prefer full zone IDs when **local rules** must be preserved.

An offset inside a timestamp string can pinpoint an instant, yet it **is insufficient to compute local clock rules for a city on future dates**.

## 4. Daylight Saving Time (DST): Non-Existent Hours and Repeated Hours

Some regions shift clocks seasonally. On transition days, **a local day may not be 24 hours long**.

### 4.1. Non-Existent Time (*Gap*)

Under 2026 DST rules for `America/New_York`, on **08/03/2026** the clock jumps from **01:59:59** straight to **03:00:00**. Thus:

```text
2026-03-08 01:30 in New York  → exists
2026-03-08 02:30 in New York  → DOES NOT exist
2026-03-08 03:30 in New York  → exists
```

If a user schedules `02:30` on that date, the system **cannot directly map** that local time to a valid instant under the region's rules. Time libraries or DBMSs may raise an error, shift the hour, or apply a default policy; applications must define and test this behavior explicitly.

### 4.2. Repeated Time (*Overlap*)

On **01/11/2026**, New York falls back from daylight time to standard time. Then **01:30** occurs **twice**:

```text
2026-11-01 01:30 -04:00 → 2026-11-01T05:30:00Z
2026-11-01 01:30 -05:00 → 2026-11-01T06:30:00Z
```

Two instants **one hour apart** display the exact same `01:30` on local clocks. Storing only `2026-11-01 01:30:00` plus `America/New_York` requires an additional **first/second occurrence policy** (or chosen offset) to resolve a unique instant.

### 4.3. Why Does This Matter for Schedule Design?

- **Past events:** store the resolved instant; optionally store the zone ID to display in the user's context.
- **Future appointments:** store user-chosen local date-time, zone ID, and DST resolution policy; once locked to an instant, optionally store the resolved instant too.
- **Recurring schedule "09:00 every Monday":** keep **09:00 + calendar rule + zone ID**. Merely adding 7 × 24 hours to an instant every week shifts the displayed local time across DST boundaries.

Time zone policies can also change by government decree. Future-scheduling applications need a plan to maintain/update the **time zone database (tzdb)** and decide whether to recompute future event instants when rules change.

## 5. SQL Data Types for Date and Time

In relational DBMSs, common type names include:

| Type or Type Group | Intended Semantics | What to Store | Notes |
| --- | --- | --- | --- |
| `DATE` | Calendar date, no time part. | Birthdays, public holidays. | Do not implicitly attach `00:00 UTC`. |
| `TIME` | Time of day, typically without date. | Store opening time `09:00`. | Insufficient to determine an instant or elapsed seconds. |
| `TIMESTAMP` / `DATETIME` without time zone | Local date-time pair, lacks zone info. | `2026-01-15 10:00:00` in a booking calendar. | Easily misread if services guess the zone. |
| Timestamp with time zone / instant type | An instant convertible between UTC and local time. | Payment timestamp, `created_at`. | Semantics and storage vary by DBMS; type name does not guarantee keeping the zone ID. |
| `INTERVAL` / duration type | Time difference or span to apply. | `30 minutes`, `1 month`. | "One month" has no fixed length in seconds. |

**Specifically in PostgreSQL:**

- `TIMESTAMP WITHOUT TIME ZONE` (shortened to `TIMESTAMP`) stores a **zone-less date and time**.
- `TIMESTAMP WITH TIME ZONE` (shortened to `TIMESTAMPTZ`) stores an absolute instant that displays in **the connection session's time zone**; it **does not retain the input zone ID**.
- `DATE` and `TIME WITHOUT TIME ZONE` fit calendar/clock data that does not represent an instant.
- `INTERVAL` represents spans containing months, days, and smaller units; adding it to timestamps requires attention to calendar and DST rules.

Never read `TIMESTAMP WITH TIME ZONE` and assume PostgreSQL remembers `America/New_York` for an event. If the business needs to know **which zone the user picked**, store that zone ID in a **separate column**.

## 6. Schema Design Examples: Matching Types to Business Semantics

A booking app often needs to manage both scheduled events and opening-hour rules.

### 6.1. One-Time Events with Resolved Instants

PostgreSQL example:

```sql
CREATE TABLE appointments (
    appointment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    starts_at      TIMESTAMPTZ NOT NULL,
    ends_at        TIMESTAMPTZ NOT NULL,
    display_zone   TEXT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_appointment_time CHECK (ends_at > starts_at)
);
```

Explanation:

- `starts_at` and `ends_at` are **two instants**, needed for chronological ordering, reminders, and comparing real elapsed time.
- `display_zone` holds an IANA ID like `Asia/Ho_Chi_Minh` to render back in the business-intended zone. `TEXT NOT NULL` **does not validate** zone IDs on its own; application or validation logic must check valid IDs.
- `created_at` is an instant recording row creation time.
- `CHECK (ends_at > starts_at)` ensures end follows start; it does not check staff availability or overlapping appointments across rows.

Sample insert:

```sql
INSERT INTO appointments (starts_at, ends_at, display_zone)
VALUES (
    TIMESTAMPTZ '2026-01-15 10:00:00+07:00',
    TIMESTAMPTZ '2026-01-15 11:00:00+07:00',
    'Asia/Ho_Chi_Minh'
);
```

`10:00 +07:00` on 15/01/2026 is `03:00Z`. In PostgreSQL, querying from a session set to another time zone displays a different clock time, yet `starts_at` still denotes the exact same instant.

### 6.2. Weekly Recurring Opening Hours

```sql
CREATE TABLE weekly_opening_hours (
    location_id BIGINT NOT NULL,
    iso_weekday SMALLINT NOT NULL CHECK (iso_weekday BETWEEN 1 AND 7),
    opens_at    TIME NOT NULL,
    closes_at   TIME NOT NULL,
    zone_id     TEXT NOT NULL,
    PRIMARY KEY (location_id, iso_weekday, opens_at)
);
```

Example convention: `iso_weekday = 1` is Monday, `7` is Sunday. Each row is a **local clock** and **zone** rule, not a specific UTC instant. If a store stays open past midnight, model an **end day** or overnight shift rule explicitly; you cannot assume `closes_at > opens_at` holds in all cases.

### 6.3. How Should Birthdays Be Stored?

A birthday like `1999-12-31` should use **`DATE`** when only a calendar date is needed. Storing `1999-12-31T00:00:00Z` and rendering it in a negative-offset zone can display **December 30** even though the stated birthday is December 31.

**Type selection rule:** Decide whether the data represents **a calendar date**, **a local clock rule**, or **an instant**, and then choose the matching DBMS type.

## 7. Time Conversion in PostgreSQL

PostgreSQL provides the `AT TIME ZONE` operator. Its behavior depends on the **left-hand operand's type**:

1. `TIMESTAMP WITHOUT TIME ZONE AT TIME ZONE zone`: **interprets** a local date-time in that zone to produce a `TIMESTAMPTZ`.
2. `TIMESTAMPTZ AT TIME ZONE zone`: **renders** an instant onto that zone's clock, returning `TIMESTAMP WITHOUT TIME ZONE`.

Example:

```sql
-- 10:00 in Hanoi -> corresponding instant.
SELECT TIMESTAMP '2026-01-15 10:00:00'
       AT TIME ZONE 'Asia/Ho_Chi_Minh' AS starts_at;

-- Same instant displayed on Hanoi's clock.
SELECT TIMESTAMPTZ '2026-01-15 03:00:00+00'
       AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_time;
-- local_time value: 2026-01-15 10:00:00 (zone-less).
```

Two strings with different offsets can be tested for representing the same instant:

```sql
SELECT
    TIMESTAMPTZ '2026-01-15 10:00:00+07:00'
    = TIMESTAMPTZ '2026-01-15 03:00:00+00:00'
    AS same_instant;
-- true
```

When formatting `TIMESTAMPTZ` as text, PostgreSQL **displays the offset of the session's `TimeZone` setting**, even though the instant is unchanged. Display output alone does not prove the DBMS stored the user's original zone string.

**Important note:** Casting a zone-less date-time string to `TIMESTAMPTZ` **without an offset or zone ID** makes PostgreSQL interpret it using the session's `TimeZone`. With connection pools, implicit dependence on session state easily causes bugs. Pass timestamps with explicit types and offsets/zones resolved at the application layer.

## 8. Filtering by Local Day Correctly and Efficiently

Suppose a system stores `occurred_at` as `TIMESTAMPTZ` and management wants **all transactions on 15/12/2026 in Vietnam time**.

### 8.1. Mistake: Treating a UTC Day as the Local Day

```sql
-- DOES NOT satisfy the Vietnam-day requirement:
-- these UTC bounds define a UTC day, not a local day.
SELECT COUNT(*)
FROM payments
WHERE occurred_at >= TIMESTAMPTZ '2026-12-15 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-16 00:00:00+00';
```

A Vietnam day begins at **17:00 UTC on the previous day** (at UTC+07). Using UTC midnight drops early-morning Vietnam transactions and pulls in transactions from the next Vietnam day.

### 8.2. Correct: Convert Both Local Day Boundaries to Instants

Assuming `payments(payment_id, occurred_at, amount)` exists with `occurred_at` as `TIMESTAMPTZ`:

```sql
-- PostgreSQL: [start of day, start of next day) in Hanoi time.
SELECT COUNT(*) AS payment_count
FROM payments
WHERE occurred_at >= (
    TIMESTAMP '2026-12-15 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-12-16 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

The two boundaries correspond to:

```text
Start: 2026-12-14T17:00:00Z   (inclusive)
End:   2026-12-15T17:00:00Z   (exclusive)
```

This is a **half-open interval `[start, end)`**, generally safer than `BETWEEN` for timestamps:

- Transactions at exactly **00:00 on the start date** are included.
- Transactions at exactly **00:00 on the next day** belong to the next day.
- Avoids writing "23:59:59.999999…" and guessing the type's sub-second precision.

**Important with DST:** When filtering a day in New York, compute **both local midnight instants** and convert each to an instant. A DST transition day can last **23 or 25 hours**, so **never** blindly add `24 hours` to the start instant to get the next day's boundary.

### 8.3. Keeping Filter Predicates Index-Friendly

Example:

```sql
CREATE INDEX idx_payments_occurred_at ON payments (occurred_at);
```

When the condition compares `occurred_at` directly against two instant boundaries:

```sql
WHERE occurred_at >= :start_instant
  AND occurred_at <  :end_instant
```

the DBMS **has the opportunity** to use the index on `occurred_at` if the planner finds it beneficial. `:start_instant` and `:end_instant` are **data-access placeholders**; exact binding syntax depends on your driver.

Conversely, applying a function to **each row**:

```sql
-- Semantically right for local day if expression and zone are accurate,
-- yet may prevent using a regular index on occurred_at.
WHERE (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
      = DATE '2026-12-15'
```

may force evaluating the expression across many rows rather than using the `occurred_at` index directly. Some DBMSs support expression indexes or special optimizations, so inspect execution plans rather than assuming every case causes a full table scan.

### 8.4. Grouping Reports by Local Day

```sql
SELECT (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
           AS local_business_date,
       COUNT(*) AS payments_count,
       SUM(amount) AS total_amount
FROM payments
GROUP BY local_business_date
ORDER BY local_business_date;
```

This groups by day **on Vietnam's clock**, not UTC day. If a report spans multiple regions, determine the time zone of **each region or store** instead of silently grouping everything by the server's time zone.

## 9. Absolute Durations vs. Calendar Arithmetic Are Different Problems

Everyday phrasing like "one day later" has two meanings:

- **Exactly 24 elapsed hours:** a fixed **duration** (86,400 seconds in standard application timekeeping, setting aside special leap-second policies).
- **Same clock time on the next calendar day:** a **calendar period** in the chosen time zone. Across DST, elapsed time can be 23 or 25 hours.

Consider a class held at **09:00 daily in New York**: keeping `09:00` local across a DST change means the UTC instant **shifts by one hour** compared to the prior day. Simply adding `24 hours` to the previous instant shifts local class time to 10:00 or 08:00 across DST.

Similarly:

- **"In 30 minutes"** is usually a duration from an instant.
- **"In 1 month"** is calendar math: months have 28, 29, 30, or 31 days; define rules when the target month is shorter (e.g., from the 31st).
- **"End of December 31"** requires defining the zone and whether users mean up to midnight of Jan 1 or another cutoff.
- **"Due in 7 business days"** requires work calendars and holidays; adding `7 × 24 hours` will not satisfy it.

In PostgreSQL, adding `INTERVAL '1 day'` vs. `INTERVAL '24 hours'` to `TIMESTAMPTZ` **can yield different instants** across DST depending on session `TimeZone`. Pick units and arithmetic based on **business semantics**, not shorter syntax.

## 10. DBMS Differences for Date-Time Types

Identical type names do not guarantee identical semantics. Use this table as a guide to **consult product and version docs**:

| DBMS | Common Types / Mechanisms | Key Considerations |
| --- | --- | --- |
| **PostgreSQL** | `DATE`, `TIME`, `TIMESTAMP`, `TIMESTAMPTZ`, `INTERVAL`; `AT TIME ZONE`. | `TIMESTAMPTZ` represents instants; formatted in session time zone, does not retain input zone ID. |
| **MySQL** | `DATE`, `TIME`, `DATETIME`, `TIMESTAMP`; `CONVERT_TZ`. | `TIMESTAMP` typically converts between session time zone and UTC on write/read; `DATETIME` stores date-time as given without automatic conversion. Ranges and time zone tables depend on version/config. |
| **SQL Server** | `date`, `time`, `datetime2`, `datetimeoffset`; `AT TIME ZONE`. | `datetimeoffset` stores date-time plus **offset**, not an IANA zone ID. `AT TIME ZONE` relies on environment-supported zone names. |
| **Oracle Database** | `DATE`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, `TIMESTAMP WITH LOCAL TIME ZONE`. | Oracle's `DATE` includes hours/minutes/seconds; the two timezone-aware timestamp types differ in storage/display behavior. |
| **SQLite** | Often uses `TEXT`, `REAL`, or `INTEGER` to represent time; has date/time functions. | Lacks a native column type directly equivalent to PostgreSQL `TIMESTAMPTZ`; applications must define storage conventions, formats, and conversions. |

Notes when migrating across DBMSs:

1. **Never translate types by name alone.** Oracle `DATE` is not equivalent to PostgreSQL `DATE`.
2. **Verify precision and ranges.** Sub-second digits, min/max bounds, and rounding differ.
3. **Check session time zones.** Drivers, connection pools, and servers may choose different defaults.
4. **Verify named-zone support.** Time zone tables and DST rules may depend on OS/DBMS data.
5. **Test boundary cases**: midnights, month ends, Feb 29, DST transitions, and cross-zone date rollovers.

ORMs and drivers also map `TIMESTAMP` differently into programming-language objects. For instance, **JavaScript `Date`** represents an instant, whereas a "birth date" should only be a calendar date; turning `DATE` into an instant can cause off-by-one day shifts.

## 11. Date-Time Formatting in APIs and Applications

Explicit formats eliminate ambiguity between frontend, backend, and DBMS.

### 11.1. Unambiguous vs. Ambiguous Strings

```text
2026-01-15                     # Calendar date, no time component.
2026-01-15T10:00:00+07:00      # Date-time + offset: defines an instant.
2026-01-15T03:00:00Z           # Same instant in UTC.
2026-01-15T10:00:00            # Date-time without zone: insufficient to know instant.
15/01/2026 10:00               # Friendly to Vietnamese readers, unsuitable
                               # as a default machine interchange format.
```

For instant timestamps, APIs typically use **RFC 3339 / ISO 8601** strings with **`Z` or an explicit offset**. For date-only values, use `YYYY-MM-DD` and interpret as a **calendar date** without attaching a time zone.

When receiving a future appointment from a user, a payload can separate:

```json
{
  "localDateTime": "2026-01-15T10:00:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

The backend validates the zone ID and DST rules, resolves the instant, and stores whatever is needed to reconstruct original intent. When transmitting a resolved event:

```json
{
  "startsAt": "2026-01-15T03:00:00Z",
  "displayZone": "Asia/Ho_Chi_Minh"
}
```

These two payloads handle **two distinct steps**: going from local clock intent to an instant, and exchanging a resolved instant.

### 11.2. Unix Timestamps: Seconds or Milliseconds?

A Unix timestamp counts seconds elapsed since **1970-01-01T00:00:00Z** under POSIX/Unix time conventions. APIs also use **milliseconds**. Confusing the two units creates a **1,000×** error.

- Specify seconds vs. milliseconds in field names or API docs, e.g., `createdAtEpochSeconds` vs. `createdAtEpochMillis`.
- Unix timestamps carry neither zone names nor local calendar rules.
- If microsecond/nanosecond precision is required, verify whether storage and drivers preserve it.
- Never guess units from digit length; the data contract must explicitly specify the unit.

## 12. Where Does "Now" Come From, and Which Clock Is Trustworthy?

An application may have multiple clocks: user browser, backend, DBMS, queue broker, workers, or analytics platform.

**In PostgreSQL:**

- `CURRENT_TIMESTAMP` and `now()` typically return the **start time of the current transaction**, so multiple calls inside one transaction receive the **same value**.
- `statement_timestamp()` returns the start time of the current statement.
- `clock_timestamp()` returns the real-time wall clock at call time; it can advance within a single statement.

Example:

```sql
SELECT CURRENT_TIMESTAMP AS transaction_time,
       statement_timestamp() AS statement_time,
       clock_timestamp() AS wall_clock_time;
```

Pick the time source per requirement:

- **Transaction `created_at`:** DBMS defaults work well for simple audit columns when DBMS clock semantics are understood.
- **Client action timestamp:** can be recorded from the client as **supplementary context**, yet never trusted blindly since user device clocks can be wrong.
- **Session expiration or access control:** rely on trustworthy server/system clocks with consistent coordination across components.
- **Processing latency:** use a **monotonic clock** in application code whenever possible instead of subtracting two wall clocks that could jump.

Even microsecond-accurate `created_at` values do not automatically establish a **strict total order of all events** across multiple machines, concurrency, and network delays. When strict ordering is required, combine IDs, sequences, log offsets, or dedicated ordering mechanisms.

## 13. Dates and Times in Pipelines and Data Warehouses

In OLTP, an orders table cares "when was the order created?" In OLAP, reports frequently need **event business time**, **ingestion/receipt time**, **warehouse load time**, and **local business date**.

| Data Field | Meaning | Application Example |
| --- | --- | --- |
| `event_at` | When the business event occurred, as an instant once resolved. | Customer taps pay at 23:59 local time. |
| `received_at` | When the backend/service received the event. | Offline phone syncs 20 minutes later. |
| `ingested_at` | When the pipeline wrote the event into the warehouse. | Batch loads the row at 00:30 the next day. |
| `business_date` | Calendar date used for business accounting under **zone rules**. | A transaction at 00:05 may fall on a different date under UTC. |
| `source_time_zone` | Zone used to interpret source local time if needed. | `Asia/Ho_Chi_Minh`, `Europe/London`. |

Example order placed in Hanoi at **23:50 on 15/12/2026**:

```text
event_at UTC:               2026-12-15T16:50:00Z
business_date in Vietnam:   2026-12-15
ingested_at (example):      2026-12-15T17:10:00Z
UTC date of ingested_at:    2026-12-15
Vietnam date on ingest:     2026-12-16
```

If reporting uses **ingest date** instead of **event date**, that transaction gets misattributed to **16/12** in Vietnam time. Agree on reporting criteria and handle **late-arriving events, corrections, and duplicates**.

Some businesses define a "business day" differently from the calendar day—for instance, a sales shift from 06:00 to 05:59 the next morning. In that case, `business_date` must follow **custom business rules** rather than casting a timestamp to `DATE`.

Data warehouses often store both a `date_key` referencing a date dimension table and the event instant. Each answers a **different question**; do not treat one as a full replacement for the other.

## 14. Common Design Mistakes

| Error-Prone Practice | Why It Breaks | Better Approach |
| --- | --- | --- |
| Storing birthdays as UTC midnight timestamps. | Negative-offset zones shift display to the day before. | Use `DATE` for birthdays. |
| Storing an appointment as `'2026-11-01 01:30'` with no zone. | Cannot resolve an instant; in New York `01:30` happens twice. | Store local date-time + IANA zone + disambiguation rule; store instant once resolved. |
| Hardcoding `-05:00` for New York all year. | Summer uses `-04:00`. | Use zone IDs and tzdb for local rules. |
| Using timezone-less `timestamp` for all events. | Services/sessions interpret it differently. | Use an instant type for real events; document conversion rules. |
| Using `BETWEEN` 00:00 and 23:59:59 to filter a day. | Drops sub-second tail or depends on DBMS precision. | Use `[start, next_start)`. |
| Adding `24 hours` for the next local day. | DST days can be 23 or 25 hours long. | Add **one calendar day in the business zone**, then convert midnight to an instant. |
| Grouping revenue by UTC day when local day is required. | Midnight-adjacent transactions land on wrong days. | Fix reporting time zone; convert before extracting the grouping date. |
| Indexing a timestamp yet filtering with a function on the column. | Can bypass regular index usage. | Compute parameter boundaries and compare the timestamp column directly. |
| Storing all timestamps as custom-formatted strings. | Loses type checks, comparisons, queries, and precision control. | Use native DBMS temporal types; standardize formats at APIs. |
| Trusting client device clocks as sole audit time. | Device clocks can be wrong, shifted, or tampered with. | Record trusted server/DBMS receipt times, keeping client time as context. |
| Storing zone IDs in `TIMESTAMPTZ` expecting the DBMS to remember them. | Most engines store instants or offsets, not zone names. | Add a dedicated `time_zone_id` column if original zone is needed. |
| Thinking two different timestamp strings mean different moments. | `10:00+07:00` and `03:00Z` are the same instant. | Compare as timestamp/instant types after proper parsing. |

## 15. Temporal Data Design Checklist

Before adding a date-time field, answer in order:

1. **What does this field describe?** A calendar date, daily clock time, local venue date-time, instant, or duration?
2. **Must it display across multiple time zones?** If yes, capture an instant before converting for display.
3. **Must the original zone be remembered?** If users pick `Europe/London` for future schedules, store the zone ID alongside the time.
4. **Can non-existent or repeated hours occur?** Define DST policies at the business layer.
5. **Where does the time originate?** Browser, backend, DBMS, offline device, or third party?
6. **What precision is needed?** Minutes, seconds, milli/micro/nanoseconds; confirm DBMS and driver support.
7. **What are the primary queries?** Instant range filters, grouping by local day, upcoming appointments, or SLA deadlines?
8. **What is the reporting time zone?** Viewer's zone, store location, company headquarters, or custom business day?
9. **What if multiple DBMSs or services are used?** Test type mappings, session time zones, API formats, and sub-second handling.
10. **Have boundary dates been tested?** Midnights, month ends, Feb 29, DST transitions, and skewed client/server clocks.

A clear specification reads like:

> "`paid_at` is the instant payment was confirmed; stored as `TIMESTAMPTZ` in PostgreSQL and exposed via API in RFC 3339 format with offset. Daily revenue follows `Asia/Ho_Chi_Minh` from 00:00 local up to before 00:00 next day."

Such clarity keeps **data types**, **API contracts**, and **reporting queries** aligned.

## 16. Practice Exercises

**Question 1.** Should a customer's birth date `2001-05-10` be stored as `DATE` or `TIMESTAMPTZ`?

**Hint:** `DATE`, because it represents a **calendar date**, not an instant.

**Question 2.** Do `2026-01-15T10:00:00+07:00` and `2026-01-15T03:00:00Z` represent the same moment?

**Hint:** **Yes.** `10:00` at UTC+07 equals `03:00 UTC`.

**Question 3.** An app stores `2026-11-01 01:30` in `America/New_York`. Is that enough to send a reminder at a unique instant?

**Hint:** **No.** On that date, `01:30` occurs twice; a policy selecting the occurrence/offset is required to resolve the instant.

**Question 4.** A store opens at 09:00 daily in London. Should you store one UTC instant and add 24 hours forever?

**Hint:** **No.** That is a local clock schedule. Across DST, the UTC instant corresponding to 09:00 local shifts.

**Question 5.** Why does filtering a day with `BETWEEN '00:00' AND '23:59:59'` risk missing data?

**Hint:** Transactions during the fractional second after `23:59:59` are excluded, depending on storage precision. Use `>= start of day` and `< start of next day`.

**Question 6.** A payment in Hanoi occurs at 00:30 on 16/12, which is 17:30 on 15/12 UTC. Does the "16/12 revenue in Vietnam" report include it?

**Hint:** **Yes**, if the report uses local `Asia/Ho_Chi_Minh` days and the transaction meets recognition criteria. Grouping by UTC day misattributes it.

**Question 7.** Does a PostgreSQL `TIMESTAMPTZ` column automatically remember whether the user entered `Europe/Paris` or `Asia/Ho_Chi_Minh`?

**Hint:** **No.** PostgreSQL stores instants; if the original zone ID must be retained, store it in a separate column.

**Question 8.** Are "in one month" and "in 30 days" always equal?

**Hint:** **No.** Calendar months vary in length, and local-clock arithmetic can also be affected by DST.

---

**Takeaways:** **Calendar dates** capture calendar days; **local times** capture recurring clock rules; **local date-time + zone ID** expresses local schedule intent; and **instants** compare and order resolved events on the timeline. **Offsets do not replace regional time zones**, and **not every local day is 24 hours long**. Getting temporal semantics right in the schema keeps SQL queries, APIs, schedules, and reports consistent.
