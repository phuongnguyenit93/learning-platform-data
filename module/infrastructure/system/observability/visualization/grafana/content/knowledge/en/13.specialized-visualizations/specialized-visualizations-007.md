# Identifying cases suited for Trend or Candlestick

## 1. Lesson goals and scope

In the **Specialized Visualizations** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, Grafana is used to design dashboards and query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

Not every multi-point numeric dataset belongs on a **Time series**. Some questions have an X axis representing **concurrent user count, batch size, retry count, or target CPU load** rather than time; a **Trend** chart may make more sense. Other questions ask for **opening, highest, lowest, and closing values** within each interval; a **Candlestick** chart can express **Open–High–Low–Close (OHLC)** structure better than an average line.

However, picking the wrong visualization causes valid data to be misread. A Trend chart plotting two concurrency levels can trick viewers into thinking every level in between was tested. A candlestick with a huge high might come from **a single sample**, not sustained load across the whole 5-minute interval. Nor can Candlestick fabricate four OHLC values from an arbitrary metric.

After this lesson, learners can:

1. Distinguish **Trend**, **Candlestick**, **Time series**, **Histogram/Heatmap**, and **Stat/Gauge** by goal and data structure.
2. Identify the proper Trend X axis: an **ordered numeric** variable instead of timestamp, and select/verify matching Y fields.
3. Identify the four **open, high, low, close** fields of Candlestick, timestamps, and window bucketing rules.
4. Design SQL queries and data-preparation steps producing verifiable inputs for both visualizations.
5. Avoid misapplying Candlestick to Prometheus counters, histogram buckets, log counts, or p95 percentiles; know when to use other charts.
6. Use Query Inspector, field mappings, transformations, variables, and dashboard links to verify data before concluding.
7. Explain why Trend or Candlestick fits a performance analysis or incident investigation scenario.

> **Principle:** choose charts by **the question being answered, measurement units, and actual data shape**, never because a chart's name sounds fitting or looks appealing.

## 2. Quick recognition: Trend, Candlestick, or another chart?

| Operator's question | X axis / primary input | Preferred choice | Reason |
| --- | --- | --- | --- |
| “How does p95 latency change as concurrent users increase?” | **Numeric** concurrency | **Trend** | Relationship between outcome and load level; experiment clock time is not the primary explanatory variable. |
| “How does throughput scale with batch size?” | Numeric batch size | **Trend** | Compares quantitative parameter levels. |
| “When did error rate spike over 24 hours?” | Timestamp | **Time series** | Needs real-time chronological progression. |
| “In each 5-minute bucket, what were opening/closing and min/max queue depths?” | Time bucket + four OHLC numbers | **Candlestick** when all four numbers are meaningful | Captures start–end change and range inside each window. |
| “Which pod has the highest CPU at each timestamp?” | Timestamp + series | **Time series**, or **Stat/Table** depending on question | OHLC is unnecessary when comparing current values or lines. |
| “Which range do request durations cluster in?” | Duration bins and counts | **Histogram** | Needs frequency distribution, not sample open/close. |
| “How does latency distribution shift over time?” | Time buckets × latency buckets | **Heatmap** | Needs density across two dimensions. |
| “Which span made a specific request slow?” | Ordered traces/spans | **Trace view** in Tempo | One trace is not natively OHLC. |
| “How many error logs per minute?” | Timestamp + count/rate | **Time series/Bar chart** | Log counts over time lack four OHLC properties. |
| “Has current error rate breached the SLO?” | Single number with threshold | **Stat/Gauge** | One aggregated KPI can be easier to read. |

~~~mermaid
flowchart TD
  A[Question to answer] --> B{Is X time?}
  B -- No --> C{Is X an ordered quantitative numeric variable?}
  C -- Yes --> T[Trend: Y vs numeric X]
  C -- No --> O[Bar chart/Table or Scatter depending on data]
  B -- Yes --> D{Are Open High Low Close present per bucket?}
  D -- Yes --> E{Do all four share the same metric, population, and meaning?}
  E -- Yes --> K[Candlestick: OHLC per time bucket]
  E -- No --> TS[Time series or Table; fix schema first]
  D -- No --> F{Is the goal distribution by bins?}
  F -- Yes --> H[Histogram or Heatmap]
  F -- No --> TS2[Time series/Stat/Logs/Trace view]
~~~

**Note:** Trend does not mean “any trend line”; in **Grafana Trend visualization**, the defining feature is a **non-time X axis**. Candlestick does not mean “any series with Min/Max”; it requires consistently ordered open/close alongside valid high/low fields.

## 3. Trend: showing relationships against a numeric X axis

### 3.1. How Trend differs from Time series

In **Time series**, each point has the form `(timestamp, value)`. The X axis carries chronological meaning: when a sample was taken, a window evaluated, or an event occurred.

In **Trend**, each point has the form `(numeric_x, numeric_y)`. The X axis can be:

- Concurrent users: `1, 5, 10, 20, 40`.
- Batch size: `64, 128, 256, 512`.
- Payload size (KiB): `1, 4, 16, 64`.
- Worker count: `2, 4, 8, 16`.
- Simulated load level (target requests/s): `100, 250, 500, 750`.

Point `(20, 420)` may mean **20 concurrent users → 420 ms p95 latency**, not latency at **20:00**. Always label axis titles and units accurately.

### 3.2. A dataset suited for Trend

Using a **hypothetical** dataset from a checkout service load test:

| Concurrent users | Baseline p95 (ms) | Candidate p95 (ms) |
| ---: | ---: | ---: |
| 1 | 120 | 125 |
| 5 | 150 | 155 |
| 10 | 215 | 230 |
| 20 | 410 | 650 |
| 40 | 980 | 1510 |

Using Trend:

- **X = Concurrent users**, numeric.
- **Y1 = Baseline p95 (ms)**, **Y2 = Candidate p95 (ms)**.
- Points at `20` and `40` show the candidate is notably slower than baseline at high load.
- Differences must be checked against **request count per run, environment config, test duration, and statistical confidence**; line shape alone does not prove the new build is the cause.

~~~text
p95 latency (ms)
1600 |                                        x  Candidate
1200 |                                        
1000 |                                        o  Baseline
 800 |
 600 |                          x
 400 |                          o
 200 | o/x   o/x   o/x
     +------------------------------------------> Concurrent users
       1     5    10     20                   40
~~~

The ASCII diagram only illustrates how to read the plot, **not live system data**.

### 3.3. When is Trend better than Time series?

Trend shines when users want to know:

- **Load-to-latency slope:** does latency grow linearly or jump sharply past a concurrency threshold?
- **Scalability:** how much additional throughput comes from increasing worker count?
- **Parameter impact:** how do different cache sizes affect query latency?
- **Release comparison:** were baseline and candidate tested at the **same X levels**?
- **Saturation point:** load increases while throughput stalls and latency climbs steeply.

If the goal is “when did the system saturate?”, use **Time series** to see timestamps and deployment markers. If the goal is “at what load level does the system saturate?”, **Trend** puts load on the X axis. A strong investigation dashboard may use both, each answering a distinct question.

### 3.4. Trend does not automatically prove causality

Suppose concurrency rose from 10 → 20 right as the database also hit resource contention. Higher candidate numbers might reflect simultaneous conditions. For reliable comparisons:

1. Keep **hardware, namespace/cluster, dataset, request mix, warm-up, and measurement method** identical.
2. Run multiple trials at each X level; store `run_id`, build version, and sample size.
3. Inspect spread (min/max/quantiles per run) instead of plotting only a single mean when noise is high.
4. Never treat connecting lines as proof that intermediate concurrency levels were tested. That is **visual interpolation**, not measured data.
5. For non-linear jumps, add test levels around the inflection point to verify.

## 4. Input data for Trend: X must be a true numeric field

### 4.1. Common data shapes

A **wide table** with one numeric X column and two Y columns:

~~~text
concurrent_users | baseline_p95_ms | candidate_p95_ms
-----------------+-----------------+-----------------
1                | 120             | 125
5                | 150             | 155
10               | 215             | 230
20               | 410             | 650
40               | 980             | 1510
~~~

Typically, Trend lets you choose the numeric column as the **X field**, while other numeric columns form Y lines/series if supported by the plugin/version and field config. X must have **quantitative spacing** so the gaps `1→5` and `20→40` reflect real numeric differences.

**Long table** format:

~~~text
concurrent_users | revision  | p95_ms
-----------------+-----------+-------
1                | baseline  | 120
1                | candidate | 125
5                | baseline  | 150
5                | candidate | 155
...
~~~

With long format, you may need a **transformation** to pivot/organize into wide format, or have the query emit Y fields directly. Do not assume `revision` is a numeric series; it is a category/string. With the wrong frame shape, the panel may draw one merged line or stay blank.

### 4.2. X must be numeric, not a category disguised as a number

Values `1, 2, 4, 8` are integers with valid arithmetic spacing. Labels `small, medium, large` are **not** numeric X values: use a **Bar chart**, Table, or explicit mapping. If version strings `1.2` and `1.10` are parsed as floats, ordering/spacing breaks; use categories or tables instead of Trend.

Similarly, `status_code = 200, 404, 500` are numeric codes without continuous distance semantics. Plotting Trend across status codes implies a nonexistent quantitative relationship. For histogram bins, distinguish bin bounds (numeric X) from **observation counts per bin** (Y) and evaluate Histogram/Heatmap before choosing Trend.

### 4.3. Duplicate, missing, or unsorted X values

| Issue | Consequence | Fix |
| --- | --- | --- |
| Two rows share X = 10 for the same revision | Creates two points at X=10; messy connecting lines | Aggregate per run or plot separate series per trial |
| Candidate lacks X = 20 | Connecting remaining points misleads viewers into assuming X=20 was tested | Keep intentional `null`/missing with a note; never fabricate numbers |
| X is string `"20"` | Trend may fail to recognize numeric X | Cast field type properly in query/transform; verify raw values |
| X shows `0` though no test ran at 0 | Axis starting at 0 does not imply a measurement at 0 | Configure scale/min/max transparently; display measured points |
| Unsorted X: 40, 1, 20, 5 | Lines may zig-zag depending on renderer | `ORDER BY concurrent_users ASC` and confirm panel sorting |
| Two Y fields have different units (ms and req/s) | Shared Y axis makes height comparisons meaningless | Split into two Trend panels or configure clear separate axes/units if supported |

### 4.4. Data from Prometheus and Grafana variables

Prometheus returns **time series**, not automatically a `concurrent_users, p95_ms` numeric table. A label `load_level="20"` is a **string label**, not automatically a numeric X. Queries, recorded metrics, SQL outputs from a test harness, or transformations can produce a numeric X column, provided you verify:

- Each Y value represents **one trial, one load level, or a well-defined aggregation**.
- `run_id`/version stays intact so distinct trials don't accidentally merge.
- Column X is properly cast to numeric.
- Prometheus queries use consistent ranges/time windows across test steps.
- When using `$__interval` or `$__rate_interval`, windows don't bleed from one load stage into another undocumented.

**Never swap the X axis from timestamp to an arbitrary label and call it an accurate load test benchmark** without explaining how every Y value was computed.

## 5. SQL example: generating Trend data from load test results

Suppose a lab PostgreSQL database records one row per request:

~~~sql
-- Illustrative example: never run DDL on production databases.
CREATE TABLE load_test_requests (
  run_id           TEXT NOT NULL,
  revision         TEXT NOT NULL,
  concurrent_users INTEGER NOT NULL,
  observed_at      TIMESTAMPTZ NOT NULL,
  latency_ms       DOUBLE PRECISION NOT NULL
);
~~~

If each `run_id` covers one revision and one load level, requests in that run form one population for p95. The query below computes p95 **per run**, then averages runs sharing the same revision/concurrency as a reference summary. This illustrates run-to-run variability; if request counts vary widely across runs, averaging per-run p95s **is not the pooled p95 across all requests**:

~~~sql
WITH per_run AS (
  SELECT
    run_id,
    revision,
    concurrent_users,
    percentile_cont(0.95) WITHIN GROUP (
      ORDER BY latency_ms
    ) AS p95_ms,
    COUNT(*) AS request_count
  FROM load_test_requests
  WHERE revision IN ('baseline', 'candidate')
    AND latency_ms >= 0
  GROUP BY run_id, revision, concurrent_users
),
per_level AS (
  SELECT
    revision,
    concurrent_users,
    AVG(p95_ms) AS mean_p95_of_runs_ms,
    COUNT(*) AS runs
  FROM per_run
  GROUP BY revision, concurrent_users
)
SELECT
  concurrent_users,
  MAX(mean_p95_of_runs_ms) FILTER (
    WHERE revision = 'baseline'
  ) AS baseline_mean_run_p95_ms,
  MAX(mean_p95_of_runs_ms) FILTER (
    WHERE revision = 'candidate'
  ) AS candidate_mean_run_p95_ms
FROM per_level
GROUP BY concurrent_users
ORDER BY concurrent_users ASC;
~~~

**Reading this query properly:**

- `percentile_cont(0.95)` in PostgreSQL computes the continuous percentile **from raw request durations per run**, not from histogram buckets.
- `AVG(p95_ms)` returns the **mean of per-run p95s**. If you need “p95 across all requests over all runs,” **pool raw requests by revision/concurrency and compute the percentile once** instead of averaging p95s.
- Specify minimum run counts and minimum requests per run for trustworthy results.
- `ORDER BY concurrent_users ASC` enforces X ordering; confirm numeric field types in Query Inspector.

A variant calculating **pooled p95 directly across all raw requests at each X level** (appropriate when requests across runs form one population):

~~~sql
WITH per_level AS (
  SELECT
    concurrent_users,
    revision,
    percentile_cont(0.95) WITHIN GROUP (
      ORDER BY latency_ms
    ) AS pooled_p95_ms
  FROM load_test_requests
  WHERE revision IN ('baseline', 'candidate')
    AND latency_ms >= 0
  GROUP BY concurrent_users, revision
)
SELECT
  concurrent_users,
  MAX(pooled_p95_ms) FILTER (
    WHERE revision = 'baseline'
  ) AS baseline_p95_ms,
  MAX(pooled_p95_ms) FILTER (
    WHERE revision = 'candidate'
  ) AS candidate_p95_ms
FROM per_level
GROUP BY concurrent_users
ORDER BY concurrent_users ASC;
~~~

**Timing note:** while Trend uses a numeric X axis, filtering test execution time still matters. The queries above intentionally omit `$__timeFilter` to avoid slicing a test run in half when someone picks an arbitrary dashboard time range. In live environments, filter by `run_id`, test start/end times, or verified absolute windows to select **complete runs**.

### 5.1. Testing with the sample dataset

Suppose the SQL result matches the five rows in Section 3.2. In Grafana:

1. Select the PostgreSQL data source and a numeric table query format.
2. Verify three fields: numeric `concurrent_users`, numeric `baseline_p95_ms`, numeric `candidate_p95_ms`.
3. Select **Trend** and set X field to `concurrent_users`.
4. Select both Y series and set unit to **milliseconds** (not Percent).
5. Confirm load levels 1, 5, 10, 20, 40 align at their true numeric positions; enable point markers to highlight measured levels.
6. Title it “Checkout p95 latency by concurrent users — baseline vs candidate”.

When a revision has `NULL` because a load level wasn't tested, let the chart render a gap rather than filling `0 ms`. `0` means zero latency, not **missing data**.

## 6. Configuring a Trend panel in Grafana

These steps describe **configuration logic**; button locations and labels depend on Grafana version.

1. On a dashboard, click **Add visualization** or edit an existing panel.
2. Choose a data source and query returning **numeric X, numeric Y** fields.
3. Under visualization type, select **Trend** if available in your deployment.
4. Set **X-axis field** to the quantitative variable (e.g., `concurrent_users`); do not leave it defaulting to timestamp or an unrelated numeric field.
5. Select Y fields/series to display; verify they share the same unit if sharing an axis.
6. Choose linear or logarithmic X scale **only if experiment semantics allow**. For example, exponential concurrency `1..64` can use log scale to space levels evenly, though log axes reject `0` and negative values.
7. Enable **Show points** to distinguish tested levels from drawn connecting segments. Treat lines as visual trend guides, not measurements at every intermediate X.
8. Configure legend, tooltip, Y unit, panel title, and notes on population and trial counts.
9. Check **Query Inspector / Data** for source values, missingness, and labels.
10. Save, reload the dashboard, and verify shape after changing dashboard variables or time ranges if applicable.

**Version note:** do not assume every Trend implementation supports identical Time series options such as stacking, fills, value mappings, multiple axes, or overrides. Inspect the actual options offered by your visualization and verify after saving.

### 6.1. Trend is not automatically best for every numeric X

Data lacking continuous ordered meaning—such as **HTTP status codes**, tenant IDs, or version numbers—even when stored as integers, should not be plotted on Trend just because they are numeric. For categories, **Bar chart** or Table prevents misreading; for two numeric quantities where you want a point cloud without implied line order, consider **XY chart/Scatter** if supported by your Grafana version and goal.

## 7. Cases where Trend should not be used

| Situation | Why Trend misleads | Use instead |
| --- | --- | --- |
| Investigating when errors began after deploy | X is chronological time, not an experiment variable | Time series + annotations |
| A Prometheus metric scraped every 15s | Input is a timestamped time series | Time series, unless explicitly creating a numeric X |
| Request counts by HTTP status 200/404/500 | Codes are categories despite being digits | Bar chart/Table |
| Distribution of 10,000 request durations | Needs frequency/bin counts | Histogram |
| Comparing 2 environments while changing workload, data size, and concurrency simultaneously | Points aren't comparable under identical conditions | Standardize tests, table with metadata, or split groups |
| X has only 1 load level | Not enough points to read a “trend” | Stat/Table |
| Duplicate X values without run identity | Lines connect randomly across trials | Per-run series or documented aggregation |
| X is `pod` label encoded `"0","1"` | Numeric spacing has no pod meaning | Table/Bar chart |
| X is an unscaled percentage | Wrong units/shape make a “pretty” yet false curve | Verify raw values/units/axes first |

## 8. Candlestick: four OHLC values per bucket

### 8.1. What is Candlestick designed to answer?

**Candlestick** traditionally depicts trading prices per session via **Open–High–Low–Close**. In observability, it can also represent a **numeric quantity with sensible state/range within each window**, such as:

- **Queue depth** sampled regularly: window start, peak, trough, and window end.
- **Concurrent sessions** at measurement ticks: opening level, min/max, and closing level.
- **Memory usage** of an instance: start/end values and intra-window range, when sufficiently sampled.
- **Sampled latency metrics** under a stable rule: open/close from first/last sample and high/low across samples in the window; explicitly note this is not raw latency for every request.

Each candle is **a four-part summary of one single variable within a time bucket**. It does not generate “confidence intervals” or “percentiles” on its own.

### 8.2. Defining one candle accurately

Suppose during window `10:00:00 ≤ t < 10:05:00 UTC`, queue depth is measured five times:

| Event time (UTC) | Queue depth |
| --- | ---: |
| 10:00:10 | 12 |
| 10:01:05 | 14 |
| 10:02:30 | 9 |
| 10:03:40 | 18 |
| 10:04:50 | 15 |

Ordered by **ascending timestamp**, we have:

~~~text
Open  = 12  (first sample in bucket, 10:00:10)
High  = 18  (maximum value)
Low   =  9  (minimum value)
Close = 15  (last sample in bucket, 10:04:50)
N     =  5  (sample count in bucket)
~~~

**Four invariant checks:**

~~~text
low <= open <= high
low <= close <= high
low <= high
t_open <= t_close
~~~

These are necessary conditions for valid OHLC data when all samples share the same population and unit. They are not sufficient if sources have clock skew, drop samples improperly, or lose observations.

**When bucketing time**, enforce half-open intervals **[start, end)**: an event exactly at `10:05:00` belongs to the next bucket so it is never counted twice.

### 8.3. Reading the candle body and wicks

~~~text
            High (18)
                │
                │  upper wick
         ┌──────┤
Open 12 ─┤ BODY │   Close 15 > Open 12
Close 15 ┤      │   upward direction in window
         └──────┤
                │
                │  lower wick
             Low (9)
~~~

This text diagram illustrates the four values, not exact renderer geometry. On a real candlestick:

- **Body** spans between Open and Close.
- **Upper wick** connects top of body to High.
- **Lower wick** connects bottom of body to Low.
- If Close > Open, the body typically uses an “up” color; if Close < Open, a “down” color. **Up/down color is a drawing convention**, not automatically “good/bad” for system health.
- For **queue depth**, rising from 12 to 15 may be bad news; for **throughput**, rising may be good news while still requiring error rate and latency checks.
- If Open = Close, the body shrinks to a thin line while High/Low wicks may still extend.

Candlestick gives **four numbers**, not the sequence of movements inside the window. High could happen before Low or after Low; wicks alone cannot tell which came first.

### 8.4. Comparison with Time series and Histogram

- Time series of individual samples preserves **exact timestamp sequence** and variability (if un-downsampled).
- Candlestick summarizes each interval into OHLC, highlighting **range and net start–end change** while hiding intra-bucket details.
- Histogram shows **how many observations fall in each value band**, without chronological Open/Close.
- Heatmap shows **distribution across value and time** when bucketed, without OHLC bodies/wicks.
- If you only have **min/max** without reliable Open/Close, Candlestick may be inappropriate. Never substitute Mean for Open or p95 for High just to “fill four fields.”

## 9. Data conditions for meaningful Candlestick in system observability

### 9.1. Same variable, same unit, same scope

Open, High, Low, and Close must come from the **same measurement**: e.g., `queue_depth` of **one queue**. Mixing Open = request count, High = latency ms, Low = CPU%, Close = error rate is completely nonsensical even though all four are numbers.

When aggregating across pods, clarify whether you are tracking **total service queue depth at each tick** or **per-pod queue depth**. Never take Pod A's value for Open, Pod B's for High, and Pod C's for Close without a unified population aggregation.

### 9.2. Open and Close depend on chronological ordering

“Open” must be the **first observed value** in the interval (or an explicitly documented rule). “Close” must be the **last value**. If a query uses `MIN(value)` for Open and `MAX(value)` for Close, every candle becomes “bullish” or flat, misrepresenting system dynamics.

If samples share identical timestamps, use a deterministic tie-breaker like `sample_id`. If timestamps are unreliable due to clock skew, delayed delivery, or missing event times, Open/Close can be wrong. Agree clearly on **event time, scrape time, or ingestion time**.

### 9.3. High/Low from samples are not continuous true extrema

A Prometheus gauge scraped every 30 seconds can miss a spike occurring between scrapes. High in a candle built from `max(samples)` is only the **max of captured samples**, not the continuous maximum across every microsecond. Especially compared against finer-grained raw traces/logs, differing source sampling can produce different peaks.

### 9.4. Time windows must be consistent with enough useful samples

| Window | Potential issue | Handling |
| --- | --- | --- |
| 1 minute, 60s scrape | Often only 1 sample: O=H=L=C | Fails to show intra-minute range; pick a wider window if suitable |
| 5 minutes, 15s scrape | ~20 samples ideally | Useful with enough samples; still misses sub-15s spikes |
| 1 hour with high volatility | Very wide candle losing sequence | Consider Time series or smaller buckets |
| Empty bucket (0 samples) | No meaningful OHLC exists | Leave No data/missing; never emit four zeros |
| Trailing bucket cut by time range | Open/Close cover only the filtered fragment | Flag partial bucket or use aligned boundaries |

Include **`sample_count`** or a data-quality indicator per candle whenever possible; a candle built from 2 samples is far less reliable than one built from 200 samples when estimating observed range.

## 10. Generating verifiable Candlestick data from SQL

If a data source stores timestamped **raw samples**, SQL can compute OHLC per window. For example, using PostgreSQL `date_bin()` (requires a supporting version, typically PostgreSQL 14+). In live environments, never create tables in production just to practice this lesson.

### 10.1. Sample schema

~~~sql
-- Illustrative schema for a learning environment only.
CREATE TABLE queue_depth_samples (
  sample_id   BIGINT PRIMARY KEY,
  measured_at TIMESTAMPTZ NOT NULL,
  service     TEXT NOT NULL,
  queue_name  TEXT NOT NULL,
  depth       DOUBLE PRECISION NOT NULL
);
~~~

Definition: each row is **one queue depth sample at one timestamp**. `sample_id` breaks ties when two rows share `measured_at`. If the source lacks a reliable secondary order key, define tie handling explicitly before computing Open/Close.

Hypothetical dataset:

~~~text
sample_id | measured_at UTC       | service  | queue_name   | depth
----------+-----------------------+----------+--------------+------
1         | 10:00:10              | checkout | payment-work | 12
2         | 10:01:05              | checkout | payment-work | 14
3         | 10:02:30              | checkout | payment-work |  9
4         | 10:03:40              | checkout | payment-work | 18
5         | 10:04:50              | checkout | payment-work | 15
6         | 10:05:10              | checkout | payment-work | 15
7         | 10:06:00              | checkout | payment-work | 17
8         | 10:07:30              | checkout | payment-work | 13
9         | 10:09:00              | checkout | payment-work | 14
~~~

### 10.2. SQL computing OHLC with deterministic ordering

~~~sql
WITH source_samples AS (
  SELECT
    date_bin(
      INTERVAL '5 minutes',
      measured_at,
      TIMESTAMPTZ '1970-01-01 00:00:00+00'
    ) AS bucket_start,
    measured_at,
    sample_id,
    depth
  FROM queue_depth_samples
  WHERE $__timeFilter(measured_at)
    AND service = 'checkout'
    AND queue_name = 'payment-work'
    AND depth IS NOT NULL
),
ranked AS (
  SELECT
    bucket_start,
    measured_at,
    sample_id,
    depth,
    ROW_NUMBER() OVER (
      PARTITION BY bucket_start
      ORDER BY measured_at ASC, sample_id ASC
    ) AS rn_open,
    ROW_NUMBER() OVER (
      PARTITION BY bucket_start
      ORDER BY measured_at DESC, sample_id DESC
    ) AS rn_close
  FROM source_samples
)
SELECT
  bucket_start AS "time",
  MAX(depth) FILTER (WHERE rn_open = 1) AS "open",
  MAX(depth) AS "high",
  MIN(depth) AS "low",
  MAX(depth) FILTER (WHERE rn_close = 1) AS "close",
  COUNT(*) AS "sample_count"
FROM ranked
GROUP BY bucket_start
ORDER BY "time" ASC;
~~~

**Layer-by-layer explanation:**

1. `date_bin('5 minutes', ...)` snaps timestamps into 5-minute windows aligned to a uniform origin. Example buckets are `10:00:00Z` and `10:05:00Z`.
2. `$__timeFilter(measured_at)` is a **Grafana PostgreSQL macro**; check Generated SQL or Query Inspector to see how it expands for the selected time range.
3. `ROW_NUMBER() ... ASC` picks the earliest sample by `(measured_at, sample_id)` per bucket.
4. `ROW_NUMBER() ... DESC` picks the latest sample by the same reversed order.
5. `MAX(depth)` and `MIN(depth)` compute High/Low over the **exact same samples**.
6. `MAX(depth) FILTER (WHERE rn_open = 1)` extracts the first row's value (`MAX` isn't choosing the largest depth—only one row satisfies `rn_open = 1`). Same for Close.
7. `COUNT(*)` adds sample count to verify whether each bucket had sufficient observations.
8. `ORDER BY "time" ASC` orders candles chronologically.

Expected output on the sample table:

| Time UTC | Open | High | Low | Close | Sample count |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10:00:00 | 12 | 18 | 9 | 15 | 5 |
| 10:05:00 | 15 | 17 | 13 | 14 | 4 |

The table above shows **expected values from simulated data**, not output run on a live database. In Grafana, inspect Query Inspector for field types: `time` as time; `open`, `high`, `low`, `close` as numeric; `sample_count` as numeric.

### 10.3. Important note on time ranges and partial buckets

The query applies `$__timeFilter(measured_at)` **before** bucketing. If the dashboard picks `10:02Z → 10:08Z`:

- The `10:00` bucket sees only samples from `10:02` onward.
- The `10:05` bucket sees only samples up to `10:08`.
- Open/Close and High/Low then describe **filtered fragments**, not full 5-minute buckets.

To compare **complete buckets**, align the time range to bucket boundaries or write a subquery fetching full sample coverage and filtering **`bucket_start`** in an outer query, subject to data source capabilities and permissions. Never assume queries preserve full-bucket meaning across arbitrary dashboard time ranges.

### 10.4. Catching dirty data before rendering

Checks you can run on the SQL output:

~~~sql
WITH candles AS (
  -- Place your OHLC query here; not standalone executable code.
  SELECT
    "time", "open", "high", "low", "close", "sample_count"
  FROM prepared_candles
)
SELECT *
FROM candles
WHERE
  "low" > "high"
  OR "open" < "low"
  OR "open" > "high"
  OR "close" < "low"
  OR "close" > "high"
  OR "sample_count" < 1;
~~~

`prepared_candles` here is a **hypothetical CTE/view name** representing calculated output, not an existing table. The goal is validating **invariants** before mapping Candlestick; do not copy verbatim into a database without an actual CTE/view. If High/Low are negative for queue depth (which cannot be negative), audit the upstream source before rendering.

### 10.5. Do not replace OHLC with unrelated aggregations

The query below is **not valid OHLC**:

~~~sql
SELECT
  AVG(depth) AS "open",
  MAX(depth) AS "high",
  MIN(depth) AS "low",
  percentile_cont(0.95) WITHIN GROUP (
    ORDER BY depth
  ) AS "close"
FROM queue_depth_samples;
~~~

It swaps **Mean** into Open and **p95** into Close. A Candlestick panel may still draw four numbers, yet tell a completely fabricated story. Without real Open/Close, choose a **Min/Max band**, Time series, or summary table (if supported) instead of faking OHLC.

## 11. Configuring a Candlestick panel in Grafana

Current Grafana versions include a **Candlestick** visualization with OHLC field-mapping options. Exact labels for **Open, High, Low, Close**, up/down colors, volume, and mapping controls vary across versions/plugins.

### 11.1. Panel creation workflow

1. On a dashboard, select **Add visualization** and bind your PostgreSQL source (or a source actually returning aggregated OHLC).
2. Run Section 10's query over a range spanning **complete buckets**. Preview in **Table** or Query Inspector first to inspect raw numbers rather than enabling Candlestick immediately.
3. Confirm output contains one time field and four numeric fields sharing one unit, with no duplicate time buckets after grouping.
4. Select **Candlestick**.
5. Locate **field mapping** (auto-detected by name or manual mapping depending on version) and map:
   - Time → `time`
   - Open → `open`
   - High → `high`
   - Low → `low`
   - Close → `close`
6. Check the Y axis. For `queue depth`, use **count/none**, not milliseconds or percent. For latency samples in seconds, choose seconds or scale all four fields identically.
7. Check **Up/Down** colors. When queue depth rises, an “up” candle means backlog is growing (**worse**), whereas financial green usually implies positive news. Adjust colors/wording where supported and explain in the panel description.
8. If the panel supports an accompanying **volume** field, bind only a meaningful column like `sample_count`, explicitly noting it is **sample count**, not “request count” or business volume.
9. Inspect each candle's tooltip: exact Open/High/Low/Close, bucket timestamp, sample count, and missing-data handling.
10. Save and reload the dashboard to verify field mappings and overrides persist.

**Never rely blindly on auto field mapping.** If columns are named `first`, `last`, `min`, `max`, the panel may fail to match them as expected; map fields explicitly or alias in SQL, then verify via tooltip.

### 11.2. Sample count and candle “reliability”

Some configurations display `sample_count` in a secondary view or tooltip. Otherwise keep a companion **Table/Stat** nearby:

~~~text
Candle A:  Open=12 High=18 Low=9 Close=15 | 5 samples
Candle B:  Open=15 High=17 Low=13 Close=14 | 4 samples
~~~

Never assume the second candle is more stable just because its body is short. It could simply have fewer samples or have missed a spike between scrapes. When data drops out, show No data/Partial rather than drawing “zero candles” to hide gaps.

### 11.3. Up/down colors are not alert thresholds

Candlestick separates **Close ≥ Open** from **Close < Open**, whereas true alerting needs a **business condition**: e.g., backlog > 100 items for over 10 minutes, or error rate above 2%. A financial “green candle” does not mean the system is healthy; authors must document metric polarity and configure independent alerting as needed.

For metrics governed by fixed thresholds, Time series + threshold lines or Stat/Gauge sometimes communicate alerts more clearly, while Candlestick focuses on intra-window range and net movement.

## 12. Candlestick in observability: valid vs invalid uses

### 12.1. Prometheus gauges: usable when OHLC is cleanly defined

Suppose Prometheus scrapes `queue_depth` every 15 seconds, and you want OHLC over **captured samples** per 5-minute bucket. You must:

- Extract samples with their timestamps and values; define bucket rules.
- Ensure samples cover the intended `service/queue/pod` population.
- Compute first, last, max, and min over those samples—never confusing **last sample** with **last value at panel refresh**.
- If using range-aggregation queries/transforms, verify the output produces **four fields for the exact same bucket**, not four series sampled at offset times.
- Explicitly note High/Low reflect extrema **among observed samples**, not continuous true extrema.

Do not assume every Prometheus data source automatically emits four OHLC fields from one query. Grafana Candlestick expects properly shaped inputs; direct Prometheus support depends on queries, transformations, and plugin versions.

### 12.2. Prometheus counters: usually avoid raw Candlestick

Counters like `http_requests_total` are cumulative sums that generally increase over time and can **reset**. Computing OHLC directly on raw counter values causes:

- Close ≥ Open almost always (barring resets), making nearly all candles “up”.
- High/Low merely reflect bucket start/end, revealing **nothing** about intra-window traffic swings.
- Counter resets produce huge downward candles looking like “sudden traffic drops” when a pod simply restarted.

To view traffic, compute `rate()`/`increase()` per window and plot **Time series** or Stat. If you still want Candlestick on **computed rates**, clearly define OHLC of **rate samples**, rate window, step, and population—never call it raw request OHLC.

### 12.3. Histogram buckets and p95 are not OHLC

Classic Prometheus histogram metrics such as:

~~~promql
http_request_duration_seconds_bucket{le="0.3"}
~~~

are cumulative bucket **counters**, not sequences of request durations. Feeding four bucket bounds (`0.1, 0.3, 1, +Inf`) into `open/high/low/close` is **semantically wrong**: they do not represent opening, peak, trough, and closing timestamps.

Likewise, **p50, p90, p95, p99** in a window are not OHLC:

- p50 is not Open.
- p95 is not High: max latency can far exceed p95.
- p99 is not Close.
- Quantiles are ordered by **value rank**, not **chronological time**.

For **latency distributions**, pick Histogram/Heatmap. For **p95 over time**, pick Time series. Candlestick applies only when start/end/min/max are defined over **one time-ordered sample series**.

### 12.4. Loki logs: lines can yield samples with care

If JSON logs emit `queue_depth` with timestamps:

~~~json
{
  "service_name": "checkout",
  "queue_name": "payment-work",
  "queue_depth": 18,
  "observed_at": "2026-12-08T03:03:40Z"
}
~~~

Log records can serve as raw observations once parsed as numeric `queue_depth` with verified timestamps. However:

- **Never assume** one log = regular periodic sampling. Apps might log only on queue changes, leaving High/Low between logs unknown.
- Using ingestion time instead of event time can reorder Open/Close.
- Log sampling, duplicate lines, or TTL/retention drops samples.
- LogQL metric queries like `count_over_time()` return **log counts**, not OHLC of `queue_depth`.
- When plugins lack reliable log-row-to-OHLC conversion, export raw rows to an appropriate source/query or use Time series/Table/Logs rather than assuming Candlestick parses logs directly.

### 12.5. Tempo traces: do not mash spans into candles

A trace contains nested spans with start/end times and durations. To ask “which request was slow because of payment?”, use **Tempo trace view** and metrics→logs→traces links. OHLC of span durations ignores request sequencing (concurrent spans overlap) and suffers **sampling** bias.

A pipeline can compute OHLC for a **trace-derived metric**, provided sample selection, event-time windows, and aggregation rules are defined beforehand. If you just want span duration distributions, Histogram/Heatmap usually fits better.

## 13. Trend and Candlestick in the same incident investigation

Suppose `checkout` p95 spikes after a rollout. Engineers suspect the candidate build **does not scale under concurrency** and also want to check whether queue depth surged inside 5-minute windows.

### 13.1. Trend side: testing load scalability

Load test data from Section 3 shows:

~~~text
Concurrent users 20: baseline p95 410 ms; candidate p95 650 ms
Concurrent users 40: baseline p95 980 ms; candidate p95 1510 ms
~~~

Use Trend to find **at what load level** divergence begins. Initial finding:

> Across tested concurrency levels, candidate p95 exceeds baseline notably at 20 and 40 users. Verify across multiple runs, sample sizes, and equivalent conditions.

Do not say “candidate slowed down at 10:20 AM,” since X is not wall-clock time.

### 13.2. Candlestick side: checking backlog swings

Raw queue depth is aggregated into OHLC as in Section 10. Candlestick shows:

- `10:00` candle: `Open=12, High=18, Low=9, Close=15`.
- `10:05` candle: `Open=15, High=17, Low=13, Close=14`.

We know that during the first candle, **at least one sample reached 18**, though we cannot tell how long the queue stayed at 18. The second candle closed lower than the first, yet does not prove backlog cleared or the system fully recovered.

### 13.3. Connecting signals without confusing causality

~~~mermaid
flowchart LR
  A[Trend: p95 rises sharply with concurrency] --> C[Hypothesis: checkout saturates under load]
  B[Candlestick: queue depth shows high intra-window peaks] --> C
  C --> D[Time series: request rate, p95, errors, and queue depth over time]
  D --> E[Loki: timeout or queue logs]
  E --> F[Tempo: specific spans and dependencies]
  F --> G[Evaluate hypothesis and counter-evidence]
~~~

Trend and Candlestick axes **cannot align directly on a shared X timestamp**: Trend uses concurrency, Candlestick uses time. To link them, know **when each load test ran** (`run_id`, start/end), then select that matching time range on Time series/Candlestick.

If Grafana supports **data links** or panel drilldowns, pass `run_id`, service, environment, and time range to Explore/the next dashboard. Never put high-cardinality trace IDs into Prometheus labels just to link from Trend; use exemplars or logs/traces properly.

## 14. Technical checks: data, time, mappings, overrides

### 14.1. What to inspect in Query Inspector

| Check | Trend | Candlestick |
| --- | --- | --- |
| X/Time field | Quantitative numeric field | Time field with timezone and bucket semantics |
| Y fields | One or more numeric series with clear units | Four numerics: `open`/`high`/`low`/`close` |
| What does one row mean? | One load/parameter level or run summary | One time bucket of the same metric/population |
| Duplicates | Are two runs at the same X distinguished? | Any duplicate bucket times or bad aggregation? |
| Missing | Untested X level | Empty time bucket (no samples) |
| Anomalies | Outliers, irregular X spacing, 0/negative on log scale | Inverted Open/Close, `high < low`, few samples |
| Units | ms, req/s, bytes, percent consistently scaled | All four OHLC share one unit |
| Query cost | Multi-run aggregation, pivot queries | `row_number`/grouping over lots of raw samples |
| Data source | Right load test snapshot/version/tenant | Right event time vs scrape/ingest time |
| Visual effects | Lines connecting untested X levels | Up/down colors are not alert severity |

### 14.2. Checking transformations

**Join**, **Merge**, **Organize fields**, **Convert field type**, **Group by**, or similar transformations can reshape frames:

- Trend: when pivoting two revisions, ensure rows join on **the same concurrency**, not row index.
- Candlestick: a panel-wide Reduce producing one Last/Max value **cannot replace** per-bucket OHLC.
- Transformations can cast Time or numeric X to string; inspect the frame **after transformations** if the panel disagrees with raw Query Inspector output.
- Field overrides change colors/axes/units, yet **cannot rescue** queries targeting wrong columns or metrics.
- With multi-value variables like `service`, interpolated queries may pull multiple services into one population. If Candlestick targets a single queue, avoid accidentally merging unrelated queues.

### 14.3. Insufficient data or missing permissions

`No data` or `403` never proves a metric is zero. Check data source UID, organization, backend permissions, range/retention, field mapping, SQL macros, and labels. A panel turning blank after switching visualization types often means **incompatible input shape** even when the query returned rows. Temporarily switch to Table to inspect raw output.

### 14.4. Do not treat color as standalone evidence

- Candlestick up/down may default to financial “green up, red down,” contradicting queue backlog semantics.
- Multi-series Trend panels need explicit legends/units/tooltips rather than relying solely on hue for color-blind users.
- For SLO thresholds, use an independent KPI panel with thresholds/alerts when Candlestick cannot express that threshold clearly.
- On shared dashboards, document: “Candlestick uses 5m queue-depth samples; high/low are sample extrema, not continuous extrema.”

## 15. Common errors and isolation

| Symptom | Error hypothesis | Check/fix |
| --- | --- | --- |
| Trend X axis shows dates/times | Bound to Time field or wrong X selected | Pick numeric X and verify values in Inspector |
| Trend draws jagged line back from 40 to 5 | Unsorted X or duplicate load levels | `ORDER BY X`, clarify `run_id`, inspect sorted data |
| Trend looks “steep” from just two trials | Visual interpolation mistaken for measured curve | Show points, add more X levels, repeat runs |
| Trend treats `"20"` as text | Numeric X parsed as string | Cast/Convert field type; check NULLs/invalid strings |
| Trend plots p95 and throughput on one axis | Mixing ms and req/s | Split panels or configure clear separate axes |
| Candlestick fails to render | Missing Time or one of four numeric OHLC fields | Check Table, mapping, and field types |
| Candlestick reports `High < Close` | Fields come from different populations or wrong mapping | Check invariants and SQL aggregation |
| Every candle looks steadily bullish | Using cumulative counter or MIN=Open, MAX=Close | Use gauge/raw samples; define proper first/last ordering |
| Candle has zero body and zero wicks | Probably only 1 sample in the window | Check `sample_count` and bucket width |
| Candle High is below spikes seen in logs | Scraping missed spike; event times/sources differ | Compare sample rate, ingestion, and raw events |
| Last candle looks abruptly different | Time range cut a partial bucket | Align range to bucket boundaries or flag partial |
| OHLC queue depth goes negative | Bad data/parsing, wrong unit, or wrong metric | Inspect raw query and source data |
| “Green candle” read as OK | Color only compares Close vs Open | Adjust colors/description and check separate KPI thresholds |
| Prometheus histogram buckets mapped to OHLC | Confusing bucket bounds with four chronological ticks | Use Histogram/Heatmap with valid histogram queries |
| Trend/Candlestick disagrees with Explore | Different datasource, range, variables, or transformations | Lock context and compare Query Inspector |

## 16. Practice A — Choosing a visualization before configuring

Read six scenarios, pick the right chart, and state **X axis, Y unit, and population**.

| Scenario | Supplied data |
| --- | --- |
| A1 | At levels 1, 5, 10, 20, 40 concurrent users: baseline and candidate p95 latency |
| A2 | Every 15 seconds: failed requests/sec for 2 hours post-rollout |
| A3 | Every 5 minutes: opening, peak, trough, closing queue depth, and sample count |
| A4 | 5,000 individual request durations; need request counts per ms band |
| A5 | One trace with 12 nested spans; need to know if database or payment was slow |
| A6 | Every minute: error log line count; need to spot when log surge began |

**Suggested answers:** A1 = **Trend** (X concurrency, Y ms); A2 = **Time series** (X time, Y errors/s); A3 = **Candlestick** if true OHLC (X time buckets, Y queue items); A4 = **Histogram** (X duration bins, Y count); A5 = **Tempo trace view** (X span timeline, details); A6 = **Time series/Bar chart** (X time, Y log lines per minute).

Explain why A4 avoids Candlestick: request sequence isn't the goal; you need **frequency distribution**, not chronological first/last. And A1 avoids Time series when comparing across **concurrency** rather than experiment clock time.

## 17. Practice B — Computing Candlestick manually and spotting errors

### 17.1. Sample set

~~~text
Bucket 10:00–10:05 UTC:
10:00:10   12
10:01:05   14
10:02:30    9
10:03:40   18
10:04:50   15

Bucket 10:05–10:10 UTC:
10:05:10   15
10:06:00   17
10:07:30   13
10:09:00   14
~~~

**Questions:**

1. Compute Open, High, Low, Close, and `sample_count` for both buckets.
2. Is the first candle “up” or “down”? Does that automatically mean good news for queue depth?
3. Can we conclude queue depth **never exceeded 18** across all 5 minutes?
4. Can body thickness tell us what percentage of samples clustered near Open?
5. If the dashboard picks `10:02–10:08` and the query filters before bucketing, do candles still represent complete buckets?
6. If two samples share the exact same timestamp, what must be added to keep Open/Close deterministic?

**Answers:**

| Time bucket | Open | High | Low | Close | N |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10:00–10:05 | 12 | 18 | 9 | 15 | 5 |
| 10:05–10:10 | 15 | 17 | 13 | 14 | 4 |

The first candle is **up** because Close 15 > Open 12; rising queue depth can be **bad** if backlog isn't draining. High 18 is only the maximum **observed in captured samples**, not proof depth stayed ≤18 between scrapes. Candle body encodes no intra-bucket sample density. Filtering `10:02–10:08` before computing OHLC produces **partial buckets**. For identical timestamps, use a deterministic tie-breaker like `sample_id`.

### 17.2. Advanced question: is a counter suitable?

Suppose counter `http_requests_total` has samples `100, 150, 180, 250` in one window. Converted to Candlestick:

~~~text
Open=100, High=250, Low=100, Close=250
~~~

You might think the service “surged,” yet that is purely the **cumulative** behavior of a counter. To inspect interval traffic, compute `increase()` or `rate()` first; a Stat/Time series usually fits better. When a counter resets, drops reflect restarts rather than negative traffic.

## 18. Practice C — Trend across two releases and incident diagnosis

### 18.1. Problem

Two checkout builds underwent load testing:

| Users | Baseline p95 (ms) | Candidate p95 (ms) |
| ---: | ---: | ---: |
| 1 | 120 | 125 |
| 5 | 150 | 155 |
| 10 | 215 | 230 |
| 20 | 410 | 650 |
| 40 | 980 | 1510 |

Tasks:

1. Plot Trend with X = Concurrent users, both Y series in milliseconds.
2. Compute the **p95 difference** at 20 and 40 users; keep conclusions scoped to “tested levels.”
3. Name two controlled conditions needed for a valid baseline/candidate comparison.
4. When candidate p95 jumps at X=20, propose two accompanying signals to verify the cause.
5. Explain why **Candlestick should not be used** if you only have p95 at each X level.
6. If you want to compare releases **across rollout wall-clock time**, which chart should you switch to?

**Suggested results:**

- 20 users: candidate is `650 - 410 = 240 ms` higher than baseline.
- 40 users: candidate is `1510 - 980 = 530 ms` higher than baseline.
- Controlled conditions: same hardware/cluster, request mix, dataset, test duration, warm-up, request count, and retry policy.
- Supporting signals: CPU/memory/queue depth over time (Prometheus), timeout logs (Loki), slow traces (Tempo).
- Candlestick requires **per-window Open/High/Low/Close**, not four quantiles or two p95 builds stuffed into OHLC fields.
- When shifting to **wall-clock rollout time**, choose Time series with rollout annotations.

### 18.2. Short post-practice report template

~~~text
Dashboard / panel UID:
Grafana version / data source UID:
Goal: Trend or Candlestick? Why?
Original data shape (fields and types):
X field / time bucket / timezone:
Y unit or OHLC unit:
Population and service/namespace/version filters:
Handling of duplicate X / duplicate timestamps:
Time range, aggregation window, missing/null:
Trend: tested X levels, run counts, sample sizes:
Candlestick: Open/Close rule, High/Low, sample_count:
Query and transformations (after variable interpolation):
Inspector evidence / cross-checked sample data:
Conclusion, confidence, and limitations:
Drilldown path to metrics/logs/traces:
~~~

Never include tokens, cookies, customer data, sensitive SQL, or internal IDs in publicly shared reports. Query Inspector, links, and logs can contain sensitive data.

## 19. Dashboard review and provisioning checklist

- [ ] Stated the chart question: **Y vs numeric X** or **OHLC per time window**?
- [ ] For Trend, X is **genuinely numeric** with meaningful spacing, not an integer-encoded category.
- [ ] For Trend, Y series share units or have transparent separate axes/units; never mix ms and req/s inadvertently.
- [ ] Tested load levels and run counts suffice for conclusions; never infer causality from connecting lines.
- [ ] Trend X is properly sorted, duplicates/missingness are explained, and No data isn't filled with 0.
- [ ] For Candlestick, inputs include numeric **`time`**, **`open`**, **`high`**, **`low`**, **`close`** from the same metric and scope.
- [ ] Open/Close are selected **first/last by timestamp with tie-breaker**, not MIN/MAX or AVG.
- [ ] `Low ≤ Open/Close ≤ High`; sample counts and missing-data rules exist where needed.
- [ ] Time bucket width and `[start,end)` boundaries are explicit; avoid unintended partial buckets.
- [ ] High/Low reflect extrema of **observed samples**, not assumed continuous extrema.
- [ ] Never construct Candlestick from classic histogram bucket labels, p50/p95/p99, or raw cumulative counters.
- [ ] Up/down candle colors are not treated as “good/bad”; KPI thresholds and alert rules are separate.
- [ ] Query Inspector verifies data frames and field mappings; transformations do not silently alter units.
- [ ] Variables, environment, data source UID, time range, and viewer permissions have been verified.
- [ ] For dashboard JSON/provisioning, verified the **panel model for the target Grafana version** rather than assuming plugin/version invariance.
- [ ] Saved, reopened, and verified tooltips, titles/units, legends, and missing-data states.
- [ ] Links to Explore, logs, or traces carry matching time/identity context without leaking sensitive data.

**Completion criteria:** learners can explain *why* Trend fits concurrency-based load test data and Candlestick fits OHLC queue depth; identify cases where neither fits, choose alternatives, and verify against raw data.

## 20. Official references

Use these sources to check terminology, options, and data formats. **Verify against your deployed Grafana/plugin version**, as menus, field mappings, and visualization capabilities evolve.

- Grafana — Trend visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/trend/
- Grafana — Candlestick visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/candlestick/
- Grafana — Time series visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/
- Grafana — Histogram visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/histogram/
- Grafana — Heatmap visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Grafana — Field overrides: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/
- Grafana — PostgreSQL query editor/macros: https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- PostgreSQL — Date/time functions, `date_bin()`: https://www.postgresql.org/docs/current/functions-datetime.html
- PostgreSQL — Window functions: https://www.postgresql.org/docs/current/functions-window.html

The SQL, load test, and OHLC examples in this lesson are **illustrative data**. In production, verify schemas, permissions, timestamps, units, sample counts, and visualization behavior before drawing incident conclusions from charts.
