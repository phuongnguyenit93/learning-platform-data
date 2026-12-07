# Find and Fix a Case of Lost Gauge Data or a Tag Creating Too Many Meters

## Practice Objectives

This hands-on exercise simulates two common instrumentation bugs in Java applications using Micrometer:

- **Case A — Lost Gauge data:** A Gauge is registered with an object that only exists in a local variable. Micrometer holds a weak reference to the source object, so the object can be garbage collected and the Gauge can no longer read a value.
- **Case B — Abnormal cardinality growth:** A Counter attaches the order ID to a tag. Each order creates a distinct `Meter.Id`, causing the registry and backend to accumulate too many meters/time series.

The two cases are independent. Learners can choose one case based on the assigned symptom or complete both to practice diagnosis. Each case requires finding the cause in the code, fixing the instrumentation, and adding regression tests.

This lesson belongs to the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module: using Counter, Gauge, Timer, DistributionSummary, and controlled tags; integrating Spring Boot, exporting metrics to monitoring systems, and interpreting operational measurements.

## Expected Outcomes

After completing this exercise, you will be able to:

1. Distinguish abnormal Gauge values from a garbage-collected Gauge source.
2. Explain why Micrometer Gauges do not keep source objects alive forever.
3. Retain a strong reference to the source object with the proper lifecycle.
4. Identify tags with unique values that are creating new meters.
5. Measure meter count before and after running a workload.
6. Replace dynamic IDs with dimensions that have a bounded value set.
7. Use `SimpleMeterRegistry` to write reproduction and regression tests.
8. Verify results in the registry and endpoint/exporter.

## Environment Setup

Requirements:

- Java and a Spring Boot project with Micrometer.
- Actuator dependency and the registry in use, or just Micrometer core for unit tests.
- JUnit 5 and AssertJ.
- Basic knowledge of Counter, Gauge, MeterRegistry, tags, and weak references.

Example Gradle dependencies if the project does not have them yet:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

For standalone unit tests, use `SimpleMeterRegistry`. You do not need Prometheus or an OpenTelemetry Collector to reproduce both bugs in memory.

---

## Case A — Gauge Loses Data Because the Source Object Lacks a Strong Reference

### Symptom

The application exposes a Gauge for the number of active workers. After a while, the dashboard shows `NaN`, missing samples, or stale values that no longer update. The Gauge registration code still runs and the meter name still appears in the registry.

One way to reproduce the bug:

~~~java
public final class WorkerMetrics {

    private final MeterRegistry registry;

    public WorkerMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void registerPool(String poolName) {
        AtomicInteger activeWorkers = new AtomicInteger();

        Gauge.builder(
                "worker.active",
                activeWorkers,
                AtomicInteger::get
            )
            .tag("pool", poolName)
            .description("Number of active workers")
            .register(registry);
    }
}
~~~

### Investigation Tasks

Before fixing, answer these questions:

1. Which object is the data source for the Gauge?
2. After `registerPool` finishes, does any field or collection still hold that object?
3. Does the Gauge hold a strong reference to the source object?
4. Why can the meter still exist in the registry while its value is no longer valid?
5. Could this bug be confused with the queue/workers genuinely having a value of 0?
6. Where do you need to inspect both the Gauge value in the registry and how the source object is owned?

Hint: Micrometer Gauges typically hold a weak reference to the observed object so the registry does not inadvertently keep business objects alive. The local variable `activeWorkers` has no remaining strong references after the method returns. The garbage collector can reclaim that object.

### How to Observe

In a test environment or debugger:

1. Set a breakpoint after the `register` call.
2. Check whether `activeWorkers` is stored in a long-lived field or map.
3. Check remaining strong references after the method exits.
4. Read the Gauge via the registry before and after the source's lifecycle changes.
5. If you want to observe garbage collection, use a `WeakReference` or heap inspection to verify whether the object is still retained.

You can try requesting JVM garbage collection to observe the phenomenon, though `System.gc()` is only a hint to the JVM and does not guarantee immediate reclamation. Do not write CI tests that depend on GC timing or assert that `System.gc()` always turns a Gauge into `NaN`.

### Fix Requirements

Fix `WorkerMetrics` to:

- Store the source object in a field or collection with a strong reference.
- Update that same object whenever the worker count changes.
- Avoid creating a new object on every update.
- Keep the `pool` tag within a controlled set of values.
- If pools have dynamic lifecycles, define when to remove the Gauge when a pool closes.

### Reference Solution

~~~java
public final class WorkerMetrics {

    private final MeterRegistry registry;
    private final ConcurrentMap<String, AtomicInteger> activeByPool =
        new ConcurrentHashMap<>();

    public WorkerMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void registerPool(String poolName) {
        AtomicInteger activeWorkers = activeByPool.computeIfAbsent(
            poolName,
            ignored -> new AtomicInteger()
        );

        Gauge.builder(
                "worker.active",
                activeWorkers,
                AtomicInteger::get
            )
            .tag("pool", poolName)
            .description("Number of active workers")
            .register(registry);
    }

    public void updateActiveWorkers(String poolName, int count) {
        AtomicInteger activeWorkers = activeByPool.get(poolName);
        if (activeWorkers == null) {
            throw new IllegalStateException(
                "Pool has not been registered: " + poolName
            );
        }
        activeWorkers.set(count);
    }

    public int activeWorkers(String poolName) {
        AtomicInteger activeWorkers = activeByPool.get(poolName);
        if (activeWorkers == null) {
            throw new IllegalStateException(
                "Pool has not been registered: " + poolName
            );
        }
        return activeWorkers.get();
    }
}
~~~

`ConcurrentMap` holds a strong reference to each `AtomicInteger` while the pool remains managed. The Gauge reads the current value from that same object. `updateActiveWorkers` mutates the source object rather than registering a new Gauge.

In a real application, `poolName` must come from a bounded configured set if each pool creates a tag value. If pools are created and destroyed in large numbers, add lifecycle cleanup or switch to an aggregated Gauge. Do not use an unbounded map to fix a weak reference bug only to inadvertently introduce a memory leak.

### Regression Testing

~~~java
class WorkerMetricsTest {

    @Test
    void gaugeReadsTheCurrentValueFromOwnedSource() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        WorkerMetrics metrics = new WorkerMetrics(registry);

        metrics.registerPool("critical");
        metrics.updateActiveWorkers("critical", 4);

        Gauge gauge = registry.get("worker.active")
            .tag("pool", "critical")
            .gauge();

        assertThat(gauge).isNotNull();
        assertThat(gauge.value()).isEqualTo(4.0);

        metrics.updateActiveWorkers("critical", 9);

        assertThat(gauge.value()).isEqualTo(9.0);
    }
}
~~~

This test verifies that the Gauge reads from the same data source across multiple updates. Strong reference retention is demonstrated by `activeByPool` ownership; there is no need to force garbage collection in the test.

### Additional Checks in the Application

If the Actuator metrics endpoint is enabled, you can read the meter by name and tag:

~~~text
GET /actuator/metrics/worker.active?tag=pool:critical
~~~

If using a Prometheus registry, check the corresponding sample in `/actuator/prometheus` and confirm the value changes when the active worker count changes.

Actuator endpoints must be secured according to your application's access policy. Do not expose metrics management endpoints publicly just for convenience in this exercise.

### Case A Completion Criteria

- The Gauge has a data source that outlives the Gauge.
- The Gauge value changes when updating the `AtomicInteger`.
- No new Gauge is created on each update.
- Tests verify the initial value and updated value.
- For dynamic resources, cleanup rules and `pool` tag bounds are defined.

---

## Case B — Order ID Tag Creates Too Many Meters

### Symptom

After running a workload with many orders, the number of meters in the registry grows nearly equal to the number of orders. Prometheus has many series with the same name `orders.completed`, each with a different `order.id`. Scrape payloads grow larger, queries slow down, and storage costs rise.

Problematic code:

~~~java
public final class OrderMetrics {

    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCompleted(
            String orderId,
            String channel
    ) {
        registry.counter(
            "orders.completed",
            "order.id", orderId,
            "channel", channel
        ).increment();
    }
}
~~~

### Investigation Tasks

Before fixing, run a small workload with many distinct order IDs, then check:

1. How many meters exist in the registry before the workload?
2. After 100, 1,000, or 10,000 order IDs, by how much does the meter count increase?
3. Does the meter name stay the same while `Meter.Id` differs in which tag?
4. Which tag has an unbounded set of values?
5. Do operators actually need to aggregate metrics per individual order ID?
6. If a specific order must be looked up, are logs or traces more suitable than metric tags?

### How to Reproduce with a Test

~~~java
@Test
void demonstratesOneMeterPerOrderId() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    OrderMetrics metrics = new OrderMetrics(registry);

    for (int i = 0; i < 1_000; i++) {
        metrics.recordCompleted("order-" + i, "web");
    }

    assertThat(registry.getMeters()).hasSize(1_000);
}
~~~

This test shows that each order ID creates a distinct tag combination and the registry creates a corresponding meter. Exact counts can differ if the registry or test fixture has other meters; in this isolated test, only `OrderMetrics` meters are registered.

### Fix Requirements

Fix the instrumentation to:

- Remove `order ID` from metric tags.
- Keep only bounded dimensions such as `channel` or `outcome`.
- Normalize `channel` into an enum/allow-list.
- Pre-register meters for valid channel values and reuse references.
- If looking up a specific order is needed, use log/trace correlation or business systems.
- Do not use `MeterFilter` as the primary fix to hide improper tag cardinality.

### Reference Solution

Define a bounded set of channels:

~~~java
public enum OrderChannel {
    WEB("web"),
    MOBILE("mobile"),
    PARTNER("partner");

    private final String tagValue;

    OrderChannel(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
~~~

Pre-register one Counter per channel:

~~~java
public final class OrderMetrics {

    private final EnumMap<OrderChannel, Counter> completedByChannel =
        new EnumMap<>(OrderChannel.class);

    public OrderMetrics(MeterRegistry registry) {
        for (OrderChannel channel : OrderChannel.values()) {
            Counter counter = Counter.builder("orders.completed")
                .description("Number of completed orders")
                .baseUnit("orders")
                .tag("channel", channel.tagValue())
                .register(registry);

            completedByChannel.put(channel, counter);
        }
    }

    public void recordCompleted(
            String orderId,
            OrderChannel channel
    ) {
        Counter counter = completedByChannel.get(channel);
        if (counter == null) {
            throw new IllegalArgumentException(
                "Unsupported order channel: " + channel
            );
        }

        counter.increment();

        // orderId is used only for log/trace correlation if needed and permitted.
    }
}
~~~

Each valid channel has one stable Counter. `orderId` is no longer a metric tag, so meter count is bounded by the number of enum values. Counter references are cached in `EnumMap`, avoiding registry lookups on every order completion.

In a real system, do not log raw order IDs if data policy forbids it. When correlation is needed, use approved IDs or secure trace/log mechanisms. High cardinality in traces also requires access controls and protection of sensitive data.

### Cardinality Regression Testing

~~~java
class OrderMetricsTest {

    @Test
    void meterCountDoesNotGrowWithOrderIds() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderMetrics metrics = new OrderMetrics(registry);

        for (int i = 0; i < 1_000; i++) {
            metrics.recordCompleted(
                "order-" + i,
                OrderChannel.WEB
            );
        }

        assertThat(registry.getMeters()).hasSize(3);

        Counter webCounter = registry.get("orders.completed")
            .tag("channel", "web")
            .counter();

        assertThat(webCounter.count()).isEqualTo(1_000.0);
        assertThat(registry.find("orders.completed")
            .tag("order.id", "order-42")
            .counter()).isNull();
    }
}
~~~

Because the constructor pre-registers three channels, the registry has exactly three meters in the isolated test. Even after recording 1,000 different orders, the meter count does not grow with order IDs.

If the application only wants a single total Counter and does not need channel breakdowns, remove the `channel` tag completely and register just one meter. Only add dimensions when they answer specific operational questions.

### Why Is MeterFilter Not the Primary Fix?

`MeterFilter` can be used as a last-resort safeguard, for instance rejecting meters when a tag exceeds an allowed number of values. However, a filter does not turn order ID into a valid dimension. Once the limit is hit, new meters can be denied and metrics for some orders will vanish.

The proper design is removing order ID from metric tags at the source. `MeterFilter` is only an additional guardrail to catch or limit other configuration mistakes.

### Additional Checks in Prometheus

After fixing, inspect the exposition:

~~~promql
count by (channel) (orders_completed_total)
~~~

And the total number of series for the metric:

~~~promql
count(orders_completed_total)
~~~

Sample names may vary depending on NamingConvention and registry. Use the actual names from `/actuator/prometheus`. The expected outcome is that series count is bounded by `channel` and valid infrastructure dimensions, without growing with order ID count.

### Case B Completion Criteria

- No `order.id` tag remains on the metric.
- `channel` has a bounded allow-list.
- Counters are pre-registered and cached.
- After 1,000 order IDs, meter count stays constant.
- Count for the `web` channel equals 1,000.
- A safe correlation approach exists outside metric tags if an individual order must be traced.

---

## General Investigation Workflow

Use the following workflow for both cases:

1. **Record the symptom:** Gauge missing samples, value becomes `NaN`, or meters/series grow abnormally.
2. **Isolate the metric:** capture the name, type, tags, and registry in use.
3. **Inspect the source:** for Gauges, identify the source object and strong references; for cardinality, list all tag keys/values.
4. **Reproduce:** use a small, deterministic workload and an isolated registry.
5. **Form a hypothesis:** state a testable root cause instead of guessing fixes.
6. **Fix at the source:** keep Gauge source objects alive for the proper lifecycle or remove dynamic IDs from tags.
7. **Write regression tests:** prove the symptom does not return.
8. **Verify exposition:** confirm samples, tags, and values after registry collection.
9. **Check impact:** monitor meter count, series count, scrape size, and dashboards.
10. **Update the contract:** update the metric catalog if semantics, units, or tags changed.

## Quick Comparison Table

| Indicator | Reclaimed Gauge source | Cardinality from dynamic tags |
|---|---|---|
| Symptom | Gauge value becomes `NaN` or loses samples | Meters/series grow with resource count |
| Code check | Source object is only a local variable | Unique ID placed inside a tag |
| What to inspect | Strong references and object lifecycle | `Meter.Id` and tag value sets |
| How to fix | Store source in a long-lived field/map | Use bounded dimensions or remove the tag |
| Primary test | Gauge reflects value after updates | Meter count does not grow with IDs |
| Secondary risk | Holding objects too long causes memory leaks | Valid tags can still multiply cardinality |

## Extension Exercises

After completing one or both cases, try these scenarios:

1. **Dynamic resource Gauges:** each worker pool has its own Gauge. Design `register`/`update`/`close` so the source stays alive while the pool is active and the meter is removed after workers drain.
2. **Aggregated Gauge:** replace per-pool Gauges with a single Gauge of active pools. Compare diagnostic power and cardinality.
3. **Invalid tags:** `channel` arrives from requests as a free-form string. Normalize it to an enum or an `other` value before recording the meter.
4. **MeterFilter:** add a tag limit as a guardrail and test behavior when the limit is exceeded.
5. **Prometheus:** compare series count before/after the fix and observe exposition size.
6. **Regression under load:** run multiple threads updating Gauges/Counters concurrently, verify final counts, and verify no unexpected meters are created.

Do not use request ID, order ID, or user ID as tags just to make tests look richer. Test data can use IDs in fixtures or logs; metric dimensions must still maintain controlled cardinality.

## Practice Result Report

When finished, document:

| Item | Content to report |
|---|---|
| Selected case | Gauge source or dynamic tag |
| Initial symptom | Observed values/meter count |
| Root cause | Evidence from code or `Meter.Id` |
| Change | Fixed object ownership or tag schema |
| Regression test | Inputs, assertions, and results |
| Meter count | Before and after workload |
| Exposition | Samples/tags/values after fix |
| Remaining risks | Lifecycle, cardinality, or backend |
| Conclusion | Passed/failed acceptance criteria |

## Overall Acceptance Criteria

The exercise passes when:

- The learner identifies the root cause with evidence.
- The fix resolves the bug where meters are created or owned.
- Gauges keep their data source alive for the entire observation lifecycle.
- Tags contain no unique identifiers or unbounded values.
- Meter count does not grow with request/order IDs.
- Regression tests run independently using a dedicated registry.
- Results are verified in the registry and, if an integration environment exists, in the exposition/exporter.
- Neither `System.gc()` nor arbitrary sleeps are used as mandatory test conditions.
- Notes cover ownership, cardinality, and correlation outside metric tags.

## Conclusion

The two bugs in this exercise exhibit different symptoms but stem from the same root cause: failing to properly manage meter lifecycle and identity. A Gauge needs a source object held by a strong reference for the duration of observation; the registry does not keep business objects alive indefinitely. Metric tags must describe bounded groups for aggregation; putting order IDs or unique identifiers into tags creates meters/time series per value.

Reproduce using an isolated registry, inspect the source object or `Meter.Id`, fix instrumentation at the source, and add regression tests. Then verify Gauge values, meter counts, tags, and exposition. For per-request details, use safe log/trace correlation; for metrics, keep dimensions stable so dashboards and backends can aggregate long-term.
