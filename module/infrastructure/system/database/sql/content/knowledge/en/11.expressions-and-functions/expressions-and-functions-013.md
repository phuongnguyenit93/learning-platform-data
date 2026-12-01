# Deterministic Expressions and Time-Dependent Functions

When running the same SQL statement twice with the same inputs, do we always get the same result? The answer depends on the **expression**, **data state**, **session context**, and **when the query is evaluated**.

For example, `quantity * unit_price` generally produces the same result when those two input values stay unchanged. By contrast, `CURRENT_TIMESTAMP` returns a timestamp determined by the DBMS; `clock_timestamp()` in PostgreSQL reads the live clock and can change even within a single SQL statement. If you place a time function inside `WHERE`, the matching row set changes as time passes, even if no rows were added to the table.

Distinguishing these two categories of expressions is crucial when designing **default columns**, **expression indexes**, **computed columns**, **periodic reports**, **caches**, **prepared statements**, and **repeatable tests**.

This lesson belongs to the **Expressions and Functions** chapter of Database SQL. Primary practical examples use **PostgreSQL**. Other DBMSs classify functions and evaluate timestamps differently; never assume `NOW()`, `CURRENT_TIMESTAMP`, or similar names behave identically across all platforms.

## 1. Understanding What "Deterministic" Means

A **deterministic expression** is an expression that, within a well-defined context, always produces the same output value for the same input values.

Example:

```sql
SELECT
    2 + 3                       AS addition_result,
    ABS(-12)                    AS absolute_result,
    ROUND(125.456::numeric, 2) AS rounded_result;
```

The results are `5`, `12`, and `125.46`, respectively. There is no direct dependency on a clock, random numbers, or other table rows.

With a sales table:

```sql
SELECT
    quantity,
    unit_price,
    quantity * unit_price AS line_amount
FROM order_items;
```

`line_amount` is determined from the two values of **the current row**. As long as `quantity` and `unit_price` for that row do not change, typed arithmetic multiplication returns the same result.

Conversely:

```sql
SELECT
    CURRENT_TIMESTAMP AS observed_at,
    RANDOM()          AS random_value;
```

Timestamps and random values depend on runtime context, so they cannot serve as examples of fixed input-determined calculations.

### 1.1. Three Layers to Distinguish

| Layer | Question | Example |
| --- | --- | --- |
| **Input values** | Do columns, parameters, and literals stay unchanged? | `price = 100`, `rate = 0.10` |
| **Function behavior** | Does the function depend on clocks, randomness, session state, or external data? | `CURRENT_TIMESTAMP`, `RANDOM()` |
| **Query context** | Are tables, transactions, time zones, collations, and function versions the same? | `SELECT COUNT(*) FROM orders` changes as orders are added |

A function may be deterministic with respect to its inputs while **a query using it still changes output** when table data changes. For instance, `COUNT(*)` on an actively written table can return different counts across runs; that does not mean mathematical counting itself is random.

Also distinguish:

- **Stable within a scope**: values stay constant within a defined boundary, such as one transaction.
- **Deterministic on inputs**: identical inputs and matching context always produce identical outputs.
- **Stored values**: computed once and persisted in a table; subsequent reads do not re-evaluate the expression.
- **Evaluation order**: the engine decides when expressions execute. Output stability does not justify assuming every function executes strictly in left-to-right written order.

### 1.2. Same Value vs. Different Evaluation Behavior

Two identical expressions:

```sql
SELECT 100 * (1 - 0.15::numeric);

SELECT 100 * (1 - 0.15::numeric);
```

produce the same `85.00` when arithmetic context is unchanged. With:

```sql
SELECT CURRENT_TIMESTAMP;
```

two runs in **two different transactions** normally reflect two different timestamps in PostgreSQL. Yet running it multiple times **within the same transaction** returns the exact same `CURRENT_TIMESTAMP`, even as real time advances outside.

Therefore, you cannot judge from the phrase "time function" alone that it changes every time it is called.

## 2. PostgreSQL Function Volatility: IMMUTABLE, STABLE, VOLATILE

PostgreSQL uses a **function volatility** classification in function definitions and query optimization. This mechanism explains why the engine may precompute, reuse, or restrict certain expressions.

| Volatility | PostgreSQL Semantic Promise | Common Examples |
| --- | --- | --- |
| **`IMMUTABLE`** | Same arguments always return the same result, independent of mutable context | `ABS` on numbers, many arithmetic operations |
| **`STABLE`** | Same arguments return the same result within **a single statement**; may differ across statements | `CURRENT_TIMESTAMP`, `statement_timestamp()`, read-only table lookup functions |
| **`VOLATILE`** | Result can change between calls even within one statement, or function has side effects | `RANDOM()`, `clock_timestamp()`, `nextval(...)` |

This is a **semantic contract** declared to PostgreSQL, not a decorative label. The optimizer relies on this label to choose how expressions are evaluated.

### 2.1. IMMUTABLE

Arithmetic example:

```sql
SELECT
    ABS(-5) AS magnitude,
    ROUND(42.357::numeric, 2) AS rounded;
```

`ABS(-5)` always returns `5`, and `NUMERIC` rounding in this example returns `42.36` as long as types and function semantics remain unchanged.

PostgreSQL can **precompute (constant-fold)** expressions passing constant arguments to `IMMUTABLE` functions, making execution more efficient.

A function must never be marked `IMMUTABLE` if it actually depends on:

- Current time.
- Random numbers or sequences.
- Mutable table data.
- Session settings, time zones, or formats not fully captured by function arguments.
- Mutable external sources.

Mislabeling a function can cause stale precomputed values to be reused in execution plans—especially dangerous with prepared statements and plan caching.

### 2.2. STABLE

A `STABLE` function promises to return the same result for the same arguments **within a single SQL statement**. It may depend on state that is not permanently fixed, such as PostgreSQL-defined timestamps or data visible under the statement's snapshot.

Example:

```sql
SELECT
    CURRENT_TIMESTAMP AS tx_timestamp,
    statement_timestamp() AS stmt_timestamp;
```

In PostgreSQL:

- `CURRENT_TIMESTAMP` matches `transaction_timestamp()` and `now()` in value.
- `statement_timestamp()` is the start time of **the current statement**.
- Both stay stable within one statement, though the time spans they represent differ.

A read-only function querying a table can be marked `STABLE` if it meets PostgreSQL's requirements and performs no writes. Never treat a `SELECT`-querying function as `IMMUTABLE`: table query results can change across statements and transactions.

### 2.3. VOLATILE

A `VOLATILE` function can return different results on consecutive calls or produce side effects, such as drawing sequence values.

```sql
SELECT
    RANDOM() AS random_1,
    RANDOM() AS random_2,
    clock_timestamp() AS wall_clock;
```

`RANDOM()` returns pseudo-random numbers; the two columns will typically differ. `clock_timestamp()` reads live wall-clock time at evaluation and can advance within a long statement.

A sequence in PostgreSQL:

```sql
CREATE TEMP SEQUENCE demo_seq START WITH 100;

SELECT
    nextval('demo_seq'::regclass) AS first_number,
    nextval('demo_seq'::regclass) AS second_number;
```

Typically the results are `100` and `101`. `nextval` mutates sequence state, so it cannot be deterministic from the sequence name alone. Issued numbers can also leave gaps even when the surrounding transaction rolls back.

**Note:** `VOLATILE` does not mean a function **must** return a different value every time; it means PostgreSQL cannot assume it will stay the same. Two `RANDOM()` calls can still occasionally match, and two rapid wall-clock reads can display the same value at finite resolution.

## 3. Timestamps in PostgreSQL: Transaction, Statement, and Wall Clock

Imagine a transaction spanning multiple statements. Three distinct questions exist:

1. **When did the transaction start?**
2. **When did the current SQL statement start?**
3. **What does the system clock show at the exact moment the function runs?**

PostgreSQL provides three corresponding function groups:

| PostgreSQL Syntax | Time Represented | Behavior in a Long Transaction |
| --- | --- | --- |
| `CURRENT_TIMESTAMP` | Start time of current transaction | Unchanged |
| `now()` | Equivalent to `transaction_timestamp()` | Unchanged |
| `transaction_timestamp()` | Start time of current transaction | Unchanged |
| `statement_timestamp()` | Start time of current SQL statement | Can advance between statements |
| `clock_timestamp()` | Live wall clock at evaluation time | Can advance even within one statement |
| `CURRENT_DATE` | Date corresponding to transaction start in session time zone | Stable within transaction |
| `LOCALTIME` / `LOCALTIMESTAMP` | Zone-less local time/date-time based on transaction start | Stable within transaction |
| `timeofday()` | Text string describing live wall clock when called | Can change and is not a timestamp type |

The key insight is that **`now()` in PostgreSQL does not read the latest wall-clock "current time" on every call**. It returns **when the transaction started**.

### 3.1. Demonstration Inside One Transaction

Run each statement sequentially in the same PostgreSQL session:

```sql
BEGIN;

SELECT
    transaction_timestamp() AS transaction_start,
    statement_timestamp() AS statement_start,
    clock_timestamp() AS actual_clock;

-- Other work can occur between the two SELECTs.

SELECT
    transaction_timestamp() AS transaction_start_again,
    statement_timestamp() AS statement_start_again,
    clock_timestamp() AS actual_clock_again;

COMMIT;
```

Expected behavior:

- `transaction_start` and `transaction_start_again` are equal.
- `statement_start` and `statement_start_again` reflect the starts of two separate statements and typically differ.
- `actual_clock` and `actual_clock_again` reflect the actual call times.

If both `SELECT` statements run very quickly, displayed values may look close; never use a single timing observation as absolute proof of when the engine evaluated each part.

### 3.2. One Statement Across Multiple Rows

```sql
SELECT
    n,
    transaction_timestamp() AS tx_time,
    statement_timestamp() AS stmt_time,
    clock_timestamp() AS wall_time
FROM generate_series(1, 5) AS g(n);
```

`transaction_timestamp()` and `statement_timestamp()` are designed to remain stable within a single statement. `clock_timestamp()` can advance between row evaluations.

On a tiny 5-row set, `wall_time` may **display identically** if calls happen close together at output resolution. The key is that it carries **no stability guarantee** like the other two functions.

### 3.3. Timeline Diagram

```text
t0                 t1                    t2              t3
|------------------|---------------------|---------------|
BEGIN             SELECT A              SELECT B         COMMIT

transaction_timestamp()  ─────── t0 in both A and B ───────
statement_timestamp()            t1 in A; t2 in B
clock_timestamp()                reads wall clock on every call
```

When a transaction lasts several minutes, `CURRENT_TIMESTAMP` in later statements still points minutes into the past. This has major implications for expiration checks, log timestamps, and "recent" filters.

## 4. Sample Dataset for Comparing Temporal Expressions

To make exercises produce deterministic outputs, do not use the live machine clock as the test reference. Create an event table and a **fixed reference timestamp** specified by the lesson.

```sql
CREATE TEMP TABLE demo_activity (
    event_id    INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    status      TEXT NOT NULL
        CHECK (status IN ('success', 'pending', 'failed'))
);

INSERT INTO demo_activity
    (event_id, user_id, occurred_at, status)
VALUES
    (1, 10, TIMESTAMPTZ '2025-05-10 10:45:00+00', 'success'),
    (2, 10, TIMESTAMPTZ '2025-05-10 11:20:00+00', 'success'),
    (3, 11, TIMESTAMPTZ '2025-05-10 11:59:00+00', 'pending'),
    (4, 12, TIMESTAMPTZ '2025-05-10 12:00:00+00', 'success'),
    (5, 12, TIMESTAMPTZ '2025-05-10 12:15:00+00', 'success'),
    (6, 13, TIMESTAMPTZ '2025-05-09 11:30:00+00', 'success'),
    (7, 14, TIMESTAMPTZ '2025-05-10 09:30:00+00', 'failed');
```

Reference timestamp convention:

```sql
SELECT TIMESTAMPTZ '2025-05-10 12:00:00+00' AS as_of;
```

**`as_of` is not the system's current time.** It is a fixed value so learners can compute answers on paper and get the exact same result whether running the lesson today, tomorrow, or on another machine.

Data:

| Event | UTC Time | Status | Relative to `as_of` |
| ---: | --- | --- | --- |
| 1 | 2025-05-10 10:45 | success | 75 minutes before |
| 2 | 2025-05-10 11:20 | success | 40 minutes before |
| 3 | 2025-05-10 11:59 | pending | 1 minute before |
| 4 | 2025-05-10 12:00 | success | Equal to `as_of` |
| 5 | 2025-05-10 12:15 | success | 15 minutes after |
| 6 | 2025-05-09 11:30 | success | 24 hours 30 minutes before |
| 7 | 2025-05-10 09:30 | failed | 150 minutes before |

In PostgreSQL, `TIMESTAMPTZ` stores an absolute instant; on `SELECT`, display formatting depends on the session time zone. Values in the table above are shown in UTC for clarity.

## 5. Expressions with Fixed Timestamps: Verifiable Results

Question: "As of 12:00 UTC on 2025-05-10, which events occurred in **the hour immediately preceding that instant**?"

Use a **left-closed, right-open** time interval:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2025-05-10 12:00:00+00' AS as_of
)
SELECT
    e.event_id,
    e.status,
    e.occurred_at
FROM demo_activity AS e
CROSS JOIN params AS p
WHERE e.occurred_at >= p.as_of - INTERVAL '1 hour'
  AND e.occurred_at <  p.as_of
ORDER BY e.occurred_at, e.event_id;
```

The checked interval is:

```text
[2025-05-10 11:00:00 UTC, 2025-05-10 12:00:00 UTC)
```

Only `event_id = 2` and `event_id = 3` match:

- Event `2` at `11:20` falls within the preceding hour.
- Event `3` at `11:59` also falls within the interval.
- Event `4` at exact `12:00` is excluded because of `< p.as_of`.
- All other events lie outside the window.

Adding `status = 'success'` leaves only event `2`:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2025-05-10 12:00:00+00' AS as_of
)
SELECT e.event_id
FROM demo_activity AS e
CROSS JOIN params AS p
WHERE e.status = 'success'
  AND e.occurred_at >= p.as_of - INTERVAL '1 hour'
  AND e.occurred_at <  p.as_of
ORDER BY e.event_id;
```

This approach is **reproducible**, because `as_of` is explicitly declared. As long as sample data and inputs stay constant, the expected ID set never changes.

### 5.1. Replacing a Fixed Reference with Current Time

In a live application, the requirement might be "events in the last hour":

```sql
SELECT event_id, status, occurred_at
FROM demo_activity
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '1 hour'
  AND occurred_at <  CURRENT_TIMESTAMP
ORDER BY occurred_at, event_id;
```

This query is valid in PostgreSQL, yet its output **cannot be checked against a static table like above** without knowing the exact transaction start time. As real time passes, the matching set changes.

Furthermore, in long transactions, `CURRENT_TIMESTAMP` stays at transaction start. Thus "the last hour" here means **one hour before transaction start**, not necessarily one hour before the `SELECT` statement was sent to the database.

If you want **statement start time**, use:

```sql
SELECT event_id
FROM demo_activity
WHERE occurred_at >= statement_timestamp() - INTERVAL '1 hour'
  AND occurred_at <  statement_timestamp();
```

`statement_timestamp()` is stable within the statement and reflects statement arrival more accurately during long transactions. Picking which timestamp to use is a **business rule**, not merely syntax preference.

### 5.2. Passing an `as_of` Parameter from the Application

A flexible design lets the application, scheduler, or reporting job pass **one reference timestamp** as a parameter into SQL. The query uses **the exact same reference** across all predicates.

PostgreSQL `PREPARE` example:

```sql
PREPARE events_in_last_hour(timestamptz) AS
SELECT event_id, occurred_at
FROM demo_activity
WHERE occurred_at >= $1 - INTERVAL '1 hour'
  AND occurred_at <  $1
ORDER BY occurred_at, event_id;

EXECUTE events_in_last_hour(
    TIMESTAMPTZ '2025-05-10 12:00:00+00'
);

DEALLOCATE events_in_last_hour;
```

The output returns events `2` and `3`, identical to the CTE example. In application code, bind parameters via parameterized query APIs rather than concatenating user input strings into SQL.

Benefits: reports can be rerun for historical timestamps, outputs can be compared reliably, tests can inject mock times, and reporting cutoffs are transparent to users.

## 6. CURRENT_DATE, CURRENT_TIME, CURRENT_TIMESTAMP, and Time Zones

Temporal function names make it easy to confuse **calendar dates**, **local wall times**, **absolute instants**, and **time-zone display**.

In PostgreSQL:

| Expression | Return Type | Notes |
| --- | --- | --- |
| `CURRENT_DATE` | `DATE` | Date at transaction start in session time zone |
| `CURRENT_TIME` | `TIME WITH TIME ZONE` | Time with offset based on transaction start |
| `LOCALTIME` | `TIME WITHOUT TIME ZONE` | Local time without time zone |
| `CURRENT_TIMESTAMP` | `TIMESTAMP WITH TIME ZONE` | Transaction start instant |
| `LOCALTIMESTAMP` | `TIMESTAMP WITHOUT TIME ZONE` | Local date-time at transaction start, without time zone |

Two sessions in different time zones can render **the same instant** as two different date-time strings.

Example with a fixed instant:

```sql
SELECT
    TIMESTAMPTZ '2025-05-09 18:30:00+00'
        AT TIME ZONE 'UTC' AS utc_local_time,
    TIMESTAMPTZ '2025-05-09 18:30:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS vietnam_local_time;
```

Calendar results:

| Display Time Zone | Displayed Date-Time |
| --- | --- |
| UTC | 2025-05-09 18:30:00 |
| Asia/Ho_Chi_Minh | 2025-05-10 01:30:00 |

Both displays represent **the exact same real instant**. `AT TIME ZONE` on `TIMESTAMPTZ` returns a `TIMESTAMP WITHOUT TIME ZONE` representing local wall time here.

### 6.1. "Today" Requires a Business Time Zone

For an application in Vietnam, "events on May 10, 2025" usually means the window in **`Asia/Ho_Chi_Minh`**, not necessarily the UTC date.

Day boundaries converted to absolute instants:

```sql
SELECT
    TIMESTAMP '2025-05-10 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS day_start,
    TIMESTAMP '2025-05-11 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS next_day_start;
```

These correspond to `2025-05-09 17:00 UTC` and `2025-05-10 17:00 UTC`.

Filtering by both boundaries:

```sql
SELECT event_id, occurred_at
FROM demo_activity
WHERE occurred_at >= (
        TIMESTAMP '2025-05-10 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )
  AND occurred_at < (
        TIMESTAMP '2025-05-11 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )
ORDER BY occurred_at, event_id;
```

With the sample data, IDs falling on May 10 in Vietnam time are `1, 2, 3, 4, 5, 7`; event `6` falls on May 9 in Vietnam time and is excluded.

### 6.2. What Happens If You Only Use `CURRENT_DATE`?

```sql
SELECT CURRENT_DATE;
```

`CURRENT_DATE` depends on **transaction start time** and PostgreSQL's session time zone. If a transaction begins before midnight and runs into the next day, `CURRENT_DATE` inside that transaction still reports the start date.

Never assume "transaction date", "SQL statement date", and "user's local date" are always identical. Reporting specifications must define both the **reference instant** and **time zone**.

### 6.3. INTERVAL '1 day' and '24 hours' Can Differ

With zoned timestamps and regions observing **daylight saving time (DST)**, "tomorrow at the same local time" can be **23 or 25 real hours** later, not always 24 hours.

In PostgreSQL, adding `INTERVAL '1 day'` vs. `INTERVAL '24 hours'` to `TIMESTAMPTZ` can diverge across DST transitions depending on session time zone.

Therefore, clarify the requirement:

- "Last 24 hours" is an **elapsed duration** of 24 real hours.
- "Current local calendar day" is a **calendar interval**, which may not equal 24 hours in DST regions.

`Asia/Ho_Chi_Minh` has no modern DST transitions, yet global systems cannot ignore this distinction.

## 7. DEFAULT Columns: When Are Time Functions Evaluated?

A common use of DBMS time functions is setting defaults on insert:

```sql
CREATE TEMP TABLE demo_jobs (
    job_id      INTEGER PRIMARY KEY,
    description TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMPTZ
);

INSERT INTO demo_jobs (job_id, description)
VALUES (1, 'Import file A');

SELECT job_id, description, created_at, updated_at
FROM demo_jobs;
```

In PostgreSQL, `DEFAULT CURRENT_TIMESTAMP` computes **a timestamp stored into the row at `INSERT`**, based on the current transaction. Every subsequent read of `created_at` retrieves that stored value rather than re-running `CURRENT_TIMESTAMP` like a virtual computed column.

Inserting rows in a different transaction can produce a different default timestamp.

### 7.1. Multiple INSERTs in One Transaction Can Share created_at

```sql
BEGIN;

INSERT INTO demo_jobs (job_id, description)
VALUES (2, 'Import file B');

INSERT INTO demo_jobs (job_id, description)
VALUES (3, 'Import file C');

SELECT job_id, created_at
FROM demo_jobs
WHERE job_id IN (2, 3)
ORDER BY job_id;

COMMIT;
```

With `DEFAULT CURRENT_TIMESTAMP`, rows `2` and `3` receive **the same transaction timestamp** even if time passes between the two inserts.

This is not a bug: it reflects how PostgreSQL defines `CURRENT_TIMESTAMP`. If business logic needs each statement's start time, consider `DEFAULT statement_timestamp()`; if it needs the live clock when evaluated, consider `DEFAULT clock_timestamp()`. Align the choice with audit and precision requirements.

### 7.2. DEFAULT Does Not Auto-Update on UPDATE

```sql
UPDATE demo_jobs
SET description = 'Import file A - completed'
WHERE job_id = 1;
```

This command **does not automatically modify** `updated_at`. To track modifications, use an explicit mechanism:

```sql
UPDATE demo_jobs
SET description = 'Import file A - completed',
    updated_at = statement_timestamp()
WHERE job_id = 1;
```

Or use a well-designed database trigger. Never confuse `DEFAULT` with "auto-update on every row modification".

### 7.3. Event Time vs. Database Persistence Time

A system ingesting logs or transactions often needs at least two columns:

```sql
CREATE TEMP TABLE imported_events (
    event_id     INTEGER PRIMARY KEY,
    occurred_at  TIMESTAMPTZ NOT NULL,
    received_at  TIMESTAMPTZ NOT NULL DEFAULT statement_timestamp()
);
```

- `occurred_at`: when the event **actually occurred**, according to the source.
- `received_at`: when the database received / began processing the insert statement.

When data arrives delayed, the two timestamps can differ by minutes or days. Never use `DEFAULT CURRENT_TIMESTAMP` as a substitute for `occurred_at` when the producer supplies the actual event time.

## 8. Why Is CURRENT_TIMESTAMP Unsuitable in Every Expression Context?

Not every SQL construct permits time-dependent functions.

### 8.1. DEFAULT Allows Evaluating at INSERT Time

Valid PostgreSQL example:

```sql
CREATE TEMP TABLE audit_rows (
    audit_id INTEGER PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

The default expression runs on insert; the resulting value is **stored** in the column.

### 8.2. Generated Columns Require Appropriate Immutability

PostgreSQL requires **stored generated column** expressions to use `IMMUTABLE` functions. The following example intentionally demonstrates an error:

```sql
-- INTENTIONALLY INVALID in PostgreSQL:
CREATE TABLE bad_generated_example (
    id INTEGER PRIMARY KEY,
    expires_at TIMESTAMPTZ
        GENERATED ALWAYS AS (
            CURRENT_TIMESTAMP + INTERVAL '7 days'
        ) STORED
);
```

`CURRENT_TIMESTAMP` depends on the transaction, so it cannot serve in an `IMMUTABLE` generated expression. To store each row's expiration time, you can:

- Record `created_at` on insert.
- Compute `expires_at` once at write time per business rules.
- Or compare `created_at` against a check timestamp in read queries.

Valid design example when computing expiration at row creation:

```sql
CREATE TEMP TABLE expiring_tokens (
    token_id INTEGER PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL
        DEFAULT (CURRENT_TIMESTAMP + INTERVAL '7 days')
);
```

Both defaults are evaluated once during `INSERT` in the transaction; they do not shift as time passes. Applications must recognize that `expires_at` is **persisted once**, not "now plus seven days" on every read.

### 8.3. Expression Indexes and Partial Indexes Reject Dynamic Clocks

An index must preserve consistency with stored column values and the indexed expression. If index membership changed silently merely because a clock ticked forward, the database could not maintain the index without continuously rewriting rows.

The following example **intentionally errors** in PostgreSQL:

```sql
-- INTENTIONALLY INVALID:
CREATE INDEX bad_recent_events_idx
ON demo_activity (event_id)
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '7 days';
```

PostgreSQL requires functions in **index expressions and partial index predicates** to be `IMMUTABLE`. `CURRENT_TIMESTAMP` is only `STABLE`, so it is disallowed.

The standard approach indexes the temporal column and supplies dynamic bounds at query time:

```sql
CREATE INDEX idx_demo_activity_occurred_at
    ON demo_activity (occurred_at);

SELECT event_id
FROM demo_activity
WHERE occurred_at >= statement_timestamp() - INTERVAL '7 days'
  AND occurred_at <  statement_timestamp()
ORDER BY occurred_at;
```

The index holds stored `occurred_at` values. The query computes **time bounds at read time**, allowing the optimizer to consider an index scan. Whether the planner actually uses the index depends on table size, statistics, and cost estimates.

### 8.4. Temporal Transformations Can Also Depend on Context

Two similar-looking expressions can have different dependency levels:

```sql
-- Zone-less Timestamp: extracts month directly from the given calendar value.
SELECT DATE_TRUNC(
    'month',
    TIMESTAMP '2025-05-10 12:30:00'
);

-- Timestamptz: local month/day depends on time zone interpretation.
SELECT DATE_TRUNC(
    'month',
    TIMESTAMPTZ '2025-05-10 12:30:00+00'
);
```

In PostgreSQL, many `TIMESTAMPTZ` operations consult the session time zone; consequently some variants are not classified `IMMUTABLE`. Never assume "`DATE_TRUNC` is always deterministic" without checking input types and time zones.

If storing local calendar dates for reports, define the **business time zone** and update rules if policies change. When using computed columns or expression indexes, verify exact volatility rules against PostgreSQL and input types.

## 9. Query Results Can Change Even When Data Never Changes

Consider a completely static `demo_activity` table. At time A, event `2` falls inside "the last hour"; once enough time passes, that event drops out of the window.

```sql
SELECT COUNT(*) AS recent_count
FROM demo_activity
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '1 hour'
  AND occurred_at <  CURRENT_TIMESTAMP;
```

The count depends on execution time and transaction start. No rows need to be inserted or deleted for `recent_count` to change.

Queries can be classified by their dependencies:

| Query | Depends On | Changes When |
| --- | --- | --- |
| `SELECT 2 * 3` | Literals and arithmetic operators | Normally never |
| `SELECT quantity * unit_price FROM items` | Table column values | Row data changes |
| `SELECT COUNT(*) FROM orders` | Table state and snapshot | Other transactions commit visible changes |
| `SELECT CURRENT_TIMESTAMP` | Transaction start instant | Moving to a new transaction |
| `SELECT statement_timestamp()` | Statement start instant | Moving to a new statement |
| `SELECT clock_timestamp()` | Live wall clock on call | Time advances |
| `SELECT RANDOM()` | Pseudo-random number generator | Each invocation |
| `SELECT nextval('seq')` | Sequence state | Each value allocation |

This explains PostgreSQL runtime behavior rather than assigning a single metadata volatility tag to whole queries.

### 9.1. Impact on Caching

If an application caches:

```sql
SELECT COUNT(*)
FROM demo_activity
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '24 hours';
```

the cached result becomes **temporally stale** even with zero writes to the table. Cache invalidation triggered solely by `INSERT`/`UPDATE`/`DELETE` misses clock-driven staleness.

Design options:

- Pass an explicit `as_of` and cache by **report timestamp** and data version.
- Use a cache TTL (*Time-To-Live*) matching user freshness expectations.
- Precompute for fixed closed periods (such as finalized daily reports) if business rules allow.
- Display the calculation timestamp clearly, e.g., "Metrics as of 12:00 UTC".

No single TTL fits every query; minute-by-minute dashboards and monthly summaries have different needs.

### 9.2. Views and Materialized Views

A **regular view** is a saved query re-evaluated on demand. When querying a view using `CURRENT_TIMESTAMP`, the timestamp depends on the reading transaction.

A **materialized view** stores precomputed results captured at creation or refresh time, so temporal expressions inside its definition do not auto-advance on each `SELECT` from the materialized view.

Conceptual example:

```sql
-- PostgreSQL: this SELECT is a dynamic temporal expression.
CREATE VIEW demo_recent_activity AS
SELECT event_id, occurred_at
FROM demo_activity
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '1 day';
```

Note: because `demo_activity` is a temporary table, `CREATE VIEW` here is mainly for same-session illustration; in production schemas, views and materialized views should reference persistent base tables per schema policy.

A materialized view retains a **snapshot from refresh time**. If "trailing 24 hours" must be live on every view, schedule periodic refreshes or query live tables directly; never assume a materialized view ticks forward on its own.

## 10. Choosing the Right Timestamp for Business Logic

The "right" time function depends on **which moment must be recorded**.

| Requirement | Typical Fit in PostgreSQL | Reason |
| --- | --- | --- |
| Every record in a transaction shares one timestamp | `transaction_timestamp()` / `CURRENT_TIMESTAMP` | Represents transaction start |
| Capture the start of each SQL statement | `statement_timestamp()` | Not pinned to a long-running transaction start |
| Capture the wall clock when an expression executes | `clock_timestamp()` | Advances even within one statement |
| Reproducible reports with identical reruns | Fixed `as_of` parameter | Independent of when the report is rerun |
| Business day in a specific country/time zone | `as_of` instant paired with business time zone | Avoids session time zone dependence |
| When an event occurred at the source | Producer-supplied timestamp, validated | Separates event time from ingestion time |
| When data arrived at the database | `statement_timestamp()` or app-agreed instant | Represents start of write processing |
| Measuring elapsed duration inside SQL execution | `clock_timestamp()` at measurement points | Transaction timestamps stay static and cannot measure wait time |

### 10.1. Measuring Elapsed Intervals

In PostgreSQL, subtracting two `clock_timestamp()` reads measures elapsed wall time:

```sql
DO $$
DECLARE
    started_at TIMESTAMPTZ;
    finished_at TIMESTAMPTZ;
BEGIN
    started_at := clock_timestamp();

    PERFORM pg_sleep(0.1);

    finished_at := clock_timestamp();

    RAISE NOTICE 'Elapsed: %', finished_at - started_at;
END;
$$;
```

This is purely a test-session timing example. `clock_timestamp()` reads the OS wall clock, which can jump due to time sync, so it is **not a guaranteed monotonic clock API** for precise benchmarking. For production profiling, use tracing/metrics tools or monotonic clocks in the application.

Using `transaction_timestamp()` for both reads inside the same transaction would yield `0` despite the sleep, because both reads return the transaction start time.

### 10.2. Default Timestamps Do Not Prove Commit Order

Two concurrent transactions:

```text
Transaction A: BEGIN at 10:00; INSERT at 10:02; COMMIT at 10:05
Transaction B: BEGIN at 10:01; INSERT at 10:01; COMMIT at 10:03
```

If both use `created_at DEFAULT CURRENT_TIMESTAMP` in PostgreSQL, row A gets `created_at = 10:00` and row B gets `created_at = 10:01`, even though B committed **before** A.

A transaction-start default timestamp is not a commit-order log. When business logic requires strict commit ordering, use transaction logs, sequence/queue ordering, or commit-tracking mechanisms—never infer commit order solely from `created_at`.

## 11. User-Defined Functions: Never Declare Volatility Arbitrarily

In PostgreSQL, function authors can specify `IMMUTABLE`, `STABLE`, or `VOLATILE` in `CREATE FUNCTION`. Choosing the right label is the developer's responsibility.

### 11.1. Pure Computational Functions

Example calculating discounted price:

```sql
CREATE OR REPLACE FUNCTION demo_discounted_amount(
    price NUMERIC,
    discount_rate NUMERIC
)
RETURNS NUMERIC
LANGUAGE sql
IMMUTABLE
STRICT
AS $$
    SELECT ROUND(price * (1 - discount_rate), 2);
$$;
```

`IMMUTABLE` fits because the function depends solely on two numeric arguments and deterministic arithmetic in this context. `STRICT` means if any argument is `NULL`, PostgreSQL returns `NULL` immediately without executing the function body.

```sql
SELECT
    demo_discounted_amount(100, 0.10) AS discounted,
    demo_discounted_amount(100, NULL) AS unknown_discount;
```

The results are `90.00` and `NULL`.

If business rules forbid negative discounts or rates > 1, add input validation or constraints; `IMMUTABLE` describes functional purity, not business parameter validity.

### 11.2. Functions Reading Time-Varying Table Data

A function looking up values in a table can return different outputs across transactions when the table updates. Never mark it `IMMUTABLE` just because it accepts explicit arguments and performs no writes.

For read-only lookups needing statement-level snapshot consistency, `STABLE` may fit depending on function behavior and transaction design. For functions mutating data, advancing sequences, or needing to observe intra-statement changes, choose `VOLATILE`.

### 11.3. Wrongly Marking Functions IMMUTABLE Causes Subtle Bugs

A dangerous anti-pattern is writing a function returning `CURRENT_DATE` and marking it `IMMUTABLE` to force it into a generated column or index. PostgreSQL may trust the declaration and precompute the result, even though **the real value changes daily**.

Never "promote" a `STABLE` or `VOLATILE` function to `IMMUTABLE` just to bypass a DDL error. Fix the expression design, pass the timestamp as an argument, or store a persisted column instead of making a false immutability promise.

### 11.4. Session State and Config Are Hidden Inputs

A function that never reads a clock can still depend on time zone, collation, locale, `DateStyle`, or other settings. For example, converting `TIMESTAMPTZ` to a local calendar date depends on the active time zone.

If a function relies on configuration not passed as an argument, it cannot be assumed universally immutable with respect to visible arguments. For long-lived reusable functions, **pass required time zones or formats as explicit parameters** and verify actual DBMS volatility rules.

## 12. Limitations of CASE, COALESCE, and "Order of Evaluation"

Learners sometimes try using boolean logic to force the engine to evaluate one expression only after another:

```sql
WHERE denominator <> 0
  AND numerator / denominator > 10
```

Never rely on the written order of `AND` clauses to guard division. SQL is declarative; the optimizer can reorder predicates while preserving logical equivalence.

Write division safely at the data expression level:

```sql
SELECT
    numerator / NULLIF(denominator, 0) AS safe_ratio
FROM (
    VALUES
        (100.0, 0.0),
        (100.0, 4.0)
) AS values_table(numerator, denominator);
```

When the denominator is `0`, `NULLIF` returns `NULL` and division returns `NULL`. This prevents division-by-zero errors reliably without assuming evaluation order.

### 12.1. CASE Expresses Branching, Not an Absolute Evaluation Shield

`CASE` selects outputs conditionally:

```sql
SELECT
    CASE
        WHEN status = 'success' THEN 'Completed'
        WHEN status = 'failed' THEN 'Failed'
        ELSE 'In progress'
    END AS status_label
FROM demo_activity;
```

Distinguish **branch selection rules** from **when the engine evaluates subexpressions**. PostgreSQL can precompute constant subexpressions during planning, so `CASE` is not an absolute barrier against errors from expressions folded early.

If an operation can fail, make the calculation itself safe with proper types and guard functions. For time-dependent expressions, bind one stable `as_of` value shared across all branches when business logic requires a single point in time.

### 12.2. COALESCE Does Not Turn Dynamic Time into Immutable Constants

```sql
SELECT COALESCE(NULL::timestamptz, CURRENT_TIMESTAMP);
```

Here `COALESCE` picks the transaction timestamp because the first argument is `NULL`. Yet the overall expression remains transaction-dependent; wrapping it in `COALESCE` does not make it `IMMUTABLE`.

Volatility of a compound expression depends on **all inner components**.

## 13. Prepared Statements, Constant Folding, and "Frozen" Results

Applications frequently prepare a statement once and execute it many times:

```sql
PREPARE recent_count(timestamptz) AS
SELECT COUNT(*)
FROM demo_activity
WHERE occurred_at >= $1 - INTERVAL '1 hour'
  AND occurred_at < $1;
```

Each execution with the same `as_of` and data snapshot produces verifiable results:

```sql
EXECUTE recent_count(
    TIMESTAMPTZ '2025-05-10 12:00:00+00'
);
-- 2 events

DEALLOCATE recent_count;
```

If a prepared statement uses `CURRENT_TIMESTAMP` inside a predicate, PostgreSQL preserves `STABLE` semantics across each execution's transaction. **Do not assume time freezes permanently at `PREPARE` time.**

The real danger occurs when a developer **wrongly marks a time-dependent function `IMMUTABLE`**. The optimizer can fold constant arguments at plan time and cache that stale timestamp in the plan, causing long-lived queries to drift from reality.

When a reused query seems "stuck in time", check:

1. Is a long transaction keeping `CURRENT_TIMESTAMP` legitimately pinned to an old start time?
2. Is the application passing a stale cached `as_of` parameter?
3. Is an application cache or materialized view serving old results?
4. Was a custom function wrongly marked `IMMUTABLE`?
5. Are event data or session time zones different from expectations?

Never "fix" this by blindly replacing every `CURRENT_TIMESTAMP` with `clock_timestamp()`: that allows time boundaries to shift **between rows**, breaking intra-query consistency.

## 14. Behavior Across SQL Database Management Systems

"Deterministic" and "current time" concepts exist across platforms, though function suites and execution rules differ.

| DBMS | Classification / Mental Model | Notable Temporal Functions |
| --- | --- | --- |
| **PostgreSQL** | `IMMUTABLE`, `STABLE`, `VOLATILE` for functions; governs optimization, indexes, and generated columns | `CURRENT_TIMESTAMP`/`now()` per transaction; `statement_timestamp()` per statement; `clock_timestamp()` per call |
| **SQL Server** | Distinguishes deterministic vs. nondeterministic functions; affects indexed views, indexed computed columns, etc. | `GETDATE()`, `SYSDATETIME()`, `SYSUTCDATETIME()` are runtime-dependent time functions |
| **MySQL** | Tracks determinism for stored routines, generated columns, and indexes | `NOW()`/`CURRENT_TIMESTAMP` usually pinned to statement start; `SYSDATE()` reads live clock per config |
| **Oracle Database** | Allows `DETERMINISTIC` on user functions; developer must ensure accuracy of the promise | `SYSDATE` uses DB server clock; `SYSTIMESTAMP` includes time zone; `CURRENT_TIMESTAMP` uses session time zone |
| **SQLite** | Classifies deterministic functions for expression indexes, generated columns, and certain DDL contexts | `datetime('now')`, `CURRENT_TIMESTAMP`, and temporal functions are time-dependent with context-specific rules |

### 14.1. SQL Server: Date/Time Functions Are Nondeterministic

SQL Server example:

```sql
-- SQL Server, not runnable in PostgreSQL:
SELECT
    GETDATE()        AS local_server_time,
    SYSUTCDATETIME() AS utc_time;
```

`GETDATE()` returns the SQL Server host's system clock timestamp; `SYSUTCDATETIME()` returns higher-precision UTC time. Both are nondeterministic under SQL Server's rules.

Consequently, a computed column that will be indexed in SQL Server must satisfy determinism and additional requirements. Never apply PostgreSQL's `IMMUTABLE`/`STABLE`/`VOLATILE` taxonomy verbatim to SQL Server.

### 14.2. MySQL: NOW() and SYSDATE() Differ

In MySQL:

```sql
-- MySQL, not runnable in PostgreSQL:
SELECT
    NOW()      AS statement_time,
    SYSDATE()  AS execution_clock;
```

`NOW()` represents statement start time and remains stable within that statement; `SYSDATE()` reads the clock at invocation time. MySQL options such as `--sysdate-is-now` alter `SYSDATE()` behavior, so check active server configuration.

Never assume MySQL's `NOW()` means **transaction start** like PostgreSQL's `now()` simply because the names match.

### 14.3. Oracle: SYSDATE and CURRENT_TIMESTAMP

Oracle Database example:

```sql
-- Oracle, not runnable in PostgreSQL:
SELECT
    SYSDATE,
    SYSTIMESTAMP,
    CURRENT_TIMESTAMP
FROM dual;
```

`SYSDATE` returns host-clock date-time; `SYSTIMESTAMP` includes time zone and fractional seconds; `CURRENT_TIMESTAMP` uses the session time zone. Check conversion syntax and precision per Oracle version.

Oracle allows marking user-defined functions `DETERMINISTIC`, but the database cannot automatically verify that promise. A function reading mutable tables or current time does not become deterministic simply via the keyword.

### 14.4. SQLite: Time-Dependent Date Functions

SQLite example:

```sql
-- SQLite:
SELECT CURRENT_TIMESTAMP, datetime('now');
```

Current values depend on the clock and SQLite's temporal rules. SQLite restricts nondeterministic functions in expression indexes, partial indexes, and generated columns.

One nuance: `'now'` reads inside the same `sqlite3_step()` call share a timestamp under SQLite semantics, yet that does not make the expression permanently input-deterministic. Consult SQLite documentation if writing C extensions marked deterministic.

### 14.5. Precision Differences

Even when two engines both provide `CURRENT_TIMESTAMP`, return type precision, capture timing, and sub-second rounding can differ. When comparing across systems, pass temporal values using native driver/protocol types with explicit precision rather than relying on formatted strings.

## 15. Designing Tests with Controllable Time

Testing queries tied to the live system clock causes **flaky tests**. A test passing before midnight can fail after midnight without any code changes.

Example of a hard-to-reproduce test:

```sql
SELECT event_id
FROM demo_activity
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '1 hour';
```

Because `CURRENT_TIMESTAMP` advances per transaction, a static dataset will not satisfy the same predicate forever.

### 15.1. Passing `as_of` into Queries

```sql
WITH p AS (
    SELECT TIMESTAMPTZ '2025-05-10 12:00:00+00' AS as_of
)
SELECT event_id
FROM demo_activity
CROSS JOIN p
WHERE occurred_at >= p.as_of - INTERVAL '1 hour'
  AND occurred_at < p.as_of
ORDER BY event_id;
```

**Expected IDs:** `2, 3`.

Changing the reference instant to `2025-05-10 11:30:00+00` shifts the window to `[10:30, 11:30)`, matching events `1` and `2` (excluding `3`). Using known reference timestamps lets you test boundary cases such as **inclusive start**, **exclusive end**, **before/after midnight**, **`NULL`**, and **time-zone date rollovers**.

### 15.2. Injecting the Clock in the Java Layer

If Java code scatters `Instant.now()` calls across query builders, different components can read different timestamps. Centralize the time source using `java.time.Clock`:

```java
import java.time.Clock;
import java.time.Instant;

public final class ReportContext {
    private final Clock clock;

    public ReportContext(Clock clock) {
        this.clock = clock;
    }

    public Instant asOf() {
        return Instant.now(clock);
    }
}
```

In production, `Clock.systemUTC()` supplies live UTC instants. In tests, inject a fixed clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
    Instant.parse("2025-05-10T12:00:00Z"),
    ZoneOffset.UTC
);

ReportContext context = new ReportContext(fixed);
System.out.println(context.asOf());
// 2025-05-10T12:00:00Z
```

The application binds `context.asOf()` as a `TIMESTAMPTZ` parameter via an appropriate JDBC driver. This guarantees identical temporal inputs on every test run. Across distributed services, pass one agreed reference instant per request/job so components do not read independent clocks.

## 16. Common Misconceptions

| Claim | Why It Is Inaccurate | Accurate Reasoning |
| --- | --- | --- |
| "`now()` always returns the latest call time." | In PostgreSQL, `now()` is pinned to transaction start | Choose `statement_timestamp()` or `clock_timestamp()` when a fresher time is needed |
| "Any function returning the same value within one SQL statement is IMMUTABLE." | `STABLE` is also constant per statement, not forever | Check the function's contract across invocations and contexts |
| "Running the same SQL twice must return the same output." | Tables and clocks can change | Fix inputs, snapshots, and `as_of` when reproducibility is needed |
| "`CURRENT_DATE` is timezone-independent." | The date is resolved in the session time zone | Define the business time zone explicitly |
| "`DEFAULT CURRENT_TIMESTAMP` auto-updates on UPDATE." | `DEFAULT` applies on insert or explicit `DEFAULT` assignment | Maintain `updated_at` separately |
| "A partial index `WHERE time >= now() - 7 days` automatically slides with the clock." | Partial indexes reject `CURRENT_TIMESTAMP` because it is not immutable | Index the time column and apply runtime bounds in queries |
| "Marking a UDF `IMMUTABLE` makes it more accurate." | Wrong labels let the optimizer reuse stale values | Declare the function's true volatility |
| "Two `clock_timestamp()` calls always return different numbers." | Calls within output resolution can tie | Neither equality nor inequality is guaranteed |
| "SQL functions evaluate strictly in written order." | The optimizer may reorder evaluation while keeping semantics | Never rely on `AND`/`OR` order to guard against errors |
| "Time zones only affect pretty formatting." | They affect date/period boundaries and some casts | Treat time zones as core reporting logic |
| "The largest `created_at` always committed last." | Creation time and commit time differ | Track commit/event ordering separately |
| "Time-query caches only need invalidation when tables change." | Results go stale solely from clock progression | Use TTLs, explicit `as_of` keys, or closed-period data |

## 17. Exercises with Suggested Answers

The PostgreSQL exercises below use `demo_activity` from Section 4 unless noted otherwise.

### Exercise 1 — Identify Which Expressions Are Time-Dependent

Classify:

```sql
SELECT 10 * 12;
SELECT CURRENT_TIMESTAMP;
SELECT statement_timestamp();
SELECT clock_timestamp();
SELECT RANDOM();
```

**Answer:** `10 * 12` is deterministic on literal inputs. In PostgreSQL, `CURRENT_TIMESTAMP` and `statement_timestamp()` are `STABLE` time functions at statement scope (though their captured instants differ); `clock_timestamp()` and `RANDOM()` are `VOLATILE`.

### Exercise 2 — Predict Inside the Same Transaction

Suppose a transaction starts at 10:00, the first `SELECT` runs at 10:03, and the second runs at 10:08. What do `CURRENT_TIMESTAMP`, `statement_timestamp()`, and `clock_timestamp()` represent in both queries?

**Answer:** `CURRENT_TIMESTAMP` stays at ~10:00 in both statements. `statement_timestamp()` reflects ~10:03 and ~10:08 respectively. `clock_timestamp()` reflects the live evaluation instant of each call, close to when each query runs.

### Exercise 3 — One Hour Before a Fixed Reference

With `as_of = 2025-05-10 12:00 UTC`, find events in `[11:00, 12:00)`.

```sql
WITH p AS (
    SELECT TIMESTAMPTZ '2025-05-10 12:00:00+00' AS as_of
)
SELECT e.event_id
FROM demo_activity AS e
CROSS JOIN p
WHERE e.occurred_at >= p.as_of - INTERVAL '1 hour'
  AND e.occurred_at < p.as_of
ORDER BY e.event_id;
```

**Answer:** `2, 3`. Event `4` is at exact 12:00 and excluded by the right-open upper bound.

### Exercise 4 — Count Only Success Events

Add `status = 'success'` to Exercise 3.

**Answer:** Only event `2`. Event `3` falls inside the time window but has status `pending`.

### Exercise 5 — Date in Vietnam Time

Which calendar date does `2025-05-09 18:30 UTC` belong to in `Asia/Ho_Chi_Minh`?

```sql
SELECT (
    TIMESTAMPTZ '2025-05-09 18:30:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)::date AS vietnam_date;
```

**Answer:** `2025-05-10`, because local time is 01:30 on May 10.

### Exercise 6 — Can CURRENT_TIMESTAMP Be Used in a Generated Column?

```sql
CREATE TABLE bad_generated (
    created_at TIMESTAMPTZ,
    age_seconds DOUBLE PRECISION GENERATED ALWAYS AS (
        EXTRACT(EPOCH FROM CURRENT_TIMESTAMP - created_at)
    ) STORED
);
```

**Answer:** Not in PostgreSQL, because stored generated expressions must be immutable while `CURRENT_TIMESTAMP` is transaction-dependent. To get "current age", compute `CURRENT_TIMESTAMP - created_at` at query time or relative to a passed `as_of`; to store age at a specific event, persist that event timestamp.

### Exercise 7 — Why Not Create a "Last 7 Days" Partial Index?

```sql
CREATE INDEX bad_idx
ON demo_activity (event_id)
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '7 days';
```

**Answer:** PostgreSQL forbids non-immutable functions in index predicates. An index cannot dynamically alter membership simply as time progresses. Index `occurred_at` and filter with temporal bounds at query time.

### Exercise 8 — Can Metrics Change Without Table Writes?

```sql
SELECT COUNT(*)
FROM demo_activity
WHERE occurred_at >= statement_timestamp() - INTERVAL '24 hours';
```

**Answer:** Yes. Events age out of the 24-hour window as time passes, even if the table stays untouched. Results are evaluated at statement start; pass `as_of` for repeatable verification.

### Exercise 9 — Distinguish Three Timestamps of an Order

An order is created in the app at 09:00, sent to the server at 09:05, enters a DB insert transaction at 09:06, and commits at 09:10. If `created_at DEFAULT CURRENT_TIMESTAMP` is assigned inside the PostgreSQL transaction, which timestamp does it represent?

**Answer:** Roughly **09:06**, transaction start—not automatically 09:00, 09:05, or 09:10. When business logic needs both occurrence time and server receipt time, model separate columns; `created_at` cannot fulfill all three roles at once.

### Exercise 10 — Turning a Clock-Dependent Query into a Testable Query

Rewrite:

```sql
SELECT event_id
FROM demo_activity
WHERE occurred_at >= NOW() - INTERVAL '1 hour'
  AND occurred_at < NOW();
```

to test against `2025-05-10 12:00 UTC`.

**Answer:**

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2025-05-10 12:00:00+00' AS as_of
)
SELECT event_id
FROM demo_activity
CROSS JOIN params
WHERE occurred_at >= as_of - INTERVAL '1 hour'
  AND occurred_at < as_of
ORDER BY event_id;
```

Result is `2, 3`, and the query can be rerun deterministically with the same reference time.

### Exercise 11 — CURRENT_TIMESTAMP and End Time

To measure wait duration inside a long transaction, why should you not capture `CURRENT_TIMESTAMP` at the start and end?

**Answer:** Both calls return **the exact same transaction start time**, giving a difference of `0` even after real time elapses. In PostgreSQL, use `clock_timestamp()` for intra-SQL timing checks; in applications, prefer monotonic clocks for accurate duration measurement.

### Exercise 12 — Should a Table-Lookup Function Be Marked IMMUTABLE?

A function takes `customer_id` and queries `customers` for the current customer name. If customer names can be updated, can the function be marked `IMMUTABLE`?

**Answer:** No. The same `customer_id` can return a different name after table updates. If read-only snapshot stability within a statement is needed, evaluate `STABLE`; if side effects or intra-statement visibility are needed, use `VOLATILE`. Volatility labels must reflect actual behavior, not optimization wishes.

## 18. Checklist When Using Time Functions

Before placing `NOW()`, `CURRENT_TIMESTAMP`, or any temporal expression into SQL, ask:

1. **Which instant do I want?** Transaction start, statement start, call-time wall clock, event time, or user-supplied reference?
2. **Over what scope must it stay stable?** One row, one SQL statement, one transaction, one report job, or all reruns?
3. **Must old results be reproducible?** If yes, pass `as_of` explicitly and log the reference instant used.
4. **Which business time zone applies?** UTC, user zone, or organization zone—especially for "today" and "this month".
5. **Is the value computed on read or persisted on write?** `DEFAULT CURRENT_TIMESTAMP` persists a value once; a `SELECT` expression evaluates at query time.
6. **Is the expression used in an index or generated column?** PostgreSQL requires proper immutability and forbids dynamic clocks there.
7. **Is the output cached or materialized?** Results can go stale purely as time passes, without table writes.
8. **Does the app target multiple DBMSs?** Check function definitions and scopes per engine; matching `NOW()` names do not guarantee identical semantics.
9. **Do custom functions declare accurate volatility?** Never mark clock-dependent, table-dependent, or config-dependent functions `IMMUTABLE`.
10. **Does test data cover edge cases?** Test exact start bounds, exact end bounds, near midnight, cross-timezone cases, long transactions, and missing values.

By clearly distinguishing **input-deterministic expressions**, **statement-stable functions**, and **time-varying state functions**, you can write explainable SQL, build valid indexes, persist accurate business timestamps, and design tests decoupled from the live system clock.
