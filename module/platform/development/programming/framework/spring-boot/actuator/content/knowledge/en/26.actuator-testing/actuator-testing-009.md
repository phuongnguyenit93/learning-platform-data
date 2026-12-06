# Testing custom meters with SimpleMeterRegistry and clean isolation

Metrics are cumulative state. A test can pass in isolation yet fail in a suite if counters, timers, or gauges are shared with earlier tests. To test instrumentation reliably, control both meter recording behavior and the lifecycle of the registry and measured objects.

In the **Testing Actuator** chapter, this lesson uses `SimpleMeterRegistry` to test names, tags, counts, timings, and gauge values without booting Spring or shipping data to a backend. Examples use Micrometer APIs managed by Spring Boot 3.5 and JUnit Jupiter.

## 1. What is SimpleMeterRegistry good for?

`SimpleMeterRegistry` holds meter data in memory without exporting it to a monitoring system. It helps verify whether application code records measurements properly. See [Micrometer: Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html).

| Question | Does SimpleMeterRegistry fit? |
|---|---|
| Did the counter increment after an event? | Yes |
| Do timer count and total time match? | Yes |
| Do tags use the right bounded values? | Yes |
| Does the gauge read current state accurately? | Yes |
| Was a meter denied by a registry filter? | Yes, if the test installs that filter |
| Does the Prometheus endpoint export right names/buckets? | Needs matching registry and endpoint |
| Does OTLP send right headers/temporality? | Needs testing the corresponding exporter |
| Do dashboards/alerts compute properly? | Needs query or monitoring-system tests |
| Did Boot auto-configuration register binders? | Needs context/integration tests |

Do not use a passing counter check in `SimpleMeterRegistry` to conclude Prometheus scraped it or a Collector received OTLP.

## 2. Start from the instrumentation contract

Suppose an order processor has two measurements:

| Meter | Meaning |
|---|---|
| `orders.processing`, Timer | Counts and times every processing attempt, including failures |
| `orders.accepted`, Counter | Counts only successful processing attempts |
| `channel=web` | Normalized source category |

Because `Timer` already tracks count, there is no need for a separate `attempts` counter duplicating the exact count the timer records. The `accepted` counter here has distinct meaning: it increments only on business success.

Requirements to test:

1. Success increments `accepted` by one.
2. Failure does not increment `accepted`.
3. Both success and failure are recorded by the timer.
4. Business exceptions are not swallowed by instrumentation.
5. Names and tags match the contract.
6. New tests do not inherit totals from earlier tests.

These are application requirements, not re-testing every built-in Micrometer feature.

## 3. Dependencies

In a project using Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Micrometer core is brought in transitively via Actuator. In a library using Micrometer alone, declare core under the corresponding BOM rather than pulling in the whole Actuator starter.

Do not pin a different test version of Micrometer from the runtime version and assume behavior is identical.

## 4. Inject the registry so it can be isolated

File `OrderProcessor.java`:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;

public final class OrderProcessor {

    private final MeterRegistry registry;
    private final Runnable reserveInventory;
    private final Counter accepted;
    private final Timer processing;

    public OrderProcessor(
            MeterRegistry registry, Runnable reserveInventory) {
        this.registry = Objects.requireNonNull(registry);
        this.reserveInventory =
                Objects.requireNonNull(reserveInventory);
        this.accepted = Counter.builder("orders.accepted")
                .tag("channel", "web")
                .description("Number of successfully accepted orders")
                .register(registry);
        this.processing = Timer.builder("orders.processing")
                .tag("channel", "web")
                .description("Time spent processing an order")
                .register(registry);
    }

    public void process() {
        Timer.Sample sample = Timer.start(registry);
        try {
            reserveInventory.run();
            accepted.increment();
        }
        finally {
            sample.stop(processing);
        }
    }
}
```

`Runnable` is a simple boundary for the example. In a real project, it can be a business interface returning results. Do not use this callback to mask errors or spawn unintended background threads.

Key points:

- Registry is an explicit dependency.
- Each sample belongs to a single invocation.
- Timer stops in `finally`.
- `accepted` increments after the operation succeeds.
- `Timer.start(registry)` uses the exact registry's clock.

If calling `Timer.start()` without passing the registry, the sample can rely on the system clock. When tests use `MockClock`, mixing clocks breaks deterministic measurement control.

`Timer` reports count and total time; timing APIs require explicit units. See [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

## 5. One registry and one clock per test

Create the registry in `BeforeEach` and close it in `AfterEach`:

```java
@BeforeEach
void setUp() {
    clock = new MockClock();
    registry = new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
}

@AfterEach
void tearDown() {
    registry.close();
}
```

Do not use a static registry across the whole suite if you want clean initial counts.

A fresh registry with an old service instance is not enough either. If the service caches `Counter`/`Timer` fields from an earlier registry, reassigning a test's `registry` field does not replace meters held by that service. Recreate both the registry **and the subject under test**.

`MockClock` lets tests advance time deterministically without real sleeping. Micrometer's `add(Duration)` and clock methods are shown in [MockClock](https://raw.githubusercontent.com/micrometer-metrics/micrometer/1.15.x/micrometer-core/src/main/java/io/micrometer/core/instrument/MockClock.java).

## 6. Unit-testing counters and timers without sleep

File `OrderProcessorMetricsTest.java`:

```java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderProcessorMetricsTest {

    private MockClock clock;
    private SimpleMeterRegistry registry;

    @BeforeEach
    void setUp() {
        clock = new MockClock();
        registry = new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
    }

    @AfterEach
    void tearDown() {
        registry.close();
    }

    @Test
    void recordsSuccessfulOrderAndItsDuration() {
        OrderProcessor processor = new OrderProcessor(
                registry,
                () -> clock.add(Duration.ofMillis(120)));

        processor.process();

        Counter accepted = registry.get("orders.accepted")
                .tag("channel", "web")
                .counter();
        Timer processing = registry.get("orders.processing")
                .tag("channel", "web")
                .timer();

        assertAll(
                () -> assertEquals(1.0, accepted.count(), 0.0),
                () -> assertEquals(1L, processing.count()),
                () -> assertEquals(
                        120.0,
                        processing.totalTime(TimeUnit.MILLISECONDS),
                        0.000001)
        );
    }

    @Test
    void recordsFailedAttemptWithoutAcceptingOrder() {
        IllegalStateException failure =
                new IllegalStateException("inventory unavailable");
        OrderProcessor processor = new OrderProcessor(
                registry,
                () -> {
                    clock.add(Duration.ofMillis(35));
                    throw failure;
                });

        IllegalStateException thrown = assertThrows(
                IllegalStateException.class,
                processor::process);

        Counter accepted = registry.get("orders.accepted")
                .tag("channel", "web")
                .counter();
        Timer processing = registry.get("orders.processing")
                .tag("channel", "web")
                .timer();

        assertAll(
                () -> assertSame(failure, thrown),
                () -> assertEquals(0.0, accepted.count(), 0.0),
                () -> assertEquals(1L, processing.count()),
                () -> assertEquals(
                        35.0,
                        processing.totalTime(TimeUnit.MILLISECONDS),
                        0.000001)
        );
    }

    @Test
    void recordsEachSuccessfulOrderOnce() {
        OrderProcessor processor = new OrderProcessor(
                registry,
                () -> clock.add(Duration.ofMillis(25)));

        processor.process();
        processor.process();
        processor.process();

        Counter accepted = registry.get("orders.accepted")
                .tag("channel", "web")
                .counter();
        Timer processing = registry.get("orders.processing")
                .tag("channel", "web")
                .timer();

        assertAll(
                () -> assertEquals(3.0, accepted.count(), 0.0),
                () -> assertEquals(3L, processing.count()),
                () -> assertEquals(
                        75.0,
                        processing.totalTime(TimeUnit.MILLISECONDS),
                        0.000001)
        );
    }
}
```

This test suite catches real bugs:

- Incrementing the counter before the dependency succeeds.
- Omitting `finally`, thus failing to time failures.
- Recording a sample twice.
- Swallowing business exceptions.
- Changing meter names or tags wrongly.
- Using a clock unrelated to the registry under test.

It does not measure real performance of `reserveInventory`. Advancing `MockClock` by 120 ms simulates a known interval solely to verify instrumentation.

## 7. Querying meters without accidentally creating them

There is a difference between registering and searching:

```java
registry.counter("orders.accepted", "channel", "web");
```

The call above creates the meter if missing. If used inside assertions, a test can accidentally create a missing counter and still see a non-null object.

When proving instrumentation registered the meter:

```java
Counter counter = registry.get("orders.accepted")
        .tag("channel", "web")
        .counter();
```

`get(...)` (required search) fails if no matching meter exists. When absence is expected:

```java
Counter absent = registry.find("orders.unexpected").counter();
assertNull(absent);
```

The last snippet requires a static import of `assertNull` from JUnit.

When multiple tag sets exist, do not search by name alone and risk reading a different meter. Specify key dimensions and, where needed, check the count of matching meters.

Do not assert the total meter count of a large Spring registry against a constant just to test business instrumentation: JVM, HTTP, and dependency binders legitimately register meters. Filter by name/tag or use small unit-test registries.

## 8. Meter IDs and duplicate registration

Meters are keyed by identity. Re-registering the same name and tags typically returns the existing meter rather than creating a fresh zeroed counter.

Conceptual example:

```java
Counter first = registry.counter("demo.events", "outcome", "ok");
first.increment(5);

Counter second = registry.counter("demo.events", "outcome", "ok");
```

Do not expect `second.count()` to equal 0. Recreating a service against the same registry does not reset existing meters.

Look up Micrometer meters by original name, such as `orders.processing`. Prometheus exported names may normalize dots, add units, or append suffixes; `SimpleMeterRegistry` is not where all export naming rules are tested. See [Micrometer: Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html).

Descriptions should not be used as dimensions to “refresh” meters. Re-registering the same ID repeatedly is also not a mechanism to replace prior configuration.

## 9. Gauge tests must retain the target state object

A gauge observes current value rather than accumulating intermediate values. It typically holds a weak reference to the observed target; the application must retain an appropriate strong reference. See [Micrometer: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

Standalone test example:

```java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class QueueDepthMetricsTest {

    private SimpleMeterRegistry registry;
    private AtomicInteger depth;

    @BeforeEach
    void setUp() {
        registry = new SimpleMeterRegistry();
        depth = new AtomicInteger(0);
        Gauge.builder("orders.queue.depth", depth, AtomicInteger::get)
                .tag("queue", "incoming")
                .register(registry);
    }

    @AfterEach
    void tearDown() {
        registry.close();
    }

    @Test
    void readsCurrentQueueDepth() {
        Gauge gauge = registry.get("orders.queue.depth")
                .tag("queue", "incoming")
                .gauge();

        depth.set(7);
        assertEquals(7.0, gauge.value(), 0.0);

        depth.set(2);
        assertEquals(2.0, gauge.value(), 0.0);
    }
}
```

`depth` is a test field so the object stays strongly referenced throughout measurement. Do not call `System.gc` and wait arbitrary intervals trying to make unit tests “stable.”

Never register a gauge against an immutable `Integer` and reassign the variable to another `Integer`; the gauge may keep observing the original instance. Nor should you re-register the same ID expecting it to switch to tracking a new object.

## 10. clear, remove, and close are not the same thing

| Operation | Purpose | What not to assume |
|---|---|---|
| `remove(meter)` | Removes one meter from registry | Existing fields holding the old meter are replaced |
| `clear()` | Removes registered meters | Automatically recreates binders or resets external objects |
| `close()` | Ends registry lifecycle | Registry becomes a fresh clean registry for reuse |
| `new registry` | Creates a fresh meter space | Old services automatically switch to the new registry |

If you `clear()` and reuse a service holding an old `Counter` field, the service can keep updating a reference no longer present in the registry. Thus “clear before each test” is not always equivalent to “fresh registry and service before each test.”

Details on removal, clearing, and closing can be checked in [MeterRegistry](https://raw.githubusercontent.com/micrometer-metrics/micrometer/1.15.x/micrometer-core/src/main/java/io/micrometer/core/instrument/MeterRegistry.java).

The easiest-to-control pattern in unit tests is recreating both. Use `clear`/`remove` only when tests explicitly verify lifecycle or rely on deliberate re-registration.

Never call `counter.increment(-oldValue)` to reset. A counter is not a gauge, and decrementing breaks metric semantics.

## 11. Controlling state outside the registry

A fresh registry does not reset:

- Static `AtomicInteger` instances.
- Shared queues.
- Shared mock clocks.
- Scheduled tasks still running from an earlier test.
- Counters/Timers held inside old singletons.
- `Metrics.globalRegistry`.
- Threads recording metrics late after a test finished.

Proper lifecycle:

```text
Create fresh clock
  → create fresh registry
  → create fresh state and business objects
  → execute behavior
  → wait for measured work to genuinely finish
  → assert
  → stop test-created workers/tasks
  → close registry
```

Closing a registry does not stop application executors. Whichever test creates resources must manage their teardown.

For async work, do not assert immediately after submitting hoping the worker already ran. Use completion signals, futures, or bounded synchronization. Waiting for a completion event differs from sleeping a fixed duration.

## 12. Avoid global static registries in normal unit tests

Code calling `Metrics.counter(...)` uses the global registry rather than automatically picking up a registry variable created in a test.

If the class under test already injects `MeterRegistry`, do not call static `Metrics` in another branch. Otherwise tests may see only part of instrumentation.

For legacy code forced to use global:

1. Consider gradually refactoring to dependency injection.
2. Restrict tests touching global state.
3. Do not run those tests in parallel when they touch the same registry.
4. Remove only the child registry that test attached.
5. Never wipe the entire global registry in a multi-owner suite.

Child registry lifecycle example:

```java
SimpleMeterRegistry owned = new SimpleMeterRegistry();
Metrics.addRegistry(owned);
try {
    // Call legacy code and assert on owned.
}
finally {
    Metrics.removeRegistry(owned);
    owned.close();
}
```

The snippet needs matching imports and is not complete isolation for all static meters. Meter definitions or static references in legacy code can still persist across tests. Do not use `Metrics.globalRegistry.clear()` as a suite-wide default cleanup.

In Spring Boot, `management.metrics.use-global-registry=false` controls whether Boot adds auto-configured registries to the global composite. It does not rewrite static calls in application code to point at another registry. See [Spring Boot: metrics registries](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

## 13. When tests use a cached Spring context

Integration tests may reuse the same `MeterRegistry` across multiple methods. In that case lifetime counts do not necessarily start at 0.

When testing a single increment while owning the target meter set:

```java
double before = counter.count();

performOneControlledOperation();

assertEquals(before + 1.0, counter.count(), 0.0);
```

Delta assertions are useful yet bounded: if other requests or background tasks write to the exact same meter, expectations can still flake.

Pick one of these strategies:

- Isolate write sources and fixture state.
- Use dedicated registries for instrumentation unit tests.
- Use a dedicated context when goals need independent lifecycles.
- Relax to broader conditions only when that is genuinely the contract—never switch to `>=` just to hide unexplained noise.

Never add a random UUID tag to production metrics just to give tests clean counters. That distorts metric schemas and cardinality for testing convenience.

Nor should you clear Spring's registry before every method when binders or singletons already hold references to old meters.

## 14. Filters and common tags must be applied before registration

Directly instantiated `SimpleMeterRegistry` does not read Spring Boot's `application.yml`.

If you need to test a `MeterFilter` or registry customizer:

1. Create registry.
2. Install filter/common tags.
3. Instantiate service to register meters.
4. Execute behavior.
5. Inspect effective meters.

A deny filter may return a NOOP meter so application code runs normally while data is discarded. Hence “method threw no exception” does not prove the meter was accepted.

Filters renaming meters or tags also affect lookups and can cause identity collisions. Write assertions against the post-filter contract. See [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html).

If the goal is verifying Boot binds distribution properties or enablement flags, use a context test. Manually installing a filter in unit tests checks that filter, not real YAML binding.

## 15. Windowed statistics and histograms have their own bounds

Count and total time are straightforward to assert directly. Max and percentiles can depend on decaying window expiration, buffer settings, and registry implementation.

When testing those values:

- Specify relevant configuration.
- Use a controlled clock.
- Check before/after exact time boundaries.
- Do not assume `max` is the all-time maximum since process start.
- Do not treat percentiles as exact values across every algorithm.
- Distinguish in-memory structures from backend export formats.

`SimpleMeterRegistry` can hold some distribution data, yet does not prove Prometheus `_bucket` series or final OTLP payloads. For exporter contracts, use the corresponding registry/exporter in a separate test.

Constructors accepting `Clock` and cumulative/step implementations of `SimpleMeterRegistry` can be checked in [SimpleMeterRegistry](https://raw.githubusercontent.com/micrometer-metrics/micrometer/1.15.x/micrometer-core/src/main/java/io/micrometer/core/instrument/simple/SimpleMeterRegistry.java).

## 16. Common testing mistakes

| Mistake | Consequence |
|---|---|
| Static registry for all tests | Counts leak from previous tests |
| Static service holding old meters | New registry receives no data |
| Assertion calls `registry.counter` to look up | Silently creates the missing meter |
| Asserting meter is merely non-null | Misses wrong increment counts |
| Searching by name while ignoring tags | May read the wrong meter |
| Using `sleep` to test timers | Slow and dependent on CPU scheduling |
| `MockClock` differs from sample's clock | Duration is not deterministically controlled |
| Gauge loses strong reference | `NaN` or missing readings |
| Clearing registry while keeping old service | Meter references become stale |
| Negative counter increments to reset | Violates meter semantics |
| Testing only success paths | Misses timers failing to stop on error |
| Simple registry passes so assuming exporter passes | Oversteps scope of evidence |
| Closing registry while workers still run | Late writes and cross-test resource leaks |

When a test fails only in a suite, investigate lifecycle and write sources before adding sleeps or loosening assertions.

## 17. Running the examples and hands-on exercise

In a project containing the example classes, Maven wrapper on Windows:

```powershell
.\mvnw.cmd "-Dtest=OrderProcessorMetricsTest,QueueDepthMetricsTest" test
```

This is a guide to running the examples, not a claim the lesson executed code in this environment.

Practice:

1. Run tests with a fresh registry per method.
2. Intentionally switch to a static registry and observe order dependency or accumulated counts.
3. Restore independent lifecycles.
4. Move `accepted.increment` ahead of the dependency call and verify the failure test catches the bug.
5. Remove `finally` from the timer and observe the failure case.
6. Misspell `channel` or the meter name and observe required search failure.
7. Register a gauge against the proper mutable object and update values.
8. Add a deny filter in a separate test to distinguish NOOP from retained meters.
9. List parts needing dedicated exporter or Actuator endpoint tests.

Be able to explain:

- Why does creating a new service with an old registry fail to give clean counters?
- Why is `registry.counter` not always safe as a lookup in assertions?
- Why must `Timer.Sample` use the same clock?
- Why must gauges retain the source object?
- Why does `clear` not replace meter fields inside services?
- Why does closing a registry not automatically stop background tasks?
- Why can delta comparisons still flake when multiple sources update the same meter?
- What can `SimpleMeterRegistry` not prove about Prometheus or OTLP?

Effective meter testing controls write sources, clocks, meter identities, and state lifecycles. Small, isolated registries catch instrumentation bugs quickly; endpoint and exporter checks supply evidence for the metrics pipeline leaving to operations systems.