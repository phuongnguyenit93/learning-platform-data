# ObservationHandler and Where Lifecycle Events Are Received

## 1. What Problem Does ObservationHandler Solve?

In the **Observation API** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we explore how Spring Modulith helps generate application module boundary documentation and observe interactions across parts of a Spring Boot application. The **module graph** and **Actuator** describe structure and dependencies; **Micrometer Observation** creates measurement points when business logic executes; and **`ObservationHandler`** is the component that **receives lifecycle signals** from those measurements to produce metrics, traces, or additional behavior.

Suppose an order flow passes through the `order` and `payment` modules. To know when a call entering the `payment` module API starts, finishes, errors, or sits inside the current scope, two distinct roles are needed:

1. **Observation producer (instrumentation):** Spring Modulith instruments Spring components belonging to module APIs, or business code creates an Observation manually via `ObservationRegistry`.
2. **Lifecycle receiver (`ObservationHandler`):** Micrometer notifies `onStart`, `onStop`, `onError`, `onEvent`, and scope callbacks; matching handlers can record timers, create spans, write logs, or perform additional processing.

A single instrumentation point can serve **multiple observability modes**. There is no need to write separate timing logic and span-creation logic in every business method; the handlers registered in the registry determine how emitted data is processed.

**Learning objectives:** After this lesson, you will be able to explain the lifecycle of an `Observation`, write and register an `ObservationHandler`, understand when callbacks fire, distinguish Micrometer `Observation.Event` from Spring Modulith domain events, and verify what handlers receive in an application with module spans, event metrics, and async processing.

## 2. Components in the Observation Pipeline

```mermaid
flowchart TD
    A["Spring Modulith instrumentation<br/>or manually created Observation"] --> O["Observation + mutable Context"]
    R["ObservationRegistry"] --> O
    O --> L["Lifecycle: start / scope / event / error / stop"]
    L --> S["supportsContext(context)"]
    S -->|Supported| H["ObservationHandler"]
    S -->|Not supported| X["Do not invoke this handler's callbacks"]
    H --> M["Meter handler → metrics"]
    H --> T["Tracing handler → spans"]
    H --> C["Custom handler → logging / checks"]
    M --> MB["MeterRegistry / metrics backend"]
    T --> TB["Tracer / exporter / trace backend"]
```

| Component | Responsibility | Should Not Be Confused With |
| --- | --- | --- |
| `Observation` | Represents an observed region of work; has a lifecycle of start, scope, optional events, error, and stop | Not itself a Prometheus metric or OpenTelemetry span |
| `Observation.Context` | Holds name, key-values, errors, and extra data for handlers; mutable across the lifecycle | Not Spring's `ApplicationContext`, and not persistent storage |
| `ObservationRegistry` | Stores predicate, convention, filter, and handler configurations applied to Observations | Not `MeterRegistry` storing counters/timers |
| `ObservationHandler` | Receives callbacks when an Observation changes state | Does not automatically emit Modulith domain events |
| `MeterRegistry` | Manages meters (counters, timers, gauges, etc.) in the application | Does not manage `Observation.Scope` |
| Tracer/exporter | Converts observation details into spans and ships them | Cannot replace context propagation across threads |

In Spring Boot, the `ObservationRegistry` managed by auto-configuration is usually already configured with the corresponding observation handlers. To share that pipeline, **inject the `ObservationRegistry` bean** instead of creating a fresh empty registry inside a service.

## 3. Callbacks of ObservationHandler

The interface lives in package `io.micrometer.observation`:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

class ExampleHandler implements ObservationHandler<Observation.Context> {
    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }

    @Override
    public void onStart(Observation.Context context) {
        // Observation starts.
    }

    @Override
    public void onScopeOpened(Observation.Context context) {
        // Observation is placed into the current scope.
    }

    @Override
    public void onEvent(Observation.Event event, Observation.Context context) {
        // Observation reported an arbitrary event.
    }

    @Override
    public void onError(Observation.Context context) {
        // An error was reported via observation.error(exception).
    }

    @Override
    public void onScopeClosed(Observation.Context context) {
        // Scope closed, restoring the enclosing scope.
    }

    @Override
    public void onStop(Observation.Context context) {
        // Observation ends.
    }
}
```

Callbacks have default implementations so you can override only what you need; you do not have to implement all of them.

| Callback | Corresponding Trigger | Typical Action |
| --- | --- | --- |
| `supportsContext(context)` | Micrometer checks whether this handler supports the observation type/context | Filter handler by `Context` or observation kind |
| `onStart(context)` | `observation.start()` | Start timing, initialize state, create span |
| `onScopeOpened(context)` | `observation.openScope()` | Set active context, e.g., current span/thread-local |
| `onEvent(event, context)` | `observation.event(Observation.Event.of(...))` | Record an annotation/event within an observation |
| `onError(context)` | `observation.error(exception)` | Mark error, classify exception, attach error to span |
| `onScopeClosed(context)` | `Observation.Scope.close()` | Restore or clean up thread-local/scope |
| `onStop(context)` | `observation.stop()` | Finalize timer, end span, dispatch data |

`onScopeReset(context)` also exists in some Micrometer APIs, but it is a callback tied to deprecated scope-reset operations; **do not rely on it for new code**.

### A Typical Timeline

```mermaid
sequenceDiagram
    participant Code as Business code
    participant Obs as Observation
    participant Reg as ObservationRegistry
    participant H as ObservationHandler
    Code->>Obs: createNotStarted(name, registry)
    Code->>Obs: start()
    Obs->>Reg: notify lifecycle
    Reg->>H: onStart(context)
    Code->>Obs: openScope()
    Reg->>H: onScopeOpened(context)
    Code->>Obs: event(Event.of("authorized"))
    Reg->>H: onEvent(event, context)
    opt Exception reported
        Code->>Obs: error(exception)
        Reg->>H: onError(context)
    end
    Code->>Obs: scope.close()
    Reg->>H: onScopeClosed(context)
    Code->>Obs: stop()
    Reg->>H: onStop(context)
```

The diagram shows **one simple execution branch**. In reality, an `Observation` can open multiple scopes, emit multiple `Observation.Event` instances, or emit none. An observation stopping does not automatically mean every scope was managed properly: the author must close opened scopes.

### Do Not Equate start/stop with Scope

- `start()` opens the **observation lifecycle**. It does not necessarily make the observation the thread's *current observation*.
- `openScope()` places the observation into the **current context**; tracing handlers typically use this to manage the current span. Scopes can be opened/closed multiple times before the observation stops.
- `scope.close()` ends a **single scope activation**; it does not stop the observation itself.
- `stop()` ends the observation and fires the final callback; this can happen after the scope has closed.

With nested observations, closing the child observation's scope restores the parent observation's scope. Forgetting to close a scope easily leaks context onto subsequent tasks on the same thread.

## 4. Writing an ObservationHandler to Observe Lifecycle Events

The following example creates a diagnostic handler for the `shop.payment.authorize` operation. The handler logs only **observation name, event type, and error type** at DEBUG level, avoiding user IDs or full exception messages.

```java
// com/acme/shop/observability/PaymentLifecycleHandler.java
package com.acme.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class PaymentLifecycleHandler
        implements ObservationHandler<Observation.Context> {

    private static final Logger log =
            LoggerFactory.getLogger(PaymentLifecycleHandler.class);

    private static final String OBSERVATION_NAME =
            "shop.payment.authorize";

    @Override
    public boolean supportsContext(Observation.Context context) {
        return OBSERVATION_NAME.equals(context.getName());
    }

    @Override
    public void onStart(Observation.Context context) {
        log.debug("Observation started: {}", context.getName());
    }

    @Override
    public void onScopeOpened(Observation.Context context) {
        log.debug("Observation scope opened: {}", context.getName());
    }

    @Override
    public void onEvent(Observation.Event event, Observation.Context context) {
        log.debug("Observation event: {} / {}", context.getName(),
                event.getName());
    }

    @Override
    public void onError(Observation.Context context) {
        Throwable error = context.getError();
        log.debug("Observation error: {} / {}", context.getName(),
                error == null ? "unspecified" : error.getClass().getSimpleName());
    }

    @Override
    public void onScopeClosed(Observation.Context context) {
        log.debug("Observation scope closed: {}", context.getName());
    }

    @Override
    public void onStop(Observation.Context context) {
        log.debug("Observation stopped: {}", context.getName());
    }
}
```

In Spring Boot with Actuator/Micrometer Observation auto-configuration, **`ObservationHandler` beans are automatically registered into the Boot-managed `ObservationRegistry`**. Therefore, you usually **do not need** to call `registry.observationConfig().observationHandler(...)` again for the bean above; duplicate registration can produce duplicate callbacks.

`supportsContext()` in this example filters **a custom-named business observation**. Observation names generated by Spring Modulith for module entries **do not necessarily match** `shop.payment.authorize`. For a handler to catch Spring Modulith observations, inspect the actual observation name, context type, or convention and write the matching condition; never guess the observation name from a method/module name.

### Why Is supportsContext Needed?

If `supportsContext()` always returns `true`, a custom handler may receive many unrelated observations, including HTTP server, database, messaging, and module entries depending on configuration. That can flood logs or add overhead.

Conversely, an overly strict filter causes the handler to **miss callbacks**, even though the observation is still created and other tracing/metrics handlers operate normally. `supportsContext` only controls the **current handler**; it is not a switch that disables observations across the entire registry.

## 5. Creating an Observation and Triggering Callbacks

The following code injects Spring Boot's `ObservationRegistry` and declares an observation point for payment authorization:

```java
// com/acme/shop/payment/PaymentOperations.java
package com.acme.shop.payment;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class PaymentOperations {

    private final ObservationRegistry registry;

    public PaymentOperations(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void authorize(UUID orderId) {
        Observation observation = Observation.createNotStarted(
                "shop.payment.authorize", registry)
                .lowCardinalityKeyValue("payment.operation", "authorize");

        observation.observe(() -> {
            validate(orderId);
            observation.event(Observation.Event.of("validated"));

            // Example: call payment gateway and update data.
            observation.event(Observation.Event.of("authorization.requested"));
        });
    }

    private void validate(UUID orderId) {
        if (orderId == null) {
            throw new IllegalArgumentException("orderId must not be null");
        }
    }
}
```

`observation.observe(Runnable)` manages the essential operations: starting the observation, opening the scope, running the lambda, reporting errors if an exception occurs, closing the scope, and stopping the observation. Hence, we **do not need to call `start()`/`stop()` manually** around `observe()`.

When `authorize(validId)` succeeds, the handler from Section 4 may log a DEBUG sequence roughly like:

```text
Observation started: shop.payment.authorize
Observation scope opened: shop.payment.authorize
Observation event: shop.payment.authorize / validated
Observation event: shop.payment.authorize / authorization.requested
Observation scope closed: shop.payment.authorize
Observation stopped: shop.payment.authorize
```

This is a **simplified ordering illustration**, not a strict guarantee of ordering across different handlers. If `validate(orderId)` throws an exception, the handler receives `onError` when `observe()` reports the error to the observation; afterward, the scope still closes and the observation stops. Do not confuse `onError` with business error state *persisted to the DB or compensated*.

### When You Want Manual Lifecycle Control

```java
Observation observation =
        Observation.start("shop.payment.authorize", registry);

try (Observation.Scope scope = observation.openScope()) {
    authorizePayment();
    observation.event(Observation.Event.of("authorized"));
} catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
```

This snippet illustrates manually invoking the corresponding lifecycle methods; `authorizePayment()` is a hypothetical business method. Use `finally` so `stop()` is never skipped when code throws an exception. To avoid repetitive boilerplate, prefer `observe(...)`.

## 6. How to Register a Handler with ObservationRegistry

### 6.1. In a Spring Boot Application

Spring Boot automatically registers beans of the following types onto the Boot-configured `ObservationRegistry`:

- `ObservationHandler`;
- `ObservationPredicate`;
- `GlobalObservationConvention`;
- `ObservationFilter`.

You can also create an `ObservationRegistryCustomizer` to customize the registry. Therefore, with the `@Component PaymentLifecycleHandler` example, having the bean in the application context is normally sufficient for Boot to handle registration.

If you only want to register a handler under a `dev` profile:

```java
package com.acme.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
class ObservationDebugConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(ObservationDebugConfiguration.class);

    @Bean
    @Profile("dev")
    ObservationHandler<Observation.Context> observationDebugHandler() {
        return new ObservationHandler<>() {
            @Override
            public boolean supportsContext(Observation.Context context) {
                return true;
            }

            @Override
            public void onStart(Observation.Context context) {
                log.debug("OBS START {}", context.getName());
            }

            @Override
            public void onStop(Observation.Context context) {
                log.debug("OBS STOP {}", context.getName());
            }
        };
    }
}
```

**This is an alternative** to the handler in Section 4 when broader debugging is needed; declaring both in a project is not required. `supportsContext=true` can produce heavy logging, so only enable the corresponding profile in non-production environments.

### 6.2. Pure Micrometer Without Spring Boot

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
        .observationHandler(new ExampleHandler());

Observation.createNotStarted("example.operation", registry)
        .observe(() -> System.out.println("Doing work"));
```

In the snippet above, `ExampleHandler` is the class defined in Section 3. This is a **pure Micrometer** example: the registry is not managed by Boot, so the handler must be registered directly. In a real Spring Boot service, creating a new registry like this detaches observations from auto-configured tracing/metrics and keeps data off dashboards.

## 7. Observation.Context as Shared Lifecycle Data

`Observation.Context` is a mutable container for metadata and state shared across callbacks of the same observation. Micrometer lets the context store data by key:

```java
// Conceptual snippet inside an ObservationHandler, not a bean constructor.
private static final String START_NANOS = "sample.start.nanos";

@Override
public void onStart(Observation.Context context) {
    context.put(START_NANOS, System.nanoTime());
}

@Override
public void onStop(Observation.Context context) {
    Long startedAt = context.get(START_NANOS);
    if (startedAt != null) {
        long elapsedNanos = System.nanoTime() - startedAt;
        // Could log debug info or update a Timer if truly needed.
    }
}
```

This is an example **snippet inside a class implementing `ObservationHandler`** (not a standalone Java file). For measuring duration in production, **prefer the standard meter handler** and `Timer`, as they handle time units, tags, and exporters properly. Avoid writing another timer manually for the same observation when Boot already has a meter handler, as that creates **duplicate measurement**.

### Low-Cardinality and High-Cardinality Key-Values

```java
Observation observation = Observation.createNotStarted(
        "shop.payment.authorize", registry)
    .lowCardinalityKeyValue("payment.operation", "authorize")
    .highCardinalityKeyValue("payment.request.ref", "opaque-reference");
```

| Type | Example | Where Should It Go? |
| --- | --- | --- |
| Low cardinality | `payment.operation=authorize/capture/refund` | Metrics and traces |
| High cardinality | A per-request correlation ID (if permitted) | Primarily traces, with access control and sensitive-data checks |
| Unsuitable as metric tag | Email, phone number, unbounded `orderId`/UUID | Avoid due to high cardinality and data exposure risks |

Key-values added at different points in the lifecycle can affect what handlers read. According to Micrometer documentation, `ObservationFilter` runs before `onStop` callbacks and can modify context before stop. For meters tracking in-flight tasks from `onStart`, tags appearing only after `start()` cannot retroactively attach to an already initialized meter.

## 8. How Do Standard Handlers Create Metrics, Traces, and Logs?

### 8.1. Meter Handler

Micrometer provides `DefaultMeterObservationHandler`. When registered on a registry, it can turn the observation lifecycle into:

| Signal | Typical Meter | Recording Point |
| --- | --- | --- |
| Operation duration | `Timer` with observation name | At `stop()` |
| Observation event | `Counter` by observation/event name | At `Observation.event(...)` |
| Active task duration | Optional `LongTaskTimer` | Starts at `start()` and ends at `stop()` |

A pure Micrometer example illustrating **a handler actually receiving lifecycle callbacks and producing meters**:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

MeterRegistry meterRegistry = new SimpleMeterRegistry();
ObservationRegistry observationRegistry = ObservationRegistry.create();

observationRegistry.observationConfig().observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry).build());

Observation observation = Observation.createNotStarted(
        "shop.payment.authorize", observationRegistry)
        .lowCardinalityKeyValue("payment.operation", "authorize");

observation.observe(() -> {
    observation.event(Observation.Event.of("validated"));
});

long operations = meterRegistry
        .get("shop.payment.authorize")
        .timer()
        .count(); // 1

double events = meterRegistry
        .get("shop.payment.authorize.validated")
        .counter()
        .count(); // 1.0
```

This is a **standalone Micrometer illustration**: the timer and counter are produced by `DefaultMeterObservationHandler` callbacks. In Spring Boot, you normally do not wire this handler manually because Boot provides appropriate meter/tracing auto-configuration. And **the `Observation.Event` counter in this example is not Spring Modulith's `module.events.published` domain event counter**.

### 8.2. Tracing Handler

Micrometer Tracing provides `TracingObservationHandler` implementations tying together the tracer, spans, and current context. A tracing handler can:

1. Create/receive a span when the observation starts.
2. Put the span into current scope on `openScope()`.
3. Record errors/events onto the span on the corresponding callbacks.
4. Finish the span when the observation stops.

To view spans in Zipkin, Grafana Tempo, Jaeger, or another backend, you need a tracer, exporter, receiving endpoint, sampling, and proper access setup. `ObservationHandler` is only one link in the pipeline; **receiving callbacks does not guarantee traces were exported successfully**.

### 8.3. Should Custom Handlers Log or Call External Systems?

Keep handlers lightweight, non-blocking, and restricted in what they record. Callbacks may run **inline on the request thread**, directly impacting latency. Avoid slow network calls, new business transactions, or triggering recursive observation loops inside every `onStart`/`onStop`.

If you need durable audit logs, design a dedicated pipeline with retry/idempotency policies; **a debug lifecycle handler does not replace a transaction log**.

## 9. Distinguishing Observation.Event from Spring Modulith Domain Events

Both share the word "event," but belong to different abstraction layers:

| Aspect | `Observation.Event` | Domain/application event |
| --- | --- | --- |
| Publishing API | `observation.event(Observation.Event.of("validated"))` | `ApplicationEventPublisher.publishEvent(new OrderPlaced(...))` |
| Meaning | Marks an arbitrary milestone in **an observation's lifecycle** | Sends a business message to listeners |
| Receiver | `ObservationHandler.onEvent(event, context)` | Spring `@EventListener`, `@TransactionalEventListener`, `@ApplicationModuleListener` |
| Opens its own transaction? | No | Depends on listener type, transaction, and executor |
| Increments `module.events.published`? | No under Spring Modulith's domain event mechanism | Spring Modulith event metrics can record instrumented events |
| Purpose | Add trace annotations or observation event meters | Decouple modules, trigger business processing |

### Two Independent Flows Can Coexist

```mermaid
sequenceDiagram
    participant Pay as PaymentOperations
    participant Obs as Micrometer Observation
    participant OH as ObservationHandler
    participant Pub as Spring ApplicationEventPublisher
    participant Lis as OrderPaidListener
    Pay->>Obs: event("authorized")
    Obs->>OH: onEvent(Observation.Event, context)
    Pay->>Pub: publishEvent(OrderPaid)
    Pub->>Lis: on(OrderPaid)
    Note over Obs,Lis: ObservationHandler's onEvent is not a business listener
```

The `onEvent` callback does not carry `OrderPaid` under Spring `ApplicationEventPublisher` semantics. If code publishes a domain event, an observation handler may see the listener's module entry observation **if** the corresponding instrumentation is active, not because the handler "received" the domain event directly.

This distinction is crucial when interpreting **event metrics**: `module.events.published` measures publication activity at the Modulith layer, whereas Micrometer's `onEvent` is a callback tied to **`Observation.Event`**.

## 10. Where Does Spring Modulith Create Observations?

Spring Modulith can instrument **Spring components belonging to an application module's API** to produce module entry observations/spans for calls crossing recognized boundaries. For example:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   └── OrderOperations.java        # order API bean
├── payment
│   ├── PaymentOperations.java      # payment API bean
│   └── internal
│       └── GatewayAdapter.java     # internal payment bean
└── inventory
    └── InventoryListener.java      # Handles OrderPlaced
```

Suppose `order` injects the `PaymentOperations` Spring bean and calls `authorize()`. Modulith can create an observation at the `payment` module entry point. At that moment, **Micrometer handlers configured in the same `ObservationRegistry`** receive this observation's lifecycle; tracing handlers create spans, while metrics handlers can record metrics per the corresponding convention.

Module entry spans carry typical keys:

| Key | Interpretation |
| --- | --- |
| `module.identifier` | Module ID such as `payment` |
| `module.name` | Module display name |
| `module.invocation-type` | Invocation kind, such as `bean` or `event listener` |
| `module.method` | Method executed at module entry |

`module.method` is a high-cardinality observation key; when analyzing traces, it helps identify which method was instrumented. Avoid blindly turning it into a high-cardinality metric tag.

### Enabling Module Observability Support

Gradle example for compatible Spring Boot and Spring Modulith versions:

```groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

`spring-modulith-starter-insight` brings in Modulith Actuator and observability; exporting traces to a backend also requires **Micrometer Tracing + exporter** matching your Spring Boot generation. If you do not need Modulith Actuator, you can use the compatible `spring-modulith-observability-core` dependency.

**Note:** Module names in traces depend on package/module detection; a `@Service` bean inside `payment.internal` does not automatically become an instrumented module entry API. And a dependency appearing in the module graph does not prove the method was invoked during a given request.

### How Do Custom Handlers See Modulith Observations?

`ObservationHandler<Observation.Context>` can receive supported observations from the registry. In a real application, confirm:

1. Modulith instrumentation is registered at runtime and API beans are intercepted.
2. Your `ObservationHandler` bean is registered by Spring Boot into the registry used by instrumentation.
3. `supportsContext(context)` does not exclude the observation you want to inspect.
4. A real request actually passed through the module API, rather than just having an edge in the graph.
5. Logging/tracing exporter/sampling settings are not hiding the signal under inspection.

For a custom handler that needs to filter **only Modulith observations**, rely on the actual context/convention present in your version. Do not filter solely by a guessed method name or assume every `Observation.Context` already has the `module.identifier` tag at `onStart`.

## 11. ObservationHandler in Asynchronous Processing

`Observation.Scope` generally relies on the thread's current context. When a Spring Modulith listener runs on another executor, distinguish:

- **Observation created on thread A**, where handlers receive `onStart`.
- **Task handed off to thread B**, which may lack observation/trace context without propagation.
- **Listener on thread B** can still create its own observation if instrumented, but is not guaranteed to become a child span of thread A's request.

```mermaid
sequenceDiagram
    participant Req as HTTP / order (thread A)
    participant H as ObservationHandler
    participant Exec as Async executor
    participant Lis as inventory listener (thread B)
    Req->>H: onStart(order observation)
    Req->>H: onScopeOpened(order observation)
    Req->>Exec: submit(event handling)
    Exec->>Lis: on(OrderPlaced)
    Note over Exec,Lis: Without context propagation, thread B may not see the parent
    Lis->>H: onStart(inventory observation)
    Lis->>H: onStop(inventory observation)
    Req->>H: onScopeClosed / onStop(order observation)
```

**Key point:** Handlers receive lifecycle callbacks for **each observation created**, while **parent-child trace relationships** depend on whether trace context was propagated upon task handoff.

With Spring Boot, you can use Micrometer Context Propagation and configure executors/`ContextPropagatingTaskDecorator` appropriately. When events are persisted and replayed after a restart, the original scope/trace context is gone; a business correlation ID is required to reconcile processing attempts across separate traces.

Never try to keep a single `Observation.Scope` alive across multiple threads or transactions by passing the scope object directly; use framework-supported propagation mechanisms.

## 12. Controlling Handlers with Predicates, Filters, and Conventions

`ObservationHandler` is only one link in the chain. When you want to adjust observation conditions, metric names, or metadata, other extension points exist:

| Extension Point | Question Handled | When to Use |
| --- | --- | --- |
| `ObservationPredicate` | Create a real observation or a no-op? | Drop observations by policy |
| `ObservationConvention` / `GlobalObservationConvention` | What is the observation's name and key-values? | Standardize naming, tags, and measurement semantics |
| `ObservationFilter` | Should Context be modified before stop? | Enrich/adjust metadata at completion |
| **`ObservationHandler`** | What happens on start, event, error, scope, stop? | Record metrics, spans, lifecycle debugging |
| `ObservationRegistryCustomizer` | How is the registry configured? | Add/customize handlers and extension points |

Example predicate dropping observations named `shop.internal.noise`:

```java
import io.micrometer.observation.ObservationPredicate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ObservationPolicyConfiguration {

    @Bean
    ObservationPredicate ignoreNoisyObservation() {
        return (name, context) -> !"shop.internal.noise".equals(name);
    }
}
```

With Spring Boot auto-configuration, this predicate bean is registered on the registry; observations with the excluded name become no-ops and do not fire normal handler callbacks.

**Distinguish:**

- `supportsContext=false`: this handler ignores the observation, while other handlers may still receive it.
- `ObservationPredicate=false`: that observation is suppressed by registry policy.
- `management.observations.enable.*=false` (if supported by your Boot version): disables a group of observations via configuration.
- Missing exporter: observations/callbacks may run, yet no traces arrive at the backend.

## 13. Diagnosing Why a Handler Misses Lifecycle Events

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No `onStart` | Observation not created; code never ran; predicate dropped it; wrong registry | Set a breakpoint at observation creation, inspect `isNoop()` and injected registry |
| `onStart` fires, no `onScopeOpened` | Code only called `start()`, never `openScope()` | Use `observe(...)` or explicitly open/close scope |
| No `onEvent` | `observation.event(...)` never called | Verify the right API; domain `ApplicationEvent` does not call `onEvent` |
| Exception occurs, no `onError` | Caught exception without calling `observation.error(ex)`; not using `observe()` | Report the error to the observation or use `observe(...)` |
| `onScopeClosed` fires, no `onStop` | Scope closed without calling `stop()` | Use `finally` or `observe(...)` |
| Handler receives HTTP observations, no module spans | Missing Modulith instrumentation or bean is not part of module API | Check dependencies, API package, Spring proxy, actual invocation |
| Handler receives excessive callbacks | `supportsContext()` returns `true` for all observations | Narrow by context/observation name once verified |
| Handler logs fire, trace backend is empty | Missing tracer/exporter/backend or dropped by sampling | Verify tracing configuration independently of custom handler |
| Async listener span missing from parent trace | Context not propagated, or retry after transaction/restart | Check executor, task decorator, and correlation ID |
| Metrics/timers duplicated | Same handler registered multiple times or duplicate manual meter | Inspect bean registration and `ObservationRegistryCustomizer` |

### Recommended Experimental Workflow

1. Using Spring Boot's `ObservationRegistry`, register a diagnostic handler with an appropriate `supportsContext`.
2. Call `PaymentOperations.authorize()` with valid input and observe `onStart → onScopeOpened → onEvent → onScopeClosed → onStop`.
3. Call with invalid input; observe `onError` and verify scope still closes and observation still stops.
4. Add a call into another module API to observe the module entry observation created by Spring Modulith.
5. Check `/actuator/modulith` or the module graph to reconcile static boundaries; if a trace backend is available, inspect `module.identifier`, `module.method`, and parent/child spans.
6. Test an asynchronous listener and check trace context; reconcile separate event metrics/registry if the goal is verifying event completion.

## 14. Self-Check Exercise

Given the snippet:

```java
Observation obs = Observation.createNotStarted("checkout.place", registry);
obs.start();

try (Observation.Scope scope = obs.openScope()) {
    reserveInventory();
    obs.event(Observation.Event.of("inventory.reserved"));
    chargePayment();
} catch (RuntimeException ex) {
    obs.error(ex);
    throw ex;
} finally {
    obs.stop();
}
```

Suppose `ObservationHandler` supports the `checkout.place` context and both business methods succeed.

**Questions:**

1. Which lifecycle callbacks are triggered, and in what basic order?
2. Why does `onEvent` run without a Spring `@EventListener` necessarily receiving a domain event?
3. If `chargePayment()` throws `IllegalStateException`, which additional callback appears? Do `onScopeClosed` and `onStop` still run?
4. If `obs.openScope()` is removed while keeping `start()`/`stop()`, which two callbacks disappear?
5. If this handler's `supportsContext()` returns `false`, does that disable all metrics and traces?
6. Why shouldn't you call `ObservationRegistry.create()` inside an auto-configured Spring Boot service and pass that registry to `Observation`?
7. Does an `OrderPlaced` event sent via `ApplicationEventPublisher` increment the `module.events.published` counter? Is `obs.event(...)` in the example that same event?

**Suggested Answers:**

1. `onStart` → `onScopeOpened` → `onEvent` → `onScopeClosed` → `onStop`; other handlers may be interleaved.
2. `Observation.Event` is simply an event attached to an operation and does not go through `ApplicationEventPublisher`.
3. `onError` appears after `obs.error(ex)`; `try-with-resources` and `finally` ensure scope close/stop run unless another error interrupts cleanup.
4. `onScopeOpened` and `onScopeClosed` will not run when no scope is opened.
5. No; only this handler is skipped, while other handlers can continue operating.
6. A newly created registry will lack the meter/tracing handlers and customizers registered by Boot.
7. Spring Modulith can record published domain events in event counters when observability is enabled; `obs.event(...)` is a separate Micrometer API, not that domain event.

## 15. Knowledge Summary

**`ObservationHandler` is where Micrometer `Observation` lifecycle callbacks are received via `ObservationRegistry`**. It can record metrics, create trace spans, or aid debugging via logs. Callbacks `onStart`, `onScopeOpened`, `onEvent`, `onError`, `onScopeClosed`, and `onStop` represent distinct phases; understanding them prevents missing errors, unclosed scopes, or unstopped observations.

In a Spring Modulith system, instrumentation at **module API** boundaries can create module entry observations consumed by Micrometer handlers. Combine these signals with the **module graph/Actuator** for static dependencies, **event metrics** for publication counts, **tracing** for execution paths, and **context propagation** when work crosses threads. In particular, **`Observation.Event` is not a domain event**, and a handler callback alone does not prove a business transaction succeeded.

## References

1. [Micrometer – Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): `Observation.Context`, `ObservationHandler`, lifecycle, meter handler, predicate/filter, and handler registration examples.
2. [Micrometer – Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): observation lifecycle, scopes, callbacks, and cardinality.
3. [Micrometer – ObservationHandler API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationHandler.html): `onStart`, `onStop`, `onError`, `onEvent`, `onScopeOpened`, and `onScopeClosed` methods.
4. [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `ObservationRegistry`, auto-registration of `ObservationHandler`, and tracing context.
5. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans, API component instrumentation, and event metrics.
6. [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): exporters, sampling, and trace visibility in backends.
