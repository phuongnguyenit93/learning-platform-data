# Impact of JVM Pauses and Skew Compensation Configuration When Sampling Latency

When the JVM pauses application execution—such as during a stop-the-world garbage collection event—request-processing threads can be halted for an interval. If the system records only requests that were actually processed and completed, the observed latency distribution sometimes fails to fully reflect the wait time users experienced. The phenomenon of missing latency samples because the system was paused is called **coordinated omission**.

Micrometer supports compensating for this skew in `Timer` distribution statistics through pause detection. `ClockDriftPauseDetector` monitors clock drift to detect pauses and injects estimated latency samples into distribution statistics. `NoPauseDetector` performs no compensation and is the default in modern Micrometer versions. To enable pause detection, the application must configure the detector and include the `LatencyUtils` library on the runtime classpath.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, understanding this mechanism helps interpret percentiles, histograms, and SLOs more accurately when applications experience GC pauses, CPU starvation, or other execution halts. This is a statistical correction, not a mechanism that eliminates pauses or replaces investigating JVM root causes.

## 1. How do JVM pauses skew latency measurements?

A Java application can encounter intervals where application threads do not execute normally. Common causes include:

- Stop-the-world garbage collection: the JVM halts application threads to execute certain GC phases.
- Safepoints or runtime operations: the JVM must bring threads to a safe state to perform internal operations.
- CPU starvation or scheduler delay: the OS does not schedule CPU time to the process quickly enough.
- Process or VM suspension: container throttling, host overload, or suspended runtime environments.

A request that starts before a pause and finishes after the pause typically includes that pause duration in its measured time. However, requests that would have been processed during the pause may not have started or even been generated, depending on how load is sent to the application. Looking solely at recorded requests can leave the distribution missing latencies that should have appeared.

### Coordinated omission example

Suppose a client generates requests in a closed-loop model: sending the next request only after the previous request finishes. Normally, a request takes 10 ms. Then the JVM pauses for 1 second.

During the pause, the client sends no additional requests because it is waiting for the prior request to complete. When the JVM resumes, the waiting request finishes after roughly 1 second; only then does the client send the next request. The requests that would have been sent during that 1-second pause never exist as independent samples in the measurement.

```mermaid
sequenceDiagram
    participant C as Closed-load client
    participant J as Application JVM
    C->>J: Request A
    J-->>C: Completes in 10 ms
    C->>J: Request B
    Note over J: JVM pauses 1 second
    J-->>C: Request B completes after pause
    C->>J: Request C
    J-->>C: Completes in 10 ms
```

The raw distribution may contain one sample around 1 second and many samples around 10 ms, without samples representing the requests that could have arrived during the pause. High percentiles can therefore appear lower than the slowdown experienced by a continuous incoming workload.

This phenomenon commonly appears in benchmarks or closed-load systems where request submission rate depends on response speed. Open-load traffic with an independent arrival schedule can exhibit different behavior, as requests continue being scheduled during server pauses and can accumulate in queues.

## 2. Distinguishing actual request time from compensated statistics

Two concepts must be kept distinct:

| Concept | Meaning |
| --- | --- |
| Directly measured request duration | Time from when instrumentation starts until the operation finishes; if a request spans a JVM pause, that duration typically includes the pause |
| Coordinated-omission compensated distribution | A distribution augmented with estimated samples to reflect latencies omitted due to pauses |

Micrometer's pause detection does not make the JVM run faster, nor does it reconstruct individual requests that were never sent. It uses pause information to add synthetic samples to distribution statistics in order to reduce the tendency to underestimate tail latency.

This matters when reading a `Timer`: the invocation count and total time recorded by instrumentation still describe operations actually recorded. Distribution statistics such as percentiles and observation counts within SLO thresholds may reflect compensated samples. Therefore, do not treat compensated samples as actual business requests or use them in place of event counters.

## 3. Which pause detectors does Micrometer support?

Micrometer provides two main implementations:

| Detector | How it works | When to use |
| --- | --- | --- |
| `NoPauseDetector` | Does not monitor clock drift and adds no compensatory samples | Modern default; use when no correction step is desired or when comparing against raw data |
| `ClockDriftPauseDetector` | Tracks drift between actual elapsed time and expected time across checks | Use when compensating for system/JVM pause impact in distribution statistics |

`ClockDriftPauseDetector` uses a sleep interval (`sleepInterval`) and a pause threshold (`pauseThreshold`). If actual elapsed time between two checks exceeds expected time by enough, the detector treats it as a pause requiring compensation.

Micrometer notes that CPU consumption rises as `sleepInterval` shrinks, while pause detection accuracy improves. A value of 100 ms for both sleep interval and pause threshold is a reasonable starting point according to Micrometer documentation. This is a reference configuration, not a threshold suited for every application.

### Note on default values

Older Micrometer versions used a clock-drift detector by default. Starting in the 1.0.10, 1.1.4, and 1.2.0 releases, the default switched to `NoPauseDetector`. Therefore, do not assume merely creating a `Timer` automatically compensates for coordinated omission.

Check the actual Micrometer version managed by your Spring Boot BOM and configure the detector explicitly if the application needs this capability. When upgrading versions, review configuration and default behavior rather than relying on assumptions from older projects.

## 4. Adding LatencyUtils to the runtime classpath

`ClockDriftPauseDetector` relies on the `LatencyUtils` library. This library must be present on the runtime classpath for the detector to function. If missing, Micrometer may log a warning and skip pause detection.

With Gradle Groovy DSL:

```groovy
dependencies {
    runtimeOnly 'org.latencyutils:LatencyUtils'
}
```

With Gradle Kotlin DSL:

```kotlin
dependencies {
    runtimeOnly("org.latencyutils:LatencyUtils")
}
```

With Maven:

```xml
<dependency>
    <groupId>org.latencyutils</groupId>
    <artifactId>LatencyUtils</artifactId>
    <scope>runtime</scope>
</dependency>
```

If the project lacks dependency management governing the `LatencyUtils` version, declare a compatible version following project dependency conventions. Do not pick Micrometer or `LatencyUtils` versions decoupled from the BOM managed by Spring Boot.

Adding the dependency alone is not enough to enable compensation: the application must also configure `ClockDriftPauseDetector` on the registry or timer. Conversely, configuring the detector without `LatencyUtils` at runtime prevents the detector from functioning fully.

## 5. Configuring ClockDriftPauseDetector for MeterRegistry

The simplest approach is configuring the detector at the registry level. The example below uses modern Micrometer's `Duration` API:

```java
import java.time.Duration;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.distribution.pause.ClockDriftPauseDetector;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsPauseConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> pauseDetectorCustomizer() {
        return registry -> registry.config().pauseDetector(
                new ClockDriftPauseDetector(
                        Duration.ofMillis(100),
                        Duration.ofMillis(100)));
    }
}
```

`MeterRegistryCustomizer` is applied by Spring Boot to the auto-configured registry. This sets the default detector for timers registered on that registry. If the application does not use Spring Boot, call directly:

```java
MeterRegistry registry = createRegistry();

registry.config().pauseDetector(
        new ClockDriftPauseDetector(
                Duration.ofMillis(100),
                Duration.ofMillis(100)));
```

The two arguments are sleep interval and pause threshold respectively. Constructor names and parameter types may differ in older Micrometer versions; use the API of the version managed by your project. The `Duration` example above suits modern Micrometer versions.

If configuring a single timer rather than the entire registry, set the detector on the builder:

```java
Timer requestTimer = Timer.builder("http.server.requests")
        .pauseDetector(new ClockDriftPauseDetector(
                Duration.ofMillis(100),
                Duration.ofMillis(100)))
        .register(registry);
```

Per-timer configuration fits cases where only a subset of timers needs pause detection. In applications with many timers sharing the requirement, registry-level configuration avoids repeating policy in multiple places.

## 6. Explicitly disabling pause detection

To confirm raw metrics without compensated samples, configure `NoPauseDetector`:

```java
import io.micrometer.core.instrument.distribution.pause.NoPauseDetector;

registry.config().pauseDetector(new NoPauseDetector());
```

Disabling the detector is useful when:

- Comparing raw measurements and compensated measurements within the same test.
- The application already performs coordinated omission correction at another layer and wants to avoid double-correcting.
- The runtime environment cannot accept the overhead of a clock-drift detector.
- Measurement goals require storing only actual durations of instrumentation-recorded operations.

Do not toggle the detector arbitrarily between deployments while keeping the same metric names and dashboards without documenting the change. Percentile distributions and SLOs can shift even with unchanged business load because the statistical correction method changed.

## 7. Pause detection affects percentiles, histograms, and SLOs

The pause detector affects `Timer` distribution statistics. When a pause is detected, compensation can add estimated latency values. Those values can alter:

- Percentiles such as p90, p95, and p99.
- Sample counts below or exceeding SLO thresholds.
- Histogram buckets used to aggregate distributions on the backend.

The goal is making tail latency better reflect wait intervals that may be skipped due to load generation or scheduling. However, `Timer.count()` should still be understood as the actual operations recorded by instrumentation, not the total synthetic samples added to the distribution by the detector.

To observe percentiles in Prometheus, enable histograms on the corresponding timer. Example Spring Boot configuration:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,250ms,500ms
```

After confirming the actual metric name at `/actuator/prometheus`, query p99:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

To compute the ratio of observations within a 300 ms threshold, assuming bucket `le="0.3"` is exported:

```promql
sum(rate(http_server_requests_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

When pause detection is enabled, histogram and SLO statistics may reflect compensated samples. Therefore, dashboards should clearly state the active pause detection policy so readers understand why percentiles or SLO ratios shift after configuration changes.

## 8. Choosing sleepInterval and pauseThreshold

Two `ClockDriftPauseDetector` parameters govern sensitivity and cost:

| Parameter | Meaning | Effect when decreased |
| --- | --- | --- |
| `sleepInterval` | Interval between detector clock-drift checks | Checks more frequently, improving short-pause detection but consuming more CPU |
| `pauseThreshold` | Minimum drift considered a pause needing compensation | Detects shorter pauses more easily but is more sensitive to scheduling jitter |

Reference configuration example:

```java
new ClockDriftPauseDetector(
        Duration.ofMillis(100),
        Duration.ofMillis(100));
```

Do not pick tiny values simply to catch every pause. The detector runs periodically and consumes resources itself. When reducing the check interval, measure application CPU under representative load.

A practical parameter-selection workflow:

1. Start with 100 ms for both values per Micrometer's reference recommendation.
2. Collect p95/p99, GC pauses, CPU usage, and scheduler delay under representative load.
3. If significant pauses are shorter than the threshold, try lowering `pauseThreshold` and evaluate noise.
4. If faster detection is needed, lower `sleepInterval` incrementally and measure CPU overhead.
5. Compare results before and after tuning, and document the chosen configuration.

## 9. Limitations to understand

Pause detection is not a dedicated GC measurement tool. A clock-drift detector detects an interval where its monitoring thread did not run on schedule; it does not determine whether the cause was GC, safepoints, CPU starvation, or OS process suspension.

Other limitations:

- **Detection is approximate:** the detector does not know exactly which requests would have arrived during the pause; it injects synthetic samples to adjust the distribution.
- **Does not replace GC logging:** use GC logs, JFR, or runtime tools to determine causes and durations of JVM pauses.
- **Does not recover lost requests:** if the application stalled before processing a request, the pause detector does not recreate requests or business events.
- **Does not replace load test design:** benchmarks require proper load models and tools capable of client-side coordinated omission handling when needed.
- **Can double-compensate:** if a load generator or another instrumentation layer already compensates for the same phenomenon, enabling extra correction can over-compensate the distribution.
- **Has runtime cost:** a clock-drift detector requires a periodic check thread and `LatencyUtils`; evaluate cost against benefit in real environments.

Pause detection is suitable for improving how latency statistics are read under pauses, yet should not be treated as sole proof of why p99 rose. Cross-reference with GC logs, JFR, CPU throttling, thread dumps, and infrastructure signals.

## 10. Testing and verifying configuration

Do not write unit tests relying on a random GC pause or `Thread.sleep()` to assert that the detector always produces a specific percentile. Such tests are flaky across machines, schedulers, and system load.

Instead, test in layers:

**Verify detector configuration:** confirm the registry receives the chosen implementation. Example with an in-memory registry:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.distribution.pause.ClockDriftPauseDetector;
import org.junit.jupiter.api.Test;

class PauseDetectorConfigurationTest {
    @Test
    void configuresClockDriftPauseDetector() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            registry.config().pauseDetector(
                    new ClockDriftPauseDetector(
                            Duration.ofMillis(100),
                            Duration.ofMillis(100)));

            assertThat(registry.config().pauseDetector())
                    .isInstanceOf(ClockDriftPauseDetector.class);
        }
    }
}
```

This test verifies only registry configuration, not that the detector observed a real pause. Add runtime verification ensuring `LatencyUtils` is present and no missing-dependency warnings appear.

**Verify export:** enable histograms/SLOs for a timer, invoke some operations, and confirm `_bucket`, `_count`, and `_sum` series appear on the Prometheus endpoint. This verifies the export path works; it does not test the pause detection algorithm.

**Evaluate in a controlled test environment:** generate representative load, observe GC logs/JFR, and compare distributions before and after enabling the detector. Record versions of Micrometer and `LatencyUtils`, `sleepInterval`, `pauseThreshold`, histogram settings, and load generation method. Conclude an improvement only when metrics are repeatable and correlate with observed pauses.

## 11. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Assuming Micrometer enables pause detection automatically | Percentiles may still suffer from coordinated omission | Configure `ClockDriftPauseDetector` explicitly |
| Missing `LatencyUtils` at runtime | Detector performs no compensation and may log warnings | Add `org.latencyutils:LatencyUtils` to runtime classpath |
| Adding `LatencyUtils` without configuring detector | Registry keeps using default `NoPauseDetector` | Configure `registry.config().pauseDetector(...)` |
| Setting `sleepInterval` too small | Increases CPU overhead and noise | Start from reference values, measure, then tune |
| Treating compensated samples as real requests | Miscounts business traffic | Use counters or logs to count real events; treat percentiles/SLOs as distribution statistics |
| Confusing pause detector with GC monitor | Fails to identify JVM pause root cause | Cross-check GC logs, JFR, and infrastructure signals |
| Enabling correction on both client and server unchecked | Distribution can be double-compensated | Define clearly which layer handles correction |
| Changing detector without documenting change | Dashboards may shift with no clear reason | Manage detector as part of observability configuration |

## 12. Adoption workflow

When deciding to enable pause detection for timers, follow this sequence:

1. Determine whether the application experiences GC pauses, scheduler delays, or coordinated omission in current measurements.
2. Check Micrometer version and confirm the default detector in use.
3. Add `LatencyUtils` to the runtime classpath if choosing `ClockDriftPauseDetector`.
4. Configure the detector at the registry level or on specific timers needing compensation.
5. Start with `sleepInterval` and `pauseThreshold` around 100 ms, then measure overhead and effectiveness.
6. Enable histograms/SLOs if distribution observation on the backend is needed.
7. Verify configuration, runtime dependencies, and export endpoints.
8. Evaluate under representative load, cross-checking percentiles against GC logs/JFR and load-generator correction policies.
9. Document configuration changes so dashboards and alerts are interpreted accurately.

JVM pauses can leave latency distributions missing samples that would have occurred while the system could not process requests. Micrometer allows partial compensation for this skew via pause detectors, though the feature must be explicitly configured and evaluated in real environments. Understanding the difference between measured request duration, statistical compensation samples, and business event counts enables teams to read percentiles and SLOs more accurately without mistaking compensated data for real traffic.

## References

- [Micrometer: Timers and Pause Detection](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer: MeterRegistry.Config Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.Config.html)
- [LatencyUtils](https://github.com/LatencyUtils/LatencyUtils)
