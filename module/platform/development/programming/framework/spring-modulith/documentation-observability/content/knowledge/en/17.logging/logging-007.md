# Adding Module Identifiers to Logs in a Controlled Manner

## 1. Why Should Logs Know Which Module Is Executing?

In a Spring Boot application using **Spring Modulith**, multiple application modules such as `orders`, `inventory`, `payments`, and `notifications` run inside a single service. A typical log line shows the timestamp, level, logger, and message, which is sometimes not enough to tell **which module is responsible for that operation**.

For example, when handling an order request, the application might log:

```text
INFO  OrderService - Order accepted
INFO  InventoryService - Stock reserved
WARN  NotificationService - Email provider timeout
```

The logger name hints at the logging class, but when searching a centralized log platform, operations teams often want to filter by a **stable module ID**: `orders`, `inventory`, or `notifications`. Adding a module identifier to logs bridges information across logs, traces, the module graph, and Actuator metadata.

The goal of this lesson is to inject the module identifier into logs scoped to the **application module's execution**, manage MDC lifecycle properly, handle nested modules and async flows, and control what data is recorded. In `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, this complements generating module boundary documentation and observing interactions with module spans, event metrics, and tracing.

## 2. Distinguishing Module Identifier, Logger Name, and Trace Attributes

These three kinds of information have different meanings:

| Field | Example | Answers the Question |
| --- | --- | --- |
| **Logger name** | `com.example.shop.orders.OrderService` | Which class/package emitted the log? |
| **Module identifier** | `orders` | Which application module is executing? |
| **Trace ID** | `4bf92f...` | Which trace journey does the log belong to? |
| **Span ID** | `00f067...` | Within which specific span was the log written? |
| **Operation / span name** | `orders.place-order` | What operation is being executed? |

Logger names are usually class-based. Module identifiers are determined by Spring Modulith from the **module model**; they reflect architectural boundaries. Trace ID and span ID are produced by tracing to link journeys and operations. A single log line can carry all three groups of information simultaneously.

Structured log example:

```text
timestamp=2026-11-27T10:15:20.123+07:00
level=INFO
service=shop-app
moduleId=orders
traceId=4bf92f3577b34da6a3ce929d0e0e4736
spanId=00f067aa0ba902b7
logger=com.example.shop.orders.OrderService
message=Order accepted
```

In this lesson, the chosen MDC field name is **`moduleId`**. This is an application-conventional log field name; the standard tag on Spring Modulith module entry spans remains `module.identifier`. You may choose `module.identifier` as the MDC key if your log platform handles dots well, provided appenders, parsers, and dashboards stay consistent.

## 3. Where Does Spring Modulith Provide Module Identity?

Spring Modulith Observability instruments Spring components belonging to an **application module's API**. When a supported module entry point is invoked, the framework creates a Micrometer observation/span with these tags:

| Tag on Module Entry Span | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the module |
| `module.name` | Display name of the module |
| `module.invocation-type` | Module invocation type, e.g., `bean` or `event listener` |
| `module.method` | Method being executed |

Module information can also be cross-checked against `ApplicationModules` and the `GET /actuator/modulith` endpoint of the running application.

**A module tag on a span does not automatically mean it is in MDC.** Tracing handlers can place trace ID/span ID into MDC; to guarantee `moduleId` appears on logs, the application needs a dedicated logging integration, such as an `ObservationHandler<ModulithContext>` that sets MDC when the module observation opens its scope and restores the previous value when the scope closes.

Do not derive module IDs by slicing class names, guessing from URLs, or treating logger names as the source of truth. Those approaches break easily when packages are refactored, nested modules are used, or a component sits in a shared package. Retrieve the identifier from the context provided by Spring Modulith.

## 4. Preparing Dependencies

With Spring Modulith 2.2.x, if application code needs to reference `ModulithContext`, declare the API at compile scope and the observability infrastructure at runtime. Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-api</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Only declare directly if the application uses MDC propagation across threads. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>context-propagation</artifactId>
    </dependency>
</dependencies>
```

Starter Insight includes Spring Modulith's Actuator and observability support. The application still needs a compatible Micrometer Tracing bridge/exporter configured to export traces to a backend. If not using the starter, you can declare `spring-modulith-observability-core` at runtime alongside the required Actuator dependencies.

Examples using `org.slf4j.MDC` assume the application has an SLF4J binding, normally provided by Spring Boot starters via Logback. Manage Spring Modulith versions using a BOM compatible with Spring Boot; do not mix incompatible API/runtime versions.

## 5. Putting Module Identifiers into MDC with ObservationHandler

**MDC (Mapped Diagnostic Context)** is where the logging framework holds extra fields bound to the current thread. Logback can read these values via `%X{key}`; JSON log encoders can emit MDC fields as separate properties when configured.

We create an `ObservationHandler<ModulithContext>` to:

1. Handle only observations whose context is `ModulithContext`.
2. When a module observation opens its scope, read the identifier from `context.getModule()` and write it to MDC.
3. When the scope closes, restore the previous `moduleId` value or remove the key if none existed before.

Example `ModulithModuleMdcHandler.java`:

```java
package com.example.shop.logging;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Optional;

import org.slf4j.MDC;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.stereotype.Component;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

@Component
final class ModulithModuleMdcHandler implements ObservationHandler<ModulithContext> {

    static final String MODULE_ID_KEY = "moduleId";

    private final ThreadLocal<Deque<Optional<String>>> previousModuleIds =
        ThreadLocal.withInitial(ArrayDeque::new);

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof ModulithContext;
    }

    @Override
    public void onScopeOpened(ModulithContext context) {
        previousModuleIds.get().push(Optional.ofNullable(MDC.get(MODULE_ID_KEY)));

        String moduleId = context.getModule().getIdentifier().toString();
        MDC.put(MODULE_ID_KEY, moduleId);
    }

    @Override
    public void onScopeClosed(ModulithContext context) {
        Deque<Optional<String>> stack = previousModuleIds.get();

        if (stack.isEmpty()) {
            MDC.remove(MODULE_ID_KEY);
            previousModuleIds.remove();
            return;
        }

        Optional<String> previous = stack.pop();

        if (previous.isPresent()) {
            MDC.put(MODULE_ID_KEY, previous.get());
        } else {
            MDC.remove(MODULE_ID_KEY);
        }

        if (stack.isEmpty()) {
            previousModuleIds.remove();
        }
    }
}
```

`ModulithContext.getModule()` returns the module being observed; `getIdentifier()` returns the module's technical identifier. There is no need to parse packages or inspect class names manually.

Spring Boot automatically registers `ObservationHandler` beans with `ObservationRegistry`. Thus, annotating the class with `@Component` inside the component scan path integrates it into the registry. If using Micrometer outside Spring Boot, register the handler directly with `ObservationRegistry` per your application setup.

### 5.1. Why Must We Save and Restore the Previous MDC?

Suppose `orders` synchronously calls an `inventory` API:

```text
orders scope opens:
  MDC moduleId = orders

  inventory scope opens:
    MDC moduleId = inventory
  inventory scope closes:
    MDC moduleId = orders

orders scope closes:
  MDC moduleId is restored to its previous value or removed
```

If the handler simply called `MDC.put("moduleId", ...)` on scope open and `MDC.remove(...)` on scope close, finishing `inventory` would wipe out `orders` from the parent scope. The `ThreadLocal` stack in the example preserves previous values, supports nested module entry spans, and leaves other MDC keys untouched.

The `ThreadLocal` stack is cleaned up when empty. `onScopeOpened` and `onScopeClosed` follow scope lifecycle on the executing thread; do not hold an open scope and move it as-is to another thread. For async tasks, context must be captured/restored via a dedicated propagation mechanism.

## 6. Adding `moduleId` to the Log Format

With Spring Boot/Logback text patterns, you can add the MDC field to the correlation pattern. Example `application.yml`:

```yaml
logging:
  pattern:
    correlation: "[${spring.application.name:},%X{traceId:-},%X{spanId:-},module=%X{moduleId:-none}] "
  include-application-name: false
```

When both tracing and module observations are active, logs can look like:

```text
[shop-app,4bf92f3577b34da6a3ce929d0e0e4736,00f067aa0ba902b7,module=orders] INFO  OrderService - Order accepted
[shop-app,4bf92f3577b34da6a3ce929d0e0e4736,7c9e4f21a6b8d301,module=inventory] INFO  InventoryService - Stock reserved
```

The trace ID can remain the same across the journey, the span ID varies by operation, and the module ID reflects the module executing at the time of logging. If you only want to add the module without altering the correlation pattern, you can use `logging.pattern.level` or a corresponding Logback configuration; avoid defining the same field twice.

The `none` value in `%X{moduleId:-none}` is a fallback when logs are written outside any module entry scope, such as startup, schedulers, or infrastructure classes. Do not assign a default module to all logs just to avoid empty fields.

### 6.1. Structured Logging

If using a JSON encoder, configure the encoder to emit the MDC map or allowlist the `moduleId` field as a JSON property. Example JSON log once the encoder is configured:

```json
{
  "timestamp": "2026-11-27T10:15:20.123+07:00",
  "level": "INFO",
  "service": "shop-app",
  "moduleId": "orders",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "logger": "com.example.shop.orders.OrderService",
  "message": "Order accepted"
}
```

This is an illustrative schema, not guaranteed default JSON output for every logging encoder. Verify that your encoder outputs MDC and your log platform indexes `moduleId` with the expected data type.

## 7. Which Logs Will Have a Module ID?

The handler above attaches a module ID only when a **module observation scope** created by Spring Modulith is active. This ensures the log field reflects the executing module at instrumented module API entry points.

| Logging Location | Has `moduleId`? | Reason |
| --- | --- | --- |
| Inside a call through a module API component | Usually yes | Module entry observation scope is open |
| Inside an internal service called beneath a module entry | Possibly yes | Outer module scope is still active on the same thread |
| Inside a controller before entering a module | Usually not yet | Has not entered a module entry scope yet |
| During startup or shutdown hooks | Usually no | No module invocation context exists |
| Inside a scheduled job calling a module API | Yes during instrumented module execution | Module scope opens upon entering the module API |
| Inside an instrumented event listener | Yes when the listener runs in a module entry scope | Identifier belongs to the module owning the listener |
| Inside an async task bypassing module entry observations | Not automatically | Requires propagation or a dedicated scope by design |

Spring Modulith focuses on instrumenting Spring components belonging to an application module's API; not every internal method creates its own module entry span. However, logs in internal methods invoked inside an entry's scope can still see that scope's module ID.

Do not rely on `moduleId` as the sole evidence for where a log line originated. Logger names and trace/span context remain valuable for cross-referencing.

## 8. Module IDs in Event Listeners and Asynchronous Processing

Suppose the `orders` module publishes `OrderPlaced`, and the `notifications` module receives the event:

```mermaid
sequenceDiagram
    participant O as orders
    participant E as Event publication
    participant N as notifications
    O->>E: Publish OrderPlaced
    E-->>N: Invoke listener
    Note over N: moduleId = notifications
    N->>N: Send confirmation
```

Logs inside the listener should carry the **consumer's module ID** (`notifications`) when the listener is instrumented under a module scope. Do not copy `orders` from the producer onto every consumer log; producer and consumer are two distinct modules responsible for different stages.

When a listener runs on an executor or through a message broker, distinguish two concerns:

- **Module attribution:** which module is processing? The consumer's module entry observation can supply the module ID within the listener's scope.
- **Trace/correlation propagation:** is the consumer operation linked to the original trace or event? That depends on propagation across the executor/broker and trace policy.

Having the right module ID does not mean the trace ID is automatically linked. Conversely, propagating a trace ID does not automatically set a module ID unless a module observation scope and handler are present.

## 9. Propagating MDC Across Executors Using Micrometer Context Propagation

MDC relies on thread-local storage. If a task is submitted to another thread, the `moduleId` value in MDC does not automatically move to the worker thread. When logs inside the task need to retain context from the submitting site, you can use Micrometer Context Propagation with `Slf4jThreadLocalAccessor` and `ContextPropagatingTaskDecorator`.

Register an accessor for just the `moduleId` key:

```java
package com.example.shop.logging;

import io.micrometer.context.ContextRegistry;
import io.micrometer.context.integration.Slf4jThreadLocalAccessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MdcPropagationConfiguration {

    @Bean
    Slf4jThreadLocalAccessor moduleIdMdcAccessor() {
        var accessor = new Slf4jThreadLocalAccessor("moduleId");
        ContextRegistry.getInstance().registerThreadLocalAccessor(accessor);
        return accessor;
    }
}
```

Attach `ContextPropagatingTaskDecorator` to the executor:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncExecutorConfiguration {

    @Bean(name = "applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("shop-async-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

The task must actually execute on `applicationTaskExecutor` for the decorator to take effect. `ContextPropagatingTaskDecorator` has been available since Spring Framework 6.1; use a compatible Spring Boot/Spring Framework version. `Slf4jThreadLocalAccessor` can copy the entire MDC or only specified keys; the example selects `moduleId` alone to narrow scope.

**Note on accessor conflicts:** if a tracing bridge or the application already registered another accessor managing MDC, do not register an additional accessor covering the same key or the entire MDC without understanding how they interact. Micrometer documentation recommends avoiding multiple accessors interacting with MDC concurrently. Inspect the registry and propagate only necessary keys; trace ID/span ID should remain managed by the existing tracing integration.

### 9.1. A New Module Scope on the Worker Overrides with the Right Module

If a task is submitted from `orders` while the worker executes an `inventory` API, MDC `moduleId` might be captured as `orders` before the task starts. When the worker enters `inventory`'s module entry scope, the handler will:

1. Save `orders` as the previous MDC value on the worker.
2. Set `moduleId=inventory` while the module scope is active.
3. When the scope closes, restore the previous value via the stack mechanism.

As a result, logs in `inventory` reflect the executing module, while subsequent logs outside that scope can revert to the propagated context. If a background task belongs to no module scope, retaining `orders` from the submission point may be misleading; decide whether to propagate the source module or clear the field before running the task. Never mistake the source module for the target module.

## 10. Cardinality and Cost of Module IDs in Logs

Module IDs generally have a small, much more stable value set than request IDs or user IDs. Still, log volume and indexing costs depend on your backend, schema, and log organization.

| Field | Include in Logs? | Use as a Metric Tag? |
| --- | --- | --- |
| `moduleId` | Yes, if helpful for filtering and investigation | Usually low cardinality, but monitor module count |
| `traceId` | Possible, for correlation | No; nearly every trace has a unique value |
| `spanId` | Possible, for fine-grained correlation | No; every span has its own ID |
| `orderId` | Possible in controlled logs under data policy | No; high cardinality |
| `customerEmail` | Avoid logging without clear need and basis | No |
| `module.method` | Possible if method-level investigation is needed | Consider carefully; methods/overloads/refactors grow values |

Do not turn every MDC field into metric labels. `moduleId` can be helpful for log search; `traceId`, `spanId`, and `orderId` are per-execution tracing data and are unsuitable as labels on standard counters/timers.

If an application uses dynamic module IDs or modules generated per tenant, re-evaluate cardinality. Spring Modulith module IDs normally represent code structure, not tenant IDs.

## 11. Controlling Sensitive Data

Logs are commonly shipped to centralized systems with separate retention and access permissions. Therefore, log only the module ID and necessary metadata:

- Never put passwords, access tokens, cookies, session secrets, or authorization header contents into MDC.
- Never use MDC to store entire request/response bodies.
- Never log emails, phone numbers, addresses, or payment details without clear need and policy approval.
- Never propagate raw security context to background tasks just for logging; determine service identity and permissions by business requirements.
- Obtain module IDs from the module model; never accept arbitrary `moduleId` values from untrusted HTTP headers or messages.
- Restrict log read access and retention according to operational/data requirements.

MDC is solely a place to attach logging metadata; it is not a secure vault, does not validate values, and does not grant permissions.

## 12. Cross-Referencing Logs with Traces and the Module Graph

When logs contain `moduleId`, you can search by module and link to traces:

```text
Log query:
  service = shop-app
  moduleId = inventory
  traceId = 4bf92f3577b34da6a3ce929d0e0e4736
```

Then open the trace with the same trace ID and inspect spans carrying:

```text
module.identifier = inventory
module.name = Inventory
module.invocation-type = bean
```

Also cross-check `GET /actuator/modulith` to confirm `inventory` is a technical module ID in the running application build. The module graph/`ApplicationModules.verify()` checks static structure and dependencies; logs/traces reflect recorded runtime activity.

Not every log line needs a module ID. Logs from web filters before module entry, startup, infrastructure, schedulers, or third-party libraries may fall outside any module scope. Missing `moduleId` in those places does not mean module instrumentation is broken.

## 13. Testing the Handler and MDC Cleanup

At minimum, test the following scenarios in your test suite:

| Scenario | Expected Result |
| --- | --- |
| Entering module `orders` | MDC contains `moduleId=orders` inside scope |
| Nested call to module `inventory` | Inside child scope it is `inventory` |
| Returning from `inventory` to `orders` | MDC restores `orders` |
| Exiting `orders` | Previous value is restored or key is removed |
| Initial MDC holds a different module ID | Original value is preserved after scope closes |
| Logic throws an exception | Scope still closes and MDC is restored |
| Two tasks sharing a thread pool | No module ID leaks from the first task to the next |
| Asynchronous listener | Module ID reflects the listener's owning module within handling scope |

For example, unit-testing the stack logic can assert `MDC.get("moduleId")` before, during, and after a module observation. When integration-testing Spring Modulith, invoke a module API Spring bean via the Spring context so aspects/observations fire; calling methods directly on a manually instantiated object bypasses proxies/instrumentation.

### 13.1. Sample Logs with Nested Module Scopes

```text
INFO  moduleId=orders        OrderService - Starting checkout
INFO  moduleId=inventory     InventoryService - Reserving stock
INFO  moduleId=orders        OrderService - Stock reservation returned
INFO  moduleId=none          Application - Request processing finished
```

This illustrates expected output if the final log occurs outside any module scope and the fallback is configured as `none`. If a parent module scope or another request-level module context remains active, the restored value will differ accordingly.

## 14. Common Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Span has `module.identifier` but logs lack `moduleId` | MDC-writing handler not registered or log pattern does not read MDC | Check the ObservationHandler bean and `%X{moduleId}` |
| Every log has `moduleId=orders` | Handler only puts without restoring, or background tasks retain stale MDC | Restore previous values, clean up scopes, and test thread pools |
| Logs inside `inventory` still show `orders` | Target module scope not created, or source MDC context propagated to task | Check module API instrumentation and worker module scope |
| Logs outside module scopes show `none` | Expected behavior | Keep the fallback to distinguish logs outside module scopes |
| Async logs lose `moduleId` | MDC does not propagate across threads automatically | Use Context Propagation and the right executor if key propagation is needed |
| `traceId` present but `moduleId` missing | Tracing MDC works, custom module handler inactive or log out of scope | Inspect the two mechanisms separately |
| Handler is never invoked | Bean outside component scan or a different ObservationRegistry is used | Check Spring context and registry |
| Nested module wipes out parent module | Previous MDC value not saved before writing child module | Use a stack and restore in `onScopeClosed` |
| MDC field missing in JSON | Encoder does not serialize MDC | Configure the encoder / allowlist MDC fields |
| Module ID does not match Actuator | Different build, module detection, or display name used instead of identifier | Compare `getIdentifier()` with technical keys in Actuator |
| Module ID spoofed from request | Value read from header instead of module context | Read the ID only from `ModulithContext` |

## 15. Hands-On Exercise: Attaching Module IDs to Logs Across Three Modules

**Context:** `shop-app` has `orders`, `inventory`, and `notifications`. When a customer places an order, `orders` synchronously calls `inventory` and publishes an event for `notifications` to handle.

| Step | Action | Completion Criteria |
| --- | --- | --- |
| 1 | Enable Spring Modulith observability and Micrometer Tracing | Module entry spans appear in traces under traffic |
| 2 | Register `ModulithModuleMdcHandler` | Handler supports `ModulithContext` only |
| 3 | Add `moduleId` to the logging pattern | Logs display module ID when scopes open |
| 4 | Call the `orders` API | Logs inside the module show `moduleId=orders` |
| 5 | Call the `inventory` API from `orders` | Logs in the child scope show `moduleId=inventory`, then restore `orders` |
| 6 | Publish `OrderPlaced` to the `notifications` listener | Logs in the listener show the consumer's module ID |
| 7 | Test with an async executor | No MDC leakage across tasks |
| 8 | Inspect JSON logs or text patterns | Module ID, trace ID, and span ID present when tracing is active |
| 9 | Cross-reference traces and `/actuator/modulith` | Module ID in logs matches span and technical module ID |
| 10 | Check logs outside module scopes | No fake module assigned to startup/infrastructure logs |

### 15.1. Self-Check Questions

1. **Where does Spring Modulith place `module.identifier` under default instrumentation?** On the module entry span; getting a corresponding field in logs requires separate MDC or structured logging integration.
2. **Why use `ModulithContext.getModule().getIdentifier()`?** Because it is the module's technical identifier recognized by Spring Modulith.
3. **Why must the handler implement both `onScopeOpened` and `onScopeClosed`?** To bound the module ID to the execution lifecycle and prevent leaking into other scopes/tasks.
4. **Why is a stack of previous MDC values needed?** So that when a child module completes, the parent module is restored accurately.
5. **Does the module ID automatically propagate across an executor?** No; MDC is thread-local. Context Propagation and a configured executor are required if you want that metadata carried across threads.
6. **Should logs inside an event listener carry the producer's or consumer's ID?** The module owning the executing listener, i.e., the consumer.
7. **Should `traceId` or `orderId` be added as metric tags?** No; these are high-cardinality values better suited for log/trace correlation under data governance policies.
8. **Is a log lacking a module ID during startup an error?** Not necessarily; startup normally executes outside any module entry observation scope.

## 16. Key Takeaways

To add module identifiers to logs in a controlled way, read the ID from **`ModulithContext`** at the module entry observation, put it into **MDC while the scope is open**, and restore or remove the value when the scope closes. `ObservationHandler<ModulithContext>` is a clean integration point; Spring Boot automatically registers handler beans with `ObservationRegistry`.

Keep module IDs distinct from logger names, span names, and trace IDs. Use a stable MDC key such as `moduleId`, configure Logback/JSON encoders to emit it, handle nested scopes by saving previous values, and use Micrometer Context Propagation when MDC genuinely needs to cross executors. Event listeners should carry the consuming module's ID; do not copy producer labels onto consumers.

Log only necessary metadata, and never place tokens or personal data into MDC. Cross-reference module IDs in logs with `module.identifier` on spans and technical module IDs from Actuator; use the module graph alongside `ApplicationModules.verify()` to verify static structure. Combining these techniques lets you filter logs by module while preserving trace correlation and clean context lifecycles.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans and tags `module.identifier`, `module.name`, `module.method`, `module.invocation-type`.
- [Spring Modulith — `ModulithContext` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): retrieving module context from an observation.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): automatic registration of `ObservationHandler` beans and Micrometer Observation.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging patterns and correlation IDs.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): `ObservationHandler` lifecycle, scope open/close, and context.
- [Micrometer Context Propagation — `Slf4jThreadLocalAccessor`](https://javadoc.io/static/io.micrometer/context-propagation/1.2.1/io/micrometer/context/integration/Slf4jThreadLocalAccessor.html): propagating MDC across thread boundaries and selecting keys to copy.
- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html): capturing/restoring context across ThreadLocal, Reactor Context, and executors.
