# Dashboards, Alerts, and Thresholds Tied to User-Facing Symptoms

Tracing platform dashboards and alerts are useful only when they help operations teams recognize user impact and find root causes. An alert like high Jaeger CPU may indicate resource pressure, yet it does not show whether users are experiencing slowdowns or errors. Conversely, a rising service error rate can directly harm customers even while Jaeger Pods remain completely healthy.

With Jaeger v2, design two linked observation layers: an application symptom layer tracking error rates, latency, and traffic; and a tracing pipeline health layer tracking OTLP receivers, processors, exporters, storage, and the Query service. Prioritize alerting on user symptoms while using Jaeger's internal metrics to explain why trace data might be missing or queries might be slow. Tie thresholds to SLIs/SLOs, baselines, evaluation windows, and urgency rather than picking arbitrary numbers.

## 1. Start from User-Facing Symptoms

Users do not care whether Jaeger CPU is at 70% or 90%; they care whether requests succeed, responses are fast, and features remain available. Therefore, service-level dashboards should begin with these questions:

- Can users invoke core functionality?
- Is the failed request rate exceeding acceptable limits?
- Are slow requests affecting a significant share of users?
- Has traffic dropped abnormally or surged past capacity?
- Is the incident affecting one service, one region, or the entire system?

Common signals follow RED:

- **Rate:** request or operation throughput.
- **Errors:** count and ratio of failed requests.
- **Duration:** latency, typically inspected at p50, p95, and p99.

Supplement with availability, saturation, queue age, and business outcomes. For critical services, define upfront which requests count toward SLIs, which errors count as user-impacting, and what the latency budget is.

## 2. Distinguishing Application Symptoms from Jaeger Health

Two dashboards should answer two distinct sets of questions:

| Application symptoms | Jaeger health |
|---|---|
| Request error ratio rising | OTLP refused spans rising |
| p95/p99 latency rising | Query API latency rising |
| Request rate dropping abnormally | Receiver/exporter throughput dropping |
| Users unable to complete actions | Storage write/query errors |
| A dependency slows requests | Exporter queue or Kafka lag growing |
| SLO burn rate rising | Collector/Jaeger restarts, OOMs, or disk pressure |

If applications return errors while the Jaeger pipeline is healthy, inspect spans to pinpoint the failing service or dependency. If applications are healthy while the Jaeger exporter fails, user experience may not be immediately affected, yet incident investigation capability is degraded. Both situations require alerts, though with different priorities.

Jaeger self-monitoring does not replace direct application metrics. SPM or span metrics can assist service analysis, yet if traces are sampled or ingestion breaks, span-based SPM can miss data too. For critical SLOs, use application metrics or gateway metrics as the primary measurement source, then use Jaeger to drill down.

## 3. Turning SLIs and SLOs into Alerts

An SLI measures how well users are served. An SLO is the target objective for an SLI over a time window. Example:

| SLI | How measured | Illustrative SLO |
|---|---|---|
| Availability | Valid requests not returning service-caused errors | 99.9% over 30 days |
| Latency | Requests completing below defined threshold | 95% under 300 ms |
| Successful checkout | Transactions completing successfully | 99.5% over 7 days |

These figures are illustrative examples, not default recommendations. Each service needs SLOs grounded in user expectations, architecture, cost, and operational agreements.

Never alert on every brief instant an SLI dips past a threshold. Alerts should reflect error budget burn rate and remaining time before the SLO risks breaching.

### Error Budgets and Burn Rates

The error budget is the amount of errors or unavailability permitted by an SLO. Burn rate expresses how fast the error budget is being consumed compared to the expected steady pace.

For example, a 99.9% availability SLO allows a 0.1% error budget over the SLO window. If over a short interval the system burns budget many times faster than normal, you must alert even if an absolute error rate has not crossed a static threshold.

Burn rate is effective because it combines error severity with duration. A single error on a low-traffic service does not necessarily warrant paging; sustained or fast-growing errors on a high-traffic service require urgent response.

## 4. Choosing Thresholds Based on Impact and Baselines

Alert thresholds should be grounded in:

1. SLOs or latency/error budgets.
2. Hourly, daily, and traffic-cycle baselines.
3. Proportion of affected requests, not just raw counts.
4. Symptom persistence over time.
5. Criticality of the service and user journey.
6. Early detection before users report failures.

Static thresholds are easy to understand and stable, fitting clear SLOs. Dynamic thresholds or anomaly detection can spot baseline shifts, yet require controlling seasonality, missing data, and false positives. Never use an anomaly detector as the sole paging source without evaluating alert quality.

### Adding a Traffic Floor

Error ratios can spike sharply when request volume is tiny. For instance, one error out of two requests yields a 50% error ratio, which hardly proves a widespread outage. Alerts should pair error ratios with a minimum request rate or minimum error count within the window.

Logic example:

~~~text
Alert when:
  error_ratio > 5%
  AND request_rate > 10 requests/second
  FOR 5 minutes
~~~

This merely illustrates combining conditions. The 5%, 10 requests/second, and 5-minute values must be tuned to your actual SLOs and traffic.

## 5. Overview Dashboard for On-Call Engineers

A service-level dashboard should make impact clear within seconds. A helpful layout:

1. **SLO status:** availability, latency objectives, and remaining error budget.
2. **RED:** request rate, error ratio, and p50/p95/p99.
3. **Blast radius:** service, region, zone, version, or tenant where access controls permit.
4. **Dependencies:** downstream services, databases, queues, and external APIs.
5. **Recent changes:** releases, config changes, rollouts, and feature flags.
6. **Investigation links:** detailed dashboards, logs, and Jaeger traces.

Panels must share the same time range and timezone. Add deployment or incident annotations so operators can align symptom onset against system changes.

Avoid crowding the top of user-facing dashboards with resource charts. CPU, memory, GC, thread pools, and disk belong on service diagnostic dashboards; they help explain causes after symptoms are identified.

## 6. Jaeger Health Dashboard

A dedicated dashboard for Jaeger/Collector should show whether the pipeline steadily ingests, processes, stores, and queries traces.

| Section | Recommended panels |
|---|---|
| Ingestion | OTLP request rate, accepted/refused spans, request errors |
| Processing | Processor drops, memory limiter refusals, batch/queue state |
| Export | Sent spans, send failures, retry rate, queue utilization |
| Storage | Write latency/errors, connection health, disk/PVC usage |
| Query | Query rate, latency, errors, timeouts |
| Runtime | CPU, memory, GC, restarts, OOMKilled |
| Buffer | Kafka lag, partition health, persistent queue disk usage if used |

Exact metric names depend on the Jaeger v2 distribution, OpenTelemetry Collector version, and bundled exporters. Inspect the metrics endpoint of your exact image before building dashboards. Avoid copying metric names from another Collector release and assuming they exist in your Jaeger deployment.

Health dashboards need alerts for telemetry loss. For example, high receiver accepted spans paired with falling exporter sent spans and rising queues may indicate a slow or unavailable backend.

## 7. SPM Dashboards and Trace Linking

Service Performance Monitoring can use span metrics to present RED by service and operation. Typical panels include:

- Request/operation rate by service.
- Error count and error ratio.
- Duration histograms and percentiles.
- Top operations by latency or errors.
- Comparisons across services or environments.

Span-based SPM is affected by sampling and filtering. If only error or slow traces are kept, metrics computed from retained spans do not represent total traffic. For SLO metrics, prefer metrics measured directly at applications/gateways or ensure the span metrics pipeline receives complete data by design.

From panels featuring exemplars or trace references, operators can open sample traces. Links should preserve service, environment, and time window to land on the right data. Trace IDs must never become metric labels because cardinality will explode.

## 8. Using Traces to Find Root Causes After Alerts Fire

When an alert reports rising p95 latency:

1. Identify the affected service and operation.
2. Compare latency across versions and environments.
3. Search for slow traces within the exact time range.
4. Open trace waterfalls to see which spans dominate duration.
5. Check downstream calls, databases, queues, or locks.
6. Compare successful traces against failed traces.
7. Correlate logs sharing the same trace ID.

When an alert reports rising error ratios:

- Filter traces with span status `ERROR`.
- Inspect exceptions/events and status descriptions.
- Identify the first service emitting the error.
- Separate root errors from errors propagated from dependencies.
- Check whether retries are inflating latency or generating duplicate requests.

Traces explain individual requests. Metrics show overall scope and trends. Never conclude an entire service is failing from a single anomalous trace.

## 9. Designing Alerts for the Jaeger Pipeline

Not every internal alert needs to page. Classify by impact:

| Level | Examples | Action |
|---|---|---|
| Critical | Query service down, storage unable to write, widespread trace ingestion outage | Page on-call immediately |
| High | Sustained exporter failures, queue near full, Kafka lag exceeding outage budget | Urgent investigation |
| Warning | High CPU or memory with no request/queue impact yet | Monitor and address during business hours |
| Informational | Single retry or completed rollout drain | Log without paging |

Severity must reflect tracing platform SLAs and incident investigation requirements. If losing traces violates audit or incident response mandates, priority may be higher than for a best-effort debugging system.

### Data Loss Alerts

Conditions worth monitoring:

- Continuously rising refused/dropped spans.
- Exporter send failures exceeding thresholds.
- Queue utilization near 100% or emerging enqueue failures.
- Consumer lag growing fast with backlog time exceeding retention budgets.
- Storage write errors or full disks.
- Repeated Jaeger Pod restarts/OOMs.
- Sharp increases in Query error rates or latency.

Never alert merely because a single retry occurred. Retries are normal behavior in distributed systems; alerts should evaluate rates, sustained duration, and recovery ability.

## 10. PromQL Examples for Application Symptoms

The queries below illustrate calculation patterns rather than guaranteeing metric availability in every environment. Replace metric and label names with actual data from application instrumentation or span metrics.

Error ratio:

~~~promql
sum(rate(http_server_request_duration_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_request_duration_seconds_count[5m]))
~~~

Request rate:

~~~promql
sum by (service_name) (
  rate(http_server_request_duration_seconds_count[5m])
)
~~~

p95 latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

When using spanmetrics, counter, histogram, and status label names may differ. Verify units, temporality, aggregations, and label mappings. If the denominator is 0, error ratio expressions return `NaN` or drop series; dashboards should display a distinct no-traffic state.

## 11. PromQL Examples for Exporter Health

The Collector typically exposes metrics for sent spans and export errors, though metric names depend on version. Below are conceptual query forms; substitute actual names from your live exposition:

~~~promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
~~~

And export failure ratio:

~~~promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_exporter_sent_spans[5m]))
  +
  sum(rate(otelcol_exporter_send_failed_spans[5m])),
  1
)
~~~

Metric names and retry counting can vary across Collector releases. Some exporters emit request-based metrics instead of span-based metrics. Read `HELP`/`TYPE`, labels, and units before using formulas. If an exporter queue is retrying, never sum or compare counters with differing semantics as if they shared units.

## 12. Multi-Window and Multi-Burn-Rate Alerting

Short windows catch incidents quickly yet are noisy; long windows are steadier yet react slower. Multi-window alerts combine multiple windows to verify both recent error burn rates and sustained trends.

A common design:

- A short window to catch very high burn rates.
- A longer window to confirm errors are not a transient spike.
- A traffic floor condition to prevent firing when requests are near zero.
- Grouping by service and environment to avoid spawning hundreds of isolated alerts.

Never copy burn-rate thresholds verbatim from another organization. Compute them from your service's SLO, evaluation window, error budget, and acceptable detection time.

## 13. Alerts Must Be Actionable

A good alert helps on-call quickly know:

- Which symptom is occurring?
- Which service, operation, and environment are affected?
- When did it start and how long has it lasted?
- What is the impact on SLOs or error budgets?
- Which dashboard provides deeper context?
- Which runbook guides initial investigation?
- When should a dependency or platform team be engaged?

Example alert content:

~~~text
Alert: CheckoutHighErrorRate
Service: checkout-api
Environment: production
Symptom: Error ratio exceeded SLO threshold for 5 minutes
Impact: Checkout requests are at risk of failing
Links: Service dashboard | Jaeger search | Runbook
First action: Compare error traces against successful traces in the same time window
~~~

Never embed trace payloads, user identifiers, or sensitive data inside alert messages. Provide access-controlled links to open logs and traces.

## 14. Grouping, Deduplication, and Inhibition

A single database failure can trigger alerts across multiple services simultaneously. If each service pages separately, on-call receives duplicate notifications. Alertmanager or alert-routing tools can group by cluster, environment, dependency, or incident fingerprint.

Principles:

- Group symptoms sharing a likely common cause.
- Keep affected services/operations listed inside alert details.
- Deduplicate repeated alerts from the same incident.
- Use inhibition to suppress secondary alerts once a root-cause alert is active.
- Never inhibit telemetry-loss alerts if doing so hides investigative blindness.

For example, when the storage backend is down, multiple exporter failure alerts can be grouped under one storage incident. However, user-facing error-rate alerts must still remain visible to show actual impact.

## 15. Avoiding Alert Fatigue

Common causes:

- Overly short evaluation windows.
- Missing traffic floors.
- Thresholds unaligned with baselines or SLOs.
- Alerting on CPU/memory without user symptoms.
- Metric resets after restarts when rules omit proper `rate`/`increase`.
- Missing data misinterpreted as zero.
- Sampling or scrape failures causing missing metrics.
- Brief deployments causing valid spikes.

Distinguish no-data from zero. If the metrics backend fails to scrape, charts go blank; that does not mean request rate equals zero. Create dedicated alerts for scrape targets down or unavailable telemetry pipelines.

Backtest alerts against historical data and failure simulations before paging. Track non-actionable alerts and tune rules from on-call feedback.

## 16. Linking Dashboards to Logs and Traces

A strong dashboard offers direct paths to detailed evidence:

- From service panels to log queries scoped by service and time range.
- From exemplars or trace IDs to Jaeger traces.
- From exporter error panels to Jaeger/Collector logs.
- From storage error panels to backend dashboards.
- From alerts to runbooks and incident records.

Preserve consistent time ranges when pivoting across tools. If a link passes only a trace ID without environment or tenant, users may open the wrong instance. Never put credentials in URLs.

## 17. Runbooks for Common Scenarios

### Rising Application Error Rate

1. Confirm error ratio and count of affected requests.
2. Check deployment annotations and recent changes.
3. Search failed traces by service/time range.
4. Locate the first span carrying status `ERROR`.
5. Inspect dependencies and correlated logs.
6. Apply rollback or mitigation per service runbook.

### Rising p95/p99 Latency

1. Identify affected operations and regions.
2. Compare p50 against p95/p99 to see if all traffic slowed or only the tail.
3. Open slow traces and examine span durations.
4. Check databases, queues, networks, and downstream calls.
5. Correlate service CPU, saturation, and connection pools.

### Rising Exporter Failures or Queues

1. Check storage/Kafka availability.
2. Inspect exporter logs and retry errors.
3. Check queue capacity and backlog growth rate.
4. Estimate time until queue exhaustion or retention expiration.
5. Restore backend or apply controlled ingest throttling.
6. Verify test traces write and query cleanly after recovery.

### Slow Query API

1. Confirm whether all queries or specific query types are affected.
2. Check time ranges, limits, and filter cardinality.
3. Check storage latency and shard/partition health.
4. Check Query service CPU/memory and concurrency.
5. Verify the query path with a test trace after remediation.

## 18. Auditing Alert Quality

Periodically review:

- Do alerts catch incidents before or alongside user reports?
- Are any alerts firing without requiring action?
- Are any user-facing symptoms missing alert coverage?
- Do thresholds still fit current traffic and SLOs?
- Do runbooks point to the right dashboards and data?
- Does alert grouping mask an impacted service?
- When Jaeger loses telemetry, does an independent alert detect it?

After every incident, update SLIs, thresholds, evaluation windows, dashboards, and runbooks using real data. Never raise thresholds solely to lower alert counts if doing so hides user impact.

## 19. Deployment Checklist

Before promoting dashboards and alerts to production:

- SLIs/SLOs are defined around user journeys.
- RED metrics derive from sources with clear semantics.
- Application symptoms and Jaeger self-health have separate dashboards.
- SPM explicitly notes the effects of sampling/filtering.
- Thresholds tie to SLOs, baselines, traffic floors, and durations.
- Latency uses appropriate histograms/percentiles.
- No-data is distinguished from zero.
- Exporter failures, queue pressure, storage, and Query have alerts.
- Alert severities reflect user impact and recovery time.
- Grouping/deduplication never hides critical symptoms.
- Every alert specifies an owner, dashboard, runbook, and first action.
- Log/trace links preserve environment/tenant and never contain credentials.
- Rules are tested against historical data or failure scenarios.
- Post-incident review and threshold-tuning processes exist.

## 20. Conclusion

Dashboards and alerts should start from user-facing symptoms: failed requests, rising latency, reduced availability, or incomplete journeys. SLIs/SLOs and error budgets provide the basis for choosing thresholds; traffic floors, evaluation windows, and grouping curb noise. Jaeger health dashboards track ingestion, processing, storage, and query capabilities so investigative tools remain reliable.

With Jaeger v2, maintain two separate yet linked observation layers: application metrics show user impact, while Jaeger/Collector self-monitoring shows whether the tracing pipeline is healthy. Use SPM and traces to drill down, verify metric names for your exact release, and attach specific dashboards and runbooks to every alert. That way, on-call engineers prioritize the right incidents and move from symptoms to root causes in fewer steps.
