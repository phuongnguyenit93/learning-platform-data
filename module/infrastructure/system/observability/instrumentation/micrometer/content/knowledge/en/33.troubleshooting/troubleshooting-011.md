# Observation produces no data due to missing handler, predicate, or matching configuration

Micrometer Observation provides a unified lifecycle for describing operations: starting, opening scope, emitting events, recording errors, and stopping. Simply creating an Observation does not automatically mean metrics or traces will appear. Signals are only produced when a matching ObservationHandler is registered in the right ObservationRegistry, the handler accepts that context type, and configuration allows the Observation to run.

When an Observation produces no data, separate three layers for diagnosis: **whether instrumentation creates the Observation**, **whether a handler processes that Observation**, and **whether the registry/exporter sends meters to the monitoring system**. An Observation can run normally without a handler creating a Timer; a Timer may be recorded in MeterRegistry while the export endpoint is disabled; or a predicate may turn an Observation into a no-op before handlers ever receive lifecycle callbacks.

This lesson belongs to the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module and focuses on common reasons Observations fail to emit metrics or tracing: missing handlers, registering into the wrong registry, mismatched `supportsContext`, `ObservationPredicate` rejection, missing MeterRegistry/exporters, unapplied Spring Boot configuration, and annotation instrumentation lacking an AOP aspect.

## 1. Distinguishing an Observation from exported data

Observation is an abstraction describing an operation. `ObservationRegistry` coordinates the lifecycle; `ObservationHandler` receives callbacks and turns information into concrete signals.

| Component | Responsibility | Example |
|---|---|---|
| Instrumentation | Creates and drives the Observation | Observation API, `@Observed`, HTTP client instrumentation |
| ObservationRegistry | Holds configuration and handler list | Registry injected into services |
| ObservationPredicate | Decides whether Observation is fully created or becomes a no-op | Skipping a group of Observations |
| ObservationConvention | Names and builds low/high-cardinality key-values | Name `checkout.authorize` |
| ObservationFilter | Modifies context before handlers process stop | Adding `deployment.environment` |
| ObservationHandler | Creates signals from lifecycle | Timer, Counter event, span |
| MeterRegistry | Stores and exports meters | `SimpleMeterRegistry`, `PrometheusMeterRegistry` |
| Exporter/endpoint | Delivers data to collection | `/actuator/prometheus`, OTLP exporter |

Typical metrics flow:

~~~text
Instrumentation
      |
      v
ObservationRegistry
      |
      +--> ObservationPredicate
      |       |
      |       +--> reject: no-op Observation
      |
      v
Observation lifecycle
      |
      +--> ObservationFilter before stop
      |
      v
ObservationHandler
      |
      v
MeterRegistry
      |
      v
Registry exporter / Actuator endpoint
      |
      v
Prometheus / monitoring backend
~~~

If any layer is missing or misconfigured, data may fail to appear where you are checking. Do not conclude an Observation is not running just because Prometheus does not show the metric yet.

## 2. ObservationRegistry does not create metrics by itself

The code below creates a registry without registering a handler that produces meters:

~~~java
ObservationRegistry observationRegistry =
        ObservationRegistry.create();

Observation.createNotStarted(
        "checkout.authorize",
        observationRegistry
).observe(() -> gateway.authorize());
~~~

The Observation lifecycle still executes, yet the registry has no handler turning it into a Timer or Counter. Hence, no corresponding metrics are recorded into MeterRegistry.

With Micrometer 1.18, you can register `DefaultMeterObservationHandler` as follows:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry observationRegistry = ObservationRegistry.create();

observationRegistry.observationConfig()
        .observationHandler(
                DefaultMeterObservationHandler.builder(meterRegistry).build()
        );
~~~

In older Micrometer versions, registration APIs may use constructors instead of builders. Check the Javadoc for the exact version resolved by dependency management; do not copy builders or constructors from a different version without compiling.

The handler must be registered on the exact registry used by instrumentation. Creating a standalone registry in a service while handlers are attached to the Spring Boot-managed registry sends Observations through a registry with no handlers.

## 3. Checking which registry instrumentation uses

A Spring Boot application typically has an auto-configured `ObservationRegistry`. Calling `ObservationRegistry.create()` elsewhere creates an independent registry that does not automatically inherit handlers from Spring's registry.

Error-prone example:

~~~java
@Service
public class CheckoutService {

    private final ObservationRegistry registry =
            ObservationRegistry.create();

    public void authorize(Payment payment) {
        Observation.createNotStarted("checkout.authorize", registry)
                .observe(() -> gateway.authorize(payment));
    }
}
~~~

In this case, the service creates its own registry instead of using the Spring Boot-configured bean. If metrics handlers are attached to Spring's registry bean, Observations in the service will not pass through that handler.

Inject the registry:

~~~java
@Service
public class CheckoutService {

    private final ObservationRegistry registry;
    private final PaymentGateway gateway;

    public CheckoutService(
            ObservationRegistry registry,
            PaymentGateway gateway) {
        this.registry = registry;
        this.gateway = gateway;
    }

    public void authorize(Payment payment) {
        Observation.createNotStarted("checkout.authorize", registry)
                .observe(() -> gateway.authorize(payment));
    }
}
~~~

In Spring context tests, inspect the actual injected bean rather than creating extra registries. If an application has multiple registries created by multiple contexts or modules, confirm which registry receives Observations and which one the exporter uses.

## 4. Checking whether ObservationHandler is registered

A registry can have multiple handlers. Metrics handlers and tracing handlers produce different outputs:

- `DefaultMeterObservationHandler` converts Observations into Timers and event Counters.
- Tracing handlers convert Observations into spans or span events.
- Custom handlers can record audits, logs, or update custom systems.

Having a tracing handler does not mean a metrics handler is registered. Similarly, having a MeterRegistry does not mean Observations are automatically wired to that registry.

With Micrometer 1.18, you can test configuration by creating a registry and attaching a meter handler:

~~~java
SimpleMeterRegistry meters = new SimpleMeterRegistry();
ObservationRegistry observations = ObservationRegistry.create();

observations.observationConfig()
        .observationHandler(
                DefaultMeterObservationHandler.builder(meters).build()
        );
~~~

Then run an Observation and verify the Timer appears in `SimpleMeterRegistry`. This isolates Observation-to-meter mapping without depending on exporters or a Spring Boot application.

In production, avoid registering an extra `DefaultMeterObservationHandler` if Spring Boot already auto-configures the corresponding handler. Duplicate registration can cause callbacks to execute multiple times or duplicate measurements depending on handler type.

## 5. Mismatched supportsContext causes handlers to skip the Observation

Each `ObservationHandler` can restrict which context types it supports. The registry queries handlers via `supportsContext(context)`; if a handler returns `false`, that handler does not receive the Observation lifecycle.

Example handler supporting only `PaymentContext`:

~~~java
public class PaymentMetricsHandler
        implements ObservationHandler<PaymentContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentContext;
    }

    @Override
    public void onStart(PaymentContext context) {
        // Start tracking the payment operation.
    }

    @Override
    public void onStop(PaymentContext context) {
        // End measurement.
    }
}
~~~

If instrumentation creates a default `Observation.Context` instead of `PaymentContext`, the handler above is not invoked. The handler is still registered; the problem is an incompatible context type.

When using custom contexts:

- Ensure instrumentation creates the right subclass.
- Ensure `supportsContext` checks the right context type.
- Do not return `true` for all contexts if the handler assumes specific fields exist.
- Verify the handler receives `onStart` and `onStop` via tests.
- If using a composite handler, confirm the specific handler is inside the composite used by the registry.

Do not confuse `supportsContext` returning `false` with `ObservationPredicate` rejecting an Observation. Predicates decide whether the Observation runs; `supportsContext` decides which handlers participate.

## 6. ObservationPredicate can turn an Observation into a no-op

`ObservationPredicate` is invoked when an Observation is created. If the predicate returns `false`, that Observation becomes a no-op and handlers do not receive lifecycle callbacks as a normal Observation.

Example:

~~~java
observationRegistry.observationConfig()
        .observationPredicate((name, context) ->
                !name.startsWith("internal.")
        );
~~~

This configuration skips every Observation whose name begins with `internal.`. If the actual metric name produced by a convention or instrumentation differs from what you expected, a predicate may accidentally reject an important group of Observations.

When investigating:

1. Record the actual Observation name at creation time.
2. Inspect all registered predicates.
3. Temporarily remove predicates in an isolated test.
4. Confirm the predicate returns `true` for the name/context to be measured.
5. Check whether name or pattern rules are overly broad.

A predicate is not a `MeterFilter`. Predicates can stop Observations from executing; `MeterFilter` affects meter registration inside `MeterRegistry`. If a predicate returns `false`, editing `MeterFilter` will not make the Observation work again.

Do not use predicates to discard all error requests or slow requests just to make dashboards look cleaner. Such filtering hides signals you need to detect.

## 7. ObservationFilter does not replace ObservationHandler

`ObservationFilter` modifies `Observation.Context` before handlers receive the `onStop` callback. Filters are typically used to add or normalize key-values.

Example:

~~~java
observationRegistry.observationConfig()
        .observationFilter(context ->
                context.addLowCardinalityKeyValue(
                        KeyValue.of("deployment.environment", "production")
                )
        );
~~~

Filters do not create Timers, Counters, or spans themselves. If the registry lacks an appropriate handler, adding key-values via a filter still creates no metrics.

Filters also run at the stop stage, so they cannot alter tags on previously recorded event Counters or active meters created at start time. If a tag must be present on all meters, add it via a convention or at Observation creation time.

## 8. Checking whether the Observation is actually stopped

`DefaultMeterObservationHandler` typically records Timers when an Observation ends. If code only calls `start()` without calling `stop()`, the completed Timer will not be recorded.

Code missing `stop()`:

~~~java
Observation observation =
        Observation.start("checkout.authorize", registry);

try (Observation.Scope scope = observation.openScope()) {
    gateway.authorize(payment);
}
// Missing observation.stop()
~~~

Safe approach for synchronous operations:

~~~java
Observation.createNotStarted("checkout.authorize", registry)
        .observe(() -> gateway.authorize(payment));
~~~

Or explicit lifecycle control:

~~~java
Observation observation =
        Observation.start("checkout.authorize", registry);

try (Observation.Scope scope = observation.openScope()) {
    gateway.authorize(payment);
}
catch (RuntimeException error) {
    observation.error(error);
    throw error;
}
finally {
    observation.stop();
}
~~~

The Timer is recorded on `stop`. While the Observation is running, `LongTaskTimer` can help observe active operations if the handler and version are configured to support it. `LongTaskTimer` behavior has changed across Micrometer versions; check version-specific configuration before using the absence of an active meter to draw conclusions.

With `CompletableFuture` or `CompletionStage`, ensure the Observation stays alive until completion if the goal is measuring the entire task. Stopping immediately after submit makes the Timer measure only task creation and submission time.

## 9. Events, errors, and Timers appear at different times

Not every signal appears at the exact same moment:

| Signal | Typical recording time |
|---|---|
| Observation Timer | When Observation stops |
| Counter from Observation event | When the event is signaled, if the handler supports event mapping |
| Active LongTaskTimer | When Observation starts, if enabled |
| Tracing span | Per tracing handler lifecycle and configuration |
| Custom audit/log | Per callbacks implemented by the handler |

If a dashboard checks for the Timer right after start, no Timer may exist yet because the Observation has not stopped. If an event Counter does not appear, verify the handler maps events and the event was actually signaled.

Calling `error(exception)` marks the error in the context, but does not automatically create a separate error Counter in `DefaultMeterObservationHandler`. Errors are typically represented via the `error` tag on the Timer when the Observation stops. If a separate Counter is needed for a business error category, create an explicit meter or signal an event with a stable name.

## 10. Checking whether MeterRegistry exists and has the right type

Observation handlers producing metrics require an active `MeterRegistry`. In tests, `SimpleMeterRegistry` can be used. In production, Spring Boot usually configures registries based on present exporter dependencies.

Common issues:

- Missing corresponding registry/exporter dependency.
- A `MeterRegistry` is created, but it is not the registry used by the handler.
- The application has multiple registries and checks the wrong one.
- A `MeterFilter` denies the meter or alters names/tags.
- The registry was closed in tests or application lifecycle.
- The exporter is disabled by configuration.

To separate mapping issues from export issues, check `MeterRegistry` directly first:

~~~java
Timer timer = meters.find("checkout.authorize")
        .tag("payment.method", "card")
        .timer();

assertThat(timer).isNotNull();
assertThat(timer.count()).isEqualTo(1);
~~~

If the Timer exists in `SimpleMeterRegistry` yet does not appear at endpoints, the issue is in the exporter, endpoint exposure, security, or scrape configuration—not in `ObservationHandler`.

## 11. MeterFilter can deny or transform meters

`MeterFilter` applies inside `MeterRegistry` when meters are registered. A filter can deny a meter, rename it, change tags, or configure distribution.

Example filter denying meter names:

~~~java
registry.config().meterFilter(
        MeterFilter.denyNameStartsWith("checkout.")
);
~~~

With such a filter, Observations can execute and handlers can try to create Timers, yet the registry does not store the desired meter.

Check:

- Are any `denyNameStartsWith` or `deny()` filters active?
- Have `maximumAllowableMetrics` or `maximumAllowableTags` hit their limits?
- Does a filter rename meters so dashboards query the wrong name?
- Does a filter drop tags so queries using the old tag no longer match?
- Was the filter registered before meters were created?

`MeterFilter` protects the registry, but an overly broad deny filter can drop critical metrics. Tests should verify both intentionally accepted and intentionally denied meters.

## 12. Spring Boot auto-configuration and manually created registries

In Spring Boot, Actuator together with the appropriate registry dependency usually provides `MeterRegistry`, `ObservationRegistry`, and required handlers via auto-configuration. However, this depends on dependencies, versions, and configuration conditions.

Reasons auto-configuration may fail to produce data:

- Missing Spring Boot Actuator or required dependencies.
- Missing registry implementation for the desired backend.
- Declaring a custom `ObservationRegistry` causes default configuration to back off, or code uses the wrong registry.
- A custom `ObservationHandler` is not added to the main registry.
- The exporter is disabled or endpoints are not exposed.
- Profile/property conditions prevent beans from being created.
- Tests use a different registry from runtime.

In Spring Boot applications, prefer injecting `ObservationRegistry` and `MeterRegistry` from the application context. Do not manually instantiate registries inside every service.

For Maven applications, required dependencies typically include Spring Boot Actuator and the backend's registry implementation. Example for exporting to Prometheus:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Micrometer versions should be managed by compatible Spring Boot dependency management/BOM. Avoid forcing an isolated Micrometer version without checking the compatibility matrix.

If a custom handler is needed, attach it to the Boot-managed registry using the configuration mechanism for your Spring Boot version. Before adding `DefaultMeterObservationHandler`, check whether Boot already registers it to avoid duplicate instrumentation.

## 13. Annotations do not run without an AOP aspect

If Observations are created via `@Observed` yet no Observations appear, check AOP separately. Annotations do not create handlers or activate proxies on their own.

Common causes:

- Missing Spring AOP dependency.
- `ObservedAspect` is not registered.
- Annotation scanning is not enabled per your Spring Boot version's configuration.
- Object is not managed by Spring.
- Method is called internally within the same object (self-invocation), bypassing the proxy.
- Proxy cannot intercept the method due to visibility/final constraints.
- Code calls a different instance rather than the proxied bean.

Example explicit aspect configuration:

~~~java
@Configuration
class ObservationAspectConfiguration {

    @Bean
    ObservedAspect observedAspect(ObservationRegistry registry) {
        return new ObservedAspect(registry);
    }
}
~~~

This configuration uses Micrometer's API; if Spring Boot already auto-configures annotation scanning or the aspect, do not register a duplicate. Check the documentation for your Spring Boot version to select one appropriate configuration mechanism.

Programmatic instrumentation with the Observation API does not require AOP. Therefore, test programmatically first to separate registry/handler errors from annotation proxy errors.

## 14. Meters may exist while endpoints fail to output data

If `SimpleMeterRegistry` contains the Timer yet Prometheus does not see it, check the export chain:

1. Is the right Prometheus registry dependency present?
2. Is the registry auto-configured by Spring Boot?
3. Is the `prometheus` endpoint exposed?
4. Does the security chain allow the scraper to access it?
5. Does the scrape target use the right host, port, and path?
6. Are scrapes encountering timeouts or authentication errors?
7. Was the meter name normalized to Prometheus naming conventions?
8. Were tags filtered or renamed?

Example exposing the endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

Exposure alone does not open access permissions. Endpoints still need proper security and network policies. If endpoints are properly secured, verify the Prometheus scraper has the required credentials or network route.

Do not conclude the registry is not creating meters simply because curling the endpoint from your personal machine fails. The endpoint may be blocking access from unauthorized sources.

## 15. Conventions can change names and key-values

`ObservationConvention` can name Observations and produce low/high-cardinality key-values. If dashboards look up default names while a convention changed the name, data may already exist under another name.

Example convention:

~~~java
class CheckoutObservationConvention
        implements ObservationConvention<CheckoutContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof CheckoutContext;
    }

    @Override
    public String getName() {
        return "checkout.payment";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            CheckoutContext context) {
        return KeyValues.of(
                KeyValue.of("payment.method", context.paymentMethod())
        );
    }
}
~~~

If the actual name is `checkout.payment`, looking up `checkout.authorize` yields no results. Likewise, conventions can alter tag keys or values so dashboard queries do not match.

When diagnosing, inspect actual meter names and tags in the registry or export endpoint. Do not rely solely on the expected name at the Observation call site.

## 16. Separating metrics errors from tracing errors

A single Observation can be processed by multiple independent handlers:

- Metrics handlers produce Timers and Counters.
- Tracing handlers produce spans and events.
- Logging handlers or custom handlers produce logs/audits.

Not seeing traces does not mean metrics are missing too. Tracing may have its own sampling or exporter; metrics have their own registry and export pipeline. Conversely, having a Timer does not prove tracing is working.

Use this table to isolate:

| Observation | Area to inspect first |
|---|---|
| No Timer, no span | Instrumentation, registry, predicate, handler registration |
| Span exists, no Timer | Meter handler, MeterRegistry, MeterFilter |
| Timer exists, no span | Tracing handler, tracer, sampling, span exporter |
| Timer in registry, missing in backend | Exporter, endpoint, scrape/push, naming |
| Span event exists, no event Counter | Event-mapping meter handler and version |
| Metric exists with unexpected tags | Convention, filter, key-value timing |

Do not use the status of one backend to infer the status of another backend.

## 17. Minimal test: handler creates a Timer

Use `SimpleMeterRegistry` to confirm Observations are converted into Timers. Example using Micrometer 1.18 builder API:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationHandlerTest {

    @Test
    void recordsTimerWhenObservationStops() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();

        observations.observationConfig().observationHandler(
                DefaultMeterObservationHandler.builder(meters).build()
        );

        try {
            Observation.createNotStarted(
                    "checkout.authorize", observations
            )
            .lowCardinalityKeyValue("payment.method", "card")
            .observe(() -> {
                // Business operation executed inside the Observation.
            });

            Timer timer = meters.find("checkout.authorize")
                    .tag("payment.method", "card")
                    .timer();

            assertThat(timer).isNotNull();
            assertThat(timer.count()).isEqualTo(1);
        }
        finally {
            meters.close();
        }
    }
}
~~~

This test confirms three things: the registry has a handler, the Observation runs and stops, and `MeterRegistry` receives the Timer. It does not test exporters or endpoints.

For older Micrometer versions, replace the builder with the corresponding constructor API from that version's Javadoc. Do not let test examples drift across versions without checking actual dependencies.

## 18. Testing missing handler and predicate rejection

A test without a handler confirms the Observation lifecycle does not generate meters on its own:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class MissingObservationHandlerTest {

@Test
void doesNotCreateMetersWithoutMeterHandler() {
    SimpleMeterRegistry meters = new SimpleMeterRegistry();
    ObservationRegistry observations = ObservationRegistry.create();

    try {
        Observation.createNotStarted(
                "checkout.authorize", observations
        ).observe(() -> {
            // Observation runs without a meter handler.
        });

        assertThat(meters.getMeters()).isEmpty();
    }
    finally {
        meters.close();
    }
}
}
~~~

In the test above, `MeterRegistry` is not wired to `ObservationRegistry`. This simulates the missing-handler error.

Testing predicates:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationPredicateTest {

@Test
void predicateCanRejectObservation() {
    SimpleMeterRegistry meters = new SimpleMeterRegistry();
    ObservationRegistry observations = ObservationRegistry.create();

    observations.observationConfig()
            .observationHandler(
                    DefaultMeterObservationHandler.builder(meters).build()
            )
            .observationPredicate((name, context) ->
                    !name.equals("checkout.authorize")
            );

    try {
        Observation.createNotStarted(
                "checkout.authorize", observations
        ).observe(() -> {
            // Predicate rejects this Observation.
        });

        assertThat(meters.find("checkout.authorize").timer()).isNull();
    }
    finally {
        meters.close();
    }
}
}
~~~

These two tests separate two causes: missing meter handler and predicate rejecting the Observation. When investigating production issues, you can use similar isolation in tests to verify configuration behavior.

## 19. Testing custom handlers and supportsContext

For custom handlers, directly test the contexts the handler supports:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

class CheckoutContext extends Observation.Context {
}

class CheckoutHandler implements ObservationHandler<CheckoutContext> {

    private final AtomicInteger starts = new AtomicInteger();
    private final AtomicInteger stops = new AtomicInteger();

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof CheckoutContext;
    }

    @Override
    public void onStart(CheckoutContext context) {
        starts.incrementAndGet();
    }

    @Override
    public void onStop(CheckoutContext context) {
        stops.incrementAndGet();
    }

    int starts() {
        return starts.get();
    }

    int stops() {
        return stops.get();
    }
}
~~~

To test dispatch, use the factory/instrumentation to create an Observation with `CheckoutContext` and register `CheckoutHandler` into the same registry. Verify `starts`/`stops` equal 1; then create a default `Observation.Context` and verify the handler is not invoked. Creating an Observation with a custom context depends on the convention/factory API of the Micrometer version in use, so check signatures in the corresponding Javadoc rather than forcing contexts via casts.

If the handler receives no callbacks, check context type and `supportsContext` before investigating the exporter. With composite handlers, check both child handlers and how the composite selects handlers: first-matching picks only the first matching handler, whereas all-matching can invoke all matching handlers.

## 20. Quick diagnostic table

| Symptom | Possible cause | Action |
|---|---|---|
| Observation runs, yet no Timer | Missing `DefaultMeterObservationHandler` | Register handler into the right registry |
| Handler registered, yet not called | `supportsContext` returns `false` | Fix context type or support condition |
| No callbacks at all | Predicate rejects or no-op registry used | Check predicates and actual registry |
| Timer appears only after method ends | Normal Timer behavior | Inspect after stop; use `LongTaskTimer` if active state is needed |
| No Timer even though task ran | `stop` not called or async lifecycle incomplete | Guarantee stop on completion/error/cancel |
| Timer in `SimpleMeterRegistry`, missing in Prometheus | Wrong exporter/endpoint/scrape | Check registry, exposure, security, and scrape |
| Metrics have different names | `ObservationConvention` or `MeterFilter` renamed them | Check actual meter names |
| `@Observed` creates no Observation | Missing aspect/AOP or self-invocation | Check proxy and `ObservedAspect` |
| Span exists, no metrics | Missing meter handler or `MeterFilter` deny | Check metrics handler |
| Metrics exist, no span | Tracing handler/exporter/sampling | Check tracing pipeline |
| Event has no Counter | Handler does not map events or event not signaled | Check event handler/version |
| Errors have no separate Counter | Default handler attaches error to Timer tag | Create a separate Counter/event if needed |

## 21. Ordered diagnostic workflow

When an Observation produces no data, follow these steps in order to narrow the scope:

1. Confirm instrumentation is actually called; if using annotations, confirm the AOP proxy intercepts the method.
2. Record the Observation name and context type at creation time.
3. Confirm the injected registry is the registry being configured.
4. Check whether `ObservationPredicate` returns `true`.
5. Check whether the appropriate handlers are registered in the registry.
6. Check `supportsContext` of each handler.
7. Confirm the Observation goes through `start` and `stop`; for async, wait for completion per lifecycle.
8. Check `MeterRegistry` directly for Timers/Counters using `SimpleMeterRegistry` or a test registry.
9. Check whether `MeterFilter` denies or renames meters/tags.
10. If meters exist, check exporter, endpoint exposure, security, and scrape/push.
11. If tracing is missing while metrics are present, investigate tracing handlers/exporters separately.
12. Add a regression test for the exact root cause found.

Do not change multiple layers at once. Adding a handler, removing predicates, and changing exporters simultaneously makes it hard to identify the real root cause and can produce duplicate metrics.

## 22. Pre-production configuration checklist

- Instrumentation uses the exact `ObservationRegistry` managed by the application.
- `ObservationRegistry` has metrics and/or tracing handlers suited to the goal.
- Handler `supportsContext` accepts the actual context type.
- `ObservationPredicate` does not accidentally reject Observations that must be measured.
- `ObservationFilter` only enriches/normalizes data and is not expected to create meters.
- Observations always stop on success, error, and async completion.
- `MeterRegistry` is wired to the metrics handler.
- `MeterFilter` does not deny required meters.
- Conventions and filters do not alter names/tags unexpectedly.
- Spring Boot Actuator and registry exporters are configured per version.
- Metrics endpoints are exposed and secured under the right access model.
- Annotation instrumentation has AOP/aspects if required.
- No duplicate handlers registered alongside auto-configuration.
- Tests verify Timers, event Counters, error tags, and predicate behavior.
- Integration tests confirm export endpoints contain expected samples.

Observations producing no data usually stem from a broken link between instrumentation, registry, predicate, handler, and exporter. Confirm the Observation is created, handlers accept the context, and `MeterRegistry` records the meter before investigating backends. Testing each layer independently with reproductions for missing handlers, rejected predicates, mismatched contexts, and disabled exports makes root causes clear and prevents regressions.

## References

- [Micrometer - Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer - Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer - Observation Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)
- [Micrometer - Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Spring Boot - Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot - Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
