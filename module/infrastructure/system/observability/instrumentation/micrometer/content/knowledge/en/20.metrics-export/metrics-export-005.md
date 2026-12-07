# Composite Registry for Exporting the Same Measurements to Multiple Destinations

Micrometer allows a single instrumentation to be sent to multiple monitoring systems using `CompositeMeterRegistry`. The application registers meters and records events once; the composite registry forwards those operations to the child registries attached to it. Each child registry is responsible for converting and exporting data for its own backend, such as Prometheus for scraping or OTLP for sending to a metrics collector.

A composite registry is useful when you need to maintain multiple observability destinations, migrate backends, or export metrics simultaneously to multiple systems. However, it does not merge historical data across backends, does not buffer all events before child registries exist, and does not make naming rules, units, or export schedules identical across backends.

## 1. What Is CompositeMeterRegistry?

`CompositeMeterRegistry` is a `MeterRegistry` implementation responsible for dispatching meters to one or more child registries. Child registries can be Prometheus, OTLP, Datadog, Graphite, or any other backend supported by Micrometer.

Data flow:

~~~text
                 Application Logic
                       |
             Counter / Timer / Gauge
                       |
                       v
              CompositeMeterRegistry
                 /      |       \
                /       |        \
               v        v         v
         Prometheus    OTLP     Registry C
          registry   registry   (backend)
             |          |          |
             v          v          v
          Scrape     Push/export  Export
             |          |          |
             v          v          v
         Prometheus  Collector   Backend C
~~~

The application only needs to know the registry it writes to. The composite registry manages fan-out to child registries. Each child registry still retains its own configuration for endpoints, export intervals, authentication, naming conventions, histograms, and data formats.

For example, an `orders.created` counter incremented once through the composite can be forwarded to both a Prometheus registry and an OTLP registry. Prometheus scrapes data from the application's endpoint, while the OTLP registry sends data to a collector according to its export configuration.

## 2. Registering Child Registries

Micrometer allows adding child registries with `add()` and removing them with `remove()`. The composite registry is typically created during application configuration.

~~~java
import io.micrometer.core.instrument.CompositeMeterRegistry;
import io.micrometer.core.instrument.MeterRegistry;

public class MetricsSetup {
    public CompositeMeterRegistry create(
            MeterRegistry prometheusRegistry,
            MeterRegistry otlpRegistry) {

        CompositeMeterRegistry composite =
            new CompositeMeterRegistry();

        composite.add(prometheusRegistry);
        composite.add(otlpRegistry);

        return composite;
    }
}
~~~

In the example, the two parameters are backend registries that have already been created and configured. The exact instantiation of Prometheus or OTLP depends on the dependencies and Micrometer version the application uses.

After creating the composite, meters registered on the composite are forwarded to the child registries:

~~~java
Counter created = Counter.builder("orders.created")
    .description("Total number of created orders")
    .tag("channel", "web")
    .register(compositeRegistry);

created.increment();
~~~

There is no need to register the same counter separately on each backend in business code. Registering through the composite keeps instrumentation centralized and prevents each service from needing to know about all monitoring systems.

### Adding a Registry After Meters Have Been Registered

A composite registry can accept a child registry after meters have already been registered. When a child registry is added, the composite links existing meters to the new registry so subsequent recordings are forwarded.

However, a composite is not a historical storage queue. `increment()`, `record()`, or gauge updates that occurred before any child registry was present are not retained as an event stream to be replayed later.

Example:

~~~java
CompositeMeterRegistry composite = new CompositeMeterRegistry();

Counter counter = composite.counter("jobs.completed");
counter.increment();
counter.increment();

// Registry is attached after the two increments.
composite.add(prometheusRegistry);

counter.increment();
~~~

The Prometheus registry does not receive the two increments that happened before it was attached. It receives subsequent updates after being added to the composite. Therefore, configure child registries before the application starts handling traffic if complete measurements from startup are needed.

One distinction to note: a function meter reads cumulative state from a source object when sampled. When a child registry is attached later, the next read may observe the current value of that source. This does not mean the composite replayed old events; the registry is simply reading the latest snapshot from the function.

## 3. One Meter, Multiple Backends

Each meter registered on the composite can have a corresponding meter in each child registry. Child registries receive the same measurements but convert them according to their backend conventions.

Example of a Timer:

~~~java
Timer paymentTimer = Timer.builder("payments.duration")
    .description("Payment processing duration")
    .publishPercentileHistogram()
    .register(compositeRegistry);

paymentTimer.record(() -> paymentService.charge(order));
~~~

If the composite has a Prometheus registry and an OTLP registry:

- The Prometheus registry exposes data for Prometheus to scrape.
- The OTLP registry converts the meter to OTLP and exports it according to its configuration.
- Each backend may represent names, units, histograms, and metadata according to its own conventions.
- Recording in the application happens only once.

Do not assume backends will display identical metric names. For instance, a Timer may be normalized to a metric with a `_seconds` suffix in Prometheus, whereas OTLP represents a duration metric with unit metadata. Inspect each registry's output before writing dashboards or alerts.

## 4. Pull Registries and Push Registries Can Coexist

A composite registry does not require every child registry to use the same export model.

| Registry type | How data is transferred | Example |
|---|---|---|
| Pull-based | Backend actively scrapes endpoint | Prometheus |
| Push-based | Application sends data periodically or in batches | OTLP, Datadog, StatsD depending on implementation |
| In-memory/test | Stores meters in-process for direct reading | SimpleMeterRegistry |

When combining Prometheus and OTLP:

- Prometheus scrapes the application's endpoint on the scrape interval configured on the server.
- The OTLP registry can export according to the step interval and collector endpoint configured in the application.
- The two backends have different observation timestamps and latencies.
- One backend may be receiving data while the other temporarily fails or is not scraping.

The composite registry only fans out meter operations. It does not synchronize the scrape interval with the push interval and does not guarantee both backends hold the exact same data state at all times.

## 5. Integrating with Spring Boot

Spring Boot Actuator and Micrometer support auto-configuration for multiple backend registries. When multiple registry implementations are on the classpath, Spring Boot can configure multiple registries and a composite so the application writes metrics to multiple destinations.

Dependency example:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
~~~

The Spring Boot version manages compatible Micrometer versions through dependency management. Artifacts and auto-configuration behavior can change across versions; use your project's BOM and verify the actual registry beans when the application starts.

Example configuration:

~~~properties
management.endpoints.web.exposure.include=health,info,prometheus
management.metrics.tags.application=orders-service
management.otlp.metrics.export.url=http://otel-collector:4318/v1/metrics
management.otlp.metrics.export.step=30s
~~~

Specific OTLP properties depend on the Spring Boot version and registry implementation. Check the property metadata for the version in use, especially HTTP/gRPC protocol, URL, headers, and authentication.

In services, inject `MeterRegistry` via constructor:

~~~java
@Component
public class OrderMetrics {
    private final Counter created;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
            .description("Total number of created orders")
            .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }
}
~~~

The application does not need to inject PrometheusMeterRegistry and OtlpMeterRegistry separately into each service. Let application configuration determine which registry or composite is provided to instrumentation.

### When Do You Need to Create CompositeMeterRegistry Manually?

If Spring Boot already auto-configures registries and a composite for the version in use, you usually do not need to create a manual composite. Create a separate composite when the application has explicit requirements around lifecycle, backend grouping, or dynamically attached registries.

Before creating one, inspect existing registry beans to avoid configuring the same backend twice. If a Prometheus registry is both managed by Spring Boot and added to another manual composite, it can create duplicate export paths or two unnecessary scrape endpoints.

## 6. Shared Configuration and Per-Registry Configuration

The composite registry dispatches meters, but does not erase differences between child registries.

Configurations commonly requiring attention:

- Common tags: application, environment, region.
- MeterFilter: limiting cardinality, renaming, or denying meters.
- Histograms and SLO boundaries.
- Step interval for push registries.
- Endpoints, headers, credentials, and timeouts.
- Naming and unit rules at the backend.

Configure common tags and filters before meters are registered. When multiple child registries exist, verify policies are applied uniformly to the necessary targets.

Some filters can be configured on the composite and forwarded according to registry mechanisms; some settings belong specifically to individual registries. Do not assume every MeterFilter or DistributionStatisticConfig will automatically take effect identically across all backends. Verify actual output for each registry.

Common tags example:

~~~java
compositeRegistry.config().commonTags(
    "application", "orders-service",
    "environment", "production"
);
~~~

If a backend requires additional specific tags, they can be configured on the corresponding child registry. However, avoid giving the same metric inconsistent tag schemas across backends if downstream dashboards or pipelines expect the same analytical dimensions.

## 7. Cardinality and Cost When Exporting to Multiple Destinations

A single meter identity can create series in every backend. When exporting to multiple systems, storage and ingest costs can multiply by the number of destinations.

For example, a histogram with:

- 20 buckets.
- 4 channel values.
- 3 outcome values.
- 2 backend registries.

The estimated number of bucket series across two backends is:

~~~text
20 × 4 × 3 × 2 = 480 series
~~~

The actual number also depends on how backends represent histograms, counts, sums, metadata, and instance counts. One backend may store native histograms, while another expands them into bucket series.

Control measures:

- Keep tag values within a bounded set.
- Do not put user IDs, request IDs, or full URLs into tags.
- Enable histograms only on meters that require distribution analysis.
- Choose targeted SLO boundaries.
- Check series counts in each backend.
- Avoid registering the same backend multiple times.
- Monitor ingest and storage costs after adding a new destination.

A composite registry does not multiply meters in business logic, but it can multiply exported outputs and backend costs. Calculate costs before adding a new registry to production.

## 8. Failures and Backend Independence

Child registries have independent lifecycles and export mechanisms. A push registry may experience network errors, timeouts, or collector unavailability. A pull registry may fail to be scraped or encounter endpoint errors.

A composite registry is not a distributed transaction system across backends. One meter update does not mean every backend saved it successfully at the same time.

For push registries, check:

- Export interval and batch size.
- Timeout and retry policy of the implementation.
- Behavior when the collector is unavailable.
- Shutdown hook and final flush duration.
- Internal logs or metrics reporting export errors.

For pull registries, check:

- Scrape endpoint availability and proper protection.
- Prometheus scrape interval and timeout.
- HTTP status and Content-Type.
- Target health and scrape errors.

Do not let a non-critical auxiliary backend disrupt business flows just because metrics export fails. Metrics are observability data; the recording path should have bounded cost and impact.

## 9. Managing the Add and Remove Lifecycle

Child registries must be attached and detached following a clear lifecycle.

~~~java
CompositeMeterRegistry composite = new CompositeMeterRegistry();

composite.add(prometheusRegistry);
composite.add(otlpRegistry);

// When stopping a backend:
composite.remove(otlpRegistry);
otlpRegistry.close();
~~~

Removing a registry from the composite prevents meters in the composite from continuing to be forwarded to that registry. Closing the registry releases backend-specific resources, such as schedulers or exporter threads if the implementation uses them.

The shutdown order should be:

1. Stop accepting new work if needed.
2. Remove the child registry from the composite.
3. Flush or shut down via the registry's API if needed.
4. Close the child registry.
5. Complete application shutdown.

With Spring, let the container manage bean lifecycles whenever possible. If you manually add a registry to a composite in a lifecycle callback, remove it in the corresponding callback when the context stops. Do not call add/remove on every request.

If the same registry is added multiple times or the same backend is managed in multiple places, it becomes hard to tell who is responsible for closing it. Maintain a single owning component for each registry instance.

## 10. Testing a Composite Registry

You can use two SimpleMeterRegistries to verify that a single recording is forwarded to both child registries:

~~~java
import io.micrometer.core.instrument.CompositeMeterRegistry;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CompositeRegistryTest {

    @Test
    void forwardsOneMeasurementToEveryChildRegistry() {
        try (CompositeMeterRegistry composite = new CompositeMeterRegistry()) {
            SimpleMeterRegistry first = new SimpleMeterRegistry();
            SimpleMeterRegistry second = new SimpleMeterRegistry();

            composite.add(first);
            composite.add(second);

            Counter counter = Counter.builder("orders.created")
                .tag("channel", "web")
                .register(composite);

            counter.increment(3);

            assertEquals(
                3.0,
                first.get("orders.created")
                    .tag("channel", "web")
                    .counter()
                    .count()
            );

            assertEquals(
                3.0,
                second.get("orders.created")
                    .tag("channel", "web")
                    .counter()
                    .count()
            );
        }
    }
}
~~~

Additional scenarios to test:

- Meters registered before adding a child registry receive subsequent updates.
- Updates prior to adding a child registry are not replayed as historical events.
- After removal, the detached registry no longer receives subsequent updates.
- Two child registries share the same metric identity but have separate backend configurations.
- A failing push registry does not break business logic.
- Shutdown closes exporters and releases threads/resources.

Unit tests with SimpleMeterRegistry verify in-process fan-out. Separate integration tests with Prometheus or OTLP registries are needed to check actual scraping/exporting, content types, endpoints, and authentication.

## 11. Common Pitfalls

- **Registering meters separately per backend in services:** couples business code to metrics topology and makes duplicate recording likely.
- **Assuming the composite buffers history:** updates before attaching a child registry are not replayed.
- **Creating a manual composite when Spring Boot already manages one:** can cause duplicate exports.
- **Adding the same registry multiple times:** makes lifecycle and export paths hard to control.
- **Assuming every backend uses the same names and units:** each registry may normalize differently.
- **Ignoring export intervals:** push registries have different latency than pull registries.
- **Assuming one increment means every backend persisted it:** a composite is not a distributed transaction.
- **Failing to detach registries on shutdown:** exporter threads or schedulers may stay active.
- **Ignoring multi-destination costs:** ingest, series, and storage grow with topology.
- **Assuming all filters apply identically:** inspect configuration and output of each registry.

## 12. Implementation Checklist

- [ ] Identify the backends that need to receive the same measurements.
- [ ] Choose child registries compatible with your Micrometer/Spring Boot version.
- [ ] Use a single composite registry as the common recording point.
- [ ] Attach child registries before complete data collection is needed.
- [ ] Do not expect the composite to replay events that occurred before attaching a backend.
- [ ] Distinguish pull scrape from push export.
- [ ] Configure endpoints, intervals, timeouts, and authentication separately for each backend.
- [ ] Standardize names, units, and tags according to the metrics contract.
- [ ] Control cardinality and histogram costs across all destinations.
- [ ] Avoid duplicating configuration with Spring Boot's auto-configured composite.
- [ ] Maintain a clear add/remove/close lifecycle.
- [ ] Unit test fan-out and integration test each backend.
- [ ] Monitor scrape/export errors and impact when a backend goes down.

CompositeMeterRegistry enables a single instrumentation to be exported to multiple systems without forcing business code to know each backend. Let the composite manage fan-out, keep configuration and lifecycles distinct for each child registry, and verify data at each destination. This organization allows adding or changing backends in a controlled manner without modifying every place recording metrics.
