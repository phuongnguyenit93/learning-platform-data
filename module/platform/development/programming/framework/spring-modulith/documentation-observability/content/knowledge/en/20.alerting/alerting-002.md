# Alerting on Module API Invocation Errors

## Learning Objectives

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, Spring Modulith helps define application module boundaries and observe how modules interact in a Spring Boot application. This lesson focuses on designing alerts when a module calling another module's API encounters errors, increased latency, or abnormal failure rates.

After completing this lesson, you will be able to:

1. Distinguish synchronous module API invocation errors from errors in asynchronous event listeners.
2. Identify signals usable for alerting: exceptions, outcomes, duration, HTTP status, event publications, and traces.
3. Understand Spring Modulith module entry spans and the limitations of using traces as an error-counting source.
4. Design dedicated invocation metrics with low-cardinality tags when accurate per-module alerting is required.
5. Write PromQL for error rate, invocation rate, and latency percentiles.
6. Create Prometheus alert rules with appropriate volume thresholds, hold durations, and priority levels.
7. Separate technical errors from business rejections, retries, and handled exceptions.
8. Combine Actuator, metrics, logs, traces, and the module graph during investigation workflows.
9. Avoid alert noise, high cardinality, and placing sensitive data into telemetry.
10. Build a runbook to identify the caller, target module, and failing dependency.

**Context:** Spring Modulith provides the module graph to inspect structure, Actuator to view runtime information, event metrics to track publications, and module entry spans to observe calls across module APIs. These signals support investigation; to alert reliably on error rates and latency, you need metrics with clear semantics collected continuously.

> **Scope:** Examples use Micrometer, Spring Boot Actuator, and Prometheus. Meter names and export behavior depend on the registry and version. Spring Modulith module spans help locate errors in traces, but should not be assumed to serve as a complete counter for every module API call.

---

## 1. Why Alert at Module Boundaries?

A Spring Modulith application typically has multiple application modules, each exposing an API for other modules to consume. For example:

~~~text
shop
├── orders
│   └── OrderManagement
├── inventory
│   └── InventoryOperations
├── payments
│   └── PaymentOperations
└── shipping
    └── ShippingOperations
~~~

When `orders` calls `inventory` to reserve stock, an error in the inventory module can cause order creation to fail. When `orders` invokes `payments`, errors can happen immediately during a synchronous call or later inside an asynchronous event listener.

If you only monitor HTTP status codes, you know order creation returned 500, but not necessarily which module was the source of the failure. If you only inspect traces, you might spot some failing module calls, but trace sampling can omit many executions. Alerting requires a signal that aggregates reliably:

- number of module API calls;
- number of failed calls;
- error ratio by target module;
- p95/p99 response time;
- number of incomplete or retried event publications if asynchronous workflows are tracked;
- error rate of external endpoints calling into the application.

### 1.1. Alert Scope

A good alert should answer:

- **Which module** is the failing target?
- **Which caller** is invoking that target, if that data is available?
- **Which operation** is affected?
- Is the error rising as a rate/ratio or was it an isolated single failure?
- How long has the error persisted and which requests/business flows are impacted?
- Are any external dependencies, databases, or event listeners involved?
- What should the on-call operator do next?

You do not need separate alerts for every method or exception class. Group by operationally meaningful modules and operations.

## 2. Distinguishing Synchronous Module API Errors from Asynchronous Ones

### 2.1. Synchronous Module API Calls

Example:

~~~java
@Service
class OrderService {

    private final InventoryOperations inventory;

    OrderService(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public void place(Order order) {
        inventory.reserve(order.id(), order.lines());
        // Continue workflow if reservation succeeds.
    }
}
~~~

If `inventory.reserve(...)` throws an exception that propagates back to `OrderService`, the caller may:

- translate it into an HTTP error;
- roll back the transaction;
- try a fallback;
- retry according to a policy;
- or handle it and continue.

A metric at the module boundary can record a failed invocation even if the controller later turns the exception into a controlled response. Therefore, **module API failure** and **HTTP 5xx** are related concepts, not identical ones.

### 2.2. Asynchronous Event Listeners

Example:

~~~java
@Component
class PaymentListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        paymentService.prepare(event.orderId());
    }
}
~~~

If the listener runs asynchronously, its exceptions usually do not propagate back to the HTTP request that published the event. The order creation request may return 2xx while the payments listener fails afterward.

Therefore, two separate observation groups are needed:

- **Module API invocation alerts:** failures in direct calls across module APIs.
- **Event processing alerts:** incomplete publications, listener failures/retries, consumer lag, or dead-letter queues depending on the messaging architecture.

Do not use HTTP 5xx as a proxy for all event processing errors.

### 2.3. Signal Matrix

| Scenario | HTTP metrics | Module invocation metric | Trace/span | Event processing signal |
| --- | --- | --- | --- | --- |
| Synchronous module call throws exception | May show 5xx if error propagates to request | Can record outcome error | Module span may record error | Not necessarily involved |
| Caller catches exception and returns fallback | May remain 2xx | Can still record error at module boundary | Span may record error if exception is captured | Not necessarily involved |
| Async listener fails after HTTP returns 2xx | HTTP metrics do not show listener failure | Not part of initial synchronous invocation | Listener span may show error if instrumented and sampled | Must monitor publication/retry/consumer |
| Valid business rule rejection | May be 4xx or 2xx depending on API | Should classify separately as rejected | Span may finish normally or record an event | Not necessarily a technical error |
| External dependency timeout | May cause 5xx or timeout | Target module may record error | Client span and module span help pinpoint cause | May affect listeners |

## 3. What Signals Does Spring Modulith Provide Out of the Box?

Spring Modulith observability can create **module entry spans** for calls entering Spring components that belong to an application module's API. Documented span attributes include:

| Attribute | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the application module. |
| `module.name` | Module name. |
| `module.invocation-type` | Entry point type, e.g., bean or event listener. |
| `module.method` | Method executed at the instrumented point. |

Example trace:

~~~text
HTTP POST /api/orders
└── orders.place
    └── inventory module entry
        module.identifier = inventory
        module.invocation-type = bean
        module.method = InventoryOperations.reserve
        status = ERROR
~~~

This is an illustrative example. Exact span names, attributes, and error representations depend on the Spring Modulith version, Micrometer Tracing, and exporter.

### 3.1. Spans Are Useful for Investigation, Not Complete Counters

Module entry spans help you:

- identify which module was called;
- view the caller/parent span;
- measure the duration of a single call;
- inspect exceptions/errors recorded on the span;
- correlate with HTTP, database, or client spans.

However, tracing may use sampling. If a trace is dropped, the span does not appear in the backend even though the call executed. Thus, **do not calculate production error rates by dividing error trace counts by total trace counts** unless sampling and semantics are specifically designed to guarantee that statistic.

### 3.2. Event Publication Metrics Are Not Listener Success Metrics

Spring Modulith provides event publication metrics, such as publication counters by event type and module. Publication metrics indicate that an event was published/recorded by instrumentation; they do not by themselves prove that all listeners completed successfully.

To alert on listener failures, use event publication registry/tracking, retry metrics, consumer metrics, or dead-letter metrics matching your application's mechanism. Do not interpret publication counters as successful processing counters.

## 4. When Do You Need Dedicated Module API Metrics?

If your goal is to alert on conditions such as:

- error rate calling `inventory` exceeds 2%;
- p95 of `payments` calls exceeds 500 ms;
- errors for operation `reserve` increase continuously for 10 minutes;

then you need a metric with clear invocation semantics. First check existing meters in `MeterRegistry`. If the framework/version already provides a suitable metric, reuse it. Otherwise, add dedicated instrumentation at the module API boundary.

For example, a Timer can measure both duration and counts by outcome:

~~~text
module.api.duration
  tags:
    target.module = inventory
    operation = reserve
    outcome = success | rejected | error
~~~

The Prometheus registry may export the timer as series such as:

~~~text
module_api_duration_seconds_count
module_api_duration_seconds_sum
module_api_duration_seconds_bucket
~~~

Exact names depend on the registry's naming convention. Inspect `/actuator/prometheus` to confirm.

### 4.1. Choosing Low-Cardinality Tags

Recommended:

- `target.module`: one of a finite set of application modules;
- `caller.module`: only when the caller is stably identified;
- `operation`: a whitelisted operation name;
- `outcome`: a small set such as success, rejected, error.

Avoid:

- order ID, customer ID, event ID;
- trace ID or span ID;
- raw URL or query string;
- exception message;
- arbitrary class names if exception count is unbounded;
- dynamic method signatures or input data.

`module.method` is a useful span attribute for detailed investigation; do not turn it into a metric label by default. Metric cardinality depends on the **combination of all tags**, not just each tag individually.

## 5. Example: Instrumenting a Module API with a Micrometer Timer

The example below creates a Timer with an outcome tag. The Timer provides both count and duration; there is no need to create a redundant counter.

~~~java
package com.example.shop.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
public class ModuleApiMetrics {

    private final MeterRegistry registry;

    public ModuleApiMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(
            String targetModule,
            String operation,
            Supplier<T> invocation) {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return invocation.get();
        } catch (RuntimeException | Error exception) {
            outcome = "error";
            throw exception;
        } finally {
            sample.stop(Timer.builder("module.api.duration")
                .description("Duration of application module API invocations")
                .tag("target.module", targetModule)
                .tag("operation", operation)
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry));
        }
    }

    public void record(
            String targetModule,
            String operation,
            Runnable invocation) {

        record(targetModule, operation, () -> {
            invocation.run();
            return null;
        });
    }
}
~~~

### 5.1. Using the Wrapper in the Caller

~~~java
@Service
class OrderService {

    private final InventoryOperations inventory;
    private final ModuleApiMetrics metrics;

    OrderService(
            InventoryOperations inventory,
            ModuleApiMetrics metrics) {
        this.inventory = inventory;
        this.metrics = metrics;
    }

    public void place(Order order) {
        metrics.record("inventory", "reserve",
            () -> inventory.reserve(order.id(), order.lines()));
    }
}
~~~

The example uses a preselected operation name `reserve`. Do not derive the operation from a request path or append order IDs.

### 5.2. Limitations of the Example

- The wrapper only measures calls routed through it. If another caller invokes the module API directly, that call is not recorded by this wrapper.
- Exceptions are only counted as errors if they escape the invocation. If the module catches the exception and returns a fallback, the wrapper sees a successful invocation.
- Business rejections represented as normal return values are counted as success in this simple version. If you need to distinguish them, use a result mapper or domain-defined outcome.
- If you instrument the same call manually across multiple layers, metrics will double-count.
- Spring Modulith module spans may still be created in parallel; avoid creating duplicate manual spans solely for metrics.

### 5.3. Classifying Business Rejections

A valid rejection result is not necessarily a technical error. For example, insufficient inventory may return a `REJECTED` result without throwing an exception. Define clear semantics:

| Outcome | Example | Should it page? |
| --- | --- | --- |
| `success` | Reservation created. | No. |
| `rejected` | Insufficient stock per business rules. | Usually no; track as a separate business KPI. |
| `error` | Database timeout, dependency unavailable, unexpected failure. | Possibly, depending on rate and impact. |

Do not classify exceptions by putting class names or messages into tags. Map necessary cases onto a finite outcome set.

## 6. Measuring Duration and Error Ratio

With the `module.api.duration` Timer, the Prometheus registry typically exports:

- `module_api_duration_seconds_count`: invocation count;
- `module_api_duration_seconds_sum`: total duration;
- `module_api_duration_seconds_bucket`: histogram buckets if enabled.

### 6.1. Invocation Rate by Module

~~~promql
sum by (target_module) (
  rate(module_api_duration_seconds_count[5m])
)
~~~

The result is invocations/second by target module over a 5-minute window.

### 6.2. Error Rate by Module

~~~promql
sum by (target_module) (
  rate(module_api_duration_seconds_count{outcome="error"}[5m])
)
~~~

This is failed invocations/second. It measures error rate (speed), not error ratio (proportion).

### 6.3. Error Ratio by Module

~~~promql
sum by (target_module) (
  rate(module_api_duration_seconds_count{outcome="error"}[5m])
)
/
sum by (target_module) (
  rate(module_api_duration_seconds_count[5m])
)
~~~

The result is the ratio of invocations with outcome error over total measured invocations. When there is no traffic, the denominator is 0 or no series exist; alerts need a volume condition to avoid alerting on empty data.

### 6.4. p95 Duration by Module

~~~promql
histogram_quantile(
  0.95,
  sum by (le, target_module) (
    rate(module_api_duration_seconds_bucket[5m])
  )
)
~~~

The result estimates p95 duration by target module. The Timer must publish a histogram and the registry must export bucket series. Percentiles computed from histograms can be aggregated across multiple instances; locally computed per-instance percentiles cannot simply be averaged into a cluster-wide p95.

## 7. Creating Prometheus Alert Rules for Module API Errors

A good alert needs:

- a clear condition;
- a long enough evaluation window to reduce noise;
- a minimum traffic threshold;
- a hold duration before firing;
- severity and runbook;
- stable labels for alert grouping.

Example alerting when error ratio exceeds 2% for at least 10 minutes, with invocation rate above 0.1 calls/second:

~~~yaml
groups:
  - name: module-api-alerts
    rules:
      - alert: ModuleApiHighErrorRatio
        expr: |
          (
            sum by (target_module) (
              rate(module_api_duration_seconds_count{outcome="error"}[5m])
            )
            /
            sum by (target_module) (
              rate(module_api_duration_seconds_count[5m])
            )
          ) > 0.02
          and on (target_module)
          sum by (target_module) (
            rate(module_api_duration_seconds_count[5m])
          ) > 0.1
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Module API error ratio is high"
          description: "Module {{ $labels.target_module }} has an elevated invocation error ratio."
          runbook_url: "https://runbooks.example.invalid/module-api-errors"
~~~

This is an example where the runbook URL and thresholds must be adapted to your environment. The thresholds of 2%, 0.1 invocations/second, and 10 minutes are not defaults from Spring Boot or Spring Modulith.

### 7.1. Alerting on High p95 Duration

~~~yaml
- alert: ModuleApiHighLatency
  expr: |
    histogram_quantile(
      0.95,
      sum by (le, target_module) (
        rate(module_api_duration_seconds_bucket[5m])
      )
    ) > 0.5
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Module API p95 latency is high"
    description: "Module {{ $labels.target_module }} p95 latency exceeds 500ms."
~~~

The 500 ms threshold is illustrative. Different operations have different latency budgets; if needed, add an operation tag with a finite set of values and define separate alerts for critical operation groups.

### 7.2. When to Use Page Severity?

Not every invocation error needs to wake up on-call. You can tier severity:

- **info:** business rejection ratio shifts but stays within baseline;
- **warning:** error ratio or p95 rises persistently with impact, though not yet critical;
- **critical/page:** a critical module is nearly down, error budget is burning rapidly, or core workflows are disrupted.

Alerts should tie to user impact and SLOs. A single exception inside a module is not by default a paging incident.

## 8. Coordinating Endpoint-Level and Module-Level Error Alerts

An HTTP request can call multiple modules. Therefore, have alerts at both the endpoint layer and module layer:

| Alert | Metric Source | Answers |
| --- | --- | --- |
| HTTP 5xx ratio | `http.server.requests` | Are users/API clients receiving errors? |
| HTTP p95 | `http.server.requests` histogram | Which endpoint is slow? |
| Module API error ratio | `module.api.duration` outcome | Calls to which module are failing? |
| Module API p95 | `module.api.duration` histogram | Which module boundary is slow? |
| Event processing failure/lag | Publication tracking, retries, or broker metrics | Which listener/consumer has not completed? |

### 8.1. Why Might Both Alerts Not Fire Together?

For example, a caller catches an exception from inventory and returns a 200 fallback. In that case:

- module API error ratio can increase;
- HTTP 5xx ratio does not increase;
- traces may show a module span error if the exception was recorded;
- logs may show WARN instead of ERROR.

Conversely, an endpoint may return 500 due to validation/config errors in orders before calling any other module. HTTP 5xx increases while module API error metrics do not.

This is not a contradiction; the two metrics measure two different boundaries.

## 9. Alerting Separately on Event Listener Failures

In event-driven modules, a single event publication can trigger one or more listeners. Listener failures can occur after the request that published the event has already finished.

Monitor the signals corresponding to the event mechanism in use:

- publication statuses still incomplete or failed in the event publication registry;
- retry counts;
- consumer lag if using a broker;
- message counts in dead-letter queues;
- age of unprocessed publications/messages;
- listener failure rate by module/event type.

Spring Modulith event publication metrics reflect publications, not listener success on their own. If using the Event Publication Registry, leverage publication status via the API/Actuator support for your running version and persistence configuration. With a broker, use consumer and DLQ metrics.

### 9.1. Example Alert for Backlogged Publications

Illustrative pseudo-query:

~~~text
pending_publications{listener="payments"} > 0
AND oldest_pending_age_seconds > 300
~~~

The metric names here are not guaranteed default Spring Modulith meter names. Export an explicit metric from your project's publication tracking or broker instrumentation, then replace the pseudo-query with actual names.

Alerting on the **age of incomplete work** is often more useful than alerting on every listener retry, because retries can be normal self-healing behavior.

## 10. Combining Module Spans with Alerts

Traces help explain root causes after an alert fires:

~~~mermaid
flowchart TD
    A["Prometheus alert: inventory error ratio elevated"] --> B["Open dashboard by target.module"]
    B --> C["Select time window and operation"]
    C --> D["Find sample trace with error"]
    D --> E["Read module entry span"]
    E --> F["Inspect child spans"]
    F --> G["Database / HTTP client / lock / downstream"]
    G --> H["Correlate logs and deployment"]
    H --> I["Mitigation and verify metrics"]
~~~

A sample trace might show:

~~~text
orders.place
└── inventory module entry [ERROR]
    ├── inventory.database-query [OK, 12ms]
    └── inventory.reserve-stock [ERROR, 1.8s]
        └── stock-database [TIMEOUT]
~~~

This is illustrative. Trace sampling may mean no trace exists for some failing invocations; alerts should still rely on unsampled metrics.

### 10.1. The Module Graph Helps Scope Impact

When the inventory module fails, the module graph shows which modules depend on the inventory API. Combine the graph with telemetry to answer:

- Which callers could be impacted?
- Which modules need checking after an API change?
- Is there an unexpected dependency widening the blast radius?
- Which modules call inventory directly or via events?

The module graph provides structural information; it does not replace runtime metrics and traces.

## 11. Reducing Alert Noise and False Positives

### 11.1. Use Minimum Volume

A 100% error rate on one invocation in 5 minutes is not necessarily an outage. Add a minimum volume condition as shown in the sample PromQL to avoid alerting on a single isolated failure.

For low-traffic modules, use a longer window or alert on absolute error counts instead of a pure ratio.

### 11.2. Use `for` Duration

The `for` attribute requires the condition to persist for a duration before the alert fires. It prevents alerts from brief spikes or scrape noise.

However, setting it too long delays outage detection. Choose based on severity and desired response time.

### 11.3. Group and Inhibit Alerts

In Alertmanager:

- group by service, environment, and target module;
- bundle multiple alerts from the same root cause to avoid sending too many notifications;
- inhibit detailed alerts when an overarching critical alert is already active;
- configure a sensible repeat interval;
- include a runbook URL and owner.

For example, when the entire shop-service cannot be scraped, you can suppress child module alerts missing data because the root cause is that the monitoring target is down.

### 11.4. Distinguish No Data from Healthy

Missing series can mean:

- the module has not been invoked yet;
- the meter has not been created yet;
- the target cannot be scraped;
- traffic is zero;
- exporter/registry failure;
- wrong metric name or tag query.

Do not treat every no-data case as healthy. Create a separate alert for scrape failures and consider synthetic checks for critical APIs.

## 12. Alerting on Error Budget and SLOs

If a module API has an SLO, such as 99.9% of technical invocations completing successfully over 30 days, the error budget is 0.1% of invocations. However, you must define:

- which invocations count in the SLI;
- whether business rejections count as failures;
- how timeouts and cancellations are classified;
- whether retries are counted once or per attempt;
- which operations are on the critical path;
- how to handle periods with zero traffic.

A high 5-minute error ratio may require a fast alert; error budget burn rate shows how quickly the long-term budget is being consumed. The two alert types complement each other.

### 12.1. Define Success Before Writing Queries

For example:

- success: module API returns a valid result;
- rejected: normal business rule rejection;
- error: technical exception or unexpected failure.

If you lump rejected into error, dashboards may report the inventory module as failing merely because many orders are out of stock. If you exclude timeouts from error, alerts miss technical failures. Semantics must stay consistent across code, metrics, and runbooks.

## 13. Investigation Workflow When an Alert Fires

1. Confirm which environment and service the alert belongs to.
2. Check whether the scrape target is UP to rule out monitoring failure.
3. Inspect request/invocation rate and minimum volume.
4. Classify the outcome: error, rejected, or timeout.
5. Identify the target module and operation with the high error ratio.
6. Compare against deployments/config changes near the start time.
7. Find sample traces containing the corresponding module entry span.
8. Inspect child spans to find slow databases, HTTP clients, or dependencies.
9. Search logs by trace ID/span ID and inspect normalized exception messages.
10. If it is an async event, check publication tracking, retries, consumer lag, and DLQ.
11. Cross-check the module graph to identify impacted callers.
12. Apply mitigation, then monitor error ratio and p95 returning to baseline.

### 13.1. Example Scenario

An alert reports `target.module=inventory` with an 8% error ratio for 10 minutes.

Investigation:

- HTTP 5xx on `POST /api/orders` rose by 4%;
- module invocation metrics for inventory errors rose by 8%;
- sample trace shows the inventory module entry span failing after 1.5 seconds;
- database child span shows a timeout;
- log correlation reveals the connection pool was exhausted;
- the most recent deployment increased concurrency without increasing pool capacity.

Mitigation may be a rollback or adjusting pool/concurrency per the runbook. Afterward, verify that invocation error ratio, HTTP 5xx, and p95 drop back to baseline. These numbers are illustrative examples of the workflow.

## 14. Security and Cardinality of Alert Metrics

Metric labels are typically retained for a long time and generate many time series. Use only dimensions with a small set of values:

~~~text
target.module = inventory | payments | shipping | ...
operation     = reserve | authorize | create-shipment | ...
outcome       = success | rejected | error
environment   = local | staging | production
~~~

Do not put into tags:

- order ID/customer ID/event ID;
- trace ID/span ID;
- exception messages or stack traces;
- raw URLs/query strings;
- payloads or personal information.

If exception types are needed for investigation, log or trace them; if you want metrics by error group, map them to a finite taxonomy such as `timeout`, `dependency_unavailable`, `validation`, `unknown`.

Do not include tokens, passwords, cookies, or payment data in alert labels/annotations. Alert notifications may traverse email, chat, or external incident systems; send only metadata needed for investigation.

## 15. Configuring Actuator and Prometheus for Alerting

For continuous metrics, you need an appropriate Micrometer registry, such as Prometheus:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Expose the scrape endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    tags:
      application: shop-service
~~~

Illustrative Prometheus scrape config:

~~~yaml
scrape_configs:
  - job_name: shop-service
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - shop-service:8080
~~~

The `/actuator/prometheus` endpoint must be exposed and secured. Do not expose metrics endpoints to the public internet. In production, restrict network access to Prometheus, use authentication/TLS, or use a management network per platform policy.

Actuator `/actuator/metrics` is useful for diagnosing meters on a single instance; Prometheus and Alertmanager form the pipeline for continuous collection, rule evaluation, and alert delivery.

## 16. Testing Alert Rules

Before deploying, verify:

- metrics are created when the module API is called;
- outcome error is recorded when an exception escapes the invocation;
- business rejections are classified properly;
- timer count and histogram buckets appear;
- PromQL returns expected results with and without traffic;
- minimum volume prevents alerts from tiny sample counts;
- `for` delays the alert as expected;
- Alertmanager groups/inhibits/routes to the right team;
- runbook URL opens and contains remediation steps;
- async listeners are tested separately from sync module APIs.

Prometheus supports rule testing via `promtool test rules` with rule test files. You can create fixture metrics for cases such as:

1. No errors.
2. Error ratio below threshold.
3. Error ratio above threshold with low volume.
4. Error ratio above threshold with sufficient volume.
5. p95 exceeds latency budget.
6. Scrape target down.
7. Module not called during the window.

Do not only test PromQL against production data after enabling the alert; verify rules before rollout.

## 17. Module API Alerting Implementation Checklist

- [ ] Identify module API boundaries and critical callers.
- [ ] Distinguish synchronous calls from asynchronous event listeners.
- [ ] Verify Spring Modulith module entry spans are active.
- [ ] Do not use trace sampling as a source for counting failed invocations.
- [ ] Check whether a suitable built-in invocation metric exists before adding custom meters.
- [ ] If needed, instrument Timer/Counter at a single boundary to avoid double counting.
- [ ] Outcomes distinguish success, rejected, and error per business semantics.
- [ ] Target module/operation tags have low cardinality and are whitelisted.
- [ ] Do not put business IDs, trace IDs, or exception messages into metric labels.
- [ ] Have queries for invocation rate, error ratio, and p95 duration.
- [ ] Alerts include minimum volume, `for` duration, severity, and runbook.
- [ ] Have a separate alert for scrape failure/no data.
- [ ] Event listener failures have dedicated metric/tracking/retry/DLQ signals.
- [ ] Actuator/Prometheus endpoints are secured.
- [ ] Prometheus rules tested across normal, error, and low-traffic scenarios.
- [ ] Runbook clearly explains how to inspect traces, logs, module graph, and dependency metrics.

## 18. Practice Exercises

1. **Error distinction:** Why can an exception in a synchronous module API cause an HTTP request to return 500, while an async listener failure does not change the initial request's status?
2. **Signals:** What metadata does a Spring Modulith module entry span provide? Why shouldn't trace counts be used for exact error rates?
3. **Metric design:** Propose tags for a Timer measuring invocation duration of the inventory API.
4. **Cardinality:** Why should order IDs, trace IDs, or exception messages not be used as metric tags?
5. **Code:** Explain why a Timer wrapper must record outcomes in both success and exception branches.
6. **Semantics:** A module returns a normal `REJECTED` result when out of stock. Should this be counted as a technical error? Propose an outcome.
7. **PromQL:** Write an error ratio query by target module and explain how to handle zero-traffic periods.
8. **Alerting:** Why are minimum volume and `for` duration needed before paging?
9. **Async:** Propose signals to alert when the payments listener fails after the HTTP request returned 2xx.
10. **Tracing:** An alert reports an elevated inventory error ratio. How do you use module spans and child spans to find the failing dependency?
11. **SLO:** Design a success SLI for a module API with retries and business rejections; define how attempts are counted.
12. **Operations:** An alert fires while the Prometheus target is DOWN. Why must you resolve the monitoring pipeline before concluding the module is failing?
13. **Testing:** List test cases for a Prometheus alert rule with a volume threshold.
14. **Architecture:** How can the module graph help scope impacted callers after the inventory API fails?

## 19. Summary

Alerting on module API invocation errors requires distinguishing **failures at synchronous call boundaries**, **valid business rejections**, and **asynchronous event processing failures**. HTTP metrics show endpoint impact; Spring Modulith module entry spans help investigate specific calls; event publication tracking and consumer metrics cover asynchronous processing.

When alerting on error ratios and latency, use metrics with clear semantics, such as a Timer tagged with `target.module`, `operation`, and `outcome`. Use PromQL to calculate invocation rate, error ratio, and p95; add minimum volume, hold duration, severity, and runbooks to reduce alert noise.

Traces help identify root causes but can be sampled; the module graph clarifies structure but does not reflect runtime state. Combining metrics, logs, traces, event tracking, and the module graph enables operations teams to identify failing modules, impacted callers, and dependencies needing remediation. Alerts are investigation signals, not a substitute for transaction state or business correctness verification.

### Official References

1. [Spring Modulith — Production-ready Features: Observing Application Modules and Event Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html).
2. [Spring Boot — Metrics: Micrometer registries and Prometheus](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
3. [Spring Boot — Actuator Endpoints: exposure and access control](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
4. [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).
5. [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).
6. [Prometheus — Recording rules and alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
7. [Prometheus — Alerting overview](https://prometheus.io/docs/alerting/latest/overview/).
8. [Prometheus — promtool rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/).
