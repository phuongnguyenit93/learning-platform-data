# Handling Events, Errors, and Version-Supported Metric Data

Micrometer Observation describes an operation with a unified lifecycle: starting, opening a scope, emitting events, recording errors, and stopping. Components such as metrics, tracing, and logging register `ObservationHandler` instances to react to that lifecycle. Consequently, business code can instrument once, while each handler decides how to create Timers, Counters, spans, or logs.

An important point is that an Observation event or error does not automatically equate to a specific metric. `Observation.error()` marks an error on the context and notifies handlers; `Observation.event()` emits an event while the Observation is running. Turning them into meters depends on the registered handlers, the meter types those handlers support, and the Micrometer version in use.

This lesson belongs to the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module and focuses on handling events, errors, low/high-cardinality key-values, `DefaultMeterObservationHandler`, `ObservationConvention`, `ObservationFilter`, and notable differences across Micrometer versions.

## 1. One Observation Lifecycle, Many Handlers

An `Observation` is created in an `ObservationRegistry` together with an `Observation.Context`. When code calls lifecycle methods, handlers supporting that context type are invoked accordingly.

| Operation | Timing | Handler typically receives |
|---|---|---|
| start() | Observation begins | `onStart(context)` |
| openScope() | Sets current Observation on the thread | `onScopeOpened(context)` if needed by handler |
| event(event) | A business or technical event occurs | `onEvent(event, context)` |
| error(exception) | Work encounters an error | `onError(context)` |
| Scope.close() | Leaves current scope | `onScopeClosed(context)` if needed by handler |
| stop() | Observation ends | Filters run first, then `onStop(context)` |

`Observation.Context` is the shared data container between instrumentation and handlers. It can carry custom information such as payment type, queue name, or data for processing in `onStop()`. The context does not create meters itself; handlers decide which data to read and what signals to emit.

An `ObservationHandler` can support only one context type via `supportsContext()`. For example, an HTTP client handler may handle only `ClientRequestObservationContext`; a handler for a custom payment context may handle only `PaymentContext`. This lets one registry hold many handlers where each processes only matching data.

## 2. Distinguishing Event, Error, and Stop

These three operations answer three distinct questions:

- **Event**: what just happened while the operation was running?
- **Error**: what error did this operation encounter?
- **Stop**: when did the entire operation finish?

For example, a payment attempt might emit an `authorization.retry` event when retrying, record an error if the gateway ultimately fails, and stop when processing ends. An event does not stop the Observation; an error does not automatically stop the Observation either.

~~~text
Observation starts
       |
       +---- event: authorization.retry
       |
       +---- error(exception), if any
       |
       +---- subsequent processing
       |
Observation.stop()
       |
       +---- ObservationFilter
       |
       +---- ObservationHandler.onStop()
~~~

`Observation.observe(() -> ...)` is the convenient shortcut for synchronous operations: Micrometer starts the Observation, opens a scope, runs the lambda, marks an error if the lambda throws an exception, closes the scope, and stops the Observation. When explicit control over events or scopes is needed, `start()`, `event()`, `error()`, and `stop()` can be used separately.

## 3. Recording Events While an Observation Is Running

`Observation.event()` emits an event to registered handlers. An event has a stable name and can include a brief contextual description:

~~~java
observation.event(Observation.Event.of("authorization.retry"));
observation.event(
        Observation.Event.of("authorization.declined", "gateway returned decline")
);
~~~

Some tracing handlers can turn events into span annotations/events. Custom handlers can log or update another system. `DefaultMeterObservationHandler` in documented versions that support events increments a Counter for each event.

Events fit operationally meaningful milestones:

- `cache.hit` or `cache.miss`.
- `message.retry`.
- `payment.authorized`.
- `fallback.used`.
- `validation.rejected`.

Do not build event names from per-request data, such as `order.12345.failed` or exception messages. Event names become part of the meter name structure in the default meter handler; unbounded names can create too many meters and make dashboards hard to manage.

To carry occurrence-specific details, use context/event metadata for tracing or an appropriate handler. Do not stuff user IDs, order IDs, tokens, or exception messages into event names or metric tags.

## 4. Marking Errors with error()

When an operation fails, call `observation.error(exception)` to store the error in the context and notify handlers:

~~~java
Observation observation = Observation.start("checkout.authorize", registry);

try (Observation.Scope scope = observation.openScope()) {
    gateway.authorize(payment);
}
catch (RuntimeException exception) {
    observation.error(exception);
    throw exception;
}
finally {
    observation.stop();
}
~~~

`error()` does not replace exception handling in business logic. If an exception must propagate to the caller, still rethrow it or return an error result according to the application's contract. If the application handles the failure without rethrowing, `error()` can still be called so observability records the failure.

`error()` also does not end the Observation. Call `stop()` in `finally` or use `observe()` to ensure the lifecycle closes even on failure.

Do not treat every unsuccessful business outcome as an exception. For instance, an inventory check returning "out of stock" might be a normal business result. Decide whether to call `error()` based on the operation's semantics and instrumentation conventions.

## 5. How Are Errors Converted into Metrics?

When `DefaultMeterObservationHandler` is registered, it creates a Timer when the Observation stops. The Timer uses low-cardinality key-values and an `error` tag:

- If the Observation has an error, the `error` value is the exception class name.
- If there is no error, the `error` value is `none`.

Example:

~~~text
checkout.authorize{payment.method="card", error="none"}
checkout.authorize{payment.method="card", error="java.net.SocketTimeoutException"}
~~~

These are two separate time series because the `error` tag value differs. Backend queries can inspect successful vs. failed authorization counts, or compute error rates over total calls.

Crucially, `DefaultMeterObservationHandler` does not automatically create a separate error Counter just because `observation.error(exception)` was called. The Timer still records once when the Observation stops; the `error` tag indicates the outcome. To count a specific business failure separately, emit a stably named event or create a dedicated Counter with bounded tags.

Do not put exception messages, stack traces, or request contents into metric tags. They may contain sensitive data and create unbounded cardinality. For deep diagnosis, use traces/logs with controlled access and appropriate redaction policies.

## 6. How Are Events Converted into Counters?

In Micrometer versions with documented event mapping, `DefaultMeterObservationHandler` creates a Counter following the pattern:

~~~text
<observation-name>.<event-name>
~~~

For example, if Observation `checkout.authorize` emits event `authorization.retry`, the Counter's logical name is:

~~~text
checkout.authorize.authorization.retry
~~~

The Counter receives the low-cardinality key-values present at the time the event is emitted. Each time the same event is emitted, the corresponding Counter increments by one.

Event counters are useful for counting how often a milestone occurs inside an Observation, such as retry counts or fallback counts. If event rates per unit time are needed, the backend can calculate rates from the Counter per registry conventions.

Do not use events to replace a Timer. Counters track how many times events occurred; Timers track the count and duration of the entire Observation. One Observation can emit multiple events while still recording only one Timer when stopped.

## 7. Low-Cardinality and High-Cardinality Key-Values

Observation separates metadata into two groups:

| Type | Example | Purpose |
|---|---|---|
| Low cardinality | `payment.method=card`, `outcome=approved`, `region=ap-southeast-1` | Used as metric tags and tracing metadata |
| High cardinality | `order.id=ORD-...`, `user.id=...`, `trace.id=...` | Detailed data for tracing/logging or supporting handlers |

Low cardinality must have a finite, controllable value set. High cardinality can have a very large number of distinct values, typically IDs or unique identifiers.

Example:

~~~java
Observation observation = Observation.createNotStarted(
        "checkout.authorize", registry
)
.lowCardinalityKeyValue("payment.method", "card")
.lowCardinalityKeyValue("outcome", "approved")
.highCardinalityKeyValue("order.id", orderId)
.highCardinalityKeyValue("customer.id", customerId);
~~~

`DefaultMeterObservationHandler` uses only low-cardinality key-values as meter tags. High-cardinality key-values are excluded from metrics because they can blow up the time series count. Tracing handlers or custom handlers can still use them as supported by their backends.

Some design guidelines:

- Use HTTP route templates like `/orders/{id}` rather than URLs containing real IDs.
- Use status classes or finite outcomes instead of free-form messages.
- Use standardized service names, regions, or business types.
- Never turn request IDs, user IDs, order IDs, or trace IDs into metric tags.
- Never embed exception messages into event names.

## 8. Data Is Locked In at Different Times

An important detail is that meters are created at different points in the lifecycle:

| Meter | When created/recorded | When low-cardinality key-values are read |
|---|---|---|
| Observation Timer | On `stop()` | After filters, at stop time |
| Event Counter | When `event()` is emitted | At event time |
| Active LongTaskTimer | On `start()` if handler is configured to create it | At start time |

Implications:

- Key-values added after `start()` do not appear on an already-created `LongTaskTimer`.
- Key-values added after an event cannot alter tags of the event Counter already incremented.
- `ObservationFilter` runs before `onStop()`, so it can add key-values to the final Timer; it runs too late to change tags on event counters or already-created `LongTaskTimer`s.

If a tag is needed on `LongTaskTimer`, add the low-cardinality key-value before calling `start()`. If an event counter needs a tag, add the key-value before emitting the event. If a tag is needed only on the final Timer, a filter before stop can be an appropriate place.

## 9. Which Meters Does DefaultMeterObservationHandler Create?

`DefaultMeterObservationHandler` converts Observations into common meters:

| Meter | Meaning | Tags |
|---|---|---|
| Timer `<observation-name>` | Completion count and total duration of the Observation | Low-cardinality key-values and `error` |
| Counter `<observation-name>.<event-name>` | Number of times the event was emitted | Low-cardinality key-values at event time |
| LongTaskTimer `<observation-name>.active` | Tracks running Observations | Low-cardinality key-values present at start time |

`LongTaskTimer` is useful when knowing how many Observations are currently running and how long they have been running. It is especially helpful for long work like batch jobs or long-running requests. However, it creates extra meters and increases cost based on active Observations and tag combinations.

`LongTaskTimer` does not replace `Timer`. `LongTaskTimer` reflects still-running work; `Timer` records results once the Observation completes. Choose meter types based on dashboard needs and backend capacity.

## 10. Notable Differences Across Micrometer Versions

Do not infer behavior from examples of one version and blindly apply it to every project. Official documentation of stable branches shows an important change around `LongTaskTimer`:

| Documented version | Timer on stop | Event Counter | Active LongTaskTimer |
|---|---|---|---|
| 1.13.x–1.14.x | Observation API and handler exist; verify exact release mappings | `DefaultMeterObservationHandler` appears in examples, though docs do not detail all mappings as fully as later releases | Do not assume newer-version behavior |
| 1.15.x–1.17.x | Yes, with `error` tag | Yes, named `<observation>.<event>` | Documented as created at start by default; can be disabled via `IgnoredMeters` API in supporting releases |
| 1.18.x | Yes, with `error` tag | Yes, named `<observation>.<event>` | Changed to opt-in; default builder does not create `LongTaskTimer` |

In Micrometer 1.15–1.17, docs demonstrate registering the handler via constructor:

~~~java
registry.observationConfig()
        .observationHandler(
                new DefaultMeterObservationHandler(meterRegistry)
        );
~~~

In those versions, if you do not want to create a `LongTaskTimer`, the 1.16–1.17 documentation provides `IgnoredMeters.LONG_TASK_TIMER`:

~~~java
registry.observationConfig()
        .observationHandler(
                new DefaultMeterObservationHandler(
                        meterRegistry,
                        DefaultMeterObservationHandler.IgnoredMeters.LONG_TASK_TIMER
                )
        );
~~~

In Micrometer 1.18, configuration is documented using the builder:

~~~java
registry.observationConfig()
        .observationHandler(
                DefaultMeterObservationHandler.builder(meterRegistry).build()
        );
~~~

In 1.18, the default configuration does not create a `LongTaskTimer`. To track running Observations, enable it explicitly:

~~~java
registry.observationConfig()
        .observationHandler(
                DefaultMeterObservationHandler.builder(meterRegistry)
                        .includeActiveObservationLongTaskTimer(true)
                        .build()
        );
~~~

Micrometer Observation and `ObservationHandler` were introduced in 1.10. The 1.13–1.14 docs already cover the Observation API, events/errors, and examples using `DefaultMeterObservationHandler`; meter mappings are documented in greater detail from 1.15 onward. When a project uses an older release or a different patch version, inspect the Javadoc/source for that exact version and write tests verifying the actual meters.

Do not use constructors, `IgnoredMeters`, or builders from another version if your current dependency lacks that API. Spring Boot also manages Micrometer versions through dependency management; check the resolved Micrometer version rather than looking solely at one declared dependency.

## 11. Registering DefaultMeterObservationHandler

An empty `ObservationRegistry` will not automatically export metrics just because code creates Observations. A handler is needed to bridge Observations to `MeterRegistry`, or you rely on framework auto-configuration.

Example with the current builder API:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;

public class ObservationMetricsConfiguration {

    public ObservationRegistry createRegistry(MeterRegistry meterRegistry) {
        ObservationRegistry observationRegistry = ObservationRegistry.create();

        observationRegistry.observationConfig()
                .observationHandler(
                        DefaultMeterObservationHandler.builder(meterRegistry).build()
                );

        return observationRegistry;
    }
}
~~~

In Spring Boot, handlers may already be auto-configured when Actuator and a compatible `MeterRegistry` are present. Before registering another handler manually, check which handlers are already on the active `ObservationRegistry` to avoid creating duplicate meters or handling the same event twice.

The metrics backend receives only meters created by handlers and exported by the registry. The tracing backend can receive spans and events through dedicated tracing handlers. One Observation can produce multiple signals, yet each signal requires its corresponding handler.

## 12. Full Example: Event, Error, and Metric

The following example creates a payment Observation, emits a retry event, records an error if the gateway fails, and stops the Observation:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class CheckoutService {

    private final ObservationRegistry registry;
    private final PaymentGateway gateway;

    public CheckoutService(
            ObservationRegistry registry,
            PaymentGateway gateway) {
        this.registry = registry;
        this.gateway = gateway;
    }

    public AuthorizationResult authorize(Payment payment) {
        Observation observation = Observation.createNotStarted(
                "checkout.authorize", registry
        )
        .lowCardinalityKeyValue("payment.method", payment.method())
        .lowCardinalityKeyValue("payment.provider", "primary")
        .highCardinalityKeyValue("order.id", payment.orderId());

        observation.start();

        try (Observation.Scope scope = observation.openScope()) {
            observation.event(
                    Observation.Event.of("authorization.retry")
            );

            return gateway.authorize(payment);
        }
        catch (RuntimeException exception) {
            observation.error(exception);
            throw exception;
        }
        finally {
            observation.stop();
        }
    }
}
~~~

If the gateway succeeds, the Timer records with `error=none`. If the gateway throws an exception, the Timer records with an `error` tag holding the exception class name. The retry event increments the matching event Counter when the handler supports that mapping.

This example emits a retry event for illustration. In real code, emit the retry event only when an actual retry occurs; do not emit a retry event on every request. If multiple attempts occur, emit the same event name multiple times so the Counter reflects the total retry count.

## 13. ObservationFilter Enriches or Normalizes Data Before Stop

`ObservationFilter` receives a context and returns a modified context. Filters run before handlers receive `onStop()`. Use them when adding common metadata or normalizing data for the final Timer.

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

public class EnvironmentObservationFilter implements ObservationFilter {

    @Override
    public Observation.Context map(Observation.Context context) {
        return context.addLowCardinalityKeyValue(
                KeyValue.of("deployment.environment", "production")
        );
    }
}
~~~

Registering the filter:

~~~java
observationRegistry.observationConfig()
        .observationFilter(new EnvironmentObservationFilter());
~~~

A filter can apply across many Observations in the registry. Keep added low-cardinality values bounded. If a filter queries cloud metadata or external configuration, avoid slow I/O on every stop; snapshot configuration upfront and reuse the cached value.

Filters run at stop, so tags added by a filter do not appear on event Counters already created earlier. Nor do they appear on `LongTaskTimer` if `LongTaskTimer` was created at start.

## 14. ObservationConvention Standardizes Names and Key-Values

`ObservationConvention` separates naming and metadata rules from execution code. Instrumentation creates an Observation with an appropriate context; the convention determines the name, contextual name, and low/high-cardinality key-values.

Example custom context for tax calculation:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

class TaxContext extends Observation.Context {
    private final String taxType;
    private final String customerId;

    TaxContext(String taxType, String customerId) {
        this.taxType = taxType;
        this.customerId = customerId;
    }

    String taxType() {
        return taxType;
    }

    String customerId() {
        return customerId;
    }
}

class TaxObservationConvention
        implements ObservationConvention<TaxContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof TaxContext;
    }

    @Override
    public String getName() {
        return "tax.calculate";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(TaxContext context) {
        return KeyValues.of(
                KeyValue.of("tax.type", context.taxType())
        );
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(TaxContext context) {
        return KeyValues.of(
                KeyValue.of("customer.id", context.customerId())
        );
    }
}
~~~

In the example, tax type has a bounded value set so it is low cardinality. Customer ID is an individual identifier so it is high cardinality. The default meter handler uses only the low-cardinality portion for metric tags.

If instrumentation allows passing a custom convention, the caller-supplied convention takes precedence over a matching global convention; if none is supplied, a matching global convention is chosen; finally, the default convention is used. To add metadata regardless of which convention was chosen, use an `ObservationFilter`.

## 15. ObservationPredicate Decides Whether to Create an Observation

`ObservationPredicate` is invoked when creating an Observation and decides whether the Observation executes or becomes a no-op. It fits skipping unnecessary Observations based on conditions known upfront.

~~~java
observationRegistry.observationConfig()
        .observationPredicate((name, context) ->
                !"internal.noise".equals(name)
        );
~~~

If the predicate returns `false`, the Observation becomes a no-op and handlers do not record lifecycle signals as a normal Observation. Predicates are not the place to add tags or modify context; use conventions or filters for that.

Do not use predicates to suppress all errors or all slow requests. Doing so can hide signals needed for investigation. Whenever skipping an activity type, ensure there is a clear rationale and check the impact on both metrics and tracing.

## 16. Writing Custom Handlers for Events and Errors

When custom handling of a specific event/error type is needed, you can write an `ObservationHandler`. The handler receives only contexts it supports:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public class PaymentAuditHandler
        implements ObservationHandler<PaymentContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentContext;
    }

    @Override
    public void onError(PaymentContext context) {
        auditLogger.recordFailure(
                context.getError(),
                context.taxType()
        );
    }

    @Override
    public void onEvent(
            Observation.Event event,
            PaymentContext context) {
        auditLogger.recordEvent(event, context.taxType());
    }
}
~~~

Registering the handler with the registry:

~~~java
observationRegistry.observationConfig()
        .observationHandler(new PaymentAuditHandler());
~~~

This is an illustrative example; `PaymentContext` and `auditLogger` represent application components. Custom handlers should not perform long synchronous network work inside Observation lifecycle callbacks. To emit logs/audits externally, consider a bounded queue or non-blocking recording mechanism.

If a handler records metrics manually, keep meter names and tags bounded. Avoid creating new Counters per exception class/message or dynamic event name. You can use `DefaultMeterObservationHandler` for standard Timers and event counters, and add custom handlers for domain-specific needs.

## 17. Testing Event/Error Mapping to Metrics

Use `SimpleMeterRegistry` to check meters created from Observations. The following example uses the Micrometer 1.18 builder API:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationMetricsTest {

    @Test
    void mapsEventAndErrorToMeters() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();

        observations.observationConfig().observationHandler(
                DefaultMeterObservationHandler.builder(meters).build()
        );

        Observation observation = Observation.createNotStarted(
                "checkout.authorize", observations
        )
        .lowCardinalityKeyValue("payment.method", "card")
        .highCardinalityKeyValue("order.id", "ORD-123");

        observation.start();
        observation.event(Observation.Event.of("authorization.retry"));
        observation.error(new IllegalStateException("gateway failed"));
        observation.stop();

        assertThat(meters.get("checkout.authorize")
                .tag("payment.method", "card")
                .tag("error", IllegalStateException.class.getName())
                .timer()
                .count()).isEqualTo(1);

        assertThat(meters.get("checkout.authorize.authorization.retry")
                .tag("payment.method", "card")
                .counter()
                .count()).isEqualTo(1);
    }
}
~~~

The test verifies:

- The Timer is recorded when the Observation stops.
- The `error` tag holds the exception class name.
- The event creates a Counter named from the Observation and event.
- Low-cardinality tags appear on the meters.
- High-cardinality `order.id` does not become a meter tag.

When testing `LongTaskTimer`, tests must adapt by version: in Micrometer 1.15–1.17 docs, active meters are described as created by default; in 1.18, `includeActiveObservationLongTaskTimer(true)` must be enabled to expect that meter. Do not write a single assertion assuming identical behavior across all versions.

## 18. Common Mistakes

| Symptom | Possible cause | How to handle |
|---|---|---|
| Observation exists but no Timer appears | No meter handler registered or Observation not stopped | Check registry/handlers and lifecycle |
| Timer exists without error tag | `observation.error(exception)` not called before stop | Record error in catch or use `observe()` |
| Error tag exists but no error Counter | Default handler represents errors on the Timer; does not create a separate error Counter | Use events or domain Counters if needed |
| Event emitted but no Counter | Handler/version/registry does not support event mapping or event was not emitted | Check `DefaultMeterObservationHandler` and version |
| Event Counter missing a tag | Key-value added after the event occurred | Add low-cardinality key-values before emitting the event |
| LongTaskTimer missing a tag | Key-value added after start | Add tags before start and verify version |
| High-cardinality key missing in metrics | Handler excludes high-cardinality values from meter tags by design | Look up that metadata in traces/logs if supported by handlers |
| Meter increments unexpectedly | Event emitted multiple times, handler registered twice, or dynamic event names | Check emission count and registry configuration |
| Observation skipped | `ObservationPredicate` returned false | Inspect predicate conditions |

## 19. Verification Process by Project Version

When upgrading Micrometer or Spring Boot, verify step by step:

1. Identify the actual Micrometer version resolved in the dependency tree.
2. Check whether `DefaultMeterObservationHandler` uses a constructor or builder in that version.
3. Check Timer, event Counter, and `LongTaskTimer` mappings in the docs/Javadoc for that exact version.
4. Confirm whether `LongTaskTimer` is default-on or opt-in.
5. Verify `ObservationHandler` and custom handlers are registered on the right `ObservationRegistry`.
6. Verify `ObservationFilter` runs before `onStop` and tags are added at the right time.
7. Run tests with `SimpleMeterRegistry` to confirm meter names, tags, and recording counts.
8. Check the actual export endpoint because registries may normalize meter names per backend.

Do not take code snippets from a newer documentation branch and drop them verbatim into a project with older dependencies. Check the version, compile, and test the mappings rather than assuming identical builder/constructor APIs.

## 20. Operational Checklist

Before relying on events and errors to produce metrics, verify:

- Observations have the corresponding handlers registered.
- Every Observation is stopped exactly once.
- Errors are marked with `error()` before stopping.
- Exceptions still follow the business contract.
- Event names are stable and have finite value sets.
- Events are emitted at the right moments and not accidentally duplicated.
- Low-cardinality key-values are added before the meter needs to read them.
- High-cardinality key-values are never put into metric tags.
- `DefaultMeterObservationHandler` mappings are verified for your version.
- Whether `LongTaskTimer` is default or opt-in is confirmed.
- Handlers are not duplicated alongside Spring Boot auto-configuration.
- Tests verify Timers, event Counters, error tags, and tag cardinality.
- Actual meter names and tags are checked on the export endpoint.

Observation provides a unified lifecycle for handlers to react to events, errors, and stops. `DefaultMeterObservationHandler` turns duration into a Timer, events into Counters, and optionally tracks running Observations with a `LongTaskTimer` depending on version and configuration. Understanding when each meter reads key-values, separating low from high cardinality, and checking your exact version's API ensures metrics accurately reflect operations without creating unnecessary time series.

## References

- [Micrometer 1.18 - Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer 1.17 - Observation Components](https://docs.micrometer.io/micrometer/reference/1.17/observation/components.html)
- [Micrometer 1.16 - Observation Components](https://docs.micrometer.io/micrometer/reference/1.16/observation/components.html)
- [Micrometer 1.15 - Observation Components](https://docs.micrometer.io/micrometer/reference/1.15/observation/components.html)
- [Micrometer 1.14 - Observation Components](https://docs.micrometer.io/micrometer/reference/1.14/observation/components.html)
- [Micrometer 1.13 - Observation Components](https://docs.micrometer.io/micrometer/reference/1.13/observation/components.html)
- [Micrometer - High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html)
