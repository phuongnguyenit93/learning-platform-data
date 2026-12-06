# Setting Minimum Observation Time and Minimum Sample Size Before Deciding

> **Lesson scope:** Quality Gates in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides setting minimum observation time and sample size before continuing, expanding, halting, or rolling back a release. It distinguishes operational Canary requirements from A/B testing, explains selecting measurement units, baselines, MDE, significance levels, and statistical power, and covers seasonality, late data, guardrails, and emergency stops.

## 1. Why Should Rollout Decisions Not Rely on Just a Few Minutes of Data?

When deploying v2 to 5% of traffic, a dashboard might show a low error rate in the first few minutes. That does not prove the new version is safe. Traffic might be too sparse, peak hours may not have occurred yet, rare transaction types may not have appeared, or users may not have completed their journeys.

Conversely, a few initial errors do not necessarily reflect a long-term trend. They could stem from test data, cache cold-starts, or a transient dependency hiccup. Making decisions on tiny samples invites two kinds of errors:

- **Promoting too early:** expanding a release without sufficient evidence, increasing the blast radius if bugs only trigger under high load, specific user cohorts, or scheduled jobs.
- **Rolling back too early:** discarding a good release due to a few random observations or an unrepresentative sample.

Quality gates must specify two distinct conditions in advance:

1. **Minimum observation time:** the minimum duration needed for the system to experience the required operating conditions.
2. **Minimum sample size:** the minimum number of valid observation units required for results to reliably support the defined decision.

Both conditions usually must be met together. Sufficient time with too few samples still lacks evidence. Reaching sample count quickly without crossing critical load/business cycles can also remain unsafe.

~~~text
              Start Canary / experiment
                         |
                         v
              Collect valid telemetry
                         |
              +----------+----------+
              |                     |
              v                     v
      Observation time         Sample size
           met?                   met?
              |                     |
              +----------+----------+
                         |
                   Both met?
                   /       \
                 No         Yes
                  |          |
                  v          v
              Continue     Check sample quality
             observing       + guardrails
                                |
                      +---------+---------+
                      |                   |
                    PASS              Violation /
                      |               bad data
                      v                   |
                  Decide                  v
               promote/hold         stop/rollback/
                                     investigate
~~~

**Safety stops always take priority.** Never wait for time or sample minimums if security flaws, wrong transactions, data loss, or critical guardrails are breached.

## 2. Distinguishing Observation Time and Sample Size

### 2.1. Minimum Observation Time

Observation time is the minimum window needed to catch time-dependent behaviors, such as:

- Peak and off-peak load.
- Weekday versus weekend differences.
- Scheduled batch jobs, crons, billing, or reconciliation.
- Cache warm-up, connection pool warm-up, and autoscaling.
- Time required to complete a business journey.
- Conversion or retention attribution windows.
- Replication lag, queue backlog, and downstream tasks.
- Token/session cycles or timezone-based traffic patterns.

A 15-minute Canary may catch startup failures and immediate 5xx errors, but cannot validate an overnight reconciliation job or a conversion needing 24 hours to materialize.

### 2.2. Minimum Sample Size

Sample size is the number of valid observation units to collect. The unit must match the question:

- Requests when evaluating latency or request error rates.
- Users when evaluating per-user conversion.
- Sessions when outcomes are defined per session.
- Orders/transactions when evaluating transactions.
- Tenants/clusters when treatment is applied by tenant or cluster.

Do not sum all requests as the sample size for a user-randomized metric if multiple requests come from the same user. Requests from the same user are correlated and are not independent like distinct randomization units.

### 2.3. Both Conditions Matter

| Scenario | Observation Time | Sample Size | Conclusion |
| --- | --- | --- | --- |
| 2 hours, 30 requests | May be insufficient | Too small | Continue collecting if no safety issues |
| 10 minutes, 50,000 requests | May miss load cycles | May suffice for some metrics | Do not auto-promote yet |
| 3 days, enough users & conversions | Likely met | Met | Proceed with planned analysis |
| 7 days, only 20 conversions | Likely met | Not met | Inconclusive or redesign needed |
| 5 minutes, severe payment failure | Not met | Not met | Stop immediately per safety policy |

Do not pick a universal number for all releases. Gates must reflect change type, risk level, traffic, business cycles, and impact if bugs escape to production.

## 3. Distinguishing Operational Canary Gates From A/B Experiment Gates

Both gate types can use duration and sample counts, yet their questions and methods differ.

| Criterion | Operational Canary | A/B Experiment |
| --- | --- | --- |
| Core question | Is the release stable and safe to receive more traffic? | Does the variant causally affect outcomes? |
| Sample unit | Request, transaction, job, node, or workload | User, account, tenant, or randomization unit |
| Metrics | 5xx, latency, saturation, crashes, queue lag, business guardrails | Primary metric, secondary metrics, guardrails |
| Duration | Enough load/operational cycles and warm-up | Sufficient observation/attribution window |
| Sample size | Enough to evaluate reliability/error/latency thresholds | Calculated from baseline, MDE, alpha, power, and allocation |
| Decision | Promote, hold, rollback, investigate | Promote, iterate, stop, inconclusive |
| Safety stop | Mandatory and can trigger immediately | Mandatory; does not wait for statistical significance |

Canaries usually do not need to prove a product change causes a statistical lift like an A/B test. They require evidence that the new version does not degrade reliability beyond acceptable limits. A/B tests require statistical design to compare treatment against control and avoid mistaking correlation for causation.

You can use both: Canary checks artifact safety first, then an A/B test evaluates product behavior. Do not substitute one gate for the other.

## 4. Defining Objectives Before Computing Sample Size

Before choosing duration and sample size, explicitly document:

1. **Decision supported:** increase traffic, enable feature flag, promote variant, or rollback.
2. **Primary metric:** main metric determining success.
3. **Guardrails:** metrics that must not cross bad thresholds.
4. **Observation/randomization unit:** request, user, order, tenant, or job.
5. **Baseline:** current metric level prior to release.
6. **MDE or operational threshold:** smallest meaningful change to detect, or threshold to protect.
7. **Observation window:** duration over which outcomes are measured.
8. **Stopping rules:** predefined conditions to stop.
9. **Traffic allocation:** control/treatment or stable/canary split.
10. **Data quality checks:** SRM, missing events, duplicates, late data, and instrumentation.

Without defining the metric and sample unit, a meaningful sample size cannot be calculated. A number like "1,000 requests" means little without knowing whether the goal is detecting a 1% error rate, a 10% conversion lift, or a p99 latency regression.

## 5. Selecting Baseline and MDE

### 5.1. Baseline

Baseline is the reference metric level before the change. Examples:

- Checkout success rate: 92%.
- Payment error rate: 0.4%.
- HTTP 5xx rate: 0.2%.
- p95 latency: 350 ms.
- Job completion within SLA: 99.5%.

Baselines should come from a sufficiently representative period under comparable conditions. Check traffic mix, region, weekday, campaigns, and upstream changes. Staging baselines do not replace production baselines if load and data differ substantially.

### 5.2. Minimum Detectable Effect

MDE is the smallest difference the design aims to detect. MDE must be practically meaningful, not chosen just to shrink required sample sizes.

Example with a 10% baseline conversion:

- Absolute MDE of 1 percentage point: from 10% to 11%.
- Relative MDE of 10%: also from 10% to 11%.
- Absolute MDE of 0.5 percentage points: from 10% to 10.5%, corresponding to a 5% relative lift.

Smaller MDEs require larger samples. If a tiny improvement does not justify deployment cost or risk, do not design to detect a difference too small to matter to the business.

### 5.3. Operational Thresholds Differ From MDE

In a Canary, you can set thresholds such as:

- Error rate must not exceed baseline by more than 0.3 percentage points.
- p95 latency must not increase by more than 10%.
- Payment failures must not rise above approved absolute limits.
- Queue lag must not exceed 2 minutes.

These are guardrails/thresholds, not necessarily statistical MDEs of an A/B test. Always specify whether a metric uses absolute rate, percentage-point delta, or relative change.

## 6. Calculating Sample Size for A/B Tests

For proportion metrics like conversion, sample size depends on baseline \(p_1\), target level \(p_2\), alpha, and power.

An approximate formula for two equal-sized groups with a two-sided test is:

\[
n \approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+
z_{1-\beta}\sqrt{p_1(1-p_1)+p_2(1-p_2)}
\right]^2
}{
(p_2-p_1)^2
}
\]

Where:

- \(n\): sample units needed per group.
- \(p_1\): baseline rate.
- \(p_2\): target rate per MDE.
- \(\bar p=(p_1+p_2)/2\).
- \(\alpha\): accepted false-positive probability.
- \(1-\beta\): statistical power.
- \(z\): corresponding standard normal quantile.

This formula approximates two independent proportions. For unequal allocations, cluster randomization, repeated measures, or continuous metrics, use methods/tools suited to the design.

### 6.1. Illustrative Example

Suppose:

- Baseline checkout conversion: 10%.
- MDE: increase to 11%.
- Two-sided alpha: 5%.
- Power: 80%.
- Allocation: 50/50.
- Randomization unit: independent users.

Approximate sample size is around **14,700 users per group** (~29,400 users total). This is only an approximation; real designs should use organization-approved statistical tooling, verify assumptions, and add margin for invalid data.

If treatment receives only 10% traffic while control receives 90%, group sizes are unbalanced; time for treatment to hit target samples can grow substantially.

### 6.2. Alpha and Power

- 5% alpha is a common reference false-positive level for a single test, though not a universal rule.
- 80% or 90% power is the probability of detecting an effect of size MDE if it truly exists under the assumptions.
- Low power increases the risk of missing real effects.
- Testing multiple metrics/segments increases false-positive risk unless adjusted.

Never pick alpha, power, or MDE after peeking at results just to hit a desired p-value.

### 6.3. Continuous Metrics

For latency, processing time, or order value, sample size also depends on metric variance \(\sigma\). An equal-group approximation is:

\[
n \approx
\frac{2(z_{1-\alpha/2}+z_{1-\beta})^2\sigma^2}{\Delta^2}
\]

Where \(\Delta\) is the smallest difference to detect. Latency typically has skewed, long-tailed distributions; consider log transforms, bootstrapping, quantile methods, or appropriate robust methods. Never assume a mean-difference formula directly applies to p99.

## 7. Sample Size for Canaries and Reliability Gates

Canaries generally evaluate error rates or operational degradation. Sample sizes should align with the risk threshold you need to detect.

### 7.1. Observing Zero Errors Does Not Mean Zero Risk

If \(n\) independent requests are observed with zero errors, the "rule of three" approximation for the 95% upper bound on error probability is:

\[
p_{upper} \approx \frac{3}{n}
\]

Examples:

- 100 requests with 0 errors: upper bound ~3%.
- 1,000 requests with 0 errors: upper bound ~0.3%.
- 3,000 requests with 0 errors: upper bound ~0.1%.
- 30,000 requests with 0 errors: upper bound ~0.01%.

This is an approximation for zero observed events under independent trials, not a substitute for full analysis. It shows why 50 successful requests cannot prove an error rate is below 0.1%.

If potential failures carry high severity, do not wait for tens of thousands of requests to react. Use safety signals and constrain blast radius.

### 7.2. Samples by Request Type

Total request counts can hide bugs in rare paths. For example, 100,000 health/profile requests do not help evaluate 20 refund transactions if a release modified the refund flow.

Split samples by operation/risk:

- Checkout create.
- Payment authorize/capture/refund.
- Inventory reserve/release.
- Login/token refresh.
- Database reads/writes.
- Background jobs and replays.

Each critical flow needs synthetic tests or sufficiently representative samples. Never treat aggregate request count as proof for every endpoint.

### 7.3. Error Budgets and SLOs

If a service has an SLO error budget, Canary gates can compare the new version's error ratio or burn rate against stable and gate the release. Define the window, minimum traffic, and handling for low-volume services.

A 5xx rate of 0 over 10 requests does not have the same certainty as 0 over 100,000 requests. Dashboards should display numerator, denominator, and confidence/uncertainty where appropriate.

## 8. Determining Minimum Observation Windows

Observation windows should not just be an arbitrary default number of minutes. Build them around the cycles that need to be observed.

| Phenomenon to Observe | Window to Consider |
| --- | --- |
| Startup/readiness/crash | From Pod start until warm-up stabilizes |
| HTTP errors/latency | Enough requests across all critical routes |
| Peak traffic | Covering peak hours or peak cycles |
| Day of week | At least one relevant weekday/weekend cycle |
| Billing/reconciliation | Covering job execution and completion times |
| Conversion | Exposure plus attribution window |
| Queue processing | Enough time for backlog/visibility timeout/retries |
| Replication | Enough time to observe lag and consistency |
| Token/session | Covering key refresh/expiry flows |
| Autoscaling | Covering scale-up/scale-down and stabilization |

Not every release needs to wait a week. A change affecting only stateless startup may need a shorter window than a scheduled payment/billing change. Record the rationale for the window in the release plan.

### 8.1. Seasonality and Weekday/Weekend Effects

Traffic and behavior differ between Monday and Sunday, holidays and weekdays, month-start and month-end. If metrics depend on those cycles, the window must cover meaningful cycles or use controlled comparisons.

With only one day of observation, do not claim results represent the entire week. You can keep a Canary at limited traffic longer or add synthetic/load tests for rare cycles.

### 8.2. Warm-Up and Cold-Start

Right after deployment, v2 may experience:

- Cold caches.
- JIT/runtime compilation.
- Unstabilized connection pools.
- Autoscaler still adjusting.
- Initial model/config loading.
- DNS/TLS connection setup.

Separate the warm-up window from steady-state observation. Do not dismiss all initial errors as "cold start" if real users are impacted; decide upfront whether warm-up is part of release quality or measured separately.

### 8.3. Late-Arriving Data

For conversions, payment reconciliation, or event pipelines, outcomes can arrive late. Observation windows must account for:

- Time for users to generate outcomes.
- Attribution windows.
- Event ingestion delays.
- Queue processing delays.
- Watermark/ETL completion.
- Deduplication rules.

Do not lock results while required data is still arriving. Record exposure end and data lock timestamps separately.

## 9. Choosing Sample Units and Avoiding Double Counting

### 9.1. Randomization Unit Must Match Analysis Unit

If an A/B test randomizes by user, primary analysis should keep users in their assigned groups. One user can generate many sessions and requests; do not count each request as an independent user.

If randomized by tenant, tenant is the primary independent unit. Multiple users within one tenant may exhibit correlated behavior.

### 9.2. Clustered Observations

When observations within a cluster correlate, nominal sample counts overestimate available information. A design effect may be required:

\[
DE = 1 + (m-1)\rho
\]

Where:

- \(m\): average observations per cluster.
- \(\rho\): intraclass correlation (ICC).
- Effective sample size is approximately \(n_{raw}/DE\).

For example, correlated requests per user or users per tenant cannot be treated as independent requests. Use cluster-robust analysis, matching randomization units, or cluster-aware designs.

### 9.3. Assignment and Exposure

- **Assignment:** unit assigned to a branch.
- **Exposure:** unit actually receiving/seeing the experimental behavior.
- **Outcome:** result following exposure.

Do not count unexposed users in treatment samples in ways that skew denominators. Follow the pre-registered analysis plan, typically keeping intention-to-treat as primary and using exposure analysis as a diagnostic where appropriate.

### 9.4. Duplicates and Missing Data

Deduplicate by business/event ID, verify assignment joins, filter out test data, and document exclusions. If exposure events are missing in one version, visible sample sizes can be wrong and comparisons unreliable.

## 10. Allocation and Sample Accumulation Rate

Time to reach sample size depends on eligible traffic and allocation share.

Example:

- 100,000 eligible users/day.
- Canary/treatment gets 5%.
- ~5,000 users/day enter treatment before exclusions.
- If 14,700 treatment users are needed, it takes at least ~3 days under stable traffic.

Actual time is longer with ineligible users, missing exposures, late events, or uneven splits. Calculate using unique eligible units, not total daily requests.

### 10.1. Low Traffic

If a service sees only a few hundred transactions per day, large sample sizes can take weeks. Options:

- Keep Canary small for a longer period.
- Use synthetic tests for reproducible technical bugs.
- Use shadow traffic for read-only/side-effect-free checks.
- Pick more sensitive yet still meaningful operational metrics.
- Expand cohorts under control if blast radius is acceptable.
- Use statistical designs suited to low-volume/rare events.

Never arbitrarily lower sample targets just to ship faster. If data is insufficient, the honest conclusion may be "insufficient evidence."

### 10.2. Uneven Allocation

With 5% Canary and 95% stable, Canary samples accumulate slowly. Raising traffic gathers samples faster but expands blast radius. Traffic ramps must follow guardrails and risk tolerance, not just sample collection speed.

## 11. Stopping Rules and Controlling Continuous Peeking

### 11.1. Fixed-Horizon

In fixed-horizon testing, teams predefine sample size and/or end time. Primary analysis happens when the plan completes. Do not stop immediately whenever a p-value briefly crosses a desired threshold while checking dashboards.

Continuous peeking with fixed-horizon tests inflates false positives. If continuous decision-making is needed, use sequential designs or predefined alpha-spending methods.

### 11.2. Sequential Testing

Sequential designs permit inspecting data at checkpoints or continuously with proper adjustments. Requirements:

- Choose the method before running.
- Define look schedules/alpha spending or boundaries.
- Set minimum exposure/time.
- Document stopping conditions for efficacy, futility, and safety.
- Use the exact pre-registered analysis method.

Do not call a dashboard p-value updating every minute "sequential testing" unless proper statistical adjustments are applied.

### 11.3. Safety Stops

Safety stops can happen at any time:

- Incorrect payment capture/refund.
- Data corruption or loss.
- Security/authorization regressions.
- 5xx or latency breaching critical thresholds.
- Queue backlogs causing SLA breaches.
- Overloaded dependencies.
- Business invariant violations.

A safety stop is a system-protection decision, not a statistical conclusion that treatment lost. Record the reason, timestamp, scope, and collected data.

### 11.4. Futility Stops

Stopping because the likelihood of meeting goals is too low or sample costs are unjustified is valid only with predefined criteria. Never invent a futility stop mid-flight after seeing unfavorable trends.

## 12. SRM and Sample Quality Before Deciding

Sample Ratio Mismatch (SRM) occurs when observed assignment proportions differ significantly from expected allocation—for instance, configured 50/50 but data shows 60/40.

Possible causes:

- Randomization/eligibility bugs.
- Lost assignment events.
- Exposure logged only in one branch.
- Different filtering across variants.
- Client/app version mismatches.
- Identity merges or cookie resets.
- Traffic routing not matching allocation.
- Inconsistent bot/test-traffic filtering.

Before deciding:

- Compare assignment counts per unit.
- Check SRM across predefined strata.
- Verify exposure coverage.
- Check missing/duplicate events and event lag.
- Confirm denominators and attribution windows.
- Inspect traffic mix between control and treatment.
- Investigate any unexplained mismatch.

If serious unexplained SRM exists, A/B results should not be interpreted as a valid causal comparison.

## 13. Guardrails and Multi-Metric Release Gates

Not only the primary metric needs sufficient samples. Guardrails also need enough data to detect the risk levels the organization cares about.

Checkout example:

| Metric | Type | Condition |
| --- | --- | --- |
| Checkout success rate | Primary/business | Improves or degrades no more than defined margin |
| Payment error rate | Critical guardrail | Does not breach safety threshold |
| p95 latency | Operational guardrail | Does not increase beyond threshold |
| 5xx ratio | Operational guardrail | Within baseline + tolerance |
| Queue lag | Operational guardrail | Within SLA |
| Duplicate capture | Safety invariant | Zero; any confirmed case requires action |
| CPU/memory saturation | Capacity guardrail | No risk of resource exhaustion |

Not every metric needs the same sample size. Rare events like duplicate captures need business invariants and reconciliation rather than waiting for statistical proportions. p95 needs enough requests and stable histograms; conversion needs enough users and attribution windows.

### 13.1. Multiple Comparisons

Tracking 20 metrics and cherry-picking whichever looks good raises the chance of finding random differences. Predefine the primary metric; distinguish secondary/exploratory metrics; adjust for multiple testing when inferential goals require it.

### 13.2. Guardrails Cannot Be "Traded Off"

A conversion lift does not compensate for payment errors exceeding safety thresholds. If a critical guardrail is breached, never promote just because the primary metric looks good.

## 14. Configuring a Canary Quality Gate

Illustrative YAML for a checkout gate:

~~~yaml
qualityGate:
  service: checkout
  environment: production
  release: rel-2026-11-30-04
  canary:
    initialTrafficPercent: 5
    minimumObservation:
      duration: 30m
      coverPeakWindow: true
    minimumSamples:
      unit: request
      total: 3000
      perCriticalRoute:
        - route: /checkout
          minimum: 1000
        - route: /payment/capture
          minimum: 500
  metrics:
    errorRate:
      maxAbsolute: 0.005
      compareWithStable: true
    p95Latency:
      maxRegressionPercent: 10
    paymentDuplicate:
      maxCount: 0
  decisions:
    promoteRequires:
      - observationTimePassed
      - sampleRequirementsPassed
      - dataQualityPassed
      - guardrailsPassed
    safetyStopOverridesAll: true
~~~

This is a lesson-defined illustrative schema, not a standard Kubernetes or Argo Rollouts configuration. The 30-minute duration, 3,000 requests, and thresholds must be replaced with real requirements based on baselines, risk classes, and traffic.

### 14.1. Interpretation

- `minimumObservation.duration`: minimum duration; do not promote before it completes.
- `coverPeakWindow`: requires covering the selected peak window.
- `minimumSamples.total`: total valid samples.
- `perCriticalRoute`: prevents aggregate requests from masking low-traffic critical endpoints.
- `compareWithStable`: compares Canary against concurrent stable.
- `safetyStopOverridesAll`: safety conditions can stop immediately.

Do not apply a single 0.5% threshold across every service. If baseline is already 0.8%, this absolute cap may always fail; if baseline is 0.01%, it may be far too loose. Define clear absolute thresholds and relative/percentage-point regressions.

## 15. Automating Gates and Version-Aware Observation

A controller/pipeline can evaluate gates periodically:

~~~text
for each rollout step:
    collect canary and stable telemetry

    if critical_safety_violation:
        abort rollout immediately
        route traffic to stable
        record incident
        stop

    if observation_window_not_complete:
        hold current traffic weight
        continue observation

    if sample_size_not_complete:
        hold current traffic weight
        continue collecting

    if data_quality_failed:
        hold and investigate
        do not promote

    if operational_guardrails_failed:
        abort or rollback according to policy

    if all_gates_pass:
        promote to next traffic step
~~~

Metrics must distinguish release/version and route/region. Comparing Canary to stable requires equivalent time windows and sufficiently similar traffic mixes. If stable receives no concurrent traffic or only a few samples, difference conclusions may be unreliable.

### 15.1. Computing Samples Accurately From Metrics

For request-level error rate:

- Numerator: failed requests.
- Denominator: total eligible requests.
- Unit: request, when requests are the right unit for operational goals.
- Window: fixed observation interval.
- Grouping: version, region, route, and status class.

For A/B conversion:

- Numerator: users achieving the outcome.
- Denominator: assigned users per analysis plan.
- Unit: user/tenant per randomization.
- Window: attribution window post-exposure.
- Grouping: predefined variants and segments.

Do not reuse the same query/count across both question types.

### 15.2. Hold Does Not Mean the System Is Idle

When gates are not yet met, the pipeline can hold traffic at its current share without ramping. Canary continues serving a limited share to gather data. If safety risk arises, switch to abort/rollback instead of continuing to hold.

### 15.3. PromQL Queries for Samples and Error Ratios

Example counting eligible requests over a 30-minute window by version and route:

~~~promql
sum by (service_version, route) (
  increase(http_server_requests_total{
    service="checkout",
    environment="production"
  }[30m])
)
~~~

Example computing error ratio by version and route:

~~~promql
sum by (service_version, route) (
  rate(http_server_requests_total{
    service="checkout",
    environment="production",
    status_class=~"5xx"
  }[5m])
)
/
sum by (service_version, route) (
  rate(http_server_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
~~~

Metric and label names are examples; replace them with your actual Prometheus/exporter schema. Request-count queries only fit operational gates using requests as the unit. Do not use them as user counts for A/B tests. For routes with zero traffic, the denominator can be 0; gates must handle no-data explicitly rather than interpreting it as a 0 error ratio. Expose numerator, denominator, version, route, and time window so reviewers clearly see whether samples are met.

## 16. Applying Gates to Rolling Update, Blue-Green, and Recreate

### 16.1. Rolling Update

During a Rolling Update, v1 and v2 serve concurrently while Pods are replaced. You must:

- Track samples by version, not just total Deployment.
- Avoid evaluating v2 before new Pods are sufficient or warmed up.
- Start minimum observation after v2 begins receiving steady traffic.
- Track request errors by route and dependency.
- Advance the rollout only when the current wave's gate passes.

If Pods swap too rapidly, there may not be enough time to observe each step. Configure rollout pauses or a controller with analysis gates if supported.

### 16.2. Blue-Green

After switching routes to Green, retain Blue during the rollback window. Minimum observation starts when Green receives real traffic, not when the image was deployed.

Gather sufficient samples on Green and cover critical flows before deleting Blue. If Green has not met sample/time requirements, keep traffic controlled or return to Blue per policy.

### 16.3. Recreate

Recreate stops v1 before v2 serves, leaving no concurrent stable version for direct comparison. Gates rely on:

- Smoke/synthetic tests before opening traffic.
- Readiness and dependency checks.
- Minimum observation once v2 receives traffic.
- Error/latency/business guardrails against historical baselines.
- Rollback/forward recovery plans.

With Recreate, do not wait for large sample counts to act on severe failures. Open traffic carefully and halt immediately if safety gates fail.

## 17. Runbook for Proceed, Hold, or Rollback Decisions

### Before Rollout

- Identify release risk class and blast radius.
- Choose primary metrics, guardrails, and owners.
- Choose sample unit and data sources.
- Calculate sample size or reliability threshold to detect.
- Define minimum observation window and rationale.
- Document stopping rules, safety thresholds, and sequential/fixed-horizon method.
- Specify routes, regions, peak windows, and cohorts.
- Verify telemetry, version labels, denominators, and data quality.
- Prepare stable baseline and rollback path.

### During Observation

1. Start the clock when the candidate actually receives traffic.
2. Collect numerators/denominators by version/route/region.
3. Monitor valid samples and missing/duplicate data.
4. Check SRM if running an experiment.
5. Monitor guardrails continuously.
6. Hold current traffic weight until both time and samples are met.
7. Stop immediately if any safety condition is breached.
8. Record timestamps and release/config revisions at each step.

### When Gates Have Not Passed

- If only samples/time are missing without safety issues: hold current traffic and keep collecting.
- If data is invalid: hold, fix instrumentation, and re-evaluate window/data lock.
- If uncertainty is high: mark inconclusive, do not declare a winner.
- If low traffic prevents hitting reasonable samples: redesign gates or add testing; do not lower targets arbitrarily.
- If critical guardrails fail: abort/rollback per runbook.

### When Gates Pass

- Confirm samples, window, and data quality all passed.
- Review primary metrics alongside guardrails.
- Record decision and approver.
- Ramp traffic to the next step; avoid jumping straight to 100% if risk warrants steps.
- Start a new observation window if the new traffic step alters load conditions.
- Retain the rollback window and keep observing after promotion.

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Setting time only without sample counts | Window finishes with too little data | Use two independent gates |
| Setting samples only without time | Misses peaks, batches, or seasonality | Define observation windows around cycles |
| Counting requests instead of users in A/B | Inflates sample count and skews uncertainty | Use randomization unit as analysis unit |
| Using total requests to mask rare routes | Payment/refund flows lack samples | Gate per critical route/operation |
| Stopping fixed-horizon when p-value looks nice | Inflates false positives via peeking | Use pre-registered stopping rules |
| Shrinking MDE after seeing results | Adapting design to data | Lock MDE before the experiment |
| Treating 0 errors in 20 requests as safe | Confidence remains very low | Set samples based on risk thresholds |
| Waiting for samples despite bad transactions | Blast radius keeps growing | Safety stops take priority |
| Not waiting for late events | Missing conversion/payment outcomes | Watermarks and data locks |
| Skipping SRM checks | Assignment/measurement bias | Verify sample ratios and exposure |
| Comparing Canary to unmatched-time baselines | Confounding by traffic/seasonality | Compare concurrent stable and stratify properly |
| Checking many metrics and picking winners | False positives and cherry-picking | Define primary/secondary/exploratory clearly |
| Promoting straight to 100% on first pass | Ignores risks at high traffic | Ramp in steps and re-observe |
| Not saving rationale for windows/samples | Hard to audit and reproduce | Record assumptions, formulas, owners, and versions |

## 19. Hands-On Lab: Designing Quality Gates for Checkout Canary

### Objectives

- Distinguish observation windows from sample sizes.
- Choose proper sample units for operational vs. A/B metrics.
- Define baseline, MDE, alpha, and power.
- Configure gates by critical routes and guardrails.
- Simulate insufficient samples, late events, SRM, and safety stops.
- Make promote, hold, or rollback decisions backed by evidence.

### Lab Prerequisites

- Kubernetes cluster or rollout simulator.
- Checkout v1 stable and v2 candidate.
- Metrics segmented by version/region/route.
- Dashboards for request rate, error ratio, p95 latency, and business outcomes.
- Control/treatment experiment fixture if practicing A/B.
- Dataset containing duplicate/missing/late events.
- Do not modify production thresholds during the lab.

### Exercise A — Define Gates

1. Extract baseline checkout success and payment error from simulated data.
2. Select critical routes: `/checkout` and `/payment/capture`.
3. Select an observation window covering warm-up and peak windows.
4. Set minimum requests per route based on error-rate targets.
5. Document guardrails and safety stops.
6. Create a quality gate config with owner and release ID.

### Exercise B — Simulate Insufficient Time and Samples

1. Run 5% Canary for 10 minutes with only 100 requests.
2. Confirm the gate holds traffic and does not promote.
3. Continue until samples suffice without crossing the peak window.
4. Confirm it still does not promote if the peak window is mandatory.
5. Complete both window and samples, and verify data quality.
6. Increase traffic only once all gates PASS.

### Exercise C — Calculate A/B Sample Size

1. Use 10% baseline conversion.
2. Use 1 percentage point absolute MDE.
3. Choose alpha and power per lab policy.
4. Use statistical tooling to compute samples per arm.
5. Estimate time to target based on eligible traffic and allocation.
6. Change allocation from 50/50 to 90/10 and observe treatment time-to-sample.
7. Explicitly note user as randomization unit; do not substitute request count.

### Exercise D — Safety Stops and Data Quality

1. Simulate a duplicate payment capture.
2. Confirm the safety stop triggers immediately even before samples/time complete.
3. Simulate missing treatment exposure events.
4. Verify the data quality gate holds the decision.
5. Simulate a 60/40 SRM on a 50/50 allocation.
6. Investigate root cause before analyzing outcomes.

### Exercise E — Decision and Audit

1. Gather sufficient samples and complete the observation window.
2. Review primary metrics, guardrails, and uncertainty.
3. Choose promote/hold/rollback/inconclusive.
4. Record timestamp, sample count, denominator, query, and release ID.
5. If promoting, ramp traffic one step and re-observe under the new conditions.
6. If rolling back, document reason and verify metric recovery by version.

### Lab Log

| Milestone | Observation Time | Samples | Data Quality | Guardrails | Decision |
| --- | --- | --- | --- | --- | --- |
| Start | 0 | 0 | None yet | Insufficient data | Start 5% |
| Early | 10 minutes | 100 | PASS | PASS | Hold |
| Sample met | 20 minutes | Target met | PASS | PASS | Hold if peak not yet passed |
| Window met | 30 minutes | Target met | PASS | PASS | Review |
| Safety event | Any | Any | May PASS | Severe fail | Abort |
| Final | Window met | Samples met | PASS | PASS | Promote/hold per plan |

Numbers in the table are illustrative. In real labs, record valid samples per route/arm, timestamps, traffic weights, release versions, and decision rationales.

## 20. Knowledge Check

1. Why are minimum observation time and minimum sample size two separate conditions?
2. How do operational Canaries and A/B tests answer different questions?
3. What is MDE and why must it be chosen before running an experiment?
4. A 10% baseline conversion with MDE rising to 11% represents what percentage-point increase and what relative percentage increase?
5. Why do 0 errors in 100 requests not prove the error rate is below 0.1%?
6. If randomized by user, why can't all requests from a user be treated as independent samples?
7. When must an observation window cover weekends or batch jobs?
8. Why shouldn't a fixed-horizon experiment stop as soon as the p-value crosses a threshold?
9. What is SRM and why must it be investigated before concluding?
10. If a duplicate payment appears after 5 minutes, should you wait for enough samples/time before rolling back?
11. Why can a 5% Canary still affect shared data?
12. When is "inconclusive" the right conclusion instead of promote or rollback?

**Answer key:** (1) one measures time cycles, the other measures observed information volume; (2) Canary checks operational safety, A/B evaluates variant impact; (3) smallest meaningful effect to detect; (4) +1 percentage point, equal to 10% relative lift; (5) ~3% upper bound per rule of three; (6) requests from the same user correlate and the randomization unit is user; (7) when outcomes/traffic/jobs follow scheduled cycles; (8) arbitrary peeking inflates false positives; (9) observed assignment ratio diverges from allocation, indicating grouping/measurement bugs; (10) no, safety stops take priority; (11) even minor traffic can write to shared databases/events; (12) when samples/time/data quality are insufficient or uncertainty is too high to support a decision.

---

**Operational principle:** rollout decisions require sufficient observation time, adequate samples in the right unit, valid data, and passing guardrails simultaneously. Lock baselines, MDE, stopping rules, and safety thresholds before starting; hold traffic when only evidence is missing, but stop immediately when severe risks arise.
