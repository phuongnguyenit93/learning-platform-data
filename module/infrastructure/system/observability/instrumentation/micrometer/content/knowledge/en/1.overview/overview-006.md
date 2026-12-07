# Choosing Direct Measurement with Meters or Observing an Operation with Observation

Micrometer provides two common ways to bring operational visibility into an application: recording measurements directly with meters, or describing the lifecycle of an operation with Observation. Both approaches serve observability, but operate at different levels of abstraction.

A meter fits when the application already knows the exact quantity to measure, such as accepted orders, queue depth, or the duration of calling a function. Observation fits when you need to describe an operation with a start, end, errors, and context; registered handlers can turn that operation into metrics, traces, or other telemetry types.

The decision should be based on the operational question to answer and the scope of the operation being measured. There is no need to route every measurement through Observation, nor to manually create a Timer for an operation whose duration is already recorded by Observation.

## 1. Meters and Observation Operate at Different Levels

### Direct Measurement with Meters

A meter is a specific measurement instrument registered in `MeterRegistry`. Each meter has a name, tags, and corresponding configuration. The registry manages meters by that identity so the application can record measurements throughout its lifecycle.

Common meter types include:

| Meter | Quantity | Operational examples |
|---|---|---|
| `Counter` | Number of times an event occurs; monotonically increasing value | Accepted orders, failed processing attempts |
| `Gauge` | Current value at sampling time | Items in a queue, open connections |
| `Timer` | Operation duration and recording count | Query latency, payment gateway call duration |
| `DistributionSummary` | Distribution of a non-time quantity | Payload size, bytes processed per execution |

With this approach, application code actively chooses the meter, recording point, and tags to attach. This makes measurements straightforward, direct, and suitable for indicators with domain-specific semantics.

Key points to remember when choosing a meter:

- A `Timer` already tracks recording count (`count`) along with total duration. If the goal is merely to count how many times an operation executes and measure the duration of that same operation, you usually do not need a redundant `Counter`.
- A `Gauge` represents current state, not cumulative event counts. It is sampled when the registry collects metrics; do not use a gauge to count how many times an action occurred.
- Micrometer gauges hold a weak reference to the observed object. The application must retain a strong reference to that object for as long as measurement is needed; otherwise, the gauge may no longer have an object to read from.
- Each combination of meter name and tags creates a distinct time series. Tags with too many distinct values increase cardinality as well as storage and query costs.

### Observing Operations with Observation

Observation describes an operation with a lifecycle: starting, running within a context, finishing, or encountering an error. Applications create Observations through `ObservationRegistry`. Registered `ObservationHandler` instances receive those lifecycle events and convert them into appropriate data.

For example, the same Observation can be processed by:

- A metrics handler to produce duration measurements and low-cardinality tags.
- A tracing handler to create a span, representing the operation in a trace and linking it to its parent operation.
- Custom handlers to record information according to the system's own conventions.

An Observation does not automatically export metrics or traces simply because code created an Observation object. The outcome depends on the handlers configured in the registry. If only a metrics handler is present, the application gets metrics without necessarily getting traces; if no appropriate handler is configured, Observation still models the lifecycle in code without emitting data to a backend.

An Observation typically represents a meaningful unit of work, such as handling checkout, calling an external service, reading data, or processing a message. It has a stable name, context, key-values, and error status. An Observation can also open a scope so child operations perceive the current context and establish proper parent-child relationships.

Observation distinguishes two groups of key-values:

- **Low-cardinality key-values** have a finite, stable set of values, such as `channel=web`, `result=success`, or `payment.method=card`. This group is suitable for both metrics and tracing.
- **High-cardinality key-values** have many distinct values, such as request IDs or order IDs. Default tracing handlers can typically use this group for spans, whereas metrics handlers do not use them to create time series. Custom handlers may have their own rules, so data volume and sensitivity should still be considered before adding values.

Do not put emails, phone numbers, customer IDs, transaction IDs, request IDs, or full URLs into low-cardinality key-values. Such values can create millions of time series if converted into metric tags.

## 2. When Should Direct Meters Be Used?

Choose direct meters when the question to answer is about a specific quantity and there is no need to model the full lifecycle of an operation to connect metrics with tracing.

| Question to answer | Appropriate meter | Reason |
|---|---|---|
| How many orders are accepted? | `Counter` | It is a business event to count |
| How many jobs are currently waiting? | `Gauge` | It is state that changes over time |
| How long does calling the payment gateway take? | `Timer` | Needs duration and call count |
| How large is each payload? | `DistributionSummary` | Needs to observe the distribution of a numeric quantity |

For example, a metrics component can register meters once at initialization and reuse them across executions:

```java
@Component
final class PaymentMetrics {
    private final Counter acceptedPayments;
    private final Timer authorizationTimer;

    PaymentMetrics(MeterRegistry registry) {
        this.acceptedPayments = Counter.builder("payment.accepted")
                .description("Number of accepted payments")
                .register(registry);

        this.authorizationTimer = Timer.builder("payment.authorization")
                .description("Payment authorization duration")
                .register(registry);
    }

    PaymentResult authorize(PaymentCommand command, PaymentGateway gateway) {
        PaymentResult result = authorizationTimer.record(
                () -> gateway.authorize(command)
        );

        if (result.accepted()) {
            acceptedPayments.increment();
        }

        return result;
    }
}
```

In this example, the Timer measures duration and count of gateway calls. The Counter represents a different business event: an accepted payment outcome. The two meters do not count the same meaning.

A Gauge fits state that the application can read at collection time. The following example registers queue depth backed by an object stored in a field:

```java
final class QueueMetrics {
    private final AtomicInteger queueDepth;

    QueueMetrics(MeterRegistry registry, AtomicInteger queueDepth) {
        this.queueDepth = queueDepth;

        Gauge.builder("jobs.queue.depth", this.queueDepth, AtomicInteger::get)
                .description("Current number of queued jobs")
                .register(registry);
    }
}
```

The application updates `queueDepth` as the queue changes; the registry reads the current value upon collection. Do not call `increment()` on a gauge to represent events. If you need to count jobs enqueued, use a separate Counter.

Direct meters are usually the clear choice when:

1. The metric has a specific definition independent of a broader operation lifecycle.
2. You need precise control over meter type, name, tags, and distribution settings.
3. Only metrics are needed, or tracing adds no further necessary insight for that scenario.
4. Measuring long-lived state such as queue depth, active sessions, or buffer capacity.

## 3. When Should Observation Be Used?

Choose Observation when you want to mark the boundary of an operation and keep that operation's context throughout execution. This approach is especially useful when combining duration, outcome, errors, and traces within a single unit of work.

For example, a checkout operation may invoke multiple components: checking inventory, calculating fees, calling a payment gateway, and saving the order. An Observation at the checkout boundary helps track the entire operation; child components can create their own Observations so traces reveal where latency originates.

In Spring Boot with Micrometer Observation configured, you can inject `ObservationRegistry` and use `observe` to manage the lifecycle:

```java
@Service
final class CheckoutService {
    private final ObservationRegistry observationRegistry;

    CheckoutService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    Receipt checkout(CheckoutCommand command) {
        return Observation.createNotStarted("checkout.process", observationRegistry)
                .lowCardinalityKeyValue("channel", command.channel().name())
                .lowCardinalityKeyValue("payment.provider", command.provider().code())
                .observe(() -> doCheckout(command));
    }

    private Receipt doCheckout(CheckoutCommand command) {
        // Validate the order, reserve inventory, charge payment and persist it.
        return performCheckout(command);
    }
}
```

The Observation name `checkout.process` should stay stable across invocations. The values `channel` and `payment.provider` should only be used as low-cardinality key-values if their value sets are bounded, such as enums or a controlled provider catalog. `observe` wraps the operation, managing start and stop; when the operation throws an error, Observation records the error before stopping and then lets the error propagate outward.

When manual lifecycle control is needed, you can call `start()`, open a scope, and ensure `stop()` is always called:

```java
Observation observation = Observation.createNotStarted(
        "inventory.reserve", observationRegistry
).lowCardinalityKeyValue("warehouse", warehouseTier).start();

try (Observation.Scope scope = observation.openScope()) {
    return inventoryService.reserve(command);
} catch (RuntimeException error) {
    observation.error(error);
    throw error;
} finally {
    observation.stop();
}
```

The scope makes the current Observation available during synchronous execution so instrumentation in downstream call layers can reference the current context. When transferring work to another thread or across asynchronous boundaries, do not assume a thread-local scope propagates automatically; configure context propagation suited to how the application executes.

Observation is usually the right choice when:

1. You need to measure an operation from start to finish, including duration and errors.
2. You want the same instrumentation to produce metrics and traces through handlers.
3. You want nested operations to share contextual relationships for investigating a request or processing flow.
4. You want consistent naming and key-value conventions applied across multiple components.

## 4. Quick Decision Table

| Scenario | Start with | How to implement |
|---|---|---|
| Counting an independent business event | Meter | Register a Counter and increment when the event actually occurs |
| Reading current state of a resource | Meter | Register a Gauge on an object with a stable lifecycle |
| Measuring duration of a single function or call | Meter | Use a Timer around the measured code section |
| Tracking a business operation across multiple layers | Observation | Create an Observation at the operation boundary and open a scope when needed |
| Needing duration and trace for the same operation | Observation | Configure metrics and tracing handlers on ObservationRegistry |
| Needing both custom business metrics and operation tracing | Combined | Use Observation for the lifecycle; add separate meters for events or states with distinct meanings |

The selection flow can be visualized as follows:

```mermaid
flowchart TD
    A[Define the operational question to answer] --> B{Need to track an operation's lifecycle?}
    B -- No --> C{What quantity needs to be measured?}
    C -- Event --> D[Counter]
    C -- Current state --> E[Gauge]
    C -- Duration --> F[Timer]
    C -- Value distribution --> G[DistributionSummary]
    B -- Yes --> H{Need metrics and traces with shared context?}
    H -- Yes --> I[Observation with appropriate handlers]
    H -- Only lifecycle or metrics --> J[Observation with required handlers]
    I --> K[Add separate Meters if there are independent business indicators]
    J --> K
```

The diagram is only a starting point. An operation might need an Observation to track duration and errors, while also needing a Counter to count a specific business outcome. What matters is that each measurement has its own distinct meaning and does not duplicate the same quantity.

## 5. How Can Meters and Observation Be Combined?

The two APIs complement each other. A practical rule is to use Observation for operation boundaries, and use direct meters for measurements not fully represented by that lifecycle.

For example, in an order-processing workflow:

- Observation `order.process` records duration, errors, and context for the overall workflow.
- Counter `orders.accepted` counts orders that passed business validation and were accepted.
- Gauge `orders.queue.depth` reflects orders currently waiting to be processed at collection time.
- DistributionSummary `orders.payload.size` records the distribution of input data sizes.

These measurements answer different questions. If the metrics handler already creates a Timer for `order.process`, do not create an additional manual Timer just to measure the same duration and call count again. Duplicate recording makes dashboards confusing and can lead operators to double-count figures.

Similarly, do not use an Observation for every tiny utility method. Pick boundaries meaningful to operators: requests, business operations, external dependency calls, or a unit of background processing. Too many nested Observations can clutter traces and increase data volume to process.

## 6. Controlling Cardinality and Measurement Names

Cardinality is a factor to evaluate as soon as you design a meter or Observation. A tag with an unbounded number of values can create a new time series for every value. This increases memory, storage capacity, query cost, and operational difficulty.

Examples of tags with typically controllable value sets:

- `method=GET|POST|PUT|DELETE`
- `outcome=success|failure`
- `payment.method=card|bank_transfer|wallet`
- `region=ap_southeast_1|ap_northeast_1`

Examples of values generally unsuitable as metric tags:

- `user.id` or `order.id`
- Email, phone number, or customer name
- Request ID, trace ID, or session ID
- Full URL with dynamic path or query string
- Error message, SQL query with interpolated parameters, or arbitrary input data

For direct meters, only register tags from a bounded value set. Avoid creating meters with arbitrary per-request tags. For Observation, put information with a finite value set into low-cardinality key-values; only put details needed for investigation into high-cardinality key-values when handlers and data policies allow.

Meter names and Observation names should also be stable, describe the quantity or operation, and follow the system's naming conventions. Do not concatenate user IDs, request IDs, or timestamps into the name. Classification details belong in tags with controlled cardinality.

## 7. Integrating with Spring Boot

In a Spring Boot application, Actuator and configured Micrometer registries provide beans for metrics. Spring Boot also integrates Observation so supported components can emit Observations following shared conventions. When the corresponding metrics and tracing backends are configured, appropriate handlers turn Observations into telemetry data.

When writing services:

- Inject `MeterRegistry` if the component needs to register Counter, Gauge, Timer, or DistributionSummary directly.
- Inject `ObservationRegistry` if the component needs to wrap an operation with Observation.
- Prefer reusing Spring-managed registry beans; avoid creating separate registries inside services because data may not reach the backend the application exports to.
- Check backend registry dependencies and configuration. Having Observation in code does not mean metrics or traces are exported successfully.

If creating an ObservationRegistry manually outside Spring Boot's auto-configuration, register the necessary handlers. For example, in a test or standalone Micrometer application, you can wire the metrics handler with `SimpleMeterRegistry`:

```java
SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
ObservationRegistry observationRegistry = ObservationRegistry.create();

observationRegistry.observationConfig().observationHandler(
        new DefaultMeterObservationHandler(meterRegistry)
);

Observation.createNotStarted("checkout.process", observationRegistry)
        .lowCardinalityKeyValue("channel", "web")
        .observe(() -> checkout());
```

This snippet illustrates the connection between Observation and metrics. In a Spring Boot application that already auto-configures handlers, do not register another identical handler unintentionally, as duplicate configuration can make recording behavior hard to control.

## 8. Testing Instrumentation

Tests should verify the semantics of measurements, not merely that the code compiles and calls the Micrometer API.

For direct meters, `SimpleMeterRegistry` allows verifying increment counts, recording counts, or recorded values without starting a metrics backend:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Counter counter = registry.counter("payment.accepted");
Timer timer = registry.timer("payment.authorization");

counter.increment();
timer.record(() -> authorizePayment());

assertThat(counter.count()).isEqualTo(1.0);
assertThat(timer.count()).isEqualTo(1L);
```

For Observation, you can use `TestObservationRegistry` from the `micrometer-observation-test` artifact or a test ObservationHandler to verify the name, low-cardinality key-values, error state, and Observation completion. If testing the conversion of Observations into metrics, pair ObservationRegistry with `SimpleMeterRegistry` and the metrics handler as in the previous example.

A useful test suite should cover the following scenarios:

1. Successful operations produce the right measurements and record expected outcomes.
2. Failed operations still finish the Observation and carry error information.
3. Emitted tags belong to the defined value set; no IDs or arbitrary input data leak into metrics.
4. Timers or Counters are not recorded twice for the same meaning.
5. Gauges read the current state of the exact object referenced by the application.

## 9. Common Design Mistakes

**Using a Counter instead of a Timer when duration is needed.** A Counter only tells how many times an event occurred. A Timer records both duration and recording count, making it more suitable when the question involves latency.

**Using a Gauge to count events.** A Gauge reflects a sampled current value. Use a Counter for cumulative event counts and a Gauge for state.

**Measuring the same duration with both Observation and a manual Timer.** If an Observation handler already creates a Timer for the operation, the second meter can duplicate recordings. Only add a separate Timer when it measures a different piece of work with an independent meaning.

**Putting dynamic IDs into metric tags.** This creates high cardinality and increases operational cost. Use finite value groups for metrics; consider high-cardinality key-values for tracing when genuinely needed.

**Assuming Observation exports telemetry automatically.** Observation requires appropriate handlers and configured registries/backends. Verify the path from ObservationRegistry to the metrics or trace destination.

**Creating Observations on every small method.** Only place boundaries on meaningful operations so operators can understand traces and metrics.

## 10. Design Choice Conclusion

Start from the question that dashboards, alerts, or incident responders need to answer. If the question is about a specific event, state, or quantity, choose the corresponding meter. If the question is about the entire lifecycle of an operation and needs context connecting duration and errors with traces, choose Observation.

When both needs coexist, use Observation for the operation lifecycle and direct meters for independent business indicators or state. Choose stable names, keep tag cardinality controllable, test both success and failure cases, and verify that handlers actually deliver data to the intended backend.
