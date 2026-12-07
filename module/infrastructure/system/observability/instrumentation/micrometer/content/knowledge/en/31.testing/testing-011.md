# Testing Scrape Content or Exported Data Instead of Only Reading Registry Values

A test calling `registry.get("...").counter().count()` only proves that the in-memory meter holds the expected value. It does not prove that the registry can serialize the meter into a format the backend understands, metric names and units are normalized properly, tags are exported, histograms have buckets, the HTTP endpoint works, or the exporter delivers data successfully.

For the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, instrumentation testing must cross the exact boundary used by the monitoring system. If production uses Prometheus, inspect Prometheus exposition or the `/actuator/prometheus` endpoint. If production uses OTLP, inspect the payload received by the Collector and the data after the pipeline. Registry values remain useful for unit tests, but they do not replace scrape/export testing.

## 1. Layers of Metrics Testing

Testing can be divided into four layers. Each layer answers a different question:

| Layer | Subject under test | Evidence obtained |
| --- | --- | --- |
| Meter API | Counter, Timer, Gauge, and source state | In-registry values, counts, total time, or gauge values are right. |
| Registry exposition | `PrometheusMeterRegistry.scrape()` or equivalent export API | Name, type, unit, labels, samples, and buckets are serialized properly. |
| HTTP endpoint | `/actuator/prometheus` or corresponding management endpoint | Endpoint is exposed and returns the right status and formatted body. |
| Export pipeline | OTLP exporter, Collector, agent, or test backend | Data actually traverses transport and is interpreted properly by the receiver. |

Not every test needs to run a production backend. Unit tests can inspect registry exposition; integration tests can run a Collector or test receiver. What matters is selecting the layer sufficient to verify the contract the application relies on.

## 2. Why Reading Only Registry Values Is Not Enough

For example:

```java
Counter counter = registry.counter("shop.orders.created", "channel", "web");
counter.increment(3.0);

assertThat(counter.count()).isEqualTo(3.0);
```

This assertion does not catch bugs in the export layer:

- Naming conventions can rename `shop.orders.created` to a different name in Prometheus.
- Counters can be exported with a `_total` suffix or registry-specific naming rules.
- Tag keys/values can be normalized or escaped.
- Timers can be represented as count, sum, max, and histogram buckets.
- Time units can be converted to seconds when exporting to Prometheus.
- Meters can be denied or have their IDs changed by a `MeterFilter`.
- Endpoints may not be exposed or may be blocked by security.
- Exporters may send to the wrong endpoint, use the wrong content type, or fail due to connection errors.

Thus, tests reading the registry are useful at the meter layer, but must be supplemented with exposition or export tests to verify externally observable behavior.

## 3. Testing Prometheus Exposition Directly

With a Prometheus registry, `PrometheusMeterRegistry.scrape()` returns exposition text readable by Prometheus. This checks naming conventions, types, and labels without starting an HTTP server.

Example testing a Counter:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class PrometheusScrapeTest {
    @Test
    void exportsCounterWithPrometheusNameAndLabels() {
        try (PrometheusMeterRegistry registry =
                     new PrometheusMeterRegistry(PrometheusConfig.DEFAULT)) {
            Counter.builder("shop.orders.created")
                    .tag("channel", "web")
                    .tag("result", "success")
                    .register(registry)
                    .increment(3.0);

            String exposition = registry.scrape();

            assertThat(exposition)
                    .contains("# TYPE shop_orders_created_total counter");

            String sample = Arrays.stream(exposition.split("\n"))
                    .filter(line -> line.startsWith("shop_orders_created_total{"))
                    .findFirst()
                    .orElseThrow(AssertionError::new);

            assertThat(sample)
                    .contains("channel=\"web\"")
                    .contains("result=\"success\"")
                    .endsWith("3.0");
        }
    }
}
```

This snippet illustrates Micrometer versions using the `io.micrometer.prometheusmetrics` package. Some older Micrometer versions use `io.micrometer.prometheus`; use the package and artifact matching the version managed by Spring Boot. Sample names in tests are part of the chosen registry/version contract, so adjust expectations intentionally when upgrading versions.

This test verifies actual output from `scrape()`: metric type, normalized name, labels, and sample value. It checks far more than whether the Counter inside the registry equals 3.

## 4. Testing Timers, Units, and Histograms

A Timer can be exported as multiple samples. In Prometheus, a timer typically generates `count` and `sum`; when histograms are enabled, output also includes `bucket`. Durations are normally normalized to seconds.

```java
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

Timer.builder("shop.checkout.duration")
        .publishPercentileHistogram()
        .register(registry)
        .record(250, TimeUnit.MILLISECONDS);

String exposition = registry.scrape();
assertThat(exposition)
        .contains("shop_checkout_duration_seconds_count")
        .contains("shop_checkout_duration_seconds_sum")
        .contains("shop_checkout_duration_seconds_bucket");
```

When checking histograms, do not assert only the existence of a count sample. Verify:

- Metric type is exported as histogram per registry convention.
- Sample count increases by the right number of recordings.
- Sum reflects the normalized unit, e.g. 250 ms equals 0.25 seconds.
- Bucket samples exist if histograms are enabled.
- Tag sets match across all samples belonging to the same meter.
- No unexpected buckets or tag values appear.

Bucket boundaries may change when percentile histogram settings or registry versions change. If buckets are a dashboard/alert contract, assert key boundaries explicitly; otherwise, check that histograms are exported and count/sum are right to avoid tests depending on ordering or the entire exposition string.

## 5. Testing DistributionSummary and Units

`DistributionSummary` is typically used for non-time quantities such as bytes, payload size, or item counts. Declare the base unit explicitly and inspect the exported output:

```java
import io.micrometer.core.instrument.DistributionSummary;

DistributionSummary payload = DistributionSummary.builder("app.payload.size")
        .baseUnit("bytes")
        .publishPercentileHistogram()
        .register(registry);
payload.record(4096);

String exposition = registry.scrape();
assertThat(exposition)
        .contains("app_payload_size_bytes_count")
        .contains("app_payload_size_bytes_sum");
```

Example names with the `_bytes` suffix depend on the Prometheus registry naming convention and version. Inspect actual output from your project's registry before locking in expected names. Do not arbitrarily change unit labels in dashboards without converting values accordingly.

## 6. Checking Tag Escaping and Dynamic Values

Tag values are serialized according to backend rules. In Prometheus exposition, special characters inside label values must be escaped. Output tests can verify label values retain their semantic content without breaking exposition syntax.

Do not build tags from trace IDs, user IDs, order IDs, full URLs, or exception messages. Tests should include cases proving tags are normalized to a finite set of values, such as `route=/orders/{id}` and `result=error`.

Example test for normalized tags:

```java
Counter.builder("shop.http.requests")
        .tag("route", "/orders/{id}")
        .tag("result", "success")
        .register(registry)
        .increment();

String exposition = registry.scrape();
assertThat(exposition)
        .contains("route=\"/orders/{id}\"")
        .contains("result=\"success\"");
```

When checking cardinality, you can feed multiple distinct inputs sharing the same route template and assert the registry holds only one meter identity for that group, while also asserting the output does not contain specific IDs.

## 7. Testing MeterFilter in Exported Output

`MeterFilter` can deny meters, alter IDs, or adjust distribution settings. Tests that only read meters before filtering or inspect builders are insufficient to verify the final output.

Example registry denying meters with an internal prefix:

```java
import io.micrometer.core.instrument.config.MeterFilter;

PrometheusMeterRegistry registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
registry.config().meterFilter(MeterFilter.denyNameStartsWith("internal."));

Counter.builder("internal.cache.refresh").register(registry).increment();
Counter.builder("shop.orders.created").register(registry).increment();

String exposition = registry.scrape();
assertThat(exposition).doesNotContain("internal_cache_refresh");
assertThat(exposition).contains("shop_orders_created_total");
```

Results must be verified in the final exposition. Note that filters may be configured in the application context or on specific registries; tests must use the right registry and configuration order matching production.

## 8. Testing `/actuator/prometheus` Endpoint with Spring Boot

Unit tests calling `scrape()` do not prove the HTTP endpoint is exposed. A Spring Boot integration test can verify the path from meters in the application context to the HTTP response.

Dependencies require Actuator and the Prometheus registry:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Expose the endpoint in tests:

```yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - prometheus
```

Integration test example:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.hamcrest.Matchers.containsString;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties =
        "management.endpoints.web.exposure.include=prometheus")
@AutoConfigureMockMvc
class PrometheusEndpointTest {
    @Autowired MockMvc mockMvc;
    @Autowired MeterRegistry registry;

    @Test
    void exposesRegisteredMetricAsPrometheusText() throws Exception {
        registry.counter("test.export.visible", "kind", "sample").increment(2.0);

        mockMvc.perform(get("/actuator/prometheus"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("test_export_visible_total")))
                .andExpect(content().string(containsString("kind=\"sample\"")));
    }
}
```

This test verifies that the endpoint returns a body containing the registered metric. If the application enables Spring Security, configure test authentication or the appropriate security chain. If the management server runs on a separate port, uses a custom base path, or is protected at the network layer, test against the actual deployment configuration.

Do not assert only HTTP 200. A response can be valid yet lack metrics because meters were filtered out, the wrong registry was used, or the endpoint serves a different registry. Assert a metric with a distinctive name and label.

## 9. Testing OTLP via Collector or Test Receiver

OTLP is a push protocol. Calling `registry.get(...)` does not verify OTLP payloads, endpoint URLs, content types, resource attributes, temporality, or that the Collector received data. For OTLP, integration tests should verify against a real receiver or a mock receiver capable of recording requests.

A test pipeline can run OpenTelemetry Collector with an OTLP/HTTP receiver and a Prometheus exporter to inspect data after the Collector receives and forwards it:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

exporters:
  prometheus:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [prometheus]
```

In the test profile, configure the OTLP registry to send to this receiver. After creating meters and waiting an export cycle, scrape the Prometheus endpoint exposed by the Collector and verify the metric arrived. This checks multiple layers: OTLP serialization, HTTP transport, receiver, pipeline, and mapping to exposition.

Example properties commonly used in Spring Boot:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://localhost:4318/v1/metrics
        step: 1s
```

Property names and exporter configuration must be verified against your project's Spring Boot/Micrometer version. Only use short step intervals in tests to reduce wait time; production must pick an interval suited to traffic and cost. Use Awaitility or bounded-timeout polling to wait for metrics to appear instead of relying on a fixed `Thread.sleep()`.

### 9.1. What to Check in an OTLP Pipeline

- Receiver receives requests at the right endpoint and returns a success status.
- Content type and payload match the configured OTLP transport.
- Resource attributes such as `service.name` are present and accurate.
- Metric name, unit, type, and attributes match expectations.
- Sum temporality is cumulative or delta as configured.
- Histogram count, sum, and bucket data are preserved through the pipeline.
- Collector does not drop metrics due to processors/filters or memory limiters.
- Collector-side exporter forwards data to the test backend.

Protobuf payloads should not be compared as fixed byte sequences. Decode into the OTLP data model or verify at the receiver/exported exposition so tests focus on semantics.

## 10. Testing Export Cycles and Asynchronous Data

With push registries, meters may not be exported the instant `increment()` or `record()` runs. The registry may batch data per step and send on the next cycle. Tests must account for this timing.

Principles:

- Configure a test step that is short yet sufficient for pipeline processing.
- Wait on a condition until data appears with a bounded timeout.
- Stop the registry or application context cleanly along its lifecycle so schedulers do not leak.
- Do not assume calling `close()` always flushes data identically across all registries; check the contract of the exporter in use.
- Distinguish when a meter is recorded from when the exporter sends and the backend ingests.
- If the test uses a queue/batch processor, wait for the batch to be processed before asserting.

With pull registries such as Prometheus, `scrape` reads the current snapshot, so you usually do not wait for a push step. Even so, meters must be registered and updated before the endpoint is called.

## 11. Testing Export Content by Contract, Avoiding Brittle Snapshots

Full exposition text can change metric ordering, comments, HELP text, or samples when upgrading registry versions. A verbatim snapshot of an entire endpoint often breaks even when semantics are unchanged.

Assert the parts belonging to the application's contract:

- Metric name after the chosen naming convention.
- Important metric types such as counter or histogram.
- Label keys/values required for queries and alerts.
- Sample units and scaling.
- Known counts/sums or sample values.
- Bucket or percentile data if dashboards depend on them.
- Resource attributes and temporality when testing OTLP.

Avoid asserting whole-line ordering or exact timer durations. For durations, check within a reasonable range or verify only count and unit if timing values vary.

## 12. Verifying Unwanted Data Is Not Exported

Export tests should also check what must not be exported:

- No user IDs, emails, order IDs, or trace IDs in metric labels.
- No URLs containing path IDs or dynamic query strings.
- No exception messages or payload contents as labels.
- Meters denied by filters do not appear in exposition.
- Tag values outside an allowlist are normalized to `other` or dropped per policy.
- No sensitive resource attributes in OTLP payloads.

These checks protect cardinality and prevent accidentally leaking sensitive data into metrics systems. Do not test only that expected metrics appear; test forbidden-data constraints as well.

## 13. Testing Multiple Registries and Composite Registries

Spring Boot may configure a `CompositeMeterRegistry` containing one or more child registries. A test that simply injects `MeterRegistry` and reads values may be inspecting the composite registry in memory without proving child registries actually export.

When using a composite registry:

1. Verify the child registry for the desired backend exists in the application context.
2. Create meters via the injected registry the same way production does.
3. Inspect the exposition or receiver of the child registry.
4. Verify filters are attached to the right registry rather than only another registry.
5. Test behavior when a child registry fails or is removed from the composite.

Do not use `SimpleMeterRegistry` as a stand-in for Prometheus or OTLP registries in export tests. The simple registry is useful for unit-testing values, but it performs no protocol export.

## 14. Separating Unit Tests from Export Integration Tests

| Test | Recommended tool | What it cannot prove |
| --- | --- | --- |
| Verify increment/record logic | `SimpleMeterRegistry` | Naming conventions or transport. |
| Verify Prometheus serialization | `PrometheusMeterRegistry.scrape()` | HTTP endpoint and network scraping. |
| Verify Actuator endpoint | `MockMvc` or `WebTestClient` | External Prometheus server ingested data. |
| Verify OTLP transport | Mock receiver or test Collector | Production backend is healthy. |
| Verify end-to-end | Collector/backend in test environment | Does not replace production operational monitoring. |

Keep unit tests fast and stable. Run export integration tests whenever changing registries, naming conventions, filters, histogram settings, exporters, or Spring Boot Actuator setup.

## 15. Troubleshooting Failing Scrape/Export Tests

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Registry value is right yet scrape lacks metric | Meter filtered out or wrong exposition registry | Inspect filters and call `scrape()` on the right registry. |
| Sample name differs from expected | Naming convention or version changed | Print output and check registry convention. |
| Label is missing | Tag not attached or stripped by filter | Check meter ID and exposition output. |
| Timer lacks buckets | Histogram not enabled or unsupported config in registry | Check distribution config and output type. |
| Endpoint returns 404 | Actuator not exposed or missing Prometheus registry | Check dependencies and management exposure. |
| Endpoint returns 401/403 | Security policy blocks access | Configure test authentication and permissions. |
| OTLP receiver receives no data | Wrong endpoint, protocol, or export step has not fired | Check URL, exporter logs, and wait conditionally. |
| OTLP has data yet different unit | Unit conversion or Collector/backend mapping | Inspect payload and post-pipeline data model. |
| Metrics not exported with composite registry | Child registry misconfigured or different filters | Inspect child registries and test export individually. |

When failures occur, trace the path in order: was the meter recorded, which registry owns the meter, does exposition contain the sample, does the endpoint return that body, does the exporter send it, and does the receiver receive it. This isolates the failing layer without confusing a valid registry value with a successful export.

## 16. Checklist for Testing Scrape Content or Exported Data

- [ ] Unit tests verify recording logic for Counter, Gauge, Timer, and DistributionSummary.
- [ ] Backend-matching registry is used to verify serialization.
- [ ] `scrape()` or actual export API is invoked, not only reading meter values.
- [ ] Metric names are verified after naming conventions.
- [ ] Metric types, units, labels, and sample values are verified.
- [ ] Count/sum/buckets are checked when using Timer or DistributionSummary histograms.
- [ ] `MeterFilter` impact is verified in final output.
- [ ] Actuator endpoint integration tests exist if production scrapes over HTTP.
- [ ] For OTLP, verify receiver gets payloads and pipeline preserves resources, units, attributes, and temporality.
- [ ] Step-based push/export is awaited using bounded-timeout conditions.
- [ ] Unwanted data and cardinality constraints are checked.
- [ ] Full exposition snapshots are avoided unless ordering or comments are part of the contract.
- [ ] Export tests run whenever registries, exporters, filters, or histogram settings change.

Scrape/export testing must verify what the backend actually receives. `SimpleMeterRegistry` and assertions on `registry.get(...)` remain essential for unit tests, yet they do not catch errors in serialization, naming conventions, units, labels, histograms, endpoints, or transport. Use a Prometheus registry to verify exposition, Actuator integration tests to verify HTTP scraping, and a test Collector/receiver to verify OTLP. When tests validate data contracts instead of fragile snapshots, the application can evolve its implementation while keeping metric output compatible with dashboards and alerts.
