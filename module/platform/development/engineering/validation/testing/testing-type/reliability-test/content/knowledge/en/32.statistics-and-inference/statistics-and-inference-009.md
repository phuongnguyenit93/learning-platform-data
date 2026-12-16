# Comparing Multiple Runs Against a Baseline Under Equivalent Conditions

## Objectives

A single passing reliability test does not prove a software change improved reliability. Results can be swayed by different workloads, smaller datasets, warm caches, healthier dependencies, altered topologies, or quieter execution windows with less contention. Conversely, a single bad run may stem from random noise rather than an actual regression. Therefore, experiments must be repeated and compared against a baseline under equivalent conditions to separate meaningful change from natural run-to-run variability.

A baseline is a reference benchmark generated from a defined configuration and set of conditions. A run is one execution of a workload/scenario following a protocol. Multiple runs help estimate variability, detect outliers, assess stability, and quantify the magnitude of change. Comparisons are valid only when teams control key influencing factors, apply identical SLI definitions, use identical sampling, and disclose remaining differences.

This lesson belongs to the **Statistics and Inference** chapter of module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. It explains how to establish a baseline, design repeated runs, pair runs when appropriate, control confounders, select descriptive statistics and uncertainty estimation methods, distinguish statistical significance from operational significance, handle outliers, and draw scoped conclusions. The goal is to prove whether a reliability change delivers stable improvement through reproducible, traceable data.

## 1. Why Are Multiple Runs Needed?

Performance and reliability results typically fluctuate between runs. Causes include:
- Varying CPU scheduler allocations.
- Garbage collection occurring at different times.
- Differing initial states of caches and connection pools.
- Database checkpoints, vacuums, compactions, or background jobs.
- Fluctuating network latency and packet loss.
- Dependencies receiving traffic from other workloads.
- Key distributions creating varying hot partitions.
- Autoscalers altering replica counts.
- Fault injections triggering out of phase with workload waves.
- Measurement noise and sampling effects.

Running only once before and once after a change leaves teams unable to tell whether the difference came from the fix, the environment, or natural variance. Multiple runs expose the distribution of outcomes and allow quantifying uncertainty.

### Example

After optimizing retry policy, measured p99 latency was:
- Baseline run 1: 1.8 seconds.
- Candidate run 1: 1.5 seconds.

A 0.3-second gap might be an improvement, or the candidate might simply have run when the database was less loaded. If baseline runs naturally swing from 1.4 to 2.0 seconds, a single pair of numbers proves nothing.

Run multiple times under the same protocol, control conditions, and compare distributions or pairwise differences.

## 2. What Is a Baseline and When Is It Valid?

A baseline is a reference dataset tied to a specific configuration, not just a number written in a report. A baseline should capture:
- Build or image digest.
- Source revision.
- Config version and effective config.
- Schema/message version if applicable.
- Topology, region, zone, and replica count.
- Dataset size and data distribution.
- Workload profile, concurrency, and request mix.
- Dependency version/health.
- Warm-up and steady-state duration.
- Fault scenario and trigger timing.
- Metric query/version and sampling policy.
- Execution timestamp and environmental conditions.

A baseline is valid when it represents the reference state the team intends to compare against and contains enough metadata to reproduce. If a baseline comes from an outdated configuration or non-equivalent environment, build a fresh baseline or explicitly state comparison limitations.

### Baseline Is Not the Target

The baseline shows pre-change behavior. SLOs, RTO, RPO, and invariants define acceptance thresholds. A system can improve over baseline yet still miss targets; it can also trade throughput for correctness or recovery.

Reports should include:
- Baseline actual.
- Candidate actual.
- Delta between both.
- Target/acceptance threshold.
- Verdict against target.
- Confidence/uncertainty and limitations.

## 3. Defining the Comparison Question Before Running

Before designing repeated runs, state the hypothesis and decision metrics upfront.

Examples:
- Does changing the circuit breaker reduce request error rates when a dependency slows down?
- Does tuning the connection pool lower p99 latency without increasing database contention?
- Does adjusting consumer concurrency reduce backlog drain time without increasing duplicate effects?
- Does the memory leak fix keep heap after GC stable across the soak window?
- Does changing the failover procedure reduce business RTO while preserving RPO?

A well-formed question identifies:
- Treatment: the change under evaluation.
- Control/baseline: the reference state.
- Primary metric: the main metric used to conclude.
- Guardrail metrics: metrics that must not degrade past thresholds.
- Workload/scenario: test conditions.
- Unit of analysis: run, journey, transaction, host, or time window.
- Acceptance threshold: required improvement or limit.

Do not pick the primary metric after inspecting results, as that invites cherry-picking a favorable metric while overlooking regressions elsewhere.

## 4. Equivalent Conditions to Control

Two runs are directly comparable only when major influencing factors are held equivalent or explicitly measured and adjusted.

### Workload

- Offered load and concurrency.
- Request mix/operation mix.
- Payload size and data shape.
- Key/tenant distribution and hot-key ratio.
- Burst, ramp-up, hold, and recovery profiles.
- Retry/cancellation behavior.
- Steady-state and fault-window durations.

### Data

- Dataset size.
- Index and partition layout.
- Data skew and cardinality.
- Cache state.
- Transaction history.
- Initial queue backlog.
- Snapshot/backup point when measuring recovery.

### Environment

- CPU/memory/storage class.
- Node count, replica count, and placement.
- Runtime/JVM/container limits.
- Kernel, network policy, and storage configuration.
- Database/broker/dependency versions.
- Background workloads and noisy neighbors.
- Region, zone, and network path.

### Measurement Method

- Identical metric definitions and query versions.
- Identical histogram buckets or raw event sources.
- Identical scrape intervals and sampling policies.
- Identical warm-up rules.
- Identical clock sources and timestamp semantics.
- Identical exclusion rules for test traffic or invalid samples.

If a factor cannot be held constant, record it and determine whether you can stratify, pair, or adjust in analysis.

## 5. Distinguishing Control, Independent, and Confounding Variables

- **Independent variable:** the change the experiment evaluates, e.g., retry policy v1 vs. v2.
- **Dependent variable:** the measured outcome, e.g., success ratio, p99 latency, or drain time.
- **Control variable:** factors held constant, e.g., dataset and concurrency.
- **Confounder:** a factor shifting alongside the treatment that could explain outcome differences.

For instance, if the candidate runs on a larger database instance than baseline, throughput gains cannot be credited solely to code changes. If the candidate runs on a warm cache while baseline ran cold, latency gains may be illusory.

### Recording Confounders

Each run should record:
- Which factors were held fixed.
- Which factors changed.
- Measured values of changed factors.
- Possible direction of impact.
- How they are handled in analysis.
- Whether conclusions remain valid given those differences.

Never mask environmental differences by calling two runs equivalent. If conditions diverged significantly, mark them non-comparable or rerun.

## 6. Choosing a Repeated-Runs Design

Runs can be structured in several ways.

### Independent Runs

Each run starts independently from identical configuration and initial state. Suitable when environments can be reset, datasets restored, or fresh workloads generated.

Strengths:
- Reduces carry-over from prior runs.
- Easier to interpret each run as a more independent replicate.
- Suits comparing two configurations on reproducible environments.

Risks:
- Environment provisioning can introduce variance.
- Incomplete resets can leave stale cache, queue, or background state.
- Two runs may still lack independence if sharing a dependency.

### Paired Runs

Each baseline/candidate pair executes under conditions matched as closely as possible, such as identical dataset snapshot, workload seed, timestamp window, or equivalent host set.

Instead of comparing two separate means alone, compute pairwise deltas:

\[
d_i = Candidate_i - Baseline_i
\]

Then analyze the distribution of \(d_i\). Pairing removes common variance across pairs, but helps only when pairing is grounded and avoids carry-over.

### Crossover Design

A single host or environment runs both treatments in swapped order across blocks. For instance, one block runs baseline then candidate; the next runs candidate then baseline. This separates treatment from host/time differences, though it requires state resets and carry-over control.

### Choosing a Design

| Design | Suitable when | Watch out for |
|---|---|---|
| Independent | Full resets are possible | Shared dependencies and environment still induce correlation |
| Paired | Matched conditions exist | Pairing must make sense; avoid carry-over |
| Crossover | Treatments can swap on the same unit | Randomize order and reset between phases |
| Blocked | Distinct environment/time groups exist | Compare within each block before aggregating |

Do not call requests inside a single run hundreds of independent replicates when they all share one host, cache, and dependency state. The unit of analysis must reflect the truly independent unit.

## 7. Randomization and Run Order

Always running baseline first and candidate second confounds treatment with time. The candidate might benefit from warm caches or suffer from rising dependency load.

You can:
- Randomize baseline/candidate order within each block.
- Interleave runs if resets and isolation allow.
- Use fixed workload seeds for paired comparisons.
- Use varying seeds across blocks to check sensitivity.
- Record the order and timing of every run.

Randomization balances unobserved factors in expectation; it does not replace controlling known variables. For systems sharing production dependencies, do not randomize faults if doing so endangers users; test in isolated environments and within authorized change windows.

## 8. Warm-Up, Steady State, and Inter-Run Resets

Warm-up alters outcomes via JIT compilation, cache population, connection establishment, autoscaling, and lazy initialization.

A protocol should specify:
1. Reset or restore initial state.
2. Start services and dependencies.
3. Execute warm-up under a defined workload.
4. Wait for stabilization per defined criteria.
5. Begin measurement window.
6. Execute workload/fault per profile.
7. Collect metrics and transaction evidence.
8. End run, archive artifacts, and clean up.
9. Verify initial state for the next run.

Do not skip warm-up for the candidate if baseline had warm-up. Do not measure warm-up as steady-state when comparing steady throughput. Conversely, if startup latency is the target, measure warm-up/startup separately.

### Carry-Over Effects

A prior run can affect the next run via:
- Caches.
- Connection pools.
- Queue backlogs.
- Database compaction/checkpoints.
- JVM heap or class loading.
- Rate limiter state.
- Circuit breaker state.
- Autoscaler history.
- Replica lag.

If complete resets are impossible, use block designs, log carry-over state, and avoid treating consecutive runs as independent.

## 9. Choosing Run Counts and Uncertainty Levels

No fixed run count fits all experiments. Run count depends on:
- Natural variability.
- Minimum practically important operational difference.
- Expected effect size.
- Desired confidence level.
- Cost and duration per run.
- Risk of the fault scenario.
- Unit of analysis and correlation level.

### Pilot Runs

A pilot can estimate variance and validate the protocol. Pilots reveal unstable workloads, broken metrics, or dirty resets. If using a pilot to estimate sample size, document it as a design phase; do not stop at the pilot count just because pilot numbers look good.

### Sample Size and Power

For simple mean comparisons, sample size can be planned from variance, minimum detectable effect, significance level, and power. However, reliability metrics are often skewed, heavy-tailed, autocorrelated, or restricted to few independent runs. Then use methods matching the distribution and data structure, such as paired analysis, run/block bootstrap, or hierarchical models.

Never increase requests inside a single run and treat them as more independent runs. That creates pseudoreplication and artificially narrow confidence intervals.

### Sequential Evaluation

Sequential designs can be used if stopping rules are pre-defined. Do not peek at p-values repeatedly and stop as soon as results turn significant without adjusting the method; that inflates false positives. If running until sufficient evidence accumulates, use proper sequential methods or an explicit sample plan.

## 10. Selecting Appropriate Descriptive Statistics

A single mean fails to describe performance or reliability adequately.

### Latency

Report:
- Median/p50.
- p90/p95/p99 or SLO percentiles.
- Histogram distributions.
- Tail behavior and timeout counts.
- Latency by route/operation/region when needed.

Percentiles must come from high-quality data. Do not average per-run p99 values and call the result overall p99; proper aggregation generally requires merged histograms/counts or raw observations combined appropriately.

### Throughput and Goodput

Report:
- Offered load.
- Admitted rate.
- Attempt throughput.
- Verified completion/goodput.
- Rejection, retry, and duplicate rates.

A candidate with higher attempt throughput yet lower goodput can be a regression.

### Resources and Soak Tests

Report:
- CPU/memory over time.
- Heap after GC or retained heap.
- Connection/worker counts.
- Queue depth and oldest age.
- Resource slopes over time.
- Restart/OOM counts.
- Distribution across hosts/instances.

For memory leaks, multi-cycle trends and retained object evidence matter more than a single RSS point.

### Recovery

Report:
- Actual RTO per run.
- RPO per transaction manifest.
- Time to first valid request.
- Business recovery time.
- Replication catch-up.
- Reconciliation completion.
- Backlog drain time.
- Missing/duplicate/unresolved transactions.

Never collapse RTO and RPO into a single reliability score.

## 11. Comparing Distributions, Not Only Means

Two configurations can share the same median yet differ in their tails. For example, a candidate has better p50 but worse p99 due to contention or retries.

Compare:
- Median and key percentiles.
- Spread/dispersion like IQR or standard deviation where appropriate.
- Tails and outliers.
- Error and timeout counts.
- Invariant violation rates.
- Between-run and within-run distributions.

### Choosing Summaries by Question

- Mean is useful when total work or expected cost matters and distributions are not overly skewed.
- Median is robust against outliers, though it can miss the tail.
- Percentiles fit latency objectives.
- Rates/proportions fit success, error, and duplicate metrics.
- Slopes fit leaks or degradation over time.
- Max/worst observed helps for hard limits, though sensitive to noise and sample size.

Always report run count and observation unit alongside summaries. Never compare percentiles if baseline and candidate use different sampling methods.

## 12. Paired Comparison and Difference Analysis

When each candidate run pairs with a baseline run in the same block, compute pairwise deltas. For instance, if lower latency is better:

\[
d_i = Candidate_i - Baseline_i
\]

Negative values indicate the candidate is faster. For metrics where higher is better, like goodput, signs reverse in interpretation.

### Example

| Block | Baseline p99 (ms) | Candidate p99 (ms) | Delta (ms) |
|---:|---:|---:|---:|
| 1 | 1,820 | 1,690 | -130 |
| 2 | 1,760 | 1,710 | -50 |
| 3 | 1,940 | 1,820 | -120 |
| 4 | 1,800 | 1,850 | +50 |
| 5 | 1,880 | 1,730 | -150 |

Delta is negative in four pairs and positive in one. This suggests improvement, yet remains inconclusive if block counts are low and variance is wide. Inspect delta distribution, uncertainty intervals, guardrails, and the minimum required improvement.

### Why Paired Designs Help

If both baseline and candidate experience a slow-dependency day together, pairwise differences can cancel out shared effects. However, if the candidate always runs after baseline on the same host without resets, pairing can suffer cache/warm-up bias. Pairing must rest on equivalent blocks and controlled ordering.

## 13. Estimating Uncertainty Intervals

A single point result does not express certainty. Confidence or uncertainty intervals show values compatible with the data and chosen method.

### Mean Difference

If deltas are independent and analytical conditions hold, a confidence interval for mean paired difference can be used. For skewed distributions or small samples, consider pair/block bootstrap or robust methods.

### Bootstrap

Bootstrap resamples observation units with replacement to estimate a statistic's distribution. In paired designs, resample intact pairs; never split baseline and candidate, which breaks the pairing relationship.

For autocorrelated data, do not resample individual requests independently. Resample by run, block, or time block matching the dependence structure.

### Confidence Intervals Are Not Probabilities of Target Truth

A 95% confidence interval does not mean a 95% probability that a fixed parameter lies in the interval under simple frequentist interpretation. State the method, resampling unit, and assumptions. If using Bayesian intervals, state priors and models clearly.

When evidence is thin, report wide intervals and conclude insufficient certainty rather than projecting false precision through extra decimal places.

## 14. Statistical Significance vs. Operational Significance

A change can achieve statistical significance yet yield benefits too trivial to deploy. Conversely, a large operational improvement might miss significance due to low run counts.

Before running, set a **minimum practically important difference**.

Examples:
- p99 latency drops 5 ms while SLO allows 2 seconds; benefit may be negligible.
- RTO drops from 35 to 18 minutes when the target is 20 minutes; this is an important improvement that flips the verdict.
- Duplicate rate drops from 0.01% to 0 yet evidence of one invariant violation remains; average rates alone cannot decide.
- Goodput rises 10% while error rate and data mismatches also rise; candidate may be unacceptable.

### Guardrail Metrics

A change is good only if the primary metric improves while guardrails stay within limits:
- Correctness/invariants.
- Durability/RPO.
- Error ratio.
- Tail latency.
- Resource saturation.
- Queue oldest age.
- Recovery time.
- Security/authorization behavior.

Never trade correctness for throughput unless the contract explicitly permits it.

## 15. Analyzing Outliers and Anomalous Runs

An outlier can be:
- Measurement noise.
- A run affected by external workloads.
- A genuine candidate defect.
- An environmental fault.
- A rare yet critical failure mode.

Never delete an outlier automatically simply because it looks bad. Before excluding:
1. Check whether an exclusion rule was pre-defined.
2. Inspect logs/traces and environment telemetry.
3. Determine whether the run violated the protocol.
4. Separate external interference from system-owned failure modes.
5. Document reasons and impact of keeping vs. excluding.
6. Report results both with and without excluded runs if decisions are debatable.

If a run failed because the candidate caused an OOM, crash, or data loss, that is not an outlier to discard; it is a primary result that must remain in the evaluation.

### Robust Summaries

When distributions are heavy-tailed, use median, IQR, trimmed mean, or suitable robust methods. Never use robust statistics to hide a hard failure. Report crash counts, data loss, invariant violations, and worst observed outcomes separately.

## 16. Controlling Drift and Environmental Changes

A baseline saved weeks ago may no longer be equivalent due to:
- Hardware or instance family changes.
- Database statistics and dataset growth.
- Dependency version upgrades.
- Traffic mix shifts.
- Network path or region topology changes.
- Runtime/OS updates.
- Feature flags or config drift.
- Growing tenant counts and hot keys.

### Baseline Refresh

When drift occurs:
- Identify what changed and when.
- Assess impact on metrics.
- Create a new baseline if necessary.
- Maintain linkage between old and new baselines.
- Do not overwrite history.
- Run a bridge experiment if comparing across two environments.
- Clearly state the scope to which conclusions apply.

A new baseline does not erase past results; it creates a new reference point for the new configuration/environment.

## 17. Multiple Metrics and Multiple Comparisons

Reliability tests often measure dozens of metrics. Inspecting enough metrics guarantees a few will appear different purely by chance.

Mitigations:
- Pick the primary metric first.
- Pick a small set of meaningful guardrails.
- Label exploratory metrics separately.
- Apply multiple-comparison adjustments when making multiple confirmatory claims.
- Never cherry-pick favorable metrics after viewing data.
- Report all important metrics, including unfavorable results.

If a metric is a hard invariant, do not wait for statistical significance to address a confirmed violation. One acknowledged data loss is a critical finding even if observed once.

## 18. Comparing Reliability by Metric Type

### Error Rates and Success Ratios

A rate is failed events divided by eligible events. Define denominators, logical operations, retries, and proportion confidence intervals. When failures are rare, required sample sizes are large; zero observed failures does not prove zero failure probability.

### Latency Percentiles

Tail latency requires accurate histograms or raw observations. Compare percentiles across runs by keeping buckets, windows, and workloads identical. Do not average per-run p99s to derive overall p99.

### Time-to-Recovery

RTO typically yields one value per run/scenario. Compare distributions across runs and report worst observed. If recovery did not finish within the observation span, it is a censored observation or deadline failure—do not drop it from the sample.

### Time-to-Failure/Soak

In long-running tests, some runs may finish without encountering a failure. These are censored data. Do not treat maximum runtime as failure time. Use survival analysis if the question is survival probability over time; document censoring and assumptions.

### Data Correctness

Key invariants are typically hard constraints. Report violation counts and transaction-level evidence; do not compare only average rates. One severe data error can determine the verdict even when other metrics improve.

## 19. Building a Reproducible Repeated-Run Protocol

A protocol should record:
- Objectives and hypotheses.
- Baseline/candidate builds and configs.
- Workload seed/profile.
- Dataset snapshot and reset method.
- Topology and dependency state.
- Warm-up/steady-state durations.
- Block/run counts and treatment ordering.
- Fault injection timing.
- Primary/guardrail metrics.
- Metric query/version.
- Stop conditions.
- Outlier and missing-data handling rules.
- Analysis methods and acceptance criteria.

### Example Protocol

~~~yaml
experiment_id: REL-REPEAT-BASELINE-01
question: Does the candidate retry policy improve goodput without increasing duplicates?
design: paired_blocks
blocks_planned: 8
treatments:
  - baseline
  - candidate
workload:
  profile: steady_plus_dependency_delay
  seed_per_block: recorded
  offered_rate: fixed
controls:
  dataset_snapshot: snapshot-2026-12-01
  topology: 3-zone-test
  dependency_version: pinned
  warmup_minutes: 10
measurement:
  primary: verified_goodput
  guardrails:
    - duplicate_effect_count
    - p99_latency
    - queue_oldest_age
analysis:
  unit: block
  paired_delta: candidate_minus_baseline
  report: median_mean_interval_and_all_runs
~~~

Values are illustrative; real protocols must be tailored to the system and risk level.

## 20. Practical Example: Comparing Two Retry Policies

An event-processing service compares an old retry policy against a candidate. The goal is increasing goodput during slow dependencies without creating duplicate side effects.

### Design

- Select paired blocks.
- Each block uses the same dataset snapshot and workload seed.
- Run baseline and candidate in randomized order.
- Reset queue and service state per protocol.
- Keep warm-up identical.
- Hold dependency fault profile fixed.
- Measure verified goodput, duplicate count, p99 latency, and oldest queue age.
- Repeat for all planned blocks.

### Illustrative Results

| Block | Baseline goodput (ops/s) | Candidate goodput (ops/s) | Delta |
|---:|---:|---:|---:|
| 1 | 420 | 455 | +35 |
| 2 | 405 | 438 | +33 |
| 3 | 430 | 442 | +12 |
| 4 | 398 | 425 | +27 |
| 5 | 415 | 449 | +34 |
| 6 | 410 | 430 | +20 |
| 7 | 425 | 452 | +27 |
| 8 | 402 | 436 | +34 |

The candidate achieved higher goodput in all eight blocks. Yet conclusions remain incomplete until verifying:
- Is duplicate effect count zero per the invariant?
- Does p99 latency stay within guardrail?
- Did queue oldest age decrease?
- Did error ratios or unresolved operations increase?
- Were runs truly equivalent and free of interference?
- Does the paired delta uncertainty interval exclude negligible improvements?

If goodput rises while duplicates appear, the candidate fails reliability objectives even though the primary metric improved.

### Conditional Conclusion

You can conclude the candidate improves goodput under the tested workload and dependency scenario if:
- Paired comparison shows a consistent increase.
- Uncertainty intervals and practical thresholds support the conclusion.
- Guardrails and invariants all pass.
- No runs were excluded without reason.
- Builds/configs and conditions are traceable.

Do not generalize results to all workloads or production topologies unless those conditions have been tested.

## 21. Reporting Baseline vs. Candidate Results

A report can follow this structure:

| Metric | Baseline | Candidate | Delta | Target/guardrail | Verdict |
|---|---:|---:|---:|---:|---|
| Verified goodput | 413 ops/s | 441 ops/s | +28 ops/s | >= 430 ops/s | Candidate passes |
| p99 latency | 1.8 s | 1.9 s | +0.1 s | <= 2.0 s | Passes but worse |
| Duplicate effect | 0 | 0 | 0 | 0 | Passes |
| Oldest queue age | 14 minutes | 9 minutes | -5 minutes | <= 10 minutes | Candidate passes |
| RTO | 18 minutes | 17 minutes | -1 minute | <= 20 minutes | Passes |

Numbers are illustrative. Real reports must add:
- Run/block count.
- Unit of analysis.
- Mean/median/percentiles and spread.
- Uncertainty intervals.
- Run order and randomization.
- Outliers/exclusions.
- Environment drift.
- Evidence links/IDs.
- Extrapolation limits.

### Concise Conclusion

A solid conclusion states:
1. Question and scope.
2. Equivalent conditions maintained.
3. Run count and comparison method.
4. Primary metric and guardrails.
5. Magnitude of change with uncertainty intervals.
6. Verdict against targets.
7. Limitations and untested scenarios.

Never write only "candidate is 7% faster." Specify under which workload, which metric, how many runs, and any regressions.

## 22. Common Mistakes

**Comparing one baseline run against one candidate run.** Cannot estimate variance. Replicate per protocol.

**Treating requests inside one run as independent runs.** They share host, cache, and dependency state. Choose the right unit of analysis.

**Matching only workload rate while ignoring request mix.** Two runs at equal RPS can carry vastly different processing costs. Hold or record the mix.

**Failing to reset caches/queues.** Carry-over skews results. Standardize initial state or use block designs.

**Always running baseline before candidate.** Order is confounded with treatment. Randomize or counterbalance.

**Comparing an old baseline with a new environment without noting drift.** Differences cannot be attributed to code. Refresh/bridge baselines.

**Using means for tail latency.** Means can hide p99 regressions. Report percentiles/histograms.

**Averaging per-run p99s.** Does not equal overall p99. Merge histograms/raw observations properly.

**Deleting unfavorable outliers.** May delete critical failure modes. Exclude only per pre-defined rules and report transparently.

**Stopping runs once p-value crosses threshold.** Inflates false positives without sequential design. Lock the sample plan.

**Reporting only statistical significance.** Changes may lack operational value. Set practical thresholds.

**Ignoring guardrails.** Higher goodput with worse duplicates or RPO is still a regression. Verify invariants.

**Concluding zero failures means zero risk.** Finite samples do not prove zero probability. Report limits and exposure.

**Failing to retain per-run evidence.** Prevents outlier investigation or reproduction. Store separate Run IDs and artifacts.

## 23. Checklist for Comparing Multiple Runs Against a Baseline

### Before Running

- [ ] Question, hypothesis, and primary metric locked.
- [ ] Baseline includes build/config/topology/dataset/workload metadata.
- [ ] Candidate differs only in intentionally changed factors.
- [ ] Workload profile, request mix, and seed defined.
- [ ] Dataset snapshot and reset method defined.
- [ ] Warm-up, steady-state, and fault timing match.
- [ ] Unit of analysis and run/block count defined.
- [ ] Paired/independent/crossover design chosen with justification.
- [ ] Run order randomized/counterbalanced where appropriate.
- [ ] Primary, guardrails, and practical thresholds locked.
- [ ] Metric queries, sampling, and outlier rules versioned.

### During Execution

- [ ] Every run has a separate Run ID and artifacts.
- [ ] Effective config and environment state recorded.
- [ ] Actual workload matches profile.
- [ ] Warm-up and measurement windows follow protocol.
- [ ] Faults triggered on the same timeline.
- [ ] Dependency interference and drift logged.
- [ ] Missing samples, restarts, timeouts, and protocol violations stored.
- [ ] Acceptance criteria unchanged mid-flight.

### After Running

- [ ] Invalid runs classified with reasons.
- [ ] Baseline/candidate compared at the right unit of analysis.
- [ ] Paired deltas calculated when using paired designs.
- [ ] Distributions, spread, and uncertainty intervals reported.
- [ ] Percentiles aggregated properly from histograms/raw data.
- [ ] Primary metric and all guardrails evaluated.
- [ ] SLIs/SLOs, RTO/RPO, and data invariants reconciled.
- [ ] Statistical significance and practical significance distinguished.
- [ ] Environment drift and extrapolation limits disclosed.
- [ ] Evidence sufficient to reproduce and audit individual runs.

Comparing multiple runs against a baseline under equivalent conditions separates real improvements from noise, carry-over, and environmental shifts. When baselines are versioned, workloads and initial states are controlled, repeated runs follow appropriate designs, distributions and uncertainty are fully reported, and correctness/RTO/RPO guardrails hold, teams can reach trustworthy and reproducible reliability conclusions.
