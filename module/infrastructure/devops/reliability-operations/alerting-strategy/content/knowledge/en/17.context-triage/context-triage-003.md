# Correlating Metrics, Logs, and Traces Across the Same Time Window

When an alert appears, metrics indicate what is abnormal, logs record specific events, and traces show which components a request traversed. If the on-call team looks at these three sources over different time windows, they can reach wrong conclusions about the cause: metrics may have already returned to normal while logs still show old events; an opened trace may not belong to the time of failure; or log timestamps may lag behind when the application actually emitted the events.

In DEVOPS_ALERTING_STRATEGY, alert investigation requires aligning metrics, logs, and traces on the same timeline, the same service scope, and the same classification dimensions. This connects aggregate signals to concrete events and requests, tests causal hypotheses, and confirms whether a remediation action took effect. This lesson belongs to the **Context and Triage** chapter and focuses on correlating observational data so responders move from alerts to evidence-based investigation.

After this lesson, you can:

- Distinguish metrics, logs, and traces as well as the questions each source answers.
- Choose an investigation time window based on when the alert started and the metric evaluation window.
- Normalize timestamps and timezones, and handle clock skew or ingest delay.
- Filter data using common dimensions such as service, environment, region, and route.
- Link logs to traces using trace_id and span_id.
- Use exemplars or dashboard links to pivot from metrics to traces.
- Recognize limitations caused by sampling, missing data, and cardinality.
- Execute the metric → log → trace workflow and record evidence before, during, and after remediation.

## 1. Three Telemetry Sources Answer Three Different Questions

Metrics, logs, and traces complement each other. No single source fully replaces the other two.

| Source | Typical Data | Primary Question | Observation Scope |
|---|---|---|---|
| Metric | Request rate, error ratio, latency, queue depth, saturation | What changed, when did it start, and how wide is the scope? | Aggregated over time and labels |
| Log | Application events, errors, timeouts, retries, business states | Which specific event did a component record? | Individual events with timestamp and context |
| Trace | Traces, spans, parent-child relationships, duration and status per step | Where did a request go, and which span was slow or failed? | A single request or distributed execution flow |

For example, metrics show checkout p95 latency jumped from 300 ms to 1.8 seconds. Metrics confirm there is an issue and when it started. Logs may show many requests recording payment_dependency_timeout. A trace of a failed request may show the payment call span took 1.4 seconds and waited on a database connection.

When all three sources support a hypothesis, the on-call team has stronger evidence for selecting an action. If they disagree, that is also a signal to investigate: filters may differ, clocks may be skewed, data may be sampled, or metrics may aggregate a wider scope than the logs and traces.

## 2. Select a Common Time Window from the Alert

Start with the alert's timestamps, not from a log line you happened to spot. Record:

- startsAt: when the alert instance began firing.
- endsAt: when it ended if the alert has resolved.
- Most recent evaluation time.
- Expression window, such as rate(...[5m]).
- for duration or confirmation period before firing.
- Service, environment, region, route, and relevant labels.
- Measured value, threshold, and linked dashboard/runbook.

Suppose an alert begins firing at 10:12 UTC. The expression uses rate(...[5m]) and the rule has for: 3m. At the 10:12 evaluation, the rate metric reflects samples from roughly 10:07–10:12. Because the condition had to persist for 3 minutes before firing, the anomaly may have started before startsAt.

Do not search logs starting only at exactly 10:12. Open a wider window to see progression before and after, such as 10:02–10:22 UTC, then narrow down once the state-transition point is found. This window is an example; its width should fit the scrape interval, range window, ingest delay, and service processing time.

### Distinguish Three Timestamps

- **Event time:** when the application or component recorded the event.
- **Observed/ingest time:** when the collector or backend received the event.
- **Alert evaluation time:** when the rule engine evaluated the expression and transitioned state.

Logs may be batched or queued, making ingest time later than event time. Traces may be exported after a request finishes. Metrics may only appear on the next scrape. Comparing these timestamps prevents mistaking delayed data for a new incident.

## 3. Normalize Timestamps and Timezones

All sources should be converted to a unified time axis, typically UTC in storage and query backends. UIs may render local time, but you must know which timezone is being applied.

A timestamp with an explicit timezone:

    2026-12-01T10:12:30.450Z

The Z indicator denotes UTC time. Avoid timestamps like 10:12:30 without a date or timezone, especially when multiple on-call teams operate across regions.

### Clock Synchronization

Servers, container hosts, collectors, and backends should synchronize clocks using NTP or an equivalent time service. If one node's clock runs 90 seconds fast, logs and spans from that node can appear ahead of actual events, distorting cause-and-effect order.

When anomalous timestamps appear during investigation:

1. Compare system time against a reference time source.
2. Check skew across hosts or regions.
3. Compare event timestamps against ingest timestamps.
4. Check whether collectors buffer or retry in ways that delay data.
5. Note known skew when building the timeline.

Do not sort all events by ingest time if the backend provides reliable event timestamps.

### Window Width and Padding

A practical rule is taking a window bracketing the alert with padding before and after. For example:

- Start: 5–10 minutes before the metric started degrading.
- End: 5–10 minutes after the alert fired or after the mitigation action.
- Expand further if the log pipeline lags, batch jobs run long, or the incident has a long cycle.

Padding is not a fixed constant. For an API scraped every 15 seconds, a few minutes may suffice. For an hourly batch pipeline, a longer window is needed to see the full processing cycle.

## 4. Use Common Classification Dimensions to Join Sources

Beyond time, sources need shared attributes to define the same scope. Useful dimensions include:

- service or service.name: service name.
- environment or deployment.environment.name: environment.
- region or cloud.region: deployment region.
- cluster or k8s.cluster.name: cluster.
- namespace: workload namespace.
- route: normalized route template.
- instance or service.instance.id: instance when host-level investigation is needed.

Exact field names depend on the telemetry schema and tools. What matters is that teams agree on semantics and mapping. For example, prod and production should not be treated as two distinct values if they represent the same environment.

Not every source needs every dimension. Metrics may aggregate by service and region, logs carry route and instance, and traces carry service name and span attributes. Use the intersecting dimensions to narrow scope, then use the trace ID to jump to a specific request.

### Do Not Put trace_id in Metric Labels

trace_id, span_id, request ID, and user ID have huge numbers of unique values. Placing them in metric labels can cause cardinality explosion. Metrics should stick to bounded-value dimensions such as service, route template, region, and status class.

Trace IDs belong in log fields, trace backends, or exemplars. That lets you move from a metric sample to a representative trace without creating a separate time series per request.

## 5. Standardize Logs for Correlation

Logs used for correlation should be structured and contain at minimum:

- Event timestamp.
- Service and environment.
- Severity or level.
- Logger or component name.
- Message or event name.
- Trace ID and span ID if the request has trace context.
- Normalized route template or operation.
- Region, cluster, or instance when helpful.
- Classified error type or status code.

Example JSON log:

    {
      "timestamp": "2026-12-01T10:12:30.450Z",
      "severity": "ERROR",
      "service.name": "checkout",
      "deployment.environment.name": "production",
      "cloud.region": "ap-southeast-1",
      "http.route": "/orders/{order_id}/pay",
      "http.response.status_code": 502,
      "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
      "span_id": "00f067aa0ba902b7",
      "event.name": "payment_dependency_timeout",
      "message": "Payment dependency timed out"
    }

Field names in the example convey semantics; systems may use different names per an agreed schema. Do not log sensitive data, tokens, card details, or personal content for correlation purposes. Record only necessary attributes and follow data policies.

### Log Fields vs. Log Stream Labels

In systems like Loki, distinguish log stream labels from fields inside the log body or structured metadata. High-cardinality dimensions like trace ID, request ID, and user ID should generally be fields or structured metadata, not stream labels.

Illustrative query example:

    {service_name="checkout", environment="production"}
      |= "payment_dependency_timeout"
      | json
      | trace_id != ""

The query first selects streams by service and environment, then filters messages, parses JSON, and requires a non-empty trace_id. Exact syntax depends on the pipeline and actual label names. Avoid creating a stream label per trace ID.

## 6. Link Logs and Traces with trace_id and span_id

Distributed tracing assigns one trace ID to an entire execution flow and a span ID to each stage. As a request passes through gateway, checkout, payment, and database, spans typically form parent-child or link relationships.

- trace_id identifies the whole trace.
- span_id identifies a specific span.
- parent_span_id or parent-child relationships reconstruct the execution tree.
- service.name shows which component created the span.
- start_time and end_time indicate the execution interval.
- status and event attributes describe errors or outcomes.

A log sharing a trace_id with a trace lets you open that exact request in the trace backend. With span_id, you can pinpoint the exact span that emitted the log or locate the log's position within the trace.

### Cross-Service Context Propagation

Over HTTP, W3C Trace Context usually propagates context via the traceparent header. Instrumentation libraries read the incoming context, create a child span, and propagate context downstream. With message queues, applications must pass trace context through message headers or equivalent metadata so asynchronous flows preserve the relationship.

If a service fails to propagate context, a trace can split into multiple disconnected traces. Downstream logs then cannot be linked back to the initial request via trace_id. Check instrumentation, middleware, and propagation formats across languages or frameworks.

Do not generate a new trace ID at each service if a valid context already arrived from upstream. A cross-service trace is only useful when components continue the same context or create appropriate span links for async processing.

## 7. From Metrics to Logs Using the Same Time Window

Metrics pinpoint when and where to investigate. Start from the alert expression and preserve key labels.

Example request rate query:

    sum by (service, region, route) (
      rate(http_server_requests_total{
        service="checkout",
        environment="production"
      }[5m])
    )

Example error ratio:

    (
      sum by (service, region, route) (
        rate(http_server_requests_total{
          service="checkout",
          environment="production",
          status=~"5.."
        }[5m])
      )
      /
      sum by (service, region, route) (
        rate(http_server_requests_total{
          service="checkout",
          environment="production"
        }[5m])
      )
    )

When the query reveals that route /orders/{order_id}/pay in region ap-southeast-1 has an elevated error ratio, use the same service, environment, region, route, and time window to filter logs. Do not open all production logs and search manually when you already know the scope.

A log filter should answer:

- Which minute did errors start?
- Which component recorded the error first?
- Do errors share an event name or error type?
- Is there an abnormal concentration on a dependency or route?
- Did a deployment or config change occur around the same time?
- Which trace IDs represent failed or slow requests?

Aggregated metrics do not reveal individual requests. Logs and traces help pick concrete samples for deeper inspection.

## 8. From Logs to Traces and Inspecting the Request Path

Once a log has a trace_id, open the corresponding trace in the trace backend. Verify:

- Does the trace match the right service, environment, and time window?
- Does the trace include the affected route or operation?
- Which span has abnormally high duration?
- Which span has an error status or exception event?
- Which dependency was called right before the request slowed down or failed?
- Was wait time spent in the application, network, database, or external service?
- Did retries extend the total request duration?

Example trace of a payment request:

    API Gateway
       |
       v
    Checkout Handler       35 ms
       |
       v
    Payment Client        1,420 ms
       |
       +----> Connection Pool Wait    900 ms
       |
       +----> Payment DB Query       470 ms
       |
       v
    HTTP 502

The trace reveals most time was spent waiting on the connection pool, not in handler logic. Logs can provide details on pool saturation and timeouts. Pool utilization metrics for the same time window confirm whether this affects many requests or just an isolated one.

Do not conclude a cause from a single trace. Pick multiple representative traces within the same window, compare successful and failed requests, and cross-check with aggregated metrics.

## 9. Use Exemplars to Jump from Metrics to Traces

An exemplar is an observed sample attached to a trace reference, commonly used with histograms or latency metrics. When supported by the backend and instrumentation, an investigator can select a point on a metric chart and open the corresponding trace.

Typical flow:

1. Dashboard displays a histogram or latency by service/route.
2. An exemplar attached to a sample with a trace ID appears in the viewed range.
3. The responder opens the exemplar.
4. The trace backend displays the associated trace.
5. From the trace, the responder inspects spans and logs sharing the same trace ID.

Exemplars are a useful bridge, though they do not guarantee every metric sample has a trace. Verify that instrumentation records exemplars, Prometheus scrapes and stores exemplars, dashboards configure linked data sources, and the trace backend still retains the referenced trace.

Do not treat exemplars as a replacement for time-based log or trace queries. When no exemplar is available, you can still find logs with a trace_id in the same window and open the trace by ID.

## 10. Investigation Example: Checkout p95 Spikes

Suppose alert CheckoutHighLatency fires at 10:12 UTC. The rule computes p95 on a histogram over a 5-minute window and requires a 3-minute persistence condition. Alert labels:

    alertname="CheckoutHighLatency"
    service="checkout"
    environment="production"
    region="ap-southeast-1"
    route="/orders/{order_id}/pay"

Workflow:

1. **Verify metrics:** open charts from 10:02 to 10:22 UTC. Check p95, request rate, error ratio, and request counts for the same service, region, and route.
2. **Find the transition point:** locate when p95 began rising, not just when the alert started firing. Note recent deployments or config changes nearby.
3. **Filter logs:** use the same time window and service, environment, region, and route dimensions. Look for timeouts, connection waits, retries, and downstream errors.
4. **Select traces:** grab trace IDs from logs or exemplars. Open multiple error traces and a few successful traces as controls.
5. **Inspect spans:** identify spans with high latency, errors, or retries. Check dependencies and wait durations.
6. **Cross-check dependency metrics:** inspect connection pools, database latency, queues, or network over that exact interval.
7. **Form hypothesis:** e.g., increased pool wait after deployment caused requests to stall and partially time out.
8. **Mitigate per runbook:** roll back or adjust pool settings if supported by evidence and permissions.
9. **Verify post-action:** use a new time window to check p95, error ratio, timeout logs, and fresh traces.
10. **Record timeline:** save timestamps, evidence, actions, results, and ruled-out hypotheses.

The key is keeping the same service, environment, region, route, and timeline at every step. Switching to logs from another region or traces outside the investigation window can yield conclusions unrelated to the alert.

## 11. Comparing Before, During, and After an Incident

To establish that a signal is abnormal, you need a baseline and controls.

| Phase | Metric | Log | Trace |
|---|---|---|---|
| Before incident | Baseline rate, latency, error ratio, saturation | Normal error levels and events | Normal span durations and dependencies |
| During incident | Deviation from baseline and affected scope | Increased events/errors, component and error type | Slow spans, errors, retries, or abnormal dependencies |
| After mitigation | Do SLIs return to healthy range? | Do errors drop in new logs? | Do new traces show normal duration and status? |

Do not compare post-incident log ingest time against pre-incident metric event windows. Pick matching event-time ranges and explicitly note if any source has different latency or sampling behavior.

When confirming recovery, use a post-action window long enough to cover the scrape interval, range window, and real traffic. Do not use a single successful trace to conclude the entire service is healthy.

## 12. Missing Data, Sampling, and Correlation Limitations

The three telemetry sources are collected differently. Absence of data does not carry the same meaning across them.

### Trace Sampling

The trace backend may store only a fraction of requests. Failing to find an error trace may mean the trace was not sampled, was dropped by a tail-sampling policy, expired past retention, or had broken context propagation. That does not prove the request did not happen.

For critical services, consider sampling policies that prioritize keeping traces with errors, high latency, or abnormal states. Still control costs and never assume every trace is stored.

### Delayed or Dropped Log Pipelines

Logs can be buffered, retried, dropped, or arrive late at the backend. Check event timestamp, observed timestamp, collector health, and ingestion delay. If logs are missing while metrics show active traffic, inspect the pipeline before concluding the application is not logging.

### Insufficient Metric Granularity

Metrics typically aggregate by service or route without keeping trace IDs. This is intentional to bound cardinality. Use exemplars or logs/traces to drill down instead of adding trace IDs to metric labels.

### Traces and Logs Without Shared Context

If a service fails to propagate trace context, trace IDs can change across services. Use a stable request/correlation ID if standardized and properly protected, while fixing propagation so new requests correlate properly.

### Clock Skew and Asynchronous Processing

A message can be produced at 10:12, processed at 10:18, and logged by the consumer at 10:18. Producer and consumer traces may use span links instead of direct parent-child spans. During investigation, distinguish message creation time, receipt time, processing time, and ingest time.

## 13. Data Protection and Cardinality Control

Data correlation is not a reason to collect everything. Use only attributes needed for investigation and comply with data policies.

- Do not write tokens, passwords, card details, personal data, or sensitive payloads to logs.
- Do not use user ID, request ID, or trace ID as metric labels.
- Keep trace ID and span ID in log fields or structured metadata per schema.
- Normalize routes into templates, stripping query strings and dynamic identifiers.
- Enforce role-based access control on log and trace backends.
- Set retention aligned with investigative needs and organizational requirements.
- Do not share trace or log links containing internal data in unauthorized channels.

Trace IDs help join sources, not act as authentication secrets. Even so, traces and logs can contain sensitive internal details; access control remains necessary.

## 14. Embed Investigation Links in Alerts

Alerts should provide enough context for responders to open the right dashboards and time range without manually rebuilding every filter from scratch.

Example annotations:

    annotations:
      summary: Checkout p95 latency is high
      description: |
        p95 latency exceeded the service objective.
        Check request rate, error ratio and dependency spans.
      dashboard_url: https://monitoring.example.invalid/d/checkout-sli
      runbook_url: https://runbooks.example.invalid/checkout/high-latency

The URLs above are placeholders and must be replaced with internal addresses. Dashboards can use service, environment, region, route, and time-range variables to open the exact scope. If the platform supports dynamic links, pass the alert start time and investigation window safely, tested against the platform's templating rules.

A useful alert should provide:

- Alert name and status.
- Normalized service, environment, region, and route.
- Value, threshold, calculation window, and start time.
- Metric dashboard link with an appropriate time range.
- Log explorer link pre-filtered by common dimensions.
- Runbook and incident record links.
- Guidance on obtaining trace IDs from logs or exemplars.

Do not embed long queries or sensitive data inside labels. Use annotations or access-controlled links.

## 15. Repeatable Triage Workflow

When receiving an alert that needs investigation, proceed in order:

1. **Read alert context:** alertname, startsAt, labels, value, threshold, expression window, and owner.
2. **Choose time range:** bracket the anomaly start time, adding buffer for scrape and ingest delays.
3. **Inspect metrics:** confirm scope, trend, baseline, and related metrics.
4. **Filter logs:** use the same time, service, environment, region, and route.
5. **Find trace context:** extract trace_id from logs or exemplars.
6. **Read traces:** identify slow/failing spans and related dependencies.
7. **Cross-check dependency metrics/logs:** test hypotheses on downstream components.
8. **Record evidence:** save queries, time ranges, trace references, events, and results.
9. **Act per runbook:** modify only when authority and evidence are sufficient.
10. **Verify post-action:** use fresh data in a post-action window and check all three sources.
11. **Update incident:** document impact, verified cause, remaining uncertainties, and owners.

A solid triage record lets the incoming shift reproduce how you got from the alert to the cause without re-asking everything.

## 16. Testing Metric, Log, and Trace Correlation

Before relying on correlation in production, test these cases:

| Scenario | Test Method | Expected Result |
|---|---|---|
| Same UTC timestamps | Generate metric, log, and trace in one test request | Sources appear within the same time range |
| Clock skew | Simulate a host with clock skew in a test environment | Skew is detected or accounted for |
| Logs contain trace_id | Send a request with trace context | Corresponding trace opens from the log |
| Child spans across services | Call downstream with propagation | Trace preserves cross-service relationship |
| Asynchronous queue | Propagate context in message metadata | Consumer trace links or has proper span link |
| Sampled traces | Lower sampling in test | Missing trace is not interpreted as request not occurring |
| Delayed log ingest | Buffer logs before sending | Event time is preserved and queryable at the right time |
| Dynamic routes | Send multiple URLs with varying IDs | Metrics use route templates; logs/traces retain matching dimensions |
| Exemplars | Emit histogram observation with trace reference | Dashboard opens the right trace if stack supports it |
| Missing trace context | Call service lacking propagation | Break is surfaced via missing trace_id or new trace |
| Post-remediation | Generate fresh traffic after action | New metrics, logs, and traces reflect recovery |

Test both successful and failed requests. A pipeline that correlates only error traces without a healthy baseline makes it hard to tell what differs.

## 17. Common Mistakes

- **Using different time ranges.** Data no longer describes the same event.
- **Searching logs only from the alert firing time.** Conditions may already have been bad earlier due to `for` or range windows.
- **Using ingest time instead of event time without checking.** Late logs get sorted out of order.
- **Not synchronizing clocks.** Timestamps drift between hosts and collectors.
- **Not normalizing service/region/route.** Sources cannot filter to the same scope.
- **Putting trace_id in metric labels.** Cardinality spikes.
- **Assuming every request has a trace.** Sampling or propagation gaps can omit traces.
- **Concluding from a single trace.** One request may not represent the overall trend.
- **Not propagating context across queues.** Traces break at async boundaries.
- **Confusing event time with processing time.** Old messages processed late appear as new errors.
- **Sharing logs/traces without access controls.** Risks exposing sensitive data.
- **Not saving triage evidence.** The next shift cannot reproduce findings.

## 18. Self-Check

1. What different questions do metrics, logs, and traces answer?
2. Why is startsAt not necessarily when the metric started becoming abnormal?
3. Distinguish event time, ingest time, and alert evaluation time.
4. Why must clocks be synchronized across hosts and collectors?
5. Which common labels help filter metrics, logs, and traces to the same scope?
6. Why should trace_id live in log fields or exemplars rather than metric labels?
7. How are trace_id and span_id used to connect logs to traces?
8. Why does failing to find a trace not prove a request did not happen?
9. How do you preserve trace context across message queues?
10. What needs to be verified after taking a remediation action?

**Suggested answers:** Metrics describe aggregate trends, logs record events, and traces describe request paths. startsAt is when the alert fired; metrics may degrade earlier due to range windows and `for`. Event time is when the event occurred, ingest time is when the backend received data, and evaluation time is when the rule ran. Clock synchronization keeps events ordered accurately. Service, environment, region, route, and cluster are useful common dimensions when normalized. Trace IDs have high cardinality, making them unsuitable as metric labels; log fields and exemplars support linking. Trace ID locates the full trace, while span ID pinpoints the stage. Sampling, retention, or propagation failures can cause a trace not to exist in the backend. For queues, pass trace context in message headers or metadata and create appropriate spans/links. After remediation, check fresh metrics, fresh logs, and fresh traces over a sufficiently long verification window.

Correlating metrics, logs, and traces across the same time window helps on-call teams test hypotheses with multiple forms of evidence. When timestamps are normalized, label scopes are consistent, trace context propagates across services, and sampling limits are understood, triage becomes repeatable, handoff-ready, and far more reliable.
