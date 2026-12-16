# Time-to-Failure Distribution and the Reliability Function R(t)

## Objectives

Reliability testing does not merely record whether a system fails. Teams need to know how long a device or service can operate before failing, the probability that it remains operational at a given point in time, how failure risk changes with operating age, and how certain those estimates are. The time-to-failure (TTF) distribution and the reliability function \(R(t)\) provide the quantitative foundation to answer these questions.

A test running 100 devices for 500 hours may record several failed devices while the rest are still running when the test ends. Those unfailed devices are not useless data: they show that those units survived at least until the test stopped. If you only count the times of failed devices, reliability estimates will be biased. Survival analysis handles both failure observations and censored observations, allowing proper use of all information gathered from the test.

This lesson belongs to the **Statistics and Inference** chapter of module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. It guides you on how to define time to failure, read the \(R(t)\) function, distinguish probability distributions from hazard, choose models such as exponential and Weibull, handle censored data, estimate reliability with confidence intervals, and apply results to SLIs/SLOs, mission durations, long-running test plans, and operational decisions.

## 1. Defining Time to Failure (TTF)

Time to failure is the duration from a defined starting point until an entity experiences a failure event according to established criteria. The entity can be a device, instance, software component, session, transaction, or a complete system.

Before measuring TTF, lock down three things:

1. **Unit of analysis:** are you tracking a device, an instance, a request, a session, or a cluster?
2. **Start milestone:** from power-on, process startup, entering service, load start, or mission start?
3. **Failure definition:** what condition counts as a failure, what timestamp is recorded, and what source confirms it?

For example, for a database node, the start milestone might be when the node enters serving state after startup. Failure might be the node losing the ability to commit valid transactions over a confirmation interval, rather than any single failed health check. For an API, the unit of analysis might be a request, and time to failure is the time from sending until the request fails or exceeds its deadline. These two definitions answer different reliability questions.

### TTF, Uptime, and Repair Time

Distinguish between:
- **Time to failure (TTF):** time from start of observation to the entity's first failure in a mission.
- **Uptime:** total time the entity is in an operational state as defined.
- **Downtime:** duration during which the entity cannot provide the required function.
- **Time to repair (TTR):** time to repair or recover after a failure occurs.
- **Time between failures (TBF):** duration between consecutive failures of a repairable system.
- **Mean time to failure (MTTF):** expected time to failure for a non-repairable entity during a mission or before the first failure.
- **Mean time between failures (MTBF):** average measure between failures of a repairable system, per stated measurement conventions and scope.

MTTF and MTBF cannot be interchanged arbitrarily. A disk drive used until failure and replaced can be analyzed with TTF/MTTF. A service that is repaired and continues operating may require modeling time between failures, failure rates, and recovery processes. Always state whether the system is repaired during the observation period.

## 2. The Reliability Function \(R(t)\)

The reliability function describes the probability that an entity continues to perform its required function without failure up to time \(t\), under defined operating conditions.

\[
R(t) = P(T > t)
\]

Where:
- \(T\) is the random variable representing time to failure.
- \(t\) is the time elapsed since the start milestone.
- \(R(t)\) is the probability the entity survives past time \(t\), meaning it has not yet experienced a failure as defined.

If \(F(t)\) is the cumulative distribution function of time to failure:

\[
F(t) = P(T \leq t)
\]

then:

\[
R(t) = 1 - F(t)
\]

\(F(t)\) increases or stays constant over time; \(R(t)\) decreases or stays constant. For continuous models with no probability mass at the exact point \(t\), writing \(P(T>t)\) and \(1-F(t)\) is consistent with the standard CDF definition.

### Probabilistic Interpretation

Suppose \(R(1000)=0.97\). This means that in an equivalent population of entities, under the same conditions and failure definition, the probability that an entity operates without failure past 1,000 hours is 97%.

It does not mean:
- Every device is guaranteed to run for exactly 1,000 hours.
- A device that has survived 900 hours only has 100 hours left before failing.
- The system has 97% availability.
- The request success rate in production equals 97%.
- The result applies to different configurations or workloads.

\(R(t)\) is a probability for a defined population and set of conditions. Any specific entity may fail earlier or survive much longer.

### Basic Properties

For non-negative time to failure:
- \(R(0)\) usually equals 1 if the entity starts in a healthy state with no probability of instantaneous failure.
- \(R(t)\) is non-increasing over time.
- \(R(t)\) lies between 0 and 1.
- As \(t\) approaches infinity, \(R(t)\) approaches the probability that the entity never fails; for many finite-lifetime models, this limit is 0.

If the entity already has latent faults at startup, or the start milestone is not a healthy state, adjust the definition and do not assume \(R(0)=1\) by default.

## 3. Relationship Between CDF, Probability Density, and Reliability Function

Three functions commonly used in time-to-failure analysis:

- **CDF \(F(t)\):** probability that failure has occurred before or at \(t\).
- **PDF \(f(t)\):** probability density of time to failure around \(t\), for a continuous variable.
- **Reliability \(R(t)\):** probability of no failure up to \(t\).

For a continuous distribution:

\[
f(t) = \frac{dF(t)}{dt}
\]

and:

\[
R(t) = 1 - F(t)
\]

Therefore:

\[
f(t) = -\frac{dR(t)}{dt}
\]

PDF is not the probability at a single exact point in time; the probability of failure in a small interval \([t,t+\Delta t]\) is approximated by \(f(t)\Delta t\) when the interval is sufficiently small and the density varies little.

### Reading Plots

- Plotting \(F(t)\) shows the cumulative failed proportion.
- Plotting \(R(t)\) shows the surviving proportion in probability terms.
- Plotting \(f(t)\) shows the density of failure times, but it does not automatically normalize by the number of entities still alive at that point.

A large peak in the PDF can indicate a time region where many failures occur. However, to know the instantaneous failure risk among surviving entities, you must look at the hazard function.

### Simple Example

If \(F(500)=0.08\), then:

\[
R(500)=1-0.08=0.92
\]

Under the model and conditions used, 92% of entities are expected not to have failed by 500 hours. If the sample is small or heavily censored, report confidence intervals as well; do not present 0.92 as an absolute exact figure.

## 4. Hazard Function

Hazard \(h(t)\) describes the instantaneous failure rate at time \(t\), given that the entity has not yet failed immediately before that point.

For a continuous distribution:

\[
h(t) = \frac{f(t)}{R(t)}
\]

Hazard has units of inverse time, such as failures per hour. It is not the probability of failing over the entire future. For a very small interval \(\Delta t\), the conditional probability of failure within that interval is approximated by \(h(t)\Delta t\).

### Distinguishing Hazard and Cumulative Failure Probability

- \(F(t)\) answers: what is the probability that failure has occurred by time \(t\)?
- \(R(t)\) answers: what is the probability of surviving without failure until \(t\)?
- \(h(t)\) answers: among entities still alive at \(t\), what is the current instantaneous rate of failure?

Hazard can increase while \(R(t)\) still declines gradually. A population with few surviving entities left can have a high hazard without necessarily producing many observed failures in a short interval because the risk set is already small.

### Cumulative Hazard

Cumulative hazard \(H(t)\) is the integral of hazard over time:

\[
H(t) = \int_0^t h(u)\,du
\]

For a continuous distribution with proper normalization:

\[
R(t) = \exp[-H(t)]
\]

This formula shows that reliability decreases with cumulative hazard. Constant hazard produces linearly increasing cumulative hazard; hazard increasing with age causes reliability to drop faster in later stages.

## 5. Exponential Model and Constant Hazard

The exponential distribution is often used as a baseline model when hazard is assumed constant over time.

With failure rate parameter \(\lambda > 0\):

\[
f(t) = \lambda e^{-\lambda t}, \quad t \geq 0
\]

\[
F(t) = 1-e^{-\lambda t}
\]

\[
R(t) = e^{-\lambda t}
\]

\[
h(t)=\lambda
\]

MTTF of the exponential distribution:

\[
MTTF = \frac{1}{\lambda}
\]

### Reliability Calculation Example

Suppose a model has \(\lambda=0.0002\) failures/hour. Reliability at 1,000 hours is:

\[
R(1000)=e^{-0.0002 \times 1000}=e^{-0.2}\approx 0.819
\]

Under this model, about 81.9% of equivalent entities are expected to remain unfailed through 1,000 hours.

If the mission time is 500 hours:

\[
R(500)=e^{-0.1}\approx 0.905
\]

These results are valid only if the exponential assumption and test conditions hold. Do not choose the exponential model merely because its formula is simple.

### Memoryless Property

The exponential distribution has the memoryless property:

\[
P(T>s+t \mid T>s)=P(T>t)
\]

In this model, an entity that has already survived to \(s\) does not have a lower probability of surviving another \(t\) merely because it is older. This is a strong assumption. It may fit certain random failure mechanisms during steady-state operation, but it does not fit when wear-out, aging, resource accumulation, or operating-age bugs cause hazard to change.

### When Exponential Is Inappropriate

- Failure rate increases over time due to wear-out or accumulation.
- Failure rate is high at startup and drops after burn-in.
- Multiple subgroups of entities have different hazards.
- Workload or environment changes significantly with age.
- Dependence, configuration changes, or maintenance occur during the measurement period.

Inspect hazard and model residuals, compare against actual data, and consider another model if assumptions are not supported.

## 6. Weibull Model and Hazard Shapes

The Weibull distribution is more flexible than the exponential because it has a shape parameter \(\beta\) and a scale parameter \(\eta\).

With \(\beta>0\), \(\eta>0\):

\[
F(t)=1-\exp\left[-\left(\frac{t}{\eta}\right)^\beta\right]
\]

\[
R(t)=\exp\left[-\left(\frac{t}{\eta}\right)^\beta\right]
\]

\[
f(t)=\frac{\beta}{\eta}\left(\frac{t}{\eta}\right)^{\beta-1}
\exp\left[-\left(\frac{t}{\eta}\right)^\beta\right]
\]

\[
h(t)=\frac{\beta}{\eta}\left(\frac{t}{\eta}\right)^{\beta-1}
\]

### Interpreting the Shape Parameter

- \(\beta < 1\): hazard decreases over time. Can appear when early failures dominate, weak units fail first, or a burn-in phase eliminates initial defects.
- \(\beta = 1\): constant hazard; Weibull reduces to exponential with \(\lambda=1/\eta\).
- \(\beta > 1\): hazard increases over time. Can fit wear-out, aging, or cumulative damage.

The parameter \(\eta\) is the characteristic life: at \(t=\eta\), \(F(\eta)=1-e^{-1}\approx 0.632\), meaning the model predicts about 63.2% of entities have failed and \(R(\eta)\approx 36.8\%\) remain alive.

### Weibull Example

Suppose \(\beta=2\), \(\eta=1000\) hours. Reliability at 500 hours:

\[
R(500)=\exp[-(500/1000)^2]
=\exp(-0.25)\approx 0.779
\]

Hazard increases over time because \(\beta>1\). If a team uses the exponential model to extrapolate in this case, the model may misjudge risk on longer missions.

### Weibull MTTF

For a two-parameter Weibull distribution:

\[
MTTF=\eta\,\Gamma\left(1+\frac{1}{\beta}\right)
\]

Where \(\Gamma\) is the Gamma function. This formula shows that MTTF depends on both scale and shape. You cannot read MTTF from \(\eta\) alone, except in special cases or when \(\beta\) is already known.

## 7. Other Time-to-Failure Distributions

Not every failure mechanism fits exponential or Weibull.

### Lognormal

If the logarithm of time to failure is approximately normally distributed, TTF can be modeled using lognormal. This distribution is typically right-skewed and can fit processes affected by the cumulative product of many factors or repair/completion times for certain types of work. Choose based on mechanism and data, not merely because a plot looks similar.

### Gamma

Gamma can describe waiting times across multiple stages or cumulative events in certain models. Hazard can change over time depending on parameters.

### Normal

The normal distribution can be used for some continuous measurements around a mean, but TTF is non-negative. If a normal model assigns significant probability to negative times or poorly describes the tail, it is unsuitable for lifetime modeling.

### Empirical/Non-Parametric

When there is no basis to select a parametric distribution, non-parametric estimators like Kaplan–Meier can describe reliability from observed data, including right-censored observations under appropriate censoring assumptions.

### Choosing a Model by Failure Mechanism

Start from engineering questions:
- Early failures caused by installation or initialization defects?
- Random failures caused by independent events?
- Failures increasing with age or cycle count?
- Failures caused by a shared component?
- Failures caused by workload or version changes?

A distribution may fit the data mathematically yet make no sense if the failure mechanism is incompatible. Check goodness-of-fit, confidence intervals, residuals, and stability across condition groups.

## 8. Survival Data and Censoring

In reliability testing, not every entity fails before the test ends. Some continue running when the test stops; others are withdrawn for reasons outside scope. These are censored data, not failure observations.

### Right Censoring

Right censoring occurs when we know an entity operated at least up to time \(c\), but do not know the true failure time because it occurs after observation ended or has not occurred yet.

Examples:
- A soak test ends after 1,000 hours while the device is still running.
- An instance is replaced because the test campaign ends before it fails.
- A device loses contact at hour 700 due to a monitoring system interruption, and it is unknown whether it has failed.

With right censoring at \(c\), we know \(T>c\) in the sense that the entity survived up to that point, provided stopping observation was not caused by failure. Do not record TTF as \(c\) as if the entity had failed.

### Other Types of Censoring

- **Left censoring:** failure occurred before observation began or before the first inspection, but only an upper bound is known.
- **Interval censoring:** failure is only known to have occurred within an interval between two checks.
- **Administrative censoring:** observation ends according to test schedule while the entity is still running.
- **Competing event:** another event prevents continued observation of the target failure, such as an entity withdrawn from testing due to a different cause. Must be distinguished from ordinary censoring because the withdrawal mechanism may relate to failure risk.

### Why Censoring Matters

If you keep only failed entities and discard surviving ones, the sample becomes biased toward early failures. Estimated failure rates and lifetimes will be distorted. Survival analysis uses the observed running time of censored entities without pretending they failed.

A key assumption is usually non-informative censoring: conditional on relevant variables in the model, the reason observation stopped does not depend on the unobserved failure time. If a device is pulled from a test because it shows signs of imminent failure, this assumption may fail. Record censoring reasons and assess their impact.

## 9. Preparing TTF Data Properly

Each entity should have a record sufficient to reconstruct duration and observation status.

| Field | Meaning |
|---|---|
| unit_id | Unique ID of the entity |
| start_time | Observation start milestone |
| end_time | Failure milestone or observation end |
| duration | Time from start to end |
| event | 1 if target failure occurred; 0 if censored |
| failure_type | Failure category per taxonomy |
| environment | Environment, zone, region, or configuration |
| version | Build, firmware, or dependency version |
| workload | Load profile and utilization level |
| censor_reason | Reason observation stopped when event=0 |
| evidence_id | Reference to log, trace, alert, or confirmation record |

Condensed table example:

| Unit | Duration (hours) | Event | Interpretation |
|---|---:|---:|---|
| A | 120 | 1 | Failure confirmed at hour 120 |
| B | 250 | 0 | Test ended, still operational |
| C | 180 | 1 | Failure confirmed at hour 180 |
| D | 250 | 0 | Withdrawn from test on schedule |
| E | 90 | 1 | Failure confirmed at hour 90 |

B and D are right-censored observations. They contribute the information that the entities survived at least up to 250 hours. They are not counted as failures at hour 250.

### Consistent Failure Definition

Failure confirmation rules are needed:
- Is a single failed health check enough to count as a failure?
- How many consecutive checks or how long is required?
- Are transient errors distinguished from service failure?
- Is a data error counted immediately on invariant breach or after confirmation?
- Is an instance restart a failure if traffic continues to be served?
- Is a request timeout a failure of the request, the instance, or the entire service?

The unit of analysis and event definition must align. If a system handles many requests, each request is an independent observation only when the independence assumption holds. Do not treat millions of requests from a single instance as millions of independent devices to estimate instance reliability.

### Time Units and Clocks

Choose hours, days, cycle counts, or request counts as the time axis matching the failure mechanism. For software, request count or operation count may reflect exposure better than calendar time if workload fluctuates sharply. Record timezone, clock source, start/end timestamps, and how missing timestamps are handled.

## 10. Non-Parametric Estimation with Kaplan–Meier

Kaplan–Meier (KM) is a widely used survival function estimator for right-censored data. It estimates survival probability by multiplying survival proportions across each failure time point.

At the \(i\)-th failure time:
- \(n_i\) is the number of entities remaining in the risk set immediately before that time.
- \(d_i\) is the number of failures occurring at that time.

Kaplan–Meier estimator:

\[
\hat R(t)=\prod_{t_i\leq t}\left(1-\frac{d_i}{n_i}\right)
\]

Censored entities remain in the risk set up until their censoring time, after which they are removed from subsequent time points. Censoring does not reduce estimated reliability at the censoring point itself because no failure was observed.

### Step-by-Step Calculation Example

Suppose there are 5 entities with observation times as shown:

| Time | Event | Risk set before event | Update step |
|---:|---|---:|---|
| 90 | 1 failure | 5 | Multiply by \(1-1/5=0.8\) |
| 120 | 1 failure | 4 | Multiply by \(1-1/4=0.75\) |
| 180 | 1 failure | 3 | Multiply by \(1-1/3\approx0.667\) |
| 250 | 2 censored | 2 before censoring time | Does not decrease \(\hat R\) |

After the failure at 90 hours:

\[
\hat R(90)=0.8
\]

After the failure at 120 hours:

\[
\hat R(120)=0.8\times0.75=0.6
\]

After the failure at 180 hours:

\[
\hat R(180)=0.6\times\frac{2}{3}=0.4
\]

At 250 hours, the two remaining entities are censored. The KM estimate does not drop further at the censoring point. This result reflects the estimated survival probability in the sample, but with such a small sample, uncertainty is large. Do not use a 5-entity example to draw operational conclusions.

### Strengths and Limitations

Strengths:
- No need to assume a specific distribution like exponential or Weibull.
- Handles right censoring.
- Produces an easily interpretable stepwise survival curve.
- Enables group comparisons when design and assumptions fit.

Limitations:
- Requires enough entities and enough failures for stable estimates.
- In the tail, the risk set is small, so uncertainty is large.
- Does not automatically adjust for multiple explanatory variables.
- The non-informative censoring assumption must be examined.
- Data with multiple failure types or competing risks requires more suitable analysis.

### Median Survival

Median survival is the time at which the survival estimate drops to 0.5 or lower. If the KM curve does not reach 0.5 within the observation window, the median has not been reached and should be reported as unestimated within the test window, rather than arbitrarily extrapolated.

## 11. Confidence Intervals and Uncertainty of \(R(t)\)

The point estimate \(\hat R(t)\) does not indicate certainty. With small samples or heavy censoring, the same estimated value can come with wide confidence intervals.

For Kaplan–Meier, variance is commonly estimated using Greenwood's formula:

\[
\widehat{\mathrm{Var}}[\hat R(t)]
=
\hat R(t)^2
\sum_{t_i\leq t}
\frac{d_i}{n_i(n_i-d_i)}
\]

From the variance, confidence intervals can be constructed using appropriate transformations, such as log-log, to keep bounds within the 0 to 1 range. Specific calculations should be implemented by a reliable statistical library; document the confidence level and method used.

### Why Confidence Intervals Matter

Suppose two tests both estimate \(R(500)=0.95\):
- Test A has many entities and a narrow confidence interval.
- Test B has few entities, many early-censored entities, and a wide confidence interval.

The two results do not carry the same strength of evidence. If a decision requires reliability of at least 0.95, looking only at the point estimate can lead to an overly optimistic decision.

### Lower Confidence Bound for Reliability Requirements

A requirement can be phrased: "At mission time \(t_m\), the lower one-sided confidence bound of \(R(t_m)\) must be no lower than the target \(R_{\min}\)."

This approach brings uncertainty into the decision. You must define:
- Mission time \(t_m\).
- Confidence level.
- Target \(R_{\min}\).
- Censoring handling rules.
- Model or estimator.
- Test conditions and sample representativeness.

Do not conclude a requirement is met just because \(\hat R(t_m)\) exceeds the target if the lower confidence bound remains below the requirement.

## 12. Parametric Estimation and Goodness-of-Fit Checks

Parametric models such as exponential or Weibull can help estimate reliability beyond the test window, but results depend on distributional assumptions.

### Maximum Likelihood Estimation

With uncensored TTF data, parameters can be estimated via maximum likelihood. When right censoring is present, each observation's likelihood contribution differs:
- If failure occurs at \(t\), it contributes density \(f(t)\).
- If censored at \(c\), it contributes survival probability up to \(c\), namely \(R(c)\).

The general likelihood for independent observations takes the form:

\[
L(\theta)=\prod_i f(t_i;\theta)^{\delta_i}
R(t_i;\theta)^{1-\delta_i}
\]

Where \(\delta_i=1\) if failure is observed and \(\delta_i=0\) if censored. Parameter \(\theta\) is chosen to maximize the likelihood. This formula assumes appropriate sampling and censoring; dependent data or competing risks require different models.

### Goodness-of-Fit Checks

Do not pick a model just because the curve looks like it fits. Check:
- Probability plots or survival plots.
- Comparison of the KM curve against the model curve.
- Residuals and deviation patterns.
- AIC/BIC or fit criteria when comparing models on the same data.
- Parameter confidence intervals.
- Stability when removing or adding data subsets.
- Engineering knowledge of failure mechanisms and test conditions.

A model with a lower AIC does not automatically make physical sense or apply to another environment. Combine fit statistics with engineering understanding.

### Avoiding Over-Extrapolation

If a test lasted only 200 hours but you need to predict reliability at 10,000 hours, results can depend heavily on tail and hazard assumptions. Clearly distinguish what was directly observed from what is model extrapolation. Extending test duration, adding units, testing under appropriate conditions, or gathering field data may be necessary.

## 13. From TTF Distribution to MTTF and Mission Failure Probability

MTTF is the expected time to failure. For a continuous distribution with non-negative times:

\[
MTTF = E[T] = \int_0^\infty R(t)\,dt
\]

If you only observe up to a finite time and many entities are censored, you cannot compute the full MTTF by averaging the observed failure times. Doing so omits surviving entities and typically underestimates lifetime. Restricted mean survival time within a finite window can be estimated where appropriate.

### Mission Failure Probability

For mission time \(t_m\), the probability of at least one failure for a non-repairable entity during the mission is:

\[
P(T\leq t_m)=1-R(t_m)
\]

If \(R(1000)=0.99\), the probability of failure before or at 1,000 hours under the model is 1%. This is a probability for a defined entity and conditions, not a downtime ratio.

### Reliability and Availability

Reliability and availability are two distinct quantities:
- Reliability \(R(t)\) generally measures the probability of failure-free operation over a continuous interval starting from a baseline point.
- Availability measures the probability or proportion of time a system is ready to deliver its function at a point or over a window, potentially accounting for repair and recovery.

A service might fail frequently yet recover very quickly, leading to high availability but low mission reliability. Conversely, a device that fails rarely yet takes days to repair when broken can have lower availability than expected.

Do not derive availability directly from \(R(t)\) without a repair/recovery model and downtime definition.

## 14. Combining Component Reliabilities

A system with multiple components can be modeled using a reliability block diagram or logical structure, provided independence assumptions and system behavior on component failure are stated.

### Series System

If all components must operate for the system to operate and component failure times are independent:

\[
R_{\mathrm{series}}(t)=\prod_{i=1}^{n}R_i(t)
\]

For example, a journey requires gateway, service, and database; if any required component fails, the journey fails, so the chain's reliability is usually lower than each individual component's reliability.

### Parallel System

If the system stays operational as long as at least one redundant component operates and failures are independent:

\[
R_{\mathrm{parallel}}(t)=1-\prod_{i=1}^{n}[1-R_i(t)]
\]

This formula only holds when redundancy truly functions and failures are independent. Components sharing power, network, control plane, or data can create common-cause failures, making real-world reliability lower than predicted.

### Common-Cause Failure Examples

Two database replicas on two different nodes do not provide full redundancy if:
- The same zone goes down.
- The same network fabric fails.
- The same credential expires.
- The same misconfiguration is rolled out to both.
- The same storage backend corrupts.

When evaluating system reliability, do not multiply \(R_i(t)\) values if independence is unreasonable. Model shared dependencies, failure domains, and failover mechanisms explicitly.

## 15. Connecting TTF Distributions to Reliability Testing

TTF data can be collected from multiple test types, each carrying different meaning.

### Soak/Endurance Tests

Run workloads for extended durations to detect cumulative defects, resource leaks, age-related degradation, and periodic errors. Time units can be operating hours, request counts, or cycle counts. Record exposure clearly to compare across runs.

### Fault Injection

Some experiments intentionally inject faults to measure probability or time to specific events. TTF in fault injection does not necessarily represent natural production failures; it reflects time to failure under injected fault conditions.

### Failover and Recovery

You can analyze journey time to failure, detection time, switchover time, and recovery time. These quantities should not be merged into a single TTF if event definitions and start milestones differ.

### Load/Stress Tests

Increase load to identify regions where failure probability or error ratio rises. The time axis may not be the primary factor; workload intensity and exposure also need to be modeled. Do not use TTF at one load level to draw conclusions about another load level.

### Stratifying Data

If multiple environments or versions are pooled, the aggregate distribution can mask differences:
- Build/version.
- Instance type.
- Region/zone.
- Workload profile.
- Tenant or request type.
- Dependency version.
- Temperature, power, or network conditions for physical systems.

Compare groups under matching conditions or use models with covariates. Do not pool data just to increase sample count if groups are non-equivalent.

## 16. Practical Example: Estimating Reliability from a Test

Suppose a team tests 10 identically configured instances in a staging environment. Each instance is tracked until its first failure or until the test window ends at 500 hours.

| Instance | Observation time (hours) | Event |
|---|---:|---:|
| I-01 | 90 | 1 |
| I-02 | 140 | 1 |
| I-03 | 210 | 1 |
| I-04 | 260 | 0 |
| I-05 | 310 | 1 |
| I-06 | 350 | 0 |
| I-07 | 420 | 1 |
| I-08 | 500 | 0 |
| I-09 | 500 | 0 |
| I-10 | 500 | 0 |

Event equal to 1 means the target failure was confirmed. Event equal to 0 means the observation was right-censored at that time.

### Interpretation

- There are 5 observed failures within the window.
- There are 5 entities still alive when censored.
- Do not assign a failure time of 500 hours to the 5 surviving entities.
- Censored entities contribute their observed survival time.
- Reliability at 500 hours can be estimated with Kaplan–Meier; calculate the risk set at each failure time and report confidence intervals.

If the team merely takes the mean of the 5 failure times (90, 140, 210, 310, 420), the result is not an unbiased MTTF for the whole population. It ignores 5 observations that survived at least up to 500 hours.

### Decisions by Mission Time

Suppose the requirement is that the probability an instance experiences no failure during a 300-hour mission must reach a target level. The team must:
1. Verify the failure event definition and whether workload conditions are representative.
2. Estimate \(\hat R(300)\) using an appropriate method.
3. Compute the confidence interval or one-sided lower bound.
4. Compare the lower bound against the target.
5. Check censoring data and the number of entities remaining in the risk set at 300 hours.
6. State limitations due to having only 10 instances and a staging environment.

If the lower bound is below the target or the confidence interval is too wide, the appropriate conclusion is insufficient evidence, not automatically claiming the system failed or passed.

## 17. Common Pitfalls

**Treating test end time as failure time.** Entities still running when the test stops are right-censored, not failures at that timestamp.

**Analyzing only failed entities.** Ignoring surviving data biases estimates. Use survival methods that support censoring.

**Confusing \(R(t)\) with availability.** Reliability is failure-free probability over a mission; availability accounts for repairability and recovery time.

**Confusing hazard with cumulative failure probability.** Hazard is a conditional rate on surviving units; \(F(t)\) is cumulative failure probability.

**Defaulting to exponential.** Constant hazard is an assumption that must be checked. Wear-out or early failures may require Weibull or other models.

**Reporting MTTF as the mean of observed failure times.** When censoring exists, this calculation ignores surviving entities and can underestimate lifetime.

**Extrapolating far beyond the test window.** Reliability at long missions can depend heavily on tail shape and model assumptions. Disclose extrapolations and uncertainty.

**Pooling non-equivalent groups.** Different versions, zones, or workloads may have different hazards. Stratify or adjust the model.

**Omitting confidence intervals.** Point estimates do not show certainty. Report sample size, risk set, and confidence bounds.

**Counting requests as independent entities.** Many requests on the same instance may share dependence on instance state. Choose the appropriate analysis unit and examine clustering.

**Ignoring competing risks.** Entities leaving the test for another reason may not be independent censoring. Record reasons and pick an appropriate method.

## 18. Checklist for TTF and \(R(t)\) Analysis

- [ ] Unit of analysis and start milestone are defined.
- [ ] Failure event has clear criteria and an evidence source.
- [ ] TTF, TTR, TBF, MTTF, and MTBF are distinguished.
- [ ] Duration and event/censor indicator are recorded accurately.
- [ ] Right, left, and interval censoring are distinguished if present.
- [ ] Censoring reasons are recorded and the non-informative censoring assumption is examined.
- [ ] \(F(t)\), \(R(t)\), \(f(t)\), and \(h(t)\) are interpreted correctly.
- [ ] Exponential/Weibull/lognormal model or non-parametric estimator is chosen with justification.
- [ ] Fit, residuals, and failure mechanisms are checked before extrapolating.
- [ ] Kaplan–Meier is computed with accurate risk sets and censoring.
- [ ] Confidence intervals, sample sizes, and uncertainty levels are reported.
- [ ] Mission time and reliability target are clearly stated.
- [ ] Reliability is not confused with availability or request success SLIs.
- [ ] Multi-component systems state independence assumptions and common-cause failure considerations.
- [ ] Data is stratified by version, environment, and workload when needed.
- [ ] Test duration limits and extrapolated portions are disclosed.
- [ ] Conclusions rely on evidence and confidence bounds, not point estimates alone.

Time-to-failure distributions and the reliability function \(R(t)\) turn failure observations from tests into quantitative evidence about operational capability over time. When failures are defined consistently, censored data is handled properly, models are chosen according to failure mechanisms, and confidence intervals are reported alongside estimates, teams can evaluate reliability at mission time, compare configurations, and make grounded testing decisions.
