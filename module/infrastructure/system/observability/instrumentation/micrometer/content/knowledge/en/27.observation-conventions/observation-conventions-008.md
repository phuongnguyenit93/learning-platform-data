# ObservationFilter to Enrich or Remove Information Across the Lifecycle

## Objectives

Micrometer Observation lets instrumentation create an Observation with a Context containing state and metadata. In a large application, multiple libraries may create Observations following their own conventions. Some details need to be added uniformly to every Observation—such as deployment region—while certain key-values may need to be normalized or removed before handlers process the final result.

`ObservationFilter` is an extension point for transforming `Observation.Context` when an Observation stops. Filters are called after earlier lifecycle callbacks and right before `ObservationHandler.onStop()` callbacks. Therefore, they are well suited for enriching or removing metadata for final processing, while carrying one important limitation: a filter cannot retroactively modify information that a handler already consumed at `onStart` or when an event occurred.

After this lesson, you will be able to:

- Register an `ObservationFilter` on `ObservationRegistry`.
- Add low-cardinality or high-cardinality key-values.
- Remove key-values that are no longer appropriate.
- Promote a key-value from high cardinality to low cardinality once values are bounded.
- Distinguish `ObservationFilter` from `ObservationConvention`, `ObservationPredicate`, and `ObservationHandler`.
- Test metadata before and after filtering, including impacts on `Timer`.

## Where Does ObservationFilter Fit in the Lifecycle?

An Observation goes through these main stages:

1. Create the Observation and Context.
2. Select a convention to determine the name and default key-values.
3. Run `ObservationPredicate` to decide whether to create a real Observation or a no-op.
4. Start the Observation and invoke `ObservationHandler.onStart()`.
5. During execution, handlers may receive scope, event, or error callbacks.
6. When `Observation.stop()` is called, `ObservationFilter` transforms the Context.
7. After filtering, `ObservationHandler.onStop()` receives the transformed Context.

Diagram:

~~~text
Create Observation + Context
          |
          v
ObservationConvention
  name + key-values
          |
          v
ObservationPredicate
  allow or no-op
          |
          v
Observation.start()
          |
          v
ObservationHandler.onStart()
          |
          v
Scope / Event / Error
          |
          v
Observation.stop()
          |
          v
ObservationFilter.map(context)
          |
          v
ObservationHandler.onStop()
          |
          v
Timer / Span / Log output
~~~

`ObservationFilter` participates only at the stop step. It does not run for every callback and does not decide whether the Observation is created.

### Why Application Timing Matters

`DefaultMeterObservationHandler` clearly illustrates the difference between callbacks:

- The `Timer` is created in `onStop` and uses low-cardinality key-values present at that time.
- The `Counter` for an Observation event is updated when the event occurs, using low-cardinality key-values available at event time.
- The `LongTaskTimer` tracking an active Observation is created in `onStart` and receives only low-cardinality key-values available at start time.

Consequently, a low-cardinality key added by an `ObservationFilter` can appear on the final `Timer`, but cannot retroactively appear on a `Counter` recorded by an earlier event or a `LongTaskTimer` created at start.

If metadata must be present from the start of the lifecycle, add it before start via `ObservationConvention` or when creating the Observation. Use filters for post-processing before `onStop`.

## What Kinds of Information Does Observation.Context Hold?

`Observation.Context` is a mutable, map-like structure attached to an Observation. It carries data between instrumentation and `ObservationHandler` instances.

Two groups of information must be distinguished:

| API | Purpose | Automatically Becomes a Tag? |
|---|---|---|
| `context.put(key, value)` | Stores internal data or custom state | No |
| `addLowCardinalityKeyValue(...)` | Adds metadata with a bounded set of values | Can become a metrics and tracing tag |
| `addHighCardinalityKeyValue(...)` | Adds metadata with many or virtually unbounded values | Used for tracing; excluded from default metric tags |
| `removeLowCardinalityKeyValue(key)` | Removes a low-cardinality key-value from Context metadata | No longer exposed from the removed Context entry |
| `removeHighCardinalityKeyValue(key)` | Removes a high-cardinality key-value from Context metadata | No longer exposed from the removed Context entry |

Low cardinality covers values with a bounded, controlled set—such as region, operation, result, or message type. High cardinality covers values that can vary almost per request—such as request ID, user ID, or message ID.

The `removeLowCardinalityKeyValue()` and `removeHighCardinalityKeyValue()` methods were introduced in Micrometer 1.10.1. If your project uses an older version, check the API against your BOM before applying these examples.

Do not use `context.remove("request.id")` to delete a tag. `remove()` operates on the internal state map; use `removeLowCardinalityKeyValue()` or `removeHighCardinalityKeyValue()` for the corresponding metadata.

## Adding Shared Metadata Across All Observations

A common use case is attaching a region or deployment zone to all Observations. Create an immutable filter that captures configuration once and adds the key-value as Context passes through:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

public final class DeploymentObservationFilter implements ObservationFilter {
    private final String region;

    public DeploymentObservationFilter(String region) {
        this.region = region;
    }

    @Override
    public Observation.Context map(Observation.Context context) {
        context.addLowCardinalityKeyValue(
                KeyValue.of("deployment.region", region)
        );
        return context;
    }
}
~~~

In a Spring Boot application, you can declare the filter as a bean:

~~~java
import io.micrometer.observation.ObservationFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class ObservationConfiguration {

    @Bean
    ObservationFilter deploymentObservationFilter(Environment environment) {
        String region = environment.getProperty(
                "app.deployment.region", "unknown");
        return new DeploymentObservationFilter(region);
    }
}
~~~

Spring Boot automatically registers `ObservationFilter` beans on the auto-configured `ObservationRegistry`. Thus, the filter bean above applies to Observations using that registry.

In applications without Spring Boot, register it directly:

~~~java
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
        .observationFilter(new DeploymentObservationFilter("ap-southeast-1"));
~~~

Use clearly namespaced key names like `deployment.region` to avoid colliding with keys provided by other instrumentations or libraries.

## Removing Key-Values That Are No Longer Appropriate

A filter can strip metadata from the Context before handlers receive `onStop`. For example, an instrumentation that attached a request ID for tracing might decide not to forward that key to stop-phase handlers:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

public final class RequestMetadataFilter implements ObservationFilter {

    @Override
    public Observation.Context map(Observation.Context context) {
        context.removeHighCardinalityKeyValue("request.id");
        context.removeHighCardinalityKeyValue("customer.id");
        return context;
    }
}
~~~

You can remove a low-cardinality key if it is no longer useful for final output:

~~~java
context.removeLowCardinalityKeyValue("debug.mode");
~~~

Remove keys only after verifying downstream handlers do not need them. Removing a dimension used by dashboards or alerts can break breakdowns along that dimension.

### Filters Are Not a Security Boundary

Filters run only before `onStop`. An `ObservationHandler` that already received the Context in `onStart`, `onError`, or `onEvent` may have read, logged, or added the data to a span before the filter ran. Therefore, never put passwords, access tokens, payment details, or personal data into the Context hoping to strip them at the end of the lifecycle.

If a value must never appear in telemetry, remove or sanitize it before adding it to the Observation. A filter is only a supplementary post-processing layer.

## Controlled Promotion from High Cardinality to Low Cardinality

Some integrations place destination names in a high-cardinality key because a destination might be a temporary queue with constantly changing names. In systems using only a fixed set of queues, the destination can be valuable as a metric dimension.

Only promote a key to low cardinality after checking its value against an allowlist:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

import java.util.Set;

public final class MessagingDestinationFilter implements ObservationFilter {
    private final Set<String> knownDestinations =
            Set.of("orders", "payments", "dead-letter");

    @Override
    public Observation.Context map(Observation.Context context) {
        KeyValue destination = context.getHighCardinalityKeyValue(
                "messaging.destination.name");

        if (destination != null
                && knownDestinations.contains(destination.getValue())) {
            context.removeHighCardinalityKeyValue(destination.getKey());
            context.addLowCardinalityKeyValue(destination);
        }

        return context;
    }
}
~~~

Result:

- `orders`, `payments`, and `dead-letter` are moved into low-cardinality metadata.
- Destinations outside the allowlist remain high-cardinality metadata.
- Temporary queues or dynamic destinations do not create extra metric series.

Do not promote all destinations to low cardinality merely because the current queue count happens to be small. Review queue creation workflows, the likelihood of new names appearing, and operational value limits.

## Normalizing Information by Context Type

`ObservationRegistry` can receive Observations from HTTP servers, databases, messaging, and business code. Global filters should check the Context type before accessing data specific to one instrumentation.

Example with a custom Context:

~~~java
public final class PaymentObservationContext extends Observation.Context {
    private final String paymentMethod;
    private final String rawResult;

    public PaymentObservationContext(String paymentMethod, String rawResult) {
        this.paymentMethod = paymentMethod;
        this.rawResult = rawResult;
    }

    public String getPaymentMethod() {
        return paymentMethod;
    }

    public String getRawResult() {
        return rawResult;
    }
}
~~~

A filter normalizing metadata only for this Context type:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

public final class PaymentObservationFilter implements ObservationFilter {

    @Override
    public Observation.Context map(Observation.Context context) {
        if (context instanceof PaymentObservationContext payment) {
            context.addLowCardinalityKeyValue(
                    KeyValue.of("payment.method", normalizePaymentMethod(
                            payment.getPaymentMethod()))
            );

            String result = normalizeResult(payment.getRawResult());
            context.addLowCardinalityKeyValue(
                    KeyValue.of("payment.result", result)
            );
        }

        return context;
    }

    private String normalizeResult(String rawResult) {
        if ("APPROVED".equals(rawResult)) {
            return "approved";
        }
        if ("DECLINED".equals(rawResult) || "REJECTED".equals(rawResult)) {
            return "rejected";
        }
        if ("TIMEOUT".equals(rawResult)) {
            return "timeout";
        }
        return "other";
    }

    private String normalizePaymentMethod(String rawMethod) {
        if ("CARD".equals(rawMethod)) {
            return "card";
        }
        if ("BANK_TRANSFER".equals(rawMethod)) {
            return "bank_transfer";
        }
        if ("WALLET".equals(rawMethod)) {
            return "wallet";
        }
        return "other";
    }
}
~~~

The output values for `payment.result` form a fixed set (`approved`, `rejected`, `timeout`, and `other`), and `payment.method` is likewise constrained to `card`, `bank_transfer`, `wallet`, and `other`. Do not put arbitrary `rawResult` or `paymentMethod` values into metric tags because they may contain external error codes, messages, or uncontrolled data.

If a filter needs to modify fields of a custom Context, preserve and return the original Context instance itself. Do not replace it with a brand-new `Observation.Context`, as handlers may depend on instrumentation-specific Context types or fields.

## Distinguishing ObservationFilter from Other Extension Points

Observation components have distinct responsibilities:

| Component | Timing | Responsibility | Output |
|---|---|---|---|
| `ObservationConvention` | When creating Observation | Defines default name, contextual name, and key-values | Metadata convention |
| `ObservationPredicate` | When deciding to create Observation | Permits or rejects Observation creation | Real Observation or no-op |
| `ObservationHandler` | During lifecycle callbacks | Produces metrics, spans, logs, or custom behavior | Telemetry output |
| `ObservationFilter` | At stop, before `onStop` | Transforms Context at the end of the lifecycle | Post-processed Context |

Examples:

- To rename `http.server.requests` to a custom name: use a convention.
- To conditionally skip an endpoint's Observation: use a predicate.
- To produce a Timer or Span from lifecycle events: use a handler.
- To attach `deployment.region` to every Observation regardless of convention: use a filter.
- To drop a high-cardinality key before `onStop`: use a filter.

`ObservationFilter` does not replace conventions. Conventions remain responsible for defining standard metadata for instrumentation; filters apply shared post-processing rules after the Observation has executed.

`ObservationPredicate` is not a filter either. A predicate returns a boolean and can turn an Observation into a no-op. `ObservationFilter` always returns a transformed Context; it does not decide whether an Observation is created.

## Impact on Metrics and Tracing

`DefaultMeterObservationHandler` uses low-cardinality key-values as meter tags. High-cardinality key-values are excluded from meters by default to prevent cardinality explosion.

When a filter adds a low-cardinality key-value before `onStop`:

- The `Timer` created in `onStop` can receive the new key-value.
- Counters for previously recorded events are not updated retroactively.
- A `LongTaskTimer` created in `onStart` does not receive key-values added only at stop.

Tracing handlers have their own lifecycle handling. A handler may read metadata at `onStart`, on events, or at `onStop`. A filter guarantees only that the Context is transformed when the handler receives `onStop`; it cannot erase attributes a handler already recorded earlier.

This is why you should decide upfront which metadata must exist from the beginning, which is needed only in the final outcome, and which should never enter telemetry.

## Registering Multiple Filters and Concurrency Considerations

Multiple `ObservationFilter` instances can be registered:

~~~java
registry.observationConfig()
        .observationFilter(new DeploymentObservationFilter("ap-southeast-1"))
        .observationFilter(new RequestMetadataFilter())
        .observationFilter(new MessagingDestinationFilter());
~~~

Each filter should have a clear single responsibility. If a later filter depends on the output of an earlier filter, test the application order on your exact Micrometer version. For complex transformations, a single coordinating filter can be easier to reason about than multiple filters mutating the same key.

`ObservationRegistry` is typically shared across multiple threads. Filters must be safe for concurrent invocation:

- Prefer `final` fields and immutable configuration.
- Never store the current Context in a shared field.
- Never retain data from one request for use in a subsequent Observation.
- Avoid network calls or blocking operations inside `map()`.
- Do not mutate registry configuration once the application starts handling load without a clear reason.

`map()` executes on the Observation completion path. Slow logic here increases latency on the request- or task-completion path.

## Testing ObservationFilter

Two behaviors should be tested: that the Context is transformed before `onStop`, and that low-cardinality metadata is used when creating the Timer.

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.DefaultMeterObservationHandler;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;

class ObservationFilterTest {

    @Test
    void enrichesTimerAndRemovesHighCardinalityValueBeforeOnStop() {
        SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
        ObservationRegistry observationRegistry = ObservationRegistry.create();
        AtomicReference<KeyValue> valueAtStart = new AtomicReference<>();
        AtomicReference<Observation.Context> contextAtStop = new AtomicReference<>();

        ObservationFilter filter = context -> {
            context.addLowCardinalityKeyValue(
                    KeyValue.of("deployment.region", "ap-southeast-1"));
            context.removeHighCardinalityKeyValue("request.id");
            return context;
        };

        ObservationHandler<Observation.Context> captureHandler =
                new ObservationHandler<>() {
                    @Override
                    public void onStart(Observation.Context context) {
                        valueAtStart.set(
                                context.getHighCardinalityKeyValue("request.id"));
                    }

                    @Override
                    public void onError(Observation.Context context) {
                    }

                    @Override
                    public void onEvent(
                            Observation.Event event,
                            Observation.Context context) {
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        contextAtStop.set(context);
                    }

                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }
                };

        observationRegistry.observationConfig()
                .observationFilter(filter)
                .observationHandler(
                        DefaultMeterObservationHandler.builder(meterRegistry).build())
                .observationHandler(captureHandler);

        try {
            Observation.createNotStarted("payment.authorize", observationRegistry)
                    .lowCardinalityKeyValue("payment.method", "card")
                    .highCardinalityKeyValue("request.id", "req-123")
                    .observe(() -> {
                    });

            Timer timer = meterRegistry.get("payment.authorize")
                    .tag("payment.method", "card")
                    .tag("deployment.region", "ap-southeast-1")
                    .timer();

            assertThat(timer.count()).isEqualTo(1);
            assertThat(valueAtStart.get()).isEqualTo(
                    KeyValue.of("request.id", "req-123"));
            assertThat(contextAtStop.get()).isNotNull();
            assertThat(contextAtStop.get()
                    .getHighCardinalityKeyValue("request.id")).isNull();
        } finally {
            meterRegistry.close();
        }
    }
}
~~~

This test proves:

1. The `onStart` handler already saw `request.id` before the filter ran.
2. The filter added `deployment.region` to low-cardinality metadata.
3. The filter removed `request.id` before `onStop`.
4. The Timer was created with `payment.method` and `deployment.region`.

This is also evidence that a filter is not a security control to scrub data from all handlers: `onStart` handlers can read values before the filter ever runs.

### Testing High-to-Low Promotion

For `MessagingDestinationFilter`, test at least two cases:

- A destination in the allowlist is moved to low cardinality and removed from high cardinality.
- A dynamic destination not in the allowlist remains in high cardinality.

Do not test only a single fixed queue and assume every destination in production has low cardinality.

## Common Mistakes

**Using `ObservationFilter` to set metadata needed by `onStart`.** Filters run only at stop. Use a convention or attach key-values before start.

**Using a filter to disable an Observation.** Filters do not return an allow/deny decision. Use `ObservationPredicate` if you want a no-op Observation.

**Confusing `context.put()` with metric tags.** `put()` stores internal state; use `addLowCardinalityKeyValue()` or `addHighCardinalityKeyValue()` for metadata.

**Putting unique IDs into low cardinality.** Request IDs, user IDs, and message IDs are not metric tags. Keep them in high cardinality for tracing if policy permits, or omit them from telemetry.

**Promoting every high-cardinality key to low cardinality.** Promote only with an explicit allowlist and clear value bounds.

**Assuming `remove` at `onStop` erases previously emitted data.** Handlers may already have read the Context during `onStart` or events. Strip sensitive data before adding it to the Observation.

**Replacing the Context with a new object.** Doing so can discard instrumentation-specific fields. Mutate and return the original Context.

**Calling external APIs inside `map()`.** Filters execute at stop time; blocking logic delays the Observation completion path.

**Storing shared mutable state in a filter.** Contexts from many Observations pass through the same filter concurrently. Never store request data in shared fields.

**Allowing multiple filters to overwrite the same key without conventions.** Establish clear ownership per key and test ordering when dependencies exist.

## Implementation Checklist

1. Identify the metadata to enrich or remove.
2. Determine whether metadata is needed at `onStart`, on events, or only at `onStop`.
3. Use `ObservationConvention` for default names and key-values.
4. Use `ObservationPredicate` to skip Observations.
5. Use `ObservationFilter` for Context post-processing before `onStop`.
6. Distinguish internal Context data from low/high-cardinality key-values.
7. Keep low-cardinality values within a bounded set.
8. Promote high cardinality to low cardinality only with an allowlist.
9. Do not rely on filters to scrub sensitive data already consumed by handlers.
10. Keep filters immutable, fast, and thread-safe.
11. Test `onStart`, `onStop`, Timer tags, and removed key-values.
12. Verify `LongTaskTimer` and event counters do not depend on metadata added only at stop.

## Conclusion

`ObservationFilter` is a post-processing step for `Observation.Context` when an Observation stops, right before handler `onStop` callbacks. It can add low/high-cardinality key-values, remove metadata, or normalize Contexts by instrumentation type. Use conventions to define default metadata, predicates to decide whether Observations are created, and handlers to emit telemetry; use filters for shared policies at the end of the lifecycle. Because filters run late, they cannot retroactively alter data already consumed at `onStart` or on events, nor do they replace removing sensitive data at the source.

## References

- [Micrometer - Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): Observation lifecycle, Context, Handler, Convention, Predicate, and Filter.
- [Micrometer - Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high-cardinality key-values and how Observations carry Context.
- [Spring Boot - Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): auto-registering `ObservationFilter` beans and `ObservationRegistryCustomizer`.
- [Micrometer - JMS Instrumentation](https://docs.micrometer.io/micrometer/reference/reference/jms.html): example of promoting destination names from high to low cardinality when destinations are bounded.
