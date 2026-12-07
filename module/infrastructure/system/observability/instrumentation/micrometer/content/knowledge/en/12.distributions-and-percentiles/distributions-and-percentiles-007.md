# expiry, bufferLength, and Lifetime of Time-Windowed Statistics

Micrometer can maintain certain distribution statistics over a time window instead of keeping the maximum value or distribution for the entire application lifetime. Two key settings governing this window are **expiry** and **bufferLength**. Understanding both parameters helps you interpret `max` and percentiles, pick an interval suited to the measurement cadence, and avoid confusing the lifetime of statistics inside the application with metric retention on the backend.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, `Timer` and `DistributionSummary` can provide count, total amount, max, histograms, and percentiles. Certain statistics such as `max` and application-side percentiles use windowed data. This guide explains how the window works, the impact of `expiry` and `bufferLength`, configuration in Micrometer/Spring Boot, and how to investigate when metrics change or drop to 0.

## 1. What are time-windowed statistics?

Suppose a service records payload sizes with values: 100, 200, 500, 900, and 1,500 bytes. The application may need to know:

- How many payloads have been recorded?
- What is the total number of bytes processed?
- What was the largest payload in the recent period?
- What is the p95 of payload size in the recent period?

Count and total value can accumulate in ways depending on registry type and backend temporality. `max` and application-side percentiles typically need a bounded data scope to reflect recent conditions. If `max` held the largest value forever, an unusual payload from hours ago would still dominate the dashboard even after the system stabilized.

Time-window statistics retain data over a limited span. As the window slides forward, older data is gradually dropped from the statistics. As a result, `max` and percentiles reflect recent behavior rather than the entire history since application startup.

## 2. expiry defines the duration of each window slot

**expiry** is the duration of a single slot in the ring buffer used for time-windowed statistics. Once an `expiry` interval elapses, Micrometer rotates to the next slot, and old data gradually drops out of the calculation as the ring buffer completes its cycle.

For example, `expiry` is set to 30 seconds. The buffer rotates through 30-second slices; statistics do not keep every recorded sample indefinitely.

`expiry` influences how quickly statistics adapt to new data:

- Shorter `expiry` moves old data out of the window faster, so `max` and percentiles reflect recent changes sooner.
- Longer `expiry` keeps data in each window slot longer, making statistics steadier but slower to react to new shifts.
- If new data stops arriving, time-window statistics can run out of samples and `max` can drop back to 0 once the entire window has elapsed.

Do not treat `expiry` as the lifetime of the meter itself or the retention period of the whole time series. The meter still exists and continues receiving samples after an old statistical window expires.

## 3. bufferLength defines how many window slots are retained

**bufferLength** is the number of slots in the ring buffer. It is neither a maximum sample count nor a cap on recorded requests.

Given `expiry` and `bufferLength`, the total window length is approximately:

\[
\text{time window} = \text{expiry} \times \text{bufferLength}
\]

Examples:

| expiry | bufferLength | Total window |
|---|---:|---:|
| 10 seconds | 3 | 30 seconds |
| 30 seconds | 3 | 90 seconds |
| 30 seconds | 4 | 120 seconds |
| 1 minute | 5 | 5 minutes |

If `expiry` is 30 seconds and `bufferLength` is 4, statistics retain data over an approximately two-minute window. As the buffer rotates, older slots are replaced one by one.

Increasing `bufferLength` lengthens the period over which data is considered. This can smooth `max` and percentiles against brief fluctuations, though it also makes statistics slower to respond when the workload changes. A larger buffer can consume more memory, especially when histograms are enabled across many meters or tag combinations.

## 4. Default values and calculating the window

In Micrometer, the default `expiry` is typically the step size for step registries; for non-step registries, the default is typically two minutes. The default `bufferLength` is 3. Thus, the default total window depends on the registry type and its step configuration.

Examples:

- A non-step registry with the default two-minute expiry and bufferLength of 3 has a window of roughly six minutes.
- A step registry with a one-minute step and bufferLength of 3 has a window of roughly three minutes.

These are defaults of the distribution configuration, not guarantees about backend data retention. Check the registry type and step in use before deducing the actual total window.

`step` is the export cadence of certain registries. `expiry` is the length of each slot in the statistics buffer. The two values can be related because a step registry's default expiry typically equals its step size, yet they remain two distinct concepts.

## 5. Impact on max and percentiles

### Max is the largest value in the window

The `max` of a `Timer` or `DistributionSummary` is typically a time-window max. For example, an application records payload sizes of 100, 200, and 2,000 bytes. Within the current window, `max` is 2,000. Once the 2,000-byte sample expires out of the window and no larger sample remains, `max` can drop to 200, or to 0 if the window holds no samples.

Therefore, `max` returning to 0 does not necessarily mean current payloads have a size of 0. It may mean the statistical window no longer contains valid samples. When reading dashboards, distinguish "largest value in the window" from "largest value since process startup."

### Application-side percentiles also have a finite lifetime

When `publishPercentiles` is enabled, Micrometer computes percentiles on the application side. The distribution used to compute percentiles is maintained in a time-windowed buffer; `expiry` and `bufferLength` govern how much data participates in the calculation.

For example, payload p95 in the recent window can shift as old samples expire and new samples are recorded. If no samples remain in the window, percentiles may lack a useful value to export.

Local percentiles from individual instances cannot be summed or averaged to produce an accurate cluster-wide percentile. If distribution aggregation across multiple instances is needed, consider `publishPercentileHistogram` so the backend sums buckets and computes percentiles.

### Histograms exported to a backend must be distinguished from local percentiles

Histogram buckets exported to a backend such as Prometheus can be stored and queried according to backend policy. For instance, Prometheus stores bucket samples and queries `rate` over a five-minute or one-hour window. That query range is chosen in PromQL; it is not the `expiry` of Micrometer's percentile buffer.

`expiry` and `bufferLength` govern time-windowed statistics maintained by Micrometer. They do not delete historical data already stored by Prometheus, Mimir, Thanos, or another backend. Backend retention is an independent configuration.

## 6. Count and totalAmount differ from time-window max

Do not assume every statistic of a `Timer` or `DistributionSummary` expires in the same way.

- `count` and `totalAmount` are cumulative meter statistics according to the registry's semantics.
- With cumulative registries, `count` and `sum` typically grow over time across the process lifetime.
- With step registries, metrics are exported per step and may reset/roll over to the next step according to registry semantics.
- `max` and application-side percentiles may be maintained over the `expiry` × `bufferLength` window.

This explains why a dashboard can still see `count` and `sum` increasing while `max` has returned to 0 after the `max` window runs out of samples. This is not necessarily a data bug; the fields describe different time spans and semantics.

When analyzing metrics, identify the registry type, statistic type, and how the backend represents the metric. Do not directly compare a windowed `max` with cumulative `count` as if they shared the same lifecycle.

## 7. Configuring expiry and bufferLength in Micrometer

These settings can be placed directly on the `Timer` or `DistributionSummary` builder:

~~~java
import java.time.Duration;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class PayloadMetrics {
    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary
                .builder("message.payload.size")
                .description("Message payload size")
                .baseUnit("bytes")
                .distributionStatisticExpiry(Duration.ofSeconds(30))
                .distributionStatisticBufferLength(4)
                .publishPercentiles(0.50, 0.95, 0.99)
                .register(registry);
    }

    public void record(byte[] payload) {
        payloadSize.record(payload.length);
    }
}
~~~

This configuration uses a 30-second `expiry` and `bufferLength` of 4, creating roughly a two-minute statistical window for the corresponding time-windowed statistics. The meter is registered once and reused when recording payloads.

For `Timer`, the same configuration can be applied:

~~~java
Timer requestTimer = Timer.builder("api.request.duration")
        .description("API request processing duration")
        .distributionStatisticExpiry(Duration.ofSeconds(20))
        .distributionStatisticBufferLength(3)
        .publishPercentiles(0.50, 0.95, 0.99)
        .register(registry);
~~~

In this example, the statistical window corresponds to roughly one minute. Choose the duration based on traffic frequency and observability goals; too short a window under low traffic can frequently lack enough samples to produce stable percentiles.

## 8. Global configuration in Spring Boot

Spring Boot Actuator supports configuring distribution statistics via `application.yml`. Example:

~~~yaml
management:
  metrics:
    distribution:
      expiry: 30s
      buffer-length: 4
      percentiles:
        message.payload.size: 0.5, 0.95, 0.99
      percentiles-histogram:
        api.request.duration: true
~~~

In this configuration:

- `expiry` is the duration of each window slot.
- `buffer-length` is the number of slots in the ring buffer.
- `percentiles` requests application-computed percentiles for the chosen meter.
- `percentiles-histogram` enables histograms so the backend can aggregate distributions.

Global distribution configuration can apply to many meters. If only one meter needs a specific window or percentile, use the builder or `MeterFilter` to scope the setting. Avoid enabling histograms for all metrics before evaluating bucket counts and cardinality.

Exact property names and per-meter configuration syntax can depend on the Spring Boot/Micrometer version. Check against the dependency versions used in your project.

## 9. Choosing expiry and bufferLength for operational goals

No single configuration fits every metric type. Choose the window based on operational cadence and the question the dashboard must answer.

| Need | Selection guidance | Reason |
|---|---|---|
| Detect short spikes in large payloads | Short `expiry`, moderate `bufferLength` | `max` and percentiles reflect recent changes quickly |
| Track batch size under sparse traffic | Longer window | Increases chance of having enough samples for percentiles |
| Track latency of a high-traffic API | Window matching step or a few minutes | Balances responsiveness and stability |
| Dashboard needs percentiles aggregated across instances | Enable histograms and pick suitable buckets | Backend can aggregate buckets |
| Reduce memory across a large number of meters | Limit histograms, buckets, and `bufferLength` | Avoids multiplying cost across many meters/tags |

A practical configuration workflow:

1. Identify what quantity the metric measures and in what unit.
2. Determine average traffic and how often new samples typically arrive.
3. Decide whether the dashboard needs quick reaction or a smooth curve.
4. Choose `expiry` and `bufferLength` to produce an appropriate window.
5. Measure memory cost and series count after enabling histograms.
6. Check `max`/percentiles during both active traffic and low- or zero-traffic periods.

If traffic is very sparse, percentiles over a short window can be unstable or lack samples. Increasing the window can help retain enough data, though it will slow response to changes. Choose according to observability goals rather than blindly increasing every parameter to avoid gaps.

## 10. Testing statistical lifetime

Do not test a `max` value immediately after recording and conclude the window configuration works properly. Verify behavior after time elapses and when new samples arrive.

A mock clock can be used in tests to control time without real waiting. Illustrative example with `MockClock` and `SimpleMeterRegistry`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class DistributionWindowTest {

    @Test
    void maxExpiresAfterTheConfiguredWindow() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);

        DistributionSummary summary = DistributionSummary.builder("payload.size")
                .distributionStatisticExpiry(Duration.ofSeconds(10))
                .distributionStatisticBufferLength(2)
                .register(registry);

        summary.record(900);
        assertThat(summary.max()).isEqualTo(900.0);

        clock.add(Duration.ofSeconds(21));
        assertThat(summary.max()).isZero();

        registry.close();
    }
}
~~~

This example illustrates checking `max` after the full ~20-second window has elapsed. `MockClock` APIs and registry constructors can vary by Micrometer version; verify the API signatures of your dependency. Do not rely on `System.gc()` to test expiry, as garbage collection and buffer timing are completely separate mechanisms.

Scenarios to test:

- `max` reflects the largest sample within the active window.
- `max` expires when the entire window elapses with no new samples.
- New samples after the old window expires are recorded normally.
- Percentiles behave appropriately when the window has samples and when it is empty.
- `count` and `totalAmount` exhibit semantics matching the registry in use.
- Global configuration and per-meter configuration do not unexpectedly override each other.

## 11. Distinguishing expiry from other time intervals

Various time spans in the metrics pipeline coexist without replacing one another:

| Concept | Managing component | Meaning |
|---|---|---|
| `expiry` | Micrometer | Duration of each statistical window slot |
| `bufferLength` | Micrometer | Number of window slots retained |
| `expiry` × `bufferLength` | Micrometer | Length of the time-window |
| `step` | Step registry | Registry's export/rollover cadence |
| `scrape interval` | Prometheus | How frequently Prometheus polls the endpoint |
| `query range` | PromQL | Data interval used in a query such as `rate(...[5m])` |
| `retention` | Metrics backend | How long the backend keeps historical data |

For example, Micrometer has a two-minute max window, Prometheus scrapes every 15 seconds, and the backend retains data for 30 days. These three intervals serve three distinct purposes: computing recent statistics inside the application, collecting metrics, and storing history for queries.

If `max` drops to 0 after the window expires, the backend can still store prior `max` samples in history. You can query history to see how high `max` reached, as long as the series was exported and the backend still retains the data.

## 12. Diagnosing unexpected changes in max or percentiles

When dashboards show `max` suddenly dropping to 0 or percentiles disappearing, check in order:

1. Determine whether the meter is still being recorded via `count` or instrumentation logs.
2. Check the meter's actual `expiry` and `bufferLength`; verify whether global settings were overridden by per-meter settings.
3. Recalculate window length as `expiry` × `bufferLength`.
4. Determine the elapsed time since the last `record` call until the observation point.
5. Check the registry type and step size, especially if `expiry` uses the default value.
6. Check the export endpoint and backend to distinguish an empty statistics window from a failed scrape.
7. Check the PromQL query range and dashboard time range; do not confuse Micrometer's window with PromQL's window.
8. If application-side percentiles have no value while histogram buckets still have data, verify whether the two mechanisms are configured and queried separately.

A `max` of 0 can be a valid result of an empty window. A blank percentile can result from insufficient samples in the window or from the meter not exporting percentiles. If all metrics disappear together, check the application, endpoint, and collector before concluding `expiry` is the cause.

## 13. Checklist for configuring distribution windows

Before taking `expiry` and `bufferLength` into production, verify:

- Identified which statistics are time-windowed and which have cumulative/step semantics.
- Understood that `expiry` is each slot's duration, not the meter's TTL.
- Understood that `bufferLength` is the slot count, not the max sample count.
- Calculated total window as `expiry` × `bufferLength`.
- Accounted for the registry's step size and the meter's traffic.
- Chosen local percentiles vs. aggregable histograms based on requirements.
- Evaluated memory and cardinality impact when increasing buffers or enabling histograms.
- Tested `max`/percentiles after the window duration elapses.
- Separated `expiry` from `scrape interval`, `query range`, and backend `retention`.

`expiry` and `bufferLength` control the time span reflected by distribution statistics in Micrometer. Understanding each slot, slot count, and which statistics are affected allows you to pick a window responsive enough to catch shifts while remaining stable under normal traffic. At the same time, distinguishing the in-app window from scrape intervals and backend retention prevents misdiagnosis when `max` or percentiles expire.
