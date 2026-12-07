# Build a Java Program with Counter, Gauge, Timer, and SimpleMeterRegistry

This hands-on exercise builds a small Java program to measure order processing activity using Micrometer. The program uses `SimpleMeterRegistry` to store meters in memory, `Counter` to count successful and failed orders, `Gauge` to track the number of pending orders, and `Timer` to measure processing duration.

You will create a Maven project, run the program, read the recorded values, and write a test verifying the semantics of each meter. The exercise does not require Spring Boot or Prometheus; the goal is to understand the core API before adding metrics to a real application.

## 1. Objectives and Practice Scenario

Suppose a service receives orders into a queue and processes them one by one. We need to answer four questions:

1. How many orders have been processed successfully?
2. How many processing attempts failed?
3. How many orders are currently pending?
4. How long does each processing attempt take?

Mapping to meters:

| Question | Meter | Meter name | How it is updated |
|---|---|---|---|
| Successful orders | Counter | `orders.created` | Incremented after successful processing |
| Failed orders | Counter | `orders.failed` | Incremented when processing throws an error |
| Pending orders count | Gauge | `orders.pending` | Reads the current value of `AtomicInteger` |
| Processing duration | Timer | `orders.processing` | Records a sample for each processing attempt |

In this exercise, the Timer records both successful and failed attempts because the sample is stopped in `finally`. `orders.created` is only incremented when the work completes successfully. Thus, the Timer count is the total number of finished attempts, while the created Counter is the number of successful outcomes.

## 2. Environment Setup and Project Creation

Requirements:

- JDK 17 or later.
- Maven 3.8 or later.
- A Java IDE or terminal.

Create the directory structure:

~~~text
micrometer-hands-on/
├── pom.xml
└── src/
    ├── main/java/dev/micrometer/workshop/
    │   ├── OrderMetrics.java
    │   └── OrderMetricsDemo.java
    └── test/java/dev/micrometer/workshop/
        └── OrderMetricsTest.java
~~~

Create the `pom.xml` file with Micrometer Core, JUnit Jupiter, and the plugin to run the program:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.micrometer</groupId>
    <artifactId>micrometer-hands-on</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <micrometer.version>1.15.4</micrometer.version>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-core</artifactId>
            <version>${micrometer.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <mainClass>dev.micrometer.workshop.OrderMetricsDemo</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The example pins Micrometer Core at version `1.15.4` so the project is reproducible. If the project is managed by a Spring Boot BOM or another dependency platform, use the Micrometer version managed by that BOM instead of declaring an incompatible version yourself.

## 3. Create the OrderMetrics Class

The `OrderMetrics` class is responsible for registering meters and updating them. The registry is passed in from outside via the constructor so this class does not create its own registry.

~~~java
package dev.micrometer.workshop;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.atomic.AtomicInteger;

public final class OrderMetrics {
    private final MeterRegistry registry;
    private final AtomicInteger pendingOrders = new AtomicInteger();
    private final Counter created;
    private final Counter failed;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;

        this.created = Counter.builder("orders.created")
            .description("Number of successfully processed orders")
            .register(registry);

        this.failed = Counter.builder("orders.failed")
            .description("Number of failed order processing attempts")
            .register(registry);

        Gauge.builder(
                "orders.pending",
                pendingOrders,
                AtomicInteger::get
            )
            .description("Number of orders currently pending processing")
            .register(registry);

        this.processing = Timer.builder("orders.processing")
            .description("Time spent processing an order")
            .register(registry);
    }

    public void enqueue() {
        pendingOrders.incrementAndGet();
    }

    public void processNext(Runnable operation) {
        int pendingBefore = pendingOrders.getAndUpdate(
            current -> current > 0 ? current - 1 : current
        );

        if (pendingBefore == 0) {
            throw new IllegalStateException("No pending orders");
        }

        Timer.Sample sample = Timer.start(registry);
        try {
            operation.run();
            created.increment();
        } catch (RuntimeException error) {
            failed.increment();
            throw error;
        } finally {
            sample.stop(processing);
        }
    }
}
~~~

Key points to note:

- `Counter.builder(...).register(registry)` registers the meter once in the constructor. Subsequent processing calls only invoke `increment()`.
- `AtomicInteger` is the data source for the Gauge. Keep it in a field so the object stays alive throughout the meter's lifecycle; some Gauges hold a weak reference to the observed object.
- `Gauge` reads the current value when the registry takes a snapshot or scrapes. It does not accumulate updates like a Counter.
- `Timer.Sample` starts measuring before the operation and stops in `finally`, so the duration is still recorded when the operation throws an exception.
- `getAndUpdate()` decrements the pending order count atomically and prevents the value from dropping below 0.

## 4. Create the Demo Runner Program

Create `OrderMetricsDemo.java`. The program creates two pending orders, successfully processes one order, and simulates an error on the other.

~~~java
package dev.micrometer.workshop;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.Locale;
import java.util.concurrent.TimeUnit;

public final class OrderMetricsDemo {
    private OrderMetricsDemo() {
    }

    public static void main(String[] args) {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);

            metrics.enqueue();
            metrics.enqueue();
            printPending(registry, "After receiving two orders");

            metrics.processNext(OrderMetricsDemo::simulateWork);
            printPending(registry, "After processing the first order");

            try {
                metrics.processNext(() -> {
                    simulateWork();
                    throw new IllegalStateException("Simulated processing error");
                });
            } catch (IllegalStateException expected) {
                System.out.println("Recorded one failed processing attempt");
            }

            printPending(registry, "After processing the second order");
            printMetrics(registry);
        }
    }

    private static void simulateWork() {
        try {
            Thread.sleep(35);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Work was interrupted", interrupted);
        }
    }

    private static void printPending(
            SimpleMeterRegistry registry,
            String label) {
        double pending = registry.get("orders.pending")
            .gauge()
            .value();
        System.out.printf(Locale.ROOT, "%s: orders.pending = %.0f%n", label, pending);
    }

    private static void printMetrics(SimpleMeterRegistry registry) {
        Counter created = registry.get("orders.created").counter();
        Counter failed = registry.get("orders.failed").counter();
        Timer processing = registry.get("orders.processing").timer();

        System.out.println();
        System.out.println("--- Metrics summary ---");
        System.out.printf(Locale.ROOT, "orders.created = %.0f%n", created.count());
        System.out.printf(Locale.ROOT, "orders.failed = %.0f%n", failed.count());
        System.out.printf(Locale.ROOT, "orders.pending = %.0f%n",
            registry.get("orders.pending").gauge().value());
        System.out.printf(Locale.ROOT, "orders.processing.count = %d%n",
            processing.count());
        System.out.printf(Locale.ROOT, "orders.processing.total_ms = %.2f%n",
            processing.totalTime(TimeUnit.MILLISECONDS));
        System.out.printf(Locale.ROOT, "orders.processing.mean_ms = %.2f%n",
            processing.mean(TimeUnit.MILLISECONDS));
    }
}
~~~

`Thread.sleep()` only simulates time-consuming work so the Timer has easily observable values. In a real application, replace `simulateWork()` with a service call or the operation to measure; do not use sleep to measure production performance.

## 5. Run the Program and Read the Results

Open a terminal in the `micrometer-hands-on` directory and run:

~~~bash
mvn clean compile exec:java
~~~

The output will look like the following. Actual times vary depending on the machine running it, so the millisecond values are illustrative only:

~~~text
After receiving two orders: orders.pending = 2
After processing the first order: orders.pending = 1
Recorded one failed processing attempt
After processing the second order: orders.pending = 0

--- Metrics summary ---
orders.created = 1
orders.failed = 1
orders.pending = 0
orders.processing.count = 2
orders.processing.total_ms = 70.00
orders.processing.mean_ms = 35.00
~~~

Explanation of the results:

- `orders.created = 1`: only the first processing attempt succeeded.
- `orders.failed = 1`: the second processing attempt threw `IllegalStateException`.
- `orders.pending = 0`: both orders have been taken from the queue.
- `orders.processing.count = 2`: the Timer recorded both processing attempts because the sample is always stopped in `finally`.
- `orders.processing.total_ms` is the total duration of the two attempts; `mean_ms` is the average duration per sample.

`SimpleMeterRegistry` only keeps data in the process memory. It is suitable for examples, unit tests, and quick checks; it does not automatically export data to Prometheus or external monitoring systems.

## 6. Test the Semantics of Counter, Gauge, and Timer

Create `OrderMetricsTest.java` to verify behavior rather than just looking at console output:

~~~java
package dev.micrometer.workshop;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderMetricsTest {

    @Test
    void recordsSuccessFailureQueueAndDuration() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);
            metrics.enqueue();
            metrics.enqueue();

            Gauge pending = registry.get("orders.pending").gauge();
            assertEquals(2.0, pending.value(), 0.0);

            metrics.processNext(() -> {
                // Successful work; no need to sleep in unit tests.
            });

            assertEquals(1.0, pending.value(), 0.0);
            assertEquals(1.0,
                registry.get("orders.created").counter().count(), 0.0);

            assertThrows(IllegalStateException.class, () ->
                metrics.processNext(() -> {
                    throw new IllegalStateException("Test failure");
                })
            );

            assertEquals(0.0, pending.value(), 0.0);
            assertEquals(1.0,
                registry.get("orders.failed").counter().count(), 0.0);

            Timer processing = registry.get("orders.processing").timer();
            assertEquals(2L, processing.count());
        }
    }

    @Test
    void doesNotProcessWhenQueueIsEmpty() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);

            assertThrows(IllegalStateException.class,
                () -> metrics.processNext(() -> {}));

            Counter created = registry.get("orders.created").counter();
            assertEquals(0.0, created.count(), 0.0);
            assertEquals(0L,
                registry.get("orders.processing").timer().count());
        }
    }
}
~~~

Run the tests:

~~~bash
mvn test
~~~

The first test verifies that the Gauge changes with the queue, each Counter only increments in the right branch, and the Timer counts both success and failure. The second test verifies that when there are no pending orders, the operation is not executed and no meters increment.

## 7. Inspect Meters in SimpleMeterRegistry

After the program registers meters, they can be retrieved by name:

~~~java
Counter created = registry.get("orders.created").counter();
Gauge pending = registry.get("orders.pending").gauge();
Timer processing = registry.get("orders.processing").timer();

double successfulOrders = created.count();
double queuedOrders = pending.value();
long processingAttempts = processing.count();
double totalProcessingMs = processing.totalTime(TimeUnit.MILLISECONDS);
~~~

The registry also supports iterating over registered meters with `registry.getMeters()`. When debugging, inspect the actual meter names and tags before concluding a meter is not being recorded.

There is no need to recreate a meter when reading its value. Calling `registry.counter(...)` or builder/register repeatedly with the same identity typically returns the already-registered meter, yet registering meters in the constructor and holding references makes intent clear and avoids unnecessary lookups on the processing path.

## 8. Key Takeaways for Each Meter

**Counter** is suitable for monotonically increasing events such as orders created, errors occurred, or messages processed. Do not use a Counter to represent the current count in a queue because it does not decrease when work is removed.

**Gauge** represents a current value such as queue depth, active workers, or open connections. A Gauge does not accumulate history; the backend only observes values at scrape or export time. The data source must stay alive and be updated in a thread-safe manner.

**Timer** measures duration and also provides count and total time. Use a Timer instead of creating a separate Counter just to count invocations of the same operation. When measuring code with multiple exit paths, place `sample.stop(timer)` inside `finally` so no measurement is missed.

**SimpleMeterRegistry** is a simple in-memory registry. Each registry is an independent set of meters; two different registries do not share data automatically. Close the registry when finished in standalone applications or tests to release resources.

## 9. Extension Exercises

After the basic program runs correctly, make the following changes:

1. Add an `orders.cancelled` Counter and increment it only when an order is cancelled according to business rules.
2. Add a tag with a bounded set of values such as `channel=web` or `channel=mobile` to the created Counter. Do not use the order ID as a tag.
3. Enable percentile histograms for the Timer and observe how the number of meters/series changes in an appropriate registry.
4. Add an `orders.workers.active` Gauge backed by an `AtomicInteger` to track the number of actively processing workers.
5. Write a test verifying that the Gauge source remains referenced and changes after a worker starts/finishes.
6. Replace `SimpleMeterRegistry` with a registry suitable for your application's backend and learn how data is exported.

For each change, clearly document whether the metric measures an event or a state, where the value is updated, the unit of measurement, and the allowed tag values. Do not add tags whose values are nearly unique per request or entity.

## 10. Common Errors and Troubleshooting

| Symptom | Common cause | How to check |
|---|---|---|
| Counter is always 0 | Code branch never calls `increment()` or reading the wrong registry | Check the update location and the injected registry |
| Gauge returns 0 | Source has not been updated or Gauge is observing a different object | Check the `AtomicInteger` passed into the builder |
| Gauge stops reporting accurate values | Source object no longer has a strong reference | Keep the source in a field with a stable lifecycle |
| Timer count is less than attempts | Some branch did not call `stop()` | Place `sample.stop(timer)` in `finally` |
| Timer does not appear | Observation/sample not stopped or querying the wrong name | Check meter name and sample lifecycle |
| Number of meters grows continuously | Name or tag contains dynamic values | Standardize names and use bounded tags |
| Metrics not visible in Prometheus | Using SimpleMeterRegistry or exporter/scrape not configured | Simple registry only keeps data in memory |

## 11. Completion Checklist

- [ ] Project compiles with JDK 17 and Maven.
- [ ] Program creates a `SimpleMeterRegistry` and closes the registry after running.
- [ ] `orders.created` increments after successful processing.
- [ ] `orders.failed` increments when the operation throws an exception.
- [ ] `orders.pending` reflects the number of pending orders and never goes negative.
- [ ] `orders.processing` records both successful and failed attempts.
- [ ] Unit tests verify Counter, Gauge, and Timer have correct semantics.
- [ ] Meter names are stable and do not contain individual order IDs.
- [ ] Understand that SimpleMeterRegistry does not automatically export data to external systems.

Upon completing this exercise, you have a small program using Counter, Gauge, Timer, and SimpleMeterRegistry. This structure serves as the foundation for moving to a backend registry, adding histograms, integrating Spring Boot, and testing instrumentation in a real-world application.
