# CURRENT_DATE, CURRENT_TIMESTAMP, and Evaluation Timing in SQL

The two expressions `CURRENT_DATE` and `CURRENT_TIMESTAMP` appear constantly in queries, column defaults, time-range filters, and expiration rules. They look like simple constants for "today's date" and "the current time", yet they are actually **expressions dependent on execution context**. Their results are shaped by **when the DBMS evaluates them**, **time zones**, and **SQL dialects**.

For example, a transaction opened at 23:59 that runs additional statements after midnight can still receive the exact same `CURRENT_TIMESTAMP` in PostgreSQL. Meanwhile, many other DBMSs capture the timestamp of each statement or read the system clock under their own rules. If you use "now" to check expirations, measure durations, or group orders by day, this difference can yield unexpected results.

This lesson explains the meaning of both expressions, distinguishes **transaction start time**, **statement start time**, and **wall-clock time**, and shows how to apply them in `SELECT`, `WHERE`, `INSERT`, and business constraints. Primary examples use PostgreSQL; differences in MySQL/MariaDB, SQL Server, Oracle, and SQLite are covered separately.

> Do not assume every DBMS implements `CURRENT_DATE` and `CURRENT_TIMESTAMP` under the same rules. Return data types, fractional precision, default time zones, and evaluation timing can differ by product, version, and connection configuration.

## 1. Two Questions: "Which Date?" and "Which Instant?"

### 1.1. `CURRENT_DATE`: The Current Date in the DBMS Time Context

`CURRENT_DATE` expresses the **current calendar date** according to the DBMS's rules. In PostgreSQL, it returns a `DATE` value determined from the **transaction start time** in the **session's time zone**.

```sql
-- PostgreSQL
SELECT CURRENT_DATE AS today;
```

For example, if the session time zone is `Asia/Ho_Chi_Minh` and the transaction start instant falls on 2026-11-14 in that time zone, the output will be:

```text
today
----------
2026-11-14
```

This is a hypothetical example to illustrate formatting, not a guaranteed output when running the lesson. The actual value depends on when you run it.

`CURRENT_DATE` is ideal for fields that only need a calendar date, such as business dates, due dates, birthdates, or report dates. It **contains no hours, minutes, seconds, or time zone information** inside the `DATE` value itself.

### 1.2. `CURRENT_TIMESTAMP`: The Current Date and Time per the DBMS

`CURRENT_TIMESTAMP` represents **current date and time**, typically including fractional seconds and time zone semantics depending on the DBMS.

```sql
-- PostgreSQL
SELECT CURRENT_TIMESTAMP AS current_instant;
```

Example output when the PostgreSQL session is set to `Asia/Ho_Chi_Minh`:

```text
current_instant
--------------------------------
2026-11-14 09:30:15.123456+07
```

In PostgreSQL, this expression has type `TIMESTAMP WITH TIME ZONE` (abbreviated `TIMESTAMPTZ`), and the value represents **an absolute point in time (instant)**. The `+07` suffix shows how the current session displays it in its time zone; it does not mean PostgreSQL stores the original time zone name inside each value.

Do not treat `CURRENT_TIMESTAMP` as "the live running clock on every call"; in PostgreSQL it is pinned to **transaction start**. This distinction is the core of this lesson.

### 1.3. Quick Comparison

| Criterion | `CURRENT_DATE` | `CURRENT_TIMESTAMP` |
|---|---|---|
| Primary meaning | Calendar date in current context | Current date and time / instant per DBMS |
| Components represented | Year, month, day | Date, time, and usually fractional seconds |
| Type in PostgreSQL | `DATE` | `TIMESTAMP WITH TIME ZONE` |
| Depends on session time zone? | Yes, because one instant can fall on different dates across time zones | Yes for display/conversion; the absolute instant remains one |
| Evaluation timing in PostgreSQL | Transaction start | Transaction start |
| Typical use | `due_on = CURRENT_DATE` | `created_at DEFAULT CURRENT_TIMESTAMP` |

A **calendar date** and an **absolute instant** are not interchangeable. An order created at 23:50 in Vietnam falls on a different UTC calendar date; a task due tomorrow does not necessarily expire at exactly 00:00 UTC.

## 2. Testing Directly in PostgreSQL

A single query can display the date, timestamp, and precision:

```sql
SELECT
    CURRENT_DATE AS current_day,
    CURRENT_TIMESTAMP AS current_moment,
    CURRENT_TIMESTAMP(3) AS current_moment_ms,
    pg_typeof(CURRENT_DATE) AS date_type,
    pg_typeof(CURRENT_TIMESTAMP) AS timestamp_type;
```

In PostgreSQL, `CURRENT_TIMESTAMP(3)` requests three digits of fractional second precision; the value may be rounded accordingly. **Display/storage precision does not determine when the expression captures the timestamp.** For instance, a timestamp with six microsecond digits can still reflect transaction start rather than the moment each row was processed.

SQL-standard expressions like `CURRENT_DATE` and `CURRENT_TIMESTAMP` are typically written **without function parentheses**, though you should not generalize that syntax rule to all DBMS time functions. For example, PostgreSQL has `now()` with parentheses and the alias `transaction_timestamp()`.

### 2.1. DATE Values Do Not Contain Time

```sql
-- PostgreSQL
SELECT
    CURRENT_DATE AS today,
    CURRENT_DATE + 1 AS tomorrow,
    CURRENT_DATE - 7 AS seven_days_ago;
```

In PostgreSQL, adding or subtracting an integer on a `DATE` shifts by **calendar days**. It does not represent "exactly 24 hours" in every time zone; in regions observing daylight saving time (DST), two consecutive midnights can be 23 or 25 hours apart.

### 2.2. Extracting the Date Part of CURRENT_TIMESTAMP

```sql
-- PostgreSQL; both use the current session/transaction context.
SELECT
    CURRENT_DATE AS current_day,
    CURRENT_TIMESTAMP::DATE AS date_from_timestamp;
```

When session and evaluation instant do not change, both expressions produce the same date. However, this does not mean all timestamps should be stored as `DATE`: casting `TIMESTAMP` to `DATE` drops hour, minute, and second information and can depend on the session time zone when the source is `TIMESTAMPTZ`.

## 3. What Does "Evaluation Timing" Really Mean?

Distinguish three points in time:

1. **Transaction start**: the instant a transaction begins according to the DBMS mechanism. A single transaction may contain multiple SQL statements executed minutes apart.
2. **Statement start**: the instant a SQL statement is received / begins execution by the DBMS. One transaction can have many statement start times.
3. **Wall-clock time at call**: reads the system clock when the function is evaluated; two calls can differ even within the same SQL statement.

Imagine a PostgreSQL transaction opening and running two SQL statements:

```text
T1: BEGIN;                ← transaction starts
T2: SELECT ...;           ← statement A starts
T3: some time elapses
T4: SELECT ...;           ← statement B starts
T5: COMMIT;
                       time →
```

Within the same PostgreSQL transaction, `CURRENT_TIMESTAMP` continues to represent **T1**, even when statement B runs at T4. To observe statement B's start time, use `statement_timestamp()`; to read the clock when the function executes, use `clock_timestamp()`.

**Do not confuse "transaction timestamp" with "CPU time when a row is processed".** They serve different requirements.

## 4. Three Clock Functions in PostgreSQL

PostgreSQL provides expressions/functions so you can pick the right evaluation timing.

| Expression/Function | Meaning in PostgreSQL | Changes Between Statements in the Same Transaction? |
|---|---|---|
| `CURRENT_TIMESTAMP` | Transaction start timestamp | No |
| `now()` | Equivalent to `transaction_timestamp()` | No |
| `transaction_timestamp()` | Transaction start timestamp | No |
| `CURRENT_DATE` | Calendar date derived from transaction start in session time zone | Usually no unless session time zone changes |
| `statement_timestamp()` | Current statement start timestamp | Can change |
| `clock_timestamp()` | System clock at function call time | Can change, even within the same statement |

### 4.1. `CURRENT_TIMESTAMP` and `now()` Inside the Same Transaction

```sql
-- PostgreSQL
BEGIN;

SELECT
    CURRENT_TIMESTAMP AS current_ts,
    now() AS now_function,
    transaction_timestamp() AS transaction_ts;

-- After some time, inside the same transaction:
SELECT
    CURRENT_TIMESTAMP AS still_transaction_start,
    statement_timestamp() AS this_statement_start,
    clock_timestamp() AS actual_clock;

COMMIT;
```

`CURRENT_TIMESTAMP`, `now()`, and `transaction_timestamp()` all represent the transaction start instant. If significant time elapses between the two statements, `statement_timestamp()` and `clock_timestamp()` in the second statement will be later.

**Testing note:** the statements above must run in the **same transaction on the same connection**; if your SQL client auto-commits after each statement or you run statements on different connections, you will not observe this behavior. Never hold long transactions open on a production database just to test this.

### 4.2. One Statement Inserting Multiple Rows

```sql
-- PostgreSQL
CREATE TEMP TABLE event_log (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO event_log (event_type)
VALUES ('CREATED'), ('VALIDATED'), ('QUEUED');

SELECT event_id, event_type, created_at
FROM event_log
ORDER BY event_id;
```

All three rows are inserted by the same statement; `created_at` uses PostgreSQL's transaction start time, so all three can be **completely identical**. That does not mean the three events happened simultaneously in absolute real time; they simply share the **chosen recording timestamp**.

If multiple `INSERT` statements run within one PostgreSQL transaction, the inserted rows can also share the exact same `created_at` even though the statements ran at different times. This matches the semantics of a **transaction timestamp**.

### 4.3. Statement Start and Wall Clock

```sql
-- PostgreSQL
SELECT
    transaction_timestamp() AS transaction_started_at,
    statement_timestamp() AS statement_started_at,
    clock_timestamp() AS observed_at;
```

In a multi-row query, `clock_timestamp()` can advance between row evaluations; `statement_timestamp()` stays pinned to the statement; `transaction_timestamp()` stays pinned to the transaction.

System clocks can be adjusted by time synchronization (e.g., NTP). Therefore, when measuring **accurate/monotonic execution duration**, subtracting two wall-clock timestamps in SQL is not inherently the best method; use profiling tools, `EXPLAIN ANALYZE`, or a monotonic clock in the application runtime.

### 4.4. Choosing the Right Timing for Each Requirement

| Requirement | Suitable Choice in PostgreSQL | Meaning |
|---|---|---|
| Tag all changes in a transaction with the same creation time | `CURRENT_TIMESTAMP` | Everything uses transaction time |
| Record when each individual statement was received | `statement_timestamp()` | Separates statements inside one transaction |
| Read the live clock during logic execution | `clock_timestamp()` | Can change within a single statement |
| Get transaction's date in session time zone | `CURRENT_DATE` | Calendar date from transaction time |
| Check "expired as of actual processing time" in a long transaction | Consider `clock_timestamp()` or an application-supplied instant | Avoids mistaking transaction start for real-time check time |

The final choice depends on the **business definition of "now"**: "when the transaction started", "when the statement started", "when the event was processed", or "when the user submitted the request". These can differ within the same system.

## 5. Time Zones: One Instant Can Fall on Two Different Dates

Suppose an absolute instant is `2026-11-14 18:30:00+00` (UTC). Viewed in Vietnam's time zone (UTC+07), it is `2026-11-15 01:30:00+07`. Thus, "today" in UTC and "today" in Vietnam can differ.

### 5.1. PostgreSQL: Session Time Zone

```sql
-- PostgreSQL: set time zone for the current session.
SET TIME ZONE 'UTC';

SELECT
    CURRENT_TIMESTAMP AS instant_displayed_in_utc,
    CURRENT_DATE AS date_in_utc;

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT
    CURRENT_TIMESTAMP AS same_instant_displayed_in_hcm,
    CURRENT_DATE AS date_in_hcm;
```

If both statements execute close together in the same transaction, `CURRENT_TIMESTAMP` represents the **exact same absolute instant**, while its displayed representation changes with `TimeZone`. `CURRENT_DATE` is computed as the **calendar date of that instant in the session time zone**, so it can differ near day boundaries.

If the statements run in separate transactions, the evaluation instant itself can also differ. To demonstrate the exact same instant independently of execution timing, use a fixed `TIMESTAMPTZ` literal:

```sql
-- PostgreSQL: same instant, two perspectives.
SELECT
    TIMESTAMPTZ '2026-11-14 18:30:00+00'
        AT TIME ZONE 'UTC' AS utc_local_time,
    TIMESTAMPTZ '2026-11-14 18:30:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS hcm_local_time;
```

The resulting local date-times are **2026-11-14 18:30:00** and **2026-11-15 01:30:00**, both derived from one absolute instant. In PostgreSQL, applying `AT TIME ZONE` to a `TIMESTAMPTZ` returns a `TIMESTAMP WITHOUT TIME ZONE` representing local wall time in that target zone.

### 5.2. The Database Server's Time Zone Is Not Always the User's Time Zone

An application server may run in UTC, users in Vietnam, and international customers across many time zones. If a report screen asks for "today's orders" and SQL relies solely on the connection's `CURRENT_DATE`, the output uses the **connection time zone**, not necessarily the user's date.

Clarify which rule applies:

- "Today in UTC": UTC calendar date.
- "Today in the organization's time zone": local date in a stored zone ID.
- "Today for the logged-in user": date in the user's selected time zone, validated by application policy.
- "Business day": may start at 06:00 or shift cutoff rather than midnight.

Never conflate these definitions under a vague "current date" label.

### 5.3. Time Zone Names Matter More Than Fixed Offsets

An offset like `+07:00` describes the difference at one instant, whereas an IANA name like `Asia/Ho_Chi_Minh` describes a region's rules. In regions observing DST, the same zone changes offset depending on the date. When scheduling local times over long horizons or across DST transitions, use proper **time zone names** rather than hardcoding `+02:00` or `-05:00` year-round.

## 6. Filtering "Today's" Data: Do Not Equate DATE with TIMESTAMP

A very common requirement:

> Retrieve all orders created during the current day in the system's time zone.

Assume `orders.created_at` is `TIMESTAMPTZ` in PostgreSQL.

### 6.1. Why Comparing Directly with CURRENT_DATE Fails Intent

```sql
-- Unsuitable for expressing "any time during today":
SELECT order_id
FROM orders
WHERE created_at = CURRENT_DATE;
```

`CURRENT_DATE` is a date; when compared with a timestamp, the DBMS may coerce it to **midnight** according to type and time zone rules. Consequently, this query misses all orders created at 08:00, 12:30, or 23:59 on the same day.

You could write:

```sql
-- PostgreSQL: accurate for "date displayed in session time zone",
-- but applies a cast on every column value.
SELECT order_id
FROM orders
WHERE created_at::DATE = CURRENT_DATE;
```

This is easy to read, but casting the column can prevent a standard B-tree index on `created_at` from being used directly for the predicate. On large tables, use a **half-open time interval**.

### 6.2. The `[start of day, start of next day)` Interval

```sql
-- PostgreSQL, computed in the session's time zone.
SELECT order_id, created_at
FROM orders
WHERE created_at >= CURRENT_DATE::TIMESTAMPTZ
  AND created_at <  (CURRENT_DATE + 1)::TIMESTAMPTZ
ORDER BY created_at, order_id;
```

Meaning:

- Lower bound `>=` starts at **midnight of the current day**.
- Upper bound `<` excludes **midnight of the next day**.
- Does not miss values like 23:59:59.999... due to timestamp resolution limits.
- Allows range scans on an index on `created_at`, depending on the planner.
- Both bounds convert from **calendar date** to `TIMESTAMPTZ` in the session time zone.

Do not write `BETWEEN midnight AND next_midnight` when targeting **a single day**, because `BETWEEN` is inclusive on both ends and will include 00:00 of the following day.

### 6.3. When Users Choose Their Own Time Zone

If you need "today in Asia/Ho_Chi_Minh" while the PostgreSQL session is in UTC, compute both bounds in the target time zone and compare against absolute timestamps:

```sql
-- PostgreSQL: local date of the same transaction instant in Vietnam.
WITH local_day AS (
    SELECT
        (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
            AS business_date
),
bounds AS (
    SELECT
        business_date::TIMESTAMP
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS start_at,
        (business_date + 1)::TIMESTAMP
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS end_at
    FROM local_day
)
SELECT o.order_id, o.created_at
FROM orders AS o
CROSS JOIN bounds AS b
WHERE o.created_at >= b.start_at
  AND o.created_at <  b.end_at
ORDER BY o.created_at, o.order_id;
```

Here `business_date` is determined in Vietnam's calendar; both bounds convert **local midnight** into absolute instants for comparison against `TIMESTAMPTZ`. Even in DST regions, converting each local midnight individually by zone name models calendar-day boundaries more accurately than adding a fixed 24 hours to the start instant.

**Note:** PostgreSQL's `CURRENT_TIMESTAMP` still uses transaction start. If a transaction opened before the new day began, "current day" in the query may still be **the day at transaction start**. If business rules require the date at statement execution time, consider `statement_timestamp()` or another explicitly defined reference instant.

## 7. `CURRENT_DATE` in Deadlines and Recurring Schedules

`DATE` values fit well when business logic operates on **calendar dates** without requiring second-level precision.

### 7.1. Tasks Due Today or Overdue

```sql
-- PostgreSQL: assumes tasks has due_on of type DATE.
SELECT task_id, title, due_on
FROM tasks
WHERE due_on <= CURRENT_DATE
ORDER BY due_on, task_id;
```

This retrieves tasks due **on or before the current date**. It does not distinguish how many hours overdue they are because `due_on` holds no time component.

To categorize:

```sql
SELECT
    task_id,
    title,
    due_on,
    CASE
        WHEN due_on IS NULL THEN 'NO_DEADLINE'
        WHEN due_on < CURRENT_DATE THEN 'OVERDUE'
        WHEN due_on = CURRENT_DATE THEN 'DUE_TODAY'
        ELSE 'UPCOMING'
    END AS due_status
FROM tasks;
```

`due_on IS NULL` must be handled separately if business rules treat it as having no deadline. `NULL` is not equal to any date, including `CURRENT_DATE`.

### 7.2. "Expires on a Date" vs. "Expires at an Instant"

Consider two definitions:

- **Expiration date**: a voucher is valid through **the end of 2026-11-14** in a specified time zone. Store `expires_on DATE` and check `expires_on >= CURRENT_DATE`.
- **Expiration instant**: a login session expires at exactly `2026-11-14 10:30:00+07`. Store a timestamp representing an instant and compare against the chosen reference instant, e.g., `expires_at > CURRENT_TIMESTAMP`.

```sql
-- Only appropriate when expires_at is an absolute instant.
SELECT session_id
FROM user_sessions
WHERE expires_at > CURRENT_TIMESTAMP;
```

In PostgreSQL, this "now" is **transaction start**. A long-running transaction may treat a session as valid at transaction start even though the real clock has passed expiration. In real-time authentication/expiration checks, define the exact check instant and consider passing it from the application or using `clock_timestamp()` per design.

## 8. Using in Column `DEFAULT` Definitions

Applications frequently auto-populate creation timestamps when callers omit the value.

```sql
-- PostgreSQL
CREATE TABLE audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    event_date DATE NOT NULL DEFAULT CURRENT_DATE
);
```

On insert:

```sql
INSERT INTO audit_events (event_name)
VALUES ('ORDER_SUBMITTED');

SELECT event_id, event_name, created_at, event_date
FROM audit_events;
```

The DBMS applies defaults at write time according to each expression's semantics. In PostgreSQL, these time defaults use the current transaction timestamp. This is helpful when rows produced inside one transaction should share the same recording timestamp.

**Never wrap `CURRENT_TIMESTAMP` in quotes like a string**:

```sql
-- CORRECT: SQL temporal expression.
created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP

-- WRONG intent: string literal, not a temporal expression.
created_at TIMESTAMPTZ DEFAULT 'CURRENT_TIMESTAMP'
```

The snippet above shows column definition fragments for comparison, not standalone runnable SQL statements. A string literal may be rejected when cast to timestamp or behave unexpectedly depending on the system; never substitute it for the expression.

### 8.1. Creation Defaults Do Not Auto-Update on Modification

`DEFAULT CURRENT_TIMESTAMP` applies when **`INSERT` omits a value for the column**; it does not mean the column auto-updates on every `UPDATE`.

```sql
-- PostgreSQL
CREATE TABLE notes (
    note_id BIGINT PRIMARY KEY,
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

UPDATE notes
SET content = 'Revised content'
WHERE note_id = 1;
```

The `UPDATE` above **does not automatically update `updated_at`** just because it has `DEFAULT`. Update it explicitly:

```sql
UPDATE notes
SET content = 'Revised content',
    updated_at = CURRENT_TIMESTAMP
WHERE note_id = 1;
```

If `updated_at` must refresh on every modification, use a trigger or a DBMS/ORM-specific feature. Choose among `CURRENT_TIMESTAMP`, `statement_timestamp()`, or `clock_timestamp()` based on what you want to record: transaction time, statement time, or live clock time.

MySQL also supports automatic update syntax `ON UPDATE CURRENT_TIMESTAMP` on supported column types; this **has no direct equivalent syntax in PostgreSQL**.

### 8.2. Event Time vs. Database Record Time

Suppose a service receives an event at 09:00, and a queue worker writes it to the DB at 09:10. If `occurred_at` uses `DEFAULT CURRENT_TIMESTAMP`, it records **when the DB row was written** instead of **when the event occurred**.

A clean design uses two columns:

```sql
-- PostgreSQL
CREATE TABLE incoming_events (
    event_id BIGINT PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload TEXT NOT NULL
);
```

`occurred_at` is supplied by the event producer/application per the event time contract; `recorded_at` records when the DB persisted it. These two columns answer different questions and should not be merged just because both use timestamp types.

## 9. Time in Long Transactions: A Surprising Edge Case

Suppose PostgreSQL begins a transaction at 23:59:50 in the session time zone. At 00:00:10 the next day, the same transaction runs:

```sql
SELECT
    CURRENT_DATE,
    CURRENT_TIMESTAMP,
    statement_timestamp(),
    clock_timestamp();
```

In this situation:

- `CURRENT_TIMESTAMP` still evaluates to 23:59:50 of the **previous day**.
- `CURRENT_DATE` remains the **date of transaction start** while the session time zone is unchanged.
- `statement_timestamp()` reflects the statement start after midnight.
- `clock_timestamp()` reads the live clock when called, also after midnight.

If an overnight job uses `CURRENT_DATE` to select "today's tasks" inside a long transaction, it may keep selecting **yesterday** even after midnight has passed.

This is not a bug in `CURRENT_DATE`: the expression faithfully honors its evaluation-timing contract. Clarify the requirement: do you want **the date at transaction start** or **the date at check time**? Solutions include shorter transactions, statement timestamps, passing the reference time from the application, or splitting jobs by explicit calendar periods.

**Note:** "MVCC snapshot under isolation level" and "CURRENT_TIMESTAMP evaluation instant" are distinct concepts. Do not assume that sharing the same timestamp guarantees every query in a transaction sees the exact same set of rows; data visibility depends on the transaction isolation level.

## 10. Differences Across Database Management Systems

Function names may match while evaluation timing, time zones, and return types differ. This table highlights what to verify when porting dialects:

| DBMS | Current Date | Current Date and Time | Notable Differences |
|---|---|---|---|
| **PostgreSQL** | `CURRENT_DATE` | `CURRENT_TIMESTAMP`, `now()` | Based on **transaction start**; provides `statement_timestamp()` and `clock_timestamp()` for other timings. `CURRENT_TIMESTAMP` is `TIMESTAMPTZ`. |
| **MySQL/MariaDB** | `CURRENT_DATE`, `CURDATE()` | `CURRENT_TIMESTAMP`, `NOW()` | `NOW()` and equivalents are normally pinned to **statement start**, not held across an entire transaction like PostgreSQL; session time zone affects display. |
| **SQL Server** | Commonly `CAST(GETDATE() AS date)` or version-appropriate date expressions | `CURRENT_TIMESTAMP`, `GETDATE()` | `CURRENT_TIMESTAMP` is equivalent to `GETDATE()`, reading the system clock without PostgreSQL's transaction-start pinning; `SYSDATETIME()`/`SYSUTCDATETIME()` offer higher precision and different semantics. |
| **Oracle Database** | `CURRENT_DATE` | `CURRENT_TIMESTAMP` | `CURRENT_DATE` returns Oracle's `DATE` type (which includes time components) in the **session time zone**; `CURRENT_TIMESTAMP` includes session time zone info. `SYSDATE`/`SYSTIMESTAMP` use the DB host environment's clock. |
| **SQLite** | `CURRENT_DATE` | `CURRENT_TIMESTAMP` | Current values are normally returned as **UTC date/time strings**; lacks PostgreSQL's native date/time type system. Calls to `"now"` are stable within a single `sqlite3_step()`, not a transaction-timestamp contract. |

This table shows **practical differences** rather than imposing a single ISO rule across all systems. Newer versions may also introduce additional expressions or syntax. When building multi-DBMS applications, verify documentation for your **exact version**, especially regarding fractional second precision, time zone handling, and transaction/statement evaluation semantics.

### 10.1. PostgreSQL: Explicitly Named Timestamps

```sql
SELECT
    CURRENT_DATE,
    CURRENT_TIMESTAMP,
    now(),
    transaction_timestamp(),
    statement_timestamp(),
    clock_timestamp();
```

This dialect makes the distinction among all three timings easy to observe. When consistency across a transaction is desired, sharing `CURRENT_TIMESTAMP` is an advantage; for real-time checks, verify whether that instant is fresh enough.

### 10.2. MySQL/MariaDB: `NOW()` Is Usually Statement Start

```sql
-- MySQL / MariaDB
SELECT
    CURRENT_DATE AS today,
    CURDATE() AS today_via_function,
    CURRENT_TIMESTAMP AS current_datetime,
    NOW() AS now_value,
    UTC_TIMESTAMP() AS utc_datetime;
```

`CURRENT_TIMESTAMP` and `NOW()` normally return date-time in the session time zone and stay consistent within a single statement. `UTC_TIMESTAMP()` returns UTC date-time per MySQL's function contract, fitting when UTC is genuinely desired over session time.

MySQL also has `SYSDATE()`, which returns execution-time clock values rather than `NOW()`; server flags related to `SYSDATE` can alter behavior. Never treat all "current" functions as synonyms when evaluation timing matters.

### 10.3. SQL Server: `CURRENT_TIMESTAMP` Is an Alias for `GETDATE()`

```sql
-- SQL Server / T-SQL
SELECT
    CURRENT_TIMESTAMP AS current_server_datetime,
    GETDATE() AS getdate_value,
    SYSDATETIME() AS high_precision_datetime,
    SYSUTCDATETIME() AS high_precision_utc,
    CAST(GETDATE() AS date) AS today_from_server_clock;
```

In SQL Server, `CURRENT_TIMESTAMP`/`GETDATE()` return `datetime` with finite precision; `SYSDATETIME()` and `SYSUTCDATETIME()` return higher-precision `datetime2`. **Declared precision does not equal the true resolution of the underlying hardware clock.**

Do not copy PostgreSQL `CURRENT_DATE` queries verbatim across all T-SQL versions. When a date in a non-server time zone is needed, design explicit time zone conversion rather than relying on `CAST(GETDATE() AS date)`.

### 10.4. Oracle: Watch Out for `DATE` Including Time

```sql
-- Oracle Database
SELECT
    CURRENT_DATE AS session_date_time,
    CURRENT_TIMESTAMP AS session_timestamp,
    SYSDATE AS database_system_date_time,
    SYSTIMESTAMP AS database_system_timestamp
FROM dual;
```

In Oracle, the `DATE` type includes hours, minutes, and seconds. Thus `CURRENT_DATE` **is not date-only** in the PostgreSQL `DATE` sense; to strip the time part when comparing calendar dates, `TRUNC(CURRENT_DATE)` is commonly used alongside appropriate column rules.

`CURRENT_DATE` and `CURRENT_TIMESTAMP` use the **session time zone**, whereas `SYSDATE`/`SYSTIMESTAMP` follow the DBMS environment's clock. Never assume all functions share the same time zone or return type.

### 10.5. SQLite: CURRENT Expressions Are Typically UTC Text

```sql
-- SQLite
SELECT
    CURRENT_DATE AS utc_date_text,
    CURRENT_TIMESTAMP AS utc_timestamp_text,
    date('now') AS date_now_utc,
    datetime('now') AS datetime_now_utc;
```

SQLite typically returns `CURRENT_DATE` as a `YYYY-MM-DD` string and `CURRENT_TIMESTAMP` as `YYYY-MM-DD HH:MM:SS` in UTC. Date/time storage in SQLite depends on the chosen representation (`TEXT`/`REAL`/`INTEGER`). Never interpret a string lacking a time zone suffix as "local time" merely because it looks like a timestamp.

Using the `'localtime'` modifier relies on the host environment and requires care in multi-region deployments. For applications requiring absolute instants, standardize representation and conversion rules at the data-access layer.

## 11. Temporal Expressions and Interval Arithmetic

### 11.1. PostgreSQL: Interval Arithmetic with `INTERVAL`

```sql
SELECT
    CURRENT_TIMESTAMP AS now_txn,
    CURRENT_TIMESTAMP + INTERVAL '30 minutes' AS plus_30_minutes,
    CURRENT_TIMESTAMP + INTERVAL '7 days' AS plus_7_days;
```

`INTERVAL` represents a duration. However, **adding calendar days differs from adding exact hours** in regions with DST transitions. To schedule an appointment at the same local wall-clock time tomorrow, use time zone and calendar rules rather than assuming +24 hours is always equivalent.

### 11.2. Expiration After a Duration

```sql
-- PostgreSQL: example session expiration one hour from transaction start.
INSERT INTO user_sessions (session_id, expires_at)
VALUES (1001, CURRENT_TIMESTAMP + INTERVAL '1 hour');
```

This makes sense only if business rules specify "one hour from transaction start". If expiration must start when the API received the request or when an order truly finalized, pass an explicit instant or choose a function matching that meaning.

### 11.3. Never Pass Temporal Values as Arbitrary Strings

Storing timestamps as arbitrary text like `'14/11/2026 09:30'` causes formatting, time zone, and sorting bugs. Use the native temporal column types of your target DBMS (or controlled storage conventions in SQLite) and bind typed parameters from the application.

When comparing values, avoid mixing `DATE`, `TIMESTAMP WITHOUT TIME ZONE`, and `TIMESTAMP WITH TIME ZONE` without understanding implicit casts. For example, PostgreSQL interprets a zone-less timestamp in the session time zone when comparing it against `TIMESTAMPTZ`.

## 12. Impact of Evaluation Timing on Data Consistency

### 12.1. Two Different Rows Can Share the Same Timestamp

Many programs use `created_at` for event ordering:

```sql
SELECT event_id, event_name, created_at
FROM audit_events
ORDER BY created_at;
```

If two rows share the same `created_at`, **their relative order is not guaranteed**. In PostgreSQL, rows created in the same transaction typically receive identical default timestamps. Add a tie-breaker key when deterministic ordering is required:

```sql
SELECT event_id, event_name, created_at
FROM audit_events
ORDER BY created_at, event_id;
```

This only guarantees **deterministic query sorting** by key. It does not prove real-world causal order when clock resolution is coarse or events arrive from multiple sources. When strict processing order is needed, use sequence numbers, queues, or dedicated ordering keys.

### 12.2. Evaluation Timing and Transaction Isolation

PostgreSQL's `CURRENT_TIMESTAMP` stays fixed inside a transaction across multiple statements; however, **the visible dataset** still depends on isolation levels such as `READ COMMITTED` or `REPEATABLE READ`. Never infer that "same timestamp" means "same snapshot" across all isolation levels.

Likewise, timestamps generated across concurrent transactions are not enough to establish a strict total order of all mutations, especially with latency, rollbacks, or unsynchronized clocks across hosts.

### 12.3. A Timestamp Is Not Proof of Commit Time

For example, transaction A opens at 09:00, inserts a row at 09:05, and commits at 09:10. With `DEFAULT CURRENT_TIMESTAMP` in PostgreSQL, the stored value is normally **09:00**, not 09:05 or 09:10.

If a system must record the exact **commit time**, use mechanisms tailored to the DBMS and transaction-tracking infrastructure. Never use `DEFAULT CURRENT_TIMESTAMP` and label it "commit timestamp" without verifying. Use column names like `created_at` or `recorded_at` matching the actual timing contract.

## 13. Java and JDBC: Mapping Types and Time Zones Properly

In Java applications, common mappings are:

| SQL Data to Store | Suitable Java Type | Meaning |
|---|---|---|
| Calendar date `DATE` | `java.time.LocalDate` | Date only, not bound to an absolute instant |
| Absolute instant with clear semantics | `java.time.Instant` or `OffsetDateTime` per driver/ORM | A point on the global timeline |
| Local date-time without time zone | `java.time.LocalDateTime` | Insufficient on its own to pin a global instant |
| Time zone ID | `java.time.ZoneId` in app logic, zone ID string stored separately | Supports local conversions and DST rules |

Example of an application-supplied instant:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant eventTime = Instant.now();
LocalDate localDay = eventTime
        .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toLocalDate();
```

`Instant.now()` reads the **application's** clock, whereas `CURRENT_TIMESTAMP` reads the **DBMS's** chosen clock reference. The two sources can diverge due to clock skew, network latency, or transaction-start pinning. Systems must deliberately select the **authoritative clock source** for each rule.

JDBC drivers and JPA have specific mapping details for PostgreSQL, MySQL, SQL Server, and others; never assume every DBMS returns the same JDBC type solely because `CURRENT_TIMESTAMP` was used. In particular, storing `LocalDateTime` differs from storing `Instant` when time zones are involved.

## 14. Choosing by Real-World Scenario

| Scenario | Suggested Expression/Design | Reason |
|---|---|---|
| Ticket creation date used only for daily grouping | `CURRENT_DATE` with `DATE` and a defined business time zone | No time-of-day component needed |
| Recording row creation instant inside a PostgreSQL transaction | `DEFAULT CURRENT_TIMESTAMP` | Consistent transaction-start timestamp |
| Recording each statement's start time in PostgreSQL | `statement_timestamp()` | Not stuck at the start of a long transaction |
| Reading live system time at check time in PostgreSQL | `clock_timestamp()` when genuinely required | Reads clock at evaluation time |
| Orders created on the current day | Range `>= start_of_day` and `< next_start_of_day` | Covers the entire day without fractional-second gaps |
| Login session expiring at an exact instant | Instant-based timestamp column compared against chosen reference time | Does not conflate calendar dates with instants |
| Recurring 09:00 schedule in a region | Store local date/time plus `ZoneId` or zone rules | Handles DST and recurrence accurately |
| Ordering events | Timestamp plus tie-breaker key/sequence | Timestamps can collide and are not unique sequence numbers |
| Delayed events via message queue | Separate `occurred_at` and `recorded_at` | Distinguishes occurrence time from DB write time |

In general, ask before writing SQL: **"Which time zone defines 'now', at which evaluation point, and for what business decision?"** Only then choose among `CURRENT_DATE`, `CURRENT_TIMESTAMP`, or another temporal function/source.

## 15. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Assuming `CURRENT_TIMESTAMP` always changes on every call | Misunderstands write timestamps in PostgreSQL | Distinguish transaction, statement, and wall-clock times |
| Assuming `CURRENT_DATE` always equals the user's "today" | Wrong daily reports near midnight or across time zones | Define the business time zone explicitly |
| Using `created_at = CURRENT_DATE` to fetch an entire day | May match only exact midnight | Use a half-open date interval |
| Using `BETWEEN start AND next_midnight` for one day | Includes midnight of the next day | Use `>= start AND < next_start` |
| Treating `TIMESTAMPTZ` as preserving the input zone name | Loses original region name | Store `ZoneId` separately when needed |
| Using `CURRENT_TIMESTAMP` to measure SQL duration in PostgreSQL | Two reads in one transaction can be identical | Use profiling tools or appropriate clocks |
| Using `DEFAULT CURRENT_TIMESTAMP` and expecting `updated_at` to auto-update | Does not refresh on `UPDATE` | Update explicitly, use triggers, or use DBMS features |
| Using timestamp alone as a unique sort key | Rows with identical timestamps have non-deterministic order | Add a secondary key or sequence |
| Thinking Oracle `CURRENT_DATE` matches PostgreSQL `DATE` | Misses time-of-day in Oracle `DATE` | Check types and apply proper conversions |
| Thinking SQLite `CURRENT_TIMESTAMP` returns a PostgreSQL-style zoned timestamp | Type and display assumptions fail | Understand SQLite's UTC text/temporal representation |
| Using one dialect's time functions everywhere | Syntax errors or subtle semantic bugs | Write DBMS/version-specific SQL or use proper abstraction |
| Treating row creation time as event time or commit time | Skewed timelines with queues or long transactions | Define and store separate timestamps when needed |

## 16. Self-Practice Exercises

### Exercise 1. Identify Types and Meanings

**Question:** In PostgreSQL, how does `CURRENT_DATE` differ from `CURRENT_TIMESTAMP`?

**Answer:** `CURRENT_DATE` is `DATE` and stores only a calendar date; `CURRENT_TIMESTAMP` is `TIMESTAMPTZ` and represents date and time for an absolute instant. Both derive from transaction start in PostgreSQL, with `CURRENT_DATE` resolving the calendar date of that instant in the session time zone.

### Exercise 2. Predict a Long Transaction

**Question:** PostgreSQL opens a transaction at 10:00; at 10:05 it runs `SELECT CURRENT_TIMESTAMP, statement_timestamp(), clock_timestamp()`. Which value still reflects 10:00 under the rules in this lesson?

**Answer:** `CURRENT_TIMESTAMP`. `statement_timestamp()` captures the statement start around 10:05; `clock_timestamp()` reads the live clock when called. Actual displayed precision and formatting depend on session settings, but the evaluation point meaning holds.

### Exercise 3. Retrieve Today's Orders

**Task:** PostgreSQL has `orders(created_at TIMESTAMPTZ)`. Write a filter retrieving all orders in the current day in the session time zone, excluding midnight of the next day.

**Answer:**

```sql
SELECT *
FROM orders
WHERE created_at >= CURRENT_DATE::TIMESTAMPTZ
  AND created_at <  (CURRENT_DATE + 1)::TIMESTAMPTZ;
```

This comparison uses a half-open interval and casts both date boundaries to timestamps in the session time zone.

### Exercise 4. Default Values Do Not Auto-Update

**Question:** Given a column `updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP`, after running `UPDATE table_name SET name = 'X' ...`, does `updated_at` update automatically?

**Answer:** Not by default. `DEFAULT` supplies a value on initial insert (or when `DEFAULT` is explicitly specified depending on syntax), not automatically on every `UPDATE`. Update the column explicitly, use a trigger, or use a DBMS-specific mechanism.

### Exercise 5. Two Time Zones, Two Dates

**Question:** An event occurs at `2026-11-14 18:30 UTC`. Which calendar date does it belong to in `Asia/Ho_Chi_Minh`?

**Answer:** `2026-11-15`, because local time there is `01:30` on the following day. If a report groups "today" by Vietnam time, use Vietnam day boundaries rather than taking the UTC date and treating it as Vietnam's date.

### Exercise 6. Choose the Right Timestamp

**Scenario:** A service receives a notification at 09:00 but writes it to the DB at 09:12. Processing latency statistics are required.

**Answer:** Store two separate timestamps: `occurred_at` from the event source (09:00) and `recorded_at` at persistence time (09:12 per the defined DB/app clock). A single `DEFAULT CURRENT_TIMESTAMP` column cannot tell when the event actually occurred.

### Exercise 7. Cross-DBMS SQL Reading

**Question:** Can you assume `CURRENT_TIMESTAMP` in PostgreSQL and `CURRENT_TIMESTAMP` in SQL Server always have the same type and evaluation point?

**Answer:** No. In PostgreSQL it is `TIMESTAMPTZ` pinned to transaction start. In SQL Server it is equivalent to `GETDATE()`, returning `datetime` under SQL Server's system clock semantics. Choose and map types/timings per target DBMS.

## Conclusion

`CURRENT_DATE` answers **which calendar date**, while `CURRENT_TIMESTAMP` expresses **which date-time / instant** according to DBMS semantics. Fractional-second precision alone does not define "now": you must know the **time zone** and especially the **evaluation point** (transaction start, statement start, or wall-clock read).

In PostgreSQL, `CURRENT_DATE`, `CURRENT_TIMESTAMP`, and `now()` are tied to transaction start; `statement_timestamp()` and `clock_timestamp()` address other needs. When working with MySQL, SQL Server, Oracle, or SQLite, re-verify data types, time zones, and evaluation rules. For daily reports, use half-open intervals; for second-level expirations, choose matching timestamp types and check clocks; and for business records, clearly distinguish event time, DB write time, and commit time. These practices keep temporal queries accurate and predictable in production applications.
