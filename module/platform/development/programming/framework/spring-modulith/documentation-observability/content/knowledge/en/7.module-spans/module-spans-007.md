# Module Method and the Executed Method

In the **Module spans** chapter, we examine how Spring Modulith links a concrete Java call to an application module boundary while a Spring Boot system is running. This lesson focuses on the **`module.method`** attribute in a module entry span: it tells you **which method was executed at the observed module entry point**.

This is part of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** scope: generating documentation and module graphs to understand architectural boundaries, then using Actuator, event metrics, tracing, and context propagation to observe how those boundaries are used at runtime.

Core distinctions:

- **Module graph** shows which module *depends on* which module in source code.
- **Module entry observation/span** records an *instrumented call that actually crossed an entry point*.
- **`module.method`** describes the method involved in that call; it is not an inventory of every method declared in the module.

## 1. Objectives and Terminology

After this lesson, you will be able to:

1. Explain the meaning of `module.method` and its accompanying attributes (`module.identifier`, `module.name`, `module.invocation-type`).
2. Identify which methods can appear on a module span in a given Java example.
3. Distinguish **bean API** calls, internal methods, self-invocation, and event listeners.
4. Read a trace tree and reason about which module entry points ran, relative durations, errors, and measurement limits.
5. Investigate why code executed without showing `module.method` in traces, especially under asynchronous processing.

| Term | Meaning in this lesson |
| --- | --- |
| **Application module** | Logical functional unit inside a Spring Boot application, detected by Spring Modulith from package structure or configuration |
| **Module API** | Types/components exposed by a module for others to use |
| **Module entry** | Point where a call enters a module's behavior recognized by instrumentation |
| **Micrometer Observation** | An observed scope with start/stop lifecycle, name, and key-values |
| **Span** | A record of an operation with start timestamp, duration, trace relationship, and attributes |
| **`module.method`** | Attribute describing the method executed on the module at a recorded module entry |

A critical condition is an **instrumented invocation**. Not every Java method automatically generates a span, even if it belongs to a module.

## 2. Where Does `module.method` Live Inside a Module Entry Span?

Spring Modulith defines a set of attributes for a **Module Entry Span**. According to official documentation, the four keys to recognize are:

| Key | Meaning | Information group |
| --- | --- | --- |
| `module.identifier` | Technical identifier of the module, e.g., `payment` | Which module |
| `module.name` | Display name of the module, e.g., `Payment` | Which module |
| `module.invocation-type` | Invocation form, typically `bean` or `event listener` | How the module was entered |
| **`module.method`** | **Method executed on the module** | **Which method was executed** |

The `ModulithObservations.HighKeys.MODULE_METHOD` API classifies `module.method` as a **high-cardinality key**. Meanwhile, `module.identifier`, `module.name`, and `module.invocation-type` belong to the low-cardinality group of the standard convention. This impacts how data should be used:

- **Traces** are well suited for inspecting method names per operation, parent–child relationships, and execution times.
- **Aggregated metrics** should only use dimensions with controlled cardinality. Never copy dynamic method names, arguments, `orderId`, or `userId` into metric tags arbitrarily.
- `module.method` is observation/span metadata, **not an HTTP endpoint**, and not the name of an event counter.

An illustrative span in a trace backend might look like this (the method value is an **explanatory example**, not a mandatory format across all versions):

```text
span: module entry - payment
traceId: 8f...              # Abbreviated example, not a real trace ID.
spanId: 13...
attributes:
  module.identifier = "payment"
  module.name = "Payment"
  module.invocation-type = "bean"
  module.method = "PaymentOperations.authorize(UUID)"
duration = 43 ms
```

Actual span names, method formatting (with or without class name, parameter types), and whether keys are exported as attributes and shown in the UI depend on **Spring Modulith version, observation convention, tracer/exporter, and backend**. Before fixing production query syntax, inspect actual span metadata first.

### `getInvokedMethod` and the Actually Invoked Method

At the Spring Modulith API level, `ObservedModule#getInvokedMethod(MethodInvocation)` returns the **actually invoked method name** from the intercepted invocation; `ObservedModule#format(MethodInvocation)` produces a formatted string for the invocation. These two APIs show that Modulith does not simply copy a module name or class name into `module.method`: it works with the **specific invocation**.

This also explains why you must pay attention to Spring proxies, intercepted methods, and interface/implementation cases. `module.method` should be read as identifying the **method of the entry invocation**; it is not a full stack trace of every inner method.

## 3. Example: From Java Method to Module Span

Consider an ordering application with three application modules: `order`, `payment`, and `inventory`:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderFacade.java            # order API bean
│   └── OrderPlaced.java            # Public event
├── payment
│   ├── PaymentOperations.java      # payment API bean
│   ├── PaymentReceipt.java         # Public DTO
│   └── internal
│       └── PaymentAudit.java       # Internal bean
└── inventory
    ├── InventoryListener.java      # Event listener
    └── internal
        └── StockRepository.java    # Internal component
```

Assume `@SpringBootApplication` is in `com.acme.shop` using default module detection. Packages `order`, `payment`, and `inventory` are modules; the `internal` sub-package is not public API under the default layout.

### 3.1. Module `payment`: Entry Point and Internal Methods

```java
// com/acme/shop/payment/PaymentReceipt.java
package com.acme.shop.payment;

import java.util.UUID;

public record PaymentReceipt(UUID orderId, boolean accepted) {}
```

```java
// com/acme/shop/payment/PaymentOperations.java
package com.acme.shop.payment;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class PaymentOperations {

    public PaymentReceipt authorize(UUID orderId) {
        validateOrderId(orderId);
        return new PaymentReceipt(orderId, true);
    }

    private void validateOrderId(UUID orderId) {
        if (orderId == null) {
            throw new IllegalArgumentException("orderId must not be null");
        }
    }
}
```

`PaymentOperations` is a Spring bean in the `payment` API package. When another module calls `authorize(UUID)` via a Modulith-instrumented bean/proxy, a module entry observation can record **method `authorize`**.

By contrast, `validateOrderId` is a `private` method called **internally on the same instance**, not a separate module entry. It still runs and contributes to the duration of `authorize`, yet does not generate another `payment` module span on its own via Spring Modulith.

```mermaid
flowchart LR
    A["order: OrderFacade.place()"] -->|"Call via Spring bean API"| B["payment: PaymentOperations.authorize()"]
    B -->|"Direct call on same instance"| C["PaymentOperations.validateOrderId()"]
    B -.->|"Module entry observation"| S["module.method = authorize(...)"]
    C -.->|"No separate module entry span by default"| N["Time included inside authorize"]
```

### 3.2. Module `order`: Calling Another Module's API

```java
// com/acme/shop/order/OrderFacade.java
package com.acme.shop.order;

import java.util.UUID;
import com.acme.shop.payment.PaymentOperations;
import com.acme.shop.payment.PaymentReceipt;
import org.springframework.stereotype.Service;

@Service
public class OrderFacade {

    private final PaymentOperations payment;

    public OrderFacade(PaymentOperations payment) {
        this.payment = payment;
    }

    public PaymentReceipt place(UUID orderId) {
        return payment.authorize(orderId);
    }
}
```

If an HTTP controller calls the Spring bean `OrderFacade.place()`, and `OrderFacade` then calls the Spring bean `PaymentOperations.authorize()`, you can obtain **two module entry spans**, provided instrumentation, tracing, and sampling allow it:

```text
HTTP POST /orders
└── order [module entry; module.method ~ OrderFacade.place(...)]
    └── payment [module entry; module.method ~ PaymentOperations.authorize(...)]
```

The `~` symbol indicates the displayed string is **approximate and illustrative**. Spring Modulith may format method names differently depending on conventions.

**Proper interpretation:**

1. `order` appears because execution passed through the `order` bean API.
2. `payment` appears because `authorize` is an intercepted `payment` API bean entry point.
3. No separate node exists for `validateOrderId`, even though it ran.
4. If `authorize` throws an exception, the module entry observation still closes; how the backend renders the error depends on observation/tracing config and error-recording support.

**Do not infer:** Two spans prove *every* method inside `order` or `payment` was called. They only show the observed entry points in that execution.

## 4. Distinguishing `module.method` from Other Method Names

In the same system, many method names appear in different places:

| Where you look | Example | Meaning |
| --- | --- | --- |
| Java source | `PaymentOperations.authorize(UUID)` | Method declared in the class |
| Module graph | `order → payment`, type `USES_COMPONENT` | Static dependency relationship between modules |
| **Module span** | **`module.method = authorize(...)`** | **Method at the entry point recorded during the run** |
| HTTP server span | `POST /orders` | Request entering the HTTP API, may span multiple modules |
| JDBC span | `SELECT ... FROM payment` | DB operation, not a module method name |
| Manual `@Observed` span | `payment.gateway.call` | Measurement point created by a developer/another tool |
| Exception stack trace | `validateOrderId`, `authorize`, `place` | Frame chain when an error occurred, not only module entries |

One trace can contain HTTP spans, module spans, SQL spans, and external integration spans. They are **not the same kind of operation** and typically nest inside one another.

### Method Overloading Case

Suppose `PaymentOperations` has:

```java
public PaymentReceipt authorize(UUID orderId) { /* ... */ }

public PaymentReceipt authorize(UUID orderId, String currency) { /* ... */ }
```

Two methods share the same name with different parameters. When reading `module.method`, inspect the **actual string** emitted by the convention to see whether it shows the full signature. Do not rely solely on the name `authorize` to conclude which overload ran if metadata lacks distinguishing details. When necessary, add intentional spans/events or inspect logs/traces at the right execution point.

### Interface and Implementation Case

```java
public interface PaymentOperations {
    PaymentReceipt authorize(UUID orderId);
}
```

```java
@Service
class DefaultPaymentOperations implements PaymentOperations {
    @Override
    public PaymentReceipt authorize(UUID orderId) {
        return new PaymentReceipt(orderId, true);
    }
}
```

This is an **alternative design** to the `PaymentOperations` class example above—do not put two declarations with the same name in one project. When an application uses interface proxies (JDK) or class proxies, how tools identify the invoked method can be affected by proxy style. Therefore, prioritize the **actual relationship between invocation and module** rather than assuming `module.method` must contain the implementation class name.

## 5. Conditions for a Method to Be Observed

Spring Modulith uses observability infrastructure (including `ModuleObservabilityBeanPostProcessor` and Spring AOP interception) to decorate **Spring components belonging to an application module's API**. Practical conditions to check:

| Condition | Why it matters |
| --- | --- |
| Module is detected properly | Needed to know which module owns the bean |
| Bean belongs to the exposed API | Entry point meaningful as inter-module communication |
| Bean lives in the Spring container | Manually `new`-instantiated objects receive no Spring bean instrumentation |
| Modulith observability is on the runtime classpath | Registers the module entry instrumentation components |
| Method is called through interceptable Spring AOP path | Self-invocation, `private`, and some `final` methods bypass proxies |
| Code path actually executes | Without an invocation there is no span for that method |
| Tracer/exporter/backend/sampling are active | Otherwise observations will not appear as spans in tracing tools |

### Illustrative Dependencies for Spring Boot 4.x and Spring Modulith 2.2.x

One way to enable Modulith Actuator and observability:

```groovy
// build.gradle (Groovy DSL)
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')

    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    // Runtime support: Modulith Actuator and module observability.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // OpenTelemetry tracing example on Spring Boot 4.x.
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
```

If you only want instrumentation, you can use the version-appropriate `spring-modulith-observability-core` instead of the Insight starter. Use a BOM compatible with your project's Spring Boot version; Spring Boot 3.x uses different tracing starter/exporter artifacts than the Boot 4.x example.

Illustrative local configuration, assuming an OpenTelemetry collector or OTLP HTTP receiver backend is running:

```yaml
# src/main/resources/application.yml
management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "http://localhost:4318/v1/traces"
```

`probability: 1.0` makes requests easy to see while learning and testing; production usually reduces sampling according to volume and cost. The trace exporter and trace backend are **separate** components; merely adding Modulith instrumentation does not make a dashboard appear on its own.

### When a Method Does Not Create a Separate Module Entry Span

```java
@Service
public class PaymentOperations {

    public void authorize() {
        validate();    // Self-invocation within instance.
    }

    public void validate() {
        // This method still runs.
    }
}
```

When calling `authorize()` through the Spring proxy, interception can record `authorize`; calling `this.validate()` does not pass through the proxy automatically, so it does not produce a second module entry span by default. Also note that Java `public` is only a class/method visibility modifier; whether it belongs to the **Spring Modulith API** and gets proxied/instrumented is a separate question.

## 6. How Does `module.invocation-type` Indicate How the Method Was Called?

According to Modulith documentation, `module.invocation-type` distinguishes at least two forms: **`bean`** and **`event listener`**.

### 6.1. Spring Bean Call

With `OrderFacade.place() → PaymentOperations.authorize()` in section 3, `module.invocation-type` for the `payment` entry point typically belongs to the `bean` group. `module.method` describes the method called via the bean.

### 6.2. Event Listener Call

Suppose `order` publishes an event:

```java
// com/acme/shop/order/OrderPlaced.java
package com.acme.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

`inventory` receives the event via a Spring listener:

```java
// com/acme/shop/inventory/InventoryListener.java
package com.acme.shop.inventory;

import com.acme.shop.order.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryListener {

    @EventListener
    public void on(OrderPlaced event) {
        reserveStock(event.orderId());
    }

    private void reserveStock(java.util.UUID orderId) {
        // Illustrative business logic.
    }
}
```

When Spring dispatches `OrderPlaced` and Modulith recognizes this as an **event listener invocation**, the module entry observation of `inventory` can report:

```text
module.identifier  = "inventory"
module.invocation-type = "event listener"
module.method       ≈ "InventoryListener.on(OrderPlaced)"
```

The `module.method` value here remains an **illustrative description**, not a guaranteed literal string. `reserveStock()` runs inside the listener without generating an extra module entry span on its own.

The two invocation types convey two distinct meanings:

| Attribute | `bean` | `event listener` |
| --- | --- | --- |
| Entry point | Method on an instrumented Spring bean | Method invoked by the event infrastructure |
| Business signal | Another module directly requests a capability | An event triggers processing in a receiving module |
| `module.method` | Invoked API method | Invoked listener method |
| Relationship to HTTP request | Usually nests cleanly in the request trace when synchronous | May be synchronous, asynchronous, or retried at another time |
| What it does not prove | The bean was called on every other request | Every event processed successfully without duplication |

According to the `ObservedModule` API, `isEventListenerInvocation(MethodInvocation)` detects this invocation type. For a specific version and event mechanism, inspect real observations; not every event-triggered piece of code automatically becomes a child span in the same trace.

## 7. Reading a Trace Tree Properly

Illustrative trace tree example:

```text
trace: order request #123 (illustrative)
HTTP POST /orders                      220 ms
└── order.place                      180 ms  [module.method ≈ OrderFacade.place]
    ├── payment.authorize             80 ms  [module.method ≈ PaymentOperations.authorize]
    │   └── HTTP call payment gateway  60 ms  [separate infra span, if present]
    └── SQL INSERT orders              20 ms  [JDBC span, if present]
```

In this example:

1. **Parent/child** shows execution relationships carrying trace context. If `order` calls `payment` synchronously on the same trace, the `payment` module span can sit underneath `order`.
2. **Duration** of a span measures the observation window wrapping the call, which may include child calls and wait times. Never directly sum nested span durations to compute request latency, as that **double-counts** time.
3. **`module.method`** helps pinpoint the exact method at the module entry point in this trace, without showing every statement or helper method executed inside.
4. **Infrastructure spans** such as HTTP clients, JDBC, or message producers can appear below module spans if corresponding instrumentation is enabled.
5. **Errors and exceptions** require cross-checking span status, logs, and error-handling paths; `module.method` alone carries no business success/failure outcome.

### Comparing Against the Module Graph

```mermaid
flowchart TB
    subgraph Static["Static model"]
        O["order"] -->|"USES_COMPONENT"| P["payment"]
    end
    subgraph Runtime["Trace of a request"]
        OS["order.place()"] -->|"Executed call"| PS["payment.authorize()"]
        PS --> M["module.method"]
    end
```

The module graph shows the `order → payment` edge even before any request calls `payment`. A trace appears only when execution genuinely crosses an instrumented point and the trace is collected. If the graph shows a dependency while a trace lacks the corresponding module span, you cannot yet conclude the graph is wrong.

## 8. Module Methods in Asynchronous Processing and Context Propagation

A business application often publishes an event after updating state. That event may be handled immediately on the current thread, or run on an executor, in another transaction, or even replay after a restart.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as order (thread A)
    participant P as payment (thread A)
    participant I as inventory (thread B)
    C->>O: POST /orders
    O->>P: authorize(orderId)
    P-->>O: accepted
    O-->>I: publish OrderPlaced
    Note over O,I: Listener may run async, trace context needs propagation
    I->>I: on(OrderPlaced)
```

**An event listener can execute without showing its span underneath the original request.** The cause usually lies not in `module.method`, but in job lifecycle and context:

- If the listener runs **synchronously**, with proper instrumentation/tracing, the span has a chance to land inside the publisher's trace.
- If the listener runs **asynchronously**, trace context may not propagate to the new thread/executor. Configure Micrometer Context Propagation or an appropriate `TaskDecorator`.
- If using `@ApplicationModuleListener`, the listener usually runs asynchronously in a new after-commit transaction. In systems using the Event Publication Registry, retries or republications after a restart can produce separate traces.
- For work retried long afterward, use a **business correlation ID** (such as event/order ID subject to sensitive-data controls) to link traces with separate lifecycles. Every retry does not have to preserve one single trace ID.

Example replacing a synchronous listener with Spring Modulith's transactional event handler style:

```java
import com.acme.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryEventHandler {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Handle event in a separate transaction after source transaction.
    }
}
```

The snippet above only illustrates the listener signature. To run completely, it requires transaction infrastructure, async execution, and project-level event publication configuration; the publisher should emit the event inside a transaction if relying on after-commit semantics. Never confuse seeing a listener's `module.method` with proving the event was durably handled or succeeded.

## 9. Workflow for Verifying `module.method` in a Real Application

Perform this in a local or staging environment with a configured trace backend and proper access controls.

| Step | Action | What to verify |
| --- | --- | --- |
| **1** | Inspect module graph or `/actuator/modulith` | `order` and `payment` are recognized accurately; `order` depends on `payment` API bean |
| **2** | Inspect package and Spring bean | `PaymentOperations` sits in the module API and is Spring-managed |
| **3** | Check dependencies | Compatible Modulith observability and Micrometer tracer/exporter present |
| **4** | Send a test request passing through `authorize` | Whether the code path actually ran; whether the request succeeded or failed |
| **5** | Open the trace in the backend | `payment` module span present with matching `module.identifier` and `module.method` |
| **6** | Inspect parent/child and duration | Is `authorize` nested under `place`; which child spans consume time |
| **7** | Exercise the event/async path | Does the listener have `module.method`; does the span stay in the same trace or need correlation |
| **8** | Cross-check logs and event metrics | Never infer listener success or event volume solely from `module.method` |

### Investigation Example for a Request

Suppose `POST /orders` returns `200`, yet no `payment` span appears. Check sequentially:

1. **Actual invocation:** Did the request actually pass through `payment.authorize`, or did a branch skip payment?
2. **Proper bean:** Was `PaymentOperations` obtained from the Spring container or instantiated manually?
3. **Instrumented entry point:** Is the bean in the module API, going through a proxy, and intercepted?
4. **Dependencies:** Is `spring-modulith-observability-core` or `starter-insight` on the runtime classpath?
5. **Tracing:** Are the tracer, OTLP exporter, receiver endpoint, sampling, and backend working?
6. **UI display:** Is the trace backend filtering by the wrong attribute name, time window, or service name?

Sometimes the span exists, yet the UI groups by a service/operation name other than `module.method`. Open **span attributes** before concluding data is missing.

## 10. Common Limitations and Misconceptions

| Statement | True or false? | Explanation |
| --- | --- | --- |
| "`module.method` lists every method in a module." | **False** | It describes the method at an observed entry invocation |
| "Seeing an `authorize` span proves `validateOrderId` ran." | **Depends on code** | In section 3's example that follows from implementation; the span itself does not trace individual statements or branches |
| "Any `@Service` Spring bean gets a module span." | **False** | It must belong to the module API and be instrumented |
| "Missing method span means the method never ran." | **False** | Could be an internal method, self-invocation, missing tracer/exporter, sampling, or propagation failure |
| "`module.method` is a good metric tag for attaching every request ID." | **False** | It is already a high-cardinality observation key; adding dynamic IDs to metric tags explodes cardinality |
| "`module.method` proves the transaction committed." | **False** | Must cross-check exceptions/status, transactions, logs, and business state |
| "If the module graph has `USES_COMPONENT`, a child span always appears." | **False** | Graph is static; spans depend on runtime execution and instrumentation |
| "Event listener spans always land in the publisher's trace." | **False** | Async execution, retries, and restarts can split traces; context propagation/correlation is needed |

### Using `module.method` Responsibly

Prefer values describing application-level methods, avoiding user data or secret identifiers in conventions. For example, `authorize(UUID)` can be useful technical metadata; embedding `orderId=...` into span names or metric tags risks leaking data or inflating cardinality unnecessarily. Never use **distinct `module.method` counts** as a substitute for rate, error, or latency metrics; configure dedicated metrics for SLIs/SLOs.

## 11. Self-Check Exercises

Assume an application contains:

```text
com.example.booking
├── BookingApplication.java
├── booking
│   ├── BookingFacade.java          # @Service, API package
│   └── internal
│       └── BookingValidator.java   # @Component, internal
├── pricing
│   ├── PricingOperations.java      # @Service, API package
│   └── Quote.java                   # record, API package
└── notification
    └── BookingNotifier.java        # @Component, @EventListener
```

Execution flow:

1. HTTP controller calls `BookingFacade.reserve()` via a Spring bean.
2. `reserve()` calls `PricingOperations.quote()` via an injected Spring bean.
3. Inside `quote()`, `this.checkInput()` is called.
4. `BookingFacade` publishes `BookingReserved`, and `BookingNotifier.on()` handles it.

**Questions:**

1. Which methods are likely recorded as `module.method` on module entry spans?
2. Does `this.checkInput()` create its own separate module span? Why or why not?
3. `Quote` is a public API record. Is there a separate module entry span for `Quote`'s constructor?
4. If the listener runs asynchronously, what must you check when `BookingNotifier.on()` appears in another trace?
5. State one difference between the `booking → pricing` edge in the module graph and a `pricing` span in a request.
6. A trace shows durations `booking.reserve=300 ms` and nested `pricing.quote=120 ms`. Should you add them to get `420 ms` for the request?

**Answer hints:**

1. `BookingFacade.reserve()` and `PricingOperations.quote()` are the clearest candidates; `BookingNotifier.on()` can also be observed as an event listener when corresponding instrumentation is active.
2. Not by default: self-invocation bypasses the Spring AOP proxy; `checkInput()` still runs but normally has no separate module entry span.
3. Not by default: `Quote` is a DTO/record, not an API Spring component with a module entry advisor.
4. Check context propagation, async executor, listener execution timing, retries, and correlation IDs.
5. The graph is a statically analyzed dependency; a span is evidence that a call path occurred in a sampled trace.
6. No: the two spans are nested, so `reserve`'s duration may already include `quote`; adding them directly double-counts time.

## 12. Key Takeaways

**`module.method` identifies the method executed at an application module entry point observed by Spring Modulith.** It bridges API/module graphs with actual execution paths, without representing every Java method inside a module or confirming business outcomes on its own. When investigating a flow, read `module.identifier`, `module.invocation-type`, parent/child structure, duration, error status, and async context together. To verify boundaries, combine **static dependency verification**, the **Actuator module graph**, **module entry spans**, **event metrics**, and **context propagation** according to each signal's proper role.

## References

1. [Spring Modulith 2.2.0 – Production-ready Features: Observability Spans](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): describes `module.method` as "Method executed on a module", along with `module.identifier`, `module.invocation-type`, and `module.name` tags.
2. [Spring Modulith – ModulithObservations.HighKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): `MODULE_METHOD` as a high-cardinality key.
3. [Spring Modulith – ObservedModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ObservedModule.html): `getInvokedMethod(MethodInvocation)`, `format(MethodInvocation)`, and `isEventListenerInvocation(MethodInvocation)`.
4. [Spring Modulith – ModuleObservabilityBeanPostProcessor](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/ModuleObservabilityBeanPostProcessor.html): intercepts Spring components exposed by module APIs.
5. [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracer, exporter, and sampling configuration.
6. [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and cross-thread context propagation.
