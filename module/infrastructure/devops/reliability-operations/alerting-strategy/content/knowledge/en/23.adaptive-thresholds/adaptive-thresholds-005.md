# Handling Low Data, New Services, and Onboarding Phases

Ratio-based alert thresholds usually work well when there are enough requests or events to form a stable sample. For low-traffic services, a single failed request can push the error ratio to 100%. For new services, historical data is not yet long enough to establish peak hours, normal latency, or daily variation. Applying a self-learning baseline from day one can trigger continuous false alarms or mistakenly learn a broken period as normal.

In **DEVOPS_ALERTING_STRATEGY**, adaptive thresholds must support operational decisions while protecting SLO commitments and user impact. This lesson covers handling small samples, setting initial thresholds for new services, collecting data during the onboarding phase, and enabling adaptive thresholds only once baselines are sufficiently reliable.

## 1. Why Low Data Makes Ratios Fluctuate Wildly

Suppose an API receives 4 requests in 15 minutes and 1 request fails. The error ratio is 25%. If it receives 4,000 requests and 1 fails, the error ratio is only 0.025%. The first ratio is much higher, yet carries far less statistical certainty because the sample size is only 4 observations.

| Eligible Requests | Failed Requests | Error Ratio | Interpretation |
|---:|---:|---:|---|
| 4 | 1 | 25% | Very small sample; inspect error count and operation criticality |
| 20 | 1 | 5% | Ratio remains sensitive to a single observation |
| 1,000 | 10 | 1% | Larger sample; ratio carries more stable meaning |
| 4,000 | 1 | 0.025% | Single error has minor impact on overall ratio |

You cannot conclude from a ratio alone. Examine simultaneously:

- Number of eligible requests in the window.
- Absolute number of failed requests.
- User impact of each error type.
- Criticality of the route or operation.
- Window length and how long failures persist.
- Independent evidence such as synthetic checks, business events, and dependency health.

A payment operation can be critical even with only a few requests per hour. Never ignore its errors simply because traffic volume is low.

## 2. Distinguishing Guardrails from Data-Learned Thresholds

A sound alerting system uses two categories of conditions:

**Guardrails** are defined from service contracts, SLOs, technical limits, or business risks. They operate even before any history exists.

**Adaptive thresholds** are estimated from observed data, such as hourly latency baselines, normal job counts, or processing delays by day of week. They should only activate once representative data is available.

| Threshold Type | Source | When to Use | Example |
|---|---|---|---|
| SLO guardrail | Commitment to users | From day one | Error budget burn exceeds defined rate |
| Hard safety limit | Technical/business limit | From day one | Queue age exceeds maximum deadline |
| Synthetic guardrail | Controlled test journey | From day one if probes are reliable | Login checks fail consecutively across runs |
| Static provisional threshold | Initial design and sizing | Before baseline is ready | p95 latency exceeds owner-approved starting limit |
| Adaptive threshold | Representative historical baseline | After onboarding phase | Latency rises above normal band for the time slot |

Never let adaptive thresholds replace SLOs or hard limits. If latency creeps up over several days, an adaptive baseline can drift upward with it and normalize a prolonged degradation. Fixed guardrails maintain minimum quality boundaries.

## 3. Handling Error Ratios at Low Volume

When data is sparse, track both ratios and counts:

1. Compute error ratios over eligible logical requests.
2. Track absolute failed request counts over the same window.
3. Apply ratio alerts only when the denominator meets a chosen minimum.
4. Maintain a separate branch for critical errors or absolute error counts.
5. Use synthetic checks for services with uneven traffic.
6. Lengthen observation windows where appropriate, without delaying response past targets.

### Volume Gate

A volume gate prevents ratios from tiny samples from automatically paging. For example, evaluate error ratio only when there are at least 30 requests in 10 minutes:

~~~promql
(
  sum by (service, route) (
    increase(api_user_requests_total{
      traffic="user",
      result="bad"
    }[10m])
  )
  /
  clamp_min(
    sum by (service, route) (
      increase(api_user_requests_total{
        traffic="user"
      }[10m])
    ),
    1
  )
) > 0.05
and on (service, route)
sum by (service, route) (
  increase(api_user_requests_total{
    traffic="user"
  }[10m])
) >= 30
~~~

In this example, the alert evaluates an error ratio above 5% only when at least 30 requests occur in 10 minutes. These numbers are illustrative and must be tuned to your SLO, request frequency, and impact. The denominator is clamped at 1 to prevent division by zero, while the volume gate remains an explicit condition.

Volume gates apply only to ratio alerts. They must never disable alerts on critical errors, vital transactions, or synthetic checks. If a service normally receives only 5 requests per hour, a 30-request-in-10-minutes gate will never be met, making this ratio rule unsuitable.

### Alerting on Absolute Error Counts

For some operations, absolute error counts are more useful than ratios. For example, at least 2 failures on a critical operation within 15 minutes:

~~~promql
sum by (service, operation) (
  increase(api_user_requests_total{
    operation="create-payment",
    result="bad",
    traffic="user"
  }[15m])
) >= 2
~~~

This threshold still needs an appropriate persistence duration, error classification, and business context. A single error might require immediate alerting if it indicates data loss or corrupted transactions; client validation errors for bad input may not be availability failures.

### Intentionally Using Longer Windows

With low traffic, a 5-minute window may contain only a few requests. A 30-minute or 1-hour window yields a larger sample at the cost of higher detection delay. Choose the window based on:

- Maximum time users can tolerate failures before receiving support.
- Normal request frequency.
- SLO and error budget burn speed.
- Severity of the operation.

Do not lengthen windows just to make ratios look smoother. You can combine longer windows for trends with shorter windows for acute signals, paired with synthetic checks or absolute error counts.

## 4. Understanding Small-Sample Uncertainty

An observed ratio from few requests carries wide uncertainty. For example, 0 errors in 3 requests does not prove the true error rate is 0. Likewise, 1 error in 2 requests does not justify concluding the service has a 50% error ratio.

### Wilson Confidence Interval

For a binomial proportion, the Wilson confidence interval is generally more stable than a simple normal approximation when samples are small or proportions are near 0 or 1. Let:

- `n` be the number of eligible requests.
- `x` be the number of failed requests.
- `p = x/n` be the observed error ratio.
- `z` be the confidence-level factor; for 95%, `z` is approximately 1.96.

Center and half-width of the Wilson interval:

\[
C = \frac{p + z^2/(2n)}{1 + z^2/n}
\]

\[
H = \frac{z\sqrt{p(1-p)/n + z^2/(4n^2)}}{1 + z^2/n}
\]

The interval estimate is `[C-H, C+H]`. When `n` is small, the interval is wide. To page on an error ratio exceeding a threshold, you can require the lower bound of the confidence interval to exceed the threshold while preserving guardrails for critical errors.

Wilson intervals are not a reason to delay reacting to an obvious impactful incident. They are tools for interpreting ratio certainty—not replacements for severity, SLOs, or business judgment.

### Small-Sample Example

Suppose you observe 1 error in 4 requests. The observed error ratio is 25%, yet the 95% Wilson interval is very wide. Do not treat 25% as a stable estimate of the long-term failure rate. Inspect the error details, route, synthetic checks, and subsequent observations.

For low-traffic APIs, display counts alongside percentages such as `1/4 requests failed` instead of just `25%`. This helps on-call engineers immediately grasp sample size.

## 5. Using Synthetic Checks for Low-Traffic Services

Synthetic checks proactively send scheduled test requests regardless of whether users generate organic traffic. They are especially valuable when:

- A new service does not yet have steady users.
- An API is called only a few times per hour.
- An operation is high-impact but infrequent.
- Paths need verification from multiple regions or network vantage points.
- You want to detect failures before real user requests arrive.

A good synthetic check covers a meaningful journey: authentication, calling key APIs, verifying outcomes, and cleaning up test data if applicable. Pinging a static health endpoint can miss database, queue, permission, or critical dependency failures.

### Do Not Mix Synthetic Traffic with Real-User SLIs

Synthetic traffic must be labeled separately and excluded from real-user SLI denominators when commitments measure real traffic. You can define a separate SLI for synthetic journeys and display both signals side by side:

| Real-User Requests | Synthetic Journey | Possible Interpretation |
|---|---|---|
| No traffic | Passing | Low demand or quiet period; test path remains healthy |
| Traffic present, errors rising | Failing | Strong evidence of a service incident |
| No traffic | Failing | Potential outage before users notice; verify from multiple vantage points |
| Traffic present, succeeding | Failing | Possible account-specific, region-specific, path, or synthetic config issue |

A single probe failure may stem from the probe itself or the check location's network. Before paging, consider consecutive failures, multiple vantage points, or corroborating independent signals. Avoid setting quorum requirements so high that a genuinely impacted user region is ignored.

## 6. New Services: Lack of Baseline Doesn't Mean Blindness

When a service launches, history is insufficient to learn:

- Latency distributions by hour and day of week.
- Request frequency and normal variability.
- Steady retry or timeout ratios.
- Queue growth rates and processing times.
- Rates of legitimate validation or business rejections.

Never construct an adaptive threshold from the first few hours and page on it automatically. Start with static guardrails derived from API contracts, SLOs, load tests, capacity models, and business risks.

### Minimum Launch Signal Set

- Synthetic journeys for critical operations.
- Real-request availability and latency at the edge.
- Absolute error counts and volume-gated error ratios.
- Dependency health for databases, caches, queues, and identity providers.
- Queue age or processing lag if background tasks exist.
- Saturation metrics such as CPU, memory, connection pools, and worker concurrency.
- Business outcomes, such as completed transactions or created orders.
- Telemetry health to catch missing metrics or failed exporters.

These guardrails detect incidents before adaptive baselines are turned on. Teams should establish owners, routing, and runbooks from the outset.

## 7. Onboarding Phase and Baseline Lifecycle

A staged rollout gathers data without handing over automatic threshold control too early.

| Phase | Goal | Alerting Behavior |
|---|---|---|
| 0. Pre-launch design | Define SLOs, guardrails, metrics, owners, and runbooks | Static guardrails enabled in test/canary environments |
| 1. Shadow / observe | Collect representative data, compute candidate thresholds | Adaptive thresholds log only or warn the owner |
| 2. Review | Audit false positives, false negatives, calendars, and seasonality | Owner approves thresholds; guardrails stay active |
| 3. Limited enforcement | Enable adaptive alerts for one route, region, or traffic slice | Scoped paging with close monitoring |
| 4. Stable operation | Expand after quality verification | Adaptive alerts paired with SLO and hard guardrails |
| 5. Periodic recalibration | Review drift, releases, and traffic shifts | Controlled updates with versioning and rollback capability |

Phase duration depends on traffic cycles. A B2B service active only on workdays needs multiple business days; a retail service needs weekend or peak-season data. No fixed number of days fits every service.

### Criteria for a Trustworthy Baseline

Before enabling adaptive paging, verify:

- Enough samples exist in every segment the rule evaluates.
- Data covers representative operational cycles.
- History is not dominated by launch tests, load tests, or anomalous campaigns.
- Outage and degradation periods are labeled or excluded from the baseline.
- Metrics did not lose samples or change semantics mid-stream.
- Candidate thresholds have been compared against SLOs and hard limits.
- Owners have reviewed sample alerts and confirmed clear actions.

If the baseline fails these criteria, stick with static guardrails and synthetic checks. Never force an under-trained model to make paging decisions.

## 8. Building Resilient Baselines for Sparse Data

Once representative data is available, pick outlier-resistant methods. Means and standard deviations are easily skewed by one outage or a campaign spike.

### Median and MAD

The median is the midpoint of the distribution. MAD (median absolute deviation) is the median absolute distance between observations and the median:

\[
MAD = median(|x_i - median(x)|)
\]

An illustrative upper threshold is:

\[
T = median(x) + k \times 1.4826 \times MAD
\]

The 1.4826 factor scales MAD to approximate standard deviation for roughly normal data. Select and test `k` against false positive/false negative targets. For skewed or zero-inflated distributions, validate on real data rather than assuming this formula applies universally.

Median/MAD works well for latency, queue age, or job duration across comparable time groups. For counts that scale with traffic, normalize by request volume or compare identical time windows.

### Percentiles and Forecast Bands

For latency, percentiles such as p50, p95, and p99 are usually more interpretable than means. You can learn p95 bands by hour of day or day of week, provided each bucket has enough samples. If a bucket contains only a handful of points, merge time groups or revert to static guardrails.

An adaptive threshold record should store:

- Method and baseline version.
- Training data range.
- Excluded intervals and reasons.
- Sample count per bucket.
- Lower/upper bounds and confidence or uncertainty.
- Recomputation timestamp and approver.

## 9. Handling Seasonality and Traffic Changes

A single all-time baseline misfires if a service has clear cycles:

- Business-hour traffic differs from nighttime.
- Weekends differ from weekdays.
- Sales campaigns boost requests and queues.
- End-of-month triggers heavy batch runs.
- Regions have distinct timezones or operating schedules.

Compare equivalent buckets: same hour of day, same day of week, same region, or same traffic class. Do not over-segment until buckets lack sufficient samples.

### Using Context-Aware Baselines

| Metric | Contexts to Consider |
|---|---|
| Request rate | Hour of day, day of week, campaigns |
| Latency | Route, region, request class, payload class |
| Queue age | Queue type, consumer schedule, batch timing |
| Job duration | Input size, partition type, run schedule |
| Error ratio | Operation, client class, region, and volume |

If traffic grows 10x, rising queue depth may be normal while queue age still meets SLO. Absolute and experience-reflecting metrics should be read together.

## 10. Preventing Baselines from Learning Incidents

This is the biggest risk of adaptive thresholds: if abnormal data enters training, the baseline shifts toward the incident.

Periods to exclude or label:

- Active incidents or recovery windows.
- Major deploys, migrations, or high-impact config changes.
- Load tests, benchmarks, and test traffic.
- Approved maintenance windows.
- Confirmed abnormal business events.
- Periods with missing metrics or failing exporters.

Do not automatically strip every spike just because it is high. A spike may reflect real user demand needed for capacity evaluation. Exclusion rules require justification, timestamps, an owner, and an audit trail.

### Freezing Baselines During Incidents

When a guardrail alert or incident is active:

1. Freeze baseline updates for the affected metric and scope.
2. Continue computing and displaying the existing adaptive threshold for comparison without learning incident data.
3. Label the incident window.
4. Resume learning only after the service stabilizes and the owner confirms.
5. Evaluate whether retraining on cleaned data is needed.

If a model updates continuously without a freeze mechanism, a prolonged outage becomes the new baseline.

## 11. PromQL Examples for New and Low-Volume Services

PromQL does not construct complex multi-seasonal statistical baselines natively from raw data. However, clear rules can enforce guardrails and volume checks.

### Absolute Error Count Guardrail

~~~promql
sum by (service, operation) (
  increase(api_user_requests_total{
    service="new-checkout",
    traffic="user",
    result="bad"
  }[15m])
) >= 2
~~~

This example detects at least two failures in 15 minutes. Tune based on error type and business impact; do not use the same threshold for client validation errors and lost transactions.

### Error Ratio Only With Sufficient Samples

~~~promql
(
  sum by (service) (
    increase(api_user_requests_total{
      service="new-checkout",
      traffic="user",
      result="bad"
    }[30m])
  )
  /
  clamp_min(
    sum by (service) (
      increase(api_user_requests_total{
        service="new-checkout",
        traffic="user"
      }[30m])
    ),
    1
  )
) > 0.03
and on (service)
sum by (service) (
  increase(api_user_requests_total{
    service="new-checkout",
    traffic="user"
  }[30m])
) >= 50
~~~

This example evaluates an error ratio above 3% only when at least 50 requests occur in 30 minutes. If the service does not reach this volume during normal hours, a ratio rule is not the right primary protection.

### Detecting Synthetic Journey Failures

Assuming `synthetic_check_success` is 1 on success and 0 on failure, scraped every minute:

~~~promql
min_over_time(
  synthetic_check_success{
    service="new-checkout",
    journey="create-order",
    region="ap-southeast-1"
  }[5m]
) == 0
~~~

This detects at least one failure within 5 minutes. If you require consecutive failures, design metrics or rules that explicitly encode check counts and consecutive state; do not infer "consecutive" solely from a single zero sample in a range vector.

## 12. Example Adaptive Threshold Workflow for a New Service

Suppose a new order-creation API opens to 5% of production traffic:

**Before opening traffic**

- Define availability and latency SLOs.
- Create synthetic journeys for lookup and order creation.
- Define good/bad requests and exclude test traffic.
- Set hard guardrails for payment failures, timeouts, and queue age.
- Confirm owner, routing, dashboards, and runbooks.

**During the 5% traffic phase**

- Collect request counts, error counts, latency, and business outcomes.
- Cross-check edge metrics against logs and order-creation events.
- Run adaptive calculations in shadow mode.
- Record sample counts, confidence, and proposed thresholds.
- Never automatically relax SLOs or hard guardrails.

**When scaling to 25% and 50%**

- Check whether baselines shift due to changing traffic mix.
- Evaluate routes, regions, and client classes separately if samples allow.
- Monitor queue age, retries, and dependency saturation.
- Enable adaptive warnings first; enable paging only after owner review.
- Retain the ability to revert to static thresholds if the model gets noisy.

**Once the service stabilizes**

- Evaluate baselines across appropriate daily/weekly cycles.
- Exclude confirmed incident and test windows.
- Compare adaptive alerts against SLO burn-rate alerts.
- Periodically review false positives, false negatives, and thresholds.

Higher traffic does not automatically mean the baseline is stable. New traffic may come from different user cohorts, payloads, or regions than the initial phase.

## 13. Selecting Alert Behavior During Onboarding

A safe rollout tiers alert behavior across phases:

| Signal | Shadow Phase | Limited Enforcement Phase | Stable Phase |
|---|---|---|---|
| Fast SLO burn | Page per policy | Page per policy | Page per policy |
| Hard safety limit | Page or incident | Page or incident | Page or incident |
| Critical synthetic journey | Warning/page by risk | Page when confirmation met | Page per policy |
| Adaptive threshold lacking samples | Log only | No paging | Disabled for sparse buckets |
| Adaptive threshold with enough samples | Log candidate | Scoped warning or page | Enabled per approved policy |
| Missing telemetry | Separate alert | Separate alert | Separate alert |

Shadow mode does not mean turning off all alerts. It applies only to data-learned thresholds; SLO guardrails, safety limits, and telemetry health remain active.

## 14. Evaluating Adaptive Threshold Quality

Do not judge a model solely because it generates fewer alerts. Evaluate incident detection capability and operational cost.

Metrics to track:

- **False positive rate:** share of alerts verified as non-actionable.
- **False negative:** incidents that occurred but were missed by the adaptive rule.
- **Detection delay:** time from impact onset to alert firing.
- **Alert volume:** alert count by service, route, and time.
- **Baseline coverage:** proportion of buckets with sufficient representative samples.
- **Threshold drift:** how much thresholds shift across training runs.
- **Suppression/guardrail overlap:** count of incidents caught by guardrails while missed by adaptive thresholds.
- **Operator feedback:** owner assessment of alert actionability.

Replay rules over historical data containing known incidents. Compare adaptive threshold behavior against guardrails and SLO alerts. A sound rule detects critical incidents within acceptable time without constantly paging during normal traffic variations.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using ratios on only a few requests | Ratios swing wildly | Combine volume gates, absolute counts, and synthetics |
| Treating 0 errors in tiny samples as healthy | Ignores uncertainty | Display sample counts and confidence intervals |
| Learning baselines right after launch | Thresholds reflect unrepresentative traffic | Use shadow mode and staged rollout |
| Letting models learn during outages | Incidents become the new normal | Freeze baselines when incidents or guardrails are active |
| Using one baseline for all hours | Seasonal false alarms | Segment by cycle when samples allow |
| Splitting into too many buckets | Each bucket lacks enough data | Merge groups or use static guardrails |
| Auto-relaxing thresholds as traffic grows | SLOs erode alongside baseline | Keep SLOs and hard limits independent |
| Ignoring low-traffic services | Critical errors go unnoticed | Synthetic, business event, and absolute error alerts |
| Turning on paging after a short shadow | False positives and lost trust | Review samples, calendars, incidents, and actions before enforcement |
| Optimizing solely for alert count | False negatives rise | Evaluate detection delay and missed incidents too |

## 16. Pre-Adaptive-Paging Checklist

### Data and Baselines

- [ ] Metrics have stable semantics and clear measurement boundaries.
- [ ] Minimum sample counts exist per bucket.
- [ ] Data covers representative operating cycles.
- [ ] Test traffic, incidents, and telemetry gaps are tagged.
- [ ] Freeze mechanisms and approval gates govern baseline updates.
- [ ] Versioning, training timestamps, and rollback capability exist.

### Guardrails and Low Volume

- [ ] SLOs and hard safety limits operate independently.
- [ ] Ratio alerts enforce appropriate volume gates.
- [ ] Absolute error alerts cover critical operations.
- [ ] Synthetic checks cover low-traffic journeys.
- [ ] Zero traffic is distinguished from missing telemetry.
- [ ] Small samples display raw counts alongside percentages.

### Operations

- [ ] Shadow mode results reviewed by service owner.
- [ ] Alerts include routing, dashboards, and runbooks.
- [ ] Tested via historical incidents or data replay.
- [ ] Initial enforcement scope is bounded.
- [ ] False positives, false negatives, and detection delay are tracked.
- [ ] Procedure exists to revert to static guardrails if baselines become unreliable.

## 17. Self-Check Exercise

A new API has a 99.9% availability SLO and currently receives only 8 requests in 30 minutes, with 2 failed requests. A synthetic journey runs every minute and the last 5 checks all passed. An adaptive baseline was trained on the first 2 days, which included a 40-minute database outage.

**Question 1:** Should you page solely because the error ratio is 25%?

**Suggested Answer:** Do not rely solely on a ratio from 8 requests as a stable conclusion. Inspect error types, absolute error count, operation impact, SLO guardrails, and synthetic signals. If those 2 failures represent critical transactions, paging may still be needed via absolute/business-impact rules.

**Question 2:** Can you conclude the service is completely healthy because 5 synthetic checks passed?

**Suggested Answer:** No. Synthetics only test one specific journey, account, and vantage point. Cross-check real-user telemetry, other regions, and other operations.

**Question 3:** Should you use the two-day baseline to enable adaptive paging?

**Suggested Answer:** Not yet. Two days rarely cover weekly cycles or representative variation, and it includes an outage. Keep running in shadow mode, exclude the incident window from the baseline, and retain static guardrails.

**Question 4:** If the adaptive threshold rose after the outage, what should you do?

**Suggested Answer:** Freeze the baseline, tag the outage window, recompute from clean data, and review changes with the owner. Never accept the shifted threshold automatically.

**Question 5:** When can adaptive paging be enabled?

**Suggested Answer:** When the baseline has enough samples and representative cycles, data is clean, thresholds align with SLOs/hard limits, replay catches critical incidents, and the owner approves.

## Key Takeaways

With low data, never let a ratio from a handful of requests trigger pages alone. Combine volume gates, absolute error counts, operation criticality, and synthetic checks; display sample counts so on-call engineers see the uncertainty. For new services, enable SLO guardrails and hard limits from day one while keeping adaptive thresholds in shadow mode until representative data accumulates. Use median/MAD or percentiles over matching cycles, exclude incident intervals under governance, and freeze learning during active incidents. Enable adaptive paging only after replay, review, and approval; data-learned thresholds must never weaken SLO commitments.
