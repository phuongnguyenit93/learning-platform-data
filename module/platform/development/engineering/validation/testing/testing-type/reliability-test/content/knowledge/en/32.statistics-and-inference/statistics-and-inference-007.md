# Limits of Inference When a Test Records Zero Failures

A test that completes its planned duration, records zero failed requests, and detects no data corruption can be an encouraging signal. However, that outcome does not prove the system has no bugs or that its failure probability is zero. It shows only that within the scope of the workload, observation duration, failure modes, environment, and detection capability of that specific run, no failure event was recorded.

This is a critical limitation in reliability testing. Rare defects may not appear in a small sample; the workload may not have triggered the right condition; requests within the same run may be mutually dependent; or telemetry may miss errors. A "zero failures" result must therefore be accompanied by denominator, exposure, statistical assumptions, and evidence of observation quality.

This lesson belongs to the **Statistics and Inference** chapter of the **reliability testing** module, focusing on **Limits of inference when a test records zero failures**. The objective is to properly interpret zero-observed-failure results, estimate upper bounds on failure probability/frequency, determine appropriate sample sizes and test durations, and clearly state what remains unverified. Conclusions must support SLI/SLO evaluations and RTO/RPO recovery evidence without turning "no errors seen yet" into "impossible to fail."

## 1. What Does Zero Failures Mean?

Suppose a test sends 10,000 requests and none fail. Direct conclusions that can be stated are:

- Observed 10,000 requests under the declared workload and conditions.
- Zero request failures were recorded by the measurement and classification system in that sample.
- The observed error rate in the sample is 0/10,000.

Conclusions that cannot yet be stated:
- True failure probability is 0.
- All failure types are impossible.
- The system will not fail under higher load or longer duration.
- Future requests are independent and identically distributed with the tested sample.
- Measurement tools detected every possible defect.
- The SLO is proven for all environments, regions, and failure modes.

An observed rate of 0 is a descriptive sample statistic. Inferring population failure probability requires a model, a confidence level, and assumptions.

### 1.1. The Denominator Must Be Explicit

"No errors" lacks quantitative meaning without exposure. The following statements differ fundamentally:

- 0 errors in 100 requests.
- 0 errors in 1 million requests.
- 0 errors in 30 hours of continuous execution.
- 0 errors in 10,000 device-hours.
- 0 errors across 500 properly executed failover scenarios.

The right denominator depends on the question. For request reliability, logical operations may be the denominator. For component failures over time, device-hours or service-hours may be more appropriate. For failovers, the number of switchovers executed and failure domains exercised is the critical exposure.

Do not inflate the denominator merely because the system generates many internal attempts. A logical operation retried 5 times is still not 5 independent business operations.

## 2. Distinguishing Observed Error Rate from Unknown Failure Probability

Let \(p\) be the probability that an independent Bernoulli trial fails. With \(n\) trials and \(x\) observed failures, the sample failure rate is:

\[
\hat p = \frac{x}{n}
\]

When \(x=0\), we get \(\hat p=0\). Yet \(p\) is an unknown parameter of the data-generating process. A zero-failure sample can still occur when \(p\) is positive, especially if \(n\) is small or failures are rare.

Examples:
- If the true failure probability is 1%, a sample of 20 requests still has a chance of showing zero failures.
- If the true failure probability is 0.1%, substantially more requests are needed for a good chance of observing a failure.
- If requests depend on the same node or same build, increasing request count does not proportionally increase independent information.

Therefore, reports should distinguish:
- observed failure rate: error rate within the sample.
- estimated failure probability: model-based estimate.
- upper confidence bound: upper limit at the chosen confidence level.
- exposure: request count, runtime hours, node count, or trial count.
- assumptions: assumptions used for inference.

## 3. Upper Bound Under Zero Failures: Binomial Model

If each trial is an independent Bernoulli trial with identical failure probability \(p\), the probability of seeing zero failures in \(n\) trials is:

\[
P(X=0 \mid p) = (1-p)^n
\]

To compute a one-sided upper bound at confidence level \(1-\alpha\), find \(p_u\) such that the probability of observing zero failures at \(p_u\) equals \(\alpha\):

\[
(1-p_u)^n = \alpha
\]

Solving gives:

\[
p_u = 1 - \alpha^{1/n}
\]

At 95% confidence, \(\alpha=0.05\). When \(n\) is large enough and \(p\) is small, the Rule of Three approximation can be used:

\[
p_u \approx \frac{3}{n}
\]

This is an approximate one-sided 95% upper bound for failure probability in an independent, homogeneous binomial model. It is not a guarantee that failure probability stays below that limit under all conditions.

### 3.1. Example with 10,000 Zero-Failure Requests

With \(n=10{,}000\) and zero failures:

\[
p_u = 1 - 0.05^{1/10000}
\approx 0.0002995
\]

By the Rule of Three:

\[
p_u \approx \frac{3}{10000} = 0.0003
\]

You can interpret this as: under the model's assumptions, the one-sided 95% upper bound is approximately 0.03% failure per trial. Never interpret it as "failure probability is 0" or "proven errors are below 0.03% at all loads."

### 3.2. Why Is It Called a One-Sided Confidence Bound?

We are finding an upper limit for the failure parameter compatible with zero-failure data at the selected confidence level. This is a statement about repeated-sampling inference across many samples, not a posterior probability that \(p\) lies below the bound in a specific sample.

Reports should state clearly:
- Confidence level: e.g., 95%.
- Bound type: one-sided upper confidence bound.
- Model: binomial/Bernoulli.
- Valid trial count.
- Detected failure count.
- Assumptions of independence and identical distribution.

Never write "95% probability the system has no bugs"; that phrasing is statistically incorrect.

## 4. Sample Size Needed to Bound Failure Probability

To bound failure probability below \(p_0\) at confidence \(1-\alpha\) when observing zero failures, choose \(n\) such that:

\[
(1-p_0)^n \leq \alpha
\]

Which gives:

\[
n \geq \frac{\ln(\alpha)}{\ln(1-p_0)}
\]

At 95% confidence, \(\alpha=0.05\).

For example, to bound failure probability below 0.1% under an independence model:

\[
n \geq \frac{\ln(0.05)}{\ln(0.999)}
\approx 2994.2
\]

Thus at least 2,995 zero-failure trials are needed to achieve this bound under this assumption. This is a statistical sample size; it does not guarantee the test covered actual failure modes or production workloads.

### 4.1. Examples for Rarer Failure Targets

| Bound target \(p_0\) | One-sided confidence | Approximate zero-failure trials |
|---:|---:|---:|
| 1% | 95% | 299 |
| 0.1% | 95% | 2,995 |
| 0.01% | 95% | 29,956 |
| 0.001% | 95% | 299,572 |

These counts are rounded up from the binomial formula. Required sample sizes grow rapidly as the target failure rate gets smaller. For very rare failures, running only a few thousand requests is generally insufficient for tight conclusions about failure probability.

### 4.2. Sample Size Does Not Replace Test Design

One million requests on a single node, single data shape, and single failure mode do not prove reliability across all nodes, regions, dependencies, or recovery paths. Combine:
- Logical operation counts.
- Covered nodes/replicas and failure domains.
- Workload mix.
- Run duration.
- Valid fault injection counts.
- Load and configuration conditions.
- Telemetry and oracle quality.

## 5. When to Use the Poisson Model and Time Exposure

Some reliability questions are not naturally expressed as per-request failure probability. For example: "In 1,000 service-hours, how many process crashes occur?" or "What is the component failure rate per device-hour?"

If events are modeled by a Poisson process with constant rate \(\lambda\), the event count \(N(T)\) over exposure \(T\) follows:

\[
N(T) \sim \operatorname{Poisson}(\lambda T)
\]

When zero events are observed:

\[
P(N(T)=0 \mid \lambda)=e^{-\lambda T}
\]

The one-sided upper bound at confidence level \(1-\alpha\) is:

\[
\lambda_u = \frac{-\ln(\alpha)}{T}
\]

At 95%:

\[
\lambda_u \approx \frac{2.996}{T}
\]

If 0 crashes are observed in 1,000 service-hours, the 95% upper bound under this model is approximately 0.002996 crashes/service-hour.

### 5.1. Choosing the Right Exposure

Exposure \(T\) must carry explicit units:
- Service-hours.
- Node-hours.
- Device-hours.
- Transaction-hours.
- Request-hours when the model makes sense.

If 10 replicas run for 100 hours, total exposure can be 1,000 node-hours provided all replicas are fully observed and represent an appropriate exposure unit. However, do not automatically sum hours if nodes share a single failure domain and errors are strongly correlated.

### 5.2. Poisson Assumptions Must Be Verified

A constant-rate model can be inappropriate when:
- Hazard rises with device age.
- Failures cluster during rollouts or peak traffic.
- Bursts stem from a single dependency.
- Multiple events originate from a single incident.
- Workload varies sharply over time.
- The system enters degraded states or undergoes repair processes.

If the rate changes, you may need time/state stratification, survival models, or another model. Do not apply Poisson formulas merely because the data consists of counts.

## 6. Request Trials and Time Exposure Answer Different Questions

| Question | Potentially appropriate exposure unit | Model typically considered |
|---|---|---|
| Does a request fail? | Logical request | Bernoulli/binomial |
| Does a transaction fail? | Logical transaction | Binomial, if trials are appropriate |
| How often does the process crash? | Process-hours/node-hours | Poisson if rate assumptions hold |
| Time until first failure? | Time-to-event | Survival analysis |
| How often does failover succeed? | Failover attempts | Binomial per scenario type |
| Does the queue lose messages? | Logical messages/acknowledged messages | Binomial or invariant checks |
| Are acknowledged writes lost after recovery? | Confirmed write count and recovery events | Durability audit, not just request rates |

A successful request does not necessarily prove durability after failover. For RPO, you must know which writes were confirmed before the fault and which writes survive after recovery.

## 7. Failure-Free Runtime and Censored Data

In long-running tests, an instance may not have failed when the test ends. We know it survived at least until the end time, but do not know the true time to failure.

This is a **right-censored** observation in survival analysis.

Example:
- Instance starts running at time 0.
- Test ends at hour 200.
- Instance is still operational.
- The instance's time to failure is unobserved; we know only that it exceeds 200 hours.

Do not assign this instance an exact lifetime of 200 hours and compute mean time-to-failure as though it failed there.

### 7.1. Survival Function

The survival function expresses the probability a unit survives past time \(t\):

\[
S(t)=P(T>t)
\]

Where \(T\) is time to event. With censored data, Kaplan–Meier can estimate the survival curve without assuming a specific lifetime distribution, provided censoring is non-informative under the model used.

Record:
- Start time and end time of each unit.
- Failure time if applicable.
- Censoring time and stopping reason.
- Cohort/version/hardware.
- Consistent failure definition.

### 7.2. Zero Failures in Long-Running Tests

If no failures occur during a soak test, you can report:
- Instance count and total instance-hours.
- Workload and load state.
- Planned restarts/maintenance count.
- Censoring and stop timestamps.
- Failure modes observed or injected.
- Upper bound of failure rate if a Poisson model is reasonable.

Do not derive an exact MTBF from a failure-free run without stating the model and assumptions. Even under an exponential model with constant hazard, zero failures yields only a wide bound dependent on total exposure.

## 8. Dependence and Correlation Reduce Information Content

The simple binomial formula assumes independent trials with identical failure probability. In distributed systems, this condition rarely holds completely.

Examples:
- 10,000 requests pass through the same process.
- One process has an internal state bug affecting all requests.
- Requests in the same burst share a connection pool.
- One dependency outage affects many requests simultaneously.
- One zone failure disconnects multiple replicas at once.

Requests within the same group can be correlated. Then 10,000 requests are not equivalent to 10,000 independent trials.

### 8.1. Clustered Trials

If requests are grouped into clusters by node, run, tenant, or time window, account for intracluster correlation. One approximate description in some designs is the design effect:

\[
DE = 1 + (m-1)\rho
\]

Where:
- \(m\) is average cluster size.
- \(\rho\) is the intracluster correlation coefficient.

Approximate effective sample size can be:

\[
n_{\text{eff}} \approx \frac{n}{DE}
\]

This is an illustrative adjustment, not a universal formula for every system. Estimate \(\rho\), cluster structure, and appropriate analysis methods. Never arbitrarily shrink the denominator by a hand-picked factor and claim correlation is fixed.

### 8.2. Ways to Increase Exposure Diversity

- Run across multiple instances and failure domains.
- Repeat across multiple time windows.
- Use diverse workload seeds and data distributions.
- Cover cold start, warm state, and post-failover state.
- Test multiple dependencies and topologies.
- Analyze separately by node, region, tenant class, and version.

Diversification does not make trials independent on its own, but it helps expose failure modes hidden by a single environment or cohort.

## 9. Zero Failures May Mean Conditions Were Never Triggered

A test recording no failures may simply have failed to hit the conditions that trigger errors.

Examples:
- Test concurrency was below the lock-contention threshold.
- Workload had no hot keys, so starvation did not appear.
- Fault injector targeted a node off the request path.
- Dependency delay never exceeded the timeout.
- No true failover occurred.
- Test did not run long enough for resource leaks to accumulate.
- No message redelivery occurred, leaving idempotency untested.
- Dataset did not produce transaction conflicts.

Therefore, "zero failures" must be accompanied by **coverage evidence**:
- Which scenarios ran?
- Which faults were applied and verified?
- What load levels were achieved?
- What was the actual exposure duration?
- Which states and boundaries were exercised?
- What error types can the oracle detect?

An unverified fault injection cannot be counted as a successful trial of that failure mode.

## 10. Instrumentation's Ability to Detect Failures

Observed zero failures are credible only if measurement systems can detect errors.

Common blind spots:
- Client times out while server still commits.
- Metrics collector drops samples during incidents.
- Trace sampling skips failed requests.
- Assertions check only HTTP 200 without data reconciliation.
- Retries mask first-attempt errors and report only final outcomes.
- Health checks pass while business journeys remain unrecovered.
- Logs drop when disks fill up.
- Clock skew pushes events outside the query window.
- Dashboard queries filter the wrong status or labels.
- Load generator fails to record dropped iterations.

### 10.1. Using Multiple Independent Oracles

Depending on the test, combine:
- Client-side request/operation results.
- Server-side application metrics and logs.
- Database commit/audit records.
- Queue publish/consume/ack audits.
- External dependency test audits.
- Invariant checkers and reconciliation.
- Fault controller state.
- Distributed traces or event timelines.

Link sources using Run ID, logical operation ID, and correlation ID. Multiple dashboards reading the same metric are not independent sources.

### 10.2. Checking Both False Negatives and False Positives

- **False negative:** an actual failure occurred, but measurement failed to detect it.
- **False positive:** measurement reports a failure even though the operation succeeded per contract.

A telemetry verification test should confirm that intentionally induced errors appear in the corresponding oracle, while valid responses are not misclassified. If detectors are unverified, zero events may reflect a blind spot.

## 11. SLOs and Zero Failures

SLIs/SLOs must be interpreted using exact windows and denominators.

For example, a 99.9% availability SLO over a window permits a specific proportion of failed requests. A test with zero failures in 10,000 requests shows a 100% sample rate, yet does not prove a 99.99% SLO across all production windows.

Record:
- SLI definition.
- Good events and valid events.
- Exclusion rules.
- Measurement window.
- Sample size/exposure.
- Confidence bound or interval.
- Workload representativeness.
- Data gaps and censoring.

Never alter the SLI definition after seeing results to make rates look better. If certain errors are excluded from the denominator, there must be a contract-based reason applied consistently.

### 11.1. Error Budget Is Not Sample Size

Error budget is the permitted non-compliant portion of an SLO within a window. Statistical sample size indicates how many observations are needed to estimate a parameter with given uncertainty. The two concepts are related but do not replace each other.

A test with zero failures may consume 0 observed error budget in the sample, yet still not prove production error rate is 0. Conversely, a test with a few failures may stay within SLO yet require investigation if errors cluster on a critical failure mode.

## 12. Measuring Failover Reliability When Zero Errors Are Seen

A failover test recording no request failures is a good sign, but you need to know:
- Did ownership or traffic actually switch?
- Which failure domain was impacted?
- How many valid failovers occurred?
- Were pending or timed-out requests dropped from the sample?
- Were any acknowledged writes lost after recovery?
- What were replication lag and data reconciliation results?
- How long was the stable recovery window?
- Were failback and old-node rejoin tested?

### 12.1. Failover Attempts Are a Separate Exposure Unit

Running 1 million requests during one failover is not 1 million proofs of successful failover. It is one switchover with many requests observed during the same event.

Reports should separate:
- Number of failover scenarios executed.
- Number completed within RTO.
- Request count during the switchover window.
- Failed/timed-out request count.
- Acknowledged writes before the fault.
- Writes remaining after recovery.
- Duplicate/missing side effects.
- Failback counts and stable window duration.

A single successful failover does not prove a very high failover success probability. Multiple trials across differing failure modes and conditions are required, along with documenting dependence across runs.

## 13. Detecting Rare Failures: Probability of Observing at Least One Failure

If each independent trial has failure probability \(p\), the probability of seeing at least one failure in \(n\) trials is:

\[
P(X \geq 1)=1-(1-p)^n
\]

For example, if \(p=0.001\):
- 100 trials: probability of seeing at least one failure is roughly 9.5%.
- 1,000 trials: roughly 63.2%.
- 3,000 trials: roughly 95.0%.

This explains why a short test may miss errors even when defects exist. To achieve a 95% probability of detecting at least one failure when per-trial probability is \(p\), select:

\[
n \geq \frac{\ln(1-0.95)}{\ln(1-p)}
\]

This formula describes the probability of detecting at least one failure given a known \(p\). It differs from using zero failures to place an upper bound on \(p\). Do not confuse these two questions.

## 14. Stopping Tests on Zero Failures: Fixed Sample vs. Sequential Testing

Running to a pre-defined sample size and then analyzing is a fixed-sample design. Continuously inspecting results and stopping the moment zero failures or desired bounds are reached alters statistical error rates relative to nominal declared levels.

Avoid:
- Checking confidence intervals every minute and stopping once numbers look good.
- Repeating runs and reporting only the zero-failure run.
- Increasing sample size after seeing an error without a pre-registered rule.
- Omitting unfavorable runs from summary reports.

If real-time decisions are needed, use a sequential design or pre-defined stopping rule with alpha/error spending control or suitable methods. In reliability engineering, the goal is sometimes operational evidence rather than formal hypothesis testing; even so, stopping rules must remain transparent.

### 14.1. Reruns Do Not Erase Prior Runs

If an initial run fails and a second run has zero errors, do not replace the first result with the second. Record both, differing conditions, changes made, and rerun reasons. After a fix, the new run is evidence for the new build/config; it does not make the old event vanish.

## 15. Multiple Comparisons and Cherry-Picking Results

A test suite may measure hundreds of metrics, multiple endpoints, and multiple windows. Reporting only the metrics with zero errors biases conclusions.

You must:
- Define primary SLIs and acceptance criteria before the test.
- Distinguish primary metrics from exploratory metrics.
- Report all failure events per taxonomy.
- Record the number of comparisons or scenarios inspected when appropriate.
- Avoid cherry-picking favorable nodes, regions, or time windows.
- Avoid merging distinct failure modes into one overall rate if denominators are non-equivalent.

If one critical invariant is violated, good averages across other metrics do not make the test pass.

## 16. Stratifying Results Instead of Reporting One Aggregate Number

An aggregate zero-failure result can hide a rare failure mode in a small subgroup. Stratify by:
- Build/version.
- Node/replica/failure domain.
- Region/zone.
- Workload class and priority.
- Request type/operation.
- Dependency.
- Normal, peak, and degraded load.
- Cold start/warm state.
- Before, during, and after failover.
- Fault type/intensity.

Stratification shrinks each subgroup size and increases uncertainty; however, it shows the exact scope supported by evidence. Never pool distinct groups solely to inflate the denominator.

## 17. Example: 0 Failures in a 72-Hour Soak Test

A service runs 72 hours across 3 replicas with zero recorded process crashes. Nominal exposure can be computed as:

\[
T = 3 \times 72 = 216 \text{ replica-hours}
\]

If crashes are treated as a constant-rate Poisson process, the one-sided 95% upper bound under zero events is:

\[
\lambda_u = \frac{2.996}{216}
\approx 0.0139 \text{ crashes/replica-hour}
\]

This number is quite wide. It does not prove the service has a very long MTBF. Furthermore, three replicas in one cluster may share dependencies or failure domains, so exposure is not fully independent.

A useful report should add:
- Workload rate and mix over the 72 hours.
- Peak windows covered.
- Memory/connection/queue trends.
- Proactive restart and maintenance counts.
- Node/zone diversity.
- Collector gaps.
- Injected failure modes.
- Presence or absence of state leaks or latency drift.

Having no crashes is one result; having no resource leaks or gradual degradation are separate results requiring their own metrics.

## 18. Example: 0 Failures in 5,000 Reservations

A test executes 5,000 logical reservation operations with zero invariant violations. If each operation is independent with equal violation probability \(p\), the 95% Rule of Three bound is:

\[
p_u \approx \frac{3}{5000}=0.0006
\]

You can state the upper bound is roughly 0.06% per trial under the model. However, if all 5,000 operations hit a single stock key, one database node, and one execution window, the result does not prove every hot key or failover condition shares that probability.

Supplement with:
- Varying hot-key ratios.
- Multiple data partitions.
- Concurrency and burst profiles.
- Retry/timeout-after-commit cases.
- Database failover and redelivery.
- Ledger reconciliation.
- Verification that confirmed reservations still exist after recovery.

For critical invariants, do not accept a positive failure probability bound simply because it is small; criteria may require zero observed violations and investigation of any violation.

## 19. Auditable Zero-Failure Report Template

~~~yaml
experiment_id: REL-ZERO-FAILURE-007
scenario: reliability-under-representative-load
build: service-build-2026.12.10
environment: isolated-reliability-test

observation:
  start_utc: "2026-12-10T00:00:00Z"
  end_utc: "2026-12-10T08:00:00Z"
  logical_operations: 10000
  observed_failures: 0
  excluded_operations: 0
  data_gaps: false

workload:
  normal_rps: 150
  peak_rps: 400
  operation_mix: checkout-and-read
  concurrency_profile: burst-and-steady

coverage:
  nodes: 3
  zones: 2
  fault_scenarios_executed:
    - dependency-latency
    - connection-reset
    - controlled-failover
  fault_application_verified: true

inference:
  model: binomial
  assumptions:
    - independent_trials
    - common_failure_probability
    - representative_sampling
  confidence_level: 0.95
  observed_rate: 0.0
  one_sided_upper_bound: 0.0002995
  method: exact_clopper_pearson_zero_event

instrumentation:
  client_results_complete: true
  server_metrics_complete: true
  transaction_audit_complete: true
  collector_gaps: 0
  invariant_checks: 10000

limitations:
  - Correlated failures across replicas may reduce effective exposure
  - Untested failure modes are outside this conclusion
  - Production workload may differ from the test profile

outcome:
  observed_result: ZERO_FAILURES
  statistical_claim_scope: tested-profile-only
  slo_evidence: supportive-not-universal-proof
  next_action: extend-failure-domain-coverage
~~~

Values are illustrative only. Bounds must be recomputed from valid trial counts and the chosen method. Never copy numbers from examples into real reports.

## 20. Checklist Before Concluding from Zero Failures

- [ ] Failure events and success events are precisely defined.
- [ ] Logical operation counts and exposure with units are recorded.
- [ ] Logical operations are separated from internal attempts/retries.
- [ ] Appropriate binomial, Poisson, or survival model is identified.
- [ ] Confidence level and bound/interval type are stated.
- [ ] Independence, identical distribution, and stable rate assumptions are checked.
- [ ] Clusters, bursts, and common-cause failures are assessed.
- [ ] Workload, topology, and failure mode coverage are verified.
- [ ] Fault injector actually impacted intended targets.
- [ ] Collector gaps, sampling, and false negatives are checked.
- [ ] Logical operations, transactions, and side effects are reconciled.
- [ ] Censoring, excluded data, and stopping rules are documented.
- [ ] Stratified by node, region, version, and workload class where needed.
- [ ] Inference limits and unverified scope are reported.
- [ ] SLIs/SLOs, RTO/RPO, and recovery stable windows have matching evidence.
- [ ] Zero observed failures is not used to claim zero failure probability.

## 21. Key Takeaways

Observing zero failures in a test shows only that no errors were seen within the observed sample and conditions. Inferring failure probability or frequency requires clear exposure, an appropriate model, confidence level, independence/stable-rate assumptions, and capable detection instrumentation.

With independent trials, zero failures can yield a binomial upper bound; with events over time, a Poisson model may fit if rates are sufficiently stable; with censored lifetimes, survival methods are required. Formulas cannot compensate for unrepresentative workloads, unapplied faults, correlated requests, or lost telemetry.

Credible reports state clearly what was tested, what was not seen, what the statistical bounds are, and what remains unknown. Only combining zero-failure evidence with coverage, invariant checks, SLI/SLO metrics, and recovery evidence provides a solid foundation for reliability decisions.
