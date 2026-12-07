# Detecting Tags with Too Many Values Using Version-Available Tooling

Every combination of meter name and tag values can create a separate meter in Micrometer. If a tag accepts nearly unbounded values—such as user IDs, request IDs, or full URLs—the registry can accumulate hundreds of thousands of meters. This increases memory and processing costs inside the application while generating many time series in the monitoring system.

Micrometer provides two related tools serving different purposes:

- `HighCardinalityTagsDetector` detects suspicious patterns by counting meters sharing the same name and alerting when a threshold is exceeded.
- `MeterFilter` enforces limits during meter registration, such as capping the number of distinct values for a tag or the total number of meters.

The detector helps surface issues. Filters protect the registry when registrations must be blocked. Neither replaces fixing instrumentation so that it only emits tags with finite value sets.

## 1. Understanding Tag Cardinality

Cardinality is the number of distinct values a data dimension can take. For metrics, each meter is identified by its name and set of key-value tags. When a tag receives many values, each new value can create another meter.

Example:

~~~java
registry.counter("orders.created", "region", "south").increment();
registry.counter("orders.created", "region", "north").increment();
~~~

The `region` tag has a small, controlled value set. However, if you use customer ID:

~~~java
registry.counter("orders.created", "customerId", customerId).increment();
~~~

Each customer can create a separate meter. When the system serves millions of customers, meter count grows with the number of customers encountered.

Tags commonly at risk of high cardinality:

- User ID, customer ID, account ID.
- Request ID, trace ID, session ID.
- Emails, tokens, or user-supplied input.
- Timestamps or random values.
- URLs with paths containing real IDs, e.g. `/orders/983742`.
- File names or resource names generated dynamically per request.

Tags that typically have low cardinality:

- HTTP method: `GET`, `POST`, `PUT`, `DELETE`.
- HTTP status group: `2xx`, `4xx`, `5xx`.
- Environment: `dev`, `staging`, `prod`.
- Business outcome: `success`, `failure`, `timeout`.
- URI template: `/orders/{id}`.

There is no universal cardinality threshold for every system. A tag with a few dozen values may be fine; several thousand values can already strain resources depending on meter counts, histograms, instance counts, and the backend.

## 2. Meter Count Multiplies Across Tag Combinations

Suppose a meter has three tags:

- `method`: 5 values.
- `status`: 6 values.
- `region`: 8 values.

The theoretical maximum number of combinations is:

\[
5 \times 6 \times 8 = 240
\]

Adding `customerId` with one million values raises the theoretical bound to 240 million combinations. Actual combinations depend on which pairings occur, yet a single unbounded dimension is enough to make the registry grow continuously.

A meter with a histogram can also export multiple time series to the backend. Thus, meter count in the registry and time series stored in the backend are not necessarily equal. Micrometer's detector observes meters in the registry; it does not count all bucket series emitted by exporters.

## 3. Recognizing Symptoms of High Cardinality

Common symptoms include:

1. Meter count in the registry climbs steadily with traffic.
2. A single meter name has thousands of distinct Meter IDs.
3. Heap usage grows alongside meter and tag value counts.
4. Scrape payloads grow larger over time.
5. The backend shows rapidly rising active time series.
6. Metrics storage or query costs climb even though business volume has not grown proportionally.

Look for meter names with many tag variants. For instance, if `http.server.requests` has thousands of meters and the `uri` tag contains concrete paths, instrumentation may be recording full URLs rather than URI templates.

## 4. How Does HighCardinalityTagsDetector Work?

`HighCardinalityTagsDetector` monitors the count of meters sharing the same name within a `MeterRegistry`. When the meter count for a name exceeds a threshold, the detector flags that meter name as potentially having high-cardinality tags.

Process:

1. Retrieve existing meters in the registry.
2. Count meters per meter name.
3. Compare counts against `threshold`.
4. Emit findings to the logger or a custom consumer.

The detector does not know which exact tag key caused the high cardinality. It only reports the suspect meter name and, in newer APIs, the corresponding meter count. After an alert, inspect the tags on meters sharing that name to find the dimension driving growth.

## 5. API Capabilities by Micrometer Version

Check the actual `micrometer-core` version resolved in your application. Spring Boot manages Micrometer versions via dependency management, so the Spring Boot version does not always match the Micrometer version.

| Capability | Version / API |
|---|---|
| `MeterRegistry.Config.withHighCardinalityTagsDetector()` | Available since Micrometer 1.10.0 |
| Factory overload accepting `Function<MeterRegistry, HighCardinalityTagsDetector>` | Available since 1.14.0 |
| High Cardinality Tags Detector documentation | Present in 1.14 docs and newer lines |
| `findFirstHighCardinalityMeterInfo()` | Available since 1.16.0 |
| `HighCardinalityMeterInfo` and structured consumer | Used in the newer Builder API |
| Consumer constructor accepting `Consumer<String>` | Deprecated since 1.16.0; migrate to `Builder.highCardinalityMeterInfoConsumer(...)` |

In Micrometer 1.14–1.15, configuration examples typically used constructors taking the registry, threshold, delay, and meter-name consumer. From 1.16 onward, prefer `Builder` and `HighCardinalityMeterInfo` to receive both meter name and count.

If your project uses a version older than 1.10, do not assume this detector exists. Use `MeterFilter` if the corresponding cap APIs exist in your version, or inventory Meter IDs via registry APIs and check the Javadoc of your actual dependency.

## 6. Enabling the Detector with Default Configuration

In supported versions, you can enable the default detector on a registry:

~~~java
registry.config().withHighCardinalityTagsDetector();
~~~

When registered through `MeterRegistry.Config`, the detector starts and is managed alongside the registry. When the registry closes, the detector is managed with the registry's lifecycle.

This is handy for quick checks in development or production. However, real-world systems usually need tuned thresholds, check intervals, and alerting behaviors tailored to application scale.

## 7. Configuring the Detector for Micrometer 1.16 and Newer

The Builder lets you specify the threshold, delay, and a consumer receiving details of suspected meters:

~~~java
import io.micrometer.core.instrument.HighCardinalityTagsDetector;
import io.micrometer.core.instrument.MeterRegistry;

import java.time.Duration;
import java.util.logging.Logger;

final class CardinalityMonitoring {
    private static final Logger LOGGER =
            Logger.getLogger(CardinalityMonitoring.class.getName());

    static void configure(MeterRegistry registry) {
        registry.config().withHighCardinalityTagsDetector(r ->
                new HighCardinalityTagsDetector.Builder(r)
                        .threshold(1_000)
                        .delay(Duration.ofMinutes(5))
                        .highCardinalityMeterInfoConsumer(info ->
                                LOGGER.warning(
                                        "Potential high cardinality meter "
                                                + info.getName()
                                                + " has "
                                                + info.getCount()
                                                + " meter instances"
                                )
                        )
                        .build()
        );
    }
}
~~~

A threshold of `1_000` and five-minute delay are examples only. Choose thresholds based on normal application meter counts, instance counts, and memory limits. Never raise the threshold just to make warnings vanish.

The consumer receives `HighCardinalityMeterInfo`, exposing:

- `getName()`: name of the meter showing high-cardinality signs.
- `getCount()`: count of meters with that name observed by the detector.

This information does not pinpoint the specific tag key. Use it to narrow down the meter, then inspect tag values across meters with that name.

## 8. Configuring for Micrometer 1.14–1.15

In versions prior to the newer Builder API, you can pass a consumer receiving the meter name:

~~~java
import io.micrometer.core.instrument.HighCardinalityTagsDetector;
import io.micrometer.core.instrument.MeterRegistry;

import java.time.Duration;
import java.util.logging.Logger;

final class LegacyCardinalityMonitoring {
    private static final Logger LOGGER =
            Logger.getLogger(LegacyCardinalityMonitoring.class.getName());

    static void configure(MeterRegistry registry) {
        registry.config().withHighCardinalityTagsDetector(r ->
                new HighCardinalityTagsDetector(
                        r,
                        1_000,
                        Duration.ofMinutes(5),
                        meterName -> LOGGER.warning(
                                "Potential high cardinality meter: " + meterName
                        )
                )
        );
    }
}
~~~

The older consumer receives only the meter name, not an object containing the count. When upgrading to 1.16 or newer, migrate to `Builder` and a consumer accepting `HighCardinalityMeterInfo`.

Do not run multiple detectors concurrently on the same registry without a specific reason. Configuring through the registry already manages the detector lifecycle.

## 9. One-Off Checks in Tests or Investigations

You do not always need a background scheduler running. For a one-off check, create a temporary detector, register test meters, and call `findFirstHighCardinalityMeterInfo()`:

~~~java
import io.micrometer.core.instrument.HighCardinalityTagsDetector;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;

class CardinalityDetectorTest {
    @Test
    void findsMeterWithTooManyTagCombinations() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        try (HighCardinalityTagsDetector detector =
                     new HighCardinalityTagsDetector.Builder(registry)
                             .threshold(10)
                             .build()) {

            for (int i = 0; i < 15; i++) {
                registry.counter(
                        "orders.created",
                        "customerId",
                        String.valueOf(i)
                ).increment();
            }

            Optional<HighCardinalityTagsDetector.HighCardinalityMeterInfo> result =
                    detector.findFirstHighCardinalityMeterInfo();

            assertThat(result).isPresent();
            assertThat(result.get().getName()).isEqualTo("orders.created");
            assertThat(result.get().getCount()).isEqualTo(15);
        }
    }
}
~~~

This API is available from 1.16.0. On older versions, call `findFirst()` to obtain `Optional<String>`:

~~~java
try (HighCardinalityTagsDetector detector =
             new HighCardinalityTagsDetector(
                     registry,
                     10,
                     Duration.ofMinutes(1)
             )) {
    // Register test meters before checking.
    Optional<String> result = detector.findFirst();
    assertThat(result).contains("orders.created");
}
~~~

Always close manually created detectors. The detector owns an internal scheduler; forgetting to close it can leave background threads running in tests or diagnostic tools.

## 10. Periodic Checks in Production

In production, enable the detector through the registry so it runs periodic checks automatically:

~~~java
registry.config().withHighCardinalityTagsDetector(r ->
        new HighCardinalityTagsDetector.Builder(r)
                .threshold(2_000)
                .delay(Duration.ofMinutes(3))
                .highCardinalityMeterInfoConsumer(this::onHighCardinality)
                .build()
);
~~~

The callback can forward alerts to operations tooling or emit structured logs:

~~~java
void onHighCardinality(
        HighCardinalityTagsDetector.HighCardinalityMeterInfo info) {
    LOGGER.warning(
            "Meter cardinality warning: name=" + info.getName()
                    + ", count=" + info.getCount()
    );
}
~~~

Rate-limit logs or use sampling if alerts can repeat. Never create an alert metric with dynamic meter names as tags, because that tag itself could become a new source of cardinality.

## 11. Choosing Meaningful Thresholds

The threshold is an alerting boundary, not a mathematical definition of high cardinality. A small service may need a lower threshold; a large service with many endpoints or valid pools may require a higher threshold.

When choosing a threshold:

1. Measure normal meter counts after startup.
2. Run a workload representative of peak hours.
3. Record meter counts per meter name.
4. Identify meters with valid tag sets that naturally produce larger combination counts.
5. Set the threshold above the valid baseline with reasonable headroom.
6. Track growth over time and adjust thresholds as architecture evolves.

Do not set the threshold excessively high just to avoid alerts. If meter count grows continuously with requests, fix the source generating the tags.

## 12. The Detector Does Not Pinpoint the Offending Tag Key

The detector groups meters by name. Suppose `http.server.requests` has 5,000 meters. Possible causes include:

- The `uri` tag holds 5,000 concrete paths.
- The `tenant` tag holds many tenants.
- Two tags `uri` and `method` produce many combinations.
- Another tag in the instrumentation carries unbounded data.

The detector does not determine which tag is problematic on its own. Inspect the `Meter.Id`s of meters sharing that name:

~~~java
registry.getMeters().stream()
        .filter(meter -> meter.getId().getName().equals("http.server.requests"))
        .forEach(meter -> LOGGER.info(
                meter.getId().getName() + " " + meter.getId().getTags()
        ));
~~~

Run detailed inventories only during investigations, and avoid printing sensitive data such as user IDs or tokens into logs. For large registries, limit sample size and aggregate values before printing.

## 13. Limitations of HighCardinalityTagsDetector

The detector is a heuristic, not a comprehensive analyzer for all causes of memory growth:

| Limitation | Meaning |
|---|---|
| Counts meters sharing a name | Does not directly count distinct values per tag key |
| Reports only the first meter over threshold | You may need to fix meters iteratively and re-check to uncover subsequent issues |
| Misses dynamic meter names | If request IDs are concatenated into meter names, meters split across many distinct names |
| Does not detect below threshold | A growing tag below `threshold` will not alert yet |
| Does not diagnose other memory leaks | Caches, object retention, or thread leaks require other tools |
| Does not measure total backend series | Histograms and exporters can create extra series beyond registry meter count |

Therefore, combine the detector with registry inspections, heap profiling, scrape payloads, and backend active time series monitoring.

## 14. MeterFilter.maximumAllowableTags to Cap One Tag

When you need to protect the registry against a specific tag, use:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()
        )
);
~~~

Parameters:

| Parameter | Meaning |
|---|---|
| `meterNamePrefix` | Applies only to meters whose names start with this prefix |
| `tagKey` | Tag key to cap |
| `maximumTagValues` | Maximum number of distinct values accepted |
| `onMaxReached` | Filter applied once the allowed value count is exceeded |

In this example, at most 100 distinct `uri` tag values are registered for meters matching the prefix. New values exceeding the cap are rejected by `MeterFilter.deny()`.

Denied meters are returned by the registry as NOOP meters. Application code can still call `increment()` or `record()`, yet data written to those meters is discarded.

This is a last-resort safeguard. If critical meters get denied, dashboards may lose data; monitor alerts and fix the underlying instrumentation.

## 15. Logging When MeterFilter Blocks Meters

`MeterFilter.deny()` does not emit warnings on its own. You can supply a custom filter as the action when the cap is reached:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.config.MeterFilterReply;

MeterFilter reportAndDeny = new MeterFilter() {
    @Override
    public MeterFilterReply accept(Meter.Id id) {
        LOGGER.warning(
                "Denied meter after cardinality limit: "
                        + id.getName()
                        + ", uri=" + id.getTag("uri")
        );
        return MeterFilterReply.DENY;
    }
};

registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                reportAndDeny
        )
);
~~~

The action filter can be called for many rejected meters. Use log sampling or a bounded counter to avoid log floods. Never log sensitive tag values or raw IDs.

## 16. MeterFilter.maximumAllowableMetrics for a Registry-Wide Cap

If you need to limit the total number of meters, use:

~~~java
registry.config().meterFilter(
        MeterFilter.maximumAllowableMetrics(10_000)
);
~~~

This filter caps the total number of name and tag combinations registered in the registry. It does not distinguish critical meters from less critical ones. Once the cap is hit, new meters can be rejected regardless of name.

Accordingly:

- Use `maximumAllowableTags` when you know which tag key and meter prefix need protection.
- Use `maximumAllowableMetrics` as a final global safety ceiling.
- Combine whitelist/deny rules if critical meters must be guaranteed registration first.
- Never treat a total-meter cap as a fix for dynamic tags.

## 17. MeterFilter Ordering Matters

Micrometer applies `MeterFilter`s in registration order. `DENY`, `NEUTRAL`, and `ACCEPT` decisions affect subsequent filters:

- `DENY`: do not register the meter.
- `NEUTRAL`: continue evaluating remaining filters.
- `ACCEPT`: accept the meter immediately, skipping subsequent accept filters.

Whitelist example:

~~~java
registry.config()
        .meterFilter(MeterFilter.acceptNameStartsWith("http"))
        .meterFilter(MeterFilter.deny());
~~~

Only meters whose names start with `http` are accepted under this configuration. When combining multiple filters, verify ordering so an early accept filter does not bypass intended caps.

Register filters before binders and services create meters. Filters are not a tool for removing or rewriting meters registered earlier.

## 18. Dropping Unnecessary Tags with ignoreTags

If a high-cardinality tag is unnecessary for analysis, you can strip it:

~~~java
registry.config().meterFilter(
        MeterFilter.forMeters(
                id -> id.getName().startsWith("http.server.requests"),
                MeterFilter.ignoreTags("userId")
        )
);
~~~

In this example, only meters matching the prefix have the `userId` tag removed. Do not apply `ignoreTags("userId")` globally if a tag with the same name carries valid meaning on other meters.

When dropping a tag, multiple distinct Meter IDs can collapse into the same ID and merge under the new identity. This removes slicing by that tag; confirm dashboards and alerts do not depend on the dropped dimension.

## 19. Normalizing Values with replaceTagValues

If you need to preserve grouping information, normalize values to a finite set:

~~~java
registry.config().meterFilter(
        MeterFilter.forMeters(
                id -> id.getName().startsWith("http.server.requests"),
                MeterFilter.replaceTagValues(
                        "uri",
                        uri -> normalizeUri(uri)
                )
        )
);
~~~

A normalization function can transform:

| Raw Value | Normalized Value |
|---|---|
| `/orders/123` | `/orders/{id}` |
| `/orders/987` | `/orders/{id}` |
| `/customers/42` | `/customers/{id}` |
| Unrecognized path | `OTHER` |

Example function:

~~~java
String normalizeUri(String uri) {
    if (uri.matches("/orders/[0-9]+")) {
        return "/orders/{id}";
    }
    if (uri.matches("/customers/[0-9]+")) {
        return "/customers/{id}";
    }
    return "OTHER";
}
~~~

Only use normalization patterns matching real URL structures. For HTTP server instrumentation, prefer obtaining URI templates directly from the router/framework at the instrumentation source instead of trying to rewrite URLs after meter creation.

Hashing IDs does not solve cardinality: one million distinct IDs still yield one million distinct hashes. Truncating strings by length does not guarantee a finite value set either.

## 20. Distinguishing Low-Cardinality and High-Cardinality in Observation

When using Micrometer `Observation`, metadata is marked as low or high cardinality:

~~~java
Observation.createNotStarted("orders.lookup", registry)
        .lowCardinalityKeyValue("operation", "lookup")
        .highCardinalityKeyValue("customerId", customerId)
        .observe(() -> orderService.lookup(customerId));
~~~

Meaning:

- Low-cardinality key-values can be used as metric tags.
- High-cardinality key-values are not used to record metrics by `DefaultMeterObservationHandler`.
- Tracing handlers can attach high-cardinality values as span attributes.

This is the right approach when specific IDs are needed in traces yet unsuitable for creating time series. Never move `customerId` into low-cardinality just to export it into metrics.

## 21. Checking Tag Cardinality in Instrumentation Tests

Do not test the detector only with synthetic meters. Write integration tests invoking real instrumentation with varied inputs:

1. Create a `SimpleMeterRegistry`.
2. Attach a detector with a low threshold for fast testing.
3. Call endpoints/services with multiple URIs or customer IDs.
4. Check whether the detector flags any suspect meters.
5. If flagged, fix the instrumentation to normalize tags.
6. Re-run the test and verify it stays below threshold.

Simple test example:

~~~java
@Test
void requestInstrumentationUsesTemplatedUri() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    for (int id = 1; id <= 50; id++) {
        registry.timer(
                "http.server.requests",
                "method", "GET",
                "uri", "/orders/{id}",
                "status", "200"
        ).record(Duration.ofMillis(10));
    }

    assertThat(registry.getMeters())
            .filteredOn(meter ->
                    meter.getId().getName().equals("http.server.requests"))
            .hasSize(1);
}
~~~

This test proves requests with different IDs share the same URI template and create only one meter for that tag combination. You can combine it with the detector to check other meters in the same registry.

## 22. Monitoring Both the Registry and the Backend

The detector counts meters inside the application's registry. The backend may see a larger number of series because:

- `Timer` histograms emit multiple bucket series.
- `DistributionSummary` emits bucket or percentile series.
- Multiple instances export the same meters.
- Exporters rename or add dimensions per backend rules.

Therefore, observe both layers:

| Layer | Tools |
|---|---|
| Application | `HighCardinalityTagsDetector`, `MeterRegistry` meter count, heap profiles |
| Exporter/backend | Scrape payloads, active series, ingestion rate, cardinality dashboards |

If the detector stays silent while backend series grow rapidly, inspect histogram buckets, tag dimensions, multiple registries, or exporter configuration.

## 23. Configuration in Spring Boot

Spring Boot typically provides `MeterRegistry` and registry exporters via Actuator. You can add a `MeterRegistryCustomizer` to configure the detector or `MeterFilter`s on the Boot-managed registry:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsCardinalityConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> cardinalityGuard() {
        return registry -> {
            registry.config().meterFilter(
                    MeterFilter.maximumAllowableTags(
                            "http.server.requests",
                            "uri",
                            200,
                            MeterFilter.deny()
                    )
            );

            registry.config().withHighCardinalityTagsDetector();
        };
    }
}
~~~

This example uses Spring Boot Actuator's `MeterRegistryCustomizer` API. Verify packages and your Spring Boot version if the project has API differences. Detectors and filters are not necessarily enabled automatically just by adding Actuator; configure them explicitly as needed.

If you need a custom threshold or consumer, use a factory overload compatible with the Micrometer version managed by Spring Boot.

## 24. Common Mistakes

**Assuming the detector blocks meters.** The detector only alerts. Use `MeterFilter` when registration must be capped.

**Assuming the detector identifies the offending tag key.** The detector groups by meter name. Inspect `Meter.Id`s and instrumentation to locate the growing tag.

**Assuming every version has Builder.** Consumer APIs and finding objects vary by version. Check Micrometer 1.14–1.15 vs. 1.16+ before copying code.

**Raising the threshold to silence warnings.** A higher threshold does not fix dynamic tags; it only delays detection.

**Using `maximumAllowableMetrics` as the primary solution.** A global cap can reject critical meters. Prefer capping specific meter prefixes and tag keys.

**Dropping tags globally.** `ignoreTags` can strip useful dimensions from unrelated meters. Scope with `forMeters`.

**Hashing IDs to reduce cardinality.** Hashes can still produce millions of distinct values.

**Putting user IDs into metric tags.** Keep IDs in traces/logs or high-cardinality `Observation` key-values.

**Logging every rejected meter.** Can cause log floods. Use sampling, rate limiting, or aggregated alerts.

**Testing only in unit tests.** Real traffic may introduce many more tag values. Enable periodic detection in production environments.

**Ignoring histograms and instance counts.** Meter count does not equal backend series count; monitor both.

## 25. Operational Checklist

Before releasing instrumentation, verify:

- [ ] Tags contain no IDs, timestamps, or dynamic URLs unless strictly necessary.
- [ ] URIs are normalized into templates.
- [ ] `Observation` metadata is properly split into low/high cardinality.
- [ ] Your resolved Micrometer version supports the detector API used.
- [ ] Thresholds are derived from baselines and representative workloads.
- [ ] The detector is configured on the right registry.
- [ ] The detector has an appropriate schedule and its consumer does not cause log floods.
- [ ] `MeterFilter`s target the right prefixes and tag keys.
- [ ] `maximumAllowableMetrics` is used only as a final safety ceiling.
- [ ] Filters are registered before meters are created.
- [ ] Tests exist using `SimpleMeterRegistry` and real instrumentation.
- [ ] Both in-app meter count and backend active series are monitored.
- [ ] Alerts are investigated to fix root causes rather than merely raising thresholds.

## 26. Conclusion

`HighCardinalityTagsDetector` helps detect meters with suspicious numbers of tag combinations by counting meters sharing the same name. API capabilities depend on version: the registry hook arrived in 1.10.0, factory overloads in 1.14.0, and `HighCardinalityMeterInfo` with the newer `Builder` API in the 1.16.0 line. Older versions pass only the meter name to consumers; newer versions pass both name and count.

The detector does not block meters and does not identify the exact offending tag key. Use `MeterFilter.maximumAllowableTags` to cap a single tag, `maximumAllowableMetrics` as a registry-wide ceiling, and `ignoreTags` or `replaceTagValues` to sanitize tags when instrumentation cannot be updated immediately. The lasting solution remains normalizing values at the source, keeping metrics low-cardinality, and shifting identifying data to tracing or logging.

## References

- [Micrometer – High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html)
- [Micrometer 1.14 – High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/1.14/concepts/high-cardinality-tags-detector.html)
- [Micrometer 1.15 – High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/1.15/concepts/high-cardinality-tags-detector.html)
- [Micrometer – Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer – MeterFilter API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/config/MeterFilter.html)
- [Micrometer – HighCardinalityTagsDetector API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/HighCardinalityTagsDetector.html)
