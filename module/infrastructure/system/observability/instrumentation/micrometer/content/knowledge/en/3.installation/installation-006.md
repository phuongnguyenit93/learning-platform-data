# Registering and Reading Back Your First Counter or Timer

To start measuring a Java application with Micrometer, create a `MeterRegistry`, register meters with meaningful names and tags, record a few events, and then read back the values. A `Counter` counts cumulative events; a `Timer` measures the duration of an operation while also recording how many times it was measured.

This lesson walks through two ways to run: using `SimpleMeterRegistry` to try Micrometer standalone, and injecting the `MeterRegistry` auto-configured by Spring Boot inside an application. After completing it, you will be able to verify that a meter has been registered, understand how to look up a meter by name and tags, and know why values in a test registry do not automatically show up in a monitoring system.

## 1. Choosing an Integration Approach and Adding Dependencies

Micrometer Core provides common APIs such as `MeterRegistry`, `Counter`, and `Timer`. To use those APIs, the project needs the `micrometer-core` dependency. If the application uses Spring Boot, the Actuator starter integrates Micrometer and configures a registry matching the exporter dependencies present in the application.

With Spring Boot and Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

With Spring Boot and Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

These examples assume the project already uses the Spring Boot parent, plugin, or BOM to manage dependency versions. Let Spring Boot manage the Micrometer version compatible with the Boot version in use; avoid manually mixing Micrometer versions from different release lines without intent.

If a Java project does not use Spring Boot, only Micrometer Core is needed. Gradle declaration example when the project manages versions via a version catalog or dependency constraints:

```kotlin
dependencies {
    implementation("io.micrometer:micrometer-core:<micrometer-version>")
}
```

Replace `<micrometer-version>` with the version chosen and centrally managed in the project. With Maven, the corresponding dependency is `io.micrometer:micrometer-core`, with the version declared in the `version` tag or managed by a BOM. After syncing dependencies, the IDE should recognize the `io.micrometer.core.instrument` packages.

## 2. Creating a Simple Registry for Experimentation

`MeterRegistry` is the entry point for registering and accessing meters. In a real application, the registry is typically auto-configured by Spring Boot or connected to a backend. When trying out the API in a small program or test, `SimpleMeterRegistry` is convenient because it stores metrics in process memory.

The example below registers a counter for created orders and a timer for checkout operations:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class FirstMeterExample {
    public static void main(String[] args) {
        MeterRegistry registry = new SimpleMeterRegistry();

        Counter ordersCreated = registry.counter(
                "demo.orders.created",
                "channel", "web");

        ordersCreated.increment();
        ordersCreated.increment(2.0);

        Timer checkoutDuration = registry.timer(
                "demo.checkout.duration",
                "result", "success");

        checkoutDuration.record(() -> {
            // Replace this illustrative work with the business operation to measure.
            for (int i = 0; i < 100_000; i++) {
                Math.sqrt(i);
            }
        });

        Counter counterReadBack = registry.find("demo.orders.created")
                .tag("channel", "web")
                .counter();

        Timer timerReadBack = registry.find("demo.checkout.duration")
                .tag("result", "success")
                .timer();

        if (counterReadBack == null || timerReadBack == null) {
            throw new IllegalStateException("Registered meter was not found");
        }

        System.out.println("Orders created = " + counterReadBack.count());
        System.out.println("Checkout count = " + timerReadBack.count());
        System.out.println("Checkout total ms = "
                + timerReadBack.totalTime(TimeUnit.MILLISECONDS));

        registry.close();
    }
}
```

This program illustrates the API; the loop only creates an operation with measurable duration for the timer to record. In a real application, pass the business call you want to measure into `record(...)`, such as payment processing or calling another service. Do not use the duration of the illustrative loop to evaluate system performance.

The counter output in this example is `3.0`, because the meter is incremented once and then incremented by two. `Checkout count` is `1`, because the timer recorded one execution. `Checkout total ms` depends on machine runtime, so there is no fixed number to expect.

## 3. Registering and Reading Back a Counter

`Counter` represents how many times an event has occurred. Each time the event completes, call `increment()`; if a single operation represents multiple events, you can call `increment(amount)` with a non-negative increment.

```java
Counter completed = registry.counter(
        "orders.completed",
        "channel", "mobile");

completed.increment();
completed.increment(3.0);

double total = completed.count();
```

`registry.counter(name, tags...)` both looks up a meter with that identity and registers it if it does not yet exist. A meter's identity is formed from its name and tag set. Calling it again with the same name and tag pairs accesses the same meter in the registry; changing a tag value creates a distinct meter series.

You can read the meter back using the registry's search API:

```java
Counter readBack = registry.find("orders.completed")
        .tag("channel", "mobile")
        .counter();

if (readBack != null) {
    System.out.println(readBack.count());
}
```

`find(...)` is useful when looking up an existing meter. If no meter matches the supplied name and tags, `counter()` returns `null`; therefore, check the result before using it. When you already hold the `Counter` reference from registration, reading `count()` directly is usually simpler.

A counter is a cumulative measurement that only increases during the meter's lifetime. Do not use a counter to represent the number of items currently in a queue or the number of open connections, as those quantities can rise and fall. Use a `Gauge` for current state. Requests per second is also not a value the application should compute and write into a counter; the backend can derive the rate of increase from a counter over a time window.

## 4. Registering and Reading Back a Timer

`Timer` measures the duration of an operation. When recording an execution, a timer accumulates the execution count (`count`) and total elapsed time (`totalTime`). Depending on the registry and distribution configuration, a timer can also export histograms or percentiles.

Register a timer by name and tags:

```java
Timer checkoutTimer = registry.timer(
        "checkout.duration",
        "result", "success");
```

Call `record(Runnable)` to measure the execution time of a block of code:

```java
checkoutTimer.record(() -> paymentService.charge(order));
```

The timer measures the full elapsed time from start until the block finishes. Recording still occurs if the block throws an exception; if you need to distinguish outcomes, use a tag with a finite set of values and pick the right value once the outcome is known. For logic that needs to choose tags after the operation finishes, `Timer.Sample` lets you start measuring first and stop on the corresponding timer later:

```java
Timer.Sample sample = Timer.start(registry);
String result = "success";

try {
    paymentService.charge(order);
} catch (RuntimeException exception) {
    result = "failure";
    throw exception;
} finally {
    sample.stop(registry.timer("checkout.duration", "result", result));
}
```

Read back the timer using the same name and tags used during registration:

```java
Timer readBack = registry.find("checkout.duration")
        .tag("result", "success")
        .timer();

if (readBack != null) {
    long executions = readBack.count();
    double totalMilliseconds = readBack.totalTime(TimeUnit.MILLISECONDS);
    System.out.println("Executions = " + executions);
    System.out.println("Total ms = " + totalMilliseconds);
}
```

`count()` is the number of recorded executions; `totalTime(unit)` is the total duration across all recordings, converted to the requested unit. This is cumulative total time, not the duration of the most recent call. If you need an in-process average duration, divide total time by count when `count()` is greater than zero. When aggregating across multiple instances, let the backend sum total time and counts before dividing to obtain a weighted average.

Having `duration` or `seconds` in a `Timer` name does not by itself dictate the storage unit. Micrometer handles time units through its API and registries; when reading, always specify the unit explicitly, such as `TimeUnit.MILLISECONDS` or `TimeUnit.SECONDS`.

## 5. Using the MeterRegistry Provided by Spring Boot

When an application includes `spring-boot-starter-actuator` and an appropriate registry configuration, Spring Boot auto-configures a `MeterRegistry` for beans to use. Inject the registry via constructor. This ensures meters are registered in the same registry used by Actuator and exporters.

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final MeterRegistry registry;

    public CheckoutMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void orderCompleted(String channel) {
        registry.counter("orders.completed", "channel", channel)
                .increment();
    }

    public void measureCheckout(Runnable checkout) {
        registry.timer("checkout.duration")
                .record(checkout);
    }
}
```

Business services can call `orderCompleted(...)` after an order finishes and wrap the operation to be measured with `measureCheckout(...)`. Values of `channel` should belong to a finite predefined set, such as `web`, `mobile`, or `partner`. Do not put `orderId`, email, user ID, tokens, or full URLs into tags.

Do not instantiate `new SimpleMeterRegistry()` inside a Spring Boot application bean to record operational metrics. That registry only keeps isolated data in its own memory; Actuator and exporters will not automatically see meters recorded into a standalone registry. `SimpleMeterRegistry` is meant for small examples and isolated tests.

## 6. Reading Meters Through Spring Boot Actuator

To inspect meters from an HTTP endpoint, enable exposure for the `metrics` endpoint. In `application.properties`:

```properties
management.endpoints.web.exposure.include=health,metrics
```

After the application starts and at least one measurement has been recorded, you can call:

```text
GET /actuator/metrics/orders.completed
GET /actuator/metrics/orders.completed?tag=channel:web
GET /actuator/metrics/checkout.duration
```

The metrics endpoint returns the measurements provided by the registry. For a counter, look for the `COUNT` measurement; for a timer, `COUNT` and `TOTAL_TIME` are usually present depending on the registry. Querying with the tag parameter filters to the exact registered meter series. The metric name in this endpoint is the Micrometer meter name; the name exported to a backend may be normalized according to the registry's naming conventions.

If the endpoint returns 404, verify that Actuator is added, the `metrics` endpoint is exposed, whether the application uses a separate management port or base path, and whether the meter has been recorded yet. If the application uses Spring Security, ensure endpoint access conforms to the environment's security policy. Expose monitoring endpoints only on controlled networks; do not open them publicly just for testing.

Actuator endpoints are helpful for verifying meters within the application. To send data to a monitoring system, the project also needs the registry/exporter matching the backend, such as the Prometheus or OTLP registry. Simply adding `micrometer-core` or using `SimpleMeterRegistry` does not create a scrape endpoint or push data externally.

## 7. Quick Verification with a Small Test

With `SimpleMeterRegistry`, you can verify measurements directly in a unit test without running Spring Boot or an external backend:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

registry.counter("test.jobs.completed", "queue", "email")
        .increment(2.0);

Timer timer = registry.timer("test.job.duration", "queue", "email");
timer.record(() -> runJob());

Counter counter = registry.find("test.jobs.completed")
        .tag("queue", "email")
        .counter();
Timer recordedTimer = registry.find("test.job.duration")
        .tag("queue", "email")
        .timer();

assert counter != null && counter.count() == 2.0;
assert recordedTimer != null && recordedTimer.count() == 1;

registry.close();
```

This check illustrates what to verify: the counter increments by the expected amount, the timer records the expected execution count, and the registry retrieves the meters using the exact name and tags. In real tests, replace `runJob()` with a fixture call or suitable simulated operation; use assertions from your project's testing framework instead of Java `assert` if you want checks enforced on every test run.

When running Spring Boot integration tests, perform a business invocation and then read `/actuator/metrics/...` or the exporter endpoint. Testing through `SimpleMeterRegistry` only verifies in-process instrumentation; it does not verify networking, scraping, authentication, metric name conversion, or backend queries.

## 8. Common Errors When Registering and Reading Meters

| Symptom | Common Cause | How to Check |
|---|---|---|
| `registry.find(...).counter()` returns `null` | Wrong meter name, missing tag, or tag value differs from registration | Match exact name and every tag pair; confirm registration API ran earlier |
| Counter stays at 0 | Business flow has not executed or increment branch was skipped | Place increment where event truly completes and check conditional branches |
| Timer `count` is 0 | `record(...)` was not called or code block did not execute | Trace call flow and ensure operation is wrapped by the timer |
| Actuator does not show the meter | Using a standalone registry, missing Actuator, or endpoint not exposed | Inject the Spring Boot-configured registry and check endpoint configuration |
| Too many time series | Tag receives nearly unbounded values | Replace IDs or free-form data with finite value groups |
| No data visible in backend | Missing registry/exporter or backend not scraping/ingesting | Check exporter dependency, scrape endpoint, target config, and connection logs |

A meter is identified by its name and tags. Adding `result=success` to the same meter name creates a separate series from `result=failure`. Therefore, when reading back, use the exact tags the code used when registering. Standardize meter names and tags across components so dashboards and queries can rely on a predictable data structure.

## Completion Checklist

- [ ] Project declares `micrometer-core` or `spring-boot-starter-actuator` suited to the integration style.
- [ ] A `MeterRegistry` is explicitly created for standalone examples or injected by Spring Boot for applications.
- [ ] Counter increments when events complete and returns the expected value via `count()`.
- [ ] Timer wraps the exact operation to measure and returns count and total time when read back.
- [ ] Meter names and tags are consistent; tags use only finite values.
- [ ] Distinguished in-memory test registries from registries/exporters that deliver data to backends.

Once you have successfully registered and read back a `Counter` or `Timer`, you have completed the core measurement loop: choosing a quantity, recording at the right point, and verifying data in the registry. Next steps are configuring an exporter, checking exported metric formats, and building monitoring queries from those measurements.
