# Initializing SimpleMeterRegistry in a Standalone Java Program

Micrometer provides a unified measurement API for Java applications. You can create a `Counter`, `Gauge`, `Timer`, or `DistributionSummary` without coupling business code to a specific monitoring system. When you want to experiment with that API in a standalone Java program, `SimpleMeterRegistry` is a lightweight starting point: it keeps meters and measured values right inside the process's memory.

This lesson walks through adding the Micrometer Core library, creating a `SimpleMeterRegistry` in `main`, registering and updating meters, and reading back the recorded values. The example does not require Spring Boot, Actuator, Prometheus, or a metrics server. It is a convenient way to learn the meter model, prototype instrumentation, and test measurement logic before integrating an export registry.

## Expected Outcomes

After completing this lesson, you will be able to:

- Add the `micrometer-core` dependency to a Java project.
- Instantiate `SimpleMeterRegistry` directly in a program.
- Create and update `Counter`, `Gauge`, `Timer`, and `DistributionSummary`.
- Read measured values using the Micrometer API and iterate over `Measurement` instances.
- Explain the limitations of an in-memory registry and know when another registry is needed.

## Where Does `SimpleMeterRegistry` Fit in the Architecture?

Micrometer separates recording measurements from how data is delivered to a receiving system. The application calls the common API on `MeterRegistry`; a concrete registry decides how to store or export measurements.

~~~mermaid
flowchart LR
    A[Java Program] --> B[Micrometer API]
    B --> C[SimpleMeterRegistry]
    C --> D[In-Memory Meters and Measurements]
    D --> E[Read Values via Java API]
~~~

`SimpleMeterRegistry` is a simple implementation of `MeterRegistry`. When the program calls `counter.increment()` or `timer.record(...)`, the registry updates the state of the corresponding meter. The program can access the meter again and read its value within the same process.

Keep in mind that `SimpleMeterRegistry` is not a metrics exporter. It does not open an HTTP endpoint for Prometheus scraping, nor does it push data to a collector. Data lives in application memory; when the process exits, that data is no longer retained. Therefore, this registry is well suited for standalone examples, local experiments, and certain unit tests. When you need to observe an application running in a real environment, choose a registry that integrates with your metrics ingestion system.

## Adding Micrometer Core to the Project

`SimpleMeterRegistry` belongs to the `micrometer-core` library. A standalone Java program only needs this dependency to use the core API; there is no need to pull Spring Boot into the project.

### With Gradle

In `build.gradle.kts`, declare the application plugin, repository, and dependency. Put the Micrometer version in `gradle.properties` for easy management:

~~~properties
micrometerVersion=REPLACE_WITH_COMPATIBLE_MICROMETER_VERSION
~~~

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

val micrometerVersion = providers.gradleProperty("micrometerVersion").get()

dependencies {
    implementation("io.micrometer:micrometer-core:$micrometerVersion")
}

application {
    mainClass.set("example.MetricsDemo")
}
~~~

Replace the placeholder value with a Micrometer version compatible with your JDK and project dependency management conventions. If the project already uses a BOM that manages Micrometer versions, follow the version provided by that BOM instead of declaring an independent version.

Place the source code at `src/main/java/example/MetricsDemo.java`, then run:

~~~bash
./gradlew run
~~~

On Windows, you can use `gradlew.bat run`.

### With Maven

Add the following dependency to the `dependencies` section in `pom.xml`:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-core</artifactId>
    <version>REPLACE_WITH_COMPATIBLE_MICROMETER_VERSION</version>
</dependency>
~~~

Replace `REPLACE_WITH_COMPATIBLE_MICROMETER_VERSION` with a version matching your JDK and project dependency management. If the version is already managed via a BOM, you can omit the `version` tag on the dependency and import the corresponding BOM in `dependencyManagement`.

After declaring the dependency, sync or rebuild the project so your IDE and compiler recognize the Micrometer classes.

## Initializing the Registry and Registering Meters

The `SimpleMeterRegistry` class resides in the `io.micrometer.core.instrument.simple` package. You can instantiate it directly:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
~~~

The `registry` variable is where meters are registered and looked up. For example, create a counter by sales channel:

~~~java
Counter webOrders = registry.counter(
    "orders.created",
    "channel", "web"
);
~~~

The meter name is `orders.created`; the tag pair `channel=web` adds an analytical dimension for order counts. To increment the count, call:

~~~java
webOrders.increment();
webOrders.increment(2);
~~~

Micrometer identifies meters by their name and tag set. Calling `registry.counter("orders.created", "channel", "web")` again finds and reuses the same meter. Changing the tag to `channel=store` registers a different meter ID. Therefore, choose tags with a small, stable, meaningful set of values; never use user IDs, order IDs, or request IDs as tags because they can create very high cardinality.

## Complete Program

The example below creates the four meter types commonly seen in application instrumentation. The program records order counts, pending task counts, processing duration, and payload sizes. It then reads values directly and iterates through the measurements held by the registry.

~~~java
package example;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.Measurement;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class MetricsDemo {

    public static void main(String[] args) {
        MeterRegistry registry = new SimpleMeterRegistry();

        try {
            // 1. Counter: count the number of orders created.
            Counter orders = registry.counter(
                "orders.created",
                "channel", "web"
            );
            orders.increment();
            orders.increment(2);

            // 2. Gauge: observe the number of pending tasks at read time.
            AtomicInteger queueSize = new AtomicInteger(4);
            Gauge queueGauge = Gauge.builder(
                    "worker.queue.size",
                    queueSize,
                    AtomicInteger::get
                )
                .description("Number of tasks waiting to be processed")
                .register(registry);

            queueSize.set(2);

            // 3. Timer: measure the duration of an operation.
            Timer processingTimer = Timer.builder("checkout.processing")
                .description("Checkout processing time")
                .tag("operation", "authorize")
                .register(registry);

            processingTimer.record(MetricsDemo::simulateWork);

            // 4. DistributionSummary: measure payload size distribution.
            DistributionSummary payloadSize = DistributionSummary
                .builder("message.payload.size")
                .baseUnit("bytes")
                .register(registry);

            payloadSize.record(512);
            payloadSize.record(1024);
            payloadSize.record(2048);

            // Read each meter through its specialized API.
            System.out.println("Orders: " + orders.count());
            System.out.println("Queue size: " + queueGauge.value());
            System.out.println("Timer count: " + processingTimer.count());
            System.out.println(
                "Timer total (ms): "
                    + processingTimer.totalTime(TimeUnit.MILLISECONDS)
            );
            System.out.println("Payload count: " + payloadSize.count());
            System.out.println("Payload total: " + payloadSize.totalAmount());

            // Iterate over all meters and their measurements.
            for (Meter meter : registry.getMeters()) {
                System.out.println("Meter ID: " + meter.getId());

                for (Measurement measurement : meter.measure()) {
                    System.out.printf(
                        "  %s = %.2f%n",
                        measurement.getStatistic(),
                        measurement.getValue()
                    );
                }
            }
        } finally {
            registry.close();
        }
    }

    private static void simulateWork() {
        try {
            Thread.sleep(30);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Simulated operation was interrupted",
                exception
            );
        }
    }
}
~~~

The exact processing duration varies depending on the machine running the program. The counts in the example are predictable: the counter has value `3`, the gauge returns `2`, the timer has a count of `1`, and the summary has a count of `3` with a total amount of `3584`.

The order of meters when iterating `registry.getMeters()` should not be assumed to be fixed. Rely on `Meter.Id` or the name and tags to identify meters.

## Understanding Each Meter Type in the Example

| Meter | How to Record | Commonly Read Values |
|---|---|---|
| `Counter` | `increment()` or `increment(n)` | `count()` |
| `Gauge` | Reads an object or current state | `value()` |
| `Timer` | `record(...)` or `record(amount, unit)` | `count()`, `totalTime(unit)` |
| `DistributionSummary` | `record(value)` | `count()`, `totalAmount()` |

### Counter: Counting Cumulative Events

`Counter` fits monotonically increasing events such as orders created, emails sent, or tasks completed. Each time the event happens, call `increment()`. You can add multiple units at once with `increment(amount)` using a non-negative amount.

The counter in the example has the tag `channel=web`. If you need to count in-store orders, register a counter with the same name and the tag `channel=store`. When querying or exporting data, those two tag sets are distinguished as two separate meter IDs.

Do not use a counter to represent a value that can go both up and down, such as the current number of active connections. That case calls for a `Gauge`.

### Gauge: Observing Current Values

`Gauge` reads a value from an object you provide. In the example, `AtomicInteger` holds the number of pending tasks. When `queueSize.set(2)` is called, the next read through the gauge reflects the new value.

Keep a strong reference to the observed object for as long as you need to measure it. Micrometer uses weak references to observed objects so the registry does not inadvertently retain application object lifecycles. If the object is no longer referenced elsewhere, it may be collected by the garbage collector and the gauge can no longer read a useful value.

A gauge represents the state at read time. It does not capture every intermediate change. If you need to count how many times an event happens, use a counter.

### Timer: Measuring Duration and Execution Count

`Timer` records the duration of an operation and the number of times it executes. `record(Runnable)` executes the block of code and records how long it took. In the example, `simulateWork` sleeps for roughly 30 milliseconds to create an operation with an observable duration.

`count()` returns the number of recorded executions. `totalTime(TimeUnit.MILLISECONDS)` returns the total recorded duration in the requested unit. Timers are suitable for request processing time, database queries, or external service calls.

Measure only the exact scope of work you want to observe. Including application startup time inside an order-processing timer would prevent the measurement from reflecting true business latency.

### DistributionSummary: Measuring Numeric Value Distributions

`DistributionSummary` records numeric values such as payload size, number of records in a batch, or data volume. Each time a new value arrives, call `record(value)`. In the example, the summary records three payloads of 512, 1024, and 2048 bytes.

`count()` gives the number of recorded values; `totalAmount()` returns their sum. When you need to track distributions, you can configure histograms or percentiles depending on the capabilities of the registry in use. This example only demonstrates initializing and reading basic measurements from `SimpleMeterRegistry`.

## Reading Measurements and Meter IDs

Meters have specialized read APIs, such as `Counter.count()` or `Timer.totalTime(...)`. In addition, `Meter.measure()` provides the `Measurement` objects that a meter exposes. Each measurement consists of a statistic type and a value.

In the program's loop, `meter.getId()` inspects the meter's identity, including its name and tags; `meter.measure()` inspects the available statistics. This is a helpful way to explore meters when writing examples or debugging instrumentation. The exact set of measurements depends on the meter type and configuration.

Do not assume every meter always has exactly one measurement. A timer can provide count, total time, and additional distribution statistics. This is also why a single meter in the application does not necessarily map to a single time series when exported to a monitoring backend.

## Closing the Registry and Program Lifecycle

When finished, call `registry.close()` to close the registry. In a small example this may seem unnecessary, yet it makes the resource lifecycle explicit and maintains a consistent pattern for when you later replace the simple registry with an implementation that holds resources or background tasks to release.

In the example, `try/finally` ensures the registry closes even if recording or reading measurements throws an exception. If an application uses a registry that lives for the entire process lifetime, manage it at the appropriate scope and close it during application shutdown.

## Troubleshooting Common Issues

| Symptom | Common Cause | How to Check |
|---|---|---|
| Cannot import `SimpleMeterRegistry` | Missing `micrometer-core` or IDE has not synced dependencies | Check dependencies and rebuild |
| Counter stays at `0` | `increment()` was not called or reading a meter with different tags | Check the name and all tags used at registration |
| Two counters with the same name have different counts | Different tag sets create different meter IDs | Print `meter.getId()` to inspect tags |
| Gauge returns unexpected values | Observing the wrong object or object is no longer strongly referenced | Keep the object alive and verify the reader function |
| Timer count is `0` | Code block was not recorded or reading a timer with different tags | Check `record(...)` calls and meter ID |
| No metrics visible in Prometheus | `SimpleMeterRegistry` provides no scrape endpoint or exporter | Configure Prometheus registry or an export registry |

If the program does not compile, check the `io.micrometer:micrometer-core` dependency, library compatibility with your JDK, and the imports in the example. If the program runs but numbers look wrong, inspect the meter ID, name, and tag set before looking at any backend.

## When to Switch to Another Registry?

`SimpleMeterRegistry` is well suited for learning and testing because it requires no external services. When requirements change, choose a registry according to how your system ingests data:

- Use `PrometheusMeterRegistry` when Prometheus will scrape your application's metrics endpoint.
- Use the OTLP registry when sending metrics via OpenTelemetry Protocol to a collector or compatible endpoint.
- Use a monitoring vendor's registry if your organization standardizes on a specific backend.
- Use `CompositeMeterRegistry` when you need to emit the same instrumentation to multiple registries.

Even when switching registries, most code creating `Counter`, `Gauge`, `Timer`, and `DistributionSummary` continues to use the common Micrometer API. This is a key benefit of instrumenting through `MeterRegistry`: business code does not need to depend directly on export protocols.

## Key Takeaways

- Add `io.micrometer:micrometer-core` to use Micrometer in a standalone Java program.
- Create `new SimpleMeterRegistry()` for an in-memory registry.
- Use `Counter`, `Gauge`, `Timer`, and `DistributionSummary` according to the semantics of the quantity being measured.
- Use stable names and tags to distinguish meters; avoid high-cardinality tags.
- Read measurements via specialized APIs or `Meter.measure()`.
- Close the registry at the end of its usage lifecycle.
- Switch to an export registry when metrics need to be sent to a monitoring system.

A standalone Java program with `SimpleMeterRegistry` lets you verify instrumentation right where measurements are produced. Once you understand how to register, update, and read meters, you can keep most of your measurement code intact and swap in a registry suitable for your deployment environment later.
