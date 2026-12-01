# Time-Zone-Aware and Time-Zone-Naive Values

In SQL, the exact same string such as `2026-01-15 09:00:00` can carry two very different meanings:

- **"09:00 at some location"**: a *wall-clock time* on a specific calendar date, lacking enough information to pinpoint a unique instant worldwide.
- **"09:00 Vietnam time, UTC+07:00"**: an *actual point in time* that converts to `2026-01-15 02:00:00Z` in UTC.

This distinction determines how you design SQL columns, how you compare timestamps, and how data appears to users across different time zones. Choosing the wrong data type or performing ad-hoc conversions can make appointments show the wrong hour, reports group into the wrong day, or events record out of order.

This lesson explains time-zone-aware and time-zone-naive temporal types in relational databases, using **PostgreSQL** as the primary SQL reference. Later sections compare other DBMSs and show how Java applications exchange temporal data.

## 1. Distinguishing Four Temporal Concepts

Before choosing a column type, distinguish **date**, **local date-time**, **instant**, and **time zone**.

### 1.1. Local Date-Time

`2026-01-15 09:00:00` specifies January 15, 2026 at 09:00 by a clock reading, without stating which region that clock belongs to.

This value fits facts such as:

- "The store opens at 09:00."
- "Class is scheduled to begin at 09:00 on Jan 15."
- "Date of birth is 15/01/2000."

Birth dates normally only need the `DATE` type because attaching a clock time or time zone often distorts the business meaning.

### 1.2. Instant (Absolute Point in Time)

An **instant** is a unique point on the global timeline. There are multiple ways to write the same instant:

```text
2026-01-15T02:00:00Z       UTC
2026-01-15T09:00:00+07:00  UTC+07:00
2026-01-14T21:00:00-05:00  UTC-05:00
```

All three strings represent **the exact same instant**. When an event has already happened, such as "when the server received the request," you generally need to store the exact instant.

The `Z` suffix in ISO 8601/RFC 3339 notation stands for **UTC**, equivalent to offset `+00:00`.

### 1.3. UTC Offset

An **offset** is the difference between local clock time and UTC at a given moment:

- `+07:00`: local clock is 7 hours ahead of UTC.
- `-05:00`: local clock is 5 hours behind UTC.
- `+00:00` or `Z`: zero difference from UTC.

An offset lets you compute an instant from a known local date-time:

```text
Local time: 2026-01-15 09:00:00
Offset:     +07:00
UTC:        2026-01-15 02:00:00Z
```

However, **an offset is not a time zone name**. It is merely a numeric delta and does not capture historical or future rule changes.

### 1.4. Regional Time Zone (Time Zone / Zone ID)

A **zone ID** such as `Asia/Ho_Chi_Minh`, `Europe/Paris`, or `America/New_York` represents a rule set governing offsets by geographic region and date. Rules may include Daylight Saving Time (*DST*), historical transitions, or future legislative changes.

For example, in New York:

| Point in Time | Zone ID | Applicable Offset |
| --- | --- | --- |
| 15/01/2026, 09:00 | `America/New_York` | `-05:00` |
| 15/07/2026, 09:00 | `America/New_York` | `-04:00` |

The same zone ID can yield different offsets depending on the date. Therefore, never replace `America/New_York` with a fixed offset if the system handles long-term schedules.

In most modern contexts, `Asia/Ho_Chi_Minh` uses UTC+07:00, yet you should still store the zone ID whenever the business genuinely needs to preserve local context and time zone rules.

### 1.5. Relationship Diagram

```mermaid
flowchart TD
    A["Local date-time\n2026-01-15 09:00:00"]
    B["Offset +07:00\nor zone ID with specific rules"]
    C["Unique instant\n2026-01-15T02:00:00Z"]
    D["Displayed in New York\n2026-01-14 21:00:00 -05:00"]
    A -->|"Combine with correct offset"| C
    B -->|"Determine offset at that date-time"| C
    C -->|"Convert to display region"| D
```

A local date-time **standing alone** is insufficient to infer an instant; accurate conversion requires an offset or zone ID along with policies for ambiguous or non-existent times.

## 2. Common Temporal Data Types in SQL

Type names and semantics are **not identical across DBMSs**. Below are the general concepts before diving into PostgreSQL syntax.

| Type / Concept | Information Contained | Suitable For |
| --- | --- | --- |
| `DATE` | Calendar date, no time or offset | Birth dates, contract effective dates |
| `TIME WITHOUT TIME ZONE` (or `TIME` depending on DBMS) | Time of day, without date/time zone | Regular opening hours |
| `TIMESTAMP WITHOUT TIME ZONE` | Local date and time, without offset or zone | Wall-clock times described in a locality |
| `TIMESTAMP WITH TIME ZONE` or equivalent | Time-zone-aware instant semantics; storage and formatting depend on DBMS | Log timestamps, transactions, real-world events |
| Date-time with offset, such as SQL Server `datetimeoffset` | Date and time paired with an offset | Data that must preserve the accompanying offset per DBMS semantics |

**Note on the name `TIMESTAMP`:** In PostgreSQL, `TIMESTAMP` defaults to **`TIMESTAMP WITHOUT TIME ZONE`**. In MySQL, `TIMESTAMP` converts via the session time zone. You cannot infer storage semantics from the name `TIMESTAMP` alone without knowing which DBMS is used.

Even a DBMS supporting `TIMESTAMP WITH TIME ZONE` **does not necessarily store the original zone ID**. This is an important difference between "preserving the exact instant" and "preserving the exact region the user picked."

## 3. PostgreSQL: `TIMESTAMP` and `TIMESTAMPTZ`

PostgreSQL provides two core types:

```sql
-- Without time zone information
TIMESTAMP WITHOUT TIME ZONE
-- Shorthand:
TIMESTAMP

-- Pinpoints an instant, considering time zones on input/output
TIMESTAMP WITH TIME ZONE
-- PostgreSQL shorthand:
TIMESTAMPTZ
```

### 3.1. `TIMESTAMP WITHOUT TIME ZONE`

Example:

```sql
CREATE TABLE lich_hoc (
    id INTEGER PRIMARY KEY,
    gio_bat_dau TIMESTAMP NOT NULL
);

INSERT INTO lich_hoc (id, gio_bat_dau)
VALUES (1, TIMESTAMP '2026-01-15 09:00:00');
```

The `gio_bat_dau` column stores year–month–day–hour–minute–second components. **No offset or zone ID** accompanies it; PostgreSQL does not assume whether that is 09:00 in Hanoi, Paris, or New York.

Reading the value back does not shift it to another time zone when the session time zone changes:

```sql
SET TIME ZONE 'UTC';

SELECT gio_bat_dau FROM lich_hoc WHERE id = 1;
-- 2026-01-15 09:00:00

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT gio_bat_dau FROM lich_hoc WHERE id = 1;
-- 2026-01-15 09:00:00
```

Key takeaway: **you cannot recover the original time zone from a `TIMESTAMP` column alone**. If an application implicitly assumes all values belong to a specific zone, that convention must be strictly managed elsewhere.

### 3.2. `TIMESTAMP WITH TIME ZONE` / `TIMESTAMPTZ`

Example storing when a request was recorded:

```sql
CREATE TABLE su_kien (
    id INTEGER PRIMARY KEY,
    thoi_diem TIMESTAMPTZ NOT NULL
);

INSERT INTO su_kien (id, thoi_diem)
VALUES
    (1, TIMESTAMPTZ '2026-01-15 09:00:00+07:00'),
    (2, TIMESTAMPTZ '2026-01-15 02:00:00+00:00');
```

The two rows have **two different input strings yet represent the exact same instant**.

PostgreSQL converts `TIMESTAMPTZ` inputs into an internal representation of an absolute instant. On retrieval, the DBMS formats it using the session's `TimeZone` setting:

```sql
SET TIME ZONE 'UTC';

SELECT id, thoi_diem
FROM su_kien
ORDER BY id;

-- id | thoi_diem
-- 1  | 2026-01-15 02:00:00+00
-- 2  | 2026-01-15 02:00:00+00

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT id, thoi_diem
FROM su_kien
ORDER BY id;

-- id | thoi_diem
-- 1  | 2026-01-15 09:00:00+07
-- 2  | 2026-01-15 09:00:00+07
```

**Meaning:** the same instant renders differently when changing the display time zone; the instant itself does not change.

The name `WITH TIME ZONE` is easy to misread. In PostgreSQL, `TIMESTAMPTZ` **does not store** the original zone ID or offset supplied by the sender. From a `TIMESTAMPTZ` value alone, you cannot tell whether the user originally entered `Asia/Ho_Chi_Minh`, `+07:00`, or another equivalent form. If the original zone ID must be preserved, store it separately.

### 3.3. Pitfall: Writing a Literal with an Offset but Typing It as `TIMESTAMP`

In PostgreSQL, a literal's data type is determined by its explicit type declaration, **not** by inspecting `+07:00` inside the string.

```sql
SET TIME ZONE 'UTC';

SELECT
    TIMESTAMP   '2026-01-15 09:00:00+07:00' AS khong_mui_gio,
    TIMESTAMPTZ '2026-01-15 09:00:00+07:00' AS co_mui_gio;

-- khong_mui_gio        | co_mui_gio
-- 2026-01-15 09:00:00  | 2026-01-15 02:00:00+00
```

When a literal is typed as `TIMESTAMP WITHOUT TIME ZONE`, the offset inside the string is **silently ignored**. This can lose the true instant semantics immediately upon ingestion.

If incoming data contains an offset and you want to preserve the instant, pass or cast it as `TIMESTAMPTZ` or use the matching driver type, and verify your DBMS's rules.

### 3.4. What Session `TimeZone` Affects

In PostgreSQL, the `TimeZone` setting influences several operations involving `TIMESTAMPTZ`, including:

- How `TIMESTAMPTZ` results are formatted when returned as text.
- How an input **lacking an explicit offset** is interpreted when targeting `TIMESTAMPTZ`.
- Conversions or casts between `TIMESTAMP` and `TIMESTAMPTZ` when no zone is explicitly specified.

Therefore, avoid letting an instant implicitly depend on "the current server time zone." When integrating multiple apps or services, pass values with explicit offsets and enforce explicit connection conventions.

## 4. Converting Between Local Date-Time and Instants in PostgreSQL

PostgreSQL supports the `AT TIME ZONE` operator; its meaning depends on the **left-hand operand's data type**.

| Input | `AT TIME ZONE 'Zone/Name'` Returns | Meaning |
| --- | --- | --- |
| `TIMESTAMP WITHOUT TIME ZONE` | `TIMESTAMPTZ` | Interprets the wall-clock date-time as belonging to that zone, yielding an instant. |
| `TIMESTAMPTZ` | `TIMESTAMP WITHOUT TIME ZONE` | Converts an instant to wall-clock time in that zone; the result carries no zone/offset. |

### 4.1. From Local Time to Instant

```sql
SET TIME ZONE 'UTC';

SELECT
    TIMESTAMP '2026-01-15 09:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS instant_utc;

-- instant_utc
-- 2026-01-15 02:00:00+00
```

This instructs PostgreSQL to interpret 09:00 as **09:00 under `Asia/Ho_Chi_Minh` rules on January 15, 2026**, and derive the instant.

### 4.2. From Instant to Local Time

```sql
SELECT
    TIMESTAMPTZ '2026-01-15 02:00:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS gio_viet_nam;

-- gio_viet_nam
-- 2026-01-15 09:00:00
```

The result `gio_viet_nam` is `TIMESTAMP WITHOUT TIME ZONE`. Even though a time zone name was used in the conversion, the result type **does not retain** `Asia/Ho_Chi_Minh`.

### 4.3. Why Not Simply Add or Subtract Seven Hours?

Writing `utc_time + INTERVAL '7 hours'` only happens to work for a region at +07:00 at that date, and breaks in regions with DST or historical rule changes. Always use **zone IDs** and DBMS time-zone operators/functions when converting local times.

Likewise, `AT TIME ZONE` alone does not solve every edge case if a local wall-clock time falls into a **non-existent** or **repeated** DST hour. Those cases require explicit business rules rather than relying on implicit defaults of a library or DBMS.

## 5. Daylight Saving Time: Non-Existent and Ambiguous Hours

Some regions shift clocks seasonally. In 2026, in `America/New_York`:

- **On March 8, 2026**, clocks jump from `01:59:59` to `03:00:00`. Therefore, `2026-03-08 02:30:00` **does not exist** in New York local time.
- **On November 1, 2026**, clocks fall back from just before `02:00` to `01:00`. Therefore, `2026-11-01 01:30:00` occurs **twice**, once at offset `-04:00` and once at `-05:00`.

```text
Repeated local time:
2026-11-01 01:30:00 -04:00 = 2026-11-01 05:30:00Z
2026-11-01 01:30:00 -05:00 = 2026-11-01 06:30:00Z
```

These two instants are **one hour apart**, even though their local wall-clock date-times are identical.

Consequently:

- A `TIMESTAMP WITHOUT TIME ZONE` storing `2026-11-01 01:30:00` is **insufficient** to tell which instant it refers to.
- Knowing the zone ID `America/New_York` can still be **insufficient** to distinguish the two occurrences without an offset selection policy.
- When scheduling, a system must define how to handle "non-existent times" (reject, shift forward, suggest alternatives) and "ambiguous times" (ask whether first or second occurrence, specify offset).

This is why **zone ID**, **offset**, and **instant** cannot be used interchangeably across all business domains.

## 6. Choosing Column Types by Business Meaning

Start by asking: **Are we storing an instant that occurred, a wall-clock time, or a region-bound appointment?**

| Data | What Must Be Preserved | Design Suggestion |
| --- | --- | --- |
| Order creation time | Instant for system-wide comparison and sorting | `TIMESTAMPTZ` (PostgreSQL) |
| Event receipt time from API | Instant, unaffected by server moves | `TIMESTAMPTZ`; pass explicit offset or instant |
| Date of birth | Calendar date, not an instant | `DATE` |
| Regular store opening hour | Clock time, not tied to a single date | `TIME` plus store zone if computing global schedules |
| One-time appointment at 09:00 in Hanoi | Local time, zone ID, and resolved instant | Store instant; also store local date-time/zone ID if user intent must be kept |
| Meeting at 09:00 every Monday in Paris | Recurrence rule in local Paris time | Store time, recurrence rule, and `Europe/Paris`; derive each occurrence's instant |
| Legacy imported record with unknown time zone | Preserve value lacking full context | `TIMESTAMP` plus source/rule metadata; never fabricate UTC |

### 6.1. Example: Audit Logs and Record Creation Time

A transaction system needs the exact instant a record was created:

```sql
CREATE TABLE giao_dich (
    id BIGINT PRIMARY KEY,
    ma_giao_dich VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`CURRENT_TIMESTAMP` in PostgreSQL aligns semantically with `TIMESTAMPTZ` and represents the transaction-context timestamp. The system can render `created_at` in any viewer's time zone without changing the underlying instant.

**Note:** In PostgreSQL, `CURRENT_TIMESTAMP`/`now()` returns the **start time of the current transaction**, not necessarily the advancing wall clock at each statement. When measuring per-statement wall time is needed, consider functions like `clock_timestamp()` and evaluate precision needs.

### 6.2. Example: Fixed Appointment in a Specific Region

Suppose a customer books an appointment at 09:00 on January 15, 2026 in Hanoi. The system wants to keep both the **local intent** and the **resolved instant**:

```sql
CREATE TABLE lich_hen (
    id BIGINT PRIMARY KEY,
    gio_dia_phuong TIMESTAMP NOT NULL,
    zone_id VARCHAR(100) NOT NULL,
    bat_dau_luc TIMESTAMPTZ NOT NULL
);
```

Insert data:

```sql
INSERT INTO lich_hen
    (id, gio_dia_phuong, zone_id, bat_dau_luc)
VALUES (
    1,
    TIMESTAMP '2026-01-15 09:00:00',
    'Asia/Ho_Chi_Minh',
    TIMESTAMP '2026-01-15 09:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

Here:

- `gio_dia_phuong` keeps "09:00 on Jan 15" chosen by the user.
- `zone_id` keeps where the time zone rules apply.
- `bat_dau_luc` stores the instant computed from those two fields.

When storing all three fields, the application must enforce **consistency** during rescheduling; never update `gio_dia_phuong` and forget `bat_dau_luc`. For future recurring schedules, each occurrence's instant should be computed from the zone's rules on that occurrence date; freezing today's offset for all future occurrences breaks in DST regions.

### 6.3. Example: Multi-Country Live Event

An online event is held at `2026-01-15T02:00:00Z`. Viewers see:

| Region | Local Time for the Same Instant |
| --- | --- |
| `Asia/Ho_Chi_Minh` | 09:00, 15/01/2026 |
| `Europe/Paris` | 03:00, 15/01/2026 |
| `America/New_York` | 21:00, 14/01/2026 |

**Even the calendar date can differ** by time zone. Therefore, a report of "orders on Jan 15" is only unambiguous when you know whether it means **UTC day** or **a specific business region's day**.

## 7. Querying by Local Date Accurately

Suppose table `su_kien` has column `thoi_diem TIMESTAMPTZ`. To retrieve **events occurring on January 15, 2026 in Vietnam time**, convert **both local midnight boundaries** to instants.

```sql
SELECT id, thoi_diem
FROM su_kien
WHERE thoi_diem >= (
    TIMESTAMP '2026-01-15 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND thoi_diem < (
    TIMESTAMP '2026-01-16 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
ORDER BY thoi_diem;
```

This range spans `2026-01-14T17:00:00Z` (inclusive) to `2026-01-15T17:00:00Z` (exclusive). This **half-open** filter `[day_start, next_day_start)` prevents double-counting or missing boundary events.

**Never assume** every local day is 24 hours long. In DST regions, a transition day can be 23 or 25 hours long; resolve the **start of two consecutive calendar days in the same zone**, and convert each boundary to an instant.

### 7.1. Why Can `DATE(thoi_diem)` Be Surprising?

In PostgreSQL, casting `TIMESTAMPTZ` to `DATE` produces a date depending on the time zone used to interpret the instant—usually the session's `TimeZone`.

```sql
SET TIME ZONE 'UTC';

SELECT (TIMESTAMPTZ '2026-01-15 00:30:00+07')::DATE
    AS ngay_theo_utc;
-- 2026-01-14

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT (TIMESTAMPTZ '2026-01-15 00:30:00+07')::DATE
    AS ngay_theo_viet_nam;
-- 2026-01-15
```

If you want the calendar date in a specific region, specify it explicitly:

```sql
SELECT (
    TIMESTAMPTZ '2026-01-15 00:30:00+07'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
)::DATE AS ngay_tai_viet_nam;
-- 2026-01-15
```

For queries filtering many rows, using a **range predicate directly on the instant column** as shown above gives the optimizer a much better chance to use an index on the column than wrapping the column in a function.

## 8. Syntax and Behavior Differences Across DBMSs

SQL has common standards, yet temporal implementations vary. Before porting schemas between DBMSs, check the target system's documentation.

| DBMS | Value Without Time Zone | Value With Time Zone / Offset | Key Notes |
| --- | --- | --- | --- |
| **PostgreSQL** | `TIMESTAMP` / `TIMESTAMP WITHOUT TIME ZONE` | `TIMESTAMPTZ` / `TIMESTAMP WITH TIME ZONE` | `TIMESTAMPTZ` represents an instant; rendered in session `TimeZone` and **does not store original zone ID**. |
| **MySQL** | `DATETIME` | `TIMESTAMP` | `TIMESTAMP` converts from session time zone to UTC on write, and UTC to session time zone on read; `DATETIME` does not perform this conversion. |
| **SQL Server** | `datetime2` | `datetimeoffset` | `datetimeoffset` retains offset info; an offset does not fully replace a zone ID's rules. |
| **Oracle Database** | `TIMESTAMP` | `TIMESTAMP WITH TIME ZONE`, `TIMESTAMP WITH LOCAL TIME ZONE` | The two zoned types have distinct storage/display semantics; check Oracle's exact rules. |
| **SQLite** | Commonly text strings or numeric encodings | Format conventions and conversion functions | No dedicated date/time column types like PostgreSQL; applications must enforce a consistent encoding. |

### 8.1. PostgreSQL and MySQL: Same Name `TIMESTAMP`, Different Semantics

In PostgreSQL:

```sql
CREATE TABLE mau_pg (
    x TIMESTAMP,
    y TIMESTAMPTZ
);
```

`x` is date-time **without time zone**; `y` carries instant semantics.

In MySQL:

```sql
CREATE TABLE mau_mysql (
    x DATETIME,
    y TIMESTAMP
);
```

`x` is date-time without automatic time zone conversion; `y` converts according to the session's `time_zone` on read/write. Despite surface similarities in intent, **MySQL `TIMESTAMP` and PostgreSQL `TIMESTAMPTZ` cannot be treated as identical**. They also differ in supported date ranges, invalid-value behavior, and version-specific configuration.

In particular, MySQL's `TIMESTAMP` has a narrower supported date range than `DATETIME` in common MySQL releases; if storing appointments far in the future, verify data type bounds and DBMS version.

### 8.2. SQL Server and Oracle Have Other Zoned Types

SQL Server's `datetimeoffset` attaches a numeric offset to a date-time value. It accurately represents a specific offset, yet it is **not** a place to store full DST rules for `America/New_York`.

Oracle provides `TIMESTAMP WITH TIME ZONE` and `TIMESTAMP WITH LOCAL TIME ZONE`, each with its own rules for stored zone data and session-based rendering. Never port PostgreSQL tables to Oracle simply by renaming types without reviewing semantics.

### 8.3. SQLite: Requires Type and Format Conventions

SQLite typically represents time using ISO 8601 strings, Unix epoch seconds, or Julian day numbers. For example, an app might store UTC timestamps as text:

```sql
CREATE TABLE log_su_kien (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL
);

INSERT INTO log_su_kien (id, created_at)
VALUES (1, '2026-01-15T02:00:00Z');
```

A `TEXT` column does not guarantee that every inserted value has valid UTC/offset syntax. The application must enforce normalization, input validation, and query parsing consistently.

## 9. Exchanging Temporal Data via APIs and Java

In Java applications, program temporal types should mirror the **semantics** of the SQL columns.

| Java `java.time` | Meaning | Typical Usage |
| --- | --- | --- |
| `LocalDate` | Date without time/zone | Birth date, calendar date |
| `LocalTime` | Time of day | Opening hours |
| `LocalDateTime` | Local date-time without offset/zone | SQL `TIMESTAMP WITHOUT TIME ZONE` column |
| `Instant` | Absolute point on the UTC timeline | Event/audit timestamps needing global comparison |
| `OffsetDateTime` | Date-time with UTC offset | Exchanging offset-aware values over APIs/JDBC |
| `ZonedDateTime` | Date-time with zone ID and regional rules | Regional schedules or local display |

Specific JDBC mappings depend on driver and DBMS. With PostgreSQL JDBC, `LocalDateTime` usually maps to `timestamp without time zone`, while `OffsetDateTime` maps to `timestamp with time zone`. Never assume a driver preserves the original zone ID of a `ZonedDateTime` when writing to a `TIMESTAMPTZ` column.

### 9.1. Java Example: Same Instant Displayed Across Regions

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class TimeZoneExample {
    public static void main(String[] args) {
        Instant occurredAt = Instant.parse("2026-01-15T02:00:00Z");

        ZonedDateTime vietnamTime = occurredAt.atZone(
            ZoneId.of("Asia/Ho_Chi_Minh")
        );
        ZonedDateTime newYorkTime = occurredAt.atZone(
            ZoneId.of("America/New_York")
        );

        System.out.println(occurredAt);
        // 2026-01-15T02:00:00Z

        System.out.println(vietnamTime);
        // 2026-01-15T09:00+07:00[Asia/Ho_Chi_Minh]

        System.out.println(newYorkTime);
        // 2026-01-14T21:00-05:00[America/New_York]
    }
}
```

An `Instant` holds the **point in time**, while `atZone(...)` chooses how to **display** it in a region. Switching to another zone can change the displayed calendar date as well.

### 9.2. Java Example: Local Intent and Zone ID

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;

public class AppointmentExample {
    public static void main(String[] args) {
        LocalDateTime local = LocalDateTime.of(
            2026, 1, 15, 9, 0
        );
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

        Instant actualInstant = local.atZone(zone).toInstant();

        System.out.println(local);
        // 2026-01-15T09:00

        System.out.println(actualInstant);
        // 2026-01-15T02:00:00Z
    }
}
```

This example is straightforward because 09:00 in Vietnam on that date does not fall on a DST transition. For zones with DST transitions, the application must check for gaps/overlaps and enforce an explicit resolution policy; default library conversion does not replace a business decision.

### 9.3. JSON Payloads: Include Explicit Offsets When Sending Instants

If an API returns an **instant that occurred**, formats like the following tell consumers the offset explicitly:

```json
{
  "eventId": 101,
  "occurredAt": "2026-01-15T02:00:00Z"
}
```

or the same instant in Vietnam time:

```json
{
  "eventId": 101,
  "occurredAt": "2026-01-15T09:00:00+07:00"
}
```

By contrast, this payload:

```json
{
  "eventId": 101,
  "occurredAt": "2026-01-15T09:00:00"
}
```

**does not indicate** which time zone 09:00 belongs to. If an API still uses an offset-less format, the API contract must explicitly document its meaning and convention; for past events, sending an explicit instant/offset is far safer.

For future appointments where a user picks "09:00 in Paris," an API may need both the local date-time and the zone ID:

```json
{
  "localStart": "2026-07-15T09:00:00",
  "timeZone": "Europe/Paris"
}
```

The application then resolves the instant using DST rules and scheduling policies.

## 10. Common Mistakes and How to Avoid Them

### Mistake 1: Storing "Vietnam time" in a naive column named `created_at_utc`

For instance, storing `2026-01-15 09:00:00` and labeling it "UTC" without converting. When downstream systems read it assuming UTC, the event is shifted by **7 hours**.

**How to avoid:** Clarify whether inputs are local time or instants; convert using offset/zone before storing an instant.

### Mistake 2: Replacing `+07:00` with `Z` while keeping the clock digits

`2026-01-15T09:00:00+07:00` is **not** `2026-01-15T09:00:00Z`. To represent the same instant in UTC, it must become `2026-01-15T02:00:00Z`.

**How to avoid:** Use temporal libraries instead of manual string manipulation.

### Mistake 3: Assuming every day has 24 hours

In DST regions, adding exactly 24 hours to an instant does not always land on the same wall-clock hour the next day.

**How to avoid:** For local schedules, advance dates/times using the **zone ID**; for true elapsed intervals, use instant duration as required.

### Mistake 4: Storing a fixed offset for recurring schedules

A weekly Monday 09:00 meeting in Paris does not share the same UTC offset in winter and summer.

**How to avoid:** Store the recurrence rule, local time, and `Europe/Paris`; compute the instant for each occurrence.

### Mistake 5: Assuming `TIMESTAMP` behaves identically in PostgreSQL and MySQL

Mechanical schema translation can silently alter how timestamps are interpreted and rendered.

**How to avoid:** Check specific DBMS/driver documentation and test with two sessions configured to different time zones during migration.

### Mistake 6: Converting `TIMESTAMP` to `TIMESTAMPTZ` without understanding legacy data

If legacy data meant "09:00 in Hanoi" but the DBMS interprets it as "09:00 UTC," altering the column type produces wrong instants.

**How to avoid:** Before altering types, verify the source data's semantics; interpret legacy values using an explicit zone when converting, and handle mixed-source rows separately.

### Mistake 7: Thinking `TIMESTAMPTZ` saves where the user entered it

The same instant can be entered with many different offsets/zones, and PostgreSQL does not preserve the original zone ID in this column.

**How to avoid:** Store an additional `zone_id` column when the business needs the original region.

### Mistake 8: Letting the server's OS time zone act as a business rule

An app running on a UTC server and another on a regional server can produce different dates if relying on defaults.

**How to avoid:** Define explicit business zones, document API formats, and standardize temporal column semantics.

## 11. Practice Exercises

The examples below follow **PostgreSQL** syntax. Practice in a test database and observe both result types and displayed time zones.

### Exercise 1. Do Two Strings Represent the Same Instant?

Given:

```text
A = 2026-01-15T09:00:00+07:00
B = 2026-01-15T02:00:00Z
C = 2026-01-15T09:00:00Z
```

**Question:** Which pair represents the same instant?

**Answer:** `A` and `B`. `C` occurs seven hours later than `A` and `B`.

Verify:

```sql
SELECT
    TIMESTAMPTZ '2026-01-15 09:00:00+07:00'
        = TIMESTAMPTZ '2026-01-15 02:00:00+00:00'
        AS a_b_bang_nhau,
    TIMESTAMPTZ '2026-01-15 09:00:00+07:00'
        = TIMESTAMPTZ '2026-01-15 09:00:00+00:00'
        AS a_c_bang_nhau;

-- a_b_bang_nhau | a_c_bang_nhau
-- true          | false
```

### Exercise 2. Does Changing Time Zone Change `TIMESTAMP` Values?

```sql
SET TIME ZONE 'UTC';
SELECT TIMESTAMP '2026-01-15 09:00:00';

SET TIME ZONE 'America/New_York';
SELECT TIMESTAMP '2026-01-15 09:00:00';
```

**Answer:** No. Both return the exact same value `2026-01-15 09:00:00`, because the literal is typed as `TIMESTAMP WITHOUT TIME ZONE`.

### Exercise 3. Displaying an Instant in a User's Region

```sql
SELECT
    TIMESTAMPTZ '2026-01-15 02:00:00Z'
        AT TIME ZONE 'Europe/Paris' AS tai_paris,
    TIMESTAMPTZ '2026-01-15 02:00:00Z'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS tai_ha_noi;
```

**Expected answer:** `tai_paris = 2026-01-15 03:00:00` and `tai_ha_noi = 2026-01-15 09:00:00`.

### Exercise 4. Why Cannot an Appointment in New York Store Only `2026-11-01 01:30`?

**Answer:** Because on the fall DST transition day in 2026, 01:30 occurs twice. You need additional offset/occurrence information or an ambiguity resolution policy before a unique instant can be determined.

### Exercise 5. Designing Temporal Column Types

Choose data types for four fields: `birth_date`, `created_at`, `store_open_time`, and `weekly_meeting_start`.

**A sound design:**

- `birth_date`: `DATE`.
- `created_at`: `TIMESTAMPTZ` on PostgreSQL.
- `store_open_time`: `TIME`, along with the store's zone if converting to instants on specific dates is needed.
- `weekly_meeting_start`: local time and recurrence day rule paired with `zone_id`; do not store only a single `TIMESTAMPTZ` for the entire recurring series.

## 12. Reminders for Temporal Data Design

Three questions guide accurate type selection:

1. **Do we need "when on the timeline" or "what time on the local clock"?** Instants and local date-times serve two distinct needs.
2. **Must the original zone ID be preserved?** If yes, never assume a DBMS's "with time zone" column stores the region name automatically.
3. **Can the time span DST, rule changes, or viewers across regions?** If yes, convert via zone ID, define ambiguity policies, and transmit explicit offsets when exchanging instants.

In PostgreSQL, `TIMESTAMP` represents **date-time without a time zone**, whereas `TIMESTAMPTZ` represents **an instant converted using time zones on input and display** while **not retaining the original zone name**. Understanding this distinction prevents subtle, hard-to-detect bugs in SQL systems.
