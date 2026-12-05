# TraceId and spanId in MDC

## 1. Why Are traceId and spanId Needed in Logs?

In a Spring Boot application using **Spring Modulith**, a request may pass through multiple application modules such as **orders**, **payments**, **inventory**, and **notifications**. When an error occurs, logs are often written from multiple classes, multiple modules, and sometimes multiple services. Searching solely by timestamp or message text makes it difficult for operations teams to determine which log lines belong to the same request.

**Distributed tracing** links the execution journey using two identifiers:

- **traceId** identifies a trace, i.e., a correlated execution journey spanning one or more services.
- **spanId** identifies a span, i.e., a specific unit of work within a trace.

Spring Boot with **Micrometer Tracing** can place these two values into the logging framework's **MDC (Mapped Diagnostic Context)**. As a result, log lines written within the current span's scope can automatically carry a correlation ID, making it possible to navigate from logs to the trace backend and back.

This lesson belongs to the **Logging** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. Its content connects logging with the module graph, Actuator, event metrics, module spans, and context propagation to support verifying modular architecture at runtime.

After this lesson, you will be able to:

- Distinguish between traceId, spanId, MDC, and correlation ID.
- Understand why Spring Boot automatically adds correlation IDs to logs when Micrometer Tracing is enabled.
- Customize the log format using logging.pattern.correlation.
- Rename MDC keys in supported Spring Boot versions without breaking the correlation format.
- Read logs to locate the corresponding trace, span, and module entry.
- Diagnose logs missing IDs when tracing is unconfigured, the logging pattern is overridden, or context propagation is lost.

## 2. How Do traceId and spanId Differ?

A trace is the journey of a tracked operation. A trace can contain multiple spans: an HTTP server span, a module invocation, a database query, an HTTP client span, or an event listener span.

| Attribute | traceId | spanId |
| --- | --- | --- |
| Scope | Entire trace | One specific span |
| Purpose | Group spans/logs belonging to the same journey | Identify the processing unit currently logging |
| Value | Typically 32 hex characters in W3C Trace Context | Typically 16 hex characters in W3C Trace Context |
| Relationship across modules | Remains constant across spans in the same trace | Usually changes per current span |
| Usage during investigation | Find the entire execution journey | Narrow down the failing/slow operation |

Example of an order creation request:

~~~text
traceId = 803b448a0489f84084905d3093480352

HTTP server span:
  spanId = 3425f23bb2432450

orders module entry span:
  spanId = a4c219e3a5b1f010

inventory module entry span:
  spanId = 72b1d5a3f8e9c012
~~~

These three spans can belong to the same trace and thus share the **same traceId**, while each span has its **own spanId**. If a log is written while the inventory span is active, MDC typically carries the shared trace ID and the span ID of that current span.

### 2.1. What Is a Correlation ID?

A **Correlation ID** in logs is a combined string of identifiers used to link a log line to a trace/span. By default, Spring Boot builds the correlation ID from the two MDC values traceId and spanId. Example:

~~~text
[803B448A0489F84084905D3093480352-3425F23BB2432450]
~~~

This string has the form [traceId-spanId]. A correlation ID is not a new kind of business ID. It is a way of presenting the two tracing values for faster log lookup. When multiple log lines share the same traceId but have different spanIds, they may have been recorded in different spans/modules within the same journey.

### 2.2. Trace, Span, and Module Are Not the Same Concept

| Concept | Question It Answers |
| --- | --- |
| Trace | How is the overall processing journey connected? |
| Span | How long did a specific step take, and what failed? |
| Application module | Which module boundary does the processing step belong to? |
| MDC | What contextual values can the current log line carry? |

Spring Modulith can create module entry spans at entry points into Spring components belonging to an application module's API. These spans can carry the tags module.identifier, module.name, module.invocation-type, and module.method. MDC provides traceId/spanId to link the log line to the span; module tags in the trace help identify module boundaries.

## 3. What Is MDC and How Does Tracing Populate IDs Into It?

**MDC (Mapped Diagnostic Context)** is a key-value map attached to the current logging context. With SLF4J/Logback, applications or libraries can put values into MDC so the logging pattern inserts them into each log line.

When Micrometer Tracing is integrated with Spring Boot:

1. A request or task starts a trace/span.
2. The tracer places the current span's information into the tracing context.
3. Micrometer Tracing's logging integration writes traceId and spanId into MDC for the corresponding context scope.
4. When a logger writes a message, the logging pattern reads the MDC values and adds the correlation ID.
5. When the span scope ends or the context is restored, MDC values are updated/cleaned up by the integration.

~~~mermaid
sequenceDiagram
    participant R as HTTP request
    participant T as Micrometer Tracing
    participant M as MDC
    participant L as Logger / Logback
    participant B as Log storage
    R->>T: Start trace and server span
    T->>M: Put traceId and spanId into MDC
    R->>L: Write log within request scope
    L->>M: Read traceId/spanId
    L->>B: Write log + correlation ID
    R->>T: End span
    T->>M: Close scope / restore context
~~~

**You do not need to manually call MDC.put("traceId", ...) per request** when using Micrometer Tracing with Spring Boot's default logging configuration. Manually writing IDs can produce incorrect values, fail to link to a real span, or leak across thread pool threads if not cleaned up properly.

### 3.1. MDC Is Usually Thread-Bound

In many logging implementations, MDC is backed by a thread-local context. The current MDC is bound to the executing thread. When a task switches to another thread, MDC values do not automatically appear unless context propagation is configured.

Example:

~~~text
Thread HTTP:
  traceId = T1
  spanId  = S1
  log -> [T1-S1] request.accepted

Thread async listener:
  traceId = (missing)
  spanId  = (missing)
  log -> [] inventory.reservation.started
~~~

If a listener runs on another executor without context propagation, the listener's logs may lack a correlation ID. You need to determine whether **MDC has no value** or **the pattern is not reading the value**.

For custom executors, you can use ContextPropagatingTaskDecorator and ensure the listener actually runs on the configured executor. For Reactor, you need Reactor Context Propagation; across HTTP/message brokers, you need transport instrumentation to inject/extract the trace context. A decorator inside a single JVM does not transmit context over the network.

## 4. Spring Boot Automatically Adds Correlation IDs to Logs

When an application has **Micrometer Tracing** active, Spring Boot includes correlation IDs in logs by default. You usually do not need to manually add traceId/spanId placeholders to the pattern just to enable this feature.

Key prerequisites:

- The application has Spring Boot Actuator and a compatible tracer implementation, such as OpenTelemetry or Brave.
- Micrometer Tracing is auto-configured and tracing is not disabled.
- The logging system uses Spring Boot's default configuration or a custom pattern that preserves the correlation ID.
- The log is written within an active span/context.

Illustrative log example:

~~~text
2026-11-27T09:20:11.120+07:00 INFO [shop-backend,803B448A0489F84084905D3093480352-3425F23BB2432450] --- [http-nio-8080-exec-1] c.e.shop.orders.OrderService : order.accepted
2026-11-27T09:20:11.135+07:00 INFO [shop-backend,803B448A0489F84084905D3093480352-a4c219e3a5b1f010] --- [http-nio-8080-exec-1] c.e.shop.inventory.InventoryService : stock.reserved
~~~

Both lines share the same trace ID but have different span IDs, matching two observed steps in the same trace. This is a format example, not output from a running application.

### 4.1. Minimal Dependencies

Spring Boot Actuator provides dependency management and auto-configuration for Micrometer Tracing. Gradle example for Spring Boot 4.2 using OpenTelemetry + OTLP:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

If using Brave + Zipkin on Spring Boot 4.2, replace the OpenTelemetry starter with:

~~~groovy
runtimeOnly 'org.springframework.boot:spring-boot-starter-zipkin'
~~~

The two tracing starters are **mutually exclusive alternatives**; do not add both at once. With Spring Boot 3.5, the setup typically uses Actuator along with a Micrometer Tracing bridge and matching exporter/reporter, for example:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

These examples assume versions are managed by a compatible Spring Boot BOM. Enabling Actuator alone without a tracer bridge/starter is not enough to generate correlation IDs from Micrometer Tracing.

## 5. Customizing the Correlation Format

By default, Spring Boot displays a correlation ID combining traceId and spanId. To change how it is formatted, use the logging.pattern.correlation property.

Example:

~~~yaml
logging:
  pattern:
    correlation: "[%X{traceId:-}-%X{spanId:-}] "
~~~

The output looks like:

~~~text
[803B448A0489F84084905D3093480352-3425F23BB2432450] c.e.shop.orders.OrderService : order.accepted
~~~

Explanation:

- %X{traceId:-} reads the traceId key from MDC; if absent, it defaults to the empty string after :-.
- %X{spanId:-} reads the spanId key similarly.
- The trailing space in the pattern separates the correlation ID from the logger name/message that follows.
- A custom pattern replaces the default format. If you omit these two keys, logs will no longer display the correlation ID even though MDC still holds the values.

### 5.1. Customizing MDC Key Names in Spring Boot 4.2

Spring Boot 4.2 documents the properties:

- management.tracing.mdc.trace-id-key — MDC key name used for the trace ID.
- management.tracing.mdc.span-id-key — MDC key name used for the span ID.

Example renaming the keys to trace_id and span_id:

~~~yaml
management:
  tracing:
    mdc:
      trace-id-key: trace_id
      span-id-key: span_id

logging:
  pattern:
    correlation: "[%X{trace_id:-}-%X{span_id:-}] "
~~~

Because a custom correlation pattern specifies the keys explicitly, it must use the **exact new names**. If you rename the keys in MDC while leaving the pattern reading traceId/spanId, logs will display empty values.

For older Spring Boot lines, verify whether the properties are supported in your version. The key customization example above follows Boot 4.2 documentation; do not copy it verbatim into every 3.x project without checking configuration metadata.

### 5.2. Specific Note for Brave

Spring Boot 4.2 documentation notes that with **Brave**, MDC key names are applied when baggage is enabled. If management.tracing.baggage.enabled: false is configured, Brave stops writing trace IDs/span IDs into MDC and log correlation may disappear.

Therefore, when switching tracers or changing baggage configuration, verify the actual logs. Do not assume that because the backend still receives traces, MDC must definitely contain values.

## 6. Reading MDC from Code for Diagnostics

Normally, you should let the logging framework print correlation IDs automatically. However, diagnostic code can read MDC when needed:

~~~java
import org.slf4j.MDC;
import org.springframework.stereotype.Component;

@Component
class TraceContextDiagnostics {

    void inspectCurrentContext() {
        String traceId = MDC.get("traceId");
        String spanId = MDC.get("spanId");

        // For diagnostics only; may be null when no span is active.
        if (traceId == null || spanId == null) {
            // Record that there is no current correlation context.
            return;
        }
    }
}
~~~

This code reads MDC; **it does not create traces or add context**. If you renamed MDC keys in Boot 4.2 configuration, the reading code must use the new keys. Do not use traceId or spanId as business conditions, database keys, or order IDs.

Avoid code like this:

~~~java
// Avoid: manually writing a fixed ID or an ID not tied to the tracer.
MDC.put("traceId", requestId);
~~~

If you want to create custom traces/spans, use the Micrometer Tracing/Observation API; if you want to pass context across threads, use context propagation. Manually putting a string into MDC only makes logs look as if they have a trace ID, without creating a corresponding span in the tracing backend.

## 7. TraceId and spanId in a Spring Modulith Flow

Suppose a request enters orders. This module calls an inventory API bean and then publishes OrderPlaced for notifications to handle. When Spring Modulith Observability Core is enabled alongside Micrometer Tracing, eligible module entry points can create module entry spans.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant I as inventory
    participant N as notifications listener
    C->>O: POST /orders
    Note over O: traceId=T1, spanId=S1
    O->>I: reserve stock
    Note over I: traceId=T1, spanId=S2
    O--)N: publish OrderPlaced
    Note over N: traceId=T1, spanId=S3 if context is propagated
~~~

Example logs:

~~~text
[T1-S1] orders: order.accepted
[T1-S2] inventory: stock.reserved
[T1-S3] notifications: notification.queued
~~~

Interpretation:

- T1 is the shared trace ID of the journey.
- S1, S2, S3 are distinct span IDs for the steps.
- If the notifications listener runs asynchronously, it only shares the same trace ID when context propagation is properly configured and tracing semantics preserve that link.
- If the listener starts an independent trace by design, the trace ID may differ; an appropriate correlation or span link is needed if you want to connect the two units of work.

### 7.1. Cross-Referencing with Module Entry Span Tags

In the trace backend, a module entry span may carry:

| Tag | Used To |
| --- | --- |
| module.identifier | Filter by module such as orders or inventory. |
| module.name | Display a human-readable module name. |
| module.invocation-type | Distinguish bean invocations from event listeners. |
| module.method | Identify the method at the module entry point. |

When logs contain a correlation ID, you can:

1. Find logs with the traceId associated with the request.
2. Open the trace with the same trace ID in Zipkin/Tempo/Jaeger.
3. Locate the module entry span by module.identifier.
4. Compare the spanId in the log with the span ID of the inspected span if the backend displays it.
5. Inspect exceptions, duration, and child spans to pinpoint the slow/failing spot.

**The module graph** and **MDC** answer different questions: the module graph shows which module depends on which module; MDC helps link a log line to the current trace/span. Combining both sources enables comparing design against runtime behavior.

### 7.2. Event Metrics Do Not Depend on Correlation IDs

Spring Modulith provides the module.events.published counter to count domain events published by module and event type. This is a separate aggregate metric; you neither need nor should add traceId/spanId as metric tags to link individual events to traces.

When inspecting specific events:

- Use metrics to detect modules/event types with abnormal rates.
- Use tracing and log correlation to trace a subset of sampled journeys.
- Use the event publication registry or authorized business data when exact reconciliation is needed.

## 8. Context Propagation and Log Correlation

Correlation IDs are only useful when the tracing context is propagated to where logs are written.

### 8.1. Over HTTP

Spring Boot can automatically propagate traces over the network when using auto-configured builders such as:

- RestTemplateBuilder in supported versions.
- RestClient.Builder.
- WebClient.Builder.

If you instantiate a client manually bypassing the auto-configured builder, trace headers may not be injected; the receiving service will not know the parent trace and its logs may have a different or empty ID.

### 8.2. Across Executors or @Async

MDC is usually thread-bound; listeners moving to worker threads require context propagation. With a custom executor, you can attach ContextPropagatingTaskDecorator:

~~~java
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setCorePoolSize(2);
executor.setMaxPoolSize(4);
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
executor.initialize();
~~~

This is an example of creating an executor; the listener must actually use that executor. For Reactor, Reactor Context Propagation integration is needed; for message brokers, trace context must be injected/extracted via headers. Do not copy just two MDC values and assume the entire tracing context has been propagated.

### 8.3. Can Sampling Cause a Trace to Be Missing Even When Logs Have a Correlation ID?

Log correlation and trace export are related but are two separate outputs. If a trace is sampled and recording/export works normally, the backend can find the trace. If a trace is dropped by a head sampler, no spans are exported; whether log IDs appear depends on how the tracer and logging integration handle non-sampled contexts.

Therefore:

- Log correlation present but trace not found: check sampling, exporter, backend retention, and time range.
- No log correlation: check whether tracing is enabled, MDC is populated, the pattern reads the right keys, and context is propagated.
- Root trace present but module span missing: check Modulith core, module API boundaries, and instrumentation.

Do not conclude that a request never happened simply because the trace backend cannot find the trace.

## 9. Troubleshooting When Logs Lack traceId/spanId

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| All logs lack correlation IDs | Micrometer Tracing not configured, missing bridge/starter, or tracing disabled | Check Actuator, tracer dependencies, auto-configuration, and properties. |
| HTTP request logs have IDs, listener logs do not | Async executor/event listener does not propagate context | Check executor, task decorator, Reactor, or message headers. |
| MDC has values but logs do not display them | Custom logging pattern overrode correlation format or reads wrong keys | Check logging.pattern.correlation and Logback/Log4j2 configuration. |
| Only traceId present, spanId empty | No current span or context not properly established | Check active span and logging call site. |
| Logs blank after renaming MDC keys | Pattern still reads old keys | Update placeholders to match the new names. |
| Using Brave and correlation lost after disabling baggage | Brave does not write trace/span IDs to MDC when baggage is disabled per documented behavior | Check management.tracing.baggage.enabled. |
| Logs have correlation IDs but trace backend has no trace | Trace dropped by sampling, exporter error, or backend retention expired | Check sampling, exporter/collector logs, backend, and time range. |
| Trace backend has trace but log search finds nothing | Log pipeline has not ingested, different retention, or log pattern/parser dropped correlation ID | Search raw logs and verify field mapping/indexing. |
| IDs mixed between two requests on the same thread pool | Manual MDC writes without cleanup or misconfigured context decorator | Remove manual writes, use propagation integration, and verify scope cleanup. |
| Different trace IDs between two services | Trace headers not propagated/consumed or service starts a new root trace | Check HTTP client builder, propagator, and message instrumentation. |

## 10. Practice: Linking a Log Line to a Module Span

Suppose you have a Spring Modulith application with modules orders and inventory:

1. Enable Actuator along with Micrometer Tracing and a tracer/exporter compatible with your Spring Boot version.
2. Set spring.application.name to shop-backend so the trace backend distinguishes services.
3. Invoke an order creation request where orders calls an inventory API bean.
4. Write one log in the orders service and one log in the inventory service.
5. Check whether the log output has a correlation ID in [traceId-spanId] or custom format.
6. Take traceId from the orders log and find the corresponding trace in the backend.
7. Open the inventory module entry span, check module.identifier=inventory, and verify whether the span ID matches the log at that point in time.
8. If a listener is asynchronous, verify trace ID and span relationship after configuring context propagation.
9. Cross-reference the module graph to confirm structural dependency relationships; cross-reference event metrics to see whether the publisher emitted the event.

Expected log output example (illustrative data):

~~~text
[shop-backend,803B448A0489F84084905D3093480352,3425F23BB2432450] order.accepted
[shop-backend,803B448A0489F84084905D3093480352,a4c219e3a5b1f010] stock.reserved
~~~

The two lines share the same trace ID and have different span IDs. Search by trace ID to see the whole journey, then use span ID to locate the specific log segment.

## 11. Security and Limitations When Using MDC

- **Do not put personal data into MDC just for easier searching.** User IDs, emails, access tokens, or payloads should not automatically appear in every log line.
- **A Trace ID is not a user ID.** It is a technical journey identifier, not a replacement for business identifiers or audit records.
- **MDC is not a data store.** Values exist per scope/context and are not guaranteed to be durably persisted.
- **Do not use MDC as a source of business data.** Order/payment logic must not depend on the presence of a trace ID.
- **Control access permissions to log and trace backends.** Correlation IDs bridge multiple systems; anyone with read access may see additional operational context.
- **Maintain proper cleanup and propagation.** Leftover MDC on a thread pool can cause subsequent requests' logs to carry wrong IDs.
- **Sampling and retention have limits.** A log having a correlation ID does not guarantee the corresponding trace still exists in the backend.

## 12. Implementation Checklist

| Item | Acceptance Criteria |
| --- | --- |
| Tracing dependencies | Actuator and matching tracer/bridge/exporter for the Boot version are present. |
| MDC | Logs inside a span have traceId and spanId from Micrometer Tracing. |
| Correlation pattern | Uses default or custom pattern reading the right MDC keys; includes separating space. |
| Custom key names | Only uses properties supported by the Boot version and updates the pattern accordingly. |
| Context propagation | HTTP, executors, Reactor, and brokers are configured according to actual boundaries. |
| Module spans | Traces include module metadata when calls pass through instrumented entry points. |
| Event metrics | Publication counter is understood as emission count, not listener outcome. |
| Log search | Can search logs by trace ID and drill down by span ID. |
| Security | No unnecessary tokens/PII logged; appropriate access control and retention in place. |
| Testing | Verified synchronous requests, async flows, and cases with no active span. |

## 13. Key Takeaways

**traceId identifies the entire trace; spanId identifies the current span.** Spring Boot with Micrometer Tracing can place both values into MDC and by default combines them into a correlation ID in logs. Searching by trace ID gathers logs for the entire journey; span ID pinpoints a specific step within that journey.

When customization is needed, use logging.pattern.correlation and ensure the pattern reads the right MDC keys. With Spring Boot 4.2, the key-renaming properties management.tracing.mdc.trace-id-key and management.tracing.mdc.span-id-key are available; if renamed, the custom pattern must be updated. Log correlation depends on context propagation, so async flows, Reactor, and brokers must be configured individually for their actual executors/transports.

In Spring Modulith, combining correlation IDs with module entry span tags, event metrics, and the module graph lets you trace from a single log line to the exact module, span, and execution journey. That is the foundation for investigating errors while clearly distinguishing log data, architectural structure, and runtime signals.

## References

- [Spring Boot 4.2 — Tracing: Logging Correlation IDs](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): default correlation ID from MDC traceId/spanId, key name customization, and logging.pattern.correlation.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): default correlation ID, logging pattern configuration, and propagation.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging patterns and application name in log output.
- [Micrometer Tracing — Glossary](https://docs.micrometer.io/tracing/reference/glossary.html): trace, span, tracing context, and log correlation.
- [Micrometer Tracing — API](https://docs.micrometer.io/tracing/reference/api.html): Tracer, Span, and scope management.
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): propagating context when tasks run on an executor.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry observations/spans and event metrics.

> **Version Scope:** Default correlation IDs and logging.pattern.correlation are described in Spring Boot 3.5/4.2 documentation. Custom MDC key properties are documented in Spring Boot 4.2; verify configuration metadata for older versions before using them. Log/trace examples in this lesson are illustrative data, not output from an executed application.
