# Top N, Latest Values, and Ranking per Device

> **Chapter:** Time-Series SQL (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Selecting global and per-device Top N; retrieving latest measurements or states; ranking values per group using `ROW_NUMBER()`, `RANK()`, and `DENSE_RANK()` in InfluxDB 3 Core SQL.

## 1. The Problem: Global Top N vs. Per-Device Top N

A plant operates hundreds of pumps, each sending temperature, pressure, and status over time. Operations needs to answer three questions:

1. **Plant-wide Top N:** what were the highest temperature readings across the past 24 hours?
2. **Per-device Top N:** what were the three highest temperature readings for each pump?
3. **Latest values:** what temperature and state is each pump currently reporting, and at what timestamp?

These questions sound similar yet require different query patterns:

- `ORDER BY ... LIMIT N` selects N rows across the **entire result**.
- `ROW_NUMBER() OVER (PARTITION BY device_id ORDER BY ...)` numbers rows independently per device; wrap in a CTE/subquery and filter `row_number <= N` to get Top N per group.
- `RANK()` and `DENSE_RANK()` preserve tied values according to ranking rules; useful when ties at the Top N cutoff must be included.
- `selector_last(value, time)` returns a struct with the selected timestamp and value per group; useful when fetching the last value of a single field.

Global Top 10 example:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY temperature_c DESC, time DESC
LIMIT 10;
```

This query returns at most 10 rows across the whole plant. If one device occupies all 10 spots, the output does not automatically add rows from other devices. That is why window functions are required when the requirement is Top N **per device**.

After this lesson, learners will be able to select the right technique for their data grain, explain tie handling, retrieve complete latest records with all related columns, and avoid confusing the latest timestamp with the maximum value.

## 2. `ORDER BY` and `LIMIT`: Global Top N

### 2.1. Sort Then Limit Row Count

`ORDER BY` defines result ordering; `LIMIT` caps total returned rows. For example, finding the 5 lowest pressure readings in the past 6 hours:

```sql
SELECT
    time,
    site,
    device_id,
    pressure_bar
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
  AND pressure_bar IS NOT NULL
ORDER BY pressure_bar ASC, time DESC
LIMIT 5;
```

`ASC` puts smaller values first; `DESC` puts larger values first. Add secondary columns in `ORDER BY` to define ordering on ties. Here, if two points share identical pressure, the newer point comes first.

### 2.2. Top N by a Metric

Example finding the Top 20 highest CPU usage points:

```sql
SELECT
    time,
    host,
    cpu,
    usage_user
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY usage_user DESC, time DESC
LIMIT 20;
```

The time predicate sits in `WHERE`, before sorting and limiting. Thus "Top 20" means Top 20 **within the chosen one-hour span**, not Top 20 across all history.

### 2.3. LIMIT Is Not Per-Group Top N

Suppose there are 100 devices and you want the 3 highest readings from each device. The following query does not satisfy the requirement:

```sql
SELECT site, device_id, time, temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY temperature_c DESC
LIMIT 3;
```

It returns at most 3 rows globally. `LIMIT 3` does not reset when SQL moves to the next device. Use window functions with `PARTITION BY` covered next.

### 2.4. Outer ORDER BY and OVER ORDER BY Are Separate

In a query containing window functions:

- `ORDER BY` inside `OVER (...)` determines numbering/ranking order **within each partition**.
- `ORDER BY` at the end of the SQL query determines the **final display order of output rows**.

Do not assume window numbering order automatically guarantees the row order returned to the client. When results must be presented sorted by site, device, and rank, add `ORDER BY site, device_id, rn` in the outer query.

## 3. Window Functions: PARTITION BY, ORDER BY, and Ranking

### 3.1. PARTITION BY Splits Groups Without Collapsing Rows

Window functions compute values over a window of rows related to the current row while keeping every input row. `PARTITION BY` divides rows into independent groups; each device gets its own ranking sequence.

Example numbering each machine's readings from most recent:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c,
    ROW_NUMBER() OVER (
        PARTITION BY site, device_id
        ORDER BY time DESC
    ) AS recency_no
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY site, device_id, recency_no;
```

For each `site` and `device_id` pair, the newest row receives `recency_no = 1`, the next receives `2`, and so on. The window function does not discard remaining rows; it appends a computed column to each row.

### 3.2. PARTITION BY Must Reflect True Group Identity

If `device_id` is only unique within each site, partition by both `site` and `device_id`. Partitioning by `device_id` alone merges two devices sharing an ID across different sites into one partition.

Similarly, to rank separately per `site`, use `PARTITION BY site`. To rank across the entire plant, omit `PARTITION BY` so every row falls into one partition.

### 3.3. ROW_NUMBER, RANK, and DENSE_RANK

The three common functions handle ties differently:

| Value in Descending Order | `ROW_NUMBER()` | `RANK()` | `DENSE_RANK()` |
| --- | ---: | ---: | ---: |
| 99.0 | 1 | 1 | 1 |
| 99.0 | 2 | 1 | 1 |
| 97.0 | 3 | 3 | 2 |
| 95.0 | 4 | 4 | 3 |

- `ROW_NUMBER()` always assigns a unique sequence number to each row; two tied rows still get distinct numbers.
- `RANK()` assigns the same rank to tied values and leaves gaps in subsequent ranks (with two rows tied at 1, the next rank is 3).
- `DENSE_RANK()` also assigns the same rank to tied values without skipping numbers (the next rank is 2).

Choose `ROW_NUMBER()` when you need strictly N rows per group. Choose `RANK()` or `DENSE_RANK()` when business rules require retaining ties; output may then exceed N rows.

### 3.4. Tie-Breakers for Deterministic Output

If you only write `ORDER BY temperature_c DESC`, multiple rows sharing the same temperature have no defined secondary order. `ROW_NUMBER()` still assigns unique numbers, yet ordering among tied rows can vary across executions.

Add a meaningful secondary column such as `time DESC`, `sensor_id ASC`, or `event_id ASC`:

```sql
ROW_NUMBER() OVER (
    PARTITION BY site, device_id
    ORDER BY temperature_c DESC, time DESC, sensor_id ASC
)
```

Only use `sensor_id` or `event_id` if that column actually exists and meaningfully distinguishes rows in your schema. Never invent an unstable tie-breaker such as whatever physical order storage returns.

## 4. Per-Device Top N Using ROW_NUMBER

### 4.1. Retrieving the Three Highest Temperature Readings per Pump

Window functions are evaluated in `SELECT`; you cannot filter a window alias directly in `WHERE` at the same level because `WHERE` runs before window expressions. Place the ranking inside a CTE or subquery, then filter in the outer query:

```sql
WITH ranked_readings AS (
    SELECT
        time,
        site,
        device_id,
        temperature_c,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY temperature_c DESC, time DESC
        ) AS rn
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
)
SELECT
    time,
    site,
    device_id,
    temperature_c,
    rn
FROM ranked_readings
WHERE rn <= 3
ORDER BY site, device_id, rn;
```

Output contains at most three rows per site/device pair. A device with fewer than three valid points returns fewer rows; no dummy rows are fabricated to pad up to N.

### 4.2. Top N per Site

If the question asks for the three machines with the highest average temperature in each site, first aggregate down to one row per machine, then rank the aggregated rows:

```sql
WITH device_average AS (
    SELECT
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        COUNT(temperature_c) AS sample_count
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
    GROUP BY site, device_id
),
ranked_devices AS (
    SELECT
        site,
        device_id,
        avg_temp,
        sample_count,
        ROW_NUMBER() OVER (
            PARTITION BY site
            ORDER BY avg_temp DESC, device_id ASC
        ) AS rn
    FROM device_average
    WHERE sample_count >= 10
)
SELECT site, device_id, avg_temp, sample_count, rn
FROM ranked_devices
WHERE rn <= 3
ORDER BY site, rn;
```

The crucial detail is **ranking after aggregation**. Ranking directly on `sensor_readings` ranks individual readings rather than device averages.

### 4.3. Keeping Ties at the Top N Boundary

If the requirement states "Top 3 temperatures, including any tied at third place", use `RANK()` instead of `ROW_NUMBER()`:

```sql
WITH ranked AS (
    SELECT
        time,
        site,
        device_id,
        temperature_c,
        RANK() OVER (
            PARTITION BY site, device_id
            ORDER BY temperature_c DESC
        ) AS temp_rank
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
)
SELECT *
FROM ranked
WHERE temp_rank <= 3
ORDER BY site, device_id, temp_rank, time DESC;
```

If two rows tie for the highest temperature, both receive rank `1`; the next rank may be `3`. `RANK() <= 3` can return more than three rows for a device. `DENSE_RANK() <= 3` keeps the top three distinct value tiers, even if each tier contains multiple rows.

## 5. Retrieving the Latest Value per Device

### 5.1. Using ROW_NUMBER to Fetch the Entire Latest Row

When you need timestamp, state, temperature, pressure, and metadata from the exact same record, rank by descending time and pick row `1`:

```sql
WITH latest_per_device AS (
    SELECT
        time,
        site,
        device_id,
        state,
        temperature_c,
        pressure_bar,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY time DESC, sample_id DESC
        ) AS rn
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
)
SELECT
    site,
    device_id,
    time AS latest_time,
    state,
    temperature_c,
    pressure_bar
FROM latest_per_device
WHERE rn = 1
ORDER BY site, device_id;
```

`sample_id` in this example is an assumed schema tie-breaker column. If your table lacks it, omit it and use another stable identifier if available. When a device can have multiple rows with identical timestamps, `ORDER BY time DESC` alone leaves row `1` non-deterministic.

This query retrieves **the single newest row within the last 24 hours per device**. If a device has no records in the past 24 hours, that device is absent. Widen or adjust the time range if the requirement is "latest available" within the storage limits allowed by your deployment.

### 5.2. Fetching the Latest Value of One Field with selector_last

If you only need the last value of a single field and its corresponding timestamp, InfluxDB 3 SQL provides the `selector_last(expression, timestamp)` selector. It returns a struct with two attributes: `time` and `value`:

```sql
SELECT
    site,
    device_id,
    selector_last(temperature_c, time)['time'] AS latest_temp_time,
    selector_last(temperature_c, time)['value'] AS latest_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id
ORDER BY site, device_id;
```

Each site/device group returns the temperature timestamp and value picked by the selector in ascending time order (i.e., the last point in the group). Use this selector when you need one timestamp/value pair for a single expression; do not confuse it with `MAX(temperature_c)`.

### 5.3. Latest State and Latest Metric

Selectors apply to other fields as well:

```sql
SELECT
    site,
    device_id,
    selector_last(state, time)['time'] AS state_time,
    selector_last(state, time)['value'] AS latest_state
FROM machine_status
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id;
```

This returns only the latest state per device. If you need state, temperature, pressure, and other columns **from the same latest record**, use `ROW_NUMBER()` over the source table. Calling `selector_last()` separately across multiple fields can select different timestamps if fields update at different times; never stitch independent selector outputs together assuming they share the same row.

### 5.4. Distinguishing LAST, MAX, and selector_max

| Expression | Returns | Question Answered |
|---|---|---|
| `selector_last(value, time)` | Struct with timestamp and value at the chronologically last point | When was this metric most recently recorded? |
| `last_value(value ORDER BY time)` | Last value per specified order | What is the last value in the group? |
| `MAX(value)` | Maximum value without that row's timestamp | What is the highest value? |
| `selector_max(value, time)` | Struct with timestamp and maximum value | When did the highest peak occur? |
| `MAX(time)` | Largest timestamp in the group | What is the newest timestamp? |

Example: a machine reads `45 °C` at `08:00`, then drops to `37 °C` at `09:00`. `selector_last(temperature_c, time)` returns `37 °C` at `09:00`; `MAX(temperature_c)` returns `45 °C`; `selector_max(temperature_c, time)` returns `45 °C` with timestamp `08:00`. "Latest" does not mean "largest".

## 6. Ranking Events and States per Device

### 6.1. Top 2 Most Recent Events per Machine

To list the two newest events per machine, rank by timestamp descending:

```sql
WITH recent_events AS (
    SELECT
        time,
        site,
        device_id,
        severity,
        event_type,
        description,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY time DESC, event_id DESC
        ) AS rn
    FROM machine_events
    WHERE time >= now() - INTERVAL '7 days'
)
SELECT
    time,
    site,
    device_id,
    severity,
    event_type,
    description,
    rn
FROM recent_events
WHERE rn <= 2
ORDER BY site, device_id, rn;
```

`event_id` is an assumed event-identifier column to break ties between concurrent events. If no such column exists, use a real stable key from your schema or accept that ordering among simultaneous rows is not fully deterministic.

### 6.2. Ranking Severity per Device

Assuming a numeric column `severity_score`, Top 3 most severe events per device:

```sql
WITH ranked_events AS (
    SELECT
        time,
        site,
        device_id,
        severity,
        severity_score,
        event_type,
        RANK() OVER (
            PARTITION BY site, device_id
            ORDER BY severity_score DESC
        ) AS severity_rank
    FROM machine_events
    WHERE time >= now() - INTERVAL '7 days'
      AND severity_score IS NOT NULL
)
SELECT *
FROM ranked_events
WHERE severity_rank <= 3
ORDER BY site, device_id, severity_rank, time DESC;
```

`RANK()` fits when events sharing the same severity score must keep the same rank. If the dashboard requires strictly three events per device, switch to `ROW_NUMBER()` and add a tie-breaker.

### 6.3. Devices Not Reporting Recently

Latest-per-device results can identify devices older than a staleness threshold:

```sql
WITH latest AS (
    SELECT
        site,
        device_id,
        MAX(time) AS latest_time
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, device_id
)
SELECT
    site,
    device_id,
    latest_time,
    now() - latest_time AS age_since_last_point
FROM latest
WHERE latest_time < now() - INTERVAL '10 minutes'
ORDER BY latest_time ASC;
```

Here `MAX(time)` only finds the group's newest timestamp, without trying to return other fields from that row. If `state` or `temperature_c` at that exact latest timestamp is needed, use the `ROW_NUMBER()` pattern from Section 5.1. Because the input looks back only 24 hours, devices with zero points in the last 24 hours will not appear; to detect those as well, use a device catalog table as the source of truth and `LEFT JOIN`.

## 7. Top N per Time Window

In time-series analysis, Top N frequently needs recalculating for each window: for instance, the three devices with the highest average temperature **in each hour**, or the five hosts with the highest CPU usage in each 15-minute window.

### 7.1. Aggregate per Window Then Rank Inside Each Window

Example fetching the Top 3 devices by average temperature per site and hour:

```sql
WITH hourly_device AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS window_start,
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        COUNT(temperature_c) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
    GROUP BY
        DATE_BIN(INTERVAL '1 hour', time),
        site,
        device_id
),
ranked_hourly AS (
    SELECT
        window_start,
        site,
        device_id,
        avg_temp,
        samples,
        ROW_NUMBER() OVER (
            PARTITION BY window_start, site
            ORDER BY avg_temp DESC, device_id ASC
        ) AS rn
    FROM hourly_device
    WHERE samples >= 5
)
SELECT
    window_start,
    site,
    device_id,
    avg_temp,
    samples,
    rn
FROM ranked_hourly
WHERE rn <= 3
ORDER BY window_start DESC, site, rn;
```

Processing order is crucial:

1. `WHERE` restricts raw data to 24 hours and drops nulls.
2. `GROUP BY DATE_BIN(...), site, device_id` produces one row per device per hourly window.
3. `ROW_NUMBER()` partitions by `window_start` and `site`, restarting rankings for each site within each hour.
4. The outer query keeps the top three devices per partition.

Omitting `window_start` from `PARTITION BY` ranks devices across the entire 24 hours rather than per hour.

### 7.2. Use RANK When Ties Must Be Retained

Swap `ROW_NUMBER()` for `RANK()` when every device tied at the Top 3 cutoff must be included. More than three devices may appear for an hour on ties. `DENSE_RANK()` picks the top three distinct average temperature tiers without skipping ranks after ties.

### 7.3. Time Windows and Time Zones

`DATE_BIN()` groups timestamps by fixed intervals. When comparing dashboards against shift reports, verify whether timestamps are in UTC or converted to a local time zone; never add/subtract offsets across multiple query layers. In regions with DST, a local day can be 23 or 25 hours long; never assume every calendar day is always 24 hours.

## 8. Last Values Cache for Repeated Latest Queries

When dashboards continually query the latest values of specific tag sets, InfluxDB 3 Core offers a **Last Values Cache (LVC)**. The cache holds the most recent N values per series or column hierarchy in memory. This is a separately configured optimization; an ordinary `selector_last()` query does not automatically query an LVC.

Once an administrator creates an LVC on a table, SQL reads the cache via `last_cache()` in `FROM`:

```sql
SELECT
    room,
    temp
FROM last_cache('home', 'homeCache')
WHERE room = 'Kitchen';
```

The table and cache names here are placeholders; replace them with names configured on your server. `last_cache()` is an InfluxDB 3 Core SQL function; InfluxQL does not support it. If a cache has not been configured or the cache name is wrong, a query cannot use it like an ordinary table.

Choose the query method by use case:

| Need | Suitable Approach |
| --- | --- |
| Ad hoc query without a dedicated cache | `ROW_NUMBER()` or `selector_last()` |
| Retrieve one field and its latest timestamp per group | `selector_last(value, time)` |
| Retrieve an entire latest row across multiple columns | `ROW_NUMBER() ... ORDER BY time DESC` |
| Dashboard repeatedly reading last N values from a configured series/tag hierarchy | `last_cache()` |

LVC has its own configuration limits and data scope. Read cache administration docs and verify the cache covers the required table and column/tag hierarchy before switching dashboards to `last_cache()`.

## 9. Time Range Defines the Meaning of Top N and Latest

### 9.1. Ranking Operates Only on Rows After WHERE

Window functions only see rows remaining after `FROM`/`WHERE`. Therefore:

- `WHERE time >= now() - INTERVAL '1 hour'` followed by ranking returns Top N within one hour.
- `WHERE time >= now() - INTERVAL '24 hours'` followed by `ROW_NUMBER() ... ORDER BY time DESC` returns the newest point within 24 hours.
- If a device has no points inside the time range, it is omitted from results; queries do not synthesize rows for silent devices.

Never label a result "current latest value" if the query only scans the last 15 minutes. Display the queried time range clearly on dashboards and in report documentation.

### 9.2. Note on InfluxDB 3 Core Query Limits

InfluxDB 3 Core enforces a default query time range limit of roughly **72 hours** to control Parquet file counts and query performance. Actual limits may be lower depending on data/files; `query-file-limit` can be adjusted, though raising it increases latency, memory usage, and OOM risk. If you need latest values over deeper history or full-history Top N, verify configuration and consider InfluxDB 3 Enterprise or an appropriate aggregation pipeline.

### 9.3. Per-Device Latest Does Not Automatically Include Devices That Never Sent Data

Queries with `GROUP BY device_id` or `PARTITION BY device_id` only return devices present in the input. To list devices that have not reported within the range, maintain a canonical device catalog table and `LEFT JOIN` against latest results. You cannot infer unseen IDs solely from the measurements table.

## 10. Common Errors and Diagnostics

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Top 3 returns only three rows globally | Using `ORDER BY ... LIMIT 3` instead of partitioning | Use `ROW_NUMBER() OVER (PARTITION BY ...)` and filter in the outer query |
| A device has more than N rows | Using `RANK()`/`DENSE_RANK()` with ties | Use `ROW_NUMBER()` for strictly N rows; keep rank if ties must appear |
| Ranks shift across runs | Window `ORDER BY` lacks a tie-breaker | Add a stable timestamp/ID to the ranking order |
| Device vanishes from latest report | No points inside filtered time range | Widen time range or `LEFT JOIN` against a device catalog |
| Latest value differs from max value | Confusing newest point with highest-valued point | Use `selector_last()` for latest; `selector_max()` for maximum and timestamp |
| Latest timestamp does not match metric | Computing `MAX(time)` separately from `MAX(value)` | Use `ROW_NUMBER()` to fetch the whole row or `selector_last()` for that field |
| State and temperature have different timestamps | Fields update asynchronously | Fetch a shared latest row if from one record; if independent, keep separate timestamps |
| Window function fails in `WHERE` | `WHERE` evaluates before window expressions | Put the window inside a CTE/subquery and filter the alias in the outer query |
| Latest query is slow | Scanning too wide a time range or repeated dashboard polling | Bound time, project only needed columns, consider Last Values Cache |
| Query exceeds time range limit | InfluxDB 3 Core hit file/query limit | Narrow range, check `query-file-limit` and deployment capacity |

### 10.1. Pre-Release Query Checklist

1. Determine whether "Top N" is global, per device, per site, or per time window.
2. Determine whether ranking is over individual readings or group aggregates.
3. Place explicit time ranges in every data-reading branch.
4. Pick `ROW_NUMBER`, `RANK`, or `DENSE_RANK` according to tie requirements.
5. Add a stable tie-breaker if deterministic ordering is required.
6. For latest queries, verify whether one field or the entire newest row is needed.
7. Check handling of devices with no data in the time range and nulls in ranked fields.
8. Verify query ranges and Core/Enterprise limits before deploying dashboards.

## 11. Lab: Top N and Latest for Factory Sensors

This lab assumes InfluxDB 3 Core contains these tables:

- `sensor_readings(time, site, device_id, sample_id, temperature_c, pressure_bar, state)`.
- `machine_status(time, site, device_id, state)`.
- `machine_events(time, site, device_id, event_id, severity, event_type, description)`.

Table/column names are illustrative; adapt to your actual schema. Run read-only queries against a test bucket/database only.

### Step 1 — Global Top 10

```sql
SELECT time, site, device_id, temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND temperature_c IS NOT NULL
ORDER BY temperature_c DESC, time DESC
LIMIT 10;
```

Count the rows and observe whether one device occupies multiple slots.

### Step 2 — Top 3 per Device

```sql
WITH ranked AS (
    SELECT
        time,
        site,
        device_id,
        temperature_c,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY temperature_c DESC, time DESC, sample_id DESC
        ) AS rn
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
)
SELECT *
FROM ranked
WHERE rn <= 3
ORDER BY site, device_id, rn;
```

Verify each site/device pair has at most three rows.

### Step 3 — Compare Tie Handling

Replace `ROW_NUMBER()` with `RANK()` and `DENSE_RANK()` in turn. Create or locate data with two identical temperature readings; explain why output row counts can differ.

### Step 4 — Fetch the Entire Latest Row

```sql
WITH latest AS (
    SELECT
        time,
        site,
        device_id,
        state,
        temperature_c,
        pressure_bar,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY time DESC, sample_id DESC
        ) AS rn
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
)
SELECT site, device_id, time, state, temperature_c, pressure_bar
FROM latest
WHERE rn = 1
ORDER BY site, device_id;
```

Verify `time` is genuinely the timestamp of the selected row. Contrast with taking `MAX(time)` separately to see why timestamps should not be paired with independent aggregates.

### Step 5 — Latest Value Using a Selector

```sql
SELECT
    site,
    device_id,
    selector_last(temperature_c, time)['time'] AS latest_time,
    selector_last(temperature_c, time)['value'] AS latest_temperature
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id;
```

Compare timestamp and value against Step 4. If multiple fields update asynchronously, explain why per-field selectors can return differing timestamps.

### Step 6 — Hourly Top 3 Devices

Rewrite the Top 3 query from Section 7.1, replacing the one-hour window with 15 minutes. Verify `PARTITION BY` includes `window_start` so rankings reset in each window.

### Step 7 — Analyze Devices Without Data

Pick a short time range during which one device sent zero readings. Confirm the device is absent from the latest-per-device query. Explain how a device catalog table and `LEFT JOIN` allow dashboards to still display that device with a null `latest_time`.

## 12. Time-Series SQL in InfluxDB 3 and Other Languages

InfluxDB 3 Core supports SQL and InfluxQL. SQL runs on the Apache DataFusion engine and supports window functions, `OVER`, `PARTITION BY`, `ROW_NUMBER`, `RANK`, `DENSE_RANK`, selector functions, and `last_cache()`. InfluxQL offers SQL-like syntax but lacks full SQL window ranking capabilities; never copy `ROW_NUMBER() OVER (...)` verbatim into InfluxQL.

Flux is the pipeline language of InfluxDB 2.x, using `group()`, `sort()`, `last()`, and stream-of-tables transformations. Flux is not supported in InfluxDB 3. When deploying, confirm your exact product and query language; examples in this lesson use InfluxDB 3 Core SQL.

## 13. Official References for Verification

1. [SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/): `OVER`, `PARTITION BY`, `ORDER BY`, `ROW_NUMBER`, `RANK`, `DENSE_RANK`, and window frames.
2. [SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): `ORDER BY`, `LIMIT`, `WITH`, and InfluxDB 3 Core SQL syntax.
3. [SQL selector functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/selector/): `selector_first`, `selector_last`, `selector_max`, `time`/`value` structs, and bracket notation access.
4. [SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/): `last_value`, `max`, `first_value`, and differences between aggregates and selectors.
5. [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL, Core's ~72-hour time range limit, and Last Values Cache.
6. [Query a Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/query/): `last_cache()` SQL function and pre-configured cache requirements.
7. [SQL cache functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/cache/): `last_cache()` and `distinct_cache()`.

**Key Takeaway:** `ORDER BY ... LIMIT N` gives global Top N. Per-device Top N requires `PARTITION BY` and an outer query layer to filter ranks. `ROW_NUMBER()` gives strictly N rows; `RANK()`/`DENSE_RANK()` retain ties per their rules. Retrieve latest points by ordering `time DESC` or calling `selector_last()`; `MAX(value)` finds only the maximum value. The `WHERE` time range defines the row set over which Top N/latest is evaluated, so always state the time scope explicitly and handle devices lacking data.
