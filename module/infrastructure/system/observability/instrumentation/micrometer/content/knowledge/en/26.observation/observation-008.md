# Recording Exceptions with error and Arbitrary Signals with event

Micrometer Observation does not just measure the start and end time of an operation. While an operation is running, application code can tell the Observation that an exception occurred using `error`, or that a meaningful event occurred using `event`. These signals are forwarded to `ObservationHandler` instances registered on `ObservationRegistry`; handlers decide how to create metrics, span events, logs, or other observability actions.

The two APIs serve two different purposes. `error(Throwable)` records the error status of the operation and gives handlers access to the exception. `event(Event)` marks a point occurring in the operation lifecycle, such as `payment.authorized` or `cache.miss`. An event does not automatically mean the operation failed; an operation can emit multiple events and then complete either successfully or with failure.

## Observation Lifecycle and the Place of error/event

An Observation typically goes through these steps:

1. Create the Observation with a name, registry, and metadata.
2. Call `start` to begin the observed operation.
3. Open a scope if needed to place the current Observation into the execution context.
4. Emit an `event` when there is a business or technical signal to record.
5. Call `error(exception)` when the operation encounters a reportable failure.
6. Call `stop` when the operation finishes.

`ObservationHandler` receives callbacks corresponding to this lifecycle:

| API | Handler callback | Meaning |
|---|---|---|
| `observation.start()` | `onStart(context)` | Operation starts |
| `observation.event(event)` | `onEvent(event, context)` | An event occurs during the operation |
| `observation.error(exception)` | `onError(context)` | Operation encounters an error |
| `observation.stop()` | `onStop(context)` | Operation ends |

~~~mermaid
sequenceDiagram
    participant App as Business code
    participant Obs as Observation
    participant Handler as ObservationHandler
    App->>Obs: createNotStarted(...)
    App->>Obs: start()
    Obs->>Handler: onStart(context)
    App->>Obs: event(payment.authorized)
    Obs->>Handler: onEvent(event, context)
    App->>Obs: error(exception) if any
    Obs->>Handler: onError(context)
    App->>Obs: stop()
    Obs->>Handler: onStop(context)
~~~

Not every operation emits events or errors. For a normal successful operation, the minimal sequence is typically `start` then `stop`. If an error occurs, call `error` before `stop` so handlers see the error when finalizing the Observation.

## Reporting Errors with Observation.error(...)

When an exception represents a failure of the operation, call `observation.error(exception)`. This API attaches the exception to `Observation.Context` and notifies matching handlers. It does not rethrow the exception itself, does not replace business error handling, and does not automatically end the Observation.

Example calling a payment gateway:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {
    private final ObservationRegistry observationRegistry;
    private final PaymentGateway gateway;

    public PaymentService(
            ObservationRegistry observationRegistry,
            PaymentGateway gateway) {
        this.observationRegistry = observationRegistry;
        this.gateway = gateway;
    }

    public PaymentResult authorize(PaymentCommand command) {
        Observation observation = Observation.createNotStarted(
                        "payment.authorize", observationRegistry)
                .lowCardinalityKeyValue(
                        "provider", normalizeProvider(command.provider()));

        observation.start();
        try (Observation.Scope scope = observation.openScope()) {
            return gateway.authorize(command);
        } catch (RuntimeException | Error exception) {
            observation.error(exception);
            throw exception;
        } finally {
            observation.stop();
        }
    }

    private String normalizeProvider(String provider) {
        return switch (provider) {
            case "bank-a", "bank-b", "wallet" -> provider;
            default -> "other";
        };
    }
}
~~~

The code preserves the gateway's failure behavior: after reporting `error` to the Observation, it rethrows the exception for the calling layer to handle. The `finally` block guarantees the Observation is stopped on both success and failure. The scope is closed automatically upon leaving try-with-resources, before `finally` calls `stop`.

The `provider` tag has a finite set of values. Do not put payment IDs, customer IDs, exception messages, or request IDs into low-cardinality key values. If a request needs to be identified in a trace, consider a high-cardinality key value only when data policy and the tracing backend permit; high-cardinality key values are not used as metric tags by `DefaultMeterObservationHandler`.

## Using observe(...) to Manage Lifecycle Automatically

For synchronous operations, `Observation.observe(...)` is usually cleaner and less error-prone than calling `start`, `openScope`, `error`, closing scope, and `stop` manually. This method executes the Observation lifecycle, sets the scope while running the lambda, records any exception if the lambda throws, and closes the scope and stops before returning the result or rethrowing the error.

~~~java
public PaymentResult authorize(PaymentCommand command) {
    Observation observation = Observation.createNotStarted(
                    "payment.authorize", observationRegistry)
            .lowCardinalityKeyValue(
                    "provider", normalizeProvider(command.provider()));

    return observation.observe(() -> gateway.authorize(command));
}
~~~

If you need to emit an event mid-operation, keep the `observation` variable to call `event` inside the lambda:

~~~java
public PaymentResult authorize(PaymentCommand command) {
    Observation observation = Observation.createNotStarted(
                    "payment.authorize", observationRegistry)
            .lowCardinalityKeyValue(
                    "provider", normalizeProvider(command.provider()));

    return observation.observe(() -> {
        PaymentResult result = gateway.authorize(command);
        if (result.approved()) {
            observation.event(Observation.Event.of(
                    "payment.authorized",
                    "Payment provider accepted authorization"));
        } else {
            observation.event(Observation.Event.of(
                    "payment.declined",
                    "Payment provider declined authorization"));
        }
        return result;
    });
}
~~~

In the example, a decline is a business outcome represented by an event. It is not necessarily an exception. If business rules consider a decline an operation failure, you can choose another handling approach, provided definitions stay consistent across code, metrics, and dashboards. Do not mark every valid decline result as an exception just to generate an error signal.

`observe(...)` handles exceptions actually thrown by the lambda. If code catches an exception and converts it into a fallback result inside the lambda, the Observation does not automatically know an exception ever occurred. If you need to preserve that signal, call `observation.error(exception)` at the catch point before converting the result.

## Emitting Events with Observation.event(...)

An event represents a signal occurring at a point in time during the Observation lifecycle. Example:

~~~java
observation.event(Observation.Event.of("payment.authorized"));
~~~

A description can also be supplied for the event:

~~~java
observation.event(Observation.Event.of(
        "payment.authorized",
        "Authorization accepted by payment provider"));
~~~

Event names should be stable and low-cardinality. Names such as `payment.authorized`, `payment.declined`, `retry.scheduled`, or `cache.miss` are much more suitable than names concatenated from payment IDs, exception messages, or input data. Descriptions should likewise avoid tokens, personal information, or secret contents.

One Observation can emit multiple events:

~~~java
observation.event(Observation.Event.of("payment.requested"));
observation.event(Observation.Event.of("payment.authorized"));
observation.event(Observation.Event.of("receipt.created"));
~~~

Events describe milestones that happened inside the same operation. They do not replace audit logs or a business event bus: Observation events serve telemetry and depend on configured handlers, pipelines, and retention policies.

## How Do error and event Differ?

| Aspect | `error(exception)` | `event(event)` |
|---|---|---|
| Purpose | Report that the operation encountered an error | Signal a milestone or occurrence |
| Input data | `Throwable` | `Observation.Event` |
| Callback | `onError(context)` | `onEvent(event, context)` |
| Effect on error state | Attaches error to context | Does not automatically mark the operation failed |
| Examples | Timeout, database unavailable, unexpected exception | `payment.authorized`, `retry.scheduled`, `cache.miss` |
| Timing | When an error is detected | Right at the milestone to record |

An operation can both emit events and encounter an error. For example, `payment.requested` and `payment.gateway.called` occur before the gateway times out. The events still describe the progress that took place; `error` reports that the final outcome failed. In that case the Observation stops with an errored context.

Do not use `event` instead of `error` simply to avoid attaching error status. Conversely, do not call `error` for every business event like `payment.declined` if that is a valid outcome under the business contract.

## DefaultMeterObservationHandler Turns error and event into Metrics

Micrometer provides `DefaultMeterObservationHandler` to convert the Observation lifecycle into meters. When this handler is registered on `ObservationRegistry`, it creates the following metrics:

| Signal | Meter created | Timing |
|---|---|---|
| Completed Observation | Timer named equal to the observation name | On stop |
| Observation with error | Timer still recorded, with `error` tag holding the exception class name | On stop |
| Observation emits event | Counter named `<observation-name>.<event-name>` | Each time the event occurs |
| Running Observation | `LongTaskTimer` with `.active` suffix if opt-in configured | On start and stop |

By default, the Timer receives the Observation's low-cardinality key values and the `error` tag. When there is no error, the `error` value is typically `none`. Event counters receive the low-cardinality key values already present at the time the event is emitted. High-cardinality key values are excluded from metric tags to prevent uncontrolled cardinality growth.

For example, an Observation named `payment.authorize` emitting event `payment.authorized` can create a counter:

~~~text
payment.authorize.payment.authorized
~~~

If an Observation named `payment.authorize` ends with `IllegalStateException`, the `payment.authorize` Timer can have the tag:

~~~text
error="java.lang.IllegalStateException"
~~~

The final metric name may be normalized by the registry per backend. With Prometheus, dots may become underscores. Check the exposition endpoint before writing queries.

Event counters appear only if `ObservationRegistry` has a handler that converts events into meters, such as `DefaultMeterObservationHandler`. Calling `event(...)` on a registry without an appropriate handler does not automatically create a `Counter` in `MeterRegistry`.

## Configuring Handlers in Standalone Applications

In applications not using Spring Boot, `DefaultMeterObservationHandler` can be registered directly:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;

public class ObservationConfiguration {
    public static ObservationRegistry createRegistry(MeterRegistry meterRegistry) {
        ObservationRegistry observationRegistry = ObservationRegistry.create();
        observationRegistry.observationConfig().observationHandler(
                DefaultMeterObservationHandler.builder(meterRegistry).build());
        return observationRegistry;
    }
}
~~~

Once the handler is registered, Observations managed by this registry can produce Timers and event Counters in the provided `MeterRegistry`. If tracing is needed, register a matching tracing handler on the same registry; not every event needs to create a separate metric.

## Configuring Custom Handlers in Spring Boot

Spring Boot uses Micrometer Observation for metrics and tracing. When Actuator and appropriate registry/tracing implementations are present, Boot configures standard handlers on `ObservationRegistry`. Beans of type `ObservationHandler` in the `ApplicationContext` are automatically registered on the Boot-managed registry.

You can add a custom handler as a bean or component:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.springframework.stereotype.Component;

@Component
public class ObservationSignalHandler
        implements ObservationHandler<Observation.Context> {

    private static final System.Logger LOG =
            System.getLogger(ObservationSignalHandler.class.getName());

    @Override
    public void onError(Observation.Context context) {
        Throwable error = context.getError();
        if (error != null) {
            LOG.log(System.Logger.Level.WARNING,
                    "Observation failed with {0}",
                    error.getClass().getSimpleName());
        }
    }

    @Override
    public void onEvent(
            Observation.Event event,
            Observation.Context context) {
        LOG.log(System.Logger.Level.DEBUG,
                "Observation event: {0}", event);
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }
}
~~~

This handler illustrates receiving signals to log. It does not replace `DefaultMeterObservationHandler`. If registered globally like in the example, it can receive errors and events from many Observation types across the application. In large systems, restrict handlers by context type or registry structure if you only want to handle a subset of operations.

Do not log full exception messages or business objects by default. Messages can contain SQL, URLs, tokens, or user data. Use exception classes and standardized error codes for safe logging; necessary details should follow security and redaction policies.

## Key-Value Ordering and Event Emission Timing

Event counters use the low-cardinality key values available at the moment the event occurs. Therefore, add the required classification dimensions before emitting the event:

~~~java
Observation observation = Observation.createNotStarted(
                "payment.authorize", observationRegistry)
        .lowCardinalityKeyValue("provider", "bank-a")
        .lowCardinalityKeyValue("payment.method", "card");

observation.start();
observation.event(Observation.Event.of("payment.authorized"));
observation.stop();
~~~

If a low-cardinality key value is added only after the event, the counter created from the earlier event cannot retroactively pick up the missing tag. The Timer created on stop can see low-cardinality key values added before stop time. For consistent metrics, set metadata before `start` or at least before any event that needs it.

High-cardinality key values like `payment.id` can be useful in traces, yet should not be used as metric dimensions. For metrics, pick bounded dimensions such as `provider`, `payment.method`, `region`, or `outcome`.

## Event Is Not a Replacement for the Counter API

If you need to count a milestone occurring inside an Observation, `event` can produce a Counter through `DefaultMeterObservationHandler`. If you need an independent Counter not tied to an Observation lifecycle, use the `Counter` API directly. Both approaches serve different purposes:

| Need | Appropriate approach |
|---|---|
| Count `payment.authorized` occurring inside `payment.authorize` Observation | `observation.event(...)` with meter handler |
| Count total imported files in a place without an Observation | `Counter.increment()` |
| Record when `retry.scheduled` happens inside a workflow | `observation.event(...)` |
| Measure duration of each retry attempt separately | Separate Timer or Observation per attempt |
| Count business outcomes after transaction commit | Counter at commit point or appropriate business event |

Do not both emit an event and increment a Counter with the same name and meaning for a single occurrence if dashboards later treat them as two independent sources. Choose one owning source for each metric.

## Testing error and event with SimpleMeterRegistry

You can verify the behavior of `DefaultMeterObservationHandler` without an external backend:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationSignalTest {
    @Test
    void eventCreatesCounterAndErrorIsAttachedToTimer() {
        MeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig().observationHandler(
                DefaultMeterObservationHandler.builder(meters).build());

        Observation successful = Observation.createNotStarted(
                        "payment.authorize", observations)
                .lowCardinalityKeyValue("provider", "bank-a");
        successful.start();
        successful.event(Observation.Event.of(
                "payment.authorized", "Authorization accepted"));
        successful.stop();

        Observation failed = Observation.createNotStarted(
                        "payment.capture", observations)
                .lowCardinalityKeyValue("provider", "bank-a");
        failed.start();
        failed.error(new IllegalStateException("capture failed"));
        failed.stop();

        Counter eventCounter = meters.get(
                        "payment.authorize.payment.authorized")
                .tag("provider", "bank-a")
                .counter();
        assertThat(eventCounter.count()).isEqualTo(1.0);

        Timer failedTimer = meters.get("payment.capture")
                .tag("provider", "bank-a")
                .tag("error", IllegalStateException.class.getName())
                .timer();
        assertThat(failedTimer.count()).isEqualTo(1);

        Timer successfulTimer = meters.get("payment.authorize")
                .tag("provider", "bank-a")
                .tag("error", "none")
                .timer();
        assertThat(successfulTimer.count()).isEqualTo(1);

        meters.close();
    }
}
~~~

The test checks three separate outcomes: an event creates a Counter; a failed Observation produces a Timer with an `error` tag; a successful Observation produces a Timer with `error=none`. Metric names in `SimpleMeterRegistry` follow Micrometer rules; registries exporting to Prometheus can normalize names upon exposition.

If you want to test a custom handler, create a test handler that records `onError` and `onEvent` counts into an `AtomicInteger` or thread-safe list, register the handler on `ObservationRegistry`, and assert the callbacks were invoked. There is no need to check console logs to verify the lifecycle.

## Distinguishing Actual Errors from Business Outcomes

Not every unexpected result is an exception. For example:

- A payment declined by bank rules can be a valid business outcome: emit event `payment.declined`.
- A gateway failing to respond within timeout can be a technical error: call `error(timeoutException)`.
- A user submitting invalid data can be represented as a validation rejected outcome or an error depending on the API contract and system error classification.
- A scheduled retry is an event `retry.scheduled`; if the final retry fails, the operation can end with `error`.

Defining semantics clearly prevents error rates from being inflated by normal business outcomes. Dashboards need to distinguish valid decline counts from technical errors rather than lumping everything into a single `error` tag.

## Cardinality and Data Protection

Event names and low-cardinality key values are used to create metric dimensions. If you concatenate IDs or arbitrary strings into the event name, each value can create a new Counter:

~~~java
// Avoid: each payment ID can create a different event name.
observation.event(Observation.Event.of(
        "payment." + command.paymentId()));
~~~

Use fixed event names:

~~~java
observation.event(Observation.Event.of("payment.authorized"));
~~~

Place identifiers needed for investigation into traces or logs per data policy. High-cardinality key values should only be used when the tracing backend and retention policies permit. Do not put passwords, access tokens, card numbers, emails, or request payloads into Observation metadata.

Event volume should also be meaningful. Do not emit an event for every high-frequency internal loop iteration without a clear observability need; metric counters and trace events all carry storage, transport, and query costs.

## Common Mistakes

| Symptom | Common cause | How to handle |
|---|---|---|
| No Timer with `error` tag visible | `error(exception)` not called, handler not registered, or Observation not stopped | Check `error` call, registry handlers, and `stop` |
| Calling `error` yet exception is not returned to caller | `error(...)` only signals handlers, does not rethrow exception | Rethrow or handle exception per business contract |
| Event does not create Counter | Missing `DefaultMeterObservationHandler` or handler does not support context | Check `ObservationRegistry` and handlers |
| Event Counter missing tags | Low-cardinality key values added after the event occurred | Add metadata before emitting the event |
| Every decline increases error rate | Valid business outcomes reported as exceptions | Use a separate event if decline is not a technical error |
| Cardinality spikes rapidly | Event name or tag contains IDs, URLs, exception messages | Use event names and tags with finite value sets |
| Handler not invoked in Spring Boot | Bean not in `ApplicationContext` or custom registry is not Boot-managed | Check bean discovery and the actual registry |
| Handler logs too much data | Logging full exception or event context | Limit content, use appropriate log levels and redaction |
| Timer not created | Observation not stopped or missing matching meter handler | Verify lifecycle and `DefaultMeterObservationHandler` |

## Implementation Checklist

- [ ] Identify which exceptions truly represent operation failures.
- [ ] Call `error(exception)` before `stop` when the operation encounters a reportable error.
- [ ] Still handle or rethrow the exception per business contract; do not rely on `error(...)` to replace error handling.
- [ ] Call `stop` on every exit path, including on exception.
- [ ] Use `event` for milestones, not to simulate error status.
- [ ] Keep event names stable and low-cardinality.
- [ ] Add low-cardinality key values before emitting events.
- [ ] Do not put IDs, tokens, PII, or exception messages into metric tags.
- [ ] Verify `DefaultMeterObservationHandler` or custom handlers are registered.
- [ ] Check Timer `error` tags and event Counters in a test registry.
- [ ] Do not both emit an event and manually increment a Counter for the same metric.
- [ ] Test successful operations, errored operations, and events emitted mid-operation.

## References

- [Micrometer Observation - Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer Observation - Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Spring Boot - Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)

`error` and `event` enrich the Observation lifecycle with additional information. `error` records an exception so handlers process failure state; `event` marks a signal occurring during the operation. When `DefaultMeterObservationHandler` is configured, `stop` creates a Timer with an `error` tag and each event can create a dedicated Counter. Keeping event names and low-cardinality key values stable, while handling exceptions and ending Observations properly, ensures metrics and traces accurately reflect what occurred.
