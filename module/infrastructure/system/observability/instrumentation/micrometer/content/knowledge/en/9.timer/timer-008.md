# Monotonic Clock vs. Wall Clock in Measuring Duration

Measuring duration means determining the time elapsed between two points. In Java, you must distinguish a **monotonic clock** from a **wall clock**. The two clock types return time values for different purposes: a monotonic clock is suited for measuring elapsed time; a wall clock is suited for recording timestamps that can be correlated with a calendar and other systems.

This distinction is especially important when using Micrometer `Timer`. If you measure an operation by taking start and end timestamps from a wall clock, system time synchronization, manual clock adjustments, or host adjustments can produce negative or inaccurate results. A Timer needs to measure intervals using a monotonic time source so latency metrics remain reliable.

## 1. Two Clock Types Solve Two Different Problems

### Monotonic Clock: Measuring Elapsed Time

A monotonic clock is a time source that only moves forward in a way suited for measuring elapsed time. In Java, the standard API is `System.nanoTime()`.

~~~java
long startedAt = System.nanoTime();

// Perform the work to measure.
performOperation();

long elapsedNanos = System.nanoTime() - startedAt;
~~~

The return value of `nanoTime` is not a timestamp measured from an epoch. Its origin is arbitrary and can vary across JVM runs. Therefore:

- Only use the difference between two readings to calculate duration.
- Do not convert a `nanoTime` value directly into a date and time.
- Do not compare `nanoTime` values across two processes or two machines.
- Do not store `nanoTime` as a business timestamp for later lookup.

The returned unit is nanoseconds. The resolution of the measurement source depends on the operating system and hardware; the API returning nanoseconds does not mean measurements are always accurate to the single nanosecond.

### Wall Clock: Recording a Point on the Calendar

`System.currentTimeMillis()` returns milliseconds since the Unix epoch (`1970-01-01T00:00:00Z`). Java also provides `Instant.now()` to represent a point in time in UTC:

~~~java
long epochMillis = System.currentTimeMillis();
Instant occurredAt = Instant.now();
~~~

A wall clock is suited for purposes such as:

- Recording when an order was created.
- Attaching timestamps to logs or audit events.
- Correlating when an incident occurred across multiple services.
- Displaying date and time to users in their local time zone.

A wall clock can be adjusted by NTP, administrators, a hypervisor, or the runtime environment. Time can jump forward or backward. Therefore, taking the difference between two `currentTimeMillis()` readings is not a reliable way to measure latency.

Time zones only affect how timestamps are formatted and converted to local time; changing a time zone itself does not alter the epoch timestamp. What can break wall-clock duration measurements is the system clock actually being adjusted.

## 2. Why Shouldn't You Measure Duration with currentTimeMillis()?

An easy-to-write but unsafe way to measure:

~~~java
long startedAt = System.currentTimeMillis();

performOperation();

long elapsedMillis = System.currentTimeMillis() - startedAt;
~~~

Suppose an operation starts when the wall clock reads 10:00:05.000. While it is running, the system clock is adjusted backward by 2 seconds. When the operation finishes, the wall clock reads 10:00:04.500. Subtraction yields -500 ms even though the operation actually took 1.5 seconds.

If the clock jumps forward, the duration can appear larger than reality. If the clock is synchronized by gradually slewing, the wall clock's rate of change during the measurement interval can also differ from real time. These discrepancies directly impact latency, timeouts, percentiles, and alerts.

Use `System.nanoTime()` for elapsed duration:

~~~java
long startedAt = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
~~~

Subtracting two `nanoTime` values is Java's recommended usage. You do not need to convert each timestamp to milliseconds before subtracting; keep the difference in nanoseconds and convert units at the final step to avoid precision loss from premature rounding.

## 3. Micrometer Timer Measures Duration Using a Monotonic Clock

`Timer` is a meter for operations that have a duration. Beyond total time and recording count, depending on the registry and configuration, a Timer can also provide histograms, percentiles, or a max value. This forms the basis for analyzing latency and processing-time distributions.

Micrometer provides a `Clock` abstraction with both wall time and monotonic time. When measuring durations, `Timer` and `Timer.Sample` use the registry clock's monotonic time to compute the interval. Users do not need to manually capture wall-clock timestamps and subtract them.

Example using `Timer.record`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private final Timer lookupTimer;

    public InventoryService(MeterRegistry registry) {
        this.lookupTimer = Timer.builder("inventory.lookup")
                .description("Time spent looking up inventory")
                .register(registry);
    }

    public Inventory find(String sku) {
        return lookupTimer.record(() -> inventoryRepository.find(sku));
    }
}
~~~

`Timer.record(Supplier)` measures the execution time of the function and returns the result. If the function throws an exception, the execution duration is still recorded before the exception is propagated. This is useful when latency should reflect failed executions as well; if outcome analysis is needed, you can add an `outcome` tag with a bounded value set.

### Using Timer.Sample When Tags Are Only Known After the Operation Finishes

Sometimes the outcome is only determined after calling an external service. `Timer.Sample` lets you start measuring upfront and then select the target Timer when stopping:

~~~java
Timer.Sample sample = Timer.start(registry);

String outcome = "success";
try {
    paymentGateway.charge(request);
} catch (PaymentException ex) {
    outcome = "failure";
    throw ex;
} finally {
    sample.stop(registry.timer(
            "payment.processing",
            "outcome", outcome
    ));
}
~~~

`Timer.Sample` records the start point using the registry's monotonic clock. When `stop()` is called, Micrometer computes elapsed time and records it into the selected Timer. The example above classifies latency by `outcome`. In real applications, ensure tag values like `success` and `failure` are bounded; do not put exception messages or request IDs into tags.

For asynchronous tasks, you can create a `Sample` before dispatching work and call `stop` in the completion callback. The `Sample` must be retained until the operation ends; do not measure by taking a wall-clock timestamp on the submitting thread and subtracting a timestamp on the receiving thread.

## 4. Micrometer's Clock and the Role of the Registry

Micrometer defines `Clock` to decouple time reading from meter logic. `Clock` provides two concepts:

| Concept | Purpose | Corresponding Java Example |
|---|---|---|
| `wallTime` | Epoch-based timestamp to identify a point in time | `System.currentTimeMillis()` |
| `monotonicTime` | Measuring elapsed time | `System.nanoTime()` |

`Timer` needs `monotonicTime` to calculate duration. Components needing calendar timestamps or time boundaries can use `wallTime`. Through this abstraction, registries and test environments can supply appropriate clocks.

Do not swap a registry's `Clock` in production just to work around a faulty measurement. First, check whether code is using `Timer` or `Timer.Sample` properly. If the application measures manually, use `System.nanoTime()` for elapsed time or switch to the `Timer` API so Micrometer manages the measurement.

## 5. Using Timestamps and Durations for Their Intended Purposes

An operation may need both a timestamp and a duration. For example, when processing a payment request:

~~~java
Instant receivedAt = Instant.now();
Timer.Sample sample = Timer.start(registry);

try {
    PaymentResult result = paymentService.process(request);
    return result;
} finally {
    sample.stop(paymentTimer);
    auditLogger.recordReceivedAt(receivedAt);
}
~~~

In this example:

- `receivedAt` is a wall-clock timestamp, useful for logs or audits.
- `Timer.Sample` measures duration using a monotonic clock.
- The two values answer two different questions: when the event happened and how long the operation took.

If you need to record start and end points for auditing, use `Instant`. If you need to measure latency for metrics, use `Timer`. Do not derive a calendar timestamp from `nanoTime` because `nanoTime`'s origin is not tied to any epoch.

Also avoid computing timeouts with `currentTimeMillis()` if the requirement is to measure elapsed wait time. For timeouts, internal deadlines should rely on monotonic time or the library's timeout mechanisms. Wall-clock timestamps can be used to display deadlines to humans, but should not be the sole basis for deciding whether a wait interval has expired.

## 6. Duration Units and Reading Metrics

Micrometer's `Timer` normalizes durations when recording and lets you query them in the desired unit. For example:

~~~java
Timer timer = registry.timer("checkout.processing");

timer.record(250, TimeUnit.MILLISECONDS);

double seconds = timer.totalTime(TimeUnit.SECONDS);
long count = timer.count();
~~~

Here, `record` takes a value of `250` with the unit `MILLISECONDS`. When querying `totalTime`, you can request seconds, milliseconds, or nanoseconds. Always pass the exact `TimeUnit` to avoid mismatching the number and its unit.

With the Prometheus registry, a Timer is typically represented by series related to `count` and `sum`; if histograms are enabled, buckets are also included. Exact metric names depend on the registry's normalization rules. A common query to calculate request rate:

~~~promql
sum(rate(checkout_processing_seconds_count[5m]))
~~~

If histogram buckets are available, p95 can be estimated:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_processing_seconds_bucket[5m])
  )
)
~~~

These queries analyze Timer data that has already been collected. They cannot fix distortions if the application manually records durations computed from a wall clock. The duration measurement source must be right at instrumentation time.

## 7. Testing Duration Measurements

Unit tests should verify that the Timer is recorded and the recording count is accurate. Do not assert a specific real duration in tests running against the system clock because JVM scheduling and the test machine can make execution time fluctuate.

Basic test example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class TimerRecordingTest {

    @Test
    void recordsAnOperation() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Timer timer = registry.timer("operation.duration");

        timer.record(() -> {
            // Perform synchronous operation to measure.
        });

        assertThat(timer.count()).isEqualTo(1);
        assertThat(timer.totalTime(java.util.concurrent.TimeUnit.NANOSECONDS))
                .isGreaterThanOrEqualTo(0.0);

        registry.close();
    }
}
~~~

To test exact, repeatable durations, you can use a mock clock supported by your Micrometer version and explicitly advance monotonic time in the test. This lets you test logic without waiting for real wall time. Exact mock clock APIs and registry constructors may differ across versions; use the exact API provided by your project's dependency.

Scenarios worth testing:

- The Timer records exactly once when the operation finishes.
- Duration is still recorded when the operation throws an exception, if that is the desired semantics.
- `Timer.Sample` is stopped exactly once on every outcome branch.
- The `outcome` tag receives valid values and does not introduce high-cardinality tags.
- Duration-measuring code paths do not use `currentTimeMillis()` to compute differences.

## 8. Common Mistakes When Choosing a Clock

| Practice | Problem | Proper Approach |
|---|---|---|
| Subtracting two `System.currentTimeMillis()` calls | Wall clock can jump forward or backward | Use `System.nanoTime()` or Micrometer `Timer` |
| Using `Instant.now()` to compute latency | `Instant` is a wall-clock timestamp | Use `Timer.Sample` or a monotonic clock |
| Logging `System.nanoTime()` as an epoch timestamp | Value has no epoch origin and cannot be compared across processes | Log `Instant` or an epoch timestamp |
| Comparing `nanoTime` between two machines | Each JVM's origin does not align | Send wall-clock timestamps for correlation; use trace context to link activities |
| Converting `nanoTime` to milliseconds before subtracting | Can lose fractional precision from early rounding | Subtract in nanoseconds, then convert units |
| Recording a Timer manually with wall-clock duration | Latency metrics can become negative or skewed | Let `Timer.record` or `Timer.Sample` measure duration |
| Confusing time zone changes with clock adjustments | Time zones only change timestamp formatting | Distinguish timezone formatting from system clock changes |

## 9. Rules for Choosing a Clock When Instrumenting an Application

When designing metrics or logs for an operation, answer three questions:

1. **Need to know when an event occurred?** Use `Instant` or an epoch timestamp from the wall clock.
2. **Need to know how long an operation took?** Use Micrometer `Timer`/`Timer.Sample`, or `System.nanoTime()` if manual measurement is truly required.
3. **Need to decide if a timeout has expired?** Rely on monotonic elapsed time or dedicated timeout mechanisms, not wall-clock timestamp subtraction.

For Micrometer, prefer `Timer.record` or `Timer.Sample` over measuring manually and passing a duration of unclear origin. If you need to pass a duration to `Timer.record(long, TimeUnit)`, make sure that value comes from a monotonic clock and the unit is declared accurately.

Monotonic clocks and wall clocks do not compete with each other; they complement two different needs. Use a wall clock to know when an event happened, and use a monotonic clock to know how long it took. When `Timer` uses the right time source, latency, histograms, and percentiles reliably reflect Java application performance.
