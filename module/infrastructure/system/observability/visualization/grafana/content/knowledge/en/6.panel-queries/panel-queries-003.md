# Distinguishing Instant Queries from Range Queries

> **Chapter:** Panel Queries  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana panels to query metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. This lesson focuses on the differences between **Instant queries** and **Range queries**, how they interact with PromQL, time ranges, resolution, and visualization choices for monitoring and incident analysis.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Describe **Instant** as evaluating an expression at a single point in time and **Range** as evaluating the same expression across multiple consecutive timestamps.
2. Distinguish **query mode** from PromQL's **instant vector**, **range vector**, **range selector**, and the **dashboard time range**.
3. Choose Instant, Range, or a combination of both for Stat, Gauge, Table, and Time series across different operational scenarios.
4. Explain the effects of **start**, **end**, **step**, **scrape interval**, **`rate()` window**, **`$__interval`**, **`$__rate_interval`**, and reducers such as **Last non-null**.
5. Write PromQL for request rate, error rate, and p95 latency, and read results accurately in both modes.
6. Identify distorted results caused by missing data, sampling cycles, mismatched labels/variables, coarse steps, historical time pickers, or transformations.
7. Recognize differences when working with LogQL and TraceQL, avoiding applying the Prometheus model verbatim to all data sources.

**Decision question:** Do you need **a metric at a reference point in time**, or do you need **how the metric evolved over multiple points in time**?

## 2. Same metric, two different questions

Suppose the checkout system has an HTTP 5xx error rate metric. During on-call operations, an engineer asks two questions:

- **"What is checkout's current error rate?"** If "current" is defined as the rate calculated over the 5 minutes preceding the end of the time range, an **Instant query** answers directly.
- **"When did errors start rising over the past hour?"** This requires a time series of error rate over time, so a **Range query** must be used.

| Question | Appropriate mode | Suggested visualization |
|---|---|---|
| 5xx rate over the 5-minute window near the end? | Instant | Stat |
| At what time did errors rise and then drop? | Range | Time series |
| Requests/second at 14:45? | Instant | Stat or Table |
| Did traffic drop after deployment until now? | Range | Time series with annotations |
| Which region has the highest error rate at a given point? | Instant | Table/Bar chart |
| Was there a self-recovered 2-minute error burst? | Range, sufficient resolution | Time series |
| Current p95 latency vs. alert threshold? | Instant | Stat/Gauge |
| How did p95 change throughout 24 hours? | Range | Time series |

**Instant is not always "more real-time" or fresher than Range.** An Instant query can be evaluated at the end of a selected historical window; Range can cover the last 15 minutes. Data freshness depends on the evaluated timestamp and the state of the collection pipeline.

## 3. What is an Instant query?

For a Prometheus data source, an Instant query evaluates a PromQL expression **once at timestamp T**. The corresponding API is **/api/v1/query**, which accepts an optional **time** parameter. If no time is given, Prometheus usually uses the backend's current time; Grafana can send a timestamp based on the time picker.

Example expression:

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

When evaluated at **10:00**, Prometheus uses counter samples falling within the 5-minute window prior to 10:00, computes the rate, and returns **one value** per resulting group (here, one value after sum).

~~~text
09:40      09:45      09:50      09:55      10:00
  |----------|----------|----------|----------|
                                   [ rate 5m ]
                                              ^
                                        evaluated at T
                                              |
                                       one value/group
~~~

"Single" only means **one evaluation at T**. The expression can still consume **many samples inside the 5-minute window**, and the result can contain **multiple series** if grouped by region, service, or route.

An Instant query whose filter matches no series can return **No data**, which is completely different from returning a valid `0`. If T is in the past, the result describes that historical timestamp.

## 4. What is a Range query?

A Range query asks Prometheus to evaluate the expression repeatedly from **start** to **end**, spaced by **step**; the API is **/api/v1/query_range**.

For example, with **start=09:40**, **end=10:00**, **step=5 minutes**, the rate expression above is evaluated at 09:40, 09:45, 09:50, 09:55, and 10:00 if timestamps align that way.

~~~text
       09:40      09:45      09:50      09:55      10:00
         ●──────────●──────────●──────────●──────────●
         ^          ^          ^          ^          ^
   5m rate at T1    T2         T3         T4         T5

          Result: series of points over time.
~~~

**Each point still uses its own 5-minute lookback window before its timestamp.** A 1-hour Range query of **rate(counter[5m])** performs many evaluations of a 5-minute rolling window rate, **not one average rate over the whole 1-hour span**.

| Property | Instant | Range |
|---|---|---|
| Prometheus API | /api/v1/query | /api/v1/query_range |
| Evaluation time | One timestamp **T** | Sequence of timestamps from **start** to **end** |
| Time parameters | Optional **time** | **start, end, step** |
| Answers | Value at evaluation time | Trajectory of values over time |
| Common use | Current status / historical snapshot | Trends, spikes, before/after |
| Common panels | Stat, Gauge, Table | Time series, Table/Bar chart after processing |
| Risk | Misses spikes that already ended | Coarse step or reducers hide details |

**Range queries do not promise to return every raw sample.** Prometheus evaluates the expression at step timestamps; raw samples scraped by the backend between two steps do not necessarily appear directly in the output.

## 5. Three commonly confused PromQL concepts

### 5.1. Instant query is not synonymous with instant vector

**Instant query** and **Range query** refer to **when an expression is evaluated**.

**Instant vector** and **range vector** are **PromQL data types**:

| Concept | Meaning |
|---|---|
| Instant vector | Set of series, each having one sample at an evaluation timestamp |
| Range vector | Set of series, each having multiple samples across a time window |
| Instant query | Single evaluation at T |
| Range query | Repeated evaluation across a sequence of timestamps |

~~~promql
up{job="checkout"}
~~~

The expression above typically returns an **instant vector** at each evaluation. By contrast:

~~~promql
http_requests_total{service="checkout"}[5m]
~~~

is a **range vector selector** retrieving samples over a 5-minute window. The function below takes a range vector as input and yields an instant vector at each evaluation:

~~~promql
rate(http_requests_total{service="checkout"}[5m])
~~~

Running the exact same **rate(...)** expression in **Instant mode** evaluates once, whereas in **Range mode** it evaluates multiple times. Query mode and data type are two orthogonal dimensions.

### 5.2. Range selector [5m] is not the dashboard time range

In **rate(counter[5m])**, **[5m]** is the sample window used to compute the rate at **each evaluation timestamp**.

In the time picker **Last 1h**, **1h** is the viewing span selected by the user. A Range query over Last 1h might compute a 5m rate at dozens of timestamps; an Instant query over Last 1h might only compute a 5m rate at the end of that span.

Changing the time picker from Last 1h to Last 24h does not automatically change **[5m]** to [24h]. To use a dynamic window, you must use Grafana time variables and understand the consequences.

### 5.3. The time range can end in the past

If you select an absolute range **yesterday 10:00–11:00**, Instant typically evaluates at **11:00 yesterday**, not when you opened the browser. Range evaluates from 10:00 to 11:00 yesterday.

Therefore, you must check both **mode and time picker**, especially when a Grafana dashboard is used to investigate an older incident. Labeling a Stat panel "current" when it pulls from a historical time range is misleading.

## 6. Choosing modes in Grafana

In many Grafana versions, when using the Prometheus data source, the panel or Explore query editor offers **Range**, **Instant**, or **Both**; control names and placement may vary by version. Not every plugin has those exact three modes.

General workflow:

1. Open the dashboard and click **Edit panel**, or open **Explore**.
2. Select the Prometheus data source for the target environment and query with appropriate labels.
3. Choose the time range; clearly note whether it is **relative** or **absolute**.
4. Choose **Instant** to evaluate at the end timestamp, or **Range** to see trends. If choosing **Both**, inspect the two result types separately and do not merge them blindly.
5. Choose Stat, Time series, Table, or another suitable panel; inspect the query in table view and check the returned data.
6. Use Query Inspector when permitted to inspect timestamps, request payload, step, series count, and backend errors.

A single panel may hold multiple queries and multiple data sources. Verify every query individually, even if the panel title states a single overall purpose.

### 6.1. Instant for Stat, Range for Time series

Example **checkout request rate**:

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

- **Stat + Instant:** shows requests/second calculated over the 5 minutes preceding the end timestamp; useful during active on-call shifts.
- **Time series + Range:** shows requests/second across many rolling 5-minute windows throughout the range; useful to see when traffic changed.

Note: **http_requests_total** and its labels here are illustrative. If your system does not provide that counter, verify actual metric names and labels in Explore. When samples are missing, do not fabricate values just so the panel displays a number.

### 6.2. Range followed by Reduce in Stat

Stat can also receive a **Range query** and then apply a **Reduce** calculation such as **Last**, **Last non-null**, **Mean**, or **Max** to produce a single number.

| Configuration | Question actually answered |
|---|---|
| Stat + Instant | Value of the expression at the end timestamp |
| Stat + Range + Last | Final value in the returned series |
| Stat + Range + Last non-null | Final **non-null** value, which could be an old point |
| Stat + Range + Mean | Average of the queried points over the range |
| Stat + Range + Max | Maximum among returned query points, dependent on step |

**Instant** and **Range + Last** can be close, yet they are **not guaranteed equal**: the end timestamp may align differently to steps, data may arrive between queries, or the reducer may pick a different sample.

With **Last non-null**, a dangerous edge case occurs when a target stops reporting samples near the end. Stat still displays an old number even though Instant at `end` no longer has valid data. Consequently, monitor telemetry freshness and never treat Last non-null as proof that the system is healthy.

## 7. PromQL examples: state and trajectory

### 7.1. Request rate

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Instant gives one **requests/second** number at `end`; Range gives the corresponding rate series across multiple timestamps. At low traffic, `rate` can fluctuate; if a window contains too few samples, results may be empty. Cross-check with absolute request counts when needed.

### 7.2. HTTP 5xx error ratio

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod", status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

- **Instant:** returns the 5xx ratio near `end`, fitting a Stat describing current state.
- **Range:** reveals when the error rate spiked, how long it lasted, and whether it recovered.
- The ratio is on a **0–1** scale; a ratio of **0.05** should display as **5%**, not 0.05%.
- If the denominator is 0 or samples are missing, explicitly handle **no traffic** or **missing data**; never silently convert it to a healthy 0%.

An incident where errors spiked to 12% at 09:40 and ended at 09:50 may no longer show up in Instant at 10:00. A Range query from 09:30–10:00 will likely reveal the spike, depending on resolution and calculation window.

### 7.3. p95 latency from a classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout", env="prod"
    }[5m])
  )
)
~~~

Instant returns approximate p95 over the window preceding evaluation time; Range returns a rolling-window p95 series.

- The metric has the **seconds** suffix, so display it in an appropriate time unit.
- This expression targets a **classic histogram** with an **le** label; if the backend uses native histograms, use an expression matching that type.
- Do not average per-region p95 values to infer system-wide p95; aggregate buckets properly before computing the quantile.
- At low request counts, p95 can be unstable; always cross-check with traffic volume.

### 7.4. Breakdown by region

~~~promql
sum by (region) (
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Instant fits a **Table of regions at timestamp T**. Range returns **one line per region**, helping spot a region losing traffic or degrading ahead of others.

The **region** label must actually exist and have consistent semantics; avoid grouping into too many series by request ID or dynamic URLs, which causes high cardinality.

## 8. Start, end, step, and scraping intervals

Suppose Grafana requests a Range query for 10:00–11:00 with a 1-minute step; Prometheus scrapes every 15 seconds; the expression uses **rate(counter[5m])**.

| Parameter | Role |
|---|---|
| **start** 10:00 | First timestamp in the evaluation sequence |
| **end** 11:00 | Last timestamp in the evaluation sequence |
| **step** 1 minute | Spacing between consecutive evaluations |
| **scrape interval** 15 seconds | Interval at which Prometheus collects raw samples |
| **[5m]** | Input sample window for `rate` at each evaluation |
| **refresh interval** 30 seconds | How often the browser re-runs the query if auto-refresh is on |

Including both endpoints, the theoretical evaluation count is **61**. That **does not mean** the backend only has 61 raw samples: Prometheus may have scraped roughly 240 times in an hour.

- **Reducing step 60s → 15s** evaluates the query more frequently, without creating new raw samples.
- **Increasing step 60s → 5m** reduces point count; short fluctuations between steps can be missed.
- **Shrinking rate window 5m → 30s** makes the calculation more responsive, but also more prone to missing samples and noise with a 15s scrape interval.
- **Increasing dashboard range 1h → 24h** widens historical scope; depending on step selection, it may increase backend load.
- **Increasing browser refresh** only runs the query more often; it does not make exporters emit or Prometheus scrape faster.

### 8.1. Grafana time variables

| Variable | Common meaning | Warning |
|---|---|---|
| **$__interval** | Dynamic resolution/grouping based on time range and panel width | Not necessarily equal to scrape interval |
| **$__interval_ms** | Same interval in milliseconds | Use the right unit type in expressions |
| **$__rate_interval** | Recommended window for `rate()/increase()` with Prometheus | Usually accounts for interval and scrape/Min step to ensure enough samples |
| **$__range** | Dashboard span formatted as a duration | Not synonymous with Range evaluation count |
| **$__range_s** | Dashboard span in seconds | Needed when an expression requires a number |

Example:

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[$__rate_interval])
)
~~~

Using **$__rate_interval** usually makes sense so rate charts remain computable as users change the time range. However, if comparing identical fixed 5-minute windows before/after an incident, you can use **[5m]** and document that meaning in the panel.

### 8.2. Pitfall with $__range

~~~promql
increase(http_requests_total{service="checkout"}[$__range])
~~~

- **Instant:** can represent counter growth across the entire dashboard span before `end`.
- **Range:** timestamps are evaluated repeatedly, **each using a lookback window equal to the entire dashboard span**, rather than each point showing "total from dashboard start up to now".

Separate the **input data window** from the **number of evaluations** to avoid miscalculations.

### 8.3. Why can spikes disappear?

Suppose errors spiked only from **10:02 to 10:03**, and a Range step of 10 minutes picks **10:00** and **10:10**. If computing `rate(...[5m])`, the last window is **10:05–10:10**, which misses the error burst. The chart can miss the spike even though the event was collected.

During investigation:

1. Narrow the time range around the suspected spike.
2. Increase resolution carefully via **Max data points / Min interval / step**.
3. Inspect raw samples or alternative queries if needed.
4. Check retention, downsampling, and collection limits of the data source.

Lowering the step to tiny intervals cannot recover granularity that the ingestion source never stored.

## 9. Comparing Prometheus APIs

For example, with Prometheus on the host at **http://localhost:9090**, using **curl.exe** on Windows. If Prometheus does not publish a port to the host, this URL is unreachable; call it from a location with proper connectivity.

**Instant query** at backend current time:

~~~powershell
curl.exe -G "http://localhost:9090/api/v1/query" --data-urlencode "query=up"
~~~

**Range query** with illustrative UTC timestamps:

~~~powershell
curl.exe -G "http://localhost:9090/api/v1/query_range" --data-urlencode "query=up" --data-urlencode "start=2026-12-08T03:00:00Z" --data-urlencode "end=2026-12-08T04:00:00Z" --data-urlencode "step=60s"
~~~

Replace the illustrative span with an actual time window containing lab samples. **Instant vector queries** usually return a response with **resultType: vector**, where each series has a **value** field. **Range queries** for vectors usually return **resultType: matrix**, where each series has a **values** field containing a list of timestamp/value pairs. Final return types still depend on the expression; read the actual **resultType** before drawing conclusions.

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"job": "prometheus", "instance": "prometheus:9090"},
        "value": [1780000000, "1"]
      }
    ]
  }
}
~~~

This is a **structural example**, not an actual response retrieved from a lab. Actual values, labels, and timestamps will differ.

## 10. When results of the two modes look contradictory

### 10.1. Instant is normal, Range shows errors

Checkout had an error spike from 10:15–10:20; when on-call opens the dashboard at 10:40, the 5m Instant rate is back down to 0.1%. The Range time series can still show a 10% peak at earlier timestamps. **Both are accurate for their respective questions and evaluation timestamps.**

### 10.2. Instant shows No data, Range Stat still shows a number

The target stopped emitting telemetry, yet Stat uses **Last non-null** from Range. It can pull the point right before data stopped. Instant at `end` returns No data because no valid series remain.

**How to handle:** check **sample freshness**, target scrapes, pipeline, and reducer. Never treat stale numbers as proof of current health.

### 10.3. Range shows an old series line, Instant sees no series

One region stopped emitting metrics mid-range. Range still has data in the first half; Instant at the end of the range lacks that series. Check service discovery, label changes, missing samples, and data transformations. **Do not conclude the region stopped having errors** simply because the series vanished.

### 10.4. Different evaluation timestamps and query steps

Range may align its final timestamp to a step boundary; Instant queries at a slightly different timestamp. With a window-sensitive expression like 1m rate, two values can differ even with identical filters.

**How to handle:** align exact time, window, step, labels, data source, refresh synchronization, and query expressions.

### 10.5. Stat looks wrong due to units or transformations

A ratio of **0.05** must display as **5%** using the 0–1 percentage unit. If you choose the 0–100 percentage unit, the panel displays 0.05%. This discrepancy comes from **formatting**, not Instant/Range.

## 11. Do Loki and Tempo work like Prometheus?

### 11.1. LogQL metric queries

Loki can return **metric queries** computed at one timestamp or across multiple timestamps, depending on API/query type and Grafana version. For example, a stream with labels **service_name** and **env**, where JSON logs contain a **level** field:

~~~logql
sum(
  rate(
    {service_name="checkout", env="prod"}
    | json
    | level="error"
    [5m]
  )
)
~~~

- **Instant:** rate of **log errors/second** in the window near T.
- **Range:** series of log errors/second over time.
- A single request can emit multiple logs or none; do not equate **log error rate** with **HTTP error rate**.

### 11.2. Log queries return log lines

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

When inspecting logs from 10:15–10:20, you must query the **range containing records**, noting line limits, sort order, and stream labels. Timestamped log entries are not equivalent to a PromQL Range query evaluating an instant vector per step. Use the log view/Explore mode suited to the Loki query type.

### 11.3. TraceQL searches traces within a time span

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Grafana can use the time picker to constrain **which traces are searched** in Tempo. This is not by default Prometheus's evaluate-at-each-step `query_range` algorithm. Some Tempo versions support TraceQL metrics and specialized query types; verify against your deployed data source and features.

Use a **Range Time series** from Prometheus to locate the error window, then open **Loki** on the spike's time range, and inspect **Tempo traces** with matching trace IDs. Logs and traces must be ingested and correlated with proper labels, timestamps, and trace IDs; Grafana cannot fabricate correlation if instrumentation is missing.

## 12. Investigation scenario: a self-recovered incident

Suppose checkout was deployed at **14:20**, errors spiked from **14:23 to 14:28**, and the system recovered at **14:35**. On-call opens the dashboard at **14:45**.

| Signal | Instant at 14:45 | Range 14:10–14:45 |
|---|---|---|
| 5m 5xx rate | Likely back to normal | Likely reveals spike right after deploy |
| RPS traffic | Shows near-end level | Reveals whether traffic dropped when errors started |
| p95 latency | Likely recovered | Shows whether p95 rose alongside errors |
| Region/version | Labels present at final timestamp | Identifies regions/versions with error data during the incident |
| Deploy marker | Lacks historical context | Allows correlating change timing against signals |

~~~mermaid
flowchart TD
    A["5xx error alert"] --> B["Instant: are errors still happening now?"]
    B --> C["Range: when did errors start and end?"]
    C --> D{"Spike inside the range?"}
    D -->|Yes| E["Isolate time, env, region, version"]
    D -->|No| F["Check range, step, freshness, and query"]
    E --> G["Open Loki logs and Tempo traces for the same range"]
    G --> H["Evaluate hypothesis, execute runbook"]
    F --> H
    H --> I["Verify recovery using both Instant and Range"]
~~~

A spike coinciding with a deploy timestamp is a **temporal correlation**, not proof that the deployment caused the incident. After opening logs and traces, the on-call engineer must check error codes, dependencies, versions, and blast radius before deciding on a rollback per procedure.

## 13. Lab: one expression, two query modes

### 13.1. Prerequisites

Prepare Grafana connected to Prometheus with query permissions. Many labs have Prometheus scraping itself; use the **up** metric so the exercise does not depend on checkout.

If there is no **prometheus** job, run the query **up** to list existing jobs and substitute the actual labels in your lab. Do not assume a data source automatically has data merely because it is configured in Grafana.

### 13.2. Step 1 — Instant

1. Open **Explore** and select the Prometheus data source.
2. Select **Last 1h**.
3. Run:

~~~promql
up{job="prometheus"}
~~~

4. Choose **Instant**.
5. Record the value, job/instance labels, and evaluation timestamp.

If it returns **1**, Prometheus successfully scraped the specified target in the sample used for this evaluation. It **does not** prove the target stayed healthy for the whole hour or that the checkout app is healthy.

### 13.3. Step 2 — Range

1. Keep the expression, data source, and time range.
2. Switch query type to **Range**.
3. Observe the graph over time; if the target scraped cleanly throughout, the line may remain flat at 1.
4. If there are **up=0** segments or **No data**, examine the difference between a failed scrape and a missing series.
5. Compare values at individual steps against the Instant value at `end`.

There is no need to induce an artificial outage. Even a flat line at 1 proves **Range produces multiple points**, while Instant evaluates **one timestamp**.

### 13.4. Step 3 — Change time range and step

- Toggle between **Last 15m** and **Last 24h**; observe point counts and query duration.
- Test **Max data points**, **Min interval**, or step if the UI exposes them.
- Document why the curve can lose detail as step increases.
- Pick an **absolute historical range** and run Instant; explain why the `end` timestamp differs from current time.

Avoid intentionally querying massive series sets with ultra-small steps on shared systems.

### 13.5. Step 4 — Two Stats and reducers

Create two Stat panels:

- **Stat A:** Instant with expression **up{job="prometheus"}**.
- **Stat B:** Range, Reduce **Last** or **Last non-null**.

If the target constantly emits data, both may read 1. Document situations where they could diverge: shifted evaluation timestamps, telemetry loss, reducer selection, or transformations. **Never replace No data with 0** to force two panels to match.

### 13.6. Step 5 — If you have the checkout demo

Use the real request counter metric available in the lab. Send a burst of requests **to the lab demo app**, record start/end times, then:

1. Use Instant 5m rate to check speed at the end timestamp.
2. Use Range with the same expression to view the traffic burst.
3. Once the burst finishes and the 5-minute window passes, Instant may drop near 0 while Range still displays the peak.
4. Cross-check scrape interval, sample count, query step, and time range.

Do not generate test traffic against production without authorized procedures. If the lab lacks the metric or app, explicitly record **not verified end-to-end**.

### 13.7. Result recording template

| Step | Mode | Dashboard range | What to explain |
|---|---|---|---|
| 1 | Instant | Last 1h | Value at `end`, does not represent the entire 1h |
| 2 | Range | Last 1h | Sequence of timestamps and target status |
| 3 | Range | 15m, 24h | Step/resolution differences |
| 4 | Instant vs. Range + Reduce | Same range | When Last/Last non-null differs from Instant |
| 5 | Instant and Range of rate() | 30m | Rate at `end` vs. load-test trajectory |

**Pass:** the learner clearly states the **evaluation timestamp**, **input sample window**, **step**, and **the question each panel answers**, backed by actual results from Explore.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Instant to ask "when did errors start?" | Loses historical context | Switch to Range, pick range covering incident |
| Thinking Instant uses only one sample despite `rate(...[5m])` | Misinterpretation | Separate evaluation count from sample window |
| Treating Range as all raw samples | Misunderstands step impact | Check expression and `query_range` |
| Using `$__range` for every rate/increase query | May create huge rolling windows | Choose `[5m]` or `$__rate_interval` per intent |
| Coarse step, missed spike | Misses brief outage | Narrow range, increase resolution appropriately |
| Ultra-fine step, too many series | Query timeout or backend overload | Aggregate, filter labels, increase step |
| Stat Last non-null shows stale number | Thinks telemetry is alive | Show freshness and No data state |
| Ratio 0.05 displayed as 0.05% | Misjudges error severity | Pick percentage unit matching scale |
| Historical time picker called "current" Stat | Decisions based on stale info | Label `end` timestamp and time shift clearly |
| Comparing two queries with different filters | Wrong conclusions about mode | Align expression, data source, variables, and time |
| Applying PromQL mental model to log/trace queries | Drops records or misinterprets output | Pick query type per Loki/Tempo semantics |
| Coercing No data into 0 | Hides broken pipeline | Distinguish missing samples from zero traffic |

## 15. Exercises

### Exercise A — Choose the mode

Pick **Instant**, **Range**, or **a combination** and explain:

1. "What is the error rate over the last 5 minutes?"
2. "Were there any brief outages during the last shift?"
3. "Which region had the highest requests/s at 11:00?"
4. "Did p95 latency rise after deploy and when did it recover?"
5. "Did the rollback work and how long did recovery hold?"

**Hint:** 1 and 3 fit Instant at a reference timestamp; 2 and 4 need Range; 5 requires combining current state and post-rollback trajectory.

### Exercise B — Two time dimensions

Dashboard **Last 1h**, expression **rate(http_requests_total[5m])**. Answer:

1. When does Instant evaluate?
2. Which sample window is needed?
3. With a 1-minute step, how many times does Range evaluate if endpoints align cleanly?
4. Does Range automatically compute a rate over the full 1 hour?
5. Does changing the dashboard to Last 24h automatically change `[5m]` to `[24h]`?

**Hint:** `end` is the typical Instant evaluation point; 5-minute window prior to `end`; 1-hour Range at 1-minute step evaluates roughly 61 times, each using its own 5-minute window. `[5m]` does not change automatically.

### Exercise C — Stat No data, Range holds old point

A Range + Last non-null Stat shows 1, while Instant **up{job="checkout"}** returns no series. List at least four hypotheses: target lost samples, staleness, different evaluation timestamps, different queries/filters, reducer picking an older point, or backend/data source error. State how to verify each hypothesis before making an operational conclusion.

### Exercise D — Finding a missed spike

Prometheus scrapes every 15 seconds; errors rose for only one minute at 10:02; the Time series Range query has a 10-minute step and expression **rate(counter[5m])**.

Explain why the graph might miss the spike, why reducing step can help, and why reducing step still cannot fix a pipeline that never collected the data.

### Exercise E — Pivoting from metric to logs/traces

A Range query shows errors rising at 14:24, but on-call opens Loki for 14:45–15:00 and sees no error logs. State the right steps: adjust time range to cover 14:24, align service/env, query logs by actual labels, find `trace_id` and open Tempo in the matching window; verify ingestion/sampling if data is still absent.

## 16. Pre-save panel checklist

- [ ] Clear whether the question needs a **single point** or a **multi-point trajectory**.
- [ ] Data source, labels, variables, environment, and access permissions are correct.
- [ ] For Prometheus, Instant/Range mode is distinguished from instant/range vector types.
- [ ] Start, end, step, and **`rate()/increase()`** window make sense.
- [ ] Checked scrape interval and sample freshness; No data is not confused with 0.
- [ ] Resolution is fine enough to catch target spikes without overloading queries.
- [ ] Stat using Instant or Reduce is named accurately for its semantics.
- [ ] If using Last non-null, a warning about stale data is documented.
- [ ] Units, thresholds, legends, and panel descriptions align with the query.
- [ ] No panel override/time shift disguises historical results as current.
- [ ] Loki logs and Tempo traces are investigated with matching time ranges and native query types.
- [ ] Verified results in Explore/Query Inspector along with data source limitations.

## 17. Key takeaways

**Instant** answers: "What does the expression produce **at timestamp T**?" **Range** answers: "What does it produce **across timestamps between start and end**?" Both can use functions like **rate(counter[5m])** that consume multiple input samples; query mode and calculation window are separate concepts.

In Grafana, Instant suits **state at a reference time**, while Range suits **trends and historical analysis**. Combining both helps on-call responders see current blast radius without missing spikes that already resolved. Metrics are trustworthy only when viewers understand the time range, step, freshness, formula, and data source boundaries.
