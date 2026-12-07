# Time Slice SLOs and Defining Good Time Intervals

A time-based SLO must answer the question: **when is a time interval counted as good?** "The service is up" may be too weak if users wait too long or receive stale data. Conversely, letting a single slow request mark an entire five minutes as failed may not fit the commitment the team wants to protect.

Time Slice SLOs in Datadog let you define uptime using a condition over a metric series. The aggregated value of each slice is compared against a threshold, classifying time into good or not good. This approach does not require an underlying monitor. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

This lesson explains how to choose good conditions, read ratios, and recognize hidden assumptions in the measurement. The custom metrics, figures, and thresholds below are learning examples; they are not default configurations or recommended reliability commitments for every system.

## 1. Distinguish Three Ratio Types Before Configuring

These three statements look similar yet have different denominators:

1. 99.9% of requests complete accurately within one second.
2. 99.9% of the time, the p95 latency of the request group does not exceed one second.
3. 99.9% of the time, the monitor tracking latency is in a state counted as good.

The first counts requests. The second classifies time intervals based on request statistics. The third measures time from monitor status, which also depends on that monitor's configuration and evaluation rules.

| SLO Type | Basis of Evaluation | Unit to Read Correctly |
|---|---|---|
| Event-based Metric-based | Good events in the counted event set | Requests, attempts, jobs, or events per specification |
| Time Slice | Condition on each slice's metric value | Time intervals classified as good |
| Monitor-based | Status history of the selected monitor | Time according to the monitor's rules |

Datadog distinguishes these types by how they compute the SLI. Time Slice supports metrics, including gauges, and evaluates uptime conditions directly rather than relying on a monitor's status. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

### Why Different Weightings Yield Different Results

Suppose there are two minutes:

| Minute | Traffic | Failed Requests | Conclusion Under "Error Rate ≤ 1%" |
|---|---:|---:|---|
| A | 100 | 10 | Bad minute: 10% errors |
| B | 9,900 | 0 | Good minute: 0% errors |

By request, 9,990 out of 10,000 requests succeeded, i.e., 99.9%. Across two equal time intervals, only one of the two minutes met the condition, i.e., 50% good time. Minute A and Minute B carry equal weight in the time measurement despite a vast difference in traffic.

The two results do not contradict each other. They answer two different questions. Choose Time Slice when the commitment genuinely focuses on maintaining a service condition over time; choose event measurement when you want the error budget tied directly to failed event counts. Datadog likewise places the choice between count-based and time-based in its SLO selection checklist. [SLO Checklist](https://docs.datadoghq.com/service_level_objectives/guide/slo-checklist/)

## 2. Calculation Model: Metric, Slice Value, Good Condition

The process can be described in four steps:

```mermaid
flowchart LR
    A[Metric and scope filters] --> B[Aggregate into a value per slice]
    B --> C[Compare value against threshold]
    C --> D[Count good and non-good time]
    D --> E[Calculate SLI and error budget]
```

Let slice length be Δ. In an observation period containing N complete, equal slices, each slice has a value xᵢ from the selected query. With the good condition xᵢ ≤ T:

```text
uᵢ = 1 if slice is counted as good
uᵢ = 0 if slice is not good

Good time = Δ × sum(uᵢ)
Total time = Δ × N

SLI = good time / total time
    = good slices / total slices
```

The formula above describes slices classifiable by rule. Datadog has specific rules for missing data and status corrections, explained later. Do not substitute an assumed rule for the product's actual behavior.

What gets compared is the **representative value of the slice**, not automatically every raw point, every request, or every millisecond inside it. If the representative value is an average, a brief spike may be smoothed out. If it is maximum, the same spike can fail the entire slice. If it is p95, the question concerns the distribution observed within the percentile calculation scope.

### Three Parameters Often Confused with Each Other

| Parameter | Role | Illustrative Example |
|---|---|---|
| Slice good threshold | Classifies each slice | p95 duration ≤ 1 second |
| Slice length | Resolution of classification | One minute or five minutes |
| SLO target and window | Evaluates good-time ratio over a period | Reach 99.9% over a 7-day window |

Changing the threshold is not the same as changing slice length. Changing slice length is not the same as changing the SLO window. An SLO can look back across many days while still classifying short intervals inside.

Datadog's API expresses a Time Slice condition via query, comparator, threshold, and optional query interval. Supported comparators are `>`, `>=`, `<`, `<=`; intervals currently accept 60 or 300 seconds. [Create an SLO object](https://docs.datadoghq.com/api/latest/service-level-objectives/create-an-slo-object/)

Choosing `<= 1` means a value of exactly 1 is still good; `< 1` is not. This boundary choice should be deliberate and consistent with metric units.

## 3. Write a Good Definition Clear Enough for Others to Implement

A definition can start from this sentence pattern:

> Within scope [service, environment, group], each [slice length] is good when [specifically computed value] [comparator] [threshold and unit].

Examples:

- For the production checkout API, each minute is good when the p95 processing time of in-scope requests does not exceed one second.
- For production reporting data, each minute is good when the maximum data age within the measurement scope does not exceed 120 seconds.
- For a job processor, each five minutes is good when the defined readiness indicator meets the published condition.

These sentences still require locking in queries and data sources. However, they are already clearer than "latency is fine" or "pipeline is healthy." Before opening the SLO builder, record:

| Contract Component | Question to Answer |
|---|---|
| Outcome to protect | What outcome does the user or consuming system need? |
| Source metric | Does the metric measure the outcome directly or act as a proxy? |
| Scope | Which tags cover production, service, processing path, and regions to count? |
| Slice value | Average, maximum, percentile, or a specific formula? |
| Good direction | Is smaller better or larger better? |
| Threshold and unit | One second, 1,000 milliseconds, or what percentage value? |
| Grouping | Split by region or customer group? |
| Missing data | Due to zero activity, lost collection source, or wrong query? |

Do not use low CPU to conclude a user journey is satisfactory without proving the link. CPU, queue depth, and connection pools help investigate causes; a journey's good indicator must tie to the outcome users receive.

## 4. Data Aggregation Is Part of the SLI Definition

In Datadog, metric queries have time aggregation and space aggregation. Time aggregation buckets points; space aggregation combines series across hosts or tags and determines displayed groups. [Metrics](https://docs.datadoghq.com/metrics/)

Two queries that look almost identical can classify slices differently if either aggregation changes.

### Time Aggregation: Same Data, Two Meanings

Suppose a data-age gauge has five observations, in seconds:

```text
30, 30, 300, 30, 30
```

With a good threshold of at most 120 seconds:

```text
Average = (30 + 30 + 300 + 30 + 30) / 5 = 84 seconds
Maximum = 300 seconds
```

If a slice uses average, 84 passes the condition. If it uses maximum, 300 fails. The first choice protects the average data age across counted observations; the second reacts to the worst observation in that set.

Do not describe an average-based query as "data is never older than two minutes." The illustrative data already contains a 300-second observation even while average passes. Conversely, the maximum of a sampled metric only sees collected samples; a spike between samples may go unrecorded.

The `.rollup()` function controls time aggregation; `.rollup(avg, ...)` and `.rollup(max, ...)` carry different meanings. `moving_rollup()` aggregates over a recent lookback interval, not as an arbitrary substitute for a fixed bucket. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

### Space Aggregation: Average of Sources or Worst Source?

Consider three sources reporting data age in a region:

| Source | Data Age |
|---|---:|
| A | 30 seconds |
| B | 40 seconds |
| C | 240 seconds |

The average is about 103.33 seconds, while the maximum is 240 seconds. If the condition is at most 120 seconds, average passes while maximum fails.

Ensuring all sources in scope are fresh enough may require inspecting the maximum. If the three sources are replicas serving identical data and only one source suffices for users to get the result, requiring "all sources good" may be stricter than the product goal. Aggregation must follow serving architecture and commitments, not just what makes a chart look steady.

With a custom gauge `learning.report.data_age_seconds`, an illustrative query fragment is:

```text
max:learning.report.data_age_seconds{env:prod,report:daily_sales} by {region}
```

`max:` at the front expresses how sources within each group combine; `by {region}` splits regional groups. It does not by itself fully express the decision "take the maximum of all samples over time within each slice." Inspect both time aggregation and slice value settings in the SLO builder. Example metric names and tags only work if the system actually emits matching data.

### With Percentiles, Preserve the Observation Set

If using p95 latency, specify which requests' p95, where, and from what data it is computed. Averaging per-host p95s does not produce the overall p95 of all requests; averaging per-minute p95s does not produce the p95 of the combined interval.

Datadog distributions support aggregated percentiles over distributed data across sources when percentile functionality is enabled. That mechanism differs from storing local p95s as gauges and taking their average. [Distributions](https://docs.datadoghq.com/metrics/distributions/)

Therefore, before setting "p95 ≤ 1 second", check metric type, percentile query capability, filters, and duration units. The value `1` only means one second if the metric uses seconds; in milliseconds, the same physical threshold is `1000`.

## 5. Choosing One-Minute or Five-Minute Slices

Slice length determines the time unit classified. Longer slices do not merely update results in larger chunks; if aggregation also runs over a longer interval, good/bad classification can change.

Reusing the gauge series 30, 30, 300, 30, 30 and assuming each number represents one minute:

| Illustrative Design | How Those Five Minutes Are Classified | Good-Time Ratio in Segment |
|---|---|---:|
| One-minute slices, threshold ≤ 120 | Four good minutes, one non-good minute | 80% |
| One five-minute slice, average = 84 | Whole slice good | 100% |
| One five-minute slice, maximum = 300 | Whole slice not good | 0% |

This calculation uses specified values and rules, not a claim that Datadog always defaults to average or maximum in every query. When reading real results, check the exact aggregation of the SLO being inspected.

Short slices make brief developments clearer, yet are sensitive to sparse sampling and noisy values. Long slices can smooth spikes under average, or turn a single spike into multiple bad minutes under maximum. No single option fits every service.

Consider three relationships:

- Are users affected by brief degradations of this length?
- Does the metric have enough datapoints in each slice for a reliable representative value?
- Does the objective's error budget fit the smallest time unit counted as bad?

For instance, a full 7 days has 10,080 minutes. With an illustrative 99.9% target, the bad-time budget is:

```text
10,080 × (1 - 0.999) = 10.08 minutes
```

If each bad slice takes one minute, 10 slices consume 10 minutes. If each slice takes five minutes, two slices also consume 10 minutes, while three slices consume 15 minutes and already exceed this budget. These figures assume no corrections and a single full window.

Do not interpret a bad five-minute slice as proof that users could not use the system continuously for 300 seconds. It proves the slice's aggregated value violated the condition and the SLO converts that entire slice into bad time per the chosen calculation.

## 6. Groups and Overall: Simultaneous Good Condition

When a query splits groups, Datadog calculates uptime for each group. For Time Slice overall, every group must be good in a slice for overall to be good; one non-good group makes overall non-good. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

Consider two regions over ten one-minute slices, with data present everywhere:

| Slice | Region A | Region B | Overall |
|---|---|---|---|
| 1–2 | Good | Good | Good |
| 3 | Not good | Good | Not good |
| 4–7 | Good | Good | Good |
| 8 | Good | Not good | Not good |
| 9–10 | Good | Good | Good |

Results:

```text
Region A: 9/10 = 90%
Region B: 9/10 = 90%
Overall: 8/10 = 80%
```

Overall is not the average of 90% and 90%. It counts the union of intervals where at least one group was not good. If both regions only failed at slice 3, overall would be 90%, even though each region's individual bad minutes remain one.

A design consequence is that group-by can alter commitment semantics. Grouping by ephemeral hosts turns the SLO into a requirement that all host groups appearing in scope be simultaneously good; grouping by region often aligns closer to user boundaries in regionally served systems. Examine how the product serves traffic before deciding.

Do not mix staging into production via an overly broad filter. Also track the expected set of groups: a group disappearing from telemetry is not proof it is healthy. For new groups, retired groups, or sparse groups, inspect the timeline and actual metric scope before concluding overall covers the right services to protect.

## 7. Missing Data: Calculation Rules vs. Observation Evidence

**Datadog counts missing data as uptime in Time Slice SLOs**, including SLO status and error budget calculations. This is behavior to know when picking an SLO type, not a guarantee you may assume it counts as downtime. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

On the timeline, missing data appears gray even while counted as uptime. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

Distinguish two statements:

- "This interval is counted as uptime by the product under SLO rules."
- "There is sufficient data proving the service met the condition during this interval."

The first statement can be true while the second is unproven. If the Agent stops sending, the metric emitter crashes, or the query filters the wrong tag, real downtime may not appear as condition-violating slices. Therefore, do not look only at the green ratio when the timeline contains gray segments.

### Queries Can Alter How Gaps Appear

Before the SLO evaluates, a query may interpolate or insert default values. `.fill()` controls interpolation; `default_zero()` can populate gaps depending on metric and query mechanics. An inserted value can proceed into the threshold comparison. [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/)

For a data-age metric, zero means brand-new data. Filling gaps with zero can make "data age ≤ 120 seconds" pass due to inserted values. For an availability metric where 1 means good and 0 means not good, zero carries the opposite meaning. Do not apply the same fill function across all metrics without checking units and semantics.

Moreover, "no errors recorded" differs from "observed zero errors." An error/request ratio needs traffic volume too. Zero requests may be legitimate idle time, or data loss on both numerator and denominator. Do not treat a division lacking valid values as automatic proof of service health.

### Designing Additional Coverage Measurements

For important SLOs, place evidence alongside them confirming metrics still arrive in scope:

- Timestamp or lag of the latest telemetry datapoint.
- Count of expected sources or regions emitting the metric.
- Traffic or observation count used to compute statistics.
- Fraction of time with valid data under a separately defined coverage check.

If the operational requirement is "signal loss must consume error budget", select a mechanism that enforces that requirement. You may need a status metric emitted by an independent observer, or a different SLO type with appropriate missing-data policy. Still, a status emitter can also lose data; inspect the entire measurement pipeline rather than assuming renaming a metric solves the issue.

## 8. Manual Calculation Example from Aggregated Slices

Consider a 60-minute segment with 12 five-minute slices. This is an illustrative slice inside SLO history, not a 60-minute timeframe choice in the SLO builder. Suppose the query produces p95 duration in seconds, good condition is `p95 <= 1`, there is one group, no corrections, and missing intervals are not filled with numbers.

| Slice | Slice p95 Value | Classification by Data | Contribution to Calculation |
|---|---:|---|---|
| 1 | 0.62 | Good | 5 minutes uptime |
| 2 | 0.71 | Good | 5 minutes uptime |
| 3 | 0.99 | Good | 5 minutes uptime |
| 4 | 1.00 | Good because `<=` is used | 5 minutes uptime |
| 5 | 1.18 | Not good | 5 minutes downtime |
| 6 | 0.79 | Good | 5 minutes uptime |
| 7 | No value | Missing data | 5 minutes counted as uptime |
| 8 | 0.87 | Good | 5 minutes uptime |
| 9 | 0.92 | Good | 5 minutes uptime |
| 10 | 1.07 | Not good | 5 minutes downtime |
| 11 | 0.65 | Good | 5 minutes uptime |
| 12 | 0.68 | Good | 5 minutes uptime |

Nine observed slices are good, two are not good, and one is missing data:

```text
Uptime per Time Slice rules:
    (9 + 1) × 5 = 50 minutes

Downtime from violating slices:
    2 × 5 = 10 minutes

SLI of illustrative segment:
    50 / 60 × 100 ≈ 83.33%
```

Data coverage evidence, meanwhile, is:

```text
Time with valid query values:
    11 × 5 = 55 minutes

Ratio of time with data in example:
    55 / 60 × 100 ≈ 91.67%
```

The 91.67% coverage ratio does not replace the 83.33% SLI. It supplements another question: is confidence in the conclusion limited by unobserved time? When reporting, explain both violating slices and gray slices, especially when gray overlaps collection incidents.

Nor can you infer the percentage of requests under one second from the table above. The table holds only one p95 statistic per slice, lacking total requests and full distributions needed for request counting.

## 9. Status Corrections and Time Budgets

With Time Slice SLOs, status-corrected intervals are counted as uptime; they are not subtracted from total time like monitor-based SLO corrections. Datadog also distinguishes correction handling by SLO type in its overview documentation. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

Example: a 60-minute segment with 6 bad minutes and 54 good minutes. Suppose a correction covers two full minutes within the bad portion:

```text
Without correction:
    SLI = 54/60 = 90%

Time Slice after correction:
    Time counted good = 54 + 2 = 56 minutes
    Total time = 60 minutes
    SLI = 56/60 ≈ 93.33%
```

This differs from hypothetically removing two minutes from the denominator:

```text
54/(60 - 2) ≈ 93.10%
```

The latter formula is not Time Slice's correction calculation. When reconciling numbers or switching SLO types, differing denominators can cause ratios to mismatch despite identical incident history.

Corrections change how the specified interval is reported; they do not fix bugs or restore user experience. Record the reason and scope of corrections per agreed policy while keeping root-incident evidence for investigation. Do not assume an interval is exempted merely because notifications were muted: check which corrections actually apply to the SLO.

For a window with total time W and target S as a number from 0 to 1:

```text
Allowed downtime budget = W × (1 - S)
Counted downtime = W - counted uptime
Remaining time budget = allowed budget - counted downtime
```

In a full window of fixed length, total budget carries time units. Old slices leaving the window and new slices entering alter counted downtime; you cannot simply accumulate incidents from a start date while ignoring current window boundaries.

Continuing the 7-day example, a 99.9% target has a 10.08-minute budget. Once 10 minutes are counted as bad, 0.08 minutes of budget remain by calculation. That does not mean the ability to record another 4.8-second incident using an SLO with one-minute slices; measurement resolution remains the selected slice.

## 10. Configuring in Datadog According to the Written Contract

On the SLOs page, select **+ New SLO**, then **By Time Slices**. Choose the metric query, comparator, threshold, and one- or five-minute slice length. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

Make the remaining decisions in this order:

1. **Narrow data scope.** Pick the right metric and environment, service, or journey tags. Inspect actual data to ensure filter tags exist and cover the right sources.
2. **Define slice value.** Check time aggregation, space aggregation, and formulas. Cross-check an interval with known values to see whether the query takes average, maximum, or a percentile.
3. **Check good direction and units.** Data age is usually smaller-is-good; 1/0 status gauges have their own conventions. Do not copy a "bad value" alert comparator directly into a "good value" condition without inverting its meaning properly.
4. **Inspect groups and overall.** Check that group lines match the regions to protect. Keep production cleanly separated from testing activity.
5. **Set target, window, name, and description.** Write a clear definition so others know why a slice counts as good. Add ownership tags and links to investigation dashboards.
6. **Review missing data and corrections.** Inspect the timeline for gray stretches or adjustment windows that alter how the ratio reads. Save once these cases are understood.

Rolling target windows of 7, 30, or 90 days in SLO settings are historical periods used to evaluate the objective. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

They differ from rolling periods in monitor queries. When importing from a monitor, Time Slice does not convert a query's rolling period into fixed-slice evaluation. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

For instance, a monitor evaluating "the past five minutes" at multiple points can have overlapping windows. An SLO using disjoint five-minute slices divides history into separate blocks. A spike near a boundary can affect the two evaluations differently. Thus, importing is an initial configuration step; do not promise ratios and timelines will match the old monitor before reconciling aggregations, time boundaries, and missing-data handling.

### SLO Status and Notifications Are Separate Configurations

A bad slice contributes to the SLO calculation; it does not mean each slice automatically pages an on-call engineer. Datadog offers SLO alerts by error budget or burn rate for Time Slice SLOs. If operational alerting is needed, configure the appropriate alert type and check its overall or group scope. [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/)

Dashboards should guide responders from a degraded SLO to the time range, region, and source metric. For data pipelines, add failed job logs or slow query traces within the relevant interval. Those signals explain root causes; they do not alter slice classification rules.

## 11. An Illustrative Design for Report Data Freshness

Suppose operators need near-current sales figures. A process checks report data age per region and emits a dedicated gauge. This metric measures elapsed time since the most recent business data actually appeared where users read it, not merely when the job started running.

The specification can be written as follows. This is a design document, not Agent syntax or an API payload to send directly:

```yaml
name: report_freshness_prod
user_outcome: operators_read_sufficiently_fresh_data
metric: learning.report.data_age_seconds
metric_type: gauge
metric_unit: seconds
scope:
  env: prod
  report: daily_sales
source_sampling: roughly_every_30_seconds
space_aggregation: max_within_each_region
within_slice_aggregation: max
group_by:
  - region
slice_seconds: 60
good_condition: value <= 120
slo_target_percent: 99.5
slo_window_days: 30
owner: sales_data_team
coverage_evidence:
  - telemetry_lag
  - expected_reporting_region_count
  - observations_per_slice
```

Good is defined here as "the maximum measured value per minute, after aggregating within region scope, does not exceed 120 seconds." It does not guarantee every single moment was continuously observed. Conclusion quality also depends on sampling frequency, clocks, and emitter completeness.

When deployed in an authorized environment, verification scenarios should reflect the design's exact intent:

| Known Scenario | What the Measurement Must Show |
|---|---|
| Metric records 119 seconds in slice | Value lies on the good side of the threshold |
| Representative value equals 120 seconds | Slice still passes because comparator is `<=` |
| Observation of 180 seconds with maximum design | Bad value is not hidden by averaging |
| One region violates, other passes | Overall reflects the slice having a violating group |
| Emitter stops sending | Timeline and coverage evidence show missing data, not just SLO ratio |
| Two sources report inconsistent values | Regional aggregation still matches the chosen max contract |

These scenarios validate collection and calculation, not excuses to shift thresholds until everything turns green. If the metric measures job timestamps while users still read stale cached data, fix the observation point or change the scope description; raising the threshold will not resolve a mismatch between user outcomes and the measured indicator.

In handoff documentation, note the definition version. Switching from average to maximum, changing five-minute slices to one-minute slices, adding regions to group-by, or altering how data age is calculated can change ratios even without changing serving behavior. When comparing before and after, place measurement changes alongside deployment and incident history.

A concise description attached to the SLO could read:

```text
Measures production sales report data freshness by region.
Each 1-minute slice is good if max measured data age does not exceed 120 seconds.
Overall requires all region groups to be good in the slice.
Missing data counts as uptime under Time Slice; see also coverage dashboard.
Owner: sales data team.
Investigation sources: data-age metric, report update logs, and related query traces.
```
