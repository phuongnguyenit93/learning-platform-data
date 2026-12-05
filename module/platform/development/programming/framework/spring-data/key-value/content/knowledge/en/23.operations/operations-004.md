# Monitoring Entity Counts, Latency, and Errors at the Application Layer

With Spring Data KeyValue, simply calling a repository successfully is not enough to know how the application is operating. The application layer should monitor at least three groups of signals: **the number of stored entities**, **operation call counts and latency**, and **errors raised during data access**.

You can collect these signals using Micrometer at the service/repository boundary. Use a Gauge to observe entry counts, a Counter to count operations and errors, and a Timer to measure execution duration. With MapKeyValueAdapter, metrics reflect the in-memory Map of the current process; they do not represent durable data or the state across multiple application instances.

## Objectives

After this lesson, you can:

- Choose between Gauge, Counter, and Timer for each metric type.
- Track entity counts per keyspace via a repository or KeyValueOperations.
- Measure call counts and latency for read/write operations.
- Record persistence errors and distinguish them from business outcomes such as not found.
- Design low-cardinality metric tags.
- Expose metrics through Spring Boot Actuator.
- Understand the cost of count operations and metric limitations when using MapKeyValueAdapter.

## 1. Three Operational Signal Groups

| Signal | Question to answer | Micrometer instrument |
|---|---|---|
| Entity count | How many entities are currently in the keyspace? | Gauge |
| Call count | How many times was the repository called, by operation and outcome? | Counter |
| Latency | How long does each operation take and what is its time distribution? | Timer |
| Errors | How many operations failed when accessing storage? | Counter |

A useful dashboard typically combines these signals. For example, a rapid rise in entity count accompanied by rising latency can suggest increasing scan or sort costs. A sudden spike in the error counter can indicate storage or mapping issues.

~~~mermaid
flowchart TD
    A["Service calls repository"] --> B["Measure duration with Timer"]
    B --> C["Execute KeyValue operation"]
    C --> D{"Outcome"}
    D -->|"Success"| E["Counter operation / outcome"]
    D -->|"Not found"| F["Counter outcome=not_found"]
    D -->|"Persistence exception"| G["Counter operation error"]
    E --> H["MeterRegistry"]
    F --> H
    G --> H
    I["Repository count()"] --> J["Entity count Gauge"]
    J --> H
    H --> K["Actuator / Prometheus"]
~~~

## 2. Setting Up Micrometer and Actuator

If the application uses Spring Boot, you can add the Actuator starter to provide observability endpoints and a Micrometer registry:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

If exporting metrics to Prometheus, add the corresponding registry:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Let Spring Boot dependency management select compatible versions rather than manually mixing different Micrometer versions.

Endpoint configuration in a development environment:

~~~properties
management.endpoints.web.exposure.include=health,metrics,prometheus
management.metrics.distribution.percentiles-histogram.keyvalue.operation.duration=true
~~~

The metrics endpoint lets you inspect a specific metric, for example:

~~~text
GET /actuator/metrics/keyvalue.operations
GET /actuator/metrics/keyvalue.operation.duration
GET /actuator/metrics/keyvalue.entries
~~~

The Prometheus endpoint is provided when the Prometheus registry is present and the endpoint is exposed. In deployed environments, expose management endpoints only over appropriate networks and authentication mechanisms; never leave metrics endpoints open publicly without restriction.

If the application does not use Spring Boot, you can configure MeterRegistry and a registry exporter directly with Micrometer. The following examples focus on the Micrometer API and therefore do not depend on a specific endpoint.

## 3. Counting Entities with Gauge

A Gauge represents a value at the time it is read. With a repository, you can obtain the element count via `count()`:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProductMetricsConfiguration {

    @Bean
    MeterBinder productEntryGauge(ProductRepository products) {
        return registry -> Gauge.builder(
                "keyvalue.entries",
                products,
                repository -> repository.count()
            )
            .description("Current number of Product entities")
            .tag("entity", "product")
            .tag("keyspace", "products")
            .register(registry);
    }
}
~~~

The Gauge takes the repository bean and reads `count()` whenever the registry polls its value. For MapKeyValueAdapter, the count of a keyspace Map can usually be obtained from the Map size. For other adapters, count may require a query or a data scan.

### Why Use Gauge Instead of Counter?

The current number of entities is a state value. It can increase on creation, decrease on deletion, and change from operations in multiple places. A Counter only increments, so it cannot directly represent the number of currently existing entries.

Gauge fits the question "how many are there right now?". Counter fits the question "how many times has this operation occurred?".

### Considering the Cost of count

Not every backend has a cheap count operation. If a Gauge invokes an expensive count query on every scrape, collecting metrics can put extra load on storage.

You can consider:

- Using count directly when the adapter provides a cheap and stable count operation.
- Taking periodic snapshots if count is expensive, while documenting the update lag.
- Maintaining an event-driven count with AtomicLong when all changes go through a single write path.

An event-driven counter can drift if there are other writers, other processes, or failures between saving and updating the counter. With multiple writers, a Gauge read from storage is usually more accurate, though potentially more expensive.

### Gauge Does Not Hold a Strong Reference to the Measured Object

Micrometer Gauges usually hold a weak reference to the source object. In the example above, ProductRepository is a Spring bean and is therefore referenced by the ApplicationContext throughout the application lifecycle. If you create a Gauge from a local object and allow that object to be garbage-collected, the Gauge can start returning unhelpful values.

## 4. Counting Operations with Counter

A Counter is well suited for counting calls by operation and outcome. You can use tags with bounded value sets:

~~~java
registry.counter(
    "keyvalue.operations",
    "operation", "find_by_id",
    "outcome", "found"
).increment();
~~~

Common outcome values:

- `success`: the operation completed.
- `found`: the entity was found.
- `not_found`: the query was valid, but no entity existed.
- `error`: the operation failed due to an error.

Do not treat `not_found` as a persistence error. For lookup APIs, an empty result can be a normal business scenario.

Example metric names:

| Metric | Type | Tags |
|---|---|---|
| `keyvalue.operations` | Counter | operation, outcome |
| `keyvalue.operation.errors` | Counter | operation, error_type |
| `keyvalue.entries` | Gauge | entity, keyspace |

Counters in Micrometer can be queried through the registry; when exported to Prometheus, metric names may be normalized and suffixed according to exporter conventions.

## 5. Measuring Latency with Timer

A Timer measures execution duration and recording counts. Use a Timer for repository operations rather than creating a duration Gauge or only logging durations.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public Optional<Product> findById(String id) {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "error";

    try {
        Optional<Product> result = products.findById(id);
        outcome = result.isPresent() ? "found" : "not_found";
        return result;
    } finally {
        sample.stop(registry.timer(
            "keyvalue.operation.duration",
            "operation", "find_by_id",
            "outcome", outcome
        ));
    }
}
~~~

The example assumes the service already has two fields: `MeterRegistry registry` and `ProductRepository products`. The Timer is stopped in `finally`, so found, not-found, and exception outcomes are all recorded with their corresponding outcome tag.

Timer provides values such as recording count and total time. When appropriate histograms or percentiles are enabled, the metrics system can analyze latency distributions instead of looking only at averages.

### Do Not Look Only at Averages

A few very slow requests can be hidden by many fast requests. In operations, also observe percentiles such as p95 or p99 if the registry is configured with appropriate histograms/percentiles.

For example:

- p50 is close to typical latency.
- p95 indicates that 95% of calls completed within that threshold.
- p99 helps detect slow requests in the tail of the distribution.

Client-side percentiles and server-side histograms differ in calculation, cost, and aggregatability. For multi-instance distributed dashboards, histograms are usually more useful than percentiles computed separately on each instance.

## 6. Recording Persistence Errors

Storage access errors are typically represented by Spring's DAO exception hierarchy, such as `DataAccessException`. You can increment the error counter and rethrow the exception so the common error-handling mechanism continues to work.

~~~java
import io.micrometer.core.instrument.MeterRegistry;

private void recordPersistenceError(
        MeterRegistry registry,
        String operation) {

    registry.counter(
        "keyvalue.operation.errors",
        "operation", operation,
        "error_type", "data_access"
    ).increment();
}
~~~

Classifying errors into stable categories prevents dashboards from creating too many time series. You can add categories such as timeout or unavailable if your application's adapter and exception translator distinguish those cases.

### Do Not Turn Every Empty Result into an Error

For instance, `findById(id)` returning `Optional.empty()` is a valid read outcome. You can record outcome `not_found`, but do not increment the persistence error counter.

Similarly, request validation failures such as an empty product name are business input errors, not storage errors. Place metrics at the proper boundary so adapter error rates are not distorted.

## 7. Combining Gauge, Counter, and Timer in a Service

The following service example instruments a find-by-ID operation. The service receives the repository and MeterRegistry through its constructor:

~~~java
import java.util.Optional;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class ObservedProductService {

    private final ProductRepository products;
    private final MeterRegistry registry;

    public ObservedProductService(
            ProductRepository products,
            MeterRegistry registry) {
        this.products = products;
        this.registry = registry;
    }

    public Optional<Product> findById(String id) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            Optional<Product> result = products.findById(id);
            outcome = result.isPresent() ? "found" : "not_found";
            return result;
        } catch (DataAccessException exception) {
            recordPersistenceError("find_by_id");
            throw exception;
        } finally {
            registry.counter(
                "keyvalue.operations",
                "operation", "find_by_id",
                "outcome", outcome
            ).increment();

            sample.stop(registry.timer(
                "keyvalue.operation.duration",
                "operation", "find_by_id",
                "outcome", outcome
            ));
        }
    }

    private void recordPersistenceError(
            String operation) {

        registry.counter(
            "keyvalue.operation.errors",
            "operation", operation,
            "error_type", "data_access"
        ).increment();
    }
}
~~~

Processing flow:

1. Start the Timer before calling the repository.
2. Call `findById`.
3. Record outcome as found or not_found based on the Optional.
4. If a DataAccessException occurs, increment the error counter and rethrow the error.
5. In finally, increment the operation counter and stop the Timer with the corresponding outcome.

If a RuntimeException that is not a DataAccessException occurs, the Timer still records outcome error in finally; this example's error counter only counts persistence errors translated into DataAccessException. You can add another classification for application errors in a separate metric if needed.

To monitor other operations, apply the same pattern to `save`, `deleteById`, derived queries, or KeyValueOperations calls. Use fixed operation names such as `save`, `delete_by_id`, or `find_by_status`.

## 8. Designing Low-Cardinality Metric Tags

Tags help group metrics, but each combination of tags creates a separate time series. If a tag takes unbounded values, the number of time series can grow very quickly.

### Tags to Use

- `operation`: find_by_id, save, delete_by_id, count.
- `outcome`: success, found, not_found, error.
- `entity`: product, customer, order.
- `error_type`: duplicate_key, data_access, timeout if distinguishable.

### Tags to Avoid

- Specific entity IDs or keys.
- Usernames, emails, or session IDs.
- Query text or search keywords.
- Full exception messages.
- URLs with path variables or request IDs.
- Arbitrary client-supplied filter values.

Example of what not to do:

~~~java
registry.counter(
    "keyvalue.operations",
    "product_id", id,
    "search_text", searchText
).increment();
~~~

If every ID or search text creates a new tag value, series count can explode. Detailed values needed for investigation belong in controlled logs, not metric labels.

## 9. Exposing Metrics to Actuator and Prometheus

When an application uses Spring Boot Actuator, you can query a metric via the metrics endpoint:

~~~text
GET /actuator/metrics/keyvalue.entries
GET /actuator/metrics/keyvalue.operations
GET /actuator/metrics/keyvalue.operation.duration
~~~

The metrics endpoint generally supports filtering by tags such as operation or outcome, depending on the Actuator and registry versions.

If the Prometheus registry is present and the endpoint is exposed, Prometheus can scrape:

~~~text
GET /actuator/prometheus
~~~

An illustrative configuration:

~~~properties
management.endpoints.web.exposure.include=health,metrics,prometheus
management.endpoint.health.show-details=when_authorized
management.metrics.distribution.percentiles-histogram.keyvalue.operation.duration=true
~~~

Endpoint paths, authentication mechanisms, and exposure settings must suit the deployment environment. Metrics endpoints can reveal entity names, traffic volume, or internal errors; place them on a management network or protect them with a security policy.

### Recommended Charts

| Chart | Metric | Purpose |
|---|---|---|
| Current entities | `keyvalue.entries` | Track keyspace size |
| Operation throughput | `keyvalue.operations` | Spot traffic increases/decreases |
| Latency p50/p95/p99 | `keyvalue.operation.duration` | Monitor user experience and tail latency |
| Persistence errors | `keyvalue.operation.errors` | Detect storage errors |
| Error ratio | Errors / operations | Compare error rates across periods |

A dashboard should support filtering by operation and entity, while avoiding dashboards that depend on specific IDs or request values.

## 10. Monitoring at the Service Layer or Adapter Layer?

Placing metrics at the service layer measures the time the application actually spends executing a use case. Measurements can include validation, orchestration, and repository calls if the Timer wraps the entire method.

Advantages:

- Ties metrics to business operations.
- Can distinguish found/not_found outcomes.
- Easy to add low-cardinality operation and entity tags.
- Requires no changes to the adapter.

Limitations:

- Only call paths going through instrumented services are counted.
- A job or another service calling the repository directly may bypass metrics.
- A service-level Timer includes service processing time, not just backend time.

If you need to measure every operation at the storage layer, you can instrument the adapter using a decorator or wrapper around KeyValueAdapter. In that case, metrics reflect adapter calls, though they do not inherently know business semantics like "product does not exist". Both layers can complement each other:

| Layer | Best measured |
|---|---|
| Service | Use-case latency, business outcomes, user-requested operations |
| Repository/adapter wrapper | Throughput and errors at the KeyValue access layer |
| Backend exporter | Internal storage indicators such as connections, memory, or server latency |

Do not sum service metrics and adapter metrics as if they were two independent calls when they measure the same request. Name metrics and dashboards clearly by measurement layer.

## 11. Limitations When Using MapKeyValueAdapter

MapKeyValueAdapter holds data in process memory. This affects how metrics are interpreted:

- The count Gauge reflects only the data of the adapter instance being measured.
- When the JVM stops, the Map loses data; metrics are not proof of durable data.
- Multiple application instances have separate Maps and do not automatically share a cluster-wide count.
- Restarting the context can create a new Map with zero elements.
- Count, query, and sort costs vary by adapter; do not assume every operation is constant-time.

If running multiple instances, Prometheus can scrape each instance separately. To know the total number of entities across the system, clarify whether data is partitioned, replicated, or independent per instance. Summing Gauges of local Maps can double-count or be meaningless if instances do not share the same dataset.

## 12. Common Mistakes

**Using a Counter to represent current entity count.** Counters only increase; use a Gauge for current counts.

**Calling count too frequently on an expensive backend.** Gauges are scraped periodically; count can add load. Measure the cost and consider snapshots/caching.

**Measuring only average duration.** Tail latency can be masked. Configure histograms and monitor p95/p99 when needed.

**Treating not_found as a persistence error.** An empty Optional is a valid business result; separate outcomes from error counters.

**Putting entity IDs into metric tags.** Cardinality grows without bound. Put details in logs instead of labels.

**Catching and swallowing exceptions.** Metrics should record the error and rethrow so error handling continues to work.

**Instrumenting only one service and assuming the whole repository is measured.** Call paths bypassing that service will not be counted. Define instrumentation boundaries clearly.

**Treating Map count as a cluster-wide figure.** Each instance may have its own Map. Clarify Gauge scope before aggregating.

**Using metrics like logs.** Metrics are for trends and statistics; stack traces and detailed context belong in logs/tracing.

## 13. Self-Check

1. Why should current entity count be represented by a Gauge?
2. How does a Counter differ from a Gauge?
3. What information does a Timer provide beyond average duration?
4. Why should `Optional.empty()` not automatically increment a persistence error counter?
5. Which high-cardinality tags should be avoided?
6. Why can `count()` inside a Gauge increase storage load?
7. What two scopes do service-level metrics and adapter-level metrics measure?
8. Why does a MapKeyValueAdapter Gauge not represent durable cluster-wide entity counts?

**Answer hints:** Gauge reflects state values that can go up/down; Counter only increments per event; Timer records count and total time and can support histograms/percentiles; not_found is a valid outcome; avoid IDs, emails, query text, and exception messages; count may scan or call the backend; service measures use cases while adapter measures storage access; Map is local per instance and is lost when the process stops.

## Conclusion

Application-layer operational monitoring for Spring Data KeyValue should combine Gauges for entity counts, Counters for throughput and errors, and Timers for latency. Placing metrics around the service boundary clarifies business outcomes while keeping not_found separate from persistence errors. Keep tags low-cardinality, evaluate count costs on the real adapter, and interpret MapKeyValueAdapter figures within the memory scope of each individual process.
