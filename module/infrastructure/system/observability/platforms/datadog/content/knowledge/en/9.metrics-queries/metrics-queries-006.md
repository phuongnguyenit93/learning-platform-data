# Distribution Percentiles and the Limits of Averaging Percentiles

A service has two instance groups. The first group receives very many fast requests, and the second group receives few slow requests. Each group has its own P95. If you take the average of the two P95s and call it the service-wide P95, you have changed the question and may reach the wrong conclusion.

A percentile is a property of **a set of observations**. To compute a quantile of the combined set across multiple sources or intervals, you need data that supports merging distributions. Distributions in Datadog serve this kind of aggregation under configured capabilities, rather than keeping only a local P95 number.

This lesson explains how to read percentile queries, define the scope of the observation set, and avoid averaging quantiles. Figures are illustrative; actual quantile conventions and approximation methods must be understood according to the tool and data in use.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain P50, P95, and P99 using a concrete observation set.
- Distinguish distribution percentiles from gauges containing pre-computed percentiles.
- Write percentile queries by service, environment, and group to inspect.
- Prove why averaging—even weighted averaging—of P95s is not the whole-set P95.
- Distinguish per-bucket percentiles from whole-window percentiles.
- Identify the effects of low sample counts, sampling, missing data, and changing workloads.
- Select complementary evidence to investigate slow requests.

You should understand that distributions ingest observations and have their own aggregation mechanics. You do not need to alter a production metric to do the exercises.

## 2. Percentiles Describe Position in a Value Set

Suppose request durations are sorted from smallest to largest. P95 describes a position near the level at or below which roughly 95% of observations lie, depending on convention and approximation.

```text
P50: commonly called the median.
P95: a view of the slower tail compared to the majority of requests.
P99: focuses deeper into the tail.
```

A P95 of 200 ms does not mean every request took 200 ms. It also does not tell you the exact count of requests exceeding an arbitrary threshold or which requests were slow.

### Calculation Conventions Must Be Kept Clear

With small sets, different rank-selection or interpolation methods can yield different numbers. In hand-calculated examples, nearest rank can be used for clarity. Real systems may use approximation structures suited to data scale.

When an operational threshold sits close to a quantile value, understand the calculation and data properties. Do not interpret many decimal places on screen as a guarantee of absolute precision.

### A Quantile Is Not a Confidence Level

P99 does not mean "99% sure this conclusion is right". It speaks about position in the distribution of observations used, not the certainty of a root-cause hypothesis.

## 3. Distributions Preserve Different Aggregation Capabilities Than a P95 Gauge

Compare two models:

```text
Model A:
Each source computes P95 locally and sends only one number.

Model B:
Sources send observations through a distribution mechanism,
so the platform can aggregate distributions across supported scopes.
```

In A, data has already lost much information about count and shape. A single P95 number is not enough to reconstruct all observations.

In B, the distribution mechanism retains the information needed for supported aggregations, typically in an aggregated structure rather than an ID-tagged event per observation. You should not infer that every raw request was stored for lookup.

### Metric Name Does Not Determine Type

A metric named `checkout.latency.p95` may simply be a gauge holding pre-computed quantiles. It does not automatically become a distribution.

To use distribution percentile operations, check the source type, submission path, metadata, and percentile capabilities configured for the metric. Renaming or changing metadata does not recover old observations that were never retained.

## 4. Percentile Queries in Datadog

Suppose `lab.checkout.duration_ms` is a semantically valid distribution, with the needed percentile capabilities already configured.

Examples:

```text
p50:lab.checkout.duration_ms{env:lab,service:checkout-api}
p95:lab.checkout.duration_ms{env:lab,service:checkout-api}
p99:lab.checkout.duration_ms{env:lab,service:checkout-api}
```

These queries should be read by:

- Which distribution metric is used.
- Which tags restrict the observation set.
- Current time range and rollup.
- Which groups are kept or merged.
- Unit and scope of the measured operation.

Do not use percentile syntax as a way to fix a gauge source. The source must provide data suitable for the aggregation.

### Grouping to Narrow Scope

Example viewing by region:

```text
p95:lab.checkout.duration_ms{env:lab,service:checkout-api} by {region}
```

Each group answers the question about that group's distribution within the query scope. Removing `by {region}` can give a merged view via distribution mechanics, but does not mean averaging the P95 values on screen.

Choose grouping dimensions that are stable and operationally meaningful. Do not group by request ID to find individual requests from an aggregated metric.

## 5. Example of Why Averaging P95 Answers the Wrong Question

Suppose in the same window there are 1,000 requests and all observations are complete:

| Group | Request count | Duration per request | Local P95 in example |
| --- | --- | --- | --- |
| A | 980 | 10 ms | 10 ms |
| B | 20 | 1,000 ms | 1,000 ms |

Unweighted average:

```text
(10 + 1,000) / 2 = 505 ms
```

Yet when merging all observations, the first 980 values are 10 ms. Under the nearest-rank convention, the P95 position is 950 out of 1,000, so the overall P95 equals 10 ms.

505 ms is not the P95 of all requests.

### Weighted Average Still Cannot Fix Quantiles

If using request counts as weights:

```text
(980 × 10 + 20 × 1,000) / 1,000 = 29.8 ms
```

29.8 ms is also not the overall P95. In this particular number set, it is the mean duration because each group has only a single duration level.

Weighting helps merge means when you have the right information, but a quantile is a different calculation. Do not apply the formula for the mean to quantiles.

### Lost Information Cannot Be Recreated from One Number

Different distributions can share the same local P95. Knowing only each group's P95 and count still does not describe enough of the shape to compute every quantile of the combined set.

To merge, you need data or an aggregation structure with suitable capabilities.

## 6. A Good P95 Can Still Miss an Affected Group

In the example above, the overall P95 is 10 ms, yet 20 requests took 1,000 ms. Under the stated convention, P99 falls into the slow portion.

This does not make P95 wrong. P95 answers a different question from "are any users experiencing slowness?" or "is group B having a good experience?".

Complementary views can include:

- P50, P95, and P99 when data supports them.
- Observation counts and traffic volume.
- Distribution by route, region, or key version.
- Rate exceeding a duration threshold if the data mechanism supports it.
- Sample traces and logs for detailed investigation.

Do not pick the highest possible percentile out of habit. Choose based on the user experience to protect, sample volume, and operational action.

### Threshold-Breach Rate Is Not Fully Determined by P95 Alone

In the example set, you can compute that exactly 2% of requests exceed 300 ms because you know all numbers. Looking at P95 alone does not give all of that information.

If the requirement is the rate of requests reaching a threshold, design data and queries suited for that rate. Do not substitute a standalone P95 and infer every violation count.

## 7. Per-Bucket Percentiles Differ from Whole-Window Percentiles

A timeseries usually has multiple points across time buckets. Each P95 point may be the percentile of the distribution in the corresponding bucket according to query mechanics.

Example:

```text
10:00–10:01: P95 of the first bucket.
10:01–10:02: P95 of the second bucket.
10:02–10:03: P95 of the third bucket.
```

If you take the avg of those three numbers, the result is the average of per-bucket P95s. It is not automatically the P95 of all requests over three minutes.

### Wanting a Single Value for the Entire Range

Confirm whether the tool or widget performs:

```text
Percentile over the merged distribution of the viewed range?

Or an aggregation over the already-computed percentile points?
```

The two operations are not equivalent. When using a single-value widget or an extra formula, check time aggregation semantics instead of just looking at the P95 label in the query.

Distributions have their own aggregation behavior. Do not apply every gauge avg rollup parameter to a distribution expecting quantile meaning to remain intact.

### Last Bucket and Late Data

An open bucket may only contain part of the requests. Long unfinished requests or late-arriving samples can change the result afterward.

Compare intervals with comparable coverage and record timestamps clearly. Do not assume a value at the latest timestamp already represents the entire bucket completely.

## 8. The Observation Set Must Be Defined Before Comparing

A latency metric may include:

- Server-side HTTP requests.
- Client-side HTTP calls.
- Individual internal spans.
- Successfully completed tasks.
- Successes, errors, and timeouts per design.

If one request spawns multiple spans and all spans are sent into the same distribution, the metric's percentile describes the set of recorded operations, not automatically the incoming request percentile.

Keep the unit of observation clear:

```text
One value = which single execution?
Where does it start and end?
Does it include queue wait?
Is it recorded on error or cancellation paths?
```

### Unfinished Requests May Not Yet Have a Duration

If recorded only on completion, a very slow running request has not yet contributed a duration value. During that period, fast completed requests can make up most of the available data.

Combine in-flight counts, queues, timeouts, and service state to understand ongoing impact. Do not use a temporarily good percentile as sole proof that no requests are stuck.

## 9. Low Sample Counts and Sampling Affect Interpretation

### Low Sample Counts

With 10 observations, a very high percentile can lie close to the maximum value under calculation conventions. A small change in the observation set can make the result jump sharply.

There is no universal minimum sample count for every goal. Consider volume, variance, and decision criticality. When comparing two groups, a low-request group must be read differently from a high-load group.

### Sampling and Selected Data

If a source only records a subset of requests, the observed distribution reflects the recorded slice under that mechanism. If only slow requests or only success paths are captured, the dataset may not represent the entire service.

Do not assume distributions automatically fix every sampling bias. Also do not apply arbitrary sampling flags if the client and metric type do not support the desired interpretation.

For metrics generated from another pipeline, identify which dataset they are based on. Data generated before selection and data based only on retained events can have different scopes.

### Missing Sources

If a slow instance group stops reporting, the aggregated P95 can drop because the observation set changed. Check coverage, freshness, and source count, not just the percentile value.

## 10. Comparing Versions and Routes in the Right Scope

Suppose a new version has a higher P95. Keep or verify:

```text
Organization / site:
Environment:
Service:
Metric and unit:
Route or job type:
Time range:
Observation count and traffic:
Recording policy:
Rollout conditions:
```

If a canary receives specifically heavy requests, a P95 difference may reflect workload mix. If old and new versions use different measurement boundaries, the numbers are also not comparable.

You can group by version or route to narrow down, but check sample counts and remaining dimensions. Do not use "service-wide" to hide a critical route with low traffic.

### Names and Units Must Be Uniform

If one source sends milliseconds while another sends seconds into the same distribution, the distribution mixes two scales. Changing the display unit does not know which values need separate conversion.

Fix the source, use a consistent metric contract, and explicitly mark the time range where data may be unreliable.

## 11. A Simple Source Configuration to Understand the Data

Example of an observation sent via DogStatsD distribution:

```text
lab.checkout.duration_ms:120|d|#env:lab,service:checkout-api,route:create_order,result:success
```

In the example:

- 120 is the duration of one observation in ms.
- Route is a normalized value, not containing an order ID.
- `result` is a finite set of outcomes.
- There is no request ID in tags.

Multiple sources can emit the same metric contract with appropriate source tags. The distribution mechanism supports aggregation over configured query scopes; there is no need to send local P95s instead of those observations.

In real deployments, verify client, batching, transport path, percentile capabilities, and usage. Payloads have no per-observation ACK over UDP, so pipeline coverage must be evaluated.

## 12. From Percentile to Root-Cause Investigation

A rising P95 indicates that the shape or latency level of the observation set changed. It does not yet point to the database, CPU, or a deployment as the cause.

An investigation loop might be:

1. Confirm service, environment, unit, and fresh data.
2. Check observation count along with traffic.
3. Break down by meaningful route, region, or version.
4. Correlate deployment milestones and dependencies.
5. Open sample traces or logs in the same scope if collected.
6. Verify hypotheses with multiple appropriate data sources.

One slow trace explains one concrete sample. Do not treat it as representative of all requests without checking it against the distribution and aggregate numbers.

Coincidence in time is a clue, not confirmed causality.

## 13. Percentile Alerting Needs Traffic and Freshness Too

Before setting a monitor, determine:

- Which percentile reflects the experience goal?
- What window must it cover and what is the actual sample count?
- Which outcomes are included in the observation set?
- What is the behavior when there are no requests or missing data?
- Is there data latency and incomplete buckets?
- Which team is responsible for responding?

A P99 monitor on a very low-request group can fluctuate wildly. A service-wide P95 monitor can miss a small heavily affected group. Choose based on impact and service design.

Do not fill zero into missing latency data and treat it as very fast requests. Having no observations differs from 0 latency.

## 14. Cost and Cardinality Still Need Control

Distributions can support percentile questions across many sources, yet usage depends on tags, statistical configuration, and product model. Do not draw cost conclusions from a metric name alone.

Stable tags like `env`, `service`, normalized route, and version when needed are usually easier to manage than per-user or per-request IDs.

Removing group-by in a query does not automatically remove dimensions already collected. To reduce combinations, review the source and active data management configuration.

When migrating from a P95 gauge or histogram to a distribution, evaluate dependent dashboards, monitors, and historical data. Distribution support for new data does not restore lost observations to old history.

## 15. Verification Workflow with a Small Number Set

Pick a dedicated lab metric and a known dataset. For example, two groups with counts and durations like the 980 fast requests and 20 slow requests table above.

You do not need high load to understand the math; first calculate on paper or in a small table. If testing on a live system, use an authorized scope, appropriate volume, and a finite tag set.

Check in order:

1. Does the source emit observations with the right unit and outcome set?
2. Is the metric recognized as a distribution?
3. Are percentile capabilities configured?
4. Do total and grouped queries use the same time range?
5. Is a whole-window value computed from the distribution or from percentile points?
6. Does observation count match the test and coverage?

Record limits due to windows, approximation, sampling, or missing data rather than demanding every number match a model with different conditions exactly.

## 16. Percentile Query Documentation Template

```text
Experience question:
Metric / distribution type / unit:
One observation represents:
Covered set of successes, errors, timeouts:

Organization / site / env / service:
Time range and timezone:
Filter and grouping tags:
Target percentile:
Time aggregation / rollup scope:
Observation count and reporting sources:

Sampling or selection:
Latency and freshness:
Whole-window calculation capability confirmed:
Traces or logs used for follow-up investigation:
Remaining limitations:
```

The template helps others evaluate the numbers properly. A P95 screenshot without sample count, scope, and unit is usually not enough to compare two deployments.

## 17. Thought Practice Exercises

Two regions have complete data in the same window:

```text
Region A: 900 requests, 20 ms each.
Region B: 100 requests, 800 ms each.
```

Answer using nearest rank for the hand-calculated set:

1. What is the P95 of each region?
2. What is the P95 of all 1,000 requests?
3. What is the average of the two P95s, and why does it not answer question 2?
4. Is the weighted average of the two P95s guaranteed to be the overall percentile?
5. If Region B stops sending data, how might the observed P95 change?
6. If a widget takes the avg of per-minute P95s, what must you check before calling it the P95 of the entire hour?
7. What data must be added to investigate why Region B is slow?

Your work is complete when you merge observations to compute rank, keep scope accurate, and do not use quantile averages as a merge operation.

## 18. Self-Check

1. Does a percentile describe data position or conclusion confidence?
2. How does a P95 gauge differ from a distribution in retaining information?
3. Why is a weighted average of P95s still not the overall P95?
4. How can a good P95 miss a small affected group?
5. How does a per-bucket percentile differ from a whole-window percentile?
6. How can low sample count, sampling, and missing sources affect interpretation?
7. Why may unfinished requests not yet appear in a duration metric?
8. What conditions must be kept constant when comparing two versions?
9. What evidence is needed before using a percentile to conclude a root cause?

Answer using concrete observation sets, units, tags, and windows. Percentiles are most useful when the distribution's scope is clear and all subsequent aggregations preserve the experience question to protect.