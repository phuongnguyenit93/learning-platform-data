# Choosing Repetition Counts and Recording Variability

A single successful test run only proves the system met conditions during that specific run. In distributed systems, outcomes can vary with load, scheduling, cache state, network latency, replica placement, data, deployment timing, and many other stochastic factors. A scenario may recover in 40 seconds in one run yet take 75 seconds in another; a dependency may time out only when concurrent requests contend for a connection pool.

Therefore, reliability testing requires repeating experiments and recording variability across runs. Repetition counts must align with the question being asked: verifying reproducible behavior, estimating recovery latency, measuring error rates, or catching a rare failure mode. The team must define the experimental unit, fixed conditions, permitted variables, data aggregation methods, and desired confidence level.

This lesson belongs to the **Experiment Design** chapter of the **reliability testing** module. Its goal is to select defensible repetition counts, distinguish natural variability from meaningful change, and archive enough evidence for others to understand and reproduce outcomes.

## 1. Why Repeat Experiments?

Reliability test results naturally exhibit variability. Common causes include:

- **Load fluctuations:** bursty request arrivals, varying active worker counts, or pre-existing queue backlogs.
- **System state:** warm/cold caches, connection pools, garbage collection, autoscaling, and background jobs affecting response times.
- **Network and dependencies:** latency, packet loss, DNS lookups, throttling, or external service incidents shifting across runs.
- **Scheduling and execution order:** experiments coinciding with backups, deployments, batch jobs, or maintenance tasks.
- **Data and request distribution:** differences in payload sizes, tenants, query types, and data states.
- **System nondeterminism:** thread scheduling, retries, leader elections, traffic routing, and exact fault timing.
- **Fault injection mechanics:** faults starting at different moments, hitting different traffic proportions, or missing the expected code path.

Repetition helps answer:

1. Does observed behavior appear consistently across multiple runs?
2. How much do detection, failover, or recovery times vary?
3. Is an anomalous run an outlier with an identifiable cause or a sign of real risk?
4. Is there sufficient evidence to conclude the error rate is below a threshold?
5. Does a configuration or version change reliably improve outcomes?

Not every test requires a large repetition count. If the goal is verifying whether a configuration loads properly, a single run may suffice to spot obvious errors. If the goal is estimating rare failure probabilities or comparing latency between two versions, more observations and appropriate statistical methods are required.

## 2. Defining the Repetition Unit Before Counting

Before choosing a repetition count, define what constitutes one **trial**. Without agreeing on the unit, saying "we ran 100 times" can mean vastly different things.

Common units include:

- **One independent experiment run:** baseline preparation, fault injection, observation, fault removal, and recovery verification.
- **One fault injection execution:** e.g., one process kill or one dependency timeout event.
- **One load session:** one execution window under a defined load profile.
- **One request or transaction:** appropriate when measuring per-request error rates, provided dependencies among requests are accounted for.
- **One failover/restore cycle:** one failover switch or backup restoration.
- **One observation interval:** e.g., one hour of soak testing, one operational day, or one SLO window.

Never equate 10,000 requests in a single run with 10,000 independent experiments. Those requests share the same host, cache, database, network, version, and system state. When a dependency stalls, thousands of requests can fail together from a single shared event. The statistical unit must reflect how data is generated.

For example, when evaluating recovery after stopping a replica, the appropriate unit is usually one complete failover trial. Within each trial there may be thousands of requests measuring SLIs, yet those requests do not automatically become thousands of independent failover trials.

## 3. Distinguishing Repeatability, Reproducibility, and Variability

These three concepts clarify what is being tested:

- **Repeatability:** the same team, same environment, same procedure, and same configuration obtain similar results across closely spaced runs.
- **Reproducibility:** another team or environment can follow the documentation and obtain compatible results within defined limits.
- **Variability:** the degree to which outcomes differ across runs or observations.

A test with high repeatability but poor reproducibility may depend on local scripts, unrecorded data, or hidden configuration. Conversely, two environments may yield different outcomes due to differing topologies or capacities; that is not necessarily a test flaw, provided limits are clearly documented.

Repeating does not mean blindly running the exact same command without checking initial conditions. If the first run starts with an empty queue while the second starts with leftover backlog, results are no longer directly comparable. Each run must verify preconditions and record background state.

## 4. Choosing Repetition Counts by Objective

There is no single fixed number fitting every reliability test. Repetition counts depend on the quantity being estimated, variance, failure mode rarity, acceptable margin of error, and execution cost.

### 4.1. Verifying Reproducible Behavior

For deterministic behaviors—such as checking whether a process restart triggers properly or a circuit breaker transitions as configured—a few independent runs may suffice to catch procedural defects. Even so, repeat across meaningful distinct conditions, such as:

- Under low load and representative load.
- With warm and cold caches if both states fall within requirements.
- Before and after dependency recovery.
- Across different replicas or nodes.
- After controlled deployments or restarts.

If each run shares the same precondition while changing one factor, record that factor explicitly. The goal is verifying behavior across key states, not inflating run counts mechanically.

### 4.2. Estimating Averages and Variability

When estimating failover or restore times, multiple independent runs are needed to compute averages and dispersion. A small pilot can estimate standard deviation, after which desired margin of error guides the formal run count.

When run counts are small or data is heavily skewed, medians and individual run values are more informative than a single mean. Never conclude a system "always recovers in 30 seconds" simply because the mean is 30 seconds; inspect upper percentiles, maximum values, and conditions behind slow runs.

### 4.3. Detecting Rare Failure Modes

If the goal is having a high chance of catching a rare bug, repetition counts must scale relative to target probability. For independent trials with constant failure probability \(p\), the probability of encountering at least one failure in \(n\) trials is:

\[
P(\text{at least one failure}) = 1-(1-p)^n
\]

To achieve at least detection probability \(q\), the minimum trial count under this model is:

\[
n \geq \frac{\ln(1-q)}{\ln(1-p)}
\]

For example, to have a 95% chance of observing at least one failure when the true failure probability is 1% per trial, approximately 299 independent trials are needed. This number holds only under assumptions of constant probability and independent trials. If runs share state or failures cluster, the effective independent sample count is lower.

Key point: observing zero failures does not prove failure probability is zero. It only bounds the level of risk ruled out based on trial count and statistical assumptions.

### 4.4. Comparing Two Versions or Configurations

When comparing version A and version B, repetition counts must suffice to distinguish true differences from natural variation. You must:

- Run multiple times under equivalent conditions.
- Use identical load profiles, data, durations, and metric definitions.
- Interleave or randomize A/B run order when feasible to reduce time-of-day effects.
- If possible, run in parallel on isolated traffic slices or separate environments.
- Record configuration and dependency differences.
- Pre-define practically meaningful differences, not merely statistical significance.

If B lowers average latency by 2 ms while natural run-to-run variation is 20 ms, there is no basis to conclude a meaningful improvement. Inspect confidence intervals, distributions, and user requirements.

## 5. Using Pilot Runs to Estimate Repetition Counts

A practical approach is running a pilot before deciding the formal repetition count.

Procedure:

1. Select an initial run count sufficient to observe operating conditions and estimate variance.
2. Check whether data is stable and whether outliers or confounders exist.
3. Compute mean, standard deviation, median, and relevant percentiles.
4. Define the maximum acceptable margin of error or minimum difference to detect.
5. Estimate required repetition counts.
6. Lock the plan before executing the formal test suite.

When estimating a mean under valid independence and distributional assumptions, an approximate formula is:

\[
n \approx \left(\frac{z_{\alpha/2}\,s}{E}\right)^2
\]

Where:

- \(n\) is the required repetition count.
- \(z_{\alpha/2}\) is the critical value for the desired confidence level, e.g., roughly 1.96 for a 95% confidence interval under normal approximation.
- \(s\) is the standard deviation estimated from the pilot.
- \(E\) is the desired margin of error for the mean estimate.

This formula is a planning guide, not a substitute for analyses suited to skewed, correlated, or multi-group data. For small samples, use an appropriate t-multiplier and verify distributional assumptions. If recovery times are heavy-tailed, more samples or bootstrap/non-parametric methods may be necessary.

Example: a pilot shows restore-time standard deviation is roughly 8 seconds. The team wants an approximate margin of error of 4 seconds at 95% confidence. Preliminary estimate:

\[
n \approx \left(\frac{1.96 \times 8}{4}\right)^2 \approx 15.4
\]

You can plan roughly 16 independent runs as an initial target, then adjust for data distribution and correlation. Never treat 16 as a universal rule for every test.

## 6. Recording Variability Across Runs

Never save only a single mean. Every run needs its own record so distributions can be inspected and anomalous results traced.

Basic statistics:

| Statistic | Meaning | When Useful |
|---|---|---|
| Mean | Sum of values divided by observation count | Tracking overall tendency when data is not heavily skewed |
| Median | Middle value after sorting | Resistant to being pulled by a few very slow runs |
| Min/Max | Lowest and highest values | Reveals observed range and extremes |
| Standard deviation | Dispersion around the mean | Assessing absolute variability |
| Percentiles | Threshold below which a share of observations fall | Monitoring distribution tails, e.g., p90/p95/p99 |
| Coefficient of variation (CV) | Standard deviation divided by mean | Comparing relative variability when mean is positive and meaningful |

Given observations \(x_1,\ldots,x_n\), the sample mean is:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

Sample standard deviation:

\[
s=\sqrt{\frac{\sum_{i=1}^{n}(x_i-\bar{x})^2}{n-1}}
\]

Coefficient of variation:

\[
CV=\frac{s}{\bar{x}}\times 100\%
\]

CV is unsuitable when the mean is near zero, can be negative, or lacks ratio meaning. In such cases, report standard deviation or another dispersion metric.

### 6.1. Separating Between-Run and Within-Run Variability

One run can contain thousands of requests. Request latency p95 within a run describes that run's request distribution. Spread across p95 values of different runs describes trial-to-trial variability. Never conflate these two levels of variance.

Example:

- Run 1: request latency p95 = 120 ms.
- Run 2: request latency p95 = 135 ms.
- Run 3: request latency p95 = 118 ms.

The values 120, 135, and 118 ms are three run-level observations. Do not pool all requests across the three runs and forget run boundaries when evaluating experiment repeatability.

Also never take a simple average of multiple runs' p95 values as a substitute for overall request p95 without specifying a valid method. Percentiles do not add linearly; compute them from raw data or use a defined aggregation method.

### 6.2. Reporting Distributions, Not Just Means

Suppose recovery times across 10 runs (in seconds) are:

\[
42,\ 45,\ 43,\ 44,\ 46,\ 42,\ 80,\ 44,\ 43,\ 45
\]

The mean is 47.4 seconds; the median is 44 seconds. The 80-second run pulls the mean up, yet you must not automatically delete it. Inspect timelines, load, packet loss, deployments, and dependency state. If an external cause is proven, annotate it and report both full data and grouped analysis. If 80 seconds is a valid outcome under normal conditions, it is evidence of a heavy tail directly relevant to SLO/RTO.

## 7. Confidence Intervals and Interpretation

Confidence intervals express estimation uncertainty. For a mean, an approximate confidence interval takes the form:

\[
\bar{x} \pm t_{\alpha/2,n-1}\frac{s}{\sqrt{n}}
\]

When independence and distributional assumptions hold, a 95% confidence interval means the interval-construction procedure achieves 95% coverage across repeated sampling under the model. Do not interpret it as a 95% probability that one specific realized interval contains a fixed parameter after observing the data.

For success or error rates, use binomial confidence intervals such as Wilson or exact binomial intervals, especially when error counts are low or rates sit near 0 or 1. Simple normal approximations can fail for small samples or rare failures.

### 7.1. Rule of Three When Zero Failures Are Observed

Across \(n\) independent trials, if zero failures are observed, a common approximation is the **rule of three**: the 95% upper bound on failure probability is roughly \(3/n\).

For example, seeing zero failures in 100 independent trials does not mean failure probability is 0; the approximate upper bound remains around 3%. Achieving an upper bound near 1% requires roughly 300 failure-free trials under the rule's assumptions.

The rule of three is only an approximation for binomial data with independent trials and stable probabilities. It is invalid if trials correlate strongly, conditions shift, or failure logging is incomplete.

### 7.2. Repetition Counts and Difference Detection

When comparing A/B, distinguish:

- **Statistical significance:** whether data provides enough evidence that a difference is unlikely due solely to sampling variation under the model.
- **Practical significance:** whether the magnitude of difference matters enough to improve user experience, cut risk, or satisfy operational goals.

A tiny improvement can achieve statistical significance with huge sample sizes yet remain operationally irrelevant. Conversely, a large practical improvement with too few samples may lack statistical confidence. Pre-define the minimum meaningful improvement before running.

## 8. Controlling Conditions for Comparable Runs

Repetition pays off when runs follow a consistent procedure. Record or control the following:

- Application versions, images, schemas, and dependencies.
- Timeouts, retries, circuit breakers, autoscaling, and resource limits.
- Topology: replica counts, nodes, zones, regions, and dependency placement.
- Load profile: request rate, concurrency, endpoint ratios, payload sizes, and duration.
- Test data: initial state, record counts, tenants, caches, and transaction seeds.
- Environment state: baseline CPU/memory, queue depth, connection pools, and background jobs.
- Fault injection: fault type, target, intensity, start time, duration, and traffic scope.
- Load generator, script versions, random seeds, and metric collection settings.
- Warm-up duration, measurement windows, and exit criteria.
- External events: deployments, backups, network maintenance, quotas, or provider incidents.

If a factor is varied intentionally, treat it as an experimental variable and document it in the design. If it varies unintentionally, flag the affected run and decide analysis handling based on cause rather than whether the outcome looks favorable.

## 9. Randomization, Blocking, and Run Order

Run order can introduce bias. For example, always running version A in the morning and version B in the evening can confuse background traffic differences with version differences.

Techniques include:

- **Randomization:** randomize A/B run order or fault seeds where feasible to mitigate time trends.
- **Blocking:** group runs by similar background conditions—such as the same load window or host type—and compare within each block.
- **Pairing:** pair A and B runs executed under closely matched conditions to reduce background noise.
- **Interleaving:** alternate A and B rather than running all of A then all of B, provided cross-run interference does not occur.
- **Repeating across windows:** repeat across multiple times or operational windows to check schedule sensitivity.

Not every technique suits every experiment. When a fault alters system or data state, reset/restore before the next run. If full reset is impossible, record cumulative state and avoid treating runs as independent.

## 10. Handling Outliers and Anomalous Runs

An outlier is an observation departing markedly from the rest. It may stem from measurement error, external confounders, or a genuine manifestation of a rare failure mode.

Handling workflow:

1. Preserve the raw record intact.
2. Inspect timestamps, logs, traces, and metrics around the anomaly.
3. Check deployments, background jobs, network events, quotas, host events, and dependencies.
4. Classify the cause: tooling bug, precondition breach, confounder, or valid outcome.
5. Document reasons if excluding from a specific analysis; never delete from archived data.
6. Report both overall outcomes and segmented analyses where appropriate.
7. Add runs if necessary, but never re-run simply to replace a bad result.

A single slow recovery can represent a rare yet critical event. Deleting it just because it worsens the mean hides the exact risk reliability testing exists to uncover.

## 11. When Are Repetitions Not Independent?

Trials can become dependent when:

- Caches remain warm from the prior run.
- Queues or databases were not reset.
- Autoscalers are still scaling up or down after the prior fault.
- Circuit breakers or retry budgets have not returned to initial state.
- Replication lag or backlogs persist.
- One run alters data, quotas, or account state for subsequent runs.
- Consecutive runs share a network incident or overloaded host.
- Requests within the same run share a common failure event.

When dependence cannot be eliminated, select an appropriate analysis unit, block by time, reset state where possible, or apply statistical methods for clustered data. Never apply independent-sample formulas mechanically.

A practical habit is creating a **run manifest** capturing conditions before each trial. Mark a run valid only when preconditions pass. If Run 4 started while Run 3's queue still held backlog, document and classify it rather than pooling it unconditionally.

## 12. Per-Run Recording Template

Each run needs a unique identifier and sufficient data for reproduction. Example:

~~~yaml
experiment_id: REL-EXP-FAILOVER-003
run_id: REL-EXP-FAILOVER-003-R07
scenario: single-replica-failure-under-load
started_at_utc: "2026-12-10T02:00:00Z"
ended_at_utc: "2026-12-10T02:08:30Z"
environment:
  application_version: "2.8.1"
  topology: "3 replicas across 3 hosts"
  region: "test-region-a"
  load_profile: "representative-peak-v2"
  concurrency: 500
  dataset_id: "orders-seed-2026-12"
fault:
  type: "process-stop"
  target: "replica-2"
  injected_at_utc: "2026-12-10T02:03:00Z"
  duration_seconds: 60
baseline:
  order_success_rate: 0.999
  latency_p95_ms: 180
measurements:
  detection_seconds: 4.2
  failover_seconds: 12.5
  service_restore_seconds: 18.7
  latency_p95_during_ms: 260
  duplicate_order_count: 0
  missing_order_count: 0
recovery:
  backlog_cleared: true
  data_reconciled: true
  stable_window_minutes: 10
validity:
  preconditions_met: true
  confounders: []
  outlier_reason: null
evidence:
  metrics_uri: "metrics/run-R07"
  logs_uri: "logs/run-R07"
  traces_uri: "traces/run-R07"
  reconciliation_uri: "audit/run-R07"
result:
  hypothesis_status: "pending-review"
  notes: []
~~~

This structure is illustrative. Field names can follow your test management system, but keep Run ID, Experiment ID, UTC timestamps, versions, topology, load, data, fault, metrics, validity, and evidence. Never store secrets, tokens, or sensitive personal data in manifests.

## 13. Aggregating Results Across Multiple Runs

When aggregating, retain run-level records and compute statistics per agreed definitions.

A good summary report typically includes:

- Planned runs, completed runs, and invalid runs.
- Mean, median, standard deviation, min/max, and relevant percentiles.
- Confidence intervals or statistical bounds when probability estimation is a goal.
- Failure counts, observed request/transaction counts, and denominators.
- List of outliers with verified or undetermined causes.
- Breakdowns by load, version, host, zone, or time where meaningful.
- Acceptance criteria pass rate and guardrail breach count.
- Evidence of data integrity, recovery, and incomplete runs.

Never report merely "9/10 passed." State whether the failing run violated a critical condition, such as breaching RTO, duplicating a transaction, or overloading remaining replicas. In reliability, one rare high-impact failure can matter more than an average pass rate.

### 13.1. Example Summary Table

| Run | Restore Time (seconds) | Error Rate During Fault | Duplicate Orders | Post-Recovery Backlog | Valid |
|---|---:|---:|---:|---|---|
| R01 | 42 | 0.8% | 0 | Cleared | Yes |
| R02 | 45 | 0.9% | 0 | Cleared | Yes |
| R03 | 43 | 0.7% | 0 | Cleared | Yes |
| R04 | 44 | 0.8% | 0 | Cleared | Yes |
| R05 | 46 | 1.0% | 0 | Cleared | Yes |
| R06 | 42 | 0.8% | 0 | Cleared | Yes |
| R07 | 80 | 2.5% | 0 | Backlog remaining | Yes |
| R08 | 44 | 0.9% | 0 | Cleared | Yes |
| R09 | 43 | 0.8% | 0 | Cleared | Yes |
| R10 | 45 | 0.9% | 0 | Cleared | Yes |

In this table, R07 remains a valid run if the fault and preconditions were executed properly. Its high restore time and lingering backlog warrant investigation. If R07 resulted from a load generator bug that failed to sustain the planned profile, it can be flagged invalid for that comparison, provided the reason is documented and raw data is kept intact.

## 14. Planning Repetition Counts by Reliability Test Type

| Experiment Type | Suitable Repetition Unit | How to Choose Count |
|---|---|---|
| Process restart | One restart with baseline and full recovery verification | Enough to cover key states, different nodes/replicas, and representative loads |
| Failover | One failover and recovery cycle | Based on switchover time variance, topologies, and failure modes to cover |
| Soak test | One long-running session | Choose duration per accumulation cycle; repeat across windows if time-sensitive |
| Dependency timeout | One fault injection with defined scope/load | Repeat multiple independent runs, intentionally varying latency, traffic share, or timing |
| Backup restore | One full restore from a defined backup point | Repeat across backup types, timestamps, datasets, and recovery zones needing verification |
| Rare failure rate | One clearly defined request/transaction or trial | Calculate observations from target probability and confidence while accounting for correlation |
| Config comparison | One run per configuration within equivalent blocks | Use a pilot to estimate variance and define minimum meaningful improvement |

The table omits default numbers because appropriate counts depend on objectives, variance, and cost. Restore tests taking hours may run fewer times while carefully sampling representative backup points and scenarios. Request-level failure rate tests may gather vast observation counts yet must still account for run-level or temporal correlation.

## 15. Common Mistakes

- **Picking counts by habit:** "three runs is enough" lacks justification when measuring rare bugs or estimating p99.
- **Counting requests as independent runs:** requests can fail together from one shared event.
- **Saving only means:** hides variance, outliers, and distribution tails.
- **Discarding bad results without reason:** skews conclusions and conceals rare failure modes.
- **Skipping baseline checks between runs:** accumulated state makes runs non-comparable.
- **Running A then B in fixed order:** load trends or time-of-day shifts bias comparisons.
- **Averaging percentiles:** percentiles cannot be combined by simple arithmetic means.
- **Concluding zero failures means zero probability:** finite samples only bound excludable risk levels.
- **Ignoring incomplete runs:** prolonged incidents get omitted, making reports look artificially good.
- **Omitting versions and topology:** prevents others from reproducing conditions behind the results.
- **Adding runs after seeing unfavorable results without a rule:** optional stopping or extending sampling biases statistical inference.

## 16. Checklist Before Finalizing a Repetition Plan

- [ ] Defined the objective: behavior verification, mean estimation, error rate measurement, or config comparison.
- [ ] Explicitly defined what one trial/run is.
- [ ] Distinguished independent runs from requests within a run.
- [ ] Specified initial repetition count and rationale.
- [ ] Conducted a pilot or gathered historical data to estimate variance when needed.
- [ ] Pre-defined margin of error, confidence level, or target detection probability.
- [ ] Evaluated independence and required reset conditions between runs.
- [ ] Recorded baseline, load, data, versions, topology, and fault injection details.
- [ ] Randomized, interleaved, or blocked run order where appropriate.
- [ ] Separated run-level metrics from request-level metrics.
- [ ] Selected mean, median, standard deviation, and percentiles aligned with objectives.
- [ ] Investigated outliers, preserved raw data, and documented handling rationale.
- [ ] Reported incomplete runs or precondition violations transparently.
- [ ] Included timestamps, evidence, and Run IDs for traceability.
- [ ] Stated sample limitations in conclusions without generalizing beyond tested scope.

## 17. Key Takeaways

Repetition counts must stem from the question being answered. Verifying deterministic behavior, estimating recovery duration, measuring rare failure rates, and comparing two configurations have distinct sample requirements. A pilot helps estimate variance; sample-size and detection formulas guide planning; yet every calculation must respect the trial unit and independence of observations.

Record every run rather than just averages. Document background conditions, versions, topology, load, faults, timestamps, metrics, outliers, and recovery evidence. Report both dispersion and statistical limits so the team knows how stable results are, which risks remain unverified, and under which conditions further repetition is needed.
