# Creating Error, Latency, and Stale/Missing Data Signals

**Chapter:** Practice Labs  
**Module:** DEVOPS_ALERTING_STRATEGY  
**Module Objective:** Design actionable operational alerts based on service health signals, SLOs, and user impact.

This lab walks through creating three signal groups for a sample service: HTTP error ratio, request latency, and stale or missing telemetry data. You will turn measurements into alerts with thresholds, hold durations, routing labels, and sufficient information for the on-call responder to begin triage.

## Learning Outcomes

Upon completion, you will be able to:

- Identify appropriate metrics, labels, and measurement windows for errors, latency, and telemetry heartbeats.
- Write recording rules and alerting rules in PromQL.
- Select thresholds based on SLOs, traffic, and user impact.
- Distinguish a service with no traffic from an interrupted telemetry pipeline.
- Attach `severity`, `team`, `service`, `signal`, and runbook links to alerts.
- Validate trigger conditions, routing, grouping, and inhibition before promoting rules to production.

## 1. Context and Input Data

You are operating the `checkout-api` service. Slow or failed payment transactions can prevent users from completing orders. In this lab, assume the service has the following targets:

| Metric | Sample target | Measurement |
|---|---:|---|
| Availability | 99.9% over 30 days | Ratio of requests not returning HTTP 5xx |
| Latency | p95 at or below 500 ms | Request duration histogram |
| Telemetry freshness | Heartbeat fresh within 120 seconds | Heartbeat timestamp emitted by the service |

Lab thresholds are starting values for practice. In real deployments, replace them with your service's baseline, traffic, route criticality, and error budget. For a 99.9% availability SLO, the allowed error ratio is 0.1%; a 1% error ratio equals a 10x burn rate, and 5% equals 50x in the measured window.

The lab assumes Prometheus scrapes metrics every 30 seconds and the application exposes the following metrics:

| Metric | Type | Key labels | Meaning |
|---|---|---|---|
| `http_requests_total` | Counter | `service`, `route`, `method`, `code` | Total requests by HTTP status code |
| `http_request_duration_seconds_bucket` | Histogram bucket | `service`, `route`, `le` | Request duration distribution |
| `service_telemetry_heartbeat_timestamp_seconds` | Gauge | `service`, optionally `instance` | Unix timestamp of the most recent heartbeat |
| `up` | Prometheus-generated metric | `job`, `instance` | Target scrape outcome |

The heartbeat must be updated by the application or exporter each time telemetry is emitted. The gauge value is the Unix timestamp when the heartbeat was generated, not when Prometheus scraped it. This enables Prometheus to detect when scrapes still succeed but business telemetry has gone stale.

Metric and label names in real systems may differ. If an application uses `status_code` instead of `code`, update the selector accordingly across all queries. Do not put user IDs, request IDs, emails, or high-cardinality values into metric labels.

## 2. Selecting Signals and Thresholds

### Error signal

Calculate the error ratio as HTTP 5xx requests divided by total requests in the same window:

`error_ratio = rate(requests_5xx[5m]) / rate(requests_total[5m])`

Use 5xx as the server error signal in the lab. Do not automatically treat all 4xx responses as service errors; if 429 or a group of 4xx codes reflects users being unexpectedly blocked, track them with a dedicated signal.

Practice thresholds:

- Warning: 5xx ratio greater than 1% continuously for 5 minutes.
- Page: 5xx ratio greater than 5% continuously for 2 minutes.
- Evaluate the ratio only when traffic exceeds 1 request/second to avoid volatile percentages from tiny sample sizes.

### Latency signal

Use the histogram to calculate service-wide p95. In the lab:

- Warning: p95 greater than 500 ms continuously for 5 minutes.
- Page: p95 greater than 1 second continuously for 2 minutes.
- Evaluate only when traffic exceeds 1 request/second.

The p95 threshold should align with user experience and latency SLOs. If only one critical route is slow, create a per-route signal rather than letting aggregate numbers mask the issue.

### Stale or missing data signals

Three situations must be distinguished:

1. **Stale heartbeat:** the metric still exists, but the timestamp has not updated for more than 120 seconds.
2. **Missing heartbeat:** no heartbeat samples for 5 minutes. This may indicate an exporter, pipeline, or metric configuration failure.
3. **Scrape failure or missing target:** Prometheus cannot scrape metrics from targets, or no targets remain for the job.

A service having zero requests for a few minutes does not mean telemetry is lost. An independent heartbeat detects pipeline interruptions even when user traffic is low or zero.

In Prometheus, `for` is the duration a condition must remain true after the expression first evaluates to a result. For instance, an expression using a `[5m]` window with `for: 5m` requires the signal to persist across evaluations for an additional 5 minutes. Account for both intervals when setting detection expectations.

## 3. Verifying Metrics Before Creating Rules

Run the following queries in the Prometheus UI. Confirm they return data with the expected labels before writing alerts.

**Total request rate:**

```promql
sum by (service) (
  rate(http_requests_total{service="checkout-api"}[5m])
)
```

**5xx request ratio:**

```promql
sum by (service) (
  rate(http_requests_total{service="checkout-api", code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{service="checkout-api"}[5m])
)
```

**p95 latency:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])
  )
)
```

**Heartbeat staleness in seconds:**

```promql
time()
-
service_telemetry_heartbeat_timestamp_seconds{service="checkout-api"}
```

**Scrape status:**

```promql
up{job="checkout-api"}
```

If queries return no data, check metric names, labels, target discovery, and scrape status first. Do not treat empty results as zero: in Prometheus, an absent time series and a series with value 0 are two different states.

## 4. Creating Recording and Alerting Rules

Create a rule file, such as `rules/checkout-api-signals.yml`. Recording rules are placed before alerting rules in the same group so the alerts below use the freshly computed values.

```yaml
groups:
  - name: checkout-api-signals
    interval: 30s
    rules:
      # Recording rules: normalize signals by service.
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout-api"}[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout-api", code=~"5.."}[5m])
          )

      - record: service:http_5xx:ratio5m
        expr: |
          service:http_5xx:rate5m
          /
          service:http_requests:rate5m

      - record: service:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])
            )
          )

      # HTTP errors: warning above 1%, page above 5%.
      - alert: CheckoutHighErrorRateWarning
        expr: |
          (service:http_5xx:ratio5m > 0.01)
          and on (service) (service:http_requests:rate5m > 1)
        for: 5m
        labels:
          service: checkout-api
          team: commerce
          severity: warning
          signal: errors
          slo: availability
        annotations:
          summary: "checkout-api HTTP 5xx rate elevated"
          description: "5xx rate over the 5-minute window is {{ $value | humanizePercentage }}; warning threshold is 1%."
          runbook_url: "https://runbooks.example.org/checkout-api/errors"

      - alert: CheckoutHighErrorRatePage
        expr: |
          (service:http_5xx:ratio5m > 0.05)
          and on (service) (service:http_requests:rate5m > 1)
        for: 2m
        labels:
          service: checkout-api
          team: commerce
          severity: page
          signal: errors
          slo: availability
        annotations:
          summary: "checkout-api HTTP 5xx rate critical"
          description: "5xx rate over the 5-minute window is {{ $value | humanizePercentage }}; page threshold is 5%. Check impact on payment transactions."
          runbook_url: "https://runbooks.example.org/checkout-api/errors"

      # Latency: p95 above 500 ms is warning, above 1 second is page.
      - alert: CheckoutHighLatencyWarning
        expr: |
          (service:http_request_duration_seconds:p95_5m > 0.5)
          and on (service) (service:http_requests:rate5m > 1)
        for: 5m
        labels:
          service: checkout-api
          team: commerce
          severity: warning
          signal: latency
          slo: latency
        annotations:
          summary: "checkout-api p95 latency exceeds 500 ms"
          description: "p95 latency over the 5-minute window is currently {{ $value }} seconds."
          runbook_url: "https://runbooks.example.org/checkout-api/latency"

      - alert: CheckoutHighLatencyPage
        expr: |
          (service:http_request_duration_seconds:p95_5m > 1)
          and on (service) (service:http_requests:rate5m > 1)
        for: 2m
        labels:
          service: checkout-api
          team: commerce
          severity: page
          signal: latency
          slo: latency
        annotations:
          summary: "checkout-api p95 latency exceeds 1 second"
          description: "p95 latency over the 5-minute window is currently {{ $value }} seconds; check impact on checkout flow."
          runbook_url: "https://runbooks.example.org/checkout-api/latency"

      # Stale heartbeat: metric still exists but timestamp is not updated.
      - alert: CheckoutTelemetryStaleWarning
        expr: |
          time()
          - service_telemetry_heartbeat_timestamp_seconds{service="checkout-api"}
          > 120
        for: 1m
        labels:
          service: checkout-api
          team: platform
          severity: warning
          signal: telemetry
        annotations:
          summary: "checkout-api telemetry heartbeat is stale"
          description: "Heartbeat timestamp is older than 120 seconds. Check exporter and telemetry pipeline."
          runbook_url: "https://runbooks.example.org/telemetry/heartbeat"

      # Heartbeat metric disappears even though target scrapes may still succeed.
      - alert: CheckoutTelemetryMissing
        expr: |
          absent_over_time(
            service_telemetry_heartbeat_timestamp_seconds{service="checkout-api"}[5m]
          )
        for: 1m
        labels:
          service: checkout-api
          team: platform
          severity: page
          signal: telemetry
        annotations:
          summary: "No checkout-api heartbeat data"
          description: "Prometheus observed no heartbeat samples in 5 minutes. Check exporter, pipeline, and metric configuration."
          runbook_url: "https://runbooks.example.org/telemetry/heartbeat"

      # Page only when all targets of the job fail scraping.
      - alert: CheckoutScrapeFailed
        expr: |
          sum by (job) (up{job="checkout-api"}) == 0
        for: 2m
        labels:
          service: checkout-api
          team: platform
          severity: page
          signal: telemetry
        annotations:
          summary: "Prometheus cannot scrape checkout-api targets"
          description: "All current targets of job checkout-api have up equal to 0."
          runbook_url: "https://runbooks.example.org/telemetry/scrape"

      # Catch when the job has no up series left, e.g. targets vanish from discovery.
      - alert: CheckoutTargetMissing
        expr: |
          absent_over_time(up{job="checkout-api"}[5m])
        for: 1m
        labels:
          service: checkout-api
          team: platform
          severity: page
          signal: telemetry
        annotations:
          summary: "No Prometheus targets left for checkout-api"
          description: "No up series seen for job checkout-api in 5 minutes. Check service discovery and scrape configuration."
          runbook_url: "https://runbooks.example.org/telemetry/scrape"
```

Items to verify in the rules:

- Both request recording rules must preserve the same `service` label so the error ratio division matches the right series.
- The histogram must include the `le` bucket; if the actual metric is a native histogram, adjust the query for the histogram type used.
- The condition `> 1` request/second prevents error and latency alerts from triggering on too few samples. This is an illustrative guard, not a universal default for every service.
- `absent_over_time` handles cases where a metric loses all series. It complements the heartbeat freshness comparison and `up == 0`.
- The scrape rule pages only when all known targets fail. If you need per-replica tracking, add an instance-level alert with appropriate severity.

## 5. Routing, Grouping, and Inhibition

Attaching `team`, `service`, `severity`, and `signal` labels allows Alertmanager to route alerts to the right on-call team and group related notifications. The example below sends pages to an on-call webhook and warnings to a team monitoring channel. URLs are illustrative placeholders; replace them with environment endpoints and manage credentials via your system's secret mechanism.

```yaml
route:
  receiver: fallback
  group_by: ["alertname", "service", "severity"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: commerce-oncall
      matchers:
        - 'team="commerce"'
        - 'severity="page"'
    - receiver: commerce-chat
      matchers:
        - 'team="commerce"'
        - 'severity="warning"'
    - receiver: platform-oncall
      matchers:
        - 'team="platform"'
        - 'severity="page"'
    - receiver: platform-chat
      matchers:
        - 'team="platform"'
        - 'severity="warning"'

receivers:
  - name: fallback
    webhook_configs:
      - url: http://alert-fallback.example.org/alerts
        send_resolved: true
  - name: commerce-oncall
    webhook_configs:
      - url: http://oncall.example.org/commerce
        send_resolved: true
  - name: commerce-chat
    webhook_configs:
      - url: http://chat.example.org/commerce
        send_resolved: true
  - name: platform-oncall
    webhook_configs:
      - url: http://oncall.example.org/platform
        send_resolved: true
  - name: platform-chat
    webhook_configs:
      - url: http://chat.example.org/platform
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - 'severity="page"'
    target_matchers:
      - 'severity="warning"'
    equal: ["service", "signal", "team"]
```

Configuration details:

- `group_by` groups alerts with the same alert name, service, and severity into one notification group. If an incident affects multiple instances of the same type, on-call receives one group instead of one notification per instance.
- `group_wait` gives Alertmanager time to collect alerts in the same group before sending the first notification.
- `group_interval` specifies the wait before sending updates for an existing group.
- `repeat_interval` limits repeat notifications while an alert remains firing.
- Inhibition allows a `page`-severity alert for the same service, signal, and team to suppress the `warning`-severity alert. Thus an error page does not suppress a latency warning, and a telemetry page does not suppress an application error alert.

Do not use inhibition to hide an independent symptom just because it shares the same service. Only assign identical `signal` labels when two alerts describe the same problem and the warning is genuinely less useful while the page is active.

## 6. Writing Actionable Runbooks

Each alert must answer: which service is affected, what is the measured symptom, which threshold was breached, which team owns it, and what should on-call check first. A runbook needs verification steps, mitigation guidance, and recovery criteria.

| Alert group | First check | Common remediation | Recovery criteria |
|---|---|---|---|
| Errors | Check 5xx ratio, request count, routes, and start time | Correlate recent deployments, application logs, database, and dependencies; roll back or disable offending feature per procedure | 5xx ratio drops below threshold and stays stable over observation window |
| Latency | Check p95 by route; inspect CPU, memory, connection pools, DB queries, and dependencies | Identify slow segment, shed load, or fix dependency; only scale after checking resource limits | p95 returns within SLO with no growing backlog |
| Telemetry | Check Prometheus Targets, `up`, heartbeat, exporter, and ingest pipeline | Restore exporter, permissions, network, or service discovery; compare source data with collector receipt | Fresh heartbeats continue and metric series reappear |

Runbooks should list specific commands or dashboards to open, people/teams to contact, permitted mitigations, and rollback steps. Do not put secrets or tokens in alert annotations. Replace `example.org` URLs in rules with real runbook links before deployment.

## 7. Testing Signals and the End-to-End Pipeline

### Syntax validation

Run rule and Alertmanager configuration checks in the lab environment:

```bash
promtool check rules rules/checkout-api-signals.yml
amtool check-config alertmanager.yml
```

Test routing with sample label sets:

```bash
amtool config routes test --config.file=alertmanager.yml team=commerce severity=page signal=errors
amtool config routes test --config.file=alertmanager.yml team=platform severity=warning signal=telemetry
```

Confirm the route command returns the expected receiver. If your Alertmanager version uses different CLI syntax, check `--help` for that exact version before placing the command in a pipeline.

### Scenario testing

Execute using replay data, rule test fixtures, or controlled load in staging. Do not inject artificial errors into production services to test alerts.

| Scenario | Simulated data/stimulus | Expected result |
|---|---|---|
| Normal | 5xx below 1%, p95 below 500 ms, fresh heartbeat | No alerts |
| Moderate errors | 5xx above 1% and traffic above 1 req/s for 5 minutes | `CheckoutHighErrorRateWarning` firing |
| Critical errors | 5xx above 5% for 2 minutes | `CheckoutHighErrorRatePage` firing; warning with same signal inhibited |
| Elevated latency | p95 above 500 ms for 5 minutes | `CheckoutHighLatencyWarning` firing |
| Critical latency | p95 above 1 second for 2 minutes | `CheckoutHighLatencyPage` firing; warning with same signal inhibited |
| Stale heartbeat | Heartbeat timestamp older than 120 seconds for 1 minute | `CheckoutTelemetryStaleWarning` firing |
| Missing heartbeat | No heartbeat samples for 5 minutes plus 1-minute hold condition | `CheckoutTelemetryMissing` firing |
| Scrape failure | All job targets have `up = 0` for 2 minutes | `CheckoutScrapeFailed` firing |
| Target missing | No `up` series for job in 5 minutes plus 1-minute hold condition | `CheckoutTargetMissing` firing |

To test Alertmanager independently, send two test alerts sharing `service`, `team`, and `signal`, one with `severity="page"` and the other with `severity="warning"`. Verify that the page reaches the on-call receiver and the warning is inhibited. Use test receivers to avoid paging real on-call teams.

Example sending test alerts via the Alertmanager v2 API running on localhost:

```bash
curl -X POST http://localhost:9093/api/v2/alerts \
  -H 'Content-Type: application/json' \
  -d '[
    {
      "labels": {
        "alertname": "LabCheckoutPage",
        "service": "checkout-api",
        "team": "commerce",
        "severity": "page",
        "signal": "errors"
      },
      "annotations": {
        "summary": "Test page routing"
      }
    },
    {
      "labels": {
        "alertname": "LabCheckoutWarning",
        "service": "checkout-api",
        "team": "commerce",
        "severity": "warning",
        "signal": "errors"
      },
      "annotations": {
        "summary": "Test warning inhibition"
      }
    }
  ]'
```

After each test, inspect pending/firing/resolved states in Prometheus, notification groups in Alertmanager, the receiving endpoint, and annotation content. Record detection time, notification send time, and responder receipt time to measure end-to-end latency.

## 8. Completion Criteria

The lab meets requirements when:

- Error, p95, and heartbeat queries return data with correct labels.
- Error and latency rules have clear traffic guards, thresholds, and hold durations.
- Alerts detect stale heartbeats, missing heartbeats, scrape failures, and missing targets.
- Each alert includes `service`, `team`, `severity`, `signal`, and an annotation linking to the appropriate runbook.
- Pages route to on-call teams; warnings route to monitoring channels; inhibition applies only to matching `service`, `signal`, and `team`.
- Testing confirms firing, inhibition, routing, and resolved behavior.
- Runbooks specify verification steps, mitigations, and recovery criteria.

Document test results, final chosen thresholds, actual receivers, and areas for improvement. After deployment, track non-actionable page counts, alert acknowledgement times, and user-facing incidents without alerts; use that data to tune thresholds and runbooks.
