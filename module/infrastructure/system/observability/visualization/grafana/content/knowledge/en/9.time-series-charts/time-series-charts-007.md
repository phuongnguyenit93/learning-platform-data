# Adjusting Gap Connection Without Hiding Missing Data

In an operational dashboard, a **continuous** chart line can create the impression that a service stayed steady throughout the entire period. Yet if the monitoring system stopped receiving samples for three minutes, Grafana bridging two valid points on either side of the gap can trick viewers into thinking **data proved the intermediate state**. This poses a serious risk when tracking availability, request rate, latency, or resources during incident response.

This lesson belongs to the **Time Series Charts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; combining Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. Here we focus on the **Connect null values** display setting in **Time series** panels, how to detect missing-data gaps, and how to represent them honestly.

> **Principle:** Bridging lines across gaps is a **visualization choice**, not a new measurement. A line connecting two valid points **does not prove** the system had data or operated normally between them. Before choosing whether to connect or break, distinguish **zero values, null values, timestamps with no point, and an entire series with no data**.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify the differences among **0**, **null**, **No data**, **timestamps without samples**, and **disappeared series** in Grafana charts.
2. Explain the effect of **Connect null values: Never, Always, Threshold** in Time series and the limitations of each mode.
3. Understand when to use **Disconnect values** (if supported by the Grafana version) to break the line when **time intervals between points are too large**, even without explicit null rows.
4. Choose disconnect thresholds based on **scrape interval, query step, ingest delay**, and outage-detection goals.
5. Inspect source data, queries, and transformations before deciding which drawing style to use.
6. Design dashboards that present **missing data as a condition requiring attention**, without masking outages or confusing it with zero.
7. Practice verification using sample datasets, cross-checking Prometheus/Loki, and using Explore for incident analysis.

## 2. Why Do Gaps Matter?

### 2.1. A Continuous Line Can Tell the Wrong Story

Suppose a service has its **queue length** measured every minute:

| Timestamp | Measured Queue Value | Data Status |
|---|---:|---|
| 10:00 | 14 | Sample present |
| 10:01 | 15 | Sample present |
| 10:02 | — | Missing data |
| 10:03 | — | Missing data |
| 10:04 | 16 | Sample present |
| 10:05 | 17 | Sample present |

If Grafana draws a connecting line from **10:01 (15)** to **10:04 (16)**, the segment gives the impression that the queue only edged upward slightly. In reality, the queue could have spiked to **500** and dropped back, or the service could have stopped reporting. Without intermediate measurements, **neither possibility can be confirmed**.

Preserving the gap alerts operators to investigate why telemetry collection was interrupted. A chart is not merely for aesthetics: it must also **surface regions where conclusions cannot be drawn**.

### 2.2. Missing Data Does Not Mean the Application Failed

A gap can occur because:

- Prometheus failed to scrape the target or the target temporarily disappeared from service discovery.
- Prometheus or the metrics storage backend experienced an outage or unstable network connectivity.
- Metrics stopped being emitted temporarily, the process restarted, or metric labels changed.
- The time range contains no data or retention has expired.
- The query filtered on the wrong **service**, **env**, **job**, or **instance** labels.
- The query uses too short a window so a function like **rate** lacks enough samples to return a result.
- The query returns sparse timestamps with no rows in between.
- A transformation filtered out fields, introduced nulls during a join, or display settings altered missing-value handling.
- In Loki, the stream emitted no matching logs during that period, or ingestion/querying has not completed.

**Therefore, before adjusting line-bridging options, identify which category the gap belongs to.** A gap caused by a broken query should never be "fixed" by enabling line connection.

## 3. Four Easily Confused Data States

| State | Example | Meaning to Verify | Should It Be Plotted as 0? |
|---|---|---|---|
| **Zero value** | Queue depth truly equals 0; **up=0** | Value measured and recorded | **Yes**, if unit and metric are right |
| **Null / missing value** | Row at 10:02 has Time but Value is null | Timestamp present without a valid value | **Not by default** |
| **Missing timestamp/point** | 10:01 and 10:04 exist, no rows between | Unknown whether samples existed in between | **Not by default** |
| **No data / absent series** | Query returns zero series in the range | Could be missing source, wrong labels, expired retention, or no events | **Not by default** |

Also note: **NaN** or non-finite backend values may be treated by adapters/visualizations as special values or gaps depending on the source. Never assume every unplotted point is an explicit null.

### 3.1. Null Differs from Zero

For **HTTP requests/second**, a value of **0** can mean no requests arrived. Yet if the system normally serves constant traffic and metrics vanish, replacing null with 0 tells viewers that traffic reliably dropped to zero.

For Prometheus **up**, **0** typically indicates a failed scrape for a target still tracked by Prometheus; **1** indicates a successful scrape. A target removed from discovery can cause the **up** series to vanish rather than continuing at 0.

### 3.2. A Null Row Differs from a Skipped Timestamp

Compare two datasets:

**Dataset A — Explicit null rows present:**

| Time | Value |
|---|---:|
| 10:00 | 14 |
| 10:01 | 15 |
| 10:02 | null |
| 10:03 | null |
| 10:04 | 16 |

**Dataset B — No rows at missing timestamps:**

| Time | Value |
|---|---:|
| 10:00 | 14 |
| 10:01 | 15 |
| 10:04 | 16 |

Both lack real observations at 10:02 and 10:03, yet their data representation differs. In **A**, **Connect null values** controls whether the line bridges across nulls. In **B**, because no null row exists, the renderer may connect consecutive points **10:01 → 10:04** even when **Connect null values = Never**. To expose B's abnormal time gap, inspect **Disconnect values** (if available) or supply explicit gap/null representation.

> **Common misconception:** "I selected Never, so a line cannot bridge across missing data." That only applies when the data encodes nulls that Grafana recognizes to break on. Checking **actual timestamp intervals** is the only way to spot skipped points.

### 3.3. Panel-Wide No Data Is a Different Case

If a query returns no valid frames/series at all, Grafana may display **No data** instead of a broken line. In that situation, **Connect null values** cannot synthesize lines to display.

If a panel has multiple series and only one goes missing, the remaining series still plot normally. Add a data-presence check or status table whenever the absence of one component matters.

## 4. How Grafana Turns Data into a Time Series Line

~~~mermaid
flowchart TD
    A["Data source<br/>Prometheus / Loki / SQL"] --> B["Query result<br/>frames + Time/Value fields"]
    B --> C["Transformations if any"]
    C --> D["Time series renderer"]
    D --> E{"How are missing timestamps represented?"}
    E -- "Has null" --> F["Connect null values<br/>Never / Always / Threshold"]
    E -- "No timestamp row" --> G["Inspect distance between two points<br/>and Disconnect values if available"]
    F --> H["Rendered line"]
    G --> H
    H --> I["Viewer interprets<br/>alongside data completeness metrics"]
~~~

This diagram is a mental model: exact processing order and missing-point encoding depend on the plugin and Grafana version. The key insight is that **rendering happens on data after querying and transformations**, never making Prometheus re-scrape lost samples.

A frame can hold time and numeric fields, or multiple frames can hold multiple series. Using transformations like **Join by field**, mismatched timestamps can introduce nulls; display can therefore shift even when the underlying PromQL stays identical.

## 5. Connect Null Values: Never, Always, and Threshold

In the **Time series** panel configuration, locate the line rendering group, typically **Graph styles → Connect null values** or the equivalent section for your Grafana version.

### 5.1. Never — Keep Breaks at Nulls

**Never** instructs the renderer not to bridge across recognized null points.

**Best when:**

- The chart drives operational decisions and missing values matter.
- Bridging lines could hide a monitoring outage.
- You need to see the start and end of a sample-loss period.
- Data contains explicit nulls produced intentionally by a query or transformation.

**Limitation:** It will not necessarily break a long segment when **no null rows exist in between**, because two points are treated as consecutive points in the series. Inspect timestamps and consider Disconnect values.

### 5.2. Always — Always Bridge Across Connectable Nulls

**Always** draws segments connecting valid values on both sides of a null gap, keeping charts visually smooth when gaps are brief and overall trends are the priority.

For example, queue has **15 at 10:01**, nulls at 10:02–10:03, and **16 at 10:04**. Always draws a visual segment from 15 to 16. Yet that segment **has no real measurement** at 10:02 and 10:03; tooltips or lines may tempt viewers into assuming intermediate values unsupported by data.

**Use only when:**

- Bridging serves presentation and viewers know about the missing-data gaps.
- Gaps are minor and acceptable given source characteristics.
- The dashboard includes a separate data-quality indicator or annotation.
- The chart is not used as proof that the service stayed continuously healthy.

**Do not use by default for** availability charts, incident timelines, measuring telemetry-loss duration, or root-cause investigations where sample completeness is essential.

### 5.3. Threshold — Bridge Only Short Gaps

**Threshold** is the middle ground: Grafana bridges across nulls **when the gap duration stays within the allowed threshold**, and breaks if the gap is too long. The threshold represents a **duration** and must be tuned to real data. Field names and duration units vary by version.

For instance, a metric expects a point every **30 seconds**; picking a **2-minute** threshold bridges brief hiccups without drawing a continuous line across a longer collection outage.

| Situation | Gap Between Valid Points | With Illustrative 2-Minute Threshold |
|---|---:|---|
| One missed point, then valid point | 1 minute | May connect if recognized null exists between and threshold logic allows |
| Few missed points, data resumes after 90s | 1 minute 30 seconds | May connect |
| Sustained gap, next sample after 5m | 5 minutes | Should break the line |
| No null rows, just two timestamps 5m apart | 5 minutes | Also inspect **Disconnect values** or input representation |

**Do not treat 2 minutes as a universal default.** The threshold depends on collection cadence, query resolution, backend lag, and operational goals. If parameters shift with zooming, a fixed threshold must be interpreted in real wall-clock time, not merely point count.

### 5.4. Quick Selection Table

| Mode | Visual Result | Primary Risk | Suitable Cases |
|---|---|---|---|
| **Never** | Breaks at nulls | May still bridge distant points when timestamp rows are absent | Incidents, data quality, metrics requiring verification |
| **Always** | Keeps line continuous across nulls | Hides periods of lost observation | High-level trends tolerant of small gaps, with data alerts |
| **Threshold** | Bridges short gaps, breaks long ones | Wrong threshold hides outages or over-fragments the chart | Metrics with known cadence and clear gap tolerance |

Choosing a mode is a **decision about readability and tolerance for missing data**, not a claim that the backend delivered measurements inside the gap.

## 6. Disconnect Values: Breaking When Two Valid Points Are Too Far Apart

In Grafana Time series versions offering **Disconnect values**, this option handles **consecutive points whose timestamps are too far apart**, even when no null values sit between them.

Common options resemble:

- **Never**: do not break lines purely due to time distance between two points.
- **Threshold**: break the line when the gap between points exceeds/meets the configured duration per the active version's rule.

### 6.1. Why Are Both Options Needed?

**Connect null values** primarily handles **how a series containing nulls is drawn**. **Disconnect values** handles **the time distance between actual points**.

Suppose the backend returns:

~~~text
10:00 -> 120
10:01 -> 122
10:02 -> no row
10:03 -> no row
10:04 -> no row
10:05 -> 125
~~~

The result contains only 10:00, 10:01, and 10:05. Even with Connect null values = Never, the renderer may connect 10:01 → 10:05 because no null is encoded; **Disconnect values with a threshold smaller than roughly 4 minutes** exposes the break.

Neither option replaces the other: they solve **two different forms of missingness**. If your Grafana version lacks Disconnect values, shape the query/data prep to represent missing timestamps explicitly, or add a dedicated panel tracking observation quality.

### 6.2. Choosing a Threshold Based on Step and Source

Suppose:

- Prometheus scrapes every **15 seconds**.
- The panel range query has a **1-minute step**.
- Normal returned points sit **1 minute** apart.
- You want the line to break when points are absent for **more than 2 minutes**.

A threshold around **2 minutes** is a reasonable starting point to test. Never pick **10 seconds** here: even two normal consecutive points 1 minute apart would break. If the panel step widens from 1 minute to 5 minutes when zooming out, a 2-minute threshold can break **every consecutive segment** even during normal backend operation.

Therefore:

1. Determine the **actual query step**, not just scrape interval.
2. Check point timestamps in **Inspect → Data**.
3. Pick a threshold larger than normal spacing between points, yet smaller than the outage you want to catch.
4. Test across multiple **time ranges/panel widths**; tune Min interval/Max data points or thresholds as needed.
5. If missing data must be detected against an SLA regardless of zoom, build a **dedicated data-check signal** instead of relying solely on line breaks.

## 7. What a Connecting Line Must Never Lead Viewers to Conclude

### 7.1. Never Infer Intermediate Values from a Connecting Segment

A straight line from **100 at 10:01** to **110 at 10:05** does not prove 10:03 was 105. It is a geometric segment between two observed points—neither an observation nor a source-verified interpolation.

If a problem requires model-based estimation of missing values, document the estimation method, confidence, and rationale; **Connect null values** does not fulfill that requirement.

### 7.2. Never Assume the System Stayed Healthy

A steady CPU line at both ends of a metric outage does not prove CPU stayed steady during the outage. A continuous request-rate line does not prove requests succeeded while samples were missing.

### 7.3. Never Assume Missing Points Equal Zero

For **request rate**, 0 can be true if the metric was scraped and genuinely saw no requests. For **log count**, zero matching logs can mean 0, yet an empty query can also mean the stream vanished or the filter was wrong. Verify the pipeline and data semantics before replacing nulls with 0.

### 7.4. Never Use Line Connection to Recompute KPIs

Drawing a continuous line must not be used to compute **availability, error budget, downtime, or averages**. Such KPIs require explicit rules for missing data computed in queries/backends or proper aggregation layers; stroke settings do not alter source samples.

## 8. Configuration Guide in the Time Series Panel

Menu names vary by Grafana version, yet the workflow remains **open panel → adjust Graph styles → verify data**.

### Step 1 — Select the Panel

1. Sign in to Grafana and open a dashboard you have permission to edit.
2. On the panel containing the metric to inspect, click **Edit**.
3. Confirm visualization is **Time series**.
4. Set a time range wide enough to cover before, during, and after the suspected gap.

If working on a production dashboard used by operations, use a practice copy or a sandboxed duplicate with proper permissions before editing shared visuals.

### Step 2 — Inspect Data Before Tuning Line Styles

1. Open the panel menu or **Inspect → Data** (exact name varies by version).
2. Check which **Time** field and numeric fields exist.
3. Look for **null** values, unusual timestamp gaps, or completely missing series.
4. If the panel uses transformations, compare data **before and after transformations** when supported by the UI.
5. Check the raw query in **Explore**, especially when the panel uses **Reduce, Join by field, or Filter data by values**.

If the query returns no points, changing Connect null values will fix nothing.

### Step 3 — Choose Connect Null Values

1. In visualization options, locate **Graph styles / Connect null values**.
2. Select **Never** to render nulls as breaks.
3. Toggle temporarily to **Always** to see which segments get bridged.
4. Switch to **Threshold** and enter a meaningful duration if bridging tiny gaps is desired.
5. Compare how the chart changes **without altering the query**; note which mode makes telemetry loss harder to notice.

### Step 4 — Set Disconnect Values If Needed

When data has distant timestamps without explicit null rows between them, locate **Disconnect values**. Select **Threshold**, set a threshold compatible with the query step, and check whether long gaps break.

If this option does not exist in your lab's version, do not assume it is universally present. Instead, document the UI limitation and use queries or a missing-data panel to reflect actual state.

### Step 5 — Make Gaps Easy to Spot

- Use an appropriate **Show points** mode so actual measured points stand out; never treat connecting lines as measurements.
- Tune **Line width** and **Fill opacity** so breaks stay visible; heavy solid fills can hide gaps.
- Provide **clear units and legends** to distinguish series.
- With multiple series, check gaps per series rather than looking only at totals.
- Add an **annotation** for confirmed collection outages when using the dashboard in postmortems.
- When data completeness is critical, add a **scrape health / sample presence** panel; gaps need independent detection.

### Step 6 — Apply, Save, and Reopen

1. Click **Apply** to commit panel edits.
2. Click **Save dashboard** and confirm saving to the right folder.
3. Leave the dashboard and reopen it from the list or saved URL.
4. Confirm **Connect null values**, **Disconnect values**, and thresholds persisted accurately.
5. Check the same time range used during comparison; a different time range changes query step and line rendering.

**Apply** updates the panel in the editing session; **Save dashboard** persists configuration durably. Seeing the chart update immediately on screen is not proof that it is saved.

## 9. Prometheus Examples: `up`, Absent Series, and Query Windows

### 9.1. `up=0` Is Not No Data

In a Prometheus environment with job **checkout**, start with:

~~~promql
up{job="checkout"}
~~~

- **up=1**: target scrape succeeded.
- **up=0**: scrape failed for a tracked target.
- **No series/points**: target may have vanished, filter may be wrong, retention expired, or backend lacks data; not equivalent to 0.

When plotting **up**, do not bridge a long gap between two **1** values and conclude the target suffered no interruption. Nor should missing values be turned into **0**, since that asserts a failed scrape was observed when the pipeline may simply have dropped out.

### 9.2. Checking Sample Count in a Window

To inspect how many **up** samples each target has over the last 5 minutes:

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

This returns **sample count for existing series within the window**, not the expected total scrapes across all targets. For instance, with a 15-second scrape, a 5-minute window normally contains roughly twenty-something samples depending on boundaries and jitter; if a target shows only 2 samples, investigate why.

**Limitation:** when a target returns no series at all, a **count_over_time** panel may likewise show no line for that target. To know which targets **ought to exist**, use a target inventory or expected instance list. Counting only surviving series does not automatically detect every vanished target.

### 9.3. Checking Total Absence of a Selector

For a specific selector, you can reference:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

This expression emits a signal when **no series has matching samples across the entire 5-minute window**; if at least one series has samples, it generally does not fire a total-absence alert value. It **does not** list individual missing instances while other instances in the job remain active.

To track a specific target, specify exact labels or combine with an expected target list. When an application has no metric instrumented yet, never treat the absence of an **absent_over_time** result as proof that all instances are healthy.

### 9.4. `rate` Can Make Gaps Look Different

Consider a counter:

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

**rate** evaluates samples over a 5-minute window at each timestamp. If the raw counter drops samples for one minute, `rate(...[5m])` can sometimes still find enough older samples to return a value until they age out of the window or sample count drops too low.

This is an **effect of window calculation**, not Connect null values. To check scrape loss at the exact timestamp, inspect raw metrics, **up**, sample counts in the window, and data source health—not just the aggregated rate curve.

### 9.5. Do Not Aggregate All Instances Before Inspecting

~~~promql
sum by (instance) (
  up{job="checkout"}
)
~~~

A per-instance panel pinpoints which target reports **0**. Plotting only **sum(up{job="checkout"})** can look steady if one instance drops while a new instance spins up, or drop because a series vanished rather than a tracked target failing scrape.

For health dashboards, combine **total successful scrapes**, **expected target count** (if available), and an **instance status table** so aggregation never masks missing data.

## 10. Loki Example: No Logs Differs from Missing Logs

Loki is a log storage backend; a log stream can legitimately **emit zero logs** for a period even when the application is healthy. For example:

~~~logql
{service="checkout"} |= "ERROR"
~~~

If zero ERROR lines appear at 10:02, at least three explanations exist: no errors happened, errors were logged without the word ERROR, or ingestion/label filtering failed. An empty result alone cannot distinguish among them.

To plot error line rates over time, use a metric query:

~~~logql
sum(
  rate({service="checkout"} |= "ERROR" [5m])
)
~~~

- Returned values are **log lines/second** over the 5-minute window, when returning a numeric time series.
- When no stream matches, the query may return no series; treat display as No data or missing rather than assuming 0.
- When logs arrive late, a gap near `now` can be **ingestion lag**, not necessarily an app outage.
- With a **[5m]** LogQL range, two points evaluated 1 minute apart still compute over **5 minutes of log data** each.

**Grafana line connection does not alter whether Loki stored logs in that interval.** To know whether the log pipeline is alive, monitor dedicated ingestion metrics or instrumented heartbeats rather than inferring pipeline health from a continuous error-log rate line.

## 11. Linking Logs and Traces Without Fabricating Continuous State

In the Grafana module, metric panels often serve as starting points to pivot to **Explore → Loki** and **Tempo trace view** during investigation.

~~~mermaid
flowchart TD
    A["Time series: sample gap appears"] --> B["Check query + Inspect Data"]
    B --> C{"Signs of lost collection?"}
    C -- "Yes" --> D["Check up/scrape/ingestion<br/>and log collector"]
    C -- "Unclear" --> E["Explore Loki by time range<br/>and service label"]
    D --> E
    E --> F{"Has trace_id or exemplar?"}
    F -- "Yes" --> G["Open Tempo trace view<br/>compare spans"]
    F -- "No" --> H["Document data limits<br/>sampling / retention / missing context"]
    G --> I["Compare with deploy markers<br/>and service state"]
    H --> I
~~~

Missing traces can stem from **sampling, retention, ingest delay, or filters**. Never bridge a gap in a metric panel simply because some traces exist before and after that period. Logs/traces confirm individual events, yet never substitute for understanding **metric series completeness**.

When building data links, preserve **service**, **environment**, and a **time range** spanning the suspect period; a rate point evaluated at 10:05 depends on data from several minutes prior. Do not open only a few seconds at 10:05 and conclude no related logs exist.

## 12. Example Reproducing Explicit Nulls in Tabular Data

This is an **optional experiment** if your lab already has a queryable PostgreSQL data source. You do not need to add a data source to finish this lesson if your environment only has Prometheus/Loki; in that case, use the tables in Section 3 and trace results the same way.

### 12.1. Creating a Series with Two Null Rows

The following PostgreSQL query returns a **Time, Value** table near the current timestamp without writing or modifying any table:

~~~sql
WITH anchor AS (
  SELECT date_trunc('minute', now()) AS ts
)
SELECT
  anchor.ts + samples.minute_offset * INTERVAL '1 minute' AS "time",
  samples.value::double precision AS "value"
FROM anchor
CROSS JOIN (
  VALUES
    (-6, 100.0),
    (-5, 110.0),
    (-4, NULL),
    (-3, NULL),
    (-2, 115.0),
    (-1, 120.0)
) AS samples(minute_offset, value)
ORDER BY "time";
~~~

In Grafana, choose **Format as Time series** if required by the data source and set time range to **Last 15 minutes** to see all points.

**Expected:** One series with 6 timestamps, where offsets -4 and -3 have **value=null**. With **Connect null values = Never**, you see a break between -5 and -2. With **Always**, the line bridges across. With **Threshold**, it connects or breaks depending on the threshold set.

### 12.2. Creating a Series Missing Two Timestamps Completely

Change only the query to:

~~~sql
WITH anchor AS (
  SELECT date_trunc('minute', now()) AS ts
)
SELECT
  anchor.ts + samples.minute_offset * INTERVAL '1 minute' AS "time",
  samples.value::double precision AS "value"
FROM anchor
CROSS JOIN (
  VALUES
    (-6, 100.0),
    (-5, 110.0),
    (-2, 115.0),
    (-1, 120.0)
) AS samples(minute_offset, value)
ORDER BY "time";
~~~

This time **no rows exist** at -4 and -3. Compare results with **Connect null values = Never**. If the line still connects -5 to -2, open **Disconnect values** (if available), set a threshold smaller than 3 minutes and larger than 1 minute, and observe whether the line breaks.

This is a key test: it proves **encoded nulls** and **absent timestamps** are not the same case.

### 12.3. Avoiding Pitfalls When Testing with SQL

- The query creates synthetic data and does not represent a real incident.
- Timestamps derive from the database's **now()**; SQL server and Grafana clocks/timezones must be valid.
- If Time series fails to plot, verify **Format as Time series**, column name **time**, column type, and time range.
- If the data source transforms nulls, inspect Data/JSON to confirm what the panel actually received.
- The illustrative 2-minute threshold only fits a series expecting 1-minute points, not as a default for every source.

## 13. Query Resolution Can Create the Illusion of Data Loss

A panel showing **Last 1 hour** with a **1-minute** query step may hold roughly 60 points. Zooming out to **Last 7 days**, Grafana usually increases step to respect Max data points; points become sparser.

Concepts to keep distinct:

| Concept | Effect |
|---|---|
| **Scrape interval** | How often the metrics source collects raw samples |
| **Dashboard time range** | How much time the viewer is looking at |
| **Query step / Max data points** | Evaluation timestamps Grafana/backend returns for rendering |
| **Rate window `[5m]`** | Each rate value uses samples in the 5 minutes preceding the evaluation timestamp |
| **Connect null values** | How rendering treats nulls in the received result |
| **Disconnect values** | Whether to break lines across large timestamp intervals |
| **Refresh interval** | How often the dashboard re-runs queries |

When using `$__rate_interval`, the rate window shifts with query resolution; a smoother curve may stem from a **wider calculation window**, not just Connect null values. If query step rises to 5 minutes, a 2-minute Disconnect values threshold can break every single segment.

To know whether the source truly lost data, inspect **raw series / Inspect Data / Query inspector**, compare the query over the same time range at another resolution, and check collection health metrics.

## 14. When Transformations Create or Hide Gaps

Grafana transformations reshape data frames after querying, thereby changing how gaps appear.

### 14.1. Join by Field Can Introduce Nulls

Suppose two sources return:

**Frame A — metrics**

| Time | request_rate |
|---|---:|
| 10:00 | 100 |
| 10:01 | 105 |
| 10:02 | 110 |

**Frame B — logs**

| Time | error_logs_rate |
|---|---:|
| 10:00 | 2 |
| 10:02 | 4 |

Joining by Time can yield a table with **null in error_logs_rate at 10:01**. This is a **null from result alignment between two sources**, not proof that Loki failed at 10:01; the two sources may simply have different evaluation timestamps.

If you then choose **Connect null values = Always**, the log rate line bridges across 10:01; viewers should know which join produced the empty cell.

### 14.2. Filling Nulls with Zero Changes Data Meaning

A transformation or query like **fill missing values with 0** makes the line plunge to 0 and bounce back. This **changes result values**, unlike geometric bridging across nulls. Use it only when data definitions permit: for example, you verified that every empty bucket genuinely means 0 events and the pipeline remained healthy.

Never auto-fill 0 into missing CPU, latency, SLI, or **up**; that easily triggers false alerts or hides collection outages.

### 14.3. Reduce/Aggregation Can Hide Missing Intervals

Taking **Last**, **Mean**, or aggregating a long window reduces output to a single number. A Stat panel showing the last value **gives no hint of a three-minute gap just before it**.

Similarly, backend **avg_over_time** or **rate** can still return values over a window containing a few samples despite an internal gap. Tracking completeness requires dedicated metrics or inspecting raw data.

### 14.4. Prefer Fixing Data Clarity at the Source

When identifying missed scrapes or vanished services, design queries from the backend and target inventory first. Avoid pulling massive datasets and masking gaps via transformations purely to produce a seamless line.

## 15. Incident Scenario: Checkout Service Has a Gap at 14:05

Suppose checkout's p95 latency chart from **13:45–14:30** shows:

| Time | p95 latency | Notes |
|---|---:|---|
| 14:00 | 220 ms | Data present |
| 14:04 | 240 ms | Data present |
| 14:05–14:08 | No values in panel | Cause unknown |
| 14:09 | 1,400 ms | Data present |
| 14:12 | 1,300 ms | Data present |
| 14:20 | 260 ms | Data present |

A deployment began at 14:05.

### 15.1. Verifiable Investigation Sequence

1. **Do not jump to conclusions** that latency climbed linearly from 240 ms to 1,400 ms over 5 minutes. There is no measured evidence for 14:05–14:08.
2. Open **Inspect → Data** to see whether the series has nulls or omitted timestamps.
3. Inspect the p95 query: was the histogram metric still scraped, and what `$__rate_interval` or range window did the query use?
4. Open charts for **up**, **sample count / scrape health** on the relevant service and data source; check for dropped series.
5. In Explore Loki, filter 14:00–14:15 and service checkout; inspect deploy logs, collector logs, or app errors.
6. If trace IDs or exemplars exist, open Tempo to inspect traces before/after the gap; keep sampling/retention in mind.
7. Test **Connect null values = Never**, and if timestamps are absent, test **Disconnect values = Threshold** in a practice view.
8. Only after verifying collection status and application errors should you conclude root cause, impact scope, and recovery time.

### 15.2. Honest Presentation for Incident Reports

A faithful presentation can include:

- **Panel 1 — p95 latency**: clearly displays the gap, with ms units and deploy marker.
- **Panel 2 — scrape/metrics availability**: shows whether data was present at corresponding timestamps.
- **Panel 3 — HTTP errors / request volume**: cross-checks whether users experienced errors.
- **Explore logs/traces link**: opens a wide enough time range to cover events inside the gap.

Example caption: "**14:05–14:08 lacked latency observations; user experience during this interval cannot be determined from the p95 chart alone.**" This is far more accurate than a continuous connecting line annotated "latency gradually increased."

## 16. Choosing Settings by Panel Purpose

| Panel Goal | Recommended Initial Display | Supporting Signals |
|---|---|---|
| **Incident timeline** needing visibility of all unobserved windows | Connect null values = **Never**; consider Disconnect values by timestamp | Scrape/ingestion health, annotations |
| **Availability / SLI** | Keep **0 / null / No data** strictly distinct; never bridge unconditionally | SLI missing-data rules, expected target count |
| **Long-term CPU/memory trend** | Threshold can fit if gaps are very brief and permitted | Separate sample-count/health; never treat bridges as observations |
| **TV overview dashboard** | Readable mode that still exposes major data-loss gaps | Separate completeness status panel |
| **Post-deploy performance analysis** | Expose gaps; do not interpolate causation across missing segments | Fixed time range, logs/traces/annotations |
| **Metrics collected sparsely by design** | Consider Show points or suitable Disconnect values | Document expected cadence |
| **ERROR log rate** | Distinguish zero logs from pipeline loss | Ingestion metrics, log heartbeat if available |
| **Sampled traces** | Use Trace view and separate trace-sampling metrics | Never use connecting lines to imply every request has a trace |

**No single setting fits every source.** A metric changing once an hour yet sampled reliably at that cadence differs completely from a 15-second metric that suddenly drops 5 minutes. Expected cadence defines what counts as an "abnormal gap."

## 17. Common Mistakes and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Selected Never yet line still bridges 5 minutes | No explicit nulls, only missing timestamp rows | Inspect Time/Value; use Disconnect values if available |
| Selected Always so dashboard looks normal during outage | Line bridges across both sides of the gap | Return to Never/Threshold, add completeness panel |
| Threshold too small breaks every segment | Query step exceeds threshold | Check actual step in Query inspector, raise threshold reasonably |
| Threshold too large hides brief outages | Tolerance exceeds the gap you need to detect | Pick threshold matching cadence and data SLA |
| Disconnect values option not visible | Different version/plugin/visualization | Confirm Time series; encode nulls or use separate missing signal |
| Panel shows No data; changing Connect changes nothing | No series/points to bridge | Check query, time range, data source permissions, ingestion |
| `up` vanishes from panel instead of showing 0 | Target/series disappeared rather than scrape failing | Check service discovery and expected target inventory |
| `rate` curve stays continuous when raw metric loses scrapes | Rate window still holds older samples | Compare raw metric, `up`, `count_over_time`, window |
| Grafana displays 0 in gaps | Transformation/value mapping or query fills 0 | Inspect before/after transformation; separate missing from zero |
| Join introduces many nulls comparing Prometheus and Loki | Timestamps do not align exactly | Check join key, interval, and input data |
| Zooming out alters curve unexpectedly | Query step and rate window changed | Compare Query inspector; test fixed window when needed |
| Short error point invisible | Scrape missed event or evaluation points too sparse | Check raw samples, zoom in, use appropriate `min/max_over_time` |
| Duplicate line names obscure which series is missing | Labels or display name hidden | Format legend by service/instance/region |
| Gap coincides with deploy and is blamed on app outage | Could also be collector or query interruption | Cross-check metrics health, logs, traces, and deploy info |
| Clicked Apply, reloaded, lost settings | Forgot to Save dashboard | Save dashboard and reopen to verify |

## 18. Practice Exercises

### Exercise A — Distinguishing Nulls from Missing Timestamps

Based on datasets A and B in Section 3:

1. Identify how many **measured points**, **null rows**, and **timestamps with no row** exist.
2. With **Connect null values = Never**, predict the output for A and B.
3. Explain why **Disconnect values** or explicit missing-timestamp encoding is needed to represent B honestly.
4. If the entire series has no data, will Connect null values draw a new line? Explain.

### Exercise B — Choosing an Appropriate Threshold

The system scrapes every **20 seconds**, while Grafana returns query results at a **1-minute** step. Goal: do not bridge lines across gaps with no result points for **over 3 minutes**.

1. Should you base the disconnect threshold on **20 seconds** or **1 minute** for spacing between result points?
2. If you set threshold **30 seconds**, what happens to a normal curve?
3. When expanding the panel from 1 hour to 7 days and step becomes **10 minutes**, is a 3-minute threshold still appropriate?
4. Can you conclude a target is down solely because the line broke?

### Exercise C — Inspecting Prometheus Data

In Grafana Explore, using a Prometheus data source with a matching job:

~~~promql
up{job="checkout"}
~~~

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

Then:

1. Observe a period suspected of missing samples and note the time range.
2. Compare **up=0**, series returning no data, and sample counts in the window.
3. Check Query inspector, cadence, and target status.
4. Propose an independent panel or signal to detect when a target disappears from the expected list.

### Exercise D — Optional PostgreSQL Experiment

If your lab has a PostgreSQL data source, run the queries from Section 12:

1. On the table with nulls, test **Never → Always → Threshold**.
2. On the table missing two timestamps, test **Never → Disconnect values: Threshold** if available.
3. Use **Inspect → Data** to record the Time/Value pairs received by the panel.
4. Explain the difference between **the drawn line** and **actual values inside the data frame**.
5. Save the draft dashboard, reopen it, and verify settings persist.

## 19. Self-Check Questions

**Question 1.** A series has only two samples: 10:00 = 100 and 10:10 = 110; no null rows exist. Will setting **Connect null values = Never** guarantee the line breaks?

**Question 2.** Is **up=0** missing data? If the **up** series is completely absent, can you replace it with 0 for easier plotting?

**Question 3.** Why can **Connect null values = Always** never prove the service functioned normally between two samples?

**Question 4.** A panel query step is 5 minutes, yet **Disconnect values threshold = 2 minutes**. What outcome can occur?

**Question 5.** When `rate(counter[5m])` still returns numbers despite a short gap in the raw counter, does that prove no data was lost?

**Question 6.** After a transformation joins two backends, one field has null at 10:01. Can you be sure that backend's data failed at 10:01?

**Question 7.** A Loki query returns zero ERROR lines. Can that automatically be treated as proof of zero application errors or that logging still works?

### Suggested Answers

1. **Not guaranteed.** There are no null rows for Never to break on; inspect timestamp spacing, Disconnect values, or another missing-data encoding.
2. **up=0** is a valid metric value for a failed scrape. **No series** has multiple causes; never replace with 0 without matching definitions and evidence.
3. It only connects two measured points geometrically; it never creates samples inside the gap.
4. **Every segment may break** because normal consecutive points are already more than 2 minutes apart.
5. **No.** The rate window can still hold earlier samples; check raw metrics, `up`, and sample count.
6. **Not certain.** Null may come from unaligned timestamps or join settings; inspect pre-transformation data.
7. **No.** Errors might not have occurred, filters might mismatch, the stream might be absent, or ingestion might have failed.

## 20. Pre-Save Dashboard Checklist

- [ ] I know how often the source is expected to emit data and what **step** the panel queries at.
- [ ] I distinguish **0**, **null**, **missing timestamps**, **No data**, and **disappeared series**.
- [ ] I checked **Inspect → Data** and the raw query before changing line connection settings.
- [ ] I use **Connect null values** intentionally, not merely to make lines look smooth.
- [ ] I understand **Never** may miss long intervals without explicit nulls.
- [ ] I consider **Disconnect values** when real timestamps sit abnormally far apart.
- [ ] I tested Threshold settings across multiple time ranges and resolutions.
- [ ] I do not convert missing data into 0 without verified semantics.
- [ ] I do not infer intermediate values, healthy status, or availability from connecting lines.
- [ ] I verified raw metrics, scrape/ingest health, and query range windows.
- [ ] I configured units, legends, points, and annotations so unobserved periods remain clear.
- [ ] I have a path to Explore/Loki/Tempo when cross-signal incident investigation is needed.
- [ ] I clicked **Apply**, **Save dashboard**, reopened, and verified connect/disconnect settings persisted.
- [ ] The dashboard has an independent way to catch missing data when completeness is critical.

## 21. Key Takeaways

**Connect null values** determines **how lines render across null values** in Time series. Pick **Never** to leave breaks at nulls; **Always** to bridge across nulls; **Threshold** to bridge only gaps shorter than an accepted limit. When results **lack rows at missing timestamps**, inspect **Disconnect values** or represent missing timestamps explicitly—because Never alone may not suffice.

A continuous connecting line **does not prove data existed in between**. Reliable dashboards pair visual options with **data schema, query step, scrape interval, window calculations, raw data, and collection health indicators**. During incidents, surfacing unobserved gaps honestly catches problems early and prevents false conclusions from metrics, logs, or traces.
