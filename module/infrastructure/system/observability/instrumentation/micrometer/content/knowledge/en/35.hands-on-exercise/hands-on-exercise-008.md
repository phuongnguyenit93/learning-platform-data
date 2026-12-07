# Create an Observation with Context, Convention, and Handler to Produce Metrics

This hands-on exercise builds an Observation for a quote calculation operation. The Observation has its own Context to hold data for a single execution, a Convention to standardize names and key-values, and a Handler that uses the lifecycle to record a Timer and Counter into the Micrometer registry.

Expected outcomes:

- Each quote calculation has an Observation with a stable name.
- The Context holds `channel`, `quote ID`, and `outcome` for that execution.
- The Convention puts `channel` into low-cardinality key-values and `quote ID` into high-cardinality key-values.
- The Handler starts timing in `onStart`, marks errors in `onError`, and records the Timer/Counter in `onStop`.
- Tests verify that success, decline, and exception are recorded accurately.
- Metric tags contain only bounded values; `quote ID` does not become a tag.

The exercise uses Java 17 and the Micrometer Observation API. It can run as a standalone Java example with `SimpleMeterRegistry`; afterward, the same design can be integrated into Spring Boot.

## 1. Identify the Operation to Observe

Suppose an e-commerce system has a quote calculation use case. Each execution receives:

- Quote ID.
- Sales channel: `web`, `mobile`, or `store`.
- Cart subtotal.

Outcomes can be:

- `approved`: valid quote.
- `declined`: business logic declines the quote.
- `error`: the operation throws an exception.

We want to answer these questions:

| Question | Measurement |
|---|---|
| How many quote calculations occurred by channel and outcome? | Counter |
| How long did quote calculations take by channel and outcome? | Timer |
| How was a specific quote processed? | Trace/logs using quote ID if permitted by data policy |

Counter and Timer are aggregated across many executions. Quote ID is only used to trace a single execution, not as a metric tag.

## 2. Design the Components

The exercise has four main components:

| Component | Responsibility |
|---|---|
| `QuoteObservationContext` | Holds data for a single quote calculation and `Timer.Sample` state |
| `QuoteObservationConvention` | Sets observation name, contextual name, and key-values |
| `QuoteMetricsHandler` | Creates `Timer.Sample` on start, records Timer/Counter on stop |
| `QuoteService` | Creates the Observation and executes the use case within that lifecycle |

Processing flow:

```mermaid
flowchart TD
    A["QuoteService.quote()"]
    B["Create QuoteObservationContext"]
    C["QuoteObservationConvention"]
    D["ObservationRegistry"]
    E["QuoteMetricsHandler.onStart"]
    F["QuoteEngine.calculate"]
    G["Context updates outcome"]
    H["QuoteMetricsHandler.onStop"]
    I["Timer + Counter in MeterRegistry"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
```

The Convention describes the operation; the Handler reacts to the lifecycle. Do not place business logic inside the Handler, and do not let `QuoteService` create a Timer itself if the Handler is already responsible for recording metrics.

## 3. Prepare Dependencies

If the project does not yet use Spring Boot dependency management, choose compatible Micrometer versions and manage them consistently. Example minimal dependencies for the standalone exercise:

```xml
<dependencies>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-observation</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.assertj</groupId>
        <artifactId>assertj-core</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

With Spring Boot 3, Actuator/Micrometer dependencies are usually managed via the BOM. Do not add individual versions for separate Micrometer modules if Spring Boot manages them.

## 4. Create a Dedicated Context for Quotes

The Context extends `Observation.Context`. It holds data for a single execution, not a singleton shared across all requests.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;

import java.util.Objects;

public final class QuoteObservationContext extends Observation.Context {

    private final String quoteId;
    private final String channel;

    private String outcome = "unknown";
    private Timer.Sample timerSample;

    public QuoteObservationContext(String quoteId, String channel) {
        this.quoteId = Objects.requireNonNull(quoteId);
        this.channel = Objects.requireNonNull(channel);
    }

    public String quoteId() {
        return quoteId;
    }

    public String channel() {
        return channel;
    }

    public String outcome() {
        return outcome;
    }

    public void outcome(String outcome) {
        this.outcome = Objects.requireNonNull(outcome);
    }

    public void startTimer(MeterRegistry registry) {
        this.timerSample = Timer.start(registry);
    }

    public Timer.Sample timerSample() {
        return timerSample;
    }
}
```

The Context holds two types of data:

- `quoteId` and `channel` are available when creating the Observation.
- `outcome` is only determined after the use case completes or throws an error.

`Timer.Sample` is stored in the Context so the Handler starts measuring in `onStart` and finishes in `onStop`. Each Observation has its own Context, so samples are never shared across requests.

## 5. Write ObservationConvention

The Convention defines naming and key-values for this Context type.

```java
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

public final class QuoteObservationConvention
        implements ObservationConvention<QuoteObservationContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof QuoteObservationContext;
    }

    @Override
    public String getName() {
        return "business.quote.calculate";
    }

    @Override
    public String getContextualName(QuoteObservationContext context) {
        return "calculate-quote";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            QuoteObservationContext context
    ) {
        return KeyValues.of("channel", context.channel());
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(
            QuoteObservationContext context
    ) {
        return KeyValues.of("quote.id", context.quoteId());
    }
}
```

The Convention produces two groups of attributes:

| Key-value | Type | Reason |
|---|---|---|
| `channel=web` | Low cardinality | Only a finite set of channels exists |
| `quote.id=Q-...` | High cardinality | Each quote can have a different ID |

Low-cardinality values can become metric dimensions. High-cardinality values are intended for tracing or signals capable of tracing individual executions. Do not put quote ID into Timer or Counter tags.

The name `business.quote.calculate` is stable and contains no ID. The contextual name `calculate-quote` is concise for display in tracing tools.

## 6. Write the Handler That Produces Metrics

The Handler turns the Observation lifecycle into metrics. We use:

- `onStart`: initializes `Timer.Sample`.
- `onError`: sets outcome to `error`.
- `onStop`: records duration and increments the execution Counter by channel/outcome.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class QuoteMetricsHandler
        implements ObservationHandler<QuoteObservationContext> {

    private final MeterRegistry meterRegistry;

    public QuoteMetricsHandler(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof QuoteObservationContext;
    }

    @Override
    public void onStart(QuoteObservationContext context) {
        context.startTimer(meterRegistry);
    }

    @Override
    public void onError(QuoteObservationContext context) {
        context.outcome("error");
    }

    @Override
    public void onStop(QuoteObservationContext context) {
        Timer timer = Timer.builder("business.quote.duration")
            .description("Time spent calculating a quote")
            .tag("channel", context.channel())
            .tag("outcome", context.outcome())
            .register(meterRegistry);

        context.timerSample().stop(timer);

        Counter.builder("business.quote.executions")
            .description("Number of quote calculation executions")
            .tag("channel", context.channel())
            .tag("outcome", context.outcome())
            .register(meterRegistry)
            .increment();
    }
}
```

The Handler only supports `QuoteObservationContext`, so it does not process every Observation in the application. This is how you scope a handler by Context type.

Both Timer and Counter use the same two bounded-cardinality tags: `channel` and `outcome`. The Handler does not pass `quote.id` to meters. High-cardinality key-values can still be used by tracing handlers according to your tracing stack configuration.

The Handler does not decide whether the business result succeeded or was declined. `QuoteService` updates outcome for business results; the Handler only converts technical exceptions into outcome `error` and records measurements when the Observation stops.

## 7. Register the Handler with ObservationRegistry

In the standalone exercise, create the registry explicitly:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;

SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
ObservationRegistry observationRegistry = ObservationRegistry.create();

observationRegistry.observationConfig()
    .observationHandler(new QuoteMetricsHandler(meterRegistry));
```

This registry has one custom handler recording Timer and Counter. Do not register another handler that also records the same two metric names/tag sets, otherwise each Observation could produce duplicate measurements.

In Spring Boot, you typically inject the framework-managed `ObservationRegistry` and register custom handlers into it using the customizer mechanism appropriate for your Spring Boot version. Inspect auto-configured handlers before adding new ones. If using `DefaultMeterObservationHandler` concurrently, ensure metric names created by the custom handler do not collide with meters already created by the default handler.

## 8. Create QuoteService Using Context and Convention

The service creates a Context per call, creates an Observation using the Convention, and executes the logic inside `observe(...)`.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;
import io.micrometer.observation.ObservationRegistry;

import java.math.BigDecimal;

public final class QuoteService {

    private final ObservationRegistry observationRegistry;
    private final ObservationConvention<QuoteObservationContext> convention;
    private final QuoteEngine quoteEngine;

    public QuoteService(
            ObservationRegistry observationRegistry,
            ObservationConvention<QuoteObservationContext> convention,
            QuoteEngine quoteEngine
    ) {
        this.observationRegistry = observationRegistry;
        this.convention = convention;
        this.quoteEngine = quoteEngine;
    }

    public QuoteResult quote(QuoteInput input) {
        QuoteObservationContext context = new QuoteObservationContext(
            input.quoteId(),
            input.channel().metricValue()
        );

        return Observation.createNotStarted(
                convention,
                () -> context,
                observationRegistry
            )
            .observe(() -> {
                QuoteResult result = quoteEngine.calculate(input);

                context.outcome(
                    result.approved() ? "approved" : "declined"
                );

                return result;
            });
    }
}

enum SalesChannel {
    WEB("web"),
    MOBILE("mobile"),
    STORE("store");

    private final String metricValue;

    SalesChannel(String metricValue) {
        this.metricValue = metricValue;
    }

    public String metricValue() {
        return metricValue;
    }
}

record QuoteInput(
    String quoteId,
    SalesChannel channel,
    BigDecimal subtotal
) {}

record QuoteResult(
    boolean approved,
    BigDecimal total
) {}

interface QuoteEngine {
    QuoteResult calculate(QuoteInput input);
}
```

Execution flow:

1. `QuoteService` creates a new Context with `quote ID` and `channel`.
2. The Convention supplies the name, contextual name, and key-values.
3. The Observation starts; the Handler creates `Timer.Sample`.
4. `QuoteEngine` calculates the quote.
5. The Service sets `outcome` to `approved` or `declined`.
6. The Observation stops; the Handler records Timer and Counter.
7. If `QuoteEngine` throws an exception, the Observation invokes `onError`; the Handler sets `outcome` to `error`, and then `onStop` still records the metrics.

Using an enum for `channel` keeps tag values within a bounded set. If receiving `channel` from a request, validate or normalize it before creating the Context; never pass arbitrary strings directly into metric tags.

## 9. Run a Demo with SimpleMeterRegistry

Create the registries and service in a small program:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;

import java.math.BigDecimal;

public class QuoteObservationDemo {

    public static void main(String[] args) {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();

        observations.observationConfig()
            .observationHandler(new QuoteMetricsHandler(meters));

        QuoteEngine engine = input -> new QuoteResult(
            true,
            input.subtotal().multiply(new BigDecimal("1.10"))
        );

        QuoteService service = new QuoteService(
            observations,
            new QuoteObservationConvention(),
            engine
        );

        service.quote(new QuoteInput(
            "Q-1001",
            SalesChannel.WEB,
            new BigDecimal("100.00")
        ));

        service.quote(new QuoteInput(
            "Q-1002",
            SalesChannel.MOBILE,
            new BigDecimal("250.00")
        ));

        meters.getMeters().forEach(meter ->
            System.out.println(
                meter.getId().getName() + " " + meter.getId().getTags()
            )
        );

        System.out.println(
            "web executions = " +
            meters.get("business.quote.executions")
                .tag("channel", "web")
                .tag("outcome", "approved")
                .counter()
                .count()
        );

        meters.close();
    }
}
```

After two calls, the registry holds meters for the respective channel/outcome combinations. The Timer count for each combination equals the number of Observations completed with that combination. The execution Counter also increments once per Observation.

`SimpleMeterRegistry` keeps data in memory for testing and demonstration. It does not export metrics to Prometheus. When integrating Prometheus, swap the concrete registry for the registry configured in your application while keeping the `MeterRegistry` API unchanged.

## 10. Inspect the Generated Data

After running the demo, verify:

| Meter | Tags | Expected result |
|---|---|---|
| `business.quote.executions` | `channel=web,outcome=approved` | Counter = 1 |
| `business.quote.executions` | `channel=mobile,outcome=approved` | Counter = 1 |
| `business.quote.duration` | `channel=web,outcome=approved` | Timer count = 1 |
| `business.quote.duration` | `channel=mobile,outcome=approved` | Timer count = 1 |

There is no `quote.id` tag. Each quote has a different ID without increasing the number of meter identities. Making `quote ID` a tag would cause time series to grow with the number of quotes.

You can check directly:

```java
double webCount = meters.get("business.quote.executions")
    .tag("channel", "web")
    .tag("outcome", "approved")
    .counter()
    .count();

long webTimerCount = meters.get("business.quote.duration")
    .tag("channel", "web")
    .tag("outcome", "approved")
    .timer()
    .count();
```

With one successful call through the `web` channel, both values equal 1. Timer count is the number of duration recordings, not the number of seconds.

## 11. Add Tests for Success, Decline, and Exception

Tests should create a fresh registry per case so meter state does not leak between tests.

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class QuoteObservationTest {

    private SimpleMeterRegistry meters;
    private QuoteService service;

    private void setUp(QuoteEngine engine) {
        meters = new SimpleMeterRegistry();

        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig()
            .observationHandler(new QuoteMetricsHandler(meters));

        service = new QuoteService(
            observations,
            new QuoteObservationConvention(),
            engine
        );
    }

    @Test
    void recordsApprovedQuote() {
        setUp(input -> new QuoteResult(true, input.subtotal()));

        service.quote(input("Q-1", SalesChannel.WEB));

        assertThat(executionCount("web", "approved")).isEqualTo(1.0);
        assertThat(timerCount("web", "approved")).isEqualTo(1L);

        meters.close();
    }

    @Test
    void recordsDeclinedQuote() {
        setUp(input -> new QuoteResult(false, BigDecimal.ZERO));

        service.quote(input("Q-2", SalesChannel.MOBILE));

        assertThat(executionCount("mobile", "declined")).isEqualTo(1.0);
        assertThat(timerCount("mobile", "declined")).isEqualTo(1L);

        meters.close();
    }

    @Test
    void recordsExceptionAsErrorAndRethrowsIt() {
        setUp(input -> {
            throw new IllegalStateException("pricing engine unavailable");
        });

        assertThatThrownBy(() ->
            service.quote(input("Q-3", SalesChannel.STORE))
        ).isInstanceOf(IllegalStateException.class);

        assertThat(executionCount("store", "error")).isEqualTo(1.0);
        assertThat(timerCount("store", "error")).isEqualTo(1L);

        meters.close();
    }

    private QuoteInput input(String id, SalesChannel channel) {
        return new QuoteInput(id, channel, new BigDecimal("100.00"));
    }

    private double executionCount(String channel, String outcome) {
        return meters.get("business.quote.executions")
            .tag("channel", channel)
            .tag("outcome", outcome)
            .counter()
            .count();
    }

    private long timerCount(String channel, String outcome) {
        return meters.get("business.quote.duration")
            .tag("channel", channel)
            .tag("outcome", outcome)
            .timer()
            .count();
    }
}
```

The exception test confirms two things: the error is rethrown to the caller and the Handler still records the execution with outcome `error`. Do not swallow exceptions just to record metrics; the Observation lifecycle is responsible for completing the measurement.

In a real test suite, use `@BeforeEach`/`@AfterEach` or an equivalent fixture so the registry is initialized and closed even when assertions fail.

## 12. Verify Convention and Cardinality

The Convention must produce stable names and classify key-values correctly:

- `getName()` always returns `business.quote.calculate`.
- `getContextualName()` always returns `calculate-quote`.
- Low-cardinality contains only normalized channel.
- High-cardinality contains quote ID if the tracing pipeline is configured to use it.
- The metrics handler uses only `channel` and `outcome`.

You can add an assertion for the meter's tags:

```java
assertThat(
    meters.get("business.quote.duration")
        .tag("channel", "web")
        .tag("outcome", "approved")
        .timer()
        .getId()
        .getTags()
)
    .extracting("key")
    .contains("channel", "outcome")
    .doesNotContain("quote.id");
```

If your AssertJ version or collection type does not support that extraction style, inspect the `Tag` list using streams and standard assertions. The goal is to confirm `quote.id` does not appear in metric tags.

Do not put raw customer IDs, emails, payment references, or payloads into high-cardinality tracing attributes if that data is not permitted for export. High cardinality does not mean publicly permissible data.

## 13. Integrate into Spring Boot

In Spring Boot, inject the framework-managed `ObservationRegistry`:

```java
@Service
class SpringQuoteService {

    private final ObservationRegistry observationRegistry;

    SpringQuoteService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    // Create Observation with custom Context and Convention as in the previous example.
}
```

Register the custom handler into the Spring Boot-managed registry using the customizer mechanism of the Spring Boot version in use. Do not create a separate `ObservationRegistry.create()` in each service, because framework auto-configured handlers will not receive Observations belonging to that standalone registry.

If Actuator and the Prometheus registry are present, the default metrics handler may create meters for the Observation. The custom Handler in this exercise creates two dedicated business metrics. Check meter names to avoid duplicating metrics from the default handler; if you want to use only the default handler, you can replace the custom handler with a convention and configure the meter handler as supported by the framework.

Tracing handlers can use high-cardinality key-values from the convention to attach attributes to spans. Metrics handlers should not turn those values into tags.

## 14. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Using a singleton Context for all calls | Data across requests gets overwritten and Timer.Sample is misused | Create a new Context for each Observation |
| Convention puts quote ID in low-cardinality | Metrics cardinality grows with quote count | Put ID in high-cardinality or controlled logs |
| Handler does not check Context type | Handler processes Observations not belonging to this use case | Implement `supportsContext()` accurately |
| Creating Observation without a handler | No custom metrics are recorded | Register Handler into the right ObservationRegistry |
| Handler records Timer in onStop and service also records | Duration/count doubles | Pick one place responsible for recording |
| Not setting outcome before stop | Meter gets `unknown` tag | Update Context before Observation finishes |
| Not handling onError | Exceptions may be recorded with default outcome | Set outcome `error` inside `onError` |
| Using a standalone registry in Spring Boot | Auto-configured handlers miss Observations | Inject the Boot-managed registry |
| Registering the same custom handler twice | Counter/Timer may record duplicates | Check registry and handler configuration |
| Assuming SimpleMeterRegistry exports Prometheus | Scrape endpoint does not appear | Use an appropriate Prometheus registry in deployment |

## 15. Extension Exercises

After completing the basic version, try these requirements:

1. Add a `currency` tag with a bounded set of values.
2. Add a `rejected` outcome specifically for business validation failures.
3. Separately measure calls to a pricing provider using a child Observation with a different name.
4. Add a handler that only logs lifecycle events to inspect the order of `onStart`, `onError`, and `onStop`.
5. Write a test verifying that two different quote IDs still use the same meter identity when `channel`/`outcome` are identical.
6. Integrate the Prometheus registry and inspect exposition output.
7. Integrate a tracing bridge and confirm `quote.id` appears on spans but not in metric labels.

For each extension, clearly write down the observability question to answer before adding a metric or tag. Do not add a dimension merely because the data happens to be available in the Context.

## 16. Completion Criteria

- [ ] A dedicated Context is created for each quote calculation.
- [ ] The Convention supports the right Context type.
- [ ] Observation name and contextual name are stable.
- [ ] `channel` is a low-cardinality key-value.
- [ ] `quote.id` is a high-cardinality key-value.
- [ ] The Handler creates `Timer.Sample` in `onStart`.
- [ ] The Handler changes outcome to `error` in `onError`.
- [ ] The Handler records Timer and Counter in `onStop`.
- [ ] Success, decline, and exception all have tests.
- [ ] Metric tags do not contain `quote.id`.
- [ ] No other handler or instrumentation records duplicate metrics.
- [ ] Spring Boot uses the framework-managed registry when integrated.
- [ ] Output verified on an actual registry/exporter.

The exercise is complete when one quote calculation creates exactly one Observation, the Context carries data for that execution, the Convention standardizes names and key-values, and the Handler records exactly one Timer sample and one execution count. Separating responsibilities this way makes instrumentation reusable, independently testable, and extensible to tracing without leaking backend details into business logic.

## References

- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — Context, Convention, Handler, and lifecycle.
- [Micrometer Observation Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html) — creating Observations and instrumenting operations.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — `Timer.Sample` and recording duration.
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — `ObservationRegistry`, metrics, and tracing in Spring Boot.
