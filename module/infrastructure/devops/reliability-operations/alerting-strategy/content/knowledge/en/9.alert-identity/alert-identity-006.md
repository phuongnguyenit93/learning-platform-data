# Avoiding Timestamps, Request IDs, and Volatile Error Strings as Labels

In Prometheus, a time series is identified by its metric name and complete label set. If a metric carries a `request_id`, timestamp, or exception text that changes per request, every new value can create a new time series. The system must store, index, and evaluate an ever-growing number of series, even though they all describe the same service and the same error category.

The issue also affects alert identity. Prometheus builds an alert instance from `alertname` and its alert labels. If a label contains a request ID or continuously changing error string, a single incident can appear as thousands of distinct alert instances. Alertmanager struggles to group and deduplicate them into a useful notification; pending states can also fracture whenever the label set changes.

In `DEVOPS_ALERTING_STRATEGY`, labels must describe stable dimensions that on-call teams use for classification, routing, and action. Timestamps, request IDs, and detailed error messages typically belong in sample values, logs, traces, or annotations. This lesson explains how to distinguish these data types, select a bounded-cardinality taxonomy, and verify alert identity before promoting rules to production.

## 1. Labels Define Time Series Identity

A metric can have multiple series:

```text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  route_group="payment",
  outcome="error"
}
```

The metric name is `http_requests_total`; the labels `service`, `region`, `route_group`, and `outcome` identify a specific series. Each distinct combination of values creates a separate series.

Labels that are generally appropriate because they have bounded values and clear operational meaning:

- `service`: logical service, such as `checkout` or `identity`.
- `region`: standardized deployment region, such as `ap-southeast-1`.
- `environment`: `production`, `staging`, or a governed environment set.
- `route_group`: functional group or route template, such as `payment`.
- `outcome`: `success` or `error`.
- `error_class`: standardized error category, such as `dependency_timeout` or `validation`.

These labels still increase series count as the number of services or regions grows, but the value set is governed and tied to operational questions. Only add a label if it helps compute SLIs, determine blast radius, pick an owner, or drive an action.

## 2. Why Timestamps, Request IDs, and Error Messages Are Harmful

Volatile values typically have huge or virtually unbounded combination counts:

| Value | Why Unsuitable as a Label | Better Place to Store |
|---|---|---|
| `request_id` or `trace_id` | Every request can have a unique ID, creating series roughly proportional to request volume | Logs, traces, or exemplars if supported by the pipeline |
| Timestamps such as `occurred_at` | Every new timestamp creates a new label value; series are never reused | Sample value, sample timestamp, or dedicated timestamp gauge |
| Full exception text | Messages often include data, IDs, paths, or changing values | Logs and traces; metrics only use a standardized `error_class` |
| Full URLs | Order IDs, query strings, or dynamic paths create endless values | Route template or `route_group` |
| `user_id`, email, session ID | Huge value count and may contain personally identifiable data | Log/trace systems with proper access controls |
| Stack traces | Long content that changes across versions and execution sites | Error tracking, logs, or traces |

Instrumentation to avoid:

```text
http_requests_total{
  service="checkout",
  request_id="req-8f31a2",
  occurred_at="2026-12-01T10:24:31.842Z",
  error_message="payment gateway timeout for order 938271"
}
```

Every different request can create a new label combination. Beyond cardinality cost, error text can inadvertently leak order IDs or sensitive data into the metrics system.

Instead, keep labels stable and classify errors:

```text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  route_group="payment",
  outcome="error",
  error_class="dependency_timeout"
}
```

Request IDs, exact timestamps, and error messages are still recorded in corresponding logs/traces. Metrics show trends and scope; logs/traces locate specific events.

## 3. Distinguishing Cardinality and Label Churn

**Cardinality** is the number of distinct series for a metric or metric set. If a metric has 20 services, 5 regions, 8 route groups, and 3 outcomes, the maximum number of combinations across these dimensions is:

\[
20 \times 5 \times 8 \times 3 = 2{,}400
\]

This is only a combinatorial estimate; actual series counts depend on active combinations and other labels such as `instance` or `pod`.

**Label churn** is the continuous creation of new series due to changing label values. A metric might not have an extreme number of active series at any single instant yet still generate a massive volume of new series over a day. Prometheus must manage metadata and history for these series throughout retention, increasing memory, storage, compaction, and query costs.

Timestamps, request IDs, and dynamic error messages typically cause both high cardinality and high churn. Merely reducing alerts sent to on-call responders does not reduce the time series already created in Prometheus.

## 4. Time Should Be a Sample Value or Event Attribute

A timestamp describes when an event occurred. In Prometheus, the sample timestamp is already stored with the sample; there is no need to add a timestamp as a label.

Example metric recording the last success timestamp:

```text
service_last_success_timestamp_seconds{service="checkout",region="ap-southeast-1"} 1796120671
```

The value is a Unix timestamp in seconds. Time elapsed since the last success can be calculated with:

```promql
time() - service_last_success_timestamp_seconds
```

Then alert if this duration exceeds a threshold fitting the service's activity cadence:

```yaml
groups:
  - name: service-freshness
    rules:
      - alert: ServiceHasNoRecentSuccess
        expr: time() - service_last_success_timestamp_seconds{service="checkout"} > 900
        for: 5m
        labels:
          service: checkout
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout has recorded no recent success"
          description: "Over 15 minutes since last success; verify traffic and health checks."
```

The 900-second threshold and `for: 5m` are examples. Low-traffic services may not see frequent successful transactions, so combine with operating schedules, synthetic checks, or heartbeats. A separate alert is also needed if the timestamp metric itself disappears; the expression above cannot detect a series that no longer exists.

Never create metrics like `service_last_success{last_success_at="2026-12-01T10:24:31Z"} 1`. Put the timestamp in the sample value as in the first example.

## 5. Using Histograms to Track Duration

To track request processing time, use an appropriate histogram or summary rather than creating a `duration="123ms"` label per request.

Histogram example:

```text
http_request_duration_seconds_bucket{
  service="checkout",
  route_group="payment",
  le="0.5"
} 842
```

Histograms store observation counts per bucket, enabling calculation of rates, quantiles, and percentages of requests within latency bounds. Example p95 by service and route group:

```promql
histogram_quantile(
  0.95,
  sum by (service, route_group, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Do not turn exact per-request durations into labels. When you need to see which request took 4.2 seconds, use traces or logs with request IDs to inspect the specific sample.

## 6. Normalizing Error Text into a Bounded Taxonomy

Full error messages often contain many volatile parts:

```text
"timeout calling https://gateway.example/payments/txn/783921 after 1200ms"
```

Do not use that entire string as `error_message`. Classify it into a stable category instead, such as:

| Observed Information | Usable Metric Label |
|---|---|
| HTTP 502 from dependency | `error_class="dependency_5xx"` |
| Dependency connection timed out | `error_class="dependency_timeout"` |
| Invalid input data | `error_class="validation"` |
| User authentication failed | `error_class="authentication"` |
| Unclassified error | `error_class="other"` |

The taxonomy should be defined in code or shared instrumentation, have a bounded set of values, and undergo review when expanded. Do not generate labels from arbitrary exception classes if the application can emit hundreds of different classes or messages.

You may retain `status_code` if the code set is bounded and meaningful for queries. In many cases, `status_class="5xx"` suffices for service-level alerting; detailed codes like `502` or `503` can be helpful on dashboards. Weigh dimensionality and diagnostic needs before keeping both.

## 7. Metric Labels vs. Alert Labels

Metric labels identify input time series. Alert labels identify the alert instance, severity, owner, and routing path. The two label sets are related but serve different purposes.

Example alert with stable labels:

```yaml
labels:
  service: checkout
  region: ap-southeast-1
  severity: page
  team: payments
  error_class: dependency_timeout
```

These labels describe the service, scope, and handling path. Avoid putting `request_id`, current timestamp, full `error_message`, or fluctuating sample values in alert labels.

If an alert rule sets a label from a value that changes on each evaluation, Prometheus may treat it as a different alert instance. For example, a label `observed_at="{{ $value }}"` changing per sample causes alert identity to shift continuously. The old alert's pending state does not carry over to a new label set; recipients may observe fragmented firing/resolved states or multiple alerts replacing one another.

## 8. Placing Volatile Details in Annotations

Annotations provide context for humans and do not participate in alert fingerprinting like labels do. Use annotations to show measured values, short descriptions, or dashboard/runbook links:

```yaml
annotations:
  summary: "Checkout error rate high in {{ $labels.region }}"
  description: "Current error ratio is {{ $value }}. Error class: {{ $labels.error_class }}. Check related logs and traces during the alert window."
  runbook: "/runbooks/checkout/dependency-timeout"
```

Annotations are suitable for descriptive text or measured values that may fluctuate. However, do not dump full stack traces, payloads, or lists of request IDs into annotations. Excessive text makes notifications unreadable and risks leaking data. Include a link to the log/trace system pre-filtered by service, region, and time range; look up details using correlation IDs during investigation.

If an annotation changes while an alert stays firing, the integration may send an update depending on notification settings. That neither creates new metric series nor alters the alert fingerprint. Even so, keep annotation content concise, stable, and useful.

## 9. Request IDs Belong in Logs and Traces

Request IDs or trace IDs are valuable for correlating events of a single request across multiple services. They have high uniqueness, making them suited to log and trace systems designed for ID lookups rather than Prometheus labels.

A typical investigation flow:

1. Alert shows `service=checkout`, `region=ap-southeast-1`, `route_group=payment` has rising `error_class=dependency_timeout`.
2. Dashboard shows start time, error rate, traffic, and p95 latency.
3. On-call responder opens logs/traces for the same time window, filtered by service, region, and error class.
4. From a log record or trace span, the responder grabs `request_id` or `trace_id` to trace a specific request across dependencies.
5. Using the trace, they pinpoint the slow dependency or failure origin and execute runbook actions.

If the system supports exemplars, you can link a histogram observation to a trace ID without making trace ID a label on every series. This lets responders pivot from aggregated metrics to sample traces at much lower cardinality cost.

## 10. How Cardinality Affects Alerting

Suppose a service handles 5,000 requests/second and every request has a unique `request_id`. If `request_id` becomes a label, the metric can generate millions of new series in a short window. Consequences include:

- Prometheus consumes excessive memory and storage managing series.
- Scraping, ingestion, compaction, and queries slow down.
- Recording rules must evaluate across many unnecessary series.
- Alerts can spawn instances nearly equal to the number of label combinations.
- Alertmanager must process many fingerprints and notification groups.
- Dashboards and investigative queries become expensive and hard to read.

Alertmanager grouping can bundle some alerts into a single notification, but it does not remove the underlying time series created in Prometheus or fix the root cardinality. Inhibition likewise only controls notifications; it is not a metric deduplication mechanism.

Therefore, address cardinality at instrumentation and query design. Aggregate by bounded `service`, `region`, `route_group`, and `error_class` before generating alerts. Retain `instance` or `pod` only if the team genuinely needs per-replica action.

## 11. Example Comparing Metric and Alert Identity

### Poor Design

```yaml
http_requests_total:
  labels:
    service: checkout
    request_id: req-12345
    occurred_at: "2026-12-01T10:24:31Z"
    error_message: "gateway timeout for transaction 938271"
```

If these values are exported as metric labels, every request or error can spawn a new series. Avoid this structure.

### Better Design

```text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  route_group="payment",
  outcome="error",
  error_class="dependency_timeout"
} 1
```

A log record can store the corresponding details:

```json
{
  "timestamp": "2026-12-01T10:24:31.842Z",
  "service": "checkout",
  "region": "ap-southeast-1",
  "route_group": "payment",
  "error_class": "dependency_timeout",
  "request_id": "req-12345",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "error_message": "gateway timeout for transaction 938271"
}
```

Metrics provide aggregatable trends; logs/traces provide per-event details. Both data layers complement each other without making metric labels churn per request.

## 12. Checking Labels Before Release

Before adding a new label, answer:

1. Does the label have a finite, controlled set of values?
2. Does the value change per request, timestamp, user, or error string?
3. Is the label necessary for SLIs, blast radius, ownership, or action?
4. Can the information be moved to a sample value, annotation, log, or trace?
5. By how many maximum combinations does cardinality grow when combined with existing dimensions?
6. If used in alerts, is it stable throughout an incident's lifecycle?
7. Could the label contain personal data, secrets, or payloads inappropriate for metrics?

Useful PromQL checks:

Count total series of a metric:

```promql
count({__name__="http_requests_total"})
```

Count series by service:

```promql
count by (service) (
  http_requests_total
)
```

Monitor new series creation rate using a Prometheus metric like `prometheus_tsdb_head_series_created_total` if your deployed version and configuration expose it. Exact internal metric names and availability must be verified in your live environment.

To detect a label with excessive values, count combinations across the suspect label:

```promql
count(count by (service, request_id) (http_requests_total))
```

If this query returns a number close to the request count within the data window, `request_id` is causing extreme cardinality. Do not retain that label for service-level alerting.

## 13. Testing Alert Identity and Grouping Behavior

Testing must confirm not only that expressions are accurate, but also that label sets remain stable:

- Two different requests with the same service/region/route/error class must update the same metric series group rather than creating separate series by request ID.
- Two requests with different exception messages but the same error class must aggregate into the same group.
- A new timestamp must not create an extra label or alert instance.
- When service or region changes, the alert must obtain a distinct identity if blast radius and ownership genuinely differ.
- After adding a new label, re-measure cardinality and confirm recording rules do not fragment unintentionally.
- While an alert is firing, `$value` or annotations can change while the alert fingerprint stays stable.
- Alertmanager grouping must bundle by `alertname`, `service`, `region`, or chosen dimensions without depending on request ID.
- Test a sustained error across multiple evaluations to confirm pending/firing states are not reset by volatile labels.

Use `promtool check rules` and `promtool test rules` to verify configurations against simulated time series. In staging, also inspect series counts, alert instance counts, and notification groups before applying changes to production.

## 14. Common Mistakes

- **Putting timestamps in labels:** every observation can create a new series. Use sample timestamps or gauges holding Unix time.
- **Putting request IDs in labels:** series counts scale with traffic. Use logs, traces, or exemplars.
- **Putting full error messages in labels:** text fluctuates and may contain sensitive data. Normalize into a bounded `error_class`.
- **Using dynamic URLs:** IDs in paths/queries create many series. Use route templates or route groups.
- **Putting `$value` in alert labels:** labels change per evaluation, altering alert identity. Move values to annotations.
- **Relying on Alertmanager grouping to fix cardinality:** grouping only bundles notifications; it does not eliminate source series.
- **Keeping every label for convenient investigation:** metrics are not a log store. Use logs/traces for high-resolution details.
- **Dropping operationally meaningful labels to cut series:** can lose essential `service`, `region`, or `owner` context. Strip volatile dimensions first.

## 15. Pre-Release Checklist

For every metric and alert rule, confirm:

- Metric names and labels accurately describe a single stable concept.
- No timestamps, request IDs, trace IDs, user IDs, session IDs, or free-form error messages exist in metric labels.
- Durations are measured via histograms/summaries or suitable sample values.
- Error messages are mapped to a bounded-cardinality taxonomy.
- Routes are standardized templates or functional groups.
- Alert labels contain only essential identity, severity, owner, and blast radius.
- Volatile information lives in annotations or links to logs/traces.
- Series counts and alert instance counts were verified after adding labels.
- Grouping and routing still work when many requests produce the same error type.
- No sensitive data is inadvertently placed in labels or notifications.

Avoiding timestamps, request IDs, and volatile error strings as labels keeps metrics at a manageable cardinality and preserves stable alert identity. When labels describe bounded operational dimensions while timestamps and per-request details reside in logs/traces or sample values, on-call teams get both aggregated trends and drill-down capability without letting the alerting system balloon with traffic.
