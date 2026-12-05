# Async Event Fails to Link Trace

## 1. Symptoms and Diagnostic Scope

A Spring Boot application uses **Spring Modulith** to separate **application modules** along business boundaries. The **orders** module publishes an **OrderPlaced** event; the **billing** module handles the event with an asynchronous listener. Business logic succeeds, yet the tracing system shows two independent traces:

~~~text
Trace A — HTTP POST /orders
└── orders.place
    └── publish OrderPlaced

Trace B — no parent from Trace A
└── billing.onOrderPlaced
~~~

When investigating from the order-placement request, operators cannot find **billing**'s processing step, even though the listener completed. Logs may also lose **traceId** after switching to another thread. This is the **"Async event fails to link trace"** scenario in the **Troubleshooting** chapter.

In **Spring Modulith Documentation & Observability**, distinguish three concerns:

1. **Module architecture:** which module publishes events, consumes events, and is allowed to depend on which module. **ApplicationModules** and module graph documentation answer this from source code.
2. **Event delivery:** whether an event was published, delivered to listeners, completed, failed, or replayed. Spring/Spring Modulith event infrastructure, the event publication registry, and business data verify this.
3. **Tracing:** whether observations/spans of the publisher and listener belong to the same trace or are connected via **span links/correlation ID**. Micrometer Observation, Micrometer Tracing, OpenTelemetry, and context propagation address this part.

**Losing trace linkage does not mean losing the event**; conversely, seeing two spans in one trace does not prove the business transaction succeeded. This lesson guides you through verifying each layer, pinpointing when context is lost, fixing the appropriate propagation path, and writing reproducible tests.

After this lesson, you will be able to identify whether the fault lies in sampling/exporters, missing instrumentation, thread switching, post-commit callbacks, retries after restart, or messaging boundaries; configure an executor with context propagation; read trace trees accurately; and test before/after fixes.

**Example scope:** Java 17+, Spring Boot 3.x, Spring Framework 6.1+ when using **ContextPropagatingTaskDecorator**, Spring Modulith, and Micrometer Tracing with OpenTelemetry integration. APIs and property names may vary according to your project's BOM and specific versions.

## 2. How Traces, Spans, and Context Differ

A **trace** describes causal relationships across operations. Each **span** has a **traceId**, a **spanId**, and optionally a **parentSpanId**. **Trace context** carries information about the current span, sampling decision, and relevant propagation fields. In OpenTelemetry, context can be attached to a scope so subsequent operations become child spans or appropriately linked spans.

| Data | Role | Common Confusion |
| --- | --- | --- |
| **traceId** | Identifies a trace. | Two spans sharing a traceId do not necessarily have a direct parent-child relationship. |
| **spanId** | Identifies a span. | Distinct from traceId; never use spanId as a business correlation ID. |
| **parentSpanId** | Indicates the direct parent span, if any. | Across async messaging, systems may use span links instead of parent links. |
| **ObservationRegistry** | Manages observations and handlers in Micrometer. | Creating an observation does not guarantee a span if a tracing handler/bridge is missing. |
| **MeterRegistry** | Stores and exports counters, timers, gauges. | Having metric values does not mean traces were created or linked properly. |
| **Trace context propagation** | Transfers context across threads/processes/messages. | Copying MDC/log variables alone does not propagate OpenTelemetry context. |
| **Event publication registry** | Tracks event publications and handling per configured Spring Modulith mechanism. | Not a tracing exporter and does not automatically restore ThreadLocal context after restarts. |

Micrometer Tracing typically tracks the current span via a thread-bound scope mechanism, while the observability stack may bind to OpenTelemetry context. **ThreadLocals on the publishing thread do not automatically appear on the listener thread**. When work is handed off to an executor, context must be captured at **submission time** and restored when the task runs, or carried explicitly via a carrier (message headers/event metadata) when crossing queues or deferred processing.

### Two-Path Sequence Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client
    participant O as orders
    participant X as Executor
    participant B as billing listener
    participant T as Tracing SDK
    C->>O: POST /orders
    O->>T: Start span orders.place (Trace A)
    O->>X: Submit OrderPlaced handling task
    Note over O,X: Capture observation/trace context at submit
    X->>B: Execute task on another thread
    B->>T: Start span billing.onEvent
    Note over B,T: With context: same Trace A<br/>Without context: new root trace
    B-->>X: Processing finished
    O-->>C: Order result
~~~

In synchronous listener tests, staying on the same thread can make everything pass, only for the bug to surface once **@Async**, **@ApplicationModuleListener**, an executor pool, or a broker is active. Therefore, reproduce using the exact runtime dispatch path.

## 3. Pinpointing the Break via a Spring Modulith Example

Assume the root package is **com.example.shop**, with two application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderService.java
│   └── OrderPlaced.java
└── billing/
    └── BillingEventListener.java
~~~

The event contract should be exposed on the valid API of the **orders** module, for example:

~~~java
package com.example.shop.orders;

public record OrderPlaced(String orderId) {}
~~~

The following snippet creates a stably named observation in the publisher:

~~~java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;
    private final ObservationRegistry observations;

    public OrderService(ApplicationEventPublisher events,
                        ObservationRegistry observations) {
        this.events = events;
        this.observations = observations;
    }

    public void place(String orderId) {
        Observation.createNotStarted("orders.place", observations)
                .lowCardinalityKeyValue("module", "orders")
                .observe(() -> events.publishEvent(new OrderPlaced(orderId)));
    }
}
~~~

This example omits transactions to isolate the thread-handoff issue. Production code persisting orders inside transactions must adjust publication and transaction boundaries accordingly.

The listener defines its own observation so execution can be measured:

~~~java
package com.example.shop.billing;

import com.example.shop.orders.OrderPlaced;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class BillingEventListener {

    private final ObservationRegistry observations;

    public BillingEventListener(ObservationRegistry observations) {
        this.observations = observations;
    }

    @Async("moduleEventExecutor")
    @EventListener
    public void on(OrderPlaced event) {
        Observation.createNotStarted("billing.on-order-placed", observations)
                .lowCardinalityKeyValue("module", "billing")
                .observe(() -> {
                    // Process payment, persist data, emit downstream events...
                });
    }
}
~~~

**These two observations only produce spans when a tracing handler is properly wired into `ObservationRegistry`.** The names **orders.place** and **billing.on-order-placed** are custom names chosen for this lab, not fixed span names across all Spring Modulith versions.

In the snippet above, the crucial detail is that **task submission** happens inside the **orders.place** observation. If the task runs on an executor without context propagation, the listener still handles the event, yet the new span becomes the root of Trace B.

With Spring Modulith's **@ApplicationModuleListener**, semantics may include post-commit asynchronous execution, often paired with the event publication mechanism. Do not assume swapping **@EventListener** for that annotation preserves submission timing: **post-commit callbacks may fire after the original observation has already closed**. Section 7 diagnoses that case separately.

## 4. Triage Before Editing Code

Before altering executors, verify whether trace data is already being created and exported properly. Diagnostic checklist:

| Observed Symptom | Primary Hypothesis | Evidence to Inspect |
| --- | --- | --- |
| **No spans in either orders or billing** | Tracing disabled, missing Micrometer bridge/handler, sampler drops traces, or misconfigured exporter. | Classpath, `ObservationRegistry`, sampling, exporter, and auto-configuration logs. |
| **orders span exists, billing span missing** | Listener did not run, missing instrumentation, span never finished, or sampling/export failure. | Event publication, listener entry logs, observation lifecycle, exporter. |
| **Two different traceIds** | Context lost on thread switch, post-commit, across broker, or during retry/replay. | Actual executor, submission timing, transaction/event metadata. |
| **Same traceId, unexpected parentSpanId** | Intermediate span exists or async model uses span links instead of parent. | Full trace tree, span links, start timestamps, and `SpanKind`. |
| **Logs missing traceId while trace still links** | MDC/log correlation misconfigured or logging outside active scope. | MDC bridge, log pattern, and logging scope. |
| **Metrics exist, spans empty** | `MeterRegistry` works, but tracing handler/exporter does not. | Pipeline Observation → Tracer → SpanProcessor → Exporter. |
| **Trace lost only after restart/retry** | Original in-memory context is gone; event re-executes in a fresh run. | Publication ID, attempt, event timestamps, persisted headers. |

A 10-minute procedure in a test environment:

1. Pick **one** event with a correlation key (an event ID or order ID used only in logs/traces, never in metric tags).
2. Confirm the publisher emitted the event; note timestamp, active thread, and `traceId` if present.
3. Check **how many times** the listener ran, on which thread, at what time, and whether retries occurred.
4. Check span and `traceId` at the **start** and **end** of the listener, then compare with the publisher.
5. Check **sampler/exporter** before concluding a span was never created.
6. If context dropped, locate the exact boundary: executor submit, transaction commit, message hop, replay, or restart.

Record **application version/commit**, active profile, trace sampling rate, and test time window. Never compare exported traces from an older build against a newer source module graph and diagnose architecture drift.

## 5. Verify Baseline Observability Configuration

The application requires Spring Modulith and Micrometer components compatible with its BOM. Common Maven dependencies in a Spring Boot project:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-observability</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>context-propagation</artifactId>
</dependency>
~~~

Tracing also needs a matching SDK and exporter/collector (such as the OpenTelemetry SDK with an OTLP exporter). **spring-modulith-starter-observability** instruments module interactions; the starter alone does not guarantee traces reach a backend if a tracing bridge, exporter, or required settings are missing.

In a test profile, you can enable 100% sampling:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

This reduces the chance of missing spans due to sampling. However, 100% sampling **cannot create spans** if observation/tracing handlers are absent. Do not treat 100% sampling as a default for production: telemetry volume and cost can grow significantly.

**Actuator** helps verify health, metrics, and module metadata depending on configuration. **The module graph endpoint is not a graph of runtime calls**; observing runtime edges requires spans, observations, or event evidence. Not seeing **billing** in a trace dashboard does not prove **billing** failed to receive the event.

### Diagnostic Logging Without Inflating Metric Cardinality

During reproduction, log at publish and consume sites with **eventId, threadName, traceId, spanId, timestamp**. Business identifiers and `traceId` belong strictly in logs/traces with controlled access and retention; **never put orderId, eventId, or traceId into metric tags**. Metric tags should use bounded values like **module=orders**, **operation=place**, **result=success**.

SLF4J MDC can be empty when logging correlation is unconfigured; read the active trace/span directly from Micrometer Tracer when verifying at the root:

~~~java
// Diagnostic check snippet only; Tracer comes from Micrometer Tracing.
Span current = tracer.currentSpan();
if (current != null) {
    log.info("traceId={}, spanId={}, thread={}",
            current.context().traceId(),
            current.context().spanId(),
            Thread.currentThread().getName());
} else {
    log.info("No current span, thread={}", Thread.currentThread().getName());
}
~~~

Corresponding imports: **io.micrometer.tracing.Tracer** and **io.micrometer.tracing.Span**. Logging a **traceId** by copying a string manually still does not prove the active span propagated; verify **tracer.currentSpan()** or exporter output.

## 6. Fixing Context Loss Across `@Async` Thread Switches

With Spring Framework 6.1+, **ContextPropagatingTaskDecorator** captures and restores Micrometer context on tasks submitted to **ThreadPoolTaskExecutor**. Define a dedicated executor for async event paths:

~~~java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncEventConfig {

    @Bean("moduleEventExecutor")
    public ThreadPoolTaskExecutor moduleEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

The sample listener in Section 3 specifies **@Async("moduleEventExecutor")**, so tasks run through this exact executor. When **orders.place** is active at submission time, the decorator captures context and restores it on the listener thread; the **billing.on-order-placed** observation can then link to the appropriate parent span.

**Critical verification point:** adding a new executor bean **does not** automatically route all listeners to it. Check any qualifier on **@Async**, which executor Spring's async infrastructure selects, whether a custom **AsyncConfigurer** exists, and confirm tasks actually dispatch through this **ThreadPoolTaskExecutor**. If multiple executors exist, log the listener thread name to verify.

In Spring Modulith, **@ApplicationModuleListener** may use the default async executor when no executor is explicitly specified. If using that annotation, verify the default executor via **AsyncConfigurer** or actual Spring async settings. You can implement **AsyncConfigurer#getAsyncExecutor()** to return the decorated executor, only after reviewing its impact on other **@Async** tasks in the application.

For example, configuring the shared executor as the async default:

~~~java
// Place the following methods inside the @Configuration @EnableAsync class above;
// add "implements AsyncConfigurer" to the class declaration.

@Override
public java.util.concurrent.Executor getAsyncExecutor() {
    return moduleEventExecutor();
}
~~~

Also import **org.springframework.scheduling.annotation.AsyncConfigurer**. With `@Configuration`'s default **proxyBeanMethods=true**, calling a `@Bean` method inside the same class returns the Spring-managed bean. If switching to **proxyBeanMethods=false**, do not invoke the bean factory method directly from **getAsyncExecutor()**, as that can create an unmanaged second executor; inject the existing bean cleanly instead.

Even with the decorator working, distinguish **parent-child spans** from **span links**. A task executing later does not have to finish before the HTTP request. A span exported after its parent can still share the same `traceId`; read causality from context/links, not by assuming timestamp ordering alone.

### Do Not Treat Copying MDC as Fixing Tracing

Some applications use a custom **TaskDecorator** to copy **MDC.getCopyOfContextMap()** from source thread to target thread. This can make the **traceId** string reappear in logs, yet fail to restore the Micrometer Tracer/OpenTelemetry scope. After fixing, confirm **spans in the exporter** actually share a trace or carry a span link; checking log patterns alone is insufficient.

## 7. Harder Cases: Post-Commit Listeners, Replays, and Restarts

Spring Modulith frequently uses business listeners with **after-transaction-commit** semantics. Example:

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Handle the event after commit via Spring Modulith's mechanism.
}
~~~

This snippet illustrates annotation usage on a listener bean; import **org.springframework.modulith.events.ApplicationModuleListener** and ensure transaction and event publication configs match your version.

With post-commit listeners, the sequence can look like this:

~~~mermaid
sequenceDiagram
    participant H as HTTP request
    participant S as Service/Transaction
    participant A as Async listener
    participant R as Event publication registry
    H->>S: begin transaction
    S->>S: publish OrderPlaced
    S->>S: end initial observation segment
    S->>S: commit transaction
    S->>R: track publication if registry enabled
    S-->>A: dispatch post-commit callback
    Note over S,A: Parent context may no longer be active
    A->>A: process event / retry
~~~

In this situation, **a decorator can only forward context that is actually active when the task is submitted**. If the original observation already closed before the post-commit callback submits the task, a decorator cannot resurrect a parent span that left scope.

Design options:

1. **When causality within the same run is required:** keep an observation spanning the post-commit dispatch moment if lifecycle-appropriate, or propagate context explicitly via whatever mechanism the event system supports. Never stretch transactions or spans indefinitely just for pretty dashboards.
2. **With a message broker, queue, or event replay:** write context into **message headers/event envelope** at publish time; at the consumer, extract context and start the processing span. Use **W3C Trace Context** (e.g., **traceparent**, optionally **tracestate**) if supported by the tracing stack. Verify exact header values on both producer and consumer.
3. **Consumer re-runs an hour later or after a restart:** the publisher's ThreadLocal is gone. Start a new trace and connect back to the prior trace via **span links** or an **event/correlation ID**, per tracing policy. Not every retry must have a direct parent-child link to an old HTTP span.
4. **Use the event publication registry:** monitor publication ID, completion/incompletion status, retry counts, and listener errors to investigate delivery. The registry does not guarantee context propagation across time or processes by itself.

**Never dump full tracing baggage unconditionally** into event payloads: it may contain sensitive data and bloat messages. Select a minimal propagation subset, bound sizes, sanitize untrusted data, and follow headers/standards accepted by participating systems.

A conceptual carrier example when integrating OpenTelemetry directly:

~~~java
// Producer: inject W3C context while the original span is still current.
Map<String, String> headers = new HashMap<>();
openTelemetry.getPropagators()
        .getTextMapPropagator()
        .inject(
                io.opentelemetry.context.Context.current(),
                headers,
                (carrier, key, value) -> carrier.put(key, value)
        );
// Send headers along with the message/event envelope.

// Consumer: extract into scope before creating the processing span.
io.opentelemetry.context.Context extracted =
        openTelemetry.getPropagators().getTextMapPropagator()
                .extract(
                        io.opentelemetry.context.Context.root(),
                        receivedHeaders,
                        (carrier, key) -> carrier.get(key)
                );
try (io.opentelemetry.context.Scope scope = extracted.makeCurrent()) {
    // Start the event-handling span using a compatible SDK/bridge.
}
~~~

This snippet illustrates the inject/extract principle; **it is not a complete drop-in replacement for Spring Modulith's event infrastructure**. It assumes an **OpenTelemetry** instance configured with a W3C propagator, **Map/HashMap** imports, valid message/header types, and observation/span creation aligned with your Micrometer Tracing setup. If your messaging framework provides built-in instrumentation, prefer framework propagation settings and test headers rather than writing a parallel mechanism that produces duplicate spans.

## 8. Automated Testing with an In-Memory Exporter

A tracing test should assert directly on **traceId/parentSpanId/span links** of finished spans rather than merely checking that an **@EventListener** was invoked. With the OpenTelemetry bridge, use **InMemorySpanExporter** from **opentelemetry-sdk-testing**, wired into **SdkTracerProvider** and configured so Micrometer Tracing uses that provider.

Test configuration scoped to the **test** profile:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class TraceTestConfiguration {

    @Bean
    InMemorySpanExporter spanExporter() {
        return InMemorySpanExporter.create();
    }

    @Bean(destroyMethod = "close")
    SdkTracerProvider tracerProvider(InMemorySpanExporter exporter) {
        return SdkTracerProvider.builder()
                .setSampler(Sampler.alwaysOn())
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
    }

    @Bean
    @Primary
    OpenTelemetry testOpenTelemetry(SdkTracerProvider provider) {
        return OpenTelemetrySdk.builder()
                .setTracerProvider(provider)
                .build();
    }
}
~~~

These classes come from **org.springframework.boot.test.context.TestConfiguration**, **org.springframework.context.annotation.Bean/Primary**, **io.opentelemetry.api.OpenTelemetry**, **io.opentelemetry.sdk.OpenTelemetrySdk**, **io.opentelemetry.sdk.trace.SdkTracerProvider**, **io.opentelemetry.sdk.trace.export.SimpleSpanProcessor**, **io.opentelemetry.sdk.trace.samplers.Sampler**, and **io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter**.

In real setups, ensure **ObservationRegistry → Micrometer Tracing bridge → the test's SdkTracerProvider**. Registering an exporter while still using a production tracer/provider can leave tests empty or send data to a real collector. Disable other network exporters in the test profile according to your Boot version; **@Primary** alone does not disable every export pipeline.

A test using **Awaitility** to wait for listener completion within a finite timeout:

~~~java
@SpringBootTest
@ActiveProfiles("test")
@Import(TraceTestConfiguration.class)
class AsyncEventTraceTest {

    @Autowired OrderService orders;
    @Autowired InMemorySpanExporter exporter;

    @Test
    void listenerSpanKeepsTraceContext() {
        exporter.reset();
        orders.place("ORD-TEST-1");

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() -> {
            var finished = exporter.getFinishedSpanItems();
            assertThat(finished).anyMatch(s -> s.getName().equals("orders.place"));
            assertThat(finished).anyMatch(
                    s -> s.getName().equals("billing.on-order-placed"));
        });

        var spans = exporter.getFinishedSpanItems();
        var parent = spans.stream()
                .filter(s -> s.getName().equals("orders.place"))
                .findFirst().orElseThrow();
        var child = spans.stream()
                .filter(s -> s.getName().equals("billing.on-order-placed"))
                .findFirst().orElseThrow();

        assertThat(child.getTraceId()).isEqualTo(parent.getTraceId());
        // In this simple topology, a direct parent is expected:
        assertThat(child.getParentSpanId()).isEqualTo(parent.getSpanId());
    }
}
~~~

Key imports include **@SpringBootTest**, **@ActiveProfiles**, **@Import**, **@Autowired**, **@Test**, **Duration**, AssertJ **assertThat**, and static **org.awaitility.Awaitility.await**. If unavailable, add the **org.awaitility:awaitility** test dependency (Spring Boot starter test commonly includes it depending on version line). This sample assumes **@EventListener + @Async("moduleEventExecutor")**, event submission inside the publisher's observation scope, and an active tracing bridge.

**Do not copy the direct-parent assertion verbatim** when the listener executes via **@TransactionalEventListener AFTER_COMMIT**, a broker, retry after restart, or with intermediate spans; in those architectures, assert the same `traceId` or **span links/correlation ID** as designed. When multiple events run concurrently, attach a controlled correlation key or isolate tests so you never match two identically named spans from different requests.

### Before/After Testing to Prove the Right Fix

A meaningful experiment:

1. Run an executor **without** the context decorator in an isolated test profile. Confirm the listener runs while the two spans receive different traces, as expected when the tracer creates a new root.
2. Attach **ContextPropagatingTaskDecorator** to the exact executor used by the listener.
3. Re-run **the exact same scenario**, same sampling, and same exporter, confirming spans link properly.
4. Test post-commit or replay cases and record distinct expectations (parent, link, or correlation). Do not conflate simple thread-hop test conditions with durable event delivery.

If the issue only manifests in production, add integration tests on equivalent async/messaging infrastructure. In-memory exporter tests do not prove network OTLP collectors work, though they effectively verify in-process instrumentation and context linkage.

## 9. Distinguish Event Delivery Errors from Observability Errors

Missing spans do not prove a listener never ran. In Spring Modulith, an event can traverse transactions, the publication registry, async listeners, retries, and replays. Cross-check with business state:

| Evidence | What It Means | What Cannot Be Concluded |
| --- | --- | --- |
| Order record created | Publisher persisted initial data. | Whether the listener received the event. |
| Publication recorded | Publication mechanism tracks the event (if enabled). | Whether the handler finished successfully. |
| Publication still outstanding | Likely unfinished or failed awaiting retry, depending on mechanism. | That broken trace linking is the sole cause. |
| Listener logs "done" | Listener code reached a logged statement. | Whether downstream transaction committed or span exported. |
| Exporter contains span | Instrumentation measured an operation. | That business outcome is right or event ran only once. |
| Event counter increments | Metric recorded with matching tags. | Unique event count; retries/fan-out can push executions above publications. |

In **at-least-once delivery** systems, listeners need **idempotency** keyed by `eventId`/business key. Never use "trace linking" to mask duplicate processing, rollbacks, or pending publications.

## 10. When Traces and the Module Graph Do Not Appear to Match

**Spring Modulith** can generate documentation of package/module boundaries and dependencies from source code; runtime observability shows executed interaction paths. When **billing** listens to **OrderPlaced** published by **orders**, the type-dependency graph may show **billing → orders**, whereas runtime event flow is **orders → billing**. These are two different kinds of relationships, not automatically a bug.

Example:

~~~text
Source dependency: billing --(import OrderPlaced)--> orders
Runtime event flow: orders --(publish OrderPlaced)--> billing
Runtime trace:      orders.place --> billing.on-order-placed  [if context is present]
~~~

If the runtime trace appears as two independent trees, you can only conclude that **in the observed dataset, trace linkage is not present or not collected**. Check sampling, event execution, span links, and data sources before calling it architecture drift.

Run module boundary verification to separate source structure faults from observability faults:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {
    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**ApplicationModules.verify()** detects dependency violations supported by Spring Modulith, but does not verify traces/spans of an executed event. Conversely, exporter tests only check executed and instrumented paths; they do not replace the module graph or source rules.

## 11. Operational Remediation Checklist

| Step | Action | Verification Criterion |
| --- | --- | --- |
| 1. Pick an event | Identify `eventId`, commit/build, time window, profile, and listener. | Can trace one exact execution, including retries. |
| 2. Verify delivery | Check publisher, listener, event publication status, and business outcome. | Clear whether and where the event ran. |
| 3. Verify spans | Check sampling, instrumentation, Micrometer bridge, exporter, retention. | Know whether spans were not created or not exported. |
| 4. Locate boundary | Inspect thread/executor, transaction commit, broker, or replay. | Pinpoint when current context disappeared. |
| 5. Fix propagation | Decorate the right executor or pass carrier across messages; preserve span links as needed. | Listener sees expected context in reproduction case. |
| 6. Test | Capture events, await completion, assert `traceId`/parent/links and business outcome. | Test reproduces the old failure and passes after fix. |
| 7. Cross-check architecture | Use module graph and module boundary tests. | Observed flow complies with module contracts. |
| 8. Post-deploy watch | Monitor listener errors, retries/pending, span export, and trace correlation. | Evidence from the same deployed build without exposing sensitive data. |

**Mistakes to avoid when fixing:**

- Trying to enable tracing merely by prefixing **traceId** in logs without propagating span context.
- Adding a **ContextPropagatingTaskDecorator** while the listener actually runs on a different executor.
- Assuming a **post-commit** callback still holds the span that was active when the service published the event.
- Demanding direct parent-child linkage for every event crossing a message broker or replayed after restart; span links/correlation may fit better.
- Leaving production sampling at 100% indefinitely to "fix" missing traces.
- Putting `eventId`/`orderId`/`traceId` into metric tags, inflating cardinality and cost.
- Disabling the event publication registry or retries upon seeing split traces, degrading business reliability.

## 12. Hands-on Exercises

Proceed step by step, saving test outputs or redacted logs/traces:

1. Create an **orders** module publishing **OrderPlaced** and a **billing** module with **@EventListener + @Async**. Add **orders.place** and **billing.on-order-placed** observations. Using the in-memory exporter, record `traceId`/`spanId` of both spans.
2. Use an executor without propagation configured and capture evidence of two split traces (if the tracing SDK creates separate spans). Confirm business logic still completes.
3. Attach **ContextPropagatingTaskDecorator** to the active executor; compare the trace tree and test assertions before/after.
4. Switch to a Spring Modulith post-commit listener. Identify when the transaction callback is dispatched; observe whether the decorator still has context to capture.
5. Simulate listener reprocessing after the producer completes or after a restart. Propose linking via message headers, span links, or correlation IDs without relying on stale ThreadLocals.
6. Force the listener to fail once and retry; inspect publication status, execution attempts, and idempotency handling. Evaluate traces across attempts.
7. Generate the module graph and run **ApplicationModules.verify()**. Explain the difference between **billing → orders** (type dependency) and **orders → billing** (event flow).

### Self-Check Questions

1. Why can a listener succeed yet produce a span in a separate trace?
2. How do **MDC**, **ObservationRegistry**, **Tracer**, and **SpanExporter** differ in responsibility?
3. Which executor must the context decorator be attached to, and why does **submission time** matter?
4. Why can a post-commit listener lose context even with the right decorator?
5. When should **span links** or correlation IDs be considered for retries/replays after restarts?
6. How do you distinguish **span not exported**, **span not created**, and **event not delivered**?
7. Does a valid module graph prove runtime traces link properly?

**Deliverables:** a diagram of publisher/listener and async boundaries, before/after delivery and trace evidence tables, the actual executor configuration used, tests asserting `traceId`/parent or links per semantics, plus notes on after-commit/retry/replay behavior. With these in place, **Spring Modulith Documentation & Observability** aligns modular architecture with observed runtime behavior, while **context propagation** properly links async interactions in traces without conflating telemetry with event-delivery reliability.
