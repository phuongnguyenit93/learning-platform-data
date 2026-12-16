# Confidence Intervals for Error Rate or Recovery Time Estimates

A single reliability test observes only a sample of system behavior. Running 1,000 requests and seeing 20 failures yields an observed error rate of 2%; that does not prove the true error rate of all requests under similar conditions is exactly 2%. Running three failover drills with recovery times of 42, 51, and 68 seconds gives a sample mean of 53.7 seconds; that number alone does not indicate estimate uncertainty or the likelihood of the next drill exceeding the RTO threshold.

**A confidence interval (CI)** represents sampling uncertainty around an estimate. In reliability testing, CIs help interpret error rates, successful recovery rates, recovery times, and latency percentiles. They support evidence-based decisions when comparing against SLIs/SLOs, RTO/RPO, or acceptance criteria.

CIs cannot fix mismeasured data, unrepresentative samples, or mutually dependent trials. For meaningful conclusions, first define the observation unit, sampling method, failure definition, recovery timestamps, and test conditions. Only then select an appropriate estimation and confidence interval method.

## 1. Point Estimates and Confidence Intervals

A point estimate is a single number computed from a sample. For instance, in n valid trials with x failures, the sample error rate is:

    p̂ = x / n

Point estimates are easy to read but convey no uncertainty. Two results with the same 2% error rate can carry very different confidence:

- 2 errors in 100 trials: small sample, uncertainty range is typically wide.
- 200 errors in 10,000 trials: much larger sample, uncertainty range is typically narrower if observations are sufficiently independent and representative.

A confidence interval consists of a lower bound and an upper bound. At a 95% confidence level, the CI construction procedure is designed so that if the sampling and interval calculation process were repeated many times under the same conditions, the resulting intervals would cover the true parameter roughly 95% of the time. Once a specific interval has been calculated, do not interpret it as a 95% probability that the fixed parameter lies inside that exact interval; the parameter is treated as fixed, while the interval varies with the sample.

A narrow CI indicates a more precise estimate under the chosen model. A wide CI indicates substantial remaining uncertainty. A CI does not by itself say whether a system is good or bad; it must be compared against pre-defined engineering thresholds or service targets.

## 2. Defining the Correct Observation Unit and Denominator

Before computing an error rate, specify what each observation represents. Reliability testing can involve multiple units:

- A valid request from the client perspective.
- An accepted business transaction.
- A fault injection run.
- An independent failover.
- A database or broker recovery.
- An instance exposure interval.

Never mix these units into the same denominator. For example, 10,000 requests during one failover are not equivalent to 10,000 independent failovers. Requests during a single incident typically share network, database, cache, and background load state; they can be strongly correlated.

The denominator must exclude observations outside the SLI definition, but exclusion rules must be documented. For instance, if an SLI measures valid user-submitted requests, internal health checks or requests rejected by input validation can be excluded per contract. Never exclude timeouts, dependency errors, or failed requests merely because they worsen the rate.

For requests with retries, clarify whether you are measuring:

- Attempt failure rate.
- Rate of business operations ultimately failing after all retries.
- Rate of operations completing within the user deadline.

These three metrics answer different questions. An operation may have three failed attempts before succeeding on the fourth; attempt failure rate is high while business operation success rate still passes. Conversely, retries may make a request succeed past the deadline and still count as a failure under a timeliness SLI.

## 3. Confidence Intervals for Error Rates

Suppose each trial has two outcomes: error or no error. If trials are independent, under identical conditions, and share a constant failure probability p, the failure count X can be modeled by a binomial distribution:

    X ~ Binomial(n, p)

Where n is the number of valid trials and p is the failure probability to estimate. The point estimate is p̂ = x/n.

### Wilson Interval

The Wilson interval is often a good practical choice for binomial proportions, especially with moderate samples or proportions near 0 or 1. It avoids issues of the simple Wald interval, such as negative lower bounds or upper bounds exceeding 1 on small samples.

With z as the normal quantile corresponding to the confidence level, the Wilson interval has center and half-width:

    center = (p̂ + z²/(2n)) / (1 + z²/n)

    half_width =
      z × sqrt(p̂(1-p̂)/n + z²/(4n²)) / (1 + z²/n)

The interval is center ± half_width, bounded within [0, 1]. For a two-sided 95% CI, z is approximately 1.96.

### Clopper–Pearson Interval

The Clopper–Pearson interval is an exact binomial interval based on the binomial distribution and generally guarantees coverage of at least the nominal level. It is useful when sample sizes are small or error counts are very low, though it can be conservative and wider than Wilson.

### Why Not Default to Wald

The Wald interval is commonly written as:

    p̂ ± z × sqrt(p̂(1-p̂)/n)

This formula relies on normal approximation and can perform poorly when n is small or p is near 0/1. In particular, if 0 errors are observed, the width computed by this formula is 0, creating the false impression that the error rate is known exactly. Use Wilson or exact intervals for rare error rates.

## 4. Example: Interpreting Error Rate with a CI

Suppose a test generates 1,000 valid requests under defined load. 20 requests fail to complete before the deadline:

    n = 1,000
    x = 20
    p̂ = 20 / 1,000 = 0.02 = 2%

Reports should not simply state "the error rate is 2%." State the method and confidence interval, e.g., "estimated 2.0%; two-sided 95% Wilson CI is approximately 1.3% to 3.1%" (illustrative rounded values). This interval shows the error rate is compatible with a range of values around 2%; the sample has not pinpointed the true rate to one decimal place.

If the target is an error rate no greater than 1%, the 95% CI above does not support a pass verdict because both the point estimate and lower bound exceed 1%. If the target is no greater than 4%, the 3.1% upper bound lies below 4%, so evidence from this sample is consistent with that criterion, provided sampling assumptions and test conditions are valid.

Decision rules must be defined beforehand. You might require the CI upper bound not to exceed the threshold to declare a pass, or use an agreed one-sided acceptance rule. Do not pick the interpretation rule after seeing the CI.

## 5. When Zero Errors Are Observed

Seeing zero errors in a sample does not prove the failure probability is 0. Given n independent trials with zero errors, the approximate "3/n" rule yields the one-sided 95% upper bound for the error rate:

    p_upper ≈ 3 / n

Example:

| Zero-error trials | Approximate 95% upper bound |
| ---: | ---: |
| 100 | 3% |
| 1,000 | 0.3% |
| 10,000 | 0.03% |
| 100,000 | 0.003% |

This is an approximation for zero-error cases with independent observations. For small samples or high precision requirements, use exact binomial bounds. If 100 failovers all succeed, the data remains compatible with a failure rate of several percent; do not report "failover succeeds 100% in all cases."

To demonstrate a low failure rate, you need enough independent trials. Increasing the request count within a single incident does not necessarily replace increasing the number of independent drills, because requests in the same incident may share a common cause.

## 6. Choosing Sample Size for Desired Precision

Sample size should be determined beforehand based on expected proportion, acceptable margin of error, and confidence level. Using a normal approximation for proportions, a preliminary formula is:

    n ≈ z² × p(1-p) / e²

Where:

- z is the quantile for the confidence level.
- p is the expected rate from prior data or a planning assumption.
- e is the desired half-width of the interval.

If p is unknown, using p = 0.5 yields the largest conservative sample size under this formula. This formula is only a planning step; for rare errors, small samples, or dependent observations, use more accurate methods and adjust for test design.

For example, to estimate an error rate around 2% with an absolute margin of about 1 percentage point at 95% confidence, the preliminary formula with p = 0.02 gives roughly 753 independent observations. That number does not guarantee enough independent fault injections if requests are clustered inside a few runs.

During planning, also account for:

- Runs discarded due to test infrastructure errors.
- Very low failure rates and the number of events needed to bound the upper limit.
- Stratification by request type, region, or configuration.
- Run-to-run variability.
- Time budget and cost of controlled fault creation.

Do not stop a test immediately when results look "good" before reaching the pre-registered sample size and stopping rule. Continuously peeking at the CI and stopping the moment bounds clear a threshold distorts nominal statistical coverage.

## 7. CIs for Recovery Time

Recovery time is typically a continuous, right-skewed variable: many fast recoveries, plus some prolonged ones due to retries, failovers, rebuilds, or reconciliation. The mean can be pulled upward by a few very slow runs; medians and high percentiles can describe typical behavior and distribution tails better.

For each independent drill, define:

- Start milestone: when the fault is confirmed or when the service drops out of service criteria.
- End milestone: when the end-to-end business flow returns within criteria, not just when the process reports healthy.
- Rules for handling partial outage durations.
- Test conditions, load, version, topology, and fault type.
- Maximum drill deadline.

If recovery times across trials are t₁, t₂, ..., tₙ, you can estimate the sample mean or median. The CI must match the objective:

- CI of the mean: useful when total cost or expected time is the primary metric; watch for skewed distributions and outliers.
- CI of the median: useful for describing typical recovery and less sensitive to extreme values.
- CI of high percentiles like p90/p95: useful when tail experience matters, though usually requiring larger samples.

Never use a CI of the mean to conclude directly that p95 recovery time meets RTO. The statistic and the threshold must match.

## 8. Choosing a CI Method for Recovery Time

### Mean-Based t-Interval

If times are independent, not heavily skewed, and free of dominant outliers, you can use:

    mean ± t_(n-1, 1-α/2) × s / sqrt(n)

Where mean is the sample mean, s is the sample standard deviation, and t is the Student's t quantile. For small samples, t is larger than z to reflect uncertainty in estimating standard deviation.

If the recovery time distribution is heavily skewed, t-intervals can be unreliable on small samples. Inspect histograms, box plots, or quantiles; consider bootstrap or appropriate models.

### Bootstrap

Bootstrap resamples with replacement from observed trials, recalculates the statistic of interest many times, and uses percentiles of the bootstrap distribution as bounds. It works for medians, percentiles, or before/after differences when avoiding normal approximations.

Bootstrap reflects only variability captured in the sample. If trials cluster by day, region, or incident wave, do not resample individual requests independently. Bootstrap by the appropriate independent unit, such as by drill or by day cluster.

### Log-Transform

Recovery times are typically positive and right-skewed. In some cases, taking the log of time and computing an interval for the log mean is more appropriate; when back-transformed, the interval becomes a multiplicative interval on the original scale. State clearly whether you are estimating the geometric mean or another metric, and do not interpret it as a CI of the arithmetic mean.

### Percentiles and Order Statistics

CIs for medians or percentiles can be constructed from order statistics and the binomial distribution, or via bootstrap. With small samples, the CI for p95 may be very wide or undefined usefully due to too few tail observations. Report sample size alongside the interval rather than merely stating "p95 passed."

## 9. Censored Recovery Times

A drill may remain unrecovered when the observation timeout expires. For example, a test stops after 10 minutes while the service still has not met criteria. Do not drop that run from the dataset or assign a recovery time of exactly 10 minutes; the true time is greater than 10 minutes by an unknown amount.

This is a right-censored observation. Survival analysis handles this type of data. Kaplan–Meier estimates the probability of remaining unrecovered over time; from there, the time-to-recovery distribution and survival-curve CIs can be estimated.

If all trials recovered, simpler methods may suffice. If several trials remained unrecovered at the end point, retain the censored observations and use an appropriate method. Never average only successful recoveries because that introduces optimistic bias.

For instance, out of 10 failovers, 8 recover within 60 seconds while 2 remain unrecovered when the test stops at 120 seconds. Reports must retain the 2 unrecovered runs as censored data and state the observation deadline. Do not report "42-second average" by dropping those two runs.

## 10. Comparing Recovery Time Against RTO

RTO is the maximum allowed duration to restore a service under agreed definitions. Distinguish between:

- Time until dependency process reports healthy.
- Time until client reconnects.
- Time until first successful request.
- Time until business flows and SLIs return within criteria.

For service objectives, the last milestone is typically most meaningful. If RTO is 60 seconds, a trial where the process is healthy in 20 seconds yet business requests only succeed after 75 seconds still violates RTO.

When comparing against RTO, you can use:

- Proportion of trials recovering within RTO with a binomial CI.
- CI of the median or quantile of recovery time.
- Survival analysis if trials remained unrecovered when observation ended.

If the requirement is "at least 99% of recoveries within 60 seconds," a CI of mean recovery time is insufficient. Estimate the probability of completing before 60 seconds or the RTO breach rate and its corresponding CI.

## 11. Independence, Correlation, and Experimental Design

Independence assumptions are easily violated in reliability testing:

- Many requests traverse one instance and one connection pool.
- Multiple measurements fall within a single outage wave.
- Consecutive drills share caches, data, or replica state.
- Runs on the same day experience the same background load or dependency version.
- Retried requests are multiple attempts of the same business operation.

Treating all requests as independent makes CIs artificially narrow. Choose the analysis unit fitting the question. When evaluating request error rate in a window, request can be the unit provided cluster correlation is handled or robust methods are used. When evaluating failover capability, the unit is typically the independent drill.

Ways to improve design:

- Repeat across multiple independent drills and different times.
- Stratify by region, fault type, version, and load level.
- Reset data and state per defined procedure.
- Record seed, Run ID, and config revision.
- Avoid running multiple interacting faults concurrently if the goal is measuring each fault individually.
- If testing fault interactions, design a combination matrix and analyze each combination.

## 12. Comparing Before and After a Change

When evaluating a fix, CIs can show how much error rate or recovery time changed. Keep conditions equivalent between both groups:

- Same fault type, load, data, topology, and measurement window.
- Document application version, configuration, and dependencies.
- Use identical failure and recovery definitions.
- Repeat enough times in both groups.
- Where possible, pair runs by seed, time, or equivalent configuration.

With paired data, analyzing pairwise differences often removes shared variability. For example, if the same fault profile runs on old and new builds under equivalent conditions, compute recovery time differences for each pair and build a CI for the difference.

Do not conclude a new build is better merely because two groups' CIs overlap slightly or heavily. Directly estimate the difference or ratio of interest and its CI. "Not statistically significant" does not mean two versions are equivalent either; proving non-inferiority requires a pre-defined non-inferiority margin.

## 13. Reading CIs Alongside SLIs/SLOs and Acceptance Criteria

Suppose the target is an error rate no greater than 1%. You might stipulate:

- **Clear pass:** CI upper bound of error rate is at or below 1%.
- **Clear fail:** CI lower bound is above 1%.
- **Insufficient evidence:** CI crosses the 1% threshold.

This is an illustrative decision rule. Teams must decide beforehand between one-sided or two-sided CIs, confidence levels, handling of multiple SLIs, and sample size requirements.

If the CI crosses the threshold, do not automatically declare pass or fail. You may need larger samples, more independent runs, or a measurement design review. If hard gates exist—such as confirmed data loss—one evidenced breach can still fail a test even if the overall error rate CI remains wide.

For recovery time, if RTO is 60 seconds and the 95% CI for the median is 45–58 seconds, the result supports that the median lies below RTO, but does not prove every recovery finishes under 60 seconds. If the target is p95 under 60 seconds, you need the CI of p95 or exceedance probability, not the CI of the median.

## 14. Combined Example: RTO Breach Rate

A team runs 200 independent failover drills under the same fault profile. 7 fail to recover within 60 seconds:

    n = 200
    x = 7
    p̂ = 7 / 200 = 3.5%

Here p is the probability of a drill breaching RTO. Reports should use a Wilson or Clopper–Pearson CI for the 3.5% rate, stating whether it is two-sided or one-sided and the confidence level. If the SLO requires fewer than 1% of drills to breach RTO, the point estimate already exceeds the target; do not cite mean recovery time to mask the breach rate.

At the same time, report the time distribution of the 193 recoveries within limit, including two subgroups: near-threshold recoveries and very fast recoveries. If any runs stopped at the 120-second limit without recovering, retain them as censored observations rather than dropping them from the analysis.

## 15. Common Pitfalls

- Reporting only point estimates without uncertainty intervals.
- Using Wald intervals for very low error rates or zero errors.
- Interpreting 0 errors as a 0 failure probability.
- Treating requests within the same outage as independent trials.
- Changing denominators or exclusion rules after seeing results.
- Dropping incomplete recoveries from timing statistics.
- Using a mean CI to conclude on p95 or RTO compliance probability.
- Picking the CI method after checking which yields favorable bounds.
- Stopping sample collection as soon as a CI touches a threshold without a pre-defined sequential rule.
- Confusing a wide CI with a definitely unstable system; a wide CI first indicates imprecise evidence.
- Confusing a narrow CI with an unbiased result; large samples can still be wrong if measurements are flawed.
- Comparing two separate group CIs instead of computing a CI of the difference when comparing versions.

## 16. Checklist for Planning and Reporting CIs

- [ ] Statistical question and target parameter are clearly defined.
- [ ] Observation unit, denominator, failure definition, and retry rules are documented beforehand.
- [ ] Test conditions, load, fault profile, version, and measurement window are controlled.
- [ ] Sample size and stopping rules are specified before viewing results.
- [ ] Confidence level and CI method suit the data type.
- [ ] Binomial proportions use Wilson or exact methods where appropriate.
- [ ] Zero observed errors are reported with an upper bound, not concluded as zero probability.
- [ ] Recovery times have clear start/end milestones and censoring rules.
- [ ] Runs unrecovered at deadline are retained in the analysis.
- [ ] Correlation by request, instance, incident wave, or day is considered.
- [ ] Before/after comparisons use equivalent conditions and difference CIs where needed.
- [ ] CIs are interpreted alongside pre-defined SLOs/RTOs and hard gates.
- [ ] Reports include point estimate, lower/upper bounds, sample size, method, and limitations.

Confidence intervals help interpret uncertainty in error rates and recovery times, but they are only reliable when sampling design and measurements are sound. Define the observation unit, retain incomplete recoveries, pick the proper method for rates or durations, and compare CIs against agreed thresholds. Doing so ensures conclusions on SLIs/SLOs and RTO/RPO clearly express what has been proven, what remains uncertain, and what further evidence is needed.
