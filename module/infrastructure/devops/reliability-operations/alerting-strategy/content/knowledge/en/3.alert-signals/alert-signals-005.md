# Using Metrics, Logs, Distributed Traces, and Events

A reliable operational alerting system requires multiple perspectives on the same service. Metrics show how health changes over time; logs record what happened; distributed traces show which components a request traversed and where it spent time; events mark significant changes or milestones in system and business lifecycles. Combined properly, these four signal types help detect user impact, pinpoint causes, and confirm recovery.

In `DEVOPS_ALERTING_STRATEGY`, the goal is to design actionable alerts grounded in service health, SLOs, and user impact. Therefore, distinguish signals used to decide when to respond from signals used to explain what occurred. An alert is typically triggered from a stable measurement that can be evaluated continuously; related logs, traces, and events help on-call engineers understand the situation and choose remediation steps.

## 1. Four signal types answer four different questions

| Signal type | Core question | Data shape | Operational usage |
|---|---|---|---|
| Metrics | What is increasing, decreasing, or breaching targets? | Numeric values over time, typically aggregated | Track SLIs, SLOs, trends, thresholds, and error budget burn rate |
| Logs | What details accompanied a specific event? | Records with timestamp, severity, message, and attributes | Investigate errors, identify error codes, relevant inputs, and processing results |
| Traces | Where did a request go and which step slowed down or failed? | Tree of spans linked by a trace | Locate latency-inducing components, dependency failures, and request paths |
| Events | What change or milestone just occurred? | Discrete event records with type, source, and timestamp | Correlate incidents with deployments, config changes, failovers, or business milestones |

No single signal type fully replaces the other three. Metrics excel at tracking trends and triggering broad alerts. Logs provide details of individual occurrences. Traces connect steps of a request across multiple services. Events align anomaly start times with changes or business milestones. Choose signals based on operational questions rather than collecting everything and hoping useful alerts emerge on their own.

A typical processing pipeline looks like this:

```mermaid
flowchart TD
    A[Applications and infrastructure] --> B[Instrumentation: metrics, logs, traces, events]
    B --> C[Telemetry collector and pipeline]
    C --> D[Metrics store]
    C --> E[Logs store]
    C --> F[Traces store]
    C --> G[Events store or stream]
    D --> H[Evaluate SLIs, SLOs, and alert conditions]
    H --> I[Alert routing and on-call]
    I --> J[Runbook and investigation]
    E --> J
    F --> J
    G --> J
    J --> K[Confirm impact and recovery]
```

The pipeline can use the OpenTelemetry SDK and OpenTelemetry Collector to collect, process, and forward telemetry to appropriate backends. The collector helps standardize resource attributes, scrub sensitive data, route signals, and enforce centralized processing policies. However, getting data into a backend does not automatically guarantee quality: applications must still emit meaningful, consistent, and context-rich signals.

## 2. Metrics: the foundation for measuring health and firing alerts

A metric is a numeric measurement recorded over time. A metric typically includes a name, unit, label set, and data points. The name must describe the measured quantity; the unit must be explicit; labels must have bounded value sets and analytical value.

Common metric types include:

- **Counter:** only increases during a process's lifetime and may reset when the process restarts. Used for total requests, errors, retries, or completed jobs. To evaluate rates of occurrence, use `rate()` or `increase()` over a time window rather than comparing raw counter values.
- **Gauge:** can increase or decrease. Used for open connections, queued items, memory usage, or active workers.
- **Histogram:** records the distribution of a quantity via buckets, sum, and observation count. Well suited for latency or payload sizes when aggregating across multiple instances and calculating percentiles from buckets.
- **Summary:** typically provides count, sum, and quantiles computed at the instrumentation site. Summary quantiles cannot be validly summed or averaged across multiple instances in the usual way; consider histograms when aggregating percentiles at the service level.

For alerting strategies, prioritize metrics reflecting user outcomes or agreed SLIs. For instance, the payment transaction success ratio is far more direct than a pod's CPU level. CPU remains useful for diagnosis or catching resource exhaustion risks, but it does not automatically prove users are seeing errors.

The Prometheus example below calculates the error request ratio from a counter with a `result` label having a bounded set of values:

```promql
sum(rate(checkout_requests_total{result="error"}[5m]))
/
clamp_min(sum(rate(checkout_requests_total[5m])), 1)
```

This expression is illustrative; metrics and calculation rules must match how the service defines a logical request. If every retry also increments the counter, the ratio may reflect call attempts rather than failed transaction ratios. Zero-traffic and missing-metric conditions must be handled separately, because having no samples does not mean the service is healthy.

For latency histograms, p95 can be computed from buckets as follows:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
```

Percentiles expose the slow tail of requests that averages can mask. Verify that buckets have adequate resolution around the SLO threshold and that the metric is emitted across all relevant instances. If you watch only averages, a small number of very slow requests may barely move the average even though experience for those users has badly degraded.

### Avoiding cardinality explosion

Every unique combination of labels creates a separate time series. Labels like `service`, `environment`, `region`, templated `route`, `method`, or `result` are usually controllable. Labels like `user_id`, `order_id`, `request_id`, IP addresses, raw URLs, or `trace_id` have huge value spaces and can sharply drive up storage costs, query costs, and metric system latency.

Do not put per-user or per-request identifiers into metric labels. Place those details in logs or traces when needed for investigation with proper data-protection controls. For HTTP paths, use route templates such as `/orders/{orderId}` instead of actual paths containing order IDs. When segmenting metrics, favor a small, stable label set tied to operational decisions.

### From metrics to alerts

A metric becomes an alert only when it has a trigger condition, pending duration, severity, and clear action. Example:

```yaml
groups:
  - name: checkout-service
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(checkout_requests_total{result="error"}[5m]))
          /
          clamp_min(sum(rate(checkout_requests_total[5m])), 1)
          > 0.02
        for: 10m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Checkout error ratio is elevated"
          description: "Error request ratio has exceeded 2% for at least 10 minutes."
          runbook_url: "https://runbooks.example/checkout-errors"
```

This is an illustrative configuration, not a default threshold for all systems. The 2% threshold and `for: 10m` must be replaced with agreed SLO targets, traffic levels, journey criticality, and response times. Alert labels need stable dimensions for grouping and routing; annotations should state impact, queries or dashboards, and the runbook.

## 3. Logs: recording details of what happened

A log is a record of an event at a point in time. Logs are helpful when answering which processing branch a specific request took, why it failed, what response the system received, or how an administrative action unfolded.

Use structured logging rather than writing free-form text strings only. Each record should include timestamp, severity, service name, environment, version, and a human-readable message. When relevant, include `trace_id`, `span_id`, error type, result code, dependency name, or route template. Example:

```json
{
  "timestamp": "2026-12-01T09:15:30.125Z",
  "severity": "ERROR",
  "service.name": "checkout",
  "deployment.environment": "production",
  "service.version": "2.8.1",
  "event.name": "payment.authorization.failed",
  "error.type": "ProviderTimeout",
  "provider.name": "payment-gateway",
  "http.route": "/payments/{paymentId}/authorize",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Did not receive authorization response within deadline"
}
```

This is an example structure; field names can vary by system. What matters is that fields have consistent data types, uniform semantics, and can be filtered or aggregated. One log entry should describe one meaningful event; avoid dumping unstructured blobs that are hard to query.

### Log levels and what to record

- `DEBUG`: details for development or controlled investigation; typically not enabled broadly in production due to cost or data volume.
- `INFO`: normal operational milestones worth tracking, such as a task completing or an important state transition.
- `WARN`: abnormal situations where the system can still keep running, or where a fallback was applied.
- `ERROR`: an operation or unit of work failed and requires investigation or action.
- `FATAL`/`CRITICAL` (if used by organizational convention): situations where a process or essential capability can no longer continue.

Do not log at `ERROR` level for every expected business error branch, such as invalid user input or a legitimately declined transaction. Choose log levels by operational significance so on-call engineers are not flooded by routine errors. Avoid logging the same exception at every layer for the same request; pick the layer with sufficient context to record the error while other layers enrich context without creating noisy duplicates.

### Log-based alerting

Alerts can be built from logs when discrete events are poorly represented by metrics, such as detecting a security error type, an unexpected administrative action, or a rare yet severe error event. Even then, alert conditions should rely on structured fields like `event.name`, `error.type`, `severity`, and occurrence counts within a window; avoid depending on substring searches in brittle free-text messages.

For frequent errors or SLIs, aggregated metrics are usually better suited for continuous evaluation. Metrics can be derived from logs in the pipeline, but you must control for log sampling, ingestion lag, or transport loss. If alerting relies entirely on logs and the log pipeline stalls, the system can go silent right when an incident needs detection. Monitor pipeline health and check data completeness.

### Protecting data in logs

Do not log passwords, access tokens, secret keys, full payment details, unnecessary personal data, or sensitive content. Mask or strip sensitive fields before storage and forwarding. Restrict access permissions, retention periods, and export capabilities according to organizational policy. Do not include sensitive data in alert messages because alerts may be routed to many channels and recipients.

## 4. Distributed traces: following a request across components

A trace describes a request's path across one or more services. A trace consists of multiple spans; each span represents an operation with a start time, end time, parent-child relationship, status, and attributes. For example, a payment request might flow through the API gateway, checkout service, payment service, database, and payment provider.

Traces answer questions hard to deduce from metrics: which step accounts for most of the latency? Did the failure happen in an internal service or an external dependency? Where did a retry occur? Did sequential dependency calls inflate total duration?

An illustrative trace:

```text
checkout POST /payments                 820 ms  [root span]
├── checkout.validate                    12 ms
├── payment.authorize                   760 ms
│   ├── payment-db.read                  18 ms
│   └── provider.authorize               710 ms  [timeout]
└── checkout.write-result                22 ms
```

In this example, the span calling the provider consumes most of the time. On-call can open the trace to inspect span attributes, error status, wait time, and child spans. Traces show where one specific request was slow; metrics show how widespread that slowdown is. A single slow trace rarely justifies a page, whereas rising p95 across many requests can be a reliable alert signal.

### Context propagation and correlation with logs

To link spans across services, components must propagate trace context across HTTP, RPC, or queue boundaries using a uniform mechanism. W3C Trace Context with the `traceparent` header is a common standard. When a service receives a request, it continues the existing trace or starts a new one if no valid context is present.

Logs emitted during span execution should include the matching `trace_id` and `span_id`. From an error log, on-call can open the trace; from an error span, they can query related logs within the same timeframe and trace. Keep ID formats consistent and do not turn these IDs into metric labels.

Span attributes should describe operations and dependencies with controlled values: `service.name`, environment, version, HTTP method, route template, status code, target service name, and error type. Do not put sensitive payloads, tokens, full request bodies, or user identifiers into spans without legitimate need and corresponding safeguards.

### Trace sampling

Traces can generate high data volume. Head sampling decides early when the trace begins, saving resources but risking missed error or slow traces if the sampling decision does not know the final outcome. Tail sampling waits for more information before keeping a trace, prioritizing errors and high latency at the cost of collector memory, compute capacity, and configuration complexity.

Never assume every request has a stored trace. When investigating, know the sampling rate, error or high-latency retention policies, retention duration, and potential trace loss. Metrics must still provide the aggregate view so alerting does not depend on capturing any single sampled trace.

## 5. Events: placing changes and milestones on a timeline

An event is a record of something that happened at a point in time. In operations, events can come from deployment systems, orchestration platforms, services, external providers, or business processes. Examples:

- A new version is deployed or rolled back.
- Timeouts, feature flags, or resource limits change.
- A pod restarts, a node is replaced, or a workload is rescheduled.
- A database fails over its primary, a replica lags, or a region enters failover mode.
- An external provider announces an outage or recovery.
- A reconciliation batch starts, finishes, or fails.

Events help on-call correlate a change with the moment metrics began degrading. If error rates climb right after a rollout, that is a valuable investigation lead. However, a deployment event does not by itself prove the deployment caused the incident. Inspect traces, logs, metrics, and impact scope before concluding or rolling back.

A structured event should contain at minimum:

| Field | Meaning |
|---|---|
| `id` | Unique identifier to distinguish the event |
| `type` | Stable event type, e.g., `deployment.completed` |
| `source` | Component or system emitting the event |
| `subject` | Related resource or target |
| `time` | Timestamp of occurrence with explicit timezone, preferably UTC |
| `data` | Structured payload about the change, outcome, or cause |

Example rollout event:

```json
{
  "id": "evt-20261201-0042",
  "type": "deployment.completed",
  "source": "delivery-platform",
  "subject": "production/checkout",
  "time": "2026-12-01T09:14:00Z",
  "data": {
    "service": "checkout",
    "version": "2.8.1",
    "environment": "production",
    "result": "success",
    "change_id": "release-1842"
  }
}
```

Events can also appear as span events inside a trace—timestamped, attributed annotations attached to an active span. Distinguish those from standalone platform or business events: span events explain a single trace, while standalone events can be searched on a system-wide timeline.

### When should an event generate an alert?

A single event is usually best suited for annotating dashboards or providing context. Only alert directly when the event itself demands action, such as an unplanned failover, a policy-violating failed deployment, or an unauthorized privileged action. If there are simply many restart events, consider aggregating them into a restart count or restart rate metric over a window to set a stable threshold.

For event-based alerts, define the event type, trusted source, uniqueness, duplication risk, arrival ordering, and occurrence timestamp. Pipelines can receive late or duplicate events; use IDs or idempotency keys to avoid firing multiple pages for the same change. System clocks must be synchronized so timelines do not mislead about cause-and-effect order.

## 6. Linking the four signals to investigate an incident

The greatest value emerges when signals can be connected together. Standardize resource attributes across the system, such as:

- `service.name`: stable service name.
- `deployment.environment`: environment such as `production` or `staging`.
- `service.version`: running version.
- `cloud.region` or equivalent region label.
- `k8s.namespace.name` and `k8s.pod.name` when Kubernetes context is needed.
- `trace_id` and `span_id` on logs/traces to correlate a single request.

Not every field belongs on every signal. Metrics should use a low-cardinality label set. Logs and traces can hold richer details per policy. Events need clear source, subject, and timestamp fields. Field names and semantics must be consistent across services so cross-service queries do not have to be rewritten for every team.

A practical investigation workflow can follow this order:

1. **Confirm impact with metrics:** check SLIs, error ratios, latency percentiles, traffic, and scope by region or channel. Verify the alert is still active and has sufficient data.
2. **Place the incident on a timeline with events:** review rollouts, config changes, failovers, traffic shifts, or provider notices around the onset time.
3. **Find representative requests with traces:** open failing or slow traces, identify spans with error status or high duration, and follow dependent services.
4. **Read related logs:** filter by trace ID, span ID, service, version, and time range to inspect error codes and processing details.
5. **Test hypotheses:** compare against a baseline group of normal requests, confirm scope and cause with evidence, then apply the mitigation steps in the runbook.
6. **Confirm recovery with metrics:** verify SLIs return to target for the required duration, backlogs drain, and alerts resolve per recovery conditions.

For example, an alert reports checkout p95 latency rose and payment error ratio breached threshold. Events show a new version deployed a few minutes earlier. Traces point to the payment gateway call span waiting a long time, while logs show rising timeouts in the new version. This chain of evidence helps on-call inspect the recent change and dependency state. After rolling back or applying an approved mitigation, metrics confirm recovery, events record the rollback, and logs and traces verify errors have subsided.

## 7. Designing actionable alerts and notifications

An alert should not attach every log and trace. Notification content should be concise enough for on-call to understand impact and start investigating, with links leading to deeper detail. A useful notification template includes:

| Alert field | Purpose |
|---|---|
| Name and severity | Quickly recognize the situation type and response level |
| Service, environment, region | Identify the scope |
| SLI and current value | Show what is degrading and by how much versus threshold |
| Start time and duration | Assess progression |
| Recent related events | Suggest changes to inspect |
| Metrics dashboard | View trends and scope |
| Logs and traces queries | Investigate a representative request or error group |
| Runbook and owning team | Know the first action and escalation path |

In Alertmanager or equivalent systems, grouping should rely on stable labels like `alertname`, `service`, `environment`, `region`, and `severity` depending on organizational structure. Do not group by `trace_id`, `request_id`, `pod_uid`, or constantly changing labels if the goal is consolidating alerts from the same incident. Overly granular labels defeat grouping and create fragmented notifications.

Inhibition can suppress low-level symptom alerts once a higher-level cause or broader incident alert is confirmed—for instance, during an active regional outage, there is no need to send hundreds of individual instance-disconnected alerts. Inhibition rules must rely on meaningful shared labels and be tested so they never hide an independent incident in another service or region.

Routing should be based on owning service, environment, region, and severity. Alerts requiring immediate intervention go to on-call; monitoring alerts can go to appropriate channels or tickets. Runbooks must clearly state how to confirm impact, which dashboards to open, log/trace queries, events to check, safe mitigations, and escalation criteria. An alert is only valuable when the recipient knows what to do next.

## 8. Controlling telemetry pipeline quality and health

Signals are only useful when emitted, transported, stored, and queried on time. Monitor the telemetry pipeline itself as part of operating the service:

- Metric scrape or export success rate, missing target count, and ingestion lag.
- Dropped log counts, send errors, exporter queue depth, and log write-to-query latency.
- Received trace counts, sampling rates, export errors, and spans dropped due to resource limits.
- Late-arriving events, duplicates, schema errors, or unknown sources.
- Time synchronization state across nodes and services.

Set alerts for telemetry failures that could blind detection. For example, a service emitting no new metrics while traffic persists must be noticed; a collector filling its queue must be addressed before logs and traces are dropped; a rollout event missing a valid timestamp or service owner must be caught in schema validation.

Sampling, filtering, and retention must be designed intentionally. Do not arbitrarily sample logs or traces if doing so wipes out rare error records. You can prioritize retaining errors, slow traces, or high-value event types. Even then, aggregated metrics must remain representative enough to evaluate SLOs even when only a subset of detailed logs and traces is retained.

## 9. Testing the path from signal to on-call

Before putting alerts into production, test both data quality and response flow:

1. **Test instrumentation:** send one successful request, one failing request, and one slow request; confirm metrics increment properly, logs are structured, and traces contain the necessary spans.
2. **Test correlation:** take a trace ID and verify related logs can be found; verify service, environment, version, and timestamps match across backends.
3. **Test events:** emit a sample deployment or config change event; verify dashboards show the exact timestamp and duplicate delivery does not trigger repeat alerts.
4. **Test alert conditions:** emit data breaching the threshold long enough, then return to normal; verify the alert fires and resolves as defined.
5. **Test missing data:** stop or break the exporter in a test environment; verify the system detects telemetry loss instead of silently treating silence as healthy.
6. **Test grouping, inhibition, and routing:** trigger a group of related alerts, confirm notifications group properly, secondary alerts are inhibited only within expected scope, and the on-call team receives the right severity.
7. **Rehearse the runbook:** have an on-call engineer other than the alert author perform impact verification, open dashboards, look up traces/logs, correlate events, and verify recovery.

After the drill, record which signals were missing, which fields were inconsistent, which queries were too slow, which links were inaccessible, and which actions were unclear. Adjust instrumentation, schemas, thresholds, or runbooks, then re-test the affected parts.

## 10. Signal design template for a detection requirement

You can use the template below when designing telemetry for a journey or service:

```text
User journey / impact:
SLI and SLO target:
Required metrics:
  - Name, metric type, unit:
  - Low-cardinality labels:
  - Window and calculation:
Required logs:
  - Event name, severity, error type:
  - Resource attributes:
  - Trace ID / Span ID:
  - Sensitive fields to scrub:
Required traces:
  - Span boundaries and parent-child relationships:
  - Context propagation:
  - Attributes and sampling policy:
Required events:
  - Event type, source, subject, timestamp:
  - Deduplication and late-event rules:
Alert condition and severity:
Grouping, inhibition, and routing:
Dashboards, queries, and runbooks:
Signal and pipeline test scenarios:
Owner and review date:
```

When the design is complete, verify that metrics accurately measure impact and evaluate SLOs; logs carry enough detail to understand an occurrence; traces connect steps across services; events provide a reliable timeline; and all of them share common attributes for correlation. Alerts should rest on stable conditions with clear severity and ownership, while logs, traces, and events help on-call engineers investigate, mitigate, and verify recovery. That is how telemetry becomes an actionable detection and response capability.
