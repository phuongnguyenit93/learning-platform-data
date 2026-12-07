# Monitoring Latency Distributions with Percentiles

Average latency can look normal while a subset of requests is much slower than the rest. Percentiles help describe positions across that distribution: the typical experience, the near-tail region, and slower requests. However, `p95` or `p99` is only meaningful when you know which measurement set it was computed from, over what timeframe, and using what aggregation.

This lesson belongs to the **Advanced Alerting** chapter, guiding how to use percentiles to observe and design latency monitors in Datadog. Metrics, number sets, and thresholds in this lesson are self-constructed for lab purposes. The content does not emit telemetry, modify instrumentation, enable percentiles on an account, create monitors, or send real notifications.

## 1. A Percentile Is a Position in a Distribution, Not an Average

Think of sorting durations from smallest to largest and finding a fractional position. `p50` describes the middle region; `p95` and `p99` look farther out toward the slow tail.

| Metric | Question it helps answer | Limit to keep in mind |
|---|---|---|
| Average | What is the mean time of the measurement set? | Does not adequately show shape and tails |
| `p50` | How is the middle of the distribution behaving? | May barely move when a small group slows down |
| `p95` | Where does the threshold sit that ~95% of observations do not exceed? | Does not detail the remainder of the tail |
| `p99` | How does a farther point in the distribution tail behave? | Sensitive to small observation counts and extreme values |
| Max | What is the single largest observed value? | One individual measurement can dominate |

Exact finite quantile definitions and estimation methods can differ. Therefore, "around 95%" descriptions must be read alongside source methodology and precision, not treated as a guarantee that individual requests match that exact latency mark.

`p95 = 300 ms` does not mean 95% of requests are **slower than** 300 ms, nor that the average of 95% of requests is 300 ms. It describes a positional boundary within the chosen observation set.

## 2. Example: A Slow Tail Masked by Average

Completely self-constructed duration set of 100 requests:

```text
95 requests: 100 ms each
 5 requests: 1,000 ms each

Average = (95*100 + 5*1000) / 100 = 145 ms
```

For hand calculations in this lesson, we use the **nearest-rank** convention: sort and pick position `ceil(p/100 * N)`. This is an illustrative convention, not a claim that Datadog computes quantiles by storing and sorting every raw sample this way.

| Illustrative metric | Position among 100 values | Result |
|---|---:|---:|
| `p50` | 50 | 100 ms |
| `p95` | 95 | 100 ms |
| `p99` | 99 | 1,000 ms |
| Max | 100 | 1,000 ms |

An average of 145 ms and `p95` of 100 ms do not negate the 5 requests taking 1 second. Operators must choose metrics according to the portion of experience they want to watch and also inspect distribution shapes and counts.

A single percentile alone also does not explain root cause. The slow subset might belong to another endpoint, a region, a version, or valid heavier work. Narrow the population and cross-check logs/traces within authorized scope.

## 3. Choose the Right Data Source to Preserve Distribution Aggregation

In Datadog, DISTRIBUTION supports aggregating distributions across multiple sources; percentiles are computed from data structures representing the value set. HISTOGRAM computes summaries at the Agent per interval; pre-computed summaries sent up are not equivalent to keeping the underlying distribution to merge. See [Metrics Types](https://docs.datadoghq.com/metrics/types/).

| Available data | What you can do | What you should not infer |
|---|---|---|
| Duration distribution of exact measurement set | Query percentiles across supported scopes/windows | Every other source shares the same request set |
| Gauge of average duration | Track reported average values | Reconstruct original request `p95`/`p99` |
| Gauge of `p95` per host/interval | View each source's `p95` summary | Average them into a population-wide `p95` |
| Log/span duration query | Percentile over queried visible events | Automatically equals all application requests |

A metric name containing `.p95` does not prove its data type is DISTRIBUTION. Check metric metadata/type and how it is instrumented.

For custom distributions, Datadog uses DDSketch and provides percentile aggregations/advanced query toggles in Metrics Catalog. Only tags and query scopes properly configured can be used as expected. See [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Do not change the type of an existing metric name just to try percentiles. If a new measurement source is needed, design the name/contract and lifecycle cleanly in a separate instrumentation task; this lesson only covers reading and reference configuration.

## 4. Data Contract for a Lab Duration Metric

Hypothetical self-constructed metric:

```text
Name: lab.checkout.request.duration
Type: DISTRIBUTION
Unit: millisecond
One observation: duration of one completed request for the selected operation
Designed tags: env, service, region, version, operation
```

Items to clarify before querying:

- At which boundaries do duration start and stop?
- Does it include queue wait, retries, or dependency calls?
- Are timeouts, canceled requests, and errors recorded with durations?
- Does one request produce exactly one observation for this question?
- Are there sampling, filtering, or uninstrumented components?
- Are tags stored/queryable with identical meaning across sources?

If only successful completed requests are recorded, percentiles omit timed-out requests left out of the set. If retries emit multiple observations, the measured set reflects attempts in that sense rather than necessarily one user request experience.

Two durations sharing the same unit yet different boundaries should not be merged arbitrarily. For instance, server duration and end-to-end browser-to-render duration answer two distinct questions.

A contract tells on-call responders which part of the system `p99` covers and which parts lack coverage.

## 5. Read `p50`, `p95`, `p99` Alongside Count in the Same Scope

Reference lab metric expressions:

```text
p50:lab.checkout.request.duration{env:lab,service:checkout}
p95:lab.checkout.request.duration{env:lab,service:checkout}
p99:lab.checkout.request.duration{env:lab,service:checkout}
count:lab.checkout.request.duration{env:lab,service:checkout}
```

These queries are unexecuted; they require a distribution metric, enabled percentile features, and real tags where tested. `count` must be interpreted according to count/rate representation and window aggregation used by the widget/editor, not just an unlabeled number.

One way to organize a dashboard:

| Panel | Purpose |
|---|---|
| Timeseries `p50`/`p95`/`p99` | Track how distribution positions change over time |
| Count/traffic in same scope | Know the observation volume behind the percentiles |
| Duration heatmap | View common bands, multi-modality, and slow tails |
| Table by operation/region/version | Narrow scope for deeper investigation |

If `p50` stays nearly flat while `p99` rises, inspect the tail and related request subset. If every percentile shifts upward together, much of the population may be affected. This is a diagnostic clue to verify, not an automatic root-cause diagnosis.

Specify units explicitly. Under the lab contract, `500` means 500 ms; an APM metric or another source may use a different base unit. Changing graph display labels does not replace verifying the actual numeric scale.

## 6. APM Distributions and Log/Span Percentiles Can Differ in Population

Datadog provides APM latency distributions like `trace.<SPAN_NAME>`; these are distribution metrics—do not pick legacy duration summaries by mistake just because "duration" is in the name. See [Trace Metrics — Latency distribution](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/#latency-distribution) and [DDSketch-based Metrics in APM](https://docs.datadoghq.com/tracing/guide/ddsketch_trace_metrics/).

Illustrative query using an operation placeholder for design:

```text
p95:trace.<SPAN_NAME>{env:lab,service:checkout}
```

`<SPAN_NAME>` is not a literal usable string; pick the actual metric for the observed operation. Verify the unit and supported tags on that trace metric.

Trace metrics differ in calculation and population from a query over indexed/searchable spans or a log dataset. Trace Metrics docs also note exceptions when OpenTelemetry sampling happens in the SDK. Hence, when comparing two `p95` figures, check calculation source, sampling, and scope instead of assuming they must match.

Comparison checklist:

```text
Same service/env/operation?
Same resource, status, version, and timeframe?
Same duration boundaries and unit?
Is one a metric distribution and the other a specific log/span set?
At what stage did sampling/filtering occur, if any?
```

If one side only keeps slow requests, its percentile is not automatically the percentile of all requests. Conversely, an aggregated distribution does not show individual traces you can click open.

## 7. Do Not Average Host Percentiles and Call It Service-Wide Percentile

Percentiles are not additive or mergeable by averaging summaries. A self-constructed counterexample:

| Host | Request count | Duration per request | Illustrative nearest-rank `p95` |
|---|---:|---:|---:|
| A | 1,000 | 100 ms | 100 ms |
| B | 10 | 2,000 ms | 2,000 ms |

The average of both `p95` values is `(100 + 2000) / 2 = 1050 ms`.

Yet the combined set has 1,010 requests, 1,000 of which sit at 100 ms. Under the lesson's hand calculation convention, the `p95` position is `ceil(0.95 * 1010) = 960`, still inside the 100 ms group. The population-wide `p95` is 100 ms in that example.

Even a request-count-weighted average of both `p95` values:

```text
(1000*100 + 10*2000) / 1010 ≈ 118.81 ms
```

does not equal the combined `p95`. Pre-computed percentile numbers have lost the distribution shape needed to recompute a joint quantile.

For a service-wide percentile, use a distribution source supporting sketch/observation merging across the target request set. To find hosts with high `p95`, keep `by {host}` and accurately label them per-host `p95` values. Both questions are useful, yet measure different quantities.

A table or top list taking `max` of per-host `p95` answers "which host has the highest `p95`," not the `p95` across all requests. Keep titles and units clear so readers do not confuse them.

## 8. Whole-Window Percentile Differs from Averaging Bucket `p95`s

Just like hosts, time buckets can carry very different request volumes. A high-traffic bucket and a low-traffic bucket do not contribute equally when merging a distribution across the entire window.

Self-constructed example:

```text
Interval A: 1,000 requests, all 100 ms
Interval B:    10 requests, all 2,000 ms
```

The average of the two bucket `p95` values is 1,050 ms, whereas the `p95` of all 1,010 requests combined in the example is 100 ms. Naming an average of summaries "5-minute p95" does not turn it into the quantile of requests over 5 minutes.

When reading queries/widgets/monitors, distinguish:

| Quantity | Question |
|---|---|
| `p95` of distribution within each bucket | How does `p95` change at each plotted interval? |
| `p95` of distribution across the whole window | Where is `p95` of all observations in the window? |
| Max of existing bucket `p95`s | Which bucket had the highest `p95`? |
| Average of existing `p95` summaries | What is the mean of those summary numbers? |

Verify the distribution source's actual evaluation mode rather than guessing from an alias or partial syntax. If the input data is only a `p95` gauge, it cannot recover the lost distribution.

Distributions have their own rollup mechanics; do not blindly copy `.rollup(avg,60)` from a gauge assuming it computes exact minute-wide request quantiles. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/) documentation details aggregator parameter differences for distributions.

When zooming graphs or changing timeframes, re-check resolution and the evaluated observation set. A smoother line does not prove slow requests disappeared or never existed.

## 9. Low-Traffic `p99` Can Sit Near an Extreme Observation

Observation count determines how finely tails can be interpreted. Under the lesson's nearest-rank convention:

| N | `p95` position | `p99` position | What to note |
|---:|---:|---:|---|
| 20 | 19 | 20 | `p99` equals the maximum value in this sample |
| 100 | 95 | 99 | A handful of tail observations strongly dominate |
| 10,000 | 9,500 | 9,900 | Many more observations describe the tail region |

This is a statistical example, not a description of exact Datadog estimator outputs. It shows why the same label `p99` carries vastly different amounts of evidence across groups/windows.

No single minimum request count makes every `p99` "reliable enough" for all workloads. Review distribution shape, sampling, cadence, and acceptable variance. Do not apply an arbitrary volume rule without checking whether low-traffic periods still carry critical impact.

To cut noise, you can consider window length, grouping, or a goal-aligned volume condition. Still, explicitly note what goes undetected during low request periods and which other path monitors those conditions.

Always place same-scope `count`/traffic near percentiles during investigation. Service-wide count does not adequately explain a rare endpoint's `p99` if the two panels filter differently.

## 10. Configure Monitors Around a Clear Percentile Quantity

Metric threshold monitors on distributions support evaluating percentiles over a time range; see [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/) and [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Reference design for the lab:

| Config item | Intent |
|---|---|
| Source | Distribution `lab.checkout.request.duration` |
| Filter | `env:lab`, `service:checkout`, specific operation if that is the question |
| Statistic | `p95` of the selected distribution |
| Evaluation | Percentile of the window dataset per source-supported mode |
| Window | 5 minutes in the lab example |
| Operator | Above, `>` |
| Warning/critical | 350 ms / 500 ms, illustrative benchmarks only |
| Warning/critical recovery | 300 ms / 400 ms if used in the lab design |
| Missing data/volume | Choose and document separately; do not fill 0 ms latency |

Configure via the metric monitor editor: pick distribution, percentile, and corresponding evaluation, check preview, then read/export the definition to see the saved query. Do not replace it with an average of `p95` gauges while keeping a "whole-window request p95" description.

If managing via API, use the exported definition from a prepared configuration and check against current schema. Metric expressions in Section 5 are for reading data; monitor queries must reflect the exact evaluation mode supported by the distribution source.

"`p95` over 5 minutes" does not automatically mean "every single minute in 5 minutes had `p95` above 500 ms" or "conditions stayed bad continuously for 5 minutes." The window defines the calculation set; persistence or state rules are separate configuration details.

Recovery threshold is an additional level to exit state under the corresponding condition, not a count of wait seconds. Check [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/) and test boundary values, upward crossings, and downward crossings.

## 11. Percentage of Requests Meeting a Target vs. `p95` Are Two Ways of Framing Questions

A percentile tells the time at a position in the distribution. A ratio of "requests under 500 ms" tells how many observations meet a fixed mark.

Self-constructed example, 100 requests: 94 requests at 100 ms, 6 requests at 900 ms. By hand calculation:

```text
p95 = 900 ms
Share under 500 ms = 94 / 100 = 94%
```

Both numbers describe the same set from two directions. If the boundary to guard is 500 ms latency, good/total counts directly measure an event-based target, whereas `p95` is helpful for watching distribution shifts.

Datadog supports threshold queries on distributions when the appropriate feature is enabled, counting observations against a threshold. See [Distributions — Threshold Queries](https://docs.datadoghq.com/metrics/distributions/#threshold-queries). This is not counting pre-aggregated `p95` values.

Do not directly infer an SLO commitment or error budget solely because a `p95` line stays green over a short window. You need the exact same event population, good/bad criteria, evaluation interval, and missing-data handling.

Also keep comparisons exact: "under 500" and "not exceeding 500" differ on requests equal to 500. Ties, quantile conventions, and estimation bounds must be understood when verifying right near the boundary.

## 12. Missing Data, Timeouts, and Units Can Cause Misread Percentiles

A distribution with zero observations in a window does not mean zero latency. If you need to track presence or stopped traffic, handle that separately in the monitor policy.

Cases to distinguish:

| Case | Risk when looking only at percentiles |
|---|---|
| No valid traffic | No new sample set, yet looks like zero errors/problems |
| Instrumentation records completed requests only | Timeouts/cancellations fall outside the set |
| One group stops reporting | Remaining percentiles stay healthy while coverage drops |
| Late-arriving data | Historical graphs opened later differ from data ready at monitor evaluation |
| Misunderstood unit | Thresholds off by 1,000× or 1,000,000× |
| Filter restricted to successes | Excludes slow/failing requests from the actual question |

With lab unit milliseconds:

```text
500 ms = 0.5 s = 500,000,000 ns
```

Record the numeric unit used by queries/evaluations, not just graph labels. Auto-formatting helps readability yet does not replace verifying sources and actual compared marks.

If instrumentation changes to include timeouts or alter duration boundaries, the new distribution can shift because the measured population changed. Record version/contract changes so history reviewers do not mistake every shift for performance degradation.

Do not insert fake 0 observations to fill idle periods. They skew distributions and drag percentiles down, breaking the original measurement goal.

## 13. Percentiles Need Distribution Shape Context

Two duration sets can share identical `p95` yet differ completely in `p99`, max, or request count. A few percentile lines do not reconstruct the full shape, so view distributions during investigation.

Datadog offers Distribution Widgets and Heatmap Widgets. For Distribution Widgets, distinguish histograms of point values from histograms of group-aggregated values; see [Distribution Widget](https://docs.datadoghq.com/dashboards/widgets/distribution/). Heatmaps track value distributions over time; see [Heatmap Widget](https://docs.datadoghq.com/dashboards/widgets/heatmap/).

| View | Useful question |
|---|---|
| Timeseries `p50`/`p95`/`p99` | When did distribution positions shift? |
| Distribution of duration points | How many modes exist, and how far does the tail stretch in the chosen set? |
| Duration heatmap | Over what periods did slow bands appear and vanish? |
| Percentile/count table by operation | Which scope narrows investigation? |

Do not feed per-host averages or per-host `p95` values into a histogram and call it the distribution of all requests. Each input is already a per-host summary carrying different weighting and info than individual request observations.

Heatmap colors must be read alongside legend/bins/query. Dark bands do not automatically mean bad; they may simply hold many observations. Clipping the Y-axis to focus on low latencies hides the tail from view without eliminating slow requests.

Do not sum `p50`, `p95`, and `p99` into one score or toward 100%. They are positions on the same value axis, not mutually exclusive request buckets.

## 14. Grouping Pinpoints Scope While Risking Over-Fragmentation

If service-wide `p99` rises, break down by meaningful, queryable dimensions:

```text
p99:lab.checkout.request.duration{env:lab,service:checkout} by {region}
p99:lab.checkout.request.duration{env:lab,service:checkout} by {version}
```

These are unexecuted lab templates. Keep identical time windows, units, and remaining filters when comparing; a panel filtered to successes and one including errors answer two different questions.

Splitting helps isolate a slow region or version. Yet each group has its own count; a rare endpoint might hold only a few observations across the entire window. Do not cite service-wide counts as coverage evidence for that tiny group.

A service-wide percentile shift can also come from workload mix changes. For instance, requests for a naturally slower operation increase while each operation's own latency stays unchanged. Requests indeed experience higher overall latency, yet the driver is traffic mix rather than individual operations slowing down.

When comparing new vs. old versions, check which requests each serves. If the new version receives different traffic types or regions, a `p99` difference alone does not prove new code is slower.

Specify actionable tags before expanding grouping dimensions. Do not add user ID or request ID to multiply groups and expect per-group percentiles to represent general experience.

## 15. Verify with Known Number Sets and Contextual History

A solid plan includes both simple arithmetic checks and authorized real history to judge usefulness.

| Case | What to verify |
|---|---|
| All durations equal 100 ms | Percentiles reflect identical duration; unit matches |
| 95 values at 100 ms, 5 at 1,000 ms | Differences among `p95`, `p99`, and average per convention/estimator |
| Two hosts with vastly different volume | Global percentile is not replaced by summary average |
| Two buckets with different volume | Whole-window percentile is not misread as bucket `p95` average |
| Window with only a few observations | Count/volatility clearly interpreted |
| Timeouts excluded from source | Population limit documented |
| Late data or missing groups | Missing-data policy and timing verified separately |
| Version shift or operation mix change | Population shift distinguished from individual request slowdown |

Datadog distributions rely on DDSketch estimation, so displayed digits need not match hand-sorted values to every decimal. [DDSketch-based Metrics in APM](https://docs.datadoghq.com/tracing/guide/ddsketch_trace_metrics/) explains relative error guarantees for respective percentiles. Check tolerances and source conditions before drawing conclusions right at a threshold.

For monitors, use preview and evaluation history of the supported type to see how settings evaluate. Keep query/options versions, scope, and independent scenario labels. Current preview is not an automatic runtime notification log of an older configuration.

Test values below, equal to, and above threshold; upward/downward moves and recovery; missing-data periods; low- and high-traffic hours. If a case lacks history, record it as unverified rather than assuming it works based on another case.

Metric monitors using percentile aggregators do not generate snapshot graphs in notifications per notes in [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/). Provide context or investigation links instead of treating missing snapshots as proof the monitor did not run.

## 16. Design Tags and Costs Around Actual Required Granularity

Distributions can require multiple dimensions for investigation, yet every tag combination and percentile setting must align with your organization's data model and billing. Datadog details related billing models at [Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Do not assume enabling percentiles and keeping all tags has zero usage impact. Nor apply a single fixed pricing formula across contracts; check your active model, usage data, and enabled features.

A lab design can start with purposeful dimensions:

```text
env: identifies environment
service/operation: identifies the unit of work monitored
region: compares operational scope
version: tracks rollout changes when needed
```

Every dimension needs a query or action justification. Request IDs, fine-grained timestamps, or user identifiers create massive cardinality and do not belong as default metric grouping tags for service `p95` questions.

If configuring tag exclusions from queryable sets, verify which monitors/dashboards depend on those tags first. A metric still being emitted does not prove all old groupings remain queryable.

Enable additional percentiles purposefully: `p50` clarifies baseline, `p95`/`p99` illuminate tails, yet not every screen needs all percentiles. Toggling account-level features belongs to separate configuration tasks; this lesson makes no usage or billing changes.

## 17. Investigation Scenario: `p99` Rises While `p95` Barely Moves

Suppose a lab set has ~98% fast requests and 2% very slow requests. Roughly speaking, `p95` stays in the fast region while `p99` enters the slow band. Responders must investigate that 2% rather than declaring the service fine just because `p95` stayed flat.

A sound investigation path:

1. Confirm the distribution source and duration contract did not just change.
2. Check count, window scope, and units across panels.
3. Inspect heatmap/distribution to identify a new slow tail or secondary mode.
4. Break down by queryable operation/region/version, always checking per-group counts.
5. Cross-check logs/traces within authorized scope for dependencies, retries, or queues.
6. Verify whether errors/timeouts are inside the observation set or omitted by the source.
7. Record impact and hypotheses separately without assigning root cause from one percentile line.

For example, seeing the slow band concentrate on one operation does not automatically prove that operation's code broke; it could be receiving larger payloads, calling a different dependency, or undergoing a traffic-mix shift. Gather more evidence before code fixes.

If `p99` spiked during a window with tiny request volume, record the coverage limitation. If a real tail persists with impact, do not dismiss it as "only 2%" and ignore team service targets.

Upon recovery, verify distribution, count, and the protected impact. A falling `p99` line can happen because a slow operation stopped receiving traffic or stopped emitting telemetry, not just because processing sped up.

## 18. Lab Exercise: Monitoring Percentiles

**Step 1 — Pick the question.** Write down the request set and slice of experience to monitor: whole service, one operation, or one region. Record why `p95` or `p99` fits and the action when crossed.

**Step 2 — Verify the source.** Confirm distribution type, unit, tags, sampling, and recorded timeout/error cases. If only average/`p95` gauges exist, document the limitation rather than building a global percentile from summaries.

**Step 3 — Hand-calculate a number set.** Use the lesson's illustrative nearest-rank convention to compare average/`p50`/`p95`/`p99`. Note this is a learning convention while the product uses its own estimator.

**Step 4 — Prepare lab panels.** Place `p50`/`p95`/`p99` alongside `count` using identical filters/timeframe. Add a distribution of points or heatmap if backed by an appropriate source; label axes and input types clearly.

**Step 5 — Design the monitor.** Pick distribution percentile evaluation over the target window, unit, and lab threshold. Use the editor and exported definition to verify exact saved config; no live monitor creation is needed if scope is design only.

**Step 6 — Cross-check authorized history.** Include normal baseline, tail spikes, low traffic, deploys, and missing/delayed data if available. Read candidates with count/groups; do not overfit to one known incident.

**Step 7 — Verify states and notifications separately.** If assigned lab deployment, record transitions, recovery, and evaluation data. Test sending happens only when scope includes destinations; this lesson sends no notifications.

**Step 8 — Report completed work and limits.** Distinguish prepared queries/monitors, read sources, reviewed previews, and tested runtime/delivery. Explicitly note any request groups lacking coverage.

A concrete report looks like: "Designed `p95`/`p99` panels on a millisecond duration distribution alongside count; queries not yet executed. Hand-worked sample showed host `p95` averages differ from global `p95`. 5-minute percentile monitor and lab thresholds are design-only; features not yet toggled or deployed."

## 19. Misconceptions to Avoid

| Misconception | Question to double-check |
|---|---|
| `p95` is the average of 95% of requests | Are we discussing a quantile or an average? |
| Good `p95` means no very slow requests exist | What is in the remaining tail, `p99`, max, and count? |
| Averaging host `p95`s gives service-wide `p95` | Do we have a distribution source merging actual observations? |
| Weighted average of `p95`s fixes it | Do summaries retain enough distribution shape to recompute quantiles? |
| `p99` on 20 requests equals `p99` on tens of thousands | How much evidence exists in the tail region? |
| `p95` over 5 minutes means every minute crossed | What exact quantity is evaluation computing across the window? |
| No data means 0 latency | Are there real observations, or is policy/fill generating numbers? |
| Log/span `p95` must match APM metric `p95` | Do both sources share identical scope and sampling? |
| `ms` label proves threshold uses ms | What are the underlying numeric unit and conversion? |
| Splitting into many groups always improves percentiles | Are per-group counts and actionability still sufficient? |

These questions support learner study and verification. They do not record that an expert module Content QA pass has been run.

## 20. Latency Distribution Monitoring Handover Template

```text
Experience target / owner:
Source: custom distribution, APM metric, or event query
Metric/operation and request set:
Duration boundaries / unit:
What one observation represents:
Errors, timeouts, cancellations, retries, and sampling:
Queryable tags / scope / grouping:

Percentiles to monitor and rationale:
Count/volume in same scope:
Window / resolution / evaluation mode:
Threshold, operator, and recovery:
Missing-data / low-volume behavior:

Percentile / distribution of points / heatmap panels:
Logs/traces sources for follow-up investigation:
Fixtures and contextual history:
Observed results vs. design-only pieces:
Coverage limits, estimation bounds, and delayed data:

Tags/percentile settings tied to usage:
Definition version and instrumentation changes:
Whether message/routing/delivery has been verified:
Configuration rollback method and review schedule:
```

Percentiles illuminate experience slices that averages obscure. Maintain accurate populations, distribution sources, windows, and units; read them alongside counts and distribution shapes. When monitors reflect that exact quantity as well, operations teams can catch and investigate slow tails without assigning false meaning to a `p95` or `p99` number.
