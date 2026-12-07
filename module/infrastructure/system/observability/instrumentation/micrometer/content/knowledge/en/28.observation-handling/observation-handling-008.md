# Coordinating Multiple Handlers for Metrics, Traces, or Custom Processing

Micrometer Observation lets you instrument an operation once and attach multiple observation behaviors to its lifecycle. One handler can create a Timer, another can create a span, while a custom handler can log events, enrich diagnostic information, or update custom counters. Because handlers share the same `Observation.Context`, they can coordinate without requiring business code to call each observability system directly.

When configuring multiple handlers, distinguish two needs: an Observation may need multiple handlers running concurrently, or it may need to select exactly one handler from a group of alternatives. Micrometer provides two composites accordingly: `AllMatchingCompositeObservationHandler` and `FirstMatchingCompositeObservationHandler`.

## 1. One Observation, Multiple Observation Behaviors

Suppose an application processes payments. When an Observation starts, the application may want to:

- Measure duration and occurrence counts with Micrometer metrics.
- Create spans to trace calls across services.
- Record business events or diagnostics with a custom handler.
- Put the current Observation into scope so tracing and logging can pick up the right context.

If each service called `MeterRegistry`, `Tracer`, and loggers directly, business code would depend directly on multiple observability APIs. Observation decouples that: code only creates and controls the Observation; registered handlers decide which behaviors run.

~~~mermaid
flowchart TD
    A[Business code creates Observation] --> B[ObservationRegistry]
    B --> C{supportsContext?}
    C -->|Matches| D[DefaultMeterObservationHandler]
    C -->|Matches| E[Tracing handler]
    C -->|Matches| F[Custom handler]
    D --> G[Timer / Counter]
    E --> H[Span / propagation]
    F --> I[Log / audit / diagnostics]
~~~

A handler receives only Observations whose contexts it supports. Thus, a single registry can manage handlers for HTTP servers, HTTP clients, databases, message consumers, and custom business contexts.

## 2. Which Callbacks Does ObservationHandler Receive?

`ObservationHandler` reacts to events in the Observation and Scope lifecycles:

| Callback | Timing | Typical work |
| --- | --- | --- |
| `onStart(context)` | Observation starts. | Create a span, start a timer, or store state needed later. |
| `onError(context)` | Observation receives an error via `error(exception)`. | Mark the span with error, record error info, or update diagnostic state. |
| `onEvent(event, context)` | Code emits an `Observation.Event`. | Record a span annotation, count the event, or write a structured log. |
| `onScopeOpened(context)` | Observation is placed into the current scope. | Put the span or context into a thread-bound access mechanism. |
| `onScopeClosed(context)` | Scope is closed. | Restore or clean up thread-bound context. |
| `onStop(context)` | Observation stops. | Stop Timer, end span, or finish custom processing. |

All callback methods except `supportsContext` have empty default implementations. A handler only needs to override the callbacks it actually uses.

`onScopeOpened` and `onScopeClosed` belong to the Scope lifecycle, not `onStart` and `onStop`. An Observation can open a scope multiple times during execution. If a handler uses `ThreadLocal` or attaches information to the current context, it must clean up properly when the scope closes.

## 3. supportsContext Decides Which Handler Is Called

Every handler must implement `supportsContext`. This method receives `Observation.Context` and returns `true` if the handler can process that context type.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class CheckoutAuditHandler
        implements ObservationHandler<CheckoutContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof CheckoutContext;
    }

    @Override
    public void onStart(CheckoutContext context) {
        // Handle checkout observations.
    }
}
~~~

`CheckoutContext` is a specialized context created by instrumentation. The handler accepts only that context type, so it will not accidentally process JDBC or HTTP client Observations.

You can use `ObservationHandler<Observation.Context>` if the handler genuinely applies to all context types. In that case, `supportsContext` can return `true` for everything. Avoid returning `true` mechanically if the handler expects a specific data structure.

When registering multiple separate handlers on `ObservationRegistry`, every handler whose `supportsContext` returns `true` receives the corresponding callbacks. A composite is not required just to register several independent handlers.

## 4. Registering Metrics, Tracing, and Custom Handlers

For Micrometer metrics, `DefaultMeterObservationHandler` turns Observations into meters. For tracing, Micrometer Tracing provides handlers that create spans and handle propagation. Custom handlers can process the same `Observation.Context` to record diagnostics.

Example independent configuration:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;

public final class ObservationHandlersConfiguration {

    public void configure(
            ObservationRegistry observationRegistry,
            MeterRegistry meterRegistry,
            CheckoutAuditHandler auditHandler) {

        observationRegistry.observationConfig()
                .observationHandler(
                        new DefaultMeterObservationHandler(meterRegistry))
                .observationHandler(auditHandler);
    }
}
~~~

In this configuration, the meter handler and audit handler are registered independently. If both support an Observation's context, both receive lifecycle callbacks. One handler does not replace the other.

A tracing handler can also be registered independently if the application has only one tracing handler suitable for all contexts. When selecting one out of several tracing handlers based on context type, use `FirstMatchingCompositeObservationHandler` as shown next.

## 5. Which Meters Does DefaultMeterObservationHandler Create?

`DefaultMeterObservationHandler` is the built-in handler that converts Observations into metrics:

| Meter | Timing | Meaning |
| --- | --- | --- |
| Timer named after the Observation name | `onStop` | Measures duration from start to stop; carries low-cardinality tags and an `error` tag. |
| Counter named `<observation-name>.<event-name>` | `onEvent` | Increments when the Observation emits an event. |
| LongTaskTimer with `.active` suffix | `onStart` | Tracks running Observations; requires enabling the `includeActiveObservationLongTaskTimer` option. |

Only low-cardinality key-values are used as meter tags. High-cardinality key-values are excluded from meters to avoid creating too many time series.

Example registering the handler:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry registry = ObservationRegistry.create();
MeterRegistry meterRegistry = new SimpleMeterRegistry();

registry.observationConfig().observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry).build());
~~~

To track running Observations, enable `LongTaskTimer`:

~~~java
registry.observationConfig().observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry)
                .includeActiveObservationLongTaskTimer(true)
                .build());
~~~

`LongTaskTimer` is created in `onStart`, so it receives only low-cardinality tags available when the Observation starts. Tags added after start may appear on the final Timer, but not on the active `LongTaskTimer`.

Do not register two `DefaultMeterObservationHandler` instances simultaneously on the same registry if they observe the same Observations. That can cause duplicate recordings or conflicting meter configurations.

## 6. Distinguishing AllMatching and FirstMatching

Micrometer has two composite handlers:

| Composite | How child handlers are selected | Suitable use case |
| --- | --- | --- |
| `AllMatchingCompositeObservationHandler` | Calls all child handlers whose `supportsContext` returns `true`. | One Observation needs multiple custom processors running together. |
| `FirstMatchingCompositeObservationHandler` | Selects the first handler in the list whose `supportsContext` returns `true`. | A group of alternative handlers where only one handler should process that Observation. |

Both composites are registered just like a regular `ObservationHandler`. They group handlers that share a configuration relationship.

Child handler order in the constructor matters for `FirstMatchingCompositeObservationHandler`: the first matching handler wins. For `AllMatchingCompositeObservationHandler`, matching handlers are invoked in list order.

## 7. Using AllMatchingCompositeObservationHandler When All Must Run

Suppose checkout needs two custom handlers: one recording audit events and one measuring diagnostic timing. Both need to receive the same `CheckoutContext`:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

ObservationHandler<Observation.Context> checkoutHandlers =
        new ObservationHandler.AllMatchingCompositeObservationHandler(
                new CheckoutAuditHandler(),
                new CheckoutTimingHandler());

observationRegistry.observationConfig()
        .observationHandler(checkoutHandlers);
~~~

Both `CheckoutAuditHandler` and `CheckoutTimingHandler` must implement `supportsContext` to accept `CheckoutContext`. When the context matches, the composite invokes callbacks on both handlers.

`AllMatchingCompositeObservationHandler` can be used for multiple handlers of the same or different purposes, as long as all of them should run on the same Observation. Do not use it if only one handler in the list should create a span or perform a mutually exclusive action.

## 8. Using FirstMatchingCompositeObservationHandler for Tracing

Tracing typically has specialized handlers:

- `PropagatingSenderTracingObservationHandler` handles outbound sender Observations.
- `PropagatingReceiverTracingObservationHandler` handles inbound receiver Observations.
- `DefaultTracingObservationHandler` handles regular tracing Observations.

A sender context matches the sender handler; a receiver context matches the receiver handler. Other contexts use the default handler.

~~~java
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.tracing.Tracer;
import io.micrometer.tracing.propagation.Propagator;
import io.micrometer.tracing.handler.DefaultTracingObservationHandler;
import io.micrometer.tracing.handler.PropagatingReceiverTracingObservationHandler;
import io.micrometer.tracing.handler.PropagatingSenderTracingObservationHandler;

// Inject the real Tracer and Propagator from the selected tracing bridge.
ObservationHandler<Observation.Context> tracingHandlers =
        new ObservationHandler.FirstMatchingCompositeObservationHandler(
                new PropagatingSenderTracingObservationHandler<>(
                        tracer, propagator),
                new PropagatingReceiverTracingObservationHandler<>(
                        tracer, propagator),
                new DefaultTracingObservationHandler(tracer));

observationRegistry.observationConfig()
        .observationHandler(tracingHandlers);
~~~

These tracing classes come from Micrometer Tracing; the application needs the matching bridge such as Brave or OpenTelemetry and compatible dependencies. The sender, receiver, default order is intentional: specialized handlers are evaluated first, and the default handler is the fallback.

`FirstMatchingCompositeObservationHandler` invokes only the first matching handler. Therefore, do not place `DefaultMeterObservationHandler` inside this tracing composite if both metrics and tracing need to run. The meter handler must be registered separately on `ObservationRegistry`.

## 9. Combining Metrics, Tracing, and Custom Processing

A combined configuration can register three branches:

~~~java
observationRegistry.observationConfig()
        // Always create metrics for supported observations.
        .observationHandler(
                new DefaultMeterObservationHandler(meterRegistry))
        // Select one tracing handler for each context.
        .observationHandler(tracingHandlers)
        // Run every matching custom handler.
        .observationHandler(
                new ObservationHandler.AllMatchingCompositeObservationHandler(
                        new CheckoutAuditHandler(),
                        new CheckoutTimingHandler()));
~~~

For a `CheckoutContext` supported by all three branches:

1. `DefaultMeterObservationHandler` records metrics.
2. The tracing composite selects exactly one tracing handler.
3. The custom composite invokes all child handlers supporting `CheckoutContext`.

This is a common structure when a single instrumentation must emit metrics, traces, and diagnostics. Each branch has its own responsibility and is selected according to its `supportsContext` policy.

## 10. Writing a Custom Handler for One Context Type

Example checkout context:

~~~java
import io.micrometer.observation.Observation;

public final class CheckoutContext extends Observation.Context {

    private final String channel;
    private final String checkoutType;

    public CheckoutContext(String channel, String checkoutType) {
        this.channel = channel;
        this.checkoutType = checkoutType;
    }

    public String getChannel() {
        return channel;
    }

    public String getCheckoutType() {
        return checkoutType;
    }
}
~~~

A custom handler can log the callbacks it cares about:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CheckoutAuditHandler
        implements ObservationHandler<CheckoutContext> {

    private static final Logger log =
            LoggerFactory.getLogger(CheckoutAuditHandler.class);

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof CheckoutContext;
    }

    @Override
    public void onStart(CheckoutContext context) {
        log.debug("Checkout started: channel={}, type={}",
                context.getChannel(), context.getCheckoutType());
    }

    @Override
    public void onError(CheckoutContext context) {
        Throwable error = context.getError();
        String errorType = error == null
                ? "unknown"
                : error.getClass().getSimpleName();

        log.warn("Checkout failed: channel={}, type={}, errorType={}",
                context.getChannel(), context.getCheckoutType(), errorType);
    }

    @Override
    public void onEvent(
            Observation.Event event,
            CheckoutContext context) {
        log.debug("Checkout event: name={}, channel={}",
                event.getName(), context.getChannel());
    }

    @Override
    public void onStop(CheckoutContext context) {
        log.debug("Checkout observation stopped: channel={}, type={}",
                context.getChannel(), context.getCheckoutType());
    }
}
~~~

This handler accepts only `CheckoutContext`. It does not log order IDs, emails, tokens, or request bodies. When logging or auditing, include only approved data and follow the application's retention policies.

To track scopes, override `onScopeOpened` and `onScopeClosed`. Keep cleanup logic in `onScopeClosed` to avoid leaking `ThreadLocal` or thread-bound context.

## 11. Sharing State Across Handlers via Context

`Observation.Context` is the shared data space passed between instrumentation and handlers. A handler can store state in `onStart` and read it back in `onStop`. This fits timestamps, correlation data, or temporary computation results.

Example storing start time:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class CheckoutTimingHandler
        implements ObservationHandler<CheckoutContext> {

    private static final String START_NANOS =
            CheckoutTimingHandler.class.getName() + ".startNanos";

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof CheckoutContext;
    }

    @Override
    public void onStart(CheckoutContext context) {
        context.put(START_NANOS, System.nanoTime());
    }

    @Override
    public void onStop(CheckoutContext context) {
        Object value = context.get(START_NANOS);
        if (value instanceof Long startedAt) {
            long elapsedNanos = System.nanoTime() - startedAt;
            // Use the duration for bounded diagnostics if needed.
        }
    }
}
~~~

If only execution duration is needed, prefer the built-in Timer from `DefaultMeterObservationHandler` rather than measuring again manually. The example above illustrates sharing state across callbacks or supporting specialized diagnostics.

Use a private namespaced key to avoid colliding with another handler's data. Do not store large objects or sensitive data in Context unnecessarily. Context is shared for the Observation's lifetime; do not treat it as long-lived storage.

## 12. Recording Errors and Events

Error and event are two distinct signals:

- `error(exception)` reports that the operation failed. Handlers receive `onError` and can read `context.getError()`.
- `event(event)` reports an arbitrary milestone in the operation. Handlers receive `onEvent` and can create annotations, logs, or Counters.

Example:

~~~java
import io.micrometer.observation.Observation;

Observation observation =
        Observation.createNotStarted("checkout.process", registry)
                .lowCardinalityKeyValue("channel", "web");

observation.observe(() -> {
    paymentService.authorize();
    observation.event(Observation.Event.of("payment.authorized"));
});
~~~

If `paymentService.authorize` throws an exception, `observe` automatically reports the error to the Observation and stops it. There is no need to call `error` and `stop` again manually when using `observe`.

With manual lifecycle control:

~~~java
import io.micrometer.observation.Observation;

Observation observation = Observation.start("checkout.process", registry);

try (Observation.Scope scope = observation.openScope()) {
    paymentService.authorize();
}
catch (RuntimeException exception) {
    observation.error(exception);
    throw exception;
}
finally {
    observation.stop();
}
~~~

When managing manually, ensure the scope is closed and the Observation is stopped even when exceptions occur. Do not call `error` merely to mark a normal business outcome like `declined` if it is not a technical failure; use an event or an explicit `outcome` tag instead.

## 13. Scopes and Tracing Context

Tracing handlers normally place the current span into scope when the Observation opens a scope. Code running inside that scope can thus access the current span or log with the matching trace context.

~~~java
Observation observation = Observation.start("checkout.process", registry);

try (Observation.Scope scope = observation.openScope()) {
    checkoutService.process();
}
catch (RuntimeException exception) {
    observation.error(exception);
    throw exception;
}
finally {
    observation.stop();
}
~~~

Scopes must be closed in proper order. For synchronous code, `try-with-resources` is clean. For async or reactive pipelines, `ThreadLocal` does not automatically follow every thread; configure context propagation matching your framework.

Never set a span in `ThreadLocal` and forget to restore the previous value. If a custom handler manages `ThreadLocal`, clean up in `onScopeClosed` and handle nested scopes properly.

## 14. Coordinating Handlers with Spring Boot

Spring Boot configures `ObservationRegistry` and auto-registers beans of the following types:

- `ObservationHandler`.
- `ObservationPredicate`.
- `GlobalObservationConvention`.
- `ObservationFilter`.

Custom handlers can be declared as beans:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CheckoutObservationConfiguration {

    @Bean
    CheckoutAuditHandler checkoutAuditHandler() {
        return new CheckoutAuditHandler();
    }

    @Bean
    CheckoutTimingHandler checkoutTimingHandler() {
        return new CheckoutTimingHandler();
    }
}
~~~

Spring Boot automatically registers handler beans onto the Boot-managed `ObservationRegistry`. Inject `ObservationRegistry` from the container when creating Observations. Do not create a separate registry inside each service because a fresh registry may lack Boot-configured meter handlers, tracing handlers, or filters.

For more complex configurations, you can use `ObservationRegistryCustomizer`. When doing so, inspect what Boot has auto-configured to avoid registering duplicate `DefaultMeterObservationHandler` or tracing handlers. Pick a single owner for registering each handler.

## 15. When to Use Direct Registration, AllMatching, or FirstMatching?

| Requirement | Configuration approach |
| --- | --- |
| Metrics and audit must both run on the same context. | Register two handlers separately or group into `AllMatchingCompositeObservationHandler`. |
| Multiple custom handlers process checkout together. | `AllMatchingCompositeObservationHandler`. |
| Choose sender, receiver, or default tracing handler. | `FirstMatchingCompositeObservationHandler`. |
| Only one custom handler exists. | Register directly on `ObservationRegistry`. |
| A handler processes all contexts. | Use appropriate `supportsContext`, typically returning `true` after confirming global applicability. |

Composites are not mandatory whenever multiple handlers exist. Direct registration is usually simplest when handlers are independent. Composites are useful when grouping handlers under an explicit selection policy.

## 16. Avoid Ordering Dependencies Between Independent Handlers

An Observation can be processed by multiple handlers. Do not design independent handlers so that handler A must write data into Context before handler B can run, unless that ordering is explicitly coordinated.

If multiple handlers need the same data:

- Put that data into Context before the Observation starts.
- Use a convention or instrumentation component to normalize the data.
- If handlers are mutually exclusive alternatives, use `FirstMatchingCompositeObservationHandler`.
- If all handlers must run, use `AllMatchingCompositeObservationHandler`.

`AllMatchingCompositeObservationHandler` invokes matching handlers in list order. Even so, keep them independent and avoid relying on that ordering as an inter-component data-passing protocol.

## 17. Keep Handlers Lightweight and Safe

Handlers are invoked when an Observation emits lifecycle callbacks. Callback work can lie directly on the measured operation's execution path, so keep overhead small and predictable.

Do:

- Record local data or update fast meters.
- Use loggers at appropriate log levels.
- Offload remote audit or telemetry shipping into a bounded queue/buffer if truly required.
- Catch and handle internal failures in custom logic so original business exceptions are never masked.
- Avoid tags or logs containing tokens, personal info, or sensitive payloads.

Avoid:

- Synchronous HTTP or database calls from `onStart`/`onStop`.
- Waiting on unbounded queues.
- Creating new meters per request or per ID.
- Using the same handler for contexts it does not understand.
- Retaining long-lived references to `Observation.Context` after the Observation finishes.

Handlers should not become a secondary business execution path. If durable event delivery is required, use a dedicated event pipeline or outbox; Observation should provide only observational signals.

## 18. Testing Multiple Handlers with SimpleMeterRegistry

You can verify that metrics and custom handlers both receive the same Observation:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ObservationHandlersTest {

    @Test
    void runsMetricsAndEveryMatchingCustomHandler() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();
        AtomicInteger auditStops = new AtomicInteger();
        AtomicInteger diagnosticStops = new AtomicInteger();

        ObservationHandler<Observation.Context> auditHandler =
                new ObservationHandler<>() {
                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        auditStops.incrementAndGet();
                    }
                };

        ObservationHandler<Observation.Context> diagnosticHandler =
                new ObservationHandler<>() {
                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        diagnosticStops.incrementAndGet();
                    }
                };

        observations.observationConfig()
                .observationHandler(
                        new DefaultMeterObservationHandler(meters))
                .observationHandler(
                        new ObservationHandler.AllMatchingCompositeObservationHandler(
                                auditHandler, diagnosticHandler));

        Observation observation =
                Observation.createNotStarted("checkout.process", observations);

        observation.observe(() -> {
            observation.event(Observation.Event.of("payment.authorized"));
        });

        assertThat(meters.get("checkout.process").timer().count()).isEqualTo(1);
        assertThat(meters.get("checkout.process.payment.authorized")
                .counter().count()).isEqualTo(1);
        assertThat(auditStops).hasValue(1);
        assertThat(diagnosticStops).hasValue(1);
    }
}
~~~

This test proves a single Observation can create a Timer, an event Counter, and trigger both child handlers of `AllMatchingCompositeObservationHandler`.

In real tests, restrict `supportsContext` to the target context type instead of returning `true` for all contexts as in this simplified snippet.

## 19. Testing FirstMatchingCompositeObservationHandler

Create two child handlers whose `supportsContext` both return `true`, and order them in `FirstMatchingCompositeObservationHandler`. When the Observation stops, only the first matching handler is called.

Cases to test:

1. Context matches the first handler: only the first handler receives callbacks.
2. Context does not match the first handler but matches the second: the second handler is called.
3. No child handler supports the context: the composite does not process that context.
4. Reorder handlers: verify fallback selection matches policy.

For tracing, test sender contexts, receiver contexts, and regular contexts separately to ensure the right handler is chosen. Do not test only a generic context, as `DefaultTracingObservationHandler` can be a broader fallback.

## 20. Testing Error and Scope Callbacks

Beyond the happy path, verify:

- When an Observation throws an error, `onError` is called before completion.
- `onStop` is still called when the operation ends with an exception.
- Scopes are closed and `onScopeClosed` is called after execution.
- Event Counters increment only when `Observation.event` is emitted.
- Custom handlers do not record the same event twice due to duplicate registration.

When managing lifecycle manually, use `try-with-resources` for `Scope` and `finally` for `stop`. When using `observe`, Micrometer handles starting, opening the scope, running the operation, reporting errors if any, closing the scope, and stopping the Observation.

## 21. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Putting metrics handler in FirstMatching with tracing handlers | Only one matching handler runs; metrics may be dropped. | Register meter handler separately. |
| Using FirstMatching when all processors must run | Handlers after the first match are never called. | Use `AllMatchingCompositeObservationHandler`. |
| Using AllMatching for mutually exclusive handlers | Multiple handlers may create spans or duplicate actions. | Use `FirstMatchingCompositeObservationHandler`. |
| `supportsContext` always returns `true` | Handler processes contexts lacking expected structure. | Check specific context types. |
| Registering same handler via bean and customizer | Callbacks may run twice. | Have a single owner for registration. |
| Handler writes to `ThreadLocal` without cleanup | Context leaks across requests or tasks. | Clean up in `onScopeClosed`. |
| Using handler for synchronous HTTP calls | Increases latency of the measured operation. | Use a bounded queue or separate async pipeline. |
| Using events as errors | Dashboards confuse technical errors with business milestones. | Use `error(exception)` for errors, events for milestones. |
| Using high-cardinality key-values as metric tags | Creates excessive time series. | Use only low-cardinality values for meter tags. |
| Forgetting `stop` in manual lifecycle control | Timers or spans never end. | Use `observe` or `stop` in `finally`. |

## 22. Multi-Handler Coordination Checklist

- [ ] Identified each handler's responsibility: metrics, tracing, or custom processing.
- [ ] Each handler has `supportsContext` matching its context type.
- [ ] `DefaultMeterObservationHandler` registered separately when metrics are needed.
- [ ] `FirstMatchingCompositeObservationHandler` used for alternative handler groups.
- [ ] `AllMatchingCompositeObservationHandler` used when all matching handlers must run.
- [ ] Child handler ordering is set properly when using `FirstMatching`.
- [ ] No ordering dependencies between independent handlers to exchange data.
- [ ] `Observation.Context` used to share state within the lifecycle.
- [ ] `onError` and `onEvent` used with proper semantics.
- [ ] Scopes closed and `ThreadLocal` cleaned up.
- [ ] Handlers perform no long synchronous I/O.
- [ ] Same handler not registered twice across Spring Boot and customizers.
- [ ] Tested success, error, event, scope, and composite matching.
- [ ] Verified actual created metrics and spans.

Coordinating multiple `ObservationHandler` instances lets a single instrumentation generate metrics, traces, and custom behavior without coupling business code to individual backends. Register independent handlers separately, use `AllMatching` when all matching handlers must run, and use `FirstMatching` when only one handler from a group should be picked. Context and `supportsContext` form the foundation ensuring handlers receive the right data and handle the right Observations.

## References

- [Micrometer Observation - Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer Observation - Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer Tracing - Configuring with Micrometer Observation](https://docs.micrometer.io/tracing/reference/configuring.html)
- [Spring Boot - Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [ObservationHandler source code](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-observation/src/main/java/io/micrometer/observation/ObservationHandler.java)
