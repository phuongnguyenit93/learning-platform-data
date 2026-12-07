# Registering a Binder Manually in Java or as a Bean in Spring

Micrometer uses MeterRegistry to manage meters and connect them to metrics collection systems. When a component such as a queue, connection pool, or internal library already has state to observe, MeterBinder provides an integration point to register those meters into the registry.

MeterBinder is an interface with the `bindTo(MeterRegistry registry)` method. An implementing class receives the provided registry and then registers a Gauge, Counter, Timer, or other appropriate meter. In plain Java, initialization code calls `bindTo()` directly. In Spring Boot, you can declare a bean of type `MeterBinder`; metrics auto-configuration automatically binds that bean to the managed registries.

## 1. What does MeterBinder do?

A binder encapsulates how a component's state is translated into metrics. It is neither a meter nor a registry. Its role is to register the necessary meters into the registry passed to it.

~~~mermaid
flowchart TD
    A["Application Component<br/>Queue / Pool / Cache"] --> B["State Source"]
    B --> C["MeterBinder.bindTo(registry)"]
    C --> D["Register Gauge / Counter / Timer..."]
    D --> E["MeterRegistry"]
    E --> F["Exporter or Scrape Endpoint"]
    F --> G["Monitoring Backend"]
~~~

For example, a queue can expose:

- Current queue depth via a Gauge.
- Total completed jobs via a FunctionCounter if the counter source is already managed by another component.
- Job processing duration via a Timer if the binder owns the start and end points of the operation.

The binder centralizes naming, tags, units, and how state is read. The business component remains responsible for updating the real state; the registry is responsible for managing and exporting meters.

## 2. The MeterBinder Contract

The core interface:

~~~java
package io.micrometer.core.instrument.binder;

import io.micrometer.core.instrument.MeterRegistry;

public interface MeterBinder {
    void bindTo(MeterRegistry registry);
}
~~~

`bindTo()` receives the target registry and registers meters into that registry. A binder should not create a new `MeterRegistry` inside this method, because doing so isolates metrics from the registry that the application or Spring Boot is exporting.

Design principles:

- Use the exact registry passed in.
- Register meters with stable names, tags, and units.
- Keep references to state sources with a sufficiently long lifecycle.
- Do not reset business state inside `bindTo()`.
- Do not perform network queries or heavy I/O during binding.
- Do not assume there is only one registry in the entire application.

`bindTo()` is typically called during registry initialization. It is not the place to update numbers on every request. Business operations continue updating queues, counters, or source state; meters read those values when collected.

## 3. Example of a Queue Binder in Plain Java

Suppose an application has a queue and a counter for the total number of completed jobs. The queue is the source for a Gauge; the cumulative counter is the source for a FunctionCounter.

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

public final class JobQueueMeterBinder implements MeterBinder {

    private final BlockingQueue<Job> queue;
    private final AtomicLong completedJobs;

    public JobQueueMeterBinder(
        BlockingQueue<Job> queue,
        AtomicLong completedJobs
    ) {
        this.queue = queue;
        this.completedJobs = completedJobs;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder(
            "jobs.queue.depth",
            queue,
            BlockingQueue::size
        )
        .description("Number of jobs currently waiting in the queue")
        .tag("queue", "email")
        .register(registry);

        FunctionCounter.builder(
            "jobs.completed",
            completedJobs,
            AtomicLong::doubleValue
        )
        .description("Total number of completed jobs")
        .tag("queue", "email")
        .register(registry);
    }
}
~~~

`Job` represents the application's work item type. `completedJobs` must be a monotonically increasing cumulative value; if the count source can decrease or reset arbitrarily, it should not be modeled as a FunctionCounter. In that case, choose a Gauge for current state or a Counter to record each completion event directly.

The Gauge reads `queue.size()` at collection time. The FunctionCounter reads the cumulative value from `AtomicLong`; it does not increment the count on scrape. The job processing component must increment `completedJobs` after a job actually completes.

### Manual Initialization and Binding

In plain Java, the application creates the registry, creates the binder from the active state objects, and calls `bindTo()`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

public class MetricsBootstrap {

    public static void main(String[] args) {
        MeterRegistry registry = new SimpleMeterRegistry();
        BlockingQueue<Job> queue = new LinkedBlockingQueue<>();
        AtomicLong completedJobs = new AtomicLong();

        JobQueueMeterBinder binder =
            new JobQueueMeterBinder(queue, completedJobs);

        binder.bindTo(registry);

        // Business components continue updating queue and completedJobs.
        queue.add(new Job());
        completedJobs.incrementAndGet();

        // At the end of the application-owned registry lifecycle:
        registry.close();
    }
}
~~~

`SimpleMeterRegistry` is suitable for demonstrations or in-memory testing. Production applications need to use the registry/exporter corresponding to their backend, such as Prometheus or another metrics system.

The application should call `bindTo()` after the registry and state sources are available, but before meters need to be collected. Close the registry at the end of the lifecycle owned by the application itself; never close a shared registry from a short-lived business component.

## 4. Registering MeterBinder as a Bean in Spring Boot

In Spring Boot, you can declare the binder using `@Bean`. When metrics auto-configuration is active, Spring Boot discovers beans of type `MeterBinder` and automatically binds them to the managed `MeterRegistry`.

~~~java
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterBinder jobQueueMeterBinder(
        JobQueue jobQueue,
        JobCompletionState completionState
    ) {
        return new JobQueueMeterBinder(
            jobQueue.queue(),
            completionState.completedJobs()
        );
    }
}
~~~

In this example, `JobQueue` and `JobCompletionState` are business beans managed by the application. `queue()` returns the actual queue used by workers; `completedJobs()` returns the cumulative counter updated by workers. The binder uses those exact objects to register meters.

You do not need to call `jobQueueMeterBinder.bindTo(registry)` inside the bean factory. Spring Boot performs the binding step when configuring the registry. Calling it manually a second time makes the registration lifecycle confusing and can cause identity conflicts or inconsistent configuration.

### Required Dependencies and Appropriate Registry

For a binder to be bound automatically, the application needs Micrometer and Spring Boot metrics auto-configuration. In applications using Actuator, common dependencies are:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

The registry dependency determines how metrics are exported. If using Prometheus, you can expose the corresponding endpoint:

~~~properties
management.endpoints.web.exposure.include=health,prometheus
~~~

This property only exposes the endpoint when the application already has the corresponding registry and Actuator configuration. It does not replace the registry dependency.

## 5. Distinguishing MeterBinder from MeterRegistryCustomizer

These two mechanisms often appear side by side in Spring Boot, but serve different purposes:

| Mechanism | Purpose | Examples |
| --- | --- | --- |
| MeterBinder | Registers meters from a component or state source | Queue depth, cache size, pool state |
| MeterRegistryCustomizer | Configures the registry before use | Common tags, naming/filter policy |

Example of common tags using `MeterRegistryCustomizer`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CommonMetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
            "service", "order-service",
            "environment", "production"
        );
    }
}
~~~

A customizer configures global registry settings. A binder registers specific meters. If one metric needs a dedicated tag such as `queue=email`, declare that tag in the binder; if all metrics need `service` and `environment` tags, common tags are more appropriate.

Do not use `MeterRegistryCustomizer` to replace a binder when encapsulating logic to read a component's state. Conversely, do not use a binder just to set common tags for every meter.

## 6. One Binder Can Bind to Multiple Registries

An application can have multiple registries, such as a registry for Prometheus and a registry for another backend. The registry management mechanism can invoke `bindTo()` for each target registry.

Therefore, a binder should be designed so that:

- Each `bindTo(registry)` call registers meters only into the passed-in registry.
- No global registry field is stored in the binder.
- State sources are neither modified nor reset during binding.
- The same names, tags, and semantics are used for the same metric across registries.
- No assumption is made that a binder is called only once in the entire process.

If two registries export the same state source, each registry gets its own meters for exporting while observing the single application state. Business recording does not need to increment twice just because there are two registries; the binder simply connects the state source to each registry.

For `CompositeMeterRegistry`, clearly understand which registry owns the child registries and how binders are bound in the application configuration. Avoid registering the same binder on both the composite and the child registries unnecessarily if the framework already manages that, as it can cause duplicate registration or make configuration hard to control.

## 7. Data Source Lifecycle and References

A Gauge typically holds a weak reference to the observed object. If the state source has no remaining strong references, the garbage collector can reclaim the object and the Gauge will no longer read the expected value.

In a binder, store the data source in a field:

~~~java
public final class QueueMeterBinder implements MeterBinder {

    private final BlockingQueue<Job> queue;

    public QueueMeterBinder(BlockingQueue<Job> queue) {
        this.queue = queue;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("jobs.queue.depth", queue, BlockingQueue::size)
            .register(registry);
    }
}
~~~

In Spring, the queue is usually held by the `JobQueue` bean, and the binder also holds a reference to the queue. This keeps the data source alive for as long as metrics need to be collected.

Do not create a temporary object inside `bindTo()` and pass only that object to a Gauge if nothing else holds a strong reference to it. For example, creating `new AtomicInteger()` directly inside the `Gauge.builder()` call can allow the object to be garbage collected after binding.

## 8. Thread Safety and Collection Cost

`bindTo()` typically runs only at initialization, whereas the supplier of a Gauge or FunctionCounter is invoked during metrics collection. The state source must therefore support concurrent access:

- Use concurrent queues or thread-safe state APIs from the library.
- Use `AtomicLong`/`LongAdder` for counters updated by multiple threads.
- Do not query databases or make HTTP calls inside the supplier.
- Do not hold locks for long periods when reading state.
- Do not mutate state while reading metrics.

If a binder reads multiple related values, decide whether a consistent snapshot is required. Reading three `AtomicLong` values sequentially may yield three values from slightly different points in time. If that discrepancy has no operational impact, it can be accepted; if a consistent snapshot is required, fetch a snapshot from the state-owning component using brief synchronization.

## 9. Naming, Tags, and Cardinality Control

A binder is a convenient place to standardize metric names and tags for a component. Choose tags describing groups with a finite number of values:

| Recommended | Avoid |
| --- | --- |
| `queue=email` or `queue=report` | `job_id` |
| `pool=primary` or `pool=replica` | `connection_id` |
| `result=success` or `result=failure` | Free-form exception message |
| `operation=submit` or `operation=consume` | `request_id` |

Do not create a meter per request, user, or job. If there are many dynamic queues, limit the list of instrumented queues or group them into operationally meaningful categories.

Name metrics after the measured quantity and use clear units. For example, `jobs.queue.depth` is the number of waiting jobs; `jobs.completed` is total completed jobs. Never use the same name for two quantities with different semantics.

## 10. Testing a Binder in Java

You can test a binder with `SimpleMeterRegistry` without running a Spring context:

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

import static org.assertj.core.api.Assertions.assertThat;

class JobQueueMeterBinderTest {

    @Test
    void bindsQueueGaugeAndCompletedFunctionCounter() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        BlockingQueue<Job> queue = new LinkedBlockingQueue<>();
        AtomicLong completedJobs = new AtomicLong(5);

        queue.add(new Job());
        queue.add(new Job());

        new JobQueueMeterBinder(queue, completedJobs).bindTo(registry);

        Gauge depth = registry.find("jobs.queue.depth")
            .tag("queue", "email")
            .gauge();
        FunctionCounter completed = registry.find("jobs.completed")
            .tag("queue", "email")
            .functionCounter();

        assertThat(depth).isNotNull();
        assertThat(depth.value()).isEqualTo(2.0);
        assertThat(completed).isNotNull();
        assertThat(completed.count()).isEqualTo(5.0);

        queue.poll();
        completedJobs.incrementAndGet();

        assertThat(depth.value()).isEqualTo(1.0);
        assertThat(completed.count()).isEqualTo(6.0);

        registry.close();
    }
}
~~~

The test verifies that the binder registers the meters with the right names/tags and that the meters read updated state. It also verifies that the FunctionCounter reads the cumulative counter without incrementing itself on scrape.

### Testing Registration in Spring Boot

For binder beans, include an integration test using a Spring application context to verify:

- The `MeterBinder` bean is created with the right dependencies.
- Meters appear in the Spring Boot-managed registry.
- Meters carry common tags and component-specific tags as configured.
- The scrape/export endpoint exposes the metrics when the corresponding registry is configured.
- No binder is manually bound a second time.

Unit tests with `SimpleMeterRegistry` test binder logic; integration tests verify Spring Boot's auto-configuration path and exporter.

## 11. Common Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Creating a new registry inside `bindTo()` | Metrics do not reach the registry exported by the application | Use the registry passed in |
| Declaring a binder bean and calling `bindTo()` manually again | Duplicate registration and hard-to-trace configuration | Let Spring Boot auto-bind the bean |
| Creating a temporary Gauge source inside `bindTo()` | Source may be reclaimed by the garbage collector | Keep the state source in a field or bean |
| Resetting a counter on bind | Loss of cumulative business state | Never mutate state inside `bindTo()` |
| Using dynamic tags like job ID | Cardinality grows rapidly | Use a finite set of values |
| Supplier performs I/O | Slow scrapes and extra load | Read in-memory state |
| Testing only the binder without checking the endpoint | May miss auto-configuration/export issues | Add integration tests |

## 12. Process for Choosing a Registration Approach

When integrating metrics for a component:

1. Identify the state source and the meters matching the semantics.
2. Encapsulate registration into a class implementing `MeterBinder`.
3. Hold a reference to a data source with an appropriate lifecycle.
4. In plain Java, create the registry and call `bindTo(registry)` during initialization.
5. In Spring Boot, declare the binder via `@Bean` so auto-configuration binds it to the registry.
6. Use `MeterRegistryCustomizer` for common tags and registry configuration.
7. Keep names, tags, and units stable; control cardinality.
8. Test with `SimpleMeterRegistry` and verify auto-binding/export via integration tests.
9. Let the registry owner manage shutdown; the binder does not close the registry itself.

`MeterBinder` separates metrics registration logic from business code and can be reused across multiple registries. In plain Java, the application controls when `bindTo()` is called. In Spring Boot, `MeterBinder` beans are automatically bound by the metrics management mechanism. Choosing the right registration method, keeping state sources safe, and verifying the export path ensures instrumentation works consistently throughout the application lifecycle.
