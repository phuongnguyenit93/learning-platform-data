# Choosing the Right Historical Baseline

Fixed thresholds work well for limits with stable meaning, such as an error ratio breaching an SLO or a filesystem having only a few GiB left. However, many operational signals vary by hour, day of week, seasonality, and user behavior. A retail service's request rate may surge in the evening; a reporting system's job count may spike early in the day; an API's latency may differ between peak hours and nighttime. Using a single threshold for all times can cause constant false alarms during normal peak hours or miss an abnormal degradation during off-peak hours.

Adaptive thresholds compare the current signal against a baseline built from comparable historical periods. The quality of an adaptive threshold depends first and foremost on choosing the right history: the same day type, same time window, same region, same workload, and same operating mode. Pulling incomparable data will cause false alerts or legitimize a prolonged degradation.

After this lesson, you will be able to:

- Distinguish fixed SLO thresholds from baseline-driven anomaly thresholds.
- Select historical data by hourly, day-of-week, seasonal, and business-calendar cycles.
- Determine which data should be included in or excluded from a baseline.
- Choose metrics and label scopes appropriate for fair comparisons.
- Use medians, percentiles, dispersion, and safety margins to construct thresholds.
- Write PromQL comparing the current signal with corresponding past time windows.
- Handle cold starts, missing data, load changes, and baseline drift.
- Backtest thresholds on historical data and evaluate false positives/false negatives.

## 1. What Question Does a Baseline Answer?

A baseline describes the typical behavior of a metric within a specific context. It is not a single "normal" number valid for all times.

Example checkout request rate:

| Time | Typical Request Rate | Current Request Rate |
|---|---:|---:|
| 03:00 weekday | 40 req/s | 18 req/s |
| 12:00 weekday | 220 req/s | 190 req/s |
| 20:00 weekday | 650 req/s | 620 req/s |
| 20:00 promo day | 1,800 req/s | 1,250 req/s |

If you use a fixed 100 req/s threshold to detect low traffic, the system will false-alarm at 03:00 even though 18 req/s may be normal. If you use a 500 req/s threshold, the system may miss a severe drop during off-peak hours. Time-aware baselines compare the current signal against equivalent conditions.

### A Baseline Does Not Replace an SLO

An SLO defines the minimum or target service level users must receive. A baseline describes historical behavior. The two concepts answer different questions:

- **SLO/fixed threshold:** Is the service violating its committed quality limit?
- **Adaptive baseline:** Is current behavior unusual compared to relevant history?

For example, p95 latency might double compared to baseline while still remaining within SLO; that is an anomaly worth investigating, though not necessarily worth paging. Conversely, latency might stay steady at 900 ms—matching baseline—yet still violate a 500 ms SLO. Never let a baseline learn a state that already fails the SLO.

Good designs use baselines to detect abnormal changes while keeping SLOs, error budgets, and safety limits as fixed guardrails.

## 2. Selecting Comparable History

Before computing averages or percentiles, identify which time factors the metric depends on.

### Intraday Cycles

Many workloads follow an hourly rhythm:

- Traffic rises during business hours or shopping hours.
- Batch jobs run overnight.
- Backups and compaction run on schedule.
- Reporting tasks cluster at the start or end of the day.

For these cycles, comparing against the same time window on similar days is usually far more useful than comparing against a full-day average.

### Weekly Cycles

Monday can look very different from Sunday; weekdays differ from weekends. If a workload has a weekly rhythm, the baseline should compare the same day of week and time window.

For example:

| Current Time | History to Compare |
|---|---|
| Tuesday, 10:00 | Recent Tuesdays, same 09:55–10:05 window. |
| Saturday, 20:00 | Saturdays, without mixing in Monday evenings. |
| Start of month | Start-of-month days with the same billing or payroll cycle. |
| Public holiday | Similar holidays or a separate approved calendar. |

### Seasonality and Business Events

Some services have cycles longer than one week:

- Paydays or recurring billing dates.
- Sales seasons, festivals, or marketing campaigns.
- Closing dates, end of quarter, or end of year.
- Subscription renewal cycles.
- Monthly data ingestion or reporting schedules.

Do not compare a promotional day to a normal weekday if the goal is to detect traffic anomalies. You may need separate baselines per event type or use event calendars as input features.

### Regions and Timezones

Regional traffic often follows local time. 20:00 in region A is not equivalent to 20:00 UTC if users primarily operate in local hours. Identify the workload's timezone and apply the same rule when building baselines.

In multi-region systems, do not merge all regions if their traffic patterns differ. One region may have different workdays, holidays, or seasonal peaks than another.

## 3. Choosing Observation Windows and Cycle Counts

An observation window is the span of data used to compute a baseline or trend. There is no single right length for every metric.

| Signal Characteristic | Starting History to Try | Notes |
|---|---|---|
| Hourly varying traffic | 2–4 weeks, same time slot | Separate weekdays and weekends if they differ. |
| Daily batch jobs | 2–4 weeks or several job runs | Compare the same phase of the job. |
| Weekly workloads | 4–8 weeks | Check for drift and product changes. |
| Monthly billing or payroll | Multiple equivalent monthly cycles | Requires long history and business calendar. |
| New infrastructure or low traffic | Short controlled baseline with fixed thresholds | Do not force a model when data is scarce. |
| Low-seasonality metrics | Longer windows can be more stable | Exclude incident periods and regime shifts. |

These ranges are starting points only. Choose the length based on how many cycles you need to observe, workload stability, and how fast the system changes.

### Too Little History

With only one or two historical samples, the baseline is easily skewed by a single unusual day. There is not enough data to reliably estimate variation.

### Too Much History

Pulling many months of data for a rapidly growing service or one that recently changed architecture makes the baseline unrepresentative of the present. Stale data slows adaptation and pulls thresholds toward a regime that no longer exists.

### Select by Cycles, Not Just Days

A good baseline must contain enough repetitions of the important cycle. If a workload has a weekly cycle, 3 days of data cannot represent the whole week. If a batch job runs monthly, 4 weeks still does not cover two equivalent cycles.

## 4. Choosing Metrics Aligned with Alerting Goals

A baseline is only useful when the metric reflects the actual behavior you want to detect.

| Goal | Candidate Metrics | Questions to Check |
|---|---|---|
| Unusually low traffic | Request rate, transaction count | Is traffic high enough for meaningful comparison? |
| Traffic spike | Request rate, queue ingress | Is the rise from a valid campaign or retry storms? |
| Abnormal latency | p95/p99 from histograms | Do histograms have appropriate buckets and enough samples? |
| Rising errors | Error ratio or SLI success ratio | Is the denominator large enough? |
| Queue backlog | Queue depth, oldest message age | Has consumer throughput changed? |
| Saturation | CPU, memory, pool utilization | Does the signal correlate with user impact? |
| Delayed jobs | Job completion time, lag, schedule delay | Are you comparing the same job type and stage? |

Do not build a baseline on a metric just because it is easy to collect. High CPU does not always impact users; low request rate may be normal when demand is absent; rising queue depth may be expected during a batch window.

### Use Ratios Instead of Raw Counts When Appropriate

Absolute error counts rise with traffic. If request rate increases tenfold, error counts can increase even when service quality is unchanged. Error ratio or success ratio is usually easier to compare:

\[
\text{Error ratio} =
\frac{\text{Failed requests}}{\text{Total requests}}
\]

However, ratios at very low traffic can swing wildly. Require a minimum volume or confidence interval before paging.

### Normalize by Load

Some metrics should be divided by an appropriate workload measure:

- CPU seconds per request.
- Retry count per operation.
- Queue processing time per message.
- Storage growth per transaction or per tenant tier.

Normalization separates normal load increases from degraded efficiency. Choose a meaningful denominator and avoid dividing by values near 0.

## 5. Filtering and Cleaning History Before Computing Baselines

A baseline should not learn from everything that ever happened. Determine which periods represent normal behavior.

### What to Exclude or Flag Separately

- Confirmed incidents.
- Telemetry outages or incomplete scrapes.
- Maintenance windows that alter traffic or resources.
- Load tests, chaos tests, and synthetic floods.
- Deployments or migrations creating temporary abnormal states.
- Special business events without their own baseline yet.
- Stabilization periods following major changes.

### Do Not Exclude Values Simply Because They Are High

If peak traffic is consistently high at the same time every day due to legitimate usage, it is part of the baseline. Stripping out every peak artificially lowers the baseline and causes recurring alerts during peak hours.

Distinguish between:

- **Seasonal peak:** recurring increase with a legitimate business driver.
- **Incident spike:** abnormal increase usually accompanied by SLI or dependency degradation.
- **Expected event:** scheduled campaign or batch that may need its own baseline.
- **Unknown anomaly:** root cause not yet determined; do not automatically feed into the baseline.

### Use Event Metadata

Correlate history with deployments, config changes, maintenance, and business calendars. When an anomaly is detected, retain event context so operators can see which event may have shifted the baseline.

Do not store secrets or personal data in baseline metadata. Use IDs and event types with proper access controls.

## 6. Choosing Representative Statistics: Mean, Median, and Percentile

Once you have selected the right history, choose how to summarize it.

### Mean

The mean works well when the distribution is relatively stable with few outliers. It is easy to understand but sensitive to large spikes.

### Median

The median is much less affected by a few extreme values. For metrics with brief spikes or skewed distributions, the median is usually a more robust central baseline.

### Percentile

Percentiles describe quantiles of the historical distribution:

- p50 represents the median.
- p90/p95 describe typical high regions.
- p99 can be useful for tail latency but requires sufficient samples.

Do not use p99 from small sample counts as a stable baseline. Higher percentiles require more data and consideration of confidence intervals.

### Dispersion

A baseline needs both center and variability. A 20% deviation may be abnormal for a steady metric yet completely normal for a volatile one.

Options include:

- Standard deviation when the distribution is suitable and outliers are controlled.
- Median absolute deviation (MAD) when outlier robustness is required.
- Interquartile range (IQR) to describe the spread between p25 and p75.
- Percentile bands derived from comparable history.

An illustrative threshold:

\[
\text{Upper threshold} =
\text{Baseline median} + k \times \text{MAD}
\]

Where `k` is chosen via backtesting and based on the cost of false positives versus false negatives. Never assume one multiplier works for every metric.

For metrics needing detection of both abnormal increases and decreases:

\[
\text{Lower threshold} =
\text{Baseline median} - k \times \text{MAD}
\]

The lower bound must not go negative if the metric cannot be negative. Apply a floor or a model suited to the value domain.

## 7. Using Same-Time History to Build a Baseline

For metrics with a weekly cycle, a straightforward approach compares the current window with the same time window in prior weeks. For example, PromQL can fetch the current rate and rates from the same time one, two, three, and four weeks ago.

~~~promql
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

This is the current signal. The baseline can be computed from the corresponding windows:

~~~promql
(
  sum by (service, region) (
    rate(http_requests_total[5m] offset 1w)
  )
  +
  sum by (service, region) (
    rate(http_requests_total[5m] offset 2w)
  )
  +
  sum by (service, region) (
    rate(http_requests_total[5m] offset 3w)
  )
  +
  sum by (service, region) (
    rate(http_requests_total[5m] offset 4w)
  )
) / 4
~~~

This expression averages four 5-minute windows at the same time across the previous four weeks. It is only a simple baseline example:

- Series must share the same labels after aggregation.
- If one offset is missing a series, the arithmetic may drop the result for that series.
- Incident periods, maintenance, or non-comparable events must be excluded.
- The mean can be skewed by outliers.
- You must verify timezone alignment and the workload's weekly schedule.

If you need medians, MAD, or exclusion of abnormal weeks, compute the baseline in recording rules or a dedicated analytics pipeline; do not assume a simple average is robust enough.

### Comparing Current Traffic Ratio Against Baseline

Assuming current rate and baseline rate share the same labels:

~~~promql
(
  sum by (service, region) (
    rate(http_requests_total[5m])
  )
)
<
(
  0.5 *
  (
    (
      sum by (service, region) (
        rate(http_requests_total[5m] offset 1w)
      )
      +
      sum by (service, region) (
        rate(http_requests_total[5m] offset 2w)
      )
      +
      sum by (service, region) (
        rate(http_requests_total[5m] offset 3w)
      )
      +
      sum by (service, region) (
        rate(http_requests_total[5m] offset 4w)
      )
    ) / 4
  )
)
~~~

This illustrative expression detects traffic below half of the baseline. In production, add minimum baseline conditions, minimum request volume, SLI checks, and a sustained duration. If counter metrics experience resets or scrape gaps, `rate()` needs enough samples and scrape health verification.

### Avoiding Vector Matching Mismatches

Both sides of the comparison must share matching identifying labels. If the current query aggregates by `service` and `region` while the baseline retains `instance` or `pod`, Prometheus may fail to match series as intended. Normalize aggregation before comparing and verify results in the expression browser.

## 8. Choosing Baselines for Latency and Error Ratio

### Latency

Latency usually has a skewed distribution where the tail matters. You can use `histogram_quantile` to compute p95 and compare it against history at the same time:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

When building a baseline, preserve the same bucket layout, traffic scope, and request definition. If a deploy changes instrumentation or histogram buckets, the historical series may no longer be directly comparable.

### Error Ratio

Example current error ratio:

~~~promql
sum by (service, region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

Error ratio baselines must be calculated over equivalent windows. Do not average raw error counts separately and divide by an unrelated denominator scope. Preferably, aggregate failed requests and total requests over the exact same time, service, and region before dividing.

### Minimum Sample Size

If there are only 2 requests in 5 minutes and 1 fails, the error ratio is 50%, which may not be enough evidence to page. Use minimum request volume, confidence intervals, or combine with burn rate/SLO checks. For low-traffic services, synthetic probes or longer windows may be needed.

## 9. Choosing Baseline Scope and Avoiding High Cardinality

Too broad a baseline hides differences; too granular a baseline creates too many groups with insufficient history.

### Usually Useful Scopes

- Service.
- Region or cluster.
- Operationally meaningful endpoint/operation.
- Workload class or tenant tier when behavior differs clearly.
- Request type or protocol.

### Scopes Usually Unsuitable Directly

- Request ID.
- User ID or customer ID.
- Trace ID.
- URL paths containing dynamic values.
- Short-lived Pod UIDs or container IDs, unless specifically inspecting an instance.

Pick labels with bounded cardinality that lead to clear actions. If endpoints have dynamic paths, normalize them into route templates before computing baselines.

### When Are Separate Baselines Needed?

Create separate baselines when there is evidence workloads differ in cycles or distributions:

- Regions with different timezones and traffic patterns.
- Read endpoints versus write endpoints.
- Tenant tiers with different quotas and load levels.
- Batch jobs versus interactive requests.
- Normal weekdays versus defined campaign days.

Do not split baselines just because one group shows minor random differences. Each group needs enough samples.

## 10. Cold Start: When History Is Insufficient

A new service, new region, or new endpoint may not yet have enough data to build a reliable baseline.

During the cold start phase:

- Use fixed thresholds derived from SLOs and capacity limits.
- Rely on synthetic tests or dependency health.
- Collect data without automatically adjusting thresholds.
- Mark baseline status as `insufficient_data`.
- Enable adaptive alerts only after covering enough equivalent cycles.
- Manually review early periods to avoid learning incidents by mistake.

Do not generate a baseline from the first few hours and treat it as normal. If the system launches in a degraded state, the model can learn the wrong baseline from the start.

### Transitioning from Static to Adaptive

A safe workflow:

1. Start with static thresholds and SLO guardrails.
2. Collect history across enough cycles.
3. Compute the baseline in shadow mode without paging.
4. Compare projected alerts against known incidents and normal operations.
5. Tune windows, segmentation, and sensitivity.
6. Enable warnings first and monitor false positives.
7. Promote to paging only after proving useful signal quality and clear actions.

## 11. Excluding Incidents and Avoiding Baseline Contamination

If a prolonged incident gets absorbed into the baseline, the adaptive threshold may gradually treat the broken state as normal. This is baseline contamination.

### Example

An API normally has a p95 of 200 ms. A dependency failure pushes p95 to 1,200 ms for three days. If the model updates continuously and includes those days in the baseline, the threshold rises accordingly. Even when the dependency recovers—or degrades again later—the baseline stays elevated and subsequent degradations may go undetected.

### Controlling Contamination

- Tag incident windows in historical data.
- Exclude or downweight data during confirmed incidents.
- Avoid automatic learning during periods when critical alerts are firing.
- Version baselines and record update timestamps.
- Review major changes before applying new thresholds.
- Bound the maximum drift rate of the baseline.
- Keep static guardrails to prevent the model from drifting past safety limits.

Do not exclude every timestamp that had any alert. An unrelated warning may not invalidate the metric under consideration. Exclusion rules should be scoped by metric, service, and incident impact.

## 12. Drift and Baseline Updates

Workloads evolve with growth, releases, product changes, architecture shifts, and user behavior. Old baselines gradually lose representativeness.

### Signs of Baseline Drift

- Sustained rise in anomaly rate even while SLIs remain healthy.
- Baseline consistently below actual traffic for multiple weeks.
- A product change shifts user usage cycles.
- New regions or endpoints exhibit different behavior.
- Forecast residuals consistently skewed in one direction.
- False positive rate spikes after a release.

### Update Policies

Choose an update strategy matching the pace of change:

- Rolling windows for stable workloads growing gradually.
- Scheduled updates for workloads with clear periodic cycles.
- Updates after confirmed changes when the operating regime shifts.
- Baseline versioning to roll back if a new version degrades quality.
- Per-update rate limits on how much a threshold can shift.

Do not let a baseline update fast enough to chase an incident. A threshold may update daily, provided checks confirm that day's data is clean and representative.

## 13. Using Adaptive Thresholds with Guardrails

An adaptive alert should enforce multiple conditions:

1. Current metric deviates sufficiently from the baseline.
2. The deviation persists long enough or repeats per policy.
3. Sufficient samples or traffic exist.
4. Input telemetry is healthy.
5. Not inside an approved maintenance/experiment window.
6. SLIs or dependencies show corresponding impact.
7. Fixed SLO/safety thresholds remain independently enforced.

Conceptual logic example:

~~~text
Anomaly candidate:
  current_error_ratio > baseline_error_ratio + allowed_deviation

Guardrails:
  request_count >= minimum_sample_count
  telemetry_freshness is healthy
  not in approved maintenance window

Escalation:
  warning if anomaly persists
  page only if user-impact SLI or SLO burn is also breached
~~~

This is conceptual logic. Exact implementation depends on the baseline engine, recording rules, and alerting system.

### Hysteresis and `for` Duration

If a threshold hovers near the current value, alerts can flap on and off. Use hysteresis or a clear threshold distinct from the firing threshold:

- Fire when the metric crosses the upper threshold.
- Resolve when the metric drops below the clear threshold for a stable duration.

In Prometheus alert rules, `for` duration requires the condition to persist before firing. Hysteresis may require recording rules or additional logic depending on the metric.

Do not make `for` duration too long when time-to-fail or SLO burn indicates rapid response is needed.

## 14. Backtesting Baselines Before Enabling Alerts

Backtesting runs baseline logic over historical data to see when alerts would have fired.

A workflow:

1. Choose metric, service, region, and detection goal.
2. Identify comparable history and periods to exclude.
3. Compute the baseline at each timestamp using only data prior to that timestamp.
4. Apply thresholds and guardrails just as in production.
5. Compare outputs against known incidents and normal periods.
6. Measure false positives, false negatives, and detection delay.
7. Test different windows, k-factors, and segmentations.
8. Select the configuration whose trade-off matches the severity level.
9. Run in shadow mode before sending notifications.

### Avoiding Data Leakage

When backtesting at time T, never use data after T to construct the baseline for T. Including future data yields artificially good results because the model already knows what happens next.

For weekly baselines, use only weeks preceding the evaluation timestamp. Keep the exact same exclusion schedules and update workflows as live execution.

### Evaluation Metrics

| Metric | Meaning |
|---|---|
| False positive rate | Rate of alerts when no actionable anomaly exists. |
| False negative rate | Rate of missed known anomalies or incidents. |
| Detection delay | Time from anomaly onset until alert fires. |
| Alert volume | Number of alerts generated over a time period. |
| Precision | Proportion of fired alerts corresponding to real issues. |
| Recall | Proportion of incidents that should be detected that triggered alerts. |
| Baseline stability | Magnitude of baseline shift when no regime change occurred. |

For urgent pages, false negatives may be costlier than false positives; for informational alerts, too many false positives train operators to ignore signals. Set targets according to severity and expected action.

## 15. PromQL and Recording Rule Examples

### Recording Current Request Rate

~~~yaml
groups:
  - name: adaptive-baseline
    interval: 1m
    rules:
      - record: service_region:http_requests:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m])
          )
~~~

### Recording Same-Time Baselines from Prior Weeks

One illustrative approach creates recording rules for each offset:

~~~yaml
      - record: service_region:http_requests:baseline_w1
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m] offset 1w)
          )
      - record: service_region:http_requests:baseline_w2
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m] offset 2w)
          )
      - record: service_region:http_requests:baseline_w3
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m] offset 3w)
          )
      - record: service_region:http_requests:baseline_w4
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m] offset 4w)
          )
~~~

Then compute the mean baseline from those windows:

~~~promql
(
  service_region:http_requests:baseline_w1
  +
  service_region:http_requests:baseline_w2
  +
  service_region:http_requests:baseline_w3
  +
  service_region:http_requests:baseline_w4
) / 4
~~~

This calculation requires matching labels and series existence at all four offsets. If data is missing, the result may disappear; detect `baseline unavailable` explicitly rather than substituting 0. If medians or outlier removal are needed, use a dedicated baseline pipeline or validated recording rules.

### Detecting Unusually Low Traffic

~~~promql
service_region:http_requests:rate5m
<
0.5 * (
  service_region:http_requests:baseline_w1
  +
  service_region:http_requests:baseline_w2
  +
  service_region:http_requests:baseline_w3
  +
  service_region:http_requests:baseline_w4
) / 4
~~~

This example detects current traffic below 50% of the baseline. Before using it as an alert, add minimum baseline traffic, minimum request volume, `for` duration, scrape health, and SLI conditions.

### Detecting Missing Baselines

If the system exposes a managed `baseline_available` metric, alert when the baseline is unavailable. Never let an empty vector from a query be interpreted as "no anomaly."

~~~promql
baseline_available{service="checkout", region="region-a"} == 0
~~~

This metric is an illustrative status indicator from a baseline pipeline, not a built-in Prometheus metric. Names and labels must be defined by your organization's system.

## 16. Common Mistakes When Selecting History

- Comparing peak hours against a full-day average.
- Mixing weekdays, weekends, and public holidays.
- Mixing regions with different timezones or traffic patterns.
- Using too few cycles to estimate percentiles or dispersion.
- Using too much stale history after a system changes operating regimes.
- Feeding prolonged incidents into the baseline and learning the broken state.
- Stripping all legitimate peaks, creating an artificially low baseline.
- Using raw count metrics without normalizing by traffic.
- Failing to check sample size during low traffic.
- Using p99 when sample counts are insufficient.
- Comparing series with mismatched labels or aggregations.
- Leaking future data into backtests.
- Letting baselines update too rapidly and chase incidents.
- Replacing SLO guardrails with adaptive thresholds.
- Lacking a static fallback when the baseline is unavailable.

## 17. End-to-End Workflow for Selecting a Baseline

1. **Define the goal:** detect low traffic, traffic spikes, latency, errors, or abnormal saturation?
2. **Choose the metric:** prioritize signals tied to operational actions or user impact.
3. **Identify cycles:** hour, day of week, month, seasonality, batch schedule, or timezone.
4. **Choose segmentation:** service, region, endpoint, or workload class with controlled cardinality.
5. **Select history:** enough comparable cycles, without becoming overly stale.
6. **Clean data:** tag incidents, telemetry gaps, maintenance, and test windows separately.
7. **Pick statistics:** mean, median, percentile, and dispersion suited to the distribution.
8. **Set guardrails:** SLOs, minimum volume, fixed thresholds, and telemetry freshness.
9. **Backtest:** measure false positives, false negatives, and detection delay.
10. **Shadow mode:** run the baseline without paging and compare against live operations.
11. **Roll out by severity:** start with warnings or tickets before promoting to pages.
12. **Review drift:** track baseline quality and versions periodically.

## 18. Checklist Before Enabling Adaptive Alerts

- [ ] Anomaly goal and required operational action are clear.
- [ ] Metric accurately reflects behavior or user impact.
- [ ] Baseline separates hourly, daily, weekly, or seasonal cycles properly.
- [ ] Timezone and business calendar are explicitly defined.
- [ ] Number of historical cycles is sufficient for estimation.
- [ ] Incidents, maintenance, tests, and telemetry gaps are tagged.
- [ ] Legitimate peaks are not mistakenly excluded.
- [ ] Segmentation maintains reasonable cardinality and sufficient samples.
- [ ] Central and dispersion statistics match the distribution.
- [ ] Minimum sample size and telemetry freshness checks exist.
- [ ] SLO/fixed safety thresholds remain enforced independently.
- [ ] Static fallback exists when the baseline is missing or unreliable.
- [ ] Backtesting avoids future data leakage.
- [ ] Ran in shadow mode and reviewed false positives/false negatives.
- [ ] Baseline has a version, owner, and update schedule.
- [ ] Drift bounds and baseline rollback procedures exist.

## Conclusion

A good baseline starts with comparable history, not a statistical formula. Identify time cycles, timezones, regions, and workloads; pick enough cycles without holding onto stale data; exclude or tag incidents and telemetry gaps; and choose appropriate mean, median, percentile, and dispersion measures. Keep SLOs and fixed safety thresholds as guardrails, validate with backtesting and shadow mode before paging, and monitor baseline drift so the model never learns the very incidents it is meant to detect.
