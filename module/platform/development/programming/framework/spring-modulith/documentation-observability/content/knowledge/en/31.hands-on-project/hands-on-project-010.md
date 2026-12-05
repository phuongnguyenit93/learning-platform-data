# Correlating Logs, Metrics, and Traces with a Correlation ID

When a user confirms an order in a Spring Boot application with multiple **application modules**, the request can travel from `orders` to `inventory`, publish `OrderConfirmed`, and trigger `notifications` on another thread. The operations team needs to answer: "Why has this order not received a notification?", "Which module saw increased latency?", and "Did a retry cause duplicate side effects?". Looking at an HTTP status code or a single isolated log line is not enough to stitch these events together.

This **Hands-on Project** lesson in **Spring Modulith Documentation & Observability** builds a mechanism to **correlate logs, metrics, and traces with a correlation ID**. You will organize module boundaries, publish events with durable identifiers, attach correlation IDs to logs, propagate tracing context across asynchronous execution, use Actuator/Micrometer for aggregate observability, and verify linkage through a realistic failure scenario. The example runs inside **a single Spring Boot application** without requiring microservices.

> **Principle:** A correlation ID helps *locate all records belonging to one business flow*. Metrics serve *aggregate statistics*, so **never put correlation IDs in metric labels**. A trace ID helps *follow a single execution path*; one business flow can span multiple traces, especially when an event is retried or replayed after a restart.

## 1. Learning Outcomes and Lab Scope

After this lesson, you will be able to:

1. Generate or validate `X-Correlation-ID` at the HTTP boundary, placing the validated value into MDC and the HTTP response.
2. Carry the correlation ID inside the `orders` **event contract** rather than relying solely on request-scoped `ThreadLocal`.
3. Link publisher and listener logs, distinguishing `correlationId`, `eventId`, `traceId`, and `spanId`.
4. Inspect a trace of `HTTP → orders → inventory` and locate the asynchronous listener when context propagation is enabled; still investigate effectively when traces are sampled out or after restarts.
5. Cross-reference `module.events.published`, listener handling metrics, and Event Publication Registry state without double-counting.
6. Run an end-to-end test suite proving logs, metrics, and traces support **the same diagnostic question** while avoiding sensitive data leaks and high cardinality.

The code snippets below are a **practice application skeleton**; running them requires implementing the repository, notification sender, database, compatible Spring Boot/Spring Modulith, and a tracing backend. Empty table cells represent placeholders for your test environment, not measured numbers.

## 2. Distinguishing Identifiers Used in Investigations

| Identifier | Created by | Scope and lifecycle | Where to use |
| --- | --- | --- | --- |
| `correlationId` | Application trust boundary or upstream system | One business journey; may span multiple requests/events/traces | Structured logs, event metadata, diagnostic queries |
| `eventId` | Publisher when creating an event | Stable across all processing attempts of the same event | Event contract, publication record, idempotency/audit |
| `traceId` | Tracer or upstream system per trace context standard | One distributed trace; may change on replay | Spans, trace backend, log correlation |
| `spanId` | Tracer | One unit of work inside a trace | Trace backend and logs |
| `orderId` | Order business domain | Long-lived | Database/API; controlled use only in telemetry |
| `attempt` | Retry/handler orchestrator | Each execution attempt of an event | Logs and event metadata; aggregate only in metrics |

**A correlation ID is not proof of authentication or authorization.** If accepting an ID from a client-supplied HTTP header, validate its format, length, and trust boundary; a client could choose a value colliding with someone else's. For flows requiring guaranteed internal uniqueness, **always generate a fresh ID at the trust boundary** and store any upstream ID in a separate controlled field.

**Never use `traceId` as an event idempotency key.** An event may be re-dispatched much later under a new trace. If two executions share the same `eventId` yet have different `traceId`s, they can still be two attempts for the exact same event.

## 3. Sample Application Architecture

The `shop` application has three modules, with a synchronous call from `orders` to the public API of `inventory` and an event flow from `orders` to `notifications`:

```text
com.acme.shop
├── ShopApplication.java
├── web
│   ├── CorrelationIdFilter.java
│   └── OrderController.java
├── orders
│   ├── OrderConfirmed.java
│   ├── OrderService.java
│   └── internal
│       └── OrderStatePort.java
├── inventory
│   ├── InventoryOperations.java
│   └── internal
│       └── InventoryService.java
└── notifications
    └── internal
        ├── OrderConfirmationListener.java
        └── NotificationSender.java
```

**Package note:** Under Spring Modulith's default model, direct sub-packages under the application's root package can be recognized as application modules. Thus `web` in this example may also be detected as a module; in a real project, pick an adapter/module detection layout that suits your design and **verify with `ApplicationModules`**. Place event types in the public API of `orders` so `notifications` never imports `orders.internal`.

```mermaid
flowchart LR
    U["HTTP Client"] --> W["Web: correlationId"]
    W --> O["orders"]
    O --> I["inventory: public API"]
    O --> E["OrderConfirmed(eventId, correlationId)"]
    E --> N["notifications: async listener"]
    W -.-> LOG["Structured logs"]
    O -.-> TRACE["Trace / span"]
    I -.-> TRACE
    N -.-> LOG
    N -.-> TRACE
    E -.-> MET["Event metrics"]
    N -.-> REG["Publication state"]
    N -.-> HAND["Handler outcome metrics"]
```

In the diagram, `orders → notifications` shows the **business event flow**. In the static Java dependency graph, `notifications` depends on the public event type of `orders`, so the edge direction generated by `Documenter` points the opposite way. **Static graphs and runtime traces are two different forms of evidence.**

## 4. Preparing Observability Infrastructure

Use a **compatible** Spring Boot and Spring Modulith BOM/version pair. Example dependency group for an app using Actuator, OpenTelemetry, and Prometheus:

```xml
<dependencies>
    <!-- Choose the Modulith starter with observability matching your release. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

This example uses `spring-modulith-starter-insight` to bundle production-ready features on release lines supporting that starter; on other releases, pick the **actual starters/artifacts for that version** and add `spring-boot-starter-actuator` or required observability modules. Never mix artifacts from different Spring Modulith generations. Projects may use **Brave** instead of OpenTelemetry; configure only one active tracing bridge.

Lab `application.yml` example:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus

logging:
  pattern:
    level: "%5p [cid:%X{correlationId:-},trace:%X{traceId:-},span:%X{spanId:-}]"
```

Exporter properties depend on the Spring Boot version; check your version's docs and startup logs to verify the exporter is active. `probability: 1.0` fits a **low-traffic practice environment**; production needs its own sampling policy and cost budget. `/actuator/prometheus` requires a Prometheus registry and exposed endpoint. Control access to management endpoints instead of exposing every endpoint publicly just to run the lab.

In modern Spring Boot, the tracing bridge can automatically populate `traceId`/`spanId` into MDC when a span is active. The pattern config illustrates printing them **alongside `correlationId`**. If your project already uses structured JSON logging, add these fields to the existing JSON schema instead of printing two log lines per request.

## 5. Creating the Correlation ID at the HTTP Boundary

For Servlet-based Spring MVC, place a `OncePerRequestFilter` ahead of controllers. The filter accepts a validly formatted `X-Correlation-ID` or generates a new UUID, storing the ID in a request attribute, response header, and MDC **within the request scope**:

```java
package com.acme.shop.web;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class CorrelationIdFilter extends OncePerRequestFilter {
    public static final String HEADER = "X-Correlation-ID";
    public static final String ATTRIBUTE = "correlationId";
    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{8,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String incoming = request.getHeader(HEADER);
        String id = incoming != null && SAFE_ID.matcher(incoming).matches()
                ? incoming : UUID.randomUUID().toString();

        request.setAttribute(ATTRIBUTE, id);
        response.setHeader(HEADER, id);

        try (MDC.MDCCloseable scope = MDC.putCloseable(ATTRIBUTE, id)) {
            chain.doFilter(request, response);
        }
    }
}
```

In the lab, accepting a format-checked header lets you watch a client-provided ID travel through the app. In production, **an external header is not trustworthy merely because it is syntactically valid**: you may need to generate an internal ID regardless of client input, whitelist trusted proxies, or rate-limit queries by ID. The regex blocks unusual characters and log injection, yet **does not prevent ID spoofing**.

`MDC.putCloseable` restores state when exiting the scope, reducing context leaks on reused servlet threads. This filter only manages synchronous Servlet dispatches in Spring MVC; if requests use async Servlets, WebFlux, or off-thread callbacks, configure proper propagation rather than assuming MDC automatically follows everywhere.

Test sending requests with and without the header and observe the responses:

```bash
curl -i -H "X-Correlation-ID: lab-order-123" \
  -X POST http://localhost:8080/orders/00000000-0000-0000-0000-000000000001/confirm

curl -i -X POST \
  http://localhost:8080/orders/00000000-0000-0000-0000-000000000001/confirm
```

The order ID here is illustrative: the endpoint must be implemented with a real test record and appropriate authorization. On the second request, the response should carry a server-generated `X-Correlation-ID`.

## 6. Passing the ID Through Controller, Service, and Event Contract

**Do not make business modules depend on MDC.** MDC is a thread-local logging utility; the publisher should receive the correlation ID as **validated input data** and embed it in the event when business flows require correlation across retries.

Illustrative controller:

```java
package com.acme.shop.web;

import com.acme.shop.orders.OrderService;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/{id}/confirm")
    ResponseEntity<Void> confirm(
            @PathVariable UUID id,
            @RequestAttribute("correlationId") String correlationId) {
        orders.confirm(id, correlationId);
        return ResponseEntity.accepted().build();
    }
}
```

**Public** event definition in the `orders` module:

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        String correlationId,
        Instant occurredAt
) {}
```

Business method handling the transaction and publishing the event:

```java
package com.acme.shop.orders;

import com.acme.shop.orders.internal.OrderStatePort;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderStatePort state;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(OrderStatePort state,
                        ApplicationEventPublisher events,
                        Clock clock) {
        this.state = state;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, String correlationId) {
        state.markConfirmed(orderId);
        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                orderId,
                correlationId,
                Instant.now(clock)));
    }
}
```

`OrderStatePort` is an internal interface/bean you must implement to persist state; a `Clock` bean can be provided via `Clock.systemUTC()`. In a real system, also validate state transitions, authorization to confirm orders, and **avoid publishing duplicate events** when a request is retried. Publishing happens inside the transaction so post-commit listeners observe the intended flow.

Each published event receives its own **`eventId`**, while `correlationId` is carried over from the request. When a listener is retried, processing **the same event** must preserve the same `eventId`; never mint a new event ID per attempt.

## 7. Handling the Event in Another Module and Preserving Log Correlation

The `notifications` module registers an `@ApplicationModuleListener` to execute after commit, asynchronously, and in its own transaction (per Spring Modulith semantics). It imports only `com.acme.shop.orders.OrderConfirmed`, never accessing `orders.internal`.

```java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrderConfirmationListener.class);

    private final NotificationSender sender;
    private final ObservationRegistry observations;

    OrderConfirmationListener(NotificationSender sender,
                              ObservationRegistry observations) {
        this.sender = sender;
        this.observations = observations;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        try (var cid = MDC.putCloseable(
                    "correlationId", event.correlationId());
             var eid = MDC.putCloseable(
                    "eventId", event.eventId().toString())) {

            try {
                Observation.createNotStarted(
                        "shop.notification.handle", observations)
                    .lowCardinalityKeyValue("module", "notifications")
                    .lowCardinalityKeyValue("event.type", "OrderConfirmed")
                    .highCardinalityKeyValue(
                        "event.id", event.eventId().toString())
                    .observe(() -> sender.sendForOrder(event.orderId()));
                log.info("order confirmation completed");
            } catch (RuntimeException ex) {
                log.warn("order confirmation handler failed", ex);
                throw ex;
            }
        }
    }
}
```

`NotificationSender` is a bean performing notification dispatch that you implement or mock. The `Observation` here **measures a meaningful business task**. If your version/application already instruments this exact handler with the same name and semantics, remove the redundant wrapper to avoid double instrumentation.

Both `MDC.putCloseable` scopes ensure each execution uses the current event's IDs without leaking IDs when the thread pool reuses threads. Both success and warning logs sit **inside the MDC scope** so the correlation ID is preserved even on failure. The exception is rethrown so the infrastructure knows the listener failed. Catching and only logging would let the Event Publication Registry mark processing complete even though the side effect failed.

**Common mistake:** trying to attach the entire `HttpServletRequest` or security tokens inside the event so listeners can extract a correlation ID. Events can outlive the HTTP request and get stored for replay; put only necessary, sensitivity-vetted metadata into events.

## 8. Propagating Tracing Context to Asynchronous Threads

Putting the correlation ID inside the event guarantees **log correlation across retries and restarts**, yet **does not automatically link spans into the same trace**. To propagate Micrometer Observation/tracing context when tasks run on an `@Async` executor in the same JVM, use `ContextPropagatingTaskDecorator` on Spring Framework 6.1+:

```java
package com.acme.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class EventExecutorConfiguration {

    @Bean("taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("modulith-event-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

Verify **which executor `@ApplicationModuleListener` actually uses**. If the app defines an `AsyncConfigurer`, a custom executor, or other auto-configuration, declaring a bean named `taskExecutor` alone does not guarantee the listener uses it. The task decorator only captures contexts with registered `ThreadLocalAccessor`s, and the task must be scheduled while the source Observation/tracer context is **still active**.

```mermaid
sequenceDiagram
    participant R as HTTP thread
    participant P as Publisher
    participant X as TaskExecutor
    participant L as Listener thread
    R->>P: confirm(id, correlationId)
    P->>P: publish OrderConfirmed(eventId, correlationId)
    P-->>X: after commit: schedule listener
    X->>X: capture active context
    X->>L: restore context in scope
    L->>L: MDC correlationId from event
    L->>L: execute + observation/span
    L-->>X: close scope, cleanup
```

In some cases, post-commit callbacks execute after the original observation has already closed; the decorator **cannot restore a context that no longer exists at capture time**. Therefore, this lab verifies two separate guarantees: **trace context when execution occurs near publish time** and **durable correlation IDs** inside events for investigation when traces are discontinuous.

A listener re-executed after an application restart is a **new execution**; the task decorator cannot read `ThreadLocal` from a terminated process. In that situation, the new trace can be correlated via persisted `eventId`/`correlationId` or span links if supported by your tracing stack. Never keep the initial HTTP span open for hours just to link a replay.

## 9. Designing Searchable Logs

In logs, identifiers should appear alongside **small, stable, semantic** fields. The example below shows three lines belonging to one business journey using **illustrative** data:

```json
{"ts":"2026-11-27T01:00:00Z","level":"INFO","module":"web","action":"confirm_requested","correlationId":"lab-order-123","traceId":"trace-A"}
{"ts":"2026-11-27T01:00:00Z","level":"INFO","module":"orders","action":"event_published","eventType":"OrderConfirmed","correlationId":"lab-order-123","eventId":"E-42","traceId":"trace-A"}
{"ts":"2026-11-27T01:00:01Z","level":"INFO","module":"notifications","action":"handler_completed","correlationId":"lab-order-123","eventId":"E-42","traceId":"trace-A"}
```

These are **three JSON Lines records**, each line a separate JSON object, not a JSON array document. Field names should conform to your real logging platform's schema. `traceId` is illustrative; at runtime the real value is assigned by the tracer and may be absent on some event listeners due to sampling or propagation.

A minimal schema:

| Field | Role | Rule |
| --- | --- | --- |
| `timestamp`, `level`, `service` | Establish time/source/severity | Standardize across modules |
| `module`, `action`, `outcome` | Filter by workflow | Use bounded names; avoid arbitrary values |
| `correlationId` | Trace a business journey | Validate format; enforce retention/access control |
| `eventId` | Trace an event across attempts | Include in logs relevant to event tracking |
| `traceId`, `spanId` | Pivot from logs to traces | Provided by tracer, never fabricated |
| `error.category` | Distinguish validation/timeout/dependency errors | Use a bounded taxonomy |

Never log full event payloads, HTTP request bodies, access tokens, credentials, or personal data just for debugging convenience. Under high load, log only **significant state transitions**, errors, retries, and audit-required successes; leave aggregate counts to metrics. Your log backend needs appropriate retention and access controls.

## 10. Binding Metrics to Module and Outcome, Never Correlation ID

To spot recurring failures in `notifications`, operators need attempt counts, success/failure splits, and processing latency **by module and event type**. A Micrometer `Timer` records both duration and count. A simple option:

```java
package com.acme.shop.notifications.internal;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

final class HandlerMetrics {
    private final MeterRegistry registry;

    HandlerMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void measure(Runnable action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            action.run();
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            Timer timer = Timer.builder("shop.notification.handle")
                .tag("module", "notifications")
                .tag("event.type", "OrderConfirmed")
                .tag("outcome", outcome)
                .register(registry);
            sample.stop(timer);
        }
    }
}
```

This is an **alternative** to measuring duration with `Observation` in section 7; choose **only one** mechanism if both measure the same task and would emit duplicate metrics. Handler success/failure cannot be inferred from `module.events.published`, because the publish counter does not count listener completions.

Valid tag examples: `module=notifications`, `event.type=OrderConfirmed`, `outcome=success|failure`. Do not do this:

```java
// DO NOT DO THIS: every eventId spawns a distinct time series.
Timer.builder("shop.notification.handle")
    .tag("eventId", event.eventId().toString());
```

Why: the number of distinct `eventId` values grows with every event, causing cardinality explosion. For a metric with 3 modules × 5 event types × 2 outcomes, potential tag combinations total only **30**; adding 100,000 event IDs can balloon combinations to **3,000,000**. Even if not every combination materializes, dynamic IDs pose an obvious storage and performance hazard.

To investigate a specific event, grab `correlationId` or `eventId` from logs/traces, then consult **aggregate metrics for that time window and module** to see whether the issue is widespread. Connect metrics to traces via **time window, service, module, outcome**, and **exemplars when supported by exporter/backend**; never force a separate metric series per trace ID.

## 11. Verifying Data Across Actuator, Exporters, and Trace Backends

Example checks **after sending a controlled request**:

```bash
# Health and registered meters.
curl -fsS http://localhost:8080/actuator/health
curl -fsS http://localhost:8080/actuator/metrics

# Event counter, if supported by your Spring Modulith version and config.
curl -fsS http://localhost:8080/actuator/metrics/module.events.published

# Business duration metric, if instrumented per section 10.
curl -fsS http://localhost:8080/actuator/metrics/shop.notification.handle

# Only when a Prometheus registry and endpoint are configured.
curl -fsS http://localhost:8080/actuator/prometheus
```

In supported versions, Spring Modulith creates `module.events.published` and per-event-type counters. **Inspect the runtime meter list** and check your version's docs rather than hard-coding metric names across every release.

When exported to Prometheus, Micrometer metrics can be renamed with unit suffixes. For example, a counter appears as `module_events_published_total`, while a `Timer` exports `_seconds_count`/`_seconds_sum` series or histogram buckets if enabled. Only write PromQL after verifying the **actual names/labels present at `/actuator/prometheus`**.

Illustrative queries:

```promql
sum by (module_identifier) (rate(module_events_published_total[5m]))
```

```promql
sum by (outcome) (rate(shop_notification_handle_seconds_count[5m]))
```

Use these two queries only when the raw exporter actually emits those exact metric names and labels. If your exporter normalizes names/tags differently, adjust to match live output. `rate(...[5m])` computes per-second average rate, which can stay near 0 when the lab sends only one event; inspect **counter deltas** directly for initial verification.

**Pinpointing where telemetry is lost:**

| Source that has data | Source missing data | Where to investigate next |
| --- | --- | --- |
| Publish log | `MeterRegistry` | Did the event pass through an instrumented publisher? Modulith version, module detection, observability |
| MeterRegistry | `/actuator/metrics` | Management port/path, matching registry, endpoint exposure/security |
| Actuator metrics | `/actuator/prometheus` | Prometheus registry/exporter, filters, endpoint |
| Prometheus endpoint | Dashboard | Scrape target, labels, datasource, time range, query |
| Listener log | Listener trace | Sampling, tracer/exporter, executor/context propagation |
| Publish counter | Listener log/registry completion | Transaction commit, listener registration, async executor, handler failures/retries |

Sending a request to **pod A** while reading `/actuator/metrics` on **pod B** will show no increment, because counters are process-local. Always record the build ID, instance, and time window during checks.

## 12. Runbook: Investigating from Metrics to Traces to Logs

Suppose a dashboard alerts that `OrderConfirmed` handling failures are rising. Do not start by dumping full event payloads; follow these steps:

```mermaid
flowchart TD
    A["Alert: handler failures rising"] --> B["Confirm metric + service + module + time range"]
    B --> C["Find error/slow traces in the same time window"]
    C --> D{"Matching trace found?"}
    D -->|Yes| E["Inspect critical path, error span, event ID if present"]
    D -->|No| F["Check sampling/exporter; search structured logs"]
    E --> G["Extract correlationId/eventId"]
    F --> G
    G --> H["Check publication state and attempts"]
    H --> I["Verify root cause, idempotency, and retries"]
    I --> J["Verify metrics/traces/logs after remediation"]
```

Step-by-step workflow:

1. **From metrics:** confirm `module=notifications`, event type, outcome, time window, p95 duration, and affected instance. Metrics show trends, not individual order IDs.
2. **To traces:** filter by service/time range, error status, and operation/module; if a sampled trace exists, inspect the handler span and downstream calls. Traces may be absent due to sampling.
3. **To logs:** follow the span's `traceId` to find logs; or search by `correlationId`/`eventId` to locate publish, begin/complete/fail logs for the same event.
4. **To the Event Publication Registry:** if durable publications are enabled, inspect target listener, processing status, attempts/retries, and completion time. Never treat the publish counter as a completion count.
5. **Conclude:** pinpoint whether the fault lies in the sender, queue/executor, transaction, context propagation, or telemetry pipeline. Prove it with evidence rather than guessing based on two close timestamps.
6. **Remediate and verify:** replay/test the event in a controlled way, confirm success outcome, and verify side effects did not duplicate.

A log with a valid correlation ID can still contain **spoofed client data** if the application accepts headers without source validation. Never treat a bare correlation string as proof of ownership or request origin. For security audits, combine a trusted principal, audit records, and validated business data.

## 13. Handling Retries, Restarts, and Broken Traces

With `@ApplicationModuleListener`, the listener runs after commit in its own transaction. If the sender fails, the listener should throw so the infrastructure records the failure. The **Event Publication Registry**, when enabled with compatible storage, tracks publications for transactional listeners; automatic resubmission after restart and completion semantics **depend on version and configuration**.

```text
Attempt 1:
  HTTP request, trace A, correlationId C-101
    orders.publish(OrderConfirmed(eventId E-1, correlationId C-101))
    notifications attempt 1 -> failed / incomplete

Application restarts; ThreadLocal from attempt 1 is gone.

Attempt 2:
  Registry resubmits E-1 per policy
    notifications attempt 2 -> trace B, correlationId C-101
    listener completes

Searching C-101 or E-1 -> finds both trace A and trace B (if retained).
```

`C-101`, `E-1`, and traces A/B are purely illustrative. The value of a durable correlation ID is preserving linkage **even across separate traces**. When two attempts process the same event ID, ensure the handler is **idempotent** or side effects are deduplicated.

Never log "notification sent successfully" before the downstream system actually acknowledges it. If a handler sends an email and crashes before the publication is marked complete, a replay could send it again. Tracing does not provide exactly-once delivery; enforce idempotency at the business layer.

## 14. Integration Testing: Proving All Three Signals Connect

Instead of unit testing the filter alone, run a full suite against a real tracing backend, metrics registry, and event infrastructure:

| ID | Test case | Expected observation |
| --- | --- | --- |
| T01 | HTTP without header | Server generates valid ID and returns `X-Correlation-ID` |
| T02 | HTTP with valid header | Filter adopts ID per policy; response and logs share the ID |
| T03 | Oversized header or disallowed characters | Rejected/safely replaced; logs contain no injection payload |
| T04 | Successful order | Event carries distinct `eventId` and accurate `correlationId` |
| T05 | Post-commit listener | Listener logs share `correlationId`/`eventId` and record outcome |
| T06 | Cross-module synchronous call | Module graph is valid and traces show instrumented boundary info |
| T07 | Async propagation | Trace/correlation links publisher and handler while context is active |
| T08 | Low sampling | Counters still capture aggregates; event remains traceable via logs/registry without a trace |
| T09 | Handler failure | Failure outcome metric, error log, publication not falsely marked complete |
| T10 | Event retry | Attempts keep the same `eventId`; side effects do not duplicate |
| T11 | Restart/replay | Correlation ID/event ID remain searchable even when runtime trace changes |
| T12 | Consecutive tasks on same worker | No MDC/Observation bleed from previous task into next |
| T13 | Actuator and dashboard check | Meters/exporter/queries align on the target instance |
| T14 | Many distinct IDs | Cardinality does not grow per ID in metric labels |
| T15 | Safety and overhead check | No secrets/PII in telemetry; CPU/log volume/traces within budget |

### Testing the Filter and Module Graph

A `MockMvc` controller test can verify the header, for instance:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// With a valid order fixture and active filter:
mockMvc.perform(post("/orders/{id}/confirm", orderId)
        .header("X-Correlation-ID", "lab-order-123"))
    .andExpect(status().isAccepted())
    .andExpect(header().string("X-Correlation-ID", "lab-order-123"));
```

The snippet above is a **test body**; place it inside a test class configured with `MockMvc`, database fixtures, and a valid `orderId`. Keep a separate module boundary test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {
    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

### Testing Async Execution and Log Correlation

In integration tests, invoke the confirmation API and **await a handler completion condition with a finite timeout**. Never rely on `Thread.sleep(5000)` to assume async work finished. Cross-check `correlationId` and `eventId` in controlled logs/registry/test sinks, then inspect traces from the exporter/collector.

When testing propagation, verify both cases:

1. **Same process run:** listener runs on the decorated executor with active context at scheduling time; trace/observation linkage matches expectations.
2. **Replay or sampling:** traces may differ or be absent; `eventId`/`correlationId` still connect logs and publication records.

Never test async behavior by calling `listener.on(event)` directly and concluding propagation works: a direct call bypasses `@Async`, transactional listeners, and Spring's event infrastructure.

### Checking `MeterRegistry` in Tests

For project-owned handler meters, you can read total counts across fixed tags:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

double totalAttempts(MeterRegistry registry) {
    return registry.find("shop.notification.handle")
        .timers().stream()
        .mapToDouble(Timer::count)
        .sum();
}
```

This is an illustrative helper and only returns data if the app uses the `Timer` from section 10. Compare **before/after** values around a test case rather than asserting a fixed total of 1, since prior runs may have updated the meter. Isolate tests or filter by tags to avoid cross-talk. If using `Observation` instead of `Timer`, inspect meters emitted by active Observation conventions rather than copying this helper verbatim.

## 15. Evaluating Correctness and Data Cost

Good telemetry answers diagnostic questions while keeping costs predictable:

| Aspect | Evidence to collect | How to constrain |
| --- | --- | --- |
| Metric cardinality | Number of meters/series per module, event type, outcome | Bounded tags; no dynamic IDs |
| Trace completeness | Fraction of traces found under sampling, span relationships | Instrument boundaries; use correlation IDs for long-lived events |
| Log usefulness | One ID locates publish, failure/completion, and retries | Log state transitions; avoid redundant success lines |
| Security | Audit span attributes, MDC, logs, and Actuator exposure | Redaction, access control, proper retention |
| Runtime overhead | CPU, heap/GC, p95/p99, log bytes/s, spans/s | Balance sampling/retention/detail |
| Event reliability | Publication status, attempts, idempotency | Never treat traces as a processing guarantee |

Measure under the **same workload** before and after adding instrumentation. Illustrative calculation:

\[
\text{CPU increase (\%)} =
\frac{CPU_{\text{after}}-CPU_{\text{before}}}{CPU_{\text{before}}}\times 100.
\]

When reporting results, state whether CPU is total percentage or CPU time/request; never mix units. If using exemplars to jump from metrics to sample traces, verify your exporter and backend actually support them; do not assume every Prometheus/OTLP stack emits exemplars.

A design fails acceptance if events can only be found by enabling full-payload logs in production, if listener failures go undetected when traces are sampled out, or if time-series count grows with order volume.

## 16. Capstone Exercise

### Requirements

The `shop` system accepts HTTP order confirmations, calls `inventory`, and publishes `OrderConfirmed`. The `notifications` listener runs asynchronously. On the dashboard, notification failures are climbing, yet the on-call engineer cannot tell which requests are affected. Add correlation IDs properly to investigate from **aggregate metrics → sample traces → specific logs and event publications**.

### Execution Steps

1. **Prepare the project:** three modules, valid public APIs, `ApplicationModules.verify()` passing, and module graph generated from the build.
2. **Enable telemetry:** configure Actuator, Micrometer metrics, a tracing bridge/exporter, and collector; verify HTTP/JVM metrics and sample traces reach the backend.
3. **Add the HTTP filter:** accept/validate or generate `X-Correlation-ID`, bind MDC in scope, and return the response header; handle untrusted IDs per policy.
4. **Propagate through events:** embed `correlationId` and `eventId` in `OrderConfirmed`; do not let `orders` read IDs from MDC.
5. **Instrument the handler:** wrap the business boundary with Observation or Timer; log outcomes and event IDs cleanly; rethrow exceptions for retry handling.
6. **Verify async execution:** attach `ContextPropagatingTaskDecorator` to the listener's actual executor, capture traces, and confirm zero MDC leakage between tasks.
7. **Inject a controlled failure:** make the sender fail once, observe failure metrics and publication status; retry the same event ID and verify idempotency.
8. **Follow the runbook:** start from the failure alert, check module/outcome, inspect any trace, search logs/registry by `correlationId` and `eventId`, and determine root cause.
9. **Test missing-trace scenarios:** lower sampling or replay after restart; verify the event is still traceable via durable IDs and logs/publications.
10. **Control costs:** execute T01–T15, verify metric tags hold no dynamic IDs, and measure CPU, series count, log bytes, and exported spans before/after.

### Handover Table Template

| Evidence | Actual result | Status |
| --- | --- | --- |
| Module graph and `verify()` result | Not yet measured | Not yet verified |
| Correlation ID in HTTP headers and MDC | Not yet measured | Not yet verified |
| Event ID/correlation ID in event and listener logs | Not yet measured | Not yet verified |
| Trace across `orders`, `inventory`, `notifications` | Not yet measured | Not yet verified |
| Event publish counter and handler Timer/Observation | Not yet measured | Not yet verified |
| Publication failure/retry/idempotency | Not yet measured | Not yet verified |
| Actuator/exporter/dashboard path | Not yet measured | Not yet verified |
| Cardinality/security/overhead | Not yet measured | Not yet verified |

Never fill the table with guessed results. Attach the build ID, Spring Boot/Spring Modulith/Micrometer versions, sampling config, collector config, sanitized logs/traces, and registry state so others can reproduce your results.

### Completion Criteria

A learner completes this lab when they can **trace from an aggregate error metric down to a specific event ID**, identify publisher and listener logs sharing the same correlation ID, inspect cross-module traces when tracing is captured, and still investigate retries/restarts when traces are absent. Simultaneously, metrics contain no correlation/event/order IDs in labels, sensitive data does not leak, and module boundaries remain intact.

## References

- [Spring Modulith — Reference Documentation](https://docs.spring.io/spring-modulith/reference/): module model, documentation, and observability.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and Event Publication Registry.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, module observability, and event metrics.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and context propagation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): trace/span IDs, sampling, log correlation, and exporters.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): distinguishing low-cardinality and high-cardinality key values.
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): propagation across executors.

**Correlating logs, metrics, and traces with a correlation ID** is an intentional design around identifiers and execution boundaries: metrics detect system-wide anomalies, traces reveal sampled execution paths, and logs plus publication records pinpoint individual events. With Spring Modulith, combining the module graph, Actuator, event metrics, and context propagation enables diagnosing both synchronous and asynchronous flows, even when an event is reprocessed long after its initial run.
