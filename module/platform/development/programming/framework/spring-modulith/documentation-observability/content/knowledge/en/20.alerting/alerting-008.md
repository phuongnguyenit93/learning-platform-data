# Setting Thresholds by Baseline Instead of Arbitrary Values

## 1. Why Shouldn't You Pick Alert Thresholds by Gut Feeling?

In a Spring Boot application using **Spring Modulith**, application modules such as **orders**, **payments**, **inventory**, and **notifications** can publish domain events, call other modules' APIs, and process work asynchronously. The operations team needs to detect when request errors rise, latency exceeds acceptable bounds, event publications drop abnormally, or listeners fall behind on processing.

A common shortcut is picking arbitrary thresholds: CPU above 80%, latency above 500 ms, event rate down 50%, or error rate above 1%. Those numbers may work in one system, yet fail completely in another. An endpoint that normally takes 700 ms will alert continuously; an endpoint that normally responds in 20 ms jumping to 250 ms already shows severe degradation before hitting a fixed threshold.

A **baseline** is a reference operating level built from historical data or service targets. Setting thresholds relative to a baseline helps alerts recognize what is abnormal for that specific service, module, event type, and operating time. However, a baseline does not replace an SLO: alert thresholds must still reflect user impact and on-call actionability.

The lesson **"Setting Thresholds by Baseline Instead of Arbitrary Values"** belongs to the **Alerting** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This lesson covers combining historical baselines with SLOs, traffic volume, and hold durations; building Prometheus alert rules; reducing false alerts; and using metrics, module spans, logs, and the module graph for investigation.

After this lesson, you will be able to:

- Explain how baselines, fixed thresholds, relative thresholds, and SLOs differ.
- Choose baselines aligned with hourly, day-of-week, and seasonal cycles.
- Combine relative deviation, absolute floors, minimum volume, and hold durations.
- Write PromQL/Prometheus rules comparing current behavior against baselines.
- Use error budget burn rates and multi-window alerting for SLO-based alerts.
- Monitor Spring Modulith event publications without confusing publication with listener success.
- Design alerts with clear owners, severities, runbooks, and notification grouping.

## 2. What Is a Baseline?

A **baseline** is a quantitative description of a signal's normal behavior under comparable conditions. A baseline is not just a single average number. It needs to capture typical levels, variability, and the metric's time context.

For example, a service with an hourly request rate profile:

| Time Window | Typical Request Rate |
| --- | ---: |
| Weekdays, 09:00–10:00 | 120–160 requests/second |
| Weekdays, 13:00–14:00 | 70–100 requests/second |
| Night, 02:00–03:00 | 3–8 requests/second |
| Weekends, 10:00–11:00 | 15–30 requests/second |

If you set an alert for request rate below 50 requests/second at all times, the system will page constantly at night and on weekends. If you only use a single daily average baseline, normal peak and off-peak operating levels get muddled together.

A useful baseline should be defined by:

- **Signal:** request rate, error ratio, latency, event publication rate, queue/backlog, or consumer failures.
- **Scope:** operationally meaningful service, route template, module, or event type.
- **Time window:** 5 minutes, 15 minutes, 1 hour, or longer depending on the goal.
- **Cycle:** hour of day, day of week, holidays, or seasonality.
- **Variability:** median, percentiles, or historical fluctuation band.
- **Applicability conditions:** minimum traffic, operating schedule, and deployment state.

### 2.1. Three Common Threshold Types

| Threshold Type | How It Is Defined | When to Use? |
| --- | --- | --- |
| Fixed threshold | A value derived from requirements/SLOs or technical limits | Max error ratio 1%; p95 latency at most 500 ms |
| Baseline threshold | Comparison against corresponding history and variance | Request rate drops unusually compared to the same hour in prior weeks |
| Combined threshold | Baseline + absolute floor/ceiling + minimum volume + hold duration | Error ratio is 3x baseline, alerting only with enough requests and sustained duration |

No single threshold type fits every signal. An SLO is the service quality boundary to uphold; a baseline tells you whether current behavior deviates from history. The two perspectives complement each other.

## 3. Collecting Data Before Setting a Baseline

Do not establish a baseline from a few minutes of data or from a period when the system was degraded. You must determine which data represents normal operation.

### 3.1. Choosing a Representative Historical Window

Practical guidelines:

- Collect at least several full cycles; for services with weekly variation, gather multiple weeks of data.
- Compare the same hour and same day of week when traffic exhibits seasonality.
- Exclude or annotate outage windows, major deployments, maintenance, and special business events.
- Separate distinct operating modes, such as regular sales days versus flash-sale campaigns.
- Re-evaluate baselines after major shifts in traffic, architecture, capacity, or user behavior.

A historical baseline polluted by a prolonged outage can treat a degraded state as normal. Therefore, never auto-update baselines without reviewing anomalous periods.

### 3.2. Choosing Appropriate Statistics

| Statistic | Meaning | Things to Watch For |
| --- | --- | --- |
| Mean | Sum of values divided by observation count | Easily skewed by spikes or outages |
| Median | Middle value of the observation set | More resilient to outliers |
| p90/p95 | Level most observations do not exceed | Useful for latency and operating envelopes |
| Min/max | Smallest/largest bounds | Sensitive to outliers; do not use alone |
| MAD (median absolute deviation) | Dispersion around the median | Useful for skewed data; requires appropriate tooling |
| SLO target | Committed quality level | A service objective, not a historical description |

For typically skewed traffic and latency, medians and percentiles are usually more meaningful than mean ± standard deviations. Baseline bands should be validated against real data rather than applying one statistical multiplier mechanically to every metric.

### 3.3. Do Not Mix Groups with Different Behavior

Examples:

- Do not lump read requests and write requests together if their latencies differ significantly.
- Do not lump all modules together if `orders` emits events far more frequently than `notifications`.
- Do not mix business hours and nighttime if the product has a clear usage cycle.
- Do not mix staging and production environments.
- Do not combine event types with different frequencies into one baseline if the goal is detecting a specific event stopping.

At the same time, avoid splitting baselines into too many tiny groups. Every extra dimension shrinks observations per group and makes baselines less stable. Only split when it improves explainability or actionability.

## 4. Combining Baselines with Absolute Thresholds

An alert based solely on relative change can fire falsely when the baseline is near 0. For instance, an event rate rising from 0.01 to 0.1 events/second is a 10x jump, yet rarely operationally meaningful. Conversely, a small percentage shift at massive traffic can impact many users.

A sound alert condition usually combines:

1. **Relative deviation:** how many times or what percentage current behavior is above/below baseline.
2. **Absolute level:** whether the metric crossed an operationally meaningful boundary.
3. **Minimum volume:** whether enough requests/events occurred for ratios to be statistically meaningful.
4. **Hold duration:** whether the anomaly persisted long enough to filter short-lived noise.
5. **Operating schedule:** whether the service/module is expected to be active in this time window.

For example:
- Alert on error ratio when it exceeds 3x baseline **and** exceeds 2%.
- Apply only when at least 30 requests occur in the evaluation window.
- Condition must persist for 10 minutes before firing.
- If the SLO error budget is burning rapidly, create a separate burn-rate alert.

These numbers are illustrative examples. Real thresholds must reflect SLOs, traffic, impact level, and team response time.

## 5. Baselines for Key Signals

### 5.1. Request Rate

Request rate shows incoming requests per unit time. Baselines should account for hour of day and day of week when traffic is cyclical.

Alerting on abnormal drops in request rate only makes sense if traffic is expected during that window. An internal scheduled endpoint may receive zero requests overnight; do not page on zero rate when that is normal behavior.

Combine:
- Current request rate vs. same-window baseline.
- Minimum traffic level confirming the service is active.
- Health checks/availability to distinguish fewer users from a service unable to accept requests.
- Error ratio and latency to see whether the traffic drop accompanies failures.

### 5.2. Error Ratio

Error ratio is the proportion of failed requests over eligible total requests:

\[
\text{Error ratio} =
\frac{\text{Failed requests}}{\text{Total requests}}
\]

Do not use raw error counts as the sole signal. 10 errors out of 10 requests and 10 errors out of 100,000 requests mean very different things.

A baseline error ratio can be computed from matching historical windows. However, when an SLO caps errors at 0.1%, never let a higher historical baseline normalize bad behavior. The SLO remains an independent guardrail.

### 5.3. Latency

Latency should be tracked with histograms so percentiles can be aggregated across instances. With Micrometer Timers, enable percentile histograms or appropriate SLO buckets if the backend needs histograms to compute quantiles. Per-instance client-side percentiles cannot be accurately aggregated across instances.

Example current p95 by service:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Metrics and labels in this example depend on the registry and application setup. Verify histogram buckets are exported before using the query.

When comparing to a baseline, compare matching route templates and time windows. Do not apply one shared latency baseline across all endpoints if normal processing times vary.

### 5.4. Spring Modulith Event Publications

Spring Modulith provides metrics for observing event publications:

- The aggregate metric **module.events.published** records published event counts.
- Per-module and per-event-type metrics allow tracking specific event types.
- Low-cardinality tags include module identifier, module name, and event type.

Illustrative PromQL if the Prometheus registry exports matching metric/label names:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

Metric and label names may be normalized by registry/version. Check `/actuator/prometheus` before deploying queries to production.

Event publication baselines help detect:
- A critical event type suddenly stops being published.
- A module emits events far more frequently than its normal cadence.
- Event volume shifts abnormally after a deployment.
- A module stops emitting events during hours when business activity is expected.

**Publication metrics do not prove listeners finished successfully.** To alert on failing listeners, backlogged publications, or rising retries, monitor Event Publication Registry status or instrument consumer outcomes/backlogs separately. Never infer consumer success from publication counters.

### 5.5. Queues and Event Backlogs

For asynchronous processing, backlog is often a stronger signal than published event count. Baselines should examine:
- Number of publications awaiting processing.
- Number of publications stuck in processing too long.
- Number of failed/resubmitted publications.
- Age of the oldest publication.
- Event arrival rate versus consumer completion rate.

Spring Modulith 2.x includes an event publication lifecycle with statuses such as PUBLISHED, PROCESSING, COMPLETED, FAILED, and RESUBMITTED; newer versions also add ABANDONED. You can use registry data to build appropriate metrics/health signals, but do not assume every status exposes a built-in metric. Instrument according to your running version and persistence implementation.

## 6. Building Baselines from the Same Time Last Week

A simple starting point compares the current metric against the same time one week ago. This works for systems with fairly steady weekly cycles, but can mislead if last week had a holiday, campaign, or outage.

Prometheus supports the `offset` modifier to shift query evaluation backward in time. Example:

~~~promql
sum(rate(http_server_requests_seconds_count[5m]))
/
sum(rate(http_server_requests_seconds_count[5m] offset 1w))
~~~

The result is the ratio of current request rate to the same period one week earlier. A value of 0.4 means current traffic is roughly 40% of last week's traffic at the same time.

Do not alert purely on a low ratio. Require a sufficiently large historical baseline, an expected-activity window, and supporting service health checks.

### 6.1. Using the Median of Multiple Corresponding Weeks

Comparing against a single week can be skewed by a one-off event. You can build a baseline from the median of matching points across multiple prior weeks. The example below builds a baseline from observations at the same time over the prior eight weeks, sampled one week apart:

~~~promql
quantile_over_time(
  0.5,
  (
    sum by (job) (
      rate(http_server_requests_seconds_count[5m])
    )
  )[8w:1w] offset 1w
)
~~~

This is a subquery example; evaluation cost can be high if applied across many metrics/labels. In large systems, use recording rules or a dedicated baseline pipeline instead of recomputing heavy subqueries on every alert evaluation.

Historical baselines require sufficient data. If a metric is newly created, scrapes were interrupted, or labels changed after a deploy, the baseline may return no value. In such cases, fall back temporarily to fixed SLOs/thresholds and never treat a missing baseline as normal.

## 7. Example Recording Rules and Baseline Alerts

The example below builds request rate, error rate, and an eight-week same-time median baseline. Metric names follow common Prometheus conventions; adapt service labels to your actual environment.

~~~yaml
groups:
  - name: shop-backend-baseline
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_server_requests_seconds_count[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (job) (
            rate(http_server_requests_seconds_count{status=~"5.."}[5m])
          )

      - record: service:http_5xx_ratio:rate5m
        expr: |
          service:http_5xx:rate5m
          /
          clamp_min(service:http_requests:rate5m, 1e-9)

      - record: service:http_requests:baseline
        expr: |
          quantile_over_time(
            0.5,
            (service:http_requests:rate5m)[8w:1w] offset 1w
          )

      - record: service:http_5xx_ratio:baseline
        expr: |
          quantile_over_time(
            0.5,
            (service:http_5xx_ratio:rate5m)[8w:1w] offset 1w
          )
~~~

Explanation:
- Recording rules allow reusing expressions and avoid recomputing complex queries across many alerts/dashboards.
- The median baseline uses observations from the same day/hour across prior weeks.
- A 5-minute window smooths brief noise; evaluation intervals may need tuning to match traffic.
- When a metric lacks history, the baseline may be absent; define fallback rules.

Alert when error ratio exceeds baseline:

~~~yaml
groups:
  - name: shop-backend-alerts
    rules:
      - alert: HttpErrorRatioAboveBaseline
        expr: |
          (
            service:http_5xx_ratio:rate5m
            >
            clamp_min(
              service:http_5xx_ratio:baseline * 3,
              0.02
            )
          )
          and on (job)
          (
            service:http_requests:rate5m > 0.1
          )
        for: 10m
        keep_firing_for: 5m
        labels:
          severity: page
          team: commerce-platform
        annotations:
          summary: "HTTP error ratio above baseline"
          description: "Service {{ $labels.job }} has an error ratio of {{ $value }}; check dashboard and runbook."
          runbook_url: "https://runbooks.example.com/http-errors"
~~~

In this example:
- Error ratio must exceed both three times the baseline and a minimum floor of 2%, whichever is stricter.
- Request rate must exceed 0.1 requests/second (roughly 30 requests in 5 minutes) to avoid alerting on tiny sample ratios.
- The condition must hold for 10 minutes before firing.
- `keep_firing_for` keeps the alert firing briefly after recovery to reduce flapping.

This is an illustrative rule. Verify metric names, status/job labels, evaluation intervals, SLOs, and traffic levels before applying. For low-traffic services, use longer windows or dedicated low-volume policies.

## 8. SLOs and Error Budget Burn Rate

Baselines describe typical behavior; **SLOs** define required service quality. If the availability SLO is 99.9%, the allowable error ratio over the measurement window is:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

**Burn rate** measures how many times faster than the sustainable rate the error budget is being consumed:

\[
\text{Burn rate} =
\frac{\text{Actual error ratio}}{1 - \text{SLO}}
\]

With a 99.9% SLO, an error ratio of 1.44% corresponds to a 14.4x burn rate. If sustained, the service will exhaust its error budget far ahead of schedule.

### 8.1. Why Use Multiple Time Windows?

A short window reacts quickly but is noisy; a long window is stable but detects incidents slowly. Multi-window, multi-burn-rate alerts require both a long and short window to breach the threshold together. This suppresses brief spikes while still catching fast budget-burning incidents.

Starter parameters for a 99.9% SLO from the Google SRE Workbook:

| Level | Long Window | Short Window | Burn Rate | Meaning |
| --- | --- | --- | ---: | --- |
| Page | 1 hour | 5 minutes | 14.4x | Rapid burn, immediate response needed |
| Page | 6 hours | 30 minutes | 6x | Sustained incident, significant impact |
| Ticket | 3 days | 6 hours | 1x | Monitor and handle during planned work |

These are starter parameters for a 99.9% SLO, not universal thresholds for every SLO or service.

### 8.2. Example Burn Rate Expression

Assuming recording rules already compute error ratios across windows:

~~~promql
(
  service:sli_error_ratio:rate1h > 14.4 * 0.001
  and
  service:sli_error_ratio:rate5m > 14.4 * 0.001
)
or
(
  service:sli_error_ratio:rate6h > 6 * 0.001
  and
  service:sli_error_ratio:rate30m > 6 * 0.001
)
~~~

This expression illustrates two paging conditions for a 99.9% SLO. In real deployments, group by services sharing an SLO, add traffic/volume guards where appropriate, and write separate rules for different SLOs.

### 8.3. Low-Traffic Services Need Special Handling

For services receiving only a few requests per hour, a single failed request can spike the error ratio sharply. The burn rate is mathematically accurate yet rarely warrants immediate paging. You can:
- Use longer windows and minimum sample counts.
- Combine absolute error counts with error ratios.
- Distinguish single retryable failures from sustained systemic errors.
- Route lower-confidence signals to ticket alerts or dashboards.
- Monitor queues/event publications for async workloads instead of relying solely on HTTP traffic.

## 9. Setting Baselines for Events and Modules

### 9.1. Abnormal Drop in Event Publications

Suppose the `orders` module normally publishes `OrderPlaced` during shopping hours. An alert can compare current event rate against the same-time baseline:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

You can build baseline recording rules per module/event type just like request rates. Alert only when:
- Baseline is high enough that events are genuinely expected.
- It is an active business window.
- Current event rate drops significantly below baseline.
- The condition persists long enough.
- Supporting signals agree, e.g., request rate stays high while event publications fall.

Do not alert on zero event rate for a module that never emits events at that hour. If labels or metric names differ in your version, check `/actuator/prometheus` and adjust the query.

### 9.2. Publication Does Not Equal Listener Completion

Spring Modulith's event publication metric counts published events. An event may have multiple listeners; a rising publisher metric does not prove each listener completed. To alert on processing:
- Instrument counters/timers for listener outcomes by module, event type, and outcome.
- Monitor publication registry state if using a persistent event publication registry.
- Alert on backlogs or `FAILED`/`PROCESSING` publications lingering too long using available data.
- Use traces/module spans to pinpoint which listener or module is slow.

Do not put event IDs, order IDs, trace IDs, or user IDs into metric tags to track individual publications. Those IDs belong in logs/traces or business lookup tools.

### 9.3. Example Low Event Rate Alert

Illustrative expression assuming recording rules exist for event rate and baseline:

~~~promql
(
  module:event_publications:rate5m
  <
  module:event_publications:baseline * 0.2
)
and on (module_identifier, module_event_type)
(
  module:event_publications:baseline > 0.1
)
~~~

This condition fires when current event rate falls below 20% of baseline while historical baseline exceeds 0.1 events/second. In practice, add operating schedule, business traffic checks, and a hold duration. For modules/events with irregular traffic, use longer windows and avoid paging over short intervals.

## 10. Avoiding False Alerts and Alert Flapping

A good alert not only catches real issues, but stays stable and provides clear next steps.

### 10.1. Use Evaluation Windows and Pending Periods

Prometheus supports:
- **`for`:** the condition must remain continuously true for this duration before transitioning from pending to firing.
- **`keep_firing_for`:** keeps the alert firing briefly after the condition clears, reducing flapping or premature resolution.

For example:
- Require error ratio breach for 10 minutes before paging.
- Keep firing for 5 minutes during recovery to prevent repeated firing/resolved notifications.

Do not set durations so long that severe incidents are detected too late. Evaluation durations must align with SLOs and desired response times.

### 10.2. Use Recovery Thresholds or Hysteresis

If a metric oscillates around a threshold, separate firing and recovery levels. For example:
- Fire when error ratio exceeds 2%.
- Consider recovered only when error ratio drops below 1% for a sustained window.

Hysteresis prevents rapid toggling when metrics hover near a boundary. Ensure your rule engine and alerting tooling support the chosen implementation.

### 10.3. Do Not Page on Every Internal Metric

Prioritize alerts on user-facing symptoms:
- Failed requests.
- Latency breaching SLOs.
- Critical events not emitted despite active traffic.
- Uncontrolled consumer backlog growth.
- `FAILED` publications or `PROCESSING` stuck too long.

CPU, memory, pod restarts, or an unusual internal module metric are valuable diagnostics, but should only page when user impact or clear risk is present. Non-urgent signals belong on dashboards or lower-severity channels.

## 11. Prometheus Alert Labels, Annotations, and Alertmanager

Alerts must help on-call understand the problem and know what to do.

**Labels** should be stable classification and routing dimensions, such as:
- service
- team/owner
- severity
- environment
- module, when modules form a small, operationally meaningful set

**Annotations** should include descriptions, current values, dashboard links, and runbook URLs. Never place user IDs, request IDs, order IDs, or trace IDs in alert labels because they multiply alert instances and break grouping. If a trace reference is needed, use annotations or links generated during investigation rather than routing labels.

Example rule with owner and runbook:

~~~yaml
- alert: ModulithEventPublicationBelowBaseline
  expr: |
    module:event_publications:rate5m
      < module:event_publications:baseline * 0.2
  for: 15m
  labels:
    severity: warning
    team: commerce-platform
    service: shop-backend
  annotations:
    summary: "Event publications dropped below baseline"
    description: "Inspect module {{ $labels.module_identifier }} and event {{ $labels.module_event_type }}."
    runbook_url: "https://runbooks.example.com/modulith-events"
~~~

This example assumes recording rules and labels are configured. Add a baseline floor, traffic gate, and expected schedule before using the rule in production.

### 11.1. Grouping and Routing

Alertmanager or Grafana Alerting can:
- Group related alert instances into a single notification.
- Route by severity, service, or team.
- Configure group wait, group interval, and repeat interval.
- Silence alerts during controlled maintenance windows.
- Inhibit secondary alerts when a root-cause alert is already firing.

For example, an unreachable database can raise latency and error rates across many modules simultaneously. Grouping by service/team delivers one consolidated notification with related signals instead of dozens of fragmented alerts. Inhibition cuts secondary noise, but test carefully so independent incidents are never masked.

## 12. How Should Dashboards Display Baselines?

Dashboards help explain why an alert fired and whether the baseline remains valid. For each key signal, display:
- Current value.
- Median or percentile baseline.
- Historical variance band.
- Fixed SLO threshold.
- Traffic volume to contextualize ratios.
- Deployment/maintenance annotations if available.

Example layout:

| Panel | Display |
| --- | --- |
| Request rate | Current vs. 8-week same-window median |
| Error ratio | Current, baseline, SLO limit, and request count |
| p95 latency | Current histogram quantile and SLO latency |
| Event publications | Rate per module/event type vs. baseline |
| Consumer processing | Success/failure, backlog, and publication age |
| Error budget | Burn rate across time windows |
| Trace drill-down | Links from exemplars or metric filters to traces |
| Module architecture | Link to module graph/Actuator to inspect dependencies |

Do not plot only a single mean baseline line. Show variability bands so responders can tell whether a shift is genuinely abnormal or still within normal bounds.

## 13. Workflow for Building Alerts from Baselines

1. **Identify the impact to detect:** failed user requests, elevated latency, critical events stopping, or growing consumer backlogs.
2. **Choose the SLI:** error ratio, request latency, availability, event publication rate, or processing outcome.
3. **Define SLOs/absolute guardrails:** boundaries that baselines must never normalize away.
4. **Collect historical data:** span full operating cycles and mark outages, deploys, and holidays.
5. **Select the baseline:** same-hour/day-of-week median, percentile, or appropriate statistical band.
6. **Set guardrails:** relative deviation, absolute floors, minimum traffic, active schedule, and `for` duration.
7. **Write recording/alert rules:** reuse expressions and keep labels stable.
8. **Backtest against historical data:** verify whether alerts fire during past incidents without firing falsely during off-peak hours.
9. **Write the runbook:** specify dashboards, log/trace searches, modules to inspect, and initial remediation steps.
10. **Measure alert quality:** fire frequency, false positives, detection time, response time, and missed incidents.
11. **Review periodically:** update baselines when traffic or architecture shifts; delete unactionable alerts.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one threshold for all hours | False alarms off-peak; missed anomalies at peak | Use time-cycle baselines |
| Using relative change alone | False alarms when baseline is near 0 | Add absolute floors and volume gates |
| Using historical baseline alone | Prolonged degraded states become normalized | Keep independent SLO/absolute limits |
| Using mean on outlier-heavy data | Baseline skewed by spikes/incidents | Use median, quantiles, or robust statistics |
| Baseline lacks sufficient history | Unstable or empty alert results | Fall back to fixed SLO/threshold and alert on missing data |
| Alerting on zero event rate 24/7 | False alarms when module is not expected to run | Add schedule/traffic expectations |
| Treating publication counters as listener success | Missed listener failures/backlogs | Instrument consumer outcomes and monitor publication registry |
| Alerting per module/instance without grouping | Notification storm | Group by service/team and root cause |
| Missing owner/runbook | On-call does not know what to do | Attach team, severity, and runbook |
| Auto-learning baselines across outage periods | Baselines gradually accept faulty states | Exclude incidents and review baseline updates |

## 15. Pre-Production Alert Readiness Checklist

| Question | Passing Criterion |
| --- | --- |
| What impact does the alert detect? | Tied to concrete user experience or operational risk |
| Where does the baseline come from? | Sufficient history and matching operating context |
| Is the baseline skewed by incidents/deploys? | Non-representative periods excluded or marked |
| Are SLO/absolute guardrails present? | Baseline cannot legitimize poor quality |
| Is there a minimum traffic volume? | No paging from ratios over tiny samples |
| Is there a `for` duration? | Filters brief spikes without excessive delay |
| Is there a low-traffic policy? | Low-volume services handled appropriately |
| Are alert labels stable? | Bounded service/team/severity/module dimensions only |
| Are owner and runbook defined? | Responders know where to check and first actions |
| Are notifications grouped/routed? | Avoids multiple pages for one root cause |
| Is there a baseline dashboard? | Can explain why the condition fired |
| Was historical backtesting done? | Reviewed false positives and missed incidents |
| Is periodic review scheduled? | Baselines and thresholds stay current with real changes |

## 16. Key Takeaways

**Baselines tell you what is normal for a service in a comparable context; SLOs define the service quality you must uphold.** Do not replace every fixed threshold with a single baseline number. Combine cyclical baselines, absolute limits, minimum volumes, and hold durations to make alerts meaningful.

With Spring Modulith, use event publication metrics to follow publication cadence by module/event type; instrument consumer outcomes and backlogs separately when you need to know whether listeners finished. Combine request metrics, latency histograms, module spans, logs, and the module graph to identify involved modules after an alert fires.

A solid production alert has a clear owner, severity, runbook, routing, and grouping. After every incident, evaluate whether the alert fired too early, too late, or lacked context; update baselines from representative data and never let outage periods become the new normal.

## References

- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, pending durations, labels, annotations, and `keep_firing_for`.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, routing, silences, and inhibition.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budget burn rates and multi-window, multi-burn-rate alerts.
- [Grafana — Alerting Best Practices](https://grafana.com/docs/grafana/latest/alerting/guides/best-practices/): symptom-based alerting, actionability, pending periods, grouping, and review.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring frequency, duration, and timer behavior.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histograms, aggregable quantiles, and SLO buckets.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observations, event publication metrics, and module metadata.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication lifecycle and listener publication statuses.

> **Limitations:** Metric names, label names, and PromQL in this lesson follow common Prometheus configurations; verify actual `/actuator/prometheus` output. Baseline queries, SLOs, and pending durations must be calibrated to your traffic, operating schedule, and service goals. This lesson belongs to STEP 4; Content QA and technical refactoring are performed in the subsequent QA step.
