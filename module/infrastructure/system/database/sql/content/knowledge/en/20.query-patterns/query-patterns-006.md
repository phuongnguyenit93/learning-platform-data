# Sessionizing Events by Time Intervals

In web systems, mobile apps, IoT, or business logs, every interaction is typically recorded as **an event**: opening a page, clicking a button, viewing a product, submitting a request, checking out, changing device state, and so on. However, reporting often needs a larger unit than an event: an **activity session**. A session is a sequence of events considered part of the same burst of activity according to a defined **time rule** and **actor**.

For example, if someone opens an app at 09:00, taps a button at 09:08, views a product at 09:38, and returns at 10:09, we can apply the rule **“start a new session when the gap between two consecutive events exceeds 30 minutes”**. Then:

- From 09:00 to 09:08: 8 minutes apart, **same session**.
- From 09:08 to 09:38: **exactly 30 minutes** apart, still **same session** under the **exceeds 30 minutes** rule.
- From 09:38 to 10:09: 31 minutes apart, **starts a new session**.

To solve this in SQL, we typically use the **gaps and islands** pattern: sort events chronologically, fetch the previous event with **LAG**, flag session starts with **CASE**, and compute a running sum of those start flags with **SUM(...) OVER** to assign session numbers.

This lesson belongs to the **Query Patterns** chapter of the **Database SQL** module. Main hands-on work uses **PostgreSQL 15+** with self-contained temporary data; later sections contrast important differences across **MySQL 8.0, SQL Server, SQLite, and Oracle Database**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Clearly define the **actor key**, **inactivity threshold**, **new-session condition**, and boundary behavior.
2. Use **LAG(event_at)** per user/device group to obtain the previous event's timestamp.
3. Write a **CASE** expression determining whether an event starts a new session.
4. Assign **session_no** via running sum with **SUM(...) OVER (PARTITION BY ... ORDER BY ... ROWS ...)**.
5. Aggregate start/end timestamps, event counts, observed duration, and the share of sessions containing a target action.
6. Handle edge cases: **tied timestamps, late-arriving events, midnight crossings, NULLs, and out-of-order IDs**.
7. Distinguish **inactivity-gap sessionization** from fixed windows anchored to session start.
8. Avoid non-deterministic sessionization caused by missing tie-breakers, wrong partitioning, or filtering source rows at the wrong stage.
9. Understand sort costs, indexes, and syntax adjustments when porting across DBMSs.

## 2. Before Writing SQL: What Is a Session?

No single session definition fits every application. For our practice lab, we choose an **inactivity timeout rule**:

> Within each **(user_id, device_id)** pair, order all events by **event_at**, then by **event_id** to break ties. The first event opens session 1. Each subsequent event opens a new session **only if** the elapsed time since the immediately preceding event is **greater than 30 minutes**. If the gap equals 30 minutes, the event remains in the current session.

Every decision in this definition matters:

| Component | Example Rule | What Changes If You Alter the Rule? |
| --- | --- | --- |
| Active actor | Pair **user_id, device_id** | Partitioning by `user_id` alone merges sessions across devices |
| Timestamp | **event_at** (event time) | Using log ingestion time alters ordering and gaps |
| Threshold | **30 minutes** | 15 or 60 minutes splits sessions differently |
| Comparison operator | **gap > 30 minutes** | Using **>=** starts a new session right at 30 minutes |
| Tied timestamps | Tie-break by **event_id** | Without deterministic ordering, row numbering is non-reproducible |
| Initial event | Flagged **1** | Starting from 0 vs. 1 shifts `session_no` |
| Output | Every event gets `session_no`; can aggregate further | Counting sessions alone differs from retaining event-to-session mapping |

A session derived via this grouping is a **derived result** from data and rules. It does not necessarily match server login sessions, session cookies, JWTs, or an application-issued `session_id`. If the product has an official login session identifier, decide whether to rely on that instead of inferring sessions from time gaps.

### 2.1. Consecutive Gap Is Not a Total-Duration Cap

Consider three events:

~~~text
09:00 ─── 25 min ─── 09:25 ─── 25 min ─── 09:50
~~~

All three belong to the **same session** under a 30-minute inactivity rule, even though the last event is **50 minutes** after the first. Reason: no gap between **two adjacent events** exceeded the threshold.

Conversely, if the business wants “a session cannot exceed 30 minutes from its start”, that is a **fixed-duration window** and cannot be expressed with the same simple `LAG` condition. You would need logic anchored to **session_start** or separate fixed-window handling.

## 3. Practice Dataset Designed to Exercise Edge Cases

We create a PostgreSQL temporary table with **23 events** across four users on different devices.

~~~sql
CREATE TEMP TABLE session_demo_events (
    event_id    INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL,
    device_id   TEXT NOT NULL,
    event_at    TIMESTAMPTZ NOT NULL,
    event_type  TEXT NOT NULL
);

INSERT INTO session_demo_events
    (event_id, user_id, device_id, event_at, event_type)
VALUES
    -- User 101, mobile device: exact 30-minute and 31-minute gaps.
    ( 1, 101, 'mobile', '2026-07-01 09:00:00+00', 'view'),
    ( 2, 101, 'mobile', '2026-07-01 09:08:00+00', 'click'),
    ( 3, 101, 'mobile', '2026-07-01 09:38:00+00', 'view'),
    ( 4, 101, 'mobile', '2026-07-01 09:38:00+00', 'click'),
    ( 5, 101, 'mobile', '2026-07-01 10:09:00+00', 'view'),
    ( 6, 101, 'mobile', '2026-07-01 10:19:00+00', 'purchase'),
    ( 7, 101, 'mobile', '2026-07-01 12:00:00+00', 'view'),
    ( 8, 101, 'mobile', '2026-07-01 12:01:00+00', 'logout'),

    -- Same user 101 on web: an independent session stream.
    ( 9, 101, 'web',    '2026-07-01 09:05:00+00', 'view'),
    (10, 101, 'web',    '2026-07-01 09:50:00+00', 'view'),

    -- User 202: exact 30-minute boundary at two spots.
    (11, 202, 'mobile', '2026-07-01 10:00:00+00', 'view'),
    (12, 202, 'mobile', '2026-07-01 10:30:00+00', 'scroll'),
    (13, 202, 'mobile', '2026-07-01 11:01:00+00', 'view'),
    (14, 202, 'mobile', '2026-07-01 11:31:00+00', 'click'),
    (15, 202, 'mobile', '2026-07-01 13:00:00+00', 'view'),

    -- User 303: event_id does not reflect chronological order.
    (16, 303, 'web',    '2026-07-01 20:05:00+00', 'click'),
    (17, 303, 'web',    '2026-07-01 20:00:00+00', 'view'),
    (18, 303, 'web',    '2026-07-01 20:42:00+00', 'view'),
    (19, 303, 'web',    '2026-07-01 20:42:00+00', 'click'),
    (20, 303, 'web',    '2026-07-01 21:12:00+00', 'purchase'),

    -- User 404: a session crossing UTC midnight.
    (21, 404, 'mobile', '2026-07-01 23:55:00+00', 'view'),
    (22, 404, 'mobile', '2026-07-02 00:10:00+00', 'click'),
    (23, 404, 'mobile', '2026-07-02 00:41:00+00', 'view');
~~~

Inspecting the data:

~~~sql
SELECT event_id, user_id, device_id, event_at, event_type
FROM session_demo_events
ORDER BY user_id, device_id, event_at, event_id;
~~~

**event_at** is stored as **TIMESTAMPTZ** with offset **+00** (UTC). PostgreSQL may **display** `TIMESTAMPTZ` in your connection's session time zone; all times mentioned in this lesson are **UTC**. Subtracting two `TIMESTAMPTZ` values compares actual instants regardless of display time zone.

Notable test cases:

- Events **3 and 4** of user 101/mobile share the **same timestamp**.
- Event **12** is **exactly 30 minutes** after event 11; event **13** is **31 minutes** after 12.
- User **101** uses both **mobile** and **web** simultaneously.
- User **303** has event 17 at 20:00 with a **larger `event_id`** than event 16 at 20:05; `event_id` cannot serve as chronological order.
- Events **21 and 22** are 15 minutes apart yet fall on **two different UTC dates**.

> Temporary tables exist only for the current PostgreSQL connection. If re-running in the same session, the table may already exist; open a new session or drop the lesson's temporary table before recreating it.

## 4. Step 1: Order the Event Stream Properly and Find the Preceding Event

The **LAG** window function fetches the value from the preceding row in the same partition under the specified order.

~~~sql
SELECT
    event_id,
    user_id,
    device_id,
    event_at,
    LAG(event_at) OVER (
        PARTITION BY user_id, device_id
        ORDER BY event_at, event_id
    ) AS prev_event_at
FROM session_demo_events
ORDER BY user_id, device_id, event_at, event_id;
~~~

Reading the structure:

- **PARTITION BY user_id, device_id:** evaluates each user/device stream separately.
- **ORDER BY event_at, event_id:** orders events chronologically, breaking timestamp ties.
- **LAG(event_at):** yields the timestamp of the immediately preceding event in the same stream.
- For the **first event in a stream**, `LAG` returns **NULL** since there is no prior row.

### 4.1. Results for User 101/mobile

| event_id | event_at (UTC) | prev_event_at (UTC) | Gap |
| ---: | --- | --- | --- |
| 1 | 09:00 | NULL | Stream start |
| 2 | 09:08 | 09:00 | 8 min |
| 3 | 09:38 | 09:08 | **30 min** |
| 4 | 09:38 | 09:38 | 0 min |
| 5 | 10:09 | 09:38 | **31 min** |
| 6 | 10:19 | 10:09 | 10 min |
| 7 | 12:00 | 10:19 | 101 min |
| 8 | 12:01 | 12:00 | 1 min |

Two events sharing `event_at` still have a deterministic order **by `event_id`**, so event 4 sees event 3's timestamp. In time-based sessionization, the gap between them is 0 and no new session is started.

### 4.2. Why Not ORDER BY event_id?

In user 303/web's data:

~~~text
event_id 17: 20:00
event_id 16: 20:05
event_id 18: 20:42
event_id 19: 20:42
event_id 20: 21:12
~~~

If you `ORDER BY event_id`, the first two events become **20:05 → 20:00**. Gaps go negative and the preceding event is misidentified. Log IDs or ingestion order do not necessarily match **the order in which events occurred**.

**`LAG` is only reliable when `OVER`'s ordering expresses true business time.** If a source only provides second-level timestamp precision, multiple events can share a timestamp; include a meaningful ID or sequence column to break ties.

## 5. Step 2: Compute the Gap and Flag New Sessions

In PostgreSQL, subtracting two `TIMESTAMPTZ` values yields an **INTERVAL**:

~~~sql
event_at - prev_event_at
~~~

To flag session starts:

~~~sql
CASE
    WHEN prev_event_at IS NULL THEN 1
    WHEN event_at - prev_event_at > INTERVAL '30 minutes' THEN 1
    ELSE 0
END AS new_session
~~~

By convention:

- **1**: this event starts a new session.
- **0**: this event continues the previous event's session.

Combined into a two-step query:

~~~sql
WITH ordered_events AS (
    SELECT
        e.*,
        LAG(event_at) OVER (
            PARTITION BY user_id, device_id
            ORDER BY event_at, event_id
        ) AS prev_event_at
    FROM session_demo_events AS e
),
marked_events AS (
    SELECT
        *,
        event_at - prev_event_at AS idle_gap,
        CASE
            WHEN prev_event_at IS NULL THEN 1
            WHEN event_at - prev_event_at > INTERVAL '30 minutes' THEN 1
            ELSE 0
        END AS new_session
    FROM ordered_events
)
SELECT
    event_id,
    user_id,
    device_id,
    event_at,
    prev_event_at,
    idle_gap,
    new_session
FROM marked_events
ORDER BY user_id, device_id, event_at, event_id;
~~~

### 5.1. Session Starts for User 101/mobile

| event_id | gap | new_session | Explanation |
| ---: | --- | ---: | --- |
| 1 | NULL | **1** | First event |
| 2 | 8 min | 0 | Within threshold |
| 3 | **30 min** | **0** | Equal to threshold; rule is **>** |
| 4 | 0 min | 0 | Same timestamp |
| 5 | **31 min** | **1** | Exceeds threshold |
| 6 | 10 min | 0 | Continues session |
| 7 | 101 min | **1** | Starts another session |
| 8 | 1 min | 0 | Continues session |

Here **`new_session`** is merely a 0/1 flag on each event, not yet the **session number**.

### 5.2. `>` Differs from `>=`

Changing the condition to:

~~~sql
WHEN event_at - prev_event_at >= INTERVAL '30 minutes' THEN 1
~~~

causes an event arriving **exactly 30 minutes** after the previous event to open a new session too. That changes grouping for events **3**, **12**, **14**, and **20** in the sample dataset.

Neither operator is universally “more correct”. If the spec states **“more than 30 minutes of inactivity”**, use **>**; if it states **“30 minutes or more”**, use **>=**. Wording and code must agree.

### 5.3. Writing with Time Addition

An equivalent form in PostgreSQL when `event_at` and `prev_event_at` are non-NULL:

~~~sql
event_at > prev_event_at + INTERVAL '30 minutes'
~~~

This form translates more cleanly to SQL dialects using **DATEADD** or **DATE_ADD** instead of interval-valued timestamp subtraction.

## 6. Step 3: Running Sum to Assign session_no

Once every session start has `new_session = 1`, simply take a **running sum** of those flags in chronological order. Each new `1` increments the total by 1, advancing to the next session.

~~~text
event_id:       1   2   3   4   5   6   7   8
new_session:    1   0   0   0   1   0   1   0
session_no:     1   1   1   1   2   2   3   3
~~~

In PostgreSQL:

~~~sql
SUM(new_session) OVER (
    PARTITION BY user_id, device_id
    ORDER BY event_at, event_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
) AS session_no
~~~

**SUM(new_session)** computes the cumulative sum; **PARTITION BY** resets the counter per `(user_id, device_id)` pair; **ORDER BY** preserves event sequence; **ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW** sums from the stream's first row through the **current row**.

### 6.1. Complete Query Assigning Session Numbers to Each Event

~~~sql
WITH
    ordered_events AS (
        SELECT
            e.*,
            LAG(e.event_at) OVER (
                PARTITION BY e.user_id, e.device_id
                ORDER BY e.event_at, e.event_id
            ) AS prev_event_at
        FROM session_demo_events AS e
    ),
    marked_events AS (
        SELECT
            *,
            CASE
                WHEN prev_event_at IS NULL THEN 1
                WHEN event_at - prev_event_at > INTERVAL '30 minutes'
                    THEN 1
                ELSE 0
            END AS new_session
        FROM ordered_events
    ),
    sessionized_events AS (
        SELECT
            *,
            SUM(new_session) OVER (
                PARTITION BY user_id, device_id
                ORDER BY event_at, event_id
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS session_no
        FROM marked_events
    )
SELECT
    event_id,
    user_id,
    device_id,
    event_at,
    event_type,
    new_session,
    session_no
FROM sessionized_events
ORDER BY user_id, device_id, event_at, event_id;
~~~

Every event now carries **`session_no`**. However, **`1`** repeats across different users and devices: `session_no` only has meaning **within its partition**. A session key in reports must include **`user_id, device_id, session_no`**.

### 6.2. Why Split into Multiple CTEs?

In PostgreSQL, you cannot directly **nest one window function inside another window function at the same SELECT level**, such as placing `LAG(...)` inside `SUM(...) OVER(...)`. We separate layers:

~~~text
ordered_events       → LAG to find the preceding event
marked_events        → CASE to produce the start flag
sessionized_events   → running SUM to assign session_no
~~~

Splitting steps makes SQL easier to audit and clarifies each responsibility. The optimizer chooses the execution plan; CTEs do not mean every step is always materialized as a physical intermediate table.

### 6.3. Why Specify the ROWS Frame Explicitly?

If you only write:

~~~sql
SUM(new_session) OVER (
    PARTITION BY user_id, device_id
    ORDER BY event_at
)
~~~

some engines, including PostgreSQL, default to a **RANGE** frame that treats rows sharing the **same `ORDER BY` value** as *peers*. Because our dataset contains tied `event_at` values, the default frame may not accurately express “accumulate through **each individual current row**”.

Instead, the pattern uses:

~~~sql
ORDER BY event_at, event_id
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

With unique `event_id`, row order is deterministic; **ROWS** explicitly indicates a **row-position sum**, not a tied-timestamp group sum.

## 7. Step 4: Aggregating to One Row per Session

Once `session_no` is attached to every event, group by **`(user_id, device_id, session_no)`** to produce a one-row-per-session report.

~~~sql
WITH
    ordered_events AS (
        SELECT e.*,
               LAG(event_at) OVER (
                   PARTITION BY user_id, device_id
                   ORDER BY event_at, event_id
               ) AS prev_event_at
        FROM session_demo_events AS e
    ),
    marked_events AS (
        SELECT *,
               CASE
                   WHEN prev_event_at IS NULL THEN 1
                   WHEN event_at - prev_event_at > INTERVAL '30 minutes'
                       THEN 1
                   ELSE 0
               END AS new_session
        FROM ordered_events
    ),
    sessionized_events AS (
        SELECT *,
               SUM(new_session) OVER (
                   PARTITION BY user_id, device_id
                   ORDER BY event_at, event_id
                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
               ) AS session_no
        FROM marked_events
    )
SELECT
    user_id,
    device_id,
    session_no,
    MIN(event_at) AS session_start,
    MAX(event_at) AS session_end,
    COUNT(*) AS event_count,
    COUNT(*) FILTER (
        WHERE event_type = 'purchase'
    ) AS purchase_events,
    MAX(event_at) - MIN(event_at) AS observed_duration
FROM sessionized_events
GROUP BY user_id, device_id, session_no
ORDER BY user_id, device_id, session_no;
~~~

**Result grain:** one row per session belonging to a `user_id`/`device_id` pair.

In this example:

- **MIN(event_at)** is the timestamp of the session's first event.
- **MAX(event_at)** is the timestamp of the session's last event.
- **COUNT(*)** counts events in the session.
- **purchase_events** counts events with `event_type = 'purchase'`.
- **observed_duration** is **the span between first and last events**, not synonymous with “active screen time”.

### 7.1. Expected Output Across All 12 Sessions

Times below are in **UTC** on 2026-07-01, except where 07/02 is noted.

| user_id | device | session_no | Start | End | event_count | purchase_events |
| ---: | --- | ---: | --- | --- | ---: | ---: |
| 101 | mobile | 1 | 07/01 09:00 | 07/01 09:38 | 4 | 0 |
| 101 | mobile | 2 | 07/01 10:09 | 07/01 10:19 | 2 | 1 |
| 101 | mobile | 3 | 07/01 12:00 | 07/01 12:01 | 2 | 0 |
| 101 | web | 1 | 07/01 09:05 | 07/01 09:05 | 1 | 0 |
| 101 | web | 2 | 07/01 09:50 | 07/01 09:50 | 1 | 0 |
| 202 | mobile | 1 | 07/01 10:00 | 07/01 10:30 | 2 | 0 |
| 202 | mobile | 2 | 07/01 11:01 | 07/01 11:31 | 2 | 0 |
| 202 | mobile | 3 | 07/01 13:00 | 07/01 13:00 | 1 | 0 |
| 303 | web | 1 | 07/01 20:00 | 07/01 20:05 | 2 | 0 |
| 303 | web | 2 | 07/01 20:42 | 07/01 21:12 | 3 | 1 |
| 404 | mobile | 1 | 07/01 23:55 | 07/02 00:10 | 2 | 0 |
| 404 | mobile | 2 | 07/02 00:41 | 07/02 00:41 | 1 | 0 |

The sum of events across all 12 sessions is **23**. There are **2 sessions containing a purchase event**: session 2 of 101/mobile and session 2 of 303/web.

### 7.2. Duration of a Single-Event Session

When `session_start = session_end`, **observed_duration = 0**. That does not mean the user spent zero time using the product: it simply means **no additional event was observed** to bracket the activity span.

Measuring actual engagement time typically requires **heartbeat**, **page_visible**, or **app_background** events, or a convention attributing duration to the final event. “Time from first to last event” is an exact metric, though not always equal to “usage time”.

### 7.3. Converting INTERVAL to Minutes

In PostgreSQL:

~~~sql
EXTRACT(EPOCH FROM (MAX(event_at) - MIN(event_at))) / 60.0
    AS observed_minutes
~~~

This converts the interval to seconds and divides by 60. For example:

- 101/mobile session 1: **38 minutes**.
- 202/mobile session 1: **30 minutes**.
- 404/mobile session 1: **15 minutes**, even across midnight.

If the report needs a fixed number of decimal places, cast to `NUMERIC` and use `ROUND` in PostgreSQL syntax.

## 8. A Directly Runnable Summary Reporting Query

Here is the complete query from raw events to **session count, event count, and purchase-session count** per user/device:

~~~sql
WITH
    event_order AS (
        SELECT
            e.event_id,
            e.user_id,
            e.device_id,
            e.event_at,
            e.event_type,
            LAG(e.event_at) OVER (
                PARTITION BY e.user_id, e.device_id
                ORDER BY e.event_at, e.event_id
            ) AS previous_at
        FROM session_demo_events AS e
    ),
    session_boundaries AS (
        SELECT
            *,
            CASE
                WHEN previous_at IS NULL
                  OR event_at - previous_at > INTERVAL '30 minutes'
                THEN 1 ELSE 0
            END AS starts_new
        FROM event_order
    ),
    events_with_session AS (
        SELECT
            *,
            SUM(starts_new) OVER (
                PARTITION BY user_id, device_id
                ORDER BY event_at, event_id
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS session_no
        FROM session_boundaries
    ),
    sessions AS (
        SELECT
            user_id,
            device_id,
            session_no,
            MIN(event_at) AS session_start,
            MAX(event_at) AS session_end,
            COUNT(*) AS events_in_session,
            COUNT(*) FILTER (WHERE event_type = 'purchase')
                AS purchase_events
        FROM events_with_session
        GROUP BY user_id, device_id, session_no
    )
SELECT
    user_id,
    device_id,
    COUNT(*) AS session_count,
    SUM(events_in_session) AS event_count,
    COUNT(*) FILTER (WHERE purchase_events > 0)
        AS sessions_with_purchase,
    ROUND(AVG(events_in_session::NUMERIC), 2)
        AS avg_events_per_session
FROM sessions
GROUP BY user_id, device_id
ORDER BY user_id, device_id;
~~~

Result:

| user_id | device_id | session_count | event_count | sessions_with_purchase | avg_events_per_session |
| ---: | --- | ---: | ---: | ---: | ---: |
| 101 | mobile | 3 | 8 | 1 | 2.67 |
| 101 | web | 2 | 2 | 0 | 1.00 |
| 202 | mobile | 3 | 5 | 0 | 1.67 |
| 303 | web | 2 | 5 | 1 | 2.50 |
| 404 | mobile | 2 | 3 | 0 | 1.50 |
| **Total** | | **12** | **23** | **2** | |

**Key counting point:** `session_no = 1` **is not a global ID**, because every `user_id`/`device_id` group has its own session 1. To count total sessions across the dataset, **count rows in the `sessions` CTE**, never `COUNT(DISTINCT session_no)` across the whole table.

## 9. The Gaps and Islands Pattern: Why Summing Flags Forms Groups

The **gaps and islands** problem finds contiguous sequences (*islands*) separated by breaks (*gaps*). For sessionization:

- **Gap:** elapsed time between two adjacent events exceeds the inactivity threshold.
- **Island:** all events between two gaps, forming one session.

Example for user 202/mobile:

~~~text
10:00 ─30m─ 10:30 ─31m─ 11:01 ─30m─ 11:31 ─89m─ 13:00
   │           │          │           │          │
   └─ Session1 ┘          └─ Session2 ┘         Session3

starts_new:   1           0          1           0          1
running SUM:  1           1          2           2          3
~~~

The cumulative sum of 0/1 flags produces the same consecutive number for all events in the same session. Unlike a simple `GROUP BY`, you cannot tell an event's `session_no` from `event_at` alone: **it depends on where prior gaps occurred**.

### 9.1. LAG and SUM Solve Two Separate Tasks

**LAG** answers: “When did this user/device's previous event occur?”

**CASE** answers: “Did the gap from the previous event exceed the threshold?”

**Window SUM** answers: “How many session starts have occurred up through the current event?”

Separating these three roles makes it easy to adjust thresholds or add new-session triggers while keeping the running-sum numbering pattern intact.

### 9.2. Do Not Substitute GROUP BY on Fixed 30-Minute Buckets

A common misconception is bucketing timestamps into fixed intervals **09:00–09:30, 09:30–10:00...**. That is **time bucketing**, not **inactivity sessionization**.

For example:

~~~text
09:25 ─ 10 min ─ 09:35
~~~

These two events are only 10 minutes apart and belong to the same session under a 30-minute inactivity rule, yet they fall into two different half-hour buckets. Conversely, two events in the same fixed bucket may belong to different sessions under other product rules.

**Sessionization groups events by the relationship between consecutive events**, not merely by slicing the timeline into fixed grid buckets.

## 10. Why PARTITION BY Must Include the Exact Actor Key

In this lesson, sessions are defined per **(user_id, device_id)**.

~~~sql
PARTITION BY user_id, device_id
~~~

If you drop `device_id`:

~~~sql
PARTITION BY user_id
~~~

user 101's **mobile** and **web** events interleave chronologically. A web event at 09:05 becomes the “previous event” for a mobile event at 09:08, altering gaps and violating the original session definition.

### 10.1. When Is PARTITION BY user_id Alone Reasonable?

If the business defines a **cross-device** session—meaning events on the same person's laptop and phone merge into one activity stream—then `user_id` alone may be the right actor key. Still, watch out for:

- Shared accounts used by multiple people.
- Events from devices with unsynchronized clocks.
- Offline devices sending late-arriving events.
- Multiple parallel app windows.
- User identification rules before sign-in.

Never accidentally merge devices solely because the same `user_id` appears in the rows.

### 10.2. Anonymous Users and NULL

In the practice table, `user_id` is declared **NOT NULL**. In real-world logs, many events may not have an identified user yet.

If you **`PARTITION BY user_id`** when `user_id` is `NULL`, all `NULL` events land in **one single partition** and get merged into shared sessions across unrelated visitors.

The solution is choosing a **stable actor key for the scope**, such as `anonymous_id`, `device_install_id`, or an origin session token, plus explicit rules for stitching anonymous activity to logged-in accounts. **`COALESCE(user_id, 0)`** for all anonymous users is usually inadequate for separating individuals.

## 11. Tied Timestamps and Deterministic Ordering

Both user 101/mobile and user 303/web have **two events with the same `event_at`**. If the window sorts only by `event_at`, simultaneous events have no guaranteed relative order.

Therefore, the lesson uses:

~~~sql
ORDER BY event_at, event_id
~~~

Here `event_id` is the `PRIMARY KEY`, establishing a **total order** within each partition. This becomes critical if later you also inspect the **preceding event's `event_type`** to trigger a new session.

### 11.1. Are Two Events with the Same Timestamp Always Duplicates?

**No.** A user can generate both **view** and **click** within the same second. Two records with identical timestamps can still represent two distinct actions.

Conversely, a pipeline retry may deliver the exact same event twice. In that case, **deduplicate events** using a reliable source event key such as `source_event_id` before sessionizing.

Never blindly delete rows sharing **`(user_id, event_at)`**, as that can destroy genuine actions.

### 11.2. What If the Source Lacks a Unique event_id?

You can use another composite sort key, such as:

~~~text
event_at, source_sequence, source_event_id
~~~

The requirement is that the combination **uniquely orders events**. Never assign `ROW_NUMBER` over an unordered set without a deterministic `ORDER BY` and treat it as a persistent event order.

## 12. Late-Arriving Events Can Reshape the Entire Session Split

In real systems, **`event_at`** is when the action occurred, while arrival time can lag due to network drops, offline mode, or retries.

Examine the initial 101/web stream:

~~~text
09:05 ─────── 45 min ─────── 09:50
              > 30 min

Result: 2 sessions.
~~~

Suppose the system later receives an event that **occurred at 09:30**:

~~~text
09:05 ─25 min─ 09:30 ─20 min─ 09:50
           ≤30 min        ≤30 min

Result after backfill: 1 session.
~~~

One late-arriving event can **bridge two old sessions into a single session**. This is not merely appending a row to an existing session: session counts, end times, event counts, and session-level metrics all change.

### 12.1. Experimenting Without Mutating the Source Table

We inject a synthetic event in a CTE using `UNION ALL`:

~~~sql
WITH
    events_with_late_arrival AS (
        SELECT
            event_id, user_id, device_id, event_at, event_type
        FROM session_demo_events
        WHERE user_id = 101 AND device_id = 'web'

        UNION ALL

        SELECT
            1001,
            101,
            'web'::TEXT,
            TIMESTAMPTZ '2026-07-01 09:30:00+00',
            'view'::TEXT
    ),
    ordered AS (
        SELECT
            *,
            LAG(event_at) OVER (
                PARTITION BY user_id, device_id
                ORDER BY event_at, event_id
            ) AS previous_at
        FROM events_with_late_arrival
    ),
    marked AS (
        SELECT
            *,
            CASE
                WHEN previous_at IS NULL
                  OR event_at - previous_at > INTERVAL '30 minutes'
                THEN 1 ELSE 0
            END AS starts_new
        FROM ordered
    ),
    numbered AS (
        SELECT
            *,
            SUM(starts_new) OVER (
                PARTITION BY user_id, device_id
                ORDER BY event_at, event_id
                ROWS UNBOUNDED PRECEDING
            ) AS session_no
        FROM marked
    )
SELECT event_id, event_at, previous_at, starts_new, session_no
FROM numbered
ORDER BY event_at, event_id;
~~~

All three events—09:05, 09:30, and 09:50—now share **`session_no = 1`**. Neither threshold nor algorithm changed; simply inserting one backdated event redrew the session boundaries.

### 12.2. Consequences for Persisting session_id to a Database

A label built from:

~~~text
user_id + device_id + session_no
~~~

is stable **only within a single sessionization snapshot at that point in time**. When late data arrives—inserting a new session before older ones or merging two sessions—**`session_no` can shift**. Never treat cumulative session numbers as immutable permanent keys across reloads.

Long-lived session storage may require:

- A **session_id issued by a session management service**, if available.
- A **watermark/grace period** rule before finalizing sessions.
- A mechanism to **recompute affected sessions** during event backfills.
- A mapping or revision history table when stable downstream references are needed.
- Monitoring `event_at` vs. `received_at` to spot ingestion lag or skewed device clocks.

**Window SQL computes accurately over the current input set**; it does not by itself manage late-arriving data across repeated updates.

## 13. Avoid Splitting Streams by Date Before Sessionizing

User 404 has:

~~~text
2026-07-01 23:55 ──15 min──► 2026-07-02 00:10
                                      │
                                     31 min
                                      ▼
                             2026-07-02 00:41
~~~

Under the 30-minute inactivity rule, the first two events belong to the **same session**, even though they fall on different UTC dates. The 00:41 event opens a new session.

### 13.1. Wrong Way: Partitioning by Date Inside LAG

~~~sql
-- Wrong for sessions that can cross midnight:
LAG(event_at) OVER (
    PARTITION BY user_id, device_id, event_at::DATE
    ORDER BY event_at, event_id
)
~~~

This resets the event sequence whenever the date changes, making 00:10 look like the **first event of a new partition** despite being only 15 minutes after 23:55. It fabricates extra sessions not present in the business definition.

### 13.2. Right Way: Sessionize First, Assign Reporting Date Afterward

Once you have the **`sessions`** table/CTE, assign a conventional date to the session, such as **session start date**:

~~~sql
-- Place after the sessions CTE in a complete query.
SELECT
    (session_start AT TIME ZONE 'UTC')::DATE AS session_start_day_utc,
    COUNT(*) AS sessions_started
FROM sessions
GROUP BY (session_start AT TIME ZONE 'UTC')::DATE
ORDER BY session_start_day_utc;
~~~

The snippet above is the **final `SELECT`** and must run after the CTEs producing **`sessions`**. In the sample data, 404/mobile session 1 is attributed to **07/01** because it started at 23:55 UTC; session 2 is attributed to **07/02**.

If reporting by Vietnam calendar date, specify the business time zone explicitly, for example:

~~~sql
(session_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
~~~

Never silently write **`event_at::DATE`** on a `TIMESTAMPTZ` assuming every session and server uses UTC: that cast can depend on the **connection's session time zone**.

### 13.3. Filtering by Date Can Also Sever Sessions

If **`WHERE event_at >= '2026-07-02'`** is placed **before `LAG`**, the 23:55 event from the prior day is dropped. Then 00:10 becomes the first event in the filtered data and falsely starts a new session relative to full history.

Strategies:

- **Sessionize over a stream with sufficient context**, then filter resulting sessions by start date or time-overlap conditions.
- When querying only a recent window, **fetch a lookback buffer of context before the window start** using a rule provably sufficient for the requirement.
- For long-running streams needing continuous updates, **persist session state** or use an incremental processor with late-event handling.

Fetching just **30 minutes before the filter cutoff** tells you whether an event occurred immediately before the cutoff, yet **is not always enough to recover the true `session_start` of a multi-hour session sustained by frequent events**. When the true `session_start` is needed, scan sufficient prior history or use stored session state.

## 14. Do Not Filter Out Event Types Before Finding Gaps

Suppose the goal is **counting `page_view` events per session**, while the inactivity rule treats **every interaction** as activity.

Data:

~~~text
09:00  view
09:20  click
09:40  view
~~~

If you keep only **`view`** before running `LAG`, the gap between the two views is **40 minutes**, producing **two sessions**. When computed over all events:

~~~text
09:00 ─20 min─ 09:20 ─20 min─ 09:40
~~~

all three events belong to one session. **The click at 09:20 bridged the gap between the two views.**

Therefore:

1. Define **which event types count as activity** for sessionization.
2. Run sessionization over that exact activity set.
3. Only after assigning sessions, count views/clicks/purchases per session or filter event types for reporting.

The sample query in the `sessions` CTE used:

~~~sql
COUNT(*) FILTER (WHERE event_type = 'purchase')
~~~

to **count purchases after events were sessionized**, rather than keeping only purchases before `LAG` (which would produce “purchase-only sessions” with a completely different meaning).

## 15. Ending Sessions on Logout or a Business Event

In some products, a session must end immediately when a user **logs out**, even if the next event arrives just minutes later. Time gaps alone cannot express that.

Use `LAG` to also inspect the previous event type:

~~~sql
WITH ordered AS (
    SELECT
        e.*,
        LAG(event_at) OVER (
            PARTITION BY user_id, device_id
            ORDER BY event_at, event_id
        ) AS previous_at,
        LAG(event_type) OVER (
            PARTITION BY user_id, device_id
            ORDER BY event_at, event_id
        ) AS previous_type
    FROM session_demo_events AS e
)
SELECT
    *,
    CASE
        WHEN previous_at IS NULL THEN 1
        WHEN previous_type = 'logout' THEN 1
        WHEN event_at - previous_at > INTERVAL '30 minutes' THEN 1
        ELSE 0
    END AS starts_new
FROM ordered
ORDER BY user_id, device_id, event_at, event_id;
~~~

If an event immediately follows `logout` chronologically, it opens a new session. That places **`logout` in the preceding session** and the next event in the new session.

**Note:** this snippet only shows how to compute the start flag under two rules; to assign `session_no`, follow with a running `SUM` as in Section 6.

When combining multiple triggers—session cookie change, account switch, app restart, logout, system events—document **rule precedence** explicitly, and decide whether a session can split even when the time gap is tiny.

## 16. Thresholds Varying by Device or Policy

Not every stream uses a single 30-minute threshold. Hypothetical example:

- Mobile devices: 20 minutes of inactivity ends the session.
- Web devices: 30 minutes.

You can compute the threshold per event:

~~~sql
WITH
    ordered AS (
        SELECT
            e.*,
            LAG(event_at) OVER (
                PARTITION BY user_id, device_id
                ORDER BY event_at, event_id
            ) AS previous_at
        FROM session_demo_events AS e
    ),
    policy_events AS (
        SELECT
            *,
            CASE
                WHEN device_id = 'mobile' THEN INTERVAL '20 minutes'
                ELSE INTERVAL '30 minutes'
            END AS idle_threshold
        FROM ordered
    )
SELECT
    event_id,
    user_id,
    device_id,
    event_at,
    idle_threshold,
    CASE
        WHEN previous_at IS NULL THEN 1
        WHEN event_at > previous_at + idle_threshold THEN 1
        ELSE 0
    END AS starts_new
FROM policy_events
ORDER BY user_id, device_id, event_at, event_id;
~~~

**This is a new hypothetical rule**, not the same definition behind the earlier 12-session output: because mobile uses 20 minutes, session counts increase where 30-minute gaps previously stayed merged.

In real systems, a `session_policy_id` or threshold configuration table can replace hardcoded `CASE` logic. Still, policies that evolve over time must be bound to **effective versions**: applying today's threshold retroactively to all past events will re-split historical sessions.

## 17. Sessionizing and Computing Session-Level Metrics

Once the **`sessions`** CTE exists, you can compute numerous session-level KPIs:

| Metric | Formula from `sessions` | Meaning |
| --- | --- | --- |
| Total sessions | `COUNT(*)` | Each row is one session |
| Total events | `SUM(events_in_session)` | Number of sessionized events |
| Sessions with purchase | `COUNT(*) FILTER (WHERE purchase_events > 0)` | Counts sessions with at least one purchase |
| Avg events/session | `AVG(events_in_session)` | Activity depth measured in event count |
| Session purchase rate | Sessions with purchase / total sessions | Session-level conversion metric |
| Avg observed duration | `AVG(session_end - session_start)` | First-to-last span, not screen time |
| Active users | `COUNT(DISTINCT user_id)` | Distinct user IDs with events |

### 17.1. Session Purchase Rate

Assuming the `sessions` CTE from Section 8, run:

~~~sql
SELECT
    COUNT(*) AS total_sessions,
    COUNT(*) FILTER (WHERE purchase_events > 0)
        AS purchased_sessions,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE purchase_events > 0)
        / NULLIF(COUNT(*), 0),
        2
    ) AS session_purchase_rate_pct
FROM sessions;
~~~

With 12 sessions and 2 purchase sessions, the rate is about **16.67%**.

**NULLIF(COUNT(*), 0)** prevents division by zero when there are no sessions. When `COUNT(*) = 0`, dividing by `NULL` returns `NULL`, indicating no sample to compute a rate.

### 17.2. Session Count Differs from Event Count and User Count

In the dataset:

- **23 events**.
- **12 sessions** by `(user_id, device_id)`.
- **4 distinct `user_id`s**.
- **5 `(user_id, device_id)` pairs**.

One user can have multiple devices and multiple sessions. Hence **`COUNT(DISTINCT user_id)`** is not session count, and **`COUNT(*)` on the events table** is not session count.

## 18. Session Outputs Are Contiguous Ranges, Not Immutable session_ids

Production systems often need to store a `session_id` to join with conversion, error, or order tables. However, cumulative **`session_no`** depends on:

- The currently present set of events.
- The actor key.
- `event_at`/`event_id` tie-breaking order.
- The inactivity threshold.
- Special rules like logout or account switching.
- Deduplication and late-event handling.

For instance, adding the 09:30 event to 101/web **merged two previous sessions into one**. If downstream tables already referenced **`101/web/2`**, that code may no longer represent the same session after recomputation.

### 18.1. Generating Session Labels for Temporary Reporting

In PostgreSQL, from sessionized output:

~~~sql
SELECT
    user_id,
    device_id,
    session_no,
    CONCAT_WS('/', user_id::TEXT, device_id, session_no::TEXT)
        AS session_label
FROM sessions
ORDER BY user_id, device_id, session_no;
~~~

This `SELECT` must run after a **`sessions`** CTE containing those three columns. Labels like **`101/mobile/1`**, **`101/mobile/2`** are handy for **display or debugging**, yet should not be treated as permanent IDs if data can be reloaded or rules change.

For systems persisting `session_id` long-term, establish a **well-managed surrogate key mechanism** and policies for session merges/splits when late data arrives.

### 18.2. Do Not Use MIN(event_id) as the First Event When IDs Are Out of Order

In user 303/web's data, `event_id` **17** occurred at 20:00, before `event_id` **16** at 20:05. To find the **`event_id` of the session-opening event**, order by **`event_at, event_id`**, rather than assuming **`MIN(event_id)`** came first.

Use a CTE assigning `ROW_NUMBER` within each session after assigning `session_no`:

~~~sql
-- Run after defining events_with_session.
WITH session_event_order AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY user_id, device_id, session_no
            ORDER BY event_at, event_id
        ) AS event_order_in_session
    FROM events_with_session
)
SELECT
    user_id,
    device_id,
    session_no,
    event_id AS first_event_id
FROM session_event_order
WHERE event_order_in_session = 1;
~~~

Here **`events_with_session`** is the CTE from Section 8; this snippet illustrates an **additional step** in the same `WITH` list and cannot run standalone without that source CTE.

## 19. Performance with Millions of Events

The `LAG` + window `SUM` pattern generally requires processing streams in **event order**. On large tables, costs can include:

- Reading events within the target time range/entities.
- Sorting by **`(user_id, device_id, event_at, event_id)`**.
- Computing `LAG` and `SUM` across window partitions.
- Grouping by `session_no` to build reports.
- Writing or transferring large volumes if outputting event-level session rows.

### 19.1. Index Matching the Window Ordering

In PostgreSQL, a B-tree index can help:

~~~sql
CREATE INDEX idx_session_demo_actor_time
ON session_demo_events (
    user_id,
    device_id,
    event_at,
    event_id
);
~~~

The index key order matches the window's **`PARTITION BY`** and **`ORDER BY`** columns. Still, PostgreSQL is **not guaranteed to always use the index**: on a table with dozens of rows, sequential scan + sort is cheaper; on large tables, filters and statistics drive plan choice.

### 19.2. Filtering Properly Before and After Sessionization

**Pre-filtering** by a requested actor is generally safe, since other actors do not affect that actor's gaps:

~~~sql
WHERE user_id = 101
  AND device_id = 'mobile'
~~~

By contrast, **pre-filtering by start date or event type** can sever bridging events and invent false sessions. Ask not just “is early filtering faster?” but **“does this filter alter the stream being sessionized under the definition?”**

If large monthly reports need sessions regularly, maintain a **normalized sessions table** or incremental pipeline rather than re-sessionizing full history in every query.

### 19.3. EXPLAIN

~~~sql
EXPLAIN
SELECT
    event_id,
    user_id,
    device_id,
    event_at,
    LAG(event_at) OVER (
        PARTITION BY user_id, device_id
        ORDER BY event_at, event_id
    ) AS previous_at
FROM session_demo_events;
~~~

PostgreSQL's plan may show `WindowAgg`, `Sort`, `Index Scan`, or `Seq Scan` depending on data and indexes. Use **`EXPLAIN (ANALYZE, BUFFERS)`** when real measurements are needed and execution cost is acceptable.

There is no rule that “LAG is always faster than subqueries” or “CTEs are always slow”. First get session boundaries right; evaluate performance on real data and your real engine.

### 19.4. At Very Large Scale

For multi-billion-row event logs, sessionization is commonly implemented via **batch ETL**, **stream processing** with watermarks and state, or session summary tables. Window SQL can still power computation or reconciliation, provided you manage:

- Data partitioning and distribution by user/device.
- Log latency and late-arriving events.
- Sort working-set size.
- `session_id` stability across reloads.
- Memory limits, temp spill, and runtime budgets.

Never assume scanning and sorting all history from scratch is suitable for interactive reporting at massive scale.

## 20. SQL Dialect Differences

The **LAG → CASE → window SUM → GROUP BY** pattern is fairly portable across RDBMSs with window functions. Differences typically appear in **timestamp types, date/time arithmetic, interval syntax, and conditional aggregates**.

| Topic | PostgreSQL 15+ | MySQL 8.0 | SQL Server | Modern SQLite | Oracle Database |
| --- | --- | --- | --- | --- | --- |
| LAG | Yes | Yes | Yes | Yes (with window support) | Yes |
| SUM(...) OVER | Yes | Yes | Yes | Yes | Yes |
| CTE WITH | Yes | Yes | Yes | Yes | Yes |
| 30-minute interval | `INTERVAL '30 minutes'` | `INTERVAL 30 MINUTE` with `DATE_ADD` | `DATEADD(MINUTE, 30, ...)` | `datetime`/`julianday`/`strftime` functions | `INTERVAL '30' MINUTE` |
| Time-zone-aware timestamp | `TIMESTAMPTZ` | `TIMESTAMP`/`DATETIME` and engine timezone rules | `DATETIMEOFFSET` or appropriate type | Usually `TEXT`/`REAL`/`INTEGER` normalized | `TIMESTAMP WITH TIME ZONE` |
| Filtered count | `COUNT(*) FILTER (WHERE ...)` | Usually `SUM(CASE ...)` | Usually `SUM(CASE ...)` | `FILTER` supported in modern versions | Consider `CASE` by version |

### 20.1. PostgreSQL

Time comparison can be written:

~~~sql
event_at - previous_at > INTERVAL '30 minutes'
~~~

or:

~~~sql
event_at > previous_at + INTERVAL '30 minutes'
~~~

Use **`TIMESTAMPTZ`** when data represents absolute instants across time zones, paired with explicit rules when converting to reporting local dates.

### 20.2. MySQL 8.0

MySQL supports `LAG`, window `SUM`, and CTEs. The new-session condition can be written:

~~~sql
CASE
    WHEN previous_at IS NULL THEN 1
    WHEN event_at > DATE_ADD(previous_at, INTERVAL 30 MINUTE)
        THEN 1
    ELSE 0
END
~~~

Note: writing **`TIMESTAMPDIFF(MINUTE, previous_at, event_at) > 30`** can misbehave near boundaries involving **seconds or fractional seconds**, as it truncates to whole minute units per engine rules. Comparing **`event_at > previous_at + 30 minutes`** expresses “strictly more than 30 minutes” directly.

MySQL does not accept PostgreSQL's **`INTERVAL '30 minutes'`** or **`COUNT(*) FILTER (WHERE ...)`** verbatim. To count purchases per session, use:

~~~sql
SUM(CASE WHEN event_type = 'purchase' THEN 1 ELSE 0 END)
~~~

### 20.3. SQL Server

In SQL Server, you can use:

~~~sql
CASE
    WHEN previous_at IS NULL THEN 1
    WHEN event_at > DATEADD(MINUTE, 30, previous_at) THEN 1
    ELSE 0
END
~~~

SQL Server supports **`LAG`** and window `SUM`. CTEs use **`WITH`** (or **`;WITH`** when terminating a preceding statement). Avoid blindly substituting **`DATEDIFF(MINUTE, previous_at, event_at) > 30`** for an elapsed span exceeding 30 minutes: **`DATEDIFF` counts minute boundaries crossed**, not necessarily exact elapsed minutes down to seconds.

To store absolute instants with offsets, consider **`DATETIMEOFFSET`** or an explicit UTC convention. Using `DATETIME`/`DATETIME2` requires clear time zone rules on input data.

### 20.4. SQLite

SQLite supports window functions from **3.25.0**. SQLite lacks a native `TIMESTAMPTZ` type like PostgreSQL; timestamps are usually stored as ISO-8601 strings, Julian day numbers, or Unix epochs.

If events are normalized to UTC strings compatible with `datetime()`, a conceptual condition is:

~~~sql
CASE
    WHEN previous_at IS NULL THEN 1
    WHEN datetime(event_at) > datetime(previous_at, '+30 minutes')
        THEN 1
    ELSE 0
END
~~~

**`datetime()` typically returns second-level precision** in its standard output format; if milliseconds matter, preserve sub-second precision and avoid rounding session boundaries. **`julianday()`** can compare day differences, though floating-point comparisons require care right on exact thresholds.

For reliable sessionization, normalize timestamp formats and time zones before computing `LAG`, rather than comparing unnormalized date strings.

### 20.5. Oracle Database

With compatible timestamp types, express the threshold as:

~~~sql
event_at > previous_at + INTERVAL '30' MINUTE
~~~

Oracle supports analytic functions like **`LAG`** and `SUM OVER`, though timestamp types, time zone handling, and certain function names/syntaxes differ from PostgreSQL. Verify timestamp precision and boundary conditions on your target Oracle version when porting.

### The Biggest Differences Are Not Function Names

Even when two engines both support `LAG`, outputs can diverge if:

- One stores timestamps in UTC and the other in local time.
- One truncates milliseconds during casting.
- `ORDER BY` omits a tie-breaker for simultaneous events.
- “30 minutes” is implemented by truncating to integer minutes.
- **`>`** is accidentally changed to **`>=`**.
- The reporting date filter runs before sessionization in one engine and after in the other.

Therefore, test **session semantics** and **boundary cases**, not just whether the SQL compiles.

## 21. Common Mistakes

| Symptom or Misconception | Cause | Fix |
| --- | --- | --- |
| Events exactly 30 min apart split incorrectly | Used `>=` when business wanted `>` | Define exact comparison operator and test boundary |
| Tied-timestamp events order non-deterministically | `ORDER BY` only has `event_at` | Add tie-breaker such as `event_id` |
| Wrong sessions when `event_id` isn't chronological | `ORDER BY event_id` | `ORDER BY event_at, event_id` |
| Same user's devices get mixed | `PARTITION BY` omitted `device_id` | Partition by the product-defined actor key |
| Different anonymous users merged | Same `NULL` `user_id` or dummy `0` | Use proper anonymous/device identity |
| Sessions split at midnight | Added `DATE(event_at)` to `PARTITION BY` | Sessionize across midnight, then assign report date |
| Date filter turns first event into false new session | Dropped events right before filter window | Include context lookback or sessionize full history |
| Two old sessions unexpectedly merge on backfill | Late-arriving event bridged a large gap | Design recomputation / watermark strategy |
| `session_no` labels shift across runs | `session_no` changes if earlier events arrive | Never use as permanent ID without versioning |
| Global `COUNT(DISTINCT session_no)` is too small | Every actor restarts at session 1 | Count rows in `sessions` or use composite key |
| Distant views split incorrectly | Filtered out clicks before `LAG` | Sessionize over all activity events first |
| Using 30-min time buckets instead of sessions | Time bucketing ignores inter-event gaps | Use `LAG` and `new_session` flag |
| Single-event session has duration 0 | `MIN(event_at) = MAX(event_at)` | Call it observed duration; don't infer zero engagement |
| Confusing `ROWS`/`RANGE` behavior | Default frame vs. tied timestamps | Specify `ROWS` and deterministic `ORDER BY` |
| Counting minutes with integer rounding | `DATEDIFF`/`TIMESTAMPDIFF` loses sub-minute precision | Compare timestamp directly against `timestamp + threshold` |
| Sessionizing by ingestion time instead of event time | Offline/retried events arrive late | Distinguish `event_at` from `received_at` |
| Unexpectedly high session counts on new data | Duplicates, timezone mismatch, or missing events | Audit source data quality before sessionizing |
| Severe slowdown on huge log tables | Sorting and windowing across massive row counts | Filter valid actors, index, batch/stateful processing |

## 22. Practice Exercises

Use the **`session_demo_events`** table created in Section 3. Every question assumes **gap > 30 minutes** and actor key **`(user_id, device_id)`** unless stated otherwise.

1. Write `LAG(event_at)` to find `previous_at` for each event within each `user_id`/`device_id`. Why must user 303's `event_id` 17 come before `event_id` 16?
2. Create the `marked_events` CTE setting `starts_new = 1` for the first event in a stream or when the gap exceeds 30 minutes.
3. Write `SUM(starts_new) OVER` with `PARTITION BY`, `ORDER BY`, and `ROWS` frame to assign `session_no` to each event.
4. For user 101/mobile, record the `session_no` of `event_id`s 1–8; explain why `event_id` 3 does not start a new session.
5. For user 202/mobile, identify which gaps are exactly 30 minutes and which exceed 30 minutes.
6. Change the condition to **gap >= 30 minutes**. Compare how session counts change for streams containing exact 30-minute gaps.
7. `GROUP BY user_id, device_id, session_no` to compute `session_start`, `session_end`, `event_count`, and `observed_duration`.
8. Count total sessions per `user_id`/`device_id`; verify why the full dataset has **12 sessions and 23 events**.
9. Count sessions containing at least one purchase and calculate the purchase-session percentage of total sessions.
10. Compute **`AVG(event_count)`** per `user_id`/`device_id` and explain the difference between “session count”, “event count”, and “user count”.
11. Try removing `device_id` from `PARTITION BY` for `user_id = 101`. Explain how interleaving mobile/web alters gaps.
12. Try `ORDER BY event_id` instead of `ORDER BY event_at, event_id` for `user_id = 303`. Show how chronological order breaks.
13. Clone the 101/web stream in a CTE, add an event at 09:30, and re-sessionize. Why do the original two sessions collapse into one?
14. Filter to only 07/02 events before running `LAG`. Observe why user 404's 00:10 event gets treated as a new session start.
15. Write a session-count report by **UTC session start date**, then by **Asia/Ho_Chi_Minh session start date**. Can dates shift for sessions near midnight?
16. Use `LAG(event_type)` to add the rule “the event immediately after `logout` must open a new session”, regardless of gap.
17. Replace the 30-minute threshold with **mobile 20 minutes, web 30 minutes** and analyze why mobile session counts change.
18. Try a CTE keeping only **`event_type = 'view'`** before running `LAG`. Discuss why this no longer matches the activity session definition if clicks/scrolls also count as activity.
19. Take the `session_no` output and write `ROW_NUMBER` per session to find the **actual first `event_id`**. Why isn't `MIN(event_id)` always right?
20. Create an index on `(user_id, device_id, event_at, event_id)`; use `EXPLAIN` to inspect the plan for computing `LAG`.
21. Translate the threshold condition to MySQL using **`DATE_ADD`** and SQL Server using **`DATEADD`**, then explain why rounded minute counts should be avoided.
22. If a staging table allows `NULL` `event_at`, propose a pre-sessionization handling policy: controlled exclusion, repair, or error flagging? Why shouldn't `NULL` enter chronological ordering without a rule?
23. Suppose a stream has events at 09:00, 09:25, and 09:50. Under 30-minute inactivity, how many sessions do they form? Under “session max 30 minutes from start”, does the answer differ?
24. Design a test suite with four cases: gap = 0, gap = 30 minutes, gap = 30 minutes 1 second, and a late event filling a 45-minute gap. State the expected `starts_new` for each case.

### Self-Check Questions

**Question 1.** Under the “exceeds 30 minutes” threshold, do two events exactly 30 minutes apart share the same session?

**Answer:** **Yes.** The split condition is **gap > 30 minutes**, not `>=`.

**Question 2.** Is `PARTITION BY user_id` always right when a user is active simultaneously on web and mobile?

**Answer:** **No.** It depends on the session definition. If sessions are tracked separately per device, partition by **`user_id, device_id`**.

**Question 3.** Can `session_no = 1` be used as a globally unique identifier across the table?

**Answer:** **No.** Every `user_id`/`device_id` stream starts at session 1. You need the actor key, and `session_no` can also shift if late-arriving events arrive.

**Question 4.** Is filtering to keep only `purchase` events before `LAG` and counting purchase sessions equivalent to sessionizing across all interactions?

**Answer:** **No.** `view`/`click`/`scroll` events bridge time spans between purchases. Filtering before `LAG` changes the definition of gaps itself.

**Question 5.** Must a session with events at 23:55 and 00:10 the next day be split at midnight?

**Answer:** **No.** Under 30-minute inactivity, the 15-minute gap keeps them in the same session. Only split by date if that is an explicit business rule.

**Question 6.** Why is `ROWS` needed in the running `SUM`?

**Answer:** To specify summing **row by row in order**, avoiding `RANGE` frame peer grouping on tied timestamps. You also need an `ORDER BY` with a tie-breaker.

**Question 7.** Can a new event at 09:30 inserted between 09:05 and 09:50 reduce the session count?

**Answer:** **Yes.** The initial 45-minute gap splits into 25-minute and 20-minute gaps, merging two sessions into one.

**Question 8.** Is `session_end − session_start` always the user's actual active time?

**Answer:** **No.** It is the observed span between first and last events. A single-event session gets 0 even if the user kept reading the screen.

**Question 9.** Do `TIMESTAMPDIFF(MINUTE)` or `DATEDIFF(MINUTE)` always express “more than 30 minutes” accurately down to the second?

**Answer:** **No.** Truncation or minute-boundary counting can misclassify thresholds with seconds/sub-seconds. Compare timestamp directly against `timestamp + 30 minutes` using dialect-appropriate syntax.

## 23. Key Takeaways

**Sessionizing events by time intervals** is a **gaps and islands** pattern. Core pipeline:

~~~text
Events with timestamp and actor key
                 │
                 ▼
     LAG: fetch previous event
                 │
                 ▼
   CASE: gap exceeds threshold?
       1 = open new session
       0 = continue session
                 │
                 ▼
  Running SUM: assign session_no
                 │
                 ▼
 GROUP BY actor + session_no
  → bounds, event count, session KPIs
~~~

**Getting semantics right matters more than short syntax.** Decide the user/device key, threshold and comparison operator, handling of tied events, event time vs. log ingestion time, and midnight-spanning behavior. **`LAG` ordered by `event_at, event_id`** paired with **`SUM ... ROWS UNBOUNDED PRECEDING`** forms the foundation for deterministic session numbering on the current dataset.

Finally, sessionization results can **change when late events arrive**. `session_no` is a derived label, not automatically a durable `session_id`. When deploying at scale, design backfill policies, time zone handling, deduplication, indexes, and batch or incremental execution, while clearly distinguishing **inactivity-based sessionization** from **fixed time bucketing**.
