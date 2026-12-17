# HAVING, Subqueries, and Common Table Expressions

> **Chapter:** SQL Basics (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Filtering post-aggregation results with `HAVING`; nesting queries to compare against thresholds or other datasets; using `WITH` to name intermediate steps. Examples focus on InfluxDB 3 Core SQL using sensor metrics and machine event tables.

## 1. The Problem: Finding Abnormal Device Groups, Not Just Abnormal Single Points

A factory collects temperatures from many pumps. Each device emits hundreds of measurements per day. Operators do not merely want individual points exceeding 40 °C; they want to know **which devices have an hourly average temperature exceeding a threshold**, **which groups have enough samples to be trustworthy**, and **which groups sit above the plant-wide median**.

Three SQL techniques solve three distinct parts:

- `WHERE` filters **individual rows** before aggregation, e.g., keeping only the last 24 hours and excluding test records.
- `HAVING` filters **groups after GROUP BY has computed aggregates**, e.g., keeping only devices with average temperature above 38 °C and at least 10 samples.
- Subqueries and CTEs break an analysis into smaller queries, e.g., computing a global threshold first and comparing each group against it, or computing hourly metrics and then filtering results.

Abbreviated example:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS sample_count
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id
HAVING AVG(temperature_c) > 38.0
   AND COUNT(*) >= 10
ORDER BY avg_temp DESC;
```

This query does not return every hot measurement. It returns **site + device groups** whose average temperature exceeds the threshold and that have sufficient samples in the time window.

After this lesson, learners can:

1. Distinguish predicates placed in `WHERE` vs. `HAVING`.
2. Write aggregate conditions with aliases, multiple expressions, and business thresholds.
3. Distinguish scalar vs. non-scalar and correlated vs. non-correlated subqueries.
4. Use subqueries in `SELECT`, `FROM`, `WHERE`, and `HAVING` appropriately.
5. Use `IN`, `EXISTS`, and `NOT EXISTS` to correlate metrics with events.
6. Structure multi-step analyses using one or more CTEs in `WITH`.
7. Evaluate nulls, time ranges, cardinality, and execution cost.

## 2. WHERE and HAVING: Filtering at Two Different Stages

### 2.1. WHERE Filters Rows Before Aggregation

`WHERE` evaluates each input record. Rows failing the condition are discarded before SQL groups data and computes `AVG`, `COUNT`, `MAX`, or other aggregates.

Example considering only data from the past 24 hours at a production site:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND site = 'plant-a'
GROUP BY site, device_id;
```

The `time` and `site` conditions apply to each measurement point. Records outside the time span or belonging to other sites never enter the average calculation.

### 2.2. HAVING Filters Groups After Aggregation

`HAVING` is evaluated after `GROUP BY` and aggregates are computed. For example, keeping only devices with average temperature above 38 °C:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id
HAVING AVG(temperature_c) > 38.0;
```

You cannot replace this with `WHERE AVG(temperature_c) > 38.0` because `AVG` only exists after grouping and aggregation. `HAVING` is where per-group aggregates are tested.

### 2.3. Using Both WHERE and HAVING in One Query

Example discarding invalid readings before computing, then retaining only groups with enough samples and high average temperature:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS sample_count,
    MAX(temperature_c) AS peak_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND temperature_c IS NOT NULL
  AND temperature_c BETWEEN -20 AND 100
GROUP BY site, device_id
HAVING COUNT(*) >= 10
   AND AVG(temperature_c) > 38.0
ORDER BY avg_temp DESC;
```

`WHERE` removes nulls and out-of-range measurements from the input set. `HAVING` removes groups with fewer than 10 samples or an average below threshold.

### 2.4. Logical Order for Reading an Aggregate Query

To reason about output, picture these logical stages:

1. `FROM`: identify the table/source.
2. `WHERE`: filter input rows.
3. `GROUP BY`: partition rows into groups.
4. Aggregate: compute `COUNT`, `AVG`, `MIN`, `MAX`, `SUM`, etc.
5. `HAVING`: filter groups by aggregates or grouping expressions.
6. `SELECT`: project result columns.
7. `ORDER BY` and `LIMIT`: sort and cap results.

This is a semantic mental model; the optimizer may rearrange physical execution plans as long as it preserves equivalent results.

### 2.5. HAVING Can Reference Aggregate Aliases

InfluxDB 3 SQL allows referencing aggregate aliases in `HAVING`:

```sql
SELECT
    site,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY site
HAVING avg_temp > 37.5
   AND samples >= 100
ORDER BY avg_temp DESC;
```

For portability across SQL engines or to avoid column name ambiguity, you can write the aggregate expression directly:

```sql
HAVING AVG(temperature_c) > 37.5
   AND COUNT(*) >= 100
```

Aliases improve readability, without changing aggregate scope or grouping behavior.

## 3. HAVING by Device, Site, and Time Window

### 3.1. Filtering Groups by Multiple Aggregate Conditions

Example finding devices with high average, high peak, and sufficient samples:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    MAX(temperature_c) AS peak_temp,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '12 hours'
  AND temperature_c IS NOT NULL
GROUP BY site, device_id
HAVING AVG(temperature_c) >= 38.0
   AND MAX(temperature_c) >= 45.0
   AND COUNT(*) >= 30
ORDER BY peak_temp DESC;
```

Each condition in `HAVING` checks a different property of the group. A device with a single 50 °C spike but a low average is filtered out; a device with a high average but only two samples is also filtered out.

### 3.2. Grouping by Time Bucket with DATE_BIN

In InfluxDB 3 SQL, `DATE_BIN` groups timestamps into fixed windows. Example computing 15-minute average temperatures per device:

```sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY
    DATE_BIN(INTERVAL '15 minutes', time),
    site,
    device_id
HAVING AVG(temperature_c) > 38.0
   AND COUNT(*) >= 5
ORDER BY window_start DESC, avg_temp DESC;
```

`GROUP BY` creates one group per window, site, and device combination. `HAVING` keeps only windows whose average exceeds 38 °C with at least 5 measurements. This distinguishes "a single point exceeding a threshold" from "the window's average exceeding a threshold".

### 3.3. HAVING Does Not Replace Time Filters

Do not place row-level timestamp filters in `HAVING` when they belong in `WHERE`. Bounding time early reduces how many rows must be read and aggregated:

```sql
-- Bound input data before grouping
SELECT device_id, AVG(temperature_c) AS avg_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY device_id
HAVING AVG(temperature_c) > 38;
```

Placing time logic after aggregation can change semantics or force processing far more data. For time-series, always make clear what time window an aggregate represents.

### 3.4. HAVING and NULL Values

Aggregates usually ignore nulls in input columns; `COUNT(*)` counts rows, while `COUNT(temperature_c)` counts non-null values in that column. These two expressions can return different counts:

```sql
SELECT
    device_id,
    COUNT(*) AS total_rows,
    COUNT(temperature_c) AS valid_temperature_rows,
    AVG(temperature_c) AS avg_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY device_id
HAVING COUNT(temperature_c) >= 10;
```

Here a group is kept only when it has at least 10 non-null temperature readings. Using `COUNT(*)` would count rows with null temperatures toward the threshold. Choose the count matching your business definition of a "valid sample".

## 4. Subqueries: Nesting a SELECT Inside Another SELECT

### 4.1. Structure and Role

A subquery (inner/nested query) is a `SELECT` inside another SQL statement. The outer query uses the inner query's result as a scalar value, a set of values, or an intermediate table.

InfluxDB 3 SQL allows subqueries in:

- `SELECT`: add a scalar value to the column list.
- `FROM`: query the inner query's result like a table.
- `WHERE`: compare the current row with subquery output or test existence.
- `HAVING`: compare a group aggregate with subquery output.

Skeleton example:

```sql
SELECT ...
FROM (
    SELECT ...
    FROM ...
    WHERE ...
) AS intermediate_result
WHERE ...;
```

Subqueries in `FROM` typically need an alias so the outer query can reference the intermediate table cleanly.

### 4.2. Scalar vs. Non-Scalar Subqueries

These two concepts describe **result shape**:

| Type | Result | Common Usage |
| --- | --- | --- |
| Scalar subquery | One column, one row—i.e., a single value | Compare with `>`, `<`, `=`, or use as an expression in `SELECT` |
| Non-scalar subquery | Multiple rows or a result set | Use with `IN`, `NOT IN`, `EXISTS`, `NOT EXISTS` per operator rules |

A scalar subquery must return at most one value. If it returns zero rows, the scalar result is `NULL`. Returning more than one row in a scalar context makes the query invalid.

A non-scalar subquery used with `IN`/`NOT IN` must return **a single column**; values from that column act as a list for comparison. Do not place a multi-column subquery into a single-column `IN` comparison.

### 4.3. Correlated vs. Non-Correlated Subqueries

These two concepts describe **relationship to the outer query**:

- **Non-correlated:** the inner query runs independently without referencing outer query columns—for example, computing the plant-wide average temperature.
- **Correlated:** the inner query references values from the current outer row or group—for example, computing the median for the exact site of the row under evaluation.

| Classification | Example | Behavior |
| --- | --- | --- |
| Scalar, non-correlated | `SELECT AVG(temp) FROM sensor_readings` | One global threshold compared against many rows |
| Non-scalar, non-correlated | `SELECT DISTINCT device_id FROM machine_events` | List of devices appearing in events |
| Scalar, correlated | `WHERE r.temp > (SELECT MEDIAN(...) WHERE s.site = r.site)` | Threshold varies by the outer row's site |
| Non-scalar, correlated | `WHERE EXISTS (SELECT 1 WHERE e.device_id = r.device_id ...)` | Checks whether a related event exists for the outer row |

Correlated subqueries are often more expensive because their results depend on outer rows and may need per-row evaluation. When expressible via a shared aggregate or join, compare query plans and runtimes before deciding.

## 5. Subqueries in WHERE: Threshold Comparisons and Event Checks

### 5.1. Scalar Subquery: Comparing Against the Global Average

Find readings warmer than the average of the entire dataset over 24 hours:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND temperature_c > (
      SELECT AVG(temperature_c)
      FROM sensor_readings
      WHERE time >= now() - INTERVAL '24 hours'
  )
ORDER BY time DESC;
```

The inner query returns one average value. The outer query compares each reading against it. Both sides use the same time range so samples and baseline cover the same period.

If the subquery finds no valid data, `AVG` returns `NULL`; `temperature_c > NULL` is not TRUE, so no rows are returned. Verify input data or handle nulls per business requirements.

### 5.2. Non-Scalar Subquery with IN: Finding Devices with Alerts

Suppose `machine_events` stores `device_id` and `severity`. Find readings from devices that experienced a critical alert in the past 24 hours:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND device_id IN (
      SELECT DISTINCT device_id
      FROM machine_events
      WHERE time >= now() - INTERVAL '24 hours'
        AND severity = 'critical'
  )
ORDER BY time DESC;
```

The inner query returns one `device_id` column that can contain many values. `IN` keeps readings whose `device_id` appears in that set. This fits when checking set membership without needing extra columns from the events table.

### 5.3. EXISTS with a Correlated Subquery: Matching Device and Timestamp Events

Find measurements that have a critical event for the same device at the exact same timestamp:

```sql
SELECT
    r.time,
    r.site,
    r.device_id,
    r.temperature_c
FROM sensor_readings AS r
WHERE r.time >= now() - INTERVAL '24 hours'
  AND EXISTS (
      SELECT 1
      FROM machine_events AS e
      WHERE e.device_id = r.device_id
        AND e.time = r.time
        AND e.severity = 'critical'
  )
ORDER BY r.time DESC;
```

The inner query references `r.device_id` and `r.time` from the outer query, making it a correlated subquery. `EXISTS` checks only whether at least one matching row exists; it does not need to return event columns outward.

In InfluxDB 3 SQL, `EXISTS`/`NOT EXISTS` support correlated subqueries. When testing existence alone, `EXISTS` states intent more clearly than counting rows inside a subquery.

### 5.4. NOT EXISTS: Finding Measurements Without Matching Events

Find devices with hot readings but no critical event at the exact same timestamp:

```sql
SELECT
    r.time,
    r.device_id,
    r.temperature_c
FROM sensor_readings AS r
WHERE r.time >= now() - INTERVAL '6 hours'
  AND r.temperature_c >= 40.0
  AND NOT EXISTS (
      SELECT 1
      FROM machine_events AS e
      WHERE e.device_id = r.device_id
        AND e.time = r.time
        AND e.severity = 'critical'
  )
ORDER BY r.time DESC;
```

This finds "hot points lacking a corresponding critical event". It only proves no event exists with the exact same key and timestamp; it does not prove the alerting system is broken, because events may arrive slightly delayed or with offset timestamps.

### 5.5. Watch Out for NULL in NOT IN

If a `NOT IN` subquery returns any `NULL` value, comparisons can evaluate to UNKNOWN and exclude rows you expected to keep. Example:

```sql
-- Caution: result set may contain NULL
SELECT device_id
FROM sensor_readings
WHERE device_id NOT IN (
    SELECT device_id
    FROM machine_events
);
```

If `machine_events.device_id` can be null, `NOT EXISTS` with a correlated condition is usually safer and clearer:

```sql
SELECT r.device_id
FROM sensor_readings AS r
WHERE r.device_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM machine_events AS e
      WHERE e.device_id = r.device_id
  );
```

The condition `r.device_id IS NOT NULL` makes clear you only want readings with a valid device identifier.

## 6. Subqueries in FROM and HAVING

### 6.1. FROM Subquery: Aggregating the Output of Another Aggregation

A subquery in `FROM` creates an intermediate result set for further outer processing. Example finding the average of per-device peak temperatures:

```sql
SELECT
    site,
    AVG(device_peak_temp) AS avg_device_peak
FROM (
    SELECT
        site,
        device_id,
        MAX(temperature_c) AS device_peak_temp
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, device_id
) AS per_device
GROUP BY site
ORDER BY site;
```

The inner query yields one row per device with its peak temperature. The outer query averages those peaks per site. This differs from `AVG(temperature_c)` over all readings: every device contributes one peak value rather than weighting by sample count.

### 6.2. HAVING with Scalar Subquery: Comparing Groups to Overall Median

Example retaining only one-hour windows whose average temperature exceeds the plant-wide 24-hour median:

```sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY DATE_BIN(INTERVAL '1 hour', time)
HAVING AVG(temperature_c) > (
    SELECT MEDIAN(temperature_c)
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
)
ORDER BY hour_start;
```

The inner query returns one median baseline. `HAVING` compares each window's aggregate against that threshold. This is a scalar, non-correlated subquery since the median does not depend on each outer window.

### 6.3. HAVING with Non-Scalar Subquery: Keeping Windows with Alerts

Suppose `machine_events` logs timestamped alert events. Find 15-minute windows containing at least one critical event:

```sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    MAX(temperature_c) AS peak_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY
    DATE_BIN(INTERVAL '15 minutes', time),
    site,
    device_id
HAVING DATE_BIN(INTERVAL '15 minutes', time) IN (
    SELECT DISTINCT
        DATE_BIN(INTERVAL '15 minutes', time)
    FROM machine_events
    WHERE time >= now() - INTERVAL '24 hours'
      AND severity = 'critical'
)
ORDER BY window_start DESC, site, device_id;
```

The inner query returns a single column of window start timestamps that had alerts. `IN` retains sensor groups whose `window_start` is in that set. Because the check only matches window time, if you need to match the exact device/site, include those dimensions in the subquery and condition; do not assume every machine in that 15-minute window relates to the event.

### 6.4. HAVING with Correlated Subquery: Per-Site Baselines

If each plant has a different normal operating level, compare each group against that site's own median:

```sql
SELECT
    DATE_BIN(INTERVAL '1 hour', s.time) AS hour_start,
    s.site,
    AVG(s.temperature_c) AS avg_temp
FROM sensor_readings AS s
WHERE s.time >= now() - INTERVAL '24 hours'
GROUP BY
    DATE_BIN(INTERVAL '1 hour', s.time),
    s.site
HAVING AVG(s.temperature_c) > (
    SELECT MEDIAN(b.temperature_c)
    FROM sensor_readings AS b
    WHERE b.site = s.site
      AND b.time >= now() - INTERVAL '24 hours'
    GROUP BY b.site
)
ORDER BY hour_start DESC, s.site;
```

The subquery references `s.site` from the outer query, so the baseline varies per site. Ensure the subquery returns at most one row per site; `GROUP BY b.site` guarantees that when `site` uniquely identifies a group.

Correlated subqueries express per-group logic concisely, yet can be more expensive than non-correlated subqueries. On large datasets, compare against computing a baseline table once in a CTE and joining it with the aggregated results.

### 6.5. Subquery in SELECT: Attaching a Descriptive Value

Subqueries in `SELECT` only support scalar subqueries. Example adding the description of a critical event at the same timestamp/device:

```sql
SELECT
    s.time,
    s.device_id,
    s.temperature_c,
    (
        SELECT MAX(e.description)
        FROM machine_events AS e
        WHERE e.device_id = s.device_id
          AND e.time = s.time
          AND e.severity = 'critical'
    ) AS alert_description
FROM sensor_readings AS s
WHERE s.time >= now() - INTERVAL '6 hours'
ORDER BY s.time DESC;
```

The inner query returns one description string (or null if no matching event exists). If you need multiple event columns or multiple events per reading, use `JOIN` instead of a scalar subquery.

## 7. Common Table Expressions (CTEs) with WITH

### 7.1. What Is a CTE?

A CTE (common table expression) is a named subquery declared using `WITH` at the top of a SQL statement. CTEs split a large query into meaningful steps, which the main query references like tables:

```sql
WITH recent_readings AS (
    SELECT time, site, device_id, temperature_c
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '1 hour'
)
SELECT *
FROM recent_readings
WHERE temperature_c > 38.0;
```

The name `recent_readings` exists only for the duration of the current SQL statement. A CTE does not create a new measurement/table, write data, or persist after the query finishes.

### 7.2. Multiple CTEs in One WITH Clause

You can declare multiple CTEs separated by commas. Later CTEs can reference earlier CTEs:

```sql
WITH recent AS (
    SELECT time, site, device_id, temperature_c
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
),
device_summary AS (
    SELECT
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        MAX(temperature_c) AS peak_temp,
        COUNT(*) AS samples
    FROM recent
    GROUP BY site, device_id
)
SELECT *
FROM device_summary
WHERE samples >= 10
  AND avg_temp > 38.0
ORDER BY avg_temp DESC;
```

Reading flow:

1. `recent` filters by time and retains only needed columns.
2. `device_summary` aggregates by site and device.
3. The final query filters aggregated groups and sorts.

CTEs separate data filtering, aggregation, and result presentation cleanly. If you need to filter groups by aggregates right inside a CTE, put `HAVING` inside the CTE definition.

### 7.3. Placing HAVING Inside a CTE

Example passing only groups with enough samples to the next analysis step:

```sql
WITH hourly_device AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        MAX(temperature_c) AS peak_temp,
        COUNT(*) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY
        DATE_BIN(INTERVAL '1 hour', time),
        site,
        device_id
    HAVING COUNT(*) >= 5
)
SELECT
    hour_start,
    site,
    device_id,
    avg_temp,
    peak_temp,
    samples
FROM hourly_device
WHERE avg_temp > 38.0
   OR peak_temp > 45.0
ORDER BY hour_start DESC, peak_temp DESC;
```

Here `HAVING COUNT(*) >= 5` filters groups during aggregation. `WHERE avg_temp > 38.0 OR peak_temp > 45.0` in the outer query filters columns already computed by the CTE. The outer query avoids repeating aggregate expressions.

### 7.4. CTEs Instead of Repeated Correlated Subqueries

Suppose you want to compare each site's hourly average against that site's baseline median. You can compute the baseline once in a CTE and join it with hourly results:

```sql
WITH site_baseline AS (
    SELECT
        site,
        MEDIAN(temperature_c) AS baseline_temp
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '48 hours'
    GROUP BY site
),
hourly_metrics AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        site,
        AVG(temperature_c) AS avg_temp,
        COUNT(*) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY
        DATE_BIN(INTERVAL '1 hour', time),
        site
    HAVING COUNT(*) >= 5
)
SELECT
    h.hour_start,
    h.site,
    h.avg_temp,
    b.baseline_temp,
    h.samples
FROM hourly_metrics AS h
INNER JOIN site_baseline AS b
    ON h.site = b.site
WHERE h.avg_temp > b.baseline_temp
ORDER BY h.hour_start DESC, h.site;
```

Each CTE has a clear responsibility:

- `site_baseline` computes one median threshold per site over 48 hours.
- `hourly_metrics` computes hourly stats over 24 hours and keeps only groups with at least five samples.
- The final query joins on `site` and compares the two computed values.

This approach can be easier to optimize and read than a correlated subquery when the same baseline applies to many groups. However, CTEs are not guaranteed to be cached or materialized as physical tables; the SQL optimizer chooses the execution plan. Benchmark queries on real data and inspect plans if needed.

### 7.5. CTEs vs. FROM Subqueries: Choosing for Clarity

Both forms express the same logic:

```sql
-- Using a subquery in FROM
SELECT site, AVG(avg_temp) AS mean_hourly_temp
FROM (
    SELECT
        site,
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        AVG(temperature_c) AS avg_temp
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, DATE_BIN(INTERVAL '1 hour', time)
) AS hourly
GROUP BY site;
```

```sql
-- Using a CTE to name the intermediate step
WITH hourly AS (
    SELECT
        site,
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        AVG(temperature_c) AS avg_temp
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, DATE_BIN(INTERVAL '1 hour', time)
)
SELECT site, AVG(avg_temp) AS mean_hourly_temp
FROM hourly
GROUP BY site;
```

Choose a subquery when there is a single short intermediate step used in one place. Choose a CTE when the intermediate step carries a business name, is reused, or the query has multiple layers that benefit from reading top-down.

## 8. Choosing Between HAVING, Subquery, CTE, and JOIN

These techniques combine well, yet each solves a distinct kind of problem:

| Need | Suitable Tool | Example |
| --- | --- | --- |
| Filter individual readings before aggregation | `WHERE` | Read only 24 hours, production site, non-null field |
| Filter groups based on aggregate results | `HAVING` | Keep only devices with `AVG(temp) > 38` |
| Compare against a single reference value | Scalar subquery | Measurements higher than global `AVG(temp)` |
| Check whether a value belongs to a set | `IN` + non-scalar subquery | Devices in list having critical events |
| Check presence/absence of related rows | `EXISTS` / `NOT EXISTS` | Whether an event exists for same device/time |
| Compute intermediate table for further aggregation | Subquery in `FROM` or CTE | Per-device peak then average by site |
| Split a long query into named steps | CTE in `WITH` | Filter readings → compute hourly metrics → apply thresholds |
| Retrieve extra columns from a related table | `JOIN` | Return event description, severity, or metadata alongside readings |

### 8.1. When Can a Subquery Replace a JOIN?

When you only need to test whether **at least one related row exists**, `EXISTS` often expresses intent more cleanly than a join:

```sql
SELECT r.time, r.device_id, r.temperature_c
FROM sensor_readings AS r
WHERE r.time >= now() - INTERVAL '6 hours'
  AND EXISTS (
      SELECT 1
      FROM machine_events AS e
      WHERE e.device_id = r.device_id
        AND e.severity = 'critical'
  );
```

A direct join can duplicate measurement rows if a device has multiple events. `EXISTS` checks only for a match, so it will not multiply outer rows when multiple events match.

### 8.2. When Should You Use a JOIN?

When you need to return columns from the events table—such as `description`, `severity`, `acknowledged`—use JOIN:

```sql
SELECT
    r.time,
    r.device_id,
    r.temperature_c,
    e.severity,
    e.description
FROM sensor_readings AS r
INNER JOIN machine_events AS e
    ON e.device_id = r.device_id
   AND e.time = r.time
WHERE r.time >= now() - INTERVAL '6 hours'
  AND e.severity = 'critical'
ORDER BY r.time DESC;
```

If one reading matches multiple events, the query returns multiple rows for that reading. Decide whether to aggregate events, pick the latest event, or retain all events; never add `DISTINCT` merely to hide unexplained row multiplication.

### 8.3. HAVING and WHERE in Queries with Subqueries

Place predicates at the appropriate stage:

- Conditions bounding input rows for either outer or inner queries: `WHERE`.
- Conditions on per-group aggregates: `HAVING`.
- Conditions referencing a threshold computed by another query: subquery in `WHERE` or `HAVING` depending on whether the threshold applies per row or per group.

For example, if the threshold is the plant-wide median, a scalar subquery fits in `HAVING`. If the threshold is each site's own median, a correlated subquery or baseline CTE + JOIN models that relationship.

## 9. Performance and Practical Limits

### 9.1. Push Time Ranges and Selective Filters Down Early

Time-series tables often hold massive point counts. Place conditions on `time` in every data-reading branch:

```sql
WHERE time >= now() - INTERVAL '24 hours'
  AND time < now()
```

If the outer query has a time range while an inner subquery scans all history, the subquery may still process huge volumes of data. Widen the range only when the business baseline genuinely requires a longer span.

### 9.2. Select Only Needed Columns

Avoid `SELECT *` in subqueries when the outer query needs only a key or an aggregate. Example:

```sql
-- Compact: returns one column for IN
SELECT DISTINCT device_id
FROM machine_events
WHERE time >= now() - INTERVAL '24 hours'
  AND severity = 'critical';
```

Subqueries used with `IN` must return one column; selecting unused columns breaks the query or adds unnecessary overhead.

### 9.3. Consider Correlated Subquery Cost

Correlated subqueries reference outer queries and often evaluate against outer rows. InfluxDB documentation notes they typically perform worse than non-correlated subqueries. If you need baselines across many sites/devices, try:

1. Compute baselines per key once in a CTE.
2. Aggregate measurement data by the same key.
3. JOIN the two results on the key.

Then compare against the correlated subquery over the same time range and data. No single pattern is universally fastest across every cardinality and version.

### 9.4. Avoid Repeating Aggregates

If the same complex aggregate appears multiple times, consider placing it in a CTE:

```sql
WITH device_stats AS (
    SELECT
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        MAX(temperature_c) AS peak_temp,
        COUNT(*) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, device_id
)
SELECT *
FROM device_stats
WHERE samples >= 10
  AND avg_temp > 38
  AND peak_temp > 45;
```

CTEs improve readability and reduce repetition in query source. They do not guarantee aggregates are computed only once or physically cached; rely on execution plans and actual measurements.

### 9.5. Preserve Grain and Prevent Row Multiplication

Before choosing a subquery or join, identify the result grain: is one row one measurement point, one device per hour, or one device per day? If the outer query has one row per device while a subquery/join yields multiple rows per device, results can multiply.

Control techniques:

- Use `DISTINCT` in key-list subqueries when duplicate keys should be collapsed.
- Use `GROUP BY` to align data to the target grain before joining.
- Use `EXISTS` when only testing existence rather than returning related rows.
- Check row counts before and after each step; never tack `DISTINCT` onto the end without understanding why duplicates occurred.

### 9.6. Time-Range Limits and InfluxDB 3 Products

InfluxDB 3 Core currently limits queries to approximately **72 hours** for recent or historical data to maintain performance. Limits and query configurations can vary across Core, Enterprise, and Cloud services. If a baseline query requires longer spans, check your deployment's exact product, version, and time-range documentation before designing it.

## 10. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `WHERE AVG(temp) > 38` fails | Aggregate placed at row-filtering stage | Move aggregate condition to `HAVING` |
| `HAVING` keeps no groups | Threshold, time range, or aggregate differs from expectations | Check group counts and aggregate values before adding HAVING |
| Scalar subquery reports multiple rows | Inner query does not actually produce a single value | Add aggregate, filter to unique key, or switch to `IN`/`EXISTS` |
| Subquery in `IN` reports wrong column count | Inner query returns more than one column | SELECT only the comparison key column |
| `NOT IN` unexpectedly returns empty | Sub-set contains `NULL` | Use `NOT EXISTS` or filter nulls inside the inner query |
| Correlated subquery cannot find outer column | Wrong alias or scope reference | Alias the outer table and reference via that alias inside |
| CTE name not found | Wrong declaration order or misspelled CTE | Declare CTE before referencing it; check spelling |
| CTE returns unexpected numbers | Filtering in the wrong step or aggregating before filtering | Check WHERE inside CTE, GROUP BY, and HAVING |
| Join multiplies results | One key matches multiple rows in related table | Verify grain, aggregate/deduplicate, or use EXISTS |
| Slow query | Wide time range, correlated subquery, or re-scanning data | Bound time, project columns early, try baseline CTE and re-measure |

### 10.1. Debugging Workflow

1. Run the inner query standalone to verify whether it returns one value, one column of many rows, or multiple columns.
2. Confirm scalar subqueries genuinely return at most one row.
3. For `IN`/`NOT IN`, inspect returned columns and check for nulls.
4. For correlated subqueries, verify outer aliases are referenced properly and join keys are complete.
5. For `HAVING`, run the same `SELECT`/`GROUP BY` without `HAVING` to inspect pre-filter aggregates.
6. For CTEs, run each CTE standalone (replacing the outer query with `SELECT * FROM cte_name`) to verify each stage.
7. Compare row counts and time ranges across steps to locate where rows are dropped or multiplied.

## 11. Lab: Aggregating Temperatures and Cross-Checking Alerts

This lab assumes InfluxDB 3 Core with a database containing two tables:

- `sensor_readings`: `time`, `site`, `device_id`, `temperature_c`.
- `machine_events`: `time`, `site`, `device_id`, `severity`, `description`.

Table/column names are illustrative; adjust to your actual schema. Use short time ranges within your deployment's limits. All commands below are read-only.

### Step 1 — Filter Input Rows

```sql
SELECT time, site, device_id, temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
  AND temperature_c IS NOT NULL
LIMIT 20;
```

Confirm data exists in the time range, check null values, and verify identifying tags.

### Step 2 — Aggregate and HAVING

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    COUNT(temperature_c) AS samples,
    MAX(temperature_c) AS peak_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY site, device_id
HAVING AVG(temperature_c) > 38
   AND COUNT(temperature_c) >= 5
ORDER BY avg_temp DESC;
```

Compare results against putting row-level conditions in `WHERE`. Explain why the two are not equivalent.

### Step 3 — Scalar Subquery

```sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
  AND temperature_c > (
      SELECT AVG(temperature_c)
      FROM sensor_readings
      WHERE time >= now() - INTERVAL '6 hours'
  );
```

Record the average returned by the inner query and explain how it acts as a threshold.

### Step 4 — IN and EXISTS

```sql
SELECT DISTINCT device_id
FROM sensor_readings
WHERE device_id IN (
    SELECT device_id
    FROM machine_events
    WHERE time >= now() - INTERVAL '6 hours'
      AND severity = 'critical'
);
```

Try rewriting with `EXISTS` correlated on device_id. Compare results and explain the difference in expressiveness.

### Step 5 — Multi-Step CTE

```sql
WITH device_hourly AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        MAX(temperature_c) AS peak_temp,
        COUNT(*) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '6 hours'
    GROUP BY
        DATE_BIN(INTERVAL '1 hour', time),
        site,
        device_id
    HAVING COUNT(*) >= 3
),
alert_hours AS (
    SELECT *
    FROM device_hourly
    WHERE avg_temp > 38
       OR peak_temp > 45
)
SELECT *
FROM alert_hours
ORDER BY hour_start DESC, site, device_id;
```

Explain the role of each CTE, row counts after each stage, and why `HAVING` lives inside `device_hourly` while `WHERE` lives in `alert_hours`.

### Step 6 — Extension Exercises

1. Replace the global threshold with per-site median using a correlated subquery.
2. Rewrite it using a `site_baseline` CTE and JOIN.
3. Find high-temperature readings lacking a critical event for the same device/timestamp using `NOT EXISTS`.
4. Intentionally make a scalar subquery return multiple rows; observe the error and fix it.
5. Add a null value to a test key column and compare `NOT IN` vs. `NOT EXISTS`.
6. Measure runtime of the correlated subquery versus the baseline CTE over the same data span.

## 12. Differences Across InfluxDB 3 SQL, InfluxQL, and Flux

### 12.1. SQL in InfluxDB 3

InfluxDB 3 Core SQL is built on Apache Arrow DataFusion and supports relational query constructs including `HAVING`, subqueries, `WITH`/CTEs, JOIN, UNION, and window functions. Examples in this lesson use InfluxDB 3 SQL syntax.

### 12.2. InfluxQL Is Not Full SQL

InfluxQL is a SQL-like language for InfluxDB 1.x and compatibility APIs. InfluxQL **does not support the `HAVING` clause**; you can use a subquery in `FROM` to produce intermediate aggregate results and filter them in an outer query for similar behavior. Do not copy SQL `HAVING` examples verbatim into InfluxQL.

### 12.3. Flux Belongs to InfluxDB 2.x

Flux is a pipeline language used in InfluxDB 2.x with a stream-of-tables model and functions like `filter()`, `group()`, `aggregateWindow()`. Flux is not SQL syntax and is not officially supported on InfluxDB 3 products. When working with InfluxDB 3, use SQL or InfluxQL as supported by your product.

### 12.4. Verify Exact Product and Version

InfluxDB 3 Core, Enterprise, and Cloud services share the SQL direction but may differ in time-range limits, APIs, permissions, and configuration. Before shipping queries to dashboards/applications:

- Verify the server engine and version.
- Check the SQL reference for the exact product.
- Verify supported time ranges.
- Test sub-queries in the target environment's query editor/CLI.
- Measure runtime and returned row counts on representative data.

## 13. Official Documentation for Verification

1. [InfluxDB 3 Core — HAVING clause](https://docs.influxdata.com/influxdb3/core/reference/sql/having/): HAVING placement after GROUP BY, before ORDER BY, and differences from WHERE.
2. [InfluxDB 3 Core — Subqueries](https://docs.influxdata.com/influxdb3/core/reference/sql/subqueries/): subqueries in SELECT/FROM/WHERE/HAVING; scalar, non-scalar, correlated, and non-correlated.
3. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): SELECT, GROUP BY, HAVING, WITH, aggregates, and clause syntax.
4. [InfluxDB 3 Core — Basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): reading data with SQL and query time limits.
5. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL, InfluxQL, and differences from Flux.
6. [InfluxDB 3 Core — InfluxQL subqueries](https://docs.influxdata.com/influxdb3/core/reference/influxql/subqueries/): using subqueries in InfluxQL when HAVING is unavailable.

**Remember:** `WHERE` filters rows before aggregation; `HAVING` filters groups after aggregation. Scalar subqueries return a single value; non-scalar subqueries work with `IN`/`EXISTS` according to column count and operator rules. Correlated subqueries reference outer rows and can be costlier. CTEs in `WITH` name intermediate query steps, making SQL easier to read and debug. Bound time ranges, preserve grain, watch for NULLs, and verify syntax on the exact InfluxDB 3 product you are running.
