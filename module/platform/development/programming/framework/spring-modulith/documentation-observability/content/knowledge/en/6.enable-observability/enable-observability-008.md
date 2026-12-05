# Verifying Telemetry After Application Startup

A Spring Boot application starting up successfully only proves that the process reached a state ready to serve its configured features. It **does not prove telemetry is being generated, collected, exported, or displayed in an observability system**. An application using Spring Modulith must also verify whether actual interactions between **application modules** are recorded properly, and whether operational signals are sufficient to diagnose root causes when an asynchronously processed event fails.

This lesson belongs to the **Enable Observability** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` topic. The goal is to verify evidence in sequence: **application running → observation points active → meters/spans/logs generated → collection pipeline receiving data → signals usable for validating module boundaries**. The article uses Spring Boot Actuator, Micrometer, Spring Modulith, Prometheus, and an OTLP/trace backend as examples; you can substitute your own stack's backends.

> **Version note:** Illustrative artifacts and configuration properties match certain compatible Spring Boot 3.x and Spring Modulith releases. Check your BOM, dependency tree, endpoint list, and actual meter names before applying. No metric name, span name, or built-in endpoint should be assumed identical across all versions.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **successful startup**, **Actuator readiness**, **recorded metrics**, **exported traces**, and **telemetry actually arriving at the backend**.
2. Inspect health, the Actuator endpoint list, meters, and Prometheus exposition after the application starts.
3. Trigger a controlled request to confirm telemetry changes, including custom module measurements.
4. Trace from an HTTP request across module calls and locate correlated traces/logs.
5. Independently verify the application event branch, async consumers, and publication status when a registry is present.
6. Isolate faults stage by stage without confusing instrumentation issues with business logic failures.

## 2. Map of Stages to Verify

Suppose an order management application consists of three application modules:

- `order` receives HTTP requests and publishes the `OrderPlaced` event.
- `inventory` provides an API to check stock and listens for events to reserve inventory after commit.
- `notification` listens for events to send notifications.

A typical observability pipeline:

~~~mermaid
flowchart TB
    Startup["Spring Boot startup"] --> Bean["Spring context + instrumentation"]
    Bean --> Request["HTTP request / module call / event listener"]
    Request --> Obs["Micrometer ObservationRegistry"]
    Obs --> Meter["MeterRegistry: timer / counter"]
    Obs --> Tracer["Tracing handler: trace / span"]
    Request -. "Logs written by code / framework" .-> Log["Application log + traceId if MDC is present"]
    Meter --> Actuator["Actuator metrics / prometheus"]
    Actuator --> Prom["Prometheus scrape"]
    Tracer --> Export["OTLP exporter"]
    Export --> Collector["Optional collector"]
    Collector --> TraceStore["Tracing backend"]
    Log --> LogAgent["Log collector / shipper"]
    LogAgent --> LogStore["Log backend"]
    Prom --> Dashboard["Dashboards and alerts"]
    TraceStore --> Dashboard
    LogStore --> Dashboard
~~~

Stages can operate independently. For example, `/actuator/metrics` may have data while Prometheus fails to scrape; or HTTP timers appear while the tracing backend stays empty due to a missing tracing bridge, sampling, or OTLP receiver.

| Level | Verification Evidence | What Cannot Yet Be Concluded |
| --- | --- | --- |
| **L0 — Process** | Java process and Spring Boot started | Telemetry is enabled |
| **L1 — Actuator** | Required endpoints exist and are reachable | An actual request has been measured |
| **L2 — Instrumentation** | Meters or spans increment/appear after a request | External systems received the data |
| **L3 — Export/collect** | Prometheus target is up or OTLP receiver accepts spans | Dashboards are querying the right data |
| **L4 — End-to-end** | Metrics, traces, and logs are visible in backends | Business logic or event consumers definitely completed |
| **L5 — Business** | Order, inventory, and event states are verified | No uninstrumented failures remain |

Verify sequentially from the **data source** to the **storage destination**. This helps pinpoint the exact broken link.

## 3. Preparing an Observable Configuration

With Maven and compatible Spring Boot/Spring Modulith version management, a practice application might use:

~~~xml
<dependencies>
    <!-- Spring Boot endpoints and Micrometer integration -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Allow Prometheus to scrape metrics -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>

    <!-- Application module observability integration, when supported by version -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
    </dependency>

    <!-- Example using Micrometer Tracing via OpenTelemetry -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
~~~

This is an **illustrative dependency set**, not a mandatory list for every project. Starters may bring in some artifacts transitively; inspect the dependency tree to avoid duplicate declarations. The tracing exporter is useful only when an OTLP receiver/backend is running and configured.

Sample `application.yml` **for local environments only**:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

Meaning:

- `metrics` supports inspecting meter names and values through Actuator.
- `prometheus` outputs Prometheus-formatted data when the matching registry is registered.
- `probability: 1.0` reduces the chance of missing traces due to sampling during **practice**; do not leave it as the production default.
- `management.otlp.tracing.endpoint` points to an OTLP/HTTP trace receiver **if your Spring Boot version supports this property**. Running the app with a placeholder URL and no collector will prevent viewing traces in a backend.

If the application uses a different HTTP port or custom `management.server.port` or `management.endpoints.web.base-path`, substitute the right port and path in verification commands. Actuator endpoints are not exposed over HTTP wholesale by default; that is intentional to limit administrative exposure.

**Deployment safety:** management endpoints must be protected via authentication, authorization, or network restrictions; expose only endpoints you truly use. Opening them locally never justifies exposing them publicly on the Internet.

## 4. Checks Immediately After Application Startup

### Step 1 — Verify Process and Endpoints

Check startup logs to confirm the application completed startup and note its listening port. Then issue real HTTP requests:

~~~bash
curl -i http://localhost:8080/actuator
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
~~~

In Windows PowerShell, use `curl.exe` instead of `curl` to avoid PowerShell's built-in alias differences:

~~~powershell
curl.exe -i http://localhost:8080/actuator
curl.exe -i http://localhost:8080/actuator/health
curl.exe -i http://localhost:8080/actuator/metrics
~~~

`/actuator` acts as a discovery endpoint when endpoint links are enabled. Not seeing links does not necessarily mean Actuator is broken: it may be secured or configured differently. Check exposed endpoints and application configuration directly.

### Step 2 — Read Status Codes Instead of Only Response Bodies

| Result | Initial Interpretation | Next Check |
| --- | --- | --- |
| `200 OK` on `/actuator/health` | Health endpoint responded successfully | Confirm `UP` status and required health components |
| `503 Service Unavailable` | Health may be `DOWN` or `OUT_OF_SERVICE` | Inspect health contributors and dependencies like database/broker |
| `404 Not Found` | Wrong path/port, or endpoint missing/unexposed | Check dependencies, web exposure, base path |
| `401 Unauthorized` | Unauthenticated | Provide valid credentials/token to permit inspection |
| `403 Forbidden` | Reached endpoint, but insufficient permissions under policy | Check authorization and security rules |
| Connection refused/timeout | Cannot connect to host/port | Check process, port, container network, proxy/firewall |

**Health is not telemetry:** `UP` does not verify that the tracing exporter is delivering spans or that Prometheus targets are scraping. It only reflects configured health contributors and may have narrower scope than operational observability.

### Step 3 — Is Spring Modulith Information Visible?

If your Spring Modulith version and dependencies support the `modulith` Actuator endpoint and it is exposed, check:

~~~bash
curl -i http://localhost:8080/actuator/modulith
~~~

This endpoint displays **application module structural metadata** per your version's capabilities. It is neither a Prometheus metrics scrape endpoint nor an OTLP receiver. If it returns `404`, check endpoint presence/registration/exposure before drawing conclusions about the app. Lacking a `modulith` endpoint **does not mean** the source code is not modeled by Spring Modulith.

The module graph can also be verified in tests using `ApplicationModules.of(...).verify()` and the `Documenter` tool. That is **static** architectural verification, complementing runtime observation.

## 5. Verifying Metrics: Must Change After a Call

Right after startup, many meters already exist, whereas some business-operation meters **only appear after the operation executes**. Therefore, use a controlled request and know which signal to look for.

### Step 4 — Capture Baseline State Before Generating Traffic

~~~bash
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/http.server.requests
~~~

In a Spring MVC application configured with Micrometer, HTTP server metrics are typically present; however, exact meter names and tags can differ by version/instrumentation. Check the name list at `/actuator/metrics` first. A meter being absent **before any request has arrived** is not enough to conclude a configuration error.

### Step 5 — Send a Repeatable Request

Prefer a real API **safe to call in the test environment**. If the project lacks a stable endpoint, you can build a minimal example with two application modules:

~~~java
// com.example.shop.inventory.InventoryDiagnostics
package com.example.shop.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class InventoryDiagnostics {

    private final ObservationRegistry observations;

    public InventoryDiagnostics(ObservationRegistry observations) {
        this.observations = observations;
    }

    public String check() {
        return Observation.createNotStarted("shop.inventory.check", observations)
                .lowCardinalityKeyValue("application.module", "inventory")
                .observe(() -> "available");
    }
}
~~~

~~~java
// com.example.shop.order.OrderDiagnosticsController
package com.example.shop.order;

import com.example.shop.inventory.InventoryDiagnostics;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderDiagnosticsController {

    private final InventoryDiagnostics inventory;

    public OrderDiagnosticsController(InventoryDiagnostics inventory) {
        this.inventory = inventory;
    }

    @GetMapping("/demo/module-check")
    public String check() {
        return inventory.check();
    }
}
~~~

This example assumes the app uses Spring MVC and a package layout allowing `order` to call `inventory`'s public API. It illustrates an **application-named** observation. Do not assume Spring Modulith automatically creates a meter named `shop.inventory.check` without writing the code above.

Include this diagnostic endpoint only in **local/test environments**, never unconditionally in production. After starting the app with the example code, call it multiple times:

~~~bash
curl -i http://localhost:8080/demo/module-check
curl -i http://localhost:8080/demo/module-check
curl -i http://localhost:8080/demo/module-check
~~~

Expect HTTP `200` with body `available`. If your project has no demo endpoint, invoke a real business endpoint and look up the corresponding confirmed meter.

### Step 6 — Compare Meters Before and After Requests

~~~bash
curl -i http://localhost:8080/actuator/metrics/shop.inventory.check
curl -i http://localhost:8080/actuator/prometheus
~~~

Once the application context has registered a matching meter observation handler, you can see a meter for the `shop.inventory.check` observation after calling the endpoint. Inspect the actual count and total duration; do not assume JSON layout or statistic names are always identical. An observation only becomes a metric if the required handler/registry is active.

`/actuator/prometheus` can expose normalized series names derived from meters. For example, a timer can produce series such as `*_seconds_count` and `*_seconds_sum`; **take exact names from the output** rather than hardcoding assumptions. Computing p95 in Prometheus requires configured histogram buckets, not merely a basic timer.

> **Key takeaway:** a meter increasing after a request proves **instrumentation executed inside the application**. It does not yet prove Prometheus scraped it successfully.

## 6. Verifying Prometheus: From Exposition to Time Series

With the Prometheus registry, the typical flow is:

~~~text
MeterRegistry in application
     |
     v
/actuator/prometheus    <--- Periodic HTTP GET ---    Prometheus
                                                        |
                                                        v
                                                 Time series / query
~~~

Prometheus normally **actively scrapes (pulls)**; it does not wait for the app to push data to the scrape URL. Check three layers:

1. **Application:** `/actuator/prometheus` responds and contains the expected metric.
2. **Prometheus target:** host/port/path config is right and the target scrapes cleanly (usually shown as `UP` on the targets page).
3. **Query:** query using the **actually exported** series name; observe values changing as traffic continues.

Example query once you have confirmed the meter is exported as `shop_inventory_check_seconds_count`:

~~~promql
sum(rate(shop_inventory_check_seconds_count[5m]))
~~~

The series name in the example is **not a default name Spring Modulith guarantees to emit**; it illustrates using a timer's counter. If the metric lacks continuous samples across a long enough window, `rate(...[5m])` may not yet return expected results. For initial checks, query raw counts directly or inspect endpoint output.

If Prometheus shows `UP` yet the newly measured series is absent, check scrape timing, endpoint path, relabeling rules, naming conventions, and labels; avoid concluding a metric does not exist based solely on one bad query.

## 7. Verifying Traces: From HTTP Request to Backend

**Tracing** adds a perspective different from metrics: the path of **a single execution**. When measurement points are instrumented, you can see HTTP spans, business spans, and spans describing module interactions depending on version/integration.

### Step 7 — Know the Trace Export Pipeline

~~~mermaid
sequenceDiagram
    participant Client
    participant Boot as Spring Boot
    participant Obs as Micrometer Observation
    participant Tracer as Tracer / OTLP exporter
    participant Col as OTel Collector
    participant Store as Trace backend

    Client->>Boot: HTTP /demo/module-check
    Boot->>Obs: Start HTTP observation
    Boot->>Obs: Start shop.inventory.check
    Obs->>Tracer: Create / finish span if tracing handler is active
    Boot-->>Client: 200 available
    Tracer-->>Col: Export spans, possibly in batches
    Col-->>Store: Forward spans
~~~

The collector is an optional intermediary: the exporter can send directly to an OTLP-capable backend. The request completing **does not immediately mean** the backend has received the span, because batching, networking, the collector, and storage still occur.

### Step 8 — Locate the Newly Created Trace

In your tracing backend:

1. Select the application's exact service identity (such as `shop-application`); **do not assume each application module is a separate service**.
2. Select a time range covering the controlled requests, accounting for export delay.
3. Look for the HTTP request to `/demo/module-check` and the `shop.inventory.check` business span if the tracing handler creates spans for that observation.
4. Inspect `traceId`, span duration, instrumented attributes, and parent–child relationships if context was preserved.

Illustrative trace representation:

~~~text
service.name = shop-application
traceId = e5b0... (illustrative)

HTTP GET /demo/module-check        25 ms
  └─ shop.inventory.check          11 ms
~~~

**There is no guarantee** spans and labels will appear identically to this: HTTP instrumentation, Spring Modulith Insight, and application code may assign different names/attributes. Having `service.name` remain the application name is normal in a modular monolith.

For module interactions automatically observed by Spring Modulith, compare the **module graph** against actual spans, keeping in mind:

- The graph shows **static dependencies**; traces show **a subset of paths that ran and were measured**.
- Calls that bypass instrumentation points, internal bean calls, or code outside module detection scope may not generate corresponding spans.
- **Sampling** can drop traces. With `probability: 1.0` locally, you eliminate one cause of missing traces, yet still need to verify the exporter/backend.
- Missing a module span **is not sufficient to prove** that module did not run.

### Step 9 — Inspect the Exporter/Collector

If the backend is empty, trace backward from the end of the pipeline:

| Checkpoint | Question | Evidence |
| --- | --- | --- |
| Tracing bridge | Is the application creating spans? | Dependencies, handler configuration, and app-side tracing signals |
| Sampling | Was the request sampled? | Sampling configuration and trace state |
| OTLP exporter | Is it sending to the right protocol/host/port? | Connection/export error logs, endpoint configuration |
| OTLP receiver | Is the collector/backend listening? | Receiver configuration and internal telemetry/logs |
| Collector pipeline | Is the receiver wired to processors/exporters? | Logs, health status, receiver/exporter metrics |
| Trace backend | Is data stored and queried with the right service/time range? | Trace search or lookup by trace ID |

**Distinguish protocol and port:** OTLP/gRPC commonly uses port `4317`, OTLP/HTTP commonly uses `4318`, though not every deployment uses default ports. The URL `http://localhost:4318/v1/traces` only works if the app can reach that receiver; in Docker/Kubernetes, `localhost` may refer to the current container.

## 8. Verifying Logs and Trace Correlation

Logs answer questions aggregated metrics cannot answer, such as which exception a specific event's consumer threw. When Micrometer Tracing, MDC, and log patterns are properly configured, logs can include `traceId`/`spanId`:

~~~text
INFO traceId=e5b0... spanId=a93c... module=order
     operation=placeOrder outcome=success
WARN traceId=e5b0... spanId=b5d2... module=inventory
     operation=reserve outcome=retryable-failure
~~~

This illustrates a desired log format, not a mandatory default output of Spring Modulith. To verify:

1. Find application logs right after the test request.
2. Check whether logs include a trace ID field; if not, inspect MDC/structured logging configuration.
3. Use that same trace ID to locate the trace in the backend and related log entries.
4. If application logs show a trace ID yet the log backend lacks it, verify whether your log shipper/collector preserves those fields.

Do not place real order IDs, access tokens, emails, or sensitive data in metric tags. If using business correlation IDs in logs, apply appropriate data policies. `traceId` supports operational correlation; it does not replace a business idempotency key.

## 9. Verifying Telemetry of Events and Async Listeners

In a modular system, critical failures can occur **after the HTTP request has returned**. For instance, `order` saves an order and publishes `OrderPlaced`, then `inventory` receives the event after commit to reserve stock.

~~~mermaid
sequenceDiagram
    participant User as Client
    participant Order as order
    participant Inv as inventory listener
    participant Metrics as Metrics / Tracing
    User->>Order: POST /orders
    Order->>Order: Save order, publish OrderPlaced
    Order-->>User: 201 Created
    Note over Order,Inv: Listener may run asynchronously after commit
    Order-->>Inv: OrderPlaced
    Inv->>Inv: Reserve inventory or throw exception
    Inv->>Metrics: Measure invocations, duration, and errors
~~~

Here `201 Created` only reports the endpoint's return status per the application contract; it **does not prove** consumers finished. With `@ApplicationModuleListener` in Spring Modulith, post-commit and async execution must be evaluated against your actual version and listener setup.

### Signals to Inspect

| Signal | What to Check | Limitation |
| --- | --- | --- |
| **Event publish log** | Did `order` publish the event on the expected code path? | Logs alone do not prove commit or successful processing |
| **Publication registry**, if configured | Is the publication pending/completed or needing retry? | Does not automatically guarantee business idempotency |
| **Consumer metrics** | Invocations, errors, latency by module and event type | Retries can make invocation counts exceed unique event counts |
| **Listener trace/span** | Is the listener instrumented and linked to the original request? | Async branches may not form a single contiguous span tree |
| **Business state** | Are order and inventory states accurate after processing? | Requires authoritative data sources outside telemetry |

Spring Modulith provides an **Event Publication Registry** when configured with suitable persistence; this registry tracks publication lifecycles. It **is not a Collector** and does not automatically create every event metric. If you want custom per-consumer metrics, add a `Timer`/`Counter` or `Observation` around the listener.

Example consumer execution counter:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

class EventOutcomeMetrics {
    private final MeterRegistry meters;

    EventOutcomeMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    void recordInventoryResult(boolean success) {
        Counter.builder("shop.event.consumer.processed")
                .tag("consumer.module", "inventory")
                .tag("event.type", "OrderPlaced")
                .tag("outcome", success ? "success" : "failure")
                .register(meters)
                .increment();
    }
}
~~~

In a real listener, invoke this method **once per execution** in success/failure branches while ensuring exceptions are still rethrown or handled per business policy. The metric name above is **custom to the example**, not a built-in meter name guaranteed by Spring Modulith. Listener invocation count **does not equal** unique event count when retries occur.

### Verifying Context Propagation

When a listener executes on another thread, tracing context may fail to propagate from publisher to listener. Symptom:

~~~text
HTTP /orders    traceId=A
order publish   traceId=A
inventory event traceId=B   <-- May have lost context or started a new trace
~~~

If trace linkage is expected, check the executor actually used by the listener, context capture/restore mechanisms, and corresponding instrumentation. In supported Spring Framework/Micrometer versions, `ContextPropagatingTaskDecorator` can help pass context across executor tasks. With message brokers, corresponding mechanisms to inject and extract tracing headers are required.

**Do not equate context with transaction:** preserving a trace ID does not put the listener inside the already-committed transaction, nor does it guarantee exactly-once processing. For async tasks, trace links or correlation/event IDs can be more appropriate than forcing every span under an already-finished HTTP span.

## 10. Diagnostic Scenario: Telemetry Is Complete, Yet Business Logic Fails

Suppose the dashboard shows:

- HTTP responses succeed with low p95 latency.
- Prometheus records an increasing error counter in `inventory`.
- The tracing backend shows HTTP spans, yet no listener span in the same trace.
- The publication registry (if enabled) shows some incomplete publications.

Reasonable initial conclusion: **investigate post-HTTP event processing**. This is not yet sole proof of root cause. You must:

1. Verify `OrderPlaced` was actually published after the expected transactional steps.
2. Inspect listener exceptions in logs; cross-check failure metrics.
3. Check retries, idempotency, and publication status if a registry is present.
4. Check context propagation to understand why listener traces do not connect to HTTP.
5. Inspect order and inventory database state to confirm the business outcome.

Never alter the module graph just because a trace is missing a span. First separate **operational failures** from **missing instrumentation or missing telemetry**.

## 11. Troubleshooting Table by Pipeline Stage

| Post-Startup Symptom | Suspected Stage | Specific Verification |
| --- | --- | --- |
| `/actuator/health` unreachable | Process/port/network/security | Inspect startup logs, port, URL, HTTP status |
| Health is `UP`, `/actuator/metrics` returns `404` | Actuator endpoint or exposure | Check dependencies, base path, exposure settings |
| `metrics` exists, business meter missing | Instrumentation point or operation not yet run | Generate traffic, then query exact meter name |
| Meter exists, `/actuator/prometheus` returns `404` | Prometheus registry or exposure | Check registry, endpoint, and access permissions |
| Prometheus endpoint has data, target is `DOWN` | Scrape/network/auth/TLS | Inspect target, host/port/path, and connection errors |
| Target is `UP`, query returns empty | Series name, labels, scrape interval | Inspect raw series, adjust PromQL and time window |
| HTTP metrics exist, trace backend is empty | Tracing bridge, sampler, OTLP exporter or receiver | Check dependencies, sampling, exporter logs, collector |
| Only HTTP spans appear, no module spans | Modulith integration / call path / sampling | Check module detection and instrumentation scope |
| Traces appear delayed | Batching/export/storage | Wait a reasonable interval and check exporter/backend |
| Listener logs exist, different trace ID | Context propagation/async | Check executor, broker headers, correlation |
| Listener fails, HTTP still returns success | Post-commit/async processing | Inspect consumer, publication status, and business state |
| Metrics generate too many time series | High-cardinality tags | Bound label values; move entity IDs to controlled logs/traces |

For every issue, choose the **checkpoint closest to the source**: never start at the dashboard before confirming the application actually emits the corresponding meter/span.

## 12. Repeatable Quick Verification Workflow

Here is a sequence you can use when enabling observability in dev or staging:

~~~mermaid
flowchart TD
    A["Application started?"] --> B{"Health / Actuator reachable?"}
    B -->|"No"| X["Check process, port, security, exposure"]
    B -->|"Yes"| C["Trigger repeatable request"]
    C --> D{"Did meter increment after request?"}
    D -->|"No"| E["Check instrumentation and handlers"]
    D -->|"Yes"| F{"Can Prometheus scrape?"}
    F -->|"No"| G["Check registry, endpoint, and target"]
    F -->|"Yes"| H{"Did trace reach backend?"}
    H -->|"No"| I["Check tracing, sampling, OTLP, Collector"]
    H -->|"Yes"| J["Cross-check module interactions / logs"]
    J --> K["Trigger event and check consumer"]
    K --> L["Verify business outcome"]
~~~

**Pass criteria** should be recorded as evidence, for example:

| Item | Minimum Evidence | Recorded Status |
| --- | --- | --- |
| Application | Startup logs, `/actuator/health`, and HTTP response | PASS/FAIL |
| Module graph | Module/API list matches expected scope | PASS/FAIL |
| Meter | Meter name and values change after request | PASS/FAIL |
| Prometheus | Target scrapes cleanly; series contains data | PASS/FAIL |
| Trace | Trace ID and spans for test request | PASS/FAIL |
| Log correlation | Logs can be linked via trace/correlation ID | PASS/FAIL |
| Event listener | Executions, errors, and post-commit status observed | PASS/FAIL |
| Business logic | Final state satisfies business rules | PASS/FAIL |

If Prometheus or a tracing backend has not been deployed yet, explicitly mark that stage **NOT CONFIGURED/NOT VERIFIED** instead of marking PASS solely from Actuator. This separates verified capabilities from planned configuration.

## 13. Hands-On Lab: Test Run and Intentionally Breaking One Stage

Run this on a Spring Boot application with at least two application modules and an API route callable in a test environment.

1. **Start up and verify the baseline.** Record the HTTP port, health status, and list of exposed endpoints.
2. **Invoke a controlled API.** Record timestamp, status, and a non-sensitive test ID; repeat at least three times to easily compare meter changes.
3. **Observe meters.** Fetch metric names from Actuator and compare counts and durations before/after traffic. Explain why timers appear later or why Prometheus names differ from Micrometer names.
4. **Observe Prometheus.** Check the exposition endpoint, target status, and query a real series; distinguish scrape errors from missing instrumentation.
5. **Observe traces.** Locate the request in the tracing backend and record service name, trace ID, span durations, and represented module interactions. Note which parts are uninstrumented or missing.
6. **Observe events.** Publish an event through the business flow; inspect the listener, handling errors, and correlation between the original request and consumer. If a publication registry exists, inspect publication status.
7. **Test a controlled telemetry failure.** Temporarily point the exporter to an inactive OTLP receiver or disable scraping in the test environment. Show that business requests can still succeed while backend data disappears; restore config and re-verify.
8. **Test a controlled business failure.** Have the listener throw an exception in tests and watch how metrics/logs/publication status change; verify final business state.

Record results using this template:

| Operation | App-Side Signal | Backend Signal | What Can Be Concluded | Unverified Aspects |
| --- | --- | --- | --- | --- |
| HTTP request | … | … | … | … |
| Module API call | … | … | … | … |
| Successful event consumer | … | … | … | … |
| Failed event consumer | … | … | … | … |
| OTLP connection lost | … | … | … | … |

### Self-Check Questions

1. Why can `/actuator/health` return `UP` while the trace backend remains empty?
2. Is seeing a new meter in `/actuator/metrics` enough to conclude Prometheus scraped it successfully?
3. After a request, a business meter is still absent. What causes are possible besides Actuator not being enabled?
4. Why can `service.name` for `order` and `inventory` be the same in a modular monolith?
5. If an HTTP request finishes before the listener runs, what additional signals are needed to measure consumer success/failure?
6. Why should `orderId` or `traceId` not be used as metric tags?
7. When traces break at an async listener, what should you check before concluding the listener did not run?
8. Distinguish an error where **no span is created**, an error where **spans are not exported**, and an error of **querying the backend incorrectly**.

## 14. Summary

After a Spring Boot application using Spring Modulith starts up, enabling observability is only complete when you **can generate traffic, observe signals at the source, verify the collection pipeline, and cross-check against business behavior**. Start with Actuator/health to verify platform status, use Micrometer metrics to confirm numbers change, Prometheus to verify scraping, tracing/OTLP to follow request paths, and logs plus event state to explain asynchronous failures.

**The module graph** shows how application module boundaries are defined; **telemetry** shows what ran and was recorded; **business data** confirms the final outcome. Verifying each stage in order prevents false conclusions when spans are missing, metrics are absent, or a consumer fails after HTTP already returned success.
