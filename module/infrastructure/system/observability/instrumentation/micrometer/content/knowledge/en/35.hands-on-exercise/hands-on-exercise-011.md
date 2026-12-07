# Export the Same Measurements Through Multiple Registries and Compare Data Semantics

In a Java application, the same measurement may need to be sent to multiple systems: Prometheus for dashboards and alerting, and another registry for an analytics platform or centralized monitoring system. Micrometer supports this through `CompositeMeterRegistry`: the application records meters once, and the composite forwards updates to the registered child registries.

This hands-on exercise builds a small checkout flow and exports the same Counter, Timer, DistributionSummary, and Gauge to both `SimpleMeterRegistry` and `PrometheusMeterRegistry`. After running, you will compare values, tags, units, and data representations across each registry. The goal is to understand that registries receive the same logical measurement yet can present the data differently depending on naming conventions, capabilities, and backend storage models.

Within the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this exercise brings together meter design, registry configuration, cardinality control, reading exposition, and contract testing. The expected outcome is being able to explain why a single Timer in code has the same count and total time in two registries while its series names or histogram structures differ on the backends.

## 1. Objectives and Expected Outcomes

After this exercise, you will be able to:

1. Use `CompositeMeterRegistry` to fan out a single write to multiple registries.
2. Register the same set of meters through a shared `MeterRegistry`.
3. Compare count, total time, total amount, and gauge value across registries.
4. Explain differences between Micrometer meter names and exported names.
5. Verify histogram buckets and SLO boundaries in Prometheus exposition.
6. Recognize differences between cumulative and step-based registries.
7. Diagnose causes when one registry is missing a meter or exports unexpected data.

<badge color="info">Lab</badge> **Suggested duration:** 60–90 minutes.

## 2. Practice Context

A checkout service needs to measure:

| Measurement | Meter | Meaning |
| --- | --- | --- |
| Accepted checkouts | Counter | Increments once per newly accepted command |
| Successful checkouts | Counter with `outcome` tag | Increments once per logical command final outcome |
| Checkout processing duration | Timer | Duration of one completed logical command |
| Payload size | DistributionSummary | Number of bytes of the processed payload |
| Current queue depth | Gauge | Queue value at read time |

The application wants to send these measurements to two registries:

- `SimpleMeterRegistry`: an in-memory registry for inspecting values directly in tests.
- `PrometheusMeterRegistry`: a registry producing exposition for Prometheus scraping.

```mermaid
flowchart TD
    A[Checkout service] --> B[CompositeMeterRegistry]
    B --> C[SimpleMeterRegistry]
    B --> D[PrometheusMeterRegistry]
    C --> E[Assertions: count, sum, gauge]
    D --> F[Prometheus exposition]
    F --> G[Scrape / PromQL]
```

Composite does not sum or merge data across child registries. It forwards the same updates to each registry. Each backend keeps its own copy of the data and may apply different naming, aggregation, or export behavior.

## 3. Prepare Dependencies

With Gradle, add Micrometer core and the Prometheus registry. If the project uses Spring Boot, let dependency management/BOM manage compatible Micrometer versions:

```groovy
dependencies {
    implementation("io.micrometer:micrometer-core")
    implementation("io.micrometer:micrometer-registry-prometheus")

    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.assertj:assertj-core")
}
```

The Prometheus examples below use the Prometheus Java Client 1.x adapter, under the `io.micrometer.prometheusmetrics` package. If your project uses `micrometer-registry-prometheus-simpleclient`, swap imports and registry types for that legacy adapter; do not mix both adapters in the same test just for the example.

## 4. Design the Measurement Contract

Before writing code, agree on semantics and tags:

| Meter name in Micrometer | Type | Tags | Unit | Semantics |
| --- | --- | --- | --- | --- |
| `business.checkout.accepted` | Counter | `service` | orders | One newly accepted checkout command |
| `business.checkout.results` | Counter | `service`, `outcome` | orders | One final outcome of a logical command |
| `business.checkout.processing.duration` | Timer | `service`, `outcome` | seconds | Processing time of a logical command |
| `business.checkout.payload.size` | DistributionSummary | `service` | bytes | Payload size of each checkout |
| `business.checkout.queue.depth` | Gauge | `service` | items | Queue length at read time |

The `service` tag has a fixed value `checkout`. The `outcome` tag uses a bounded vocabulary such as `success`, `rejected`, `timeout`, and `error`. Do not add order ID, customer ID, or request ID to tags because they increase cardinality with transaction count.

The Timer is configured with histograms and SLO boundaries of 100 ms, 300 ms, and 1 second. The DistributionSummary measures bytes and has thresholds of 1 KiB, 10 KiB, and 100 KiB. This is measurement configuration, not a guarantee that every registry exports the exact same bucket structure.

## 5. Create an Instrumentation Class Using a Single MeterRegistry

The instrumentation class accepts only `MeterRegistry`. It does not need to know whether the concrete registry is composite, simple, or Prometheus. As a result, the same code can be used in the application and tests.

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class CheckoutMetrics {
    private final Counter accepted;
    private final Counter successful;
    private final Timer processing;
    private final DistributionSummary payloadSize;
    private final AtomicInteger queueDepth = new AtomicInteger();

    public CheckoutMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("business.checkout.accepted")
                .description("Number of newly accepted checkout commands")
                .baseUnit("orders")
                .register(registry);

        this.successful = Counter.builder("business.checkout.results")
                .description("Number of completed checkout commands by outcome")
                .baseUnit("orders")
                .tag("outcome", "success")
                .register(registry);

        this.processing = Timer.builder("business.checkout.processing.duration")
                .description("Time spent processing one logical checkout command")
                .tag("outcome", "success")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1))
                .register(registry);

        this.payloadSize = DistributionSummary.builder("business.checkout.payload.size")
                .description("Checkout request payload size")
                .baseUnit("bytes")
                .publishPercentileHistogram()
                .serviceLevelObjectives(1_024, 10_240, 102_400)
                .register(registry);

        Gauge.builder("business.checkout.queue.depth", queueDepth, AtomicInteger::get)
                .description("Current number of checkout commands waiting in queue")
                .register(registry);
    }

    public void checkoutAccepted() {
        accepted.increment();
    }

    public void checkoutSucceeded() {
        successful.increment();
    }

    public void recordProcessing(long amount, TimeUnit unit) {
        processing.record(amount, unit);
    }

    public void recordPayloadSize(double bytes) {
        payloadSize.record(bytes);
    }

    public void updateQueueDepth(int value) {
        queueDepth.set(value);
    }
}
```

Keep `AtomicInteger` in a field so the object stays referenced for as long as the meter exists. Gauges typically hold weak references to the observed object; if you pass a temporary object into the builder without retaining a reference, the gauge value can vanish due to garbage collection.

The class above creates a single Counter for the `success` outcome so the lab stays focused on fan-out. In a real application, use an enum or mapper with a bounded vocabulary to record all outcomes; never pass arbitrary strings directly from requests into tags.

## 6. Create Two Child Registries and CompositeMeterRegistry

Create the child registries first, apply identical common tags, and add them to the composite before registering meters:

```java
import io.micrometer.core.instrument.composite.CompositeMeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

SimpleMeterRegistry simple = new SimpleMeterRegistry();
PrometheusMeterRegistry prometheus =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
CompositeMeterRegistry composite = new CompositeMeterRegistry();
composite.config().commonTags("service", "checkout");
composite.add(simple);
composite.add(prometheus);

CheckoutMetrics metrics = new CheckoutMetrics(composite);
```

`commonTags` is configured on the composite before creating meters. Tags are attached to the shared meter identity and fanned out to both child registries. In a Spring Boot application, common tags are usually configured centrally via `MeterRegistryCustomizer` or properties; the lab configures them directly to make the data flow easy to see.

Registering child registries before creating meters keeps the lab lifecycle clear. When adding or removing registries in a running application, understand how composite handles already-registered meters and test that behavior with your exact Micrometer version.

## 7. Record the Same Dataset Once

Simulate three successful checkouts:

```java
metrics.checkoutAccepted();
metrics.checkoutSucceeded();

metrics.recordProcessing(120, TimeUnit.MILLISECONDS);
metrics.recordPayloadSize(512);

metrics.checkoutAccepted();
metrics.checkoutSucceeded();
metrics.recordProcessing(250, TimeUnit.MILLISECONDS);
metrics.recordPayloadSize(4_096);

metrics.checkoutAccepted();
metrics.checkoutSucceeded();
metrics.recordProcessing(800, TimeUnit.MILLISECONDS);
metrics.recordPayloadSize(8_192);

metrics.updateQueueDepth(7);
```

Semantically expected results:

- 3 accepted checkouts.
- 3 checkouts with outcome `success`.
- Timer has 3 observations, total time 1,170 ms, equivalent to 1.17 seconds.
- DistributionSummary has 3 observations, total size 12,800 bytes.
- Gauge returns 7 at read time.

Composite forwards each update to both `SimpleMeterRegistry` and `PrometheusMeterRegistry`. The application does not call `increment()` twice for each registry.

## 8. Write a Test Comparing Both Registries

The following test combines setup, recording data, and assertions. In a project, place `CheckoutMetrics` in main sources and the test under `src/test/java`.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.composite.CompositeMeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;

class MultiRegistryContractTest {
    @Test
    void sendsSameMeasurementsToSimpleAndPrometheusRegistries() {
        try (SimpleMeterRegistry simple = new SimpleMeterRegistry();
             PrometheusMeterRegistry prometheus =
                     new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
             CompositeMeterRegistry composite = new CompositeMeterRegistry()) {

            composite.config().commonTags("service", "checkout");
            composite.add(simple);
            composite.add(prometheus);

            CheckoutMetrics metrics = new CheckoutMetrics(composite);
            metrics.checkoutAccepted();
            metrics.checkoutSucceeded();
            metrics.recordProcessing(120, TimeUnit.MILLISECONDS);
            metrics.recordPayloadSize(512);

            metrics.checkoutAccepted();
            metrics.checkoutSucceeded();
            metrics.recordProcessing(250, TimeUnit.MILLISECONDS);
            metrics.recordPayloadSize(4_096);

            metrics.checkoutAccepted();
            metrics.checkoutSucceeded();
            metrics.recordProcessing(800, TimeUnit.MILLISECONDS);
            metrics.recordPayloadSize(8_192);

            metrics.updateQueueDepth(7);

            assertThat(simple.get("business.checkout.accepted")
                    .tag("service", "checkout")
                    .counter().count()).isEqualTo(3.0);
            assertThat(prometheus.get("business.checkout.accepted")
                    .tag("service", "checkout")
                    .counter().count()).isEqualTo(3.0);

            assertThat(simple.get("business.checkout.results")
                    .tags("service", "checkout", "outcome", "success")
                    .counter().count()).isEqualTo(3.0);
            assertThat(prometheus.get("business.checkout.results")
                    .tags("service", "checkout", "outcome", "success")
                    .counter().count()).isEqualTo(3.0);

            assertThat(simple.get("business.checkout.processing.duration")
                    .tags("service", "checkout", "outcome", "success")
                    .timer().count()).isEqualTo(3L);
            assertThat(prometheus.get("business.checkout.processing.duration")
                    .tags("service", "checkout", "outcome", "success")
                    .timer().count()).isEqualTo(3L);

            assertThat(simple.get("business.checkout.processing.duration")
                    .tags("service", "checkout", "outcome", "success")
                    .timer().totalTime(TimeUnit.MILLISECONDS)).isEqualTo(1_170.0);
            assertThat(prometheus.get("business.checkout.processing.duration")
                    .tags("service", "checkout", "outcome", "success")
                    .timer().totalTime(TimeUnit.MILLISECONDS)).isEqualTo(1_170.0);

            assertThat(simple.get("business.checkout.payload.size")
                    .tag("service", "checkout")
                    .summary().count()).isEqualTo(3L);
            assertThat(simple.get("business.checkout.payload.size")
                    .tag("service", "checkout")
                    .summary().totalAmount()).isEqualTo(12_800.0);
            assertThat(prometheus.get("business.checkout.payload.size")
                    .tag("service", "checkout")
                    .summary().count()).isEqualTo(3L);
            assertThat(prometheus.get("business.checkout.payload.size")
                    .tag("service", "checkout")
                    .summary().totalAmount()).isEqualTo(12_800.0);

            assertThat(simple.get("business.checkout.queue.depth")
                    .tag("service", "checkout")
                    .gauge().value()).isEqualTo(7.0);
            assertThat(prometheus.get("business.checkout.queue.depth")
                    .tag("service", "checkout")
                    .gauge().value()).isEqualTo(7.0);

            String exposition = prometheus.scrape();
            assertThat(exposition)
                    .contains("business_checkout_processing_duration_seconds_bucket")
                    .contains("service=\"checkout\"")
                    .contains("outcome=\"success\"")
                    .contains("le=\"0.3\"");
        }
    }
}
```

The test verifies that a single instrumentation produces equivalent data in both registries. `SimpleMeterRegistry` lets you read values directly in memory; `PrometheusMeterRegistry` also provides a meter API for inspection prior to scraping.

## 9. Read Exposition and Compare Naming Conventions

Micrometer keeps the logical name in code, such as `business.checkout.processing.duration`. The Prometheus registry converts names according to Prometheus conventions, replacing dots with underscores and adding the Timer's base unit. Therefore, the exposition has names like:

```text
business_checkout_processing_duration_seconds_count
business_checkout_processing_duration_seconds_sum
business_checkout_processing_duration_seconds_max
business_checkout_processing_duration_seconds_bucket
```

Counters may be exported with a `_total` suffix; a DistributionSummary with base unit `bytes` may be exported with a `_bytes` suffix. Gauges typically lack a unit suffix if the naming convention does not append a unit.

Retrieve raw exposition in a test:

```java
String exposition = prometheus.scrape();
System.out.println(exposition);
```

Check the key elements:

```java
assertThat(exposition)
        .contains("business_checkout_processing_duration_seconds_bucket")
        .contains("business_checkout_processing_duration_seconds_count")
        .contains("service=\"checkout\"")
        .contains("outcome=\"success\"")
        .contains("le=\"0.3\"");
```

Do not require string names in every backend to be identical to the names in code. The contract must preserve semantics, units, and tags; naming conventions can translate logical names into the format required by each backend. When debugging, always cross-reference the name in code with the raw exposition name instead of guessing visually from a dashboard.

## 10. Compare Timer Units and Values

Timers measure duration and Micrometer normalizes units per registry. In the Java API, you can read the same timer in any `TimeUnit`:

```java
double millis = timer.totalTime(TimeUnit.MILLISECONDS);
double seconds = timer.totalTime(TimeUnit.SECONDS);
```

With the lab data:

| Reading method | Expected value |
| --- | ---: |
| Count | 3 |
| Total time (milliseconds) | 1,170 |
| Total time (seconds) | 1.17 |
| Max (milliseconds) | 800 |

Prometheus exposition uses seconds for Timers, so `_sum` corresponds to roughly `1.17`. Do not directly compare the number `1.17` in Prometheus with `1170` from an API reading milliseconds and conclude the data is skewed. Convert to the same unit before comparing.

For DistributionSummary, values are not automatically converted to seconds. In this lab, payloads are recorded in bytes, so `totalAmount()` is 12,800 bytes and Prometheus naming conventions may include `_bytes` in the metric name.

## 11. Compare Histogram Buckets and SLO Boundaries

The Timer is configured with SLOs of 100 ms, 300 ms, and 1 second. With the three observations 120 ms, 250 ms, and 800 ms, the expected observation counts in cumulative buckets are:

| Bucket `le` | Cumulative count |
| --- | ---: |
| 0.1 seconds | 0 |
| 0.3 seconds | 2 |
| 1.0 seconds | 3 |
| `+Inf` | 3 |

Prometheus buckets are cumulative counters. `le="0.3"` includes both the 120 ms and 250 ms observations; not just observations between 100 ms and 300 ms.

With histograms, you can compute p95 in Prometheus:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(business_checkout_processing_duration_seconds_bucket[5m])
  )
)
```

And calculate the percentage of checkouts completing within 300 ms:

```promql
sum(rate(business_checkout_processing_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(business_checkout_processing_duration_seconds_count[5m]))
```

In a small lab, `rate()` may not return data yet because there are not enough scrape samples and elapsed time. Inspect the raw exposition first to confirm buckets; PromQL requires data scraped by Prometheus across multiple points in time.

`SimpleMeterRegistry` provides count, total time, and max, but does not represent Prometheus exposition. Use the target registry to verify buckets. Do not assume two registries share the same capabilities merely because they receive the same Timer builder.

## 12. Reconcile Each Meter Type

| Meter | Simple registry | Prometheus registry | What to reconcile |
| --- | --- | --- | --- |
| Counter | Cumulative count in process | Counter series, usually with `_total` suffix | One event increments once in each registry |
| Timer | Count, total time, max, and in-memory supported stats | `_count`, `_sum`, `_max`, buckets if enabled | Same observation count; convert units before comparing |
| DistributionSummary | Count, total amount, max | Count/sum/max and buckets if adapter supports | Raw values and base unit must align |
| Gauge | Reads value from observed object | Gauge series in exposition | Same object state at scrape/read time |

Registries are not byte-for-byte clones of each other. Each registry translates meters into the format and data types understood by its backend. Compare semantics and equivalent quantities rather than just string names or field counts in exposition.

## 13. Differences When Adding Push or Step-Based Registries

Both registries in the lab are convenient for reading cumulative data. In real environments, push registries like Datadog or certain step-based backends aggregate data periodically. In those cases, exported Counters or Timers may represent a delta for a single step rather than a cumulative total since process startup.

For example, a cumulative registry might hold a total of 100 checkouts; a step-based registry for the current step exports only the 12 new checkouts that occurred in that interval. The two numbers do not contradict each other: they have different temporalities.

When adding a step-based registry, verify:

- What step interval is configured.
- At what boundary batches are published.
- Whether Counters are exported as cumulative or delta.
- Whether backend queries expect `rate`, per-step sum, or another aggregation.
- How Timer histograms/percentiles are supported by the backend.
- Whether shutdown publishes the final batch or drops data not yet reaching the next step.

Do not compare a step registry's current number with `SimpleMeterRegistry`'s cumulative total without normalizing to the same time interval. To reconcile accurately, choose the same time window and aggregation semantics.

## 14. Avoid Double Recording When Using Multiple Registries

`CompositeMeterRegistry` already fans out each update. If code writes to both the composite and a child registry directly, data in that child registry will be doubled.

Wrong example:

```java
Counter counter = composite.counter("business.checkout.accepted");
counter.increment();

// Do not also do this for the same event:
simple.counter("business.checkout.accepted").increment();
```

The first `increment()` was already forwarded to `simple` and other child registries. The second increments `simple` an extra time while Prometheus increments only once.

A data source can also be scraped or ingested twice if the same registry is exposed via multiple targets and a dashboard sums both targets. In deployment, ensure each registry/backend has one clearly identified pipeline and do not sum two copies of the same source as if they were two separate business instances.

## 15. Control Common Tags, Filters, and Meter Identity

Meter identity is determined by name, type, and tag set. When multiple registries receive data, agree on platform tags such as `service`, `environment`, and `region` if backends need to compare along the same dimensions.

However, each registry may have its own `MeterFilter`. A filter can:

- Deny a meter in one registry while allowing it in another.
- Add or normalize tags.
- Rename meters.
- Configure different distribution statistics.

This can be intentional, but should be documented. If one registry is missing a meter, check filters and common tags before suspecting `CompositeMeterRegistry` failed to fan out.

Do not add dynamic tags solely to distinguish backends. The registry is already an export boundary; if you need to distinguish sources, use backend configuration or centrally managed stable labels. Do not add `registryId` or unbounded hostnames to every meter if doing so increases cardinality unnecessarily.

## 16. Extension Exercises

After basic tests pass, make the following changes and document the results:

### Exercise A — Add More Outcomes

Add `rejected` and `timeout` to the `business.checkout.results` Counter using an enum. Verify both registries have identical counts for each outcome. Confirm tag values stay strictly within the documented vocabulary.

### Exercise B — Change Common Tags

Add `environment=staging` to the composite's common tags before meters are registered. Verify the tag appears in the Simple registry and Prometheus exposition. Then apply a separate `MeterFilter` on one child registry to add or normalize a tag, and observe the difference.

### Exercise C — Disable Histograms on One Registry

Create an appropriate filter/configuration on one child registry so histograms are not exported there, while the other registry still has buckets. Explain why the same logical Timer can have different export capabilities.

### Exercise D — Add a Third Registry

Add another registry without changing the `CheckoutMetrics` class. Simply register that registry into the composite. Compare name, unit, temporality, and distribution support against the adapter documentation.

### Exercise E — Measure Cardinality Impact

Add a `channel` tag with three fixed values. Calculate the maximum number of series per meter. Then try adding a unique ID per checkout and explain the impact on series count, ingest cost, and queries.

### Exercise F — Reconcile Step Intervals

Replace or add a step-based registry in a test environment. Record several checkouts across two steps, inspect publish timestamps, and explain why step-exported values differ from cumulative totals in the Simple registry.

## 17. Completion Criteria

The exercise meets requirements when:

- [ ] `CheckoutMetrics` depends only on `MeterRegistry`.
- [ ] `CompositeMeterRegistry` has at least two child registries.
- [ ] One business write updates both registries exactly once.
- [ ] Counters have identical counts and tag values in both registries.
- [ ] Timers have identical counts and total time after converting to the same unit.
- [ ] DistributionSummary has identical count and total amount.
- [ ] Gauges read the same current value from the referenced object.
- [ ] Prometheus exposition has the expected metric names, labels, and SLO buckets.
- [ ] Differences in naming conventions and units can be explained.
- [ ] Cumulative vs. step/delta temporality can be explained.
- [ ] No duplicate direct writes to child registries exist.
- [ ] Tag vocabulary and cardinality are controlled.

## 18. Common Errors and Troubleshooting

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Only one registry has the meter | Child not added yet, filter denied it, or meter registered before config | Check setup order, filters, and common tags |
| Count in one registry is doubled | Code writes to both composite and child registry | Write only through the single shared registry |
| Metric names differ | Backend naming convention | Cross-reference logical names and raw exposition |
| Timer sums differ | Read in different units or registries use different temporality | Convert units and align time windows |
| Histogram buckets missing | Registry/backend unsupported or not configured | Check builder, filters, and exposition adapter |
| Gauge disappears or stays constant | Object garbage collected or code does not update state | Keep strong reference and update the observed object |
| `service` tag exists in only one registry | Inconsistent common tags or filter alters tags | Configure common tags on composite before registering meters; inspect child filters |
| Step metrics differ from cumulative | Different temporality and step interval | Compare over matching intervals and semantics |
| Prometheus query has no data immediately | Insufficient scrape samples or range too short | Inspect raw scrape and wait for sufficient query window |
| Series count spikes after adding a tag | High-cardinality tag values | Limit vocabulary or remove tag from metrics |

## 19. Practical Deployment Workflow

When introducing multi-registry setups to a service, follow this order:

1. Identify backends and the purpose of each backend.
2. Define a shared meter contract: name, type, unit, tags, semantics, and distribution.
3. Create child registries with appropriate naming conventions, common tags, filters, and export settings.
4. Register child registries into `CompositeMeterRegistry`.
5. Inject the composite via `MeterRegistry` into instrumentation.
6. Test fan-out using an in-memory registry and exposition tests for critical backends.
7. Reconcile units, temporality, histogram capabilities, and naming conventions.
8. Check cardinality, batch sizes, scrape/publish intervals, and ingest cost.
9. Monitor export errors separately per backend.
10. Document which backend is the primary source for dashboards/alerts to avoid double-counting data.

## References

- [Micrometer: Composite Meter Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer: Meter Registry and Meter Types](https://docs.micrometer.io/micrometer/reference/concepts/meters.html)
- [Micrometer: Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Micrometer: Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
