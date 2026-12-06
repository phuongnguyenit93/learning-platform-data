# Combining Adaptive Thresholds with Fixed Impact Limits

A metric sitting far outside its normal level is not necessarily a page-worthy incident. Tripling traffic can be completely normal during peak hours; conversely, latency rising only slightly above baseline yet already breaching an SLO limit can still cause user errors. Adaptive thresholds help spot unusual behavior in context, while fixed limits protect the objectives and impact boundaries the system must never cross.

In **DEVOPS_ALERTING_STRATEGY**, both threshold types must work together to generate actionable alerts grounded in service health, SLOs, and user impact. This lesson covers building adaptive baselines, bounding models with fixed guardrails, pairing anomaly conditions with minimum impact floors, protecting baselines from incident contamination, and testing policies before production rollout.

## 1. Why Combine Both Threshold Types?

A fixed threshold is a preconfigured value—for example, p95 latency above 800 ms, error ratio over 2%, or disk usage above 90%. It is easy to explain and aligns well with SLOs, SLAs, capacity limits, or safety boundaries. However, a single fixed value can be too sensitive in one context and too loose in another.

An adaptive threshold is computed from observed system behavior, such as baselines by hour of day, day of week, or recent trends. It captures unusual shifts that fixed thresholds struggle to describe. Relying solely on baselines, however, risks learning abnormal periods, alerting on harmless changes, or missing prolonged degradations.

| Threshold Type | Strengths | Risks If Used Alone |
|---|---|---|
| Fixed | Clear, stable, tied directly to SLOs or technical limits | Does not adapt to seasonality, traffic, or inter-service differences |
| Adaptive | Reflects behavior across time and context | Can be noisy, learn from incidents, or drift past acceptable levels |
| Combined | Detects anomalies while protecting impact limits | Requires clear combination logic and edge-case testing |

The goal is not to replace one threshold type with the other. Adaptive thresholds detect deviations from expected behavior; fixed limits define unacceptable impact or boundaries that must not be crossed.

## 2. Distinguishing Baselines, Thresholds, and Guardrails

Keep three concepts distinct:

- **Baseline:** describes the normal level or range of a metric in a defined context.
- **Adaptive threshold:** boundary derived from the baseline and variability, used to detect an unusual observation.
- **Fixed guardrail:** limit set by SLOs, SLAs, capacity, safety, or minimum impact levels.

Example for p95 latency:

- Off-peak p95 baseline might be 120 ms.
- Adaptive upper threshold might be 220 ms based on historical variation.
- Fixed SLO limit might be 500 ms.
- Fixed impact floor might require error ratio above 1% or failed requests exceeding a minimum count before paging.

A metric breaching the adaptive threshold while still below the SLO limit may be an anomaly worth tracking or ticketing. If the metric breaches the fixed SLO limit, that is an independent condition requiring action per service policy, even if recent baselines have crept upward.

Never treat a baseline as the definition of "healthy." A baseline only describes what has been observed; SLOs and guardrails express what is acceptable.

## 3. Identifying Which Metrics Suit Adaptive Thresholds

Adaptive thresholds work well when metrics exhibit recurring patterns or load-dependent baselines. Examples include:

- Request rates varying by hour of day and day of week.
- Queue depth rising during scheduled batch windows.
- CPU utilization following load schedules.
- Latency cycling with traffic or data sync intervals.
- Concurrent connections fluctuating with user activity.

Some metrics generally require fixed limits or direct policies:

- SLO latency/error/availability targets.
- Disk or memory approaching resource limits.
- Certificates nearing expiration.
- Backup age exceeding RPO.
- RTO exceeded during restore tests.
- Healthy replica counts below minimum requirements.
- Error budget consumption exceeding agreed limits.

Not every metric needs an adaptive model. For boundaries with safety or contractual meaning, keep fixed thresholds as the primary condition. Baselines can still provide early warnings before hitting those limits.

## 4. Selecting Seasonality-Aware Baselines

A good baseline compares equivalent time periods. Comparing 02:00 traffic with 14:00 traffic generates false anomalies if the system has a diurnal cycle.

| Dimension | Example | Comparison Strategy |
|---|---|---|
| Hour of day | Traffic rises during business hours | Compare with the same time window on equivalent days |
| Day of week | Weekdays differ from weekends | Maintain separate baselines by day of week |
| Day of month | End-of-month batch or reconciliation | Tag business calendars or periodic seasonality |
| Known events | Flash sales, campaigns, closing dates | Use an approved event calendar or separate policy |
| Region | Different timezones and traffic profiles | Compute per-region baselines when data is sufficient |

Do not fragment baselines across too many labels. Giving every pod, customer, or individual request its own baseline leads to data sparsity and high cardinality. Choose operationally meaningful dimensions like `service`, `environment`, `region`, or normalized routes.

When historical data is insufficient, use fixed thresholds or simple controlled baselines. Never let a model output precise-looking thresholds backed by just a handful of data points.

## 5. Computing Adaptive Thresholds from Historical Data

Several techniques build adaptive thresholds. The choice depends on metric distribution, seasonality, and required explainability.

### Median and Median Absolute Deviation

For data where outlier resistance matters, use the median and MAD (Median Absolute Deviation):

\[
MAD = median(|x_i - median(x)|)
\]

An upper threshold can be constructed as:

\[
T_{adaptive} = median(x) + k \times 1.4826 \times MAD
\]

The 1.4826 factor scales MAD to approximate standard deviation for roughly normal data. The multiplier \(k\) must be selected and tuned against false positives, false negatives, and risk level; no single value fits all metrics.

### Quantiles

You can use high quantiles of comparable history, such as p95 or p99. This fits skewed, non-normal distributions. Sufficient sample counts are required, and historical windows containing frequent incidents must be avoided.

### Time-Series Forecasting

A forecasting model can generate prediction intervals by hour/day and compare current observations against those intervals. Monitor prediction error, model freshness, and interval coverage.

Whichever method you choose, record the baseline, threshold, model version, and computation timestamp. This lets on-call engineers see why an alert fired and makes decisions reproducible.

## 6. Bounding Adaptive Thresholds with Fixed Min/Max Limits

A model can propose thresholds that are too low during quiet periods or too high after a prolonged degradation. Bound usable threshold values with a fixed floor and ceiling.

For metrics with an upper boundary:

\[
T_{effective} = min(max(T_{adaptive}, T_{floor}), T_{ceiling})
\]

Where:

- \(T_{floor}\) is the minimum threshold, preventing overly sensitive alerts when the baseline is very low.
- \(T_{ceiling}\) is the maximum threshold, stopping thresholds from drifting high enough to hide incidents.
- \(T_{adaptive}\) is the model-proposed value.
- \(T_{floor}\) must be less than or equal to \(T_{ceiling}\).

For example, a model predicts a CPU threshold of 96%, but policy caps thresholds at 85%. The effective threshold is clamped to 85%. If the model proposes 12% during a very quiet hour while policy suppresses alerts below 30%, the effective threshold becomes 30%.

This guardrail constrains the model's output. It does not replace fixed impact limits such as latency SLOs or error budgets; both types of limits coexist.

## 7. Pairing Anomalies with Minimum Impact Floors

An anomaly does not automatically cause user impact. Doubling request rate could be a valid campaign, while a 20% latency bump on a low-traffic route might not warrant a page.

A useful combination pattern is:

\[
Alert = Anomaly \land ImpactFloor
\]

Where:

- `Anomaly` indicates the metric deviates significantly from the adaptive baseline.
- `ImpactFloor` requires minimum evidence of impact, such as error ratio, failed request count, latency, or SLO burn.

For example: page when error ratio exceeds 2%, request volume exceeds 10 requests/second, and the metric exceeds the adaptive error baseline. These values are illustrative only; tailor them to your service's traffic and SLO.

This cuts pages from harmless fluctuations while catching impactful degradations. Be careful with low-traffic services: rare but critical business flows may be missed if volume floors are too high. For those journeys, use synthetic transactions or dedicated business rules.

## 8. Combining Anomalies with Fixed Hard Limits

A hard limit may need to fire regardless of the baseline. If p95 latency breaches the SLO limit or disk usage nears write-failure territory, do not wait for an anomaly detector's confirmation.

A general policy:

\[
Alert = HardLimit \lor (AdaptiveAnomaly \land ImpactFloor)
\]

- `HardLimit` protects fixed, unambiguous boundaries.
- `AdaptiveAnomaly` detects unusual deviations relative to baseline.
- `ImpactFloor` filters out anomalies without sufficient impact.

For example:
- Page if p95 latency exceeds 1 second for 3 consecutive minutes.
- Page if latency exceeds the adaptive threshold AND error ratio exceeds 2% with sufficient traffic.
- Create a ticket if only the adaptive threshold is exceeded without affecting SLOs or users.

Use separate alert rules for hard limits and anomalies to keep severities, summaries, and runbooks distinct. If combined into one `OR` rule, make sure recipients can tell which branch triggered.

## 9. Example Policy for Latency

Suppose an API has:
- An adaptive upper threshold computed from same-hour, same-region baselines.
- A fixed latency SLO limit of 800 ms.
- An error ratio impact floor of 2%.
- A minimum request rate of 10 requests/second.

The policy might look like:

| Condition | Response |
|---|---|
| p95 exceeds adaptive threshold, error ratio is low, traffic is normal | Log anomaly or create a ticket |
| p95 exceeds adaptive threshold, error ratio > 2%, traffic sufficient | Page owner per SLO impact policy |
| p95 exceeds 800 ms across the confirmation window | Page per hard SLO limit |
| p95 rises, but synthetic user journeys pass and error ratio is stable | Investigate/ticket, do not page yet |
| Adaptive threshold hits configured ceiling | Check model drift and raise a model-quality alert |

Do not apply the same fixed latency limit to every endpoint. A synchronous user-facing API needs tighter bounds than a batch task. Scope SLOs by route or service tier where meaningful, while keeping baseline dimensions dense enough for valid statistics.

## 10. Example Policy for Error Rate and Traffic

Error ratios become unstable at low request volumes. One failure out of two requests produces a 50% rate, which rarely signals a widespread outage. Conversely, a 1% error rate across tens of thousands of requests affects many users.

Combine:

- Adaptive thresholds on error ratio or error count.
- Fixed SLO limits on error ratio.
- Minimum sample volume so ratios are meaningful.
- Absolute error counts or affected user/transaction counts where needed.
- Error budget burn to measure budget consumption speed.

Example decision table:

| Signal | Additional Condition | Action |
|---|---|---|
| Error ratio anomaly | Very low volume | Monitor or rely on synthetic checks |
| Error ratio anomaly | Sufficient volume and rising error count | Ticket or page based on impact level |
| Error ratio exceeds SLO limit | Persists across confirmation window | Page |
| Unusual traffic increase | SLIs healthy, no saturation | Record anomaly; do not auto-page |
| Traffic increase with rising saturation/errors | Capacity or SLO affected | Page owning team |

For rare but high-value transactions, volume floors may be inappropriate. Use business conditions—like failure of a critical transaction, synthetic probes, or event-based alerts—instead of statistical ratios over tiny samples.

## 11. PromQL Example with Precomputed Thresholds

Prometheus does not construct complex seasonal baselines in a single simple query. In production, a modeling or analytics pipeline typically exports recording metrics such as:

~~~text
service:latency_p95_seconds:adaptive_upper
service:latency_p95_seconds:hard_limit
service:request_error_ratio:rate5m
service:request_rate:rate5m
service:latency_p95_seconds:observed
~~~

These metrics need consistent, stable label sets such as `service`, `environment`, `region`, and `route`. Metric names here are illustrative conventions; verify actual metric names before deployment.

Example alert when latency is anomalous and impactful:

~~~yaml
groups:
  - name: adaptive-latency-alerts
    rules:
      - alert: LatencyAdaptiveAnomalyWithImpact
        expr: |
          (
            service:latency_p95_seconds:observed
            >
            on (service, environment, region, route)
            service:latency_p95_seconds:adaptive_upper
          )
          and on (service, environment, region, route)
          (
            service:request_error_ratio:rate5m > 0.02
          )
          and on (service, environment, region, route)
          (
            service:request_rate:rate5m > 10
          )
        for: 5m
        labels:
          severity: page
          team: api-platform
        annotations:
          summary: "Anomalous latency with user impact"
          description: "p95 exceeds adaptive baseline, error ratio > 2%, and traffic is sufficient."
          runbook_url: "https://runbooks.example/api/latency"
~~~

Separate alert for the hard limit:

~~~yaml
- alert: LatencyFixedSloLimitBreached
  expr: |
    service:latency_p95_seconds:observed
    >
    on (service, environment, region, route)
    service:latency_p95_seconds:hard_limit
  for: 3m
  labels:
    severity: page
    team: api-platform
  annotations:
    summary: "Latency breached fixed SLO limit"
    description: "Check route, dependencies, and saturation."
    runbook_url: "https://runbooks.example/api/latency"
~~~

These illustrative expressions assume normalized metrics with compatible label sets. Mismatched labels can cause vector operations to return empty results. Test in the expression browser and verify recording rules before production use. Ensure `observed` p95 covers the same window as the threshold metric; never compare quantities with different units or scopes.

## 12. Protecting Baselines from Incident Contamination

A major risk of adaptive thresholds is continuing to learn while the service is degraded. If latency creeps upward over several days, the baseline rises with it; the adaptive threshold may slowly accept broken performance as normal.

This is baseline contamination. Safeguards include:

- Exclude periods with active firing alerts from training sets.
- Exclude tagged incidents, maintenance, and abnormal deployments.
- Add an update lag so the model does not immediately learn fresh observations.
- Use robust statistics or cap threshold drift rates.
- Freeze baselines whenever a fixed guardrail is breached.
- Use curated data or revert to the pre-incident baseline version.
- Monitor model drift and unusual threshold shifts.
- Version baselines to support rollbacks.

Never treat all incoming data as normal automatically. Models require independent validation and quality monitoring.

## 13. Handling Cold Starts and Missing Data

A new service, route, or region may lack enough history for a baseline. Do not compute adaptive thresholds from sparse samples.

A cold-start policy can be:

1. Use fixed thresholds derived from SLOs or service policies.
2. Collect data over a sufficiently representative period.
3. Verify seasonality and recurring events.
4. Run adaptive thresholds in shadow mode to observe without paging.
5. Compare findings against real incidents and fixed guardrails.
6. Enable alert routing only once baseline confidence is sufficient.

If telemetry is missing, never treat it as normal or automatically lower thresholds. Create dedicated alerts for missing data, stale model outputs, or unrefreshed baselines.

For low-traffic services, synthetic monitoring can offer steadier signals. Do not force a statistical model onto a metric lacking enough samples.

## 14. Choosing Evaluation Windows and Confirmation Times

Adaptive thresholds depend on both historical windows and current evaluation windows. Too short a window makes thresholds react to noise; too long a window delays detection of real changes.

Distinguish between:

- **Training window:** historical span used to calculate the baseline.
- **Evaluation window:** span used to compute the current metric.
- **Seasonal window:** equivalent historical points by hour/day/week.
- **`for` duration:** how long a condition must hold continuously before firing.
- **Refresh interval:** how often baselines/thresholds are recomputed.

For example, latency might use a 5-minute p95 evaluation window, compare against baselines from the same hour over recent weeks, refresh thresholds hourly, and require a 5-minute `for` duration. These values are illustrative; balance detection delay against noise.

Never let the training window include the immediate current period in a way that absorbs an anomaly right away. Build in a lag or exclude recent samples per model design.

## 15. Combining Adaptive Thresholds with SLOs and Error Budgets

SLOs are fixed guardrails reflecting service quality targets. Adaptive thresholds can catch shifts earlier, but must never alter SLOs.

Example:
- Availability SLO is 99.9%.
- Error budget is derived from the target and SLO window.
- Adaptive anomaly detects error ratio rising above the same-hour baseline.
- Fixed burn-rate policy determines when error budget consumption is too fast.

A two-branch design:
- Page when burn rate exceeds the defined SLO threshold, regardless of adaptive baseline.
- Ticket or emit early warning when an anomaly appears while burn rate is still below paging levels.

Never use adaptive baselines to relax SLOs or auto-adjust reliability targets. Changing an SLO is a reviewed product/operational decision, not an auto-learned behavior of an alerting model.

## 16. Classifying Severity Under Combined Thresholds

The same anomaly can trigger different responses depending on fixed guardrails and impact.

| Condition | Suggested Severity | Action |
|---|---|---|
| Isolated adaptive anomaly, no impact yet | Info or ticket | Monitor and verify baseline |
| Adaptive anomaly with impact floor met | Ticket or page per SLO | Investigate with owner |
| Fixed SLO limit breached | Page per service policy | Mitigate user impact |
| Hard safety/capacity limit breached | Page/incident | Immediate mitigation |
| Baseline drift or abnormal model output | Ticket for alert model owner | Audit model quality |
| Metric or baseline missing data | Telemetry alert | Restore observability |

Do not let a metric's severity oscillate every time the baseline refreshes. Use explicit response tiers with hysteresis or confirmation durations where needed.

## 17. Runbook When Adaptive Thresholds and Fixed Limits Disagree

Several situations can occur:

- Adaptive threshold breached while fixed SLO still passes.
- Fixed SLO breached even though adaptive threshold has not triggered.
- Adaptive threshold drifting upward while fixed ceiling stays flat.
- Baseline missing data or model stale.
- Current metric below threshold while error budget burn accelerates.

Runbooks should instruct operators to:

1. Identify whether the alert fired from the adaptive branch or a fixed guardrail.
2. Inspect observed metric, baseline, threshold, model version, and last refresh time.
3. Cross-check SLIs, error budget, traffic volume, and synthetic probes.
4. Check recent deployments, maintenance, campaigns, or business events.
5. Verify whether the baseline contains incident or abnormal data.
6. If a fixed guardrail is breached, act per the SLO/runbook even if the model reports no anomaly.
7. If only the adaptive anomaly fired, verify impact and file a ticket/investigate per policy.
8. If the model is stale or drifting, fall back to approved fixed thresholds and notify the pipeline owner.
9. After remediation, check whether the baseline needs rebuilding or incident-window exclusion.
10. Document decisions, evidence, and threshold adjustments for review.

Never raise thresholds just to silence an alert without finding the root cause. Any change to fixed limits or baseline policies needs an owner, review, and rollback path.

## 18. Testing Combined Policies Before Rollout

Testing must cover normal seasonal data, non-impactful anomalies, and incidents breaching fixed limits.

| Scenario | Adaptive Threshold | Fixed Guardrail | Expected Outcome |
|---|---|---|---|
| Normal peak-hour traffic surge | Baseline rises accordingly | SLO still passes | No page |
| Unusual latency rise with low error ratio | Breached | Impact floor not met | Monitor or ticket |
| Latency anomaly with error ratio/volume above floor | Breached | Impact floor met | Page per policy |
| Latency breaches hard SLO limit despite high baseline | Not breached | Hard limit breached | Page independently |
| Baseline proposes threshold above ceiling | Clamped to ceiling | Ceiling enforced | Does not hide degradation past ceiling |
| Baseline proposes overly low threshold | Raised to floor | Floor enforced | Avoids noise from low baseline |
| New service lacking sufficient history | Unreliable | Fixed fallback active | Do not page using adaptive logic |
| Prolonged incident inflates baseline | Baseline frozen/data excluded | Hard limit stays active | Does not learn incident |
| Telemetry or model output lost | No valid threshold | Fixed fallback remains | Missing data/model alert fires |
| Anomalous metric during very low traffic | Anomaly flagged | Volume floor not met | No page except synthetic/business rule |
| Fast error budget burn despite normal baseline | Possibly no anomaly | SLO burn guardrail met | Page per SLO |
| Threshold model shifts abruptly | Drift detected | Guardrail unchanged | Ticket model owner |

Use historical data labeled with incidents and normal periods to measure false positives/false negatives. Run in shadow mode before enabling paging; compare projected alerts with real incidents and on-call decisions.

## 19. Monitoring the Quality of Adaptive Thresholds

Adaptive thresholds must be monitored like any production component. Useful metrics include:

| Metric | Meaning |
|---|---|
| Threshold value | Actual threshold output by the model |
| Baseline freshness | Time elapsed since the last baseline update |
| Prediction error | Deviation between forecast and observation |
| Threshold drift | Rate of threshold change over time |
| Model coverage | Percentage of services/routes with sufficient baseline data |
| Anomaly rate | Frequency at which metrics exceed adaptive thresholds |
| Actionable anomaly ratio | Share of anomalies leading to useful investigation/action |
| Guardrail breach count | Number of fixed SLO/capacity limit breaches |
| False positive/negative reviews | Audit results from incidents and on-call feedback |

If thresholds climb continuously, check whether the baseline is learning degradation or workload truly changed. If anomaly rates spike after a model update, inspect version, inputs, and seasonal features.

Never let threshold metrics themselves trigger an uncontrolled adjustment loop. All model and guardrail changes should have versions, audit trails, and rollbacks.

## 20. Pre-Production Checklist for Combined Thresholds

- [ ] Baselines, adaptive thresholds, and fixed guardrails are clearly separated.
- [ ] Selected metrics have enough data and appropriate seasonal behavior.
- [ ] Baselines compare equivalent time windows.
- [ ] Statistical methods, training windows, and refresh intervals are documented.
- [ ] Adaptive thresholds have fixed floors/ceilings where needed.
- [ ] SLOs, SLAs, and hard safety limits retain independent alert branches.
- [ ] Impact floors include appropriate volume guards without missing low-traffic critical flows.
- [ ] `AND`/`OR` logic between anomalies and impact is documented.
- [ ] Baselines exclude known incidents, maintenance, and abnormal data.
- [ ] Cold-start fallbacks and missing/stale model alerts are configured.
- [ ] Alerts include owner, severity, runbook, and metric evidence.
- [ ] Vector matching, label sets, and metric units are verified.
- [ ] Shadow mode completed with false positive/false negative evaluation.
- [ ] Threshold drift, prediction error, and model coverage are monitored.
- [ ] Versioning, review, and rollback exist for both models and guardrails.
- [ ] Tested anomaly-only, hard-limit-only, both-true, and missing-telemetry scenarios.

Combining adaptive thresholds with fixed impact limits keeps alerting sensitive to contextual changes while preserving committed reliability targets. Baselines surface what is unusual; SLOs, hard limits, and impact floors decide when an anomaly requires action. When models are bounded, shielded from incident data, and tested across edge cases, alerts become quieter without weakening detection of critical incidents.
