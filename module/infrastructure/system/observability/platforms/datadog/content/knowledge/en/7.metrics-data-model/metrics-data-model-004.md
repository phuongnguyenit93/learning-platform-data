# Agent-side histograms and system-wide aggregated distributions

Request latency is not fully described by a single average value. Users can experience a group of very slow requests even while the majority of requests remain fast. Distribution data helps observe this situation, but you need to know where aggregation happens and what information is retained afterward.

In Datadog, histograms via DogStatsD are aggregated by the Agent at collection time into summary statistics. Distributions use a mergeable distribution representation to support platform-side aggregation across multiple sources. This difference determines how you read service-wide, region-wide, or system-wide percentiles.

Key point to remember from the start: **averaging local p95s does not produce a system-wide p95**. To get the percentile of a combined set of observations, you need distribution data and an appropriate merging mechanism.

## 1. What questions do distributions answer?

Suppose you have latencies:

```text
100 ms, 100 ms, 100 ms, 100 ms, 1000 ms
```

The average is 280 ms, yet no request in the set had a latency of 280 ms. Four fast requests and one slow request create a very different experience from five requests each taking 280 ms.

Statistics help examine different aspects:

| Statistic | Question |
| --- | --- |
| Count | How many observations are there? |
| Sum | What is the sum of observed values? |
| Average | What is the average per observation? |
| Min/Max | What are the smallest/largest observed bounds? |
| Percentile | What value does a given share of observations fall below per the calculation rule? |

Percentiles such as p95 or p99 help inspect the tail of the distribution. They still need to be read alongside sample count, scope, and time. With only a few requests, a high percentile can fluctuate heavily and is not sufficient to describe a sustained trend.

## 2. Histogram via DogStatsD: aggregated at the Agent

### 2.1. How the flow works

```mermaid
flowchart LR
    O[Observations at source] --> H[DogStatsD histogram]
    H --> A[Agent groups by context and processing interval]
    A --> S[Local stats: avg, count, max, configured percentiles]
    S --> D[Datadog stores and queries the statistical metrics]
```

The application sends each value to the Agent with the histogram type. The Agent groups observations for the corresponding context within the processing interval and computes the configured statistics.

Example message:

```text
learning.request.duration.hist:120|h|#env:lab,service:learning-checkout-api
```

`120` is the latency in the unit agreed upon in the contract—here, milliseconds. `h` selects histogram. The metric name does not prove the unit on its own; the application and queries must use the same convention.

### 2.2. Which statistical metrics can appear

Depending on the Agent's histogram configuration, outputs commonly have suffixes such as:

```text
learning.request.duration.hist.avg
learning.request.duration.hist.count
learning.request.duration.hist.max
learning.request.duration.hist.median
learning.request.duration.hist.95percentile
```

Do not assume every suffix is enabled on every Agent. Check the effective configuration and actual data.

An illustrative snippet of Agent-scope configuration:

```yaml
histogram_aggregates:
  - max
  - median
  - avg
  - count

histogram_percentiles:
  - "0.95"
```

These options belong to the histogram mechanism supported by the Agent and can affect multiple histograms on the Agent, not just the example metric. Check the scope before changing them.

### 2.3. Count must be read with the right representation

Histogram count describes the number of observations during aggregation, yet the `.count` metric from a DogStatsD histogram pipeline may be normalized as a rate in Datadog. Do not read a small number on a graph as total requests if you are viewing a rate.

When interval volume is needed, use a count/rate representation appropriate for the actual data type. Keep the same window and scope when comparing count with other statistics.

### 2.4. Information that gets condensed

Once only avg, max, and certain local percentiles remain, you cannot fully reconstruct every input value. Different sets of observations can share several identical statistics.

This does not make histograms useless. They work well when you need local statistics for a known source or context. The limitation appears when you want to compute a new statistic on a combined set across sources and only the condensed outputs remain.

## 3. Distribution: preserving a mergeable distribution representation

### 3.1. How the flow works

```mermaid
flowchart LR
    A[Observations from source A] --> SA[Distribution representation]
    B[Observations from source B] --> SB[Distribution representation]
    SA --> D[Datadog merges across query scope]
    SB --> D
    D --> P[Statistics of the combined set, including supported percentiles]
```

Distribution uses a mergeable distribution representation instead of sending only a precomputed p95 from each Agent. In Datadog, this mechanism is based on a sketch such as DDSketch to represent distributions compactly and support corresponding aggregations.

This is not a promise to retain every individual request intact like a log line. Percentiles come from an aggregated structure and carry the approximation characteristics of the mechanism used.

Example message:

```text
learning.request.duration.dist:120|d|#env:lab,service:learning-checkout-api
```

`d` selects distribution. The histogram and distribution metrics in this lesson use different names to avoid emitting incompatible types under the same name.

### 3.2. Questions distributions help answer

You may need to ask questions such as:

- What is the p95 of all checkout requests in production?
- Does the p99 of one region differ from the other regions?
- Do two version groups have different latency distributions?
- What are the average and observation count for the same scope?

Those aggregations and percentile capabilities need to be enabled/configured per metric and supported features. Do not assume every new distribution already exposes every desired percentile in queries.

### 3.3. Tags determine the merged set

A query that does not group by host can ask for the merged distribution across matching sources. A query grouping by region creates separate sets per region.

Merging is only meaningful when observations share the same contract: same quantity, unit, start/end landmarks, and operation meaning. Distribution cannot fix a case where one source sends seconds and another sends milliseconds.

Which tags are retained and usable for analysis also depends on data configuration. Verify that the dimensions needed for querying are available under how the metric is managed.

## 4. Two-source example: why averaging p95 fails?

Suppose within the same interval there are two sources:

| Source | Request count | Latency per request | Local p95 |
| --- | --- | --- | --- |
| A | 1,000 | Every request 100 ms | 100 ms |
| B | 50 | Every request 1,000 ms | 1,000 ms |

In total there are 1,050 requests, consisting of 1,000 fast requests and 50 slow requests.

### 4.1. Unweighted average

```text
(100 + 1000) / 2 = 550 ms
```

550 ms is the average of two local p95 results. It is not the p95 of the 1,050 requests.

### 4.2. Taking the maximum

```text
max(100, 1000) = 1000 ms
```

This is the largest local p95 between the two sources. It can help spot a degraded group, yet it is not the definition of system-wide p95.

### 4.3. Weighted average of p95s

```text
(1000 × 100 + 50 × 1000) / 1050 ≈ 142.86 ms
```

The result is still not the system-wide p95. Weighting percentiles does not recover the underlying distribution.

In this special example, the local values are uniform, so that number happens to equal the overall average request latency. Average and percentile remain two different statistics.

### 4.4. Percentile of the combined set

Using the nearest-rank convention to illustrate over the entire sorted set:

```text
p95 position = ceil(0.95 × 1050) = 998
p99 position = ceil(0.99 × 1050) = 1040
```

The first 1,000 positions have the value 100 ms. Thus the illustrative p95 is 100 ms, while p99 is 1,000 ms.

Approximation algorithms or structures may estimate boundaries slightly differently, yet the core conclusion stands: the percentile of a combined set is not computed by averaging local percentiles.

Distributions preserve mergeable distribution information to compute statistics over the selected set. Condensed local p95 metrics do not provide that same capability.

## 5. Which statistics can be combined?

| Local data | Potentially meaningful combination | Condition to remember |
| --- | --- | --- |
| Count | Sum quantities of independent sets | Same time range, no double-counting, understand count/rate |
| Sum | Sum totals | Same unit and sets do not overlap unintentionally |
| Min | Take min of mins | Covers the right observation set |
| Max | Take max of maxes | Covers the right observation set |
| Average | Weighted average by observation count | Proper count available, same window and semantics |
| Percentile/median | No simple averaging formula | Requires appropriate distribution or mergeable representation |

Even mathematically valid combinations require accurate source data. If two Agents measure the same set of requests, summing counts will double-count. If different windows are used, weights may not match.

For `.count` metrics normalized as rates, convert or use them consistently across the time range. Do not combine a raw count with a rate as if they shared the same unit.

## 6. Comparing Agent-side histogram and distribution

| Criterion | Agent-side DogStatsD histogram | Distribution |
| --- | --- | --- |
| Primary reduction location | Agent computes configured local statistics | Uses mergeable distribution representation and platform-side aggregation |
| Data users typically see | Metrics with enabled avg/count/max/percentile suffixes | Distribution metric with supported aggregations |
| Percentiles across sources | Cannot be derived by averaging local percentiles | Computable over combined set per capabilities and configuration |
| Local questions | Suitable for viewing source/context statistics | Can group by available dimensions |
| Per-request details | Not fully retained like logs/traces | Also not a full record of every request |
| Impact of tags | Creates separate statistical contexts | Creates separate contexts and analysis dimensions for the distribution |
| Percentile selection | Tied to Agent histogram configuration | Tied to distribution configuration and percentile capabilities |

The choice is not based solely on naming. You must know whether service-wide percentiles are required, what grouping is needed, where data is available, and how usage is managed in the account.

## 7. Do not confuse with Prometheus histograms

The term histogram appears in many systems, yet does not always share the same representation.

- The DogStatsD histogram in this lesson aggregates into statistics at the Agent.
- Classic Prometheus histograms typically expose buckets alongside sum/count.
- An OpenMetrics integration may convert or collect components according to supported configuration.
- Datadog distributions use a mergeable distribution mechanism to serve corresponding aggregations.

If reading data from an exporter, verify how the integration converts types and names. Do not treat the fact that a source comes from a histogram as proof that Datadog already has a system-wide distribution or merged percentiles.

Similarly, a gauge named `p95_latency` is merely a percentile value precomputed at the source if submitted as a gauge. It does not turn into a raw distribution.

## 8. Clear querying and naming

### 8.1. With local histograms

A query of the form:

```text
avg:learning.request.duration.hist.95percentile{env:lab,service:learning-checkout-api}
```

averages local percentile series matching the scope according to query handling. Do not title the result "service-wide p95" if that is not what is being computed.

You can group by source or appropriate tag to observe which source has a degraded local p95. Name the widget to state clearly which statistic is shown, such as "local p95 by source".

### 8.2. With distributions

If the corresponding percentile is enabled and queryable, for example:

```text
p95:learning.request.duration.dist{env:lab,service:learning-checkout-api}
```

With available region tags, you can group:

```text
p95:learning.request.duration.dist{env:prod,service:checkout-api} by {region}
```

Names are illustrative; use metrics that actually exist. Confirm scope, tag dimensions, and the selected window in the data.

### 8.3. Do not average per-minute p95 points to compute hourly p95

The problem does not happen only across hosts. Each minute has a different request volume and distribution. Averaging per-minute p95s does not yield the p95 of all requests across the hour.

Use distribution aggregation with an appropriate window and understand actual query/rollup behavior. A p95 line displayed over time does not automatically permit taking the average of points on the line as the percentile of the entire range.

### 8.4. Check sample count alongside percentile

A p99 from a few observations may mainly reflect a single rare case and shift sharply across intervals. Look at the corresponding count or traffic volume to understand scale.

Do not compare two versions solely by p95 when one group has a few requests and the other has thousands of requests with different workloads.

## 9. Designing a consistent observation source

Before sending histograms or distributions, determine:

| Question | Example decision |
| --- | --- |
| Where does measurement start? | On request receipt or when processing begins after queueing? |
| Where does it end? | Before sending response or at another milestone? |
| What unit? | Milliseconds, kept consistent across all sources |
| What is one observation? | Each user request or each dependency call? |
| How are retries counted? | Each attempt separately or total duration, depending on the quantity |
| Which tags are needed? | Service, environment, normalized route, region if accurate to source |
| Which samples are dropped? | Is there a pre-send selection policy or packet loss? |

Two distribution sets with different contracts should not be combined merely because both have time units. Individual dependency call duration differs from total request time including retries.

Do not assume every metric type supports the same library or protocol sample rate mechanism. When reducing observations before sending, understand the data type, representativeness, and impact on count/percentiles per supported capabilities.

## 10. Cardinality and cost

A histogram can generate multiple statistical metrics from one input name, multiplied by contexts. A distribution has one input name, yet still has aggregations, percentiles, and tag dimensions that affect recorded usage.

Do not conclude "one distribution name always counts as one metric" or "histograms are always cheaper" without inspecting actual configuration and usage reports.

Items to manage:

- Only enable the statistics/percentiles you need.
- Keep tag sets purposeful and avoid per-request identifiers.
- Normalize routes instead of using URLs containing distinct IDs.
- Check whether the same observation is duplicated across multiple pipelines.
- Monitor changes in series count or volume as you scale.
- Document the owner and reason the metric exists.

Sketches represent distributions more compactly than lists of raw observations, yet they do not make tag cardinality disappear. A new request ID on every observation remains an unmanageable design for metrics.

## 11. Hands-on exercise: comparing the two collection approaches

In a permitted lab environment, you can send the same set of observations to two differently named metrics to compare the mechanisms. This is a time-boxed test; understand that it produces data in both pipelines.

Logic described in pseudocode:

```text
for each synthetic_duration_ms:
    send histogram(
        name = learning.request.duration.hist,
        value = synthetic_duration_ms,
        tags = [env:lab, service:learning-checkout-api, source_group:a]
    )

    send distribution(
        name = learning.request.duration.dist,
        value = synthetic_duration_ms,
        tags = [env:lab, service:learning-checkout-api, source_group:a]
    )
```

This is pseudocode, not a specific library's API. Choose a DogStatsD library or submission method compatible with your environment.

### Step 1: test a small batch

Send a finite set of values, keeping units and tags consistent. Confirm the Agent receives them, suffixed histogram metrics appear, and the distribution has data.

If distribution percentiles do not appear, check percentile capability configuration rather than arbitrarily switching metric types.

### Step 2: create two groups with different traffic

Use two bounded `source_group` values, such as A with many fast observations and B with a few slow observations. Keep the test duration comparable and avoid bursting too aggressively to prevent unexpected UDP packet loss.

`source_group` is solely for this lesson and has a small value set. Do not create a new tag for every observation.

### Step 3: inspect local and combined results

- View histogram percentiles by group.
- Try computing the average of percentiles and state precisely what statistic it is.
- View distribution percentiles with the same scope, with and without grouping.
- Cross-check corresponding counts/traffic.

If flush intervals or windows do not align, note the comparison limitation clearly. An experiment splitting data across multiple intervals is not equivalent to a single static set on paper.

### Step 4: check time aggregation

Change the viewing range and observe how results are displayed. Explain why averaging p95 points does not automatically become the p95 of the entire range.

### Step 5: end the comparison

Stop the test source and document which metric will continue to be used for the real objective. Avoid maintaining two duplicate pipelines long-term when only one is needed to answer operational questions.

## 12. Common mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Averaging local p95s and naming it system-wide p95 | Misreads the request set experience | Use mergeable distributions or name the viewed statistic accurately |
| Using max p95 as service-wide p95 | Confuses the worst group with the overall percentile | Separate the two questions and two widgets |
| Forgetting histogram count or rate | Misunderstands observation count | Check type and interval representation |
| Sending seconds and milliseconds under the same name | Distribution loses unit consistency | Standardize the source contract |
| Mixing request duration with individual retry attempts | Blends two quantities | Separate names and measurement points |
| Assuming "histogram" means distribution by default | Wrong expectations about mergeability | Check source type, integration, and target data |
| Switching metric to gauge when percentile is missing | Loses distribution semantics | Check configuration, name, and percentile capabilities |
| Using trace ID as a tag on each observation | Cardinality surges | Keep identifiers in logs/traces by design |
| Comparing two groups with vastly different sample counts while ignoring traffic | Conclusions lack context | Inspect count, request type, and stability over time |

## 13. Knowledge self-check

1. What does the Agent retain after processing a histogram per configuration?
2. Why are two p95s insufficient to calculate the p95 of the combined set?
3. When can local averages be combined properly and what information is needed?
4. What aggregation capability does distribution preserve, and why is it still not a per-request log?
5. Is it still necessary to understand time windows even when using distributions?
6. Why must count, traffic rate, and units be inspected alongside percentiles?
7. How does a DogStatsD histogram differ from a Prometheus bucket histogram?
8. Does a single distribution metric name eliminate all effects of cardinality?

Learners complete this lesson when they can select the collection approach based on the question to answer and name statistics accurately for the actual computation. Both Agent-side histograms and distributions have value, yet only distribution data with an appropriate merging mechanism supports percentiles of observations across an entire selected system scope.