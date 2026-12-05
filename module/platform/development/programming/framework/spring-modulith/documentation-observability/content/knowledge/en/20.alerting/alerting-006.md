# Alerting on Lost Context or Broken Traces

> **Chapter:** Alerting  
> **Context:** Spring Modulith helps observe application module boundaries and interactions between parts of a Spring Boot application. When requests cross multiple modules, executors, or services, trace context must be propagated properly so spans link into an investigable trace. This lesson covers detecting lost context, split traces, and export failures; building metrics, alert rules, and runbooks so operations teams address the right root cause.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish lost trace context from sampled-out traces, missing instrumentation, or failed telemetry exports.
2. Identify boundaries prone to breaking context: HTTP, `@Async`, executors, event listeners, and message brokers.
3. Add low-cardinality metrics to count cases where required context is missing.
4. Create Prometheus alerts for missing context, Collector export failures, queue saturation, and trace pipeline silence.
5. Design synthetic trace probes to verify parent-child relationships across services/modules.
6. Separate genuine faults from valid root spans, asynchronous span links, and unsampled traces.
7. Write investigation runbooks, tier severity, and handle alerts based on evidence.

## 1. Why Alert on Lost Context?

An order request can traverse multiple modules:

```text
HTTP POST /orders
└── orders.CheckoutService.checkout
    ├── pricing.QuoteService.quote
    ├── payments.PaymentService.authorize
    └── notifications.ReceiptWorker.send (async)
```

Trace context links spans describing the same execution flow. When context is lost at a boundary:

- Worker logs may lack a trace ID for lookup.
- Downstream service spans may become roots of new traces.
- The trace backend may display two disconnected traces for a single business operation.
- On-call engineers struggle to identify which module initiated a failure.
- End-to-end latency and causality can be misinterpreted.

A broken trace does not necessarily cause business operations to fail. Requests, event listeners, or async tasks can still succeed while observability data fails to capture the intended relationships.

**Alerting must detect observability degradation**, while keeping business error alerts separate. Do not treat missing traces as a direct proxy for all application failures.

## 2. Classifying Symptoms Before Creating Alerts

Similar-looking symptoms often have different causes:

| Symptom | Sign | Investigation Direction |
| --- | --- | --- |
| Context not propagated | At a boundary requiring a parent, current span/context does not exist | Check propagation, executors, proxies, and transport headers |
| Trace split into a new trace | Downstream span has a different trace ID despite same request flow | Check inject/extract of `traceparent`, B3, or message headers |
| Span not instrumented | Business logic runs without spans for a method/module | Check module entry instrumentation, Observation handlers, and proxy boundaries |
| Trace sampled out | Traces absent from backend per expected sampling ratio | Check sampler, parent sampled flag, and sampling policy |
| Export failure | SDK/Collector logs timeouts, full queues, or HTTP/gRPC errors | Check exporter, Collector, and backend |
| Backend not yet showing trace | Export succeeded, but trace arrives late or query misses it | Check ingestion delay, tenant, time range, and retention |
| Async relationship differs from expectation | Worker creates a root or span link instead of a child | Verify event/job semantics and context capture at submission time |

Do not create a single generic "Trace broken" alert for every symptom. Each alert should pinpoint the likely failing layer and a measurable signal.

## 3. Understanding Trace Context and Parent Spans

Trace context typically carries:

- `traceId`: trace identifier.
- `spanId`: span identifier.
- `parentSpanId`: direct parent span identifier, if any.
- Trace flags, including the sampled bit.
- Baggage or propagated metadata if configured.

Over HTTP, W3C Trace Context commonly uses the `traceparent` header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

The sending service injects context into the request; the receiving service extracts context before creating the server span. If a proxy strips headers, the client lacks instrumentation, or the server fails to extract the format properly, the trace can split.

### 3.1. Sharing a Trace ID Does Not Prove Direct Parent-Child Linkage

Two spans are direct parent and child when:

1. They share the same `traceId`.
2. `child.parentSpanId` equals `parent.spanId`.

If two spans share only a `traceId` with different parents, they are siblings. If downstream has a new trace ID, context may have been lost or the application intentionally started a new trace.

### 3.2. A Root Span Is Not Always an Error

A valid root trace can appear when:

- It is the initial request of a trace.
- A job starts independently from a scheduler.
- A message originates from a system that does not propagate trace context.
- The system intentionally splits traces and uses span links to connect work.
- Context propagation is not expected at that boundary.

Alert on missing parent context only at boundaries where architecture requires parent context. Do not alert on every root span system-wide.

### 3.3. Async Can Use Parent-Child or Span Links

For `@Async` within the same request flow, applications often propagate context from the submitting thread to the executor so the worker creates a child span. For independent message/job workflows or long-running async work, starting a new trace with a span link back to the source trace may be preferable.

Alert rules must align with the chosen semantics. Do not force every async task to have a direct `parentSpanId` if your system design intentionally uses span links or detached traces.

## 4. Boundaries Prone to Context Loss

### 4.1. HTTP Clients and Servers

Check:

- Does the client use builders/instrumentation configured by Spring Boot?
- Are trace propagation formats compatible across both services?
- Does any reverse proxy/API gateway preserve `traceparent` or B3 headers?
- Does the server extract context before creating the server span?

Do not construct custom HTTP clients bypassing auto-configured builders if the project relies on automatic tracing instrumentation.

### 4.2. `@Async` and Thread Pools

Thread pools reuse threads. `ThreadLocal` values on the request thread do not automatically transfer to executor threads. For suitable executors, use `ContextPropagatingTaskDecorator`:

```java
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setCorePoolSize(4);
executor.setMaxPoolSize(8);
executor.setQueueCapacity(100);
executor.setThreadNamePrefix("async-");
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
```

Attach the decorator to the exact executor referenced by `@Async("...")`. If using a Spring Boot auto-configured executor, check whether propagation properties are supported in your Boot version.

### 4.3. Spring Modulith Event Listeners

`@ApplicationModuleListener` has asynchronous semantics and its own transaction per Spring Modulith configuration. Running after commit does not automatically guarantee that the publisher's trace context is propagated. Verify the actual executor/dispatcher and propagation mechanism.

An event can be processed successfully while its listener span sits outside the original request trace. That is an observability issue if design requires linkage, though not necessarily a business failure.

### 4.4. Message Brokers

When publishing messages, trace context must be injected into message headers; consumers must extract context before creating consumer spans. Specific mechanisms depend on Kafka, RabbitMQ, JMS, or the integration used.

If payloads serialize while headers are dropped, consumers typically start new traces. If the system uses span links for consumers, check links instead of checking only parent IDs.

### 4.5. Reactor and Callbacks

Reactor manages context via Reactor `Context`; bridging to `ThreadLocal` requires proper context propagation setup. Custom callbacks, `CompletableFuture`, schedulers, or external executors may drop context if not wrapped properly.

## 5. Instrumenting Metrics for Missing Context

Trace backends are not always convenient for alerting when a boundary lacks a parent. A clear approach is recording a Micrometer counter at boundaries where context is expected.

### 5.1. Creating Counters with Bounded Tags

For example, the receipt worker must receive trace context from the request that submitted the task:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Component;

@Component
class TraceContextDiagnostics {

    private final Tracer tracer;
    private final Counter missingReceiptContext;

    TraceContextDiagnostics(Tracer tracer, MeterRegistry registry) {
        this.tracer = tracer;
        this.missingReceiptContext = Counter.builder("app.observability.context.missing")
                .description("Number of times trace context was missing at a boundary requiring propagation")
                .tag("boundary", "receipt-worker")
                .tag("expected", "present")
                .register(registry);
    }

    void checkReceiptWorkerContext() {
        if (tracer.currentSpan() == null) {
            missingReceiptContext.increment();
        }
    }
}
```

Invoke the check at the start of the worker:

```java
@Async("contextAwareExecutor")
public CompletableFuture<Void> sendReceipt(UUID orderId) {
    traceContextDiagnostics.checkReceiptWorkerContext();
    // Perform receipt sending.
    return CompletableFuture.completedFuture(null);
}
```

This is a diagnostic metric at a specific boundary. Depending on the tracer bridge and sampler, an unsampled context might be represented by a non-recording span rather than `null`. Therefore, test your specific implementation's behavior; `currentSpan() == null` only measures absence per the boundary's observation contract, not the sampled flag.

If you need to inspect sampled state, parent-child linkage, or trace IDs across transports, use appropriate context APIs and synthetic integration tests; do not infer them from `currentSpan() == null`.

### 5.2. Metric Name in Prometheus

Micrometer meter:

```text
app.observability.context.missing
```

When exported through the Prometheus registry, the counter is typically normalized to:

```text
app_observability_context_missing_total
```

Verify the actual name from `/actuator/prometheus`, as naming conventions and registries can vary.

### 5.3. Keeping Cardinality Low

Tags should use bounded sets of values:

```text
boundary = receipt-worker | payment-client | order-event-consumer
expected = present
service  = shop-service
```

Do not put these values into metric tags:

- `traceId` or `spanId`.
- Unbounded `orderId`, `userId`, email, or tenant ID.
- URLs containing path parameters.
- Exception messages or stack traces.
- Dynamic class/method names derived from input data.

High-cardinality metric tags can rapidly multiply time series in Prometheus and metric backends. Per-request identifiers belong in controlled logs/traces, not counter labels.

### 5.4. Do Not Count Missing Context Everywhere

Only increment the counter at boundaries with a clear contract requiring context. For example:

- An async task submitted from a traced request.
- An HTTP client call made within an instrumented request.
- A consumer expected to receive trace headers sent by an internal producer.

Do not increment the counter for root scheduler jobs, standalone cron tasks, or independent message consumers without trace metadata when design does not require a parent.

## 6. Detecting Broken Traces with Synthetic Probes

Missing-context metrics only observe instrumented code paths. A synthetic probe can verify the entire path:

1. Send a request through the source gateway/service.
2. Cross a module bean boundary.
3. Call a downstream service or enqueue a message.
4. Wait for the worker/consumer to finish.
5. Query the trace backend using the probe's correlation marker.
6. Verify that spans share the same trace ID and follow expected parent-child or span-link relationships.

### 6.1. Assertions to Include

| Assertion | What to Verify |
| --- | --- |
| Root span exists | Ingress instrumentation created the entry span |
| Downstream server span shares trace ID | HTTP propagation works |
| Correct parent ID | Direct parent-child relationship matches expectation |
| Async worker has context or link | Executor/event/message propagation matches semantics |
| Module entry span appears | Spring Modulith instrumentation covers the tested boundary |
| Trace exported | SDK/Collector/backend accepted the data |

Do not check only "a trace exists." Two independent traces can still appear for a single business flow without being linked.

### 6.2. Choosing Safe Correlation Markers

To locate probe traces, use a non-sensitive, time-bounded marker such as a fixed operation name or test run ID in logs. If you attach an ID to a span, use a controlled attribute and never expose it as a Prometheus label.

Do not place tokens, emails, customer data, or message payloads into span attributes solely to make synthetic tests easy to find.

### 6.3. Probe Frequency

Choose a frequency sufficient to detect faults without causing unnecessary load. One probe every few minutes per environment is usually easier to operate than generating hundreds of test traces per second. Exact frequency depends on required detection latency and backend cost.

Synthetic probes need an overall timeout and test-data cleanup. If an async worker is slow, distinguish probe timeout from missing trace context.

## 7. Alerting for Trace Exporters and the Collector

A trace can still be lost after context propagated properly. Maintain separate alerts for the export pipeline.

### 7.1. Signals to Track

Depending on the OpenTelemetry SDK/Collector version and internal telemetry settings, common metrics include:

| Signal | Meaning |
| --- | --- |
| SDK span queue size/capacity | Queued spans and queue capacity inside the application |
| SDK dropped/processed/exported spans | Spans processed, dropped, or exported per SDK definitions |
| Collector receiver accepted/refused spans | Spans accepted or refused by the Collector |
| Collector processor dropped spans | Spans dropped by processors |
| Collector exporter send failed spans | Spans failing export to the backend |
| Collector exporter queue size/capacity | Queue pressure on the Collector exporter |
| Export duration | Time taken to send batches |

Metric names and labels can change across Collector/SDK versions or Prometheus naming conventions. Before creating alerts, inspect actual metrics output from both the Collector and application.

### 7.2. Common Collector Metric Examples

Some OpenTelemetry Collector builds expose metrics such as:

```text
otelcol_receiver_accepted_spans
otelcol_receiver_refused_spans
otelcol_processor_dropped_spans
otelcol_exporter_send_failed_spans
otelcol_exporter_queue_size
otelcol_exporter_queue_capacity
```

Only use these names/labels after verifying they exist on the telemetry endpoint of your deployed Collector. Some metrics may be disabled, renamed, or absent in your distribution.

## 8. Prometheus Alert Rules

The following examples assume Prometheus scrapes both the Micrometer context-guard metric and Collector telemetry metrics. Adapt these templates to your actual metric names.

### 8.1. Alerting on Missing Context at a Worker

```yaml
groups:
  - name: application-trace-context
    rules:
      - alert: ExpectedTraceContextMissing
        expr: increase(app_observability_context_missing_total{boundary="receipt-worker"}[5m]) > 0
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Trace context missing at receipt worker"
          description: "Async receipt worker received tasks without the expected trace context."
          runbook_url: "https://runbooks.example/trace-context-missing"
```

The alert triggers when the counter rises within a 5-minute window and persists for at least 1 minute. If the boundary runs very infrequently, consider dropping `for` or tuning the window so alerts are not delayed.

### 8.2. Alerting on Collector Export Failures

```yaml
groups:
  - name: otel-collector
    rules:
      - alert: OTelExporterSendFailures
        expr: increase(otelcol_exporter_send_failed_spans[5m]) > 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "OpenTelemetry Collector cannot export spans"
          description: "Collector exporter has failed to send spans during the last five minutes."
```

Metric names may vary by Collector version. When exporting to multiple backends, include the appropriate exporter label to identify which destination is failing.

### 8.3. Alerting on Queue Nearly Full

```yaml
groups:
  - name: otel-collector
    rules:
      - alert: OTelExporterQueueNearCapacity
        expr: |
          otelcol_exporter_queue_capacity > 0
          and
          otelcol_exporter_queue_size / otelcol_exporter_queue_capacity > 0.8
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "OpenTelemetry exporter queue is near capacity"
          description: "Exporter queue usage is above 80 percent for five minutes."
```

If queue metrics are disabled, use equivalent exporter metrics for your running version. When the queue nears capacity, check backend throughput, retries, network, and batch size.

### 8.4. Alerting When the Collector Refuses Spans

```yaml
groups:
  - name: otel-collector
    rules:
      - alert: OTelReceiverRefusingSpans
        expr: increase(otelcol_receiver_refused_spans[5m]) > 0
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "OpenTelemetry Collector refused spans"
          description: "The Collector refused incoming spans; inspect receiver limits and memory pressure."
```

### 8.5. Alerting on Trace Pipeline Silence

Do not alert solely because span count equals 0: the service may have no traffic, traces may be sampled out, or the backend may have ingestion delay. Combine traffic signals with span metrics and a sufficient threshold.

For example, if the Collector spanmetrics connector is configured alongside an HTTP request counter:

```promql
sum(rate(traces_spanmetrics_calls_total[10m])) == 0
and
sum(rate(http_server_requests_seconds_count[10m])) > 1
```

This expression is illustrative. Exact spanmetrics names depend on connector/exporter and naming conventions; traffic thresholds must fit your service. With low sampling rates, adjust thresholds or prefer synthetic probes over zero-span alerts.

## 9. Do Not Use High-Cardinality IDs in Alerts

Alert labels are used to group, deduplicate, and route notifications. Putting `traceId`, `spanId`, `orderId`, or request IDs into labels can spawn a new alert instance for every event.

Use stable labels:

```yaml
labels:
  service: shop-service
  boundary: receipt-worker
  severity: warning
  team: platform
```

Put trace IDs or correlation IDs in annotations/logs when helpful for investigation and safe to expose. Never place personal data or secrets into alert payloads.

## 10. Severity and Routing

Not all missing-context incidents carry the same severity.

| Level | Example | Action |
| --- | --- | --- |
| Info | Synthetic probe occasionally fails in test environment | Record and check during business hours |
| Warning | Missing context rises at one async boundary while business logic still runs | Investigate executor/propagation during shift |
| Critical | Multiple services lose trace context simultaneously, blinding active incident investigation | Trigger platform/observability incident |
| Critical | Collector fails to export spans, queue nearly full, and drops rising in production | Prioritize restoring telemetry pipeline |

Route alerts by ownership:

- Application teams receive missing-context alerts for boundaries they own.
- Platform/observability teams receive exporter/Collector/backend alerts.
- Service on-call receives separate business SLO alerts.

Do not route every tracing error to the same team when ownership and remediation capabilities differ.

## 11. Distinguishing Sampling from Lost Context

This is a common diagnostic pitfall.

| Sign | Sampling | Lost Context |
| --- | --- | --- |
| Request still runs | Yes | Yes |
| Span created/recorded | May be dropped upfront by sampler | Span may still be created without a parent |
| Trace ID | May not appear in backend | Downstream may have a new trace ID |
| Parent relationship | Sampled spans usually follow parent-based decision | Parent is missing or trace splits at boundary |
| Collector sees span | No if SDK drops before export | May see disconnected spans |
| How to verify | Sampler config, sampled flag, and sampling metrics | Context guard, synthetic trace assertion, trace/span IDs |

Setting sampling probability to 100% during a controlled test helps rule out head sampling. Do not leave 100% sampling on in production without evaluating traffic, cost, and data policies.

## 12. Runbook: When `ExpectedTraceContextMissing` Fires

### Step 1 — Determine Scope

- Check service, boundary, and environment in alert labels.
- Check start time, counter increase rate, and affected replicas.
- Check whether any deploy, scale, restart, or executor change occurred around that time.

### Step 2 — Verify Whether the Boundary Requires Context

- Was the worker invoked from a traced request?
- Are tasks also launched independently by a scheduler or retry queue?
- Does the design use parent-child linkage or span links?
- Are upstream messages arriving without trace headers?

If the boundary does not require a parent, fix the instrumentation/alert condition instead of treating valid root spans as errors.

### Step 3 — Inspect the Propagation Mechanism

For `@Async`:

- Confirm `@EnableAsync` and that calls pass through the Spring proxy.
- Identify which executor `@Async("...")` actually uses.
- Check `ContextPropagatingTaskDecorator` or version-appropriate Boot properties.
- Check whether the task hops onto a second executor.

For HTTP:

- Check whether `traceparent`/B3 headers are sent and received.
- Check client builders/instrumentation and gateway header forwarding.
- Check propagation format compatibility across services.

For messaging:

- Check whether the producer injects headers.
- Check whether the broker preserves headers.
- Check whether the consumer extracts context before creating spans.
- Check parent-child vs. span-link semantics.

### Step 4 — Inspect the Trace Backend

- Search traces by service and time window.
- Compare `traceId` upstream vs. downstream if logged.
- Check `parentSpanId` or span links.
- Verify traces are not being sampled out or dropped by exporters.

### Step 5 — Inspect the Collector/Exporter

- Check send failed, refused, and dropped spans.
- Check exporter queue size/capacity and duration.
- Check DNS, TLS, authentication, endpoints, and backend throttling.
- Check Collector restarts or memory pressure.

### Step 6 — Recover and Verify

- Fix the specific boundary/executor/transport losing context.
- Run a synthetic probe or integration test.
- Confirm traces link properly in the backend.
- Verify the missing counter stops incrementing.
- Document root cause and related config/code changes.

## 13. Runbook: When Collector Export Failure Alerts Fire

1. Identify the failing exporter and destination backend.
2. Inspect Collector logs/status codes and network/TLS health.
3. Check queue size/capacity, retries, and send duration.
4. Check backend ingestion limits, quotas, rate limits, and service status.
5. Restore the export path or scale Collector/backend to match load.
6. Monitor queue draining and send failures stopping.
7. Confirm new traces appear in the backend.

Do not merely increase queue size or timeouts while the backend suffers sustained overload. In-memory queues only absorb brief blips; larger queues cannot fix throughput lower than span generation rate.

## 14. Designing Alerts to Avoid False Positives

### 14.1. Alert Only at Boundaries with Clear Expectations

An independent consumer lacking an incoming trace is valid. Do not use system-wide root-span ratios to alert on context loss if the application runs schedulers, batch jobs, or standalone message consumers.

### 14.2. Use Appropriate Windows and Thresholds

A single counter increment may be a real bug or an independent task. Combine:

- Specific boundary.
- Increment count in the time window.
- Missing ratio over total tasks/requests at that boundary.
- Business impact level.

Example ratio when both counters exist:

```promql
sum(rate(app_observability_context_missing_total{boundary="receipt-worker"}[10m]))
/
clamp_min(sum(rate(app_async_tasks_total{boundary="receipt-worker"}[10m])), 0.001)
> 0.05
```

`app_async_tasks_total` is an example metric name; you must instrument task counts and verify Prometheus exposition. This ratio is only meaningful when both counters measure the exact same set of tasks.

### 14.3. Silence Does Not Mean Healthy

If the context guard is never invoked because the worker is not running, the missing counter stays flat. Also monitor:

- Tasks submitted.
- Tasks completed/failed.
- Synthetic probe success.
- Collector exporter status.

Zero new metrics during zero traffic do not prove system health. Synthetic probes help test the path even when natural traffic is low.

### 14.4. Use `for` to Reduce Alert Flapping

`for` requires the expression to stay true long enough before firing. Use shorter durations for continuous drops and longer durations for noisy signals. Do not set `for` so long that it hides incidents requiring immediate action.

## 15. Testing Rules and Notifications

For Prometheus:

```bash
promtool check rules alerting-rules.yml
```

After loading rules:

1. Check the Prometheus Alerts page.
2. Verify inactive/pending/firing transitions.
3. Verify Alertmanager receives the alert.
4. Verify grouping, inhibition, and routing.
5. Use test alerts or staging to confirm notifications reach the right team.

Do not only validate YAML syntax. A rule can be syntactically valid yet reference a wrong metric name, nonexistent label, or expression that never matches.

### 15.1. Testing Missing-Context Conditions

In a test environment, invoke a guarded boundary without establishing a current trace context. Confirm the counter increments by one. Then invoke the same boundary inside a request with trace context and confirm the counter does not increment.

Never induce context loss in production just to test an alert. Use integration tests or controlled staging.

### 15.2. Testing Exporter Failures

You can use a test Collector/backend in staging to induce controlled export failures, then confirm:

- Collector send-failure metric rises.
- Queue trends upward if the exporter cannot drain batches.
- Alert fires per the rule.
- Notification routes correctly.
- Once the backend recovers, queue drains and the alert resolves.

## 16. Self-Check Exercises

**Q1.** An async worker generates a new trace ID, yet business logic succeeds. Give two possible explanations and how to determine whether it is a bug.

**Q2.** Why shouldn't `traceId` be added as a tag on the `app.observability.context.missing` counter?

**Q3.** `tracer.currentSpan()` returns `null` inside a worker. Can you conclude the trace was dropped by sampling?

**Q4.** The missing-context counter is flat, yet the synthetic probe cannot find the trace. Which layers should you inspect?

**Q5.** Collector `otelcol_exporter_send_failed_spans` increases and queue usage reaches 95%. Which alerts should fire and which team should receive them?

**Q6.** An independent message consumer creates a root span with no parent. Should the missing-context counter increment?

**Q7.** Spans share the same `traceId`, yet a child span's `parentSpanId` points to a different span than expected. What should you inspect?

**Q8.** Why shouldn't you alert whenever total traces in the backend equal 0 without considering traffic and sampling?

### Suggested Answers

1. Either the executor does not propagate context, or the task is intentionally designed as a new trace/span link. Check the boundary's tracing contract, trace ID/parent ID/links, and context propagation setup.
2. Every trace ID creates a separate time series, exploding cardinality. Put IDs into controlled logs/traces and keep metric tags pinned to fixed boundary/service values.
3. No. Context might genuinely be missing, the boundary might be a valid root, or the tracer implementation may represent unsampled contexts differently. Check sampled flags, tracer implementation, and boundary design.
4. Inspect the synthetic request, sampling, instrumentation, exporter/Collector, ingestion delay, backend query, and tenant.
5. Export failure and queue saturation alerts; route to platform/observability on-call while assessing impact on incident debugging visibility.
6. No, if the consumer is designed independently with no expected trace header. A root span is valid.
7. Check scope nesting, async context capture, span links, automatic instrumentation, and whether an intermediate span exists in the trace tree.
8. There may be zero traffic, sampling drops, ingestion delay, or wrong backend queries. Combine request rates, sampling policies, and synthetic probes.

## 17. Operations Checklist

- [ ] Defined which boundaries require trace context and which may legitimately start roots.
- [ ] Selected parent-child vs. span-link semantics clearly for async/message flows.
- [ ] Verified HTTP/message propagation headers and executor context propagation.
- [ ] Instrumented missing-context counters with low-cardinality tags.
- [ ] Verified `currentSpan()` behavior with the active tracer bridge and sampler.
- [ ] Monitored SDK queues/drops and Collector accepted/refused/dropped/send-failed spans.
- [ ] Configured separate alerts for missing context, exporter failure, queue saturation, and telemetry silence.
- [ ] Used traffic-aware conditions or synthetic probes to avoid false positives.
- [ ] Excluded trace IDs, span IDs, order IDs, and PII from metric labels.
- [ ] Alerts include clear owner, severity, runbook URL, and routing.
- [ ] Validated Prometheus rules with `promtool`.
- [ ] Tested notifications and alert resolution in staging.
- [ ] Confirmed traces link accurately in the backend after fixes.

## 18. Key Takeaways

Alerting on lost context must follow each boundary's tracing contract. Having `currentSpan()` return null in an async worker is only a diagnostic signal; you must know whether the task is expected to inherit context or start a root/span link. Sampling, instrumentation, exporters, and backends are separate layers that cannot be lumped into a single failure.

Use Micrometer counters with low-cardinality tags to measure missing context at boundaries requiring propagation, combined with synthetic trace probes to verify trace IDs and parent-child/span-link relationships. Monitor SDK/Collector queues, refused/dropped spans, and exporter failures separately. Alerts should carry explicit owners, severities, and runbooks; never place trace IDs or personal data in metric labels. When investigating, step methodically from boundary, propagation, sampling, and exporter through Collector and backend.

### References

- [Micrometer Tracing — Context Propagation](https://docs.micrometer.io/tracing/reference/): current spans, scopes, and tracing context integration.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing propagation, sampling, and exporter configuration.
- [Spring Framework — Context Propagation](https://docs.spring.io/spring-framework/reference/integration/observability.html): `ContextPropagatingTaskDecorator` and context across executors.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans and event metrics.
- [OpenTelemetry Collector — Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): Collector metrics/logs/traces and pipeline monitoring.
- [OpenTelemetry — Trace Context](https://opentelemetry.io/docs/concepts/context-propagation/): injecting/extracting context across process and service boundaries.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, trace ID, parent ID, and trace flags.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, `for`, labels, and annotations.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, routing, inhibition, and notifications.
