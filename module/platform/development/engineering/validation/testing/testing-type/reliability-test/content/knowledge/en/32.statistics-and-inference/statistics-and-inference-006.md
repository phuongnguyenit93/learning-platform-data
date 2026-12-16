# Observations Ending Before Failure Occurs and Censored Data

## Lesson Scope

This lesson belongs to module VALIDATION_TESTING_TYPE_RELIABILITY_TEST — reliability testing. It explains how to analyze observations that end before a failure event occurs, how to record censored data, and how to use it properly in reliability statistics.

In long-running tests, many components remain operational when the test ends. We know they survived at least up to the stopping point, but we do not know their actual lifetime beyond it. If you analyze only components that failed, or treat the stopping time as the failure time, results will be biased. Censored data preserves information about observed operating time without inventing a failure timestamp that never occurred.

This topic is critical when evaluating time-based SLIs/SLOs, reliability at a mission milestone, time to incident, time to recovery, MTBF, and results from soak or endurance tests.

After this lesson, learners will be able to:

- Distinguish a failure event from an observation end time.
- Identify right censoring, left censoring, interval censoring, and delayed entry.
- Explain the independent censoring assumption and recognize informative censoring.
- Structure time-to-event data with clear event/censor statuses.
- Use Kaplan–Meier, censored likelihood, and appropriate metrics to estimate reliability.
- Properly interpret zero-failure cases within test durations.
- Report risk set counts, censoring proportions, confidence intervals, and inference limits.

## 1. Time-to-Failure Observations

In reliability analysis, an observation unit can be a server, node, disk drive, instance, device, cluster, request, or recovery procedure. Before collecting data, clearly define the observation unit and the event designated as failure.

For example, for a node:

- Start time may be when the node enters load, when a software version starts, or when initialization completes.
- Event may be the node losing serving capability past a threshold, data corruption, crashing, or violating a defined invariant.
- Observation time is the span from the start milestone until the event occurs or monitoring stops.

Not every end of observation is a failure. A node may be monitored for 200 hours and then the soak test ends while the node is still healthy. We know the node did not experience a failure event for at least 200 hours. We do not know whether it will fail at hour 201, hour 500, or not fail within the system's mission span of interest.

That is valuable information. The time the node operated must be included in the analysis, along with a status indicating the event was not observed.

### 1.1. Basic Notation

For each unit i, define:

- Tᵢ: true time from start milestone to the event of interest.
- Cᵢ: time when monitoring stops.
- Yᵢ = min(Tᵢ, Cᵢ): observed time.
- δᵢ = 1 if the event occurred and was observed; δᵢ = 0 if observation ended before the event occurred.

When δᵢ = 1, Yᵢ is the observed time to failure. When δᵢ = 0, Yᵢ is only a lower bound on time to failure: we know Tᵢ is greater than Yᵢ, per the dataset's event and stopping conventions.

| Unit | Observed time Yᵢ | Status | Interpretation |
|---|---:|---|---|
| Node A | 42 hours | Event | Failure recorded at hour 42 |
| Node B | 100 hours | Censored | Test ended at hour 100, node still running |
| Node C | 67 hours | Event | Failure recorded at hour 67 |
| Node D | 83 hours | Censored | Telemetry source lost at hour 83; post-83 failure unknown |
| Node E | 100 hours | Censored | Test ended on schedule at hour 100 |

Nodes B and E are not two nodes that "failed at hour 100." They are two right-censored observations at the test end time. Node D must not be automatically counted as a failure either; however, the reason telemetry was lost must be investigated because it may relate to node health.

## 2. What Is Censoring?

An observation is censored when we do not observe the exact event timestamp, yet still know partial information about that time.

In reliability testing, this commonly happens because:

- The test ended on schedule before the component failed.
- A component was removed from the environment for operational reasons.
- The test team stopped monitoring or switched to another version.
- Telemetry was interrupted, making the true failure time unidentifiable.
- An event was detected only within the interval between two checks.
- Another type of event occurred first and prevented observing the event under study.

Do not replace a censoring time with an assumed failure time. Nor should you delete that observation simply because no failure occurred. The right handling depends on the censoring type and statistical assumptions.

### 2.1. Right Censoring

This is the most common case in reliability testing. The unit has not yet experienced the event when tracking ends. We know only that the time to failure exceeds the observed time.

Examples:

- A disk runs 1,000 hours with no errors, then the test campaign ends.
- A node remains healthy when the team ends a 24-hour soak test.
- A system has not yet recovered at the end of a 10-minute observation window.

If measuring time to failure, the unit is recorded as right-censored at the stop time. If measuring time to recovery, a system unrecovered when observation ends can also be right-censored for recovery time. However, if an SLO deadline was exceeded, that remains an SLO breach and must be recorded separately.

### 2.2. Left Censoring

The event already occurred before observation began or before the first check, but the exact timestamp is unknown. We know only Tᵢ ≤ c.

For instance, when inventorying a batch of previously running devices, some are already broken without exact failure timestamps. We know they failed before the first inspection, but not when they failed.

Left censoring differs from a unit entering a study late. Entering a study after having already survived some duration is called delayed entry or left truncation; it must be handled in the risk set rather than treated as the same data type.

### 2.3. Interval Censoring

The event occurred in an interval between two observations. We know Lᵢ < Tᵢ ≤ Rᵢ, but not the exact timestamp.

Examples:

- Health checks run every 5 minutes. The 10:00 check is healthy; the 10:05 check detects service failure.
- Periodic inspection finds a disk failed between two checks.
- A test harness polls status periodically and thus lacks exact timestamps.

Do not assign the interval midpoint as the failure time without a model or measurement rule justifying that choice. Interval-censored analysis uses the known time interval directly.

### 2.4. Administrative Censoring and Loss to Follow-Up

Two reasons for ending observation carry different implications:

- **Administrative censoring:** ending per schedule or design, such as all nodes monitored up to day 30. If the stop schedule is fixed beforehand and independent of failure status, this is typically straightforward right censoring.
- **Loss to follow-up:** losing data for a unit because telemetry dropped, the node left the environment, the agent stopped, or connectivity failed. The cause may correlate with failure risk, so the independence assumption must be verified.

Store censoring reasons using distinct codes. Lumping every case into one generic censored status without preserving reasons loses the information needed to assess bias.

## 3. Censoring Does Not Equal Truncation

Two concepts are frequently confused:

- **Censoring:** the unit is in the dataset; we have partial information about its time to event, though not the exact event time.
- **Truncation:** a unit enters the dataset only if its time or event satisfies a sampling condition.

For example, if all nodes entered a test run at the start and some remain alive when the test ends, they are right-censored. If a report collects only nodes active at the start of a campaign, nodes that failed before that date may never appear in the sample; this sampling mechanism can induce left truncation.

With delayed entry at age aᵢ, a unit begins contributing to the risk set only from time aᵢ. Do not treat it as observed from time 0. Ignoring delayed entry can bias estimates because units had to survive long enough to enter the sample.

## 4. Independent Censoring Assumption

Standard survival methods typically rely on the assumption that censoring time is independent of time to event, at least conditional on explanatory variables included in the model.

Simply put, stopping monitoring for a unit should not provide hidden information about how soon it was about to fail, once relevant factors are accounted for.

### 4.1. Relatively Safe Case

A soak campaign is scheduled to monitor all nodes for exactly 72 hours. When time is up, the team stops the test as planned. If stop time does not depend on individual node health, this is typically administrative censoring compatible with the independence assumption.

### 4.2. Cases Risking Informative Censoring

Suppose operations pulls a node from testing when CPU spikes and disk warning alerts appear. The node is logged as censored at removal time. Yet those exact warning signs may indicate higher failure risk than remaining nodes.

Treating removal time as independent censoring can make model reliability estimates overly optimistic. Higher-risk units exited the risk set earlier.

Other examples:

- Stopping a test run due to abnormal latency spikes yet logging all observations as administrative endings.
- Telemetry dropping because the monitoring system itself overloaded during service degradation.
- Replacing a node with hardware warnings before it actually produces a failure.
- Aborting test runs when error rates climb, then analyzing only the remaining runs.

### 4.3. How to Handle

When informative censoring is a risk:

1. Record end reasons and timestamps individually for each unit.
2. Capture pre-censoring variables: load, temperature, latency, error rate, warnings, and resource state.
3. Compare characteristics of the censored group against the group continuing under observation.
4. Consider models conditional on relevant variables if sufficient data exists.
5. Perform sensitivity analyses under varying assumptions about the unobserved period.
6. Explicitly state which assumptions the results depend on.

Inverse probability of censoring weighting (IPCW) can be used when the probability of remaining under observation can be modeled from observed variables, alongside assumptions such as conditional independent censoring and positivity. This method cannot automatically fix missingness driven by completely unobserved causes. If the censoring mechanism is poorly understood, report limitations rather than claiming bias was eliminated.

## 5. Survival Function and Hazard

Survival analysis provides the foundation for utilizing censored data.

### 5.1. Survival Function

The survival function is:

\[
S(t) = P(T > t)
\]

In reliability testing, S(t) can be understood as the probability a unit has not yet experienced the failure event before time t. For a system or component with a clear failure definition, this function is the reliability function R(t).

The cumulative distribution function of time to failure is:

\[
F(t) = P(T \leq t) = 1 - S(t)
\]

For instance, if S(100)=0.98, the model estimates 98% of units have not yet experienced the event at 100 hours, under the defined population and conditions. This is a model-based probability, not a guarantee that every unit runs at least 100 hours.

### 5.2. Hazard

Hazard at time t describes the instantaneous event rate among those that have still not experienced the event immediately prior to t:

\[
h(t) = \lim_{\Delta t \to 0}
\frac{P(t \leq T < t+\Delta t \mid T \geq t)}{\Delta t}
\]

Hazard is neither cumulative failure probability nor necessarily constant. It can increase with age, decline after an early-failure phase, or shift with load and environmental conditions.

In software systems, hazard can shift as caches warm, queues build up, connection leaks emerge, or dependencies degrade. Therefore, do not assume by default that all time-to-failure data follows an exponential distribution with constant hazard.

## 6. Kaplan–Meier with Right-Censored Data

Kaplan–Meier is a popular non-parametric estimator for the survival function when right-censored data is present.

At each failure time tⱼ:

- nⱼ: number of units remaining in the risk set immediately prior to tⱼ.
- dⱼ: number of failure events at tⱼ.

Kaplan–Meier estimator:

\[
\widehat{S}(t) =
\prod_{t_j \leq t}
\left(1-\frac{d_j}{n_j}\right)
\]

A censored unit does not lower the survival estimate at the censoring timestamp itself, because no failure event was observed. However, after that time, the unit exits the risk set and no longer contributes to later time points.

### 6.1. Five-Node Example

Suppose five nodes begin monitoring at the same time:

- Node A fails at hour 2.
- Node B ends observation while still healthy at hour 3.
- Node C fails at hour 4.
- Node D ends observation while still healthy at hour 5.
- Node E ends observation while still healthy at hour 6.

Risk set table:

| Time | Remaining in risk set before time | Failure events | Censored | Survival estimate after time |
|---:|---:|---:|---:|---:|
| 2 | 5 | 1 | 0 | \(1 \times (1-1/5)=0.800\) |
| 3 | 4 | 0 | 1 | 0.800 |
| 4 | 3 | 1 | 0 | \(0.800 \times (1-1/3)=0.533\) |
| 5 | 2 | 0 | 1 | 0.533 |
| 6 | 1 | 0 | 1 | 0.533 |

At hour 3, Node B is censored and exits the risk set. The survival estimate does not drop at hour 3 because there was no failure. When Node C fails at hour 4, the risk set has only three nodes left, so the conditional probability at this time uses denominator 3.

The estimate after hour 4 is approximately 0.533. The curve does not drop at censoring times, but subsequent drops use a smaller risk set.

### 6.2. Reading the Curve

- Step drops occur at event timestamps.
- Tick marks are commonly drawn on the curve to show when units left observation.
- The number remaining in the risk set should be displayed below the time axis.
- The tail of the curve with few tracked units carries large uncertainty.
- If the curve never drops to 0.5, the median survival time has not been observed or directly estimated from the curve without extrapolation.

In the example above, S(t) remains around 0.533 after the final failure. Median time-to-failure is not reached within the observed span. Do not report a median by taking the largest time of 6 hours or averaging failure times.

### 6.3. Confidence Intervals

Standard error is commonly estimated using Greenwood's formula:

\[
\widehat{\operatorname{Var}}(\widehat{S}(t)) =
\widehat{S}(t)^2
\sum_{t_j \leq t}
\frac{d_j}{n_j(n_j-d_j)}
\]

Confidence intervals should use a method suited to the estimator's distribution, such as a log-log transformation for Kaplan–Meier curves. When the risk set is small or estimates are near 0/1, simple symmetric confidence intervals can behave poorly.

Always report the number of units remaining in the risk set and event counts alongside the curve. A flat-looking curve near the end of the timeline with only one unit still under observation is not strong evidence of high reliability.

## 7. Likelihood with Censored Data

Censored data can be incorporated directly into parametric or semi-parametric models.

For right censoring, set δᵢ=1 if failure is observed and δᵢ=0 if censored. If f(t) is the time-to-failure density and S(t) is the survival function, unit i's likelihood contribution is:

\[
L_i = f(Y_i)^{\delta_i} S(Y_i)^{1-\delta_i}
\]

Thus:

\[
L = \prod_i f(Y_i)^{\delta_i}
S(Y_i)^{1-\delta_i}
\]

When the unit fails, the data contributes the density at the failure time. When the unit is right-censored, the data contributes the probability that it survived past the observed time. This is the right way to incorporate the information "survived at least until this point."

Never replace S(Yᵢ) with f(Yᵢ) for censored observations, as doing so equates to pretending the failure occurred right at the stopping time.

### 7.1. Weibull Distribution Example

Weibull is frequently used to model time to failure. With shape parameter β and scale parameter η:

\[
S(t) = \exp\left[-(t/\eta)^\beta\right]
\]

\[
f(t) =
\frac{\beta}{\eta}
(t/\eta)^{\beta-1}
\exp\left[-(t/\eta)^\beta\right]
\]

Common interpretation:

- β < 1: hazard decreases over time in the Weibull model.
- β = 1: constant hazard, corresponding to the exponential distribution.
- β > 1: hazard increases over time.

When fitting Weibull with censored data, the likelihood must include both the density term for failed observations and the survival term for censored observations. Never exclude nodes still operational at test end from the fit.

Weibull does not automatically fit every system. Check goodness-of-fit, residuals, hazard shape, load effects, and configuration groups. If data spans multiple populations or distinct failure modes, a single Weibull can obscure separate failure mechanisms.

### 7.2. Cox Model

Cox's proportional hazards model expresses hazard as a function of explanatory variables:

\[
h(t \mid x) = h_0(t)\exp(\beta^\top x)
\]

This model can compare configuration groups, hardware types, load levels, or software versions without specifying a parametric form for the baseline hazard. However, the proportional hazards assumption must be checked. If a variable's effect changes over time, model time interactions or use another method.

## 8. Interval and Left Censoring in Models

When an event is known to lie in an interval (Lᵢ,Rᵢ], the probability contribution to the likelihood is:

\[
P(L_i < T_i \leq R_i) =
F(R_i)-F(L_i) =
S(L_i)-S(R_i)
\]

If left-censored at Rᵢ, the contribution is:

\[
P(T_i \leq R_i)=F(R_i)
\]

If right-censored at Lᵢ, the contribution is:

\[
P(T_i > L_i)=S(L_i)
\]

These formulas show why assigning a synthetic timestamp to an event inside an interval can distort accuracy. If you only have check data every 10 minutes, you do not know whether the event happened at minute 2 or minute 9 of the interval. Interval-censored models preserve that information.

With delayed entry at aᵢ, the unit is considered at risk only after joining. Analysis must condition on the unit having survived to aᵢ; the risk set at time t includes only units that entered the study and have neither experienced the event nor been censored before t.

## 9. Zero-Failure Cases in a Test

A common outcome of reliability testing is observing zero failures. This is not a meaningless result, yet it neither proves a zero error rate nor infinite lifetime.

Suppose N nodes run in a test, no node fails, and total exposure time is T_total. Each node contributes its observed operating time until test end or censoring.

Under an exponential model with constant hazard λ, the maximum likelihood estimate when zero failures occur is λ̂=0. This does not mean the true hazard is 0; it reflects that the data has not yet observed an event to pin down a finite non-zero estimate.

### 9.1. Upper Bound on Hazard with Zero Failures

Assuming an exponential model, independent observations, and constant hazard, with zero failures over total exposure T_total, the one-sided upper bound at confidence level 1−α for hazard is:

\[
\lambda_{\text{upper}} =
\frac{-\ln(\alpha)}{T_{\text{total}}}
\]

The corresponding lower bound for MTBF is:

\[
MTBF_{\text{lower}} =
\frac{T_{\text{total}}}{-\ln(\alpha)}
\]

At 95% confidence, α=0.05 and −ln(0.05) is approximately 2.996. This is a model-based bound, not proof that the system cannot fail.

For example, if 10 nodes run together for 100 hours with zero errors, total exposure is 1,000 node-hours. The one-sided 95% upper bound for hazard is roughly 2.996/1000 failures per node-hour. The lower bound for MTBF is roughly 1000/2.996, or 334 node-hours.

This calculation holds only if nodes can be treated as independent units with constant hazard from the same population. If all 10 nodes share one power source or one dependency, a shared outage can make observations dependent; treating 10 nodes as 10 independent trials creates false confidence.

### 9.2. Lower Bound on Reliability at Mission Time

Under the exponential model, reliability at mission time t_m is:

\[
R(t_m)=\exp(-\lambda t_m)
\]

Substituting the upper hazard bound gives a one-sided lower bound on reliability:

\[
R_{\text{lower}}(t_m) =
\exp\left(
-\frac{-\ln(\alpha)}{T_{\text{total}}}t_m
\right)
= \alpha^{t_m/T_{\text{total}}}
\]

For example, with 1,000 node-hours of total exposure, the 95% lower bound on reliability at the 10-hour mark under the model is approximately 0.05^(10/1000), around 0.970. This result applies only under the exponential assumption and the defined population. If hazard rises with age, inference built on constant hazard may be inappropriate.

### 9.3. Why Exposure Must Be Reported

Reporting "0 failures" without unit count and total observation time conveys no strength of evidence. Zero failures in 10 node-hours is vastly different from zero failures in 100,000 node-hours.

Record:

- Starting unit count and ending unit count.
- Total exposure, measurement unit, and how time was summed.
- Failure counts by failure mode.
- Censored observation counts and reasons.
- Model and assumptions used to calculate confidence bounds.
- Mission time milestone at which reliability is evaluated.

Never conclude "infinite MTBF proven" or "zero failure risk" from a test run that observed zero failures.

## 10. MTBF and Total Exposure Time

Under a simple exponential model, the hazard estimate from r failure events across total exposure T_total is:

\[
\widehat{\lambda} = \frac{r}{T_{\text{total}}}
\]

and:

\[
\widehat{MTBF} = \frac{T_{\text{total}}}{r}
\]

Total exposure includes the time of both failed units and censored units, measured up to their respective event or observation end timestamps. Censored observations still contribute their operating time.

Distinguish between:

- **MTTF:** mean time to failure for non-repairable units or up to a defined failure endpoint.
- **MTBF:** commonly used for repairable systems, though practical definitions must specify active operating spans and repair/maintenance handling.
- **Availability:** proportion of time available, influenced by both failure frequency and repair time.

For repairable systems with multiple failures per unit, do not automatically apply a time-to-first-failure model to describe all repeated events. Specify recurrent-event models or event-counting processes over total uptime.

The MTBF formula above relies on a constant-hazard model and proper exposure assumptions. If hazard changes with age or load state, a single average can mask high-risk periods.

## 11. Competing Events

A unit can end observation in multiple ways. For instance, a node may:

- Suffer hardware failure.
- Be stopped due to a software bug.
- Be replaced for maintenance.
- Be pulled from testing due to thermal threshold breaches.
- Lose telemetry.

If the goal is hardware failure probability, other event types can prevent subsequent observation of hardware failure. These are called competing risks when they are mutually exclusive events relative to the outcome under study.

If you treat a competing event as independent censoring and use Kaplan–Meier to estimate the cumulative probability of hardware failure in the real environment, results can be overstated. Choose the right estimand:

- Cause-specific hazard to describe the rate of one event type among those who have not yet experienced any competing event.
- Cumulative incidence function to estimate the probability that a specific event occurs before competing event types in practice.
- Aalen–Johansen or suitable competing-risks methods to estimate cumulative incidence.

Do not lump proactive maintenance, software errors, and hardware faults into one event if the research question requires distinguishing them. Store event_type and censor_reason separately to choose the proper analysis.

## 12. Applying to Reliability Testing

### 12.1. Soak/Endurance Tests

In long-running tests, each instance has a start time and observation end time. If the instance remains healthy when the test stops, it is right-censored. If the instance hits a pre-defined failure, it is an event.

Questions you can analyze:

- What is the probability an instance experiences no failure before 24 hours?
- Does hazard rise with runtime?
- Is there a difference between two builds or two configurations?
- Does the tail of the test have enough instances in the risk set to support conclusions?
- Are results biased because instances showing warnings were pulled from the test?

### 12.2. Failover and Recovery Time

If measuring time from fault injection until service recovery, each run can:

- Recover before the observation window ends: record event time.
- Remain unrecovered when the observation window ends: record right-censored recovery time, and flag an SLO deadline breach if the deadline passed.
- Be aborted due to runner or telemetry failure: record a distinct censor reason and assess whether termination related to recovery state.

If RTO is 120 seconds, a run unrecovered at 120 seconds already breached the RTO target. Continuing to monitor until 300 seconds when it recovers does not erase the deadline breach. You can analyze time-to-recovery up to 300 seconds, but report RTO pass/fail separately.

### 12.3. SLIs/SLOs and Observation Windows

Distinguish time-to-event data from proportion-based or time-series SLI data. A node unfailed when the test stops is right-censored for time-to-failure analysis; that does not automatically imply every request during the test succeeded.

For example, a service may never crash yet have 3% of requests exceed its latency objective. Availability, latency, and error budgets must be computed from requests or time intervals per SLI definitions. Survival analysis answers a different question: time to a specific event.

Do not use a single Kaplan–Meier curve to replace all SLIs. Define the event endpoint first, then select the metric matching the question.

## 13. Data Collection Design

A survival analysis record should retain at least:

| Field | Meaning |
|---|---|
| unit_id | Stable ID of the observation unit |
| run_id | ID of the test run |
| cohort | Build, configuration, hardware, or load condition group |
| start_at | Time-tracking start milestone |
| entry_at | Time unit enters risk set if delayed entry applies |
| stop_at | Failure timestamp or end of tracking |
| duration | Duration from appropriate start milestone to stop |
| event_observed | 1 if target event observed, 0 if censored |
| event_type | Event category if applicable |
| censor_reason | Censoring reason if no event occurred |
| last_healthy_at | Last milestone confirming the unit was healthy |
| telemetry_status | Completeness level of observation data |
| workload_profile | Load profile version or ID |
| config_version | Configuration version executed |
| environment | Region, zone, host, or environment type |
| covariates | Load, temperature, latency, version, and other explanatory variables |

Timestamp definitions must be consistent. For durations, prefer monotonic clocks within a process or synchronized measurement source. Wall-clock timestamps help correlate events across systems, but can suffer from clock adjustments and skew. Document timezone and elapsed duration computation.

If you only know a node was healthy at the 10:00 check and found failed at 10:05, the event is interval-censored in that span. Do not set stop_at=10:05 as if it were the exact failure time; store last_healthy_at and first_failed_at.

## 14. Data Quality Checks Before Analysis

Before fitting models, verify:

- Observation times are non-negative and in consistent units.
- event_observed contains only valid specified values.
- If event_observed=1, a valid event type and event timestamp exist.
- If event_observed=0, a censor reason and stop timestamp exist.
- No event timestamp occurs after the censoring timestamp.
- Units with delayed entry are not placed in the risk set before entry_at.
- No duplicate unit_id within the same episode if the model assumes one observation per unit.
- Check out-of-order timestamps, clock resets, and telemetry gaps.
- Reconcile event counts against incident logs, incident records, and monitoring data.
- Separate failure modes and competing events if the question requires it.

A censored status lacking a reason does not necessarily invalidate the data, but impairs assessment of the independent censoring assumption. Record the proportion of unknown reasons and conduct sensitivity analyses.

## 15. Common Analysis Mistakes

- **Treating censor time as failure time:** artificially shortens time to failure and distorts hazard estimates.
- **Deleting all non-failed observations:** wastes observed uptime and creates survivorship bias toward failing units.
- **Averaging only failed units:** fails to represent the full population, especially under heavy censoring.
- **Treating all censoring as independent:** can produce optimistic conclusions if high-risk units are pulled from testing.
- **Not storing censor reasons:** makes it impossible to distinguish scheduled stops from telemetry loss or alert-driven removals.
- **Hiding the risk set:** the curve tail may rest on very few units.
- **Reporting a median when the curve has not reached 0.5:** produces results unsupported by data.
- **Extrapolating too far:** parametric models can predict far outside observed durations, yet uncertainty is huge.
- **Using Kaplan–Meier for competing risks without specifying the estimand:** can misestimate cumulative incidence for a single event type.
- **Ignoring delayed entry:** counts units in the risk set before they actually entered observation.
- **Assuming all requests are independent:** millions of requests on one cluster can share node, load, and outage dependencies.
- **Equating "zero failures" with "zero risk":** zero failures only yields a statistical bound given exposure and model assumptions.
- **Merging multiple failure modes:** one combined hazard can obscure actionable root causes.
- **Ignoring missing telemetry:** monitoring loss timestamps may not coincide with the end of service operation.

## 16. Recommended Analysis Workflow

1. **Define the question:** measuring time-to-first-failure, time-to-recovery, reliability at mission time, or hazard by age?
2. **Define the unit:** node, instance, device, cluster, request, or recovery episode?
3. **Define the event:** establish verifiable failure thresholds and timestamps.
4. **Define censoring:** state when a unit stops observation without an event.
5. **Choose time milestones:** start point, delayed entry, and duration calculation.
6. **Collect censor reasons:** separate administrative, loss-to-follow-up, maintenance, and telemetry failure.
7. **Verify assumptions:** evaluate independent censoring, competing risks, and inter-unit dependence.
8. **Explore data:** count events/censors, plot curves, display risk sets, and inspect time distributions.
9. **Select method:** Kaplan–Meier, interval-censored, competing-risks, Weibull, Cox, or recurrent-event models depending on estimand.
10. **Assess uncertainty:** report confidence intervals, remaining sample counts, and sensitivity analyses.
11. **Reconcile with operations:** cross-check incident logs, SLIs/SLOs, RTO/RPO, and telemetry quality.
12. **Report limitations:** state maximum tracking duration, censoring proportion, assumptions, and inconclusive areas.

## 17. Result Report Template

| Field | Content to record |
|---|---|
| Test ID | Identifier of the test |
| Question/estimand | Reliability at mission time, median, hazard, or time-to-recovery |
| Observation unit | Node, instance, device, cluster, or recovery episode |
| Event definition | Condition and timestamp considered failure/recovery |
| Observation window | Start milestone and end of tracking |
| Unit counts | Started, events, censored, and delayed entries |
| Exposure | Total observation time and unit |
| Censoring | Proportion, reasons, and independence assessment |
| Method | Kaplan–Meier, Weibull, Cox, or other method |
| Results | Estimates, confidence intervals, risk table, and event counts |
| Assumptions | Distribution, hazard, independence, competing risks |
| SLO/RTO/RPO | Results against deadlines and operational definitions |
| Sensitivity analysis | Results under differing censoring assumptions |
| Limitations | Short tracking, small risk set, missing telemetry, or inter-unit dependence |

Reports should distinguish three statuses:

- **PASS:** data is valid and defined assertions are met.
- **FAIL:** test is valid but the system breached an assertion or target.
- **INCONCLUSIVE/INSUFFICIENT EVIDENCE:** data is insufficient to estimate or conclude on the target, such as too small a risk set, too short a tracking window, or unclear censoring mechanisms.

Do not turn "no failures observed" into PASS if the objective requires a reliability bound or confidence level not yet achieved by the data.

## 18. Pre-Conclusion Checklist

**Design and Collection**

- [ ] Observation unit and event endpoint defined.
- [ ] Start milestone, stop timestamp, and duration calculation defined.
- [ ] Event, right censoring, left/interval censoring, and delayed entry distinguished.
- [ ] Censor reason stored per observation.
- [ ] Unfailed units retained rather than discarded.
- [ ] Telemetry and timestamps verified.

**Analysis**

- [ ] Independent censoring assumption evaluated.
- [ ] Competing risks and inter-unit dependence considered.
- [ ] Method matched to censoring type.
- [ ] Risk set, event count, and confidence intervals displayed.
- [ ] Avoided reporting medians or percentiles unsupported by observed data.
- [ ] Zero-failure bounds calculated under explicitly stated assumptions.
- [ ] Sensitivity analysis performed when informative censoring is a risk.

**Reporting**

- [ ] Total exposure and observation duration recorded.
- [ ] Model, assumptions, and extrapolation limits stated.
- [ ] Time-to-event results separated from proportion/time-series SLIs.
- [ ] SLO/RTO deadlines evaluated separately from censoring status.
- [ ] Concluded PASS, FAIL, or INCONCLUSIVE based on verifiable criteria.

## Conclusion

When a test ends before a failure occurs, the data does not lose value. That observation shows the unit operated at least until the end time and must be retained as censored. Proper analysis distinguishes failure time from observation stop time, identifies the censoring type, records reasons, and checks independence assumptions.

Kaplan–Meier and censored likelihood enable using both failed and unfailed units. When zero failures occur, total exposure still yields statistical evidence and can compute bounds under an explicitly stated model. Conclusions must include risk sets, confidence intervals, censoring proportions, assumptions, and tracking limits. In reliability testing, this reporting discipline prevents overclaiming, improves SLI/SLO and recovery evaluation, and enables designing long-running tests backed by credible evidence.
