# SimpleMeterRegistry for Testing Counts, Tags, and Values in Memory

`SimpleMeterRegistry` is Micrometer's lightweight registry that stores meters in memory and allows reading recorded values directly. It is suitable for unit tests and small examples because it does not require Prometheus, an OTLP collector, or a monitoring backend. Tests can create a new registry, record data, look up meters by name and tags, and then verify counts, values, or total recorded amounts.

A good test should verify three things: the meter is registered with the right identity, tags have the expected values, and the measurement accurately reflects the operation performed. This article uses JUnit 5, AssertJ, and common meters including Counter, Gauge, Timer, and DistributionSummary.

## 1. What is SimpleMeterRegistry?

Micrometer separates the instrumentation API from the export backend. The application records to a `MeterRegistry`; the specific registry implementation determines how meters are stored and exported.

`SimpleMeterRegistry` is an in-memory implementation:

- Keeps meters inside the test process itself.
- Allows querying meters and values directly.
- Does not send data to external monitoring systems.
- Does not require starting an exporter or collector.
- Can be closed and recreated between tests to avoid shared state.

Initialization example:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();
~~~

When the test finishes, close the registry to release resources managed by it:

~~~java
registry.close();
~~~

In JUnit 5, you can create a registry inside each test or use `@BeforeEach` and `@AfterEach` lifecycle methods. Creating a separate registry for each test keeps results independent of execution order.

## 2. Required Dependencies

`SimpleMeterRegistry` resides in the `micrometer-core` artifact. If the application already uses Spring Boot Actuator or a Micrometer registry, this dependency is usually already on the runtime/test classpath.

With Maven:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-core</artifactId>
</dependency>
~~~

With Gradle:

~~~kotlin
implementation("io.micrometer:micrometer-core")
~~~

If Spring Boot manages dependencies, let the Spring Boot BOM select compatible Micrometer versions. Avoid declaring a `micrometer-core` version that differs from the remaining Micrometer modules.

The tests below use JUnit Jupiter and AssertJ:

~~~kotlin
testImplementation("org.junit.jupiter:junit-jupiter")
testImplementation("org.assertj:assertj-core")
~~~

## 3. Identity of a Meter

In Micrometer, a meter is identified primarily by its name and set of key-value tags. Two registrations with the same name and the same tag values resolve to the same meter. When a tag value changes, it is a different meter.

~~~java
Counter web = registry.counter(
        "orders.created",
        "channel", "web"
);

Counter mobile = registry.counter(
        "orders.created",
        "channel", "mobile"
);
~~~

The two Counters above share the same name but have different `channel` tags, so they are two separate meters.

Conversely:

~~~java
Counter first = registry.counter(
        "orders.created",
        "channel", "web"
);
Counter second = registry.counter(
        "orders.created",
        "channel", "web"
);

assertThat(second).isSameAs(first);
~~~

The second call retrieves the already registered meter with the same identity. This is an important characteristic when testing: verify the exact name and tags, rather than just checking that some Counter exists.

Do not put per-request changing IDs into tags. Each new value can create an additional meter and rapidly increase cardinality.

## 4. Creating a New Registry for Each Test

A basic test can create the registry inside the test method:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class SimpleMeterRegistryTest {

    @Test
    void startsWithNoMeters() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            assertThat(registry.getMeters()).isEmpty();
        } finally {
            registry.close();
        }
    }
}
~~~

A new registry starts with no meters created by the test. Some environments may register default meters via application configuration; in direct unit tests like the one above, only meters created from this registry are present.

If multiple tests share a registry in a static field or singleton, counts and tag values from previous tests can persist. Create a new registry for each test or reset state explicitly.

## 5. Testing Counter Count

Counter fits monotonically increasing events, such as the number of orders created or retry counts.

~~~java
@Test
void recordsCounterCount() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        Counter counter = registry.counter(
                "orders.created",
                "channel", "web"
        );

        counter.increment();
        counter.increment(2.0);

        assertThat(counter.count()).isEqualTo(3.0);
    } finally {
        registry.close();
    }
}
~~~

`count()` returns a `double`, so the assertion uses `3.0`. Counters are not meant for decrementing values; when you need to represent a current quantity that can go up or down, consider a Gauge.

You can query the Counter back from the registry:

~~~java
Counter found = registry.find("orders.created")
        .tag("channel", "web")
        .counter();

assertThat(found).isNotNull();
assertThat(found.count()).isEqualTo(3.0);
~~~

Re-querying verifies that the meter was registered under the right name and tags rather than only checking the object reference held by the test.

Perform queries before closing the registry. After `registry.close()`, do not continue using the registry as a data source for the test.

## 6. Checking Tag Values and Meter Count

Example registering Counters for channels:

~~~java
registry.counter("orders.created", "channel", "web").increment();
registry.counter("orders.created", "channel", "mobile").increment();
registry.counter("orders.created", "channel", "partner").increment();
~~~

Checking each tag:

~~~java
assertThat(registry.find("orders.created")
        .tag("channel", "web")
        .counter()
        .count()).isEqualTo(1.0);

assertThat(registry.find("orders.created")
        .tag("channel", "mobile")
        .counter()
        .count()).isEqualTo(1.0);
~~~

Checking the number of meters with the same name:

~~~java
long orderMeters = registry.getMeters().stream()
        .filter(meter -> meter.getId().getName().equals("orders.created"))
        .count();

assertThat(orderMeters).isEqualTo(3);
~~~

The meter count here is the number of registered tag combinations, not the total number of Counter increments.

## 7. Using registry.find When a Meter May Not Exist Yet

`registry.find(name)` supports queries where the meter is not required to exist. You can verify the absence of a meter:

~~~java
assertThat(registry.find("orders.cancelled").counter()).isNull();
~~~

After registration:

~~~java
registry.counter("orders.cancelled", "reason", "customer").increment();

assertThat(registry.find("orders.cancelled")
        .tag("reason", "customer")
        .counter()).isNotNull();
~~~

If you use a lookup API like `registry.get(name)`, Micrometer expects the meter to exist; querying an unregistered meter can throw an exception. For tests verifying absence, `find` expresses the intent more clearly.

## 8. Testing Changing Gauge Values

Gauge measures the current value of an object or reader function. It is suitable for queue depth, active connections, or pending task count.

~~~java
import io.micrometer.core.instrument.Gauge;
import java.util.concurrent.atomic.AtomicInteger;

@Test
void readsCurrentGaugeValue() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    AtomicInteger queueDepth = new AtomicInteger(3);

    try {
        Gauge gauge = Gauge.builder(
                "worker.queue.depth",
                queueDepth,
                AtomicInteger::get
        ).tag("pool", "email").register(registry);

        assertThat(gauge.value()).isEqualTo(3.0);

        queueDepth.set(8);

        assertThat(gauge.value()).isEqualTo(8.0);
    } finally {
        registry.close();
    }
}
~~~

A Gauge does not accumulate changes. When the object changes from 3 to 8, the read Gauge value is 8; it does not become 11.

Keep a strong reference to the object observed by the Gauge throughout the test. Some Gauges hold a weak reference to the object to avoid preventing garbage collection; if the object is collected, the value can become `NaN`.

## 9. Testing Gauge with a Collection

You can measure the size of a collection:

~~~java
List<String> pendingJobs = new ArrayList<>();
Gauge.builder("worker.pending.jobs", pendingJobs, List::size)
        .register(registry);

pendingJobs.add("job-a");
pendingJobs.add("job-b");

assertThat(registry.find("worker.pending.jobs")
        .gauge()
        .value()).isEqualTo(2.0);
~~~

Gauge only reads the value when sampled. For concurrent collections, use a thread-safe data structure or a reader function safe for the application's concurrency.

## 10. Testing Timer Count and Total Time

Timer records the number of executions and total elapsed time. You can test by recording a fixed Duration without sleeping the thread:

~~~java
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

@Test
void recordsTimerCountAndTotalTime() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        Timer timer = registry.timer(
                "orders.processing",
                "result", "success"
        );

        timer.record(Duration.ofMillis(120));
        timer.record(Duration.ofMillis(80));

        assertThat(timer.count()).isEqualTo(2);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
                .isEqualTo(200.0);
    } finally {
        registry.close();
    }
}
~~~

Recording a Duration directly keeps the test deterministic: the expected total time does not depend on the scheduler or test machine latency.

Do not use `Thread.sleep(120)` and expect the Timer to return exactly 120 ms. The scheduler, GC, and machine load can cause actual elapsed time to vary.

## 11. Testing Timer via Tags

If the Timer is categorized by outcome:

~~~java
registry.timer("orders.processing", "result", "success")
        .record(Duration.ofMillis(100));
registry.timer("orders.processing", "result", "failure")
        .record(Duration.ofMillis(250));
~~~

Querying each meter:

~~~java
Timer success = registry.find("orders.processing")
        .tag("result", "success")
        .timer();

Timer failure = registry.find("orders.processing")
        .tag("result", "failure")
        .timer();

assertThat(success.count()).isEqualTo(1);
assertThat(success.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(100.0);
assertThat(failure.count()).isEqualTo(1);
assertThat(failure.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(250.0);
~~~

The `result` tag has a bounded set of values. Do not replace it with an exception message or request ID because each dynamic value can create a new meter.

## 12. Timing Code with Timer.record

Timer can automatically measure the execution time of a Runnable or Callable:

~~~java
timer.record(() -> service.process());
~~~

This is a convenient API for production code, but tests should only verify that the callback ran and the Timer count increased. Do not assert a fixed duration when measuring real wall-clock time.

~~~java
AtomicBoolean invoked = new AtomicBoolean();

timer.record(() -> invoked.set(true));

assertThat(invoked).isTrue();
assertThat(timer.count()).isEqualTo(1);
~~~

If you need to verify an exact total time, use `timer.record(Duration)` or an API with a controllable clock.

## 13. Testing DistributionSummary Count and Total Amount

DistributionSummary measures the distribution of a non-time numeric quantity, such as payload size or number of items in a batch.

~~~java
import io.micrometer.core.instrument.DistributionSummary;

@Test
void recordsDistributionCountAndTotalAmount() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        DistributionSummary payloadSize = registry.summary(
                "http.request.payload.size",
                "format", "json"
        );

        payloadSize.record(512.0);
        payloadSize.record(1_024.0);
        payloadSize.record(2_048.0);

        assertThat(payloadSize.count()).isEqualTo(3);
        assertThat(payloadSize.totalAmount()).isEqualTo(3_584.0);
    } finally {
        registry.close();
    }
}
~~~

Count is the number of observations; total amount is the sum of recorded values. The unit should be clearly reflected in the name or `baseUnit`, such as bytes:

~~~java
DistributionSummary.builder("http.request.payload.size")
        .baseUnit("bytes")
        .register(registry);
~~~

## 14. Verifying Meter Identity by Name and Tags

A helper can make meter lookups consistent across tests:

~~~java
static Counter findCounter(
        MeterRegistry registry,
        String name,
        String tagKey,
        String tagValue) {
    return registry.find(name)
            .tag(tagKey, tagValue)
            .counter();
}
~~~

Then:

~~~java
Counter counter = findCounter(
        registry,
        "orders.created",
        "channel",
        "web"
);

assertThat(counter).isNotNull();
assertThat(counter.count()).isEqualTo(4.0);
~~~

Keep helpers simple. Do not write a custom test framework just to wrap a few `registry.find` calls; use the API directly if the test only has one or two meters.

## 15. Checking Full Tags, Not Just One Tag

For meters with multiple tags, filter by all important dimensions:

~~~java
Timer timer = registry.find("http.server.requests")
        .tags(
                "method", "GET",
                "status", "200",
                "uri", "/orders/{id}"
        )
        .timer();

assertThat(timer).isNotNull();
~~~

Querying by a single tag may return the first matching meter in the result set. When a test expects a specific combination, specify enough tags to avoid picking the wrong meter.

Tag values should be verified exactly as registered by the instrumentation. If the application normalizes URIs, the test must verify the URI template rather than a URL containing an actual ID.

## 16. Testing a Service That Records Meters

You should test both service behavior and results in the registry. For example, a service recording a Counter when an order is created:

~~~java
final class OrderService {
    private final MeterRegistry registry;

    OrderService(MeterRegistry registry) {
        this.registry = registry;
    }

    void create(String channel) {
        // Perform order creation business logic here.
        registry.counter(
                "orders.created",
                "channel", channel
        ).increment();
    }
}
~~~

Test:

~~~java
@Test
void recordsOrderByChannel() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        OrderService service = new OrderService(registry);

        service.create("web");
        service.create("web");
        service.create("mobile");

        assertThat(registry.find("orders.created")
                .tag("channel", "web")
                .counter()
                .count()).isEqualTo(2.0);

        assertThat(registry.find("orders.created")
                .tag("channel", "mobile")
                .counter()
                .count()).isEqualTo(1.0);
    } finally {
        registry.close();
    }
}
~~~

This test verifies instrumentation at the service level, not just that the Counter API works. In a real application, business logic can be stubbed using fake dependencies or repository mocks.

## 17. Testing the Exception Path with Timer

If a Timer measures an operation that can throw an exception, verify that the count still increments when the operation ends in error:

~~~java
Timer timer = registry.timer("orders.validation");

assertThatThrownBy(() ->
        timer.record((Runnable) () -> {
            throw new IllegalArgumentException("invalid order");
        })
).isInstanceOf(IllegalArgumentException.class);

assertThat(timer.count()).isEqualTo(1);
~~~

`Timer.record(Runnable)` stops the Timer when the Runnable finishes, even if it throws a RuntimeException, and then rethrows the exception. The test should verify both: the duration is recorded and the business exception still reaches the caller.

If managing `Timer.Sample` manually, use `try/finally` to ensure the sample is stopped:

~~~java
Timer.Sample sample = Timer.start(registry);
try {
    service.validate(order);
} finally {
    sample.stop(timer);
}
~~~

Do not place `sample.stop` only in the success branch if the goal is to measure every completion.

## 18. Distinguishing SimpleMeterRegistry Tests from Exporter Tests

`SimpleMeterRegistry` tests meters in memory. It does not prove that the exporter outputs data in the right format.

| Aspect | SimpleMeterRegistry | Real exporter registry |
|---|---|---|
| Counter count | Yes | Yes |
| Gauge value | Yes | Yes, per exporter rules |
| Timer count/total time | Yes | Yes |
| DistributionSummary count/total amount | Yes | Yes |
| Backend-normalized metric name | No | Can be tested |
| Prometheus scrape format | No | Yes |
| OTLP payload and temporality | No | Yes |
| Exporter-supported histogram buckets | Not fully verified | Can be tested |
| Collector/backend connectivity | No | Can be integration-tested |

Unit tests with SimpleMeterRegistry are fast and isolated. For requirements covering naming conventions, histograms, resource attributes, export intervals, or protocols, write integration tests using the real registry/exporter or a corresponding test server.

## 19. SimpleMeterRegistry Does Not Simulate All of Spring Boot

If a service accepts `MeterRegistry` via constructor, you can pass SimpleMeterRegistry in unit tests:

~~~java
OrderService service = new OrderService(new SimpleMeterRegistry());
~~~

In a Spring Boot integration test, the application may use an Actuator auto-configured registry, often a composite or a specific exporter registry. Creating a separate SimpleMeterRegistry in the test without injecting it into the service will not observe meters recorded by the application to another registry.

Choose one of two approaches:

- Unit test: create a SimpleMeterRegistry and inject it directly into the class under test.
- Spring context test: retrieve the MeterRegistry from the ApplicationContext and query that exact registry.

Do not inspect one registry while the actual code records to another.

## 20. Rules for Isolating State Between Tests

Meters retain counts and state in the registry. To keep tests independent:

1. Create a new registry for each test.
2. Do not use a static registry shared across tests.
3. Close the registry after the test.
4. Do not depend on test execution order.
5. Use fixed tags and deterministic input data.

Example with JUnit:

~~~java
class OrderMetricsTest {
    private SimpleMeterRegistry registry;

    @BeforeEach
    void setUp() {
        registry = new SimpleMeterRegistry();
    }

    @AfterEach
    void tearDown() {
        registry.close();
    }

    @Test
    void countsCreatedOrders() {
        registry.counter("orders.created").increment();

        assertThat(registry.counter("orders.created").count())
                .isEqualTo(1.0);
    }
}
~~~

Do not rely on `registry.clear()` as the default way to reset all state if that API is unavailable in the project's Micrometer version. Creating a new registry is usually clearer and less version-dependent.

## 21. Avoiding Tests with Non-Deterministic Time Values

Tests like the following are flaky:

~~~java
timer.record(() -> Thread.sleep(100));
assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(100.0);
~~~

Actual elapsed time may exceed 100 ms due to the scheduler, GC, or machine load. A better approach:

~~~java
timer.record(Duration.ofMillis(100));
assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(100.0);
~~~

If you need to test code that uses a clock to compute duration, use `MockClock` and a registry configured with that clock. This gives control over time without depending on the speed of the test machine.

## 22. Checking Meter Units and Names

A meter can declare a base unit:

~~~java
Counter.builder("orders.created")
        .description("Number of created orders")
        .tag("channel", "web")
        .register(registry);

DistributionSummary.builder("http.request.payload.size")
        .baseUnit("bytes")
        .register(registry);
~~~

Tests can verify metadata:

~~~java
Meter meter = registry.find("http.request.payload.size").meter();

assertThat(meter).isNotNull();
assertThat(meter.getId().getBaseUnit()).isEqualTo("bytes");
~~~

Metadata such as description and base unit help document meters. Not every backend preserves all metadata; checking directly on the registry only verifies what Micrometer registered.

## 23. Checking Basic Cardinality

A test can verify that a finite tag set creates the exact expected number of meters:

~~~java
for (String channel : List.of("web", "mobile", "partner")) {
    registry.counter("orders.created", "channel", channel).increment();
}

long meterCount = registry.getMeters().stream()
        .filter(meter -> meter.getId().getName().equals("orders.created"))
        .count();

assertThat(meterCount).isEqualTo(3);
~~~

This is a structural check for a deterministic input set. It does not replace `HighCardinalityTagsDetector` or load testing with production-like data, but it can catch bugs where dynamic tags are accidentally added in instrumentation.

## 24. Common Mistakes

**Using a shared registry across tests.** Counts from previous tests remain. Create a new registry for each test.

**Only asserting the newly created Counter object.** The test may miss wrong tags or wrong names. Query back with `registry.find(name).tag(...)`.

**Confusing count with meter count.** Counter count is the number of events; meter count is the number of registered name/tag identities.

**Assuming Gauge accumulates.** Gauge reads the current value of the object; mutating the object changes the value accordingly.

**Letting the Gauge object be garbage collected.** Keep a strong reference to the observed object in the test.

**Using Thread.sleep to test exact Timer values.** Use a fixed Duration or MockClock.

**Not checking full tags.** The same name can have multiple meters across different tag combinations. Filter by all required tags.

**Creating a separate SimpleMeterRegistry while the service writes to another registry.** Inject the right registry into the class under test or retrieve the registry from the Spring context.

**Assuming SimpleMeterRegistry verifies Prometheus/OTLP.** It does not test scrape format, payload, temporality, or backend.

**Putting IDs into tags in tests and forgetting to remove them in production.** Tests should reflect the cardinality policy of real instrumentation.

## 25. Checklist for Writing Tests with SimpleMeterRegistry

Before finishing a test, verify:

- [ ] Each test has an independent registry or explicitly reset state.
- [ ] The registry is closed after the test.
- [ ] Meter names match the instrumentation contract.
- [ ] Tag keys and values are queried accurately.
- [ ] Counter count reflects the number of increments.
- [ ] Gauge value changes according to the observed object.
- [ ] Timer count and total time are tested using deterministic Durations.
- [ ] DistributionSummary count and total amount are verified.
- [ ] The exception path still records duration and preserves the exception.
- [ ] No sleep is used to assert exact durations.
- [ ] Objects referenced by Gauges remain alive for the duration of the test.
- [ ] The test uses the same registry that the service actually writes to.
- [ ] Exporter/backend requirements are tested in separate integration tests.

## 26. Conclusion

`SimpleMeterRegistry` enables testing Micrometer instrumentation in memory without needing a backend. Use it to verify meter identity by name and tags, Counter counts, current Gauge values, Timer counts/total times, and DistributionSummary counts/total amounts. Re-query meters with `registry.find` to ensure names and tags are correct.

Keep tests deterministic by creating isolated registries, recording fixed Durations, retaining references to Gauge objects, and avoiding `Thread.sleep`. SimpleMeterRegistry is well suited for unit tests of meter behavior; when you need to verify format, histograms, temporality, exporters, or backend connectivity, add integration tests with the corresponding registry.

## References

- [Micrometer – Registry concepts](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer – Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer – Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer – Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
- [Micrometer – SimpleMeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/simple/SimpleMeterRegistry.html)
