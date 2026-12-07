# Incrementally Migrating Manual Measurements to Observation at Appropriate Boundaries

Micrometer Observation separates **the boundary of an operation** from how metrics or traces are recorded. Instead of manually creating a `Timer.Sample`, stopping the timer, and recording errors in every service, the application creates an `Observation` around the operation. Registered `ObservationHandler` instances decide whether to produce a `Timer`, a span, logs, or other behavior.

Migration should proceed boundary by boundary, comparing old and new metrics. Observation fits an operation with a clear start, end, and meaning—such as processing checkout, calling a payment service, or syncing a batch. `Gauge`, `DistributionSummary`, and standalone `Counter` meters can continue using the direct meter API.

## 1. What Does Observation Change?

With manual measurement, business code often knows metric names, tags, registries, and error-handling logic:

~~~java
Timer.Sample sample = Timer.start(meterRegistry);
String error = "none";

try {
    checkoutService.execute(command);
}
catch (RuntimeException exception) {
    error = exception.getClass().getSimpleName();
    throw exception;
}
finally {
    sample.stop(
        meterRegistry.timer(
            "checkout.processing.duration",
            "channel", command.channel(),
            "error", error
        )
    );
}
~~~

This approach works, but every call site must ensure the sample is always stopped, errors are captured properly, and tags stay consistent. If tracing is needed later, business code must also know how to create spans or propagate trace context.

With Observation, the code describes the operation and its metadata. Handlers take responsibility for translating the lifecycle into metrics or traces:

~~~java
Observation.createNotStarted(
        "checkout.processing.duration",
        observationRegistry
    )
    .lowCardinalityKeyValue("channel", command.channel())
    .observe(() -> checkoutService.execute(command));
~~~

`observe(...)` executes the lifecycle: start, open scope, run callback, record exception, close scope, and stop. With `DefaultMeterObservationHandler`, when the Observation stops, Micrometer creates a `Timer` named after the Observation and attaches the low-cardinality key-values plus an `error` tag. If the registry also has a tracing handler, the same Observation can create a span.

Observation does not automatically guarantee that every backend receives both metrics and traces. The outcome depends on which handlers and exporters are configured on the `ObservationRegistry`.

## 2. Choose the Right Boundaries Before Changing Code

An Observation should represent an operation meaningful to operators or the business. Boundaries that are too broad make issues hard to pinpoint; boundaries that are too narrow generate excessive spans and meters, increasing cost and noise.

Typically suitable boundaries:

- A business operation such as checkout, order creation, or refund.
- An outbound call to an external system such as a payment provider or inventory service.
- A background job or batch with a clear start and finish.
- A processing stage that can be analyzed independently when investigating latency.
- A library operation that needs to emit unified metrics and tracing for consuming applications.

Do not create an Observation for every getter, setter, small transformation, or line of code. Place it where it answers operational questions like "how long did checkout take?", "where did the payment provider call fail?", or "which batch is running too long?".

Before adding an Observation, check whether the framework or library already instruments that operation. Spring Boot and Spring Framework already provide observations for many HTTP, messaging, and data access boundaries. Re-instrumenting the same boundary can create redundant nested spans or record duration twice.

## 3. Inventory Existing Measurements

Before editing code, list existing meters and their meanings. Do not record only metric names; determine where they are updated, units, tags, frequencies, and consuming dashboards.

| Current measurement | Questions to clarify | Migration direction |
|---|---|---|
| Timer or Timer.Sample | Which operation is measured, where does it start/end, which tags are known only after processing? | Usually migrate to Observation |
| Counter for an event within an operation | Does the event occur inside an Observation lifecycle? | Can use `Observation.event()` |
| Standalone business Counter | Is the counter incremented without a suitable parent operation? | Keep Counter directly |
| LongTaskTimer | Need to track active in-flight work or only duration upon completion? | Can use active Observation LongTaskTimer or keep the meter |
| Gauge | Which current state is measured and who owns the source object? | Usually keep Gauge directly |
| DistributionSummary | Measuring size, bytes, item count, or non-time quantities? | Keep DistributionSummary or write a dedicated handler |
| Custom Meter | Custom aggregation or schema? | Keep the meter or build a custom ObservationHandler |

By default, Observation is not a drop-in replacement for every meter type. `DefaultMeterObservationHandler` creates a `Timer` when an Observation stops, a `Counter` when an event is emitted, and a `LongTaskTimer` if enabled. It does not replace `Gauge` or `DistributionSummary`.

## 4. Standardize the Metric Contract Before Migrating

The metric contract covers the metric name, tag key set, value meaning, unit, and interpretation. Dashboards, alerts, and backend queries depend on this contract.

With `DefaultMeterObservationHandler`, the `Timer` takes the Observation's name. The `Timer` receives:

- All low-cardinality key-values of the Observation.
- The `error` tag, containing the exception class information if an error occurred or `none` if no error occurred. Check the exact representation used by your Micrometer version before requiring exact parity with every tag value from the old metric.

This matters when the old `Timer` did not have an `error` tag. Keeping the same metric name while changing the tag key set can cause schema inconsistency in backends like Prometheus. Before migrating, pick one of these options:

1. Add the `error` tag to the old manual metric so both sides share the same schema.
2. Version the new metric name—for example, `checkout.processing.duration.v2`—and update dashboards and alerts.
3. Perform the migration in a controlled transition window, then remove the old metric.

Do not record both the old metric and the new Observation under the same meter ID for a single execution. If both record to the Timer, count and total time will be doubled.

## 5. Migrate a Manual Timer to Observation

Suppose a service currently measures checkout duration using `Timer.Sample`:

~~~java
public Receipt checkout(Command command) {
    Timer.Sample sample = Timer.start(meterRegistry);
    String error = "none";

    try {
        return checkoutService.execute(command);
    }
    catch (RuntimeException exception) {
        error = exception.getClass().getSimpleName();
        throw exception;
    }
    finally {
        sample.stop(
            meterRegistry.timer(
                "checkout.processing.duration",
                "channel", command.channel(),
                "error", error
            )
        );
    }
}
~~~

After migrating, inject `ObservationRegistry` and wrap the same operation with an Observation:

~~~java
public Receipt checkout(Command command) {
    return Observation.createNotStarted(
            "checkout.processing.duration",
            observationRegistry
        )
        .lowCardinalityKeyValue("channel", command.channel())
        .observe(() -> checkoutService.execute(command));
}
~~~

Both snippets must measure the exact same boundary. If the old Timer started before validation and stopped after saving the order, the new Observation must span that same interval. Changing the boundary at the same time makes before/after latency comparisons unreliable.

If you want a more readable span name that differs from the metric name, use `ObservationConvention` to define the technical name and contextual name. Do not stuff dynamic class or method names into the metric name.

## 6. Convert Counters to Observation Events When Semantically Appropriate

A Counter may represent an event occurring inside an operation—for example, checkout retrying or falling back to a secondary payment method.

~~~java
public Receipt checkout(Command command) {
    Observation observation = Observation.createNotStarted(
        "checkout.processing",
        observationRegistry
    );

    return observation.observe(() -> {
        PaymentResult result = paymentService.pay(command);

        if (result.retried()) {
            observation.event(Observation.Event.of("payment.retry"));
        }

        return orderService.complete(command, result);
    });
}
~~~

With `DefaultMeterObservationHandler`, an event produces a Counter named `<observation-name>.<event-name>`, tagged with the low-cardinality key-values present at the moment the event occurs. The example above creates the corresponding counter `checkout.processing.payment.retry`.

Not every Counter should become an event. If a Counter counts orders created independently of an observed operation, or if the existing metric name is an important contract, keep the Counter directly. An event should describe a milestone within an Observation's lifecycle, not serve as an arbitrary way to rename every Counter.

An Observation `Timer` already has a `count`, so do not create an extra Counter solely to count completions if the Timer count already answers the question. However, a dedicated Counter remains useful when it represents a business event distinct from Observation completions.

## 7. Keep Gauge and DistributionSummary When Measuring Other Quantities

A `Gauge` measures current state, such as active requests, queue size, or connections in use. An `Observation` measures the lifecycle of an operation. These two concepts do not replace each other.

A `DistributionSummary` measures the distribution of a non-time numeric quantity, such as payload size or batch item count. `DefaultMeterObservationHandler` does not automatically create a `DistributionSummary` from an Observation.

You can keep direct meters alongside an Observation:

~~~java
public BatchResult process(Batch batch) {
    Observation observation = Observation.createNotStarted(
        "batch.processing",
        observationRegistry
    );

    return observation.observe(() -> {
        BatchResult result = batchProcessor.process(batch);

        processedItems.record(result.itemCount());
        payloadBytes.record(batch.payloadSize());

        return result;
    });
}
~~~

The Observation provides duration, error, and tracing for the batch operation. `DistributionSummary` continues recording item counts and bytes. Keep both meters with clear names and units, and avoid writing custom handlers solely to replace a simple meter API unless a shared lifecycle is genuinely needed.

## 8. Use ObservationConvention to Centralize Names and Tags

When multiple places create the same type of Observation, avoid repeating names and tag keys in every method. `ObservationConvention` centralizes naming rules and key-value classification.

Example context for the checkout operation:

~~~java
public final class CheckoutContext extends Observation.Context {

    private final String channel;
    private final String paymentMethod;

    public CheckoutContext(String channel, String paymentMethod) {
        this.channel = channel;
        this.paymentMethod = paymentMethod;
    }

    public String channel() {
        return channel;
    }

    public String paymentMethod() {
        return paymentMethod;
    }
}
~~~

Convention:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.GlobalObservationConvention;

public final class CheckoutObservationConvention
        implements GlobalObservationConvention<CheckoutContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof CheckoutContext;
    }

    @Override
    public String getName() {
        return "checkout.processing";
    }

    @Override
    public String getContextualName(CheckoutContext context) {
        return "checkout";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(CheckoutContext context) {
        return KeyValues.of(
            KeyValue.of("channel", context.channel()),
            KeyValue.of("payment.method", context.paymentMethod())
        );
    }
}
~~~

Create the Observation using the convention and a context supplier:

~~~java
Observation.createNotStarted(
        new CheckoutObservationConvention(),
        () -> new CheckoutContext(command.channel(), command.paymentMethod()),
        observationRegistry
    )
    .observe(() -> checkoutService.execute(command));
~~~

With Spring Boot, register this convention as a bean so the registry uses it as a global convention:

~~~java
@Bean
GlobalObservationConvention<CheckoutContext> checkoutObservationConvention() {
    return new CheckoutObservationConvention();
}
~~~

In real projects, reuse a single shared convention instance. When passing a custom convention directly, the caller is responsible for choosing the right convention for the context. A context supplier defers context allocation if the Observation is disabled or the registry is no-op. A typed context also lets the convention access fields cleanly instead of looking up string keys.

Low-cardinality tags must have a finite set of values, such as channel or payment method. Do not put order IDs, user IDs, request IDs, or URLs containing identifiers into metric tags. If an identifier is needed to locate a trace, consider a high-cardinality attribute only when data policy allows it.

## 9. Migrate Exception and Outcome Handling

With manual Timers, code often selects `error`, `status`, or `outcome` tags manually. Observation can capture exceptions via `observe(...)` and forward them to handlers.

~~~java
Observation.createNotStarted("inventory.reserve", observationRegistry)
    .lowCardinalityKeyValue("warehouse", warehouse)
    .observe(() -> inventoryService.reserve(items));
~~~

If `reserve` throws an exception, `observe` records the error and still stops the Observation. `DefaultMeterObservationHandler` adds the `error` tag to the Timer. You do not need a separate error Counter duplicating the Timer if the Timer already provides counts by `error` tag for dashboards.

If business logic requires an explicit outcome such as `accepted`, `rejected`, or `partial`, add a low-cardinality key-value to the context before the Observation stops. When managing the lifecycle manually, set the outcome before `stop()`:

~~~java
Observation observation = Observation.createNotStarted(
    "payment.authorize",
    observationRegistry
).lowCardinalityKeyValue("channel", channel);

observation.start();

try (Observation.Scope scope = observation.openScope()) {
    Authorization result = paymentService.authorize(command);
    observation.lowCardinalityKeyValue(
        "outcome",
        result.accepted() ? "accepted" : "rejected"
    );
    return result;
}
catch (RuntimeException exception) {
    observation.error(exception);
    throw exception;
}
finally {
    observation.stop();
}
~~~

If active Observation `LongTaskTimer` is enabled, any low-cardinality key-values used as tags on the active meter must be present before `start()`. Keys added after `start` may appear on the Timer at `stop`, but are not retroactively applied to the already-created `LongTaskTimer`.

Do not use exception messages or free-form data as outcome tags. Keep the set of values small and stable.

## 10. Tracking In-Flight Operations

By default, `DefaultMeterObservationHandler` creates a Timer when the Observation stops. If you need visibility into tasks currently in flight, enable `LongTaskTimer` for active observations:

~~~java
observationRegistry.observationConfig()
    .observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry)
            .includeActiveObservationLongTaskTimer(true)
            .build()
    );
~~~

When enabled, the Observation starts an active meter named `<observation-name>.active` on `start` and stops it when the Observation stops. This meter tracks the number of active tasks, total active duration, and the longest active task.

Do not enable active `LongTaskTimer` for every Observation unnecessarily. Each Observation type can generate additional meters and tag combinations. Enable it only for boundaries that are long-running or where detecting stuck work is required.

## 11. Spring Boot Integration

In a Spring Boot application, inject the Boot-managed `ObservationRegistry`. Handlers and conventions are configured according to the application's dependencies and auto-configuration.

~~~java
@Service
public class CheckoutService {

    private final ObservationRegistry observationRegistry;

    public CheckoutService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public Receipt checkout(Command command) {
        return Observation.createNotStarted(
                "checkout.processing",
                observationRegistry
            )
            .lowCardinalityKeyValue("channel", command.channel())
            .observe(() -> performCheckout(command));
    }

    private Receipt performCheckout(Command command) {
        // Validate, process payment, and complete the order.
        return new Receipt();
    }
}
~~~

Spring Boot automatically registers beans such as `ObservationHandler`, `GlobalObservationConvention`, `ObservationPredicate`, and `ObservationFilter` with the managed registry. However, whether metrics or spans are emitted still depends on which registries, tracing bridges, and exporters are on the classpath and configured.

In a plain Micrometer application, create the registry manually and register the appropriate handler. For example, in tests using `DefaultMeterObservationHandler`:

~~~java
MeterRegistry meterRegistry = new SimpleMeterRegistry();
ObservationRegistry observationRegistry = ObservationRegistry.create();

observationRegistry.observationConfig()
    .observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry).build()
    );
~~~

Do not register an additional meter handler if the framework already configured an equivalent handler for the same registry; doing so can cause duplicate handling or unexpected metrics.

## 12. With Reactor, Measure the Subscription Lifecycle Rather Than Publisher Assembly

A method returning `Mono` or `Flux` usually only assembles a pipeline. Do not wrap the publisher-creating call in a synchronous `Observation.observe(...)`, because the Observation will stop as soon as the method returns the publisher, before any subscription executes.

With Reactor, use the integration in the `reactor-core-micrometer` module:

Add a dependency compatible with the Reactor and Micrometer versions your project uses; when managed by a BOM, let the BOM choose the version instead of pinning one separately:

~~~gradle
implementation("io.projectreactor:reactor-core-micrometer")
~~~

~~~java
import reactor.core.observability.micrometer.Micrometer;

public Mono<Receipt> checkoutReactive(Command command) {
    return checkoutService.checkout(command)
        .name("checkout.processing")
        .tap(Micrometer.observation(observationRegistry));
}
~~~

`tap(Micrometer.observation(...))` observes the lifecycle of the reactive sequence through subscription and terminal signals. You can pass a custom Observation supplier to apply a dedicated convention and context:

~~~java
return checkoutService.checkout(command)
    .name("checkout.processing")
    .tap(Micrometer.observation(
        observationRegistry,
        registry -> Observation.createNotStarted(
            checkoutConvention,
            checkoutContextSupplier,
            registry
        )
    ));
~~~

Place the operator at the right point in the pipeline so the Observation covers the intended work. Its position relative to `retry()` determines the boundary:

~~~java
// One Observation for the entire operation, including retries.
source.retry(2)
    .tap(Micrometer.observation(observationRegistry));

// One Observation per retried attempt.
source.tap(Micrometer.observation(observationRegistry))
    .retry(2);
~~~

`share` and `cache` can also alter subscription counts or how upstream work executes; decide explicitly whether to measure each attempt, the whole operation, or each subscriber. Verify compatible Reactor and `reactor-core-micrometer` versions through your project's BOM.

## 13. Migrate Without Creating Duplicate Instrumentation

A single boundary should not have both a manual `Timer` and an `Observation` emitting a `Timer` for the same execution. This can happen when:

- A service method is wrapped by an Observation while its caller still records the old Timer.
- Spring Boot already instruments HTTP or database calls, while application code adds an Observation for the same technical operation.
- An aspect and manual code both measure the same method.
- Retries cause one layer to measure each attempt while another measures the whole operation, yet both metrics share the same name.

Before implementing, map out boundaries and assign each meter a single instrumentation owner. If both the overall operation and individual attempts must be measured, use two distinct names and document their semantics clearly.

Do not create a child Observation for every invoked method. Create a child observation only when it represents a step with distinct diagnostic value; ensure the parent's scope is open when creating the child so tracing preserves the parent-child relationship.

## 14. Step-by-Step Migration Process

You can roll out changes service group by service group:

1. **Inventory**: list existing Timers, Counters, LongTaskTimers, Gauges, DistributionSummaries, tags, and dependent dashboards.
2. **Choose boundaries**: identify operations with clear lifecycles that are not already instrumented by the framework.
3. **Define contracts**: agree on Observation names, contextual names, low/high-cardinality keys, and error/outcome semantics.
4. **Configure handlers**: confirm the registry has a meter handler; add a tracing handler only if the application requires tracing.
5. **Migrate one operation**: replace one `Timer.Sample` with an Observation, preserving start/stop boundaries and error handling.
6. **Test**: verify counts, durations, tags, events, and exception behavior; compare against old metrics.
7. **Canary**: deploy to one instance or a small traffic slice, monitoring scrapes, series counts, and dashboards.
8. **Expand**: migrate similar boundaries once numbers stabilize.
9. **Clean up**: delete old Timers or Counters only after dashboards, alerts, and queries have migrated.
10. **Document**: record Observation names, conventions, and tag meanings so other teams stay consistent.

If a dual-run is needed for comparison, emit the new metric under a temporary separate name or namespace. Never let two instrumentation paths write to the same meter ID. Set an end date for the dual-run to avoid maintaining two schemas long term.

## 15. Testing Observation in Place of a Manual Timer

A unit test using `SimpleMeterRegistry` can confirm that Observation creates a Timer with the expected name and tags:

~~~java
@Test
void observationRecordsTimerWithLowCardinalityTags() {
    SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
    ObservationRegistry observationRegistry = ObservationRegistry.create();

    observationRegistry.observationConfig()
        .observationHandler(
            DefaultMeterObservationHandler.builder(meterRegistry).build()
        );

    Observation.createNotStarted("checkout.processing", observationRegistry)
        .lowCardinalityKeyValue("channel", "web")
        .observe(() -> { });

    assertEquals(
        1,
        meterRegistry.get("checkout.processing")
            .tag("channel", "web")
            .tag("error", "none")
            .timer()
            .count()
    );
}
~~~

Testing errors:

~~~java
@Test
void observationRecordsErrorAndStillStopsTimer() {
    SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
    ObservationRegistry observationRegistry = ObservationRegistry.create();

    observationRegistry.observationConfig()
        .observationHandler(
            DefaultMeterObservationHandler.builder(meterRegistry).build()
        );

    assertThrows(
        IllegalStateException.class,
        () -> Observation.createNotStarted(
                "checkout.processing",
                observationRegistry
            )
            .observe(() -> {
                throw new IllegalStateException("payment failed");
            })
    );

    Timer timer = meterRegistry.getMeters().stream()
        .filter(meter -> meter.getId().getName().equals("checkout.processing"))
        .map(Timer.class::cast)
        .findFirst()
        .orElseThrow();

    assertEquals(1, timer.count());
    assertNotNull(timer.getId().getTag("error"));
}
~~~

Add tests covering these points:

- Events create Counters with the expected names and low-cardinality tags.
- High-cardinality key-values do not become meter tags.
- Active `LongTaskTimer` appears only when enabled.
- Active meters receive all required tags at start time.
- The Observation stops whether the callback succeeds or throws an exception.
- Context and convention are selected correctly.
- No two instrumentations record the same operation twice.
- Reactive observations terminate on sequence complete, error, or cancel.

When comparing against the old Timer, use the same inputs and the same boundary. Do not compare a Timer covering the entire request against an Observation covering only the repository call.

## 16. Signals to Monitor During Transition

During canary, inspect more than latency alone. Track the completeness of the metric contract:

| Signal checked | Warning sign |
|---|---|
| Timer count | Doubles or drops sharply relative to traffic |
| Timer total time / latency | Old and new measurement boundaries differ |
| Error tag | Exceptions are not captured or tag values change |
| Low-cardinality tags | Missing keys, unexpected keys, or unnormalized values |
| Active observation | Tasks fail to stop or tags are incomplete |
| Event counters | Events emitted multiple times due to retries or missing |
| Series count | Unexpected cardinality growth |
| Trace count and parent-child | Duplicate spans or broken parent-child relationships |
| Scrape/export errors | Registry or exporter fails to handle the new schema |

When metric counts change, cross-check against request counts or an independent domain event source to determine whether traffic shifted or instrumentation changed. Do not declare migration successful simply because the new metric appears.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Turning every Counter into an Observation event | Generates unnecessary Observations | Use events only for milestones inside a lifecycle |
| Assuming Observation replaces Gauge or Summary | Loses state metrics or quantity distributions | Keep direct meters or write an explicit handler |
| Wrapping a Mono-returning method with synchronous observe | Observation stops before reactive work runs | Use Reactor `tap(Micrometer.observation(...))` |
| Keeping the old Timer alongside the new Observation | Count and total time double | Allow only one owner per meter ID |
| Overlooking the default `error` tag | Prometheus label schema may change | Align tag keys or version the metric name |
| Choosing a different boundary during migration | Skewed latency comparisons | Keep the exact same start and end points |
| Putting dynamic IDs into low-cardinality tags | High cardinality explosion | Move to high cardinality or drop from metrics |
| Re-instrumenting operations already supported by Spring | Duplicate or needlessly nested Timers/spans | Check built-in instrumentation first |
| Forgetting to register a handler | Observation fails to emit expected metrics/traces | Verify registry and handlers |
| Using Observation for every small method | Increases overhead and trace noise | Pick operationally meaningful boundaries |

## 18. Migration Completion Checklist

- [ ] Inventoried existing meters, tags, units, and dashboards.
- [ ] Identified which operations are already instrumented by the framework or libraries.
- [ ] Each Observation represents a meaningful boundary.
- [ ] Metric/span names and contextual names are agreed upon.
- [ ] Low-cardinality and high-cardinality keys are properly classified.
- [ ] Verified the `error` tag and backend schema.
- [ ] Old manual Timers no longer double-record alongside Observations.
- [ ] Counters converted to events only when aligned with the lifecycle.
- [ ] Gauges and DistributionSummaries continue to be recorded.
- [ ] Active LongTaskTimer enabled only for operations requiring in-flight tracking.
- [ ] Reactive pipelines instrumented along the subscription lifecycle.
- [ ] Unit tests confirm counts, tags, errors, events, and active state.
- [ ] Canary shows no abnormal series count growth or scrape errors.
- [ ] Dashboards and alerts migrated before removing old metrics.
- [ ] Convention and metric contract documentation updated.

Migrating to Observation changes how an operation is described and shares its lifecycle across metrics, tracing, or other handlers. Start with Timers measuring clear operations, preserve boundaries and metric contracts, and migrate group by group after testing. Standalone Counters, Gauges, and DistributionSummaries can continue using the direct meter API; the goal is to apply Observation where a shared lifecycle adds value, not to force every meter into a single abstraction.

## References

- [Micrometer Observation — Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer Observation — Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Reactor — Exposing metrics and observations](https://projectreactor.io/docs/core/release/reference/metrics.html)
