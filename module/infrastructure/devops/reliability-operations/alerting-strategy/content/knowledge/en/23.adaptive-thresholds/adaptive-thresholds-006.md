# Evaluating Baseline Shifts After Deployments or Traffic Growth

Adaptive thresholds learn from a system's historical behavior. When a new version is deployed or traffic grows, that behavior can genuinely change: higher request rates, higher or lower baseline latency, shifted cache hit ratios, or different worker needs. Continuing to compare against an old baseline can fire constant alerts even when the change is intentional. Conversely, letting the model immediately learn from new data can normalize a post-deploy regression and raise thresholds enough to mask an incident.

In `DEVOPS_ALERTING_STRATEGY`, evaluating baseline shifts is a critical control step before updating adaptive thresholds. You must distinguish legitimate baseline shifts from service degradations, check SLI/SLO impact, separate traffic volume effects from traffic mix shifts, and allow retraining only after proving system stability. This lesson covers before/after deployment comparisons, evaluating traffic growth, governing baseline learning, and keeping independent guardrails.

## 1. What Is a Baseline Shift?

A baseline describes the typical behavior of a metric in a defined context—such as the same service, region, hour of day, and day of week. A baseline shift occurs when the distribution or level of a metric changes persistently compared to historical data.

For example:

- A query optimization in a new release drops p95 latency from 400 ms to 250 ms.
- A new feature drives a 40% jump in peak-hour request rate.
- A caching change lowers cache hit ratio while raising backend QPS.
- Shifting traffic to another region alters baseline CPU, network, and latency there.
- A regression doubles p99 latency after deployment.

All of these create deviations from the old baseline, yet carry very different meanings. They fall into three categories:

| Change Type | Characteristics | How to Handle |
| --- | --- | --- |
| Legitimate shift (expected shift) | Known, approved cause without violating SLOs | Verify, monitor, then update baseline under controls |
| Regression or incident | Degrades user experience, reliability, or service capacity | Keep old baseline as reference, investigate and remediate; prevent model from absorbing anomaly |
| Unclear cause | Shift observed without sufficient evidence of impact or root cause | Keep under review, collect more data, and do not auto-accept new baseline |

A shift can be valid for load metrics yet invalid for quality metrics. Higher request rates from a campaign are normal; error ratios or latency breaching SLOs under that load still require action. Do not label an entire shift as "expected" merely because a deploy or business event occurred at the same time.

## 2. Why Deployments and Traffic Growth Shift Baselines

Baselines depend on code, configuration, architecture, data, traffic, and user behavior. Common causes include:

**After deployment:**

- Changes to algorithms, data structures, or number of dependency calls.
- Changes to caches, connection pools, batch sizes, or concurrency.
- Changes to resource requests/limits, autoscaling policies, or replica counts.
- Enabling/disabling feature flags or shifting partial traffic to a new version.
- Changes to queries, indexes, serialization, logging, or tracing overhead.

**During traffic growth:**

- Increasing users, requests, or transactions over time.
- Shifting traffic mix: heavier requests, different APIs, or new tenants.
- Changing traffic shares across regions, devices, client versions, or cohorts.
- Campaigns creating bursts outside normal cycles.
- Growing dataset sizes altering query, index, storage, and cache behavior.

Not all metrics scale linearly with traffic. CPU may rise roughly linearly over one load band, while latency can spike nonlinearly as queues or connection pools approach saturation. Absolute error counts can climb simply because request counts rose, while the error ratio remains steady. Therefore, evaluate absolute metrics, traffic-normalized metrics, and user-quality indicators together.

## 3. Distinguishing Baseline Shifts from Regressions

Evaluating a baseline shift requires multiple lines of evidence. Never widen acceptable ranges automatically just because new values sit outside historical bands.

| Evidence | Signs of Legitimate Shift | Signs of Regression |
| --- | --- | --- |
| Change/deploy record | Approved release or config change touching the right component | No matching change or unplanned rollout |
| SLI/SLO | Error ratio, availability, and latency remain within target | SLIs degrade, error budget burn rises, or SLO breaches |
| Latency distribution | Explained shift; tail latency stays within bounds | p95/p99 jumps sharply, heavier tail, or rising timeouts |
| Traffic | Volume and mix match planned changes | Volume unchanged while resources or latency spike |
| Dependencies | No new saturated or failing dependencies | Retries, queues, connections, or dependency latency rise |
| Canary/control | New version meets comparison criteria against control | Canary performs worse than control at the same time and traffic mix |
| Persistence | Shift stabilizes across representative cycles | Shift appears post-deploy and continues deteriorating |

A technically successful deployment does not prove performance did not regress. Health checks, readiness probes, and rollout completion rates do not replace comparing latency, error ratios, saturation, and user journeys.

## 4. Correlating Telemetry with Deployment Events

To evaluate post-deploy shifts, you must know exactly which version served requests at any moment. Collect:

- Normalized release ID or version.
- Rollout start/end timestamps and traffic weight per version.
- Service, environment, region, and cluster.
- Feature flags or key config values changed in the release.
- Owner, change ticket, and link to release/deployment records.
- SLIs/SLOs before, during, and after rollout.

Deployment markers should appear on dashboards so on-call engineers can align metric curves with change timestamps. Use annotations or separate events instead of adding high-cardinality release IDs to every time series unless version-level breakdown is needed.

During gradual rollouts, do not treat a single timestamp as the moment the entire service switched versions. Track canary versus stable traffic weights over time; both cohorts may serve requests simultaneously. Comparing by cohort/version is far more reliable than blending them.

## 5. Comparing Before and After Using Equivalent Windows

Comparing two periods is valid only when contexts match. For example, do not compare post-deploy peak hours against pre-deploy off-peak hours and blame the deployment for higher latency.

When selecting windows, consider:

1. Same day of week and time slot if the metric is seasonal.
2. Same region, environment, service, and traffic cohort.
3. Long enough to smooth brief noise, yet short enough not to mix multiple unrelated changes.
4. Covering both the rollout phase and post-rollout stabilization.
5. Excluding unrelated maintenance or incidents outside the evaluation scope.
6. Comparing traffic volume and mix to ensure the two samples are comparable.

A straightforward approach compares medians, quantiles, and distributions across before/after windows. For seasonal metrics, pick the same weekday and hour. For canary deploys, compare canary and stable cohorts simultaneously within the same region and request class.

Never compare only averages. Averages hide tail latency, small broken cohorts, or extreme slow requests. For latency, inspect histograms, p50, p95, and p99 using proper aggregation; never average per-instance p95s to fabricate a global p95.

## 6. Separating Volume Growth from Traffic Mix Shifts

Traffic growth can raise absolute metrics without altering per-request efficiency. For instance, request rate rises 50%, CPU rises 45%, error ratio stays steady, and latency remains stable. This can be healthy growth if headroom remains.

If volume grows alongside a mix shift, aggregate metrics can mask problems. For example, a surge in lightweight read requests can pull down overall average latency while critical write APIs slow down. Break metrics down by:

- Endpoint/operation or transaction type.
- Region, tenant/cohort, and client version.
- Read/write, synchronous/asynchronous, or dependency type.
- Status code/error class.
- Request size or workload class where collection is permitted.

For fair comparisons, use both absolute and normalized metrics:

| Absolute Metric | Normalized/Complementary Metric | Question Answered |
| --- | --- | --- |
| CPU cores used | CPU per request or CPU/request rate | Did load rise due to more requests or higher cost per request? |
| Error count | Error ratio by operation/status | Did errors rise due to volume or degraded quality? |
| DB query count | Queries/request and latency by query class | Are there more requests or more queries generated per request? |
| Queue depth | Queue age and drain rate | Is the queue large from throughput growth or slow consumers? |
| Connection count | Connections/request, pool utilization, and wait time | Higher load or connection leaks/bursts? |
| Total cost | Cost per transaction or per active user | Is growth efficient or is unit processing getting costlier? |

Normalized metrics still require care. When denominators are tiny, ratios fluctuate wildly; when traffic mix shifts, an aggregate ratio can still hide a degraded cohort. Enforce minimum samples and breakdowns aligned with operational actions.

## 7. Using Robust Baselines and Residuals to Evaluate Shifts

Instead of comparing a metric directly to one raw historical number, adaptive models can estimate an expected value given context:

\[
Expected_t = Baseline(service, region, hour, weekday, traffic\_class)
\]

The residual is the difference between observed and expected values:

\[
Residual_t = Observed_t - Expected_t
\]

For positive, skewed metrics, log ratios or observed-to-expected ratios can be used. Upper bounds can be built from historical dispersion, such as:

\[
Upper_t = Expected_t + k \times RobustScale_t
\]

Where `RobustScale` may be MAD (median absolute deviation) or a calibrated quantile band. Do not pick `k` arbitrarily; evaluate false positives/false negatives on historical data against impact levels.

When baselines shift, compare pre/post residuals and check whether the offset is stable, explained by a change record, and compliant with SLOs. Never simply move `Expected` toward `Observed` just to make residuals vanish.

## 8. Post-Deploy Baseline Evaluation Workflow

A practical workflow has clear steps:

1. **Capture pre-deploy baseline:** save expected ranges, distributions, traffic volume/mix, and SLIs/SLOs by service/region/cohort.
2. **Mark the rollout:** log release ID, timestamps, traffic weights, and config/feature flag changes.
3. **Monitor canary:** compare the new version against stable over the same period and request groups.
4. **Check guardrails:** error ratio, availability, p95/p99, saturation, queue age, dependency errors, and SLO burn.
5. **Assess shift magnitude:** measure medians/quantiles, residuals, dispersion, and stability once rollout completes.
6. **Classify:** expected shift, regression, or unclear; record evidence and owner.
7. **Decide:** keep current baseline, rollback/remediate, or propose a baseline update after observation.
8. **Approve retraining:** update the model only after the service stays stable across defined representative cycles.
9. **Monitor post-update:** track alert volume, detection delay, false positives, and missed incidents.

Do not let "deploy completed" automatically trigger learning a new baseline. Post-rollout phases can involve traffic splits, cache warm-ups, migrations, or background jobs; define explicit criteria for true stability.

## 9. Classifying Legitimate Shifts, Regressions, and Unclear Cases

Decisions can be structured in an evaluation matrix:

| Criterion | Expected Shift | Regression | Unclear |
| --- | --- | --- | --- |
| Change record present | Yes, approved | May or may not exist | Missing or unrelated |
| SLI/SLO | Within targets | Degraded or rising burn | Insufficient data |
| Canary/control | Equivalent or better | Canary worse than control | No control group |
| Metric distribution | Stable, explainable shift | Degraded tail/errors/saturation | Unstable shift or unknown cause |
| Action | Observe, then propose new baseline | Remediate/rollback, keep old baseline | Gather more data; do not retrain |

A single change can combine an expected shift and a regression. For example, a 30% traffic jump may be expected, while a 25% rise in CPU/request post-deploy is abnormal. Separate change components rather than assigning one blanket label to the entire event.

## 10. Protecting Models from Learning Incidents

A core risk of adaptive thresholds is contamination: abnormal data enters training and pulls baselines toward the incident. Over time, the system treats degraded metrics as normal.

Safeguards include:

- Never update baselines from periods with firing critical/high alerts or open incidents.
- Freeze learning during rollouts, migrations, game days, and known major change windows.
- Exclude or label missing/stale data, failed runners, and telemetry discontinuities.
- Require sustained stability before admitting new data into baselines.
- Rate-limit how fast baselines can shift per day or week.
- Record model versions, data windows, and update reasons to enable rollbacks.
- Compare candidate baselines against old baselines and static guardrails before promotion.

Do not freeze learning indefinitely after every deploy. Set explicit resume criteria—such as rollout completion, stable SLIs, zero related incidents, and sufficient representative cycles. Otherwise, stale baselines linger too long and cause prolonged false positives.

## 11. Keeping Static Guardrails Alongside Adaptive Thresholds

Adaptive thresholds catch deviations from history; SLOs and safety limits protect minimum service quality. Both must coexist.

Examples:

- Latency rises 40% above baseline yet stays under SLO: may warrant investigation or a warning depending on persistence and impact.
- Latency rises only 5% above baseline yet breaches the SLO limit: still requires alerting per SLO.
- Request rate surges during a campaign while error ratio and latency stay steady: volume baseline may need updating, not necessarily a page.
- Error ratio breaches fixed limits even before adaptive models register a shift: static guardrails must fire.

Never let adaptive thresholds replace alerts for SLOs, error budgets, hard saturation limits, or business invariants. History-trained models can suffer from bad data, drift, or poisoning during prolonged outages.

## 12. Evaluating Traffic Growth Against Serving Capacity

When traffic climbs, ask not only "does this differ from baseline?" but also "does the system have enough headroom for continued growth and volatility?"

Check:

- CPU/memory headroom and resource growth rate.
- Autoscaler desired/current/max replicas and node capacity.
- Queue depth, oldest message age, and drain rate.
- Database connections, query latency, IOPS, and replication lag.
- Cache hit ratio, evictions, and backend request rate.
- Network bandwidth, NAT, load balancers, and cloud quotas.
- Provider rate limits, 429s, retries, and circuit breaker states.
- SLIs/SLOs, error budget burn, and tail latency.

Valid traffic growth can still push a system to saturation. Update volume baselines for forecasting, while keeping capacity alerts active so platform teams scale resources or optimize workloads. Never raise saturation thresholds merely because high utilization has become frequent.

## 13. Examining Traffic Mix and Cohort Shifts

A service-level baseline can lose representativeness when traffic composition changes—for instance, rising mobile shares, onboarding a large tenant, or heavier write API proportions.

Before updating global baselines, check:

1. Request shares by endpoint/operation before and after.
2. Distribution by region, tenant tier, client version, and device where permitted.
3. Read/write, cacheable/non-cacheable, and heavy/light request ratios.
4. Changes in retry rates from clients or dependencies.
5. Whether small cohorts are degrading despite stable aggregate metrics.

If a cohort behaves distinctly and warrants dedicated action, consider a separate baseline. Avoid creating high-cardinality labels or custom models per tiny tenant without clear operational need. Pick meaningful groups with enough samples.

## 14. Ensuring Sufficient Samples and Controlling Confidence

Baselines computed from few requests swing widely. A 50% error ratio from 1/2 requests does not mean the same thing as 50% from 5,000/10,000 requests.

Enforce conditions:

- Minimum request/sample counts in evaluation windows.
- Minimum historical cycles to identify seasonal patterns.
- Missing-data and scrape-gap checks.
- Separating zero traffic from missing metrics.
- Confidence intervals or metric-appropriate statistics when samples are low.
- Blocking baseline updates during systematic data loss or schema changes.

At low traffic, pair with synthetic probes, time-based SLIs, or component signals. Never interpret "zero failed requests" as "definitely healthy" if there were also zero successful requests.

## 15. Prometheus Example: Comparing Current vs. Same Time Last Week

For metrics with weekly seasonality, a simple check compares current values against the same time last week using `offset 1w`:

```promql
sum by (service, region) (
  rate(http_requests_total[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m] offset 1w)
)
```

This query yields the ratio of current request rate to one week ago. It is a simple comparator, not a complete statistical baseline. A week earlier could have been a holiday, campaign, or incident; compare multiple weeks, use medians/quantiles, and inspect traffic mix.

To assess post-deploy performance, break metrics down by canary versus stable version if instrumentation provides a bounded `version` label:

```promql
histogram_quantile(
  0.95,
  sum by (le, service, region, version) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This query outputs p95 by version and region to compare canary against stable in the same window. Ensure compatible bucket schemas and sufficient traffic per group. Never average per-version p95s to compute overall p95; compute quantiles from histograms aggregated across the intended dimensions.

## 16. Example Alert When Residuals Exceed Expected Bounds

A baseline service might export precomputed metrics:

- `adaptive_metric_observed`: current observed value.
- `adaptive_metric_expected`: context- and seasonality-adjusted expected value.
- `adaptive_metric_upper_bound`: upper bound from baseline and robust scale.
- `adaptive_model_last_update_timestamp_seconds`: timestamp of the latest model update.
- `adaptive_model_data_quality`: data/model quality status.

Illustrative Prometheus rules:

```yaml
groups:
  - name: adaptive-baseline-alerts
    rules:
      - alert: MetricAboveAdaptiveBaseline
        expr: |
          adaptive_metric_observed
          > on (service, environment, region, metric_name)
          adaptive_metric_upper_bound
        for: 10m
        labels:
          severity: warning
          team: service-oncall
        annotations:
          summary: "Metric exceeded adaptive baseline band"
          description: "Check deployments, traffic mix, SLIs/SLOs, and model quality before updating baseline."

      - alert: AdaptiveBaselineModelStale
        expr: |
          time() - adaptive_model_last_update_timestamp_seconds > 7 * 24 * 3600
        for: 1h
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Baseline model has not been updated for a long time"
```

These metrics and labels are an illustrative schema. `metric_name` must be a bounded, standardized set of names. Stale-model rules must fit actual update schedules; not every model retrains weekly. Maintain a separate alert when `adaptive_model_data_quality` reports insufficient data or an invalid model.

Do not alert solely when observed values cross upper bounds. Abnormal drops can be just as critical—such as request rates collapsing to 0, falling consumer throughput, or cache hit ratios rising artificially because traffic stopped. For each metric, define anomaly directions and appropriate lower/upper bounds.

## 17. Approval Process for New Baselines

Before promoting a new baseline to production, record a change proposal:

| Field | Required Content |
| --- | --- |
| Service/metric | Applicable metric, service, environment, region, and cohort |
| Reason for shift | Deploy, traffic growth, feature flag, architecture, or business change |
| Old/new baseline | Median, quantiles, robust scale, and data windows |
| SLI/SLO impact | Error ratio, latency, availability, burn rate, and headroom |
| Data quality | Missing samples, scrape gaps, sample counts, and stability |
| Validation | Canary/control comparisons, equivalent windows, and test cases |
| Guardrails | Static SLO thresholds, saturation limits, and hard business constraints |
| Owner/approval | Service owner, SRE/observability owner, and approver |
| Rollback | How to restore previous model version or old baseline |

New baselines should roll out in shadow mode first: compute and display outputs without altering paging. Compare alerts the candidate model would have fired against the current model, auditing false positives and known incidents. Promote to active alerting only after meeting criteria.

## 18. Monitoring Quality After Updating Baselines

After updating, continue tracking:

- Alert counts by metric, service, region, and severity.
- Ratio of alerts confirmed as regressions versus legitimate shifts.
- Detection delay on real incidents.
- False positives/false negatives via post-incident reviews.
- Share of data excluded from training and exclusion reasons.
- Baseline drift and rate of change in expected values.
- Frequency of model freezes, resumes, and rollbacks.
- Data quality, sample counts, and model freshness.

If alert counts drop sharply right after retraining, do not assume success automatically. The model may have absorbed a regression. Cross-check against incidents, SLIs/SLOs, and fixed guardrails to confirm sensitivity remains intact.

## 19. Synthesis Example: Post-Release Traffic Surge

A new checkout version deploys via canary. An hour later, request rate climbs 35% due to a simultaneous marketing campaign. CPU rises 30%, p95 latency rises 8%, error ratio stays flat, and SLO burn does not increase. Queue age is steady, the autoscaler still has headroom, and canary p95 matches stable within the same region and operation.

The operations team does not immediately raise baselines or loosen thresholds. Instead, they:

1. Cross-check deployment markers and campaign calendars to confirm overlapping events.
2. Inspect traffic mix by endpoint and region.
3. Compare canary against stable at the same timestamp rather than just against the pre-deploy hour.
4. Check error ratio, p95/p99, queue age, dependency latency, and SLO burn.
5. Verify CPU rose proportionally to volume, CPU/request did not rise significantly, and capacity remains sufficient.
6. Monitor across subsequent peak-hour cycles.
7. Propose a new volume baseline after stability is confirmed, keeping SLO and saturation guardrails unchanged.
8. Update the model in shadow mode, verify outputs, and approve promotion.

If p99 latency or error ratio rises on canary even before global SLIs shift much, investigate or roll back—never update the baseline. If traffic growth is valid while capacity headroom shrinks, plan scaling and quota increases before an incident occurs.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Auto-retraining immediately after deploy | Model can learn regressions as normal | Freeze during rollout; verify SLIs/SLOs and approve before resuming |
| Comparing different time windows | Confuses seasonality with baseline shift | Use equivalent windows by weekday/hour/region |
| Inspecting only aggregate metrics | Broken endpoints or cohorts are hidden | Break down by operation, region, and traffic class |
| Watching only absolute error counts | Rising traffic increases errors even when ratio is steady | Inspect counts, ratios, and sample sizes together |
| Watching only average latency | Tail latency and small cohorts are masked | Inspect histograms and p50/p95/p99 properly |
| Ignoring SLOs when adaptive models stay silent | Quality breaches go unnoticed | Keep static SLO and saturation guardrails |
| Updating baselines with incident data | Thresholds drift upward and mask prolonged issues | Exclude incident windows; freeze and version models |
| Skipping traffic mix checks | Aggregate baseline loses representativeness | Audit cohorts/operations and sample adequacy |
| Looking only at deploy markers | Misattributes campaign or provider events to releases | Correlate changes, traffic, dependencies, and SLIs |
| Lacking model rollback | Hard to recover when a new baseline causes false negatives | Version models, use shadow mode, and maintain rollback paths |

## 21. Principles to Remember

- A baseline shift can be a legitimate change, a regression, or unclear; never auto-accept every shift.
- Cross-check deploy/change records, traffic volume/mix, dependencies, and SLIs/SLOs before concluding.
- Compare equivalent windows across hour, weekday, region, and cohort.
- Use simultaneous canary/control comparisons to isolate the impact of new versions.
- Inspect absolute metrics, normalized metrics, sample sizes, and tail distributions.
- Never let adaptive models learn from incidents, unstable rollouts, or missing/poor-quality data.
- Keep static SLOs, error budgets, and saturation guardrails independent of adaptive thresholds.
- Update baselines only after stabilization, verification, approval, and shadow evaluation.
- Version models, record update reasons, and maintain rollback capability.
- Post-update, monitor false positives, false negatives, detection delay, and baseline drift.
