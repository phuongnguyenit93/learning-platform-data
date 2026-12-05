# Observing Interactions Between Modules Within the Same Application

A Spring Boot application can be organized into multiple **application modules** while still being deployed as a single process. For example, the `orders` module handles orders, `inventory` manages stock, and `notifications` sends notifications. Modules interact through bean calls, application events, and controlled shared data. Looking only at HTTP logs or application-wide CPU charts makes it hard to tell which modules a request traverses and whether actual dependencies match the intended architecture.

**Spring Modulith Documentation & Observability** addresses this problem with two complementary sources of evidence:

- **Structural documentation:** identifies application modules, their API boundaries, and dependencies between them; generates a module graph or module canvas to show how the architecture **can** interact.
- **Runtime observability:** uses Spring Boot Actuator, Micrometer Observation, metrics, and tracing to show **which calls actually occur**, the time spent in each segment, where errors originate, and how context is propagated during asynchronous processing.

This lesson belongs to the **Multiple Modules** chapter and focuses on observing interactions **between modules within the same Spring Boot application**. It does not require splitting the application into microservices, although several tracing techniques also apply when the system calls external services.

## 1. Distinguishing Module Boundaries, Dependency Relationships, and Execution Flows

In the common default model of Spring Modulith, packages directly beneath the package containing the `@SpringBootApplication` class are recognized as application modules. For example:

```text
com.acme.shop
├── ShopApplication.java
├── orders/
│   ├── OrderService.java
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderRepositoryAdapter.java
├── inventory/
│   ├── InventoryOperations.java
│   └── internal/
│       └── InventoryService.java
└── notifications/
    └── internal/
        └── OrderNotificationListener.java
```

In this example, `orders`, `inventory`, and `notifications` are three modules. Types placed in a module's **base package** can serve as the module's public API in the default model; implementations under `internal` should be treated as internal details. Spring Modulith also supports other ways of declaring boundaries and named interfaces: you must refer to the project's actual configuration when reading the graph.

Three concepts need to be distinguished:

| Concept | Meaning | Appropriate tool/evidence |
| --- | --- | --- |
| Module boundary | Which parts are owned and exposed by which module | Analyzing application modules and internal access rules |
| Static dependency | Module A references types/beans/APIs of module B | `ApplicationModules`, architecture verification, module graph |
| Runtime interaction | In a specific request, which components were called, how long they took, and whether errors occurred | Observation, trace/span, metrics, correlated logs |

**A static dependency is not evidence that a call occurred.** `orders` may be permitted to call `inventory`, yet not every request checks inventory. Conversely, a trace showing `orders → inventory` only tells you that this flow **occurred during an observed run**; it does not prove every processing branch or every possible dependency in the application.

## 2. Three Forms of Interaction Between Modules

### 2.1. Synchronous Calls via Public API

Suppose `orders` needs to reserve stock before confirming an order. Instead of directly injecting `inventory.internal.InventoryService`, the `orders` module calls a public interface:

```java
// File in the base package of the inventory module.
package com.acme.shop.inventory;

import java.util.UUID;

public interface InventoryOperations {
    void reserve(UUID productId, int quantity);
}
```

The implementation lives inside the `inventory` module:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.InventoryOperations;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class InventoryService implements InventoryOperations {
    @Override
    public void reserve(UUID productId, int quantity) {
        // Check and reserve stock according to real business rules.
        // May throw a business exception if inventory is insufficient.
    }
}
```

The `orders` side only knows the API of `inventory`:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.InventoryOperations;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final InventoryOperations inventory;

    public OrderService(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public void placeOrder(UUID productId, int quantity) {
        inventory.reserve(productId, quantity);
        // Save the order after processing the required business rules.
    }
}
```

The call above is an **in-JVM Java method call**. Spring Modulith describes application boundaries; by itself, it does not turn this call into HTTP or RPC. Therefore, when inspecting traces, module spans should be understood as execution segments within the same process rather than assuming additional network latency.

### 2.2. Interaction via Application Events

After completing a business action, `orders` can publish `OrderPlaced` for `notifications` to handle:

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

```java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {
    @EventListener
    void on(OrderPlaced event) {
        // Record the request to send a notification.
    }
}
```

With a standard `@EventListener`, the listener runs **synchronously on the event-publishing thread** by default unless asynchronous execution is configured. You must not assume that every event in Spring Modulith implies a message broker or background job. If `@ApplicationModuleListener`, `@TransactionalEventListener`, or `@Async` is used, you should explicitly note the transaction boundary, execution timing, and corresponding executor because they directly affect traces and error semantics.

### 2.3. Asynchronous Interaction and Work Continuation

In asynchronous processing, a request can finish before the notification task completes. A single HTTP trace does not necessarily encompass the entire business lifecycle. The system needs ways to observe **events published**, **handlers started**, **handler success/failure**, and **work still pending or needing retries**, depending on the infrastructure used.

| Interaction type | When the caller completes | What should be measured |
| --- | --- | --- |
| Synchronous method call | After the method returns/throws | Call duration, source/target module, errors |
| Synchronous `@EventListener` | After synchronous listeners finish | Processing time of each listener and impact on the origin request |
| Asynchronous listener | Possibly before the listener finishes | Events published/received, wait time, processing time, errors/retries |
| Persisted event publication | Depends on publication recording time and listener completion time | Pending, completed, retried publications; transaction status |

Do not treat the fact that an event was **published** as proof that the listener's business processing has **completed**. If using Spring Modulith's Event Publication Registry, track publication states via the application's own persistence configuration and retry handling; the library helps track publications but does not replace an automatic end-to-end guarantee across every listener type and failure mode.

## 3. Generating a Module Graph to Know the Intended Architecture

Before analyzing traces, you need a **static module map**. Spring Modulith provides `ApplicationModules` to analyze structure and verify module constraints.

Example check in a test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void modulesFollowTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the architectural rules supported by Spring Modulith, such as ensuring one module does not access internal APIs of another module and that no forbidden dependency cycles exist. You should inspect the verification output along with any declared `allowedDependencies` or named interfaces to understand specifically why an edge in the graph is valid.

To generate structural documentation, add the Spring Modulith documentation module to the test scope according to the matching BOM/version, then use `Documenter`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void writeModuleGraph() {
        var modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml();
    }
}
```

The generated documents represent **static dependency relationships**. API method names, output formats, and output locations should be checked against the Spring Modulith version in use; some versions also support a module canvas or additional representations. Generated documentation should be stored alongside the build or published in internal docs for easy comparison later.

The following diagram illustrates the concept of a static graph:

```mermaid
flowchart LR
    O["orders"] -->|"InventoryOperations"| I["inventory"]
    N["notifications"] -->|"OrderPlaced (event type)"| O
```

In the graph, the edge `orders → inventory` comes from a synchronous API reference. `notifications → orders` can exist because the listener depends on the `OrderPlaced` **event type** from the `orders` module. The *runtime event flow* typically goes in the direction `orders → notifications`, which differs from the direction of the **Java type dependency**. This is a common source of confusion when comparing architecture docs with traces.

**The goal of this step** is to have a clear list of modules, public APIs, allowed dependencies, and forbidden edges. If the static architecture is already flawed, fix boundaries/APIs before using tracing to optimize calls.

## 4. Enabling Observability for Spring Modulith

To observe runtime interactions, the Spring Boot application needs **Observation/tracing** infrastructure and Spring Modulith's observability integration. In a compatible Spring Boot 3.x / Spring Modulith ecosystem, an illustrative Maven configuration looks like this:

```xml
<dependencies>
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
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

The dependencies above are **an example for an OpenTelemetry-based stack**. Use the appropriate Spring Boot and Spring Modulith BOMs to manage versions; do not mix incompatible releases manually. If choosing Brave instead of OpenTelemetry, use the corresponding bridge and a single matching trace export path, avoiding accidentally configuring two tracing bridges side by side. Adding the starter alone does not guarantee that a collector is running, spans are being sampled, or the exporter is sending data successfully.

Example `application.yml` for a hands-on environment with an OTLP/HTTP collector:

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
        include: health,info,metrics
```

The collector address, property names, and exporter depend on the Spring Boot version and deployment environment. A sampling rate of `1.0` is only suitable for controlled testing traffic; in production, set a sampling policy based on cost, SLOs, and investigation needs. Do not expose sensitive management endpoints to the public network just for observability.

Component responsibilities:

| Component | Role |
| --- | --- |
| Spring Modulith observability | Identifies module context to add observations for supported interactions between modules |
| Micrometer Observation | Models observed work and attaches low/high-cardinality information |
| Micrometer Tracing + bridge | Creates and links spans/traces via the chosen tracing backend |
| Actuator | Exposes operational info, health, and metrics endpoints when enabled/exposed |
| Tracing collector/backend | Receives and displays span trees, enabling filtering by service, trace ID, timing, and errors |
| Metrics registry/dashboard | Stores statistics on counts, latency, error rates, and resources; supports trend alerting |

Spring Modulith can create observations when a Spring component belonging to one module is called **from another module** through supported integration points. Do not assume every Java method gets its own span: direct calls via `new`, self-invocation within the same bean, intra-module calls, or code running outside the Spring container are not necessarily instrumented automatically. Whether a span exists also depends on proxies, versions, and tracing configuration.

## 5. Reading a Trace Across Multiple Modules

Consider the user flow for placing an order:

1. The HTTP controller receives `POST /orders`.
2. `orders.OrderService` calls the public API `inventory.InventoryOperations.reserve(...)`.
3. `orders` saves the order and publishes `OrderPlaced`.
4. `notifications` handles the event to send a notification.

Logical flow diagram:

```mermaid
sequenceDiagram
    actor U as User
    participant C as OrdersController
    participant O as orders
    participant I as inventory
    participant E as Spring Event Publisher
    participant N as notifications
    U->>C: POST /orders
    C->>O: placeOrder(...)
    O->>I: reserve(...)
    I-->>O: reserved / exception
    O->>E: publish OrderPlaced
    E-->>N: on(OrderPlaced)
    N-->>E: processing completed
    O-->>C: order placement result
    C-->>U: HTTP response
```

The diagram above assumes a **synchronous** listener for illustration. If the listener runs asynchronously or after transaction commit, the timeline positions and span relationships will differ.

A trace can be read in the following hierarchical form (span names are illustrative only):

```text
Trace abc123
└── HTTP POST /orders
    └── orders: placeOrder
        ├── inventory: reserve
        └── event: OrderPlaced
            └── notifications: on(OrderPlaced)
```

In a real tracing backend, verify the presence of each span rather than treating the diagram as guaranteed framework output. Some components only create separate spans when manually instrumented; an async listener may continue under a different trace context if propagation is not configured.

### Questions a Good Trace Should Answer

- **Which modules were traversed?** Are `orders`, `inventory`, and `notifications` observable within a specific request?
- **Which call took the most time?** Was the time spent in `inventory.reserve`, the notification listener, or another dependency?
- **Where did the error start?** Was an out-of-stock error thrown by the `inventory` module, or caused by faulty handling in `orders`?
- **Is any step missing?** The controller logged receiving the request, yet no event handler appears; was the event never published, blocked by a transaction, not yet executed, or dropped by trace sampling?
- **Are there unexpected module relationships?** Runtime shows a call that differs from the module graph; inspect the code path and instrumentation before concluding an architecture violation.

Do not evaluate performance by summing the durations of all child spans: many spans are nested, so summing them **double-counts** the time of the same execution segment. When hunting bottlenecks, examine the critical path, each span's self-time, and actual wait times, and compare against the root request latency.

## 6. How Do Metrics Differ from Traces?

A **trace** tells the story of a single sampled request. **Metrics** reveal trends across thousands or millions of requests. An observable system needs both.

| Operational question | Metric / data type | Analysis tip |
| --- | --- | --- |
| Which module is called most often? | Call count by source/target module and operation | Identify modules with high operational coupling |
| Did latency increase when `orders` calls `inventory`? | p50/p95/p99 histograms, call counts, and error rates | Compare before/after deploy; distinguish average latency from tail latency |
| Is the `OrderPlaced` event being processed slowly? | Counts of event publish/start/complete/fail, processing duration, lag if measurable | Separate event receipt from handler completion |
| Which module is failing? | Exception rate, business outcome status, retries | Do not treat every exception as a system error; classify properly |
| Are traces breaking across async boundaries? | Ratio of spans with valid parent/correlation, log context | Check propagation on executors and event paths |
| Is the application overloaded? | CPU, heap, GC, thread pools, queues, database pools | Distinguish module-specific bugs from shared infrastructure bottlenecks |

Do not assume that **specific metric names exist out of the box for every module/event** across all Spring Modulith versions. Use `/actuator/metrics` or the corresponding exporter configuration to verify which meters are actually registered. If you want complete event "publish/start/complete/fail" measurements, you may need business-level instrumentation or additional registry configuration. Metric names, tags, and cardinality levels should be designed before building dashboards.

Example of manually attaching a low-cardinality tag to an application-owned business observation:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class CheckoutProbe {
    private final ObservationRegistry registry;

    public CheckoutProbe(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void measure(Runnable task) {
        Observation.createNotStarted("checkout.place", registry)
            .lowCardinalityKeyValue("module", "orders")
            .observe(task);
    }
}
```

This example measures **one business operation** outside automatic module instrumentation. When adding custom observations, avoid double-counting or reusing the same meter name with different semantics. Only use tags with a bounded, small set of values for metrics, such as `module=orders|inventory` and `outcome=success|failure`. Never put `orderId`, emails, tokens, SOAP payloads, or arbitrary UUIDs into low-cardinality tags: they cause time-series cardinality explosions. When correlation is needed in traces, use trace IDs, protected logs, or high-cardinality metadata in accordance with data policies.

## 7. Propagating Context Across Asynchronous Processing

Tracing context is typically bound to the **current execution thread**. When work moves from an HTTP thread to an `@Async` executor or a downstream consumer, the trace ID, current span, and baggage can be lost unless context propagation is properly configured.

Example:

```text
HTTP thread
  traceId = abc123
  orders.placeOrder()
      |
      +-- submit task --> executor thread
                          notifications.send()
                          traceId = ? 
```

As a result, the tracing backend may display two disconnected traces even though they belong to the same business flow. That makes it very hard to determine why a notification was slow or failed.

In applications using Spring Framework 6.1+ and a compatible Micrometer Context Propagation library, you can configure `ContextPropagatingTaskDecorator` on the designated executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncTracingConfiguration {

    @Bean("moduleTaskExecutor")
    ThreadPoolTaskExecutor moduleTaskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This example configures **one specific executor**. For it to take effect, the handler or `@Async("moduleTaskExecutor")` must actually use that executor; declaring a bean while runtime runs on another executor will not propagate context as intended. With older Spring versions or systems using RabbitMQ/Kafka, you must select a propagation mechanism suited to each executor or message transport. For tasks running after the request context has ended, continuation may be represented as a new span or span link depending on the library; do not try to keep the parent span open indefinitely just to stay in the same trace tree.

When working with events, consider:

1. **Publishing timing:** events may be published inside a transaction; an AFTER_COMMIT listener will not run immediately at publish time like a synchronous listener.
2. **Executor selection:** listeners using `@Async`, `@ApplicationModuleListener`, or framework mechanisms may run on different executors; inspect the configuration.
3. **Context at handoff time:** the snapshot/capture must be taken where the work is submitted to carry the correct trace/correlation.
4. **Security and personal data:** propagate only values that are genuinely needed; never automatically put credentials or every thread-local attribute into baggage.
5. **Retries:** a retry attempt can be a new attempt/span; store a correlation ID or event ID to group them into the same business journey without distorting timing relationships.

Context propagation helps connect execution trails; it **does not guarantee** that the handler succeeds or that the transaction commits. Event reliability must be verified separately through logging, persistence, publication status, and retry policies.

## 8. Verifying Architecture by Cross-Checking the Graph and Traces

Use the module graph as the **static expectation**, then build a comparison table against runtime observations:

| Expected flow | Module graph | Runtime trace / metrics | Conclusion to draw |
| --- | --- | --- | --- |
| `orders → inventory` via API | Valid dependency edge exists | Span/call present on order placement requests | Matches expected synchronous flow |
| `orders` publishes `OrderPlaced` | Public event type; notification depends on event type | Publication and handler appear when trigger condition is met | Verify the event was processed, not merely published |
| `notifications` processes asynchronously | Static dependency may not indicate thread | Connected trace or correlated event ID present | Check executor and context propagation |
| `orders` touches `inventory.internal` | Architecture check should detect forbidden internal access | May still execute at runtime if unchecked | Refactor dependency to public API; traces do not replace `verify()` |
| Request has no module spans | Graph may still be valid | Insufficient observational data | Check sampling/instrumentation before claiming the flow never ran |

An application can have a **valid graph yet inefficient runtime interactions**: for instance, a loop calling `orders → inventory` hundreds of times for a single batch. Conversely, a clean trace does not prove a module has no forbidden dependency on an unexecuted code branch. Therefore, the two sources of evidence complement each other.

### Step-by-Step Cross-Check Procedure

1. Run `ApplicationModules.of(...).verify()` in tests and generate the module graph from the exact commit being deployed.
2. Pick a use case with deterministic inputs, such as placing an order with two items, and write down the expected modules to be called.
3. Enable tracing/exporter and inspect a root HTTP trace for its trace ID, duration, and outcome.
4. Filter spans by trace ID; confirm that the `orders → inventory` interaction appears when stock reservation occurs.
5. If events are involved, observe publishing and handling separately; for async flows, verify correlation and completion.
6. Compare the module graph against actual runtime paths, record discrepancies, and draw conclusions only after ruling out sampling, missing instrumentation, and untriggered code paths.
7. Repeat with an out-of-stock error, a handler exception, and a success path to cover hard-to-spot branches.

## 9. Diagnosing Common Scenarios

### 9.1. HTTP Span Exists Without Module Spans

Possibilities to check:

- The Spring Modulith observability starter was not added, or versions of Spring Boot, Spring Modulith, and Micrometer are incompatible.
- Modules are detected differently than expected; re-verify packages, the module graph, and application module declarations.
- Calls happen via `new` or self-invocation rather than through supported instrumented interception/bean boundaries.
- The tracing bridge/exporter is not active, the collector is not receiving data, or sampling dropped the trace.
- You are only viewing application-wide HTTP metrics without enabling module-level components, or expecting every method to produce a span even when the framework does not auto-instrument at that granularity.

Check actuator health/metrics, startup logs, and the tracing backend. You can temporarily raise sampling in a test environment, send a deterministic request, and check whether the trace ID flows from the HTTP span into module spans.

### 9.2. Module Processing Time Increases After Adding a Listener

First determine whether the listener runs synchronously or asynchronously. If `@EventListener` is synchronous, the listener can prolong response time because it executes on the event-publishing thread. If the listener runs after commit or on a separate executor, HTTP latency may be lower while the end-to-end latency of the notification business flow **does not decrease**. Measure both **request latency** and **time from event to completion**; do not optimize only one metric.

### 9.3. Traces Break Across Asynchronous Boundaries

Check the executor actually being used, the task decorator, the tracer/context propagation library, and how context is captured/restored. If passing through a broker, configure propagation for message headers and consumers using a compatible mechanism. Also log event/correlation IDs for analysis when traces are sampled out or when an event is retried later.

### 9.4. A Module Becomes a Bottleneck

A module receiving many incoming calls is not necessarily a design flaw: it may be an intentionally shared API. Examine:

- **Call count and fan-out:** how many `inventory` accesses does a single order placement trigger?
- **Latency distribution:** do p95/p99 call latencies rise under high concurrency?
- **Errors and retries:** are attempt counts climbing and amplifying traffic?
- **Shared resources:** are thread, database connection, cache, or heap bottlenecks affecting multiple modules simultaneously?
- **Architectural boundaries:** should batch operations be grouped through a public API instead of many individual calls, while still honoring the contract?

Only after gathering data should you decide to adjust the API, event model, or business processing.

## 10. Protecting Observability Data and Keeping Costs Reasonable

Tracing and metrics also carry operational overhead: recording observations, creating spans, transmitting data to collectors, storing, and querying. When adding module-level observability:

- Choose **sampling** suited to real traffic and storage capacity; keep metrics collection stable so trends are not lost when traces are sampled.
- Use metric tags with small, bounded value sets such as module, normalized operation, and outcome. Avoid request paths containing IDs or operation names built from user input.
- Limit logging of request/event payloads. Do not place passwords, access tokens, card details, XML/SOAP bodies, or personal data into span attributes just for debugging.
- Manage access control for Actuator endpoints, dashboards, and trace storage; set appropriate retention policies.
- Mask sensitive details in exception messages where needed while keeping correlation usable for investigations.
- Measure observability overhead when increasing sampling or adding custom instrumentation so it does not cause uncontrolled latency impact.

Having a dashboard does not mean the system is fully observable. You must know **which paths are instrumented**, **which paths are sampled**, and **which components lack automatic metrics**.

## 11. Hands-On Exercise: Observing a Flow Across Three Modules

### Requirements

Build or use a Spring Boot application containing `orders`, `inventory`, and `notifications` with the following criteria:

1. `orders` calls the public API `InventoryOperations` to reserve stock when placing an order.
2. On success, `orders` publishes `OrderPlaced`; `notifications` has a corresponding listener.
3. Include at least one error path: insufficient inventory or a notification listener failure.
4. Generate the module graph, enable observability, and collect traces/logs/metrics sufficient to evaluate both success and failure paths.

### Execution

**Step 1 — Verify structure.** Run the test `ApplicationModules.of(ShopApplication.class).verify()`. Generate the module graph with `Documenter` and document the static edges. If `orders` is found importing `inventory.internal`, refactor the code to use only the public API before measuring.

**Step 2 — Enable observability.** Declare the Spring Modulith observability starter, Actuator, tracing bridge, and a compatible exporter. Connect a trace backend and verify the exporter actually receives spans. In a lab environment, you can enable 100% sampling for a short test window.

**Step 3 — Observe the synchronous flow.** Send a valid order placement request; locate the root trace and the `orders → inventory` call. Record end-to-end duration, time spent in `inventory`, result status, and log correlation.

**Step 4 — Observe events.** Record counts of events published, started, completed, and failed. If the listener is synchronous, explain its relationship to HTTP response latency. If switched to async, verify the executor along with trace context propagation and measure the time from publish to completion.

**Step 5 — Test error branches.** Intentionally trigger an out-of-stock condition or a controlled notification failure. Identify which module threw the exception first, whether it was translated into a business error, whether the event was published, and whether the handler retried.

**Step 6 — Compare.** Place the module graph, trace, and metrics table side by side; describe one static relationship **confirmed** by runtime, one static relationship **not executed** in the test case, and one point lacking enough data to conclude.

### Result Report Template

| Item | Evidence to provide | Status |
| --- | --- | --- |
| Architecture check | `verify()` result and module graph from the same commit | Not measured |
| Synchronous `orders → inventory` | Trace ID, span/call duration, business outcome | Not measured |
| `OrderPlaced` processing | Publish/start/complete/fail counts and processing latency | Not measured |
| Context propagation | Correlation between HTTP request and async listener | Not measured |
| Error handling | Exception/fault evidence, retries, or outcome | Not measured |
| Observability overhead | Request latency metrics, CPU/overhead if measured | Not measured |

Cells marked **Not measured** are placeholders for actual measurements, not assumed results. Include the sampling configuration, library versions, sanitized sample traces, and a description of the executed code path so others can reproduce the findings.

### Completion Criteria

Learners can explain why the **module graph** shows architectural dependency relationships whereas **traces/metrics** show actual runtime interactions; identify a synchronous call between two modules, trace an event, and recognize context loss when crossing threads; and prove that the observed interactions do not violate verified module boundaries.

When module documentation, Actuator, event metrics, tracing, and context propagation are used together, development teams can **verify modular architecture while the system is running**: seeing where interactions occur, locating slowdowns and errors, and spotting discrepancies between the intended design and actual execution paths inside the same Spring Boot application.
