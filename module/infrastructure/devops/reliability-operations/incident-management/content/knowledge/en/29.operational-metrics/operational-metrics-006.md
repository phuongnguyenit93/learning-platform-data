# Using Distributions and Percentiles Instead of Looking Only at Averages

Averages summarize a dataset, yet they frequently conceal the worst experiences endured by users or systems. A service with low average latency can still have a slice of requests taking many seconds; a queue with an acceptable average wait time can still have stuck jobs languishing for hours; average incident handling time can drop while severe outages still drag on. In service operations, you must examine distributions, percentiles, and observation counts to understand variability, tails, and impacted groups.

This lesson belongs to the **Operational Metrics** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It teaches how to use distributions and percentiles rather than averages alone when measuring operations and incident response. Topics include mean, median, p50/p90/p95/p99; histograms and buckets; tail latency; sample size and reliability; grouping by service/route/region/tenant; quantile aggregation mistakes; SLIs/SLOs and alerting; distributions of queue/job/incident-response durations; instrumentation, PromQL/SQL, dashboards, testing, and interpreting metrics during incidents.

> **Principle:** One average figure cannot describe every experience. Inspect distributions, percentiles, sample counts, time windows, and meaningful cohorts. Compute quantiles over appropriate observation sets or properly aggregated histograms; never average precomputed quantiles. Always state units, denominators, data sources, and measurement limits.

Figures, thresholds, and queries in this lesson are training examples. They do not replace your organization's SLIs/SLOs, metric definitions, alert policies, telemetry architecture, or incident processes. Select percentiles and windows suited to actual workload behavior, traffic volume, and service objectives.

## 1. Why Looking Only at Averages Is Not Enough

The mean is the sum of all values divided by the observation count. It helps summarize overall consumption or aggregate trends, yet is sensitive to extreme values and reveals nothing about how observations are distributed.

For example, an API handles 100 requests in a window:

- 92 requests finish in 100 ms;
- 5 requests finish in 200 ms;
- 3 requests finish in 5,000 ms.

Mean latency is 252 ms. If a dashboard only displays the mean, viewers may assume the API runs around 252 ms. Yet 92% of requests actually take 100 ms while 3% take 5 seconds—a group of users is having a terrible experience that the mean fails to highlight.

Mean remains valuable for capacity planning, total workload, or average cost. It should not be the sole indicator for latency, queue wait, job duration, or incident response.

## 2. What Is a Distribution?

A distribution describes how frequently or with what probability values occur. Instead of asking only "What is the average latency?", ask:

- How many requests fall into each latency range?
- Where do most requests cluster?
- How far does the distribution tail stretch?
- Are there distinct groups or modes?
- How does the distribution shift over time or across regions?

Common shapes:

| Shape | Characteristics | Operational Example |
|---|---|---|
| **Nearly symmetric** | Values cluster around the center, balanced on both sides | Processing time for a uniform task |
| **Right-skewed** | Many small values, a few very large values | API latency, queue wait |
| **Bimodal / multimodal** | Multiple distinct behavioral clusters | Cache hits vs. cache misses |
| **Heavy/long tail** | A small set of extremely slow/long observations | Slow queries, retries, stuck jobs |
| **Bimodal by cohort** | Two groups with different performance | One healthy region, one degraded region |

Distributions reveal underlying data structure that a single central number hides.

## 3. Mean, Median, and Percentiles

| Metric | Meaning | When Useful |
|---|---|---|
| **Mean** | Arithmetic average | Summarizing total consumption or overall trend |
| **Median / p50** | 50% of observations are at or below this value per quantile definition | Describing typical experience, insensitive to outliers |
| **p90** | Threshold below which ~90% of observations lie | Tracking the slower segment relative to the majority |
| **p95** | Threshold below which ~95% of observations lie | Common tail tracking for latency SLIs |
| **p99** | Threshold below which ~99% of observations lie | Tracking heavier tails; requires sufficient volume |
| **Min / Max** | Smallest/largest values in the sample | Checking extremes, though sensitive to one outlier |

Median is not mean. p95 does not mean 95% of requests share the same latency; it is a percentile threshold over a set of observations in a defined window and cohort.

There is no universally "best" percentile for every metric. Pick percentiles based on user journeys, SLOs, traffic volume, cost, and actionability.

## 4. Percentile Calculation Example from Observations

Suppose 100 requests are sorted in ascending order of latency:

| Position in Sorted Sample | Request Count | Latency |
|---|---:|---:|
| 1–92 | 92 | 100 ms |
| 93–97 | 5 | 200 ms |
| 98–100 | 3 | 5,000 ms |

Using the nearest-rank convention in this example:

- p50 is the 50th observation: 100 ms;
- p90 is the 90th observation: 100 ms;
- p95 is the 95th observation: 200 ms;
- p99 is the 99th observation: 5,000 ms;
- Mean is 252 ms.

The mean reads 252 ms, while p50 is 100 ms and p99 is 5,000 ms. Viewing p50 alongside p99 shows that most requests are fast while the tail is severely slow.

Different systems use different quantile interpolation methods, so p95 from identical data can vary slightly across tools. When comparing, know the quantile definition and estimator used.

## 5. Histograms Reveal Frequency by Interval

Histograms partition the value range into buckets and count observations per bucket. Example latency buckets:

| Bucket | Request Count |
|---|---:|
| 0–100 ms | 92 |
| 100–250 ms | 5 |
| 250–1,000 ms | 0 |
| 1,000–5,000 ms | 0 |
| 5,000 ms and above | 3 |

The histogram clearly shows most requests in the first bucket plus a cluster out in the very slow tail.

### 5.1. Choosing Bucket Boundaries

Buckets should:

- Cover critical latency ranges and observable tails;
- Provide fine resolution near SLO thresholds;
- Avoid being overly sparse where analysis matters;
- Avoid creating excessive time series and cardinality explosion;
- Maintain identical schemas if histograms must merge across instances/regions.

Buckets that are too wide around an SLO threshold reduce quantile accuracy. A highest finite upper bound that is too low dumps the tail into the infinity bucket, making it hard to quantify.

### 5.2. Cumulative vs. Non-Cumulative Histograms

Some systems store per-bucket counts; others store cumulative counts, where a bucket with upper bound X includes all observations ≤ X. Understand the metric's semantics before computing quantiles or summing counts.

## 6. Interpreting Percentiles Accurately

A percentile is a value at or below which a specified percentage of observations falls, according to the tool's quantile convention.

If p95 latency is 800 ms in a 5-minute window for the checkout route in Region A, you can say: roughly 95% of requests in that measured set had latency not exceeding ~800 ms. Always include:

- Route and service;
- Region/tenant scope if applicable;
- Time window;
- Eligible request population;
- Observation count;
- Quantile method or estimator;
- Sampling/telemetry status.

Never interpret Route A's p95 as the entire service's p95 without properly aggregating the population.

## 7. Tail Latency and User Impact

Tail latency is the slow end of the distribution, commonly tracked at p95, p99, or higher depending on volume. Tails can stem from:

- Cache misses or cold starts;
- Database locks, slow queries, or connection pool exhaustion;
- Dependency timeouts/retries;
- Queue contention;
- Garbage collection or noisy neighbors;
- Network retransmissions;
- A subset of tenants with distinct workloads;
- Degraded instances/zones;
- Fan-out requests: one request waiting on multiple dependencies.

In fan-out architectures, a single slow dependency stretches the entire request. Mean latencies of individual dependencies rarely predict end-to-end tails. Measure both critical journeys and underlying spans/dependencies.

## 8. Segment Before Concluding

An aggregate percentile can hide an impacted subgroup. Slice along relevant dimensions:

| Dimension | Question |
|---|---|
| Service/component | Which component shows an elevated tail? |
| Route/API | Which endpoint is slow? |
| Region/zone | Is one zone/region degrading independently? |
| Tenant/cohort | Does a specific workload or customer group suffer disproportionately? |
| Outcome | Did requests succeed, fail, time out, or get canceled? |
| Cache state | Do hits and misses follow different distributions? |
| Dependency | Which database/provider drives the tail? |
| Deployment version | Does the new version differ from baseline? |
| Workload class | Are interactive and background requests mixed together? |

Never attach unbounded labels like user ID, email, or request ID. Use bounded, privacy-safe dimensions.

## 9. Common Mistakes When Aggregating Percentiles

### 9.1. Never Average Instance p95s

Suppose Instance A has p95 = 100 ms over 10,000 requests, and Instance B has p95 = 2,000 ms over 100 requests. Averaging both p95s yields 1,050 ms—which is not the system-wide p95.

To compute a global quantile, sum observations or compatible histogram bucket counts across the target population first, then compute the quantile.

### 9.2. Never Average Per-Minute p99s for an Hourly p99

Percentiles are not additive or linearly averageable. The mean of twelve 5-minute p99 values does not equal the hourly p99. For an hourly quantile, aggregate histograms/counts across the full hour or query raw observations.

### 9.3. Never Mix Different Populations

Do not merge request latency histograms with background job durations, or mix interactive routes with batch endpoints when SLI semantics differ. Verify units, bucket boundaries, labels, and eligibility before merging.

### 9.4. Precomputed Summary Quantiles Often Cannot Merge

Some instrumentation exports precomputed p50/p95/p99 per instance. Those summary quantiles usually lack the information needed to calculate accurate cluster-wide quantiles. Histogram bucket counts or raw observations are far better suited for aggregation.

## 10. Sample Size and Percentile Stability

High percentiles need sufficient observations. With 100 requests, p99 is driven by just the top 1–2 requests, making it volatile. With 10 requests, p99 cannot reliably characterize the tail.

When reporting percentiles, include sample count and warn on low volume. Consider longer windows, combining compatible samples, or displaying "insufficient samples" per policy. Never treat low p99 on a handful of requests as proof of a healthy service.

### 10.1. Confidence and Uncertainty

Sample percentiles are estimates. Uncertainty depends on sample size, sampling method, workload variance, and quantile estimator. For rigorous comparisons, use confidence intervals or bootstrapping rather than treating a bare point number as absolute truth.

### 10.2. Zero Traffic Does Not Mean Zero Latency

With zero requests in a window, percentiles do not exist. Dashboards should show "no data" / "insufficient samples" alongside synthetic checks or traffic signals to confirm service health.

## 11. Time Windows and Resolution

Short windows react quickly but have small sample sizes and high variance. Long windows are smoother yet delay incident detection or wash out brief spikes.

| Window | Strengths | Limitations |
|---|---|---|
| 1 minute | Sensitive to rapid shifts | Low volume, noisy |
| 5 minutes | Useful for real-time triage | Can blur brief spikes |
| 15–30 minutes | Short-term trends | Slower detection |
| 1 hour | Hourly load comparisons | Masks short fluctuations |
| 1 day/week | Baselines and seasonality | Unsuitable for urgent alerting |

Combine windows when needed: a short window to detect, a longer window to confirm trends. Document timezone and window alignment.

## 12. Percentiles in SLIs and SLOs

Latency SLIs can be stated via percentiles (e.g., p95 below threshold over a window) or as a good-event ratio: requests meeting the latency threshold divided by total eligible requests.

Example:

- Total eligible requests: 100,000;
- Requests completing within 500 ms: 99,200;
- Good-event ratio: 99.2%.

Good-event ratios aggregate cleanly from threshold buckets and map directly to error budgets. Percentiles remain essential for inspecting tails and diagnosing bottlenecks. SLOs must explicitly define population, thresholds, exclusions, windows, and timeout/error handling.

### 12.1. Never Set SLOs Only on p50

p50 reflects median experience and leaves the tail unprotected. Monitor multiple percentiles or a latency threshold ratio for critical journeys.

### 12.2. Per-Journey SLOs

Login, search, checkout, and report generation behave differently. Avoid sharing one generic latency threshold when user expectations and workloads diverge. Define SLIs per journey and service contract.

## 13. Percentile-Based Alerting

Alerts can combine:

- p95/p99 breaching a threshold;
- fraction of requests exceeding a latency threshold;
- error/timeout ratio;
- traffic and sample count;
- saturation/queue age;
- business-journey synthetic checks;
- SLO burn rate or error budget consumption.

An elevated p99 during low volume may be noise; p95 climbing alongside error rate, queue age, and synthetic failures is a much stronger signal.

### 13.1. Alerts Must Be Actionable

Include metric, percentile, value, threshold, scope, time window, sample count, baseline, and runbook link. Avoid bare "latency high" pages lacking route/region context or clear next steps.

### 13.2. Avoid Percentile Flapping

Apply `for`/pending clauses, hysteresis, or multi-window confirmation per policy—without delaying critical-journey pages too long. Tune for risk and SLOs rather than merely minimizing alert counts.

## 14. Distributions of Queue, Job, and Batch Durations

Percentiles are not just for HTTP latency.

| Metric | What Percentiles Answer |
|---|---|
| Queue wait time | How quickly do 95% of jobs begin processing? |
| Queue age | How old is the oldest backlogged item right now? |
| Job duration | How long do the slowest jobs take? |
| Database query duration | Which tail queries hold connections/locks? |
| Deployment duration | How bad are unusually long rollouts? |
| Incident acknowledge time | Are acknowledgement tails breaching policy? |
| Mitigation time | Which incidents take longest to mitigate? |
| Recovery duration | How does the recovery tail look by severity/service? |

For queues, wait-time percentiles of *completed* jobs miss stuck items still sitting in the queue. Always pair them with oldest pending item age and backlog count.

## 15. Distributions of Incident Handling Times

Acknowledge, mitigation, recovery, and resolution times are typically right-skewed. A few multi-day incidents dramatically pull up the mean.

In monthly/quarterly reports:

- Use median and p75/p90 to show typical vs. tail behavior;
- Include incident counts;
- Group by severity, service, incident type, and shift;
- Use consistent start/end timestamps;
- Separate active work duration from elapsed calendar time;
- Report open/censored incidents rather than omitting them;
- Avoid judging team performance solely from raw percentiles.

Incident sample sizes are often small with varying complexity. Percentiles summarize shape, not root causes, workload mix, or qualitative context.

## 16. Instrumentation: Collecting Histograms Properly

### 16.1. Measure Where User Experience Happens

Measure latency at ingress/client journeys or end-to-end spans matching the SLI. Server-side handler duration omits network/client waits; downstream spans miss the full request. Document which layer is measured.

### 16.2. Use Histograms for Aggregation

Histogram bucket counts sum cleanly across instances when metric semantics and bucket schemas match. Sum bucket counts while keeping target breakdown labels, then compute quantiles.

Never sum or average per-instance summary quantiles for cluster quantiles. Choose instrumentation supporting global aggregation.

### 16.3. Keep Metric Names and Units Consistent

For instance, use seconds consistently rather than mixing milliseconds and seconds. Manage metric names, labels, and bucket boundaries as a contract. Coordinate dashboard/alert compatibility whenever changing bucket schemas.

### 16.4. Bound Cardinality

Never attach raw user IDs, request IDs, transaction IDs, or dynamic URL paths as labels. Use route templates, service, region, status class, and bounded cohorts.

## 17. PromQL Histogram Examples

For classic histograms with bucket metrics:

```promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Example p99 by service and region:

```promql
histogram_quantile(
  0.99,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Fraction of requests exceeding 500 ms using a matching bucket boundary:

```promql
1 -
(
  sum(rate(http_request_duration_seconds_bucket{le="0.5"}[5m]))
  /
  sum(rate(http_request_duration_seconds_count[5m]))
)
```

These queries assume metric names, labels, and bucket boundaries exist as shown. Verify semantics, units, scrape intervals, and cardinality in your actual system. With classic Prometheus histograms, always preserve the `le` label when summing buckets; dropping `le` makes quantile calculation impossible.

## 18. SQL Percentile Examples

In databases supporting ordered-set aggregates:

```sql
SELECT
  service,
  route,
  COUNT(*) AS sample_count,
  AVG(latency_ms) AS mean_latency_ms,
  percentile_cont(0.50) WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
  percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
  percentile_cont(0.99) WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM request_observations
WHERE observed_at >= :window_start
  AND observed_at < :window_end
GROUP BY service, route;
```

Function names and syntax vary across databases. Clarify request eligibility, timeout/error inclusion, sampling, and timezones before comparing outputs.

## 19. Distribution Dashboards

A useful dashboard includes:

- Mean, median, p90, p95, and p99 with units;
- Histograms/heatmaps over time;
- Sample counts and traffic rates;
- Error/timeout ratios;
- SLO thresholds and good-event ratios;
- Breakdowns by route/region/tenant cohort;
- Deployment/change annotations;
- Dependency latencies;
- Queue age/backlog where relevant;
- Last telemetry timestamp and missing-data indicators.

### 19.1. Heatmaps

Heatmaps plot observation density across time and latency buckets, exposing widening tails or newly emerging slow modes. Use clear color scales and axes; never rely on color alone—include legends and units.

### 19.2. Avoid Panel Overload

Start from user journeys and decision-making metrics. Support drill-down from service → route → region → dependency. Dashboards should answer triage questions rather than merely displaying walls of numbers.

## 20. Comparing Baselines and Spotting Distribution Shifts

Compare current observations to baselines with matching workload, time of day, and region when possible. Key signals:

- p50 flat while p99 climbs: tail degradation;
- p50 and p95 climb together: broad slowdown across most of the population;
- p95 spikes in one region: regional issue;
- Histogram grows a new mode: new workload/cohort or altered cache behavior;
- Error ratio rises while success-only latency drops: likely survivorship bias;
- Queue age climbs while job duration is flat: drop in consumer throughput or spike in arrival rate.

Never compare two windows with sharply different volumes or workload mixes without annotation.

## 21. Measurement Errors and Data Biases

### 21.1. Non-Representative Sampling

Trace sampling can skew toward or omit slow/failing requests. Percentiles computed solely from sampled traces may misrepresent real traffic. Use unsampled metrics/histograms for SLIs when appropriate, and document the sampling strategy.

### 21.2. Survivorship Bias

Measuring latency only on successful requests omits timed-out or failing requests from the latency distribution. Report outcomes separately and ensure the SLI denominator includes the full target population.

### 21.3. Coordinated Omission

A load generator that waits for each request to finish before sending the next slows down when the service stalls, under-recording slow observations. Use proper workload models and load generators that account for/correct coordinated omission.

### 21.4. Clocks and Timestamps

Skewed client/server clocks corrupt durations and ordering. Measure intra-process durations with monotonic clocks; use synchronized clocks with explicit timezones for event timelines.

### 21.5. Missing Data

Collector outages or scrape gaps can yield empty histograms or falsely low counts. Display telemetry health and no-data states; never treat missing samples as zero latency.

## 22. Using Distributions in Incident Triage

Suggested triage sequence:

1. Confirm metric definition, unit, time window, and sample count;
2. Inspect mean and p50 for the central tendency;
3. Inspect p95/p99 and histograms to characterize the tail;
4. Break down by route, region, tenant cohort, and outcome;
5. Compare before/after deployments or dependency changes;
6. Check error/timeout ratios and saturation;
7. Correlate sample traces/logs from slow buckets;
8. Identify affected cohorts and business journeys;
9. Record facts, unknowns, owners, and next checkpoint;
10. Track post-mitigation distributions to verify effectiveness.

Never jump to a root-cause conclusion from one percentile spike alone. Percentiles are quantitative signals to combine with traces, logs, change history, and domain evidence.

## 23. Incident Metric Update Template

```markdown
# Operational Metric Update

- Incident:
- Service / route / region:
- Window and timezone:
- Metric / unit:
- Sample count:
- Data source / last sample:

## Distribution
- Mean:
- p50:
- p90:
- p95:
- p99:
- Histogram / tail observation:

## Comparison
- Baseline window:
- Current window:
- Traffic/workload differences:
- Deployment/dependency changes:

## Impact
- Affected cohort/journey:
- Error/timeout ratio:
- Confirmed vs estimated scope:

## Decision support
- What changed:
- What remains unknown:
- Owner:
- Next checkpoint:
```

This template helps readers separate central tendency, tail, sample size, and impact scope.

## 24. Testing Metrics and Dashboards

Before relying on a metric for alerts or SLOs:

- Verify units and metric semantics;
- Reconcile histogram counts against total request counts;
- Validate bucket boundaries and quantile calculations;
- Test aggregation across instances/regions;
- Verify low-volume and zero-traffic behavior;
- Test timeouts, errors, and canceled requests;
- Test telemetry gaps and stale data;
- Compare sampled traces against unsampled request metrics;
- Verify label cardinality and stability;
- Validate dashboards/alerts in a controlled test.

When modifying bucket schemas or instrumentation, version the metric contract and coordinate consumer/dashboard/alert updates.

## 25. Measurement Quality Metrics

| Metric | Meaning | Usage |
|---|---|---|
| **Histogram coverage** | Share of services/journeys with proper histograms | Prioritize by criticality |
| **Sample completeness** | Match between request count and histogram count | Catch telemetry loss |
| **Tail visibility** | Sufficient visibility around p95/p99 | Check sample size and buckets |
| **Aggregation correctness** | Quantiles computed from proper populations/histograms | Enforce via query reviews |
| **Low-volume handling** | Dashboards label insufficient samples accurately | Prevent false greens |
| **Telemetry freshness** | Lag of newest sample | Catch collector/scrape outages |
| **SLO good-event ratio** | Share of requests meeting latency threshold | Per journey and window |
| **Breakdown coverage** | Required route/region/cohort slicing exists | Control cardinality |
| **Alert actionability** | Alerts include scope, sample count, and runbook | Measure via incident reviews |
| **Metric contract drift** | Uncoordinated unit/label/bucket changes | Enforce versioning |

Never bloat dashboards by adding percentiles to every single metric. Select distributions that drive concrete operational decisions.

## 26. Eight Practice Scenarios

### Scenario A — Mean Flat, p99 Spikes

**Observation:** Mean API latency barely moves; p99 jumps from 700 ms to 4 seconds.

**Action:** Inspect histograms, sample count, route/region breakdowns, timeouts, and dependency traces. Pinpoint the affected cohort before concluding.

### Scenario B — Averaging p95 Across Two Regions

**Observation:** Region A p95 is 100 ms, Region B p95 is 2 seconds; the dashboard displays 1.05 seconds by averaging them.

**Action:** Remove the invalid aggregation; sum compatible histogram bucket counts first, then compute global quantiles while preserving regional breakdowns.

### Scenario C — p99 Jumps During Low Traffic

**Observation:** Only 12 requests arrived in the window; one slow request spikes p99.

**Action:** Show sample count/insufficient samples, widen the window, or use synthetic checks; do not page solely on an unstable small-sample percentile.

### Scenario D — Histogram Hides the Tail

**Observation:** p99 always lands in the top bucket because the highest upper bound is too low.

**Action:** Redesign bucket boundaries to span the tail and SLO thresholds; review cardinality cost and version the metric.

### Scenario E — Success-Only Latency Looks Faster During an Outage

**Observation:** Slow requests time out and drop out of the latency histogram; success p95 drops while error rate surges.

**Action:** Report outcomes/timeouts separately, fix the denominator, and never use success-only percentiles to declare recovery.

### Scenario F — Low Mean Queue Wait Despite Stuck Jobs

**Observation:** Mean wait is 2 minutes, yet a batch of jobs has waited 4 hours.

**Action:** Check p95/p99, oldest queue age, backlog by job class, and consumer partitions; assign an owner to the stuck jobs.

### Scenario G — Averaging Per-Instance p95s

**Observation:** Dashboard averages p95 across 20 pods.

**Action:** Switch to histogram aggregation with shared bucket schemas before computing quantiles; inspect instance/route labels.

### Scenario H — Good p99 While User Journey Remains Slow

**Observation:** Handler p99 is low, yet end-to-end checkout lags due to frontend/dependency fan-out.

**Action:** Measure end-to-end journeys and individual spans; locate client/network/dependency latency instead of looking solely at handlers.

## 27. Drills and Postmortems

### 27.1. Six Tabletop Exercises

**Exercise A — Mean Hides the Tail.** The team analyzes a dataset with flat mean and rising p99, identifying cohorts and needed evidence.

**Exercise B — Broken Aggregation.** The team inherits per-instance p95/p99s and fixes aggregation using histogram buckets.

**Exercise C — Low Sample Count.** The team decides how to display percentiles, windows, and alerts under low traffic.

**Exercise D — Queue Tail.** The team separates job duration, queue wait, and oldest age to locate stuck work.

**Exercise E — SLOs and Alerts.** The team defines good-event ratio, latency threshold, minimum sample rules, and multi-window alerts.

**Exercise F — Metric Outage.** The team detects stale/missing telemetry and verifies service health from independent sources.

### 27.2. Postmortem Questions

- Did the metric measure the right layer and user journey?
- Did a mean mask tail or cohort degradation?
- Did percentiles include sample counts and time windows?
- Were quantile methods and bucket schemas documented?
- Were per-instance or per-window percentiles averaged?
- Were errors/timeouts/canceled requests excluded from the denominator?
- Were breakdowns by route, region, and tenant/workload class appropriate?
- Did dashboards show no-data states and telemetry freshness?
- Did alerts include scope and actionable runbooks?
- Did queue metrics show oldest age alongside mean wait?
- Did incident durations include severity breakdowns and sample counts?
- Were coordinated omission or sampling biases tested?
- Did metric contracts have owners and versions?

Improvement actions need owners, deadlines, and acceptance criteria: histogram instrumentation, bucket design, query fixes, dashboard breakdowns, SLO definitions, alert thresholds, telemetry health, load test methods, and metric contract governance. Focus on improving measurement and interpretation rather than blaming individuals.

## 28. Checklist for Using Distributions and Percentiles

- [ ] Metrics have clear definitions, units, scope, and owners.
- [ ] Mean is reviewed alongside median and appropriate percentiles.
- [ ] Histograms/buckets resolve the SLO zone and tail.
- [ ] Sample counts and time windows are always displayed.
- [ ] Low-volume/no-traffic states are labeled insufficient/no data.
- [ ] Percentile estimators and histogram semantics are understood.
- [ ] Percentiles are never averaged across instances or time windows.
- [ ] Histograms are only merged when semantics and bucket boundaries match.
- [ ] Broken down by route, region, tenant cohort, and outcome as needed.
- [ ] Requests, sessions, transactions, and jobs are kept distinct.
- [ ] Timeouts/errors/canceled requests are handled properly in SLIs.
- [ ] Telemetry freshness, sampling, and missing data are monitored.
- [ ] Queues track oldest age/backlog, not just mean wait.
- [ ] Incident durations show medians/tails and sample counts.
- [ ] SLOs define explicit populations, thresholds, exclusions, and windows.
- [ ] Alerts combine percentiles with volume, errors, and saturation properly.
- [ ] Dashboards provide histograms/heatmaps and controlled drill-down.
- [ ] Queries are validated with sample datasets and aggregation tests.
- [ ] Metric contracts are versioned and reviewed on change.
- [ ] Findings from incidents/Game Days have owners and verification.

**Remember:** Means describe overall averages, whereas distributions and percentiles expose disparate cohort experiences and hidden tails. Examine p50/p95/p99 alongside histograms, sample counts, time windows, and relevant breakdowns. When aggregating, sum compatible histogram data before computing quantiles; never average precomputed percentiles. Combine these with error rates, saturation, business journeys, and telemetry health to make evidence-backed operational decisions.
