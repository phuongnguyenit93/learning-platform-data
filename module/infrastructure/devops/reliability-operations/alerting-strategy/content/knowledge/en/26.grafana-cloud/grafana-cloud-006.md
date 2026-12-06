# Distinguishing Metric Alerts, Log Alerts, and Cloud Events

An API may gradually slow down over several minutes before returning errors; a log line may immediately record an authentication failure; a cloud provider may emit an event indicating that a region is degraded or a resource was just modified. All three are operational signals, yet they describe different things and differ in latency, reliability, scope, and handling. If you lump them all into one alert category, on-call teams easily miss critical signals, receive duplicate notifications, or mistake a valid administrative change for a service outage.

In DEVOPS_ALERTING_STRATEGY, alerts must help responders understand service health, SLOs, and user impact. With Grafana and cloud platforms, you need to distinguish alerts from metrics, logs, and cloud events, and then correlate them by service, resource, region, and time. This lesson explains how to choose the right signal type, standardize payloads, combine evidence, and route alerts so each one leads to concrete action.

## 1. Three Signal Types Answer Three Different Questions

| Signal Type | Primary Question | Typical Data | Characteristics |
|---|---|---|---|
| Metrics alert | Has a quantitative behavior crossed a threshold or drifted from baseline? | Request rate, error ratio, latency, CPU, queue depth, SLO burn | Time series, aggregatable over windows, measures trends |
| Log alert | Has an event or message pattern occurred at a notable frequency/condition? | Exceptions, authentication failures, database timeouts, audit records | Discrete records, rich context, dependent on logging and query capability |
| Cloud event alert | What did the provider or control plane report has happened or is about to happen? | Resource changes, service health incidents, quota warnings, maintenance, security events | Point-in-time events, typically carrying event ID, resource, account, region, and lifecycle |

Metrics usually show magnitude and trends; logs usually show details of events inside the application; cloud events usually show changes or notices from the external platform. They complement each other. A `database timeout` log does not by itself state the percentage of affected requests; an error-ratio metric measures severity but does not show which query failed; a cloud event about database maintenance explains timing but does not prove the application was impacted.

## 2. Distinguishing Alert, Signal, and Notification

- **Signal** is the observed data: a metric sample, log record, or cloud event.
- **Alert condition** is the logic deciding when a signal deserves attention, e.g., error ratio exceeding a threshold for 5 minutes.
- **Alert instance** is a specific state of the condition for a set of labels/resources.
- **Notification** is the message sent to a person or receiving system.
- **Incident** is the coordinated effort to handle an issue; one incident may link multiple alerts and multiple signals.

A cloud event does not automatically have to become a page. For example, a tag modification may only need an audit log. A provider event reporting a regional cloud outage may open an incident or escalate alerts if a service runs in that region. Similarly, a single exception in logs may not require paging if the request retried successfully and the SLI remains healthy.

Do not use notification count as a measure of incident count. One incident can produce multiple metric alerts, log alerts, and cloud events; grouping and correlation link them together without discarding source evidence.

## 3. Metric Alerts: Measuring Magnitude and Trends

Metrics are timestamped measurements, typically stored as time series consisting of a metric name, labels, and values. They excel at answering quantitative questions:

- Is the error ratio breaching the SLO?
- Is p95 latency rising quickly or gradually?
- Has the request rate shifted compared to baseline?
- Are CPU throttling, memory pressure, queue age, or connection pools nearing saturation?
- How many requests, jobs, or users are impacted?

Metrics suit alerts with conditions evaluated steadily over time windows, rates, percentiles, burn rates, or resource thresholds. They make dashboarding and trending straightforward, though they only measure what instrumentation exports. If an application emits no business-outcome metric, a clean CPU dashboard does not prove transactions are succeeding.

### PromQL Example: Error Ratio

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="production",
    code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(http_requests_total{environment="production"}[5m])
  ),
  1e-9
)
```

This expression returns the HTTP 5xx request ratio by `service` and `region` when the metric carries those labels. Define eligible requests clearly, exclude health checks or internal traffic outside the SLI, and add a sample-volume guard for low-traffic services.

### Alert Rule Example

```yaml
groups:
  - name: service-sli
    rules:
      - alert: ServiceErrorRatioHigh
        expr: service:error_ratio:rate5m > 0.02
        for: 5m
        labels:
          severity: page
          signal_type: metric
          team: checkout-oncall
        annotations:
          summary: "Error rate for {{ $labels.service }} elevated in {{ $labels.region }}"
          description: "Cross-check SLI, request volume, traces, and dependencies."
          runbook_url: "https://runbooks.example/service-error-rate"
```

The recording rule name and 2% threshold are only examples. For SLOs, prefer multi-window burn-rate alerts or conditions reflecting error-budget consumption rather than a single static threshold across every service.

## 4. Log Alerts: Detecting Event Patterns and Root-Cause Details

Logs are event records typically containing a timestamp, severity, message, and structured fields such as `service`, `trace ID`, `request ID`, `resource`, or `error code`. Log alerts are useful when detecting:

- A specific exception type or authentication failure.
- Increasing timeouts/retries within a window.
- An unusual message appearing across multiple instances.
- Sensitive audit events such as permission changes, resource deletions, or failed logins.
- A business step or background task logging failure states not yet captured by metrics.

Logs carry rich context, but they often have high cardinality, large volume, and may experience sampling, drops, or ingest lag. An absent log does not prove an event did not occur; the logging pipeline itself might be broken. Conversely, one error can be logged at multiple layers, producing thousands of records for a single request.

### LogQL Example with Loki

Counting checkout timeout errors over 5 minutes:

```logql
sum by (service, region) (
  count_over_time(
    {environment="production", service="checkout"}
      |= "database timeout" [5m]
  )
)
```

If JSON logs include `level` and `error_code` fields, parse and filter by field:

```logql
sum by (service, region) (
  count_over_time(
    {environment="production", service="checkout"}
      | json
      | level="error"
      | error_code="DB_TIMEOUT" [5m]
  )
)
```

Parser syntax and fields depend on log format. For structured logs, filter by low-cardinality labels first, then parse required fields. Never turn `request ID`, `user ID`, raw URLs, or free-form exception text into high-cardinality Loki labels.

### Log Alerts Do Not Replace SLI Metrics

A `payment failed` log may appear even when a request succeeded on retry; one error may be logged twice by client and server; log sampling can drop a fraction of entries. Use business-outcome metrics to measure failed transaction ratios, and use logs to uncover error codes, dependencies, or specific request details.

## 5. Cloud Events: Signals from the Control Plane and Provider

A cloud event is a notification emitted by a cloud platform or service when an event, state change, or notice affects resources. Common categories:

- **Resource lifecycle:** instances, load balancers, databases, volumes, or clusters created, deleted, stopped/started.
- **Configuration/control-plane change:** security groups, IAM policies, route tables, firewalls, secrets, or managed service settings modified.
- **Service health:** provider notices of outages, degraded services, maintenance, or regional incidents.
- **Quota/capacity:** limits nearly reached, quota denials, capacity constraints, or provisioning failures.
- **Security/audit:** permission changes, access keys, policies, logins, or unusual administrative actions.
- **Billing/operational notice:** cost changes, subscriptions, licenses, or lifecycle notices.

Cloud events typically include an event ID, account/project/subscription, resource ID, region, event type, severity, timestamp, and status. Some events are one-shot notifications; others have lifecycles such as `open`, `investigating`, `resolved`, or `closed`. Understand each provider's semantics before mapping them to incident states.

### Examples of Cloud Event Sources

| Platform | Common Sources/Products | Signal Type |
|---|---|---|
| AWS | EventBridge, AWS Health, CloudTrail | Service health, scheduled changes, resource/API activity, audit events |
| Microsoft Azure | Azure Event Grid, Activity Log, Service Health, Resource Health | Resource operations, subscription activity, provider health/advisories |
| Google Cloud | Cloud Audit Logs, Service Health, Pub/Sub integrations | Admin/data-access audits, service incidents/advisories, event notifications |

Service names, schemas, filtering capabilities, and latency depend on the provider, region, and account configuration. Do not assume all events are forwarded to Grafana automatically; configure the proper integration, event bus, webhook, or collector and verify permissions.

## 6. Distinguishing Cloud Audit Events from Cloud Health Events

Both groups are often casually called "cloud events," but they mean different things:

- **Audit events** record actions or access: who called an API, which policy changed, which resource was deleted. They are evidence of an operation, not automatic proof a service is broken.
- **Health events/advisories** are issued by the provider regarding service status, region health, maintenance, or platform issues. They may impact workloads, but you must determine which resources actually depend on them.
- **Resource state events** signal resource state transitions, e.g., VM stopped or deployment operation failed. Cross-check against desired state and service ownership.

For example, CloudTrail/Azure Activity Log/Cloud Audit Logs records that a security group was modified. That is an audit signal; it only becomes an actionable alert if the change was unauthorized, violated policy, or disrupted connectivity. A provider health advisory stating a regional database service is degraded may warrant immediate warning to owners using that database, even before application error metrics rise.

Never page solely on a valid `CreateResource` or `UpdatePolicy` event. Classify actor, action, resource, approval/change reference, and anomaly level. Conversely, do not ignore audit events just because SLIs have not moved; an unauthorized IAM change may be a security risk requiring independent response.

## 7. Comparing Latency, Coverage, and Reliability

| Attribute | Metrics | Logs | Cloud Events |
|---|---|---|---|
| Granularity | Usually pre-aggregated by labels | Detailed per record/request | Per event/resource/action |
| Frequency | Continuous at scrape/push intervals | Driven by emitted activity | Event-driven; can be sparse or bursty |
| Latency | Scrape/evaluation/remote-write delay | App buffer, shipper, ingest, and query delay | Provider delivery/event bus/webhook delay |
| Completeness | Depends on instrumentation and scraping | Subject to sampling/drops/parse failures | Depends on event type, account/region, and subscriptions |
| Correlation | Strong for trends, rates, and SLOs | Strong for request/trace/error context | Strong for change, resource, and provider timelines |
| Common false positives | Poor thresholds, low samples, scrape artifacts | Repeated logs, handled exceptions, bad parsers | Authorized events, duplicate events, stale states |
| Common false negatives | Missing metrics or over-aggregation hiding errors | Sampling/drops, schema changes, broken log pipeline | Misconfigured subscriptions/filters, missing permissions, unforwarded events |

No single signal type is always more reliable than the other two. Record occurrence time (`event_time`), ingest time (`ingest_time`), and evaluation time (`evaluated_at`) whenever possible. Differences among them reveal pipeline lag rather than mistaking late events for brand-new incidents.

## 8. Standardizing Metadata for Correlation

To link metrics, logs, and cloud events, standardize metadata fields:

| Field | Purpose |
|---|---|
| `service` | Service name in the service catalog |
| `environment` | `production`, `staging`, or agreed environment name |
| `region` / `zone` | Geographic/infrastructure scope |
| `cloud_account` / `project` / `subscription` | Management account boundary |
| `resource_id` | Normalized provider resource ID |
| `owner_team` | Responsible team |
| `event_type` / `signal_type` | Metric, log, audit, health, resource lifecycle, etc. |
| `severity` / `urgency` | Response level and SLA |
| `event_id` / `correlation_id` | Event identifier or correlation chain |
| `trace_id` / `request_id` | Request linkage when available |
| `occurred_at` / `observed_at` | Source timestamp and system observation timestamp |

Keep `resource_id` and `event_id` in event/log payloads or annotations when they have high cardinality; there is no need to turn every value into a metric label. Metric labels should stay stable with bounded cardinality. For cloud resources, maintain a mapping from resource ID to service/owner in an inventory instead of attaching thousands of dynamic labels to time series.

## 9. Correlating All Three Signal Types in an Incident

A practical technique is building a shared timeline:

```mermaid
flowchart TD
    A[Metrics: latency/error/saturation changes] --> D[Correlation by service, resource, region, and time]
    B[Logs: exceptions, timeouts, request context] --> D
    C[Cloud events: maintenance, resource changes, provider health] --> D
    D --> E{Evidence of user impact?}
    E -- Yes --> F[Page/Incident per SLO and urgency]
    E -- Unclear --> G[Investigate, check probes and telemetry freshness]
    F --> H[Runbook, owner, and action]
    G --> H
```

Example of a managed database service in `region-a`:

1. A cloud health event reports database maintenance or a degraded state at 10:00.
2. Service metrics begin showing rising DB connection wait and p95 latency at 10:02.
3. Logs record `connection reset` and timeouts on checkout requests at 10:03.
4. The SLI error ratio breaches its threshold at 10:04.

The cloud event supplies context, metrics quantify impact, and logs provide failure details. When all three align on resource, region, and timeline, the database hypothesis grows stronger. Still, verify via traces, provider status, and the service runbook; proximity in time alone does not prove causality.

## 10. Choosing Alert Types by Operational Goal

| Goal | Preferred Source | Reason |
|---|---|---|
| Protecting SLOs and user journeys | Metrics/SLI | Measures ratios and latency over eligible requests |
| Detecting rare specific failures | Logs or event-based rules | Can catch exception/security patterns before aggregate ratios rise |
| Knowing about provider maintenance/outage | Cloud health events | Official information from the provider |
| Detecting unauthorized infrastructure changes | Audit/cloud events | Contains actor, action, and affected resource |
| Tracking capacity trends | Metrics | Provides time series, forecasts, and headroom |
| Investigating a specific failing request | Logs + traces, alongside metrics | Links request ID/trace ID and spans |
| Detecting deleted/stopped resources | Cloud resource events + desired-state metrics | Compares actual state against desired state |

One source may initiate an alert without being the only source used to decide severity. For example, an `OutOfMemoryError` log can raise an immediate warning, while paging depends on restarts, error ratio, or service availability depending on impact.

## 11. Designing Metric Alerts in Grafana

Grafana Alerting can evaluate queries from Prometheus or other data sources, apply expressions/reduce steps, and produce alert rules. When designing:

- Choose metrics representing user impact or a failure mode with a clear action.
- Use windows long enough to avoid single-sample noise without delaying detection excessively.
- Pick `for`/pending periods matched to impact speed; avoid long delays for sudden outages.
- Attach stable labels such as `service`, `environment`, `region`, `team`, and `severity`.
- Add `summary`, `description`, dashboard, and runbook URL annotations.
- Configure no-data/error behavior intentionally; lost data must never default to healthy.
- Test queries returning multiple series, empty series, and stale series.

For instance, a latency rule can track p95 by route and region. Ensure histogram buckets have enough resolution around the SLO threshold and compute quantiles from summed buckets rather than averaging per-instance p95s.

## 12. Designing Log Alerts in Grafana Loki

Log alerts are typically built from LogQL queries and range aggregations. Principles:

- Prefer JSON or structured logging with stable fields.
- Filter using low-cardinality labels before parsing.
- Count over windows and group by `service`/`region`/`error_class` as needed.
- Avoid alerting directly on raw messages containing dynamic text.
- Use count/rate thresholds and sample volume; a single record should page only if it is genuinely critical and reliable.
- Monitor ingestion lag, dropped entries, and pipeline health so you know when log alerts go blind.
- Link log alerts to trace IDs or request IDs in the investigation system when available.

Example alert for repeated authentication failures:

```logql
sum by (service, region) (
  count_over_time(
    {environment="production", service="identity"}
      | json
      | event="authentication_failed" [5m]
  )
) > 100
```

The threshold of 100 is illustrative. For security alerts, segment by actor/source, account, outcome, and action type while protecting personal data. Certain behaviors may require security alerts even before SLOs are affected; route to security/on-call per policy.

## 13. Ingesting Cloud Events Safely and Reliably

Cloud events can arrive via event buses, webhooks, Pub/Sub, Event Grid, EventBridge, audit log sinks, or provider integrations. An ingestion pipeline should include:

1. Authenticating the sender using provider mechanisms, signatures, or workload identity.
2. Validating schema/version and supported event types.
3. Normalizing account/project, region, resource ID, event type, severity, and timestamp.
4. Retaining raw payloads under access control for investigation; never log secrets.
5. Deduplicating by event ID or a stable provider key.
6. Handling delayed, duplicated, or out-of-order events.
7. Tracking ingestion failures, subscription lag, dead-letter queues, and permission errors.
8. Mapping resources to service owners before routing.

Never trust a payload simply because it hit an endpoint named after a provider. Verify identity, account scope, and origin. An unauthenticated public webhook without signature checks can be spoofed to trigger false pages or mark resources degraded.

## 14. Handling Duplicates, Out-of-Order Delivery, and Event Lifecycles

Event buses typically provide at-least-once delivery or retry when receivers time out. Consequently, the same event can arrive multiple times. Use `event_id`/provider event keys for idempotency; do not open a new incident on every redelivery.

Some providers emit multiple events across one issue's lifecycle: `opened`, `updated`, `investigating`, `resolved`. Update the same incident/correlation record when events share the same provider incident ID. Do not treat a late `resolved` event as proof the service is healthy if metrics still breach the SLO.

For events without a stable ID, compute a fingerprint from stable fields such as provider, account, resource, event type, and normalized source timestamp. Set a dedup-key TTL long enough to cover retry windows. Retain raw events and processing states to investigate dropped events.

## 15. Correlation and Grouping in Grafana Alerting

Grouping batches multiple alert instances sharing the same owner/action into a single notification. Correlation links metrics, logs, and cloud events sharing a service/resource/time window. Preserve each signal's origin so responders know what triggered the alert.

Useful correlation dimensions:

- `service` + `environment` + `region`.
- `resource_id` or `cluster`/`node` when investigating infrastructure.
- Incident/change ID or provider event ID.
- Time window accounting for event time and ingestion delay.
- Trace/request ID for a specific transaction.

Do not group every event from an entire cloud account into one notification; one account can contain thousands of independent resources. Do not deduplicate two events sharing a resource ID if they represent distinct actions/incidents. Nor should a security log alert be grouped into a capacity warning where responders might overlook the security action.

## 16. Classification and Routing Examples

| Signal | Interpretation | Suggested Route |
|---|---|---|
| Error ratio breaches SLO for 5 minutes | Active user impact | Service on-call page |
| CPU utilization rises while latency/errors stay normal | Capacity watch | Dashboard/ticket for platform owner |
| Single log exception that retried successfully | Diagnostic signal | Log explorer; do not page by default |
| Spike in log authentication failures from one source | Security signal | Security/on-call per severity |
| Provider health event flags degraded region used by service | External dependency risk/impact | Platform + service owner; escalate per SLI |
| Cloud audit event deletes production database outside change window | Dangerous administrative action | Immediate security/platform incident |
| Cloud event announces approved scheduled maintenance | Change context | Ticket/change timeline; page only if impact breaches policy |
| Cloud event reports rejected quota request | Provisioning/capacity issue | Service/platform owner; page if affecting scaling or recovery |

Routing must depend on signal type, severity, service ownership, and impact. `signal_type=cloud_event` alone does not dictate page urgency; an audit event can be far more severe than a service health advisory depending on content and scope.

## 17. Avoiding Common Traps

- **Paging on every log error:** logs can duplicate, represent handled errors, or cause no user impact.
- **Treating log absence as healthy:** the log pipeline may be dropping data.
- **Treating provider-accepted delivery as service health:** successful event delivery says nothing about whether workloads are serving traffic.
- **Treating every cloud audit event as an incident:** routine authorized actions will drown out real issues.
- **Ignoring audit events because SLIs look normal:** unauthorized IAM or security-group edits may demand action before impact appears.
- **Using overly broad metric aggregations:** hides failures in a single region or route.
- **Using high-cardinality labels:** strains Prometheus/Loki resources and destabilizes queries.
- **Failing to deduplicate events:** creates duplicate incidents for the same provider event.
- **Failing to handle out-of-order events:** stale states overwrite newer states.
- **Grouping across unrelated owners:** puts unrelated actions into one notification.
- **Not monitoring the telemetry pipeline:** metrics/logs/events vanish while dashboards appear normal.
- **Discarding raw evidence:** makes investigation hard when only normalized summaries remain.

## 18. End-to-End Testing Across All Three Alert Types

Before expanding integrations in production, test both payloads and delivery paths end-to-end:

1. **Metric threshold:** inject test data above threshold; verify rule firing, labels/annotations, and routing.
2. **Metric no-data:** stop scraping or drop series; verify no-data/telemetry alerts are not treated as healthy.
3. **Log pattern:** emit structured logs matching the query; verify parser, time window, count, and service labels.
4. **Log duplicate:** emit the same exception across multiple layers; confirm grouping prevents redundant pages.
5. **Log pipeline outage:** stop the shipper or induce ingestion lag; verify log-pipeline health alerting.
6. **Cloud resource event:** modify a resource in a sandbox; verify event authentication, normalization, and owner routing.
7. **Cloud audit event:** test one authorized action and one policy-blocked action; confirm classification and actor/resource retention.
8. **Provider health lifecycle:** replay `opened`/`updated`/`resolved`; confirm the same incident updates in order.
9. **Duplicate delivery:** send the same event ID multiple times; verify idempotency with no duplicate incidents.
10. **Out-of-order delivery:** send an older event after a newer one; confirm state does not regress.
11. **Cross-signal correlation:** generate a cloud event, metric symptom, and log error in the same window; confirm dashboards/timelines link the right resource and service.
12. **Independent signal:** trigger a security log alert while metric SLIs stay normal; verify the security route still fires.
13. **Missing owner mapping:** send an event for an unowned resource; confirm it enters triage rather than being dropped.
14. **Delivery failure:** simulate receiver timeouts or provider API errors; confirm retries, dead-letter handling, and pipeline alerting.
15. **Recovery:** restore the service and emit a resolved event; verify alerts/incidents close only when real conditions recover.

Measure detection latency, ingestion latency, event-to-alert latency, duplicate rate, unowned alert count, unactionable log-alert ratio, telemetry gap count, and time from alert to ACK. Track these separately per signal type to pinpoint which pipeline delays detection or injects noise.

## 19. Specification Template for a Multi-Source Alert

```text
Alert / incident name:
Signal type: metric / log / cloud audit / cloud health / resource event
Data source and pipeline owner:
Service / environment / account / project / region:
Resource ID or event reference:
Trigger condition / query / event type:
Event time, observed time, and ingestion time:
Severity / urgency / user impact:
Related SLO/SLI or policy:
Log fields / metric labels / cloud event fields to preserve:
Correlation key / dedup key:
Grouping / inhibition conditions:
Owner team and receiver:
Dashboard / log query / trace / cloud console link:
Runbook and first action:
No-data, stale-data, and pipeline-failure behavior:
Retry / duplicate / out-of-order handling:
Acknowledge and resolve conditions:
Test scenarios:
Review date and approver:
```

Before enabling any alert type, confirm which operational question the signal answers, whether the source is collected completely and freshly enough, whether records/events carry metadata tying them to a service and owner, whether the logic handles duplicates, no-data, and late arrivals, and whether notifications drive concrete actions. Metrics quantify impact, logs reveal event details, and cloud events supply platform and resource-change context. When all three are linked without being conflated, Grafana and cloud observability produce quieter, easier-to-investigate, and far more reliable alerts.
