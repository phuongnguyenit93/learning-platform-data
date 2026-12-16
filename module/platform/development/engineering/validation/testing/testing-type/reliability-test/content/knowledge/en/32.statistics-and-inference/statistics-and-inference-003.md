# Failure Rate Variation by Load, Process Age, or Operating Conditions

## Learning Objectives

After this lesson, learners will be able to:

- Define failure frequency using a denominator appropriate for the workload type and exposure level.
- Distinguish real changes in failure rate from changes in request volume, run duration, or load composition.
- Analyze failures by load level, process age, and operating conditions by stratifying and comparing equivalent windows.
- Use confidence intervals and appropriate statistical models to evaluate the uncertainty of failure frequencies.
- Recognize confounding factors, interactions, and Simpson's paradox when aggregating data across multiple conditions.
- Design repeated experiments to verify trends and link results to SLIs/SLOs.

## 1. Failure Frequency Must Be Placed in Exposure Context

A system may record more errors as load increases simply because it processes more requests. That alone is not enough to prove that the probability of a single request failing has increased. Conversely, the total error count may remain unchanged while request volume drops sharply, making the actual error rate worse.

Example:

| Period | Requests | Failed requests | Error rate |
| --- | ---: | ---: | ---: |
| Low load | 10,000 | 20 | 0.20% |
| High load | 100,000 | 150 | 0.15% |

The total number of errors increased from 20 to 150, yet the error rate per request dropped from 0.20% to 0.15%. Looking only at absolute error counts can lead to the wrong conclusion that quality degraded.

Therefore, every failure frequency analysis must clearly specify:

- **Numerator:** number of errors according to a specific definition.
- **Denominator:** number of requests, transactions, operations, running hours, node-hours, or appropriate exposure unit.
- **Observation window:** time period and conditions included in the measurement.
- **Population:** endpoints, versions, instances, request types, or user cohorts being analyzed.

Failure frequency has no single universal denominator for every question. Request errors are typically measured over valid requests; process errors can be measured over process-hours or instance-hours; hardware errors can be measured over node-hours; transaction errors can be measured over initiated or confirmed business transactions.

## 2. Choosing the Right Metric and Denominator

### 2.1 Request Error Rate

For each request with a binary success/failure outcome, you can calculate:

\[
\text{Error rate} = \frac{\text{Number of failed requests}}{\text{Total valid requests}} 
\]

"Failed request" must be defined per contract. Timeouts, HTTP `5xx`, wrong business results, and overload rejections may need separate reporting. A `2xx` response is not necessarily a valid success if duplicate data was written or business state is incorrect.

### 2.2 Exposure-Based Failure Rate

Some events are not tied directly to individual requests, such as process crashes, node restarts, or memory exhaustion. In those cases, you can use:

\[
\text{Failure rate} = \frac{\text{Number of failure events}}{\text{Total exposure time}}
\]

For example: 4 process crashes in 2,000 process-hours equals 2 crashes per 1,000 process-hours. Document how time is summed across concurrent instances and how replaced instances are handled.

### 2.3 Transaction or Operation Failure Rate

A single business flow may comprise multiple HTTP requests. If a user checkout triggers 5 requests, a denominator of 5 requests is not equivalent to one checkout. Measure both request-level SLIs and business-operation SLIs if the question relates to user outcomes.

| Question | Appropriate denominator |
| --- | --- |
| Does the API return errors? | Valid requests sent to the API. |
| Does checkout complete correctly? | Number of valid initiated checkouts. |
| Do processes crash more often when running longer? | Process-hours or instance-hours, stratified by process age. |
| Do nodes experience disk errors? | Node-hours or device-hours within observation scope. |
| Do consumers fail to process messages? | Messages received or attempted, distinguishing retries from final handling. |

Do not change denominators between periods without explicitly documenting it. If one measurement counts timeouts in the numerator while excluding timed-out requests from the denominator, the rate will be distorted.

## 3. Analyzing Failure Frequency by Load

### 3.1 Load Can Alter Failure Probability

As load rises, a system may approach limits on CPU, memory, connection pools, thread pools, queues, or dependencies. These mechanisms increase latency, trigger timeouts, and cause retries to amplify load. Failure frequency can jump abruptly past a threshold rather than increasing linearly.

Break load into meaningful tiers, such as:

- Low: below representative baseline load.
- Normal: expected daily operational load.
- High: expected peak load or capacity-testing load.
- Overload: intentionally exceeding processing capacity in a test environment.

Thresholds must be grounded in the service's workload profile and SLOs. Record arrival rate, concurrency, payload mix, cache hit rate, request type, and load-hold duration. Two tests with the same RPS but different payloads or read/write ratios can exert vastly different pressure.

### 3.2 Stratifying by Load Before Aggregating

Measuring error rates separately within each load tier helps avoid mixing non-equivalent periods. For example, comparing two versions with a single overall error rate can mislead if version A received mostly light traffic while version B received mostly heavy traffic.

Further break down analysis by:

- Endpoint or operation type.
- Payload size and read/write ratio.
- Cache hit/miss and key hotness.
- Called dependencies and dependency latency.
- Region, zone, node pool, or instance type.
- Actual arrival rate and concurrency.

### 3.3 Finding Behavior Inflection Points

Do not compare only low against high. Plot error rate against load and observe where the curve begins to rise. Cross-reference with CPU throttling, queue depth, pool wait, memory pressure, and p95/p99. If error rate rises alongside queue depth while CPU remains low, the bottleneck may lie in a dependency or connection limit.

Do not conclude load is the cause solely because two variables rise together. Another change may have occurred simultaneously, such as a new deployment, cold cache, or database failover. Keep other conditions equivalent or design controlled experiments.

## 4. Analyzing by Process Age

### 4.1 Process Age Is an Independent Variable to Track

A newly started process may exhibit elevated latency or errors due to unwarmed JIT, empty caches, establishing connection pools, and unstabilized dependencies. Long-running processes can be more stable due to warm state, but can also accumulate memory leaks, thread leaks, file descriptors, stale connections, or backlog.

Do not merely compare "before restart" and "after restart" using two arbitrary windows. Record process age at the time of each request or measurement window, for example:

- 0–5 minutes after startup.
- 5–30 minutes.
- 30 minutes–4 hours.
- Over 4 hours, or milestones matching operational cycles.

These are only grouping examples. Choose intervals based on warm-up, job cycles, connection lifetimes, and expected degradation times.

### 4.2 Distinguishing Process Age from Warm/Cold State

Process age does not fully represent the state of caches, databases, or nodes. A new process may use an already warm external cache; an old process may have just suffered cache eviction or a dependency restart. Therefore, record separately:

- Process start time and time elapsed since startup.
- Cache size, hit ratio, and evictions.
- Heap after GC, RSS, allocation rate, and GC pauses.
- Thread count, file descriptors, and connection pool state.
- Restart count, deployment revision, and node placement.
- Queue depth, retry backlog, and background task schedules.

If error rate increases with process age alongside rising heap after GC or connection counts, that signals cumulative degradation to investigate. If errors spike only right after startup and drop once caches warm, that may be a startup effect.

### 4.3 Using Equivalent Windows

Compare new and old processes under the same workload, payloads, configuration, and resources. You can run multiple instances concurrently at different age states or repeat tests in alternating order. Record differences in node, version, cache, and dependency to avoid misattributing them to process age.

## 5. Analyzing by Operating Conditions

Failure frequency can change due to conditions other than load or process age. Key variables include:

| Condition | Possible influencing mechanism | Data to stratify |
| --- | --- | --- |
| Region/zone/node | Different network paths, hardware, topology, and capacity | Region, zone, node, instance type. |
| Application version | Code, runtime, dependency, or configuration changes | Release, image digest, config revision. |
| Database state | Failover, replica lag, connection saturation, or maintenance | Endpoint, role, replication lag, session count. |
| Network condition | Latency, packet loss, resets, or DNS changes | Route, endpoint, error class, RTT. |
| Time and operational schedule | Batch jobs, backups, autoscaling, certificate rotation | Event timeline, job window, scale event. |
| Input data | Large payloads, hot keys, large tenants, or anomalous data | Payload class, tenant cohort, key distribution. |
| Resources | CPU throttling, memory pressure, disk I/O, or file descriptors | Resource utilization and limits. |

Record these conditions synchronized with error windows. If you only have a daily total error rate, it is hard to tell whether errors concentrated in one zone for 10 minutes or were distributed evenly across the entire system.

## 6. Confidence Intervals and Uncertainty

An error rate is an estimate from an observed sample. When request counts are low, observed rates can fluctuate wildly. Report both raw counts and confidence intervals rather than only a percentage.

### 6.1 Confidence Intervals for Error Rate

If each request is treated as an independent Bernoulli trial with a relatively stable failure probability, the sample error rate is:

\[
\hat{p} = \frac{x}{n}
\]

Where `x` is the number of failed requests and `n` is total observed requests. Wilson confidence intervals or exact binomial methods can be used, especially when error rates are small or error counts are low. Simple Wald intervals based on normal approximations can perform poorly when `x` is small or near 0.

For example, 2 errors in 100 requests gives an observed rate of 2%, but uncertainty remains large. 200 errors in 10,000 requests is also 2%, but the confidence interval is narrower because there are more observations. Equal percentages do not mean equal certainty.

### 6.2 Seeing Zero Errors Does Not Mean Zero Probability

If `n` independent requests are observed with zero errors, the approximate "3/n" rule gives the 95% upper bound for failure probability under a simple binomial model:

\[
p_{upper} \approx \frac{3}{n}
\]

For example, zero errors in 3,000 requests supports only an approximate 0.1% upper bound at 95% confidence under this rule; it does not prove the error rate is 0. This rule is an approximation and assumes independent trials, identical conditions, and stable error probability. Requests during the same incident wave are typically correlated, so the effective number of independent observations may be lower than the request count.

### 6.3 Confidence Intervals for Time-Based Rates

For rare events over time, event counts can be modeled with a Poisson distribution over an exposure interval when assumptions hold. Report event counts and total process-hours/node-hours alongside confidence intervals for the rate. If errors occur in bursts or exhibit overdispersion, a simple Poisson model can underestimate uncertainty.

Do not use the same formula for request-level probability and crash-per-hour rates without checking model assumptions.

## 7. Comparing Groups and Avoiding Confounding Factors

### 7.1 Comparing Rates with Consistent Definitions

When comparing two periods, align error definitions, denominators, populations, and observation windows. For example, if a new version handles an additional request type previously excluded from the denominator, the overall error rate may shift even when individual endpoint behavior has not changed.

Report:

- Numerator and denominator for each group.
- Error rate and confidence interval.
- Duration and load conditions.
- Request mix by endpoint/operation.
- Deployment, topology, and dependency changes.

### 7.2 Simpson's Paradox

Simpson's paradox occurs when the trend within individual subgroups differs from the trend after pooling groups together, often due to shifts in group weights.

Illustrative example:

| Version | Light load | Light-load error rate | Heavy load | Heavy-load error rate |
| --- | ---: | ---: | ---: | ---: |
| A | 9,000 requests | 1% | 1,000 requests | 10% |
| B | 1,000 requests | 0.5% | 9,000 requests | 8% |

Under both light load and heavy load, B has a lower error rate than A. Yet the overall pooled rate can be skewed by B receiving far more heavy-load requests. Therefore, stratify by load level or standardize to a common workload mix before concluding which version is better.

### 7.3 Confounding Factors

A confounder can affect both the explanatory variable and the failure frequency. For example, longer-running processes typically also serve more requests and may encounter more batch jobs. If you only see errors rising with process age, the true cause might be accumulated load or periodic jobs.

To reduce confounding:

- Keep workload and configuration equivalent when comparing process ages.
- Stratify by endpoint, payload, region, and dependency.
- Record deployments, autoscaling, failovers, and batch jobs on a timeline.
- Repeat tests across multiple instances or multiple runs.
- If necessary, use regression models with control variables and test for interactions.

## 8. Statistical Models When Multiple Factors Change Simultaneously

### 8.1 Logistic Regression for Request Success/Failure Outcomes

If each request has a binary outcome, failure probability can be modeled with logistic regression. Explanatory variables can include load, process age, region, version, payload class, and dependency state.

```text
logit(P(request_error)) =
    beta0
  + beta1 * load_level
  + beta2 * process_age
  + beta3 * dependency_latency
  + beta4 * release_version
  + beta5 * load_level * process_age
```

The interaction term `load_level * process_age` tests whether load impact varies by process age. Choose appropriate variable encodings, check for nonlinear relationships, and account for clustering if requests within the same instance or burst are correlated.

### 8.2 Poisson Regression for Error Counts by Exposure

When analyzing error event counts across windows with differing durations or request counts, Poisson regression can use an exposure offset:

```text
log(expected_error_count) =
    beta0
  + beta1 * load_level
  + beta2 * process_age
  + beta3 * operating_condition
  + log(exposure)
```

`exposure` can be request count, process-hours, or node-hours depending on definition. The offset enables comparing rates rather than raw error counts. If variance substantially exceeds the mean (overdispersion), consider negative binomial, quasi-Poisson, or appropriate robust methods.

### 8.3 Models Do Not Replace Experimental Design

Regression can control for certain observed variables, but cannot automatically eliminate all confounders. If a new release version always runs under high load while the old version always runs under low load, data may lack sufficient information to separate version effects from load effects. Design comparisons with overlap between groups, controlled experiments, or stratified rollouts where appropriate.

## 9. Designing Experiments to Verify Trends

A practical plan can include:

1. **Define outcome:** request error, business transaction failure, crash, or specific event.
2. **Choose exposure:** request count, operation count, process-hours, or node-hours.
3. **Select factors:** load level, process age, and operating condition; note which variables are controlled and which are only observed.
4. **Build test matrix:** combine load tiers with process age brackets and environmental conditions.
5. **Hold other factors steady:** version, payload mix, configuration, node class, and dependency state.
6. **Collect baseline and replicates:** run multiple windows or instances to estimate natural variability.
7. **Analyze subgroups first:** calculate numerators, denominators, rates, and confidence intervals per group.
8. **Analyze aggregate second:** standardize workload mix or use suitable models to test interactions.
9. **Check mechanisms:** correlate error rates with queues, CPU, memory, GC, pool wait, dependency latency, and restarts.
10. **Verify with follow-up tests:** reproduce failure-triggering conditions and test mitigations.

Small illustrative matrix:

| Process age | Normal load | High load | High load + slow dependency |
| --- | --- | --- | --- |
| Newly started after warm-up | Measure baseline | Measure load handling capacity | Measure load-dependency interaction |
| Running steadily for several hours | Measure age trend | Measure degradation under load | Check accumulation and resilience |
| Running across long cycles/jobs | Measure errors over time | Check long-term capacity | Test identified combined conditions |

It is not mandatory to run every combination if costs are prohibitive. Select combinations based on risk and hypotheses; explicitly list untested conditions.

## 10. Example: Analyzing Errors Rising with Process Age

Suppose an API runs on 8 instances. After each deployment, some new instances enter the pool while older instances continue serving traffic. Dashboards show error rates rising on instances running longer than 8 hours.

An appropriate analysis:

1. Tag each request with instance ID, release, process start time, and operation type.
2. Calculate error rates across process age brackets while keeping endpoint and payload class separate.
3. Compare request volume, concurrency, and dependency latency across groups.
4. Check heap after GC, RSS, thread count, connection pool pending count, and file descriptors by age.
5. Check whether errors cluster after batch jobs, token expiry, or connection max lifetime.
6. Repeat using new and long-running instances under the same workload profile.
7. If pool wait and connection resets increase with age, test an idle-connection closing scenario to verify the mechanism.
8. After fixing, re-run long enough to cover the cycle where errors previously appeared.

Hypothetical data table example:

| Process age | Requests | Errors | Error rate |
| --- | ---: | ---: | ---: |
| 0–1 hour | 120,000 | 96 | 0.08% |
| 1–4 hours | 350,000 | 420 | 0.12% |
| 4–8 hours | 360,000 | 720 | 0.20% |
| Over 8 hours | 300,000 | 900 | 0.30% |

The upward trend is an investigation signal, not yet proof that process age causes the errors. If the over-8-hour group received larger payloads or traffic from a degraded zone, stratify or control for those variables before concluding.

## 11. Connecting to SLIs/SLOs and Operational Decisions

Statistical analysis evaluates estimate reliability, while SLIs/SLOs define required service levels. Report:

- Error rate matching exact SLI and SLO window definitions.
- Absolute error count alongside exposure.
- Confidence intervals or uncertainty bounds.
- Load tiers, process age brackets, and operating conditions.
- Impact on business transactions and error budget.
- Data limitations or statistical assumptions.

If observed error rates are low but the confidence interval spans above the SLO threshold, evidence is insufficient to claim compliance. Increase exposure or repeat testing. If error rates breach SLO in a small yet high-risk cohort, do not let a good aggregate rate mask that cohort.

When using error budgets, compute them per official SLO definitions and matching measurement windows. Do not extrapolate a short test directly to a monthly error rate if workloads and operating conditions differ.

## 12. Common Analysis Errors

| Error | Consequence | Remedy |
| --- | --- | --- |
| Comparing absolute error counts across load levels | Confusing higher request counts with rising failure probability. | Use an appropriate exposure denominator and report both counts and rates. |
| Using different denominators without disclosure | Rates become incomparable. | Standardize request/transaction definitions and exclusions. |
| Looking only at aggregate rates | Missing high-risk endpoints, zones, or process ages. | Stratify and standardize by workload composition. |
| Concluding from a few errors or a single run | Estimates carry high uncertainty. | Report confidence intervals, increase exposure, and replicate. |
| Treating zero errors as zero rate | Overstating the evidence. | Compute appropriate upper bounds and state independence assumptions. |
| Ignoring burst/instance request correlation | Artificially narrow confidence intervals. | Analyze by cluster/window or use robust standard errors. |
| Attributing cause to process age while load also rises | Confusing confounders with causes. | Hold load equivalent, stratify, and check interaction variables. |
| Using regression without group overlap | Model extrapolates without support. | Design overlapping tests or controlled rollouts. |
| Not cross-referencing system metrics | Unable to explain why errors increased. | Pair rates with queues, resources, dependencies, and runtime metrics. |

## 13. Checklist Before Accepting Conclusions

- [ ] Error definition, numerator, denominator, population, and observation window are clear.
- [ ] Denominator accurately reflects exposure in requests, transactions, or operating time.
- [ ] Stratified by load, process age, and relevant operating conditions.
- [ ] Workload, payload mix, version, and configuration are controlled or recorded.
- [ ] Includes counts, rates, and confidence intervals; zero errors are not treated as zero probability.
- [ ] Evaluated correlation across requests and overdispersion where applicable.
- [ ] Checked for confounders, Simpson's paradox, and load-by-process-age interactions.
- [ ] Statistical results cross-checked with runtime, dependency, and business metrics.
- [ ] Key trends reproduced across separate runs or instance groups.
- [ ] Conclusions framed within SLI/SLO context with evidence limitations stated.

## Conclusion

Failure frequency is meaningful only when accompanied by error definitions, exposure denominators, and observation conditions. Load, process age, and operating environments can change failure probability, but they can also alter request composition or exposure time. Stratify data, report counts alongside rates and confidence intervals, check for confounders, and verify mechanisms using system metrics. This ensures reliability conclusions reflect true trends and provide a sound basis for SLI/SLO comparisons.
