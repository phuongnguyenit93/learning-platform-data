# Impact of Sampling Intervals and Evaluation Intervals

An alert accurately reflects service health only when data is collected frequently enough and alert conditions are evaluated on the right cadence. If sampling is too sparse, a brief error spike can start and resolve between two collection cycles. If rule evaluation is too slow, data is already in the system yet the alert fires late. If evaluation runs far faster than new data arrives, the system repeatedly reads the same stale sample and wastes resources without adding information.

In `DEVOPS_ALERTING_STRATEGY`, sampling intervals and evaluation intervals are two decisions that directly affect signal quality, detection latency, alert stability, and observability cost. They must be designed around how fast the signal changes, user impact, SLOs, and the actions the on-call team needs to take.

## Learning Outcomes

After this lesson, you will be able to:

- Distinguish sampling/collection intervals, rule evaluation intervals, query range windows, and `for` duration.
- Explain how intervals affect data resolution, missed incidents, and detection latency.
- Select suitable intervals for fast-changing metrics, slow-changing metrics, synthetic checks, and batch jobs.
- Detect stale data, missing samples, scrape failures, clock skew, and no-data scenarios.
- Design query windows and alert hold durations (`for`) that balance fast response, stability, and noise.
- Validate collection and evaluation pipeline quality before putting rules into production.

## 1. Distinguishing Timing Parameters in the Alerting Path

A signal typically passes through several stages before generating a notification:

```mermaid
flowchart LR
    A[App emits metric] --> B[Collection / scrape]
    B --> C[Store sample with timestamp]
    C --> D[Periodic rule evaluation]
    D --> E[Pending / for condition]
    E --> F[Alert routing]
    F --> G[On-call notification]
```

Each timing parameter serves a different role:

| Concept | Meaning | Example |
|---|---|---|
| Sampling interval | Time between consecutive measurements of a signal | A probe checks an endpoint every 30 seconds |
| Scrape/collection interval | Time between consecutive data pulls from a source | Prometheus scrapes a target every 15 seconds |
| Evaluation interval | Time between consecutive executions of a rule expression | An alert rule group evaluates every 30 seconds |
| Range window | Time span of data used to compute a single value | `rate(requests_total[5m])` uses samples from the last 5 minutes |
| Hold duration (`for`) | How long the condition must remain true before alerting | A rule must stay pending for at least 3 minutes |
| Routing and delivery delay | Time from alert firing to recipient receiving the notification | Alertmanager groups alerts and dispatches to the on-call channel |

These parameters do not substitute for one another. For instance, shortening the evaluation interval does not make an exporter emit metrics more frequently. Increasing the range window does not make new data arrive faster. Increasing `for` does not make measurements more accurate; it merely requires the condition to persist longer before alerting.

In pull-based systems like Prometheus, the scrape interval determines sample collection cadence. In push or event-based systems, consider emission cadence, flush/export intervals, and when the backend evaluates incoming data. Configuration names differ across platforms, so clarify which stage each interval controls.

## 2. How Sampling Intervals Affect Data Quality

### Time Resolution and Incident Visibility

Each sample records state at a single point in time. If an error begins and ends between two samples, the system may fail to observe it.

For example, suppose a probe runs every 60 seconds. A 10-second DNS outage happens right after one probe and recovers before the next. Both checks succeed, so the time series shows no incident. Increasing probe frequency raises the chance of catching short outages, though it cannot guarantee capturing every transient fluctuation.

For fast-changing signals, an overly long interval can:

- Miss brief but high-impact latency or error rate spikes.
- Allow averages to mask peak load.
- Delay on-call detection when an incident persists or spreads.
- Make it difficult to determine cause-and-effect order when signals only have a few data points.

For slow-changing signals, overly dense sampling mostly duplicates similar data. For instance, disk usage growing over hours rarely needs per-second collection. However, if volume growth can spike suddenly or remaining headroom is very small, sample more frequently or add predictive signals.

### Risk of Aliasing and Unrepresentative Sampling

If a signal varies periodically and the sampling schedule consistently hits the same phase, collected points can create a misleading picture of true state. For example, a periodic job spikes CPU for 20 seconds every minute. A probe that always runs right after the job finishes may never observe the peak load.

To mitigate this risk:

- Choose a sampling frequency fast enough relative to the duration of the phenomenon you want to detect.
- Place probes across multiple regions or vantage points when impact varies by network path.
- Consider adding jitter to synthetic checks so probes do not align synchronously at the exact same instant.
- Use histograms or distribution statistics to understand latency and peaks instead of keeping only averages.
- Cross-check metrics periodically against logs, traces, or business events when reconstructing specific incidents.

### Sampling Interval and Cost

More frequent sampling increases data points, endpoint calls, exporter load, network traffic, and storage costs. For metrics with many label dimensions, series volume scales steeply. Increasing frequency across millions of time series has a vastly larger impact than increasing frequency for a few critical signals.

Do not apply a single interval across all metrics. Group signals by purpose and rate of change:

| Signal Type | Starting Interval to Consider | Rationale and Notes |
|---|---|---|
| Core user journeys or critical endpoints | 10–30 seconds | Fast detection; control probe-induced load and set appropriate timeouts |
| Service request/error/latency metrics | 10–30 seconds | Supports trend analysis and SLI alerting; depends on load and metrics backend capacity |
| Relatively fast-changing infrastructure resources | 15–60 seconds | Tracks saturation, restarts, and resource degradation |
| Slowly changing capacity or platform state | 1–5 minutes | Usually sufficient to see trends; adjust if rapid growth can trigger sudden outages |
| Scheduled batch jobs or sync tasks | Aligned with job schedule and SLA | Measure data age, completion time, and schedule delay rather than scraping static values frequently |

These ranges are starting points for discussion, not universal standards. Final intervals must reflect how quickly an outage causes harm, SLOs, cost, and backend processing capacity.

## 3. How Rule Evaluation Intervals Affect Detection Time

### Rules Run on Their Own Cadence

The evaluation interval controls how often the system evaluates alert expressions. Suppose new data is scraped every 15 seconds, but the rule evaluates only every 60 seconds. A condition that begins right after an evaluation can wait nearly a full minute before being checked.

Conversely, if data is scraped every 60 seconds while the rule runs every 5 seconds, most evaluations re-read old samples. The system spends CPU executing repetitive queries without improving signal resolution.

Therefore, coordinate the two intervals:

- Evaluation intervals should generally not be dramatically faster than new data arrives, unless the expression evaluates state outside scraped metrics.
- Evaluation intervals must be short enough to meet target detection times.
- Critical and low-urgency rules can live in separate evaluation groups when supported by the platform.
- Monitor query execution time and ingestion lag; a short evaluation interval helps little if queries routinely take longer than the interval itself.

### Detection Latency Is Composed of Multiple Stages

The time from incident start to on-call notification depends on more than one configuration parameter. Roughly:

\[
T_{notify} \approx T_{wait\_sample} + T_{collect} + T_{wait\_evaluation} + T_{for} + T_{route}
\]

Where:

- `T_wait_sample`: wait time until the next successful sample.
- `T_collect`: time to scrape, transport, and ingest data into the backend.
- `T_wait_evaluation`: wait time until the next rule evaluation.
- `T_for`: hold duration if the rule configures `for`.
- `T_route`: time to group, route, and deliver the notification.

This is an estimation model for budgeting detection time, not an exact guarantee. Scrape failures, ingestion backlogs, slow queries, retries, maintenance windows, and notification channel delays can extend actual latency.

Some rule engines only confirm that `for` has elapsed on the next evaluation tick. That can add up to nearly one extra evaluation interval; in the model above, this waiting time is included with `T_for`.

Example: a probe runs every 30 seconds, the rule evaluates every 30 seconds, and `for: 2m`. If an outage starts right after a probe, the system may wait almost 30 seconds to capture a failing sample, wait up to another 30 seconds for evaluation, and hold the condition for roughly 2 minutes before firing. Routing delay adds on top of that. Total time before firing can approach 3 minutes, excluding notification delivery.

When an SLO requires 1-minute detection, configuring `for: 5m` clearly misses the target even with 5-second scrapes. Conversely, dropping `for` and scraping every second can cause alert flapping on harmless spikes. Design the entire timing chain around response goals.

### Faster Evaluation Does Not Create Accuracy by Itself

Short evaluation intervals help when data updates continuously, expressions need quick reactions, or rules evaluate system-wide state. However, fast evaluation cannot recover a sample missed during collection. If an outage lasts 5 seconds and probes run every minute, evaluating the rule every second still sees nothing unless a sample or event captured it.

On the other hand, with range queries like `rate(counter[5m])`, each evaluation looks back across the latest 5-minute window. If the rule runs every 30 seconds, consecutive windows overlap. The rule updates results every 30 seconds, yet still reflects data smoothed over 5 minutes.

## 4. Distinguishing Query Windows from `for` Hold Durations

Two parameters are frequently confused with sampling and evaluation intervals:

### Query Range Windows Determine Which Data Is Aggregated

For counters, `rate()` or `increase()` is normally computed over a range window to find the rate of change. Short windows react faster but are sensitive to sparse samples, delayed scrapes, or missed scrapes. Long windows yield smoother results but delay visibility into new shifts.

In Prometheus, a common rule-of-thumb starting point is a `rate()` window at least roughly four times the scrape interval so there are enough samples to tolerate occasional delayed or failed scrapes. This is a heuristic that should be verified against actual frequency, traffic volume, evaluation interval, and signal type. A 5-minute window is not automatically right for every counter.

For gauges such as queue depth, temperature, or open connections, instant queries can work for current values. If you need to detect sustained conditions or trends, use range aggregations such as `avg_over_time`, `max_over_time`, or `min_over_time` with clear intent.

### `for` Determines How Long a Condition Must Persist

In Prometheus alert rules, `for` requires the expression to stay true across evaluations for a given duration before transitioning from pending to firing. It filters out brief fluctuations at the cost of lengthening detection time.

Never use `for` to compensate for a poorly chosen query window. If an expression is noisy due to low traffic or missing samples, fix measurement design, denominators, range windows, and data-quality gates first. Adding a long `for` only hides the problem and delays urgent alerts.

| Parameter | Effect | Cost of Increasing Too Much |
|---|---|---|
| Scrape/sample interval | Collects state more or less frequently | Higher load and cost if too short; missed or aliased incidents if too long |
| Evaluation interval | Checks conditions more or less often | Higher query load with little benefit if faster than fresh data |
| Range window | Smooths or aggregates multiple samples | Dilutes recent changes and slows detection |
| `for` duration | Requires sustained violation before firing | Short or emerging incidents are detected late or never page |

## 5. Missing, Stale, and Out-of-Sync Data

### No Data Does Not Mean Zero

This is a common design mistake. If no error-rate samples arrive, the system cannot conclude the error rate is 0%. Similarly, missing queue depth samples do not mean the queue is empty.

Distinguish clearly:

- **Zero value:** the source was measured and actually reported 0.
- **No samples:** no data yet, series not initialized, or series marked stale.
- **Scrape failure:** the collector could not fetch data from the target.
- **Late data:** samples carry old timestamps or experienced transport/ingestion delays.
- **Source down:** the application or exporter stopped emitting data.

Do not automatically replace all missing values with 0. Apply default values only when the data contract explicitly defines missing samples as equivalent to zero events. Otherwise, create dedicated signals for data quality or collection health.

### Monitoring Collection Health

In Prometheus, useful built-in signals include:

- `up`: indicates whether the most recent target scrape succeeded (`1`) or failed (`0`).
- `scrape_duration_seconds`: time spent scraping the target.
- `scrape_samples_scraped`: number of samples retrieved from the target during the scrape.
- `scrape_samples_post_metric_relabeling`: samples remaining after metric relabeling.

These signals help separate a quiet service from a broken collection pipeline. Also watch for targets vanishing from service discovery, because once the `up` series disappears, a rule checking `up == 0` will not detect the missing target.

For instance, define two separate rules: one firing on `up == 0` for scrape failures, and another checking absence over a time window to detect targets missing from observation. Tailor exact syntax and labels to your job layout and service discovery setup.

### Timestamps, Clock Skew, and Ingestion Lag

When sources assign timestamps themselves, clocks across applications, collectors, and backends must be synchronized. Clock skew can make samples appear to come from the future or distant past, breaking time-window queries. For event-based telemetry, distinguish event occurrence time from backend ingestion time.

Verify the following:

- Node and collector clocks are synchronized via a reliable time service.
- Lag between event timestamps and ingestion timestamps is not spiking abnormally.
- Duplicate, out-of-order, or late samples do not exceed storage limits.
- Exporters are not timing out or dropping connections periodically.
- Pipelines do not suffer queue backlogs delaying data past rule evaluation times.

If a system looks only at ingestion timestamps without preserving event timestamps, on-call engineers can mistake delayed old data for a brand-new outage. Conversely, if data arrives late, rules may evaluate incomplete windows.

## 6. Choosing Intervals Based on Service Goals

No single set of intervals fits every service. Start from how long users can tolerate an issue before serious harm occurs, then budget time across collection, evaluation, hold duration, and routing.

### Questions to Answer

1. How quickly can an outage cause meaningful impact?
2. Do target failures usually last seconds, minutes, or hours?
3. Does the metric change continuously or only on batch schedules?
4. Is a single sample trustworthy or must multiple samples be aggregated?
5. How much detection delay do the SLO and error budget allow?
6. How many targets and time series will be affected by higher frequencies?
7. How much time does the on-call team need to verify and act?

### Example Choices

| Scenario | Design to Consider | Rationale |
|---|---|---|
| Widespread login failure | Synthetic checks every 15–30s; rule evaluation 15–30s; short window and short `for` | Requires rapid detection; confirm from multiple regions to avoid single-probe noise |
| Rising API error rate | Scrape metrics every 15–30s; `rate()` over a few minutes; rule evaluation 30s; `for` scaled to impact | Needs enough samples to stabilize ratios while updating steadily |
| Gradual disk growth | Scrape every 30–60s or every few minutes; use trend and projected time-to-full | Needs lead time before saturation, not per-second reaction |
| Hourly sync job | Record completion time, data age, and deadline; evaluate on a cadence matching job SLA | Resource metrics do not tell whether data updated on time |
| Event processing queue | Collect queue depth and message age frequently; evaluate message age alongside consumption rate | Large queue depth can be normal during bursts; message age shows how far behind processing is |

These examples are starting configurations for testing. Measure real detection times during drills and compare them against targets.

## 7. Prometheus Configuration Example

Suppose the `checkout` service monitors its HTTP 5xx error ratio. An illustrative configuration:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets: ["checkout-metrics:9090"]

rule_files:
  - "checkout-alerts.yml"
```

The alert rule might look like:

```yaml
groups:
  - name: checkout-service
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Checkout error ratio exceeded 5%"
          description: "Check checkout SLI and traces by dependency."
```

In this example:

- Metrics are scraped every 15 seconds.
- Rules evaluate every 30 seconds.
- `rate(...[5m])` computes counter growth over the latest 5-minute window.
- `for: 3m` requires the condition to remain true before firing.
- Labels and annotations provide context for routing and responders.

Because both the 5-minute window and `for: 3m` smooth or delay response, this setup suits sustained breaches better than failures needing detection within tens of seconds. Zero-traffic and missing-metric cases must also be handled explicitly; a ratio expression alone cannot prove health when there are no requests.

You can add a rule to monitor scrape quality:

```yaml
      - alert: CheckoutMetricsScrapeFailed
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: ticket
          service: checkout
        annotations:
          summary: "Failed to scrape checkout metrics"
          description: "Check target, exporter, network, and scrape configuration."
```

This rule reports metric collection status. It does not prove users cannot reach checkout. If targets drop completely from service discovery, add series-absence checks matching the target label model.

## 8. Stabilizing Alerts Without Hiding Incidents

Intervals and windows must work alongside alert stabilization techniques:

- **Smoothing:** use rates or windowed statistics to reduce random noise; avoid windows so long they hide actionable degradation.
- **`for`:** filter transient violations; choose durations aligned with urgency and user tolerance.
- **Hysteresis:** use a different recovery threshold than the trigger threshold if supported, avoiding alert flapping around a boundary.
- **Grouping:** bundle related alerts so responders get one contextual notification.
- **Inhibition:** suppress secondary alerts when a root-cause or higher-level outage alert is firing, while preserving useful context.
- **No-data alerts:** alert when a pipeline or target stops sending data rather than interpreting silence as healthy.

Do not lengthen `for` solely to cut notification counts without measuring detection time. If a critical alert takes 10 minutes to fire while users have been impacted since minute one, that is an alert quality defect.

## 9. Testing Intervals and Data Quality

Before releasing a rule, test at least these scenarios:

1. **Sustained incident:** condition stays violated; measure time from start to firing and notification delivery.
2. **Brief spike:** fault occurs between two scrapes; confirm whether skipping it is intentional or frequency must increase.
3. **Dropped samples:** scrape timeout or brief exporter pause; verify `rate`, range queries, and `for` behave as expected.
4. **Target disappearance:** service discovery drops a target or collector stops receiving series; confirm no-data rules trigger.
5. **Low or zero traffic:** error ratio lacks a denominator; verify the rule neither falsely reports healthy nor fires false alerts.
6. **Late-arriving data:** introduce ingestion lag or skewed timestamps; check whether rules evaluate incomplete data.
7. **Load surge:** measure query duration and evaluation delay as series cardinality grows.
8. **Recovery:** condition returns to normal; verify alerts resolve cleanly without flapping.

Record key metrics at minimum: expected vs. actual intervals, scrape success rate, ingestion lag, rule runtime, evaluation error count, detection time, notification delivery time, and number of duplicate or flapping alerts.

Useful Prometheus metrics for observing the pipeline include `up`, `scrape_duration_seconds`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, plus rule evaluation duration and error metrics exposed by your Prometheus version. Verify exact metric names available in your running version and configuration.

## 10. Interval Selection Checklist

Before finalizing configuration, verify:

- [ ] Sampling intervals match the duration of incidents that must be detected.
- [ ] Evaluation intervals meet detection targets without wastefully outpacing fresh data.
- [ ] Query windows contain enough samples, use the right functions, and do not unduly delay response.
- [ ] `for` durations align with severity and user tolerance.
- [ ] Zero values are distinguished from missing data and scrape failures.
- [ ] Alerts exist when targets vanish from collection or telemetry pipelines stall.
- [ ] Load, cardinality, storage cost, and query execution times have been checked.
- [ ] Short spikes, dropped samples, late data, and recovery have been tested.
- [ ] Recipients can tell whether an alert reflects service health or measurement quality.

## 11. Practice Exercise

Pick a signal currently used to alert on a critical service—such as API error rate, p95 latency, queue age, CPU, or synthetic check results. Complete these steps:

1. Record the current sampling/collection interval, evaluation interval, query window, and `for` duration.
2. Describe a brief incident that the current setup could miss.
3. Estimate the delay from incident start until the alert fires and reaches the on-call team.
4. Propose an alternative configuration and explain its trade-offs across resolution, latency, noise, and cost.
5. Simulate a failed scrape, a disappearing target, and a zero-traffic period. Verify each case is interpreted properly.
6. Document test outcomes and finalize configuration choices with the rule owner.

A sound configuration enables responders to detect issues early enough to act, preserves trustworthy evidence, and warns when observability telemetry itself is degraded. When selecting intervals, always evaluate the full path from signal emission to notification delivery.
