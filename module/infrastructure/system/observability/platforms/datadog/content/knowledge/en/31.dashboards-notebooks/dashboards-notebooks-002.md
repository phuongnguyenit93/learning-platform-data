# Choosing Timeseries, Query Value, Table, Toplist, and Heatmap

A useful Datadog dashboard helps operators answer specific questions from metrics, logs, or APM. The same data source can produce a time line, a single number, a multi-column table, a ranked list, or a distribution map. Each form keeps one part of the information prominent while making other parts harder to see.

This lesson belongs to the **Dashboards and Notebooks** chapter and guides choosing among five widget types based on operational questions, data shape, and aggregations. All `lab.*` metrics, tags, numbers, and scenarios are fabricated for illustration. Queries are reference configurations for a lab with matching data; this article does not send metrics, create dashboards, or modify monitors in a Datadog account.

## 1. Choose Widgets from the Question to Answer

Before opening the editor, write a question with a subject, scope, and timeframe. "Does Checkout have a problem?" is broad; "At what time did checkout latency start rising in the past 30 minutes?" immediately points to viewing a trend over time.

| Question | Preferred widget | Information kept prominent | Information to supplement elsewhere |
|---|---|---|---|
| When did a metric start rising, and for how long? | Timeseries | Chronology, peaks, trends, and gaps | Distribution inside an aggregated value |
| What is the representative value for this window? | Query value | A single readable number with unit and clear aggregation meaning | Full progression within the window |
| What are the traffic, errors, and latency per service/region? | Table | Multiple columns on the same group of entities | Temporal relationships between variables |
| Which groups rank highest/lowest by a metric? | Toplist | Ordering and relative differences between groups | Groups cut off outside the list |
| How does the value distribution change shape over time? | Heatmap | Common bands, spread, multiple clusters, and distribution tails | Exact identity of the group causing a band |

This selection guide is for investigation, not a hard limit on all product options. Depending on the data source and available features, the editor may offer additional display modes. Refer to [Widget Types](https://docs.datadoghq.com/dashboards/widgets/types/) to cross-check current widget types.

You do not need to put all five types on every dashboard. Choosing fewer widgets where each leads to a clear decision is usually easier to use than repeating the same number in multiple forms.

## 2. Visualization Form Follows Data Decisions

A nice-looking chart can still give the wrong answer if the query already discarded essential information.

```mermaid
flowchart TD
    A[Operational question] --> B[Data source and collected scope]
    B --> C[Environment, service, and time filters]
    C --> D[Entity grouping and aggregation]
    D --> E{Which shape needs preserving?}
    E -->|Progression over time| F[Timeseries]
    E -->|One representative number| G[Query value]
    E -->|Multiple columns per group| H[Table]
    E -->|Ranking| I[Toplist]
    E -->|Distribution over time| J[Heatmap]
```

For metric queries, distinguish:

- **Space aggregation (across groups):** summing requests across instances or averaging CPU across hosts; whether to split by `region` or `host`.
- **Time aggregation:** combining points within each interval for plotting, then optionally reducing the whole window into one value.
- **Post-query arithmetic:** computing ratios, converting units, or combining selected series.

Datadog describes filters, grouping, time aggregation, and space aggregation in [Querying](https://docs.datadoghq.com/dashboards/querying/). For any new widget, read both the query and the widget's reducer option; a metric name alone does not show all of these calculations.

For example, `avg` across hosts and `max` over 30 minutes answers "peak of the cross-host average." It does not automatically become "what was the highest CPU a single host reached." Writing this explanation in plain language helps catch mismatches before styling the widget.

## 3. Lab Data Conventions Used Throughout

Suppose the checkout application emits the following metrics in the `env:lab` environment:

| Fabricated metric | Assumed type and unit | Data meaning |
|---|---|---|
| `lab.checkout.requests` | COUNT | Completed requests in each submission interval |
| `lab.checkout.errors` | COUNT | Failed requests belonging to the request set above |
| `lab.checkout.request.duration` | DISTRIBUTION, milliseconds | One duration observation per request in the selected set |
| `lab.worker.cpu_pct` | GAUGE, values 0–100 | CPU percentage of each worker |
| `lab.worker.queue_depth` | GAUGE, item count | Queue length at the time of measurement |

Metrics have pre-designed tags such as `env`, `service`, `region`, and `host` where appropriate. Only group by tags that actually exist, are stored, and are queryable. Do not add request ID or user ID just to get more rows in a table.

`lab.checkout.requests` in this lesson is an interval count, not a cumulative counter since process start. If real data uses a cumulative counter, configure proper handling at ingestion; changing widgets will not fix a metric with mismatched semantics.

For duration distributions, percentile examples require the corresponding percentile feature to be enabled and the needed tags to be queryable. Cross-check [Distributions](https://docs.datadoghq.com/metrics/distributions/). If only average duration is emitted as a gauge, you cannot recover the original request distribution from that average.

Units are declared specifically for the lab. When using real built-in metrics, check metadata instead of guessing that all durations are milliseconds or all CPU values fall within 0–100.

## 4. Timeseries: Choose When Chronology Is the Core Answer

Timeseries fits questions about start times, cycles, short peaks, recovery, and changes after a deployment marker. Datadog supports line, area, and bar displays in [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

Example tracking requests/second for the whole checkout lab:

```text
sum:lab.checkout.requests{env:lab,service:checkout}.as_rate()
```

With the assumed COUNT metric above, the goal is to sum traffic from matching sources and represent it as a rate. Give it a title like **Checkout — requests/sec — lab**. Do not call it "Total requests 30m" because the Y-axis and calculation express a different quantity.

To check whether one host is under higher load than the rest:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}
```

The query keeps each host as a separate series. Removing `by {host}` lets the average line hide an overloaded host. Switching from line to bar still cannot recover host detail once it has been aggregated away.

Choose the display style by meaning:

| Display style | Useful when | Detail to read carefully |
|---|---|---|
| Line | Comparing progression of a few groups over time | Connected segments do not prove continuous measurement at every instant |
| Bar | Viewing volume generated per interval | Width and height tie directly to interval and aggregation |
| Area/stacked area | Viewing contributions of additive groups | Top height is the cumulative sum of layers |

Stacked area fits presenting traffic contribution by region if groups do not overlap. Do not stack p95 latency lines, error rates of multiple services, or CPU percentages across hosts and interpret the top as "overall p95/rate/CPU." Those metrics require their own valid formulas.

Limit the number of simultaneous lines so names and trends stay readable. If hundreds of hosts overlap every time you open the chart, consider filtering, splitting into smaller groups, or shifting the question to ranking/distribution. Hiding the legend does not make the data less complex.

If adding deployment events to the timeline, use them to form hypotheses. Two signals changing close together do not prove one caused the other; you still need to check service scope, versions, and concurrent changes.

## 5. Resolution Changes What You See on a Timeseries

A longer window requires aggregating more points for display. Datadog applies rollups automatically; custom intervals are also subject to query-enforced minimum intervals. See [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Fabricated example of a host's CPU over five consecutive measurements:

```text
20, 20, 100, 20, 20  percent
```

The average of the five samples is 36%, while the max is 100%. If the question is "where does CPU normally sit," average helps; if the question is "were there short spikes," averaging over large intervals can make spikes hard to spot. The two readings serve two different purposes.

Illustrative query for a gauge per host:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}.rollup(max,60)
```

Here `rollup(max,60)` expresses the intent to keep the max in a 60-second interval when that interval is permitted. Do not interpret it as the max across all requests or all hosts; the preceding parts preserve the chosen metric semantics and grouping.

Do not mechanically copy gauge rollup arguments to a distribution. Distributions have their own aggregation mechanisms; read the metric type documentation and inspect options offered by the editor.

When comparing two points on a graph, check the aggregation interval, late-arriving data, and incomplete intervals. A lower final point may mean the bucket lacks complete data. Zooming into a narrow range reveals retained detail, but it cannot reconstruct measurements that were never collected.

## 6. Query Value: One Number Must Include the Aggregation Name

Query value works well for a single number meant for quick reading. The widget can fetch the latest reported value or aggregate over the window; `avg`, `min`, `sum`, `max`, `last`, and some percentiles depending on source have different meanings. See [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

With a fabricated queue depth series:

```text
2, 8, 30, 4, 1  items
```

| Reducer | Illustrative value | Question answered |
|---|---:|---|
| `last` | 1 | What was the last reported point in the window? |
| `max` | 30 | What was the largest value among the considered points? |
| `avg` | 9 | What is the average of these five equally weighted points? |
| `sum` | 45 | What is the sum of the five sample values? |

`sum = 45` does not mean 45 items were processed: queue depth is a state, and a single item can remain in the queue across multiple measurements. For this gauge, titles like **End-of-window queue depth — items** or **Max queue depth — 30m** are clearer than a giant number just labeled "Queue."

Total requests in 30 minutes, by contrast, can use a count query:

```text
sum:lab.checkout.requests{env:lab,service:checkout}.as_count()
```

Choose `sum` as the window-wide reducer to count the sum of matching interval counts and verify the result against lab data. `as_count()` and `as_rate()` affect interval aggregation; see [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

`last` means the last point present in the result, not a guarantee of a value measured at the exact current second. If data stops arriving, a normal-looking number still needs to be read alongside data freshness and collection health.

You can add a background trend for context, but when you need to pinpoint error onset or recovery time, place a full-sized timeseries rather than forcing viewers to guess from a tiny background sparkline.

## 7. A Single Ratio or Percentile Requires the Right Dataset

Widgets cannot fix a formula whose meaning differs from the question. Two common mistakes are averaging ratios with different denominators and averaging percentiles to call it an overall percentile.

Example error rates of two regions in the same window:

| Hypothetical region | Requests | Failed requests | Error rate |
|---|---:|---:|---:|
| east | 1,000 | 100 | 10% |
| west | 10 | 5 | 50% |

The simple average of the two rates is 30%. The error rate across all requests is:

```text
100 × (100 + 5) / (1,000 + 10) ≈ 10.40%
```

Those are two different questions. To get the window-wide error rate, prepare total errors and total requests over the same scope, then divide those totals. Do not assume `avg` of a time-varying rate line gives the equivalent result. When configuring formulas in a widget, check both how each query is reduced and when division is applied using a lab dataset with known results.

If the denominator is 0 or data is missing, describe that state. Automatically replacing it with 0% can make viewers think there was traffic and all requests succeeded.

For latency distribution:

```text
p95:lab.checkout.request.duration{env:lab,service:checkout}
```

On a timeseries, understand this as the p95 of each time bucket. If you want a Query Value for the window-wide p95, select the full-timeframe percentile capability supported by the distribution source; do not apply `avg` to p95 points and rename the alias to "period p95." This capability is described in [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Similarly, averaging the p95 across multiple hosts does not produce the p95 of all requests. You need appropriate distribution data to compute over the target observation set. If the source only emits pre-computed per-host p95 gauges, state accurately that the widget aggregates existing p95 values.

## 8. Table: Multiple Measurements for the Same Group of Entities

Choose a table when viewers must compare multiple attributes before deciding. For example, high traffic alone is not enough to decide which service needs priority; you may also need error count, error rate, and latency.

Illustrative table for a 30-minute lab window:

| Region | Total requests | Total errors | Error rate | p95 duration |
|---|---:|---:|---:|---:|
| east | 50,000 | 100 | 0.20% | 240 ms |
| west | 10,000 | 300 | 3.00% | 950 ms |
| central | 2,000 | 0 | 0.00% | 160 ms |

Investigators see that west has less traffic than east but higher errors and latency. A toplist by traffic alone would not highlight the same priority.

In Datadog, tables have query/formula columns and grouping by tags. Column queries run independently and are joined by matching groups, so `N/A` can appear if group sets do not overlap sufficiently. Raising query limits where appropriate and choosing a driving sort column helps reduce this issue; see [Table Widget](https://docs.datadoghq.com/dashboards/widgets/table/).

Illustrative underlying queries for two count columns by region:

```text
A = sum:lab.checkout.requests{env:lab,service:checkout} by {region}.as_count()
B = sum:lab.checkout.errors{env:lab,service:checkout} by {region}.as_count()
```

For window totals, set the appropriate full-window aggregation for count columns. `A` and `B` here are labels explaining configuration, not literal syntax for a single metric query to paste into a search box.

For the duration column, keep the same filters and group keys. Only use the corresponding percentile aggregation if the source/widget supports it; do not substitute average while keeping the p95 header.

A service with a count row but missing duration may lack duration with the same tags, have delayed duration data, lack percentile readiness, or fall outside the limit. `N/A` does not mean duration is 0 or the service has no errors.

Give columns names that include units or descriptions in the widget. **Total requests**, **Total errors**, **Error rate (%)**, and **p95 (ms)** are easier to read than `query1`, `query2`, `formula1`, and `duration`.

Extra columns should only aid decisions. If viewers must scroll horizontally across dozens of columns to find a service, split the table by question or use links to drill down. Adding every available piece of data does not necessarily make a table more useful.

## 9. Toplist: Rank by a Meaningful Criterion

Toplist works when you need the highest or lowest groups: high-CPU hosts, high-error regions, deep queues, or services contributing the most requests. Datadog allows grouping by tags and using absolute or relative modes for applicable data types; relative mode applies to count data. See [Top List Widget](https://docs.datadoghq.com/dashboards/widgets/top_list/).

Example finding hosts with high CPU peaks in the lab window:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}
```

Then choose the `max` reducer if the question is which host had the largest CPU peak. Choose `avg` to rank by window average, or `last` to rank by the last reported point. With the same underlying query, this choice can reverse the order completely.

Fabricated example:

| Host | Average CPU | Max CPU | Last CPU |
|---|---:|---:|---:|
| worker-a | 40% | 100% | 20% |
| worker-b | 75% | 80% | 78% |

By max, worker-a ranks first; by average or last point, worker-b ranks first. The title **Top hosts by max CPU — 30m — lab** makes the ranking criterion verifiable.

A toplist by total errors answers "which group has the most errors," not "which group has the highest error rate." Rates need a proper denominator; a group with 1 error out of 1 request differs from a group with 10,000 errors out of a million requests in both impact and statistical reliability.

If showing only top 10, a host's absence may mean it fell outside the top 10, lacks metrics, or missed a filter. Do not interpret unseen hosts as healthy.

In relative mode, check the denominator the widget uses and group limits. Do not label it "percentage of entire system" before confirming the dataset used as denominator. To inspect contribution, you can place the scope-wide total count next to the ranked list.

Toplist shows where to start investigating. After selecting a host or region, open a timeseries with the same filters to see whether the condition is sustained or just a brief spike.

## 10. Heatmap: Read Distributions Over Time

Heatmap helps when an average line or single percentile does not adequately describe the data's shape. For latency distribution over time, the horizontal axis shows time; the vertical axis is the latency value range; cell color indicates data concentration in that bin per the selected query/mode.

Datadog supports heatmaps for distribution metrics and OpenTelemetry histograms, and can also show distributions of aggregated values across metric groups. Distinguish between distribution of points and distribution of grouped values in the configuration. See [Heatmap Widget](https://docs.datadoghq.com/dashboards/widgets/heatmap/).

The fabricated bin table below simulates what you want to observe, not a screenshot or widget output:

| Latency band | 10:00 | 10:05 | 10:10 | 10:15 |
|---|---:|---:|---:|---:|
| Above 500 ms | 10 | 20 | 300 | 20 |
| 100–500 ms | 40 | 40 | 100 | 40 |
| Under 100 ms | 950 | 940 | 600 | 940 |

Each column has 1,000 hypothetical observations. At 10:10, the share of requests above 500 ms clearly rises. On an appropriate heatmap, a band in the high-latency zone will stand out. Afterward, you still need to query split by collected region, endpoint, or version tags to locate the related group.

Patterns that can suggest investigation directions:

- Common band shifting steadily upward: most observations are slowing down within the query scope.
- Two distinct bands: there may be two behavioral cohorts; look for the splitting attribute.
- Sparse tail stretching high: a small fraction of observations have large latency.
- High band appearing after a milestone: form a hypothesis about a change at that time and check other sources.

These are shape interpretations, not automatic diagnoses. Two bands do not automatically prove two versions are the cause; they could be two endpoints, cache hits/misses, network zones, or another grouping.

Darker color does not mean an error state by default. If color represents observation count in a bin, a fast band with heavy traffic can also be dark. Read the legend and tooltip to know what color means in the widget in use.

A cell with zero observations also differs from an entire interval with no telemetry. Check request count or coverage metrics to tell "no requests fell in this bin" apart from "no data was collected."

## 11. Request Distribution vs. Host Distribution Answer Two Different Questions

Suppose one host handles 10,000 requests and another handles 10 requests. If you take one CPU average or one latency average from each host and plot their distribution, each group value represents one host per that aggregation. It does not carry weights of 10,000 and 10 requests like the distribution of original requests.

| Heatmap input data | Entity being distributed | Appropriate question |
|---|---|---|
| Duration distribution containing per-request observations | Durations within the matching observation set | Which latency bands do requests cluster in over time? |
| CPU gauge aggregated and grouped by host | Representative CPU values per host in each interval | Are many hosts at low or high CPU levels? |
| Per-host computed latency averages | Host averages | How widely do averages vary across hosts? |

Do not rename the last row's title to "distribution of all requests." Stored averages do not retain enough information to recover the original request latency tail.

If you need each row to be a specific host and color to show that host's CPU over time, that is a different need. Datadog has [Heatgrid Widget](https://docs.datadoghq.com/dashboards/widgets/heatgrid/) for timeseries grouped by tag into rows. Within the scope of this lesson's five widgets, timeseries or tables can also help preserve host identity when group counts are moderate.

Heatmaps preserve distribution shape but usually do not keep per-point host labels like a ranked table. That is why a heatmap often pairs with a group drilldown to turn "there is a slow tail" into an actionable investigation scope.

## 12. Choose Scales and Viewports to Keep What Matters Visible

If most latencies are 20–100 ms but occasionally reach tens of seconds, a linear axis can make the common band hard to read. Another scale or two clearly scoped widgets can help observation, provided descriptions stay clear so viewers do not compare distances using linear-axis habits.

Heatmaps offer Y-axis bounds and scale options. Cropping the visible range can hide the tail from viewers; see [Heatmap Widget](https://docs.datadoghq.com/dashboards/widgets/heatmap/). Do not equate "outliers are no longer visible after adjusting the axis" with "outliers stopped occurring."

For query values, color rules must follow the raw value the rule evaluates. If the base unit is nanoseconds but the number autoformats to seconds, rule thresholds must still use the base unit per [Visual formatting rules](https://docs.datadoghq.com/dashboards/widgets/query_value/#visual-formatting-rules).

In the lab example using milliseconds, a threshold of 500 means 500 ms. Another metric in seconds needs 0.5 for the same amount of time; a metric in nanoseconds needs a correspondingly scaled value. Changing the label to "ms" does not substitute for confirming the data and converting properly.

Status colors also need context. Traffic rising can be good or bad depending on the situation; errors rising usually requires checking impact; a shrinking queue may mean good processing or a stopped producer. Tie colors to the question and make numbers/units clear instead of using color as the sole evidence.

## 13. How Can a Checkout Dashboard Coordinate All Five Widgets?

Suppose an on-call engineer needs to determine the impact, timing, and scope of a checkout slowdown. Design starts from the question flow:

```text
Is there significant impact?
  → Query value: total requests, total errors, or a properly calculated percentile

When did the impact start?
  → Timeseries: requests/sec, errors/sec, latency by interval

Which scope should be prioritized?
  → Toplist: standout regions/hosts per the chosen criterion
  → Table: compare traffic, errors, and latency on the same group key

Is a small group slow, or did the entire distribution shift?
  → Heatmap: duration distribution over time

Which group or request explains the phenomenon?
  → Open narrow queries to corresponding metrics, logs, or APM
```

Do not put requests/sec, latency, and CPU on the same axis just to save space. Quantities with different units can mislead viewers about correlation strength. Placing them as time-aligned timeseries is usually easier to compare; if using dual axes, label each axis clearly.

Example layout for the lab:

| Position | Content | Purpose |
|---|---|---|
| Top of page | Query values for total requests and total errors in the same 30m | Read dataset scale |
| Next row | Timeseries for requests/sec and errors/sec | Identify trends and compare markers |
| Beside or below timeline | Duration heatmap | See whether most requests slowed or just one branch |
| Breakdown area | Table by region | Compare traffic, errors, and latency with sufficient context |
| Priority area | Host CPU toplist by stated max or average | Select hosts to inspect deeply |

This is a lab design, not a rule requiring the exact widget count or thresholds in production. Keep only metrics that the on-call team knows how to interpret and act on.

If a widget has its own timeframe, state it directly in the title/description. 24-hour total requests and 15-minute latency can both be useful, but viewers should not mistake them as both belonging to the 30-minute filter they are looking at.

## 14. Configuration Recipes to Verify Against Questions

These recipes assume the lab data contract from Section 3. When bringing them into a real account, find existing metrics and verify unit/type/tags first; do not create extra metrics just to copy names from this article.

| Purpose | Query or source | Display settings to watch |
|---|---|---|
| Requests/sec over time | `sum:lab.checkout.requests{env:lab,service:checkout}.as_rate()` | Timeseries, unit requests/second |
| Total requests in window | `sum:lab.checkout.requests{env:lab,service:checkout}.as_count()` | Query value, appropriate `sum` reduction |
| Host CPU over time | `avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}` | Timeseries; preserve grouping and lab 0–100 unit |
| Host with highest peak CPU | Same CPU query by host | Toplist; `max` reducer, descending order, explicit group limit |
| Compare requests/errors by region | Two count queries grouped by `region` | Table; same timeframe, limit large enough for groups |
| Request latency distribution | Distribution `lab.checkout.request.duration` with lab/checkout filter | Heatmap; point distribution mode if targeting requests, check bins/units |

For request heatmaps, select the distribution in the editor and verify the data mode the widget expects. Do not take a p95 timeseries query and assume switching the icon to heatmap recovers the original durations. Percentiles are aggregated results; they do not contain the full original distribution.

Similarly, switching a timeseries to a query value requires deciding on a window-wide reducer. Switching a table to a toplist requires deciding on the ranking column/criterion. Keeping the same filter does not mean the final calculation still answers the same question.

Before saving a lab widget, describe it in one sentence: "What quantity is taken, from which set, grouped by what, aggregated how, and over what time?" If the description differs from the title, adjust the configuration or the title so they match.

## 15. Keep Scope and Time Consistent When Comparing Widgets

Two widgets of different shapes can both be accurate yet not directly comparable because their filters or windows differ.

For example, a timeseries filters `service:checkout,env:lab`, while a table pulls all services. The table may show more errors with zero contradiction. Or a toplist takes max over one hour while a timeseries only displays the last 15 minutes: the top host may no longer show a peak in the viewed graph.

For a cluster of widgets designed for cross-checking, record:

- Actual selected environment and service.
- Regions, hosts, versions, or resources filtered out of the dataset.
- Start/end times and timezone being interpreted.
- Dashboard timeframe and widget-level overrides.
- Group keys, group limits, and sorting criteria.
- Aggregations, units, and handling of missing data.

Template variables enable flexible scoping when wired properly into queries; this capability is described in [Querying](https://docs.datadoghq.com/dashboards/querying/#filter). A variable appearing on a dashboard does not prove every widget uses it. When switching `env` or `service`, confirm affected widgets actually update scope as designed.

To document an incident, use specific timestamps in the investigation record. A screenshot labeled "past 30 minutes" without saving when it was taken makes it hard for later readers to reproduce the same dataset.

## 16. Metric, Log, and Span Queries Can See Different Sets

The five widget types are presentation forms; they do not make telemetry sources equivalent. Before comparing totals, determine whether a data unit represents a request, a log event, a span, a CPU sample, or a group value.

For instance, one request can generate multiple logs and multiple spans. A query counting log events does not automatically equal request count. If only a subset of logs/spans is collected or queryable in that window, the number reflects what the query sees. Do not change the alias to "All requests" without verifying coverage.

When using logs or APM in the editor, pick the right source and aggregations supported by that source. The metric syntax `sum:...{...}` in this lesson is not log search or span search syntax. Widgets sharing a display purpose do not mean their queries share a language.

A numeric discrepancy should trigger step-by-step checks: counted entity, filters, timeframe, collection latency, queryable data scope, and aggregation. Do not conclude instrumentation is broken merely because two dashboard tiles show different numbers.

Display limits also do not equal ingestion limits. Showing only top 5 does not reduce the number of series submitted to Datadog. If you need to manage cost or cardinality, inspect metric/tag design and ingestion policies; widgets only read prepared data.

## 17. Use Notebooks to Record Questions and Interpret Observations

Dashboards serve continuous monitoring; during an investigation, a Notebook can place graphs next to explanations so readers understand why a scope and aggregation were chosen. Datadog uses the graph editor across both Dashboards and Notebooks per [Querying](https://docs.datadoghq.com/dashboards/querying/).

Example fabricated note section:

```text
Question:
  Does the slowdown affect most checkout requests or a small group?

Scope:
  env:lab, service:checkout
  Specific timeframe and timezone recorded separately

Charts:
  Timeseries p95 per time bucket
  Heatmap duration distribution
  Table count/errors/latency by region

Observations:
  At timestamp T, the high-latency band has more observations than before.
  Region west has high error count and latency in the same-scope table.

Next hypothesis:
  Check endpoints/versions and dependencies for region west.

Limitations:
  Cause not yet determined from heatmap shape.
  Not yet proven all requests have corresponding data.
```

Clearly separate what is seen in the data from what is inferred. "A slow band appeared alongside the deployment marker" is a temporal observation; "the deployment caused the error" requires further evidence.

If you copy a query into a Notebook and change `avg` to `max`, document why and state the new meaning. If the service filter differs from the source dashboard, save the new scope with an explanation. This lets others continue investigating without guessing how numbers were produced.

## 18. Hands-On Exercise: Selecting and Reading Widgets

The exercise below uses permitted lab data. It outlines steps for learners and does not claim resources were created or executed while authoring this lesson.

**Step 1 — Choose questions.** Write five questions: traffic trend, total requests, priority region, high-CPU host, and latency distribution. For each, pick a widget and state the reason in one sentence.

**Step 2 — Verify data.** Check types, units, group tags, and time with available data. If a duration distribution is missing, note explicitly that the request distribution question cannot be completed yet; do not substitute an average gauge under the same label.

**Step 3 — Build linked timeseries and query value.** Use request count to view rate over time and total count in the window. Record each widget's unit. Verify numbers against a known lab dataset rather than just comparing shapes.

**Step 4 — Build table and toplist.** Group counts by region for the table; pick a host CPU metric for the toplist. Switch the reducer among `avg`, `max`, and `last`, and explain why ranking can change. Do not keep "max" in the title once switched to average.

**Step 5 — Build a source-appropriate heatmap.** Confirm whether you are viewing point-value distribution or grouped-value distribution. Note the Y-axis, color meaning, and the dataset each bin represents. Compare against a percentile timeseries to see how the two forms retain different information.

**Step 6 — Test scope changes.** Change the timeframe and one filter. Observe impacts on rollup, total count, top ordering, and row count in the table. Distinguish changes caused by a different dataset from changes caused by display format.

**Step 7 — Record one finding and one limitation.** Example: "Host A leads in 30m max CPU; it is not yet known how long the high CPU lasted." Then select the next widget to answer the missing part.

You do not need to break a real system to see the traps. With the queue depth example in Section 6, computing `last`, `max`, `avg`, and `sum` by hand is enough to show why the reducer name is part of a number's meaning.

## 19. Misreadings and Corrective Questions

| Symptom or misreading | Question to ask again |
|---|---|
| Query value is green so the system must be healthy | What quantity does it measure, over what window, and is data still fresh? |
| Sum of queue depths equals items processed | Is the metric measuring a state or a generated volume? |
| Top by error count equals top by error rate | Where is the denominator for each group? |
| Average p95 is called period-wide p95 | Is the percentile calculated over a valid distribution? |
| Host vanished from top list so the issue is over | Does the host still have data and what is the list limit? |
| `N/A` in table means 0 | Do columns share the same group key, scope, and returned groups? |
| Dark heatmap cell means severe errors | Does color represent observation count, density, or another metric? |
| Heatmap of host averages is all-request distribution | Does each input point represent a host or a request? |
| Zooming out hides the peak so no peak occurred | How did the rollup and axis bounds change? |
| Changing widgets makes the metric correct | Do the filter, metric type, and aggregation match the question? |
| Color thresholds on a dashboard replace alert config | Has the corresponding monitor been designed and tested separately? |

These questions support learners in interpreting data in labs and operations. They do not record a Content QA pass or verification of a real dashboard.

## 20. Widget Description Template for Handoff

```text
Operational question:
Reader and next action:

Widget type and selection reason:
Data source / metric or query:
Entity represented by one observation:
Filters and dashboard variables used:
Group keys and query limits:

Timeframe and timezone:
Time aggregation / rollup:
Space aggregation:
Window-wide reducer or percentile mode:
Formula and missing/zero denominator handling:

Base unit and display unit:
Title / aliases / color meaning:
How missing data or N/A is interpreted:
Link or query for further investigation:
Tested scope and unverified limitations:
```

A good widget choice clarifies what the operator needs to see: time, a single summary number, multiple attributes, ranking, or distribution. Keep queries, units, and aggregations aligned with the question; use the next widget to inspect missing aspects. When these choices are documented clearly, dashboards and Notebooks become explainable and maintainable investigation tools.
