# Troubleshooting: Trace Loses Parent or Correlation ID

In a Spring Boot application using **Spring Modulith**, a request might start in the `orders` module, publish an `OrderPlaced` event, and then be handled by the `inventory` module on a different thread. When opening the tracing UI, you see `inventory`'s span appear as a separate trace missing its parent span, while the listener's logs sometimes lose `correlationId` as well. Blaming all of this on "broken tracing" easily leads to misconfiguring settings or fabricating parent-child links between tasks that no longer share the same lifecycle.

This lesson belongs to the **Troubleshooting** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. You will combine the **module graph**, **Spring Boot Actuator**, structured logging, **Micrometer Tracing**, event metrics, and **context propagation** to pinpoint exactly where context is lost. The goal is to distinguish instrumentation bugs, thread-handoff errors, cross-process/queue propagation failures, and cases where **a new trace is the right behavior** while the business correlation ID must still stay continuous.

## 1. Identify Four Distinct Symptoms

Three identifiers commonly appear in logs and traces:

- **`traceId`**: identifies an entire trace. Multiple spans belonging to one trace normally share the same `traceId`.
- **`spanId` / parent span ID**: identifies a single operation and encodes parent-child relationships. A child span records its parent from the active trace context at creation time.
- **`correlationId`**: an application-defined identifier connecting steps of the **same business workflow**, even when they span different traces or re-run after a restart.

`correlationId` is not a mandatory default attribute of W3C Trace Context. Do not expect Spring Boot, Micrometer, or Spring Modulith to automatically create, retain, and forward it across every business event unless the application designs that mechanism.

| Symptom | Typical Observation | Possibilities to Check |
|---|---|---|
| **Missing parent** | Span `inventory.reserve` has a `traceId` yet appears as a root/orphan in the UI | Parent was not exported, dropped by sampling, or the span was created outside the parent's scope. |
| **Split trace** | `orders` has traceId A, `inventory` has traceId B | Trace context did not cross an executor, broker/HTTP hop, or went through a replay. |
| **Missing correlation ID** | `orders` logs `correlationId=C42`; `inventory` logs show it blank | ID only lived in MDC/ThreadLocal, not in the event/headers, or was overwritten/cleared improperly. |
| **Only correlation ID remains** | Both sides share `C42`, with no `traceId` or two different traces | Missing tracing bridge/exporter/scope, or the trace ended before the consumer ran. |

**Note:** Not seeing a parent in the tracing UI is **not sufficient** to conclude propagation failed. The trace backend may drop spans due to sampling, storage limits, export failures, or data going to a different tenant/service.

### 1.1. When Same Trace vs. When a New Trace Is Appropriate

| Execution Path | Conditional Expectation |
|---|---|
| Synchronous calls in the same process/thread, inside an observation scope | Can create child spans in the same trace if instrumented. |
| `@Async` / executor within the same JVM | Requires propagation on the **exact executor** and compatible context accessors; otherwise a new root span may start. |
| `@ApplicationModuleListener` after commit, running asynchronously | Context can propagate if captured/restored at the right moment; do not assume the original HTTP parent always remains. |
| HTTP/gRPC/broker across two processes | Requires trace context injection/extraction across the protocol and instrumentation on both sides. |
| Publication replayed after restart or long delay | A new trace sharing the business correlation ID is usually appropriate; span links can connect them if supported by the stack. |

In particular, an application module in Modulith is a **source-code architectural boundary**, not an automatic 1-to-1 tracing boundary. An edge in the module graph does not guarantee a span, and a trace can cross JVM boundaries.

## 2. Reproduction Scenario: `orders` Publishes an Event, `inventory` Loses Parent

The sample application has two modules:

```text
com.acme.shop
├── orders
│   ├── OrderService.java
│   └── events
│       └── OrderPlaced.java
└── inventory
    ├── InventoryEventListener.java
    └── ReservationService.java
```

`orders` publishes `OrderPlaced` inside a transaction. `inventory` consumes the event with `@ApplicationModuleListener` and reserves stock after commit. The module graph allows `inventory` to use a named interface `orders :: events`. At runtime, we want to link logs sharing `orderId` and `correlationId`, while parent-span linkage depends on **trace lifecycle and actual context propagation paths**.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client
    participant O as orders
    participant E as Event publication
    participant I as inventory / async thread
    C->>O: POST /orders, traceparent T1, correlationId C42
    Note over O: MDC + active span belong to T1
    O->>E: OrderPlaced(eventId, orderId, C42)
    O-->>C: HTTP 202/200
    E-->>I: Listener receives event
    alt Context propagated while still valid
        Note over I: May create child span under T1
    else After restart or without context propagation
        Note over I: Starts new trace T2
    end
    I->>I: ReservationService.reserve
    Note over I: correlationId C42 must still be readable from event
```

For asynchronous events, **what must reliably survive retries** is business data sufficient to identify the event and correlation. Trace context can propagate during normal runs, but cannot substitute for a durable business identifier.

## 3. Evidence-Based Diagnostic Workflow

Before editing code, pick **one reproducible request**; record `orderId`, `eventId`, `correlationId`, timestamps, and module names. Start from the earliest point where signals are intact and trace forward to where context drops.

### 3.1. Four Decision Questions

```mermaid
flowchart TD
    A["Do publisher logs have traceId and correlationId?"]
    B{"Has traceId?"}
    C["Check Actuator, Micrometer Tracing bridge, log pattern, sampling"]
    D{"Does consumer have traceId?"}
    E["Check right executor or HTTP/broker injection/extraction"]
    F{"Does consumer share publisher's traceId?"}
    G["Check parent span export, sampling, scope, and backend"]
    H["Check async/replay: a new trace may be valid"]
    I{"Does consumer have correlationId?"}
    J["Check event payload/headers + MDC lifecycle"]
    K["Cross-check graph, traces, logs, metrics, and business outcome"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"Yes"| G
    F -->|"No"| H
    G --> I
    H --> I
    C --> I
    E --> I
    I -->|"No"| J
    I -->|"Yes"| K
    J --> K
```

The most important question: **at which exact point is the ID lost?** Do not hypothesize "broken listener" solely from the trace viewer; inspect logs before and after every boundary (HTTP ingress, publisher, executor submit, executor run, consumer, retry).

### 3.2. Boundary-by-Boundary Verification Matrix

| Measurement Point | Minimum Data to Record | If Missing, Check |
|---|---|---|
| HTTP ingress | `traceId`, `spanId`, normalized `X-Correlation-ID` header | Server instrumentation, filter order, tracing bridge, sampling. |
| `orders` before publish | `orderId`, `eventId`, `correlationId`, current trace | Did the event get the business ID; which scope is active? |
| At executor submission | Was context captured at submit time? | Exact executor, `TaskDecorator`, custom MDC accessor. |
| Start of `inventory` listener | Thread name, current trace/span, `event.correlationId` | Thread switch; does the listener read the event or ThreadLocal? |
| After restart / replay | Are `eventId` and `correlationId` unchanged? | Persistence/serialization, code regenerating IDs in the wrong place. |
| Outbound HTTP/broker | Are trace propagation headers and correlation header/payload present? | Instrumented client/broker producer; header allowlist; consumer extractor. |
| Tracing backend | Was the parent span received under matching service/tenant/time range? | Exporter, sampling, clock skew, ingest errors, retention. |

To prevent data leaks, log only controlled technical identifiers; never dump access tokens, customer data, or full payloads into logs/traces.

## 4. Enable Sufficient Observability for Diagnosis

This lab requires Actuator, Micrometer Observation, and a tracing bridge/exporter matching your Spring Boot version. Example Maven dependencies (versions must be managed via a compatible BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-observability</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
```

This example uses the Micrometer Tracing bridge to OpenTelemetry; do not mix in a second Brave bridge without an explicit reason. Specific OTLP exporter properties depend on your Spring Boot version and observability backend; inspect startup logs, dependency tree, and ingest endpoints instead of guessing whether data reached the server.

### 4.1. Lab-Only Configuration

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,applicationmodules
  tracing:
    sampling:
      probability: 1.0

logging:
  pattern:
    level: "%5p [traceId=%X{traceId:-},spanId=%X{spanId:-},correlationId=%X{correlationId:-}]"
```

`management.tracing.sampling.probability=1.0` makes full traces easy to see in a lab; in production, configure sampling according to cost/SLOs and security policy. `applicationmodules` is only present when a compatible Spring Modulith Actuator starter is included and the endpoint is provided; add `spring-modulith-starter-actuator` if required by your version's guide.

From an authorized environment:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/applicationmodules
```

**Do not expose Actuator publicly on the Internet.** In real operations, use a management port/internal network, authentication, authorization, and expose only required endpoints. The `applicationmodules` endpoint reveals module structure, not whether trace context propagated at runtime.

### 4.2. Check the Log Pattern Before Hunting for Spans

If logs lack `traceId` even at HTTP ingress, the fault may lie in tracing or logging configuration rather than `@ApplicationModuleListener`. If logs show `traceId` yet the backend is empty, inspect the exporter/collector and sampling first. If the backend shows spans yet logs lack `traceId`, check MDC logging config and compatible bridge libraries.

Remember MDC is **thread-bound** storage; it does not magically know that two threads process the same transaction, and `%X{correlationId}` simply prints whatever value was put into the current MDC.

## 5. Create and Store Correlation ID at the HTTP Boundary

A practical convention: accept `X-Correlation-ID` if valid; if missing or malformed, generate a new ID. Echo the ID in the response so callers can report issues and correlate logs. **Never** use arbitrary header values as metric names, file paths, or unsanitized log data.

```java
package com.acme.shop.observability;

import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class CorrelationIdFilter extends OncePerRequestFilter {
    private static final Pattern ALLOWED =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String supplied = request.getHeader("X-Correlation-ID");
        String correlationId =
            supplied != null && ALLOWED.matcher(supplied).matches()
                ? supplied
                : UUID.randomUUID().toString();

        response.setHeader("X-Correlation-ID", correlationId);

        String previous = MDC.get("correlationId");
        MDC.put("correlationId", correlationId);
        try {
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove("correlationId");
            } else {
                MDC.put("correlationId", previous);
            }
        }
    }
}
```

**Scope of guarantee:** the filter places the correlation ID into MDC on the request-handling thread and cleans up afterward. It does not guarantee preserving the ID across `@Async`, event listeners, retries, or other processes, nor does it automatically inject the ID into business events. With Servlet async dispatch, re-verify filter strategy and MDC on each thread; do not assume one thread from start to finish.

If the system needs to **trust** a correlation ID from a specific partner, authenticate the caller before trusting header values; headers arriving from the Internet can be spoofed. This lab uses format validation to block oversized inputs or unexpected characters, not as an authentication mechanism.

### 5.1. Carry the ID Inside Events as Part of the Contract

Define the event published by `orders`:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    String orderId,
    String correlationId,
    Instant occurredAt) {
}
```

The publisher obtains the normalized correlation ID from the **application boundary** and includes it in the event. If `OrderService` is invoked outside HTTP (scheduler, CLI, broker), that caller layer must supply a new correlation ID or forward an existing one; never assume `MDC.get("correlationId")` is always non-null.

Example application service method accepting the ID **explicitly**:

```java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(ApplicationEventPublisher events, Clock clock) {
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void placeOrder(String orderId, String correlationId) {
        // TODO: validate and persist the order via repository within the transaction.
        events.publishEvent(new OrderPlaced(
            UUID.randomUUID(), orderId, correlationId, clock.instant()));
    }
}
```

This example assumes the application provides a `Clock` bean and transaction manager. When replaying **the same event publication**, keep the persisted `eventId`/`correlationId` intact rather than re-calling `placeOrder` to generate a brand-new event. Putting explicit identifiers into events allows log correlation even across restarts, whereas trace/span context applies only to instrumented execution segments.

## 6. Fixing Lost Correlation ID in Listeners

First check whether **the event itself contains the ID**. If the event has `correlationId` yet the listener's logs do not, the problem likely lies in the new thread's MDC.

Listener using `@ApplicationModuleListener` and restoring the ID to MDC **solely within its execution scope**:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryEventListener {
    private static final Logger log =
        LoggerFactory.getLogger(InventoryEventListener.class);

    private final ReservationService reservations;

    public InventoryEventListener(ReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        String previous = MDC.get("correlationId");
        MDC.put("correlationId", event.correlationId());

        try {
            log.info("Start eventId={} orderId={}",
                     event.eventId(), event.orderId());
            reservations.reserveOnce(event.orderId());
            log.info("Completed eventId={}", event.eventId());
        } finally {
            if (previous == null) {
                MDC.remove("correlationId");
            } else {
                MDC.put("correlationId", previous);
            }
        }
    }
}
```

`ReservationService.reserveOnce` is business logic that must be implemented with transactions and an idempotency key, such as `UNIQUE(order_id)`; this listener example omits the repository. `MDC.put` does not create a trace span or parent span; it simply populates the correlation ID for logs inside that block. Saving and restoring the previous value prevents MDC leakage when thread pools reuse worker threads.

If events arrive from untrusted sources or lack a correlation ID, validate and normalize at the consumer boundary; do not call `MDC.put` with `null`. Internal events in this example require producers to supply a valid ID.

### 6.1. Do Not Use MDC as a Business Data Store

Never rely on `MDC.get("correlationId")` as the sole mechanism for passing IDs between modules. MDC can be lost across thread handoffs, when listeners are re-invoked by the event publication registry, or upon application restarts. **Durable event payloads or persisted metadata** are where a correlation ID meant to survive retries belongs.

Likewise, do not use `correlationId` as an idempotency key if a single correlation can span multiple orders/events. An order needs its own business key (`orderId` or reservation ID); the correlation ID is for investigation.

## 7. Fixing Lost Trace Parent Across Thread Switches

Micrometer Observation/Tracing typically stores the **current context** bound to a thread/scope. When executing via `@Async`, `CompletableFuture`, or an executor, the originating context does not travel automatically. An appropriate task decorator can capture and restore context at executor submission.

Example with Spring Framework 6.1+:

```java
package com.acme.shop.observability;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncContextConfig {

    @Bean(name = "taskExecutor")
    public Executor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-events-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

**Three things to confirm before calling it fixed:**

1. **Right executor:** does `@ApplicationModuleListener` or `@Async` actually run on this bean? If the framework or app config selects another executor, the decorator has no effect.
2. **Right context accessor:** Micrometer Context Propagation must have accessors for the trace/observation context being propagated. A custom MDC key like `correlationId` may require a dedicated accessor/mechanism; the decorator does not automatically guarantee every custom MDC key across all ecosystems.
3. **Right capture timing:** if the task is submitted only after the HTTP observation scope has already closed, there may no longer be a parent context to capture. When replaying after a restart, even a decorator cannot restore a closed parent span from a previous process.

Decorators add context capture/restore overhead. Apply them only on needed paths, measure performance impact, and ensure they do not retain sensitive data past valid lifecycles.

### 7.1. Creating Meaningful Observations in the Consumer

If you want a span/timer for stock reservation and the app has an appropriate Micrometer bridge installed, create an observation in the service:

```java
package com.acme.shop.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class ReservationService {
    private final ObservationRegistry registry;

    public ReservationService(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void reserveOnce(String orderId) {
        Observation.createNotStarted("inventory.reserve", registry)
            .lowCardinalityKeyValue("target.module", "inventory")
            .observe(() -> doReserveIdempotently(orderId));
    }

    private void doReserveIdempotently(String orderId) {
        // TODO: transaction/repository + UNIQUE(order_id).
    }
}
```

If an active trace context is present, the observation can create a child span per configuration. If none exists, it creates a root span in a new trace; **creating an observation does not reconstruct a lost parent**. Spring Modulith observability may already instrument certain module boundaries; inspect actual traces to avoid duplicating spans at the same boundary.

Do not put `orderId` or `correlationId` into `lowCardinalityKeyValue` on an observation that exports metrics. If an ID is needed for investigation, use controlled log/trace attributes with appropriate access permissions.

### 7.2. Same `traceId`, Missing Parent

If `traceId` matches, do not rush to modify the executor. Check sequentially:

- Was the parent span actually created/exported, or was it only an active context?
- Did the tracing sampler keep the parent and drop the child, or vice versa? Is there collector tail sampling or partial backend dropping?
- Was the parent span purged by retention, sent to a different backend, or filtered out by service/time range in the query?
- Was a span created **outside** the observation scope and given a manual `traceId` without propagating parent context?
- Do machine clock skew and span timestamps prevent the UI from rendering the hierarchy properly?

Trying to "fix" this by manually setting the same `traceId` does not guarantee valid parent linkage. Fix injection/extraction or observation scoping so the tracing library manages span relationships.

## 8. Across HTTP, Message Brokers, or Reactor

Not every lost parent originates from Spring Modulith's `@Async`.

| Propagation Boundary | Required Mechanism | How to Verify |
|---|---|---|
| HTTP client/server | Tracing instrumentation and header propagation (typically `traceparent`) | Verify outbound headers and server extraction. |
| Kafka/RabbitMQ/other | Producer injects and consumer extracts context in message headers | Track metadata on both sides, consider replay. |
| `@Async` / `Executor` | Capture/restore context on the exact executor | Compare thread name, executor bean, active span before/after. |
| Reactor | Compatible Context and propagation hooks/modes | Inspect reactive chains, schedulers, and blocking bridges. |
| Spring Modulith publication replay | Durable event metadata; new trace or span link if needed | Compare `eventId`, `correlationId` across replays. |

### 8.1. HTTP: Do Not Construct Clients Outside Instrumentation Config

If the app calls another service via `RestClient`, `WebClient`, or another HTTP client, use builders/clients instrumented by Spring Boot auto-configuration. Manually instantiating a client outside Spring configuration can bypass observation interceptors and omit `traceparent`.

Example W3C header:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Its fields are version, 16-byte trace ID, 8-byte parent ID, and trace flags. **Never concatenate a `traceparent` header string manually** in application code; let the tracing library inject it from the current context. Ensure the consumer also has extraction configured. If a proxy/gateway strips the header, traces will typically restart at the target service.

### 8.2. Brokers and Replay

Capturing context at the producer and storing it in message headers only helps if the consumer reads it back. Some broker/tracing SDKs come with built-in instrumentation while others require explicit setup. When a message is processed hours later, the parent span has already ended; stitching onto an ancient parent can make traces unreadable. In systems needing per-attempt/replay timing, start a fresh trace for the current execution and link via `eventId`/`correlationId`, or span links if your backend supports them.

**Never store arbitrary sensitive baggage/headers in the event publication database.** Whitelist required metadata, bound size and retention, and keep business correlation IDs in dedicated schema columns when appropriate.

## 9. Distinguish Tracing Problems from Event Delivery Failures

A listener with no logs may **never have been invoked**. Before blaming lost parent/correlation, verify the event pipeline:

- Did `orders` actually publish the event inside a committed transaction?
- Does `inventory` have a listener matching the exact event type, registered as a Spring bean?
- Does the event publication registry (if persistent) show pending publications, processing failures, or resubmissions?
- Did executor configuration reject tasks (full queue, shutdown), or did the listener throw an exception?
- Do application module boundaries permit `inventory` to depend on the public API containing `OrderPlaced`? Does `ApplicationModules.verify()` pass?

Illustrative architecture test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {
    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks **code-level dependency rules**. It does not verify that an event was consumed, an executor propagated trace context, or the backend received spans. To inspect the module graph and runtime metadata, use Spring Modulith `Documenter` and Actuator `applicationmodules` if the right dependencies are enabled; then correlate with event logs and traces.

### 9.1. Event Metrics and Traces Speak a Common Language

Define custom low-cardinality metrics:

| Illustrative Metric | Unit | Investigation Purpose |
|---|---|---|
| `shop.event.listener.attempts` | One listener invocation start | Are events being received/retried? |
| `shop.event.listener.terminations` | Method return or thrown error | Are listeners failing technically or finishing? |
| `shop.event.listener.duration` | Latency per attempt | Are workers slow or queues backing up? |
| `shop.event.publications.pending` | Snapshot of incomplete publications | Does the registry hold unacknowledged publications? |
| `shop.inventory.reservations.confirmed` | Business result committed per unique `orderId` | Did the business outcome actually complete? |

The names above are **application-defined examples**, not built-in metrics guaranteed by Spring Modulith. Retries can increment attempts multiple times while a reservation commits only once. Losing a trace parent **must never alter unique business completion counts**; protect state with transactions/idempotency rather than using trace IDs as business keys.

Example investigation log for an order across three attempts:

```text
10:00:01 orders     traceId=T1 correlationId=C42 eventId=E7 publish
10:00:02 inventory  traceId=T1 correlationId=C42 eventId=E7 attempt=1 error
10:00:05 inventory  traceId=T2 correlationId=C42 eventId=E7 attempt=2 committed
10:05:00 inventory  traceId=T3 correlationId=C42 eventId=E7 attempt=3 duplicate
```

`T1`, `T2`, `T3` here are illustrative symbols, not wire-format trace IDs. All three attempts share `eventId`, `correlationId`, and a single business outcome; differing traces can be signs of valid retries/replays.

## 10. Reproduction and Regression Testing Plan

Run this on a Spring Boot application with Spring Modulith observability, Actuator, and a tracing bridge. Use an order-creation endpoint emitting `OrderPlaced`, with the listener executing on the configured executor.

| Code | Scenario | Evidence / Expectation |
|---|---|---|
| TR-01 | HTTP request with `X-Correlation-ID=C42` | Response and `orders` logs contain normalized `C42`. |
| TR-02 | Request missing header or invalid header | App generates a new ID, never leaving it blank/null. |
| TR-03 | `orders` publishes event then `inventory` processes async | Event carries `C42`; listener logs retain `C42` across thread switch. |
| TR-04 | Executor without propagation | New trace / missing parent span observed; proven via `traceId` before/after submit. |
| TR-05 | Decorator enabled on the **exact** executor + accessor | Along paths with active context, child span links as supported by framework. |
| TR-06 | Restart then resubmit the same publication | `eventId` and `C42` preserved; a new trace may be valid. |
| TR-07 | Call another service over HTTP | Outbound `traceparent` and consumer extraction verified; trace links when properly configured. |
| TR-08 | Broker strips trace headers | Consumer may start a new trace; `correlationId` in payload still links the business chain. |
| TR-09 | Two requests with `C42`/`C43` run concurrently on pool | No ID leakage across threads/requests; MDC restored/cleared. |
| TR-10 | Sampling/exporter altered | Distinguishes missing parent in backend from actual propagation failure. |
| EVT-01 | Listener fails then retries | Attempts increment per run; business completions count only unique `orderId`. |
| MOD-01 | Run `ApplicationModules.verify()` and inspect graph | No boundary violations; event API is exposed. |

### 10.1. Recording Comparable Evidence

For each test case, save **one producer log line**, **one consumer log line**, `eventId`/`correlationId`, thread name, `traceId`, `spanId`, publication state, and post-commit business result. Findings should explicitly state whether a trace exists, whether the parent span appears, and the expected reason; never write merely "PASS/FAIL" based on span count.

When testing context propagation, execute **genuinely on the thread pool or event mechanism**. Calling a listener method directly inside a same-thread unit test will not uncover ThreadLocal/MDC bugs. For cross-process HTTP/broker tests, run two independent components/instances and inspect actual headers.

### 10.2. Lab Exercise: Isolating Each Cause

1. Run with valid tracing, exporter, and sampling configs; capture the trace of `POST /orders`.
2. Disable the task decorator on the active executor; compare `traceId` between publisher and consumer while confirming the event still carries the correlation ID.
3. Re-enable propagation on the exact executor; confirm context propagates along the real path, or identify where capture happened after scope closure.
4. Remove `correlationId` from the event in a lab branch; demonstrate consumer logs losing the ID after restart/replay. Restore the field and re-test.
5. Intentionally prevent the backend from displaying the parent span (e.g., alter query/sampling scope in a test environment); verify the app still propagates context even when the trace UI shows an incomplete tree.
6. Replay the same event and compare attempt counts against committed reservations to prove trace IDs and operational counters are not duplicate-prevention keys.

Never ship lab configurations that disable propagation or weaken Actuator security to production.

## 11. Remediation Rules by Root Cause

| Confirmed Root Cause | Appropriate Fix | What Not to Do |
|---|---|---|
| Missing Micrometer Tracing bridge/exporter | Add consistent tracing stack, verify ingest and MDC | Generate random `traceId` values into logs to fake tracing. |
| Span created outside observation scope | Create/observe spans while parent scope is active, using framework instrumentation | Manually reassign parent IDs as strings. |
| `@Async` uses a different executor | Identify the actual executor and attach task decorator/context propagation there | Configure a `taskExecutor` bean and assume the listener uses it. |
| Missing accessor for custom MDC | Register appropriate propagation or store ID in event; restore MDC in listener | Assume MDC always propagates automatically. |
| Correlation ID only in HTTP filter | Pass ID explicitly through service and event payload/metadata | Read HTTP ThreadLocal inside another worker thread. |
| Broker/proxy strips trace headers | Enable producer injection, consumer extraction, and header forwarding | Substitute correlation ID for standard `traceparent`. |
| Replay after restart | Accept a new trace, connect via `eventId`/`correlationId` or span links | Try to resurrect a closed parent span from prior JVM memory. |
| Parent hidden by sampling/export | Check tracer/sampler/collector/backend, service name, and query | Edit business code without supporting evidence. |
| Module graph misrepresents boundaries | Fix API/named interface and run `verify()` | Treat the trace graph as a substitute for architectural tests. |
| Retries double-count business outcomes | Use durable idempotency keys and transactions; separate attempt metrics | Use `traceId`/`correlationId` as a unique business counter. |

## 12. Completion Checklist and Review Questions

After remediation, the result is acceptable when:

- Given a user-reported `correlationId`, you can trace logs from `orders` to `inventory`, even if the event was retried or replayed after restart.
- When a trace splits, you can point out **the boundary creating the new trace** and explain whether it is a propagation bug or a valid lifecycle transition.
- When a parent span is missing, you inspect sampling/exporter/backend before altering instrumentation.
- Across thread switches, MDC is reset cleanly, never leaks previous request IDs, and dynamic IDs are never used as metric tags.
- Module dependencies are verified via `ApplicationModules.verify()`, event APIs are exposed, and tracing reflects instrumented paths.
- Retries never inflate **unique business outcomes**; attempt metrics and business metrics remain semantically distinct.

Review questions:

1. Two spans share the same `traceId` yet the UI shows a single root span: which causes do you check?
2. Why should `correlationId` still exist in the event payload even when `ContextPropagatingTaskDecorator` is enabled?
3. When a listener re-runs after a restart, why is a new `traceId` not necessarily a bug?
4. Does `MDC.put` create a parent span or establish trace context?
5. Why does configuring a decorator on the wrong executor fail to help `@ApplicationModuleListener`?
6. When a proxy forwards `X-Correlation-ID` yet strips `traceparent`, how do downstream logs and traces differ?
7. Does counting retries by `traceId` or `correlationId` yield accurate business metrics? Why?
8. Which part of the problem do `ApplicationModules.verify()` and `/actuator/applicationmodules` help investigate, and what can they not verify?
9. If the trace backend shows no parent while producer/consumer logs share the same `traceId`, which causes must you rule out before editing code?
10. Why should `orderId`, `eventId`, and `correlationId` never be low-cardinality tags on time-series metrics?

**Key takeaway:** tracing reveals **the execution path of a single run**, whereas a business correlation ID connects **executions sharing the same business context**. When a trace loses its parent or correlation ID, pinpoint the exact boundary losing it, cross-check event payloads and executors against Actuator/traces/logs, and fix where context is actually carried or restored. Do not force retries/replays into a fabricated parent-child trace just to make diagrams look continuous.
