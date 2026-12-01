# Cumulative Count of Distinct Entities Over Time

A system can record multiple events from the same user: viewing a page, signing up, purchasing, opening the app, and returning the next day. When building reports, two metrics are very easy to confuse:

- **Daily distinct entities** (*daily distinct*, such as DAU): how many distinct `user_id`s were active on that day?
- **Cumulative distinct entities through that day** (*cumulative distinct*, *ever-seen unique*): from the start of measurement through the end of that day, how many distinct `user_id`s has the system ever seen?

A user active on both Monday and Tuesday is counted **once on each day** in DAU, yet **only once in the entire cumulative count**. Therefore, **you cannot take `SUM(daily distinct users)` as cumulative distinct users**. Summing them double-counts returning users.

In SQL, an accurate, readable, and portable query pattern is:

1. Define the **entity identifier** to count and what qualifies an event.
2. Find each entity's **first-seen date** (`MIN(event_day)` after `GROUP BY user_id`).
3. Count **newly first-seen entities per day**.
4. Generate a full date spine if the report must include days with no events.
5. Use `SUM(new_users) OVER (ORDER BY day ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` to accumulate **new** entities.

Each person contributes exactly **one unit on their first-seen date**, so subsequent activity does not inflate the cumulative total. The pattern also works for first-time buyers, unique seen devices, processed case IDs, and many other **distinct entities**, as long as the identifier is well-defined.

This lesson belongs to the **Query Patterns** chapter of **Database SQL**. Primary examples use **PostgreSQL**, with self-contained temporary data and business dates in `Asia/Ho_Chi_Minh`. Later sections compare techniques across SQL Server, MySQL 8+, BigQuery, and other DBMSs. Dialect-dependent snippets are labeled explicitly.

## 1. Defining the Exact Metric to Measure

Suppose an application has this event log:

```text
Day 1: user A, user B
Day 2: user A, user C
Day 3: user B, user D
```

| Day | Entities Seen That Day | Daily Distinct | Newly First-Seen | Cumulative Distinct |
| --- | --- | ---: | ---: | ---: |
| 1 | A, B | 2 | 2 | 2 |
| 2 | A, C | 2 | 1 | 3 |
| 3 | B, D | 2 | 1 | 4 |

The **sum of daily distincts** is `2 + 2 + 2 = 6`, yet the set of ever-seen entities is `{A, B, C, D}`, which has **4** entities.

Notation:

- \(U_d\): set of identifiers appearing on day \(d\).
- \(A_d\): set of identifiers that appeared **at least once** from the start of the period through day \(d\).
- \(N_d\): set of identifiers whose **first appearance** falls on day \(d\).

We have:

\[
A_d = \bigcup_{t \le d} U_t
\]

and:

\[
N_d = U_d \setminus \bigcup_{t < d} U_t
\]

Because the sets \(N_d\) are **mutually disjoint**, the cumulative distinct count equals:

\[
|A_d| = \sum_{t \le d} |N_t|
\]

From this follows a key SQL principle: **collapse repeated events down to a single first appearance per identifier before taking a running SUM**.

### 1.1. “Cumulative Unique” Differs from “Currently Active”

The count of **ever-seen** users normally **never decreases** over time, as long as the underlying history and metric definition remain fixed. Someone inactive today stays in the ever-seen set.

In contrast:

- **DAU**: distinct active users per day; can rise or fall.
- **MAU**: distinct active users in a month, not the sum of DAU.
- **Rolling 7-day active**: users with at least one event in the **last seven days**; can drop as prior users age out of the window.
- **Cumulative unique**: users ever seen since the **accumulation start date** through the date under review.

Before writing SQL, align on **which quantity you are measuring**; “cumulative users”, “new users”, and “active users” are not interchangeable.

## 2. Entity Identifier and Source Data Grain

Suppose the events table has:

```text
event_id | actor_id | occurred_at | event_type | channel
```

Each row is **one event**, not one person. A single person can generate many rows:

```text
user u01:
  10/01: VIEW
  10/02: PURCHASE
  10/06: SIGNUP
```

If the goal is counting **distinct people**, `event_id` is not the counting key; `actor_id` is the conceptual key. If the goal is **distinct devices**, you need a properly defined `device_id`, not `user_id`.

| Identifier Type | Questions to Clarify |
| --- | --- |
| `user_id` | Does one account map to one real person? Are there guest/anonymous accounts? |
| `customer_id` | Is a single customer stored across multiple systems under different IDs? |
| `device_id` | Does switching devices or clearing cookies create a new ID? |
| `order_id` | Is the ID globally unique or unique only per source/tenant? |
| `email` | Are casing, whitespace, changed emails, or shared emails normalized? |

**`COUNT DISTINCT` is only as accurate as the chosen key and input rules.** It cannot automatically deduce that two devices belong to one person or that two codes represent the same customer.

### 2.1. NULL and Empty Strings

In SQL, `COUNT(DISTINCT actor_id)` ignores **`NULL`**. If the system logs anonymous events with `actor_id NULL`, those events **are not counted as a distinct user**. That is usually the right policy since `NULL` does not identify a specific entity.

However, an empty string `''` or whitespace-only string is **non-NULL** and would be counted as a real identifier. Depending on your data contract, normalize upfront—for example in PostgreSQL:

```sql
NULLIF(BTRIM(actor_id), '')
```

This converts empty strings after trimming whitespace into `NULL`. **Do not arbitrarily normalize** by lowercasing, stripping characters, or merging identifiers without business approval; altering the key rewrites all historical distinct counts.

## 3. PostgreSQL Dataset with Repeat Actors and Empty Days

Create a temporary table within a PostgreSQL session:

```sql
CREATE TEMP TABLE demo_unique_events (
    event_id INTEGER PRIMARY KEY,
    actor_id TEXT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL,
    channel TEXT NOT NULL
);

INSERT INTO demo_unique_events
    (event_id, actor_id, occurred_at, event_type, channel)
VALUES
    ( 1, 'u01', TIMESTAMPTZ '2026-10-01 00:30:00+07', 'VIEW',     'WEB'),
    ( 2, 'u02', TIMESTAMPTZ '2026-10-01 10:00:00+07', 'SIGNUP',   'WEB'),
    ( 3, 'u01', TIMESTAMPTZ '2026-10-02 09:00:00+07', 'PURCHASE', 'STORE'),
    ( 4, 'u03', TIMESTAMPTZ '2026-10-02 11:00:00+07', 'VIEW',     'WEB'),
    ( 5, 'u02', TIMESTAMPTZ '2026-10-04 08:00:00+07', 'VIEW',     'APP'),
    ( 6, 'u04', TIMESTAMPTZ '2026-10-04 12:00:00+07', 'SIGNUP',   'APP'),
    ( 7, 'u03', TIMESTAMPTZ '2026-10-04 15:00:00+07', 'SIGNUP',   'WEB'),
    ( 8, 'u05', TIMESTAMPTZ '2026-10-06 09:00:00+07', 'VIEW',     'STORE'),
    ( 9, NULL,  TIMESTAMPTZ '2026-10-06 10:00:00+07', 'VIEW',     'WEB'),
    (10, 'u01', TIMESTAMPTZ '2026-10-06 11:00:00+07', 'SIGNUP',   'APP'),
    (11, 'u06', TIMESTAMPTZ '2026-10-07 20:00:00+07', 'PURCHASE', 'APP'),
    (12, 'u07', TIMESTAMPTZ '2026-10-08 10:00:00+07', 'VIEW',     'WEB'),
    (13, 'u04', TIMESTAMPTZ '2026-10-08 12:00:00+07', 'PURCHASE', 'STORE'),
    (14, 'u07', TIMESTAMPTZ '2026-10-08 14:00:00+07', 'VIEW',     'APP'),
    (15, 'u06', TIMESTAMPTZ '2026-10-08 15:00:00+07', 'SIGNUP',   'STORE'),
    (16, 'u08', TIMESTAMPTZ '2026-10-09 01:00:00+07', 'VIEW',     'WEB');
```

There are **16 events**, including one event with `actor_id NULL`. Known identifiers are **`u01` through `u08`**, totaling **8 distinct entities**. **10/03** and **10/05** have no events; they test whether the report displays days with zero new entities.

### 3.1. Daily Activity and First-Seen Breakdown

| Date in Vietnam | Active Entities (Excluding NULL) | Daily Distinct | Newly First-Seen |
| --- | --- | ---: | --- |
| 2026-10-01 | u01, u02 | 2 | u01, u02 |
| 2026-10-02 | u01, u03 | 2 | u03 |
| 2026-10-03 | — | 0 | — |
| 2026-10-04 | u02, u03, u04 | 3 | u04 |
| 2026-10-05 | — | 0 | — |
| 2026-10-06 | u05, u01 | 2 | u05 |
| 2026-10-07 | u06 | 1 | u06 |
| 2026-10-08 | u07, u04, u06 | 3 | u07 |
| 2026-10-09 | u08 | 1 | u08 |

10/06 also has an event with `actor_id` **`NULL`**; that event adds no new distinct identifier.

The sum of daily distincts is **14 actor-days** (`2+2+3+2+1+3+1`), while total distinct actors across the whole period is **8**. Both numbers are true, yet answer **two different questions**.

## 4. Converting Timestamps to Dates in the Reporting Time Zone

Events are stored as `TIMESTAMPTZ`: they represent exact **instants**, yet reporting by **local date** requires specifying a time zone. In PostgreSQL:

```sql
SELECT
    event_id,
    actor_id,
    occurred_at,
    (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE AS event_day
FROM demo_unique_events
ORDER BY occurred_at, event_id;
```

`AT TIME ZONE 'Asia/Ho_Chi_Minh'` converts the instant to Vietnam wall-clock time, then `::DATE` extracts the date. This avoids depending on the session's default time zone when determining `event_day`.

**Notably:** event 1 occurred at **00:30 on 10/01 in Vietnam**, which is **17:30 on 09/30 UTC**. Running `occurred_at::DATE` in a UTC session puts that event on **09/30**, shifting `u01`'s first-seen date and period-boundary cumulative counts.

### 4.1. Date Definitions Must Be Consistent Across the Entire Query

Never use Vietnam dates in `GROUP BY` while using UTC dates in filters or calendar generation. A time filter for local date 10/01 can use a **half-open** range:

```sql
WHERE occurred_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-10-02 00:00:00+07'
```

This captures all instants in calendar day 10/01 at `+07` without guessing end-of-day fractional seconds. In DST regions, compute bounds in the business time zone rather than blindly adding 24 UTC hours.

### 4.2. Event Time Differs from Ingestion Time

`occurred_at` is **when the event actually happened**, whereas streaming systems often also track `ingested_at` (when the pipeline received it). An event from 10/01 might reach the warehouse on 10/05. If the KPI is ever-seen users **by event occurrence date**, base it on `occurred_at` alongside a policy for late-arriving data.

Using `ingested_at` instead yields a **different metric**: users first observed by ingestion date. Never mix the two concepts in one time series without labeling clearly.

## 5. Core Step: Finding Each Entity's First-Seen Date

For each actor, keep **one single first date**. PostgreSQL:

```sql
WITH normalized_events AS (
    SELECT
        actor_id,
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
            AS event_day
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
),
first_seen AS (
    SELECT
        actor_id,
        MIN(event_day) AS first_day
    FROM normalized_events
    GROUP BY actor_id
)
SELECT actor_id, first_day
FROM first_seen
ORDER BY first_day, actor_id;
```

Result:

| actor_id | first_day |
| --- | --- |
| u01 | 2026-10-01 |
| u02 | 2026-10-01 |
| u03 | 2026-10-02 |
| u04 | 2026-10-04 |
| u05 | 2026-10-06 |
| u06 | 2026-10-07 |
| u07 | 2026-10-08 |
| u08 | 2026-10-09 |

`GROUP BY actor_id` guarantees one row per non-NULL ID. `MIN(event_day)` selects the earliest date with at least one event under the timezone rule.

### 5.1. Why Not Take MIN per Day?

If you group by:

```sql
GROUP BY event_day, actor_id
```

a returning user creates **another row** on a later day. To get **one unique date across the actor's entire history**, `GROUP BY` only the identifier key (plus any scope keys that define distinct entities, such as `tenant_id`) and take `MIN` date.

### 5.2. Use First Timestamp Instead of Date When Attributes Are Needed

If you only need the first-seen date, `MIN(event_day)` is simple. If you also need **which `channel` the first event came from**, or the first record's `event_type`, select **one single first event row**, e.g. via `ROW_NUMBER()` with a tie-breaker when timestamps collide. Taking `MIN(occurred_at)` and grabbing an arbitrary channel from another row risks inconsistent metadata.

## 6. Counting Newly First-Seen Entities per Day

Once each actor has only one row in `first_seen`, count **new entities**:

```sql
WITH first_seen AS (
    SELECT
        actor_id,
        MIN(
            (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        ) AS first_day
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
    GROUP BY actor_id
)
SELECT
    first_day,
    COUNT(*) AS new_actors
FROM first_seen
GROUP BY first_day
ORDER BY first_day;
```

Result:

| first_day | new_actors |
| --- | ---: |
| 2026-10-01 | 2 |
| 2026-10-02 | 1 |
| 2026-10-04 | 1 |
| 2026-10-06 | 1 |
| 2026-10-07 | 1 |
| 2026-10-08 | 1 |
| 2026-10-09 | 1 |

There are no rows for 10/03 and 10/05 because **zero actors appeared for the first time** on those two days. Every actor contributes exactly **once** on one day, so `new_actors` sums to 8 over the whole period.

**Important:** `new_actors` here means *newly observed actors*—entities **having their first event in the source under analysis**. That is not necessarily **newly registered users**. Someone who had a `VIEW` long ago and only did `SIGNUP` today is “signed up today”, yet **not newly observed** in the event log.

## 7. Using SUM OVER to Compute Cumulative Distinct Count

Now summing across days is **valid**, because we are not summing DAU—we are summing **first-time appearances**:

```sql
WITH first_seen AS (
    SELECT
        actor_id,
        MIN(
            (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        ) AS first_day
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
    GROUP BY actor_id
),
new_by_day AS (
    SELECT
        first_day,
        COUNT(*) AS new_actors
    FROM first_seen
    GROUP BY first_day
)
SELECT
    first_day,
    new_actors,
    SUM(new_actors) OVER (
        ORDER BY first_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_unique_actors
FROM new_by_day
ORDER BY first_day;
```

Result:

| first_day | new_actors | cumulative_unique_actors |
| --- | ---: | ---: |
| 2026-10-01 | 2 | 2 |
| 2026-10-02 | 1 | 3 |
| 2026-10-04 | 1 | 4 |
| 2026-10-06 | 1 | 5 |
| 2026-10-07 | 1 | 6 |
| 2026-10-08 | 1 | 7 |
| 2026-10-09 | 1 | 8 |

`SUM(new_actors) OVER (...)` is a **running sum of new entities**, not a direct distinct count over each event frame. The window keeps every daily row intact, appending the cumulative column.

### 7.1. Why Specify ROWS Explicitly?

```sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

means summing from the first daily row through the current daily row ordered by `first_day`. In `new_by_day`, each `first_day` has exactly **one row**, so there are no same-day ties.

If the window input were not `GROUP BY`d and still had multiple rows per day, the default `RANGE` frame would sum same-day rows together, whereas `ROWS` without a unique tie-breaker could yield **different cumulative numbers on events within the same day**. The clearest pattern for a **one-point-per-day** chart is **aggregating by day first**, then running the window.

### 7.2. Cumulative Unique Typically Never Decreases

Above, the cumulative count climbs from 2 to 8. Given a fixed event set and fixed identifier rules, the ever-seen distinct count **never decreases** moving forward in time. If a “cumulative unique” chart ever drops on a later day, check whether the metric is actually rolling active, historical rows were edited/deleted, the recomputation window shifted, or identifier/filter logic changed.

## 8. Filling Days with Zero New Entities

Daily charts typically need 10/03 and 10/05 shown with **`new_actors = 0`** and an **unchanged** cumulative total. Because `GROUP BY` on events does not invent empty days, generate a **calendar spine** via PostgreSQL's `generate_series`.

```sql
WITH normalized_events AS (
    SELECT
        actor_id,
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
            AS event_day
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
),
first_seen AS (
    SELECT
        actor_id,
        MIN(event_day) AS first_day
    FROM normalized_events
    GROUP BY actor_id
),
new_by_day AS (
    SELECT
        first_day,
        COUNT(*) AS new_actors
    FROM first_seen
    GROUP BY first_day
),
calendar_days AS (
    SELECT d::DATE AS report_day
    FROM generate_series(
        DATE '2026-10-01',
        DATE '2026-10-09',
        INTERVAL '1 day'
    ) AS g(d)
),
daily_series AS (
    SELECT
        c.report_day,
        COALESCE(n.new_actors, 0) AS new_actors
    FROM calendar_days AS c
    LEFT JOIN new_by_day AS n
        ON n.first_day = c.report_day
)
SELECT
    report_day,
    new_actors,
    SUM(new_actors) OVER (
        ORDER BY report_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_unique_actors
FROM daily_series
ORDER BY report_day;
```

Complete result:

| report_day | new_actors | cumulative_unique_actors |
| --- | ---: | ---: |
| 2026-10-01 | 2 | 2 |
| 2026-10-02 | 1 | 3 |
| 2026-10-03 | 0 | 3 |
| 2026-10-04 | 1 | 4 |
| 2026-10-05 | 0 | 4 |
| 2026-10-06 | 1 | 5 |
| 2026-10-07 | 1 | 6 |
| 2026-10-08 | 1 | 7 |
| 2026-10-09 | 1 | 8 |

**Key point:** the calendar here controls only **which days are displayed**. Finding first-seen dates still relies on **all eligible historical events**—never clip events prior to 10/01 if actors existed before the display window.

### 8.1. Why Not Leave Empty Days as NULL?

`LEFT JOIN` produces `n.new_actors = NULL` when no `new_by_day` group matches. `COALESCE(..., 0)` turns **zero new actors** into `0` per metric definition. This differs from an unverified business field; here `COUNT(*)` already established the count of new entities, so a day with no new entities truly has **0**.

### 8.2. Where Can the Calendar Come From?

- PostgreSQL: `generate_series`.
- SQL Server: calendar table, recursive CTE, or version-appropriate series function.
- MySQL 8+: recursive CTE or calendar table.
- BigQuery: `GENERATE_DATE_ARRAY` with `UNNEST`.
- Oracle: calendar table or Oracle row-generation techniques.
- Data warehouse: a **calendar dimension** table managing dates, fiscal periods, weeks, and holidays.

`generate_series` is not universal across all DBMSs. What matters is **producing one row per display day**, then `LEFT JOIN`ing the new-entity counts.

## 9. Common Mistake: Summing Daily COUNT DISTINCT

A query that looks plausible at first glance:

```sql
WITH daily_active AS (
    SELECT
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
            AS event_day,
        COUNT(DISTINCT actor_id) AS daily_unique
    FROM demo_unique_events
    GROUP BY 1
)
SELECT
    event_day,
    daily_unique,
    SUM(daily_unique) OVER (
        ORDER BY event_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS wrong_cumulative_unique
FROM daily_active
ORDER BY event_day;
```

`wrong_cumulative_unique` climbs all the way to **14**, even though only **8 distinct actors** exist. Because the same actor appears across multiple days, they contribute to `daily_unique` **multiple times**.

| Date | Daily Unique | Running Sum of DAU (Wrong If Called Cumulative Unique) | True Cumulative Unique |
| --- | ---: | ---: | ---: |
| 10/01 | 2 | 2 | 2 |
| 10/02 | 2 | 4 | 3 |
| 10/03 | 0 | 4 | 3 |
| 10/04 | 3 | 7 | 4 |
| 10/05 | 0 | 7 | 4 |
| 10/06 | 2 | 9 | 5 |
| 10/07 | 1 | 10 | 6 |
| 10/08 | 3 | 13 | 7 |
| 10/09 | 1 | 14 | 8 |

The two columns differ because the **unit being summed** differs:

- Running sum of DAU counts **actor-days**.
- Cumulative unique counts **distinct identifiers ever seen**.

If a report genuinely asks for “cumulative active user-days”, summing DAU is fine—just never call it cumulative unique users.

### 9.1. Why Isn't COUNT DISTINCT with OVER a Universal Answer?

Learners often try:

```sql
-- PostgreSQL: DISTINCT is not supported in this window aggregate form.
SELECT
    actor_id,
    COUNT(DISTINCT actor_id) OVER (
        ORDER BY occurred_at
    )
FROM demo_unique_events;
```

PostgreSQL does not implement `DISTINCT` directly inside window aggregates. Other engines have their own capabilities or limitations; never assume `COUNT(DISTINCT ...) OVER (ORDER BY ...)` runs and computes the right KPI everywhere.

Even on engines that support it, event-level grain differs from a **one-row-per-day** output. The **first-seen → `new_by_day` → cumulative `SUM`** pattern is clearer and far more portable across dialects.

## 10. Independent Verification via COUNT DISTINCT up to Each Cutoff Date

For small datasets or validation checks, you can directly count distinct IDs seen **before the next day**:

```sql
WITH calendar_days AS (
    SELECT d::DATE AS report_day
    FROM generate_series(
        DATE '2026-10-01',
        DATE '2026-10-09',
        INTERVAL '1 day'
    ) AS g(d)
)
SELECT
    c.report_day,
    (
        SELECT COUNT(DISTINCT e.actor_id)
        FROM demo_unique_events AS e
        WHERE e.actor_id IS NOT NULL
          AND e.occurred_at < (
              (c.report_day + 1)::TIMESTAMP
              AT TIME ZONE 'Asia/Ho_Chi_Minh'
          )
    ) AS cumulative_unique_actors
FROM calendar_days AS c
ORDER BY c.report_day;
```

The condition:

```sql
e.occurred_at < start_of_next_local_day
```

includes **every event before the end of `report_day`** (including history prior to the display window). On 10/09, the result is 8. This correlated subquery recomputes `DISTINCT` for every single day, making it **expensive over long date spans and large tables**. It is great for **technical verification and explaining logic**, not necessarily optimal for production dashboards.

### 10.1. Why Is “Before Tomorrow” Better Than “Through End of Today”?

There is no need to craft `23:59:59.999999` and risk missing higher-precision fractional timestamps. The boundary:

```text
[start of history, start of next day)
```

is a **half-open** interval capturing every instant of the target day.

### 10.2. Direct Full-Period Distinct Count

A simple sanity check:

```sql
SELECT COUNT(DISTINCT actor_id) AS unique_actors
FROM demo_unique_events;
-- 8
```

Given identical inputs and scope, the **final period cumulative value** must equal the direct distinct count across all events through period end. If they disagree, inspect `first_seen` logic, filters, time zone, `NULL` IDs, and pre-window history.

## 11. When the Reporting Window Starts Mid-History

Suppose the system has been running since September, yet the dashboard only displays **10/01–10/09**. Filtering the events table:

```sql
-- Can distort the "ever seen in history" definition:
WHERE occurred_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
```

**before `MIN` first-seen** causes users active in September who return in October to be labeled “first seen in October”. That metric actually measures **first seen within the truncated window**, not all-time new users.

The right approach depends on the requirement:

1. If the KPI is **ever seen since system launch**, compute `first_seen` over **all eligible history**, then filter only the **display dates** in the final output.
2. If the KPI is **distinct within the window starting 10/01**, 10/01 is the measurement boundary; someone active earlier who returns during the window belongs to the window's distinct set. Compute `first_seen` **within the window**, because the metric definition itself is windowed.

### 11.1. Pattern with a Pre-Window Baseline

For an **all-time historical cumulative** KPI, actors seen **before the display start date** form a **baseline**. PostgreSQL example:

```sql
WITH first_seen AS (
    SELECT
        actor_id,
        MIN(
            (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        ) AS first_day
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
    GROUP BY actor_id
),
baseline AS (
    SELECT COUNT(*) AS users_before_period
    FROM first_seen
    WHERE first_day < DATE '2026-10-01'
),
new_by_day AS (
    SELECT first_day, COUNT(*) AS new_users
    FROM first_seen
    WHERE first_day >= DATE '2026-10-01'
      AND first_day <= DATE '2026-10-09'
    GROUP BY first_day
),
calendar_days AS (
    SELECT d::DATE AS report_day
    FROM generate_series(
        DATE '2026-10-01',
        DATE '2026-10-09',
        INTERVAL '1 day'
    ) AS g(d)
),
daily_series AS (
    SELECT
        c.report_day,
        COALESCE(n.new_users, 0) AS new_users
    FROM calendar_days AS c
    LEFT JOIN new_by_day AS n
        ON n.first_day = c.report_day
)
SELECT
    d.report_day,
    d.new_users,
    b.users_before_period
      + SUM(d.new_users) OVER (
            ORDER BY d.report_day
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_unique_all_history
FROM daily_series AS d
CROSS JOIN baseline AS b
ORDER BY d.report_day;
```

In our sample data, `users_before_period = 0`, matching Section 8. If **100 actors** appeared before 10/01, 10/01's cumulative value would be **102** instead of 2, provided the two new actors on 10/01 were not already in the baseline.

**Never just tack a baseline onto a `daily_new` list that was pre-filtered incorrectly.** The `first_seen` step must span the entire history defined by the KPI.

### 11.2. When Does “New in Period” Make Sense?

Sometimes the business intentionally wants a **distinct count reset at period start**, e.g., “since the campaign launched, how many distinct IDs interacted with the campaign?”. Someone active before the campaign is still **new to the campaign's interaction set** upon their first campaign interaction. Filtering to **campaign events** before `MIN` is then completely right.

Metric names and descriptions should state clearly: **“ever seen all-time”**, **“first interaction in campaign”**, or **“unique since selected date”**.

## 12. Counting Distinct Entities by Specific Action

Suppose you want actors **who have ever had a `SIGNUP` event**, accumulated by first `SIGNUP` date. **Filter the event type before computing `first_seen` for the `SIGNUP` KPI**:

```sql
WITH first_signup AS (
    SELECT
        actor_id,
        MIN(
            (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        ) AS first_signup_day
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
      AND event_type = 'SIGNUP'
    GROUP BY actor_id
),
new_signup_actors AS (
    SELECT
        first_signup_day,
        COUNT(*) AS new_signup_actors
    FROM first_signup
    GROUP BY first_signup_day
)
SELECT
    first_signup_day,
    new_signup_actors,
    SUM(new_signup_actors) OVER (
        ORDER BY first_signup_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_signup_actors
FROM new_signup_actors
ORDER BY first_signup_day;
```

Result:

| first_signup_day | new_signup_actors | cumulative_signup_actors |
| --- | ---: | ---: |
| 2026-10-01 | 1 | 1 |
| 2026-10-04 | 2 | 3 |
| 2026-10-06 | 1 | 4 |
| 2026-10-08 | 1 | 5 |

Actors with `SIGNUP` in the sample are **`u02`, `u03`, `u04`, `u01`, `u06`**. Note that `u01` first had a `VIEW` on 10/01 and `SIGNUP` on 10/06: `u01` is **not a new actor on 10/06** under “ever seen”, yet **is a first-time `SIGNUP` actor on 10/06** under the `SIGNUP` KPI.

### 12.1. Can One Person SIGNUP Multiple Times?

If the event log has duplicate `SIGNUP` records from retries or reactivated accounts, `MIN(first_signup_day)` still retains only the first `SIGNUP` date **per `actor_id`**. However, if the product defines registration by another key (such as `account_id` or `registration_id`), align the counting key accordingly. One person with two accounts is not necessarily two distinct people.

### 12.2. “First Purchase” per Customer

Similarly, if `PURCHASE` events mark **valid transactions**, filter `event_type = 'PURCHASE'` before finding the first-purchase date. In real order systems, payment status, cancellations, and refunds may mean a `PURCHASE` event alone isn't sufficient for revenue recognition. Your SQL must reflect real business rules, not just event names.

## 13. Grouping by Channel: Two Different Definitions

A frequently debated metric is “cumulative unique users by channel”. There are at least **two interpretations**:

**A. Entities ever seen in each channel:** if `u01` uses `WEB`, `STORE`, and `APP`, they are counted **once in each channel** where they were ever active.

**B. Entities attributed to their first channel:** each actor is assigned **one initial acquisition channel**, so they are counted **once in a single channel**.

Both metrics can be useful, yet **never give them the same name or sum Definition A groups as if they were mutually exclusive**.

### 13.1. Definition A — First Seen Within Each Channel

To count “ever seen in this channel”:

```sql
WITH first_seen_per_channel AS (
    SELECT
        channel,
        actor_id,
        MIN(
            (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        ) AS first_day_in_channel
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
    GROUP BY channel, actor_id
),
daily_new AS (
    SELECT
        channel,
        first_day_in_channel,
        COUNT(*) AS new_to_channel
    FROM first_seen_per_channel
    GROUP BY channel, first_day_in_channel
)
SELECT
    channel,
    first_day_in_channel,
    new_to_channel,
    SUM(new_to_channel) OVER (
        PARTITION BY channel
        ORDER BY first_day_in_channel
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_unique_in_channel
FROM daily_new
ORDER BY channel, first_day_in_channel;
```

At period end, distinct counts **within each channel**:

| Channel | Actors Seen in Channel | Period-End Distinct |
| --- | --- | ---: |
| WEB | u01, u02, u03, u07, u08 | 5 |
| APP | u01, u02, u04, u06, u07 | 5 |
| STORE | u01, u04, u05, u06 | 4 |

The sum `5+5+4 = 14` **does not equal** the system-wide distinct count of 8, because some actors appear in multiple channels. This illustrates why **distinct counts are not additive across overlapping groups**.

### 13.2. Definition B — Attributing Each Actor to One First Channel

To attribute each actor to the **channel of their earliest event across all history**, select the single first row using `ROW_NUMBER`:

```sql
WITH first_event_ranked AS (
    SELECT
        actor_id,
        channel,
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
            AS first_day,
        ROW_NUMBER() OVER (
            PARTITION BY actor_id
            ORDER BY occurred_at, event_id
        ) AS rn
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
),
first_attribution AS (
    SELECT actor_id, channel, first_day
    FROM first_event_ranked
    WHERE rn = 1
)
SELECT
    channel AS acquisition_channel,
    COUNT(*) AS actors_first_seen_here
FROM first_attribution
GROUP BY channel
ORDER BY channel;
```

Result:

| acquisition_channel | actors_first_seen_here |
| --- | ---: |
| APP | 2 |
| STORE | 1 |
| WEB | 5 |

Sum = **8**, matching system-wide distincts because every actor is assigned to **exactly one initial channel**. `u01`'s first channel is `WEB`, even though they later used `STORE` and `APP`.

**Business caveat:** “channel of first logged event” is not always “marketing acquisition channel”. True **first-touch attribution** requires explicit marketing-source rules; this example illustrates partitioning by earliest observed event.

### 13.3. Why Is `ORDER BY event_id` Needed When Timestamps Tie?

Two events for the same actor can share `occurred_at`. If you only write:

```sql
ROW_NUMBER() OVER (PARTITION BY actor_id ORDER BY occurred_at)
```

the DBMS has no deterministic rule for which tied event comes first. `event_id` provides a **unique tie-breaker in our sample table**. In multi-source systems, use a global tie-breaker or stable priority rule so initial channel attribution doesn't flip across runs.

## 14. Monthly Accumulation vs. Monthly Reset

There are two different KPIs:

1. **All-time cumulative unique, displayed monthly:** actors ever seen from the start of history through the end of each month. Use global **`first_day`**, group by first month, and take running `SUM` across months.
2. **Cumulative unique resetting each month:** within each month, from the 1st through the current day, how many actors were **active at least once in that month**. Someone returning next month counts again next month; find first-seen **per `(month, actor_id)` pair**.

Simply adding `PARTITION BY month` to the running `SUM` of **all-time new users** yields “actors appearing for the first time in history since the start of the month”, **not** “distinct actors active so far this month”. Those are very different concepts.

### 14.1. Cumulative Distinct Within Each Month

PostgreSQL example:

```sql
WITH normalized AS (
    SELECT
        actor_id,
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
            AS event_day
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
),
first_in_month AS (
    SELECT
        DATE_TRUNC('month', event_day)::DATE AS month_start,
        actor_id,
        MIN(event_day) AS first_day_in_month
    FROM normalized
    GROUP BY DATE_TRUNC('month', event_day)::DATE, actor_id
),
new_to_month_by_day AS (
    SELECT
        month_start,
        first_day_in_month,
        COUNT(*) AS first_active_in_month
    FROM first_in_month
    GROUP BY month_start, first_day_in_month
)
SELECT
    month_start,
    first_day_in_month,
    first_active_in_month,
    SUM(first_active_in_month) OVER (
        PARTITION BY month_start
        ORDER BY first_day_in_month
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS month_to_date_unique
FROM new_to_month_by_day
ORDER BY month_start, first_day_in_month;
```

Since our sample dataset contains only October 2026, results through 10/09 match ever-seen unique. Once November is added, someone active in October who returns in November is counted **once in November**, matching MTD unique semantics.

### 14.2. Monthly Totals Cannot Be Summed Across Months

If October has 8 distinct actors and November has 7, you cannot conclude the two months combined had 15 distinct actors. An actor may be active in both months. For distinct counts across both months, **deduplicate across the two-month span** or compute first-seen over the combined scope.

## 15. Rolling 7-Day Distinct Is Not Cumulative Unique

**Rolling 7-day unique** on day \(d\) is the number of actors with **at least one event from day \(d-6\) through day \(d\)**. Actors inactive during the 7-day window drop out of the set, so this metric can decrease.

Illustrative PostgreSQL query on the sample dataset:

```sql
WITH normalized AS (
    SELECT
        actor_id,
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
            AS event_day
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
),
calendar_days AS (
    SELECT d::DATE AS report_day
    FROM generate_series(
        DATE '2026-10-01',
        DATE '2026-10-12',
        INTERVAL '1 day'
    ) AS g(d)
)
SELECT
    c.report_day,
    COUNT(DISTINCT e.actor_id) AS rolling_7day_unique
FROM calendar_days AS c
LEFT JOIN normalized AS e
    ON e.event_day >= c.report_day - 6
   AND e.event_day <= c.report_day
GROUP BY c.report_day
ORDER BY c.report_day;
```

On 10/09, the window 10/03–10/09 still captures all **8 actors**, because `u01`/`u02`/`u03` all returned after 10/03. By **10/11**, the window 10/05–10/11 no longer contains activity from **`u02` and `u03`** (their latest events were on 10/04); rolling 7-day distinct drops to **6**, whereas cumulative ever-seen remains **8**.

### 15.1. Why Not Take SUM of DAU Over Seven Days?

An actor active on 10/06 and 10/08 still counts **once** in rolling 7-day distinct, yet summing seven days of DAU counts them twice. Rolling distinct is the size of the **union of daily actor sets**, not the sum of individual set sizes.

### 15.2. Why Doesn't `ROWS 6 PRECEDING` Mean Seven Days?

If the window runs on **event rows**, `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` spans at most seven **events**, possibly all on the same day from the same actor. If run on `daily_unique`, seven-day `ROWS` merely sums daily distincts, still **double-counting multi-day users**.

For exact rolling distinct counts, inspect **all IDs across the full date window** and deduplicate, or use specialized data structures capable of merging ID sets/bitmaps across windows.

### 15.3. Cost of Range JOINs

`calendar LEFT JOIN events ... BETWEEN` matches **each event against up to seven reporting days**, creating a large intermediate set. At massive scale, consider time partitioning, indexes, summary tables, bitmap structures, or dedicated analytical engines. **Never optimize by replacing rolling distinct with `SUM(DAU)`**, as that completely changes the KPI.

## 16. Alternative: Flagging the First Event with ROW_NUMBER

Instead of `GROUP BY actor_id` with `MIN(date)`, you can write:

```sql
WITH ranked_events AS (
    SELECT
        event_id,
        actor_id,
        occurred_at,
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
            AS event_day,
        ROW_NUMBER() OVER (
            PARTITION BY actor_id
            ORDER BY occurred_at, event_id
        ) AS first_event_position
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
),
first_events AS (
    SELECT
        actor_id,
        event_day AS first_day
    FROM ranked_events
    WHERE first_event_position = 1
),
new_by_day AS (
    SELECT first_day, COUNT(*) AS new_users
    FROM first_events
    GROUP BY first_day
)
SELECT
    first_day,
    new_users,
    SUM(new_users) OVER (
        ORDER BY first_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_unique
FROM new_by_day
ORDER BY first_day;
```

The output matches `MIN(event_day)` when data and ordering are consistent. This approach is helpful when you need **attributes from the first event**, such as `channel`, `event_type`, `campaign`, or `version`.

### 16.1. Do Not Put `NULL` `actor_id` into a Partition and Count a “NULL Person”

If you omit `WHERE actor_id IS NOT NULL`, all `NULL` `actor_id` events land in a single `NULL` partition. `ROW_NUMBER() = 1` keeps **one `NULL` row**, and if you `COUNT(*)` over `first_events`, that row gets counted as **a bogus new entity**. Always exclude `NULL`s **before `ROW_NUMBER`** for known-actor distinct KPIs, or handle them under a separate anonymous-identity policy.

### 16.2. `MIN` Is Usually Simpler When Only the Date Is Needed

Choose `MIN`/`GROUP BY` when you only need the **first date** and one row per ID. Choose `ROW_NUMBER` when you need the **exact first record** along with its attributes. The two approaches may yield different sort/hash plans, memory usage, and performance; benchmark on real data rather than assuming one is always faster.

## 17. An Event Row Can Multiply Before Counting

An events table might be joined to `event_tags`, where each event has multiple tags. If:

```sql
SELECT e.actor_id, e.occurred_at
FROM events AS e
JOIN event_tags AS t
    ON t.event_id = e.event_id;
```

an event with three tags produces **three rows**. With `MIN(event_day) GROUP BY actor_id`, the first date might survive if the join only duplicates without adding/dropping events, yet running `COUNT(*)` per day afterward multiplies event counts. Joins can **also drop events** if an `INNER JOIN` hits a child table with no matching row, pushing first-seen dates later.

**Never treat `GROUP BY actor_id` as an automatic cure for bad JOINs.** Before computing metrics, lock down which events qualify and whether any join drops or multiplies rows.

### 17.1. When Only Checking Tag Existence, Use EXISTS

Suppose you want actors who ever had a qualified-tag event:

```sql
-- Conceptual example over hypothetical business tables.
SELECT e.actor_id, e.occurred_at
FROM events AS e
WHERE e.actor_id IS NOT NULL
  AND EXISTS (
      SELECT 1
      FROM event_tags AS t
      WHERE t.event_id = e.event_id
        AND t.tag_name = 'QUALIFIED'
  );
```

`EXISTS` avoids multiplying rows per tag. Once eligible events are isolated, compute first-seen. Note that having multiple distinct events for one actor is **valid repeated activity** and does not need pre-deduplication when taking `MIN` date.

### 17.2. When Identifiers Are Unique Only Within a Tenant

If two organizations both have `actor_id = 'u01'` representing **two different people**, use the composite key `(tenant_id, actor_id)`:

```sql
SELECT
    tenant_id,
    actor_id,
    MIN(event_day) AS first_day
FROM normalized_events
GROUP BY tenant_id, actor_id;
```

In a cross-tenant query where `actor_id` is only tenant-scoped, grouping by `actor_id` alone **merges distinct individuals across tenants**. Conversely, if the business uses a global ID spanning tenants by explicit policy, the counting key must match that rule. Never drop `tenant_id` without a global-uniqueness guarantee.

## 18. Dialects: Porting the First-Seen and Window Pattern

The **first-seen → count new → running SUM** structure works across most modern DBMSs. Differences mainly lie in timestamp-to-date conversion, calendar generation, type names, and date functions.

### 18.1. PostgreSQL

Core building blocks:

```sql
MIN((occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE)
```

```sql
generate_series(
    DATE '2026-10-01',
    DATE '2026-10-09',
    INTERVAL '1 day'
)
```

```sql
SUM(new_users) OVER (
    ORDER BY report_day
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

PostgreSQL does not support `DISTINCT` directly inside window aggregates, making first-seen both semantically explicit and practical for daily grouping.

### 18.2. SQL Server

If event timestamps in SQL Server are already **normalized to a business date** `event_day` of type `date`, the core T-SQL is:

```sql
WITH first_seen AS (
    SELECT
        actor_id,
        MIN(event_day) AS first_day
    FROM dbo.events
    WHERE actor_id IS NOT NULL
    GROUP BY actor_id
),
new_by_day AS (
    SELECT
        first_day,
        COUNT_BIG(*) AS new_users
    FROM first_seen
    GROUP BY first_day
)
SELECT
    first_day,
    new_users,
    SUM(new_users) OVER (
        ORDER BY first_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_unique
FROM new_by_day
ORDER BY first_day;
```

`dbo.events` is a hypothetical example table, not the PostgreSQL temp table from Section 3. `COUNT_BIG` returns a wide integer. If `event_day` does not exist yet, convert `datetimeoffset`/UTC to your business time zone using SQL Server's `AT TIME ZONE` per version support. **Never assume `CAST(occurred_at AS date)` gives the right local date when sources store UTC.**

In SQL Server, `COUNT(DISTINCT ...) OVER (ORDER BY ...)` is not available as a direct window distinct solution. First-seen CTE + running `SUM` is clearer and more portable.

### 18.3. MySQL 8.0+

Assuming a consistently populated `DATE` column `event_day` in MySQL:

```sql
WITH first_seen AS (
    SELECT
        actor_id,
        MIN(event_day) AS first_day
    FROM events
    WHERE actor_id IS NOT NULL
    GROUP BY actor_id
),
new_by_day AS (
    SELECT
        first_day,
        COUNT(*) AS new_users
    FROM first_seen
    GROUP BY first_day
)
SELECT
    first_day,
    new_users,
    SUM(new_users) OVER (
        ORDER BY first_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_unique
FROM new_by_day
ORDER BY first_day;
```

MySQL 8.0+ supports CTEs and window functions; older versions differ markedly. Converting UTC timestamps to local dates may require `CONVERT_TZ` and properly loaded time zone tables. The query above intentionally uses a pre-normalized date column so time zone nuances aren't hidden.

### 18.4. BigQuery (GoogleSQL)

In BigQuery, `DATE(timestamp_expression, 'Asia/Ho_Chi_Minh')` extracts the date in the target time zone when input is `TIMESTAMP`:

```sql
WITH first_seen AS (
    SELECT
        actor_id,
        MIN(DATE(occurred_at, 'Asia/Ho_Chi_Minh')) AS first_day
    FROM `project.dataset.events`
    WHERE actor_id IS NOT NULL
    GROUP BY actor_id
),
new_by_day AS (
    SELECT
        first_day,
        COUNT(*) AS new_users
    FROM first_seen
    GROUP BY first_day
)
SELECT
    first_day,
    new_users,
    SUM(new_users) OVER (
        ORDER BY first_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_unique
FROM new_by_day
ORDER BY first_day;
```

Replace the table path with your actual project/dataset/table. To include days with zero new actors, BigQuery can use:

```sql
SELECT report_day
FROM UNNEST(
    GENERATE_DATE_ARRAY(DATE '2026-10-01', DATE '2026-10-09')
) AS report_day;
```

Join this spine to `new_by_day` with `COALESCE` just as in the PostgreSQL example.

### 18.5. Oracle, SQLite, and Other Engines

In Oracle and SQLite, the core logic—`GROUP BY actor_id`, `MIN(event_day)`, grouping by `first_day`, and `SUM(new_users) OVER (ORDER BY day ROWS ...)`—still applies. However:

- Oracle has its own `DATE`/`TIMESTAMP` types and time zone rules; date spines can use a calendar table or Oracle row-generation idioms.
- SQLite handles dates dynamically; normalize date representations and identifiers first rather than blindly copying PostgreSQL date casts.
- CTE, window, and frame support vary by exact engine version.

Do not call a function “standard SQL” merely because multiple engines share a similar function name; **separating `event_day` normalization** from cumulative distinct logic makes porting far easier.

## 19. Large Scale and Optimization

With billions of events, running `GROUP BY actor_id` across full history every time a dashboard loads can be costly. The sample query expresses the **exact semantics**, while production execution should match data volume, refresh cadence, and DBMS capabilities.

### 19.1. Pre-Normalized First-Seen Table

You can maintain a table:

```text
actor_first_seen(
    tenant_id,
    actor_id,
    first_seen_at,
    first_day,
    first_channel,
    updated_at
)
```

With one row per **business identifier key**, this table lets you:

- Avoid scanning all historical events to compute `MIN` on every report run.
- Count new actors per day directly from `first_day`.
- Capture attributes of the first event under agreed rules.
- Serve cumulative reports across arbitrary display windows.

Ensure updates handle late-arriving events, identity merges/splits, and filter changes. **A `first_seen` table is derived data** and will drift if pipelines only `INSERT` without handling historical revisions.

### 19.2. Indexes and Partitioning

In PostgreSQL, an index can support lookups by actor and time:

```sql
CREATE INDEX idx_demo_unique_events_actor_time
ON demo_unique_events (actor_id, occurred_at);
```

Or if queries primarily filter by time:

```sql
CREATE INDEX idx_demo_unique_events_time_actor
ON demo_unique_events (occurred_at, actor_id);
```

These two indexes serve different access patterns; do not blindly create both in production. Indexes increase write cost and storage, and an all-history first-seen scan may still read most of the table. At large scale, time partitioning, clustering, data distribution, and summary tables often matter more than a single index.

### 19.3. Inspecting Plans with EXPLAIN

```sql
EXPLAIN
SELECT
    actor_id,
    MIN(occurred_at) AS first_seen_at
FROM demo_unique_events
WHERE actor_id IS NOT NULL
GROUP BY actor_id;
```

In PostgreSQL, plans may use scan, aggregate/hash aggregate, sort, or other operators. In an appropriate test environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    actor_id,
    MIN(occurred_at) AS first_seen_at
FROM demo_unique_events
WHERE actor_id IS NOT NULL
GROUP BY actor_id;
```

`EXPLAIN (ANALYZE, BUFFERS)` **actually executes the `SELECT` query** to report row counts, timings, and buffer stats. The 16-row demo dataset is for learning; never extrapolate hundred-million-row performance from it.

### 19.4. Exact Distinct vs. Approximate Distinct

Some analytical engines offer **approximate distinct** sketches such as HyperLogLog to cut memory and compute at massive scale. However:

- Results are **approximate**, with bounded error—not exact `COUNT DISTINCT`.
- Not every sketch supports direct **unions or subtractions** for rolling windows.
- Distinguish **unioning ID sketches** from summing **daily cardinality estimates**; summing daily estimates still double-counts repeat users.
- For legal, billing, or reconciliation metrics requiring exact figures, approximate distinct may be unacceptable.

When using sketches or bitmaps for cumulative metrics, ensure you **merge set representations** per the structure's rules rather than summing daily cardinalities.

## 20. Late-Arriving Data and Revising First-Seen Dates

An event for actor `u09` occurred on **10/01** yet reached the database on **10/10**, after the 10/01–10/09 report had already run. If `u09` had no earlier events, prior cumulative curves undercounted by one actor from 10/01 onward.

A subtler case:

```text
System ingestion dates:
  10/08: saw user u10, event_time = 10/08
  10/11: received late event for u10, event_time = 10/02
```

In a `first_seen` table keyed by **`event_time`**, `u10`'s first day must **move from 10/08 back to 10/02**. Updating `new_users`:

- **Decrement 1** on 10/08.
- **Increment 1** on 10/02.
- Recompute affected cumulative milestones per pipeline policy.

The period-end distinct total may stay unchanged, yet **the daily curve shifts**. A pipeline that only increments cumulative totals for newly ingested actors without correcting backdated first-seen dates corrupts historical curves.

### 20.1. Data Policies Governed by Watermarks

Streaming systems can accept late arrivals within a **grace period** or use a **watermark** to mark finalized days. If events still arrive past closure, choose a policy:

1. Allow backfills and restate historical metrics.
2. Freeze published historical reports and track restatement deltas separately.
3. Reject or route overly late events to an exception stream.

Any of these can work depending on business needs; what matters is that dashboards **state clearly when figures stabilize** and support reconciliation.

### 20.2. Changing Identifier Rules

When two accounts merge into one person, distinct counts by `account_id` differ from distinct counts by **merged `person_id`**. If IDs are retroactively linked, cumulative counts can drop relative to an earlier report. That drop is not necessarily a SQL bug—it reflects a change in the **counted entity definition**.

Version your identity-resolution rules or maintain mapping history when the business requires reproducible historical restatements.

## 21. Consistency Under Concurrent Updates

A dashboard might issue multiple queries: one fetching period-wide `COUNT(DISTINCT actor_id)` and another computing the cumulative curve from events. If new rows are written **between the two reads**, the numbers can disagree purely from reading different snapshots.

When strict reconciliation is required:

- Compute related metrics in **a single query** where practical.
- Or use a consistent snapshot/transaction isolation level so all reads see the same state.
- Display the batch timestamp or data version feeding the dashboard.
- In distributed warehouses, account for table freshness and publication timing across derived tables.

If cumulative metrics are precomputed in batches, never compare them directly against a fresher raw events table without checking **data freshness**.

## 22. Technical Checks and Metric Invariants

Useful **semantic invariants** when building pipelines:

1. Daily `new_users` is non-negative.
2. Each eligible actor has **exactly one** `first_day`.
3. Sum of `new_users` over all history equals `COUNT(DISTINCT actor_id)` over the source under identical identifier rules.
4. Cumulative curve is non-decreasing on a fixed snapshot with fixed scope and rules.
5. Days with zero new actors leave cumulative unchanged.
6. Period-end cumulative equals direct distinct count through that day.
7. When grouping by overlapping channels, **never sum channel distincts to infer system-wide distincts**.
8. When reporting starts mid-history, either include a pre-period baseline or explicitly redefine the metric as windowed distinct.

A SQL check reconciling `first_seen` actor count against raw source distincts:

```sql
WITH first_seen AS (
    SELECT actor_id, MIN(occurred_at) AS first_at
    FROM demo_unique_events
    WHERE actor_id IS NOT NULL
    GROUP BY actor_id
)
SELECT
    (SELECT COUNT(*) FROM first_seen) AS actors_in_first_seen,
    (
        SELECT COUNT(DISTINCT actor_id)
        FROM demo_unique_events
    ) AS actors_in_source;
-- 8 and 8.
```

Both counts must match on the same source and filters. This validates **counting-logic consistency** in SQL practice; content review and end-to-end testing remain separate steps in production publishing.

## 23. Common Mistakes

| Misconception or Pattern | Problem | Fix |
| --- | --- | --- |
| `SUM(daily_distinct)` equals cumulative distinct | Returning actors get counted multiple times | First-seen per actor, then count new per day |
| Daily `COUNT(DISTINCT actor_id)` shows “new users” | Counts previously active users too | Take `MIN` date across full eligible history |
| `COUNT(DISTINCT ...) OVER(ORDER BY ...)` works everywhere | PostgreSQL does not implement direct window `DISTINCT` | First-seen + window `SUM` |
| Filtering to display month before `MIN` first-seen | Returning prior users appear as “new” | Compute `first_seen` over full history, or redefine KPI |
| Empty calendar days mean errors | Zero new users on a day is valid | Calendar spine + `LEFT JOIN` + `COALESCE 0` |
| `COUNT(DISTINCT actor_id)` counts `NULL` as one person | `COUNT DISTINCT` ignores `NULL` | Define explicit anonymous-ID policy |
| Empty-string `actor_id` is ignored like `NULL` | Many DBMSs treat `''` as distinct from `NULL` | Normalize per policy |
| `occurred_at::DATE` is always the business date | On `timestamptz`, depends on session timezone | Specify business timezone explicitly |
| Finding first day using ingestion time | Late arrivals shift `event_time` first day | Distinguish `occurred_at` and `ingested_at` |
| Global `GROUP BY actor_id` when IDs are tenant-scoped | Merges distinct users from different tenants | Group by `(tenant_id, actor_id)` |
| Summing channel distincts for system total | Multi-channel users are double-counted | Compute global distinct or single-touch attribution |
| `GROUP BY month` then `SUM` daily distincts | Multi-day users get double-counted | First-seen within month per `(month, actor)` |
| Rolling 7-day distinct equals cumulative ever-seen | Rolling can decrease; cumulative normally cannot | Define window sets differently |
| `ROWS 6 PRECEDING` always means seven calendar days | `ROWS` counts rows, not calendar days | Calendar spine + `ROWS`, or date-range join |
| Joining tags then `COUNT(*)` equals event count | 1:N join multiplies rows | Count distinct event keys or use `EXISTS` |
| `ROW_NUMBER` on `NULL` actors then `COUNT(*)` | Counts a phantom “`NULL` actor” | Filter `NULL`s before partitioning |
| A `first_seen` table only ever needs `INSERT` | Late data moves first day backward | Support `UPSERT`/backfill and recomputation |
| Approximate distinct is an exact count | Sketches carry error and specific merge rules | Match exact vs. approx to KPI requirements |
| Cumulative never changes even if data mutates | ID merges, deletes, or rule changes alter history | Track snapshots and data policies |

## 24. Practice Exercises

The exercises below use `demo_unique_events` from Section 3. Predict the **actor sets** and counts before running each query to distinguish activity events, period distincts, and first-seen distincts.

### Exercise 1 — Daily Distinct

Count distinct actors per day in `Asia/Ho_Chi_Minh` using `COUNT(DISTINCT actor_id)`. Use a calendar from 10/01 to 10/09 to include both zero-event days. Expected series: **2, 2, 0, 3, 0, 2, 1, 3, 1**.

### Exercise 2 — Why Is Summing DAU Wrong?

Take Exercise 1's output and run a window `SUM`. What is the value on 10/09? Why is it **14** instead of **8 users**? Pick one multi-day actor and list every day they were re-counted.

### Exercise 3 — First-Seen Date

Write `GROUP BY actor_id` with `MIN(event_day)` to get one row per actor. What are the first dates for `u01`, `u03`, and `u06`? Why must `NULL` be excluded?

### Exercise 4 — New Actors per Day

From `first_seen`, group by `first_day` and `COUNT(*)`. On 10/04, three actors were active (`u02`, `u03`, `u04`), yet how many were new? Explain why only **1** actor was new that day.

### Exercise 5 — Full Cumulative Unique

Write a query `WITH first_seen, new_by_day, calendar_days, daily_series` followed by window `SUM`. Verify the sequence **2, 3, 3, 4, 4, 5, 6, 7, 8**. Reconcile the final value against `COUNT(DISTINCT actor_id)` over the whole table.

### Exercise 6 — Time Zones Change the Result

Event 1 occurred at **00:30 on 10/01 in Vietnam**. Which UTC date is that? If dates were extracted in UTC instead of Vietnam time, how would `u01`'s first-seen date change? How would that affect cumulative totals at the 09/30–10/01 boundary?

### Exercise 7 — SIGNUP Differs from First Appearance

Count only actors with at least one `event_type = 'SIGNUP'`. Find each actor's first `SIGNUP` day and cumulative signup actors. Verify increases occur on 10/01, 10/04, 10/06, 10/08 ending at **5**. Why is `u01` new on 10/06 for the `SIGNUP` KPI yet not new on 10/06 for the ever-seen KPI?

### Exercise 8 — Cumulative by Channel

`GROUP BY (channel, actor_id)` to find each actor's first date in each channel, count new actors per channel, and run window `SUM` `PARTITION BY channel`. What are the period-end distinct counts for `WEB`, `APP`, and `STORE`? Why does **5 + 5 + 4 ≠ 8**?

### Exercise 9 — First-Channel Attribution

Use `ROW_NUMBER` per actor to select the earliest event by `(occurred_at, event_id)`. Group actors by that event's channel. Verify `APP` **2**, `STORE` **1**, `WEB` **5**. Why does the sum across channels equal system-wide distinct here?

### Exercise 10 — Display Window Starting Mid-History

Suppose we add an event for `u09` on **09/29**, and `u09` returns on 10/02. If an “all-time unique” dashboard displays only 10/01–10/09, may we filter out 09/29 before `MIN` first-seen? Design the proper baseline and `new_user` series.

### Exercise 11 — Rolling 7-Day

Compute distinct actors within `[report_day - 6, report_day]`. Extending the report through 10/11, why does rolling 7-day unique drop to **6** while all-time cumulative stays **8**?

### Exercise 12 — First Event via ROW_NUMBER

Rewrite `first_seen` using `ROW_NUMBER() OVER (PARTITION BY actor_id ORDER BY occurred_at, event_id)` and `WHERE rn = 1`. Compare with `MIN(date)`. When is `ROW_NUMBER` more useful for fetching `channel` too?

### Exercise 13 — NULL and Blank Identifiers

Add an event with `actor_id` `''` or `'  '`. In PostgreSQL, how does `COUNT DISTINCT` treat those values? If policy considers empty/blank strings unidentified, where in the pipeline should `NULLIF(BTRIM(actor_id),'')` run for consistency?

### Exercise 14 — MTD Unique

Add an event for `u01` in November. Explain why `u01` is **not all-time new** in November yet **is a distinct active actor in November**. Write `GROUP BY (month_start, actor_id)` taking `first_day_in_month`, then window `SUM` `PARTITION BY` month.

### Exercise 15 — Multi-Tenant

Two tenants both have `actor_id = 'u01'` representing two distinct customers. For system-wide distinct reporting, what key is required? Write the `first_seen` CTE grouping by `(tenant_id, actor_id)`, then count new entities per day. Should you use system-wide `COUNT(DISTINCT actor_id)` when IDs are not unique across tenants?

### Exercise 16 — Late-Arriving Event

Initially an event for `u10` arrives on 10/08, then a late event arrives with date 10/02. How does `u10`'s `first_seen` change? Which two days' `new_users` counts must be adjusted, and which cumulative milestones change? Why is merely appending a “new user” to 10/02 without decrementing 10/08 wrong?

### Exercise 17 — Exact vs. Approximate

With billions of events, running `COUNT DISTINCT` directly every day is expensive. Propose an `actor_first_seen` table with a unique key and how to build `daily_new`. When is approximate distinct acceptable? Why must you never `SUM` daily distinct estimates to derive a full-period distinct count?

### Exercise 18 — Reconciliation Report

Write a period-end query comparing:

1. `COUNT(DISTINCT actor_id)` from the raw table;
2. `COUNT(*)` over the `first_seen` CTE;
3. Sum of daily `new_users`;
4. Cumulative value on the final day.

Under identical scope and policies, all four must equal **8** on the sample dataset. If they disagree, list the troubleshooting order: time zone, filters, `NULL` IDs, pre-period history, `JOIN`s, and data freshness.

## 25. Standard Query Mental Map

```text
             RAW EVENTS
      (multiple events / actor)
                  |
                  v
    Normalize actor_id, event_day
     per timezone & filter policy
                  |
                  v
        GROUP BY actor_id
        MIN(event_day) AS first_day
                  |
                  v
        FIRST-SEEN: 1 row / actor
                  |
                  v
        GROUP BY first_day
        COUNT(*) AS new_users
                  |
                  +----------------------+
                  |                      |
                  v                      v
       Calendar spine           Pre-period baseline
     all reporting days      (if all-time mid-history)
                  |                      |
                  v                      |
       LEFT JOIN new_users               |
      COALESCE empty days = 0            |
                  |                      |
                  +----------+-----------+
                             |
                             v
                   SUM(new_users) OVER (
                       ORDER BY report_day
                       ROWS BETWEEN
                         UNBOUNDED PRECEDING
                         AND CURRENT ROW
                   ) + baseline
                             |
                             v
                  CUMULATIVE UNIQUE USERS
```

## 26. Conclusion

**Counting cumulative distinct entities over time** is not a simple sum of daily `COUNT(DISTINCT ...)` values. Each day can contain actors seen on earlier days, so summing daily distinct counts **double-counts**. The clean SQL pattern is **finding each ID's first-seen date**, counting newly observed IDs per day, and **accumulating those new IDs** with a window `SUM`.

For trustworthy numbers, explicitly define the **entity being counted, identifier key, eligible events, accumulation start point, and reporting time zone**. Use a calendar spine to show days with zero new actors; use a baseline when displaying a slice of all-time history; and keep ever-seen, MTD unique, DAU, and rolling 7-day distinct separate. When breaking down by channel or tenant, never sum distincts across overlapping groups as if they were system-wide distincts.

At large scale, maintain a `first_seen` table and update daily new counts, while handling **late-arriving data, identity updates, and data snapshots**. Cumulative queries are only accurate when the input ID set and first-seen dates are right—at which point every entity contributes **exactly once**, and the curve faithfully reflects the distinct entities ever seen by the system up to each point in time.
