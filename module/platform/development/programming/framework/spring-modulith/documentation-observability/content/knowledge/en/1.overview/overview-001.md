# What Is Spring Modulith Documentation Observability?

## 1. The Big Picture

**Spring Modulith Documentation & Observability** is the set of Spring Modulith capabilities that helps a *modular monolith* Spring Boot application answer two complementary questions:

1. **How is the architecture designed?** Which *application modules* exist in the application, what interfaces does each module expose, and how does it depend on other modules?
2. **How does the architecture actually behave at runtime?** Which modules does a request pass through, how are events published and processed, which operations are slow or failing, and does trace context remain intact across asynchronous steps?

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** topic, we combine the **module graph**, architecture documentation generated from source code, **Spring Boot Actuator**, **Micrometer metrics/observations**, **distributed tracing**, and **context propagation** to verify module boundaries both at development time and while the application is running.

An important distinction: **documentation describes structure**, **verification checks dependency rules**, and **observability provides evidence of runtime behavior**. No single tool replaces all three on its own.

| Capability | Question Answered | Typical Output |
| --- | --- | --- |
| Module model / module graph | Which modules exist, and where do dependency edges point? | Module model and relationship diagram |
| Documentation | How can we share the architecture currently in the code? | PlantUML diagrams and generated module documentation |
| Verification | Are there cycles or invalid boundary accesses? | Architecture test pass/fail result |
| Actuator | How does the running application recognize its modules? | Module metadata via management endpoints |
| Observability / tracing | Which calls cross module boundaries, and where is latency occurring? | Observations, spans, and traces |
| Event monitoring | Are events processed successfully, failing, or still pending? | Logs, metrics, and publication status if configured |
| Context propagation | Can asynchronous tasks be correlated into the same processing journey? | Trace context / MDC propagated across a suitable executor |

## 2. Application Modules in a Modular Monolith

A *modular monolith* is deployed as a single application, while its source code is organized into parts with clear responsibilities. Spring Modulith analyzes package structure and beans to infer the module model. By common convention, direct subpackages under the application's root package are treated as application modules.

Example e-commerce application:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java          # API visible to other modules
│   ├── OrderPlaced.java           # Public event
│   └── internal
│       └── OrderRepository.java   # Internal implementation details
├── inventory
│   ├── InventoryService.java
│   └── internal
│       └── StockRepository.java
└── notifications
    ├── NotificationService.java
    └── internal
        └── MailSenderAdapter.java
```

Under the default boundaries, types located directly in a module's root package can belong to the module's API surface; deeply nested packages are generally considered internal. You can declare additional *named interfaces* and dependency rules when needed. However, **Java's `public` visibility does not mean accessing an internal class is appropriate at the module level**.

Example business flow:

```mermaid
flowchart LR
    Client[HTTP client] --> Orders[orders]
    Orders -->|OrderPlaced event| Inventory[inventory]
    Orders -->|OrderPlaced event| Notifications[notifications]
```

In this diagram, `orders` publishes the `OrderPlaced` event and the other two modules subscribe to handle it. The arrows represent business collaboration; implementing this with events avoids calling directly into another module's internal details. You should not assume that publishing an event guarantees reliable delivery, or that listeners always execute on the same thread and within the same transaction: that depends on the listener type and configuration.

## 3. Documentation: Generating an Architecture Map from Code

Instead of drawing diagrams manually and letting documentation drift out of date, Spring Modulith provides `ApplicationModules` to collect the model and `Documenter` to generate documentation. A simple approach is to add a test to the project:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleArchitectureDocumentationTests {

    @Test
    void verifyAndDocumentModules() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in the root package `com.example.shop`. You need to declare the `org.springframework.modulith:spring-modulith-docs` dependency in test scope, alongside the Spring Modulith dependencies required by the project. Manage versions with a BOM or dependency setup compatible with the Spring Boot version in use.

The two steps in the test serve two distinct purposes:

- `modules.verify()` checks for architectural violations that Spring Modulith can detect, such as dependency cycles and accesses that violate module boundary rules.
- `new Documenter(modules).writeDocumentation()` outputs documentation based on the analyzed model; common outputs include PlantUML module diagrams and module descriptions, depending on the version and `Documenter` options.

You can run this test in CI, archive the generated documentation as a build artifact, and use it in code reviews. If you want to render PNG/SVG images from PlantUML, the project needs a corresponding diagram rendering step; `writeDocumentation()` should not be assumed to generate every image format on its own.

### 3.1. How to Read a Module Graph

Read the graph using three questions:

1. **Do the nodes reflect well-bounded responsibilities?** For example, the `orders` module owns the order lifecycle rather than handling all inventory logic.
2. **Are the dependency edges reasonable?** If `inventory` depends back on `orders.internal`, investigate where an API boundary is being bypassed.
3. **Are there any cycles?** If `orders -> inventory -> orders`, it becomes very hard to change, test, or extract modules independently.

The graph is derived from the dependencies Spring Modulith can analyze; it is not a sequence diagram showing every runtime call. An architectural edge does not tell you how long a call takes, and runtime traces do not replace code-level dependency cycle checks.

### 3.2. When Is Supplemental Documentation Needed?

Generated diagrams should be accompanied by explanations maintained by the development team: which data each module owns, which fields an event contract contains, what side effects a listener performs, idempotency requirements, and operational constraints. These domain details usually cannot be fully inferred from class and package relationships alone.

## 4. Verifying Architecture with Tests

An effective architectural feedback loop consists of:

```mermaid
flowchart TD
    Code[Code change] --> Model[ApplicationModules.of]
    Model --> Verify{modules.verify passes?}
    Verify -->|No| Fix[Fix dependencies or boundaries]
    Fix --> Code
    Verify -->|Yes| Docs[Generate module graph and documentation]
    Docs --> Runtime[Deploy application to runtime environment]
    Runtime --> Observe[Measure metrics / traces / events]
    Observe --> Review[Review behavior and architecture]
```

If `verify()` fails, fix the root cause—for instance, by moving the public contract into the module's API package or shifting the interaction to an event. Do not work around it by arbitrarily opening up access between modules. For business flows with strong consistency constraints, carefully evaluate transaction boundaries and execution order instead of assuming every interaction can be made asynchronous.

## 5. Actuator: Inspecting Module Metadata at Runtime

Spring Boot Actuator provides endpoints for monitoring and operations. Spring Modulith's Actuator component adds information about the module model so operators can see the structure the running application recognized at startup.

The relevant dependencies are typically:

```xml
<!-- Module metadata via Spring Boot Actuator -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Example exposure configuration in a development environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

In versions that expose the `modulith` endpoint ID, you can check the discovery endpoint `/actuator` and then access `/actuator/modulith`. **Always verify the endpoint ID, base path, and configuration properties against the library version you are running**; do not treat illustrative configuration as guaranteed across all versions.

The endpoint helps cross-check the active modules and relationships recognized by the framework, but **it does not display request history or replace distributed tracing**. In production, restrict exposure and apply appropriate authentication/authorization or a management network; architectural metadata should not necessarily be exposed publicly on the Internet.

## 6. Observability: Measuring Calls Across Module Boundaries

Spring Modulith integrates with the **Micrometer Observation** ecosystem to observe interactions at module boundaries. When properly configured, entering observable module components can create observations; a tracing bridge turns those observations into spans and links them to the current trace.

Understand three foundational concepts:

| Concept | Purpose | How It Is Used in Analysis |
| --- | --- | --- |
| **Metric** | Aggregates measurements over time, such as request count, errors, and latency | Used for dashboards, SLOs, and alerts |
| **Observation** | Standard API for recording an operation, including name, tags, and timing | Connects instrumentation to metrics and tracing |
| **Trace / Span** | A trace represents a journey; a span represents an operation within that journey | Pinpoints modules and steps causing latency or errors |

Illustrative trace diagram:

```text
Trace: checkout HTTP request
└── HTTP POST /orders
    └── orders: place order
        ├── persist order
        └── publish OrderPlaced
            ├── inventory: reserve stock       [async, if context is propagated]
            └── notifications: send confirmation [async, if context is propagated]
```

The diagram above shows the **desired** behavior. If an asynchronous listener does not receive the trace context, the system may start a separate trace instead of creating a child span under the original trace. For events processed after commit or reprocessed after a long delay, a *span link* or correlation ID is often more meaningful than a direct parent–child relationship.

### 6.1. Dependencies and the Observability Pipeline

A common setup includes Spring Modulith's observability library along with Micrometer/Spring Boot components as needed:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-observability</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<!-- Example: choosing OpenTelemetry as the tracing bridge -->
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
```

If you want to export traces to a specific backend, you need to add the appropriate exporter/transport for your stack and version (such as OTLP) and configure the endpoint. Adding only the bridge **does not mean** traces will automatically appear in Jaeger, Tempo, or any given backend. You also need to check the sampling rate, network pipeline, and enabled observability settings of the respective libraries.

Example observation flow:

```mermaid
flowchart LR
    Boundary[Module entry point] --> Observation[Micrometer Observation]
    Observation --> Metrics[Metrics backend]
    Observation --> Bridge[Tracing bridge]
    Bridge --> Exporter[OTLP / exporter]
    Exporter --> Traces[Trace backend]
```

Depending on the version and instrumentation, not every internal method automatically gets a span. You should verify in your actual application that critical operations emit observations/spans with the expected names and tags. If you want to measure a specific business method that is not automatically instrumented, you can use `@Observed` or `ObservationRegistry` according to the appropriate Micrometer mechanism.

### 6.2. Reading Traces to Detect Architectural Drift

Suppose a checkout trace shows `orders` directly calling a data-management method inside `inventory.internal`. Compare that against the module graph and public API: if the code actually crosses boundaries, `modules.verify()` must serve as the primary guardrail; traces clarify usage frequency and runtime cost.

A long trace spending most of its time in `notifications` might suggest offloading email delivery to asynchronous processing. Before making that change, however, evaluate consistency requirements, retry behavior, and user experience. **Tracing aids diagnosis; by itself, it does not prove an architecture is right or wrong**.

## 7. Monitoring Domain Events and Event Publications

Events enable modules to communicate through business contracts. For example, the `orders` module publishes an immutable event:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) { }
```

In the order service:

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final ApplicationEventPublisher events;

    OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    void placeOrder(UUID orderId) {
        // Persist the order within the current transaction.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

And a listener in another module:

```java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReserveStockOnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Reserve stock; should support repeated processing by orderId.
    }
}
```

`@ApplicationModuleListener` supports Spring Modulith's transactional and asynchronous event listener model; verify actual execution timing, executor, and transaction policy for the version you use. The example only illustrates the roles and cannot run standalone without the order persistence and stock reservation implementations.

### 7.1. Which Metrics Matter?

For each critical event type, design measurements for the following metrics (using metrics built into your stack where available, or custom instrumentation otherwise):

| Metric | Question to Answer | Suggested Action |
| --- | --- | --- |
| Events published | Is event volume spiking unexpectedly? | Compare against business traffic |
| Listener successes | What is the processing success rate? | Watch for drops in success rate |
| Listener failures | Are there recurring or persistent errors? | Investigate exceptions and retries |
| Processing latency | How long does it take from receipt to completion? | Analyze bottlenecks |
| Pending publications | Are there events not yet completely processed? | Review the registry, retries, and backlog age |

**Do not assume** every metric in the table above is automatically generated by Spring Modulith under the exact same name. Metric names and automatic instrumentation depend on integration modules, framework version, and observability configuration. For custom metrics, use low-cardinality tags such as `event_type`, `listener`, and `outcome`; do not attach `orderId` or `userId` directly as metric tags, as that causes cardinality explosion.

### 7.2. Event Publication Registry and Reliability

Spring Modulith includes an **event publication registry** mechanism and corresponding persistence modules to track publications to transactional listeners. When the appropriate persistence integration is configured, the application can record publications that still need completion, supporting monitoring and retry strategies. Keep these distinctions clear:

- **An event being published** does not guarantee that all listeners have processed it successfully.
- **A listener succeeding** does not guarantee that external side effects, such as sending an email via a third-party service, completed exactly once.
- **Having a registry** does not automatically solve retries, idempotency, and exactly-once semantics across out-of-process systems.

Therefore, store correlation keys, prepare safe repeated-processing handling, measure backlog age, and define retry procedures according to business requirements. Do not surface incomplete events on an operational dashboard as errors without understanding the system's valid processing window.

## 8. Context Propagation: Preserving Traces Across Async Threads

In synchronous execution, trace/span information is typically carried in the current thread's context. When switching to `@Async`, an `Executor`, a thread pool, or callbacks, **ThreadLocal context may not follow the task**. As a result, listener logs may lose `traceId`, and new spans will not attach to the start of the request.

Micrometer Context Propagation and Spring's `TaskDecorator` mechanism support copying and restoring context across executor boundaries. With Spring Framework versions that provide `ContextPropagatingTaskDecorator`, an illustrative configuration is:

```java
import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncTracingConfiguration {

    @Bean(name = "taskExecutor")
    Executor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

The example above only helps if **the listener actually uses that executor** and your Spring Framework version supports this class; if the project already has its own executor or context propagation mechanism, configure it at the exact handoff point. For delayed listeners, events received from a broker, or retries after the original request has ended, design appropriate correlation or trace links rather than trying to keep the active span open.

You should verify this with an actual request:

1. Record the `traceId` in the HTTP handler or the `orders` service.
2. Trigger `OrderPlaced` and inspect logs/spans in `inventory`.
3. Cross-check correlation across points and confirm the executor actually propagates context.
4. Repeat for cases where the listener throws an exception, retries, or executes with a delay.

Fields like `traceId` and `spanId` belong in logs and traces, while sensitive data or raw event payloads should not be written indiscriminately into tags or logs.

## 9. End-to-End Lab: From Architecture to Runtime

The goal is to prove that a Spring Boot system comprising `orders`, `inventory`, and `notifications` has clear boundaries and sufficient telemetry for runtime monitoring.

| Step | Action | Completion Criteria |
| --- | --- | --- |
| 1. Design packages | Separate modules; place `OrderPlaced` in the public API of `orders` | Other modules do not import `orders.internal` |
| 2. Verify modules | Run the `ApplicationModules.of(...).verify()` test | No violations or cycles reported under active rules |
| 3. Generate docs | Call `Documenter.writeDocumentation()`; inspect the graph | Nodes and edges match the intended design |
| 4. Inspect metadata | Enable Actuator and the supported Modulith endpoint | Running application modules are visible |
| 5. Wire metrics/traces | Configure observability, tracing bridge, and suitable exporter | Data is emitted for an actual order placement |
| 6. Publish/handle events | `orders` publishes `OrderPlaced`; `inventory` and `notifications` handle it | Successes, failures, and required latencies are observable |
| 7. Verify async | Use an executor with context propagation when needed | Producer logs/traces correlate with listener logs/traces |
| 8. Inject controlled errors | Force a listener failure in a test environment | Errors, publication states, and retry behavior are observable |

After running the lab, cross-check **three sources of evidence**: verification results, generated module graph documentation, and runtime telemetry. For example, a module missing from traces might simply not have been triggered in the test scenario or might lack instrumentation, rather than not existing. Conversely, a valid graph does not guarantee every event is processed successfully.

## 10. Common Pitfalls and How to Isolate Them

| Symptom | What to Check First |
| --- | --- |
| `modules.verify()` reports a cycle | Inspect dependency edges between packages/modules; check reverse access via types or beans |
| Diagram differs from expected team structure | Check root package location, module conventions, named interfaces, and module model configuration |
| Module endpoint returns `404` | Verify the Modulith Actuator artifact, exposure settings, endpoint ID, and base path in the current version |
| Endpoint returns `401/403` | Check Spring Security and management endpoint access permissions |
| No spans/traces appear | Check instrumentation, tracing bridge, exporter, collector endpoint, and sampling |
| Listener span is not linked to the root trace | Verify whether the listener runs asynchronously, which executor is used, propagation/correlation, and retry mechanism |
| Event published but business work incomplete | Check listener exceptions, transactions, publication status, retries, and idempotency |
| Metrics explode in time-series count | Check whether tags contain per-request, per-order, or per-user IDs |

In particular, **do not treat a `200 OK` HTTP response status as proof that all asynchronous listeners completed successfully**. HTTP responses, transactions, event publication, and listener execution complete at different points in time.

## 11. Key Principles to Remember

- **The module graph is a structural map**: it reveals boundaries and dependencies at build/test time.
- **`modules.verify()` is an architectural guardrail**: it catches many clear violations before merge, though only within the scope of rules and dependencies the tool can analyze.
- **Actuator is an operational window**: it exposes metadata of the running application; secure the endpoints in real deployments.
- **Metrics and tracing are runtime evidence**: they reveal processing cost, execution paths, and errors at instrumented points; they do not prove every interaction is observed.
- **Events require lifecycle management and idempotency**: publication, delivery, completion, and side effects are distinct steps.
- **Context propagation must be verified across async boundaries**: a single business request can span multiple threads, transactions, and execution times.

By combining these capabilities, Spring Modulith helps development teams maintain a *modular monolith* that is easy to understand, testable, and diagnosable in production before ever considering splitting into independent services.
