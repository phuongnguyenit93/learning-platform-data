# Time-Window Maximum and Returning to Zero

In Micrometer, `Timer.max(...)` is not the largest value recorded since the application started. It is the maximum value within a bounded time window. Micrometer stores maximum samples in a ring buffer; when old samples expire and no new samples arrive within the window, the max value can drop and eventually return to `0`.

This behavior is intentional for `TimeWindowMax` statistics, not necessarily a data-loss bug. Understanding the time window, `expiry` and `bufferLength` configuration, as well as the differences between `max`, `count`, `totalTime`, and histograms, helps you read latency dashboards more accurately.

## 1. What Quantities Does a Timer Record?

`Timer` measures the duration of operations and the number of times operations are recorded. Depending on the registry and statistics configuration, a timer can provide several quantities:

| Quantity | Meaning | Question Answered |
| --- | --- | --- |
| `count` | Number of operation recordings | How many operations have been measured? |
| `totalTime` | Total duration of operations | How much total processing time has been recorded? |
| `mean` | Average duration, usually derived from total duration and count | How long does an operation take on average? |
| `max` | Largest duration in the recent statistics window | How long did the slowest recent operation take? |
| Percentile | Duration percentile, if configured | Within what time do 95% or 99% of operations complete? |
| Histogram | Distribution of recording counts across buckets | How many operations fall below each time threshold? |

Example registering a timer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer checkoutTimer;

    public CheckoutMetrics(MeterRegistry registry) {
        this.checkoutTimer = Timer.builder("shop.checkout.duration")
                .description("Time spent completing checkout")
                .register(registry);
    }

    public void recordDuration(long duration, TimeUnit unit) {
        checkoutTimer.record(duration, unit);
    }
}
```

The Timer records measurements. For example, calling `recordDuration(250, TimeUnit.MILLISECONDS)` records an operation taking 250 ms. From these samples, Micrometer updates the corresponding statistics.

## 2. `max` Is a Time-Window Maximum

Micrometer uses the `TimeWindowMax` mechanism for a timer's maximum value. Instead of retaining the largest value forever, this mechanism keeps maximums across a number of consecutive time intervals using a ring buffer.

Two parameters determine the retention window:

- **`expiry`**: the duration of each slot in the buffer.
- **`bufferLength`**: the number of slots kept in the ring buffer.

The approximate window length is:

\[
T_{window} = expiry \times bufferLength
\]

For example, if `expiry` is 1 minute and `bufferLength` is 3, max is computed over an interval of approximately 3 minutes. As slots rotate one by one and old samples drop out of the window, the maximum value can decrease.

If there are no new samples during the entire window, all slots holding old samples expire. At that point, `Timer.max(...)` returns `0`. A previously slow sample is not kept forever simply because it was once the application's peak.

### 2.1. Why Does Micrometer Use a Window Instead of a Lifetime Max?

A lifetime max can only stay the same or increase. A single 45-second processing incident on day one would keep max at 45 seconds forever, even when the application has been stable for many days afterward. Such a value does not reflect recent latency conditions.

A time-window max allows metrics to reflect more recent samples. When an old outlier leaves the window, max can return to a lower level. If the system stops recording operations for the entire window, max returns to 0 to indicate there are no valid samples left in the statistics window.

This also means `max=0` does not necessarily say that actual operations completed in 0 seconds. It can mean there have been no samples in the current window or earlier samples have expired.

## 3. Illustrating Max Decreasing and Returning to 0

Suppose a window has a length of 3 minutes. The application records the following durations:

| Recording Time | Duration | Max in Window After Recording |
| --- | ---: | ---: |
| 10:00:10 | 120 ms | 120 ms |
| 10:00:40 | 450 ms | 450 ms |
| 10:01:20 | 180 ms | 450 ms |
| 10:02:10 | 90 ms | 450 ms |
| 10:03:45 | 150 ms | 180 ms; the 450 ms sample has left the 3-minute window |
| After all old slots expire with no new samples | — | 0 ms |

The exact moment a sample is evicted depends on slot rotation boundaries and recording times. Therefore, you should not assume max always returns to 0 exactly one `expiry` interval after the last recording. Consider the full window `expiry × bufferLength` and how the registry rotates its buffer.

A common situation seen on dashboards:

1. A slow 5-second request occurs; max increases to 5 seconds.
2. Subsequent requests are fast, around 100 ms. Max remains 5 seconds while the slow sample is still within the window.
3. When the 5-second sample expires, max drops to around 100 ms if newer samples remain in the window.
4. If no operations are recorded afterward and the entire window elapses, max returns to 0.

This is why a max chart can drop over time even though the application never recorded a "duration decrease" event. Max is a statistic over the recent sample set; the sample set changes as the window rotates.

## 4. Configuring expiry and bufferLength

Micrometer lets you configure the expiration time and slot count for distribution statistics. You can configure them on the timer builder:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

Timer timer = Timer.builder("shop.checkout.duration")
        .description("Time spent completing checkout")
        .distributionStatisticExpiry(Duration.ofSeconds(30))
        .distributionStatisticBufferLength(4)
        .register(registry);
```

With this configuration, each slot has a duration of 30 seconds and the buffer has 4 slots. The approximate max window is:

\[
30\ seconds \times 4 = 120\ seconds
\]

If no new samples arrive and all slots have rotated through, max returns to 0 after this window interval. The observed timing also depends on start/read timestamps and the buffer's rotation cadence.

### 4.1. Default Values

If not explicitly configured, the default `expiry` depends on the registry: it typically uses the step of a `StepMeterRegistry`; for non-step registries, the default is usually 1 minute. The default `bufferLength` is typically 3. Consequently, the default window is usually approximately three times `expiry`.

Do not assume every registry shares the same default window. Check your registry type, Micrometer version, and the application's `DistributionStatisticConfig` settings. Spring Boot can also apply distribution configurations via properties or customizers depending on the version.

### 4.2. Choosing an Appropriate Window

| Short Window | Long Window |
| --- | --- |
| Reflects recent changes faster | Retains traces of slow samples longer |
| Max can drop quickly after a spike | Max stays more stable across scrapes |
| Easily affected by low-traffic intervals | Can keep old spikes visible longer |
| Suited when observing short-term fluctuations | Suited for sparse traffic or retaining recent samples longer |

There is no single right window for every application. Choose based on request frequency, scrape interval, dashboard goals, and how alerts operate. A very short window can cause max to return to 0 frequently in low-traffic services; an overly long window can let old spikes affect dashboards long after an incident has ended.

## 5. Distinguishing max from count and totalTime

`max` can return to 0 after samples expire, whereas `count` and `totalTime` can retain cumulative totals in registries with cumulative temporality. These are statistics with different purposes.

For example, suppose a timer has recorded 10,000 requests and a total duration of 120 seconds. After a period with no requests:

- `count` in a cumulative registry can still be 10,000.
- `totalTime` in a cumulative registry can still be 120 seconds.
- `max` can return to 0 when samples in the time window expire.

In step-based registries, count and total time may be reported per step rather than as a total since process startup. Read the semantics of your backend and registry before comparing figures.

Do not use `max=0` to conclude a service is receiving no traffic. Look at `count` or the rate of increase of count over the same interval. If count does not increase while max remains greater than 0, a slow sample may still be sitting in the window. If count increases while max is 0, check units, timer configuration, and how the registry exports metrics.

## 6. Distinguishing max from Percentiles and Histograms

Max only reveals a single maximum sample within the window. It is sensitive to a single outlier request and does not show what latency most requests experience.

For instance, out of 1,000 requests, 999 take 50 ms and one takes 8 seconds. Max is 8 seconds, yet looking at max alone cannot tell whether this is an isolated outlier or the entire system slowing down.

Percentiles and histograms provide better context:

- **p50** describes the median latency.
- **p95** describes the threshold at or below which roughly 95% of samples fall.
- **p99** helps observe tail latency.
- **Histogram** allows the backend to aggregate sample counts across buckets and calculate percentiles over the collected dataset.

Example configuring a histogram:

```java
Timer requestTimer = Timer.builder("shop.http.server.duration")
        .description("HTTP request duration")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1)
        )
        .register(registry);
```

Histograms create additional time series for buckets and associated statistics, so consider cardinality and storage costs. If you need to aggregate p95/p99 across multiple instances, histogram buckets are generally better suited than percentiles computed independently on each instance.

Do not add or average per-instance percentiles to derive a cluster-wide percentile. Let the backend compute percentiles from properly aggregated buckets.

## 7. Reading max in Prometheus

With the Prometheus registry, a timer typically exports series such as count, sum, and max following the registry's naming conventions and unit. A timer named `shop.checkout.duration` may export series of the form:

```text
shop_checkout_duration_seconds_count
shop_checkout_duration_seconds_sum
shop_checkout_duration_seconds_max
```

Exact names should be confirmed at the `/actuator/prometheus` endpoint, because naming conventions and registry versions can affect final names.

You can read the current max value by querying the `_max` series:

```promql
shop_checkout_duration_seconds_max
```

To observe request rate over 5 minutes, use the count series with `rate`:

```promql
sum(rate(shop_checkout_duration_seconds_count[5m]))
```

When a dashboard displays `_max = 0`, cross-check against count/rate and traffic. If there are no new samples in the window, max returning to 0 is expected under Micrometer's semantics. Do not automatically treat every drop of max to 0 as an incident or data loss.

## 8. Testing Max Returning to 0 with MockClock

Do not use `Thread.sleep()` in unit tests to wait for a window to expire. Micrometer provides `MockClock` to advance time deterministically.

The example below configures `expiry=10 seconds`, `bufferLength=2`, records a 2-second sample, and then advances the clock past the full 20-second window:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class TimerMaxWindowTest {
    @Test
    void maxReturnsToZeroAfterWindowExpiresWithoutNewSamples() {
        MockClock clock = new MockClock();
        try (var registry = new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock)) {
            Timer timer = Timer.builder("shop.checkout.duration")
                    .distributionStatisticExpiry(Duration.ofSeconds(10))
                    .distributionStatisticBufferLength(2)
                    .register(registry);

            timer.record(2, TimeUnit.SECONDS);
            assertThat(timer.max(TimeUnit.SECONDS)).isEqualTo(2.0);

            clock.add(Duration.ofSeconds(20));

            assertThat(timer.max(TimeUnit.SECONDS)).isZero();
        }
    }
}
```

The test uses a mock clock to verify time-window behavior without waiting for real time. When running the test against your project's specific Micrometer version, ensure the builder supports the expiry/buffer length options and the registry uses the same `MockClock` instance passed in.

You can add tests that record a new sample before the old window expires to verify max is updated and retained in the new slot. You should also test the case where an old sample expires while newer samples remain; max then drops to the largest value among samples still inside the window rather than immediately dropping to 0.

## 9. Reasons Why Max Decreases or Returns to 0

- **Maximum sample expires:** an old slow request leaves the window; max drops to the largest remaining sample.
- **No new samples across the entire window:** slots expire one after another and max returns to 0.
- **Sparse traffic:** a low-request service can frequently have no samples in the current window.
- **Changing expiry/bufferLength configuration:** a shorter new window can cause old max values to disappear sooner.
- **Process restart:** the in-memory registry is recreated; in-memory timer statistics start fresh.
- **Different display units:** max may be exported in seconds while code reads in milliseconds; comparing mismatched units makes charts or alerts confusing.
- **Tag changes:** a dashboard is viewing a specific tag series; traffic shifting to a different tag value can leave the old series with no new samples, causing its max to expire.

When investigating, verify metric name, tags, units, scrape timing, traffic, registry type, and distribution configuration before concluding there is a bug.

## 10. Checklist for Reading and Configuring Timer.max

- [ ] Understand that `max` is a time-window maximum, not a lifetime maximum.
- [ ] Know the `expiry` and `bufferLength` applied to the timer.
- [ ] Estimate the window as `expiry × bufferLength`.
- [ ] Do not interpret `max=0` as an operation taking 0 seconds when there are no samples in the window.
- [ ] Cross-check max with count/rate to determine whether traffic is present.
- [ ] Use histograms/percentiles to understand distributions and tail latency.
- [ ] Account for cardinality costs when enabling histograms or adding tags.
- [ ] Check actual names and units at the export endpoint.
- [ ] Use `MockClock` to test expiration instead of `Thread.sleep()`.
- [ ] When max decreases, verify whether old samples expired before assuming data was lost.

`Timer.max` is useful for observing recent peak latency, but it is only meaningful when you know the statistics window and examine it alongside count, throughput, and duration distributions. Max returning to 0 after a period without new samples is a consequence of the time-window mechanism, helping remove the influence of stale spikes from current operational metrics.
