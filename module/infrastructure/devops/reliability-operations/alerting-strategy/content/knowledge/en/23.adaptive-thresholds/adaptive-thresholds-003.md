# Distinguishing Statistical Anomalies from Actionable Issues

In **DEVOPS_ALERTING_STRATEGY**, adaptive thresholds help detect when a signal deviates from a service's normal behavior. However, an anomalous data point is not automatically an incident that requires paging. Traffic increases from a valid campaign, scheduled batch jobs, or a deployment can produce statistical fluctuations without causing user issues. Conversely, a service can violate its SLO even when the metric remains within its typical historical range.

Good alert design separates two questions:

1. **Is something unusual compared to the baseline?** This is the statistical anomaly detection question.
2. **Does that difference pose a risk or require someone to take a specific action?** This is the actionability question.

An adaptive threshold is one signal source. To decide whether to send a notification, combine the magnitude and duration of the deviation with data quality, user impact, SLIs/SLOs, urgency, and intervention capability. Do not turn every anomaly into a page; equally, do not ignore an SLO violation just because the model has not flagged it as abnormal.

## 1. How Do Statistical Anomalies Differ from Operational Issues?

A **statistical anomaly** is an observation that differs significantly from a model or baseline describing expected behavior. An **actionable operational issue** is a condition with impact, risk, or an obligation to respond that a person or team can address.

| Scenario | Statistical Anomaly? | Actionable? | Suggested Handling |
|---|---|---|---|
| Traffic triples during a scheduled campaign; error rate and latency stay within SLO | Possibly yes | Usually no page needed | Log, update event-based baseline, and monitor capacity |
| CPU spikes for a few minutes, but request success, latency, and headroom stay healthy | Possibly yes | Uncertain | Dashboard or warning if trend investigation is needed |
| Error rate rises slightly, breaches SLO, and burn rate is high | May not look unusual vs. history | Yes | Page per SLO policy even if anomaly score is low |
| Metric drops to 0 because scrape target is lost | May look anomalous or normal depending on data | Yes | Detect missing telemetry; do not conclude service is healthy |
| Queue age rises steadily, breaching business deadline even though queue depth is low | Possibly no | Yes | Alert on business threshold and message age |
| One region sees seasonal latency rise, still within target with sufficient capacity | Possibly yes if baseline ignores seasonality | Usually no | Improve baseline/seasonality; do not page on score alone |

Key takeaway: anomaly detection answers "how unusual is this?", whereas alert policy must answer "who needs to do what, within what timeframe, and why?"

## 2. Start from Operationally Meaningful Signals

Do not apply adaptive thresholds to every metric just because a baseline can be computed. Choose signals tied to service objectives and operational decisions:

- **User-facing SLIs:** request success/error ratio, latency percentiles, availability, synthetic transaction success.
- **Business outcomes:** successful payments, completed orders, transactions processed on time.
- **Saturation:** connection pools, worker concurrency, queue age, CPU/memory headroom, quota usage.
- **Dependency health:** timeouts, retry ratios, upstream errors, circuit breaker state.
- **Data freshness/correctness:** replication lag, age of oldest unprocessed data, failed record counts, or reconciliation failures.

Technical metrics can help forecast risk, but should be linked to concrete impact or actions. For instance, "CPU at 90%" is an observation; "sustained CPU at 90%, rising request latency, and insufficient headroom for the next traffic wave" explains why the on-call engineer needs to intervene.

Before building a model, define:

1. The metric's unit of measurement and meaning.
2. Label scope: service, environment, region, operation, or dependency.
3. Collection interval, ingestion lag, and missing-data rate.
4. Related SLIs/SLOs or operational limits.
5. The signal owner and concrete actions available when thresholds are breached.

If there is no owner or no concrete action, the signal usually belongs on a dashboard, in trend analysis, or in an improvement ticket rather than an on-call page.

## 3. Build a Sound Baseline Before Searching for Anomalies

A baseline describes expected behavior under normal conditions. A poor baseline generates false anomalies even if the math is exact.

Factors to consider:

- **Seasonality:** do traffic and latency cycle by hour of day, day of week, end of month, or peak seasons?
- **Trend:** does gradual growth in traffic or volume invalidate older baselines?
- **Deployment/change:** do releases, migrations, config changes, or campaigns alter metric distributions?
- **Traffic mix:** has the proportion of requests by endpoint, tenant, region, or transaction type shifted?
- **Operating mode:** is the system in normal operation, a batch window, failover, or maintenance?
- **Data quality:** do scrape gaps, duplicate samples, counter resets, or instrumentation changes distort the baseline?

Do not mix production and staging data, regions with different characteristics, or endpoints with distinct traffic profiles into a single baseline if they do not share the same distribution. You may need separate baselines per `service`, `region`, `operation`, or time-of-week, while controlling group counts to avoid data sparsity.

### Seasonality Example

Suppose a search API typically sees high traffic at 9:00 AM on weekdays. Comparing 9:00 AM traffic against the overnight average will always produce false anomalies. A better baseline compares against equivalent time windows from recent weekdays while accounting for known campaigns and product changes.

Baselines must be updated with controls. Do not automatically learn from all incoming data while the system might be degraded; if a prolonged anomaly enters the baseline, the model will gradually treat the broken state as normal.

## 4. Common Anomaly Detection Approaches

No single algorithm is best for every metric. Choose a method based on data distribution, seasonality, latency requirements, and explainability.

| Method | Idea | Suitable When | Limitations |
|---|---|---|---|
| Static threshold | Compare against a fixed value | Clear technical/business limits exist (SLO, quota, capacity) | Cannot adapt to shifting traffic and seasonality |
| Rolling mean/stddev | Compare against recent window mean and standard deviation | Metric is fairly stable with roughly symmetric distribution | Sensitive to outliers and trends; distribution assumptions may fail |
| Median and MAD | Use median and median absolute deviation to reduce outlier influence | Skewed data or sporadic spikes | Must handle `MAD = 0` and small sample sizes |
| Percentile band | Compare against historical percentile range for matching slots | Non-normal distributions with sufficient data | Requires enough samples, seasonality awareness, and consistent windows |
| EWMA | Smooth the signal, emphasizing recent observations | Want to detect sustained shifts while damping brief noise | Depends on smoothing factor and can still lag |
| Forecast/seasonal model | Predict expected values by cycle and trend | Clear seasonality and sufficiently long history | Harder to explain; sensitive to regime shifts and dirty data |

### Robust Z-Score with Median and MAD

For a baseline window, compute:

\[
MAD = median(|x_i - median(x)|)
\]

A commonly used robust z-score is:

\[
z_{robust} = 0.6745 \times \frac{x - median(x)}{MAD}
\]

A large absolute value indicates the observation deviates from the median by many multiples of the median absolute deviation. The 0.6745 factor calibrates to a normal distribution under appropriate conditions; it does not make every metric normally distributed.

If `MAD=0`, do not divide by 0 directly. Use a floor suited to the metric's resolution, a percentile method, or another rule. Do not interpret a robust z-score as an incident probability; it is simply a standardized deviation score under the chosen method.

### Seasonal Percentile Bands

For seasonal metrics, compare the current value against historical percentiles at the same hour/day of week. For example, compare Tuesday 10:00 traffic against the 10:00 intervals of recent Tuesdays rather than the full-week average.

You must have enough samples and exclude or label known incident periods. Otherwise, percentile bands will widen due to prior outages.

## 5. Why a High Anomaly Score Doesn't Always Warrant a Page

A high anomaly score only tells you the model sees something unusual. To become an actionable issue, evaluate:

- **Impact:** are users, transactions, or SLOs affected?
- **Magnitude:** is the deviation large enough to cause consequences?
- **Duration:** has it persisted long enough, or is it an isolated spike?
- **Confidence:** are there enough samples and reliable data?
- **Urgency:** if we wait longer, will consequences escalate rapidly?
- **Actionability:** is there an owning team and a concrete action to reduce risk?

For instance, a surge in login attempts could be a valid marketing campaign. If authentication success remains normal, capacity headroom is sufficient, and there are no abuse signals, the anomaly may only need a dashboard note or analysis ticket. Conversely, a moderate error rate increase that breaches the payment flow's SLO may require an immediate page.

## 6. Combining Anomalies with SLIs/SLOs and Business Thresholds

Adaptive thresholds should complement committed thresholds, not replace them.

| Signal | Role of Static/SLO Threshold | Role of Adaptive Threshold |
|---|---|---|
| Availability/error ratio | Defines committed quality limit | Detects early degradation vs. baseline before hitting the limit |
| Latency | Defines unacceptable slow requests | Spots unusual latency increases off-peak or on specific endpoints |
| Traffic | Capacity, rate, or quota limits | Identifies unusual spikes/drops relative to seasonality |
| Queue age | Protects business processing deadlines | Detects unusually fast queue aging compared to normal rhythm |
| CPU/memory | Resource limits or capacity exhaustion risk | Detects rapid consumption trends vs. baseline |

If an SLO is breached, alerts must fire per policy even if the anomaly detector does not trigger. If the anomaly detector triggers while SLIs remain healthy, emit an event/warning for investigation without paging, unless it is a pre-defined high-risk predictive signal.

### Example: Unusual Latency Still Within SLO

p99 latency rises from 120 ms to 260 ms while the SLO limit is 500 ms. The model flags an anomaly because the jump deviates from baseline. If error rate, user journeys, and capacity remain healthy, emit a low-severity alert or log for tracking.

### Example: SLO Breach That Isn't a Statistical Anomaly

An endpoint always has high latency late in the day due to traffic mix, so the adaptive baseline has learned that level. If latency exceeds the 500 ms SLO, it is still an actionable issue. Baselines must never legitimize sub-SLO quality.

## 7. Check Data Quality Before Trusting an Anomaly

A model is only as trustworthy as its input data. Before alerting, verify:

- Are there enough samples in both the current and baseline windows?
- Does the metric suffer from scrape gaps, delayed ingestion, or duplicates?
- Did a counter reset after a restart?
- Did labels change after a deploy or instrumentation update?
- Does low traffic cause ratios to swing wildly due to a small denominator?
- Is a zero denominator or empty vector being misinterpreted as 0?
- Is there a valid change such as a batch job, campaign, or maintenance?

Distinguish three states:

1. **Healthy/normal:** data is complete and signal is within acceptable bounds.
2. **Anomalous:** data is valid but deviates from baseline.
3. **Unknown/no data:** data is missing or quality is insufficient to conclude.

Never map `Unknown` to `Healthy`. Create dedicated alerts for missing telemetry or model evaluation failures, owned by the observability/platform team.

## 8. Guarding Against False Positives and False Negatives

### False Positives

False positives occur when the detector flags an anomaly without an actionable problem. Common causes:

- Baseline ignores seasonality or holidays.
- Low traffic makes ratios fluctuate sharply.
- Deploys or valid campaigns shift distributions.
- Testing thousands of series independently increases the odds of at least one false alarm.
- Windows are too short or score thresholds are too sensitive.
- Missing data or counter resets are misread as spikes.

Mitigations:

- Enforce minimum sample/traffic thresholds.
- Compare equivalent time-of-week or appropriate seasonality.
- Require sustained deviations or corroboration across related signals.
- Use separate thresholds for warnings and pages.
- Combine anomalies with user SLIs, saturation, or business outcomes.
- Track precision and on-call feedback, not just anomaly counts.

### False Negatives

False negatives occur when an issue exists but the detector stays silent. Causes:

- Baseline is contaminated by previous incident data.
- Model learns too fast and treats prolonged errors as normal.
- An incident starts small and creeps upward under the score threshold.
- SLO is violated yet still fits within the historical baseline.
- A small tenant or region is impacted but masked by aggregated metrics.

Mitigations:

- Keep static SLO/business guardrails independent.
- Freeze or tag baseline data during known incidents and maintenance.
- Monitor by appropriate region/operation/tenant groups rather than only global totals.
- Review missed incidents and update features/baselines.
- Run synthetic checks independent of statistical models.

## 9. From Anomaly Event to Actionable Alert

Do not route every anomaly event straight to the pager. Tier responses into layers:

| Tier | Condition | Appropriate Channel | Expected Action |
|---|---|---|---|
| Observation | Minor baseline deviation or high score with no impact | Dashboard/event stream | Monitor and analyze trends |
| Warning | Confident, sustained deviation or capacity risk without SLO breach | Ticket/chat during working hours | Inspect baseline, workload, and recent changes |
| Page | User impact, SLO burn, business deadline risk, or imminent severe risk | On-call page | Verify, mitigate, and update incident |
| Data quality alert | Missing samples, model failure, or invalid baseline | Observability/platform team | Restore telemetry/model before assessing health |

Every paging alert must state clearly:

- Affected metric and scope.
- Baseline/expected band and current value.
- Deviation, time window, and sample count.
- Related user SLI/SLO or capacity signals.
- Severity, owner, dashboard, and runbook.
- First action or verification step.

Never send just `anomaly_score=8.7`. The on-call engineer needs to know which metric deviated, against which baseline, under what conditions, and why action is needed.

## 10. Prometheus Example: Combining Baselines and Guardrails

Prometheus is commonly used for static thresholds, recording rules, and alert conditions. Adaptive baselines can be computed in an external pipeline or via recording rules updated by a modeling system. The example below assumes baseline series are exported to Prometheus:

```promql
http_request_duration_seconds:p99:rate5m
>
http_request_duration_seconds:p99:adaptive_upper_bound
```

This condition detects p99 exceeding the adaptive baseline band. Before paging, add minimum traffic checks and combine with SLI/SLO or duration conditions. Conceptual example:

```promql
(
  http_request_duration_seconds:p99:rate5m
  >
  http_request_duration_seconds:p99:adaptive_upper_bound
)
and on (service, region)
(
  rate(http_requests_total[5m]) > 1
)
```

The `> 1 request/second` threshold is just an example of minimum traffic; calibrate it per service. Ensure both sides have compatible labels and the baseline series is not stale. PromQL does not build a full seasonal model simply by naming a recording rule; the pipeline generating baselines must be managed, tested, and monitored separately.

An independent static guardrail can page when error ratio breaches the SLO threshold:

```promql
(
  sum by (service, region) (rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by (service, region) (rate(http_requests_total[5m]))
) > 0.05
```

This example uses 5% for illustration. In practice, apply identical filters to numerator and denominator, enforce minimum request volume, use SLI-aligned error definitions, and select an appropriate window. SLO guardrails must be calibrated to service objectives rather than copied from example thresholds.

## 11. Time Windows, Persistence, and Hysteresis

A single anomalous point is rarely enough to page. Useful mechanisms include:

- **Persistence:** require the condition to hold continuously or for a set fraction of a window.
- **Multi-window confirmation:** confirm across short and long windows for fast detection with low noise.
- **Hysteresis:** use distinct trigger and recovery thresholds to prevent rapid firing/resolved flapping.
- **Cooldown:** rate-limit notifications after an event has already been notified.
- **Minimum sample:** require sufficient observations or requests before evaluating ratios.

For example, emit a warning when p99 exceeds the adaptive upper band for 10 consecutive minutes; page when error budget burn is also high or user journeys fail. On recovery, resolve only after the metric stays within normal bounds long enough with valid telemetry.

Do not set persistence too long for issues needing immediate action. If a core transaction is failing broadly, SLO policy may require paging faster than anomaly confirmation.

## 12. Multiple Comparisons and Alert Flood Risk

When evaluating thousands of series every minute, even a low per-series false-positive rate yields many false anomalies. For instance, testing 1,000 independent series at a 1% false-positive rate each produces roughly 10 expected false alerts per cycle. Real series are often correlated so this is only illustrative, yet the multiple-comparisons problem still requires mitigation.

Controls:

- Hierarchical detectors: detect at service/region level first, then drill down to instances when needed.
- Grouping by service, operation, or dependency to avoid per-series paging.
- Page only when anomalies tie to impact or actionable risk.
- Measure false discovery rate or precision on labeled datasets where available.
- Cap new alerts per service and use event aggregation for non-urgent signals.
- Do not blindly ignore small series; inspect critical tenants or regions separately.

## 13. Controlling Model Learning from Incident Data

Adaptive thresholds become dangerous if they automatically update baselines while the system is degraded. Governance controls are needed:

- Label incidents, maintenance, deployments, and campaigns in historical data.
- Exclude or downweight affected windows when training baselines.
- Bound the rate at which baselines can shift to prevent drifting with errors.
- Store baseline/model versions and update timestamps for auditing.
- Compare new models against current ones in shadow mode before using them for paging.
- Maintain baseline rollback capability if false positives/negatives spike.
- Monitor model drift and input data quality.

Never let a model raise thresholds indefinitely simply because a metric keeps worsening. Static guardrails for SLOs or business limits must remain independent.

## 14. Decision Example: Unusual CPU Not Ready for a Page

A batch-processing service sees CPU jump from a 35% baseline to 85% for 12 minutes. The detector flags a strong anomaly:

1. Check the batch schedule: is this a scheduled processing window?
2. Check queue age and completion time: are business deadlines threatened?
3. Check user-facing SLIs: are interactive requests seeing higher latency or errors?
4. Check capacity: does CPU still have headroom; are memory or I/O saturated?
5. Check trend: does CPU drop after the batch finishes or keep climbing?

If the batch is on schedule, queues finish on time, interactive SLIs are normal, and headroom is sufficient, log the anomaly or emit a warning. If high CPU pushes queue age past deadlines or causes interactive API timeouts, it is an actionable issue; page the owning team according to severity.

## 15. Decision Example: SLO Violation Without a Detector Anomaly

An API has a baseline error rate oscillating around 4–6% due to historical traffic mix. The adaptive model treats 5.5% as normal. However, the SLO specifies a maximum 1% error rate:

- The static SLO guardrail detects the breach.
- Burn rate indicates the error budget is being consumed rapidly.
- Service alerts page the on-call team per policy.
- The anomaly detector may stay silent, but it must never block or downgrade the severity of the SLO alert.

After the incident, review the baseline: historical data likely contained poor-quality periods. Never raise a baseline to legitimize error rates that violate commitments.

## 16. Anomaly Alert Design Checklist

Before putting a detector into production paging:

- [ ] Metric is operationally meaningful with a clear owner.
- [ ] Baseline accounts for seasonality, trend, traffic mix, and operating mode.
- [ ] Incident/maintenance data cannot contaminate the baseline.
- [ ] Sufficient samples exist and data quality/no-data checks are active.
- [ ] Statistical method matches metric distribution with clear bounds.
- [ ] Anomaly score is not interpreted as incident probability without calibration.
- [ ] Independent static SLO/business guardrails exist.
- [ ] Alert policy evaluates impact, magnitude, duration, confidence, urgency, and actionability.
- [ ] Tiers separate observation, warning, page, and data-quality alerts.
- [ ] Persistence/hysteresis are tuned without delaying urgent pages.
- [ ] Grouping and flood limits exist when evaluating many series.
- [ ] Notifications state baseline, current value, scope, SLO impact, owner, and runbook.
- [ ] Shadow mode, false positive/negative reviews, and model rollback are in place.
- [ ] Synthetic checks or independent signals cover blind spots.

## 17. Measuring Detection Quality and Actionability

Evaluate models and alert policies using both statistical metrics and operational outcomes:

- **Precision:** of flagged anomalies, what fraction truly warranted investigation or showed impact?
- **Recall:** of known incidents, how many did the detector catch?
- **False alerts per service/week:** non-actionable alerts per service.
- **Detection delay:** time from signal deviation onset to event/alert creation.
- **Actionable page ratio:** proportion of pages leading to concrete action or discovering real issues.
- **SLO misses without anomaly:** count of SLO breaches missed by the anomaly detector.
- **Baseline drift:** magnitude of baseline shift and frequency of rollbacks/adjustments.
- **On-call feedback:** feedback on clarity, usefulness, and next steps.

Do not optimize precision by raising thresholds until incidents are missed. Equally, do not optimize recall by paging on every minor variation. Balance trade-offs based on the cost of false negatives versus the disruption cost of false positives.

## 18. Final Decision Workflow

When an adaptive detector flags an unusual metric:

1. Verify both current data and baseline are valid.
2. Identify which service, region, operation, or dependency the anomaly belongs to.
3. Assess deviation magnitude, sample count, duration, and seasonality.
4. Check user SLIs/SLOs, business outcomes, capacity, and dependency health.
5. Determine whether a concrete action, owner, and deadline exist.
6. Select observation, warning, page, or data-quality alert.
7. Include baseline/model version and evidence in the notification.
8. Post-event, review the decision and update the baseline under controls.

A statistical anomaly is a prompt to ask a question, not a verdict of an incident. An actionable issue is defined by impact, risk, and ability to intervene. When adaptive thresholds complement SLO guardrails, data quality is verified, and notifications state clearly what the recipient must do, on-call teams reduce noise while still catching issues that matter to users.
