# DefaultMeterObservationHandler to Generate Measurements from Observation

`DefaultMeterObservationHandler` is Micrometer's handler that translates the `Observation` lifecycle into meters in a `MeterRegistry`. When registered with an `ObservationRegistry`, the handler turns an operation into lifecycle-based measurements: a Timer when the operation stops, a Counter when the operation emits an event, and a LongTaskTimer if tracking in-flight work is enabled.

The handler uses only low-cardinality key-values as meter tags. High-cardinality key-values do not become metric tags, helping prevent creating separate time series per request or transaction. This lesson focuses on the meters created, when they are created, how to register the handler, and how to verify the results.

## 1. Role in the Observation Architecture

`Observation` describes a single execution. `ObservationRegistry` orchestrates the lifecycle and handlers. `DefaultMeterObservationHandler` converts that lifecycle into meters inside `MeterRegistry`.

~~~text
Application code
      |
      v
Observation
      |
      | start / event / error / stop
      v
ObservationRegistry
      |
      v
DefaultMeterObservationHandler
      |
      v
MeterRegistry
      |
      +--> Timer
      +--> Counter for events
      +--> LongTaskTimer (if enabled)
      |
      v
Metrics backend
~~~

Business code only needs to create an Observation and mark the necessary attributes. The handler is responsible for recording duration, event counts, and active status. The backend registry decides how meters are stored and exported, such as Prometheus or OTLP.

## 2. Meters Created

| Meter | Name | Timing | Meaning |
|---|---|---|---|
| Timer | `<observation-name>` | When Observation stops | Completion count and processing duration |
| Counter | `<observation-name>.<event-name>` | When an Observation event is emitted | Counts how many times the event occurred |
| LongTaskTimer | `<observation-name>.active` | When started, if enabled | Tracks in-flight operations |

The Timer is the primary measurement for completed Observations. The Timer's count is how many times the operation finished. A Counter does not automatically increment once per Observation; it is created only when code emits an event. `LongTaskTimer` is optional and useful when observing unfinished tasks.

## 3. Registering the Handler in Standalone Micrometer

If creating `ObservationRegistry` manually, register the handler before creating Observations:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;

MeterRegistry meterRegistry = new SimpleMeterRegistry();
ObservationRegistry observationRegistry = ObservationRegistry.create();

observationRegistry.observationConfig()
    .observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry).build()
    );
~~~

`DefaultMeterObservationHandler.builder(meterRegistry).build()` creates a handler backed by the supplied `MeterRegistry`. Observations created with this `observationRegistry` are dispatched through the matching handler.

If using an older Micrometer version, constructor and builder APIs may differ. Check the API matching the version managed by your project's BOM; avoid mixing versions of `micrometer-core` and registry backends.

Do not create a new `ObservationRegistry` per request. The registry should have application-level lifecycle so Observations share handlers and configuration.
## 4. Spring Boot Typically Already Registers the Handler

When using Spring Boot Actuator with a `MeterRegistry`, Spring Boot auto-configures `ObservationRegistry` and `DefaultMeterObservationHandler` to generate metrics. Applications only need to inject `ObservationRegistry`:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ObservationRegistry observationRegistry;
    private final ProductRepository repository;

    public CatalogService(ObservationRegistry observationRegistry,
                          ProductRepository repository) {
        this.observationRegistry = observationRegistry;
        this.repository = repository;
    }

    public Product findProduct(String productId) {
        return Observation.createNotStarted(
                "catalog.product.lookup",
                observationRegistry
            )
            .lowCardinalityKeyValue("operation", "lookup")
            .observe(() -> repository.findById(productId)
                .orElseThrow(ProductNotFoundException::new));
    }
}
~~~

If Spring Boot already provides the handler, do not register an additional `DefaultMeterObservationHandler` on the same registry. Duplicate handlers can record the same lifecycle multiple times. For a custom `ObservationRegistry`, verify whether a handler is actually attached.

Typical dependencies:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Actuator and the backend registry provide the metrics infrastructure. `DefaultMeterObservationHandler` creates meters in the registry; it does not expose a scrape endpoint or configure a Prometheus server by itself.

## 5. Timer Is Recorded When Observation Stops

When an Observation stops, the handler creates or retrieves a Timer named after the Observation name, attaches low-cardinality values, and records the duration from start to stop.

~~~java
Observation observation = Observation.createNotStarted(
        "catalog.product.lookup",
        observationRegistry
    )
    .lowCardinalityKeyValue("region", "ap-southeast-1")
    .lowCardinalityKeyValue("result", "found");

observation.start();
repository.findById(productId);
observation.stop();
~~~

The Timer can be queried by name and tags:

~~~java
Timer timer = meterRegistry.get("catalog.product.lookup")
    .tag("region", "ap-southeast-1")
    .tag("result", "found")
    .tag("error", "none")
    .timer();
~~~

The Timer usually carries `error=none` when no error occurred. If the Observation was marked with an error, the `error` value is the class name of the recorded exception. Therefore, when querying meters, account for the `error` tag added by the handler.

The Timer has no recorded sample for an in-flight run until the Observation stops. To see active tasks, enable `LongTaskTimer`.

## 6. Events Create Counters

Code can emit events during an Observation's lifecycle:

~~~java
Observation observation = Observation.createNotStarted(
        "catalog.product.lookup",
        observationRegistry
    )
    .lowCardinalityKeyValue("region", "ap-southeast-1");

observation.start();
observation.event(Observation.Event.of("cache.miss"));
observation.event(Observation.Event.of("fallback.used"));
observation.stop();
~~~

The handler creates a Counter named by combining the Observation name and event name:

- `catalog.product.lookup.cache.miss`
- `catalog.product.lookup.fallback.used`

Each time the event is emitted, the corresponding Counter increments by one. Low-cardinality values present at the moment the event is emitted are used as tags.

Event names must be stable and low-cardinality. Do not concatenate request IDs, order IDs, or input data into event names. An event name that varies per request creates many unnecessary meters.
## 7. LongTaskTimer for In-Flight Operations

A regular Timer records duration only when the Observation stops. For operations taking several minutes, dashboards looking only at Timers will not show the current run until it finishes.

`LongTaskTimer` can be enabled in the builder:

~~~java
DefaultMeterObservationHandler handler =
    DefaultMeterObservationHandler.builder(meterRegistry)
        .includeActiveObservationLongTaskTimer(true)
        .build();

observationRegistry.observationConfig()
    .observationHandler(handler);
~~~

This registration snippet is for a standalone registry or configuration where the default handler is not yet attached. In Spring Boot, enable this option only when you are intentionally replacing or configuring the existing handler; do not add a second handler alongside the auto-configured `DefaultMeterObservationHandler`.

When the Observation starts, the handler creates a `LongTaskTimer` named `<observation-name>.active`. While the operation runs, this meter exposes the active task count and active duration; when the Observation stops, the corresponding sample ends.

~~~java
Observation observation = Observation.createNotStarted(
        "report.export",
        observationRegistry
    )
    .lowCardinalityKeyValue("format", "csv")
    .start();

// While the export runs, report.export.active tracks the active task.
reportExporter.export(report);
observation.stop();
~~~

`LongTaskTimer` receives only low-cardinality values present when the Observation starts. Tags added after start do not appear on the active timer. Add required tags before calling `start()`.

Enabling `LongTaskTimer` increases the meter count. Enable it only for long-running operations such as large exports, batch processing, or background tasks that need visibility while unfinished.

## 8. Low-Cardinality and High-Cardinality

`DefaultMeterObservationHandler` places only low-cardinality key-values into meter tags. High-cardinality key-values are excluded from metrics.

~~~java
Observation.createNotStarted("payment.authorize", observationRegistry)
    .lowCardinalityKeyValue("provider", "primary")
    .lowCardinalityKeyValue("outcome", "success")
    .highCardinalityKeyValue("payment.reference", paymentReference)
    .observe(() -> paymentGateway.authorize(payment));
~~~

The Timer can carry `provider` and `outcome` tags. `payment.reference` does not become a meter tag. Tracing handlers can still use this high-cardinality value on spans if telemetry policy allows.

Use enums, route templates, status groups, or allowlists for low-cardinality values. Do not put user IDs, order IDs, request IDs, or full URLs into this group. For active `LongTaskTimer`s, low-cardinality values must be present before `start()`.

## 9. Error Handling

When code calls `error(exception)`, the handler records the error in the Observation context. Upon stopping, the Timer will carry an `error` tag with the exception class name. If there is no error, the tag is `none`.

~~~java
Observation observation = Observation.start(
    "payment.authorize",
    observationRegistry
);

try (Observation.Scope scope = observation.openScope()) {
    paymentGateway.authorize(payment);
}
catch (RuntimeException error) {
    observation.error(error);
    throw error;
}
finally {
    observation.stop();
}
~~~

With `observe()`, the Observation API manages the lifecycle and marks the error when the callback throws an exception. When managing start/stop manually, call `error()` before `stop()`.

Do not use exception messages as tags because messages can include IDs, URLs, or input data. To categorize business errors, use a low-cardinality value like `outcome=timeout` or `outcome=rejected`.

## 10. Configuring Histograms for Timers

Timers created by `DefaultMeterObservationHandler` still live in `MeterRegistry`, so they receive the registry's distribution configuration. With Spring Boot, configure by Observation name:

~~~properties
management.metrics.distribution.percentiles-histogram.catalog.product.lookup=true
management.metrics.distribution.slo.catalog.product.lookup=100ms,300ms,1s
~~~

Property names and binding depend on the Boot version. The meter name in the registry is the Observation name; exported names at the backend may be normalized according to the naming convention.

Enable histograms only when distribution analysis is needed. Buckets multiply series counts by tag combinations and instance count. If an Observation has many tags or event names, estimate the cardinality budget before deploying.

## 11. Testing the Handler

Use `SimpleMeterRegistry` to test Timers and event Counters:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DefaultMeterObservationHandlerTest {

    @Test
    void createsTimerAndEventCounter() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();

        observations.observationConfig().observationHandler(
            DefaultMeterObservationHandler.builder(meters).build()
        );

        Observation observation = Observation.createNotStarted(
                "catalog.lookup",
                observations
            )
            .lowCardinalityKeyValue("region", "ap-southeast-1");

        observation.start();
        observation.event(Observation.Event.of("cache.miss"));
        observation.stop();

        Timer timer = meters.get("catalog.lookup")
            .tag("region", "ap-southeast-1")
            .tag("error", "none")
            .timer();

        Counter eventCounter = meters.get("catalog.lookup.cache.miss")
            .tag("region", "ap-southeast-1")
            .counter();

        assertEquals(1L, timer.count());
        assertEquals(1.0, eventCounter.count());
    }
}
~~~

Testing the `error` tag when the operation throws an exception:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

SimpleMeterRegistry meters = new SimpleMeterRegistry();
ObservationRegistry observations = ObservationRegistry.create();
observations.observationConfig().observationHandler(
    DefaultMeterObservationHandler.builder(meters).build()
);

assertThrows(IllegalStateException.class, () ->
    Observation.createNotStarted("payment.authorize", observations)
        .observe(() -> {
            throw new IllegalStateException("gateway unavailable");
        })
);

Timer timer = meters.get("payment.authorize")
    .tag("error", "IllegalStateException")
    .timer();
assertEquals(1L, timer.count());
~~~

Testing `LongTaskTimer` separately:

~~~java
SimpleMeterRegistry meters = new SimpleMeterRegistry();
ObservationRegistry observations = ObservationRegistry.create();

DefaultMeterObservationHandler handler =
    DefaultMeterObservationHandler.builder(meters)
        .includeActiveObservationLongTaskTimer(true)
        .build();

observations.observationConfig().observationHandler(handler);

Observation observation = Observation.createNotStarted(
        "report.export",
        observations
    )
    .lowCardinalityKeyValue("format", "csv")
    .start();

assertEquals(
    1,
    meters.get("report.export.active")
        .tag("format", "csv")
        .longTaskTimer()
        .activeTasks()
);

observation.stop();

assertEquals(
    0,
    meters.get("report.export.active")
        .tag("format", "csv")
        .longTaskTimer()
        .activeTasks()
);
~~~

Each test should create its own registry and register a single handler for testing purposes. If running inside a Spring Boot context that already has a default handler, do not add a second handler to the same registry.

## 12. Diagnosing Missing Meters

If an Observation runs but no Timer or Counter appears, check:

1. The Observation uses the exact `ObservationRegistry` where the handler is registered.
2. `DefaultMeterObservationHandler` is actually present in the registry.
3. The Observation has both started and stopped; Timers only record on stop.
4. Events are emitted via `Observation.event()`; without events, no event Counters exist.
5. Meter names and low-cardinality tags match the query.
6. The Observation was not turned into a no-op by an `ObservationPredicate`.
7. No `MeterFilter` denied or renamed the meter.
8. The backend registry and export/scrape endpoint are working.

In Spring Boot, check auto-configuration before manually adding a handler. A manually created `ObservationRegistry` may lack the default registry's handlers.

If a meter appears in `/actuator/metrics` but not in Prometheus, inspect the exporter, scrape configuration, and naming convention rather than concluding the handler is not working.

## 13. Common Pitfalls

- **Handler not registered:** Observation lifecycle produces no meters.
- **Handler registered twice:** the same Observation may be recorded twice.
- **Expecting a Timer before stop:** completed Timers are recorded when the Observation stops.
- **Assuming every Observation auto-increments a Counter:** Counters are created only when events are emitted.
- **Enabling LongTaskTimer unnecessarily:** meter count and overhead increase.
- **Adding tags after start:** active timers do not receive those tags.
- **Passing high-cardinality values into a custom metrics handler:** time series can explode.
- **Omitting error() when managing lifecycle manually:** Timer may record `error=none`.
- **Using exception messages as tags:** cardinality increases and data may leak.
- **Enabling histograms too broadly:** buckets and series grow substantially.
- **Manually registering a handler in Spring Boot without checking:** may duplicate the auto-configured handler.

## 14. Implementation Checklist

- [ ] Use a single application-scoped `ObservationRegistry`.
- [ ] Verify `DefaultMeterObservationHandler` is registered.
- [ ] Do not add a duplicate handler alongside auto-configuration.
- [ ] Choose stable Observation names.
- [ ] Use only low-cardinality values as meter tags.
- [ ] Use stable, bounded event names.
- [ ] Understand that Timers record on stop and Counters increment when events are emitted.
- [ ] Enable `LongTaskTimer` only when visibility into in-flight operations is needed.
- [ ] Add required tags before `start()` when using `LongTaskTimer`.
- [ ] Call `error()` on failure when managing lifecycle manually.
- [ ] Configure histograms via `MeterRegistry` or Spring Boot when needed.
- [ ] Test Timers, event Counters, error tags, and active tasks.
- [ ] Check `MeterFilter`, endpoints, and backend when metrics are missing.

`DefaultMeterObservationHandler` converts Observations into lifecycle-based metrics: a Timer for completed operations, Counters for emitted events, and a `LongTaskTimer` for in-flight operations when enabled. The handler uses only low-cardinality values as meter tags. In Spring Boot, leverage the auto-configured handler; in standalone Micrometer applications, register the handler explicitly on `ObservationRegistry`.

## References

- [Micrometer Observation Components — DefaultMeterObservationHandler](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
