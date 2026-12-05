# Conditions for an API Component to Be Instrumented

## 1. Where Does This Lesson Fit?

In the **Enable Observability** chapter, we learn how Spring Modulith produces observability data for interactions between **application modules** in a Spring Boot application. Spring Modulith supports generating module boundary documentation, exposing the module graph via Actuator, recording event metrics, and adding module entry spans for tracing. To use those signals to validate architecture while the system runs, you need to know **which exact Spring components are instrumented** and **when calls to them actually show up in traces**.

Spring Modulith documentation states the core principle:

> When observability is enabled, **Spring components belonging to an application module's API** are decorated with an aspect to intercept invocations and create module entry observations/spans.

Therefore, you cannot assume that *every* `@Service` or `@Component` in the application receives a module span. Nor can you assume that a `public` class or a name appearing in the module graph is necessarily instrumented.

**Learning Objectives**

1. Determine whether a component belongs to an application module's **exposed API**.
2. Identify the conditions required for Spring Modulith to actually instrument a Spring bean.
3. Distinguish between **being instrumented**, **being invoked**, and **seeing a span in the trace backend**.
4. Diagnose cases where spans are missing due to internal beans, calls bypassing proxies, tracing configuration, or async execution.
5. Self-verify a business flow using the module graph, span metadata, event metrics, and tracing.

## 2. Distinguishing Module API from Internal Implementation

Spring Modulith detects application modules from the package structure of a Spring Boot application. Under default detection, direct subpackages below the package containing `@SpringBootApplication` are treated as modules. Example:

```text
com.acme.shop
├── ShopApplication.java
├── checkout
│   ├── CheckoutService.java                  # Public Spring bean of checkout
│   └── internal
│       └── CheckoutRepository.java          # Internal implementation
├── payment
│   ├── PaymentOperations.java                # API Spring bean of payment
│   ├── PaymentReceipt.java                   # API data type, not a bean
│   └── internal
│       ├── PaymentGatewayAdapter.java        # Internal Spring bean
│       └── PaymentRepository.java            # Internal Spring bean
└── inventory
    ├── InventoryService.java
    └── internal
        └── InventoryRepository.java
```

In this model:

- `payment.PaymentOperations` lives in the **root package** of the `payment` module and is a Spring bean. This is the canonical example of an **instrumented API component**.
- `payment.PaymentReceipt` is also a public API type, but it is a data `record`, **not a Spring bean**; it is not automatically instrumented as a component.
- `payment.internal.PaymentGatewayAdapter` may carry `@Service` and be managed by Spring, yet it lives in the internal implementation. By default, it is **not a bean belonging to the module's exposed API**.
- `checkout.CheckoutService` is an API component of the `checkout` module. When external callers enter this component through an appropriate proxy, Spring Modulith can create a span for entering the `checkout` module.

**Note on Java `public`:** A `public` class inside `payment.internal` can still be imported in Java from another module if no additional encapsulation measures are enforced. However, under Spring Modulith boundaries, doing so does not turn it into a valid API or an observed API component.

### Exposed APIs Can Live in a Named Interface

By default, a module's root package is its public API. When you need to expose an additional subpackage, you can declare a **named interface**:

```java
// src/main/java/com/acme/shop/payment/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.payment.api;
```

Suppose `payment.api.PaymentOperations` is a Spring bean inside this named interface; it belongs to `payment`'s exposed API. Modulith can recognize that API entry point for instrumentation under its observability mechanism. This is also how you separate the public contract from internal implementation.

If the `checkout` module wants to restrict dependency access to this API group:

```java
// src/main/java/com/acme/shop/checkout/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "payment::api"
)
package com.acme.shop.checkout;
```

The concepts of **allowed to depend on an API** and **being instrumented** are related, yet not identical. `allowedDependencies` expresses an architectural policy; the observability aspect must be enabled separately and applies only to qualifying Spring components.

## 3. Conditions to Check

Consider **two layers of conditions**: conditions for selecting a bean to instrument, and conditions for an observation to become a visible trace.

| Condition | Role | If Not Satisfied |
| --- | --- | --- |
| **1. Application module is detected** | Spring Modulith identifies the module owning the component | Cannot determine the corresponding module API to attach metadata |
| **2. Component belongs to the module's exposed API** | Selects beans in the root API package or a named interface | Internal components are generally not selected to create module entry spans |
| **3. Instance is a qualifying Spring bean** | Allows the BeanPostProcessor/aspect to participate in bean lifecycle | Manual `new PaymentOperations()` bypasses Spring mechanisms |
| **4. Runtime includes Spring Modulith observability** | Registers instrumentation infrastructure | No module observability aspect exists even if packages are structured properly |
| **5. Call passes through the Spring AOP interception point** | Interceptor recognizes module entry/exit | Self-invocation or unproxyable methods may not produce separate observations |
| **6. Suitable Micrometer observation/tracing is present** | Turns calls into observations and potentially spans | Code executes, but no traces are exported |
| **7. Call path actually runs and trace is sampled/exported** | Allows appearance in backend | No span seen in a request that never crossed the API or was dropped by sampling/exporter |

Conditions 1–5 mainly answer **"is the component/method instrumented and intercepted?"**. Conditions 6–7 answer **"is the span visible?"**. Effective troubleshooting checks them in this order.

### 3.1. How Do the BeanPostProcessor and Aspect Work?

Spring Modulith provides `ModuleObservabilityBeanPostProcessor`. This component operates on Spring beans, identifies beans exposed by application modules, and attaches an interceptor via Spring AOP.

```mermaid
flowchart LR
    A["ApplicationModules<br/>module + API"] --> B["ModuleObservability<br/>BeanPostProcessor"]
    C["Spring Bean<br/>in module API"] --> B
    B --> D["Bean / proxy with observation advisor"]
    E["Caller"] -->|"Call via proxy"| D
    D --> F["Module entry<br/>Micrometer Observation"]
    F --> G["Micrometer Tracing"]
    G --> H["Span → tracing backend"]
```

Key points to understand:

- Spring Modulith does not require you to place `@Observed` manually on **every API method** to create module entry observations once the appropriate instrumentation is enabled.
- Relying on Spring AOP carries proxy limitations: a direct call via `this` to another method on the same object normally bypasses the proxy; `private`, `final`, or non-proxyable methods may also not be intercepted depending on the proxy type.
- Do not infer that a class will have module spans simply because `@ComponentScan` discovers it. **Component scanning** and **module API detection** are two different mechanisms.

## 4. Enabling Instrumentation in Spring Boot

### 4.1. Using the Module Observability Starter

With Spring Modulith **2.2.x** and a compatible Spring Boot line, you can use the starter bundling Actuator + observability:

```groovy
// build.gradle (Groovy DSL)
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')

    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    // Bring Modulith Actuator and observability into runtime.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Example using OpenTelemetry/OTLP with Spring Boot 4.x.
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
```

`spring-modulith-starter-insight` includes Actuator and observability support. As a result, when the application starts, qualifying API components can be wrapped with the module entry interceptor. This starter **does not create a trace backend by itself**: to view traces, you also need a tracer/exporter and a service to store and display them.

> **About versions:** The example uses BOM `2.2.0`, released in November 2026. If your project uses Spring Boot 3.x or another Spring Modulith version, choose compatible dependencies and versions per your project's documentation; observability artifact names changed across Modulith release lines.

### 4.2. Using Observability Only, Without Modulith Actuator

If you only need instrumentation for cross-module interactions without exposing `/actuator/modulith`, declare the runtime dependency directly:

```groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
```

`spring-modulith-observability-core` supplies the instrumentation. To customize conventions or event metrics via Modulith's public API, add `spring-modulith-observability-api` on the compile scope. When using `starter-insight`, there is no need to redeclare dependencies the starter already brings in.

In Spring Modulith **1.x** and early **2.x** releases, the artifact was named `spring-modulith-observability`. Do not copy dependency names from articles written for other versions without checking your BOM.

### 4.3. Configuring a Tracing Exporter for Testing Environments

Spring Boot 4.x example using OTLP HTTP:

```yaml
# application.yml (local/dev environment)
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

- `sampling.probability: 1.0` helps avoid missing traces due to sampling during testing. Production environments typically set a lower rate based on load and cost.
- The OTLP endpoint must point to a **running OpenTelemetry Collector or tracing backend**. Configuring the endpoint alone does not launch a trace receiver.
- Without a compatible Spring Boot tracer/exporter, you may see no spans in Zipkin/Tempo/Jaeger even when Modulith has instrumented the API components.
- Exposing the `/actuator/modulith` HTTP endpoint is not required for Spring Modulith to create module entry observations; the Actuator module graph and instrumentation are related capabilities enabled independently.

## 5. End-to-End Example: Instrumented API Bean

Suppose the `checkout` module sends a payment request to the `payment` module. Place the API bean in the root package `com.acme.shop.payment`:

```java
// com/acme/shop/payment/PaymentOperations.java
package com.acme.shop.payment;

import java.util.UUID;
import com.acme.shop.payment.internal.PaymentGateway;
import org.springframework.stereotype.Service;

@Service
public class PaymentOperations {

    private final PaymentGateway gateway;

    public PaymentOperations(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public PaymentReceipt charge(UUID orderId) {
        return gateway.charge(orderId);
    }
}
```

Here `PaymentGateway` needs a definition. We use an internal interface and internal adapter, since this piece does not need to be exposed in the module API:

```java
// com/acme/shop/payment/internal/PaymentGateway.java
package com.acme.shop.payment.internal;

import java.util.UUID;
import com.acme.shop.payment.PaymentReceipt;

public interface PaymentGateway {
    PaymentReceipt charge(UUID orderId);
}
```

Define the adapter:

```java
// com/acme/shop/payment/internal/PaymentGatewayAdapter.java
package com.acme.shop.payment.internal;

import java.util.UUID;
import com.acme.shop.payment.PaymentReceipt;
import org.springframework.stereotype.Component;

@Component
class PaymentGatewayAdapter implements PaymentGateway {
    @Override
    public PaymentReceipt charge(UUID orderId) {
        // Illustrative: a real system needs payment gateway integration.
        return new PaymentReceipt(orderId, true);
    }
}
```

Public result type:

```java
// com/acme/shop/payment/PaymentReceipt.java
package com.acme.shop.payment;

import java.util.UUID;

public record PaymentReceipt(UUID orderId, boolean successful) {}
```

Caller in another module:

```java
// com/acme/shop/checkout/CheckoutService.java
package com.acme.shop.checkout;

import java.util.UUID;
import com.acme.shop.payment.PaymentOperations;
import com.acme.shop.payment.PaymentReceipt;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final PaymentOperations payments;

    public CheckoutService(PaymentOperations payments) {
        this.payments = payments;
    }

    public PaymentReceipt checkout(UUID orderId) {
        return payments.charge(orderId);
    }
}
```

When a controller invokes `CheckoutService.checkout(orderId)` through a Spring-managed bean, the call from `checkout` to `payment` crosses the `PaymentOperations` API. With proper instrumentation and tracing, you can see module entry spans for both modules.

```text
HTTP POST /checkout/{orderId}
└── checkout: CheckoutService.checkout(...)
    └── payment: PaymentOperations.charge(...)
        └── PaymentGatewayAdapter.charge(...) (internal; no automatic module entry span)
```

**Interpretation:** `PaymentOperations.charge()` is the instrumented entry point at the `payment` boundary. `PaymentGatewayAdapter` is an internal Spring component; although it participates in execution, it does not automatically get its **own module entry span** under the default module API instrumentation policy. You can still observe internal code with other instrumentation, such as `@Observed` or manual spans, if fine-grained measurement is genuinely needed.

> The example focuses solely on boundary observation. Business logic omits exceptions, transactions, retries, idempotency, and real payment processing.

## 6. Which Components Are Instrumented, and Which Are Not?

| Component in module `payment` | Selected for instrumentation by default? | Reason |
| --- | --- | --- |
| `@Service public class PaymentOperations` in root package `payment` | **Likely selected** | It is a Spring bean in the module API |
| `@Component public class PaymentFacade` in named interface `payment.api` | **Likely selected** | Named interface exposes the package containing the component |
| `record PaymentReceipt(...)` in root package | **Not an API component to instrument** | Data type, not a Spring bean |
| `@Service class PaymentGatewayAdapter` in `payment.internal` | **Not under default API rules** | Spring bean, but belongs to internal implementation |
| `@Service public class InternalService` in `payment.internal` | **Not under default API rules** | Java `public` does not equal Modulith API |
| Manually instantiated `new PaymentOperations(...)` | **Bypasses Spring instrumentation** | Not managed as a Spring bean/proxy |
| `@Bean` factory method returning an API component | **Depends on how the bean is registered and what bean type is recognized** | Must verify actual bean type, API location, and proxyability |
| Event listener in a module | **Has dedicated event listener observability** | Inspect the event flow separately; not identical to arbitrary bean methods |

Do not treat this table as an immutable rule across every version or AOP configuration. It is a **diagnostic model** based on Spring Modulith's module API exposure principles. When using `OPEN` modules, named interfaces, custom detection, or custom proxies, component coverage can differ from the default closed module.

## 7. Why `@Service` or `public` Is Not Enough

### Case A — Spring Bean Inside an Internal Package

```java
package com.acme.shop.payment.internal;

import org.springframework.stereotype.Service;

@Service
public class FraudScreeningService {
    public boolean allowPayment() {
        return true;
    }
}
```

This bean is managed by Spring, yet it resides in `payment.internal`. In the **closed module** model, internal packages are not part of the default API. When `PaymentOperations` calls `FraudScreeningService`, you should not expect a new module entry span merely because it carries `@Service`.

Solution when callers in other modules need fraud screening: define an API in `payment` or a named interface, and let the internal class implement it. Do not expose all of `payment.internal` just to get more spans.

### Case B — Public DTO in the API

```java
package com.acme.shop.payment;

public record PaymentRequest(String paymentReference) {}
```

This is a **public API type** useful for cross-module communication, but it has no Spring bean lifecycle. Spring Modulith does not attach a module entry aspect to every record constructor call. Referencing `PaymentRequest` from another module can create a static `DEFAULT` dependency in the module graph; it **does not prove an API component call occurred at runtime**.

### Case C — Self-Invocation Bypassing the Proxy

```java
@Service
public class PaymentOperations {

    public void charge() {
        verifyRisk(); // this.verifyRisk(), does not go through a separate proxy.
    }

    public void verifyRisk() {
        // ...
    }
}
```

When an external caller invokes `charge()` via the proxy, the interceptor can measure `charge()`. However, the direct call to `verifyRisk()` on `this` normally bypasses the Spring AOP proxy, so no second span is created by default. That **does not mean** `verifyRisk()` logic failed to run.

If you need granular visibility inside, consider intentional instrumentation via Micrometer Observation or extracting a dedicated Spring bean when the business boundary genuinely warrants separation. Do not create extra modules just to increase span counts.

### Case D — Unproxyable Methods

With class-based proxies, `final` classes or `final` methods may not be interceptable by CGLIB; `private` methods are likewise not standard AOP interception points. With JDK dynamic proxies, only calls routed through the interface proxy count. Check both the **proxy type** and **whether the method is actually invoked through the proxy** before concluding that observability is broken.

### Case E — Added Observability, Yet Nothing Appears on the Dashboard

When no tracing exporter is enabled, the backend is not running, or sampling drops the request, Modulith may have created observations even though you see no spans in the dashboard. An empty trace can also simply mean the test request never crossed an API component.

## 8. Distinguishing Static Structure from Runtime Traces

An application has two separate planes of reasoning:

```mermaid
flowchart TB
    Code["Java source / bytecode"] --> Model["ApplicationModules"]
    Model --> Graph["Module graph: DEFAULT / USES_COMPONENT / EVENT_LISTENER"]
    Model --> Public["Module API list"]
    Public --> Instrument["API bean instrumentation"]
    Runtime["Actual call via bean"] --> Instrument
    Instrument --> Observations["Micrometer Observation"]
    Observations --> Traces["Traces / module spans"]
```

If `checkout` injects `PaymentOperations`, the module graph can represent the `checkout → payment` dependency under type `USES_COMPONENT`. This is a **static relationship**, existing even when no checkout request is ever invoked.

Only when a request actually enters `PaymentOperations.charge()` through the instrumented proxy does Micrometer Observation capture data from a specific execution; the tracer can then create a span and the exporter can send it to the backend.

| Tool / Signal | Question Answered | Cannot Conclude |
| --- | --- | --- |
| `ApplicationModules.verify()` | Do API/module dependencies follow the rules? | Does not tell latency or call counts |
| `/actuator/modulith` | Which modules exist, and which dependency edges exist? | Does not prove an API was invoked |
| `ModuleObservabilityBeanPostProcessor` | Which Spring API beans can be instrumented? | Does not guarantee a trace will be exported |
| Module entry span | Which API methods executed in a recorded trace? | Does not cover every Java method |
| Event metrics | How many events were published? | Does not prove listeners succeeded |
| Event Publication Registry / logs | Tracks event handling status and errors (if configured) | Does not automatically infer the entire graph |

## 9. What Information Does a Module Entry Span Contain?

Spring Modulith adds the following keys to **module entry observations/spans**:

| Key | Description |
| --- | --- |
| `module.identifier` | Technical identifier of the application module |
| `module.name` | Display name of the module |
| `module.method` | Method at the module entry point |
| `module.invocation-type` | Invocation type, e.g., `bean` or `event listener` |

Illustrative example of a module entry span:

```text
name: payment
attributes:
  module.identifier: payment
  module.name: Payment
  module.method: PaymentOperations.charge
  module.invocation-type: bean
```

This illustrates the **meaning of the attributes**, not a fixed JSON export format. Span names, `module.method` granularity, and metadata structure can vary by convention and Spring Modulith version. Inspect the exact keys/values in traces from your running application.

### Context Propagation for Asynchronous Calls

If `checkout` publishes an event and a listener in `inventory` processes it on another executor, the listener's module entry may be instrumented yet fail to appear as a **child span** of the original request if trace context is not propagated or its lifecycle has ended.

```mermaid
sequenceDiagram
    participant Checkout as checkout (thread A)
    participant Payment as payment (thread A)
    participant Inventory as inventory (thread B)
    Checkout->>Payment: PaymentOperations.charge()
    Payment-->>Checkout: PaymentReceipt
    Checkout-->>Inventory: publish OrderPaid event
    Note over Checkout,Inventory: Async listener may execute after the original transaction completes
    Inventory->>Inventory: on(OrderPaid)
```

**Distinguish three things:** whether the listener is instrumented; whether the listener executes successfully; and whether the listener's span shares the request's trace. Connecting traces across thread handoffs may require Micrometer Context Propagation and an appropriately decorated executor. For durable event handling/retries after restarts, business correlation IDs are typically needed to link separate traces.

## 10. Practical Verification Workflow

Execute in a test application:

1. **Identify modules:** Use the `ApplicationModules` model or `/actuator/modulith` to verify `checkout` and `payment` are detected properly.
2. **Identify API components:** Verify `PaymentOperations` is a Spring bean in a public API package, not inside an unexposed `payment.internal` package.
3. **Check runtime dependencies:** Ensure compatible `spring-modulith-observability-core` or `spring-modulith-starter-insight` is present, and Spring Boot observation/tracing is configured.
4. **Make a real call:** Send a request traversing `CheckoutService.checkout()` and `PaymentOperations.charge()`. Directly calling `new PaymentOperations(...)` in a test is not equivalent to invoking a Spring-managed bean.
5. **Enable testing sampling:** Configure `management.tracing.sampling.probability=1.0` locally and run an appropriate collector/backend.
6. **Inspect traces:** Look for a span with `module.identifier=payment`, `module.invocation-type=bean`, and the corresponding method.
7. **Experiment intentionally:** Move the implementation to an internal package, call a method via `this`, or stop the backend and observe the difference between API bean selection and trace visibility.

### Quick Diagnostic Table

| Symptom | Possibilities to Check | Action |
| --- | --- | --- |
| Module `payment` is missing | Wrong root package for module detection or runtime config differs from tests | Check base package, detection strategy, and production source config |
| `PaymentOperations` bean exists, but no module span | Bean not in exposed API, missing observability dependency, proxy not intercepting | Check package, named interface, dependencies, and call path |
| Span exists for `PaymentOperations.charge`, none for `PaymentGatewayAdapter.charge` | Internal adapter is not an API component | Expected behavior; add separate instrumentation if fine-grained detail is needed |
| No span for `this.verifyRisk()` | Self-invocation through `this` | Understand interceptor scope; use explicit instrumentation if needed |
| Application handles requests fine, but trace backend is empty | Missing or misconfigured exporter/tracer/backend/sampling | Check tracing starter, OTLP endpoint, logs, sampling, and backend |
| Event listener runs, but trace is detached | Missing async context propagation or reprocessed after restart | Configure propagation/correlation ID; inspect event status as well |
| Trace appears, but expected edge is missing from module graph | The two tools inspect different aspects, or module detection diverges | Compare API/packages, source code, `verify()`, and application version |

## 11. Practice Exercise: Predicting Instrumented Components

Suppose a project has the following structure:

```text
com.acme.ticket
├── TicketApplication.java
├── booking
│   ├── BookingFacade.java              # @Service, public
│   ├── BookingResult.java              # record, public
│   └── internal
│       └── BookingValidator.java       # @Component, public
├── notification
│   ├── api
│   │   ├── package-info.java           # @NamedInterface("api")
│   │   └── NotificationOperations.java # @Service, public
│   └── internal
│       └── EmailSender.java            # @Component, public
└── analytics
    └── AnalyticsService.java           # @Service, public
```

Answer these questions:

1. Are `BookingFacade`, `BookingResult`, `BookingValidator`, `NotificationOperations`, `EmailSender`, and `AnalyticsService` API components eligible for instrumentation by default?
2. If `BookingFacade` injects `NotificationOperations` and calls it via the Spring proxy, what conditions must hold to see a `notification` span?
3. If `NotificationOperations` calls `this.sendEmail()`, should you expect two separate module entry spans for the two methods by default?
4. If the `notification` span does not appear in the backend yet the request returns the right response, which factors should you check first?
5. Does referencing `BookingResult` from the `analytics` module automatically create a module entry span in `booking`?

**Answer hints:**

- `BookingFacade` and `AnalyticsService` are Spring beans in root module APIs; `NotificationOperations` is a Spring bean in an exposed named interface, so they can be instrumented. `BookingResult` is only a data type. `BookingValidator` and `EmailSender` belong to internal packages and are not part of the default API.
- To see the `notification` span, you need runtime instrumentation, a Spring-managed bean/proxy, an actual invocation, and a properly configured/sampling tracer/exporter/backend.
- Self-invocation normally bypasses the Spring AOP proxy, so no separate module span is created for the self-invoked method by default.
- Check the API package, observability dependency, proxy type/call path, sampler, exporter, and backend.
- Referencing `BookingResult` is a data-type dependency that may appear as `DEFAULT` in the module graph; by itself it does not create a module entry span.

## 12. Summary

The rule to remember is: **Spring Modulith instruments Spring components belonging to an application module's exposed API**, via its runtime infrastructure and appropriate interception mechanisms. An internal bean, a public DTO, or a call bypassing proxies may have no module entry span. Even when a bean is instrumented, a trace only appears on a dashboard when the method executes and the tracing/exporter/sampling pipeline is working.

Therefore, when verifying modular architecture in production, read the **module graph** to understand static relationships, use **module entry spans** to confirm calls occurred, **event metrics** to track event publication activity, and **context propagation** to maintain or correlate traces across asynchronous processing.

## References

1. [Spring Modulith – Production-ready Features, Observing Application Modules](https://docs.spring.io/spring-modulith/reference/production-ready.html): conditions for instrumenting module API Spring components, observability dependencies, and module entry tags.
2. [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module APIs, internal packages, named interfaces, `@ApplicationModule`, and module detection.
3. [Spring Modulith – `ModuleObservabilityBeanPostProcessor` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/ModuleObservabilityBeanPostProcessor.html): BeanPostProcessor that decorates API components with an interceptor.
4. [Spring Modulith – `ObservedModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ObservedModule.html): `exposes(...)`, `getObservedModuleType(...)`, and identifying event listener invocations.
5. [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, exporter configuration, sampling.
6. [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and context propagation.
