# Distinguishing Meaningful Improvement from Random Variation

After optimizing a service, dashboards may show lower p95 latency, reduced error rates, or shorter failover times. Yet an observed improvement is not necessarily a real improvement. Traffic may have been lighter, caches warmer, deployment zones different, sample sizes small, or measurements simply fluctuating naturally. Drawing conclusions from a few numbers without evaluating uncertainty can lead teams to ship an ineffective change, or discard a valuable improvement because evidence appeared inconclusive.

Statistics and inference help separate the signal of a change from noise in the data. In reliability testing, the goal is not merely asking "did the metric go up or down?" but also asking "how large is the shift, is there enough evidence that it is not just chance, and does it matter to users or SLOs?" A statistically significant result can still be too tiny to make a practical difference. Conversely, a high-impact improvement with too few samples may not yet meet confidence thresholds for a conclusion.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, focusing on SLIs/SLOs, long-running tests, fault injection, failover, and post-incident recovery. Within the Statistics and Inference chapter, it guides you on designing before/after or control/treatment comparisons, choosing metrics and units of analysis, quantifying effect size, confidence intervals, and p-values, handling tail latency and rare events, controlling multiple comparisons and temporal trends, and making decisions backed by both statistical evidence and practical value.

## 1. Two Distinct Questions: Is There a Signal, and Does It Matter?

When evaluating a reliability change, separate two questions:

1. **Statistical significance:** does the observed data provide sufficient evidence to reject the hypothesis that the difference is merely random variation under the chosen model?
2. **Practical significance:** is the difference large enough to improve user experience, reduce risk, save error budget, or meet operational objectives?

These two questions are related, yet neither replaces the other.

| Outcome | Statistical significance | Practical significance | Interpretation |
|---|---|---|---|
| A | Yes | Yes | Evidence of change exists and magnitude is worthwhile |
| B | Yes | No | Difference may be tiny; not necessarily worth deploying |
| C | Insufficient | Potentially yes | Estimate looks large but remains uncertain; more data or better tests needed |
| D | Insufficient | Unclear/no | Insufficient evidence of benefit |

For example, a change reducing p95 latency from 200 ms to 199 ms across millions of requests can reach statistical significance, yet 1 ms may be negligible compared to deployment cost and risk. Another change might cut recovery time from 12 minutes to 7 minutes across a handful of trials; the reduction is highly valuable, yet low trial counts leave estimates wide.

Therefore, before running tests, teams must define the minimum practically important difference (or practical threshold), alongside acceptable uncertainty.

## 2. Random Variation in Reliability Measurements

System metrics shift over time and across run conditions. Even when code stays identical, the same workload can yield varying results.

Common sources of variation:

- Shifting traffic mix: different read/write ratios, endpoints, tenants, or payloads.
- Fluctuating load levels and concurrency over time.
- Warm/cold caches, connection pool warm-up, and JIT compilation.
- CPU scheduling, GC pauses, I/O queues, noisy neighbors, and autoscaling.
- Network latency, packet loss, DNS caching, and routing.
- Database checkpoints, vacuums, compactions, replication lag, or backups.
- Differing zones, nodes, instance types, kernels, runtimes, or dependency versions.
- Low request counts or rare failure events.
- Sampling methods, scrape intervals, histogram buckets, and window cutoffs.

A before/after measurement can confuse time-of-day effects with the effect of a fix. For example, deploying a new version during off-peak hours and comparing it to an old version during peak hours produces an unfair comparison.

### 2.1. Noise vs. Bias

**Noise** is undirected variation around the true value or process being measured. **Bias** is systematic error skewing measurements toward a particular outcome.

Example of noise: p95 shifts by a few milliseconds across windows due to scheduling. Example of bias: the new version is measured only on nodes with faster CPUs, or only successful requests are captured while timeouts drop from the sample.

Increasing sample size reduces uncertainty from noise when observations meet sampling assumptions. Increasing sample size does not fix bias automatically. Proper controls, randomization, stratification, and instrumentation must be designed before running.

### 2.2. Separating System Variation from Measurement Variation

Metrics can fluctuate because the system genuinely changed, or because measurement tools sampled/aggregated differently. For example, p95 computed from scraped histograms can differ from p95 computed from raw request latencies; overly coarse scrape intervals can miss brief bursts.

Explicitly record:

- Whether metrics are measured at the client, gateway, service, or backend.
- Which requests belong in the denominator.
- How timeouts, retries, cancellations, and dropped requests are handled.
- Histogram buckets, sampling rates, and aggregation windows.
- Clocks, timestamps, and synchronization across sources.
- Dashboard/query versions and SLI definitions.

If metric definitions change between two builds, differences may come from measurement changes rather than system behavior.

## 3. Defining Questions and Hypotheses Before Viewing Results

A solid experiment starts with a concrete question. Avoid opening a dashboard, finding whichever metric improved, and citing that metric as proof.

Example question:

"Does limiting reconnect concurrency reduce p99 request latency after a database restart without increasing RTO or operation failure rates?"

You can define:

- **Primary metric:** p99 user-facing request latency during the recovery window.
- **Guardrail metrics:** request success rate, RTO, database connection count, and operation correctness.
- **Treatment:** reconnect configuration with concurrency limit and jitter.
- **Control:** pre-defined baseline configuration.
- **Unit of analysis:** one independent restart or experimental cluster, depending on design.
- **Minimum practical improvement:** e.g., at least a 10% p99 reduction without degrading guardrails.
- **Duration/sample size:** determined from baseline variance and target detectable effect.

### 3.1. Null Hypothesis and Alternative Hypothesis

The null hypothesis (\(H_0\)) describes the state of no difference or failure to meet the defined threshold. The alternative hypothesis (\(H_1\)) describes the change the team seeks to test.

Latency example:

- \(H_0: \mu_{new} - \mu_{old} = 0\)
- \(H_1: \mu_{new} - \mu_{old} < 0\)

This illustrates testing a mean in a downward direction. For p95/p99, error rates, or RTO, use methods suited to the distribution and sampling design; do not default to mean tests.

Use two-sided tests if both improvements and regressions matter. One-sided tests are appropriate only when the direction is set beforehand and shifts in the opposite direction are not treated as evidence for the stated hypothesis.

### 3.2. Defining Primary and Guardrail Metrics

Choose one primary metric—or very few—to avoid post-hoc data fishing. Guardrails are metrics that must not worsen past defined bounds.

Example:

- Primary metric: proportion of operations completing correctly within 30 seconds after failover.
- Guardrails: zero lost ACKed transactions; zero duplicates; RTO under 2 minutes; database sessions within capacity budget.

A change can improve latency while increasing data loss or hurting durability. When a guardrail is breached, never declare the change successful simply because the primary metric improved.

## 4. Choosing the Unit of Analysis and Comparison Design

Picking the wrong unit of analysis is a common source of flawed conclusions. Millions of requests during one restart do not equal millions of independent restarts. Requests within the same incident share system state and are correlated.

### 4.1. Request, Instance, Cluster, and Experiment Run

| Unit | When appropriate | Notes |
|---|---|---|
| Request | Evaluating latency/errors under sufficiently independent workloads or models accounting for clustering | Requests sharing a node/window typically correlate |
| Operation | Evaluating business outcomes, retries, and duplicates | One operation may span multiple attempts |
| Instance | Comparing behavior across processes/nodes | Instances may differ in load or hardware |
| Cluster/region | Evaluating failover, overload, and capacity | Independent cluster counts are usually small |
| Experiment run | Evaluating a fault injection or restart | Runs need equivalent conditions and procedures |
| Time window | Evaluating SLIs over time | Consecutive windows carry autocorrelation |

If the treatment applies cluster-wide, the cluster or experiment run may be the primary unit of analysis. Never treat individual requests as independent observations to fabricate a huge sample size (pseudoreplication).

### 4.2. Before/After

A before/after design measures the same system across two periods. It is easy to run but sensitive to temporal shifts: traffic, dependencies, deployments, seasonality, and infrastructure changes.

To improve reliability:

- Select windows with equivalent traffic mixes.
- Record infrastructure and dependency changes.
- Use identical workload generators and datasets.
- Compare across multiple cycles rather than one snapshot.
- Use a control group if possible.
- Analyze by region/endpoint/tenant to spot composition shifts.

### 4.3. Control and Treatment

Control runs the current configuration; treatment runs the new change. Where possible, randomly assign independent units to both groups. Randomization balances unobserved factors in expectation, yet requires enough units and must prevent groups from interfering via shared dependencies.

For instance, splitting traffic by tenant or shard may suit better than splitting by request if requests from the same tenant share cache and database state. If control and treatment share one database, treatment can alter control's load; this interference must be accounted for.

### 4.4. Paired and Blocked Designs

Paired designs compare two configurations on the same unit or matched conditions, such as running the same workload trace on two builds in reset environments. Blocking groups samples by key factors like region, instance type, workload class, or time block, and compares within each group.

These designs reduce background variation when pairing/blocking is done properly. Avoid fixed ordering where treatment always follows control on warmer caches or systems. Randomize order within each block.

## 5. Effect Size: How Big Is the Change?

Effect size describes the magnitude of difference. Report it in units easily understood by operators.

Common ways to report:

- **Absolute difference:** direct difference, e.g., p95 dropped by 40 ms.
- **Relative change:** percentage change compared to baseline.
- **Risk difference:** difference in failure proportions between two groups.
- **Risk ratio:** ratio between two failure probabilities.
- **Rate ratio:** ratio between two event rates per identical exposure.
- **Standardized effect:** effect measured in standard deviations, useful when comparing different scales though harder to interpret operationally.

Example, error rate drops from 1.0% to 0.8%:

\[
Absolute\ change = 0.8\% - 1.0\% = -0.2\ percentage\ points
\]

\[
Relative\ reduction = \frac{1.0\%-0.8\%}{1.0\%} = 20\%
\]

Both expressions are true yet emphasize different facets. "20% reduction" sounds larger than "0.2 percentage point reduction"; report both alongside actual failed request counts.

### 5.1. Practical Threshold

A practical threshold is the smallest change valuable to the decision. It can be grounded in:

- SLO targets or error budgets.
- Downtime reductions meaningful to users.
- Infrastructure cost or operational complexity.
- Deployment risk and rollback cost.
- Capacity or saturation thresholds.
- RTO/RPO requirements.

For instance, if the p99 SLO is 500 ms and baseline sits steadily around 300 ms, dropping from 300 to 295 ms may mean little. Yet if p99 sits at 520 ms, dropping to 490 ms brings the service back within SLO and carries clear operational value.

### 5.2. Guardrails Matter More Than Averages

A change can lower mean latency while worsening tail latency or error rates. Thus, effect size must be read alongside guardrail metrics. In reliability, certain conditions are hard invariants: ACKed transactions must not be lost, stale leaders must not accept writes, and data must not violate invariants. These conditions cannot be traded off against throughput gains.

## 6. Confidence Intervals and Uncertainty

A confidence interval (CI) describes estimate uncertainty under the chosen method and assumptions. A 95% CI in repeated sampling means the interval-generation procedure covers the true parameter in roughly 95% of samples if model assumptions hold. It does not mean a 95% probability that the true parameter lies inside the single calculated interval under classic frequentist interpretation.

For example, estimated p95 reduction is 35 ms with a 95% CI of 8 ms to 62 ms. The data points to improvement, yet magnitude remains uncertain. If the practical threshold is at least a 20 ms reduction, the interval spans values both below and above the threshold; consider gathering more data or refining the design.

### 6.1. Confidence Intervals for Differences

For two independent groups and suitably distributed metrics, the difference CI typically takes the form:

\[
Estimate \pm Critical\ Value \times Standard\ Error
\]

Standard error depends on sample size, variance, and design. Do not apply two-independent-group formulas if data is paired or clustered without adjustment. For right-skewed latency or quantiles, bootstrap or suitable quantile methods can outperform simple mean formulas.

### 6.2. CIs for Error Rates

With \(x\) errors in \(n\) valid requests, the error rate estimate is:

\[
\hat p = \frac{x}{n}
\]

When errors are few or rates sit near 0/1, simple Wald intervals can behave poorly. Wilson intervals or exact binomial intervals usually fit better. When requests correlate by incident, analyze at run/cluster level or use correlation-adjusted methods; inflating request counts will not fix having too few independent runs.

### 6.3. Wide CIs vs. Narrow CIs

Wide CIs indicate the data has not yet pinned down effect size accurately. Narrow CIs make decisions easier, yet are valuable only when the design is unbiased and metrics are accurate. A narrow CI around a flawed metric or an unrepresentative sample still yields wrong conclusions.

## 7. P-Values and Proper Interpretation

A p-value is the probability, assuming the null hypothesis and test assumptions hold, of observing a test statistic at least as extreme as the current data. It is not the probability that \(H_0\) is true, does not measure effect magnitude, and does not indicate whether a change is worth deploying.

Small p-values can appear with tiny effects when sample sizes are large. Large p-values can appear with substantial effects when sample sizes are small or data is noisy.

Avoid:

- Interpreting `p = 0.03` as "a 97% chance the fix is better."
- Treating `p > 0.05` as proof two configurations are equivalent.
- Picking the p-value cutoff after viewing data.
- Running multiple tests and reporting only the smallest p-value.
- Substituting p-values for effect sizes and confidence intervals.

### 7.1. Lack of Statistical Significance Does Not Mean No Effect

If confidence intervals remain wide, data may simply lack power to distinguish true effects from noise. The honest conclusion is "insufficient evidence," not "no difference."

### 7.2. Equivalence and Non-Inferiority Testing

Sometimes the goal is not proving treatment is better, but proving it is no worse than a margin. For example, a cost-saving change must not degrade p99 latency by more than 5%.

Non-inferiority/equivalence requires defining the margin prior to testing and applying appropriate test methods. You cannot conclude two configurations are equivalent simply because a difference test lacked statistical significance.

## 8. Sample Size, Power, and Minimum Detectable Effect

Sample size determines what effect size can be detected with a given power under the chosen design. Power is the probability of detecting an assumed effect when that effect truly exists, under the chosen model and alpha level.

Key factors:

- Significance level \(\alpha\), typically set beforehand.
- Target power \(1-\beta\), such as 80% or 90%.
- Baseline variance or baseline rate.
- Minimum detectable effect (MDE).
- Independent/paired/clustered design.
- Control/treatment allocation ratio.
- Attrition or invalid-data rate.

For mean metrics with two independent groups, roughly equal variances, and equal allocation, sample size per group can be approximated by:

\[
n \approx \frac{2\sigma^2 (z_{1-\alpha/2}+z_{1-\beta})^2}{\delta^2}
\]

Where \(\sigma\) is estimated standard deviation and \(\delta\) is MDE. This is an approximation for specific designs and assumptions; do not apply it blindly to all percentiles, rare rates, or clustered data.

### 8.1. Choosing MDE by Operational Value

MDE should align with practically meaningful improvements. Choosing an overly tiny MDE demands huge samples and long runs to detect trivial shifts. Choosing too large an MDE risks missing moderate yet valuable improvements.

### 8.2. Sample Size Is Not Just Request Count

In failover tests, one independent unit may be one restart or primary loss. Sending 100,000 requests during one restart is still only one failover. To estimate variance across failovers, run multiple independent tests under equivalent conditions.

In soak tests, thousands of per-minute metric points are not fully independent due to autocorrelation. Consider block/time-series methods or aggregate by appropriate runs/windows.

### 8.3. Low Power and Unstable Results

When power is low, results can swing wildly between "significant" and "not significant" across samples. Do not treat a borderline p-value as a hard line between good and bad. Report effect sizes and CIs, then decide whether more runs or better designs are needed.

## 9. Latency Metrics and Tail Behavior

Latency is usually right-skewed: most requests are fast while a few are very slow. Means can miss tail experience. p50, p95, p99, or p99.9 may matter more depending on the SLO.

### 9.1. Percentiles Do Not Add or Average Simply

You cannot take per-node p99s and average them to find cluster-wide p99. Merge histograms/sketches properly or compute from appropriate raw request data. Nor can you average p99s across windows as if that were the overall request percentile.

### 9.2. Estimating Percentiles Requires Sufficient Samples

To estimate p99, only about 1% of observations sit above that quantile. With small samples, tail points are scarce and estimates fluctuate easily. p99.9 requires even more data. Report sample size, histogram/sketch method, bucket resolution, and CIs if decisions hinge on quantiles.

### 9.3. Bootstrapping Latency

Bootstrap resamples observations to estimate the distribution of statistics like medians or p95. However, resampling individual requests independently underestimates uncertainty when requests correlate across nodes, time, or incidents. For time series, consider block bootstrap across windows or runs to preserve correlation structure.

### 9.4. Tail Latency and SLOs

If an SLO requires 99% of requests below 500 ms, directly measure the deadline compliance rate or quantile with an appropriate method. A dropping p99 that still exceeds the SLO threshold may fall short; an unchanged p99 where deadline breaches shrink in a critical subgroup can still carry value.

## 10. Rare Failure Rates and Reliability Events

Events like data loss, split-brain writes, or failed failovers can be rare yet high-impact. Observing zero failures in a small number of trials does not prove failure probability is 0.

### 10.1. Approximate Rule When Zero Events Are Seen

With 0 events in (n) independent trials, a common approximation is the "rule of three": the 95% upper bound for event rate is roughly (3/n), where approximation conditions hold.

For example, seeing zero failover data losses in 100 independent trials does not prove zero probability; the approximate upper bound remains about 3%. With only 10 trials, the upper bound is substantially larger.

This rule requires independent trials with equal underlying probability. If runs share one cluster, one config error, or one condition, independence may fail.

### 10.2. Exposure and Rate

For countable events, report events per exposure unit: errors per million requests, failed failovers per failover count, or timeouts per runtime hour. State denominators and durations. Rate drops may stem from increased exposure in easier cohorts, so stratify by workload/risk class.

### 10.3. Zero Observed Is Not Zero Risk

When no data loss appears, report run counts, transaction markers, workload profiles, and scenario limits. Never assert "impossible to lose data." Tests support conclusions only within observed failure modes and exposure.

## 11. Multiple Metrics, Peeking, and Multiple Comparisons

Inspecting dozens of metrics, regions, endpoints, and windows and reporting only the best outcome increases the odds of finding a seemingly notable difference purely by chance.

For instance, running many independent tests at alpha 0.05 increases the probability of at least one false positive with test count. System metrics are typically correlated so independent formulas do not apply directly, yet selective-reporting risk persists.

Safeguards:

- Define primary metrics before running.
- Label secondary metrics and exploratory analyses explicitly.
- Apply multiple-testing adjustments when needed, such as Holm or Benjamini-Hochberg depending on goals.
- Report the full set of key metrics, not just favorable ones.
- Avoid slicing data post-hoc to hunt for good subgroups.
- If a new subgroup pattern emerges, confirm on independent data or a fresh experiment.

### 11.1. Peeking and Early Stopping

Continuously checking p-values and stopping once one dips below 0.05 can push false-positive rates above nominal fixed-test levels. Sequential testing or alpha-spending designs can be used when continuous monitoring is needed, provided methods are chosen upfront and stopping rules obeyed.

Avoid an unadjusted "run until pass" rule. Define minimum sample sizes/durations, safe stopping criteria, and sequential methods if applicable.

### 11.2. Exploratory vs. Confirmatory Analysis

Exploratory analysis uncovers hypotheses and affected cohorts. Confirmatory analysis tests pre-specified hypotheses on appropriate data/designs. Both are valuable, yet exploratory findings must not be presented as confirmatory proof without independent validation.

## 12. Temporal Trends, Seasonality, and Confounders

Reliability metrics often follow hourly, daily, weekly, or batch cycles. A change deployed right as traffic drops can look better even if code did not improve.

Confounding factors:

- Traffic volume and request mix.
- Autoscaling and instance counts.
- Cache warm-up and connection pool state.
- Database maintenance, checkpoints, and backups.
- Other deployments or feature flags.
- Region/network paths and dependency versions.
- Changes in sampling or telemetry pipelines.
- Batch/cron runs or heavy-tenant load windows.

### 12.1. Randomization and Blocking

Randomization assigns treatment/control to reduce systematic bias. Blocking pairs similar units by region, instance type, or workload class before comparing. When request-level randomization fails due to interference, randomize by cluster/tenant/region or use switchback designs over time blocks with randomized ordering.

### 12.2. Switchback Experiments

In systems with shared resources, one cluster can run control in one time block and treatment in the next. Switchbacks help when concurrent groups are infeasible, yet suffer from carryover: cache, queue, connection pool, and data state from the prior block can spill into the next.

Define washout/reset periods, randomize block order, and verify equivalent initial states. If carryover cannot be eliminated, model it in analysis or pick another design.

### 12.3. Difference-in-Differences

When treatment and control groups have pre/post measurements, difference-in-differences compares relative shifts between groups. This relies on the parallel-trends assumption absent treatment. Verify pre-intervention trends and concurrent changes; do not use it merely because before/after data exists for two groups.

## 13. Comparing SLIs/SLOs in Reliability Testing

An SLI should have a clear definition, denominator, window, scope, and success criteria. Keep SLI definitions unchanged when comparing two versions.

Examples:

| SLI | How measured | Inference considerations |
|---|---|---|
| Request success | Good eligible requests / eligible requests | Classify timeouts, retries, and invalid requests consistently |
| Error rate | Failed eligible requests / eligible requests | Report absolute differences and actual error counts |
| p95/p99 latency | Quantiles of per-request latency | Need sufficient tail samples and proper aggregation methods |
| RTO | User recovery time from first impact | One failover run is a better independent unit than thousands of requests inside it |
| RPO/data loss | Recovery point and missing markers | Rare events; report exposure and unresolved items |
| Queue age | Age of oldest message or percentile | Queues carry autocorrelation and depend on arrival rates |
| Connection errors | Acquire/connect failures over total attempts | Separate connection failures from logical operation outcomes |

### 13.1. Error Budgets and Practical Significance

With a 99.9% availability SLO, the error budget is 0.1% in the defined SLO unit. Reducing error rates from 0.12% to 0.10% can restore compliance. Yet from a 0.02% baseline, dropping to 0.01% may not carry equivalent operational impact.

Evaluate effect sizes in light of error budgets, traffic volume, and failure severity. Rare data-loss events may demand hard guardrails rather than averaging into overall error rates.

### 13.2. RTO/RPO Are Distributions, Not Single Measurements

RTO can vary across runs. Report medians, percentiles, or ranges alongside run counts, and analyze conditions such as replica lag, workload, and fault type. For RPO, report both time-based recovery points and missing/unknown transaction marker counts.

Never average RTO to mask several extremely slow failovers. Recovery-time tails often dictate whether commitments are met.

## 14. Matching Analysis Methods to Metric Types

No single test fits every reliability metric.

| Data type | Example | Method/considerations |
|---|---|---|
| Roughly symmetric means | CPU time, certain transformed latencies | Mean CIs/tests; verify distribution and independence |
| Right-skewed latency | Request p95/p99 | Quantile CIs, suitable bootstrap, block by run/time |
| Error proportions | Timeouts/requests | Wilson/exact intervals, risk difference/ratio |
| Rare counts/rates | Failover failures over run count | Exposure, Poisson/binomial models when assumptions hold |
| Paired runs | Identical workload trace on two builds | Pairwise difference analysis |
| Clustered data | Requests within same cluster/region | Cluster-robust methods or cluster-level analysis |
| Time series | Per-minute metrics in soak tests | Autocorrelation, block methods, trend/seasonality |
| Hard invariants | Lost ACKed transactions, duplicates | Direct assertions; never offset with other metrics |

### 14.1. Bootstrap

Bootstrap creates resampled datasets from observed data to recompute statistics. It handles complex statistic distributions well, yet cannot remove bias and must resample the true independent unit. Resample clusters for clustered data; consider block bootstrap for time series.

### 14.2. Non-Parametric Methods

When parametric distributional assumptions fail, non-parametric methods help. Yet they still carry assumptions on sampling and independence. "Non-parametric" does not exempt a test from design review.

### 14.3. Bayesian Analysis

Bayesian inference describes the posterior distribution of effect sizes and the probability an effect exceeds a practical threshold, conditional on the chosen likelihood and prior. Disclose priors, run sensitivity analyses, and document cluster/time modeling. Never cite posterior probabilities without stating assumptions.

## 15. Practical Example: Evaluating p99 Improvement After Reconnect Control

A change adds a concurrency limit and jitter to reconnects after a database restart. The team wants to know if p99 request latency during the recovery window drops meaningfully without inflating RTO or business errors.

### 15.1. Design

- Run control and treatment across independent environments/runs with identical topology.
- Use identical workload traces and dataset snapshots.
- Randomize run order within each block.
- Reset caches/pools and verify baseline before each run.
- Use run as the primary unit of analysis; requests provide within-run detail.
- Pick p99 latency as primary metric; RTO, error rate, peak connections, and data correctness as guardrails.
- Set practical threshold upfront, e.g., at least an 8% p99 reduction.

### 15.2. Data Collection

Each run logs:

- Build/config version, run ID, and seed.
- Database restart time and first user impact.
- Connection creation rate, pool pending/active, and database sessions.
- Request latency histogram and outcomes.
- First successful user journey, stable recovery, and queue drain.
- Transaction marker reconciliation.

### 15.3. Analysis

Compute pairwise p99 differences or follow the chosen design. Build CIs matching the run structure. Report both absolute ms and relative %. Check RTO and error/data guardrails separately.

Suppose treatment reduces p99 by 12% with a 95% CI from 4% to 19%. The central estimate clears the 8% practical threshold, yet the CI still includes effects below 8%. The sound conclusion is evidence of p99 improvement, though not yet sufficient certainty that the 8% minimum practical improvement is guaranteed. More runs or trade-off assessment may be needed before broad rollout.

If p99 improves while RTO degrades past threshold or transaction markers go missing, guardrails fail and the change fails overall criteria.

## 16. Practical Example: Rare Failure Rates After Failover

A team compares two failover configurations to check final operation failure rates. Each failover produces many operations, yet those operations share one switchover and identical cluster conditions.

Design requires:

1. Defining one failover as an independent run unit.
2. Repeating multiple runs within blocks sharing workload and replica lag.
3. Randomizing configurations within each block where possible.
4. Storing operation manifests and ACK markers.
5. Computing failure rates per run and analyzing across runs.
6. Reporting run count, total operations, failures, and appropriate CIs.

If treatment sees zero failures in 20 runs, do not conclude failure rate is 0. Report uncertainty upper bounds and exposure limits. If a single treatment run held 100,000 operations, those operations do not substitute for multiple independent runs to assess failover-to-failover variability.

## 17. Data-Driven Decision Workflow

1. **State the question:** what change is evaluated and what decision depends on results?
2. **Select primary/guardrail metrics:** keep SLI definitions, denominators, and windows consistent.
3. **Set practical threshold:** define valuable shifts relative to SLO, error budget, RTO/RPO, or users.
4. **Pick unit of analysis:** request, operation, run, instance, cluster, or time block.
5. **Design control/treatment:** randomization, pairing, blocking, or before/after with explicit limits.
6. **Estimate sample size:** based on variance, MDE, power, alpha, and correlation structure.
7. **Lock analysis plan:** effect size, CI, test method, multiple comparisons, and stopping rule.
8. **Measure baseline:** traffic mix, topology, version, cache, pool, replicas, and telemetry.
9. **Execute tests:** record run ID, seed, fault timeline, and all relevant results.
10. **Inspect data:** missing samples, outliers, metric definitions, autocorrelation, and confounders.
11. **Analyze:** report effect size, CI, p-value if relevant, practical significance, and guardrails.
12. **Decide:** roll out, run more, roll back, or conclude insufficient evidence per policy.
13. **Store evidence:** data snapshots, queries/versions, analysis code, assumptions, and decision records.

Overall flow:

```mermaid
flowchart TD
    A[Question and decision to support] --> B[Primary metrics, guardrails, and practical threshold]
    B --> C[Unit of analysis and control/treatment design]
    C --> D[Sample size, power, and analysis plan]
    D --> E[Baseline and data quality checks]
    E --> F[Run workload/fault experiment]
    F --> G[Estimate effect size and confidence interval]
    G --> H[Check significance, guardrails, and confounders]
    H --> I{Sufficient evidence and practical value?}
    I -->|Yes| J[Decide per rollout policy]
    I -->|No| K[Gather more data or improve design]
    J --> L[Store evidence and monitor post-rollout]
    K --> D
```

## 18. Common Mistakes

- **Looking at one snapshot:** ignores variation by hour, workload, and topology.
- **Reporting only p-values:** fails to show effect size or operational value.
- **Treating non-significant as equivalent:** may simply reflect small samples and wide CIs.
- **Treating significant as worth shipping:** effect may be trivially small.
- **Using requests as independent samples for failovers:** creates pseudoreplication when many requests share one run.
- **Reporting only relative percentages:** hides absolute shifts and denominators.
- **Dropping timeouts from denominators:** makes request success look artificially good.
- **Averaging per-node percentiles:** does not equal cluster-wide percentiles.
- **Peeking and stopping on pass:** inflates false positives without sequential design.
- **Testing many metrics and picking favorable ones:** multiple comparisons and selective reporting.
- **Increasing sample counts without fixing bias:** more biased data still produces wrong conclusions.
- **Ignoring autocorrelation:** narrows CIs artificially and inflates confidence.
- **Not saving seeds/run manifests:** makes results irreproducible.
- **Allowing guardrails to be traded off:** better latency does not excuse data loss or correctness failures.
- **Claiming zero risk after zero events:** small exposure does not prove zero risk.
- **Changing metric definitions between groups:** compares different quantities.

## 19. Evidence and Reporting Results

An auditable report must preserve:

- Question, hypotheses \(H_0/H_1\), primary metric, and guardrails.
- Practical threshold and selection rationale.
- Unit of analysis, control/treatment design, and randomization/blocking.
- Sample size, independent run count, exposure, and duration.
- Build/config/topology, workload profile, seed, and fault timeline.
- SLI definitions, denominators, windows, sampling, and metric query versions.
- Absolute/relative effect sizes and confidence intervals.
- P-values/test methods if used, alongside assumptions.
- Methods used for percentiles, rare events, clusters, and autocorrelation.
- Multiple-comparison/stopping rules and any exploratory analyses.
- Guardrails: correctness, data loss, duplicates, RTO/RPO, capacity, and recovery.
- Missing data, outliers, confounders, and measurement limits.
- Decision, rollout/rollback criteria, and monitoring plan.

Clearly separate `observed`, `estimated`, and `inferred`. Never present a CI as a guarantee across all environments; never treat a p-value as the probability a fix works; never extrapolate from one cluster or incident to all topologies.

## 20. Completion Criteria

A conclusion about reliability improvement meets quality standards when:

- Questions and metrics were defined before viewing results.
- Primary metrics and guardrails have consistent definitions.
- Unit of analysis reflects the actual independence structure.
- Design reduces bias and controls major confounders.
- Sample size/exposure suffices to assess the chosen MDE, or uncertainty bounds are disclosed.
- Effect size is reported in operational units with appropriate CIs.
- Statistical significance is interpreted properly; p-values are not equated with hypothesis probabilities.
- Practical significance is compared against practical thresholds, SLOs, and error budgets.
- Multiple comparisons, peeking, and autocorrelation are handled or disclosed.
- Hard invariants and guardrails are never traded off against other metrics.
- Results are reproducible from saved manifests, seeds, queries, and data.
- Rollout/rollback decisions state supporting evidence and limitations.

Never conclude a change improved reliability simply because one metric looked better in one window. Determine how cleanly the effect separates from noise, whether the magnitude is worthwhile, whether guardrails held, and whether the data represents the failure modes you need to protect against. If evidence remains uncertain, the honest conclusion is insufficient data or an underpowered design.

Distinguishing meaningful improvement from random variation helps teams avoid shipping based on short-term fluctuations and avoid overlooking genuinely useful changes. By setting practical thresholds, picking the right unit of analysis, controlling confounders, reporting effect sizes alongside confidence intervals, and holding correctness/RTO/RPO guardrails, reliability conclusions gain both statistical rigor and operational value.
