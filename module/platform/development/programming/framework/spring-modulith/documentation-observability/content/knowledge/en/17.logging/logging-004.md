# logging.pattern.correlation

In a Spring Boot application with tracing, logs need to show **which request or operation a log line belongs to**. A single request may traverse the `order` module, invoke an `inventory` API, and publish an application event for `billing` to process. Multiple classes and multiple threads write logs concurrently; if each line only contains a timestamp, level, and logger name, finding all lines belonging to the same execution becomes difficult.

Spring Boot supports **correlation IDs** in logs through Micrometer Tracing and MDC. The `logging.pattern.correlation` property lets you customize the prefix used to link logs with traces/spans. You can keep the default format, or place the application name, `traceId`, `spanId`, and a business correlation ID into one easily searchable cluster.

This lesson belongs to the **Logging** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. It places `logging.pattern.correlation` in the context of Spring Modulith: a single application has multiple application modules, a trace may span multiple module spans, event listeners may run asynchronously, and logs correlate properly only when context is propagated to the actual execution site.

> **Version Scope:** Primary examples target Spring Boot 3.5.x with default Logback. Spring Boot 4.2.x also allows customizing the MDC key names for trace/span via `management.tracing.mdc.trace-id-key` and `management.tracing.mdc.span-id-key`. Verify your project's exact version and logging backend before copying patterns.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain how correlation ID, `traceId`, `spanId`, and MDC differ.
2. Understand why Spring Boot can automatically add correlation IDs when Micrometer Tracing is active.
3. Configure `logging.pattern.correlation` in `application.yml` or `application.properties`.
4. Read Logback `%X{...}` syntax, Spring placeholders, and trailing whitespace in patterns.
5. Avoid duplicating the application name or trace/span IDs in log patterns.
6. Distinguish trace correlation from business correlation IDs and request IDs.
7. Understand the impact of context propagation on logs in `@Async` and `@ApplicationModuleListener`.
8. Inspect logs across application modules and diagnose missing correlation IDs.

## 2. What Problem Does a Correlation ID Solve?

An order creation request may produce multiple logs:

~~~text
INFO  OrderController       - Received order request
INFO  OrderService          - Validating order
INFO  InventoryService     - Checking stock
INFO  OrderService          - Order saved
INFO  BillingEventListener  - Preparing invoice
~~~

If the system handles hundreds of concurrent requests, these lines easily interleave. A correlation ID attaches linking information to each log, allowing you to filter lines belonging to the same execution.

When Micrometer Tracing is active, Spring Boot puts a correlation ID into logs by default. The default correlation ID is constructed from two values in the **Mapped Diagnostic Context (MDC)**:

- `traceId`: identifier of the entire trace; remains constant across spans within that trace.
- `spanId`: identifier of the current span; changes as execution enters a different span.

Example:

~~~text
[803B448A0489F84084905D3093480352-3425F23BB2432450]
~~~

The part before the hyphen is the trace ID, and the part after is the span ID. When a request moves from the `order` module to the `inventory` module, the trace ID usually stays the same if context is maintained, whereas the span ID can change according to the active span.

| Concept | Scope | Purpose |
| --- | --- | --- |
| **Trace ID** | Entire trace | Find spans belonging to the same distributed execution flow |
| **Span ID** | One span | Identify a specific operation within the trace |
| **Boot default Correlation ID** | A trace/span pair in logs | Display trace ID and span ID for investigation |
| **Business correlation ID** | A business workflow spanning multiple requests/events | Connect business steps, including retries or new traces |
| **Request ID** | One HTTP request | Identify a request at a specific boundary |
| **Event ID** | One event/publication | Reconcile and prevent duplicate processing at the business level |

**A correlation ID is not necessarily a single business identifier.** Spring Boot's default correlation ID includes the span ID and therefore can change within the same trace. If you want to connect an order across multiple requests and retries, you need an appropriate business correlation ID or order/event ID.

## 3. MDC and How Spring Boot Builds Correlation IDs

MDC is a key–value area that the logging framework can insert into log lines. With Logback and SLF4J, an MDC value is read in a pattern using `%X{key}`.

For example, when MDC contains:

~~~text
traceId = 803B448A0489F84084905D3093480352
spanId  = 3425F23BB2432450
~~~

The Logback pattern:

~~~text
%X{traceId:-}
%X{spanId:-}
~~~

prints the corresponding values. The `:-` syntax in `%X{traceId:-}` is a Logback conversion word fallback when the MDC key is absent. It differs from the Spring placeholder syntax `$spring.application.name:$`.

Spring Boot/Micrometer Tracing places trace/span IDs into MDC when a current span is active. `logging.pattern.correlation` only controls **displaying values that already exist**. If MDC does not contain `traceId` or `spanId`, the pattern cannot generate them on its own.

When an application uses Micrometer Tracing, Spring Boot adds the correlation ID to logs by default. If you only need the default format, you usually **do not need to configure** `logging.pattern.correlation` manually.

To get MDC trace/span IDs, the application needs Spring Boot Actuator, a suitable tracer implementation (such as a Micrometer Tracing bridge for OpenTelemetry or Brave), instrumentation that creates spans, and context maintained across threads or reactive pipelines.

Illustrative dependencies for Spring Boot 3.5.x and OpenTelemetry:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
</dependencies>
~~~

If you need to export traces to a backend, add the matching exporter, such as `opentelemetry-exporter-otlp`. However, **an exporter is not required for correlation IDs to appear in local logs**; span creation and MDC updates are what matter here.

## 4. Configuring logging.pattern.correlation

Suppose an application is named `shop-application`. The following configuration places the application name, trace ID, and span ID into one prefix:

~~~yaml
spring:
  application:
    name: shop-application

logging:
  pattern:
    correlation: "[${spring.application.name:},%X{traceId:-},%X{spanId:-}] "
  include-application-name: false
~~~

In a real `application.yml`, the Spring placeholder must take the form `${spring.application.name:}` to read the application name and fall back to an empty string if the property is unset.

| Component | Function |
| --- | --- |
| `[ ... ]` | Wraps the correlation prefix in square brackets |
| Spring placeholder for application name | Reads the application name; uses an empty string if the property is absent |
| `%X{traceId:-}` | Reads `traceId` from MDC; leaves empty if absent |
| `%X{spanId:-}` | Reads `spanId` from MDC; leaves empty if absent |
| Trailing space | Separates the correlation prefix from the logger name |
| `logging.include-application-name: false` | Prevents the application name from being printed twice |

Illustrative output:

~~~text
2026-11-27T10:12:40.123+07:00 INFO
[shop-application,803B448A0489F84084905D3093480352,3425F23BB2432450]
com.example.shop.order.OrderService - Order saved
~~~

If there is no current span, both MDC values can be empty:

~~~text
[shop-application,,] com.example.shop.health.HealthIndicator - Health check
~~~

That is not necessarily an error: the log may have been written during startup, shutdown, or from a task outside any trace.

### Why Is There a Trailing Space?

Spring Boot uses the correlation pattern as part of the log format. The pattern is concatenated directly before the logger name. Without the trailing space, logs can run together:

~~~text
[shop-application,traceId,spanId]com.example.shop.order.OrderService
~~~

Therefore, the official pattern puts a space after `]`.

## 5. Configuring via application.properties

If the project uses properties instead of YAML:

~~~properties
spring.application.name=shop-application
logging.pattern.correlation=[${spring.application.name:},%X{traceId:-},%X{spanId:-}] 
logging.include-application-name=false
~~~

In a properties file, keep the Spring placeholder `${spring.application.name:}` intact. Keep the trailing space after `]` so the logger name does not run into the prefix. Check that your editor or formatter does not automatically trim trailing spaces on lines.

Do not change the Spring placeholder into Logback placeholder syntax. Spring placeholders use `:` as the delimiter for a default value; `%X{...}` is a logging pattern conversion word.

## 6. Choosing an Appropriate Format for a Modular Application

A good format should help operators quickly answer which application, which trace, which span, which module/package, and which business correlation ID links event/retry steps.

| Format | Example | Suitable When |
| --- | --- | --- |
| Boot default | `[traceId-spanId]` | Only need to find logs within a trace |
| With application name | `[shop-application,traceId,spanId]` | Aggregating logs from multiple applications/backends |
| Adding business correlation | `[shop-application,traceId,spanId,businessId]` | A business workflow spans multiple traces/events |
| Trace ID only | `[traceId]` | Want to group all spans/logs of the same trace |

Example format with a business correlation ID:

~~~yaml
logging:
  pattern:
    correlation: "[${spring.application.name:},%X{traceId:-},%X{spanId:-},%X{businessCorrelationId:-}] "
  include-application-name: false
~~~

`businessCorrelationId` is an MDC key populated by the application itself. Spring Boot **does not automatically generate** this business correlation ID simply because it appears in the pattern.

In a modular monolith, the logger name/package can indicate which module emitted the log:

~~~text
[shop-application,trace-A,span-O] com.example.shop.order.OrderService - Validating order
[shop-application,trace-A,span-I] com.example.shop.inventory.InventoryService - Checking stock
~~~

This is an illustrative example: the trace ID stays constant while the span ID changes when execution enters another span. The logger name identifies the class/module logging; there is no need to assign a different `service.name` per application module if they share one process.

## 7. Customizing MDC Keys in Spring Boot 4.2.x

Spring Boot 4.2.x allows renaming the MDC keys that Micrometer Tracing uses to record trace ID and span ID:

~~~yaml
management:
  tracing:
    mdc:
      trace-id-key: trace_id
      span-id-key: span_id
~~~

When using new names, Boot's default correlation format follows these keys. If you configure `logging.pattern.correlation` manually, it must reference the exact keys:

~~~yaml
logging:
  pattern:
    correlation: "[${spring.application.name:},%X{trace_id:-},%X{span_id:-}] "
  include-application-name: false
~~~

If the pattern still uses `%X{traceId:-}` and `%X{spanId:-}` while MDC has switched to `trace_id`/`span_id`, those fields can be blank.

**Note for Brave:** per current Spring Boot documentation, Brave MDC key settings are only applied when baggage is enabled. If `management.tracing.baggage.enabled=false` stops Brave from writing trace/span IDs to MDC, log correlation will also stop working as expected. Verify your tracer implementation before changing this configuration.

Do not apply Boot 4.2 MDC key renaming properties to a Boot 3.5 project if that version does not support them. For Boot 3.5, stick to the default keys `traceId` and `spanId`.

## 8. Correlation Pattern Does Not Replace Context Propagation

`logging.pattern.correlation` only reads values currently present in MDC. For logs on another thread to carry trace/span IDs, **the context must be propagated to that thread**.

~~~mermaid
flowchart LR
    HTTP["HTTP thread
    traceId=A, spanId=H"] --> Submit["Submit async task"]
    Submit --> Worker["Worker thread"]
    Worker --> Listener["Application event listener"]
    Missing["No propagation"] -.-> Worker
    Propagated["Capture / restore context"] -.-> Worker
~~~

With `@Async` or `AsyncTaskExecutor`, Spring Boot recommends registering `ContextPropagatingTaskDecorator` on the executor so observation context is propagated across thread switches. If a Spring Modulith listener runs on an executor without the decorator, logs in the listener may lack a trace ID or not belong to the original request's trace.

Executor configuration example:

~~~java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncLoggingConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor(
            ContextPropagatingTaskDecorator decorator) {

        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("module-events-");
        executor.setTaskDecorator(decorator);
        return executor;
    }
}
~~~

You must confirm the listener actually uses this executor. If the application has another executor or custom executor selection configuration, merely declaring a decorator bean is not enough.

With `@ApplicationModuleListener`, the listener executes asynchronously according to Spring Modulith's transaction lifecycle. When the listener runs after commit, the original request may have already returned a response. If context propagation works, the listener's logs can continue using the captured trace context; if the publication is retried after an application restart, the original context may no longer exist and the new execution may start a new trace.

Therefore:

- A log without a trace ID does not prove the event was not processed.
- A new trace ID on a retry is not necessarily an error.
- Use event ID/business correlation ID to link business steps across retries.
- Check publication state, consumer metrics, and business data separately; a correlation ID does not prove the listener succeeded.

## 9. Business Correlation ID and Request ID

In some workflows, a trace ID is not enough to connect all logs. An order may be created today, processed for payment a few minutes later, retried via a message broker, and trigger a notification the next day. Those executions can have **multiple trace IDs**.

A business correlation ID can link long-running business steps:

~~~text
businessCorrelationId = order-flow-2026-0042

Trace A: POST /orders
Trace B: payment authorization
Trace C: inventory retry
Trace D: notification delivery
~~~

To add a business correlation ID to logs, the application needs to:

1. Generate or validate the ID at a trusted boundary.
2. Validate length and character set if the ID comes from a request header.
3. Include the ID in the event payload when consumers need it after commit.
4. Set the MDC value within the exact execution scope.
5. Clear/restore MDC after processing so the thread pool does not leak the ID to the next task.

Illustrative filter example:

~~~java
package com.example.shop.logging;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

@Component
class BusinessCorrelationFilter extends OncePerRequestFilter {

    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String incoming = request.getHeader("X-Correlation-Id");
        String correlationId = incoming != null && SAFE_ID.matcher(incoming).matches()
                ? incoming
                : UUID.randomUUID().toString();

        response.setHeader("X-Correlation-Id", correlationId);
        MDC.put("businessCorrelationId", correlationId);
        try {
            filterChain.doFilter(request, response);
        }
        finally {
            MDC.remove("businessCorrelationId");
        }
    }
}
~~~

This is an example for HTTP requests; in production, accept correlation IDs only from trusted proxies/gateways if your system has such a policy. For event listeners, MDC must be set from the event payload and cleared after handling. Do not assume an HTTP filter will re-run for an asynchronous listener.

**Do not put request IDs, tenant IDs, order IDs, or emails into metric labels simply because they are in logs.** Logs support ID-based investigation, whereas metrics require controlled-cardinality labels. Personal data in logs still requires proper authorization, masking, and retention.

## 10. Custom Logging Configuration

When using Spring Boot's default logging configuration, `logging.pattern.correlation` is used in the corresponding appender pattern.

If the application has its own `logback-spring.xml` or `log4j2-spring.xml`, appender patterns may be controlled by that file. Spring Boot provides the `LOG_CORRELATION_PATTERN` logging system property so native logging configurations can reference it.

Minimal Logback example:

~~~xml
<configuration>
    <include resource="org/springframework/boot/logging/logback/defaults.xml"/>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd HH:mm:ss.SSS} %5p ${LOG_CORRELATION_PATTERN}%logger{36} - %msg%n</pattern>
        </encoder>
    </appender>
    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

In `logback-spring.xml`, use the Logback property syntax `${LOG_CORRELATION_PATTERN}`. With custom configs, verify the actual appender uses this property; simply setting the property in YAML may not change a pattern hardcoded inside the logging file.

### Logback and Log4j2

`%X{...}` is common syntax in Logback patterns and is used in Spring Boot's official examples for `logging.pattern.correlation`. If the application uses Log4j2 or structured JSON logging, check the corresponding pattern/encoder and ensure MDC fields are serialized. Do not copy Logback conversion words verbatim across every logging backend.

### Structured Logging

If logs are emitted as JSON, correlation fields can be represented as dedicated fields such as:

~~~json
{
  "timestamp": "2026-11-27T10:12:40.123+07:00",
  "level": "INFO",
  "service": "shop-application",
  "traceId": "803B448A0489F84084905D3093480352",
  "spanId": "3425F23BB2432450",
  "message": "Order saved"
}
~~~

The JSON above is an illustrative structure. When using structured logging, verify the encoder outputs MDC/trace fields with the expected names and schema. `logging.pattern.correlation` is a **pattern** property and does not automatically ensure every structured encoder produces matching JSON fields.

## 11. Security and Quality Controls for Correlation IDs

Correlation IDs assist investigation, yet can be abused if taken directly from untrusted input:

- **Header injection/log forging:** IDs containing newline or control characters can forge multiple log entries.
- **Sensitive information:** do not use emails, phone numbers, access tokens, or personal data as correlation IDs.
- **Overly long IDs:** can bloat logs and increase search costs.
- **Source spoofing:** clients could send an ID matching another request if the system trusts headers without gateway policies.
- **Cross-tenant exposure:** dashboards/log queries require access control; a correlation ID is not a security boundary.

Enforce length and character limits, define who is permitted to generate IDs, set appropriate retention, and never use correlation IDs to grant access. A trace ID is also operational metadata; do not treat it as a secret or authentication token.

## 12. Verifying After Application Startup

An application starting up is not enough to prove the correlation pattern works. Check step by step:

1. Confirm Actuator, the Micrometer Tracing bridge, and instrumentation create spans.
2. Send a request to an endpoint with HTTP observation, then inspect application logs.
3. Execute a request flowing through `order → inventory` and compare trace ID/span ID across both modules.
4. Publish an application event so a listener runs on an executor; check MDC and context propagation.
5. If an exporter is configured, take the trace ID from logs and look up the trace in the backend.

Example endpoint call:

~~~bash
curl -i http://localhost:8080/orders
~~~

This path is an example; use your project's actual endpoint. Expected output is that logs during the request carry the correlation prefix containing trace/span IDs.

If module spans are instrumented, the span ID may differ while the trace ID stays constant. If there are no module spans, the logger name still helps identify the logging class; check instrumentation separately if module-level spans are your goal.

Sampling affects whether traces are exported to the backend; log MDC can be populated inside a span scope even if the trace does not appear in the backend due to sampling. Therefore, do not conclude the pattern is broken solely because the backend lacks the trace.

## 13. Common Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Logs lack correlation prefix | Micrometer Tracing not used or custom pattern not applied | Check bridge, MDC, and logging config |
| Prefix present but trace/span empty | Logged outside a span or MDC not populated | Check instrumentation and active context |
| Application name printed twice | App name included in pattern while include-application-name is still enabled | Set `logging.include-application-name=false` |
| Logger name stuck right after `]` | Missing trailing space in pattern | Add a space after the closing bracket |
| Changed MDC key but logs blank | Custom pattern still uses old key names | Update `%X{...}` to match new keys |
| HTTP logs have IDs, listener logs do not | Context propagation across executor not enabled | Check TaskDecorator/actual executor |
| Listener has a different trace ID | Listener runs in a new trace or retries after restart | Use business correlation/event ID and check context lifecycle |
| Pattern works in console but not in file | Console/file appenders have separate patterns | Check both `logging.pattern.file` and native appenders |
| YAML changed but logs did not change | Custom `logback-spring.xml`/Log4j2 config controls the pattern | Use `LOG_CORRELATION_PATTERN` or update native pattern |
| Trace in logs but missing in backend | Sampling, exporter, or Collector/backend error | Check the trace export pipeline independently |
| JSON logs lack correlation fields | Encoder does not serialize MDC or schema does not map fields | Check structured logging encoder |
| Logs contain arbitrary client-sent IDs | Header unvalidated or wrong source trusted | Validate, restrict characters/length, and enforce gateway policy |

## 14. Hands-On Exercise

Prepare a Spring Boot application with modules `order` and `inventory`, Actuator, a Micrometer Tracing bridge, and default Logback logging.

1. **Create a baseline:** run the application with default settings, send a request, and find the default correlation ID in logs.
2. **Customize the pattern:** set `logging.pattern.correlation` to add `spring.application.name`, `traceId`, and `spanId`; disable the default application name to avoid duplication.
3. **Test whitespace:** intentionally remove the trailing space, observe the logger name running into the correlation prefix, then restore it.
4. **Call across modules:** send a request through `order → inventory` and compare trace ID/span ID in logs.
5. **Add a business correlation ID:** set an MDC key in an HTTP filter, add it to the pattern, and ensure MDC is cleared after the request.
6. **Test an event listener:** publish `OrderPlaced` and inspect the `inventory` listener logs; verify the executor has context propagation.
7. **Test lost context:** use a test executor without a decorator, observe missing correlation fields or split traces; enable propagation and compare.
8. **Check custom logging config:** if the project has `logback-spring.xml`, verify the appender uses `LOG_CORRELATION_PATTERN`.
9. **Test security:** send a correlation ID header with invalid characters/excessive length; verify the ID is replaced or rejected per policy.
10. **Cross-reference backend:** take the trace ID from logs and look up the trace in the backend if an exporter is configured.

Result recording template:

| Scenario | Log Has Correlation ID? | Trace ID | Span ID | Business ID | Conclusion |
| --- | --- | --- | --- | --- | --- |
| Normal HTTP request | … | … | … | … | … |
| Call across `order → inventory` | … | … | … | … | … |
| Async listener with propagation | … | … | … | … | … |
| Async listener without propagation | … | … | … | … | … |
| Event retry after restart | … | … | … | … | … |

### Self-Check Questions

1. Which MDC keys does Spring Boot use for its default correlation ID?
2. Why does `traceId` stay the same within a trace while `spanId` can change across module logs?
3. Does `logging.pattern.correlation` create traces or merely format MDC values?
4. Why does the Logback pattern have a trailing space?
5. When adding the application name to the correlation pattern, why must you check `logging.include-application-name`?
6. What is the difference between a trace ID and a business correlation ID?
7. Why might an async listener fail to log a trace ID even though the initial HTTP request had a correlation ID?
8. In Spring Boot 4.2, what happens if you change the MDC key to `trace_id` while the pattern still reads `traceId`?
9. When using a custom `logback-spring.xml`, why might changing YAML alone not be enough?
10. Should you use a tenant ID or order ID as a metric tag just because you added them to logs?

## 15. Summary

`logging.pattern.correlation` is how you customize the **correlation prefix in logs**, typically built from `traceId` and `spanId` placed into MDC by Micrometer Tracing. Spring Boot already provides a default correlation ID when tracing is active; you only need a custom pattern when you want to add the application name, change formatting, or include an application-managed business correlation ID in logs.

In a Spring Modulith application, the correlation prefix helps link logs across application modules and locate the corresponding trace. However, the pattern does not create traces, export traces to a backend, or automatically propagate context across threads. For asynchronous event listeners, configure context propagation on the executor and carry required business metadata in the event payload. Checking MDC, logger/appender patterns, the trace backend, and business outcomes separately helps distinguish **correlated logs**, **collected traces**, and **actually succeeded event processing**.

## References

- [Spring Boot 3.5 — Tracing: Logging Correlation IDs](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html).
- [Spring Boot 4.2 — Tracing: Logging Correlation IDs and MDC keys](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
- [Spring Boot 3.5 — Logging](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html).
- [Spring Boot 3.5 API — LoggingSystemProperty](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/logging/LoggingSystemProperty.html).
- [Spring Boot 3.5 — Context Propagation](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html).
- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/).
