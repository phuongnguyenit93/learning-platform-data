# Determining Minimum Sample Size and Handling Low-Traffic Systems

**Chapter: Canary Deployment**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. Canary routes a portion of production traffic to a new version while the remainder continues using the stable version. The operations team observes the quality of both groups before increasing traffic share or completing the release.

Decisions to ramp up traffic must rely on sufficiently representative data. In low-request systems, an error-free interval may simply reflect a sample size that is too small. This lesson guides you through defining the observation unit, baseline, minimum detectable effect, sample size, collection duration, and ways to supplement evidence when traffic is low.

## 1. What question does sample size answer?

Sample size is the number of observations required to evaluate a metric with a chosen level of certainty. In Canary, common questions include:

- Has the new version's error rate increased compared to the stable version?
- Does p95 or p99 latency exceed acceptable limits?
- Has the success rate of payments, sign-ups, or job processing dropped?
- Have enough requests, users, or transactions been observed to increase traffic?

No single minimum sample count works for every service. Sample size depends on:

1. **Baseline:** the normal level of the metric before release.
2. **Minimum Detectable Effect (MDE):** the smallest operationally meaningful change the team wants to detect.
3. **Significance level (alpha):** the probability of accepting a false positive alert per test design.
4. **Power:** the probability of detecting the defined change if it actually occurs.
5. **Observation unit:** request, user session, account, transaction, or job.
6. **Traffic allocation:** Canary vs. Stable ratio, along with independence across observations.
7. **Representativeness:** time of day, routes, regions, user types, and data types covered.

Sample size is only meaningful when sampling methods and metrics align with the risk being guarded against. Tens of thousands of requests to a simple health endpoint cannot replace a few hundred real checkout transactions if the metric you need to protect is checkout success rate.

## 2. Choose the metric and observation unit before calculating samples

Before calculating, clearly define the numerator, denominator, and comparison groups.

| Metric | Numerator / measured value | Denominator / observation unit | Notes |
|---|---|---|---|
| HTTP 5xx rate | Count of 5xx requests | Total valid requests | Distinguish client, dependency, and version errors |
| Timeout rate | Count of timed-out requests | Total requests eligible to timeout | Use identical timeout policies for both groups |
| Transaction success rate | Completed transactions | Validly initiated transactions | Track by transaction ID; avoid counting retries as new transactions |
| Job success rate | Jobs completed on time | Jobs accepted for processing | Differentiate job types and complexity |
| Session failure | Failed or state-lost sessions | Active sessions | One user may send many requests within a single session |
| Latency | Response time | Representative request set | Compare distributions and percentiles, not just averages |
| CPU/memory | Utilization over time | Pod or time interval | Must compare under equal load and workload mix |

Choose the observation unit based on how versions are distributed:

- If the load balancer selects a version per request and requests are nearly independent, request can be an appropriate unit.
- If a user is pinned to one version for an entire session, the assignment unit may be user or session.
- If a tenant or account issues many related requests, account for intra-tenant correlation.
- For transactions with multiple retries, define one logical transaction and track its full lifecycle.

Do not treat repeated requests from the same user as fully independent when their behaviors correlate. When assigning by user, tenant, or session, calculate sample size in those independent units or adjust for clustering effects.

## 3. Establishing baseline and minimum detectable effect

The baseline should come from the Stable version under load conditions comparable to Canary. Use a recent window long enough to cover hourly, day-of-week, and traffic-type variations.

Example:

- Stable HTTP 5xx rate: 1%.
- Team wants to detect an increase to 2%.
- Absolute difference to detect: 1 percentage point.
- Two-sided alpha: 5%.
- Target power: 80%.

This is a calculation example for a binary error-rate metric. Moving from 1% to 2% is the MDE in this example, not a universal threshold for every system. For payments or data safety, a smaller increase may already be unacceptable; a smaller MDE generally demands more samples.

Distinguish two ways of phrasing change:

- **Absolute difference:** from 1% to 2% is an increase of 1 percentage point.
- **Relative change:** from 1% to 2% is a 100% increase in error rate over baseline.

In Canary, explicitly specify the phrasing to avoid misconfiguring thresholds.

## 4. Calculating sample size for a single proportion

If the goal is estimating one proportion within margin of error E at a chosen confidence level, the approximate formula for independent samples is:

```text
n ≈ z² × p × (1 - p) / E²
```

Where:

- `n` is the number of observations to collect.
- `p` is the expected proportion.
- `E` is the desired absolute margin of error.
- `z` is the factor for the confidence level; for a two-sided 95% confidence interval, z is approximately 1.96.

When p is unknown, use p = 0.5 for a conservative estimate since p(1-p) reaches its maximum at 0.5.

For example, to estimate an unknown rate to within roughly ±1 percentage point at 95% confidence:

```text
n ≈ 1.96² × 0.5 × 0.5 / 0.01²
  ≈ 9,604 observations
```

If the metric is a rare error and the baseline is roughly known, you can use expected p for a smaller estimation sample. However, when you need to **compare two versions and detect an error increase**, compute sample size for comparing two proportions rather than relying only on the single-proportion formula.

For small error rates, do not rely solely on normal approximations when expected error counts are very low. Use Wilson or exact binomial confidence intervals to express uncertainty.

## 5. Calculating sample size to compare Canary and Stable

For two independent groups with equal sample allocation and a proportion metric, a commonly used approximation is:

```text
n per group ≈
[ z(1-α/2) × √(2 × p̄ × (1-p̄))
  + z(1-β) × √(p0 × (1-p0) + p1 × (1-p1)) ]²
/ (p1 - p0)²
```

Where:

- `p0` is the baseline error rate.
- `p1` is the new error rate to detect.
- `p̄ = (p0 + p1) / 2`.
- `α` is the significance level.
- `1-β` is power.
- `n` is the required observations per group under equal allocation.

For example, with a 1% baseline, detecting an increase to 2%, two-sided alpha 5%, and 80% power, the approximation yields roughly **2,300 observations per group**. This is an illustrative figure for two independent groups, unadjusted for clustering, correlation, or repeated peeking during rollout.

When Canary receives only 5% of traffic, the Canary group accumulates samples more slowly. By the time Canary has 2,300 valid requests, Stable will have received the bulk of remaining traffic; ensure Stable is also sampled over the same time window and equivalent conditions.

When allocation ratios between the two groups differ sharply, optimal sample sizes no longer follow the equal-allocation formula above. Use statistical tools supporting unequal allocation or set minimum sample counts for each group upfront. Never assume a massive Stable sample compensates for an undersized Canary sample.

## 6. Estimating time to reach sample size under low traffic

Once total valid request rate and Canary traffic ratio are known, collection time can be estimated:

```text
Canary sample rate = Total request rate × Canary ratio
Time to sample = Canary sample size / Canary sample rate
```

Example requiring 2,300 Canary requests:

| Total valid traffic | Canary weight | Canary rate | Estimated time |
|---:|---:|---:|---:|
| 1 request/sec | 5% | 0.05 requests/sec | About 12.8 hours |
| 1 request/sec | 10% | 0.10 requests/sec | About 6.4 hours |
| 0.2 requests/sec | 5% | 0.01 requests/sec | About 64 hours |
| 0.2 requests/sec | 20% | 0.04 requests/sec | About 16 hours |

These are ideal estimates assuming steady traffic, all requests valid, and exact weight distribution. Actual time may be longer due to off-peak hours, session affinity, unrandomized routes, requests filtered out of metrics, or traffic concentrated among a few users.

Increasing Canary weight gathers samples faster but also increases the number of users potentially impacted. Only increase the ratio when operations accept higher exposure and existing guardrails are verified.

Do not pick a Canary ratio just to reach sample size quickly. Determine maximum acceptable risk first, then compute the corresponding observation time.

## 7. Reading confidence intervals and handling zero errors

Observed results should be read alongside confidence intervals. A 0/100 error rate does not prove the version is bug-free; it only states that no errors were observed in 100 samples.

When zero error events occur across n independent observations, the "3/n" rule of thumb approximates the 95% upper bound on the error rate:

```text
95% upper bound ≈ 3 / n
```

Examples:

| Observations | Recorded errors | Approximate 95% upper bound |
|---:|---:|---:|
| 100 requests | 0 | 3% |
| 300 requests | 0 | 1% |
| 1,000 requests | 0 | 0.3% |
| 3,000 requests | 0 | 0.1% |

Thus, if Canary has only 100 requests and sees zero errors, there is insufficient evidence to conclude the error rate is below 0.1%. Proving a rarer error rate requires a substantially larger sample or combining other verification methods.

Report simultaneously:

- Canary and Stable request counts.
- Error counts and error rates.
- Confidence intervals for each group or the difference between groups.
- Collection window and traffic distribution.
- Covered routes, regions, or user classes.

For rare rates, use Wilson or exact binomial intervals instead of relying solely on normal approximations. If the confidence interval still spans potentially harmful increases, treat the result as insufficient evidence.

## 8. Latency and non-proportion metrics require different sample sizing

Error-rate proportion formulas do not apply directly to p95/p99 latency, CPU, memory, or continuous values.

For latency:

- Compare distributions of Canary and Stable under equivalent load.
- Monitor p50, p95, p99, and SLO breach rate.
- Use histograms with appropriate buckets; avoid storing only a single average.
- Use bootstrapping or suitable statistical methods to estimate confidence intervals for percentiles.
- Ensure enough requests in the distribution tail; p99 of 100 requests rests on roughly one tail observation and is highly unstable.

For business metrics, pick logical units such as transactions, accounts, or jobs. One account sending thousands of requests does not equal thousands of independent users. For user- or tenant-level metrics, analyze by the actual assignment group.

Do not merge all routes into one rate if a critical route could be masked by high request volume on a low-risk route. Define metrics for critical paths prior to release.

## 9. Low traffic: options to strengthen evidence quality

When a system has low traffic, multiple approaches can be combined. Each answers a different question and has distinct limitations.

| Approach | How to apply | Value | Limitations |
|---|---|---|---|
| Extend Canary duration | Keep a small ratio across multiple operating cycles | Gathers more production samples and covers different hours/days | Prolonged release; may still lack samples |
| Controlled ratio increase | Step from 5% to 10% or 20% after guardrails pass | Accelerates sampling | Increases blast radius if version is buggy |
| Targeted cohort | Select internal staff, pilot tenants, or representative users | Tests rare flows and end-to-end experience | Not fully representative of all traffic |
| Synthetic monitoring | Generate periodic requests for critical paths | Verifies availability and business flows cleanly | Does not replace production user behavior; must avoid side effects |
| Shadow traffic | Mirror production requests to Green without returning Green responses to users | Compares behavior or latency without exposing responses | Can raise load; must block writes and side effects |
| Data replay | Replay anonymized requests in staging or isolated environments | Creates repeatable load and tests compatibility | Historical data may not reflect current production state |
| Load testing | Generate representative load in test environments | Checks capacity, saturation, and performance | Does not fully prove behavior under real production state |
| Offline checks | Unit, integration, contract, migration, and replay tests | Catches bugs before real traffic hits | Does not replace production Canary |

### 9.1. Extending time rather than increasing risk prematurely

If Canary gets only a few requests per hour, keeping a small ratio across multiple cycles can be safer than jumping to a large share immediately. Cover:

- Peak and off-peak hours.
- Weekdays and weekends if behavior differs.
- User types, tenants, and routes.
- Background tasks or scheduled batches.
- Token expiration, session refresh, or queue processing cycles.

Observation duration should align with business cycles. An application whose core job runs nightly cannot be fully validated in 30 minutes even after several API requests.

### 9.2. Conditional Canary ratio increases

Steps like 1%, 5%, 10%, 20%, 50%, 100% can be used, though this is only an example path. Each step requires:

1. Meeting defined guardrail thresholds.
2. Reaching minimum samples for the evaluated metric or explicitly noting missing evidence.
3. Zero critical errors, data corruption, or unintended side effects.
4. Adequate capacity for Canary to handle increased load.
5. Ability to halt or shift traffic back to Stable.

If traffic is scarce, 5% may receive only a handful of requests over many hours. Stepping up to 20% speeds up sampling but requires evaluating maximum impact if the version fails. You can scope Canary to a few pilot tenants to concentrate traffic while verifying that the cohort represents the target flows.

### 9.3. Safe shadow traffic and replay

Shadow traffic sends copied requests to Green while real responses still come from Blue. Ensure:

- Green requests do not write to production databases or trigger side effects.
- Actions like sending emails, payments, webhooks, publishing messages, and creating jobs are disabled or sandboxed.
- Sensitive data is handled per data protection policies.
- Duplicated load does not overload databases or downstream services.
- Results are matched by the same request ID and release ID.

Replay must use authorized data with sensitive fields scrubbed or pseudonymized as needed. Never replay production write operations as if they were fresh requests.

## 10. Avoiding false conclusions with low traffic or skewed allocation

The following situations can make Canary data unreliable:

- **Session affinity:** a 10% weight does not necessarily mean 10% of requests hit Canary; some sessions may send many requests to the same backend.
- **Unrepresentative traffic:** the test group hits only one route or account type, missing other flows.
- **Mismatched operating hours:** Canary runs at night while Stable is compared using daytime metrics.
- **Retries inflating samples:** one failing request retried multiple times creates multiple records and skews denominators.
- **Different traffic mixes:** Canary receives heavier or lighter requests than Stable.
- **Tiny tenant sample size:** a few large tenants dominate all metrics.
- **Repeated peeking:** continuously checking and stopping as soon as one snapshot looks favorable increases false-positive risk.
- **Missing metrics:** Green logs or traces lack release IDs, making versions indistinguishable.

Controls:

1. Use identical metric definitions and request filters for both groups.
2. Tag version, release ID, route, region, and cohort in telemetry.
3. Randomize at the right observation unit when infrastructure permits.
4. Compare similar traffic segments or stratify by route/tenant.
5. Deduplicate retries by request or transaction ID when calculating relevant metrics.
6. Predefine evaluation points, sample sizes, and stop thresholds.
7. If continuous monitoring is required, use sequential testing methods or pre-designed stopping rules; do not repeatedly apply the same fixed threshold test every minute.

## 11. Decision rules when samples are insufficient

Canary outcomes should have at least three states:

| State | Condition | Action |
|---|---|---|
| Pass | Sufficient samples, confidence intervals and guardrails within limits, zero critical bugs | Proceed to ramp traffic per planned steps |
| Fail | Breaches error threshold, data/safety error, or business metric drops past limit | Stop rollout, revert traffic to Stable, or roll back per runbook |
| Inconclusive | Insufficient samples, overly wide confidence interval, or unrepresentative traffic | Hold current ratio, extend observation, or gather supplemental evidence |

Never convert Inconclusive to Pass simply because no errors were observed. With small samples, lack of statistical significance may simply mean insufficient data.

An operational rule set should define:

- Immediate stop triggers for critical errors like data loss, authorization failures, or faulty transactions.
- Statistical thresholds for error rates, latency, and business metrics.
- Minimum sample size and maximum time window.
- Who holds authority to ramp traffic or halt the release.
- What to do if the window expires without enough samples.

If samples remain insufficient when the release window closes, you can leave the version on a small cohort, defer broad release, or add offline/shadow validation. Never jump to 100% merely to meet a release schedule.

## 12. Example Canary plan for a low-traffic service

Suppose an internal API averages 0.2 requests/second. The team wants to test whether the error rate climbs from 1% to 2%. Under simple assumptions of two independent groups, 5% alpha, and 80% power, the illustrative calculation requires roughly 2,300 requests per group.

If Canary receives only 5% of traffic:

- Expected Canary rate: 0.2 × 5% = 0.01 requests/second.
- Time to reach 2,300 requests: roughly 64 hours assuming continuous steady traffic.
- Must also verify peak hours, rare routes, sessions, and scheduled jobs.
- If actual traffic is lower or many requests are filtered out, duration will be even longer.

A viable plan could be:

1. Run unit, integration, contract, and migration tests first.
2. Use preview or shadow traffic to inspect responses and side-effect-free behavior.
3. Select a test cohort representative of core business flows.
4. Start a 5% Canary with strict stop thresholds.
5. Monitor sample counts, CIs, error rate, latency, session failures, and business metrics.
6. If samples remain short, hold the ratio or step up in a controlled manner after assessing blast radius.
7. Advance to the next step only when both statistical thresholds and operational conditions pass.
8. If the window ends without enough samples, record Inconclusive and choose the next release action based on risk.

These numbers only illustrate planning methodology. Recalculate using real baselines, acceptable MDE, traffic distribution, and actual assignment units.

## 13. Practice: designing sample size and handling low traffic

Execute in a lab or staging environment with test data. Use a service capable of weighted traffic splitting and version-tagged metrics.

**Step 1 – Select the metric**

- Choose a proportion metric, e.g., HTTP 5xx or successful transactions.
- Clearly define numerator, denominator, and observation unit.
- Record baseline from the Stable version.
- Choose the minimum detectable effect.

**Step 2 – Calculate sample size**

- Pick alpha and power aligned with risk level.
- Compute sample size for one proportion or comparing two proportions.
- Document independence assumptions, sample allocation, and confidence intervals.
- Check whether sample size is too small for rare errors.

**Step 3 – Estimate duration**

- Measure valid traffic rate across a representative window.
- Compute Canary rate by weight.
- Estimate time to reach sample size and add required hour/day cycles to cover.
- Compare required time against the allowed release window.

**Step 4 – Simulate low traffic**

- Set a small weight and observe sampling speed.
- Try raising weight by one step within the chosen blast radius limit.
- Compare time to sample and impacted traffic volume.
- Note effects of session affinity or skewed distribution.

**Step 5 – Supplement evidence**

- Generate synthetic requests for critical paths.
- Test shadow traffic with side effects disabled.
- Replay test data in an isolated environment.
- Distinguish supplemental test results from real production samples.

**Step 6 – Decide**

- Mark Pass, Fail, or Inconclusive.
- Simulate a failure scenario to confirm stop thresholds trigger.
- Practice shifting traffic back to Stable.
- Save sample sizes, CIs, durations, and decision rationale.

### Record sheet

| Item | Required entry |
|---|---|
| Metric | Numerator, denominator, and unit definitions |
| Baseline | Stable's rate or distribution |
| MDE | Smallest change to detect |
| Alpha / Power | Significance level and detection power |
| Sample size | Required Canary and Stable sample counts |
| Traffic | Request rate and Canary percentage |
| Duration | Estimated time and observation window |
| Confidence | Confidence intervals and assumptions |
| Representativeness | Routes, regions, tenants, users, and business cycles |
| Supplemental | Synthetic, shadow, replay, or load tests |
| Decision | Pass / Fail / Inconclusive and rationale |
| Rollback | Timestamps, actions, and recovery evidence |

## 14. Completion criteria

A Canary decision is well-founded when the operations team demonstrates:

- Metrics and observation units accurately reflect the risk under test.
- Baseline, MDE, alpha, and power are defined before inspecting outcomes.
- Sample size is computed for the metric type and traffic split method.
- Time to sample is estimated from real traffic rates.
- Confidence intervals and uncertainty are reported alongside error counts.
- Traffic is representative or sample limitations are explicitly documented.
- Synthetic, shadow, replay, and load tests are used appropriately without replacing production evidence.
- An Inconclusive state exists when samples are insufficient.
- Stop thresholds, rollback procedures, and decision owners are defined.
- Traffic is increased only when both statistical evidence and operational guardrails pass.

Canary is a risk-reduction process based on observing a new version on a slice of traffic. When traffic is low, decision quality hinges on choosing the right metrics, sample units, and observation windows. If data is still lacking, make uncertainty explicit and add appropriate evidence before expanding release scope.
