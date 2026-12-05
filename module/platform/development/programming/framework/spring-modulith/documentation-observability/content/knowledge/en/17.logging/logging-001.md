# Correlating Logs with Module Spans

## Learning Objectives

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, Spring Modulith helps generate application module boundary documentation and observe interactions across parts of a Spring Boot application. This lesson guides you through correlating **log lines** with **module spans** so operators can navigate from an error message to the trace containing the relevant activity, and then back to detailed logs.

After this lesson, you will be able to:

1. Distinguish between logs, traces, spans, trace IDs, span IDs, and correlation IDs.
2. Explain how Spring Boot places `traceId` and `spanId` into **MDC** when Micrometer Tracing is active.
3. Configure log patterns or structured logging to display correlation fields.
4. Distinguish **module attributes on spans** from **MDC fields in logs**.
5. Deliberately enrich logs with module identifiers and restore MDC after processing.
6. Trace an error from a log to a module span and from a trace to related logs.
7. Maintain correlation across `@Async`, executors, Reactor, and HTTP calls.
8. Control sensitive data, cardinality, and retention in logs/traces.
9. Test log-span correlation and investigate cases where correlation is lost.

**Context:** The module graph and Actuator reveal application module structure; event metrics show publication trends; Micrometer Tracing records instrumented operations; Spring Modulith adds module entry spans for interactions through module APIs. Logging captures detailed messages. **Correlation IDs link these two data sources together.**

> **Version Scope:** Primary examples reference Spring Boot 4.2 and Spring Modulith 2.2. Spring Boot 3.x also supports MDC-based correlation IDs and the `logging.pattern.correlation` property; custom MDC properties may vary by release. Check the reference guide for your project's exact version before applying.

## 1. Why Correlate Logs with Module Spans?

Suppose an order placement request flows through three application modules:

- `orders` receives the request and orchestrates the order;
- `inventory` reserves stock via the module API;
- `payments` receives an event to prepare payment.

A trace may contain an HTTP server span, a module entry span, database/client spans, and an event listener span. The trace shows **which segment** was slow or failed; logs provide the **specific messages** that code recorded at that moment.

Example log lines:

~~~text
INFO  OrderService     - Order submitted
INFO  InventoryFacade  - Reservation started
WARN  InventoryFacade  - Reservation timed out
ERROR OrderService     - Checkout failed
~~~

Without correlation IDs, operators must guess whether these lines belong to the same request. When logs include a trace ID and span ID, you can:

1. Look up the trace by `traceId`.
2. Open the span with the matching `spanId`.
3. Confirm the span belongs to module `inventory` via `module.identifier` and `module.name`.
4. Inspect parent spans, child spans, duration, and errors.
5. Search for other logs sharing the same trace ID to understand the entire workflow progression.

**Logs explain events at the application level; spans show relationships and timing between operations.**

## 2. Trace ID, Span ID, and Correlation ID

| Concept | Meaning | Used To |
| --- | --- | --- |
| **Trace ID** | Identifier of the entire trace. | Find spans and logs belonging to the same trace. |
| **Span ID** | Identifier of a specific span. | Locate the exact operation being logged. |
| **Parent span ID** | Parent–child relationship between spans. | See which operation created the span. |
| **Correlation ID** | String or field used to link logs with traces. | Search for related logs and traces. |
| **orderId** | Domain identifier for an order. | Link business data across multiple traces. |
| **eventId** | Business event identifier. | Reconcile or deduplicate events. |

An order can exist for many days and pass through many requests; therefore, the same `orderId` may be associated with many trace IDs. Do not use a trace ID as an idempotency key or an order primary key.

## 3. What Is MDC?

**MDC (Mapped Diagnostic Context)** is a mechanism for storing key-value pairs attached to the current logging context. With SLF4J, applications can read/write MDC using `org.slf4j.MDC`; Logback and other logging frameworks can include those values in patterns or structured output.

Example MDC:

~~~text
traceId           = 4bf92f3577b34da6a3ce929d0e0e4736
spanId            = 00f067aa0ba902b7
module.identifier = inventory
requestId         = req-7f82
~~~

Traditional MDC relies on a thread-local context. Logs written on a thread with an active tracing scope usually see the corresponding trace/span; when execution switches to another thread, MDC is not automatically copied in every case. Thread pools also reuse threads, so MDC values must be properly restored or cleared.

## 4. Spring Boot Automatically Adds Correlation IDs

When Micrometer Tracing is configured, Spring Boot places `traceId` and `spanId` into MDC within the current span's scope. Default logging uses these two values to construct the correlation ID.

Illustrative format:

~~~text
[803B448A0489F84084905D3093480352-3425F23BB2432450]
~~~

The part before the hyphen is the trace ID; the part after is the span ID. If tracing is properly configured, **you do not need to generate trace IDs manually or overwrite these two MDC keys**.

For correlation to work, you need:

1. A suitable Micrometer Tracing implementation, such as Brave or OpenTelemetry.
2. The running operation to be instrumented and have a current span.
3. The span to be placed in scope while the code logs.
4. A logging pattern or encoder that outputs correlation IDs/MDC.
5. Context propagation if work crosses threads or reactive boundaries.

Spring Modulith Insight provides module observability; to send spans to Zipkin, Tempo, or another backend, you still need an appropriate tracer/exporter per Spring Boot.

### 4.1. Note for Brave

Current Spring Boot documentation notes that with Brave, writing trace/span IDs to MDC is tied to baggage configuration. If `management.tracing.baggage.enabled` is disabled, Brave may stop writing these IDs to MDC and correlation IDs may stop appearing as expected. When correlation disappears after a baggage configuration change, check the behavior for your exact version and tracer bridge before adding manual MDC code.

## 5. Configuring the Log Pattern

Spring Boot provides the `logging.pattern.correlation` property to customize the correlation ID format.

~~~yaml
spring:
  application:
    name: shop-service

logging:
  pattern:
    correlation: "[shop-service,%X{traceId:-},%X{spanId:-}] "
  include-application-name: false
~~~

Illustrative output:

~~~text
2026-11-27T09:12:01.101Z INFO [shop-service,4bf92f3577b34da6a3ce929d0e0e4736,00f067aa0ba902b7] c.e.shop.orders.OrderService : Order submitted
~~~

The trailing space in the correlation pattern separates the correlation ID from the logger name. Because the application name is already in the pattern, `logging.include-application-name: false` avoids duplicating the application name.

If no custom format is needed, you can keep Spring Boot's default configuration.

### 5.1. Customizing MDC Key Names

Recent Spring Boot versions may allow renaming the keys:

~~~yaml
management:
  tracing:
    mdc:
      trace-id-key: trace_id
      span-id-key: span_id

logging:
  pattern:
    correlation: "[%X{trace_id:-},%X{span_id:-}] "
~~~

When renaming keys, the correlation pattern must reference the exact new key names. Verify property availability for your version; unless there is a specific requirement, keeping the default `traceId` and `spanId` names is simpler.

## 6. Spring Modulith Metadata Lives on the Span

Spring Modulith can instrument Spring components belonging to an **application module's API** to create Micrometer spans. A Module Entry Span carries documented tags:

| Attribute | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the application module. |
| `module.name` | Display name of the module. |
| `module.invocation-type` | Entry point type, e.g., `bean` or `event listener`. |
| `module.method` | Method executed at module entry. |

Illustrative span example:

~~~text
Span name: inventory module entry
traceId: 4bf92f3577b34da6a3ce929d0e0e4736
spanId: 00f067aa0ba902b7
attributes:
  module.identifier = inventory
  module.name = Inventory
  module.invocation-type = bean
  module.method = InventoryFacade.reserve
~~~

### 6.1. Module Attributes Are Not Automatically MDC Fields

Keep the distinction clear:

- `module.identifier` is an attribute/tag on the module observation/span produced by Spring Modulith.
- `traceId` and `spanId` are correlation values placed into MDC by Spring Boot/Micrometer Tracing.
- These two groups of metadata serve different purposes.

Therefore, do not assume every log line contains `module.identifier` simply because the trace includes a module span. If you need to search logs directly by module in your log backend, the application must add the module identifier to structured logs/MDC by convention. Otherwise, looking up the trace by ID and checking the module attributes on the span is usually sufficient.

### 6.2. Which Span Do Logs Inside a Module Method Attach To?

When a call enters a module API and Spring Modulith creates a module entry span, code running within that span's scope can log with the corresponding current span. If child instrumentation is active, such as an HTTP client or database call, logs inside that child call may carry the child span's ID while it is current. After the child span completes, the current span can return to the module span.

Verify against actual traces; do not assume every internal method gets a module span. Spring Modulith focuses on instrumenting module API entry points recognized by the framework.

## 7. Example Logging in a Module API

Suppose the `inventory` module exposes an API bean:

~~~java
package com.example.shop.inventory;

import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class InventoryFacade {

    private static final Logger log =
        LoggerFactory.getLogger(InventoryFacade.class);

    public void reserve(UUID orderId) {
        log.info("Starting inventory reservation");

        boolean reserved = reserveStock(orderId);

        if (reserved) {
            log.info("Inventory reservation completed");
        } else {
            log.warn("Inventory reservation rejected");
        }
    }

    private boolean reserveStock(UUID orderId) {
        // Replace with actual domain and persistence logic.
        return true;
    }
}
~~~

When another module calls `InventoryFacade.reserve` through a Spring-managed bean and Spring Modulith instrumentation is active, a module entry span can wrap the call. Logs inside the method are recorded while the tracing scope is active; if MDC is configured properly, the log lines include correlation IDs.

### 7.1. The Caller Side

~~~java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryFacade;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    private final InventoryFacade inventory;

    public OrderService(InventoryFacade inventory) {
        this.inventory = inventory;
    }

    public void place(UUID orderId) {
        log.info("Order placement started");
        inventory.reserve(orderId);
        log.info("Order placement continued after inventory");
    }
}
~~~

Logs in `OrderService` can attach to the orders flow's span; logs inside `InventoryFacade` can attach to the inventory module entry span. Both sets of logs share the trace ID if they execute within the same trace and context is managed properly.

### 7.2. Reading Logs and Traces

Suppose a log has a correlation ID:

~~~text
[shop-service,4bf92f3577b34da6a3ce929d0e0e4736,00f067aa0ba902b7]
WARN InventoryFacade - Inventory reservation rejected
~~~

From the log, extract the trace ID, look up the trace in Zipkin/Tempo/Jaeger, and then locate the span ID. Verify that the span has `module.identifier=inventory`, inspect the parent span to see where orders invoked inventory, and examine related child spans/errors.

If a log contains a trace ID but the backend cannot find the trace, check sampling, exporter, retention, and the query time range.

## 8. Actively Adding a Module Identifier to Logs

If the log backend is queried independently of the tracing backend and operations teams need to filter directly by module, you can add a module identifier to log records.

### 8.1. SLF4J Fluent Key-Value Logging

With SLF4J 2.x:

~~~java
log.atInfo()
    .addKeyValue("module.identifier", "inventory")
    .addKeyValue("reservation.result", "RESERVED")
    .log("Inventory reservation completed");
~~~

This approach attaches metadata to a single log event. For the fields to appear in output, the logging backend/encoder must support key-value logging. Spring Boot structured logging can include these key-values in JSON.

### 8.2. MDC for Synchronous Processing Scopes

If multiple logs within a block of code need the same module identifier, set an MDC key for a narrow scope and restore the previous value:

~~~java
import org.slf4j.MDC;

private void logReservation(UUID orderId) {
    String key = "module.identifier";
    String previous = MDC.get(key);

    MDC.put(key, "inventory");
    try {
        log.info("Reservation started");
        reserveStock(orderId);
        log.info("Reservation finished");
    } finally {
        if (previous == null) {
            MDC.remove(key);
        } else {
            MDC.put(key, previous);
        }
    }
}
~~~

You must restore MDC in `finally`. Thread pools reuse threads; if MDC is set without clearing/restoring it, subsequent requests may mistakenly inherit the previous task's module identifier. This example only applies to synchronous scopes; async requires context propagation or setting the MDC scope on the executing thread.

### 8.3. Including the Module Field in a Plain-Text Pattern

~~~yaml
logging:
  pattern:
    level: "%5p [module=%X{module.identifier:-}]"
~~~

The `module.identifier` value only appears if code has placed that key into MDC. The pattern does not infer the current module automatically from the Spring Modulith span. Keep both the correlation pattern and the module field if both are needed.

### 8.4. Structured Logging

Spring Boot supports structured logging formats such as ECS, GELF, and Logstash. Example enabling JSON console format:

~~~yaml
logging:
  structured:
    format:
      console: ecs
~~~

Structured logging makes it easy to query individual fields instead of parsing strings. An illustrative record:

~~~json
{
  "@timestamp": "2026-11-27T09:12:03.125Z",
  "log.level": "WARN",
  "message": "Inventory reservation rejected",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "module.identifier": "inventory",
  "reservation.result": "REJECTED"
}
~~~

Actual field names depend on the encoder, MDC keys, and how structured logging normalizes data. Inspect a real record before writing production queries.

## 9. Finding Logs from a Trace and Traces from Logs

### 9.1. From Log to Trace

1. Find a log with WARN/ERROR level or an unusual message.
2. Extract `traceId` and `spanId` from the correlation fields.
3. Open the tracing backend and search for the trace by trace ID.
4. Locate the span by span ID.
5. Inspect module attributes and parent-child relationships.
6. Open neighboring spans to find preceding/subsequent steps.
7. Return to the log store and filter all logs with the same trace ID.

Conceptual query example:

~~~text
traceId = "4bf92f3577b34da6a3ce929d0e0e4736"
AND level IN ("WARN", "ERROR")
~~~

This is a pseudo-query; actual syntax depends on Elasticsearch, Loki, Splunk, Datadog, or the system in use.

### 9.2. From Trace to Log

1. Open a trace with high duration or a span status of ERROR.
2. Select the module entry span to investigate.
3. Copy the trace ID and span ID.
4. Search logs by trace ID to retrieve messages across the entire workflow.
5. If logs include span ID, filter further by span ID.
6. If logs do not have a module identifier, use span attributes to identify the module.

Trace ID is a broad search key for an entire trace; span ID narrows down to a specific operation. If logs only record trace ID, you can still retrieve all logs for the trace, though it is harder to tell which logs belong to which module span.

## 10. Context Propagation Across @Async and Executors

When code switches to another thread, the tracing context and logging MDC may not follow automatically. This commonly occurs with `@Async`, executors, schedulers, or asynchronous callbacks.

### 10.1. Auto-Configured AsyncTaskExecutor

With `@Async` and an `AsyncTaskExecutor` auto-configured by Spring Boot, you can opt in to context propagation:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

This property allows the current context to be restored during task execution as supported by Boot. Check the exact Boot version and the actual executor in use.

### 10.2. Custom Executor

If you create a custom executor, attach `ContextPropagatingTaskDecorator` to the executor:

~~~java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncConfiguration {

    @Bean
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("shop-async-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

The decorator helps restore registered contexts for tasks executing on another thread. Custom MDC fields added by the application must be verified separately to ensure they have appropriate accessors/propagation mechanisms.

### 10.3. Async Listener

~~~java
@Component
class PaymentPreparationListener {

    private static final Logger log =
        LoggerFactory.getLogger(PaymentPreparationListener.class);

    @Async
    @EventListener
    public void on(OrderPlaced event) {
        log.info("Preparing payment for order");
        // Handle according to the payment policy.
    }
}
~~~

If async context is propagated, logs in the listener can carry a correlation ID linked to the trace that published the event according to the propagation model in use. Otherwise, trace/span fields may be empty or the listener may start a separate trace.

`@EventListener` defaults to synchronous execution; `@Async` or an executor is what introduces an execution boundary change.

## 11. Context Propagation in Reactor and HTTP

### 11.1. Reactor

In a reactive pipeline, ThreadLocal is not automatically restored across all operators. Spring Boot allows configuring:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

When the appropriate mode is enabled, context can be restored across reactive operators via the Context Propagation mechanism. Check the actual operators, schedulers, and libraries in use; do not assume the entire pipeline executes on the same thread.

### 11.2. HTTP Between Services

For logs in a downstream service to share the corresponding trace ID, the client needs to inject the trace context and the server needs to extract it. With Spring Boot, use the auto-configured builder:

~~~java
@Component
class InventoryHttpClient {

    private final RestClient client;

    InventoryHttpClient(RestClient.Builder builder) {
        this.client = builder
            .baseUrl("http://inventory-service")
            .build();
    }

    String reserve(String orderReference) {
        return client.post()
            .uri("/reservations")
            .body(orderReference)
            .retrieve()
            .body(String.class);
    }
}
~~~

If you instantiate a client manually without using the Boot-configured builder, automatic trace propagation may not work. When context is propagated properly, logs in the downstream service can share the same trace ID while having different span IDs per span.

### 11.3. Message Brokers and Event Processing

With broker-based messaging, corresponding instrumentation/propagation is needed so the trace context is written into message headers and extracted by the consumer. Do not merely put `traceId` into the event payload and treat that as standard propagation.

If a message is processed after a delay or retried, the trace relationship may use a parent span or span link depending on instrumentation. Business event IDs and order IDs still serve their own role for reconciliation.

## 12. Structured Logging and Useful Module Fields

| Field | Purpose | Source |
| --- | --- | --- |
| `timestamp` | Time the log was recorded. | Logging framework. |
| `service.name` | Application/service producing the log. | `spring.application.name` or encoder config. |
| `traceId` | Link to the entire trace. | Micrometer Tracing MDC. |
| `spanId` | Link to the current span. | Micrometer Tracing MDC. |
| `module.identifier` | Filter logs by module. | Deliberately added by app, or inferred from span. |
| `module.method` | Identify the method within the module. | Added by app if needed; span already carries module attribute. |
| `event.type` | Related business event type. | Application. |
| `event.id` | Look up a specific event. | Domain/event infrastructure. |
| `order.id` | Link logs to an order. | Application, per data policy. |
| `error.type` | Categorize the error. | Exception mapping/logging. |

Not every field is needed on every log line. Choose a small, consistent, meaningful set of fields that are permitted for storage.

### 12.1. Correlation IDs Are Not Metric Tags

Trace IDs, span IDs, order IDs, and event IDs typically have high cardinality. They may be appropriate as log fields or span attributes per policy, but **should not be used as metric tags**.

Metrics need to group by bounded values such as module identifier, invocation type, outcome, or normalized channel. Logs can store IDs to look up specific records, subject to retention, access control, and personal data considerations.

### 12.2. Do Not Log Entire Event Payloads

Avoid:

~~~java
log.info("Received event: {}", event);
~~~

If the event contains an email, address, payment token, or large payload, logging may inadvertently store sensitive data. Instead, log a concise message and approved fields:

~~~java
log.atInfo()
    .addKeyValue("event.type", "OrderPlaced")
    .addKeyValue("event.id", event.eventId())
    .log("Order event received");
~~~

Even event IDs must be governed by data policies; never log credentials, tokens, or sensitive payment information.

## 13. Troubleshooting: Logs Not Correlated with Module Spans

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Logs missing trace ID/span ID | Missing Micrometer Tracing, no current span, logging pattern does not print MDC. | Check tracing dependencies, active span, and correlation pattern. |
| Trace ID present but span ID empty | Wrong custom MDC key, scope not current, or bridge/config issue. | Check key names, tracing scope, and MDC output. |
| Correlation ID present but trace missing in backend | Trace dropped by sampling, exporter error, backend retention, or wrong query. | Check sampling, exporter logs, collector, and time range. |
| HTTP logs have IDs but async listener does not | Context not propagated across executor. | Check `spring.task.execution.propagate-context` or task decorator. |
| Reactive logs lose correlation | ThreadLocal not restored in Reactor pipeline. | Check `spring.reactor.context-propagation`. |
| Logs show stale module identifier | MDC not restored/cleared after task, or code set wrong module value. | Check `finally`, thread reuse, and MDC lifecycle. |
| Trace has module attributes but logs lack module field | Module metadata only lives on the span, not added to MDC/log record. | Look up trace by ID or deliberately add a structured module key. |
| Log inside child operation has different span ID from module span | A child span is current at the time of logging. | Open the trace and inspect the span tree; this may be expected behavior. |
| Single request has multiple trace IDs | Context propagation broke or a new independent workflow started. | Check HTTP/message headers, executors, and sampling decisions. |

### 13.1. Investigation Sequence

~~~mermaid
flowchart TD
    A["Log cannot find module span"] --> B{"Does log have traceId?"}
    B -->|"No"| C["Check Micrometer Tracing,\ncurrent span, and MDC pattern"]
    B -->|"Yes"| D{"Does backend have this traceId?"}
    D -->|"No"| E["Check sampling, exporter,\nretention, and query"]
    D -->|"Yes"| F{"Does trace have module entry span?"}
    F -->|"No"| G["Check Modulith instrumentation,\nmodule API, and execution path"]
    F -->|"Yes"| H{"Does spanId in log match span?"}
    H -->|"Yes"| I["Read module attributes and nearby logs"]
    H -->|"No"| J["Check current child span,\nasync context, and log timing"]
~~~

A log may lack a trace ID because code runs outside a request span, a scheduler/background job creates no observation, or context is lost across threads. A log with a trace ID may also fail to find a trace in the backend because the trace was sampled out or export failed. Verify MDC, active spans, instrumentation, propagation, and exporters before drawing conclusions about the business execution path.

## 14. Testing Log-Span Correlation

Testing must verify both sides: logs contain correlation fields and traces contain the expected module spans.

### 14.1. Testing in a Local Environment

1. Enable Micrometer Tracing with a local exporter/backend.
2. Enable Spring Modulith Insight/observability to instrument module APIs.
3. Set sampling to 100% for the test scenario.
4. Invoke an HTTP route that passes through a module API.
5. Collect logs from console/file.
6. Verify log lines inside the module method contain a trace ID and span ID.
7. Look up the trace using the trace ID.
8. Verify the corresponding span ID carries the correct module attributes.
9. Exercise an async branch and verify context propagation.
10. Exercise a failure case to verify WARN/ERROR logs still correlate to the trace when the trace is retained and exported successfully.

### 14.2. Checking MDC in Tests

You can read MDC from code executing within scope:

~~~java
String traceId = MDC.get("traceId");
String spanId = MDC.get("spanId");
~~~

Do not call these two lines outside a tracing scope and conclude the entire application lacks tracing. In tests, trigger a real request/observation or create a span and put it in scope before asserting.

### 14.3. Distinguishing Test Types

- Logging pattern tests verify the formatter outputs the expected fields.
- MDC tests verify the current context holds values.
- Instrumentation tests verify Spring Modulith creates module spans.
- Exporter tests verify spans are sent to the backend.
- Propagation tests verify context crosses thread or service boundaries.

A test showing a log line with a trace ID does not prove Zipkin/Tempo received the trace; a trace with a span does not prove every log appender wrote correlation IDs.

## 15. Security and Log Data Quality

Logs and traces are typically aggregated in centralized systems with long retention and broad query access. Therefore, log-span correlation must be paired with data governance policies.

Do not log unless there is a justified need and proper authorization:

- access tokens, refresh tokens, cookies, or API keys;
- passwords, secrets, or credentials;
- card numbers and sensitive payment data;
- unnecessary emails, phone numbers, addresses, or personal data;
- full request/response bodies;
- user-identifying data in metric tags.

Business IDs can be helpful for log investigation, yet still require data classification, access control, and retention management. Maintain standard UTC timestamps, synchronized clocks, clear service names, consistent field names, and appropriate log levels.

## 16. Implementation Checklist

- [ ] A Micrometer Tracing implementation compatible with Spring Boot is configured.
- [ ] An exporter/backend is configured if traces need to be viewed in Zipkin, Tempo, or another tool.
- [ ] Spring Modulith observability is enabled to create module entry spans.
- [ ] Verified that spans carry `module.identifier`, `module.name`, `module.invocation-type`, and `module.method`.
- [ ] Log pattern displays correlation IDs or corresponding structured fields.
- [ ] Trace ID/span ID in logs come from tracing-managed MDC.
- [ ] Distinguished module span attributes from MDC fields.
- [ ] If a module field is needed in logs, added intentionally via structured key-values or scoped MDC.
- [ ] MDC is restored/cleared after synchronous processing scopes.
- [ ] Async executors have context propagation configured.
- [ ] Reactive pipelines have appropriate context propagation configured.
- [ ] HTTP clients use the Spring Boot auto-configured builder.
- [ ] Tested both log-to-trace and trace-to-log on a real request.
- [ ] Understood that sampling can cause a trace to be absent from the backend even when logs contain an ID.
- [ ] No secrets/PII/large payloads are placed into logs or spans.
- [ ] Trace/span IDs or business IDs are not used as metric tags.
- [ ] Log retention, access permissions, and timezones are managed.

## 17. Self-Check Exercises

1. **Concepts:** How do trace ID and span ID differ? Why do logs need both to locate the exact module span?
2. **MDC:** How does Spring Boot use MDC to generate correlation IDs when Micrometer Tracing is active?
3. **Configuration:** Write a `logging.pattern.correlation` setting to display the application name, traceId, and spanId.
4. **Module Metadata:** Why does having `module.identifier` on a span not mean the field automatically appears in every log line?
5. **Code:** Add `module.identifier=inventory` to a log event using SLF4J fluent key-value logging.
6. **MDC Lifecycle:** Why must you restore the old value in `finally` when manually setting MDC on a thread pool?
7. **Async:** A log in an `@Async` listener lacks a trace ID. Which property and executor decorator should you check?
8. **Reactor:** Why might ThreadLocal MDC fail to appear inside reactive operators? Which Spring Boot configuration supports propagation?
9. **Troubleshooting:** A log has a trace ID, but the trace is missing in the backend. List possible causes other than MDC errors.
10. **Sampling:** Why does failing to find a trace not prove the request never ran?
11. **Structured Logging:** What benefits come from outputting traceId, spanId, and module identifier as JSON fields?
12. **Security:** Why should you avoid logging entire event payloads or tokens just to make investigation easier?
13. **Architecture:** A trace has an inventory module entry span, but logs have no module field. Is an instrumentation fix required? Consider trace querying first.
14. **Testing:** Design tests that separately verify MDC, module instrumentation, exporter, and async propagation.

## 18. Summary

**Correlating logs with module spans primarily relies on trace IDs and span IDs managed in MDC by Micrometer Tracing.** Spring Boot automatically adds correlation IDs to logs when tracing is configured; each log line written within a span scope can link to the corresponding trace and span.

Spring Modulith enriches module entry spans with metadata such as `module.identifier`, `module.name`, `module.invocation-type`, and `module.method`. These attributes live on the span; if you need to query by module directly in the log store, the application must intentionally add a module field to structured logs or lifecycle-managed MDC.

Context propagation preserves correlation when processing crosses executors, Reactor, or service boundaries. Sampling, exporters, and retention determine whether traces appear in the backend. Thus, a log having an ID does not always mean the backend has the trace, and a trace having a span does not prove the business transaction completed properly.

By combining logs, module spans, event metrics, the module graph, and business data, development teams can investigate errors across module boundaries while clearly distinguishing **observability evidence** from **authoritative business state**.

### Official References

1. [Spring Boot 4.2 — Tracing: Logging Correlation IDs, MDC, and propagation](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
2. [Spring Boot 4.2 — Observability: Context Propagation across @Async and Reactor](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
3. [Spring Boot 4.2 — Logging: Log patterns, MDC, and Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html).
4. [Spring Modulith 2.2 — Production-ready Features: Module Entry Spans and Insight](https://docs.spring.io/spring-modulith/reference/production-ready.html).
5. [Micrometer Tracing — Reference Documentation](https://docs.micrometer.io/tracing/reference/).
6. [Micrometer Tracing — Span and Baggage Scopes, Context Propagation](https://docs.micrometer.io/tracing/reference/context-contracts.html).
7. [Spring Framework — ContextPropagatingTaskDecorator Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html).
