# Synchronous Logs and Asynchronous Events

## 1. Why Do Logs Change When Switching Events to Asynchronous?

A Spring Boot application using **Spring Modulith** can be divided into application modules such as **ordering**, **inventory**, and **notification**. When an order is confirmed, the ordering module publishes an **OrderPlaced** event for interested modules to process.

There are two common execution patterns:

- **Synchronous event:** the listener is invoked immediately during the publish call. Publisher and listener typically log on the same thread, following the invocation order.
- **Asynchronous event:** the publisher dispatches the event for a listener to process on another thread/executor. The publisher may proceed or finish the request before the listener writes any log. Logs across modules may interleave and no longer follow a linear order.

Therefore, when changing a listener from synchronous to asynchronous, the way you read logs must also change. You cannot look solely at log line order to conclude an event has completed, nor assume MDC or trace ID will always travel automatically to another thread.

**Lesson objectives:** distinguish publisher logs from listener logs, understand the execution timing of **@EventListener**, **@TransactionalEventListener**, and **@ApplicationModuleListener**, design logs correlatable via event ID/trace ID, and preserve correlation context across executors.

> **Important distinction:** application logs (SLF4J/Logback) are messages emitted by code; Spring Modulith's Event Publication Registry is a **durably persisted publication status log**. The two mechanisms complement each other and do not replace one another.

## 2. Synchronous Events: Publisher and Listener Run on the Same Flow

### 2.1. Default Behavior of Spring Application Events

When calling **ApplicationEventPublisher.publishEvent(...)**, Spring dispatches the event to registered listeners. **By default**, event publication and **@EventListener** execution happen synchronously on the publisher's calling thread. Therefore:

1. The publisher logs its start.
2. The publisher calls publishEvent(...).
3. The listener is invoked immediately during publication.
4. The listener logs and returns.
5. publishEvent(...) returns, and the publisher continues logging.

This is the default behavior. If the application configures an **ApplicationEventMulticaster** backed by an executor, or marks a listener as async, event processing can run on another thread; in that case, check the executor and context propagation.

An illustrative event:

```java
package com.example.shop.ordering;

public record OrderPlaced(String eventId, String orderId) {
}
```

Publisher:

```java
package com.example.shop.ordering;

import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private static final Logger log =
            LoggerFactory.getLogger(OrderManagement.class);

    private final ApplicationEventPublisher events;

    OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void placeOrder(String orderId) {
        String eventId = UUID.randomUUID().toString();
        OrderPlaced event = new OrderPlaced(eventId, orderId);

        log.info("order.accepted eventId={} orderId={}", eventId, orderId);
        events.publishEvent(event);
        log.info("order.publish-returned eventId={}", eventId);
    }
}
```

Synchronous listener:

```java
package com.example.shop.inventory;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import com.example.shop.ordering.OrderPlaced;

@Component
class InventoryManagement {

    private static final Logger log =
            LoggerFactory.getLogger(InventoryManagement.class);

    @EventListener
    void on(OrderPlaced event) {
        log.info("inventory.event-received eventId={} orderId={}",
                event.eventId(), event.orderId());

        // Handle inventory reservation synchronously.

        log.info("inventory.event-handled eventId={}", event.eventId());
    }
}
```

Illustrative logs may appear in this order:

```text
order.accepted eventId=evt-101 orderId=ord-501
inventory.event-received eventId=evt-101 orderId=ord-501
inventory.event-handled eventId=evt-101
order.publish-returned eventId=evt-101
```

These lines share one synchronous call stack. If the listener throws an unhandled exception, the exception can propagate back through publishEvent(...) and affect the publisher's flow.

### 2.2. Meaning of Logs in a Synchronous Flow

| Log Point | What Can Be Concluded? |
| --- | --- |
| order.accepted | The publisher began processing the request |
| inventory.event-received | The listener was invoked |
| inventory.event-handled | Listener code reached this logging statement |
| order.publish-returned | The publish call returned; with a normal synchronous listener, the listener already finished beforehand |

The publish-returned message is **not** proof of durable event publication state. It only reflects that the publish call completed according to the semantics of the Spring event multicaster in use.

### 2.3. The @TransactionalEventListener Case

**@TransactionalEventListener** binds the listener to the **AFTER_COMMIT** phase by default. Without adding **@Async**, the listener still runs synchronously at transaction completion time; logs typically appear on the thread completing the transaction.

The event must be published inside an active transaction for the listener to run in this phase. In section 2.1, the publisher used @Transactional. Without a transaction, the listener is not invoked by default unless fallbackExecution is enabled.

Example:

```java
package com.example.shop.inventory;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.stereotype.Component;

import com.example.shop.ordering.OrderPlaced;

@Component
class InventoryManagement {

    private static final Logger log =
            LoggerFactory.getLogger(InventoryManagement.class);

    @TransactionalEventListener
    void on(OrderPlaced event) {
        log.info("inventory.after-commit eventId={}", event.eventId());
    }
}
```

Key distinctions to remember:

- **@EventListener:** processes immediately when the event is dispatched.
- **@TransactionalEventListener:** processes according to transaction phase, defaulting to AFTER_COMMIT; without a transaction it does not execute by default unless fallbackExecution is enabled.
- **@TransactionalEventListener** does not automatically imply asynchronous execution. Running on another thread requires separate async configuration.

With Spring-managed transactions, AFTER_COMMIT callbacks usually run on the thread completing the transaction. Therefore, current MDC/ThreadLocal values can still be visible in this synchronous listener.

## 3. Asynchronous Events: Publisher and Listener Have Separate Log Lifecycles

### 3.1. Spring Modulith's @ApplicationModuleListener

Spring Modulith provides **@ApplicationModuleListener** for integration listeners between application modules. This annotation combines:

- **@Async:** executes the listener via a Spring task executor.
- **@TransactionalEventListener:** binds processing to a transaction phase.
- **@Transactional(propagation = REQUIRES_NEW):** runs the listener in a separate transaction.

Thus, the listener is typically triggered after the event-publishing transaction commits successfully, then executes on an executor thread in its own transaction. This decouples secondary processing from the original business transaction.

Here, asynchronous describes **how the listener executes within the same application**; it does not mean the event was sent over Kafka/RabbitMQ or an external broker. Cross-process communication requires a dedicated messaging mechanism.

Example:

```java
package com.example.shop.inventory;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.ordering.OrderPlaced;

@Component
class InventoryManagement {

    private static final Logger log =
            LoggerFactory.getLogger(InventoryManagement.class);

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        log.info("inventory.async-started eventId={} orderId={}",
                event.eventId(), event.orderId());

        try {
            // Handle inventory reservation in a separate transaction.
            reserve(event.orderId());

            log.info("inventory.async-completed eventId={}", event.eventId());
        } catch (RuntimeException exception) {
            log.error("inventory.async-failed eventId={} orderId={}",
                    event.eventId(), event.orderId(), exception);
            throw exception;
        }
    }

    private void reserve(String orderId) {
        // Call a repository or domain service to reserve stock.
    }
}
```

**Let exceptions escape the listener if you want the publication marked as failed.** If you catch and swallow an exception, the framework may treat the listener as returning normally; the Event Publication Registry cannot infer an error that code suppressed.

### 3.2. Log Order Is No Longer Linear

The publisher may log after publishing/committing while the listener has already been submitted to the executor. The listener may start almost immediately or after a delay. Consequently, there is no fixed global ordering between publisher logs and listener logs.

One run might look like:

```text
order.accepted eventId=evt-101 orderId=ord-501
order.publish-returned eventId=evt-101
inventory.async-started eventId=evt-101 orderId=ord-501
inventory.async-completed eventId=evt-101
```

Another run might show the listener starting before the publisher logs its next line, depending on commit timing and executor scheduling:

```text
order.accepted eventId=evt-102 orderId=ord-502
inventory.async-started eventId=evt-102 orderId=ord-502
order.publish-returned eventId=evt-102
inventory.async-completed eventId=evt-102
```

These are two illustrative execution schedules. **Do not use log line order to infer causality** in asynchronous systems; rely on eventId, traceId, timestamps, and publication status.

### 3.3. Quick Comparison

| Criterion | Synchronous @EventListener | Asynchronous @ApplicationModuleListener |
| --- | --- | --- |
| Thread | Usually the publisher thread | Executor thread |
| Execution timing | During event dispatch | After the appropriate transaction phase, via async executor |
| Transaction | Usually participates in current call flow unless configured otherwise | Separate REQUIRES_NEW transaction by default |
| Does publisher wait for listener completion? | Yes | No |
| Log ordering | Readable following call flow | May interleave across threads |
| Listener exception | Can propagate back to publisher | Does not propagate synchronously to caller; monitor listener/registry |
| Correlation context | Usually same thread so MDC/ThreadLocal remains present | Must verify propagation across executor |
| Risk of losing event on listener failure/crash | Part of same flow/transaction depending on design | Should use Event Publication Registry to persist and recover publications |

## 4. Three Types of "Logs" Not to Confuse

In an application with asynchronous events, the word "log" can refer to three distinct things:

| Type | Example | Used to Answer |
| --- | --- | --- |
| **Application log** | SLF4J/Logback log.info(...), log.error(...) | Which steps did code record, what error occurred, and in which module? |
| **Event Publication Registry** | Publication records per transactional listener | Is the publication pending, processing, completed, or failed? |
| **Trace/span** | Module entry span, listener span, HTTP span | Where did an execution flow travel, what were durations and parent-child links? |

The Spring Modulith Event Publication Registry integrates with transactional event listeners. When an event is published, the registry records publication entries within the original business transaction; the listener is wrapped to mark completion upon success. When a listener fails, the entry remains so recovery mechanisms can act on it.

In recent Spring Modulith versions, the publication lifecycle also distinguishes states such as PUBLISHED, PROCESSING, COMPLETED, FAILED, and resubmission/abandonment states depending on version. These states are **managed publication data**, not text lines in Logback.

### 4.1. Why Application Logs Do Not Replace the Publication Registry

Suppose a listener logs:

```text
inventory.async-started eventId=evt-101
```

Then the process terminates abruptly before logging inventory.async-completed. From application logs alone, you cannot tell whether the listener:

- Never started processing.
- Partially processed and crashed.
- Committed data and crashed before writing the final log.
- Failed and needs a retry.

The publication registry persists state aligned with the transactional lifecycle and supports recovery. Application logs provide detailed diagnostic context. **Use both when operations require knowing both status and root cause.**

### 4.2. Using the Event Publication Registry

Spring Modulith recommends using the Event Publication Registry with integration listeners such as **@ApplicationModuleListener** so publications are not lost when the application or listener fails.

Common persistence starters include JDBC, JPA, and MongoDB. For example, with JDBC, an application adds the corresponding starter managed by Spring Modulith dependency management:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-jdbc")
}
```

This is a dependency example; an appropriate datasource and transaction manager are required. Do not add a persistence starter merely to replace SLF4J logging.

When a listener throws an exception, the registry can keep the publication in an incomplete/failed state depending on version and configuration. Operations teams can inspect publications and decide to resubmit or handle manually per policy. **Do not retry by publishing a brand-new event** without checking the old publication's status, as that can cause duplicate processing.

## 5. Designing Correlatable Logs Across Modules

### 5.1. Always Log a Stable Correlation Key

For asynchronous events, maintain a stable identifier across publisher and listener, such as **eventId**. If the event originates from a business operation with an ID safe to log, you can also log **orderId** or an equivalent reference per data policy.

A useful set of fields:

| Field | Purpose |
| --- | --- |
| eventId | Correlate the same publication across multiple modules |
| eventType | Identify the event type |
| module | Identify the logging module |
| listener | Identify the handler processing the event |
| phase | published, started, completed, failed |
| attempt | Processing/resubmission attempt if the application tracks it |
| traceId / spanId | Link logs to traces when tracing context is present |
| durationMs | Listener processing duration |

Not every field needs to appear in every log line. Choose fields that support querying the flow and avoid logging entire event payloads.

### 5.2. Publisher and Listener Logging Examples

Publisher:

```java
log.info("event.published eventId={} eventType={} module={}",
        event.eventId(),
        event.getClass().getSimpleName(),
        "ordering");
```

Listener:

```java
long startedAt = System.nanoTime();
log.info("event.processing.started eventId={} eventType={} module={} listener={}",
        event.eventId(),
        event.getClass().getSimpleName(),
        "inventory",
        "InventoryManagement.on");

try {
    reserve(event.orderId());
    long durationMs = (System.nanoTime() - startedAt) / 1_000_000;
    log.info("event.processing.completed eventId={} module={} durationMs={}",
            event.eventId(), "inventory", durationMs);
} catch (RuntimeException exception) {
    log.error("event.processing.failed eventId={} module={}",
            event.eventId(), "inventory", exception);
    throw exception;
}
```

System.nanoTime() is suitable for measuring elapsed duration within the same JVM; do not subtract wall-clock timestamps to measure execution time because system clocks can jump. When standardized durations are needed for observability, prefer Micrometer Observation/Timer or spans rather than computing timings manually in every listener.

The event.published log should be interpreted as the publisher having emitted the event into Spring's event mechanism. For transactional events, this log line does not yet prove the transaction committed or that listeners completed.

### 5.3. Do Not Log Entire Payloads

Events may contain emails, phone numbers, addresses, payment details, or customer data. Logging full payloads can:

- Expose personal data/secrets in logging systems.
- Increase storage volume and ingestion costs.
- Slow down queries and obscure real errors.
- Complicate compliance with data retention and access policies.

Log only the fields needed for diagnosis. Use event IDs or approved reference IDs to look up authoritative business data in systems with proper access control.

## 6. Correlation ID and MDC in Spring Boot

### 6.1. Spring Boot Integration with Micrometer Tracing

When an application uses **Micrometer Tracing**, Spring Boot automatically puts **traceId** and **spanId** into **MDC** to build correlation IDs in logs. Example:

```text
[803B448A0489F84084905D3093480352-3425F23BB2432450]
INFO  [ordering] order.accepted eventId=evt-101
```

The values above are illustrative. The default correlation ID is built from MDC traceId and spanId. When logs include these IDs, you can:

1. Find all log lines sharing the same trace.
2. Open the corresponding trace in the tracing backend.
3. Inspect each module's spans to see timing and execution relationships.
4. Cross-reference the publication registry when a listener fails.

If Micrometer Tracing is absent or there is no active span, the correlation ID may be blank. Logs are still written normally.

### 6.2. Customizing the Correlation Format

Example application.yml with Logback:

```yaml
logging:
  pattern:
    correlation: "[%X{traceId:-},%X{spanId:-}] "
```

Spring Boot also allows renaming MDC keys via:

```yaml
management:
  tracing:
    mdc:
      trace-id-key: traceId
      span-id-key: spanId
```

Only rename keys if required for log ingestion compatibility. If changed, custom correlation patterns must reference the matching key names.

### 6.3. Synchronous Logs and MDC

In a synchronous event flow, the listener runs on the same thread by default. The publisher's MDC/ThreadLocal therefore usually remains present in the listener. This lets publisher and listener logs share the same trace ID, though span ID can differ if a child span/observation is created.

Do not assume every log line must share the same spanId; sharing a trace ID represents trace-level correlation, while span ID identifies individual operations.

## 7. Why Can Asynchronous Logs Lose Their Correlation ID?

MDC and many tracing contexts rely on ThreadLocal. When a listener is dispatched to a thread pool:

- The thread executing the listener may differ from the publisher's thread.
- ThreadLocal is not automatically copied to that thread.
- MDC may be empty or hold a previous task's context if wrappers do not restore it properly.
- The listener's trace/span may become disconnected from the original trace.

This is why async logs sometimes lack correlation IDs even when publisher logs have complete IDs.

```mermaid
sequenceDiagram
    participant P as Publisher thread
    participant E as Executor
    participant L as Listener thread
    P->>P: MDC traceId=A
    P->>E: Submit event task
    Note over E,L: Different thread, independent ThreadLocal
    E->>L: Run listener
    alt Without propagation
        L->>L: Empty MDC or stale context
        L->>L: Log missing correlation ID
    else With context propagation
        E->>L: Restore context A
        L->>L: Log has traceId=A
    end
```

## 8. Propagating Logging/Tracing Context Across Executors

### 8.1. Using ContextPropagatingTaskDecorator

Spring Framework provides **ContextPropagatingTaskDecorator** to capture context when a task is submitted and restore it while the task runs. Configuration example:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncConfiguration {

    @Bean
    TaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
```

What must be verified is **which executor @Async actually uses**. If the application has an AsyncConfigurer, a separate executor, or multiple task executors configured, the decorator must be attached in the right place. Declaring a TaskDecorator bean alone does not guarantee every executor uses it automatically.

### 8.2. Spring Boot 4 Configuration

Spring Boot 4 provides a property for the auto-configured task executor:

```yaml
spring:
  task:
    execution:
      propagate-context: true
```

This property enables context propagation for task executions through Spring Boot's auto-configured executor. If the application creates its own executor or uses custom async configuration, confirm whether propagation applies to that executor; you can attach ContextPropagatingTaskDecorator directly.

**Version note:** do not copy this property into Spring Boot 3.5 without checking that version's reference docs. On the 3.5 line, you can configure the decorator directly on ThreadPoolTaskExecutor.

### 8.3. With @ApplicationModuleListener

**@ApplicationModuleListener** includes **@Async** but has no dedicated executor qualifier attribute. The executor is selected via Spring's async mechanism, such as AsyncConfigurer or the matching default executor in the application context. Therefore:

1. Identify which executor the async infrastructure selects.
2. Set ContextPropagatingTaskDecorator on that executor, or enable the appropriate Boot property if using the auto-configured executor.
3. Trigger an event inside a traced request.
4. Verify listener logs share the same traceId as the publisher.
5. Verify the subsequent task does not inherit leaked MDC from the previous task.

Propagation preserves **observability context**; it does not transfer the publisher's transaction to the listener. @ApplicationModuleListener still runs in its own transaction per the annotation's semantics.

## 9. Example Structured Logging Configuration

When logs are shipped to a centralized system, structured logging makes it easy to filter by event, module, listener, and outcome. Spring Boot supports structured logging in versions that provide this feature.

Example enabling Logstash JSON format for the console:

```yaml
logging:
  structured:
    format:
      console: logstash
```

Different Spring Boot versions may support different structured logging formats and customizations. When JSON logs are needed, consult the logging documentation for your application's exact version.

An illustrative JSON record:

```json
{
  "@timestamp": "2026-11-27T10:20:30.125Z",
  "level": "INFO",
  "logger_name": "com.example.shop.inventory.InventoryManagement",
  "message": "event.processing.completed",
  "eventId": "evt-101",
  "eventType": "OrderPlaced",
  "module": "inventory",
  "listener": "InventoryManagement.on",
  "traceId": "803B448A0489F84084905D3093480352",
  "durationMs": 18
}
```

This illustrates a target structure, not guaranteed identical output across every logging backend. When using structured logging customizers or key-value logging, verify field names in actual logs.

## 10. Logging Rules for Synchronous and Asynchronous Events

| Rule | Synchronous Flow | Asynchronous Flow |
| --- | --- | --- |
| Logging published events | Log at publisher after creating event | Log at publisher; do not call it listener completed |
| Logging listener start/end | Readable in call-flow order | Explicitly log started and completed with event ID |
| Error logging | May bubble up to publisher | Log stack trace in listener then rethrow exception |
| Correlation | MDC usually remains on same thread | Requires context propagation across executor |
| Log line order | Usually linear | May interleave; rely on timestamps and IDs |
| Confirming completion | Can rely on listener return in sync flow | Rely on listener result/publication status |
| Recovery | Follows transaction/call flow | Use Event Publication Registry and retry policy |

Principles applying to both:

- Use a stable eventId from publisher through listener.
- Log event type and module for cross-module search.
- Do not log full payloads or sensitive data.
- Use WARN for recoverable situations needing attention; ERROR for genuinely failed executions.
- Avoid logging the same stack trace at multiple layers unless adding new context.
- Never log completed before listener business logic and transaction have actually finished.
- Never use application logs as the sole proof that a publication was persisted or a listener committed.

## 11. Testing Synchronous and Asynchronous Logs

### 11.1. Testing Synchronous Listeners

With @EventListener, you can publish an event and verify the listener ran before the publish method resumed. Use a test appender or spy to check messages:

```text
order.accepted
inventory.event-received
inventory.event-handled
order.publish-returned
```

This order matches a standard synchronous listener. If the listener uses @TransactionalEventListener, account for the transaction phase such as AFTER_COMMIT.

### 11.2. Testing Asynchronous Listeners

With @ApplicationModuleListener, do not assert log order against a rigid list. Instead:

1. Publish the event inside a committing transaction.
2. Wait for the listener to finish using CountDownLatch, BlockingQueue, or Awaitility with a timeout.
3. Assert publisher logs contain eventId.
4. Assert listener started and completed logs contain the same eventId.
5. If tracing is enabled, assert traceId propagated per configuration.
6. If the listener fails, assert a failed log is written and the exception is thrown so the publication registry observes it.

Do not use Thread.sleep() to guess when the listener finished. Waiting on a completion signal makes tests far more reliable.

### 11.3. Testing Against Context Leaks Across a Thread Pool

Run two tasks sequentially on the same executor:

- Task A has trace ID A.
- Task B has trace ID B.

Verify Task B's logs have trace ID B and do not carry trace ID A. This is a critical check because thread pools reuse worker threads.

## 12. Common Pitfalls

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Listener log appears before publish-returned log | Listener runs async and executor starts the task very quickly | Do not rely on log order; correlate by event ID and trace ID |
| Listener log lacks trace ID | Executor does not propagate context or missing tracing handler | Check ContextPropagatingTaskDecorator, Boot property, and tracer |
| Listener log has trace ID but trace tree lacks span | Logging context propagated, but span instrumentation/exporter misconfigured | Check Micrometer Tracing, module instrumentation, and exporter |
| Publisher logged published but listener failed | Successful publish does not mean listener completed | Check listener logs and Event Publication Registry |
| Listener threw error but registry reports completed | Code caught and swallowed exception, listener returned normally | Log the error then rethrow so the registry marks it failed |
| No listener logs at all | Listener never triggered, transaction never committed, or async executor failed | Check event type, transaction phase, listener bean, and executor |
| @TransactionalEventListener does not run without a transaction | By default the listener requires a transaction | Publish inside a transaction or consider fallbackExecution if semantics allow |
| New task's MDC carries old task's trace ID | Context scope not restored/cleared properly | Check decorator and test thread reuse |
| Logs contain excessive event data | Logging full payloads in every module | Log only IDs and essential metadata; enforce data protection policy |
| Duplicate identical stack traces in logs | Publisher, listener, and top layer all log the same exception | Log the stack trace at one layer; add concise context at others |
| Completed logged but data not committed | Logged before transaction ended or wrong phase used | Place log after the proper business step and rely on publication status |

## 13. Self-Check Exercises

**Exercise 1.** A synchronous @EventListener handles an event. The publisher logs before publish, the listener logs handled, and the publisher logs after publish. What is the expected order?

**Hint:** before publish → handled → after publish, because by default the listener runs immediately during dispatch on the same thread.

**Exercise 2.** The listener is switched to @ApplicationModuleListener. Can you guarantee the handled log always appears after after publish?

**Hint:** No. The listener runs asynchronously after the matching transaction phase; logs may interleave depending on executor scheduling.

**Exercise 3.** Publisher logs have a traceId, but async listener logs do not. What should you inspect?

**Hint:** The actual executor, ContextPropagatingTaskDecorator, the Boot property for your version, and tracing integration. Running on the same thread is not required; what matters is capturing/restoring context properly.

**Exercise 4.** A listener logs failed and catches the exception without rethrowing. Will the registry know the listener failed?

**Hint:** Not necessarily. If the listener returns normally, the interceptor may mark the publication completed. Rethrow the exception after logging so the framework detects the failure.

**Exercise 5.** The order.publish-returned log appears. Can you conclude inventory committed its stock reservation?

**Hint:** Not for an asynchronous listener. Check publication completion or authoritative business state in the inventory module.

## 14. Summary

Logs in synchronous and asynchronous flows reflect two distinct execution models:

- **Synchronous event:** the listener typically runs immediately on the publisher thread; logs follow call-flow order and exceptions can directly impact the publisher.
- **Asynchronous event:** the listener runs on an executor, usually after transaction commit with @ApplicationModuleListener; logs may interleave and the publisher does not wait for listener completion.
- **Correlation:** eventId links logs belonging to the same publication; Micrometer Tracing provides traceId/spanId in MDC when tracing is enabled.
- **Context propagation:** the executor must be properly configured to preserve MDC/tracing context across thread switches.
- **Reliability:** application logs aid investigation; the Event Publication Registry stores publication state and supports recovery; traces show the execution journey.

When combining these mechanisms properly, development teams can follow events across ordering, inventory, and notification, clearly tell whether a listener started or finished, and link logs to module spans without relying on log line order.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): synchronous event publication, asynchronous transactional listeners, and the Event Publication Registry.
- [Spring Modulith — ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html): @Async, @TransactionalEventListener, REQUIRES_NEW meta-annotations, and registry recommendations.
- [Spring Framework — Observability Support, Application Events](https://docs.spring.io/spring-framework/reference/integration/observability.html): default synchronous event listeners and context propagation across threads.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): TaskExecutor, @Async, and TaskDecorator.
- [Spring Boot — Tracing, Logging Correlation IDs](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): traceId, spanId, MDC, and logging.pattern.correlation.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging levels, structured logging, and JSON customization.
- [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties.html): spring.task.execution.propagate-context.
