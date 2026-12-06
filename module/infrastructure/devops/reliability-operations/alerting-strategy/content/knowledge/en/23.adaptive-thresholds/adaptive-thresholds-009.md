# Evaluating Forecasting Methods Before Using Them for Paging

A forecasting model might estimate that CPU will cross a threshold in 20 minutes, disk space will run out in a few hours, or incoming traffic is about to exhaust serving capacity. However, a forecast is not automatically a page-worthy alert. Models can fail when traffic shifts, seasonality is unusual, data is missing, or a new application version was just deployed. Putting an unevaluated model into paging workflows risks waking on-call engineers on bad forecasts or missing real incidents.

You must evaluate both forecast accuracy and the operational value of alerts generated from those forecasts. A model with low average error can still predict too late, miss sudden spikes, or trigger incessant alerts during normal peak hours. Conversely, a simple model that is stable, explainable, and predicts early enough can outperform a complex one.

This lesson belongs to the **Adaptive Thresholds** chapter of the **DEVOPS_ALERTING_STRATEGY** module. The module focuses on designing actionable operational alerts grounded in service health, SLOs, and user impact; setting thresholds; reducing noise via grouping and inhibition; routing to on-call teams; building runbooks; and testing alerting pipelines. Accordingly, model evaluation criteria must tie directly to operational decisions: whether alerts arrive on time, reach the right people, carry sufficient evidence, and prescribe concrete actions.

## 1. How Does Forecasting Differ from Thresholds and Anomaly Detection?

Three approaches are commonly used to detect risks:

| Approach | Question Answered | Example |
|---|---|---|
| Static threshold | Is the current metric above a fixed limit? | CPU > 90% for 10 minutes |
| Anomaly detection | Does the current metric differ significantly from typical behavior? | Traffic unusually low compared to the same hour on recent days |
| Forecasting | Given the model's estimates, what is likely to happen in the future? | Disk free space projected to hit 5% in 3 hours |

Forecasting typically estimates future values or the probability that a condition will occur within a horizon. Forecast-based alerts can give on-call teams time to act before an SLO is breached, provided they clearly state:

- Metric and target entity being forecast.
- Forecast generation timestamp and input data span.
- Forecast horizon.
- Forecasted value and uncertainty bounds.
- Threshold or event predicted to occur.
- Remaining lead time to act.
- Concrete action the recipient must take.

Do not use forecasts to replace all static thresholds. Safety limits such as temperature, maximum storage, or max connections still require direct thresholds. Forecasting adds early warning; direct thresholds still detect incidents already underway.

## 2. Defining the Problem Before Choosing a Model

### 2.1. Define the Target Quantity and Event

First, explicitly state what the model will forecast. Examples:

- CPU or memory usage over the next 15 minutes.
- Remaining free disk space in 2 hours.
- Queue lag crossing a limit within 30 minutes.
- Error rate likely to breach threshold in the next SLO window.
- Request demand over the next hour exceeding validated serving capacity.

Avoid vague goals like "predict incidents." Incidents stem from diverse causes and signals. Pick an observable metric or event tied directly to an action.

### 2.2. Match Forecast Horizon to Remediation Time

The forecast horizon must exceed the time on-call teams need to act, though uncertainty generally grows with longer horizons.

| Problem | Suggested Horizon to Test | Possible Actions Required |
|---|---|---|
| Disk filling up | 1–6 hours | Expand volume, clean up data per retention policy |
| Rising queue lag | 5–30 minutes | Scale consumers, throttle producers, or fix dependency |
| API capacity | 15–60 minutes | Check autoscaling, resource limits, and load plans |
| Error budget burn | 5–60 minutes depending on SLO window | Investigate errors, roll back, or mitigate impact |

These are experimental starting points, not defaults for every service. If an action takes 40 minutes to execute, a 5-minute warning has little value. Conversely, a 12-hour forecast whose accuracy collapses past 30 minutes is equally unusable for paging.

### 2.3. Define Forecast Granularity and Scope

Decide whether the model predicts by service, region, cluster, instance, endpoint, or tenant. Coarse aggregation can hide a component nearing its limit; excessive granularity creates thousands of sparse time series and fragmented alerts.

Pick scope based on how teams operate:

- If on-call teams act at the service level, forecasts should aggregate cleanly by service.
- If a region has separate capacity and SLOs, keep signals per region.
- If resources are allocated per instance, instance-level forecasts spot nodes or volumes about to fill.
- If user journeys depend on one endpoint, do not forecast only a service-wide mean.

Tag owner, environment, region, and workload class for proper routing and scoped evaluation.

## 3. Preparing Data for Fair Evaluation

### 3.1. Data Must Reflect Real Operations

Gather enough history to span meaningful cycles: weekdays, weekends, peak hours, batch cycles, release days, and seasonal load surges. A model trained only on normal business days can misfire during promotional days or end-of-month closings.

Datasets should include:

- Consistent timestamps and clear units.
- Service, region, instance, and analytical labels.
- Input metrics, actual observed values, and sample quality states.
- Deployments, config changes, maintenance windows, and autoscaling events.
- Confirmed incidents, start/end timestamps, and affected scope.
- SLOs, direct thresholds, and breach timestamps.
- Missing-data intervals, scrape failures, and monitoring outages.

Historical data must represent both normal states and plausible future fluctuations. If the system recently changed architecture, older history may no longer be relevant; re-verify representativeness.

### 3.2. Handling Missing Data and Outliers

Never blindly fill gaps with zeros. A CPU value of `0` may be valid during idle periods, or it may indicate a scrape failure. Distinguish `missing`, `stale`, `zero`, and `not applicable`.

Steps to follow:

1. Identify why samples are missing: exporter, network, collector, label churn, or service downtime.
2. Flag data quality so models do not learn observation errors as normal behavior.
3. Choose an appropriate handling strategy: drop samples, interpolate within bounded limits, or use missing-data-tolerant models.
4. Track missing-sample rates by service and time.
5. Check whether outliers are real incidents, legitimate shifts, or telemetry bugs.

Do not discard every unusual spike from training sets. If load spikes represent normal seasonal behavior, dropping them causes future false alarms. If a spike was a rare incident, keep it labeled so you can test whether the model detects the risk.

### 3.3. Avoiding Future Data Leakage

When evaluating forecasts, use only data the model could genuinely know at forecast time. Never include features computed from later timestamps, incident statuses updated retroactively, or deployment records that did not exist yet when predicting.

For example, when forecasting at 10:00 for 10:30, features may come only from timestamps no later than 10:00. Normalization, feature selection, imputation, and parameter tuning must likewise run strictly inside each test fold's training slice.

Data leakage produces artificially glowing backtest metrics that fail to reproduce in live operations.

## 4. Choosing a Baseline Before Complex Models

A model only adds value if it outperforms a simple method suited to the problem. Always benchmark against at least one explainable baseline.

### 4.1. Simple Baselines

- **Last value:** predicts the next value equals the most recent observation. Useful when series are stable over short spans.
- **Moving average:** averages a recent window to damp noise.
- **Seasonal naive:** predicts using the value from the same point in the prior cycle, such as yesterday or last week at the same hour.
- **Linear trend:** extrapolates a short-term linear slope, fitting certain resource consumption problems.
- **Quantile-based adaptive threshold:** uses historical quantiles from matching hours or day types to estimate normal bounds.

Baselines must fit the data's cycle. Moving averages lag behind rapid load ramps; seasonal naive fails on holidays or schedule shifts; linear trends overshoot when a sudden jump is just a brief spike.

### 4.2. Model Families Worth Evaluating

| Method Family | Strengths | Risks or Limitations |
|---|---|---|
| EWMA / smoothing | Simple, controlled response to recent shifts | Can lag peaks or miss seasonality |
| Holt-Winters / exponential smoothing | Models level, trend, and seasonality | Needs stable cycles; sensitive to regime shifts |
| ARIMA / SARIMA | Captures autocorrelation and seasonality | Requires stationarity checks, parameter tuning, and handling abrupt jumps |
| Regression with time/load features | Incorporates calendars, traffic, releases, and auxiliary signals | Prone to feature leakage; requires feature maintenance and generalization checks |
| Tree-based models | Captures nonlinear relationships and feature interactions | Long-horizon forecasts can be unstable; limited interpretability and extrapolation |
| Quantile forecasting | Estimates quantiles and prediction intervals | Requires calibration evaluation, especially in distribution tails |
| Deep learning / sequence models | Can exploit multiple series and complex dependencies | Data-hungry, costly to operate, hard to explain; not inherently more accurate |

Never pick a model for novelty or complexity. Choose the approach that meets quality, latency, explainability, and maintenance budgets for your alerting system.

## 5. Evaluating with Time-Ordered Backtesting

### 5.1. Use Rolling-Origin Evaluation

Never split time-series data randomly as in standard classification tasks. Random splits leak future samples into training sets and inflate accuracy.

Use rolling-origin backtesting:

1. Select an initial historical span as training data.
2. Train or update the model using data up to time `T`.
3. Forecast subsequent steps across the chosen horizon.
4. Compare forecasts with actual values once that time elapses.
5. Slide the origin forward and repeat.
6. Aggregate results across multiple periods, including peak hours and transition windows.

For instance, train on 8 weeks, forecast the next 30 minutes, then advance the test origin day by day. Train/test proportions must fit the service's cycle length and rate of change.

    Time ---------------------------------------------------->
    Fold 1: [------ Train ------][Test]
    Fold 2: [--------- Train ---------][Test]
    Fold 3: [-------------- Train --------------][Test]

Each fold uses strictly past data to predict the next segment.

If a model updates daily in production, backtests must simulate that same update schedule. If production only retrains monthly, never evaluate by retraining after every sample and assuming live systems match.

### 5.2. Evaluate Across Operating Regimes

Slice metrics by context so overall averages do not mask failures:

- Off-peak versus peak hours.
- Weekdays, weekends, and holidays.
- Before and after major deployments.
- Individual regions and workload types.
- Rapid load ramps, rapid drops, and steady load.
- Missing-data intervals or infrastructure changes.
- Confirmed incidents versus normal operations.

A model may perform well most of the time yet fail precisely during rapid load ramps. Those are the moments predictive alerts matter most, so inspect them separately.

## 6. Measuring Forecast Quality

No single metric determines whether a model is ready to page.

### 6.1. Point Forecast Errors

Common metrics:

| Metric | Meaning | When Useful |
|---|---|---|
| MAE | Mean absolute error | Easy to interpret in metric units |
| RMSE | Penalizes large errors heavily | When extreme misses are especially dangerous |
| MASE | Error scaled against a naive baseline | Comparing series across different scales |
| sMAPE | Symmetric percentage error | Relative comparisons, though watch values near 0 |
| Pinball loss | Evaluates quantile forecasts | Quantile predictions with asymmetric error costs |

Low MAE does not guarantee good alerts. A model may track average CPU closely while systematically underpredicting rapid ramps. RMSE is sensitive to outliers and can be dominated by a few extreme points. Near zero, MAPE becomes unstable; never use percentage errors mechanically.

Always compare candidates against baselines over identical timestamps, horizons, and valid datasets.

### 6.2. Evaluating Prediction Intervals and Calibration

When models emit prediction intervals such as P10–P90 or P5–P95, verify whether actual coverage matches expectations:

- A well-calibrated P10–P90 interval should cover roughly 80% of actual observations.
- Covering only 50% means the model is overconfident.
- Covering 99% may mean intervals are too wide to support useful alerts.

Assess both coverage and interval width. Very wide intervals achieve high coverage without helping on-call engineers decide. Check calibration across horizons, regions, and load regimes.

For risk alerts, you can threshold exceedance probabilities or upper quantiles—for example, alerting when the probability of free disk space dropping below 10% within 2 hours exceeds a chosen cutoff. Calibrate probability cutoffs to false-positive and false-negative costs rather than picking arbitrarily.

### 6.3. Evaluating Stability

Check predictions across consecutive runs:

- Do forecasts swing wildly between cycles on tiny input changes?
- Does the predicted threshold-crossing time jump back and forth constantly?
- Does the model flip predicted direction erratically?
- During missing data or delayed telemetry, does the model emit bad predictions instead of signaling `Unknown`?
- After retraining, do forecasts shift sharply without observable cause?

Alerts need hysteresis, persistence, or confirmation rules to avoid flapping near thresholds. However, stabilization logic must never delay high-impact alerts.

## 7. Evaluating the Quality of Paging Alerts Themselves

This is the decisive step: convert forecasts into alert events and test them as an operational policy.

### 7.1. Precision, Recall, and False Alerts

First define what constitutes a real event—for example, disk reaching critical usage, queue lag breaching operational limits, or SLIs violating SLOs within a defined window.

- **True positive (TP):** alert fired and the target event occurred within the predicted horizon.
- **False positive (FP):** alert fired, yet the target event did not occur.
- **False negative (FN):** event occurred without a timely prior alert.
- **True negative (TN):** no alert fired and no event occurred.

Precision = `TP / (TP + FP)`: of fired alerts, what fraction were valid?

Recall = `TP / (TP + FN)`: of real events, what fraction were caught?

Define how alerts map to events. Firing 20 alerts during a single outage does not count as 20 true positives. Group alerts into incident episodes by service, event type, and timeframe; then measure episode detection rate and on-call wakeups.

### 7.2. Measuring Lead Time and Detection Delay

A predictive alert is only valuable if it arrives early enough to act.

- **Lead time:** time from alert firing until the target event occurs.
- **Detection delay:** time from event onset until an alert fires (for reactive detectors).
- **Useful lead time:** remaining lead time after subtracting time needed to verify and execute remediation.

If the model warns 10 minutes ahead while capacity scaling takes 25 minutes, that forecast arrives too late for scaling. Extend the horizon, change the remediation action, or pick an earlier signal.

Measure median and percentile lead times, not just means. A handful of alerts with huge lead times can mask a majority arriving too late.

### 7.3. Measuring Operational Burden

Track:

- False pages per service per week.
- Notifications grouped into a single incident.
- Alerts acknowledged with no action taken due to low value.
- Time engineers spend verifying alerts.
- Share of predictive alerts remediated before the event happens.
- Times the model stayed silent during severe incidents.
- Alerts suppressed by grouping/inhibition and any incidents accidentally masked.

High precision that catches only a small slice of dangerous incidents may be unacceptable. High recall that pages dozens of times a day is equally unsustainable. Balance against service risk and on-call capacity.

## 8. Selecting Models Based on Mistake Costs

False positives and false negatives do not carry equal costs.

| Mistake Type | Potential Consequence | Risk Mitigation |
|---|---|---|
| False positive | Unnecessary wakeups, lost focus, eroded trust in alerts | Raise probability cutoffs, add confirmation, lower frequency, or route to tickets |
| False negative | Missed preparation window, user-facing outage | Lower cutoffs for critical services, add independent signals, keep direct threshold alerts |
| Forecast too late | On-call lacks time to act | Match horizon to remediation time |
| Intervals too wide | Cannot assess true risk | Improve calibration, segment models, or use baselines |
| Model becomes stale | Bad forecasts after load, architecture, or behavior shifts | Monitor drift, maintain fallbacks, and re-evaluate periodically |

Expected cost can be expressed conceptually as:

    Expected cost = C_FP × FP + C_FN × FN + C_Late × Late detections + C_Page × Paging burden

Cost weights must be agreed upon with service owners and on-call teams. Payment, authentication, or critical data services may tolerate extra alerts to avoid missed incidents. Lower-impact metrics can start with tickets instead of pages.

Never select a model solely for minimum MAE if its paging policy causes more false pages or warns later than a simpler baseline.

## 9. Example: Forecasting Disk Exhaustion

A log-storage service uses a 500 GB volume. Operations wants alerts before free space drops below 10%, leaving time to expand the volume or purge logs per retention policy.

### 9.1. Comparing Methods

- Static threshold: alert below 15% free space. Simple, though potentially too early when write rates are low or too late during rapid surges.
- Linear trend: extrapolates recent consumption slope to estimate time to 10%. Useful when growth is fairly steady over short spans.
- Seasonal baseline: compares usage against the same hour/day historically if logs follow strong cycles.
- Quantile model: predicts free-space intervals to reflect uncertainty, especially when write rates fluctuate.

### 9.2. Backtesting and Acceptance Criteria

Use multi-week data including heavy batch days and abnormal log spikes. Run rolling-origin tests at 1-, 3-, and 6-hour horizons. At each horizon, measure:

- Remaining-space prediction error.
- Hit rate for predicting 10% crossings.
- Episode-level precision/recall when volumes actually hit the limit.
- Remaining lead time before hitting the threshold.
- False pages per volume per week.
- Performance specifically during batch windows and after deployments.

Suppose linear trend catches 9 of 10 threshold crossings with 18 false alerts per week, while the quantile model catches 8 of 10 with 3 false alerts per week and 40 minutes longer median lead time. If operations needs early warnings and cannot absorb heavy false paging, the quantile model may win despite slightly lower recall. Numbers here are illustrative; base decisions on real data.

### 9.3. Prometheus Example with Linear Forecasting

Prometheus provides `predict_linear` for gauges, running linear regression over a historical window to project values ahead. This example detects free space projected to fall below 10% in 4 hours:

    predict_linear(node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"}[6h], 4 * 3600)
      < 0.10 * node_filesystem_size_bytes{fstype!~"tmpfs|overlay"}

This is only an early signal. In production, scope filesystems properly, exclude irrelevant mounts, handle missing metrics, add persistence durations, and pair with direct alerts when free space is already low. Linear regression misfires when write rates shift abruptly, scheduled log rotation runs, or volumes expand. Never page from one raw forecast point without checking reliability and persistence.

## 10. Shadow Mode, Canaries, and Controlled Rollout

Before allowing a model to page, run it in shadow mode:

1. Generate forecasts and candidate alerts without sending pages.
2. Log predicted values, uncertainty intervals, timestamps, input freshness, and model version.
3. Reconcile against actual outcomes once evaluation windows close.
4. Have operations inspect false positives, false negatives, and insufficient lead-time cases.
5. Compare against active threshold alerts and existing baselines.

After shadow mode, run a canary on one low-risk service or alert group. Define false-page caps, rollback triggers, and an owner. Expand gradually once results stay stable across multiple operating cycles.

Keep direct threshold alerts active as a safety net initially. Forecasts can deliver early tickets or warnings before earning paging privileges. Promote to paging only with evidence that the policy works well and on-call engineers understand what forecasts mean.

## 11. Monitoring Drift and Model Kill-Switches

Model quality degrades as traffic, architecture, app versions, batch schedules, or user habits evolve. Monitor:

- Input distributions and missing/stale rates.
- Forecast error by horizon and service/region.
- Prediction interval coverage.
- Episode-level precision, recall, and false pages.
- Lead time and late-forecast rate.
- Fallback, timeout, and scoring-error rates.
- Shifts in deployment frequency, capacity, and traffic patterns.

Define pause or fallback triggers when:

- Inputs fail freshness checks or required features go missing.
- Errors or false pages breach thresholds across multiple evaluation windows.
- Prediction interval coverage drifts from target.
- Scoring fails to complete within SLA.
- Architecture changes render training data unrepresentative.
- A forecast that caused a page cannot be explained or reproduced.

When models become unreliable, emit `model unavailable` or `forecast quality degraded` signals to the forecasting system's owners. Direct safety-threshold alerts continue operating unaffected.

## 12. Pre-Paging Model Approval Checklist

Before authorizing a model to send pages, confirm:

- [ ] Forecast target, units, scope, and horizon are clearly defined.
- [ ] Data spans enough history covering seasonality, peak hours, and operating modes.
- [ ] Missing data, stale data, and outliers are classified properly.
- [ ] Zero future data leakage in training and backtesting.
- [ ] A simple baseline benchmark exists for comparison.
- [ ] Backtests use rolling-origin evaluation mirroring production update schedules.
- [ ] Error, calibration, and stability are measured at each horizon.
- [ ] Precision, recall, false pages, and lead time are measured per event episode without double-counting alerts.
- [ ] False-positive/false-negative costs are agreed upon with service owners and on-call teams.
- [ ] Shadow mode ran long enough to cover key operating cycles.
- [ ] Alerts include confirmation thresholds, owner, runbook, dashboard, and concrete actions.
- [ ] Baseline/threshold fallbacks, drift tracking, and model kill-switches exist.
- [ ] Model underwent canary testing with a designated operational owner.

## 13. Common Pitfalls

**Choosing complex models assuming higher accuracy.** Complex models demand more data, resist explanation, and cost more to maintain. Benchmark against baselines first.

**Looking only at MAE or RMSE.** Low value error does not guarantee timely event detection. Measure precision, recall, false pages, and lead time of the resulting alert policy.

**Random train/test splits.** Future samples leak into training. Use chronological rolling-origin splits.

**Evaluating only on normal days.** Models often break during peak events, batches, or deployments. Slice results by operating regime.

**Ignoring uncertainty.** Single point forecasts create false certainty. Evaluate prediction intervals, coverage, and calibration.

**Paging immediately when probability crosses a cutoff.** Single forecasts fluctuate. Combine confidence, persistence, SLO impact, and remediation time; keep direct alerts active.

**Having no fallback.** When scoring fails or data turns stale, never go silent. Revert to baselines or safe static limits and alert the model owner.

**Skipping post-deployment monitoring.** Models strong in backtests still drift. Continuously track forecast quality and paging burden.

## 14. Principles to Remember

Evaluate forecasting models on two layers: whether predictions match reality reliably, and whether the resulting alert policy helps on-call teams act in time. Use chronological data, rolling-origin backtests, baseline benchmarks, error metrics, calibration, precision/recall, false pages, and lead time. Explicitly test high-load, deployment, incident, and missing-data scenarios.

Run shadow mode first, canary within tight bounds, keep direct thresholds as safety nets, and authorize paging only when operational evidence supports it. Whenever data turns unreliable or models drift, detect that state automatically and fall back safely.
