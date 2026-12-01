# Finding the Latest Record for Each Entity in SQL

A very common requirement in business systems is: **“For each entity, retrieve its exact latest record.”** For example, retrieving each user's most recent login, each order's latest status update, each account's most recent transaction, or each document's latest version.

The difficulty does not lie in finding `MAX(created_at)`, but in returning the **exact full record associated with that maximum timestamp**. We also must answer key questions: if two records share the same timestamp, which one do we pick; if a timestamp is `NULL`, how should it be handled; should entities with no child records still be displayed; and is the “latest” condition evaluated **before or after filtering by status**?

This lesson presents the commonly used query patterns:

- `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)`: one deterministic row per entity.
- `RANK()` or `DENSE_RANK()`: keep all tied latest rows.
- `DISTINCT ON`: concise syntax specific to PostgreSQL.
- `LEFT JOIN LATERAL ... LIMIT 1`: find the latest row per entity, including entities with no data.
- `MAX(timestamp)` combined with `JOIN`: useful, but requires understanding ties and `NULL` behavior.
- Variants in SQL Server, MySQL/MariaDB, Oracle, and SQLite.

Full runnable examples use **PostgreSQL**, with datasets intentionally containing duplicate timestamps, missing timestamps, late-arriving events, and an entity without events.

## 1. Defining “Latest” Precisely

Before writing SQL, determine **which column carries the intended temporal meaning**:

| Timestamp Column | Common Meaning | Question It Can Answer |
|---|---|---|
| `occurred_at` | When the event actually happened | Which event occurred last? |
| `created_at` | When the record was created in the app/DB | Which record was created most recently? |
| `recorded_at` | When the system recorded the event | Which event was ingested/recorded most recently? |
| `updated_at` | When the record was last modified | Which record was updated most recently? |
| `effective_at` | When a change takes effect | Which version took effect most recently? |
| `version_no` | Version number by convention | Which version has the highest number? |

These columns **do not necessarily share the same order**. An event that happened yesterday may only be delivered to the system today. If you `ORDER BY recorded_at DESC`, you get the **most recently recorded record**, not necessarily the **event that occurred latest**.

Additionally, you must define the rule when two rows share the same timestamp:

1. **A single row:** add a tie-breaker key with a deterministic order, such as `event_id DESC`.
2. **All tied latest rows:** keep every row sharing the maximum timestamp, such as using `RANK() = 1`.
3. **Latest record by true business order:** requires a sufficiently informative column such as an event sequence number, version, or trusted source timestamp; do not assume a larger ID means it happened later.

Using `ORDER BY occurred_at DESC, event_id DESC` is a **row-selection convention on ties**, not proof that a larger ID always corresponds to an event that actually occurred later.

## 2. Practice Dataset: Accounts and Event History

We use two tables:

- `demo_accounts`: each row is an entity.
- `demo_account_events`: each account can have multiple events.

```sql
-- PostgreSQL
CREATE TEMP TABLE demo_accounts (
    account_id INTEGER PRIMARY KEY,
    account_name TEXT NOT NULL
);

CREATE TEMP TABLE demo_account_events (
    event_id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL
        REFERENCES demo_accounts(account_id),
    occurred_at TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ NOT NULL,
    event_status TEXT NOT NULL
);

INSERT INTO demo_accounts (account_id, account_name)
VALUES
    (101, 'An'),
    (102, 'Bình'),
    (103, 'Chi'),
    (104, 'Dũng'),
    (105, 'Hà');

INSERT INTO demo_account_events
    (event_id, account_id, occurred_at, recorded_at, event_status)
VALUES
    (1001, 101,
        TIMESTAMPTZ '2026-11-10 09:00:00+00',
        TIMESTAMPTZ '2026-11-10 09:01:00+00', 'PENDING'),
    (1002, 101,
        TIMESTAMPTZ '2026-11-12 08:00:00+00',
        TIMESTAMPTZ '2026-11-12 08:01:00+00', 'PAID'),
    (1003, 101,
        TIMESTAMPTZ '2026-11-12 08:00:00+00',
        TIMESTAMPTZ '2026-11-12 08:02:00+00', 'CANCELLED'),
    (1004, 101,
        NULL,
        TIMESTAMPTZ '2026-11-13 00:00:00+00', 'DRAFT'),

    (2001, 102,
        TIMESTAMPTZ '2026-11-11 12:00:00+00',
        TIMESTAMPTZ '2026-11-11 12:01:00+00', 'PAID'),
    (2002, 102,
        TIMESTAMPTZ '2026-11-14 10:00:00+00',
        TIMESTAMPTZ '2026-11-14 10:01:00+00', 'PENDING'),
    (2003, 102,
        TIMESTAMPTZ '2026-11-13 18:00:00+00',
        TIMESTAMPTZ '2026-11-14 12:00:00+00', 'PAID'),

    (3001, 103,
        TIMESTAMPTZ '2026-11-09 07:00:00+00',
        TIMESTAMPTZ '2026-11-09 07:01:00+00', 'PAID'),
    (3002, 103,
        NULL,
        TIMESTAMPTZ '2026-11-15 07:00:00+00', 'PENDING'),

    (4001, 104,
        NULL,
        TIMESTAMPTZ '2026-11-12 00:00:00+00', 'PENDING'),
    (4002, 104,
        NULL,
        TIMESTAMPTZ '2026-11-13 00:00:00+00', 'PAID');
```

Dataset summary:

| account_id | Events | Test Characteristics |
|---:|---|---|
| 101 | 1001, 1002, 1003, 1004 | 1002 and 1003 share `occurred_at`; 1004 has `NULL` |
| 102 | 2001, 2002, 2003 | 2003 was recorded after 2002, but occurred before 2002 |
| 103 | 3001, 3002 | 3002 is missing `occurred_at` |
| 104 | 4001, 4002 | Both events are missing `occurred_at` |
| 105 | None | Account has no child events |

We define the primary requirement:

> For each account, select **one latest event by `occurred_at`**. If two events share the same timestamp, choose the larger `event_id`. `NULL` timestamps sort last. If an account has no events, still keep the account and show `NULL` for event columns.

With this definition, the expected output is:

| account_id | account_name | event_id | event_status | Explanation |
|---:|---|---:|---|---|
| 101 | An | 1003 | CANCELLED | Same timestamp as 1002, larger ID |
| 102 | Bình | 2002 | PENDING | Largest `occurred_at` |
| 103 | Chi | 3001 | PAID | 3002 has `occurred_at NULL` |
| 104 | Dũng | 4002 | PAID | All timestamps are `NULL`, broken by ID |
| 105 | Hà | `NULL` | `NULL` | No events at all |

For account 104, selecting ID 4002 **does not assert that it occurred later**; it is purely the result of the ordering convention when both timestamps are unknown. If the business requires a valid occurrence timestamp, events with `occurred_at IS NULL` must be excluded inside the ranked set.

## 3. Why MAX(timestamp) Does Not Solve the Entire Problem

A simple query:

```sql
SELECT
    account_id,
    MAX(occurred_at) AS latest_occurred_at
FROM demo_account_events
GROUP BY account_id
ORDER BY account_id;
```

The result for each account with events is the **latest timestamp**, but it lacks the corresponding row's `event_id` or `event_status`. `MAX` computes a single aggregate value; it does not automatically “carry along” the remaining columns of the record.

In PostgreSQL, the following query is invalid:

```sql
-- INVALID: event_id is neither in GROUP BY nor aggregated.
SELECT account_id, MAX(occurred_at), event_id
FROM demo_account_events
GROUP BY account_id;
```

PostgreSQL rejects it because `event_id` is not properly grouped or aggregated. Some DBMS configurations may accept unconstrained queries and pick non-grouped columns unreliably; never rely on that behavior to find “the entire latest record”.

### 3.1. MAX with JOIN Can Return Multiple Tied Rows

```sql
WITH latest_time AS (
    SELECT account_id,
           MAX(occurred_at) AS max_occurred_at
    FROM demo_account_events
    GROUP BY account_id
)
SELECT e.account_id, e.event_id, e.occurred_at
FROM demo_account_events AS e
JOIN latest_time AS m
  ON m.account_id = e.account_id
 AND e.occurred_at = m.max_occurred_at
ORDER BY e.account_id, e.event_id;
```

Result:

| account_id | event_id | Why It Matched |
|---:|---:|---|
| 101 | 1002 | Tied maximum timestamp |
| 101 | 1003 | Tied maximum timestamp |
| 102 | 2002 | Maximum timestamp |
| 103 | 3001 | Maximum timestamp |

There are **two rows for account 101**, not one. Account 104 does not appear because `MAX(occurred_at)` over all `NULL` values returns SQL `NULL`, and `NULL = NULL` does not evaluate to `TRUE`. Account 105 has no records to group.

This is not inherently a bug in `MAX`: if the requirement is to **keep all records at the maximum timestamp**, returning 1002 and 1003 is sensible. But if the requirement is **exactly one row per entity**, you need a tie-break rule and a different technique.

### 3.2. MAX(event_id) Does Not Prove the Latest Event

A common shortcut:

```sql
SELECT account_id, MAX(event_id) AS latest_event_id
FROM demo_account_events
GROUP BY account_id;
```

In this dataset, ID 2003 is larger than 2002, yet 2003's `occurred_at` is **earlier**. Thus `MAX(event_id)` picks 2003 for account 102, violating the definition of “event that occurred most recently”.

You can only substitute `MAX(id)` for a timestamp when the system **guarantees via data contract** that the ID reflects the exact business ordering required. An auto-incrementing ID is not inherently commit time, event time, or a global cross-source ordering.

## 4. Primary Pattern: ROW_NUMBER() and PARTITION BY

`ROW_NUMBER()` is a **window function** that numbers rows within each group created by `PARTITION BY`.

Core syntax:

```sql
ROW_NUMBER() OVER (
    PARTITION BY group_key
    ORDER BY sort_expression DESC, tie_breaker DESC
)
```

- `PARTITION BY account_id`: each account gets its own group.
- `ORDER BY occurred_at DESC NULLS LAST`: the event with the most recent timestamp comes first; `NULL` goes last.
- `event_id DESC`: breaks ties among events with the same timestamp.
- `ROW_NUMBER() = 1`: picks only **the single top row in each group**.

### 4.1. Complete PostgreSQL Query

```sql
WITH ranked_events AS (
    SELECT
        e.event_id,
        e.account_id,
        e.occurred_at,
        e.recorded_at,
        e.event_status,
        ROW_NUMBER() OVER (
            PARTITION BY e.account_id
            ORDER BY
                e.occurred_at DESC NULLS LAST,
                e.event_id DESC
        ) AS rn
    FROM demo_account_events AS e
)
SELECT
    a.account_id,
    a.account_name,
    r.event_id,
    r.occurred_at,
    r.event_status
FROM demo_accounts AS a
LEFT JOIN ranked_events AS r
  ON r.account_id = a.account_id
 AND r.rn = 1
ORDER BY a.account_id;
```

The result matches the table in Section 2: **101→1003, 102→2002, 103→3001, 104→4002, 105→NULL**.

This pattern is widely used because it cleanly separates:

1. **Ranking within each group** via a window function.
2. **Selecting the top-ranked row**.
3. **Joining with the entity table** if you want to preserve entities without history.

### 4.2. Why Can't ROW_NUMBER Be Used in WHERE at the Same SELECT Level?

A common syntax error:

```sql
-- INVALID in standard SQL query structure:
SELECT event_id, account_id
FROM demo_account_events
WHERE ROW_NUMBER() OVER (
    PARTITION BY account_id
    ORDER BY occurred_at DESC
) = 1;
```

Window functions cannot be used directly in `WHERE` at the same level in mainstream DBMSs because they are logically evaluated after row filtering.

The correct and broadly portable approach is to place the window function result in a **CTE** or subquery, then apply `WHERE rn = 1` in the outer layer:

```sql
SELECT event_id, account_id, occurred_at
FROM (
    SELECT
        event_id, account_id, occurred_at,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY occurred_at DESC NULLS LAST,
                     event_id DESC
        ) AS rn
    FROM demo_account_events
) AS ranked
WHERE rn = 1
ORDER BY account_id;
```

This query includes only the **four accounts with events** (101–104). To include 105, `LEFT JOIN` with `demo_accounts` as in the first example.

Some dialects provide `QUALIFY` to filter window function results directly in a single query level; **do not assume PostgreSQL, MySQL, or SQL Server support `QUALIFY`**. A CTE or subquery is generally less dialect-dependent.

### 4.3. Is ORDER BY event_id Necessary?

Yes, if the goal is to **deterministically select one row**. If you only write:

```sql
ROW_NUMBER() OVER (
    PARTITION BY account_id
    ORDER BY occurred_at DESC NULLS LAST
)
```

then 1002 and 1003 of account 101 share the same `occurred_at`. The DBMS has no ordering rule between these two tied rows; which one gets `rn = 1` can vary by execution plan.

Adding `event_id DESC` (where `event_id` is a unique key) establishes a total order within the group. However, **the rule that a larger ID wins on equal timestamps must be accepted by the business**, not inferred from the word “latest”.

## 5. Keeping All Tied Latest Records

Sometimes the requirement is not “exactly one row per customer”, but **“every event with the latest timestamp”**. When two records share `occurred_at`, both are valid.

In that case, use `RANK()` or `DENSE_RANK()`, with **only the timestamp in `ORDER BY`**:

```sql
WITH ranked AS (
    SELECT
        e.event_id,
        e.account_id,
        e.occurred_at,
        RANK() OVER (
            PARTITION BY e.account_id
            ORDER BY e.occurred_at DESC NULLS LAST
        ) AS time_rank
    FROM demo_account_events AS e
)
SELECT account_id, event_id, occurred_at
FROM ranked
WHERE time_rank = 1
ORDER BY account_id, event_id;
```

Result:

| account_id | event_id |
|---:|---|
| 101 | 1002 |
| 101 | 1003 |
| 102 | 2002 |
| 103 | 3001 |
| 104 | 4001 |
| 104 | 4002 |

For account 104, **both timestamps are `NULL`** and tie for first/last depending on sort order; because the entire group is `NULL`, both receive rank 1. If `NULL` means “no reliable timestamp”, filter those out with `WHERE occurred_at IS NOT NULL` before ranking.

### 5.1. How Do ROW_NUMBER, RANK, and DENSE_RANK Differ?

Suppose a group has descending timestamps: `T3, T3, T2, T1`.

| Timestamp | `ROW_NUMBER()` | `RANK()` | `DENSE_RANK()` |
|---|---:|---:|---:|
| T3 | 1 | 1 | 1 |
| T3 | 2 | 1 | 1 |
| T2 | 3 | 3 | 2 |
| T1 | 4 | 4 | 3 |

- `ROW_NUMBER()`: each row gets a distinct number, but tied rows need a secondary key to determine which comes first.
- `RANK()`: same rank for tied rows and **leaves gaps** in subsequent ranks.
- `DENSE_RANK()`: same rank for tied rows with **no gaps**.

To find all latest records, `RANK() = 1` and `DENSE_RANK() = 1` produce the exact same result when given the same sort expression. If you add `event_id DESC` to the `ORDER BY` of `RANK()`, rows with duplicate timestamps are no longer tied; **that turns “keep all with the same timestamp” into “pick one by ID”**.

### 5.2. FETCH FIRST ... WITH TIES

Some DBMSs support `FETCH FIRST 1 ROW WITH TIES` or equivalent syntax. In PostgreSQL 13+, it can be applied inside a per-account query using `LATERAL`:

```sql
SELECT a.account_id, e.event_id, e.occurred_at
FROM demo_accounts AS a
LEFT JOIN LATERAL (
    SELECT event_id, occurred_at
    FROM demo_account_events AS e
    WHERE e.account_id = a.account_id
    ORDER BY occurred_at DESC NULLS LAST
    FETCH FIRST 1 ROW WITH TIES
) AS e ON TRUE
ORDER BY a.account_id, e.event_id;
```

When 101 has two events at the latest timestamp, both are returned. For 104 with two `NULL`s, both also tie. If you only want one row, use `FETCH FIRST 1 ROW ONLY` with a tie-breaker key, or `LIMIT 1`.

## 6. PostgreSQL DISTINCT ON: Concise Pattern for One Row per Entity

PostgreSQL has its own syntax `DISTINCT ON (columns)`. It keeps the **first row of each group of values across the specified columns**, according to the query's `ORDER BY`.

```sql
SELECT DISTINCT ON (e.account_id)
    e.account_id,
    e.event_id,
    e.occurred_at,
    e.event_status
FROM demo_account_events AS e
ORDER BY
    e.account_id,
    e.occurred_at DESC NULLS LAST,
    e.event_id DESC;
```

The result for accounts with events is **101→1003, 102→2002, 103→3001, 104→4002**.

How to read it:

1. `DISTINCT ON (e.account_id)`: keep only **one row per `account_id`**.
2. `ORDER BY e.account_id`: group rows by the distinct key.
3. Then `occurred_at DESC NULLS LAST`: within each group, larger timestamps come first.
4. `event_id DESC`: breaks ties if timestamps are equal.

In PostgreSQL, the expressions in `DISTINCT ON` must match the **leftmost expressions in `ORDER BY`** per syntax rules. You cannot arbitrarily put `ORDER BY occurred_at DESC` before `account_id` when using `DISTINCT ON(account_id)` without restructuring the query.

### 6.1. Want to Sort the Entire Result by Latest Timestamp?

With `DISTINCT ON`, the inner `ORDER BY` must serve row selection per account. To ultimately sort **accounts globally by their latest timestamp**, wrap it in an outer layer:

```sql
WITH latest_events AS (
    SELECT DISTINCT ON (account_id)
        account_id, event_id, occurred_at, event_status
    FROM demo_account_events
    ORDER BY account_id,
             occurred_at DESC NULLS LAST,
             event_id DESC
)
SELECT account_id, event_id, occurred_at, event_status
FROM latest_events
ORDER BY occurred_at DESC NULLS LAST,
         event_id DESC;
```

The result is one row per account with events, then sorted **across accounts** by latest timestamp. If you need all accounts, `LEFT JOIN` this result with `demo_accounts`.

### 6.2. DISTINCT ON Is Not Portable Syntax

`DISTINCT ON` is a PostgreSQL-specific feature; do not copy it into MySQL, SQL Server, Oracle, or SQLite. When you want a pattern that works broadly across DBMSs supporting window functions, use `ROW_NUMBER()`.

## 7. LATERAL: Finding One Latest Record per Parent Row

`LEFT JOIN LATERAL` in PostgreSQL allows a subquery on the right to reference column values from **each row of the parent table**. This is a natural pattern when you already have a list of accounts and want to find the latest event for each one.

```sql
SELECT
    a.account_id,
    a.account_name,
    latest.event_id,
    latest.occurred_at,
    latest.event_status
FROM demo_accounts AS a
LEFT JOIN LATERAL (
    SELECT
        e.event_id,
        e.occurred_at,
        e.event_status
    FROM demo_account_events AS e
    WHERE e.account_id = a.account_id
    ORDER BY
        e.occurred_at DESC NULLS LAST,
        e.event_id DESC
    LIMIT 1
) AS latest ON TRUE
ORDER BY a.account_id;
```

Result: **101→1003, 102→2002, 103→3001, 104→4002, 105→NULL**.

Explanation:

- `e.account_id = a.account_id` correlates the subquery to the current account.
- `ORDER BY ... LIMIT 1` selects only **the top single row** by the stated rules.
- `LEFT JOIN LATERAL ... ON TRUE` still preserves account 105, with `NULL` in the `latest` columns.
- Replacing `LEFT JOIN LATERAL` with `JOIN LATERAL` (inner) drops accounts with no events.

### 7.1. When Is LATERAL Convenient?

It is particularly useful when:

- The main query has already **filtered down to a small set of entities**.
- Each entity has many historical rows, yet only the single top row is needed.
- There is an index on `(account_id, occurred_at DESC, event_id DESC)` supporting top-of-list lookups.
- You want **multiple columns from the same latest record** without repeating multiple scalar subqueries.

However, if you must process **all accounts** at large scale, `ROW_NUMBER()` or another plan may be more efficient. Performance depends on parent count, event distribution, indexes, and the optimizer; there is no rule that `LATERAL` is always faster than window functions.

### 7.2. LATERAL Is Not Just LIMIT

Without `ORDER BY`:

```sql
-- DOES NOT deterministically express "latest".
LEFT JOIN LATERAL (
    SELECT *
    FROM demo_account_events e
    WHERE e.account_id = a.account_id
    LIMIT 1
) latest ON TRUE
```

`LIMIT 1` guarantees only **at most one row**, not the latest record. The DBMS may pick a different row if the plan changes. Always specify the timestamp column and tie-breaker key.

### 7.3. Correlated Scalar Subquery When Only One Column Is Needed

If you only need the event ID:

```sql
SELECT
    a.account_id,
    (
        SELECT e.event_id
        FROM demo_account_events AS e
        WHERE e.account_id = a.account_id
        ORDER BY e.occurred_at DESC NULLS LAST,
                 e.event_id DESC
        LIMIT 1
    ) AS latest_event_id
FROM demo_accounts AS a
ORDER BY a.account_id;
```

This is a **correlated scalar subquery**, because the inner query references `a.account_id`. If there are no events, the scalar result is `NULL`. When you also need status, timestamp, creator, etc. from **the same row**, `LATERAL` is usually cleaner than duplicating the scalar subquery multiple times.

## 8. Entities Without Child Records: LEFT JOIN Is a Business Decision

There are two different questions:

- “List **all accounts**, along with their latest event if any.”
- “List **accounts that have events**, along with their latest event.”

For the first, start from the parent table `demo_accounts` and use `LEFT JOIN`. For the second, query directly from the ranked events table taking only `rn = 1`.

### 8.1. Mistake: Filtering in WHERE Drops Parent Rows

Consider this query:

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY e.account_id
            ORDER BY e.occurred_at DESC NULLS LAST, e.event_id DESC
        ) AS rn
    FROM demo_account_events AS e
)
SELECT a.account_id, r.event_id
FROM demo_accounts AS a
LEFT JOIN ranked AS r
  ON r.account_id = a.account_id
WHERE r.rn = 1;
```

Despite using `LEFT JOIN`, `WHERE r.rn = 1` eliminates account 105 because `r.rn` is `NULL` on the unmatched row, so the condition is not `TRUE`.

Fix it by moving `r.rn = 1` into `ON`:

```sql
LEFT JOIN ranked AS r
  ON r.account_id = a.account_id
 AND r.rn = 1
```

Or filter `rn = 1` in a second CTE before the `LEFT JOIN`:

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY occurred_at DESC NULLS LAST, event_id DESC
        ) AS rn
    FROM demo_account_events e
),
latest AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
SELECT a.account_id, l.event_id
FROM demo_accounts a
LEFT JOIN latest l ON l.account_id = a.account_id
ORDER BY a.account_id;
```

Both approaches keep account 105.

### 8.2. Missing Timestamps Differ from Missing Events

In the sample dataset:

- Account **104** has two events, both with `occurred_at NULL`.
- Account **105** has no events at all.

If a screen needs to distinguish these two states, do not inspect only `latest.occurred_at IS NULL`. Check the **child row's key**, such as `latest.event_id IS NULL`, or also return the event count:

```sql
SELECT
    a.account_id,
    COUNT(e.event_id) AS event_count,
    MAX(e.occurred_at) AS latest_known_time
FROM demo_accounts AS a
LEFT JOIN demo_account_events AS e
  ON e.account_id = a.account_id
GROUP BY a.account_id
ORDER BY a.account_id;
```

The `event_count` result is 2 for 104 and 0 for 105; yet `latest_known_time` is `NULL` for both. An API can expose `has_events`/`event_count` separately to avoid conflating these situations.

## 9. Handling NULL in Timestamp Columns

Some DBMSs place `NULL` **first** under `ORDER BY timestamp DESC`, while others place it **last**. Specifically, PostgreSQL puts `NULL` first by default on `DESC`; MySQL/SQL Server/SQLite typically put `NULL` last on `DESC`. Therefore, do not omit an explicit `NULL` policy when a query requires consistent behavior across dialects.

### 9.1. PostgreSQL: DESC NULLS LAST

```sql
ORDER BY occurred_at DESC NULLS LAST, event_id DESC
```

This means:

1. Known, larger timestamps come first.
2. Rows with `occurred_at NULL` come after known timestamps.
3. Rows with equal timestamps are broken by `event_id DESC`.

### 9.2. Portable Approach Using CASE

When a DBMS does not support `NULLS LAST` directly, use a secondary sort key:

```sql
ORDER BY
    CASE WHEN occurred_at IS NULL THEN 1 ELSE 0 END ASC,
    occurred_at DESC,
    event_id DESC
```

Rows with known timestamps get key 0, while `NULL` rows get key 1, ensuring `NULL` always sorts last. This works inside a window function's `ORDER BY`:

```sql
ROW_NUMBER() OVER (
    PARTITION BY account_id
    ORDER BY
        CASE WHEN occurred_at IS NULL THEN 1 ELSE 0 END,
        occurred_at DESC,
        event_id DESC
)
```

In SQL Server, MySQL/MariaDB, and SQLite, using `CASE` makes the intent explicit. Check your engine version before using native `NULLS FIRST/LAST` syntax; SQLite supports it from 3.30.0, whereas SQL Server and mainstream MySQL typically use an expression workaround.

### 9.3. Accepting Only Records with Valid Timestamps

If the requirement is “retrieve the most recent event **with a known occurrence timestamp**”, filter **before ranking**:

```sql
WITH ranked_valid AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY e.account_id
            ORDER BY e.occurred_at DESC, e.event_id DESC
        ) AS rn
    FROM demo_account_events AS e
    WHERE e.occurred_at IS NOT NULL
)
SELECT a.account_id, r.event_id, r.occurred_at
FROM demo_accounts AS a
LEFT JOIN ranked_valid AS r
  ON r.account_id = a.account_id
 AND r.rn = 1
ORDER BY a.account_id;
```

Result:

| account_id | event_id |
|---:|---:|
| 101 | 1003 |
| 102 | 2002 |
| 103 | 3001 |
| 104 | `NULL` |
| 105 | `NULL` |

**Account 104 still has events**, just none meeting the timestamp condition. If you need to distinguish 104 from 105, return `event_count` or a has-data flag. Do not turn both into “no events” merely because the latest valid result is `NULL`.

## 10. Filter Status Before or After Finding the Latest Record?

This is one of the most important distinctions in **business meaning**.

Consider two similar-sounding requirements:

**A. “For each account, find the latest event among events with status `PAID`.”**

**B. “For each account, find the latest event regardless of status; then display it only if that latest record is `PAID`.”**

The two statements are not equivalent.

### 10.1. Get the Latest PAID Event (Filter First)

```sql
WITH ranked_paid AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY occurred_at DESC NULLS LAST, event_id DESC
        ) AS rn
    FROM demo_account_events AS e
    WHERE event_status = 'PAID'
)
SELECT a.account_id, r.event_id AS latest_paid_event
FROM demo_accounts AS a
LEFT JOIN ranked_paid AS r
  ON r.account_id = a.account_id
 AND r.rn = 1
ORDER BY a.account_id;
```

Result:

| account_id | latest_paid_event |
|---:|---:|
| 101 | 1002 |
| 102 | 2003 |
| 103 | 3001 |
| 104 | 4002 |
| 105 | `NULL` |

For account 101, the overall latest event 1003 is `CANCELLED`, but when **considering only `PAID`**, the latest event is 1002. For account 102, the latest `PAID` event is 2003, even though the overall latest event by `occurred_at` is 2002 with status `PENDING`.

### 10.2. Select Only Accounts Whose Latest Event Is PAID (Filter After)

```sql
WITH ranked_all AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY occurred_at DESC NULLS LAST, event_id DESC
        ) AS rn
    FROM demo_account_events AS e
)
SELECT account_id, event_id, event_status
FROM ranked_all
WHERE rn = 1
  AND event_status = 'PAID'
ORDER BY account_id;
```

Result: **103→3001** and **104→4002**.

- 101 is excluded because its latest event is 1003 `CANCELLED`.
- 102 is excluded because its latest event is 2002 `PENDING`.
- 103's latest event is `PAID`.
- 104 has 4002 `PAID` under the larger-ID tie-break rule.
- 105 has no events.

If the requirement must still **show every account** with a flag indicating “is the latest event PAID?”, keep the parent table and output an evaluation column:

```sql
WITH ranked_all AS (
    SELECT e.*,
           ROW_NUMBER() OVER (
               PARTITION BY account_id
               ORDER BY occurred_at DESC NULLS LAST, event_id DESC
           ) AS rn
    FROM demo_account_events e
)
SELECT
    a.account_id,
    r.event_id AS latest_event_id,
    r.event_status AS latest_status,
    CASE
        WHEN r.event_id IS NULL THEN 'NO_EVENT'
        WHEN r.event_status = 'PAID' THEN 'LATEST_IS_PAID'
        ELSE 'LATEST_NOT_PAID'
    END AS latest_paid_flag
FROM demo_accounts a
LEFT JOIN ranked_all r
  ON r.account_id = a.account_id
 AND r.rn = 1
ORDER BY a.account_id;
```

**Rule of thumb:** Place the condition in the input set of the window function when you want “**latest among records matching the condition**”. Place the condition after selecting `rn = 1` when you want “**whether the latest record matches the condition**”.

## 11. Latest Event Occurred Differs from Latest Event Recorded

In the sample dataset, account 102 has:

| event_id | occurred_at (UTC) | recorded_at (UTC) |
|---:|---|---|
| 2001 | 2026-11-11 12:00 | 2026-11-11 12:01 |
| 2002 | 2026-11-14 10:00 | 2026-11-14 10:01 |
| 2003 | 2026-11-13 18:00 | 2026-11-14 12:00 |

By `occurred_at`, the latest record is **2002**. By `recorded_at`, the latest record is **2003**.

Run to verify the result:

```sql
SELECT
    (SELECT event_id
     FROM demo_account_events
     WHERE account_id = 102
     ORDER BY occurred_at DESC NULLS LAST, event_id DESC
     LIMIT 1) AS latest_by_occurrence,

    (SELECT event_id
     FROM demo_account_events
     WHERE account_id = 102
     ORDER BY recorded_at DESC, event_id DESC
     LIMIT 1) AS latest_by_recording;
-- latest_by_occurrence = 2002
-- latest_by_recording  = 2003
```

In systems consuming messages from queues, events can **arrive late**, be retried, or carry timestamps from external sources. You must clearly specify which sense of “latest” serves the UI, auditing, current state, or synchronization.

In particular, deriving an entity's **current state** from an event log may also require **source-guaranteed version ordering** or event-application rules. Relying solely on timestamps from different machines risks clock skew, identical timestamps, or out-of-order delivery.

## 12. Anti-Pattern JOIN: Comparing Max Timestamp and Duplicate Rows

A frequently seen query:

```sql
SELECT a.account_id, e.event_id
FROM demo_accounts a
JOIN demo_account_events e
  ON e.account_id = a.account_id
WHERE e.occurred_at = (
    SELECT MAX(x.occurred_at)
    FROM demo_account_events x
    WHERE x.account_id = a.account_id
);
```

This query returns rows **matching the maximum timestamp**. It does not guarantee a single row per account when ties exist, and it excludes accounts where all timestamps are `NULL`.

Avoid “fixing” it with `DISTINCT` over all columns:

```sql
-- DISTINCT does not turn two different event_id values into one row.
SELECT DISTINCT a.account_id, e.event_id
...
```

Events 1002 and 1003 have different IDs, so they remain two separate rows. Using only `SELECT DISTINCT a.account_id` loses the latest record's details that the problem asks for.

### 12.1. Using NOT EXISTS to Express “No Subsequent Record Exists”

Another pattern is an **anti-semi join**: keep event `e` if **no event exists after `e` within the same account**.

Under the definition of `NULL` timestamps last and larger ID winning ties, in PostgreSQL:

```sql
SELECT
    e.account_id,
    e.event_id,
    e.occurred_at
FROM demo_account_events AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_account_events AS newer
    WHERE newer.account_id = e.account_id
      AND (
          (e.occurred_at IS NULL
           AND newer.occurred_at IS NOT NULL)
          OR
          (e.occurred_at IS NOT NULL
           AND newer.occurred_at > e.occurred_at)
          OR
          (
              newer.occurred_at IS NOT DISTINCT FROM e.occurred_at
              AND newer.event_id > e.event_id
          )
      )
)
ORDER BY e.account_id;
```

On the sample data, the result is also **101→1003, 102→2002, 103→3001, 104→4002**.

Why is the condition long?

- If `e` has a `NULL` timestamp, any record with a known timestamp precedes it.
- If `e` has a known timestamp, a record with a larger timestamp wins.
- If both timestamps are equal, **including both being `NULL`**, the larger ID wins. PostgreSQL uses `IS NOT DISTINCT FROM` to treat two `NULL`s as equal in a null-safe comparison.

This pattern helps **express the relation “no subsequent record exists”**. It can be useful for complex conditions or on DBMSs lacking window functions. However, it is error-prone around `NULL`, branching logic, and tie-breaking, so `ROW_NUMBER()`/`LATERAL` is usually preferred when available.

### 12.2. Key Scope Must Be Consistent

In multi-tenant systems, “the same entity” may be **the pair `(tenant_id, account_id)`**, not just `account_id`. Every `PARTITION BY`, `JOIN`, or `NOT EXISTS` must carry the full key scope to avoid pulling events from another tenant.

## 13. Getting the Latest Row by Composite Keys

Groups do not always consist of a single column. For example, “for each **customer and event type**, get the most recent event”.

```sql
SELECT account_id, event_status, event_id, occurred_at
FROM (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY account_id, event_status
            ORDER BY occurred_at DESC NULLS LAST, event_id DESC
        ) AS rn
    FROM demo_account_events e
) ranked
WHERE rn = 1
ORDER BY account_id, event_status;
```

Because of `PARTITION BY account_id, event_status`, each **(account, status)** combination gets at most one result row. This is no longer “one latest event per account” but “one latest event per **status type within each account**”.

Similarly, a multi-organization application may need:

```sql
ROW_NUMBER() OVER (
    PARTITION BY tenant_id, account_id
    ORDER BY occurred_at DESC NULLS LAST, event_id DESC
)
```

**Omitting `tenant_id`** from `PARTITION BY` or `JOIN` can mix histories of accounts sharing the same ID across different tenants, causing bad data or access leaks. Ensure tenant parameters are bound to the authorized user rather than blindly trusted from client input.

## 14. SQL Server: ROW_NUMBER and OUTER APPLY

SQL Server supports the `ROW_NUMBER()` window function. Common CTE form:

```sql
-- SQL Server / T-SQL, assuming dbo.account_events exists.
WITH ranked AS (
    SELECT
        e.event_id,
        e.account_id,
        e.occurred_at,
        e.event_status,
        ROW_NUMBER() OVER (
            PARTITION BY e.account_id
            ORDER BY
                CASE WHEN e.occurred_at IS NULL THEN 1 ELSE 0 END,
                e.occurred_at DESC,
                e.event_id DESC
        ) AS rn
    FROM dbo.account_events AS e
)
SELECT account_id, event_id, occurred_at, event_status
FROM ranked
WHERE rn = 1;
```

Using `CASE` explicitly puts `NULL` last, even though SQL Server normally places `NULL` last under `DESC`.

### 14.1. OUTER APPLY Analogous to LEFT JOIN LATERAL

In T-SQL, `OUTER APPLY` commonly expresses “for each account, pick the single latest child row”:

```sql
SELECT
    a.account_id,
    a.account_name,
    e.event_id,
    e.occurred_at,
    e.event_status
FROM dbo.accounts AS a
OUTER APPLY (
    SELECT TOP (1)
        x.event_id,
        x.occurred_at,
        x.event_status
    FROM dbo.account_events AS x
    WHERE x.account_id = a.account_id
    ORDER BY
        CASE WHEN x.occurred_at IS NULL THEN 1 ELSE 0 END,
        x.occurred_at DESC,
        x.event_id DESC
) AS e
ORDER BY a.account_id;
```

- `TOP (1)` is SQL Server's single-row limiting syntax.
- `OUTER APPLY` preserves accounts with no events.
- `CROSS APPLY` excludes accounts with no matching child rows.
- To keep **all tied rows**, SQL Server has `TOP (1) WITH TIES`, though if `ORDER BY` includes a unique secondary key there will be no ties left. Define precisely which criteria make rows count as tied.

Do not copy PostgreSQL's `LIMIT 1` into T-SQL or use `DISTINCT ON` in SQL Server; those are dialect differences.

## 15. MySQL and MariaDB: Window Functions in Supported Versions

MySQL **8.0+** and MariaDB versions supporting window functions can use `ROW_NUMBER()`:

```sql
-- MySQL 8.0+ / MariaDB versions with window functions.
WITH ranked AS (
    SELECT
        e.event_id,
        e.account_id,
        e.occurred_at,
        e.event_status,
        ROW_NUMBER() OVER (
            PARTITION BY e.account_id
            ORDER BY
                CASE WHEN e.occurred_at IS NULL THEN 1 ELSE 0 END,
                e.occurred_at DESC,
                e.event_id DESC
        ) AS rn
    FROM account_events AS e
)
SELECT account_id, event_id, occurred_at, event_status
FROM ranked
WHERE rn = 1
ORDER BY account_id;
```

MySQL/MariaDB also allow correlated subqueries with `ORDER BY ... LIMIT 1` when only one value is needed. When multiple columns from the winning row are required, use a window function, a `JOIN`, or version-appropriate features/techniques.

**Note on MySQL older than 8.0:** you cannot assume `ROW_NUMBER()` exists; you may need `NOT EXISTS`, correlated queries, or another approach, handling `NULL` and ties carefully.

### 15.1. Watch Out for Timestamps and Time Zones

MySQL has `TIMESTAMP` and `DATETIME` types with different time zone conversion semantics. PostgreSQL's `TIMESTAMPTZ` cannot be copied verbatim as the same type name in MySQL. When mixing multi-timezone data, determine whether columns store **instants (absolute points in time)** or **local wall-clock time**, then sort on properly normalized values.

## 16. Oracle Database: Analytic ROW_NUMBER and FETCH FIRST

Oracle uses the analytic function `ROW_NUMBER() OVER (...)`. Example:

```sql
-- Oracle: assuming ACCOUNT_EVENTS has corresponding columns.
SELECT account_id, event_id, occurred_at, event_status
FROM (
    SELECT
        e.account_id,
        e.event_id,
        e.occurred_at,
        e.event_status,
        ROW_NUMBER() OVER (
            PARTITION BY e.account_id
            ORDER BY e.occurred_at DESC NULLS LAST,
                     e.event_id DESC
        ) AS rn
    FROM account_events e
)
WHERE rn = 1;
```

Oracle supports `NULLS FIRST/LAST` and has default `NULL` placement rules that should be controlled explicitly when changing sort direction. On Oracle versions supporting `FETCH FIRST`, you can pick one row via `ORDER BY ... FETCH FIRST 1 ROW ONLY` inside a correlated query or appropriate `APPLY`.

Do not assume Oracle supports PostgreSQL's `LIMIT 1` or `DISTINCT ON`. When working with Oracle `DATE`, remember that Oracle's `DATE` includes time-of-day, whereas PostgreSQL's `DATE` stores only the calendar date.

## 17. SQLite: ROW_NUMBER and NULL Handling

SQLite from **3.25.0** supports window functions, including `ROW_NUMBER()`. Subquery pattern:

```sql
-- SQLite 3.25.0+, assuming account_events exists.
SELECT account_id, event_id, occurred_at
FROM (
    SELECT
        account_id,
        event_id,
        occurred_at,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY
                CASE WHEN occurred_at IS NULL THEN 1 ELSE 0 END,
                occurred_at DESC,
                event_id DESC
        ) AS rn
    FROM account_events
) ranked
WHERE rn = 1;
```

SQLite commonly stores timestamps as ISO-8601 strings, Unix epoch numbers, or Julian day numbers, lacking a dedicated `TIMESTAMPTZ` type like PostgreSQL. If records use **inconsistent string formats** or differing offsets, lexical text sorting may not reflect absolute chronological order. Normalize representations before applying the “latest per group” pattern.

In addition, an ungrouped SQLite scalar subquery may return an arbitrary first row when multiple rows match, but **never rely on that behavior** as a latest-record solution when `ORDER BY` is missing.

## 18. Comparing Query Patterns

| Pattern | Returns One Row per Group? | Keeps All Ties? | Strengths | Watch Out For |
|---|---|---|---|---|
| `ROW_NUMBER() = 1` | Yes, with deterministic sort keys | No | Broadly supported across modern DBMSs, easy to extend | Filter placement timing; tie-breaker |
| `RANK() = 1` | Not necessarily | Yes | Preserves all events sharing the maximum timestamp | Can return multiple rows per entity |
| PostgreSQL `DISTINCT ON` | Yes | No | Concise, convenient | PostgreSQL-only; leading `ORDER BY` rules |
| `LEFT JOIN LATERAL ... LIMIT 1` | Yes | No | Convenient with parent list, top-N index lookups | Dialect-specific; depends on parent count and indexes |
| SQL Server `OUTER APPLY TOP (1)` | Yes | No | Similar to lateral, preserves empty parents | T-SQL syntax; tie-breaker |
| `MAX(timestamp) + JOIN` | No if ties exist | Yes, for non-`NULL` timestamps | Easy to understand when tied max rows are desired | Duplicate rows, `NULL`, and missing children |
| `NOT EXISTS` (no newer row) | Yes if comparison forms total order | Possible if tie-breaker omitted | Needs no window functions | Easy to get `NULL` logic and performance wrong |
| `MAX(event_id)` | Returns only one ID value per group | No | Very concise when ID is a valid ordering key | Not equivalent to time-latest if ID isn't guaranteed |

The practical choice is typically **`ROW_NUMBER()` for cross-DBMS SQL** and **`DISTINCT ON`/`LATERAL` when using PostgreSQL with good reason**. No single choice is best for every dataset.

## 19. Indexes and Performance of “Latest per Group”

When a history table is large, finding the latest row per entity can incur high sorting or scanning costs.

With PostgreSQL and the rule:

```sql
WHERE account_id = :account_id
ORDER BY occurred_at DESC NULLS LAST,
         event_id DESC
LIMIT 1
```

you can consider a composite B-tree index:

```sql
CREATE INDEX idx_demo_events_latest
ON demo_account_events (
    account_id,
    occurred_at DESC NULLS LAST,
    event_id DESC
);
```

This index matches the column ordering needed to look up **one account's** history by latest timestamp, then ID. With `LATERAL ... LIMIT 1`, the database can use the index to quickly fetch the top row per account instead of sorting the entire history. However, **never assume the index is guaranteed to be used**, because the optimizer weighs table size, statistics, match selectivity, and cost.

### 19.1. Does an Index Help ROW_NUMBER?

Possibly, depending on the plan. When `ROW_NUMBER` partitions by `account_id` and sorts by `occurred_at DESC NULLS LAST, event_id DESC`, a matching composite index can help reduce or eliminate some sorting work. Still, the query may need to examine many rows to partition and assign ranks; having an index does not automatically turn it into “read only one event per customer”.

### 19.2. Index for Events with Valid Timestamps

If the business **always ignores `occurred_at NULL`**, PostgreSQL can consider a partial index:

```sql
CREATE INDEX idx_demo_events_latest_known
ON demo_account_events (
    account_id,
    occurred_at DESC,
    event_id DESC
)
WHERE occurred_at IS NOT NULL;
```

This index is most useful when the query also specifies `occurred_at IS NOT NULL` and the optimizer recognizes index applicability. If the query needs to fall back to `NULL` rows when an account has no known timestamps, this partial index **does not contain** those rows and cannot substitute for a full index.

### 19.3. Non-Unique Timestamps and Indexes

An index on `(account_id, occurred_at DESC)` does not establish a deterministic order **between two rows with the same timestamp**. If deterministic ordering is needed, include a unique key such as `event_id DESC` in both the query and the index (if justified by the index budget).

Avoid creating excessive indexes for every sort variation. They increase write overhead, storage footprint, and maintenance cost; choose based on workload and verify with actual execution plans.

### 19.4. Reading the Execution Plan

```sql
-- PostgreSQL
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    a.account_id,
    latest.event_id
FROM demo_accounts a
LEFT JOIN LATERAL (
    SELECT e.event_id
    FROM demo_account_events e
    WHERE e.account_id = a.account_id
    ORDER BY e.occurred_at DESC NULLS LAST,
             e.event_id DESC
    LIMIT 1
) latest ON TRUE;
```

Observe the following details:

- `Index Scan`/`Index Only Scan` or `Seq Scan`?
- Does a `Sort` node appear?
- How is `LIMIT` executed inside the child lookup branch?
- What do `actual rows`, `loops`, and `Buffers` show the query actually doing?
- How many parent accounts exist, and how many events per account?

The demo table has only 11 events, so `Seq Scan` is likely the sensible plan. Do not generalize from a tiny test that window functions are always slower than lateral joins or vice versa.

## 20. Do Not Use Whole-Query LIMIT Instead of “One per Group”

Common mistake:

```sql
SELECT account_id, event_id, occurred_at
FROM demo_account_events
ORDER BY occurred_at DESC NULLS LAST, event_id DESC
LIMIT 5;
```

This retrieves the **5 latest events across the entire table**, not the **latest event for 5 accounts**. One account can occupy multiple spots in the top 5 while another account does not appear at all.

Similarly:

```sql
SELECT account_id, MAX(occurred_at)
FROM demo_account_events
GROUP BY account_id
ORDER BY MAX(occurred_at) DESC
LIMIT 5;
```

returns the **5 groups with the most recent maximum timestamp**, without returning all attributes of the **row** achieving that timestamp. If full records are needed, combine with a row-selection pattern such as `ROW_NUMBER()` or `DISTINCT ON`.

### 20.1. Get Latest First, Then Paginate by Account

Suppose a UI needs accounts sorted by ID showing their latest event:

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY occurred_at DESC NULLS LAST, event_id DESC
        ) AS rn
    FROM demo_account_events e
)
SELECT a.account_id, a.account_name, r.event_id
FROM demo_accounts a
LEFT JOIN ranked r
  ON r.account_id = a.account_id AND r.rn = 1
ORDER BY a.account_id
LIMIT 3 OFFSET 0;
```

On the sample dataset, the first page is accounts **101, 102, 103** with one corresponding event each. That does not mean every plan must rank the entire table before applying `LIMIT`; the optimizer can transform execution while preserving semantics. The business intent is to **paginate entities** after identifying one representative row per entity.

If using offset pagination while data changes between page loads, rows can still shift. For large-scale UIs, consider keyset pagination and snapshots/versioning when consistency is needed.

## 21. Mind Consistency Under Concurrent Updates

A record can be inserted right after a query reads the data. SQL's “latest” result generally describes only the data **visible within the transaction/snapshot context of that query**, not a guarantee that the result remains latest at every moment afterward.

If an application runs two separate statements:

1. `SELECT MAX(occurred_at)` to find the latest timestamp.
2. `SELECT ... WHERE occurred_at = :max_time` to fetch details.

data can change **between the two statements**, causing mismatches or unexpected ties. A single query with `ROW_NUMBER()` or `LATERAL` generally avoids unnecessary splitting, though exact consistency still depends on transactions and the DBMS.

For requirements like “read latest and update status”, you must also consider locks, isolation levels, concurrent updates, and events arriving after the read. Selecting the right latest row in a query **does not replace** a concurrency control policy.

### 21.1. Do Not Conflate Latest Event with Current State

A sequence of events might be:

```text
PENDING → PAID → CANCELLED → RESTORED
```

Current state may depend on **event-application rules**, not simply picking one row by timestamp, especially when events arrive late or carry versions. In event-sourced logs, you may need to replay events by sequence/revision to derive state rather than assuming the `event_status` on the latest row is the effective state.

### 21.2. When Not to Use Timestamps as Tie-Breakers

If multiple servers have clock drift or timestamps only have second-level precision, events easily tie or invert order. Systems needing strong business ordering can use:

- A `version_no` incremented under transactional control per entity.
- A sequence number from the event source.
- A pair `(effective_at, revision_no)`.
- An event ID used strictly as a tie-breaker when a reliable chronological order already exists.

**A single `BIGSERIAL`/`IDENTITY` column does not guarantee absolute commit order** under concurrent transactions or rollbacks, depending on DBMS internals. Choose a key that fits the real meaning of “latest”.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Fetching only `MAX(timestamp)` when ID/status are needed | Unknown which row the other columns belong to | Use `ROW_NUMBER()`, `LATERAL`, or proper rule-based JOIN |
| `MAX(timestamp) JOIN` while forgetting ties | One entity can produce multiple rows | Add a tie-breaker for one row; keep `RANK` if all ties are wanted |
| Using `MAX(event_id)` as the latest marker | IDs may not increase monotonically with event time | Identify the business timestamp/version column |
| `ORDER BY timestamp DESC` without handling `NULL` | PostgreSQL may place `NULL` first | Use `DESC NULLS LAST` or `CASE` |
| `ROW_NUMBER` missing a secondary key | Rows sharing a timestamp have non-deterministic order | Add a unique key as tie-breaker |
| Using `RANK()` with a unique ID while wanting timestamp ties | Rows sharing a timestamp lose their tie | Rank only by timestamp, not by ID |
| Placing `event_status='PAID'` at the wrong layer | Confuses “latest PAID” with “latest is PAID” | Decide whether to filter before or after ranking |
| `WHERE ranked.rn=1` after `LEFT JOIN` | Drops accounts with no events | Move `rn = 1` into `ON` or a `latest` CTE |
| Filtering `occurred_at IS NOT NULL` outside `LEFT JOIN` | Can drop accounts without valid timestamps | Filter inside the subset before picking latest |
| `LIMIT 1` without `ORDER BY` | Picks an arbitrary plan-dependent row | Specify sort columns and tie-breaker explicitly |
| Table-wide `LIMIT 10` when wanting one row per entity | Returns only the global top 10 | Partition first or use per-parent top 1 |
| `DISTINCT` to hide row-multiplying JOINs | Drops valid rows without selecting the right latest | Fix the row multiplication cause and selection rule |
| Copying `DISTINCT ON` into SQL Server/MySQL | Syntax error | Use `ROW_NUMBER` or native DBMS syntax |
| Using `MAX(recorded_at)` instead of `MAX(occurred_at)` blindly | Late-arriving events win under the wrong criterion | Choose the right business timestamp |
| Missing tenant in `PARTITION BY`/`JOIN` | Mixes histories of same-ID entities across tenants | Include the full scope key |
| Assuming an index automatically makes latest queries fast | Optimizer may still scan or sort | Check `EXPLAIN` on realistic data |

## 23. Practice Exercises with Solutions

### Exercise 1. Query One Latest Row by Timestamp

**Requirement:** for each `account_id` with events, retrieve exactly one `event_id` by latest `occurred_at`, `NULL` last, larger ID wins ties.

**Solution:**

```sql
WITH ranked AS (
    SELECT
        account_id, event_id, occurred_at,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY occurred_at DESC NULLS LAST, event_id DESC
        ) AS rn
    FROM demo_account_events
)
SELECT account_id, event_id
FROM ranked
WHERE rn = 1
ORDER BY account_id;
```

Result: `(101,1003)`, `(102,2002)`, `(103,3001)`, `(104,4002)`. Account 105 has no events and does not appear.

### Exercise 2. Preserve Accounts Without Events

**Requirement:** modify Exercise 1 so account 105 still appears.

**Solution:**

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY occurred_at DESC NULLS LAST, event_id DESC
        ) AS rn
    FROM demo_account_events e
)
SELECT a.account_id, r.event_id
FROM demo_accounts a
LEFT JOIN ranked r
  ON r.account_id = a.account_id AND r.rn = 1
ORDER BY a.account_id;
```

Result adds `(105,NULL)`. Place `rn = 1` in `ON`, not in `WHERE`.

### Exercise 3. All Events Sharing the Latest Timestamp

**Requirement:** for each account, keep all rows sharing the maximum `occurred_at`.

**Solution:**

```sql
WITH ranked AS (
    SELECT
        account_id, event_id, occurred_at,
        RANK() OVER (
            PARTITION BY account_id
            ORDER BY occurred_at DESC NULLS LAST
        ) AS rnk
    FROM demo_account_events
)
SELECT account_id, event_id
FROM ranked
WHERE rnk = 1
ORDER BY account_id, event_id;
```

Account 101 has two rows: 1002 and 1003. Account 104 has two `occurred_at NULL` rows: 4001 and 4002. If only **known** timestamps are wanted, add `WHERE occurred_at IS NOT NULL` at the input layer before ranking.

### Exercise 4. Latest PAID vs. Latest Is PAID

**Requirement:** state the result for account 101 in the two queries “latest `PAID` event” and “is the latest event `PAID`?”.

**Solution:** the latest `PAID` event is **1002**. The overall latest event is **1003 (CANCELLED)**, so “latest is PAID” evaluates to **FALSE** or excludes account 101 if filtering by status after selecting the latest.

### Exercise 5. Distinguishing occurred_at and recorded_at

**Question:** for account 102, what is the latest ID according to each column?

**Solution:** by `occurred_at`, it is **2002**; by `recorded_at`, it is **2003**. Event 2003 occurred earlier but was recorded later.

### Exercise 6. PostgreSQL DISTINCT ON

**Requirement:** use a single `DISTINCT ON` query to retrieve the most recent event per `account_id`.

**Solution:**

```sql
SELECT DISTINCT ON (account_id)
    account_id, event_id, occurred_at
FROM demo_account_events
ORDER BY account_id,
         occurred_at DESC NULLS LAST,
         event_id DESC;
```

Result has one row per account with events. This is PostgreSQL-specific syntax.

### Exercise 7. PostgreSQL LATERAL

**Requirement:** use `LEFT JOIN LATERAL` to return one row for every account, including accounts without events.

**Solution:**

```sql
SELECT a.account_id, latest.event_id
FROM demo_accounts a
LEFT JOIN LATERAL (
    SELECT event_id
    FROM demo_account_events e
    WHERE e.account_id = a.account_id
    ORDER BY e.occurred_at DESC NULLS LAST, e.event_id DESC
    LIMIT 1
) latest ON TRUE
ORDER BY a.account_id;
```

ID 105 has `event_id NULL`.

### Exercise 8. Identifying the Bug with MAX + JOIN

**Question:** why can finding `MAX(occurred_at)` and joining back to the events table return two rows for account 101?

**Solution:** both 1002 and 1003 share the same maximum timestamp. `MAX` returns **one timestamp value**, not a guarantee of only **one record having that timestamp**. If you want all tied rows, that is right; if you want one row, you must add a selection policy.

### Exercise 9. No Valid Timestamp

**Requirement:** when `occurred_at` must be non-`NULL`, which accounts have no valid records in the dataset?

**Solution:** accounts **104** (has events, but all have `occurred_at NULL`) and **105** (no events). When using `LEFT JOIN` against the subset filtered by `occurred_at IS NOT NULL`, both have `latest_event_id NULL`; to distinguish them, count source events.

### Exercise 10. Index Recommendation

**Requirement:** PostgreSQL frequently runs `LIMIT 1` by `account_id`, `occurred_at DESC NULLS LAST`, and `event_id DESC`. Propose an index worth considering.

**Solution:**

```sql
CREATE INDEX idx_demo_latest
ON demo_account_events (
    account_id,
    occurred_at DESC NULLS LAST,
    event_id DESC
);
```

This index can support fetching an account's rows in the required order. Verify actual execution plans, write frequency, and table size before deploying to production.

## Conclusion

“Finding the latest record for each entity” is the problem of **selecting one entire row in each group according to a deterministic order**, not merely computing `MAX(timestamp)`. When you need **one row per group**, `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` is a clear pattern that works broadly across DBMSs. In PostgreSQL, `DISTINCT ON` is very concise and `LEFT JOIN LATERAL ... LIMIT 1` is convenient when preserving all parent entities. When you want **all rows sharing the latest timestamp**, use `RANK() = 1` or an appropriate tie-preserving technique.

A correct query must clearly define the **timestamp column**, **tie-breaking rule**, **`NULL` placement**, **whether filters apply before or after selecting the latest**, and **whether entities without child records are kept**. Never treat the largest ID as time without a business guarantee; never use `LIMIT 1` without `ORDER BY`; and include the full tenant/scope key when groups have composite identifiers. For large tables, design indexes around the grouping key and sort order, and verify with execution plans rather than guessing from syntax. These principles keep your “latest record per entity” pattern accurate, deterministic, and portable across database engines.
