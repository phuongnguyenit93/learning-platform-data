# Expressing Alert Conditions with PromQL

In `DEVOPS_ALERTING_STRATEGY`, PromQL is the language used to turn metrics into actionable signals. A good alert must answer three questions: which condition is violated, within what scope is it violated, and is the signal reliable enough to wake the on-call engineer. Writing an expression that merely compares a metric to a number is usually not enough. Designers must understand Prometheus data types, label aggregation, time windows, data latency, SLO impact, and behavior when samples are missing.

This lesson walks through building alert conditions with PromQL from raw metrics to complete rules, covering static thresholds, error ratios, histogram latency, SLO burn rates, missing data, vector matching, pending durations, and testing. Metric names and thresholds in the examples are illustrative; replace them with your service's verified instrumentation, SLOs, and baselines.

## 1. From Operational Question to PromQL Expression

Before writing a query, express the condition in operational terms:

1. **Symptom:** what is degrading—for example, failed request ratio, p99 latency, backlog, or resource consumption?
2. **Scope:** do we need visibility by service, cluster, region, endpoint, or a specific instance?
3. **Window:** should the signal reflect the last few minutes, one hour, or multiple windows to gauge urgency?
4. **Threshold:** what value violates the SLO target or tested limits?
5. **Confirmation condition:** how long must it persist, and is a minimum request volume or a secondary signal required?
6. **Action:** which dashboard, runbook, dependency, or change will the recipient inspect or execute?

For example, "the API is throwing many errors" is too broad. It can be made concrete: "In production, the HTTP 5xx ratio of the checkout service exceeds 2% for 10 minutes, with sufficient traffic to be conclusive; the alert routes to the checkout team and links to the SLO dashboard." From this description, you can then select the metrics, labels, window, and threshold.

A rule should not page solely because an internal metric is high without proving user impact or risk. Treat resource signals as early warnings or ticket alerts unless there is a clear link to SLOs, headroom, or imminent service outage.

## 2. Understanding PromQL Data Types and Results

PromQL has four basic data types:

| Type | Meaning | Example |
|---|---|---|
| Scalar | A single number | `0.95` |
| String | A string | Rarely used in alert expressions |
| Instant vector | Set of series each with one sample near evaluation time | `up`, `rate(http_requests_total[5m])` |
| Range vector | Samples over a time range for each series | `http_requests_total[5m]` |

Typical alert rules require an expression that returns an instant vector. Each element in the vector can generate an alert instance with its corresponding label set. If the expression returns multiple elements per pod or instance, the rule can generate multiple alerts. If the goal is a service-level alert, aggregate finer dimensions before comparing against a threshold.

### 2.1. Comparison and filtering

Comparison operators such as `>`, `>=`, `<`, `<=`, `==`, and `!=` filter vectors by default. Elements that satisfy the condition are kept with their original sample values; elements that do not are dropped. This behavior is useful for alert rules:

~~~promql
service_queue_depth > 1000
~~~

Only series with a queue depth greater than 1000 are returned. The `bool` modifier changes a comparison to return `0` or `1` instead of filtering:

~~~promql
service_queue_depth > bool 1000
~~~

The second expression still returns series with a value of `0`. In an alert rule, a vector element with value `0` is still a present element and can create an alert instance. Therefore, do not add `bool` out of habit when the goal is to alert only on series exceeding the threshold.

### 2.2. Operations between vectors

Arithmetic operations between two instant vectors match elements by labels. By default, operations require matching label sets; use `on(...)` or `ignoring(...)` when you need to specify matching dimensions explicitly. Set operators `and`, `or`, and `unless` also rely on label matching rules.

For example, when calculating an error ratio:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
~~~

Both sides must have the same output label set so division matches each cluster and service correctly. If one side aggregates by `service` and the other by `service` and `region`, the results may fail to match or produce unexpected output. Defining output labels for each query branch upfront helps avoid this mistake.

## 3. Selecting Metrics and Time Windows

Metrics must reflect the exact quantity the on-call engineer needs to evaluate:

| Question | Commonly used metric | Notes |
|---|---|---|
| How many requests are failing? | Request counter by status/result code | Use `rate` or `increase` for counters. |
| What is user latency? | Histogram buckets or native histograms | Choose a percentile or ratio of requests exceeding a threshold. |
| Is a queue backing up? | Queue depth, oldest message age, enqueue/dequeue rate | Message age usually reflects impact better than count alone. |
| Are resources saturated? | CPU, memory working set, disk I/O, network | Compare against requests/limits and remaining headroom. |
| Is the component still scraped? | `up` and discovery/target metrics | Distinguish scrape failures from applications not emitting metrics. |

### 3.1. Counters, gauges, and histograms

- **Counters** only increase or reset when a process restarts. Use `rate(counter[window])` to estimate per-second growth rate; use `increase(counter[window])` to estimate total increase over the window.
- **Gauges** can increase or decrease, such as queue depth, open connections, or memory in use. Use them directly or with functions like `avg_over_time`, `max_over_time`, or `min_over_time`.
- **Histograms** store observation distributions across buckets (classic histograms) or native histogram structures. Use `histogram_quantile` or appropriate calculations to derive percentiles or the ratio of observations exceeding a threshold.

Do not apply `rate` to gauges. For counters, place `rate` before aggregation so Prometheus handles per-series resets properly:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
~~~

Avoid summing counters before taking `rate`, because a reset on one instance can distort the total rate. Choose a rate window long enough to capture multiple scrape samples; overly short windows are noisy or lack sufficient data points.

### 3.2. Choosing the window

Short windows react quickly but are sensitive to noise, scrape delays, and low traffic. Long windows are more stable but can mask a short burst of errors. The window should match the scrape interval, evaluation interval, traffic rate, and detection goal.

If scraping runs every 30 seconds, a 1-minute window has very few samples and may not yield a reliable rate. For operational alerts, a 5-minute window is often a starting point to test, not a universal rule. Test under low traffic, bursts, and target restarts.

Do not use a single long window for every severity level. You can combine a short window to detect rapidly escalating incidents with a long window to confirm a sustained trend.

## 4. Writing Threshold Conditions for Common Metrics

### 4.1. Request error ratio

Suppose an application exposes the counter `http_requests_total` with labels `service`, `cluster`, and `code`. The 5xx error ratio by service is:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
> 0.02
~~~

The expression returns services whose error ratio exceeds 2% over the 5-minute window. Percentages are expressed as ratios, so `0.02` corresponds to 2%. Agree on which codes count as errors under the SLI; for instance, some 4xx codes caused by invalid user input may not belong in the error budget.

Ratios at very low traffic can fluctuate sharply. You can add a request-volume guard:

~~~promql
(
  sum by (cluster, service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (cluster, service) (
    rate(http_requests_total[5m])
  )
  > 0.02
)
and on (cluster, service)
(
  sum by (cluster, service) (
    rate(http_requests_total[5m])
  ) > 1
)
~~~

The second condition requires total traffic above 1 request/second. This is only an example of a minimum-volume guard; low-traffic services or strict detection requirements may need a different evaluation method. Do not suppress incidents simply due to low traffic if even a single failed request causes severe impact.

### 4.2. Latency from histograms

With a classic histogram exposing `http_request_duration_seconds_bucket` and label `le`, the 99th percentile by cluster and service is:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, cluster, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
> 1
~~~

This alerts when the estimated p99 exceeds 1 second. Retain the `le` label when aggregating buckets; dropping `le` discards the distribution information. Buckets need adequate resolution around the SLO threshold. For native histograms, syntax and support depend on the Prometheus version and instrumentation setup.

Percentiles can be unstable when observation counts are low. For an SLO defined as "95% of requests under 300 ms," a more direct approach is measuring the ratio of observations exceeding the bound:

~~~promql
1 -
(
  sum by (cluster, service) (
    rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (cluster, service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
> 0.05
~~~

This estimates the proportion of requests slower than 300 ms and alerts when that proportion exceeds 5%. Use this only when the `le="0.3"` bucket exists and count/bucket metrics are emitted consistently. If the SLO threshold does not align with a bucket boundary, you may need to adjust instrumentation or use an appropriate calculation method.

### 4.3. CPU, memory, and queues

Example CPU usage by workload:

~~~promql
sum by (cluster, namespace, pod) (
  rate(container_cpu_usage_seconds_total{container!="", image!=""}[5m])
)
/
sum by (cluster, namespace, pod) (
  kube_pod_container_resource_requests{resource="cpu", unit="core"}
)
> 0.85
~~~

This illustrates CPU usage exceeding 85% of requests. Metric names and labels from kube-state-metrics/cAdvisor depend on version; many environments aggregate by container or use normalized workload-level metrics. Verify units and avoid double-counting requests across containers. High CPU alone is usually a capacity alert; page only when tied to latency, errors, or imminent loss of service capacity.

Example queue age:

~~~promql
max by (cluster, service, queue) (
  queue_oldest_message_age_seconds
)
> 300
~~~

This alerts when the oldest message has waited more than 5 minutes. Message age usually maps directly to the processing delay experienced by users or downstream systems. Clarify whether the metric is emitted when the queue is empty; if no series is emitted when empty, do not assume a missing value means `0`.

## 5. Expressing SLOs with Error Ratios and Burn Rates

Availability SLOs typically define an allowable error ratio. If the success target is 99.9%, the allowable error ratio is 0.1%, or 0.001. Burn rate indicates how fast the error budget is being consumed relative to the sustainable rate over the full SLO window:

\[
\text{burn rate} =
\frac{\text{error ratio observed}}{1-\text{SLO target}}
\]

With a 99.9% SLO, an observed error ratio of 1.44% corresponds to a 14.4x burn rate. If this rate continues, the error budget will be exhausted much faster than planned.

### 5.1. Multi-window, multi-burn-rate

Do not page solely because the burn rate spikes over a very short window. A common pattern requires both a long window and a short window to exceed the threshold, catching severe incidents quickly while avoiding reactions to brief noise spikes. The example below illustrates a 14.4 burn rate threshold for a 99.9% SLO, corresponding to an error ratio of `0.0144`:

~~~promql
(
  sum by (cluster, service) (
    rate(http_requests_total{code=~"5.."}[1h])
  )
  /
  sum by (cluster, service) (
    rate(http_requests_total[1h])
  )
  > 0.0144
)
and on (cluster, service)
(
  sum by (cluster, service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (cluster, service) (
    rate(http_requests_total[5m])
  )
  > 0.0144
)
~~~

The thresholds and windows in this example are illustrative choices. In practice, design multiple tiers: fast page when budget burns rapidly, and ticket or tracking alert when burn rate is lower but sustained. Choose windows based on the SLO period, on-call response time, and error budget policy.

Both branches of `and on (cluster, service)` must return the same identifying labels. If one branch retains an extra `region` or `route` label, matching may not behave as expected. Use the same aggregation labels for both numerator and denominator in each window.

### 5.2. Do not confuse burn rate with error ratio

Error ratio is the fraction of failing requests within the measured window. Burn rate is the error ratio divided by the SLO's allowed error ratio. A 0.5% error ratio represents a 5x burn rate for a 99.9% SLO, but only 1x for a 99.5% SLO. Therefore, the same raw metric may require different alert thresholds depending on each service's target.

## 6. Handling Missing Data, Zeroes, and Unscrapeable Targets

In Prometheus, having no series is not the same as having a series with value `0`. This is a frequent source of bugs in alert rules.

| State | Meaning | How to handle |
|---|---|---|
| Value equals 0 | Series exists and sample reports value 0 | May indicate healthy state, e.g., zero failed requests. |
| No series | Metric never existed, was dropped, was not scraped, or has no data in window | Verify discovery, instrumentation, and emission conditions. |
| `up = 0` | Prometheus knows the target, but the last scrape failed | Alert on scrape/target separately; check network, endpoint, and exporter. |
| Missing `up` series | Target is absent from service discovery or filtered out | Check discovery and scrape config; `up == 0` will not catch this. |
| Query returns `NaN`/`Inf` | Undefined calculation, such as division by 0 | Guard denominators and handle missing-data cases explicitly. |

Example alert for target scrape failure:

~~~promql
up{job="checkout-api"} == 0
~~~

This expression only catches targets that are still discovered but fail to scrape. To detect when no series exist at all for a job, you can use:

~~~promql
absent(up{job="checkout-api"})
~~~

`absent` returns a synthetic series when the selector returns no elements. If you need to detect a metric not appearing over a period of time, consider `absent_over_time(metric_name[10m])` and verify support in your Prometheus version. Selectors must be specific enough to avoid alerting when a job has not been deployed yet or intentionally has no targets.

Do not blindly apply `or vector(0)` to turn every missing-data case into `0`. That can mask instrumentation failures or scrape outages. Only supply a default value when the metric's semantics allow it and a separate condition monitors missing data.

## 7. Using `for`, `keep_firing_for`, and Evaluation Interval

In an alerting rule, `for` defines how long a condition must hold continuously before the alert transitions from `pending` to `firing`. The `pending` state is tied to the alert's identity—the label set of the resulting element. If labels change between evaluations, a new instance may restart `pending` from zero.

Example:

~~~yaml
groups:
  - name: checkout-slo
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{service="checkout", code=~"5.."}[5m])
          )
          /
          sum by (cluster, service) (
            rate(http_requests_total{service="checkout"}[5m])
          )
          > 0.02
        for: 10m
        keep_firing_for: 5m
        labels:
          severity: page
          team: commerce
        annotations:
          summary: "Checkout error ratio exceeds threshold"
          description: "Error ratio has exceeded 2% for 10 minutes."
          runbook_url: "https://runbooks.example.invalid/checkout/errors"
~~~

This illustrative rule evaluates every 30 seconds, requires the error ratio to stay above 2% continuously for 10 minutes before firing, and keeps the alert firing for up to 5 additional minutes after the condition clears. `keep_firing_for` is useful to avoid rapid resolve/firing cycles when signals flap or data arrives late; it does not replace `for` and should not be set so long that it hides actual recovery. Support for `keep_firing_for` depends on the Prometheus version.

Evaluation interval determines how often rules are evaluated; scrape interval determines how often Prometheus collects samples. Together with the rate window and `for`, they determine detection latency. If a rule group runs slowly or fails evaluation, state transitions can differ from expectations. Monitor rule evaluation duration, missed iterations, and evaluation errors.

## 8. Standardizing Output Labels and Vector Matching

Alert output labels must be sufficient to distinguish incident scope and handle routing, without carrying unnecessary high-churn dimensions. Before writing a rule, decide the alert level clearly:

- Service level: typically group by `cluster`, `environment`, and `service`.
- Region level: retain `region` when each region is an independent failure domain.
- Dependency level: retain `dependency` or `component` if each dependency has its own owning team and runbook.
- Instance level: retain `instance`/`pod` when action specifically targets that instance.

For operations between vectors, use `on(...)` to match on selected identifying labels or `ignoring(...)` to omit unnecessary dimensions. Example:

~~~promql
service_errors
/
on (cluster, service)
service_requests
~~~

Division matches the two vectors on `cluster` and `service`. If either side has multiple series for the same `cluster`/`service` due to extra labels, aggregate first to avoid many-to-many matching errors or undefined results. Do not add `group_left`/`group_right` merely to force a query to run; explicitly verify the one-to-many relationship and which labels should be preserved.

Preserve labels needed for routing, `group_by`, and inhibition. If an alert rule drops `service` or `cluster`, Alertmanager may fail to route correctly or fail to apply inhibition within the same scope. Conversely, adding unnecessary pod UIDs or request IDs increases alert instances and breaks deduplication.

## 9. Organizing Rules and Actionable Annotations

A complete rule typically includes:

- Stable alert name describing the condition.
- Expression returning the right scope and labels.
- `for` suited to noise level and urgency.
- `severity` and `team` following a unified schema.
- Concise `summary` stating symptom and scope.
- `description` explaining current values or thresholds, if available.
- `runbook_url` and related dashboard links.

Example rule for queue backlog:

~~~yaml
groups:
  - name: worker-capacity
    rules:
      - alert: WorkerQueueAgeHigh
        expr: |
          max by (cluster, service, queue) (
            queue_oldest_message_age_seconds
          ) > 300
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Queue message age exceeds 5 minutes"
          description: "Check consumer throughput, dependencies, and backlog for {{ $labels.queue }}."
          runbook_url: "https://runbooks.example.invalid/worker/queue-age"
~~~

This example retains `queue` because that is the scope to investigate. If thousands of ephemeral queues are created per request or tenant, revisit the metric schema and alerting granularity before using this rule. Replace the `team` label in the example with the actual owning team.

## 10. Testing Expressions and Alert Rules

Do not ship a rule to production solely because the query runs in the Prometheus UI. Test edge cases, output labels, state transition timings, and missing-data behavior.

### 10.1. Syntax and rule validation

Use `promtool` to validate configuration:

~~~bash
promtool check rules alert-rules.yml
~~~

This checks syntax and rule file structure. It does not prove thresholds match the SLO or that alerts will not be noisy.

### 10.2. Testing state transitions with sample series

Prometheus supports `promtool test rules` using test files describing input sample series and expected alert firing times. Skeleton example:

~~~yaml
rule_files:
  - alert-rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{cluster="prod-a",service="checkout",code="200"}'
        values: '0+100x15'
      - series: 'http_requests_total{cluster="prod-a",service="checkout",code="500"}'
        values: '0+5x15'
    alert_rule_test:
      - eval_time: 12m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              cluster: prod-a
              service: checkout
              severity: page
              team: commerce
~~~

This is an illustrative skeleton; sample series, rates, thresholds, `for`, and labels must match the real rules. Validate test file syntax with the corresponding `promtool` version. For alert rules with dynamic annotations, also assert expected annotations when needed. Add test cases for below-threshold ratios, low traffic, counter resets, missing series, label changes, and flapping data.

### 10.3. Required test matrix

| Case | Expected outcome |
|---|---|
| Metric exceeds threshold continuously for `for` | Alert transitions to `firing` at the right time. |
| Metric exceeds threshold shorter than `for` | Alert does not fire. |
| Metric returns to normal | Pending alert is canceled or firing alert resolves per policy. |
| Counter reset after restart | `rate` still reflects a reasonable increase rate. |
| Zero denominator or missing series | No invalid results; clear no-data behavior. |
| One pod fails while overall service is healthy | Appropriate instance alert, no unintended service-level page. |
| Multiple pods fail together | Aggregation and grouping produce the right alert scope. |
| Missing or wrong `service`/`cluster` label | Test catches routing or inhibition failure. |
| Scrape failure or missing target | Separate telemetry alert triggers properly. |
| Sudden traffic burst | Alert distinguishes valid bursts from SLO degradation. |

## 11. Workflow from Metric to Actionable Alert

~~~mermaid
flowchart TD
    A[Identify user impact and SLO] --> B[Choose metric and data type]
    B --> C[Select window, aggregation, and labels]
    C --> D[Write PromQL expression]
    D --> E[Verify output vector and no-data]
    E --> F[Set threshold, for, and keep_firing_for]
    F --> G[Add severity, team, summary, and runbook]
    G --> H[Promtool check and test rules]
    H --> I[Test staging/canary and verify route]
    I --> J[Monitor false positives, detection delay, and SLO]
    J --> K[Calibrate from operational evidence]
~~~

Checklist before merging a rule:

- [ ] Alert condition maps to a meaningful symptom, SLO, or capacity limit.
- [ ] Metric matches counter, gauge, or histogram type; appropriate PromQL functions are used.
- [ ] Counters apply `rate` before aggregation.
- [ ] Numerator and denominator share the same label scope and units.
- [ ] Rate window has enough samples and fits scrape/evaluation intervals.
- [ ] Thresholds and traffic guards are justified by SLOs or baselines.
- [ ] Zero, no series, `NaN`, and scrape failure are handled distinctly.
- [ ] Output labels are stable and free of unnecessary dynamic values.
- [ ] `for` and `keep_firing_for` fit noise characteristics and urgency.
- [ ] Alert has `severity`, `team`, `summary`, `description`, and runbook.
- [ ] `promtool check rules` and `promtool test rules` pass.
- [ ] Routing, grouping, inhibition, and notifications are tested on staging/canary.

Good PromQL turns observability data into signals with clear semantics. When expressions match metric types, aggregate at the right scope, handle missing data, and are tested against realistic scenarios, alerts help on-call engineers spot issues early and choose actions aligned with service health and SLOs.
