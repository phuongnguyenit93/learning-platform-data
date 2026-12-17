# ORDER BY, LIMIT, SLIMIT, and Distinguishing Points from Series

> **Chapter:** InfluxQL  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Understanding how InfluxQL sorts points by time, limits points and series in results, paginates with OFFSET/SOFFSET, and accurately distinguishes **points** from **series** to avoid misreading output when a measurement has multiple tag sets.

## 1. The Problem: Fetching the Latest Data Without Cutting Off Series

A server cluster has measurement `cpu`. Each host has multiple logical CPUs, and each measurement point contains fields such as `usage_user` and `usage_idle`. A dashboard wants the 5 most recent measurements per host/CPU to show current status.

A query like:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
LIMIT 5
```

does not mean "return the 5 newest rows across the entire measurement." InfluxQL organizes output by **series**. If the measurement has multiple tag sets, `LIMIT 5` caps points within each series; the query may return more than 5 rows in total. To get the newest points, sort in descending time order:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 5
```

To also cap the number of series, use `SLIMIT`. These are two independent axes:

- `LIMIT` limits the number of **points** returned per series.
- `SLIMIT` limits the number of **series** returned.

To use both clauses correctly, you must first understand how points and series differ.

## 2. Distinguishing Points and Series

### 2.1. A Point Is One Write at One Timestamp

A point in InfluxDB consists of a measurement, tag set, timestamp, and one or more field key/value pairs.

```text
cpu,host=app-01,cpu=cpu-total usage_user=21.4,usage_idle=78.6 1760000000000000000
cpu,host=app-01,cpu=cpu-total usage_user=24.1,usage_idle=75.9 1760000010000000000
cpu,host=app-02,cpu=cpu-total usage_user=18.0,usage_idle=82.0 1760000000000000000
```

There are three points in this example:

1. Host `app-01` at the first timestamp.
2. Host `app-01` at the second timestamp.
3. Host `app-02` at the first timestamp.

The first two points share the same measurement and tag set but have different timestamps. The third point has a different tag set and therefore belongs to a different series.

### 2.2. A Series Is Identified by Measurement and Tag Set

A **series key** is the combination of a measurement and its full tag key/value set. Timestamps and field values are not part of the series key.

| Measurement | Tag set | Timestamp | Field set | Series |
|---|---|---|---|---|
| `cpu` | `host=app-01,cpu=cpu-total` | T1 | user=21.4, idle=78.6 | A |
| `cpu` | `host=app-01,cpu=cpu-total` | T2 | user=24.1, idle=75.9 | A |
| `cpu` | `host=app-02,cpu=cpu-total` | T1 | user=18.0, idle=82.0 | B |

Three points form only **two series**. Series A contains two points; series B has one point.

A single series can hold multiple field keys. `usage_user` and `usage_idle` are two fields within the same series's points; they do not create two separate series.

### 2.3. Changing the Tag Set Changes the Series

For measurement `cpu`:

- `host=app-01,cpu=cpu-total` is one tag set.
- `host=app-01,cpu=cpu0` is a different tag set.
- `host=app-02,cpu=cpu-total` is a different tag set.

If the `host` or `cpu` tag value changes, the data belongs to a different series. If only the timestamp or field value changes, it still belongs to the same series.

```mermaid
flowchart TD
    M["Measurement: cpu"] --> A["Tag set A: host=app-01, cpu=cpu-total"]
    M --> B["Tag set B: host=app-01, cpu=cpu0"]
    M --> C["Tag set C: host=app-02, cpu=cpu-total"]
    A --> A1["Point at T1"]
    A --> A2["Point at T2"]
    A --> A3["Point at T3"]
    B --> B1["Point at T1"]
    C --> C1["Point at T1"]
```

Therefore, point count answers how many measurements/records are returned; series count answers how many measurement + tag-set combinations participate in the result. Do not use these two terms interchangeably. This is the foundation for understanding `LIMIT` and `SLIMIT`.

## 3. ORDER BY: Sorting by Time

### 3.1. Default Order Is Ascending Time

In InfluxQL, `SELECT` output defaults to ascending `time` order within each series. Older points appear first, newer points appear later.

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= now() - 30m
  AND "site" = 'hn_plant'
LIMIT 10
```

This query returns points in the default time order, from oldest to newest within the selected scope. If a dashboard needs newest points first, specify:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= now() - 30m
  AND "site" = 'hn_plant'
ORDER BY time DESC
LIMIT 10
```

`DESC` is descending: newer timestamps come first. `ASC` is ascending; you can write `ORDER BY time ASC` explicitly, which is also the default.

### 3.2. ORDER BY Sorts Only by time

InfluxQL supports sorting by `time`, not arbitrarily by tags or fields:

```sql
-- VALID: sort by timestamp
SELECT "temperature_c"
FROM "environment"
ORDER BY time DESC;

-- NOT SUPPORTED as a general ORDER BY:
SELECT "temperature_c"
FROM "environment"
ORDER BY "temperature_c" DESC;

-- NOT SUPPORTED:
SELECT "temperature_c"
FROM "environment"
ORDER BY "site" ASC;
```

If you need to rank devices by temperature, use an appropriate InfluxQL function/aggregate or fetch a bounded dataset and sort in the application. Do not assume InfluxQL's `ORDER BY` has full relational SQL capabilities.

### 3.3. ORDER BY Applies Within Each Series

A measurement can have many series. `ORDER BY time DESC` sorts points by time within each series. Do not assume points from all hosts are merged into one global list and sorted solely by time.

For example, with two series A and B:

```text
Series A (host=app-01): T1, T2, T3
Series B (host=app-02): T1, T2, T3
```

With `ORDER BY time DESC`, point order inside each series is `T3, T2, T1`. Client output displays series in groups; group order is not a mechanism for ranking hosts by latest timestamp. If an application needs a globally time-ordered table, understand the series result structure and merge/sort client-side after bounding data appropriately.

### 3.4. Combining ORDER BY with a Time Range

To avoid scanning unnecessary data, always bound the time range:

```sql
SELECT "usage_user", "usage_system"
FROM "cpu"
WHERE time >= now() - 15m
  AND time < now()
ORDER BY time DESC
LIMIT 6;
```

The `time` condition defines which data span participates in the query. `ORDER BY time DESC` sets point ordering within that span. `LIMIT 6` caps points per series and does not replace the time filter.

## 4. LIMIT and OFFSET: Limiting or Skipping Points

### 4.1. LIMIT Caps Points Within Each Series

Syntax:

```sql
SELECT_clause
FROM_clause
[WHERE_clause]
[GROUP_BY_clause]
[ORDER_BY_clause]
LIMIT <N>
```

`N` is a non-negative integer specifying the maximum number of points returned for **each series** in the result. If the query has one series, the output has at most N points. If the query spans multiple series, total rows can exceed N.

Example:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 3;
```

Suppose the query matches four series: `app-01/cpu-total`, `app-01/cpu0`, `app-02/cpu-total`, and `app-03/cpu-total`, each having at least three points in the time range:

| Series | Max points |
|---|---:|
| app-01 / cpu-total | 3 |
| app-01 / cpu0 | 3 |
| app-02 / cpu-total | 3 |
| app-03 / cpu-total | 3 |
| **Max total** | **12** |

Thus `LIMIT 3` does not mean the query returns at most three rows across the whole measurement. It caps three points per series.

### 4.2. OFFSET Skips Leading Points Within Each Series

Syntax:

```sql
SELECT_clause
FROM_clause
[WHERE_clause]
[GROUP_BY_clause]
[ORDER_BY_clause]
LIMIT <N> OFFSET <M>
```

`OFFSET M` skips M points in the result of **each series**, and then `LIMIT N` retrieves up to the next N points.

Example:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= now() - 1h
ORDER BY time DESC
LIMIT 5 OFFSET 10;
```

For each sensor series, the query skips the 10 newest points in the time range and returns up to the next 5 points. If three series match, you can receive up to 15 points.

Without `ORDER BY time DESC`, OFFSET applies to the default ascending order: skipping the oldest points first rather than the newest.

### 4.3. LIMIT Does Not Replace WHERE

`LIMIT` only caps returned points per series; it does not mean the database reads only N points or needs no time filter. On large datasets, use `WHERE time ...` and tag filters to narrow data before limiting returned points.

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= now() - 1h
  AND time < now()
  AND "site" = 'hn_plant'
ORDER BY time DESC
LIMIT 10;
```

## 5. SLIMIT and SOFFSET: Limiting or Skipping Series

### 5.1. SLIMIT Caps the Number of Series

Syntax:

```sql
SELECT_clause
FROM_clause
[WHERE_clause]
[GROUP_BY_clause]
[ORDER_BY_clause]
SLIMIT <N>
```

`SLIMIT N` limits the number of **series** returned. It does not limit the number of points inside each series.

```sql
SELECT "water_level"
FROM "h2o_feet"
SLIMIT 2;
```

If measurement `h2o_feet` has many `location` tag sets, the query returns at most two matching series. Each series can still contain many points across the time range if `LIMIT` is omitted.

### 5.2. SOFFSET Skips Leading Series

`SOFFSET M` skips the first M series in the result's series set. Combine with `SLIMIT N` to fetch a slice of series:

```sql
SELECT "water_level"
FROM "h2o_feet"
SLIMIT 2 SOFFSET 1;
```

This query skips one series and returns up to the next two series. It does not skip points inside each series. To cap points per series while capping series count, combine with `LIMIT`:

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE time >= now() - 7d
ORDER BY time DESC
LIMIT 10
SLIMIT 3;
```

The output has at most three series, each with at most ten points in the time range; the theoretical maximum is 30 points if every series has sufficient data.

### 5.3. SLIMIT Is Not Top-N Series

`SLIMIT 5` does not mean "the five busiest devices," "the five newest hosts," or "the five largest tag values." It caps returned series according to the engine/query selection order; InfluxQL provides no `ORDER BY tag` to rank series.

To select a specific set of devices, filter tags explicitly:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND ("device_id" = 's07' OR "device_id" = 's08' OR "device_id" = 's09')
ORDER BY time DESC
LIMIT 5;
```

Do not use `SLIMIT` as a substitute for business filter criteria. For dashboards requiring deterministic outputs, filter explicitly by tags and time range first, then use `SLIMIT` only as a protective cap.

## 6. Combining All Four Clauses: LIMIT, OFFSET, SLIMIT, SOFFSET

The four clauses govern two distinct dimensions:

| Clause | Target | Meaning |
|---|---|---|
| `LIMIT N` | Points | Return at most N points per series |
| `OFFSET M` | Points | Skip the first M points in each series |
| `SLIMIT N` | Series | Return at most N series |
| `SOFFSET M` | Series | Skip the first M series |

Complete example:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 2h
  AND time < now()
ORDER BY time DESC
LIMIT 20 OFFSET 10
SLIMIT 5 SOFFSET 2;
```

Interpretation:

1. Select `cpu` measurement data over the last two hours.
2. Sort points by descending timestamp within each series.
3. Skip the first 10 points of each series.
4. Take up to the next 20 points for each series.
5. Skip the first two series in the result set.
6. Return up to the next five series.

If all five series have enough points, the maximum point count is 100. Do not multiply by `SOFFSET`; `SOFFSET` only skips series.

```mermaid
flowchart TD
    A["Measurement dataset after WHERE"] --> B["Group by series"]
    B --> C["Sort points by time within each series"]
    C --> D["OFFSET: skip M points"]
    D --> E["LIMIT: take at most N points/series"]
    E --> F["SOFFSET: skip M series"]
    F --> G["SLIMIT: take at most N series"]
    G --> H["Query result"]
```

This diagram helps visualize the two point/series axes; actual internal execution order depends on the query plan and how the engine materializes results. Rely on each clause's definition to understand limits rather than treating the diagram as a guarantee of physical order or tag-set ordering.

## 7. GROUP BY: Points Can Be Raw Samples or Window Aggregates

A query with `GROUP BY time()` computes aggregated values per time window. Each time bucket's result is returned as one output point per series/group.

```sql
SELECT mean("temperature_c")
FROM "environment"
WHERE time >= now() - 24h
GROUP BY time(1h), "site"
ORDER BY time DESC
LIMIT 12
SLIMIT 3;
```

Explanation:

- `mean("temperature_c")` computes the average inside each window.
- `GROUP BY time(1h)` splits time into one-hour windows.
- `"site"` maintains groups per site.
- `ORDER BY time DESC` orders newer windows first within each series/group.
- `LIMIT 12` caps up to 12 aggregated points per result series.
- `SLIMIT 3` caps up to three result series.

Here each returned "point" is an **aggregated point** (one mean value at a time bucket), not an original raw point. Hence `LIMIT 12` can represent up to 12 hourly buckets per series, not merely 12 initial sensor readings.

### 7.1. GROUP BY Time Span and Bucket Count

Querying 24 hours with `time(1h)` yields at most roughly 24 one-hour windows in scope, depending on window boundaries, WHERE conditions, timezone/offset, and actual data. `LIMIT 12` picks at most 12 aggregated points per series. With DESC, those are the newer aggregated points in result order.

Do not assume a query always returns all 24 buckets. If a bucket has no data, output depends on the aggregation function and `fill()`. `LIMIT` does not synthesize empty buckets.

### 7.2. Selectors and Aggregates

Selector functions such as `last()`, `first()`, `max()`, `min()` and aggregates such as `mean()`, `sum()`, `count()` alter how output points are produced. `LIMIT` applies to the query's output points, not to how many raw points the engine reads to compute the aggregate.

For example, `SELECT last("temperature_c") FROM "environment" GROUP BY "site"` returns one latest value per group/site; adding `SLIMIT 3` caps the number of series/groups returned. To fetch multiple recent raw measurements, query the field directly with `ORDER BY time DESC LIMIT N` rather than `last()`.

## 8. Hands-On Examples with h2o_feet Data

The sample measurement `h2o_feet` typically has tag `location` and field `water_level`. It is widely used in InfluxDB documentation to illustrate series-based queries.

### 8.1. Inspect Existing Series

```sql
SHOW SERIES FROM "h2o_feet";
```

Each series corresponds to a measurement and tag-set combination. If only tag `location` exists with two values, there may be two series; actual datasets may have more tags or differences depending on the loaded version.

### 8.2. Fetch the Five Latest Points for One Location

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
ORDER BY time DESC
LIMIT 5;
```

Because the tag filter restricts location, the query typically targets one matching series. `LIMIT 5` then returns up to five points in that series.

### 8.3. Fetch the First Five Points in a Time Range

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
  AND time >= '2019-08-18T00:00:00Z'
  AND time < '2019-08-19T00:00:00Z'
LIMIT 5;
```

Without `ORDER BY time DESC`, the default order is ascending; the query returns up to the five earliest points in the time range for that series.

### 8.4. Limit Series and Points Simultaneously

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE time >= now() - 30d
ORDER BY time DESC
LIMIT 4
SLIMIT 2;
```

The output has at most two series, each with at most four points. If the measurement has only one series in scope, output has one series; if a series has fewer than four points, that series returns fewer than four rows.

### 8.5. Use SOFFSET to Inspect the Next Group of Series

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE time >= now() - 30d
SLIMIT 2 SOFFSET 2;
```

The query skips two series and fetches up to the next two series. This is handy for exploring results in a lab, but should not be used as stable API pagination for dashboards while data/series change.

## 9. Result Pagination and the Limits of OFFSET

### 9.1. OFFSET Is Simple to Understand, but Pages Can Drift

Suppose a dashboard fetches page 1:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= now() - 1h
ORDER BY time DESC
LIMIT 10 OFFSET 0;
```

Page 2:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= now() - 1h
ORDER BY time DESC
LIMIT 10 OFFSET 10;
```

If new points are written between the two requests, point positions in DESC order shift. Page 2 may repeat some points from page 1 or skip points depending on how data changed. This is a classic issue with offset pagination on continuously ingested data.

### 9.2. Pin a Fixed Time Range

To reduce drift, capture a fixed upper timestamp at the start of the pagination session:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T09:00:00Z'
ORDER BY time DESC
LIMIT 10 OFFSET 0;
```

The next page reuses that exact time range with `OFFSET 10`. This keeps the data span more stable once points inside the range have finished arriving, though it can still change if late data arrives, points are overwritten, or retention deletes old points.

### 9.3. Timestamp-Based Cursor

For a single specific series, you can use the last point's timestamp from the previous page as a cursor:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND "device_id" = 's07'
  AND time < '2026-12-07T08:42:10Z'
ORDER BY time DESC
LIMIT 10;
```

This avoids skipping large numbers of points. However, if multiple points in the same series share identical timestamps or the query covers multiple series, filtering by timestamp alone can skip boundary points sharing that timestamp. InfluxQL only sorts by time and supports no arbitrary tie-breaker by tag/field; applications must choose time precision/identity and an appropriate pagination strategy.

**Recommendation:** for live dashboards, usually query only the most recent time range with a small LIMIT. For large exports, partition by fixed time windows, store checkpoints, and process window-by-window rather than using huge OFFSETs as an unbounded scan mechanism.

### 9.4. SOFFSET Is Not a Series Cursor

`SOFFSET` skips a number of series in the result set; InfluxQL has no `ORDER BY tag` letting applications order series by name, activity, or timestamp. As the series set changes, series pages can drift. If you need a specific list of devices, filter tags explicitly or fetch series metadata separately and query each group as needed.

## 10. Common Misconceptions

| Misconception | Reality |
|---|---|
| `LIMIT 5` returns at most 5 rows for the whole query | Caps at most 5 points **per series** |
| `SLIMIT 5` returns 5 points | Caps at most 5 **series** |
| A series is a point | A series is measurement + tag set; contains many points over time |
| Field keys create separate series | Field keys are not part of the series key |
| `ORDER BY time DESC` merges all series into one global list | Sorts points by time within each series |
| No ORDER BY means newest first | Default is ascending time |
| `ORDER BY "temperature" DESC` is supported like SQL | InfluxQL only supports ORDER BY time |
| `OFFSET 10` skips 10 series | Skips 10 points within each series |
| `SOFFSET 10` skips 10 points | Skips 10 series |
| `LIMIT` replaces a time predicate | LIMIT caps output, WHERE time bounds scanned data |
| `GROUP BY time()` makes LIMIT apply to raw points | LIMIT applies to per-series aggregated output points |
| `SLIMIT` selects the top-N newest devices | No; there is no ORDER BY tag to rank series |
| OFFSET pagination is always stable | New points, backfills, or retention can cause page drift |

## 11. InfluxDB Compatibility and Query Endpoints

InfluxQL occupies different roles across product generations:

| Generation | How InfluxQL is used |
|---|---|
| InfluxDB 1.x | Primary query language; commonly sent over HTTP `/query` or the InfluxQL CLI |
| InfluxDB 2.x OSS | Can use InfluxQL via the v1 compatibility API `/query` with **DBRP mappings**; the v2 `/api/v2/query` API uses Flux |
| InfluxDB 3 Core | Supports InfluxQL via the product's documented protocols/clients, including IOx-specific Flight RPC; check features/version and do not assume v1/2 endpoint equivalence |

In InfluxDB 2.x, DBRP mappings map v1-style database + retention policy calls to the corresponding bucket. If an InfluxQL query fails to find a database or retention policy, check the mapping rather than arbitrarily renaming buckets.

Do not send an InfluxQL statement to OSS 2.x's `/api/v2/query` expecting the Flux parser to recognize it automatically. If you need Flux, write Flux; if you need InfluxQL on 2.x, use the v1 compatibility endpoint and DBRP mapping. On InfluxDB 3, use the published Flight/SQL/InfluxQL interfaces; syntax and feature support can differ from TSM versions.

## 12. Hands-On Practice: Measuring Points and Series via Queries

### 12.1. Preparing Data

Assume measurement `cpu` has three series:

```text
cpu,host=app-01,cpu=cpu-total usage_idle=70.0
cpu,host=app-01,cpu=cpu0 usage_idle=60.0
cpu,host=app-02,cpu=cpu-total usage_idle=80.0
```

Each series is written at least 6 times with distinct timestamps over a time span. The lines above illustrate tag sets only; running the lab requires real timestamps and ingested data in the database.

### 12.2. Query at Most Two Points per Series

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 2;
```

Expectation: at most 2 points per series. With three series and at least two points each, up to six points total.

### 12.3. Query a Single Series

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
  AND "host" = 'app-01'
  AND "cpu" = 'cpu-total'
ORDER BY time DESC
LIMIT 2;
```

Expectation: only series `app-01/cpu-total` is selected, returning at most two points.

### 12.4. Query Two Series, Three Points Each

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 3
SLIMIT 2;
```

Expectation: at most two series, at most three points per series; up to six points total if data permits. Do not assert which specific two series are chosen without a tag filter.

### 12.5. Verify Results

| Query | Max series | Max points per series | Max total points |
|---|---|---|---|
| `LIMIT 2` | Unbounded by SLIMIT | 2 | Depends on series count |
| `SLIMIT 2` | 2 | Unbounded by LIMIT | Depends on points/series |
| `LIMIT 3 SLIMIT 2` | 2 | 3 | 6 |
| `LIMIT 5 OFFSET 10` | Unbounded by SLIMIT | 5 after skipping 10 | Depends on series count |
| `LIMIT 5 SLIMIT 3 SOFFSET 2` | 3 after skipping 2 series | 5 | Up to 15 |

Cross-check actual series counts with `SHOW SERIES FROM "cpu"` or an appropriate discovery tool; data queries and series metadata may differ in scope due to time predicates, tag filters, and permissions.

## 13. Exercises and Solutions

### Exercise 1 — Calculating Maximum Total Points

A measurement has 8 matching series. Query:

```sql
SELECT "value"
FROM "sensor"
WHERE time >= now() - 1d
ORDER BY time DESC
LIMIT 4;
```

**Answer:** at most 4 points per series. If all 8 series have enough data, up to 32 points total. Not 4 points across the whole query.

### Exercise 2 — Distinguishing OFFSET and SOFFSET

Query A:

```sql
SELECT "value" FROM "sensor" LIMIT 10 OFFSET 20;
```

Query B:

```sql
SELECT "value" FROM "sensor" SLIMIT 10 SOFFSET 20;
```

**Answer:** A skips 20 points inside each series and returns up to the next 10 points; B skips 20 series and returns up to the next 10 series. A controls points; B controls series.

### Exercise 3 — Fetching Latest Points per Device

Measurement `environment` has many devices, each forming a series via tag `device_id`. You want the 5 most recent measurements per device.

**Answer:**

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 5;
```

Omit `SLIMIT` if you want all matching devices. If you only want 10 series for testing, add `SLIMIT 10`, but do not treat that as the 10 devices with the highest temperature.

### Exercise 4 — Fetching 12 Hourly Average Buckets

You need the 12 most recent hourly average points per site.

**Answer:**

```sql
SELECT mean("temperature_c")
FROM "environment"
WHERE time >= now() - 24h
GROUP BY time(1h), "site"
ORDER BY time DESC
LIMIT 12;
```

Each returned point is an hourly average bucket for a series/group, not a raw sensor reading.

### Exercise 5 — Paginated Dashboard Duplicating Rows

Page 1 queries `LIMIT 10 OFFSET 0`, and page 2 queries `LIMIT 10 OFFSET 10`. Between the two requests, 3 new points are written.

**Answer:** DESC ordering shifts, so offset page 2 can duplicate or skip points. Pin a fixed time range for the pagination session, consider timestamp cursors for a single series while handling equal-timestamp ties, and for large exports partition by time windows with checkpoints instead of deep OFFSETs.

### Self-Check Questions

1. **What makes up a point?** Measurement, tag set, timestamp, and field set.
2. **What makes up a series key?** Measurement and the entire tag set.
3. **Do field keys create new series?** No.
4. **What is the default ORDER BY direction?** Ascending time.
5. **How to get newest points first?** `ORDER BY time DESC`.
6. **Can ORDER BY sort by field/tag?** No, InfluxQL supports sorting only by time.
7. **What does LIMIT 5 mean with 4 series?** Up to 5 points per series, up to 20 total if data suffices.
8. **What does SLIMIT 3 mean?** Up to 3 series.
9. **How do OFFSET and SOFFSET differ?** OFFSET skips points; SOFFSET skips series.
10. **How does GROUP BY time(1h) change what a returned point means?** Each result point is the aggregated value for a one-hour window.
11. **Does LIMIT replace WHERE time?** No; use a time range to bound scanned data.
12. **Is OFFSET pagination stable while data streams in?** Not guaranteed; use a fixed time range or appropriate cursor.
13. **Does InfluxDB 2.x route Flux and InfluxQL to the same endpoint?** No; Flux goes to `/api/v2/query`, InfluxQL goes to v1-compatible `/query` with a DBRP mapping.
14. **Does SLIMIT pick the top-N series by field?** No; there is no ORDER BY tag/field like relational SQL.

## 14. Official References

- [InfluxDB OSS 1.x — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/).
- [InfluxDB OSS 1.x — LIMIT and SLIMIT clauses](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-limit-and-slimit-clauses).
- [InfluxDB OSS 1.x — ORDER BY time](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-order-by-time-clause).
- [InfluxDB OSS 1.x — Series and series keys](https://docs.influxdata.com/influxdb/v1/concepts/glossary/#series).
- [InfluxDB OSS 2.x — InfluxQL query language](https://docs.influxdata.com/influxdb/v2/reference/syntax/influxql/).
- [InfluxDB OSS 2.x — Query InfluxQL with the v1 compatibility API](https://docs.influxdata.com/influxdb/v2/query-data/influxql/).
- [InfluxDB OSS 2.x — DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/).
- [InfluxDB 3 Core — InfluxQL through Flight RPC](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/).

**Key takeaway:** a **point** is one write at a timestamp with a field set; a **series** is a measurement plus tag set. `ORDER BY time DESC` puts newer points first inside each series; `LIMIT/OFFSET` control point counts within each series; `SLIMIT/SOFFSET` control series counts. Always combine explicit time predicates and tag filters, understand series-grouped output, and avoid relying on OFFSET/SOFFSET as stable pagination over changing data.
