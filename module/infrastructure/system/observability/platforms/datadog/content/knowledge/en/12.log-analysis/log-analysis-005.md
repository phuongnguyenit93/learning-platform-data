# Aggregating into Timeseries, Top Lists, and Tables

When investigating an incident in Datadog, individual log lists help read error messages and find specific evidence. To know when errors started, which route suffered the most, and which version to inspect first, we need to aggregate many records into numbers.

This lesson belongs to the **Log Analysis** section of the Datadog learning path. The goal is to build three views from the same set of events: timeseries to see progression, top list to prioritize groups, and table to compare multiple quantities. Examples connect log counts, latency, and version info to support investigation; they do not assume every log corresponds 1-to-1 with an application request.

## 1. Write a clear question before choosing a chart

Three people can look at the same data yet need three different answers:

| Operational question | Suitable view | Quantity to define |
|---|---|---|
| When did errors spike? | Timeseries | Count of error events per time bucket |
| Which route had the most errors in the investigation window? | Top list | Error count by route |
| Which route is both slow and error-prone? | Table | Request count, error count, latency, and error rate |
| Is the new version associated with behavior change? | Timeseries and table by version | Progression and impact level per version |
| What error messages appear in the top group? | Open logs for the group | Specific records and context |

A chart name only describes how it displays. The meaning of the numbers also depends on filter conditions, the queryable dataset, the calculation, and the grouping.

Before acting, write a sentence like:

> Among HTTP request completion logs of `shop-api` in the `lab` environment, from 10:00 to before 10:03 UTC, count 5xx responses per minute and by route.

This sentence states the observation unit, scope, time, error criterion, and breakdown dimension. It prevents situations where a chart counts all application logs yet is titled "Failed requests".

## 2. Anatomy of an aggregation

A view can be described by this set of parameters:

```text
Data scope
  + time range
  + filter query
  + aggregation function
  + measure field or unique-count field
  + group-by dimensions
  + sort order and group limit
  + visualization type
```

In Log Explorer, searches combine the query with the user-selected time range. Therefore, copying just the query string is not enough to reproduce an investigation result. [Search Logs documentation](https://docs.datadoghq.com/logs/explorer/search/)

For example, two people both run:

```text
env:lab service:shop-api @event.name:http_request_completed
```

but one picks three minutes while the other picks one hour. Their counts, rankings, and averages can differ while both queries remain valid.

You also need to confirm index scope and permissions. Someone seeing only one service group will not observe the same sample as someone seeing the full system.

### Count, count unique, and statistics answer different questions

With Fields aggregation, Datadog supports counting logs, counting unique values, and statistics over numeric fields. A log holding multiple values for a group-by dimension can appear in multiple groups. Standard aggregations in Log Explorer apply to indexed logs. [Log Analytics documentation](https://docs.datadoghq.com/logs/explorer/analytics/)

Interpreting the calculations in this lesson:

| Calculation | Question | Interpretation condition |
|---|---|---|
| Count | How many matching records exist? | Not automatically the number of requests or users |
| Count unique of request ID | How many distinct request IDs exist? | ID must be present and consistently defined |
| Count unique of session ID | How many distinct sessions exist? | One session may appear across multiple times or routes |
| Average of duration | What is the mean of observed duration values? | Field must be numeric, share units, and cover the same event type |
| Max of duration | What is the largest value in the sample? | Easily skewed by a single outlier event |
| Percentile of duration | How long is the latency distribution's tail? | Needs sufficient samples and clarity on which set the sample represents |

An application may emit ten logs per request. In that case, Count of all logs measures record generation volume, not request traffic.

## 3. Preparing group-by fields and measure fields

This lesson uses the following fields:

| Field | Role in lesson | Example |
|---|---|---|
| `service` | Service scope | `shop-api` |
| `env` tag | Environment scope | `lab` |
| `event.name` | Select the exact event type | `http_request_completed` |
| `http.route` | Group-by dimension | `/checkout` |
| `version` | Change investigation dimension | `v2` |
| `http.status_code` | Identify 5xx responses | `500` |
| `duration_ms` | Latency quantity | `900` |
| `request_id` | Request identifier | `r05` |
| `session_id` | Count unique sessions | `c4` |

Qualitative facets serve analytical dimensions; measures serve numeric quantities. Measures require numeric data and can be assigned units. A declared unit does not automatically fix sources emitting values under different conventions. [Log Facets documentation](https://docs.datadoghq.com/logs/explorer/facets/)

In practice, inspect a few logs before aggregating:

- `duration_ms` is numeric `900`, not string `"900 ms"`.
- Every value of this field uses milliseconds.
- `http.route` is a stable route, without per-transaction IDs.
- `http.status_code` has an appropriate type for numeric range filtering.
- `session_id` is not confused with `request_id`.
- The completion event type is logged exactly once per request per the application contract.

You can search an attribute without having created a facet for it; seeing a query return logs does not prove the field is ready for every analytical operation. Prepare appropriate facets or measures for fields used in this lesson. [Log Facets documentation](https://docs.datadoghq.com/logs/explorer/facets/)

## 4. Sample dataset and assumptions

This is illustrative data for hand calculation, not yet sent to Datadog. When practicing on a real account, use test data and times matching active retention.

Assumptions:

1. All 12 records belong to `env:lab`, `service:shop-api`.
2. All have `event.name=http_request_completed`.
3. Each row is strictly one completion event for one request.
4. All rows are present in the queried indexed logs scope.
5. Timestamps fall on illustrative date `2026-11-20` in UTC.
6. No additional records exist in this window.

| Time UTC | Request | Route | Version | HTTP | duration_ms | Session |
|---|---|---|---|---:|---:|---|
| 10:00:05 | r01 | /checkout | v1 | 200 | 100 | c1 |
| 10:00:15 | r02 | /checkout | v1 | 200 | 200 | c2 |
| 10:00:25 | r03 | /search | v1 | 200 | 50 | c1 |
| 10:00:35 | r04 | /search | v1 | 500 | 650 | c3 |
| 10:01:05 | r05 | /checkout | v2 | 500 | 900 | c4 |
| 10:01:15 | r06 | /checkout | v2 | 500 | 1100 | c5 |
| 10:01:25 | r07 | /search | v1 | 200 | 60 | c2 |
| 10:01:35 | r08 | /search | v1 | 200 | 80 | c6 |
| 10:02:05 | r09 | /checkout | v2 | 200 | 300 | c7 |
| 10:02:15 | r10 | /checkout | v2 | 500 | 700 | c4 |
| 10:02:25 | r11 | /search | v1 | 200 | 70 | c8 |
| 10:02:35 | r12 | /search | v1 | 200 | 90 | c1 |

A record might be structured as:

```json
{
  "timestamp": "2026-11-20T10:01:05Z",
  "service": "shop-api",
  "env": "lab",
  "version": "v2",
  "event": {
    "name": "http_request_completed"
  },
  "http": {
    "route": "/checkout",
    "status_code": 500
  },
  "duration_ms": 900,
  "request_id": "r05",
  "session_id": "c4",
  "message": "HTTP request completed"
}
```

Here `env` is assumed to appear as a tag so `env:lab` works. If a real system stores it in another attribute, adjust the query to match stored structure. Likewise, do not copy sample field names if your organization uses a different schema.

### Shared scope for all three views

```text
env:lab service:shop-api @event.name:http_request_completed
```

Expected time range:

```text
2026-11-20 10:00:00 UTC
to before
2026-11-20 10:03:00 UTC
```

To select only 5xx responses, add:

```text
@http.status_code:[500 TO 599]
```

In this lesson, "error" means an HTTP 5xx response. That is an exercise definition, not a conclusion that all business issues use 5xx codes or all `status:error` logs represent failed requests.

## 5. Timeseries: finding when behavior changed

Timeseries puts time on the horizontal axis and aggregated values on the vertical axis. With log analytics, you can adjust rollup and display style; bar charts suit reading counts, while line charts help track statistics. [Log Visualizations documentation](https://docs.datadoghq.com/logs/explorer/visualize/#timeseries)

Start with a simple setup:

```text
View: Timeseries
Filter: shared scope + HTTP 5xx condition
Compute: Count
Group by: ungrouped
Interval: 1 minute, if available in the active window
```

Exact option names may vary across UI updates. Verify the applied configuration, especially the actual interval after changing the time range.

Hand-calculated results for the sample set:

| One-minute bucket | All requests | 5xx requests | 5xx rate |
|---|---:|---:|---:|
| 10:00 to before 10:01 | 4 | 1 | 25% |
| 10:01 to before 10:02 | 4 | 2 | 50% |
| 10:02 to before 10:03 | 4 | 1 | 25% |

The error count chart peaks in minute 10:01. However, these three bars alone do not pinpoint the cause. The next step is breaking down by `http.route`:

| Minute | /checkout: 5xx count | /search: 5xx count |
|---|---:|---:|
| 10:00 | 0 | 1 |
| 10:01 | 2 | 0 |
| 10:02 | 1 | 0 |

This view shows the spike at 10:01 sits in `/checkout`. Next, you can filter this route and break down by `version` to find the log group to read.

### Bucket counts are not requests per second

If a bar shows 60 in a one-minute bucket, the natural meaning of Count is 60 events in that interval. Only when definitions and transformations normalize by time should the unit be labeled requests/second.

In our example:

```text
4 requests / 60 seconds ≈ 0.0667 requests/second
```

Do not relabel the axis from "count" to "rps" while leaving the value at 4.

### Choosing interval by question

A one-minute bucket reveals a spike lasting a few minutes. A one-hour bucket can blend that spike into the rest. Intervals that are too narrow on sparse data create many buckets with few samples.

When comparing two charts, record both the time window and the interval. A three-minute window with three one-minute buckets differs from a three-minute window split into shorter buckets, even with the same total event count.

If the final bucket only covers a partial ongoing interval, do not compare its count directly to a full-length bucket and conclude traffic dropped.

## 6. Top list: choosing which group to investigate first

A top list ranks values of a dimension by a selected quantity. [Log Visualizations documentation](https://docs.datadoghq.com/logs/explorer/visualize/#top-list)

The example question is:

> Over the three minutes, which route had the most completion events with HTTP 5xx?

Suggested setup:

```text
View: Top List
Filter: shared scope + HTTP 5xx
Compute: Count
Group by: http.route
Order: descending by Count
Limit: large enough to see both routes in the exercise
```

Results:

| Rank | Route | 5xx count |
|---:|---|---:|
| 1 | /checkout | 3 |
| 2 | /search | 1 |

Top list answers which group to inspect first under this criterion. It does not show that all three checkout errors happened after 10:01; that information requires a timeseries.

### Ranking by a different quantity changes the question

If you remove the 5xx filter and rank by request count, both routes have 6 requests. If ranked by average latency:

```text
/checkout:
(100 + 200 + 900 + 1100 + 300 + 700) / 6 = 550 ms

/search:
(50 + 650 + 60 + 80 + 70 + 90) / 6 ≈ 183.33 ms
```

Both rankings are useful, but chart titles must state the exact quantity.

Clear titles:

- "Routes with most 5xx responses — event count over 3 minutes".
- "Average latency by route — ms, all HTTP statuses".

Too vague:

- "Top routes".
- "Worst routes".

A route with 1 error out of 1 request and another with 100 errors out of 100,000 requests pose two different priorities. Absolute error count reflects impact volume; rate reflects failure probability in the observed set. When making decisions, look at both numerator and denominator.

### Top N is only the subset chosen for display

Suppose a system has 200 routes but the top list only displays 10. Summing ten rows does not give the total across all routes unless there is evidence the remaining groups are zero.

Specifically, if you keep only Top 1 in the sample set, the chart shows 3 errors for checkout. Total errors in the set remain 4. An export of a top-ranked view must also be understood within the scope of selected groups.

When investigating a specific route, filter that route directly. Dropping off the top list after changing the time window does not prove the problem vanished.

## 7. Table: placing multiple quantities side by side

Tables fit well when you want to read group names, compare metrics, and drill into anomalous groups. Aggregated tables differ from log lists: one aggregated row represents a group of events rather than a single record.

In multi-measure Log Explorer tables, the first measure governs top or bottom group selection. Nested tables only display a selected subset; subtotals can differ from the sum of visible child rows, and empty dimension values are not shown as child groups. [Log Visualizations documentation](https://docs.datadoghq.com/logs/explorer/visualize/#nested-tables)

Desired analytical table for the sample data:

| Route | Requests | 5xx | 5xx rate | Avg duration | Max duration |
|---|---:|---:|---:|---:|---:|
| /checkout | 6 | 3 | 50% | 550 ms | 1100 ms |
| /search | 6 | 1 | 16.67% | 183.33 ms | 650 ms |

This is the analytical design and hand-calculated answer. To build it in the UI, distinguish columns using the shared log set from columns needing a separate query:

- Requests, average, and max use the shared scope.
- 5xx uses the shared scope plus the 5xx condition.
- Rate is computed from two counts sharing the same dimension and time range.

Do not use a 5xx-filtered query to compute "average latency of all requests". In the sample set, average latency for checkout errors alone is:

```text
(900 + 1100 + 700) / 3 = 900 ms
```

900 ms differs from 550 ms because the input set changed, not because the chart type changed.

### Breaking down further by version to build hypotheses

Hand-calculated table by route and version:

| Route | Version | Requests | 5xx | Avg duration |
|---|---|---:|---:|---:|
| /checkout | v1 | 2 | 0 | 150 ms |
| /checkout | v2 | 4 | 3 | 750 ms |
| /search | v1 | 6 | 1 | 183.33 ms |

In the sample data, checkout `v2` has more errors and is slower than checkout `v1`. This is evidence to prioritize reading `v2` logs, checking configuration changes, or inspecting related traces.

Do not yet conclude "`v2` caused the errors" purely from the table. Two groups can differ in timing, load, input types, or external dependencies. Tables point the investigation; detailed logs and other signals test that direction.

### Group-by dimension order matters

If you group first by route and then by version, you read prominent versions inside each route. If you group first by version and then by route, you read routes inside each version.

With group limits, these two orders do not necessarily pick the exact same set of rows. Record dimension order when handing off results, and avoid adding extra dimensions just to "have everything".

## 8. Using multiple queries to compute meaningful rates

Timeseries and Tables support multiple queries in Log Explorer. When applying a formula across grouped queries, the queries must share the same group-by fields. [Log Analytics documentation](https://docs.datadoghq.com/logs/explorer/analytics/#multiple-queries)

Two-query design:

```text
A — 5xx event count:
env:lab service:shop-api @event.name:http_request_completed
@http.status_code:[500 TO 599]

B — all completion events:
env:lab service:shop-api @event.name:http_request_completed

Compute for both A and B: Count
Group by for both A and B: http.route
Formula: 100 * a / b
```

In the block above, `A` and `B` are descriptive labels; the formula uses the letter the editor assigns to the actual query.

Conditions to read the result as the 5xx request rate in this lesson:

1. One request emits one completion event.
2. A is a subset of B.
3. Both queries share the same data scope and time range.
4. When grouping by route, both sides use the same route field.
5. The denominator actually exists and is greater than 0.
6. Groups of interest are not dropped from one side by top-N limits.

For the full sample set:

```text
100 × 4 / 12 ≈ 33.33%
```

If the denominator is 0 or data is missing, the rate is undefined. Arbitrarily replacing the denominator with 1 or turning missing results into 0 creates a different message than what was observed.

### Do not take a simple average of group rates

In the sample set, both routes have 6 requests so the average of their two rates coincidentally equals the overall rate. Do not generalize this.

Another example:

```text
Group A: 1 error / 1 request = 100%
Group B: 9 errors / 99 requests ≈ 9.09%

Average of the two percentages ≈ 54.55%
Overall rate = (1 + 9) / (1 + 99) = 10%
```

Overall rate must divide total numerator by total denominator if that is the question being answered.

## 9. Additions that easily distort conclusions

### Do not sum unique counts to find window-wide unique counts

Across the three minutes of sample data:

| Bucket | Distinct sessions | Count |
|---|---|---:|
| 10:00 | c1, c2, c3 | 3 |
| 10:01 | c4, c5, c2, c6 | 4 |
| 10:02 | c7, c4, c8, c1 | 4 |

Adding the three numbers gives 11, yet the entire window only has 8 distinct sessions: `c1` through `c8`. Sessions recurring across minutes were double-counted.

Similarly, checkout has 5 distinct sessions and search has 5. The sum 10 differs from 8 because `c1` and `c2` appeared on both routes.

To find window-wide unique sessions, run the unique count over that full window directly—do not sum sub-bucket unique counts.

### Do not average averages when group sizes differ

Suppose one group has 1 request averaging 1000 ms and another has 99 requests averaging 100 ms:

```text
Mean of two averages = (1000 + 100) / 2 = 550 ms

Overall average =
(1 × 1000 + 99 × 100) / 100
= 109 ms
```

Sample counts are needed to compute a weighted average. If some logs lack valid duration, total log count may not even equal the number of samples contributing to the average.

Percentiles behave differently too: do not average per-minute p95 values and call that the window's p95. Obtaining an overall percentile requires computing over the appropriate value set, not just summarized percentiles.

### Overlapping groups make group sums differ from total events

If a log carries two ownership tags, such as `team:checkout` and `team:payments`, the same event can contribute to both groups. That is a multi-value relationship, not necessarily duplicate log delivery.

Before summing groups to reconcile totals, confirm the groups form non-overlapping partitions of the same dataset.

## 10. Indexed logs are an observation sample to understand clearly

Exclusion filters can drop logs from an index while those logs may still pass through Live Tail or other configured processing paths. Disabling an exclusion filter affects new logs; it does not retroactively restore previously dropped records. [Indexes documentation](https://docs.datadoghq.com/logs/log_configuration/indexes/)

Example of sampling bias:

```text
Actual application:
900 successful requests
100 failed requests

Retained in index for analysis:
90 success logs
100 error logs
```

Error rate in the application is:

```text
100 / 1000 = 10%
```

Error rate in the visible indexed logs is:

```text
100 / 190 ≈ 52.63%
```

The chart formula still computes accurately on the data it receives. The mistake lies in calling that result the error rate of all requests.

Before treating log analytics as operational metrics, check:

- Does the application emit all event types needed for counting?
- Are there retries or duplicate emissions?
- Are logs dropped at the collection source or in transit?
- Does the index policy retain response types at different rates?
- Is the time range still within retention?
- Does the user's permission scope cover enough data?

If coverage is unverified, name it accurately, such as "5xx rate among indexed completion logs". For long-term tracked indicators, design proper collection alongside metrics and APM rather than generalizing from a log sample of unknown representativeness.

## 11. Checking gaps, missing fields, and cardinality

### Gaps do not explain their own cause

Missing data points can come from zero events, missing measure fields, scope limits, or collection interruptions. An empty bucket on a graph is not enough to assert "no errors".

Useful troubleshooting steps:

1. Keep the time range and service scope fixed.
2. Remove the error filter to see whether completion events still appear.
3. Inspect a few logs and check the target measure field.
4. Check collection health and an independent signal.
5. Only display zero once you have basis for that interpretation.

### Finding missing group-by fields

Before trusting a table by route, check separately:

```text
env:lab service:shop-api @event.name:http_request_completed
-@http.route:*
```

This finds completion events missing the `route` field. If many such logs exist, the route table does not fully represent all completed requests. Fix the schema or state report scope clearly.

Do not invent a fake route like `/unknown` and treat it as a real endpoint. If using a fallback bucket to monitor missing data, document what that bucket means.

### Choosing stable dimensions for readable results

A route template `/orders/{order_id}` is usually far more useful than concrete paths containing millions of order IDs. Request IDs fit searching one request or unique counting, but rarely fit building a top list for operational prioritization.

Each added dimension can multiply combinations. Start with `service` or `route`, then break down by `version`, `region`, or `host` per the question. Group limits are part of the analytical configuration to document, not decorative details.

## 12. Hands-on workflow from chart to evidence

Perform in a test environment with suitable data:

1. **Verify a few events.** Read raw logs; check event name, route, HTTP code, duration, and timestamp.
2. **Lock the scope.** Use the same filter, index, and absolute time range across comparisons.
3. **Build a total completions timeseries.** Record Count and interval; inspect data emission rate.
4. **Build a 5xx timeseries.** Keep scope unchanged; add only the 5xx condition.
5. **Group by route.** Identify which route contributes to the spike.
6. **Build a top list for the investigation window.** Rank routes by 5xx Count; note group limits.
7. **Build a comparison table.** Add request counts and duration; compute rates with numerator and denominator sharing scope.
8. **Filter the suspect group.** In our example, checkout `v2` during the error minutes.
9. **Open specific logs.** Read messages, error types, `request_id`, and `trace_id` if available.
10. **Cross-check signals.** Inspect related traces, metrics, or deployment events before concluding root cause.

A good investigation note for the sample set:

> In the three-minute window, there were 4 HTTP 5xx completion events out of 12 completion events. Checkout accounted for 3 of the 4 errors; all three occurred on `v2` in the final two minutes. Need to inspect logs and traces for those requests to test the `v2` change hypothesis.

This note clearly separates observed facts from the next verification step.

## 13. Saving views so others can reproduce them

Log Explorer can save or export views as Saved Views, widgets, and CSVs depending on the aggregation type. [Export Logs documentation](https://docs.datadoghq.com/logs/explorer/export/)

When saving for investigation, include at least:

```text
Purpose: find routes contributing to 5xx after change time
Scope: env:lab, service:shop-api, event http_request_completed
Time: 10:00–10:03 UTC, illustrative date 2026-11-20
Computes: Count; Avg(duration_ms); Max(duration_ms)
Error criterion: HTTP status 500 to 599
Grouping: http.route, then version
Timeseries: 1-minute interval
Ranking: descending by 5xx event count
Group limit: record exact active selection
Assumptions: one completion event per request; counted logs are all indexed
```

Title charts by quantity and scope. A screenshotted or exported chart stripped of its filters can mislead worse than a short list of numbers with context.

When using CSV for reconciliation, confirm whether the file contains aggregated results or individual records. Do not sum a column of averages or unique counts just because the data sits in a spreadsheet.

## 14. Exercises and self-check

### Exercise A — three visuals, one scope

Use the sample set to design:

- A timeseries of 5xx count by minute.
- A top list of routes by 5xx count over the full window.
- A route table showing Count of all completions, Count of 5xx, and average duration of all completions.

Hand-calculated answers:

```text
5xx timeseries: 1, 2, 1
Top list: /checkout = 3; /search = 1
Table:
  /checkout: 6 requests; 3 errors; average 550 ms
  /search: 6 requests; 1 error; average ~183.33 ms
```

### Exercise B — reading group limits properly

Only the top route by 5xx count is shown. The visible row shows 3.

Can you conclude the entire system had 3 errors?

No. The sample data still has 1 error on `/search`. The display limit hid that group from the current view.

### Exercise C — changing the input set

Keep the 5xx filter and compute average duration by route. Why does checkout show 900 ms instead of 550 ms?

Because the calculation only uses checkout's three 5xx events. Finding the average across all requests requires a query without the 5xx filter.

### Exercise D — unique sessions

Why does summing per-minute unique sessions give 11 while window-wide unique is 8?

Because `c1`, `c2`, and `c4` appeared across multiple minutes. Unique counts depend on the scope where they are evaluated and are not additive like Counts of disjoint sets.

### Exercise E — missing success data

If an index keeps all error logs but only a fraction of success logs, is the 5xx rate computed from those two Counts still the error rate of all requests?

No basis for that claim. You need to know the retention policy and how the denominator is constructed; switching from a top list to a table cannot fix it.

### Self-explanation questions

1. Before calling Count "request count", what log-emission contract must you verify?
2. How does changing the time range with the same query alter a top list?
3. Why does a timeseries need explicit intervals and units?
4. Why can the largest error count and highest error rate belong to two different groups?
5. What must be aligned between numerator and denominator in a rate formula?
6. Why should you not sum unique counts or average p95s to find overall values?
7. When a route table misses a portion of logs, where do you look for the cause?
8. From a spike group on a chart, what step moves you to concrete error evidence?

You have mastered this topic when you can build all three views from the same scope, explain every number from the input log set, and recognize when the data is insufficient to infer behavior of the entire application.