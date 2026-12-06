# Alerting on Tail Latency and Requests Exceeding Target

In service reliability operations, average latency rarely reflects the experience of users waiting the longest. An API with an 80 ms average response time can still cause a slice of requests to take several seconds due to queueing, resource contention, or slow dependencies. This lesson belongs to the **Services and APIs** chapter of the **DEVOPS_ALERTING_STRATEGY** module — designing actionable operational alerts based on service health, SLOs, and user impact.

The goal is to build alerts that detect the tail of the latency distribution and the ratio of requests exceeding target, then turn that signal into notifications routed to the right on-call team with context and clear remediation steps.

After this lesson, operators will be able to:

- Explain why p95/p99 and the slow-request ratio are more useful than mean latency when evaluating tail behavior.
- Define latency SLIs/SLOs based on requests meeting a time threshold.
- Write histogram queries to track percentiles, counts, and ratios of requests exceeding target.
- Design error-budget burn-rate alerts with short and long windows to reduce noise.
- Group, inhibit, and route alerts to the responsible team.
- Write runbooks and test the entire alerting pipeline.

## 1. Understanding Tail Latency

Latency is the time from when a service receives a request until it completes the response at an agreed measurement point. Latency distributions are typically skewed: most requests finish quickly, while a small group takes much longer. The slow group at the far end of the distribution is called **tail latency**.

Common metrics:

| Metric | Meaning | Usage |
|---|---|---|
| Mean (average) | Total time divided by request count | Tracks general trends; easily masked by skewed distributions |
| p50 | 50% of requests have latency at or below this value | Represents typical experience |
| p95 | 95% of requests are at or below this value | Detects a noticeably slower user segment |
| p99 | 99% of requests are at or below this value | Tracks the deep tail and rare but severe slowdowns |
| Exceedance ratio | Requests slower than threshold divided by total valid requests | Directly measures violation of a latency target |

For example: p50 is 90 ms, p95 is 240 ms, but p99 is 1.8 s. Mean or p50 may look fine while some users wait nearly two seconds. If a request fans out to multiple downstream services, a single slow branch can delay the entire transaction. With 10 independent branches, each having a 1% chance of exceeding its p99, the probability that at least one branch exceeds it is roughly 1 - 0.99^10 = 9.6%. This is an illustrative example; in reality branches may depend on and correlate with one another.

Common causes of tail latency include:

- Growing queues when incoming traffic approaches or exceeds processing capacity.
- Certain database queries scanning large amounts of data or waiting on locks.
- Contention on CPU, memory, garbage collection, thread pools, or connection pools.
- Slow downstream dependencies, timeouts, or repeated retries.
- Cache misses, cold starts, DNS, TLS, or network fluctuations.
- A specific tenant, endpoint, or operation type with distinct load characteristics.

Percentiles tell you **what is happening**, but usually do not tell you **how many requests are affected**. Operational alerts should therefore combine percentiles with the ratio of requests exceeding target and SLOs.

## 2. Turning Latency Targets into SLIs/SLOs

A latency SLO must define three elements clearly:

1. **Eligible requests:** for example, valid HTTP requests to the public API, excluding health checks and test traffic.
2. **Time threshold:** for example, a request is considered good if it completes in at most 300 ms.
3. **Target and evaluation window:** for example, at least 99% of valid requests meet the threshold over a 30-day window.

In this example:

- Good SLI = requests completing within 300 ms or faster / total valid requests.
- SLO = good SLI is at least 99% over 30 days.
- Error budget = 1% of requests allowed to exceed the threshold during that window.
- Slow request ratio = 1 - good SLI.
- Burn rate = slow request ratio / maximum allowed violation ratio.

If the slow request ratio in a window is 5%, the burn rate is 5% / 1% = 5. This means the service is consuming its error budget 5 times faster than the SLO allows.

The SLI definition must match how the product measures user experience. If fast-failing requests count as good in the latency SLI, track an availability or error-rate SLI separately. If the product SLO requires a request to be both successful and timely, the numerator must include only requests that succeeded and finished within the threshold. Avoid changing the denominator across dashboards, alert rules, and SLO reports.

Set SLOs by meaningful endpoint groups or operation types from a user's perspective. Do not lump a low-priority lookup API together with a checkout payment operation that has different latency needs if combining them masks impact. Use normalized routes like `/orders/{id}` rather than URLs containing actual IDs.

## 3. Collecting Histograms and Measuring the Tail

Histograms record observation counts across latency buckets. With classic Prometheus histograms, metrics typically take the form:

- **http_server_request_duration_seconds_bucket**: cumulative counters by bucket upper bound `le`.
- **http_server_request_duration_seconds_count**: total observed requests.
- **http_server_request_duration_seconds_sum**: total duration of requests, useful for calculating averages.

Configure buckets with enough granularity around key SLO thresholds. If the target is 300 ms, the histogram must include a `le="0.3"` bucket; without an exact boundary bucket, the ratio of requests meeting the target cannot be calculated accurately from classic histograms. Example buckets might be 0.05, 0.1, 0.2, 0.3, 0.5, 1, and 2 seconds, depending on the actual distribution.

Attach low-cardinality labels that aid scoping, such as `service`, `route`, `method`, or `region` when genuinely needed. `route` must be a normalized path template. Do not put `user_id`, `request_id`, `trace_id`, dynamic URLs, or error messages into metric labels; those create high cardinality and strain monitoring resources. Use traces or logs to investigate individual requests.

### Querying p99

The following example calculates p99 per service and route, aggregating histogram data across instances before computing the percentile:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service, route) (
    rate(http_server_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Preserve the `le` label in `sum by` because `histogram_quantile` requires bucket boundaries. Never compute p99 per pod and average those p99 values; averaging percentiles does not represent the percentile of total traffic. Always aggregate buckets first, then compute the quantile.

### Querying the Ratio of Requests Exceeding 300 ms

With bucket `le="0.3"` configured, the slow-request ratio over 5 minutes can be computed as:

~~~promql
1 -
(
  sum by (service, route) (
    rate(http_server_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service, route) (
    rate(http_server_request_duration_seconds_count[5m])
  )
)
~~~

Because buckets are cumulative counters, `le="0.3"` represents requests taking 300 ms or less. Subtracting that fraction from 1 gives the ratio of requests exceeding the threshold. The calculation uses identical `service` and `route` labels in numerator and denominator to avoid mismatching time series.

You can also compute the slow-request rate per second by subtracting the within-bucket rate from the total request rate. Ratios show relative violation; absolute rates show the volume of affected users. Both metrics complement each other, especially on low-traffic endpoints.

The queries above illustrate classic Prometheus histograms. If your system uses native histograms or OpenTelemetry naming conventions, adapt syntax to your actual data types and pipeline; never copy queries verbatim without verifying metric existence and confirming units are in seconds.

## 4. Designing Alert Conditions

Do not send a page alert just because one p99 sample spiked. Identify which signals indicate users are impacted or the error budget is draining fast.

A practical design usually has two layers:

- **SLO/burn-rate alerts:** detect when the ratio of requests exceeding target is draining the error budget rapidly. This is the primary signal for determining urgency.
- **Percentile alerts:** detect sustained increases in p95/p99, helping operators spot anomalies and investigate root causes. These can be set to warning severity if there is not yet evidence of significant SLO violation.

### Sustained p99 Alert

Example: a warning alert when p99 exceeds 800 ms continuously for 10 minutes and minimum traffic exceeds 1 request/second on that route.

~~~yaml
groups:
  - name: service-tail-latency
    rules:
      - alert: ServiceTailLatencyHigh
        expr: |
          histogram_quantile(
            0.99,
            sum by (le, service, route) (
              rate(http_server_request_duration_seconds_bucket[5m])
            )
          ) > 0.8
          and on (service, route)
          (
            sum by (service, route) (
              rate(http_server_request_duration_seconds_count[5m])
            ) > 1
          )
        for: 10m
        labels:
          severity: warning
          alert_family: latency
          team: service-owner
        annotations:
          summary: "High p99 latency on {{ $labels.service }} / {{ $labels.route }}"
          description: "p99 exceeded 800 ms for at least 10 minutes; check the latency dashboard and runbook."
          runbook_url: "REPLACE_WITH_RUNBOOK_URL"
~~~

The 800 ms threshold here is an illustrative diagnostic threshold, higher than the 300 ms target in the SLO example. The service team must calibrate it to baselines, endpoint types, impact, and sample counts. The minimum-traffic guard avoids unstable percentile alerts when only a few requests occur. If a route has low traffic yet every request is critical, design a dedicated signal based on violation counts or business events rather than mechanically enforcing a 1 request/second floor.

### Multi-Window Burn-Rate Alerts

Burn-rate alerts compare the slow-request ratio against the violation budget. With a 99% SLO, the allowed violation ratio is 1%, or 0.01. You can create recording rules for the slow-request ratio over 5-minute and 1-hour windows:

~~~yaml
groups:
  - name: latency-slo-recording
    rules:
      - record: service:latency_slow_ratio:rate5m
        expr: |
          1 -
          (
            sum by (service, route) (
              rate(http_server_request_duration_seconds_bucket{le="0.3"}[5m])
            )
            /
            sum by (service, route) (
              rate(http_server_request_duration_seconds_count[5m])
            )
          )

      - record: service:latency_slow_ratio:rate1h
        expr: |
          1 -
          (
            sum by (service, route) (
              rate(http_server_request_duration_seconds_bucket{le="0.3"}[1h])
            )
            /
            sum by (service, route) (
              rate(http_server_request_duration_seconds_count[1h])
            )
          )
~~~

Then require both the short and long windows to avoid paging on a very brief spike or noisy data:

~~~yaml
groups:
  - name: latency-slo-alerts
    rules:
      - alert: ServiceLatencyBudgetBurnFast
        expr: |
          (
            service:latency_slow_ratio:rate5m / 0.01 > 14.4
          )
          and on (service, route)
          (
            service:latency_slow_ratio:rate1h / 0.01 > 14.4
          )
        for: 2m
        labels:
          severity: critical
          alert_family: latency
          team: service-owner
        annotations:
          summary: "Latency SLO budget burning too fast"
          description: "{{ $labels.service }} / {{ $labels.route }} has a burn rate above 14.4 in both 5-minute and 1-hour windows."
          runbook_url: "REPLACE_WITH_RUNBOOK_URL"
~~~

Over a 30-day SLO, a 14.4 burn rate sustained for one hour consumes roughly 2% of the entire window's error budget. Pairing 5-minute and 1-hour windows confirms that the short-term signal is also present over a longer span. You can add a 30-minute and 6-hour pair with a lower burn-rate threshold, such as 6, to catch slower degradation. Thresholds must be tuned to desired detection time, traffic volume, and service risk tolerance.

The recording rules above assume the histogram includes a 300 ms bucket and receives sufficient traffic. When there are no requests, division does not yield a valid ratio; configure separate alerts for missing metrics, failed scrapes, or abnormal traffic drops. Never treat "no latency alerts" as proof the service is healthy if input data has stopped updating.

### Choosing Severity Levels

| Level | Suggested Condition | Action |
|---|---|---|
| Info | Brief fluctuation, not exceeding SLO thresholds | Record on dashboard or event timeline |
| Warning | Sustained high p95/p99, or elevated burn rate below page threshold | Alert owning team to investigate during business hours |
| Critical | High burn rate across multiple windows with significant user impact | Page on-call, open runbook, and update status |

Do not use severity to indicate how annoying a dashboard metric is. Severity must reflect the action and response time expected by the organization. If a critical alert has no recipient, no runbook, or leads to no concrete decision, fix the alert design.

## 5. Reducing Noise with Grouping and Inhibition

When multiple routes or instances hit the same root cause, the system can emit dozens of separate alerts. **Grouping** bundles alerts sharing context into a single notification. **Inhibition** temporarily suppresses a lower-severity alert when a higher-severity alert already reflects the same incident.

### Grouping

Suitable grouping labels usually include `alertname`, `service`, `route`, and `team`. For example, p99 violations on the same route of the same service should arrive as one grouped notification rather than one notification per pod.

Never group by `request_id`, `trace_id`, `pod_uid`, or continually changing labels. Such labels force each alert into its own group, defeating grouping. Instance details can still be preserved in labels or annotations for investigation depending on configuration and need.

Common parameters:

- **group_wait:** waits briefly so alerts in the same group arrive together before sending the first notification.
- **group_interval:** wait time before sending updates for an existing group.
- **repeat_interval:** interval between repeat reminders while a group remains firing.

Values must fit detection speed and on-call policies. A `group_wait` that is too long delays the initial notification; a `repeat_interval` that is too short floods responders with repeated messages that add no new information.

### Inhibition

For example, when a critical latency alert is firing for a service and route, you can inhibit the warning alert in the same signal family. The configuration requires matching labels on both source and target alerts:

~~~yaml
inhibit_rules:
  - source_matchers:
      - severity="critical"
      - alert_family="latency"
    target_matchers:
      - severity="warning"
      - alert_family="latency"
    equal:
      - service
      - route
~~~

This rule is only appropriate when critical and warning genuinely describe the same incident scope. If two alerts have different scopes, inhibition can hide an independent issue. Double-check the labels in `equal`; missing or differing values on a label will prevent inhibition from working as intended. Inhibition only suppresses notifications—it does not replace fixing rules or preserving observation data.

### Routing to the On-Call Team

Alerts need ownership labels such as `team` and severity labels such as `severity`. Alertmanager configuration example:

~~~yaml
route:
  receiver: default
  group_by: ["alertname", "service", "route", "team"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="service-owner"
        - severity="critical"
      receiver: service-owner-oncall
    - matchers:
        - team="service-owner"
        - severity="warning"
      receiver: service-owner-notifications

receivers:
  - name: default
  - name: service-owner-oncall
    # Declare the team's on-call alert receiver integration here.
  - name: service-owner-notifications
    # Declare the warning notification channel here.
~~~

Receiver names in the example are placeholders and must be replaced with real integrations. Production configurations must have complete receiver definitions with securely managed credentials. Verify route ordering and matching behavior against your running Alertmanager version; an alert will not route properly if the `team` label is missing or mismatched.

## 6. Writing Actionable Runbooks

A runbook should help the responder quickly answer: what is broken, who is affected, where to look, and what to do next. For tail-latency alerts, a useful runbook usually contains:

1. **Alert meaning:** which SLO is breached, the latency threshold, evaluation window, and firing condition.
2. **User impact:** affected service, route, region, or operation group; dashboards showing slow-request ratio and traffic.
3. **Initial checks:** verify metrics are updating, inspect p50/p95/p99, exceedance ratio, error rate, and traffic volume.
4. **Isolation:** compare across routes, regions, and deployment versions; inspect CPU, memory, queues, thread/connection pools, databases, and downstream dependencies.
5. **Mitigation actions:** consider rolling back recent changes, shedding load, disabling faulty features, or adjusting concurrency per approved procedures. Specify conditions and authorization required.
6. **Recovery verification:** p99 and slow-request ratio return to acceptable levels, burn rate drops, the alert resolves, and no cascading errors remain.
7. **Post-incident follow-up:** record timestamps, decisions, confirmed root cause, and action items to prevent recurrence.

Every alert should include a concise `summary`, a `description` stating the triggered condition, and an up-to-date `runbook_url`. Avoid annotations that merely say "latency high" without service, route, threshold, window, and relevant dashboards. Never put secrets, tokens, or user data into labels or notifications.

## 7. Testing the Entire Alerting Pipeline

A syntactically valid rule can still fail in production: metrics aren't scraped, rules aren't loaded, Alertmanager doesn't receive alerts, routes don't match, or receivers fail to deliver notifications. Verify end to end:

~~~mermaid
flowchart LR
  A["Requests and histograms"] --> B["Prometheus scrape"]
  B --> C["Recording / alert rules"]
  C --> D["Alertmanager"]
  D --> E["Grouping and inhibition"]
  E --> F["Owning team receiver"]
  F --> G["On-call acknowledges and uses runbook"]
~~~

Testing procedure:

1. **Verify metrics:** generate test traffic with latencies below and above threshold; confirm buckets, count, units, and labels are recorded.
2. **Verify queries:** run the p99 and slow-ratio queries; compare outputs against known test request counts. Verify the SLO boundary bucket exists.
3. **Verify rules:** run `promtool check rules <file-rules.yml>` to validate syntax. Use `promtool test rules <file-test.yml>` with sample data to verify firing conditions and pending/resolved states.
4. **Verify Alertmanager:** run `amtool check-config <file-alertmanager.yml>` to validate configuration. Confirm `team`, `severity`, `service`, `route`, and `alert_family` are attached properly.
5. **Verify routing:** trigger test alerts in staging or to a test receiver; confirm notifications reach the right team with working dashboard/runbook links.
6. **Verify grouping/inhibition:** generate multiple alerts in the same group to confirm bundling; generate a matching-scope warning/critical pair to confirm warning inhibition. Then vary `service` or `route` to verify independent alerts still fire.
7. **Verify lifecycle:** confirm the alert transitions to firing, notification is received, the alert resolves when signals recover, and repeat reminders follow policy.

Beyond normal scenarios, test zero traffic, very low traffic, missing metrics, failed scrapes, a route with unexpected cardinality, and a slow dependency. These cases expose false alerts, missed alerts, and "silence caused by missing data." Never inject production-impacting load to test thresholds; use staging, synthetic fixtures, or approved test mechanisms.

## 8. Common Design Mistakes

- **Alerting only on averages:** masks slow request cohorts; add histograms, percentiles, and exceedance ratios.
- **Using p99 as the sole SLO:** percentiles fluctuate heavily at low traffic and do not directly show how many requests violate target; use event-based SLIs to measure budgets.
- **Computing percentiles incorrectly:** averaging per-pod p99s; aggregate buckets across the full scope before computing quantiles.
- **Missing an exact threshold bucket:** the ratio meeting the SLO is inaccurately estimated or impossible to compute; configure buckets around target thresholds.
- **Lumping all endpoints together:** one high-volume route can hide a slow critical route; segment by normalized route and business significance.
- **Alerting on every slow sample:** causes excessive paging; evaluate ratio, volume, duration, and impact before selecting severity.
- **Ignoring traffic and data checks:** p99 on a few samples or during scrape failures is misleading; add traffic guards and telemetry-health alerts.
- **Overly granular grouping:** continually changing labels create separate notifications; group by service, route, and owning team.
- **Overly broad inhibition:** masks independent incidents; scope tightly with appropriate `alert_family`, `service`, and `route`.
- **Missing recipient or runbook:** alerts become unactionable notifications; define owners, receivers, response expectations, and handling steps.

## 9. Pre-Production Checklist

- [ ] SLI clearly specifies eligible requests, latency threshold, denominator, and evaluation window.
- [ ] SLO has a clearly explained error budget and burn rate.
- [ ] Histogram has a bucket at the exact SLO threshold and units are verified.
- [ ] Percentile queries aggregate buckets before computing quantiles.
- [ ] SLO alerts use short and long windows; percentile alerts have appropriate traffic guards.
- [ ] Labels `service`, `route`, `team`, `severity`, and `alert_family` are consistent.
- [ ] Grouping reduces duplicate notifications; inhibition only suppresses alerts in the same scope.
- [ ] Routes lead to active receivers and the responsible on-call team.
- [ ] Annotations include context, dashboards, and an up-to-date runbook.
- [ ] Firing, notification, grouping, inhibition, and resolution tested end-to-end.
- [ ] Separate signals exist to detect missing metrics, scrape failures, or abnormal zero traffic.

A well-designed tail-latency alert helps operations teams pinpoint the affected request cohort, understand error-budget burn speed, and take immediate action from a concrete runbook. When percentiles, exceedance ratios, SLOs, routing, and testing share one consistent definition, alerts protect user experience instead of becoming a source of on-call noise.
