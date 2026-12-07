# Data Flow from Application Operations to Meters, Registries, and Receiving Systems

Micrometer creates a unified layer between application code and monitoring systems. When a business operation occurs, instrumentation code records the count, duration, or measured value into a meter. **MeterRegistry** manages those meters and then provides the data in the way supported by the corresponding registry: either allowing the backend to actively scrape it or pushing the data periodically. The backend receives the measurement samples and stores them as time series for querying, building dashboards, and setting up alerts.

The key point to understand is that the application typically only updates meters in memory. Each request does not need to open its own network connection to the monitoring system. Collecting, formatting, and transmitting the data are handled by the registry along with its export or scrape mechanism.

## 1. Architectural Overview

~~~mermaid
flowchart LR
    A["Business Operation"] --> B["Instrumentation Code"]
    B --> C["Meter API<br/>Counter, Timer, Gauge..."]
    C --> D["MeterRegistry"]
    D --> E["Registered and Managed Meter"]
    E --> F["Measurement Collection"]
    F --> G["Registry and Export Mechanism"]
    G --> H["Monitoring Backend"]
    H --> I["Query, dashboard, alert"]
~~~

This flow can be divided into three zones:

- **Inside the application:** business operations call the Micrometer API to update meters.
- **Inside the registry:** meters are registered, managed, and provide measurements. The registry applies configuration appropriate for the receiving system.
- **In the monitoring system:** the backend ingests the data, stores it, and provides querying, visualization, or alerting capabilities.

A meter is registered in the registry and either retained or looked up by application code to record subsequent measurements. The registry is not a queue holding individual business events. Counters, timers, and distribution summaries typically maintain aggregated statistics; gauges provide a value read at collection time.

## 2. Components in the Data Flow

| Component | Role | Example |
| --- | --- | --- |
| Application operation | Produces the event or state to observe | Creating an order, handling an HTTP request, number of running tasks |
| Instrumentation | Chooses the meter and when to record | Incrementing a counter after successfully creating an order, measuring processing duration |
| **Meter** | Represents a measurement and provides an API to record or read values | Counter, Timer, Gauge, DistributionSummary |
| **Meter.Id** | Describes the identity and metadata of a meter | Name, tags, meter type, base unit, description |
| **MeterRegistry** | Registers, looks up, and manages meters; connects the common API with the backend's collection mechanism | SimpleMeterRegistry, PrometheusMeterRegistry, CompositeMeterRegistry |
| Export or scrape | Moves measurements out of the application's instrumentation zone | An endpoint for Prometheus to scrape or a periodic push process |
| Backend | Stores data and handles operational queries | Prometheus, Datadog, or a compatible metrics receiving system |

### How do Meter and MeterRegistry differ?

**Meter** is the object representing a measurement. For example, a Timer records execution count and execution duration; a Counter records the total number of times an event occurs.

**MeterRegistry** is where meters are registered and managed. When calling `registry.counter(...)` or `Timer.builder(...).register(registry)`, the application asks the registry to find a matching meter or register a new one. Subsequent lookups with the same name and the same set of tags reuse the already registered meter. Therefore, you should share the application's registry and avoid creating a new registry per request.

**Meter.Id** carries metadata describing the meter. The name and tag set are especially important because they define the data dimensions that the backend can analyze. The unit and description help readers understand the meaning of the measurement; the registry may translate names or units to the backend's own conventions.

## 3. Processing Flow from Application Recording to Backend Ingestion

### Step 1: Initialize the registry

In a Spring Boot application, the registry dependency usually determines which registry type is auto-configured. For example, the application might use a registry for Prometheus or a registry supporting another monitoring system. The application receives `MeterRegistry` via dependency injection and uses that same bean across components requiring instrumentation.

During initialization, the application can also:

- Add common tags such as service name and runtime environment.
- Configure `MeterFilter` to rename, drop meters, or limit tag values.
- Register `MeterBinder` instances to collect built-in metrics from the JVM, operating system, or libraries.
- Register business meters needed throughout the application's lifecycle.

### Step 2: Register meters

Instrumentation selects the meter suited to the data type:

- Use `Counter` for cumulative event counts.
- Use `Timer` for execution duration and execution count.
- Use `Gauge` to observe a state value at collection time.
- Use `DistributionSummary` for the distribution of a quantity that is not necessarily time, such as payload size.

A meter can be registered when the service starts or when the application first needs it. For meters with tags, each distinct combination of name and tags can create a separate time series in the backend. Therefore, tag values must be controlled right from instrumentation design.

### Step 3: Business operation updates the meter

When an operation occurs, application code calls the corresponding method on the meter. For example, a successful order creation increments a counter by one; a timer records the duration from the start to the end of the operation.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final MeterRegistry registry;
    private final Timer createOrderTimer;

    public OrderService(MeterRegistry registry) {
        this.registry = registry;
        this.createOrderTimer = Timer.builder("orders.create")
            .description("Duration of order creation processing")
            .tag("operation", "create")
            .register(registry);
    }

    public Order create(CreateOrderCommand command) {
        return createOrderTimer.record(() -> {
            Order order = persist(command);

            registry.counter(
                "orders.created",
                "channel", normalizeChannel(command.channel()),
                "result", "success"
            ).increment();

            return order;
        });
    }

    // persist and normalizeChannel represent the application's business logic.
}
~~~

In this example, `Timer` records the duration of the entire function passed to `record`. The counter increments only after `persist` completes successfully. The `channel` tag should be normalized to a finite set of values, such as `web`, `mobile`, `partner`, and `unknown`. Do not put order IDs, emails, or request IDs into tags.

The `registry.counter(...)` call may be invoked across many requests. When the name and tags are the same, the registry returns the already registered meter to continue updating the measurement. If every request produces a new tag value, the application can create an uncontrolled number of meters and time series.

### Step 4: Registry provides measurements

Meters hold or compute measurements according to each meter type's semantics. The registry manages access to meters and prepares data for the collection mechanism. A single meter does not necessarily correspond to a single time series in the backend: a timer can be represented by count, total time, max, and histogram buckets; specific configuration determines which statistics are exported.

The registry may also apply the backend's naming and unit conventions. Therefore, a meter name in Java code may look different from the metric name shown in the backend UI.

### Step 5: Export or scrape data

There are two common exchange models:

**Pull (scrape):** the backend actively calls an application endpoint on a schedule. The registry provides a metrics snapshot at the time of the scrape. Prometheus typically operates on this model. The application needs the appropriate registry and scrape endpoint, along with configuration allowing access to the endpoint.

**Push:** the registry or exporter sends data to the receiving system on a configured interval. Some registries use a time window (step) to aggregate and publish measurements. Data is not necessarily sent immediately when application code calls `increment()` or `record()`.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Registry as MeterRegistry
    participant Meter as Meter
    participant Backend as Backend

    App->>Registry: counter(...), register(...)
    Registry-->>App: Registered meter
    App->>Meter: increment() or record()
    Note over Meter,Registry: Registry manages meters and measurements
    alt Pull (scrape)
        Backend->>Registry: Scrape / collect
        Registry-->>Backend: Metrics snapshot
    else Push
        Registry->>Backend: Publish metrics periodically
    end
~~~

These two models differ in which side initiates data transmission. They do not change how business code calls `Counter`, `Timer`, or `Gauge`. Details regarding export timing, aggregation windows, and data format depend on the chosen registry.

### Step 6: Backend stores and uses metrics

The backend receives the metric name, tags, unit, and measurement samples. The system stores the data as time series, then allows querying by name and tag dimensions. Dashboards can display the order creation rate by channel; alerts can detect rising latency or error rates exceeding a threshold.

Backends typically treat each combination of metric name and tags as a separate time series. Consequently, tags directly affect storage capacity, cost, and query performance.

## 4. Data Recorded Differs by Meter Type

| Meter Type | How It Records | How to Interpret |
| --- | --- | --- |
| Counter | Increments by a non-negative amount via `increment()` or `increment(amount)` | Cumulative total number of events; rate of increase can be computed by the backend from samples |
| Gauge | Reads the current value from an object or function | State at collection time, such as the number of items in a queue |
| Timer | Records a duration via `record(...)` or `recordCallable(...)` | Count and total duration; may include max, histogram, or percentiles depending on configuration |
| DistributionSummary | Records a value via `record(value)` | Count, sum, and distribution of a quantity such as payload size |
| LongTaskTimer | Tracks tasks still in progress | Number of active tasks and their active durations |
| FunctionCounter | Reads a cumulative counter from a provided function or object | Observes a counter managed by another component |

A few points to keep in mind:

- If you need to count requests and measure their latency, `Timer` already provides the count alongside duration; there is no need to create a duplicate counter unless there is a distinct business reason.
- `Gauge` observes its value when the registry collects metrics. The object referenced by the gauge must remain alive in memory; if the object is garbage-collected, the gauge may no longer provide expected values.
- Client-side percentiles and histogram buckets aggregate differently. Client-side percentiles are useful for observing individual instances, but cannot be summed directly across instances like histogram buckets. When aggregating across multiple instances, choose histogram configuration and backend support accordingly.

## 5. Tags, Naming, and Cardinality Control

Tags create analytical dimensions for metrics. For `orders.created`, tags like `channel=web` and `result=success` allow querying order counts by channel or outcome. Tag values should have a finite, stable set and reflect the operational questions you need to answer.

| Recommended | Avoid |
| --- | --- |
| `method=GET` or `method=POST` | Arbitrary unbounded method values |
| `status=2xx`, `status=4xx`, `status=5xx` | Free-form error messages |
| `uri=/orders/{id}` | Raw URLs like `/orders/849203` |
| `channel=web`, `channel=mobile` | `customerId`, `orderId`, email, or request ID |

Cardinality is the number of distinct tag value combinations. If a tag takes a new value for every request or every user, the number of time series can grow rapidly. This increases memory usage, storage capacity, query time, and backend cost.

You can control cardinality with the following measures:

1. Design an explicit list of valid values for each tag directly in instrumentation code.
2. Use route templates instead of URLs containing actual IDs.
3. Add common tags with stable values such as `service` and `environment`.
4. Use `MeterFilter` to drop unnecessary meters or limit the number of tag values.
5. Put high-cardinality data like request IDs or user IDs into traces or logs when investigating a specific transaction.

The example below illustrates how to cap the number of `uri` tag values for HTTP requests. The limit of `100` is purely illustrative; choose a limit appropriate for the service's actual number of routes.

~~~java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "http.server.requests",
        "uri",
        100,
        MeterFilter.deny()
    )
);
~~~

Filters should be configured before the relevant meters are registered. A filter controls meter registration; it does not reduce time series already stored in the backend.

## 6. Micrometer in Spring Boot Applications

Spring Boot connects instrumentation to the registry through auto-configuration and dependency injection:

1. Add the registry dependency supported by your monitoring system.
2. Spring Boot configures the appropriate `MeterRegistry` when the corresponding dependency and configuration are present.
3. Services inject `MeterRegistry` to register or look up meters.
4. `MeterRegistryCustomizer` can add common tags or configure the registry.
5. `MeterBinder` can register metrics from the JVM, operating system, and integrated components.
6. For a Prometheus endpoint, you need the Prometheus registry dependency and exposure configuration for that endpoint.

Example exposure configuration in `application.properties`:

~~~properties
management.endpoints.web.exposure.include=health,prometheus
~~~

This property allows the `prometheus` endpoint to be exposed over the web once the corresponding registry and endpoint are configured. Adding this property alone without the Prometheus registry dependency is not enough to establish a complete scrape pipeline.

If the application needs to export metrics to multiple systems, `CompositeMeterRegistry` can forward recordings to multiple child registries. Consider the overhead and configuration policies of each destination, and avoid unintended duplicate registrations.

## 7. Testing and Tracing Failures in the Pipeline

Verify each stage of the data flow to pinpoint where metrics are missing:

| Stage | How to Check | Common Failure Symptoms |
| --- | --- | --- |
| Instrumentation | Invoke the business operation and verify the code branch recording the meter | Recording call placed in an unexecuted branch or after a return statement |
| Meter | Inspect count, duration, or gauge value in a test environment | Wrong meter type chosen, or `increment()` / `record()` never called |
| Registry | Verify the meter is registered in the active registry | Created a separate registry from the one used by the exporter |
| Export or scrape | Access the endpoint or check the push schedule configuration | Endpoint not exposed, exporter misconfigured, or wrong address |
| Backend | Check target status, ingestion, metric name, and tags | Backend unable to scrape, data rejected, or querying with wrong name/tags |

You can test simple instrumentation using `SimpleMeterRegistry` without connecting to a backend:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter counter = registry.counter(
    "orders.created",
    "result", "success"
);

counter.increment();

assertThat(counter.count()).isEqualTo(1.0);
~~~

This test verifies that the meter records properly in the local registry. It does not prove that the export endpoint works or that the backend received the data. Those stages require integration tests or separate deployment configuration checks.

When investigating a missing metric, check sequentially: whether the instrumentation code executes; whether the meter is registered into the right registry; whether tags are denied by a filter; whether the registry has the right endpoint or exporter; and finally whether the backend collects and queries the exact metric name and tags.

## 8. Design Principles

- Use a shared `MeterRegistry` across the application scope and inject it into components that need instrumentation.
- Register meters with meaningful names, units, descriptions, and tags; keep tag value sets finite.
- Choose meters based on data semantics; do not use a counter as a substitute for every measurement.
- Measure duration around the exact boundary of the operation to observe; avoid accidentally including wait time outside the intended scope.
- Configure the registry, filters, and exporter during startup so the pipeline behaves consistently.
- Verify both sides: measurements are recorded in the application and data actually reaches the backend.

When you need a higher-level API to correlate metrics with tracing or the context of an operation, you can use Micrometer Observation. An Observation describes an operation; configured handlers can turn that operation into metrics or traces. Whether using the Meter API directly or Observation, the registry remains the component connecting metrics data to the export or scrape mechanism.
