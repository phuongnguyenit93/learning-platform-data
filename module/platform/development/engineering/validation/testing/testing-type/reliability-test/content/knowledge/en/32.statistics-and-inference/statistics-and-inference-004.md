# Assumptions to Verify Before Using Probabilistic Models

Probabilistic models help teams quantify what can happen during reliability testing: the probability of a request failing, the number of errors appearing in a window, waiting time until the next failure, or the chance of recovering within RTO limits. However, calculated results are only meaningful when the model accurately reflects how the data was generated. If assumptions about the trial unit, independence, distribution, load, or recording method are wrong, a precise-looking number can still lead to the wrong decision.

Reliability testing often involves data correlated over time, across nodes, by tenant, or by incident waves. Requests within the same run are not necessarily independent trials. Load, version, topology, and dependencies may also change during measurement. Therefore, before applying binomial, Poisson, exponential, normal, Weibull, or other models, describe the data-generating process and verify the corresponding assumptions.

This lesson belongs to the **Statistics and Inference** chapter of the **reliability testing** module. The goal is to properly define the question and unit of analysis, identify probabilistic model assumptions, verify them via data and design, and interpret results alongside limitations aligned with SLIs/SLOs, RTO/RPO, and operational risk.

## 1. Start from the Question and Data-Generating Process

Do not pick a distribution first and then search for data to fit it. Start with the question to answer and how observations are generated.

Examples:

- "What is the request error rate during peak hours?" requires defining which requests belong in the denominator, which time range applies, and which errors are counted.
- "What is the probability that a failover exceeds RTO?" requires defining an independent failover or corresponding condition cluster, along with how aborted runs are handled.
- "Is the number of timeouts per minute rising abnormally?" requires defining 1-minute windows, traffic exposure, and whether the error rate is stable within each window.
- "How long until the next process crash?" requires defining the start of monitoring, the crash event, and observations without a crash when the test ends.

Before modeling, explicitly write down:

1. **Population:** the system, request types, tenants, nodes, regions, or operating ranges the conclusion targets.
2. **Sample:** the data actually collected and how it was selected.
3. **Unit of analysis:** request, transaction, run, failover event, node-hour, or time window.
4. **Outcome:** the variable measured, e.g., success/failure, latency, error count, or recovery time.
5. **Exposure:** request count, running time, node count, or event opportunities.
6. **Observation window:** start time, end time, and window segmentation.
7. **Estimand:** probability, proportion, mean, quantile, hazard, or events per unit time.
8. **Decision threshold:** SLO, RTO, RPO, or risk level used to evaluate results.

The unit of analysis is especially critical. One failover can produce 20,000 requests, yet those 20,000 requests all experience one shared event. If the question is the probability of failover exceeding RTO, the unit closer to the question is the failover event, not each individual request.

## 2. Checking Independence of Observations

Many basic models assume independent observations. Two observations are independent when knowing the outcome of one does not alter the probability or distribution of the other under the model being examined.

In real systems, observations frequently have dependencies:

- Requests in the same minute suffer the same overload wave.
- Many requests call the same slow database.
- Consecutive runs share caches, queues, connection pools, or cluster state.
- Multiple nodes in a zone suffer the same network outage.
- A retry is triggered by a prior timeout.
- A leader fault causes errors across multiple followers or transactions.
- A tenant with a distinctive workload causes that tenant's requests to correlate.

If dependent observations are treated as independent, standard errors are usually underestimated and confidence intervals can be artificially narrow. Reported confidence will appear stronger than the actual evidence.

### 2.1. Clustering Dependence

Suppose a run has 1,000 requests. When a dependency is cut during that run, 300 requests fail and 700 succeed. Another run without a fault has almost all requests succeed.

If the question is the request error rate under that fault condition, you can analyze at the request level while accounting for requests within the same run sharing a state. If the question is the probability that a run is severely impacted, use the run as the unit of analysis.

Approaches:
- Aggregate metrics per run or per block before comparing.
- Use cluster-robust standard errors or hierarchical models when appropriate.
- Bootstrap by run/cluster rather than resampling individual requests independently.
- Use generalized estimating equations or mixed-effects models when repeated structures and sufficient data exist.
- Design more independent runs rather than just adding requests inside one run.

Complex models are unnecessary if the goal is only to describe a single run. However, avoid making request-level inferential claims when the data actually contains only a few independent experimental units.

### 2.2. Temporal Autocorrelation

Metrics this minute often relate to the next minute. Queue backlog, memory, CPU, latency, and replication lag can carry state over from previous windows. This is temporal autocorrelation.

Signs:
- Metric series rises/falls slowly instead of fluctuating randomly around a baseline.
- An error wave spans multiple windows.
- Consecutive points have closer values than distant points.
- Model residuals or errors retain temporal patterns.

Checks can include time-series plots, autocorrelation functions (ACF), partial autocorrelation, or residual checks over time. If autocorrelation exists, do not mechanically apply standard-error formulas meant for independent samples. Time-series models, block bootstrap, or window/episode-based analysis may be used.

### 2.3. When Can Observations Be Treated as Nearly Independent?

Only assume independence when the design creates sufficiently separated trials or when residual dependence does not materially affect the objective. For instance, runs with reset state, spread across time and more independent failure domains, can be closer to independent than consecutive requests within one run.

However, resets do not automatically guarantee independence. Runs may still share a deployment, a cloud provider, or a regional outage. Record shared factors and choose the right unit of analysis.

## 3. Checking Homogeneity and Stability Over Time

Some models assume each observation comes from the same distribution or has a constant event probability. This may be reasonable within a stable operating window, but fails when workload, version, or topology changes.

Changes that can alter distributions:
- Traffic shifts from normal load to peak.
- Operation mix shifts from reads to writes.
- Deployments change code or configuration.
- Autoscaling alters replica counts and load distribution.
- A zone drops out or the database changes primary.
- Cache transitions from cold to warm.
- Dependencies change quotas or latency.
- Batch jobs, backups, or maintenance begin.
- Dataset grows or key distribution shifts.

This is **non-stationarity** or **distribution shift**. Pooling distinct phases into a single sample can produce a result representative of none of those phases.

### 3.1. Checking Stationarity Relative to the Question

Stationarity is not required for every model. For a homogeneous Poisson model, event rate is typically assumed constant within the window; for latency models, the distribution may vary with load. Specify the model's exact assumptions instead of asking broadly whether data is "stable."

Checks:
- Plot metrics over time and annotate deployments, faults, and load changes.
- Compare mean, median, variance, and percentiles across windows.
- Compare arrival rate and operation mix.
- Check for change points or step changes.
- Stratify by version, zone, tenant, load level, or dependency state.
- Check whether residuals show trends or cyclical structure.

If the distribution shifts for a reason, analyze regimes separately or include explanatory variables in the model. Do not force data into a single homogeneous distribution merely to report one summary number.

### 3.2. Distinguishing Probability Shifts from Exposure Changes

An increase in error counts does not necessarily mean error probability increased. If traffic doubles, error counts may rise even if the error rate stays unchanged.

Example:
- Window A has 100,000 requests and 100 errors: 0.1% error rate.
- Window B has 200,000 requests and 200 errors: error rate is still 0.1%.

Errors doubled, yet error rate per request did not change. Thus, count models need proper exposure (request count or uptime), while probability models need the proper denominator.

## 4. Checking Assumptions of Bernoulli and Binomial Models

The Bernoulli model describes a single trial with two outcomes, usually coded success/failure. The binomial distribution describes the count of successes or failures across a fixed number of trials.

With X as the number of failures in n trials, the basic binomial model takes the form:

\[
X \sim \operatorname{Binomial}(n,p)
\]

Key assumptions:

1. Number of trials n is fixed/defined.
2. Each trial has two states per the outcome definition.
3. Failure probability p is identical across trials in the model.
4. Trials are independent.
5. Outcomes are recorded consistently and the denominator is complete.

Reliability example: counting request timeouts in 10,000 requests. A binomial model may fit if each request is a trial with the same timeout probability and conditional independence. If 10,000 requests are sent during a database outage, failure probability varies over time and requests depend on the same event; basic assumptions may fail.

### 4.1. Signs of Binomial Assumption Violations

- Error rates differ sharply across nodes, zones, or tenants.
- Requests within the same window correlate.
- Error rates change with load or over time.
- Multiple request types have different failure probabilities.
- Retried requests are counted as new trials without definition.
- Canceled requests or missing telemetry make the denominator incomplete.

Remedies:
- Stratify by request type or load condition.
- Model error probability with covariates such as load, version, and zone.
- Use beta-binomial or hierarchical models when overdispersion and group structure exist.
- Use logistic regression when outcomes are binary and explanatory variables are needed.
- Analyze by run/cluster when errors share a common event.

Do not treat beta-binomial or logistic regression as automatic fixes for every problem. They still carry their own assumptions and require sufficient data.

## 5. Checking Assumptions of the Poisson Model

The Poisson distribution is commonly used to model event counts over a fixed time period or exposure:

\[
X \sim \operatorname{Poisson}(\lambda t)
\]

Where lambda is the event rate per unit exposure and t is the window length or corresponding exposure level.

A homogeneous Poisson model generally relies on these assumptions:
- Events occur independently across non-overlapping intervals (independent increments).
- Average rate lambda is constant within the window under consideration.
- The probability of more than one event in a very tiny interval is negligible in the model limit.
- Event recording neither omits nor double-counts events.

For instance, daily process crashes may be modeled as Poisson if the system is relatively stable and crashes occur at a near-constant rate per exposure. However, if crashes spike during peak hours, after deployments, or as memory approaches limits, a single constant rate may be inappropriate.

### 5.1. Checking Overdispersion and Underdispersion

For an ideal Poisson distribution, the mean and variance of counts are equal:

\[
E[X] = \operatorname{Var}(X) = \lambda t
\]

If variance substantially exceeds the mean, **overdispersion** may exist due to clustering, shifting rates, heterogeneous groups, or incident bursts. If variance is smaller than the mean, **underdispersion** may exist due to event caps, inspection schedules, or throttling mechanisms.

You can start by splitting data into windows of equivalent exposure, computing mean/variance, and inspecting residuals. This is a preliminary diagnostic, not sole proof. If overdispersion exists, consider negative binomial, Poisson regression with explanatory variables, or hierarchical models. If the rate varies over time, model lambda over time or split into meaningful regimes.

### 5.2. Error Counts Must Be Normalized by Exposure

Comparing 5 errors in one hour to 5 errors in 10,000 requests is meaningless without knowing exposure. Choose appropriate exposure:
- Request or transaction count.
- Node-hours or instance-hours.
- Database query count.
- Message processing attempts.
- Number of failovers executed.

State rates clearly, such as errors per million requests or crashes per thousand node-hours. Do not vary exposure across groups without accounting for it in the model.

## 6. Checking Assumptions of the Exponential Distribution and Hazard

The exponential distribution typically describes waiting time until the next event in a homogeneous Poisson process. A key property is **memorylessness**: in an ideal model, the probability of an event occurring in the next interval does not depend on time already elapsed.

Survival function and hazard of the exponential distribution:

\[
S(t)=e^{-\lambda t}, \qquad h(t)=\lambda
\]

Constant hazard over time is a strong assumption. In reliability, it may not hold when:
- Devices or processes have failure risk increasing with age.
- Memory leaks make crash risk grow gradually with runtime.
- After deployment, errors cluster during startup.
- A component has high failure risk during burn-in and then stabilizes.
- A dependency degrades over load cycles.

If hazard changes over time, Weibull or other survival models may fit better. Weibull allows hazard to increase, decrease, or stay constant depending on the shape parameter; however, check fit rather than choosing it solely because the distribution name is popular.

### 6.1. Censored Data

In a test ending after 100 hours, some processes may not have crashed yet. We know they survived at least 100 hours, but do not know the eventual time to crash. This is **right-censoring**.

Do not discard un-crashed processes and average only the times of crashed processes. That introduces survivorship bias and usually distorts lifetime estimates.

Survival analysis can handle right-censored observations if censoring assumptions hold. Record:
- Observation start time.
- Failure timestamp or observation end time.
- Event/censored status.
- Reason observation stopped.
- Factors potentially related to both censoring and failure.

If a test is halted because the system overloaded, stopping may be directly tied to the risk being measured; it cannot be treated as random censoring without analysis.

## 7. Checking Assumptions of the Normal Distribution

The normal distribution is often used for errors, means, or certain continuous variables. Do not assume latency, recovery times, or queue sizes are normally distributed by default.

Latency is typically:
- Non-negative.
- Right-skewed.
- Heavy-tailed.
- Multimodal due to cache hits/misses or multiple request types.
- Spiky due to GC, retries, or dependencies.

Thus, latency histograms may not fit a normal distribution. Means and standard deviations can be dominated by outliers, whereas p95/p99 reflect tail latency experience.

### 7.1. When Is the Central Limit Theorem Useful?

The Central Limit Theorem (CLT) states that under certain conditions, the sampling distribution of the mean approaches normality as sample size grows sufficiently large. It does not say the underlying data must be normal, nor does it fix strong dependence or unrepresentative samples.

If observations have very heavy tails, dependence, or infinite variance, standard CLT conditions may fail. Check independent units and sampling structure before relying on normal approximations.

### 7.2. Choosing Robust Statistics

For right-skewed latency or restore times, you can report:
- Median and percentiles.
- Interquartile range (IQR).
- p95/p99 per run.
- Bootstrap confidence intervals matched to the sampling unit.
- Log transformations when modeling and interpretation allow.

Do not log-transform and then directly interpret coefficients as absolute shifts. Convert results back to the appropriate scale and explain clearly.

## 8. Checking Sampling and Representativeness

A model can be mathematically sound while the sample is unrepresentative of the population. For instance, testing only one region, one large tenant, or one request type and generalizing to the whole system.

Common biases:

- **Selection bias:** samples are selected in ways related to the outcome.
- **Survivorship bias:** retaining only nodes/runs alive at test end, omitting early failures.
- **Convenience sampling:** picking requests or time periods that are easy to capture.
- **Coverage bias:** missing tenant groups, zones, request types, or failure modes.
- **Instrumentation bias:** certain errors are unrecorded or logs are lost on process crash.
- **Reporting bias:** reporting only successful runs or cherry-picking favorable windows.

Define the target population for the conclusions and verify the sample covers key groups. If production traffic is distributed across tenants, regions, and endpoints, test workloads should reflect those groups or explicitly disclose uncovered scope.

### 8.1. Stratified Sampling

When subgroups have different error probabilities, stratify by:
- Normal/peak/near-limit load.
- Region or availability zone.
- Endpoint/operation type.
- Version/configuration.
- Tenant class or workload class.
- Dependency state.

Then report each stratum and aggregate using weights matching the target population distribution. Do not take a simple unweighted average across strata if actual traffic proportions differ.

## 9. Checking Missing Data, Measurement Errors, and Outcome Definitions

Missing data may not be random. Process crashes can drop final logs; overloaded collectors can drop metrics right when the system is worst off; timed-out requests may fail to emit completion events.

Distinguish between:
- **Missing completely at random:** missingness is unrelated to observed variables or outcomes.
- **Missing at random conditional on observed data:** missingness can be explained by observed variables.
- **Missing not at random:** probability of missingness depends on the unobserved value itself or the failure event.

If logs drop more often during process crashes, analyzing only surviving logs underestimates failures. Reconcile against independent sources such as broker delivery records, database audits, client-side probes, or platform events.

Outcome definitions must also be clear:
- Are timeouts counted as failures?
- Are client cancellations within reliability scope?
- Is a successful retry counted as a successful request, or is the failed first attempt also recorded?
- How is a transaction that creates two side effects while returning success counted?
- Is a failover aborted by a stop condition counted as a failed run?

Do not alter definitions across windows or versions without documenting it.

## 10. Checking Measurement and Instrumentation Assumptions

A probabilistic model is only as good as the measurements capturing the events.

Points to verify:
- Timestamps use consistent UTC/offsets and clocks are properly synchronized.
- Latency is measured via monotonic clocks within the same clock domain.
- Metric histograms have sufficiently granular buckets for tail latency.
- Counters do not reset or wrap without handling.
- Trace sampling rates do not shift unexpectedly with error states.
- Logs carry Run ID, request ID, and failure-domain labels.
- Retries are not counted as original requests or vice versa.
- Denominators include the exact opportunities for the outcome to occur.
- Dropped metrics or scrape failures are flagged.

If instrumentation changes between versions, trends may reflect measurement changes rather than reliability changes. Version metric definitions and dashboard queries.

## 11. Checking Confounding and Explanatory Variables

A confounder is a variable associated with both the test condition and the outcome that can distort the observed relationship.

For example, a team compares version A run under normal morning load against version B run under peak afternoon load. B's error rate is higher, yet the difference may stem from load rather than version.

Common confounders:
- Arrival rate and concurrency.
- Operation mix and payloads.
- Warm/cold cache state.
- Replica counts and autoscaling.
- Region, host type, and network path.
- Database size, indexes, and replication lag.
- Background jobs, backups, and maintenance.
- Dependency versions/quotas.
- Time of day and traffic seasonality.

Ways to reduce confounding:
1. Design A/B runs under identical conditions or equivalent blocks.
2. Randomize run order where possible.
3. Hold load, data, and topology fixed if they are not test variables.
4. Record explanatory variables in the run manifest.
5. Stratify or adjust within models if sufficient data exists.
6. Run sensitivity analyses to see whether conclusions shift when assumptions change.

Statistical adjustment cannot fully compensate for critical unmeasured variables. If workload or dependency state data is missing, state the limitation rather than asserting causality.

## 12. Checking Assumptions on Retries, Duplicates, and Dependent Events

Reliability tests often involve retries, redeliveries, and recoveries. Subsequent attempts can be triggered by prior failures, so they cannot be treated as independent events.

Examples:
- A request timeout generates two retries.
- Each retry also times out and creates more requests.
- A message is redelivered after a worker crash.
- A transaction is resent by the client due to a lost response.
- A node restart triggers extra health checks and reconnect traffic.

Counting every attempt as an independent request can inflate error rates or distort denominators. Record both:
- Logical operation ID.
- Attempt number.
- Retry reason.
- Original request/transaction ID.
- Final outcome of the logical operation.
- Whether side effects committed.

Analyze attempt-level reliability and logical-operation reliability separately. For example, 3 failed attempts followed by a successful 4th attempt is four attempts with three failures, yet one logical operation that ultimately completed. The two metrics answer different questions.

## 13. How to Verify Assumptions with Data

No single test proves every assumption. Combine system knowledge, experimental design, charts, and statistical diagnostics.

| Assumption | Verification method | Warning signs | Remedy |
|---|---|---|---|
| Independence | Inspect run design, ACF, cluster patterns | Errors cluster by run/zone/time | Cluster analysis, blocking, or dependence models |
| Same probability/distribution | Compare by version, load, tenant, zone | Error rate/latency differs sharply across groups | Stratify or add covariates |
| Constant rate | Plot count/rate by window | Trends, seasonality, change points | Time-varying Poisson regression or split regimes |
| Poisson mean≈variance | Compare mean/variance, residuals | Overdispersion/underdispersion | Negative binomial or appropriate model |
| Normality | Histogram, Q-Q plot, residuals | Skew, heavy tail, multimodality | Robust statistics or different distribution |
| Proper censoring | Inspect reason tracking ended | Stopping test due to failure itself | Survival models and censoring analysis |
| Representative sample | Compare sample to traffic/population | Missing key tenants/regions/endpoints | Stratified sampling, state scope |
| Complete measurement | Reconcile logs, clients, brokers, databases | Lost events on crash/overload | Independent audit sources, flag missing data |

Statistical tests can help detect deviations, but a large p-value does not prove an assumption holds. With small samples, tests may lack power. Combine visual diagnostics, understanding of the data-generating mechanism, and judgment of whether deviations affect conclusions.

## 14. Example: Should You Use a Binomial Model for Error Rate?

A team sends 100,000 requests through a service and observes 500 errors, a 0.5% error rate. The team wants to compute a confidence interval for the error probability.

Before applying a binomial model, ask:

1. Are the 100,000 requests of the same type and under the same load conditions?
2. Are requests independent, or did they share a few dependency outage waves?
3. Are retried requests counted as separate attempts?
4. Were logs lost during process crashes or timeouts?
5. Did the error rate shift across time windows?
6. Are there multiple tenants or zones with different error rates?
7. Do conclusions target requests in this profile or all production requests?

Suppose the 500 errors concentrated within three outage waves while other times had near-zero errors. A binomial model with a fixed p and independence will underestimate variability and give an overly narrow confidence interval. You can analyze by outage episode, load window, or run; model by time and dependency state; or use cluster-aware methods.

If the 500 errors were scattered across more independent requests, within the same profile and without major shifts, a binomial model may be a reasonable approximation. Even then, report the denominator, time span, error definition, and workload scope.

## 15. Example: Using Poisson for Crash Counts

A cluster of 20 nodes is observed for 30 days. The team records 6 process crashes and wants to report the crash rate.

If every node ran for the full 30 days, exposure is 600 node-days. The observed rate is 6/600 = 0.01 crashes/node-day. Before applying Poisson, check:
- Do the nodes have the same type, configuration, and workload?
- Did crashes concentrate on one node or one deployment?
- Did one crash trigger others via a restart loop?
- Did nodes have differing downtimes?
- Were all crash events fully recorded?
- Were there version or load changes during the 30 days?

If all 6 crashes happened during a single deployment wave, constant-rate and independent-increment assumptions may fail. Analyze by version/deployment or episode. If exposure differs, use actual node-time instead of multiplying calendar days by nominal node counts.

## 16. When Assumptions Fail: Choosing How to Respond

Not every assumption violation forces abandoning a model. The degree of impact depends on the question and decision purpose.

Options:
- **Redefine the unit:** switch from request to run, episode, node-hour, or logical operation.
- **Stratify:** analyze normal/peak, version, zone, tenant, or dependency states separately.
- **Add covariates:** include load, version, topology, or time in the model.
- **Use clustered methods:** adjust dependence by run/host/zone.
- **Model time variation:** use time-varying rates, survival models, or time series.
- **Use robust/non-parametric methods:** when distributions are skewed or contain valid outliers.
- **Collect better data:** add exposure, audits, timestamps, run IDs, or instrumentation.
- **Limit the claim:** narrow conclusions strictly to the observed workload and time period.

Never select a model merely because it produces a flattering confidence interval or a passing verdict. The goal is honest uncertainty quantification to support reliability decisions.

## 17. Pre-Analysis Assumption Checklist Template

~~~yaml
analysis_id: REL-STAT-ASSUMPTIONS-004
question: Estimate request failure probability under peak workload

target:
  population: peak-workload requests for checkout journey
  sample_window: "2026-12-10T02:00:00Z/2026-12-10T04:00:00Z"
  unit_of_analysis: logical_request
  outcome: failed_or_timed_out
  denominator: eligible_logical_requests
  exposure: request_count

candidate_model:
  family: binomial
  parameter: failure_probability

assumptions:
  binary_outcome:
    checked: true
    evidence: "Success/failure mapping reviewed"
  independent_units:
    checked: false
    evidence: "Requests may cluster within outage episodes"
  common_probability:
    checked: false
    evidence: "Need stratification by zone and dependency state"
  stable_workload:
    checked: true
    evidence: "Arrival rate and operation mix monitored"
  complete_measurement:
    checked: false
    evidence: "Client and server timeout events not fully reconciled"

diagnostics:
  time_series_review: pending
  autocorrelation_review: pending
  cluster_review: pending
  denominator_reconciliation: pending
  sensitivity_analysis: pending

decision:
  model_approved: false
  limitations:
    - "Do not treat attempts as independent logical requests"
    - "Reconcile missing client timeout records"
  next_action: "Stratify by outage episode and verify event completeness"
~~~

This is an assumption-management template, not an automated execution config. Mark checked: true only when concrete evidence exists. If unverified, keep pending/false and record limitations.

## 18. Common Mistakes

- **Picking the distribution before the question:** model mismatches the unit of analysis or data-generating process.
- **Treating all requests as independent:** ignoring clustering by run, zone, dependency, and time.
- **Mixing normal and peak:** differing failure probabilities by workload get masked in one aggregate rate.
- **Using Poisson when rate varies sharply:** counts and prediction intervals no longer fit.
- **Using exponential for every time to failure:** hazard may rise with age or shift by version.
- **Assuming latency is normal:** right-skewed distributions and tail latency are mischaracterized.
- **Ignoring right-censoring:** analyzing only crashed processes while omitting processes still running at test end.
- **Ignoring missing data on crashes:** logs may be lost during the most severe failures.
- **Counting retries as new logical requests:** distorts both the denominator and error rate meaning.
- **Relying on p-values to prove assumptions:** failing to reject an assumption does not mean it is true.
- **Increasing requests in one run to substitute for multiple independent runs:** does not fix cluster dependence.
- **Failing to state inference limits:** results from a single profile are extrapolated to all loads and topologies.

## 19. Checklist Before Using Probabilistic Models

- [ ] Question, population, and estimand are clearly defined.
- [ ] Unit of analysis matches the question: request, logical operation, run, episode, or node-time.
- [ ] Outcome, denominator, and exposure are defined consistently.
- [ ] Dependencies by time, run, node, zone, and dependency have been considered.
- [ ] Stability of workload, version, topology, and rate has been verified.
- [ ] Clustering, autocorrelation, and common-cause failure have been considered.
- [ ] Distributional assumptions are explicitly listed.
- [ ] Overdispersion/underdispersion checked if using count models.
- [ ] Skew, tail, and censoring checked if analyzing latency or time-to-failure.
- [ ] Sample represents the population or generalization limits are stated.
- [ ] Missing data, sampling, and instrumentation biases evaluated.
- [ ] Retries, redeliveries, and duplicates distinguished at attempt-level and logical-operation level.
- [ ] Confounders and time-varying variables recorded.
- [ ] Diagnostics use plots, residuals, and system knowledge, not just p-values.
- [ ] Sensitivity analysis or alternatives prepared when assumptions are weak.
- [ ] Conclusions tied to SLIs/SLOs, RTO/RPO, with uncertainty explicitly stated.

## 20. Key Takeaways

Probabilistic models are trustworthy only when their assumptions align with how the system generates data. Before calculating, define the population, unit of analysis, outcome, denominator, exposure, and observation window. Verify independence, identical distribution, temporal stability, representativeness, missing data, and measurement quality.

Requests within the same run, node, or outage episode are often dependent; workload and failure probabilities can vary by load, version, and topology. Pick the model for the question, verify assumptions through design and diagnostics, and adjust the unit, stratification, or method when needed. If evidence is insufficient, narrow the conclusion instead of presenting an illusory precise number.
