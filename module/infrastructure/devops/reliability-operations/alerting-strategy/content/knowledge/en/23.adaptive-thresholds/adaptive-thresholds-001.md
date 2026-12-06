# Identifying Seasonal and Time-of-Day Signals

A service rarely receives the same level of traffic throughout the entire day. A retail API may surge during lunch breaks and evenings; a reporting system may run batch jobs at night; an internal platform may be quiet on weekends but busy at the start of the week. If you use a single fixed threshold for all times, the system may alert too often during normal scheduled load increases or miss an incident when a signal is expected to be high during a given time window.

This lesson belongs to the **Adaptive Thresholds** chapter of the `DEVOPS_ALERTING_STRATEGY` module—designing actionable operational alerts based on service health signals, SLOs, and user impact. The focus is on identifying seasonality and hourly variation patterns, building baselines that compare equivalent times, distinguishing expected changes from anomalies, and deploying adaptive thresholds with guardrails.

After this lesson, you will be able to:

- Distinguish seasonality, long-term trends, random variation, and event-driven changes.
- Identify cycles by hour of day, day of week, month, and business season.
- Normalize timestamps by timezone, business calendar, and daylight saving time.
- Build time-slot baselines using sufficiently representative historical data.
- Use medians, percentiles, MAD, and relative thresholds to detect deviations.
- Combine baselines with SLOs, minimum sample counts, and absolute thresholds to avoid false positives.
- Test, monitor, and update models without letting adaptive thresholds mask incidents.

## 1. Identifying Time-Series Components

A time-series metric often contains multiple overlapping components. Before setting a threshold, determine why the signal is changing.

| Component | Meaning | Operational Example |
|---|---|---|
| Level | Typical value around which the signal fluctuates | Average CPU of a worker pool |
| Trend | Gradual increase or decrease over time | Traffic growing with new customers |
| Seasonality | Pattern repeating on a fixed calendar cycle | High traffic at 20:00 every day |
| Cycle | Longer fluctuations without a fixed calendar period | Load rising with a campaign or business cycle |
| Noise | Short-term fluctuations without stable meaning | A few unusually slow requests |
| Change point | Signal shifts level or distribution after an event | After a deploy, latency permanently increases |
| Anomaly | Observation deviating significantly from expected behavior | Error ratio spikes suddenly during off-peak hours |

Seasonality can appear at multiple levels:

- **Hour of day:** traffic rises when users start working or in the evening.
- **Day of week:** Mondays differ from weekends; business days differ from holidays.
- **Weekly:** regular release, reconciliation, or reporting cycles.
- **Monthly/quarterly:** closing dates, start of month, end of quarter, or billing cycles.
- **Business season:** holidays, shopping seasons, enrollment periods, or major campaigns.

Not every signal is seasonal. A batch service with a clear schedule may have strong periodicity; a low-traffic internal API may lack enough data to draw conclusions. Do not force a seasonal model onto a metric just because a chart shows a few recurring peaks.

## 2. Distinguishing Normal Seasonality from Anomalies

A traffic spike is not automatically an incident. What matters is whether the signal matches the historical pattern under the same conditions, and whether health indicators degrade.

For example:

- Traffic doubles at 20:00 every day while error ratio and latency remain within SLO: likely normal seasonality.
- Traffic rises at the expected time window, but error ratio, p99 latency, and queue lag increase together: the service may lack capacity for the expected load.
- Traffic is much lower than baseline during peak hours: there may be a routing, login, or upstream issue stopping requests.
- CPU rises during a scheduled batch window while the queue finishes on time: may be acceptable; CPU rising alongside a backlog and missed deadlines requires investigation.

Evaluating multiple signals avoids two opposite mistakes: alerting on every scheduled fluctuation and ignoring an incident because "this hour is usually busy." Seasonality describes expected behavior; SLOs and user impact determine what is acceptable.

A useful check is to ask:

1. Does the current signal resemble previous weeks on the same day of week and hour?
2. Is the traffic volume or sample count large enough to draw conclusions?
3. Are error ratio, latency, saturation, queue lag, and data freshness degrading together?
4. Does a deploy, campaign, holiday, or batch job explain the change?
5. Does the current level violate an SLO or business deadline even if it is "seasonally normal"?

## 3. Collecting and Normalizing Time Data

A baseline is only trustworthy when timestamps and calendars are handled consistently. Store raw timestamps in UTC, then convert to the service or business calendar's IANA timezone when creating time-slots. For example, `Asia/Ho_Chi_Minh` or `America/New_York`.

Do not use fixed offsets like `UTC+7` or `UTC-5` instead of a timezone if the system has users in regions that observe daylight saving time. When clocks spring forward or fall back, a day can have 23 or 25 hours; the same local hour may be skipped or occur twice. If not handled properly, hourly baselines can compare mismatched time intervals.

A normalization pipeline should:

- Store UTC timestamps alongside the timezone or calendar used for analysis.
- Derive `local_date`, `local_hour`, `day_of_week`, `is_business_day`, and `is_holiday` attributes in the workload's timezone.
- Define clear bucket boundaries, such as 5 minutes, 1 hour, or 1 day.
- Flag periods of missing data, scrape failures, deploys, maintenance, and backfills.
- Distinguish repeated local hours when DST ends using an offset or fold indicator.
- Avoid mixing the on-call team's working schedule with user timezones if the two concepts differ.

If a service operates globally, a single baseline by `local_hour` may not be appropriate. You can analyze by region or user-serving timezone, then aggregate by service. Keep the number of dimensions moderate to avoid creating too many low-data groups.

## 4. Preparing Representative Historical Data

History length must be sufficient to cover the cycle you want to identify. To learn day-of-week patterns, you should have multiple complete weeks; to identify end-of-month patterns, you need data across multiple closing periods. A few days are not enough to confirm stable seasonality.

Before computing a baseline:

1. Choose an operationally meaningful metric and define its unit of measurement.
2. Exclude or flag periods of missing data, failed scrapes, and stale values.
3. Mark deploys, major incidents, maintenance, unusual campaigns, and topology changes.
4. Distinguish business days, weekends, holidays, and batch schedules.
5. Check the sample count per time-slot; flag slots with sparse data.
6. Hold out a test period not used to build the baseline.

Do not automatically discard all data occurring during incidents. That data may be needed to evaluate whether the model can detect incidents. Separate the data used to learn the baseline from the test dataset, record exclusion reasons, and do not delete the original evidence.

### Choosing the Right Resolution

| Resolution | Suitable For | Risks |
|---|---|---|
| 1 minute | Fast spikes, short-term queue and latency | High noise, large sample count |
| 5–15 minutes | API traffic and error ratio | May smooth out short spikes |
| 1 hour | Hour-of-day patterns | Misses short incidents and intra-hour fluctuations |
| 1 day | Daily/weekly cycles and daily batch jobs | Insufficient detail for real-time response |

The baseline resolution does not have to match the alert evaluation window. You can learn patterns in 1-hour slots while evaluating alerts every 5 minutes with a sliding window, provided the comparison method is clearly defined.

## 5. Building Time-of-Day and Day-of-Week Baselines

A simple baseline compares the current value to the value at the same time last week. With a metric recorded as the recording rule `service_request_rate:5m`, PromQL can illustrate:

```promql
service_request_rate:5m
>
1.5 * (service_request_rate:5m offset 1w)
```

This expression compares the current rate with the same time one week ago. It is useful for illustrating a weekly cycle, but remains sensitive to an unusual week, holiday, or special event. Do not use a single week as a production baseline if traffic fluctuates heavily.

For error ratio metrics, compare the ratio against the same-slot baseline while also requiring sufficient requests. For example:

```promql
(
  api_error_ratio:5m
  > clamp_min(1.5 * (api_error_ratio:5m offset 1w), 0.01)
)
and on (service)
(
  service_requests:5m >= 100
)
```

In this example, the threshold is greater than 1.5 times the baseline but no lower than 1%; the minimum request count is 100 within the window defined by the recording rule. These are illustrative numbers only. If the baseline is 0, the 1% floor prevents the comparison from becoming overly sensitive to a single minor error; for services with stricter SLOs, choose the floor based on error budget and traffic volume.

### Robust Multi-Week Baselines

To reduce the impact of an unusual week, you can take the median of the same time-slot across multiple prior weeks. For example, for the slot `Tuesday, 10:00–10:59`, take the corresponding values from 8 complete weeks, discard slots with invalid data, and compute the median. You can also compute the 10th–90th percentiles or median absolute deviation (MAD) to describe dispersion.

A general model:

\[
B_{d,h} = \operatorname{median}(x_{d,h,1}, x_{d,h,2}, \ldots, x_{d,h,n})
\]

Where `d` is the day of week, `h` is the local hour slot, and `n` is the number of valid historical weeks. Robust dispersion can use:

\[
MAD_{d,h} = \operatorname{median}(|x_{d,h,i} - B_{d,h}|)
\]

The upper threshold can be set to `B + k × MAD`, but it needs a floor/ceiling and absolute SLO thresholds. When MAD is 0 or very small, a minimum band is required to avoid alerting on rounding errors or minor fluctuations.

Standard PromQL does not natively provide a median of the same local-hour slot across multiple weeks using a single `offset`. You can compute the baseline via an analytics pipeline, recording rules generated from historical data, or a dedicated forecasting/time-series tool, then export the baseline and band back to the alerting system. Do not use `quantile_over_time` over a continuous window assuming it only selects the exact same day and hour—it can mix different slots together.

## 6. Choosing Algorithms and Complexity

You do not need to start with a machine learning model. A simple, explainable baseline is often good enough when cycles are clear and data quality is solid.

| Method | How It Works | When Suitable |
|---|---|---|
| Same-period last week comparison | Compares current with `offset 1w` | Stable weekly pattern, quick rollout needed |
| Time-slot median | Median of the same day/hour across multiple weeks | Outliers present and an explainable baseline needed |
| Percentile band | P10–P90 or P5–P95 range per slot | Need to describe natural variation |
| MAD / robust z-score | Measures deviation from median by MAD | Data has outliers, want to detect spikes |
| Seasonal decomposition | Separates trend, seasonal, and residual | Complex cycles with sufficient history |
| Forecasting model | Predicts values and uncertainty intervals | Multiple seasonalities, trends, and interactions |

For robust z-score, you can use:

\[
z_{robust} = \frac{x - median(x)}{1.4826 \times MAD(x)}
\]

The factor 1.4826 makes MAD roughly equivalent to standard deviation when data is close to normally distributed. If MAD is 0, the formula cannot be used directly; a minimum scale or fallback to an absolute band is required. Do not apply a universal z-score threshold across all metrics and services without checking actual distributions.

A more complex model is not inherently better. Increase complexity only when a simple baseline cannot handle multiple cycles, trends, or calendar-driven shifts. Models must have an owner, version, training data, update cadence, and rollback plan.

## 7. Combining Adaptive Thresholds with SLOs and Impact

An adaptive threshold answers "is this value unusual compared to the corresponding time?" An SLO answers "is the service meeting its commitment?" These two questions must be combined.

For example:

- Traffic is higher than baseline, but error ratio and latency still meet SLO: you may only need to monitor capacity.
- Traffic is within baseline, but error ratio violates SLO: you must still page even without a traffic anomaly.
- Traffic is unusually low during peak hours alongside a drop in successful transactions: this may indicate an outage or routing error.
- CPU is higher than baseline, but queues and deadlines are stable: this may be expected load; do not page based on CPU alone.

A common design has two layers:

1. **Fixed or burn-rate SLO alerts:** protect service commitments and remain active at all times, even when the baseline lacks data.
2. **Seasonal anomaly alerts:** detect behavioral deviations, aiding early investigation or adding context to SLO alerts.

Do not let an adaptive model raise thresholds so high that it ignores errors. Set minimum/maximum bounds, non-negotiable SLO thresholds, and static fallbacks when the baseline is invalid. If an anomaly alert is used to page, prove it correlates with user impact and has an actionable runbook.

## 8. Handling Low Traffic, Holidays, and Special Events

Low-traffic time-slots easily produce false abnormal ratios. One error out of one request yields a 100% error ratio; an hour with zero requests can make the metric disappear. You must combine:

- Minimum request count or minimum event count.
- Synthetic probes for critical flows when organic traffic is low.
- Longer windows or merging adjacent slots when data is sparse.
- Absolute thresholds for error counts or latency where appropriate.
- An "insufficient data" state rather than treating missing data as normal.

Holidays and major campaigns should not be handled by manually patching the baseline the moment they begin. Use calendar annotations or event labels to distinguish special days, evaluate data from similar past periods, and define separate baselines if sufficient history exists. For a new event without history, use capacity forecasts and SLO guardrails, then monitor closely during the event.

If the business calendar shifts year to year—such as Lunar New Year or movable holidays—weekday/hour baselines may be insufficient. You need calendar features, official holiday schedules, or comparisons with the same day type from the prior year when data is reliable. Do not assume "same day of the week" always has the same behavior.

## 9. Time-Slot Analysis Example in SQL

Assume the `service_metric_hourly` table stores one row per UTC hour for a metric, along with service and region. The query below computes the median and percentiles by day of week and hour in the service timezone over the previous 8 complete weeks:

```sql
WITH local_slots AS (
  SELECT
    service,
    region,
    (bucket_start_utc AT TIME ZONE 'Asia/Ho_Chi_Minh') AS local_time,
    value,
    is_valid,
    is_incident_window
  FROM service_metric_hourly
  WHERE bucket_start_utc >= :history_start_utc
    AND bucket_start_utc < :current_period_start_utc
),
baseline AS (
  SELECT
    service,
    region,
    EXTRACT(ISODOW FROM local_time) AS weekday,
    EXTRACT(HOUR FROM local_time) AS local_hour,
    COUNT(*) AS sample_count,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY value) AS median_value,
    percentile_cont(0.10) WITHIN GROUP (ORDER BY value) AS p10_value,
    percentile_cont(0.90) WITHIN GROUP (ORDER BY value) AS p90_value
  FROM local_slots
  WHERE is_valid = TRUE
    AND is_incident_window = FALSE
  GROUP BY service, region,
           EXTRACT(ISODOW FROM local_time),
           EXTRACT(HOUR FROM local_time)
)
SELECT *
FROM baseline
WHERE sample_count >= 6;
```

This illustrative query uses the `Asia/Ho_Chi_Minh` timezone; replace it with your workload's actual timezone. `sample_count >= 6` is an example minimum sample condition, not a universal standard. Verify that each slot genuinely represents multiple weeks and handle skipped/repeated hours when DST applies. `is_incident_window` should be populated from reviewed incident data, not flagged based on a single automated heuristic.

When comparing current observations against the baseline, join on `service`, `region`, `weekday`, and `local_hour`, then calculate the deviation and check the sample count. Do not store only the median; also store the sample count, percentile band, update timestamp, and baseline version so operators understand its reliability.

## 10. Designing Alerts and Dashboards for Seasonal Signals

An anomaly alert should clearly state:

- Which metric deviates from the baseline.
- Current value and expected value/band.
- Time-slot, timezone, and historical window used for the baseline.
- Current sample count and number of valid historical weeks.
- Whether an SLO or absolute threshold is breached.
- Any relevant deploy, maintenance, holiday, or special event.
- Dashboard, runbook, and owner to handle it.

Example annotations:

```yaml
annotations:
  summary: "Checkout traffic unusually low for this time slot"
  description: >-
    Current request rate is lower than the same day/hour baseline.
    Check request volume, synthetic probes, routing, and error ratio.
  dashboard_url: "https://monitoring.example.com/d/checkout-traffic"
  runbook_url: "https://docs.example.com/runbooks/traffic-anomaly"
```

Dashboards should overlay the current value against the same-slot baseline, P10–P90 bands, deploy/incident annotations, and filters for service/region/timezone. Allow viewing raw data alongside smoothed data so on-call engineers do not miss short spikes.

If baselines are exported as metrics, you can publish series such as `seasonal_baseline`, `seasonal_lower_bound`, `seasonal_upper_bound`, `seasonal_sample_count`, and `seasonal_model_version`. Keep labels low-cardinality like service, region, and metric name; do not add user IDs or continuous timestamps as labels.

## 11. Testing Models and Adaptive Thresholds

Before using an anomaly alert to page, test it on historical data not used to train the baseline and in controlled scenarios.

Steps:

1. Select a representative historical period containing business days, weekends, holidays, and major seasonal patterns.
2. Split data chronologically into a baseline training set and a holdout set; do not leak future data into the past.
3. Measure false positives per day/week and expected after-hours pages.
4. Measure detection capability on known incidents, detection delay, and miss rate.
5. Test low traffic, zero baseline, missing metrics, DST, deploys, and special days.
6. Run in shadow mode: compute anomalies without paging; compare against existing alerts and review with service owners.
7. Enable paging only after establishing an owner, runbook, SLO guardrails, and a rollback plan.

A test matrix can include:

| Case | Test Data | Expected Outcome |
|---|---|---|
| Normal cycle | Recurring high traffic during peak hours | No page if SLO is met and within band |
| Unusual deviation | Traffic much lower than the same slot | Anomaly detected; paging depends on impact and probes |
| Seasonal error | Traffic rises on schedule and error ratio breaches SLO | SLO alert still pages even though traffic increase is normal |
| Low traffic | Few or zero requests | Do not conclude from a single ratio; use minimum sample/synthetic |
| Holiday | Schedule differs from business days | Use calendar class or defined fallback |
| DST | Local hour skipped or repeated | No slot mismatch; timezone handled properly |
| Change point | Deploy permanently shifts baseline level | Change detected; do not immediately learn errors as normal |
| Data loss | Metric or baseline disappears | Fire separate telemetry/model health alert |
| Stale baseline | Model not updated on schedule | Static fallback and alert on baseline freshness |

Track model quality metrics: precision, recall on reviewed incidents, false positives per service-week, missed incidents, detection delay, ratio of slots with insufficient data, and baseline age. Do not optimize solely for reducing alert counts; preserve the ability to detect critical incidents.

## 12. Managing Drift and Updating Baselines

Service behavior can change due to growth, product updates, business schedules, or architecture changes. Older baselines gradually stop being representative. However, if updated too quickly, the model may learn an ongoing incident as normal behavior.

A safe update workflow should:

- Update on a schedule, such as weekly, using completed data windows.
- Include only quality-checked data in the training set; preserve incident and maintenance labels.
- Avoid learning from periods with active alerts/incidents not yet confirmed recovered.
- Compare the new baseline against the current baseline before promoting.
- Record version, training window, timezone, features, and approver (human or automated).
- Support rolling back to a previous baseline or static threshold.
- Alert when a baseline becomes stale, sample counts drop, or input distributions shift.

For a confirmed legitimate change point (such as traffic growth from a new product), the owner can approve retraining starting from a specific timestamp. Do not automatically absorb every large spike into the baseline. Review incidents, SLOs, and user data before treating a shift as normal.

## 13. Common Design Mistakes

- **Using one threshold for all hours:** fails to reflect natural cycles. Build time-slot baselines with sufficient data.
- **Comparing against the same time yesterday:** Monday and Sunday can differ drastically. Use the same day of week or an appropriate calendar class.
- **Using a single week of history:** one incident or holiday skews the baseline. Use multiple weeks and robust statistics.
- **Mixing timezones or ignoring DST:** baselines map to wrong slots. Store UTC and convert using IANA timezones.
- **Learning from incidents themselves:** the model absorbs errors as normal. Exclude confirmed incident windows from training and keep an audit trail.
- **Looking only at anomalies and ignoring SLOs:** severe errors matching a contaminated baseline go unpaged. Keep independent SLO/burn-rate alerts.
- **Lacking minimum sample requirements:** ratios on few requests create false positives. Use traffic floors and synthetic probes.
- **Treating missing data as normal:** lost telemetry is mistaken for recovery. Maintain separate alerts for datasources, exporters, and baseline freshness.
- **Using overly complex models:** hard to explain and hard to roll back. Start with simple baselines and add complexity only with evidence.
- **Uncontrolled automatic updates:** thresholds drift along with errors. Version, shadow-test, and require approval to promote.
- **Optimizing only to reduce pages:** reduces noise but increases missed incidents. Track recall, detection delay, and SLOs.

## 14. Pre-Production Checklist for Seasonal Alerts

- [ ] Metric, unit, cycle, and detection goal are defined.
- [ ] Seasonality, trend, cycle, noise, and change points are distinguished.
- [ ] Timestamps stored in UTC; time-slots generated using IANA timezone and appropriate calendar.
- [ ] Holidays, DST, batch schedules, and special events are handled.
- [ ] Historical data covers enough cycles and includes quality/incident flags.
- [ ] Baselines match same day/hour or calendar class without mixing non-equivalent slots.
- [ ] Sample count, percentile/MAD, and sparse-data fallbacks are included.
- [ ] Adaptive thresholds have floors/ceilings and SLO guardrails.
- [ ] Low traffic uses minimum sample counts or synthetic probes.
- [ ] Missing data and stale baselines have dedicated alerts.
- [ ] Tested against holdout sets, historical incidents, DST, holidays, and change points.
- [ ] Ran in shadow mode and reviewed false positives/missed incidents.
- [ ] Baselines are versioned, with an update schedule and rollback mechanism.
- [ ] Alerts include owner, runbook, dashboard, and baseline details in annotations.
- [ ] Post-deployment model quality tracking and periodic reviews are in place.

Recognizing seasonality helps the system understand that "normal" depends on time, calendar, and service context. When baselines use accurate time-slots, timezones are normalized, data is sufficiently representative, and SLOs remain independent guardrails, adaptive thresholds can reduce alert noise without turning peak hours or prolonged incidents into the new normal.
