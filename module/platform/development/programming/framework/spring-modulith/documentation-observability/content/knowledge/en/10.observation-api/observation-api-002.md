# ObservationRegistry and Observation Lifecycle

> **Chapter:** Observation API  
> **Context:** Spring Modulith adds the ability to observe application module boundaries in a Spring Boot application. The Micrometer Observation API provides the foundational components to describe, manage, and extend the observation of interactions between modules. This lesson focuses on `ObservationRegistry` and the lifecycle of an `Observation`, while connecting them to the module graph, Actuator, event metrics, and tracing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what role `ObservationRegistry` plays and how it differs from `Tracer`, `MeterRegistry`, and a trace exporter.
2. Accurately describe the sequence `createNotStarted() → start() → openScope() → error()/event() → close() → stop()`.
3. Write a manual observation in Java, ensuring the scope is closed and the observation is stopped even when a method throws an exception.
4. Distinguish observation name, contextual name, low-cardinality, and high-cardinality key values; know how to assign safe tags for events and application modules.
5. Predict the parent-child relationship of spans generated from observations during synchronous module calls and asynchronous tasks.
6. Combine manual observations with Spring Modulith's automatic instrumentation without double-measuring or drawing false conclusions from the module graph.

## 1. Where Does the Observation API Sit in the Observability Architecture?

Spring Modulith treats business packages/modules as **application modules** with clear boundaries. At runtime, Spring Modulith's module observability can measure supported **module entry points**, such as calls to beans belonging to a module API and event listeners. This information can flow through the Micrometer Observation API to record duration, status, metadata, and tracing linkage.

Conceptual flow:

```mermaid
flowchart LR
    A["Spring Modulith<br/>module entry instrumentation"] --> B["Micrometer Observation<br/>ObservationRegistry"]
    M["Manual observation<br/>in business code"] --> B
    B --> H["ObservationHandler<br/>and convention/filter"]
    H --> X["MeterRegistry<br/>metrics"]
    H --> T["Micrometer Tracing<br/>OTel/Brave bridge"]
    T --> E["Trace exporter / reporter"]
    E --> R["Collector / Trace backend"]
```

Different components have distinct responsibilities:

| Component | Responsibility | Does Not Directly Guarantee |
| --- | --- | --- |
| `Observation` | Describes and records the lifecycle of a specific operation | That a span is always stored in the tracing backend |
| `ObservationRegistry` | Holds configuration, context, and handlers participating in observation processing | Storing metrics/traces itself or sending data over the network |
| `ObservationHandler` | Receives callbacks when an observation starts, errors, emits an event, opens/closes scope, or stops | That all handlers produce both metrics and spans |
| `MeterRegistry` | Manages and exports meters such as timers and counters | Describing trace parent-child relationships on its own |
| `Micrometer Tracing` + bridge | Creates/links tracing spans according to the current context | That event listeners always share the publisher's trace |
| `Spring Modulith` | Identifies modules and instrumented interaction points | That every Java method has an observation |

Therefore, being able to inject `ObservationRegistry` is a prerequisite for using the Observation API, **not proof that traces are successfully exported**. You still need the appropriate handlers, tracer bridge, exporter, sampling, and backend.

### 1.1. How Do Observations, Spans, and Metrics Differ?

For example, the `orders` module calls the `pricing` module to calculate an order's price:

- **Observation:** records the `orders.quote` operation with start, stop, and metadata.
- **Span:** if tracing is wired up, an activity interval with `traceId`, `spanId`, `parentSpanId`, and duration.
- **Metric:** if a metrics handler is present, a timer may be created for the observation name and low-cardinality tags.
- **Module graph:** describes the `orders → pricing` dependency; this is static architectural information, not a runtime execution.

A single observation can feed data to multiple handlers. Never add up the number of observations, spans, and metrics and treat them as independent executions.

## 2. What Is ObservationRegistry?

`io.micrometer.observation.ObservationRegistry` is the registration and coordination point for observation. The application uses a properly configured registry, then creates observations from it:

```java
Observation observation = Observation.createNotStarted(
        "shop.orders.checkout",
        observationRegistry
);
```

This call only creates a **not-yet-started** observation. It does not mean the operation has run, nor has it created a span exported to a backend.

The registry deals with:

1. **`ObservationHandler` instances:** decide what to do when receiving callbacks for an observation.
2. **Observation conventions:** customize naming conventions and key values of observations when appropriate.
3. **Observation predicates/filters:** allow selecting or enriching data depending on registry configuration.
4. **Current observation:** allows retrieving the observation currently in scope on the execution thread.

In a Spring Boot application with appropriate Micrometer Observation and Actuator auto-configuration, `ObservationRegistry` is typically registered as a Spring bean and can be injected via constructor. If the application does not enable the relevant auto-configuration, you must configure the registry/handlers yourself. Avoid accidentally creating multiple separate registries, because a manually created registry does not carry the handlers Spring Boot configured on the primary registry.

### 2.1. Why Shouldn't Each Service Create Its Own Registry?

Suppose the application has a Boot-configured `ObservationRegistry` with a tracing handler. If a class calls `ObservationRegistry.create()` and uses that new registry, observations in that class may **lack the tracing/metrics handlers of the main registry**.

Inject the application's registry instead:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class QuoteWorkflow {

    private final ObservationRegistry observationRegistry;

    public QuoteWorkflow(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }
}
```

When writing unit tests isolated from Spring Boot, you can use a registry suited to the test goal; however, real tracing verification tests should run with a configuration close to the application environment to ensure handlers and exporters are active.

## 3. Lifecycle of an Observation

A manual observation typically goes through these steps:

```mermaid
flowchart TD
    A["createNotStarted(name, registry)<br/>NEW / not started"] --> B["start()<br/>Notify onStart"]
    B --> C["openScope()<br/>Set current observation"]
    C --> D["Execute business logic"]
    D --> E{"Error occurred?"}
    E -->|Yes| F["error(exception)<br/>Record exception"]
    E -->|No| G["Record key values/events<br/>if needed"]
    F --> H["Scope.close()<br/>Restore previous scope"]
    G --> H
    H --> I["stop()<br/>Notify onStop"]
```

The diagram depicts the standard approach to using the API. In practice, events/key values can be added at various points before `stop()`, and `openScope()` may be unnecessary if you do not need to set the observation as the current context.

### 3.1. Creation: `createNotStarted()`

```java
Observation observation = Observation.createNotStarted(
        "shop.orders.place",
        registry
);
```

This phase primarily sets up the name, registry, and context. Metadata can be added before calling `start()`:

```java
Observation observation = Observation
        .createNotStarted("shop.orders.place", registry)
        .contextualName("place order")
        .lowCardinalityKeyValue("operation", "place-order");
```

**Observation names** should be stable, short, business-meaningful, and free of per-request variable IDs. The contextual name typically serves span presentation; the final meter name depends on the actual handler/convention.

### 3.2. Starting: `start()`

```java
observation.start();
```

A started observation notifies matching handlers via `onStart`. Handlers can prepare timing or create a span when configured. `start()` **is not automatically equivalent** to placing the observation into the current scope; that is why understanding the next step matters.

### 3.3. Opening Scope: `openScope()`

```java
try (Observation.Scope scope = observation.openScope()) {
    // The current observation can be used by inner operations.
}
```

Scope records the current observation in the appropriate execution context so nested child observations/instrumentation can associate with it. When the scope closes, the previous context is restored. In Java, `try-with-resources` ensures the scope closes even when an error occurs.

**Two distinct operations:** `start()` defines the measurement lifecycle, while `openScope()` defines *when* the observation is the current context. Keeping a scope open too long can cause out-of-scope operations to attach under the wrong parent context.

### 3.4. Events and Errors During Measurement

Within the operation, you can record:

```java
observation.event(Observation.Event.of("order.validated"));
```

And when an exception occurs:

```java
observation.error(exception);
```

`event()` is an **observation event** for adding execution metadata; it is **different** from a domain event like `OrderPlaced` published via Spring's `ApplicationEventPublisher`. Recording an `Observation.Event` does not mean Spring Modulith sends a business event to other modules or increments domain event publish metrics.

`error(exception)` records the error for handlers. It does not automatically roll back a database transaction and does not replace properly rethrowing or handling exceptions in business logic.

### 3.5. Close Scope First, Then Stop: `stop()`

```java
observation.stop();
```

`stop()` finalizes the observation and notifies handlers via `onStop`. For a timer, this typically marks the end of the measurement; for a tracing handler, this finishes the span.

An observation should have a clear boundary and be stopped **exactly once** along the designed execution path. If not stopped, duration or signals may be missing. If stopped too early, subsequent steps fall outside the measurement boundary.

## 4. Two Ways to Write Manual Observations

### 4.1. Concise Approach with `observe()`

Micrometer provides a convenience API that manages the lifecycle while business code runs:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class PriceCalculation {

    private final ObservationRegistry registry;

    public PriceCalculation(ObservationRegistry registry) {
        this.registry = registry;
    }

    public BigDecimal calculate(int quantity) {
        return Observation
                .createNotStarted("shop.pricing.calculate", registry)
                .contextualName("calculate price")
                .lowCardinalityKeyValue("operation", "calculate-price")
                .observe(() -> new BigDecimal("100000")
                        .multiply(BigDecimal.valueOf(quantity)));
    }
}
```

`observe(Supplier<T>)` fits short code blocks because the API orchestrates starting, opening scope, recording errors appropriately, and stopping upon completion. Do not call `start()/stop()` again around this block.

For operations returning `void`, use `observe(Runnable)`. If you need outcome-based metadata, mid-flight event recording, or explicit scope control, use the explicit pattern in the next section.

### 4.2. Explicit Approach with `try/finally`

For example, the `orders` module wants to measure its input validation step before calling another module's API:

```java
package com.example.shop.orders.internal;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class CheckoutValidation {

    private final ObservationRegistry registry;

    public CheckoutValidation(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void requirePositiveQuantity(int quantity) {
        Observation observation = Observation
                .createNotStarted("shop.orders.validate", registry)
                .contextualName("validate checkout")
                .lowCardinalityKeyValue("operation", "validate-quantity");

        observation.start();
        try (Observation.Scope scope = observation.openScope()) {
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }
            observation.event(Observation.Event.of("validation.passed"));
        } catch (RuntimeException ex) {
            observation.error(ex);
            throw ex;
        } finally {
            observation.stop();
        }
    }
}
```

Key points to note:

1. Create the observation with consistent name/metadata before measuring.
2. `start()` is called before business logic; `openScope()` lets nested work use the current context.
3. When business logic throws an error, `observation.error(ex)` records the exception while `throw ex` preserves method behavior.
4. `try-with-resources` closes the scope before control leaves the block.
5. `finally` guarantees `stop()` is called even when an error occurs.

The example shows only runtime exceptions for simplicity. With checked exceptions, handle/declare them according to the method contract while recording the error on the observation before rethrowing if you want handlers to receive the information.

### 4.3. Common Mistakes in Code

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling only `createNotStarted()` and returning | The observation never runs | Use `observe()` or call `start()/stop()` with proper lifecycle |
| Calling `start()` but skipping `stop()` on exception | Results/timers/spans may fail to finalize | Put `stop()` inside `finally` |
| Opening a scope without closing it | Context may leak to other operations on the same thread | Use `try (Observation.Scope scope = ...)` |
| Recording business metadata after `stop()` | Metadata may not be received by handlers as expected | Record before stopping |
| Using `observe()` and also calling `start()/stop()` manually | Lifecycle is manipulated twice or becomes hard to control | Choose one lifecycle management style |
| Creating an empty registry in each method | Application handlers/tracing may be missing | Inject the Spring-configured `ObservationRegistry` |
| Naming observations with `orderId` | Generates unstable metric/span names | Use fixed operation names; keep business IDs in appropriate data sources |

## 5. What Does ObservationHandler Do in Each Phase?

`ObservationRegistry` does not decide what data format to emit on its own. It coordinates with `ObservationHandler` instances. A handler may listen to callbacks such as:

| Callback | Conceptual Moment | Example Handler Action |
| --- | --- | --- |
| `onStart(context)` | Observation starts | Record timestamp or prepare tracing span |
| `onScopeOpened(context)` | Scope is opened | Put tracing context into current scope |
| `onEvent(event, context)` | Application records `Observation.Event` | Record a span event or supplemental info |
| `onError(context)` | Application reports an error | Record error on span or metadata |
| `onScopeClosed(context)` | Scope closes | Restore previous context |
| `onStop(context)` | Observation stops | Finalize duration/timer or span |

Exactly which callbacks are supported and how they are handled depend on the handler type, operation order, and integration in use. A metrics handler may care about duration/tags; a tracing handler also needs the current span, parent, and tracing events.

### 5.1. Adding a Custom Handler Only When Genuinely Needed

If an organization requires extended measurement, a handler can be registered. The example below illustrates only the API structure; do not log every observation in production because traffic volume can be very high:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ObservationHandlerConfiguration {

    @Bean
    ObservationHandler<Observation.Context> shopHandler() {
        return new ObservationHandler<>() {

            @Override
            public boolean supportsContext(Observation.Context context) {
                return context.getName() != null
                        && context.getName().startsWith("shop.");
            }

            @Override
            public void onStart(Observation.Context context) {
                // Example: update an internal observation mechanism.
            }

            @Override
            public void onStop(Observation.Context context) {
                // Example: finalize that observation mechanism.
            }
        };
    }
}
```

When using Spring Boot auto-configuration, verify that the handler bean is actually wired to the registry. Also note the difference between custom handlers and observation conventions/filters: if the goal is merely standardizing names and tags, a convention or filter may be more suitable.

**Do not** write a custom handler that exports traces yourself if the application already has Micrometer's tracing handler: it easily causes duplicate spans, broken parent-child hierarchies, or extra observability overhead.

## 6. Metadata: Name, Contextual Name, and Cardinality

An observation can carry a name and key values:

```java
Observation observation = Observation
        .createNotStarted("shop.orders.checkout", registry)
        .contextualName("checkout order")
        .lowCardinalityKeyValue("operation", "checkout")
        .lowCardinalityKeyValue("result", "accepted");
```

| Element | Meaning | Recommended Example |
| --- | --- | --- |
| Observation name | Stable operation name for handlers to produce metrics | `shop.orders.checkout` |
| Contextual name | More readable name for tracing/spans | `checkout order` |
| Low-cardinality key values | Metric filter dimension with a small, finite set of values | `operation=checkout`, `result=accepted/rejected` |
| High-cardinality key values | Detailed metadata that varies widely, generally unsuitable for metric labels | A request ID for debugging, if data policy permits |
| Observation event | A meaningful milestone within an ongoing observation | `checkout.validated` |
| Error | Exception attached to the operation | `IllegalArgumentException` |

**Cardinality rule:** avoid placing `orderId`, `customerId`, emails, phone numbers, tokens, or free-form messages into **low-cardinality tags**. They can generate huge numbers of time series, causing high memory/storage usage or leaking sensitive data.

High-cardinality metadata can suit tracing in certain scenarios, but you must still restrict sensitive data, follow retention policies, and recognize that not every backend handles high-cardinality tags efficiently. If you only need per-order investigation, it is usually better to keep `orderId` in logs or an access-controlled business system.

### 6.1. Should You Manually Attach `module.identifier`?

Spring Modulith has its own module-entry instrumentation with metadata such as `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`. This metadata identifies **module entry points observed by Spring Modulith**.

An observation created manually via `Observation.createNotStarted("shop.orders.validate", registry)` is a **manual observation**. It does not automatically become a module entry span just because it was created in the `orders` package.

If you attach `module.identifier=orders` to every manual observation without a clear convention, dashboards may confuse it with Modulith-instrumented spans. To distinguish them, use a dedicated observation name (e.g., `shop.orders.validate`) and metadata like `operation=validate`. Apply organization-wide module tags only when you clearly understand how they combine with automatic tags.

## 7. Parent-Child Relationships of Observations and Spans

An important benefit of `openScope()` is allowing operations inside the scope to inherit the **parent context**.

Consider:

```java
public void placeOrder() {
    Observation.createNotStarted("shop.orders.place", registry)
            .observe(() -> {
                // The scope of shop.orders.place is active.
                pricing.calculatePrice();
                payments.authorize();
            });
}
```

If `calculatePrice()` and `authorize()` also have instrumentation and an active tracing handler, the trace may form:

```text
HTTP POST /orders
└── shop.orders.place                 [manual observation]
    ├── pricing.calculatePrice        [module span or custom observation]
    └── payments.authorize            [module span or custom observation]
```

Two child spans are typically **siblings** if both start while the parent scope is active. If `pricing` makes another call to `discounts` inside its scope, `discounts` can become a grandchild of `shop.orders.place`.

When reading parent-child relationships:

- `traceId` identifies the trace.
- `spanId` identifies the specific span.
- `parentSpanId` links a child span to its direct parent span.

Do not conclude parent-child relationships solely because two spans share a module or `traceId`. Intermediate instrumentation may create additional HTTP, JDBC, or manual spans between them.

### 7.1. Scope Is Not Transaction Scope

`Observation.Scope` manages the observation context, **not** `@Transactional`. Creating an observation does not open a database transaction; closing an observation does not commit a transaction. Conversely, a Spring transaction may roll back while the observation still completes and records the error.

Therefore, a trace containing a child span in the `inventory` module does not prove that business work in `inventory` committed successfully.

## 8. Observations in a Spring Modulith Environment

### 8.1. Automatic Observation vs. Manual Observation

In Spring Modulith, distinguish between two sources:

| Source | Example | Who Determines Scope? |
| --- | --- | --- |
| Module entry instrumentation | Call to a public bean in `payments` | Spring Modulith based on supported module model/entry points |
| Event listener instrumentation | `inventory` listener receiving `OrderPlaced` | Spring Modulith and listener execution model |
| Manual observation | Measuring an internal risk-evaluation step | Developer placing `Observation` where needed |
| HTTP/JDBC/messaging instrumentation | HTTP request, SQL call, message | Spring Boot/Micrometer/agent or specialized integration |

If the `orders` module calls the `payments.PaymentService` API bean, Spring Modulith can create a module entry observation. If inside `PaymentService` there is a complex processing step in `payments.internal.FraudCheck`, you can add a manual observation to measure that step **without exposing the module's public API just to get a span**.

### 8.2. Complete Example: Module API and Internal Step

```text
com.example.shop
├── orders
│   └── Checkout.java
└── pricing
    ├── PriceService.java
    └── internal
        └── DiscountPolicy.java
```

API bean belonging to `pricing`:

```java
package com.example.shop.pricing;

import com.example.shop.pricing.internal.DiscountPolicy;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class PriceService {

    private final DiscountPolicy discounts;
    private final ObservationRegistry registry;

    public PriceService(DiscountPolicy discounts, ObservationRegistry registry) {
        this.discounts = discounts;
        this.registry = registry;
    }

    public BigDecimal quote(String sku, int quantity) {
        return Observation.createNotStarted("shop.pricing.apply-discount", registry)
                .contextualName("apply discount")
                .lowCardinalityKeyValue("operation", "apply-discount")
                .observe(() -> discounts.totalFor(sku, quantity));
    }
}
```

Internal bean:

```java
package com.example.shop.pricing.internal;

import java.math.BigDecimal;
import org.springframework.stereotype.Component;

@Component
public class DiscountPolicy {

    public BigDecimal totalFor(String sku, int quantity) {
        // Fixed price purely to illustrate the example structure.
        return new BigDecimal("100000")
                .multiply(BigDecimal.valueOf(quantity));
    }
}
```

The `orders` module only uses the public API:

```java
package com.example.shop.orders;

import com.example.shop.pricing.PriceService;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class Checkout {

    private final PriceService pricing;

    public Checkout(PriceService pricing) {
        this.pricing = pricing;
    }

    public BigDecimal estimate(String sku, int quantity) {
        return pricing.quote(sku, quantity);
    }
}
```

An illustrative trace when tracing components are configured:

```text
HTTP GET /orders/estimate
└── orders.Checkout.estimate          [if entry point is instrumented]
    └── pricing.PriceService.quote    [Modulith module entry observation]
        └── shop.pricing.apply-discount [manual observation]
```

**Difference:** the `pricing.PriceService.quote` span may carry Spring Modulith module entry tags, whereas `shop.pricing.apply-discount` is a manual span named by us. Do not assume both spans share the exact same set of tags.

### 8.3. Publishing a Domain Event vs. Recording an Observation Event

Example:

```java
// Domain event:
publisher.publishEvent(new OrderPlaced(orderId));

// Observation event:
observation.event(Observation.Event.of("order.validated"));
```

These two calls have completely different responsibilities:

- `publishEvent(...)` dispatches a domain event through Spring's application event mechanism, which other modules can listen to.
- `observation.event(...)` merely adds an event to the ongoing observation for handlers/trace backends to use if configured.

Consequently, an observation event **does not** create a new `EVENT_LISTENER` edge in the module graph and does not increment the `module.events.published` counter. That counter measures domain event publications via Modulith instrumentation.

## 9. When Observations Run Asynchronously

Modulith applications often use `@ApplicationModuleListener` to handle events transactionally and asynchronously. In the flow:

```mermaid
sequenceDiagram
    participant H as HTTP request
    participant O as orders
    participant E as Event dispatcher
    participant I as inventory listener
    H->>O: placeOrder()
    O->>E: publishEvent(OrderPlaced)
    Note over O,E: Transaction commits successfully
    E-->>I: Dispatch async
    I->>I: handle(OrderPlaced)
```

An observation created in the listener can complete normally yet appear in a **different trace** if the trace context is not propagated from the publisher to the executor/listener.

Two separate questions to isolate:

1. **Is the listener instrumented and creating an observation?** Check Spring Modulith configuration, listener setup, and execution path.
2. **Does the listener's observation share the same trace as the request?** Check how context is captured/restored across the executor/dispatcher.

### 9.1. Context Propagation

Synchronous scopes usually rely on the current context on the running thread. When switching threads, `ThreadLocal` does not automatically follow the work. In the Micrometer ecosystem, you can use **Context Propagation** and an appropriate task decorator to carry context to the executor.

Example for Spring Boot 3.x versions that support `ContextPropagatingTaskDecorator`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class AsyncObservationConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

If the application defines a custom `ThreadPoolTaskExecutor` for listeners, ensure the decorator is **attached to the actual executor**. Registering a decorator bean does not prove every custom executor uses it. Spring Boot 4.x versions have different context propagation configuration paths; consult the exact version's documentation.

**Note:** propagating trace context does not mean propagating transaction context. A listener running in a new transaction after commit remains separate from the publisher's transaction even when both spans share a `traceId`.

### 9.2. Observations Created on Another Thread Do Not Automatically Become Children

If a task starts after the parent scope has ended or without context capture/restore, the new span may become the root of another trace. Two tasks processing the same `orderId` does not automatically place them in the same trace. To correlate business steps across retries, record an appropriate business correlation ID in events and logs; do not turn business IDs into high-cardinality metric tags.

## 10. Enabling the Observation API in Spring Boot

### 10.1. Basic Dependencies

In a Spring Boot project with Micrometer Observation, the Java API typically comes from:

```groovy
dependencies {
    implementation 'io.micrometer:micrometer-observation'
}
```

If using the Spring Modulith Insight starter to observe module boundaries:

```groovy
dependencies {
    implementation 'io.micrometer:micrometer-observation'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

This example **assumes the project uses appropriate dependency management/BOMs** for Spring Boot and Spring Modulith. Declaring the API in `implementation` allows Java code to compile when importing `Observation` or `ObservationRegistry`; the runtime starter activates features according to module configuration.

If you need to export traces, add a Micrometer Tracing bridge and exporter. Example for **Spring Boot 3.5 + OpenTelemetry/OTLP HTTP**:

```groovy
dependencies {
    implementation 'io.micrometer:micrometer-observation'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

```yaml
spring:
  application:
    name: shop-service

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
        include: health,info,metrics,modulith
```

`sampling.probability: 1.0` should only be used in labs or when cost allows. `localhost:4318` assumes the exporter sends OTLP HTTP to a collector/backend on the appropriate host; inside a container, `localhost` usually points to that container itself.

**Spring Boot 4.x:** tracing starter names and export property groups change compared to Boot 3.x examples. When practicing on Boot 4, pick compatible dependencies/tracing settings from that version's documentation; do not mix configurations across Boot generations.

### 10.2. If Observations Do Not Appear in the Backend

Check in order:

1. Did the method actually run and did the `observe()`/`start()`/`stop()` code execute?
2. Did the service inject the auto-configured `ObservationRegistry`?
3. Does the registry have matching handlers and is the tracing bridge actually active?
4. Did sampling drop the request?
5. Was the exporter able to send data to the backend?
6. Is the backend filtering by the wrong `service.name`, time range, or span name?

Not seeing a span in the tracing UI **is not enough to conclude no observation was created**; a handler or exporter may be missing, or the data may have been sampled out.

## 11. Reading the Observation API Alongside the Module Graph and Event Metrics

Spring Modulith also provides a module model Actuator endpoint:

```http
GET /actuator/modulith
```

This endpoint displays **application module structure**, such as `orders → pricing` with dependency type `USES_COMPONENT`. It does not list every observation created during a request.

Similarly, a metric like `module.events.published` is a counter of **published domain events**, distinct from the timer/span of an observation like `shop.pricing.apply-discount`. A single `OrderPlaced` publication may produce:

- A module entry span on the publisher or listener, if that path is instrumented.
- An incremented event publish counter when publication is measured.
- Manual observations for internal processing steps.
- Publication Registry entries (if enabled) tracking transactional listener processing.

Do not sum these numbers into a "processing count." They observe different milestones.

| Evidence | What You Can Conclude | What You Cannot Conclude |
| --- | --- | --- |
| `/actuator/modulith` shows `orders → pricing` | The application has a detected architectural dependency | That the current request definitely called `pricing` |
| Manual span `shop.pricing.apply-discount` | The manual observation ran and was exported | That it is a Modulith-generated module entry span |
| Span has `module.identifier=pricing` | The `pricing` module entry point was instrumented in the collected trace | That every internal method has a span |
| Event counter increases | Domain event publications occurred according to the meter | That the listener committed successfully |
| Observation reports error | Handlers were notified of an error within the measured region | That the database definitely rolled back |

## 12. Verifying and Diagnosing the Lifecycle

### 12.1. Testing the Happy Path

In the example application:

1. Call the endpoint reaching `Checkout.estimate()`, which then enters `pricing.PriceService.quote()`.
2. Check business logs to confirm the method executed.
3. Query traces by service name and look for a span named `shop.pricing.apply-discount`.
4. Inspect the parent span: it may be the module entry span of `pricing` if context propagated and tracing was instrumented.
5. Check duration, the `operation=apply-discount` tag, and success/error details recorded by the actual handlers.

If the module span is absent while the manual span is present, inspect Modulith instrumentation separately. If even the manual span is missing, check registry/handler/exporter/sampling before changing business logic.

### 12.2. Testing the Failure Path

Call `CheckoutValidation.requirePositiveQuantity(0)` from Section 4.2. Expectations:

- The method throws `IllegalArgumentException` as specified.
- `observation.error(ex)` notifies matching handlers of the error.
- `Scope.close()` and `stop()` still execute.
- If the tracing bridge and exporter are working, the backend may display the error on the span according to how the handler and backend represent it.

Do not rely on span counts in the backend as the **sole criterion** to prove the `finally` block ran; check the code path or write tests verifying behavior with an appropriate handler/registry.

### 12.3. Common Troubleshooting Table

| Symptom | Likely Causes to Check | Next Step |
| --- | --- | --- |
| Cannot inject `ObservationRegistry` | Missing Micrometer/Actuator auto-configuration or wrong dependencies | Check dependencies and whether the registry bean is created |
| Observation called but backend shows no spans | Missing tracing bridge, exporter, sampling, or wrong endpoint | Inspect registry handlers and trace export pipeline |
| `start()` called but timer has no data | `stop()` never called, missing metrics handler, or different registry configuration | Check `finally` block and meter backend |
| Scope remains active after method ends | Forgot to close `Observation.Scope` | Use `try-with-resources` |
| Unexpected trace parent-child hierarchy | Observation created outside parent scope, intermediate instrumentation, or async context loss | Inspect `traceId/spanId/parentSpanId` and when scope opened |
| Two identical spans for the same operation | Both Modulith instrumentation and manual `Observation`/`@Observed` wrap the method | Review instrumentation layers and remove redundant span |
| Method throws error but span lacks error | Forgot `error()` in manual lifecycle | Add error handling or use `observe()` properly |
| Metrics have millions of series | Request-specific IDs used in low-cardinality tags | Remove high-cardinality tags; move to logs/tracing as appropriate |
| Event counter does not increment on `Observation.Event` | Observation event is not a domain event | To measure publications, use `ApplicationEventPublisher` and Modulith meters |
| Listener has a span but different `traceId` than request | Async task did not carry trace context | Check executor and context propagation |

## 13. Mistakes to Avoid

**Confusing registry with exporter.** `ObservationRegistry` provides the in-application observation tracking infrastructure; viewing traces in a backend requires appropriate handlers and an export pipeline.

**Confusing `start()` with `openScope()`.** An observation can be started without yet being the current observation. Span parent-child links depend on the active context when a new span starts.

**Measuring every helper inside a module.** Modulith already focuses on observing module boundaries; manual observations should only supplement steps that genuinely need performance/error inspection. Over-instrumenting makes traces hard to read and expensive.

**Using dynamic data in observation names.** Names like `order-<UUID>` fragment metric data; use fixed names and tags with appropriate cardinality.

**Forgetting error handling and stopping the observation.** If orchestrating the lifecycle manually, use `try/finally` and call `observation.error(ex)` when reporting errors. `observe()` reduces the risk of missing steps.

**Assuming a span means the transaction succeeded.** Observations/tracing record execution flow; business outcomes must be determined from data state, transactions, logs, and event delivery mechanisms.

**Confusing observation events with Spring domain events.** `Observation.Event` is an internal signal on an observation; it does not trigger event listeners in other modules.

## 14. Self-Check Exercises

### Exercise 1 — Lifecycle

Consider the code:

```java
Observation obs = Observation.createNotStarted("shop.orders.place", registry);
obs.start();
paymentService.pay();
```

What critical step is missing from this snippet? If `pay()` throws an exception, how do you ensure the observation completes?

### Exercise 2 — Scope and Parent-Child

An HTTP span is active; inside it an `Observation.Scope` is opened for `shop.orders.place`, then `PriceService.quote()` instrumented by Modulith is called. What parent-child path is normally expected when a tracing handler is active?

### Exercise 3 — Manually Created Registry

The application enabled tracing in Spring Boot, but one service created its own `ObservationRegistry.create()`. Observations from that service do not appear in the backend. What cause should be checked first?

### Exercise 4 — Events

A team calls `observation.event(Observation.Event.of("OrderPlaced"))` and expects an `@ApplicationModuleListener` in `inventory` to run. Is this expectation correct? Which API is needed to publish a domain event?

### Exercise 5 — Metadata

Given the key values: `operation=checkout`, `result=accepted`, `orderId=8c...`, `customerEmail=a@b.com`. Which values are suitable as low-cardinality tags and why?

### Exercise 6 — Async

A listener processes an event successfully, but its span has a different `traceId` from the request that published the event. Does this prove `ObservationRegistry` is broken? Which components should be inspected?

### Exercise 7 — Choosing the API

When should you use `Observation.observe()`, and when should you use explicit `start()/openScope()/stop()`?

### Suggested Answers

1. `stop()` is missing, and scope may also be missing. Use `observe()` or wrap with `try/finally` to guarantee `stop()`; call `error(ex)` and rethrow if needed.
2. You can expect HTTP → `shop.orders.place` → `pricing` module entry span, unless other instrumentation sits in between or configuration does not emit the corresponding spans.
3. The manually created registry likely lacks the tracing/metrics handlers configured by Boot on the main registry. Inject the Spring-managed registry instead.
4. Incorrect. Observation events are only for observation; publishing a domain event requires `ApplicationEventPublisher.publishEvent(new OrderPlaced(...))`.
5. `operation` and `result` have a small set of values and can be used as low-cardinality tags. `orderId` and email have high cardinality and carry security/privacy risks.
6. No. Context propagation across the async executor may be missing; check the tracing handler, task decorator, executor in use, and logs/business IDs.
7. `observe()` fits short tasks needing minimal control; the explicit style is needed when you want fine-grained control over scope, multiple events/metadata, and the error lifecycle.

## 15. Adoption Checklist

- [ ] Injected the Spring Boot-configured `ObservationRegistry`.
- [ ] Chosen a stable observation name without per-request variable IDs.
- [ ] Chosen low-cardinality key values with a small value set and no sensitive data.
- [ ] Used `observe()` or a `start()/stop()` pair with complete exception handling.
- [ ] Always closed `Observation.Scope` with `try-with-resources` when opening a scope.
- [ ] Checked Modulith's automatic instrumentation to avoid duplicate spans.
- [ ] Configured a tracing bridge/exporter/backend if spans need to be viewed.
- [ ] Checked sampling if traces do not appear in the UI.
- [ ] Verified context propagation for async executors/listeners.
- [ ] Distinguished `Observation.Event` from domain events and event publish metrics.
- [ ] Cross-checked traces/metrics with the module graph and business state before drawing conclusions.

## 16. Key Takeaways

`ObservationRegistry` is the application's coordination hub for observations, connecting measurement lifecycles with the appropriate handlers. An observation must be **created, started, placed in scope when needed, record errors/events, close its scope, and stop**. Utility APIs such as `observe()` reduce lifecycle management mistakes.

In Spring Modulith, automatic observations carry special meaning at application module boundaries. Manual observations add granularity for work inside a module, provided names and tags are chosen carefully. To understand the system at runtime, look at the **module graph** for static dependencies, **tracing spans** for execution paths, **metrics** for trends, and **business state** to determine what actually completed.

### References

- [Micrometer — Observation Documentation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API, ObservationRegistry, lifecycle, scopes, and handlers.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): observation handlers, conventions, and registry configuration.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, Spring Boot integration, and context propagation.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): tracing bridge, OTLP exporter, and sampling.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, module entry spans, and event metrics.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners and the event publication registry.
