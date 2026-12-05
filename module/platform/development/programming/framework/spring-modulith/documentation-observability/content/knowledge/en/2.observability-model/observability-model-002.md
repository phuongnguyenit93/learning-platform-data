# Inter-Module Bean Calls and Interaction Types

> **Chapter:** Observability Model  
> **Scope:** Spring Modulith in a Spring Boot application; inter-module dependency model and runtime interaction traces.

## Learning Objectives

After this lesson, you will be able to:

1. Identify when a Spring bean call crosses an **application module** boundary and when it is merely an internal call.
2. Distinguish `USES_COMPONENT`, `EVENT_LISTENER`, and `DEFAULT` dependencies in the module graph; understand that dependency arrow direction differs from event delivery direction.
3. Distinguish synchronous bean calls, synchronous event listening, and post-commit asynchronous event processing; predict their effects on transactions, failures, and latency.
4. Cross-reference the module graph at `/actuator/modulith` with Spring Modulith spans and metrics to see which interactions actually occurred.

## 1. From Beans to Application Module Boundaries

In Spring Boot, `@Service`, `@Component`, or `@Repository` create Spring-managed beans. **A Spring bean is not synonymous with an application module.** Spring Modulith views the application as a collection of business modules, typically detected from direct subpackages under the application's root package.

For example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java             # Public event of orders
│   └── internal
│       └── Checkout.java            # Internal bean
├── pricing
│   ├── PriceCalculator.java         # Public API of pricing
│   └── internal
│       └── DefaultPriceCalculator.java
└── inventory
    └── internal
        └── OnOrderPlaced.java       # Event listener
```

By default convention, each module's root package (such as `pricing`) provides the API usable by other modules. Subpackages such as `pricing.internal` hold private implementation details. Named interfaces or specialized module types can be configured, so actual boundaries should be confirmed through Spring Modulith's model rather than guessed from package names alone.

Separate three levels of observation:

| Level | Question | Example |
| --- | --- | --- |
| Java / Spring bean call | Which method calls which method? | `Checkout.place()` calls `PriceCalculator.totalFor()` |
| Architectural dependency | Which module requires an API or component from which module? | `orders → pricing` via `USES_COMPONENT` |
| Runtime interaction | Which boundaries did this request cross, and how long did it take? | A span entering `pricing` with invocation type `bean` |

Two beans within `orders` can call each other continuously without forming an **inter-module** interaction. Conversely, `orders.internal.Checkout` calling a bean via `pricing.PriceCalculator` crosses the `orders → pricing` boundary.

## 2. Dependency Types in the Module Graph

In the architectural information exposed by Spring Modulith via Actuator, the `dependencies` list describes **outgoing dependencies from the module in question**. Common types include:

| Dependency type | Code indicator | Key meaning to remember |
| --- | --- | --- |
| `USES_COMPONENT` | A bean in module A depends on a Spring component in module B | B must be initialized for A to use B's component. For example, `Checkout` injects `PriceCalculator`. |
| `EVENT_LISTENER` | Module A declares a listener for an event type published by module B | **A depends on B's event type** at design time; it does not mean B directly calls A's bean. |
| `DEFAULT` | A references a Java type from B, without representing a specialized bean/listener relationship | This is a source-level type dependency; it is insufficient to infer that a runtime call occurred. |

Some APIs/versions include finer-grained classifications, such as `ENTITY` in `DependencyType`; interpret the Actuator JSON output according to the Spring Modulith version in use.

The easiest point of confusion is **static dependency direction** versus **event processing flow direction**:

```mermaid
flowchart LR
  O[orders] -->|USES_COMPONENT: calls API| P[pricing]
  I[inventory] -->|EVENT_LISTENER: depends on OrderPlaced type| O
  O -.->|publish OrderPlaced: runtime flow| I
```

The `inventory → orders` edge appears in the module graph because `inventory` imports `OrderPlaced`, which is owned by `orders`. However, when an order completes, the event is **published by** `orders` and **handled in** `inventory`. Do not invert `dependencies.target` just to match the runtime event direction.

Beyond those three types, avoid conflating the following classification axes:

- **Internal / cross-module**: whether the call stays inside one module or crosses an architectural boundary.
- **Direct / event-driven**: whether the caller knows the receiver's API or emits a business notification for registered listeners.
- **Synchronous / asynchronous**: whether the caller waits for processing; using events does **not automatically** imply asynchronous execution.
- **Same / separate transaction**: depends on transaction boundaries and actual annotations, not solely on the dependency type in the graph.

## 3. End-to-End Example: Ordering, Pricing, and Reserving Inventory

We need to compute the price immediately during checkout, while inventory updates can be processed after the order commits. The three modules `orders`, `pricing`, and `inventory` have two interaction styles suited to those two needs.

### 3.1. Direct Bean Call: orders → pricing

The `pricing` module exposes a small interface in its API package:

```java
// com/example/shop/pricing/PriceCalculator.java
package com.example.shop.pricing;

import java.math.BigDecimal;

public interface PriceCalculator {
    BigDecimal totalFor(String sku, int quantity);
}
```

The implementing bean can live in an internal package:

```java
// com/example/shop/pricing/internal/DefaultPriceCalculator.java
package com.example.shop.pricing.internal;

import com.example.shop.pricing.PriceCalculator;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
class DefaultPriceCalculator implements PriceCalculator {

    @Override
    public BigDecimal totalFor(String sku, int quantity) {
        // Fixed price for illustration only; a real app looks up a price catalog.
        return new BigDecimal("100000").multiply(BigDecimal.valueOf(quantity));
    }
}
```

The `orders` module injects the public interface instead of importing `pricing.internal.DefaultPriceCalculator`. This is a bean dependency between two modules; Spring Modulith can classify it as `USES_COMPONENT`.

### 3.2. Publishing an Event from orders

Place the business event in the API of the module that owns the event:

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

The checkout service calls the pricing bean synchronously and then publishes the event:

```java
// com/example/shop/orders/internal/Checkout.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.pricing.PriceCalculator;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class Checkout {
    private final PriceCalculator pricing;
    private final ApplicationEventPublisher events;

    public Checkout(PriceCalculator pricing, ApplicationEventPublisher events) {
        this.pricing = pricing;
        this.events = events;
    }

    @Transactional
    public UUID place(String sku, int quantity) {
        BigDecimal total = pricing.totalFor(sku, quantity);
        UUID id = UUID.randomUUID();

        // Abbreviated example: persist order (id, sku, quantity, total) to DB.
        events.publishEvent(new OrderPlaced(id, sku, quantity));
        return id;
    }
}
```

In this scenario, `pricing.totalFor()` is a direct bean call occurring before `Checkout.place()` returns. Exceptions from pricing normally propagate back to `Checkout`; if an active transaction exists, rollback behavior also depends on the exception type and transaction configuration.

### 3.3. Listening to the Event in inventory

The `inventory` module does not need to be injected directly by `orders`. It depends on the `OrderPlaced` **type** from `orders` and declares a listener:

```java
// com/example/shop/inventory/internal/OnOrderPlaced.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Abbreviated example: record/reserve stock for event.orderId().
        // Production handlers need idempotent logic for retries.
    }
}
```

`@ApplicationModuleListener` is a shortcut for a transactional event listener that runs asynchronously in a new transaction. In transactional flows, the listener typically executes after the event-publishing transaction commits. Appropriate async execution and transaction configuration are required for the application; this snippet omits repositories, async executors, and persistence to focus on module interactions.

**Important condition:** an event published inside a `@Transactional` method only has "after commit" semantics if the call actually goes through a Spring transactional proxy with a transaction manager; if the transaction rolls back, an `AFTER_COMMIT` listener will not fire for that attempt.

### 3.4. Timeline of a Single Execution

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders.Checkout
    participant P as pricing.PriceCalculator
    participant E as Spring ApplicationEventPublisher
    participant I as inventory.OnOrderPlaced

    C->>O: place(sku, quantity)
    O->>P: totalFor(sku, quantity)
    P-->>O: BigDecimal
    O->>O: Save order (within transaction)
    O->>E: publishEvent(OrderPlaced)
    Note over O,E: Event published within transaction
    O-->>C: orderId (after method/transaction completes)
    Note over O,I: Transaction commits successfully
    E-->>I: on(OrderPlaced), asynchronous execution
    I->>I: Reserve stock in a new transaction
```

The diagram is a logical model. An async listener may start very soon after commit; actual scheduling depends on the executor and infrastructure, so do not assume a strict ordering between when the client receives the response and when the listener begins running.

## 4. Synchronous, Asynchronous, and Transactions: Comparison Table

| Interaction style | Does caller wait for processing? | When does listener/bean run? | Typical failure impact |
| --- | --- | --- | --- |
| Inject and call bean directly | Yes, in a normal method call | Immediately at the call site | Errors can propagate to the caller; the transaction may be shared if configuration permits. |
| `publishEvent` + default `@EventListener` | Usually yes | On event publication, on the same thread if using the default synchronous multicaster | The listener can slow down or fail the event-publishing flow. |
| Default `@TransactionalEventListener` | Not a direct call to the listener | Default `AFTER_COMMIT` when a transaction exists; dispatch details still depend on configuration | Do not assume this processing belongs to the committed transaction. |
| `@ApplicationModuleListener` | Caller does not wait for listener completion | Transactional event, typically after commit, async execution in a new transaction | Failures occur outside the original transaction; requires proper tracking/retry mechanisms. |

For flows requiring an immediate result to decide whether business logic can proceed (such as calculating total price), a direct bean call is usually clearer. For business side effects (such as sending emails or updating another subsystem), events keep the publishing module unaware of the list of receiving modules.

Publishing an event via `ApplicationEventPublisher` by itself **does not guarantee durable delivery**. When you need to track delivery per transactional listener and support failure recovery, explore Spring Modulith's **Event Publication Registry** along with its storage and resubmission mechanisms. The event publication registry differs from the published-event metric: "published" does not prove the listener completed.

## 5. Observing Interaction Types at Runtime with Spring Modulith

### 5.1. Enabling Module Observability

For a project using a compatible Spring Modulith BOM / dependency management, you can declare in Gradle:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

This starter integrates the **Actuator** piece that exposes the module model and **observability** to record interactions. If assembling individual artifacts, the core call-tracking piece is typically `spring-modulith-observability-core`, and the endpoint piece is `spring-modulith-actuator` alongside Spring Boot Actuator. Dependencies for exporting traces to a backend (e.g., Micrometer Tracing, OpenTelemetry/Brave bridges, and exporters) must be configured separately according to your Spring Boot version.

Example configuration **for development environments only**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
  tracing:
    sampling:
      probability: 1.0
```

`sampling.probability: 1.0` makes traces easy to inspect during testing, but can overload systems if applied unchanged in production. Actuator can expose structural details about the application, so restrict access in live environments.

### 5.2. Reading the Module Graph from Actuator

Once the endpoint is enabled and accessible:

```http
GET /actuator/modulith
```

An **illustrative** JSON excerpt matching the example above:

```json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.shop.orders",
    "dependencies": [
      { "target": "pricing", "types": ["USES_COMPONENT"] }
    ]
  },
  "pricing": {
    "displayName": "Pricing",
    "basePackage": "com.example.shop.pricing",
    "dependencies": []
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": [
      { "target": "orders", "types": ["EVENT_LISTENER"] }
    ]
  }
}
```

**How to interpret:**

- `orders.dependencies[].target = "pricing"`: `orders` uses a component provided by `pricing`.
- `inventory.dependencies[].target = "orders"`: `inventory` listens to an event type published by `orders`.
- The JSON is a **detected dependency map**, not a log of a single request. Having an edge in the graph does not prove that edge was invoked in the execution under investigation.

Verify architectural constraints using the API:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` detects violations such as cyclic dependencies or references into another module's internals. It does not measure performance; traces reveal the concrete runtime execution path.

### 5.3. Spans for Module Entry Points: `bean` and `event listener`

When instrumentation and tracing are configured, Spring Modulith can create a **module entry span** when a call enters an application module's API or an observed listener executes. Key documented tags:

| Span tag | Question answered |
| --- | --- |
| `module.identifier` | Which module was entered? |
| `module.name` | What is the module's display name? |
| `module.method` | Which method executed? |
| `module.invocation-type` | Is this a `bean` call or an `event listener`? |

An illustrative trace (span names and durations are explanatory, not fixed output):

```text
HTTP POST /orders
└─ orders.Checkout.place
   ├─ pricing.PriceCalculator.totalFor  [module.invocation-type=bean]
   └─ publish OrderPlaced

After commit, in the observed listener:
inventory.OnOrderPlaced.on              [module.invocation-type=event listener]
```

The final span may appear in a different trace branch or a separate trace if tracing context is not propagated across asynchronous dispatch. Do not assume the entire flow will always appear under **one** parent trace.

Note: instrumentation at module boundaries does not mean tracing every Java method. Same-class calls (`this.method()`), objects instantiated with `new`, internal methods not belonging to instrumented entry points, or calls bypassing Spring proxies may not produce separate module spans. Thus, *not seeing a span* is not enough to conclude *there is no dependency*.

### 5.4. Event Metrics Do Not Equal Consumer Success

Spring Modulith also records metrics for published domain events, such as:

- `module.events.published`: total published-event counter, tagged with dimensions such as event type and module.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: counter per specific event, customizable further.

Example Actuator endpoint query to inspect the related meter:

```http
GET /actuator/metrics/module.events.published
```

Meter values are affected by metric registry configuration and export mechanics. An increasing counter proves an event was **published** as measured by instrumentation; it does not prove `inventory` received it, processed it successfully, or committed. To inspect listener progress, combine traces, business logs, Event Publication Registry state (if enabled), and actual persisted data.

## 6. Context Propagation Across Interactions

In synchronous bean calls on the same thread, trace context is usually maintained via the tracing framework's active scope. With `@ApplicationModuleListener`, work shifts to asynchronous execution; preserving trace linkage depends on executor configuration, context propagation, and the Spring Boot/Micrometer version.

Distinguish between:

1. **Trace context:** `traceId`, `spanId`, and parent/child relationships between spans.
2. **Logging context:** MDC and extra log metadata; not all MDC values transfer automatically across threads.
3. **Business correlation:** `orderId` or a correlation ID carried in the event to reconcile the exact same business transaction even when two traces are disconnected.

If `orders` and `inventory` traces appear disconnected at runtime, inspect your tracing infrastructure and executor setup before concluding that Spring Modulith failed to recognize the event listener. You can use `orderId` to correlate business records. Avoid placing `orderId` (a very high-cardinality value) as a **metric** tag; in traces and logs, also manage sensitive data and storage costs carefully.

## 7. Method for Reading the Graph and Traces Together

A workflow for verifying architecture while the application runs:

1. **Capture the static graph:** fetch `/actuator/modulith`; identify `dependencies.target` and `types` for each module.
2. **Execute a real business flow:** invoke the order API using a test order identifiable by ID.
3. **Inspect spans:** look for a span entering `pricing` with `module.invocation-type=bean` and a listener in `inventory` with `module.invocation-type=event listener`.
4. **Cross-check event metrics:** confirm `OrderPlaced` was published; do not infer consumer success from the counter alone.
5. **Verify outcomes:** inspect order/inventory state, logs, and publication registry (if enabled), and check which methods are slow or failing.

| Symptom | Appropriate interpretation | Investigation path |
| --- | --- | --- |
| Graph has `orders → pricing`, no pricing span | Static dependency exists, but this request may not have called the bean, or instrumentation missed the entry point | Execution path, exposed API, proxy, observability dependency, sampling |
| Graph has `inventory → orders`, trace shows `orders → inventory` | Event-type dependency direction and event delivery direction are two distinct concepts | Which module owns `OrderPlaced`, and where the listener resides |
| Publish counter increases, inventory unchanged | Event was published, but the listener may be slow, failing, not yet executed, or failed to commit | Listener logs, transaction phase, registry, retries, idempotency |
| Listener span is not in the request's trace | Trace context may have been lost or unlinked across thread handoff | Async executor, Micrometer context propagation, tracing exporter, business correlation |
| Internal method runs without a module span | Tooling focuses on instrumented module interaction entry points | Module boundaries, proxies, manual observation if deeper measurement is needed |

## 8. Common Pitfalls

**Confusing `EVENT_LISTENER` with the publisher depending on the subscriber.** In practice, the listener usually imports the publisher's event type, so the static dependency runs from consumer to producer; the producer does not need to know the consumer.

**Assuming every event runs asynchronously.** `@EventListener` by default can execute synchronously right inside `publishEvent()`. Only infer async or post-commit behavior when you know the annotation and dispatch configuration.

**Assuming every cross-module call creates a separate transaction or service.** Spring Modulith remains a single Spring Boot application; modules are logical boundaries, not independent processes/HTTP services. Transactions are governed by Spring Transaction management and the invoked methods.

**Believing a valid module graph guarantees runtime behavior meets all expectations.** Architecture verification checks source-level dependencies; runtime observability reveals actual behavior, latency, async flows, and errors.

**Counting published events as successfully processed events.** Publishing, delivering to a listener, processing, and committing are distinct milestones; observe each milestone with appropriate tools.

## 9. Self-Check Exercise

**Scenario A.** The `billing` module injects `PaymentService` from `payments`'s API and calls `charge()` during a request. In the graph, what dependency is expected? In the trace, what invocation type makes sense?

**Scenario B.** The `notifications` module has an `@ApplicationModuleListener` receiving `OrderPlaced` owned by `orders`. State the dependency direction in the graph and the runtime event direction. If the listener fails after the order commits, does it roll back the order by default?

**Scenario C.** The system records 150 `OrderPlaced` publications but only 148 successful inventory processing records. What evidence should you inspect before modifying code?

**Suggested answers:**

- **A:** `billing → payments` with `USES_COMPONENT`; when the call is instrumented, the target module entry span typically carries `module.invocation-type=bean`.
- **B:** Static dependency `notifications → orders` with `EVENT_LISTENER`; runtime event flows `orders → notifications`. A post-commit listener does not roll back an already-committed order transaction by default.
- **C:** Check producer transaction commits, listener traces/logs, registry and retries (if configured), executor status, and idempotency logic; publication count does not replace successful processing count.

## 10. Key Takeaways

- **The module graph** answers "which module depends on which, and by what dependency type?"; **traces** answer "during this execution, where did the calls go?".
- `USES_COMPONENT` and `EVENT_LISTENER` are **architectural dependency types**; `bean` and `event listener` are **span invocation types**.
- Events reduce coupling from publisher to subscribers, yet still require designing transactions, delivery guarantees, error monitoring, and reprocessing.
- Architectural observability should combine `/actuator/modulith`, Micrometer spans/metrics, `ApplicationModules.verify()` tests, and business-level evidence.

### References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module APIs and boundaries.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, `dependencies.types`, module entry spans, and event metrics.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transactions, and the event publication registry.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): module dependency rules and `ApplicationModules.verify()`.
